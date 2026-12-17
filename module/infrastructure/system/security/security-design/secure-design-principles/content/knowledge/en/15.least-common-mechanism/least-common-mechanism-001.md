# What Is Least Common Mechanism?

## 1. Concept: Reducing Unnecessary Shared Mechanisms

**Least common mechanism** is a security design principle that encourages **minimizing, to a reasonable degree, the mechanisms, state, and resources shared between principals or security domains that do not need to share them**. When multiple users, tenants, or services depend on the same mechanism, that mechanism can become an **unintended communication channel, a failure propagation point, a site of authorization confusion, or a high-impact point of compromise**.

This principle is commonly introduced as part of **Saltzer and Schroeder's** protection system design principles. The core idea is to limit the shared portion of a mechanism that multiple users depend on: the broader the shared surface, the more opportunities there are for one principal's actions to affect, observe, or exploit another principal. The original formulation paid particular attention to **unintended information channels**, while in modern architectures it also helps us reason about caches, queues, worker pools, credentials, databases, control planes, and shared dependencies.

**Example:** a learning platform serves two schools, A and B. If every request to fetch a grade record goes through a cache keyed by `grade_id` without distinguishing tenants, a record cached for A can be returned to B when IDs collide or an access path is flawed. If the two schools have properly scoped cache keys and the API always checks authorization on the resource, the risk of data leakage through the shared mechanism drops significantly.

> **Practical rule:** share a mechanism only when there is a clear reason; for parts that must be shared, restrict each principal's data scope, access permissions, state, resources, and effects.

### 1.1. Lesson Objectives

After this lesson, learners will be able to:

1. Explain why sharing mechanisms can create information channels, authorization confusion, and a large blast radius.
2. Distinguish **least common mechanism**, **economy of mechanism**, **least privilege**, **compartmentalization**, **isolation**, and **defense in depth**.
3. Identify critical sharing points: caches, queues, DB connections, storage, tokens/keys, service accounts, policy engines, logs, worker pools, and control planes.
4. Design trust boundaries and constrain interactions across users, tenants, or workloads while preserving the efficiency of shared infrastructure.
5. Write security objectives, build test matrices, and evaluate trade-offs before implementation.

This is part of **secure design principles**: applying least privilege, secure defaults, defense in depth, and fail-secure error handling, while reducing the attack surface and defining trust boundaries.

## 2. What Makes a Shared Mechanism a Risk?

A **shared mechanism** can be a software component, hardware resource, configuration, or state that multiple principals read, write, or depend on together. Sharing itself **is not a vulnerability**. Risk arises when principals have different trust levels, permissions, or purposes yet interact through that mechanism without appropriate boundaries.

Three common categories of consequences:

- **Information leakage:** A's data or signals become observable to B, directly via caches/logs or indirectly via response timing, resource state, or queue depth.
- **Integrity/authorization impact:** A alters shared state so that an operation by B executes with the wrong permissions, or acts on resources outside A's scope.
- **Failure propagation and availability degradation:** one tenant exhausts a connection pool, a failing job ties up a worker pool, or revoking a shared key disrupts multiple applications.

### 2.1. Distinguishing Types of Communication Channels

| Channel Type | Indicators | Examples |
| --- | --- | --- |
| **Designed and authorized channel** | Clear communication contract, permissions, data, and owner | Public document read API or authorized event queue. |
| **Direct uncontrolled bypass channel** | Shared cache, DB, file, or log returns data across domains without proper authorization | B receives A's cached response. |
| **Covert channel (unintended hidden channel)** | Transmitting or inferring information through state/signals not intended as a communication channel | A varies resource usage; B observes response time to infer a signal. |
| **Side channel** | An adversary observes execution characteristics to extract information | Timing/cache/memory access variations correlated with sensitive data under certain threat models. |
| **Availability impact channel** | One principal monopolizes or corrupts a shared resource | Tenant A submits many jobs, causing B's jobs to miss their SLO. |

A **covert channel** does not mean every shared cache creates an exploitable vulnerability. Attack feasibility depends on the degree of sharing, measurement resolution, threat model, and existing controls. However, the principle reminds us that **a mechanism that does not directly return data can still carry information through state and timing**.

### 2.2. Two Questions to Ask Before Sharing

1. **Who can control the shared state?** Read, write, delete, fill up, trigger key rotation, modify policy, enqueue jobs, reset cache, or change configuration.
2. **Who can observe or suffer consequences from that state?** Data, authorization decisions, errors, latency, quotas, logs, and availability status.

If both groups include principals that **should not affect each other**, the design must separate or protect the shared mechanism with verifiable controls.

## 3. Distinguishing Least Common Mechanism from Adjacent Principles

These principles overlap partially but address different questions.

| Principle | Primary Question | Example Decision |
| --- | --- | --- |
| **Least common mechanism** | Which mechanism/state is being unnecessarily shared across multiple principals? | Isolate cache entries, credentials, and worker pools by appropriate scope; control shared DBs. |
| **Economy of mechanism** | Can the security mechanism be made smaller, simpler, and easier to verify? | Use a single clear authorization check contract and remove complex exception branches. |
| **Least privilege** | What are the minimum permissions a principal needs to perform its task? | Notification Worker has no permission to modify grades or use the certificate signing key. |
| **Compartmentalization** | Which impact domains should the system be divided into? | Place tenant data, untrusted file processing, and the admin control plane in separate zones. |
| **Isolation** | What enforces the boundaries between those domains? | IAM, networking, DB grants, sandboxes, and quotas prevent permissions/effects from crossing boundaries. |
| **Complete mediation** | Is effective authorization checked on every resource access? | APIs, exports, and workers all re-verify the action and resource. |
| **Defense in depth** | If one control fails, what independent layers remain? | API AuthZ, DB permissions, scoped credentials, audit, and monitoring. |

### 3.1. Apparent Tension: Isn't Sharing Code Simpler?

**Economy of mechanism** may suggest sharing a single authorization library rather than reimplementing it repeatedly. **Least common mechanism** warns against sharing mechanisms. There is no inherent contradiction:

- **Sharing reviewed definitions and code** can keep policies consistent and reduce duplicated logic bugs.
- **Sharing state, secrets, or execution permissions** across multiple tenants/principals can create risk if not properly scoped.
- A **shared policy engine** can be appropriate if it has tenant scoping, workload authentication, administrative separation, and fault isolation; shared failure risks must still be documented.
- Copying all policy logic into multiple unsynchronized copies can increase bypasses, even though it removes a shared runtime dependency.

Therefore, the goal is not "one separate codebase per user." The goal is to **minimize the points where principals can affect each other against intended boundaries**, while keeping protective mechanisms consistent and maintainable.

### 3.2. One-Sentence Example for Each Principle

In a certificate issuance system:

- Separating the signing key from the document data encryption key: **least common mechanism** by purpose.
- Only Certificate Signer is permitted to use the signing key: **least privilege**.
- Signer lives outside the zone where the PDF parser runs: **compartmentalization**.
- The worker cannot invoke KMS signing even if compromised: **isolation**.
- Signing occurs only if the job and approval are valid at execution time: **complete mediation**.
- Using standard KMS APIs instead of writing custom signing cryptography: **economy of mechanism**.
- Combining IAM, business policy, and audit: **defense in depth**.

## 4. Mapping Shared Mechanisms in a System

To apply the principle, diagram everything used by multiple principals, not just the visible APIs.

```mermaid
flowchart TB
    UA["Tenant A Users"]
    UB["Tenant B Users"]
    API["Learning API / AuthZ"]
    CACHE[("Shared cache")]
    DB[("Shared database")]
    Q[("Shared job queue")]
    W["Worker pool"]
    KMS["Shared KMS / secret manager"]
    LOG[("Shared telemetry")]
    IAM["Admin / deployment plane"]

    UA --> API
    UB --> API
    API --> CACHE
    API --> DB
    API --> Q
    Q --> W
    API --> KMS
    W --> KMS
    API -.-> LOG
    W -.-> LOG
    IAM --> API
    IAM --> KMS
```

The diagram reflects infrastructure that **can legitimately be shared**, not an assertion that a bug exists. The architectural task is to locate **trust boundaries and places where A's permissions could accidentally bleed into B**.

### 4.1. Inventory by Category

| Shared Mechanism | Principals Sharing It | Risks to Assess | Isolation Questions |
| --- | --- | --- | --- |
| **Application/CDN cache** | Multiple users/tenants and endpoints | Cache poisoning, wrong-tenant responses, timing leakage | Do keys and cache policies distinguish identity, action, resource, and state? |
| **Database/connection pool** | Multiple requests and workers | Tenant context leaking across connections, overly broad DB privileges | How are tenant scope, RLS/session reset, grants, and query guards enforced? |
| **Queue and worker pool** | Jobs from multiple tenants | Payload exposure, forged jobs, head-of-line blocking | How are ACLs, job scope, partitioning/quotas, and reauthorization handled? |
| **Object storage** | Files/backups/previews across domains | Cross-tenant reads, copy deletion, overly broad signed URLs | Are bucket/prefix permissions and KMS grants properly scoped? |
| **Keys, secrets, service identities** | Services/tenants/environments | One leaked credential causes wide impact | Are keys separated by purpose, with restricted usage rights and lifecycle? |
| **Authorization/policy** | Multiple applications | Shared policy bugs, scope confusion, or fail-open behavior | Is policy tenant-aware, versioned, and fail-secure? |
| **Logging/analytics** | Logs from multiple tenants/services | A's data exposed to B's log viewer, secrets in traces | What are query permissions, field filtering, retention, and viewer auditing? |
| **Network/compute** | Multiple workloads | Lateral movement, noisy neighbor, environment-dependent side channels | What are identity, egress, sandbox, quota, and runtime isolation controls? |
| **Control plane/CI-CD** | Multiple apps/environments | A single change can break all boundaries | How are deploy permissions, SoD, canary, audit, and break-glass separated? |

Distinguish **shared physical resources** from **logical permissions and state**. Two tenants can share a database while keeping data and operations well-bounded if every path enforces policy correctly. Conversely, two separate VMs sharing a single unlimited admin account still share a major blast radius.

## 5. Shared Cache: A Prominent Example of Cross-User Data Leakage

Caches are the most common place to violate this principle because they are built specifically to reuse data. When data has different viewing permissions, reuse must be designed carefully.

### 5.1. Anti-Pattern: Cache Key by ID Only

```python
# VULNERABLE pseudocode: do not use in production.
def get_grade(actor, grade_id):
    cached = cache.get(f"grade:{grade_id}")
    if cached is not None:
        return cached          # Bypasses actor/tenant checks!

    grade = db.grades.get(grade_id)
    assert actor.is_logged_in()
    result = serialize(grade)
    cache.set(f"grade:{grade_id}", result, ttl=3600)
    return result
```

There are at least three flaws here:

1. **Cache hit bypasses AuthZ** – another principal can receive cached data.
2. **Cache key lacks scope** – it fails to represent tenant, action, subject, and response variants.
3. **Cache returns authorized data without revalidation** – if role or ownership changes, the stale entry can still be served.

An unpredictable ID does not fix the bug: IDs can appear in links, emails, logs, URLs, or legitimately shared data.

### 5.2. Safer Pattern: Check Permissions on Every Serving Path

```python
# Pseudocode illustrating security intent; not production code.
def get_grade(actor_request, grade_id):
    actor = identity.verify(actor_request)
    if actor is None:
        raise Unauthorized()

    tenant_id = identity.verify_active_tenant(actor)
    grade = db.grades.find_scoped(
        grade_id=grade_id,
        tenant_id=tenant_id,
    )
    if grade is None:
        raise NotFound()

    if policy.can(actor, "grade:read", grade) is not True:
        raise Forbidden()

    # Explicitly scoped metadata/data cache; permissions still checked before returning.
    raw = data_cache.get((tenant_id, grade.id, grade.version))
    if raw is None:
        raw = db.grades.get_private_payload(grade.id)
        data_cache.set((tenant_id, grade.id, grade.version), raw, ttl=120)

    return serializer.allowed_fields(actor, raw)
```

In this example, the data cache is not used as proof of authorization. A dedicated design is needed for invalidation when records change; data read from cache must match the verified resource/version. For highly sensitive data, a shared cache may be inappropriate; evaluate cache storage, encryption at rest, and operator access.

### 5.3. Authorization Decision Caches Require Their Own Conditions

Do not use an `ALLOW` for `actor-1` on document X to return `ALLOW` for another actor or document Y. When caching authorization decisions, keys and validity must fully represent every attribute affecting the outcome.

```text
decision_key = (
    principal_id,
    tenant_id,
    action,
    resource_id,
    authz_resource_version,
    policy_version,
    relevant_context
)

validity = absolute_expiry + revocation/version conditions
only explicit ALLOW may proceed
```

**Never trust `ALLOW` indefinitely by default.** When a principal's role is revoked, resource ownership changes, a tenant migrates, or policies update, the cache must expire within the system's revocation guarantees. Use TTLs, versioning, and controlled invalidation; a cache miss or policy error must never turn into an allow.

### 5.4. HTTP/CDN Caching and Personal Data

A personalized response can be mistakenly cached by intermediaries if headers or cache keys are misconfigured. Configure private responses properly; consider `Cache-Control: private` or `no-store` where appropriate, and ensure CDNs/proxies do not ignore semantics or variant keys. However, cache headers **do not replace origin AuthZ**, and a misconfiguration can store sensitive data across edge nodes.

**Critical test:** A requests private data, creating a cache entry; B calls the same route/ID/request shape without authorization. The response to B must not contain A's data, even on an API or CDN cache hit.

## 6. Shared Queues and Workers: Do Not Share Privileges Along with Infrastructure

A shared queue can be very efficient, but it must not be assumed that every message appearing in the queue is valid or that every worker picking up a message has permission to process all data.

### 6.1. Dangerous Sharing Paths

- Multiple tenants publish to a topic without producer ACLs or schema/tenant validation.
- Messages self-assert `approved=true`, `tenant_id`, or `service_role`, and workers trust them directly.
- A single worker identity has permission to read storage or databases across all tenants without checking the job.
- Long-running jobs cause **head-of-line blocking** or exhaust connection pools for other tasks.
- Duplicate, delayed, or out-of-order messages cause an executor to reuse a stale approval and produce a new side effect.
- Dead-letter queues or logs contain sensitive payloads and are shared across unrelated teams.

### 6.2. Separating Worker Permissions from Requester Permissions

```mermaid
sequenceDiagram
    participant U as User Tenant A
    participant API as API/Policy
    participant DB as Job Store
    participant Q as Queue
    participant W as Worker
    participant S as Scoped Storage

    U->>API: Request preview generation
    API->>API: Check permission on document
    API->>DB: Create job with tenant, file, version, expiry
    API->>Q: Enqueue job_id
    Q->>W: job_id
    W->>DB: Verify job and workload permissions
    DB-->>W: Job valid / invalid
    W->>S: Read/write files only within job scope
    W->>DB: Save result and audit
```

There are **two authorization questions** here:

1. Does user A have permission to create a job on this document?
2. Does worker W have permission to execute **this specific authorized job**, at execution time, within the right resource scope?

If only (1) is checked, a compromised worker or publisher could fabricate new messages. If only (2) is checked using an overly broad `worker-admin` role, execution could bypass the user's business permissions.

### 6.3. Queue Splitting Models by Risk Level

| Model | When Appropriate | Constraints to Control |
| --- | --- | --- |
| **Single shared queue, scoped jobs** | Many similar jobs, acceptable risk, low overhead | Producer/consumer ACLs, data permissions, fairness, quotas, DLQ, and job verification. |
| **Queue by job type** | Distinguishing PDF conversion, grade publishing, email delivery | Still requires tenant scope and IAM; do not let email workers read other sensitive jobs. |
| **Pools/queues by tenant tier or sensitivity** | Tenants with different isolation/availability requirements | More operational components; avoid overly broad admin credentials and control planes. |
| **Dedicated workers for untrusted data** | Input could exploit parsers or execute user code | Requires sandboxing, restricted egress, CPU/RAM limits, and task-scoped file/KMS permissions. |

**Every tenant does not necessarily need its own queue.** Sometimes logical partitioning + quotas + thorough job verification satisfy the threat model; high-risk customers may need stronger isolation. Choose boundaries by impact, not technology preference.

## 7. Shared Databases, Connection Pools, and Tenant Context

A shared DB reduces operational overhead but holds substantial **shared state**: session variables, transaction context, connection pools, temporary tables, stored procedures, and administrative privileges.

### 7.1. Tenant Context Leakage Across Connections

Suppose a service uses PostgreSQL with row-level security (RLS) driven by tenant context. If the backend sets tenant A on a connection and returns it to the pool **without clearing or transaction-scoping the context**, a request for tenant B can inherit A's state or query the wrong scope.

The design must prove:

- Tenant is verified from trusted identity/membership relationships, **never taken raw from client body/headers**.
- When using RLS or session context, set and reset context per transaction or via a mechanism suited to the DB/driver/pool.
- The application does not use a DB role capable of bypassing RLS unnecessarily; DB owners/superusers have distinct semantics that must be controlled.
- Tests alternate tenant A and B requests sequentially over **the same reused connection**.
- Jobs, reporting, admin, and migrations use dedicated permissions that do not break tenant scope.
- Replicas, caches, search indices, backups, and analytics also enforce restricted permissions.

### 7.2. Pattern to Avoid

```python
# VULNERABLE pseudocode: illustrates logical tenant selection flaw.
def grade_export(request):
    tenant_id = request.json()["tenant_id"]
    conn = global_db_pool.acquire()
    # Takes tenant directly from request and assumes context is valid.
    return conn.query("SELECT * FROM grades WHERE tenant_id = ?", tenant_id)
```

Adding `WHERE tenant_id = ?` **does not prove that tenant belongs to the caller**, especially when the actor can freely choose `tenant_id`. Verify the actor–tenant relationship, export permissions, and data state. The danger of a shared mechanism surfaces when the API uses one DB credential able to read every tenant with no additional guardrails.

### 7.3. Mitigation Approach

| Layer | Control | Required Evidence |
| --- | --- | --- |
| **API** | Verify principal, tenant membership, action, and resource | User A knowing B's ID still cannot export B. |
| **Database** | Scoped queries, appropriate RLS/roles/views, no unnecessary bypass roles | Direct queries via low-privilege principal/service cannot escape scope. |
| **Connection pool** | Consistent tenant context, no state leakage across requests | Alternating A/B on the same pool never returns wrong data. |
| **Ops/reporting** | Special privileges require approval/audit and task limits | Regular workers cannot run global exports. |
| **Backup/analytics** | Permissions on sensitive data and restore procedures | Users with log or backup access cannot read unrelated data. |

Using a separate database per tenant can eliminate some cross-tenant paths but increases operational cost; if a single superuser or CI/CD pipeline retains access to all DBs, a shared privileged mechanism still exists.

## 8. Shared Credentials and Keys: One Secret Should Not Open Every Door

Sharing a credential across multiple services may seem "easier to manage," but it dramatically increases the **blast radius** when that credential is compromised.

### 8.1. Anti-Pattern Example

A platform has `Certificate Signer`, `Document Preview Worker`, and `Notification Worker`. All three share the environment variable `PLATFORM_SECRET` to:

- Sign certificates.
- Decrypt document files.
- Authenticate email sending.
- Access admin APIs.

When Preview Worker is exploited via a malicious PDF, a single leaked secret unlocks **multiple unrelated purposes**. This is a classic sign of an inappropriate shared mechanism across domains.

### 8.2. Separating by Purpose and Usage Rights

- Certificate signing uses a dedicated key; only `certificate-signer` has signing permissions.
- Document decryption uses KMS/envelope encryption permissions scoped to the dataset; Preview Worker only receives read capability for the specific authorized document/job.
- Email sending uses its own send-scoped credential with no IAM or KMS permissions.
- Each environment has separate credentials; never reuse production keys in staging.
- Key rotation, disabling, and deletion rights belong to a separate administrative role with review/audit.
- Secrets never appear in source code, frontend/mobile bundles, container images, or logs.

A separate key per tenant **does not automatically protect data** if the same service account can `decrypt` every key and return plaintext without authorization. Always evaluate **who has permission to use the keys**, not just how many keys exist.

### 8.3. Costs and Limits

Splitting too many keys/credentials without automation can cause misconfigurations or rotation bottlenecks. Choose the granularity of separation by **purpose, asset, tenant/risk tier, environment, and recovery requirements**. Lifecycle management must be part of the design, not just creating more secrets.

## 9. Shared Identity, Policy Services, and Control Planes

A shared identity provider (IdP), policy engine (PDP), or CI/CD system is often a sound choice for consistency and centralized operations. However, these components can become **common-mode failures**: a single bug or bad change affects many domains simultaneously.

### 9.1. Distinguishing Shared Policy from Shared Authority

**Shared policy logic:** multiple services reuse reviewed permission definitions, schemas, and checks. This can reduce inconsistency bugs.

**Shared authority:** a single service/account can modify policies, issue tokens, grant `admin`, or decrypt data across multiple tenants. This requires stronger controls, because if that authority is compromised, dependent domains suffer wide impact.

| Component | Benefit of Sharing | Risk | Controls to Consider |
| --- | --- | --- | --- |
| **IdP** | Consistent identity, sessions, and authentication flows | Wrong tokens/roles, shared outages, signing key exposure | Scope/audience, tenant separation, key management, monitoring, and recovery plans. |
| **PDP/policy library** | Consistent rules and easier review | Logic bugs or stale caches propagating across apps | Versioning, per-tenant policy testing, canaries, fail securely. |
| **Admin console** | Clear central place for administration | One account can alter permissions widely | Fine-grained roles, appropriate MFA, JIT, SoD, audit, and break-glass. |
| **CI/CD** | Standardized pipelines and quality gates | Runners hold privileges across all environments/secrets | Per-pipeline identity, per-service permissions, approvals, and artifact integrity. |
| **KMS/secret manager** | Centralized secret lifecycle management | Overly broad grants, outages or revocations have wide impact | Per-key/workload permissions, lifecycle, monitoring, and redundancy as needed. |

**Do not blindly duplicate IdPs or PDPs just to avoid sharing anything.** Duplication can introduce bugs, policy drift, and high costs. The right decision is to assess shared dependencies, enforce permission scoping, and verify **how other domains behave when a component fails**.

### 9.2. Separating Permissions to Change Boundaries

Someone able to configure IAM, networking, policies, databases, and KMS for every tenant effectively controls most security boundaries. Apply **least privilege** and **separation of duties** to sensitive changes:

- The proposer is not automatically the approver.
- Deployment automation cannot grant itself global IAM privileges.
- Emergency channels have scope, justification, time limits, and reconciliation.
- Policy changes go through review, testing, rollback readiness, and full auditing.
- Support permissions do not imply access to all learner data.

## 10. Shared Telemetry, Analytics, and Logs: An Underestimated Information Channel

Observability and analytics systems typically ingest data **from multiple sources**. When access to them is looser than to the data plane, they can inadvertently become a cross-domain data leak path.

Risks include:

1. Logs containing tokens, signed URLs, emails, grades, or sensitive document payloads.
2. Traces carrying SQL parameters or response bodies from another tenant.
3. Dashboards filtering tenants in the UI while backend queries skip authorization checks.
4. Dead-letter queues and event archives retaining payloads longer than originally intended.
5. Analytics/ETL copying production data into test environments with broad permissions.
6. Search indices configured publicly or missing tenant scoping.
7. A single retention/cleanup bug affecting data across multiple domains.

### 10.1. Essential Controls

- **Data minimization:** log only fields needed for operations/investigation; never log passwords/secrets/tokens.
- **Query authorization:** tenant A's logs must not be freely readable by tenant B's support staff; authorize by role/function.
- **Separate environments and storage scopes** where risk demands it.
- **Restrict retention, exports, and backups**; avoid creating unowned copies.
- **Attach correlation IDs without embedding secrets in IDs**.
- **Audit reads/exports of sensitive data**, including through observability tools.
- **Test cross-tenant access** on dashboards, query APIs, and log stores.

For shared analytics used in aggregate reporting, de-identified data and publication thresholds aligned with the threat model may be used. However, "aggregated" does not guarantee anonymity in every context; small cohorts or auxiliary data can introduce inference risks.

## 11. Shared Resources and Side Channels: Timing, Contention, Noisy Neighbor

Multiple tenants may share CPU caches, memory bandwidth, database locks, connection pools, storage I/O, or queues. Activity by A can alter **B's processing time**.

Under certain threat models, timing or cache-state variations can form a **side channel**; in more common models, heavy load creates a **noisy neighbor** that slows down or breaks other services. These two risk classes require different mitigations.

### 11.1. Do Not Equate Every Shared CPU with a Specific Vulnerability

Microarchitectural channels depend on hardware, hypervisor, OS, scheduler, attack technique, and measurement capability. One should not claim that merely running two containers on the same host guarantees they can read each other's secrets. However, when running **untrusted code or highly sensitive data** in a multi-tenant environment, evaluate runtime isolation and shared layers against the threat model.

Mitigations may include platform patching, stronger sandboxes, dedicated node pools for sensitive workloads, co-location limits, provider controls, and targeted testing. Choose mitigations based on attack likelihood and impact, not a blanket slogan to "separate everything."

### 11.2. Availability Isolation via Bulkheads and Quotas

| Source of Interference | Available Controls | What to Measure |
| --- | --- | --- |
| **Multi-tenant API** | Per-tenant/principal rate and concurrency limits, retry budgets | Per-tenant p95/p99, throttled request counts, and error rates. |
| **Video/PDF processing queue** | Pools by job type, job quotas, priority/fair scheduling | Backlog, queue age, impact on other jobs. |
| **Shared database** | Pool quotas, query timeouts, resource limits, and query tuning | Connection exhaustion, lock contention, cross-tenant latency. |
| **Storage I/O** | Quotas, file/size limits, request budgets, lifecycle | Remaining capacity for other tenants and cost. |
| **IdP/PDP/KMS dependencies** | Deadlines, capacity planning, bounded retries, redundancy | Cascading failures and fail-secure behavior. |

A **bulkhead** creates independent capacity/limit compartments so one group cannot consume everything. This supports least common mechanism from a **shared state/resource** perspective, even when running on the same physical cluster.

### 11.3. Fail Securely When a Shared Dependency Fails

If the PDP stops responding, do not switch to `ALLOW` for all requests just to preserve availability. Define which functions can use **valid cached decisions within approved bounds**, which must temporarily reject, and which do not depend on the PDP. Maintain telemetry and runbooks instead of widening access with a `skip_auth` toggle.

## 12. When to Separate Mechanisms vs. Share with Controls?

There is no unconditional rule that "fewer shared resources are always safer." Over-splitting components increases misconfigurations, secret count, patching burden, complexity, and cost. Ask **whether the propagation risk justifies splitting**, and whether logical controls on shared infrastructure are strong enough.

### 12.1. Preliminary Decision Table

| Scenario | Reference Option | Key Conditions |
| --- | --- | --- |
| Public content served to many tenants | Shared CDN/cache may be appropriate | Cache only genuinely public data; control updates and origin. |
| Private records/grades across tenants | Shared infra with strict cache/data scoping; physical separation if risk requires | AuthZ on every path, tenant context, no cross-scope cached responses. |
| Untrusted file processing worker | Separate pool/identity, sandbox, and egress; stronger runtime if needed | Never grant unrelated keys/DB/admin access. |
| Certificate signing key vs. document encryption key | Separate by purpose and workload | IAM/KMS grants, lifecycle, revocation, and audit. |
| Identical permission checks across services | Shared contract/library or suitable PDP | PEP at every site, tenant-aware policy, protected shared availability. |
| Cross-tenant batch export for operations | Dedicated privileged role, approved jobs, audit; not standing admin | SoD, scope, data policy, and revocability. |
| A tenant with a dedicated resource isolation SLA | Dedicated queue/pool/database/cluster | Verify which dependencies and control planes remain shared. |
| Multi-tenant logging/analytics | Shared pipeline with authorization and data filtering | No leaked tokens/payloads; query and export permissions match domain. |

### 12.2. Five-Criteria Decision Checklist

1. **Risk:** If a mechanism is compromised, which assets/tenants are affected?
2. **Information channels:** Can A observe data or signals related to B?
3. **Permission scope:** Which credentials, keys, roles, or AuthZ state do callers share?
4. **Availability:** Can one party cause another to miss its SLO through resource contention?
5. **Cost and operations:** Does splitting introduce misconfigurations, complexity, latency, or recovery difficulty?

Conclusions must be framed as **architectural decisions with stated assumptions, residual risks, and verification tests**, not simply "choosing microservices/multi-cluster is good."

## 13. Case Study: Multi-Tenant Learning System and Shared Mechanisms

Suppose a platform serves **Tenant A (K–12 school)** and **Tenant B (corporate training unit)** on the same cluster. Features include viewing submissions, managing grades, generating PDF previews, issuing certificates, and exporting reports.

### 13.1. Initial Architecture

- `Learning API` uses **a single Redis cache** keyed by `document_id`, caching full personal responses.
- `Export Worker` and `Preview Worker` share **one service account** with read access to all buckets and all grade tables.
- Both tenants share a queue with no job limits or fairness controls.
- `Certificate Signer` and `Preview Worker` mount the same signing key.
- `Report API` reads from the shared DB using the `db_admin` role, taking tenant scope from the request body.
- All traces/logs flow into a dashboard for the support team with no tenant-based access control.
- `CI/CD Runner` can modify IAM/KMS and deploy any service without separate review.

In this architecture, what is shared is not just **servers or code**—it also includes **permissions, state, secrets, and effect paths**. A bug in a worker or API can cross domains and impact both A and B.

### 13.2. Verifiable Security Objectives

> **OBJ-LCM-01 – Prevent data leakage through shared state:** An actor in tenant A cannot obtain private data of tenant B via API, cache, search, reports, logs, or batch jobs, even if they know B's resource ID and can trigger colliding cache entries.

> **OBJ-LCM-02 – Restrict worker permissions:** If Preview Worker is compromised within its workload identity, the actor cannot read/modify the Grade DB, use the signing key, or delete backups; it can only perform operations required for authorized preview jobs.

> **OBJ-LCM-03 – Resource isolation:** When tenant A generates a large PDF backlog under a defined load scenario, legitimate grade-viewing operations for tenant B continue to meet the approved SLO or degrade within explicitly stated bounds.

> **OBJ-LCM-04 – Controlled administration:** No business workload or standing operations account can unilaterally modify IAM/KMS/policies across all domains without proper authorization and governance workflows.

### 13.3. Improved Design by Zone

```mermaid
flowchart TB
    A["Users Tenant A"]
    B["Users Tenant B"]
    API["Learning API / object AuthZ"]
    DB[("Tenant-scoped Grade DB")]
    CACHE[("Private, scoped cache")]
    JOB[("Authorized job records")]
    Q[("Preview queue + quota")]
    W["Scoped Preview Worker"]
    FILE[("Tenant-scoped file store")]
    SIGN["Certificate Signer"]
    KEY["Signing key: Signer only"]
    AUDIT[("Access-controlled audit")]

    A --> API
    B --> API
    API --> DB
    API --> CACHE
    API --> JOB
    JOB --> Q
    Q --> W
    W --> FILE
    API --> SIGN
    SIGN --> KEY
    API -.-> AUDIT
    W -.-> AUDIT
```

**The new design does not necessarily require separate Redis/DB instances per tenant.** The mandatory requirements are:
- Every access to private data enforces authorization; caches never return out-of-scope responses.
- Worker identities and KMS grants are separated by task, with no shared `admin` credential.
- Jobs have verified records, scope, tenant, and action; the queue carries only necessary references.
- Quotas and pools are segmented by job type/tenant where needed to meet SLOs.
- Audit and analytics enforce role-appropriate read access and never record secrets.
- The control plane enforces controlled change and revocation workflows.

### 13.4. Before and After Comparison

| Risk | Before | After (Target) |
| --- | --- | --- |
| Personal data caching | Shared response keyed only by ID | AuthZ before serving and cache by scope/version, or do not cache private responses. |
| Workload permissions | Preview/Export share one account | Separate workload identities, restricted action/resource grants. |
| Signing key | File-processing worker can use signing key | Only Signer has signing permissions; never provision key to workers. |
| Tenant data | DB admin role, scope from body | Tenant verified from identity, DB/API enforcement, and cross-tenant tests. |
| Queue | All jobs share an un-quotaed pool | Queue/job authorization, quotas, and fairness or separate pools by risk. |
| Telemetry | Broad dashboard, unfiltered data | Log minimization, query authorization, and export checks. |
| Operations | One runner holds system-wide permissions | Per-environment permissions, SoD/JIT, audit, and canaries. |

Do not finalize the design on diagrams alone: prove **in practice that leak paths are closed, unauthorized permissions are denied, and latency stays bounded when one domain is overloaded**.

## 14. Cross-Principal Testing for Least Common Mechanism

An effective test suite must pit **at least two actors with different permissions** against shared mechanisms: cache, queue, DB pool, signer, logs, or control plane.

### 14.1. Suggested Test Matrix

| ID | Test Scenario in Controlled Environment | Expected Result |
| --- | --- | --- |
| `LCM-01` | User A reads A's private document | Succeeds, returns only permitted data/fields. |
| `LCM-02` | A creates a cache entry; B calls the same route/ID without permission | Does not return A's data even on a cache hit. |
| `LCM-03` | Two tenants share colliding logical IDs or identical resource paths | Cache keys/data sources do not mix tenants. |
| `LCM-04` | A's role/ownership is revoked after an `ALLOW` is cached | Old decision expires within the defined revocation window. |
| `LCM-05` | Redis/cache times out or errors | No fallback that skips AuthZ or returns unverified data. |
| `LCM-06` | Alternating tenant A and B requests on a reused DB connection | No tenant context leak or out-of-scope data returned. |
| `LCM-07` | Client self-asserts `tenant_id=B` while authenticated as A | Cannot escape scope via parameters. |
| `LCM-08` | Preview Worker attempts to read Grade DB or export B's data | DB/API/IAM denies; no data exposed. |
| `LCM-09` | Preview Worker invokes certificate signing | Signing key/KMS denies. |
| `LCM-10` | Forged queue message / no approved job record | Worker produces no side effects. |
| `LCM-11` | Duplicate message or retry after job completion | Idempotency; no unauthorized output or uncontrolled repetition. |
| `LCM-12` | User B attempts to read tenant A's jobs/dead-letter queue | ACLs and data permissions deny. |
| `LCM-13` | Tenant A submits jobs beyond quota | B suffers no degradation beyond committed load-test thresholds. |
| `LCM-14` | Querying A's dashboard/logs using B's support permissions | No exposure of A's private data or secrets. |
| `LCM-15` | A service account's credentials are revoked | Cannot perform new actions outside the approved revocation window. |
| `LCM-16` | Service A's pipeline attempts to modify global KMS/IAM | Denied or requires appropriate approval flow. |
| `LCM-17` | PDP/IdP errors or times out | Does not open access to sensitive data/actions; clear telemetry and availability behavior. |
| `LCM-18` | Tenant data resides in backups/search/analytics | Permissions on copies are no broader than permitted by the model. |
| `LCM-19` | PDF Worker fails or slows down en masse | Does not drag the entire grades API or other worker types below SLO. |
| `LCM-20` | One tenant updates a role while another user holds the same role name in another tenant | Permission cache is not misapplied across tenants. |
| `LCM-21` | An admin configures an out-of-scope policy and rolls out via canary | Detected and rolled back/contained as designed. |
| `LCM-22` | Legitimate A and B flows run concurrently | Both succeed within their own scopes with no state mixing. |

### 14.2. Testing a Shared Cache Across Two Sessions

An integration test can run in the following order:

```python
def test_cached_response_is_not_shared_across_tenants(app):
    user_a = app.identity("user-A", tenant="tenant-A")
    user_b = app.identity("user-B", tenant="tenant-B")

    grade_a = app.grades.create_private(user_a, grade_id="record-7")

    first = app.api.as_user(user_a).get("/grades/record-7")
    assert first.status_code == 200

    # Goal: hit the exact same endpoint/ID after the cache is populated.
    second = app.api.as_user(user_b).get("/grades/record-7")
    assert second.status_code in (403, 404)
    assert not app.logs.was_secret_exposed()
    assert app.grades.get_authoritatively(grade_a.id).tenant == "tenant-A"
```

This is **illustrative pseudocode**. For a real test, ensure the first request actually populates the cache and the second can hit the same cache layer; also verify response bodies, cache headers, and proxies/CDNs if present. `403` or `404` is chosen according to the API's resource-existence disclosure policy.

### 14.3. Testing Failure Propagation

Generate PDF preview load for tenant A in a sandbox with synthetic data and safety limits. Observe tenant B's grades API latency/errors, queue age, connection pools, CPU/RAM, and access to shared services. The goal is to **measure blast radius**, not just verify that worker A was throttled.

Do not run disruptive load tests in production without proper operational procedures and approval. Appropriate testing can use simulations, representative staging configurations, or controlled fault injection.

### 14.4. Negative Tests Must Verify Actual Side Effects

A `403` response is insufficient if the backend already enqueued a command or wrote an export file before rejecting. For cross-domain scenarios, also check:

- Database records before and after.
- Count of newly created jobs/events.
- KMS permissions and sign/decrypt invocation counts.
- Object storage outputs.
- Audit records for relevant actors and workloads.
- Behavior of late-running workers and retries.

## 15. Process for Applying the Principle in Architecture Design

### Step 1. Identify Principals, Assets, and Security Objectives

List users, tenants, service accounts, operators, jobs, and partners; sensitive data, secrets, state, permissions, and impactful actions. Explicitly state unacceptable outcomes, such as: "A cannot read B's grades via cache" or "preview worker cannot sign certificates."

### Step 2. Map All Shared Mechanisms

Flag APIs, libraries, caches, DBs/pools, queues, storage, IdP, PDP, KMS, IAM, networking, schedulers, logging, CI/CD, backups, and control planes. Identify **who jointly reads, writes, modifies, or depends on** each mechanism.

### Step 3. Rank Risks by Impact and Degree of Sharing

For each mechanism, ask about data leakage, permission spoofing, state interference, noisy neighbors, common-mode failure points, and administrative rights. Prioritize places sharing **high-privilege secrets**, **multi-tenant data**, or **irreversible side effects**.

### Step 4. Decide Whether to Separate or Share with Controls

Consider splitting by purpose, tenant/risk tier, environment, or workflow; where sharing remains, apply **scoped identities, action/resource authorization, data boundaries, versions/TTLs, and quotas**. Document trade-offs and why full separation was not chosen when sharing is accepted.

### Step 5. Enforce Trust Boundaries Where Effects Occur

Gateways/networks can restrict reachability, but APIs/services must check tenant, action, and resource; queues/workers must verify jobs; database and KMS grants restrict infrastructure permissions. **Never use `internal` or a single over-privileged credential to skip business checks.**

### Step 6. Design Failure Behavior and Revocation

If the policy service cannot return a fresh decision, do not default to `ALLOW`. If a cache entry expires, re-evaluate or deny sensitive operations. If a domain is compromised, ensure credentials can be revoked, jobs locked, pools isolated, and systems recovered without excessive collateral impact.

### Step 7. Test Along the Path A → Shared Mechanism → B

Build negative tests with **two principals holding different permissions**, not just single-user unit tests. Test cache reuse, DB connection reuse, forged queue events, misused keys, dashboard/log access, cross-tenant exports, egress, and noisy neighbors. Also test dependency failures and state race conditions.

### Step 8. Monitor, Assess Drift, and Review Changes

When adding tenants, services, caches, queues, token formats, KMS keys, or pipelines, re-verify who shares what. Track metrics on excess permissions, deny decisions, per-tenant p95/p99, queue backlogs, shared failures, and IAM/network/policy changes.

## 16. Common Pitfalls

**Pitfall 1 – Interpreting it as "never share anything."** Sharing libraries, policies, DBs, or clusters can be sound when boundaries and permissions are verified. The goal is to reduce *dangerous or unnecessary shared mechanisms*, not forbid multi-tenant architectures.

**Pitfall 2 – Splitting only namespaces or subnets.** Workloads in separate namespaces can still share an admin key or DB owner role. Check effective permissions and side effects.

**Pitfall 3 – Sharing privileges to save costs.** A single `platform-admin` account for multiple workers lets one small incident escalate system-wide. Separate identities and scopes by job.

**Pitfall 4 – Caching data and skipping AuthZ.** Caching data while user A was authorized does not authorize everyone afterward. Evaluate subject/action/resource and validity.

**Pitfall 5 – Including tenant in cache keys while omitting action/field-level permissions.** Two users in the same tenant may still have different permissions on documents or fields; a `tenant_id + document_id` key may be insufficient for caching **personalized responses**.

**Pitfall 6 – Trusting queue messages to carry authorization.** A message with `approved=true` is data, not a currently valid AuthZ decision. Workers must verify the job, publisher, and state.

**Pitfall 7 – Separating DBs per tenant under one shared admin.** When a shared role has rights to every DB, data boundaries still have a wide point of compromise. Restrict admin permissions and govern usage conditions.

**Pitfall 8 – Forgetting telemetry and backups.** Every API may enforce permissions properly while logs, DLQs, analytics, or data copies leak across tenants. Those systems are shared mechanisms too.

**Pitfall 9 – Ignoring shared availability.** Even without data leakage, tenant A can still slow down or take down B. Apply quotas, pools, deadlines, and per-tenant SLO testing.

**Pitfall 10 – Over-splitting without operational control.** Hundreds of keys, policies, queues, or clusters without automation and owners increase misconfigurations, bypasses, and cost. Choose boundaries by risk and operational capacity.

## 17. Practice Exercise: Choosing Which Mechanisms to Share

A curriculum management SaaS provides:

- `Learning API` serving tenants A and B on the same cluster.
- `Grade Service` reading grades and class permissions.
- `Document Preview Worker` processing user-uploaded files.
- `Certificate Signer` signing eligible certificates.
- `Analytics Worker` generating scheduled reports.
- Shared Redis cache, database, object storage, queue, IdP, KMS, and log pipeline.

The current design has these choices:

1. Caches all `GET /grades/{id}` responses by `grade_id`, ignoring the caller.
2. All workers share one service account with read access to every bucket.
3. `Preview Worker` and `Signer` both read the same private signing key.
4. `tenant_id` is taken directly from query/body to select data.
5. One queue with one un-quotaed worker pool; tenant A frequently generates many PDF jobs.
6. A debug dashboard stores access tokens and grade data in traces, readable by all support staff.
7. The CI/CD runner uses a single credential able to modify IAM for all services/tenants.
8. A shared PDP evaluates permissions by subject/action/resource, but lacks cross-tenant tests and falls back to `ALLOW` on timeout.

### Tasks

1. For each choice, identify **what shared mechanism exists**, **who shares it**, **the cross-domain risk**, and **the control objective**.
2. Select at least **three mechanisms whose permissions/state should be separated**, and one mechanism **that can remain shared** if enforcement is added.
3. Explain the difference between **sharing policy logic** and **sharing high-privilege credentials**.
4. Write security objectives for grade data, certificate signing authority, and tenant availability.
5. Propose three negative tests, one failure test, one load test, and one positive test.
6. Choose three metrics to evaluate the improvements and explain operational trade-offs.

### Suggested Solution

| Issue | Dangerous Shared Mechanism | Least Common Mechanism Improvement |
| --- | --- | --- |
| Grade cache by ID | Shared response unscoped by principal | AuthZ before returning data; cache by scope/action/version or avoid caching private responses. |
| Workers sharing a role | Shared identity/permissions | Give each service its own identity and task-scoped permissions. |
| Workers sharing signing key | Shared high-privilege secret | Key usable only by Signer; Preview Worker has no signing access. |
| Tenant from client | Shared DB/data selection without boundaries | Verified identity, object- and tenant-level authorization. |
| Un-quotaed queue | Shared capacity and job state | Quotas, fairness, separate pools by job type or tenant where risk demands. |
| Logs with tokens and broad access | Shared telemetry/data | Strip secrets from logs, apply role-based access control and retention. |
| CI/CD global credential | Shared control-plane authority | Per-service/environment deploy identities, approvals, and audit. |
| PDP `ALLOW` fallback | Shared policy and failure behavior | Keep shared policy contract if sound; fail securely and test per tenant. |

**Reference security objectives:**

> `OBJ-LCM-GRADE`: Users or workloads belonging to tenant A cannot obtain private grades of tenant B via API, cache, DB, export, or telemetry, even if they know B's IDs.

> `OBJ-LCM-SIGN`: Only Certificate Signer is granted signing authority after verifying issuance conditions; Preview/Analytics identities cannot use the signing key or mint valid certificates.

> `OBJ-LCM-AVAIL`: When tenant A generates document conversion load up to a defined threshold in a test environment, legitimate grade-viewing tasks for B continue to meet the SLO approved by the system owner.

**Minimum test suite:** A populates cache then B calls the same ID; preview worker attempts to sign or touch DB; user B requests tenant A export; PDP timeout does not allow privilege bypass; generate high load on conversion pool and measure impact on B; and confirm A/B can still perform legitimate operations within their own scopes.

**Metrics:** number of over-privileged shared credentials, number of passing cross-tenant negative tests, per-tenant p95/p99 or queue age, accurate `DENY` decisions, and isolation time when a worker is revoked. Choose metrics tied to objectives, not merely the count of separated containers or databases.

## 18. Review Checklist for "What Is Least Common Mechanism?"

- [ ] Identified principals, tenants, workloads, assets, and scenarios where one domain could affect another.
- [ ] Mapped shared mechanisms/state: cache, DB/pool, queue, worker, storage, keys, IdP/PDP, logs, CI/CD, and control plane.
- [ ] For each shared mechanism, answered clearly: who controls it, who observes it, who bears the impact, and why sharing is needed.
- [ ] No shared response cache or decision cache lacks subject/action/resource/context and appropriate validity bounds.
- [ ] Private data access enforces AuthZ, tenant, state, and version on every path (API, export, worker, CDN, admin).
- [ ] DB connection pooling/RLS/tenant context does not leak state across requests from different tenants.
- [ ] Queues/jobs verify publisher, worker identity, job scope, revision, idempotency, and permission expiry without trusting self-asserted messages.
- [ ] Each workload has a minimal service account/permissions, avoiding shared high-privilege credentials unless necessary.
- [ ] Signing keys, encryption keys, secrets, decrypt permissions, and KMS admin rights are restricted by purpose and principal.
- [ ] Telemetry, analytics, search, backups, DLQs, and logs do not become cross-tenant data paths or token-exposure sources.
- [ ] Network/compute isolation and quotas are verified against lateral movement, noisy neighbors, and shared failures per the threat model.
- [ ] Shared IdP/PDP/CI-CD services have scoped administration, change review, authorization, and fail-secure behavior.
- [ ] No indefinite fallback `ALLOW` when cache, policy, identity, or state sources fail.
- [ ] Evaluated trade-offs of sharing versus separating across risk, latency, operations, cost, and resilience.
- [ ] Have positive tests, negative tests with at least two principals, failure tests, and load tests verifying side effects.
- [ ] Track metrics on excess permissions, potential exposure scope, propagation lag, queue contention, and per-tenant p95/p99.
- [ ] Unavoidable shared dependencies have owners, compensating controls, runbooks, and approved residual risk.
- [ ] When adding a tenant, service, cache, queue, key, or endpoint, the design is reviewed before release.

**Conclusion:** Least common mechanism does not mean "never share infrastructure." The principle requires **preventing a shared mechanism or state from becoming a channel where principals can exchange information, share privileges, or interfere with one another outside intended bounds**. By separating the permissions, secrets, and resources that need separation; tightly controlling what remains shared; and applying least privilege, isolation, complete mediation, and fail securely, a design team can reduce attack surface and blast radius while keeping the benefits of shared architecture.
