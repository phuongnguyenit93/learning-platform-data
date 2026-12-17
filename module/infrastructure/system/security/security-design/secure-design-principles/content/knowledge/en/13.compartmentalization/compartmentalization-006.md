# Partitioning Workers and the Control Plane

## Learning Objectives

After this lesson, you can:

1. Distinguish the **control plane** from the **worker/data plane** (execution and data-processing components), stating the privileges and trust boundaries of each group.
2. Explain **compartmentalization** to limit damage when a worker is compromised, processes untrusted data, or fails.
3. Design separation of **identities, privileges, networks, compute resources, secrets, storage, queues, and infrastructure management rights** between workers and the control plane.
4. Identify paths that bypass controls: workers calling the Kubernetes API, editing policies or jobs, reading scheduler secrets, tampering with processing state, and cross-tenant access.
5. Apply deny-by-default, least privilege, defense in depth, and fail-secure error handling in a Kubernetes example and job-processing workflow.
6. Build tests and architectural decisions proving that a worker incident does not lead to taking over the control plane.

## 1. Why partition workers and the control plane?

A report-processing system has two functional groups:

- **Control plane** accepts authorized configuration and requests, verifies permissions, schedules work, and manages job states, policies, identities, or resource provisioning.
- **Workers** pick up assigned jobs, process data, call dependent services, and return results.

Workers typically process **less trusted input**: user-uploaded files, external URLs, document contents, tenant-submitted jobs, image/PDF libraries, or sandboxed code. Consequently, the likelihood of parser bugs, library vulnerabilities, or overload-inducing payloads is higher than in an orchestration-only service.

Suppose a worker is exploited via a file-parsing bug. If the worker shares the control plane's service account, secrets, and cloud privileges, an attacker can:

- Read the entire queue, forge jobs, or alter scheduling priorities.
- Query every tenant's data instead of only the assigned file.
- Call the Kubernetes API to create privileged Pods, view secrets, or alter deployments.
- Modify authorization policies, mint admin credentials, or disable auditing.
- Reach control dashboards, configuration databases, or key management systems.

An incident in **one data-processing job** then becomes a **platform-wide** incident.

**Compartmentalization** places components into bounded privilege and resource domains so that failure or compromise in one domain does not automatically grant control over the rest. The goal is **limiting blast radius**, not claiming any isolation mechanism is absolute.

> Core invariant: **Workers only execute authorized jobs within their required scope; workers must never define their own permissions, alter policies, or hold control-plane administrative authority.**

## 2. Understanding the concepts and boundaries accurately

### 2.1. Control plane does not mean only the Kubernetes control plane

In a product, "control plane" can mean the scheduler, job-issuance service, tenant-management service, policy service, or configuration API. In Kubernetes, the term also refers to the API server, scheduler, controller manager, and cluster-control components.

The two layers are related yet distinct. For example, an **application scheduler** running inside an ordinary Pod is still part of the *product's* control plane. Conversely, the **Kubernetes API server** is infrastructure control. During reviews, specify which control plane you mean and which credentials a worker can present to it.

### 2.2. Worker/data plane performs actual effects

A worker normally needs permission to:

- Read messages from an assigned queue or job set.
- Read only the relevant input data or tenant objects.
- Write results to a granted output location.
- Report completion/failure status to the orchestrator through an authorized API.

Workers **do not by default** need permission to alter deployments, list secrets across all namespaces, edit IAM, access system-wide backups, or self-approve new jobs.

### 2.3. Partitioning spans multiple dimensions

| Partitioning dimension | Example | What to prevent |
|---|---|---|
| **Identity** | Separate service accounts/roles for control API, scheduler, and each worker type | A worker credential becoming an admin credential |
| **Privileges** | Worker reads only queue and writes one output prefix | Accessing all resources or granting itself privileges |
| **Network** | Worker connects only to required broker, input/output services, and telemetry | Probing and directly calling admin APIs or control DB |
| **Data** | Jobs carry bounded tenant, object, and lifetime; data store re-verifies | Cross-tenant reads, leaking data copies |
| **Execution** | Non-privileged containers, suitable sandbox, syscall/capability limits | Escalating from a parser flaw to the node or sibling containers |
| **Resources** | CPU/memory/ephemeral storage quotas, concurrency caps, separate node pools when needed | One job starving control components of resources |
| **Lifecycle** | Ephemeral or post-job-revoked workers; approved images | Stale rights or orphaned processes continuing to operate |
| **Governance** | Who edits policies/secrets differs from job-execution identity | Workers or operators disabling controls themselves |

**Namespaces, containers, and private networks do not create complete security on their own.** Verify effective permissions, network reachability, and shared resources at the node/kernel/cloud layer.

## 3. Mapping architecture and trust flows

Consider a multi-enterprise report-export platform:

```mermaid
flowchart LR
    U["Tenant user"] -->|"HTTPS"| G["Public API"]
    G -->|"Authenticate + authorize"| C["Control plane: job service"]
    C -->|"Job ID + scope"| Q[("Queue / job store")]
    C -->|"Manage state"| M[("Metadata DB")]
    Q --> W["Report worker: dedicated identity"]
    W -->|"Granted input"| D[("Tenant data service")]
    W -->|"Scoped output"| O[("Private object storage")]
    W -->|"Result, job ID"| R["Result API: verify job"]
    R --> M
    P["Policy / identity service"] -. "Authoritative decision" .-> C
    P -. "Per-job check" .-> R
    K["Kubernetes / cloud control plane"] -. "Manage workloads via deploy identity" .-> C
```

Critical boundaries:

1. **User → control API:** verify caller identity and authorization to generate reports on that exact dataset. A client-sent `tenant_id` never proves permission.
2. **Control API → queue:** a message is only a **processing request**, not automatic proof of authorization. Provenance, integrity, and scope must be verified.
3. **Queue → worker:** the worker consumes only its assigned job type and cannot escalate from "reading a job" to "editing policies or other jobs."
4. **Worker → data:** the worker account needs tightly bounded permissions; the data service/DB must re-check tenant, object, and action scope.
5. **Worker → result API:** the worker reports results only for assigned jobs; the result API must not trust worker-supplied `status=approved` or `tenant_id` fields if they affect authorization.
6. **Worker → control infrastructure:** normally a worker **does not need** to read Kubernetes secrets or create/delete workloads. Calls to admin APIs must be blocked by appropriate IAM/RBAC and networking.

Notably, a compromised worker still holds its own legitimate worker credentials. Security controls must ensure **the worker's own credentials can cause only bounded impact**.

## 4. Threat analysis under a compromised-worker scenario

When threat modeling, assume an attacker already executes code with the worker process's privileges. Ask **where they can go from there**, not merely whether the worker has a sandbox.

| Assumed attack path | Condition creating the risk | Priority control |
|---|---|---|
| Worker calls API server to create Pods | Service account granted create pods/deployments rights | Omit that RBAC from workers; disable Kubernetes API token automount if unneeded |
| Worker steals scheduler secrets | Shared secrets or broad `get/list secrets` permission | Dedicated identities and secrets; restrict secret access, avoid shared env/files |
| Worker connects to control DB | Same subnet, broad network allows, reused DB credentials | Network segmentation, separate DB roles, DB authn/authz |
| Worker reads tenant B's data | Org-wide bucket/DB rights; tenant taken from message | Resource-scoped permissions; verify job scope from authoritative store |
| Worker spoofs another job's result | Result API checks only `job_id` and trusts body | Workload identity, job ownership, version, conditional state transitions |
| Worker alters policy config | Credentials hold IAM or policy-store admin rights | Separate control privileges; protect policy changes via dedicated workflow |
| Large job starves scheduler | Shared CPU/node/DB pools with no quotas | Resource quotas, concurrency limits, priority/resource isolation when needed |
| Worker tampers with logs/traces | Shared log-admin rights or lacks independent storage | Separate-privilege log/audit system; worker holds append/emit rights only |
| Worker exploits the node | Privileged container, `hostPath`/`hostNetwork`, or permissive runtime | Runtime hardening, drop capabilities, suitable sandbox/node pool |

These controls do not guarantee stopping every attack. For instance, a kernel escape or leaked cloud credential can cross container boundaries. Select controls commensurate with risk and **verify evidence at every layer**.

## 5. Start by classifying jobs and data

Not every worker needs the same level of isolation.

| Job type | Input | Involved resources | Suggested partitioning design |
|---|---|---|---|
| Transactional email | Payload built by trusted service, still validated | Templates, email provider, queue | Dedicated worker with limited send rights; no DB admin |
| Image thumbnailing | User-uploaded files | Image parser, input/output buckets | Process/container sandbox, network caps, quotas, object scope |
| Tenant report export | Queries and sensitive data | DB/data service, storage | Tenant/job scope, separated read/write rights, download URL checks |
| Running customer code | Untrusted code | CPU, RAM, filesystem, network | Stronger sandbox, syscall/egress restrictions, resource and time limits |
| Data migration | Internal code with broad impact potential | Database schemas, migration privileges | Separate privileged workflow, approvals, and audit; **never** regular job workers |
| Control-plane tasks | Creating jobs, changing quotas, pushing configs | Policy store, scheduler, IAM | Separate control identity and infra; avoid parsing untrusted files directly |

If one worker runs both an **untrusted file parser** and **DB-owner migrations**, putting it in a separate namespace solves nothing: the two task classes need **separated identities and privilege levels by architecture**.

## 6. Separating identities and privileges

### 6.1. Never share service accounts

Anti-pattern:

```text
control-api   -> service-account: platform-admin
report-worker -> service-account: platform-admin
migration-job -> service-account: platform-admin
```

When the worker is compromised, every `platform-admin` right becomes exposed. Better design:

```text
control-api   -> identity: job-control-api
report-worker -> identity: report-worker
image-worker  -> identity: image-worker
migration-job -> identity: migration-runner (JIT / dedicated scope)
```

Each identity may call only the APIs, read the secrets, and write the resources it truly needs. Avoid a shared cloud credential with `*` across the whole group.

### 6.2. Preventing escalation to the Kubernetes control plane

In Kubernetes, a ServiceAccount can authenticate calls to the Kubernetes API, yet **having a ServiceAccount does not automatically confer special RBAC rights**. Inspect `Role`/`ClusterRole`/`RoleBinding`/`ClusterRoleBinding`, any auxiliary grant mechanisms, and actually mounted tokens.

For workers that do not need the Kubernetes API:

- Never grant management rights on `pods`, `deployments`, `secrets`, `roles`, `rolebindings`, `serviceaccounts`, or `nodes`.
- Disable automatic ServiceAccount token mounting on the Pod when unneeded.
- Never pass kubeconfig, cloud admin keys, or control credentials via env vars, images, volumes, or job payloads.
- Separate deployment identities and policy-change mechanisms from workers.

**Note:** `automountServiceAccountToken: false` removes one credential source inside the Pod; it does not erase other credentials, establish network rules, or block all control-plane access if another mechanism grants privileges.

### 6.3. Secrets and data roles

A report worker may need to read one dataset and write one object to a private bucket. It does not need admin DB secrets, system signing keys, deploy credentials, or cluster-wide secret listing rights.

If one secret is shared by the control plane and workers, identity partitioning is merely cosmetic. Split secrets by workload, separate read/write rights, manage lifecycles/rotation, and keep secrets out of logs, errors, images, and messages.

## 7. Kubernetes example: worker without cluster control privileges

The illustrative example below places the report worker in the `workers` namespace with a dedicated ServiceAccount that does not automount Kubernetes API tokens. The container runs non-privileged with resource bounds.

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: report-worker
  namespace: workers
automountServiceAccountToken: false
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: report-worker
  namespace: workers
spec:
  replicas: 2
  selector:
    matchLabels:
      app: report-worker
  template:
    metadata:
      labels:
        app: report-worker
    spec:
      serviceAccountName: report-worker
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: worker
          image: registry.example.test/report-worker:1.0.0
          imagePullPolicy: IfNotPresent
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop:
                - ALL
          resources:
            requests:
              cpu: "100m"
              memory: "128Mi"
            limits:
              cpu: "500m"
              memory: "512Mi"
```

Important notes:

1. This is an **illustrative manifest**. The image must support running non-root with a read-only root filesystem; if temporary files are needed, mount a bounded writable volume (e.g., `emptyDir`) with quotas/resource limits.
2. The example intentionally **creates no RoleBinding** for the worker ServiceAccount. Still audit pre-existing bindings, admission policies, node configs, and linked cloud accounts.
3. Container hardening closes several escalation paths, yet does not build an absolute sandbox against kernel escapes or container-runtime bugs.
4. No secret variables or cloud IAM roles appear here; if added later, review them against the **worker's strict scope**.
5. Relying on `imagePullPolicy` or tags does not guarantee artifact integrity. In strict environments, require image digests, approved registries, and supply-chain verification.

### 7.1. Do not confuse RBAC with external system permissions

Kubernetes RBAC primarily governs actions against the **Kubernetes API**. It does not restrict database, bucket, broker, or SaaS API rights on its own. A worker with zero RBAC can still read every bucket if bound to an overly broad cloud IAM role. Checklists must therefore verify **both privilege domains**.

### 7.2. Never rely solely on default namespaces as a trust boundary

Namespaces organize resources and scope many policies, yet are not complete security sandboxes. Pods can share nodes, share kernels, communicate across namespaces if unrestricted, or reach cloud resources through shared permissions. For untrusted code or high risk, consider dedicated node pools, supported runtime sandboxes, or more strongly isolated execution architectures.

## 8. Network isolation: open only required connections

Suppose the report worker only needs to reach the queue on TCP `5672` in namespace `messaging`. Paths to the Kubernetes API, control API, or control database unneeded for its work should be blocked.

The `NetworkPolicy` sample below applies **default-deny ingress and egress** for `app=report-worker` Pods, then permits egress only to properly labeled broker Pods:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: report-worker-restricted
  namespace: workers
spec:
  podSelector:
    matchLabels:
      app: report-worker
  policyTypes:
    - Ingress
    - Egress
  ingress: []
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: messaging
          podSelector:
            matchLabels:
              app: task-queue
      ports:
        - protocol: TCP
          port: 5672
```

This is a **single-connection illustrative rule**, not a complete policy for a report-export system. Real deployments may also need DNS, object storage, telemetry, and data services. Explicitly allow those paths as needed—never open `0.0.0.0/0` as a quick fix when Pods lose connectivity.

### Understanding the limits of this example

- The CNI must support **NetworkPolicy**; otherwise the YAML declaration may enforce nothing.
- Allow rules targeting the same Pod combine as a **union**. Another policy can open extra egress even when this policy lists only the broker.
- Selectors rely on labels; wrong labels or a control plane allowing arbitrary label edits can alter permitted sources/destinations.
- Traffic via Services, DNS, nodes, host networking, and cloud APIs can behave differently per platform/CNI; test real runtime paths.
- `NetworkPolicy` does not check **operation-level authorization** once connected; brokers and workers still need authentication/authorization.
- Never infer from blocked egress that a worker no longer holds broad cloud IAM or Kubernetes RBAC privileges.

### Testing from multiple vantage points

Test legitimate worker-to-broker connectivity (positive test), unneeded paths to the control API / metadata DB / Kubernetes API (negative tests), unauthorized Pods trying to reach the worker, and verify policies do not break essential DNS/telemetry.

Run tests only in authorized namespaces/environments; avoid scanning networks or altering production policies without a recovery plan.

## 9. Jobs/queues are an authorization boundary, not "proof of trust"

A message may contain:

```json
{
  "job_id": "export-42",
  "tenant_id": "tenant-a",
  "resource_id": "orders-2026-11",
  "action": "report:export",
  "approved": true
}
```

**Never trust `tenant_id` and `approved` merely because a message came from an internal queue.** If the API, broker, or another publishing workload is compromised, the worker can receive forged requests to export unauthorized data.

A sounder approach:

1. Control API verifies **the user and authorization to create the job**, persisting the job record in an authoritative store.
2. Queue messages carry only the **job identifier** and minimal routing metadata—no credentials or unnecessary sensitive data.
3. Worker fetches the **authoritative record** by job ID and checks which worker kind, tenant, action, and resource it authorizes.
4. Worker uses its own identity to access bounded data; the data service also enforces worker privileges and scope.
5. When writing output, the worker can write only to the job's assigned path/bucket or tenant prefix; Result API verifies state transitions and report provenance.
6. Canceled, expired, or completed jobs honor their states; retries are idempotent and never silently widen privileges.

Looking up the job record alone will not stop a compromised worker that bypasses code checks. Therefore **IAM, DB roles, storage policies, and network controls** must restrict privileges outside the worker.

## 10. Python illustration: authorizing against an authoritative job record

This example focuses on a **policy predicate** at the worker. A job record fetched from a trusted store binds worker identity, action, tenant, object, and expiration. Queue payloads are used solely to pick `job_id`, never as proof that `approved=true`.

```python
from dataclasses import dataclass
from datetime import datetime, timezone


@dataclass(frozen=True)
class WorkerIdentity:
    workload_id: str
    authenticated: bool
    worker_kind: str
    permissions: frozenset[str]


@dataclass(frozen=True)
class JobRecord:
    job_id: str
    worker_kind: str
    tenant_id: str
    resource_id: str
    action: str
    status: str
    expires_at: datetime
    cancelled: bool = False


def may_execute_job(
    worker: WorkerIdentity,
    job: JobRecord | None,
    *,
    now: datetime,
    job_store_available: bool,
) -> bool:
    # Never take authorization conditions from sender-declared queue payloads.
    if not job_store_available or job is None:
        return False
    if not worker.authenticated or not worker.workload_id:
        return False
    if not job.job_id or not job.tenant_id or not job.resource_id:
        return False
    if job.cancelled or job.status != "QUEUED" or now >= job.expires_at:
        return False
    if worker.worker_kind != job.worker_kind:
        return False
    if job.action not in worker.permissions:
        return False
    return True
```

This model is **not yet enough** to grant access to an arbitrary tenant. In production, also ensure:

- Job records are created by the control API only after valid identity/permission checks.
- Worker accounts can query only **records belonging to their queue and assignment**, or a job service issues scoped capabilities.
- Data service/DB enforces **tenant, resource, and action** from authoritative sources; never accept arbitrary `tenantId`.
- Transitions from `QUEUED` to `RUNNING` are atomic or lease/claim-protected so multiple workers do not reuse one grant to duplicate side effects.
- Cancellations, policy changes, expirations, and data versions are checked per business rules.
- A compromised worker cannot use its own credentials to read arbitrary tenants directly or tamper with job records.

### Unit testing critical scenarios

```python
from datetime import timedelta


def fixtures():
    now = datetime.now(timezone.utc)
    worker = WorkerIdentity(
        "report-worker-01", True,
        "report", frozenset({"report:export"})
    )
    job = JobRecord(
        "export-42", "report", "tenant-a", "orders-42",
        "report:export", "QUEUED", now + timedelta(minutes=10)
    )
    return now, worker, job


def test_valid_job_matches_worker_kind_and_action():
    now, worker, job = fixtures()
    assert may_execute_job(
        worker, job, now=now, job_store_available=True
    )


def test_worker_cannot_upgrade_action():
    now, worker, job = fixtures()
    different = JobRecord(
        job.job_id, job.worker_kind, job.tenant_id, job.resource_id,
        "platform:grant-role", job.status, job.expires_at
    )
    assert not may_execute_job(
        worker, different, now=now, job_store_available=True
    )


def test_job_expired_or_cancelled_is_rejected():
    now, worker, job = fixtures()
    expired = JobRecord(
        job.job_id, job.worker_kind, job.tenant_id, job.resource_id,
        job.action, job.status, now - timedelta(seconds=1)
    )
    cancelled = JobRecord(
        job.job_id, job.worker_kind, job.tenant_id, job.resource_id,
        job.action, job.status, job.expires_at, cancelled=True
    )
    for candidate in (expired, cancelled):
        assert not may_execute_job(
            worker, candidate, now=now, job_store_available=True
        )


def test_missing_job_store_fails_closed():
    now, worker, job = fixtures()
    assert not may_execute_job(
        worker, job, now=now, job_store_available=False
    )
    assert not may_execute_job(
        worker, None, now=now, job_store_available=True
    )
```

**Limitations of the example:** these tests verify only the pure predicate function—not workload authentication, real record lookups, broker protocols, leases, DB transactions, or IAM. Integration tests using **real worker credentials** are required to prove the worker cannot read out-of-job data or call control APIs without permission.

## 11. Partitioning by tenant: choosing the right isolation tier

A multi-tenant platform must evaluate **two independent partitioning axes**: workers vs control plane, and tenant A vs tenant B.

| Option | Model | Advantages | Risks / trade-offs |
|---|---|---|---|
| **Shared worker pool** | Multiple jobs/tenants execute inside the same worker service/cluster | Resource-efficient, simple ops | A compromised worker may hold credentials or memory spanning multiple tenants |
| **Workers/pools per tenant cohort** | Dedicated resource groups by risk tier or customer group | Bounds blast radius to a cohort | More policies, idle capacity, complex configuration |
| **Ephemeral per-job workers** | Spin up a Pod/sandbox per job, then destroy | Limits lifetime, allows per-job credentials | Startup latency, lifecycle management, pod-escape defense, scheduler privileges |
| **Strongly separated clusters/node pools or environments** | High-risk workloads use separate infrastructure boundaries | Cuts certain escalation and noisy-neighbor vectors | Cost, observability, ops, patching, and connection-management complexity |

**Do not apply one model to every customer.** Base decisions on data sensitivity, code/file untrustworthiness, compliance mandates, risk appetite, job volume, and incident response capability.

### Never treat `tenant_id` in a job as a security boundary

If a worker uses a credential that can read every object and merely filters with `WHERE tenant_id = ?` in code, a bug or compromised worker can skip the condition. Consider:

- Data roles with bounded privileges, and DB RLS when properly configured and tested.
- Bucket/prefix policies or capabilities bounded by time and resource.
- Accounts separated by worker kind or tenant group for sensitive data.
- Scoped operations verified at the data service, never relying solely on queue fields.

When using PostgreSQL RLS, verify the app role **lacks bypass rights** and tenant context is set safely per transaction. A tenant-only RLS policy does not automatically enforce **per-document** or per-action permissions.

## 12. Partitioning data and secrets

### 12.1. Inputs and outputs need distinct policies

An image worker may need to read input files and write thumbnails, yet should not have permission to delete original source files. A report worker needs to write to a private bucket, yet must never mark objects public unless business rules explicitly permit it.

A useful pattern:

```text
Input service  --[read, scoped by job]--> Worker
Worker         --[write, scoped by job]--> Output storage
Control API    --[issue authorized download]--> Client
```

Output files need **owner, tenant, retention period, download authorization, and deletion workflows**. If downloads use short-lived signed URLs, the URL is a capability to protect like a credential; it does not reflect subsequent permission revocations while still valid unless an explicit revocation mechanism exists.

### 12.2. Keep control secrets out of workers

Never place into worker images/containers:

- Kubeconfigs or tokens with `cluster-admin` privileges.
- Shared cloud access keys with account-wide IAM admin rights.
- Private keys signing system-wide user tokens.
- Credentials reading metadata DBs or policy stores with edit/approve rights.
- DBA passwords or backup keys able to decrypt every tenant's data.

Even if a secret is mounted read-only, **the worker process can read it** if compromised and filesystem permissions allow. Mount only required secrets, keep scope and lifetime minimal, and avoid sharing with the control plane.

## 13. Resource limits and preventing cascading outages

Compartmentalization does not only block unauthorized reads/writes. A buggy compression job can consume all CPU, RAM, disk, or DB connections, preventing the scheduler from dispatching new jobs and degrading other tenants.

### Limits to consider

1. **CPU/RAM/ephemeral storage:** appropriate requests/limits; mechanisms to kill over-budget jobs and handle OOM or timeouts.
2. **Concurrent jobs:** cap worker concurrency, threads, queue depth, retries, and backoff.
3. **Dedicated resource pools:** keep untrusted-input workers away from critical control components; consider separate node pools/priorities/taints/tolerations with realistic capacity plans.
4. **DB/HTTP connection pools:** workers must never exhaust connections needed by the control API to recover.
5. **Dead-letter queues and retries:** poison messages must not loop forever, repeat side effects, or starve legitimate jobs.
6. **Rate/size limits:** bound file sizes, parser timeouts, record counts, and job-creation rates per tenant.

Container resource limits alone do not block every DoS: Pod counts, shared I/O, network bandwidth, kernel resources, and downstream services can still saturate. Test **noisy-neighbor** cases and load-shedding when one tenant abuses resources.

### Protecting the control plane itself when workers misbehave

An operational invariant to define: even if the entire worker pool is OOM-looping or the queue fills with failing jobs, **control APIs continue accepting admin requests, observing status, and halting jobs per policy**. That requires dedicated capacity, bounded connections, and independent observability.

## 14. Change control, autoscaling, and deployment privileges

In autoscaling architectures, something needs permission to **create worker Pods** or scale replicas. That privilege belongs to a **trusted controller/scheduler**, never individual workers.

| Component | Privileges to review | Common mistake |
|---|---|---|
| Worker | Claim assigned jobs; read/write narrowly scoped data | Holding `create pods` or Deployment edit rights allowing self-escalation |
| Application scheduler | Enqueue job requests, update state per policy | Trusting client payloads and launching privileged workloads |
| K8s controller/autoscaler | Scale resources within assigned bounds | Sharing a `cluster-admin` token with workers |
| CI/CD deploy identity | Deploy approved artifacts to allowed namespaces | Granting unchecked IAM or `NetworkPolicy` edit privileges |
| IAM/policy administrator | Define privileges and trust relationships | Same identity able to edit policies and delete audit logs |

Each service does not necessarily require its own cluster, yet privileges that **change the rules of the game** (creating privileged Pods, editing access policies, altering network policies, minting credentials, disabling audits) must stay separated from data-processing identities.

Whenever adding workers, changing images, queues, or cloud permissions, review the **before/after attack surface**: what new listeners appear, which policies widen, which secrets are granted, who can submit jobs, and whether the control plane remains independent.

## 15. Fail-secure error handling

A component failure must never turn into new permissions:

| Failure | Never do | Expected behavior |
|---|---|---|
| Job store times out | Trust `tenant_id` and `approved=true` in queue message to proceed | Pause/requeue job per policy; do not read out-of-scope data |
| Policy service unresponsive | Convert `UNKNOWN` into `PERMIT` | Perform no sensitive side effects; log safe failure event |
| Workload credential expires | Fall back to static cloud admin key | Refresh from authorized identity source or halt task |
| Duplicate queue retry | Process repeatedly "because it came from an internal broker" | Lease/idempotency, state guards, prevent duplicate side effects |
| Control plane loses worker link | Open all ports immediately to debug | Use predefined diagnostic channels, temporary rights, and auditing |
| Mandatory audit unavailable | Disable logging and keep executing sensitive work | Halt or route to an approved durable audit channel |
| Worker image fails non-root | Set `privileged: true` "to make it run" | Fix image/volumes properly and audit required permissions |
| NetworkPolicy blocks needed egress | Change rule to allow all destinations | Allow only specific required DNS/endpoints with verified access evidence |

One trade-off to balance: fail-secure behavior can lower worker-pool availability during outages. Therefore design **backpressure, controlled retries, durable queues, and explicit state recovery**, rather than skipping authorization on errors.

## 16. Testing partitioning: assuming a worker is compromised

Testing should do more than verify a worker handles valid jobs. Run tests using the **credentials and network connectivity the worker actually holds in runtime**, then verify what it is **forbidden from doing**.

### Suggested test matrix

| ID | Scenario | Acceptance outcome |
|---|---|---|
| W01 | Worker calls Kubernetes API to list control-namespace secrets | Unauthorized; cannot read secrets |
| W02 | Worker attempts to create a Pod, edit a Deployment, or edit a RoleBinding | Kubernetes RBAC/admission blocks unauthorized action |
| W03 | Worker deployed without needing an API token | No unneeded ServiceAccount token automounted |
| W04 | Worker uses its credential to call admin control APIs | Cannot alter policies, quotas, other jobs' states, or grant rights |
| W05 | Worker attempts to read scheduler secrets/metadata DB | Denied by network and/or IAM/DB privileges |
| W06 | Worker exporting tenant A report attempts reading tenant B data | Data service/DB/storage denies; zero B data returned |
| W07 | Queue payload tampers with `tenant_id` or `approved=true` | Worker never treats payload as authorization proof; checks authoritative job record |
| W08 | Valid job ID not assigned to this worker kind | Worker cannot claim/execute wrong job type |
| W09 | Canceled/expired job or policy-revoked permission | Produces no out-of-scope results |
| W10 | Duplicate message delivery; concurrent workers claim same job | No invalid state transitions or duplicate side effects |
| W11 | Job result spoofs `job_id` of another tenant | Result API denies update outside assignment/scope |
| W12 | Worker attempts writing output outside granted bucket/prefix | IAM/storage policy blocks operation |
| W13 | Worker attempts calling unapproved control network endpoints | Network boundary blocks per effective policy |
| W14 | Worker exhausts CPU/RAM and temp storage | Bounds and termination trigger; control plane stays recoverable within targets |
| W15 | Failing job retries continuously | Backoff, retry caps, and dead-letter path work properly |
| W16 | Job store/policy unavailable | Worker never self-authorizes sensitive jobs |
| W17 | Worker container compromised in isolation drill | Holds no control/DB-owner credentials; blast radius matches design |
| W18 | CNI does not enforce NetworkPolicy or another policy widens access | Detects assumption mismatch; never declares PASS from YAML alone |
| W19 | Worker image or ServiceAccount changed in release | Security review catches new privileges, listeners, or secrets |
| W20 | Rollback after worker/queue/IAM change | Temporary permissions, credentials, jobs, and network rules reverted/revoked per plan |

### Evidence for each test

Results must separate **expected** from **actually observed**:

```text
TEST_ID: W06
ENVIRONMENT: isolated staging / synthetic data
BASELINE: report worker holds tenant-a job; tenant-b has separate data
IDENTITY: real workload identity of report-worker
ENTRY_POINT: data service / object storage per architecture
ACTION: attempt reading tenant-b data or out-of-job object
EXPECTED: denied; zero tenant-b data in output/logs
OBSERVED: <fill after execution>
SIDE_EFFECT: <DB/queue/storage state post-test>
EVIDENCE: <policies, redacted logs/traces, test output>
RESULT: <PASS/FAIL>
OWNER: <accountable owner>
```

**Never record PASS without running the test**, never use production credentials in experiments, and never intentionally exploit live customer-serving hosts/nodes to verify isolation. Conduct penetration or fault-injection exercises only in authorized environments with recovery plans.

### Distinguishing which layer blocked an action

- A Kubernetes API `403` confirms that specific request was rejected by RBAC/admission or another mechanism, yet verify the subject and exact request.
- `Connection refused` or `timeout` reflects only the probed network path; it does not prove the identity lacks all application-layer privileges.
- A worker lacking mounted secrets yet holding a cloud role able to read secrets elsewhere is not properly isolated.
- A `NetworkPolicy` committed in Git while the CNI ignores it or another policy permits traffic provides **zero proof of network blocking**.

## 17. Practical scenario: multi-tenant document conversion platform

A SaaS lets customers upload PDFs for conversion into searchable content. Currently:

- An API receives files, creates jobs, and stores tenant metadata.
- Workers run a third-party PDF parser library.
- Scheduler and workers share a namespace and share the `document-platform` service account.
- That service account holds `list secrets`, `create pods`, and `update deployments` for easy debugging.
- Both scheduler and workers share one database credential able to write all tenant tables.
- Workers have network reachability to the Kubernetes API, secret store, control DB, and object storage.
- There are no limits on file size, concurrent jobs, or retries.

### Questions

If a malicious PDF gives a worker arbitrary code execution, which assets can the attacker reach? Which privileges must be removed first? Can conversion keep working without granting workers cluster-control permissions?

### Suggested analysis

| Weakness | Risk | Architectural decision |
|---|---|---|
| Shared service account | Worker holds scheduler privileges | Create dedicated service accounts; strip Pod-create and deployment-edit RBAC from workers |
| Shared DB credential | Access to all tables/tenants | Task-scoped DB roles; data service checks job scope; consider RLS if model fits |
| Worker sees control-plane secrets | Compromise of control keys/credentials | Do not mount and deny read access; rotate previously exposed secrets |
| Broad egress | Worker reaches control APIs and external endpoints | Default-deny with necessary allowlists; verify runtime and workload identity |
| Untrusted file parser | Library bug can break out of process | Run non-root, drop capabilities/syscalls, sandbox/node pool matched to risk |
| No quotas | Single job triggers DoS affecting scheduler and tenants | Cap CPU/RAM/storage, concurrency, file size, execution time, and retries |
| Queue trusts `tenant_id` in message | Worker emits cross-tenant output | Authoritative job record; scope enforcement at data service/storage |
| No change control | New release silently widens rights or endpoints | Diff before/after privileges/IaC/runtime; run tests W01–W20 |

### Target design

1. Control API accepts requests, checks permissions, records tenant-bound jobs, and grants a bounded execution scope.
2. Only the scheduler/controller may spawn Pods when dynamic workers are needed; individual workers hold zero workload-management rights.
3. Report/PDF workers receive `job_id`, fetch authoritative context, read only their exact input, and write only their exact output.
4. File-processing containers are hardened with resource limits; for high-untrust workloads, add stronger isolation tiers as needed.
5. DB, object storage, and network policies bound resources reachable by worker credentials, even if worker code is compromised.
6. Result API verifies worker identity, job assignment, and atomic/idempotent state transitions.
7. Each release checks privilege drift, network paths, secrets, and recovery when a worker pool fails.

### Advanced questions

- If the worker lacks Kubernetes RBAC yet holds a secret connecting to the control DB to edit job states, is partitioning sufficient? **No.** Application-level control authority can still be hijacked.
- If the worker is network-isolated yet holds a bucket credential reading every tenant, how well is blast radius contained? **Not as intended.** Network isolation does not replace data permissions.
- If scheduler and workers use separate service accounts yet share nodes running `privileged`, what risk remains? **Container escape / kernel or node compromise** must be evaluated.
- If the policy engine fails mid-job, should the worker fall back to the self-declared tenant context? **No.** Follow designed authorization/lease policies and halt safely when permission cannot be proven.
- Does a worker pool processing solely public data need a dedicated cluster? **Not by default.** Isolation level should follow the risk model and cost.

## 18. Recording architectural decisions (ADR)

> **ADR-SEC-COMP-006 — Partitioning workers and the control plane**
>
> **Context:** Workers process partially untrusted customer files and data; currently they share identities, privileges, and part of compute resources with the scheduler/control API.
>
> **Goal:** If a worker is compromised, the attacker cannot use its identity to alter policies, spawn privileged workloads, read control secrets, or access data outside its granted job and tenant.
>
> **Options:** (A) Separate service accounts and firewalls only; (B) Separate identity/RBAC/IAM, network, job scope, and runtime within a shared cluster where appropriate; (C) Dedicated clusters/node pools or specialized sandboxes for every job.
>
> **Decision:** Choose B as baseline, evaluating C for parsers or untrusted code and high-risk data. Control plane manages policies and jobs; workers execute only assigned scopes. Do not mount Kubernetes API tokens or grant admin RBAC when workers do not need them.
>
> **Complementary defenses:** Tenant/job-scoped data service and storage policies, egress limits, runtime hardening, quotas, independent auditing, and separated deploy/policy rights.
>
> **Failure mode:** Without a valid job record/authorization, process no sensitive data; policy/queue errors never auto-grant access. Retries must be bounded and idempotent.
>
> **Trade-offs:** More identities, network rules, secrets, and tests; added ops overhead and cold-start latency for isolated workers. Gains smaller blast radius and blocks control-plane takeover from malicious jobs.
>
> **Evidence:** Matrix W01–W20 run with real identities in test environment; reviews of RBAC/IAM, runtime networking, job store, tenant isolation, resource exhaustion, and rollback.
>
> **Residual risks:** Kernel/CNI flaws, overly broad IAM config, collusion, policy drift, mis-mounted secrets, and uninventoried data paths. Assign owners and change-triggered reviews.

A strong ADR specifies **which paths must remain blocked even when a worker is compromised**, rather than merely writing "place workers in a separate namespace."

## 19. Pre-release review checklist

- [ ] Distinguished application control plane, Kubernetes/cloud control plane, and actual worker/data planes.
- [ ] Trust-boundary diagram spans user/API through queues, workers, data services, storage, and control privileges.
- [ ] Each worker type has its own service account / workload identity; no admin credentials shared with the scheduler.
- [ ] Workers lack permissions to create/patch Pods/Deployments, edit IAM, rolebindings, policies, or read control-plane secrets unless explicitly justified.
- [ ] Kubernetes API tokens, kubeconfigs, cloud admin keys, and control private keys are not mounted into workers unnecessarily.
- [ ] Audited both RBAC **and** cloud IAM, DB, broker, object storage, and secret manager rights.
- [ ] Workers read/write data only within job/tenant/resource bounds; cross-tenant and out-of-job tests exist.
- [ ] Queue payloads are never treated as proof of approval; authoritative job records/grants are checked.
- [ ] Result API verifies worker identity, assignment, state, and version before writing results.
- [ ] Retries and concurrency have limits, leases/claims, idempotency, and atomic state guards.
- [ ] Network isolation permits only needed flows; CNI, labels, merged policies, and runtime connectivity are verified.
- [ ] Containers run with minimal privileges; non-root, syscalls/capabilities, filesystem, and sandbox tier match risk.
- [ ] Resource limits, quotas, job size caps, concurrency limits, timeouts, retry caps, and noisy-neighbor controls exist.
- [ ] Control plane retains capacity and authority to halt/recover worker pools during mass job failures.
- [ ] Data secrets and control secrets are separated with rotation/revocation; audits exclude credentials.
- [ ] Missing policies/job store/credentials or unclear decisions cause safe worker halts without falling back to broad privileges.
- [ ] Tests attempt calling Kubernetes API, control DB, secret manager, and out-of-scope data/storage using the worker's identity.
- [ ] Evidence verifies final side effects, not just `403`/timeouts or YAML policies.
- [ ] Reviewed privilege additions after image updates, new workers/queues, migrations, or autoscaler changes.
- [ ] Rollback plan revokes temporary roles/tokens, `NetworkPolicy`, jobs, and out-of-scope artifacts.
- [ ] ADR, owners, residual risk levels, and change-driven review schedule are documented.

**Remember:** Partitioning workers and the control plane means **separating decision authority from execution capacity**, then proving a faulty or compromised worker **cannot turn processing one job into controlling the entire system**. Namespaces and network policies support partitioning, yet real effectiveness comes from combining identity, data privileges, infrastructure, runtime, resource caps, complete mediation, and fail-secure behavior at every protected boundary.
