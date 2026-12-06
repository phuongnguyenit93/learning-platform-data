# Verifying Resource Quotas, Provisioning Capacity, and Required Permissions

A service can satisfy functional requirements and have valid deployment configurations yet still fail to operate reliably in production if the environment lacks available resources, the account has hit its quotas, or the deployment team lacks required permissions. These issues often surface only when adding nodes, allocating IP addresses, provisioning load balancers, creating volumes, scaling replicas, or executing recovery operations. Therefore, verifying infrastructure and access permissions is part of the Operational Readiness Review (ORR) and must be completed prior to deployment decisions.

Within module **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, infrastructure and environment readiness supports evaluating ownership, SLI/SLOs, system capacity, observability, alerting, runbooks, and incident response. This lesson focuses on three questions: are resources sufficient under expected operating conditions, can the platform provision resources on time, and do required identities have permissions to execute the right actions? Conclusions must rest on evidence tied to the exact account, region, cluster, namespace, environment, and timestamp.

## 1. Three Layers to Verify

Distinguish resource quotas, provisioning capacity, and access permissions. They are related yet answer different questions.

| Layer | Core question | Example issue |
|---|---|---|
| **Quota / limit** | What maximum amount of resources or operations does the organization or platform permit? | Cloud account has nearly exhausted its public IP quota, or a Kubernetes namespace has used up its CPU request quota. |
| **Provisioning capacity** | At the time needed, can the platform actually allocate resources of the required type, size, region, and speed? | Quota remains available, but the deployment zone has run out of capacity for the required VM type. |
| **Permissions / authorization** | Does the user or workload identity have permission to perform required actions? | Pipeline can read images, but cannot create service accounts or bind workload identities. |

No single check proves all three layers. Available quota does not guarantee provider capacity in a zone. Available capacity does not help if the pipeline lacks permission to create resources. An account with permission to create nodes does not prove total resources suffice to run the service at peak load.

```mermaid
flowchart TD
    A[Service operational requirements] --> B[Estimate resources and operations]
    B --> C[Check quotas and limits]
    C --> D[Check capacity and provisioning capability]
    D --> E[Check identities and permissions]
    E --> F[Test provisioning in appropriate environment]
    F --> G[Collect evidence and headroom]
    G --> H{Operational conditions met?}
    H -->|Yes| I[Include in ORR package]
    H -->|No| J[Log finding, request quota increase, or adjust design]
    J --> B
```

## 2. Understanding Quotas and Limits

A quota is a usage limit applied at a specific scope. Scopes may be an organization, billing account, subscription, project, region, cluster, namespace, tenant, database, or API. Each provider uses its own naming and enforcement rules; reviewers must state the exact scope rather than merely noting "quota is sufficient."

### 2.1. Infrastructure Resource Quotas

Resource groups commonly subject to quotas or limits include:

| Group | Example quota/limit | Impact when limit is reached |
|---|---|---|
| Compute | vCPU count, instance count, machine types, GPUs, nodes, or total cores per region. | Cannot create instances or scale out additional nodes. |
| Memory | Memory limits per workload, node, or platform. | Pods fail to schedule, workloads hit OOM, or replicas must be reduced. |
| Storage | Volume count, total capacity, disk types, IOPS, and throughput. | Cannot create volumes or application misses storage performance targets. |
| Network | IP addresses, subnet capacity, load balancers, NAT gateways, network interfaces, public IPs. | Cannot create endpoints or no addresses remain for nodes/pods. |
| Database | Instance count, storage, IOPS, connections, read replicas, or throughput. | Database cannot scale, connections are rejected, or latency spikes. |
| Messaging | Queue/topic counts, partitions, throughput, connections, or consumers. | Cannot create new components or backlog builds up at the limit. |
| Container platform | Pod counts, CPU/memory requests and limits, PVCs, services, object counts. | Pods or objects are rejected at admission or scheduling. |
| API/service provider | Request rate, concurrent requests, operation counts, or daily usage. | Requests are throttled, return limit errors, or are delayed. |

Quotas can be hard quotas, soft quotas, or internal operational thresholds. Hard quotas typically block requests exceeding the limit. Soft quotas may allow bursts under conditions or require approval. Internal operational thresholds are typically set below platform limits to preserve headroom. Document the limit type and behavior when breached.

### 2.2. Quotas vs. Requests, Limits, and Reservations

In container platforms, the following terms must be distinguished:

- **Resource request:** the CPU or memory a workload requests for the scheduler to use when placing it on a node.
- **Resource limit:** the resource ceiling enforced on a container by the runtime; for instance, CPU may be throttled and memory may trigger OOM when exceeded.
- **Quota:** total usage or total requests/limits allowed within a scope such as a namespace.
- **Reservation:** capacity pre-allocated for a workload or workload group via platform mechanisms.
- **Actual usage:** resources actively consumed at measurement time.

A namespace may have CPU request quota remaining while the cluster has no node able to fit the pod. Conversely, a cluster may have plenty of physical CPU while the namespace has hit its quota, causing admission to reject new pods. Requests, limits, quotas, and actual usage are not interchangeable when calculating capacity.

### 2.3. Hidden and Dependency Limits

Beyond visible console quotas, services depend on less obvious limits:

- Concurrent connections to databases or connection pools.
- File descriptor, thread, process, ephemeral storage, and inode limits.
- Available IPs in a subnet, pod IPs, or network interfaces per node.
- Volume, object storage, or database throughput and IOPS.
- Email, SMS, webhook, or provider API rate limits.
- Partition, consumer, queue, or message processing rate limits.
- NAT, outbound connection, DNS query, or TLS handshake limits.
- Control plane, cloud API, and infrastructure tooling rate limits.

A service might never hit CPU or memory ceilings yet still stop scaling due to IP or connection exhaustion. When compiling quotas, trace the architecture and dependency flows to uncover limits that can block critical functionality.

## 3. Determining Resource Demand from the Operating Model

Before checking quotas, the team must estimate service demand. Inputs should reflect normal load, peak hours, bursts, growth, batch jobs, rollouts, failover, and degraded states.

### 3.1. Demand Components

| Component | Questions to answer |
|---|---|
| Baseline | How many replicas, CPU, memory, storage, and connections does the service need under normal operation? |
| Peak | How high is expected peak load and how long does it last? |
| Burst | By what multiple can sudden spikes exceed baseline? |
| Growth | How do monthly/quarterly user, data, and traffic growth affect demand? |
| Batch / scheduled work | Do periodic jobs overlap with peak hours or rollouts? |
| Rollout surge | How many extra pods/instances must run concurrently during rolling updates? |
| Failover | When a node, zone, or dependency fails, where does traffic shift and how much extra capacity is required? |
| Recovery | When restoring backups or rebuilding clusters, which resources must be provisioned simultaneously? |
| Shared usage | Do other services or tenants share the same quotas and capacity? |

### 3.2. Estimating with Headroom

A simple compute estimate can start from replica count and average request per replica:

\[
CPU_{base}=N_{replica}\times CPU_{request}
\]

\[
Memory_{base}=N_{replica}\times Memory_{request}
\]

Then add demand for rollout surge, supporting workloads, sidecars, batch jobs, and failover capacity. This formula is only a starting point; validate it against measured metrics and scheduler/runtime constraints.

For example, a service needs 6 replicas, each requesting 500m CPU and 768 MiB memory. Baseline request demand is 3 vCPU and 4.5 GiB memory. If rolling updates allow up to 2 extra replicas concurrently, surge adds 1 vCPU and 1.5 GiB. That does not yet include sidecars, daemon workloads, system reservations, and node pool headroom. Thus, minimum request quota must cover at least baseline plus surge, while cluster capacity must account for overhead and actual schedulability.

### 3.3. Calculating Headroom

Headroom is remaining capacity after subtracting usage or reservations from usable limits/capacity. For a simple quota type:

\[
Headroom=Quota\ limit-Current\ usage-Reserved\ demand
\]

For instance, a project has a 100 vCPU quota, currently uses 62 vCPU, and has 18 vCPU planned for another workload. Uncommitted headroom is 20 vCPU. If a rollout and autoscaling event could require 24 additional vCPUs, the project lacks enough headroom for that plan despite the 100 vCPU total quota.

Do not look solely at current usage percentages. Having 30% quota free can still fall short if a rollout, failover, or traffic surge demands more. Nor assume quotas are fungible: vCPU quota in region A does not help a workload that must run in region B.

### 3.4. Accounting for Concurrent Scenarios

Resource needs can spike sharply when multiple activities occur simultaneously. Model at minimum:

- Peak traffic overlapping with a rolling deployment.
- Autoscaler adding replicas concurrently with batch jobs.
- One zone becoming unavailable and workloads shifting to remaining zones.
- Rebuilding a cluster or node pool after an incident.
- Backup restores or data reindexing spiking storage, IOPS, and network throughput.
- Teams sharing a project/subscription executing changes concurrently.

Capacity should be evaluated against the most critical plausible scenario, factoring probability and impact. Not every scenario must be summed at peak if they are mutually exclusive by design; document and verify those assumptions.

## 4. Verifying Actual Provisioning Capability

Available quota does not mean resources are ready to allocate. A provider may lack capacity in a zone or instance family; a subnet may be out of IPs; a storage class may not support the required volume type; a policy may block the configuration; or provisioning may exceed the deployment window.

### 4.1. Provisioning Questions

| Item | Verification question | Appropriate evidence |
|---|---|---|
| Region / zone | Can resources be created in the required region and zones? | Per-region quota, deployment config, capacity advisories, or test provisioning results. |
| Instance type | Are the required machine types and sizes available? | Supported types list, matching quota, and provisioning results. |
| Node pool | Can the cluster scale node pools quickly enough? | Autoscaler config, min/max, node capacity, scale test events. |
| IP / subnet | Are there enough IPs for nodes, pods, load balancers, and failover? | Subnet utilization, IP allocation, and scenario-based IP estimates. |
| Storage | Do storage class, capacity, IOPS, and throughput meet needs? | Storage profile, quotas, metrics, and volume create/attach results. |
| Load balancer / ingress | Can endpoints be created and addresses assigned as required? | LB/IP quotas, ingress config, and provisioning status. |
| Database | Are tier, connections, storage, and replicas available? | Quotas, service tier, connection limits, and test results. |
| Network / security | Do routes, firewalls, DNS, private endpoints, and policies allow required flows? | Flow diagrams, policy configs, and controlled connectivity test results. |
| Provisioning time | Are resources ready within required release or recovery windows? | Measured provisioning times, provider SLAs if any, and provisioning history. |

### 4.2. Checking by Environment and Region

Each environment may use separate accounts, subscriptions, projects, clusters, regions, networks, and quotas. Never use checks in development to conclude production has enough resources. When staging is smaller than production, document differences and define compensating verification.

For multi-region deployments, check each region independently as well as traffic-shift scenarios. If a standby region has capacity only for partial load, clearly state what service level can be sustained during failover. If new resources must be provisioned after an incident starts, actual provisioning time must fit within recovery objectives.

### 4.3. Controlled Provisioning Tests

When appropriate, the team can test creating a small or equivalent resource in an approved environment to confirm the workflow succeeds. Tests should:

- Use the exact relevant identity, region, and resource type.
- Not generate load or cost beyond approved bounds.
- Record request time, completion time, and final state.
- Confirm the resource attaches to the right network, storage, and identity.
- Tear down test resources per approved procedures after collecting evidence.

If direct testing is not possible, combine quota evidence, capacity advisories, provisioning history, and confirmation from platform teams or providers. Clearly document limitations of alternative verification.

## 5. Verifying Required Permissions

Access permissions must be evaluated by identity and action. Deployers, runtime workloads, on-call responders, CI/CD pipelines, and administrative accounts require different permissions. Granting broad permissions to "avoid deployment errors" creates operational and security risks; lacking minimum permissions blocks releases or recovery.

### 5.1. Distinguishing Identities

| Identity | Purpose | Example permissions to review |
|---|---|---|
| Developer / operator | Inspect state, investigate, and run assigned operations. | Read metrics/logs, view resources, execute permitted restarts per procedure. |
| CI/CD pipeline identity | Create or update resources within release scope. | Deploy workloads, update configurations, read images, and reference granted secrets. |
| Workload identity / service account | Allow the application to access dependencies at runtime. | Read specific objects, publish messages, access secrets or databases under least privilege. |
| Autoscaler / platform controller | Adjust resources per policy. | Create nodes or change replicas within configured limits. |
| Incident responder | Investigate and run emergency recovery actions. | Access dashboards, logs, runbooks, and approved recovery operations. |
| Break-glass identity | Handle emergencies when normal paths fail. | Controlled emergency access with time bounds, approval, and audit trail. |

### 5.2. Checking Permissions by Operation

List necessary actions across the lifecycle:

- **Provisioning:** create, read, update, and delete required resource types; attach networks, storage, tags, and identities.
- **Deployment:** push/pull images, update workloads, configure rollouts, read granted secrets, and monitor status.
- **Runtime:** workload reads/writes the right dependencies without using human operator credentials.
- **Scaling:** autoscaler or controller can adjust replicas/nodes within approved bounds.
- **Observability:** on-call responders can read relevant metrics, logs, traces, and dashboards.
- **Incident response:** responders hold permissions for runbook steps or know how to escalate when lacking access.
- **Recovery:** ability to restore data, provision replacement resources, shift traffic, and verify outcomes.
- **Audit:** sensitive operations are logged and traceable to the acting identity.

### 5.3. Checking Least Privilege and Inherited Permissions

Permissions can stem from direct roles, groups, policies inherited at organization/project/subscription level, cluster role bindings, or service account attachments. A seemingly restricted role can still inherit extra rights from another group or policy. Reviewers must inspect effective permissions in the exact scope rather than reading an isolated policy file.

For each identity, verify:

1. Does the identity have a clear owner and purpose?
2. Are permissions scoped as narrowly as possible?
3. Are permissions constrained by resource, namespace, project, or environment?
4. Do permissions have expiration or approval mechanisms where needed?
5. Are credential rotation, secret management, and audit logging in place?
6. Are permissions revoked when users change roles or workloads are retired?

Never include keys, tokens, or passwords in ORR records. Evidence should show the principal, role, scope, and required policies; secret values must be redacted or referenced through controlled secret stores.

### 5.4. Testing Both Allowed and Denied Actions

A permission test should verify that valid actions succeed and out-of-scope actions are denied. For instance, the payment workload can read its own secret and write to the payment queue; it should not read another service's secrets or modify IAM policies. Positive and negative tests catch both missing and excessive permissions.

In Kubernetes, read-only queries like `kubectl auth can-i` can check a principal's actions within a specific namespace alongside reviewing RoleBindings/ClusterRoleBindings. For cloud IAM, examine effective policies, group memberships, resource policies, and inherited permissions. A single permission check command does not replace evaluating the full request path and related policies.

## 6. Configuration Example and Reading Quotas in Kubernetes

Kubernetes clearly illustrates the interplay between quotas, requests, limits, and schedulability. `ResourceQuota` caps aggregate resources or object counts in a namespace. `LimitRange` can set defaults or bounds for containers/pods. The scheduler requires nodes with enough resources to satisfy requests; remaining namespace quota does not guarantee pods will schedule.

Illustrative ResourceQuota example:

```yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: checkout-quota
  namespace: commerce
spec:
  hard:
    requests.cpu: "8"
    requests.memory: 16Gi
    limits.cpu: "16"
    limits.memory: 32Gi
    pods: "40"
    persistentvolumeclaims: "12"
    requests.storage: 500Gi
```

This is an example configuration, not a recommended baseline for every namespace. During review, inspect actual quotas and current usage, and verify how admission enforces requests/limits. If a quota requires containers to declare requests or limits, workloads omitting those fields may be rejected at creation.

Useful read-only commands during verification:

```bash
kubectl get resourcequota -n commerce
kubectl describe resourcequota checkout-quota -n commerce
kubectl get limitrange -n commerce
kubectl describe limitrange -n commerce
kubectl get nodes
kubectl describe nodes
kubectl get pods -n commerce -o wide
kubectl auth can-i create deployments -n commerce
kubectl auth can-i get secrets -n commerce
```

These commands inspect quotas, limit ranges, node/pod state, and partial permissions of the active identity. They do not verify underlying cloud quotas, regional capacity, network policies, workload identity permissions, or all storage limits. Results must be cross-checked against corresponding configurations and data sources.

## 7. Pre-ORR Verification Workflow

The following workflow turns infrastructure checks into a reviewable evidence package.

### Step 1: Lock Down Environment Scope

Record the service, release/version, account/project/subscription, region/zone, cluster, namespace, network, storage class, and dependent systems. If multiple environments exist, create a separate row per environment under verification. Avoid vague environment labels like "cloud production" without stating the actual scope.

### Step 2: Catalog Resources and Actions

From the architecture and manifests/IaC, list resources the service creates or consumes: compute, memory, storage, IPs, load balancers, databases, queues, networks, secrets, identities, and API quotas. Record counts, sizes, types, regions, and required provisioning actions.

### Step 3: Estimate Demand by Scenario

Calculate baseline, peak, burst, growth, rollout surge, failover, and recovery demand. Use actual metrics and test results when available; state assumptions explicitly where data is missing. Identify resources shared with other workloads and reserves to retain.

### Step 4: Reconcile Quotas and Usage

Look up quotas at the right scope, recording current limit, usage, reservations, requested demand, and headroom. Verify relevant quotas by region and resource type. If quota increases are needed, record the request, assignee, ETA, and approval status. Do not count a pending quota increase request as granted quota.

### Step 5: Verify Provisioning Capability

Check capacity for resource types and regions, subnets/IPs, storage profiles, node pools, dependency limits, and provisioning duration. Run controlled tests where appropriate. If relying on provider or platform team confirmations, record source, timestamp, and conditions.

### Step 6: Verify Identities and Permissions

List principals required for deployment, runtime, scaling, observability, incident response, and recovery. Verify effective permissions, scope, inheritance, lifetimes, auditing, and negative tests. Confirm credentials or secrets are accessible via approved mechanisms.

### Step 7: Test End-to-End Paths

In an appropriate environment, run a controlled provisioning/deployment workflow using the exact planned identities. Verify workloads schedule, volumes attach, service endpoints become ready, workload identities access dependencies, telemetry appears, and on-call responders can view required data. Document steps that could not be tested directly.

### Step 8: Record Evidence and Gaps

Compile results into an evidence register. Each gap needs impact description, owner, due date, and re-verification method. Pending quota increases, unconfirmed capacity, or ungranted permissions must remain marked incomplete.

### Step 9: Review Headroom and Decide

Reviewers verify whether reserves suffice for agreed scenarios. Service owners and decision owners examine residual risks, mitigations, and Go/No-Go conditions. Missing resources or permissions that block deployment, scaling, incident response, or recovery must be handled under the organization's readiness criteria.

## 8. Evidence Required in the ORR Package

Evidence must allow reviewers to answer: where was it checked, when, with which identity, what is the limit, how much is used, what is upcoming demand, and is headroom sufficient.

| Evidence group | Minimum details to record |
|---|---|
| Environment inventory | Environment name, account/project, region/zone, cluster, namespace, and release. |
| Resource demand | Resource type, requests/limits, replicas, peak/burst, surge, failover, and recovery demand. |
| Quota snapshot | Quota limit, current usage, reservations, requested demand, available headroom, and extraction timestamp. |
| Capacity evidence | Instance/node/storage type, region, capacity status, provisioning duration, and known limits. |
| Network evidence | Subnet size, used/remaining IPs, load balancers, routes, firewalls, and relevant endpoints. |
| Storage evidence | Storage class/tier, capacity, IOPS/throughput, attach behavior, and test results. |
| Identity inventory | Principal, owner, purpose, identity type, and consuming systems. |
| Permission evidence | Role/policy, resource scope, effective permissions, inheritance, test date, and negative tests. |
| Provisioning test | Request, identity, environment, start/end times, outcome, and created resources. |
| Exceptions / requests | Quota increase requests, capacity reservations, approvals, owner, ETA, and remaining conditions. |

Do not rely solely on screenshots of usage percentages. Retain accessible sources or metadata-rich exports. Quota and capacity data change quickly; record timestamp, scope, and collector. If dashboards lag, note the lag or use an alternate verification source.

### Sample Evidence Record

```yaml
evidence_id: EV-INFRA-004
service: checkout
release: "release-candidate"
environment: production
scope:
  account_or_project: "commerce-prod"
  region: "region-a"
  cluster: "prod-cluster-1"
  namespace: "commerce"
resource:
  type: cpu
  quota_limit: "100 vCPU"
  current_usage: "62 vCPU"
  reserved_demand: "18 vCPU"
  planned_peak_demand: "24 vCPU"
  headroom_after_reservation: "20 vCPU"
source: "Link to quota dashboard or platform report"
captured_at: "2026-12-01T10:00:00+07:00"
owner: "Platform capacity owner"
review_status: needs_review
limitations:
  - "Need to confirm whether failover demand overlaps with rollout"
```

This is an illustrative template showing evidence structure. Values are not real quotas and should not be copied as standards. In real records, each resource type needs consistent units, clear scope, and source links.

### Sample Permission Matrix

| Principal | Action | Resource scope | Rationale | Verification evidence |
|---|---|---|---|---|
| CI/CD identity | Deploy/update workload | Namespace `commerce` | Releasing checkout versions | Policy/RoleBinding and deployment test |
| Checkout workload identity | Read payment config secret | Designated secret | Connect to payment dependency | Identity binding and positive/negative tests |
| On-call role | Read logs/metrics, run approved runbook actions | Assigned dashboards and resources | Incident investigation | Effective permissions and drills |
| Recovery identity | Restore backups and create recovery resources | Backup vault/recovery project | Post-incident recovery | Restore exercise and audit trail |

The matrix must reflect effective permissions. If permissions come from groups or inherited policies, note the granting source. Never store secret values or tokens in the table.

## 9. End-to-End Example: Preparing Infrastructure for Order API

Suppose an Order API is preparing to deploy a new version on Kubernetes. The service runs 6 replicas normally, can scale up to 12 replicas, and uses a managed database, queue, and object storage. During rolling updates, the system may run 2 extra temporary pods. When one zone fails, workloads must shift to remaining zones.

### Demand to Determine

- CPU and memory requests/limits per pod, including sidecars.
- Normal, maximum, rollout surge, and auxiliary pod counts.
- Whether node pools have enough capacity when the autoscaler adds nodes.
- Whether namespace quotas suffice for requests/limits and object counts.
- Whether subnets have enough IPs for pods/nodes/load balancers and failover.
- Whether the database has enough connections, storage, IOPS, and replica capacity.
- Whether the queue has enough throughput and consumer capacity under traffic spikes.
- Whether the CI/CD identity can deploy, and the workload identity can access the right secrets, queues, and storage.
- Whether on-call can read dashboards/logs and run approved runbook steps.

### Initial Calculation Example

Suppose each pod requests 500m CPU and 768 MiB memory. With 6 baseline pods, base request is 3 vCPU and 4.5 GiB. If the autoscaler reaches 12 pods, workload request is 6 vCPU and 9 GiB. If rollout surge allows 2 extra pods above current replicas, quotas and cluster capacity must cover concurrent growth under the actual rollout strategy. Also account for sidecars, daemonsets, system reservations, and other workloads on the node pool.

If namespace quota has only 1 vCPU request headroom left, the autoscaler cannot scale to 12 pods even if the cluster has free nodes. If the namespace has sufficient quota yet the node pool hits its node ceiling or the region lacks suitable instances, pods can get stuck Pending. If workloads schedule yet the service account cannot read secrets, the application still fails. These three cases require different evidence and remediation.

### Permission Test Example

The CI/CD identity needs to update Deployments in namespace `orders`, without needing read access to all cluster secrets. Order API's workload identity needs to read the specific database connection secret and write to the order queue; it does not need permissions to create ClusterRoles or edit network policies. On-call roles need to read logs/metrics and run steps documented in runbooks, while deleting databases or altering IAM requires separate approvals.

Reviewers must check both allowed and denied actions. If the workload identity can read its designated secret yet can also read another service's secrets, least privilege is not met even though the app runs.

## 10. Acceptance Criteria for Quotas, Capacity, and Permissions

Criteria should be written in verifiable form. The table below provides examples; actual thresholds must align with workload, architecture, and organizational policy.

| ID | Acceptance condition | Verification method |
|---|---|---|
| INF-QUOTA-01 | Compute, storage, network, and dependency quotas in the exact account/region cover agreed baseline, peak, rollout, and failover. | Reconcile quota snapshots, usage, reservations, and demand models. |
| INF-HEADROOM-02 | Headroom after accounting for shared workloads still satisfies approved scaling/recovery scenarios. | Capacity calculations and historical usage data. |
| INF-PROV-03 | Essential resources can be provisioned within required release/recovery windows. | Provisioning tests or capacity confirmations with source and timestamp. |
| INF-NET-04 | Subnets/IPs, load balancers, routes, and endpoints suffice for deployment and failover by design. | Network inventory, IP utilization, and connectivity tests. |
| INF-STOR-05 | Storage classes/tiers meet capacity, IOPS, throughput, and attach/recovery behavior. | Storage profiles, quotas, and test results. |
| INF-IAM-06 | CI/CD, workload, autoscaler, on-call, and recovery identities hold least-privilege permissions in the exact scope. | Effective policy reviews, positive/negative tests, and audit logs. |
| INF-OPS-07 | On-call responders can access telemetry and execute assigned runbook operations. | Access tests and incident exercises. |
| INF-EVID-08 | Evidence includes source, scope, timestamp, owner, limitations, and reviewer. | Evidence register and link verification. |

A criterion should be marked passed only when evidence proves the exact scope. For instance, last week's quota snapshot may no longer be representative if multiple teams recently deployed workloads. A staging provisioning test does not prove production shares the same quota. A policy file does not prove effective permissions if groups or inherited policies exist.

## 11. Handling Missing Quotas, Capacity, or Permissions

When gaps are found, first classify root cause to choose the right action.

| Issue | Candidate remediation | Required evidence before closing |
|---|---|---|
| Low quota | Submit quota increase; reduce footprint; switch regions or design if appropriate. | New quota approval and snapshot confirming new limit is active. |
| Lacking regional capacity | Choose verified alternate instance type/zone; reserve capacity if supported; adjust failover plan. | Capacity confirmation or provisioning test in new zone/type. |
| Subnet out of IPs | Expand subnet per network process; allocate new subnet; adjust IP architecture. | IP plan, updated routes/policies, and connectivity tests. |
| Storage shortfall | Choose suitable tier, raise quota, or adjust IOPS/throughput. | Test results and capacity/storage profile confirmation. |
| Missing permissions | Grant exact role/scope via approval workflow; update workload identity or binding. | Effective permissions, positive/negative tests, and audit record. |
| Excessive permissions | Narrow scope, remove unnecessary roles/groups, add expiration or approvals. | Post-change policy and negative test confirming denial. |
| Slow provisioning | Adjust lead times, pre-provision suitable resources, or alter release/recovery strategy. | Re-measured provisioning time and updated runbook. |

Do not close a finding simply because a quota increase request or permission ticket was submitted. Evidence must confirm the change is approved, active, and verified in the required scope.

If remediation cannot finish before release, assess impact: the service may fail to scale, fail to shift regions, fail to restore, or on-call may be blocked from necessary actions. Risks require an owner, mitigation, due date, and authorized risk acceptance per policy. A gap breaking recovery capability or blocking dependency access may justify holding readiness.

## 12. Sustaining Quotas and Permissions in Operations

Quotas and permissions are not static. Growing traffic, added tenants, architectural changes, new regions, cluster upgrades, or on-call rotations can render prior evidence stale.

Ongoing maintenance should include:

- Trending quota usage and headroom with alerts before limits are hit.
- Including quota/capacity reviews in growth planning, peak seasons, major releases, and DR drills.
- Checking permissions when on-call responders, service owners, pipelines, or workload identities change.
- Periodically auditing group memberships, role bindings, inherited policies, and break-glass access.
- Re-checking provisioning after platform, region, subnet, storage class, or service tier changes.
- Updating runbooks when provisioning, escalation, or recovery procedures change.
- Decommissioning test resources, stale identities, and temporary permissions once no longer needed.

Significant infrastructure changes should trigger re-evaluation of relevant ORR criteria. For example, raising maximum replicas requires re-checking CPU/memory quotas, node pools, IPs, database connections, queue throughput, and autoscaler permissions. Moving workloads to another region requires checking regional quotas, subnets, storage, key management, DNS, network routes, and workload identity permissions.

## 13. Common Misconceptions

**Remaining quota means sufficient capacity.** Quota is only an allowance ceiling; the provider may still lack physical capacity in a specific zone or machine type.

**Cluster CPU headroom means a namespace can create pods.** The namespace may have hit its ResourceQuota or admission policies may reject the workload.

**Pending pods always mean insufficient CPU.** Causes can include memory, node selectors, taints/tolerations, affinity, storage, IPs, quotas, or policies. Read events and scheduler conditions instead of guessing.

**Deploy permissions mean the app has runtime permissions.** Pipeline identities and workload identities usually differ; verify each principal separately.

**Admin permissions guarantee deployment success.** Quotas, capacity, network policies, admission controls, and dependency health can still block provisioning.

**Roles declared in files equal effective permissions.** Group memberships, inherited roles, and resource policies can expand or restrict actual access.

**Staging matches production so production checks are unnecessary.** Differences in accounts, regions, quotas, networks, and policies can invalidate results.

**A pending quota request is good enough.** Only approved, active, and verified quotas count as passing evidence.

**Broad permissions reduce deployment risk.** Excessive permissions enlarge blast radius upon credential compromise or operator error. Grant role-appropriate permissions and verify effective access.

## 14. Pre-ORR Practical Checklist

Before concluding infrastructure and environments are ready, verify:

- [ ] Account/project/subscription, region/zone, cluster, namespace, and evaluated version are identified.
- [ ] Compute, memory, storage, network, IP, database, queue, and dependency quotas are cataloged.
- [ ] Baseline, peak, burst, growth, rollout, failover, and recovery demands are estimated.
- [ ] Quota limits, usage, reservations, and headroom are reconciled in the exact scope.
- [ ] Actual capacity is verified or appropriate provisioning evidence exists.
- [ ] Subnets/IPs, storage tiers, load balancers, connections, and dependency limits are checked.
- [ ] Deployer, workload, autoscaler, on-call, and recovery identities are distinguished.
- [ ] Effective permissions, scope, inheritance, least privilege, and auditing are verified.
- [ ] Permitted actions and out-of-scope denied actions are tested where appropriate.
- [ ] On-call responders are verified able to view telemetry and execute required runbook steps.
- [ ] Evidence includes source, timestamp, owner, scope, limitations, and reviewer.
- [ ] Quota requests, capacity gaps, or permission findings have owners, due dates, and closure criteria.
- [ ] Open risks have an authorized approver and a review date.

Verification is complete only when service demand is reconciled against quotas and capacity in the exact environment, required identities hold appropriate permissions, and evidence enables reviewers to independently validate conclusions. When these conditions change, update records so readiness decisions continue to reflect the service's true operability.
