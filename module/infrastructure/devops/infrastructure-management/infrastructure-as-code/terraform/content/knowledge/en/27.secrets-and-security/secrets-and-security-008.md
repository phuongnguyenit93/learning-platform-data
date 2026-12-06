# Evaluating Module Code, Providers, and External Scripts Before Execution

Terraform uses HCL to describe infrastructure, yet configurations also rely on modules, providers, and external programs. When initializing a project, Terraform downloads modules and installs providers from declared sources. During plan, providers are launched to call APIs; data sources can query external services; and external data sources can run local programs. During apply, provisioners such as `local-exec` or `remote-exec` can execute commands on the runner or target machines.

Before using any external dependency, teams must verify its origin, version, transitive dependencies, code contents, and the permissions that component can exercise. Even a small module can pull in nested modules, providers, or scripts. A plan pipeline may already launch providers and query APIs before creating any resources.

This lesson explains how to verify modules/providers, pin versions, inspect dependencies, locate code-execution points, review scripts, protect credentials, and run Terraform in isolated environments. The goal is to bring infrastructure code and external tools into a verifiable delivery workflow.

## 1. Mapping the Attack Surface of a Terraform Project

Before reviewing, list all components that can be downloaded, launched, or granted access:

| Component | When It Can Activate | Risks to Examine |
| --- | --- | --- |
| Terraform module | Source downloaded at init; contents parsed and used in plan/apply | Unverified sources, nested modules, unexpected data sources and resources |
| Provider plugin | Launched by Terraform during plan/apply and provider operations | Malicious binaries, broad API permissions, access to runner files or network |
| Data source | Typically read during plan/refresh once inputs are known | Calling APIs, reading sensitive data, or running external programs |
| External data source | Specified program runs when Terraform reads the data source | Executes a local program right during plan |
| Provisioner | Typically runs when apply creates or destroys a resource depending on provisioner type | Executes shell commands on runner or target machine |
| Module-invoked script | According to provisioner/data source timing and invocation | Shell injection, dynamic code downloads, secret leaks, deleting or altering files |
| Backend and credentials | When Terraform connects to state/backend and providers | Exposing state, tokens, or out-of-scope access |

HCL is declarative, but providers are executable binaries and certain configurations can invoke external tools. Do not equate reading `.tf` files with avoiding shell execution; identify precisely which components run and at which step.

## 2. Understanding the Boundaries Between Init, Plan, and Apply

Terraform commands have distinct impacts:

- `terraform init` downloads modules and installs providers per configuration. This is the external-dependency ingestion step; verify sources and versions before running in an environment with credentials.
- `terraform plan` launches providers to refresh resources, read data sources, and compute a plan. External data sources can run external programs during this step.
- `terraform apply` performs remote resource create, update, or delete actions. Provisioners may execute commands during this process.
- `terraform validate` checks configuration structure and validity after appropriate initialization; this may require loading schemas from provider plugins. It does not prove dependencies are trustworthy or scripts are safe.
- `terraform fmt` standardizes HCL formatting; it is not a security evaluation tool.

A plan is not synonymous with a purely read-only operation. Providers and data sources can access APIs, read metadata, or execute external programs. Run plans on untrusted code inside an isolated runner with restricted credentials.

## 3. Verifying Module Sources

Modules can originate from the Terraform Registry, private registries, Git repositories, or local paths. Each source requires appropriate verification:

- Public registry: inspect namespace, module name, publisher, documentation, version history, and linked source repository.
- Private registry: confirm hostname, owning organization, publish permissions, and internal review process.
- Git: verify organization/repository, access controls, commit history, tags, and contents at the referenced revision.
- Local path: inspect the physical directory, included files, and changes within the same repository.

Do not trust a module merely because its name resembles a popular project. Typosquatting names, similar namespaces, or forked repositories can point to different code. Cross-check source addresses against your organization's approved dependency list.

Registry module example:

```hcl
module "network" {
  source  = "terraform-aws-modules/vpc/aws"
  version = "= 5.8.1"
}
```

Exact version constraints pin the intended module version. Before using it, still inspect the source and dependencies that version pulls in.

## 4. Pinning Modules to Immutable Versions or Revisions

Registry modules can use the `version` attribute. For critical deployment environments, pinning an exact version avoids automatically pulling new changes just because the publisher releases a newer version.

Git-sourced modules can reference a full commit SHA:

```hcl
module "compute" {
  source = "git::https://github.com/example-org/terraform-modules.git//modules/compute?ref=7d2c4a1f9b6e8d3c5a0f1234567890abcdef1234"
}
```

This SHA only illustrates the format; projects must substitute a verified commit. Branch references like `main` or tags can be moved depending on repository policy. An immutable commit SHA lets reviewers verify the exact module contents retrieved.

Do not assume `.terraform.lock.hcl` locks module versions. Terraform's dependency lock file tracks provider packages; Registry/Git modules must be managed via version constraints or revisions in `source`.

## 5. Inspecting Nested Modules and Transitive Dependencies

One module can call another module. Therefore, reviewing only the top-level module directory is insufficient. Trace the full dependency tree:

```hcl
module "application" {
  source  = "example-org/application/aws"
  version = "2.4.0"
}
```

Inside the application module, there may be further module calls, provider requirements, data sources, or provisioners. Inspect:

- Every direct and indirect module source declared.
- Versions or revisions of each module.
- Provider sources and version constraints required by those modules.
- Scripts, templates, and files referenced via `path.module`.
- Whether modules create IAM roles, policies, keys, network rules, or public resources.
- Behavioral changes between the current version and the target upgrade version.

Do not rely solely on READMEs or examples. Inspect the actual code Terraform will download and execute. A module can change behavior in a new version while keeping its input/output interface nearly identical.

## 6. Verifying Provider Sources and Publishers

Providers are executable plugins, typically launched as separate processes by Terraform. A provider can use runner-supplied credentials to call cloud or external system APIs.

Explicitly declare the source:

```hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}
```

When reviewing a provider:

- Confirm the full source address, e.g., `registry.terraform.io/hashicorp/aws`.
- Check the namespace/publisher and distribution channel.
- Read documentation, release notes, and changes impacting permissions or behavior.
- Confirm the provider version is compatible with modules across the dependency tree.
- Prefer organization-approved registries or internal mirrors.
- Verify signature/provenance details when supplied by the distribution source.

Never trust a provider merely because its local name in HCL looks familiar. The source address determines which plugin is downloaded.

## 7. Pinning Providers and Reviewing the Dependency Lock File

Version constraints bound allowed versions; `.terraform.lock.hcl` records the exact selected provider version and checksums for package verification.

Exact constraint example:

```hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "= 5.86.0"
    }
  }
}
```

Even for projects allowing a version range, the lock file must be committed so machines and pipelines use identical provider selections. When upgrading, follow an intentional process, review version/hash diffs, and run appropriate checks.

Checksums in the lock file detect packages that fail to match recorded packages. They do not prove the provider behaves safely; initial trust still depends on publisher, registry, signatures, and review workflows.

Never manually edit checksums to bypass installation errors. If a checksum differs from expectations, verify the source and package before updating the lock file.

## 8. Identifying Execution Points in HCL

When reviewing configurations, look for blocks and attributes that can invoke programs or create access:

| Construct | What to Examine |
| --- | --- |
| `provisioner "local-exec"` | Shell command running on the machine executing Terraform |
| `provisioner "remote-exec"` | Commands running on a remote machine over the configured connection |
| `provisioner "file"` | Files copied to the target machine; inspect file source and contents |
| `data "external"` | Local program executed to feed data to Terraform |
| Third-party provider `data` | Provider may call external APIs or services |
| `provider` configuration | Credentials, endpoints, assume role, proxies, and permissions |
| `null_resource` or `terraform_data` with provisioner | Lifecycle-bound tasks that can execute shell commands |

A regular data source does not execute shell commands by default, yet its provider remains a plugin capable of calling APIs. External data sources are a special case because the configuration explicitly specifies a program to run.

## 9. Evaluating the `local-exec` Provisioner

`local-exec` runs commands on the machine executing Terraform, usually a workstation or CI runner. Commands can access files, environment variables, credentials, and networks granted to the Terraform process.

Example:

```hcl
resource "terraform_data" "bootstrap" {
  provisioner "local-exec" {
    command     = "bash scripts/bootstrap.sh"
    interpreter = ["/usr/bin/env", "bash"]
    working_dir = path.module

    environment = {
      DEPLOY_ENV = var.environment
    }
  }
}
```

During review, identify the actual script invoked, script contents, interpreter, working directory, file permissions, and dependencies inside the script. Do not stop at the `command` line since the actual behavior lives inside the called file.

Avoid interpolating untrusted inputs directly into shell strings. Pay close attention to values from variables, outputs, tags, or API data that could contain shell control characters. Whenever possible, use dedicated providers/resources instead of provisioners. HashiCorp recommends treating provisioners as a last resort because Terraform cannot fully model the behavior and outcomes of arbitrary commands.

The `terraform_data` example requires Terraform 1.4.0 or later. Provisioners attached to a resource run only according to the resource's lifecycle; this example illustrates an execution point during resource creation.

## 10. Evaluating `remote-exec` and `file` Provisioners

`remote-exec` runs commands on a remote machine, typically over SSH or WinRM; `file` copies files from the Terraform runner to the target machine. These provisioners directly affect the operating system and applications.

Before approving, verify:

- Whether the target machine matches the intended hostname/IP and environment.
- Whether SSH/WinRM credentials carry least privilege and appropriate lifetimes.
- Whether scripts download fresh code from the Internet or unpinned sources.
- Whether commands modify firewalls, users, services, packages, or system files.
- Whether backup, rollback, and output verification steps exist.
- Whether copied files contain secrets or private keys.

Never put private keys or passwords in HCL, source repositories, command arguments, or plan output. Use a secret manager or organization-approved short-lived authentication mechanism.

## 11. Evaluating External Data Sources

The `external` provider invokes an external program to query data. The program is declared in `program` and can run whenever Terraform reads the data source, typically during plan/refresh if inputs are known.

Example:

Declare the `external` provider in the root module:

```hcl
terraform {
  required_providers {
    external = {
      source  = "hashicorp/external"
      version = "~> 2.3"
    }
  }
}
```

```hcl
data "external" "image_metadata" {
  program = [
    "python3",
    "${path.module}/scripts/read_image_metadata.py"
  ]

  query = {
    image_id = var.image_id
  }
}
```

Review both the executable and the specified script. Declare the `external` provider in `required_providers` and pin its version; use paths anchored to `path.module` to locate scripts reliably regardless of the runner's working directory. Check whether the script reads credential files, calls metadata services, exfiltrates data, writes files, or spawns further commands. Also inspect whether returned data feeds into critical resources.

An external data source should be a small query program with deterministic inputs/outputs and no side effects. If a script modifies infrastructure or deploys software, use a dedicated deployment mechanism with clear state and lifecycle.

## 12. Reviewing Shell Scripts Before Execution

Read every script invoked directly or indirectly. For shell scripts, check:

- Shebang and actual interpreter.
- Handling of arguments, whitespace, special characters, and empty values.
- Commands downloading files, extracting archives, installing packages, or running executables.
- Source URLs, versions, and checksums of downloaded artifacts.
- `sudo` usage, user/group changes, and file permissions.
- Commands deleting, overwriting, moving, or altering directories.
- Commands modifying firewalls, routes, DNS, services, or user accounts.
- Error handling, exit codes, retries, timeouts, and cleanup.
- Whether logs accidentally print secrets or tokens.

Patterns such as `curl ... | sh`, `wget ... -O- | bash`, `eval`, `Invoke-Expression`, `base64 -d | sh`, `sudo`, `rm -rf`, or shell commands assembled from dynamic inputs demand close scrutiny. They do not automatically prove malicious intent, but they can conceal downloading and running code, executing unsafe strings, or deleting data.

For PowerShell scripts, watch for `Invoke-Expression`, downloading scripts from mutable URLs, altering execution policies, and recursive deletions. For Python/Node, check installed packages, subprocesses, file access, and network connections.

## 13. Verifying Script Artifacts and Dependencies

Scripts may invoke additional executables, package managers, container images, or binaries downloaded at runtime. These are transitive dependencies requiring review just like modules and providers.

You should:

- Pin packages to exact versions.
- Use package manager lock files when supported by the ecosystem.
- Pin container images by digest rather than mutable tags.
- Download artifacts from approved registries or repositories.
- Verify checksums/signatures against trusted sources.
- Avoid downloading scripts from default branches or URLs lacking fixed revisions.
- Record tool versions required to reproduce results.

Never treat a script running successfully as proof of a trustworthy source. Code can work properly on one run yet serve altered contents on the next download.

## 14. Looking for Signs of Credential and Sensitive Data Access

When reading modules and scripts, watch for paths and environment variables that can hold credentials:

- `~/.aws/credentials`, `~/.config/gcloud`, and similar CLI config files.
- Environment variables named with `TOKEN`, `SECRET`, `PASSWORD`, or `PRIVATE_KEY`.
- SSH keys, certificates, kubeconfigs, and credential helpers.
- Terraform state, plan files, and working directories.
- Cloud instance metadata endpoints and workload identities.
- CI variables containing access tokens or deployment keys.

Assess whether the script reads, copies, encodes, uploads, or prints this data. Base64 encoding does not make a secret safe. Nor should you assume values marked `sensitive = true` stay out of Terraform state; `sensitive` primarily controls display while values can still persist in state.

## 15. Inspecting Network Access and Metadata Services

Providers and scripts can connect to the Internet, internal APIs, or metadata services. Review URLs, hostnames, IPs, proxies, and endpoints passed via variables.

Pay special attention to:

- Connections to cloud metadata addresses such as `169.254.169.254`.
- Downloading executables or scripts from untrusted domains.
- Uploading state, plans, logs, or configuration files to external services.
- Connections to internal endpoints reachable by the runner over VPN/VPC.
- Modifications to DNS, proxies, or certificate trust stores.

Metadata services can issue instance/workload credentials. If a script does not need those permissions, runners should be configured to block access or issue only a restricted identity. Network egress allowlists help limit the ability of code to pull extra payloads or exfiltrate data.

## 16. Checking IAM Behavior and Cloud Permissions

A module can create roles/policies or assign permissions to principals. Providers also use active credentials to call APIs. Reviews must examine both the permissions of the entity running Terraform and the permissions granted to new infrastructure.

Check:

- Whether IAM policies use wildcard resources/actions.
- Whether trust policies allow unintended principals to assume roles.
- Whether permissions allow creating long-lived access keys or altering admin policies.
- Whether permissions allow reading out-of-scope secrets, snapshots, databases, or buckets.
- Whether the provider assumes roles into other accounts.
- Whether scripts reuse runner credentials to invoke cloud CLIs.

Prefer short-lived roles, least privilege, and separated identities for plan and apply. Do not grant broad production rights to pull request review jobs just so Terraform can read every resource.

## 17. Recognizing Suspicious Code Patterns

Indicators worth flagging in reviews:

| Indicator | Potential Risk | How to Verify |
| --- | --- | --- |
| Download script and pipe directly to shell | Running unreviewed code | Download pinned artifact, inspect contents and checksum |
| Shell command assembled from variables | Injection or unintended command execution | Check quoting, validate inputs, and replace with API/provider if available |
| Reading out-of-scope credential files | Secret harvesting | Determine reason, permissions, and data flow |
| Sending requests to unfamiliar domains | Exfiltration or payload download | Verify domain, owner, TLS, and purpose |
| Encoding then printing/pushing data | Obfuscating secrets or payloads | Trace data source and destination |
| Creating users/keys or elevating admin rights | Persistence or privilege escalation | Review policies, trust relationships, and approvals |
| Deleting directories or state | Data loss, environment disruption | Verify paths, conditions, and rollback |
| Running commands in a data source | Executes right during plan/refresh | Review executable and isolate runner |

Do not conclude code is malicious from a single keyword. A `curl` command might fetch a valid artifact; `sudo` might be required for OS configuration. Trace inputs, permissions, network destinations, artifacts, and actual impact.

## 18. Using Static Analysis Tools

Static analysis tools help detect risky configurations before plan/apply:

- `terraform validate` checks configuration structure and validity.
- `TFLint` checks common errors and Terraform/provider conventions.
- `Checkov`, `Trivy config`, or `Terrascan` scan for risky cloud configurations.
- `Semgrep` matches patterns in HCL, shell, Python, or other scripts.
- `Gitleaks` or equivalent tools find accidentally committed secrets.
- `ShellCheck` detects bugs and dangerous patterns in shell scripts.

These tools assist reviews; they do not prove a module/provider is completely safe. Keep rules updated, inspect false positives, and interpret findings in context. Never execute a script solely because a scanner reported no errors.

## 19. Reviewing Changes Between Two Module/Provider Versions

Treat dependency upgrades like source code changes:

1. Identify the current version/revision and the target version/revision.
2. Read release notes, migration guides, and security advisories.
3. Diff source or changelogs between both revisions.
4. Check for newly added submodules, providers, and scripts.
5. Look for changes to IAM permissions, networking, encryption, secrets, and provisioners.
6. Intentionally update constraints/lock file.
7. Run static checks in an appropriate environment.
8. Generate a plan with restricted credentials and review the diff.
9. Apply only after both the dependency and plan are approved.

Avoid bundling unrelated module/provider upgrades into one large change if doing so obscures root cause analysis when something breaks.

## 20. Isolating the Terraform Execution Environment

Untrusted code must be tested inside temporary runners or sandboxes:

- Use ephemeral runners provisioned fresh per job and destroyed afterward.
- Never mount personal directories, SSH keys, or unrelated credentials.
- Restrict network egress; permit only required registries and APIs.
- Use isolated workspace filesystems avoiding host access.
- Do not grant the Docker socket or administrator rights unless required.
- Separate review environments from production accounts.
- Collect logs under access control and avoid recording secrets.
- Expire sensitive artifacts per retention policy.

A container is not automatically a safe sandbox if mounted with the host filesystem, Docker socket, or broad credentials. Evaluate the actual privileges the process can exercise.

## 21. Separating Plan and Apply Permissions

Plan typically needs to read resources and call data sources; apply needs create, update, and delete permissions. Separating identities reduces blast radius if pull request code is untrusted.

A reference model:

| Stage | Recommended Permissions | Goal |
| --- | --- | --- |
| Static review | No cloud credentials | Read and analyze source |
| Init/validate | Access only to required registry/mirror; no cloud credentials unless needed | Download pinned dependencies, load provider schemas, and validate config in isolated runner |
| Plan | Read-only APIs or minimal read rights | Refresh and compute changes |
| Apply | Environment-scoped deploy role with approval | Execute approved changes |

Some data sources or providers may require broader read rights than expected; examine each actual API. Never let jobs from forks or untrusted pull requests access production secrets. Grant apply permissions only after verifying the commit, plan artifact, and approver.

## 22. Protecting Secrets in Configuration, Scripts, and State

Never hardcode access keys, passwords, tokens, or private keys in HCL, scripts, variable defaults, command arguments, or repositories.

Prefer:

- Workload identities or short-lived roles over long-lived access keys.
- Organization-approved secret managers.
- Passing secrets via appropriately scoped and time-limited CI secrets.
- Disabling shell tracing like `set -x` when handling secrets.
- Never using `echo` to debug credentials.
- Avoiding secrets on the command line where process lists and logs can expose them.
- Protecting backend state, plan files, and logs because they can contain sensitive values.

Example marking a sensitive output:

```hcl
output "database_password" {
  value     = var.database_password
  sensitive = true
}
```

The `sensitive` attribute instructs Terraform to mask values in certain display outputs. It does not encrypt values in state and does not replace backend access controls.

## 23. Pull Request Review Process with External Dependencies

A pull request adding a new module, provider, or script can be reviewed as follows:

1. Identify the new component and the rationale for using it.
2. Check source, publisher, version/revision, and provenance.
3. Read all directly invoked code and transitive dependencies.
4. Search for provisioners, external data sources, shell commands, network calls, and credential access.
5. Inspect IAM, endpoints, encryption, secrets, and read/written data.
6. Run static scanners in an environment with no production credentials.
7. Run init/validate/plan in an isolated runner under least privilege.
8. Review warnings, logs, and plan artifacts.
9. Require security approval when new permissions or execution points are introduced.
10. Allow apply only after both the commit and plan are approved.

If a dependency's source or behavior cannot be verified, do not admit it into a pipeline with deployment privileges. Substitute an organization-approved provider/module or vendor reviewed code into an internal repository.

## 24. Example Review of a Module with a Provisioner

Suppose a new module declares:

```hcl
resource "terraform_data" "setup" {
  provisioner "local-exec" {
    command     = "bash scripts/setup.sh"
    working_dir = path.module
  }
}
```

Reviewers must open `scripts/setup.sh` and check whether it:

- Downloads additional scripts or binaries.
- Uses pinned URLs and verifies checksums.
- Reads credentials from home directories or the environment.
- Sends data externally.
- Modifies OS configurations or creates users.
- Deletes files, directories, or state.
- Handles errors and rollback.

If the script fetches an installer from a mutable URL and runs it directly, require pinning the artifact and verifying its contents beforehand. If the task can be performed using dedicated resources/providers, prefer modeling it in Terraform over arbitrary commands.

Never test scripts on a workstation holding production credentials. Use a temporary runner with dummy data, least privilege, and restricted networking to verify reviewed behavior.

## 25. Pre-Execution Evaluation Checklist

- [ ] Verified module source, publisher, and repository.
- [ ] Registry modules use explicit versions; Git sources use immutable revisions.
- [ ] Inspected nested modules and transitive dependencies.
- [ ] Verified provider source address and publisher.
- [ ] Provider versions controlled via constraints and lock file.
- [ ] Package checksums/signatures verified against trusted sources.
- [ ] Identified provisioners, external data sources, and invoked programs.
- [ ] Read all scripts and their dependencies.
- [ ] Checked for shell injection, code download commands, file deletions, and credential access.
- [ ] Checked URLs, metadata endpoints, and network egress.
- [ ] IAM policies and provider permissions follow least privilege.
- [ ] Secrets are not hardcoded or logged/passed on command lines.
- [ ] Static scanners ran in an appropriate environment and findings were reviewed.
- [ ] Runners are isolated without unnecessary production credentials.
- [ ] Plan artifacts, state, and logs are protected.
- [ ] Apply uses only approved commits/plans.

## 26. Self-Check Questions

1. Why does declarative HCL not mean all Terraform operations avoid executing code?
2. How do Registry module versions and Git commit SHAs help control sources?
3. Does `.terraform.lock.hcl` lock providers or modules?
4. During which phases can provider plugins execute?
5. Why can an external data source execute a program during `plan`?
6. Where do `local-exec` and `remote-exec` run their commands?
7. What risks arise when interpolating dynamic inputs into shell commands?
8. Why does `sensitive = true` not guarantee a secret stays out of state?
9. What can static scanners detect, and what can they not prove?
10. Why is it important to separate plan and apply permissions while isolating runners?
11. What evidence should be verified before trusting a new module/provider?
12. When should provisioners be replaced by dedicated resources/providers?

By answering these questions, learners can trace the origin and dependencies of modules/providers, identify where Terraform can launch code, review scripts and permissions, and onboard dependencies into pipelines with proper version, credential, and execution environment controls.
