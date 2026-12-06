# Distinguishing Version Pinning from Full Reproducibility

In Infrastructure as Code (IaC), version pinning specifies the exact version of a tool or dependency used by a deployment. This is a critical step to reduce unexpected drift across runs. However, a version-pinned configuration still does not guarantee that an entire environment can be recreated identically to a previous run.

Reproducibility requires controlling every input that influences the outcome: IaC code, providers, modules, images, software packages, operating systems, runners, environment variables, external data, platform settings, and how secrets are supplied. If any component still changes over time or depends on the runtime environment, the same code can produce different results.

This lesson distinguishes these two levels of control, explains commonly overlooked sources of variation, and outlines how to design workflows that rebuild environments with consistent outcomes.

## 1. What is Version Pinning?

Version pinning is explicitly specifying the version to use for a tool, library, provider, module, image, or artifact. Rather than letting the system pick the latest version automatically, the team specifies an exact version or an accepted version range.

Examples:

- Using a tested Terraform version in the pipeline.
- Locking cloud provider versions so behavioral changes do not occur unexpectedly.
- Referencing IaC modules by release tag or specific commit.
- Using container images by digest rather than a mutable tag.
- Installing OS packages at defined versions.

Version pinning limits one source of variability. When a dependency is upgraded, the change becomes an intentional decision: the team updates the version constraint, generates a new plan or build, tests it, and releases it.

### Example of Version Constraints

A Terraform configuration can declare Terraform and provider versions:

~~~hcl
terraform {
  required_version = "= 1.9.8"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "= 5.80.0"
    }
  }
}

provider "aws" {
  region = "ap-southeast-1"
}
~~~

This example requires an exact Terraform and provider version. The team still needs to generate and manage the provider lock file to record selected package versions and checksums. Constraints in code and the lock file play complementary roles: constraints express acceptable versions, while the lock file records the concrete choice resolved during initialization.

Version pinning does not mean never upgrading. It means upgrades must be controlled, tested, and traceable.

## 2. What is Full Reproducibility?

Reproducibility is the ability to rebuild an environment or recreate an artifact from inputs that are sufficiently specified, controlled, and preserved so outcomes are predictable and verifiable.

Depending on goals, reproducibility can take different levels:

- **Functional reproducibility:** the new environment has equivalent behavior and required configuration to the original environment.
- **Structural reproducibility:** resources, relationships, versions, and infrastructure parameters are rebuilt from the same specification.
- **Artifact reproducibility:** a build produces the exact same artifact or digest from the same inputs.
- **Bit-for-bit reproducibility:** binary outputs match byte for byte. This level demands strict control over timestamps, file ordering, metadata, architecture, compilers, and numerous build details.

Not every system needs bit-for-bit reproducibility. For IaC, the goal is usually rebuilding infrastructure with equivalent structure, versions, and behavior; for images or binaries requiring provenance verification, byte-level artifact reproducibility may be essential.

A reproducible environment must retain enough information to answer:

- Which IaC code and modules were used?
- Which tool and provider versions ran?
- Which artifacts, images, and software packages were installed?
- On which OS and CPU architecture did the runner execute?
- Which input values and environment settings influenced the result?
- Where was external data read from, and at what point in time?
- Under which version or policy were secrets provisioned?
- Which foundational resources and state must be restored or recreated?

If a single critical input is missing, the team may only be able to build an approximate environment rather than reproduce the previous run.

## 3. Version Pinning and Reproducibility Are Two Different Levels of Control

Version pinning is a specific technique; reproducibility is a property of the entire process. Version pinning reduces variance, but does not cover all input sources.

| Aspect | Version pinning only | Aiming for reproducibility |
|---|---|---|
| Terraform/CLI | Fix the tool version | Fix version, checksum, or distribution source; record installation method |
| Provider | Pin the provider version | Pin version and checksum via lock file; control download source |
| Module | Use a version tag | Use immutable release or full commit hash; preserve source and used contents |
| Container | Use a tag like 2.4.1 | Reference immutable digest and retain artifacts in registry |
| OS packages | Specify select package versions | Use repository snapshots or checksummed package artifacts |
| Runner | Choose a generic runner type | Fix image, OS, architecture, and pre-installed tools |
| Inputs | Declare primary variables | Store config, data types, permitted values, and provisioning source |
| External data | Not fully controlled | Pin version, snapshot, or record fetched data and timestamp |
| Secrets | Use a secret manager | Control referencing method, permissions, versions, and rotation policy |
| Outcome | Fewer unintended changes | Can rebuild and verify results against defined criteria |

For example, a pipeline pins Terraform 1.9.8 and AWS provider 5.80.0. Yet the configuration still references a container image by the `latest` tag, installs packages from a shifting repository, and queries subnets from an unpinned data source. A later run can build a different environment even though Terraform and provider versions never changed.

## 4. Input Layers That Must Be Controlled

To reproduce an IaC environment, examine the entire chain of inputs rather than checking only the main configuration file.

### IaC Source Code and Modules

Source code must be version-controlled, reviewed, and tied to a specific commit. If a module is referenced via a Git branch like `main`, module contents can change without editing the caller code.

Example of an unpinned Git reference:

~~~hcl
module "network" {
  source = "git::https://example.invalid/platform/network.git?ref=main"
}
~~~

The `main` branch is a moving reference. To improve reproducibility, use an immutable release tag per team conventions or a full commit hash:

~~~hcl
module "network" {
  source = "git::https://example.invalid/platform/network.git?ref=4d7c9a2f8b1e6c0a5d3f9e7b2c1a8d6e4f0b1234"
}
~~~

A Git tag can still be moved if the repository allows tag rewrites. A commit hash identifies exact contents more reliably. Teams must also retain access to the repository and ensure that commit remains fetchable when rebuilding.

### IaC Tools and Providers

Control versions of:

- The CLI or runtime executing IaC.
- Providers and plugins.
- Shared modules.
- Formatting, validation, policy, and testing tools.
- Runtimes or SDKs that plugins depend on.

With Terraform, `.terraform.lock.hcl` records provider selections and package checksums. Commit the lock file to version control and enforce readonly lock mode in pipelines when reusing vetted selections:

~~~text
terraform init -lockfile=readonly
~~~

The lock file does not lock everything. It does not freeze Git modules, cloud APIs, data source values, external data, or the Terraform CLI version. Those elements must be managed separately.

### Images and Artifacts

Container tags like `stable` or `latest` can point to different contents at a later time. Even version-looking tags can be overwritten if the registry does not forbid tag mutation.

Referencing by digest uniquely identifies image contents:

~~~text
registry.example.invalid/platform/web@sha256:9f86d081884c7d659a2feaa0c55ad015a3bf4f1b2b0b822cd15d6c15b0f00a08
~~~

A digest identifies image contents via the registry's content hash. For reproducibility, corresponding artifacts must also be retained in a registry or artifact store with an appropriate retention policy.

### Operating System and Package Repositories

Package installation configurations can alter outcomes if repositories publish newer versions, drop older packages, or change metadata.

For example, an install command without version pinning may install a newer release on a subsequent run. Even when a version is specified, the package might disappear from public repositories over time.

Controls include:

- Explicitly specifying package versions.
- Using repository snapshots or internal mirrors with retention.
- Recording checksums and artifact origins.
- Pinning OS image versions.
- Recording CPU architectures and repositories used.

### Runners and Execution Environments

The same code can behave differently on Windows, Linux, containers, or runners with different CPU architectures. Variations can come from shells, paths, environment variables, locales, timezones, runtime versions, CA certificates, or pre-installed tools.

A reproducible pipeline should record or pin:

- Operating system and version.
- CPU architecture.
- Runner image or container image by digest.
- Shell and runtime versions.
- Supporting tools and packages.
- Locale, timezone, and influential environment variables.
- Network, proxy, and trusted certificate settings when accessing dependencies.

Self-managed runners offer tighter environment control, though teams must maintain patches and security updates. Managed runners are more convenient, though image pinning or recording actual environment versions within platform capabilities is required.

## 5. Dynamic Inputs and External Data

An often overlooked source of variance is data queried at runtime.

Examples:

- Fetching the newest image from an image catalog.
- Querying current subnet lists or IP addresses.
- Reading values from a secret manager without specifying a version.
- Fetching the latest package version from a repository.
- Querying DNS or external system APIs.
- Using the current timestamp to name resources or calculate expiration dates.
- Selecting regions or resources based on environmental conditions.

These values can change even when source code remains static. When reproducibility is needed, classify each input:

1. Which values must be pinned by version?
2. Which values must be recorded at runtime?
3. Which values must be allowed to vary per operational policy?
4. Which values cannot or should not be fixed for security or availability reasons?

### Data Sources Do Not Equal Immutable Data

An IaC data source typically reads information from a platform or external system. It does not necessarily create resources, nor does it guarantee returned values remain constant.

For instance, a data source looks up an image by name and selects the newest match. Once the catalog receives a new image, the same configuration can return a different ID. To reproduce runs, store the approved image ID or version and verify its provenance.

### Timestamps and Random Values

If resource names include timestamps or random numbers, each rebuild can yield different names. This may be necessary to prevent collisions, but makes outputs differ slightly from previous runs.

Use deterministic values from managed inputs when stable names are needed. When randomness is required for security or instance differentiation, store it appropriately and define recovery rules. Do not rely on randomness merely for uniqueness without lifecycle rules.

## 6. Secrets and Reproducibility

Secrets such as passwords, tokens, private keys, and certificates are usually provisioned from a secret manager or identity system. Never embed secret values directly in IaC code, lock files, images, or logs.

However, referencing a secret name alone is insufficient for reproducibility. If the secret manager returns the latest version, two runs can receive different values after secret rotation.

Define your objective:

- **Secure reproducibility:** use the active secret per policy, accepting value changes while ensuring services continue operating.
- **Restoring an environment version:** reference a managed secret version where supported by the platform, while restricting access permissions.
- **Incident recovery:** follow policy-driven credential or key re-issuance workflows without relying on plaintext copies stored in source code.

Secrets should not always be pinned long-term. Credentials may require rotation, revocation, or re-issuance. Reproducibility must align with security requirements and credential lifecycles.

Details worth recording include secret identifiers, issuing system, version or rotation timestamp, access permissions, and re-issuance procedures. Actual secret values must be protected per organizational policy.

## 7. State and Backend Are Also Part of the Execution Environment

An IaC tool's state maps logical addresses in code to live resources. The backend stores state and can provide concurrency locking, version history, and access controls.

Distinguish between:

- **Rebuilding infrastructure:** using code and inputs to recreate resources.
- **Restoring state:** recovering tracking metadata so the tool can resume managing existing resources.
- **Reproducing the execution process:** rebuilding the runner environment, dependencies, permissions, and config required to run IaC.

These three efforts are related, not interchangeable. A state backup cannot recreate lost resources; IaC code does not hold everything needed to restore state; and having state does not ensure the current runner has the right tools and permissions.

When storing shared state, manage access controls, encryption, concurrency locking, versioning, and backups. State can hold sensitive data even when tool outputs mask certain values.

## 8. A Reproducible Pipeline

A pipeline should clearly define inputs prior to execution and retain enough evidence to explain results.

~~~mermaid
flowchart TD
    A["IaC commit and config"] --> B["Select pinned runner image"]
    B --> C["Install tools by version and checksum"]
    C --> D["Initialize providers/modules per lock"]
    D --> E["Load controlled inputs"]
    E --> F["Fetch secrets per runtime permissions"]
    F --> G["Validate, test, and policy checks"]
    G --> H["Generate plan"]
    H --> I["Review / approval"]
    I --> J["Apply with the same input set"]
    J --> K["Verify state and store evidence"]
~~~

Steps should be structured as follows:

1. **Select commit:** pipeline runs from a specific IaC code commit.
2. **Select runner:** use a defined execution environment, such as a container image referenced by digest.
3. **Install tools:** verify versions and checksums of CLI, runtimes, and supporting tools.
4. **Lock dependencies:** use provider lock files, immutable module references, and package snapshots.
5. **Load inputs:** retrieve environment variables and configuration files for the chosen environment; record non-sensitive values.
6. **Provision secrets:** use workload identity or short-lived credential issuance with least privilege.
7. **Validate:** run formatting, validation, unit tests, policy checks, and required tests.
8. **Generate plan:** store the plan along with commit, tool versions, and non-sensitive inputs.
9. **Review:** responsible reviewers inspect create, update, replace, and destroy actions.
10. **Apply:** execute the exact approved plan under identical input conditions and proper permissions.
11. **Verify:** check resources, endpoints, health checks, state, and operational status.
12. **Store evidence:** retain sanitized logs, build metadata, checksums, versions, and test outcomes.

If code, state, input variables, or actual resource state changes between plan and apply, recompute and review a new plan. Never assume an old plan remains safe to apply after time has passed.

## 9. Example: Why Pinning Providers Is Still Not Enough

Suppose a team has the following configuration:

~~~hcl
terraform {
  required_version = "= 1.9.8"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "= 5.80.0"
    }
  }
}

data "aws_ami" "web" {
  most_recent = true
  owners      = ["123456789012"]

  filter {
    name   = "name"
    values = ["web-base-*"]
  }
}

resource "aws_instance" "web" {
  ami           = data.aws_ami.web.id
  instance_type = var.instance_type
}
~~~

Terraform and the provider are pinned. However, the data source still searches for the newest AMI matching the filter. If the owner publishes a new AMI, the next run may pick a different AMI and recreate the server.

To improve reproducibility, the team can:

- Specify an AMI ID tested and approved for the release.
- Store the ID in an environment variable file or release metadata.
- Record the image build source, commit, and checksum if available.
- Update the AMI through a reviewed change rather than picking latest on every run.

Input example:

~~~hcl
variable "web_ami_id" {
  type        = string
  description = "Tested and approved AMI"
}

resource "aws_instance" "web" {
  ami           = var.web_ami_id
  instance_type = var.instance_type
}
~~~

When rebuilding, the team supplies the exact saved AMI ID and input values. This makes image selection traceable. Still, the environment depends on cloud APIs, quotas, deployment regions, access permissions, and platform services. Reproducibility does not guarantee external services always return identical results.

## 10. Verifying Reproducibility

Reproducibility cannot be confirmed merely by reading configuration files. Verify it through a test environment or controlled rebuild exercise.

A verification approach:

1. Select a commit and record all dependency versions.
2. Build a test environment from scratch using the defined runner.
3. Save metadata, artifact checksums, plans, and test results.
4. Safely tear down the test environment.
5. Rebuild from the exact same commit and input set.
6. Compare resource structure, key attributes, artifact versions, and test outcomes.
7. Investigate any unexplained differences.

Not every resource ID or IP address needs to match. A fresh build can receive new IDs while preserving equivalent structure and behavior. Define comparison criteria before testing.

### Comparable Criteria

| Group | Verification criteria |
|---|---|
| Source code | Commit and checksums of configuration files |
| Toolchain | CLI, provider, module, and runtime versions |
| Artifacts | Image digests, package versions, and checksums |
| Infrastructure structure | Resource types, dependency relationships, counts, and settings |
| Security | IAM/policies, firewall rules, encryption, and secret provisioning |
| Runtime | Health checks, endpoints, logs, and application behavior |
| Data | Defined snapshots, schemas, or test datasets |
| Build outputs | Digests or artifact manifests when build reproducibility is required |

If the second build differs from the first, classify the root cause: unpinned inputs, changed external data, different runner, platform-generated resources, or non-deterministic build behavior.

## 11. Boundaries to Understand Clearly

Many cloud services are managed services. Vendors may update hardware, control planes, or service versions that users cannot fully pin. APIs can also evolve over time.

Therefore, distinguish between:

- **Team-controlled parts:** IaC code, modules, provider packages, runners, images, packages, inputs, policies, and secret references.
- **Platform-controlled parts:** physical infrastructure, control planes, managed services, quotas, maintenance windows, and certain API behaviors.
- **External dependencies:** DNS, registries, repositories, identity services, data systems, and third-party endpoints.

For elements that cannot be pinned, document assumptions, observed versions or timestamps, compatibility limits, and recovery plans. The goal is creating an equivalent environment within controllable boundaries while clearly recognizing platform-dependent differences.

## 12. Common Misconceptions

**"Pinning all versions makes it reproducible."** Tool and provider versions are only part of the inputs. Modules, images, packages, runners, data sources, and secrets can still change.

**"Versioned tags are always immutable."** Registries or Git repositories can allow moving tags. Digests or commit hashes identify contents more reliably.

**"The lock file locks the entire environment."** Terraform's lock file mainly records provider selections and checksums. It does not lock the CLI, modules, cloud APIs, data sources, or OS packages.

**"Same code always produces the same result."** Outcomes also depend on inputs, platform state, dynamic data, time, architecture, and access permissions.

**"Reproducibility requires storing plaintext secrets."** Workflows can stay reproducible via secret manager references, workload identities, and credential re-issuance policies. Security and reproducibility must be designed together.

**"Two builds must have identical resource IDs."** IDs are often freshly generated by platforms. Important criteria are equivalent structure, attributes, dependencies, and behavior.

**"Reproducibility means never upgrading."** Controlled upgrades are part of the lifecycle. Teams should record old versions, new versions, test outcomes, and rollback paths.

## 13. Self-Check Questions

When evaluating an IaC pipeline, try answering:

- How are the IaC tool, providers, and modules pinned?
- Is the lock file stored in version control and enforced in the proper mode?
- Do Git modules reference branches, tags, or immutable commits?
- Are container images referenced by tag or digest?
- Can package repositories change versions between two builds?
- Do runners share the same OS, architecture, shell, and runtime?
- Do data sources pick latest values or query dynamic data?
- Do timestamps, random numbers, or environment variables influence outcomes?
- By which version or policy are secrets provisioned?
- Do state and backends have backups, versioning, and concurrency locking?
- Can the environment be rebuilt from a saved commit on a clean runner?
- What criteria confirm two environments are equivalent?

Version pinning establishes the foundation for dependency control; full reproducibility demands controlling and preserving every input affecting the outcome. When code, tools, modules, artifacts, runners, data, and configurations are managed deliberately, teams can rebuild environments more reliably, investigate discrepancies, and recover from incidents.
