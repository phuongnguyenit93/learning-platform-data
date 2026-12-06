# Pinning Git module sources with appropriate tags or commits

Terraform can download modules directly from a Git repository. This approach is convenient when teams want to reuse modules across multiple repositories or release modules via Git workflows. However, deployment outcomes depend on the chosen Git ref. If you use a moving branch like `main`, the same Terraform configuration can download different source code at two different points in time.

For plans and applies to be reviewable, reproducible, and auditable, Git modules should be pinned using a protected release tag or a specific commit SHA. Within the **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM** module, this lesson explains Git source syntax, ref selection, trade-offs between tags and commits, module update workflows, and secure authentication for private repositories.

## Objectives

After this lesson, learners can:

- Declare Git modules using `git::` and the `ref` parameter.
- Distinguish branches, tags, and commit SHAs.
- Choose tags or commits suited to each environment's reproducibility needs.
- Understand risks when tags or branches move.
- Use Git sources with subdirectories and shallow clones properly.
- Perform reviewed module updates with `terraform init` and `terraform init -upgrade`.
- Authenticate private Git repositories without embedding secrets in source URLs.
- Verify module provenance, checksums/signatures, and release history.

## 1. Why pin a Git ref?

A Git repository can continue changing after a module is referenced. If the module source points to the `main` branch, that branch can receive new commits without any change to the root module's `.tf` files.

Example:

```hcl
module "network" {
  source = "git::https://github.com/example-org/terraform-modules.git//modules/network?ref=main"
}
```

On the first initialization, `main` might point to commit `A`. A week later, the branch might point to commit `B`. Two module installations from the exact same line of configuration can use two different versions of the content.

This creates risks:

- A new run can alter resources without reviewers seeing a module diff in the application repository.
- Two pipelines running at different times can build plans from different module contents.
- It becomes hard to identify which commit caused a production change.
- Rollback becomes difficult if the branch has moved forward or been force-pushed.
- Issues in a new module change can spread across multiple root modules referencing the same branch.

Pinning a Git ref clearly identifies the exact module contents a deployment will use. For production, prefer protected release tags or reviewed full commit SHAs.

## 2. Terraform Git source syntax

Terraform recognizes Git sources via the `git::` prefix. General structure:

```text
git::<git-url>//<module-subdirectory>?ref=<git-ref>
```

Example:

```hcl
module "network" {
  source = "git::https://github.com/example-org/terraform-modules.git//modules/network?ref=v1.4.2"

  name       = "orders-prod"
  cidr_block = "10.40.0.0/16"
}
```

Components:

- `git::`: instructs Terraform to use Git to download the source.
- Repository URL: Git repository address, such as GitHub, GitLab, or an internal Git server.
- `//modules/network`: subdirectory path inside the repository.
- `?ref=v1.4.2`: selects the Git ref named `v1.4.2`, typically a release tag.

If the module lives at the repository root, omit the `//<module-subdirectory>` part:

```hcl
module "shared" {
  source = "git::https://github.com/example-org/terraform-shared.git?ref=v2.1.0"
}
```

When using a subdirectory, the double slash `//` separates the repository root from the module folder. Do not replace it with a single `/`, as the remainder may be interpreted as part of the repository URL.

## 3. How do branches, tags, and commit SHAs differ?

A Git ref can be a branch, tag, or commit. All three can be used in the `ref` parameter, but their stability varies.

| Ref | Characteristics | Risks | Appropriate usage |
| --- | --- | --- | --- |
| Branch, e.g., `main` | Pointer moves as new commits arrive | Contents change over time; can be force-pushed | Module development and experimentation |
| Tag, e.g., `v1.4.2` | Readable release name, usually attached to one commit | Tag can be deleted or moved if repository allows | Consuming protected releases |
| Commit SHA | Identifies one specific commit in Git history | Long and harder to read; source can become unavailable if repo is deleted/rewritten | Production or deployments requiring exact reproducibility |

Branches are convenient during continuous development. Tags are convenient for release management. Commit SHAs provide the most exact pin to a specific commit in a repository.

## 4. Pinning modules with release tags

Tags are commonly used to mark module releases. Teams can apply Semantic Versioning so tag names convey change scope:

- `v1.4.2`: compatible patch within the 1.x branch.
- `v1.5.0`: backward-compatible feature additions.
- `v2.0.0`: major changes that may break old interfaces.

Example calling a module by tag:

```hcl
module "network" {
  source = "git::https://github.com/example-org/terraform-modules.git//modules/network?ref=v1.4.2"

  environment = "production"
  cidr_block  = "10.40.0.0/16"
}
```

Advantages of tags:

- Easy to read in configuration and plan reviews.
- Expresses intent to use a specific release.
- Easy to correlate with release notes, changelogs, and release pull requests.
- Supports promotion workflows using the same module release across environments.

A tag is only stable if the repository enforces ref protection policies. Git allows users with permissions to delete a tag or recreate the same tag name on a different commit. Therefore:

- Protect release tags against force updates and out-of-band deletion.
- Restrict permissions to create and modify tags.
- Use annotated/signed tags if release workflows require publisher verification.
- Record the corresponding commit SHA in release records or deployment metadata.
- Review commit contents before updating tags used by production.

Terraform does not automatically verify tag signatures or publisher identity merely because a source URL contains a tag. Signature/provenance verification must be enforced in appropriate Git/CI workflows.

## 5. Pinning modules with commit SHAs

A commit SHA identifies a specific commit. Example:

```hcl
module "network" {
  source = "git::https://github.com/example-org/terraform-modules.git//modules/network?ref=0123456789abcdef0123456789abcdef01234567"

  environment = "production"
  cidr_block  = "10.40.0.0/16"
}
```

In production environments, using a full commit SHA lets reviewers know the exact Git content to be downloaded. When branches advance to new commits, the source still points to the old commit.

Advantages:

- Does not change just because a branch receives new commits.
- Does not depend on whether a tag was moved.
- Easy to cross-reference with tested and approved commits.
- Fits deployments requiring reproducibility or incident investigation.

Disadvantages:

- Harder to read than release tag names.
- Requires a reviewed process to update SHAs.
- The repository must retain that commit; if the repository is deleted or history is rewritten, re-downloading can fail.

For systems with high durability requirements, repositories can be mirrored or source artifacts archived per organizational policy. Pinning a SHA identifies commit content, though it does not guarantee the Git server is always available.

## 6. Do not use branches as release pins in production

A branch is a pointer that changes with commit history. If production configuration uses `ref=main`, a new commit on the branch can become the module downloaded on the next `init`.

Example unsuitable for reproducible production deployments:

```hcl
module "database" {
  source = "git::https://github.com/example-org/terraform-modules.git//modules/database?ref=main"
}
```

Branches remain useful during module development, pull request testing, or sandbox environments. Before promotion, create a release tag or select a reviewed commit SHA.

Suggested workflow:

1. Develop the module on a feature branch.
2. Review code, run checks, and open a pull request.
3. Merge into the main branch.
4. Create a release tag after verifying quality.
5. Update the root module to use the corresponding tag or commit SHA.
6. Generate a plan and review impact in development.
7. Promote the exact same selected ref across staging and production.

Do not change refs between environments during a single promotion wave if the goal is to validate the same module artifact. If you need to test a newer version, create a separate upgrade change.

## 7. Git sources with subdirectories

One repository can hold multiple modules:

```text
terraform-modules/
├── modules/
│   ├── network/
│   ├── database/
│   └── application/
├── examples/
└── README.md
```

Each module can be loaded from the same repository and the same ref:

```hcl
module "network" {
  source = "git::https://github.com/example-org/terraform-modules.git//modules/network?ref=v1.4.2"
}

module "database" {
  source = "git::https://github.com/example-org/terraform-modules.git//modules/database?ref=v1.4.2"
}
```

This lets modules share a single repository release. If each module needs an independent release lifecycle, teams can split repositories or design appropriate tagging/versioning policies so upgrading one module does not affect others.

The subdirectory path must exist at the selected ref. If an older tag does not yet contain a new module folder, Terraform will fail to locate the module during `init`.

## 8. Shallow clones with depth

To reduce the amount of Git data downloaded, a source can use the `depth` query parameter:

```hcl
module "network" {
  source = "git::https://github.com/example-org/terraform-modules.git//modules/network?ref=v1.4.2&depth=1"
}
```

A shallow clone fetches limited history instead of the entire repository. This can reduce time and bandwidth for large repositories.

When using `depth`, the Git ref must be a branch or tag name that Git can check out via shallow clone; do not use an arbitrary commit SHA as `ref` in a shallow clone configuration. If you need to pin a specific commit SHA, omit `depth` so Terraform can check out that commit using normal Git mechanisms.

Only add `depth=1` when you understand the Git server's and ref's limitations. If `init` fails because the ref cannot be found or shallow-fetched, inspect the URL/ref and remove `depth` if necessary.

## 9. Private Git repositories and authentication

Modules may reside in an organization's private repositories. Terraform needs read permissions on the repository during `init`.

### Using SSH

```hcl
module "network" {
  source = "git::ssh://git@github.com/example-org/private-terraform-modules.git//modules/network?ref=v1.4.2"
}
```

The machine running Terraform needs an SSH key or agent with read access to the repository. In CI/CD, read-only deploy keys scoped to required repositories can be used.

### Using HTTPS

With HTTPS, use a Git credential helper or authentication mechanism provided by the CI platform. Do not embed tokens in URLs like this:

```hcl
# Avoid: tokens may be stored in source or logs
module "network" {
  source = "git::https://user:token@example.com/org/modules.git?ref=v1.4.2"
}
```

Instead:

- Supply tokens via a secret manager or credential helper.
- Use read-only tokens with appropriate expiration.
- Do not print credentials into `init` logs.
- Verify host keys or TLS certificates per policy.
- Revoke and rotate credentials when users/runners no longer need access.

Successful authentication only proves the runner can read the repository; it does not prove the module is trustworthy. You must still review source code and commit provenance.

## 10. Source must be a static string

Terraform needs to know module sources during `terraform init`. Therefore, `source` must be declared as a literal string in the `module` block.

Invalid example:

```hcl
variable "module_ref" {
  type = string
}

module "network" {
  source = "git::https://github.com/example-org/modules.git//network?ref=${var.module_ref}"
}
```

You cannot use input variables, locals, or outputs to construct `source`/`ref`. To upgrade a module, change the `source` string in a reviewed pull request.

This design keeps module sources explicitly visible in configuration and inspectable before `init` downloads source code.

## 11. Updating modules with terraform init

`terraform init` downloads module sources into the working directory and initializes required dependencies:

```bash
terraform init
```

Modules are installed in `.terraform/modules` and installation metadata is written to `.terraform/modules/modules.json`. This is a local cache/metadata directory, not an official version management store.

When changing a source URL, subdirectory, or ref in configuration, rerun `terraform init` to install the module from the new source.

### Using -upgrade

When you want to update installed dependencies to newer versions matching constraints, run:

```bash
terraform init -upgrade
```

For Git sources, the `ref` in `source` determines what is checked out. If `ref` is a branch, an upgrade can pull the branch's latest commit. If `ref` is a tag or commit SHA, Terraform uses the specified ref; however, a tag can still be moved if the repository does not protect tags.

Do not run `init -upgrade` automatically in production deployment steps without review. The command can update both provider and module dependencies based on current configuration. Review source diffs, provider selections, and plans after upgrading.

## 12. Git module refs are not pinned by .terraform.lock.hcl

`.terraform.lock.hcl` records provider selections and provider package checksums. This file is not a lockfile for pinning Git module refs.

For Git modules, pinning information lives in `source`, for example:

```hcl
module "network" {
  source = "git::https://github.com/example-org/modules.git//network?ref=0123456789abcdef0123456789abcdef01234567"
}
```

For Registry modules, version constraints are declared with `version`. For Git modules, use `ref` in the URL. Do not add a `version` attribute to a Git module expecting Terraform to lock a tag or commit.

When reviewing Git module changes, inspect the diff of `source` directly. To keep human-readable release records, log both the tag and its corresponding commit SHA in release notes or deployment metadata.

## 13. Release tags vs. commit SHAs: which to choose?

Choose based on operational goals:

| Need | Suitable choice | Reason |
| --- | --- | --- |
| Rapid development on a branch | Branch | Easy to receive continuous changes; fits sandboxes. |
| Consuming a published module release | Protected tag | Readable; linked to release notes and release workflow. |
| Production deployment needing strict reproducibility | Full commit SHA | Pins the exact reviewed commit. |
| Need readable release names and commit auditing | Tag with recorded SHA | Humans read tags; systems also store commit identity. |
| Repository using strict release workflows | Signed/protected tag and SHA | Enables verifying publisher and released contents. |

A practical convention is for production root modules to use protected release tags while the pipeline records the actual commit SHA downloaded. For systems requiring strict reproducibility, put the full SHA directly in `source`.

## 14. Checking a module before updating ref

Before switching from an old ref to a new ref, verify:

1. Does the repository belong to the right organization/publisher with proper ownership?
2. Does the tag or commit exist on the remote repository?
3. Is the tag protected from moving or deletion?
4. Was the commit reviewed and merged via an approved process?
5. Do release notes describe input/output changes and breaking changes?
6. Did the module change provider requirements or provider version constraints?
7. Are any resources replaced, deleted, or having permissions modified?
8. Do module examples and tests pass on the target Terraform/provider versions?
9. Do private Git credentials have least privilege and remain valid?
10. Can you revert to the old ref if the new plan causes unwanted impact?

Terraform does not automatically guarantee tags are signed, commits passed code review, or repositories are uncompromised. Those requirements must be enforced by Git hosting, CI policies, and organizational release procedures.

## 15. Controlled Git module upgrade workflow

An upgrade workflow may include:

1. Select the new release tag or commit SHA from the module repository.
2. Read changelogs, release notes, and the diff from the current ref to the new ref.
3. Verify tag/signature/provenance per organizational policy.
4. Update `source` in the root module via a pull request.
5. Run `terraform init` to install the new ref; use `-upgrade` when updating installed dependencies.
6. Run `terraform validate` and appropriate configuration checks.
7. Generate a new plan and review all creates/updates/destroys/replacements.
8. Test in development, then staging.
9. Promote the same selected ref to production after approval.
10. Record the actual commit SHA, source URL, timestamp, and deployment result.

Do not change a module's tag or commit after a plan has been reviewed without generating a new plan. A plan built from old module contents cannot represent the new source.

## 16. Rolling back to a previous module ref

If a new module causes errors, rollback typically means reverting `source` to a previously identified tag or commit, then running `init` and generating a new plan.

Example:

```hcl
module "network" {
  source = "git::https://github.com/example-org/terraform-modules.git//modules/network?ref=v1.4.1"
}
```

Rollback workflow:

1. Identify the previous ref and its corresponding commit SHA.
2. Restore `source` in a pull request or revert the configuration commit.
3. Run `terraform init` to reinstall the module source.
4. Generate a new plan and inspect impact before `apply`.
5. Verify resource state and services after rollback.

Rolling back module source code does not automatically restore infrastructure to its previous state. If the new module applied incompatible changes or deleted data, reverting to older code may produce a different plan or fail to recover. Evaluate migrations, backups, and backward compatibility before upgrading.

## 17. Common errors and troubleshooting

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Terraform downloads a different module across `init` runs | Source uses a moving branch | Pin a protected tag or full commit SHA. |
| `Module not found` | Wrong repository URL, subdirectory, or ref | Check URL, `//subdirectory`, and ref on remote. |
| Tag not found | Tag has not been pushed or tag name is wrong | Verify tag on remote and update source with the right name. |
| Same tag name but different contents | Tag was deleted/recreated or moved | Protect tags and record commit SHAs in release metadata. |
| Shallow clone cannot check out commit | `depth` was used with a commit SHA instead of branch/tag | Remove `depth` when pinning a specific commit SHA. |
| Private repository returns permission denied | SSH key/token lacks permission or credentials not configured | Check deploy key, credential helper, and read-only permissions. |
| `terraform init` still uses already installed module | Source/ref unchanged or update not requested | Check `.terraform/modules/modules.json`, `source`, and run appropriate `init`. |
| `version` has no effect on Git source | `version` is for Registry modules | Use `ref` in the Git URL. |
| `.terraform.lock.hcl` unchanged when module ref changes | Lockfile manages providers | Review the `source` diff in the `module` block. |
| Rolled back source but plan still has major changes | Infrastructure changed under new version or module isn't backward compatible | Review plan, state, and migration; do not apply based solely on changing `ref`. |

## 18. Practice lab

The objective is to simulate pinning modules with tags and commit SHAs. You can create a local Git repository for the lab; no cloud account is required.

Create a repository with this structure:

```text
terraform-module-lab/
├── modules/
│   └── service-info/
│       ├── main.tf
│       └── outputs.tf
└── README.md
```

In `modules/service-info/main.tf`:

```hcl
variable "service_name" {
  type = string
}

resource "terraform_data" "service" {
  input = {
    name = var.service_name
  }
}
```

In `modules/service-info/outputs.tf`:

```hcl
output "service_id" {
  value = terraform_data.service.id
}
```

Steps:

1. Create a local Git repository and commit the initial module.
2. Create tag `v1.0.0` pointing to the first commit.
3. Create a separate root module calling the Git source using `ref=v1.0.0` and the correct subdirectory.
4. Run `terraform init`, `terraform validate`, and `terraform plan` in the lab directory.
5. Modify the module, commit the new version, and create tag `v1.1.0`.
6. Update `source` to `ref=v1.1.0`, run `init`, and compare plans.
7. Replace `source` with the full commit SHA of tag `v1.1.0`, then explain why the contents are specifically pinned.
8. Try using the `main` branch in the lab and describe how results can change when the branch receives new commits.
9. Describe how to use a private SSH repository in CI/CD without embedding private keys in HCL.
10. Run `terraform destroy` in the lab directory to clean up test resources.

In your report, build a table listing the source URL, ref, commit SHA, authentication method, init timestamp, and plan result for each update.

## Self-check

- Why can using `ref=main` change a module without modifying the root module?
- How do branches, tags, and commit SHAs differ in identity?
- When is a release tag an appropriate choice?
- Why is a full commit SHA suited for deployments needing high reproducibility?
- Does Terraform verify tag signatures automatically?
- What parts make up Git source syntax with a subdirectory?
- When can `depth=1` be used and what are its limits?
- Why should tokens not be embedded in HTTPS source URLs?
- Does `.terraform.lock.hcl` pin Git module refs?
- What steps must be taken when upgrading or rolling back a Git module?
