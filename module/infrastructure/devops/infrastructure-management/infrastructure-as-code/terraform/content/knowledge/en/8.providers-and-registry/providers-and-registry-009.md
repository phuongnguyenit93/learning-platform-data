# Managing Plugin Cache, Installation Sources, and Network-Restricted Environments

## 1. Why Manage How Terraform Installs Providers?

Terraform uses providers to communicate with external platforms and services. When running `terraform init`, Terraform determines which providers the configuration needs, finds versions matching requirements and the lock file, and downloads the package corresponding to the runtime OS and CPU architecture.

By default, providers are usually downloaded from the public Terraform Registry. This is convenient when the runner has Internet access, but can be challenging in enterprise environments with proxies, firewalls, private networks, or policies prohibiting direct Internet access. Many CI/CD runners also repeatedly install the same providers, consuming bandwidth and time.

Terraform provides mechanisms to control provider installation:

- **Plugin cache:** retains downloaded provider packages so subsequent initializations can reuse them.
- **Provider installation methods:** define where Terraform fetches providers from, such as a filesystem mirror directory, a network mirror, or directly from a Registry.
- **Filesystem mirror:** stores provider packages in a directory structure so other machines can install them without downloading from the public Registry.
- **Network mirror:** serves providers through an internal server implementing Terraform's mirror protocol.

These mechanisms serve different roles. Caching reduces redundant downloads; mirrors are explicitly configured installation sources. In network-restricted environments, understanding this distinction helps design reliable installation workflows, control release sources, and ensure runners use the right provider versions.

## 2. How Terraform Finds and Installs Providers

Inside the `required_providers` block, a module declares source addresses and version constraints. For example:

```hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0, < 6.0"
    }
  }
}
```

When running `terraform init`, Terraform performs these main steps:

1. Reads configuration and identifies required providers.
2. Evaluates version constraints and the dependency lock file `.terraform.lock.hcl`.
3. Determines the appropriate provider installation method per CLI configuration.
4. Searches for matching versions from configured installation sources.
5. Selects the package matching the operating system and CPU architecture.
6. Verifies checksums and related validation metadata.
7. Installs the provider into Terraform's working data directory for subsequent runs.

Provider packages are platform-dependent. For example, Linux x86-64 runners typically use `linux_amd64`, whereas Windows x86-64 runners use `windows_amd64`. A mirror containing only Linux packages will not suffice if the project also runs on Windows or other architectures.

Module configuration tells Terraform which providers are needed; CLI configuration governs how to locate and install those providers on the runner. These are two distinct configuration layers.

## 3. What Is a Plugin Cache?

A plugin cache is a directory on the runner used to store downloaded provider packages. When another working directory needs the same provider and version, Terraform can reuse the cached package instead of downloading it again from the installation source.

Caching is useful when:

- A developer workstation frequently works across multiple Terraform projects.
- CI/CD runners execute `init` repeatedly with the same set of providers.
- Multiple root modules share a common set of providers and versions.
- You want to reduce download time and network traffic.

A plugin cache does not replace installation source configuration. Terraform still relies on provider installation methods to determine which providers are permitted and obtain version metadata. Caching reuses already-available packages during installation; it does not create a trusted release source or replace a Registry/mirror.

### Declaring `plugin_cache_dir`

Plugin cache is configured in the Terraform CLI configuration, not inside the `terraform` block of `.tf` files.

Example on Linux:

```hcl
# ~/.terraformrc or specified CLI config file
plugin_cache_dir = "/home/terraform/.terraform.d/plugin-cache"
```

Example on Windows:

```hcl
plugin_cache_dir = "C:/Users/terraform/AppData/Local/terraform.d/plugin-cache"
```

The cache directory must exist before running Terraform, and the executing account needs appropriate read and write permissions. Terraform does not automatically create the cache directory if the path does not exist.

After configuring, re-run:

```bash
terraform init
```

On the first run, Terraform still fetches the provider from a valid installation source. Subsequent initializations can reuse the package stored in the cache if the matching provider and version are present.

### Limitations of Plugin Cache

Keep several limitations in mind:

- Cache is not a standalone mirror repository and does not replace provider source governance.
- Terraform does not automatically clean up old versions in the plugin cache. Administrators need an appropriate cleanup policy.
- Do not let multiple concurrent Terraform processes write to the same plugin cache without proper coordination; the cache is not guaranteed safe for all concurrent access patterns.
- Plugin cache must not share the exact same directory as a filesystem mirror.
- Cache only helps if the runner can access that directory with proper permissions.

In CI/CD, consider per-runner caches or controlled shared caching mechanisms. If multiple jobs share a cache, assess concurrency conflict risks and access locking before deploying.

## 4. Terraform CLI Configuration

Terraform CLI configuration is a settings file for the Terraform CLI program on the runner. It controls provider installation methods, caching, credential helpers, and certain CLI behaviors.

Default locations are usually:

| Operating System | Default Location |
|---|---|
| Linux | `$HOME/.terraformrc` |
| macOS | `$HOME/.terraformrc` |
| Windows | `%APPDATA%/terraform.rc` |

You can specify an alternate CLI configuration file using the `TF_CLI_CONFIG_FILE` environment variable. For example on Linux:

```bash
export TF_CLI_CONFIG_FILE="/etc/terraform/terraform.rc"
```

On Windows PowerShell:

```powershell
$env:TF_CLI_CONFIG_FILE = "C:\terraform\terraform.rc"
```

The path passed to Terraform must exist and be readable by the executing account. This environment variable lets CI/CD use a centrally managed CLI configuration without modifying configuration files in the repository.

Do not confuse CLI configuration with module `.tf` files. CLI configuration belongs to the execution environment, whereas `.tf` files describe project infrastructure.

## 5. Provider Installation Methods

Terraform supports multiple provider installation methods, configurable inside the `provider_installation` block of CLI configuration.

### `direct`

The `direct` method allows Terraform to fetch providers directly from the provider's origin, usually the Registry matching its source address.

```hcl
provider_installation {
  direct {}
}
```

This is appropriate when the runner can reach the Registry and network policy allows direct provider downloads.

You can restrict which providers are installed directly using `include` or `exclude`:

```hcl
provider_installation {
  direct {
    exclude = ["registry.terraform.io/hashicorp/*"]
  }
}
```

The example above excludes providers under the `hashicorp` namespace from the `direct` method. If no other installation method covers the excluded providers, Terraform will be unable to install them.

### `filesystem_mirror`

A filesystem mirror is a directory containing provider packages organized in a layout recognized by Terraform. The mirror can live on a local disk, a mounted volume, or a directory synced from an internal repository.

Example:

```hcl
provider_installation {
  filesystem_mirror {
    path = "/opt/terraform/provider-mirror"
  }

  direct {}
}
```

Terraform checks the filesystem mirror first while still allowing `direct` for providers not supplied by the mirror. In environments requiring Internet isolation, you can restrict installation methods solely to approved mirrors.

A filesystem mirror fits when:

- Deployment networks lack Internet access.
- Organizations want to vet provider packages before bringing them into internal environments.
- The same provider bundle must be distributed across multiple runners.
- Providers should be stored via enterprise artifact management workflows.

### `network_mirror`

A network mirror is a server providing providers over Terraform's mirror protocol. The server can reside in an internal network or organizational artifact infrastructure if it implements the required protocol.

```hcl
provider_installation {
  network_mirror {
    url = "https://terraform-mirror.example.internal/"
  }

  direct {}
}
```

The network mirror URL must follow the protocol and endpoint structure required by Terraform's provider network mirror protocol. In production environments, use HTTPS, valid TLS certificates, and proper network authentication. A basic web server merely hosting ZIP files is not necessarily a valid network mirror.

### Combining Multiple Methods

You can declare multiple methods and use `include`/`exclude` to control which provider is installed from which source:

```hcl
provider_installation {
  filesystem_mirror {
    path = "/opt/terraform/provider-mirror"
    include = [
      "registry.terraform.io/hashicorp/*"
    ]
  }

  network_mirror {
    url = "https://terraform-mirror.example.internal/"
    include = [
      "registry.terraform.io/acme/*"
    ]
  }

  direct {
    exclude = [
      "registry.terraform.io/hashicorp/*",
      "registry.terraform.io/acme/*"
    ]
  }
}
```

In this example, HashiCorp providers are fetched from the filesystem mirror; providers under namespace `acme` are fetched from the network mirror. Both are excluded from `direct`. Specific rules must align with exact source addresses and organizational policies.

When a provider can be supplied by multiple installation methods, Terraform applies version-selection rules across matching sources. Do not assume that listing a mirror first guarantees every version from that mirror always takes precedence over all other sources. Design `include`/`exclude` so source scopes are clear and auditable.

## 6. Filesystem Mirror Layout

A filesystem mirror organizes directories by hostname, namespace, type, version, and platform. A common layout looks like:

```text
provider-mirror/
└── registry.terraform.io/
    └── hashicorp/
        └── aws/
            └── 5.50.0/
                ├── linux_amd64/
                │   └── terraform-provider-aws_5.50.0_linux_amd64.zip
                └── windows_amd64/
                    └── terraform-provider-aws_5.50.0_windows_amd64.zip
```

Terraform reads mirror metadata to locate compatible versions and platform packages. When constructing a filesystem mirror manually, follow the layout and metadata Terraform expects. Avoid arbitrarily renaming ZIP files or placing packages in non-standard folders.

A simpler and safer approach is using `terraform providers mirror` to generate a mirror from a module's provider requirements:

```bash
terraform providers mirror ./provider-mirror
```

You can also specify target platforms to package:

```bash
terraform providers mirror \
  -platform=linux_amd64 \
  -platform=windows_amd64 \
  ./provider-mirror
```

This command creates the mirror directory structure and metadata required for the configuration's providers. It can use an existing lock file to identify selected versions. Therefore, generate and review `.terraform.lock.hcl` before packaging providers for network-restricted environments.

If runners use macOS ARM64 or Linux ARM64, include the corresponding platforms, such as `darwin_arm64` or `linux_arm64`, provided the provider publishes packages for those platforms.

## 7. Building a Mirror in an Internet-Connected Environment

A common workflow uses a staging machine with Internet access to download providers, then transfers the mirror into the internal network.

**Step 1 — Prepare configuration and lock file**

In the root module directory, declare all providers and version constraints. Run:

```bash
terraform init
```

Terraform downloads providers, selects versions, and creates or updates `.terraform.lock.hcl`. Review the lock file and confirm providers and versions match release goals.

**Step 2 — Generate mirror for target platforms**

```bash
terraform providers mirror \
  -platform=linux_amd64 \
  -platform=windows_amd64 \
  ./provider-mirror
```

The command creates the required provider packages and metadata. Verify the output directory contains all source addresses, versions, and platforms needed by runners.

**Step 3 — Verify and transfer the mirror**

Package the mirror directory through internal artifact workflows. You can compute checksums for the mirror archive, store a manifest, sign the artifact, or publish it to a controlled artifact repository. Transfer the artifact via an organization-approved channel.

**Step 4 — Configure on the network-restricted machine**

Extract the mirror to a path readable by the runner. Configure the CLI to use the filesystem mirror:

```hcl
provider_installation {
  filesystem_mirror {
    path = "/opt/terraform/provider-mirror"
  }
}
```

With a configuration containing only `filesystem_mirror`, Terraform looks for providers solely in that mirror. If a provider or platform package is missing, `init` fails rather than silently falling back to the public Registry.

**Step 5 — Initialize and verify**

In the target environment, run:

```bash
terraform init
terraform validate
terraform plan
```

Confirm Terraform installs the right provider and exact locked version without attempting unexpected external network access. Review the plan before applying.

## 8. Working in Network-Restricted Environments

Network restrictions can take several forms:

- Full Internet isolation.
- Allowlisting only specific hostnames.
- Mandatory HTTP proxy traversal.
- Allowing access only to an internal Registry.
- Allowing installation only of pre-approved and vetted binaries.

Determine the network policy before choosing a provider installation method. If only proxy traversal is needed, configure proxy environment variables for the Terraform process per organizational policy. If there is no route to the public Registry, use a filesystem mirror or internal network mirror.

### Proxies

In proxy environments, Terraform CLI generally honors standard HTTP tool proxy environment variables, for example:

```bash
export HTTPS_PROXY="http://proxy.example.internal:8080"
export HTTP_PROXY="http://proxy.example.internal:8080"
export NO_PROXY="localhost,127.0.0.1,.example.internal"
```

Variable names and configuration depend on the operating system and runtime environment. Never store proxy credentials in the repository. If the proxy uses an internal CA certificate, install and configure the OS trust store per policy so TLS verification succeeds properly.

### Private Registry or Network Mirror

If your organization runs a private registry or network mirror, clearly identify:

- Source addresses of mirrored providers.
- Mirror endpoint URL.
- TLS certificates and network authentication mechanisms.
- Version synchronization and checksum verification workflow.
- Version retention policy and handling of yanked/revoked releases.
- How runners are authorized to access the mirror.

A private registry can host proprietary providers or serve providers under an organizational namespace. Declare source addresses matching the exact hostname and namespace served by the registry.

### Do Not Assume Cache Means Offline

If a machine already holds providers in cache, some initializations may run faster and reduce network traffic. However, never design an air-gapped environment relying solely on a plugin cache. To install new providers, rebuild runners, or recover clean environments, an accessible installation source—typically an internal mirror—is required.

## 9. Combining the Lock File with Cache and Mirror

The `.terraform.lock.hcl` file records provider sources, selected versions, and hashes for release packages. The lock file keeps subsequent initializations using the same provider selection while verifying package integrity.

In mirrored environments, manage the lock file as part of source code:

1. Run `terraform init` in an environment allowed to fetch providers.
2. Review source addresses, versions, and hashes in `.terraform.lock.hcl`.
3. Commit the lock file alongside configuration changes.
4. Run `terraform providers mirror` to package providers for required platforms.
5. Distribute the mirror and lock file via internal artifact channels.
6. On network-restricted runners, run `terraform init` and confirm no unexpected lock file changes occur.

When additional platforms must be added to the lock file, use:

```bash
terraform providers lock \
  -platform=linux_amd64 \
  -platform=windows_amd64
```

This command tells Terraform to fetch and record checksums for the specified platforms from current provider sources. Run it only in an environment with access to appropriate provider sources or mirrors.

The lock file and mirror complement one another: the lock file records expected versions and hashes; the mirror supplies packages for installation. The cache reuses already-downloaded packages. None of the three replace verifying origins and enforcing access control.

## 10. Managing Plugin Cache and Mirrors in CI/CD

CI/CD runners often provision a fresh workspace per job. Without caching, each job may re-download the same providers. You can configure caching on runners or use CI/CD system caches to cut initialization time.

A pipeline design should clarify:

- Does the cache path exist and does the runner have write access?
- Which jobs share the cache and are there concurrent access risks?
- Is the allowed provider source a Registry, network mirror, or filesystem mirror?
- Is the lock file committed and reviewed alongside configuration changes?
- Which platforms do runners require?
- How are old cache entries cleaned up and mirrors updated?
- How are provider sources and checksums verified?

If pipelines run across multiple runner types, the mirror must contain packages for every OS and CPU architecture. If pipelines run in containers, cache paths must be properly mounted with appropriate permissions inside the container. Do not assume a host cache is automatically visible inside containers.

Example CLI configuration for a Linux runner:

```hcl
plugin_cache_dir = "/var/cache/terraform/providers"

provider_installation {
  filesystem_mirror {
    path = "/srv/terraform/provider-mirror"
  }
}
```

Paths must be created and given permissions before running Terraform. You can bake the CLI config file into a managed runner image or pass its path via `TF_CLI_CONFIG_FILE`.

For production environments, preserve an approval workflow for provider upgrades: update constraints when needed, rebuild mirrors, review the lock file, and run `validate` and `plan` in the pipeline before applying under authorized permissions.

## 11. Security and Governance of Provider Sources

Providers are executable programs running in Terraform's execution environment and can invoke APIs using the runner's granted credentials. Consequently, controlling provider sources is part of software supply chain security.

Principles to apply:

- Allow only organization-approved source addresses and namespaces.
- Use controlled mirrors or private registries when download sources must be restricted.
- Protect mirror endpoints with TLS and proper access controls.
- Review checksums, lock files, and release notes before distributing packages.
- Restrict runner IAM or API permissions following least privilege.
- Never put credentials in CLI configs, HCL files, or mirror artifacts.
- Log mirror updates and newly introduced provider versions.
- Maintain a process for removing vulnerable or revoked versions.

Do not treat a provider's presence on the Registry as automatic proof of trustworthiness for every environment. Evaluate namespace, publisher, release history, source code, and organizational policy.

## 12. Common Issues and Troubleshooting

| Symptom | Possible Cause | Where to Check |
|---|---|---|
| `terraform init` cannot find provider | Mirror lacks the provider, version, or platform | Check source address, version, and mirror directory layout |
| Cannot download provider from Registry | Firewall, proxy, or DNS blocks connection | Check network policies, proxy settings, and endpoints |
| Plugin cache write permission error | Cache directory does not exist or account lacks permission | Create the directory and grant proper permissions |
| Cache does not reduce download time | Mismatched cache path, version mismatch, or non-reusable source | Check CLI config and provider versions |
| Linux runner works, Windows fails | Mirror lacks `windows_amd64` package | Regenerate mirror including required platforms |
| Unexpected lock file changes | Provider version changed or `init -upgrade` was run | Review diff, constraints, and the `init` command executed |
| Checksum warning | Lock file hash mismatch or altered package source | Stop installation, verify mirror and release origin |
| Cannot reach network mirror | Wrong URL, TLS error, or endpoint lacks protocol support | Check endpoint, certificates, and mirror protocol |

When errors occur, do not arbitrarily delete the lock file or skip checksum verification just to retry. Identify which installation source was selected, which provider is requested, and which platform package is missing.

You can inspect providers a module depends on using:

```bash
terraform providers
```

This displays providers required across configuration and modules. Combine this with `terraform init` messages, the lock file, and mirror structure to isolate the root cause.

## 13. End-to-End Practical Workflow

Suppose a team has a root module managing AWS. Developers have Internet access, while production runners can reach only an internal artifact repository.

A practical workflow can include:

1. Declare the AWS provider and version constraint in `required_providers`.
2. Run `terraform init` on a staging machine authorized to access the Registry.
3. Review and commit `.terraform.lock.hcl`.
4. Run `terraform providers mirror` for all platforms needed by runners.
5. Publish the mirror to a vetted and approved artifact repository.
6. Sync the mirror onto an internal server or serve it via a network mirror.
7. Configure Terraform CLI on runners to use only the approved mirror source.
8. Run `terraform init` on runners and verify providers install from the mirror.
9. Run `terraform validate` and `terraform plan`.
10. Review the plan and deploy via CI/CD workflow.

Diagram:

```mermaid
flowchart TD
    A[Root module and lock file] --> B[Internet-connected staging machine]
    B --> C[terraform init]
    C --> D[Review .terraform.lock.hcl]
    D --> E[terraform providers mirror]
    E --> F[Controlled artifact repository]
    F --> G[Internal filesystem or network mirror]
    G --> H[Network-restricted runner]
    H --> I[terraform init]
    I --> J[terraform validate and plan]
    J --> K[Review and deploy]
```

This workflow ensures providers are installed from controlled sources at the exact version and platform. When providers change, the team updates the lock file and mirror as a reviewable dependency change.

## 14. Key Takeaways

The plugin cache stores downloaded provider packages to avoid redundant downloads. Provider installation methods define which sources Terraform is allowed to use: filesystem mirror, network mirror, or direct. In network-restricted environments, mirrors are vital for supplying providers to runners without relying on public Registry access.

For reliable operations, declare clear sources and version constraints, manage `.terraform.lock.hcl`, generate mirrors for all required platforms, configure the CLI with appropriate files, and verify release sources. Caching, mirroring, and lock files support distinct goals; combining them properly with review, `validate`, and `plan` delivers controlled Terraform deployments in both Internet-connected and internal networks.
