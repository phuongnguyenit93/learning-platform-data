# Evaluating Policy as Code with Sentinel or Equivalent Tools

## Why Does Terraform Need Policy as Code?

Terraform describes desired infrastructure and generates a plan showing what changes will occur. However, a syntactically valid configuration and an applyable plan can still violate organizational standards. For example, a resource may lack an owner tag, a bucket may have encryption disabled, an instance may use an oversized machine type, or a production change may open administrative ports to the Internet.

Policy as code turns governance rules into code that can be reviewed, tested, and enforced automatically. Instead of relying solely on manual checklists, pipelines can evaluate plans before permitting apply. Policies can check security, compliance, naming, tagging, deployment regions, resource types, cost limits, and platform-specific conditions.

In the **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM** module, policy as code adds a control layer between plan and apply. Sentinel is the built-in policy language in Terraform Enterprise and HCP Terraform according to their respective product features. OPA/Rego, Conftest, or equivalent tools can evaluate configuration and plan data externally in pipelines. Regardless of the tool chosen, the workflow must clearly define input data, blocking severity, exceptions, approval authority, and evaluation evidence.

## Where Does Policy as Code Sit in the Terraform Workflow?

A common deployment flow consists of these steps:

1. Developer creates a commit containing HCL, module versions, and the provider lock file.
2. CI checks formatting, validation, and appropriate tests.
3. Terraform generates a saved plan against the correct backend, workspace, and environment.
4. The policy tool reads the configuration or plan to evaluate the rules.
5. Policy results are stored alongside the commit, run ID, and plan artifact.
6. If mandatory policies all pass, an authorized reviewer reviews and approves.
7. The apply job uses the exact saved plan that was evaluated and approved.
8. The pipeline records apply results, audit events, and post-check information.

```mermaid
flowchart TD
  A[Commit HCL and lock file] --> B[Format, validate and test]
  B --> C[Terraform plan]
  C --> D[Policy evaluation]
  D --> E{Mandatory policies pass?}
  E -->|No| F[Block and report violations]
  E -->|Yes| G[Review and approval]
  G --> H[Apply the reviewed saved plan]
  H --> I[Record result and audit trail]
```

The policy gate should evaluate the exact plan that will be applied. If one plan is evaluated and a different plan is applied, the policy result no longer proves that the actual change complies with rules. If state changes and renders the saved plan stale, a new plan must be generated and policies must be re-run.

## Distinguishing Policies from In-HCL Validation and Conditions

Terraform has multiple checking layers; each solves a different type of problem.

| Mechanism | Scope | Example | Role |
|---|---|---|---|
| Variable validation | Module inputs | Port within valid range | Protect input contract |
| Preconditions/postconditions | Conditions before or after resource operations | Subnet belongs to the right VPC; provider returns an ID | Check configuration relationships and results |
| Check assertions | Advisory operational conditions | Health endpoint responds | Warn when assertion fails, not a mandatory policy gate |
| Policy as code | Governance rules over configuration, plan, or metadata | Disallow public buckets; restrict production instance types | Block or warn on changes violating organizational standards |

Validation and lifecycle conditions typically belong to modules because they describe conditions needed for a module to function properly. Policy as code typically belongs to platform, security, compliance, or cost governance teams because rules can span multiple modules and workspaces. A rule prohibiting deployment without encryption can be checked both inside the module and in an organization-level policy: the module helps developers catch it early, and the policy gate creates an independent control layer before apply.

## Choosing Input Data for Policies

Policies can only evaluate the data provided to them. Choose the right source for each type of rule.

| Data | What Can Be Checked | Limitations |
|---|---|---|
| HCL/configuration | Provider/module sources, inputs, naming, resource structure, some declared values | Not all final values are known before plan; can miss changes arising from state or providers |
| Terraform plan JSON | Changed resources, actions, before/after attributes, unknown values, and sensitive metadata | Reflects only the generated plan; JSON file may contain sensitive data |
| State | Resources currently managed by Terraform and recorded attributes | Does not represent all resources in an account; state can be stale if not refreshed |
| Workspace/run metadata | Environment, workspace, project, actor, VCS commit, pipeline context | Must be passed and verified properly; do not infer environment solely from branch name |
| Cost estimate | Estimated cost by resource, region, usage assumptions, and delta | An estimate depending on pricing/usage data; not the final invoice |

For change-control rules, plan JSON is usually a useful input because it shows which resources will be created, updated, replaced, or deleted. For rules on module sources or repository structure, inspecting HCL or build metadata may be required. For budgets, combine plan/resource estimates with assumptions on runtime hours and usage levels.

Do not assume plan JSON contains only known values. An attribute may appear in `after_unknown` because the provider only determines it after apply. If a policy must prove a condition before apply, specify clearly how unknown values are handled: deny when safety cannot be proven, or route to another verification step before allowing deployment. Never silently treat unknown as passing.

## Sentinel in Terraform Enterprise and HCP Terraform

Sentinel is a policy-as-code language that can be used to evaluate runs in Terraform Enterprise and HCP Terraform. Organizations manage policies as policy sets, associating policy sets with scopes such as workspaces or projects according to the capabilities of the product in use. When a run generates a plan, the policy engine evaluates the supplied Terraform data and returns outcomes according to enforcement levels.

Sentinel can import data from libraries such as `tfplan/v2`, `tfconfig/v2`, and `tfstate/v2`. These imports provide different perspectives:

- `tfplan/v2` supports checking intended changes in the plan.
- `tfconfig/v2` supports checking declared configuration.
- `tfstate/v2` supports checking existing state information.

Choose the import that fits the rule. For example, a policy prohibiting creating instances outside an allowed machine list should rely on resource changes in the plan; a policy checking module structure or provider sources may need configuration data.

### Enforcement Levels

Sentinel provides common enforcement levels:

| Level | When Policy Fails | When to Use |
|---|---|---|
| `advisory` | Logs a warning without blocking the run | Pilot phase, measuring violation rates, or non-mandatory recommendations |
| `soft-mandatory` | Blocks by default; authorized users can override and must record the exception | Mandatory rules that have a controlled exception process |
| `hard-mandatory` | Does not allow overriding to continue the run | Security or compliance rules that must never be bypassed in that flow |

Do not put every rule into `hard-mandatory` from day one. Starting new rules as advisory helps observe impact and fix false positives; once a policy stabilizes, raise the enforcement level according to risk classification. However, rules protecting data or preventing dangerous actions should be set at an appropriate blocking level from the start rather than prolonging a warning phase when the risk is already clear.

### Sentinel Example: Requiring an Owner Tag on Created or Updated Resources

The following example illustrates using the plan import to check managed resources with create/update actions. Exact attributes and syntax must be confirmed against the Sentinel version and import library your organization uses.

```sentinel
import "tfplan/v2" as tfplan

main = rule {
  all tfplan.resource_changes as _, rc {
    rc.mode is not "managed" or
    not (rc.change.actions contains "create" or rc.change.actions contains "update") or
    rc.change.after.tags contains "Owner"
  }
}
```

The policy skips data resources and changes that do not create/update resources. For created or updated resources, the `tags` map must contain the `Owner` key. In practice, decide how to handle resource types that do not support tags, tags with unknown values, and changes that only delete resources. You can add a per-resource-type allowlist or dedicated rules for untaggable services; do not create a broad exception for an entire module just because of one special resource type.

### Sentinel Example: Restricting EC2 Instance Types

```sentinel
import "tfplan/v2" as tfplan

allowed_instance_types = [
  "t3.micro",
  "t3.small",
  "t3.medium",
]

main = rule {
  all tfplan.resource_changes as _, rc {
    rc.type is not "aws_instance" or
    not (rc.change.actions contains "create" or rc.change.actions contains "update") or
    rc.change.after.instance_type in allowed_instance_types
  }
}
```

This rule restricts instance types to the allowed list for created or updated instances. The list should be managed by environment and cost policy; a machine type suitable for dev may not be suitable for production. If the instance type is unknown at plan time, the policy should fail closed or require an approved verification step rather than treating an unknown condition as passing.

## OPA and Rego as an Equivalent Option

Open Policy Agent (OPA) is a general-purpose policy engine. Rego is OPA's policy language. With Terraform, a common integration is to generate a plan, export plan JSON, and use Conftest or OPA to evaluate that JSON document in CI.

Example command flow:

```bash
terraform plan -out=tfplan
terraform show -json tfplan > plan.json
conftest test plan.json --policy policy/
```

The `terraform show -json` command converts a saved plan into JSON for the policy engine to read. The `plan.json` file may contain decoded sensitive values in its JSON representation; keep it in a protected temporary workspace, restrict read permissions, and delete it per policy after evaluation. Do not upload plan JSON to public artifacts or CI logs.

### Rego Example: Requiring an Owner Tag When Creating Managed Resources

Example using Rego v1 syntax:

```rego
package terraform.policy

deny contains message if {
  some rc in input.resource_changes
  rc.mode == "managed"
  "create" in rc.change.actions
  not rc.change.after.tags.Owner
  message := sprintf("%s is missing the Owner tag; add tags.Owner in the resource configuration", [rc.address])
}
```

The policy produces a deny message for each created managed resource lacking `tags.Owner`. Check that `after` and `tags` data may be unknown or absent depending on the resource type; in production policies, classify untaggable resources and handle unknowns explicitly. Rego syntax differs across OPA versions; align OPA/Conftest versions and validate policies with a test suite before putting them into pipelines.

Run policy tests and evaluate fixtures:

```bash
opa test policy/ -v
conftest test plan.json --policy policy/
```

Conftest uses conventions such as `deny` rules to determine failure results. When an organization uses a different convention, standardize the result schema so pipelines accurately understand policy pass, fail, or inability to evaluate.

## Sentinel or OPA: Choosing by Operating Environment

| Criterion | Sentinel | OPA/Rego with Conftest |
|---|---|---|
| Integration | Integrated policy workflow in Terraform Enterprise/HCP Terraform per licensed features | Can run standalone in CI or policy systems supporting OPA |
| Language | Sentinel | Rego |
| Data | Import libraries for plan, config, and state | JSON or input document supplied by the pipeline |
| Enforcement | Advisory, soft-mandatory, hard-mandatory | Pipeline defines warning, blocking, and exception flows itself |
| Policy management | Policy sets attached to workspace/project scopes | Repositories, bundles, or organization-managed policy services |
| Best fit | Want policy gates directly tied to Terraform runs on Sentinel-supporting platforms | Want one shared policy engine across Terraform and many other systems |
| Operations | Requires managing policy sets, enforcement, and override permissions | Requires managing engine versions, input contracts, pipeline exit codes, and artifacts |

Verify current integration capabilities, licensing, edition, and limits of the platform you are using. Sentinel has native integration in Terraform Enterprise/HCP Terraform within product scope; OPA can be invoked from CI or integrated through supported policy/run task mechanisms. Do not assume all workspaces or service tiers share the same features.

## Designing Policies for Security and Compliance

Security policies should turn verifiable standards into concrete rules. Common rule categories:

| Category | Control Example | Question Policy Must Answer |
|---|---|---|
| Network exposure | Do not create security groups opening SSH/RDP to `0.0.0.0/0` | Do CIDRs and ports exceed allowed scope? |
| Storage | Buckets must enable encryption and block public access | Does the post-plan resource have required protections? |
| Identity | Role policies must not grant wildcard permissions outside allowlists | Are principal, action, and resource overly broad? |
| Encryption | Databases, volumes, and queues must use standard encryption | Do key and encryption settings match the environment? |
| Location | Production deploys only to approved regions | Does the provider/resource point to a valid region? |
| Tagging | Resources must have owner, environment, cost center | Are required tags present with valid values? |
| Resource lifecycle | Do not delete production databases without approval or backup plan | Does the plan contain high-risk destroy/replacement actions? |

Policies should check both the action and the post-change values. For example, a rule blocking public access that checks only newly created resources can miss an existing resource updated to become public. Likewise, a policy checking only HCL without checking the plan can miss final values computed by modules, defaults, or providers.

Do not write policies based on a specific resource name if the same standard must apply across multiple providers or modules. You can build abstractions or rule sets by resource type, but test each schema individually because attributes for encryption, public access, and tags are not uniform across services.

## Evaluating Cost Policies

Cost policies help catch changes likely to exceed budgets before apply. Common rules include:

- Restricting instance types or database classes by environment.
- Blocking high-cost resources without approval or a cost center.
- Warning when estimated monthly cost increases past a threshold relative to baseline.
- Requiring owner and environment tags for cost allocation.
- Detecting resources that can run continuously or store data without bounds.
- Requiring confirmation for changes with committed spend or long retention.

Terraform plan JSON describes resource changes but does not automatically provide an accurate future invoice. Cost estimation tools such as Infracost or internal services can be integrated to add cost estimates to policy inputs. When evaluating costs, document assumptions regarding region, usage hours, storage, traffic, discounts, and runtime duration.

Example control thresholds:

| Environment | Estimated Monthly Cost Increase Threshold | Action |
|---|---:|---|
| dev | 100 USD | Warn and require owner confirmation |
| staging | 300 USD | Require platform team review |
| production | 1,000 USD | Require budget owner approval |

These numbers are illustrative examples only; organizations should set thresholds based on actual budgets and operating models. Do not hard-code a single number across all projects if reasonable cost levels vary significantly. Budget metadata by workspace/project can be used with policies checking the corresponding threshold.

## Policies Must Understand Unknown, Sensitive, and Resource Actions

Plan JSON can include `after_unknown` and `after_sensitive` fields. Policies must understand these fields to avoid false conclusions.

- **Known value:** the policy can check the value directly in `change.after`.
- **Unknown value:** the provider determines the value only after apply; the policy must mark that compliance cannot be proven, or use another designated verification step.
- **Sensitive value:** the value may be masked in normal display while still present in sensitive data; do not write such values into diagnostics or logs.
- **Delete action:** `change.after` may not have values like an existing resource; the policy must distinguish delete from create/update.
- **Replacement:** actions may include both delete and create; decide how the policy evaluates the post-replacement configuration and data-loss risk.
- **Data resource:** typically not a managed resource needing the same infrastructure-creation rules; filter `mode` appropriately.

Never use a condition like "if the field does not exist, treat it as pass" for a mandatory security attribute. If data is unknown, the policy should explain that compliance cannot be proven and indicate how to clarify it—such as declaring explicit values, separating dependency creation steps, or using a verified policy input.

## Managing Policy Exceptions

Some changes need controlled exceptions—for example, a legacy workload needing a special port or a temporary migration requiring an instance type outside the standard list. Exceptions should never be a way to permanently turn off policies.

An exception request should include:

1. The violated policy ID and resource address.
2. Technical justification and impact if the exception is not granted.
3. Accountable owner and approver.
4. Related ticket/change request.
5. Exact scope: workspace, environment, resource type, or single run.
6. Expiration time and plan for removing the exception.
7. Compensating evidence such as network restrictions, monitoring, or backups.

With Sentinel, soft-mandatory allows overrides by authorized users; record the reason and audit per organizational procedures. With OPA running in CI, pipelines must have a reviewed, time-bound exception mechanism that records metadata; do not add a `skip_policy=true` variable that any commit can enable.

Do not use exceptions to bypass legal regulations or non-waivable security requirements. Hard-mandatory policies or equivalent mechanisms must protect those conditions.

## Testing and Versioning Policies

Policies are source code and can contain bugs. A new policy might mistakenly block many workspaces, miss a resource type, or misinterpret unknown fields. Manage policies under their own lifecycle:

- Store policies in a version-controlled repository.
- Require changes to be reviewed by people who understand standards and Terraform schemas.
- Pin versions of Sentinel libraries, OPA, Conftest, and appropriate fixture data.
- Write tests for pass, fail, delete, update, replacement, unknown, and out-of-scope resources.
- Run policy tests before publishing policy sets or updating pipelines.
- Pilot new policies in advisory/report-only mode on a small scope if risk permits.
- Track violation rates, false positives, and exception turnaround times.
- Have a policy version rollback process if a change causes unexpected impact.

Example test structure for OPA:

```rego
package terraform.policy_test

import rego.v1

test_created_instance_without_owner_is_denied if {
  violations := data.terraform.policy.deny with input as {
    "resource_changes": [{
      "address": "aws_instance.api",
      "mode": "managed",
      "change": {
        "actions": ["create"],
        "after": {"tags": {"Environment": "production"}}
      }
    }]
  }
  count(violations) > 0
}
```

The test supplies a fixture using `with input as` to the policy package and asserts that at least one violation exists. In real repositories, add tests for valid tags and assert the exact set of deny messages rather than checking only the result count of one fixture.

With Sentinel, use test fixtures for policies and check enforcement outcomes before attaching policy sets to critical workspaces. Command names and test layouts depend on the Sentinel CLI version; standardize how tests are run in repositories and CI.

## Logging and Tracing Policy Decisions

Every policy evaluation should produce evidence that can be linked to the Terraform run:

| Field | Meaning |
|---|---|
| `policy_set` / `policy_bundle` | The evaluated policy bundle |
| `policy_version` | Commit or release of the policy |
| `policy_id` | Specific rule that passed/failed |
| `run_id` | Corresponding Terraform/CI run |
| `commit_sha` | Commit that generated the configuration and plan |
| `workspace` / `environment` | State scope and environment |
| `enforcement_level` | Advisory, soft-mandatory, hard-mandatory, or equivalent |
| `result` | Pass, fail, warning, or evaluation error |
| `exception_ref` | Ticket/approval if an override occurred |
| `evaluated_at` | Timestamp when the policy was evaluated |

Diagnostics should state the policy ID, resource address, non-sensitive values, and remediation guidance. Do not print full plan JSON, state, or secret values into logs. Store links to controlled artifacts rather than copying sensitive contents.

When policy evaluation errors due to the engine, import library, or invalid input data, distinguish `evaluation_error` from `policy_fail`. Pipelines must not treat engine errors as a policy pass. For critical security rules, specify fail-closed behavior when evaluation cannot complete.

## Integrating Policies into CI/CD

A pipeline outside HCP Terraform can run OPA/Conftest after generating plan JSON:

```bash
terraform init -lockfile=readonly
terraform validate
terraform plan -out=tfplan
terraform show -json tfplan > plan.json
conftest test plan.json --policy policy/
```

This is an abbreviated sequence. A real pipeline must handle exit codes, store plan artifacts securely, record commit/run metadata, verify exceptions, and ensure apply uses the exact saved plan evaluated by policies. Do not re-run `terraform plan` in the apply job while relying on policy results from the old plan.

With HCP Terraform/Terraform Enterprise, policy sets can be attached to workspaces or supported scopes to evaluate runs inside the platform. Whether policies are evaluated inside the platform or externally in CI, there must be a trusted source of results and an apply path that cannot bypass the policy gate by invoking another command.

Pipeline permission controls:

- Pull requests run plans and policies only within a safe credential scope; untrusted forks must never receive production secrets.
- Production applies run only from protected workflows and least-privilege identities.
- Policy source/version is pinned per run.
- Saved plans and plan JSON are stored in an artifact store with ACLs and retention.
- Apply uses only artifacts with matching commit, workspace, backend, digest, and approval.
- Exceptions must be approved by an authorized person, not controlled solely by a self-set author variable.

## Common Pitfalls

**Policies evaluate HCL while ignoring the final plan.** Modules and providers can produce values or actions different from what source files suggest. For rules about resource changes, evaluate plan JSON or the appropriate `tfplan` import.

**Treating policy engine exit codes as identical to Terraform plan exit codes.** Pipelines need to separately classify Terraform exit codes, policy pass/fail, and engine errors. Do not collapse everything into one boolean status.

**Policies fail unexpectedly on unknown fields.** Identify attributes that can be unknown at plan time, then define fail-closed, controlled deferral, or another verification step. Never default unknown to compliant.

**Policies treat delete like create.** Deleted resources may have no `change.after`. Filter by action and define separate data-protection rules for destroy/replacement.

**Skipping untaggable resource types globally.** Use per-resource-type rules and narrow, justified allowlists; do not create global exceptions that lose tagging control.

**Putting plan JSON into public logs.** Plan JSON may contain sensitive data. Store the file in a protected temporary area and write only necessary metadata to logs.

**Keeping mandatory rules in advisory too long.** Warnings do not stop applies. After the pilot phase, move critical rules to appropriate blocking enforcement and monitor exceptions.

**Unbounded overrides.** Exceptions need an owner, ticket, scope, approval, and expiry; avoid permanent policy skips.

**Applying a different plan from the evaluated plan.** Policy results no longer apply to a different artifact. Attach digests and provenance, and apply the exact saved plan.

**Pipeline continues when the policy engine errors.** Evaluation errors must be distinguished from passes. Configure fail-closed for critical rules and alert when the engine fails to run.

## Pre-Policy-Gate Checklist

| Item | Pass Criteria |
|---|---|
| Purpose | Each policy has a clear security, compliance, standardization, or cost objective |
| Input | Correct selection of config, plan, state, metadata, or cost estimate |
| Scope | Policy set applies to the right workspaces/projects/environments |
| Enforcement | Classified as advisory, soft-mandatory, hard-mandatory, or equivalent CI behavior |
| Unknown values | Clear rules for handling unknown and sensitive values |
| Actions | Distinguishes create, update, delete, replacement, and data resources |
| Tests | Includes pass/fail/unknown/delete fixtures and regression tests |
| Versioning | Policy engine, policy bundle, and input schema are pinned/reviewed |
| Exceptions | Has ticket, owner, approval, scope, and expiration |
| CI/CD | Apply uses the exact saved plan that was evaluated and approved |
| Security | Plan JSON, state, logs, and credentials are protected |
| Audit | Records policy version, run ID, commit SHA, result, and exception reference |
| Operations | Has alerts when the policy engine errors and a policy rollback procedure |

## Conclusion

Policy as code turns security, compliance, and cost standards into rules that can be tested and enforced before Terraform apply. Sentinel fits when you want an integrated policy workflow within Terraform Enterprise/HCP Terraform; OPA/Rego with Conftest fits when an organization wants to evaluate plan JSON in CI or share one policy engine across multiple platforms. Choose the right input data, distinguish warnings from mandatory enforcement, handle unknown and sensitive values explicitly, test policies like source code, and manage time-bound exceptions. Most importantly, policies must evaluate the exact saved plan that will be applied; results, versions, approvals, and artifacts must be linked to create reliable traceability evidence.
