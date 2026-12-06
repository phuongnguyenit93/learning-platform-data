# Local Workstations, Automated Runners, and Managed Execution Services

Infrastructure as Code (IaC) can be run on an engineer's local workstation, on an automated task runner in CI/CD, or in a managed IaC execution service. The same configuration can produce different results if execution environments use different tool versions, credentials, input variables, network access, or state.

Therefore, choosing where to run IaC commands is an operational and security decision. An execution environment needs to be reproducible, have least-privilege permissions, reach the required APIs, protect state and secrets, and retain evidence so others can review the results. In the `DEVOPS_IAC_FUNDAMENTALS` module, these principles support dependency management, configuration drift control, and delivering infrastructure changes safely through CI/CD.

## 1. What is an Execution Environment?

An **execution environment** is the machine or service where an IaC tool is launched and processes the configuration. This environment provides the binaries, libraries, variables, identity, network connectivity, and permissions needed to read code, compute plans, call providers or APIs, update state, and record results.

An execution environment typically includes:

- **Tools and versions:** Terraform, OpenTofu, Pulumi, or platform CLIs; provider, plugin, module, and related library versions.
- **Code and input data:** repositories, configuration files, environment-specific variables, lock files, and artifacts passed in by the pipeline.
- **Execution identity:** the user, service account, workload identity, or role that the tool uses to call APIs.
- **Network connectivity:** the ability to reach registries, state backends, cloud APIs, configuration management servers, and internal endpoints.
- **State and locking:** where state is read/written, the concurrency locking mechanism, and the corresponding access permissions.
- **Outputs and logs:** plans, logs, test results, artifacts, and audit information.

An important distinction is that **where the tool runs** and **where resources are created** are not necessarily the same. A runner in CI might sit on an organization's server while calling cloud APIs; a managed execution service might run commands in a remote workspace to modify infrastructure across multiple regions.

## 2. Running IaC on a Local Workstation

A local workstation is the engineer's or operator's computer. The user installs the CLI, pulls the source code, configures variables and credentials, and runs validation, planning, or apply commands.

Example of a local development workflow with Terraform:

```shell
terraform fmt -check
terraform init
terraform validate
terraform plan
```

The commands above illustrate formatting checks, provider/module initialization, configuration validation, and plan generation. The `plan` command typically requires permission to read state and query providers; `apply` performs actual changes if confirmed or run in auto-approve mode. Exact syntax and behavior may vary across IaC tools.

### Advantages

- Fast feedback when writing code, testing expressions, and fixing errors.
- Easy interactive debugging because engineers can view logs and test commands directly on their machine.
- Suitable for learning, module development, local checks, and initial plan generation.
- No need to maintain a dedicated runner for simple operations.

### Limitations and Risks

- Different machines may have different CLI, provider, or plugin versions installed.
- Environment variables, local configuration files, and caches can make results hard to reproduce.
- Credentials may persist long-term on the machine, in shell profiles, or in configuration files.
- A user's machine might lack stable connectivity to the state backend or internal APIs.
- Running apply directly can bypass organizational review, approval, and check gates.
- Difficult to fully trace who ran which command with what code and inputs without a logging process.

Therefore, personal workstations are generally suitable for development and testing. For critical environments, organizations should clearly define who is allowed to run apply, which state can be accessed, and how approval evidence is recorded.

## 3. Running IaC on Automated CI/CD Runners

An automated runner (runner, agent, or worker) is an environment provisioned by a pipeline to execute work without requiring a user to run commands directly. When a commit, pull request, or release request occurs, the CI/CD system starts a job on a runner, checks out the code, and executes the defined steps.

Runners can be:

- **Hosted runner:** an execution machine managed by the CI/CD provider and provisioned per job or job group.
- **Self-hosted runner:** a virtual machine, physical server, or container worker operated by the organization within its own network and infrastructure.
- **Ephemeral runner:** a runner created for a single job or run and then destroyed, helping reduce leftover data between jobs.

These types can be combined. For example, an organization might use hosted runners for code checks that do not require internal access, while using self-hosted runners inside a private network to run deployment steps that need to reach endpoints only open on that network.

### Structure of an IaC Job

A pipeline typically separates steps by responsibility:

1. Check out source code and identify the commit to verify.
2. Install the exact locked CLI, provider, and dependency versions.
3. Run formatting, linting, validation, and policy checks.
4. Obtain short-lived credentials appropriate for the target environment.
5. Initialize the backend, read state, and generate a plan.
6. Store the plan as a controlled artifact and require review/approval if needed.
7. Apply the exact approved plan.
8. Run post-deployment checks and store logs and results.

Example hypothetical pipeline:

```yaml
stages:
  - validate
  - plan
  - apply

validate:
  stage: validate
  script:
    - terraform fmt -check
    - terraform init -backend=false
    - terraform validate

plan:
  stage: plan
  script:
    - terraform init
    - terraform plan -out=tfplan
  artifacts:
    paths:
      - tfplan

apply:
  stage: apply
  when: manual
  script:
    - terraform init
    - terraform apply tfplan
```

This is illustrative pipeline-style YAML; actual syntax depends on the CI/CD platform. In real deployments, the plan artifact must be protected, tied to the exact commit and inputs, and given an appropriate retention period, while the apply job uses the right workspace/backend and approved permissions. This simplified example should not be treated as a complete production configuration.

### Hosted Runners vs. Self-Hosted Runners

| Criterion | Hosted runner | Self-hosted runner |
|---|---|---|
| Machine operations | CI/CD provider manages most of the runner infrastructure | Organization is responsible for patching, updates, monitoring, and scaling |
| Internal network | May be restricted; depends on the service's connectivity features | Can be placed inside a VPC/VNet or internal network |
| Customization | Depends on the images and configuration permissions allowed by the provider | Full control over OS, tools, and network configuration |
| Job isolation | Follows the provider's isolation mechanism | Organization must design isolation between jobs and repositories |
| Operational cost | Low machine administration overhead; may be billed per minute or usage | Requires maintenance effort and infrastructure capacity, but offers better environment control |
| Best suited for | Code checks and controlled deployments to public APIs | Tasks requiring private network access, specialized tools, or runner infrastructure control |

Self-hosted runners must be protected like systems with deployment privileges. Jobs from untrusted repositories or branches must not run on runners that have access to production. Shared runners require isolation, permission boundaries, security updates, workspace cleanup, and artifact control after each run.

## 4. Managed IaC Execution Services

A managed IaC execution service is a platform specialized in organizing and running IaC executions. Instead of merely providing generic runner machines, the service typically manages workspaces, repository connections, variables and secrets, state, plans, approvals, run history, and member permissions.

Examples of this model include HCP Terraform with remote operations, or managed IaC platforms with similar capabilities. Depending on the product and service tier, the platform can provide:

- dedicated workspaces for each module, application, or environment;
- remote plan/apply execution;
- state management and operation locking;
- repository integration to trigger runs on code changes;
- input variables, environment variables, and secret storage;
- policies, approvals, access control, and activity history;
- remote workers/agents to connect to private networks when supported by the platform.

### Remote Execution Flow

In the remote execution model, a user or pipeline submits a run request and code version to the service. The service prepares the environment, fetches the configuration, accesses state, runs the plan, and presents the results. Once approval conditions are met, the service or an authorized worker executes the apply.

```mermaid
flowchart TD
    A[Commit or run request] --> B[Managed IaC service]
    B --> C[Prepare workspace and tool version]
    C --> D[Read state and run plan]
    D --> E[Display changes and check policy]
    E --> F{Approved?}
    F -- Not yet --> G[Stop or request edits]
    F -- Yes --> H[Worker executes apply]
    H --> I[Update state and record history]
    I --> J[Notify result]
```

A managed service may provide remote execution entirely on the vendor's infrastructure, or allow the organization to install agents/workers inside a private network. It is necessary to clearly identify which component holds state, which component executes providers, and which connections cross the organization's network boundary.

### Benefits and Evaluation Points

Managed execution centralizes run history, state, approvals, and access permissions. It reduces the effort of building these mechanisms into custom pipelines and helps multiple teams follow a consistent workflow.

In return, organizations need to evaluate where state and secrets are stored, compliance capabilities, connectivity to internal APIs, the authorization model, usage limits, cost, state export or recovery options, and fallback plans if the service becomes unavailable. A managed service does not automatically guarantee a secure configuration; permissions, policies, and workflows still need to be designed properly.

## 5. Comparing the Three Execution Environments

| Criterion | Local workstation | CI/CD runner | Managed IaC service |
|---|---|---|---|
| Initiator | Engineer or operator | Pipeline event or approver | User, API, or repository integration |
| Common purpose | Development, debugging, initial checks | Automated validation and repeatable deployment | Centralized governance of plan/apply runs and state |
| Consistency | Depends on individual machine setup | Can be standardized with images and pipelines | Typically standardized by workspace and service configuration |
| Identity | User or local profile | Job service account/workload identity | Identity and permissions configured in the service/worker |
| State | Local or remote backend | Usually a shared remote backend | Can be managed directly by the service |
| Approval | Usually follows manual processes | Integrated CI/CD approval gates | Can integrate policies and approvals within the service |
| Private network access | Follows the user's machine network | Follows the runner's location and network setup | Follows the service's capabilities or private-connect agent/worker |
| Auditing | Requires organizing command and result logging | Has job logs, artifacts, and pipeline history | Has centralized run history, permissions, and events depending on the service |

No single option fits every scenario. Personal workstations can be used for development, runners for automated checks, and managed execution for production changes requiring centralized control.

## 6. Choosing an Execution Environment Based on Requirements

When deciding where to run IaC, answer the following questions:

- **Who needs to initiate runs?** A single engineer, a pipeline, or multiple teams sharing a common approval workflow?
- **Where are the target APIs located?** Publicly on the Internet, inside a VPC/VNet, in a data center, or behind a VPN/private endpoint?
- **How is state managed?** Where is the backend, who has read/write access, and are concurrency locking, backups, and recovery in place?
- **Can the environment be reproduced?** Are CLI, provider, module, runner image versions, and input variables locked and recorded?
- **Is the identity appropriate?** Are least privilege and short-lived credentials used instead of long-lived keys?
- **What controls are needed before apply?** Plan review, policy checks, environment-specific approvals, or deployment windows?
- **What evidence must be retained?** Can commits, plans, logs, approvers, tool versions, and post-deployment results be traced?
- **What happens when the execution environment fails?** Can it be safely re-run, can state be recovered, or can runs switch to another runner?

Selection recommendations:

- Use local workstations for local experimentation and module development, with appropriately scoped accounts and workspaces.
- Use hosted runners for checks that do not require internal network access; use self-hosted runners when private networking or a specialized toolchain is needed.
- Consider managed IaC execution when centralized workspaces, state, policies, approvals, and run history are required.
- For production changes, standardize a shared workflow, enforce access controls, and require plan review before apply, regardless of where the tool runs.

## 7. Standardizing Execution Environments

A consistent execution environment reduces "it works on my machine" errors. A baseline should clearly specify:

1. **CLI version:** pin the Terraform/OpenTofu or corresponding tool version; upgrade through a tested process.
2. **Providers and modules:** declare sensible constraints, commit lock files when supported by the tool, and control dependency download sources.
3. **Operating system and runner image:** use versioned images, apply patches, and remove unnecessary tools.
4. **Input variables:** separate configurations by environment, validate types and value domains; avoid implicit values that depend on the host machine.
5. **Working directory:** define the working directory, workspace, backend, and how the exact code revision is checked out.
6. **Locale and environment variables:** standardize variables that affect command behavior; do not rely on personal shell profiles.
7. **Dependency cache:** use controlled caching and avoid reusing untrusted data across jobs.
8. **Execution outputs:** store required logs and artifacts, and restrict retention periods and download permissions.

Avoid using `latest` for critical dependencies if reproducibility is the goal. When upgrading versions, create a separate change, read release notes, verify provider/module compatibility, and review the plan in a test environment before using it in production.

## 8. Identity, Secrets, and Access Permissions

Execution environments typically have permissions to modify infrastructure, so they must be protected as privileged components.

### Use Separate Identities per Environment

Separate identities for development, staging, and production. A code validation job does not need permission to delete production resources; a plan job may only need read or query permissions depending on provider capabilities, while apply requires modification permissions. Do not grant broad permissions just to avoid authorization errors.

Prefer federated identities or short-lived credentials such as workload identity, OIDC federation, or role assumption when supported by the platform. If long-lived keys are unavoidable, store them in a secret manager, rotate them, limit their scope, and keep them out of code or logs.

### Protect Secrets Throughout the Run

- Do not write secrets into committed configuration files, runner images, or uncontrolled artifacts.
- Mask secrets in logs, but do not treat masking as a substitute for avoiding printing secrets.
- Restrict read access to sensitive variables, state, and plans; these files may contain sensitive data even if the UI partially masks them.
- Clean up workspaces and temporary data after jobs; on self-managed runners, verify cache directories and artifact storage areas as well.
- Isolate jobs triggered by untrusted pull requests from jobs that have access to secrets or privileged runners.

## 9. Networking, State, and Concurrency

The execution environment needs access to required endpoints: provider/module registries, state backends, cloud APIs, identity systems, secret managers, and internal services. Opening network access too broadly increases the attack surface; restricting it too tightly causes plans or applies to fail. List required endpoints and configure DNS, proxies, firewalls, and private endpoints accordingly.

State is often shared across multiple runs. If two jobs apply against the same state without a locking mechanism, they can overwrite each other or lose updates. Use a backend that supports locking or an equivalent coordination mechanism; avoid running concurrent mutating operations on the same workspace. If a job is canceled, check lock and run status before continuing.

Plan artifacts must also be protected. A plan can contain configuration values and sensitive information; allow the apply job to retrieve only the exact artifact generated from the approved commit, workspace, variables, and state. If state or inputs change after the plan is generated, create and review a new plan according to the tool's workflow.

## 10. Common Failure Scenarios

| Scenario | Possible Cause | Remediation |
|---|---|---|
| Local plan differs from CI plan | Different CLI/provider version, variables, workspace, backend, or identity | Compare versions, lock file, input variables, workspace, and source state |
| Runner cannot reach API | DNS, proxy, firewall, VPN, or private endpoint not configured | Verify network path and access permissions directly from the runner |
| Apply fails midway | API error, quota, timeout, missing permissions, or dependency resource not ready | Read logs and state, identify modified resources, and generate a new plan before retrying |
| Two jobs contend for state | Concurrent runs on the same workspace/backend | Use locking and limit concurrency per workspace |
| Credentials leaked in logs | Commands printing variables, debug output, or unmasked scripts | Revoke/rotate secrets, delete artifacts/logs per policy, and fix the pipeline to avoid printing values |
| Runner retains data from previous job | Workspace or cache not cleaned up | Use ephemeral runners or wipe data after each job; separate caches by trust level |
| Apply uses stale plan | Artifact not tied to current commit or inputs | Attach metadata, enforce expiration, and require regenerating the plan when state/inputs change |

When a run fails, do not immediately re-run apply repeatedly. First determine which resources the tool already created or modified, what the current state looks like, whether the lock was released, and what a new plan proposes to do.

## 11. Recommended Practice Workflow

A process for managing IaC execution environments can follow these steps:

1. Choose the execution environment based on needs: local for development, runners for CI/CD, or managed service for centralized execution.
2. Standardize images, CLI versions, providers, modules, lock files, and working directories.
3. Provision dedicated identities per job and environment; use least privilege with short-lived credentials whenever possible.
4. Configure restricted network access to registries, backends, APIs, and secret managers.
5. Use a state backend with access control, concurrency locking, backups, and recovery procedures.
6. Separate validate, plan, and apply; store artifacts securely and require approvals based on impact level.
7. Verify results after apply, record audit logs, and clean up temporary data.
8. Periodically review runners, permissions, dependencies, caches, images, and artifact retention policies.

## 12. Self-Check

For an IaC repository managing both staging and production environments, answer the following:

- Which commands can engineers run on their personal machines? Which commands must run through the pipeline?
- Which network does the runner need to be in to reach the state backend and target APIs?
- Where are CLI, provider, module, and runner image versions locked?
- Which identities do the plan and apply jobs use, and how do their permissions differ?
- Where are plans, state, logs, and secrets stored, and who has read access?
- What mechanism prevents two concurrent apply runs against the same state?
- When a job is canceled or fails midway, how does the team verify status and proceed?

By clearly defining execution locations, identities, dependencies, networking, state, and approval mechanisms, teams can produce IaC runs that are consistent, traceable, and safer across the entire infrastructure lifecycle.
