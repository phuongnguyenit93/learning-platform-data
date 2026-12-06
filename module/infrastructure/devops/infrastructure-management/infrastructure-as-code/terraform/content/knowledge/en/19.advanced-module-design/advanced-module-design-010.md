# Distributing Internal Modules with Clear Ownership and Quality Rules

## 1. Why is an internal module distribution process needed?

When multiple teams adopt Terraform, shared modules become a vital part of the infrastructure platform. A single networking, database, logging, or workload module may be called by many root modules and environments. If each team copies configurations on its own, those copies gradually diverge in security, tagging, provider constraints, naming conventions, and operational procedures.

Internal module distribution helps an organization maintain consistent deployment standards. Platform teams develop and release modules; application teams choose appropriate versions and consume them through a published interface.

A reliable distribution workflow must solve four problems simultaneously:

- **Trusted source:** users know which repository or registry and which version a module comes from.
- **Clear ownership:** a designated team is responsible for reviews, releases, support, and incident response.
- **Testable quality:** every change passes formatting, validation, testing, planning, and policy checks as appropriate.
- **Transparent lifecycle:** versions are managed, breaking changes are announced, and legacy versions have an end-of-support roadmap.

An internal module is not just a folder of HCL files. It is an engineering product with users, an interface, a release cadence, security policies, and operational responsibilities.

## 2. Distinguishing module sources from Terraform state storage

A module source specifies where Terraform fetches the module's configuration code. A state backend specifies where Terraform stores resource state for a run.

These two concepts relate during deployment workflows yet serve distinct purposes:

| Component | Role | Example |
|---|---|---|
| Module source | Supplies HCL code for root modules to call | Private Registry, Git repository, local path |
| Module version | Identifies which release of module code is used | `1.4.2`, Git tag `v1.4.2` |
| Root module | Entry point for a Terraform execution | Repository deploying the production environment |
| Backend | Stores state and supports locking per backend capabilities | S3, HCP Terraform, Azure Blob |
| Provider | Calls platform APIs to manage resources | AWS, Azure, Google Cloud providers |

A module distributed via a private registry still does not create its own backend. When called as a child module, it participates in the root module's state and dependency graph. If independent state is needed, you need a separate root module or Terraform run.

Do not use a module registry to solve state access control problems. Likewise, do not split state merely as a substitute for managing module sources and versions.

## 3. Choosing the right distribution channel

Terraform supports multiple module source types. For internal modules, two common approaches are a private registry and a Git repository.

| Criterion | Private Registry | Git repository |
|---|---|---|
| Reference method | Registry address and version | Git URL and ref |
| Module discovery | Browsable module catalog in the registry | Relies on repository catalog or internal docs |
| Version constraint | Supports the `version` argument on registry modules | Uses `ref` in the source URL |
| Access control | Scoped by organization, project, or registry token | Scoped by repository permissions and Git credentials |
| Metadata | Can publish providers, versions, and docs | Team maintains release notes and catalog manually |
| Best suited for | Multiple teams consuming modules by release version | Teams wanting direct repository control or building a lightweight workflow |

Local paths can be used during development or inside a monorepo:

~~~hcl
module "network" {
  source = "./modules/network"
}
~~~

Local paths are convenient during active development, yet do not provide an independent version release mechanism. Callers must have the module code at that exact path in the repository.

For organizations with many consuming teams, a private registry typically delivers clearer discovery and versioning. Git sources remain useful when modules live alongside deployment repositories or when teams run Git-native review/release pipelines.

Do not choose a channel purely for developer convenience. Weigh access permissions, auditability, versioning, reproducibility, and long-term operational cost.

## 4. Distributing via a private registry

A Private Registry for Terraform allows an organization to publish modules for other root modules to consume via structured source addresses.

A module in a private registry is commonly referenced as:

~~~hcl
module "network" {
  source  = "app.terraform.io/acme/network/aws"
  version = "1.4.2"

  name     = "application"
  vpc_cidr = "10.180.0.0/16"
}
~~~

The address above illustrates a Terraform Cloud/Enterprise hostname, organization, module name, and provider. The organization and module must exist in the corresponding registry, and the version must be a published release.

For self-hosted private registries or services implementing the Terraform Registry Protocol, hostnames and source address structures follow that registry's configuration.

A standard publish workflow includes:

1. Preparing a module repository with clear layout and documentation.
2. Creating a release tag according to version policy.
3. Registering or publishing the module in the private registry.
4. Allowing the registry to index metadata and source per platform mechanisms.
5. Users selecting a published version in their root modules.
6. CI/CD downloading the module and executing verification/deployment steps.

A private registry lets users see available versions, yet does not replace code review, testing, access controls, or release approvals.

## 5. Distributing via Git with pinned refs

Modules can be fetched directly from a Git repository:

~~~hcl
module "network" {
  source = "git::https://git.example.internal/platform/terraform-modules.git//modules/network?ref=v1.4.2"
}
~~~

The `//modules/network` suffix specifies a subdirectory inside the repository. `ref` selects the tag, branch, or commit Terraform checks out.

For reproducible deployments, use immutable release tags per policy or explicit commit SHAs. Avoid pointing production at moving development branches such as `main` or `develop`, since branch contents can shift between `init` runs.

Example using a commit SHA:

~~~hcl
module "network" {
  source = "git::https://git.example.internal/platform/terraform-modules.git//modules/network?ref=0123456789abcdef0123456789abcdef01234567"
}
~~~

When the `ref` changes, users must run `terraform init -upgrade` or an appropriate init workflow to download the updated source, then review module changes and run `plan`.

Git module sources are not locked inside `.terraform.lock.hcl` by the provider lock mechanism. Consequently, organizations must strictly govern refs, tags, commits, release notes, and tag write permissions.

## 6. Designing internal module repositories

A repository may house a single module or multiple related modules. Either way, its structure should let users quickly locate the module, documentation, examples, and release policy.

Example multi-module repository:

~~~text
terraform-modules/
├── modules/
│   ├── network/
│   │   ├── main.tf
│   │   ├── variables.tf
│   │   ├── outputs.tf
│   │   ├── versions.tf
│   │   └── README.md
│   ├── storage/
│   │   ├── main.tf
│   │   ├── variables.tf
│   │   ├── outputs.tf
│   │   └── README.md
│   └── application/
│       ├── main.tf
│       ├── variables.tf
│       ├── outputs.tf
│       └── README.md
├── examples/
│   ├── network-basic/
│   └── storage-encrypted/
├── tests/
├── CHANGELOG.md
├── CONTRIBUTING.md
└── README.md
~~~

This is a reference layout. Terraform does not mandate `examples`, `tests`, or `CHANGELOG.md`; they exist to support collaboration and releases.

In multi-module repositories, decide whether modules release independently. If each module follows its own cadence and versioning, define clear tag and release rules per module. If the entire repository releases as one product, clearly communicate that edits to one module share the repository version.

Avoid overcomplicating repository structure for a single small module. What matters is that users can easily locate sources, usage syntax, inputs/outputs, examples, and owners.

## 7. Assigning ownership for each module

Every internal module needs a designated team or owner responsible for it. Ownership must be clear enough that users know where to send questions, file bugs, or propose changes.

An ownership model may include:

| Role | Responsibility |
|---|---|
| Module owner | Decides direction, interface design, and support policy |
| Maintainer | Reviews PRs, triages issues, and preserves quality |
| Release manager | Prepares versions, changelogs, and releases |
| Security reviewer | Evaluates changes impacting permissions, secrets, or attack surface |
| Consumer team | Consumes the module, reports bugs, and tests upgrades |

One person may wear multiple hats on small teams. For critical modules, however, assign at least one backup so reviews and releases do not depend on a single individual.

Document ownership in the repository or internal catalog, including:

- Responsible team name.
- Contact channel or issue tracker.
- Scope of owned modules.
- SLAs or response expectations if defined by the organization.
- Release approvers.
- Escalation paths for security vulnerabilities or production incidents.

Avoid tying ownership exclusively to individual names when teams experience frequent turnover. Durable team names or roles preserve continuity when personnel change.

## 8. Using CODEOWNERS and branch protection

If repositories live on GitHub or a Git platform with equivalent features, use a `CODEOWNERS` file to assign reviewers or owners by path.

Example:

~~~text
/modules/network/      @platform-network
/modules/storage/      @platform-storage
/modules/application/  @platform-runtime
/examples/             @platform-infra
~~~

This illustrates GitHub `CODEOWNERS` syntax; syntax and behavior may differ on other Git platforms. Ensure team handles exist and have repository access.

`CODEOWNERS` merely maps paths to reviewers/owners. To turn ownership into real enforcement, combine it with branch protection or rulesets:

- Require pull requests instead of direct pushes to release branches.
- Require approval from code owners.
- Require mandatory CI checks to pass.
- Restrict force pushes and deletion of release tags/branches.
- Dismiss stale approvals when new commits arrive after review.
- Protect release environments and registry publish permissions.

Do not set up `CODEOWNERS` while allowing everyone to bypass reviews. Admin bypass privileges should be restricted and audited.

## 9. Defining module quality standards

Module quality goes beyond valid HCL. Modules must meet standards across interfaces, security, reusability, and operability.

**Configuration and compatibility**

- Declare `required_providers` with explicit source addresses and version constraints.
- Declare `required_version` aligned with features used.
- Give inputs clear types, descriptions, and validations where needed.
- Name outputs clearly and publish only necessary data.
- Avoid hardcoding regions, accounts, credentials, or environments when callers must decide them.

**Security**

- Never store secrets in source code, examples, test fixtures, or logs.
- Configure encryption, access controls, and network boundaries suited to the module's function.
- Never grant provider permissions beyond the module's needs.
- Avoid exporting unnecessary sensitive data.
- Carefully review changes to IAM, firewalls, public access, and encryption.

**Operability**

- Provide a minimal usage example.
- Document upgrade instructions and breaking changes.
- Provide outputs serving callers without forcing references to internal resources.
- Provide state migration guidance when refactoring addresses.
- Document owners and support channels.

**Testability**

- Formatting and validation pass.
- Suitable unit or module tests exist.
- Sandbox integration tests run when needed.
- Policy checks verify critical configurations.
- Plan reviews catch unintended replacements or deletions.

Standards should be published upfront so contributors know the acceptance bar before a module can be released.

## 10. Quality gates in pull requests

Every module change should pass purposeful quality gates. Reference pipeline:

~~~mermaid
flowchart TD
    A["Pull request"] --> B["Format check"]
    B --> C["Validate"]
    C --> D["Static analysis / security checks"]
    D --> E["Module tests"]
    E --> F["Example plan"]
    F --> G["Owner review"]
    G --> H{"All passed?"}
    H -->|No| I["Request changes"]
    H -->|Yes| J["Merge"]
    J --> K["Release pipeline"]
~~~

Steps may include:

1. **Format:** verify HCL formatting using `terraform fmt -check -recursive`.
2. **Init:** download provider/module dependencies per locks and test config.
3. **Validate:** verify syntax and structure using `terraform validate`.
4. **Static analysis:** verify configuration, security, and convention rules.
5. **Tests:** test inputs, outputs, and module behavior.
6. **Example plan:** generate plans in non-production environments to inspect resource changes.
7. **Owner review:** maintainers and code owners examine interface changes, security, and compatibility.
8. **Policy gate:** require additional approvals for sensitive changes.

Not every module needs a live cloud environment for every PR. Combine validation, mock/test frameworks, and sandbox integration according to risk. Modules managing IAM, public networking, or production databases require deeper checks than modules merely creating tags or simple resources.

## 11. Testing modules across multiple levels

Module testing should reflect how users actually invoke the module.

### Static checks

Basic commands:

~~~bash
terraform fmt -check -recursive
terraform init -backend=false
terraform validate
~~~

`-backend=false` works well in configuration check jobs that do not need backend connectivity. Ensure provider/module dependencies still initialize appropriately for the test environment.

Static analysis can catch risky settings such as open security groups, public buckets, or disabled encryption. Review findings in context, since not every rule applies identically to every module.

### Interface testing

Verify scenarios including:

- Minimal valid inputs.
- Optional inputs.
- Missing or wrongly typed inputs.
- Out-of-range values.
- Duplicate keys or invalid names.
- Output shapes and semantics.
- Proper handling of sensitive outputs.

### Behavioral testing

Use the Terraform test framework or a sandbox environment matching supported Terraform and provider versions. Verify resources are created accurately, dependencies wire properly, and input variations do not trigger unexpected operations.

For modules capable of replacing or deleting data, verify plans and safety guards before running integration tests. Never run routine automated tests against production accounts.

### Compatibility testing

When modules support multiple provider or Terraform versions, test across the published range. You need not run every permutation if cost is high; select a representative matrix and run full checks before major releases.

## 12. Managing versions with Semantic Versioning

Internal modules need clear versions so users can decide when to upgrade. A common convention is Semantic Versioning:

~~~text
MAJOR.MINOR.PATCH
~~~

- **MAJOR:** breaking changes—such as removing an input or altering an output so legacy callers break.
- **MINOR:** backward-compatible additions—such as adding optional inputs or new outputs.
- **PATCH:** bug fixes or small improvements that do not break caller interfaces.

Example:

| Version | Change |
|---|---|
| `1.2.0` | Released new subnet feature via optional input |
| `1.2.1` | Fixed tag bug without changing the interface |
| `2.0.0` | Changed required input structure and removed old output |

Semantic Versioning is an expectation-management convention. Teams must define what counts as a breaking change for modules, including default behavior changes that could force resource replacements.

Never reuse the same version number for different code. Release tags must be protected so they cannot be moved or overwritten after users depend on them.

## 13. Writing changelogs and announcing changes

Every release needs a changelog so consumers know what changed and what to do when upgrading.

A changelog entry can be divided into:

- **Added:** new inputs/outputs or capabilities.
- **Changed:** behavior or default updates.
- **Fixed:** bug fixes.
- **Deprecated:** elements slated for removal in a future release.
- **Breaking changes:** changes requiring caller updates or migration.

Example:

~~~markdown
## 2.0.0 - 2026-11-30

### Breaking changes
- Changed input `subnet_ids` into object `subnets`.
- Removed output `legacy_subnet_id`; use `private_subnet_ids`.

### Added
- Support mapping subnets by logical key.

### Migration
- Update module calls to match the new input schema.
- Review plans to confirm resource addresses did not shift unexpectedly.
~~~

Changelogs should not merely dump commit messages. They must explain impact on callers, especially when changes can cause Terraform to propose replacing or destroying resources.

For major changes, provide a dedicated migration guide and before/after examples. When state migration is needed, spell out `moved` blocks or required commands along with backup and review prerequisites.

## 14. Module release workflow

A release pipeline may execute:

1. Identify the merged commit approved by owners.
2. Verify final quality gates.
3. Confirm the new version complies with policy.
4. Update the changelog and documentation.
5. Create an immutable release tag per procedure.
6. Publish the module to the private registry or publish the Git tag.
7. Verify the registry displays the expected version and source.
8. Run a consumer smoke test against the newly released version.
9. Publish release notes and upgrade instructions.
10. Archive audit records of commit, tag, pipeline, and approvers.

Never publish from an unreviewed working tree or point tags at commits that bypassed CI. Release pipelines should run under an identity allowed to publish modules without holding default permissions to deploy to production.

With private registries, publishing may trigger via tags or UI/API actions depending on the platform. With Git sources, creating and protecting tags is a core part of releasing.

## 15. Pinning versions when consuming modules

Root modules should specify an exact version or a controlled version range. For registry modules:

~~~hcl
module "network" {
  source  = "app.terraform.io/acme/network/aws"
  version = "~> 1.4"

  name     = "application"
  vpc_cidr = "10.190.0.0/16"
}
~~~

The `~> 1.4` pessimistic constraint permits compatible versions, typically from `1.4.0` up to `< 2.0.0`. To pin an exact release, use `version = "1.4.2"`.

For Git sources, specify tags or commits in the `ref` query parameter. Do not pass a `version` argument to Git sources as though they were registry modules.

When upgrading:

1. Read the changelog and migration guide.
2. Confirm the version satisfies constraints.
3. Run `terraform init -upgrade` if needed to download the new version.
4. Review the downloaded module source.
5. Run `validate` and `plan`.
6. Inspect replacements/deletions, IAM/network changes, and outputs.
7. Apply according to the environment's approval process.

Module source and version are part of deployment configuration. Version updates can change dependency graphs and resource behavior, so review them like real infrastructure changes.

## 16. Managing breaking changes and deprecations

Not every feature can be added backward-compatibly. When breaking an interface is unavoidable, follow a clear roadmap:

1. Identify inputs/outputs or behaviors that will change.
2. Mark them deprecated if temporary compatibility can be maintained.
3. Announce the planned removal version.
4. Provide a replacement mechanism.
5. Write a migration guide and examples.
6. Release a major version when the change takes effect.
7. Support the older version during the announced window if feasible.

For instance, a module exposing a single `subnet_id` output later needs multi-subnet support. Add a new `subnet_ids` output, mark the old output deprecated in documentation, and remove it only in a major release after consumers have had time to upgrade.

For internal resource address changes, assess state migration. `moved` blocks help Terraform update addresses in state, yet do not replace checking real resources and plans.

Do not cut a major version merely for code cleanup without real breaking changes. Conversely, never cut a patch version when a default change could replace production resources.

## 17. Module supply chain security

Terraform modules can create IAM permissions, open network ports, provision buckets, databases, or alter critical infrastructure. Treat module sources as high-privilege deployment code.

Key safeguards:

- Restrict repository write permissions and release tag creation rights.
- Require code owner reviews.
- Protect release branches and tags.
- Use managed CI runners with scoped credentials.
- Audit provider dependencies and module sources.
- Pin Git sources to immutable refs or explicit commits.
- Scan repositories and artifacts for secrets.
- Evaluate configurations using appropriate policy/security scanners.
- Retain audit records linking commits, pipelines, and releases.
- Protect registry publish tokens and rotate them as needed.

Terraform's provider lock file `.terraform.lock.hcl` records provider selections and checksums; it does not lock module sources under the same provider lock mechanism. Consequently, governing module versions/refs and protecting release artifacts must be handled separately.

If your organization signs tags or generates provenance/attestations for releases, publish instructions for consumers to verify signatures and origin. Terraform does not automatically replace organizational artifact signature verification; this serves as an additional supply chain control layer.

## 18. Ownership rules for sensitive changes

Certain module edits carry higher risk than routine changes. Define extra review requirements for:

- IAM policies, role trust, and assume-role permissions.
- Security groups, network ACLs, routes, and public endpoints.
- Encryption, key management, and secret handling.
- Database deletion, backups, retention, and replication.
- Public bucket access or data deletion lifecycles.
- Lifecycle rules that block destroy or alter replacement order.
- Provider versions and module sources.
- State migrations or resource address changes.

For example, widening ingress from an internal CIDR to `0.0.0.0/0` should require security owner review. Changing database retention or deletion protection should require data/platform owner review.

Approval counts or reviewer groups can be tuned by risk level. Enforce these rules automatically via branch protection/policies where supported, rather than relying purely on documentation.

Avoid forcing every trivial edit through the same heavyweight approval chain. Focus extra scrutiny where blast radius is highest.

## 19. Supporting consumers and managing issues

Internal modules are only effective when users can locate documentation and get help.

A module catalog should provide:

- Module name and purpose.
- Source address.
- Current version and supported versions.
- Owner and contact channels.
- Links to README, examples, and changelog.
- Provider requirements.
- Permission prerequisites and environmental assumptions.
- Upgrade guides and deprecation notices.
- Support or maintenance status.

When triaging incoming issues, maintainers should classify them as:

- Module bug.
- Incorrect input or module call usage.
- Provider/Terraform version incompatibility.
- Consumer credential or backend issue.
- Provider or cloud platform behavior.
- Feature request or interface change.

Record the module version, Terraform version, provider version, and sanitized plan excerpts during investigation. Never ask consumers to send raw state files or saved plans over insecure channels because they may contain secrets.

For security incidents, follow a private reporting process, withholding public details until a fix and consumer guidance are ready.

## 20. Sunsetting a module

When a module is no longer suitable, follow a decommission plan rather than abruptly deleting its repository or registry entry.

A sunset workflow may include:

1. Identifying consumers still using the module and which versions.
2. Selecting a replacement module or migration path.
3. Announcing the deprecation window and end-of-support date.
4. Providing a migration guide.
5. Retaining source code and release metadata throughout the transition window.
6. Tracking consumer upgrades.
7. Revoking unused publish permissions and credentials.
8. Archiving required audits and documentation per organizational policy.

Deleting a version from a registry can prevent legacy root modules from re-initializing. Weigh deployment reproducibility and release retention policies carefully. If a critical vulnerability occurs, you may need to block a version or revoke access under emergency policy—communicate decisions clearly.

Never delete a module merely because it shows low recent activity if active systems still depend on it. Verify consumers before ending support.

## 21. Example contribution and release workflow

A network module change might flow through this process:

~~~mermaid
flowchart TD
    A["Contributor creates branch"] --> B["Edits module and examples"]
    B --> C["Opens pull request"]
    C --> D["Format / validate / tests"]
    D --> E["Security and policy checks"]
    E --> F["Code owner review"]
    F --> G{"Meets criteria?"}
    G -->|No| H["Fix and re-run checks"]
    H --> D
    G -->|Yes| I["Merge"]
    I --> J["Bump version and changelog"]
    J --> K["Publish private registry or Git tag"]
    K --> L["Consumer smoke test"]
    L --> M["Announce release"]
~~~

In this example:

- Contributors cannot bypass owner reviews themselves.
- CI checks validate configurations and examples.
- Security owners join reviews when changes have sensitive impact.
- The release pipeline tags the merged commit.
- Consumer smoke tests confirm the module downloads and works through its published interface.

Each step needs logs or audit trails sufficient to trace commit, version, reviewers, and the pipeline that produced the release.

## 22. Common module distribution mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using moving branches in production | Two `init` runs may fetch different code | Pin immutable tags or commits |
| No clear owner | PRs and incidents lack accountability | Document ownership and `CODEOWNERS` |
| Publishing before testing | Broken modules impact many consumers | Enforce quality gates before release |
| Reusing an already published version | Consumers cannot tell the source changed | Never move tags; release a new version |
| Minimal or vague README | Users misunderstand inputs/outputs | Document examples, defaults, requirements, and migrations |
| Changelog omits breaking changes | Consumer upgrades trigger replacements or errors | Highlight impact and provide migration steps |
| Confusing provider lock files with module locks | Module sources are not pinned as assumed | Manage registry versions or Git refs separately |
| Overly broad publish credentials | Leaked token compromises multiple modules | Use scoped, short-lived tokens with auditing |
| Skipping consumer checks | Release downloads yet interface fails in practice | Add smoke tests with sample root modules |
| Deleting legacy modules too soon | Legacy root modules fail to `init` | Provide deprecation and migration windows |

## 23. Internal module release checklist

**Ownership and governance**

- Module owner and maintainers are published.
- `CODEOWNERS` or equivalent review enforcement exists.
- Branch and tag protections are enabled.
- Review rules exist for sensitive changes.
- Issue tracking and escalation channels exist.

**Quality**

- HCL is formatted and validated.
- Inputs/outputs include proper types, descriptions, and validations.
- Examples and tests exist.
- Risk-appropriate static/security/policy checks pass.
- Consumer smoke tests pass for major releases.

**Versioning and distribution**

- Source address is clearly published.
- Versioning follows policy.
- Tags/releases are never overwritten.
- Changelog and migration guides are complete.
- Private registry or Git access permissions are verified.
- Consumers know which versions are supported.

**Security and operations**

- Zero secrets exist in sources or artifacts.
- Publish tokens follow least privilege.
- Provider/module dependencies are reviewed.
- Audit trail exists for releases.
- Vulnerability handling process exists.
- Deprecation and decommission plans exist.

## 24. Key takeaways

Internal module distribution requires trusted sources, reproducible versions, clear ownership, and pre-release quality gates. Private registries simplify versioned module publishing; Git sources fit teams managing repositories directly, provided immutable refs are pinned. Module sources are not locked by `.terraform.lock.hcl` like providers, so versions and refs require separate governance.

Publish module owners, enforce `CODEOWNERS` and branch protections, verify formatting/validation/tests/security/plans, maintain changelogs and migration guides, and release strictly from reviewed commits. For modules shared across teams, track consumers, support upgrades, and run phased deprecations. These practices turn raw HCL modules into platform products with reliable quality, clear ownership, and transparent lifecycles.
