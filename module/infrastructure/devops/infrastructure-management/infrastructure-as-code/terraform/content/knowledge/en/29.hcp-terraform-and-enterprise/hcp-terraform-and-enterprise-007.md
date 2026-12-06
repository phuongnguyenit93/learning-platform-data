# Organizing Modules and Internal Providers via the Appropriate Registry

## 1. Why an internal Registry?

When multiple teams use Terraform, configurations for networking, IAM, logging, databases, and internal integration providers are frequently duplicated across repositories. If each team copies HCL, copies diverge over time: one place fixes a security flaw while another keeps old config; one team upgrades a provider while another stays unaware of the new version.

An internal registry provides a controlled distribution point for modules and providers. Platform teams can publish shared versions, surface documentation, and restrict access. Application teams only need to declare the source and version constraint to consume them.

In HCP Terraform and Terraform Enterprise, the Private Registry supports sharing modules and providers within an organization. However, modules and providers are two different package types with distinct build, release, and source declaration workflows. Choose the right registry and process for each type.

## 2. Distinguishing the module registry from the provider registry

| Component | Role | Examples of shared content |
| --- | --- | --- |
| Private Module Registry | Distribute reusable Terraform configurations | VPC, subnets, application stacks, database baselines |
| Private Provider Registry | Distribute provider plugins for Terraform to call APIs | Providers for internal clouds, private cloud platforms, or enterprise services |
| Git repository | Store source code and development history | Module HCL or provider source code |
| Provider mirror | Distribute/cache provider packages for CLI per installation policy | Provider ZIPs in a filesystem or network mirror |

A module is HCL code invoked via a `module` block. A provider is a plugin declared in `required_providers` and used through resources/data sources. The Private Registry can manage both, but their source addresses, metadata, and publishing processes differ.

Do not treat a Git repository, Private Registry, and provider mirror as the same concept. Git is where source is developed/stored; a registry provides addresses and versions for Terraform to locate packages; a mirror is a CLI-level provider package distribution mechanism.

## 3. Organizing the Registry in HCP Terraform

The Private Registry in HCP Terraform/Terraform Enterprise is scoped to an organization. Modules and providers are published under the organization's namespace, allowing users to search and reference them with consistent addresses.

A reference organizational model:

```text
HCP Terraform organization: acme-platform
  Private Module Registry
    network / aws
    application / aws
    database / aws
    observability / aws

  Private Provider Registry
    acme-platform / internal-cloud
    acme-platform / service-catalog

  Teams and permissions
    platform-team
    security-team
    application-teams
```

Organization and package names in the diagram are illustrative. Standardize namespaces, naming conventions, owning teams, and consumer scopes before publishing large numbers of modules/providers.

HCP Terraform Private Registry fits when organizations want centralized discovery and versioning. With self-hosted Terraform Enterprise, the registry hostname is the enterprise instance hostname instead of `app.terraform.io`.

## 4. Private module source address

Modules in the HCP Terraform private registry typically use addresses structured as:

```text
<hostname>/<organization>/<module-name>/<provider>
```

Example source address:

```hcl
module "network" {
  source  = "app.terraform.io/acme-platform/network/aws"
  version = "~> 2.4"

  name       = "catalog-prod"
  cidr_block = "10.40.0.0/16"
}
```

In this example:

- `app.terraform.io` is the HCP Terraform hostname.
- `acme-platform` is the organization.
- `network` is the module name.
- `aws` is the target provider of the module.
- `version` constrains which module releases may be selected.

For Terraform Enterprise, replace the hostname with the instance's registry hostname, such as `tfe.example.internal`. Do not append Git URLs or directory paths onto a registry module source address.

## 5. Private provider source address

Private providers use a source address structured as:

```text
<hostname>/<namespace>/<provider-type>
```

Example:

```hcl
terraform {
  required_providers {
    internalcloud = {
      source  = "app.terraform.io/acme-platform/internalcloud"
      version = "~> 1.3"
    }
  }
}

provider "internalcloud" {
  endpoint = var.internal_api_endpoint
}
```

`namespace` and `provider-type` identify the provider in the registry. The local provider name (`internalcloud`) can match the provider type for readability, while the source address remains the full identifier Terraform uses to locate the package.

If using a provider from Terraform Enterprise, the hostname must point to that instance's registry. Every root module and child module must declare a consistent source address so Terraform does not interpret the same provider as two different packages.

## 6. Standardizing module structure before publishing

An internal module should have a readable, testable layout. For example:

```text
terraform-aws-network/
  main.tf
  variables.tf
  outputs.tf
  versions.tf
  README.md
  CHANGELOG.md
  examples/
    basic/
      main.tf
      outputs.tf
    private-subnets/
      main.tf
  tests/
    network.tftest.hcl
```

Key files:

- `main.tf`: resources and module composition.
- `variables.tf`: input contract, types, validation, and descriptions.
- `outputs.tf`: necessary exported values.
- `versions.tf`: Terraform version and provider requirements.
- `README.md`: usage instructions, inputs/outputs, examples, and limitations.
- `CHANGELOG.md`: changes per release.
- `examples/`: sample root modules consumers can try.
- `tests/`: module behavior tests.

The Private Module Registry primarily aids discovery and distribution; content quality remains the development team's responsibility. Before publishing, verify the module can be invoked from an independent root module without depending on local files present only on the author's machine.

## 7. Module and namespace naming conventions

Module names should reflect their capability and target provider. A common convention for module repositories is `terraform-<provider>-<name>`, such as `terraform-aws-network`. The display name in the registry is typically derived from the publishing workflow's metadata/repository naming convention.

Recommended rules:

- Focus each module on a single clear capability or architectural pattern.
- Do not tie names to individual people or sprints.
- Avoid creating multiple modules differing only by one default variable when a shared input contract works.
- Separate shared reusable modules from application-specific deployment root modules.
- Assign an owner/team and support channel for every module.
- Avoid vague names like `common`, `utils`, or `misc` with unclear scope.

Provider namespaces also require an owner. Only designated teams should hold rights to publish providers under the official namespace.

## 8. Connecting VCS to publish private modules

The Private Module Registry can integrate with VCS repositories to track module versions. The workflow typically involves:

1. Connect HCP Terraform/Terraform Enterprise to the VCS provider with approved permissions.
2. Select the module repository and verify the name/metadata match registry conventions.
3. Create a version release tag, usually following Semantic Versioning.
4. Let the registry detect the tag and publish the version.
5. Verify the module appears under the right organization, provider type, and version.
6. Test calling the module from an independent root module.

VCS integration syncs releases with Git tags and commits. It does not replace code reviews, tests, branch protection, or release approvals.

VCS OAuth/app permissions should be scoped only to reading connected repositories and performing publishing actions required by the platform. Avoid using personal accounts as long-term integration identities if the organization can use a managed app/service identity.

## 9. Module versioning and Semantic Versioning

Modules should release versions following clear rules:

- **MAJOR:** incompatible changes, such as removing inputs/outputs, changing types, or altering important semantics.
- **MINOR:** backward-compatible additions, such as adding optional inputs with sensible defaults or adding outputs.
- **PATCH:** bug fixes that do not break consumer contracts.

Release example:

```text
v1.2.0  added subnet tag support
v1.2.1  fixed private subnet CIDR calculation bug
v2.0.0  incompatible change to network_policy input structure
```

Consumers can constrain versions:

```hcl
module "network" {
  source  = "app.terraform.io/acme-platform/network/aws"
  version = "~> 1.2"
}
```

`~> 1.2` permits compatible releases in the `1.x` line using a pessimistic constraint. To pin an exact release, specify the exact version such as `1.2.1`. Choose constraints according to root module upgrade policies rather than using overly wide ranges without testing.

Terraform's provider lock file `.terraform.lock.hcl` locks provider selections, not module versions. Module versions must be managed via `version` in `module` blocks and HCL review workflows.

## 10. Publishing internal providers

A provider is an executable code plugin, not just HCL files. To release a private provider, the team must build binaries compatible with the Terraform Plugin Protocol supported by the provider, then publish metadata and packages to the registry.

General workflow:

1. Develop provider source and establish its official provider source address.
2. Run unit, acceptance, and integration tests at appropriate scope.
3. Build binaries for the operating systems/architectures supported by the organization.
4. Generate release metadata including version, protocol/platforms, and required package/checksum info.
5. Sign or verify packages per the organization's supply-chain policy.
6. Publish the release to the private provider registry using the platform-supported workflow/API.
7. Verify the registry displays the correct version and platform packages.
8. Test installation from an independent root module on every target platform.

Do not apply the VCS-tag module publishing flow to provider binaries. Private provider registries require installation packages and metadata; exact upload/API details depend on the HCP Terraform or Terraform Enterprise version. Consult documentation for your running instance to verify endpoints and payloads rather than guessing.

## 11. Ensuring provider packages install on target platforms

Provider releases must publish packages for every platform the organization actually supports, such as `linux_amd64`, `linux_arm64`, `darwin_arm64`, or `windows_amd64`. Not every provider ships binaries for every platform.

Before publishing:

- Inventory OS/architectures of developer workstations and CI runners.
- Build or collect packages for each platform.
- Generate accurate checksums for every archive.
- Publish metadata compliant with the registry protocol.
- Verify package signatures/integrity per policy.
- Test `terraform init` on a clean machine with no provider cache.

If a package is missing for one platform, users on that platform may be unable to install the provider even though the version appears in the registry. Document supported platforms in release notes and never claim compatibility beyond build/test evidence.

## 12. Declaring and using modules and providers together

A root module can combine private modules and private providers:

```hcl
terraform {
  required_version = ">= 1.6.0, < 2.0.0"

  required_providers {
    internalcloud = {
      source  = "app.terraform.io/acme-platform/internalcloud"
      version = "~> 1.3"
    }
  }
}

provider "internalcloud" {
  endpoint = var.internal_api_endpoint
}

module "service_network" {
  source  = "app.terraform.io/acme-platform/network/internalcloud"
  version = "~> 2.1"

  project_id = var.project_id
  cidr       = var.network_cidr
}
```

Source addresses and provider names in the example are illustrative. The module must support the right provider source address and compatible versions. When a module consumes provider configurations from a caller, the root module must pass the appropriate provider via the `providers` map if required.

## 13. Provider requirements in child modules

Child modules must declare provider source addresses so Terraform knows which provider manages resources. Typically, child modules set a minimum version compatible with the features they use; the root module is responsible for selecting concrete versions via constraints and the lock file.

Example inside a module:

```hcl
terraform {
  required_providers {
    internalcloud = {
      source  = "app.terraform.io/acme-platform/internalcloud"
      version = ">= 1.3.0"
    }
  }
}
```

Do not declare different source addresses for the same provider simply because a module lives in another repository. If a module requires a provider alias, declare `configuration_aliases` appropriately and document the provider mapping callers must supply.

Example root module passing an alias:

```hcl
module "regional_network" {
  source = "app.terraform.io/acme-platform/network/internalcloud"

  providers = {
    internalcloud = internalcloud.region_a
  }

  project_id = var.project_id
  cidr       = var.network_cidr
}
```

The alias `internalcloud.region_a` must be configured in the root module. Never embed standalone credentials inside reusable modules; let callers supply provider configurations and identities.

## 14. Authenticating to download private modules and providers

Terraform CLI must authenticate to HCP Terraform/Terraform Enterprise to download private registry content the user is permitted to access. For interactive sessions, `terraform login` launches a token issuance flow and stores credentials in the user's CLI configuration file.

In CI, do not run interactive login. Supply tokens from a secret store or suitable credential mechanism, such as an environment variable named after the hostname:

```text
TF_TOKEN_app_terraform_io
```

For Terraform Enterprise, the environment variable name must reflect the registry hostname according to Terraform CLI rules. Tokens should hold only permissions needed to access the organization/registry; never put tokens in HCL, `.tfvars`, Git, or command lines that might be logged.

The CLI credentials file is also sensitive data. Do not commit it, share profiles across users, or bake it into shared runner images without controls.

## 15. Governing publish vs. consume permissions

Separating publishing roles from consuming roles reduces the risk of unauthorized package replacement:

| Role | Appropriate permissions |
| --- | --- |
| Module maintainer | Edit source, review, create release tags per process |
| Provider maintainer | Build, sign/verify, and publish provider releases |
| Registry administrator | Manage registry settings, integrations, and access permissions |
| Consumer team | Read/download modules/providers the team is authorized to use |
| Security/release reviewer | Verify provenance, checksums, release notes, and approvals |

Exact permissions depend on the HCP Terraform/Terraform Enterprise edition and organization/team setup. Verify actual permissions across organization, teams, workspaces, and registry; do not assume every member can publish or every token shares the same scope.

Use service identities for release automation, scope repository and registry permissions, enable audit logs, and require reviews before granting publish rights. Consumers should hold read access only to packages they need.

## 16. Distinguishing Registry modules from Git sources

Modules can be called directly from Git:

```hcl
module "network" {
  source = "git::https://github.com/acme-platform/terraform-aws-network.git?ref=v2.4.1"
}
```

Git sources fit when referencing a repository directly or before a registry is configured. However, consumers must know the repository URL and ref; discovery, version listing, and metadata are less centralized than with a private registry.

The Private Registry provides stable source addresses by organization/module/provider and published versions. It fits modules consumed across many teams as internal products.

With Git sources, prefer immutable release tags or commit SHAs over moving branches like `main`. With registry modules, use version constraints and a release policy. Both require source code review and testing.

## 17. Distinguishing a Private Provider Registry from a provider mirror

A provider mirror is configured in Terraform CLI config to control where the CLI downloads provider packages. Example:

```hcl
provider_installation {
  filesystem_mirror {
    path    = "C:/terraform/provider-mirror"
    include = ["app.terraform.io/acme-platform/*"]
  }

  direct {
    exclude = ["app.terraform.io/acme-platform/*"]
  }
}
```

This is a Windows CLI config example; adjust paths and patterns for the real environment. A mirror distributes/caches provider packages for the CLI, whereas a Private Provider Registry manages provider versions and metadata. An organization can use the private registry as its authoritative source and an internal mirror to satisfy network/installation controls.

Do not place `provider_installation` inside `terraform {}` of a root module. It is a client-side CLI configuration, typically residing in the user's or runner's CLI config file.

## 18. CI/CD pipeline for publishing modules

A module release pipeline should perform these steps:

1. Verify branch/tag and release creation permissions.
2. Run `terraform fmt -check`.
3. Run `terraform validate` in the root module and examples.
4. Run `terraform test` with mock providers and sandbox integration tests where appropriate.
5. Check README, input/output contracts, and changelog.
6. Review breaking changes and SemVer.
7. Create an immutable release tag.
8. Confirm the private registry picked up the new version.
9. Test installing the module from a clean root module.
10. Publish release notes and notify consumers per internal process.

Do not auto-publish every commit to a shared registry. Registry versions should represent reviewed source snapshots traceable to a commit.

## 19. CI/CD pipeline for publishing providers

Provider pipelines add binary build and verification steps:

1. Run unit tests, acceptance tests, and Terraform Plugin Protocol compatibility checks.
2. Build binaries for all supported platforms.
3. Generate archives and checksums for each platform.
4. Sign packages or checksums per organizational supply-chain policy if required.
5. Generate release metadata with versions and platforms.
6. Publish to the private provider registry via supported API/workflow.
7. Verify release metadata, package URLs, and checksums.
8. Test installation on clean runners for each OS/architecture.
9. Run tests using a root module consuming the provider.
10. Retain provenance, build artifacts, approvals, and release logs.

Provider releases are executable software running on runner machines. Protect build runners, dependencies, signing keys, and publish tokens as critical supply-chain assets.

## 20. Managing versions, compatibility, and deprecation

A registry distributes versions, yet it does not determine on its own whether a module/provider is compatible with consumers.

For modules:

- Document minimum Terraform CLI and provider versions.
- Test examples prior to publishing.
- Keep input/output contracts stable within a major version.
- Use `moved` blocks when resource address changes need migration support.
- Publish migration guides for breaking changes.

For providers:

- Document compatible Terraform CLI/Plugin Protocol versions.
- Test resource/data source schemas and behavior across versions.
- Keep source addresses stable.
- Never overwrite binary contents for an existing version.
- Publish platform support matrices and upgrade notes.

When deprecating a version, announce deprecation timelines, replacement versions, and migration steps. Do not delete a version actively used by production consumers without assessing impact and registry retention policies.

## 21. Troubleshooting common errors

| Symptom | Possible cause | Check / fix |
| --- | --- | --- |
| `terraform init` cannot find module | Wrong hostname, organization, module name, or provider segment | Cross-check source address and published versions |
| Cannot access private registry | Token lacks permissions, expired, or wrong hostname | Re-authenticate with valid credentials and check team/org access |
| Provider not found | Wrong namespace/type or provider release unpublished | Check `required_providers` and registry metadata |
| Provider installs on Linux but fails on Windows/macOS | Missing package for OS/architecture | Add missing platform release and checksums |
| New module version missing | Tag violates naming convention or registry failed to sync | Inspect VCS tags, naming convention, and publish status |
| Consumer picks up unintended module version | Overly broad version constraint or unreviewed upgrade | Tighten constraints and inspect HCL diff |
| Child module provider source/version conflict | Inconsistent source addresses or constraints | Standardize provider source and resolve constraints in root module |
| CLI installs provider from wrong source | CLI installation/mirror config has different rules | Inspect Terraform CLI config and provider installation method |
| Publish token leaked in logs | Unsafe secret injection or shell tracing | Revoke/rotate token, suppress logging, and fix pipeline |

## 22. Pre-rollout Registry checklist

- [ ] Identified whether module registry, provider registry, or provider mirror is needed.
- [ ] Organization/hostname and namespaces standardized.
- [ ] Source addresses written accurately in `module` blocks and `required_providers`.
- [ ] Modules include README, examples, tests, and changelog.
- [ ] Providers include release metadata and packages for target platforms.
- [ ] Module/provider versions follow SemVer and release policy.
- [ ] Module versions pinned via `version`; provider versions managed via constraints and lock file.
- [ ] VCS integrations and service identities hold least privilege.
- [ ] Consumer tokens hold read access only for needed packages.
- [ ] Publish permissions separated from consume permissions.
- [ ] CI tests prior to publishing and stores provenance.
- [ ] Provider packages/checksums/signatures verified per policy.
- [ ] Terraform CLI on workstations/runners authenticates securely.
- [ ] Registry access, releases, and downloads are properly audited.
- [ ] Deprecation, upgrade, and package incident procedures established.

## 23. Conclusion

The HCP Terraform and Terraform Enterprise Private Registry helps organizations distribute internal modules and providers via governed source addresses and versions. The module registry fits sharing reusable HCL, typically released via VCS tags; the provider registry distributes plugin binaries alongside per-platform metadata and packages. Both package types require separate build, test, and publishing workflows.

Standardize namespaces, source addresses, versioning, publish/consume permissions, and CLI authentication. Modules need contracts, examples, tests, and changelogs; providers need binaries, platform coverage, checksums, and supply-chain controls. Use the registry as the official release distribution point, keep Git for development, and use provider mirrors when CLI-level distribution control is required. When every version ties back to clear sources, owners, tests, and approvals, teams can reuse internal infrastructure while controlling compatibility and operational risk.
