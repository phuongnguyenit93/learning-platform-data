# Writing Preconditions, Required Access, and Impact Scope

A production operating procedure is only safe when the executor knows exactly when it may begin, what permissions are required, and how far its impact can reach. A runbook that lists commands to run without stating preconditions can cause an engineer to act on the wrong environment, cluster, or version. A step requiring overly broad administrative privileges can turn a minor operator mistake into a system-wide outage. An unbounded change can affect tenants, regions, or services outside the intended request.

Within **DevOps Reliability Operations – Operational Readiness**, teams must write preconditions, required access, and impact scope as explicit components of every operating procedure. On-call engineers must be able to determine whether a request meets the conditions, which identity is allowed to execute, which resources will change, who must approve, and when to stop. This information enables procedures to be reviewed, rehearsed, audited, and handed off across shifts.

## Three Questions to Answer Before Acting

Every procedure must clarify three categories of information:

1. **Preconditions:** What state, data, dependencies, timing, and evidence must exist before starting?
2. **Required access:** Which person or workload is permitted to perform which actions, on which resources, for what duration, and under which approval?
3. **Impact scope:** Which services, environments, regions, tenants, data, and users will the operation modify or potentially affect?

These three categories are interconnected. Preconditions determine whether the action is safe under current circumstances; access defines who is authorized to perform it; impact scope indicates the risk level and required approval level.

| Information Group | Minimum Content | Example |
|---|---|---|
| Preconditions | Trigger, current state, dependencies, backups, health, change window | Release approved, staging passed, latest backup verified |
| Required access | Principal, role, action, resource, environment, approval, expiry | Pipeline identity permitted to update deployment in `orders` namespace |
| Impact scope | Service, region, cluster, tenant, data, users, dependencies | One canary pool handling 5% of traffic in a single region |
| Guardrails | Limits on quantity, rate, duration, stop thresholds | Do not modify more than one availability zone at a time |
| Evidence | Before/after snapshots, logs, approvals, command output, validation | Change ID, artifact digest, rollout status, and SLI |

If a procedure cannot define its scope or lacks stop conditions, it must be supplemented before entering the production operations catalog.

## Writing Verifiable Preconditions

Preconditions must describe a verifiable state, not generic reminders like "ensure system is stable" or "check everything." Each condition should state the data to inspect, the verification source, the pass criteria, and the responsible owner.

### Trigger and Operation Goal

Describe the event that invokes the procedure:

- A release has passed gates and needs deployment.
- A node shows signs of failure and needs replacement.
- Replication lag exceeds the freshness objective.
- A credential is suspected of exposure and needs revocation.
- A database requires migration within a change window.
- An incident requires shifting traffic to a standby region.

Clearly state the goal and desired end state. For example, "replace failed node in the `orders-worker` pool to restore capacity" is more specific than "handle failed node." If multiple distinct goals exist, split them into separate procedures or explicitly define execution branches.

### Identifying Target and Environment

Before running commands, the executor must confirm:

- Environment: development, staging, production, or disaster recovery.
- Organization/account/project/subscription.
- Cluster, namespace, region, zone, or data center.
- Service, workload, database, queue, or resource ID.
- Affected tenants or user groups, if applicable.
- Current version and target version.
- Context/endpoint currently targeted by the CLI or tool.

Do not rely on a terminal title, browser tab, or prompt to infer the target. Use commands or UI views to verify context and compare against the change record. For high-risk operations, display the target in a confirmation step before execution.

Example with Kubernetes:

~~~bash
# Verify current context and namespace
kubectl config current-context
kubectl config view --minify -o jsonpath='{..namespace}'

# Inspect target workload before making changes
kubectl get deployment orders-api -n orders -o wide
kubectl get pods -n orders -l app=orders-api
~~~

The commands above are read-only. The runbook must state the expected context and namespace; if results do not match, stop and verify before running mutating commands.

### Checking Service and Dependency State

Preconditions may include:

- Current availability, error rate, latency, and SLO status.
- Remaining error budget and active open incidents.
- Capacity headroom, saturation, and queue backlog.
- Database health, replication state, and connection pools.
- Network, DNS, TLS, and dependency health.
- Backup/restore status and valid recovery point.
- Replica, quorum, or failover readiness.
- Other ongoing maintenance or changes.

Do not start a major change while the service has an unassessed active incident, unless the change itself is a mitigation approved by the Incident Commander. The runbook must explicitly specify this exception and who holds decision authority.

### Checking Artifacts, Configuration, and Input Data

For release or migration operations, verify:

- Approved artifact digest and release ID.
- Source commit, provenance, and scan evidence when required by policy.
- Config revision and secret references matching the environment.
- Schema version, migration state, and compatibility.
- Pre-change backup or snapshot if required.
- Input data validity in format, schema, encoding, and size limits.
- Files or manifests stored in a trusted source, not an unverified temporary directory.

If an operation relies on a resource list, confirm the count and scope of the list. A file accidentally containing a wildcard or overly broad selector can modify more objects than intended.

### Timing and Coordination Conditions

Explicitly state:

- Change window and timezone.
- Coordinator or Incident Commander.
- Owners of the service and dependencies.
- Approver before starting.
- Operational communication channels and how to summon support.
- Maximum duration and deadline of the operation.
- Times to avoid overlapping releases, batches, backups, or other maintenance.

Do not write "outside peak hours" without specifying exact hours based on actual traffic and timezone. If an operation may extend past the change window, define a safe stop point and an extension process.

## Classifying Mandatory and Recommended Conditions

Not all checks carry the same weight. A runbook should clearly mark:

- **MUST/PRECONDITION:** must be satisfied before starting; if not met, do not proceed.
- **SHOULD/RECOMMENDED:** should be satisfied; if not met, evaluate and record an exception.
- **INFORMATIONAL:** reference data to give the executor context.
- **STOP CONDITION:** condition requiring an immediate halt during execution.

Examples:

| Condition | Level | Action If Not Met |
|---|---|---|
| Change is approved and still valid | MUST | Do not start |
| Target environment/cluster is correct | MUST | Stop, verify context |
| Artifact digest matches release record | MUST | Reject deploy |
| SLI stable within observation window | MUST or SHOULD depending on change type | Stop or request exception review |
| Dependency dashboard and runbook available | MUST for operations impacting dependencies | Add evidence before proceeding |
| Observer monitoring during change window | MUST for high-risk operations | Postpone operation |
| Performance baseline available | SHOULD; MUST if changing capacity/performance | Note limitation or add measurement |

MUST/SHOULD levels must be determined based on risk and organizational policy. Do not mechanically mark everything as MUST, as that creates a rigid process easily bypassed. Conversely, conditions related to target, permissions, backups, integrity, or data safety usually must be clearly designated as mandatory.

## Defining Required Access Using Least Privilege

Describe permissions per action and resource rather than just naming a generic role like "admin" or "ops access." A procedure needing log read access may not need workload modification rights. A migration job may briefly require DDL rights while the runtime application does not.

For each identity, document:

- Principal: user, group, service account, workload identity, or pipeline identity.
- Purpose: task to perform.
- Actions: get/list/read/create/update/delete/execute/approve or platform-specific permissions.
- Resources: service, namespace, database, bucket, secret, cluster, or project.
- Environment: where the permission applies.
- Conditions: MFA, network, ticket, branch, artifact approval, or session policy.
- Duration: validity period, token TTL, or expiration timestamp.
- Approver/owner: grantor and accountable owner.
- Audit: where evidence is stored and how to query it.

### Separating Read, Mutating, and Approval Permissions

Permissions should typically be separated:

| Permission Type | Example | Controls |
|---|---|---|
| Read/observe | View health, logs, metrics, resource state | Can be granted persistently within scope |
| Execute | Run job, restart workload, scale service | Restrict commands/resources and audit |
| Modify | Update config, deploy, migrate, change network policy | Tied to change record and approval |
| Delete/destructive | Delete data, volumes, queues, accounts | Separate approval, target confirmation, and guardrails |
| Approve | Approve release, access, or change | Separated from executor when separation of duties is required |
| Admin/control plane | Modify IAM, cluster policies, keys, or audit logs | Granted only to dedicated owners, JIT, or break-glass |

Do not grant broader permissions simply because a tool is easier to configure that way. Determine the minimum actions, test the policy, and scope by namespace/project/resource. If the platform does not support sufficiently granular scoping, document the exception and compensating controls.

### Human Executor Access vs. Automation Access

An operation may be executed directly by an engineer or via a pipeline/automation. These two paths have different principals and permissions:

- An engineer has permission to request or approve a job.
- The pipeline identity has permission to execute changes on the target.
- The deployment controller has permission to update the workload.
- The runtime service account has permission to call dependencies while running.

Do not confuse the permissions of the person clicking a button with the actual permissions used by the automation. The runbook must state which identity executes the change and where to inspect audit logs. Pipelines should only receive production permissions when jobs are triggered from trusted sources and satisfy policy.

### JIT and Break-Glass

For sensitive permissions, prefer task-based Just-in-Time (JIT) access:

1. The executor requests access, specifying target, action, reason, and duration.
2. The system verifies identity, MFA, and access conditions.
3. The owner or approver approves.
4. Time-bound role/credentials are issued.
5. Actions are linked to a change or incident ID and audited.
6. Permissions expire or are revoked upon completion.

Break-glass is reserved only for severe incidents when normal flows cannot respond in time. The runbook must specify who may use it, how to retrieve credentials, how alerts trigger, how actions are bounded, and post-use auditing. Do not use break-glass as a routine way to bypass approvals.

## Defining Impact Scope Before Execution

Impact scope describes everything that can change or be affected, including indirect impacts through dependencies. Scope must be concrete and verifiable against the actual target.

### Scope Dimensions

| Dimension | Must Specify |
|---|---|
| Service | Service, component, API, worker, or job |
| Environment | Dev, staging, production, DR |
| Infrastructure | Account/project, cluster, namespace, node pool |
| Geography | Region, zone, data center, or site |
| Data | Database, schema, table, partition, bucket, queue |
| Users | Tenant, customer group, channel, or traffic percentage |
| Dependencies | Database, cache, identity, payment provider, DNS, broker |
| Timing | Start time, expected duration, degraded window |
| Actions | Read, write, restart, scale, deploy, migrate, delete |

State both direct and indirect scope. For example, restarting a worker pool may not alter the database directly, but it can increase queue backlog and delay order processing. Changing DNS can affect multiple services sharing a record. Rotating a secret can disrupt all workloads that have not yet updated.

### Blast Radius

Blast radius is the maximum scope affected if an operation or change fails. It can be bounded using:

- Canary or a small group of instances.
- One namespace, cluster, zone, or region before expanding.
- A selected tenant or user group.
- Batch size and concurrency limits.
- Rate limits or quotas for automation.
- Credential lifetimes and token scopes.
- Feature flags or traffic percentages.
- Resource and permission isolation per environment.

The runbook must specify initial limits and expansion criteria. For example, shift only 5% of traffic to the new version during canary; expand only if error rate, latency, and business completion stay within thresholds. If not met, halt rollout and roll back per procedure.

### Impact Level Classification

A simple classification:

| Level | Illustrative Scope | Suggested Controls |
|---|---|---|
| Low | Single instance receiving no traffic or test environment | Owner executes, post-change verification |
| Medium | Single service/namespace or small user group | Change record, peer review, and monitoring |
| High | Single region, production database, or critical business flow | Explicit approval, active observer, rollback plan, and stop criteria |
| Critical | Multiple regions, unrecoverable data, IAM/control plane, or actions risking widespread outage | Incident/change command, separation of duties, independent verification, and recovery plan |

Actual classification must be based on business impact, recoverability, data sensitivity, and dependencies. An operation affecting only one database may still be Critical if it is the sole data source for the entire service.

## Guardrails, Limits, and Stop Conditions

Preconditions only validate the starting point. During execution, state can change. Therefore, every procedure needs guardrails and stop conditions.

Guardrails may include:

- Maximum instances or resources per batch.
- Maximum traffic percentage at each stage.
- Maximum concurrency or request rate.
- Timeout and deadline per step.
- Thresholds for latency, error rate, queue age, or SLO burn rate.
- Thresholds for replication lag and RPO.
- Minimum free capacity.
- Maximum retry attempts.
- Credential duration and change window.
- Condition prohibiting concurrent execution of another change.

Stop conditions must be written in observable terms:

- Error rate rises above threshold within the specified window.
- p95/p99 latency exceeds SLO or approved baseline.
- Business completion drops beyond limits.
- Database replication lag exceeds RPO/freshness objective.
- Queue oldest message age rises continuously or approaches retention limit.
- Health checks/readiness fail after waiting period.
- Target or artifact digest does not match change record.
- A new incident occurs or contact is lost with the accountable owner.
- Execution exceeds the change window or results cannot be verified.

When a stop condition occurs, the runbook must state the action: stop the batch, halt rollout, lock dispatch, shift traffic back to the stable version, preserve data for investigation, or summon the Incident Commander. Do not leave on-call engineers guessing whether to continue.

## Defining Sequence, Dependencies, and Points of No Return

An operation may consist of multiple interdependent steps. The runbook must document ordering and step transition conditions:

~~~mermaid
flowchart TD
    A[Check preconditions] --> B{All mandatory conditions met?}
    B -- No --> X[Stop and notify owner]
    B -- Yes --> C[Verify access and target]
    C --> D{Correct principal and scope?}
    D -- No --> X
    D -- Yes --> E[Execute first batch]
    E --> F[Observe SLI and health]
    F --> G{Guardrails satisfied?}
    G -- No --> H[Stop / rollback / incident]
    G -- Yes --> I[Evaluate expansion]
    I --> J[Complete and record evidence]
~~~

For each step, state:

- Required inputs and generated outputs.
- Components that must complete beforehand.
- Wait times and timeouts.
- How to verify results.
- Whether retries are allowed.
- Impact if the step fails partway through.
- How to resume, roll back, or recover.

### Points of No Return

Some operations cannot be simply rolled back:

- Deleting data or overwriting snapshots.
- Database migrations dropping columns or changing semantics.
- Sending payments, emails, webhooks, or events to external systems.
- Rotating keys in a way that invalidates old credentials.
- Transferring ownership or deleting shared resources.
- Changing data formats such that older application versions cannot read them.

Clearly mark irreversible steps, requiring independent confirmation, backup/restore, or a compensation plan before execution. Do not write "roll back on error" without proving that data and dependencies can return to their prior state.

## Reusable Procedure Specification Template

An SOP/runbook should have a standardized header so responders immediately know whether they may start.

~~~yaml
procedure:
  id: PROC-ORDERS-DEPLOY-01
  name: Deploy orders-api canary
  owner: orders-service
  purpose: Deploy approved image to a limited production pool

trigger:
  - Release approved for production

preconditions:
  required:
    - change_record: approved
    - artifact_digest: matches_release_record
    - staging_smoke_test: passed
    - production_sli: within_guardrails
    - active_incident: none_or_explicitly_approved
  recommended:
    - dependency_dashboard: available
    - rollback_artifact: verified

access:
  executor: orders-deploy-pipeline
  actions:
    - update_deployment
    - read_rollout_status
  resources:
    - cluster: prod-ap-southeast-1
      namespace: orders
      workload: orders-api
  approval: release-approval
  credential_ttl: 30m

impact:
  environment: production
  region: ap-southeast-1
  initial_traffic_percent: 5
  max_unavailable: 1
  dependencies:
    - orders-database
    - payment-provider

guardrails:
  error_rate_max: 0.01
  p95_latency_max_ms: 800
  observation_window: 10m

stop_conditions:
  - error_rate_above_guardrail
  - p95_latency_above_guardrail
  - artifact_or_target_mismatch

evidence:
  - change_id
  - deployed_digest
  - rollout_status
  - sli_before_and_after
  - executor_and_approver
~~~

This is an illustrative structure, not a universal schema for all tools. Numeric fields need explicit units; action and resource names must match the actual platform. The `initial_traffic_percent` field is in percent; avoid unitless numbers in production schemas if they could cause confusion.

## Example: Writing Conditions and Access for a Database Migration

Suppose the order service needs to add a column and index to support a new query. The migration uses an expand-and-contract approach so old and new application versions can operate concurrently during rollout.

### Preconditions

- Change record includes a migration plan and owner approval.
- Migration artifact/version is reviewed and checksum verified.
- Latest backup is readable; restore test is current per policy.
- Database replication and storage health meet requirements.
- No other migration is running on the same database/schema.
- Baselines exist for query latency, lock wait, replication lag, and connection count.
- Running application version is compatible with the post-expand schema.
- Change window is long enough and DBA/platform owner is monitoring.

### Required Access

- Dedicated migration identity with only necessary DDL permissions on the `orders` schema.
- Read permission for migration metadata and status.
- Do not use `orders-api` runtime credentials.
- Execution permissions granted for the change window and revoked upon completion.
- Migration approver separated from executor where policy requires.

### Scope and Guardrails

- Only the production database of the `orders` service in the specified region.
- Do not modify schemas of `payments` or other services.
- Create index using online/concurrently strategy if supported by the engine and tested.
- Stop if lock wait, replication lag, or query latency exceeds thresholds.
- Do not run the contract step dropping the old column in the same deployment before confirming all consumers have stopped using it.

### Post-Operation Verification

- Migration version is recorded accurately.
- Schema, indexes, and constraints are in expected state.
- Query plans and latency do not degrade beyond limits.
- Replication lag returns to target.
- Both old and new applications read/write successfully during the compatibility phase.
- No transactions or jobs are stuck due to the migration.
- Audit logs record principal, timestamp, schema, and change ID.

If a migration fails after altering the schema, do not blindly re-run it. Determine whether the migration is idempotent, check transaction state, locks, and how far data changed. For irreversible changes, a roll-forward fix or an approved restore plan may be required.

## Example: Bounding Scope When Handling a Failed Node

A node in a worker pool shows high disk I/O and repeatedly fails health checks. The goal is to replace the node without disrupting order processing.

Preconditions:

- Identify node ID, pool, zone, and running workloads.
- Confirm the worker pool retains sufficient capacity when removing the node from service.
- Queue backlog and oldest message age are within limits.
- Remaining workers are healthy and able to absorb load.
- No other deployment or maintenance is occurring on the same pool.
- Workloads can be drained without losing unacknowledged messages.

Required access:

- SRE has read permissions for nodes, pods, events, and queue metrics.
- Automation identity is allowed to cordon/drain only the target node pool.
- Delete/recreate node permissions granted only to approved automation or JIT-authorized staff.
- Cluster-wide admin permissions are not needed if the operation targets only the specified node pool.

Impact scope:

- One node in the `orders-worker` pool, one zone.
- Pods on the node will be rescheduled.
- Queue depth may rise during drain.
- No direct impact on the database or payment provider.

Guardrails and stop conditions:

- Do not drain if post-drain capacity headroom falls below threshold.
- Do not force-delete pods processing uncheckpointed messages.
- Stop if queue age rises rapidly or healthy worker count drops below minimum.
- Proceed to the next node only after the prior node is healthy and backlog stabilizes.

After replacing the node, verify worker registration, queue consumption, retry rate, duplicate handling, and business completion. Do not check only whether the new node is Ready.

## Managing Exceptions and Unplanned Changes

In practice, a condition may fail while the operation remains necessary to restore service. An exception must include:

- The unmet condition and evidence.
- Impact of proceeding versus delaying.
- Exception scope and expiration.
- Compensating controls, additional guardrails, and stop plan.
- Authorized risk acceptor.
- Incident/change reference.
- Observer and criteria for ending the exception.

Do not allow executors to bypass mandatory preconditions without an owner/Incident Commander decision. If system state changes while awaiting approval, re-evaluate conditions before continuing.

For emergency changes, some approval steps may be shortened per incident policy, but identity, scope, rationale, auditing, and post-action review must be preserved. Explicitly record which steps were executed first and which must be completed once the service stabilizes.

## Preserving Execution Evidence

Every procedure execution should generate a traceable record:

- Procedure ID and version.
- Change/incident ID.
- Requester, approver, and executing principal.
- Target context prior to changes.
- Preconditions and verification results.
- Granted permissions, start/end timestamps, and revocation method.
- Planned scope versus actual scope.
- Relevant artifact/config/data versions.
- Step timestamps and critical command/tool outputs.
- Guardrails, stop conditions, or exceptions encountered.
- Before/after validation results.
- Decision to complete, roll back, or escalate to incident.

Do not store passwords, tokens, private keys, or sensitive data in evidence. Logs must suffice for auditing while complying with data protection and retention policies.

## Testing Procedures Before Production Handover

An SOP must be tested for both success paths and failure branches:

| Scenario | What to Verify |
|---|---|
| Wrong target context | Procedure halts before mutating commands |
| Missing approval | Protected step cannot be executed |
| Principal has broader permissions than expected | Policy review catches or limits actions |
| Credential expires mid-execution | Procedure stops safely without leaving an unclear partial state |
| Artifact digest mismatch | Deployment is rejected |
| SLI exceeds stop threshold | Rollout/batch halts as instructed |
| Dependency has an active incident | Clear branch to delay or decide on an exception |
| Step fails after writing data | Retry, compensation, or recovery path is defined |
| Actual scope wider than planned | Guardrail prevents expansion and raises an alert |
| Approver unavailable | Procedure has escalation or safe delay |
| Change window ends | Stops at a safe checkpoint or hands off ownership |
| Automation retry | Does not create duplicate side effects |

Rehearsals should use equivalent test targets and data, test permissions using actual principals, and verify mutating commands execute only within intended scope. For destructive or irreversible operations, use dry-run, sandbox, or isolated copies first.

## Evidence Required in Operational Readiness Review

Reviewers should verify:

- SOP/runbook states purpose, trigger, and desired end state.
- Preconditions distinguish MUST, SHOULD, informational, and stop conditions.
- Methods to verify environment, target, artifact, config, and dependencies are explicitly documented.
- Required access specifies principal, action, resource, environment, approval, and expiry.
- Human operator permissions and automation permissions are distinguished.
- JIT/break-glass specifies usage conditions, auditing, and post-use review.
- Impact scope covers service, region, tenant, data, dependencies, and users.
- Blast radius, batch size, concurrency, traffic percentage, and duration are bounded.
- Guardrails and stop criteria include metrics, thresholds, windows, and next actions.
- Dependencies and execution order are described; checkpoints and points of no return are marked.
- Rollback, compensation, or recovery paths match the change type.
- Exceptions include approver, duration, compensating controls, and evidence.
- Rehearsal results cover wrong target, missing access, mid-flight failures, and stop conditions.
- Execution evidence is traceable without exposing secrets.
- Owner, reviewer, and procedure review schedule are defined.

If on-call engineers cannot confirm which target they are acting on, do not know which principal automation uses, or cannot determine the blast radius on failure, the procedure is not safe enough for handover. ORR must document gaps, impact, and conditions that must be resolved before production readiness is accepted.

## Common Mistakes

- **Vague preconditions:** "check system health" without metrics, sources, and thresholds.
- **Unverified target:** commands run against the wrong context or namespace.
- **Describing permissions by job title:** unclear which principal has which actions on which resources.
- **Using shared admin accounts:** audit loses individual attribution and blast radius is too large.
- **Ignoring automation permissions:** the human clicking the button has low privilege while the pipeline holds system-wide admin rights.
- **Omitting dependencies:** modifying one component causes cascading failures.
- **Scope describes only direct resources:** ignores tenants, traffic, data, and downstream impact.
- **Missing stop conditions:** responders keep going even when SLIs or capacity exceed limits.
- **Unrealistic rollbacks:** writing "revert" even though data or schema changed irreversibly.
- **Unbounded exceptions:** temporary permissions or waivers become permanent.
- **Not saving evidence:** impossible to tell who did what, on which target, and with what outcome.
- **Not testing negative paths:** rehearsing only the happy path while ignoring missing permissions or wrong targets.

## Maintaining and Improving Procedures After Go-Live

The service owner is accountable for the goal and impact of operations; the procedure owner maintains preconditions, permissions, scope, and runbooks; the IAM/security team validates policies, JIT, and auditing; platform/database/network owners validate dependencies and guardrails; SRE/operations coordinate drills, track execution, and collect responder feedback.

Review procedures when architecture changes, regions or tenants are added, principals change, pipelines change, SLOs change, database schemas change, dependencies change, or blast radius limits adjust. After every execution and incident, compare planned scope with actual scope, evaluate which preconditions missed risks, which permissions were overly broad, and whether stop conditions triggered on time.

Periodically re-test rejection branches: wrong target, missing approval, expired credentials, exceeded guardrails, and lost dependencies. Update the SOP version, record owners/reviewers, and preserve change history. A procedure should only be deemed ready when a qualified on-call engineer can read it, verify conditions, understand permissions and scope, execute within guardrails, and know how to stop or recover.

Writing preconditions, required access, and impact scope turns a command list into a controllable procedure. When preconditions are verifiable, permissions map to specific principals and resources, blast radius is bounded, stop conditions are clear, and evidence is preserved, the organization has a solid basis to evaluate operational readiness in ORR.
