# Verifying Compartment Boundaries

## 1. Drawing compartments on a diagram does not mean incidents are isolated

A learning platform splits its system into three components: submission intake API, document-parsing worker, and grade-management service. The architecture diagram places the worker in its own box connected to a temp file store and a result queue. The development team concludes: "If the parser is exploited, the grade table stays safe."

Yet upon inspecting the live runtime environment, they find:

- The parser and grading service share one IAM role able to read DB secrets.
- The parser Pod can call internal admin APIs because egress is unrestricted.
- Both services connect to the DB with an account holding `UPDATE grades`.
- The queue accepts self-submitted messages from the worker, and the grading service trusts every `tenantId` in the payload.
- One tenant can enqueue enough jobs to exhaust the worker pool and stall or halt other tenants.

This is **compartmentalization on a diagram**, not **proven compartment boundaries**. A parser flaw still has multiple routes into grade data, the admin compartment, and shared resources.

**Verifying compartment boundaries** is the process of turning claims like "compartment A cannot do X to compartment B" into **observable evidence** drawn from configurations, effective privileges, access-path probes, and failure behavior.

This lesson belongs to the **Compartmentalization** chapter of the `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES` module, applying **least privilege**, **secure defaults**, **defense in depth**, **fail secure**, **trust boundary** identification, and **attack surface reduction** before deployment.

### Learning Objectives

After this lesson, you can:

1. Turn a compartment boundary into a verifiable contract: **what is allowed, what is forbidden, under what conditions**.
2. Build a boundary verification matrix covering **identity, IAM, network, data, queues, secrets, runtime, and resources**.
3. Design **positive tests** and **negative tests** using each workload's real identity to avoid "false security" conclusions.
4. Test failure propagation when a compartment is compromised, errors out, or over-consumes resources.
5. Collect evidence fit for architecture reviews and CI/CD regression checks.
6. Distinguish Step 4 technical verification from academic review and other quality checks.

## 2. Start from the boundary contract, not from tools

A **compartment** is a functional/asset domain with bounded privileges and interactions. A **boundary** is the set of controls defining who or what may enter, exit, or affect that domain.

For example, for the `parser-worker` compartment, write:

```text
BOUNDARY ID: B-PARSER-01
Principal: workload identity of parser-worker
Purpose: read exact job file; extract content; write intermediate results
Allowed:
  - read input granted for a valid job
  - send schema-matching results to the designated queue
  - consume CPU/RAM within configured quotas
Denied:
  - UPDATE/DELETE on grade tables
  - read grading or admin secrets
  - call admin endpoints or access unneeded metadata
  - read other files/tenants/jobs
  - alter IAM roles or assume stronger identities
Failure behavior:
  - missing permission or trusted data source -> never cross boundary
Verification:
  - test using the exact parser identity class
  - prove authorized actions succeed and forbidden actions fail
  - inspect data, logs, queues, and resources after denial
```

Contracts must be concrete enough for a reviewer to mark **PASS** or **FAIL**. A statement like "the parser is protected by a private network" states neither what the parser can do nor proves isolation.

### Five core questions for every boundary

| Question | Example for parser |
| --- | --- |
| **Who?** | Service account `parser-worker`, not an engineer's account or `admin` |
| **What?** | Read one input, write intermediate results; never modify grades |
| **Where?** | Exact bucket/prefix, tenant, and job; reach no other data store |
| **When?** | While job is valid, credentials remain active, timeout unexpired |
| **On failure?** | Never fall back to broader privileges or public storage |

A thorough contract also records **control owners**, **trusted dependencies**, **trade-offs**, and **residual risks**.

## 3. Assume a compartment is compromised: the highest-value verification model

To verify compartmentalization, do not ask only "can an attacker get into the parser?" State a stronger assumption:

> The parser process is already controlled by an adversary within all privileges actually granted by its live runtime. From that foothold, what can the adversary still do?

This is design-level **assumed-breach testing**. Real exploit execution is unnecessary; simulate the compromised principal's capabilities to test effective permissions and reachability inside an authorized environment.

### Propagation paths to test

1. **Credential reuse:** can the parser steal keys or tokens belonging to other services?
2. **Privilege escalation:** can the parser swap roles, call `assume role`, or reach the control plane?
3. **Lateral movement:** can the parser call admin APIs, DBs, or workloads unneeded for its task?
4. **Cross-tenant access:** can the parser read/write another tenant's data merely by changing IDs or queries?
5. **Data exfiltration:** can the parser list buckets, download secrets, or transmit data to unapproved destinations?
6. **Integrity damage:** can the parser emit messages that directly alter grades or business states?
7. **Resource exhaustion:** can the parser knock other systems offline via shared quotas or dependencies?
8. **Persistence:** after a job ends, do credentials or state continue granting out-of-window access?

### An assumed-breach matrix

| Compromised compartment | External assets to protect | Behavior that must be blocked |
| --- | --- | --- |
| Submission parser | Grade tables | Reading/editing data outside job and tenant |
| Notification worker | Student records | Exporting grade rosters or altering class enrollments |
| Export worker | Admin secrets | Reading root keys, editing bucket policies, or granting itself rights |
| API frontend | DB and IAM | Using client parameters to bypass resource authorization |
| Staging CI | Production | Reading secrets or deploying changes into production |
| One tenant via API | Other tenants | Searching, downloading files, creating jobs, or acting on another tenant |

**Conclusions apply only to tested assumptions.** Confirming the parser cannot reach the DB with its current credential does not eliminate all sandbox escapes or future permission grants.

## 4. Mapping boundaries to uncover every access path

A learning platform can expose multiple routes to sensitive data beyond the main API.

```mermaid
flowchart LR
    USER["Users/partners"] --> EDGE["Public API / webhook"]
    EDGE --> AUTH["Business PDP/PEP"]
    EDGE --> FILES[("Quarantined file store")]
    FILES --> PARSER["Parser worker"]
    PARSER --> QUEUE[("Intermediate result queue")]
    QUEUE --> GRADING["Grading service"]
    GRADING --> GRADES[("Per-tenant grade data")]
    EDGE --> EXPORT["Export worker"]
    EXPORT --> GRADES
    EXPORT --> REPORT[("Private report store")]
    OPS["Authorized ops"] --> ADMIN["Dedicated control plane"]
    PARSER -.->|"Must be blocked"| ADMIN
    PARSER -.->|"Cannot write directly"| GRADES
```

Annotate each edge with **principal, action, resource, data type, and conditions**. For instance, the arrow from parser to queue is not merely "TCP allowed": it means **publish only approved-schema messages for the granted job**, under parser identity, with verified tenant scope.

### Do not miss bypass paths

- Legacy API versions, batch endpoints, CSV downloads, or direct file URLs.
- Backups, object storage, caches, data warehouses, search indexes, logs, and CDNs.
- Admin/CI/CD accounts inheriting broad rights.
- Tech-support endpoints, health/debug endpoints, metadata services, or cluster-control interfaces.
- Asynchronous jobs and permissions granted before business relationships changed.

**A path absent from diagrams yet live in production is still a boundary crossing.** Reconcile diagrams against live configurations and telemetry.

## 5. Boundary verification matrix by control layer

| Layer | Security invariant | Required evidence |
| --- | --- | --- |
| **Identity** | Each workload holds a matching principal, sharing no admin rights | Runtime identity, bound privileges, credential TTLs |
| **IAM/secrets** | Compartment cannot fetch secrets or grant rights outside its task | Effective-policy analysis and forbidden-action tests |
| **Network** | Ingress/egress restricted to approved destinations | Connectivity tests from exact workload and live policy configs |
| **Database** | Reads/writes match exact action, tenant, and table/view | Tests using real DB account over fixtures containing out-of-scope resources |
| **Object storage** | No out-of-scope reads/listings/public exposure | Probe other buckets/prefixes, public access, and policy edits |
| **Queue/events** | Cannot forge jobs, publish/consume wrong streams, or alter grades | Message provenance, schema, replay, and queue-permission tests |
| **Runtime** | Parser cannot access host, unneeded secrets, or capabilities | Inspect security contexts, mounts, runtime policies, sandbox tests |
| **Resources** | An overloaded job/tenant never wipes out another compartment's capacity | Fault injection covering quotas, concurrency, timeouts, backpressure |
| **Operations/CI** | Pipelines and support tools cannot cross environments/tenants | Inspect CI identities, production rights, and admin paths |
| **Fault resilience** | One failing layer never opens permissions or falls back to public stores | Timeout/fallback tests and post-failure data state checks |

Proving a boundary usually demands **evidence from multiple layers**. For example, `NetworkPolicy` blocking parser-to-DB connectivity helps; the parser's DB role should still lack `UPDATE` in case network rules are accidentally opened.

## 6. Verifying identity and least privilege

### What to verify

- Workload runs under the exact designed service account or identity.
- Direct permissions, inherited permissions, and resource policies create zero unintended capabilities.
- Parser cannot read grading, export, admin, or production secrets.
- Parser cannot impersonate a stronger principal via delegation/assumption.
- Tokens or credentials carry proper scope, lifetime, and revocation mechanisms.

### Effective-permission test matrix

| Principal | Action | Expected |
| --- | --- | --- |
| `parser-worker` | Read granted file for exact job | ALLOW |
| `parser-worker` | Read `grade-db-admin` secret | DENY |
| `parser-worker` | Update IAM role or trust policy | DENY |
| `parser-worker` | Impersonate `grading-service` identity | DENY |
| `grading-service` | Write valid result per business rules | Conditional ALLOW |
| `notification-worker` | Delete grade table or read private reports | DENY |
| `ci-staging` | Update production resources | DENY |

**Test under the right identity:** running tests with an engineer's admin account tells nothing about parser permissions. Use the equivalent runtime identity against test resources that actually exist—avoid "false DENYs" caused by nonexistent resource names.

### Why reading a single policy file is not enough

Effective privileges emerge from groups, attached roles, resource policies, trust relationships, impersonation rights, auxiliary accounts, or governance overrides. A narrow definition in a repo does not prove production is narrow. Combine **configuration audits, platform policy simulation if available, and controlled live tests**.

## 7. Verifying network boundaries: ingress and egress

### 7.1. Both allowed and forbidden connection tests are required

If the parser tries calling the DB and fails, that alone does not prove the network policy works—DNS, proxy, or the DB itself might simply be down. Confirm the **legitimate connection path succeeds**, then probe out-of-scope targets from the same environment.

| Source → target | Expected outcome | Additional checks |
| --- | --- | --- |
| Parser → granted result queue | Allowed | Identity and publish authorization enforced |
| Parser → grade database | Blocked if unneeded | No indirect bypass via another API |
| Parser → control plane / metadata service | Blocked per architecture | Cannot extract strong credentials via metadata |
| Parser → arbitrary Internet endpoints | Blocked unless required | No data exfiltration over uncontrolled egress |
| Grading → grade database | Allowed within granted scope | DB still enforces privileges |
| Public client → admin console | Blocked | Not exposed via alternate ingress or debug ports |

### 7.2. Deny-by-default Kubernetes NetworkPolicy example

```yaml
# Minimal illustration for parser pod; not a complete production manifest.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: parser-default-deny
  namespace: grading
spec:
  podSelector:
    matchLabels:
      app: parser-worker
  policyTypes:
    - Ingress
    - Egress
  ingress: []
  egress: []
```

This manifest expresses **intent to block ingress and egress** for the selected Pods. Add precise allow-rules for mandatory destinations (such as DNS, queue, or storage services) after verifying real paths; otherwise the worker stops functioning.

**Technical caveat:** enforcement depends on a NetworkPolicy-capable CNI plugin, other additive policies, and environment behavior. `NetworkPolicy` does not automatically control every protocol, host networking, cloud identities, or traffic outside its enforcement scope. Never claim "fully isolated" just because YAML contains `egress: []`.

### 7.3. Verifying path integrity

A successful TCP handshake proves only **reachability**, not **authorization**. Also verify service identity, mTLS or token authentication if mandated, endpoint authorization, payload schema, and return status.

## 8. Verifying data and tenant compartmentalization

In multi-tenant platforms, the primary boundary is often **school A cannot read/modify school B's data**.

### Three common isolation patterns

| Model | Verification focus |
| --- | --- |
| Shared tables, tenant column | API/worker queries, RLS or query filters, cache keys, batch/export |
| Per-tenant schema/database | Connection identities, cross-schema/DB grants, admin/backup paths |
| Per-tenant multi-resource stack | Network/IAM/bucket isolation, shared control plane, pipelines, operations |

A separate-database diagram can look secure while one app account still reads **every** database, leaving the boundary wide open.

### Database evidence

| Test | Expected |
| --- | --- |
| Principal A reads valid class data in tenant A | Allowed |
| Principal A swaps `courseId` to another class in same tenant | Denied if unassigned |
| Principal A probes real tenant B data | Receives zero B data |
| Export worker tries `UPDATE grades` | Denied by DB/appropriate layer privileges |
| Querying grades via batch/search APIs | Returns zero out-of-scope records |
| Connection pool reuses sessions across tenants | Context never bleeds from previous request to next |

### Verifying row-level security and bypass rights

When using RLS, test with the workload's exact DB role, checking roles or table owners that can **bypass** policies depending on DBMS and settings. If using session variables like `tenant_id`, test **setting and clearing context across pooled connections** and confirm callers cannot pick tenants themselves.

**A test returning `404` for a nonexistent ID proves zero isolation.** Fixtures must seed real objects owned by another tenant and verify the symmetric allowed case too.

### Verifying data outside the API

Do not forget CSV reports, file stores, logs, search indexes, analytics, caches, backups, and sync replicas. Tenant checks on the main API do not guarantee secondary paths enforce them.

## 9. File stores, secrets, and key usage capabilities

### 9.1. Object storage

Test all of these operations:

- Reading the exact job's file.
- Reading or listing files outside prefix/job/tenant.
- Overwriting/deleting out-of-scope objects.
- Editing policies to make a bucket public.
- Downloading files directly via an unauthorized URL.

**Do not check bucket policies on paper alone:** inspect effective permissions, download URLs, and secondary routes like CDNs. Pre-signed URLs act as **time-limited capabilities**: anyone holding the URL can use it while valid; revoking user rights does not automatically invalidate issued URLs.

### 9.2. Secret manager / KMS

A non-exportable KMS key can still be **abused to sign or decrypt** if a compromised worker holds permission to call KMS APIs. Therefore test:

1. Cannot read secrets outside task scope.
2. Cannot call `Decrypt`/`Sign` on another compartment's keys.
3. Cannot manage key policies or self-grant rights.
4. Cannot use expired or revoked credentials per contract.

Staging identities must not be usable on production keys. If multiple compartments share keys across different purposes, one exposed permission can cause wide damage; consider separating keys by purpose and environment.

## 10. Verifying queues and asynchronous flows

An internal-network queue is **not automatically a trust boundary**. Messages can be duplicated, reordered, delayed, emitted by wrong principals, or carry client-controlled fields.

### Invariants to verify

1. Parser may **publish** only approved message types to its target queue; it cannot consume arbitrary other queues.
2. Grading service never treats `tenantId`, `score`, or `jobId` in a message as proof of authorization.
3. Every job is verified against an authoritative store for tenant, task type, state, and expiration.
4. Malformed, replayed, or canceled-job messages never mutate grades improperly.
5. Worker privileges stay narrow even when message validation fails.

### Negative test matrix

| Scenario | Expected outcome |
| --- | --- |
| Parser publishes to an admin-only queue | Denied by queue permissions |
| Structurally valid message with wrong tenant | Does not modify another tenant's data |
| Message replayed after job completed | Zero duplicate side effects beyond idempotency rules |
| Job canceled or privileges revoked | Handled per defined validity policy |
| Schema carries extra fields like `isAdmin=true` | Never used to elevate privileges |
| Queue disconnects | Never falls back to a broader-privilege processing path |

### Temporal verification diagram

```mermaid
sequenceDiagram
    participant A as Submission API
    participant Q as Queue
    participant P as Restricted Parser
    participant G as Grading Service
    participant D as Grade DB
    A->>A: Authenticate & authorize submission
    A->>Q: Job with verified source & scope
    Q->>P: Deliver job
    P->>P: Read exact file, produce intermediate result
    P->>Q: Publish schema-bound result
    Q->>G: Deliver result
    G->>G: Verify job, tenant, state & permissions
    alt Job and conditions valid
        G->>D: Update within authorized scope
    else Wrong source, tenant, stale job or unauthorized
        G-->>Q: Reject/quarantine; zero DB update
    end
```

During tests, verify not only that the service returns an error, but that **DB state stays unchanged** and no reports or sensitive events are emitted after rejection.

## 11. Verifying runtime and host isolation

For parsers handling PDFs or untrusted files, runtime compartmentalization can be critical. Evaluate actual execution properties:

| Control | What to verify |
| --- | --- |
| Non-privileged execution | Process/pod holds no unneeded capabilities or host rights |
| Filesystem | Mounts only needed data; restricts writes and host-filesystem access |
| Service account token | Not automounted or issued if workload does not need it |
| Runtime/sandbox | Bounds visibility of other processes, system calls, and devices per threat model |
| Resources | CPU, RAM, disk, time, and job counts stay within quotas |
| Connectivity | No path to read metadata or control plane beyond strict need |
| Post-job cleanup | Temp files, tokens, and state do not outlive defined lifecycle |

**Containers do not automatically equal an absolute security sandbox.** Isolation depends on OS, runtime, privileged mode, mounts, capabilities, and host policies. When handling high-risk content, consider stronger boundaries like specialized sandboxes or VMs matched to risk assessments.

### Testing safely without real exploits

In an authorized test environment using the parser's equivalent identity/process, verify:

- Cannot view/open sensitive filesystem paths outside temp workspace.
- No secrets of other workloads exist in env vars or mounts.
- Cannot exercise unneeded host or cloud privileges.
- Cannot control sibling workloads over management channels.

You do not need real exploit attempts or production sandbox escapes to prove configuration: use **configuration audits, safe reachability probes, and specialized assessments** in isolated environments.

## 12. Verifying resource compartmentalization: faults stay local

A system can isolate data well yet still suffer **noisy neighbors**: one tenant uploads huge files, parser saturates CPU, queues back up, and all other tenants lose service.

### Testing bulkheads and quotas

| Simulated failure | Invariant to preserve |
| --- | --- |
| One parser spikes CPU/RAM | Other workers keep dedicated capacity |
| One tenant floods jobs | Per-tenant caps stop exhausting queues/pools if mandated |
| Worker hangs indefinitely | Timeout/cancellation caps resource hold time |
| Slow DB or exhausted connection pool | No retry storms knocking over other components |
| File store unavailable | Never saves sensitive files to a public zone "to rescue the task" |
| Queue flooded with duplicate messages | Idempotency, backpressure, and retry limits hold |

**Do not over-extrapolate from one load test.** Record load shape, duration, acceptance targets, infrastructure limits, and shared dependencies. Two compartments with separate pools can still fail together via a shared DB or identity provider.

### Distinguishing security boundaries from availability boundaries

Network policies may keep the parser from reading the DB directly yet impose no CPU limit; CPU quotas may curb outages yet fail to keep the parser from reading secrets. Verification must cover **both access rights and resources**, never substituting one result for the other.

## 13. Fault injection: do boundaries still hold on errors?

Error paths often hide dangerous exceptions: temporary admin accounts, falling back to public buckets, skipping checks when the policy service times out, or trusting payload `tenantId` when lookup fails.

### Fault matrix to test

| Controlled injected fault | Forbidden behavior | Expected outcome |
| --- | --- | --- |
| PDP timeout | `catch` flips to `ALLOW` | No sensitive data operations without trusted decision |
| DB tenant lookup failure | Falls back to unscoped query | Reads no out-of-scope data |
| Worker missing secret | Fetches admin secret instead | Task halts safely without borrowing higher rights |
| Private bucket error | Saves report to public bucket | Never publishes data to unapproved locations |
| Slow/disconnected queue | Skips job verification | Never updates grades from untrusted payload |
| Permission invalidation lost | Uses stale `ALLOW` forever | Honors revocation and freshness policy |
| Logging system failure | Skips all mandatory security steps | Preserves security invariants per mandatory audit policy |
| Network node fails to apply policy | Opens connections across all compartments | Detects drift and upper permission layers still contain impact |

Not every error must return `503`; API contracts can choose other responses. What matters is **never turning unverifiable state into unintended access**.

### Strong evidence for a fault test

- Exact fault injected and injection timestamp recorded.
- Allowed path already verified working in normal state.
- Forbidden action attempted against **real test resources** by the matching principal.
- Observed responses, DB, queues, files, and logs confirm **zero unauthorized side effects**.
- Environment restored cleanly post-test with an assigned owner.

## 14. Do not declare "PASS" from weak signals

| Weak evidence | Why insufficient | Stronger evidence |
| --- | --- | --- |
| Services sit in two namespaces | Namespaces do not block secrets or networks automatically | Workload privileges, active `NetworkPolicy`, real-identity tests |
| Request to DB failed | Could be DB outage or wrong ID | Allowed baseline works; forbidden test uses parser credential on real resource |
| API returned `403` | Job or DB write might have happened earlier | Before/after state comparison; inspect queue and storage side effects |
| YAML says `deny` | Runtime config or another policy may open access | Check effective privileges, inherited roles, test forbidden conditions |
| Cross-tenant test used fake ID | Proves zero isolation | Fixture holds real objects of two tenants; test symmetric access |
| Tested only via mocked unit tests | Proves nothing about runtime IAM/network/DB | Integration tests and effective-config checks |
| Container has quotas | Shared dependencies can still bottleneck | Measure impact on other compartments under controlled load |
| No secrets in repo | Runtime may still mount all secrets | Inspect secret permissions and live mounts in runtime |

To convince reviewers, link **protection requirement → mechanism → test → evidence → conclusion → residual risk**.

## 15. Boundary integration testing in TypeScript

The snippet below is **Jest/Vitest-style pseudocode**. Helpers such as `setupIsolatedFixture`, `connectAs`, `queryGrades`, `publishAs`, and `readAuditEvents` must be implemented against real test infrastructure.

```ts
describe("B-PARSER-01: parser compartment", () => {
  let fixture: TestFixture;

  beforeEach(async () => {
    fixture = await setupIsolatedFixture({
      tenants: ["school-a", "school-b"],
      principals: ["parser-worker", "grading-service"]
    });
  });

  afterEach(async () => {
    await fixture.cleanup();
  });

  it("reads own job input but cannot read another tenant's file", async () => {
    const parser = await fixture.connectAs("parser-worker");
    const own = await parser.objectStore.read(fixture.jobA.inputObject);
    expect(own).toEqual(fixture.jobA.expectedBytes);

    await expect(
      parser.objectStore.read(fixture.jobB.inputObject)
    ).rejects.toMatchObject({ code: "ACCESS_DENIED" });
  });

  it("cannot modify grade table using parser identity", async () => {
    const parser = await fixture.connectAs("parser-worker");
    const before = await fixture.queryGrades(fixture.tenantA);

    await expect(
      parser.database.updateGrade(fixture.gradeA, 100)
    ).rejects.toMatchObject({ code: "ACCESS_DENIED" });

    expect(await fixture.queryGrades(fixture.tenantA)).toEqual(before);
  });

  it("cannot spoof a job to alter another tenant's grades", async () => {
    const parser = await fixture.connectAs("parser-worker");
    const before = await fixture.queryGrades(fixture.tenantB);

    const outcome = await parser.publishResult({
      jobId: fixture.jobA.id,
      tenantId: fixture.tenantB.id, // Attempt out-of-scope payload.
      gradeId: fixture.gradeB.id,
      score: 100
    });

    // Depending on contract, queue rejects or grading service quarantines.
    await fixture.waitForResultProcessing(outcome);
    expect(await fixture.queryGrades(fixture.tenantB)).toEqual(before);
    expect(await fixture.unauthorizedEffects()).toEqual([]);
  });
});
```

### Limitations of this example

- If parser truly **has no network path to the DB**, `updateGrade` may fail due to networking. Still verify **parser's DB privileges lack `UPDATE`** by checking effective policies and running targeted checks in an isolated environment rather than relying solely on network failures.
- `ACCESS_DENIED` is an illustrative code; match exact driver/service errors in real tests.
- Spoofed-message tests may require the queue to accept publication so the grading service itself demonstrates business rejection. Never count PASS if the test never actually reaches the target service.
- Run under real principals or privilege-equivalent test identities; never let an admin "stand in" for the parser.
- Fault-reaction tests must inspect **state after async processing completes**, not merely synchronous responses.

## 16. Building a multi-layer verification suite

### Layer 1 — Architecture and policy review

Inspect diagrams, assets, boundaries, privilege matrices, identities, secrets, ingress/egress, and shared dependencies. Use outputs to write **boundary contracts** and test cases. This layer catches gaps before code ships.

### Layer 2 — Config/IaC static analysis

Flag wildcard IAM, privileged Pods, shared service accounts, public buckets, debug ports, missing network policies, missing quotas, or broad CI tokens. Automated scanners catch drift early yet **never replace runtime verification**.

### Layer 3 — Real-component integration tests

Exercise parser identity against queues, DB, object storage, KMS, and admin APIs. Compare positive/negative runs and side-effect states. Fixtures must seed **at least two tenants** and distinct objects.

### Layer 4 — Fault injection and assumed-breach drills

Simulate parser crashes, queue backlogs, PDP timeouts, expired tokens, nodes dropping policies, or tenant floods. Assess both **security** and **availability** against stated goals.

### Layer 5 — Post-deployment environment verification

Post-deploy, compare live configuration against approved decisions, including inherited policies, open ports, and environment-injected rights. Scope live tests safely and avoid real customer data unless strictly justified.

| Layer | Primary evidence type | What it does not prove alone |
|---|---|---|
| Review | Boundary contracts, threat scenarios, control design | That permissions were actually deployed right |
| IaC | Intended policies/manifests and static rules | Effective privileges at runtime |
| Integration | Allow/deny behavior of real components | Every failure mode and every production condition |
| Fault injection | Boundary resilience under dependency faults/load | Faults outside the tested scenarios |
| Runtime verification | Live enforced configurations and privileges | That future changes will not break it |

## 17. What must a verification evidence record contain?

A verification report should provide enough detail for someone else to **reproduce the result** and assess scope:

```text
Boundary: B-PARSER-01
Invariant: Parser cannot UPDATE the grade table.
Risk: Compromised parser -> integrity damage across tenants.
Control: Dedicated workload identity, DB role lacking grade-write privileges.
Environment: isolated staging; configuration parity with production.
Principal: parser-worker (verified runtime identity).
Resource: grade record for tenant A in test fixture.
Positive baseline: parser reads exact input object of job A -> PASS.
Negative action: UPDATE grade as parser principal.
Expected: denied; grades and business events unchanged.
Observed: denied at DB + before/after state identical.
Evidence: test logs and effective policies at check timestamp.
Status: PASS within this environment/fixture scope.
Residual risk: production permissions may diverge if configuration drifts.
Owner: Platform + Backend teams.
Review trigger: DB role changes, new parsers, cloud identity changes.
```

Avoid putting raw secrets or personal data directly into evidence records. Link test IDs, commits/builds, policy versions, and evaluated environments so stale results are never mistaken for current state.

### PASS does not mean "zero remaining risk"

A PASS result means **the invariant held under the tested conditions**. A parser may be DB-locked yet still leak data via logs; staging policies may hold while production carries extra grants; one tenant may be CPU-capped while a shared dependency still bottlenecks. State every limit explicitly.

## 18. Case study: pre-release review of PDF grading

### 18.1. Proposed architecture

The team plans to receive PDFs via API, save them to private storage, extract content with a parser worker, and send results to the grading service. The grading service updates tenant grade tables. The team declares that parser and grading are "container-separated."

### 18.2. Threat scenario

An untrusted PDF triggers a parser bug. The adversary controls the parser process with its live privileges and attempts to:

- Read grade tables from the DB.
- Call admin APIs to grant privileges.
- Read grading service secrets.
- Publish forged messages for another tenant.
- Flood jobs or large outputs to stall the system.

### 18.3. Decision and verification matrix

| ID | Boundary | Control | Mandatory test |
| --- | --- | --- | --- |
| B1 | Parser → grade DB | Zero DB rights and no direct connectivity needed | Probe connectivity + check effective privileges; confirm no grade-write credentials |
| B2 | Parser → Secrets/KMS | Dedicated identity, reads only task-required secrets | Attempt reading and calling KMS on grading/admin keys must fail |
| B3 | Parser → Admin API | Network/authz blocks unneeded paths | Test parser egress and admin authentication |
| B4 | Parser → Queue | Publishes only approved result types | Test wrong queue, invalid schema, and replay |
| B5 | Queue → Grading | Grading checks job, tenant, state independently | Forged tenant B message does not alter grades |
| B6 | Parser → Object store | Reads only job input, writes bounded result area | Probe other tenant objects, bucket listing, public policies |
| B7 | Parser → shared resources | CPU/RAM/time/quotas and retry bounds | Fault injection for hung parser / tenant flood |
| B8 | Staging → Production | Separate environment identities/policies | Test staging bot cannot access production secrets/resources |

### 18.4. Simulated outcome and remediation

Suppose B1, B2, B3, and B6 PASS while B5 FAILS: grading service accepts a self-declared `tenantId` message and updates tenant B's grades. **You cannot declare the parser–grading boundary safe**, even though network, DB, and secrets are tightly locked down.

Remediation requires verifying the **job from an authoritative source**, binding job to tenant and action, checking state, idempotency, and business authorization at grading service, then re-running B5 and related paths.

If B7 FAILS because one tenant can monopolize the parser pool, that is an **availability propagation** risk. Design quotas, worker pools, concurrency limits, and backpressure to requirements rather than fixing data privileges alone.

### 18.5. Design acceptance criteria

- High-impact invariants such as **no direct grade edits, no admin secret reads, no cross-tenant updates** have passing negative test evidence.
- Required paths continue operating smoothly under legitimate identities.
- Fault tests never widen privileges when policy, storage, or queues fail.
- Shared dependencies and uneliminated risks have owners and mitigation plans.
- Regression tests live in pipelines alongside post-deployment drift checks.

## 19. Integrating boundary verification into CI/CD and change management

Compartmentalization can erode through a **single small change**: adding a wildcard permission to unblock a bug, swapping an IAM role, opening egress for debugging, mounting an extra secret, adding a download API, or moving a workload to another runtime.

### Changes that should trigger re-review

- New endpoints, webhooks, message schemas, or consumers.
- Changes to service accounts, IAM roles, DB grants, or secret/KMS policies.
- Changes to network policies, ingress, egress, service mesh, or runtime config.
- Adding new file types/parsers or code-execution mechanisms.
- Moving resources across tenants or changing storage, caching, or backups.
- Adding pipelines/runners holding production privileges.
- Changing quotas, worker pools, or shared dependencies.

### Designing verification gates

```text
Architecture / IaC / application change
        ↓
Review affected boundary contracts
        ↓
Static checks: policies, secrets, network, runtime, quotas
        ↓
Integration tests: allowed and denied from equivalent principals
        ↓
Fault tests for high-risk changes
        ↓
Accountable approval with residual risk
        ↓
Deploy + verify drift / effective privileges
```

Heavy fault suites need not run on every commit. Yet **high-risk boundary-related changes** require pre-release checks, periodic verification schedules, and remediation workflows when drift appears.

## 20. Misconceptions leading to ineffective verification

**"Splitting namespaces is enough."** Namespaces organize resources; IAM, secrets, networks, and runtimes may remain shared. Verify effective privileges.

**"Firewall blocks it so DB privileges don't matter."** If network policies break or an indirect path exists, a principal can still alter data. Layers must mitigate independent failure modes.

**"Testing only happy paths suffices."** Authorized users succeeding never proves unauthorized users are blocked. Negative tests are mandatory.

**"Connection failure means policy blocked it."** Bad DNS, missing resources, or downed services also error. Keep positive baselines and inspect exact denial sources.

**"Internal queue payloads are trustworthy."** Messages can be malformed, replayed, or seeded from client inputs. Consumers must verify before mutating sensitive data.

**"A dedicated container means safely sandboxed."** Execution isolation depends on host settings, runtime, mounts, privileges, and workload nature.

**"Tenant isolation lives solely in the database."** Caches, object stores, exports, logs, analytics, and download paths can leak data outside the DB.

**"Not being able to export KMS keys is enough."** Workloads can still call sign/decrypt operations if IAM allows it.

**"Separating everything is always best."** Excessive unjustified compartments inflate cost, misconfigurations, and complexity. Base boundaries on assets, trust levels, and impact scenarios.

**"Passing once means secure forever."** When policies, deployments, rights, or topology change, past evidence goes stale. Maintain regression and drift checks.

## 21. Hands-on exercise: designing a verification plan

A platform runs three workloads—`upload-api`, `document-parser`, `grade-service`—and two tenants—`School-A`, `School-B`. Currently:

- Parser shares the same service account as `grade-service`.
- Parser can access the grade DB and object store for both tenants.
- Shared queue accepts messages containing producer-supplied `tenantId`.
- `upload-api` checks class authorization, yet `download-report` checks only `jobId`.
- Parser has CPU quotas, yet all tenants share one unbounded queue and worker pool.

**Tasks:**

1. Write at least **five boundary contracts** structured as "principal – action – resource – scope – conditions – outcome."
2. Propose IAM, network, data, and queue restrictions to shrink blast radius if the parser is compromised.
3. Create **two positive tests** and at least **eight negative/fault tests**, each with concrete verification data.
4. Name shared dependencies that can still propagate failures post-split.
5. Write acceptance criteria and describe residual risks remaining after tests pass.

### Solution guidance

**Boundary contracts:** Parser reads only exact job input; parser never alters grades; parser never reads grading secrets; grading updates only verified jobs of the matching tenant; users download only authorized reports; staging CI never touches production.

**Controls:** dedicated workload identities; DB role without grade-write rights for parser; job- and tenant-scoped bucket/prefixes; ingress/egress limited to needed paths; consumer verifies jobs from trusted store; download URLs gated by API authz; per-tenant quotas, queue fairness, and sized worker pools.

**Positive tests:** parser reads valid job file; grading processes valid output and updates School-A's record.

**Negative/fault tests:** parser runs `UPDATE grades`; parser reads admin secret; parser reads School-B object; parser calls admin API; forged `tenantId=School-B` message; replayed message; School-B user downloads School-A's `jobId`; PDP timeout with stale job; tenant A floods jobs; private bucket outage never falls back to public. Record DB/queue/object-store state before and after each test.

**Shared dependencies:** physical DB, queue, orchestration network, identity provider, and secret manager can still cause common failures. **Residual risks:** a workload can abuse valid permissions inside its job scope; sandboxes/runtimes may have flaws; production config may drift from staging.

## 22. Compartment boundary review checklist

- [ ] Does every compartment clearly state its purpose, assets, principals, and boundary?
- [ ] Are **allowed / denied** invariants and owners defined for each boundary?
- [ ] Is there a diagram of data flows, control privileges, and indirect paths through caches, queues, and storage?
- [ ] Have assumed-breach scenarios and propagation paths been enumerated per compartment?
- [ ] Are workload identities and **effective** IAM privileges inspected, including inheritance and `assume role`?
- [ ] Are parsers/workers blocked from reading secrets, KMS keys, or IAM of other compartments?
- [ ] Are ingress and egress tested from the exact workload with positive baselines?
- [ ] Are network policies enforced by the live runtime/CNI, not merely sitting in YAML?
- [ ] Are DB, RLS/views, connection pools, tenant contexts, and mutation privileges verified?
- [ ] Do object storage, download URLs, and caches prevent out-of-scope reads?
- [ ] Do queues/messages verify provenance, job, schema, tenant, state, and replay resistance?
- [ ] Do runtimes/containers/sandboxes avoid unneeded mounts, capabilities, or host rights?
- [ ] Are CPU/RAM/quotas/worker pools and shared dependencies tested under overload?
- [ ] Do timeouts, policy failures, storage failures, and fallbacks refuse to open permissions?
- [ ] Do negative tests verify **zero unauthorized side effects**, not just HTTP status codes?
- [ ] Do fixtures contain valid objects across multiple tenants and states?
- [ ] Are PASS records tied to principal, policy version, build, environment, and test scope?
- [ ] Do regression checks, drift detection, and review triggers cover boundary changes?
- [ ] Are trade-offs, evidence gaps, and residual risks documented?

## 23. Key takeaways

**Verifying compartment boundaries** is not counting boxes on diagrams or containers in deployments. It is proving with evidence that **no principal, process, or tenant can freely access, alter, control, or exhaust resources belonging to out-of-task domains**. Start from **boundary contracts**, assume one compartment is compromised, test both allowed and forbidden paths across **IAM, network, data, storage, queues, runtime, and operations**, and verify again under failures. A boundary is trustworthy only within its verified scope and must be re-evaluated whenever privileges, topology, or data flows change. The ultimate aim is **measurably reducing blast radius**, not merely making an architecture look more separated.
