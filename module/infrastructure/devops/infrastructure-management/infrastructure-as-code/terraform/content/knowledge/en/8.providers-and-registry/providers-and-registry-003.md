# Declaring `required_providers` with Source and Version Constraints

Terraform uses providers to communicate with infrastructure platforms and external services. Providers supply resources to create, update, and delete infrastructure, as well as data sources to read information. Every Terraform module should declare the providers it uses inside a `required_providers` block placed within the `terraform` block. This declaration defines the local name used by the configuration, the source address where Terraform locates the provider, and the compatible version range.

Properly declaring `required_providers` helps Terraform install the correct provider, avoid confusing two providers with the same local name, and coordinate version requirements between the root module and child modules. This is a critical part of managing infrastructure with Terraform and HCL, because changing a provider can alter how state is read, how plans are generated, and how API calls are made to the platform.

## 1. Providers and the `required_providers` Block

A provider is a plugin that extends Terraform to work with a specific platform. For example, the AWS provider supplies resources such as `aws_instance`, the AzureRM provider supplies resources for Azure, and the Kubernetes provider manages Kubernetes objects.

In each module, the provider declaration sits inside the `terraform` block:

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

In this example:

- `aws` is the local name the module uses to reference the provider.
- `source` identifies the provider's source address in a Registry or corresponding namespace/provider source.
- `version` sets the version constraint accepted by the module.

The `required_providers` block declares the provider's identity and installation requirements. It does not configure regions, credentials, or connection endpoints. Those operational settings belong to the `provider` block and the runtime environment's credential mechanisms.

## 2. Distinguishing Local Name and Source Address

The local name is a short name used in HCL configuration. The source address uniquely identifies the provider to install. These two values serve different purposes.

Example:

```hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

provider "aws" {
  region = "ap-southeast-1"
}

resource "aws_s3_bucket" "assets" {
  bucket = "example-assets-bucket"
}
```

The name `aws` appears in the `required_providers` block, the `provider` block, and the resource type prefix `aws_s3_bucket`. Terraform uses the source address `hashicorp/aws` to know which plugin to download. If two publishers release providers with the same local name, the source address distinguishes them.

Because the local name is module-scoped, a module can choose a name different from the provider type name if needed. For example:

```hcl
terraform {
  required_providers {
    primary_cloud = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

provider "primary_cloud" {
  region = "ap-southeast-1"
}

resource "aws_s3_bucket" "assets" {
  provider = primary_cloud
  bucket   = "example-assets-bucket"
}
```

When the local name differs from the default prefix Terraform infers from the resource type, specify the provider explicitly using the `provider` meta-argument, such as `provider = primary_cloud` in the example. When choosing a local name, follow recognizable and consistent conventions within the module. With multiple providers of the same type or from different sources, meaningful local names make the configuration easier to read.

## 3. Source Address Structure

A provider source address has the general form:

```text
[hostname/]namespace/type
```

Where:

- `hostname` is the Registry host providing the provider. If omitted, Terraform defaults to `registry.terraform.io`.
- `namespace` identifies the organization or publisher of the provider within the Registry.
- `type` is the provider name.

For example, `hashicorp/aws` is shorthand for `registry.terraform.io/hashicorp/aws`. A provider from an organization's private Registry can be declared as follows:

```hcl
terraform {
  required_providers {
    internal_platform = {
      source  = "app.terraform.io/acme/internal-platform"
      version = "~> 2.4"
    }
  }
}
```

In this example, Terraform looks for the provider `internal-platform` under namespace `acme` on hostname `app.terraform.io`. The hostname, namespace, and type must match the provider address published in the Registry.

Do not rely solely on the local name to identify a publisher. Two modules may both use the local name `cloud`, while one points to `hashicorp/aws` and the other points to an internal organizational provider. The source address is the complete identity of the plugin.

## 4. Why Must `source` Be Explicitly Declared?

Terraform needs to know exactly which provider supplies the resources and data sources being used. Declaring `source` avoids ambiguity during installation, especially for providers published by the community or private organizations.

Example declaring two different providers:

```hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }

    kubernetes = {
      source  = "hashicorp/kubernetes"
      version = "~> 2.0"
    }
  }
}
```

Terraform can install both providers in the same configuration. Resources prefixed with `aws_` use the AWS provider; `kubernetes_*` resources use the Kubernetes provider according to the local name and resource type mapping convention.

Explicitly declaring `source` also helps teams inspect plugin origins during code review. For internal providers, verify that the Registry and namespace belong to a trusted organization, and enforce appropriate release workflows and access controls.

## 5. Provider Version Constraints

The `version` attribute in `required_providers` sets the version range a module can use. Terraform applies these constraints when resolving provider versions during `terraform init`.

Common constraint operators:

| Operator | Meaning | Example |
|---|---|---|
| `=` | Accepts only the exact version | `= 5.2.0` |
| `!=` | Excludes a specific version | `!= 5.1.0` |
| `>` | Greater than the specified version | `> 5.0.0` |
| `>=` | Greater than or equal to | `>= 5.0.0` |
| `<` | Less than the specified version | `< 6.0.0` |
| `<=` | Less than or equal to | `<= 5.9.0` |
| `~>` | Pessimistic constraint, allowing upgrades within compatibility bounds | `~> 5.0` |

Multiple conditions can be combined with commas:

```hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.20.0, < 6.0.0"
    }
  }
}
```

The constraint above accepts versions `5.20.0` and higher, but strictly below `6.0.0`. This range allows receiving updates within major version 5 after Terraform resolves and locks a specific version.

### Understanding the `~>` Operator

The pessimistic constraint operator `~>` restricts version increments at the component determined by the number of segments in the constraint:

| Constraint | Accepted Version Range |
|---|---|
| `~> 5.0` | From `5.0.0` up to less than `6.0.0` |
| `~> 5.2.0` | From `5.2.0` up to less than `5.3.0` |
| `~> 5.2.1` | From `5.2.1` up to less than `5.3.0` |

For example, `~> 5.2.0` is suitable when a team wants patch releases in the `5.2.x` branch, while `~> 5.0` allows Terraform to select releases within the `5.x` major branch. Choose the version range according to tested compatibility levels and the project's upgrade policy.

Avoid overly broad constraints such as `>= 1.0.0` without an upper bound in a production module unless the team has a process for testing new major versions. Conversely, hard-pinning a single version with `= 5.2.0` can cause the team to miss security patches or bug fixes until the constraint is deliberately updated.

## 6. Distinguishing `required_version` and Provider Version

Inside the `terraform` block, `required_version` and `required_providers.version` control two different components:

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
```

- `required_version` restricts which Terraform CLI version can run the configuration.
- `required_providers.aws.version` restricts which AWS provider version the module accepts.

These two constraints are independent. Installing the right provider does not fix an outdated CLI; using the right Terraform CLI does not guarantee the provider is at the intended version. Declare both according to your project's tested compatibility matrix.

## 7. How Terraform Resolves Versions During `init`

When running `terraform init`, Terraform reads `required_providers` blocks across the root module and called modules, finds a version satisfying all constraints, and installs the provider from the declared source or configured mirror.

If no provider selection is locked in `.terraform.lock.hcl`, Terraform usually picks the newest version satisfying all constraints. When a lock file already exists, Terraform uses the recorded version if it still satisfies the constraints and verifies the provider package checksum.

Example initialization command:

```bash
terraform init
```

If no version satisfies a provider's constraints, or Terraform cannot locate the source address, `init` fails. The error message typically indicates which provider could not be resolved; check the source, Registry connectivity, access permissions, and version constraints across modules.

`terraform init` can be re-run safely to prepare the working directory after modifying provider configurations. When the backend or module sources change, Terraform may prompt to migrate state or re-download modules; read the prompt and verify the target environment before confirming.

## 8. Role of `.terraform.lock.hcl`

The `.terraform.lock.hcl` file records the exact selected provider version along with checksums used to verify the installation package. Its goal is to ensure subsequent initializations on developer machines and in CI/CD use the same provider selection, reducing differences caused by running at different times.

Simplified example of lock file format:

```hcl
provider "registry.terraform.io/hashicorp/aws" {
  version     = "5.40.0"
  constraints = "~> 5.0"
  hashes = [
    "h1:example-checksum-value",
  ]
}
```

The checksum value in the example only illustrates structure; Terraform generates the actual content during initialization. Do not manually write or edit checksums. For projects using Git, `.terraform.lock.hcl` should normally be committed so all team members and pipelines share the resolved provider selection.

The lock file applies to providers. It does not lock module versions downloaded from a Registry; module versions are managed separately via the `version` attribute inside the `module` block when using Registry modules. Do not confuse these two mechanisms.

When adding a new provider or changing constraints, run `terraform init` and review the `.terraform.lock.hcl` diff. If the lock file changes, check which provider was selected, whether the version is within the expected range, and whether checksums are generated for all platforms the team runs on.

## 9. Controlled Provider Upgrades

When you need to proactively look for newer versions within constraint ranges, use:

```bash
terraform init -upgrade
```

This command asks Terraform to update provider and module selections according to the current constraints. Afterward, review changes in `.terraform.lock.hcl`, read the provider release documentation, run formatting/validation, generate a plan, and test changes before deploying to production.

A typical upgrade workflow includes:

1. Identifying the reason for upgrading, such as a security patch, provider bug, or new feature.
2. Checking the changelog and breaking changes for the target version.
3. Adjusting the `version` constraint if needed to reflect the new compatibility range.
4. Running `terraform init -upgrade` in a dedicated working branch.
5. Reviewing `.terraform.lock.hcl` and plan changes.
6. Running module tests and confirming behavior in an appropriate environment.
7. Submitting changes through a pull request and team approval process.

Do not run `init -upgrade` automatically on every production deployment if the goal is to accurately reproduce the reviewed provider selection. For standard pipelines, use the committed lock file and `terraform init` to install the exact locked selection.

## 10. Provider Constraints Between Root Module and Child Modules

Each module should declare the providers it directly uses in `required_providers`. A child module should not assume that declaring a provider in the root module alone is enough to specify the source address for the entire module tree.

Example root module:

```hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

provider "aws" {
  region = "ap-southeast-1"
}

module "network" {
  source = "./modules/network"
}
```

In `modules/network/versions.tf`, the child module also declares the provider it needs:

```hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.10.0, < 6.0.0"
    }
  }
}
```

Constraints across the entire module tree must overlap. The root module requires `~> 5.0`, and the child module requires `>= 5.10.0, < 6.0.0`; Terraform can pick a version satisfying both. If one module requires `< 5.0.0` while another requires `>= 5.10.0`, no version satisfies both and `terraform init` reports a conflict error.

The `required_providers` declaration specifies source and version requirements; it does not pass provider connection settings such as region or credentials. Provider configurations are normally placed in the root module and inherited by child modules according to Terraform's rules. When multiple provider configurations or aliases are needed, the root module maps them explicitly via the `providers` attribute in the module call, and the child module declares expected aliases in `configuration_aliases`.

## 11. Complete Example with Multiple Providers

A root module can declare multiple providers and separate version constraints for each:

```hcl
terraform {
  required_version = ">= 1.6.0, < 2.0.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }

    kubernetes = {
      source  = "hashicorp/kubernetes"
      version = "~> 2.0"
    }
  }
}

provider "aws" {
  region = var.aws_region
}

provider "kubernetes" {
  config_path = var.kubeconfig_path
}
```

The root module can use the AWS provider to provision network and server infrastructure, then use the Kubernetes provider to manage resources inside the cluster. The two providers have separate source addresses and version ranges; the lock file records the exact selection for each provider.

Credentials should be supplied via each provider's secure mechanism, such as the AWS credential chain or a kubeconfig provided by the pipeline. Do not put access keys, tokens, or secret values inside `required_providers`; this block is strictly for plugin identity and version constraints.

## 12. Provider Registry, Mirrors, and Private Sources

Terraform Registry is a service for publishing providers and modules. When `source` points to the public Registry, Terraform can query metadata and download the corresponding provider. Organizations can also use a private Registry or network mirror to manage provider distribution in enterprise environments.

The source address in `required_providers` identifies the provider. Terraform CLI configuration can specify an installation method or mirror from which to fetch provider packages, but you should not arbitrarily alter the source address just because the organization uses a mirror. Choosing a mirror is a runtime installation setting; the provider identity inside module configuration must remain consistent.

For internal providers, ensure:

- The Registry or source hostname is reachable from developer workstations and CI runners.
- The namespace and type match the published provider.
- Appropriate authentication and authorization exist for downloading plugins.
- Released versions and checksums are verified under organizational policy.
- The lock file is reviewed and stored alongside configuration in version control.

Do not install providers from unknown sources or bypass checksum verification simply to get past package download errors. If your organization runs a mirror, configure it per the organization's Terraform CLI operational guide and inspect installation sources in initialization logs.

## 13. Common Errors and How to Handle Them

| Error or Situation | Common Cause | How to Resolve |
|---|---|---|
| Failed to query available provider packages | Registry unreachable, wrong source, or non-existent namespace | Check connectivity, hostname, namespace, and type in `source` |
| Provider requirements cannot be satisfied | Modules request non-overlapping version ranges | Compare `version` across root and child modules and align compatible ranges |
| Required provider not declared | Module uses a provider without declaring it in `required_providers` | Add source address and version constraint to the module's `terraform` block |
| Provider configuration not present | Resource or module needs an unmapped provider/alias configuration | Check `provider` blocks, aliases, and the `providers` attribute in the module call |
| Lock file changes are required | Provider constraints changed or lock file has not been updated | Run `terraform init`, review, and commit the updated lock file |
| Checksum mismatch | Downloaded package does not match locked checksum or installation source has an issue | Check Registry/mirror, cache, and package integrity; do not bypass verification arbitrarily |
| New provider causes plan changes | New version altered schema or behavior | Read changelog, check lock file diff, generate plan, and test before `apply` |

When encountering an error, determine whether it belongs to the source address, version constraints, connection configuration, or download/installation process. These layers have different fixes. Read the full `terraform init` output, identify which module introduces a conflicting constraint, and avoid making sweeping changes to version constraints without understanding the cause.

## 14. Best Practices for Managing Required Providers

A Terraform module may be used across multiple environments and by multiple teams. To keep provider installation stable and auditable:

1. Declare `required_providers` in every module that uses providers.
2. Use full and trustworthy source addresses, especially for internal providers.
3. Choose clear local names consistent across resources, data sources, and provider configurations.
4. Set version constraints tight enough to control compatibility while maintaining a plan to receive patches.
5. Distinguish Terraform CLI's `required_version` from the provider's `version`.
6. Commit `.terraform.lock.hcl` and review every change to provider selections.
7. Run `terraform init -upgrade` as an intentional change accompanied by testing and plan review.
8. Protect credentials and use organization-approved Registries/mirrors.

`required_providers` is the contract between a module and the plugin ecosystem it depends on. The source address tells Terraform which provider to install; the version constraint defines acceptable versions; the lock file records the specific selection so initializations remain reproducible. When these three elements are managed alongside version control and CI/CD workflows, provider upgrades become controlled and far less surprising for running infrastructure.
