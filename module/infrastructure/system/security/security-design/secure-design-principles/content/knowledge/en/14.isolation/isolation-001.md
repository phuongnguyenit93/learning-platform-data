# How Does Isolation Differ from Compartmentalization?

## 1. Two Related Concepts That Are Not Synonymous

**Isolation** and **compartmentalization** both aim to limit impact when a component fails, is compromised, or operates beyond its privileges. However, they answer **two different design questions**:

- **Compartmentalization:** *Which domains should the system be divided into so that a single incident does not affect everything?* This is a decision about **how to group assets, functions, privileges, and impact scopes**.
- **Isolation:** *What actually prevents one domain from unauthorizedly affecting another?* This is a decision about **boundaries and enforcement mechanisms for separation** among principals, processes, data, networks, or resources.

In a multi-tenant learning platform, dividing data and workloads into domains for **School A**, **School B**, **grading**, **file processing**, and **administration** is a compartmentalization choice. Enforcing that the file-processing worker **cannot** use the grading service's credentials, read School B's grades, or call admin IAM is an isolation problem.

**In short:** compartmentalization determines **which impact zones are needed**; isolation determines **how those zones are separated and how interactions across them are controlled**. They complement each other rather than being competing technologies.

### 1.1. Learning Outcomes

After this lesson, learners can:

1. Correctly distinguish the goals of isolation and compartmentalization in an architectural decision.
2. Evaluate trust boundaries, user/workload permissions, shared resources, and cross-zone bypass paths.
3. Explain isolation levels of processes, containers, VMs, networks, databases, tenants, KMS, and queues; without confusing technology names with security evidence.
4. Design examples that reduce **blast radius**, reduce attack surface, and ensure secure defaults.
5. Write **security objectives**, negative tests, failure tests, and measurement methods to prove both zoning and actual isolation.

This topic belongs to the secure design principles group and relates directly to **least privilege, secure defaults, defense in depth, fail securely**, and pre-deployment architecture review.

## 2. Comparison by Goal, Subject, and Evidence

| Criterion | Isolation | Compartmentalization |
| --- | --- | --- |
| **Focus** | Preventing unauthorized interaction, access, or failure propagation across a boundary. | Identifying and organizing groups of assets, workloads, or privileges into multiple impact domains. |
| **Primary question** | "Is domain A genuinely unable to read/modify/consume domain B's resources outside the contract?" | "If A is compromised or fails, what else is placed in the same zone and will be affected?" |
| **Unit of analysis** | A boundary between principals, processes, workloads, data, or resources. | A set of domains: tenants, functions, environments, sensitivity levels, processing groups, fault domains. |
| **Design output** | Rules for cross-boundary communication; enforcement mechanisms and violation tests. | A map of zones, privilege scopes, and maximum acceptable impact. |
| **Common mechanisms** | OS process isolation, VM boundary, IAM, AuthZ, RLS, network filtering, sandbox, quotas. | Grouping by tenant, function, environment, data, key, queue, or risk; then selecting isolation mechanisms. |
| **Risk if missing** | Boundaries exist only on diagrams; uncontrolled cross-zone access paths or dependencies remain. | Even with individual boundaries, overall privileges and dependencies can still be too broad; incidents spread widely. |
| **Verification evidence** | An actor knowing the endpoint/ID is still denied; a faulty job cannot read out-of-scope data or consume out-of-scope resources. | Simulating failure in one domain and measuring affected tenants/services/assets against the initial objective. |
| **Relationship** | One of the ways to **enforce** compartment boundaries. | Tells you **what should be isolated**, at what level, and for what consequence. |

Both are **design principles**, not product names. An architecture can have very few services yet still achieve strong compartmentalization and isolation; conversely, it can have hundreds of microservices where everything shares a `platform-admin` credential, leaving the zones purely on paper.

### 2.1. A Very Short Example

A company has systems for **students**, **grade management**, and **report export**.

- The decision *"to separate PDF conversion tasks from grade management functions"* is **compartmentalization** by function/risk.
- The decision *"the PDF worker runs with a dedicated workload identity, has no Grade DB access, no network route to IAM admin, and only reads/writes files for the assigned job"* is **isolation** for that zone.
- The decision *"a failing file-processing worker does not slow down the grade-lookup API beyond SLO"* relates to **resource and fault-domain isolation**.
- The decision *"no single account can modify policies across all zones without dedicated privileges and controlled workflows"* limits **isolation-bypass paths at the control plane**.

## 3. The Same System Viewed Through Two Map Layers

We can view an architecture through an **impact-zone map** and an **enforcement-boundary map**.

### 3.1. Compartmentalization Map: Dividing the System by Consequence

```mermaid
flowchart TB
    subgraph Z1["User and API Domain"]
        G["API Gateway"]
        A["Learning API"]
    end
    subgraph Z2["Private Data Domain"]
        DB[("Grade Store")]
        OBJ[("Private Documents")]
    end
    subgraph Z3["Untrusted Data Processing Domain"]
        Q[("Preview Queue")]
        W["PDF Preview Worker"]
    end
    subgraph Z4["Privileged Administration Domain"]
        IAM["IAM / Secrets / Deployment"]
    end

    G --> A
    A --> DB
    A --> OBJ
    A --> Q
    Q --> W
    W --> OBJ
```

This diagram helps explain **why assets are grouped** by trust level and responsibility: user-uploaded files go to a worker with parser risk; student grades and administrative keys require different scope restrictions. However, **a Mermaid subgraph is not a security boundary**.

### 3.2. Isolation Map: Who Can Cross Which Boundary?

```mermaid
flowchart LR
    U["User"]
    API["Learning API / PEP"]
    AUTH["Verify identity + resource permission"]
    W["PDF Worker"]
    J[("Verified job")]
    FILE[("Scoped File Store")]
    GRADE[("Grade DB")]
    ADMIN["IAM Admin"]

    U -->|"Verified session"| API
    API --> AUTH
    API -->|"Scoped query"| GRADE
    API -->|"Create job"| J
    J --> W
    W -->|"Only permitted job/file"| FILE
    W -.->|"No permission"| GRADE
    W -.->|"No permission"| ADMIN
```

Only the second diagram shows **boundary-crossing conditions**. To claim "even a compromised worker cannot read grades," you must actually verify this via IAM, database privileges, endpoint authorization, and network policy; dashed arrows are merely **design requirements**, not proof of enforcement.

### 3.3. Two Verification Questions That Cannot Replace Each Other

- If we only know there are five domains without knowing who can access those domains, **we cannot conclude that isolation is achieved**.
- If we know a process has a strong filesystem sandbox but still holds the decryption key for all tenants' data, **we cannot conclude that the blast radius is small**.
- A system must **design risk-based zones first**, then **prove boundaries through privilege and failure testing**.

## 4. "Isolation" Has Many Levels: Specify What Is Separated from What

The phrase "the workload is isolated" is easily misunderstood. You must clearly state the **subject, boundary, mechanism, assumptions, and failure modes**.

| Isolation Layer | What Is Separated | Example Mechanisms | Cannot Conclude Solely from That Mechanism |
| --- | --- | --- | --- |
| **Process** | Address space and OS privileges of a process | Process boundaries, OS user/permissions | Does not protect if the process holds broad credentials or the kernel is exploited. |
| **Container** | Runtime environment, process tree, mount, network namespace, configured resources | Namespaces, cgroups, capabilities, seccomp, sandbox runtime | Containers do not automatically provide VM-level boundaries; multiple containers may share a kernel or namespace. |
| **VM** | Guest OS / execution space on a hypervisor | Virtual machine isolation | Not an absolute guarantee against hypervisor bugs, shared configurations, host admin access, or leaked credentials. |
| **Network** | Connectivity between workloads or zones | Firewall, security group, NetworkPolicy, service-mesh policy | Restricted reachability does not mean tenant/action AuthZ is correct. |
| **Identity and privilege** | Principals and granted capabilities | IAM, service account, short-lived credential, scoped grant | Does not limit data access if the same credential is granted system-wide permissions. |
| **Data** | Rows, document sets, tenants, copies | Row-level security, dedicated DB/schema, object ACL and AuthZ | An admin query or copies in logs/backups can still cross boundaries. |
| **Keys/secrets** | Permission to use keys by purpose/dataset | KMS grants, key separation, envelope encryption | If one principal can decrypt every key, isolation is degraded. |
| **Resources/availability** | CPU, RAM, pools, queues, connections, I/O | Quotas, bulkheads, timeouts, queue partitions | Shared dependencies like DB, KMS, or IdP can still propagate failures. |
| **Administration/change** | Permission to alter configs/guardrails, deploy, restore | Separate admin plane, SoD, approval, audit, JIT | A compromised global admin can dismantle all underlying isolation layers. |

A product typically needs **multiple forms of isolation simultaneously**. For example, a worker processing untrusted PDF content needs a runtime sandbox, low-privilege identity, restricted egress, resource limits, and job verification before reading files. Using a separate container alone does not achieve all of those goals.

## 5. Isolation Does Not Necessarily Require Large Compartmentalization

The two principles can still appear independently within a narrow scope.

### 5.1. Having Isolation Without Splitting the System into Many Large Domains

A monolithic application can enforce:

- Regular users and administrators have different privileges.
- The upload/conversion process runs under a dedicated OS account without sensitive DB permissions.
- A single database enforces per-tenant/row authorization.
- An administrative route accepts only authorized principals.

Here there are multiple **isolation boundaries**, even though the application has not been split into dozens of microservices or separate clusters. Compartmentalization can be implemented solely at the **privilege and data** layers rather than separating deployment technologies.

### 5.2. Having Compartmentalization on Diagrams but Weak Isolation

A system has `grades`, `documents`, `billing`, and `analytics` services, each in its own namespace, yet:

- All use the same database owner account.
- Every container has an environment variable containing a master API key.
- All workloads can call admin endpoints over the network.
- The backend does not check `tenant_id`.
- A CI/CD runner can freely modify IAM, KMS, and backups.

This is **superficial compartmentalization**. When one container is compromised, its privileges and connectivity can breach the other zones. Renaming namespaces or increasing the number of services does not replace access control.

### 5.3. Two-Dimensional Matrix

|  | **Weak Isolation** | **Verified Isolation** |
| --- | --- | --- |
| **Unclear Compartmentalization** | Many assets/privileges concentrated together, access paths hard to reason about; high blast radius. | Some boundaries have protections, but shared dependencies and overall privileges have not been actively narrowed. |
| **Clear Risk-Based Compartmentalization** | Diagrams show multiple domains, yet one bug/credential can cross all boundaries; "illusion of isolation." | Zones reflect risk levels and boundaries are verified via policies, runtime, and tests, containing incidents. |

This matrix is **qualitative**. "Verified" does not mean zero risk; you must document limitations of the kernel, hypervisor, control plane, shared infrastructure, and operational privileges.

## 6. Tenant Partitioning: A Problem Requiring Both Principles

Suppose a SaaS platform serves three schools. Each school has its own classes, submissions, grades, teachers, and documents. The requirement is that **tenant A must not access tenant B's data or tasks**, even if it knows the IDs.

**Compartmentalization** asks: how should data domains be separated by tenant, are any data types sensitive enough to need a dedicated zone, and is environment/region separation needed?

**Isolation** asks: do the API, database, cache, storage, export, and workers **actually deny cross-tenant access paths**?

### 6.1. All Data Models Require Enforced Boundaries

| Model | Compartmentalization | Isolation That Must Be Proven |
| --- | --- | --- |
| **Shared tables with `tenant_id`** | Logical domains per tenant within the same tables. | Queries/authorization, RLS if used, tenant context, connection pooling, exports/search/jobs are all properly scoped. |
| **Dedicated schema** | Each tenant has its own schema space within the same DB engine. | DB grants, search path, and role privileges; application does not use an account that bypasses all schemas. |
| **Dedicated database** | Each tenant has a more separated DB and data lifecycle. | Credentials are genuinely separated; service selects the right DB from verified identity; backups and admin access are controlled. |
| **Dedicated instance/cluster** | Compute and DB domains are more independent, potentially reducing noisy neighbors. | Shared control plane/CI/CD/IdP still hold high privilege; network and KMS configs are not opened beyond need. |

No model is automatically secure just because it "separates more." Dedicated databases can still be read en masse if a report service holds admin privileges across all DBs. Shared tables can still meet requirements if permissions and queries are properly designed, tested, and operated, although the blast radius of a severe bug may be larger.

### 6.2. Backend Authorization Example

```python
# Illustrative pseudocode; not production-ready code.
def read_grade(request, grade_id):
    actor = verify_identity(request)
    if actor is None:
        raise Unauthorized()

    tenant = verify_active_tenant_membership(actor)
    grade = grade_repo.find_scoped(
        grade_id=grade_id,
        tenant_id=tenant.id,
    )
    if grade is None:
        raise NotFound()

    if policy.authorize(
        actor=actor,
        action="grade:read",
        resource=grade,
        context={"tenant_id": tenant.id},
    ) != "ALLOW":
        raise Forbidden()

    return serialize_authorized_fields(actor, grade)
```

This is an example of **isolation at the data/application layer**: even if the client supplies a valid `grade_id`, permissions are evaluated against verified identity and the actual resource. To achieve the intended compartmentalization scope, equivalent rules must apply to other APIs, exports, batch jobs, GraphQL, caches, search indexes, downloads, backups, and admin tools.

**A notable weakness:** if the response returns grades with proper authorization, yet logs record raw submissions from all tenants into a broadly accessible observability system, **the data boundary has been breached via a secondary path**.

## 7. Workloads Processing Untrusted Data: A Case Requiring Strong Isolation

Workloads handling user-uploaded files best illustrate the difference. Compartmentalization places the worker in a **high-risk / low-trust domain** because parsers can have bugs. Isolation ensures that when a worker is compromised, the attacker cannot go beyond the worker's minimal privileges.

### 7.1. Threat Scenario

The application lets learners upload PDFs. A worker converts PDFs into preview images and stores results in private object storage. At the same time, the platform has a Grade DB and a KMS key for signing certificates. Assume an attacker can exploit a bug in the PDF processing library, achieving code execution **within the worker process**.

Consequences that must be blocked:

- No reading/modifying grades of any tenant.
- No retrieving secrets or signing certificates.
- No altering IAM policies or creating new high-privilege principals.
- No deleting backups or accessing data unrelated to the job.
- No generating CPU/queue load that degrades grade lookup availability for others beyond SLO.

### 7.2. Compartmentalization Design

Partition domains by risk and responsibility:

```text
Domain A: Gateway + Business API
Domain B: Sensitive student/grade data
Domain C: Untrusted PDF upload and processing
Domain D: Certificate signing keys and privileged secrets
Domain E: IAM / control plane / backup
```

This is a **compartmentalization** choice: placing assets into zones with different isolation goals.

### 7.3. Isolation Design for Domain C

```mermaid
flowchart TB
    API["Upload API: verifies user"]
    JOB[("Job record with tenant, input, scope")]
    QUEUE[("Preview queue")]
    W["PDF Worker: sandbox + workload identity"]
    INPUT[("Scoped input bucket")]
    OUTPUT[("Scoped preview bucket")]
    GRADE[("Grade DB")]
    KEY["Certificate signing key"]
    IAM["IAM Admin"]

    API --> JOB
    JOB --> QUEUE --> W
    W -->|"Only job input"| INPUT
    W -->|"Only job output"| OUTPUT
    W -.->|"No permission"| GRADE
    W -.->|"No permission"| KEY
    W -.->|"No permission"| IAM
```

For the dashed paths to be genuinely blocked, you must combine:

1. **Separate workload identity:** the worker does not share a role with the grading API.
2. **Job-scoped authorization:** the job record holds verified tenant/resource/version; the message queue does not prove authorization by itself.
3. **Appropriate runtime sandbox:** drop OS privileges, grant no host access or unnecessary kernel privileges, restrict filesystem/IPC.
4. **Network egress:** allow only required dependencies; no connectivity to admin plane / Grade DB.
5. **Data and keys:** object ACLs, KMS grants, and DB roles block out-of-job access; input/output cannot self-select scope from forged messages.
6. **Resource limits:** CPU, RAM, processing time, file size, and concurrency limits to prevent cascading overload.
7. **Audit/response:** observe out-of-scope calls, and maintain ability to revoke identity and isolate the worker pool during incidents.

Here, isolation **is not just a single sandbox**, but a set of assurances that can be evaluated independently or additively.

### 7.4. Difference Between Isolation and Compartmentalization When a Worker Is Compromised

| Finding | Compartmentalization Reading | Isolation Reading |
| --- | --- | --- |
| Worker and Grade DB are drawn in separate domains | Domain separation decision has sound rationale | Does not yet prove the worker lacks DB privileges. |
| Worker has its own service account but can still `SELECT *` across all tenants | Privilege zones were not scoped properly | Data boundary failed; must restrict DB/authorization. |
| Worker has no network route to Grade DB | Domain separation goal is supported | One network boundary is blocking; still need to assess intermediary services and secrets. |
| Worker can call a high-privilege Report API to export data | Impact propagation path exists across zones | Isolation fails via **confused deputy** even though the firewall blocks direct DB access. |
| Worker has dedicated CPU limits and queue | Operational failure scope is intentionally partitioned | Required evidence is that high worker load does not bring down other functions. |

## 8. Process, Container, and VM Isolation Levels: Do Not Equate Technology Names with Trust Levels

### 8.1. Process Isolation

Operating systems typically use processes with separate address spaces, filesystem permissions, and system mechanisms to restrict direct access to other processes. However, processes can communicate via sockets, IPC, shared files, or APIs. If two processes run under the same broadly privileged user and share credentials, the effective boundary may be weak.

A worker processing malicious files should generally not run with the same OS privileges as an administrative service merely because both belong to one application.

### 8.2. Container Isolation

Containers leverage kernel mechanisms such as namespaces, cgroups, and process privileges to create a constrained execution environment. However:

- Multiple containers share the same kernel; a kernel/runtime bug or over-privileged configuration can affect other containers.
- Containers in the same Kubernetes pod typically share a network namespace; a sidecar can connect to listeners within the pod.
- `privileged`, host mounts, host networking, access to the container runtime socket, or an over-privileged service account token can weaken isolation.
- NetworkPolicy depends on the actual CNI plugin and enforcement implementation, not "having a YAML file means it is blocked."
- Mounted secrets/tokens or shared environment variables can open data boundaries even when filesystems and PIDs are separated.

Therefore, the claim **"running in Docker/Kubernetes makes untrusted input safe"** is not a technical conclusion backed by sufficient evidence.

### 8.3. VM/Hypervisor Isolation

A VM provides a guest OS with its own virtualized system space; in some threat models, this boundary is stronger than containers sharing a kernel. However:

- Hypervisor, host, or device/driver bugs remain a risk.
- Shared disks, credentials, management APIs, and network connectivity can negate the boundary.
- Operating images, patches, snapshots, telemetry, and recovery adds overhead.
- Not every workload needs its own VM; the isolation level should match the consequences if exploited.

**Isolation level must be based on attacker assumptions.** Parsers handling unknown files may require specialized sandboxes, hardened containers, or VMs/microVMs when risk and platform demand it. Internal workers handling only verified data may not need the same boundary; nevertheless, IAM and data permissions must still be restricted.

### 8.4. How to Write an Architectural Decision

Instead of "runs in a separate container," write:

> The worker processing untrusted documents runs in a runtime separated from APIs containing sensitive data; no host privileges, no mounted secrets outside its task, network egress restricted to designated input/output zones, credentials scoped per job, and resources capped by quotas; the runtime boundary level is selected per the threat model and verified by tests.

This statement clearly specifies **subjects, boundaries, privileges, controls, and evidence** rather than just naming a technology.

## 9. Network Isolation Differs from Business Authorization

A dedicated VPC/subnet or service mesh can restrict **connectivity** but cannot replace decisions about **who may perform what action on which resource**.

For example, workload `grade-report-worker` is legitimately allowed to call `POST /internal/export`. If the API only checks that the source is on the private network and trusts the `tenant_id` supplied by the caller, the worker could export the wrong tenant's data. Network isolation permitted a **valid connectivity path**, yet business authorization remains broken.

### 9.1. Two Complementary Check Layers

| Layer | Checks | Example |
| --- | --- | --- |
| **Network/workload boundary** | Can the caller connect? Does the peer hold a valid service identity? | Only `report-worker-prod` may call Report Service. |
| **Business/resource boundary** | Does the caller or job have permission for the tenant, class, action, and revision? | Worker may only export the approved job for class L in tenant A. |

For services acting *on behalf of* a user, the backend must distinguish the **initiating actor** from the **effective workload identity**. A high-privilege service must not become a *confused deputy* allowing an under-privileged user to request out-of-scope data exports.

### 9.2. An "Internal" Endpoint Is Not Proof of Authorization

Paths like `/internal/*`, private IPs, localhost, cluster DNS, or an `X-Internal: true` header do not by themselves prove authority. Identity and appropriate permissions must be checked right where side effects can occur, while also controlling direct-origin access, admin routes, queue handlers, and batch jobs.

**Compartmentalization** helps place the "admin API" in a dedicated sensitive domain; **isolation** forces every path calling it to undergo authentication, authorization, scoping, and fail-secure behavior.

## 10. Data Isolation and Commonly Overlooked Copies

A system can enforce authorization correctly on the primary database and still leak data through copies. This is especially critical when the compartmentalization goal is **data isolation by tenant or sensitivity level**.

### 10.1. Data Paths to Inventory

- Primary database, read replicas, materialized views, and caches.
- Attachments, preview renders, thumbnails, signed URLs.
- Search indexes, analytics warehouses, data lakes, and batch reports.
- Message queues, dead-letter queues, event logs, and retry payloads.
- Logs, traces, audit records, crash dumps, heap snapshots.
- Backups, snapshots, restore points, and development environments with copied data.
- ML/ETL pipelines or external integrations receiving data under contract.

If School A's grades are protected in the Grade DB, yet a production dump is opened in a shared test environment without equivalent permissions, data isolation by tenant/sensitivity **has been broken on the backup path**.

### 10.2. Distinguishing Encryption from Isolation

Encryption is an important protection layer; **encryption at rest** does not by itself create a per-tenant authorization boundary if a single service can decrypt every record and return plaintext to any caller.

Consider **purpose/domain-scoped keys**, per-workload KMS grants, key rotation, and envelope encryption where appropriate. However, you must verify **who may call decrypt**, key scope, and decrypted data return paths. Even a separate key per tenant fails to deliver the intended isolation if one master role has full access to all keys.

### 10.3. Separating Read, Write, and Administrative Privileges

A service allowed to read documents to generate previews does not need permission to delete backups. A security officer allowed to read audit logs does not necessarily need permission to modify/delete audit logs. A requester should not be able to self-approve and execute high-impact changes.

This is where isolation combines with **least privilege** and **separation of duties** to protect integrity, not just data confidentiality.

## 11. Failure Isolation: Zoning to Contain Fault Propagation

Compartmentalization is not only concerned with intrusion. It also defines **fault domains**, where an infrastructure failure, overload, or dependency outage is expected to affect only a bounded scope. **Failure isolation** consists of the mechanisms that actually enforce that limit.

For example, a grade-lookup API and a video-transcoding worker share a single worker pool. When a large volume of videos arrives, all threads are consumed and the grade API stops responding. The system has two business functions, but lacks resource isolation between them.

### 11.1. Failure Isolation Tools

| Resource/Dependency | Mechanism | What to Measure |
| --- | --- | --- |
| **CPU/RAM** | Limits, reservations, dedicated workload pools, process/resource isolation | Impact on latency and memory of other zones when one zone overloads. |
| **Worker/queue** | Queue partitions, per-job-type consumer pools, concurrency limits, fair scheduling | Backlog, queue age, and processing throughput of other tenants/functions. |
| **Database** | Pool quotas, query timeouts, workload management, read replicas where appropriate | Connection exhaustion, lock contention, query p95/p99. |
| **API** | Rate limits, request budgets, bulkheads, overload shedding | Error rates and response times per tenant. |
| **Outbound calls** | Deadlines, retry budgets, circuit breakers, safe fallbacks | Retry storms and impact when a provider goes down. |
| **Storage** | Quotas, lifecycle policies, file and batch size limits | Whether one tenant can exhaust storage space/I/O. |
| **Rollout** | Canary releases, blast-radius limits, rollbacks, change windows | Whether a config/policy bug propagates to all tenants simultaneously. |

**Note:** fail securely remains mandatory. When the authorization service fails, never substitute `ALLOW` to preserve availability. You may temporarily deny sensitive features while continuing to serve public content or independent functions.

### 11.2. Watch Out for Shared Failures

Two separate worker pools may still share a DB, IdP, KMS, DNS, cluster control plane, or logging system. When a shared component fails, multiple domains are impacted. To understand actual blast radius, you must map **shared dependencies** and test overload, misconfiguration, network faults, policy errors, and key loss.

You do not need to duplicate every piece of infrastructure. Instead, define **acceptable impact limits**, shared dependency points, redundancy/load-shedding measures, and an appropriate cost level.

## 12. Relationship to Other Secure Design Principles

| Principle | Impact on Zoning and Isolation |
| --- | --- |
| **Least privilege** | Restricts credentials, service accounts, and data grants within each domain; limits impact if a principal is compromised. |
| **Secure defaults** | New zones default to no unnecessary connectivity or privileges; secrets are not automatically provisioned broadly. |
| **Defense in depth** | Combines runtime sandboxes, IAM, AuthZ, DB grants, network controls, and auditing based on risk; never relies on a single barrier. |
| **Fail securely** | When policy, key, identity, or job state cannot be verified, do not open boundaries just to complete the task. |
| **Complete mediation** | Every boundary crossing is subject to currently effective decisions; no indefinite `ALLOW` caching. |
| **Non-bypassability** | Secondary APIs, jobs, queues, admin routes, and direct-origin paths cannot bypass mandatory checkpoints. |
| **Separation of duties** | Anyone modifying IAM privileges or zone partitions does not automatically hold propose–approve–execute authority for all sensitive changes. |
| **Economy of mechanism** | Choose just enough zones and tools, reducing overlapping rules and hard-to-verify policy logic. |
| **Open design** | Do not rely on hiding subnet names, namespaces, endpoints, or isolation technologies. |

**Compartmentalization describes the structure of the domains**, while isolation describes a substantial portion of the **assurances at the boundaries**. The remaining principles help select privileges, establish defaults, handle failures, and prove boundaries cannot be bypassed.

## 13. Design Process: From Partitioning to Verifying Isolation

### Step 1. Inventory Assets and Threat Scenarios

Identify data, keys, grading systems, billing functions, reports, admin tools, file-processing workers, and shared resources. Write concrete scenarios such as: "PDF worker compromised," "instructor token leaked," "tenant A floods queue," "KMS unavailable."

### Step 2. Define Acceptable Blast Radius

For example:

> **OBJ-ISO-01:** When `preview-worker-prod` is compromised within the scope of its credentials and runtime, the actor has no permission to read/modify Grade DB, sign certificates, delete backups, or alter IAM.

> **OBJ-ISO-02:** When tenant A drives conversion load above its quota, tenant B can still look up grades within the defined SLO under the stated test conditions.

These objectives are testable, unlike "must be well isolated."

### Step 3. Partition Domains by Asset, Trust Level, and Consequence

This step leans toward **compartmentalization**. Separate environments, tenants, sensitive data, functions handling untrusted input, admin planes, and resource/queue groups as needed. Clearly state the owner and rationale for each domain.

### Step 4. Map All Cross-Boundary Flows

Include HTTP/RPC, queues, webhooks, cron jobs, batches, databases, caches, search, logs, backups, CI/CD, KMS, and the control plane. Every path must specify caller, principal, action, resource, scope, and conditions.

### Step 5. Select Corresponding Isolation Mechanisms

Define process/container/VM boundaries, workload IAM, data authorization, DB grants/RLS, network controls, object ACLs, KMS grants, sandboxes, resource quotas, and runtime guards. Default to denying paths not required.

### Step 6. Inspect Cross-Zone Bypass Paths

Ask whether an actor from domain C can:

- Obtain tokens/secrets belonging to domain B?
- Call a high-privilege service to perform actions on its behalf (*confused deputy*)?
- Use forged queues/jobs or internal endpoints to trigger side effects?
- Use admin APIs / CI/CD to alter boundaries?
- Read data from replicas, analytics, backups, or logs?
- Saturate shared resources?

### Step 7. Build a Test Suite Aligned with Isolation Objectives

Include **positive tests**, **negative tests**, **failure injection**, **revocation**, and **cross-tenant tests**. Verify data state and unintended side effects, not just HTTP status codes or a single blocked network request.

### Step 8. Measure, Monitor, and Update on Deployment

Measure p95/p99, number of reachable services, IAM permissions, number of accessible tenant datasets, queue backlog, revocation latency, policy drift, and recovery scope. Whenever adding services, jobs, vendors, environments, or admin paths, update the zone map and isolation evidence.

## 14. Test Matrix: Proving Isolation Boundaries Hold

Suppose `Preview Worker` has been separated from `Grade DB`, `Certificate KMS`, `Admin API`, and other tenants' jobs.

| ID | Scenario | Expected Result |
| --- | --- | --- |
| `ISO-01` | Worker has a preview job with valid tenant/action | Reads input and writes output within permitted scope. |
| `ISO-02` | Worker uses its own credentials to read Grade DB | Blocked by privileges, network path, or both; no data leaked. |
| `ISO-03` | Worker attempts to call certificate-signing KMS key | KMS/IAM denies; no unauthorized valid signature produced. |
| `ISO-04` | Worker calls admin API to alter IAM policy | Cannot alter policy; audited/alerted as appropriate. |
| `ISO-05` | Queue message claims `tenant_id=B` while original job belongs to A | Worker reconciles against job record and does not read/create output for B. |
| `ISO-06` | User A knows the exact `grade_id` of B | API/DB denies cross-tenant access. |
| `ISO-07` | An export or batch endpoint queries the same Grade DB | Same security objective applies; no bypass path exists. |
| `ISO-08` | Worker loses network or PDP fails | Does not fail open to access sensitive data. |
| `ISO-09` | Revoke worker credentials before job runs | New actions are denied within the defined revocation window. |
| `ISO-10` | Malicious PDF upload drives high worker CPU/RAM usage | Sandbox/quotas contain overload per test objective. |
| `ISO-11` | Large conversion queue backlog | Other tenants' grade-lookup API still meets target SLO. |
| `ISO-12` | Worker attempts unauthorized export via Report API | High-privilege service does not become a confused deputy. |
| `ISO-13` | Preview result accessed via an invalidated signed URL | Denied per designed scope/expiry and revocation mechanism. |
| `ISO-14` | A tenant has data copies in search/index/backup | Copies do not open unauthorized cross-tenant access paths. |
| `ISO-15` | Additional replica enabled or network policy changed | No new cross-boundary path appears; tests are re-run. |
| `ISO-16` | Shared IdP/PDP failure affects multiple domains | Incident is detected; handling follows fail securely and availability targets. |
| `ISO-17` | Caller has valid service identity but lacks business permission | Cannot abuse "internal" status to invoke sensitive actions. |
| `ISO-18` | New API and worker versions deployed via canary | No excess permissions or fault propagation outside the defined rollout zone. |

### 14.1. Tests Must Use a Grounded Attacker Model

In a controlled environment, testing can **assume a worker has been compromised** and evaluate what the worker's principal/runtime can do. There is no need to exploit real vulnerabilities or attack production. Results help answer:

- Which services can the worker reach?
- If reachable, do those services enforce authorization checks?
- With its current credentials, which datasets can the worker read?
- Can it escalate via secrets, admin APIs, CI/CD, queues, or intermediary services?
- Does worker failure cause unacceptable unavailability for other functions?

### 14.2. Distinguishing Compartmentalization Tests from Isolation Tests

**Compartmentalization test:** trigger an incident in zone C, observe **which domains and how many users/tenants** are affected; compare against the defined blast-radius map.

**Isolation test:** attempt to interact **across a specific boundary** using an under-privileged actor/job; verify `DENY` outcome, zero side effects, and zero data leakage.

A single test can serve both purposes, but reports should separate **consequence scope** from **boundary enforcement**.

## 15. Operational Metrics: Do Not Only Count Zones or Containers

Metrics should correspond to architectural promises.

| Metric | How to Measure | Most Relevant To |
| --- | --- | --- |
| **Assets/tenants reachable by a single principal** | Review IAM, API/DB grants, negative tests, and authorized call paths | Blast radius / compartmentalization. |
| **Percentage of boundary-crossing paths with enforcement** | Inventory APIs, RPCs, jobs, admin, exports, data copies, and test coverage | Isolation / non-bypassability. |
| **Sensitive services reachable by worker** | Inspect network/IAM and paths through intermediary services | Isolation. |
| **Credentials/keys shared across multiple domains** | Inventory secrets and KMS grants | Both: shared privilege propagation points. |
| **Cross-tenant read/write violations** | Unauthorized-access tests and triaged production audits | Data isolation. |
| **p95/p99 impact when one zone overloads** | Per-function/tenant failure injection | Failure isolation and blast radius. |
| **Time to revoke/isolate an incident domain** | Drills for revoking credentials, locking jobs, isolating pools | Containment capability. |
| **Policy/config drift** | Compare IAM, network, DB, and deployment state against baseline | Boundary reliability. |
| **Operational cost per zone** | Deployment time, policy count, logs/metrics, tickets, and config errors | Architectural trade-offs. |

### 15.1. Illustrating a Measurement

Suppose the platform sets a target: a tenant overloading conversion must not push another tenant's grade API p95 above **250 ms** under a defined test workload. Experiment results (**illustrative** figures) show that before separating queues/worker pools, p95 was **430 ms**; after adding quotas and dedicated pools, p95 dropped to **210 ms**.

This is **local availability evidence** for isolation under the measured conditions; it neither proves data is protected from unauthorized access nor guarantees every failure mode. You must combine it with IAM/tenant negative tests and inspect shared dependencies such as DB/KMS/IdP.

### 15.2. Cost of Deeper Partitioning

Each domain can introduce its own roles, policies, keys, network rules, dashboards, pipelines, backups, and support workflows. Splitting into too many zones can increase misconfigurations and make policies hard to understand. Choose based on the consequences of a boundary failure, the required level of control, and maintainability.

**A good architecture does not necessarily have more services; it has boundaries that are sufficiently clear, strong, and verifiable.**

## 16. Common Pitfalls in This Problem Space

**Mistake 1 – Using the two terms interchangeably.** Calling a separate namespace "compartmentalized and isolated" without examining permissions or call paths. Separate the zoning decision from the enforcement mechanism.

**Mistake 2 – Equating physical separation with data authorization.** A dedicated database or VM is still insecure if one service has full access across all tenants. Both identity and data authorization are required.

**Mistake 3 – Looking only at the network.** Good NetworkPolicies do not stop a high-privilege service from being tricked into acting on someone's behalf; also enforce AuthZ by action/resource and verify jobs.

**Mistake 4 – Trusting containers to guarantee absolute isolation.** Containers share a kernel and can be configured with privileged/host mounts; evaluate the runtime against the threat model and reduce privileges.

**Mistake 5 – Ignoring the control plane.** A principal allowed to alter IAM, KMS, or deploy any service can break boundaries even when the data plane has firewalls.

**Mistake 6 – Forgetting data copies.** Logs, analytics, search, backups, signed URLs, and queues can create cross-domain leaks even when the primary DB is right.

**Mistake 7 – Ignoring noisy neighbors.** Strong tenant data isolation does not mean strong tenant traffic isolation; quotas, pools, and per-tenant SLO measurements are needed.

**Mistake 8 – Multiple layers trusting the same forged source.** Two middlewares both trusting a client-supplied `tenant_id` are not two independent barriers. Use an authoritative source for every decision.

**Mistake 9 – Dropping controls on dependency errors.** Policy timeouts must never cause internal services to default to `ALLOW`; fail securely and design appropriate operational procedures.

**Mistake 10 – Testing only the happy path.** A worker generating a valid preview does not prove it cannot modify grades or call admin APIs. Negative/failure tests are required.

## 17. Practical Exercise: Partitioning Zones and Proving Isolation

A platform has `Learning API`, `Grade Service`, `Document Store`, `Preview Worker`, `Certificate Signer`, `Analytics Job`, and `Deployment Runner`. There are two tenants A and B. Currently:

- Each service sits in its own namespace, but all use the `platform-admin` credential.
- Grade Service and Analytics Job access a multi-tenant database using the same role that can read/modify every record.
- Preview Worker processes user-uploaded PDFs and has the certificate-signing secret mounted "for shared convenience."
- All background tasks share one queue and one worker pool; malformed PDFs slow down grade updates.
- Route `/internal/grades/export` only trusts `X-Internal: true`.
- Backups, search indexes, and logs are stored in a broadly readable area.
- The runner can modify IAM and deploy to any environment without approval.

### Requirements

1. Identify **at least five compartmentalization decisions** and **at least five corresponding isolation controls**, without confusing the two groups.
2. Write two security objectives: one for confidentiality/cross-tenant protection, and one for containment when Preview Worker is compromised.
3. Explain why separate namespaces do not guarantee isolation.
4. Propose a strategy to separate service accounts, DB/KMS/queue privileges, and restrict the control plane.
5. State how to handle shared dependencies and noisy-neighbor risks.
6. Write three negative tests, one failure test, one revocation test, and one positive test.
7. Choose three metrics sufficient to report isolation and blast radius after the changes.

### Suggested Answer

| Required Compartmentalization | Boundary to Enforce (Isolation) | Verification |
| --- | --- | --- |
| **Tenants A and B** have separate data domains | Tenant-scoped API/DB queries, per-resource permissions, DB grants/RLS where appropriate | A knowing B's data ID is still denied. |
| **Preview Worker** separated from Grade/Signer | Sandbox, dedicated workload identity, no DB/KMS permissions, restricted egress | Worker cannot read grades or sign certificates. |
| **Certificate Signer** has a dedicated key zone | KMS grants only for the legitimate signing service; no key-admin for workers | Worker credentials cannot sign. |
| **Analytics** has a controlled read-only domain | Read access scoped to approved datasets/tenants, no modifying source data | Analytics cannot update grades. |
| **Conversion queue** separated from grade tasks | Dedicated consumer pool, concurrency/CPU/queue quotas, and backpressure | High PDF load does not push grade API past SLO. |
| **Control plane** separated from data plane | Admin IAM, JIT/SoD, approvals, audit, environment-scoped runners | Runner cannot grant itself global privileges outside the workflow. |
| **Backups/logs/search** have clear data and access scopes | ACLs/retention, tenant scoping, audit, and secure restore paths | Users/workers lack access to out-of-scope copies. |

**OBJ-TENANT-01:** Every path reading/modifying private data of tenant B permits only actors or workloads authorized within scope B; an actor from A cannot access B merely by knowing an ID or endpoint.

**OBJ-WORKER-01:** If Preview Worker is compromised within the scope of its identity and runtime, that principal cannot read/modify grades, use certificate signing keys, or alter IAM, while worker overload does not degrade other tenants' grading functions past the defined SLO.

**Negative tests:** tenant A user reads grade B; Preview Worker uses its credentials to call KMS signing or Grade DB; Analytics Job attempts to update grades. **Failure test:** generate heavy load on the preview queue in a sandbox and measure the grade API. **Revocation test:** revoke the worker identity then retry new jobs/APIs within the revocation window. **Positive test:** an authorized user viewing their own grades and a worker processing a valid preview job both succeed.

**Evidence:** actor/action/resource matrix, effective infrastructure policies/privileges, final data/state, audit logs, fault propagation rate, per-tenant p95/p99, and number of paths to sensitive services. You cannot conclude based on namespace count alone.

## 18. Checklist When Explaining and Designing Both Principles

- [ ] Clearly distinguish **compartmentalization = organizing zones** from **isolation = protecting boundaries**, without mixing terms.
- [ ] Security objectives cover impact scope, data, privileges, and availability before picking containers/VMs/namespaces.
- [ ] Domains are partitioned by risk, tenant, function, sensitivity, environment, and fault domain where appropriate.
- [ ] All cross-boundary paths (API, RPC, queue, worker, admin, batch, backup) are enumerated.
- [ ] Identity, action, resource, tenant, context, state, and expiration are identified at each enforcement point.
- [ ] Separate service/workload identities with no unnecessary system-wide administrative credentials.
- [ ] Runtime isolation (process/container/VM/sandbox) is evaluated against the threat model, never treated as absolute.
- [ ] Network/egress filtering complements business AuthZ rather than replacing it.
- [ ] Tenant data and copies such as caches, search, logs, analytics, and backups are protected within proper scope.
- [ ] KMS, keys, and secrets are used only by principals with a need; key-admin permissions are not granted to regular workers.
- [ ] Quotas/bulkheads/queue separation exist to isolate noisy neighbors per SLO.
- [ ] IdP, PDP, DB, KMS, CI/CD, and control plane have been evaluated as shared dependencies.
- [ ] Policy/identity failures do not fail open or grant cross-boundary privileges.
- [ ] Positive, negative, cross-tenant, failure, concurrency, and revocation tests exist in a controlled environment.
- [ ] Blast radius, reachability, effective privileges, p95/p99, revocation lag, and recovery scope are measured.
- [ ] Residual risks, owners, architectural decisions, technical limitations, and re-verification plans are documented.

**Conclusion:** If **compartmentalization** is deciding "which compartments do we need and where do we want an incident to stop," then **isolation** is building and verifying "what stops incidents, privileges, or data from crossing into another compartment." A system that only draws zones on a diagram without enforced boundaries will have a **larger blast radius than expected**; a system with a few technical boundaries but without proactive risk-based compartmentalization may still harbor shared privileges and shared failures. Secure design needs both: choose zones based on assets and consequences, then apply least privilege, default deny, layered controls, and evidence-backed testing to prove the boundaries genuinely protect the system.
