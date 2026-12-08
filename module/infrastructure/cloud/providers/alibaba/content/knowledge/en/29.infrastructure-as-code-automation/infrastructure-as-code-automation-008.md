# Importing Existing Resources and Detecting Configuration Drift on Alibaba Cloud

## 1. Context and Objectives

In the `CLOUD_PROVIDERS_ALIBABA` module, learners design and operate Alibaba Cloud infrastructure spanning **RAM, VPC, ECS, OSS, and databases** through containers, serverless, and event integration. When adopting Infrastructure as Code (IaC), many organizations already run hundreds of resources created via console, APIs, scripts, or incident hotfixes. These cannot simply be torn down and rebuilt from scratch because they hold live data, IP addresses, application bindings, and production dependencies.

This lesson belongs to the **IaC and Automation** chapter and answers two questions:

1. **Importing existing resources:** how do you bring live Alibaba Cloud resources into **Terraform** or **Resource Orchestration Service (ROS)** to manage them as code without accidentally recreating or deleting them?
2. **Configuration drift:** how do you detect when live configurations change outside IaC, distinguish intentional changes from dangerous deviations, and bring systems back to an approved state?

After completing this lesson, learners will be able to:

- Explain the differences between **IaC source code (desired configuration)**, **Terraform state/ROS stack template**, **actual cloud resource configuration**, and **drift**.
- Prepare an inventory and import prerequisites, identifying resource identifiers, ownership, read permissions, and change boundaries.
- Perform **Terraform imports** via CLI or `import` blocks, generate HCL from live resources, and verify plans before taking ownership.
- Import resources into ROS via **change sets**, use `DeletionPolicy: Retain`, and check drift after import.
- Schedule periodic checks using `terraform plan -refresh-only`, standard plans, and ROS `DetectStackDrift`, while understanding each tool's detection limits.
- Choose cleanly among **reconciling live infrastructure back to desired code**, **accepting live changes into IaC**, or **releasing resources from IaC management** through controlled workflows.

**Running Scenario:** The `order-api` system runs on an ECS instance inside a VPC with a vSwitch and Security Group, storing files in OSS. Its infrastructure was provisioned manually in an Alibaba Cloud account. The team wants to onboard it incrementally into Terraform or ROS with zero API downtime, then detect if anyone later modifies the Security Group, ECS settings, or OSS public access via the console.

> **Important:** All IDs, bucket names, regions, CIDRs, and status values in this lesson are **educational examples**. Import commands modify **IaC management state**, which affects subsequent deployments. Operate only on authorized resources and inspect every plan; `apply` or ROS change-set execution can alter live resources if additional actions accompany the import.

## 2. IaC Management and Drift Mechanics

### 2.1. Three Sources of Truth to Reconcile

```mermaid
flowchart LR
    A["Git: desired IaC config"] -->|"Plan / Change Set"| P["Compare and inspect changes"]
    S["Terraform state / ROS stack"] --> P
    R["Alibaba Cloud: actual VPC, ECS, OSS..."] -->|"Read / Refresh / Detect"| P
    P --> D{"Outcome?"}
    D -->|"Match"| OK["No action needed"]
    D -->|"Differ"| TRI["Determine drift vs. intentional change"]
    TRI -->|"Revert to baseline"| BACK["Approved IaC update / apply"]
    TRI -->|"Accept live state"| ACCEPT["Update code/template + review"]
    TRI -->|"Out of scope"| OUT["Hand off or remove from state/stack"]
```

**Desired configuration** is the code defining the intended state—for instance, a Security Group permitting HTTPS only from a load balancer. **Actual configuration** is what cloud APIs report at inspection time. **Terraform state** stores the mapping between HCL logical addresses and physical resource IDs plus known attributes. A **ROS stack** records its template, parameters, logical/physical resource IDs, and deployment state.

**Drift** typically arises when someone or an external system modifies a cloud resource outside the IaC pipeline—for example, opening port 22 to `0.0.0.0/0` in the console while HCL/templates still specify port 443 from a restricted CIDR.

Distinguish **drift** from three easily confused cases:

- **Undeployed desired changes:** code was updated in Git but not yet applied, so `plan` shows pending changes; this is expected divergence before deployment, not out-of-band tampering.
- **Unrefreshed state:** state holds stale snapshots even though live infrastructure changed; refreshing during `plan` surfaces the updated remote values.
- **Unmanaged attributes:** changes to properties that IaC does not declare, read, or support in its schema; an empty plan **does not guarantee** zero drift across the entire cloud environment.

### 2.2. What Does Import Mean?

**Importing** links an existing **physical resource ID** to an IaC **logical address**. It neither copies data nor creates a duplicate resource.

| Aspect | Before import | After successful import |
| --- | --- | --- |
| Alibaba Cloud resource | Already exists with a fixed ID | Usually keeps its physical ID and stays running |
| Terraform HCL / ROS template | Missing or draft only | Contains a declaration matching the managed resource |
| State / Stack | Does not track the resource | Records the logical ↔ physical link and fetched attributes |
| Change process | Ad-hoc console/API/scripts | Governed by IaC plans/change sets, reviews, and approvals |
| Risk | Poor history tracking, hidden drift | **IaC can alter or delete the resource** if config is wrong or applied carelessly |

Importing **neither secures a resource automatically nor produces optimal code**. The critical step is **reconciling immediately after import so `plan` proposes no unintended updates, replacements, or deletions**.

## 3. Choosing Terraform, ROS, or Read-Only References

| Criterion | Terraform (`aliyun/alicloud` provider) | Alibaba Cloud ROS | Data source / external reference |
| --- | --- | --- | --- |
| Best suited for | Existing Terraform adoption, multi-cloud, GitOps/CI | Alibaba Cloud-centric native stacks and change sets | Only reading IDs/attributes without owning lifecycle |
| Import mechanism | `terraform import`, `import {}`, generated HCL, batch tools | Import into new or existing stack via **change set** | Usually **no import needed** |
| Desired config source | HCL + variables/modules/provider version | ROS template (YAML/JSON) + parameters | Configuration references lookup results |
| Drift detection | `plan -refresh-only` and standard `plan` vs. HCL | `DetectStackDrift` / resource/stack-group drift | Read-only checks via separate APIs |
| State storage | Terraform state, typically OSS backend + locking | Service-managed ROS stack state | Owns no resources |
| Risks to control | Wrong address, exposed state, unintended replacement | Mismatched template, wrong ID, careless change-set execution | Relies on external ID/owner; no lifecycle control |

**Ownership rule:** each physical resource should have **one authoritative system managing its configuration changes**. Multiple systems may read the same resource, yet Terraform, ROS, and auto-remediation scripts must not concurrently manage the same property without clear boundaries.

If you only need an existing VPC ID to launch a new ECS instance, use a **Terraform data source** or parameter rather than importing the entire VPC. Import only when the organization genuinely intends to hand lifecycle ownership of that VPC to IaC.

## 4. Preflight Before Importing Production Resources

### 4.1. Building an Inventory and Dependency Map

Minimum handover table:

| Field | Illustrative example | Meaning |
| --- | --- | --- |
| Account / environment | `prod-shared` | Permission and account boundary |
| Region | `ap-southeast-1` | Provider/stack must match resource region |
| Resource type | `alicloud_instance` / `ALIYUN::ECS::Instance` | Determines schema and import support |
| Physical ID | `i-example123` | Import identifier, not display name |
| Resource address / logical ID | `alicloud_instance.legacy_api` / `LegacyApi` | Name in HCL or ROS stack |
| Owner | `platform-team` | Approver for import and drift remediation |
| Criticality | `high` | Downtime/rollback policy tier |
| Dependencies | `vpc-id, vswitch-id, security-group-id` | Prevents partial imports from breaking links |
| Backup/restore | `snapshot-id, recovery runbook` | Recovery plan if an apply goes wrong |
| Current config | `instance_type, tags, SG rules...` | Baseline to match against desired code |
| Change freeze | `production window` | Window blocking manual console edits |

Also verify: RAM permissions, API quotas, instance status, compliance rules, resource locks/deletion protection, any existing management layer (legacy ROS stack, another Terraform state, Pulumi, another Terraform Cloud workspace), and Auto Scaling or controller actions.

### 4.2. Mandatory Preparation Steps

1. **Confirm single ownership:** never import a resource still managed by another stack or state without resolving ownership first.
2. **Capture live state:** export properties from console/API using an authorized identity, recording UTC timestamp and physical ID without copying credentials.
3. **Back up before changing state:** take an encrypted, access-restricted Terraform state backup; stateful resources require snapshots/backups and tested restore plans.
4. **Pin tool versions:** lock Terraform CLI, `aliyun/alicloud` provider, and ROS template conventions; avoid upgrading tools in the middle of importing a complex system.
5. **Configure safeguards:** plan/change-set review, code-owner approvals, `prevent_destroy` where appropriate, and `DeletionPolicy: Retain` for ROS imports.
6. **Canary in staging:** test the workflow on one non-critical resource before batching.
7. **Define acceptance criteria:** accurate physical ID post-import, clean plan with zero surprise actions, passing app smoke tests, and a clean drift check.

**Never run `terraform apply` solely because `terraform import` printed “Import successful!”** Import only updates state; it does not prove your HCL matches live infrastructure.

## 5. Terraform: Importing an ECS Resource with an `import` Block

Terraform **v1.5 and later** supports declarative `import {}` blocks and `terraform plan -generate-config-out` (generated output details can vary across versions). This example adopts **one ECS instance** into a workspace **that does not yet manage it**:

```text
Region            = ap-southeast-1
Physical ECS ID   = i-example123456
Terraform address = alicloud_instance.legacy_api
Owner             = platform-team
```

`i-example123456` is an illustrative placeholder, not a live ID.

### 5.1. Declaring the Provider and `import` Block

Create HCL inside an **isolated Terraform workspace with a secured backend**, e.g., `main.tf`:

```hcl
terraform {
  required_version = ">= 1.5.0"
  required_providers {
    alicloud = {
      source = "aliyun/alicloud"
      # Pin a specific version in your organization using version constraints
      # and .terraform.lock.hcl after compatibility verification.
    }
  }
}

provider "alicloud" {
  region = "ap-southeast-1"
  # Credentials should come from a RAM role/STS/CI identity.
}

import {
  to = alicloud_instance.legacy_api
  id = "i-example123456"
}
```

Leaving `resource "alicloud_instance" "legacy_api" {}` undeclared lets Terraform attempt to **generate configuration** from remote API data:

```bash
# Run in the directory containing main.tf and configured backend.
terraform version
terraform init
terraform validate

# Writes to a NEW file; never specify an existing filename.
terraform plan -generate-config-out=generated_ecs.tf
```

**This is a read/plan command, not the actual import.** Terraform writes suggested HCL into `generated_ecs.tf`. Inspect every argument carefully: defaults, computed/read-only fields, disk/interface/SG references, instance type, tags, and replacement-triggering arguments. Generated files are **drafts** that may contain invalid or conflicting fields; edit and validate them against the provider schema.

Never push passwords, secret-bearing user data, or sensitive state/plans to public pull requests. If generation surfaces sensitive fields, move them to secure configuration sources (RAM roles, KMS/Secrets Manager) and keep only safe variables/metadata.

### 5.2. Reviewing Before Executing the Import

After refining `generated_ecs.tf` to match live state and policy:

```bash
terraform fmt -check
terraform validate
terraform plan -out=adopt.tfplan

# Inspect the plan only if you hold appropriate access rights.
terraform show -no-color adopt.tfplan
```

Target output for this lab step:

```text
Plan: 1 to import, 0 to add, 0 to change, 0 to destroy.
```

If the plan proposes `-/+` (replace), `-` (destroy), or unexpected updates, **stop** and fix the HCL or import mapping. If the workspace holds other resources, review the **entire** plan, not just the imported resource lines.

Once an authorized reviewer approves the plan:

```bash
# Execute ONLY after review/approval in an authorized environment.
terraform apply adopt.tfplan
terraform state list
terraform state show alicloud_instance.legacy_api
terraform plan
```

When a plan contains only an **import**, Terraform writes the state link without recreating the ECS instance. However, if other changes appear in the same plan and get applied, Terraform will execute them. Post-import, run `terraform plan` aiming for **No changes** and verify instance and application health.

### 5.3. CLI Import When a Resource Block Already Exists

For older workflows or single-resource imports, declare the **resource address in HCL**, initialize the backend, and verify the physical ID:

```hcl
# Scaffold allowing Terraform to recognize the address.
# Use only during import and fill in full attributes
# matching live state before any apply.
resource "alicloud_instance" "legacy_api" {}
```

```bash
terraform init
terraform import alicloud_instance.legacy_api i-example123456
terraform state show alicloud_instance.legacy_api
terraform plan
```

Per provider documentation, `alicloud_instance` uses the **ECS instance ID** as its import ID. For other resources such as Security Group rules, the import ID can be a **composite string of multiple attributes**; always check the **Import** section for your exact resource and provider version.

`terraform import` updates **Terraform state** to bind the resource to the address without writing HCL automatically. Leaving an empty scaffold causes subsequent plans/applies to propose updates or replacements. Complete the configuration before automating in CI.

### 5.4. When to Use Batch Import

Alibaba Cloud documents **Terraformer/`aliterraformer`** and **import existing resources** features in IaC Service for generating code and state in bulk. While useful as a starting point for hundreds of resources, human review remains essential because:

- Auto-generated logical names can be hard to maintain.
- Dependency graphs across VPC/vSwitch/SG/ECS and ALB/OSS/RDS may be incomplete.
- Read-only or deprecated attributes often appear in generated HCL.
- Attributes controlled by autoscaling, Kubernetes, or managed services should not be pinned in Terraform.
- Importing the wrong account/region or colliding states scales blast radius dangerously.

Start with 1–3 resources as a pilot, then batch along **network, compute, data, security, and application** boundaries with per-batch acceptance checklists.

## 6. Terraform State: Storage, Locking, and Protection

### 6.1. State Contains Sensitive Information

Terraform state maps resource addresses to real IDs and can hold **metadata, outputs, and secrets** as sensitive data; marking values `sensitive` in CLI does not strip them from state. Never commit `terraform.tfstate`, `*.tfplan`, JSON plans, or backend credential files to Git.

For teams, use a **remote backend** with RBAC, encryption, versioning, and locking so two processes cannot mutate state concurrently.

### 6.2. OSS Backend and Tablestore Locking

Terraform's **OSS backend** stores state in an OSS bucket and supports **Tablestore** locking when configured properly. Illustrative HCL shape (supply **real** bucket, region, and Tablestore instance/table/endpoint after provisioning):

```hcl
terraform {
  backend "oss" {
    bucket             = "example-private-tf-state"
    prefix             = "production/order-platform"
    key                = "terraform.tfstate"
    region             = "ap-southeast-1"

    tablestore_endpoint = "https://<actual-tablestore-endpoint>"
    tablestore_table    = "terraform_state_lock"
  }
}
```

This is a **configuration sample**, not runnable until you provision a private OSS bucket, a Tablestore lock table with schema (`LockID` primary key of type `String`), valid endpoints/region, and RAM permissions. Enabling Tablestore gives the `oss` backend state storage, locking, and consistency checking. **Never pass `-lock=false` to bypass contention** without investigating who holds the lock.

Recommended controls:

- Dedicated non-public state bucket with server-side encryption, versioning, and delete-prevention policies.
- CI RAM role/STS or workload identity scoped to `GetObject`/`PutObject` on the exact key/prefix, separate from admin access across all buckets.
- Corresponding Tablestore permissions on the lock table, region-matched endpoints, and monitoring for lock timeouts or stuck jobs.
- Encrypted state backups with retention rules and periodic controlled restore tests.
- Partitioned state by team/environment/change boundary rather than stuffing an entire account into one giant state.
- Auditing on state reads/writes and redaction of `terraform show` output when secrets are present.

### 6.3. State Commands Have Different Impacts

| Command | Purpose | Risk |
| --- | --- | --- |
| `terraform state list` | Lists logical addresses | Read-only, though reveals resource names |
| `terraform state show ADDRESS` | Displays resource attributes in state | Can expose sensitive fields |
| `terraform state pull` | Exports state snapshot | **Highly sensitive content**; restrict and encrypt |
| `terraform state mv OLD NEW` | Renames logical address in state | Mutates state; needs locking, backup, and matching HCL |
| `terraform state rm ADDRESS` | Stops tracking resource in current state | **Does not delete cloud resource**, leaves it unmanaged |
| `terraform import ADDRESS ID` | Binds live resource to state | Mutates state; does not write HCL automatically |
| `terraform destroy` | Plans/executes deletion per state/config | Destroys real infrastructure; high risk |

During module/address refactors, prefer declarative **`moved` blocks** for reviewable changes over manual `state mv` where supported. `state rm` is not a general drift fix; reserve it for **ownership handoffs**, fixing mis-imported addresses, or planned decommissioning from IaC.

**Limit `lifecycle { ignore_changes = [...] }`:** appropriate for fields owned by an external controller, yet easily hides risks like overly open Security Groups. Never use `ignore_changes = all` merely to force “No changes” without clear ownership rules.

## 7. Detecting Drift with Terraform

### 7.1. Standard `plan` and `refresh-only` Mean Different Things

Two common inspection modes exist:

**A. `terraform plan` (refreshes by default)** queries current cloud attributes and compares them against **desired HCL** to plan corrective actions. If someone edits a Security Group outside Terraform, `plan` proposes reverting it to the desired code.

**B. `terraform plan -refresh-only`** previews updates Terraform **would write into state** to reflect remote objects modified outside Terraform. This isolates **state drift** from pending HCL changes. Running `plan -refresh-only` **neither modifies cloud resources nor writes state**. Running `terraform apply -refresh-only` **updates state** to match remote reality without altering cloud resources.

Example:

```bash
terraform init -input=false

# Snapshot "what changed outside IaC?" — does not apply.
terraform plan -refresh-only -input=false -no-color

# Check "where does reality differ from desired code?" — does not apply.
terraform plan -input=false -no-color
```

Together, both commands provide complementary evidence. **Avoid blindly running the deprecated `terraform refresh` command**: it mutates state immediately without a review step, obscuring when drift occurred. Capture plans securely and identify the change owner before acting.

### 7.2. Security Group Drift Example

Suppose desired HCL specifies inbound HTTPS:

```hcl
# Illustrative ingress policy: verify exact syntax against your
# pinned alicloud_security_group_rule provider version.
resource "alicloud_security_group_rule" "api_https" {
  type              = "ingress"
  ip_protocol       = "tcp"
  port_range        = "443/443"
  nic_type          = "intranet"
  policy            = "accept"
  priority          = 1
  security_group_id = var.api_security_group_id
  cidr_ip           = "10.20.0.0/16"
}
```

An administrator changes `10.20.0.0/16` to `0.0.0.0/0` via API outside Terraform. During refresh planning, Terraform detects the external change and proposes updating or replacing the rule back to HCL depending on provider schema.

**This is high-risk drift.** Before applying, verify whether the rule came from an approved emergency incident, inspect dependencies, and check whether `nic_type = "intranet"` interacts with public exposure under your VPC/SLB topology rather than inferring safety from a single field.

### 7.3. `-detailed-exitcode` for CI

Terraform supports exit codes:

| Exit code | Meaning of `terraform plan -detailed-exitcode` | Action |
| --- | --- | --- |
| `0` | Plan shows zero changes | Record clean check |
| `1` | Planning failed; output untrustworthy | Investigate credentials, region, API, state lock, provider |
| `2` | Planning succeeded **with a diff** | Open alert/ticket and attach evidence; do not auto-apply |

**Bash** example checking state drift without misinterpreting exit code `2` as a command crash:

```bash
# Run in a configured workspace with an appropriate read-only CI identity.
set +e
terraform plan -refresh-only -detailed-exitcode \
  -input=false -no-color > drift-report.txt 2>&1
rc=$?
set -e

case "$rc" in
  0)
    echo "No changes reported in refresh-only plan"
    ;;
  2)
    echo "Drift reported: open review ticket"
    # Upload report to restricted internal storage, never public logs
    ;;
  1)
    echo "Drift check failed: investigate access, API or backend"
    exit 1
    ;;
  *)
    echo "Unexpected Terraform exit code: $rc"
    exit "$rc"
    ;;
esac
```

**Note:** `-detailed-exitcode=2` indicates **a plan diff exists**, not necessarily **security drift**. Diffs can stem from outputs, provider normalization, service-managed tags, or staged changes. Triage and confirm with owners before remediating.

### 7.4. Why Detection Can Miss Changes

- The provider does not expose/read the modified attribute, or the field is computed.
- `ignore_changes` hides the attribute, or a data source has no managed lifecycle.
- Scanning only one workspace while resources live in another workspace, account, or region.
- Insufficient `Describe*` permissions, API throttling, or eventual consistency.
- Console changes occur at runtime outside resource schemas, such as OS files inside ECS or object data in OSS.
- An external controller intentionally mutates the property; `plan` sees a mismatch without knowing whether it is valid.
- Faulty state/import mappings or concurrent management by another Terraform/ROS stack.

IaC drift detection is therefore **one layer** of cloud governance. Combine it with **Alibaba Cloud Config** (compliance rules where enabled), ActionTrail (API audit trail), Security Center/CSPM (risk findings), and SLS/CloudMonitor (operational health).

## 8. Importing via ROS Change Sets

**Alibaba Cloud Resource Orchestration Service (ROS)** manages resources using YAML/JSON templates inside **stacks**. Importing existing resources into ROS requires a **change set** targeting either a new stack or an existing stack. ROS does not automatically turn live resources into an approved template without operator confirmation.

### 8.1. Key Requirements for ROS Import

- Target resources already exist in the **matching region/account** and belong to **import-supported resource types**.
- The template is valid, retaining all existing stack resources (if updating) alongside newly imported ones.
- **Every imported resource must declare `DeletionPolicy: Retain`**; per ROS docs, omitting it causes import failure and risks deleting resources later if removed from the template.
- You must know the **resource identifier property** and exact **physical ID** (for example, EIP uses `AllocationId`).
- Inspect the **change set** to verify operations are strictly the intended imports/retains, with no surprise updates or deletes.
- Verify results in **Resources** and run **drift detection post-import** to confirm template matches reality.
- Never import the same physical resource into multiple stacks where disallowed by resource type or single-owner governance.

### 8.2. Example Template Importing an EIP

Simulating importing an existing **Elastic IP (EIP)** into a stack; ROS template:

```yaml
ROSTemplateFormatVersion: '2015-09-01'
Description: Import an existing EIP into the managed stack
Resources:
  ExistingEip:
    Type: ALIYUN::VPC::EIP
    DeletionPolicy: Retain
    Properties:
      Bandwidth: 5
Outputs:
  EipAllocationId:
    Value:
      Fn::GetAtt:
        - ExistingEip
        - AllocationId
```

**Explanation:** `ExistingEip` is the logical name in the template, not the EIP ID. During **Identify Resources**, ROS prompts for the real **`AllocationId`** (e.g., `eip-example123`). `Bandwidth: 5` must match the **actual live setting** or approved target; mismatches will trigger drift or changes on future updates. When importing into an existing stack, preserve all existing logical resources and parameters in the revised template.

Console steps:

1. Go to **ROS → Stacks**, choose the target region, and click **Create Stack by Import** or **Import Resources** on an existing stack.
2. Select the **template import method** and supply the YAML/JSON containing `DeletionPolicy: Retain`.
3. Fill in parameters, stack/change-set names, and settings/permissions per policy.
4. Under **Identify Resources**, map `ExistingEip` to the exact **`AllocationId`** from the VPC console.
5. Inspect compliance prechecks, review **Create Change Set**, and **Execute** only after approval.
6. Verify import status and logical/physical IDs under **Resources**, checking stack events for errors.
7. Run **Detect Stack Drift** afterward; if live properties differ from the template, adjust the template or create a change set to align them per workflow.

Per ROS documentation, the EIP example uses `Type: ALIYUN::VPC::EIP`, property `Bandwidth`, `DeletionPolicy: Retain`, and identifier `AllocationId`. Never supply fake values or treat this sample as a complete production stack.

### 8.3. Multi-Resource Import and Resource Management Scenarios

ROS also offers **resource management scenarios** to scan a scope, map relationships, and generate templates for import. This aids discovery of existing environments, though not every dependency, parameter, or resource type is guaranteed supported. Before batch operations:

- Narrow the scan scope to the target account, region, and resource group.
- Confirm every resource type appears on the current **import-supported list**.
- Review logical names, required properties, nested resources, and ownership.
- Verify relationships across VPC/vSwitch/SG/ECS, NAT/EIP, and RDS/OSS.
- Enforce `Retain`, inspect change sets, and pilot in staging before production.

## 9. ROS Drift Detection and Remediation

### 9.1. Stack-Level Detection

ROS provides **Detect Stack Drift**, comparing **actual properties** against **template and parameters**. In the console:

1. Open ROS → **Stacks** in the right region.
2. Select the provisioned or imported stack.
3. Open the **Drift** tab → **Detect Stack Drift**.
4. Monitor detection progress and **Resource Drift Status**.
5. Click **View Drift Details** to compare physical IDs, expected vs. actual values, and differing properties where supported.

ROS also supports drift detection at the **resource** and **stack group** levels. Only supported resource types/properties are evaluated, and stacks must be in eligible states such as `CREATE_COMPLETE`, `UPDATE_COMPLETE`, `ROLLBACK_COMPLETE`, or other documented statuses. Check official coverage lists before treating `IN_SYNC` as proof of total compliance.

### 9.2. Using Alibaba Cloud CLI/API

Example **starting a check only**:

```bash
# Requires Alibaba Cloud CLI authenticated with appropriate RAM/STS permissions.
aliyun ros DetectStackDrift \
  --RegionId ap-southeast-1 \
  --StackId "<actual-stack-id>"

# Inspect a single logical resource once a stack drift baseline exists
# and the resource type supports detection:
aliyun ros DetectStackResourceDrift \
  --RegionId ap-southeast-1 \
  --StackId "<actual-stack-id>" \
  --LogicalResourceId ExistingEip
```

`DetectStackDrift` starts an **asynchronous operation**; a successful command invocation does not mean “stack is `IN_SYNC`.” Poll operation status and retrieve drift results via `DescribeStackDriftDetectionStatus`, `ListStackResourceDrifts`, or the console—never guess API response field names without checking docs for your version.

### 9.3. Understanding Drift Statuses

| ROS Status | Meaning | Action |
| --- | --- | --- |
| `IN_SYNC` | Supported properties match template | Continue scheduled checks; does not prove OS/app security |
| `MODIFIED` | One or more properties differ from expected | Inspect expected/actual values, owner, and cause |
| `DELETED` | Physical resource was deleted outside ROS | Assess impact and execute recovery plan |
| `NOT_CHECKED` | Resource/property was not checked | Verify support coverage, permissions, limits, and APIs |
| `DETECTION_IN_PROGRESS` | Detection still running | Wait for completion; do not report clean |
| `DETECTION_FAILED` | Error or missing permissions on at least one resource | Alert detection failure; never mark compliance “passed” |

Difference types include `ADD`, `REMOVE`, and `NOT_EQUAL`. Inspect the exact changed property—for instance, differing EIP bandwidth could stem from an approved ops adjustment or an unauthorized manual change.

### 9.4. Remediating Drift in ROS

ROS supports two main remediation paths:

- **Reconcile actual to template:** create and review a **stack update / change set** to bring live resources back to the approved template, assessing replacement, downtime, and dependency impact.
- **Reconcile template to actual:** if an out-of-band change is valid and approved, use **Correct template** / `UpdateStackTemplateByResources` where supported, then review the template diff and commit the approved version to Git.

Never click “Correct” just to turn statuses green without a security review—doing so could formalize an insecure Security Group rule. Afterward, re-run drift detection and application health checks.

## 10. Unified Drift Handling Workflow for Terraform and ROS

```mermaid
flowchart TD
    D["Drift finding from Terraform/ROS"] --> A["Verify cloud ID, region, owner, timestamp"]
    A --> C["Check change history: Git, ActionTrail, tickets, autoscaler"]
    C --> E{"Change valid and approved?"}
    E -->|No| R["Restore desired config via plan/change set"]
    E -->|Yes| K{"Adopt as new baseline?"}
    K -->|Yes| N["Update HCL/template & review"]
    K -->|No| W["Revert after change window"]
    R --> P["Review blast radius, backups, controlled apply"]
    N --> V["Plan/verify & document"]
    W --> P
    P --> V
    V --> Z["Health check + drift rescan + close finding"]
```

### 10.1. Three Decision Strategies

| Strategy | When to use | Risks and controls |
| --- | --- | --- |
| **Reconcile actual → desired** | Unapproved out-of-band edit violating policy | Plan may replace/restart; require backups and change review |
| **Reconcile desired → actual** | Approved incident hotfix becomes the new baseline | Update code/template, pass security review, test, commit |
| **Hand off ownership / unmanaged** | Resource moves to another team or controller | `state rm`/ROS remove with `Retain` per policy; record new owner |

Example: ops raised EIP bandwidth during an incident under an approved ticket. If the higher tier is now permanently required, update HCL/template via PR. If temporary, schedule reverting bandwidth after the window ends. If someone opened SSH to the Internet without a ticket, prioritize closing exposure while checking dependencies so valid management paths are not accidentally severed.

### 10.2. Practical Runbook

1. **Detect:** archive plan/drift reports with timestamps and physical IDs without leaking sensitive values into public channels.
2. **Classify:** security critical, availability risk, cost drift, or noise from computed/read-only fields.
3. **Trace author:** inspect ActionTrail, console audit logs, Git PRs, ROS events, Terraform logs, and ASG/Kubernetes controllers.
4. **Assess blast radius:** Security Groups, RAM, OSS public ACLs, ECS `instance_type`, RDS encryption/backups, VPC route tables.
5. **Choose remediation:** revert to desired, adopt actual, or transfer ownership—with a named owner and deadline.
6. **Review plan/change set:** inspect `add`/`change`/`destroy`/`replace` counts and dependencies; take snapshots/backups if data is at risk.
7. **Execute via IaC:** follow permissions, change windows, canary rollouts, and rollbacks. Never auto-apply straight from a drift job just because exit code `2` fired.
8. **Verify:** live resources match template/HCL, app health checks pass, CloudMonitor/SLS metrics stay stable, and the finding is closed.
9. **Prevent recurrence:** strengthen guardrails, least-privilege RAM, policy-as-code, and detection tests.

## 11. Scheduled CI/CD Drift Detection Pipeline

### 11.1. Recommended Check Stages

```mermaid
flowchart LR
    SC["Schedule + PR event"] --> CI["Read-only CI identity + state access"]
    CI --> TF["terraform init/validate"]
    TF --> RO["plan -refresh-only + plan"]
    RO --> CL["Classify diff, internal report"]
    CL --> AP{"Production changes present?"}
    AP -->|"No"| OK["Record clean check"]
    AP -->|"Yes"| MAN["Ticket + review + approval"]
    MAN --> DEP["Separate apply pipeline"]
    DEP --> VR["Drift rescan + smoke test"]
```

A scheduled **detection** job can run periodically (e.g., hourly or daily by criticality) alongside PR gates. It needs state/backend read access and Describe APIs; **never** grant modify/delete permissions on ECS/OSS/RAM to monitoring jobs. Keep `apply` in a separate, approval-gated, audited workflow.

**Scheduling:** avoid colliding with active `apply` pipelines or controller rollouts. Use remote state locking and job orchestration to avoid race conditions, and stagger schedules across environments to reduce API throttling.

### 11.2. Minimum Report Payload

Sample internal drift record:

```json
{
  "detected_at_utc": "2026-11-29T08:00:00Z",
  "platform": "terraform",
  "environment": "production",
  "region": "ap-southeast-1",
  "resource_address": "alicloud_security_group_rule.api_https",
  "physical_id": "<redacted-or-scoped>",
  "change_kind": "MODIFIED",
  "property": "cidr_ip",
  "expected": "10.20.0.0/16",
  "actual": "0.0.0.0/0",
  "severity": "HIGH",
  "owner": "platform-security",
  "review_status": "OPEN",
  "source": "scheduled-drift-plan"
}
```

Store reports in a permission-restricted internal system with a **deep link to the pipeline run**, omitting raw state, credentials, access tokens, or plan secrets. Never store binary plans in public artifacts. Record `ROSTemplateFormatVersion`/Terraform provider versions and Git commit SHA so detection behavior stays reproducible.

### 11.3. Controlling False Positives and Noise

| Noise source | Mitigation |
| --- | --- |
| Provider populates defaults or normalizes values | Check provider changelog/schema, pin versions, align HCL if sensible |
| Tags injected by controllers/services | Define property ownership; apply narrow approved `ignore_changes` |
| Console lags briefly after an update | Re-check after eventual consistency window; mark pending state |
| Auto Scaling changes ECS count or runtime fields | Manage ASG/ESS at controller level instead of importing ephemeral instances |
| Fields omitted by Describe APIs | Document coverage gaps; supplement with Alibaba Cloud Config/CSPM/CloudMonitor |
| Insufficient read permissions | Report as detection failure; never report “zero drift” |
| ROS supports only selected resource types | Verify supported list and `GetResourceType.SupportDriftDetection` |

## 12. Security and Risks When Onboarding Existing Systems

### 12.1. Biggest Risk: IaC Accidentally Deleting Resources

Terraform can plan to `replace` an ECS instance if an immutable attribute differs, or `destroy` a resource omitted from config while present in state. ROS can delete resources during stack updates/deletions if `DeletionPolicy` is wrong. Safeguards:

- Always inspect **`Plan: x to add, y to change, z to destroy`** or the ROS change set.
- Maintain **backups/snapshots** and tested restores for stateful resources.
- Use Terraform `lifecycle.prevent_destroy` where appropriate, remembering it stops protecting if the entire resource block is removed or ownership changes.
- Use `DeletionPolicy: Retain` for ROS imported resources; never confuse `Retain` with a backup policy.
- Strip `Delete*` actions from read-only CI identities and isolate `apply` roles.
- Route deletion risks in plans straight to responsible owners via runbooks.

### 12.2. State, Plans, and Repositories Can Leak Secrets

Even when HCL avoids plaintext passwords, **state and plans** can retain sensitive attributes (passwords, `user_data`, connection strings). Therefore:

1. Keep state buckets private with encryption, versioning, access logs, and least-privilege RAM.
2. Never post state, binary plans, `terraform show -json`, or verbose outputs to unprotected artifacts.
3. Pin providers/tools with lockfiles and review version bumps.
4. Authenticate via RAM roles/STS or secret managers; avoid static AccessKeys in HCL, logged workflow env vars, or text files.
5. Audit generated HCL before committing, as reverse-engineered cloud settings can include sensitive metadata.
6. Manage state backups/rotation and KMS keys per policy so state never becomes unreadable.

### 12.3. Out-of-Band Emergency Actions Can Still Be Authorized

Incidents occasionally require immediate console or CLI fixes (e.g., blocking a malicious IP). Define a **break-glass workflow**: authorized responders, ticket/incident ID, expiration time, ActionTrail auditing, and mandatory post-incident IaC reconciliation. The goal is not blindly forbidding emergency fixes, but establishing clear inspection and reconciliation afterward.

## 13. Common Errors

| Symptom | Cause | Resolution |
| --- | --- | --- |
| `terraform import` cannot find resource ID | Wrong region/account/physical ID or missing read rights | Verify against console/API and provider alias |
| Import succeeds, but `plan` wants to replace ECS | HCL mismatches immutable attributes or wrong mapping | Halt `apply`; inspect generated HCL/schema and `lifecycle` |
| Resource already managed in another state | Overlapping ownership | Establish single owner; transfer state/stack cleanly |
| Generated HCL has invalid fields | Computed, read-only, or conflicting arguments | Remove/fix per provider docs; validate and re-plan |
| Terraform reports state lock | Concurrent job running or stale lock left behind | Verify active jobs; resolve lock cleanly without disabling locks |
| Plan shows perpetual diff despite no edits | Provider normalization, defaults, or controller drift | Check provider schema and tag/ASG ownership |
| `plan -refresh-only` shows diff while normal plan shows none | Actual and state differ, though desired stays valid or field is read-only | Classify carefully; do not mislabel as security drift |
| ROS import fails over `DeletionPolicy` | Template missing `Retain` | Add per schema and recreate change set |
| ROS reports unsupported resource | Resource type lacks import/drift support | Check supported types; use data source or Terraform |
| ROS drift shows `NOT_CHECKED` | Unsupported property, unrun check, or missing permissions | Check `SupportDriftDetection` and detection status |
| ROS drift shows `DETECTION_FAILED` | Missing Describe rights, API error, or ineligible stack status | Inspect RAM, stack state, and operation logs |
| Security Group opened unexpectedly | Out-of-band console/API edit | Identify owner, limit exposure, reconcile safely |
| OSS bucket triggers public-access alert while Terraform shows no changes | Out-of-scope property, unmanaged by provider, or Config rule differs | Use Config/CSPM and APIs to audit those properties |
| Code edited to match live state just to turn checks green | Drift normalized without security review | Enforce policy review and decision logs |
| Costs spike after import | Template/apply created extra resources or changed sizing | Review cost estimates and billing/CloudMonitor |

## 14. Lab Exercise and Acceptance Criteria

**Lab Context:** A VPC, vSwitch, ECS instance, or OSS bucket in a staging account was created via the console. You may simulate IDs and plans if lacking cloud permissions; never run `apply`/`destroy` in production just for practice.

### Part A — Planning Adoption

1. Inventory at least 3 existing resource types: VPC, ECS, OSS, or Security Group. Record account, region, physical ID, owner, dependencies, and criticality.
2. Pick **one** resource to import; justify using Terraform, ROS, or a read-only data source.
3. Identify read permissions, backups, current settings, expected IaC attributes, and non-negotiable immutability constraints.

### Part B — Terraform Import

1. Prepare Terraform CLI and a compatible `aliyun/alicloud` provider with a protected backend state (OSS/Tablestore for teams).
2. Use `import {}` with `terraform plan -generate-config-out=generated.tf`, or `terraform import ADDRESS ID` with a matching resource block.
3. Review generated HCL, remove computed fields, and verify instance ID, networking, tags, and dependencies.
4. Achieve **`Plan: 1 to import, 0 to add, 0 to change, 0 to destroy`** before an approved apply.
5. After importing, run `terraform state list`/`show` and `terraform plan`; capture secret-free outputs.

### Part C — Deliberate Drift in Staging

1. Select a low-risk property such as a **descriptive tag** on the lab resource and confirm Terraform/ROS manages it.
2. Modify **one property** via the console in staging; log timestamp and lab ticket.
3. Run `terraform plan -refresh-only` and `terraform plan`, comparing what shows state drift versus desired-state diff.
4. Reconcile both ways in **two separate rounds**: restore live state to desired code via reviewed IaC, or update code to adopt the valid live state.
5. Record before/after diffs, exit codes (via `-detailed-exitcode`), ECS impact, and scan output.

### Part D — ROS Import and Drift

1. Prepare a ROS import template for a supported resource (e.g., EIP) with `DeletionPolicy: Retain` and verified identifier.
2. Import via a **change set** in staging and inspect the Resources tab.
3. Run **Detect Stack Drift** and record `IN_SYNC`/`MODIFIED` status or permission errors.
4. Change a safe property in the console if permitted, re-run detection, and use **Correct template** or a stack update per reviewed decision.
5. If a resource lacks import/drift support, document the gap and propose an alternative verification mechanism.

### Part E — CI and Governance

1. Write a scheduled read-only CI job running `terraform plan -refresh-only -detailed-exitcode`.
2. Handle exit codes `0`, `1`, and `2` separately, creating internal findings on `2` and detection alerts on `1`.
3. Store evidence with timestamp, logical/physical ID, owner, property name, expected/actual values, and ticket status—never publishing state or credentials.
4. Design separate least-privilege RAM roles for detection vs. apply, and document Auto Scaling and break-glass handling.
5. Build a tracking table covering adoption percentage, open drift count, and mean time to remediate.

**Pass criteria:** an existing resource's exact physical ID is managed by one IaC stack/state; every change passes a plan/change set first; zero unintended destroys/replaces occur; staging drift is detected, explained, and reconciled; remote state is secured; every change records owner, evidence, and post-check verification. Without live Alibaba Cloud permissions, deliverables count as **design/simulation only**—never claim live import or drift execution.

## 15. Periodic Operations Checklist

- [ ] Resource inventory reconciles against cloud APIs and IaC ownership.
- [ ] No physical resource accepts mutations from two stacks/states simultaneously.
- [ ] Remote state uses encryption, versioning, locking, and strict access controls.
- [ ] Provider/CLI versions are pinned; generated/imported code is reviewed.
- [ ] ROS imported resources declare `DeletionPolicy: Retain` and exact identifiers.
- [ ] Detection jobs run reliably; read permission/API errors surface as detection failures.
- [ ] Every diff is classified: legitimate, risky, noise, or out-of-scope attribute.
- [ ] Security Group, RAM, and OSS public-access edits have secondary verification.
- [ ] Remediations carry owner, deadline, ticket, backup/rollback, and post-verification.
- [ ] Drift jobs never auto-apply plans containing replacements or deletions.
- [ ] Break-glass procedures and post-incident IaC reconciliation are established.
- [ ] Drift backlog, time-to-remediate, and detection costs are tracked.

## References

- [Alibaba Cloud Terraform — Managing existing resources](https://www.alibabacloud.com/help/en/terraform/import-resources-into-terraform): `import` command, `import` block, generated configuration, and Terraformer.
- [Alibaba Cloud Terraform — Import and manage existing resources](https://www.alibabacloud.com/help/en/terraform/how-to-solve-the-management-problem-of-existing-cloud-resources): state mapping, resolving discrepancies, and `state rm`.
- [Terraform Registry — alicloud_instance](https://registry.terraform.io/providers/aliyun/alicloud/latest/docs/resources/instance.html): schema, ECS import ID, and updatable arguments.
- [HashiCorp — Import: Generating Configuration](https://developer.hashicorp.com/terraform/language/import/generating-configuration): `-generate-config-out` and reviewing generated HCL.
- [HashiCorp — Terraform plan](https://developer.hashicorp.com/terraform/cli/commands/plan): `-detailed-exitcode`, `-refresh-only`, and planning options.
- [HashiCorp — Manage Resource Drift](https://developer.hashicorp.com/terraform/tutorials/state/resource-drift): refresh-only planning and state reconciliation.
- [HashiCorp — OSS backend](https://developer.hashicorp.com/terraform/language/backend/oss): storing state in OSS and Tablestore locking.
- [Alibaba Cloud Terraform — OSS Backend Quick Start](https://www.alibabacloud.com/help/en/terraform/five-minute-introduction-to-alibaba-cloud-terraform-oss-backend): backend/remote state setup.
- [Alibaba Cloud ROS — Resource Import Overview](https://www.alibabacloud.com/help/en/ros/user-guide/overview-6): importing existing resources via change sets, `Retain`, and identifiers.
- [Alibaba Cloud ROS — Import an existing resource to update a stack](https://www.alibabacloud.com/help/en/ros/user-guide/import-an-existing-resource-to-a-stack): EIP template and import steps.
- [Alibaba Cloud ROS — Detect drift on a stack](https://www.alibabacloud.com/help/en/ros/user-guide/detect-drift-on-a-stack): console, API, and CLI usage.
- [Alibaba Cloud ROS — Drift detection overview](https://www.alibabacloud.com/help/en/ros/user-guide/overview): permissions, property types, and supported resources.
- [Alibaba Cloud ROS — Drift detection status codes](https://www.alibabacloud.com/help/en/ros/user-guide/drift-detection-status-codes): `IN_SYNC`, `MODIFIED`, `DELETED`, `NOT_CHECKED`, and detection errors.
- [Alibaba Cloud ROS — Correct stack drift](https://www.alibabacloud.com/help/en/ros/user-guide/correct-drift-on-a-stack): updating resources or correcting templates via `UpdateStackTemplateByResources`.

*Compiled from Alibaba Cloud, Terraform, and ROS sources verified through **2026-11-29**. Before running in production, verify current Terraform/provider versions, supported ROS resource types, region/account settings, stack states, policies, and quotas. Per module workflow, this completes knowledge authoring; technical Content QA follows in the next step.*
