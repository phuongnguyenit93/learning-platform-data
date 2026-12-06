# Reading state for investigation and avoiding direct JSON edits

## 1. What role does state play in Terraform?

Terraform uses state to record the infrastructure objects a configuration manages. State links resource addresses in configuration with identifiers and attributes of real-world objects managed by providers. This enables Terraform to compare the desired configuration against the known state and plan the next set of changes.

For example, the configuration has a resource:

```hcl
resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = "t3.small"
}
```

State can store the address `aws_instance.app`, the AWS-assigned ID, current machine type, subnet, tags, and other attributes returned by the provider. When the configuration changes `instance_type` to `t3.medium`, Terraform uses state and refreshed data from the provider to determine the required actions.

State is not simply a copy of HCL configuration. It contains data linked to real resources, management metadata, and potentially sensitive information. Some attributes in state are not declared directly in configuration yet are still required for Terraform to manage resource lifecycles.

Therefore, when investigating incidents, operators need to know how to read state with appropriate Terraform commands, understand the limitations of JSON, and protect exported data.

## 2. Distinguishing configuration, state, and real-world infrastructure

These three components answer different questions:

| Component | Role | Example |
|---|---|---|
| HCL configuration | Desired state described in code | `instance_type = "t3.small"` |
| Terraform state | What Terraform currently records and manages | Resource address, ID, known attributes |
| Real-world infrastructure | Objects currently existing on the platform | Running EC2 instance in AWS |

When someone modifies a resource directly in the cloud console, real-world infrastructure may differ from state. When HCL configuration is modified but not yet applied, configuration may also differ from state. Terraform needs to reconcile these sources to determine drift and proposed changes.

This can be visualized as:

```mermaid
flowchart TD
    A["HCL Configuration"] --> D["Terraform plan"]
    B["Terraform state"] --> D
    C["Real-world infrastructure / provider refresh"] --> D
    D --> E["Execution plan"]
```

State is crucial data during reconciliation, but it is not the sole source of truth for the cloud's current status. It may not reflect changes that recently occurred outside Terraform until the provider refreshes during a plan or suitable operation.

## 3. Common commands for reading state

Terraform provides dedicated commands to inspect state without opening and editing the JSON file manually.

| Command | Purpose |
|---|---|
| `terraform state list` | List resource addresses recorded in state |
| `terraform state show ADDRESS` | Display attributes of a specific resource |
| `terraform show` | Display current state or saved plan in a human-readable format |
| `terraform show -json` | Output state or saved plan as structured JSON |
| `terraform state pull` | Download current state and output the JSON state representation to stdout |

Each command fits a different investigative question. Start with a narrow-scope command, and only export detailed data if genuinely necessary.

### Listing resource addresses

```bash
terraform state list
```

This command displays resource addresses currently managed by state. For example:

```text
aws_vpc.main
aws_subnet.private["app"]
aws_instance.service["api"]
module.database.aws_db_instance.primary
```

Addresses can include module paths, `count` indices, or `for_each` keys. These are the addresses used in other state commands and migration operations.

`terraform state list` helps answer:

- Which resources is Terraform managing?
- Which module does a resource reside in?
- Which `count` or `for_each` instances does a resource have?
- Does an expected resource address appear in state?

This command lists what is in state, not all resources existing in the cloud account. A manually created object that has not been imported into state will not appear.

### Displaying a specific resource

```bash
terraform state show 'aws_instance.service["api"]'
```

This command shows the attributes state stores for a specific address. It is useful when checking the ID, subnet, tags, security groups, or other attributes of a resource.

For a resource in a module:

```bash
terraform state show 'module.database.aws_db_instance.primary'
```

For a resource using `count`:

```bash
terraform state show 'aws_instance.worker[0]'
```

For addresses containing quotes and keys, wrap the address in quotes suitable for your shell so Terraform receives the exact string. The examples above use Bash-style shell syntax.

This command displays only a single resource, making it easier to review than exporting the entire state. However, the output may still contain sensitive attributes; treat the output as data requiring protection.

## 4. Using terraform show to read state

The command:

```bash
terraform show
```

displays the current state in a human-readable format. If passed a saved plan, the command can display the contents of that plan:

```bash
terraform show tfplan
```

The human-readable output is suited for operators to quickly view resources and attributes. It is not a stable machine-readable format for automated tools to parse.

You can use `terraform show -json` to output JSON structure:

```bash
terraform show -json
```

Without a filename argument, Terraform outputs the JSON representation of the current state. If a saved plan is passed, the command outputs the JSON of the plan:

```bash
terraform show -json tfplan
```

Distinguish the two cases:

- JSON of the current state describes the values currently recorded in state.
- JSON of a saved plan describes the planned state, changes, and plan-related details.

A tool analyzing plan changes should receive the JSON of a saved plan. A task investigating current state needs to understand the state JSON structure rather than assuming plan-specific fields like `resource_changes` always exist.

## 5. Using terraform state pull when a JSON snapshot is needed

The command:

```bash
terraform state pull
```

downloads the current state from the configured backend and prints the state contents to stdout. With the local backend, it reads state from the working environment; with a remote backend, it retrieves the state snapshot from the corresponding backend.

You can redirect output to a file for investigation:

```bash
terraform state pull > state-snapshot.tfstate
```

This file is a copy of state data and may contain sensitive information. Store it only in a protected location with restricted access permissions and an appropriate retention policy. Do not place snapshots into repositories or public artifact directories.

### How do state pull and show -json differ?

| Criterion | `terraform state pull` | `terraform show -json` |
|---|---|---|
| Input | Current state from backend | Current state or saved plan |
| Output | State JSON representation | JSON formatted by Terraform according to the show schema |
| Purpose | Retrieve a state snapshot for investigation or controlled backup | Read structured state/plan for inspection |
| Stability | Internal state format, not a stable API for editing | Versioned JSON format; check compatibility |
| Security | May contain all sensitive state data | May also contain sensitive values |

Do not use `terraform state pull` as a way to grab JSON and edit it directly. This command is for reading snapshots; state-modifying operations must use controlled Terraform workflows and commands.

## 6. Recognizing components in state JSON

A state JSON file contains metadata and resource data. Common fields in a state snapshot include:

| Field | High-level meaning |
|---|---|
| `version` | State format version |
| `terraform_version` | Terraform version that wrote the state |
| `serial` | Sequence number of the state snapshot |
| `lineage` | Identifier of the state line |
| `outputs` | Outputs stored in state |
| `resources` | Resources managed by Terraform |
| `check_results` | Check results information if present |

Abridged illustrative example:

```json
{
  "version": 4,
  "terraform_version": "1.x",
  "serial": 12,
  "lineage": "example-lineage-id",
  "outputs": {},
  "resources": []
}
```

This is only an example to recognize metadata, not a complete state file or a template for creating new states. Detailed fields and structures may vary across Terraform versions and state contents.

### version, serial, and lineage

- `version` indicates the state format version. Do not alter this value arbitrarily.
- `serial` increments with state writes. It helps Terraform identify newer snapshots and protect against certain stale state writes.
- `lineage` identifies a state line. It helps distinguish independent states, even when they contain similar resources.

These fields are important metadata for consistency. Manual edits can cause Terraform to reject the state or invalidate safety checks during state writes.

### Resources and instances

In state JSON, a resource can include module, mode, type, name, provider, and a list of instances. Each instance stores its own data such as schema version, attributes, and other metadata.

A resource using `for_each` can have multiple instances with different keys. A resource using `count` can have instances by index. Therefore, do not infer addresses solely from resource names; look at both the module path and instance key/index.

## 7. Cross-referencing state addresses with configuration

When investigating a resource, start from the address shown by `terraform state list`, then cross-reference it with the corresponding HCL block.

For example, state lists:

```text
module.application.aws_instance.service["api"]
```

The address indicates:

- The resource belongs to the `application` module instance.
- The resource type is `aws_instance`.
- The local name is `service`.
- The instance key is `api`.

You can then inspect details:

```bash
terraform state show 'module.application.aws_instance.service["api"]'
```

If the address no longer appears in the configuration, the resource may have been renamed, moved to a module, removed from code, or the state may not have been migrated yet. Do not immediately delete the address from state. First determine whether the real-world object still exists and whether the configuration change was intentional.

If the resource changed address due to refactoring, a `moved` block can be used so Terraform understands the same object is now managed under the new address. If the resource already exists outside Terraform, consider importing it. If you want to stop managing it while keeping the resource, `terraform state rm` is an intentional operation whose consequences must be understood.

## 8. Reading state to investigate drift

Drift is the difference between desired configuration, state, and real-world infrastructure. Someone may modify a resource directly on the platform, or another system may adjust attributes that Terraform also manages.

An investigation workflow can start as follows:

1. Confirm the right root module directory, workspace, and backend.
2. Use `terraform state list` to locate the resource address.
3. Use `terraform state show ADDRESS` to view the attributes Terraform currently records.
4. Run `terraform plan` so Terraform refreshes information from the provider and compares it with configuration.
5. Read the plan output to inspect proposed drift, updates, replacements, or deletions.
6. Determine whether the change outside Terraform was intentional or an unapproved operation.

Do not conclude that real-world infrastructure definitely matches state just because `state show` displays a value. State may be stale relative to the provider. A fresh plan with refresh is the way to check differences from the provider's perspective.

### Refresh-only plan

When the goal is to see how Terraform would update state to match the real-world status read by the provider, you can use:

```bash
terraform plan -refresh-only
```

This command plans state updates caused by refresh without proposing remote configuration changes the way a regular plan does. Review the results before applying:

```bash
terraform apply -refresh-only
```

Applying refresh-only updates state according to the information read by the provider without trying to force infrastructure back to the desired configuration. It does not replace investigating the cause of drift; afterward, still run a full plan to see where configuration and infrastructure still differ.

Do not use refresh-only to silently accept every out-of-process change. Before updating state, confirm the actual change is valid and approved.

## 9. Why should state JSON not be edited directly?

State is an internal structure maintained jointly by Terraform and providers. Beyond readable attributes, it also holds metadata, schema versions, dependency references, and information required for Terraform to identify objects.

Directly editing JSON can cause:

- Invalid syntax or structure expected by Terraform.
- Loss of attributes or metadata required by the provider.
- Wrong resource addresses or instance keys.
- Wrong lineage or serial.
- Broken links between configuration and real-world objects.
- Terraform proposing unintended creations or deletions of resources.
- State rejection when pushing to the backend.
- Unpredictable behavior in subsequent plan/apply runs.

Even if JSON still parses cleanly, that does not prove the state is semantically valid. A syntactically valid JSON file can contain inconsistent schemas or relationships.

Do not edit state using text editors, `jq`, custom scripts, or string-replacement operations. Use the Terraform commands designed for each type of change so Terraform can maintain metadata and safety checks.

## 10. Choosing the right Terraform command instead of editing JSON

| Need | Approach to consider |
|---|---|
| View resource addresses | `terraform state list` |
| View attributes of a resource | `terraform state show ADDRESS` |
| View state in readable form | `terraform show` |
| Output JSON for analysis | `terraform show -json` |
| Retrieve a state snapshot | `terraform state pull` |
| Change a resource address in state | `moved` block or `terraform state mv` |
| Stop managing a resource while keeping the cloud object | `terraform state rm` |
| Bring an existing object under management | Import block or `terraform import` |
| Switch provider source in state | `terraform state replace-provider` |
| Restore state from a verified snapshot | Controlled restore procedure and appropriate state tools |

The commands in the table have different impacts. Some are read-only; some modify state and require careful review. Do not choose a command merely because it makes a visible error go away.

### Moving addresses with a moved block

When renaming a resource or moving a resource into a module, a `moved` block can be used in configuration:

```hcl
moved {
  from = aws_instance.app
  to   = module.application.aws_instance.app
}
```

Terraform understands that the object managed under the old address is moving to the new address. Run plan to confirm Terraform recognizes the state move operation rather than proposing an unwanted destroy/create.

### Moving with terraform state mv

For a controlled state operation:

```bash
terraform state mv \
  'aws_instance.app' \
  'module.application.aws_instance.app'
```

This command changes the object's address in state. The destination configuration must exist and match the moved resource. Before running it, verify the backend, workspace, source, and destination addresses; afterward, run plan to check the result.

Prefer `moved` blocks when you want to record migrations alongside source code and help environments apply changes consistently. `state mv` is useful in special operational situations, but must be managed carefully because it directly modifies current state.

### Unmanaging with terraform state rm

```bash
terraform state rm 'aws_instance.legacy'
```

This command removes the address from state without deleting the real-world object on the platform. If the resource remains in configuration, the next plan may propose creating a new object because Terraform no longer has a link to the old object.

Use only when intentionally stopping management of the resource or preparing another import/migration workflow. If you want to delete infrastructure, use a proper destroy workflow instead of removing the address from state.

### Importing an existing object

If a resource already exists in the cloud but is not yet managed by Terraform, use an import block or import command appropriate for your Terraform version:

```hcl
import {
  to = aws_instance.legacy
  id = "i-0123456789abcdef0"
}
```

The import block declares the object to bring into state. Then run plan to verify whether the resource address and configuration match the actual object. Import only creates a link in state; it does not automatically ensure the HCL configuration fully describes the desired state.

## 11. Backing up and protecting state before operational tasks

Before an operation that can modify state, a verified recovery capability is required. Backup methods depend on the backend:

- With a remote backend, use versioning, snapshots, or backup mechanisms provided by the backend.
- With the local backend, back up state following a controlled procedure and protect access permissions.
- If exporting a snapshot via `terraform state pull`, store it in a secure location; do not commit it to Git.
- Record the workspace, backend, timestamp, and purpose of the snapshot.
- Test the restore procedure in an appropriate environment before needing it in production.

State can contain passwords, tokens, private keys, connection strings, initialization data, and other sensitive attributes. Declaring a variable `sensitive = true` does not mean that value is omitted from state.

Protection principles:

- Restrict state read permissions following least privilege.
- Encrypt state at rest and in transit.
- Enable backend versioning or recovery mechanisms when supported.
- Use state locking to avoid concurrent write operations.
- Do not place state, backups, or plan artifacts in public repositories.
- Do not print the full state into CI/CD logs or tickets.
- Establish retention periods and secure deletion procedures.

## 12. State locking and concurrent operations

With backends supporting locking, Terraform locks state during protected operations to prevent multiple processes from writing simultaneously and causing lost updates. State locking is especially important when multiple people or runners work on the same workspace.

When needing to wait for a lock for a period of time, certain commands support the option:

```bash
terraform plan -lock-timeout=5m
terraform apply -lock-timeout=5m
```

Do not disable locking with `-lock=false` just to bypass a lock error. First, identify which process holds the lock, whether it is still active, and whether there is a procedure for handling stale locks.

Do not manually delete lock records or edit state metadata. If a lock appears stuck, use appropriate backend procedures and Terraform commands after verifying no operation is still running.

State-reading commands generally carry lower risk than state-modifying commands, yet they can still access sensitive data and require the right workspace/backend. Before running an impactful state command, always verify the execution context.

## 13. Why is state JSON not a stable editing API?

Terraform provides a JSON format to represent state and serve certain data-reading interfaces. However, the state format is an internal structure that can change across Terraform versions and provider schemas.

Reasons not to treat it as an editing API:

- Providers can change schemas and how attributes are stored.
- Terraform can add metadata or internal fields.
- Instances can contain private data managed by providers.
- State has lineage, serial, and consistency-control information.
- A manual change may be valid JSON yet invalid for Terraform's logic.
- Backends may have their own versioning, locking, and state validation mechanisms.

JSON can be used for analysis, reporting, or supporting investigations, but should be treated as read-only data. If state links need modification, use appropriate state commands or migration blocks.

When writing tools that read JSON, handle optional fields and versions cautiously. Do not build tools that assume field ordering or internal structures remain fixed forever.

## 14. Investigating a state-skewed resource: example workflow

Suppose a virtual machine appears to be running, yet Terraform plan proposes creating a new one. You can investigate in order:

**Step 1 — Confirm the right context**

```bash
terraform workspace show
terraform providers
```

Confirm workspace and provider dependencies. Check the backend per team procedures to avoid investigating the wrong environment.

**Step 2 — Check addresses in state**

```bash
terraform state list
```

Look for the expected resource address. If missing, the resource may not have been imported, may have been removed from state, or may sit at another address.

**Step 3 — View resource details**

```bash
terraform state show 'aws_instance.app'
```

Cross-check the ID and attributes against the object on the platform using authorized tools. Do not share outputs containing secrets.

**Step 4 — Generate a plan to refresh and reconcile**

```bash
terraform plan
```

Check whether Terraform detects drift, resource replacement, or a resource unmanaged by state.

**Step 5 — Choose an approach**

- If the resource only changed address due to refactoring, consider a `moved` block or `state mv`.
- If the resource exists but is unmanaged, consider importing it.
- If you want to stop managing while keeping the object, consider `state rm`.
- If the provider reads incorrectly or lacks attributes, investigate the provider/version and API.
- If state is corrupted, use a verified backup and restore procedure rather than editing JSON manually.

**Step 6 — Verify after resolution**

Run a full plan and review all changes. Do not declare success merely because a state command finished; verify Terraform links the right object and the subsequent plan is appropriate.

## 15. Common errors when reading state

| Symptom | Possible cause | Solution |
|---|---|---|
| Resource missing from `state list` | Not imported, removed from state, or at another address | Check configuration, module path, and import/migration procedures |
| Attributes in state differ from cloud console | State not refreshed or drift occurred | Run plan with refresh and investigate provider |
| State show cannot find address | Wrong module path, index, or `for_each` key | Obtain exact address from `state list` |
| JSON lacks expected fields | Reading state instead of plan or different format | Identify JSON source and check schema/version |
| Cannot write state due to lock | Another process is operating | Verify lock owner and wait or handle per procedure |
| State push rejected | Lineage/serial or safety conditions not met | Stop, check state source and recovery procedure |
| Plan proposes creating an already existing resource | State lacks link or address changed | Consider import or `moved`/`state mv` |
| Snapshot contains secrets | State stores sensitive attributes | Restrict permissions, encrypt, and delete copies per policy |

When encountering state errors, do not start by editing the JSON file. First identify the backend, workspace, resource address, and action Terraform is proposing.

## 16. Checklist for reading state safely

Before investigating:

- Confirm the right root module, workspace, and backend.
- Identify the question to answer to pick the right read command.
- Check state access permissions and where output will be stored.
- Use `state list` to find addresses before inspecting details.
- Use `state show` for a specific resource whenever possible.
- Only export JSON or pull the full state when deep analysis is required.

When inspecting JSON:

- Distinguish state JSON from plan JSON.
- Read metadata such as version, serial, and lineage.
- Do not assume all fields are always present.
- Do not confuse null with unknown values if reading a plan.
- Treat all snapshots and outputs as sensitive data.
- Do not modify contents using editors or scripts.

When state changes are needed:

- Clearly define whether the goal is move, import, remove, or restore.
- Back up via backend mechanisms prior to risky operations.
- Use Terraform commands or migration blocks designed for that purpose.
- Maintain state locking and verify the right workspace.
- Run plan after the operation and review all changes.
- Record the reason, operator, and outcome per operational procedures.

## 17. Key takeaways

Use `terraform state list` to find addresses, `terraform state show` to inspect a single resource, `terraform show` to read state in a readable format, and `terraform show -json` or `terraform state pull` when structured data is needed. Distinguish state JSON from plan JSON, as they serve different purposes and have different structures.

State JSON is important internal data that may contain secrets and metadata protecting consistency. Do not edit it directly with a text editor or JSON-processing tools. When needing to move, import, stop managing, or restore resources, use `moved` blocks, import blocks, or appropriate state commands; backups, locking, and a full plan afterward help reduce the risk of misaligning configuration, state, and real-world infrastructure.
