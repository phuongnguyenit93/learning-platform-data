# Resource Orchestration Service and Stack Lifecycle

> **Chapter:** IaC and Automation  
> **Module:** `CLOUD_PROVIDERS_ALIBABA` — learning how to build and operate applications on Alibaba Cloud, from accounts, RAM permissions, VPC, ECS, OSS, and databases to containers, serverless, and event integration; practicing security, scalability, monitoring, and cost control.  
> **Scope:** Using **Resource Orchestration Service (ROS)** to define infrastructure via templates, create and manage stacks, apply controlled changes, track status, recover from failures, detect configuration drift, protect resources, and perform cleanup. Examples are intended for sandbox environments; verify region, zone, quota, and permissions before applying.

A development team often needs to stand up the same style of infrastructure across three environments—`dev`, `staging`, and `prod`: VPC, vSwitch, Security Group, ECS or ACK, RDS, OSS storage, and monitoring. Performing these steps manually through the console makes environments diverge unintentionally, complicates change reviews, and obscures when you can safely revert to a previous configuration. **Infrastructure as Code (IaC)** replaces manual step-by-step procedures with version-controlled declarative documents.

**Alibaba Cloud Resource Orchestration Service (ROS)** is a managed IaC service that uses **templates** to describe resources, properties, and dependency relationships. ROS creates a **stack** from a template and manages the resources inside the stack as a single unit, supporting creation, updates, inspection, and deletion. In addition to ROS native templates, the service supports Terraform mode; this lesson focuses on **ROS YAML templates** and the **ROS stack lifecycle** to keep syntax consistent.

## 1. Learning Objectives and Practical Scenario

After completing this lesson, learners will be able to:

1. Distinguish `template`, `stack`, `resource`, `parameter`, `output`, `stack event`, `change set`, `stack policy`, and `deletion protection`.
2. Write a ROS template that provisions a VPC and vSwitch using `Ref`, `Fn::GetAtt`, and input parameters, and understand dependency-driven provisioning order.
3. Describe stack statuses during creation, update, rollback, and deletion, and analyze why failures are not always completely rolled back.
4. Preview updates using a change set, distinguish in-place modification from resource replacement, and identify impacts on data and connectivity.
5. Detect configuration drift and use stack events and ActionTrail to trace out-of-band changes.
6. Apply RAM least privilege, stack policies, deletion protection, `DeletionPolicy`, version control, and cost controls.
7. Complete a sandbox stack lifecycle and submit console/API evidence, post-deployment checks, and cleanup records.

**Scenario:** The Java application `orders-api` requires isolated VPCs and vSwitches per environment. When network changes are needed, the team wants to see beforehand whether ROS will simply update a property or recreate the vSwitch. For production environments with RDS databases holding live data, the team must prevent accidental deletion or replacement, maintain an approval history, and prepare a runbook in case rollback fails.

## 2. From Template to Stack and Physical Resources

### 2.1. ROS Components and Relationships

| Concept | Role | Example |
| --- | --- | --- |
| **Template** | Declares desired infrastructure state in YAML/JSON | `network.yaml` |
| **Parameters** | Environment-specific inputs enabling template reuse | `VpcCidrBlock`, `ZoneId`, `VpcName` |
| **Logical resource ID** | Resource name within the template | `AppVPC`, `AppVSwitch` |
| **Physical resource ID** | Real resource ID assigned by Alibaba Cloud | `vpc-...`, `vsw-...` |
| **Stack** | A deployment instance of a template in an account/region managing resources together | `shop-network-dev` |
| **Outputs** | Values returned by a stack for consumption elsewhere | `VpcId`, `VSwitchId` |
| **Stack events** | Timeline of resource create/modify/delete actions and failure reasons | Quota error when creating a vSwitch |
| **Change set** | Preview of proposed changes prior to execution | Add/modify/delete a resource |
| **Stack policy** | Rules protecting stack resources during updates | Block `Update:Delete` on VPC |
| **Deletion protection** | Flag preventing accidental deletion of the entire stack | Enabled in production |
| **DeletionPolicy** | Chooses to retain or delete a physical resource when removed from the stack | `Retain`, `Delete` |

**A template is the blueprint; a stack is the live unit managed by ROS.** One template can instantiate multiple stacks with different parameter values. Renaming a resource's **logical ID** can cause ROS to treat the old resource as removed and the new one as added. For resources holding data or serving dependencies, this can have major consequences.

### 2.2. How Does ROS Resolve Dependencies?

~~~mermaid
flowchart LR
    G["Git: ROS template + parameters"] --> R["Template validation / review"]
    R --> S["ROS Create Stack"]
    S --> V["AppVPC: ALIYUN::ECS::VPC"]
    V --> W["AppVSwitch: ALIYUN::ECS::VSwitch"]
    S --> E["Stack events / statuses"]
    W --> O["Outputs: VpcId, VSwitchId"]
    E --> M["CI/CD + dashboard + operator"]
~~~

When `AppVSwitch.Properties.VpcId` references `AppVPC` via `Ref`, ROS recognizes that the vSwitch requires the VPC to exist first. Resource creation order is derived from dependencies; `DependsOn` can be added when explicit ordering is needed. During deletion, ROS also respects dependent resources so it does not attempt to delete the VPC while the vSwitch still exists.

Beyond declared dependencies, real-world constraints still apply: quotas, zone availability, RAM permissions, CIDR overlap, and resources already in use. A syntactically valid template does not guarantee creation will succeed.

## 3. ROS Template Structure

For ROS native templates, YAML/JSON files use `ROSTemplateFormatVersion: '2015-09-01'` per current documentation.

| Section | Purpose |
| --- | --- |
| `ROSTemplateFormatVersion` | Template format version, required |
| `Description` | Documents rationale, scope, and architecture of the template |
| `Metadata` | Optional metadata/editor display hints |
| `Parameters` | Declares inputs, defaults, and constraints |
| `Mappings` | Keyed lookup tables, e.g., per-region configurations |
| `Conditions` | Controls whether resources/values are created conditionally |
| `Resources` | Defines resources, properties, and dependencies |
| `Outputs` | Exports data after resources are created |
| `Rules` | Validates input parameter combinations |

### 3.1. Sample ROS YAML: VPC and vSwitch

The following template is modeled on official ROS examples using `ALIYUN::ECS::VPC` and `ALIYUN::ECS::VSwitch`:

~~~yaml
ROSTemplateFormatVersion: '2015-09-01'

Description: >
  Sample network foundation for an Alibaba Cloud application.
  One VPC and one VSwitch in the selected zone.

Parameters:
  VpcName:
    Type: String
    Default: shop-lab-vpc

  VpcCidrBlock:
    Type: String
    Default: 10.20.0.0/16

  VSwitchName:
    Type: String
    Default: shop-lab-vswitch

  VSwitchCidrBlock:
    Type: String
    Default: 10.20.1.0/24

  ZoneId:
    Type: String
    AssociationProperty: ALIYUN::ECS::Instance::ZoneId

Resources:
  AppVPC:
    Type: ALIYUN::ECS::VPC
    Properties:
      VpcName:
        Ref: VpcName
      CidrBlock:
        Ref: VpcCidrBlock

  AppVSwitch:
    Type: ALIYUN::ECS::VSwitch
    Properties:
      VSwitchName:
        Ref: VSwitchName
      VpcId:
        Ref: AppVPC
      ZoneId:
        Ref: ZoneId
      CidrBlock:
        Ref: VSwitchCidrBlock

Outputs:
  VpcId:
    Description: ID of the created VPC.
    Value:
      Fn::GetAtt:
        - AppVPC
        - VpcId

  VSwitchId:
    Description: ID of the created VSwitch.
    Value:
      Fn::GetAtt:
        - AppVSwitch
        - VSwitchId
~~~

Analysis:

- `VpcName`, `VpcCidrBlock`, `VSwitchName`, `VSwitchCidrBlock`, and `ZoneId` are deployment parameters. The same template can be reused across dev/staging/prod with different values.
- `Ref: VpcCidrBlock` retrieves the parameter value; `Ref: AppVPC` retrieves the appropriate ID of the created VPC resource. Referencing also establishes a dependency.
- `Fn::GetAtt` retrieves an attribute from a resource after creation, such as `VpcId` and `VSwitchId`.
- `AssociationProperty` helps the ROS console populate `ZoneId` choices per service. The region and zone used in practice must be supported.
- The vSwitch CIDR must fall within the VPC CIDR and must not overlap disallowed subnets. For instance, VPC `10.20.0.0/16` contains vSwitch `10.20.1.0/24`.
- Creating a VPC/vSwitch does not provision ECS, NAT Gateway, ALB, or databases; the application still lacks a backend simply because the network stack succeeded.

If you keep `VpcCidrBlock=10.20.0.0/16` while passing `VSwitchCidrBlock=10.30.1.0/24`, ROS can fail on the vSwitch resource; verify using rule validation and manual/CI checks before deploying. This sample template does not enforce CIDR inclusion via `Rules`.

### 3.2. Template Authoring Guidelines

1. Choose meaningful, stable **logical IDs**; never rename them arbitrarily because doing so can trigger resource replacement.
2. Pass values as parameters and constrain inputs using `AllowedValues`, `AllowedPattern`, or `Rules` where appropriate. Never hardcode credentials, AccessKeys, or passwords.
3. Consult the resource type reference to see which properties are required, updatable, or trigger replacement. Do not infer behavior solely from property names.
4. Include in `Outputs` only values that are actually needed. Never use Outputs to expose secrets or passwords.
5. Split large templates into nested stacks by ownership and lifecycle to avoid monolithic stacks that are hard to update.
6. Version templates and parameter sets in source control, linking commits/releases to stack deployments.
7. Verify ROS templates and resource properties against your target account/region; do not mix ROS native syntax with Terraform HCL.

## 4. Stack Lifecycle and Statuses

ROS executes many operations **asynchronously**. The API may return a `StackId` before all resources finish provisioning; callers must monitor the final status and detailed events.

### 4.1. Lifecycle Diagram

~~~mermaid
flowchart TD
    A["Template + parameters"] --> B["CREATE_IN_PROGRESS"]
    B --> C["CREATE_COMPLETE"]
    B --> D["CREATE_FAILED / CREATE_ROLLBACK_*"]
    D --> E["Investigate resource events, continue creation or recover"]
    E --> A
    C --> F["Review update / change set"]
    F --> G["UPDATE_IN_PROGRESS"]
    G --> H["UPDATE_COMPLETE"]
    G --> I["UPDATE_FAILED / ROLLBACK_*"]
    I --> J["Diagnose and recover"]
    J --> F
    H --> K["Detect drift + verify"]
    K --> F
    C --> L["DELETE_IN_PROGRESS"]
    H --> L
    L --> M["DELETE_COMPLETE"]
    L --> N["DELETE_FAILED"]
~~~

This is a pedagogical model; actual state transitions depend on rollback settings, prior stack state, and resource types, and additional statuses exist for resource import or checks. In particular, rollback completion statuses **do not mean all resources were completely restored**.

### 4.2. Key Status Codes Table

| Status | Meaning | Required action |
| --- | --- | --- |
| `CREATE_IN_PROGRESS` | Stack creation in progress | Monitor resource events, quotas, and permissions |
| `CREATE_COMPLETE` | Creation finished according to ROS | Verify real resources, Outputs, and app health |
| `CREATE_FAILED` | Creation failed | Read `StatusReason` and the first failing resource |
| `CREATE_ROLLBACK_IN_PROGRESS` | Rolling back a failed creation | Check which resources are being deleted/retained |
| `CREATE_ROLLBACK_COMPLETE` | Creation rollback completed | Verify `Retain` resources and ongoing billing |
| `CREATE_ROLLBACK_FAILED` | Creation rollback failed | Investigate resources, permissions, and dependencies |
| `UPDATE_IN_PROGRESS` | Updating stack | Cross-check against change set and resource events |
| `UPDATE_COMPLETE` | Update finished | Run smoke tests; check connectivity and SLOs |
| `UPDATE_FAILED` | Update failed | Find root cause; check whether rollback is in progress |
| `ROLLBACK_IN_PROGRESS` | ROS is rolling back | Wait for terminal status; avoid overlapping updates |
| `ROLLBACK_COMPLETE` | ROS reports rollback finished | Verify actual resources, data, and dependencies |
| `ROLLBACK_FAILED` | Rollback failed | Recover per runbook; do not issue blind follow-up actions |
| `DELETE_IN_PROGRESS` | Stack deletion in progress | Watch for resources held by dependencies |
| `DELETE_COMPLETE` | Deletion succeeded according to ROS | Check `Retain` resources and billing |
| `DELETE_FAILED` | Some resources could not be deleted | Read events; resolve dependencies/permissions/protection |

These codes are returned by the `GetStack` API. Write automation scripts to check the **exact status set for the specific operation**; do not merely match strings ending in `COMPLETE`, because rollback completion differs from a successful deployment.

### 4.3. Three Verification Layers Must Be Separated

- **Stack operation:** ROS returns `CREATE_COMPLETE` or `UPDATE_COMPLETE`.
- **Cloud resources:** Physical VPC/vSwitch/ECS/ACK/RDS exist with the expected configuration, permissions, connectivity, and backups.
- **Application:** Health checks through ALB, Java/Spring Boot readiness, database connectivity, logs, tracing, and SLOs meet requirements.

A completed stack only confirms ROS finished processing according to its reported status. It does not automatically verify business API correctness, DB schema compatibility, or production latency targets.

## 5. Safe Stack Creation

### 5.1. Preflight Checklist

- Confirm the right account, region, resource group, and owner; check profiles/credentials.
- Verify the RAM role executing ROS has permissions to create and delete the exact target resource types, without excess privileges.
- Check `ZoneId`, CIDRs, VPC/vSwitch quotas, and ECS/EIP/RDS limits if the template includes them.
- Confirm template version and parameters; validate syntax, dependencies, replacement risk, and availability of each resource type.
- Review cost estimates when creating billable resources, along with quotas/budgets and teardown schedules for sandbox environments.
- Decide `Rollback on Failure`, timeout, and maximum concurrent resources appropriate for the stack size.
- For production, consider deletion protection and a stack policy at creation time, as well as separate backup/retention policies for data.

**ROS itself charges no service fee; you pay for the cloud resources created.** A stack with ECS/RDS/EIP/NAT, logs, or storage can incur charges even when the application receives no traffic.

### 5.2. Creating via the ROS Console

1. Open the ROS console, select **Stacks**, and choose the right region.
2. Choose **Create Stack → Use ROS** or the equivalent option in your console UI.
3. Select ROS native template, upload/paste `network.yaml`, and check its structure.
4. Set `Stack Name` (e.g., `shop-network-dev`) and enter valid VPC/vSwitch names, CIDRs, and `ZoneId`.
5. Under **Configure Stack Settings**, configure rollback on failure, timeout, max concurrent resources, tags, RAM role, deletion protection, and stack policy if needed.
6. Run **preview resources** or compliance prechecks if supported and review the impact.
7. Confirm creation and monitor the **Stack Information**, **Events**, **Resources**, and **Outputs** tabs.
8. Inspect the physical resources in the VPC console; record `StackId`, physical IDs, template revision, and input parameters.

Do not enable production permissions or spin up billable ECS instances just to observe a VPC/vSwitch sample. Use an isolated sandbox and a small budget.

### 5.3. Inspecting Details via CLI

With Alibaba Cloud CLI configured with appropriate permissions and region, these commands are read-only:

~~~bash
aliyun ros ListStacks --RegionId cn-hangzhou

# Replace YOUR_STACK_ID with the actual StackId.
aliyun ros GetStack --RegionId cn-hangzhou --StackId YOUR_STACK_ID

aliyun ros ListStackEvents --RegionId cn-hangzhou --StackId YOUR_STACK_ID
~~~

These commands return status details and events; when a resource fails, inspect its logical resource ID, physical resource ID (if created), action, `StatusReason`, and timestamp. CLI/SDK parameters may vary by version or profile; consult the exact API documentation version before adding commands to CI/CD.

## 6. Updating Stacks and Change Impact

An update can modify the template, parameters, certain stack settings, and resources. **Not every property can be modified in place.**

| Impact | Example | What to check |
| --- | --- | --- |
| Add | Add a second vSwitch | Quotas, subnetting, zone, cost, and dependencies |
| Modify | Edit an updatable property | Does it interrupt traffic or require a restart? |
| Replace | Change a property that cannot update in place | Physical ID may change, old resource removed, data risk |
| Remove | Delete an entry from `Resources` | Real resource may be deleted or kept per `DeletionPolicy` |

Even a single-line YAML edit can require resource replacement. For example, changing a vSwitch CIDR may involve replacement and affect dependent ENIs/ECS instances. Reviewers must inspect the **resource type reference** and **change set** rather than judging risk by diff size.

### 6.1. Using Change Sets to Review Before Execution

A ROS **change set** lets you preview which resources will be added, modified, or removed. ROS does not apply changes until you **Execute Change Set**.

~~~mermaid
flowchart TD
    P["Pull Request: template/parameters"] --> V["Validate + cost/security review"]
    V --> C["Create Change Set"]
    C --> R["Inspect add/modify/remove/replace"]
    R --> D{"Meets approval criteria?"}
    D -- "No" --> F["Edit template or delete change set"]
    D -- "Yes" --> E["Execute Change Set"]
    E --> S["Stack events + status"]
    S --> T["Smoke tests, monitoring, and reconciliation"]
~~~

Steps in the console:

1. Open the stack → **Change Sets** → **Create Change Set**.
2. Choose the new template/parameters and update settings: rollback on failure, timeout, RAM role, stack policy as configured.
3. Carefully review the change list, replaced or deleted resources, and impacted dependencies.
4. If not approved, do not execute; revise the template and create a new change set.
5. Once approved, execute the change set and monitor stack/resource events until a terminal state is reached.

The CLI provides `CreateChangeSet` and `ExecuteChangeSet`:

~~~bash
# Illustrative command skeleton; supply properly escaped values for your CLI/shell.
aliyun ros CreateChangeSet \
  --ChangeSetType UPDATE \
  --StackName YOUR_STACK_NAME \
  --RegionId YOUR_REGION_ID \
  --TemplateBody 'YOUR_TEMPLATE_BODY' \
  --ChangeSetName YOUR_CHANGE_SET_NAME

# Run only after previewing changes and receiving authorization:
aliyun ros ExecuteChangeSet --ChangeSetId YOUR_CHANGE_SET_ID
~~~

**Note:** A change set is a preview, not a guarantee that the update will succeed. It may not catch insufficient quotas, permission errors, non-updatable property limits, or downstream service failures. After execution, other change sets on the same stack may be invalidated/deleted; if the update fails, create a new change set to retry. APIs/CLI enforce limits on change set counts and require the stack to be in a supported state.

### 6.2. Change Contract for Production

Every production update should record: Git commit/tag, reviewer, stack name/region, changed parameters, change set details, replace/delete assessment, deployment window, smoke test results, before/after SLOs, and a rollback runbook. Pipelines should never automatically loop-retry updates while the stack is in `ROLLBACK_FAILED` or while a previous operation is still running.

## 7. Failure, Rollback, and Recovery

### 7.1. When Creation Fails

ROS provides a **Rollback on Failure** option. When enabled and creation fails, ROS attempts to revert by deleting resources created during that attempt according to its mechanisms and policies; when disabled, the stack remains in a failed state for inspection. Under certain conditions, **Continue to create** can be used after resolving causes such as quotas, inventory, rate limits, billing, or permissions.

Read events to classify the failure:

| Error category | Symptoms | Recommended action |
| --- | --- | --- |
| Template/parameter | Invalid property, CIDR outside VPC, invalid ZoneId | Fix inputs and re-validate |
| Resource capacity | Quota exhausted or insufficient zone capacity | Review quotas/zone/capacity; avoid infinite retries |
| Identity/permission | RAM role lacks action or trust policy is wrong | Grant only required least-privilege permissions and retry |
| Dependency | Cannot create/delete resource because another still exists | Inspect resource graph and events |
| Provider/transient | Throttling, network issues, temporary target service error | Bounded retry within supported ROS states |

After rollback, verify whether **Retain resources or resources that failed deletion** still exist and incur charges. A `CREATE_FAILED` stack does not mean every resource was automatically cleaned up.

### 7.2. When Update Fails

If an update fails, ROS may roll back some or all changes according to configured settings, but rollback is **not an immutable data undo button**. Physical IDs may already have changed; DB schemas, OSS objects, message queues, or application data modified outside ROS will not automatically revert. If `ROLLBACK_FAILED` occurs, address the root blocker and inspect actual resources instead of assuming ROS restored them.

**Sample runbook:**

1. Freeze pipelines and change requests against the failing stack.
2. Record `StackId`, Git commit, parameters, change set ID, and timestamp for investigation.
3. From `ListStackEvents`/console **Events**, locate the first failing resource, its status code, and reason.
4. Inspect physical resources, the `orders-api` application, ALB, VPC, DB, and backups; identify impacted data/connections.
5. If ROS is rolling back, monitor to completion; if rollback fails, resolve the specific blocker via controlled procedures and approval for production impact.
6. Create a new change set/update once the stack state allows, with peer review; never blindly loop-rerun the failed payload.
7. Verify stack status, resource IDs, health endpoints, logs, and SLOs; document the postmortem.

**ROS stack rollback differs from Java application release rollback.** Application code, container images, DB migrations, and secrets each have distinct lifecycles and recovery requirements. Infrastructure and application runbooks must be coordinated when changes span both layers.

## 8. Protecting Infrastructure: Three Distinct Mechanisms

**Deletion protection**, **stack policy**, and **resource `DeletionPolicy`** are easily confused. They address three distinct scenarios and must be combined with RAM, backups, and reviews.

### 8.1. Deletion Protection: Blocking Entire Stack Deletion

Enable **deletion protection** to prevent accidental deletion of an entire stack. When enabled, stack deletion fails and the stack state remains intact. For nested stacks, deletion protection is inherited from the parent stack; it cannot be arbitrarily configured per child stack.

Enable it on production stacks containing foundational VPCs, databases, or critical resource groups. However, **deletion protection does not block all stack updates**: an authorized update can still replace or modify resources per the template. To restrict updates, use a stack policy.

### 8.2. Stack Policy: Protecting Resources During Updates

A **stack policy** is a YAML/JSON document defining which update operations are allowed or denied on resources. ROS allows one active policy per stack; some update flows support temporary policy overrides given appropriate permissions. Once set, disallowed updates are blocked, and `Deny` takes precedence over `Allow`.

Illustrative policy allowing normal updates while blocking deletion or replacement of logical resource `AppVPC`:

~~~yaml
Statement:
  - Effect: Allow
    Action: Update:*
    Principal: '*'
    Resource: '*'

  - Effect: Deny
    Action:
      - Update:Delete
      - Update:Replace
    Principal: '*'
    Resource: LogicalResourceId/AppVPC
~~~

Verify syntax/actions against ROS documentation and test in a sandbox before applying to production. A stack policy does not replace **RAM policies**: RAM governs identities and API permissions, whereas a stack policy restricts **what ROS may do during stack updates**. If a resource is modified directly outside ROS, the stack policy does not govern that direct API call.

### 8.3. DeletionPolicy: Retaining or Deleting Resources Upon Removal

Within `Resources`, a resource can declare `DeletionPolicy`. For example, an OSS bucket holding audit/analytics data that should be preserved:

~~~yaml
Resources:
  ArchiveBucket:
    Type: ALIYUN::OSS::Bucket
    DeletionPolicy: Retain
    Properties:
      BucketName: example-unique-audit-archive-name
~~~

`BucketName` is an example only; you need a valid and **globally unique** OSS name and cannot deploy directly if the name is taken. `DeletionPolicy: Retain` instructs ROS to keep the physical resource in removal/stack-deletion scenarios where the policy applies. Retained resources may **no longer be managed by the stack** and will continue incurring charges; assign clear ownership and operational/backup policies.

Per ROS documentation on removing resources, `DeletionPolicy: Delete` is the default behavior when the attribute is omitted in those scenarios. For stateful resources, always verify product docs, backups, and service-level protections before deleting.

| Mechanism | Scope | Primary effect | Does not replace |
| --- | --- | --- | --- |
| Deletion protection | Stack | Blocks deleting the entire stack | Resource-level update controls |
| Stack policy | Resources during stack updates | Blocks modify/delete/replace by rule | RAM permissions, backups |
| `DeletionPolicy` | Physical resource on removal/deletion under applicable conditions | Retains or allows deleting the resource | Ownership of retained resources |
| RAM policy | API caller identity | Controls who can operate ROS or services | Decisions on which data must be retained |

## 9. Drift Detection: When Reality Diverges from the Template

**Configuration drift** occurs when out-of-band changes outside ROS cause actual resources to differ from their expected template declarations. Examples include an administrator editing a Security Group in the console or an operations engineer changing a resource config via SDK without updating the template.

ROS provides **Detect Stack Drift**, comparing actual configurations against the template for supported resource types and properties. Typical results:

- `IN_SYNC`: resource matches expected configuration within checked scope.
- `MODIFIED`: resource properties differ from the template.
- `DELETED`: resource exists in the template, but the physical resource was deleted.
- `NOT_CHECKED`: resource was not checked, potentially due to feature limits, permissions, or state.
- `DETECTION_IN_PROGRESS`, `DETECTION_COMPLETE`, `DETECTION_FAILED`: status of the drift detection task.

Not all resources or properties are supported. A stack reporting `IN_SYNC` across checked resources does not prove the entire infrastructure and application data have zero discrepancies.

### 9.1. Drift Remediation Workflow

1. Run **Detect Stack Drift** in the console or via the `DetectStackDrift` API under supported stack statuses.
2. Inspect drifted resources and properties; cross-reference with `ActionTrail`, change tickets, and security events.
3. Determine whether the change was approved or resulted from an out-of-band action.
4. If the change is valid, update the template/parameters in Git to reflect the new desired state and run peer review.
5. If invalid, create a change set to restore the resource to the template state when safe; evaluate replacement/data impact before executing.
6. Re-run drift detection if supported and run application smoke tests; archive evidence.

**Do not immediately run a stack update upon seeing drift.** Blind synchronization can cause ROS to replace physical resources or erase live configurations. For emergency security changes, preserve current safety first, then update the source of truth through a supervised workflow.

## 10. Reusing Templates with Nested Stacks and Stack Groups

### 10.1. Nested Stacks by System Component

As templates grow large, split parts with different lifecycles into **nested stacks**. ROS uses the `ALIYUN::ROS::Stack` resource to instantiate child stacks inside a parent stack.

~~~text
shop-platform-root
  |- network-stack        : VPC, vSwitch, routes
  |- security-stack       : RAM roles, Security Group
  |- compute-stack        : ECS, ACK
  |- data-stack           : RDS, OSS
  |- observability-stack  : monitoring and logs
~~~

This diagram illustrates logical organization, not an executable template. The parent passes parameters down to children and consumes outputs to wire resources together; updates are initiated from the root stack. Choose boundaries by permissions, blast radius, and rate of change so that routine application edits do not touch foundational stateful layers.

### 10.2. Stack Groups Across Multiple Accounts/Regions

A **stack group** deploys the same template across multiple Alibaba Cloud accounts and regions. Each account/region pair receives a **stack instance** representing that deployment, with statuses such as `CURRENT` or `OUTDATED`. ROS supports self-managed and service-managed permissions depending on your Resource Directory architecture and permission requirements.

One common use case is rolling out a unified logging or network baseline across dev/staging/prod accounts. During updates, configure concurrency limits, fault tolerance, and region ordering so critical environments are not modified simultaneously.

**Nested stacks** decompose **a single deployment**, whereas **stack groups** distribute a deployment pattern across **multiple account/region scopes**. Both can be combined, provided permission boundaries and ownership are clearly defined.

## 11. Integrating ROS into CI/CD and Change Management

Stacks should never be deployed from untracked ad-hoc files. Separate **source of truth** (Git), **approval gates** (review/policy), and **live state** (ROS + cloud resources).

### 11.1. Recommended Workflow

~~~mermaid
flowchart LR
    D["Developer edits template + parameters"] --> PR["Pull Request"]
    PR --> CI["Lint/validate + secret scan + policy check"]
    CI --> ES["Estimate cost + Create Change Set"]
    ES --> RV["Review add/modify/remove/replace"]
    RV --> AP["Environment-based approval"]
    AP --> EX["Execute ROS operation"]
    EX --> ST["Status + Stack Events"]
    ST --> QA["Smoke tests + monitoring"]
    QA --> DR["Drift check + audit"]
~~~

Suggested repository layout for production:

~~~text
infrastructure/
  ros/
    templates/
      network.yaml
      compute.yaml
      data.yaml
    environments/
      dev.parameters.example.yaml
      staging.parameters.example.yaml
      prod.parameters.example.yaml
    policies/
      production-stack-policy.yaml
    runbooks/
      rollback.md
      drift-remediation.md
~~~

This is merely a suggested repository structure, **not files generated by ROS**. Never commit API keys, DB passwords, tokens, or sensitive information into repositories, templates, or parameter files. Use RAM roles, secret management, and parameter access controls.

### 11.2. Operational Matrix by Environment

| Topic | Dev | Staging | Production |
| --- | --- | --- | --- |
| Stack ownership | Developer/team | Platform + service owner | Platform/SRE + approvers |
| Create/delete | Self-service within quotas and budgets | Via pipeline | Via change window and review |
| Change set | Recommended | Required for impactful updates | Required per internal policy |
| Stack policy | Minimal | Protects data resources | Protects critical infrastructure |
| Deletion protection | As needed | Per resource type | Enabled on critical stacks |
| Permissions | Sandbox RAM role | Scoped RAM role | Least privilege and separation of duties |
| Monitoring | Basic events and cost | Plus synthetic tests | Alerts/SLOs, backups, audit, and billing |
| Cleanup | TTL for demo environments | Release cleanup | Governed by approval and data retention |

Cells in this table represent **governance recommendations**, not defaults enforced by ROS.

### 11.3. RAM Roles, Secrets, Templates, and Audit

- ROS can assume a designated RAM role to act on resources; scope permissions minimally to required resource types and restrict who may pass/select that role.
- Separate permissions for **viewing stacks/previews**, **creating change sets**, **executing/updating**, **deleting**, and **setting stack policies/deletion protection**.
- Apply tags such as `environment`, `owner`, `cost-center`, and `application` where supported to track costs and orphaned resources.
- Use **ActionTrail** for recorded administrative API history alongside ROS **Stack Events** to trace resource-level progress inside operations.
- Do not leave manual production changes unrecorded in Git; they are the primary cause of drift and unpredictable future updates.
- Rely on backups, PITR, OSS versioning, or target-service data policies for stateful components; a ROS template is not a backup.

## 12. Observability, Billing, and Operational Concerns

Per ROS billing documentation, **ROS itself is free to use**. Resources provisioned by ROS—such as ECS, RDS, EIP, NAT Gateway, OSS, or Marketplace software/services—incur charges under their respective billing models. ROS cost estimates are indicative only; actual charges appear on service invoices.

| Layer | Operational question | Evidence / tool |
| --- | --- | --- |
| Stack operation | Is it creating/updating/deleting or failed? | `GetStack`, `ListStackEvents`, ROS console |
| Resource capacity | Are quotas and zone capacity available? | Service quotas, resource APIs/status |
| Cost | Are `Retain` or `DELETE_FAILED` resources lingering? | Billing/Expenses and Costs, resource tags |
| Availability | Are ECS/RDS/ACK/ALB healthy? | CloudMonitor, ARMS, SLS, health endpoints |
| Security | Are RAM roles/permissions/logging/network policies right? | RAM, Cloud Config, ActionTrail |
| State drift | Have manual edits caused divergence? | ROS drift detection, template comparison |
| Data safety | Are backups and recovery tested before updates? | RDS PITR, OSS retention/versioning, runbook |

**Resource leaks** commonly occur when stack rollback fails to delete resources or when `DeletionPolicy: Retain` is set. After testing, verify cleanup in resource consoles and billing rather than assuming a disappeared stack means zero cost.

Every stack should have an owner, template commit, resource inventory, update/rollback procedure, and failure alerts. An `UPDATE_COMPLETE` stack does not prove application health, so follow changes with smoke tests or synthetic checks.

## 13. Diagnosing Common Errors

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Template validation error | Invalid YAML, unsupported resource type/property | Check syntax and ROS resource reference |
| `CREATE_FAILED` on vSwitch | CIDR outside VPC or invalid `ZoneId` | Check parameters, resource events, and zone |
| `CREATE_FAILED` due to quota | VPC/ECS/EIP or other quota exhausted | Check limits and remaining resources |
| `CREATE_FAILED` due to authorization | RAM role missing permission or wrong trust policy | Add only required permissions and retry cleanly |
| `UPDATE_FAILED` due to stack policy | Resource protected against update | Review policy; consider an approved temporary override |
| Property requires replacement | Property cannot update in place | Review change set; plan cutover and data preservation |
| `ROLLBACK_FAILED` | Dependencies, quotas, resource data, or permissions | Identify failing resource, resolve blocker; avoid blind updates |
| `DELETE_FAILED` | Resource cannot delete or dependency still exists | Check events, permissions, data retention; adjust runbook |
| Template and reality differ | Manual edit / out-of-band change | Detect drift, check ActionTrail, decide remediation |
| Deleted stack still incurs cost | `Retain` or `DELETE_FAILED` resource remains | List actual resources, assign owner, clean up with approval |
| Stack not visible | Wrong region/account/permissions | Check profile, `RegionId`, and RAM |
| Stack group instance `OUTDATED` | Deployment failed in one account/region | Inspect operation, permissions, and errors on target stack |

**How to read an incident:** In the Events tab, locate the first resource reporting an error, its logical ID, the operation attempted, the `StatusReason` code, and the target service API. Inspect the real resource if already created and verify dependencies and service state instead of reading only the top-level stack error message.

## 14. Full-Lifecycle Lab: Network Stack

**Objective:** Provision a VPC and vSwitch in a sandbox environment with versioned source code, change sets, status verification, and resource cleanup. Only touch authorized resources and avoid production. If no sandbox account is available, simulate operational steps on paper and clearly mark unverified parts.

### 14.1. Preparation

1. Save the ROS template from Section 3.1 as `network.yaml` in a version-controlled repository.
2. Pick a real region/zone and a non-overlapping CIDR; check quotas.
3. Name the stack `shop-network-dev`, add owner/environment tags, and configure an appropriate RAM role.
4. Set `Rollback on Failure`, timeout, demo TTL, and cleanup criteria.
5. Record the template commit and parameter table before creating the stack.

### 14.2. Experiment A — Create and Inspect Outputs

- Create the stack via the ROS console; record the timeline from `CREATE_IN_PROGRESS` to `CREATE_COMPLETE`.
- Open **Resources** and map logical IDs `AppVPC`/`AppVSwitch` to physical IDs.
- Open **Outputs**, record `VpcId` and `VSwitchId`, and verify the vSwitch sits in the right VPC and zone.
- If errors occur, capture resource events, identify root causes, and document fixes.

### 14.3. Experiment B — Change Set and Update

- Change a **safely updatable** property per resource documentation, such as the vSwitch display name if supported; record the Git diff.
- Create a change set and review Add/Modify/Remove actions plus Replacement risk.
- If unexpected replacement or impact appears, delete the change set and revise the plan.
- Only after approval, execute the change set. Monitor `UPDATE_COMPLETE`, and inspect Outputs and real resources.

### 14.4. Experiment C — Controlled Failure and Rollback

- Using an **isolated sandbox stack**, test a vSwitch CIDR outside the VPC or simulated invalid data to inspect stack events.
- Record expected `CREATE_FAILED`, rollback options, and `Continue to create` eligibility.
- Never intentionally trigger failures on production stacks or stateful resources.
- If not executed live, submit a simulated runbook rather than claiming rollback was tested.

### 14.5. Experiment D — Drift Detection

- Run drift detection to see which resources are supported and observe `IN_SYNC`/`NOT_CHECKED` results.
- If permitted, make a small change **on a drift-supported property** in the sandbox and re-run detection.
- Record discrepancy evidence and decide whether to update the source template or restore the resource.
- Re-run checks after remediation if applicable, comparing resource state and code review.

### 14.6. Experiment E — Protection and Cleanup

- Enable deletion protection on the lab stack and describe why stack deletion fails.
- Distinguish deletion protection, stack policy, and `DeletionPolicy` in your own comparison table.
- Verify data sources, resource dependencies, and approval; when safe, disable protection and delete the test stack.
- Verify `DELETE_COMPLETE` and check whether any `Retain` resources remain or continue incurring charges.

### 14.7. Acceptance Criteria

| Criterion | Required evidence |
| --- | --- |
| Valid ROS template | `network.yaml`, Parameters, Resources, Outputs, and version |
| Successful creation | Stack status and physical IDs of VPC/vSwitch |
| Correct dependencies | vSwitch references VPC; valid network info |
| Reviewed change set | Add/modify/remove/replace table and execute/cancel decision |
| Verified update | Stack events, real resources, and smoke tests |
| Failure handling | Runbook with cause, status, and actual/simulated outcome |
| Drift detection | Support status/limitations and remediation plan |
| Resource protection | Distinction among deletion protection, stack policy, and `DeletionPolicy` |
| Cleanup and cost | No unowned lingering resources, or an active management plan for `Retain` items |

**Self-check questions:** Why does `CREATE_COMPLETE` not prove a Java API is working? Why can changing the logical ID of a vSwitch create a new resource? Does a change set guarantee an update will not hit quota errors? When should `Retain` be used and who owns retained resources? Why can drift detection not inspect every resource in a stack?

## 15. Common Design Mistakes

1. **Not versioning templates and parameters:** Impossible to trace which revision an environment is running.
2. **Arbitrarily renaming logical resource IDs:** Can cause unexpected physical creations/deletions.
3. **Confusing in-place updates with replacement:** Even small property edits can trigger downtime.
4. **Assuming change sets guarantee total safety:** Updates can still fail on permissions, quotas, service errors, or business impact.
5. **Granting overly broad permissions to ROS:** Buggy templates or pipelines can alter out-of-scope resources.
6. **Confusing stack policies with RAM policies:** Two separate control layers.
7. **Omitting protection in production:** Accidental deletes or updates can wipe critical resources.
8. **Assuming rollback restores all data:** ROS does not automatically revert DB schemas or external side effects.
9. **Editing resources in the console without updating IaC:** Causes drift and unpredictable subsequent updates.
10. **Not checking for leftover resources:** `Retain` and `DELETE_FAILED` items can still generate charges.
11. **Treating stack status as application health:** Missing checks on ALB, ACK, DB, and SLOs.
12. **Packing too many resources into one stack:** Hinders permission separation and enlarges blast radius.
13. **Auto-retrying during `ROLLBACK_FAILED`:** Risks overlapping operations and deeper corruption.
14. **Mixing ROS YAML and Terraform HCL:** Causes syntax errors and tool mismatches.
15. **Treating drift checks as complete audits:** Only supported resource types and properties are compared.

## 16. Alibaba Cloud Reference Documentation

Use the links below to verify ROS configurations, statuses, and administrative operations; check region, console version, and resource types before live deployment:

- [ROS — What is Resource Orchestration Service](https://www.alibabacloud.com/help/en/ros/product-overview/what-is-ros): introduction to ROS, templates/stacks, and Terraform.
- [ROS — Template structure](https://www.alibabacloud.com/help/en/ros/user-guide/template-structure): ROS template sections.
- [ROS — Get started with template content](https://www.alibabacloud.com/help/en/ros/template-writing-quick-start): VPC/vSwitch templates, `Ref`, and `Fn::GetAtt`.
- [ROS — Fundamental stack operations](https://www.alibabacloud.com/help/en/ros/user-guide/overview-7): create, update, delete, clone, and protection.
- [ROS — Create a stack](https://www.alibabacloud.com/help/en/ros/user-guide/create-a-stack-1): rollback on failure, timeout, and stack settings.
- [ROS — Update a stack](https://www.alibabacloud.com/help/en/ros/user-guide/update-a-stack): update operations and supported statuses.
- [ROS — Change sets](https://www.alibabacloud.com/help/en/ros/user-guide/change-set-management/): creating and previewing changes.
- [ROS — Execute a change set](https://www.alibabacloud.com/help/en/ros/user-guide/execute-a-change-set): executing change sets and limitations.
- [ROS — Stack policies](https://www.alibabacloud.com/help/en/ros/user-guide/stack-policies): rules protecting resources during updates.
- [ROS — Enable deletion protection](https://www.alibabacloud.com/help/en/ros/user-guide/enable-deletion-protection): protecting stacks from deletion.
- [ROS — Remove a resource from a stack](https://www.alibabacloud.com/help/en/ros/user-guide/remove-a-resource-from-a-stack): `DeletionPolicy: Delete` and `Retain`.
- [ROS — Detect drift on a stack](https://www.alibabacloud.com/help/en/ros/user-guide/detect-drift-on-a-stack): drift detection and support scope.
- [ROS — Drift detection status codes](https://www.alibabacloud.com/help/en/ros/user-guide/drift-detection-status-codes): drift statuses.
- [ROS — Use nested stacks](https://www.alibabacloud.com/help/en/ros/user-guide/use-nested-stacks): parent/child stacks and reuse.
- [ROS — Stack groups overview](https://www.alibabacloud.com/help/en/ros/user-guide/overview-5): accounts/regions and stack instances.
- [ROS — GetStack API](https://www.alibabacloud.com/help/en/ros/developer-reference/api-ros-2019-09-10-getstack): stack status definitions.
- [ROS — Billing](https://www.alibabacloud.com/help/en/ros/product-overview/billing-overview): billing for resources created by stacks.
