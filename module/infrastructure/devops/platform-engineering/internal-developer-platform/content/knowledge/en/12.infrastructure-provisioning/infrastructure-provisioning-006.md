# Managing IaC Tool State, Operation Locking, and Access Control

> **Chapter:** Infrastructure Provisioning  
> **Module:** DEVOPS_INTERNAL_DEVELOPER_PLATFORM  
> **Context:** An Internal Developer Platform (IDP) is an internal product enabling developers to create services, request resources, and deploy via the service catalog, templates, and self-service APIs. The platform team owns the provisioning pipeline, guardrails, operations, and developer experience.

## 1. The Problem: Two Requests Modifying the Same Environment

The **commerce** team creates a staging environment for **checkout-api** through the developer portal. The IDP uses Terraform to provision an object store, access permissions, and networking resources. Then the following sequence occurs:

1. Pipeline A is modifying a network policy and running apply.
2. At the same time, pipeline B receives a request to resize a resource in the same infrastructure set.
3. A platform engineer opens a local machine to troubleshoot and prepares to run a manual Terraform command.
4. An apply run is interrupted when the runner loses connectivity before returning full results.

If all three operations can write to the same IaC state without coordination, **each party can plan against a different picture of the infrastructure**. The outcome can be overwritten state, duplicate resources, stale plans, or losing track of which resources are actually managed.

The problem grows worse when state files hold cloud identifiers, connection details, or sensitive data. Someone authorized to view the service catalog should not automatically be able to download the entire Terraform state or leverage the runner's permissions to delete production resources.

Three capabilities must be designed together:

- **IaC state management:** storing and reconciling information on managed resources by configuration, version, and environment.
- **Operation locking:** coordinating potentially conflicting tasks so they do not concurrently modify state or resources unsafely.
- **Access control:** defining who may request, view, plan, approve, apply, unlock, back up, or restore state.

For an IDP, this forms the **control plane** of the self-service product. Developers consume capabilities from the catalog; the platform bears responsibility for integrity and must explain why an operation is waiting on a lock or denied access.

### Learning Objectives

After this lesson, learners can:

- Distinguish desired configuration, IaC state, actual state, plans, and catalog data.
- Design a remote state backend with partitioning, backups, encryption, and access control.
- Explain lock scope, lock lifetime, timeouts, concurrency errors, and stuck-lock recovery procedures.
- Separate permissions for developers, automation, runners, state backends, cloud providers, and break-glass operators.
- Build plan/approval/apply workflows bound to state and request versions.
- Establish rules for secrets, state migration, imports, drift, resource deletion, and partial failures.
- Measure IaC operation reliability and developer experience.

## 2. Understanding the Different Types of State

In declarative infrastructure, the word "state" appears at multiple layers. Mixing them up leads to wrong conclusions.

| Layer | Contents | Source or Storage | Notes |
|---|---|---|---|
| **Desired configuration** | Target resources per contract, policy, and IaC modules | Git, platform API, registry | Declared intent |
| **IaC state** | Mapping between IaC resource addresses and managed objects, plus provider-tracked attributes | State backend | May contain sensitive data; not proof everything is Ready |
| **Observed actual state** | Current resources in cloud, cluster, or managed service | Backend APIs | Can change outside IaC |
| **Plan** | Predicted actions from config and state/refresh data at plan time | IaC runner, controlled artifact | Can go stale; not applied state |
| **Operation state** | Progress of a validate, plan, apply, verify run | Workflow engine / operation store | Supports retries, audit, support |
| **Service catalog projection** | Services, owners, environments, resource references, and display status | Catalog/inventory | Can lag behind backend sync |

**Terraform state** tells the tool which real-world resource corresponds to an address like `module.object_store.bucket`. State also stores metadata and provider-determined attributes. It is neither a standalone inventory of "existing resources" independent of configuration nor a cloud authorization mechanism.

**Desired state** can change when a developer edits a manifest. **Actual state** can change due to autoscaling, backend incidents, or out-of-band edits. **Plan** depends on how the tool reconciles them at a given moment.

Do not claim that "unchanged state" means "unchanged infrastructure": **drift** can occur. Conversely, a `terraform apply` finishing with exit code 0 does not automatically prove the application meets its SLO, DNS resolves, or IAM policies are effective everywhere.

### State Differs from IaC Code and Dependency Locks

At least three types of "locks" must be distinguished:

- **State lock:** locks operations against a state backend during an action to reduce concurrent-write risks.
- **Pipeline/resource lock:** workflow/IDP-level lock preventing conflicting operations on the same environment, logical resource, or shared dependency.
- **Provider dependency lock:** a file such as Terraform's `.terraform.lock.hcl` pins provider versions/hashes used at init; it **does not** prevent two applies from running concurrently.

Having `.terraform.lock.hcl` in a repository does not prove the system has concurrency protection on state.

## 3. What Does State Contain and Why Protect It?

State typically contains:

- Logical resource addresses inside modules, e.g., `module.storage.some_resource`.
- Provider resource IDs and tracking attributes/metadata.
- Attributes and outputs recorded by the tool, potentially including endpoints, resource names, network configs, policies, or connection details.
- Versioning and state-management metadata depending on the backend/tool.

**State files and saved plans can hold secrets in plaintext**, even when input variables or outputs are marked `sensitive` in the UI. The `sensitive` flag limits display in certain contexts; it does not turn state into a secret manager or ensure independent encryption of individual values.

Consequently, a **state backend** must be treated as a high-privilege data system with access controls commensurate with the sensitive data it may hold.

### Common Leakage Paths

| Path | Situation | Control Measure |
|---|---|---|
| Repository | Accidentally committing `terraform.tfstate` or backups | Never store state in Git; enforce secret scanning and ignore files |
| CI artifacts | Uploading full plans/state for everyone to download | Restricted store, TTL, encryption, and narrow ACLs |
| Logs | Printing `terraform output`, `state pull`, or full JSON plans | Filter sensitive fields and curb verbose logging |
| Debug sharing | Sending state files via email/chat during troubleshooting | Approved support channels; extract minimal data |
| Backups | Snapshots lacking the same ACLs as primary data | Align policies, key rotation, and protected retention |
| State history | Old state versions holding previously exposed credentials | Audit history, revoke/rotate secrets, manage retention |
| Permissions | Granting all developers read access to production state | Environment- and task-scoped RBAC/ABAC |

Reducing leaks up front with **workload identity, short-lived credentials, and secret references** lowers risk, yet does not guarantee state is free of sensitive data. Inspect actual module and provider outputs.

## 4. Remote State Backend: A Managed Platform Capability

On a personal machine, Terraform can use local state. In a multi-user, multi-automation IDP, state should live in a **governed remote backend** or equivalent managed IaC state storage.

A backend design must answer:

1. **Consistency:** does it provide adequate guarantees for state reads/writes and concurrency?
2. **Locking:** does the backend support state locking, through which mechanism, and with what limitations?
3. **Durability:** does state have versioning/backups and recovery from data loss?
4. **Confidentiality:** is state encrypted at rest and in transit, and who manages the keys?
5. **Authorization:** who can read, write, list, download snapshots, delete, or restore?
6. **Audit:** can we tell which principal accessed state and which versions changed?
7. **Isolation:** are dev/staging/prod and different teams' states separated?
8. **Recovery:** if the backend loses connectivity or a lock gets stuck, who acts and after what timeout?
9. **Retention:** which versions must be kept, for how long, and how are they purged per policy?
10. **Ownership:** which team operates the backend, handles incidents, and updates configurations?

Some systems use object storage paired with a lock mechanism; others use dedicated state-management services. **Not every backend supports locking the same way**, and placing state in remote storage does not by itself eliminate all contention.

### Partitioning State Backends by Ownership Domain

Illustrative **logical** state-key convention, not a mandatory physical path layout:

~~~text
state/
  billing/
    dev/
      invoice-api/
        network.tfstate
        storage.tfstate
    staging/
      invoice-api/
        network.tfstate
        storage.tfstate
    prod/
      invoice-api/
        network.tfstate
        storage.tfstate
  shared/
    prod/
      network-gateway.tfstate
~~~

This example illustrates partitioning; **it does not mean every resource needs its own state**. Over-splitting creates extra dependency graphs and cross-state inconsistency risks. Over-combining makes a single plan/apply touch many services, increasing lock contention and blast radius.

A practical rule: **state boundaries should align with ownership domains, lifecycles, and change permissions**. For example, a shared gateway can be operated in a separate state managed by platform networking rather than placed inside each consuming application's state.

### Workspaces Are Not Self-Sufficient Security Boundaries

Terraform workspaces or similar environment constructs separate state by context, yet **workspaces do not automatically establish independent cloud permissions and state backends**. If a single principal can read all workspaces and deploy to all accounts, switching workspaces does not isolate production from staging.

Enforce separate backend access, cloud provider credentials, accounts/projects/regions, and control-plane policies.

## 5. Choosing State Size and Managing Dependencies

A large monolithic state may contain VPCs, compute, databases, and storage for many teams. When one team edits a tiny field, every workflow waits on the state lock and can inspect or affect out-of-scope resources.

Conversely, splitting into too many tiny states causes:

- Many sequential applies and partial states across systems.
- Complex dependency ordering and deletion lifecycles.
- Numerous cross-state outputs/references that easily leak info or go stale.
- Difficulty ensuring two consumers share the same view of a shared resource.

### Boundary Selection Matrix

| Partitioning Approach | Benefits | Risks | When to Consider |
|---|---|---|---|
| One state for entire organization | Centralized resource graph | Blast radius, lock contention, broad permissions | Usually too large for multi-team IDPs |
| One state per major environment | Separates dev/staging/prod | Multiple services contend for the same state | Centralized infrastructure ownership |
| One state per service/environment | Permissions, lifecycle, and audit align with owner | Shared dependencies need separate references | Relatively independent self-service workloads |
| Dedicated state for shared platform capabilities | Isolates shared components | Must manage cross-state contracts | Networking, identity, shared data platforms |
| Very small per-resource state | Isolated changes | Proliferation of states, complex coordination | When strict lifecycle/permission isolation is essential |

**Do not use arbitrary state outputs as a long-term product API.** Publish needed outputs via platform contracts and the service catalog with clear resource references and authorization. Direct state access just to look up another resource's ID can inadvertently grant over-broad state read access.

### State Boundaries and Lock Limits Differ

A state lock typically protects **one state currently being acted on by the tool**. Two separate states can still modify **the same shared cloud resource** due to misconfigured ownership, and two independent locks will not stop them from colliding.

The IDP therefore also needs:

- A registry of **logical resource owners** and implementations.
- A rule of **one authoritative desired-state source** per managed attribute.
- Operation locks or queues at the resource/shared-dependency level when required.
- Overlap checks when updating mappings or importing resources.

## 6. How Does State Locking Work?

An appropriate locking mechanism prevents incompatible operations from acting concurrently on a mutating state. When a backend supports locking, Terraform can acquire a state lock during state-mutating commands; exact guarantees and implementation depend on the backend.

~~~mermaid
sequenceDiagram
    participant A as Runner A
    participant B as Runner B
    participant L as State Backend/Lock
    participant C as Cloud Provider
    A->>L: Request lock(state=invoice-prod)
    L-->>A: Lock acquired, lock ID
    B->>L: Request lock on same state
    L-->>B: Locked / retry within timeout
    A->>C: Apply changes
    C-->>A: Resource results
    A->>L: Write updated state
    A->>L: Release lock
    B->>L: Retry lock
    L-->>B: Lock acquired
    B->>L: Refresh/replan against updated state
    B->>C: Apply if approved and still valid
    B->>L: Release lock
~~~

Key interpretations:

- **A lock is not a plan:** a plan generated before the lock is released can become stale once another operation updates state.
- **A lock does not cover everything:** direct cloud console edits bypass state locks; shared resources across two states can still conflict.
- **A lock does not replace IAM:** holding a lock does not mean the command runner is authorized to create/delete provider resources.
- **A lock does not guarantee rollback:** if apply partially creates resources and errors, the lock only coordinates state operations; recovery depends on workflow and provider.
- **Locks can be lost or stuck:** network drops, runner crashes, or backend outages require recovery procedures—never casually discard locks.

### Warning Against Disabling Locks

Some tools/commands offer ways to disable state locking. In production workflows, an IDP should **never expose lock bypass as a self-service option**. If emergency intervention is truly needed, follow an approved operational runbook verifying no active writer remains and recovery is feasible.

In Terraform, the `-lock=false` flag exists on certain commands but **must never be used as a fix for lock contention**. Doing so "to move fast" risks concurrent writes corrupting state.

## 7. Three Concurrency Coordination Layers in an IDP

IaC state locking is usually only the last line of defense. An IDP should coordinate concurrency at three levels:

| Layer | What Does It Protect? | Example |
|---|---|---|
| **Workflow/operation lock** | Duplicate or conflicting requests on the same service/environment | Prevent scaling and deleting the same environment concurrently |
| **IaC backend state lock** | Concurrent writers to the same state | Block two Terraform applies racing to write state |
| **Provider/resource ownership guard** | Contention across states or direct edits | Block two controllers managing the same gateway |

An **operation lock** can be a queue scoped by environment/`resourceRef`, using leases, TTLs, heartbeats, and fencing tokens if architecture requires protection against zombie workers. Do not group all "locks" together when their semantics and guarantees differ.

### Example of Two Closely Spaced Requests

~~~text
09:00  Developer A requests increasing maxReplicas.
09:01  Developer B requests changing storage class.
09:02  IDP records both requests, issuing separate operation IDs.
09:03  Resolver sees both modify the same environment.
09:04  Operation A acquires processing slot, builds plan, and applies.
09:05  Operation B enters Queued/WaitingForLock.
09:08  A completes; state and inventory advance to new generation.
09:09  B is permitted to build a new plan from updated state/generation.
09:10  B presents current preview and requests approval if replace occurs.
~~~

**Never apply an older plan B built from stale state** after A changed underlying conditions. If user B already approved an earlier plan, approval must bind to that exact plan and be invalidated when changes make it non-equivalent.

### When Can Operations Run in Parallel?

Two operations on **independent states and resource ownership**, with no direct dependencies, can run in parallel. For example, creating a dev cache for service A and a staging database for service B can run concurrently if quotas, provider API rate limits, and shared resources allow.

Distinguish **safe concurrency** from **concurrency throttling for performance protection**. Provider rate limits or maximum runner capacity may still queue requests even for two independent states.

## 8. Safe Flow from Request to Plan and Apply

An IDP golden path can follow this sequence:

~~~mermaid
flowchart TD
    A["Request from Portal / API / Git"] --> B["AuthN/AuthZ + verify service/owner"]
    B --> C["Validate schema, policy, quota"]
    C --> D["Resolve state key + module/implementation version"]
    D --> E["Enqueue operation by scope"]
    E --> F["Acquire workflow lock"]
    F --> G["Init and read remote state securely"]
    G --> H["Refresh/plan under state lock if backend supports"]
    H --> I["Analyze impact + cost + policy"]
    I -->|Needs approval| J["Approval bound to exact plan digest"]
    I -->|Denied| X["Rejected / Blocked"]
    I -->|Auto-allowed| K["Verify apply preconditions"]
    J --> K
    K --> L["Apply exact approved artifact"]
    L --> M["Observe actual state + verify"]
    M --> N["Update inventory, catalog, audit"]
    N --> O["Release workflow lock"]
~~~

The diagram shows **logical steps**, not that a state lock should be held continuously while waiting for approval. In practice, a workflow can:

1. Acquire an operation lock to order requests.
2. Acquire a state lock while generating the plan, then release it afterward.
3. Wait for approval while other traffic can be observed.
4. Before apply, re-verify revision/state/policy, acquire needed locks, and confirm the plan remains valid.
5. Apply the exact approved plan, or require re-planning/re-approval if the plan is stale.
6. Verify actual state, update the operation, and release the workflow lock.

**Never hold a backend lock for hours waiting on human approval.** Doing so causes contention and stuck-lock risks. If a workflow must serialize changes across the approval window, build a dedicated operation queue and workflow lock with TTLs and user notifications.

### Illustrative Terraform Command Pattern

~~~bash
# Run inside a runner already configured with remote backend, providers, and identity.
terraform init -input=false

# Lock timeout applies only if the backend supports corresponding locking.
terraform plan -input=false -lock-timeout=5m -out=reviewed.tfplan

# Store only in protected artifact storage; JSON plans may contain sensitive info.
terraform show -json reviewed.tfplan > restricted-plan.json

# After policy/approval and preconditions are verified:
terraform apply -input=false -lock-timeout=5m reviewed.tfplan
~~~

These commands **illustrate sequencing**, not a complete standalone script. State backends, credentials, workspace/state keys, artifact policies, quotas, approvals, and error handling must all be configured. Nothing in the snippet guarantees a saved plan can be applied safely after an arbitrary delay; the runner must handle `stale plan` or equivalent preconditions.

**Important note:** do not encourage developers to download sensitive plans locally and run apply directly. The IDP can publish a **filtered diff** for review while keeping raw plans inside platform-restricted storage.

## 9. Plan Integrity: Never Approve One Plan and Run Another

Suppose a developer previews a **storage class** change. The reviewer reads 1 update, 0 deletes. After approval, another commit changes the region, causing the module to plan replacing a data-bearing bucket. If the pipeline blindly generates a fresh plan and applies it without comparison, the approval no longer matches what gets executed.

Bind decisions to the **exact snapshot**:

| Component | Information to Record |
|---|---|
| Request identity | Request ID, `serviceRef`, environment, requester |
| Source revision | Commit SHA or desired-state generation |
| Contract/mapping | Capability version, baseline/policy version, implementation version |
| State context | State key, serial/version, or equivalent sufficient to detect divergence |
| Plan artifact | Plan ID/digest, backend type, creation timestamp, expiration |
| Approval | Approver/authority scope, rationale, plan digest, and validity window |
| Apply result | IaC run ID, resource statuses, output references, observed generation |

Example contract:

~~~yaml
apiVersion: platform.example.org/v1
kind: InfrastructureOperation
metadata:
  operationId: op-invoice-staging-184
  environmentRef: environment://billing/invoice-api/staging
spec:
  requestRevision: "git:4a3d2c1"
  stateRef: state://billing/staging/invoice-api/storage
  implementationVersion: "object-store@3.2.1"
status:
  phase: AwaitingApproval
  plan:
    planId: plan-184
    digest: "sha256:illustrative-only"
    generatedAt: "2026-12-01T08:00:00Z"
    expiresAt: "2026-12-01T08:30:00Z"
    stateVersionAtPlan: "version-37"
  policy:
    decision: approval-required
    reason: STORAGE_REPLACEMENT
~~~

This is an illustrative schema, not an official format of Terraform or any IDP. `stateVersionAtPlan` is a matching concept; actual values depend on the backend and tool versioning mechanism.

If state changes after plan creation, the workflow must **re-evaluate validity**—rejecting and requiring a new plan when needed. Never silently reuse an old approval for a plan with a different diff.

### Guarding Against Time-of-Check / Time-of-Use

Before apply, re-verify anything that could change:

- Request and user remain valid, and apply permissions still hold.
- Resource has not been transferred, deleted, or modified out of scope.
- State version/refresh matches the plan's preconditions.
- Mandatory policies and data residency remain satisfied.
- Approval is still valid and matches the artifact.
- No conflicting operation is running.

**State locking alone does not check these conditions.** It only coordinates operations on state per backend guarantees.

## 10. Separation of Permissions: Users, Control Plane, and Runners

When a developer clicks "Create bucket" in the portal, they should not necessarily hold direct cloud permissions to create buckets. An IDP should use a **governed control plane**, separating product usage rights from infrastructure execution rights.

### Sample Permission Matrix

| Role | View Catalog | Submit Request | View Filtered Preview | Apply Per Policy | Read Raw State | Force-Unlock / Recover |
|---|---|---|---|---|---|---|
| Service developer | Yes | Within own service | Within scope | May be authorized via workflow | No by default | No |
| Team owner | Yes | Within team | Within team | Per threshold/workflow | No by default | No |
| Platform operator | Yes | Per duties | Per support scope | Via controlled workflow | When needed and granted | Via privileged runbook |
| Security/auditor | Scoped | Usually unnecessary | Yes per audit rights | Not automatically | Only when granted | Usually no |
| IaC runner identity | Restricted API | Not a user | Uses internal plans | Execution rights per scope | Exact target state only | No by default |
| Break-glass identity | Per incident | Per emergency control | Per incident | Time-bounded with reason | May be granted temporarily | Yes, with audit and confirmation |

This matrix is a **design template**, not a universal policy for every organization. The core rule is binding permissions to **principal, action, resource, environment, and context** rather than handing out broad `admin` roles everywhere.

### Five Distinct Access Layers

1. **Product API authorization:** which developers may create/modify/delete which resources via self-service.
2. **State backend permissions:** which runners may read/write/list state and acquire locks for which keys.
3. **Artifact permissions:** who may view raw plans, JSON plans, logs, snapshots, and backups.
4. **Provider permissions:** which cloud accounts/regions/resources a runner may create, modify, or delete.
5. **Emergency operations:** who may unlock, restore state, import, or transfer ownership during incidents.

A principal holding layer 1 permissions does not automatically gain layers 2–5. Nor should broad provider permissions allow bypassing approval requirements in the control plane.

## 11. Identity and Credentials for IaC Runners

Ideally, each execution uses a **short-lived automation identity per trust boundary**—such as an identity federation flow from an authenticated CI/runner to the cloud provider. This is a design principle; not every provider offers identical mechanisms.

### What Should the Runner Know?

A trusted execution request might contain:

~~~yaml
apiVersion: platform.example.org/v1
kind: IaCExecution
metadata:
  operationId: op-invoice-staging-184
spec:
  serviceRef: service://billing/invoice-api
  environment: staging
  stateRef: state://billing/staging/invoice-api/storage
  implementationRef: module://platform/object-store/v3.2.1
  planRef: artifact://restricted/plans/plan-184
  authorizationRef: approval://op-invoice-staging-184
  requestedAction: apply
~~~

This payload must be created and signed/authorized by a **trusted control plane**; never accept it verbatim from a client and let the runner use admin privileges. The runner looks up details from the registry, verifies approval, checks policy, and only then obtains tightly scoped credentials.

Ensure:

- No long-lived cloud access keys stored in Git or artifacts.
- Provisioning principals have appropriate lifetimes and are not reused outside the operation.
- Account/project/tenant partitioning prevents a staging runner from modifying production.
- State backend permissions are scoped by key/prefix and action; separately protect version/backup deletion.
- Tokens are never placed in environment variables printed to logs or crash reports.
- Network egress controls and executor isolation reduce credential misuse risks.
- Track runner, module, and provider plugin versions for behavioral traceability.

### Trust Boundary Between Service Requests and Cloud Authority

A **confused deputy** risk occurs when a team A developer uses a platform controller holding powerful cloud permissions to manipulate team B's resources. To prevent this, verify service ownership and target resources **before** the runner receives permissions. Client-supplied `ownerTeam` in YAML is not proof of authority.

For shared infrastructure like a VPC gateway, developers should request a managed **capability**, never pass arbitrary IDs to modify shared resources unless explicitly authorized by contract.

## 12. State Backend Permissions and Lock Governance

Protecting state covers both **data-plane access** and **management-plane access**.

### Access Control Patterns

| Action | Typical Valid Actors | Additional Controls |
|---|---|---|
| Read current state | Runner for that exact state and authorized operators | Scoped by state key, audited |
| Write current state | Apply runner holding lock and approval | Concurrency, versioning, backups |
| Acquire/release lock | IaC runner via supported backend | Lock timeout, ownership, telemetry |
| List state keys | Ops tooling needing inventory | Restrict broadly as it leaks topology |
| Read old versions/backups | Recovery operators or auditors on request | Separate permissions, access logging |
| Delete state/versions | Approved retirement workflows | Verify retention, protection |
| Force-unlock | Incident operator verifying stuck lock | Incident ID, double-check, audit |
| Change backend encryption/permissions | Platform security/infra operators | Change review, recoverability testing |

Avoid granting a single identity permissions to apply to production, delete state version history, and alter encryption key policies without compelling justification. Separation of duties limits blast radius if a pipeline or user account is compromised.

### Encryption Does Not Replace Authorization

Encryption at rest, TLS, and key management mitigate certain attack vectors, yet anyone authorized to read state through the API still receives decrypted data. Control **who can read, from where, for what purpose, and when access expires**.

State snapshots or replicas in other regions may carry the same residency and retention requirements as primary data. Never back up state holding sensitive data to an unauthorized location merely for restore convenience.

## 13. Stuck Locks, Runner Crashes, and Safe Recovery Procedures

An apply can stop abnormally: a runner is killed, backend connectivity drops, a provider times out, or a provisioning service accepts 202 without returning a final outcome. This can leave a **lingering lock** or state failing to reflect created resources.

At least four situations must be distinguished:

| Situation | Signals | Correct Action |
|---|---|---|
| Another operation is still running | Valid runner heartbeat and provider activity | Queue/wait; never force-unlock |
| Runner died while lock remains | No active worker; lock metadata belongs to old operation | Independently verify before considering unlock |
| Backend connectivity error | Cannot determine current lock/state | Block new writers; restore backend/observability |
| Apply partially created resources then errored | Real resources exist; state may be incomplete/wrong | Reconcile provider, protect data, repair state carefully |

### Stuck-Lock Recovery Runbook

1. **Freeze related operations:** prevent automatic workflow retries or another worker from running apply.
2. **Verify lock owner:** lock ID, state key, operation ID, runner, timestamp, and heartbeat.
3. **Check live activity:** processes/jobs, IaC run logs, provider operations, and asynchronous provisioning tasks.
4. **Confirm no active writer remains:** do not rely solely on "waiting long enough"; a job may be running with a broken heartbeat.
5. **Inspect state and resources:** latest state version, partial changes, and pre-operation backup.
6. **Approve privileged action:** according to environment, risk level, and break-glass permissions.
7. **Unlock only with sufficient evidence:** record incident, operator, state key, and lock ID.
8. **Refresh/reconcile post-unlock:** generate a fresh plan, checking drift and partially provisioned resources.
9. **Resume normal workflows:** monitor the first apply and update catalog/status.
10. **Post-incident review:** root cause of stuck lock, TTL/heartbeat/backend behavior, and recurrence prevention.

Terraform includes `terraform force-unlock LOCK_ID` for appropriate intervention. **It is not an automated workaround for "state locked" errors**: use it only after proving the lock is abandoned and no valid writer remains. Breaking a lock held by an active writer compromises state safety guarantees.

Setting ultra-short TTLs on state locks just for auto-expiry is discouraged: a long apply can be misclassified as expired, letting a second worker start while the first is still running. When using leases, enforce heartbeats/fencing matching backend semantics.

### When State Fails to Reflect Actual Outcomes

If a provider created a resource before the runner lost connectivity prior to writing state, re-running `create` without reconciliation can cause duplicate resources or conflict errors. Workloads should reference **stable resource IDs**, support live lookups, perform import/adoption via runbooks, and only then continue applying.

**Never delete physical resources just to make state "clean"** if those resources hold data, serve consumers, or fall under retention. Recovery must follow the product contract and data ownership rules.

## 14. Drift: State May Be Consistent While Resources Are Wrong

**Drift** occurs when actual state diverges from desired configuration or recorded state, for example:

- An operator edits a firewall directly during incident response.
- A user deletes a bucket outside IaC.
- An autoscaler changes replicas under permitted runtime behavior.
- A controller or managed service updates attributes it owns.
- A provider returns new attributes after a version upgrade.

Not every discrepancy is **drift that should be auto-remediated**. Distinguish platform-owned fields, runtime-generated fields, and fields operators may alter during emergencies.

### Reconciliation Techniques

| Mechanism | Capability | Limitations |
|---|---|---|
| Terraform plan with refresh per tool semantics | Compares recorded state and remote objects via provider | Limited to managed scope; does not check all app policies |
| Refresh-only plan | Inspects state diffs needing sync with observed remote state | Viewing a plan alone neither fixes config nor makes drift safe |
| Cloud inventory/compliance scan | Detects wrong policies or unmanaged resources | Requires ownership mapping and false-positive filtering |
| Runtime controller reconciliation | Maintains desired state of controller-owned objects | Can clash if multiple controllers claim the same field |
| Catalog/inventory resync | Syncs resource references, owners, and status | Does not automatically fix provider policies |

**Refresh-only planning** and applying a refresh-only update mean different things: viewing the plan does not update state; applying a state refresh must be controlled because it affects subsequent steps.

When security drift is detected—such as a bucket becoming public—the IDP can trigger a high-priority path; still account for valid emergency actions, ownership, and control-plane stability so two systems do not fight each other.

### Linking Drift to the Service Catalog

A `NETWORK_POLICY_DRIFT` alert should link directly to **resourceRef**, **serviceRef**, owner, environment, runbook, and the latest operation. Without these relationships, operations teams struggle to identify accountable owners or decide whether automatic reconciliation is safe.

## 15. State Lifecycle Management: Backups, Upgrades, Migration, and Retirement

State is operational data needing an explicit lifecycle, not temporary scratch files to recreate freely.

### Backups and Versioning

- Enable backups/versioning via the backend or managed state service with proper encryption and permissions.
- Verify **actual recoverability** in an isolated environment where possible; backup existence does not prove restore works.
- Retain version metadata, associated operations, timestamps, owners, and retention policies.
- Prevent routine IaC runners from deleting full state history or altering backup policies.
- Check differences between backup state and live resources before restoring.

**Restoring an older state version does not equal rolling back infrastructure.** If the cloud created or deleted resources after the backup, restoring old state can trick IaC into thinking resources still exist or have wrong ownership, producing dangerous plans. Inspect and reconcile after restore.

### Changing Resource Addresses in Code

During module refactoring, a resource's logical address can change without recreating the physical resource. Terraform supports state-refactoring mechanisms such as `moved` blocks or dedicated state commands where appropriate.

Safe practice means **intentionally remapping logical addresses** and verifying the plan, rather than letting IaC interpret a rename as destroying the old resource and creating a new one. Record history so the service catalog and resource references stay connected.

### Importing/Adopting Existing Resources

When a resource was created manually or by another system and must be brought under IaC:

1. Verify owner, access permissions, data, and compliance status.
2. Confirm **no other controller/state manages the same attributes**.
3. Prepare configuration matching the existing resource and target resource address.
4. Import/adopt using the tool and deployed version's supported mechanism.
5. Generate an inspection plan; do not blindly apply if unexpected replace/delete appears.
6. Attach logical `resourceRef`, service/environment/owner, and audit records.
7. Hand over operational accountability clearly to the new desired-state source.

**Importing does not automatically prove policy compliance**, nor does it protect data by itself. Every adoption step must verify live state and provisioning contract semantics.

### State Migration Across Backends or Partitions

For instance, the platform team wants to migrate state from a legacy backend to a new managed state service:

- Block writers and freeze migration scope.
- Verify snapshots, rollback options, and permissions across both backends.
- Preserve state lineage/serial or equivalent where supported by the tool.
- Follow tool/backend migration procedures; never edit state files arbitrarily.
- Run a plan confirming no unintended resource changes appear.
- Switch runner credentials, locks, and new state paths atomically.
- Update the mapping registry, operation metadata, runbooks, and audits.
- Revoke old backend permissions after an adequate verification period.

Never let two backends accept writes as dual sources of truth during transition unless backed by a formal synchronization design with explicit guarantees.

### Deleting State and Deleting Resources Are Distinct Actions

- **Removing a Terraform state entry:** the tool stops tracking the resource in state; the physical resource may remain intact.
- **Destroying resources via IaC:** workflow requests deleting real resources per plan, subject to policy.
- **Deleting a state object/backend key:** destroys management and recovery visibility without directly deleting all cloud resources.
- **Deleting an environment in an IDP:** must enforce the lifecycle contract, retention, revocation, inventory, and catalog cleanup.

Never use state deletion as a shortcut to make an orphaned resource vanish from a dashboard. Reconcile before revoking access or deleting data.

## 16. Designing Self-Service UX When Operations Wait on Locks

Developers rarely need to know backend state mechanics, but they must know **where their request stands, whether it was rejected, and what they can do next**.

An operation can move through states such as:

~~~mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> Validating
    Validating --> Rejected: Invalid schema, permission, or policy
    Validating --> Queued: Valid
    Queued --> WaitingForLock: Scope busy
    Queued --> Planning: Processing slot acquired
    WaitingForLock --> Planning: Turn reached; re-checking state
    WaitingForLock --> Cancelled: Unapplied request cancelled
    Planning --> AwaitingApproval: Plan requires approval
    Planning --> Applying: Auto-approved
    AwaitingApproval --> Applying: Valid plan approved
    AwaitingApproval --> Rejected: Not approved
    AwaitingApproval --> Expired: Plan expired
    Applying --> Verifying: Backend finished execution
    Applying --> RecoveryRequired: Apply errored or outcome unknown
    Verifying --> Ready: Conditions met
    Verifying --> Degraded: Conditions unmet
    RecoveryRequired --> Planning: Reconciled; safe retry
    RecoveryRequired --> Failed: Unrecoverable automatically
    Ready --> [*]
    Rejected --> [*]
    Failed --> [*]
    Expired --> [*]
    Cancelled --> [*]
~~~

If the backend reports **lock contention**, the API should not display a generic "Terraform failed" error prompting the developer to spam Create. Display something like:

> **Waiting on infrastructure operation:** The `invoice-api/staging` environment currently has another update in progress. Your request has been queued and will be re-planned against the updated state when its turn arrives.  
> **Operation ID:** `op-invoice-staging-184`  
> **Actions:** View details, cancel unexecuted request, or contact platform support if wait exceeds threshold.

Do not expose personal names, secrets, or another team's state details in notices. If an operation gets stuck, surface an escalation path to the runbook instead of putting a "Force unlock" button in front of every developer.

### Concurrency and Idempotency in the API

Identical retry requests must not spawn duplicate operations provisioning duplicate buckets. The API can use idempotency keys, stable `resourceRef` values, and an `upsert desired state` principle. Clearly specify idempotency key TTLs, whether payloads must match the key, and how clients query prior operations.

Queued operations should only proceed when their **request revision** remains current; lock-wait queues must never blindly execute a request already superseded by a newer revision.

## 17. Operating Locks and State as a Platform Service

State backends, IaC runners, and lock managers need owners, documentation, dashboards, alerts, and access-controlled investigation tools.

### Logs and Audits Must Link Identities End-to-End

An `apply` request should trace:

~~~text
serviceRef
  -> environmentRef
  -> requestedBy
  -> operationId
  -> requestRevision / contractVersion
  -> stateRef / stateVersion
  -> lockId / runnerId
  -> planDigest / approvalRef
  -> implementationVersion
  -> provider operations
  -> observed resourceRefs / conditions
  -> catalog update
~~~

For a failing operation, the platform team must be able to answer:

- Who submitted the request and what permissions did they hold at that moment?
- Which state key was used; who held the lock; was it active or missing heartbeats?
- Which IaC module/provider version ran?
- Which plan was approved; did state change before apply?
- Which resources were actually created, modified, deleted, or left behind?
- Is retry, import, migration, rollback, or data recovery required?
- What state do the catalog and workload permissions currently reflect?

Verify that **logs contain no credentials or raw state**. Provider debug logging can sometimes leak sensitive data; never enable global debug logging in production without strict controls.

### SLOs and Metrics

| Metric | Definition | Purpose |
|---|---|---|
| **Lock wait p50/p95** | Time a valid operation waits to acquire lock/slot | Spot oversized state hotspots or runner shortages |
| **Lock contention rate** | Share of operations waiting on busy state/resources | Evaluate state partitioning and scheduling |
| **Stale lock incidents** | Count of incidents requiring abandoned-lock investigation | Improve worker lifecycle and backend stability |
| **State backend availability** | Read/write/lock availability against set SLO | Measure control-plane reliability |
| **Plan stale rate** | Share of plans unapplicable due to state/request changes | Improve workflows and approval latency |
| **State recovery time** | From incident detection to safe operational restoration | Evaluate runbooks and backups |
| **IaC operation success rate** | Share of valid operations completing and verifying | Separate provider/policy/lock failures |
| **Unauthorized access attempts** | Blocked unauthorized accesses to state/plans | Monitor guardrails and investigate threats |
| **Secret exposure findings** | Raw secrets detected in state artifacts/logs | Improve credential design and log filtering |
| **Developer time to Ready** | From accepted request to usable resource | Measure end-to-end self-service efficiency |
| **Orphan/unmanaged resource count** | Cloud resources lacking valid owner/state mapping | Improve inventory, imports, and cleanup |
| **Developer satisfaction** | Clarity of lock waits, errors, and support paths | Internal product quality |

**Do not optimize lock wait times by disabling locks.** If contention is high, first review state scope, plan/apply duration, unnecessary operations, queuing strategies, and shared-resource coupling.

An internal target such as "95% of standard dev operations clear lock waits within two minutes" is an **illustrative SLO example**, not a baseline for every IDP. Real SLOs must reflect resource types, telemetry, and user needs.

## 18. Illustrative Incident: Runner Dies After Creating a Bucket

Suppose the IDP processes `operationId=op-2981` to create a bucket for `invoice-api/staging`. The workflow uses dedicated storage state and an approved IaC module.

### Timeline

~~~text
10:00  API receives request, verifies billing team permissions.
10:01  Runner A acquires operation lock and state lock.
10:02  IaC plan: create one private object storage bucket.
10:03  Policy allows; runner starts apply.
10:04  Cloud provider reports bucket created successfully.
10:04  Runner A loses connectivity before confirming state write.
10:05  Operation transitions to RecoveryRequired.
10:06  Developer resends request after seeing timeout.
10:06  API matches existing resourceRef/idempotency scope; does not create a new one.
10:07  Runner B does not auto-force-unlock; inspects operation and state.
10:10  Operator confirms runner A stopped and backend is healthy.
10:12  Inspects physical resource, owner metadata, and state condition.
10:14  Restores mapping/state per runbook; generates new plan.
10:17  Verifies private bucket, encryption, and access binding.
10:18  Inventory/catalog updated Ready; operation closes.
~~~

Timestamps are strictly a **learning scenario**, not latency commitments of Terraform or any cloud provider.

### Wrong Choices and Consequences

**Mistake 1: disable locking and re-run apply.** If runner A was actually still running or wrote state slowly, two writers could collide and corrupt management metadata.

**Mistake 2: delete the newly created bucket to start fresh.** The bucket may already hold data or have dependent bindings. Deleting solely to make things look "clean" can break contracts and lose data.

**Mistake 3: hand-edit state using guessed names.** Risks binding the wrong resource/owner and causing destructive diffs on the next apply.

**Mistake 4: mark operation Ready because the cloud API returned Created.** Workload bindings remain unverified, the catalog lacks `resourceRef`, and policies may not yet be effective.

### Correct Recovery Path

- Freeze new writes for the affected state/resource and verify runner status.
- Use operation ID, stable `resourceRef`, and provider observations to locate the existing resource.
- Snapshot/inspect current state and backups under proper permissions.
- If state lacks the mapping, import/adopt per tool/runbook; if state already tracks it, avoid duplicate import.
- Generate a fresh plan confirming no unexpected replace/delete actions appear.
- Verify security baseline, runtime permissions, outputs, and catalog links.
- Record root cause, lock-release criteria, recovery actions, and Ready evidence.

The goal is **restoring correctness across state, provider, and catalog**, not simply getting the next command to exit 0.

## 19. Testing State, Locking, and Access Control

Test both happy paths and contention scenarios. Some checks fit unit/contract tests; actual cloud permissions and state locking must be verified in controlled test environments.

### Test Matrix

| Scenario | Expected Outcome |
|---|---|
| Two applies on same state | Only one valid writer while backend holds lock; other waits/rejected appropriately |
| Two independent operations | Run in parallel if no state, resource, or shared quota collision |
| Plan approved but state changed | Apply blocks stale plan, requires re-preview |
| Runner crashes after provider creates resource | Retry creates no duplicate; recovery uses stable ID |
| Lock remains while job still active | No force-unlock occurs |
| Stuck lock after crash | Runbook verification, privileged permissions, and audit operate |
| Developer attempts to read raw prod state | Backend/API denies per RBAC |
| Developer alters `stateRef` in request | Cannot access state outside verified service scope |
| Staging runner uses production identity | Blocked by trust/policy boundary |
| Raw state contains secrets | State/backups protected; logs, portal, PRs leak nothing |
| Restoring older state version | Reconciles live resources and avoids surprise replace/delete |
| Importing resource owned by another team | Blocked or routed to approval/transfer-ownership flow |
| IaC module changes resource address | Plan reflects refactor/migration per contract |
| Direct console edit causes drift | Detected and handled per field ownership |
| State backend outage | Operation keeps recoverable state; never falls back to ad-hoc local state |
| Deleting environment with retention | State and catalog reflect retained data resources; bindings processed |
| Repeated requests with same idempotency key | No unwanted duplicate resources/operations |
| Catalog displays stale status | Operation/inventory and versions help users recognize sync lag |

### Invariants to Prove

1. **No managed state has two uncoordinated writers** at the same time.
2. **No ordinary developer receives raw state/plans containing secrets** solely from having catalog read access.
3. **Never apply a plan differing from the approved plan** when policy requires approval.
4. **Every IaC operation has an owner, `stateRef`, `requestRevision`, and audit trace.**
5. **Every resource has one authoritative desired-state source**, never co-managed by two states/tools outside design.
6. **Never force-unlock before verifying the writer has stopped.**
7. **Never treat state restore as a blind infrastructure rollback.**
8. **After failures, retries and reconciliations do not delete data outside policy.**
9. **Publish Ready only after resources and related connectivity/permission conditions are verified.**
10. **Self-service paths offer no way to bypass backend access policies.**

These invariants anchor test suites, runbooks, and acceptance criteria before releasing provisioning capabilities to production.

## 20. Practical Exercise: Redesigning a Shared-State IaC Pipeline

An IDP currently uses **a single state backend key for all staging resources across five teams**. Pipelines can be triggered from portal, GitOps, and operator laptops. All runners share one broad-permission cloud credential. When applies occasionally hit `state locked`, engineers routinely run `force-unlock` right away to unblock pipelines.

An incident occurred: runner A provisioned a bucket and lost connectivity before finishing; runner B ran right after unlocking and planned recreating the bucket. Some developers can also download raw state just to read endpoints.

### Tasks

Propose a new design answering:

1. **State partitioning:** how should state be split by team/service/environment or shared capability? Who owns shared resources?
2. **Locking:** at which scopes are state locks and operation queues needed? When is parallelism allowed?
3. **Authorization:** who can request, plan, apply, read state, restore, and force-unlock?
4. **Identity:** how do runners acquire short-lived, rightly scoped cloud credentials? How do we block staging from modifying production?
5. **Recovery:** when a runner dies after creating a bucket, what evidence must be checked before retrying?
6. **Catalog:** where do developers get endpoints/`resourceRef` without reading raw state?
7. **Plan integrity:** if state changes while awaiting approval, how must the IDP respond?
8. **Metrics:** which metrics prove the new model is both safer and improves self-service speed?

### Suggested Solution

**State partitioning:** split state along ownership and lifecycle boundaries—such as per service/environment, with shared networking managed separately by the platform team. Avoid duplicating the same gateway across multiple states.

**Locking:** remote backend enforces per-state locking; workflow queues/locks coordinate per resource/environment; the dependency graph orders changes touching shared resources. Lock contention transitions to `WaitingForLock`, not a portal force-unlock button.

**Permissions:** developers call RBAC-enforced APIs; runners get permissions scoped to exact state keys and provider boundaries; only authorized operators following a runbook read raw state or handle force-unlocks. Secret/plan artifacts are governed separately.

**Recovery:** verify runner A stopped, inspect locks, state versions, provider resources, owner tags, operation ID, and backups; reconcile/import as needed. Never recreate or delete resources merely to clear errors.

**Catalog and DX:** the platform publishes typed resource references, connection references, conditions, and runbooks; developers monitor progress and results without raw state access. Track lock wait times, stale plans, partial failures, recoveries, and time-to-Ready.

## 21. Acceptance Checklist for State, Locking, and Access Control

- [ ] Service catalog and self-service API clearly define owner, environment, `resourceRef`, and operation ID.
- [ ] Every provisioning capability has deterministic state-backend/state-key selection rules along ownership and lifecycle boundaries.
- [ ] Remote state provides durability, encryption, versioning/backups, and tested recovery procedures.
- [ ] State backend locking has been tested in practice; never assume all backends behave identically.
- [ ] Workflows enforce operation queues/locks for conflicting changes.
- [ ] IaC state locks and resource ownership guardrails operate at their proper scopes.
- [ ] Locking is never disabled automatically to dodge contention; lock errors show clear status and next steps.
- [ ] A stale-lock runbook verifies writers, state, and resources before force-unlock.
- [ ] `StateRef`, stable `resourceRef`, and catalog relationships enable tracing resources after incidents.
- [ ] Request identity is authenticated with RBAC/ABAC per team/resource/environment.
- [ ] Permissions for reading/writing state, using providers, viewing artifacts, recovery, and break-glass are properly separated.
- [ ] IaC runners use least-privilege, short-lived credentials; tokens are never leaked to logs.
- [ ] State, saved plans, JSON plans, snapshots, and backups have ACLs/retention matching data sensitivity.
- [ ] Plans/approvals record digest, request revision, state context, and invalidation rules.
- [ ] Apply never executes a plan differing from the approved plan when review is required.
- [ ] Locks release cleanly after operations; crashes trigger controlled retry/recovery.
- [ ] Drift and out-of-IaC resources are detected via inventory/compliance with clear owners.
- [ ] Import, refactoring, state migration, and restoration all have inspection plans and runbooks.
- [ ] State deletion, resource destruction, and environment deletion are separated in permissions and impact.
- [ ] Retained data/backups are never deleted merely to tidy up state.
- [ ] Portal/API/CLI/GitOps display operation status, `WaitingForLock`, policy errors, and safe outputs consistently.
- [ ] Contract/integration/security/failure-injection tests prove concurrency and actual permissions.
- [ ] Dashboards, audits, alerts, and metrics track contention, stale plans, recovery, backend availability, and time-to-Ready.
- [ ] The platform team owns operating the state backend, runners, and locking; escalation paths are published.

### Conclusion

**Managing IaC state, operation locking, and access control** underpins safe infrastructure provisioning in an Internal Developer Platform. State tells the tool how resources are managed; locking coordinates conflicting actions; authorization restricts who can view, alter, or recover powerful infrastructure metadata.

An IDP operated as an internal product must deliver a **predictable and observable provisioning pipeline**, from request through plan, approval, apply, verification, and catalog publication. When state is properly partitioned, locks are scoped correctly, plans bind to approved versions, runner permissions are constrained, and recovery is evidence-driven, developers can self-serve without handling raw state or holding broad cloud privileges.
