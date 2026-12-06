# Why a Change Preview Can Become Stale Before Apply

An Infrastructure as Code (IaC) change plan is a preview of the operations the tool expects to perform based on configuration, inputs, state, and information read from infrastructure at planning time. A plan helps the team review before modifying resources. However, it does not lock all infrastructure, nor does it guarantee that the outside world will remain unchanged while awaiting approval.

Between generating the plan and applying it, another pipeline might update state, an operator might modify resources directly, API data might change, or a new code version might be introduced. When that happens, the approved plan may no longer reflect the current state. Understanding why and how to detect a stale plan helps prevent applying changes based on outdated assumptions.

In the `DEVOPS_IAC_FUNDAMENTALS` module, the plan is a key control point in the review and deployment workflow. This article uses Terraform as a concrete example; the principles of point-in-time snapshots, concurrent changes, and preview validity apply equally to other IaC tools.

## 1. A Plan Is a Point-in-Time Snapshot

When running `terraform plan`, Terraform reads configuration and input variables, loads providers per locked dependencies, accesses state, and typically refreshes managed resources to compare against live infrastructure. From that information, the tool computes planned operations such as creating, updating, replacing, or destroying resources.

A plan can be viewed as a logical snapshot of several factors at planning time:

- **Code and configuration version:** resources, modules, expressions, provider configurations, and related files.
- **Inputs:** variables, environment-specific values, and parameters passed to the run.
- **State:** currently managed resources and the state version read by the plan run.
- **Provider/API information:** live attributes read during refresh or data source queries.
- **Toolchain:** Terraform, provider, and dependency versions that affect calculation.
- **Execution context:** workspace, backend, identity, permissions, and target environment.

The plan answers the question: "If applied based on currently available information, what does the tool expect to do?" It is not a guarantee that resources, permissions, quotas, data, or external services will remain unchanged until apply.

### A Plan Does Not Lock Infrastructure

A plan does not hold exclusive ownership over cloud resources while awaiting human approval. Someone else can still act via the console, APIs, or another pipeline. External services can also still change data, quotas, policies, and operational status.

Therefore, distinguish among:

- **Change preview:** describes planned changes based on read data.
- **State locking:** prevents supported runs from concurrently writing to the same state while an active lock is held.
- **Approval:** confirms a person or policy accepts a specific plan.
- **Apply:** executes resource modification operations according to the saved plan or a newly generated plan.

These mechanisms complement one another but do not replace each other.

## 2. Causes of a Stale Plan

### State Changed After the Plan Was Created

Another pipeline may apply first, import a resource, move a resource address, or perform a state operation. When state is written, the state serial may increment. An old plan generated from an earlier state version is no longer a valid basis for applying.

Example:

1. Pipeline A reads state serial 12 and generates a plan.
2. An operator or Pipeline B applies another change, writing state serial 13.
3. Pipeline A receives approval and attempts to apply the old plan.
4. Terraform detects that state has changed since the plan was created and refuses to apply the saved plan because it is stale.

This is a stale plan case that Terraform's state check can detect. A new plan must be generated from current state and the changes reviewed again.

### Infrastructure Modified Outside IaC

An operator may edit resources directly in the console or call APIs outside Terraform. Another automated system may also alter configuration. These changes create **configuration drift**.

If an out-of-band change occurs after the plan was generated without writing to Terraform state, the state serial might not change. Therefore, state-based saved plan checks do not necessarily detect every external change. During apply, the provider might report a conflict, update the resource per the old plan, or exhibit other behavior depending on the resource type and API.

For example, a plan expects to update a firewall rule from configuration A to B. While awaiting approval, an operator adds rule C directly in the cloud. If that change is not yet reflected in state, the old plan cannot be treated as a complete preview of the current configuration. Refreshing and generating a new plan are required to examine rule C before deciding.

### Data Sources or External Data Changed

A plan may query data sources or APIs to retrieve information such as the latest image, available subnets, DNS records, account details, or data from another system. Values read at plan time may change before apply.

Example:

- A query selecting an image tagged `latest` returns image A at plan time.
- A new image B is released afterward.
- The saved plan still holds the selection made at plan time, so it does not automatically switch to image B.

To use the latest data, run a new plan. For reproducible deployments, pin specific versions or IDs rather than relying on moving pointers like `latest`.

### Code, Variables, or Dependencies Changed

While awaiting review, the pull request might be updated, environment variables might change, modules or providers might be upgraded, or a new commit might land on the deployment branch. A saved plan represents the configuration and inputs used to create it; new changes are not automatically incorporated into the old plan.

If code or variables have changed, generate a new plan from the exact commit and input set to be deployed. Do not approve a plan generated from one commit and apply it as if it represented another commit.

### Permissions, Quotas, and Platform Conditions Changed

Even when state and code do not change, the target environment can still change:

- execution identity permissions are revoked or altered;
- resource quotas are exhausted by another workload;
- organizational policies are updated;
- the target deployment region or service experiences an outage;
- API rate limits, naming limits, or resource uniqueness constraints change.

These changes can cause apply to fail or make the operation no longer align with prior approval. A plan does not reserve quotas or permissions for a future point in time.

## 3. Distinguishing a Stale Plan from an Aged Plan

These two concepts are related but not identical.

- **State-stale:** state changed since the plan was created. Terraform typically detects that the saved plan no longer matches current state and refuses apply.
- **Time-aged:** the plan was generated long ago, though the state serial may not have changed. Even if the tool still accepts it, external data or operational conditions may have shifted.
- **Contextually outdated:** code, variables, providers, permissions, quotas, or dependent data changed such that the plan no longer represents the change the team intends to release.

Terraform does not enforce a universal expiration window for all plan files based solely on minutes or hours. Organizations should define a maximum validity window for plan artifacts based on risk, rate of change, and approval requirements. Plans past the window should be regenerated and re-reviewed.

## 4. What Does State Locking Help With and What Does It Not?

State locking protects state read/write operations during the period a command holds a lock on a locking-capable backend. It prevents two Terraform runs from updating the same state concurrently.

In a typical workflow, the plan command finishes and releases the lock. Afterward, the plan may sit in an approval queue for minutes or hours. The state lock is not held continuously simply because a plan file is awaiting approval.

Therefore:

- Locking reduces the risk of conflicts between concurrent operations on the same state.
- Locking does not lock cloud resources against manual actions or APIs outside Terraform.
- Locking does not guarantee data sources or external data remain unchanged.
- Locking does not keep state immutable across the entire review period.
- Once another operation writes to state, an older saved plan can be detected as stale at apply time.

Do not attempt to hold a lock throughout the approval wait by leaving a process hanging. That can block legitimate operations and still fails to protect against out-of-band changes outside IaC. Use pipeline orchestration, concurrency limits, and replanning when needed.

## 5. Saved Plans and the Risk of Waiting Intervals

Terraform supports saving a plan to a file so a subsequent step can inspect and apply that exact plan.

```shell
terraform plan -out=tfplan
terraform show -no-color tfplan
```

After approval, the pipeline can apply the saved plan:

```shell
terraform apply tfplan
```

When applying with a plan file, Terraform executes the saved plan instead of interactively generating a new one. This helps ensure approvers review the exact content the pipeline will apply. However, a saved plan is not a preview guaranteed to remain valid regardless of wait time.

Terraform checks whether the saved plan still matches current state. If state was updated after the plan was created, apply is typically rejected with a stale saved plan error. If infrastructure was modified outside Terraform without updating state, this check may not detect that change.

### Saved Plans Are Also Sensitive Data

A plan file can contain configuration, input values, and sensitive data required for apply. Marking values `sensitive` hides some values in display output, but does not make the plan file safe public data.

Be sure to:

- store plans as access-controlled artifacts;
- restrict who can download or apply the plan;
- bind the plan to a specific commit, workspace, backend, and pipeline run;
- set retention periods and delete artifacts per policy;
- never send plans via chat channels, email, or public storage;
- never reuse a plan from one environment for another environment.

## 6. An Example of a Stale Plan

Suppose a team wants to scale a production server from `small` to `medium`.

1. At 09:00, Pipeline A generates a plan from commit `abc123`, state serial 20. The plan expects to update one server.
2. At 09:10, the approver inspects the plan and prepares to approve.
3. At 09:12, Pipeline B applies another change to the same state, incrementing state serial to 21.
4. At 09:15, Pipeline A attempts to apply the plan file created at 09:00.
5. Terraform detects state is no longer the version the plan was based on and rejects apply.

Pipeline A must fetch the effective code and inputs, generate a new plan from state serial 21, compare the new changes against the approved plan, and request re-review. Do not bypass the stale error or force the old plan file to proceed.

Another scenario: if at 09:12 an operator resized the server directly in the cloud while Terraform state remained unupdated, the serial could still be 20. In that case, checking the serial is insufficient to prove the plan remains valid. A fresh plan with refresh will surface the discrepancy for the team to evaluate.

## 7. Designing the Plan, Review, and Apply Workflow

A safe workflow must bind the plan to the exact source code, inputs, state, and environment.

### Step 1: Identify Immutable Inputs for the Plan Run

Record the commit or module version, Terraform version, provider lockfile, workspace, backend, environment-specific variables, and API access identity. If inputs change, the plan must be regenerated.

### Step 2: Generate the Plan and Save the Artifact

Create the saved plan from the exact environment. Save the plan file alongside metadata such as commit SHA, pipeline run ID, workspace, creation timestamp, and toolchain versions. If supported by the system, record an artifact hash to verify the applied file is the exact reviewed file.

### Step 3: Display and Evaluate Changes

Reviewers must inspect:

- which resources will be created, updated, replaced, or destroyed;
- whether changes affect data, networking, permissions, or availability;
- whether any values are unknown until apply;
- whether the plan targets the right environment and state;
- whether the plan was generated from the specified commit and dependencies;
- whether there are signs of drift or unexpected changes.

### Step 4: Approve the Exact Artifact

Approval must bind to the exact plan and context. If the pipeline creates a new plan, the commit changes, or inputs differ, prior approval does not automatically transfer to the new plan.

### Step 5: Check Freshness Before Apply

Before applying, the pipeline must confirm:

- the exact artifact was approved;
- commit, workspace, and backend remain correct;
- the plan has not exceeded internal age limits;
- no other deployment run is executing against the same state;
- state still matches; if Terraform reports stale, stop and generate a new plan;
- if out-of-band changes occurred or wait times were long, run a fresh refresh/plan and re-review.

### Step 6: Apply and Verify

Apply the approved saved plan, then check resource, service, and state status. Record results and audit metadata for traceability.

## 8. Reducing the Interval Between Plan and Apply

The longer the interval between plan creation and apply, the greater the chance state or the environment changes. Risk can be reduced by:

1. Generating plans close to review and deployment time.
2. Automating review checks to reduce wait time while keeping needed controls.
3. Setting internal expiration windows for plan artifacts based on risk.
4. Serializing applies per workspace/state to avoid competing runs.
5. Restricting manual changes on IaC-managed resources.
6. Using change windows for environments operated by multiple teams.
7. Regenerating plans whenever a plan waits too long or a significant change event occurs.

Do not shorten approval time simply by skipping review. The goal is making review fast and well-informed enough that the plan still closely reflects state at apply time.

## 9. Handling an Invalidated Plan

When apply reports a stale saved plan or the pipeline detects that context changed, stop the current run and:

1. Retain logs, artifacts, and commit info from the old plan run for traceability.
2. Identify whether state changed due to another pipeline, a state operation, or another cause.
3. Check whether direct changes occurred on infrastructure outside IaC.
4. Synchronize code and inputs to the intended deployment version.
5. Run a new plan to refresh and recompute planned actions.
6. Compare the new plan against the old plan; explain any newly appearing changes.
7. Require re-review/re-approval if content or impact changed.
8. Apply the new plan and verify results.

If drift is detected, do not blindly overwrite it immediately. Determine whether the out-of-band change is valid. If the change is accepted, update code to reflect the desired state; otherwise, plan remediation through IaC and evaluate impact before applying.

Do not use `-lock=false`, `force-unlock`, manual state edits, or `state push` to bypass a stale plan error. Those actions do not make an old plan accurate and can cause far worse state conflicts.

## 10. Sample Pipeline with Freshness Controls

The example below illustrates general pipeline logic without tying to syntax of a specific CI/CD provider:

```yaml
jobs:
  plan:
    steps:
      - checkout: pinned_commit
      - setup: pinned_terraform_and_providers
      - validate: true
      - create_saved_plan: tfplan
      - publish_protected_artifact:
          file: tfplan
          metadata:
            commit: commit_sha
            workspace: production
            created_at: timestamp
            toolchain: locked_versions

  review:
    needs: plan
    steps:
      - show_plan: tfplan
      - policy_check: true
      - require_approval: production_change

  apply:
    needs: review
    concurrency: production_state
    steps:
      - verify_same_commit_and_artifact: true
      - verify_plan_age: organization_limit
      - apply_saved_plan: tfplan
      - verify_infrastructure: true
```

This is pseudocode illustrating control points. Actual configuration must use the exact syntax of your CI/CD platform and ensure artifacts pass intact between jobs. If the plan expires or state/context changes, the pipeline must return to the plan step, display differences, and require re-approval.

## 11. Risk-Based Strategies

Not every change requires the same expiration window and workflow. Changes can be classified:

| Change Type | Example | Plan Handling Approach |
|---|---|---|
| Low risk, ephemeral environment | Creating disposable sandbox resources | Plan and apply in the same job or within a short window; still check artifacts and state |
| Medium risk | Staging or internal service changes | Plan review, team approval, and bounded wait time |
| High risk | Networking, permissions, databases, or production changes | Environment-specific plan, thorough review, approval, freshness check, and deployment window |
| Out-of-band changes present | Direct firewall or resource edits via console | New refresh/plan, drift investigation, and impact review before apply |

Plan expiration should be based on the system's rate of change and control capabilities. A sandbox plan might only need validity for minutes; a production plan might require regeneration right before the deployment window. This is internal policy, not a default timeout imposed by Terraform.

## 12. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| Once a plan is approved, infrastructure will not change | Approval only confirms the plan at review time; resources and external services can still change |
| State locking holds the lock until the user clicks approve | Locks normally last only while a command runs; they do not freeze state across review wait times |
| A saved plan always catches all drift | State-based stale checks do not necessarily catch out-of-IaC changes not recorded in state |
| Terraform always rejects a plan that is hours old | Terraform has no universal age limit for all plans; freshness policies must be defined by the organization |
| A new commit landed, but the old plan can still be used | Saved plans represent the config and inputs at creation time; new commits require new plans |
| Stale errors can be bypassed by disabling locking | Disabling locks does not update plan assumptions and can corrupt or conflict state |
| Rerunning apply multiple times will self-heal | Inspect state, drift, and already-modified resources before generating a new plan |

## 13. Recommended Practice Workflow

When designing an IaC change workflow, implement:

1. Identify commit, toolchain, variables, backend, and workspace for each plan run.
2. Refresh needed state and generate a saved plan.
3. Store the plan artifact securely with metadata and internal expiration.
4. Display plan contents and run policy checks.
5. Approve the exact artifact, target environment, and change scope.
6. Serialize applies per state; verify the plan has not expired and still binds to the approved commit.
7. If state changed or drift/stale context is detected, generate a new plan and review again.
8. Apply and verify resources, services, and state after deployment.
9. Retain logs, approvals, artifacts, and results per audit policy.

## 14. Self-Check

For a production plan generated in the morning and only approved in the afternoon, answer:

- Which commit, variables, workspace, and state was the plan based on?
- Did any pipeline or operator modify the same state after the plan was created?
- Was state locking active while awaiting approval?
- Were any resources modified directly outside IaC?
- Could data sources, quotas, policies, or permissions have changed?
- How do you confirm the applied artifact is the exact artifact that was reviewed?
- When must a new plan be generated and re-approval requested?
- How are plans, state, and logs protected as sensitive data?

A plan is trustworthy only when its key assumptions still align with state and context at apply time. Shortening wait intervals, managing concurrency, detecting drift, and regenerating plans when needed make IaC workflows safer and more predictable.
