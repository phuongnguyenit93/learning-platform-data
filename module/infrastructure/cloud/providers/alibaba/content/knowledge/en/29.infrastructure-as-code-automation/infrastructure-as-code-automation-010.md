# CloudOps Orchestration Service and Runbook Automation on Alibaba Cloud

## 1. Objectives and Context

In the **CLOUD_PROVIDERS_ALIBABA** module, learners build, deploy, and operate systems on Alibaba Cloud across accounts and RAM, VPC, ECS, OSS, databases, containers, serverless, events, monitoring, cost, and security. The **IaC and Automation** chapter takes the next step: turning repetitive operational procedures into **code-defined workflows that can be inspected, approved, executed, and audited**.

This lesson focuses on **CloudOps Orchestration Service (OOS)** and **runbook automation**. OOS is Alibaba Cloud's operational orchestration service (previously referred to as Operation Orchestration Service in older documentation). OOS provides YAML/JSON templates to define steps for calling APIs, executing commands, checking statuses, waiting, branching, requesting approvals, and invoking child templates.

After this lesson, learners will be able to:

1. Distinguish **runbook**, **Operations as Code**, **OOS**, **Resource Orchestration Service (ROS)**, and Terraform.
2. Understand **template, task, action, execution, task execution, input/output, and RAM role**.
3. Author and run a read-only OOS template to inventory ECS instances and inspect outputs and execution history.
4. Design safe operational runbooks with **preconditions, approvals, timeouts/retries, idempotency, post-checks, and recovery plans**.
5. Identify manual, scheduled, event/alarm-driven, and batch execution triggers.
6. Manage template versioning, authorization, logging, billing, concurrency, and operational limits.

**Running Scenario:** An e-commerce platform runs a Spring Boot `order-service` on ECS/ACK backed by RDS MySQL and OSS. Operations engineers need to query ECS health, inspect disk usage, stop sandbox ECS instances off-hours, gather incident diagnostics, and standardize incident response. Running these manually across accounts and regions invites human error.

## 2. What Is a Runbook? Where Does OOS Fit?

A **runbook** documents *when* an incident/task triggers, *who* is authorized to run it, *preconditions*, *steps*, *verification*, *stop conditions*, and *recovery actions*. A runbook saying merely “restart the server and check again” lacks critical guardrails for safe operations.

**Automation runbooks** convert repeatable parts into system-executed, auditable tasks. In OOS, the code defining a runbook is a **template**; each run creates an **execution**, and every step records its own outcome.

| Component | Primary responsibility | Example in the e-commerce platform |
| --- | --- | --- |
| **OOS** | Orchestrates operational tasks and workflows | On alarm, queries ECS, pauses for approval, runs health checks |
| **ROS (Resource Orchestration Service)** | Declares, deploys, and manages resource lifecycles via stacks | Provisions VPC, vSwitch, ALB, ECS, RDS via infra templates |
| **Terraform Alibaba Cloud Provider** | Multi-cloud IaC with state/plan/apply | Manages infrastructure configuration via Git and pipelines |
| **CloudMonitor / ARMS** | Collects metrics, traces, and alerts | Flags rising API p95 latency or ECS CPU above baseline |
| **EventBridge** | Routes events according to rules | Receives system events and creates OpsItems or triggers workflows |
| **Cloud Assistant** | Executes commands inside ECS | Runs scripts checking disk space or Java processes |
| **ActionTrail / SLS** | Stores activity trails and logs | Tracks who ran what, which APIs mutated state, and outcomes |
| **RAM / STS** | Controls OOS permissions to call APIs and touch resources | Role scoped strictly to `ecs:DescribeInstances` for inventory runbooks |

**OOS and ROS complement each other.** ROS/Terraform define which resources should exist (*desired state*). OOS orchestrates multi-step operational procedures involving branching, wait loops, human approvals, or alert reactions. While OOS can call ROS APIs to create a stack, OOS executions **do not automatically provide** state reconciliation, drift management, or stack rollback like ROS/Terraform.

### 2.1. Example Full-Lifecycle Runbook

```text
Name: Triage order-service errors on ECS
Trigger: 5xx error alarm sustained for 5 minutes
Inputs: environment, regionId, instanceId, alarmId
Preconditions: instance belongs to target environment and is Running
Step 1: DescribeInstances -> confirm resource, tags, and status
Step 2: Cloud Assistant -> gather permitted runtime/log diagnostics
Step 3: Check ARMS/CloudMonitor -> identify likely root cause
Step 4: Require approval if restart is needed
Step 5: Controlled restart -> wait until instance and service pass health checks
Step 6: Post-check latency/error rate and create OpsItem/report
Stop conditions: wrong target, missing permissions, timeout exceeded, health check failed
Recovery: roll back app release or isolate instance per separate playbook
Evidence: executionId, task outputs, ActionTrail, before/after metrics
```

This sample runbook is a **process design**, not an executable template. Each step must map to concrete actions/APIs and appropriate permissions.

## 3. OOS Architecture and Execution Flow

```mermaid
flowchart TD
  Trigger{"Trigger condition"} --> Manual["Operator / API / CI pipeline"]
  Trigger --> Timer["Scheduled timer"]
  Trigger --> Event["Event / alarm"]
  Manual --> OOS["OOS Execution Engine"]
  Timer --> OOS
  Event --> OOS
  Template["Versioned OOS Template YAML/JSON"] --> OOS
  Role["RAM Role / temporary permissions"] --> OOS
  OOS --> Check["Precheck: Describe/CheckFor/WaitFor"]
  Check --> Approval{"Approval for risky actions"}
  Approval --> Action["ECS / RDS / OSS / ROS / Cloud Assistant"]
  Action --> Verify["Post-check / Outputs"]
  Verify --> Result["Execution status / Task details"]
  Result --> Logs["OOS Console / ActionTrail / Alert / OpsItem"]
```

Key distinctions:

- **Template:** YAML/JSON specification; saving a template does not modify any cloud resource.
- **Task:** a named step inside a template, e.g., `describeInstances`.
- **Action:** an atomic or packaged operation such as `ACS::ExecuteAPI`, `ACS::WaitFor`, `ACS::ECS::RunCommand`, or `ACS::Approve`.
- **Execution:** one invocation of a template with a specific **template version, input parameters, and execution context**.
- **Task execution:** execution of a single step with its own inputs, outputs, and status; triggers, loops, or embedded templates can spawn child executions.

An execution can succeed, fail, be canceled, or wait depending on workflow logic. For scheduled triggers, the parent execution remains in `Waiting` between intervals while child executions run the actual tasks.

### 3.1. Action Categories

| Category | Examples | Purpose |
| --- | --- | --- |
| **API actions** | `ACS::ExecuteAPI`, `ACS::WaitFor`, `ACS::CheckFor` | Call cloud APIs and wait for or assert conditions |
| **Cloud product actions** | `ACS::ECS::RunCommand`, `ACS::ECS::RunInstances` | Wrap service workflows with action-level status checks |
| **Trigger** | `ACS::TimerTrigger` | Trigger tasks via cron, one-time schedule, or rate |
| **Control** | `ACS::Approve`, `When` conditions, `OnError` | Pause for approval, branch, and handle failures |
| **Embedding** | `ACS::Template` | Call reusable child templates |
| **Loop/batch** | `Loop.Items` and `Loop.RateControl` | Iterate across target lists with concurrency/error caps |

Action names typically start with `ACS::`, with cloud product actions formatted as `ACS::<ProductCode>::<ActionName>`. **Never infer properties of one action from another based on similar names**: a product action might take lowercase `instanceId` while the `DescribeInstances` API expects `InstanceIds`; always check the exact action reference.

## 4. Structure of an OOS Template

OOS templates are identified by schema version:

```yaml
FormatVersion: OOS-2019-06-01
Description: "Runbook description"
Parameters: {}
RamRole: "RamRoleNameIfNeeded"
Tasks: []
Outputs: {}
```

This is an **illustrative skeleton**, not a functional workflow. Standard templates contain:

| Field | Meaning | Notes |
| --- | --- | --- |
| `FormatVersion` | Template schema version | Typically `OOS-2019-06-01` |
| `Description` | Automation purpose and impact | Clearly state whether resources are mutated |
| `Parameters` | Reusable inputs | Types include `String`, `Number`, `Boolean`, `List`, `Json`; validate inputs |
| `RamRole` | Role assumed by OOS to call APIs | Can be fixed, parameterized, or omitted as appropriate |
| `Tasks` | Ordered/linked step list | Contains `Name`, `Action`, `Properties`, outputs, and flow control |
| `Outputs` | Values returned by the overall execution | Exposes key results without reading every task |
| `Conditions` / `When` | Conditional execution | Prevents acting on wrong resources or environments |

Authoring guides recommend ordering top-level fields `FormatVersion → Description → Parameters → RamRole → Tasks → Outputs`, using two-space indentation and consistent naming. For extracting API response values, `ValueSelector` uses a JQ-like syntax; avoid leading dots when unnecessary.

### 4.1. Parameters and Pseudo Parameters

OOS references inputs with `'{{ parameterName }}'` and task outputs with `'{{ taskName.outputName }}'`. Useful pseudo parameters:

- `{{ ACS::RegionId }}` – region of the execution.
- `{{ ACS::ExecutionId }}` – unique execution ID for correlating logs.
- `{{ ACS::CurrentUTCTime }}` – current UTC time of the execution.
- `{{ ACS::TaskLoopItem }}` – current element inside a loop.

These are **OOS runtime-rendered expressions**, not Terraform, Bash, or Spring Expression Language variables. Quote them in YAML so parsers do not misinterpret braces.

## 5. Practice 1 – Read-Only Runbook: Inventorying ECS by Status

This is an ideal starter runbook because it **never creates, deletes, stops, or restarts instances**, making schema, region, and permission errors easy to isolate. Goal: retrieve ECS instance IDs matching `status` in a region.

### 5.1. Complete YAML Template

```yaml
FormatVersion: OOS-2019-06-01
Description: "Read-only ECS inventory by status"
Parameters:
  regionId:
    Description: "Alibaba Cloud region ID"
    Type: String
    Default: '{{ ACS::RegionId }}'
  status:
    Description: "ECS instance status to query"
    Type: String
    Default: Running
    AllowedValues:
      - Running
      - Stopped
Tasks:
  - Name: describeInstances
    Action: ACS::ExecuteAPI
    Description: "Query ECS instances, no mutation"
    Properties:
      Service: ECS
      API: DescribeInstances
      Parameters:
        RegionId: '{{ regionId }}'
        Status: '{{ status }}'
    Outputs:
      instanceIds:
        Type: List
        ValueSelector: 'Instances.Instance[].InstanceId'
Outputs:
  instanceIds:
    Type: List
    Value: '{{ describeInstances.instanceIds }}'
```

This syntax follows official **Common action properties** examples: `ACS::ExecuteAPI` accepts `Service`, `API`, and `Parameters`; task outputs define `Type` and `ValueSelector`; template outputs expose the task output. `AllowedValues` narrows lab inputs to two statuses to reduce typos and can be expanded per the ECS API in real environments.

**How it works:**

1. The operator picks `regionId` and `status` or accepts defaults.
2. OOS uses the execution creator's permissions or configured role to call `ecs:DescribeInstances`.
3. The ECS API returns matching instances and metadata.
4. `ValueSelector` extracts `Instances.Instance[].InstanceId` into `describeInstances.instanceIds`.
5. `Outputs.instanceIds` surfaces the list as the execution output.

**Limitation:** the ECS API is paginated. In accounts with many instances, a single `DescribeInstances` call returns **only one page**; do not treat that output as a complete account inventory. Full inventories require handling pagination (page number/size or next token per API), iterating regions and resource groups, and respecting rate limits.

### 5.2. Creating the Template in the Console

Per console documentation updated in 2026:

1. Sign in to the **CloudOps Orchestration Service (OOS) Console** in the target region.
2. Navigate to **Automated Task → Custom Template → Create Template**.
3. Use the default visual editor (process configuration) or switch to the **YAML/JSON editor** and paste the template.
4. Validate syntax, assign a name such as `My-ECS-ReadOnly-Inventory`, and clearly describe it as `read-only`.
5. Save the template, then select **Create an execution / Execute**.
6. Supply `regionId` and `status`, review displayed execution permissions, and start the execution.
7. Open the execution to inspect **task inputs, task outputs, status, and execution ID**.

Without `RamRole` in the template, OOS can use the execution creator's **temporary permissions**, meaning that user must hold read permissions for ECS. For scheduled, event-driven, or delegated executions needing longer-lived permissions, specify an appropriate RAM role.

### 5.3. Verification Criteria

| Check | Expected result | If it fails |
| --- | --- | --- |
| Template accepted | No syntax/schema errors | Check `FormatVersion`, indentation, action name |
| Execution runs | Execution ID and `describeInstances` task appear | Check role/permissions and region |
| Task succeeds | `DescribeInstances` API call succeeds | Check `ecs:DescribeInstances` or parameters |
| Output returns list | `instanceIds` is a `List` (possibly empty) | Check region, status filter, real instances, pagination |
| No mutations | No Stop/Delete/Restart/RunCommand in template | Inspect tasks and ActionTrail |
| Audit trail exists | Execution ID, timestamp, and creator recorded | Check OOS Console and ActionTrail |

**Never assume “empty output” means the runbook failed.** That region may simply have zero instances in that status, or pagination may apply. Cross-check in the ECS Console under the exact same account, region, and filter.

## 6. Practice 2 – Safe Diagnostic Commands on ECS

For Java/Spring Boot apps on ECS, **Cloud Assistant** via `ACS::ECS::RunCommand` gathers OS diagnostics without opening public SSH. This example runs read-only commands on a **lab Linux ECS instance**.

### 6.1. Prerequisites

- The ECS instance is `Running` in the right region/account with the Cloud Assistant Agent active.
- The execution identity / OOS RAM role holds permissions required to invoke `RunCommand` and read results per policy.
- The operator verified the exact instance ID, has host authorization, and approved the command payload.
- The script prints no secrets, reads no customer data files, and neither edits configs nor restarts services.

### 6.2. OOS `RunCommand` Example

```yaml
FormatVersion: OOS-2019-06-01
Description: "Inspect Linux ECS host without changing configuration"
Parameters:
  regionId:
    Type: String
    Default: '{{ ACS::RegionId }}'
  instanceId:
    Description: "Lab ECS instance ID"
    Type: String
  oosRoleName:
    Description: "Pre-created OOS RAM role with minimum required permissions"
    Type: String
RamRole: '{{ oosRoleName }}'
Tasks:
  - Name: inspectHost
    Action: ACS::ECS::RunCommand
    Description: "Read-only host diagnostics through Cloud Assistant"
    Properties:
      regionId: '{{ regionId }}'
      instanceId: '{{ instanceId }}'
      commandType: RunShellScript
      commandContent: |
        uname -a
        df -h /
        uptime
      timeout: 120
    Outputs:
      commandOutput:
        Type: String
        ValueSelector: invocationOutput
Outputs:
  commandOutput:
    Type: String
    Value: '{{ inspectHost.commandOutput }}'
```

In the `ACS::ECS::RunCommand` cloud product action, properties like `regionId`, `instanceId`, `commandContent`, and `commandType` are **camelCase starting lowercase** per the action reference, unlike `ECS RunCommand OpenAPI` parameter names. Never blindly convert them to `InstanceIds` when using this action.

This template runs live commands when executed; run it only on authorized lab ECS instances. Although `uname`, `df`, and `uptime` are read-only diagnostics, outputs still expose hostnames and infrastructure details, so restrict who can view execution outputs.

### 6.3. Difference Between “Command Dispatched” and “Command Finished”

If you invoke the `ECS RunCommand` OpenAPI directly via `ACS::ExecuteAPI`, a `200` response may only mean **the command was queued**. You must capture `InvokeId`, poll `DescribeInvocations` until completion, and read `DescribeInvocationResults` plus the exit code. `ACS::ECS::RunCommand` wraps many of those steps for common cases.

A production-grade runbook checks **command execution outcome and exit codes**, never assuming an HTTP `200` means the guest OS command succeeded.

## 7. State-Changing Runbooks: Checks and Approvals

Operations such as **stopping/starting ECS**, **restarting Java services**, **modifying RDS**, **editing security groups**, **deleting snapshots**, or **provisioning paid resources** carry real impact and require guardrails:

1. **Precheck:** verify environment, tags, instance ID, region, owner, maintenance window, service health, and backups.
2. **Human approval:** require an authorized approver to sign off on the target resource, action, and blast radius.
3. **Execute:** invoke scoped actions with tight target filters and concurrency limits.
4. **Postcheck:** wait for target state, run application health checks, and inspect error rates and costs.
5. **Compensation/rollback:** design per-action recovery explicitly; never expect the orchestration engine to undo side effects automatically.
6. **Evidence:** store redacted inputs, `executionId`, approvals, outputs, and ActionTrail records.

### 7.1. How `ACS::Approve` Works

`ACS::Approve` is a **control action**. Upon reaching it, OOS transitions the execution to **Waiting**, notifies approvers via the configured channel, and proceeds only after the required approvals arrive. If rejected, the execution halts and moves to `Canceled` per documentation. This is a vital safeguard whenever a runbook deletes resources or disrupts production.

**Illustrative configuration snippet** (not runnable standalone; supply valid webhook endpoints and remaining tasks):

```yaml
Tasks:
  - Name: approveRestart
    Action: ACS::Approve
    Description: "Approve restart after reviewing target and impact"
    Properties:
      Approvers:
        - ops-approver
      MinRequiredApprovals: 1
      NotifyType: WebHook
      WebHook:
        URI: https://example.invalid/replace-with-approved-webhook
        Headers:
          Content-Type: application/json
        Content:
          msgtype: text
          text:
            content: "Please review the OOS execution before approving"
```

Documentation for `ACS::Approve` provides webhook examples and formatting fields. Replace placeholders with trusted organizational endpoints; **never commit webhook tokens to Git**, never include sensitive values in notifications, and use only approval channels supported by your OOS version and organization.

### 7.2. Why Prechecks and Postchecks Matter

Suppose an execution restarts ECS `i-abc`. An engineer enters the wrong ID, yet `StopInstance` succeeds on that unintended machine. An approval prompt asking only “Do you want to restart?” is insufficient. Approval context should display:

- Application name, instance ID, resource group, region, owner, and environment.
- Current state and tags confirming **staging**, not production.
- Expected impact on ALB, Auto Scaling, RDS, user sessions, and SLAs.
- Backups/health checks, stop conditions, and rollback steps.
- Change ticket ID and operational justification.

**Postchecks** must measure business health (API 5xx rates, p95 latency, traffic) rather than just `InstanceStatus = Running`. If the VM runs while `order-service` returns `500`, the runbook failed its goal.

## 8. Scheduling with `ACS::TimerTrigger`

OOS `ACS::TimerTrigger` supports **`cron`**, **`at`**, and **`rate`** schedules. Key constraints:

- The trigger must be the **first task** in `Tasks`.
- A template may contain at most **one trigger action** per documentation.
- Do not place trigger actions inside **nested/child templates**.
- `EndDate` is required; verify UTC timestamps and timezone settings.
- For `cron`, default timezone is **UTC** unless specified otherwise—never enter Vietnam local time assuming OOS defaults to `Asia/Ho_Chi_Minh`.
- The parent execution stays in `Waiting`, spawning a child execution per trigger tick to run subsequent tasks. Once `EndDate` passes, the parent stops waiting and completes per trigger semantics.

### 8.1. Scheduled Read-Only ECS Inventory Example

```yaml
FormatVersion: OOS-2019-06-01
Description: "Scheduled read-only ECS inventory"
Parameters:
  regionId:
    Type: String
    Default: '{{ ACS::RegionId }}'
  endDateUtc:
    Type: String
    Description: "UTC ISO8601 end date, later than execution start"
RamRole: "OOSInventoryReadOnlyRole"
Tasks:
  - Name: timer
    Action: ACS::TimerTrigger
    Description: "Run inventory every 30 minutes until end date"
    Properties:
      Type: rate
      Expression: "30 minutes"
      EndDate: '{{ endDateUtc }}'
  - Name: queryEcs
    Action: ACS::ExecuteAPI
    Properties:
      Service: ECS
      API: DescribeInstances
      Parameters:
        RegionId: '{{ regionId }}'
        Status: Running
    Outputs:
      instanceIds:
        Type: List
        ValueSelector: 'Instances.Instance[].InstanceId'
Outputs:
  instanceIds:
    Type: List
    Value: '{{ queryEcs.instanceIds }}'
```

**Prerequisites to run:** `OOSInventoryReadOnlyRole` must exist beforehand with a trust policy allowing OOS to assume it and minimal permissions (`ecs:DescribeInstances`). Supply `endDateUtc` as a valid future UTC timestamp shortly after execution start for testing. Using a read-only API lets you observe scheduler behavior safely without mutating ECS state.

**If you genuinely need scheduled dev instance stops:** review the public template `ACS-ECS-ScheduleToStartAndStopInstances`, enforce strict tag/resource selectors blocking production, require approvals, respect downtime windows, and understand cost rules. Stopping ECS does not stop all charges such as cloud disks, EIPs, or snapshots.

## 9. Event- and Alert-Driven Automation

Common triggers:

- **CloudMonitor alarms:** error spikes or threshold breaches creating events/workflows.
- **ECS system events:** scheduled instance maintenance or unexpected restarts.
- **Cloud Config compliance:** Security Group opened publicly, bucket encryption lost, or policy drift.
- **ARMS APM:** Spring Boot latency or error rate breaching SLOs.
- **EventBridge:** routing events to create OpsItems or trigger workflows.

### 9.1. Distinguishing `OpsItem` from `Execution`

**Operation Center (OOS)** manages **OpsItems**: operational work items requiring tracking or investigation. Per 2026 docs, default rules or custom EventBridge rules can automatically create OpsItems when matching events occur, allowing operators to inspect the OpsItem and launch an OOS remediation template.

**An OpsItem does not mean a remediation script already ran.** A typical flow is:

```mermaid
sequenceDiagram
  participant Monitor as CloudMonitor / Cloud Config
  participant EB as EventBridge
  participant Center as OOS Operation Center
  participant Human as Operator
  participant Exec as OOS Execution
  Monitor->>EB: Alarm / resource event
  EB->>Center: Create OpsItem per rule
  Center->>Human: Notify issue
  Human->>Center: Inspect resource and blast radius
  Human->>Exec: Start approved runbook
  Exec-->>Center: Execution result, validation evidence
```

For **automated remediation**, public templates like `ACS-OOS-ExecuteTemplateByAlarm` or `ACS-OOS-ExecuteTemplateBySystemEvent` exist where supported. Even then, verify event filtering, IAM permissions, approval gates, loop prevention, and rollback plans—an event should never unconditionally restart an entire server fleet.

### 9.2. Preventing Remediation Loops

When auto-restarting a high-CPU instance:

1. Alarms may keep firing before the instance stabilizes.
2. Overlapping executions hitting the same resource can cause continuous outages.
3. If the root cause is DB connection pool exhaustion or a slow downstream service, restarting ECS merely masks symptoms.

Mitigate with **per-alarm/resource deduplication**, cooldown timers, capped retries within a window, external locks/idempotency where needed, and escalation to human approval after $N$ failures. Close an OpsItem only after business post-checks pass.

## 10. Batch Operations, Loops, and Child Templates

### 10.1. Operating Across Multiple ECS Instances

OOS provides the public template **`ACS-ECS-BulkyRunCommand`** as well as `ACS::SelectTargets` + `Loop.Items` + `RateControl` to execute tasks across multiple ECS instances.

**Illustrative loop fragment:**

```yaml
- Name: runOnEachInstance
  Action: ACS::ECS::RunCommand
  Properties:
    instanceId: '{{ ACS::TaskLoopItem }}'
    commandType: RunShellScript
    commandContent: "uptime"
  Loop:
    Items: '{{ selectTargets.instanceIds }}'
    RateControl:
      Mode: Concurrency
      Concurrency: 3
      MaxErrors: 0
```

This is a **task fragment**—it omits the template header, `selectTargets` task definition, role, region, and post-checks. In real templates, consult action/loop schemas and normalize outputs. Across multiple instances, select targets strictly by tags/environment and **cap concurrency** so you never restart an entire service pool at once.

Setting `MaxErrors` halts a batch early upon failures, yet **does not roll back tasks that already succeeded**. Design explicit compensation if steps have side effects.

### 10.2. Reusing Child Templates with `ACS::Template`

Large platforms often standardize reusable sub-runbooks:

- `InspectEcsHost` – collect host diagnostics from ECS.
- `VerifyRdsConnectivity` – run controlled DB connectivity checks.
- `NotifyChangeOwner` – notify responsible owners.
- `WaitForAppHealth` – poll health endpoints until healthy.
- `RestoreFromSnapshot` – approval-gated recovery workflow.

A parent template invokes a child template:

```yaml
Tasks:
  - Name: inspectHost
    Action: ACS::Template
    Properties:
      TemplateName: My-ECS-InspectHost
      TemplateVersion: v2
      Parameters:
        instanceId: '{{ instanceId }}'
        regionId: '{{ regionId }}'
```

This is a **fragment**; `My-ECS-InspectHost` and version `v2` must already exist. Per OOS documentation, templates cannot embed themselves, cannot form dependency cycles, and nesting depth is capped at **three levels** (embedded cloud product actions count toward nesting rules). **Pin `TemplateVersion`** in parent templates so unreviewed child edits do not roll out automatically.

## 11. Secure Authorization: RAM, STS, and `GenerateExecutionPolicy`

OOS requires permissions to call Alibaba Cloud service APIs. Per `RamRole` docs:

- OOS has **no implicit permissions** over ECS/RDS/OSS.
- If `RamRole` is omitted, OOS can use the execution creator's **temporary permissions** under applicable conditions.
- Specifying `RamRole` lets OOS assume that role and execute with its granted policies.
- Scheduled, event-triggered, or delegated runbooks should use a **persistent RAM role** rather than relying on short-lived creator tokens.
- Permissions to **create/edit templates**, **start executions**, and **mutate cloud APIs** are distinct capabilities.

### 11.1. Three Roles to Separate

| Principal | Example permissions | Risk if overly broad |
| --- | --- | --- |
| **Template author** | Create/update scoped custom OOS templates | Altering templates invoked by production workflows |
| **Execution creator/operator** | Start/List/Get/Cancel allowed executions | Triggering templates against production mistakenly |
| **OOS execution role** | Scoped `ecs:DescribeInstances`, `ecs:RunCommand` | OOS abused to read or delete unrelated resources |

When using a fixed `RamRole`, protect both **template edit rights** and **`PassRole`/assume rights** so users authorized to edit templates cannot hijack a privileged role to invoke arbitrary APIs.

### 11.2. Crafting Least-Privilege Policies

1. List every action/API called by each task.
2. Call **`GenerateExecutionPolicy`** for suggested permissions matching the template.
3. Scope resource ARNs, regions, tags, accounts, and actions wherever services support them.
4. Create a **RAM role** trusting OOS and attach the reviewed custom policy.
5. Grant operators execution rights within tight boundaries; never default to `AdministratorAccess`.
6. Test the role in staging against both in-scope and out-of-scope resources, verifying out-of-scope calls fail.
7. Audit all changes to role policies, templates, and executions.

For an **inventory** runbook, `ecs:DescribeInstances` alone may suffice. Cloud Assistant diagnostic runbooks also need `RunCommand`/`DescribeInvocations`/`DescribeInvocationResults`; note that some APIs only support resource scope `*`, so enforce template selectors and account/tag guardrails alongside IAM.

### 11.3. Secrets and Output Hygiene

Never pass RDS passwords, private keys, or webhook tokens via ordinary `String` parameters where they appear in execution inputs, outputs, logs, or template history. When workflows need secrets, use **Secrets Manager**, identity roles, and tight access controls, and avoid printing environment variables or credential-bearing command outputs.

With `ACS::ECS::RunCommand`, anyone permitted to view execution outputs can read stdout from the guest OS. Drop unnecessary privileges, redact logs, and keep diagnostic output minimal.

## 12. Error Handling, Timeouts, Idempotency, and Rollback

Any production-affecting runbook must answer at least four questions: *which step ran, what failed, is it safe to retry, and how do we recover?*

### 12.1. Task-Level Flow Control

Common attributes:

- `OnError: ACS::END` – stop execution on task failure (default).
- `OnError: otherTaskName` – branch to an error-handling/recovery task.
- `OnSuccess: ACS::NEXT` – proceed to the next task (default).
- `OnSuccess: ACS::END` – terminate cleanly right after the task succeeds.
- `OnCancel` – route when a task is canceled.
- `IsCritical` – controls whether task failure determines overall execution status; set `false` only with extreme care.
- `Retries`, `RetryInterval`, or action-specific retry fields – bounded retries, never applied blindly.
- `ACS::WaitFor` – polls an API for a target state with timeouts and failure conditions.

**Caution:** `OnError: ACS::NEXT` continues the workflow despite failure; never use it to swallow failures in permission checks, backups, or health checks. For non-skippable steps, keep `IsCritical: true` and halt execution.

### 12.2. Idempotency: Retrying Without Duplicating Side Effects

Suppose a snapshot creation task is accepted by ECS, yet OOS times out before recording the output. Unconditionally re-running `CreateSnapshot` can create **two snapshots**. Likewise, notification or instance-creation steps can duplicate side effects.

Design patterns:

1. **Read before write:** check whether the resource is already in the desired state.
2. **Stable identity:** pass a `ClientToken`/idempotency token where supported, or deterministic names/tags where valid.
3. **Check after failure:** query current state instead of immediately re-sending mutations.
4. **Bounded retries:** cap attempts and intervals, failing fast on non-recoverable errors.
5. **Concurrency guard:** ensure two executions never mutate the same resource simultaneously.
6. **Cleanup/compensation:** clean up temporary test resources after verifying they are unneeded; never auto-delete valuable backups.

### 12.3. Error-Handling Flow Example

```mermaid
flowchart TD
  A["Start execution"] --> B["Describe target + check tags"]
  B --> C{"Correct scope / healthy prerequisites?"}
  C -->|No| Stop["Stop, report error, keep evidence"]
  C -->|Yes| D{"Approval needed?"}
  D -->|Yes| Approve["Wait for ACS::Approve"]
  D -->|No| Act["Execute action"]
  Approve --> Act
  Act --> Verify["WaitFor / CheckFor / app health check"]
  Verify --> V{"Post-check passed?"}
  V -->|Yes| Done["Success + output/audit"]
  V -->|No| Compensate["Rollback/compensation per separate playbook"]
  Compensate --> Stop
```

**Rollback is not automatic:** canceling an execution does not undo previously executed APIs. If `StopInstances` succeeded and a post-check later fails, canceling the execution will not restart the instance. Explicit conditional compensation—often requiring operator approval—is needed.

## 13. Organizing OOS as Operations as Code

Treat OOS templates like source code under **Ops as Code**:

```text
Git repository (example, recommended structure only)
  ops/
    oos/
      ecs-read-only-inventory.yaml
      ecs-host-inspection.yaml
      rds-incident-triage.yaml
      README-with-runbook-contract.md
      sample-parameters/
        staging.json
        production.json
      changelog/
        operations.md
```

This is a suggested governance layout, **not an OOS-mandated structure**.

### 13.1. Review and Release Workflow

1. Author writes YAML/JSON templates in Git documenting inputs, outputs, side effects, and required permissions.
2. Validate YAML syntax, OOS schema, action names, and properties; inspect diffs for mutating APIs.
3. Security review: permission scope, secrets, resource selectors, approvals, timeouts, retries, and compensation.
4. Test in staging against sandbox ECS/RDS/OSS, covering success, failure, and cancellation paths.
5. Tag an immutable **template version**; deploy to production referencing that approved version.
6. Separate permissions for template authors, operators, and execution roles; require change tickets for mutating runbooks.
7. Monitor failed executions, ActionTrail, and system metrics; review periodically as APIs/actions evolve.

**Never run templates copied from the Internet directly in production** without auditing every `Task` and required permission. Alibaba Cloud's public templates are helpful references, yet still require inspecting parameters, implicit API calls, and blast radius.

### 13.2. Combining OOS with ROS and Terraform

Use **ROS/Terraform** to provision stable infrastructure (VPC, ECS, RDS, OSS, ALB, IAM/RAM). Use **OOS** for operational workflows (patching, health checks, scheduled dev start/stop, backup/restore drills, OpsItem triage).

Combined pipeline:

```mermaid
flowchart LR
  Git["Git: IaC + OOS templates"] --> CI["Lint / Review / Policy"]
  CI --> Plan["ROS/Terraform plan & review"]
  Plan --> Apply["Provision infrastructure"]
  Apply --> OOS["OOS post-deploy health check"]
  OOS --> Metrics["ARMS / CloudMonitor validation"]
  Metrics --> Release["Promote / rollback decision"]
```

If OOS directly alters ECS security groups or RDS configs managed by Terraform/ROS, it creates **configuration drift**. Define clear **sources of truth**, run drift checks, and reconcile IaC or revert configurations before the next IaC apply.

## 14. Execution Monitoring, Security, and Cost Control

### 14.1. Operational Evidence

To reconstruct any run, retain:

| Data | Purpose |
| --- | --- |
| Template name + version | Know exact logic executed |
| Execution ID + timestamps | Correlate with events, alerts, and API logs |
| Masked input parameters | Identify region/target/owner without exposing secrets |
| Execution role | Know which permissions OOS used |
| Task outcomes + outputs | Trace which steps succeeded or failed |
| Approval decision | Prove sensitive actions were authorized |
| ActionTrail and CloudMonitor/ARMS | Correlate API mutations with application behavior |
| Postchecks/rollback record | Prove operational goal was achieved |

**ActionTrail** captures cloud-layer API calls; **OOS execution details** show task logic; **ARMS/CloudMonitor** show application impact. All three are required to prove a runbook resolved an incident.

### 14.2. Costs

Per current OOS overview documentation, **OOS itself incurs no direct service fee**. However, resources created or invoked by templates still incur charges: ECS/RDS/SLB instances, snapshots, OSS storage/APIs, network traffic, logs, and other managed services. Overly frequent schedules can drive up API load, log volume, and downstream resource bills.

For instance, a “snapshot before patching” runbook creates a new snapshot on every execution; without retention/cleanup policies, snapshot storage bills climb steadily. Similarly, a dev ECS start/stop schedule saves compute hours without eliminating disk, snapshot, or network fees.

### 14.3. Rate Limits and Scale

- Start batches with low concurrency, scaling cautiously based on API/target capacity.
- Constrain targets by resource group, tag, region, and environment.
- Account for ECS/RDS/OSS service quotas and API throttling using appropriate backoff.
- In multi-region batches, bind `RegionId` explicitly per **task** rather than relying on defaults that might hit the wrong region.
- Inspect child executions, nesting depth, and per-item outcomes rather than only parent status.
- Separate read-only diagnostics from disruptive remediation so roles stay tightly scoped.

## 15. Troubleshooting Common Errors

| Symptom | Common cause | Check and resolution |
| --- | --- | --- |
| Template syntax/schema error | Bad YAML indent, wrong action/property names, type mismatch | Check OOS action docs, `FormatVersion`, and parameter quoting |
| `AccessDenied` during execution | OOS role missing permission or wrong trust policy | Check effective role, `GenerateExecutionPolicy`, RAM trust, and resource scope |
| ECS `RunCommand` fails | Cloud Assistant agent stopped, wrong instance/region, missing rights | Check Cloud Assistant, guest OS, working dir, timeout, and task output |
| API task succeeds before command finishes | `RunCommand` OpenAPI returns only `InvokeId` | Use `WaitFor` + `DescribeInvocationResults` or the product action |
| Empty output | Wrong region, overly narrow filter, pagination, wrong `ValueSelector` | Inspect raw API response and task output inside execution |
| Schedule never runs | `EndDate` passed, wrong timezone/cron, expired temp role | Check parent `Waiting`, child executions, `RamRole`, and expression |
| Child template fails | Missing `TemplateName`/version, parameter mismatch | Pin version; check nested dependencies and max depth |
| Batch fails across many instances | High concurrency, wrong targets, quota/API throttling | Lower `RateControl`, filter by tags, use bounded retries |
| Runbook finishes, yet incident persists | Postcheck checked only API/instance status | Inspect ARMS/CloudMonitor, health endpoints, and DB dependencies |
| Restarts loop repeatedly | Alarm did not clear or concurrent events fired | Add cooldown/dedup, per-resource locking, and human escalation |
| Hard to audit | Template/version unpinned, missing execution logs | Record execution ID, version, role, and redacted inputs |
| Drift after automation | OOS edited Terraform/ROS-managed resources | Reconcile with IaC state and change management |

## 16. Capstone Lab: Standardizing ECS Inspection Workflows

### 16.1. Scenario

The `order-service` team operates three **staging** ECS instances in one Alibaba Cloud region inside an authorized test resource group. On every release, the team needs to verify which hosts are `Running`, free disk space, application startup, and 5xx errors. Initially done manually, they build an OOS runbook in progressive tiers:

- **Tier 1: read-only inventory** – using the `DescribeInstances` template from Section 5.
- **Tier 2: host diagnostics** – using `ACS::ECS::RunCommand` from Section 6 on one ECS instance.
- **Tier 3: batch** – executing across all three ECS instances with low concurrency.
- **Tier 4: scheduled** – periodic inventory within a test window using `EndDate`.
- **Tier 5: human-approved remediation (design)** – proposing a restart for an unhealthy ECS instance with approval and post-checks; live restart execution is not required in the lab.

### 16.2. Learner Tasks

1. Confirm account/region, resource group, tag `env=staging`, and the authorized instance ID list.
2. Create a read-only role for `DescribeInstances` or use appropriate temporary permissions; document the permission table.
3. Create the custom template from Section 5 and start an execution with `status=Running`.
4. Read `Outputs.instanceIds`, record execution ID, timestamp, instance count, and explain pagination limits.
5. Create a template running `uptime`/`df -h /` on **one** lab ECS via Cloud Assistant; check exit code and output.
6. Update the design to batch three ECS instances with `RateControl.Concurrency=2` and `MaxErrors=0`; record per-host results.
7. Add `ACS::TimerTrigger` to a read-only job with a future UTC `EndDate` and observe parent/child executions.
8. Diagram an OOS workflow reacting to an ARMS/CloudMonitor API 5xx alert, marking approval, cooldown, rollback, and post-check points.
9. Describe how to store YAML in Git, review template versions, and restrict permissions so production cannot be triggered accidentally.

### 16.3. Evidence and Pass Criteria

| Item | Expected evidence |
| --- | --- |
| OOS concepts | Accurate distinction among template, task, action, and execution |
| Read-only template | Saved YAML executes cleanly with valid output and region |
| Permissions | Identifies creator, assumed OOS role, and effective API permissions |
| Cloud Assistant | Output from lab ECS confirming execution inside guest OS |
| Batch | Rate control configured, right targets selected, per-item results visible |
| Schedule | Trigger placed first, valid `EndDate`, explains parent/child executions |
| Remediation design | Includes precheck, approval, post-check, rollback, and loop prevention |
| Auditing | Execution ID, template version, redacted inputs, and ActionTrail |
| IaC governance | Explains how OOS affects drift in ROS/Terraform |
| Cost | Separates OOS (free) from fees of manipulated resources |

### 16.4. Self-Check Questions

1. Why is an OOS runbook different from a Terraform/ROS stack managing desired state?
2. How do `ACS::ExecuteAPI` and `ACS::ECS::RunCommand` differ in abstraction level and results?
3. Why can an execution sit in `Waiting` even when zero errors occurred?
4. For `ACS::TimerTrigger`, what rules govern position in `Tasks`, maximum triggers, and `EndDate`?
5. When running scheduled templates under a RAM identity, why is a persistent `RamRole` needed?
6. If `DescribeInstances` returns 20 instance IDs, is that guaranteed to be the whole account?
7. When invoking `RunCommand` directly via OpenAPI, why must you poll invocation status and check the exit code?
8. What risk does `OnError: ACS::NEXT` pose on backup or authorization steps?
9. Why does canceling an OOS execution not automatically roll back already-executed API calls?
10. If one alarm spawns three executions trying to restart the same VM, how do you prevent duplicates?
11. Why must parent templates pin child template versions in production?
12. If OOS edits a security group still managed by Terraform, what problem arises?
13. Given OOS itself is free, which costs and limits must you still monitor?
14. What evidence proves a runbook recovered the application rather than merely restarting the ECS VM?

## 17. Official Alibaba Cloud References

Product docs, action behaviors, limits, versions, and console menus evolve by region and release. Verify against these official pages before production rollout:

1. [CloudOps Orchestration Service – What is OOS?](https://www.alibabacloud.com/help/en/oos/product-overview/introduction-to-oos) – purpose, use cases, billing.
2. [OOS – Terms](https://www.alibabacloud.com/help/en/oos/product-overview/terms) – template, task, action, and execution.
3. [OOS – Template authoring guide](https://www.alibabacloud.com/help/en/oos/user-guide/template-coding-standard) – field order, naming, indentation, and selectors.
4. [OOS – Template parameters](https://www.alibabacloud.com/help/en/oos/user-guide/overview-of-parameters-in-the-template) – input types and pseudo parameters.
5. [OOS – Common action properties](https://www.alibabacloud.com/help/en/oos/user-guide/common-action-attributes) – `OnError`, outputs, `DescribeInstances` examples.
6. [OOS – Create a template](https://www.alibabacloud.com/help/en/oos/user-guide/create-a-template) – UI, custom templates, batch commands.
7. [OOS – Process configuration editor](https://www.alibabacloud.com/help/en/oos/user-guide/use-the-oos-process-configuration-editor-to-create-a-template-two) – visual authoring and YAML switching.
8. [OOS – RAM role](https://www.alibabacloud.com/help/en/oos/user-guide/ramrole) – execution creator rights and OOS role assumption.
9. [OOS – GenerateExecutionPolicy API](https://www.alibabacloud.com/help/en/oos/developer-reference/api-oos-2019-06-01-generateexecutionpolicy) – generating template policies.
10. [OOS – ACS::TimerTrigger](https://www.alibabacloud.com/help/en/oos/user-guide/acs-timertrigger) – schedules, constraints, parent/child executions.
11. [OOS – ACS::Approve](https://www.alibabacloud.com/help/en/oos/user-guide/acs-approve) – approval waits and webhook notifications.
12. [OOS – ACS::Template](https://www.alibabacloud.com/help/en/oos/user-guide/acs-template) – child templates and nesting depth limits.
13. [OOS – Cloud service actions](https://www.alibabacloud.com/help/en/oos/user-guide/cloud-product-action/) – integrated action catalog.
14. [OOS – ACS-ECS-RunShellScript](https://www.alibabacloud.com/help/en/oos/user-guide/acs-ecs-runshellscript) – `RunCommand` action and outputs.
15. [OOS – ACS-ECS-BulkyRunCommand](https://www.alibabacloud.com/help/en/oos/user-guide/acs-ecs-bulkyruncommand) – batch execution and rate control.
16. [OOS – Operation Center](https://www.alibabacloud.com/help/en/oos/user-guide/operation-and-maintenance-center/) – OpsItems and automated remediation.
17. [OOS – EventBridge default rules](https://www.alibabacloud.com/help/en/oos/user-guide/create-operations-items-by-using-default-rules) – event-driven OpsItem creation.
18. [OOS – StartExecution API](https://www.alibabacloud.com/help/en/oos/developer-reference/api-oos-2019-06-01-startexecution) – launching from APIs/pipelines.
19. [OOS – Public templates](https://www.alibabacloud.com/help/en/oos/user-guide/public-templates/) – official reference templates.

**Key takeaway:** A strong runbook does not stop at automating API calls. It selects **the right resources**, enforces **least-privilege permissions**, runs under **verified conditions**, stops safely on errors, and captures **post-check evidence**. OOS turns those procedures into governable, reusable, and auditable Operations as Code.
