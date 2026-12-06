# On-Demand Environment Provisioning with Appropriate Isolation and Quotas

A developer wants to test a new pull request for **orders-api**. To get a dedicated integration environment, they need a namespace, database, access permissions, application URL, test data, and a dashboard. If every environment creation requires asking multiple infrastructure teams, wait times can exceed the time spent running tests. But if the IDP lets anyone create unlimited environments with a single button click, the organization faces **uncontrolled cost growth, resource contention, permission and data leaks, and abandoned environments**.

The solution does not lie in choosing between “everything requires approval” and “everyone can create anything.” **On-demand environment provisioning** is the ability for authorized users to declare intent, select a supported profile, and self-receive a usable environment within **clear isolation, quota, budget, and lifecycle boundaries**.

This is a core capability of the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module: building an Internal Developer Platform (IDP) as an **internal product** that helps developers self-create services, provision resources, and deploy via golden paths. The service catalog, software templates, self-service APIs, guardrails, observability, and platform operations connect into a single experience: from **environment request** to **genuinely ready environment**, and then **safe decommissioning** when no longer needed.

**Key takeaway:** self-service must reduce manual coordination **without shifting cost, safety, and reliability risks onto other teams**.

## 1. What Does “Provisioning an Environment” Mean?

An environment is not just a namespace or a virtual machine. It is a **logical context** with a purpose, owner, boundaries, and policies, in which one or more services can be deployed, tested, and operated.

For example, a **preview environment** for a pull request may require:

1. A stable environment ID tied to the service, team, and pull request.
2. An execution target such as a namespace, cloud project, or sandbox cluster.
3. Quotas for CPU, RAM, storage, workload count, and resource creation limits.
4. Network policies, identity, and per-environment permissions.
5. Database/queue and synthetic data or managed fixture sets.
6. DNS/TLS or access endpoints gated by permissions.
7. Configuration and **secret references**, not passwords written in responses.
8. Deployment with a traceable artifact digest, health status, and test results.
9. Logs, metrics, resource inventory, owner, and links into the service catalog.
10. TTL and reclamation policy when the PR closes or the environment expires.

**Provisioning succeeded** does not mean an API merely accepted the request. The backend must verify committed outcomes—such as network and identity applied, database ready, endpoint reachable per permissions, and resources recorded in inventory.

### Distinguishing the entities

| Entity | Meaning | Example |
| --- | --- | --- |
| **Environment class** | Standard purpose and policy group. | `testing`, `development`, `preproduction`. |
| **Environment instance** | Specific logical environment provisioned for a request. | `orders-pr-217`. |
| **Environment profile** | Supported bundle of capabilities, isolation, quota, and lifecycle. | `preview-small-shared`. |
| **Execution target** | Where resources actually run. | `sandbox-cluster-a` / dedicated namespace. |
| **Deployment** | Artifact and config currently deployed to an environment. | `orders-api` digest A in `orders-pr-217`. |
| **Resource binding** | Relationship between service/environment and resource. | PostgreSQL test instance and workload identity. |
| **Policy decision** | Result of evaluating permissions, quota, data, cost, and lifespan. | `Allow`, `deny`, or `requires approval`. |

Do not collapse everything into `environment = cluster`. An instance can move execution targets when infrastructure changes while preserving its environment ID; a target can host multiple environment instances with proper boundaries.

## 2. Start from Journeys with Real Demand

Before designing APIs, Platform Engineering needs to understand **why users want to create environments**. Different journeys have different risk and resource profiles.

| Journey | Desired user outcome | Lifespan and usage pattern |
| --- | --- | --- |
| **Developer sandbox** | Run and debug features independently. | Personal, hours or days. |
| **PR preview** | Endpoint and test data tied to a specific PR. | Ephemeral; usually cleaned up on PR close or TTL expiry. |
| **Integration testing** | Verify real interactions across services/databases/queues. | Created per test run or uses a resettable shared environment. |
| **Performance/load testing** | Evaluate performance and capacity. | High resources, requires scheduling and noisy-neighbor avoidance. |
| **Demo/UAT** | Demonstrate or accept features with controlled data. | Defined lifespan and access group. |
| **Preproduction** | Verify release candidates under key near-production conditions. | Typically more stable, tighter change and data management. |
| **Production footprint** | Serve real users per SLO/controls. | Long-lived, policy-based approvals/risk controls. |

A platform does not need to offer everything immediately. **PR previews with a small package, synthetic data, and clear TTL** are often a strong pilot candidate if environment creation currently generates many tickets; conversely, if there is demand for high-risk isolated production accounts, do not start with unrestricted automated admin privileges.

### “Create environment” and “deploy to environment” are two distinct actions

An environment can exist independently of a specific application version. Distinguish between:

- **Provision environment:** create the context, permissions, quotas, infrastructure, and required resources.
- **Deploy workload:** put an artifact and application config into a qualified environment.
- **Update environment:** change profile, quota, resources, or policy per contract.
- **Decommission environment:** end the lifecycle, reclaim resources, and verify data/dependencies.

With a golden path, developers may see a single end-to-end action, but the system needs separate states and ownership for each part.

## 3. Product Structure: Choosing Profiles Instead of Dozens of Cloud Parameters

If self-service requires developers to fill out every field for VPC, IAM role, instance class, subnet, scheduler, storage, encryption, and monitoring, cognitive load merely shifts from infrastructure teams to users.

An **environment profile** is a tested set of defaults combining **isolation tier + quota plan + policy + lifecycle** for a class of demand.

| Example profile | Target audience | Isolation | Typical quota/lifecycle |
| --- | --- | --- | --- |
| **preview-small** | Standard PR tests | Per-env namespace + network + service identity in shared sandbox. | Small, capped concurrent instances; short TTL. |
| **dev-team** | Development team | Dedicated workspace/namespace in shared account. | Team quota; can live longer. |
| **integration-isolated** | Dependency testing and authorized sensitive data | Stronger account/cluster or network boundary per policy. | Fewer instances, strict cost cap and audit. |
| **loadtest-reserved** | Load testing | Reserved or scheduled capacity. | Large quota within approved window. |
| **preprod-controlled** | Release validation | Permissions, data, and network separated per profile. | Change-managed, relatively stable lifespan. |
| **production-managed** | Production workloads | Boundaries and governance per criticality/data. | Strict SLO, backup, permissions, quota, lifecycle. |

These profile names and limits are **illustrative only**. There is no industry-wide rule that production environments require a dedicated cluster or that namespaces are always isolated enough for testing. **Policies must consider threat models, data, SLOs, and actual infrastructure.**

### Reduce choices without hiding risk

Letting a developer choose `preview-small` is simpler than choosing 30 parameters. However, the UI/API still needs to surface:

- The isolation level and what is **not** guaranteed.
- Used quota and remaining allowance.
- Access permissions, permitted data, and region.
- Estimated cost or budget accounting method.
- TTL, cleanup triggers, and extension capability.
- Support level and remediation steps when provisioning fails.

An unsuitable profile needs an **exception path** rather than encouraging developers to bypass guardrails.

## 4. Isolation Level Is a Set of Attributes, Not Just an “Isolated” Label

**Isolation** is the ability to limit blast radius, access, and resource sharing between environments. At least eight dimensions must be evaluated:

| Isolation dimension | Risk if missing | Suggested mechanisms |
| --- | --- | --- |
| **Compute and memory** | Noisy neighbors exhaust CPU/RAM, causing evictions or performance degradation. | Resource requests/limits, quotas, node pools, scheduling isolation. |
| **Network** | Test environment calls production or accesses out-of-scope services. | Network policies, firewalls, VPC/account segmentation, egress controls. |
| **Identity/authorization** | Test credentials are used to modify or read prod resources. | Scoped roles, dedicated workload identities, IAM boundaries, short-lived credentials. |
| **Data** | Real data leaks, accidental writes to production DB, or tenant mixing. | Data classification, separate databases, synthetic fixtures, access controls. |
| **Storage/backup** | IOPS contention, data persists after namespace deletion. | Storage quotas, encryption, resource inventory, retention policies. |
| **Control plane** | One team has permission to change another team's configuration. | RBAC, separated management roles, protected deployment targets. |
| **Cost/capacity** | Team creates hundreds of instances, exceeding budget or impacting others. | Hierarchical quotas, budgets, concurrency caps, TTL, reservations. |
| **Failure domain** | Cluster, zone, or provider failure takes down multiple environments. | Account/cluster/region separation, redundancy per reliability level. |

**Namespace isolation does not automatically provide absolute security.** It can help segment workloads and quotas while still sharing node kernels, the control plane, and shared components. Actual isolation depends on RBAC configuration, networking, pod security, storage, controllers, and accessible services.

### Tiers that can be published to users

| Tier | Typical architecture | Useful when | Residual risks |
| --- | --- | --- | --- |
| **Shared sandbox** | Dedicated namespace/workspace in shared cluster or account. | Previews, dev, simple integration. | Shared failure domain/capacity; requires proper RBAC and network enforcement. |
| **Dedicated workload pool** | Dedicated node pool/compute pool and quota in shared infrastructure. | High load or stronger performance isolation needed. | May still share control plane, account, and networking. |
| **Dedicated account/cluster** | Dedicated account/project/cluster, network, and identity per env/tenant. | High data, compliance, or noise risk workloads. | Higher cost and ops overhead; other shared dependencies remain. |
| **Restricted/regulated boundary** | Boundary designed per threat model and mandatory standards. | Sensitive data, residency requirements, or special authorization. | Requires independent assessment; tier name does not replace control evidence. |

Do not claim the highest tier is always best. **Isolation is a trade-off** among safety, provisioning speed, cost, observability, and operational complexity.

## 5. Selecting Isolation Tier from Demand and Risk

An organization can use a **classification matrix** before permitting environment provisioning:

1. **Data classification:** synthetic, internal, confidential, or restricted per internal rules?
2. **Connectivity:** does the environment access production, partner APIs, payment systems, or shared resources?
3. **Blast radius:** can a fault in this environment affect real users or other tenants?
4. **Performance sensitivity:** does the workload generate high load, long jobs, disk IO, or noisy-neighbor risk?
5. **Identity privilege:** does it need special privileges or only limited test resource read/write?
6. **Recovery expectations:** is there non-recreatable data, backups, or special SLOs?
7. **Compliance/region:** are there data residency constraints or audit evidence requirements?

### Example conditional decision

~~~mermaid
flowchart TD
    R["Environment request"]
    D{"Sensitive data / special privileges?"}
    C{"Can it impact prod or other tenants?"}
    L{"High load needing guaranteed performance?"}
    SH["Shared sandbox with IAM, network, and quota"]
    POOL["Reserved/dedicated compute pool per policy"]
    STRONG["Stronger boundary / security review"]
    POL["Policy, budget, and capacity admission"]
    R --> D
    D -->|"Yes"| STRONG
    D -->|"No"| C
    C -->|"Yes"| STRONG
    C -->|"No"| L
    L -->|"Yes"| POOL
    L -->|"No"| SH
    SH --> POL
    POOL --> POL
    STRONG --> POL
~~~

This is a guiding diagram, not a complete threat-modeling tool. **Specific policies must be defined before operation**, rather than letting users under-declare data classification to get larger quotas or shorter provisioning times.

### Don't just ask “is this environment production?”

An environment named `testing` that:

- Contains unprocessed customer data.
- Has permission to call production payment services.
- Runs heavy workloads on a cluster shared with user-facing products.

... can carry **real production risk**. Isolation level must be chosen based on **impact and data**, not just the environment class name.

## 6. What Is a Quota, and How Does It Differ from Limits, Budgets, and Capacity?

A **Quota** is the total resource or action allowance an entity is permitted to consume within a given scope. It is an **allocation rule** that helps organizations protect shared resources and distribute self-service fairly.

Easily confused concepts:

| Concept | Example | What does it protect? |
| --- | --- | --- |
| **Resource quota** | Team A has max 16 vCPU requested and 64 GiB RAM requested for previews. | Total allocation per scope. |
| **Per-workload limit** | A container has a CPU/memory limit per profile. | Resource amount one workload can use, depending on runtime semantics. |
| **Concurrency quota** | Team can have at most 5 active preview environments. | Concurrent sessions and provisioning pressure. |
| **Rate limit** | Max 10 environment creation requests per hour per actor/team. | Protects APIs, workflows, and backends from spam/bursts. |
| **Budget/financial guardrail** | Alert when cost forecast exceeds approved level. | Financial risk in currency units and billing cycles. |
| **Capacity constraint** | Sandbox cluster has actual resources left for scheduling. | Whether the existing system can actually fulfill the request. |
| **Policy constraint** | Public IPs cannot be provisioned for previews. | Safety, compliance, or organizational rules. |

**Quota does not guarantee actual capacity.** A team may have 8 vCPU remaining in its quota, yet the cluster may be out of nodes. Conversely, abundant idle cluster capacity does not allow a team to exceed its quota or policy.

### CPU requests, CPU limits, and cost

In container environments:

- **CPU request** typically serves scheduling and guarantees relative allocation per runtime/scheduler.
- **CPU limit** typically caps CPU usage; can cause throttling depending on workload and system.
- **Memory limit** typically results in OOM-kill when exceeded; applications must not treat it as guaranteed capacity.
- **Actual utilization** is observed usage, which differs from requests/limits.

Actual cost cannot be calculated accurately solely from summing CPU requests if providers bill by provisioned resources, running nodes, storage, network, managed services, or other mechanisms.

## 7. Hierarchical Quotas and Consumption Boundaries

Quotas can be managed by **organization → business unit → team → environment class → instance → resource**. It is necessary to define **which levels are hard limits** and which are warnings or soft allocations.

~~~mermaid
flowchart TB
    ORG["Organization capacity / financial envelope"]
    BU["Business unit allocation"]
    TEAM["Team-checkout quota"]
    PREV["Preview class: max 5 active envs"]
    SHARED["Team dev shared allocation"]
    ENV1["orders-pr-217"]
    ENV2["orders-pr-218"]
    DB["DB / compute / storage bindings"]
    ORG --> BU --> TEAM
    TEAM --> PREV
    TEAM --> SHARED
    PREV --> ENV1
    PREV --> ENV2
    ENV1 --> DB
~~~

Quotas must be checked across **all relevant scopes**. A request might fit within a namespace's own limit while still exceeding the team's aggregate quota or being constrained by shared account resources.

### Hypothetical rules example

`team-checkout` can:

- Maintain at most **5 active preview environments** concurrently.
- Each preview uses the **small** profile, up to **2 vCPU requested**, **4 GiB RAM requested**, and **20 GiB storage**.
- Total preview allocation does not exceed **8 vCPU requested**, **16 GiB RAM requested**, and **80 GiB storage**.
- Create environments only in approved sandbox regions.
- Each preview has a **default 48-hour TTL**, extendable under control.

**Watch the two tiers:** five environments at up to 2 vCPU each does not mean the team can use 10 vCPU if the aggregate quota is only 8 vCPU. The API must enforce **both per-instance and aggregate limits**.

### Admission decision illustration

Suppose a team already has three preview environments requesting **2, 2, and 1 vCPU** respectively. Total reserved is **5 vCPU**. A new request for **2 vCPU** brings the total to **7**, still within the 8 vCPU aggregate quota. Another **2 vCPU** request immediately afterward, if both are evaluated against the initial state of 5, could cause both to exceed the aggregate quota when running concurrently.

Therefore, admission is not just a comparison in the UI; it requires **reservations/transactions or reliable synchronization** to handle competing requests and release reservations when provisioning fails or resources are reclaimed.

## 8. Quotas Cannot Be Checked Only in the Form

A self-service system can encounter **TOCTOU** (*time-of-check to time-of-use*) conditions: policy or quota was valid at check time but changed before resources were provisioned.

For example, two workflows both read 2 vCPU remaining in quota, both are approved, and both provision 2 vCPU. Without reservations or final enforcement, total usage can exceed the limit.

Preventive design:

1. **Identity + authorization:** verify actor and owner team at the API.
2. **Admission:** evaluate the request against per-instance quota, team quota, budget, and policy.
3. **Reservation:** hold needed quota via atomic/concurrency-safe operations, with leases or controlled states.
4. **Provisioning:** provision resources with resource IDs and asynchronous state.
5. **Backend enforcement:** runtime/cloud/namespace must still enforce quotas/limits; never blindly trust portal values.
6. **Reconciliation:** reconcile reserved, provisioned, consumed, and actual resources.
7. **Release quota:** when the environment deletes successfully or provisioning fails, release the reservation under proper conditions.

### Reference admission flow

~~~mermaid
sequenceDiagram
    actor Dev as Developer
    participant UI as Portal / CLI
    participant API as Environment API
    participant IAM as Identity + Policy
    participant Q as Quota ledger / reservation
    participant W as Workflow
    participant R as Runtime / Cloud

    Dev->>UI: Create preview-small for PR 217
    UI->>API: Request + idempotency key
    API->>IAM: Validate actor, team, data, target
    alt Policy fails
      IAM-->>API: Deny + reason
      API-->>Dev: Rejection and remediation
    else Policy passes
      IAM-->>API: Allowed
      API->>Q: Reserve quota safely under concurrency
      alt Quota exceeded or no capacity
        Q-->>API: Rejected / wait / alternative
        API-->>Dev: Quota details, options, and support
      else Quota reserved
        Q-->>API: Reservation ID
        API->>W: Start provisioning workflow
        API-->>Dev: Accepted + request ID
        W->>R: Provision namespace, identity, data resources
        R-->>W: IDs and step statuses
        alt Ready
          W->>Q: Convert reservation to allocation
          W-->>API: Environment Ready
        else Failed
          W->>Q: Reconcile / release after safe cleanup
          W-->>API: Failed + recovery action
        end
      end
    end
~~~

A real system can leverage native cloud/Kubernetes quota primitives alongside a quota ledger for team-level coordination. **Do not build a custom ledger when existing mechanisms already solve the exact need**; however, race prevention across workflows and reconciliation of out-of-band resources still need to be defined.

## 9. Resource Quotas: Compute, Storage, Network, and Managed Services

Setting CPU/memory quotas alone is insufficient if environments also create databases, load balancers, IPs, disks, log streams, or separately billed cloud services.

| Quota group | Example limits | Considerations |
| --- | --- | --- |
| **CPU/RAM** | Total requests and limits, per-instance plans. | Scheduler capacity, overcommit, noisy neighbor. |
| **Storage** | PVC count, provisioned capacity, snapshot count. | Storage may persist after workload deletion. |
| **Database** | Instance count, size, connection/IOPS plan. | Backups, migrations, credentials, managed service billing. |
| **Network** | Load balancers, public IPs, egress volume. | Security risk, egress pricing, and provider limits. |
| **Objects/queues** | Bucket count, message retention, queue/topic plans. | Data retention and consumer permissions. |
| **Build/CI** | Concurrent runners, build minutes, artifact retention. | Costs can come from pipelines, not just runtime. |
| **Observability** | Log ingestion, metrics cardinality, trace sampling. | Sources of sudden cost spikes and sensitive data leakage. |
| **Environments** | Active instance count, TTL, creation rate. | Coordinates fairness across teams and prevents request storms. |

### Hard quotas, soft quotas, and bursting

- **Hard quota:** requests exceeding the threshold are rejected or queued for allocation availability.
- **Soft quota/notification:** logs and alerts when reaching a certain percentage, without auto-blocking.
- **Temporary burst:** grants time-bound additional allowance per policy.
- **Priority/capacity reservation:** reserves resources for critical workloads or scheduled tests.

Do not apply one quota style to everything. Batch load tests need controlled bursts, whereas preview environments may need hard per-team caps to protect shared resources.

### When quota and capacity differ

A request may **pass quota** yet still **fail to provision** due to missing storage classes or suitable nodes. Error messages must distinguish:

- **Quota exceeded:** the user/team is requesting beyond its allocated limit.
- **Capacity unavailable:** infrastructure lacks sufficient resources for the target/profile, even though quota remains.
- **Policy denied:** the request violates permission or data constraints.
- **Provider failure:** API/backend error, timeout, or third-party quota.

If all errors are lumped into “quota exceeded,” developers may try shrinking configs when the real issue is missing infrastructure capacity.

## 10. Quota Enforcement Tools: Kubernetes Example

Kubernetes provides mechanisms such as **ResourceQuota**, **LimitRange**, RBAC, NetworkPolicy, and scheduling constraints. They help enforce part of a profile for a namespace, but **do not automatically solve ownership, cloud budgets, out-of-cluster IAM permissions, or managed database lifecycles**.

### Sample ResourceQuota

~~~yaml
# Illustrative Kubernetes namespace quota.
apiVersion: v1
kind: ResourceQuota
metadata:
  name: preview-quota
  namespace: orders-pr-217
spec:
  hard:
    requests.cpu: "2"
    requests.memory: 4Gi
    limits.cpu: "4"
    limits.memory: 8Gi
    pods: "12"
    persistentvolumeclaims: "3"
    requests.storage: 20Gi
    services: "5"
~~~

### Sample LimitRange

~~~yaml
apiVersion: v1
kind: LimitRange
metadata:
  name: preview-defaults
  namespace: orders-pr-217
spec:
  limits:
    - type: Container
      defaultRequest:
        cpu: "100m"
        memory: 128Mi
      default:
        cpu: "500m"
        memory: 512Mi
      max:
        cpu: "1"
        memory: 2Gi
~~~

These two manifests are **technical examples for explanation**, not production-ready configurations. Values must be chosen based on real workloads and runtimes. `ResourceQuota` limits totals at the **namespace** level; if a team owns multiple namespaces, a team-level quota governance layer is needed. `LimitRange` sets defaults/bounds per container; it does not enforce network rules, tenant protection, or budgets.

**Do not let developers create or raise namespace ResourceQuotas using admin permissions** if that lets them bypass allocated quotas. The backend must generate configurations based on profiles and defined management permissions.

### Where are network and access policies?

A preview profile also needs:

- RBAC for teams and workloads.
- Workload identity accessing only provisioned data/resources.
- Network isolation, egress restrictions, and authorized ingress.
- Secret references with proper lifecycles and rotation.
- Pod/container security policies and organization-supported image checks.
- Logging/auditing of actions and resource IDs.

Simply **having a NetworkPolicy object** does not guarantee traffic is blocked if the network plugin does not enforce it as expected. It must be verified with tests from workloads and real observation.

## 11. Self-Service API Contract for Environments

A good platform API lets users declare **intent**, without forcing them to stitch together requests for namespaces, databases, DNS, and secrets across multiple tickets.

### Example EnvironmentRequest

~~~yaml
# Illustrative schema for an IDP, not a pre-installed CRD.
apiVersion: platform.example.org/v1alpha1
kind: EnvironmentRequest
metadata:
  name: orders-pr-217
spec:
  serviceId: orders-api
  ownerTeamId: team-checkout
  environmentClass: testing
  purpose: pull-request-preview
  source:
    repository: orders-api
    pullRequest: 217
    revision: "commit-7f21"
  profile:
    name: preview-small
    isolationTier: shared-sandbox
    quotaPlan: small
  target:
    region: region-a
  data:
    classification: synthetic
    fixtures: orders-integration-v3
  lifecycle:
    ttlHours: 48
    cleanupOnPullRequestClosed: true
  deployment:
    artifactRef: "registry.example.org/orders-api:pr-217"
  observability:
    profile: testing-standard
~~~

All identifiers, hostnames, and fields are for educational purposes. In real implementations, choices of `isolationTier` or `quotaPlan` **must be validated and policy-enforced by the platform**; do not trust a user declaring `synthetic` as sufficient proof that data is safe.

### Fields that must not be free-form inputs

- Cloud admin credentials, service account tokens.
- Unapproved overly broad IAM role names.
- Production resource names to connect directly from previews.
- Unlimited quotas or unbounded TTLs.
- Plaintext secret values.
- Arbitrary network CIDRs or firewall rules if policy disallows them.

The API can let users select from **allowed profiles**; the backend chooses and provisions the remaining safe values.

### Asynchronous response

~~~json
{
  "requestId": "req-env-217",
  "environmentId": "orders-pr-217",
  "status": "accepted",
  "statusUrl": "https://platform.example.org/requests/req-env-217",
  "quotaReservationId": "reservation-217",
  "ownerTeamId": "team-checkout"
}
~~~

Do not return “ready” merely because the HTTP API responded successfully. Users need to query by request ID to see where **validation, reservation, provisioning, deployment, verification** stand and which step failed.

## 12. End-to-End Workflow from Request to Ready Environment

A standard flow can include these steps:

1. **Receive:** accept request and idempotency key, authenticate actor.
2. **Validate:** check schema, owner, profile, purpose, data classification, and region.
3. **Authorize:** verify team, environment, resource permissions, and exception policies.
4. **Admit/reserve:** check per-instance quota, team quota, budget, capacity, and reservation.
5. **Provision boundary:** create namespace/project/account, RBAC, networking, secret references.
6. **Provision resources:** database/queue/storage and workload identity per profile.
7. **Seed/prepare:** test data and permitted dependency endpoints.
8. **Deploy (if contract includes deploy):** push artifact to target, attach config, and run checks.
9. **Verify:** confirm network/identity/resource readiness, health, and test results.
10. **Publish:** record inventory, owner, endpoints, status, logs, and catalog links.
11. **Maintain:** observe, refresh policies, manage TTL/quota, modify or extend.
12. **Decommission:** safely delete, verify cleanup, and release quota.

~~~mermaid
flowchart TB
    A["Request from CLI / Portal / Git / CI"]
    B["Validate + AuthZ + Policy"]
    C{"Quota, budget, capacity, and isolation valid?"}
    D["Reserve quota + request ID"]
    E["Provision identity, network, and target"]
    F["Provision data resources"]
    G["Deploy / seed / verify"]
    H{"Ready criteria met?"}
    I["Publish endpoints, inventory, catalog"]
    R["Failed / partial state + retry/reconcile"]
    X["Reject / alternative profile / exception"]
    L["TTL, update, cleanup, release quota"]
    A --> B --> C
    C -->|"No"| X
    C -->|"Yes"| D --> E --> F --> G --> H
    H -->|"Yes"| I --> L
    H -->|"No"| R
    R -. "safe remediation" .-> E
~~~

**Steps do not have to be strictly sequential.** Some resources can be provisioned in parallel, but dependencies, partial failures, and idempotency must be managed. If the database is not yet Ready when the endpoint is published as usable, developers will end up asking for manual support again.

## 13. State Model and Completion Conditions

A workflow state machine can be used, but **environment provisioning status** must be separated from **deployed application status**.

~~~mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> Validating
    Validating --> Rejected: invalid / unauthorized
    Validating --> Waiting: quota / approval / capacity
    Waiting --> Provisioning: admitted
    Validating --> Provisioning: admitted
    Provisioning --> Verifying
    Verifying --> Ready: conditions pass
    Provisioning --> Failed: backend error
    Verifying --> Failed: checks fail
    Failed --> Provisioning: safe resume
    Ready --> Updating: quota / profile / config update
    Updating --> Ready: verified
    Updating --> Failed: error
    Ready --> Deleting: TTL / owner request
    Failed --> Deleting: cleanup approved
    Deleting --> Deleted: resource reconciliation pass
    Deleted --> [*]
    Rejected --> [*]
~~~

### Conditions instead of a vague single status

Example:

~~~json
{
  "environmentId": "orders-pr-217",
  "status": "provisioning",
  "conditions": [
    {"type": "QuotaReserved", "status": "True"},
    {"type": "IdentityReady", "status": "True"},
    {"type": "NetworkReady", "status": "True"},
    {"type": "DatabaseReady", "status": "False", "reason": "ProviderPending"},
    {"type": "DeploymentHealthy", "status": "Unknown"}
  ],
  "lastUpdatedAt": "2026-11-25T09:05:00Z"
}
~~~

Only mark an environment **Ready** when **required conditions per contract** are satisfied. If an artifact has not been requested for deployment, `DeploymentHealthy` may not be a requirement for **environment readiness**; the difference must be stated explicitly in the contract.

Request, environment, resource, and deployment statuses should have **separate IDs** linked together for investigation and cleanup.

## 14. Idempotency, Retries, and Partial Failures

Provisioning an environment involves multiple systems: Git, IAM, cloud, IaC, runtime, DNS, secrets, and monitoring. You cannot assume all of them operate like an atomic database transaction.

### Scenarios to anticipate

| Scenario | Risk | Behavior the platform should provide |
| --- | --- | --- |
| Same request sent twice due to network error. | Creates two environments or allocates quota twice. | Idempotency key; return same result/status for the same intent. |
| Namespace created, database provisioning fails. | Orphaned resources or inconsistent state. | Record resource IDs step-by-step; resume or clean up intentionally. |
| Cloud API times out after create call. | Unknown whether the resource was created. | Reconcile via stable request/resource identity before retrying. |
| Quota reservation succeeds, workflow crashes. | Holds quota indefinitely with no resources. | Reservation leases and reconciliation checking actual state. |
| Failure while deleting storage/DB. | Releases quota prematurely, data/cost leak. | `deleting`/`cleanup-failed` status, retries, and auditing. |
| Same PR force-pushed multiple times. | Race between environment revisions. | Stable environment ID, revision tracking, and update/replace policy. |
| TTL expires while a test is running. | Breaks critical tests, loses logs. | Notifications, bounded extensions, or graceful cleanup per contract. |

### Idempotency is a contract, not just HTTP retries

One approach is deriving **environment identity** from normalized service, PR ID, and scope; for a given key, the backend provisions only **one logical environment instance**. When inputs change validly, use an **Update** operation or a new version rather than silently creating a second copy.

**Quota cleanup must follow actual state verification.** If resources still exist while the ledger has already released quota, a team could create more while old resources still incur costs or security risks.

## 15. Data, Secrets, and Identity for Self-Service Environments

Infrastructure isolation is not enough if a test environment shares the production database or another environment's credentials.

### Data boundary principles

- **Synthetic data** is the appropriate default for most preview/integration tests.
- Fixtures should be versioned and resettable so tests are reproducible.
- If production-derived data is needed, evaluate classification, access rights, de-identification, retention, and re-identification risk; do not copy by default.
- Test environments must not call payment services, send real emails/SMS, or write real user data outside permitted scope.
- Shared resources must have clear consumer relationships, never deleted just because the first environment request ended.

### Identity and secrets principles

- The actor permitted to request an environment is **distinct** from the machine identity executing provisioning.
- A test environment's workload identity is **distinct** from production identity.
- Secrets are provisioned via an authoritative system returning **references**, never writing sensitive values to catalogs or logs.
- IAM/network scopes are restricted by service/team/environment/resource.
- Temporary permissions have expirations; credentials and tokens are revoked when the environment ends.
- Authorization checks must occur **at the enforcement point**, not just by hiding portal buttons.

### A simple isolation test

After creating a preview, test from inside the workload:

1. Can it access the provisioned test service and fixture database?
2. Is it denied when accessing production resources?
3. Can another team's identity read this preview's secrets?
4. Is egress outside the allowlist blocked as described by the profile?
5. After cleanup, are credentials unusable?

These tests catch **policies that exist only on paper** or network plugins not enforcing as expected.

## 16. Cost Guardrails and Cost Accountability

Self-service can accelerate delivery, but if environments are easy to create and hard to delete, infrastructure bills will grow with abandoned resources.

A cost policy needs to answer:

| Question | Design suggestion |
| --- | --- |
| Who bears the environment cost? | Mandate owner team, service ID, cost labels, and cost center where appropriate. |
| How is cost predicted? | Estimate from profile, provider rates, or usage history; state uncertainty clearly. |
| What threshold triggers warnings? | Soft budget/forecast alerting owner and budget managers. |
| What threshold blocks? | Hard quota/cost cap per policy; note that billing data may lag. |
| What happens when budget or quota runs out? | Suggest smaller plan, wait for capacity, clean up old envs, or request exception. |
| How long does an environment live? | TTL and max extension by class, exceptions with owners. |
| When does billing actually stop? | After reconciling out-of-runtime resources, storage, LBs, IPs, snapshots, logs. |

**Budget alerts are not real-time resource constraints.** Billing data can update with latency; relying solely on monetary budgets to block requests may fail to stop a large burst. Technical quotas, TTLs, and resource type controls must work alongside budget monitoring.

### The value of “right-sizing”

An oversized profile increases cost without improving tests; an undersized profile causes timeouts and retries, hurting DX. Use utilization and failure data to refine defaults. **Rightsizing** is not just cutting resources; it must preserve headroom and performance for testing goals.

## 17. TTL and Cleanup Are Part of Provisioning

For ephemeral environments, **safe reclamation** must be designed from the moment of creation. If only the Create path is built, soon there will be namespaces without PRs, cloud databases without owners, and unrevoked permissions.

### Triggers that can be used

- PR merged/closed.
- Branch deleted or pipeline canceled.
- TTL expired with no valid extension.
- Owner actively requests deletion.
- Policy/review requires reclaiming unauthorized resources.
- Capacity pressure requires lower-priority environments to be cleaned up per published rules.

**Webhooks are not the sole guaranteed source.** PR close events can be lost, duplicated, or arrive out of order. A **periodic reconciler** is needed to compare the environment registry, Git source, and resource inventory.

### Reference reclamation flow

~~~mermaid
flowchart TD
    TR["TTL / PR closed / owner delete"]
    AUTH["Authorize delete + check dependencies"]
    NOTIFY["Notify and grace window if policy permits"]
    STOP["Stop workloads / close ingress / revoke access"]
    DATA["Evaluate data retention + backup requirements"]
    DELETE["Delete resources by ownership and dependencies"]
    VERIFY{"Inventory / provider confirms cleanup?"}
    DONE["Mark Deleted, release quota, write audit"]
    RETRY["CleanupFailed: retry + alert owner"]
    TR --> AUTH --> NOTIFY --> STOP --> DATA --> DELETE --> VERIFY
    VERIFY -->|"Yes"| DONE
    VERIFY -->|"No"| RETRY
    RETRY -. "reconcile" .-> DELETE
~~~

When a resource is **shared across multiple environments**, it cannot be deleted just because one environment's TTL expired. The system must inspect bindings/consumers and data retention policies before destructive operations.

### Cleanup pitfalls

1. Namespace deleted, but **cloud load balancer** still exists.
2. Primary database deleted, but **backups/snapshots** remain stored.
3. DNS record still points to a decommissioned endpoint.
4. CI tokens or secret references remain accessible.
5. Resource owner changed, but metadata is out of sync.
6. Monitoring/log retention drags on and keeps incurring cost.
7. Quota ledger released, yet actual resources still exist.

Cleanup should have its **own state** and explicit checks so success is never declared on partial deletion.

## 18. From CI to PR Preview: A Concrete Golden Path

Suppose **team-checkout** opens PR #217 on `orders-api`. Desired golden path: create preview, seed fixtures, deploy PR build, run tests, return endpoint, and clean up when PR closes.

~~~mermaid
sequenceDiagram
    actor Dev as Developer
    participant Git as Git / CI
    participant IDP as Environment Self-service API
    participant Guard as Identity / Policy / Quota
    participant WF as Provisioning workflow
    participant Target as Sandbox runtime + managed services
    participant Cat as Catalog / Observability

    Dev->>Git: Open PR 217
    Git->>IDP: CreateOrUpdate preview (PR, revision, owner)
    IDP->>Guard: Authorize and reserve quota
    alt Denied or quota exhausted
      Guard-->>IDP: Reason + allowed alternatives
      IDP-->>Git: Failed admission / guidance
    else Admitted
      Guard-->>IDP: Reservation granted
      IDP->>WF: Start run (idempotent)
      IDP-->>Git: Request ID + status link
      WF->>Target: Provision namespace, IAM, network
      WF->>Target: Create DB, seed synthetic fixtures
      WF->>Target: Deploy PR artifact
      Target-->>WF: Health + resource IDs
      WF->>Cat: Publish environment and links
      WF-->>Git: Ready + preview URL
      Git->>Target: Run integration / smoke tests
      Target-->>Git: Test results
      Dev->>Git: Merge / close PR
      Git->>IDP: Request cleanup
      IDP->>WF: Delete and reconcile resources
      WF->>Guard: Release quota after verification
    end
~~~

### States users need to see

| Moment | Information needed |
| --- | --- |
| Immediately after request | Request ID, owner, profile, expected quota, `accepted` or `rejected` status. |
| During provisioning | Current step, created resources, pending steps, update timestamp. |
| When Ready | Preview URL, artifact, environment, database reference, logs, dashboard, and expiry. |
| When tests fail | Distinguish failures in application, environment, fixture data, or provider. |
| When PR closes | Cleanup `pending`/`running`/`deleted`, whether quota is released or resources remain pending. |

This enables developer **self-service** without going back to chat to ask individual infrastructure teams. At the same time, the platform team has data to handle errors that cannot self-heal.

## 19. Long-Lived Environments and Isolation Exceptions

Previews are not the only environment type. **Shared integration, preproduction, loadtest, and production** may need different policies:

### Shared integration

Can share databases/services to save cost, but requires controlling **test data conflicts**, reset capability, permissions, and schema history. If tests frequently interfere with one another, move to isolated fixtures or split part of the workload.

### Load/performance testing

Typically needs large capacity for short windows. Instead of granting huge permanent hard quotas to every team, use **scheduled reservations**, peak windows, and dedicated node pools if needed. Performance test results are meaningful only when noisy neighbors and execution topology are understood.

### Preproduction

Prioritizes fidelity of runtime, deployment policy, IAM model, migrations, and observability for release validation. Does not need to match scale or share production secrets by default; parity level must tie to the risks being verified.

### Production

Usually long-lived with owners, SLOs, backup/recovery, policies, change controls, and support. Self-service can create or adjust **profile-approved resources**, but does not mean bypassing protection against data deletion or disruptive changes.

**Self-service is the ability to deliver outcomes under a contract, not unrestricted power to do anything.**

## 20. Changing Quotas or Profiles After Provisioning

Creating an environment is not the end of the story. Developers may need to upgrade from `small` to `medium`, extend TTL, or change isolation tier upon discovering new data requirements.

### Operations needing clear contracts

| Operation | What to verify | Risk |
| --- | --- | --- |
| **Increase quota** | Team aggregate quota, capacity, budget, requester permission. | Exceeds total allocation or impacts other tenants. |
| **Decrease quota** | Actual usage at reduction time, eviction/throttling risk. | Running workloads fail. |
| **Extend TTL** | Owner, max extension, reason, budget. | Temporary environment becomes unoperated long-lived env. |
| **Change region** | Data locality, dependencies, network, migration state. | Not every resource can “change region” in place. |
| **Upgrade isolation** | Identity/network/data migration and service downtime. | Data leak or loss if moved without control. |
| **Change resource plan** | New quota reservation, managed service mutability. | Downtime, cost increase, provider limits. |
| **Delete** | Retention, consumers/dependencies, permissions, and owner. | Accidental destruction of data or shared resources. |

### Re-provision or mutate?

Some changes can update in place; others require creating a new environment and migrating workloads/data. **The IDP must publish which operations are supported**, their status behavior, and whether data loss/disruption occurs. Do not promise “one-click switch from shared to dedicated” when underlying architecture cannot guarantee a safe transition.

## 21. Observability, Catalog, and Operating the Environment Capability

The platform must operate the **environment provisioning service** as an internal product with users, rather than just running an IaC script and calling it done.

### Telemetry for workflows

- Request ID, environment ID, actor, owner team, and profile.
- Policy decision ID, quota reservation ID, and denial reasons.
- Step durations: validation, waiting, reservation, provisioning, verification.
- Provider resource IDs and observed states.
- Retry counts, partial failures, stuck runs, and cleanup failures.
- Resource allocation, utilization, expiration, cost attribution.
- Links to catalog, dashboards, runbooks, and incidents.

### Authoritative source per attribute

| Attribute | Typical authoritative source | What does the IDP/catalog do? |
| --- | --- | --- |
| Environment intent, TTL, owner | Environment API/control plane or designated registry. | Manages logical contract and metadata. |
| Policy/authorization | IAM and enforcing policy engine. | Attaches decisions and remediation guidance. |
| Quota reserved/allocated | Quota controller and enforcement layer. | Displays available/reserved/used in proper scope. |
| Actual resources | Cloud/provider/IaC reconciler, runtime. | Links IDs, detects drift, and performs cleanup. |
| Deployment/health | CI/CD, runtime, monitoring. | Summarizes with source and timestamp, deep links. |
| Cost | Billing/cost platform. | Displays actual/estimated costs with explicit data lag. |

Do not mark an environment “healthy” when monitoring has no data. If a backend is disconnected, show **Unknown/Stale/Unavailable** with source/timestamp, never default to green.

### Two distinct reliabilities

An **Environment capability SLO** might measure the rate of eligible preview requests reaching Ready within a time threshold. An **Application SLO** measures service quality of the application using that environment. A working provisioning API does not prove business behavior is correct, and a healthy app does not prove the new environment creation workflow is healthy.

## 22. Metrics for Self-Service, Isolation, and Quotas

When introducing the capability into the IDP, measure **developer value**, **backend reliability**, and **resource safety** together.

| Metric | Suggested definition | What to distinguish |
| --- | --- | --- |
| **Time to environment Ready** | From valid request until environment Ready conditions pass. | Separate queue, policy approval, capacity wait, and provisioning. |
| **Self-service completion rate** | Rate of requests in supported profiles completing without out-of-contract manual steps. | Account for failed/canceled/abandoned in denominator. |
| **First-time-right rate** | Rate of requests succeeding without repeated input/state fixes. | User errors vs. provider or platform errors. |
| **Quota admission failure** | Rate of requests denied by team/profile quota. | Distinguish `quota exhausted` from `capacity unavailable`. |
| **Capacity utilization** | Requests/reservations vs. available capacity, actual usage, and headroom. | Avoid treating quota as actual provisioning capacity. |
| **Noisy-neighbor incidents** | Performance incidents caused by contention on shared targets. | Requires evidence, do not infer solely from shared cluster usage. |
| **Isolation violations** | Verified events crossing IAM/network/data boundaries. | Do not trade safety for speed. |
| **Ephemeral cleanup timeliness** | Rate of expired environments cleaned up within target window. | Must reconcile resources outside the namespace. |
| **Orphaned resources** | Resources existing without a valid environment/owner. | Distinguish approved retention from leaks. |
| **Environment provisioning failure/stuck rate** | Rate of failed or stuck workflows per step. | Valid policy rejection is not a system error. |
| **Developer satisfaction** | Ease of use, clarity of status/permissions, support inquiry frequency. | Combine telemetry with user observation. |
| **Cost per usable environment-hour** | Normalized cost per hour of usable environment time. | Requires billing data and consistent attribution methodology. |

### Example quota utilization formula

If a team has a total CPU request quota of **8 vCPU** and currently reserves/allocates **6 vCPU**, the allocation ratio is:

\[
\text{Quota allocation ratio} = \frac{6}{8}\times100\%=75\%
\]

This is **not actual CPU utilization**. If the application uses an average of 2 vCPU, actual usage relative to quota is 25%, yet lowering requests must account for peak load, memory, latency, and scheduling impact.

### Example cleanup measurement

Suppose **100 preview environments** hit TTL expiration in one week and **94 environments** are verified to have all controlled resources cleaned up within the target deadline. **Cleanup timeliness** is **94%** under the stated denominator and criteria. The remaining six must be analyzed: validly retained shared resource, provider error, missing owner, or unreconciled quota ledger?

Do not report 100% cleanup just because 100 namespaces were deleted if databases, IPs, snapshots, or credentials remain.

## 23. Quota Fairness, Priority, and Anti-Abuse Mechanisms

When multiple teams create environments concurrently, the platform must prevent one team from monopolizing resources while others cannot test.

### Common policies

| Policy | Effect | Trade-off |
| --- | --- | --- |
| **Per-team concurrency cap** | Prevents one team from creating hundreds of previews. | Can bottleneck large teams or high PR volume. |
| **Per-profile size limit** | Keeps each environment within a controlled package. | Special workloads need an exception path. |
| **Priority classes / scheduling** | Improves availability for critical tests. | Must avoid starvation and unfair resource hoarding. |
| **TTL and idle detection** | Reclaims environments no longer delivering value. | Must avoid wrongly deleting actively used environments. |
| **Rate limiting / admission queue** | Dampens bursts of cloud/API calls and worker pressure. | Increases wait time during demand spikes. |
| **Fair-share reservations** | Intentional allocation by team/project. | Requires usage data and periodic tuning. |

Policies must not turn into a game where teams under-request resources or hide resources outside the IDP. Creating **sensible profiles, transparent quota explanations, and paths to request increases** usually drives adoption better than unguided blocks.

### When actual capacity is insufficient

Return a specific reason, such as “team quota has 2 vCPU remaining, but the sandbox target currently lacks suitable node capacity.” Options include:

- Offering an alternative policy-compliant target.
- Queuing with visible status and cancellation capability.
- Suggesting a smaller profile if the workload allows.
- Scheduling into an appropriate capacity window.
- Routing to a capacity increase process with an accountable owner.

Do not promise completion times without reliable predictive data.

## 24. When to Auto-Approve vs. Require Human Decision?

A key principle is **risk-based approval**, not judging by tool name or assuming “cloud resources always need a ticket.”

| Request | Suggested handling |
| --- | --- |
| `preview-small`, synthetic data, quota available, sandbox target | Auto-approve within guardrails. |
| Adding a 6th preview when team limit = 5 | Reject with explanation, suggest cleanup or time-bound quota extension. |
| Scheduled load test needing large CPU | Check capacity reservation, policy approval if required. |
| Environment needing production network connectivity | Security/network review and data access risk evaluation. |
| Environment using sensitive production-derived data | Check classification, authorization, processing method, retention, and proper approval. |
| Dedicated account with high budget requirement | Cost and ownership decision process. |
| Deleting environment containing important data | Check backups, consumers, retention, and authorization before destructive action. |

When approval is required, the system should still provide **waiting-for-approval status, assigned approver, required info, and evidence**. Once decided, the workflow resumes from the right step without forcing the developer to re-enter everything.

**Guardrails must be enforced at backend/IAM/runtime.** Hiding UI options is insufficient if APIs or machine identities can still bypass policy.

## 25. Journey to Implement and Evaluate a Pilot

To roll out without taking on excessive risk, an organization can follow these gates:

### Gate A — Clear demand

Observe a real journey, such as “create preview for PR and run integration tests.” Capture a baseline: ticket counts, wait times, failure reasons, costs, and abandoned environments.

### Gate B — Owner and contract

Assign a platform product/technical owner, pilot team, policy decision-maker, data owner, and support channel. Define the first profile: inputs/outputs, Ready conditions, isolation, quota, TTL, retries, cleanup, and permissions.

### Gate C — Effective safeguards

Test unauthorized actors, quota exhaustion, cross-team secret access, unauthorized network egress, and non-compliant data classifications. There must be evidence that the backend enforces boundaries, not just the UI.

### Gate D — Fault-tolerant workflow

Test concurrent requests, duplicate events, cloud timeouts, partial resource creation, failed cleanup, quota leaks, retries, and lost PR-close webhooks. Ensure IDs/observability are sufficient for investigation.

### Gate E — Developers complete tasks

The pilot team self-creates previews, deploys artifacts, runs tests, views logs, updates PRs, and deletes environments without platform engineers doing every step. Capture feedback on docs, permissions, and errors.

### Gate F — Evidence to scale

Compare lead time, completion, quota fairness, cleanup, support cost, isolation incidents, and satisfaction. Once criteria are met, expand teams/profiles or integrate deeper with the catalog and templates.

~~~mermaid
flowchart LR
    N["User journey + baseline"]
    C["Contract + owner + policy"]
    P["Safe provisioning + quotas"]
    T["Failure / security tests"]
    U["Pilot developer usage"]
    M{"Outcomes and guardrails met?"}
    G["Expand profiles/teams"]
    F["Fix contract or narrow scope"]
    N --> C --> P --> T --> U --> M
    M -->|"Yes"| G
    M -->|"No"| F
    F -. "learn from feedback" .-> C
~~~

**There is no requirement to build a developer portal first.** APIs, CLIs, or Git-based workflows may be suitable interfaces if they meet user needs. A portal becomes valuable when discovering profiles, quotas, status, and support becomes the bottleneck.

## 26. Common Anti-Patterns

| Anti-pattern | Consequence | Improvement |
| --- | --- | --- |
| **Self-service means unlimited quota.** | Uncontrolled cost and resource contention. | Published profiles, team quotas, budgets, and TTLs. |
| **Limiting only the namespace.** | Managed databases, LBs, and IPs exceed limits; orphaned resources. | Inventory and quotas at the cloud/managed-service layer. |
| **Calling a shared namespace fully isolated.** | Misunderstood boundaries and security threats. | Describe isolation across compute/network/IAM/data/failure domains. |
| **Letting all previews share a production credential.** | Data leaks and production privilege escalation. | Scoped workload identities, sandbox services, and secret references. |
| **Checking quotas only in the portal.** | APIs/CI/direct cloud calls bypass limits. | Backend admission and authoritative enforcement. |
| **Check-then-create without reservation.** | Race conditions exceed aggregate quota. | Atomic reservations or concurrency-safe enforcement. |
| **Lumping quota and capacity into one error.** | Users adjust the wrong things; platform struggles to diagnose. | Categorize admission, capacity, and provider errors. |
| **Treating Accepted as Ready.** | Developers run tests against unready resources. | Verify conditions and publish step-level status. |
| **Retrying creation unconditionally.** | Duplicate resources and costs after timeouts. | Stable IDs, idempotency, and reconciliation. |
| **Deleting namespace then releasing quota.** | DB/snapshots/IPs persist outside namespace. | Verify cleanup via resource inventory before releasing. |
| **Previews without TTLs.** | Resources persist indefinitely after PRs close. | TTL, lost-event reconciliation, bounded extensions. |
| **One profile for all workloads.** | Too weak for performance tests or too costly for PR previews. | Profiles tailored by goal, risk, and data. |
| **Equating quota utilization with actual utilization.** | Poor capacity and cost decisions. | Measure reserved, allocated, observed, and billed usage. |
| **No owner or support path.** | When workflows fail, developers bounce between teams. | Catalog ownership, runbooks, request IDs, and escalation. |
| **Every request needs a ticket despite passing policy.** | Fails to reduce manual coordination. | Risk-based approvals, automated for standard requests. |
| **Cleanup without auditing/data retention.** | Accidental data deletion or missed retention obligations. | Lifecycle contract and clear delete/recovery permissions. |

## 27. Case Study: Six Teams All Needing PR Previews

An enterprise has **six backend teams** sharing one sandbox Kubernetes cluster. Each team averages three concurrent PR previews. They want a “Create preview” button in the IDP. The platform team plans to give each preview **2 vCPU requests**, **4 GiB memory requests**, **20 GiB PVC**, and a small managed PostgreSQL instance. The cluster currently has capacity constraints; managed databases have a separate cloud provider quota. Some previews accidentally use production secrets, and old environments often linger for days after PRs close.

### Tasks

1. **Modeling:** define `serviceId`, `environmentClass`, `environmentId`, `ownerTeam`, `targetProfile`, resource bindings, and deployment artifact.
2. **Isolation:** propose minimum boundaries for compute, network, identity, data, storage, and failure domains. Note limitations of namespace isolation.
3. **Quotas:** design per-preview max, per-team aggregate, concurrency cap, cloud DB quota, and budget alerts. Explain why quota differs from capacity.
4. **Race conditions:** how should reservation handle two concurrent requests when a team has only one slot left?
5. **Security:** address production secrets currently used in previews; design a test proving access outside the allowlist is impossible.
6. **Workflow:** outline steps from PR creation to environment Ready, tests, and cleanup; specify status/error messages at each critical point.
7. **Reliability:** if the cloud database API times out after creating the resource, what must the workflow do to avoid duplicates?
8. **Cost/lifecycle:** design TTL, cleanup-on-PR-close, reconciliation, and how to confirm no forgotten databases/volumes/IPs remain.
9. **Exceptions:** a team needs a load test with 16 vCPU for two hours; should it use `preview-small` or a dedicated profile/reservation?
10. **Measurement:** select metrics for provisioning lead time, self-service completion, capacity wait, cleanup timeliness, isolation incidents, and developer satisfaction.

### Resource demand analysis hints

With an average of **18 concurrent previews** (6 teams × 3), at **2 vCPU requests** per preview, total requests would be **36 vCPU** before accounting for system overhead and headroom. Corresponding memory requests total **72 GiB**, and storage requests **360 GiB** if each preview holds its max unshared. This is only a **request-level estimate**, not an actual capacity guarantee, does not represent actual utilization, and excludes managed databases, LBs, logs, networking, CI, and other costs.

If infrastructure limits cannot accommodate this, solutions may include **downsizing profiles where appropriate, capping concurrent previews, reservations, scaling sandbox capacity, or adjusting test strategies**. Do not silently remove quotas and hope the scheduler resolves every risk.

### A starting approach

Implement **`preview-small`** on a restricted sandbox with RBAC/network policies, synthetic fixtures, dedicated workload identities, team quotas, and short TTLs; the backend provisions permissions/resources per contract, records stable resource IDs, reconciles, and verifies cleanup. Separate **`loadtest-reserved`** into another profile with scheduled capacity. The platform team owns the API/workflow and runtime capability; application teams own tests, artifacts, and logical service data; security/SRE participate in guardrails, monitoring, and scoped exceptions.

There is no single right topology for every enterprise: if a shared sandbox cannot satisfy the threat model or compliance, design stronger boundaries before opening self-service.

## 28. Design Checklist Before Launching the Capability

### Demand and contract

- [ ] Identify target users, journeys, environment classes, and supported profiles.
- [ ] Define owner, inputs, outputs, Ready conditions, status/errors, and support path.
- [ ] Separate environment provisioning from application deployment.
- [ ] Provide developer-friendly API/CLI/portal or Git workflows.

### Isolation and policy

- [ ] Describe boundaries for compute, network, IAM, data, storage, control plane, and failure domains.
- [ ] Evaluate data classification, resource access, and target regions.
- [ ] Enforce IAM, network, quotas, admission, and auditing at the backend/authoritative source.
- [ ] Establish a valid exception path with an accountable owner and expiration.

### Quotas and finance

- [ ] Set appropriate per-instance plans, per-team aggregates, and concurrency/rate controls.
- [ ] Distinguish quota, actual utilization, capacity, and budget.
- [ ] Admission handles races via reservation/serialization or equivalent enforcement.
- [ ] Enforce quotas on cloud services and out-of-namespace resources.

### Lifecycle and operations

- [ ] Implement idempotency, partial-failure handling, and reconciliation.
- [ ] Implement TTLs, cleanup events, lost-event reconciliation, and resource inventory.
- [ ] Release quotas after verifying cleanup; leave no usable secrets/permissions behind.
- [ ] Connect status, logs, metrics, owners, and support to the service catalog.
- [ ] Measure provisioning time, completion, fairness, cleanup, violations, and feedback.

If a requirement lacks sufficient safety guarantees, **narrow the scope** to synthetic-data test environments, use low quotas, or keep controlled approval steps during the pilot; never drop guardrails merely to boost adoption.

## 29. Takeaways

- **On-demand environment provisioning** delivers a logical context with owners, resources, identities, policies, status, and lifecycle via a self-service contract—not just running a namespace creation command.
- **Isolation spans multiple dimensions**: compute, network, IAM, data, storage, control plane, cost, and failure domains. An “isolated” label or a single namespace does not guarantee all of them.
- **Environment profiles** help developers pick the right isolation and quota without learning every cloud setting; residual risks and limits must be published.
- **Quotas, per-workload limits, capacity, and budgets differ.** Quotas are allocation caps; capacity is execution availability; budgets are cost controls that can lag.
- **Admission must prevent race conditions** using reservations or concurrency-safe enforcement; team quotas must aggregate across all environment instances.
- **Self-service requires status, idempotency, and partial-failure handling.** Accepted is not Ready; retries must not create duplicate resources.
- **TTLs, cleanup, and reconciliation are part of provisioning.** Deleting a namespace is insufficient when databases, snapshots, IPs, or credentials remain; quotas release only upon verified state.
- **Guardrails protect permissions and data** across APIs, IAM, cloud, and runtime; approvals are risk-based rather than routing every standard request through a ticket.
- **Measure both value and risk**: lead time, completion rate, quota fairness, cleanup, isolation, reliability, cost, and developer experience.

**Self-review question:** When a team concurrently requests creating six preview environments but quota only allows five, the cluster lacks capacity, and two requests arrive simultaneously, how should the IDP **authenticate permissions, reserve quotas, report status, offer alternatives, and reclaim resources** so that self-service remains convenient without causing quota overruns or permission leaks?
