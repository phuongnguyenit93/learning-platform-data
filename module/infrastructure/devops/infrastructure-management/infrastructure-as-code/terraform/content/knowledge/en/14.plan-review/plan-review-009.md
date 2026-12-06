# Identifying Stale Plans and Conditions Requiring Regeneration Before Apply

A Terraform plan is a record of planned changes computed from configuration, state, and data read by the provider at planning time. In review- or approval-gated workflows, teams typically save the plan to a file and then apply that exact file. This ensures the approved content is what gets deployed, yet a plan is only trustworthy while its underlying conditions remain valid.

A saved plan can be rejected by Terraform because state changed after planning. Beyond stale errors detected by Terraform, a plan can also become operationally stale if source code, input variables, providers, workspace, cloud identity, or actual infrastructure changed. The second case does not always produce an obvious stale error; if applied anyway, the system may execute a plan that no longer reflects what reviewers intended to approve.

This lesson explains how to identify both forms of staleness, understand the relationship between saved plans and state, determine when a new plan is required, and build a controllable review/apply workflow.

## 1. A Plan Is a Snapshot of a Point in Time

When running **terraform plan**, Terraform reads configuration, input values, current state, and resource state queried by the provider. From that data, Terraform calculates the operations needed to bring infrastructure to the desired state.

The basic plan command prints the plan in the terminal:

~~~bash
terraform plan
~~~

To save the plan to a file:

~~~bash
terraform plan -out=tfplan
~~~

The **tfplan** file is a saved plan. It contains information required to apply the exact generated plan, including the configuration and inputs used, the associated state snapshot, and computed changes. A saved plan can contain sensitive data, even when the terminal masks sensitive values.

When applying the saved file:

~~~bash
terraform apply tfplan
~~~

Terraform executes the plan in the file. This command does not generate a new plan from current source code and input variables. Therefore, if conditions used to create the plan have changed, you must consider generating a new plan before applying.

### 1.1. Distinguishing Displayed Plans from Saved Plans

| Invocation | Result | Behavior at Apply |
|---|---|---|
| **terraform plan** | Computes and displays the plan | Makes no changes |
| **terraform plan -out=tfplan** | Computes the plan and saves it to a file | File can be reviewed and then applied |
| **terraform apply** | Generates a new plan and prompts for confirmation in interactive mode | Applies the newly computed plan after confirmation |
| **terraform apply tfplan** | Reads the saved plan | Executes the exact saved plan if still valid |

Using a saved plan is typically suited to CI/CD when you want to guarantee that the reviewed artifact is the deployed artifact. With **terraform apply** without a plan file, Terraform creates a new plan based on current configuration and state.

### 1.2. A Plan Is Not a Promise That Infrastructure Will Stay Unchanged

A plan reflects data Terraform observed at planning time. Afterward, an operator, automated system, or another Terraform run may change state or infrastructure.

Consequently, plans have two limits to remember:

- Terraform can detect that a saved plan no longer matches recorded state.
- An external change outside Terraform can make actual infrastructure differ from the plan without necessarily incrementing the state serial.

The first typically produces an explicit stale error during apply. The second must be managed through change control processes, refreshing/re-planning, and re-review before deployment.

## 2. What Does It Mean When a Saved Plan Is Stale by State?

Terraform stores metadata in state, including **lineage** and **serial**:

- **Lineage** is the identifier of a state lineage. It distinguishes one configuration/backend's state from another.
- **Serial** is the version sequence number of state within the same lineage. Whenever a change is recorded to state, serial increments.

A saved plan is built against a specific state snapshot. At apply time, Terraform checks whether current state still matches the snapshot the plan relies on. If state changed in a way that invalidates the saved plan, Terraform rejects the apply.

A typical error message resembles:

~~~text
Error: Saved plan is stale

The given plan file can no longer be applied because the state was changed
by another operation after the plan was created.
~~~

Exact wording may vary by Terraform version and backend. The meaning is that state was updated after the plan file was created; a new plan must be generated from current state.

### 2.1. Why Can the State Serial Change?

Common scenarios include:

- Someone else ran **terraform apply** against the same state.
- Another pipeline applied changes before the current pipeline was approved.
- A refresh-only operation updated state.
- An import or state management command wrote to state.
- A previous apply failed partway through yet updated state for completed operations.
- State was restored from backup or migrated via administrative procedures.

For example, two pipelines both generate plans from state serial 20. Pipeline A applies first and writes state serial 21. Pipeline B's saved plan is still based on serial 20. When Pipeline B applies, Terraform sees the state snapshot no longer matches and reports stale.

~~~mermaid
sequenceDiagram
    participant A as Pipeline A
    participant B as Pipeline B
    participant S as Shared state
    A->>S: Read state serial 20
    B->>S: Read state serial 20
    A->>A: Create plan A
    B->>B: Create plan B
    A->>S: Apply A, write serial 21
    B->>S: Apply plan B based on serial 20
    S-->>B: Reject because saved plan is stale
    B->>B: Generate and review new plan
~~~

Terraform prevents Pipeline B from applying a plan built on an outdated state snapshot. This protects state consistency.

### 2.2. State Locks and Stale Plans Are Different Issues

Backends supporting state locking lock state while a write or read/write operation is actively running. Locking prevents two Terraform processes from modifying state simultaneously.

However, locks are not normally held across the entire interval between plan and approval. A pipeline may create a saved plan, release the lock, wait for human review, and apply later. During that wait, another pipeline can apply and update state.

| Situation | Meaning | How to Handle |
|---|---|---|
| Cannot acquire state lock | Another process currently holds the lock | Wait for the other operation to finish; verify lock and retry |
| Saved plan is stale | State changed compared to the snapshot inside the plan | Generate a new plan from current state and re-review |
| Infrastructure drifted outside Terraform | Platform changed while state may not have changed | Refresh/re-plan to evaluate differences |
| Plan no longer matches commit or inputs | Artifact no longer represents the requested change | Generate a new plan from the right code and inputs |

Never use **-lock=false** to bypass lock errors in shared workflows. Disabling locking allows competing operations to update state concurrently and increases the risk of state corruption or data loss.

## 3. A Plan Can Be Operationally Stale Even Without a Terraform Stale Error

Not every change after planning increments the state serial. A saved plan can pass Terraform's stale check yet no longer match the current deployment decision.

For example, after creating a plan:

- The pull request is updated and HCL code changed.
- Variable files or environment variables are adjusted.
- An operator switches workspaces or changes the backend.
- The provider lock file is updated.
- Someone manually modifies cloud resource attributes.
- A security or operational event requires halting changes.
- A maintenance window or data validity period expires.

A saved plan stores the previously computed plan. When running **terraform apply tfplan**, Terraform does not re-read current configuration to build a new plan replacing the old file. Therefore, check context before applying even when no stale error appears.

### 3.1. Source Code or Modules Changed

Suppose a plan is created from commit A. While awaiting approval, the pull request is updated to commit B, altering resource configuration.

If you apply commit A's saved plan, Terraform executes the plan computed from old content. The outcome may no longer match the code version the reviewer just inspected or the version intended to merge.

Generate a new plan when:

- HCL in the root module changes.
- A source module is updated or changes version.
- A child module is edited and affects resources in the plan.
- Provider configuration or backend configuration changes.
- The lock file changes, altering provider selection.

Bind every plan artifact to a specific commit SHA and pull request. Before applying, confirm the artifact's commit is still the reviewed commit authorized for deployment.

### 3.2. Input Variables or Execution Environment Changed

A saved plan uses the input values present at planning time. Changing input sources afterward does not cause a saved plan to recompute:

- **terraform.tfvars** or environment-specific variable files.
- **-var** or **-var-file** flags.
- **TF_VAR_...** environment variables.
- Values supplied from the CI/CD system.
- Selected workspace, backend, account, or region.

If new inputs are what need to be deployed, you must generate a new plan using that exact input set. Do not apply an old file expecting Terraform to pick up new values from environment variables.

### 3.3. Provider or Terraform Version Changed

Providers determine how Terraform reads and interacts with resources. A provider version change can alter schemas, defaults, diff rules, or API behavior. The Terraform CLI version can also affect how configurations and plans are processed.

If the lock file or tool version changes after planning, re-initialize and regenerate the plan using the project-approved versions. Do not mix a plan artifact created by one toolset with an apply environment changed outside the workflow.

### 3.4. Workspace, Backend, or Cloud Identity Changed

A plan generated for the **staging** workspace state is not a plan to apply to **production**. Similarly, changing the backend, AWS account, role, or region can make the deployment context differ from what reviewers approved.

Before apply, verify at minimum:

- Root module and backend.
- Current workspace.
- Cloud account/project/subscription.
- Role or principal in use.
- Region or deployment location.
- Commit, input variables, and provider lock file.

If any detail mismatches the review record, stop and regenerate the plan from the right environment.

## 4. Drift Outside Terraform and Its Impact on Saved Plans

Drift occurs when actual platform state differs from Terraform's desired configuration or recorded state. Drift can stem from manual edits, other automated systems, or platform policy changes.

Example:

1. Terraform creates a plan to update an EC2 instance tag.
2. While awaiting approval, an operator changes the security group directly in AWS.
3. Terraform state has not updated, so the serial may still match plan time.
4. The saved plan is not necessarily marked stale solely due to an external cloud change.
5. Apply may partially overwrite changes, hit API errors, or produce a state different from what reviewers expected.

Thus, state-based stale errors do not detect every external platform change. If drift is possible or external changes occurred since planning, refresh and create a new plan before applying.

### 4.1. Using Refresh-Only to Inspect External Changes

Command:

~~~bash
terraform plan -refresh-only
~~~

A refresh-only plan shows how Terraform needs to update state to reflect actual state read by the provider. It does not plan infrastructure changes to bring resources to configuration.

If external changes are valid and should be recorded, review and run:

~~~bash
terraform apply -refresh-only
~~~

This command updates state with provider-read data without modifying cloud objects. Afterward, run a regular plan to see where current configuration still differs from actual infrastructure.

If drift is unacceptable and infrastructure must return to configuration, use a regular plan after refresh to see what Terraform proposes reverting. Do not apply before understanding the impact.

### 4.2. Distinguishing Refresh-Only from Regular Plans

| Command | Goal | Requests Infrastructure Changes? |
|---|---|---|
| **terraform plan** | Compute changes to align infrastructure with configuration | Planning only, no changes |
| **terraform plan -refresh-only** | Compute state updates to reflect actual infrastructure | Planning only, no changes |
| **terraform apply -refresh-only** | Record actual state into state | Does not modify infrastructure |
| **terraform apply** | Compute a new plan then apply after confirmation | Can modify infrastructure |
| **terraform apply tfplan** | Apply a saved plan | Executes changes in the file if plan is still valid |

Refresh-only does not fix the cause of drift. It only records observed state into state. You still must decide whether configuration should be updated to accept that state or infrastructure should be brought back to desired state.

## 5. Signals That Indicate a New Plan Is Required

Signals fall into three categories.

### 5.1. Terraform Rejects the Saved Plan

This is the clearest signal:

- **Saved plan is stale** error message.
- State was changed by another operation.
- Current state lineage or serial no longer matches the plan snapshot.
- Backend reports state was written by a newer run.

When hitting this error, do not keep retrying the same plan file. Pull latest state, generate a new plan, and re-review all changes.

### 5.2. Deployment Context Changed

Even if Terraform reports no error, create a new plan if:

- Commit or source modules changed.
- Input variables or var files changed.
- Provider version, lock file, or CLI changed.
- Workspace, backend, account, role, or region changed.
- The plan was created for a pull request that was superseded or closed.
- Approval is tied to a different code version.

This is a process integrity requirement: the applied artifact must represent the exact reviewed content.

### 5.3. Actual Infrastructure May Have Changed

Create a new plan when:

- Manual changes occurred via cloud console or API.
- Another pipeline manages the same resource.
- A prior apply failed or completed partially.
- Autoscaling, policy controllers, or automated services made changes.
- Data sources depend on dynamic data or query results changed.
- The plan waited too long relative to the system's rate of change.

There is no single fixed expiration applicable to every plan. A plan for a rarely changing test environment may remain valid longer than a plan for a continuously changing production system. Organizations should define maximum plan lifetimes based on risk and operational requirements.

## 6. Inspecting a Plan to Assess Ongoing Validity

Before applying a saved plan, reviewers should re-check file contents and metadata attached to the artifact.

Use:

~~~bash
terraform show tfplan
~~~

To view without ANSI colors, suited for archiving in review systems:

~~~bash
terraform show -no-color tfplan
~~~

JSON can be exported for analysis tools:

~~~bash
terraform show -json tfplan
~~~

JSON plans can contain sensitive data. Use them only in environments with appropriate access permissions and never push full contents to public logs.

### 6.1. What to Review

Check:

- Which resources will be created, updated, replaced, or destroyed.
- Which changes are in-place and which force replacement.
- Which attributes are unknown until apply.
- Which data sources will be read during apply.
- Which providers and modules are involved.
- Whether any changes lie outside the pull request scope.
- Whether any operations affect data, access permissions, networking, or security.
- Whether outputs or artifacts contain sensitive data.

Reading only the summary at the end of a plan is insufficient. For significant changes, inspect every resource and attributes causing replacement or deletion.

### 6.2. Cross-Checking the Plan Against Review Context

A plan is meaningful only when you can answer:

| Question | Evidence to Cross-Check |
|---|---|
| Which commit does the plan belong to? | Commit SHA or pull request |
| Which environment was the plan created for? | Backend, workspace, account, and region |
| Which tool versions were used? | Terraform CLI and provider lock file |
| Which input set was used? | Recorded var files and variable sources |
| When was the plan created? | Artifact creation timestamp or CI run |
| Who reviewed it? | Approval or review status in pipeline |
| Which artifact is applied? | Name/ID/checksum of the saved plan |

If you cannot verify which commit, environment, or review a plan belongs to, do not use it for production. Regenerate the plan in a traceable pipeline.

## 7. Workflow for Regenerating a Plan When State Has Changed

When encountering a stale error, follow this sequence:

1. Halt apply and preserve the error message for investigation.
2. Confirm no other Terraform operations are still running.
3. Verify current workspace, backend, and cloud identity.
4. Retrieve the latest state via the backend using supported mechanisms.
5. Identify which change updated state since the old plan was created.
6. Inspect any relevant new commits, inputs, or infrastructure changes.
7. Run a new plan and save it as a new artifact.
8. Re-review the entire plan, including changes previously approved.
9. Bind approval to the new artifact.
10. Apply the exact newly reviewed artifact.

Example:

~~~bash
terraform workspace show
terraform providers
terraform plan -out=tfplan-new
terraform show tfplan-new
~~~

After reviewing and approving the new plan:

~~~bash
terraform apply tfplan-new
~~~

Filenames are illustrative. In CI/CD, use unique artifact IDs or names containing the run ID/commit SHA to avoid confusing old and new files.

Never directly edit the contents of a plan file. Saved plans use a Terraform-generated format; do not modify, merge, or reuse them via manual editing.

## 8. Controlled Review and Apply Workflow in CI/CD

A pipeline can be structured into these stages:

~~~mermaid
flowchart TD
    A["Selected commit"] --> B["Initialize exact Terraform and providers"]
    B --> C["Verify backend, workspace, identity"]
    C --> D["Create saved plan"]
    D --> E["Store protected artifact"]
    E --> F["Review changes and approval"]
    F --> G{"State and context still valid?"}
    G -->|"Yes"| H["Apply exact saved plan"]
    G -->|"No"| I["Generate new plan"]
    I --> J["Re-review and re-approve"]
    J --> G
    H --> K["Verify results and store audit trail"]
~~~

### 8.1. Attaching Metadata to Plan Artifacts

Each plan artifact should be linked to:

- Commit SHA.
- Pull request or change request.
- Root module.
- Backend and workspace.
- Account/project/subscription and region.
- Terraform CLI version.
- Provider lock file or checksum.
- Variable files and input sources.
- Plan creation timestamp.
- CI run ID and reviewer.

Do not store secrets in metadata. Store only identifiers or checksums needed to verify the exact configuration set that generated the plan.

### 8.2. Generating Plans and Storing Artifacts

Example commands in the plan step:

~~~bash
terraform init -lockfile=readonly
terraform workspace show
terraform plan -out=tfplan
terraform show -no-color tfplan
~~~

In the pipeline, store **tfplan** as a protected artifact. Restrict who can download the artifact and set retention per policy. Plan files can contain sensitive values and internal infrastructure details.

### 8.3. Applying the Exact Reviewed Artifact

In the apply step, fetch the exact artifact from the approved run and re-verify deployment context. Then:

~~~bash
terraform apply tfplan
~~~

If state changed and Terraform rejects the file, create a new plan. If the commit or inputs no longer match approval, create a new plan even if Terraform does not report stale.

Do not run **terraform apply** without a plan file to substitute for a reviewed saved plan without a new review cycle. That command could generate a different plan from the approved artifact.

### 8.4. Approval Must Bind to a Specific Plan

Approvals should bind to an identified artifact, not merely to a generic pipeline. If a plan is regenerated, its contents can differ; therefore, re-review and obtain a new approval.

Systems can store the artifact checksum or ID to ensure the apply step receives the exact file reviewers inspected. Also verify that commit, workspace, and inputs did not change between review and apply.

## 9. Practical Scenarios

### Scenario 1: Another Pipeline Applied First

Pipelines A and B both create plans from the same state. A is approved and applied, incrementing state serial. B later tries to apply its old plan and receives **Saved plan is stale**.

How to handle: B does not retry the old file. B generates a new plan from current state, re-reviews remaining needed changes, and obtains fresh approval.

### Scenario 2: Pull Request Updated After Approval

A plan was generated from commit A and reviewed. Then the author pushes commit B changing the instance count. Terraform might still accept plan file A if state has not changed, yet that file does not represent commit B.

How to handle: invalidate or mark plan A unusable; create a new plan from commit B and re-review.

### Scenario 3: Operator Modifies a Security Group Outside Terraform

A plan was created to update a resource. While awaiting approval, an operator changes a rule directly in the cloud. State may not have changed, so the saved plan is not necessarily flagged stale.

How to handle: refresh and create a new plan to detect drift. Determine whether the external change should be accepted or reverted; review the plan after understanding actual state.

### Scenario 4: Production Variable File Updated

A plan was generated with replica count 2. Later, operations updates the production variable to 4. The old saved plan still holds the value used at planning time.

How to handle: generate a new plan with the updated variable file, verify the replica change, and re-review.

### Scenario 5: Previous Apply Failed Partially

An apply created several resources then failed on a subsequent step. State may have been updated for completed operations. The original saved plan is no longer a reliable baseline for the next run.

How to handle: inspect state and actual infrastructure, identify which resources were created or modified, and generate a new plan. Never assume a failed apply means no changes occurred.

### Scenario 6: Workspace Switched by Mistake

A plan was generated in the **staging** workspace, yet the apply step is configured to run in the **production** workspace. Even though the plan file carries its own state context, this is a severe environment mismatch and must not proceed.

How to handle: halt the pipeline, verify backend/workspace, and generate a plan in the right environment. Never use an artifact from a different environment than the one reviewed.

## 10. Anti-Patterns to Avoid

### Retrying an Old Saved Plan Repeatedly

When Terraform reports stale, the error will not vanish by re-running the same file. Pull latest state and create a new plan.

### Using `-lock=false` to Bypass State Issues

Disabling locking does not make a saved plan fresh. It only removes a concurrency safeguard and can let competing processes write state simultaneously.

### Using `force-unlock` Without Confirming an Orphaned Lock

**terraform force-unlock** should only be used after verifying the lock belongs to a dead operation and following proper procedure. It is not a command for fixing stale plans and does not refresh the state snapshot inside a plan.

### Applying an Old Plan Because Changes Look Minor

Even a small change can affect dependencies, security rules, IAM, or resource replacements. Approval must bind to specific plan contents. When content or context changes, re-review.

### Checking Only File Timestamps

A timestamp shows when an artifact was created, not whether state, commit, inputs, or infrastructure still match planning time. Cross-check metadata and regenerate the plan when changes occur.

### Relying Solely on the Lock File

The lock file pins provider choices, not state, input variables, workspace, cloud account, or actual infrastructure. It is only one part of plan context.

### Assuming Stale Checks Always Catch Drift

Terraform checks the state snapshot when applying a saved plan. External platform changes may not be recorded in state and thus do not necessarily raise a stale error. Refresh and re-plan when signs of external changes exist.

## 11. Checklist Before Applying a Saved Plan

Before applying, operators or pipelines must confirm:

- [ ] The plan file was generated from the reviewed commit.
- [ ] Root module and source modules did not change after planning.
- [ ] Input variable sets and variable sources remain accurate.
- [ ] Terraform CLI and provider lock file match approved versions.
- [ ] Backend and workspace match the reviewed environment.
- [ ] Cloud account, role, and region are correct.
- [ ] No other Terraform run updated state since the plan was created.
- [ ] No unassessed manual changes or drift occurred.
- [ ] The plan artifact has not expired under organizational policy.
- [ ] Approval is bound to the exact artifact being applied.
- [ ] Artifacts and logs are protected because they may contain sensitive data.

If any critical condition is no longer true or cannot be verified, stop apply and generate a new plan from verified context.

## 12. Summary

A saved plan is generated from configuration, inputs, and a state snapshot at a point in time. If state changes afterward, Terraform may reject apply with a **Saved plan is stale** error. State locks prevent concurrent writes while running, yet locks are not held across the entire review/approval wait.

A plan can also become operationally stale when commits, modules, variables, providers, workspace, backend, cloud identity, or actual infrastructure change. These cases are not always automatically flagged by Terraform as stale. Therefore, verify the artifact against reviewed context before apply, check for drift when needed, and regenerate the plan if conditions change.

When a plan becomes stale, do not retry the old file, do not disable state locking, and do not skip review. Retrieve latest state, create a new saved plan, inspect all changes, bind approval to the new artifact, and apply the exact approved file.
