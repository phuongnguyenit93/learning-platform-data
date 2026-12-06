# Preparing checksums for multiple execution platforms

## Objectives

A team may run the same Terraform configuration across multiple environments: Apple Silicon macOS developer machines, Windows laptops, Linux x86-64 runners, and Linux ARM64 runners. These platforms do not use the same binary provider packages. If a lock file only has checksums for the platform where it was originally initialized, team members or pipelines on other platforms may have to update `.terraform.lock.hcl` during execution, or fail to verify provider packages under read-only lock file mode.

This lesson belongs to the `DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM` module. The module guides hands-on infrastructure management with Terraform and HCL—from providers, resources, and modules to `plan`/`apply` workflows and the dependency graph—while helping you protect state, use backends and locking, detect drift, test changes, and integrate CI/CD for controlled infrastructure delivery. Within the `Version Management` chapter, this lesson covers preparing provider checksums for all execution platforms a team supports so the same lock file can be used consistently across developer machines and CI/CD.

After completing this lesson, you can:

- Explain how checksums protect provider package integrity.
- Read provider `version`, `constraints`, and `hashes` fields in `.terraform.lock.hcl`.
- Distinguish `OS_ARCH` platform names and select the exact platforms the team actually uses.
- Use `terraform providers lock -platform` to add checksums for multiple platforms.
- Distinguish adding multi-platform checksums from upgrading provider versions.
- Verify the lock file on real runners using `terraform init -lockfile=readonly`.
- Handle cases where a provider does not support a platform or lacks checksums.
- Manage lock files across Git, registries/mirrors, and CI/CD pipelines.

## Why are checksums needed for multiple platforms?

Providers are plugins downloaded and executed by Terraform to communicate with target platform APIs. Provider packages are typically distributed separately by OS and CPU architecture. For instance, the same AWS provider version can have separate packages for Linux AMD64, Linux ARM64, macOS ARM64, and Windows AMD64.

The `.terraform.lock.hcl` lock file records the selected provider version and the list of checksums Terraform trusts for the corresponding packages. When a machine runs `terraform init`, Terraform selects the package matching the current platform and verifies it against checksums in the lock file.

If the lock file only contains checksums for `darwin_arm64`, a `linux_amd64` runner may need to add checksums during initialization. When multiple machines collaborate, this creates differing lock file diffs and makes it harder for pipelines to ensure reproducibility. Preparing checksums upfront for supported platforms ensures the lock file already holds enough data for every runner to verify packages without modifying the lock file itself.

Checksums detect when a package differs from a trusted package. They do not prove a provider has no vulnerabilities, do not replace verifying the publisher, and do not protect if the lock file itself is modified by an untrusted source.

## What information does the lock file store?

Terraform generates `.terraform.lock.hcl` in the root module. A provider block usually has a structure like:

```hcl
provider "registry.terraform.io/hashicorp/aws" {
  version     = "5.XX.Y"
  constraints = "~> 5.0"
  hashes = [
    "h1:...",
    "zh:...",
  ]
}
```

Checksum values in this example are shortened for illustration; do not fabricate or copy `...` placeholders into a real lock file.

| Field | Meaning |
|---|---|
| Provider address | Full source address of the provider, e.g. `registry.terraform.io/hashicorp/aws` |
| `version` | The provider version Terraform selected and locked |
| `constraints` | Version constraints applied to the provider in the configuration |
| `hashes` | Checksums Terraform accepts to verify provider packages |

Two common checksum prefixes:

- `zh:` represents the SHA-256 checksum of the ZIP-archived provider package.
- `h1:` represents the checksum of package contents in Terraform's directory hash format.

A lock entry can contain multiple checksums because different platforms have different packages. These checksums are not passwords or credentials; they are integrity verification data for packages.

The lock file records provider selections for the root module. Child modules called by the root module can add provider requirements; Terraform combines those constraints when resolving provider dependencies. The root module holds the lock file used for that configuration initialization.

## OS_ARCH platform names

The `-platform` option takes values formatted as `OS_ARCH`, where:

- `OS` is the operating system name following Terraform's platform convention.
- `ARCH` is the CPU architecture the provider package was compiled for.

Common values:

| Platform | `-platform` value |
|---|---|
| Linux x86-64 | `linux_amd64` |
| Linux ARM64 | `linux_arm64` |
| macOS Intel | `darwin_amd64` |
| macOS Apple Silicon | `darwin_arm64` |
| Windows x86-64 | `windows_amd64` |
| FreeBSD x86-64 | `freebsd_amd64` |

Only add platforms that the team actually uses or needs to support. For example, if developers use Apple Silicon macOS, pipelines run Linux AMD64, and some jobs run Linux ARM64, the lock file should have checksums for all three platforms.

Do not confuse CPU architectures with operating system versions. `linux_amd64` and `linux_arm64` are two distinct platforms even though both run Linux; a provider package for one platform cannot be used by default on the other.

## Using terraform providers lock to prepare checksums

The `terraform providers lock` command reads the current configuration's provider requirements and updates the lock file. You can repeat `-platform` to specify multiple platforms:

```shell
terraform providers lock -platform=linux_amd64 -platform=linux_arm64 -platform=darwin_arm64 -platform=windows_amd64
```

Run the command from the root module directory containing the Terraform configuration. Terraform inspects the providers required by the configuration, chooses versions matching constraints, and adds checksums for the specified platforms into `.terraform.lock.hcl`.

If the lock file already has a provider version still satisfying constraints, the command typically keeps that selection and appends the needed checksum data. If no locked selection exists yet, Terraform must resolve a matching version per constraints. Therefore, review both the `version` and `hashes` fields after running the command.

Example when the team only supports Linux AMD64 and macOS ARM64:

```shell
terraform providers lock -platform=linux_amd64 -platform=darwin_arm64
```

There is no need to add every possible OS/architecture combination. Every added platform increases the number of packages to verify and the support scope the team must maintain.

## Workflow to prepare the lock file for a new project

A workflow can be executed in the following steps:

### 1. Declare provider requirements

In the root module, declare source addresses and version constraints for providers:

```hcl
terraform {
  required_version = ">= 1.6.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }

    random = {
      source  = "hashicorp/random"
      version = "~> 3.6"
    }
  }
}
```

Each module should declare the provider requirements that module itself uses. The root module is where Terraform resolves provider dependencies for the entire invoked configuration and stores provider selections in the lock file.

### 2. Initialize dependencies initially

```shell
terraform init
```

`init` downloads required providers/modules for the current platform and creates or updates `.terraform.lock.hcl`. The initial lock file may only contain checksums added during initialization on the running machine.

### 3. Add checksums for target platforms

```shell
terraform providers lock -platform=linux_amd64 -platform=linux_arm64 -platform=darwin_arm64 -platform=windows_amd64
```

This command updates the lock file to include checksums for the platforms the team needs to support. If a provider does not publish a package for a platform, the command may report no matching package found; valid checksums cannot be generated for a nonexistent binary.

### 4. Review lock file changes

```shell
git diff -- .terraform.lock.hcl
```

Check:

- Are provider addresses using the right namespaces and sources?
- Did any provider version change unexpectedly?
- Were constraints widened or tightened unintentionally?
- Do new checksums correspond to the platforms needing support?
- Did any provider disappear or appear unexpectedly?

Do not edit hashes manually. If a version changed, determine whether it resulted from adding checksums or belongs to a separate dependency upgrade.

### 5. Commit the lock file

Commit `.terraform.lock.hcl` along with configuration changes so developers and CI use the same provider selection and checksum set. Do not commit the `.terraform/` directory, downloaded provider binaries, or state files just because they were created during `init`.

## Adding checksums vs. upgrading providers

These two operations have different goals:

| Operation | Purpose | Expected impact |
|---|---|---|
| `terraform providers lock -platform=...` | Add checksums for specified platforms | Expands the checksum set in the lock file; usually keeps the locked version if still valid under constraints |
| `terraform init -upgrade` | Find newer provider/module versions within constraints | Can change the selected provider version and update the lock file |

If you want to upgrade providers, do so intentionally:

```shell
terraform init -upgrade
terraform providers lock -platform=linux_amd64 -platform=linux_arm64 -platform=darwin_arm64 -platform=windows_amd64
```

Then review the selected versions, provider changelogs, platform checksums, and a plan in a test environment. Do not use `-upgrade` in every pipeline just to add checksums; that can alter dependencies unintentionally.

## Verifying on runners with a read-only lock file

After preparing multi-platform checksums, test the lock file on each platform the team supports. On each runner, execute:

```shell
terraform init -lockfile=readonly
terraform validate
```

`-lockfile=readonly` forces `init` to use the existing lock file without modifying it. If a checksum for the runner's platform package is missing or a package fails to match the locked checksum, `init` fails instead of silently editing the lock file.

A CI matrix job can run across Linux AMD64, Linux ARM64, macOS ARM64, and Windows AMD64 runners. Each job initializes on its real platform to verify the matching provider package can be downloaded and validated against the lock file.

The `-platform` option of `terraform providers lock` prepares checksum metadata in the lock file; it does not turn an AMD64 runner into ARM64 and does not replace testing `init` on the target environment. Use real runners or matching execution environments to verify packages.

## Registries, signatures, and provider mirrors

Terraform can fetch provider packages and checksum information from a configured provider registry or mirror. When a provider origin publishes checksums and publisher signatures, Terraform can verify signatures to increase confidence in the checksum source. The output of `terraform providers lock` can display publisher details and signature verification status.

Review publisher details according to organizational policy. For official providers, verify the expected namespace and publisher. For internal providers, maintain a reliable release, signing, and package distribution workflow.

In environments using filesystem/network mirrors:

- Mirrors must pull packages from approved sources and preserve package contents unaltered.
- The lock file generation process must access trusted checksums from the provider origin or an authenticated mirror source.
- Never trust a checksum simply because a package was placed in an internal directory.
- If the organization operates a private provider registry, maintain signing, checksum publishing, and version distribution workflows for each platform.
- When runners lack internet access, prepare the lock file and mirror packages from a trusted connected environment before deploying.

Checksums only confirm a package matches a trusted hash. If the person generating the lock file fetches hashes from a tampered package or untrusted registry, the lock file can lock a compromised package. Thus, verifying publishers and reviewing lock files are part of software supply chain security.

## Handling providers that do not support a platform

Not every provider publishes packages for all OS/architectures. When `terraform providers lock -platform` reports no package for a requested platform:

1. Verify the exact `OS_ARCH` value entered.
2. Check the provider source address and currently locked version.
3. Check the list of platforms supported by the provider publisher.
4. Determine whether that runner truly needs to be supported.
5. If that platform is needed, choose a provider version with matching packages or contact the publisher/provider maintainer.
6. Never copy checksums from another platform or fabricate dummy hashes to get past `init`.

If an internal provider is built in-house, the release pipeline must build packages for each target platform, publish trusted checksums, and ensure mirrors/registries serve the matching packages.

## The lock file locks providers only, not module sources

`.terraform.lock.hcl` manages selections and checksums for provider dependencies. It does not lock child module contents via the same mechanism.

For Registry modules, declare version constraints in the `module` block:

```hcl
module "network" {
  source  = "example/network/aws"
  version = "~> 2.4"
}
```

For Git modules, use stable tags or commit refs:

```hcl
module "network" {
  source = "git::https://example.com/platform/terraform-network.git?ref=v2.4.1"
}
```

To reproduce the entire configuration, separately manage module source versions/refs, provider constraints, provider lock files, and the Terraform CLI version. Adding multi-platform checksums does not replace pinning module versions.

## Organizing lock files in a repository

A repository may contain multiple independent root modules. Each root module needs a lock file tailored to its own provider requirements and execution platforms.

Example:

```text
infrastructure/
├── network/
│   ├── main.tf
│   └── .terraform.lock.hcl
├── database/
│   ├── main.tf
│   └── .terraform.lock.hcl
└── application/
    ├── main.tf
    └── .terraform.lock.hcl
```

Run `terraform providers lock` inside each root module. Do not reuse a single lock file across multiple independent root modules if they have different provider requirements or version constraints.

Child modules used as reusable components generally do not need to commit their own lock files to dictate provider selections for callers. Root modules are where provider dependencies are resolved and locked for deployment.

## CI/CD integration

A pipeline can be divided into two job types:

**Dependency update job:** runs when a pull request changes provider requirements or intentionally upgrades providers. This job generates/updates the lock file for all target platforms, reviews the diff, and requires approval.

**Verification and deployment job:** uses the committed lock file without auto-upgrading dependencies. Example:

```shell
terraform init -input=false -lockfile=readonly
terraform validate
terraform plan -input=false -out=tfplan
```

Deployment jobs use the saved plan reviewed in a separate process. Running `init` in read-only mode helps pipelines detect when a lock file lacks checksums for the current runner rather than creating an unreviewed diff.

A CI checklist should verify:

- Terraform CLI version is within `required_version`.
- Runner OS/architecture is in the supported list.
- Provider sources and versions exist in the lock file.
- Checksums match the runner's platform.
- Routine jobs use `-lockfile=readonly` and do not auto-run `-upgrade`.
- Dependency upgrade jobs include diff reviews and plan testing.
- Lock files are committed alongside provider requirement changes.
- Registries/mirrors and publisher signatures follow supply chain policies.

## Common errors and troubleshooting

| Symptom | Common cause | Resolution |
|---|---|---|
| `terraform init` wants to update lock file on another machine | Lock file lacks checksums for current OS/architecture | Run `terraform providers lock` with that platform and commit changes |
| Read-only `init` fails due to missing checksum | Runner platform was not prepared in the lock file | Add `-platform=OS_ARCH` in a dependency update job and review |
| Provider package not found for platform | Publisher did not release binary for that OS/architecture or version | Check supported platforms, pick matching version/provider, or switch runner |
| Lock file version changed unexpectedly | Ran `terraform init -upgrade` or constraints changed | Review versions/constraints; separate upgrades from adding checksums |
| Hash mismatch | Package modified, inconsistent mirror, or different package source | Stop deployment, verify publisher/registry/mirror and lock file; do not bypass verification |
| Local machine and CI use different providers | Lock file not committed or pipeline ignores lock file | Commit lock file and use `terraform init -lockfile=readonly` |
| Platform added but CI still fails | Wrong `OS_ARCH`, runner has different architecture, or provider lacks binary | Check actual runner platform and package availability |
| Assuming lock file also locks modules | Confusing provider dependency locks with module source versions | Pin Registry module versions or Git refs separately |

When encountering a checksum error, do not delete `.terraform.lock.hcl` as the first fix. Deleting the lock file can cause Terraform to pick a different provider version and lose track of reviewed selections. Identify the platform, package source, and missing or mismatched checksum before changing the lock file.

## Self-check questions

1. Why can a single provider version require multiple checksums in the same lock file?
2. How does `linux_amd64` differ from `linux_arm64`?
3. What information does `terraform providers lock -platform=...` update in `.terraform.lock.hcl`?
4. Does adding multi-platform checksums equate to upgrading a provider?
5. Why should CI use `terraform init -lockfile=readonly` once the lock file is prepared?
6. If a provider does not publish a package for a platform, can you copy a checksum from another platform as a substitute?
7. Does the lock file lock child module versions? How should module versions be managed?
8. Why must checksums be paired with publisher verification and trusted registries/mirrors?

You complete this lesson when you can identify each runner's platform, generate a lock file containing checksums for all supported platforms, review changes, and verify every runner installs providers cleanly without modifying the lock file.

In a Terraform module, `.terraform.lock.hcl` is part of the dependency control workflow. Prepare multi-platform checksums once in a reviewed change, commit the lock file, and have runners use read-only mode. This approach ensures the same configuration uses exact provider packages across operating systems and architectures while keeping dependency changes within a traceable process.
