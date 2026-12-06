# Designing Post-Deployment (Day-2) Operations Based on User Needs

## Objectives and Context

In the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module, we design the **Internal Developer Platform (IDP)** as **an internal product**: developers self-create services, provision resources, and deploy through standardized paths, supported by a service catalog, templates, self-service APIs, policy guardrails, and operational tools. A platform that only helps create a repository and run the initial deployment only solves **day-0/day-1**. Once a service has live traffic, data, dependencies, and on-call engineers, post-deployment operational needs prove whether the IDP truly reduces manual dependencies.

**Day-2 operations** are the activities for maintaining, adjusting, verifying, recovering, and retiring a running service: observing state, changing resources, tuning configuration, rolling back releases, rotating secrets, backing up/restoring, controlling costs, and decommissioning. These tasks need to be designed as **self-service actions with explicit contracts** rather than a collection of buttons that run arbitrary administrative commands.

After this lesson, you will be able to:

1. Survey the day-2 **jobs-to-be-done** of developers, service owners, on-call responders, and stakeholders.
2. Design an **action catalog** classifying read-only operations, scoped changes, high-impact actions, and destructive operations.
3. Build a **self-service operation contract** with preconditions, inputs, permissions, impact, execution, verification, and recovery.
4. Design asynchronous APIs, idempotency, concurrency control, preview/dry-run, auditing, approvals, and policy enforcement.
5. Distinguish between **scale, restart, rollout, rollback, config change, secret rotation, backup/restore, and decommission**.
6. Keep the **catalog and telemetry** linked across developer intent, resources, deployments, and actual operations.
7. Measure effectiveness by **user outcomes achieved**, not just button clicks or successful API requests.

**Running scenario:** The **team-inventory** team created **inventory-api** using the HTTP API golden path across dev, staging, and production. When traffic grows, a release introduces errors, or credentials need rotation, the IDP must help them pick the right action, understand the impact, execute within their authority, track progress, and verify that the service is healthy without requesting infrastructure admin privileges.

## 1. Self-Service Day-2 Is a Product Capability, Not Just a Command Runner UI

### 1.1. From Technical Operations to User Outcomes

A weak question: “Should we add a Restart pod button?”

A useful question: “When an application stops serving traffic properly, how does the on-call engineer **identify the cause and recover safely**; is a restart actually necessary?”

In the second question, restarting is just one means; the **outcome** is restoring availability and verifying health. A good interface can guide the user to the deployment timeline, logs, and dependency status before choosing a disruptive action.

Examples of real day-2 jobs:

- “Increase capacity when CPU saturates while staying within quota.”
- “Change a feature flag in staging before rolling it out to production.”
- “Revert to the previous release when errors spike, without corrupting data.”
- “Identify which release caused an SLO degradation.”
- “Rotate a secret/certificate without breaking active connections.”
- “Restore a test dataset after a mistaken operation, with a clear scope.”
- “Stop unused dev environments without deleting another team's resources.”

These needs tie together **context, action, risk, and verifiable outcomes**. The platform should name actions after what the user wants to accomplish, not after the underlying `kubectl` command or cloud API.

### 1.2. How Day-1 and Day-2 Differ

| Dimension | Day-0/Day-1 | Day-2 |
|---|---|---|
| Work | Initial creation and deployment | Adjustment, recovery, optimization, and retirement |
| Data | Usually no major business state yet | May hold real data and critical dependencies |
| Risk | Broken templates, provisioning failures | Traffic/data loss, cost spikes, unintended privilege escalation |
| Timing | Planned | Can be urgent during an incident |
| Controls | Schema, defaults, policy | Adds impact analysis, concurrency, approval, recovery |
| Success | First healthy deployment | Action-specific outcomes: effective scaling, healthy rollback, valid restore |
| Roles | Service creator | Developer, owner, on-call, approver, data owner |

**Self-service does not mean everyone can do everything.** A developer may be allowed to view production metrics without being able to restore a database. On-call engineers may perform rollbacks under policy and audit; destructive operations require appropriate confirmation and authorization steps.

### 1.3. Action Scope by Layer

- **Application operations:** change configuration, promote/redeploy, rollback, restart, adjust concurrency, and view logs.
- **Managed capability operations:** resize a database, take a backup, update quota, rotate credentials, tune a queue or cache.
- **Platform operations:** cluster/control-plane maintenance, controller upgrades, shared infrastructure updates.

The IDP should provide self-service for **tasks that have explicit contracts, permissions, guardrails, and verification capabilities**. Global infrastructure administration may require separate workflows and appear in the portal as informational status or support requests rather than granting broad admin rights to developers.

## 2. Surveying Needs and Building an Action Catalog

Before building dozens of buttons, the platform team must identify repetitive tasks, error-prone operations, and the tickets users currently have to file.

### 2.1. Jobs-to-be-Done by Persona

| User | Situation | Day-2 Job | Observable Outcome |
|---|---|---|---|
| Developer | API slows down after release | Find root cause and recover or adjust | Error rate/latency returns to target |
| Service owner | Expected traffic surge | Increase resources/replicas safely | Capacity takes effect; quota and cost are clear |
| On-call | Failed overnight deployment | Halt rollout, rollback, or run a runbook | Service recovers; audit and report recorded |
| Data owner | Needs data recovery | Select backup/PITR and restore scope | Data is consistent, properly authorized, verified |
| Security owner | Credential nearing expiration | Rotate secret/certificate | App uses new version; old version safely revoked |
| FinOps | Forgotten dev environments | Inspect usage and stop/delete the right resources | Cost reduced without losing dependencies |
| Platform team | Many tickets to change settings | Provide standardized action APIs with guardrails | Less repetitive toil and fewer config incidents |

Ask users what they were trying to achieve, whose approval they needed, which signals convinced them the operation succeeded, and what they were afraid of breaking. **Do not simply take a list of SRE commands and wrap them in portal forms.**

### 2.2. Risk Classification

| Action Category | Examples | Risk | Protection Pattern |
|---|---|---|---|
| **Observe** | View logs, metrics, diffs, quota, health | May expose sensitive data | Read permissions, data filtering, and appropriate audit |
| **Low-risk change** | Change dev replicas within quota, test feature flag | Performance or cost impact | Preview, validation, scoped permission |
| **Medium/high-impact change** | Production rollback, restart, resource changes | Disruption or side effects | Health checks, concurrency control, rollback, risk-based approval |
| **Sensitive capability** | Rotate secrets, change network, resize database | Affects permissions, data, and connectivity | Role separation, policy, runbook, testing |
| **Destructive/stateful** | Restore/delete environment, drop resources | Potential data or dependency loss | Backup, scope confirmation, approval, recovery, audit |

Risk depends on **action + resource + environment + criticality + data classification**. Restarting a stateless process in dev is very different from restarting a stateful consumer group in production.

### 2.3. Standard Action Definition Record

An action in the catalog should include:

- **actionId/version:** stable identifier and versioned contract.
- **User goal:** what problem it solves; when it should not be used.
- **Target:** service, environment, deployment, database, queue, or capability.
- **Eligibility:** supported workload/runtime/path types; required preconditions.
- **Parameters/defaults:** schema, valid values, preview of effective values.
- **Authorization:** permissions/owner, environment, risk level, approvals.
- **Safety:** impact analysis, concurrency, dry-run, recovery.
- **Execution:** adapter/orchestrator, timeout/retry/cancel semantics.
- **Verification:** signals confirming the outcome is achieved and failure paths.
- **Documentation:** guides, troubleshooting, runbook, and support owner.

For example, the portal displays **“Adjust service capacity”**, not **“kubectl scale”**. The backend can change runtimes while keeping the user contract stable.

~~~yaml
# Illustrative IDP contract, not a standard Kubernetes schema.
apiVersion: platform.example/v1
kind: OperationDefinition
metadata:
  id: service.adjust-capacity
  version: "1.0"
spec:
  displayName: "Adjust service capacity"
  targetKinds: ["http-service", "queue-worker"]
  supportedEnvironments: ["dev", "staging", "production"]
  inputSchemaRef: "/schemas/operations/adjust-capacity-v1"
  eligibility:
    requiresOwner: true
    requiresHealthyControlPlane: true
  safety:
    previewRequired: true
    optimisticConcurrency: true
    noBypassMandatoryPolicy: true
    rollbackMode: "reapply-previous-capacity"
  execution:
    asynchronous: true
    idempotencyRequired: true
    auditRequired: true
  successEvidence:
    - "effective-configuration-matches-request"
    - "runtime-reconciled"
    - "health-verified"
~~~

The contract must clearly explain semantics; for example, reverting to a previous capacity only restores the **configuration values**, and cannot undo every effect that occurred during the change window.

## 3. The Service Catalog Is the Right Starting Point for Operations

Developers typically know the **service name and environment**, not the specific namespace, cloud resource ID, or underlying dependencies. The catalog can map intent to resources via managed references.

| Metadata | Value for Day-2 |
|---|---|
| Service ID / owner | Determines permissions, on-call responder, contact |
| Golden path/workload type | Selects the right actions for API, worker, job, database |
| Environments/lifecycle | Prevents confusing dev with production |
| Resource references | Resolves the right deployment, secret, queue, database |
| Declared/effective config | Shows before/after state and detects drift |
| Release/deployment history | Traces artifact provenance and rollback options |
| Dependencies/data classification | Assesses blast radius and risk |
| Dashboards, alerts, logs, runbooks | Supports investigation and outcome verification |
| Support boundary | Who handles application vs. capability issues |
| Path/API versions | Whether the action is still supported |

**Catalogs can be stale.** Before execution, the platform must verify the real resource from an authoritative adapter and validate its binding to the service, owner, and environment. Never allow a display-name input to mistakenly target a production resource in a multi-tenant cluster.

~~~mermaid
flowchart TD
    Dev["Developer selects service + intent"] --> Catalog["Catalog owner/env/resource refs"]
    Catalog --> Resolve["Resolve target from authoritative source"]
    Resolve --> Policy["Check permissions, policy, version, and state"]
    Policy --> Preview["Preview diff, impact, preconditions"]
    Preview --> Approval["Confirmation / approval by risk level"]
    Approval --> Exec["Durable execution workflow"]
    Exec --> Verify["Verify outcome in runtime"]
    Verify --> Audit["History, audit, telemetry, support"]
~~~

For example, `team-inventory` may view production logs while only having permission to modify resources in dev; on-call engineers may have permission to roll back production through an audited workflow. **Read access to the catalog does not imply permission to operate on every listed resource.**

## 4. Operation Contract: From Intent to Evidenced Outcome

A self-service operation needs at least seven parts:

1. **Intent/target:** what to change on which service, environment, and resource.
2. **Eligibility:** whether the path/runtime supports it, resource exists, and owner/quota/policy are valid.
3. **Preview:** desired/effective diff, impact, estimated cost if applicable, rollback/recovery.
4. **Authorization/approval:** permissions, confirmer, risk-based approvals.
5. **Execution:** operation ID, state, idempotency, timeout, retry, cancel.
6. **Verification:** desired state reconciled, health/smoke/SLI checks, and action-specific conditions.
7. **Aftercare:** history, logs, deploy events, how to revert, and support owner if it fails.

**An HTTP 200/202 response after submitting a command does not prove the outcome succeeded.** The system must verify the actual state at the provider/runtime according to the contract.

### 4.1. Production Preview

~~~text
Service: inventory-api / production
Action: adjust-capacity
Before: minReplicas=3, maxReplicas=6
Requested: minReplicas=4, maxReplicas=8

Checks:
  owner/permission: PASS
  quota: PASS
  supported profile: PASS
  conflicting operation: NONE
  target resource revision: rv-981

Potential effects:
  - More replicas may increase cost.
  - Cluster capacity may prevent immediate reconciliation.
  - Database bottleneck would not be solved by scaling pods.

Recovery:
  - Previous min/max may be reapplied if still permitted.
  - External side effects are not automatically reversible.
~~~

Numbers are illustrative only. **A preview is not a guarantee of cost or availability.** Between preview and submission, quota or target state can change; the platform must re-evaluate policies and state before execution.

### 4.2. Preview and Apply APIs

~~~http
POST /platform/v1/services/inventory-api/operations/preview
Content-Type: application/json

{
  "actionId": "service.adjust-capacity",
  "environment": "production",
  "parameters": {"minReplicas": 4, "maxReplicas": 8}
}

HTTP/1.1 200 OK
Content-Type: application/json

{
  "previewId": "prev-604",
  "targetResourceVersion": "rv-981",
  "expiresAt": "2027-01-15T10:15:00Z",
  "validation": "PASS",
  "requiredApproval": false,
  "effectiveDiff": {
    "minReplicas": {"from": 3, "to": 4},
    "maxReplicas": {"from": 6, "to": 8}
  }
}
~~~

This API is **hypothetical for an IDP**, not a standard Kubernetes or Backstage endpoint. A preview must be bound to the actor, target, action/version, input, and expiration time; a predictable ID must never act as authorization to modify an arbitrary resource.

~~~http
POST /platform/v1/services/inventory-api/operations
Idempotency-Key: inventory-prod-capacity-req-846
If-Match: "rv-981"
Content-Type: application/json

{
  "previewId": "prev-604",
  "actionId": "service.adjust-capacity",
  "environment": "production",
  "parameters": {"minReplicas": 4, "maxReplicas": 8},
  "reason": "Prepare for seasonal traffic"
}

HTTP/1.1 202 Accepted
Location: /platform/v1/operations/op-846
Content-Type: application/json

{
  "operationId": "op-846",
  "state": "ACCEPTED",
  "statusUrl": "/platform/v1/operations/op-846"
}
~~~

**202 Accepted means the request was received, not completed.** If the client times out, it uses the same idempotency key to query or resubmit per contract, avoiding unintended duplicate operations.

### 4.3. Asynchronous State Machine

~~~mermaid
stateDiagram-v2
    [*] --> RECEIVED
    RECEIVED --> VALIDATING
    VALIDATING --> REJECTED: Invalid input/policy
    VALIDATING --> AWAITING_APPROVAL: Approval required
    VALIDATING --> QUEUED: Eligible
    AWAITING_APPROVAL --> QUEUED: Approved
    AWAITING_APPROVAL --> REJECTED: Rejected/expired
    QUEUED --> RUNNING: Worker acquires lease
    RUNNING --> VERIFYING: Adapter applied changes
    RUNNING --> REMEDIATION_REQUIRED: Partial failure
    VERIFYING --> SUCCEEDED: Outcome verified
    VERIFYING --> REMEDIATION_REQUIRED: DoD not met
    REMEDIATION_REQUIRED --> ROLLING_BACK: Safe rollback available
    REMEDIATION_REQUIRED --> MANUAL_INTERVENTION: Accountable handling needed
    ROLLING_BACK --> ROLLED_BACK: Verified
    ROLLING_BACK --> MANUAL_INTERVENTION: Cannot recover sufficiently
    SUCCEEDED --> [*]
    REJECTED --> [*]
    ROLLED_BACK --> [*]
    MANUAL_INTERVENTION --> [*]
~~~

Operation cancellation should only be supported at points where it can **stop safely**. An operation that has already restored half the data or revoked an old credential cannot be “cancelled” simply by changing a UI state.

### 4.4. Durable Post-Operation Evidence

An operation snapshot should record:

- Action ID/version and normalized input (without plaintext secrets).
- Actor/owner, environment, resource ID, target revision.
- Preview and approval/policy decisions.
- Idempotency key within the appropriate scope, correlation ID.
- Before/after desired state, step-by-step results, telemetry, errors, and owner.
- Timestamps/transitions, retry count, and recovery status.

History should be queryable via portal/API/CLI to support incident review, auditing, and determining whether an operation actually achieved its outcome.

## 5. Orchestration Architecture and Execution Reliability

~~~mermaid
flowchart TD
    Portal["Portal / CLI / Automation"] --> API["Day-2 Operations API"]
    API --> Catalog["Catalog + Resource Resolver"]
    API --> Auth["Identity + Policy + Quota"]
    API --> Preview["Impact, preview, concurrency checks"]
    Preview --> Approval["Approval + Change Policy"]
    Approval --> Engine["Durable Workflow Engine"]
    Engine --> Adapter["Typed Action Adapters"]
    Adapter --> Runtime["Container/serverless runtime"]
    Adapter --> Managed["Managed DB / Queue / Storage"]
    Adapter --> Delivery["Delivery / Feature flags"]
    Engine --> Verify["Runtime/data verification"]
    Verify --> History["Operation history + audit"]
    Verify --> Obs["Telemetry + deployment events"]
    History --> API
    Obs --> Catalog
~~~

The **Operations API** handles schema, permissions, request scope, idempotency, and consistent responses. The **Resource resolver** maps service/environment to authoritative resources. The **Workflow engine** keeps progress durable across restarts, retries/cancellations, and recovery. **Adapters** interact with providers using typed inputs and scoped permissions. **Verification** confirms the final outcome, not just command submission.

### 5.1. Preventing “Confused Deputy” and Overly Broad Permissions

The orchestration backend may hold powerful credentials to call providers. If the API accepts an arbitrary resource ID and command and executes them with a shared admin credential, users could trick the backend into acting beyond their permissions.

To protect against this:

- Authenticate the actor and check permissions on the **resolved target**, not only on the service name.
- Allow specific actions/parameters via an allowlist schema; do not expose remote shells or arbitrary scripts through general-purpose APIs.
- Scope adapter permissions by capability/environment/resource whenever feasible.
- Bind approvals to the specific intent and target; re-evaluate before execution.
- Record audits tied to the originating actor and owner; do not hide behind a robot identity.
- Use scoped, short-lived credentials for sensitive workflows.

### 5.2. Partial Failure and Compensation Workflows

Credential rotation is an example spanning multiple systems:

~~~text
rotate_credential:
  1. Create new credential with limited scope.
  2. Publish new version to approved secret store.
  3. Roll workloads to consume new reference.
  4. Verify application connectivity and authorization.
  5. Revoke old credential after approved overlap.
  6. Audit completion and notify owner.

on_failure:
  - Do not revoke old credential prematurely.
  - Keep operation as REMEDIATION_REQUIRED if partially applied.
  - Show safe next action, evidence and responsible owner.
  - Never print credentials in logs or history.
~~~

Never assume atomic transactions across a secret store, runtime, and downstream provider. **Compensation** does not mean rolling back every side effect; define which actions are recoverable and when accountable human intervention is required.

### 5.3. Concurrency Control and Real State

Two people might simultaneously request scaling up replicas and rolling back. You need an **action compatibility policy**:

- Optimistic concurrency via resource revision/ETag and re-checking right before apply.
- Leases/locks per service-environment or resource for incompatible operations.
- Scoped idempotency keys with payload consistency; the same key with a different payload must return a conflict.
- Operation deadlines and retry/backoff conditions; never blindly retry non-idempotent tasks.
- Drift detection between desired state and actual state after execution.
- Durably persisted action history for recovery if a worker crashes.

If the resource version changed between preview and apply, return **STALE_PREVIEW/CONFLICT** and require reviewing the impact again instead of silently applying an old plan to a new version.

## 6. Scale, Restart, Rollout, and Rollback: Different Outcomes

### 6.1. Scale Has Multiple Semantics

**Horizontal scaling** changes replica counts or consumer concurrency; **vertical scaling** changes CPU/memory/profiles and may require recreating the runtime. An **autoscaling policy change** alters min/max bounds or targets, which does not mean immediate scaling. On stateful workloads, scaling can also affect partitions and state migration.

| Action | Preconditions | Post-Execution DoD | Consequences to Warn About |
|---|---|---|---|
| Increase API min/max replicas | Quota, cluster capacity, policy, and HPA contract | Effective config matches, workload healthy | Higher cost; DB bottleneck may remain unchanged |
| Increase worker concurrency | Idempotent handler, queue capacity, downstream limits | Queue lag/throughput improves without error spikes | Duplicate/retry storms, downstream overload |
| Increase batch resources | Quota and scheduler support | Next job uses new profile, output valid | Scheduling delays and cost |
| Scale stateful stream | Tested checkpoint/rebalance strategy | Lag, state/recovery, and health pass | Resharding, recovery time, data semantics |

**Do not use one generic scale script for every workload.** The user goal sounds like “increase throughput,” but the contracts for HTTP APIs, workers, batch jobs, and streams differ.

### 6.2. Restart Is Just a Tool, Not a Universal Fix

Before restarting, the interface should show:

- Current release/deployment state, logs, events, and recent errors.
- Scope: single instance, deployment, or entire worker group.
- Remaining healthy replica count and disruption-reduction strategy.
- Drain/graceful shutdown capability, in-flight work, and retained state.
- Policy rules on permissions, frequency, and impact level.
- Post-restart health criteria, wait duration, and runbook if recovery fails.

Restarting does not fix code bugs, invalid secrets, or broken dependencies. If all pods are in a liveness restart loop, triggering mass restarts can make the problem worse.

### 6.3. Rollout, Rollback, Restore, Restart, and Abort

| Action | Meaning | Mandatory Checks |
|---|---|---|
| **Rollout** | Deliver a specific artifact/config to an environment | Gates, permissions, compatibility, readiness/SLI |
| **Rollback release** | Revert to a previous artifact/config | Artifact available; data/schema compatible |
| **Restore data** | Recover state/data from backup/PITR | RPO/RTO, consistency, permissions, and impact |
| **Restart** | Restart the same version per runtime semantics | Availability, drain, readiness |
| **Abort rollout** | Stop increasing traffic/rollout share of an active release | Controller support, traffic/state, and rollback plan |

**Rolling back a binary does not automatically roll back a database migration.** An older application version may not be able to read a newer schema. If an incompatible migration is detected, an authorized data-handling runbook and recovery plan are needed instead of advertising a “one-click” rollback.

### 6.4. A Verifiable Production Rollback Journey

Suppose `inventory-api` in production experiences an error spike after a new release.

1. The developer/on-call opens the service page and reviews the deployment timeline, dashboards, and release diff.
2. They select **Restore previous release**. The portal displays the old artifact/digest, environment, compatibility checks, and impact.
3. Preflight verifies on-call permissions, policy, artifact availability, rollout controller state, and database compatibility risks.
4. The request is confirmed/approved per policy, and an operation ID is generated.
5. The controller switches back to the valid artifact using the published strategy; history records the actor and reason.
6. The verifier checks rollout completion, readiness, smoke tests, error rate, and dependency signals over an evaluation window.
7. The catalog and telemetry clearly record the current release, incident link, and owner.
8. If verification fails, the operation enters **REMEDIATION_REQUIRED/MANUAL_INTERVENTION** with evidence and next steps; it is never marked green just because the image changed.

**Outcome:** the application recovers to an acceptable state, responders know which version is running, and an investigation trail exists. If the root cause lies in the database or a dependency, rollback may not help; the workflow must escalate to incident response rather than repeating rollbacks.

## 7. Configuration Changes, Feature Flags, and Secrets

### 7.1. Configuration Changes Are Versioned Changes

A day-2 configuration change operation should answer:

- Is the changed field **non-secret** or a **secret reference**?
- What are the allowed values, data type, and environment scope?
- Is a restart/rollout required, or does the application support hot reload?
- Could the configuration affect compatibility or data?
- Who is authorized to change production?
- Can users view diffs, audit history, and rollback options?
- Are tests/smoke checks required after changing the value?

Illustrative request example:

~~~yaml
# IDP Intent API, not a native resource.
action: application.update-configuration
target:
  service: inventory-api
  environment: staging
parameters:
  changes:
    - key: INVENTORY_SYNC_BATCH_SIZE
      value: 200
  rolloutPolicy: controlled
  requireSmokeTest: true
reason: "Reduce backlog during partner integration test"
~~~

Changing an environment variable from 100 to 200 can increase memory usage or transaction duration. The preview must show the current effective value, schema limits, and rollout scope; developers should not be able to submit arbitrary keys to alter platform-managed security configuration.

### 7.2. Feature Flags Have Distinct Semantics

Toggling a flag is not necessarily equivalent to a deployment. Some flags alter behavior immediately with targeting, kill switches, and auditing; others require cache refresh or propagation. They should have a dedicated action with:

- Flag owner, environment, targeted audience, and expiration.
- Version/expected current state to prevent overwriting concurrent changes.
- Percentage/user cohort affected when targeting is used.
- Critical guardrails and an emergency shutoff path.
- Effective state verification, not just a “config saved” event.

Do not use feature flags as a backdoor to enable a policy-violating feature or bypass approvals for sensitive data changes.

### 7.3. Secret Rotation Requires a Multi-Step Workflow

Security teams may require rotating secrets/certificates on a schedule, during an incident, or upon permission changes. A **Rotate credential** action must determine:

1. Which capability manages the secret and who owns consumers/downstream services.
2. Whether the new credential can coexist with the old version.
3. Whether workloads receive the new secret via reload, rollout, or connection pool refresh.
4. How to prove the application is successfully using the new credential.
5. When and under what conditions to revoke the old credential; how to alert if a consumer still uses the old one.
6. How to handle providers that do not allow dual credentials or safe rollback.

Never include plaintext secrets in operation history, logs, or preview pages. Only present **references, version metadata, status, and verification results** with appropriate access controls.

### 7.4. Permission Changes Are Not Just a Checkbox

Requesting additional permissions for a workload or developer is a high-risk action. It requires:

- Purpose and target resources to access.
- Principal, action/permission, scope, environment, and duration.
- Checks for separation of duties, least privilege, and policy compliance.
- Owner or approver per organizational rules.
- Audit tying together reason, approver, revocation date, and verification result.
- Re-verification/cleanup once the need expires.

For example, granting read access to a specific queue is different from assigning full cloud account administration. The API must allow **requesting a specific capability**, not accepting an arbitrary JSON policy string and applying it with an admin robot.

## 8. Databases and Stateful Resources Need Dedicated Recovery Contracts

### 8.1. Difference Between Backup and Restore

**Backup success** only proves a snapshot or copy was created and stored according to contract. **Restore success** requires verifying that data can be recovered, is consistent, is accessible under appropriate permissions, and meets business expectations.

| Action | Information User Must Select | Verification |
|---|---|---|
| On-demand backup | Resource ID, scope, retention/profile, purpose | Backup completes with ID and stored status |
| Verify backup | Backup ID, verification policy | Artifact exists; metadata and recoverability if tested |
| Restore to new environment | Backup/PITR, allowed target, sensitive data scope | New resource ready; data and permissions verified |
| In-place restore over existing environment | Which data is overwritten, downtime, approvals | Recovery plan, consistent data, clear impact |
| Resize/upgrade database | Storage, compute, engine version, maintenance window | Availability, query/connection/backup per DoD |
| Decommission database | Ownership, dependencies, retention, legal hold | No clients still need data; permissions and resources properly revoked |

Production restore is a **dangerous** operation; in many cases, restoring into an isolated environment for verification first, followed by a controlled cutover plan, is preferable to overwriting in place.

### 8.2. Mandatory Questions Before Restore

- Is the goal to restore the **entire database**, a schema, or a subset of data?
- What are the expected Recovery Point Objective (RPO) and Recovery Time Objective (RTO)?
- Does the backup/PITR match the timezone, point in time, encryption, and retention policy?
- Are there in-flight transactions or consumers still writing?
- Which clients are affected; must traffic be stopped or the system placed in maintenance mode?
- Could restored data overwrite valid changes that occurred after the restore point?
- Can validation be done via sample queries, checksums, reconciliation, or business checks?
- Whose approval is required and who is accountable for the data?

**There is no default “Undo Restore” operation.** The recovery plan must specify the restore target, write quiescence state, pre-operation snapshot, and who is authorized to decide.

### 8.3. Sample Restore Preview

~~~text
Action: database.restore-point-in-time
Target: inventory-db (production)
Restore point: 2027-01-15T08:30:00Z
Destination: new isolated recovery instance
Data classification: internal
Identity/access: restricted recovery team

Warnings:
  - Changes after selected restore point are not present in restored copy.
  - Recovery copy must not be publicly exposed.
  - Data verification and explicit cutover are separate operations.

Required:
  approval from data owner
  capacity/quota check
  backup availability and integrity evidence
  runbook + verification plan
  retention/deletion policy for recovery environment
~~~

Names and timestamps are illustrative. A preview must never claim a restore is feasible if the backup has not been verified; it should state the **confidence level of the evidence and steps requiring verification**.

## 9. Observation, Diagnostics, and Triage Must Also Be Self-Service

A developer does not always need to modify a resource to complete a day-2 job. Often the most valuable self-service capability is **finding the cause of an error**.

### 9.1. Navigating from Symptom to Evidence

A service page should answer:

- **What version is running?** Artifact digest, commit, deployment ID, and timestamp.
- **Is the service healthy?** Health, SLIs/SLOs, active alerts, dependencies.
- **What changed recently?** Deployments, config, flags, secrets/certificates, quota.
- **Where are the errors?** Logs, traces, metrics, and events with consistent service/env/version tags.
- **Who is responsible?** Owner, on-call, escalation, support boundary.
- **What can I do next?** Links to valid actions based on permissions and state.

~~~mermaid
flowchart TD
    Alert["Alert: inventory-api error rate increased"] --> Service["Open service in catalog"]
    Service --> Timeline["View release/config change timeline"]
    Timeline --> Evidence["Logs, traces, metrics, dependency status"]
    Evidence --> Decide{"Is cause linked to most recent change?"}
    Decide -- "Evidence exists" --> Recovery["Preview appropriate rollback/mitigation"]
    Decide -- "Unclear" --> Investigate["Runbook + investigate dependency/code"]
    Recovery --> Execute["Execute and monitor operation"]
    Execute --> Verify["SLI, health, smoke, business signal"]
    Investigate --> Verify
    Verify --> Post["Record incident notes and improve path"]
~~~

### 9.2. Avoiding Blind Interaction with Observability Systems

A link to a dashboard does not prove a user can investigate. When building day-2 actions, ensure:

- Logs/traces have accurate service/env/version metadata.
- Users have permission to view necessary signals without gaining access to sensitive data beyond their scope.
- Filtering by operation ID, deployment ID, and change timestamp is supported.
- Telemetry latency, sampling, and retention are clearly disclosed.
- Alerts have an owner and runbook rather than routing to an unowned channel.

For example, if tracing uses sampling, the absence of a trace for a single request does not prove instrumentation failed; users should cross-check metrics/logs and run controlled tests.

### 9.3. Incident Mode Differs from Routine Mode

During an incident, response time matters, but **that does not mean discarding policy**. You can design an incident mode that:

- Surfaces relevant runbooks, history, and recovery actions for the incident.
- Prioritizes pre-approved actions within on-call scope.
- Requires a reason/incident ID and high-fidelity auditing.
- Provides a **policy-backed** break-glass mechanism with narrow scope, short TTL, and post-use review.
- Avoids forcing responders recovering production to hunt for scattered admin commands.
- Links operations and decisions to the postmortem afterward per policy.

The platform team must distinguish **infrastructure failures** from **application business-logic bugs** so blame is not misassigned when a platform action cannot recover an application bug.

## 10. Authorization, Approvals, Break-Glass, and Impact Control

### 10.1. Authorization Is an Attribute of a Specific Action

A day-2 policy should evaluate:

~~~text
permit_operation = evaluate(
  actor_identity,
  team_membership,
  service_owner,
  action_id_and_version,
  resource_id_and_environment,
  resource_state,
  data_classification,
  request_parameters,
  approved_change_or_incident_context
)
~~~

This is pseudocode, not a vendor authorization formula. These inputs must be verified from authoritative systems; never trust an owner or role self-declared by the client.

**RBAC** assigns permission categories by role; **ABAC** evaluates attributes such as team, environment, data classification, and state. Both can be combined depending on architecture. Authorization checks must occur before issuing an action token/operation and be re-confirmed at critical steps to prevent actions from running after permissions change.

### 10.2. Risk-Based Approvals, Not Approval on Every Click

| Situation | Suggested Decision Pattern |
|---|---|
| View dev logs within permissions | No separate approval needed |
| Increase staging replicas within quota | Preview + self-confirmation, if policy allows |
| Production rollback during incident | On-call role, incident/audit; risk-based approval |
| Open public exposure for sensitive data | Security/data policy review; may be prohibited |
| Rotate production credential | Standardized scope and method, accountable confirmer |
| In-place restore over production database | Impact assessment, data owner, separation of duties |
| Delete resources containing data | Dependency/retention checks and formal approval |

Putting an approval queue in front of every minor task turns self-service into disguised ticketing. Conversely, removing all approvals from dangerous operations creates severe risk. Use **risk-based, policy-backed approvals** and explain the rationale clearly.

### 10.3. Break-Glass Must Have Boundaries

In emergencies, temporary privileges may be granted under organizational policy, but there should never be an indefinite “super-admin mode.”

Appropriate controls typically include: strong authentication, incident context, narrow action/resource scope, short TTL, logging/auditing, alerts to authoritative owners, and post-use review. If mandatory constraints prohibit bypassing a rule, break-glass **does not automatically legitimize a violation**.

### 10.4. Confirming Destructive Actions Properly

For delete/decommission actions, the UI must display **resource name + environment + data impact**, not just an “Are you sure?” popup. It may require typing the specific target identifier and showing dependencies and backup/retention status. Strong confirmation **never replaces backend authorization, policy, or retention controls**.

## 11. Verifiable User Experience and Operational Documentation

Good UX does not force developers to understand provider internals, yet it must be transparent about effectiveness and risk. At minimum, an action page needs:

- Action name and purpose; when to use and when not to use.
- Resolved target clearly showing service, environment, resource, and owner.
- Current effective configuration; new values and diff.
- Permissions, policies, approvals, and reasons if blocked.
- Impact estimates with appropriate confidence labels.
- Operation status with step details and links to logs/telemetry.
- DoD criteria and rollback/recovery options.
- History, owner notifications, and support channels.

### 11.1. Sample How-To Guide for an Action

~~~text
Scenario:
  I want to adjust the concurrency of notification-worker in staging.

Preconditions:
  I belong to the owning team and have staging operation permissions.
  The worker supports the published concurrency profile.
  I have access to view queue lag and downstream error metrics.

Steps:
  1. Open the service in the catalog and select the staging environment.
  2. Go to Operations -> Adjust worker concurrency.
  3. Review current state, select the new profile, inspect impact and quota.
  4. Confirm the request and save the operation ID.
  5. Monitor status until the runtime is reconciled.

Pass:
  Effective concurrency matches the request, worker is healthy,
  queue processing continues, and retries/DLQ stay within thresholds.

If it fails:
  Check the error code and operation steps;
  follow the recovery runbook or open a support request with the operation ID.
~~~

Real documentation must include **portal links and CLI/API invocations matching the real environment**, versions, permissions, and example outputs. Never promise that one command works identically if underlying runtimes differ.

### 11.2. Actionable Error Messages

“Operation failed” is not enough. For example:

~~~json
{
  "operationId": "op-846",
  "state": "REJECTED",
  "error": {
    "code": "RESOURCE_QUOTA_EXCEEDED",
    "resource": "inventory-api/production",
    "requested": {"maxReplicas": 8},
    "allowed": {"maxReplicas": 6},
    "resolution": "Choose a lower limit or request quota review",
    "documentationRef": "/docs/day2/capacity-and-quota"
  }
}
~~~

Error messages should use consistent codes across portal/CLI/API, avoid exposing internal stack traces or secrets, and point to remediation steps and support channels when needed. **Never provide a “Force” button to bypass quota or policy without a valid approval mechanism.**

## 12. Action Catalog Lifecycle, Versioning, and Compatibility

An action relies on continuously evolving capabilities: runtime adapters, API schemas, rollout controllers, secret stores, database providers, and policies. **Actions must have a support lifecycle**, just like a golden path.

### 12.1. Versioning Related Contracts

- **Action API contract:** inputs/outputs, error codes, statuses, and cancellation semantics.
- **Target capability/runtime:** which resource types and attributes are modified.
- **Policy baseline:** permission, quota, data, and environment requirements.
- **Workflow implementation:** steps, retries/compensation, and verification.
- **Documentation/runbook:** commands, UI, preconditions, and tested results.
- **Golden path version:** which workloads can use the action and with which profiles.

When upgrading an action from v1 to v2, determine whether older clients remain compatible. Changing timeout or rollback semantics is not just a UI label tweak; it can be a breaking change requiring contract versioning, changelogs, and migration paths.

### 12.2. Do Not Treat Every Popular Action as Supported

An action should only be labeled **Supported** when it has:

1. Clear target/runtime/environment scope.
2. Adequate input schema, authorization policies, and guardrails.
3. Positive/negative tests, partial-failure tests, and rollback/verification tests.
4. Code/adapter owner, on-call coverage, documentation, and support boundary.
5. Auditing, versioning/deprecation, and outcome tracking.

A prototype button that only works in staging can be marked **Preview**, and should not be promoted as a default production operation.

## 13. Case Study: Operating `inventory-api` from Symptom to Outcome

### 13.1. Scenario

`inventory-api` is an internal HTTP API created from a golden path, with a managed database, artifact registry, CI/CD, service catalog, and dashboards. In one week, three requests arrive:

- Monday: expected traffic growth requires adjusting capacity.
- Wednesday: a new release causes HTTP 5xx errors to spike.
- Friday: a downstream credential is about to expire.

All three appear on the same service page, yet **they must not use the same workflow**.

### 13.2. Day 1 — Adjusting Capacity

**Input:** `team-inventory` requests raising staging min replicas from 2 to 3 within quota. The API returns a preview with current/effective config and a cost warning.

**Flow:** permission check → quota → revision check → apply autoscaling policy → wait for reconciliation → verify ready replicas and CPU/latency signals.

**DoD:** effective min=3, workload healthy, error rate within runbook thresholds. If the runtime lacks capacity, the operation returns partial/failed with cause and next steps; it does not report success merely because the spec changed.

### 13.3. Day 2 — Recovering a Release

**Input:** on-call attaches an incident ID and requests rolling back to a previously healthy artifact.

**Flow:** select release → check compatibility and permissions → impact preview → execute controlled rollout → verify smoke/SLI checks → record deployment timeline and audit.

**DoD:** actual application state meets the defined target and the current release is traceable. If 5xx errors stay high due to a database dependency, do not automatically mark the incident resolved.

### 13.4. Day 3 — Rotating a Credential

**Input:** current credential reference, downstream target, rotation request within an allowed window.

**Flow:** policy/owner → create new credential → update secret reference → rollout/reload → verify connectivity → revoke old version after safe overlap → verify and audit.

**DoD:** the application connects using the new credential; the old credential is revoked per policy; no secrets are leaked in logs or history. If the mechanism does not support dual credentials, the procedure must include an approved maintenance/recovery plan.

### 13.5. A Unified History Page

~~~text
inventory-api / production / Operations

op-846  adjust-capacity   SUCCEEDED   owner=team-inventory
op-907  rollback-release  SUCCEEDED   incident=INC-321
op-935  rotate-credential REMEDIATION_REQUIRED

For each operation:
  intent, actor, approval, target revision, timestamps,
  effective state, verification result, audit and runbook links
~~~

**Value:** users see change history as a chain of intent and outcomes, not isolated commands. This also provides correlation data between configuration changes, releases, and incidents.

## 14. Testing Day-2 Actions: Beyond API Responses

An action must be verified **from request to real state** in a representative, accountable environment appropriate to its risk level.

### 14.1. Multi-Layer Test Suite

| Layer | Example Tests | Purpose |
|---|---|---|
| **Schema/contract** | Missing target, wrong input type, invalid version | Fail early and consistently |
| **Authorization** | Different team user, wrong environment, expired role | Prevent unauthorized impact |
| **Policy/approval** | Exceeding quota, missing approval, expired approval | Block at the point of execution |
| **Preview/concurrency** | Target revision changed between preview and apply | Avoid applying stale plans |
| **Idempotency** | Resubmit same key/payload; same key with different payload | Avoid duplicate actions |
| **Adapter integration** | Apply/reconcile on the exact target resource | Avoid touching wrong provider/target |
| **Runtime verification** | Readiness/metrics/restore validation | Confirm real user outcomes |
| **Partial failure** | Provider timeout, worker crash, mid-flight side effects | Safe recovery/compensation |
| **Cancellation** | Cancel before/after point of no return | Accurate state and semantics |
| **Audit/privacy** | Secrets masked, actor/resource logged accurately | Traceability without data leaks |
| **Support/UX** | Error messages and runbooks open cleanly | Users know the next action |

### 14.2. Key Negative Tests

Examples of scenarios that must produce no out-of-scope impact:

- A developer from another team requests restarting `inventory-api` in production → **FORBIDDEN**, no command sent to runtime.
- Target was recreated, preview holds an old revision → **CONFLICT** requiring a new preview.
- User increases replicas above quota → **REJECTED** with limit details and resolution path.
- Client sends the same idempotency key with a different payload → **IDEMPOTENCY_CONFLICT**.
- Secret rotation fails after creating the new secret but before workload reload → do not auto-revoke the old version if unsafe.
- Restoring a backup into a sensitive-data environment without permission → blocked before provisioning or overwriting.
- Two operations attempt to change the same production configuration concurrently → serialized or rejected as conflicting per policy.
- Adapter returns “accepted” but runtime never becomes ready → operation does not transition to SUCCEEDED.

Destructive tests must run in **sandboxed/isolated environments** with synthetic data or authorized copies; never break production just to prove guardrails work.

### 14.3. Certification Criteria Before GA

An action should only be opened to production when **end-to-end reference tests** demonstrate:

1. Portal/CLI/API deliver the same intent to the workflow.
2. The resource resolver selects the right target and evaluates permissions accurately.
3. Preview, approval, policy, and idempotency operate per contract.
4. Adapters apply within scope with clear timeout/error/cancellation semantics.
5. Verification confirms the outcome, not just an accepted command.
6. Partial failures surface recovery states or owner escalation.
7. Logs/audits/history do not leak secrets and include support links.
8. How-to docs match the supported action version and runtime.

**Verification note:** the design patterns in this document are **educational reference designs**, and do not imply these hypothetical APIs have already been implemented and tested on live infrastructure.

## 15. Measuring Day-2 Self-Service Quality by Outcomes

“Having 20 operation buttons” or “10,000 API calls” is not proof that developers can self-operate services. Choose **job-based outcomes**.

### 15.1. Recommended Metrics

| Metric | Suggested Definition | Meaning |
|---|---|---|
| **Task completion rate** | Valid operations reaching DoD / operations with full observation window | Users get the job done |
| **Self-service resolution rate** | Jobs reaching DoD without operator intervention / total eligible jobs | Reduced manual dependency |
| **Time to outcome** | From accepted request to verification success, median/p90 | Measures real friction |
| **Time waiting for approval** | Valid approval wait duration by cohort | Finds process bottlenecks |
| **Rollback/recovery success** | Percentage of recoveries passing health/data validation | Verifies reliability during incidents |
| **Retry/partial failure rate** | Operations requiring retries or manual remediation | Orchestration/adapter quality |
| **Unauthorized/unsafe requests blocked** | Policy denials grouped by cause | Tracks guardrails and UX friction |
| **Duplicate action incidents** | Incidents caused by uncontrolled retries/concurrency | Evaluates idempotency |
| **Operational usability** | Rate of users finding logs/runbooks/releases and fixing issues in task studies | Users can self-diagnose |
| **Cost and resource outcomes** | Before/after capacity/usage, idle resources reclaimed | Controlled economic impact |
| **Developer confidence** | Task-based surveys | Whether users trust the actions and reported states |

Do not lump a view-logs operation and a database restore into the same average duration; **their risks, DoDs, and expected durations differ**. Segment by action, workload, environment, version, and criticality.

### 15.2. Formulas and Denominators

~~~text
day2_completion_rate =
  verified_successful_operations
  / eligible_operations_with_full_observation_window

self_service_resolution_rate =
  eligible_jobs_completed_without_manual_platform_operator_action
  / eligible_jobs_with_full_observation_window

manual_intervention_rate =
  eligible_jobs_requiring_operator_perform_action_on_behalf
  / eligible_jobs_with_full_observation_window
~~~

**Do not exclude hard failures from the denominator to make KPIs look better.** You can break down failures by input, policy, application, provider, and unknown. Pending operations without a complete observation window should be shown separately; multiple retries of the same intent must not be counted as multiple completed jobs.

### 15.3. Hypothetical Metrics Interpretation Example

Out of 100 valid day-2 requests with a complete observation window:

| Outcome | Count |
|---|---:|
| Completed DoD via self-service | 70 |
| Completed but required operator intervention | 12 |
| Did not meet DoD | 18 |
| **Total** | **100** |

**Task completion = 82%**; **self-service resolution = 70%**; **manual-assisted success = 12%**. Reporting only “92% API accepted” or “96% workflows ran scripts to completion” hides the 18 jobs that failed their outcome. For those 18 cases, examine the stage, errors, and ownership before prioritizing fixes.

### 15.4. Combining Quantitative Data with Qualitative Research

Some developers may complete a rollback yet not understand which version is running, distrust health signals, or fear that buttons act unpredictably. Conduct task-based usability studies and interviews:

- When a service fails, where do you start?
- What makes you trust a preview and operation result?
- Which fields on screen are missing or misleading?
- Did you have to contact anyone even though the action was advertised as self-service?
- Which actions would you hesitate to run in production, and why?
- If you needed to roll back a week later, could you find the history and runbook?

Interaction data should not be used to rank individual developer performance; analyze by journey/cohort and protect privacy.

## 16. Common Design Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Portal merely wraps an admin command | Hard to audit, risk of misoperation | Use action intent, schema, resolver, and policy |
| Marking SUCCEEDED on provider HTTP 200 | Resource may not have reconciled yet | Verify based on observed real state |
| Treating restart identically across runtimes | Message/state loss or downtime | Workload-specific contracts and graceful handling |
| Treating release rollback as data restore | Migrations do not auto-reverse | Separate code/config rollback from data recovery |
| No impact preview | Users unaware of production consequences | Show diff, blast radius, quota, and limits |
| No revalidation before apply | Stale preview acts on changed resource | ETag/revision and policy checks at execution |
| No idempotency | Retries trigger duplicate actions | Scoped idempotency and request fingerprints |
| Exposing sensitive actions without authz | Cross-owner or cross-env modifications | RBAC/ABAC, approvals, auditing |
| One admin robot does everything | Huge blast radius, confused deputy | Scoped backend credentials per capability |
| Automation assumes every step is atomic | Partial failures leave drifted state | Durable workflows, compensation, recovery |
| No operation history | Cannot trace who changed what and when | Durable events, auditing, correlation |
| Catalog disconnected from telemetry | Users lack status and debugging context | Consistent resource IDs, deployment IDs, and links |
| Every task requires a ticket | Self-service becomes a form-submission facade | Risk-based approvals; self-service for low risk |
| Providing a “Force” override for policy | Nullifies guardrails | Formal exception paths, never arbitrary bypasses |
| Same DoD for APIs, workers, and databases | Mismeasures outcomes and recovery | Action/workload-specific DoDs |
| Counting only buttons and requests | Hides whether users solved their problem | Measure task outcomes, time, safety, manual intervention |

## 17. Day-2 Self-Service Rollout Roadmap

You do not need to automate everything at once. Progress from a few repetitive jobs to a stable action catalog.

### Phase 1 — Research and Prioritization

1. Analyze support tickets, runbooks, and incident timelines to find repetitive actions.
2. Interview developers, owners, SREs, security, and data owners about the outcomes they need.
3. Categorize by frequency, risk, automability, and user value.
4. Pick one or two controlled-risk actions, such as viewing deployment status and adjusting dev replicas.
5. Define DoD, owner, support scope, and evidence sources.

**Deliverable:** action backlog aligned to user jobs and mandatory guardrails.

### Phase 2 — Contracts and Adapters

1. Define action ID/version, target types, schemas, and error codes.
2. Connect the service catalog with an authoritative resource resolver.
3. Add authorization and policy checks at the API and execution layers.
4. Build preview/diff, idempotency, concurrency control, and durable history.
5. Integrate least-privilege adapters with verifiable outcomes.
6. Write guides and runbooks grounded in real journeys.

**Deliverable:** one executable, auditable action in a test environment.

### Phase 3 — Pilot and Failure Testing

1. Test in sandbox/dev with realistic data and permissions.
2. Run positive/negative tests, timeouts, worker crashes, stale previews, and duplicate retries.
3. Validate outcomes and error clarity with real developers.
4. Finalize owner/support boundaries and limits before enabling production.
5. Assess risk per environment rather than flipping an org-wide flag.

**Deliverable:** readiness report and Supported/Preview classification.

### Phase 4 — Intentional Expansion

1. Add actions for rollout/rollback, feature flags, secret rotation, and managed capabilities based on demand.
2. Standardize shared operation history, policies, and telemetry.
3. Measure completion/self-service rates and real reduction in manual support.
4. Manage action versions, deprecation, support windows, and migrations.
5. Gather feedback and resolve evidenced bottlenecks.

**Deliverable:** a maintainable day-2 action catalog, not an ad-hoc script collection.

## 18. Checklist for Evaluating a Day-2 Action

### Value and Experience

- [ ] Action is named after the user goal and has an observable DoD.
- [ ] Documentation specifies when to use and when not to use.
- [ ] Target includes accurately resolved service ID, environment, and resource.
- [ ] Users see current config, effective diff, and impact scope.
- [ ] API/portal/CLI expose consistent states and error codes.
- [ ] Provides an operation ID and links to history, logs/telemetry, and runbooks.
- [ ] Completion is determined by outcome, not merely provider acceptance.

### Safety and Operations

- [ ] Permissions enforced by actor, owner, environment, resource, and action.
- [ ] Policy/approval evaluated at an authoritative layer.
- [ ] Idempotency, optimistic concurrency, and duplicate-operation limits implemented.
- [ ] Timeout, safe retry, partial-failure recovery, and cancellation semantics defined.
- [ ] Irreversible actions display warnings and specific recovery procedures.
- [ ] Plaintext secrets or sensitive data are never written to audit/history.
- [ ] Tests cover both happy paths and permission/quota/stale-state errors.
- [ ] Adapters have scoped permissions, a support owner, versioning, and runbooks.
- [ ] Rollback mechanism or fallback procedure exists when rollback is impossible.
- [ ] Stateful resources verify backup/restore capabilities and data integrity.
- [ ] Production environments enforce blast-radius controls and risk-based approvals.

### Product Maintenance

- [ ] Action contract is versioned with a published support scope.
- [ ] Tracks completion, self-service rate, latency, incidents, and feedback.
- [ ] Has an owner analyzing failed operations and driving improvements.
- [ ] Compatibility changes are tested and recorded in a changelog.
- [ ] Clear processes for preview status, deprecation, and exceptions.

## 19. Practical Exercises

### Exercise A — Designing a Safe Scale Action

A production API runs with `minReplicas=3`, `max=6`. The team wants to increase `max` to 12 ahead of traffic. Do the following:

1. Specify intent/target, input schema, preconditions, policy/quota, and action rationale.
2. Design a preview showing the diff, cost/capacity risks, and reduced effectiveness if the DB is the bottleneck.
3. Define the idempotency key and handling when the target revision changes.
4. Describe async states, DoD verification, and recovery if the runtime fails to reach desired replicas.
5. List events/metadata to record in the catalog, audit log, and telemetry.

**Passing criteria:** a developer can select the right target, anticipate impact, verify results, and know the next step on failure.

### Exercise B — Distinguishing Three Recovery Operations

During an `inventory-api` incident, a buggy release ran for several minutes and also applied a database migration. Three people propose: **restart the entire deployment**, **roll back code**, **restore the database**.

Create a comparison table for the three options: preconditions, risks, permissions, data to verify, point of no return, DoD, and accountable owner. Recommend a diagnostic sequence before choosing an operation.

**Passing criteria:** never treat restart as a universal fix, never assume code rollback repairs data, and never restore production without a recovery plan.

### Exercise C — Multi-Step Credential Rotation

A credential is shared by an API and a worker, and the provider allows at most two active keys simultaneously. Do the following:

- Describe dependencies and owners.
- Design a workflow to create the new key, roll it out to both API and worker, and verify.
- Explain how to avoid connection drops if one service reloads slowly.
- Define `PARTIALLY_APPLIED` and `MANUAL_INTERVENTION` states.
- Design rollback/compensation logic if a step fails.
- Specify audit fields retained and data that must never be logged.
- Select positive/negative tests using synthetic data.

### Exercise D — Evaluating Outcomes Instead of Request Counts

Out of 200 eligible day-2 jobs with a complete observation window:

- 142 met DoD without operator assistance.
- 26 completed but required an operator to perform the action on the user's behalf.
- 32 did not meet DoD.

Calculate the task completion rate, self-service resolution rate, and manual-assisted rate. Then explain why 195 HTTP 2xx responses **do not prove** 195 successful jobs. Segment by action/risk and propose two verifiable product improvements.

*Hint:* completion is 168/200 = 84%; self-service is 142/200 = 71%; assisted completion is 26/200 = 13%.

### Self-Check Questions

1. Why should day-2 actions start from user jobs rather than admin commands?
2. What is the difference between an accepted request and a verified outcome?
3. How should a safe preview be bound to actor/target/revision?
4. Why is idempotency required when a client retries after a timeout?
5. When must two operations on the same resource be serialized?
6. How does release rollback differ from data restore?
7. Why must secret rotation verify each consumer before revoking the old credential?
8. Do catalog permissions replace authorization in the Operations API?
9. How does verifying a worker concurrency change differ from HTTP API scaling?
10. When does an action need approval, and when does approval turn self-service into disguised ticketing?
11. If a workflow fails mid-way, what representation is better than generic SUCCEEDED or FAILED?
12. Why do API call counts and number of operation buttons fail to prove user value?

**Completion criteria:** answers must connect **user and need → action contract → permissions/guardrails → execution → verification → recovery → outcome measurement**.

## Conclusion

Designing **day-2 operations** continues the promise of an **Internal Developer Platform as an internal product** after a service is created and deployed. Self-service delivers value when developers can **inspect state, pick the right action, understand risks, operate within permissions, track progress, and verify outcomes**, while knowing who is accountable if recovery is needed.

The service catalog links accurate owners and resources; self-service APIs provide versioned action contracts; policies/approvals protect scope; durable workflows handle retries, concurrency, and partial failures; adapters execute against runtimes/capabilities; and telemetry and auditing supply evidence. Scaling, rollback, rotation, restore, and decommission each require **distinct DoD and recovery semantics**. Measuring whether users actually accomplish their jobs—rather than counting executed commands—enables the IDP to serve the entire post-deployment application lifecycle effectively.
