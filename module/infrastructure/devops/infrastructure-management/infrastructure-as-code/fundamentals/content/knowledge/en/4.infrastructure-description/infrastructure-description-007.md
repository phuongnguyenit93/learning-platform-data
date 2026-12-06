# Avoiding Hidden Dependencies on Time, Execution Host, or External Data

An Infrastructure as Code (IaC) configuration can be stored in Git and reused across multiple environments. However, the same source code does not necessarily produce the same change plan if results also depend on execution time, the runner machine, or data fetched from external systems. A run on a local workstation might select the latest image version; a pipeline running on another day might receive a different value; a local script might work on Windows but fail on a Linux runner.

These factors act as **hidden dependencies** when they affect outcomes without being explicitly declared in the configuration's inputs, versions, or contracts. They make environment reproduction unpredictable, cause change plans to differ across runs, and increase deployment risk.

In the DEVOPS_IAC_FUNDAMENTALS module, the goal is to describe desired infrastructure state, manage dependencies and state, and detect configuration drift to reproduce environments consistently. To achieve this, IaC code must clarify which values are allowed to vary, which values must be pinned, and which execution environment is treated as standard.

## Determinism and Reproducibility

An IaC workflow is deterministic when the same code, the same tool version, and the same controlled input set produce predictable results. Reproducibility is the ability to rerun the workflow in an equivalently prepared environment and obtain results matching the intended target.

These two concepts are related though not identical:

- **Determinism:** a defined set of inputs leads to the same result according to the tool's rules.
- **Reproducibility:** the team can rebuild the outcome in another run by reproducing the code, tools, inputs, and required dependent conditions.
- **Convergence:** when infrastructure drifts from the declared state, a subsequent run can bring it back to the desired state.
- **Idempotency:** rerunning the same operation under identical conditions produces no unintended extra changes once the target state is reached.

For example, a configuration declaring a virtual machine with a fixed size and a specific image ID is generally more predictable than one that always queries the latest image. The latter may be valid if the team intentionally wants updates to follow new images, in which case updating must be treated as a controlled, reviewed, and tracked input change.

A configuration does not need to be completely static to remain reproducible if varying values are passed explicitly. For instance, maintenance start windows or image versions may change per release; what matters is that the chosen value is recorded, validated, and tied to the corresponding deployment.

## Three Common Sources of Hidden Dependencies

| Dependency Source | Examples | Consequences When Uncontrolled |
|---|---|---|
| Time | `timestamp()`, current date, runner timezone, expiration schedules | Plans change between runs; resources get replaced repeatedly or deployment schedules differ |
| Execution host | Operating system, shell, paths, current working directory, environment variables, CLI versions | Local machines and CI produce different outcomes; scripts fail on other runners |
| External data | `latest` images, mutable Git branches, dynamic APIs, DNS, files downloaded from URLs, rotating secrets | Same code receives different data; dependencies can disappear, change, or become unreachable |

These sources often combine. For example, a script running on an engineer's machine reads the current date in the local timezone, calls a public API, and writes the result into configuration. Running on a different runner can yield different output because time, networking, access permissions, and API responses all vary.

## Avoiding Implicit Dependencies on Time

Time is inherently variable data. Functions reading the current timestamp, current date, or expiration time can cause a configuration to produce different values on every run. This fits certain business requirements, yet you must distinguish whether a time value is an intentional input or information grabbed arbitrarily at execution time.

### Do Not Use Current Time to Trigger Resource Changes on Every Plan

The following example produces a new value every time Terraform evaluates the expression:

```hcl
resource "terraform_data" "deployment_marker" {
  triggers_replace = [timestamp()]
}
```

`timestamp()` returns the current time. Because this value changes between runs, Terraform sees the replacement trigger change and may propose replacing the resource on every plan. If the goal is simply to record deployment timing, this keeps the plan permanently dirty and defeats the purpose of detecting real changes.

Instead, pass a release identifier or pre-decided timestamp as an input:

```hcl
variable "deployment_revision" {
  description = "Release identifier selected by the pipeline"
  type        = string
}

resource "terraform_data" "deployment_marker" {
  input            = var.deployment_revision
  triggers_replace = [var.deployment_revision]
}
```

The pipeline updates `deployment_revision` only when a new release occurs. This value is recorded in input variables or run metadata, allowing reviewers to see exactly which change triggers resource replacement.

If a timestamp needs to be stored, generate it during the release step and pass it as a recorded input. Do not let every plan generate a new timestamp if time is not an actual trigger for infrastructure change.

### Specify Timezones and Timestamps Explicitly

Do not rely on the runner machine's default timezone to determine maintenance windows, expiration dates, or resource names. A pipeline running inside a UTC container and a personal machine using Vietnam time can compute different dates or hours around midnight transitions.

For operational schedules, explicitly declare:

- Timestamps in a unified standard, usually UTC or a value with an explicit offset.
- Timezones using IANA names when business requirements tie to local time, such as `Asia/Ho_Chi_Minh`.
- Rules for handling daylight saving time if applicable to the relevant region.
- Effective deadlines and the actions to take when an expiration is reached.

Time is a valid input when it genuinely drives schedules or resource lifecycles. In that case, store and review the selected value just like other inputs.

### Use Random Values with Explicit Lifecycles

Some resources require a random suffix to avoid name collisions. Avoid calling a script that generates a new random string on every plan. In Terraform, use a random-generating resource and let state store the outcome; regenerate the value only when `keepers` conditions are intentionally modified.

Example:

```hcl
resource "random_id" "bucket_suffix" {
  byte_length = 4

  keepers = {
    environment = var.environment
    purpose     = "application-artifacts"
  }
}

resource "aws_s3_bucket" "artifacts" {
  bucket = "${var.name_prefix}-${random_id.bucket_suffix.hex}"
}
```

The random value is recorded in state and remains stable as long as `keepers` values do not change. When a name must be regenerated, intentionally modify an input and review the replacement plan. State must be protected because it may contain sensitive resource identifiers and attributes.

## Avoiding Dependencies on the Execution Host

An IaC execution host can be a personal workstation, a CI virtual machine, a container runner, or a self-hosted runner on an internal network. Environments can differ in operating system, CPU architecture, shell, paths, working directory, environment variables, certificates, proxies, CLI versions, and credentials.

If configuration inadvertently uses these differences as inputs, the same source code can yield different outcomes or run only on a specific machine.

### Clarify Paths and Working Directories

In Terraform, `path.cwd` references the process's current working directory; its value depends on where the user or pipeline invokes the command. `path.module` references the current module's directory and is usually more appropriate when reading files bundled with a module. `path.root` references the root module's directory.

Example depending on the invocation directory:

```hcl
locals {
  config = file("${path.cwd}/config/production.json")
}
```

If a user runs Terraform from a different directory, the path may not exist or may point to a different file. When the file belongs to the module, use:

```hcl
locals {
  config = file("${path.module}/files/production.json")
}
```

Configuration files should be stored with the module and version-controlled. For pipeline-generated files, pass the path or content through a defined input interface, verify existence, and record the file's origin.

Do not assume `path.module` resolves to an identical absolute path across all machines. The goal is to reference module-owned content stably without embedding personal machine paths into resource configurations.

### Limit Scripts That Depend on Host Shells and Installed Software

Provisioners such as `local-exec` run commands on the machine executing Terraform. Commands may rely on PowerShell, Bash, `curl`, Python, a custom CLI, environment variables, or the current account's permissions.

The following example depends on `bash` and `kubectl` being installed on the host:

```hcl
resource "terraform_data" "configure_cluster" {
  provisioner "local-exec" {
    command = "bash scripts/configure-cluster.sh"
  }
}
```

If a script must be used, version-control it with the source code, specify the shell and runtime version, lock dependencies, check execute permissions, and ensure the script is safe to rerun. Scripts should take explicit parameters, return reliable exit codes, and avoid relying on custom configuration files existing only on a single machine.

When a dedicated provider or API exists for an operation, prefer the corresponding resource or data source. Provisioners are generally harder to model for state, dependencies, and recovery than declarative resources. Avoid using `local-exec` as a way to hide infrastructure changes outside state.

### Pin Tool Versions and Execution Environments

A runner might automatically install the latest version of Terraform or the latest provider. When behavior or schemas change, the same configuration can produce a different plan. Manage tool versions as part of deployment inputs.

Practical measures:

- Declare the supported Terraform/OpenTofu version range in `required_version`.
- Declare provider constraints in `required_providers` and commit the `.terraform.lock.hcl` lock file.
- Select a specific module version or an immutable Git revision; avoid referencing mutable branches like `main` for deployments requiring reproducibility.
- Use a runner image or toolchain container with pinned CLI, shell, and utility versions.
- Explicitly configure region, project, subscription, account, and endpoints in providers or input variables; do not rely on implicit CLI defaults.
- Standardize locale, encoding, timezone, and environment variables that affect output.
- Record tool versions and runner images in pipeline logs for traceability.

Example provider declaration:

```hcl
terraform {
  required_version = ">= 1.6.0, < 2.0.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

provider "aws" {
  region = var.aws_region
}
```

Constraints allow the project to select compatible versions within a defined range; the lock file records the exact selected version and checksums so subsequent initializations behave consistently. In CI, run `terraform init -lockfile=readonly` to fail if the lock file needs changes instead of updating it outside the review process.

### Manage Credentials Explicitly

Credentials typically come from environment variables, CLI profiles, machine identities, or secret managers. These are necessary dependencies that must be managed explicitly.

- Prefer workload identities, roles, or short-lived credentials over long-lived keys.
- Separate identities and permissions by environment, pipeline, and resource scope.
- Avoid relying on the operator's default CLI profile; configure deployment identities explicitly on the runner.
- Never write tokens or passwords into code, committed variable files, logs, or command outputs.
- Do not assume marking `sensitive` removes secrets from state. State and plan files must be protected with access controls, encryption, and appropriate retention policies.

## Controlling Data Fetched from External Sources

IaC frequently reads data from cloud APIs, DNS systems, Git, registries, secret managers, CMDB services, or HTTP endpoints. Data sources connect to these systems, yet external data can change independently of your source code.

Examples include:

- Finding an image by the `latest` tag or a `most_recent` filter.
- Downloading a configuration file from an unversioned URL without a checksum.
- Fetching a module from an actively changing Git branch.
- Querying an API returning lists of hosts or IP ranges that change over time.
- Resolving DNS to obtain a current IP address and writing it directly into a firewall rule.
- Reading a rotating secret and storing its value in state.

These data sources do not necessarily have to be eliminated. You must decide which data must remain stable for a deployment, which data is allowed to be dynamic, and how to validate it.

### Avoid Mutable Version References

Example selecting the latest AMI by name pattern:

```hcl
data "aws_ami" "application" {
  most_recent = true
  owners      = ["amazon"]

  filter {
    name   = "name"
    values = ["amzn2-ami-hvm-*-x86_64-gp2"]
  }
}

resource "aws_instance" "application" {
  ami           = data.aws_ami.application.id
  instance_type = var.instance_type
}
```

When the vendor publishes a new image matching the filter, the next plan may propose replacing the virtual machine's image. That might be desired in an image update workflow, yet it should not happen unexpectedly.

For environments requiring reproducibility, pass a tested and approved image ID:

```hcl
variable "application_ami_id" {
  description = "Tested and approved AMI for this environment"
  type        = string
}

resource "aws_instance" "application" {
  ami           = var.application_ami_id
  instance_type = var.instance_type
}
```

The pipeline updates `application_ami_id` in a reviewed change after a new image passes testing. This creates a clear link among source code, selected image, and deployment.

For containers, reference images by digest rather than relying solely on mutable tags. For Git modules, specify a version or commit hash. For downloaded files, verify checksums or signatures. For packages, use lock files and controlled artifact repositories.

### Define Contracts with External APIs

If dynamic data must be fetched from an API, document:

- Supported API endpoints and versions.
- Input/output data structures and expected data types.
- Authentication methods and least-privilege permissions.
- Timeouts, retries, rate limits, and behavior when the API is unavailable.
- Validation rules for missing, mistyped, or out-of-range data.
- When data is read and whether the fetched value must be pinned for the apply run.

Never treat a successful API HTTP response as inherently trustworthy data. Validate schemas and business constraints before using results to create or delete resources. When an API fails to return valid data, fail clearly instead of silently falling back to dangerous defaults.

### Distinguish Dynamic Data from Data Requiring Reproducibility

Some data requires frequent updates, such as IP allowlists, certificates, account info, or quota status. Classify by purpose:

| Data Type | Appropriate Management Approach |
|---|---|
| Software/image version for a release | Pin version, ID, or digest; update via pull request |
| Environment settings such as region, CIDR, machine size | Pass via typed variables, run validation, and store per environment |
| Changing reference data requiring auditability | Store a snapshot or version of selected data, recording source and query time |
| Data that must stay current such as secrets or service endpoints | Retrieve at runtime with controlled permissions; avoid copying sensitive values into state unless needed |
| Data not critical for resource creation | Use only for observability or reporting; do not let it drive infrastructure changes |

For rotating secrets, consider having applications or workloads fetch secrets directly from the secrets manager at runtime. If Terraform reads a secret and passes it into a resource attribute, the value can appear in state or plans even if CLI output is marked sensitive. When creating or modifying secret access permissions, IaC can manage policies and references while secret payloads live in a dedicated system.

## Declaring Dependencies Explicitly

A common source of hidden dependencies arises when configuration uses a value without clearly showing where it came from. For instance, a script assumes a network was already created without referencing it in code; a command succeeds only because an operator happened to be logged into the right account; or a module reads a file from the current directory without declaring it in its input interface.

Make dependencies explicit through appropriate mechanisms:

- Use direct references between resources so the tool infers order and data relationships.
- Use clearly named and typed outputs to share values between modules or stacks.
- Use data sources for resources owned by other systems, paired with checks on returned data.
- Use `depends_on` when a genuine dependency exists that cannot be expressed via attribute references; do not use it to mask an unmodeled manual step.
- Pass environment values through typed and validated input variables.
- Explicitly specify provider, module, and external artifact versions.

For example, referencing the network ID inside a subnet resource tells Terraform the subnet depends on the network:

```hcl
resource "aws_vpc" "application" {
  cidr_block = var.vpc_cidr
}

resource "aws_subnet" "application" {
  vpc_id            = aws_vpc.application.id
  cidr_block        = var.subnet_cidr
  availability_zone = var.availability_zone
}
```

The `aws_vpc.application.id` relationship expresses both data dependency and creation order. There is no need to rely on operators manually running a VPC creation command beforehand.

If two stacks have separate states, exchange outputs via a controlled interface, such as published outputs, a configuration registry, or an internal API. Avoid directly reading another stack's state file without a stable contract, because internal state structure is not a good integration interface.

## State, Plan, and Apply in a Reproducible Workflow

State allows an IaC tool to map declarations in code to managed resources. State does not eliminate hidden dependencies by itself; if code uses values that vary by time or external data, plans can still differ across runs.

To maintain the link between reviewed changes and applied changes, pipelines should generate a plan from a specific code revision and input set, save the plan as a protected artifact, and apply that exact plan once approved.

Example Terraform workflow:

```bash
terraform init -lockfile=readonly
terraform fmt -check
terraform validate
terraform plan -out=tfplan
terraform show tfplan
terraform apply tfplan
```

These commands illustrate the basic flow. Real pipelines should separate plan and apply jobs, enforce approval permissions, store plan artifacts securely, and guarantee apply consumes the exact reviewed artifact. Plan files can contain sensitive data or infrastructure details, so restrict download permissions and retention duration.

Saved plans can also become stale if state or external conditions change before apply. When Terraform rejects a stale plan or inputs become invalid, generate a new plan and review it again. Do not bypass warnings to force-apply an outdated plan.

In multi-user environments, the state backend requires access control and locking if supported. Locking prevents multiple processes from updating a state simultaneously; it does not replace authorization or coordination of changes across multiple states. Back up state and verify recovery procedures.

## Organizing Consistent Pipelines and Runners

The runner is part of the execution environment and should be managed as a dependency of the IaC workflow. A reproducible pipeline should clearly specify:

1. Runner image or host, operating system, and CPU architecture.
2. Versions of Terraform/OpenTofu, providers, auxiliary CLIs, and script runtimes.
3. How dependencies are installed, lock files, and trusted package sources.
4. Working directory, module paths, locale, encoding, and timezone.
5. Identities, permissions, environment variables, and secret access methods.
6. Required networking, DNS, proxies, certificates, and endpoints.
7. How plan artifacts are generated, stored, approved, and applied.
8. Logs, metadata, and check results retained for traceability.

For example, a team can package the IaC toolchain inside a version-pinned container runner. A container does not make every dependency vanish: the runner still needs cloud permissions, network reachability to APIs, input data, and access to the state backend. However, it standardizes CLI, shell, and library versions between local machines and CI.

Do not embed long-lived credentials inside runner images. Issue short-lived identities at runtime and revoke them when the job completes. If self-hosted runners operate on an internal network, patch them regularly, restrict access, monitor logs, and rotate images through a defined process.

## Testing Reproducibility

Passing syntax checks does not prove a configuration runs reliably on another machine or at another time. Test the workflow's dependencies and assumptions.

Applicable checks include:

- **Input validation:** verify required variables, data types, allowed ranges, regions, accounts, and artifact versions.
- **Version checks:** confirm CLIs, providers, and modules resolve according to lock files or constraints.
- **Path checks:** run from the standard working directory and verify module files are referenced correctly.
- **Clean-environment checks:** run on a fresh runner or clean container to uncover dependencies present only on local workstations.
- **Repeated plan checks:** with identical code, state, and inputs, generate plans multiple times to uncover unexpected diffs; investigate dynamic values or data sources returning changing results.
- **External data checks:** verify schemas, checksums, versions, and behavior when APIs time out or return invalid data.
- **Convergence checks:** after apply, rerun plan to confirm no unexpected pending changes remain.
- **Recovery checks:** verify state backups, importing existing resources, and handling mid-apply interruptions.

A reference workflow:

```mermaid
flowchart TD
    A[IaC code and declared input set] --> B[Standardized, version-pinned runner]
    B --> C[Validate, policy, and dependency checks]
    C --> D[Generate plan]
    D --> E[Review changes and input data]
    E --> F{Approved?}
    F -- No --> G[Fix code or inputs]
    G --> A
    F -- Yes --> H[Apply approved plan]
    H --> I[Verify state and services]
    I --> J[Re-plan to verify convergence]
```

Not every repeated plan needs to be byte-for-byte identical. Some providers return computed attributes or changing metadata without modifying actual resources. Distinguish harmless differences from impactful changes; the goal is zero unintended create, update, replace, or delete actions.

## Example: Same Code Running on a Local Machine and CI

Suppose a module reads a configuration file using `path.cwd`, invokes a Python script to find available subnets, and fetches the latest image from a cloud API. On an engineer's machine, the current directory contains the JSON file, Python is installed, a cloud CLI profile is logged in, and the API returns image ID A. In CI, the runner uses a different working directory, Python is a different version, the profile does not exist, and the latest image has changed to ID B.

Results can diverge across all three sources: paths, execution environment, and external data. The remediation is:

1. Bundle required configuration files inside the module or pass data via validated input variables.
2. Replace the ad-hoc subnet discovery script with an appropriate data source/provider or a preparation step with an explicit output contract.
3. Pin the tested and approved image ID in environment variables.
4. Pin Terraform, provider, runtime, and dependency versions; run on a standardized runner.
5. Generate a plan, review it, and apply the exact approved plan; store run metadata.
6. Run a post-apply plan to verify infrastructure has converged.

Once implicit assumptions are removed, local workstations and CI can operate on the same code and controlled inputs. If target environments differ, express those differences through variables such as region, CIDR, account, or resource size rather than relying on default machine profiles.

## Common Pitfalls

- **Using `timestamp()` to force resource replacement:** plans will continuously show changes because timestamps are always new. Use explicit revisions or release inputs.
- **Relying on the current working directory:** `path.cwd` can differ between workstations and CI. Place files alongside the module or pass paths through a defined interface.
- **Using `latest` for deployments needing reproducibility:** results depend on query timing. Pin tested image IDs, digests, or versions.
- **Omitting lock files from commits:** providers may resolve to different versions on subsequent inits. Track constraints and lock files in Git.
- **Pointing critical modules to mutable Git branches:** module contents can change without changes in the calling repository. Pin versions or commits.
- **Relying on default CLI profiles:** workstations and runners may authenticate to different accounts. Configure explicit identities and permission scopes.
- **Using local scripts without declaring runtimes:** commands may depend on shells, Python, or CLIs present on only one machine. Package and pin runtimes, or use dedicated providers.
- **Storing API-fetched secrets in state without evaluation:** state may retain sensitive values longer than intended. Prefer secret references and runtime retrieval.
- **Applying stale plans after conditions change:** state or external data may have changed. Generate a new plan and re-review when a plan becomes invalid.
- **Treating an empty plan as proof of zero system drift:** providers only observe attributes they support. Combine with monitoring, configuration checks, and appropriate audit processes.

## Checklist for Designing Reproducible Configurations

Before putting an IaC module into shared use, verify:

- Every value affecting resources has an explicit origin: variable, local, output, data source, or referenced resource attribute.
- Values depending on time, randomness, or operational schedules are passed and persisted intentionally.
- No implicit paths, shells, profiles, or tools exist solely on the author's workstation.
- Required CLI, provider, module, image, and package versions are pinned or recorded.
- External data has appropriate schemas, versions, checksums, or validation rules.
- Secrets are supplied via secure mechanisms and do not inadvertently appear in Git, logs, plans, or unprotected state.
- Dependencies between resources and stacks are declared, owned, and have clear deployment order.
- Pipelines execute on standardized runners, generate plans for review, and apply exact approved plans.
- Post-apply verification, drift detection, and state recovery procedures are in place.

## Conclusion

Dependencies on time, execution hosts, and external data can cause identical IaC code to produce different plans or outcomes. To make environments reproducible, teams must convert those dependencies into explicit inputs, pin versions that must remain stable, standardize runners, validate external data, and govern state and plans through controlled workflows.

When every source of change has an owner and is recorded, IaC code becomes easier to review, plans reflect deployment intent more accurately, and drift detection becomes meaningful. This provides the foundation for organizing consistent infrastructure across environments and safely integrating IaC into CI/CD.
