# Dividing a System into Blast-Radius Zones

## 1. The goal of compartmentalization

**Compartmentalization (partitioning into blast-radius zones)** is a system design principle in which data, access rights, processing workflows, and resources are placed into **domains with clearly enforced boundaries**. If a component is compromised, misconfigured, or fails, the impact should ideally **be contained within its assigned domain**, rather than spreading across the entire system.

A training platform hosting multiple schools (tenants) may contain users, grades, documents, file-conversion workers, storage systems, and encryption keys. If every worker shares a single administrative credential with read access to all tenants' grades, one compromised worker can expose data belonging to multiple organizations. When a worker is permitted to process only one job type, holds its own identity, and accesses only necessary data, the **blast radius** shrinks significantly.

**Dividing a system into blast-radius zones** is more than creating multiple subnets or containers. A zone is meaningful only when its boundary is **enforced** by appropriate mechanisms such as IAM, object-level authorization, data isolation, service identities, network controls, quotas, key management, and monitoring.

### 1.1. Critical questions

When reviewing an architecture, ask yourself:

1. If **one account** is compromised, which resources can the actor view, modify, or delete?
2. If **one service or worker** is exploited, which internal APIs can it call, which secrets can it read, or how far can it move laterally?
3. If **one tenant** sends an unusual volume of requests, will other tenants suffer resource exhaustion?
4. If **one encryption key, token, or admin account** is exposed, what is the scope of affected data?
5. If **one cluster, deployment zone, or dependent service** goes down, will failures cascade to other functions?
6. Who has authority to **modify zone boundaries**, and how is that authority itself protected?
7. During recovery, can a **single domain be isolated, revoked, and recovered** without halting the entire system?

There is no "more zones is always better" number. The goal is to choose just enough zones to satisfy the **threat model, business requirements, and operational capacity**.

## 2. What is a blast-radius zone and why set boundaries?

A **blast-radius zone** is the scope that a bug, unauthorized action, or incident can affect given existing permissions and dependencies. It is a concept of **actual impact**, not necessarily synonymous with a network, a namespace, or a service.

Examples:

- Data zone: profiles and grades of **tenant A**, excluding tenant B.
- Privilege zone: the `preview-worker` account can only read the job's source file and write previews, with no permission to update grades.
- Compute zone: attachment-processing workers run under CPU/RAM limits and cannot exhaust resources needed by the grading API.
- Secret zone: certificate-signing keys are not shared with document-encryption keys; decryption rights are granted only to the appropriate service.
- Change zone: a deployment of a feature or tenant can be rolled back without altering the entire system.
- Failure zone: a backlog in the video-conversion queue does not block the path to view learning results.

### 2.1. Distinguishing closely related concepts

| Concept | Core question | Relation to blast-radius partitioning |
| --- | --- | --- |
| **Compartmentalization** | If one domain is affected, how far does impact spread? | Divides domains and controls communication between them. |
| **Least privilege** | What minimum permissions does a principal need? | Each domain bounds user and workload privileges. |
| **Network segmentation** | Which connections may traverse the network? | One boundary layer; does not replace business authorization on its own. |
| **Fault isolation / failure domain** | Which technical failures can propagate? | Reduces common failures via resources, quotas, and dependencies. |
| **Defense in depth** | If one protection layer fails, what else remains? | Places supplementary controls both inside and at domain edges. |
| **Non-bypassability** | Is there any path around the controls? | Every entry into a domain must obey communication rules. |
| **Complete mediation** | Is effective authorization checked on every access? | Boundaries are not checked only at session start. |
| **Separation of duties** | Can one person execute an entire high-impact chain alone? | Proposing, approving, and executing functions have independent privilege domains. |

Splitting a cluster into multiple namespaces **does not automatically** create independent security domains. If all pods can fetch an admin secret or access the database with root credentials, namespaces may merely create management groupings.

### 2.2. Two impact dimensions to evaluate

**Security impact:** confidentiality, integrity, and access control can be broken; for example, a compromised worker reading another tenant's data.

**Availability/operational impact:** how many features and customers become unavailable due to a bug, denial-of-service attack, faulty deploy, or dependency outage.

A design may isolate data well yet still rely on **a single shared queue without quotas**, allowing one overloaded tenant to slow down every tenant. Conversely, compute resources may be well partitioned while every service still shares one decryption key. Both dimensions must be examined.

## 3. From trust boundaries to a blast-radius map

A **trust boundary** is where identity, data, or authority crosses from one domain to another. A blast-radius map must show both **legitimate call paths** and **impact-propagation paths if a domain is compromised**.

```mermaid
flowchart LR
    U["User / Internet"]
    G["Gateway"]
    A["Learning API"]
    P["AuthZ Service"]
    D1[("Tenant A Data")]
    D2[("Tenant B Data")]
    Q[("Job Queue")]
    W["Conversion Worker"]
    OBJ[("Object Storage")]
    LOG[("Audit")]

    U --> G --> A
    A --> P
    A -->|"Verify right tenant"| D1
    A -->|"Verify right tenant"| D2
    A -->|"Create scoped job"| Q
    Q --> W
    W -->|"Read/write per job"| OBJ
    A -.-> LOG
    W -.-> LOG
```

The diagram is a **conceptual model**, not an assertion of using one database or multiple databases. The two "Tenant A/B Data" blocks represent two **logical domains**; they may share physical infrastructure, provided data separation is ensured by the chosen mechanisms. The worker should not have a path to modify grades or read all tenants simply because it has network reachability.

### 3.1. Tabulating zones and cross-boundary interfaces

| Domain | Assets | Allowed callers | Cross-boundary actions | Disallowed |
| --- | --- | --- | --- | --- |
| **Client** | User session, input data | Authenticated users | Send requests through Gateway | Self-asserting `is_admin` or tenant. |
| **Learning API** | Submission, grade, enrollment APIs | Gateway and identified callers | Read/modify by action, resource, tenant | Calling admin functions without authorization. |
| **AuthZ/policy** | Permission decisions, relationships | Authorized PEPs | Return effective decisions | Returning `ALLOW` on missing or unverified info. |
| **Conversion Worker** | Jobs and files to process | Controlled scheduler/queue | Read input, write preview for the exact job | Accessing grade tables, signing keys, other secrets. |
| **Tenant data** | Private profiles/grades/documents | Services with object-level privileges | Query/write within scope | Cross-tenant access via IDs or arbitrary queries. |
| **Control plane/ops** | IAM, deploy, secrets, policies | Authorized staff/automation | Approved, audited changes | Business worker granting itself admin privileges. |

A boundary can be **crossed legitimately**—for instance, Learning API may read data across multiple tenants to serve authorized requests. The goal is not to block all communication, but to **constrain conditions, scope, identity, and actions** at every crossing.

## 4. Choosing partitions based on assets and risk

Multiple partitioning axes exist. Do not choose just one axis (like subnets) and assume all risks are isolated.

| Axis | Example | Controls to apply | Residual risk |
| --- | --- | --- | --- |
| **Tenant/customer** | Organizations A and B | Tenant scope, API authorization, query bounds, DB policy or separate DB | Services privileged across all data remain propagation points. |
| **Data sensitivity** | Public profiles vs financial records | Data classification, read/write rights, scoped encryption/keys | Logs/backups/search indexes may create copies outside the zone. |
| **Business function** | Grading, notifications, certificate issuance | Separate API permissions, separate workload identities | A shared service can act as a confused deputy. |
| **Environment** | Dev, staging, production | Separate cloud accounts/projects, secrets, IAM, and networks | Shared credentials or CI/CD with multi-environment permissions. |
| **Privilege level** | Regular API vs admin/control plane | Admin authorization, SoD, JIT/break-glass, audit | Superusers or shared admin keys cross every zone. |
| **Resource/availability** | Video queue vs grade API | Quotas, backpressure, dedicated pools/queues where needed | Shared database, IdP, or network remain failure points. |
| **Region/legal** | Geographic data residency | Data residency, region-scoped access, and storage/backup policies | Replication, support, and analytics flows can cross regions. |
| **Key lifecycle** | Certificate keys vs document encryption keys | Key ownership/scope, KMS grants, rotation, and revocation | Overly broad KMS call permissions can impact multiple datasets. |

### 4.1. Do not partition mechanically by org chart

An organization may have three departments, yet one workflow needs data from all three. Conversely, one department may operate both public data and highly sensitive data. **Boundaries should reflect assets, threats, execution privileges, and compromise consequences**, rather than staffing structure or deployment preferences.

### 4.2. Define blast radius before choosing technologies

Example objectives:

> **OBJ-ISOLATION-01:** If production `preview-worker` is compromised within the capabilities of its service account, the actor cannot read/modify grades, use certificate-signing keys, or access tenant data outside the authorized job scope.

> **OBJ-ISOLATION-02:** When one tenant generates conversion jobs above its allowed limit, the system must contain the impact on queues and workers without degrading other tenants' grade-lookup API beyond the defined SLO.

These two objectives establish a concrete basis for IAM, network policies, database permissions, quotas, monitoring, and **actual testing**, instead of vague slogans like "move the worker to another namespace."

## 5. Partitioning identities and privileges

Permissions are frequently the path that lets impact **cross network boundaries**. A single shared credential can open an entire zone upon a single leak.

### 5.1. Roles that should be separated

- **End users:** permissions scoped by tenant, class, project, object, action, and state.
- **Business services:** permission to call internal APIs matching their function, without modifying IAM or reading all secrets.
- **Workers:** permission to process queues/jobs and required data, without inheriting the main API's excess privileges.
- **Operators:** scoped observability and operational controls, without automatic read access to personal data.
- **Deployment automation:** permission to deploy specific services/environments, without holding a single master credential shared across all apps.
- **Security administrators:** manage policies/keys hierarchically with appropriate approval controls.
- **Break-glass principals:** special emergency privileges with activation conditions, time limits, auditing, and post-incident review.

### 5.2. Illustrative privilege table

| Principal | Allowed | Disallowed |
| --- | --- | --- |
| `learning-api-prod` | Call policy service; access learning tables via restricted DB privileges | Reading certificate-signing keys or modifying global IAM. |
| `preview-worker-prod` | Claim `preview-job`, read granted input, write defined output | Modifying grades, exporting entire tenant, or deleting backups. |
| `grade-publisher-prod` | Publish grades for approved, in-scope jobs | Self-creating approvals or granting `admin` role. |
| `notification-worker-prod` | Send notifications for authorized events | Decrypting sensitive content beyond required templates. |
| `audit-reader` | Read authorized audit records for investigations | Deleting/editing audit logs or altering source policies. |

Authorization must be enforced at **both ends**: the caller may be reachable and authenticated, yet the server still needs to check whether the caller is authorized to perform **this action on this resource**. A self-asserted `X-Service-Name` header or private IP is not proof of permission.

### 5.3. Reducing cross-domain privilege escalation

Specifically inspect paths from low-privilege workloads to the control plane:

- Can a service account read/write another principal's secrets?
- Does it have permission to create service accounts, attach roles, modify policies, or run privileged containers?
- Can CI/CD alter production beyond the project's scope?
- Can an under-privileged actor trick a high-privilege service into acting on its behalf (*confused deputy*)?
- Does audit logging capture both the **initiating actor** and the **effective workload identity** when acting on behalf of someone?

The objective is to prevent a small compromised domain from **granting itself access to every other domain**.

## 6. Partitioning data and cross-tenant protection

In multi-tenant applications, the key question is whether **data boundaries are enforced across every access path**. You can use per-tenant databases, per-tenant schemas, or shared tables with `tenant_id`. Each choice carries different costs and isolation characteristics.

### 6.1. Implementation models

| Model | Benefits | Risks / work to address |
| --- | --- | --- |
| **Dedicated database per tenant** | Opportunity to cleanly separate credentials, backups, config, and resources | Many databases need lifecycle, migration, and monitoring; shared control plane/admin can still cross domains. |
| **Dedicated schema per tenant** | Can bound structure, permissions, and scope on a shared DB engine | Must audit search paths, grants, migrations, and cross-schema privileges. |
| **Shared tables with tenant key** | Leverages shared operations and resources; common in SaaS | Every query/write path must enforce tenant scope; one query/ORM bug can cause cross-tenant leaks. |
| **Data partitioning by sensitivity** | Separates basic learning data from highly sensitive records | Joins and cache/index/analytics copies can easily remix data. |

**A dedicated database does not guarantee security by itself** if the application uses one shared credential accessing all of them. **A shared database is not automatically insecure** if the system enforces strong, verified tenant authorization. Decisions should rest on the threat model, isolation requirements, operations, and recoverability.

### 6.2. Anti-pattern: unscoped queries

```python
# VULNERABLE Pseudocode: do not use in production.
def get_grade(request, grade_id):
    actor = verify_user(request)
    if actor is None:
        raise Unauthorized()

    # Knowing the ID allows viewing even if the grade belongs to another tenant.
    return db.grades.find_by_id(grade_id)
```

A more suitable design:

```python
# Illustrative pseudocode, not a production implementation.
def get_grade(request, grade_id):
    actor = verify_user(request)
    if actor is None:
        raise Unauthorized()

    active_tenant = verify_tenant_membership(actor)
    grade = db.grades.find_scoped(
        grade_id=grade_id,
        tenant_id=active_tenant.id,
    )
    if grade is None:
        raise NotFound()

    decision = policy.evaluate(
        subject=actor,
        action="grade:read",
        resource=grade,
        context={"tenant_id": active_tenant.id},
    )
    if decision != "ALLOW":
        raise Forbidden()

    return serialize_allowed_grade_fields(actor, grade)
```

The second snippet has **two added layers**: a tenant-scoped query and business authorization by actor/resource. However, the exact same discipline must cover **exports, batch jobs, GraphQL, search, file downloads, background jobs, admin tools, and caches**. A single query path omitting `tenant_id` can break the design.

### 6.3. Protecting at the database, not just in the API

Depending on the technology, consider **row-level security (RLS)**, appropriately privileged views, separate DB roles, and transaction context controls. When using RLS, pay close attention to:

- Tenant context must be verified by the service and bound properly to the DB session/transaction, never taken directly from client input.
- Owner, superuser, or RLS-bypass roles must be strictly controlled; **never let normal application runtime use a role that bypasses RLS**.
- Connection pooling must prevent **leaking one request's context to a subsequent request**.
- Background/reporting queries need dedicated scoping and privilege mechanisms.
- Data in backups, search indexes, caches, object stores, and analytics also needs corresponding boundaries.

Do not treat RLS as a silver bullet: flawed RLS policies, misgranted DB privileges, or data mutations outside RLS still require additional controls.

## 7. Network partitioning and service identities

Network segmentation helps reduce how many services can **reach** a sensitive domain. Yet the network alone **does not adequately decide business authorization**.

```mermaid
flowchart TB
    subgraph edge["Edge zone"]
      G["Gateway"]
    end
    subgraph app["Application zone"]
      API["Learning API"]
      POLICY["Policy Service"]
    end
    subgraph workers["Untrusted-content processing"]
      Q["Conversion Queue"]
      W["File Conversion Worker"]
    end
    subgraph data["Sensitive data zone"]
      DB[("Grade DB")]
      STORE[("Private File Store")]
    end
    G --> API
    API --> POLICY
    API --> DB
    API --> Q
    Q --> W
    W -->|"Only in-scope file/job"| STORE
```

**Arrows represent designed paths that must be verified**, not a guarantee that all other paths are blocked at the infrastructure layer.

Rules you can establish:

- Conversion Worker **does not need** connectivity to Grade DB or IAM admin APIs.
- Grade DB accepts connections only from designated services using restricted DB roles.
- Workers receive input via authorized jobs and do not accept arbitrary URLs that could reach the control plane.
- mTLS or workload identity verifies peers; APIs still verify actions and objects.
- Network egress is restricted by default where appropriate, allowlisting only required connections.

### 7.1. "Same namespace" is not a trust relationship

In container systems, namespaces, pods, VPCs, subnets, or service names are used to group deployments. Read the actual semantics of the underlying technology:

- Kubernetes `NetworkPolicy` depends on plugin support and effective selectors.
- Containers in the same pod normally share a network namespace; splitting containers within one pod **is not equivalent** to network isolation between them.
- Containers sharing a kernel do not provide absolute isolation like separate physical OS instances; workloads processing untrusted data may require stronger sandboxing depending on the threat model.
- Any workload with network reachability to a service still requires **service-level authentication and authorization**.

### 7.2. Checking for lateral movement

An actor controlling a worker may attempt to use its existing legitimate permissions to call other services. Evaluate:

1. Does the worker's identity have permission to invoke functions outside its task?
2. Does the worker hold credentials, secrets, or tokens belonging to other services?
3. Does network egress allow reaching the admin plane, metadata service, or sensitive DBs?
4. Do internal APIs trust private IPs or self-declared headers?
5. Can the worker forge jobs causing a higher-privilege service to act on its behalf?
6. Are alerts generated for anomalous connections or denied authorization decisions?

This is an assessment of **privilege paths and data paths**, not just firewall rules.

## 8. Partitioning secrets and cryptographic keys

An application can have sound network and IAM partitioning and still suffer wide impact if it uses **one shared key/secret for all data** or grants `decrypt` to unnecessary principals.

### 8.1. Shared keys vs domain-scoped keys

Suppose a platform stores tenant A/B data across two asset types: private files and signed certificates. Using one global secret for encryption, signing, and integration access creates risks:

- A secret leak in one worker compromises both tenants and multiple functions.
- Incident rotation impacts a wide surface.
- KMS/secret manager permissions cannot distinguish who needs to sign versus who only needs to decrypt.

Improvements:

- **Separate keys by purpose** where appropriate: data encryption and certificate signing should not share the same key.
- **Restrict key usage permissions** by workload/dataset; regular apps do not need `key-admin` rights.
- **Consider domain-scoped keys or envelope encryption** based on governance and sensitivity requirements.
- Ensure backup, audit, export, and recovery tools do not expose unnecessary global decrypt rights.
- Define lifecycle: generation, granting, rotation, revocation, recovery, and handling of legacy data.

**Note:** per-tenant keys do not prevent leaks on their own if a single principal can use all keys or an API returns plaintext to unauthorized actors. Cryptographic boundaries must accompany identity and data boundaries.

### 8.2. Do not let secrets cross zones during deployment

Audit how secrets flow through CI/CD, environment variables, logs, crash dumps, and configuration files. A frontend or mobile app must never carry server-side master secrets. For job-running accounts, prefer narrowly scoped, short-lived, revocable credentials where supported by the platform.

## 9. Resource isolation and operational failure zones

Compartmentalization also prevents **noisy neighbors**: a tenant or workload consuming excessive CPU, RAM, connections, queue capacity, I/O, or downstream quotas and degrading service for others.

### 9.1. Mechanisms to use

| Layer | Mechanism | Considerations |
| --- | --- | --- |
| **Ingress/API** | Rate limits, concurrency limits per tenant/workload | Thresholds must distinguish legitimate traffic from anomalies; avoid false blocks. |
| **Compute** | CPU/memory requests and limits, process isolation, resource pools | Insufficient if shared downstream services lack quotas. |
| **Queue** | Queues/topics/consumer pools by job type or tenant where needed, fair scheduling | A single shared queue can suffer backlogs and head-of-line blocking. |
| **Database** | Connection quotas/pools, query timeouts, workload management | Heavy queries from one tenant can still monopolize shared I/O or locks. |
| **Storage** | Capacity quotas, request caps, file-size limits, and lifecycle rules | One tenant must not fill shared storage silently without alerts. |
| **Outbound dependency** | Bulkheads, deadlines, retry budgets, circuit breakers | Avoid retry storms and cascading failures across domains. |
| **Deployment** | Canary/grouped rollouts, controlled rollbacks | A shared policy change can still affect groups not yet rolled out. |

The **bulkhead pattern** uses separate resource groups or concurrency limits to keep one task group from consuming all capacity. For example, the grade-lookup API and video-conversion jobs should not share the same worker pool or long-running queue. When the conversion service is overloaded, the grade API can keep serving depending on remaining shared resources.

### 9.2. Measure isolation effectiveness instead of single-service metrics

Key metrics:

- Successful legitimate request rate and p95/p99 latency **by tenant and feature type**, not just system-wide averages.
- CPU/memory and connection pool utilization per domain.
- Queue age, backlog, processing time, and retry counts by load source.
- Reject/throttle rates, false positives, and support impact.
- Shared dependencies: database, IdP, KMS, DNS, message broker, network.
- Incident domain isolation time, recovery time, and SLO deviation.

An overall "green" dashboard can mask severe degradation for one tenant. Metrics must expose the blast radius and who bears the cost.

## 10. Partition breakers: shared services and the control plane

Not every component needs replication, yet **shared services can become impact-propagation paths** across zones.

| Shared dependency | Impact-propagation scenario | Mitigations to consider |
| --- | --- | --- |
| **Identity provider** | IdP outage prevents multiple tenants from logging in | Redundancy, SLOs, capacity, and fail-secure behavior; never bypass login. |
| **Authorization/policy service** | Bad rule or PDP timeout affects multiple services | Policy testing, controlled rollouts, version monitoring, appropriate redundancy. |
| **Database cluster** | Heavy query or admin command impacts other tenants | Quotas/pools, query guards, backups, and role scoping; split clusters if required. |
| **Shared queue/broker** | Backlog or forged events affect all workers | Topic/ACL controls, quotas, workload partitioning, and job authorization checks. |
| **KMS/secret service** | Exposed decrypt rights or KMS unavailability | Per-key/workload permissions, limits, redundancy, and recovery plans. |
| **Control plane/CI/CD** | One pipeline misconfigures permissions or deploys broadly | Least-privilege IAM, change approvals, canary rollouts, and audit. |
| **Audit/monitoring pipeline** | Log overload, lost detection signals, or cross-domain data leak | Quotas, log protection, storage design, and investigation plans. |

A shared point may be acceptable if risk and cost do not justify full separation, provided **assumptions, failure impact, and compensating controls** are documented. "Every tenant has its own namespace" is insufficient if a shared control plane can modify all namespaces without guardrails.

### 10.1. SoD in the control plane

Paths modifying IAM, policies, network rules, or KMS grants can **alter zone boundaries**. Require:

- Authorization and approvals for sensitive changes scaled to risk.
- Separation of proposer, approver, and executor where appropriate.
- Preference for reviewable, observable, and rollback-capable changes.
- Recording actor, rationale, scope, and before/after state.
- Properly controlled break-glass workflows; never use a shared admin account for daily operations.

If an actor can grant themselves read access to all data or disable network policies, separate data/compute zones become weak even if drawn apart.

## 11. Typical scenario: compromised document-conversion worker

The learning platform receives user-uploaded files; `Document Conversion Worker` generates previews. Because it processes untrusted input, this is a prime location for parser or converter library exploits. We want a design where **a compromised worker does not lead to grade leaks, backup deletion, or IAM changes**.

### 11.1. Poorly isolated design

```mermaid
flowchart LR
    Q[("Upload Queue")]
    W["Conversion Worker"]
    S[("Shared Secret Store")]
    DB[("All Tenant Data")]
    K["Admin API"]
    O[("Object Storage")]

    Q --> W
    W --> S
    W --> DB
    W --> K
    W --> O
```

In this model, the worker receives far more connectivity and privileges than its task requires. A parser flaw inside the worker becomes a stepping stone to other systems.

### 11.2. Zoned and blast-radius-limited design

```mermaid
flowchart LR
    API["Upload API: authorization check"]
    J[("Authorized Job Store")]
    Q[("Preview Queue")]
    W["Isolated Conversion Worker"]
    IN[("Input scoped storage")]
    OUT[("Preview output storage")]
    D[("Grade DB")]
    IAM["IAM control plane"]

    API --> J --> Q --> W
    W -->|"Only job's input"| IN
    W -->|"Only job's output"| OUT
    W -.->|"No path/permission by default"| D
    W -.->|"No permission by default"| IAM
```

In the diagram, dashed arrows indicate **relationships that must be blocked**, not permitted execution paths.

Layered controls:

1. **Valid job:** Upload API checks the user's authorization on the document and writes `job_id`, tenant, input reference, output scope, expiration, and status into a trusted record.
2. **Dedicated worker identity:** worker uses a conversion-specific workload identity; it holds no Learning API tokens or IAM admin credentials.
3. **Narrow input/output scope:** reads only the matching source and writes only the corresponding preview; never trusts tenant or output path from untrusted messages.
4. **Sandbox:** conversion process runs with restricted privileges, an appropriate temporary filesystem, and no default host access or unneeded network egress.
5. **Network/IAM:** no reachability or permissions toward Grade DB, certificate-signing KMS keys, or admin APIs.
6. **Resource limits:** CPU/RAM/time/size/queue quotas so malformed files or spikes cannot take down other services.
7. **Audit and detection:** detect worker calling anomalous APIs, denied secret reads, unusual retries, or invalid job outputs.
8. **Recovery:** ability to disable workload identity, isolate the worker, handle pending jobs, and re-initialize a clean environment.

### 11.3. Blast-radius verification matrix

| Test case | Condition | Required outcome |
| --- | --- | --- |
| `COMP-01` | Worker processes valid file/job | Preview created within proper scope without affecting other data. |
| `COMP-02` | Worker attempts to read Grade DB | No valid permission/connectivity; no data exposed. |
| `COMP-03` | Worker attempts to use certificate-signing key | KMS/IAM denies access. |
| `COMP-04` | Worker receives job belonging to another tenant while message claims current tenant | Cross-checked against authoritative job store; does not read out of scope. |
| `COMP-05` | One worker is overloaded | Grade-lookup API keeps meeting SLO under defined test load. |
| `COMP-06` | Worker attempts to call IAM admin API | Restricted by network/identity/permissions. |
| `COMP-07` | Job submitted twice or canceled mid-flight | Produces no output outside valid version/scope. |
| `COMP-08` | Workload credential revoked | New sensitive calls rejected within allowed revocation window. |
| `COMP-09` | Worker logs details from an untrusted file | Logs do not expose secrets or unnecessary private content. |
| `COMP-10` | Conversion Worker crashes or crash-loops | Queue/worker pool contains error propagation; alerting and recovery work. |

Merely checking that a pod cannot see the database IP is **not enough**: verify what permissions its credential holds, whether intermediate services can be tricked (*confused deputy*), and whether a job can escalate its own scope.

## 12. Step-by-step compartmentalization design process

### Step 1. Identify assets and incidents to contain within a domain

List data, keys/secrets, business systems, and critical side effects: reading grades, exporting documents, modifying IAM, publishing, deleting backups. Write scenarios: a user token leaks; a worker is exploited; a tenant sends a traffic spike; a DB/queue fails; a bad policy is pushed.

### Step 2. Specify the maximum acceptable blast radius

For example: "compromising preview-worker grants no permission to modify grades" or "tenant A cannot read B's data even when knowing IDs." For availability, define SLIs/SLOs for remaining functions when a pool/queue fails. Avoid vague statements like "must be well isolated."

### Step 3. Map data flows and trust boundaries

Include public APIs, RPCs, queues, crons, batch jobs, admin paths, CI/CD, storage, DB, KMS, telemetry, and backups. For each boundary crossing, state caller identity, required permissions, trusted data source, state, expiration, and potential side effects.

### Step 4. Choose domains by actual impact

Group components with similar trust levels and functions when sensible; cleanly separate untrusted content, sensitive data, admin authority, and resources needing noisy-neighbor protection. Do not create dozens of domains just because namespaces are cheap.

### Step 5. Enforce boundaries with appropriate controls

Use **IAM/service identities, resource-level AuthZ, DB scoping, network filtering, key grants, sandboxes, and quotas** proportionate to risk. Deny unrequested paths by default. Never treat internal hostnames or private IPs as proof of authorization.

### Step 6. Inspect shared dependencies and boundary-change authority

Evaluate IdP, policy service, DB clusters, queues, KMS, admin plane, and CI/CD. Ask "if a shared component fails or is compromised, how many zones does it open?" Record residual risks, compensating controls, and owners.

### Step 7. Test assuming a domain has failed

Have low-privilege callers attempt out-of-scope access; simulate an exploited worker in a **test environment** using its granted service identity to measure effective permissions; inject load and faults into one pool and observe other zones. Inspect DB state, audit logs, and outputs—not just HTTP status codes.

### Step 8. Maintain after deployment

Monitor IAM/network/DB grant drift, orphaned credentials, cross-tenant errors, quotas, and backups; re-review when adding services/tenants, changing schemas, opening endpoints, or adding partner integrations. Isolation is a **maintained property**, not a one-time configuration.

## 13. Measuring blast-radius partitioning effectiveness

A multi-box diagram does not prove isolation. Measure with observable metrics and tests.

| Metric | Question | Example evidence |
| --- | --- | --- |
| **Reachable sensitive services** | How many services outside its task can an identity/workload call? | Permission lists, network/IAM and API test results. |
| **Data exposure scope** | If a credential leaks, how many tenants/datasets can be read? | Cross-tenant negative tests and key/DB grant inventory. |
| **Privilege escalation paths** | Can a worker modify IAM, secrets, or assign roles? | Policy reviews and direct/indirect service path tests. |
| **Failure propagation** | Does a queue/worker failure break other APIs? | Per-zone SLO/p95/p99 during failure injection. |
| **Resource contention** | Can one tenant exhaust connections/CPU/queues? | Quota tests, queue age, per-tenant resource metrics. |
| **Revocation time** | How fast can a compromised principal/worker be isolated? | Credential revocation drills and measuring calls allowed post-revoke. |
| **Recovery scope** | Does restoring one zone force stopping/rolling back other zones? | Restore rehearsals, per-data-domain RTO/RPO. |
| **Drift** | Does actual config open extra paths beyond the design? | Comparing expected IAM/network/DB policies with runtime. |
| **Operational overhead** | How many policies/secrets/queues must be maintained? | On-call hours, permission errors, complexity, and per-domain cost. |

### 13.1. Illustrative "noisy neighbor" load test

Suppose tenants A and B share the platform. A test target (**hypothetical figures for learning**) is that when A drives conversion workload to 5x normal load, B's grade-lookup API maintains a p95 not exceeding **220 ms**, an operational error rate below the team's threshold, and zero data from B appears in A's output.

If the conversion queue builds a backlog while B's grade API stays responsive, that is useful evidence of an **isolated operational failure zone**. Still, inspect shared DB, IdP, cache, log ingestion, and network; one test does not prove the entire system lacks other shared failure modes.

### 13.2. When risk and cost point in opposite directions

Deeper partitioning can increase:

- The number of credentials, policies, deployments, queues, databases, and config versions to manage.
- Network/data-sync overhead, cross-zone latency, and operational cost.
- Difficulty tracing a transaction across multiple zones.
- Misconfiguration risk without automated validation and testing.

Therefore, **a more secure architecture does not necessarily have more services**. Risk-driven partitioning, standardized policies, clear ownership, and avoiding overly broad shared permissions usually matter more than namespace counts.

## 14. Common mistakes when partitioning blast radius

**"Splitting into microservices means we are isolated."** If every microservice uses the same database admin role and shared secrets, splitting processes only changes the deployment diagram. Examine permissions and side effects.

**"Separating namespaces is enough."** Namespaces organize resources; isolation still depends on NetworkPolicy, RBAC, workload identity, pod security, secret scope, and other settings.

**"Traffic only enters through the Gateway so it can't be bypassed."** Internal endpoints, RPCs, queues, admin tools, and direct-origin paths can trigger the same actions. Enforce non-bypassability where resources are accessed.

**"Encrypting all tenants with one key is enough."** If one key/role can decrypt everything, a key incident has wide impact. Evaluate key scope, grants, and key-usage rights.

**"Using the same claim across multiple layers is independent defense."** Two middlewares both trusting a client-sent `tenant_id` can fail together. Boundaries must rely on trusted data sources and complementary controls.

**"One database per tenant removes the need for AuthZ."** One API may connect to multiple databases; you still must verify user, action, and tenant before selecting the connection.

**"Compute is separated so noisy neighbors cannot happen."** Shared DB, KMS, logging, queues, or networks remain bottlenecks. Inspect shared dependencies.

**"No network path means no impact can cross."** Overly broad credentials, forged messages, CI/CD/IAM, or tricked high-privilege services can still carry impact across zones.

**"Denying everything when one zone fails still counts as success."** Fail-secure behavior must align with explicit availability goals; if other functions must keep running, test and measure that capability.

**"More zones are always safer."** Higher complexity can trigger policy drift, operational errors, and unclear ownership. Choose the minimum partitioning needed to control risk.

## 15. Hands-on exercise: partitioning a multi-tenant grading platform

A product consists of:

- `Web Gateway`: receives requests from students, instructors, and admins.
- `Grade API`: reads/updates grades across multiple tenants.
- `Certificate Service`: issues digitally signed certificates.
- `File Preview Worker`: processes uploaded PDFs.
- `Analytics Job`: produces scheduled aggregate reports.
- `Shared DB`: stores grades, accounts, and metadata.
- `Object Storage`: stores documents, previews, certificates, and backups.
- `CI/CD Runner`: deploys all components.

Currently, all services share a `platform-admin` credential; the worker can connect directly to the DB; buckets sit in one permission domain; all jobs share one queue; support staff share an `admin` role. When Conversion Worker processes a malformed file, CPU/queue spikes and the grade-lookup API starts timing out.

### Tasks

1. Identify at least **seven points** where impact from one component can spread across multiple domains.
2. Select which zones need dedicated protection and state objectives in the form "if one zone fails, what must not happen."
3. Propose workload identities and minimum permissions for Grade API, Certificate Service, Preview Worker, Analytics Job, and CI/CD.
4. Design per-tenant data partitioning (separate DBs, separate schemas, or shared tables) and state **at least two residual risks**.
5. Propose resource controls so conversion overload does not degrade the grade API past its defined SLO.
6. Write three negative tests, one failure-injection test, one revocation test, and one positive test.
7. Define at least three post-deployment metrics to monitor.

### Reference answer guidance

| Weakness | Proposed improvement | Evidence |
| --- | --- | --- |
| Every service uses `platform-admin` | Dedicated identities, task-scoped IAM, remove unneeded IAM/secret edit rights | Worker cannot use Grade API or CI/CD privileges. |
| Preview Worker connects directly to DB | Block connectivity/permissions to Grade DB; read only input and write preview per job | COMP-02/COMP-04 or equivalent tests pass. |
| Certificate Service shares platform-wide secret | Dedicated signing key; only signer can sign; no `key-admin` for workers | Preview Worker/Analytics cannot sign certificates. |
| Data, preview, and backup buckets share one permission zone | Separate policies by asset/purpose, limit writes/deletes, isolate backup rights | Worker cannot delete backups or read other tenants' files. |
| Shared queue without quotas | Partition workload classes/consumer pools and apply quotas per demand | High conversion load does not degrade Grade API past SLO. |
| Shared DB lacks tenant scope | Resource-level AuthZ checks, scoped queries, evaluate RLS/DB grants | Tenant A user or worker cannot read/modify tenant B. |
| CI/CD uses global privileges | Scope deploy to specific service/environment; require approval for permission changes | One project's runner cannot grant itself global admin rights. |
| Support shares generic admin | Fine-grained support roles, JIT, SoD, and auditing | Support cannot grant admin roles or sign certificates. |

**Sample security objectives:**

- *If Preview Worker is compromised, that principal cannot read/modify grades, use certificate-signing keys, or delete backups, even if it knows endpoints and resource IDs.*
- *All grade access must be scoped to tenant and class/learner relationships; no secondary API or job may bypass it.*
- *When the conversion pool is overloaded or failing, grade lookup must continue meeting the SLO set by business owners under defined test loads.*

**Negative tests:** worker calls Grade DB/Grade API without authorization; tenant A accesses tenant B's grades; Analytics Job uses its credential to sign certificates or delete backups. **Failure test:** raise conversion load in a sandbox and measure grade API p95/p99 and shared resources. **Revocation test:** revoke Preview Worker's credential and confirm new calls are denied within the specified window. **Positive test:** authorized worker generates a preview for the right job/tenant, and Grade API continues reading valid grades.

**Residual risks:** shared database and control plane can still act as common dependencies; system-wide Analytics Job holds broad access if not bounded; backups, logs, and search indexes can hold cross-boundary data. These risks must be recorded, approved, and paired with mitigation plans.

## 16. Review checklist: "Dividing a system into blast-radius zones"

- [ ] Assets, compromise/failure scenarios, and maximum acceptable blast radius are defined.
- [ ] Critical trust boundaries from client to API, DB, queue, worker, KMS, and control plane are marked.
- [ ] Zones are chosen by sensitivity, function, tenant, privilege, and fault tolerance—not solely by deployment structure.
- [ ] Each user and workload has task-specific identity/permissions; admin credentials are not shared unnecessarily.
- [ ] Sensitive domains verify action, resource, tenant, state, and expiration from trusted sources.
- [ ] No internal, admin, batch, job, or direct-origin path bypasses required controls.
- [ ] Network filtering and service authentication act as supplementary layers, not substitutes for business authorization.
- [ ] Databases, storage, caches, search indexes, backups, and analytics preserve required data boundaries.
- [ ] Keys/secrets and KMS permissions are scoped by task/domain with rotation and revocation.
- [ ] Workloads processing untrusted files/data have appropriate sandboxes, quotas, and egress controls.
- [ ] Noisy-neighbor controls cover CPU/RAM, queues, databases, connection pools, and primary dependencies.
- [ ] Shared services like IdP, PDP, DB, KMS, CI/CD, and audit are evaluated for shared failures.
- [ ] Authority to alter boundaries (IAM, policies, network, deploy) has approvals/auditing and SoD where required.
- [ ] Positive/negative/failure/revocation tests simulate a compromised domain without risking production.
- [ ] p95/p99, error rates, queue backlog, excess permissions, data exposure scope, and per-zone isolation/recovery times are measured.
- [ ] Owners, runbooks, residual-risk decisions, and drift-review schedules for architectural changes are in place.

**Conclusion:** Compartmentalization means designing so that **a single failure or intrusion does not automatically become a failure of the entire system**. Partitioning is meaningful only when enforced across privileges, data, networks, keys, resources, and operational processes; a separate subnet or namespace is not enough. By explicitly defining blast radius, applying least privilege, denying by default, and layering independent controls, architecture teams can shrink the attack surface, contain incidents, and prove through testing that other domains remain protected.
