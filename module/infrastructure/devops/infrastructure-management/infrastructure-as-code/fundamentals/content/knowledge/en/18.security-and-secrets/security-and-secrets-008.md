# Checking Source, Version, and Execution Permissions of Providers or Modules

Infrastructure as Code (IaC) relies on external components to describe and manage infrastructure. Terraform or OpenTofu downloads provider plugins to communicate with cloud APIs; modules supply reusable configuration blocks; other dependencies may provide scripts, templates, or helper tools. If a download source is untrusted, versions shift unexpectedly, or the runner holds overly broad permissions, a single plan/apply run can become an avenue for introducing malicious code or unauthorized infrastructure changes.

Therefore, IaC reviews must verify three separate questions: **where does the dependency come from, which version is used, and with what permissions does that code or plugin run**. Pinning a version only controls reproducibility; it does not prove the publishing source is safe. A validly signed provider can still exhibit improper behavior; a module fetched from a trusted repository can still contain provisioner commands or invoke providers with broad permissions.

This guide covers controlling the source, version, integrity, and execution permissions of providers and modules in Terraform and OpenTofu, as well as building safe dependency review, testing, and deployment workflows in CI/CD.

## 1. Distinguishing Providers and Modules

Providers and modules serve different roles and therefore must be evaluated for different risks.

A **Provider** is a plugin that enables Terraform/OpenTofu to communicate with a platform or service—such as AWS, Azure, Google Cloud, Kubernetes, or DNS providers. The CLI launches provider plugins during execution. Plugins can read configurations, receive credentials from the environment, and call APIs for requested actions.

A **Module** is a collection of Terraform configuration files packaged for reuse. Modules can create resources, call child modules, declare data sources, and inherit provider configurations from the root module. Modules are usually not standalone executable plugins, yet their internal configurations can trigger external behavior through providers, external data sources, provisioners, or other dependencies.

| Component | Role | Risks to Review |
|---|---|---|
| Provider plugin | Interfaces with APIs and manages resources/data sources | Plugin code, publishing source, signature/checksum, credentials, and API permissions |
| Registry module | Reuses IaC configuration | Source code, version, transitive dependencies, provisioners, and providers used |
| Git module | Fetches configuration from a repository | Repository owner, commit/ref, access permissions, and change history |
| Local module | Uses configuration in filesystem/repository | Changes within the same repository, path, and edit permissions |
| Provisioner | Runs commands at resource creation/update/destruction | Shell commands, OS permissions, network access, and secrets |
| External data source | Runs a program to return data for planning | Executable invoked, inputs/outputs, environment, and runner permissions |

Do not apply the exact same checklist to every dependency type. Providers require checking plugin binaries and API permissions; modules require inspecting HCL code, sources, dependency graphs, and behaviors triggered by configuration.

## 2. Supply Chain Risks of IaC Dependencies

A dependency can become an entry point if altered or spoofed. Common scenarios include:

- **Typosquatting:** provider/module names closely resembling popular dependencies but under a different namespace.
- **Dependency confusion:** pipelines downloading public packages instead of private internal ones sharing the same name, or misconfigured source precedence.
- **Repository takeover:** publishing accounts or repositories getting hijacked.
- **Altered releases:** tags or branches moved to point to different commits.
- **Untrusted transitive dependencies:** a trusted module calling a child module or provider that has not been reviewed.
- **Swapped packages:** downloaded binaries differing from previously vetted packages.
- **Overly broad permissions:** plugins or commands inside modules running with credentials able to modify resources beyond necessary scope.

Risk does not lie solely in malware. A new version can alter defaults, schemas, or resource behavior, triggering replacements, widening network access, or changing security policies unnoticed by reviewers.

Consequently, dependencies require approved sources, reproducible versions, verified integrity, and bounded execution permissions.

## 3. Declaring Provider Sources Explicitly

In Terraform, `required_providers` declarations should explicitly specify both `source` address and `version` constraint.

Example:

~~~hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}
~~~

The source address identifies the namespace and provider name. `hashicorp/aws` explicitly specifies the AWS provider under the HashiCorp namespace. Avoid relying on short names or implicit namespaces when full declarations can be provided.

For internal providers, the source address must point to the private registry's hostname/namespace per organizational conventions. Verify hostnames and namespaces against an allowlist; do not automatically fall back to a public registry if an internal provider is not found.

### Provider Allowlist

Organizations can maintain a list of approved providers:

| Provider | Approved Source | Usage Scope |
|---|---|---|
| AWS | hashicorp/aws | AWS cloud resources |
| Kubernetes | hashicorp/kubernetes | Resources inside designated clusters |
| Random | hashicorp/random | Random values for configuration |
| Internal provider | Organization's private registry | Internal APIs or platforms |

The table above is just an example. Actual lists must be maintained by platform/security owners, with a request process for new providers and documented justifications.

Checking sources prevents accidentally downloading a package of the same name from another namespace. However, a valid namespace alone does not prove a provider is safe; also review publisher, release, signature/checksum, changelog, and the permissions the plugin will receive.

## 4. Version Constraints and Actually Installed Versions

Version constraints in `required_providers` define which versions the configuration accepts. Example:

~~~hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}
~~~

The `~> 5.0` constraint allows versions from `5.0.0` up to, but excluding, `6.0.0`. The `~> 5.0.0` constraint allows versions from `5.0.0` up to, but excluding, `5.1.0`. Choosing constraints depends on update policies and tested compatibility.

Distinguish between:

- **Version constraint:** the range of versions accepted by the configuration.
- **Selected version:** the version chosen during dependency initialization.
- **Lock file:** records the selected provider versions and accepted checksums.

Broad constraints let you pick up compatible updates within allowed bounds, but can cause initializations on two machines to pick different versions if no lock file is used. Overly narrow constraints can delay security updates. Combine constraints with a lock file and controlled upgrade schedules.

## 5. Using `.terraform.lock.hcl` Properly

Terraform creates `.terraform.lock.hcl` to record selected provider versions and accepted package checksums. This file should be committed alongside the root module configuration so subsequent `init` runs install the same versions and verify packages.

Abbreviated example:

~~~hcl
provider "registry.terraform.io/hashicorp/aws" {
  version     = "5.XX.X"
  constraints = "~> 5.0"
  hashes = [
    "h1:...",
    "zh:..."
  ]
}
~~~

Hash values in the example are illustrative only. Never fabricate or copy unverified hashes.

In CI, you can use:

~~~bash
terraform init -input=false -lockfile=readonly
~~~

The `-lockfile=readonly` flag instructs Terraform not to update the lock file during `init`. If dependencies are not properly locked, the pipeline fails so the team handles the change in a pull request.

Never delete `.terraform.lock.hcl` to "fix init errors" without identifying the root cause. Do not exclude lock files from version control in projects requiring repeatable deployments.

### What Does the Lock File Protect?

The lock file pins provider versions and verifies package integrity against trusted checksums. It does **not**:

- Lock the Terraform CLI version.
- Lock registry module versions.
- Lock Git module commits.
- Prove provider logic is safe.
- Limit a provider's API permissions.
- Replace source and release signature reviews.

Thus, the lock file is one dependency control layer, not a comprehensive safety certification.

## 6. Verifying Provider Checksums and Signatures

When installing providers from a registry, Terraform can verify package signatures if the publisher provides a supported signing mechanism and verify checksums against the lock file. Reviewers should inspect publisher/fingerprint information and verified package sources.

Principles:

- Install providers from approved registries or mirrors.
- Check provider publisher and verification status.
- Review fingerprints/signatures when initializing or adding new providers.
- Inspect checksum provenance before accepting lock file updates.
- Commit lock files after dependencies are verified.
- Never manually add checksums from untrusted sources.
- Use the same lock file across supported CI/dev platforms.

A verified publisher badge on a registry is a helpful signal of publisher identity per registry mechanics, but it does not prove every version is bug-free or free of malicious behavior. You still must review releases, changelogs, security advisories, and permission scopes.

### Preparing Checksums for Multiple Platforms

If developers and CI use different operating systems/architectures, the lock file may need corresponding checksums. Terraform supports:

~~~bash
terraform providers lock -platform=linux_amd64 -platform=windows_amd64
~~~

Add only platforms actually required. After updating the lock file, review the diff and verify packages/signatures per organizational procedures. Never manually edit hashes just to make a pipeline pass.

## 7. Controlled Provider Upgrades

Do not let every pipeline automatically upgrade providers at runtime. An upgrade workflow can include:

1. Select target provider and version.
2. Read release notes, breaking changes, and security advisories.
3. Update version constraints if needed.
4. Run `terraform init -upgrade` in a controlled upgrade branch.
5. Review changes in `.terraform.lock.hcl`.
6. Run `fmt`, `validate`, `lint`, and module tests.
7. Generate plans for representative environments.
8. Inspect replacements, defaults, and behavioral changes.
9. Merge after review and roll out environment by environment.
10. Monitor post-upgrade errors and maintain an appropriate rollback option.

Example:

~~~bash
terraform init -upgrade
terraform providers
terraform validate
terraform plan
~~~

`terraform init -upgrade` can update provider selections within constraint bounds and re-download modules per their version constraints. The lock file records providers only; module versions remain governed by module configurations or Git refs. Therefore, run upgrades only in reviewed upgrade workflows checking both provider and module diffs; routine deployment CI should use the existing lock file and declared versions/refs.

Avoid upgrading multiple major providers simultaneously unless you can isolate which provider caused a change. Separating upgrades into related groups makes investigation and rollback easier.

## 8. Declaring and Pinning Registry Module Versions

Modules from the Terraform Registry can declare source and version:

~~~hcl
module "network" {
  source  = "terraform-aws-modules/vpc/aws"
  version = "3.2.1"

  name = "payments"
  cidr = "10.40.0.0/16"
}
~~~

`3.2.1` is an illustrative version; replace it with a version vetted and approved by the organization. Never use an arbitrary version simply because it is the latest.

Registry modules have their own version constraints inside the `module` block. Review:

- Namespace and publisher.
- Module version.
- Source code of that exact version.
- Module provider requirements.
- Child modules invoked by the module.
- Provisioners, external data sources, and behaviors with external effects.
- Breaking changes and migration notes.

### Module Versions Are Not in the Provider Lock File

`.terraform.lock.hcl` locks provider dependencies, not module versions. Registry module versions are declared in module configurations; Git modules must be controlled via ref/commit. Thus, looking solely at the lock file cannot tell you which versions of all module dependencies are in use.

For registry modules, use exact versions or narrow constraints per organizational policy. If using constraints permitting multiple versions, ensure module update and review workflows are controlled.

## 9. Using Git Modules with Immutable Refs

Modules can be fetched from Git repositories:

~~~hcl
module "network" {
  source = "git::https://github.com/example-org/iac-modules.git//modules/network?ref=0123456789abcdef0123456789abcdef01234567"
}
~~~

The example uses an illustrative commit SHA. In actual configurations, substitute the reviewed commit hash from the right repository.

Do not use mutable branches like `main` for production dependencies because branch contents can change without editing the module call configuration. Tags can also be moved if repository settings permit; enforce tag protection policies or prefer full commit SHAs.

When using Git modules:

- Verify repository owner and URL.
- Use full commit SHAs or immutable protected refs.
- Review commit diffs and history.
- Inspect child modules and dependent sources.
- Check runner token/SSH access permissions.
- Never use personal credentials with repository write access in CI.
- Record module commits in artifacts or deployment metadata.

An immutable ref guarantees reproducing exact source code, yet does not prove that commit is safe on its own. Review code and publishing sources before approving.

## 10. Local Modules and Repository Trust Boundaries

Local modules are typically referenced via relative paths:

~~~hcl
module "compute" {
  source = "./modules/compute"
}
~~~

Local modules do not have independent registry versions. Their version is tied to the commit of the repository containing both root and child modules. When a pull request edits both root and local modules, reviewers must inspect the entire diff affecting that dependency.

Rules:

- Never use paths pointing to uncontrolled directories on runners.
- Never mount directories containing secrets or out-of-scope sources.
- Review local module changes alongside root configurations.
- Record the deployed repository commit.
- Extract modules with independent release lifecycles into separate repositories/registries when needed.
- Never assume a local module is safe solely because it lives in the same repository.

If a module is sourced from a directory written by another job, ensure that job is a trusted source and its contents cannot be altered between review and apply.

## 11. Inspecting Transitive Dependencies

A module can invoke multiple child modules and require multiple providers. Reviewing only top-level modules is insufficient.

Example dependency graph:

~~~mermaid
flowchart TD
    A["Root configuration"] --> B["Network module"]
    A --> C["Application module"]
    C --> D["Database module"]
    C --> E["Monitoring module"]
    B --> F["AWS provider"]
    D --> F
    E --> G["Monitoring provider"]
~~~

Inventory transitive dependencies:

- Direct modules and child modules.
- Providers required by each module.
- Registry, Git, or local path sources.
- Version constraints/refs.
- Provider aliases and how providers are passed.
- Provisioners/external programs.
- Scripts invoked during plan/apply.
- Unused or removable dependencies.

Use inspection commands:

~~~bash
terraform providers
terraform init -lockfile=readonly
~~~

`terraform providers` displays provider requirements across the configuration/module tree. This command assists provider dependency reviews, but it is not a complete inventory tool for all module sources, commits, or runtime behaviors. Inspect sources and versions in module configurations alongside the repository's dependency graph.

## 12. Inspecting Execution Behaviors in Modules

Modules are typically HCL, yet internal configurations can trigger commands or executables. Items to look for in code reviews:

- `local-exec` and `remote-exec` provisioners.
- External data sources.
- Providers capable of running commands or calling external APIs.
- Scripts referenced via `file()` or templates.
- Modules invoking programs through specialized providers.
- Shell commands using environment variables or credentials.
- URLs downloading binaries or scripts during deployment.

Example provisioner:

~~~hcl
resource "terraform_data" "bootstrap" {
  provisioner "local-exec" {
    command = "./scripts/bootstrap.sh"
  }
}
~~~

This command runs on the machine executing Terraform when the resource is created according to provisioner conditions. If the CI runner holds permissions to read secrets, write to repositories, or administer the cloud, the script can inherit those permissions.

Provisioners are generally harder to predict and manage than native resources. Use them only with clear justification; prefer declarative, testable configuration mechanisms. When unavoidable, review scripts, pin dependencies, restrict permissions, and inspect logging.

### External Data Sources

An external data source executes an external program to return data to Terraform. It can be invoked during `plan` whenever data needs to be read. Therefore, do not assume only `apply` can execute code from dependencies.

Inspect the invoked executable, path, inputs, outputs, environment, and network access. Never use external programs that download commands from unfixed URLs or execute unverified data.

## 13. Execution Permissions of Provider Plugins

Provider plugins run as subprocesses of Terraform/OpenTofu and typically inherit the permissions of the OS account running the CLI or runner. Providers also receive configurations and credentials supplied by the pipeline to call APIs.

This means a provider can potentially:

- Read environment variables and files accessible to the process.
- Call APIs using configured credentials.
- Read data from resources/data sources.
- Create, update, or delete resources within IAM/API permissions.
- Access networks reachable by the runner.

Never run unapproved providers on personal workstations or runners with broad administrative privileges. An untrusted plugin can leverage process permissions to read files, harvest credentials, or exfiltrate data.

Distinguish OS permissions from cloud API permissions:

- OS permissions determine which files, processes, and networks the plugin can access.
- Cloud API permissions determine which actions the plugin can perform on resources.
- Backend permissions determine whether the CLI can read or write state.

Constrain all three layers rather than restricting IAM alone.

## 14. Separating Cloud Permissions by Stage and Scope

Use separate identities per environment and pipeline when possible:

| Stage | Required Permissions | Controls |
|---|---|---|
| Validate/static scan | Read repository | Do not grant cloud credentials if unnecessary |
| Plan | Read state and query APIs needed for refresh/data sources | Narrow read role, minimal backend lock permissions |
| Apply | Create/modify/delete resources within assigned scope | Dedicated write role, approvals, and protected environment |
| Cleanup | Tear down designated lab resources | Role scoped by account, tag, resource scope, and duration |
| Module release | Read/write publishing registry or repository | Only release identities permitted to publish |

Plan does not always require strictly read-only permissions: backend locking may require lock write operations; some APIs or providers have auxiliary behaviors. Determine exact required permissions per backend and provider rather than defaulting to admin roles.

Never grant production write credentials to pull requests from forks or untrusted sources. Runners processing untrusted code must not access deployment secrets or tokens.

## 15. Using OIDC or Short-Lived Credentials

Where supported by cloud and CI platforms, prefer identity federation/OIDC to issue short-lived credentials to jobs. This reduces the need to store long-lived access keys in CI variables or repositories.

Principles:

- Bind trust policies to appropriate repositories, organizations, branches, or protected environments.
- Constrain audience and subject claims.
- Issue roles per plan/apply stage.
- Set short session durations matching job runtime.
- Never write tokens or credentials to logs.
- Revoke permissions or sessions when a pipeline compromise is detected.
- Never use personal developer tokens as default pipeline credentials.

OIDC only solves identity issuance; it does not restrict permissions on its own. Assumed roles still need least-privilege policies scoped by resource, action, account, and region.

## 16. Isolating Runners and Controlling the Execution Environment

Runners form a critical security boundary because providers, scripts, and provisioners execute inside them.

Apply:

- Ephemeral runners or runners recreated after sensitive jobs.
- OS accounts without unnecessary administrative privileges.
- Workspaces containing only needed source and artifacts.
- Never mount users' home directories or credential stores.
- Never mount host Docker sockets or broad host filesystems unnecessarily.
- Restrict outbound networking to required registries, cloud APIs, and endpoints.
- Separate runners for untrusted pull requests from production apply runners.
- Pin images/toolchains by digest or vetted versions.
- Purge plan files, state exports, and temporary secrets after jobs per policy.
- Collect logs/audits without recording sensitive contents.

If runners are reused across repositories or teams, a malicious job could leave files, processes, or credentials for subsequent jobs. Isolated, short-lived runners reduce residual risk.

## 17. Controlling Private Module/Provider Sources

Internal registries or mirrors help organizations control dependency sources and distribute approved packages.

A private registry workflow should include:

- Clear organizational namespaces.
- Separation of publish permissions from consume permissions.
- Pre-release reviews.
- Immutable versions or policies prohibiting overwriting versions.
- Audit logs for publishing and downloading.
- Procedures to yank/revoke vulnerable versions.
- Metadata linking source commits, builds, and publishers.
- Runner tokens scoped strictly to read dependencies when needed.

For provider mirrors, designate the mirror as the trusted source, control who can add packages, and protect metadata/checksums. Mirrors reduce external load and restrict download sources, yet do not make packages safe on their own.

Do not configure unguarded fallback from a private registry to a public registry for internal packages if dependency confusion risks exist. Source rules must be explicit and enforced in CI.

## 18. Reviewing Releases and Provenance

Before approving new providers/modules or new versions, review:

- Does the publisher/repository match the expected owner?
- Does the release have a signature or provenance/attestation?
- Does the release commit match reviewed source code?
- Does the changelog alter permissions, APIs, or defaults?
- Are there related security advisories/CVEs or security issues?
- Have transitive dependencies changed?
- Are there new scripts or provisioners?
- Does it request broader API permissions?
- Are there resource replacement or migration changes?
- Are there tests for the new version?

Provenance or attestations can tie artifacts to build processes and source commits when supported by a project. Where absent, note the limitation and increase manual review rigor. Never declare a package safe solely because a checksum exists; checksums only prove contents match a trusted reference value.

## 19. Integrating Dependency Checks into CI/CD

A dependency-controlled pipeline can include:

~~~mermaid
flowchart TD
    A["Pull request"] --> B["Check source and version"]
    B --> C["Init with lockfile readonly"]
    C --> D["Inspect provider/module tree"]
    D --> E["Static scan and script review"]
    E --> F["Validate and module tests"]
    F --> G["Plan with restricted read permissions"]
    G --> H["Policy and plan review"]
    H --> I{"Approved?"}
    I -->|No| J["Halt and request changes"]
    I -->|Yes| K["Apply with dedicated identity"]
    K --> L["Audit and post-deployment verification"]
~~~

Recommended steps:

1. Check provider source addresses.
2. Check registry module versions or Git commit refs.
3. Confirm the lock file exists in the repository and has not changed unintentionally.
4. Run `init` with `-lockfile=readonly`.
5. List provider requirements.
6. Scan modules and scripts for execution behaviors.
7. Run formatting, validation, and tests.
8. Generate plans using appropriate read permissions.
9. Run policy checks and review actions.
10. Apply using a separate write identity after approval.
11. Record commit, provider versions, module refs, and toolchain versions.

Basic command sequence example:

~~~bash
terraform init -input=false -lockfile=readonly
terraform providers
terraform fmt -check -recursive
terraform validate
terraform plan -out=tfplan
~~~

The `plan` command can execute provider plugins, data sources, and external programs per configuration. Therefore, this step must still run on trusted/isolated runners with minimal credentials.

## 20. Checking with Policy and Static Analysis

Policies can be added to block disallowed dependencies:

- Accept only provider sources on the allowlist.
- Reject Git modules using mutable branches in production.
- Require explicit registry module versions.
- Require `.terraform.lock.hcl` to be committed.
- Reject `local-exec` or `remote-exec` unless granted an exception.
- Alert on external data sources or unapproved providers.
- Require extra review when changing provider major versions.
- Check IAM policies and roles for overly broad permissions.

Static scanners can catch risky configuration patterns, yet they do not prove a module is free of malicious behavior. Review source code and test in isolated environments.

Exceptions require a specific resource/repository, justification, owner, approver, compensating controls, and expiration date. Never create broad allowlists for an entire namespace merely to avoid reviewing individual dependencies.

## 21. Responding When a Dependency Compromise Is Detected

If a provider/module is suspected or has a critical advisory:

1. Identify repositories, versions, commits, and pipelines using the dependency.
2. Pause pipelines that could download or execute the affected version.
3. Preserve logs, plan artifacts, and metadata needed for investigation.
4. Identify runners, credentials, and accounts that may have been accessed.
5. Revoke or rotate credentials if exposure is possible.
6. Inspect cloud, registry, and repository audit logs.
7. Identify resources that were modified or newly created.
8. Switch to a verified version or source.
9. Update the lock file/module ref in a reviewed pull request.
10. Run a fresh plan, inspect drift, and restore resources if needed.
11. Document impact scope and lessons learned.

Do not merely bump the version and continue applying. If a plugin ran with broad credentials, assess whether credentials or state were accessed. If malicious code may have altered cloud resources, verify actual state and audit trails.

## 22. Example Dependency Review in a Pull Request

Suppose a pull request makes the following changes:

~~~hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 6.0"
    }
  }
}

module "network" {
  source = "git::https://github.com/example-org/iac-modules.git//modules/network?ref=main"
}
~~~

Reviewers must recognize two distinct changes:

- The provider constraint shifts to a new major version, potentially introducing breaking changes and requiring intentional lock file updates.
- The Git module points to the `main` branch, which can change over time and cause future `init` runs to fetch different contents even when the source string stays unchanged.

A safer review approach is selecting a tested provider version, updating the lock file in the same pull request, switching the Git ref to a reviewed commit SHA, reading the module diff, and running tests/plans in a sandbox environment.

## 23. Provider/Module Review Checklist

**Source**

- [ ] Provider source address includes full namespace/hostname and is on the allowlist.
- [ ] Registry, Git, or local path modules come from approved sources.
- [ ] Publisher/repository owner has been verified.
- [ ] No dependency confusion or unintended source fallback exists.
- [ ] Transitive dependencies have been inspected.

**Version and Integrity**

- [ ] Provider version constraints match policy.
- [ ] `.terraform.lock.hcl` is committed and reviewed.
- [ ] CI uses `-lockfile=readonly` for routine deployments.
- [ ] Registry module versions are declared explicitly.
- [ ] Git modules use verified immutable commits/refs.
- [ ] Checksums/signatures/provenance are verified as supported by the source.
- [ ] Upgrades include changelogs, tests, and plans.

**Execution Permissions**

- [ ] Provider plugins run only on trusted/isolated runners.
- [ ] Modules contain no unreviewed provisioners or external programs.
- [ ] Plan and apply use appropriate least-privilege identities.
- [ ] Untrusted pull requests receive no production secrets.
- [ ] Runners have no unnecessary broad OS/network permissions.
- [ ] Short-lived credentials and audit logs are used where possible.

**Operations**

- [ ] Toolchains and runner images are version-controlled.
- [ ] Dependency metadata is tied to commits/deployments.
- [ ] A procedure exists to revoke compromised dependencies.
- [ ] Exceptions have owners, approvers, and expiration dates.

## 24. Common Mistakes

**Pinning version constraints without committing the lock file.** Two `init` runs can select different provider versions within the constraint. Commit `.terraform.lock.hcl` and use readonly mode in CI.

**Assuming the lock file locks modules.** The Terraform lock file tracks providers, not registry/Git module versions. Declare module versions or commit refs separately.

**Using mutable branches for production modules.** Contents can change without modifying configuration. Use commit SHAs or tags with verified immutability policies.

**Trusting publisher badges as sufficient.** Badges only help verify publisher identity per registry rules. You must still review releases, code, permissions, and security advisories.

**Treating modules as pure data with no behavior.** Provisioners or external data sources can execute programs. Inspect every command and executable invoked.

**Restricting IAM while ignoring runner OS permissions.** Providers or scripts can read files and environment variables accessible to the process. Isolate runners and restrict filesystem/network access.

**Granting cloud admin to plan jobs.** Untrusted code can run during plan. Use narrow read permissions and never grant apply credentials to untrusted pull requests.

**Running `init -upgrade` in every pipeline.** Dependencies can change automatically without review. Upgrade only in dedicated, tested workflows.

**Using a private registry where anyone can publish.** Internal sources can still be compromised. Separate publish/consume permissions, audit, and protect versions.

**Scanning only the root module.** Child modules and transitive providers can pull in other dependencies. Inspect the full dependency graph.

**Having no response procedure for compromised dependencies.** Simply bumping a version can overlook compromised credentials or altered resources. Inspect audits, rotate secrets, and verify infrastructure.

## 25. Takeaways

Providers and modules are part of the IaC supply chain. Verify source addresses, publishers, and repositories; pin providers using version constraints alongside `.terraform.lock.hcl`; pin registry modules with versions and Git modules with immutable refs; check checksums/signatures/provenance where supported; and review transitive dependencies.

Provider plugins execute inside Terraform's runtime environment and can use credentials supplied to the process. Modules can trigger external commands via provisioners or external data sources. Therefore, isolate runners, restrict OS/network permissions, separate plan/apply identities, protect secrets, and never grant production permissions to untrusted code.

A dependency should enter a pipeline only when the organization knows where it comes from, what contents will be downloaded, and what permissions it can exercise. Combining source, version, integrity, code review, and least-privilege controls enables repeatable deployments while preserving security boundaries.
