# Reading Plans in JSON Format to Support Automated Policy Checks

## 1. Why Do We Need Plans in JSON Format?

Terraform creates a deployment plan by comparing the desired configuration against state and information the provider reads from infrastructure. When running `terraform plan`, operators typically read a text summary to see which resources will be created, updated, replaced, or destroyed.

In automated workflows, reading text output alone is often insufficient. Inspection tools need to know exactly which resources change, which actions are proposed, which attributes are unknown, and which outputs are affected. Parsing free-form text is fragile when display formatting changes or when Terraform adds new information.

Terraform provides a JSON format for plans so external tools can consume a more stable data structure. JSON can be used to:

- Check whether a plan proposes deleting or replacing critical resources.
- Detect new resources created outside an approved allowlist.
- Enforce policies on deployment regions, instance types, tags, or network settings.
- Compare changes across deployments.
- Generate review reports for pull requests or pipelines.
- Block execution when input data is insufficient for safe evaluation.

A JSON plan does not by itself decide whether a change is safe. It provides structured data for organizational policies to analyze. Evaluation results must still be placed in the context of module, workspace, backend, environment, and approval workflows.

## 2. Creating a Saved Plan and Exporting JSON

To obtain the JSON representation of a specific plan, first create a saved plan using `terraform plan -out`:

```bash
terraform plan -out=tfplan
```

This command saves the computed plan into the `tfplan` file. Then use `terraform show -json` to export the plan as a JSON document:

```bash
terraform show -json tfplan > tfplan.json
```

The output is a structured JSON document describing the saved plan. Automated tools can read this file to inspect resource changes, output changes, unknown information, and other fields.

The workflow looks like this:

```mermaid
flowchart TD
    A["HCL configuration + state"] --> B["terraform plan -out=tfplan"]
    B --> C["Saved plan"]
    C --> D["terraform show -json tfplan"]
    D --> E["JSON plan document"]
    E --> F["Parser / policy checks"]
    F --> G{"Check result"}
    G -->|Pass| H["Review and approval"]
    G -->|Fail| I["Halt pipeline and investigate"]
    H --> J["terraform apply tfplan"]
```

Using the same saved plan for JSON export, review, and apply keeps verification steps tied to the exact plan that was generated. If a new plan command runs after review, the new plan may differ from the inspected JSON; the pipeline must regenerate and re-verify the corresponding artifact.

### Do Not Confuse the Two JSON Output Modes

Terraform has two common JSON interfaces:

| Usage | Purpose | Data |
|---|---|---|
| `terraform show -json tfplan` | Export a saved plan or state as a JSON document | Plan/state structure for analyzing resources and outputs |
| `terraform plan -json` | Emit UI information during planning in machine-readable form | A stream of JSON events describing progress and messages |

If you need to inspect fields such as `resource_changes`, `planned_values`, or `output_changes`, use the JSON document from `terraform show -json`. The `terraform plan -json` stream is meant for UI integration and progress tracking; it does not share the same structure as a plan JSON document.

## 3. Overall Structure of Plan JSON

A plan JSON document typically includes top-level fields such as:

| Field | Meaning |
|---|---|
| `format_version` | Terraform JSON format version |
| `terraform_version` | Terraform version that generated the plan |
| `planned_values` | Expected values after applying the plan |
| `resource_changes` | Proposed changes for resources |
| `resource_drift` | Actual discrepancies Terraform detected compared to prior state |
| `output_changes` | Expected changes to outputs |
| `prior_state` | Representation of state before applying the plan |
| `configuration` | Terraform configuration structure associated with the plan |
| `checks` | Results or status of check conditions in the plan |
| `relevant_attributes` | Attributes relevant to plan changes or evaluations |

Not every field appears in every plan. A field may be absent, empty, or contain details depending on the Terraform version and configuration content. Consumers should handle optional fields safely.

Abbreviated illustrative example:

```json
{
  "format_version": "1.2",
  "terraform_version": "1.x",
  "planned_values": {
    "root_module": {
      "resources": []
    }
  },
  "resource_changes": [],
  "output_changes": {}
}
```

This is only a structural example illustrating key fields, not a complete plan to feed into Terraform. The actual format version is written by Terraform in `format_version`; tools must read that value rather than hardcoding the example.

## 4. Checking `format_version` and `terraform_version`

Before parsing content, consumers should inspect document metadata:

- `format_version` indicates the JSON schema version used by Terraform.
- `terraform_version` indicates the CLI version that generated the plan.

These two fields serve different purposes. Do not use `terraform_version` in place of `format_version` to decide whether a parser understands the JSON structure.

### Compatibility Rules for Consumers

An automated checker should:

1. Read `format_version` before accessing deeper fields.
2. Reject or require a parser upgrade if an unsupported major format version is encountered.
3. Accept compatible changes within the minor version range per designed policy.
4. Ignore new fields the parser does not use, rather than assuming they are invalid.
5. Handle optional or missing fields explicitly.
6. Record `terraform_version` for investigation and reproducibility.

Do not assume every Terraform version emits identical JSON. When upgrading the Terraform CLI, check the JSON format documentation and run consumer tests against plans produced by the new version.

If the parser does not recognize the format, the safe action is to fail the policy check step and require updating the tool. Do not allow deployment to proceed simply because the parser could not find the fields to inspect.

## 5. Reading `resource_changes`

The `resource_changes` field is the primary place to see which resources have changes. Each element typically describes a resource address, resource type, provider, and change details.

An element has a conceptual structure like this:

```json
{
  "address": "aws_instance.app",
  "mode": "managed",
  "type": "aws_instance",
  "name": "app",
  "provider_name": "registry.terraform.io/hashicorp/aws",
  "change": {
    "actions": ["update"],
    "before": {
      "instance_type": "t3.small"
    },
    "after": {
      "instance_type": "t3.medium"
    },
    "after_unknown": {},
    "before_sensitive": {},
    "after_sensitive": {}
  }
}
```

Commonly used fields:

- `address`: the resource address in configuration/state, potentially including module path and instance key.
- `mode`: object mode, typically managed resource or data resource.
- `type`: resource type.
- `name`: local name of the resource.
- `provider_name`: source address of the provider.
- `change`: describes the action and before/after values.

The resource address is crucial when generating reports or applying policies. Do not rely solely on `name`, because different modules or resource types can share the same local name. Use the full `address` to distinguish objects.

### Actions in `change.actions`

The `change.actions` field is an array describing the actions Terraform plans to take:

| Common Value | Meaning |
|---|---|
| `["no-op"]` | No changes needed |
| `["create"]` | Create resource |
| `["read"]` | Read data source |
| `["update"]` | Update resource |
| `["delete"]` | Delete resource |
| `["delete", "create"]` | Replace in destroy-then-create order |
| `["create", "delete"]` | Replace in create-then-destroy order |

Two consecutive actions in the array represent a replacement operation. Their order indicates the replacement strategy planned, which can be affected by lifecycle rules such as `create_before_destroy`.

Policies must check both replacement forms. Searching only for `"delete"` as a standalone single-element array will miss replaced resources because the delete action sits inside a multi-element array.

For example, a rule blocking deletions may need to detect:

- `["delete"]`: resource is deleted.
- `["delete", "create"]`: resource is replaced destroy-first.
- `["create", "delete"]`: resource is replaced create-first.

Depending on policy, teams can categorize replacements separately from pure deletes so reviewers understand the true level of impact.

## 6. Comparing `before` and `after`

Inside `change`, two key fields are:

- `before`: resource values per state before applying.
- `after`: planned values after applying.

Example:

```json
{
  "change": {
    "actions": ["update"],
    "before": {
      "instance_type": "t3.small",
      "tags": {
        "Environment": "dev"
      }
    },
    "after": {
      "instance_type": "t3.medium",
      "tags": {
        "Environment": "test"
      }
    }
  }
}
```

From these two sections, tools can detect that the instance type was upgraded and the environment tag changed. A policy can require additional review if a production resource changes instance type or if a required tag is removed.

Do not assume `before` and `after` always contain every attribute. An attribute may be absent, `null`, unknown, or marked sensitive. Distinguish these cases rather than treating all of them as the same empty value.

### `replace_paths`

Some plans include `replace_paths` to identify the attribute paths forcing a resource to be replaced. This information is helpful for explaining why Terraform proposes replacement.

Illustrative example:

```json
{
  "change": {
    "actions": ["delete", "create"],
    "replace_paths": [
      ["availability_zone"]
    ]
  }
}
```

In this example, modifying the `availability_zone` attribute is indicated as the cause of replacement. Consumers can include this in reports so reviewers understand which change triggered the replacement.

Not every resource change has `replace_paths`. Handle a missing field as a valid case and do not infer replacement reasons if JSON does not supply sufficient data.

## 7. Handling Unknown Values

When a plan is generated, some values cannot be determined until a dependency resource is created or the provider returns results. Terraform represents these values using its unknown mechanism.

In JSON plans:

- `after` may use `null` at an unknown position.
- `after_unknown` marks which attributes are unknown in the planned result.
- For nested objects or collections, `after_unknown` can be a corresponding structure pointing out the exact unknown branches.

Example:

```json
{
  "change": {
    "actions": ["create"],
    "after": {
      "ami": "ami-example",
      "private_ip": null,
      "tags": {
        "Environment": "dev"
      }
    },
    "after_unknown": {
      "ami": false,
      "private_ip": true,
      "tags": false
    }
  }
}
```

Here, `private_ip` is unknown before resource creation. Having `null` in `after` is insufficient to conclude the attribute will actually be null; you must inspect `after_unknown` to see that this is an unknown value.

This is especially important for policies. If a tool only checks `after.private_ip == null`, it can confuse a genuinely null value with an undetermined value.

A policy checking deployment region, CIDR, or public exposure should explicitly define how to handle unknown related data:

- Defer evaluation until the value is available.
- Require manual review.
- Reject the plan if a required attribute must be known beforehand.
- Evaluate known input attributes instead of unknown output attributes.

Do not treat unknown as a safe default value. Unknown means the tool lacks enough information to conclude.

## 8. Identifying Sensitive Data

Terraform can mark attributes or outputs as sensitive in configuration. In plan JSON, fields such as `before_sensitive`, `after_sensitive`, and `sensitive_values` provide metadata indicating where sensitive data resides.

Example:

```json
{
  "change": {
    "actions": ["update"],
    "before": {
      "password": "old-secret-value"
    },
    "after": {
      "password": "new-secret-value"
    },
    "before_sensitive": {
      "password": true
    },
    "after_sensitive": {
      "password": true
    }
  }
}
```

Sensitive masks indicate which attributes are marked sensitive. However, do not assume JSON plans automatically redact or strip secret values. Actual values can still appear inside `before`, `after`, outputs, or other parts of the JSON.

Therefore, treat saved plans and JSON plans as sensitive data:

- Never print full JSON to CI/CD logs.
- Never paste plan contents into public pull request comments.
- Restrict permissions to download plan artifacts.
- Encrypt artifact storage and transit according to organizational policy.
- Set appropriate retention limits.
- Never write secret values into policy reports.
- Store only curated, sanitized fields when generating reports.

`sensitive = true` helps control display in certain Terraform interfaces, but it does not replace protecting state, saved plans, JSON artifacts, or logs.

## 9. Reading `planned_values` and `output_changes`

### `planned_values`

`planned_values` describes the expected values of resources and outputs after the plan is applied. It is useful when tools need to evaluate target state, not only resources that have diffs.

The resource structure normally resides under `planned_values.root_module.resources`, and child modules may appear under `child_modules`.

Abbreviated example:

```json
{
  "planned_values": {
    "root_module": {
      "resources": [
        {
          "address": "aws_s3_bucket.logs",
          "type": "aws_s3_bucket",
          "name": "logs",
          "values": {
            "bucket": "example-audit-logs"
          }
        }
      ],
      "child_modules": []
    }
  }
}
```

Some values may be unknown or absent. Consumers should not treat `planned_values` as a complete record of every final value when attributes exist that are only determined by the provider during apply.

### `output_changes`

`output_changes` describes changes to root module outputs:

```json
{
  "output_changes": {
    "application_endpoint": {
      "actions": ["update"],
      "before": "https://old.example.internal",
      "after": "https://new.example.internal",
      "after_unknown": false,
      "before_sensitive": false,
      "after_sensitive": false
    }
  }
}
```

Tools can use this field to report output changes. However, if an output is sensitive, do not send its value to unprotected logs or reports.

Outputs do not replace `resource_changes`. A resource can change while outputs stay identical; conversely, an output can change due to another dependent value. Check both depending on policy goals.

## 10. Distinguishing Planned Changes from Resource Drift

`resource_changes` describes actions Terraform intends to execute under the plan. `resource_drift` describes discrepancies Terraform detected between prior state and actual state read back by the provider.

Example:

- State records a VM using `t3.small`.
- Someone changes it directly in the cloud console to `t3.medium`.
- During refresh in the plan run, Terraform detects the actual value differs from state.
- `resource_drift` can reflect that discrepancy.

Drift and planned changes are related, not identical:

| Field | Question Answered |
|---|---|
| `resource_drift` | Where has actual infrastructure diverged from prior state? |
| `resource_changes` | What does Terraform intend to do to reach the configured state? |
| `planned_values` | What is the expected state after applying the plan? |

A drifted resource may be updated back to the desired configuration, accepted under new configuration, or receive another action depending on configuration and provider. Inspection tools should inspect both drift and planned actions to distinguish divergence detection from remediation decisions.

Do not automatically treat every drift as an error to delete or revert immediately. It may be an intentional change that needs to be brought into configuration, or an out-of-process edit requiring investigation.

## 11. Building Policy Checks from JSON Plans

An automated checker typically performs these steps:

1. Read the JSON document and verify `format_version`.
2. Confirm `terraform_version` is within the tested range.
3. Iterate through `resource_changes`.
4. Classify actions in `change.actions`.
5. Inspect before/after attributes along with unknown/sensitive masks.
6. Apply rules by resource type, address, module, or environment.
7. Emit pass, warn, or fail results with explanations.
8. Allow the approval step to proceed only when policies pass.

Example policies:

| Policy | Data to Inspect |
|---|---|
| No deleting production databases | `address`, `change.actions`, environment tags or metadata |
| No unencrypted buckets | `type`, `change.after`, unknown state of encryption attribute |
| No opening admin ports to the Internet | Ingress rules in `after`, CIDR, and ports |
| Mandatory Owner tag | Tags in `planned_values` or `change.after` |
| Alert on server replacement | `change.actions` and `replace_paths` |
| Detect drift | `resource_drift` and resource addresses |
| Review endpoint outputs | `output_changes` and sensitive masks |

Policies must be authored against the actual schema of each resource type. Do not assume all providers use the same attribute names or nested structures.

### Example JSON Queries with `jq`

You can use `jq` to extract resources with delete or replace actions:

```bash
jq -r '
  .resource_changes[]?
  | select(
      (.change.actions | index("delete")) != null
    )
  | [.address, (.change.actions | join(","))]
  | @tsv
' tfplan.json
```

This query lists the address and action list of resources containing a delete action. It includes both deleted resources and replaced resources; if a policy must classify them separately, inspect the exact `actions` array.

Example filtering pure delete actions only:

```bash
jq -r '
  .resource_changes[]?
  | select(.change.actions == ["delete"])
  | .address
' tfplan.json
```

Example listing created resources:

```bash
jq -r '
  .resource_changes[]?
  | select(.change.actions == ["create"])
  | .address
' tfplan.json
```

These examples only illustrate query patterns. In real pipelines, handle missing fields, malformed JSON, unsupported versions, and sensitive data; never rely on a short filter command alone to decide production applies.

## 12. Designing Clear Policy Results

A policy tool should return structured results explaining why a plan was accepted or rejected. Example:

```json
{
  "result": "blocked",
  "checks": [
    {
      "name": "no-production-database-delete",
      "status": "failed",
      "resource": "aws_db_instance.production",
      "reason": "Plan contains a delete action for a production database."
    },
    {
      "name": "required-owner-tag",
      "status": "passed"
    }
  ]
}
```

This illustrative output is generated by a policy tool, not by Terraform itself.

Distinguish at least three statuses:

- **Pass:** sufficient data and no policy violations.
- **Warn:** something flagged for reviewer attention, though insufficient grounds to block automatically.
- **Fail:** policy violation or missing mandatory data needed for safe evaluation.

If the parser does not support the format version, cannot read the JSON, or cannot evaluate a critical attribute because it is unknown, do not default to pass. Return fail or review-required depending on risk severity.

Policy results should include only the resource address, rule name, and necessary reason. Avoid copying full `before`, `after`, or outputs that may contain secrets into reports.

## 13. Integrating JSON Plans into CI/CD

A pipeline can be divided into stages:

```mermaid
flowchart TD
    A["Pull request / commit"] --> B["terraform init"]
    B --> C["terraform validate"]
    C --> D["terraform plan -out=tfplan"]
    D --> E["terraform show -json tfplan"]
    E --> F["JSON parser and policy checks"]
    F --> G{"Policies pass?"}
    G -->|No| H["Fail pipeline and report reason"]
    G -->|Yes| I["Review / approval"]
    I --> J["Apply saved plan"]
    J --> K["Record deployment result"]
```

Key guarantees to maintain:

- Plan and JSON are generated from the same commit, configuration, workspace, and backend.
- The plan artifact is bound to the exact pipeline run.
- The JSON parser verifies format version and handles optional fields.
- Policies inspect JSON structure rather than grepping text output.
- Approval gates reference the exact inspected saved plan.
- If configuration, state, or plan changes, regenerate and re-check artifacts.
- Saved plans and JSON artifacts are protected as sensitive data.
- Logs contain only details needed for review, never secrets.

Once the saved plan passes checks, the apply step should use that exact plan file:

```bash
terraform apply tfplan
```

Do not run a fresh `terraform apply` without a saved plan if the goal is ensuring the reviewed artifact is what gets deployed. If the saved plan becomes invalid due to state or configuration changes, generate a new plan and rerun policy checks.

## 14. Common Mistakes When Reading Plan JSON

| Mistake | Consequence | Remediation |
|---|---|---|
| Parsing `terraform plan -json` as a plan document | Expected `resource_changes` structure not found | Use `terraform show -json tfplan` for plan documents |
| Ignoring `format_version` | Parser may misread a new schema | Verify format version before parsing |
| Checking only `["delete"]` | Misses replacements containing a delete action | Inspect the entire `actions` array |
| Treating null as the final value | Confuses unknown with true null | Check `after_unknown` |
| Ignoring sensitive masks | May leak secrets into reports | Check masks and protect the entire artifact |
| Reading only `resource_changes` | Misses drift or output changes | Also check `resource_drift`, `planned_values`, and `output_changes` when appropriate |
| Assuming every field is always present | Parser crashes on optional fields | Handle missing fields and empty collections |
| Applying a different plan from the checked one | Policies no longer match actual changes | Apply the exact reviewed saved plan |

A solid consumer must handle incomplete data and new versions intentionally. Never silently swallow parse errors and allow the pipeline to proceed.

## 15. JSON Plan Review Workflow Before Deployment

When building or operating inspection tools, follow this checklist:

1. Verify the correct root module directory, workspace, and backend.
2. Initialize providers per the reviewed lock file.
3. Generate a saved plan from the commit to deploy.
4. Export JSON using `terraform show -json`.
5. Check `format_version` and `terraform_version`.
6. Read `resource_changes` to classify create, update, delete, and replace.
7. Inspect `before`, `after`, `after_unknown`, and sensitive masks.
8. Inspect `resource_drift` if evaluating actual divergence.
9. Evaluate `planned_values` and `output_changes` against policies.
10. Produce pass/warn/fail reports without leaking secrets.
11. Require reviewers to approve the exact saved plan.
12. Apply the exact checked saved plan and record deployment results.

For critical resources such as databases, network gateways, or data buckets, policies should clearly define which actions to block, which require extra approval, and which require manual operator evaluation.

## 16. Summary

`terraform show -json tfplan` exports a saved plan into a JSON document so automated tools can inspect structured changes. `format_version` identifies the schema, `resource_changes` describes per-resource actions, `planned_values` reflects expected state, `output_changes` describes outputs, and `resource_drift` reflects detected divergence.

During analysis, handle all action forms, distinguish unknown from null, inspect sensitive masks, and protect artifacts because JSON can contain sensitive data. Policy tools must handle versions and optional fields, explain pass/warn/fail clearly, and tie review results to the exact saved plan applied. This enables automated checks while maintaining traceability and control over infrastructure changes.
