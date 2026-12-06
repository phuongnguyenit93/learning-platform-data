# Using plugin caches and stable dependency sources in CI

Terraform must download provider plugins and often module sources before running plan or apply. In CI, re-downloading the same providers in every job slows down pipelines, creates network dependencies, and risks failures when registries or mirrors are temporarily unavailable. A plugin cache reuses downloaded provider packages, while a dependency lock file and pinned module sources ensure runs use the exact reviewed versions.

Caching is strictly a performance optimization. It is not a source of truth for versions, does not replace checksum verification, and does not guarantee reproducible builds. Stability comes from declaring provider sources/versions, committing `.terraform.lock.hcl`, pinning module versions or Git commit references, controlling registries/mirrors, and running `terraform init` in the right mode in CI.

After this lesson, learners can:

- Explain the roles of the provider plugin cache and the dependency lock file.
- Configure the plugin cache in Terraform CLI and CI runners.
- Design cache keys around platform, architecture, Terraform/provider versions, and the lock file.
- Avoid concurrent writes to a shared cache across multiple Terraform processes.
- Declare explicit provider sources and version constraints.
- Generate, review, and use `.terraform.lock.hcl` in CI.
- Distinguish the provider lock file from module version pins.
- Pin module registry versions or Git commit SHAs.
- Use internal provider registry mirrors and control installation sources.
- Separate routine pipelines from dependency upgrade workflows.
- Handle cache misses, checksum mismatches, and unstable dependency sources.

## 1. Why does CI need caching and stable dependencies?

A Terraform root module can depend on multiple providers and modules. Every time a new runner spins up, Terraform may have to re-download provider packages, verify checksums, fetch modules, and initialize the backend. When multiple workspaces share the same provider versions, repeated downloads can consume a substantial portion of pipeline runtime.

Two goals must be addressed:

- **Performance:** avoid re-downloading unchanged provider packages across runs.
- **Reproducibility:** ensure the same source configuration resolves the same dependency versions from trusted sources.

These goals are related but not interchangeable. Caching reduces init duration, whereas lock files and version pins control version selection. If the cache is cleared, Terraform must still install the exact providers specified by the lock file. If the cache holds stale data, Terraform must never use it to bypass source and checksum verification.

### Four layers to distinguish

| Component | Role | Source of truth for versions? |
| --- | --- | --- |
| `required_providers` | Declares provider source addresses and version constraints. | Sets allowed version range. |
| `.terraform.lock.hcl` | Records selected provider versions and package checksums. | Yes, for the root module's provider selections. |
| Module version/source pin | Locks module registry version, Git revision, or source reference. | Yes, for module dependencies. |
| Plugin cache | Stores downloaded provider packages for reuse. | No. |

The Terraform dependency lock file locks provider dependencies, not module versions. Module sources must be pinned separately in `module` blocks or through source management workflows.

## 2. What is a Terraform provider plugin?

Terraform Core uses provider plugins to communicate with target platform or service APIs. For instance, AWS, Azure, Google Cloud, Kubernetes, and SaaS services each have dedicated providers.

Provider plugins are identified by a source address, typically formatted as:

```text
registry.terraform.io/hashicorp/aws
registry.terraform.io/hashicorp/kubernetes
registry.terraform.io/hashicorp/random
```

A source address includes the registry hostname, namespace, and provider type. Do not rely on short provider names when sources must be unambiguously specified.

Provider declaration:

```hcl
terraform {
  required_version = ">= 1.6.0, < 2.0.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.80"
    }
  }
}

provider "aws" {
  region = var.aws_region
}
```

Version constraints define which versions are acceptable. `~> 5.80` allows compatible versions within the 5.x branch per pessimistic constraint rules; the exact selected version is recorded in `.terraform.lock.hcl`.

### Constraints are not locks

With only a constraint, two init runs at different times can select different versions if a new matching release is published to the registry. Once a lock file is generated and committed, Terraform preserves that provider selection on routine init runs.

In CI, you need both sensible constraints and a reviewed lock file. Constraints prevent out-of-range versions; the lock file preserves exact selections.

## 3. How does the plugin cache work?

Terraform CLI can store downloaded provider packages in a cache directory. When a subsequent `terraform init` needs the exact matching provider version and package, Terraform can reuse the cached copy instead of downloading again from a registry or mirror.

The cache is typically placed in a location shared across working directories on the same runner, such as:

```text
~/.terraform.d/plugin-cache/
```

The cache stores packages by provider source, version, and platform. A Linux `amd64` runner cannot use a binary package built for macOS or Windows; CPU architecture must also match.

### Cache misses are normal behavior

If a provider package is absent from the cache, Terraform fetches it from the configured installation source. If the cache is purged, init still succeeds as long as the registry/mirror is reachable. Therefore, the cache should never be the sole repository for provider packages or a hard prerequisite for deployment.

### Caching does not replace checksum verification

Terraform uses checksums in the dependency lock file to verify provider packages. A corrupted cached package or one failing checksum verification must never be trusted merely because it sits in the cache directory. Keep `.terraform.lock.hcl`, audit lock file diffs, and rely on trusted package sources.

## 4. Configuring the plugin cache in Terraform CLI

The plugin cache is configured in the CLI configuration file, usually `~/.terraformrc` on Unix-like systems or `%APPDATA%\\terraform.rc` on Windows. You can specify an alternate path via `TF_CLI_CONFIG_FILE`.

Example configuration:

```hcl
plugin_cache_dir = "$HOME/.terraform.d/plugin-cache"
```

On Windows, use an appropriate path on the runner profile:

```hcl
plugin_cache_dir = "C:/terraform/plugin-cache"
```

The cache directory must exist before Terraform uses it. Never set the plugin cache to the working directory's own provider installation directory, such as `.terraform/providers`.

Some environments configure the cache path via the `TF_PLUGIN_CACHE_DIR` environment variable. If using environment variables, verify your Terraform version and how runners pass variables so CLI configuration stays consistent between local setups and CI.

### Creating the cache directory in CI

Shell example on Linux:

```bash
mkdir -p "$HOME/.terraform.d/plugin-cache"
```

Then create or supply the CLI config file for the job:

```hcl
plugin_cache_dir = "$HOME/.terraform.d/plugin-cache"
```

Ensure `$HOME` is expanded by the shell when generating the file or use an absolute fixed path on the runner. Do not write a literal `$HOME` into the config file if Terraform does not expand variables in that configuration context.

### Never commit the cache to Git

Provider binaries are downloaded artifacts, not module source code. Do not commit the plugin cache or `.terraform/` to the repository. Commit `.terraform.lock.hcl` to record provider selections and checksums; manage the cache separately on runners or via CI cache services.

## 5. Cache keys for CI runners

Cache keys must distinguish every factor affecting provider packages:

- Operating system.
- CPU architecture.
- Terraform CLI version or compatibility policy.
- Contents of `.terraform.lock.hcl`.
- Provider installation configuration if mirror/source strategies change.

Conceptual cache key example:

```text
terraform-plugin-cache-
  linux-
  amd64-
  terraform-1.9-
  lock-<hash-of-.terraform.lock.hcl>
```

Never share a single cache key across different OSes/architectures. Even if a cache holds packages for multiple provider versions, hashing the lock file ensures runners restore caches tailored to the committed dependency set.

### Cache keys and fallback keys

CI cache services commonly support exact keys and restore prefixes. You can match an exact key based on the lock file hash and fall back to a cache sharing the same platform and Terraform compatibility. Even on fallback hits, Terraform still enforces versions and checksums from the lock file; the cache only provides candidate packages.

Avoid falling back to caches that mix platforms or provider sources. An outdated cache must never alter dependency selection.

### Cache `.terraform` or the plugin cache?

Prefer caching the explicitly configured plugin directory. The `.terraform` directory inside a working directory can hold backend metadata, module checkouts, provider symlinks, and workspace/path-specific state. Restoring an entire `.terraform` folder across projects or branches can cause errors due to differing structures and backends.

If you intentionally cache `.terraform` for a specific reason, key it strictly by working directory, backend, platform, Terraform version, and lock file, and verify you are not restoring sensitive data or mismatched workspace metadata. For most pipelines, caching the plugin directory offers cleaner boundaries.

## 6. Concurrency safety when multiple jobs use the cache

Do not assume every version or setup of the plugin cache is safe for concurrent writes from multiple Terraform processes. Two jobs could download or write the same provider package simultaneously.

Safer options:

- Restore a separate cache copy per job, then save updates after the job finishes.
- Use isolated cache directories per job or runner.
- Serialize jobs if they must write to a shared cache directory.
- Use a managed filesystem/network mirror to distribute provider packages.
- Prevent untrusted runners from writing into caches used by production jobs.

### Separating cache read and write permissions

A cache shared between pull-request pipelines and production pipelines can become an injection vector for untrusted artifacts into deploy environments if read/write controls are lax. Treat caches as artifacts with provenance: define who can write, who can read, which lock file produced the cache, and how checksums are verified.

Never store cloud credentials, API tokens, backend secrets, or state in a cache. The plugin cache should contain only provider packages.

## 7. Dependency lock file `.terraform.lock.hcl`

Terraform generates `.terraform.lock.hcl` to record selected provider versions and package checksums. Commit this file alongside the root module so every developer and CI runner uses identical selections.

Abbreviated example:

```hcl
provider "registry.terraform.io/hashicorp/aws" {
  version     = "5.80.0"
  constraints = "~> 5.80"
  hashes = [
    "h1:exampleHashForIllustrationOnly=",
    "zh:examplePackageHashForIllustrationOnly",
  ]
}
```

These hashes are placeholders for illustration only; do not use them in real projects. Actual lock files are populated by Terraform with real checksums.

### What does the lock file protect?

- Provider source addresses are unambiguously identified.
- Selected provider versions are recorded.
- Version constraints at selection time are stored per entry.
- Package checksums verify provider contents.
- Subsequent init runs reuse the exact same provider selections.

The lock file does not store provider binaries, module source versions, or replace `required_providers`. It is metadata Terraform uses to select and verify provider packages.

### Committing the lock file

Normally, `.terraform.lock.hcl` should be committed in the same repository as the root module. When the file changes, reviewers can inspect provider version or checksum diffs and require justification for upgrades.

Never delete the lock file on every CI run. Deleting it forces Terraform to re-resolve provider versions and can introduce unintended dependency changes.

## 8. Running init in readonly lockfile mode

In routine CI runs, use `-lockfile=readonly` so Terraform refuses to silently modify the lock file if dependency selections no longer match.

```bash
terraform init -input=false -lockfile=readonly
```

If the lock file is missing a provider or checksum needed for the current platform, init fails. That signals the need to update the lock file in a dedicated workflow, review it, and commit the change before CI deploys.

Never work around this failure by making CI automatically run `terraform init -upgrade` on every build. Doing so allows the same commit to resolve different provider versions over time.

### When to use `-upgrade`?

Use `terraform init -upgrade` in an intentional dependency upgrade workflow when the team wants Terraform to resolve the latest versions allowed by constraints. Afterward:

1. Review provider version changes.
2. Run format/validate/tests.
3. Review plan and behavioral changes.
4. Update the lock file.
5. Commit changes once approved.

Never combine `-upgrade` with routine production pipelines when the requirement is deploying already-reviewed dependencies.

## 9. Adding checksums for multiple platforms

The lock file may need checksums for multiple operating systems and architectures if the same root module is run across different environments.

Example generating lock file hashes for multiple platforms:

```bash
terraform providers lock \
  -platform=linux_amd64 \
  -platform=darwin_arm64 \
  -platform=windows_amd64
```

This command fetches and records package checksums for each specified platform. Run it in a dependency maintenance workflow against a trusted registry, then review and commit the lock file.

### Why is platform coverage needed?

A developer on macOS ARM requires a different binary package than a Linux AMD64 CI runner. If the lock file only contains checksums for one platform, running init on another platform may fail verification or require fetching additional checksums.

Never manually copy checksums across platforms. Each platform/package needs checksums fetched and verified by Terraform from an approved source.

## 10. Provider version constraints and upgrade policies

Provider constraints should balance stability with receiving patches. Overly broad constraints risk major breaking changes; overly narrow constraints can block needed fixes.

Example:

```hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.80"
    }

    kubernetes = {
      source  = "hashicorp/kubernetes"
      version = "~> 2.35"
    }
  }
}
```

The `~> 5.80` constraint permits compatible minor/patch updates in the 5.x series from 5.80 upward per Terraform rules. The lock file pins the exact selected version for the root module. During upgrades, treat constraint and lock file edits as reviewed engineering changes.

### Pin exact versions or use ranges?

- Ranges in `required_providers` express the compatibility span a module accepts.
- The lock file records the specific selected version.
- Organizational policies may mandate exact constraints in critical modules, yet root modules still require lock files.
- Never use constraints as a substitute for compatibility testing.

## 11. Module dependencies are not locked by `.terraform.lock.hcl`

The Terraform dependency lock file only locks provider dependencies. Module sources must be pinned separately.

### Modules from Terraform Registry

Declare an explicit version:

```hcl
module "network" {
  source  = "terraform-aws-modules/vpc/aws"
  version = "5.21.0"

  name = var.network_name
  cidr = var.vpc_cidr
}
```

Pinning versions ensures the same configuration does not pull in unexpected new module releases. Pick versions that have been reviewed and tested for provider compatibility.

### Modules from Git

A Git branch like `main` or a mutable tag can be moved or overwritten. For exact pinning, use a commit SHA:

```hcl
module "application" {
  source = "git::https://github.com/example-org/terraform-modules.git//modules/application?ref=4d2f8a7c9b1e6f305d4a8c2e7f90123456789abc"

  environment = var.environment
}
```

The commit SHA shown is a placeholder. In real repositories, use a reviewed commit present in the source repository.

### Modules from Git tags

Tags are readable and convey release intent, but Git allows tags to be moved unless protected by repository policies. Where strict immutability is required, pin commit SHAs or use published registry versions governed by policy.

### Local modules

Relative paths like `./modules/network` load modules from the local checkout. CI must check out all referenced directories and must not delete local modules before init/plan finishes.

## 12. Pinning Terraform CLI and provider platforms

The provider lock file does not lock the Terraform CLI binary. Declare `required_version` and pin the Terraform CLI version in CI tool setup.

Example:

```hcl
terraform {
  required_version = "~> 1.9.0"
}
```

CI runners should install a specific Terraform version satisfying the constraint and use it consistently across plan and apply. Do not let one job grab `latest` while another uses an older version.

Beyond the Terraform CLI, also manage:

- Runner images and OS packages.
- CPU architecture.
- Provider installation configuration.
- Git clients and credential helpers for module sources.
- CA certificates and proxy configurations.
- External tools invoked by the pipeline.

A pipeline that pins providers without pinning the Terraform CLI or runner image can still drift in behavior over time.

## 13. Using provider registry mirrors

In enterprise or network-restricted CI environments, an internal provider mirror can distribute provider packages. Mirrors control download sources, reduce reliance on public registries, and support runners without direct Internet access.

Example CLI configuration using a filesystem mirror:

```hcl
provider_installation {
  filesystem_mirror {
    path    = "/opt/terraform/provider-mirror"
    include = ["registry.terraform.io/hashicorp/*"]
  }

  direct {
    exclude = ["registry.terraform.io/hashicorp/*"]
  }
}
```

This configuration is illustrative. A filesystem mirror must follow the expected package layout and be synced via a trusted process. `direct` permits Terraform to install non-excluded providers from upstream registries; production configs must explicitly specify which providers may come from which sources.

### Network mirrors

A `network_mirror` can point to a mirror service implementing the Terraform provider network mirror protocol. Endpoints must be protected by TLS, authentication/network controls, and governed package update workflows.

### Do not use mirrors to ignore provenance

Mirrors are distribution mechanisms, not proof of package safety. Control who can publish packages, how checksums are verified, how versions sync, and how mirror changes are audited.

## 14. Controlled provider installation source configuration

`provider_installation` in the CLI config controls where and in what order Terraform searches for provider packages. This is essential when combining private registries, filesystem mirrors, or network mirrors.

Private provider example:

```hcl
provider_installation {
  filesystem_mirror {
    path    = "/srv/terraform/provider-mirror"
    include = ["registry.terraform.io/hashicorp/*", "terraform.example.com/*/*"]
  }

  direct {
    exclude = ["terraform.example.com/*/*"]
  }
}
```

For private registries, specify exact hostnames, namespaces, and provider types. Avoid overly broad include/exclude patterns that could resolve a similarly named provider from an unintended source.

### Development overrides

`dev_overrides` can assist local provider development, but must never be enabled in production CI. It alters provider resolution outside the lock file and standard installation path. Keep it strictly in personal dev CLI configs, never on deploy runners.

## 15. Combining cache and mirror in CI

A pipeline can combine caching and mirrors:

1. The runner initializes the CLI config with the plugin cache directory.
2. CI restores the cache keyed by OS, architecture, and lock file hash.
3. Terraform init reads `required_providers` and `.terraform.lock.hcl`.
4. Terraform checks cache/mirror/registry per `provider_installation` rules.
5. Required packages undergo checksum verification.
6. The cache is saved after a successful job if policy permits.

```mermaid
flowchart TD
    A[CI runner starts] --> B[Restore plugin cache by platform and lock hash]
    B --> C[Read required_providers]
    C --> D[Read .terraform.lock.hcl]
    D --> E{Provider package in cache?}
    E -- Yes --> F[Verify package checksum]
    E -- No --> G[Install from approved mirror/registry]
    G --> F
    F --> H[terraform init completes]
    H --> I[Plan and tests]
    I --> J[Save cache after successful job]
```

Caches must never alter provider selection. When the lock file changes, a new cache key isolates the updated dependency set; if packages are missing, Terraform fetches them from configured sources.

## 16. Sample CI pipeline with plugin cache

Generic CI YAML example:

```yaml
steps:
  - name: Checkout
    uses: actions/checkout@v4

  - name: Create Terraform plugin cache
    run: mkdir -p "$HOME/.terraform.d/plugin-cache"

  - name: Configure Terraform CLI
    run: |
      cat > "$HOME/.terraformrc" <<'EOF'
      plugin_cache_dir = "$HOME/.terraform.d/plugin-cache"
      EOF

  - name: Restore plugin cache
    uses: actions/cache@v4
    with:
      path: ~/.terraform.d/plugin-cache
      key: terraform-plugin-cache-linux-amd64-${{ hashFiles('**/.terraform.lock.hcl') }}

  - name: Setup Terraform
    uses: hashicorp/setup-terraform@v3
    with:
      terraform_version: 1.9.8

  - name: Terraform init
    run: terraform init -input=false -lockfile=readonly

  - name: Terraform validate
    run: terraform validate

  - name: Terraform plan
    run: terraform plan -input=false
```

This is an illustrative skeleton; pin action versions to commit SHAs per your organization's supply chain policy. Adjust cache keys for runner OS/architecture, Terraform compatibility, and the actual root module lock files. If a job manages multiple root modules, do not assume a single lock file represents the entire dependency set.

### Practical pipeline adjustments

- Switch to the right working directory before running init/validate/plan.
- Save caches only after init succeeds.
- If a CI cache action auto-saves at job end, understand its behavior on failed jobs.
- Avoid multiple jobs writing concurrently to a single plugin cache directory.
- Pin CI actions by commit SHA.
- Ensure the CLI config file exists prior to `terraform init`.
- Never print tokens or provider credentials in logs.
- Run `terraform init -lockfile=readonly` in routine deploy pipelines.

## 17. Monorepos and multiple root modules

A monorepo may host multiple root modules, each maintaining its own `.terraform.lock.hcl` because provider requirements and selections can differ.

Example:

```text
infrastructure/
├── environments/
│   ├── dev/network/
│   │   ├── main.tf
│   │   └── .terraform.lock.hcl
│   ├── staging/network/
│   │   ├── main.tf
│   │   └── .terraform.lock.hcl
│   └── production/network/
│       ├── main.tf
│       └── .terraform.lock.hcl
└── modules/
    ├── network/
    └── compute/
```

Cached plugin packages can be shared across root modules if platform and security policies allow; however, lock files and module source pins remain managed per root module.

Cache keys can target the lock file of the active root module. Hashing all lock files across the entire repository in one key is simpler, but changing one environment invalidates caches for every other environment. Balance key granularity against cache efficiency.

## 18. Private module registries and stable Git sources

Module sources must be trusted and version-pinned. With private module registries, use managed version releases and grant access only to runners that require them.

Example:

```hcl
module "compute" {
  source  = "app.terraform.io/example-org/compute/aws"
  version = "2.4.1"

  environment = var.environment
}
```

For Git sources, use commit SHAs or immutable refs per policy. Avoid mutable branches for production if strict reproducibility is required.

### Git credentials

Private Git modules may require credentials to clone. Use credential helpers, read-scoped CI tokens, or appropriate workload identity mechanisms. Never embed tokens directly in HCL source URLs, as URLs can leak into logs, process arguments, or repository history.

### Transitive module dependencies

A module can invoke child modules. For stable builds, review source pins across the entire dependency graph, not just the root module. When upgrading a module, check child modules and their provider constraints as well.

## 19. Do not confuse caching with vendoring

Caching stores downloaded provider packages on runners or cache services for speed. Vendoring or internal mirrors aim to control dependency distribution and support restricted-network environments.

| Approach | Purpose | Lifecycle |
| --- | --- | --- |
| Plugin cache | Speed up init by reusing packages. | Disposable at any time; Terraform re-downloads as needed. |
| Filesystem/network mirror | Serve provider packages from a governed source. | Requires publishing, retention, and audit workflows. |
| Provider lock file | Lock selected versions/checksums. | Committed with root module and updated via review. |
| Module version pin | Select a specific module release/revision. | Updated via source configuration and review. |

Do not check provider binaries into repositories just to fix cache misses if the organization already runs mirrors or caches. If internal dependency storage is mandated for supply chain reasons, use a governed artifact repository workflow.

## 20. Separate dependency upgrade workflows

Routine deploy CI should honor the existing lock file. Provider/module upgrades should happen in an intentional workflow.

An upgrade workflow:

1. Identify the provider/module to upgrade and the reason.
2. Check release notes, compatibility, and security advisories.
3. Update version constraints or module version pins.
4. Run `terraform init -upgrade` in a dedicated branch.
5. Run `terraform providers lock` for supported platforms if needed.
6. Review `.terraform.lock.hcl` diffs and module source changes.
7. Run fmt, validate, tests, and plan.
8. Check for breaking changes, deprecations, and replacement behavior.
9. Apply in test/staging environments.
10. Promote the verified dependency set to production.

### Why not upgrade on every build?

If CI upgrades providers against the registry on every run, the same commit can generate different plans at different times. This undermines reproducibility and makes it hard for reviewers to tell whether changes come from HCL edits or dependency drift.

## 21. Protecting the supply chain of provider packages

Provider plugins are executable code running during Terraform execution. Thus, package sources and integrity are part of supply chain security.

Safeguards:

- Use explicit source addresses in `required_providers`.
- Keep lock files and review checksum diffs.
- Use organization-approved registries/mirrors.
- Restrict who can publish internal providers.
- Protect credentials accessing private registries.
- Never use development overrides in production CI.
- Pin Terraform CLI and runner images.
- Scan/verify artifacts per organizational policy.
- Record provider sources, versions, and runner identities in build evidence.

Checksums detect packages that do not match the lock file; they do not substitute for verifying that the original provider source is trustworthy. When creating a lock file initially, review sources and checksums in a trusted environment.

## 22. Handling cache misses and checksum mismatches

### Cache misses

Cache misses are generally not correctness errors. Terraform fetches providers from the configured mirror/registry. Check:

- Does the cache key match the platform and lock file?
- Does the cache path match the CLI config?
- Does the directory exist and is it writable by the runner?
- Is the registry/mirror reachable?
- Was the cache saved after a prior successful init?

If cache misses persist while init succeeds, dependency correctness is intact; tune keys/paths to improve performance.

### Checksum mismatches

A checksum mismatch is an integrity failure, not merely a cache miss. Never bypass verification or delete the lock file just to turn a pipeline green.

Investigate:

1. Are the provider source and version correct?
2. Did the package come from an approved registry/mirror?
3. Was the mirror updated or synced improperly?
4. Was the cached package corrupted or tampered with?
5. Was the lock file modified outside the review process?
6. Is the runner using a different platform lacking recorded checksums?

Once the root cause is confirmed, update checksums through a trusted workflow and review the diff. If package tampering is suspected, halt deployments and follow incident response procedures.

## 23. Common configuration mistakes

| Symptom | Possible cause | Fix |
| --- | --- | --- |
| Cache is not used | CLI config not loaded or wrong path. | Check `TF_CLI_CONFIG_FILE`, `plugin_cache_dir`, and directory existence. |
| Terraform init still downloads providers | Cache miss, platform mismatch, or different provider version. | Inspect cache key, lock file, and OS/architecture. |
| Two jobs fail writing cache concurrently | Shared cache lacks concurrent write safety. | Isolate caches per job or serialize writers. |
| CI silently changes provider versions | Running `init -upgrade` or lock file not committed. | Commit lock file and use `-lockfile=readonly` in deploy CI. |
| Works locally, fails in CI | Lock file lacks checksums for CI platform. | Add platform checksums via `terraform providers lock`. |
| Module changes despite unchanged root HCL | Module source uses mutable branch/tag or unpinned version. | Pin registry version or Git commit SHA. |
| Private module checkout fails | Wrong credential scope, host, or credential helper. | Use read-only token and secure Git credential config. |
| Mirror cannot find provider | Wrong layout, include/exclude rules, or package sync. | Verify provider address and mirror protocol/layout. |
| Provider package rejected | Checksum mismatches lock file. | Investigate source/cache/mirror; never disable checksum checks. |
| Cache loads wrong binary | Cache key omits OS/architecture. | Include platform in key and segregate caches. |
| Pipeline restores wrong workspace `.terraform` | Overbroad cache capturing workspace/backend metadata. | Cache only the plugin directory; do not blindly restore `.terraform`. |
| Production plan differs from staging | Divergent Terraform/provider/module versions or variables. | Standardize dependency locks/pins and document environment inputs. |

## 24. Workflow for standardizing root module dependencies

1. **Declare Terraform version:** set `required_version` and pin CLI version in CI.
2. **Declare provider sources:** use full source addresses and sensible version constraints.
3. **Generate lock file:** run init in a trusted environment and commit `.terraform.lock.hcl`.
4. **Add platform hashes:** include checksums for all OS/architectures used by the team and CI.
5. **Pin module sources:** registry versions, Git commit SHAs, or governed local paths.
6. **Configure registry/mirror:** specify permitted sources and credentials.
7. **Configure plugin cache:** pick a dedicated path, create the directory, and design cache keys.
8. **Control concurrency:** avoid unsafe concurrent writers to shared caches.
9. **Run CI readonly:** `terraform init -input=false -lockfile=readonly`.
10. **Review dependency diffs:** route provider/module changes through a dedicated upgrade workflow.
11. **Store build evidence:** Terraform version, platform, provider selections, and source references.
12. **Audit periodically:** cache retention, mirror contents, token permissions, and security advisories.

## 25. Review checklist

**Provider dependencies**

- Are provider source addresses explicitly declared?
- Are version constraints sensibly bounded?
- Is `.terraform.lock.hcl` committed?
- Does the lock file include checksums for all target platforms?
- Does CI run `-lockfile=readonly`?
- Is `-upgrade` restricted to a dedicated workflow?

**Module dependencies**

- Do registry modules specify exact versions?
- Do Git modules pin commit SHAs or immutable refs?
- Has the transitive module dependency graph been reviewed?
- Are private source credentials read-scoped and kept out of logs?

**Plugin cache**

- Is the CLI config loaded properly?
- Does the cache directory exist and stay separate from `.terraform/providers`?
- Does the cache key include OS, architecture, and lock file hash?
- Are unsafe concurrent writes avoided?
- Is the cache free of secrets, state, and untrusted artifacts?
- Can cache misses fall back cleanly to the mirror/registry?

**Supply chain and reproducibility**

- Are Terraform CLI and runner images pinned?
- Do provider mirrors/registries have clear owners and auditing?
- Do checksum mismatches halt pipelines for investigation?
- Are provider/module upgrades and breaking changes reviewed?
- Are dependency versions and build evidence saved per run?

## Conclusion

A plugin cache cuts provider download time in Terraform CI, yet caching remains a disposable, regenerable optimization. Build stability comes from explicit provider sources/version constraints, a committed and verified `.terraform.lock.hcl`, individually pinned module sources, controlled Terraform CLI/runners, and trusted registries/mirrors. Run `terraform init -lockfile=readonly` in routine deploy pipelines, and handle dependency upgrades in separate tested and reviewed workflows. Key caches by platform and lock file, prevent concurrent writes to shared caches, and keep secrets out of caches. Managing these layers consistently makes CI initialization faster while keeping dependency sets auditable and reproducible.
