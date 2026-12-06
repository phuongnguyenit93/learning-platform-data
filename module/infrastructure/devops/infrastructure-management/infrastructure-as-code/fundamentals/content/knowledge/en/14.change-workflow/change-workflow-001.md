# Cycle of Initialization, Validation, Preview, Approval, Apply, and Verification

An infrastructure change described using Infrastructure as Code (IaC) can still cause outages, data loss, or unintended privilege escalation if applied without clearly understanding its impact. Therefore, teams need a unified workflow to prepare the execution environment, validate code, preview changes, approve the exact scope, apply changes in a controlled manner, and verify outcomes after deployment.

This cycle produces evidence at each stage. Syntax checking indicates whether the configuration is valid; the plan shows which resources the tool expects to change; approval confirms that an accountable owner accepts the impact; apply executes the plan; and post-deployment verification confirms that the actual infrastructure and services meet requirements. No single stage can replace the entire cycle.

In the DEVOPS_IAC_FUNDAMENTALS module, the change workflow connects source code, dependencies, state, change plans, security controls, and CI/CD so that deployments are repeatable, traceable, and recoverable.

## 1. Overview of the IaC Change Cycle

A common cycle consists of six main stages:

1. **Initialize:** prepare tool versions, providers, modules, backend, and execution identity.
2. **Validate:** verify formatting, syntax, data types, dependencies, and policy rules.
3. **Preview:** generate a plan to understand which resources will be created, updated, replaced, or destroyed.
4. **Approve:** accountable owners review the change and approve it based on risk, evidence, and impact scope.
5. **Apply:** execute the exact approved plan in the target environment.
6. **Verify:** check resource status, security, connectivity, functionality, and operational signals after apply.

~~~mermaid
flowchart TD
    A["IaC code change"] --> B["Initialize environment"]
    B --> C["Validate configuration and dependencies"]
    C --> D["Generate plan"]
    D --> E["Review impact and policy"]
    E --> F{"Approved?"}
    F -->|No| G["Modify or close change"]
    G --> A
    F -->|Yes| H["Apply approved plan"]
    H --> I["Verify infrastructure and services"]
    I --> J{"Meets criteria?"}
    J -->|Yes| K["Record and complete"]
    J -->|No| L["Diagnose and recover"]
    L --> D
~~~

In practice, automated checks can run multiple times as code changes. Approval and apply should be bound to a specific code version, environment, state, and plan. If any of these elements change, the evidence must be re-evaluated before proceeding.

## 2. Stage 1: Initialize the Execution Environment

Initialization prepares tools and dependencies so that subsequent steps run under reproducible conditions.

### 2.1. Identify Tool and Dependency Versions

Before running, it is necessary to know:

- The Terraform or IaC tool version in use.
- The selected provider and module versions.
- The operating system and architecture of the runner.
- The backend and workspace or state scope to be managed.
- Allowed input configurations and environment variables.

With Terraform, **terraform init** initializes the working directory, backend, and dependencies. In deployment pipelines, read-only lock file mode can be used to ensure CI does not arbitrarily select a new provider version:

~~~bash
terraform version
terraform init -lockfile=readonly
~~~

The **.terraform.lock.hcl** file should be managed alongside source code. Terraform CLI and module versions should be controlled through separate mechanisms. Running **terraform init -upgrade** on every deployment should be avoided because dependency selection can change over time.

### 2.2. Connect Backend and State

The backend defines where state is stored and how multiple runs share managed state. Before proceeding, verify:

- The pipeline is pointing to the correct backend, account, project, and environment.
- The execution identity has the minimum required permissions.
- State locking is supported and enabled according to the backend mechanism.
- State read/write permissions and backups are protected.
- No other process is currently modifying the same state.

State can contain sensitive data. State should not be placed in logs or artifacts with broad access. When multiple environments exist, the corresponding state key or workspace must be clearly identified to avoid applying to the wrong scope.

### 2.3. Prepare Inputs and Secrets

Inputs should be defined per environment with appropriate data types and validation. Sensitive values should be retrieved from a secret manager or an organization-approved credential provisioning mechanism.

Do not write passwords, tokens, or private keys into source code. Do not print all environment variables when debugging. Marking a value **sensitive** helps limit its display in some outputs, but it does not automatically encrypt the value or remove it from state and plans.

## 3. Stage 2: Validate Configuration Before Planning

Early checks help detect low-cost errors before the tool accesses or modifies infrastructure.

### 3.1. Format and Validate

With Terraform, the basic steps are:

~~~bash
terraform fmt -check -recursive
terraform validate
~~~

**terraform fmt -check** checks formatting against Terraform rules. **terraform validate** checks configuration and references within the scope of initialized modules. These steps do not prove that API permissions are correct, quotas are sufficient, or resources can be created in the target environment.

### 3.2. Quality and Policy Checks

Depending on project scale, the pipeline can add:

- Linting to detect confusing configurations, common mistakes, or discouraged patterns.
- Checking modules and providers against locked versions.
- Scanning for secrets in source code and change history.
- Scanning security configurations, such as public access permissions, encryption, logging, and backups.
- Policy as code to enforce organizational rules before deployment.
- Module tests, input tests, and integration tests.

Checks need clear criteria and sufficiently specific messages so that the fixer understands where the error lies. Unrelated warnings should not be turned into blocking conditions, but violations involving permissions, data, or critical resources require consistent handling policies.

### 3.3. Environment-Specific Input Checks

A valid configuration can still point to the wrong region, account, project, or resource name. Before generating a plan, the pipeline needs to confirm environment identifier values and required variables.

For example, it can check that production uses the production backend, the provider receives the right account, and environment variables do not contain staging values. This check is especially important when the same module is used across multiple environments.

## 4. Stage 3: Generate a Plan and Understand Impact

A plan describes the changes the tool intends to perform after reconciling the configuration with state and data read from providers. This is the central piece of evidence to review before apply.

With Terraform:

~~~bash
terraform plan -out=tfplan
terraform show -no-color tfplan
~~~

The first command creates a plan file that can be used for the apply step. The second command displays its contents for reviewers to read. Both the plan file and the displayed output must be protected because they may contain sensitive data.

### 4.1. Understand Change Symbols

Plan output typically distinguishes:

| Symbol | Common Meaning | What to Examine |
| --- | --- | --- |
| + | Create resource | Does the new resource match the intended environment, permissions, and cost? |
| ~ | Update in-place | Which attributes change and is there any runtime impact? |
| - | Destroy resource | Will it cause data loss or service disruption? |
| -/+ | Destroy and then recreate | Will there be downtime, ID changes, or data loss? |
| +/- | Create new then destroy old for replacement | Are quota and capacity sufficient to run both concurrently during transition? |
| <= | Read data source | Do the read values change any dependent resources? |

Exact symbols can vary by tool and context. Reviewers need to read attribute details, replacement reasons, and dependencies instead of looking only at total resource counts.

### 4.2. Questions When Reviewing a Plan

Reviewers should verify:

- Is the plan targeting the correct backend, workspace, account, and environment?
- Are the resources being created, updated, replaced, or destroyed within the requested scope?
- Are there any unexpected destroy or replace operations?
- Are there changes to access permissions, firewalls, networking, encryption, or data policies?
- Are there default value changes that increase cost or alter availability?
- Are dependencies and operation ordering reasonable?
- Is the provider proposing changes due to drift or a version change?
- Are there any unmanaged resources or unknown results?

A plan with few changes does not automatically mean it is safe. A single-line change in a network policy or IAM permission can have a greater impact than dozens of newly created auxiliary resources.

### 4.3. Risk Classification

Teams can categorize changes to determine the required level of review and approval:

| Risk Level | Example | Suggested Controls |
| --- | --- | --- |
| Low | Adding tags, updating descriptions, or non-critical experimental resources | Standard review and automated checks |
| Medium | Changing compute, application configuration, internal rules, or capacity | Technical owner review, plan review, and smoke tests |
| High | Changing IAM, perimeter networking, encryption, databases, backups, or critical production resources | Specialized review, policy checks, additional approval, and recovery plan |
| Very High | Deleting data, replacing databases, changing network boundaries, or broad administrative privilege changes | Impact assessment, backup/restore, change window, and regulatory/policy approval |

Specific classification levels must follow organizational policy. Risk labels can be assigned automatically based on resource type or changed attributes, but accountable owners still need to examine the context.

## 5. Stage 4: Approve the Change

Approval is the decision to accept a specific plan in a specific environment. Approvers need sufficient information to understand scope, impact, risk, and remediation options if deployment fails.

### 5.1. Required Evidence

An approval request should link to:

- The checked commit or source code version.
- The environment, backend, and state scope.
- Terraform, provider, and module versions.
- The protected plan file and its rendered output.
- Results from format, validate, lint, security scans, and policy checks.
- A summary of resources to be created, updated, replaced, and destroyed.
- Risk level, deployment timing, and expected impact.
- Backup, rollback, or recovery plans when needed.

If the change affects data or access permissions, it must clearly state which data may be affected, which permissions are added/removed, and how to verify after deployment.

### 5.2. Separation of Duties

In critical environments, the change author should not be the only person approving and applying that change. Roles can be separated as:

- The proposer is responsible for explaining the intent and source code.
- The reviewer inspects quality, the plan, and the impact.
- The approver confirms that the risk aligns with policy.
- The pipeline uses a controlled deployment identity to apply.

For low-risk changes, organizations may use a lighter review mechanism. For production or destructive operations, stricter approval conditions are required.

### 5.3. Approval Must Bind to the Exact Plan

A common mistake is reviewing a plan and then having the pipeline generate a different plan to apply. The new plan may differ from the approved content if state, inputs, or resources changed.

With Terraform, the plan file can be saved as a protected artifact and that exact file used in the apply step:

~~~bash
terraform apply tfplan
~~~

The artifact must be linked to the commit, environment, and tool version. Only appropriately authorized users or jobs should be allowed to download and use it.

A plan can become stale if state changes after it was created. Terraform may refuse to apply an outdated plan. In that case, a new plan must be generated, re-reviewed, and re-approved according to policy. Stale warnings should not be bypassed, nor should a new plan be automatically generated and applied without a corresponding review step.

## 6. Stage 5: Apply Changes in a Controlled Manner

Apply is when the tool sends operations to platform APIs. This stage can incur costs, modify permissions, disrupt services, or delete data.

Before applying, verify:

- The exact approved plan and exact commit.
- The exact environment, backend, and state.
- The plan is not stale and inputs have not changed.
- No other process is currently applying to the same state.
- The pipeline identity has least-privilege and properly scoped permissions.
- Approval conditions and change windows remain valid.

With Terraform, if a saved plan was created and that exact plan was reviewed, use:

~~~bash
terraform apply tfplan
~~~

Do not pass additional variables or regenerate the plan in a way that alters the approved content. If inputs need to change, a new plan must be generated and reviewed again.

### 6.1. State Locking and Concurrency

State locking prevents multiple concurrent processes from writing to the same state when supported by the backend. Let the tool manage locks through its official mechanism. Do not manually delete a lock just because a job shows a failure; first verify that the lock-holding process has terminated and no operations remain running.

If multiple environments share a backend, design state keys or workspaces to reduce conflicts and clearly define boundaries. Two pipelines should not be allowed to apply to the same state simply because they run on two different branches.

### 6.2. Monitoring During Apply

Pipelines must capture activity logs, step statuses, and exit codes. Logs must be sufficient for diagnosis but must never record secrets, tokens, or sensitive data.

If apply fails partway through, some resources may already have been created or updated. Never assume all changes automatically rolled back. Preserve state and logs, read the actual state, generate a new plan, and then decide whether to continue or recover.

## 7. Stage 6: Post-Apply Verification

When the tool reports that apply succeeded, it indicates that the operations tracked by the tool completed based on returned API responses. It does not prove that the application works correctly or that all operational requirements are met.

Verification should consist of multiple layers:

### 7.1. Infrastructure State Verification

- Re-read resource state via provider or API.
- Confirm IDs, regions, sizes, networking, tags, and security attributes.
- Verify access permissions, encryption, backups, and logging.
- Confirm resources have reached a ready state.
- Check for unexpected changes or newly introduced drift.

### 7.2. Functional and Connectivity Verification

- Run smoke tests on endpoints or health checks.
- Verify DNS, routes, firewalls, and security groups.
- Verify connectivity to databases, queues, storage, and dependencies.
- Run integration tests or verify critical business flows.
- Confirm the application uses the correct environment configuration and secrets.

### 7.3. Operational Readiness Verification

- Have monitoring and alerting detected the new resources?
- Are logs and metrics being collected?
- Are backups configured and restorable?
- Are access permissions assigned to the right accountable teams?
- Are costs and quotas within limits?
- Are documentation, inventory, and version metadata available for traceability?

Verification results should be recorded alongside the commit, plan, environment, and deployment timestamp. If checks fail, the environment should be marked as failing or requiring investigation; success should not be reported based solely on the apply exit code.

## 8. Handling Post-Deployment Check Failures

When a check fails, first identify which layer the error belongs to:

| Symptom | Layer to Inspect | Remediation Approach |
| --- | --- | --- |
| Resource does not exist or has wrong attributes | IaC, provider, API, and state | Read state, query API, generate a new plan |
| Instance created but service not ready | OS, bootstrap, dependencies | Check logs, readiness, permissions, and startup order |
| Application cannot connect to database | Network, DNS, secrets, and app config | Check endpoints, routes, firewalls, identity, and credentials |
| Overly broad access permissions | IAM or policy | Restrict permissions, re-review policy, and verify behavior |
| Apply stopped midway | Provider, API, state, and dependencies | Identify changed resources, refresh/plan, and recover safely |
| New plan differs from approved plan | State, inputs, or dependencies changed | Stop apply, generate a new plan, and re-review |

### 8.1. Rollback Is Not Always a Reverse Apply

Some changes can be reversed by restoring the previous configuration. However, database changes, data deletions, resource replacements, or secret rotations may not be trivially reversible.

Before rolling back, check:

- Does the old resource still exist or has it been deleted?
- Has data changed or been lost?
- Is the old application version compatible with the current schema?
- Are old credentials still valid?
- Are valid backups or snapshots available?
- Will rolling back cause additional downtime or user impact?

For high-risk changes, recovery procedures must be defined before apply. Options include phased replacement deployments, keeping the old version running during transition, or restoring from backups according to a runbook.

### 8.2. Retry and Reconciliation

If an error is transient, bounded retries with backoff may be appropriate. If it is unknown whether an API completed an operation, query the resource before resending a create request. For partial failures, reconcile state with the platform and generate a new plan.

Do not blindly rerun apply. Safety depends on operation idempotency, provider behavior, API semantics, and side effects inside scripts or provisioners.

## 9. Designing the Workflow in CI/CD

A pipeline can be split into two main flows: checks on pull requests and deployment after changes are approved.

### 9.1. Pull Request Flow

When a pull request is opened, the pipeline can:

1. Checkout the commit under review.
2. Install the exact tool version and initialize dependencies in lockfile readonly mode.
3. Run format, validate, lint, secret scanning, and policy checks.
4. Generate a plan for permitted validation environments.
5. Store the plan and rendered output as restricted-access artifacts.
6. Post a summary of changes and check results to the review request.
7. Require review from accountable owners based on risk level.

Pull requests from untrusted sources should not receive production credentials or state write permissions. If a plan is needed, use a read-only identity or an isolated test environment in accordance with policy.

### 9.2. Deployment Flow

After merge or approval:

1. Confirm the commit and target environment.
2. Retrieve the plan artifact matching the commit, environment, and tool version.
3. Verify the plan is still valid; if stale, generate a new plan and require re-review.
4. Wait for the approval gate per policy.
5. Apply the plan using a protected deployment identity.
6. Run infrastructure verification, smoke tests, and integration tests.
7. Save results, metadata, and deployment evidence.
8. Report status via authorized internal channels.

~~~mermaid
flowchart LR
    A["Pull request"] --> B["Format / Validate / Scan"]
    B --> C["Plan and policy check"]
    C --> D["Review"]
    D --> E["Merge"]
    E --> F["Approval gate"]
    F --> G["Apply saved plan"]
    G --> H["Post-deploy tests"]
    H --> I["Record evidence"]
~~~

### 9.3. Protecting Artifacts and Evidence

Plan files, state, logs, and check results can contain sensitive information. It is necessary to:

- Restrict read and download permissions on artifacts.
- Set appropriate retention periods.
- Link artifacts to commits and environments.
- Never write secrets into logs or reports.
- Never reuse a plan for another environment or state.
- Store approval evidence and verification results according to policy.

## 10. A Complete Example: Production Network Configuration Change

Suppose a team needs to add a private subnet for a worker service in production.

**Initialize:** the pipeline uses locked Terraform and provider versions, connects to the production backend using the appropriate deployment identity, and confirms the correct state key.

**Validate:** run format, validate, lint, and policy checks. Verify the new CIDR does not overlap with connected networks and routing rules are appropriate.

**Preview:** generate a plan. Review confirms the new subnet is created, the route table is updated, and no existing security groups or subnets are unexpectedly replaced.

**Approve:** the network team confirms address ranges and connectivity; the service owner confirms scope; the production authority approves the plan.

**Apply:** the pipeline applies the exact reviewed saved plan, holds the state lock, and records logs without secrets.

**Verify:** query APIs to confirm the subnet and routes; test that the worker can reach required dependencies; verify firewalls do not open unintended sources; confirm monitoring detects the subnet and related resources.

If the worker cannot connect, the team inspects routes, DNS, firewalls, and permissions before making further changes. Do not delete the newly created subnet solely because a smoke test failed without understanding the root cause and deletion impact.

## 11. Principles for a Reliable Workflow

- **Single authoritative code source:** reviewed commits are the source describing changes.
- **Versioned dependencies:** CLI, providers, and modules are controlled to reduce variance across runs.
- **Bounded state:** backends, workspaces, or state keys must bind to the exact environment.
- **Traceable plans:** plans link to commit, inputs, environment, and tool version.
- **Risk-based review:** changes to permissions, networking, data, and critical resources require proportional controls.
- **Artifact-bound approval:** apply the exact approved plan; stale plans must be regenerated and re-reviewed.
- **Least-privilege identity:** pipelines only hold permissions needed for the current step.
- **Post-apply verification:** verify both infrastructure and live services.
- **Prepared recovery:** backups, runbooks, and partial-failure handling must be defined upfront for high-risk changes.
- **Complete evidence:** retain check results, approvals, versions, and post-deployment state for auditability.

## 12. Checklist Before, During, and After a Change

**Before generating a plan**

- Are the commit, environment, backend, and state correct?
- Are tool, provider, and module versions locked?
- Are inputs and secrets provided from approved sources?
- Have format, validate, lint, scan, and policy checks passed?

**Before approval**

- Does the plan explain every create, update, replace, and destroy operation?
- Are there changes affecting permissions, networking, data, cost, or availability?
- Are there any unexplained dependencies or drift?
- Is the plan artifact protected and bound to the right commit/environment?
- Are backup, rollback, or recovery plans ready?

**Before apply**

- Is the plan still valid and identical to what was approved?
- Are state locking and concurrency conditions controlled?
- Does the deployment identity have the right permissions and scope?
- Are the change window and approval gate still valid?

**After apply**

- Are resources in the expected state and with the intended attributes?
- Do connectivity, health checks, and functional tests pass?
- Are security policies, logging, backups, and monitoring working?
- Have state, inventory, and deployment evidence been updated?
- Is there any drift or unexpected resource requiring investigation?

## Conclusion

The IaC change workflow moves from execution environment initialization, configuration validation, plan generation and review, approval, and apply to post-deployment verification. Each step provides a distinct type of evidence and control. The plan reveals expected impact; approval accepts the risk; apply executes the change; and post-deployment checks confirm the actual system meets requirements.

A reliable CI/CD workflow keeps tool and dependency versions consistent, protects state and plans, limits pipeline permissions, applies the exact approved plan, and prepares handling procedures for partially completed changes. When outcomes are verified and recorded alongside commit, environment, and version metadata, teams can deploy infrastructure with control and traceability across the entire change lifecycle.
