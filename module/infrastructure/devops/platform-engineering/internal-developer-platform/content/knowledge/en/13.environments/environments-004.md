# Managing Time-to-Live and Automated Cleanup of Ephemeral Environments

An **ephemeral environment** lets developers quickly spin up spaces for development, integration testing, pull request (PR) previews, or feature demos. Yet creating an environment is only truly **self-service** when there is also a **safe end-of-lifecycle path**. If an IDP easily provisions namespaces, databases, storage, domains, and access permissions without managing expiration, within weeks the organization can have hundreds of unused resources continuing to burn money and hold permissions or data that should no longer exist.

In the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module, an Internal Developer Platform (IDP) is designed as an **internal product** helping developers self-create services, provision resources, deploy via golden paths, and operate within shared guardrails. This lesson in the **Environments** chapter focuses on two intertwined responsibilities: **managing time-to-live** (*TTL*; or lease contracts) and **automatically reclaiming environments along with their associated resources**.

An overarching principle:

> **An ephemeral environment does not just have a creation process; it must have an owner, an expiration time, extension conditions, a data retention policy, verified cleanup evidence, and failure handling when automation fails.**

“Cleaning up an environment” does not mean running a namespace delete command and calling it done. An environment may own external databases outside the cluster, volumes, load balancers, IPs, DNS records, snapshots, buckets, queues, service accounts, secrets, logs, and quota reservations. The IDP must know **which objects may be deleted, which are shared, which must be retained**, and **who is accountable when outcomes do not match expectations**.

## 1. Why Are TTL and Cleanup a Platform Capability?

Consider the checkout team opening PR #217. The golden path creates a preview environment with an HTTP service, test PostgreSQL, URL, and dashboard. The PR merges two days later, but the PR-closed webhook is lost. The namespace keeps running, the managed database keeps billing, DNS still points to an unmaintained endpoint, and the workload identity still exists.

Without an expiration policy and reconciliation mechanism, teams must periodically audit manually, ask groups if resources are still used, and file deletion tickets. The “Create preview” button then merely shifts manual toil from **before creation** to **after use**.

Typical risks:

| Impact area | Symptom | Consequence |
| --- | --- | --- |
| **Cost** | Compute, databases, storage, load balancers, and log ingestion keep accruing. | Budget eroded by environments with no remaining value. |
| **Security** | Tokens, IAM bindings, network ports, or preview URLs stay open. | Expanded attack surface, especially when running untrusted PR code. |
| **Data** | Test data or sensitive data remains in volumes/backups. | Retention violations or unauthorized access risk. |
| **Capacity** | Quota slots and resources remain held. | New PRs cannot create previews even though old ones sit idle. |
| **Operations** | Inaccurate inventory, ownerless resources, half-done cleanups. | Hard to triage, recover, and attribute costs. |
| **Developer experience** | Unclear how to extend, pause, or delete. | Unexpected data loss or having to ask the platform team again. |

The right goal is not simply **“delete as fast as possible.”** The goal is **reclaiming at the right time, with the right scope, the right permissions, and verifiable proof**, without destroying valid data or active work.

## 2. An Ephemeral Environment Is a Logical Context, Not a Resource List

An ephemeral environment should have a **stable environment ID**, owner, purpose, profile, lifecycle policy, and relationships to consumed resources. It may span multiple execution targets or managed resources; a namespace name is merely an implementation detail.

| Entity | Function | Hypothetical example |
| --- | --- | --- |
| **Environment instance** | Logical object with a lifecycle. | `orders-pr-217` |
| **Environment class/profile** | Purpose, quota, isolation, and default TTL. | `pr-preview-small` |
| **Source reference** | Related PR, branch, test run, or demo request. | `repo-9821` / PR 217 |
| **Owner** | Team accountable and authorized to extend, clean up, or justify. | `team-checkout` |
| **Resource binding** | Link from environment to actual resources and ownership. | Namespace, DB, DNS, bucket, identity |
| **Lease/expiration** | Lifespan, extension conditions, and change generation. | `expiresAt` UTC; generation 4 |
| **Deletion plan** | Steps, dependencies, data retention requirements, and delete rights. | `revoke → stop → delete → verify` |
| **Lifecycle record** | Creation, extension, pause, deletion, retry, and verification events. | `env-run-471` |

Important: **a consumed resource** does not automatically mean **a resource exclusively owned by the environment**. A sandbox message broker or shared database may serve multiple environments; when PR #217 ends, delete only the binding or permitted data partition, never destroy the underlying resource still serving other consumers.

## 3. Different Environment Types Need Different Lifespan Policies

TTL should not apply a single number to every purpose.

| Environment type | Lifecycle characteristics | Appropriate policy |
| --- | --- | --- |
| **PR preview** | Exists during review, usually tied to PR and revision. | Short TTL; clean up on PR close; bounded extensions. |
| **Developer sandbox** | Personal experimentation, may span multiple days. | Session/weekly TTL; pre-expiry warnings and extension options. |
| **CI integration test** | Created per test run, typically completes in minutes/hours. | Clean up after test; fallback TTL when runners crash. |
| **Performance/load test** | Large resources, operates in scheduled windows. | Scheduled lease, hard quota, post-window cleanup, retain needed results. |
| **Demo/UAT** | Tied to review schedules, may need temporary state retention. | Event/schedule-based TTL, explicit owner, pre-delete warning. |
| **Training/lab** | Multiple users operating, needs data reset. | Short TTL, tight quota, automated reset/cleanup, no real data. |
| **Long-lived preproduction** | Serves regular release validation. | Not auto-deleted by short TTL; dedicated ownership and maintenance schedule. |
| **Production** | Serves real workloads/data. | Never uses preview auto-delete rules; dedicated decommissioning with proper controls. |

**An environment's name does not determine its risk.** An environment labeled `testing` that contains real data or serves a trial customer with retention requirements cannot be deleted like a normal preview sandbox.

### Choosing profiles by risk and value

A reference policy might give small previews a default 24-hour TTL capped at 72 hours per extension, while demos receive longer lifespans with explicit owners. These are **illustrative values**, not mandatory standards. Organizations must decide based on review duration, cost, data criticality, reproducibility, and infrastructure limits.

## 4. Distinguishing TTL, Lease, Idle Timeout, Grace Period, and Retention

These terms are often conflated, causing environments to be deleted while still needed or to live forever because someone periodically opens the URL.

| Term | Meaning | Example |
| --- | --- | --- |
| **TTL** | Allowed duration counted from a defined milestone. | 24 hours from environment `Ready` or creation, per contract. |
| **`expiresAt`** | Absolute timestamp when the environment expires. | `2026-12-03T18:00:00Z` |
| **Lease** | Time-bound right of use, conditionally extendable. | `team-checkout` holds preview until 18:00 UTC. |
| **Idle timeout** | Defined period of inactivity; can trigger pause or cleanup. | No recorded review/test session for 4 hours. |
| **Grace period** | Buffer after warning/expiration to halt tasks or extend per policy. | Prior notification plus appropriate buffer. |
| **Maximum lifetime** | Ceiling on total lifespan from creation, including extensions. | At most 7 days without an approved exception. |
| **Data retention** | How long data, logs, and evidence must/may be kept after workload ends. | Keep test reports long enough to trace bugs; delete test data per policy. |
| **Deletion deadline** | Target timeframe to finish cleanup after deletion authorization. | Cleanup completed within published window. |

**Environment TTL and data retention are two separate contracts.** An expired environment may need to stop serving and revoke permissions immediately, while mandatory audit logs or backups remain in a separate store per regulations. Conversely, data past its retention period must not persist simply because a preview is still alive.

### Which clock is trusted?

Store **UTC timestamps with explicit offsets**, standardizing on a trustworthy time source for controllers. If TTL is calculated from `createdAt`, specify whether `createdAt` is request receipt, provisioning start, or `Ready`. Never use timezone-less local time in policies.

Schedulers can wake up late or face clock skew: **`expiresAt` is a policy decision boundary**, not a promise that every resource will vanish at that exact microsecond. Publish cleanup deadlines, grace periods, and deleting states.

## 5. TTL Policy as a Versioned Contract

Do not hardcode durations across multiple pipelines and cron scripts. The IDP can publish a **lifecycle policy profile** and bind its version to each environment.

### Illustrative policy example

~~~yaml
# Example specification for an IDP, not an off-the-shelf standard.
apiVersion: platform.example.org/v1alpha1
kind: EnvironmentLifecyclePolicy
metadata:
  name: pr-preview-small
spec:
  appliesTo:
    environmentClass: testing
    purpose: pull-request-preview
  lease:
    startEvent: environment-ready
    defaultTtlHours: 24
    maxExtensionHours: 48
    maxLifetimeHours: 168
    warnBeforeExpiryMinutes: [120, 30]
    gracePeriodMinutes: 30
  triggers:
    deleteOnPullRequestClosed: true
    reconcileEveryMinutes: 15
  guardrails:
    requireOwnerTeam: true
    prohibitProductionData: true
    requireResourceInventory: true
    requireVerifiedCleanupBeforeQuotaRelease: true
  onExpiry:
    mode: delete
    allowPauseInstead: false
  evidence:
    retainAuditSummaryDays: 30
~~~

Numbers and field types are illustrative only. **`retainAuditSummaryDays` is not legal advice on data retention**; actual retention must be approved by security, compliance, and data owners. The policy engine/backend must also enforce limits and permissions rather than trusting submitted YAML as authoritative rules.

### Every environment must know which policy applies

Store the policy ID/version or approved decision. When a global policy changes (e.g., TTL reduced from 72 to 24 hours), the organization must decide explicitly: **does it apply retroactively to existing environments**, is advance warning given, and who can grant exceptions? Never silently delete existing environments just because a profile was edited.

## 6. Putting Lifecycle Metadata in the Right Place

A minimum environment record should contain:

| Group | Fields to store | Reason |
| --- | --- | --- |
| **Identity** | `environmentId`, `serviceId`, `environmentClass`, `profileId` | Prevents collisions and identifies objects. |
| **Ownership** | `ownerTeamId`, `requesterId`, `costCenter` when needed | Accountability and action permissions. |
| **Origin** | `repositoryId`, `proposalId`, CI run ID, or demo request | Knows which events can trigger cleanup. |
| **Timestamps** | `requestedAt`, `readyAt`, `expiresAt`, `maxExpiresAt`, `lastActivityAt` if idle used | Auditable TTL decisions. |
| **Lease** | `leaseVersion`/`generation`, extension count, approver/reason | Prevents races and enables auditing. |
| **Execution** | `targetRef`, `resourceRefs`, and shared/dedicated relationship | Deletes the exact resources. |
| **Policy** | Policy ID/version, data classification, quota reservation | Blocks out-of-scope behavior. |
| **Lifecycle** | `status`, `cleanupRunId`, `deletionReason`, `lastReconciledAt` | Tracks progress and errors. |

**Do not just slap an `expiresAt` label onto a namespace and treat it as the entire source of truth.** Namespaces can be deleted or manually edited while managed databases persist. The environment controller or authoritative registry must maintain the link between the logical environment and provider resource IDs.

### The catalog is a discovery portal, not necessarily the deleter

The service catalog can show owners, age, expiry, Extend/Delete buttons, and log links. However, deletion execution should be performed by the **environment lifecycle controller** under policy/authorization. The UI must never flip status to `Deleted` without evidence that underlying resources were handled.

## 7. State Model: From Requested to Deleted

An explicit state machine helps developers distinguish **expired**, **deleting**, and **cleaned up**.

~~~mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> Provisioning: admitted
    Provisioning --> Ready: verified
    Provisioning --> Failed: partial error
    Ready --> Expiring: warning threshold
    Expiring --> Ready: extension authorized
    Ready --> Paused: idle policy
    Paused --> Ready: resume authorized
    Ready --> DeletePending: PR closed / owner delete / expiry
    Expiring --> DeletePending: lease expired
    Paused --> DeletePending: lease expired
    Failed --> DeletePending: cleanup required
    DeletePending --> Deleting: guards pass
    Deleting --> Deleted: cleanup verified
    Deleting --> CleanupFailed: provider / dependency error
    CleanupFailed --> Deleting: safe retry/reconcile
    Deleted --> [*]
~~~

The diagram is a reference model. In practice, **warning** can be a condition rather than a state, or **Archived** and **Deleted** can be separated when resources are retained under retention rules. The crucial point is that **terminal state must rely on evidence**, not on issuing a delete command.

### State semantics

- **Ready:** environment meets usage conditions and has a valid lease.
- **Expiring:** nearing expiration or warning sent; not necessarily blocked yet.
- **Paused:** workloads halted per policy; some resources still exist and may incur cost.
- **DeletePending:** reclamation decided; checking permissions, dependencies, retention, and extension races.
- **Deleting:** revoking workloads, permissions, resource bindings, and resources.
- **CleanupFailed:** some resources could not be verified deleted; needs retry/escalation.
- **Deleted:** resources slated for deletion confirmed reclaimed or validly transferred to retention, and quotas reconciled.

An environment **does not return to Ready just because a user clicks Extend** once the controller enters an irreversible deletion step. The contract must clearly state the “still extendable” cutoff.

## 8. Self-Service API: Create, View Expiry, Extend, and Reclaim

Operations should be backed by a consistent contract across portal, CLI, Git/CI, and automation:

| API/action | Purpose | Key controls |
| --- | --- | --- |
| **Create** | Provision environment per profile with lease. | Actor, owner, quota, policy, idempotency. |
| **Get/List** | View status, `expiresAt`, resource summary. | Read permissions by team and data. |
| **ExtendLease** | Extend within limits; may require approval. | Owner/actor, max lifetime, budget, generation. |
| **Pause/Resume** | Reduce compute or wake if profile supports. | State, capacity, secrets, data integrity. |
| **RequestDelete** | Request early reclamation. | Destructive permissions, data retention, shared resources. |
| **CancelDeletion** | Cancel delete request only before point of no return. | Concurrency control, policy, and cleanup phase. |
| **GetCleanupRun** | Query step-by-step progress and cleanup evidence. | Auditing and limiting sensitive info. |

### Illustrative overview response

~~~json
{
  "environmentId": "orders-pr-217",
  "ownerTeamId": "team-checkout",
  "environmentClass": "testing",
  "status": "ready",
  "source": {
    "repositoryId": "repo-9821",
    "pullRequestId": 217
  },
  "lease": {
    "policyRef": "pr-preview-small/v1",
    "generation": 4,
    "readyAt": "2026-12-01T09:00:00Z",
    "expiresAt": "2026-12-02T09:00:00Z",
    "maxExpiresAt": "2026-12-08T09:00:00Z"
  },
  "resourceCount": 7,
  "canExtend": true,
  "links": {
    "status": "https://platform.example.org/environments/orders-pr-217",
    "catalog": "https://platform.example.org/catalog/orders-api"
  }
}
~~~

This is a hypothetical example; timestamps, IDs, and URLs are not real data. Avoid putting secrets, access tokens, or sensitive personal data into responses and audit logs.

## 9. Lease Extension: A Small Operation That Must Handle Races

A reviewer finishes testing at 08:59; the preview expires at 09:00. At the exact moment the reviewer clicks Extend, a cleanup worker scans expired environments. If deletion merely compares timestamps and executes, you can end up **extending successfully while still getting deleted**.

### Safeguard principles

1. **Every extension request has an actor and authorization.**
2. **Time bounds:** new `expiresAt` cannot exceed `maxExpiresAt` or active policy.
3. **State check:** accepted only while the environment has not crossed an irreversible deletion boundary.
4. **Concurrency control:** use generation/version or compare-and-swap in the authoritative state store.
5. **Revalidate before deleting:** the cleanup worker must verify lease and generation upon claiming execution.
6. **Audit:** record old/new `expiresAt`, actor, reason, and policy decision.
7. **Accurate reporting:** if extension fails because deletion already started, never show a success message.

### Pseudocode illustrating concurrency correctness

~~~text
ExtendLease(environmentId, expectedGeneration, requestedExpiry, actor):
  authorize(actor, "extend", environmentId)
  begin transaction:
    env = load_for_update(environmentId)
    require env.generation == expectedGeneration
    require env.status in {Ready, Expiring, Paused}
    require env.deleteClaim == null
    require requestedExpiry > env.expiresAt
    require requestedExpiry <= env.maxExpiresAt
    require policy_allows(actor, env, requestedExpiry)
    env.expiresAt = requestedExpiry
    env.generation += 1
    append_audit_event(...)
  commit
  return updated lease
~~~

This pseudocode only illustrates **transactional intent**. Implementation depends on the database and controller; if using distributed locks/leases, handle lock expiration and fencing properly. Do not rely on two processes “rarely running at the same time.”

### Do not extend by editing resource labels

A developer directly editing an `expiresAt` annotation on a namespace should not override authoritative decisions when the environment owns resources in other clouds/providers. Use the authorized API recording generation, and let the controller reflect data down to the appropriate resources.

## 10. Cleanup Triggers: Do Not Rely on a Single Trigger

An environment can outlive its need for many reasons:

| Trigger | Example | What must be verified |
| --- | --- | --- |
| **TTL expired** | Current time passes `expiresAt`. | Latest lease, grace, state, owner, and policy. |
| **PR merged/closed** | SCM sends webhook. | Repository ID, PR ID, real state from source, valid trigger. |
| **CI/test run finished** | Pipeline completion event. | Which run owns the environment, whether other consumers exist. |
| **Owner requests delete** | Developer clicks Delete. | Actor permitted and data deletable. |
| **Idle policy** | Environment has no defined activity. | Reliable idle signal, not mistaking background tests. |
| **Budget/capacity policy** | Temporary resources exceed published ceiling. | Priority policy, warnings, avoiding data impact. |
| **Security incident** | Credentials leaked or environment invalid. | Emergency permissions, revoke access first, audit, and investigation path. |

**Webhooks alone cannot guarantee cleanup.** PR close events can be dropped, duplicated, or arrive after a PR reopens. A **periodic reconciler** is needed to verify the source PR and `expiresAt`, then decide cleanup per policy.

### Events are not necessarily final truth

A webhook announcing “closed” should have its signature/origin verified and be cross-checked against repository/PR IDs and authoritative state if needed. Never treat an untrusted comment or matching branch name as authority to delete another team's environment.

## 11. Designing Reliable Schedulers and Reconcilers

A simple cronjob can find overdue environments and send delete requests, but **a reliable mechanism must inspect actual state and resources**.

~~~mermaid
flowchart TB
    T["Timer / PR event / owner request"]
    Q["Lifecycle queue / reconcile trigger"]
    REG["Environment registry + lease generation"]
    SCM["SCM / PR state"]
    POLICY["IAM + lifecycle policy"]
    CLAIM{"Atomic delete claim valid?"}
    PLAN["Build deletion plan + dependency checks"]
    WF["Cleanup workflow"]
    SOURCE["Runtime / Cloud / IaC / Secrets / DNS"]
    VERIFY{"Inventory, state, and policy verified?"}
    DONE["Deleted + quota reconciliation + audit"]
    RETRY["CleanupFailed + backoff + alert"]

    T --> Q --> REG
    REG --> SCM
    REG --> POLICY
    SCM --> CLAIM
    POLICY --> CLAIM
    CLAIM -->|"No / lease extended"| REG
    CLAIM -->|"Yes"| PLAN --> WF --> SOURCE --> VERIFY
    VERIFY -->|"Yes"| DONE
    VERIFY -->|"No"| RETRY
    RETRY -. "controlled retry" .-> Q
~~~

### Operational requirements

- **Idempotency:** duplicate events never accidentally delete different resources.
- **At-least-once safe processing:** re-running an already completed step preserves the right outcome.
- **State persistence:** worker crashes do not lose cleanup runs, resource IDs, or retry states.
- **Atomic claim/fencing:** two workers cannot delete and extend based on differing states.
- **Backoff and rate limits:** avoid storming cloud APIs with delete calls or destabilizing shared control planes.
- **Dead-letter/escalation:** after a reasonable failure count, transition to a state requiring human intervention.
- **Periodic reconciliation:** compare source registry with runtime/provider inventory to detect drift and orphans.
- **Observability:** log by `environmentId`, `cleanupRunId`, `requestId`, resource ID, and reason code.

**Do not treat “the scheduler ran on time” as sufficient.** The more important measure is whether expired environments are fully cleaned up, with right permissions, within target deadlines.

## 12. Clean Up by Resource Graph, Not by Name

A preview can include **dedicated**, **shared**, **external**, and **retained** resources. The controller should hold a **resource inventory/graph** instead of guessing resource names starting with `pr-217` and deleting everything.

~~~mermaid
flowchart TB
    ENV["Environment: orders-pr-217"]
    NS["Dedicated namespace / workloads"]
    DB["Dedicated PostgreSQL test DB"]
    DNS["Preview DNS / ingress"]
    IAM["Workload identity / grants"]
    VOL["PVC / storage"]
    OBS["Logs / test report references"]
    SHARED["Shared sandbox broker"]
    BACKUP["Retained backup / audit evidence"]

    ENV -->|"owns, delete"| NS
    ENV -->|"owns, delete per policy"| DB
    ENV -->|"owns, remove"| DNS
    ENV -->|"owns, revoke"| IAM
    NS -->|"owns, check deletion"| VOL
    ENV -->|"references, retention policy"| OBS
    ENV -. "consumer binding only" .-> SHARED
    DB -. "retained only when authorized" .-> BACKUP
~~~

A resource record should store:

- **`resourceRef`**: provider, account/project, region, type, and unique ID.
- **Owner environment/team** and **`shared`/`dedicated`/`retained`** classification.
- **Dependency edges**: which resources reference which.
- **Creation request/workflow ID** for deduplication and recovery.
- **Deletion action** supported, preconditions, and observed status.
- **Retention/backup constraints** plus authorized decision-makers.

### Rules for deleting shared resources

A shared broker may be serving both PR #217 and #218. When #217 expires, **revoke only credentials, queue namespaces, or consumer bindings belonging to #217** if appropriate—never delete the broker. Deleting shared objects requires a separate workflow checking **all consumers and ownership**, not one preview's expiration timestamp.

## 13. Cleanup Order: Safety First, Cost Optimization Second

There is no immutable deletion order for all systems, as dependencies can invert. However, a controlled process typically includes:

1. **Freeze lifecycle intent:** acquire deletion claim, record deletion reason and generation.
2. **Revalidate ownership:** verify environment, source PR, policy, shared bindings, and data.
3. **Block new access:** close ingress/routing or switch preview to an expired page; prevent new activity during cleanup.
4. **Stop workloads/jobs:** check for active critical tests or state-flushing procedures per contract.
5. **Revoke permissions:** revoke scoped tokens, IAM grants, sandbox credentials, and appropriate data access.
6. **Determine retention:** store required test/log/audit evidence per policy in a separate location.
7. **Delete resources by dependency:** compute/namespace, databases, queues, PVCs/storage, load balancers, IPs, DNS, secret bindings... in safe provider order.
8. **Verify from authoritative sources:** query runtime/cloud/IaC inventory to confirm slated resources are gone.
9. **Update quota/cost:** release quota reservations and record validly retained resources.
10. **Close lifecycle run:** set `Deleted` or `CleanupFailed`, audit, and notify owner.

### Why not delete the database first?

A workload may need to close connections and flush test data before deleting the database. Conversely, if the workload is untrusted, block network/identity first to stop further execution. **The deletion plan must follow the dependency graph, threat model, and data requirements**, not a rigid universal sequence.

### “Delete issued” differs from “cleaned up”

Cloud providers may return `Accepted` while the resource remains `Deleting`. DNS records may be deleted while external caches have not expired. Managed DBs may retain final snapshots/backups. Concluding `Deleted` must rely on **resource-appropriate verification contracts**, not just HTTP 2xx.

## 14. Data, Backups, Logs, and Evidence After Expiration

Deleting compute does not automatically resolve retention. There are at least four data categories:

| Data | Typically suitable handling | What must be decided |
| --- | --- | --- |
| **Synthetic test DB** | Can be deleted when preview ends. | Should fixture definitions or migration logs be kept? |
| **Processed production-derived data** | Per data policy, may need verified deletion. | Classification, usage purpose, retention, re-identification risk. |
| **Build/test reports** | Can retain results linked to PR for post-deletion review. | Lifespan, sensitive data, and storage location. |
| **Audit/security evidence** | Retain per regulations and organizational obligations. | Which data may be kept, who accesses it, integrity. |
| **Cloud snapshots/backups** | Delete, expire, or retain with justification per policy. | Owner, lifespan, encryption, and storage cost. |

**Do not use environment TTLs to bypass data retention or deletion obligations.** If a backup must be retained, transition it to a **`retained` state with its own owner and expiration**; the environment can terminate while the backup's cost/security record remains governed.

Conversely, **do not keep entire test databases indefinitely** just in case debugging is needed. Store schema/migration IDs, test results, and a reproducible synthetic seed instead of live data.

### Do not assume “delete” is irreversible

Providers may use soft-deletes, recovery windows, eventual deletion, or snapshots. The IDP must document actual behavior and access policies during the waiting period; if high-sensitivity data deletion is required, verify the source service's actual capabilities.

## 15. Kubernetes, Namespaces, and TTL: Understanding Primitive Limits

Kubernetes has helpful lifecycle tools, but **that does not mean namespaces vanish just because they have a TTL label**.

### `TTLAfterFinished` differs from environment TTL

Kubernetes provides a **TTL-after-finished controller** for **completed Jobs** (via `ttlSecondsAfterFinished`). It is **not a mechanism to auto-delete arbitrary namespaces or preview environments**. To enforce TTL on a namespace/environment, organizations need a controller, operator, workflow, or scheduler with proper authorization checks and cleanup logic.

~~~yaml
# Native Kubernetes example: cleans up a Job after completion.
# Does NOT clean up namespaces, DBs, DNS, or preview environments.
apiVersion: batch/v1
kind: Job
metadata:
  name: integration-test-pr-217
  namespace: orders-pr-217
spec:
  ttlSecondsAfterFinished: 3600
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: test
          image: example.org/testing/integration-runner:v1
          command: ["sh", "-c", "run-tests"]
~~~

This illustrative manifest must be adapted to real registries, images, and test commands. Job TTL mechanisms do not replace **environment expiration** or out-of-cluster resource verification.

### `OwnerReferences` and garbage collection

Kubernetes garbage collection can clean up dependent objects via proper **`ownerReferences`**, but has limits regarding scope, resource types, finalizers, and propagation policies. Never assume deleting a namespace always deletes all cloud resources, managed databases, or objects stuck on finalizers.

### Namespace deletion and finalizers

If a namespace stays in **`Terminating`**, an incomplete controller/finalizer, broken APIService, or stuck object may exist. **Do not blindly strip finalizers** just to turn a dashboard green: that can skip necessary cleanup and leave out-of-cluster resources behind. Inspect owning controllers, resource states, and remediation runbooks before destructive actions.

## 16. IaC, Cloud, and External Resources: Responsible Cleanup

In many IDPs, environments are provisioned via Terraform/OpenTofu, Pulumi, cloud APIs, operators, or managed services. If a workflow only deletes the Kubernetes namespace without reconciling **IaC state** and provider inventory, external resources will keep running.

### Safe IaC workflow

1. Bind environment ID and owner into the **logical stack/state identity** at provisioning time.
2. Record resource IDs after each apply/provision step.
3. Before destroy, verify scope, owner, account/region, and dependencies.
4. Generate an observable **deletion plan**; resources holding data require additional policies.
5. Execute destroy/update using a narrowly scoped identity.
6. Verify state and provider resources; handle eventual consistency.
7. Record validly retained resources and step-level errors.
8. Release quota after quota-tracked resources are reconciled.

### Avoid deleting via name-prefix search

Never run logic like “delete every resource whose name starts with `pr-217`” when accounts, teams, or regions could collide. Rely on recorded and verified **provider resource IDs + environment ownership**. Names should assist diagnostics, never serve as the sole proof of deletion rights.

### Terraform state is not the whole truth

IaC state describes resources managed by that state; resources can be manually altered or created by another controller. Thus, **reconcile desired state, state records, and observed provider inventory**. When drift occurs, do not delete resources with unverified owners just to make a cleanup run “succeed.”

## 17. Idempotency and Partial Failures During Cleanup

Cloud APIs can time out or return errors after executing deletion. Workers can crash between revoking IAM and deleting a database; cleanup events can arrive multiple times. That is why **cleanup must be a stateful workflow**, not a stateless script sequence.

| Scenario | Risk | Handling approach |
| --- | --- | --- |
| Delete API timeout | Unknown if resource was deleted. | Query observed state by resource ID before retrying. |
| Namespace deleted, DB still exists | Looks cleaned up, cost keeps accruing. | Resource-level conditions, `CleanupFailed`, and retry. |
| Two cleanup workers run concurrently | State conflicts, double quota release. | Claim/fencing and idempotent operations. |
| Resource already absent | Delete returns NotFound. | Can count as deleted after verifying exact identity/scope. |
| Provider rate limit | Delete request storm, instability. | Exponential backoff, jitter, concurrency caps. |
| Prolonged provider API outage | Resources stuck pending for hours. | Alerts, runbooks, retry budgets, and owner escalation. |
| Cleanup encounters shared resource | Accidentally deletes another consumer. | Dependency/ownership validation and separate policies. |
| Mandatory backup retained | Falsely flagged “orphan” or wrongly deleted. | Record retained asset with dedicated owner and TTL/retention. |
| Credentials revoked yet delete step needs them | Cleanup lacks permission to finish. | Use a dedicated, narrowly scoped controller identity for cleanup. |

### Per-resource status

A cleanup run can record:

~~~json
{
  "cleanupRunId": "cleanup-217-01",
  "environmentId": "orders-pr-217",
  "status": "cleanup_failed",
  "deletionReason": "lease_expired",
  "leaseGeneration": 4,
  "resources": [
    {"ref": "k8s:namespace/orders-pr-217", "status": "deleted"},
    {"ref": "cloud:db/db-217", "status": "deleting"},
    {"ref": "dns:record/pr-217", "status": "deleted"},
    {"ref": "iam:identity/preview-217", "status": "revoked"}
  ],
  "quotaReleased": false,
  "retryable": true,
  "supportRef": "team-platform"
}
~~~

Values are illustrative only. **Never mark `Deleted` while the DB is still `Deleting`** and fails verification criteria, unless a specific contract explicitly publishes how pending states are managed and reconciled afterward.

## 18. Preventing Races Among Extension, Deletion, and Recreation

Extend/Delete is not the only race. Users can reopen a PR while cleanup runs, or request a new environment with the same environment ID immediately after deletion.

### Situations that must be decided

1. **PR closed then reopened before `DeletePending`:** keep the old lease or require a new request?
2. **PR reopened while a database is still deleting:** provision fresh resources or change IDs?
3. **Same environment ID re-provisioned:** old resource IDs, URLs, and credentials may still be revoking.
4. **Extension request runs alongside cleanup worker:** which operation wins by generation/policy?
5. **Delete requested by one actor, then owner team changes:** how is the prior decision's authority handled?

### A safe design

- Separate **logical environment ID** from the specific provisioning **incarnation/generation**.
- An environment already in cleanup cannot be resurrected by editing `expiresAt`; to use it again, **create a new incarnation** when policy permits.
- Use fencing tokens/generations to stop old workers from overwriting new environment state.
- Reconcile URLs, DNS, credentials, and resource identities against the exact incarnation.
- Once Delete passes the point of no return, the Extend API must return a clear **conflict**, never success.

This is especially critical if users can click “Recreate preview” right after an old PR is closed and reopened.

## 19. Pause, Scale-to-Zero, or Delete?

**Immediate deletion** is not always the best choice. For previews reviewed on a schedule, pausing compute and waking it later saves recreation time; however, storage, databases, ingress, and permissions still need management.

| Option | When appropriate | Remaining responsibilities |
| --- | --- | --- |
| **Pause/suspend** | Environment has lease remaining, expected reuse soon. | Resources and secrets still exist; manage permissions, cost, data. |
| **Scale-to-zero** | Workload restarts quickly without losing needed state. | Databases, storage, load balancers, and cold starts may still cost or impact. |
| **Delete + recreate** | Environment can be rebuilt from templates, artifacts, and synthetic fixtures. | Rebuild time and review/test evidence to retain. |
| **Archive selected evidence** | Need test results and audits, not runtime. | Retention, access control, and evidence ownership. |
| **Retain by exception** | UAT/demo or justified verification, time-bound. | Approval, budget, new expiry date, policy recheck. |

**Idle is not a simple signal.** Zero HTTP requests do not prove an environment is idle: background CI jobs may run, long polling may occur, or reviewers may be analyzing logs. If using idle detection, define verifiable signals and exceptions.

### Do not let pause replace expiration policies

A `Paused` environment still needs **`expiresAt` and max lifetime**. Scaling to zero without ever deleting external resources still accumulates cost and risk.

## 20. Pre-Expiry Notifications and User Experience

A platform can clean up very efficiently yet still frustrate users if developers suddenly lose their environment mid-demo. TTL is a **product contract with users**, not merely a cost-saving mechanism.

### Information to display

| State | What the user should know |
| --- | --- |
| **Ready** | Time remaining, exact expiration, owner, cost/quota, and whether extension is possible. |
| **Expiring soon** | Warning milestone, impact, Extend button if permitted, and max lifetime policy. |
| **Extended** | New timestamp, who extended, reason if required, and remaining allowance. |
| **DeletePending** | Why it is being reclaimed, whether cancellation is possible, final check milestone. |
| **Deleting** | Current step, pending resources, how to view logs/cleanup run. |
| **CleanupFailed** | Which resources failed reclamation, who is handling it, where data remains. |
| **Deleted** | Completed, where required evidence resides, and whether quota was released. |

### Channels

Notifications can flow via portal, PR comment/status check, CLI, email, or chat per organizational choice. Avoid spam: send at meaningful milestones, batch info, and never post sensitive data into public channels.

**Warnings do not guarantee being read.** For high-risk resources or data needing retention, policy may require confirmation/approval before irreversible actions; for standard synthetic sandboxes, auto-cleanup per published TTL can proceed without a user reply.

## 21. Permissions, Auditing, and Security Boundaries

Someone authorized to deploy previews may not be authorized to delete shared resources, extend indefinitely, or keep data past allowed retention.

### Action-based authorization decisions

A typical check takes the form:

> **actor × action × environment instance × owner × resource/data scope × policy context**

| Action | Key controls |
| --- | --- |
| **Create** | Owner team, environment, quota, data policy, target. |
| **Extend lease** | Authorized actor, max lifetime, budget, reason, and version. |
| **Pause/resume** | Supported resources/profile, permissions, state, and data risk. |
| **Request delete** | Destructive permissions, dependencies, data retention, and owner. |
| **Force cleanup** | Governed emergency permissions, approval, and proper audit. |
| **View logs/evidence** | Viewing permissions, sensitive data protection, and cross-team isolation. |

### Controller identity differs from developer identity

Developers submit requests using personal or authorized automation identities; controllers execute using **machine identities** with least privilege scoped by environment/target. Do not let the UI use a shared cloud admin account for all requests. Every action needs auditing of actor, policy decision, request ID, controller execution ID, and resource references.

### During a security incident

If a preview running untrusted code leaks tokens or accesses unauthorized resources, security may need to **cut networking / revoke identities urgently** while preserving certain evidence for investigation. In such cases, approved security processes and legal holds can alter cleanup order; do not wipe all logs under normal TTL when forensic evidence is needed.

## 22. Measuring Success: Proper Auto-Cleanup Is Not Just Delete Success Rate

KPIs must simultaneously assess **cost/capacity**, **safety**, **developer experience**, and **workflow reliability**.

| Metric | Reference definition | Notes |
| --- | --- | --- |
| **Expired environment coverage** | Rate of ephemeral environments with valid owners, `expiresAt`, and policies. | Segment by profile and age. |
| **Cleanup timeliness** | Rate of due environments verified cleaned up within deadline. | Do not count merely issued delete commands. |
| **Cleanup completeness** | Rate of cleanup runs leaving zero deletable resources, or validly owned retained ones. | Reconcile out-of-runtime cloud resources. |
| **Cleanup failure rate** | Rate of runs entering `CleanupFailed` and causes. | Distinguish provider errors, permissions, and dependencies. |
| **Time to cleanup verified** | p50/p90 from valid trigger to `Verified Deleted`. | Separate queue, grace, provider wait, and retries. |
| **Orphan resource rate** | Resources lacking valid owner/environment/lifecycle. | Do not count validly retained resources as orphans. |
| **Quota recovery latency** | Time from cleanup verified until quota availability reflects accurately. | Avoid unreturned or prematurely returned slots. |
| **Extension conflict rate** | Rate of extensions failing due to races, permissions, or policies. | Guides UX and concurrency improvements. |
| **Accidental deletion incidents** | Unintended deletions or loss of needed data/tasks. | Critical safety metric; investigate every incident. |
| **Expired-resource spend** | Cost of overdue resources outside valid retention. | Billing can lag; requires attribution methodology. |
| **Developer DX** | Can users quickly find expiry, extend, or understand errors? | Combine telemetry and interviews. |

### Formula example

If in one week **120 environments reach deletion deadline** and **111 environments** are verified cleaned up within the target timeframe:

\[
\text{Cleanup timeliness}
=\frac{111}{120}\times100\%=92{,}5\%
\]

The remaining nine must be categorized: provider timeout, validly retained resource not transitioned properly, permission error, or lost event. **Never treat 111 successfully deleted namespaces as 111 clean environments** if databases, storage, or IAM remain.

### Separate value metrics from cost metrics

An overly short TTL policy reduces expired-resource spend but forces reviewers to recreate environments repeatedly, losing test state and increasing wait times. Conversely, an overly long TTL lowers recreations but raises cost and risk. Examine together:

- Rate of environments actually opened/used.
- Usage duration after `Ready`.
- Number of valid extensions and reasons.
- Cost per useful preview-hour or per successful review.
- Time to recreate after deletion.
- Incidents involving accidental deletion and data.

Do not optimize a single financial metric at the expense of engineering productivity.

## 23. Ownership and Support Workflows When Cleanup Fails

When an environment fails to finish cleaning up, who handles it? Answering “DevOps” is insufficient when resources span multiple systems.

| Component | Typical accountable owner | What must be in the runbook |
| --- | --- | --- |
| **Environment registry/lease API** | Platform product/capability owner. | Query state, generation, expired policy, request history. |
| **Provisioning/cleanup workflow** | Platform engineering. | Run ID, retries, resource graph, idempotency. |
| **Kubernetes/runtime resources** | Runtime/platform owner. | Namespaces, finalizers, controllers, quotas. |
| **Managed database/cloud** | Resource provisioning/infra owner. | Provider IDs, account/region, snapshots, deletion state. |
| **Data retention** | Application/data owner with security/compliance. | Keep/delete authority, backups, evidence, and recovery options. |
| **IAM/secrets/network** | Identity/security/network owners per contract. | Revoke access, audit, lingering permission risks. |
| **Billing and quota** | Platform/cost governance. | Unallocated spend, reservations, recovery. |
| **Application/test state** | Developer/service owner. | Tests to retain, fixtures, artifacts, and deletion impact. |

**Multiple roles may belong to one team**, yet owner and escalation metadata must attach to the capability/resource in the catalog or operational docs. If a resource has no known owner, never let a cleanup script guess from its name and delete it.

### A runbook for stuck cleanup

1. Inspect `environmentId`, `cleanupRunId`, deletion reason, and lease generation.
2. Confirm the action is authorized; check whether a valid extension or reopen just occurred.
3. List the resource graph and each resource's status at the source.
4. Check if resources have shared consumers, backups, or retention constraints.
5. Check provider errors, permissions, rate limits, finalizers, and IaC drift.
6. Choose safe retry, dependency repair, or audited escalated manual action.
7. Verify resources ultimately no longer exist or are governed as retained.
8. Reconcile quotas, inventory, and costs; write a postmortem if a systemic bug occurred.

**Never “resolve” `CleanupFailed` by manually editing status to `Deleted`** if resources remain without evidence.

## 24. End-to-End Scenario: PR #217 Closed, Webhook Lost

Suppose preview **`orders-pr-217`** is created at 09:00 on Dec 1 (UTC) with a 24-hour TTL. It has a namespace, test PostgreSQL, ingress/DNS, service account, volume, logs, and a binding to a shared sandbox broker. The PR closes at 16:00, but the webhook is lost.

### Initial configuration

~~~yaml
# Illustrative environment record; not a specific product schema.
environmentId: orders-pr-217
serviceId: orders-api
ownerTeamId: team-checkout
environmentClass: testing
profile: pr-preview-small
source:
  repositoryId: repo-9821
  proposalId: 217
lease:
  policyRef: pr-preview-small/v1
  generation: 4
  readyAt: "2026-12-01T09:00:00Z"
  expiresAt: "2026-12-02T09:00:00Z"
  maxExpiresAt: "2026-12-08T09:00:00Z"
resourceRefs:
  - ref: "k8s:namespace/orders-pr-217"
    ownership: dedicated
  - ref: "cloud:postgres/db-217"
    ownership: dedicated
  - ref: "dns:record/pr-217"
    ownership: dedicated
  - ref: "iam:identity/preview-217"
    ownership: dedicated
  - ref: "broker:sandbox-shared"
    ownership: shared-binding
~~~

### How a correct system operates

1. **On PR close:** if the webhook arrives, the controller verifies status in SCM and records an early cleanup request per policy.
2. **When the webhook is lost:** the periodic reconciler detects the PR is closed and generates the same idempotent decision, without spawning two independent cleanup runs.
3. **Before deletion:** checks lease generation, owner, data risks, and the shared broker binding.
4. **During cleanup:** blocks ingress, revokes identity, stops workloads, deletes dedicated resources in dependency order; removes only the binding to the shared broker.
5. **While database returns `Deleting`:** environment stays in `Deleting`/`Reconciling`; quota is not returned while the resource still counts against allocation.
6. **After verification:** namespace, DB, DNS, identity, and volumes are reconciled; reports/logs are retained or deleted per separate policy; quota releases accurately.
7. **If cloud API errors:** records `CleanupFailed`, retries with backoff, and alerts the platform owner when thresholds are crossed.

### What if the developer clicks Extend during deletion?

- If cleanup has not claimed the lease and it remains extendable, the Extend request can win via generation update.
- If the controller already claimed `DeletePending` or started deleting data, the Extend API must return a conflict / no longer extendable.
- If a preview is needed afterward, create a **new incarnation** per policy rather than resurrecting half-deleted resources.

Timestamps are for instructional purposes only. A real system must define exactly when grace applies and which action takes precedence when PR close occurs before TTL.

## 25. Suggested Pilot Process for an IDP

An organization does not need to build a complex multi-cloud orchestrator on day one. A **small pilot** can target one preview class with clear owners, TTLs, and resource inventories.

### Phase 1 — Discovery and baseline

- Pick a team creating many preview/test environments.
- Measure average lifespan, actual active usage time, abandoned cost, cleanup tickets, and permission errors.
- Identify resource types created outside Kubernetes, retention mechanisms, and owners.
- Capture requirements for notifications, extensions, and reviewing test evidence.

### Phase 2 — Policy and contract

- Select a profile with synthetic data, small quotas, and an appropriate TTL.
- Define `createdAt`/`readyAt`, `expiresAt`, max lifetime, grace, and extension conditions.
- Attach `ownerTeamId`, stable `environmentId`, `resourceRefs`, and policy version.
- Publish statuses, error codes, API/CLI/portal usage, and support.

### Phase 3 — Cleanup workflow and safeguards

- Integrate PR events and timers; include fallback reconciliation.
- Build a deletion plan by resource ownership; prevent deleting shared resources.
- Test IAM/secret revocation, cloud resources, and retained data.
- Test idempotency, timeouts, provider rate limits, and lease-extension races.

### Phase 4 — User trial

- Run with a pilot group, letting them extend/delete and view real status.
- Record whether environments were deleted unexpectedly or kept too long.
- Monitor cleanup completeness, resource leaks, and quota recovery latency.
- Improve policy/UX from real needs rather than optimizing delete counts alone.

### Phase 5 — Controlled expansion

- Add profiles for developer sandboxes, load tests, or demos once evidence suffices.
- Manage multiple runtimes/clouds with tested, owned adapters.
- Integrate catalog, cost reporting, auditing, and policy-as-code.
- Re-evaluate fairness, capacity, support levels, and platform operational cost.

~~~mermaid
flowchart LR
    DISC["Observe real usage duration"]
    POL["TTL/lease + policy + owner"]
    IMPL["Create, extend, expire, cleanup workflow"]
    TEST["Test races, lost events, shared resources, provider errors"]
    PILOT["Developer pilot + DX feedback"]
    MEASURE["Cleanup correctness, cost, quota, safety"]
    DECIDE{"Sufficient evidence to expand?"}
    GROW["Expand profiles and teams"]
    FIX["Fix contract and reduce risk"]
    DISC --> POL --> IMPL --> TEST --> PILOT --> MEASURE --> DECIDE
    DECIDE -->|"Yes"| GROW
    DECIDE -->|"No"| FIX
    FIX -. "iterate" .-> POL
~~~

## 26. Anti-Patterns to Avoid

| Anti-pattern | Why it is dangerous | Alternative design |
| --- | --- | --- |
| **Provisioning without a TTL.** | Environments and costs grow without bound. | Leases with owners and expirations from creation. |
| **Treating a TTL label as self-cleaning.** | No controller or ignores out-of-cluster resources. | Lifecycle controller + inventory/reconciliation. |
| **Relying solely on PR close webhooks.** | Events can be lost, duplicated, or out of order. | Event-driven triggers paired with periodic reconciliation. |
| **Deleting namespace then reporting Deleted.** | DBs, IPs, volumes, credentials may remain. | Resource graph and provider-side verification. |
| **Deleting all resources prefixed with PR ID.** | Name collisions or deleting shared resources. | Stable provider IDs, ownership, and dependency validation. |
| **Editing expiration directly in resource metadata.** | Bypasses auth/audit and creates competing sources of truth. | `ExtendLease` API with generation and policy. |
| **Infinite renewals via a Renew button.** | Previews become unoperated long-lived environments. | Max lifetime, budget, owner, and exception approvals. |
| **Counting only URL opens to detect idle.** | Kills background tests or active inspection without HTTP traffic. | Contracted idle signals, warnings, and grace periods. |
| **Auto-deleting all data at TTL expiry.** | Violates retention or loses necessary evidence. | Separate workload lifetime from data retention. |
| **Always keeping snapshots “just in case.”** | Accumulates cost and data risk. | Retention policies, owners, and dedicated lifespans. |
| **Unconditionally retrying create/delete.** | Duplicate resources or wrong deletions on provider timeouts. | Idempotency, state tracking, and read-before-retry. |
| **Releasing quota at `DeletePending`.** | Old resources stay alive, total allocation exceeded. | Quota reconciliation after verified cleanup. |
| **Flipping to `Deleted` to clear error alerts.** | Hides resource leaks and falsifies reports. | `CleanupFailed`, escalation, and evidence. |
| **One TTL for every class.** | Prematurely deletes demos/UAT or keeps unused previews too long. | Policy profiles per purpose and risk. |
| **No one operating cleanup.** | Workflows stall, nobody handles provider edge cases. | Capability owner, runbooks, and appropriate SLOs. |
| **Optimizing cost regardless of DX.** | Developers keep recreating, losing test state and time. | Measure usable preview time, cost, and feedback together. |

## 27. Case Study: Hundreds of Ephemeral Environments and Stuck Quotas

A company has six backend teams opening many PRs daily. The IDP supports creating previews with namespaces, managed PostgreSQL, DNS, and identities. Each preview receives a 48-hour TTL via a namespace annotation, while a cleanup script merely finds overdue namespaces and runs delete. The company faces these issues:

- 150 namespaces were recently deleted, yet cloud billing still shows many databases, IPs, and snapshots.
- A PR merged, but the webhook never arrived; the preview kept running for days.
- A developer extended from the portal while the cleanup job started concurrently, resulting in an “extended” message even as the namespace was deleted.
- A background test suite was deemed idle and killed mid-run.
- A shared broker was deleted because its name contained the PR ID, impacting two other environments.
- The quota ledger returned slots immediately upon issuing delete, while managed databases sat in `Deleting`.
- Security asked to keep certain incident-related evidence, yet the script wiped both logs and backups.

### Tasks

1. **Data model:** define required `environmentId`, `ownerTeamId`, source PR, `resourceRefs`, ownership, policy version, `expiresAt`, generation, and `cleanupRunId`.
2. **Time policy:** distinguish TTL from Ready, idle timeout, grace, max lifetime, PR-close trigger, and evidence retention.
3. **Race conditions:** design `ExtendLease` and cleanup claims so the same incarnation cannot both succeed extension and be deleted.
4. **Lost-event resilience:** how to combine SCM webhooks and a periodic reconciler?
5. **Resource graph:** classify namespace, DB, DNS, IAM, snapshots, and shared broker as delete/retained/shared-binding.
6. **Deletion sequence:** in what order should ingress closing, identity revocation, stopping jobs, retaining evidence, deleting resources, and verification occur?
7. **Partial failure:** when a database stays `Deleting` too long, what status does the controller report, and how does it retry/escalate?
8. **Quotas:** when are reservations/allocations released to avoid exceeding real limits?
9. **Idle detection:** how to avoid killing background test suites despite zero HTTP requests?
10. **Measurement:** select metrics for cleanup timeliness, completeness, accidental deletion, expired spend, and developer satisfaction.
11. **Ownership:** divide manual intervention responsibilities among platform team, security, data owners, infra/cloud, and developers.
12. **Pilot rollout:** list mandatory failure tests before enabling auto-cleanup for multiple teams.

### Reference solution direction

Separate an **authoritative environment registry** from namespace annotations; each environment has a lease generation, owner, and resource graph. The lifecycle controller verifies TTL/PR state, atomically claims deletion, and executes the dependency-ordered workflow. Shared brokers have only their bindings removed; evidence/backups are kept when valid retention applies under a dedicated owner. Cleanup runs stay `Deleting`/`CleanupFailed` until providers confirm. Quotas reconcile alongside inventory; webhooks are backed by periodic reconciliation. Developers get pre-expiry warnings, policy-bound `ExtendLease`, and support paths on conflicts.

**There is no universally optimal TTL duration.** Design must consider real usage duration, reproducibility, data, cost, and risk.

## 28. Implementation Checklist Before Enabling Auto-Cleanup

### Contract and data

- [ ] Stable environment ID and owner, with resource inventory and shared/dedicated relationships.
- [ ] Clear definitions of TTL anchor, `expiresAt`, max lifetime, grace, and retention.
- [ ] Policy profile/version, quotas, and audits per resource/environment.
- [ ] Create, view, extend, pause, and delete via authorized APIs.

### Races, automation, and reliability

- [ ] Concurrency-safe generation/claim for Extend and Delete.
- [ ] SCM webhooks verified and backed by fallback reconciliation.
- [ ] Cleanup supports idempotency, retry/backoff, state persistence, and failure escalation.
- [ ] Resource-level verification checks cloud DBs, LBs, DNS, secrets, and storage.
- [ ] Shared resources are never deleted while consumers remain; retained data has its own owner/expiry.
- [ ] Quotas release per policy only when resources are verified cleaned or validly classified as retained.

### Security and experience

- [ ] Extension/deletion permissions separated from deploy permissions; machine identities scoped.
- [ ] Mechanism to preserve evidence when incident/legal/security policies require it.
- [ ] Users know `expiresAt`, receive warnings, can extend, and see cleanup status.
- [ ] Cost reports include compute, managed services, storage, logs, and networking.
- [ ] Runbooks, support owners, metrics, and accidental-deletion tests are in place.

If safety conditions are not yet met, start in **report-only mode**: detect overdue environments, tag owners, propose cleanups, and validate mappings before automatically deleting real resources. Then enable auto-cleanup for a low-risk synthetic profile and expand based on evidence.

## 29. Takeaways

- **TTL is a usage contract**, not just an annotation or cron schedule; it needs clear owners, `expiresAt`, policy versions, max lifetimes, and extension conditions.
- **Do not equate environment lifetime with data retention.** Workloads can be deleted while selected evidence remains validly retained under its own owner and lifespan.
- **Automated cleanup must be multi-source and reconciled:** PR/webhooks, timers, and owner requests can all trigger; reconcilers catch lost events or drifted states.
- **Clean up by resource graph and ownership**, not by name prefixes or namespaces alone. Shared resources are never deleted because one consumer expires.
- **Extensions and deletions must prevent races** using generations/claims/fencing or equivalent transactional mechanisms; never report extension success once deletion passes the point of no return.
- **Issuing Delete is not Deleted.** Verify provider/resource state, handle partial failures, retry safely, and record `CleanupFailed` when items remain uncleaned.
- **Quotas, IAM, DNS, backups, and billing must reconcile** against actual cleanup outcomes. Prematurely releasing quotas can cause overruns or hide orphaned resources.
- **Pause/scale-to-zero does not replace expiration.** Data, storage, networking, and permissions may persist or keep incurring cost.
- **The IDP is an internal product:** pre-expiry notifications, authorized extensions, transparent status, support, and DX measurement matter just as much as cost savings.

**Self-review question:** A PR preview has passed its TTL, a developer just requested an extension, the cloud database is currently `Deleting`, and a backup must be retained for an incident investigation. Describe **the order of checking lease/policy, handling the race, revoking permissions, classifying data, cleanup status, quotas, and notifying the owner** so you neither falsely report extension success while destroying the environment nor leave orphaned resources alive indefinitely.
