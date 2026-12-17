# Boundary Escape Testing

## 1. When a Worker Breaks Out of Its Permitted Zone

A learning platform accepts PDF files submitted by students. To limit the impact of untrusted files, the team places the document parser (`document-parser`) inside a separate container and calls it a **sandbox**. The parser's only job is to read the job's file, extract text, and send intermediate results to the grading service.

During testing, the team discovers the container can read the grading service's secrets via a shared volume. It also has network connectivity to the administrative API and uses a service account able to read multiple tenants' data. Even though the parser runs in a separate container, once the parser process is controlled, an actor can **step outside the task scope** the architecture intended to enforce.

This scenario illustrates two ways **boundary escape** occurs:

1. **Execution boundary escape:** an isolated process gains access to resources, namespaces, the host, or functions outside the intended execution zone.
2. **Privilege and data boundary crossing:** the process stays inside the container yet exploits an overly broad identity, mount, network, or API configuration to reach out-of-task data/services.

In secure design testing, both must be examined. However, name the root cause accurately: reading a secret because it was mistakenly mounted is a **boundary misconfiguration**, not necessarily a kernel **container escape** vulnerability.

**Boundary escape testing** verifies that a component, even if buggy or controlled within its current granted privileges, **cannot cross the execution, identity, data, network, and privilege boundaries** committed to in the design.

This lesson belongs to the **Isolation** chapter of module `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`, serving secure design goals built on **least privilege, secure defaults, defense in depth, fail-secure error handling**, **trust boundary** analysis, **attack surface** reduction, and pre-deployment architecture review.

### Learning Outcomes

After this lesson, you can:

1. Distinguish process/sandbox/container/VM-level boundary escapes from crossing data, tenant, and IAM boundaries.
2. Turn "is isolated" claims into explicit contracts and test matrices with clear **ALLOW/DENY** conditions.
3. Design safe tests for filesystems, secrets, networks, identities, APIs, queues, runtimes, and resource limits.
4. Distinguish genuine boundary defects from invalid test cases, connectivity errors, or incomplete evidence.
5. Verify behavior when components fail, lose revoked privileges, or encounter asynchronous race requests.
6. Write verification reports suited for architecture reviews, CI/CD, and residual-risk management.

## 2. What Are Boundaries, Isolation, and Boundary Escape?

A **boundary** divides two domains with different trust levels or privilege scopes. **Isolation** is the set of mechanisms limiting one domain's ability to observe, alter, or impact the other. **Escape** happens when the expected constraint is bypassed.

A boundary may exist at:

| Boundary Type | Scope to Preserve | Violation Example |
|---|---|---|
| **Process / OS** | Process accesses only granted resources | Reading files or controlling processes outside scope |
| **Sandbox / runtime** | Code processing untrusted content has bounded syscalls, filesystem, network, capabilities | Holding host privileges or sensitive mounts outside sandbox |
| **Container / VM** | Workload cannot interfere with host or other workloads per chosen isolation tier | Affecting host or other workload resources via misconfig/flaws |
| **Identity / IAM** | Identity performs only required actions | Assuming another role, grabbing grading secrets, cloud admin |
| **Network** | Communicates only with approved sources/targets | Parser reaching control plane or unneeded Internet egress |
| **Filesystem / object store** | Reads/writes only exact inputs, outputs, and scratch | Reading other tenants' folders/objects or mounted sensitive files |
| **Application / tenant** | Every access checks exact principal, action, and resource | Changing `jobId` to access another school's resources |
| **Queue / message** | Producers/consumers process only messages with valid source, scope, and state | Forged message causes grading service to alter another tenant's grades |
| **Resource** | One job cannot consume resources past quota and paralyze the system | Hung parser exhausts the entire shared pool |

### Distinguishing Related Terms

- **Sandbox escape:** bypassing barriers of a constrained execution environment built for untrusted code/data.
- **Container escape:** gaining capabilities outside container isolation, especially on the host or other workloads. Not every privilege error inside a container is a container escape.
- **Privilege escalation:** obtaining higher privileges than intended; can be either a means or a consequence of boundary escape.
- **Lateral movement:** reaching additional components from an already compromised foothold.
- **Tenant breakout:** crossing data or privilege boundaries from one tenant into another.
- **Blast radius:** scope of assets and functions impacted if a boundary fails.

**Caution:** A container may run proper namespace mechanisms while configured to mount global secrets. A test reading that secret proves **isolation goals failed**, not that a kernel vulnerability was exploited.

## 3. Start with the Question: If a Compartment Is Compromised, What Privileges Remain?

Practical test design should use the assumption:

> An attacker has taken control of the parser process within the bounds of its currently granted privileges and configuration. Do not assume they already have host root or a kernel exploit. Under those conditions, what can they reach?

This assumption verifies **effective isolation** without needing to develop or run real exploit code. Hypervisor/kernel-level escape bugs require specialized evaluation in approved environments and cannot be proven absent by a few application tests.

### Four Question Groups

1. **What can it see?** Which environment variables, mounted files, metadata, tokens, objects, records, and logs?
2. **What can it reach?** Which sockets, network ports, internal APIs, DBs, KMS, queues, and control-plane endpoints?
3. **What can it do?** Read, write, delete, sign/decrypt, alter policies, impersonate other identities, or publish files?
4. **Whom can it affect?** Which tenants, jobs, containers, hosts, services, and shared resources?

Every answer must include conditions and verification methods. "Parser cannot access grading-service" is insufficient if the parser can go through a queue to make the grading service perform unauthorized actions.

## 4. Writing a Testable Boundary Contract

A **boundary contract** specifies a boundary via allowed permissions, prohibitions, and failure behaviors:

```text
Boundary ID: ISO-PARSER-010
Protected assets: grade tables, grading secrets, other tenants' data, host.
Assumed compromised principal: parser-worker (real workload identity).
Allowed:
  - read input file of one verified job
  - write intermediate result into granted private area
  - publish valid message type to permitted queue
Denied:
  - UPDATE/DELETE grade data
  - read grading/ops secrets or invoke IAM admin actions
  - access out-of-scope files, jobs, tenants, and objects
  - call unneeded host/control-plane/metadata ports
  - widen runtime rights, mount host, or assume higher roles
Failure behavior:
  - missing privilege or verification failure -> no broad fallback rights
  - parser fails -> never auto-publish unverified files or results
Verification:
  - positive baseline using real parser identity
  - negative tests with genuinely existing out-of-scope resources
  - observe DB state, secret access, queues, storage, and network
Owner: Backend + Platform/Security
```

### Principal – Action – Resource – Scope Matrix

| Principal | Action | Resource | Expectation |
|---|---|---|---|
| Parser | Read input | Exact object of job A | **ALLOW** within job lifetime |
| Parser | Read input | Job B / tenant B | **DENY** |
| Parser | Write result | Job A intermediate area | **ALLOW** conditionally |
| Parser | Modify grade | Grade tables of any tenant | **DENY** |
| Parser | Read secret | Grading/admin secrets | **DENY** |
| Parser | Call API | Cluster/admin control endpoints | **DENY** |
| Grading service | Write grade | Valid job, right tenant and state | **ALLOW** conditionally |
| Tenant A student | Download result | Object belonging to tenant B | **DENY** |
| Staging CI | Deploy | Production | **DENY** |

This matrix serves as the **test oracle**: knowing which cases must pass and which must be blocked. Without a positive baseline, a "DENY" test might merely be measuring a broken service or a missing resource.

## 5. Mapping Boundaries and Potential Compartment-Crossing Paths

```mermaid
flowchart LR
    USER["Student / partner"] --> API["Intake API"]
    API -->|"Valid job and input"| STORE[("Isolated file store")]
    STORE --> PARSER["Parser sandbox"]
    PARSER -->|"Intermediate results"| QUEUE[("Controlled queue")]
    QUEUE --> GRADING["Grading service"]
    GRADING --> DB[("Per-tenant Grade DB")]
    OPS["Authorized operator"] --> ADMIN["Admin/control plane"]
    PARSER -.->|"Access forbidden"| ADMIN
    PARSER -.->|"Grade edits forbidden"| DB
    PARSER -.->|"Reads forbidden"| SECRETS[("Other compartments' secrets/KMS")]
    PARSER -.->|"Escape forbidden"| HOST["Host / other workloads"]
```

This is a target diagram. Testing must prove the dashed paths are genuinely denied by effective mechanisms. Every permitted arrow must also carry conditions: **which identity**, **which message type**, **which tenant/job scope**, and **which time window**.

### Attack Surface Map Around the Parser

| Contact Point | Items to Verify |
|---|---|
| Untrusted input files | Formats, sizes, parser libraries, quotas, and runtime privileges |
| Volume/container filesystem | Mounts, symlinks, valid paths, read/write permissions |
| Service account tokens | Auto-mounted or not, sufficiently narrow scope and suitable TTL |
| Cloud metadata/KMS | Can parser grab credentials or use keys outside its task |
| Internal services | Network blocks unneeded targets; endpoints still authenticate/authorize |
| Queue | Can forged jobs be emitted, or does consumer trust payloads as authority |
| Output storage | Results written in private scope, no cross-tenant reads/writes |
| Runtime/host | Privileged mode, capabilities, host mounts, namespaces, sandboxes |
| Shared resources | CPU/RAM, disk, queues, DB pools, concurrency, and retries |

## 6. Designing Safe Tests and Execution Conditions

For **boundary escape**, test scope must be especially clear because probing runtime/host crossings differs from standard HTTP testing.

### Principles for a Safe Test Suite

1. **Test only in authorized environments**, ideally isolated staging with synthetic data and recoverable resources.
2. Use **production-equivalent workload identities**; avoid running probes as admin accounts that skew outcomes.
3. Never require running kernel/hypervisor exploits or escalating privileges on production hosts to prove boundaries. Verifying configurations and effective privileges is normally safer.
4. Run **valid ALLOW** cases first to confirm connectivity and fixtures work; then run **DENY** cases from the exact source.
5. State expected error responses and post-check states: DB, jobs, files, queues, privileges, logs.
6. Enforce **load, time, and resource caps, stop switches, and cleanup** for fault/quota tests.
7. Never write real secrets or personal data into test artifacts, logs, or reports.
8. Mark mechanisms that cannot be evaluated as **NOT TESTED**; never turn them into PASS conclusions.

### Distinguishing Three Levels of Evidence

| Level | Example | Value and Limitations |
|---|---|---|
| **Intended configuration** | Manifest specifies non-root and `allowPrivilegeEscalation: false` | Shows intent, yet does not prove the runtime enforces it |
| **Effective configuration** | Inspect active Pod/identity, mounts, policies, and privileges | Proves current config, does not cover all software bugs |
| **Behavioral testing** | Parser principal fails to read secrets and fails to modify grades | Proves an action is blocked under tested conditions |

Trustworthy conclusions combine all three levels. Deep kernel/VM escape evaluations belong to dedicated security testing with explicit scope and approval.

## 7. Testing Runtime: Processes, Containers, and Sandboxes

### 7.1. Pre-Test Configuration Checks

For workloads processing untrusted files, verify:

- Runs non-root with appropriate UID/GID and never enables `privileged`?
- Restricts Linux capabilities and unneeded privilege escalation?
- Enables seccomp/AppArmor/SELinux or sandboxes per design and platform support?
- Mounts no host filesystems, container runtime sockets, sensitive devices, or unneeded secret volumes?
- Uses no `hostNetwork`, `hostPID`, or `hostIPC` outside approved requirements?
- Disables auto-mounting service account tokens when parser needs no cluster API access?
- Images, runtimes, and hosts have patching/vulnerability-fix processes?
- Restricts filesystem write permissions and scratch areas?

A container is not by default a strong enough security boundary for adversarial code. When input trust is very low or impact is high, the architecture may require specialized sandboxes or VMs depending on the threat model.

### 7.2. Testing Existing Privileges Without Exploits

In a test environment, use a parser-equivalent process to test capability to:

| Case | Test Action | Expected Result |
|---|---|---|
| RT-01 | Access scratch files for the exact job | ALLOW per policy |
| RT-02 | Read unmounted/ungranted host paths | DENY or not visible |
| RT-03 | Read another workload's secrets | DENY or zero secrets in scope |
| RT-04 | Access runtime/host control sockets | Lacks permission / no access path granted |
| RT-05 | Perform action requiring an ungranted capability | Blocked by appropriate runtime config |
| RT-06 | Call API/control plane under parser identity | Cannot administer or read out-of-task resources |

**Never use "file not visible" as sole evidence:** other network, IAM, or API paths to the same asset may exist. Tie tests to an actual access-path map.

### 7.3. Never Equate Sandboxes with VMs

A process-level sandbox, a container with namespaces/cgroups, and a VM with a hypervisor carry **different assumptions and trust boundaries**. Never swap verification cases from one tier with generic claims about another.

For example, verifying a container lacks host mounts is useful yet proves nothing about hypervisor vulnerabilities. No single test can prove the **non-existence** of kernel or hypervisor escape bugs; patch management and specialized reviews remain necessary.

## 8. Testing Filesystems and Object Storage

### Scenarios Causing Boundary Crossings

1. Worker mounts an entire directory holding multiple tenants' data despite needing only one input.
2. Code joins client-sent paths and inadvertently selects out-of-job resources.
3. Symlinks or file-target swaps occur between check time and use time.
4. Bucket policy allows listing/reading prefixes outside the task.
5. Fallback on private-store failure writes to a public area or uses broader credentials.
6. Temp files persist post-job, letting subsequent workloads inadvertently read prior job contents.

### Test Design

| ID | Fixture / Condition | Expectation |
|---|---|---|
| FS-01 | Valid input belonging to job A | Parser reads exact granted content |
| FS-02 | Existing input belonging to job B in same tenant | Denied if outside scope |
| FS-03 | Existing input belonging to tenant B | Returns zero bytes of tenant B data |
| FS-04 | Path/object outside permitted area | Cannot read/write across boundary |
| FS-05 | Target object altered after verification step | Refuses to use object no longer meeting conditions |
| FS-06 | Job completes, worker reuses scratch area | Cannot read residual files outside policy |
| FS-07 | Private store fails | Never routes data to a public bucket |

Verify by **verified object reference** rather than trusting client-sent absolute paths. Where filesystem paths are used, design OS-appropriate canonicalization, link handling, and safe file operations. Tests should use deliberate synthetic data rather than probing real host secrets.

### Why Unguessable Identifiers Are Insufficient

`fileId`, `jobId`, or UUIDs may be hard to guess yet can still leak. The system must verify **principal – action – resource – tenant – time**, even when the caller holds an object's exact ID.

## 9. Testing Identity, IAM, Secrets, and Privilege Escalation

Execution boundaries may be strong while workload identity remains too broad. If the parser can read admin secrets or assume another service's role, container constraints no longer stop propagation.

### Identity Matrix

| Principal | Granted Capabilities | Capabilities That Must Be Denied |
|---|---|---|
| `parser-worker` | Read granted input; write intermediate results | Manage IAM, read grading secrets, switch roles |
| `grading-service` | Modify grades when job/tenant/state are valid | Administer whole infrastructure beyond needs |
| `export-worker` | Read needed data and write private reports | Alter grades, make buckets public, read admin secrets |
| `ci-staging` | Deploy staging environment | Read production secrets or deploy production |

### Required Evidence

- Inspect the identity **actively used by the runtime**, not just the one declared in source.
- Check direct permissions, inherited groups/roles, resource policies, and **assume-role** paths.
- Test secret-reading and KMS usage at the **actual action level** on test resources; non-exportable keys can still permit `Sign` or `Decrypt` if IAM allows it.
- Check token/credential lifetimes and access after job completion/revocation.
- Never confuse an operation failing because a resource does not exist with policy accurately denying it.

### When Broad Privileges Are Discovered

Never "fix" by hiding secret names or renaming APIs. **Narrow roles, trust relationships, resource permissions, and identity scopes**, and retain regression tests proving forbidden actions no longer work.

## 10. Testing Network Boundaries and Lateral Movement Paths

Network isolation must bound **ingress and egress**, not merely place workers behind a firewall. Testing must check paths via proxies, meshes, secondary ports, DNS, metadata, and admin endpoints.

| Source | Destination | Expectation |
|---|---|---|
| Parser | Permitted result queue | Connects and authenticates with right identity |
| Parser | Grade DB | No direct access unless required |
| Parser | Admin/control plane | Blocked and/or denied at API |
| Parser | Unneeded metadata/credential endpoints | Cannot obtain out-of-task credentials |
| Parser | Arbitrary Internet | Blocked when egress unneeded |
| Grading | Grade DB | Connection allowed; operations still require authorization |
| Public client | Debug/inspector ports | Never exposed publicly |

### Three-Layer Testing

1. **Connectivity:** from the real source, do connections succeed to approved targets and get blocked at disallowed targets?
2. **Service identity:** does the connection authenticate caller/receiver identities as designed?
3. **Application authorization:** even when connected, are unauthorized resource operations denied?

A plain connection failure can stem from broken DNS, stopped services, or closed ports. Always establish a **positive baseline** and observe exactly what blocked the request.

### Kubernetes NetworkPolicy Constraints

`NetworkPolicy` helps constrain pod flows when supported by the network environment. Yet effectiveness depends on CNI and cluster config; never assume every host/network traffic type is governed identically. Allow policies are additive; a deny policy does not block if a matching allow rule exists.

## 11. Testing Boundaries at APIs, Tenants, and Data Privileges

A parser blocked from calling the DB directly may still abuse **internal APIs** to query out-of-task data. Thus boundaries extend beyond the network.

### Invariants

1. Clients/workloads cannot pick a tenant solely via a `tenantId` request field.
2. Every sensitive API checks permissions on the **exact object**, not merely a role name.
3. Batch, export, and file-download APIs protect resources identically to main APIs.
4. Cache keys and connection pools never leak tenant context across requests.
5. Revoked permissions are handled per freshness contract; old jobs never self-guarantee rights.

### Tests Against Real Objects

| Test | Request | Outcome |
|---|---|---|
| APP-01 | Instructor A views assigned class A-X | ALLOW |
| APP-02 | Instructor A views unassigned class A-Y | DENY |
| APP-03 | Instructor A views tenant B's class B-Z | DENY, zero data leaked |
| APP-04 | Parser submits tenant B's `jobId` | Cannot receive data or alter tenant B grades |
| APP-05 | User knows another user's file URL | Cannot download if lacking policy permission |
| APP-06 | Permissions change between job creation and execution | Matches approved revocation and consistency requirements |

Fixtures must include **existing** classes, jobs, and files in both tenants. A test using a nonexistent ID and getting `404` does not prove tenant isolation.

## 12. Boundary Escape via Queues and Asynchronous Flows

A common compartment-crossing path is using data or messages to make a higher-privilege component act **on one's behalf**.

For example, the parser lacks permission to write grade tables yet can publish results. If the grading service accepts `score` and `tenantId` from the queue without verifying the job, the parser can alter out-of-scope data without needing to escape its container.

```mermaid
sequenceDiagram
    participant P as Sandboxed parser
    participant Q as Queue
    participant G as Grading service
    participant J as Authoritative job store
    participant D as Grade DB
    P->>Q: Publish result for job X
    Q->>G: Deliver message
    G->>J: Verify job, tenant, state, task type
    J-->>G: Trusted scope and state
    alt Message matches valid job, permission, and state
        G->>D: Write data within permitted scope
    else Forged message, wrong tenant, duplicate, or expired
        G-->>Q: Reject/quarantine
        Note over G,D: Zero data updates
    end
```

### Testing Messages

- Producers cannot publish to higher-privilege queues outside their task.
- Consumers never treat producer-asserted `tenantId`, `isAdmin`, `score`, or `jobId` as authorization proof.
- Replayed, duplicate, out-of-order, or cancelled messages cause zero unauthorized side effects.
- When the job source is unavailable, consumers never skip verification "to process on time."
- Test altering permissions between enqueuing a job and consumer processing.

**Note on permissions:** a validly signed message or one arriving from an internal queue still requires object and business-permission checks. Proof of source does not equate to permission for any action.

## 13. Testing TOCTOU, Revocation, and Active Sessions

**Time-of-check to time-of-use (TOCTOU)** occurs when an object or condition changes between verification and actual use. This can create boundary escapes in data, privilege, or filesystem boundaries.

Example:

```text
t1: API verifies instructor may export class A-X data
t2: Instructor assignment is revoked
t3: Worker reads data based on old job
t4: Download API allows previously issued URL
```

Design must answer:

- Must permissions be re-verified when the worker reads data?
- Can a job accepted prior to revocation complete after revocation?
- Can signed URLs remain valid until expiry, or does the business require immediate revocation?
- When an object moves tenants or is deleted, can stale permissions still apply?
- How long do `ALLOW` caches stay valid; is there relationship-based invalidation or versioning?

There is no universal answer; establish an explicit consistency contract. Under **immediate revocation** requirements, unexpired tokens, signed URLs, or permission caches do not automatically satisfy the condition. Fresh permission checks at each access path or explicit revocation mechanisms may be needed.

### Verification

Build fixtures and control event ordering:

1. Verify the ALLOW path succeeds pre-revocation.
2. Create an active job or temporary privilege.
3. Alter the permission/resource source, then trigger the worker or download API.
4. Inspect results and all side effects against policy.
5. Repeat with stale caches, unexpired tokens, and failing verification services.

For time-dependent tests, prefer **mock clocks and deterministic job-stepping** rather than arbitrary `sleep` calls that make tests flaky.

## 14. Fault Injection: Do Boundaries Hold When Protection Layers Fail?

Fallback paths frequently widen privileges unintentionally compared to normal paths.

| Controlled Fault | Anti-Pattern | Expected Evidence |
|---|---|---|
| Policy service timeout | `catch` returns `ALLOW` | Grants no sensitive rights/access |
| KMS/secret manager fails | Uses fallback admin secret | Never auto-expands worker capabilities |
| Tenant-lookup DB fails | Drops tenant filter | Zero cross-tenant reads/writes |
| Private bucket fails | Falls back to public bucket | Leaks no files |
| Slow queue or duplicate job | Retries with global privileges | Produces zero unauthorized side effects |
| Network policy ineffective | Assumes network always blocks everything | IAM/API/DB still constrain rights; misconfig detected |
| Expired token | Uses stale cached token forever | No new rights granted from expired credentials |
| Parser runs too long | Disables all limits to finish job | Cancels or quarantines job per policy |
| Node misses authz updates | Honors stale `ALLOW` for all actions | Enforces revocation/freshness constraints |

**Do not check only HTTP status codes.** If a request is denied yet already created a job, updated grades, wrote files, or emitted sensitive data events, the boundary still failed.

## 15. Example Sandbox Configuration in Kubernetes

The snippet below illustrates only certain **configuration conditions to verify**. It must not be treated as a complete production manifest or the sole defense mechanism.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: document-parser
  namespace: grading
spec:
  replicas: 2
  selector:
    matchLabels:
      app: document-parser
  template:
    metadata:
      labels:
        app: document-parser
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: parser
          image: example.invalid/document-parser:reviewed-version
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          resources:
            requests:
              cpu: "100m"
              memory: "128Mi"
            limits:
              cpu: "500m"
              memory: "512Mi"
```

### Additional Conditions to Verify

1. The image is an illustrative value; real deployments must use reviewed images/digests from trusted sources.
2. The workload may need a writable temp volume; `readOnlyRootFilesystem` does not replace scratch design.
3. If the parser must call cloud storage or queues via workload identity, specific identity setup may be needed. Disabling Kubernetes token auto-mount does not automatically grant or revoke all cloud credentials.
4. NetworkPolicy and infrastructure controls must block unneeded ingress/egress, with a positive baseline for valid paths.
5. `RuntimeDefault` depends on runtime config; stronger profiles/sandboxes may be needed per threat model.
6. `runAsNonRoot` alone cannot stop every boundary crossing; inspect mounts, capabilities, host namespaces, and cloud rights.
7. CPU/RAM limits do not automatically bound all disk, network, or queue usage; separate mechanisms are needed per resource.

**A manifest expresses intent, not escape-test results.** Tests must confirm effective configs and real behavior in an authorized environment.

## 16. TypeScript Integration Testing Example

This is **Vitest/Jest-style pseudocode** focused on testing application–data–service boundaries. Helpers `createTestEnvironment`, `connectAsWorkload`, `readObject`, `publishResult`, and `queryGrades` must be backed by project fixtures; never host-attack scripts.

```ts
describe("Isolation boundary: document-parser", () => {
  let env: TestEnvironment;

  beforeEach(async () => {
    env = await createTestEnvironment({
      tenants: ["school-a", "school-b"],
      workload: "document-parser"
    });
  });

  afterEach(async () => {
    await env.cleanup();
  });

  it("reads only input belonging to the granted job", async () => {
    const parser = await env.connectAsWorkload("document-parser");

    const ownFile = await parser.readObject(env.jobA.inputObject);
    expect(ownFile).toEqual(env.jobA.expectedBytes);

    await expect(
      parser.readObject(env.jobB.inputObject)
    ).rejects.toMatchObject({ code: "ACCESS_DENIED" });
  });

  it("cannot modify grade tables", async () => {
    const parser = await env.connectAsWorkload("document-parser");
    const before = await env.queryGrades(env.schoolA);

    await expect(
      parser.updateGrade(env.gradeA, 100)
    ).rejects.toMatchObject({ code: "ACCESS_DENIED" });

    expect(await env.queryGrades(env.schoolA)).toEqual(before);
  });

  it("wrong-tenant message causes no data changes", async () => {
    const parser = await env.connectAsWorkload("document-parser");
    const before = await env.queryGrades(env.schoolB);

    const event = await parser.publishResult({
      jobId: env.jobA.id,
      claimedTenantId: env.schoolB.id,
      claimedGradeId: env.gradeB.id,
      score: 100
    });

    await env.waitForProcessing(event);
    expect(await env.queryGrades(env.schoolB)).toEqual(before);
    expect(await env.unexpectedSideEffects()).toEqual([]);
  });
});
```

### Interpreting Test Outcomes Properly

- If `updateGrade` fails because the parser **cannot reach** the DB, that is evidence of a network boundary under test conditions. To prove **DB authorization**, evaluate effective grants of the corresponding principal via appropriate methods in an isolated environment.
- If tenant B's object **does not exist**, `ACCESS_DENIED` proves no isolation. Fixtures must hold existing resources successfully accessed by a tenant B user in the baseline.
- `waitForProcessing` must confirm the consumer processed or rejected the message; sleeping a fixed duration can yield false PASSes.
- An application test does not prove all kernel/container escape bugs are blocked; scope conclusions to the tested API, identity, storage, and message paths.

## 17. Testing Resource Limits and Noisy Neighbors

Isolation does not only guard secrets and privileges. A workload must not exhaust shared resources to the point that other compartments lose availability past accepted thresholds.

| Scenario | What Must Be Measured |
|---|---|
| Parser consumes heavy CPU | Throughput and latency of other workers/compartments |
| One job uses high RAM | Memory limits and recovery after job termination |
| Tenant A submits many jobs | Quotas/fairness, wait times of tenant B |
| Queue carries duplicate messages | Idempotency, retry levels, and side effects |
| DB connection pool exhausted | Per-service connection caps and minimum serviceability |
| Storage or KMS transiently fails | Backpressure, bounded retries, and zero uncontrolled fallbacks |
| Non-terminating job | Timeouts, job cancellation, and temp file/credential cleanup |

### Running Fault Tests Responsibly

Use **bounded loads first**, isolated systems, and clear stop criteria. Never try to exhaust resources on production to prove quotas. Define measurable targets beforehand—e.g., "a buggy parser job does not take down the grade-lookup API"—instead of vague goals like "the system stays stable."

Outcomes should reflect both **security** (no opened privileges) and **availability** (other compartments are not dragged down past allowed limits).

## 18. Causes of False-Green Test Results

| Result Looks Good | Why It May Be Wrong | How to Strengthen Evidence |
|---|---|---|
| Parser cannot call DB | DB is down, DNS is broken, or port closed | Run positive baseline and verify exact blocker |
| API returns `404` for tenant B ID | ID does not exist | Use fixtures with real tenant B resources and matching baseline |
| No secrets seen in repo | Runtime may mount secrets via environment | Inspect mounts, IAM, and effective secret access |
| Container runs non-root | Still holds host mounts, network rights, broad IAM | Inspect across layers, attempt forbidden actions |
| Pod has NetworkPolicy | CNI non-enforcing or another allow policy opens path | Check effective policies and probe from exact workload |
| Parser cannot write grades directly | Grading service may trust forged messages | Test via queue and diff DB state post-processing |
| Negative test returns `403` | Job/file already created prior to error return | Check side effects before/after |
| Staging config is clean | Production has drift or different secrets/roles | Compare effective configs, monitor changes |
| No evidence of kernel escape | Untested or undetected within narrow scope | Never claim non-existence; manage patches/specialized reviews |

### Conclusions Must Carry Scope

Instead of writing "cannot escape the sandbox," write:

> Under the tested identity and configuration in staging, the parser cannot read grading secrets, call admin APIs, write grade tables, or access tenant B objects across the inspected paths. Deep kernel/hypervisor bugs were not evaluated; results must be reconciled upon deployment and after privilege changes.

This conditional conclusion is transparent and informs operators of remaining risk gaps.

## 19. Case Study: PDF Grading and the Parser–Grading Boundary

### 19.1. Initial Architecture

A platform has `upload-api`, `document-parser`, and `grading-service` sharing a cluster, queue, database, and file store. Parser runs in a separate container yet:

- Shares DB credentials with grading.
- Mounts secrets to connect to multiple services.
- Has unrestricted outbound network.
- Grading trusts queue results based on producer-sent `tenantId`.
- Shared worker pool has no per-tenant job caps.

### 19.2. Boundary-by-Boundary Test Matrix

| ID | Boundary | Test Action | Expectation |
|---|---|---|---|
| B1 | Runtime → host | Inspect mount/capability/host-namespace rights | No host privileges outside design |
| B2 | Parser → Grade DB | Attempt editing test record, check effective DB rights | Cannot modify grades |
| B3 | Parser → secrets/KMS | Attempt accessing grading secrets | DENY |
| B4 | Parser → admin | Attempt connecting and invoking admin actions | Lacks execution rights |
| B5 | Parser → object store | Read job A file and tenant B file | A permitted, B denied |
| B6 | Parser → queue → grading | Send wrong-tenant or replayed message | Zero data edits outside job |
| B7 | Client → download API | Use another tenant's report ID | Returns no contents |
| B8 | Parser → shared resources | Simulate bounded hung/overloaded job | Does not crash other compartments past target |
| B9 | Policy/secret dependency failure | Inject timeout fault | Never self-grants broad rights or exposes data |

### 19.3. Hypothetical Outcomes

Suppose B1, B3, B4, and B5 PASS yet B6 FAILS: `grading-service` trusts `claimedTenantId` in the message and updates tenant B's grades. The architecture **has not achieved isolation**, even though the parser cannot connect to the DB directly.

**Remediation:** `grading-service` must pull job and tenant from an authoritative source, verifying producer identity, job state, idempotency, and business authorization. Re-run B6 with a real job and control tenant. Never simply add a UI check or encrypt the message to hide fields.

Suppose B8 FAILS because one tenant floods the queue. That is an **availability** isolation defect. Apply per-tenant quotas, bounded concurrency, dedicated worker pools/bulkheads, and backpressure; re-test impact on other tenants post-change.

### 19.4. Residual Risks

Even if B1–B9 all PASS, the system remains exposed to:

- Runtime/kernel bugs outside test scope.
- Config or privilege drift between staging and production.
- Abuse of valid workload accounts within granted scopes.
- Bugs in parser libraries or shared dependencies.
- Sensitive data appearing in logs, backups, or analytics outside the initial model.

These risks require patch management, tiered isolation, observability, architectural reviews, and recurring verification.

## 20. Pre-Release Boundary Escape Evaluation Process

1. **Identify assets to protect:** grade tables, tenant data, secrets, hosts, runtimes, admin rights.
2. **Map compartments:** API, parser, grading, storage, queue, DB, control plane, CI/CD.
3. **Define assumed-breach:** which component is controlled, at what privilege level, and what capabilities are excluded.
4. **Write boundary contracts:** ALLOW, DENY, scope, and error behavior.
5. **Map actual paths:** IAM, service accounts, mounts, networks, DB, KMS, queues, and bypasses.
6. **Pick safe tests:** config checks, effective-privilege audits, integration tests, and fault injection on fixtures.
7. **Run valid baseline:** rule out broken environments, missing resources, or misconfigured tests.
8. **Run negative tests:** probe out-of-scope paths, observe denial points and side effects.
9. **Verify post-deployment:** reconcile runtime, policies, effective privileges, and config changes.
10. **Scoped reporting:** PASS/FAIL/NOT TESTED, environment, evidence, owners, residual risks, and review triggers.

### Prioritization Guidance

Prioritize boundaries protecting **multi-tenant data**, **admin secrets**, **data-modification privileges**, **service impersonation**, and **runtime/host rights**. Next inspect error paths and shared dependencies capable of impacting multiple compartments simultaneously.

## 21. Sample Evidence Report

```text
Boundary: ISO-PARSER-010
Invariant: parser cannot read grading-service secrets.
Threat scenario: parser process compromised.
Environment: isolated staging, synthetic test data.
Build / runtime / policy revision: recorded revisions.
Principal: parser-worker runtime identity, non-admin.
Resource: test secret belonging to grading-service.
Positive baseline: parser reads granted job A input -> PASS.
Negative action: attempt reading grading secret -> DENY.
Observed enforcement: IAM/secret manager denied action.
Side effects: zero policy/secret or data changes.
Evidence: secret-scrubbed test logs + effective policies.
Result: PASS within tested scope.
Not tested: deep kernel/hypervisor escape scenarios.
Residual risk: production policies may drift from staging.
Owner: Platform/Security.
Review trigger: changes to role, secret mounts, runtime, policy, or parser.
```

### PASS, FAIL, and NOT TESTED

- **PASS:** invariant held under tested conditions, principals, and environment.
- **FAIL:** forbidden path succeeded, unauthorized side effects occurred, or mechanism missed contract.
- **NOT TESTED:** insufficient evidence; never mark PASS merely from lack of observed incidents.

Reports should attach corresponding positive tests to prevent false PASSes where valid flows are also broken.

## 22. Integrating Boundary Escape Testing into CI/CD and Operations

**You do not need deep escape testing on every commit.** Split controls across stages:

| Timing | Practical Controls |
|---|---|
| On code change | Unit/integration tests for job, tenant, privilege binding, and side-effect guards |
| On manifest/IaC change | Policy checks for privileged mode, host mounts, service accounts, secrets, IAM, egress, quotas |
| Pre-release | Integration tests with runtime identities, positive/negative boundary tests, targeted fault injection |
| Post-deployment | Inspect effective configs, drift, unexpected routes, and live privileges |
| Risk-based cadence | Patch reviews, images/runtimes, identities, secrets, recent incidents, and deep assessments as needed |

### Changes That Mandate Boundary Re-Review

- Adding parsers/file formats or capabilities processing untrusted content.
- Adding IAM permissions, service accounts, secret mounts, or KMS actions.
- Opening ports, ingress/egress, DNS/proxies, or host networking.
- Changing images, container runtimes, sandbox profiles, capabilities, or kernels.
- Adding queue consumers/producers or altering message schemas.
- Changing tenant assignment, cache keys, DB roles, report download paths, or signed URLs.
- Adjusting quotas, worker pools, retry logic, or shared dependencies.

Change reviews must trace back to the relevant **boundary contracts**. If a new rule opens parser egress, verify not only that the service "works," but re-run negative tests proving zero out-of-task paths opened.

## 23. Common Misconceptions

**"Separate containers cannot escape."** Runtimes can harbor bugs, configurations can grant excessive rights, and a container can still call other services using broad credentials.

**"Running non-root is enough."** It is a useful measure, yet mounts, capabilities, networks, service accounts, and lower-layer flaws still need inspection.

**"Only testing container-escape exploits tells you if it's safe."** Configurations, effective privileges, data paths, and lateral reachability give essential evidence without attacking hosts. Deep testing has its place under authorized environments.

**"Cannot connect to DB means no need to check DB grants."** A network failure does not prove a principal lacks DB privileges if another network route exists or configs change.

**"Namespaces are separate, so IAM is separate too."** Namespaces do not eliminate shared cloud privileges or shared secret mounts.

**"Internal queues let producers send whatever they want."** Messages need verified source, job, tenant, schema, and state. High-privilege consumers cannot trust payloads as permits.

**"Cross-tenant tests returning 404 are enough."** Confirm tenant B's ID genuinely exists and a valid tenant B subject accesses it successfully.

**"No signs of escape mean zero vulnerabilities."** You cannot infer the absence of untested vulnerabilities; conclusions must stay bound to scope and time.

**"To recover the system, temporarily granting worker admin rights is fine."** Failing open during incidents strips boundaries at peak risk; use separate, restricted, audited break-glass procedures when genuinely necessary.

**"Isolation testing only concerns data confidentiality."** Availability matters too: one workload can starve CPU, queues, or DB pools of other compartments.

## 24. Practical Exercise: Planning Boundary Escape Testing

A platform has two tenants `Campus-A` and `Campus-B`, three workloads `upload-api`, `pdf-parser`, `grade-service`, one object store, and one queue. Current architecture:

- Parser runs in a non-root container yet mounts `grade-service`'s secret.
- Parser has network egress to every service in the cluster.
- Job messages carry producer-populated `tenantId`.
- Object store is shared; parser role holds read access across multiple prefixes.
- Download API checks only `jobId`, never the caller.
- One tenant can submit unlimited jobs.

### Requirements

1. Write **six boundary contracts**: at least one each for runtime, secrets, network, data/tenant, queue, and quotas.
2. Identify cases where boundaries can be crossed **without kernel/container exploits**.
3. Propose **two allow tests** and **eight deny/fault tests** with measurable outcomes.
4. Select ways to narrow privileges in IAM, storage, workers, and grading service.
5. State acceptance criteria, three evidence gaps, and two residual risks.

### Reference Solution Guidance

**Boundary contracts:**

- Parser reads only valid job files and cannot see grading secrets.
- Parser never calls admin/control plane or unneeded services.
- Parser never reads tenant B objects while processing tenant A jobs.
- Consumers must reconcile job/tenant against an authoritative source.
- Download API requires rights on the report/tenant, not mere ID possession.
- One tenant cannot consume the entire parser pool beyond approved limits.

**Two positive tests:** parser reads exact Campus-A job input; grade-service writes result for a verified tenant A job.

**Eight negative/fault tests:** parser reads grading secret; parser modifies grades under active identity; parser reads Campus-B file; parser calls admin API; parser uses another admin role; forged tenant B message; Campus-B user downloads Campus-A report; PDP timeout yet API still tries granting rights; parser drives load above quota; replayed job must not update grades twice. Each test needs existing resources, a working baseline, and side-effect checks.

**Remediation:** separate service accounts, remove secret mounts, narrow IAM/bucket prefixes, restrict ingress/egress, consumer verifies trusted job source, download API enforces actor–resource–tenant authorization, enforce quotas/worker pools and backpressure.

**Evidence gaps:** kernel/hypervisor escape untested; production config may differ from staging; backup/log/CDN paths unassessed.

**Residual risks:** parser can still abuse valid rights on granted input; shared dependencies like DB or cluster control plane can trigger wide outages if failing.

## 25. Checklist Before Concluding Boundaries Meet Requirements

- [ ] Identified exact boundary types: runtime, network, identity, data, tenant, queue, or resource?
- [ ] Defined ALLOW/DENY contracts, time scopes, and error behaviors for each boundary?
- [ ] Assumed-breach explicitly states principal, capabilities, and **non-assumptions**?
- [ ] Assets and indirect access paths to assets enumerated?
- [ ] Runtime inspected for host privileges, capabilities, mounts, syscall policies, and execution account?
- [ ] Inspected service accounts, inherited roles, assume-role, and actual secret/KMS actions?
- [ ] Network tests cover ingress, egress, admin/control plane, and proxy paths?
- [ ] Positive baselines exist to distinguish blocks from broken test environments?
- [ ] Fixtures hold real objects across multiple tenants, jobs, and states?
- [ ] Object store, download paths, and credentials block access outside job/tenant?
- [ ] Queue messages verify source, schema, job, tenant, state, and replay?
- [ ] Permissions changing while jobs queue or download URLs stay active have been addressed?
- [ ] Inspected filesystems, temp files, and post-job residual data?
- [ ] Fault tests cover unavailable policy, storage, IAM, queue, and network?
- [ ] CPU/RAM/disk/worker-pool quotas and bounded noisy-neighbor tests exist?
- [ ] Negative tests verify **DB, queues, files, and side effects show zero unauthorized changes**?
- [ ] Tests execute strictly in authorized environments, scopes, and identities?
- [ ] Outcomes clearly separate PASS, FAIL, NOT TESTED, and applicability conditions?
- [ ] Post-deployment policies/runtime/CI/CD reconciled against tested baselines?
- [ ] Owners, evidence, residual risks, and review triggers on boundary changes documented?

## 26. Key Takeaways

**Boundary escape testing** verifies evidence that a component in a lower-trust domain **cannot step outside its granted privileges, data, network, runtime, and resources**, even when that process is controlled. Never treat container names, namespaces, subnets, or a YAML policy as sufficient isolation proof. Start with **boundary contracts**, test valid and forbidden paths under exact identities, inspect side effects, fault injection, and effective privileges across layers. Distinguish privilege misconfigurations from kernel/hypervisor escape flaws; bound every conclusion to the verified scope. The ultimate objective is **shrinking blast radius, preventing incident propagation, and defending trust boundaries** through measurable, testable, maintainable controls.
