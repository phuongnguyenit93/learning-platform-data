# Checking Plans Before and After Refactoring to Detect Destructive Changes

Terraform refactoring often reorganizes HCL without intending to alter actual infrastructure. For example, a team renames resources, moves resources into modules, splits files, groups variables, or restructures modules. If a resource address changes without Terraform being informed of the relationship between old and new addresses, the plan may interpret it as deleting the old resource and creating a new one. For databases, networks, storage, or production services, this action can cause data loss, downtime, and identity changes.

Comparing plans before and after refactoring helps catch unintended changes. A safe workflow keeps the backend, workspace, input variables, provider versions, and infrastructure state constant during comparison; records a baseline before editing HCL; uses `moved` blocks or state operations appropriately; then generates a new plan and checks every create, update, delete, and replacement action before applying.

## 1. Purpose of Plan Comparison

A plan describes the actions Terraform intends to execute to bring infrastructure to the declared state. During pure refactoring, the goal is usually changing configuration organization while keeping the set of resources and actual attributes intact.

Comparing before/after plans helps answer:

- Which resources were added or dropped from the plan?
- Did any resources change addresses due to renaming or moving into a module?
- Does Terraform propose unexpected destroys or replacements?
- Did critical attributes like ID, CIDR, encryption, retention, endpoints, or database settings change?
- Which changes are intentional goals of the refactor and which are unintended side effects?
- Did drift or environment changes invalidate an equivalent comparison?

A plan is not a complete copy of infrastructure and does not guarantee every provider behavior is predicted perfectly. It is critical evidence for review that must be read alongside configuration, state, release notes, and knowledge of the managed resources.

## 2. Distinguishing Address Refactors From Infrastructure Changes

Terraform manages resources by configuration address and state mapping. For example:

~~~hcl
resource "aws_instance" "web" {
  ami           = var.ami_id
  instance_type = "t3.small"
}
~~~

The resource's address is `aws_instance.web`. If you move the block into a module:

~~~hcl
module "application" {
  source = "./modules/application"
}
~~~

and the module has resource `aws_instance.web`, the new address becomes `module.application.aws_instance.web`. Even though both blocks describe the same server, Terraform may view the old and new addresses as two distinct objects without a move directive.

| Change Type | Example | Review Expectation |
|---|---|---|
| Reorganizing files only | Moving resource from `main.tf` to `compute.tf` | Address unchanged, typically no infrastructure diff |
| Renaming resource label | `aws_instance.web` to `aws_instance.application` | Preserve object via `moved` block or state move |
| Moving resource into module | `aws_instance.web` to `module.app.aws_instance.web` | Declare old/new address relationship |
| Extracting input variable with same value | Replacing literal with `var.instance_type` of equal value | No attribute diff |
| Changing module interface | Renaming inputs/outputs or object structures | Update all callers and verify post-refactor values |
| Changing actual attributes | Changing `instance_type` or CIDR | Plan must reflect intended change and impact |

Not every refactor is purely address-based. One HCL edit can simultaneously rename a resource, change default values, change a provider alias, or alter a module source. Split independent goals into separate changes so the reason for every diff is clear.

## 3. Conditions for Meaningful Plan Comparisons

Before and after plans can only be reliably compared when the execution context is controlled. Keep consistent:

- Root module and corresponding working directory.
- Backend, state key, and workspace.
- Provider source/version and lock file.
- Variable values, var-files, and environment variables.
- Provider credentials, account/project/subscription, and region.
- Terraform CLI version.
- API access permissions and attribute readability.
- Actual infrastructure state during the comparison window.

If the pre-refactor plan used `development.tfvars` while the post-refactor plan used `production.tfvars`, the diff does not isolate the impact of refactoring. Likewise, if someone modifies a resource in the console between the two plans, the diff may include drift.

Record commit, workspace, backend key, provider versions, and commands run for both runs. If necessary operational changes happen in between, halt comparison, capture a new baseline, or explicitly document those changes so reviewers do not mistake them for refactor side effects.

## 4. Capturing a Baseline Plan Before Editing Configuration

Before refactoring, check that the repository is in a reviewable state and generate a baseline plan:

~~~bash
terraform workspace show
terraform version
terraform providers
terraform plan -out=before-refactor.tfplan
terraform show before-refactor.tfplan
~~~

Note the initial state:

1. Confirm the right root module, backend, and workspace.
2. Check whether the plan has any pending changes.
3. If the plan already shows drift or other changes, determine their causes before starting the refactor.
4. Store plan artifacts and logs in an access-controlled location.
5. Record the commit and input variables used.

For a refactor changing only HCL organization, the best baseline is usually a plan with no unexpected changes. If the baseline already contains valid pending changes, do not mix them with refactoring. Complete prior changes via their own workflow and then capture a new baseline.

Do not apply a baseline plan just to "clean it up" before refactoring. The baseline plan is a reference benchmark for comparison; deciding to apply is a separate deployment step requiring review.

## 5. Saving Plans and Exporting JSON for Detailed Inspection

Terraform can save a plan to a file and export a JSON representation:

~~~bash
terraform plan -out=before-refactor.tfplan
terraform show -json before-refactor.tfplan > before-refactor.json
~~~

After refactoring, generate corresponding files:

~~~bash
terraform plan -out=after-refactor.tfplan
terraform show -json after-refactor.tfplan > after-refactor.json
~~~

JSON is useful for automated checks or comparing fields such as resource address, action, before/after, and `replace_paths`. However, do not run a raw text diff on entire JSON files and conclude infrastructure changed: plans contain metadata, ordering, and computed information that may differ even when resource actions do not change.

Plan files and JSON plans may contain sensitive values, including data from state and providers. Protect them like state artifacts: restrict read permissions, do not commit to Git, do not print into public logs, and set appropriate retention limits.

## 6. Understanding Actions in a Plan

When reviewing, read actions per resource rather than only looking at the summary line.

| Action in Plan | Meaning | Attention Level |
|---|---|---|
| no-op | No resource changes needed | Expected for pure address refactors once mapped properly |
| update | Updates resource in place | Check before/after attributes and reason for change |
| create | Creates new resource | Verify whether this is an intentional new resource or a lost old address |
| delete | Deletes resource | Check ownership, data, and dependencies |
| delete then create | Replacement, deletes old object and creates new object | High risk to data, identity, and downtime |
| create then delete | Creates new first then deletes old, if lifecycle/provider supports | Still a replacement; check quotas, naming, and dependencies |

In JSON plans, `change.actions` indicates expected actions. A replacement usually contains both `create` and `delete` in execution order. The `replace_paths` field can indicate attributes forcing replacement. Inspect both fields alongside text plan output and provider schema.

Not every create/delete action is wrong. A refactor might intentionally replace one resource with another, but that goal must be stated clearly, accompanied by a data/cutover plan, and approved separately.

## 7. Renaming a Resource Using a moved Block

When a resource still represents the same object while its label changes, a `moved` block declares the old and new addresses:

~~~hcl
moved {
  from = aws_instance.web
  to   = aws_instance.application
}

resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = var.instance_type
}
~~~

Terraform can use this mapping to move the address in state rather than destroying the old resource and creating a new one. The plan typically shows notices that the resource moved from the old address to the new address and proposes no attribute changes if remaining configuration is equivalent.

Each `moved` block must specify a valid pair of addresses. Do not declare conflicting mappings or ambiguous move chains. If a module is used by multiple callers, retain moved blocks long enough for callers' states to pass through that upgrade path.

## 8. Moving a Resource Into a Module Using a moved Block

Example before refactoring:

~~~hcl
resource "aws_s3_bucket" "logs" {
  bucket = var.logs_bucket_name

  tags = {
    Environment = var.environment
  }
}
~~~

After refactoring, the resource resides inside the `storage` module:

~~~hcl
module "storage" {
  source            = "./modules/storage"
  logs_bucket_name  = var.logs_bucket_name
  environment       = var.environment
}

moved {
  from = aws_s3_bucket.logs
  to   = module.storage.aws_s3_bucket.logs
}
~~~

Inside the module:

~~~hcl
variable "logs_bucket_name" {
  type = string
}

variable "environment" {
  type = string
}

resource "aws_s3_bucket" "logs" {
  bucket = var.logs_bucket_name

  tags = {
    Environment = var.environment
  }
}
~~~

Crucially, the target resource must exist at the new address and describe the exact same real object. The module call must pass equivalent values to the pre-refactor configuration. If you accidentally change the bucket name, encryption, or lifecycle policy simultaneously, the plan may contain unintended attribute diffs.

## 9. Refactoring Modules With count or for_each

Addresses with indices or keys must be preserved accurately. For example, old resource:

~~~hcl
resource "aws_instance" "worker" {
  for_each = var.workers

  ami           = var.ami_id
  instance_type = each.value.instance_type
}
~~~

After moving into a module:

~~~hcl
module "compute" {
  source  = "./modules/compute"
  workers = var.workers
  ami_id  = var.ami_id
}

moved {
  from = aws_instance.worker
  to   = module.compute.aws_instance.worker
}
~~~

For resources with `for_each`, Terraform needs keys preserved to map each instance accurately. If a key changes from `api` to `catalog-api`, that is an instance address change rather than merely moving into a module. Declare appropriate moved mappings for those instances or design a separate transition step.

Do not change keys, count, provider, and resource attributes simultaneously unless necessary. Separating each type of change makes plans clearer to read and lowers the chance an instance gets mistaken for a new resource.

## 10. When to Use terraform state mv?

A `moved` block declaratively specifies address moves in HCL, suited to repeatable refactors reviewed through version control. The `terraform state mv` command moves mappings directly in state:

~~~bash
terraform state mv aws_instance.web aws_instance.application
~~~

`state mv` can fit one-off transitions, operational state workflows, or cases where moved blocks do not apply. This command alters state immediately, so you need to:

- Confirm exact backend/workspace and both addresses.
- Back up state before operating.
- Pause pipelines writing to the same state.
- Execute within a controlled window.
- Run `state list`/`show` and `plan` after moving.

Do not run `state mv` while simultaneously keeping conflicting `moved` blocks for the same transition. Choose one appropriate mechanism, document the decision, and verify state afterward.

## 11. Comparing Addresses and Actions in JSON Plans

JSON plans can be inspected via `resource_changes`. Each element typically contains `address`, `change.actions`, `before`, `after`, and possibly `previous_address` or `replace_paths` depending on the case.

Abbreviated illustrative example:

~~~json
{
  "resource_changes": [
    {
      "address": "module.application.aws_instance.application",
      "previous_address": "aws_instance.web",
      "change": {
        "actions": ["no-op"],
        "before": {
          "instance_type": "t3.small"
        },
        "after": {
          "instance_type": "t3.small"
        }
      }
    }
  ]
}
~~~

This example illustrates a new address linked to a previous address with key attributes unchanged. Real JSON contains many more fields, and `before`/`after` values may contain sensitive data or unknown values. Do not assume every plan or resource type includes all illustrative fields.

When inspecting, summarize:

- Old and new addresses.
- Resource type and provider configuration.
- Actions.
- `before`/`after` attributes.
- Replace paths.
- Moved/import info if present.
- Dependent resources changing alongside.

Different addresses do not necessarily mean infrastructure changes if Terraform recognizes the mapping. Conversely, keeping the same address does not guarantee attributes were not modified.

## 12. Distinguishing Replacement From Address Changes

Replacement usually appears when an attribute is marked by the provider as requiring recreation or when Terraform no longer recognizes the old mapping. Causes can include:

- Missing `moved` block when renaming or moving modules.
- Changing a ForceNew/replace-required attribute.
- Changing resource type or provider behavior.
- Changing `for_each` keys or `count` indices.
- Changing provider alias causing Terraform to read a different account/region.
- New HCL describing a different object than the resource stored in state.

When seeing a replacement, do not simply add a `moved` block to make the diff disappear. First verify whether the old and new objects are genuinely the same resource. A `moved` block only moves mappings; it does not turn two different resources into one object and does not stop a provider from requiring replacement for immutable attributes.

If replacement is intentional, review impact on data, IPs, DNS, endpoints, IAM, quotas, downtime, and dependencies. If replacement is unintended, find the cause in addresses, inputs, providers, and schemas before applying.

## 13. Checking for Drift Before Starting Refactoring

Drift is changes made outside Terraform since state was last updated. If the baseline plan already detects drift, the post-refactor plan may carry the same drift or have a newer provider interpret drift differently.

Before refactoring:

1. Run plan in the right backend/workspace.
2. Read the "objects changed outside Terraform" section if present.
3. Determine whether out-of-band changes are approved.
4. Update HCL or restore infrastructure per the agreed decision.
5. Capture a new baseline once status is clear.

Do not use `-refresh=false` to make the baseline look cleaner. Skipping refresh can hide drift and keep before/after comparisons from reflecting actual infrastructure.

If drift cannot be resolved before refactoring, record the exact drift already present in the baseline and separate it from refactor diffs. Do not apply an unclear drift change simultaneously with a large refactor.

## 14. Reading the Post-Refactor Plan Using a Checklist

After editing HCL, generate a new plan with the same parameters:

~~~bash
terraform plan -out=after-refactor.tfplan
terraform show after-refactor.tfplan
~~~

Review in order:

1. Total resources to create, update, delete, or replace.
2. Which resource addresses changed and whether corresponding moved mappings exist.
3. Whether any old resource vanishes while a new resource is not recognized as the same object.
4. Whether sensitive attributes like storage, database, encryption, network, and access policies have diffs.
5. Any replacements or destroys in the dependency chain.
6. Whether provider/account/region remained unchanged.
7. Whether outputs, module interfaces, and data sources changed unexpectedly.
8. Whether the plan has drift, deprecation, or unknown value warnings.

For structural-only refactors, the expectation is that resources move addresses or have no action changes. If the plan has updates due to defaults/computed behavior, determine whether it is a consequence of provider or input changes.

## 15. Before and After Summary Comparison

A review table can record:

| Item | Baseline | After Refactor | Conclusion |
|---|---|---|---|
| Backend/workspace | production/network | production/network | Must match |
| Terraform/provider version | Recorded | Recorded | Must match if goal is solely refactoring |
| Resource address | `aws_instance.web` | `module.app.aws_instance.web` | Has moved mapping |
| Resource identity | `i-0123456789abcdef0` | `i-0123456789abcdef0` | Must be the same object |
| Instance type | `t3.small` | `t3.small` | Unchanged |
| Actions | `no-op` | `no-op` | No create/delete/replacement |
| Drift | None | None | Equivalent comparison |

If any baseline condition differs, the comparison conclusion must be re-evaluated. Do not conclude "safe refactor" merely because the change count is 0; verify exact resources, exact state, and exact environment.

## 16. Cases Where Plans Can Be Misleading

Several differences can make plans hard to compare:

- Provider versions changed between runs.
- State was refreshed or applied by another pipeline.
- Data sources returned different results over time.
- Cloud APIs returned computed attributes or lists in a different order.
- Environment variables or tfvars changed.
- Resources were created manually during refactoring.
- Module source or lock file changes altered provider dependencies.
- Plans were generated in different workspaces or accounts.

When encountering these differences, check context before editing HCL. You may need to capture a new baseline, separate provider upgrades from refactoring, or wait for other operations to finish. Do not try to make plan text look identical by disabling refresh or ignoring attributes without understanding the impact.

## 17. Protecting Plan Artifacts and State During Review

A saved plan may contain part or all of sensitive data from state, variables, and providers. JSON plans may also contain these values in plaintext. You should:

- Store artifacts in access-controlled systems.
- Never commit plans/state/JSON plans to repositories.
- Never print full JSON contents into public logs.
- Limit retention duration and purge artifacts per policy.
- Never send production plans to unapproved chat channels.
- Tag artifacts with commit, workspace, and environment to prevent applying to the wrong target.

An old plan is only evidence from when it was created. If state or configuration changes, the plan may no longer apply. Do not use a pre-refactor saved plan to apply post-refactor configuration.

## 18. Handling Unexpected Destroy or Replacement in a Plan

If the post-refactor plan proposes deleting or replacing a resource:

1. Stop the apply process and keep the plan for review.
2. Identify the old resource address, new address, and actual ID.
3. Check `moved` blocks or state mappings.
4. Compare `before`/`after` attributes and `replace_paths`.
5. Verify backend, workspace, provider alias, and input variables.
6. Check whether the resource had its key, type, or ownership changed.
7. Fix HCL/mappings if the cause is an address refactor.
8. Generate a new plan and re-review the entire dependency chain.

Do not delete the old resource block before the new mapping is confirmed. Do not add `prevent_destroy` to hide an unexplained replacement; that lifecycle rule can block the operation without fixing the root mismatch.

If replacement is mandatory, build a separate plan for data, cutover, backup, downtime, and rollback. When dependent resources exist, check destroy/create ordering and service continuity throughout the process.

## 19. Applying After Review and Verification

Apply only once the post-refactor plan is reviewed, matches the right state, and has no unintended actions. In pipelines, use the exact approved plan artifact if it remains valid against current configuration/state.

After applying:

- Run `state list` to verify resource addresses.
- Use `state show` on critical resources.
- Run `plan` again to confirm no unexpected changes remain.
- Verify IDs, endpoints, network paths, encryption, and service health.
- Inspect deployment logs and provider warnings.
- Retain `moved` blocks or record state operations per team convention.

If using `moved` blocks in shared modules, retain mappings until callers needing to upgrade have passed through a version containing the address move declaration. Removing moved blocks too early can cause late-upgrading module users to hit destroy/create plans again.

## 20. End-to-End Safe Refactoring Workflow

A practical workflow:

1. Choose a small refactor scope and state clearly what is allowed to change.
2. Confirm root module, backend, workspace, provider, and input variables.
3. Generate a baseline plan and store artifacts securely.
4. Resolve or document existing drift.
5. Refactor HCL, module interfaces, or resource addresses in a dedicated branch.
6. Add `moved` blocks or prepare `state mv` if needed.
7. Run `fmt`, `validate`, and check provider/module requirements.
8. Generate a post-refactor plan with the same context as the baseline.
9. Compare resource addresses, identities, actions, `before`/`after`, and `replace_paths`.
10. Investigate every unexpected destroy, replacement, or update.
11. Review and approve the plan; do not apply with unexplained diffs.
12. Apply the exact approved plan and verify state and actual infrastructure.
13. Save comparison evidence, commit, and review decisions.

## 21. Common Mistakes and How to Handle Them

| Symptom | Common Cause | Resolution |
|---|---|---|
| Old resource destroyed and new resource created | Changed address without moved mapping | Add `moved` block or run `state mv` per workflow |
| Multiple resources replaced together | Provider/version/input or module mapping changed simultaneously | Split changes, check provider schema and each resource |
| Before/after plans differ widely despite just moving HCL files | Different workspace, var-file, provider, or state | Standardize context and recapture baseline |
| Resource key vanished | Changed `for_each`/`count` keys | Preserve keys or declare per-instance mappings |
| Moved block reports invalid address | Wrong module path, index/key, or conflicting mapping | Check addresses from `state list` and configuration |
| Plan has drift notice | Infrastructure modified outside Terraform | Handle drift separately first or record baseline |
| `state mv` succeeded but plan still wants to create | Target HCL mismatch or wrong destination state | Check `state show`, address, and provider |
| Plan JSON differs though actions did not change | Different metadata/unknown/computed values | Compare `resource_changes` and meaningful attributes, not full JSON diff |
| Saved plan no longer valid | State or configuration changed since creation | Generate a new plan and re-review |

## 22. Best Practices

Capture a baseline before refactoring, hold execution conditions constant, and separate refactoring from provider upgrades or intentional infrastructure changes. When resource addresses change, use `moved` blocks to express old/new relationships or use `state mv` with backups and writer controls. Then read the plan per resource, checking actions, identities, `before`/`after`, and `replace_paths`.

Never apply without explaining destroys or replacements. Protect plan artifacts and state, retain `moved` blocks long enough for callers needing upgrades, and re-verify state and infrastructure after applying. Comparing plans before and after catches destructive changes early, but is trustworthy only when both plans use the same environment, state, and dependency selection.
