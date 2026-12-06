# Deterministic Results and Environment Reproducibility

Infrastructure as Code (IaC) helps describe desired infrastructure state in code and lets tools bring actual infrastructure to that state. However, simply writing configuration as code is not enough to guarantee stable outcomes across runs. If provider versions change, images are selected via the `latest` tag, external lookup data changes, or multiple pipelines modify the same state, the same request can produce different results.

A reliable IaC workflow needs three interrelated properties:

- **Deterministic results:** given the same code, inputs, tool versions, and dependency data, planning yields the same explainable and verifiable outcome.
- **Idempotency:** executing the same operation multiple times does not continue causing unintended changes once the desired state has been reached.
- **Convergence:** across one or more reconciliation and apply cycles, actual state approaches desired state and remains within defined bounds.

Together, these three properties support environment reproducibility: teams can recreate development, testing, staging, or production environments from the same configuration version and controlled inputs.

## 1. Desired State and Actual State

IaC code describes the desired state. The infrastructure existing on the cloud platform or data center is the actual state. The IaC tool reads the configuration, state, and information from providers to determine differences, then proposes or executes the required operations.

The workflow can be modeled as follows:

~~~mermaid
flowchart TD
    D["Code and inputs describing desired state"] --> P["Read state and actual infrastructure"]
    A["Actual infrastructure"] --> P
    S["Stored state"] --> P
    P --> DIFF["Compute differences"]
    DIFF --> PLAN["Change plan"]
    PLAN --> APPROVE{"Review and approve"}
    APPROVE -- "Approved" --> APPLY["Apply"]
    APPROVE -- "Needs revision" --> D
    APPLY --> VERIFY["Verify state"]
    VERIFY --> NEXT["Next reconciliation"]
    NEXT --> P
~~~

For example, code declares a web server group requiring at least three servers. If only two servers exist in reality, the tool may propose increasing the count. After the change is applied and verified, the next reconciliation should show no further changes required, provided inputs and infrastructure remain unchanged.

State helps the tool remember the mapping between resource addresses in configuration and actual objects. State is not the definition of desired state; source code is where the team expresses that intent. State must be kept consistent, locked during concurrent writes, backed up, and protected because it may contain sensitive data.

## 2. Deterministic Results

A workflow is deterministic when controlled inputs produce predictable outputs. In IaC, inputs are not limited to code files. They also include:

- The version of Terraform, Ansible, or other IaC tool being executed.
- Versions of providers, plugins, modules, and libraries.
- Environment-specific variable values and loaded configuration files.
- Account, project, region, tenant, and execution identity.
- Images, packages, container images, and artifacts being deployed.
- Results read from data sources, remote state, and external APIs.
- Values generated at runtime, such as current timestamps or random numbers.

If any of these inputs change unexpectedly, the same code can generate a different plan. Therefore, when investigating differences between two deployments, preserve the code version, tool versions, input parameters, and data sources used.

### Example of Unstable Inputs

Suppose a server is provisioned from the latest image matching a filter:

~~~hcl
data "aws_ami" "linux" {
  most_recent = true
  owners      = ["amazon"]

  filter {
    name   = "name"
    values = ["al2023-ami-*-x86_64"]
  }

  filter {
    name   = "state"
    values = ["available"]
  }
}

resource "aws_instance" "application" {
  ami           = data.aws_ami.linux.id
  instance_type = var.instance_type
}
~~~

When the vendor publishes a new image, the data source may return a different ID even though IaC code has not changed. The next planning run may propose replacing the server. This behavior can be useful if the goal is always using the newest image, but it does not fit the requirement of reproducing an exact environment version.

For controlled environments, pass a tested image ID as an explicit input:

~~~hcl
variable "approved_ami_id" {
  description = "Tested and approved image ID for the environment"
  type        = string
}

resource "aws_instance" "application" {
  ami           = var.approved_ami_id
  instance_type = var.instance_type
}
~~~

Another option is querying the image by a specific release version and sufficiently strict criteria. Which approach fits depends on the organization's image update policy. What matters is that update decisions are represented as reviewable changes.

## 3. Idempotency

An operation is idempotent if applying it multiple times under the same conditions causes no further changes after the target state is reached.

This can be expressed simply with a state transformation function F: `F(F(x)) = F(x)`, where `x` is the initial state. After the first application, subsequent applications create no further differences if the state is preserved and inputs do not change.

With declarative IaC, teams describe the desired state. The tool compares that state against reality and performs only the necessary operations. For example, when a security group already has the exact ingress rules, re-running the configuration should not create an extra security group or duplicate those rules.

Idempotency is especially valuable when:

- A pipeline is re-run after a timeout or connection loss.
- A deployment step needs to retry due to a transient error.
- Operators re-run a workflow after partially resolving an incident.
- A configuration management tool runs on a schedule to inspect and fix drift.
- Multiple environments must be provisioned from the same definition.

### Idempotency Does Not Equal Determinism

These two concepts are related but not identical.

| Concept | Focus | Example |
|---|---|---|
| Deterministic results | Same controlled inputs produce the same output | Same code, image ID, provider, and environment variables produce the same plan |
| Idempotency | Re-running an operation creates no further changes once target state is reached | Running apply a second time reports no remaining changes |
| Convergence | Actual state approaches desired state over reconciliation cycles | A controller continuously detects and restores missing replicas |

An operation can be idempotent yet non-deterministic across runs if inputs change. For example, a configuration that always selects the newest image can run cleanly and remain stable during each apply, yet yield different results between this week and next week when a new image appears.

Conversely, a deterministic operation can still be non-idempotent if it creates a new object on every run—such as a script generating a time-based unique resource name without checking whether the resource already exists.

## 4. Convergence and Continuous Reconciliation

Convergence is the process of bringing actual state toward desired state. Each reconciliation cycle reads current state, computes drift, executes appropriate corrective actions, and verifies the result.

~~~mermaid
flowchart LR
    A["Read actual state"] --> B["Compare with desired state"]
    B --> C{"Drift detected?"}
    C -- "No" --> D["Maintain state and continue monitoring"]
    C -- "Yes" --> E["Execute corrective action"]
    E --> F["Verify outcome"]
    F --> A
~~~

For example, a container orchestrator aims to maintain four replicas of a service. If one container stops abnormally, the controller detects only three ready replicas and creates a replacement container. Once four replicas are running and pass health checks, the system has converged to the desired state.

In IaC, convergence can occur in two ways:

- **On demand:** operators or pipelines run plan and apply when changes occur.
- **Periodic or continuous:** tools check state on a schedule and trigger remediation when drift is detected.

A system converges only if it can execute the required actions and the environment permits reaching the target state. If configuration requests resources exceeding quotas, lacks permissions, has missing dependencies, or has two controllers continually overwriting each other, the system may fail to converge.

Convergence also does not mean everything must be strictly identical at all times. Some attributes are dynamic, such as automatically assigned IP addresses, load-driven replica counts, or health check statuses. Teams must define which attributes must stay fixed, which may vary, and what thresholds count as compliant.

## 5. Sources of Unstable Outcomes

An environment that is hard to reproduce rarely stems from a single error. Small variations across tools, data, or processes accumulate and lead to divergent deployment outcomes.

| Source of Change | Why It Causes Differences | How to Control |
|---|---|---|
| Unpinned provider or module versions | Schemas, defaults, and behaviors may change | Declare version constraints, commit lock files, and review upgrades |
| Images or packages using `latest` tag | Tag content may point to a newer artifact | Pin tested versions or digests |
| Overly broad data source queries | Results can change as new resources appear | Use stable IDs or filters and enforce uniqueness |
| Timestamp or random values | Each run may generate a new value | Generate only when needed and scope to appropriate lifecycle |
| Unrecorded environment variables | Local runs and CI may use different values | Declare inputs explicitly and store deployment configurations |
| Wrong provider alias or region | Resources are read or created in the wrong scope | Explicitly declare account, project, region, and identity |
| Eventually consistent APIs | Newly created data may not be readable immediately | Use bounded retries and readiness checks |
| Multiple pipelines writing to the same state | Runs may collide or apply stale plans | Lock state and restrict concurrent runs |
| Manual out-of-band changes | Actual infrastructure diverges from code | Detect drift and reconcile changes in a controlled way |
| Artifacts rebuilt from unpinned sources | Same source code can produce different packages | Lock dependencies, build in standard environments, and store digests |

### Timestamps and Random Numbers

Functions returning the current time or random values can cause the plan to change on every run. If a resource attribute is always assigned the current timestamp, the next plan will keep proposing an update.

Example illustrating a time-varying value:

~~~hcl
resource "example_resource" "demo" {
  description = format("created-at-%s", timestamp())
}
~~~

This pattern is unsuitable if the goal is a stable description: the value changes on every configuration evaluation. If you need to record creation time, store that timestamp as event data or bound to resource creation lifecycle rather than recomputing it during every reconciliation.

For random values, decide when they are allowed to change. If a unique suffix is needed that remains stable across applies, persist it in state or derive it deterministically from a suitable stable input. Do not generate a new name on every run, as doing so can force the tool to continually replace the resource.

## 6. Pinning Tool and Dependency Versions

IaC code is only part of the inputs. Providers, modules, plugins, and execution tools also affect outcomes.

For Terraform, manage at least:

- The Terraform CLI version used locally and in CI.
- Provider version constraints in configuration.
- The `.terraform.lock.hcl` file recording selected provider versions and checksums.
- Versions of modules referenced from registries or Git sources.
- Versions of operating systems, runner images, and helper tools when they affect builds or deployments.

Example declaring provider and module constraints:

~~~hcl
terraform {
  required_version = ">= 1.6.0, < 2.0.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

module "network" {
  source  = "example-org/network/aws"
  version = "3.2.1"
}
~~~

Provider constraints allow a compatible version range. The lock file records the exact selected provider versions and checksums; commit this file to source control so all runners use the same provider set. In CI, you can run:

~~~bash
terraform init -lockfile=readonly
~~~

Depending on project policy, tighter provider constraints can be chosen. When upgrading, do so intentionally, review the changes, and update the lock file in a reviewable commit. Do not let each pipeline independently pick the latest version without recording the result.

For modules sourced from Git, reference a specific tag or commit rather than a moving branch. For registry modules, specify explicit versions to avoid automatically pulling in new changes.

## 7. Pinning Artifacts and Deployment Data

A configuration can be deterministic yet still produce different environments if the referenced artifact changes its contents.

For example, a container image tagged `app:stable` could be overwritten with new contents while keeping the same tag. A subsequent deployment will pull a different image with no change in the IaC files.

For reproducibility, identify artifacts using immutable versions or digests:

~~~text
registry.example.com/team/application@sha256:...
~~~

A digest represents the artifact's contents. If the digest does not change, the system identifies the exact image to deploy. Tags remain helpful for humans, but should not be the sole proof of deployed contents if tags are mutable.

Other artifact types require similar management:

- OS packages and application libraries.
- AMIs or VM images.
- Helm charts and deployment manifests.
- Binaries, archives, and configuration files generated by pipelines.
- Initialization scripts and bootstrap tooling.

A deployment record should capture the source commit, tool versions, module/provider versions, image digests, and key configuration values. For secrets, record the secret identifier or version in a secrets management system; never place secret values in Git or logs solely for reproducibility.

## 8. Managing Variables and Differences Across Environments

Environment reproducibility does not mean every environment must share identical values. Development, staging, and production may differ in server sizes, CIDRs, replica counts, domain names, or cloud accounts. What must remain consistent is how configurations are interpreted and how differences are declared.

Separate:

- **Shared code:** modules, resources, and configuration rules.
- **Environment-specific inputs:** variable values, regions, accounts, sizes, and endpoints.
- **Secrets:** retrieved from a secret manager or secure runtime provisioning mechanism.
- **Approved artifacts:** corresponding application versions, images, and packages.

Example:

~~~hcl
variable "environment" {
  type = string
}

variable "instance_type" {
  type = string
}

variable "approved_ami_id" {
  type = string
}

resource "aws_instance" "application" {
  ami           = var.approved_ami_id
  instance_type = var.instance_type

  tags = {
    Environment = var.environment
  }
}
~~~

Each environment supplies its own managed set of values. The pipeline should record the variable file version or configuration identifier used for deployment. When using environment variables or CI-injected variables, ensure names, types, defaults, and sources are controlled.

Do not place secret values inside committed variable files. Reproducing an environment does not require storing static passwords or tokens in source code. Re-establish access through workload identities, secret managers, and proper provisioning workflows.

## 9. State, Drift, and Multiple Controllers

Drift is the difference between managed configuration and actual infrastructure. Drift can arise from manual edits, another pipeline, autoscaling services, or another management system.

When drift is detected, classify it:

1. **Unintended change:** e.g., someone accidentally opens a network port. Assess risk and restore infrastructure to the approved state.
2. **Intentional change:** e.g., operations increases capacity during an incident. Update IaC code or record the change via the appropriate workflow.
3. **Platform-managed dynamic attribute:** e.g., a field automatically updated by the service. Determine whether it belongs under configuration control.
4. **Ownership conflict:** two tools modify the same resource. Clarify which tool is the primary management source.

If multiple controllers continually update the same attribute toward two conflicting desired values, the system can enter a change loop instead of converging. Therefore, every resource and attribute needs a clear owner. Mechanisms like `ignore_changes` in Terraform should only be used for attributes intentionally delegated to another system with a documented reason; overly broad usage can mask real drift.

The state backend must support locking whenever multiple people or pipelines can apply changes. Locking prevents two processes from writing to the same state simultaneously, though it does not guarantee a stale plan remains valid after infrastructure changes. Generate plans close to apply time, apply the exact approved plan, and replan whenever state or inputs change.

## 10. Designing Pipelines for Safe Re-Execution

A good pipeline translates these principles into executable, verifiable steps.

~~~mermaid
flowchart TD
    A["Commit code and configuration"] --> B["Select pinned toolchain and dependencies"]
    B --> C["Format, validate, lint, and security scan"]
    C --> D["Generate plan with recorded inputs"]
    D --> E["Policy check and review"]
    E --> F{"Approved?"}
    F -- "No" --> A
    F -- "Yes" --> G["Apply exact approved plan"]
    G --> H["Verify infrastructure and services"]
    H --> I["Save deployment evidence and metadata"]
    I --> J["Run verification plan again"]
    J --> K{"Unexpected drift remains?"}
    K -- "No" --> L["Complete"]
    K -- "Yes" --> M["Investigate drift or changed inputs"]
    M --> D
~~~

Key controls:

**Use identical inputs for plan and apply.** Do not generate a plan with one variable set and apply with another. When using Terraform, save the plan to a file and apply that exact file after approval. Protect plan files because they may contain sensitive data.

**Prevent concurrent runs on the same state.** Use a locking-capable backend and limit pipeline concurrency. State locking protects write operations, while concurrency rules prevent multiple runs from modifying the same scope.

**Separate permissions by stage.** Code-checking jobs need only necessary read permissions; apply jobs require write permissions and run only when approval conditions are met. Use per-environment identities with least privilege.

**Persist deployment trails.** Record commit, plan, approver, execution identity, tool versions, artifact digests, and verification results. This enables reproducing or investigating a specific deployment.

**Do not ignore post-apply drift.** After applying, run a check to confirm infrastructure reached the desired state. If a subsequent plan still shows changes, investigate the root cause instead of assuming the previous apply completed cleanly.

## 11. Verifying Idempotency and Reproducibility

Verification should be performed in a controlled test environment with pinned inputs and dependencies. You do not need to run destructive operations in production merely to prove idempotency.

A practical verification workflow:

1. Create a test environment from a recorded commit and input set.
2. Run formatting, validation, security checks, and generate a plan.
3. Review the plan, apply changes, and verify acceptance criteria.
4. Re-run plan with the same commit, toolchain, and inputs.
5. Confirm no unexpected changes remain.
6. Recreate the environment in a clean workspace using the same configuration version and artifacts.
7. Compare attributes expected to be reproducible; account for permitted dynamic values.
8. In the test environment, introduce controlled drift to verify the tool detects and handles it per policy.

In Terraform, `terraform plan -detailed-exitcode` helps inspect outcomes:

- Exit code `0`: plan succeeded with no changes to apply.
- Exit code `1`: an error occurred while generating the plan.
- Exit code `2`: plan succeeded and changes are proposed.

In CI, interpret exit codes properly. Exit code `2` is not automatically an error; it indicates changes awaiting review. Exit code `0` on a post-apply plan is a good signal of idempotency within the attributes the tool manages, though service behavior still needs verification.

A verification matrix can look like this:

| Check | Condition | Expected Outcome |
|---|---|---|
| Initial deployment | Environment has no resources yet | Plan shows required changes; apply provisions exact resources |
| Second plan run | Code, state, inputs, and dependencies unchanged | No unexpected changes remain |
| Pipeline re-run | Same commit and configuration | No duplicate resources or repeated changes |
| Environment recreation | Clean workspace, same toolchain and artifacts | Equivalent environment built against defined criteria |
| Drift check | Out-of-band change in test environment | Drift detected and handled per policy |
| Intentional version update | Upgrade provider, module, or image | Plan reflects change, with review and test evidence |

## 12. Handling Non-Converging Systems

If every run generates a new plan, do not simply keep running apply. Identify why the state is unstable.

Common symptoms:

- Plans continually modify an attribute computed from the current time.
- A data source returns different IDs across runs.
- A provider reads a default value that differs from the declared value.
- An external service overwrites an attribute managed by IaC.
- Another pipeline updates the same resource.
- APIs return transient errors or inconsistent data.
- State is unlocked or points to the wrong workspace/backend.
- Secrets or input variables are rotated outside the deployment workflow.

Follow a structured investigation order:

1. Compare commits and input sets between runs.
2. Verify CLI, provider, module, and artifact versions.
3. Inspect plan details to locate the changing attributes and associated resources.
4. Reconcile state against actual infrastructure and operation history.
5. Identify the owner of the changing attribute.
6. Fix the source of drift, then generate and review a new plan.

If an API has eventual consistency, bounded retries, backoff intervals, and explicit readiness conditions may be required. Retries must be safe: resending the same request must not create duplicate resources. If a provider or API lacks an idempotency mechanism for creation, use stable identifiers or pre-creation existence checks.

## 13. Common Mistakes and Prevention

| Mistake | Consequence | Prevention |
|---|---|---|
| Using `latest` for production artifacts | Deployed contents change without a corresponding config commit | Pin tested versions or digests |
| Not committing provider lock files | Other machines or CI may install different providers | Commit lock files and use read-only mode during init |
| Using timestamps as recomputed attributes | Plans continually propose updates | Store timestamps per event or creation lifecycle |
| Scripts always creating new resources | Re-runs create duplicate objects | Check identifiers and update toward desired state |
| Multiple tools managing the same attribute | Controllers overwrite each other | Define clear owners and management boundaries |
| Applying with different inputs than plan | Actual changes differ from reviewed content | Use identical commits, variables, and approved plans |
| Leaving state unlocked | Concurrent applies can conflict | Use a locking backend and limit concurrency |
| Checking only that apply succeeded | Service may still be unhealthy or unready | Run health checks, smoke tests, and monitor metrics |
| Not recording artifact versions | Exact deployment cannot be reproduced | Record commit, digests, tool versions, and config |
| Masking all drift with `ignore_changes` | Real drift is hidden | Only ignore attributes owned elsewhere with clear justification |

## Checklist for Reproducible Environments

- [ ] Desired state is explicitly described via versioned code and inputs.
- [ ] CLI, provider, module, and helper tool versions are controlled.
- [ ] Lock files and dependency checksums are stored in source control.
- [ ] Images, packages, and artifacts are identified by stable versions or digests.
- [ ] Data sources use explicit query criteria without arbitrary reliance on latest data.
- [ ] Timestamps, random values, and dynamic values have defined lifecycles.
- [ ] Differences across environments are passed via managed inputs.
- [ ] State uses an appropriate backend with write locking, backups, and access control.
- [ ] Each resource or attribute has a clearly defined management owner.
- [ ] Plans are generated from the exact commit and inputs used during apply.
- [ ] Post-apply plans show no unexpected remaining changes.
- [ ] Environment recreation tests and service acceptance checks are in place.
- [ ] Deployment evidence includes commit, tool versions, artifact digests, and verification results.

When code, tools, inputs, and artifacts are all controlled, deployments yield predictable outcomes. Idempotency enables workflows to be re-run without introducing unintended changes; convergence mechanisms detect and reconcile drift when infrastructure changes. Combining all three properties establishes a foundation for consistent environment reproducibility and reliable IaC operations.
