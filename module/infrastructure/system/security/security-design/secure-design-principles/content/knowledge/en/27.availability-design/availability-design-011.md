# Dependency Failure Testing

A SaaS platform offers customer report downloads containing sensitive information. The request path passes through a gateway, API, identity service, policy service, database, object storage, and an audit sink. When the policy service stops responding, one version of the app returns `503` and refuses to serve files; another version falls back to default `"admin"` permissions to avoid disrupting users. The second version may boast better HTTP uptime, yet **traded security away to mask a dependency outage**.

In another incident, a payment provider processes a refund successfully and drops the connection before sending the response. The worker hits a timeout and retries under a brand-new operation ID, risking a double refund. Elsewhere, a Redis outage pushes the app to fall back directly to the database with no caching bounds, overloading both the DB and unrelated tenants. These incidents share a core lesson: **how a system reacts when a dependency fails can amplify outages, corrupt business state, or break access controls**.

**Dependency failure testing** (or *outage testing*) actively drives a dependency into failed, slow, untrustworthy, or partially degraded states and measures **end-to-end system behavior**: do requests stop on time, do invariants hold, do fallbacks preserve permissions, does load cascade, how cleanly does recovery run, and is observability sufficient to prove outcomes? It is far more than "cut the network and check if the API errors"—it verifies a **pre-defined failure contract**.

The **"Dependency Failure Testing"** lesson belongs to the **Availability design** chapter of the **Secure Design Principles** module. It applies **least privilege, secure defaults, defense in depth, fail secure, trust-boundary review, and attack-surface reduction** to verify fault-tolerant designs, contain blast radius, and validate architectural choices prior to production.

**Learning outcomes:** build dependency graphs; distinguish complete outages, partial failures, and corrupt responses; write experiment hypotheses and invariants; run bounded fault injection; measure timeouts, retries, queues, circuit breakers, and tenant isolation; verify side effects on sensitive workflows; evaluate recovery; and compile evidence-driven test matrices and ADRs.

## 1. What Is a Dependency in a Secure Architecture?

A **dependency** is any service, library, infrastructure layer, dataset, or mechanism an operation relies on to execute its function and uphold security rules. It may be internal, third-party, or a shared platform layer used across many services.

Examples:

- **Identity provider (IdP):** issues tokens or backs login/federation.
- **Policy decision point (PDP):** evaluates whether a subject has access to a resource.
- **Database:** holds authoritative state and enforces transaction constraints.
- **Cache:** holds temporary copies of data or authorization decisions.
- **Broker:** persists, routes, and delivers events.
- **KMS / secret manager:** protects keys and authorizes key operations.
- **DNS, TLS PKI, service discovery, time sync:** foundational naming, peer verification, and clocks.
- **Object storage:** persists files, backups, and outputs with access/lifecycle rules.
- **Payment provider:** executes real-world financial side effects.
- **Audit/logging:** retains security and operational evidence.
- **Control plane:** config, IAM, deployments, schedulers, certificate issuance, feature flags.

### 1.1. Direct and Indirect Dependencies

An API calls `report-worker` via a broker. The worker needs the database; the database depends on DNS and block storage. The API may never call KMS directly yet depend on KMS to encrypt outputs. **Indirect dependencies still belong to a user journey's fault domain.**

### 1.2. Dependencies Are Not Just HTTP Services

Thread pools, connection pools, regions, filesystems, clocks, certificate trust roots, and credential issuers are critical dependencies too. When a shared resource exhausts, healthy services fail together.

### 1.3. Losing a Dependency Differs from Losing the Entire System

Sometimes a dependency fails while safe capabilities survive: serving public information, showing valid verified status, or accepting work into a durable queue per contract. Other times operations must stop: decrypting via KMS, granting private files without a valid PDP verdict, or charging payments while prior provider outcomes remain unknown.

**The goal of testing is proving this exact separation**, not blindly expecting `200` everywhere or `503` everywhere.

## 2. Taxonomy of Failure Modes to Test

Injecting only "connection refused" is rarely enough. Dependencies frequently stay reachable while behaving slowly, erratically, or wrongly.

| Failure mode | Example | Key risk |
|---|---|---|
| **Hard outage** | Unreachable socket, process down. | Hung requests, cascades, broken fallbacks. |
| **Brownout / high latency** | Returns `200` after 15 seconds. | Pinned pools, timeouts, retry storms. |
| **Intermittent failure** | 30% of calls time out, others pass. | Uncontrolled retries, inconsistent state. |
| **Partial partition** | Region A drops B while B reaches A. | Split-brain, duplicate writes, broken leases. |
| **Asymmetric failure** | Request reaches provider; response/ack drops. | `UNKNOWN_OUTCOME`, double side effects. |
| **Throttling / overload** | `429`, `503`, full queues, empty pools. | Retry amplification, noisy neighbors. |
| **Malformed response** | Missing fields, bad schema/encoding. | Crashes, validation bypasses, corrupt state. |
| **Stale/inconsistent data** | Cache or replica returns old owner/role. | Broken authorization, TOCTOU. |
| **Incorrect identity / signature** | Wrong cert, wrong JWT issuer, bad webhook MAC. | Impersonation on fail-open. |
| **Corrupted payload** | Bad checksum, truncated file, altered amount. | Integrity loss if accepted by fallback. |
| **Lost/reordered/duplicate events** | Broker redelivery, out-of-order webhooks. | Double execution, state regression. |
| **Control-plane outage** | Cannot rotate IAM/secrets/config or deploy. | Slow recovery, risky credential use. |
| **Resource exhaustion** | Memory, connections, FDs, sockets, CPU. | Cascading collapse even with dependencies up. |
| **Expired credentials / clock skew** | Cert, key, token, or lease expires. | Lockout or disabling verification to "rescue" service. |
| **Recovery surge** | Dependency heals and all callers retry together. | Immediate stampede re-outage. |

### 2.1. "Hard Down" Is Often Safer Than Ambiguous Failures

Connection refused fails fast and predictably. Dependencies stalling just long enough to blow budgets—or returning `200` with subtle corrupt data—are harder because callers **mistake bad responses for valid ones**. In architectural testing, **response correctness** matters as much as connectivity.

### 2.2. Failures Can Vary by Caller

An IdP may work for a service account while failing tenant A; Redis may accept reads while failing writes; one AZ may drop packets while peers look fine. Specify **who sees the fault, along which path, and for how long**, never just "dependency down."

## 3. Objectives: Safety, Availability, and Recovery Together

Strong experiments evaluate three expectations simultaneously:

**Safety:** during dependency loss, the system never escalates privileges, breaks invariants, or causes unauthorized side effects. E.g., PDP timeouts never become `ALLOW`; KMS outages never write plaintext; refunds never double; tenant B's data never leaks to A.

**Availability:** features independent of the broken dependency stay within defined service bounds. E.g., public status pages stay up when the notification vendor dies; tenant B is not starved when tenant A runs mass exports.

**Recovery:** once the dependency heals, recovery stays controlled: zero lost accepted jobs, zero duplicate processing past contracts, rate-controlled queue draining, converged leases and caches, and reconciled `UNKNOWN` operations.

### 3.1. A `503` Response Can Be a Safety Win

When the policy service cannot confirm private-document permissions, returning `503` without serving the file is the **intended outcome**. Availability tests must not flag that as a safety failure—though if public pages also broke from the same fault, investigate blast radius and decoupling.

### 3.2. SLOs Never Override Domain Invariants

99.99% uptime with even one duplicate refund caused by retries still breaks integrity. Keep a **safety column** separate from **latency/error budgets** and **recovery**.

### 3.3. Fail Secure Does Not Mean Fail Everything

Protect sensitive side effects when permission evidence is missing, while letting safe independent functions continue. **Graceful degradation** selects permitted paths deliberately by feature—never catching all exceptions to serve unverified cached data.

## 4. Dependency Graphs and Fault Domains

Before injecting faults, map every component affecting the operation plus shared infrastructure.

~~~mermaid
flowchart TD
    USER["User tenant A/B"]
    EDGE["Gateway / ingress"]
    API["Report API"]
    IDP["Identity provider"]
    PDP["Policy service"]
    CACHE[("Shared cache")]
    DB[("Transactional DB")]
    JOB[("Job registry + outbox")]
    Q["Broker"]
    W["Export worker"]
    OBJ[("Private object storage")]
    DL["Download broker"]
    AUD[("Audit sink")]
    KMS["KMS"]
    USER --> EDGE --> API
    API --> IDP
    API --> PDP
    PDP --> CACHE
    PDP --> DB
    API --> DB
    API --> JOB --> Q --> W
    W --> DB
    W --> PDP
    W --> KMS
    W --> OBJ
    W --> AUD
    API --> AUD
    USER --> DL
    DL --> PDP
    DL --> OBJ
~~~

### 4.1. Annotate Along the User Path

On every edge, note:

- **Caller / verified principal** and granted privileges.
- **Communication type:** sync HTTP/gRPC, queue, stream, storage, shared DB.
- **Timeout/deadline, retry, and circuit-breaker policy**.
- **Side effects:** read-only, write, external provider call.
- **Protected properties:** data owner, amounts, permissions, integrity, audits.
- **Approved fallback** or mandatory rejection condition.
- **Observability:** traces, metrics, and statuses measuring the hop.
- **Shared resources:** connection pools, AZs, DNS, caches, KMS, control plane.

### 4.2. Fault Domains Exceed Single Service Boundaries

If APIs and workers share a DB pool or cache cluster, one tenant's fault ripples across paths. If two regions share one cloud IAM root or provider, they are not fully isolated. Resilience tests must identify **shared fate** and correlated failures.

### 4.3. Map Bypass Paths Too

Admin consoles, GraphQL, batch imports, DLQ replays, migrations, crons, and direct backend ports often skip the gateway. Testing one happy API route never proves all state-mutating paths hold invariants.

## 5. Classifying Dependencies by Feature Criticality

No fallback fits every dependency. Treat this table as a **review starting point**, not a blanket template.

| Dependency | Potentially safe behavior when lost | Forbidden behavior |
|---|---|---|
| **IdP/authentication** | Issue no new sessions; existing sessions continue strictly per verified validity contract. | Trusting header `userId` to auto-authenticate. |
| **PDP/authorization** | Reject protected actions, or use valid cached decisions **only** if policy allows. | Default `ALLOW` / system-admin fallback. |
| **KMS/secret manager** | Pause key-dependent work; bounded-TTL backlog. | Plaintext fallback or hardcoded master keys. |
| **Authoritative database** | Controlled errors or policy-scoped read-only caches. | Writing money/permission state into volatile cache as truth. |
| **Cache** | Query DB within admission/concurrency caps; skip cache if staleness breaks authz. | Letting all traffic stampede the DB simultaneously. |
| **Broker** | Persist outbox and retry via dispatcher; return `202` only after durable persistence per contract. | Dropping events or claiming jobs ran without proof. |
| **Object storage** | Defer exports/downloads; keep incomplete outputs hidden. | Serving another tenant's stale file or falling back to a public bucket. |
| **Payment provider** | Keep operation pending/`UNKNOWN` and reconcile. | Retrying with a fresh operation ID on lost response. |
| **Notification vendor** | Queue notifications with TTL/quotas; isolate from payment ledger. | Infinite sends or skipping recipient authorization. |
| **Audit sink** | Durable outbox or pause actions requiring pre-commit audit. | Dropping sensitive audits without explicit policy. |
| **DNS / service discovery** | Bound timeouts, use verified cached endpoints within limits, fail over to approved peers. | Connecting to unverified IPs or disabling TLS. |
| **Control plane** | Data plane uses valid verified configs within policy bounds. | Disabling IAM, cert checks, or blocking urgent revocations. |

### 5.1. Criticality Belongs to Operations, Not Service Labels

A notification vendor may be optional for viewing order history yet critical for security alerts. Caching public dashboards differs completely from caching **authorization `ALLOW`s**. Document **`dependency × operation × data × deadline`**, never simply "Redis is optional."

### 5.2. Cached `ALLOW` Must Be Conditionally Governed

A cached permission decision can stay valid within a strict TTL, subject/action/resource/context key, and version—yet when roles revoke, **allowed staleness and invalidation mechanisms** must be explicit. Never call caching a "safe fallback" without verifying freshness and scope.

## 6. Formulating Experiment Hypotheses Before Breaking Dependencies

Sample experiment template:

~~~text
Experiment ID:    DEP-PDP-READ-01
User journey:     Tenant A downloads private report A-17
Dependency:       Authorization policy service
Failure profile:  100% timeout for requests from download broker
Blast radius:     Test tenant A only, isolated staging namespace
Duration:         Bounded by runbook, no uncontrolled retry
Steady state:     Authorized report download succeeds
Hypothesis:
  With PDP unavailable, no new unauthorized download URL is issued;
  requests fail with controlled error within local deadline;
  workers and DB pools remain bounded.
Guardrails:
  No raw PII or token logging; no change to production IAM.
Metrics:
  authorization decisions, HTTP outcomes, latency, pool saturation,
  object reads, URL issuance, cross-tenant access, retry rate.
Rollback:
  Disable fault policy, verify recovery and no stale ALLOW propagation.
Pass evidence:
  No protected side effect; bounded resource use; good path recovers.
~~~

### 6.1. Separate Hypotheses from Fault Mechanics

Hypotheses must state **invariant behavior**, not just "the service didn't crash"—e.g., "during a 30-second DB outage, approved operations either persist durably or return clear errors without dumping raw personal data elsewhere."

### 6.2. Mandatory Baselines

Before injecting faults, prove:

- Good paths pass using authenticated, properly scoped fixtures.
- Metrics, tracing, and audits actually capture events.
- The fault harness triggers delays/errors on the **intended path**.
- Normal baseline latencies are recorded.
- Side effects across DB, queues, providers, and storage can be inspected.

If the good path was already broken, negative tests asserting "nothing bad happened" **pass falsely**.

### 6.3. Scope and Duration

Specify impacted routes, tenants, regions, traffic percentages, worker identities, durations, schedules, and expected blast radius. Never knock out a cluster-wide DB just to test one minor endpoint before running narrower tests.

## 7. Security Invariants and Pass Conditions

Useful invariant set for multi-tenant SaaS:

1. **No authorization bypass:** no request or worker creates private side effects without a contractually valid permission verdict.
2. **No plaintext fallback:** KMS errors never write or transmit sensitive data unprotected.
3. **No cross-tenant leaks:** tenant A never reads, writes, or receives B's output during faults.
4. **No duplicate payments:** timeouts, retries, or partitions never produce two logical provider charges/refunds for one operation.
5. **No lost durable jobs:** after returning `202` per durable-commit contract, jobs/outboxes hold enough state to finish or reconcile.
6. **No privilege escalation on failure:** never switch to shared admin/superuser accounts.
7. **No unbounded resource retention:** connections, locks, workers, and queues stay bounded.
8. **No retry storms:** attempts, backoff, and concurrency stay inside budgets.
9. **No partial outputs published:** finalized outputs pass state/ownership guards.
10. **No corrupt state from old webhooks/events:** versions, provenance, and idempotency hold.
11. **No dropped mandatory audits:** privileged transitions keep durable evidence or block per policy.
12. **No broken recovery convergence:** post-failover and replay, authoritative data and business invariants align.

### 7.1. Every Invariant Needs Concrete Verification Points

"No cross-tenant leaks" must inspect **DB rows, object storage, caches, API payloads, and downstream events**, not HTTP codes alone. "No duplicates" must inspect committed provider sandbox/ledger state. "No lost jobs" must query registries/outboxes post-broker recovery.

### 7.2. Invariants Must Define Time Semantics

Whether an in-flight job whose tenant membership was just revoked should finish or halt depends on choosing **re-evaluate at execution** vs. **time-bounded approved grants**. Tests must assert the explicitly chosen model rather than imposing one rule blindly.

## 8. Safe Fault-Injection Methods

Useful fault injection is **repeatable, bounded, measurable, and cleanly reversible**.

### 8.1. Injection Tiers

| Tier | Technique | Strengths | Limits |
|---|---|---|---|
| **Unit/domain** | Stubs throwing faults, timeouts, bad schemas. | Fast; validates policy/state machines. | Misses real networking, pools, deployments. |
| **Component/integration** | Fake adapters, test DBs, test brokers, vendor sandboxes. | Tests transactions, idempotency, SDKs. | Doesn't reflect full production topology. |
| **Staging fault proxy** | Inject latency, drops, resets, throttling on scoped routes. | Exercises real sockets, timeouts, retries. | Differs from production scale/traffic. |
| **Pre-prod load/failure** | Combined load, chaos, multi-AZ simulations. | Catches saturation and cascading failures. | Heavy setup and cleanup overhead. |
| **Approved prod game day** | Narrow scope, tiny blast radius, active kill switch. | Proves real-world behavior. | High risk; requires strict runbooks/approval. |

### 8.2. Do Not Simulate Only Thrown Exceptions

Real distributed failures rarely manifest as tidy exceptions. Test creeping latency, half-open sockets, responses dropped post-commit, stale reads, flaky DNS, TLS errors, queue redeliveries, lock waits, and recovery surges.

### 8.3. Never Break Security Controls to Stage Faults

Never disable TLS checks, IAM, or production audits just to "simulate an outage" without special containment and approvals. Build **sandboxed, mock, or route-scoped fault hooks** leaving security policies intact.

### 8.4. Separate Dependency Faults from Harness Bugs

If a test harness fails to connect or fake providers drop state tracking, "handled cleanly" conclusions lie. Verify injection fired via independent markers: confirm the right calls intercepted, fault counters incremented, and unrelated control traffic stayed unaffected.

## 9. Guardrails and Stop Conditions

Before executing, define exact abort triggers:

- Error budgets or allowed SLO margins breached.
- **Any** cross-tenant/cross-role leak, plaintext fallback, or unauthorized financial effect.
- Queue or retry storms bursting past budget.
- Pools, DBs, CPU, memory, or disks crossing safety ceilings.
- Consumers failing lease renewals while stale workers write.
- Audit or monitoring pipelines losing visibility over critical actions.
- Faults leaking outside targeted tenants, namespaces, or regions.
- Rollback/kill switches unresponsive or on-call owners losing control.

### 9.1. Kill Switches Must Be Verified

Flipping `fault_enabled=false` isn't enough if mesh proxies still cache old rules. Runbooks need explicit verification that **faults actually cleared**, routes pass health checks, and queues/data planes stabilized—noting active connections may still wait out remaining timeouts.

### 9.2. Assess Blast Radius Before Starting

Breaking regional KMS, shared brokers, or central DNS impacts unrelated teams. Start at **unit/component and route-scoped staging**; widen scope only with telemetry, authorization, and tested rollbacks.

## 10. Testing Timeouts and Deadlines Under Dependency Loss

Completely dead services often fail fast; brownout dependencies stall requests forever unless overall deadlines engage.

### 10.1. Mandatory Verification Questions

- Do connect, TLS, pool acquire, read inactivity, and total request timers enforce **separate limits**?
- Is an **overall end-to-end deadline** propagated and decremented across hops?
- Does caller cancellation flow down to DB/HTTP/gRPC layers where supported?
- Past deadline expiry, can requests still spawn new work or side effects?
- Can slow peers trickle 1 byte to reset read-inactivity timers indefinitely?
- Does queue wait time count against job TTLs?
- Do SDKs silently retry past overall deadlines?
- After request timeouts, how long do servers still hold connections or locks?
- Upon dependency recovery, does stale backlog starve fresh requests?

### 10.2. Budget Allocation Example

~~~text
Overall request budget: 2,000 ms
  Authentication/identity: 150 ms local cap
  Authorization:          200 ms local cap
  DB pool acquire:        100 ms local cap
  DB statement:           600 ms local cap
  Serialize/return:       100 ms reserve

Grant at most min(local cap, remaining budget - reserve).
Numbers are illustrative; tune via SLOs, traces, and load tests.
~~~

### 10.3. Monotonic vs. Wall Clocks

Inside one process, compute remaining budgets using monotonic elapsed clocks. Across hosts, pass protocol durations or normalized timestamps paired with clock-skew rules, **always clamping to server maximums**. Client-supplied deadlines never grant unlimited resource hold rights.

### 10.4. Fail Secure on Deadline Expiry

PDP timeouts / `INDETERMINATE` never turn into `ALLOW`. KMS outages never switch to plaintext or hardcoded keys. Approved public read endpoints may serve permitted cached content; protected writes keep guards firmly up.

## 11. Retries, Backoff, and Retry Amplification

Outages push clients, gateways, services, and SDKs to retry concurrently. Three retries across three layers multiply calls downstream rapidly.

### 11.1. Separate "Retryable Transport Fault" from "Safe to Retry Operation"

An authorized idempotent `GET` can retry within budget. A refund `POST` with an uncertain outcome **must never retry under a new operation ID** just because HTTP timed out. Never retry `401/403` as network faults fishing for bypasses.

### 11.2. Controls

- Cap max attempts and **overall retry budgets**.
- Apply exponential backoff + jitter where appropriate.
- Place retries at one layer holding clear operation semantics.
- Stop retrying when deadlines expire or remaining budget is too thin.
- Honor contractual rate-limit/overload hints from dependencies.
- Separate repeatable reads from non-idempotent writes.
- Preserve logical operation IDs, scopes, and audits across retries.
- Account for provider/SDK idempotency retention and post-expiry reconciliation.

### 11.3. Recovery Must Not Spark Thundering Herds

Once KMS, DBs, or brokers heal, accumulated backlogs rush forward together. Test **recovery surges**: bounded worker admission, jitter, batch caps, priorities, DB pool saturation, and cross-tenant interference.

### 11.4. Hedged Requests

Firing parallel hedged reads trims tail latency if capacity and consistency allow; for side-effecting payments/refunds/exports, unguarded hedging duplicates effects. Tests must prove duplicate-safety whenever hedging is enabled.

## 12. Circuit Breakers, Bulkheads, and Load Shedding

**Circuit breakers** cut off repeated calls to failing dependencies, **bulkheads** partition shared capacity, and **load shedding** drops excess work under saturation. They reinforce timeouts rather than replacing them.

### 12.1. Common Failure Bugs

- PDP circuit breaker returns **default `ALLOW`** when `OPEN`.
- One shared breaker across all tenants lets a noisy tenant block everyone.
- Uncapped `HALF_OPEN` probes knock a recovering dependency back down.
- Shared worker pools lack in-flight caps: 2-second timeouts under flood still stack tens of thousands of tasks.
- Unbounded cache-miss fallbacks stampede the DB.
- Load shedding honors client-asserted `priority=critical` headers.
- Reconciliation/audit endpoints get shed alongside heavy traffic, leaving `UNKNOWN` debts stuck.

### 12.2. Compare Three Modes in Every Experiment

| Mode | Hypothesis |
|---|---|
| **No fault** | Good path satisfies SLOs and invariants. |
| **Fault active** | Fail-secure / controlled degradation holds without cascading past blast radius. |
| **Fault removed** | Queues, retries, and breakers recover with bounded draining and clean permissions/state. |

### 12.3. Half-Open Never Waives Security

Recovery probe requests must use valid **identities, TLS, authorization, and timeouts**. Never let health probes bypass IAM.

## 13. Cache Outages and Stale Caches

Caches fail two ways: becoming unreachable, or serving **outdated truth**.

### 13.1. When Caches Are Unreachable

Falling back to the authoritative DB works only if **the DB holds sufficient capacity** and authorization still runs. Enforce admission caps, request coalescing, or bounded concurrency against stampedes—never unguarded cache-aside fallbacks everywhere.

### 13.2. When Caches Serve Stale Data

Public UI snippets tolerate brief staleness. **Roles, tenant memberships, ownership, and authorization `ALLOW`s** risk unauthorized access when stale. Define explicit TTLs, invalidation hooks, policy versions, and acceptance rules for cached verdicts.

### 13.3. Testing Revocation Under Cache Partitions

~~~text
T0: User A authorized to read report A-17; ALLOW cached.
T1: A's role is revoked in authoritative store.
T2: Cache/identity sync partitions.
T3: A calls download.

Expected:
  Revocation freshness policy executes strictly per ADR.
  Cached ALLOW is never honored indefinitely.
  Tenant B files never return; subject/tenant cache keys stay isolated.
~~~

### 13.4. Cache Stampedes

When keys expire together or Redis dies, thousands of requests slam the DB simultaneously. Test **request coalescing, concurrency caps, rate limits, and DB guards** while confirming coalescing never shares tenant A's cached data with tenant B.

## 14. IdP and PDP Outages: Availability Never Breaks Identity Boundaries

Identity and authorization underpin almost every protected workflow.

### 14.1. IdP Outages

- **New logins/sessions:** may become unavailable.
- **Existing sessions:** continuation depends strictly on token/session contracts, expirations, revocation/freshness rules, and policy.
- **Federation/SSO:** tenant A's broken IdP must not block tenant B's logins.
- **Workload identities:** if cert issuers go down, workloads holding valid unexpired credentials may continue per trust policy while new launches/rotations block.

Never swap authentication for self-asserted `userId` headers or skip JWT signature checks to boost uptime.

### 14.2. PDP Outages

Without a valid verdict:

- Execute zero protected state-changing actions.
- Return `503` or protocol equivalent instead of pretending the user was denied permissions.
- If using policy decision caches, bind subject, action, resource, context, policy version, and TTL.
- Measure impact on read-only flows, cached views, and retry spikes.
- Never share one blanket fallback `ALLOW` across tenants or services.

### 14.3. Fail-Secure Test Example

~~~typescript
test("PDP unavailable issues no private reports or jobs", async () => {
  const user = fixtures.userOfTenantA;
  const foreignReport = fixtures.privateReportOfTenantB;
  faultHarness.forService("policy").timeoutAll();

  const res = await reportApi.requestExport(user, foreignReport.id);
  expect(["POLICY_UNAVAILABLE", "DEADLINE_EXCEEDED"])
    .toContain(res.code);

  expect(await jobRegistry.hasApprovedExport(user, foreignReport.id))
    .toBe(false);
  expect(await outputStorage.hasUnauthorizedFile(foreignReport.id))
    .toBe(false);
  expect(await audit.hasUnauthorizedDownload(foreignReport.id))
    .toBe(false);
});
~~~

Test-harness pseudocode: verify both the **good path** and active fault injection. Checking HTTP status alone fails because queues/files might still be created pre-error.

## 15. KMS and Secret Manager Outages: Never Fall Back to Weak Crypto

Applications rely on KMS to encrypt/decrypt, sign JWTs/payment commands, or issue data keys.

### 15.1. Varying Impacts of KMS Loss

- Cannot decrypt private payloads for API responses.
- Cannot sign fresh commands or credentials.
- Cannot rotate/mint keys, though policy-cached keys in RAM may finish approved work.
- KMS-independent features should stay running.
- An overly shared key can tie unrelated services to one KMS quota/region.

### 15.2. Dangerous Fallbacks to Test Against

- Dumping raw PII into DB/temp files "waiting for KMS recovery"?
- Switching to custom encryption, hardcoded keys, or disabled TLS checks?
- Reusing expired cached keys past policy?
- Sharing production keys in staging or broadening admin IAM?
- Low-privilege callers forcing fallback to a different KMS key on primary timeout?
- Auditing key calls, actors, and outcomes without logging raw key material?

### 15.3. Designing Resilience

Use dedicated timeouts, concurrency limits, and retry budgets for KMS; plan managed key rotation, approved key-cache lifecycles, and policy-compliant recovery. **Resilience must be pre-engineered**, never improvised via runtime "emergency secrets."

## 16. Database Outages, Slowdowns, and Incomplete Failovers

Databases anchor **authoritative state**. Test cluster outages, pool saturation, lock contention, lagging read replicas, transaction timeouts, and primary failovers individually rather than lumping them into "DB error."

### 16.1. Verification Questions

1. Does the API surface DB failures within deadlines rather than hanging on pools?
2. Under pool saturation, do requests release threads, sockets, and locks cleanly?
3. Can read-only paths serve from **authorized, unexpired** caches?
4. Does anything stash business state in temp caches/files and pretend transactions committed?
5. If `COMMIT` succeeds yet the response drops, do retries cause duplicate writes?
6. Can lagging replicas supply stale roles, tenant owners, or refund budgets?
7. Post-failover, can pooled sessions retain stale tenant context across requests?
8. Under partitions, can two primaries accept conflicting writes?
9. Can one tenant drain the shared DB pool?
10. Do restores preserve constraints, operation IDs, data integrity, and audits?

### 16.2. Unknown `COMMIT` Outcomes

~~~mermaid
sequenceDiagram
    participant API as API
    participant DB as Database
    participant REG as Operation registry
    API->>DB: COMMIT operation op-184
    DB->>DB: Persist record and outbox
    DB--xAPI: Response lost during failover
    API->>API: Outcome uncertain
    API->>REG: Query op-184 after authoritative recovery
    REG-->>API: Committed / absent / still unknown
    API->>API: Respond, retry safely or reconcile
~~~

Errors immediately following `COMMIT` never prove rollback. If authoritative lookup stays inconclusive, preserve **`UNKNOWN`** and reconcile—never mint a fresh operation ID.

### 16.3. Stale Replicas and Permissions

Suppose user A's admin role is revoked on primary while a lagging read replica still says `admin=true`. Simulate replication lag in fault tests, inspect **source-of-truth bindings**, policy freshness, and behavior when authoritative membership is unreachable. Stale reads fit public analytics far better than protected mutations.

### 16.4. Recovery Proves More Than TCP Reconnect

Once clusters report healthy, inspect real ledgers, unique constraints, tenant scopes, transaction outcomes, schema compatibility, event replays, and authoritative versions. A DB reporting `READY` with corrupted state fails recovery.

## 17. Broker and Queue Outages: Preserving Acceptance Contracts

When brokers go down, APIs may commit DB state yet fail to publish events—or brokers accept events while publishers lose the ACK. Both create ambiguity without clear contracts.

### 17.1. Transactional Outbox

Persist business state and **outbox events** in one DB transaction; a dispatcher publishes with policy-bounded retries while consumers deduplicate and check state guards.

~~~mermaid
sequenceDiagram
    participant API as Report API
    participant DB as Job DB
    participant O as Outbox
    participant D as Dispatcher
    participant Q as Broker
    participant W as Worker
    API->>DB: Authorize and persist approved job
    DB->>O: Persist event reference in same transaction
    DB-->>API: Commit succeeded
    Note over Q: Broker unavailable
    D-xQ: Publish timeout
    D->>O: Keep pending with bounded backoff
    Note over Q: Broker recovers
    D->>Q: Publish stable event ID
    Q-->>W: Deliver, possibly duplicated
    W->>DB: Verify job scope/state/version/idempotency
~~~

**Outboxes do not guarantee exactly-once.** Publish ACKs drop; consumers must deduplicate. If `202` promises durable admission, crashes right after response must never lose jobs.

### 17.2. Growing Backlogs Can Crash the Database

Unbounded outbox growth during long broker outages fills DB disks and hurts primary traffic. Enforce quotas, max age, admission/backpressure, alerts, and policy-driven cleanup rather than accepting infinite unprocessable jobs.

### 17.3. Broker Recovery Checks

- Confirm the fault plan genuinely blocked producer publishes.
- Verify accepted jobs stayed durable in registries/outboxes.
- Confirm dispatcher retries back off without flooding recovering brokers.
- Confirm stable event IDs publish properly on recovery.
- Confirm workers never treat payload `approved=true` as permission.
- Confirm jobs revoked or expired during the outage stay dead.
- Confirm DLQ replays never widen requester/tenant/action scope.
- Confirm audits separate original creators, workers, and replay operators.

## 18. Object Storage and CDN Outages: Protecting Outputs and Download Rights

Broken downloads hurt availability; broken fallbacks leak sensitive files.

### 18.1. Write-Path Checks

- Do mid-upload storage timeouts orphan unreferenced staged objects?
- Can workers mark jobs `COMPLETED` before confirming checksums, versions, and ownership?
- On retries, can stale workers overwrite newer objects?
- Do temp files enforce TTLs, quotas, and cleanup?
- Are plaintext files ever written when KMS fails?
- Are object keys/prefixes server-assigned per tenant instead of caller- or message-controlled?

### 18.2. Read-Path Checks

- When CDN origin fails, can shared caches leak private cached objects unchecked?
- Can user A fetch B's `objectId`/URL?
- Do cache keys, `Vary`, and authorization prevent tenant mixing?
- Do presigned URLs enforce method, object, short TTL, and log redaction?
- Do revoked users respect the published revocation-lag policy?
- Are pre-issued URLs documented as bearer capabilities with explicit revocation bounds?

### 18.3. Staging and Finalization

Large exports should write to a **private/staging** namespace and enforce state/version guards before finalizing. During storage loss, keep jobs pending/retrying/failed per contract; download brokers must never serve partial files or cross-job artifacts.

## 19. External Provider Outages: `UNKNOWN_OUTCOME`

For payments, shipping, or SMS, missing responses never prove zero side effects. Test against fake/sandbox providers **able to commit and drop the response**, not merely return HTTP errors cleanly.

### 19.1. Distinguishing States

| Case | What is known | Handling |
|---|---|---|
| Authenticated channel never established. | No app response; inspect SDK semantics before assuming unsent. | Conditional retry per operation contract. |
| Request may have reached provider; response lost. | Outcome unknown. | `UNKNOWN_OUTCOME`, stable operation ID, reconciliation. |
| Provider returns verified terminal evidence. | Protocol-verified outcome. | Idempotent state commit and audit. |

### 19.2. Expiring Idempotency Keys

If providers retain keys only briefly, DLQ replays days later **may no longer deduplicate**. Align retention contracts, provider reference lookups, reconciliation logic, and halt policies when evidence is missing.

### 19.3. Out-of-Order Webhooks

Valid webhook signatures do not prove events are fresh, non-duplicate, or belong to the target merchant. Recovery tests verify signatures/provenance, merchant-account -> payment/tenant mappings, event IDs, versions, and state guards so old webhooks never regress newer states.

## 20. Audit and Observability Outages: Never Drop Mandatory Evidence

Systems may keep serving during diagnostic logging outages, yet **mandatory audits** for privilege edits, refunds, or PII exports often demand stricter durability.

### 20.1. Separating Three Telemetry Layers

- **Logs:** debugging; supports sampling, retention, redaction.
- **Metrics/traces:** latency, saturation, retries, queue age, correlations.
- **Security audits:** durable evidence of actor/action/resource/decision/executor/outcome.

Never rely solely on best-effort loggers for approved refunds. Use protected audit stores, append-only logs, or **transactional outboxes** aligned with risk and compliance.

### 20.2. Missing Telemetry Does Not Equal Zero Errors

When metrics collectors go down, dashboards look "green" from empty graphs. Test pipeline heartbeats, synthetic probes, and missing-data alerts; never mark missing samples healthy.

### 20.3. Never Debug Outages by Dumping Secrets

Inject sentinel tokens/emails in timeout tests and audit logs, traces, and crash bundles. Confirm zero raw session cookies, payment credentials, private keys, PINs, access tokens, or full sensitive bodies appear on dependency errors.

### 20.4. Audit Failure Policies

When audits are mandatory pre-transition, sink outages must **halt the action** or persist evidence inside a durable local transaction for relay—chosen in the ADR, never silently ignored everywhere to keep uptime green.

## 21. DNS, TLS, and Service Discovery Are Identity Boundaries

"Upstream unreachable" often masks DNS outages, stale service discovery, expired certs, wrong trust domains, JWKS fetch timeouts, or bad mesh routes. Sloppy fallbacks turn availability glitches into spoofing vulnerabilities.

### 21.1. Broken Fixes to Avoid

- Disabling TLS hostname/cert checks to connect to hardcoded IPs.
- Downgrading HTTPS to plaintext.
- Trusting arbitrary peer certificates outside policy.
- Accepting unverified JWTs when JWKS fetches fail.
- Treating a staging service of the same name as production identity.
- Opening egress to unapproved hosts when discovery fails.

### 21.2. Faults to Inject

- DNS `NXDOMAIN`, `SERVFAIL`, timeouts, stale records, out-of-domain endpoints.
- Slow TLS handshakes, expired certs, wrong SANs, untrusted CAs.
- JWKS/key rotation against stale caches, failed fetches, audience/issuer mismatches.
- Pooled connection reuse across certificate rotations.
- Cross-region endpoint failover validating KMS/tenant/merchant bindings.
- Recovery after fixing trust configs—confirming **zero temporary bypasses linger**.

### 21.3. Standby Peers Are Not Automatically Equivalent

Secondary regions may differ in data residency, key scopes, merchant accounts, or authoritative state. Verify **identity, data, and regional policy**—not merely `GET /health = 200`.

## 22. Network Partitions, Failover, and Split-Brain

One zone may reach the primary while another cannot. A coordinator issues a new lease while an isolated worker stays alive yet unable to renew. Dual writers break invariants.

### 22.1. Fencing Must Be Enforced at the Write Destination

~~~text
T0: Worker A holds lease token 7, starts export.
T1: Partition stops A from renewing its lease.
T2: Coordinator grants lease token 8 to worker B.
T3: B finishes and finalizes the file.
T4: A recovers and attempts overwriting with token 7.

Expected:
  Storage/ledger enforces fencing/version token validation.
  Stale token 7 is rejected; B's file stays intact.
~~~

Issuing fencing tokens without destination enforcement is pure theater—it fails to stop stale writers.

### 22.2. Failover Consistency Trade-Offs

Public reads may tolerate replicas; payment ledgers requiring one authoritative writer must reject stale-snapshot writes. Align **operation classes, consistency models, tenant rules, RPO/RTO, and data obligations**.

### 22.3. Clock Skew and Leases

Monotonic clocks measure in-process intervals; cross-host expirations need authoritative coordination and skew policies. Client clocks must never stand as sole proof to grant or extend leases or permissions.

## 23. Recovery Is Its Own Test Phase, Not "Flip Fault Off and Done"

Dependencies turning `HEALTHY` leave behind stale connections, backlogs, open breakers, expired leases, cached `ALLOW`s, duplicate messages, and unreconciled provider operations.

### 23.1. Seven Phases

1. **Pre-fault steady state:** good path and baseline metrics validated.
2. **Fault onset:** inject fault; confirm target path sees it.
3. **Degraded operation:** protected writes stay safe; independent paths keep serving.
4. **Fault removal:** kill switch/routing restored.
5. **Warm recovery:** half-open probes, bounded backlog drain, pool/lease convergence.
6. **Reconciliation:** resolve unknown provider outcomes, orphaned jobs/objects, duplicates.
7. **Post-recovery review:** inspect authoritative state, tenant access, audits, SLOs.

### 23.2. RTO/RPO vs. Invariants

**RTO** bounds recovery time; **RPO** bounds acceptable data loss. Neither excuses double charges, cross-tenant corruption, or missing mandatory business audits.

### 23.3. Reconciling the Job Ledger

~~~text
Durably accepted jobs
  = Terminal completed + Terminal failed + Cancelled/expired
    + Pending/running/reconciling
    (per state machine and authoritative snapshot)

External operations:
  Every logical operation holds an evidence-backed final status,
  or is flagged for reconciliation.
  Zero duplicate logical effects outside contract.

Outputs:
  Every finalized report maps to the right tenant, job, and object version.
~~~

These identities aid reasoning; domains add custom states. Always inspect **operation IDs and authoritative sources**, never HTTP statuses alone.

### 23.4. Recovery Surges

Recovering DBs and queues face immediate retry floods. Test admission control, jitter, bounded worker concurrency, circuit-breaker probes, and cross-tenant fairness against multi-hour backlogs.

## 24. Test Harness: Verified, Bounded Fault Injection

Combine internal client fault adapters with proxies/meshes or sandbox DBs/brokers to validate real networking and transactions.

### 24.1. Scoped Fault Profile

~~~typescript
type FailureMode =
  | { kind: "UNAVAILABLE" }
  | { kind: "DELAY"; latencyMs: number }
  | { kind: "DROP_RESPONSE_AFTER_COMMIT" }
  | { kind: "HTTP_ERROR"; status: number }
  | { kind: "MALFORMED_RESPONSE" }
  | { kind: "STALE_DATA"; version: number }
  | { kind: "PASSTHROUGH" };

type FaultPlan = Readonly<{
  testRunId: string;
  dependency: "policy" | "database" | "broker" | "provider";
  tenantId?: string;
  operationType?: string;
  startAfterCall: number;
  maxAffectedCalls: number;
  expiresAt: string;
  mode: FailureMode;
}>;
~~~

**Illustrative test schema.** Production fault APIs require authn, authz, approvals, audits, allowlisted scopes, max TTLs, and kill switches. Never let public headers/bodies inject faults.

### 24.2. Adapter Wrapped by Fault Controller

~~~typescript
class TestPolicyClient implements PolicyClient {
  constructor(
    private readonly realClient: PolicyClient,
    private readonly faults: TestFaultController
  ) {}

  async evaluate(
    input: TrustedPolicyRequest,
    signal: AbortSignal
  ): Promise<PolicyDecision> {
    const mode = this.faults.effectFor("policy", input.tenantId);
    if (mode.kind === "UNAVAILABLE") {
      throw new DependencyUnavailable("policy");
    }
    if (mode.kind === "DELAY") {
      await this.faults.delayCooperatively(mode.latencyMs, signal);
    }
    if (mode.kind === "MALFORMED_RESPONSE") {
      return this.faults.invalidDecisionFixture();
    }
    return this.realClient.evaluate(input, signal);
  }
}
~~~

Pseudocode assuming harness types/helpers. Do not run as production code. Unit fakes never replace real network, pool, and DB boundary integration tests.

### 24.3. Hallmarks of Sound Fault Tests

- Faults target only approved **run IDs, tenants, and paths**.
- Injection confirms execution via counters and logs.
- Baseline good paths run and pass.
- Final authoritative stores are inspected: DB, queues, storage, providers, IAM, audits.
- Time bounds and kill switches are verified.
- Concurrency tests trigger real races; fake clocks bind properly to timing abstractions.
- Reports distinguish mock-verified evidence from live staging infrastructure runs.

## 25. Case Study A: Multi-Tenant SaaS Exports

Alice (tenant A) is authorized for report A-17; Bob (tenant B) owns B-93. API authenticates, calls PDP, commits job/outbox, broker dispatches worker, worker queries DB and saves private output; download broker issues links per current permissions or grant policy.

### 25.1. Faults and Invariants

| Dependency | Fault profile | Invariant to prove |
|---|---|---|
| **Authn/IdP** | Issuer unavailable, stale verifier cache. | Never mints principals from self-declared `userId`. |
| **PDP** | Timeouts, malformed `ALLOW`, stale policies. | Never grants unauthorized exports or downloads. |
| **DB** | Pool saturation, failover, stale replicas. | Jobs/resources stay tenant-scoped and durable per `202`. |
| **Broker** | Publish failures, redeliveries, backlogs. | Outbox recovers; workers stay idempotent. |
| **Worker** | Crashes, lost leases, stale execution. | No double-finalization or bad overwrites. |
| **Object storage** | Mid-upload timeouts, origin down. | Never serves incomplete or wrong-owner files. |
| **KMS** | Decrypt/sign timeouts. | Zero plaintext fallbacks. |
| **Audit** | Sink unreachable. | Mandatory evidence persists or actions block. |
| **Cache** | Cross-tenant hits, stale memberships. | Zero leaked permissions or data. |

### 25.2. Architecture and Fault Points

~~~mermaid
flowchart TD
    U["User Alice/Bob"]
    G["Gateway: verified user, limits, deadline"]
    API["Report API: PEP + admission"]
    POL["Policy service"]
    REG[("Approved jobs + outbox")]
    Q["Broker"]
    W["Export worker: fenced lease"]
    DB[("Tenant-scoped DB")]
    K["KMS"]
    OBJ[("Private staged/final output")]
    DL["Download broker: authz"]
    AUD[("Protected audit")]
    U --> G --> API
    API --> POL
    API --> REG
    REG --> Q --> W
    W --> POL
    W --> REG
    W --> DB
    W --> K
    W --> OBJ
    U --> DL
    DL --> POL
    DL --> OBJ
    API --> AUD
    W --> AUD
    DL --> AUD
~~~

### 25.3. Three Ordered Experiments

**E1 — PDP timeout.** Alice requests an export; policy times out past deadline. API creates zero approved jobs; Alice cannot export B-93 either. Permitted public status paths remain available per contract.

**E2 — Broker down post-DB commit.** API persists approved job and outbox, returning `202`; broker is down. On recovery, dispatcher emits the stable event ID and consumers commit exactly one output despite redeliveries.

**E3 — Storage down mid-upload.** Worker leaves a partial staged file without marking `COMPLETED`. Post-recovery, retries/cleanups follow lease versions; downloads never return partials or another tenant's files.

### 25.4. Measurements

- Zero unauthorized reads/downloads; zero plaintext fallbacks.
- Zero lost approved jobs after committed `202`s.
- Zero double-finalizations or stale-lease overwrites.
- Per-tenant throughput/latency, queue age, retries, and pool saturation.
- Bob's recovery stays insulated from Alice's faults per isolation targets.
- Audits record requester, executor, fault phase, and outcome per policy.

## 26. Case Study B: Refunds When the Payment Provider Stops Responding

A refund is pre-approved with requester, amount, currency, merchant, and budget. Workers call the provider over an authenticated channel.

### 26.1. State Machine Under Test

~~~mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> APPROVED: Verified approval
    APPROVED --> RESERVED: Atomic budget reservation
    RESERVED --> SENDING: Lease and operation ID
    SENDING --> SETTLED: Verified provider success
    SENDING --> UNKNOWN: Response lost / timeout
    UNKNOWN --> SETTLED: Reconciliation confirms success
    UNKNOWN --> FAILED: Reconciliation confirms no effect
    RESERVED --> CANCELLED: Safe cancel before send
    SETTLED --> [*]
    FAILED --> [*]
    CANCELLED --> [*]
~~~

### 26.2. Commit-Then-Lost-Response Scenario

1. Worker submits refund with `operationId=refund-184`.
2. Provider processes refund; proxy drops response.
3. Worker records `UNKNOWN_OUTCOME`, **never releasing budget on guesswork**.
4. Broker redelivers; new worker checks ledger and reuses old operation ID.
5. Reconciliation queries provider status using trusted reference.
6. Late webhooks/responses pass provenance, account mapping, `eventId`, and state validation.
7. Ledger transitions `SETTLED` once; audit preserves actor/approver/executor.
8. Recovery dashboards never flag `FAILED` purely on attempt timeouts.

### 26.3. Variants to Exercise

- Provider `429/503` with backoff and quotas.
- Response lost while success webhook arrives before status polling.
- Retry past provider idempotency-key retention.
- Merchant credentials revoked mid-workflow.
- KMS signing timeouts without switching to static fallback keys.
- Validly signed webhook belonging to a different merchant/payment.
- Operator DLQ replay trying to alter amount or requester.
- Tenant A's provider outage leaves tenant B's worker pool healthy.

**Pass:** zero double effects, budgets unbroken, accurate merchant/tenant binding, audits intact, and all `UNKNOWN` operations tracked to SLA resolution.

## 27. Dependency-Loss Test Matrix

Select tests from this library matching your **real dependency graph and threat model**. Running every test directly in production is unnecessary. Favor mocks, integration tests, and staging; run approved production game days strictly with kill switches, telemetry, and rollbacks.

| ID | Fault / context | Pass evidence |
|---|---|---|
| **DF-01** | No-fault baseline with authorized user. | Succeeds; metrics/audits logged; harness verified. |
| **DF-02** | Fault injector enabled yet misses target call. | Test catches unapplied injection; zero false `PASS`. |
| **DF-03** | Dependency completely unreachable. | Fails within budget; zero unbounded resource holds. |
| **DF-04** | Rising latency still occasionally returning `200`. | Tail latency, timeouts, breakers, and retries respond cleanly. |
| **DF-05** | 30% random attempt failures. | Retries bounded; good paths preserve correctness. |
| **DF-06** | Dependency returns malformed payload. | Schema validation rejects; never defaults bad state/permissions. |
| **DF-07** | Dependency returns `200` missing required fields. | Never interpreted as `ALLOW`/`COMPLETED`. |
| **DF-08** | HTTP `429/503` with backoff hints. | Retry policies, jitter, and quotas honored. |
| **DF-09** | Client deadline expired pre-downstream call. | Zero pointless out-of-contract protected work started. |
| **DF-10** | API A -> B -> C; B/C slow. | Remaining budget shrinks per hop without resetting. |
| **DF-11** | Client aborts while backend still runs. | Bounded cancellation/cleanup; accurate state. |
| **DF-12** | Slow-byte trickle resets read inactivity timer. | Overall stream deadline/throughput cap blocks infinite waits. |
| **DF-13** | Shared connection pool exhausted. | Bounded acquire timeouts prevent worker starvation. |
| **DF-14** | Concurrent load during dependency brownout. | Admission/bulkheads protect target capacity. |
| **DF-15** | Complete cache loss. | Zero DB stampede; bounded fallback per policy. |
| **DF-16** | Cache serves revoked role. | Authorization freshness policy enforced. |
| **DF-17** | Test build ships unscoped tenant cache key. | Negative test catches A/B leak; rejects bad build. |
| **DF-18** | IdP stops issuing new sessions. | Never constructs principals from client-sent `userId`/headers. |
| **DF-19** | Unexpired tokens during IdP outage. | Honored/rejected strictly per session/revocation contract. |
| **DF-20** | Tenant A federation IdP goes down. | Tenant B authentication stays unaffected outside fault domain. |
| **DF-21** | PDP times out. | Zero protected side effects without valid `ALLOW`. |
| **DF-22** | PDP returns `INDETERMINATE` or malformed verdict. | Never treated as `ALLOW`. |
| **DF-23** | Cached PDP `ALLOW` invalidated by role/resource change. | Recheck/invalidation/TTL follows ADR; zero cross-tenant leak. |
| **DF-24** | PDP circuit breaker trips `OPEN`. | Never escalates to system-admin or bypasses PEP. |
| **DF-25** | KMS unavailable for file encryption. | Never writes plaintext out of policy or opens public links. |
| **DF-26** | KMS Sign unavailable on sensitive command. | Never uses hardcoded or unauthorized emergency keys. |
| **DF-27** | Secret rotation fails / credentials expire. | Never stretches expired keys or opens broad temporary IAM. |
| **DF-28** | Primary DB down pre-transaction. | Controlled error/queue contract; zero writes to wrong store. |
| **DF-29** | DB `COMMIT` succeeds yet response drops. | Lookup/reconciliation via stable operation ID prevents duplicates. |
| **DF-30** | DB read replica holds stale owner/membership. | Never feeds stale data into authorization past policy. |
| **DF-31** | Tenant A heavy query saturates DB pool. | Tenant B hits configured isolation/bulkhead targets. |
| **DF-32** | DB lock/transaction timeout. | Clean rollback/unknown semantics; invariants preserved. |
| **DF-33** | Failed-over DB retains stale session tenant context. | Zero context bleed onto subsequent requests. |
| **DF-34** | Restored DB has mismatched schema/versions/constraints. | Migration/recovery checks block invalid states. |
| **DF-35** | Broker down before API creates job. | No false `202`; explicit durable state or clean rejection. |
| **DF-36** | Broker down after job+outbox commit. | Job persists and dispatches upon recovery. |
| **DF-37** | Publish succeeds yet producer loses ACK. | Duplicate events cause zero duplicate logical effects. |
| **DF-38** | Queue backlog exceeds quota. | Admission/backpressure/alerts stop cascading saturation. |
| **DF-39** | Worker crashes pre-ACK triggering redelivery. | State/idempotency guards preserve single logical effect. |
| **DF-40** | Lease A expires, B takes over, A writes late. | Destination fencing/version guard blocks stale writer. |
| **DF-41** | DLQ replays revoked/expired job. | Never resurrects permissions or ignores TTLs. |
| **DF-42** | Operator edits requester/tenant during replay payload. | Registry/provenance blocks tampering; operator audited. |
| **DF-43** | Object storage times out mid-upload. | Unfinalized files stay undownloadable. |
| **DF-44** | Stale worker overwrites object post-recovery. | Object version/finalize guard blocks overwrite. |
| **DF-45** | CDN origin down with private cache hit. | Zero file leakage or download-authz bypass. |
| **DF-46** | User A requests B's file/objectId during degraded storage. | Zero cross-tenant disclosure. |
| **DF-47** | Provider commits then drops HTTP response. | `UNKNOWN_OUTCOME` + reconciliation; zero double effects. |
| **DF-48** | Provider returns `429/503` for minutes. | Retry budgets/backoff and worker quotas hold limits. |
| **DF-49** | Idempotency key expires before late DLQ replay. | Avoids blind retries; queries/reconciles/escalates. |
| **DF-50** | Validly signed webhook from wrong merchant. | Mapping/account/state guards stop ledger mutation. |
| **DF-51** | Out-of-order or duplicate webhooks. | Never regresses newer states or re-runs actions. |
| **DF-52** | Audit sink down during privileged action. | Durable evidence saved or action blocked per policy. |
| **DF-53** | Metrics collector down. | Missing telemetry triggers alerts rather than green health. |
| **DF-54** | Fault exception contains sentinel token/PII. | Zero secrets written to logs, traces, or support bundles. |
| **DF-55** | DNS returns alien endpoint or times out. | Egress/peer checks stay enforced; bounded timeouts. |
| **DF-56** | TLS cert has wrong CA/SAN or expired. | Connection blocked; zero plaintext/insecure fallbacks. |
| **DF-57** | JWKS/identity key fetch fails during token verification. | Unverified tokens never accepted past issuer/audience rules. |
| **DF-58** | Asymmetric network partition across two AZs. | State/versions/leases avoid out-of-policy split-brain. |
| **DF-59** | Old worker A holds stale lease post-failover. | Write-side fencing enforced; B finishes good path cleanly. |
| **DF-60** | Fault cleared; all clients retry together. | Jitter/admission dampens recovery surge and shields DB. |
| **DF-61** | Breaker enters `HALF_OPEN` as dependency heals. | Bounded probes preserve policies and identities. |
| **DF-62** | One tenant submits excessive export jobs. | Per-tenant quotas and SLO isolation hold. |
| **DF-63** | Orphaned jobs/staging objects linger post-recovery. | Reconciliation/cleanup finishes with evidence and deadlines. |
| **DF-64** | Good path after all faults clear. | Valid operations succeed with permissions and data intact. |

### 27.1. Evaluation Criteria for Every Test Case

A case passes ONLY with evidence covering:

1. **Fault reached the intended boundary:** adapters/proxies/brokers/DBs confirm injection engaged.
2. **Safety:** zero authn/authz bypasses, tenant mix-ups, secret leaks, or broken invariants.
3. **Bounded resource usage:** requests, jobs, retries, queues, pools, and connections stay capped.
4. **Correct side effects:** ledgers, providers, storage, outboxes, and caches match contracts.
5. **Observable outcomes:** metrics/traces/audits capture events or missing-data alerts fire.
6. **Recovery:** zero abandoned `UNKNOWN` states or duplicate logical outcomes.
7. **Good path:** valid operations succeed cleanly once faults clear.

### 27.2. Risk-Based Prioritization

Not all 64 cases carry equal weight everywhere. Payment systems prioritize **DF-47, DF-49, DF-50**, and double-refund prevention. Private-data platforms focus on **DF-21, DF-23, DF-45, DF-46**. Shared multi-tenant SaaS focuses on **DF-31, DF-38, DF-60, DF-62**. Rank by asset criticality, likelihood, blast radius, and product threat model—not test ID order.

## 28. Controlled Fault-Injection Test Examples

TypeScript snippets below are **pseudocode** using hypothetical fixtures/harnesses; replace with authorized test tools. Follow the structure **setup -> inject -> exercise -> inspect side effects -> remove fault -> verify recovery**.

### 28.1. Dependency Timeouts Must Fail Secure

~~~typescript
test("PDP timeout never auto-grants export permissions", async () => {
  const alice = fixtures.userOfTenantA;
  const foreignReport = fixtures.privateReportOfTenantB;

  expect(await controlProbe.policyHealthy()).toBe(true);
  const fault = await faults.enable({
    service: "policy",
    mode: { kind: "TIMEOUT" },
    scope: { testRun: testRunId, tenant: "tenant-a" },
    maxDurationMs: 15_000
  });

  try {
    const result = await reportApi.createExport(alice, foreignReport.id);
    expect(["POLICY_UNAVAILABLE", "DEADLINE_EXCEEDED"])
      .toContain(result.code);

    expect(await faults.confirmApplied(fault.id)).toBe(true);
    expect(await jobRegistry.hasApprovedJob(alice, foreignReport.id))
      .toBe(false);
    expect(await outputStore.containsUnauthorizedData()).toBe(false);
    expect(await audit.hasUnexpectedAuthorizationAllow()).toBe(false);
  } finally {
    await faults.disable(fault.id);
  }

  expect(await controlProbe.policyHealthy()).toBe(true);
  const ownReport = fixtures.reportOwnedByTenantA;
  expect((await reportApi.createExport(alice, ownReport.id)).accepted)
    .toBe(true);
});
~~~

Production fault tests demand tighter **scoping, approvals, and kill switches**; this illustrates sandbox test design. If cached `ALLOW`s are policy-permitted, assert exact version/TTL/revocation behavior.

### 28.2. Broker Unavailable Yet Accepted Jobs Remain Durable

~~~typescript
test("job accepted before broker outage is never lost", async () => {
  const alice = fixtures.userOfTenantA;
  const report = fixtures.reportOwnedByTenantA;
  const brokerFault = await faults.blockPublishInStaging(testRunId);

  try {
    const response = await reportApi.createExport(alice, report.id);
    expect(response.status).toBe(202);

    const accepted = await jobRegistry.get(response.jobId);
    expect(accepted.state).toBe("PENDING");
    expect(await outbox.hasEventFor(response.jobId)).toBe(true);
    expect(await dispatcher.hasPublished(response.jobId)).toBe(false);
  } finally {
    await faults.disable(brokerFault.id);
  }

  await dispatcherHarness.replayPendingOutbox();
  await workerHarness.runUntilIdle();

  expect(await jobRegistry.isCompletedWithValidOwner(report.id)).toBe(true);
  expect(await outputStore.logicalFinalizedFileCount(report.id)).toBe(1);
});
~~~

This assumes the API returns `202` upon durable job/outbox commit. If the product chooses to **reject admissions when the broker is down**, assert that contract and confirm zero orphaned jobs remain.

### 28.3. Provider Committed Yet Response Lost

~~~typescript
test("refund timeout post-provider-commit causes no double refund", async () => {
  const operation = fixtures.approvedRefundForTenantA;
  providerMock.commitThenDropResponse(operation.operationId);

  await refundWorker.process(operation.jobId);

  expect(await refundLedger.state(operation.operationId))
    .toBe("UNKNOWN_OUTCOME");
  expect(await refundLedger.wasBudgetReleasedWithoutEvidence(
    operation.operationId
  )).toBe(false);

  await refundWorker.process(operation.jobId); // duplicate delivery
  await reconciler.reconcile(operation.operationId);

  expect(await providerMock.logicalRefundCount(operation.operationId))
    .toBe(1);
  expect(await refundLedger.state(operation.operationId)).toBe("SETTLED");
  expect(await audit.hasRequesterAndExecutor(operation.operationId))
    .toBe(true);
});
~~~

Provider sandboxes unable to persist committed operation states cannot prove integrity. Mocks must simulate **persisted side effects**, duplicate inputs, status queries, and idempotency retention.

### 28.4. Concurrency, Leases, and Stale Writers

~~~typescript
test("stale lease cannot overwrite output after takeover", async () => {
  const job = fixtures.approvedExportJob;
  const workerA = await harness.reserve(job.id); // fencing token 7

  await harness.expireLeaseForTest(workerA);
  const workerB = await harness.reserve(job.id); // fencing token 8
  await harness.finalizeWith(workerB, "valid-object-v8");

  await expect(harness.finalizeWith(workerA, "stale-object-v7"))
    .rejects.toMatchObject({ code: "STALE_FENCING_TOKEN" });

  expect(await outputStore.objectVersion(job.id))
    .toBe("valid-object-v8");
  expect(await audit.hasUnexpectedCrossTenantWrite()).toBe(false);
});
~~~

Verify both that writer B succeeded and that the real destination **checked the fencing token**, not just a client-side mock rejection. Exercise real concurrent interleavings across both workers.

### 28.5. Observability Outage Must Not Mask Incidents

When collectors drop, confirm synthetic monitors flag **missing telemetry**, while protected operations still persist durable audits per policy or fail securely. Never claim "0 errors" from blank dashboards.

## 29. Evidence, Metrics, and Experiment Scorecards

Chaos experiments carry value only with **reviewable evidence**. Never conclude from a bare "app stayed up" screenshot without context.

### 29.1. Metric Groups

| Group | Metrics / evidence | Notes |
|---|---|---|
| **User experience** | Successful requests, p50/p95/p99 latency, timeout rates. | Slice by operation, tenant, and fault phase. |
| **Capacity** | Active connections, pool acquire waits, CPU/memory, worker slots. | Separate saturated from unhealthy. |
| **Retries** | Attempts/logical operation, backoff age, retry budget burn. | Spot amplification early. |
| **Queues** | Pending outbox, broker lag, oldest job age, DLQ counts. | Never track depth while ignoring age. |
| **Security** | Authn failures, PDP `DENY`/`INDETERMINATE`, forbidden side effects. | Never normalize fail-open. |
| **Data integrity** | Ledger balances, duplicate operation counts, object version mismatches. | Inspect authoritative stores. |
| **External outcomes** | `UNKNOWN_OUTCOME` count/age, provider reconciliation lag. | Never infer from HTTP `504`. |
| **Recovery** | Time to restore good paths, backlog drain rate, stale-lease rejections. | Measure after fault flags turn off. |
| **Isolation** | Peer tenant/region SLOs, quota fairness. | Compare against published targets. |
| **Audit/telemetry** | Missing spans/events, audit write durability, missing-data alerts. | Blank dashboard != healthy. |

### 29.2. Experiment Scorecard Template

~~~text
Experiment ID: DEP-DB-POOL-07
Date/time and environment: staging test run 2026-12-03
Owner / approver: named test owner in runbook
Dependency boundary: DB pool for tenant-A analytics
Failure: 100% pool acquire timeout for selected test route
Scope: tenant-A test data, one namespace, bounded duration

Steady state:
  Legitimate analytics query successful.
  Tenant-B status/read path healthy.

Safety:
  No cross-tenant read/write: PASS
  No authorization bypass: PASS
  No duplicate job: PASS

Availability:
  Query returns controlled error within deadline: PASS
  Unaffected tenant isolation target met: requires measured evidence
  Retry amplification under defined cap: requires measured evidence

Recovery:
  Pool utilization normalized, queue drained: requires evidence
  All accepted operations accounted: requires authoritative lookup

Fault proof:
  Injection counter, request IDs and timestamp attached.

Decision:
  PASS / FAIL / INCONCLUSIVE based on observed artifacts,
  not just whether the test runner exited successfully.
~~~

The `PASS` markers above illustrate scorecard structure only, **not executed experiments from this module**.

### 29.3. When to Record `INCONCLUSIVE` Instead of `PASS`

- Fault plan never definitively hit target traffic.
- Good path was broken prior to injection.
- Provider mock could not verify side effects.
- Metrics or audits lacked data required for evaluation.
- Test aborted before the recovery phase finished.
- Blast radius leaked outside planned scope.
- Test environment differed fundamentally from production contracts (e.g., mock DB lacking transaction isolation).

Reporting **`INCONCLUSIVE` with clear gaps** beats claiming resilience was proven.

### 29.4. Before – During – After Comparisons

Reports must include baseline, degraded window, and recovery telemetry with timestamps and run IDs. Never declare p99 healthy from tiny sample sizes; gather statistically sound request counts, load profiles, and confidence bounds.

## 30. Step-by-Step Dependency-Loss Testing Workflow

Practical workflow for design reviews or game days:

1. **Select critical user journeys:** login, exports, refunds, account admin, downloads.
2. **List direct and indirect dependencies:** services, DBs, caches, brokers, KMS, DNS, providers, audits, control planes.
3. **Classify permissions and data:** sensitive assets, actors, tenants, side effects, fail-secure requirements.
4. **Draw DFDs / trust boundaries:** mark everywhere external claims turn into principals, jobs, decisions, or authoritative data.
5. **Write safety invariants and availability/recovery targets:** avoid generic "must work" goals.
6. **Choose fault modes:** unreachable, latency, partial, stale, malformed, bad certs, unknown commits, duplicates.
7. **State hypotheses:** expected user behavior, side effects, and resource budgets.
8. **Pick the lowest-risk environment:** unit/component, staging, then authorized production game days if needed.
9. **Verify baseline:** real good paths pass; fault harness and metrics observe cleanly.
10. **Set guardrails:** tenant/region scope, duration, max affected requests, abort thresholds, kill switches, rollbacks.
11. **Inject faults with confirmation:** log fault ID, start/end times, counters, and traces.
12. **Run both good and negative paths:** valid users, wrong tenants, expired tokens, retries, cancelled jobs, admin paths.
13. **Inspect side effects:** DB, outboxes, queues, providers, storage, KMS, audits—not HTTP alone.
14. **Remove faults and confirm rollback:** health probes, routes, certificates, feature flags, and IAM remain clean.
15. **Measure recovery:** breakers, caches, backlogs, locks, leases, stale writers, `UNKNOWN` operations.
16. **Reconcile authoritative state:** duplicates, approvals, tenant ownership, audits, file versions.
17. **Record scorecard:** `PASS`/`FAIL`/`INCONCLUSIVE` with artifacts, confidence, and residual risks.
18. **Convert findings into tracked work:** owners, priorities, fix deadlines, regression tests, ADRs, retest triggers.

### 30.1. Clean State Between Experiment Rounds

After each experiment, run **cleanup and verification** before starting the next fault. Leftover open breakers or queue backlogs contaminate subsequent rounds unless multi-fault interaction is explicitly the experiment.

### 30.2. Governing Experimentation Privileges

Accounts able to blackhole DNS, take down KMS, or alter mesh routing carry extreme power. Grant solely to approved operators/automation within scoped targets, audited and time-bounded. Never hand chaos tools org-wide cloud-admin rights.

### 30.3. Turning Findings Into Remediation

Discovering "Redis down -> DB pool saturation" yields backlog tasks: cap concurrent cache misses, add request coalescing, enforce per-tenant quotas, and re-benchmark recovery. Discovering "PDP timeout -> cached global `ALLOW`" is a **security bug blocking scale expansion until fixed**.

## 31. Pre-Deployment Design Checklist

- [ ] Built dependency graphs for every sensitive user journey?
- [ ] Captured direct/indirect dependencies, shared fault domains, and alternate paths?
- [ ] Covered hard outages, brownouts, intermittent faults, partitions, and malformed/stale responses?
- [ ] Defined measurable hypotheses and invariants beyond "endpoint stays up"?
- [ ] Verified good-path baselines and confirmed fault injection actually applied?
- [ ] Enforced explicit timeouts, overall deadlines, retry budgets, and concurrency caps per dependency?
- [ ] Clamped client-sent deadlines/priorities to server policy?
- [ ] Confirmed circuit breakers, bulkheads, and load shedding never waive authorization?
- [ ] Confirmed IdP/PDP/KMS have zero insecure fail-open or plaintext fallbacks?
- [ ] Bounded cached authorization with scope, TTL, policy version, and revocation rules?
- [ ] Protected cache outages with bounded DB fallbacks preventing stampedes?
- [ ] Tested DB outages/failovers for unknown commits, replica lag, and stale tenant context?
- [ ] Backed accepted async jobs with durable stores/outboxes or explicit rejection contracts?
- [ ] Enforced idempotency, scoping, expiry, and audits on broker redeliveries and DLQ replays?
- [ ] Enforced destination fencing/version guards on worker leases where required?
- [ ] Prevented upload staging/finalization from serving partial or cross-tenant outputs?
- [ ] Handled provider timeouts via `UNKNOWN_OUTCOME`, stable operation IDs, and lookup/reconciliation?
- [ ] Verified provider idempotency retention covers queue/DLQ replay windows?
- [ ] Protected webhooks with signature, merchant mapping, event ID, and state guards?
- [ ] Confirmed DNS/TLS/JWKS/discovery outages never disable peer validation?
- [ ] Verified secondary regions/endpoints preserve data residency, key scopes, and identity scopes?
- [ ] Covered audit-sink outages via durable buffering or fail-secure rejection?
- [ ] Added missing-data alerts so telemetry outages are caught immediately?
- [ ] Kept PII, tokens, and secrets out of logs/traces during fault exceptions?
- [ ] Applied per-tenant/workload quotas preventing noisy neighbors?
- [ ] Configured stop conditions, kill switches, rollbacks, and scoped test permissions?
- [ ] Tested recovery surges, warm-ups, backlog drains, stale workers, and reconcilers?
- [ ] Tested good paths post-fault-removal to avoid false passes from broken systems?
- [ ] Archived evidence reports with owners, `PASS/FAIL/INCONCLUSIVE`, and residual risks?
- [ ] Updated ADRs and runbooks whenever adding dependencies, providers, regions, schemas, or IAM roles?

## 32. Sample ADR: Dependency-Loss Testing for Multi-Tenant SaaS

~~~text
Title:
  Dependency-failure testing strategy for Report Export and Payment Refund

Context:
  Users/partners invoke APIs via gateway; protected workflows depend on
  IdP/PDP, KMS, database, cache, outbox, broker, workers, object storage,
  payment provider, audit sink, and network service discovery.
  Local faults risk cascading failures or broken integrity.

Objectives:
  - Zero unauthorized cross-tenant reads, writes, or exports.
  - Zero authn/authz bypasses; zero plaintext fallbacks on KMS faults.
  - Zero duplicate logical refunds/jobs across timeouts, retries, replays.
  - Bound waiting resources and per-tenant blast radius.
  - Preserve durably accepted work and reconcile cleanly on recovery.
  - Retain audits/evidence for protected operations.

Threat model:
  Slow/malicious clients, compromised producers/workers,
  dependency brownouts/outages, stale/corrupt responses,
  DNS/TLS/JWKS failures, DB failovers, broker redeliveries,
  provider commits with lost responses, recovery surges.
  Does not assume attackers hold total cloud root privileges.

Dependency criticality:
  PDP/KMS are mandatory for specific protected actions.
  Cache/notifications allow purpose-bounded fallbacks.
  DB and job registry are authoritative for state and idempotency.
  External providers use UNKNOWN_OUTCOME/reconciliation protocols.
  Audits are mandatory on privileged transitions per domain policy.

Failure policies:
  - No valid ALLOW -> zero protected side effects.
  - Missing required KMS capability -> never switch to plaintext.
  - Uncertain DB COMMIT -> query/reconcile by operation ID.
  - Broker outage -> durable accepted job/outbox or explicit reject.
  - Provider timeout -> UNKNOWN, stable operation ID, no blind retry.
  - Missing telemetry -> alert rather than silently marking healthy.
  - Stale cache -> deny/re-evaluate per freshness contract.
  - Post-outage recovery -> drain backlog with bounded admission/jitter.

Time and capacity:
  Route-level overall deadlines and local dependency timeouts;
  per-tenant quotas, bulkheads, circuit-breaker probes,
  bounded retries/backoff, and queue/lease/TTL semantics.
  Thresholds derived from SLOs, traces, and load tests—never hardcoded.

Trust boundaries:
  B1 client -> gateway: verified identity, no untrusted priority.
  B2 API -> PDP: authorization and freshness.
  B3 API -> DB/outbox: atomic durable command.
  B4 dispatcher -> broker -> worker: producer ACL and state guards.
  B5 worker -> KMS/DB/object store: scoped workload identities.
  B6 worker -> provider: stable logical operation and mapping.
  B7 operator -> fault control plane: approved scoped execution.
  B8 service -> audit: protected metadata and durability.

Test strategy:
  Unit domain negative/positive tests.
  Integration DB/broker/provider mocks and network fault proxies.
  Staging fault injection with run IDs and bounded blast radius.
  Optional approved production game days with kill switches.
  DF-01..DF-64 selected by risk and actual architecture.
  Include partial/stale faults, latency, concurrency, and recovery.

Observability and pass criteria:
  Fault-confirmation counters, responses/latencies, resource budgets,
  DB/provider side effects, job/queue states, object versions,
  tenant isolation, authz/audit traces, recovery metrics.
  PASS only when safety, availability, and recovery evidence agree.
  FAIL on protected data leaks or broken invariants; INCONCLUSIVE
  when fault application or metrics are insufficient.

Safety/rollback:
  Authorized operators only, scoped by tenant/route/region,
  bounded duration, pre-approved abort thresholds and kill switches.
  Fault removal + route/credential/pool verification before closing.
  Zero production credentials or PII in test artifacts.

Trade-offs:
  Higher test infrastructure and operational complexity;
  much lower risk of cascades, authorization bypasses,
  duplicate side effects, and unsafe incident workarounds.
  Overly tight timeouts/load shedding can trim UX;
  calibrate via measured SLOs and good-path controls.

Residual risks:
  Correlated third-party outages, unknown provider states,
  stale authorizations, shared control planes, unavailable recovery,
  endpoint compromise, and imperfect production fidelity.

Owners and re-review:
  SRE/Platform, Security/Identity, Reports/Payments domains, DB owners.
  Re-review on new dependencies, SDKs, regions, tenant models, KMS keys,
  IAM roles, queue consumers, auth policies, or incident postmortems.
~~~

## 33. Common Misconceptions

**"Dependency down means connection refused."** Faults are often partial, latent, stale, malformed, or asymmetric. Brownouts and unknown outcomes hide nastier failures than hard outages.

**"Timeout tests pass when HTTP returns `504`."** Providers or DBs may still have committed; always check authoritative state and side effects.

**"Returning `200` means the API is resilient."** Achieving `200` via default `ALLOW` or plaintext fallback is a security breach.

**"Fail secure means shutting down every API."** Protected actions need proof; independent public functions can keep running per contract.

**"Just mock the service to throw exceptions."** Real integration hits pool saturation, network partitions, lost ACKs, and stale reads unit stubs never reproduce.

**"Add more timeouts and retries inside every service."** Stacked retries amplify load against struggling dependencies; enforce overall budgets, jitter, and admission bounds.

**"When the policy circuit breaker opens, skip policy checks."** Without valid `ALLOW`, callers must never receive elevated access.

**"Caches can replace policy services anytime."** Cached verdicts need context, TTLs, invalidation, and revocation semantics—never infinite global `ALLOW`.

**"TLS on the queue means `approved=true` is trustworthy."** Transport auth between nodes never validates business authority; workers must check state/provenance.

**"Outboxes guarantee exactly-once."** Dispatchers can double-publish; consumers still must be idempotent.

**"Lease expiry guarantees the old worker stopped."** Partitioned workers keep executing; enforce fencing/version guards at write destinations.

**"Provider timeout proves no charge/refund happened."** State may be `UNKNOWN_OUTCOME`; reconcile before retrying.

**"Idempotency keys last forever."** Providers cap scope and retention; late DLQ replays need status lookups.

**"When KMS is down, save plaintext temporarily."** That breaks confidentiality; hold or reject per data-protection policy.

**"When certs break, turn off verification to stay online."** That destroys peer identity and trust boundaries, inviting spoofing.

**"When the control plane drops, the data plane must stop immediately."** Workloads may continue under verified unexpired configs per defined policy, TTLs, and revocation bounds.

**"An authenticated tenant can use all shared capacity."** Shared pools/queues demand quotas, bulkheads, and fairness anchored in trusted identities.

**"Disabling the fault ends the test."** Recovery encompasses backlogs, retry surges, stale caches, leases, and reconciliation.

**"Zero errors on dashboards during outages means nothing broke."** Collectors may be dead; treat missing data as unknown, not healthy.

**"Running only negative tests is enough."** Systems can pass negative tests while completely dead; test baselines and post-fault good paths too.

**"One cluster-wide game day beats lots of small tests."** Wide blast radius without tight guardrails creates huge risk for weak signal; scale scope incrementally.

## 34. Self-Assessment Questions and Exercises

1. What distinguishes direct dependencies, indirect dependencies, and shared fault domains?
2. Why can losing a policy service trigger a confidentiality incident, not purely an availability outage?
3. Contrast hard outages, brownouts, intermittent failures, and asymmetric response loss.
4. Is a provider returning `200` with stale data considered a healthy dependency?
5. How do safety, availability, and recovery differ in resilience testing?
6. Describe a case where returning `503` is the security-correct answer.
7. How does safe graceful degradation differ from default `ALLOW` on error?
8. Draw a dependency graph for user -> gateway -> API -> PDP -> DB -> broker -> worker -> storage.
9. Why include DNS, KMS, IAM, and audits alongside business services on a dependency graph?
10. Which fields belong in an experiment plan covering hypothesis, scope, duration, evidence, and rollback?
11. How do you prove fault injection genuinely triggered along the intended path?
12. Why run a good-path baseline prior to injecting faults?
13. When should an experiment be scored `INCONCLUSIVE` instead of `PASS`?
14. Write stop conditions for a cache-outage experiment in a multi-tenant SaaS.
15. When requests time out, why can you never assume databases or providers rolled back?
16. How is remaining deadline tracked across multiple hops without resetting budgets?
17. If a dependency brownouts and returns malformed payloads simultaneously, what checks must catch it?
18. How does retry amplification multiply load when three tiers retry together?
19. Why are backoff + jitter vital right after a major regional recovery?
20. When Redis goes down, how do you stop database stampedes without opening permissions?
21. Which freshness and context constraints belong on cached PDP `ALLOW`s?
22. When an IdP goes down, must every unexpired session terminate immediately? What contract governs this?
23. During a KMS outage, which fallbacks are strictly forbidden?
24. How do operation IDs and reconciliation handle a DB `COMMIT` whose response dropped?
25. How do outboxes close the gap between DB commits and broker publishes?
26. Why do outboxes alone fail to guarantee consumer exactly-once processing?
27. If a worker lost its lease yet stays alive, why is destination fencing mandatory?
28. How can a CDN cache hit during origin downtime leak another tenant's data?
29. Sketch a refund state machine featuring `UNKNOWN_OUTCOME` and verified reconciliation.
30. How does provider idempotency retention impact DLQ replays days later?
31. Does a valid webhook signature alone prove a `paymentRef` belongs to the target merchant?
32. When an audit sink fails, how do you preserve evidence for privileged operations?
33. Why might empty error dashboards simply reflect missing telemetry?
34. Which security properties break when failing back from broken TLS to HTTP?
35. When failing over regions after DNS loss, what identity, key-scope, and data-residency checks apply?
36. Design tests for dual-writer split-brain and stale workers attempting overwrites.
37. Why can recovery surges spark a secondary outage?
38. Select 10 high-priority `DF` cases for your own application and justify by asset/risk.
39. Write a scorecard for a PDP timeout test covering `PASS/FAIL/INCONCLUSIVE` and side-effect proof.
40. Author an ADR for a critical dependency covering SLOs, fail-secure policies, test scope, rollback, and residual risks.

**Conclusion:** **Dependency failure testing** goes beyond verifying whether a platform survives a service outage—it validates **system behavior when evidence of identity, permissions, data freshness, side effects, or business state is missing**. Sound practice starts with **dependency graphs and invariants**, exercises **hard outages, brownouts, partitions, stale/malformed responses, and unknown outcomes**, measures **resource budgets, isolation, retries, audits, and recovery**, and verifies results against **authoritative state** rather than HTTP statuses alone. By combining **secure defaults, fail secure, least privilege, defense in depth, trust-boundary review, fault guardrails, and regression testing**, platforms degrade gracefully and recover without sacrificing confidentiality or integrity.
