# What is Compartmentalization?

## 1. How far can an incident in a secondary service spread?

A learning platform lets students upload assignments and uses workers to convert files, grade submissions, and generate reports. To ship quickly, the team lets all workers share a single database account with permission to read and modify grade tables across every school; the API, workers, supporting tools, and report export system all run in the same network environment where they can reach one another.

One day, the file-processing worker hits a vulnerability in its document-parsing library. If an attacker compromises this process, they do not merely affect the assignment currently being processed—they can also:

- Use the worker's credentials to query grade tables of other classes.
- Read another tenant's data even though they only control a single submission.
- Call internal services that the worker does not need for its job.
- Discover or use shared system secrets if they are shared too broadly.
- Exhaust shared resources, disrupting both grading and report export.

The initial vulnerability appeared in the **file processor**, yet the impact can spread to **grade data, identities, other services, and the entire system**. The problem is not merely missing input validation; the architecture gave one component too many paths and privileges.

**Compartmentalization (partitioning, isolating into control domains)** is the principle of dividing a system into parts with **clear security boundaries**, limiting privileges and interactions between them, so that a failure or compromise in one part **cannot easily spread to other parts**.

A familiar analogy is watertight compartments on a ship: if one compartment is breached, bulkheads prevent water from immediately flooding every compartment. In software, "bulkheads" can be **identities, authorization, networks, processes, data zones, dedicated secrets, and resource limits**.

This lesson belongs to the **Compartmentalization** chapter of the `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES` module. Its content aligns with applying **least privilege, secure defaults, defense in depth, and fail-secure error handling**, identifying **trust boundaries**, reducing the **attack surface**, and evaluating architectural decisions before deployment.

### Learning Objectives

After this lesson, you can:

1. Define compartmentalization and explain how it relates to **blast radius** and **lateral movement**.
2. Identify what needs to be isolated: data, identity, network, execution privileges, secrets, background tasks, and resources.
3. Distinguish **compartmentalization** from **network segmentation**, **least privilege**, and **defense in depth**.
4. Design cross-boundary communication flows that preserve authentication, authorization, and safe error handling.
5. Compare isolation approaches for tenants, workers, and operating environments by cost, performance, and risk.
6. Build test cases proving that a failing or compromised compartment cannot easily cross into another compartment.

## 2. Definitions: compartment, boundary, and blast radius

A **compartment** is a set of resources and capabilities grouped by a purpose or trust level, with a boundary clear enough to control access from outside the compartment.

Examples:

- Untrusted file-processing compartment: receives input data and runs the parser in a restricted environment.
- Grading business compartment: performs granted operations on grade tables.
- Report export compartment: reads required data, creates private files, and cannot modify grades.
- Administration compartment: holds capabilities to change configuration, grant permissions, and handle incidents.
- Per-tenant compartment: data and permissions belonging to a specific school or organization.

A compartment is meaningful for security when it satisfies fundamental requirements:

| Boundary component | Questions to answer |
| --- | --- |
| **Assets** | Which data, keys, functions, or infrastructure does the compartment protect? |
| **Identity** | Which actors can operate inside the compartment? Are identities shared with other compartments? |
| **Permissions** | Which resources can be read, written, deleted, or administered? |
| **Connectivity** | Where can the compartment call out to, and who is allowed to call into it? |
| **Inbound/outbound data** | Is data crossing the boundary verified, bounded, and recorded? |
| **Impact limits** | If the compartment fails or is compromised, which assets outside the compartment can still be affected? |
| **Lifecycle** | Who deploys, modifies configuration, grants/revokes permissions, and recovers the compartment? |

### What is blast radius?

**Blast radius** is the set of objects, functions, or data that can be affected by a given incident or entry point. Compartmentalization aims to **reduce the blast radius**; it does not claim to eliminate all risk.

```text
Without compartmentalization:
  Compromised worker
    ├─ Read/modify every tenant's data
    ├─ Use keys belonging to other services
    ├─ Call internal admin APIs
    └─ Overload multiple shared services

With proper compartmentalization:
  Compromised worker
    ├─ Accesses only assigned files and jobs
    ├─ Holds no admin keys or permission to modify grades
    ├─ Has no network path to services beyond its need
    └─ Bounded in CPU, memory, job count, and processing time
```

The second block represents a **design objective**, not an absolute guarantee. If the parser runs in a container with an isolation-escape bug, or if shared resources are misconfigured, impact can still cross the compartment. Isolation mechanisms must be chosen based on the threat model and verified in practice.

## 3. How does Compartmentalization differ from related principles?

| Principle | Core question | Example |
| --- | --- | --- |
| **Compartmentalization** | Which domains should the system be split into, and how is communication between them controlled? | Isolate the file-processing worker from the grading system |
| **Least privilege** | Within a domain, what actions may an identity perform and on which resources? | Worker only has permission to read the job and write temporary files |
| **Defense in depth** | If one layer fails, which layer can still prevent damage? | Service authentication + network policy + narrow DB privileges |
| **Attack surface reduction** | Which unnecessary entry points, permissions, and capabilities can be removed or narrowed? | Do not expose the worker's debug port |
| **Secure defaults** | When newly created, is a compartment open to broad access? | Deny cross-compartment connections by default |
| **Fail secure** | When an enforcement point or dependency fails, does the boundary still hold? | A policy service timeout does not turn into cross-tenant access |
| **Complete mediation** | Is every crossing of a protected boundary checked appropriately? | Job-creation API, worker, and download API all check scope |

**Network segmentation** is only **one** way to implement compartmentalization. Two services in two separate subnets that share an administrative account, shared secrets, and the same DB privileges can still cause major cross-impact.

Conversely, two services can reside in the same infrastructure cluster while using separate identities, restricted data permissions, and tight connectivity policies. The achieved isolation depends on the actual mechanisms enforced, not merely the number of servers or network diagrams.

## 4. Choosing boundaries by assets and trust domains

Do not split compartments merely by development team names or because "every microservice needs a compartment." Analyze:

1. **Sensitive assets:** grade tables, personal data, submissions, source code, tokens, and keys.
2. **Input sources:** Internet users, partner webhooks, untrusted files, queue messages, operations staff.
3. **Dangerous capabilities:** modifying grades, granting permissions, bulk reads, loading executable code, administering infrastructure.
4. **Compromise likelihood:** file parsers, public-facing services, code-execution jobs, external integrations.
5. **Shared dependencies:** DB, cache, queues, identity provider, key management, DNS, network, and orchestration infrastructure.
6. **Business requirements:** what data must components share, and with what latency, throughput, and availability?

### Illustrating compartment identification

```mermaid
flowchart LR
    U["Internet Users"] --> EDGE["Public API / PEP"]
    PARTNER["Partners"] --> WH["Webhook gateway"]
    EDGE --> AUTH["Auth & policy compartment"]
    EDGE --> IN["Submission intake compartment"]
    WH --> SCORE["Result verification compartment"]
    IN --> QUAR[("Quarantined file store")]
    QUAR --> PARSE["Restricted parser compartment"]
    PARSE --> Q[("Verified-result queue")]
    Q --> SCORE
    SCORE --> GRADES[("Tenant-controlled grade data")]
    EDGE --> EXPORT["Report export compartment"]
    EXPORT --> GRADES
    EXPORT --> REPORT[("Private report store")]
    OPS["Authorized admins"] --> ADMIN["Dedicated operations compartment"]
```

The diagram illustrates **intended trust domains**; it does not prove that isolation exists automatically. For compartments to be effective, connectivity, identity, data permissions, and input handling must be verified at every arrow.

### Critical boundaries in the example

| Flow | Minimum conditions when crossing the boundary |
| --- | --- |
| Client → API | Authenticate as required, check object-level authorization, bound payload and rate |
| API → quarantined file store | Write only to private storage, attach provenance metadata and unprocessed status |
| File store → parser | Supply only the job's exact file; parser runs with narrow privileges and cannot control other resources |
| Parser → result queue | Data has an explicit schema and scope; never trust parser output as authority to change grades |
| Queue → grading service | Verify job, tenant, status, and business permissions before writing |
| Export → DB | Read only data needed for the job, with no DB modification or admin privileges |
| Admin → infrastructure | Strong identity, temporary elevation when needed, dedicated admin channel, and auditing |

## 5. Essential dimensions of compartmentalization

### 5.1. Identity and privilege compartmentalization

Each workload should have its own identity tailored to its task. Do not let the notification worker, export worker, and grading service share a single full-privilege DB account. If a worker token is leaked, it should not be usable to operate another compartment.

**What to verify:** which principal owns the token, which resources the token can access, and whether it can impersonate a stronger role or read another component's secrets.

### 5.2. Data compartmentalization

Separate or restrict data by tenant, sensitivity level, purpose, and lifecycle. You can use separate DBs, separate schemas, row-level policies, or a combination; the crucial rule is **never rely on a client-supplied tenant parameter**.

**What to verify:** can any query, report, cache key, backup, or object return data outside its scope?

### 5.3. Network compartmentalization

Restrict which sources can connect to APIs, databases, key services, and administration endpoints; reduce lateral call paths between components without a business relationship.

**What to verify:** both ingress and egress; blocking only inbound connections while still allowing a compromised process to call any destination does not equal full isolation.

### 5.4. Execution compartmentalization

Parsers, file-conversion tasks, content processors, or untrusted code must run with narrow OS privileges, without unnecessary shared secrets, and with resource limits. Depending on trust level and risk, consider separate processes, containers, sandboxes, or virtual machines.

**What to verify:** does the mechanism prevent access to the filesystem, processes, network, metadata service, and secrets of other workloads? Containers are only one isolation layer and must not be assumed equivalent to the strongest security boundary.

### 5.5. Environment and operations compartmentalization

Staging and production must not share high-privilege deployment accounts, secrets, personal data, or administrative connectivity. An experimental build or workflow must not have an automatic path to production.

**What to verify:** can a staging pipeline modify production IAM, secrets, or resources?

### 5.6. Resource and fault compartmentalization

One tenant or job must not exhaust the memory, workers, queues, DB connections, or storage capacity of the rest of the system. Quotas, concurrency limits, timeouts, backpressure, and resource caps help contain cascading failures.

**What to verify:** can an overloaded workload render all other compartments unavailable? Shared dependencies can still be common failure points.

## 6. Designing cross-compartment communication flows

A system still has to exchange data to do its job. Compartmentalization does not forbid all communication; rather, it means **designing controlled boundary crossings**.

Reliable cross-boundary communication requires:

- **Source identity:** know who the caller or component truly is, rather than trusting easily forged headers.
- **Allowed actions:** which APIs can it call, which message types can it write, and with what privileges?
- **Object and scope:** which class's data, which tenant, which job, and which environment?
- **Bounded input:** accepted schema, data types, size, count, and states.
- **Integrity and anti-replay:** especially required for webhooks and asynchronous messages.
- **Failure behavior:** if the caller's permissions or message source cannot be verified, do not open an access path automatically.
- **Observability:** record state transitions and errors without exposing secrets.

### Rules on trust boundaries

Never treat "internal" data as automatically trustworthy just because it comes from an internal queue or private subnet. A job may contain client-submitted, tampered, replayed, or stale data. Workers must verify the job against an authoritative source and execute only within the valid scope.

### Distinguishing source authenticity from business authorization

A webhook with a valid signature proves the message is associated with a party holding the signing key under the protocol. It does **not** automatically prove that `submissionId` belongs to the right tenant, that the result is allowed to be recorded, or that the job is still valid. The result-processing compartment must check permissions and state before recording grades.

## 7. Compartmentalization in multi-tenant systems

A platform hosting multiple schools is a clear example of compartmentalization: school A's data must not leak to school B even when running on shared software.

### Three typical models

| Model | Idea | Advantages | Limitations or risks |
| --- | --- | --- | --- |
| **Pooled** | Multiple tenants share the application and data store, separated by tenant fields/policies | Resource-efficient, simpler operations | Bugs in queries, policies, caches, or workers can create cross-tenant risk |
| **Bridge/hybrid** | Share some layers while separating certain data or resources | Can balance cost and isolation level | Must explicitly specify which boundaries are shared and which mechanisms separate them |
| **Silo** | Separate multiple components, potentially including dedicated databases or workloads per tenant | Limits certain kinds of cross-tenant impact | Higher cost and operational complexity; control plane/secrets may still be shared |

There is no universally right model. Classify data and evaluate customer requirements, legal obligations if any, recoverability, cost, and acceptable blast radius.

### Tenant isolation is more than `WHERE tenant_id = ?`

A query with `WHERE tenant_id = ?` populated from a client request body can still be abused. The system must bind the tenant to an **authenticated identity**, verified resources, authorization policies, and every data-read path.

Paths easily overlooked:

1. Caches with keys missing the tenant.
2. Search or export APIs returning data across multiple classes.
3. Background jobs carrying a self-declared `tenantId`.
4. File-download URLs or CDNs without authorization checks.
5. Backups, logs, or analytics systems containing multi-tenant data.
6. Operations accounts with broad access across all customers.

Isolation must be verified **end to end**, not based on a single sample query.

## 8. Compartmentalization example for a file-processing worker

### Initial design: all capabilities shared

```text
Uploader → API → Queue → GeneralWorker
                              │
                              ├─ Parse arbitrary files
                              ├─ Read and modify all grades
                              ├─ Read all secrets
                              └─ Write to a public bucket
```

If the parser suffers a code-execution flaw, `GeneralWorker`'s privileges are far too broad. A compartmentalized approach separates responsibilities:

```text
Uploader → Authorized API → Quarantined file store
                              │
                              ▼
                       ParserWorker
                       - No permission to modify grades
                       - No administrative secrets
                       - Reads only its assigned input
                       - Network and resource limits
                              │
                              ▼
                       Intermediate results
                              │
                              ▼
                       GradingService
                       - Verifies job/tenant
                       - Applies business rules
                       - Controlled grade-write access
```

### Why two separate processes may still not be enough

If the parser and grading service:

- use the same full-privilege IAM role;
- mount the same set of all secrets;
- directly access the same sensitive data;
- run in an environment without process privilege restrictions; or
- expose an unauthenticated control interface;

then splitting them into two containers or two repositories achieves only **software structural separation**, not an effective isolation compartment.

### Minimum requirements for the parser compartment

| Resource/capability | Parser needs | Parser should not have |
| --- | --- | --- |
| Input files | Read the specific job's file | List the entire user file store |
| Output files | Write intermediate results to a private location | Publish grades directly or release public data |
| Grade database | No direct access needed | `SELECT/UPDATE/DELETE` privileges on grades across tenants |
| Identity | Dedicated workload identity, short-lived where appropriate | Root keys, admin tokens, secrets of other services |
| Network connectivity | Only destinations required for processing and returning results | Calling admin consoles, metadata services, or unneeded external services |
| Resources | Max CPU/RAM/time and concurrent job caps | Ability to consume all shared resources |

## 9. API example: verifying scope before crossing into a worker compartment

The snippet below is **TypeScript pseudocode** illustrating security enforcement points, not a directly runnable application.

```ts
type TrustedPrincipal = {
  id: string;
  tenantId: string;
};

type Decision = "ALLOW" | "DENY" | "UNAVAILABLE";

async function requestSubmissionParse(
  actor: TrustedPrincipal,
  assignmentIdFromClient: string,
  storedFileIdFromClient: string
): Promise<{ status: number; jobId?: string }> {
  // Look up the resource within the authenticated identity's tenant.
  const assignment = await assignments.findWithinTenant(
    assignmentIdFromClient,
    actor.tenantId
  );
  if (!assignment) return { status: 404 };

  const file = await uploads.findAuthorizedFile({
    fileId: storedFileIdFromClient,
    tenantId: actor.tenantId,
    uploadedBy: actor.id,
    assignmentId: assignment.id
  });
  if (!file) return { status: 404 };

  const decision: Decision = await policy.evaluate({
    subject: actor.id,
    action: "submission.parse",
    resourceId: assignment.id,
    tenantId: actor.tenantId
  });
  if (decision === "DENY") return { status: 403 };
  if (decision !== "ALLOW") return { status: 503 };

  // Create only a scoped job using server-verified data.
  const job = await jobs.create({
    requestedBy: actor.id,
    tenantId: actor.tenantId,
    assignmentId: assignment.id,
    storedFileId: file.id,
    jobType: "PARSE_SUBMISSION"
  });

  return { status: 202, jobId: job.id };
}
```

**How this code supports compartmentalization:**

1. The client provides only identifiers, never self-asserting tenant or permissions.
2. The file object is bound to the uploader and the appropriate assignment.
3. Policy decision is queried by action/resource/tenant before creating the job.
4. The job carries verified scope so the worker can verify further, rather than an open-ended command.
5. Without a valid `ALLOW` decision, there is no path to create the sensitive job.

In a real application, you must also handle repository errors, file-upload validation, assignment state checks, quotas, idempotency, and durable job/queue persistence. The worker must read jobs from a trusted source, verify status, and restrict accessible files; **never use the fact that the API checked permissions as an excuse to drop all controls at the worker**.

## 10. Network and workload policies: restricting actual paths

One way to express intent in Kubernetes is `NetworkPolicy`. The example below **illustrates ingress/egress restriction for a parser pod**; it is not a complete manifest applicable verbatim to every cluster:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: parser-restricted
  namespace: grading
spec:
  podSelector:
    matchLabels:
      app: parser-worker
  policyTypes:
    - Ingress
    - Egress
  ingress: []   # Do not accept inbound connections under this policy.
  egress: []    # Block egress by default; add only strictly needed destinations.
```

**Limitations of the example:** the pod will not automatically be able to reach DNS, APIs, object storage, or required services until corresponding egress rules are defined. Specific rules matching your architecture must be added and tested, rather than copying a manifest and breaking the worker.

`NetworkPolicy` also depends on the **CNI/plugin enforcing the policy** and the environment's network characteristics. It does not replace IAM, business authorization, or container runtime privilege restrictions. Test both allowed and denied connections from the **actual workload identity**, over the real network path.

### Additional protection layers to consider

- **Workload identity:** do not share service accounts with broad cloud privileges.
- **Runtime:** avoid privileged execution, drop unnecessary capabilities, and avoid unnecessary filesystem and secret mounts.
- **Storage:** grant read/write only on needed objects or prefixes; keep files private.
- **Egress:** restrict outbound connections, including destinations that could exfiltrate sensitive data.
- **Quotas:** cap job counts, CPU, memory, execution time, and shared resources.
- **Logging:** do not put secrets or personal data into overly broad centralized logs.

## 11. Secrets and key management must also be compartmentalized

An often overlooked boundary is **secrets**. If a key or token is shared across multiple components, one compromised compartment can exercise the capabilities of the others.

Design to avoid:

```text
Shared MASTER_SECRET:
  - Sign session tokens
  - Verify webhooks
  - Encrypt reports
  - Access every tenant's DB
```

Separate secrets by **purpose, environment, and required scope**. Any workload calling KMS must only have permission for the specific operations it needs, because even a non-extractable key can be abused through sign/decrypt APIs if IAM permissions are too broad.

A secret manager does not create compartmentalization by itself if every pod can read every secret. You must inspect effective access rights, credential lifetimes, rotation procedures, and the consequences if a secret is exposed.

## 12. Compartmentalization and availability

Compartmentalization also reduces **cascading outages** even when the root cause is not an attack—for example, a tenant uploading too many files or a parser hitting an infinite loop.

### Resource isolation

| Mechanism | Goal | What not to over-infer |
| --- | --- | --- |
| **CPU/RAM limits** | Prevent one worker from exhausting host resources | Does not prevent all errors from overloading shared services |
| **Quota per tenant** | Cap resource volume and consumption rate | A tenant can still generate many small requests causing background load |
| **Bulkhead / dedicated worker pools** | Overload in one job type does not consume all capacity | Shared DB/queue dependencies can still bottleneck |
| **Timeout/cancellation** | Limit how long resources are held and stop hung processing | A timeout does not automatically stop background tasks without cancellation handling |
| **Dedicated or partitioned queues** | Reduce interference between job/tenant groups | Must control publish/consume permissions and prevent message leakage |
| **Circuit breaker / backpressure** | Limit error propagation and protect dependencies | Must never use fallback paths to bypass security controls |

### Security compartmentalization and fault compartmentalization reinforce each other

A dedicated pool may keep public pages serving while the parser is overloaded, yet if that pool shares a full-privilege DB account, security compartmentalization is still lacking. Conversely, two workers with narrow IAM sharing an unbounded queue can still starve each other.

Design must address **both access permissions and resource consumption** for each compartment.

## 13. What happens if a compartment is compromised?

During architecture review, assume a component is completely controlled within its granted scope. Then answer:

1. Which secrets can it read?
2. Which endpoints, services, and DBs can it connect to?
3. Which tenants' data can it read, modify, delete, or make public?
4. Can it send forged messages or inject jobs via queues?
5. Can it escalate its own privileges, impersonate another workload, or modify configuration?
6. Can it exhaust resources of other compartments?
7. Who detects, isolates, revokes credentials, and recovers the affected part?

### Compromise impact matrix

| Assumed compromised compartment | Legitimate scope within its task | Impact that must be prevented |
| --- | --- | --- |
| Submission parser | Process assigned files, write intermediate results | Modifying grade tables, reading admin secrets, calling admin APIs |
| Notification worker | Read minimal notification metadata and send emails | Reading all grades, changing class enrollments, exporting all data |
| Export worker | Read data within job scope, write private reports | Modifying/deleting grades, making buckets public, managing IAM |
| Tenant A via API | Operate on authorized resources within tenant A | Accessing tenant B by changing IDs |
| Staging CI | Build and deploy designated staging resources | Modifying production, reading production secrets, granting itself stronger roles |
| Admin interface | Authorized actions for privileged identities | Access by unauthenticated or regular users |

If a compartment legitimately requires read access to sensitive assets across multiple tenants for a real business need, record that as **residual risk** and apply compensating controls such as approvals, monitoring, export limits, or process separation.

## 14. Case study: separating submission processing from grade data

### Context

The platform allows students to submit PDFs. A parser extracts content, the grading service evaluates submissions, and instructors confirm grades. Everything currently runs in a single `grading-all-in-one` deployment using a DB account with `UPDATE grades` privilege and read access to every file in the bucket.

A parser processing untrusted files has a higher probability of bugs than a service reading only validated data. Bundling privileges lets a parser flaw reach straight into the grade table.

### Design decisions

| Component | Before | After compartmentalization | Why |
| --- | --- | --- | --- |
| File intake | Receives file and runs parser directly under API privileges | API checks permissions; file saved to quarantined store | Reduce privileges handling untrusted input |
| Parser | Has DB privileges and shared secrets | Dedicated workload, cannot modify grades, CPU/RAM/network limits | Limit blast radius if parser is compromised |
| Parser output | Writes directly to grade table | Writes intermediate result matching schema and trusted job | Separate parsed data from business mutation authority |
| Grading service | Trusts parser output | Verifies job, tenant, state, and business conditions | Do not grant grade-modification authority to parser |
| File store | One broad-permission bucket | Quarantined input zone and private output zone with distinct permissions | Reduce out-of-scope reads/writes |
| Pipeline | System-wide deploy privileges | Component/environment-scoped deploy identities | Limit intrusion via CI/CD paths |

### Proposed flow

```mermaid
sequenceDiagram
    participant H as Student
    participant A as Submission API
    participant S as Quarantined File Store
    participant P as Parser Worker
    participant G as Grading Service
    participant D as Grade DB
    H->>A: Submit assignment for assignmentId
    A->>A: Verify identity and submission rights
    A->>S: Store private file, attach job/tenant
    A-->>H: Return submission ID
    P->>S: Read only job's exact file
    P->>G: Send scoped intermediate result
    G->>G: Verify job, state, tenant, and business permissions
    G->>D: Perform only valid updates
    Note over P,D: Parser has no direct privilege to modify grades
```

### Risk → control → verification

| Risk ID | Scenario | Control | Verification |
| --- | --- | --- | --- |
| **C-01** | Compromised parser attempts to modify grades | Parser identity lacks DB grade-write privileges | Sending `UPDATE grades` from parser identity must be denied |
| **C-02** | Parser attempts to read another class's file | File store enforces permissions by job and tenant | Attempting out-of-scope job/file is denied |
| **C-03** | Parser accesses admin services | Network policy and internal authn/authz | Unneeded connection/API calls are blocked |
| **C-04** | Parser output spoofs a job | Grading service verifies provenance and state | Wrong-tenant, invalid-schema, or replayed jobs do not alter grades |
| **C-05** | Malicious file causes overload | CPU/RAM/time/quota limits | Fault injection proves other compartments remain available within targets |
| **C-06** | Input file store configured as public | Private by default; identity-based access | Unauthenticated access attempt receives no file |
| **C-07** | Policy service fails | Fail-secure; never skip checks | Sensitive operations are neither created nor finalized without a permission decision |

### Trade-offs and residual risks

The new design adds intermediate queues/flows, service identities, and observability requirements. Latency may increase, operations are more complex, and misconfiguration can stall jobs. However, responsibilities are clearer and the consequences of a single compromise can be contained.

Residual risks include: runtime isolation escapes, misgranted IAM permissions, flawed shared dependencies, output data exploitation at the grading service, or misuse by a genuinely authorized insider. Cross-compartment testing and post-change reviews are therefore required.

## 15. Testing to prove boundaries exist beyond the diagram

### 15.1. Testing permissions with real identities

A comment saying "parser must not modify grades" is worthless if its actual service account has `UPDATE` privilege. Test in a controlled environment using **workload-equivalent identities**.

| Test case | Action | Expected result |
| --- | --- | --- |
| T-01 | Parser reads its assigned job's exact file | Allowed per policy |
| T-02 | Parser reads another tenant's file | Denied |
| T-03 | Parser executes `UPDATE` on grade table | Denied at DB or appropriate layer |
| T-04 | Parser reads grading/admin secrets | Denied |
| T-05 | Parser calls admin API over the network | Blocked by connectivity and/or authorization |
| T-06 | Grading service processes malformed/wrong-job message | Does not alter grades or create unauthorized side effects |
| T-07 | Notification worker reads the entire grade table | Denied |
| T-08 | Staging pipeline deploys to production | Denied |
| T-09 | Tenant A user switches `courseId` to tenant B | No tenant B data returned |
| T-10 | Input file accessed directly without authorization | Content not returned |

### 15.2. Failure and propagation testing

Simulate a hung parser, high memory usage, grading service timeout, slow queue, disconnected cache, or unresponsive compartment. Expected outcomes cover not just error handling, but **preserving security invariants**:

- Unverified jobs are never automatically marked complete.
- Unscanned/unverified data is never published.
- Loss of access to private storage never falls back to a public bucket.
- Policy service unavailability never bypasses authorization.
- Another compartment never elevates itself to admin privileges to "rescue" a failed job.

### 15.3. Cross-compartment breach testing

Assume "the parser is compromised" and inspect what is reachable from the parser's position. Actual vulnerability exploitation is unnecessary; use probes, integration tests, policy simulators, or test identities to verify connectivity and effective permissions within authorized bounds.

**Evidence stronger than a diagram:** test results across DB, network, object storage, IAM, KMS, logs, and CI/CD, along with timestamp, environment, principal, and anything not yet verified.

## 16. Pre-implementation compartmentalization design workflow

1. **Inventory assets and actions:** which data needs protection, which components read/write, and which incidents carry high impact?
2. **Catalog identities:** users, APIs, workers, webhooks, admins, CI/CD, and external providers.
3. **Map data flows:** specify where each component receives input, sends output, and with what privileges.
4. **Define trust domains and compartments:** separate untrusted data processing from components holding secrets and high privileges.
5. **Write security invariants:** e.g., "parser cannot modify grades," "tenant A cannot read tenant B."
6. **Design PEPs at every boundary:** authenticate source, check action/resource/tenant, bound payload.
7. **Design execution and resource isolation:** identity, connectivity, data zones, secrets, CPU/RAM/quotas.
8. **Specify failure paths:** timeouts, unavailability, stale jobs, queue duplicates, permission revocation, and shared-compartment incidents.
9. **Document trade-offs and residual risks:** cost, latency, complexity, shared dependencies, recoverability.
10. **Prepare verification evidence:** negative tests, fault injection, and post-deployment effective-permission checks.

### Concise architectural decision template

```text
Decision ID: COMP-01
Assets: Student submissions and per-tenant grade tables.
Scenario: File parser is compromised and attempts to read/modify data outside its job.

Boundary:
- Parser separated from grading service.
- Each workload has its own identity/secrets.
- Input file store isolated from report store.

Controls:
- Parser reads only the job's input and writes intermediate results.
- No privilege to modify grade tables or IAM.
- Network blocked outside approved destinations.
- Grading service verifies job, tenant, state, and permissions.
- CPU/RAM/time and job-count limits.

Verification:
- Test that parser cannot UPDATE grades or read admin secrets.
- Cross-tenant/job, malformed-message, and replay tests.
- Effective network connectivity and file-store permission tests.
- Fault injection when parser hangs and policy service fails.

Trade-off:
- More workloads, policies, and communication hops.

Residual risk:
- Misconfiguration, shared dependencies, and potential sandbox escape.
Owner/review:
- Backend + Platform/Security; review when adding parsers or egress destinations.
```

## 17. Misconceptions and anti-patterns

**"Splitting into microservices means we are compartmentalized."** If every service shares the same DB admin role, secrets, open network, and arbitrary mutual calls, blast radius remains large.

**"We just need multiple Kubernetes namespaces."** Namespaces help group resources, but actual isolation depends on NetworkPolicy, RBAC, runtime, workload privileges, and cluster configuration. Never treat default namespaces as an absolute security boundary.

**"Separating databases per tenant makes cross-tenant leaks impossible."** APIs or admin principals may still access multiple databases; backups, file stores, and analytics systems may share data. Every path must be verified.

**"Blocking inbound is enough; egress doesn't need management."** A compromised component can use outbound connections to call sensitive services or exfiltrate data.

**"Internal services can trust any payload from the queue."** Messages can be malformed, duplicated, contain client-controlled values, or arrive after permissions change; verify at the point of execution.

**"A worker without DB privileges but with KMS admin is safe."** Key usage, IAM, and auxiliary resource permissions can indirectly grant broad capabilities; inspect effective privileges.

**"More compartments are always better."** Too many unnecessary boundaries increase operational overhead, misconfigurations, and communication hops. Compartments should reflect assets, trust levels, and risk, not just make a diagram look impressive.

**"When one compartment fails, temporarily grant admin privileges to all workers to recover."** This erases boundaries at the exact moment the system is most vulnerable. Use controlled break-glass mechanisms if business operations truly require them.

## 18. Hands-on exercise: identifying compartments for a learning platform

A system has the following components:

- `upload-api`: receives submissions across multiple schools.
- `document-parser`: opens and extracts PDF content.
- `grade-service`: grades and updates scores per business rules.
- `report-export`: generates CSVs for instructors.
- `notification-worker`: sends emails.
- `ops-console`: handles administration and incident response.

Currently, all components share one IAM role, one DB secret with admin privileges, one public bucket, and a flat network with no internal connectivity policies.

**Tasks:** (1) propose at least four compartments; (2) draw boundaries and permitted flows; (3) identify privileges to remove; (4) write six negative test cases; (5) name one shared dependency that could cause multiple compartments to fail together; (6) document two implementation trade-offs.

### Reference guidance

**Proposed compartments:** submission intake; untrusted file parser; grading business logic; report export; notifications; operations. Compartments may share infrastructure reasonably while keeping identity, permission, and data boundaries intact.

**Privileges to narrow:** parser cannot modify grades; export reads only job-required data; notification cannot read the global grade table; ops does not hold standing credentials for all data by default; bucket is not public; staging has no production privileges.

**Six negative tests:** parser modifying grades is denied; parser reading admin secrets is denied; tenant A instructor exporting tenant B report is denied; notification reading all grades is denied; unauthenticated direct file access is denied; wrong-tenant or replayed jobs do not alter grades.

**Shared dependency:** a shared DB, queue, identity system, or orchestration network can cause widespread failure without proper resource limits and redundancy.

**Trade-offs:** additional infrastructure and IAM/NetworkPolicy configuration; higher communication latency and observability needs; in exchange for containing parser flaws and eliminating unnecessary privileges.

## 19. Compartmentalization design review checklist

- [ ] Are assets, sensitive actions, and blast radius limits identified?
- [ ] Is there an inventory of compartments by trust level, task, and data?
- [ ] Is there a diagram of data flows, control paths, and boundary crossings?
- [ ] Does each workload have a narrow identity and permissions, without arbitrary secret sharing?
- [ ] Are tenants, environments, and sensitive resources bound from trusted sources?
- [ ] Are ingress, egress, and unnecessary internal call paths restricted?
- [ ] Do parsers or components handling untrusted input have restricted execution zones?
- [ ] Do temporary data, verified data, reports, and backups have appropriate access policies?
- [ ] Do cross-boundary jobs/queues/webhooks have authentication, authorization, anti-replay, and state checks?
- [ ] Can a compromised component impersonate another workload or escalate its own privileges?
- [ ] Are there CPU/RAM limits, job caps, tenant quotas, and cascading-failure protections?
- [ ] Have shared dependencies been identified and addressed per recovery targets?
- [ ] Could policy, file store, or key system failures inadvertently open boundaries?
- [ ] Have cross-tenant access, worker privilege escalation, IAM/DB/network, and side effects been tested?
- [ ] Has effective post-deployment configuration been verified, not just diagrams/IaC?
- [ ] Is there a plan to isolate incidents, rotate secrets, revoke permissions, and recover each compartment?
- [ ] Are performance/cost trade-offs and residual risks recorded in architectural decisions?

## 20. Key takeaways

**Compartmentalization** is the practice of dividing a system into domains with **clear trust and control boundaries** so that a bug, compromised component, or resource incident does not spread elsewhere. Isolation is not just splitting servers, containers, namespaces, or subnets; it requires combining **separate identities, least privilege, data controls, network permissions, execution constraints, and resource limits**. Every boundary crossing must be verified by action and scope, including in asynchronous jobs and error states. To know whether compartments truly protect the system, test under the assumption that **one compartment is already compromised** and prove it cannot freely read, modify, or control assets outside its task.
