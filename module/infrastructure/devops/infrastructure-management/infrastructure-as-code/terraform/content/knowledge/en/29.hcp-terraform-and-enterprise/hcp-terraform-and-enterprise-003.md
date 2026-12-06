# Choosing Workflows via VCS, CLI, or API

HCP Terraform and Terraform Enterprise provide workspaces, remote state, run orchestration, policy controls, and integration with development systems. When introducing Terraform into a team workflow, you must choose how a change enters a run: through a Version Control System (VCS), via Terraform CLI, or via the API. Each workflow suits a different source-management pattern, automation level, and operational responsibility.

A VCS-driven workflow fits when a Git repository is the source of truth and every commit or pull request needs validation and review before apply. A CLI-driven workflow fits when engineers or pipelines want to trigger runs with familiar Terraform commands while still using the workspaces, state, and remote execution of HCP Terraform/Enterprise. An API-driven workflow fits when another orchestration system needs to create configuration versions, trigger runs, monitor status, and handle approvals under a custom flow.

These three trigger methods form one axis of choice. Execution mode is a separate axis: a run can execute on a remote worker, a local CLI, or an agent inside a private network depending on workspace settings and deployment capabilities. Do not conflate VCS/CLI/API with remote/local/agent.

After this lesson, learners can:

- Distinguish VCS-driven, CLI-driven, and API-driven workflows.
- Select a workflow based on source of truth, review process, and automation level.
- Connect a workspace to a repository, branch, and working directory.
- Configure Terraform CLI to work with an HCP Terraform/Enterprise workspace.
- Understand how the API creates configuration versions, runs, and tracks status.
- Distinguish workflow triggers from remote, local, and agent execution modes.
- Manage API tokens, VCS connections, and provider credentials for their intended purposes.
- Organize approvals, policy checks, concurrency, and auditing.
- Design workflow transitions without losing state or altering resource ownership.

## 1. Three workflows solving the same problem

A Terraform run needs source configuration, input variables, provider credentials, backend state, and a decision on whether to apply. HCP Terraform/Enterprise can receive these elements in multiple ways.

| Workflow | How it triggers | Typical configuration source | Suitable when |
| --- | --- | --- | --- |
| VCS-driven | Push/merge commit or pull request in VCS triggers a run. | Git repository connected to the workspace. | Git is the source of truth, needing speculative plans and pull request reviews. |
| CLI-driven | User or pipeline runs `terraform plan`/`apply`. | Working directory on a machine or CI runner. | Want to keep CLI experience, existing scripts, and control runs from pipelines. |
| API-driven | System calls the Terraform Cloud/Enterprise API. | Uploaded configuration version or API-referenced configuration source. | Orchestration is needed from a portal, release system, or platform automation. |

Workflows can coexist within an organization, but each workspace should have a clear workflow owner and trigger rules. Avoid letting VCS webhooks, CLI pipelines, and an API service all trigger changes on one state without concurrency and ownership policies.

## 2. Workspace is the primary operational unit

In HCP Terraform/Enterprise, a workspace is usually tied to a single root module and separate state. A workspace holds or references settings such as:

- Terraform version and provider requirements.
- Execution mode and agent pool if using an agent.
- VCS repository, branch, working directory, and trigger patterns if VCS-driven.
- Variables and variable sets.
- Run settings such as auto-apply, speculative plans, and apply requirements.
- Policy sets, run tasks, and notifications if configured.
- Permissions, team access, and project membership.
- State history, run history, and audit information.

A workspace is not just a Git directory. It is an operational boundary tied to state, access permissions, and run history. Before choosing a workflow, determine who owns the workspace, which state it manages, and how changes enter it.

### Do not confuse workspace with execution mode

The workflow determines how new configurations are delivered to the workspace. The execution mode determines where Terraform executes:

| Execution mode | Where Terraform runs | Common use case |
| --- | --- | --- |
| Remote | Worker managed by HCP Terraform/Enterprise. | Want centralized runs, stored logs/run history, and platform-managed execution. |
| Local | Engineer's machine or CI runner running Terraform CLI. | Need execution on the runner while still using platform workspace/state. |
| Agent | Organization-operated agent inside a private network. | Runner needs access to private networks, internal endpoints, or outbound-restricted environments. |

A CLI-driven workspace can use remote execution; VCS-driven workspaces also commonly run on remote workers or agents; API-driven workflows create runs using the execution mode configured on the workspace. Decide these two axes independently.

## 3. How does a VCS-driven workflow work?

A VCS-driven workflow connects a workspace to a repository. On matching commits or pull requests, HCP Terraform/Enterprise receives the change, creates a run, and surfaces plan results for team review.

```mermaid
flowchart TD
    A[Developer changes Terraform] --> B[Push branch / open pull request]
    B --> C[VCS integration event]
    C --> D[Workspace selects configuration]
    D --> E[Speculative plan]
    E --> F[Policy / run tasks / review]
    F --> G{Merge and approval?}
    G -- No --> H[Revise or close change]
    G -- Yes --> I[Queue confirmed run]
    I --> J[Apply after required checks]
    J --> K[State and run history updated]
```

Typical flow:

1. An engineer creates a branch and edits HCL.
2. A pull request is opened.
3. VCS sends an event to HCP Terraform/Enterprise.
4. The workspace creates a speculative plan to preview changes.
5. Reviewers inspect the plan, policy checks, and run tasks.
6. The pull request is merged under branch protection.
7. The workspace creates a confirmed run from the merged commit.
8. Apply runs automatically or after approval depending on configuration.
9. State and run history are updated.

### Advantages

- Git commits and pull requests provide a clear audit trail.
- Code and plan are reviewed in the same process.
- Branch protection and required status checks can be enforced.
- Workspaces automatically detect changes in the repository.
- Easy to standardize modules, naming, reviews, and releases.

### Limitations and things to manage

- Must maintain VCS integration, OAuth/app authorization, and webhooks.
- Repository layout, working directory, and branch must match the workspace.
- Monorepos need trigger patterns or workspace mapping to avoid redundant runs.
- Pull requests from forks and untrusted branches must have restricted permissions.
- Configuration changes outside Git, such as workspace variables, still require separate auditing.

## 4. Connecting a workspace to VCS

A VCS-driven workspace typically needs configuration for:

- VCS provider and repository.
- Tracked branch.
- Working directory containing the root module.
- Terraform version.
- Trigger patterns or path filters if the repository holds multiple modules.
- Pull request speculative plans.
- Auto-apply or approval requirements.
- VCS connection permissions and webhook status.

Repository example:

```text
infrastructure/
├── modules/
│   ├── network/
│   └── application/
└── environments/
    ├── dev/network/
    │   ├── main.tf
    │   └── variables.tf
    ├── staging/network/
    └── production/network/
```

The `network-production` workspace can track branch `main` and working directory `infrastructure/environments/production/network`. If the working directory is wrong, Terraform may fail to find the root module or the workspace may plan from an unintended configuration.

### Monorepos and trigger patterns

In a monorepo, one commit can modify multiple root modules. You can create separate workspaces per environment/component and configure trigger patterns so only affected workspaces run.

Example:

| Workspace | Working directory | Trigger path |
| --- | --- | --- |
| `network-dev` | `infrastructure/environments/dev/network` | `infrastructure/modules/network/**`, `infrastructure/environments/dev/network/**` |
| `network-prod` | `infrastructure/environments/production/network` | `infrastructure/modules/network/**`, `infrastructure/environments/production/network/**` |
| `app-prod` | `infrastructure/environments/production/application` | `infrastructure/modules/application/**`, `infrastructure/environments/production/application/**` |

Trigger patterns must reflect module dependencies. If a shared module changes, every workspace consuming it may need a plan. If filters omit paths, an important change may fail to trigger a necessary workspace.

### VCS connection vs. API token

A VCS connection uses OAuth or a Git app integration so HCP Terraform/Enterprise can read repositories and receive events. An API token authenticates clients calling the Terraform platform API or Terraform CLI. These two credentials serve different purposes and should not substitute for each other.

## 5. Speculative plans and pull request reviews

A speculative plan is a review-oriented plan, typically created from a pull request or an unconfirmed change. It lets reviewers see which resources would be created, updated, replaced, or destroyed before merging.

A review process should verify:

- Are the workspace and environment correct?
- Is the plan reading the right state?
- Are any resources unexpectedly destroyed or replaced?
- Are IAM, network, database, and encryption changes carefully reviewed?
- Do policy checks pass?
- Do run tasks or cost estimation raise warnings?
- Are input variables set correctly for the environment?

A speculative plan does not modify state and is not equivalent to a confirmed apply. After merging, the workspace must create a confirmed run from the selected source revision per the workflow.

### Do not use an old plan after source or state changes

A plan is bound to the configuration, state, and context at the time it was generated. If commits, variables, state, or dependencies change, the old result may no longer apply. Generate a new plan and review it again before applying.

## 6. Auto-apply and approval in a VCS workflow

Workspaces can be configured to auto-apply when a run meets criteria, or require an authorized person to confirm the apply. The choice depends on risk and change management processes.

| Apply mode | Suitable for | Required controls |
| --- | --- | --- |
| Auto-apply | Dev or low-risk changes with strong testing. | Branch protection, policy checks, workspace permissions, and concurrency. |
| Manual apply | Production or high-impact changes. | Reviewers, approvals, run visibility, and change record process. |
| Policy-gated | Organizations with mandatory security/cost/compliance rules. | Policy sets, exception process, and auditing. |

Auto-apply does not mean skipping code review. Manual apply also does not guarantee safety if reviewers do not inspect the plan or approvers hold overly broad permissions. Combine permissions, policies, and change processes.

## 7. What is a CLI-driven workflow?

A CLI-driven workflow allows engineers or pipelines to use Terraform CLI to trigger runs on an HCP Terraform/Enterprise workspace. Instead of the workspace triggering automatically from VCS commits, CLI commands upload the configuration and request plan/apply in the workspace.

A typical `cloud` block configuration:

```hcl
terraform {
  cloud {
    organization = "example-platform"

    workspaces {
      name = "network-staging"
    }
  }
}
```

Alternatively, workspaces can be selected by tags if the organization uses an appropriate mapping convention:

```hcl
terraform {
  cloud {
    organization = "example-platform"

    workspaces {
      tags = ["network", "staging"]
    }
  }
}
```

Do not configure both `name` and `tags` inside the same workspace selection. Use one selection method and ensure it resolves to the intended workspace.

Initialize and run:

```bash
terraform init
terraform workspace show
terraform plan
terraform apply
```

With remote execution, the CLI sends the request to the workspace; plan and apply run on the platform's workers. Engineers still run familiar commands while state and run history are managed centrally.

### CLI-driven does not mean local state

When configuring a Terraform `cloud` block or suitable remote backend, the HCP Terraform/Enterprise workspace manages state. CLI is the run trigger method; execution mode decides whether Terraform actually runs locally, on a remote worker, or on an agent.

### Selecting workspaces unambiguously

If using workspace tags, ensure only one workspace matches the tag selection. If multiple workspaces match, selection may become ambiguous or produce unintended results. For production, an explicit workspace name generally makes review and auditing clearer.

## 8. Authenticating Terraform CLI with HCP Terraform/Enterprise

Terraform CLI needs an API token to interact with HCP Terraform/Enterprise. On a personal machine, `terraform login` can open an authentication flow to save credentials into the CLI credentials file.

```bash
terraform login
```

In CI, avoid interactive browser prompts. Provide tokens through a secret manager or protected CI secret mechanism and pass them into the environment in a CLI-supported way. For HCP Terraform, the `TF_TOKEN_app_terraform_io` environment variable can be used; Terraform Enterprise uses the corresponding hostname following the CLI's token environment variable convention.

Tokens should be:

- Scoped to the user/team and required workspace permissions.
- Stored in a secret store, never committed to Git.
- Never printed to logs or placed in artifacts.
- Rotated and revoked when workflows or users no longer need them.
- Separated into automation tokens distinct from personal tokens whenever possible.

An API token authenticates the CLI to the Terraform platform. It does not replace provider credentials used to call AWS/Azure/GCP APIs. Provider credentials can be configured separately or issued by the platform via dynamic credentials/OIDC if supported by the workspace and provider.

## 9. CLI workflows in CI/CD

A CLI-driven workflow fits when an organization already has pipelines standardizing formatting, validation, testing, planning, approval, and applying.

Conceptual pipeline example:

```yaml
steps:
  - name: Checkout
    uses: actions/checkout@v4

  - name: Setup Terraform
    uses: hashicorp/setup-terraform@v3

  - name: Terraform init
    run: terraform init -input=false

  - name: Terraform validate
    run: terraform validate

  - name: Terraform plan
    run: terraform plan -input=false

  - name: Wait for approval
    run: echo "Approval is handled by the protected deployment environment"

  - name: Terraform apply
    run: terraform apply -input=false -auto-approve
```

This is only a skeleton. With HCP Terraform/Enterprise, approvals and applies can occur via the run UI/API or CLI depending on workspace settings and procedures. Do not add `-auto-approve` if the process requires a reviewer to confirm the apply. CI must pause and wait for real approval rather than substituting a placeholder command.

### When is CLI-driven suitable?

- Existing pipelines already manage releases and approvals.
- You want the same scripts across multiple environments.
- Terraform needs to run from an internal runner or agent.
- Runs need to trigger on a schedule or from another build system.
- You want to transition incrementally from local state to remote workspaces while keeping the CLI workflow.

### What to avoid

- Using unrestricted personal API tokens in CI.
- Accidentally running local execution when remote execution was expected.
- Running `apply -auto-approve` bypassing required policies/approvals.
- Running multiple pipelines concurrently against the same workspace without concurrency control.
- Using ambiguous workspace selection.
- Saving plans/state or CLI credentials in public artifacts.

## 10. What is an API-driven workflow?

An API-driven workflow lets another system drive the run lifecycle through the Terraform platform API. For example, an internal portal receives environment creation requests, a release orchestrator deploys multiple workspaces in order, or a service automatically triggers a run after artifact approval.

An API-driven workflow typically includes:

1. Identifying the target workspace.
2. Creating or selecting a configuration version.
3. Uploading the source configuration if needed.
4. Creating a run linked to the configuration version and workspace.
5. Polling/tracking the status of plan, policy checks, and run tasks.
6. Waiting for approval if the run requires confirmation.
7. Applying or discarding the run per process.
8. Recording the run ID, commit, actor, and result in the calling system.

```mermaid
sequenceDiagram
    participant P as Platform portal / orchestrator
    participant API as HCP Terraform API
    participant W as Workspace
    participant R as Run worker
    P->>API: Create/select configuration version
    API-->>P: Configuration version ID and upload URL
    P->>API: Upload configuration archive
    P->>API: Create run for workspace
    API->>W: Queue run
    W->>R: Execute plan
    R-->>API: Plan and policy results
    API-->>P: Run status / plan summary
    P->>API: Confirm apply or discard after approval
    API->>R: Apply approved run
    R-->>API: Final status and state update
    API-->>P: Completion result
```

API-driven does not always require uploading source every time. Systems can use configuration versions created from VCS or an existing upload flow. What matters is that runs are created, monitored, and orchestrated via the API rather than relying on direct CLI interaction.

## 11. API objects to understand

Exact API resource names can vary by API version, but core concepts typically include:

| Object | Role |
| --- | --- |
| Organization | Administrative and resource boundary for the organization. |
| Project | Group of workspaces by application or operational unit if used. |
| Workspace | State, variables, settings, permissions, and run history of a root module. |
| Configuration version | Source configuration version attached to a run. |
| Run | One plan/policy/apply cycle for a workspace. |
| Plan | Evaluation output of proposed changes. |
| Apply | Execution phase applying changes after criteria are met. |
| Variable / variable set | Inputs for a workspace or group of workspaces. |
| Policy check / run task | Additional checks during the run lifecycle. |

API clients should store returned IDs rather than guessing IDs from names. Workspace name and workspace ID are two distinct concepts; API endpoints typically require the ID.

## 12. API authentication and token protection

API clients typically authenticate with a bearer token in the header. Example request structure:

```bash
curl \
  --header "Authorization: Bearer $TFC_TOKEN" \
  --header "Content-Type: application/vnd.api+json" \
  https://app.terraform.io/api/v2/organizations/example-platform/workspaces
```

`TFC_TOKEN` is a placeholder supplied via a secret manager or secure environment. Do not put literal tokens in scripts, command history, repositories, or logs.

### Choosing a token type

The platform may provide user tokens, team tokens, or automation tokens depending on edition/configuration. Choose a token by actor and scope:

- User tokens fit individual actions audited by user.
- Team tokens fit automation acting on behalf of a team if permissions are properly scoped.
- Automation/service account tokens if supported by the platform and organizational policy.

Do not use an administrator's personal token for every service. Tokens should have expiration/rotation policies, least-privilege permissions, and a clear owner.

### Do not confuse API tokens with provider credentials

An API token lets you call the Terraform platform API or CLI. It does not necessarily grant providers permission to create cloud resources. HCP Terraform/Enterprise can use workspace credentials, dynamic provider credentials, or agent identities to grant separate provider permissions.

## 13. Creating configuration versions and runs

With an API-driven workflow, a client can create a configuration version for a workspace, receive upload details, send the source archive, and create a run referencing that configuration version.

Conceptual sequence:

```text
1. POST /workspaces/{workspace_id}/configuration-versions
2. Upload source archive to the returned upload URL
3. POST /runs with workspace and configuration-version references
4. GET /runs/{run_id} until a terminal status is reached
5. Confirm apply or discard according to approval policy
```

These endpoints are illustrative to describe the lifecycle, not a complete script. Clients must follow the JSON:API schema, upload URL, content type, and return statuses of the API version in use.

### What should the source archive contain?

The archive should contain the root module and required local modules/files, while excluding:

- `.terraform/` cache.
- State files or backup state.
- Saved plans.
- API tokens, provider secrets, or private keys.
- Local files unrelated to the source configuration.

If module sources live in another repository or use a registry, the configuration must reference the right version and required credentials. Never bundle secrets into the archive.

### Idempotency and retries

An API client may hit a timeout after the server has already accepted a request. Blindly resending the run-creation request can create two runs for the same change. Clients should record request/run identifiers, check status before retrying, and use idempotency mechanisms if supported by the API endpoint.

Do not automatically retry apply or approval calls without knowing the current run state. Query the run first and determine whether it is queued, planning, policy checking, awaiting confirmation, applying, or finished.

## 14. Monitoring runs and orchestrating approvals via API

Calling systems should treat a run as a state machine rather than simply waiting on one successful HTTP response.

General states may include:

- Run created or queued.
- Plan in progress.
- Policy checks or run tasks running.
- Run awaiting apply confirmation.
- Apply in progress.
- Run completed or canceled.
- Run errored or discarded.

Exact state names depend on the API and platform version. Clients should read the actual status, plan/apply status, and associated diagnostics rather than hard-coding an incomplete list.

### Approvals must bind to a specific run

An approval record should include:

- Workspace ID and environment.
- Run ID.
- Commit/configuration version.
- Plan summary or artifact reference.
- Approver and timestamp.
- Change request/ticket.
- Confirm or discard decision.

If a new run is created after approval, do not reuse the old approval. The new plan may contain different changes.

## 15. Choosing a workflow by need

| Criterion | VCS-driven | CLI-driven | API-driven |
| --- | --- | --- | --- |
| Trigger source | Commit/PR event | CLI command | Orchestration system |
| Source of truth | Git repository | Working directory/CI artifact or repo | API-managed configuration version |
| Primary review | Pull request and run UI | CI job, CLI output, and run UI | Portal/orchestrator and run API |
| Automation | Built-in with VCS | Scripts/pipelines | Highly customizable |
| Monorepo fit | Yes, needs mapping/trigger patterns | Yes, pipeline selects root module | Yes, orchestrator selects workspace/config version |
| Operational complexity | Low to medium once integrated | Medium | Higher, requires managing API lifecycle and retries |
| Audit | Commits, PRs, and run history | CI run, actor, and workspace run | API caller, run ID, and orchestration system |
| Typical use case | Infrastructure as code reviewed via Git | Existing pipelines wanting Terraform CLI | Self-service portal or multi-workspace orchestration |

### Choose VCS-driven when

- Git is the source of truth for Terraform configuration.
- Every change needs a pull request and review.
- You want speculative plans tied to commits.
- You want HCP Terraform/Enterprise to watch branches and trigger runs automatically.
- The team can manage VCS app/OAuth connections and branch protections.

### Choose CLI-driven when

- The team already has standard pipelines and wants to keep external orchestration.
- Scripts generate configurations or select workspaces using custom logic.
- Engineers need to run Terraform commands directly while wanting remote state/run management.
- Runners or agents inside an internal network are needed.
- You want an incremental migration from local workflows to centrally managed workspaces.

### Choose API-driven when

- An internal portal provisions workspaces or infrastructure requests from forms.
- A release orchestrator must deploy multiple workspaces in dependency order.
- Systems must update run status in tickets or a service catalog.
- Configuration versions and approvals require custom control logic.
- High run volume requires integration with platform automation.

Do not choose the API merely to invoke `terraform plan` from a script. If the CLI meets the need, CLI-driven usually leaves fewer components to maintain yourself.

## 16. Combining multiple workflows without losing ownership

An organization can use VCS-driven for product modules, CLI-driven for legacy pipelines, and API-driven for self-service. However, each workspace must designate a clear primary workflow to avoid multiple sources changing the same state.

Example:

| Workspace | Primary workflow | Actor | Apply permission |
| --- | --- | --- | --- |
| `network-dev` | VCS-driven | GitHub Actions integration | Auto-apply after checks. |
| `network-prod` | VCS-driven | GitHub Actions integration | Manual approval. |
| `sandbox-request` | API-driven | Internal platform service | Approval in portal. |
| `legacy-database` | CLI-driven | Release pipeline | Protected deployment job. |

If a workspace needs to move from CLI-driven to VCS-driven:

1. Confirm the current root module and corresponding commit.
2. Confirm state/backend and resource ownership.
3. Connect the repository, branch, and working directory.
4. Disable or block the old CLI pipeline from triggering runs during transition.
5. Create a speculative plan from VCS and compare against expected state.
6. Confirm there is no unintended state migration or resource replacement.
7. Shift run trigger responsibility to the VCS workflow.
8. Document the owner and rollback procedure.

Do not create a new workspace and re-import every resource just to change workflows if the existing workspace/state can be kept. Workflow is how runs are triggered; changing workflows does not itself require moving state.

## 17. Execution modes: remote, local, and agent

After choosing the workflow, choose where Terraform executes.

### Remote execution

HCP Terraform/Enterprise workers perform init, plan, and apply. Advantages:

- Centralized, managed runtime environment.
- Run logs, state, and policy checks tied to the workspace.
- Not every engineer needs the same toolset installed to apply.
- Easy to enforce versions, variables, team permissions, and run controls.

Limitations:

- Workers need access to provider APIs and module sources.
- Connecting to private endpoints may require agents or network integration.
- Provider credentials must be managed via workspace/dynamic credentials.

### Local execution

Terraform CLI runs on a user's machine or CI runner while the workspace can still manage remote state. Ensure the runner has the right Terraform/provider versions, credentials, and network access. Local execution does not have the same isolation as organization-controlled remote workers.

### Agent execution

Agents run inside infrastructure controlled by the organization with access to private networks or internal services. HCP Terraform/Enterprise dispatches runs to an agent pool per workspace configuration.

Agents need:

- Installation and registration to the correct organization/agent pool.
- Minimal network access to the platform and required APIs.
- Credentials via workload identity/secret management.
- Patching, monitoring, and isolation from untrusted workloads.
- Capacity/concurrency suited to run volume.

An agent is not a separate workflow trigger. Workspaces can still be triggered via VCS, CLI, or API and then executed on an agent.

## 18. Variables and secrets across workflows

Variables can be passed from VCS/CLI/API or managed directly in workspaces/variable sets. Define which source is authoritative so the same variable does not have competing values.

Classification example:

| Variable type | Examples | Management approach |
| --- | --- | --- |
| Terraform input | `environment`, `region`, `instance_type` | Workspace variables or variable sets. |
| Environment-specific value | `vpc_cidr`, `account_id` | Variable set by project/environment. |
| Provider credential | Cloud role federation, workload identity | Dynamic credentials/OIDC or secret manager. |
| Terraform platform token | CLI/API token | CI secret store or token credentials helper. |
| Sensitive application value | Database password, API key | Secret manager; avoid placing in Terraform state. |

Marking a variable `sensitive` masks some UI output but does not remove the value from state or plans. Avoid placing secrets in VCS, source archives, command lines, or API request logs.

### VCS, CLI, and API do not remove secret-protection requirements

VCS-driven workspaces still need provider credentials. CLI-driven workspaces still need API tokens and provider identities. API-driven workflows need platform API tokens and provider identities for runs. Separate these credentials by purpose and permission.

## 19. Policies, run tasks, and approvals

HCP Terraform/Enterprise can integrate pre-apply controls such as policy enforcement, run tasks, cost estimation, or approval workflows depending on edition/configuration.

Controls should be placed at appropriate points:

- **Pull request review:** inspect HCL changes and speculative plans.
- **Policy checks:** verify security/compliance requirements like encryption, public exposure, or resource types.
- **Run tasks:** call external systems to check or record information.
- **Cost estimation:** assess cost impact when enabled.
- **Manual confirmation:** require authorized approval before apply.
- **Post-apply checks:** verify services after changes complete.

Never treat a passing policy as an absolute guarantee. Policies only evaluate defined rules against data available in the run context. Maintain an exception process, policy tests, and audits.

## 20. Concurrency and the run queue

A workspace is typically tied to one state. Multiple runs can be created close together from commits, CLI, and API. The platform manages the run queue and state locking, yet calling API/CI systems still need to handle status and avoid duplicate runs.

Principles:

- Bind CI concurrency groups to workspace/state identity.
- Do not start a second apply while a prior run is still unfinished.
- API clients check current run status before retrying run creation.
- Do not discard another team's run without permission and a clear reason.
- Never use `-lock=false` to bypass state contention.
- Verify the source revision of a pending run before approving.
- Handle stale plans by creating a new run.

The run queue protects state consistency but does not resolve logical conflicts between two changes. Teams still need to review release ordering and cross-workspace dependencies.

## 21. Security and access control by workflow

Each workflow requires appropriate credentials:

| Workflow | Platform credential | Provider credential | Risks to restrict |
| --- | --- | --- | --- |
| VCS-driven | Workspace VCS connection; API token if extra automation | Workspace/dynamic credentials | Trusted repositories/branches, workflow edit rights, and VCS app scope. |
| CLI-driven | Terraform CLI API token | Runner credentials or dynamic credentials | Tokens in CI, workspace selection, and local runners. |
| API-driven | Team/service automation token | Credentials provisioned by workspace for the run | Token scope, API orchestration, and retries/idempotency. |

Do not grant organization admin rights to a pipeline just to create runs if a team token or workspace permissions suffice. Similarly, a VCS connection should not be given repository write access if it only needs to read source and receive events.

### Audit trail

Record:

- Who or which system triggered the run.
- Workflow trigger (VCS, CLI, or API).
- Workspace, project, and environment.
- Commit/configuration version.
- Run ID, plan summary, policy results, and apply status.
- Who reviewed/approved.
- API caller/service identity if applicable.
- Timestamp and related change request.

## 22. Transitioning between workflows

Changing workflows usually does not require changing resource addresses or state, though it can alter configuration sources, run triggers, and access permissions.

### From CLI to VCS

- Identify the commit representing the currently applied configuration.
- Connect the repository and exact working directory.
- Select branch and trigger patterns.
- Verify variables, provider credentials, and Terraform version.
- Create a speculative plan and compare with expected state.
- Disable the old CLI pipeline before enabling new auto-triggers.
- Keep the existing workspace/state if ownership has not changed.

### From VCS to API

- Identify the API system that will manage configuration versions.
- Determine whether source archives or VCS configuration versions will be used.
- Create a dedicated API token for the orchestrator.
- Design retries, run polling, approvals, and auditing.
- Ensure VCS webhooks and the API orchestrator do not create duplicate runs.
- Test on a staging workspace before production.

### From API to CLI

- Confirm the CLI runner can reach the right workspace and state.
- Issue a least-privilege CLI API token.
- Move approval logic and status tracking into the pipeline if needed.
- Verify the CLI does not point to local state or a different workspace.
- Turn off the API orchestrator only after the new pipeline is tested.

## 23. Common errors and troubleshooting

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| VCS commit does not create a run | Wrong branch, working directory, webhook, or trigger patterns. | Check VCS connection, branch, and workspace trigger settings. |
| Pull request lacks speculative plan | Workspace has not enabled VCS integration/PR runs or lacks VCS permissions. | Check integration and repository/app permissions. |
| Run uses wrong root module | Wrong working directory or archive root. | Cross-check source layout with workspace configuration. |
| CLI cannot find workspace | Wrong `cloud` block/organization/name/tags or token lacks permission. | Verify workspace selection and CLI credentials. |
| CLI runs locally instead of remotely | Workspace execution mode or backend config differs from expectation. | Check execution mode; separate trigger from execution site. |
| `terraform init` reports token error | Expired API token, missing permissions, or wrong hostname. | Rotate token and inspect credential helper/environment. |
| API creates duplicate runs | Client retried after timeout without querying the previous run. | Store request/run IDs and inspect status before retrying. |
| API configuration upload fails | Bad archive structure, expired upload URL, or wrong content type. | Create a new configuration version and upload valid archive/schema. |
| Run waits too long for confirmation | Approval not completed or actor lacks permission. | Check run status and apply permissions. |
| Run denied by policy | Policy set or run task failed. | Read diagnostics; fix configuration or follow approved exception process. |
| Two workflows both create runs | Missing ownership/concurrency rules across VCS, CLI, and API. | Choose a primary workflow or coordinate runs per workspace. |
| Agent does not pick up runs | Agent pool offline, capacity issue, or wrong workspace mapping. | Check agent health, pool, and network connectivity. |

## 24. Workflow selection and rollout process

1. **Define source of truth:** Git repository, CI workspace, or configuration service.
2. **Identify actors:** developer, CI pipeline, portal, or release orchestrator.
3. **Select trigger:** VCS, CLI, or API based on how changes are initiated.
4. **Select execution mode:** remote, local, or agent based on networking and operations.
5. **Create workspace:** define project, state owner, Terraform version, and permissions.
6. **Configure source:** repository/branch/working directory, CLI `cloud` block, or API configuration version.
7. **Configure variables:** choose workspace variables/variable sets and secret sources.
8. **Configure credentials:** separate VCS connection, Terraform platform token, and provider identity.
9. **Configure review:** speculative plans, policies, run tasks, and approvals.
10. **Configure concurrency:** prevent multiple sources from launching competing runs on the same state.
11. **Test in staging:** verify run triggers, plan, policy, and apply flow.
12. **Record audit:** commit, actor, workspace, run ID, approval, and outcome.
13. **Cut over to production:** enable the planned workflow and retire old triggers under control.
14. **Review periodically:** token permissions, VCS app, agent pool, policies, and workflow ownership.

## 25. Review checklist

**Workflow trigger**

- Does the workspace have one clear workflow owner?
- Is VCS, CLI, or API the primary trigger source?
- Could another workflow create duplicate runs?
- Are source configuration and commit/version traceable?

**Execution**

- Does remote, local, or agent match network and security requirements?
- Are Terraform version and provider lock file controlled?
- Does the agent pool have appropriate health, capacity, and access scope?

**Security**

- Does the VCS connection have least-privilege permissions?
- Do CLI/API tokens have clear scope and ownership?
- Are provider credentials separated from platform tokens?
- Are untrusted pull requests/forks blocked from receiving production credentials?
- Are state, plans, and logs protected?

**Run lifecycle**

- Are speculative plans distinguished from confirmed runs?
- Are policy checks and approvals placed appropriately?
- Do API retries prevent duplicate run creation?
- Is concurrency tied to workspace/state identity?
- Are run IDs, source revisions, and approvers audited?

## Conclusion

VCS-driven, CLI-driven, and API-driven are three ways of feeding configurations into HCP Terraform/Enterprise runs. VCS-driven ties changes to commits and pull requests; CLI-driven preserves the Terraform CLI experience while the workspace manages state and runs; API-driven lets external systems orchestrate configuration versions, runs, and approvals. After choosing the trigger, decide remote, local, or agent execution mode separately. A workflow operates safely only when workspace ownership, credentials, policies, approvals, concurrency, and auditing are designed together. Choosing the simplest approach that satisfies the source of truth and review process reduces self-operated components while keeping runs traceable and controlled.
