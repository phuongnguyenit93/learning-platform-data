# Describing Commands or Operations with Clear Parameters and Verification Conditions

An operating procedure is only useful when the executor knows exactly what to do, on which target, with which parameters, and on what basis to verify the outcome. Instructions such as "restart service," "check deployment," or "rollback on error" leave too many implicit decisions. An on-call engineer could act on the wrong cluster, wrong namespace, use the wrong revision, skip prerequisites, or declare success merely because a command returned without checking actual system state.

A good operating procedure describes each operation as an executable and verifiable unit: purpose, scope, required permissions, preconditions, syntax, parameter meanings, expected results, stop conditions, and post-operation verification steps. For risky actions, the procedure must explicitly state approvals, recovery plans, and safety limits.

Within the `DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS` module, operating procedures are part of handing a service over to production. The Service Owner and operations team must ensure common operations—such as health checks, configuration changes, load throttling, or rollbacks—have instructions clear enough for on-call execution under pressure. Operational Readiness Review (ORR) must see evidence that commands have been tested, parameters are defined, permissions are controlled, and verification conditions reflect actual service state.

## 1. Purpose and Structure of an Operating Procedure

An operating procedure (SOP) or runbook is a controlled guide for an operational task. An SOP is not merely a list of commands. It describes the goal, scope, conditions, decisions, and evidence so others can perform the same operation consistently.

### 1.1. What Questions Must an Operation Answer?

Before writing commands, establish:

- **Why:** what problem does the operation solve or what goal does it achieve?
- **When:** under what conditions is execution allowed, and when must it stop?
- **Where:** in which environment, cluster, namespace, region, or resource does it run?
- **Who:** who is permitted to execute, who approves, and who must be notified?
- **What:** exactly which objects and states will be read or modified?
- **How:** what are the syntax, parameters, order, and timeouts?
- **Expected result:** what does a normal outcome look like?
- **Verification:** which independent check proves the goal was achieved?
- **Recovery:** if it fails mid-way, how do we handle and revert it?

If an important question lacks an answer, the executor must guess. That is a sign the SOP is not clear enough.

### 1.2. Recommended Structure for an Operation

| Section | Content |
|---|---|
| Name and ID | Short name, unique ID for referencing in tickets/incidents |
| Purpose | Operational outcome to achieve |
| Scope | Service, environment, region, cluster, namespace, and resource |
| Applicability | Symptoms or requests triggering the operation |
| Risk | Potential impact, dependencies, and blast radius |
| Roles/permissions | Executor, approver, least privilege |
| Preconditions | Checks that must pass before execution |
| Command/operation | Full syntax, parameters, and allowed values |
| Expected result | Expected output or state |
| Postconditions | State that must hold after execution |
| Verification | Commands or checks confirming the outcome |
| Stop conditions | Conditions requiring halt and escalation |
| Recovery/rollback | How to recover, conditions, and limits |
| Evidence | Logs, sanitized outputs, change ID, and timestamps to store |

Not every operation needs every section at the same length. A read-only status command can be brief; an operation changing traffic or data needs complete preconditions, approvals, verification, and recovery.

### 1.3. Distinguishing Commands, Operations, and Procedures

- **Command:** a specific statement with syntax and parameters, such as querying deployment status.
- **Operation:** an action with a goal and conditions, possibly comprising multiple commands, such as rolling back a deployment.
- **Procedure:** an ordered sequence of operations and decision points, such as investigating a failing rollout and deciding whether to pause or roll back.

A runbook should break procedures into small operations with clear inputs and outputs. Avoid chaining multiple mutating commands onto a single shell line, which hides which command executed when an error occurs.

## 2. Describing Exact Syntax and Parameters

The executor needs to know which object a command acts upon and how each parameter changes behavior. Providing a sample command without explaining placeholders or default values is insufficient.

### 2.1. Distinguishing Commands, Arguments, and Options

A command typically takes the form:

~~~text
command [global-options] subcommand [arguments] [flags]
~~~

Example:

~~~bash
kubectl rollout status deployment/checkout --namespace=production --timeout=120s
~~~

| Component | Value | Meaning |
|---|---|---|
| Executable | `kubectl` | CLI used to send requests to the Kubernetes API |
| Subcommand | `rollout status` | Monitor rollout status |
| Resource argument | `deployment/checkout` | Resource type and deployment name |
| Namespace flag | `--namespace=production` | Scope target to the `production` namespace |
| Timeout flag | `--timeout=120s` | Stop waiting after a maximum of 120 seconds |

Do not omit the namespace on the assumption that "a default namespace is set." The current context can differ across terminals or users. For production operations, specify the cluster/context and namespace to verify.

### 2.2. Parameter Classification

Each parameter should be documented by type:

- **Required:** must be supplied.
- **Optional:** may be omitted; must state default value and impact.
- **Enumerated:** accepts only a fixed set of values, e.g., environment is `staging` or `production`.
- **Numeric/range:** integer, float, or valid bounds; explicitly state units.
- **Duration:** time with units such as `ms`, `s`, `m`, or `h`.
- **Identifier:** resource name, revision, account, region, or release ID.
- **Boolean flag:** enables/disables a behavior; explain the default.
- **Sensitive input:** secret or credential; never place real values in runbooks or command history.

### 2.3. Required Parameter Table

A good parameter table can use this structure:

| Name | Required | Type/Unit | Valid Values or Example | Default | Meaning |
|---|---|---|---|---|---|
| `environment` | Yes | enum | `staging`, `production` | None | Target environment |
| `namespace` | Yes | identifier | `production` | None | Namespace containing the resource |
| `resource_name` | Yes | identifier | `checkout` | None | Specific resource name |
| `timeout` | Yes for wait operations | duration | `120s` | None | Maximum time to wait for result |
| `revision` | Yes for targeted rollback | integer | `12` | None | Revision to restore |
| `dry_run` | Depends on command | boolean | `true`/`false` | CLI-dependent | Run simulated check if command supports it |

Do not write "default" if the actual value depends on a config file, context, or CLI version. In that case, document how to inspect the current value.

### 2.4. Placeholders Must Follow a Convention

In runbooks, use recognizable placeholders and explain them before running:

~~~text
<CLUSTER_CONTEXT>     approved target context
<NAMESPACE>           namespace containing the service
<DEPLOYMENT>          deployment name
<REVISION>            verified revision to restore
<CHANGE_ID>           associated change/incident ID
~~~

Do not use sample values like `production`, `latest`, or `0` ambiguously. If a command could execute with an unreplaced placeholder, the executor might inadvertently modify the wrong resource. The runbook should require confirming all placeholders prior to execution.

### 2.5. Units and Value Ranges

Explicitly state units for timeouts, capacity, ratios, and counts:

- `120s` differs from `120m`.
- `512Mi` differs from `512M` depending on measurement base.
- `0.8` may represent an 80% ratio or a floating-point value depending on the field.
- `--replicas=3` sets the desired replica count; it does not guarantee 3 available replicas.

If a value is a percentage, clarify whether to enter `80`, `80%`, or `0.8`. Never force the executor to convert units by guesswork.

## 3. Preconditions: Pre-Execution Checks

A precondition is a condition that must be true before an operation starts. It prevents running the right command on the wrong environment, wrong resource, or wrong time.

### 3.1. Confirming Identity and Environment

Before production operations, verify:

- Current identity and granted role.
- Connected cluster/account/subscription/region.
- Namespace or resource scope.
- Environment recorded in the change/incident.
- Permitted timing and change window.
- Absence of change freezes or conflicting incidents.

With Kubernetes, you can use:

~~~bash
kubectl config current-context
kubectl get namespace production
~~~

Results must match the cluster and namespace listed in the change record. If context is incorrect or cannot be verified, stop; never run a mutating command as a test to "see if it works."

### 3.2. Verifying Least-Privilege Access

Verify required permissions prior to acting. For example:

~~~bash
kubectl auth can-i get deployments --namespace=production
kubectl auth can-i patch deployments --resource-name=checkout --namespace=production
~~~

The first command checks read permission on deployments in the namespace. The second checks patch permission specifically on the `checkout` deployment. A `yes` result only proves technical authorization under current policies; it does not replace change approval or validate appropriateness of the operation.

Do not request `cluster-admin` if the operation only needs permission on one resource in a namespace. If permissions are insufficient, route requests to the owner/IAM per procedure; never attempt to bypass controls.

### 3.3. Checking Current State

Before making changes, capture baseline state:

~~~bash
kubectl get deployment checkout --namespace=production --output=wide
kubectl get pods --namespace=production --selector=app=checkout --output=wide
~~~

Inspect desired replicas, available replicas, image/version, pod readiness, restart count, and node placement. The selector `app=checkout` only works if the actual resources carry that label; the runbook must verify the label selector against the service config before use.

### 3.4. Checking Dependencies and Blast Radius

An operation on a deployment can affect databases, queues, caches, gateways, or dependent services. Prior to execution:

- Identify dependencies needed for core functionality.
- Check dependency health and quotas.
- Confirm remaining capacity while some instances restart or drain.
- Review current traffic, batch schedules, and business events.
- Identify potentially impacted tenants/regions/endpoints.
- Verify no other changes are concurrently modifying the same resource.

Do not proceed with a rollout or restart when remaining capacity cannot sustain current load, unless it is an incident mitigation decided by the Incident Commander.

### 3.5. Checking Change and Approval

Production-modifying operations must link to a change or incident record. The runbook must state:

- Types of operations requiring approval.
- Roles authorized to approve.
- Change/incident ID that must be logged.
- Mandatory notification conditions for dependent teams.
- Execution window and end deadline.
- Emergency cases permitting the break-glass procedure.

Do not infer operational approval from holding permission to run a command. Technical authorization and operational authorization are two separate controls.

## 4. Expected Results and Verification Conditions

A command may return exit code 0 without proving the business goal was met. For example, a scale command can successfully update desired replicas while new pods fail to start. Therefore, SOPs must separate command outcome from operation outcome.

### 4.1. Separating Command Result from Operation Outcome

- **Command result:** Did the CLI/API accept the request? What exit code did it return? Were there syntax, permission, or timeout errors?
- **Operation outcome:** Does post-operation system state meet the objective? Can users access the service? Have SLIs/SLOs recovered?

For example, `kubectl rollout status` completing indicates the rollout reached a state Kubernetes considers complete. It does not prove payment flows, data integrity, or user experience are healthy. Smoke tests and business SLIs are still required.

### 4.2. Specifying Expected Output

Do not just write "command succeeded." Describe:

- Key lines or fields that must appear.
- Expected values and acceptable ranges.
- Which states are normal and which require halting.
- Possible timeouts or exit codes.
- Which outputs require redacting sensitive data before saving.

For example, after a rollout, verify the deployment observed the new generation and available replicas match the target. If `availableReplicas` is below `spec.replicas`, do not mark complete even if the deploy command returned no errors.

### 4.3. Post-Operation Independent Verification

Prefer checks that do not merely repeat the same source that applied the change:

- Deployment change: check pod readiness, service endpoints, and synthetic requests.
- Route change: test requests from an external vantage point.
- Queue consumer change: check completion rate, oldest age, and DLQ.
- Database change: verify connectivity, business queries, and consistency.
- Alert change: inject a canary event and confirm the right on-call receives it.

Independent checks catch cases where the control plane reports success while the data plane or business flow remains broken.

### 4.4. Setting PASS/FAIL Criteria

An operation should have concrete acceptance criteria:

| Check | PASS When | FAIL When |
|---|---|---|
| Command | Exit code and response match documentation | Syntax, permission, timeout, or unknown response error |
| Resource state | Resource reaches target state | Resource stalls or enters an error state |
| Health | Readiness and synthetic checks pass | Probes fail or critical flows fail to complete |
| Capacity | Headroom within approved thresholds | CPU, memory, connections, or queues near dangerous limits |
| User impact | SLIs do not degrade beyond guardrails | Error/latency/business SLIs cross stop conditions |
| Evidence | Output, timestamp, actor, and change ID logged | Cannot trace operation or result |

If an outcome is indeterminate, treat it as failed until proven otherwise. Do not interpret "no errors seen" as PASS when telemetry or checks are broken.

## 5. Exit Codes, Errors, and Timeouts

Exit codes are an important CLI signal, though interpretation varies by tool. Runbooks should list common errors and corresponding actions.

### 5.1. Error Classification Template

| Category | Example | Action |
|---|---|---|
| Syntax/argument | Wrong flag name, missing parameter | Stop, fix runbook or parameter; do not try random variations in production |
| Authentication | Expired token, invalid credential | Verify identity and credential issuance procedure |
| Authorization | Lacks permissions on resource | Stop and route to owner/IAM; do not arbitrarily escalate privileges |
| Not found | Wrong namespace or resource name | Verify context, scope, and resource ID |
| Conflict | Concurrent modification or stale resource version | Read fresh state, assess parallel changes before retrying |
| Rate limit/quota | API or dependency rejects due to exceeding limits | Back off, throttle, or request quota adjustment |
| Timeout | No response within deadline | Verify actual state before re-running |
| Partial failure | Some instances/steps succeed while others fail | Record scope, halt expansion, and use recovery runbook |
| Unknown | Unclassified error | Preserve output, halt risky actions, and escalate |

### 5.2. Timeout Does Not Mean the Operation Failed

The CLI may time out while the API server already accepted and continues processing the request. Re-running immediately can trigger duplicate or conflicting operations.

On timeout:

1. Do not immediately re-run the mutating command.
2. Read resource state using read-only commands.
3. Check audit/events or operation IDs if provided by the tool.
4. Determine whether the operation never started, is in progress, or already completed.
5. Retry only when retries are known to be safe and current conditions allow.

### 5.3. Bounded Retries

Runbooks must specify maximum retry counts, wait intervals, and stop conditions. For temporarily rate-limited APIs, respect `Retry-After` if present; apply backoff and jitter where appropriate.

Do not infinitely retry production-modifying operations. A retry can add load, duplicate side effects, or mask a root error needing investigation.

## 6. Safety During Command Execution

Operational commands can alter production rapidly. Runbooks must clarify blast radius and safeguards before providing syntax.

### 6.1. Read-Only Before Write

Procedures should separate state-reading commands from state-changing commands:

- Read-only: `get`, `describe`, `list`, `status`, `query`.
- Mutating: `apply`, `patch`, `delete`, `scale`, `restart`, `rollback`.

Executors must run read checks and verify targets first. Mutating commands must appear after preconditions and approvals, not upfront as exploratory steps.

### 6.2. Dry-Run and Its Limits

If supported by the tool, use dry-run to validate configuration or simulate requests before applying. Example:

~~~bash
kubectl apply --filename=deployment.yaml --namespace=production --dry-run=server
~~~

Server-side dry-run asks the API server to validate the request as far as possible without persisting changes like a normal apply. However, dry-run does not prove a rollout will succeed, pods have sufficient capacity, or the application meets SLOs. Inspect results and continue verifying after real application.

Not all commands have a safe dry-run or identical semantics. Specify supported tools and versions; do not invent flags unverified by tool documentation.

### 6.3. Avoiding Secrets on the Command Line

Never place real passwords, tokens, private keys, or credentials in:

- Runbook command examples.
- Shell history or long-lived scripts.
- Tickets, chats, screenshots, or attached outputs.
- Arguments visible in process lists.

Prefer identity/workload identity, secret managers, file descriptors, or platform-safe prompt mechanisms. If temporary environment variables are needed, document secure provisioning and cleanup; never print values to logs.

### 6.4. Limiting Blast Radius

Before acting, determine maximum scope:

- One resource or the entire namespace?
- One tenant or all tenants?
- One region or the entire system?
- One partition or the entire queue?
- One instance or the entire deployment?

Prefer canary or batched operations when possible. Do not use wildcards or broad selectors when targeting a single resource. The runbook must describe how selectors are verified.

### 6.5. Separating Executor and Approver

For high-risk operations, executor and approver may be two separate roles. Record actor, approver, timestamp, change ID, and outcome. Do not use shared accounts, which destroy auditability.

## 7. Idempotency and Re-Run Safety

An operation is idempotent when repeated execution under identical conditions does not alter the final outcome beyond the first run. This property is crucial when commands time out, on-call is unsure whether execution ran, or automation retries.

### 7.1. Classifying Operations

| Type | Example | Notes |
|---|---|---|
| Read-only | `get deployment`, `describe pod` | Safe to re-run, though output can differ as state changes |
| Desired-state apply | Apply managed manifest | Can be idempotent on desired state, though admission webhooks/controllers can still produce side effects |
| Imperative mutation | `scale`, `patch`, `restart` | Requires understanding current state and impact of repetition |
| One-time action | Delete data, send payment, run migration | Never retry without verifying state and idempotency keys |
| Compensating action | Rollback, restore, or replay | May not reverse side effects; requires dedicated conditions |

### 7.2. Explicitly Stating Repeat Safety

Every operation should include a field:

- `Repeat-safe: Yes` if safe to re-run under stated conditions.
- `Repeat-safe: No` if re-running may create duplicate side effects.
- `Repeat-safe: Conditional` if safe only after inspecting state.

If not idempotent, require an operation ID, idempotency key, lock, or state-inspection step before retrying.

### 7.3. Do Not Equate Desired State with Actual State

An `apply` command sets desired state, yet controllers need time to converge. A `scale` command updates desired replicas, yet pods might fail to schedule. SOPs must verify both desired state and actual/available state.

## 8. Recovery and Rollback in Operating Procedures

Rollback must be prepared before making changes. Not every operation can be reversed with a single undo command.

### 8.1. Recording the Rollback Point

Before making changes, record:

- Running revision or artifact.
- Configuration version and feature flag state.
- Database schema/migration state.
- Relevant dependencies or message contracts.
- Replica count, traffic share, and health baseline.
- Change ID and start timestamp.

For operations deleting or modifying data, identify a backup/restore point and verify recoverability before starting.

### 8.2. Rollback Conditions

Examples:

- Rollout fails to reach readiness within timeout.
- Error rate or latency exceeds guardrails.
- Business synthetic test fails.
- Capacity drops below minimum headroom.
- Data errors or schema incompatibilities occur.

Do not roll back solely on a noisy metric without confirmation. Conversely, do not wait for every dashboard if reliable evidence shows users are severely impacted.

### 8.3. Rollback Is Not Always Complete Reversal

Reverting to an older application image does not automatically undo:

- Committed database migrations.
- Newly published queue messages.
- Dispatched external emails, payments, or side effects.
- Data written under the new schema.
- Modified caches or sessions.

For stateful changes, roll-forward, compensating transactions, or a dedicated restore procedure may be needed. The runbook must state rollback limits and conditions where rollback is prohibited.

## 9. Example SOP: Inspecting a Rollout and Rolling Back a Deployment

The following example illustrates how to write a complete Kubernetes operation. Cluster name, namespace, deployment, revision, and timeout are sample values; replace them with verified values from the change record. Do not run mutating commands if context, revision, or approval do not match.

### 9.1. Operation Metadata

| Field | Sample Value |
|---|---|
| ID | `SOP-REL-ROLLBACK-001` |
| Purpose | Restore the `checkout` deployment to a verified revision when a new rollout causes degradation |
| Scope | Approved production cluster, `production` namespace, `checkout` deployment |
| Executor | Production on-call or authorized release operator |
| Approver | Incident Commander or change approver per severity |
| Risk | Pod restarts, temporary capacity reduction, data or message incompatibility |
| Rollout timeout | 120 seconds for this example |
| Repeat-safe | Conditional; must check revision and state before re-running |

### 9.2. Activation Conditions

Consider rollback only when:

- Canary or new rollout violates agreed stop conditions.
- SLIs or synthetic tests show user impact linked to the release.
- Target revision is verified as a previously stable version.
- Old revision remains compatible with current schema, messages, and dependencies.
- Sufficient capacity exists for the old revision to serve traffic.
- Incident/change record explicitly logs the approver.

If a breaking migration or irreversible side effect occurred, halt this procedure and transition to the recovery/roll-forward plan designed for that change.

### 9.3. Step 1 — Confirm Context and Namespace

~~~bash
kubectl config current-context
kubectl get namespace production
~~~

**Parameters and conditions:**

| Component | Condition |
|---|---|
| Current context | Must match the production cluster recorded in the change/incident |
| Namespace | Must exist and be the correct namespace for `checkout` |

**PASS:** context and namespace match change documentation.  
**FAIL:** unclear context, wrong cluster, or missing namespace; stop and contact platform on-call.

### 9.4. Step 2 — Check Permissions and Deployment State

~~~bash
kubectl auth can-i get deployments --namespace=production
kubectl auth can-i patch deployments --resource-name=checkout --namespace=production
kubectl get deployment checkout --namespace=production --output=wide
~~~

**PASS:** read and patch permissions are properly scoped; deployment exists; current image/version matches the release under investigation.  
**FAIL:** insufficient permissions, missing resource, or mismatched state; do not proceed with another guessed resource name.

### 9.5. Step 3 — Check Revision and Rollout History

~~~bash
kubectl rollout history deployment/checkout --namespace=production
~~~

Identify the current revision and the prior revision verified as stable. To inspect details of a specific revision:

~~~bash
kubectl rollout history deployment/checkout --namespace=production --revision=12
~~~

In this example, `12` is a sample revision. The executor must substitute the revision confirmed in the release record or by an authorized owner. Do not assume the immediately preceding revision is always healthy: an intermediate rollout may have contained defects.

**PASS:** target revision exists, corresponding artifact/config are identified and compatible with current data state.  
**FAIL:** unable to identify a stable revision or insufficient history; stop and escalate to Recovery Lead.

### 9.6. Step 4 — Approve and Execute Rollback

After approver confirmation, log change/incident ID, actor, target revision, and timestamp. Example command:

~~~bash
kubectl rollout undo deployment/checkout --namespace=production --to-revision=12
~~~

**Parameter meanings:**

| Parameter | Meaning |
|---|---|
| `deployment/checkout` | Deployment to roll back |
| `--namespace=production` | Scoped to the `production` namespace |
| `--to-revision=12` | Verified target revision |

This command reverts the deployment's Pod template to the specified revision. It does not automatically undo database migrations, emitted events, or external side effects.

**Expected command result:** API accepts the rollback request.  
**Do not declare complete at this step:** monitor the rollout and inspect service health after controller convergence.

### 9.7. Step 5 — Monitor Rollout

~~~bash
kubectl rollout status deployment/checkout --namespace=production --timeout=120s
~~~

**PASS:** rollout finishes within timeout and deployment reaches desired available replicas.  
**FAIL:** timeout, stalled rollout, pods not ready, or image pull/crash errors. Halt further steps and escalate to incident per runbook.

A timeout only means the command did not receive completion within the wait window. Before re-running rollback, inspect deployment state and current revision to see how far the prior request progressed.

### 9.8. Step 6 — Verify Pods and User Journeys

~~~bash
kubectl get deployment checkout --namespace=production --output=wide
kubectl get pods --namespace=production --selector=app=checkout --output=wide
~~~

Next, run approved synthetic checkouts or smoke tests. Check error rate, latency, payment authorization, and critical dependencies on dashboards/SLIs.

**PASS when all of the following hold:**

- Deployment available replicas match desired replicas.
- New pods are not in `CrashLoopBackOff`, `ImagePullBackOff`, or prolonged `NotReady`.
- Synthetic checkout completes with expected result.
- Error rate and latency return within guardrails.
- No new data errors or side effects appear.

If the deployment is healthy yet synthetic/business SLIs remain failing, the rollback did not resolve the incident. Keep the incident open and investigate dependencies, data, or other changes.

### 9.9. Step 7 — Record Evidence and Close Operation

Record:

- Cluster context, namespace, deployment, and target revision.
- Actor, approver, change/incident ID.
- Timestamp, command result, and sanitized output.
- Rollout status and available replica count.
- Synthetic tests and pre/post SLIs.
- Remaining issues, action owners, and deadlines.

Mark the SOP complete only when postconditions pass and the Incident Commander/Service Owner confirms per policy. Do not delete old revisions or artifacts before the rollback window closes.

## 10. Reusable Command Specification Template

Use the template below to author other operations. Replace all bracketed values and remove inapplicable guidance after filling out.

~~~~markdown
### [ID] Operation Name

**Purpose:** [Outcome to achieve]
**Scope:** [Service / environment / region / resource]
**Trigger:** [Symptom or request]
**Executor:** [Role/team]
**Approver:** [Role or conditions waiving approval]
**Risk:** [Blast radius and side effects]
**Repeat-safe:** [Yes / No / Conditional]

#### Preconditions
- [ ] [Context/account/region verified]
- [ ] [Resource and current state verified]
- [ ] [Valid permissions and approvals]
- [ ] [Sufficient dependencies/capacity]
- [ ] [Rollback/recovery point ready]

#### Command
~~~bash
[Full command with parameters]
~~~

| Parameter | Required | Type/Unit | Value | Meaning |
|---|---|---|---|---|
| [name] | [Yes/No] | [type] | [value] | [meaning] |

**Expected result:** [Output/exit code/state]

#### Verification
1. [Read-only command or independent check]
2. [PASS condition]
3. [FAIL condition and action]

#### Stop / Recovery
- Stop when: [condition]
- Do not retry when: [condition]
- Recover via: [procedure/reference]
- Escalate to: [owner/on-call]

#### Evidence
[Change ID, actor, timestamp, sanitized output, dashboard/test results]
~~~~

This template is an authoring structure only. Actual commands must be tested against current CLI/API versions and permissions; never copy templates verbatim with unreplaced placeholders.

## 11. Change and Version Management for Runbooks

Operating procedures are operational assets that must be managed as part of service ownership.

### 11.1. SOP Metadata and Ownership

Every SOP should include:

- Stable ID and title.
- Service owner and technical owner.
- Content approver.
- Document version and update date.
- Applicable CLI/API or platform versions.
- Applicable environment and scope.
- Links to related changes, incidents, or documents.
- Next review date.

Do not use documents with unknown owners or unknown tool-version applicability for high-risk production operations.

### 11.2. When to Update a Runbook

Update when:

- CLI/API syntax or semantics change.
- Resource names, labels, namespaces, or topology change.
- IAM roles or approval flows change.
- SLOs, thresholds, or capacity change.
- An incident reveals missing verification or recovery steps.
- A game day reveals the operation cannot be executed as documented.
- Service ownership or on-call team changes.

Every change needs review and history tracking. Do not alter production documentation mid-incident without tracking changes; if an emergency workaround is needed, record it temporarily and update formally afterward.

### 11.3. Testing Documentation

Review according to risk tier:

- Read-only commands: verify syntax and output in an appropriate environment.
- Config-changing commands: dry-run if available, test in staging, and test rollback.
- Destructive commands: verify permissions, backups, scope, and approvals; use an isolated test environment.
- Incident procedures: tabletop/game day with on-call and dependent teams.

An untested runbook may contain wrong parameters, missing permissions, or broken links. Record test dates and outcomes, not just text edit dates.

## 12. Security and Controls When Recording Output

Command output serves as evidence but can contain sensitive data. Procedures must state what to store, who may access it, and what to redact.

- Redact tokens, passwords, private keys, session cookies, and credentials.
- Avoid putting payloads containing PII into tickets unnecessarily.
- Never store full environment dumps or secret configurations.
- Use controlled logging/audit systems instead of pasting data arbitrarily into chat.
- Log actor, timestamp, resource ID, and change ID for traceability.
- Restrict edit access to SOPs and execution access to production commands.
- Use individual accounts or auditable workload identities; avoid shared accounts.
- Revoke temporary permissions after emergency operations conclude.

If a command returns sensitive data, the runbook must instruct on-the-spot verification and saving only sanitized output or aggregate status.

## 13. Common Mistakes When Describing Operations

- **Listing only the command name:** executors do not know parameters, scope, or defaults. Document full syntax and parameter tables.
- **Not verifying context:** commands succeed on the wrong cluster/account. Add environment verification before acting.
- **Using unexplained placeholders:** on-call engineers may supply wrong revisions or resources. Define placeholders, types, and verification sources.
- **Omitting units:** timeouts, memory, or thresholds are misread. Specify units and valid ranges.
- **Checking only exit codes:** the command succeeds while the service remains unhealthy. Add postconditions and business checks.
- **Retrying immediately after timeout:** the prior operation may still be running. Check actual state before retrying.
- **Omitting idempotency:** repetitions can cause duplicate side effects. Document `Repeat-safe` and retry conditions.
- **Missing stop conditions:** executors proceed even when preconditions break. Document stop conditions and escalations.
- **Rollbacks ignoring data:** older application versions may not read newer schemas. Specify rollback limits and roll-forward plans.
- **Omitting approvals:** technical permissions get confused with decision authority. Separate actor and approver.
- **Outputs containing secrets:** operational evidence becomes a security exposure. Sanitize output before saving.
- **Outdated runbooks:** CLIs, resources, or owners changed. Attach versions, owners, and review dates.
- **Untested procedures:** guides look right on paper but fail under real conditions. Run tests or game days aligned with risk.

## 14. Evidence in Operational Readiness Review

ORR must verify that critical operations contain enough detail for operations teams to execute safely and confirm outcomes. Do not evaluate readiness merely by checking whether a runbook folder exists.

| Item | Evidence to Inspect | Readiness Question |
|---|---|---|
| Operation inventory | List of SOPs by service and risk level | Are routine and emergency operating tasks documented? |
| Command specification | Syntax, parameters, types, units, and defaults | Do responders know exactly which objects commands modify? |
| Preconditions | Context, identity, permissions, capacity, approvals | Are checks run before altering production? |
| Expected results | Outputs, exit codes, and target states | Are command success and operation success separated? |
| Verification | Postconditions, smoke tests, SLIs, and dashboards | Is there independent evidence confirming outcomes? |
| Safety | Dry-run, scope, blast radius, repeat safety | Are risks of targeting errors or duplicate side effects reduced? |
| Recovery | Rollback/recovery procedures and limits | Is it clear when rollback is unsafe? |
| Security | Secret handling, auditing, least privilege | Are outputs and execution privileges protected? |
| Ownership | Document owner, approver, on-call | Who maintains the SOP and who is accountable if it fails? |
| Validation | Test records, game days, version compatibility | Have commands and procedures been tested in a suitable environment? |

### Readiness Checklist

- [ ] Every critical operation states purpose, scope, and triggers.
- [ ] Cluster/account/region/namespace/resource names are clearly identified.
- [ ] Every parameter has type, unit, valid values, and default.
- [ ] Placeholders follow conventions and specify verification sources.
- [ ] Preconditions check context, identity, permissions, state, and capacity.
- [ ] Approvals and change/incident records are defined.
- [ ] Expected command results and operation outcomes are separated.
- [ ] Postconditions are verifiable via read-only commands or synthetic/business tests.
- [ ] Timeouts, exit codes, retries, and partial failures are documented.
- [ ] Repeat safety and idempotency are defined.
- [ ] Dry-run is used where supported and its limits are stated.
- [ ] Blast radius, stop conditions, and escalation paths are clear.
- [ ] Rollback/recovery includes compatibility conditions and data limits.
- [ ] Secrets and sensitive outputs are handled securely.
- [ ] SOPs have owners, versions, review dates, and test evidence.
- [ ] On-call staff have practiced critical operations or corresponding game days.

If an operation could cause data loss, widespread outage, or hard-to-reverse changes without preconditions, approvals, and a recovery plan, record it as a blocker or a risk requiring authorized sign-off before handover.

Describing commands and operations with explicit parameters and verification conditions reduces reliance on personal memory and prevents guesswork during incidents. When every step includes scope, preconditions, syntax, expected results, postconditions, stop conditions, and recovery, on-call staff can execute consistently and prove outcomes with data. Owner-maintained and tested SOPs serve as crucial evidence in ORR confirming the service is ready for production handover.
