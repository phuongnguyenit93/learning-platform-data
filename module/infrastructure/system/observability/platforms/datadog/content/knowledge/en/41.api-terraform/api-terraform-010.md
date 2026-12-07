# Review, Plan, Apply, and Post-Change Verification

A Datadog configuration change is complete only when the team understands what it did and the observability system still works as intended. Syntactically valid HCL or an "Apply complete" message is required evidence for one step, yet does not prove the monitor detects faults accurately, the dashboard displays the right scope, or logs still support investigations.

This lesson builds a workflow from review to verification, using a mock scenario that lowers a monitor threshold for `checkout-api` in `lab`. Commands and IDs are examples for a configured practice environment; they are not executed automatically in this lesson. The same workflow also applies to dashboard, SLO, and log configuration changes, with checks tailored to each resource type.

## 1. Each Step Must Have Its Own Output and Evidence

| Step | Key question | Required evidence |
| --- | --- | --- |
| Review intent and code | Why make the change and what scope may change? | Goal, HCL/payload, resource IDs, and related consumers |
| Plan | Given the current environment, what actions does the tool intend? | Plan tied to commit, variables, provider, and workspace |
| Apply | How far did the reviewed actions execute? | Per-resource results, IDs, and timestamps |
| Read back config | What values does the live object hold? | Response/UI/state matched against exact ID |
| Verify behavior | Do signals and consumption paths meet the goal? | Test data, states, notifications, or query results |
| Handover | Who is accountable and what limits remain? | Result record, owner, and unverified items |

```mermaid
flowchart LR
    A["Change goal"] --> B["Review code and scope"]
    B --> C["Specific plan"]
    C --> D["Apply reviewed plan"]
    D --> E["Read effective config"]
    E --> F["Test behavior and match signals"]
    F --> G["Hand over or resolve unmet items"]
```

If a step fails, preserve that step's exact status. Never flip "notification unverified" to "done" just because every Terraform command returned success.

## 2. Define the Change So It Can Be Verified

Mock scenario: gauge metric `checkout.error_rate` ranges from 0–1. The lab monitor alerts when the queried average exceeds 0.05. The team wants to test a 0.03 threshold to evaluate earlier detection in the lab environment.

An intent record can look like:

```text
Resource: checkout-api lab monitor, confirmed ID
Goal: lower critical from 5% to 3% in lab
Keep unchanged: service/env scope, metric, aggregation, and selected window
Other scope to inspect: dependent SLOs, composite monitors, or links if any
Test data: mock normal, breaching, and recovery windows
Notifications: dedicated test channel, never production recipients
Recovery: plan to restore prior value if results fall short
Owner: team accountable for the monitor and alert routing
```

Separate functional goal from implementation steps. "Edit Terraform file" is the action, whereas "lab monitor evaluates 3% threshold on the right signal" is the outcome to verify.

### 2.1. Reduce Risk of Query and Options Thresholds Diverging

An illustrative HCL snippet sharing one value:

```hcl
locals {
  checkout_error_critical = 0.03
}

resource "datadog_monitor" "checkout_errors" {
  name    = "[lab] checkout error rate"
  type    = "query alert"
  message = "Lab: inspect checkout-api using corresponding logs and traces."

  query = "avg(last_5m):avg:checkout.error_rate{service:checkout-api,env:lab} > ${local.checkout_error_critical}"

  monitor_thresholds {
    critical = local.checkout_error_critical
  }

  tags = ["service:checkout-api", "env:lab", "team:checkout"]
}
```

This is a definition example for review discussion, not a verbatim adoption config for an existing monitor. If the live resource has other options/routing, keep and reconcile them; do not use a trimmed snippet that accidentally drops the rest.

Provider docs describe `datadog_monitor` and query/options choices; queries can be validated during plan depending on resource configuration. Read the schema for the provider version in use. [datadog_monitor resource](https://github.com/DataDog/terraform-provider-datadog/blob/master/docs/resources/monitor.md).

### 2.2. Set Passing Criteria Before Apply

For the scenario above, passing criteria can include:

- Exact monitor ID has query and critical matching 0.03.
- Query still holds exact `service:checkout-api` and `env:lab`.
- Test data windows meeting evaluation conditions produce expected states.
- Test channel receives right notifications without misrouting to other environments.
- Out-of-scope resources show no unexplained changes.

Observation time must fit the window, evaluation delay, how data is emitted, and actual recovery rules. Never pick one fixed wait time for every monitor.

## 3. Review Code Together with Deployment Context

Reviewing is not just checking HCL syntax. Reviewers need to understand the target environment and changes that could affect observability.

### 3.1. Context to Attach to a Review

| Context | Why verify |
| --- | --- |
| Commit and root module | Know the exact definition being planned |
| Variables and workspace | Same code can pick different services/envs |
| Backend/state | Know which object resource addresses map to |
| Organization/site and API host | Avoid deploying to another organization |
| Terraform/provider version | Schema/defaults can vary by version |
| Credential owner and mechanism | Does consumer have matching identity/permissions? |
| Resource IDs and dependencies | Assess replacements, deletes, or impacted consumers |
| Post-change verification suite | Know what evidence finishes the job |

Record only needed metadata; never place tokens/API keys into review notes or job logs.

### 3.2. Read the Observability Meaning of the Diff

For monitors, check units, query scope, aggregation, grouping, missing-data behavior, and notifications. For dashboards, check queries/formulas, variables, time range, and viewer permissions. For SLOs, check SLI type, source, and target/window. For logs, check filters, processors, ordering, and remaining indexed data.

Changing `env:prod` to `*` can make charts or monitors appear healthier by mixing in extra data. A smaller threshold number also does not automatically mean greater sensitivity if the metric just changed units.

Bundling a provider upgrade, query edits, and a large module refactor makes diffs hard to explain. Consider splitting changes by verifiable impact, especially when defaults or schemas change.

### 3.3. Preserve IDs and Configuration Source

When the goal is modifying an existing monitor, confirm the object already has the right state mapping. If the plan wants to create a new monitor, check imports/addresses before calling it an update.

If renaming a Terraform address, handle mapping refactoring properly. If replacing a remote object, check SLOs/dashboards/composite monitors using the old ID and the consumer migration plan.

## 4. Local Checks Before Building the Target Plan

`terraform validate` checks syntactic validity and internal consistency; it does not validate remote services such as provider APIs or remote state. The working directory must be initialized with required plugins/modules. [terraform validate](https://developer.hashicorp.com/terraform/cli/commands/validate).

An illustrative PowerShell sequence for a prepared practice project:

```powershell
terraform init -input=false
if ($LASTEXITCODE -ne 0) { throw 'Initialization did not succeed.' }

terraform fmt -check
if ($LASTEXITCODE -ne 0) { throw 'Configuration formatting check failed.' }

terraform validate
if ($LASTEXITCODE -ne 0) { throw 'Configuration is invalid.' }
```

These commands are examples only, not operations executed in this lesson. `init` requires the selected backend/provider/modules; never switch backends arbitrarily to bypass an environment error.

PowerShell should not rely solely on the absence of exceptions to assume a native CLI succeeded. The example checks `$LASTEXITCODE` immediately after each command so results are not overwritten by a subsequent command.

### Do Not Promote One Layer's Result into a System-Wide Guarantee

Passing `fmt -check` does not check business logic in queries. Passing `validate` does not prove credentials can update monitors. A query accepted by the API also does not prove metrics have data or ratios are computed accurately.

If credentials, providers, or read permissions are missing, report the exact blocked step. Do not skip those checks and describe unrun steps as verified.

## 5. Build a Plan Bound to the Target Environment

By default, `terraform plan` reads live state of managed remote objects, compares with configuration, and proposes actions. Plan does not execute those proposed changes. `-out` saves the plan so it can be inspected and applied later. [terraform plan](https://developer.hashicorp.com/terraform/cli/commands/plan).

Example separating planning from applying:

```powershell
terraform plan -input=false -detailed-exitcode -out=reviewed.tfplan
$planExit = $LASTEXITCODE

switch ($planExit) {
    0 { 'PLAN=NO_CHANGES' }
    2 { 'PLAN=CHANGES_PRESENT; content inspection required' }
    default { throw 'Plan did not complete successfully.' }
}
```

With `-detailed-exitcode`, 0 means success with no changes, 1 means error, and 2 means success with changes. Do not treat 2 as a plan generation failure, nor treat it as automatic permission to apply. [Detailed exit codes](https://developer.hashicorp.com/terraform/cli/commands/plan/#other-options).

If a job meant to deliver a change returns no changes, inspect commit, variables, workspace, and current state. The object might already match, or the runner might not have received the updated config.

### 5.1. Read Actions, Not Just Counts

| Proposed action | Inspection questions |
| --- | --- |
| Create | Is a new object truly needed, or does it exist unimported? |
| Update in place | Which fields change and what is the behavioral impact? |
| Destroy | Which consumers lose the object, and what data/links are affected? |
| Replace | Why is a new ID needed, and what is the dependency transition plan? |
| Read or unknown value | Which step resolves data, and what remains inconclusive? |

Do not infer from "1 to change" that only a minor detail is changing. One resource can contain an entire widget list, processor list, or shared ordering.

For the monitor threshold scenario, the illustrative plan should show query/threshold changing from 0.05 to 0.03 while ID and scope stay unchanged. If a new monitor is being created or out-of-scope resources are modified, explain why before continuing.

### 5.2. Separate Intended Changes from Drift

A normal plan can contain both changes from new code and actions reacting to edits made outside Terraform. Document pre-existing differences separately before deploying.

For example, code only lowers a lab threshold while the plan also reverts a production log exclusion back to an old value. That is a separate impact requiring owner review; do not fold it into a note saying "reviewed monitor".

If plan fails to read a resource due to API/permissions, the result is not proof the environment has zero drift. Do not drop refresh or narrow targets just to make a plan look cleaner for a standard deployment.

## 6. Review the Exact Plan That Will Be Applied

Code review shows intent. Plan review shows what the tool plans to do given the run's environment and inputs. Both pieces of evidence must connect.

### 6.1. Inspect the Saved Plan

```text
terraform show reviewed.tfplan
```

`terraform show` displays state or plan contents in human-readable form. For plans, `-json` can be used for machine processing; JSON contains the plan, configuration, and relevant state. Sensitive values can appear in plaintext inside JSON, so restrict where it is stored and who can read it. [terraform show](https://developer.hashicorp.com/terraform/cli/commands/show).

Never paste full JSON plans into public comments or broadly accessible logs. A review report typically needs only changed fields, resource IDs, scope, and a link to the managed artifact.

### 6.2. Tie the Plan to the Context That Produced It

An internal manifest can record:

```text
Change ID: checkout-lab-threshold-demo
Commit: confirmed commit
Root module / workspace / backend: managed target
Organization/site and API host: confirmed
Terraform/provider version and lock file: chosen versions
Variables: checked version or input set, without copying secrets
Plan artifact: reviewed.tfplan from exact run
Artifact digest: file digest stored in managed storage
Expected actions: one lab monitor updated, no replace/destroy
Reviewer/owner: accountable person per environment workflow
Verification: ID, query/critical, signal, and test channel to check
```

This manifest is a record design, not a Terraform schema. It prevents reusing a plan from a different commit/environment merely because the filename matches.

A hash can verify artifact bytes, for example:

```powershell
(Get-FileHash -LiteralPath 'reviewed.tfplan' -Algorithm SHA256).Hash
```

Digests must be compared against values from a trusted managed source. Matching hashes only prove two artifact files have identical bytes in that check; they do not prove right organization, permissions, or thorough review.

### 6.3. When to Re-Plan

Re-plan whenever code, variables, providers, or target environment change, or when out-of-band changes invalidate assumptions made when planning. The new plan must be reviewed for its new impact; comments on an old plan do not transfer automatically to a new plan.

The gap between plan and apply must be managed by environment rules, not treated as a guaranteed immutable snapshot. State locks do not stop users from editing directly via UI/API or another management source.

## 7. Apply Only the Reviewed Scope

When no saved plan is passed, `terraform apply` creates a new plan per command mode. When a saved plan is passed, Terraform executes the actions inside that file without asking for confirmation again. Therefore, review/execution controls must sit before calling apply. [terraform apply](https://developer.hashicorp.com/terraform/cli/commands/apply).

In a test environment authorized for deployment, after verifying the exact artifact and target:

```powershell
terraform apply reviewed.tfplan
if ($LASTEXITCODE -ne 0) {
    throw 'Apply did not complete; inspect each resource state.'
}
```

This snippet illustrates executing a plan, not a complete pipeline. Never chain it directly after a plan script to run automatically whenever diffs exist; preserve environment deployment gates and reviewed scope.

### 7.1. Check the Apply Consumer

Confirm the apply runner fetches the exact artifact and uses the right backend/workspace, provider, and credential owner. Plan and apply runners may differ; do not assume matching environment variable names mean both call the same organization.

Read permissions sufficient for plan do not prove create/edit/delete permissions for apply. Pick permissions matching the endpoints the actual resources call, rather than granting Admin to every runner by default.

### 7.2. Coordinate Writes

Backends supporting locking help Terraform prevent concurrent writes to the same state. Not all backends share the same support; when a lock cannot be acquired, inspect the run holding it instead of disabling locking to proceed. [State Locking](https://developer.hashicorp.com/terraform/language/state/locking).

For shared resources like log pipeline order, organization-level ownership is also required. Two different states or the UI can still edit the same object outside a single state lock's reach.

### 7.3. Track Outcomes Per Resource

Record resource address, remote ID, action, and timestamp. An aggregate resource count is not enough to know whether the old monitor ID stayed intact or how shared pipeline order changed.

`-parallelism` adjusts concurrent operations as Terraform walks the graph; it does not turn an update bundle into an atomic transaction. Nor should it be treated as an exact HTTP requests-per-second cap for every provider. [Apply options](https://developer.hashicorp.com/terraform/cli/commands/apply/).

## 8. When an Apply Partially Fails

Terraform does not automatically roll back a partially completed apply. Completed changes may already be recorded in state while infrastructure/config sits in a state needing follow-up. [Errors during apply](https://developer.hashicorp.com/terraform/tutorials/cli/apply/#errors-during-an-apply).

If the bundle also included a dashboard, a mock scenario could look like:

| Resource | Known result | Next action |
| --- | --- | --- |
| Monitor | Updated successfully | Read back ID/query/threshold, save evidence |
| Dashboard | API returned error | Inspect root cause and live state before retrying |
| Dependent SLO if any | Not run or unknown | Verify in logs/state and remote object |

Do not describe the entire bundle as "nothing happened". Nor describe the entire bundle as succeeded just because the primary monitor changed.

### 8.1. Recommended Handling Sequence

1. Preserve sanitized error logs and per-resource status.
2. Confirm no other runs are concurrently modifying the same target.
3. Read state and remote configs again to see what was applied.
4. Classify the failure: permissions, schema, dependencies, limits, network, or concurrent edits.
5. Fix the cause and generate a plan matching the current state.
6. Review the plan before resuming or rolling back.
7. Run verification checks for both the resumed portion and previously succeeded portion.

On timeouts or interrupted runners, a request outcome may be uncertain. Verify the remote object before recreating or retrying writes; avoid creating duplicates or overwriting another source's updates.

### 8.2. Do Not Recover with Blind State Edits

Do not edit state text or drop bindings just to make the next run stop erroring before knowing what exists remotely. State is a management record, not an undo button for Datadog configuration.

If you need to restore the old threshold, build a reviewable config/plan change and re-verify. If handling a resource whose ID changed or data was lost, plans must reflect those limits; reverting a commit does not automatically restore every history or link.

## 9. Verify Effective Configuration via Independent Reads

After apply, read back the exact resource ID in Datadog through UI/API separately from inspecting CLI output. Check target-related fields and fields that must remain intact.

For monitors, `GET /api/v1/monitor/{monitor_id}` returns object details and requires `monitors_read`. Select the host matching the organization's site. [Get a monitor's details](https://docs.datadoghq.com/api/latest/monitors/get-a-monitors-details/).

Read-only PowerShell example using a bearer token provisioned in the environment. EU host and monitor ID are illustrative and must be verified before use:

```powershell
$apiBase = 'https://api.datadoghq.eu'
$monitorId = '123456789'
$expectedCritical = 0.03

if ([string]::IsNullOrWhiteSpace($env:DD_BEARER_TOKEN)) {
    throw 'Missing credential provisioned for verification read.'
}

$monitor = Invoke-RestMethod `
    -Method Get `
    -Uri ($apiBase + '/api/v1/monitor/' + $monitorId) `
    -Headers @{
        Authorization = 'Bearer ' + $env:DD_BEARER_TOKEN
        Accept = 'application/json'
    } `
    -ErrorAction Stop

if ([string]$monitor.id -ne $monitorId) {
    throw 'Monitor ID mismatch.'
}
if ($null -eq $monitor.options.thresholds.critical -or
    [double]$monitor.options.thresholds.critical -ne $expectedCritical) {
    throw 'Critical threshold does not match target.'
}

'MONITOR_ID_AND_CRITICAL=PASS'
```

This snippet checks only ID and critical. It does not yet verify the full query, scope, recipients, or alert behavior. Never relabel this output as "monitor completely right" when only two comparisons ran.

### 9.1. Read Query and Options per Schema

Cross-check metric, filter, aggregation/window, grouping, thresholds, and preserved options. When the API normalizes representations, distinguish formatting differences from semantic differences; do not rely solely on raw JSON string comparison with reordered fields.

For ordered lists like processors, widgets, or pipeline order, never auto-sort to silence diffs before understanding semantics. The same elements in a different order can produce different outcomes.

### 9.2. Test Under the Intended Consumer Identity

An Admin reading a dashboard does not prove an on-call operator can read widget data. When permissions, routing, or access rules change, test from the intended identity/consumer within authorized scope.

If the verification read gets 403 or an API error, report that configuration could not be verified. Never treat a successful apply as reason to mark an unrun read check as PASS.

## 10. Verify Behavior with Expected Signals

### 10.1. Test Cases for the Lab Monitor

With the 0–1 mock metric and new 0.03 threshold, design test windows:

| Case | Mock signal and conditions | Evidence to observe |
| --- | --- | --- |
| Normal | Values matching query/window around 0.01 | No false alerts from threshold change |
| Breaching | Values matching query/window around 0.04, satisfying evaluation conditions | Alert state and test notification per design |
| Recovery | Signal returns to normal range, satisfying configured recovery rules | Recovery state/notification matches requirement |
| Out of scope | Signal for another service/env in exercise | Does not alter checkout lab monitor unexpectedly |
| Missing data if required | Stop test emitter per prepared case | Behavior matches missing-data config, not inferred from populated cases |

Values are test data targets, not advice to induce faults in production. Use lab signal emitters or appropriate test datasets.

Do not jump to conclusions after one elevated point. Monitors have windows, delays, grouping, and evaluation rules; verify using the exact configured calculation. Choose observation time based on those rules and real data latency.

### 10.2. Verify Notification Delivery

Treat monitor state and receiving channels as two separate checks. Record when state changed, when notifications arrived, recipients/channels, and linked resources.

If notifications were not configured in the sample HCL snippet, that is still an input to prepare for this case. Never fabricate a mock alert and claim routing works.

When notifications do not arrive, check whether conditions truly evaluated, downtimes/muting, routing, evaluation time, and integration permissions/connectivity. Never lower thresholds further just to trigger a notification without knowing which layer is missing.

### 10.3. Apply to Dashboards, SLOs, and Logs

| Change | Verification cases to include | Insufficient signal |
| --- | --- | --- |
| Dashboard query/widget | Known data, matching time range, single and multi-value variables | Widget exists with no schema error |
| SLO source/target | SLI definition, numerator/denominator or source monitor, and window | Just seeing a percentage in the UI |
| Log pipeline/processor | In-scope, out-of-scope, missing-field, and conflicting-field events | Pipeline has an ID and is enabled |
| Pipeline/index order | Test sources route properly; post-processing fields and index match | New list accepted by API |
| Exclusion/retention/quota | Logs to retain, searchability, and usage within scope | Indexed count dropped without knowing which logs dropped |

For log indexes, excluding from indexing does not stop every processing/ingest path. Verify the exact changed layer while checking paths such as archives or log-based metrics per real configuration. [Log Indexes](https://docs.datadoghq.com/logs/log_configuration/indexes/).

### 10.4. Watch for Unintended Side Effects

After changes, monitor relevant signals: alert counts, delayed/missing data, collector/pipeline errors, indexed log volume, and dependent consumers. Compare using identical sources/scopes and meaningful time windows.

A lower threshold can raise alert volume; a broader filter can raise processed volume. Evaluate these impacts through usage and operations rather than inferring cost from HCL line counts or updated resource counts.

## 11. Link Results to Audit Trail and the Deployment Run

For monitors, change events can be searched with:

```text
@evt.name:Monitor @asset.type:monitor @action:modified
```

Pick the right time range, filter Asset ID, and inspect Inspect Changes (Diff) when available. Datadog guides use Audit Trail to track monitor activity and configuration changes. [Track Monitor Access and Configuration Changes](https://docs.datadoghq.com/account_management/audit_trail/guides/track_monitor_access_and_configuration_changes/).

Tie the event to the deployed job/commit, resource ID, and verification timestamps. A modified event proves a change occurred; it does not prove notifications arrived or application reliability improved.

A handover timeline can include:

```text
T0: review goal and code of specific commit
T1: plan built with recorded workspace/variables/provider
T2: plan artifact reviewed, bound to digest and action scope
T3: apply start/finish, per-resource outcomes
T4: read back monitor ID/query/options
T5: lab normal/breaching/recovery cases observed
T6: notifications and side effects evaluated
T7: record conclusion, owner, and unverified items
```

This is a record template, not fixed execution timings. Use real timestamps and a consistent timezone when rehearsing.

## 12. When Modifying Directly via API

Workflows still need definition review, scope checks, execution, and read-back verification. Replace saved plans with managed payloads/versions plus specific method, endpoint, and resource ID.

Before write requests, read the endpoint schema, permission requirements, and update semantics. Never assume a single-field payload is always a partial update; never copy a raw GET response containing read-only fields into a write request.

After a successful request, use independent reads and relevant behavioral test cases. On timeouts, determine whether the request already created/modified the object before retrying. With multiple resources, record per-object outcomes and handle partial success/failure explicitly.

If the resource is also managed by Terraform, update the configuration source or run drift reconciliation after direct edits. An emergency API edit can be overwritten on the next apply if HCL still holds the old value.

## 13. Recovering When Results Do Not Meet Expectations

Recovery is itself a change needing a goal and evidence. Pick steps based on live state rather than blindly re-running an old commit.

For the lab monitor threshold, plan returning to the prior value, check query/options, and re-run required test cases. If the failure lies in recipients or missing data, reverting the threshold will not fix the root cause; fix the layer that is actually broken.

For replaced/deleted resources, verify new IDs, consumers, and data/history recovery limits. Never promise all links or history return automatically just because code reverted.

Records must state what recovered, what remains unmet, and who continues handling it. If emergency edits occurred via UI/API, update the final management source so automation does not revert back to the discarded state.

## 14. Exercise and Completion Criteria

In a dedicated environment, pick a test monitor managed by Terraform with a test data/notification path. If signals are insufficient for a case, record missing inputs rather than marking that case passing.

1. Record change goal, ID, org/site, workspace, commit, and owner.
2. Author one small change; list attributes to preserve and related consumers.
3. Run local checks, generate a saved plan, and handle exit codes properly.
4. Review all actions/fields, binding the artifact to exact context and deployment gates.
5. Within authorized lab scope, apply the reviewed plan and record per-resource outcomes.
6. Read back configuration via UI/API, run signal test cases, and verify notifications.
7. Run an appropriate follow-up plan to reconcile configuration, distinguishing no-diff from verified behavior.
8. Record conclusions or perform a verified recovery change if needed.

End-of-exercise status template:

```text
Change/commit and plan artifact:
Resource IDs and executed actions:
Effective configuration: PASS / failed / unverified, with evidence
Signals and evaluation conditions: per-case results
Notifications/consumers: outcome and timestamps
Unintended side effects: what was observed
Recovery if any: current state
Owner and remaining limits:
```

Completion criteria require evidence for requested outcomes from the right environment, zero unrun checks marked PASS, and a clear final configuration source. Review, plan, and apply build an auditable deployment flow; post-change verification confirms that flow delivered the observability behavior the team needs.