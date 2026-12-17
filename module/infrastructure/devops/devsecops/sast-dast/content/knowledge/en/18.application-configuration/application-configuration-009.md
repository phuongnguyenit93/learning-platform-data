# Limits and Special Conditions for Availability-Sensitive Security Tests

In dynamic application security testing (**DAST**), not every check simply "reads data". A search query can trigger a massive database scan; an upload form can launch a file-conversion worker; a timeout check can hold connections open; and a poorly scoped active scan rule can emit numerous requests or mutate data. These actions can degrade **availability** even when the sole intent was uncovering security weaknesses.

This lesson, **"Limits and Special Conditions for Availability-Sensitive Security Tests"**, belongs to the **Application Configuration** chapter of the **DEVSECOPS_SAST_DAST** module. Aligning with module goals, we choose **SAST** to analyze source code, **DAST** to verify running application behavior, confirm findings, handle false alerts, and integrate checks into CI/CD with **Semgrep**, **CodeQL**, and **OWASP ZAP**. For checks carrying availability risk, the foremost requirement is **defining scope, impact budgets, preconditions, and stop triggers before sending a single request**.

This lesson uses only **small quantitative examples, unit-test simulations, or controlled single requests** in authorized local/staging environments. Never run floods, destructive payloads, massive queries, live service exploitation, or disruptive tests.

> **Core message:** A valuable test proves a **security invariant** within approved limits. Causing an outage or overloading a system **is never required** to verify anti-resource-abuse controls.

## Learning Objectives

After this lesson, you will be able to:

1. Identify which DAST checks risk impacting CPU, memory, databases, queues, connections, downstream services, and users.
2. Distinguish **the vulnerability risk being searched for** from **the operational risk caused by the test itself**; classify tests by impact and required approvals.
3. Define **host, operation, principal, fixture, time window, request budget, concurrency, timeout, retry, and side-effect policy** per test run.
4. Establish baselines, monitoring indicators, **stop thresholds, and rollback plans** tailored to the application.
5. Verify rate, size, pagination, complexity, timeout, and quota caps using **near-boundary unit/integration tests** without generating heavy load.
6. Explain when HTTP `429`, `403`, `413`, `503`, or `504` is a helpful signal, and why status codes alone do not prove the system is protected.
7. Structure ZAP usage: favor passive checks; run active rules strictly with approval and well-understood scope/impact.
8. Use Semgrep/CodeQL to pinpoint code paths potentially lacking limits, deadlines, cancellation, or quotas, correlating with runtime behavior.
9. Write reports accurately capturing **verified evidence and untested gaps**, integrating suitable checks into CI/CD.

## 1. What Is Availability and How Is "Impact" Defined?

**Availability** is a service's ability to deliver functionality under the quality, latency, and scope commitments made by the organization. Availability incidents do not require a "total crash".

A test can degrade availability when:
- Legitimate user requests slow past target SLAs.
- CPU, RAM, open connections, or threads/workers are abnormally tied up.
- Database connection pools, queues, or external API quotas are exhausted.
- Partner integrations exceed rate caps or get locked out.
- Background work queues build un-drained backlogs causing prolonged lag.
- Write flows generate excessive records or spam notifications.
- Autoscaling triggers unexpected cloud costs while user UX still suffers.
- Health checks/load balancers mark instances unhealthy, causing cascading failover.

### 1.1. Why Can a Single Request Have Widely Varying Impact?

```mermaid
flowchart LR
    A["Single DAST request"] --> G["Gateway"]
    G --> S["Application"]
    S --> D["Database / cache"]
    S --> Q["Queue / worker"]
    S --> X["External API"]
    D --> O["Latency and connection pools"]
    Q --> W["Backlogs and post-response jobs"]
    X --> C["Quotas, retries, cost, and rate limits"]
```

A fast HTTP response never proves a request is lightweight. For example, `POST /exports` may return `202 Accepted` instantly while spawning a resource-heavy export job in a worker. Always evaluate **both synchronous and asynchronous paths**.

### 1.2. Two Independent Risk Axes

| Axis | Question | Example |
|---|---|---|
| **Security risk to uncover** | Without limits, how severely could the app be abused? | Search API missing `pageSize` cap |
| **Test-induced risk** | What operational harm could the tester's request inflict right now? | Querying huge datasets on a shared DB |

A potential high-impact vulnerability **never automatically authorizes** a high-impact test. Verify guards via unit tests, near-threshold gateway/proxy checks, and separate approval processes for dedicated load testing.

## 2. Do Not Confuse Security DAST with Stress or Load Testing

| Activity Type | Primary Question | Appropriate Execution |
|---|---|---|
| **SAST** | Does code contain unbounded loops/queries or missing timeouts/quotas? | Semgrep, CodeQL, code review, unit tests |
| **Controlled DAST** | Does the deployed build reject a single slightly-over-limit request? | A few single requests, isolated staging, confirming metrics |
| **Integration/contract test** | Do components agree on caps, errors, and cleanup? | Mock/fake backends, test fixtures, assertions |
| **Performance test** | Does a representative workload meet SLOs? | Separately approved plan and dataset |
| **Load/stress/soak test** | How does the system behave under sustained/elevated load? | Dedicated performance program monitored by ops |
| **Chaos/failure injection** | How does the system recover when dependencies fail? | Isolated environment, approved failure injection |
| **Production security check** | Are critical guardrails live in production? | Approved low-impact checks only; prefer passive telemetry |

**This lesson never calls for stress testing.** To test whether `maxPageSize=50` holds, a single `pageSize=51` request on a synthetic dataset or validator unit test answers the first question—zero need for thousands of requests.

### 2.1. "Using DAST" Does Not Mean "Enable Active Scan Everywhere"

In OWASP ZAP, **passive scanning** reads observed traffic; **active scanning** generates mutated requests. Impact depends on **rule, endpoint, data, and environment**, not solely the label "active".

- Passive analysis carries lower risk **once source traffic is generated safely**.
- Spiders/crawlers still issue requests and can trigger actions in poorly designed apps.
- Active input rules can hit APIs repeatedly, mutate state, or trigger costly backends.
- Automated API scans can call POST/PATCH/DELETE unless scoped carefully.
- ZAP cannot inherently know the business side effects of every operation.

Hence **there is no universally safe "enable all" toggle** across targets.

## 3. Classifying Tests by Operational Impact

An internal taxonomy can define five tiers:

| Tier | Test Type | Examples | Minimum Preconditions |
|---|---|---|---|
| **A0 — Static / simulation** | Sends zero live traffic to target | SAST, limit unit tests, timeout mocks | Run on PRs; verify code and policies |
| **A1 — Passive / lightweight reads** | Minimal traffic, strictly safe reads | Reading headers, one valid GET, auth health check | Approved target and account; zero side effects |
| **A2 — Boundary limit checks** | Handful of near-threshold requests | `pageSize=MAX+1`, payload just above lab body cap | Isolated staging, request budget, metrics, owner consent |
| **A3 — State/worker-affecting tests** | Writes data or invokes heavy services | Synthetic upload, sandbox export job, mock timeout test | Explicit approval, fixtures/cleanup, mocked deps, rollback |
| **A4 — Advanced load/failure tests** | Risks severe availability impact | Dedicated stress/soak/chaos injection | **Outside routine DAST**; separate performance/chaos process |

This is a **team-defined training taxonomy**, not an official OWASP or ZAP standard. What matters is agreeing on preconditions before selecting rules.

### 3.1. A Single Rule's Impact Varies by Endpoint

An input-testing rule on an in-memory read endpoint may sit at A1/A2. The identical rule against `POST /pay` jumps to A3/A4 due to side effects and downstream calls. **Assess impact per real operation**, never solely by vulnerability class (SQLi, XSS, SSRF, deserialization…).

### 3.2. HTTP Methods Are Only Hints

`GET` and `HEAD` follow safe semantics by spec, yet buggy apps can still cause side effects on GET. `POST` does not always mutate state if it is a pure validation endpoint. Therefore:
1. Read API contracts and implementations.
2. Ask the owner about side effects.
3. Trace which gateways and workers handle requests.
4. When uncertain, **never assume GET is low-impact solely by method name**.

## 4. Pre-Approval Record Before Availability-Sensitive Tests

A2/A3 checks require an approved **test execution agreement** before starting scanners.

| Field | Required Clarity |
|---|---|
| **Owner / approver** | Who owns the service and holds stop/rollback authority? |
| **Environment** | Local, isolated staging, sandbox, or prod? Any shared resources? |
| **Host/operation scope** | Hosts/paths, HTTP methods, GraphQL operations, roles, tenants |
| **Test objective** | Which invariant to prove: reject over-cap, timeout, queue bound…? |
| **Max request budget** | Total requests, per-operation caps, max concurrency |
| **Execution window** | Permitted window and hard deadline |
| **Data** | Synthetic fixtures, initial state, reset strategy |
| **Dependency scope** | Are DBs, queues, caches, SMTP, payments, webhooks isolated? |
| **Metrics** | CPU, DB latency, queue depth, 5xx, in-flight count, user SLIs |
| **Stop conditions** | Concrete thresholds and who can trigger stops |
| **Cleanup/rollback** | Who verifies restoration and post-run side effects? |
| **Reporting** | Evidence, revision, scan config, exclusions, limitations |

**Do not execute** side-effecting tests without identified owners, scopes, and stop triggers.

### 4.1. A Good Test Plan Explains *Why So Few Requests Suffice*

Example objective: "When `pageSize` exceeds cap 20, requests are rejected before reaching the repository." The plan can consist solely of:
- One valid request `pageSize=20`.
- One over-limit request `pageSize=21`.
- Assertion that repository call count equals 0 on the rejected case.
- One valid `pageSize=1` request afterward confirming system health.

"Firing 1,000 requests to verify rate limits" **is inappropriate** for that objective.

## 5. Safe Environment Preparation: Isolation Matters More Than Recovery

### 5.1. Layer Priority

1. **Validator unit tests:** start no server, touch no DB.
2. **Integration tests with fake/mocked dependencies:** test behavior, timeouts, and controlled retries.
3. **Isolated staging:** synthetic accounts/data, dedicated DBs/queues, sandboxed outbound services.
4. **Shared staging:** strictly low-impact checks with clear owners and limits.
5. **Production:** prefer passive observation/telemetry; never test loads or inject failures.

### 5.2. "Staging" Is Not Automatically Safe

A staging environment on its own subdomain may still:
- Share a database or connection pool.
- Send real emails/SMS.
- Hit real payment gateways.
- Share queues with production workers.
- Touch shared object storage.
- Consume organizational API quotas/licenses/gateways.
- Contend for CPU with co-located cluster services.
- Share cache/Redis namespaces or search indices.

**Verify isolation per dependency**, never by environment name alone.

### 5.3. Component Isolation Matrix

| Component | Safe Testing Condition |
|---|---|
| **Database** | Dedicated test schema/DB, snapshot/reset, connection caps |
| **Queue/worker** | Dedicated test queue, drain/cleanup, max job count |
| **Email/SMS** | Sandbox mailbox/sink; never message real users |
| **Payment** | Mock/sandbox; zero real charges |
| **Webhook** | Internal test receiver; never call external partners |
| **Object storage** | Synthetic bucket/prefix with lifecycle cleanup |
| **Cache** | Test namespace and scoped keys |
| **Search engine** | Small test index; never reindex production |
| **Outbound HTTP/DNS** | Host allowlists and strict egress policies |
| **Observability** | Dashboards tracking test traffic and impact |

If a downstream service cannot be isolated, move the check to **mocks/integration tests** or record **not tested**, rather than quietly breaching scope.

## 6. Establishing a Baseline Before Running DAST

Without a baseline, it is impossible to tell whether latency or 5xx spikes came from your test or from deployments, background traffic, or migrations.

### 6.1. Metrics to Baseline

| SLI / Metric | Purpose | Illustrative Source |
|---|---|---|
| Request success rate | Confirm user features remain healthy | Gateway/app HTTP metrics |
| `5xx` rate | Spot backend failures | Gateway/error handlers |
| Latency p50/p95/p99 | Track responsiveness | Traces/metrics with adequate samples |
| CPU, RAM, GC | Monitor worker runtime | Host/container metrics |
| DB connection pool | Avoid pool exhaustion | DB/client pool metrics |
| DB query latency and slow queries | Catch expensive queries | DB metrics/tracing |
| Queue depth and age | Spot post-response backlogs | Broker/worker metrics |
| Pending / failed jobs | Detect async side effects | Job metrics |
| Thread pool / concurrent requests | Monitor held work | Runtime metrics |
| External API errors/quotas | Protect partners | Dependency telemetry |
| Cache evictions/misses | Detect abnormal load | Cache metrics |
| Storage usage | Catch unexpected uploads/exports | Storage metrics |

### 6.2. Capture Baselines Under Comparable Conditions

When comparing:
- Identical release artifact and representative DB size.
- Matching feature flags.
- No large migrations/batch jobs running.
- Known background traffic and concurrent tests.
- Correlation IDs attached to test requests where possible.
- Staging metrics kept distinct from production SLOs.

Never build a "baseline" from one single request and claim statistical p95 significance. Small smoke tests verify **functional invariants and operational signals at test time**, not system-wide load capacity.

## 7. Request Budgets: Go Beyond Requests Per Second

A DAST budget can be expressed as:

\[
B=(N_{\mathrm{total}},N_{\mathrm{perOperation}},C_{\mathrm{max}},T_{\mathrm{max}},D_{\mathrm{max}})
\]

Where:
- \(N_{\mathrm{total}}\): maximum total requests in the run.
- \(N_{\mathrm{perOperation}}\): maximum calls per operation.
- \(C_{\mathrm{max}}\): maximum concurrent requests.
- \(T_{\mathrm{max}}\): maximum execution duration.
- \(D_{\mathrm{max}}\): maximum permitted work consumption or side effects, where measurable.

**Values are chosen by the owner**, never copied from one fixed default across all apps.

### 7.1. Minimal Boundary-Check Budget Example

For a synthetic read endpoint:
- Max **3 requests**: valid, 1 unit over threshold, recovery check.
- Concurrency = **1**.
- Zero automatic retries.
- Short per-request deadline aligned with staging SLAs.
- No POST/PATCH/DELETE.
- Abort on abnormal responses or side effects.

This example illustrates **budgeting logic**, not universal production numbers. For simple checks, unit tests outperform live HTTP calls.

### 7.2. Cost Budgets Differ from Request Counts

One GraphQL request can cost far more than dozens of lightweight GETs. At just 100 requests/minute:
- Aliases/batching multiply resolver invocations.
- Nested pagination multiplies item counts.
- Single fields can fan out across multiple backend services.
- Sort/filter queries can trigger full table scans.

Combine **request rate + per-operation cost + concurrency + timeouts + backend caps** matched to application architecture.

### 7.3. Batching Can Bypass HTTP Counters

Some GraphQL transports allow HTTP batching, packing multiple operations inside one HTTP request. Rate limiters counting raw HTTP requests miss aggregate work. Limit operations per batch, disable unneeded batching, and calculate aggregate cost server-side.

## 8. Timeouts and Background Work Initiation

Timeouts exist at multiple layers and **do not substitute for one another**.

| Layer | Limit | Notes |
|---|---|---|
| Client/scanner | Total wait time for response | Client disconnecting rarely stops backend work |
| Gateway/load balancer | Connection/upstream deadline | May emit 504 while service keeps running |
| Application request | Per-operation deadline | Must propagate into subcalls |
| Resolver/service method | Per-call timeout | Must clean up resources and handle cancellation |
| Database | Statement/query timeout | Queries may need driver/DB-level cancellation |
| Worker/queue | Job timeout and retries | HTTP 202 may merely start the work |
| External API | Connect/read timeouts, retry budget | Never wait indefinitely |
| CI job | Total job duration and cleanup | Failed workflows must still clean test data |

### 8.1. "Receiving 504" Does Not Mean the System Protected Itself

A gateway emitting `504 Gateway Timeout` may simply mean **the gateway gave up waiting** while a DB query still locks connections. To verify timeout propagation:
1. Use a **fake slow dependency** in local integration tests.
2. Apply a short test-controlled deadline.
3. Verify the resolver/service observes cancellation.
4. Observe in-flight task counts post-deadline.
5. Verify transactions/DB connections clean up cleanly.
6. Run a lightweight follow-up operation proving pools are not leaked.

Never deliberately stall a production DB to test cancellation.

### 8.2. Overly Short Timeouts Also Backfire

If timeouts sit below normal latency:
- Valid requests fail.
- Automatic retries amplify load.
- Clients re-send writes causing duplicates.
- Queues fill with duplicate jobs.
- Circuit breakers trip prematurely.

Deadlines therefore **balance availability against legitimate work** based on SLOs, workloads, and retry semantics.

## 9. Retries, Backoff, and Load Amplification

Transient failures are manageable, yet **multi-layer retries** multiply work exponentially.

```mermaid
flowchart TD
    A["Single original request"] --> B["Client retry"]
    B --> C["Gateway retry"]
    C --> D["Application retry"]
    D --> E["Downstream retry"]
    E --> F["Multiplied execution from one call"]
```

Retrying several times at each layer balloons total work quickly. Never prove this by flooding; **audit retry configs across all layers** and write tests simulating failing dependencies.

### 9.1. Protective Principles

- Enforce **retry budgets** and maximum attempt caps.
- Retry only **genuinely safe** errors and methods per semantics.
- Use exponential backoff and jitter where appropriate.
- Honor `Retry-After` when contracts and architectures allow.
- Require **idempotency keys** or deduplication on retriable write operations.
- Never retry blindly on 429 or exhausted quotas.
- Set stop conditions on consecutive downstream failures.
- Use bulkheads/circuit breakers to isolate degraded dependencies.

**Never retry a payment-creating POST** simply on a "client timeout" without explicit idempotency and transaction invariants.

## 10. Rate Limiting and Quotas: Small Near-Threshold Tests

Rate limits cap action frequency over time; quotas cap resource cost, storage, jobs, or operations per principal/tenant.

### 10.1. Identities Requiring Limits

| Subject | Example Policy | Risk if Missing |
|---|---|---|
| IP or client session | Limit anonymous traffic | Single source floods requests |
| Principal/user | Per-account API limits | Valid account abuses features |
| Tenant/organization | Aggregate quota across accounts | Multiple users in one tenant exhaust shared budgets |
| API key/service identity | Per-integration quota | M2M client impacts whole system |
| Operation | Tighter quotas on export/upload/report | Expensive endpoint starves shared pools |
| Global backend | Connection/concurrency caps | Combined tenants exhaust pools |
| Worker queue | Max queued/in-flight jobs and sizes | Post-response backlogs accumulate |
| Downstream service | Rate/connection caps, circuit breakers | Partner throttling and cost spikes |

### 10.2. Rate-Limit Rejections Differ from Backend Failures

Illustrative response:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 10
Content-Type: application/json

{"error":"rate_limit_exceeded"}
```

Live APIs may use different codes/schemas per contract. **A single 429 does not prove load resilience**, nor prove backend work stopped if handlers queued jobs before checking limits.

### 10.3. Testing Limits Without Heavy Load

In **local unit tests**, use a **fake clock** and tiny counts:
1. Set lab limit to 2 within a synthetic window.
2. Send two calls through the **in-memory** limiter; expect accepted.
3. Send a third call; expect rejection **before** business handler execution.
4. Advance the fake clock past window boundary.
5. Confirm limiter permits calls again per chosen semantics.
6. Test per-user and shared-tenant quotas using fixtures.

This thoroughly tests limiting logic without waiting real minutes or firing hundreds of API requests.

## 11. Request/Body Sizes and File Uploads

Endpoints accepting JSON, multipart uploads, archives, or media risk memory, CPU, and storage exhaustion without size and processing caps.

### 11.1. Multiple Coexisting Limits

- Gateway body byte caps.
- Per-part multipart/file limits and total request caps.
- File count limits.
- Allowed content types and formats.
- JSON array element caps, object nesting depth, field counts.
- **Post-decompression/decoding** size limits, not just compressed wire bytes.
- Parser/decoder time limits.
- CPU/memory caps for conversion/preview workers.
- Storage quotas and retention policies.
- Per-account/tenant quotas on concurrent files and jobs.

### 11.2. Why Testing Body Caps with Huge Files Is Unnecessary

If the lab cap is 1 KiB, test:
- Valid 1,023-byte body.
- Over-cap 1,025-byte body.
- If exact 1,024 bytes is allowed by policy, test the exact boundary too.

Never upload gigabyte files to verify a **1 KiB** limit. Exceeding the boundary by a couple of bytes suffices, paired with telemetry checking **whether the server buffers the entire body before rejecting**.

### 11.3. Compressed Files and Expanded Size

Small compressed archives can expand hugely upon decompression. In exercises, simply:
- Review parser libraries and size/entry limit settings.
- Unit-test a **small lab-built archive** with a few entries against very low thresholds.
- Confirm rejection occurs before exceeding allocation budgets.
- Never build "compression bombs" or test against shared storage.

When file processing uses separate workers, HTTP 200/202 only confirms receipt; inspect worker jobs and cleanup.

## 12. Regexes, Parsers, and Expensive String Processing

Endpoints applying regular expressions, parsers, templates, or transforms to user-controlled inputs can suffer extreme latency on certain inputs—commonly called **ReDoS** when tied to regex backtracking.

### 12.1. DAST Need Not Send Huge Inputs

To evaluate suspicious patterns:
1. Use SAST/code review to locate regexes, engines, and input sources.
2. Analyze pattern structure and backtracking risks statically.
3. Write unit tests with **short, size-bounded strings**, or run dedicated static regex analyzers.
4. Fix patterns, cap input lengths, or swap regex engines where appropriate.
5. Add time-bounded regression tests on tiny datasets.
6. Never send inputs designed to hang workers on shared staging.

### 12.2. Layered Protections

- Cap input lengths and character classes.
- Avoid backtracking-prone regex patterns.
- Use linear-time regex engines where suitable for the use case.
- Enforce processing timeouts and worker caps.
- Apply circuit breakers or queues for costly operations.
- Track dedicated parser/validation latency metrics.

Seeing one slow request **does not confirm ReDoS**; latency could come from DB, caches, network, or unrelated work.

## 13. Database Queries and Pagination: Preventing Unbounded Work

A search endpoint returning few records can still force databases to scan/sort massive tables. For `pageSize`/`limit`:
- Enforce a **default** when omitted.
- Enforce a **server-side** hard cap.
- Apply limits inside the DB query rather than slicing arrays after fetching all rows.
- Reject negative, invalid, or huge `pageSize` values.
- Restrict `sort`/`filter` to allowlisted indexed columns.
- Enforce DB statement timeouts and connection pool limits.
- Prefer cursor pagination and proper indexes for large datasets.
- Offload heavy exports/reports to quota-limited async jobs.

### 13.1. A Controlled Test

Suppose the contract caps `pageSize=20`:
- `GET /search?pageSize=20`: positive control.
- `GET /search?pageSize=21`: expect rejection or clamping **per contract**.
- Verify DB queries/fetched rows via instrumented tests.
- Run a small search afterward confirming no stuck error state.

You do not need millions of rows: if verifying **validation logic**, use tiny fixtures and DB mocks. To measure performance on large data, use a **separately approved performance test**.

## 14. GraphQL Complexity, Depth, Aliases, and Batching

GraphQL concentrates broad query surfaces behind `/graphql`. Limits to inspect:
- Request body/AST node limits.
- Query depth limits.
- Field/alias counts and per-field weights.
- List pagination and nested cardinality.
- Fragment expansion limits.
- HTTP batching and aggregate cost limits.
- Concurrency/cost-aware tenant quotas.
- Resolver timeouts, DataLoader batching, and DB query budgets.
- Per-field/object authorization so unauthorized users cannot trigger expensive resolvers.

### 14.1. Simple Cost Model

Some systems estimate cost as:

\[
C(f)=w(f)+m(f)\sum_{c\in children(f)}C(c)
\]

Where \(w\) is field weight and \(m\) is expected list size. This formula is an **illustrative model**, not a universal GraphQL standard.

To test `maxCost=30` in a lab:
- A query with estimated cost 26 succeeds when authorized.
- A query with estimated cost 31 is rejected **before resolvers run**.
- A shallow query hitting expensive fields can still be rejected.
- Never submit deeply nested queries or thousands of repeated aliases.

### 14.2. Bounded Tests Still Need Backend Metrics

A GraphQL response with `errors` and HTTP 200 may be a **contract-compliant cost rejection**; check error codes and confirm resolvers never ran. Conversely, an HTTP 504 gateway timeout **never proves cost controls worked**.

## 15. Asynchronous Tasks: Email, Exports, Previews, and Workers

A `POST /exports` call can return 202 almost instantly:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json

{"jobId":"export-job-test-1","state":"QUEUED"}
```

Meanwhile, workers may:
- Read large record sets.
- Generate large files.
- Write to object storage.
- Dispatch emails on completion.
- Retry on failures.
- Contend for queue/worker slots with other tenants.

### 15.1. Where Limits Must Apply

| Location | Controls |
|---|---|
| API ingestion | Authz, quotas, idempotency, max items, input validation |
| Queue | Max job count/size, per-tenant quotas, fair scheduling |
| Worker | Concurrency, memory/time budgets, cancellation, retry caps |
| Database | Query/transaction timeouts and indexes |
| Storage | File size, upload bandwidth, retention |
| Notifications | Sandbox sinks; zero real emails during DAST |
| Monitoring | Queue age, dead-letter queues, active jobs, outbox state |

An anti-abuse check **fails** if the API emits 429 yet already enqueued bulk jobs beforehand.

### 15.2. Testing Without Overloading Workers

- Use a **fake queue** to verify max pending jobs.
- Use a **fake worker** with one tiny task to verify deadlines.
- Test idempotency by sending identical test operations twice **in local integration tests**.
- Verify rollback/cleanup upon job cancellation.
- Run **at most one synthetic job** in staging only with owner approval and sandboxing.

## 16. SSRF, Outbound Calls, and Side-Effect Limits

APIs accepting URLs or webhook targets can cause servers to make outbound calls, creating **SSRF** or resource/cost abuse risks. For availability checks, minimum conditions are:
- Target strictly **team-owned test endpoints**.
- Enforce host/port/protocol allowlists and egress blocks.
- Never target internal metadata services, private networks, or out-of-scope third parties.
- Enforce connect/read timeouts and redirect limits.
- Enforce outbound request quotas and circuit breakers.
- Use a synthetic receiver testing one single request in the lab.
- Never use special addresses or target lists for network discovery.

Requests to out-of-scope URLs create both security and operational incidents. **Never use scanners to discover internal networks or force backends to call unauthorized endpoints.**

## 17. Authentication, Lockout, and User Availability

Repeated active checks can trigger:
- Account lockouts or MFA challenges.
- Login throttling.
- Identity provider rate limits.
- Test session logouts/invalidations.
- Shared IP bans or WAF blocks.
- Exhausted token-endpoint quotas.

Using **real accounts or shared IPs** can lock out legitimate users.

### 17.1. Safe Testing Practices

- Create dedicated least-privilege test accounts.
- Cap permitted login/auth attempts.
- Never spray wrong passwords to test lockouts on shared systems.
- Test lockout policies via unit/integration tests with a fake clock.
- If runtime checks are needed, send only a few owner-approved planned requests.
- Never "increase concurrency" to overcome 401/429 responses.
- Stop immediately if test accounts lock or the IdP throttles.

**Auth failures create coverage gaps for authenticated scenarios**, not proof that permissions or resource limits passed.

## 18. Monitoring and Stop Conditions: "Stop Before Causing Harm"

**Stop conditions** must be defined **before** scanning and backed by real enforcement. Never pick arbitrary numbers for every app; base thresholds on baselines/SLOs with owner agreement.

### 18.1. Trigger Matrix

| Trigger | Signal | Action |
|---|---|---|
| **Scope drift** | Host/method/operation outside allowlist | Stop immediately; do not retry |
| **Wrong identity** | Scanner uses wrong principal/tenant | Halt auth tests; re-verify |
| **Budget exceeded** | Counters/deadlines hit approved caps | Stop sending new requests |
| **Unexpected side effects** | Jobs, emails, or records outside fixtures | Stop immediately, check state, clean up |
| **Abnormal 5xx spike** | Exceeds owner-approved operational threshold | Halt active checks, notify owner |
| **Latency/CPU/DB spike** | SLIs/metrics cross chosen thresholds | Stop and investigate impact |
| **Queue backlog** | Job age/depth grows abnormally | Halt write tests and assist draining |
| **Dependency quota warning** | Partner/gateway reports throttling | Halt outbound tests |
| **Lost observability** | Required monitoring metrics/traces vanish | Pause risky test segments |
| **Approved window ended** | Change window expires | Stop and clean up |

### 18.2. Relative vs. Absolute Thresholds

Illustrative examples—**not universal defaults**:
- **Absolute:** "create at most 1 synthetic export job".
- **Relative:** "stop if DB latency exceeds owner-approved baseline".
- **Time-based:** "stop all active tests before the change window ends".
- **Status-based:** "stop immediately and triage upon unexpected 5xx responses".

Relative thresholds can jitter under background traffic; validate with dashboards/owners. Without trustworthy metrics, **do not escalate test tiers**.

### 18.3. Stopping Scanners Does Not Always Stop Effects

After halting new requests, already-started DB queries, queued jobs, or remote calls can keep running. Therefore:
1. Halt new requests.
2. Identify created jobs/transactions.
3. Cancel/drain via supported APIs/permissions.
4. Watch metrics return to baseline.
5. Clean up fixtures and credentials.
6. Record any irreversible tasks.

Never run ad-hoc bulk DB deletes for cleanup without an approved restoration plan.

## 19. Characteristics of an Effective "Kill Switch"

A kill switch may be a pipeline cancel button, ZAP stop command, or harness feature flag. It must:
- **Halt new requests** immediately.
- Be known and operable by on-duty operators.
- Function even if CI disconnects or jobs hang.
- Trigger cleanup/cancellation for created jobs where supported.
- Not depend solely on an impacted dashboard.
- Leave an audit trail: who stopped it, why, when, and which tests remained incomplete.

**Writing `stop_on_failure: true` in YAML does nothing unless the pipeline enforces it.**

### 19.1. Fail Closed When Preconditions Are Missing

If any essential precondition fails, **do not start active tests**:
- Target does not match approved staging.
- Test account/role unverified.
- No request budget defined.
- Monitoring metrics unavailable.
- Write operations lack cleanup/rollback.
- Dependencies still point to production.
- Active rule side effects unknown.

Falling back to passive/source review and logging **deferred** is sound engineering, not ignoring security.

## 20. Boundary Testing: Proving Enforcement Without Load

A limit test requires three parts:
- **Positive control:** valid near-limit request succeeds properly.
- **Negative control:** request exceeding the limit by **one small unit** is rejected.
- **Recovery control:** a small valid request afterward still succeeds.

Example lab upload API capped at 1,024 bytes:
- Upload 1,023 bytes: accepted.
- Upload 1,025 bytes: rejected.
- Upload 64 bytes afterward: accepted.

You may also test exact 1,024 bytes to verify inclusive/exclusive bounds. If the app **clamps** instead of rejecting, document expected clamping per contract rather than demanding 4xx.

### 20.1. Verifying "Rejection Before Costly Work"

Asserting `400` or `413` alone is insufficient. If the server parsed/buffered the whole body into RAM or enqueued a job before failing, the limit fired too late.

In integration tests using fake dependencies:
- Count repository invocations.
- Count queued jobs.
- Count outgoing RPCs.
- Assert counts equal **0** on over-cap inputs.
- Assert zero persisted mutations.

### 20.2. Unit Tests Verify Logic; Runtime Smoke Tests Verify Wiring

Unit tests prove validators work in isolation. A single staging smoke request proves the validator **is wired into the live runtime pipeline**. Both layers complement each other—no heavy load needed to bridge unit to runtime validation.

## 21. Python Lab: Non-Network "Can We Run?" Preflight Gate

The snippet below simulates a **preflight gate** for a DAST plan. It opens no sockets, runs no scanners, and generates zero workload. Numeric limits exist strictly to demonstrate **fail-closed** gating.

```python
# training_scan_gate.py -- unit test model, sends NO HTTP traffic.
from dataclasses import dataclass
import unittest


@dataclass(frozen=True)
class ScanPlan:
    target: str
    approved: bool
    isolated_environment: bool
    valid_test_identity: bool
    observability_ready: bool
    has_side_effects: bool
    cleanup_ready: bool
    external_integrations_sandboxed: bool
    max_requests: int
    max_concurrency: int
    duration_seconds: int


ALLOWED_TARGET = "https://staging.example.test"
REQUEST_BUDGET = 3
CONCURRENCY_BUDGET = 1
DURATION_BUDGET_SECONDS = 60


def check_plan(plan: ScanPlan) -> tuple[bool, str]:
    if plan.target != ALLOWED_TARGET:
        return False, "WRONG_TARGET"
    if not plan.approved:
        return False, "NO_APPROVAL"
    if not plan.isolated_environment:
        return False, "NOT_ISOLATED"
    if not plan.valid_test_identity:
        return False, "INVALID_IDENTITY"
    if not plan.observability_ready:
        return False, "NO_MONITORING"
    if plan.max_requests < 1 or plan.max_requests > REQUEST_BUDGET:
        return False, "REQUEST_BUDGET"
    if plan.max_concurrency != CONCURRENCY_BUDGET:
        return False, "CONCURRENCY_BUDGET"
    if plan.duration_seconds < 1 or plan.duration_seconds > DURATION_BUDGET_SECONDS:
        return False, "DURATION_BUDGET"
    if plan.has_side_effects:
        if not plan.cleanup_ready:
            return False, "NO_CLEANUP"
        if not plan.external_integrations_sandboxed:
            return False, "EXTERNAL_INTEGRATION_UNSAFE"
    return True, "ALLOWED"


def safe_plan(**changes):
    base = {
        "target": ALLOWED_TARGET,
        "approved": True,
        "isolated_environment": True,
        "valid_test_identity": True,
        "observability_ready": True,
        "has_side_effects": False,
        "cleanup_ready": False,
        "external_integrations_sandboxed": False,
        "max_requests": 3,
        "max_concurrency": 1,
        "duration_seconds": 60,
    }
    base.update(changes)
    return ScanPlan(**base)


class ScanPlanGateTests(unittest.TestCase):
    def test_valid_read_only_plan(self):
        self.assertEqual(check_plan(safe_plan()), (True, "ALLOWED"))

    def test_wrong_host_is_blocked(self):
        self.assertEqual(
            check_plan(safe_plan(target="https://other.example.test"))[1],
            "WRONG_TARGET",
        )

    def test_missing_approval_is_blocked(self):
        self.assertEqual(
            check_plan(safe_plan(approved=False))[1],
            "NO_APPROVAL",
        )

    def test_unisolated_environment_is_blocked(self):
        self.assertEqual(
            check_plan(safe_plan(isolated_environment=False))[1],
            "NOT_ISOLATED",
        )

    def test_missing_monitoring_is_blocked(self):
        self.assertEqual(
            check_plan(safe_plan(observability_ready=False))[1],
            "NO_MONITORING",
        )

    def test_request_budget_is_enforced(self):
        self.assertEqual(
            check_plan(safe_plan(max_requests=4))[1],
            "REQUEST_BUDGET",
        )

    def test_concurrency_budget_is_enforced(self):
        self.assertEqual(
            check_plan(safe_plan(max_concurrency=2))[1],
            "CONCURRENCY_BUDGET",
        )

    def test_side_effect_needs_cleanup(self):
        self.assertEqual(
            check_plan(safe_plan(has_side_effects=True))[1],
            "NO_CLEANUP",
        )

    def test_side_effect_needs_dependency_sandbox(self):
        self.assertEqual(
            check_plan(safe_plan(
                has_side_effects=True,
                cleanup_ready=True,
                external_integrations_sandboxed=False,
            ))[1],
            "EXTERNAL_INTEGRATION_UNSAFE",
        )

    def test_sandboxed_write_plan_can_pass_gate(self):
        self.assertEqual(
            check_plan(safe_plan(
                has_side_effects=True,
                cleanup_ready=True,
                external_integrations_sandboxed=True,
            )),
            (True, "ALLOWED"),
        )


if __name__ == "__main__":
    unittest.main()
```

Command for **learners** saving the file locally in a lab:

```bash
python -m unittest -v training_scan_gate
```

Authoring this material **did not execute Python**. The code illustrates **gate logic** only; `"ALLOWED"` in simulation is not real authorization and cannot replace owner sign-off, host verification, dependency checks, or live scanner budget enforcement.

### 21.1. Lab Limitations

- Tests neither ZAP nor real networks.
- Measures neither CPU/latency nor real workers.
- Does not authenticate human approvers.
- Cannot prove live staging isolation.
- Does not enforce request budgets at proxies.
- Cannot abort in-flight requests.
- Does not permit calling routes outside operation allowlists merely because the host matches.
- Cannot replace organizational change-management and runbooks.

Real pipelines require **signed/approved configs**, runtime checks, logging, and **clients/wrappers enforcing counters and stop mechanisms**.

## 22. Backend Limit Simulation Lab: Checking Before Side Effects

Example validator permitting at most 2 pending export jobs in a **fake** queue:

```python
# Small unit test illustration; connects to no real queue.
class FakeQueue:
    def __init__(self):
        self.pending = []

    def enqueue(self, name):
        self.pending.append(name)


def schedule_export(queue: FakeQueue, tenant: str, max_pending: int = 2):
    if len(queue.pending) >= max_pending:
        return {"accepted": False, "reason": "QUEUE_QUOTA"}
    queue.enqueue("export-for-" + tenant)
    return {"accepted": True, "reason": "QUEUED"}


def test_queue_bound():
    q = FakeQueue()
    assert schedule_export(q, "tenant-test")["accepted"]
    assert schedule_export(q, "tenant-test")["accepted"]
    denied = schedule_export(q, "tenant-test")
    assert denied == {"accepted": False, "reason": "QUEUE_QUOTA"}
    assert len(q.pending) == 2
```

This models a **shared queue**, omitting per-tenant quotas, concurrent race conditions, and persistence. It demonstrates the invariant **"reject before enqueue"**—never copy it as a production queue limiter. Production requires atomic transactions/counters and reliable quota resets.

### 22.1. Quota Race Conditions

If two concurrent requests both observe `pending=1` and enqueue simultaneously, the cap of 2 breaks. Test without flooding:
- Use **unit/integration tests synchronizing two workers via a barrier** against a DB/fake queue.
- Verify atomic quota updates.
- Never rely on `if count < MAX` without synchronization where concurrency exists.
- Review retry/duplicate event flows.

Verifying atomicity on live queues/DBs requires scoped, approved tests.

## 23. ZAP: Choosing Test Suites Aligned with Availability Budgets

### 23.1. Start with a Passive-Oriented Baseline

Illustrative command when ZAP provides scripts and targets are authorized:

```bash
# Illustrative only on approved staging.
zap-baseline.py \
  -t https://staging.example.test \
  -J zap-passive-report.json
```

This typically runs bounded discovery/observation and passive checks; **it is not zero-traffic** because spidering/crawling issues requests. Nor does it thoroughly test rate limits, queue quotas, cancellation, or query complexity.

Before running:
1. Verify in-scope hosts and routes/operations.
2. Check which links/forms the spider will hit.
3. Exclude GET routes with side effects.
4. Configure test accounts and session handling where needed.
5. Set max request counts and pipeline/harness stop mechanisms.
6. Protect logs holding cookies/tokens.

### 23.2. Active Scans Need Dedicated Profiles

For ZAP active rules or API scans:
- Inspect the actual **rule IDs and behaviors** enabled in your installed version.
- Exclude rules or requests risking availability without sandboxes.
- Configure **Contexts, include/exclude scopes, scan policies, and target allowlists**.
- Cap rate, concurrency, duration, and strength **using mechanisms supported by your tool version**; add wrapper/gateway controls where missing.
- Never mistake rule "threshold" settings for physical impact caps.
- Keep ZAP away from payments, exports, deletes, or partner URLs.
- Abort if metrics cross thresholds or auth/sessions fail.
- Ensure reports record executed scope and rules, not merely alert counts.

**Never invent ZAP CLI/config option names** assuming the scanner enforces them. Always check docs for your **exact ZAP and add-on versions**.

### 23.3. Partition Jobs Instead of "Scan All"

| Job | Tier | Objective | Boundary |
|---|---|---|---|
| **SAST/Config Review** | A0 | Locate missing limits/quotas/timeouts | Zero target calls |
| **Passive Header/Traffic** | A1 | Observe safe responses | Approved traffic/routes only |
| **Boundary Validator Smoke** | A2 | Test cap+1, mocked timeouts | Tiny request count, synthetic data |
| **Authenticated API Policy Tests** | A2 | Check authz, per-principal quotas | Test accounts, read-only operations |
| **File/Export Sandbox Tests** | A3 | Check worker queue/upload limits | Mocked dependencies, cleanup/rollback |
| **Load/Chaos Program** | A4 | Measure SLOs under load/failure | Separate program outside routine DAST |

A multi-route job must be classified by the **highest-impact permitted route**, never labeled A1 merely because it uses ZAP baseline.

## 24. SAST: Locating Resource-Exhaustion Indicators

During source review, inspect both direct bugs and missing indirect bounds.

### 24.1. Untrusted Sources and Processing Paths to Inspect

| Untrusted Source | Sink / Processing Path | Security Question |
|---|---|---|
| `pageSize`/`limit` | Repository, search service | Are defaults, caps, and real DB LIMITs enforced? |
| JSON body/array | Parser, batch processor | Are body size, element count, and time budgets capped? |
| File upload | Decompress, image/video conversion | Are max decoded size, worker quotas, and cleanup enforced? |
| URL/webhook target | HTTP client, DNS, redirects | Are allowlists, egress rules, timeouts, retry budgets enforced? |
| GraphQL query | Resolver, DataLoader, DB | Are depth/cost/pagination and authorization enforced? |
| Regex input | Pattern match, parser | Are input length caps and safe patterns enforced? |
| Report/export | DB scan, queue, storage | Are quotas, async job caps, and cancellation enforced? |
| Token/login request | Password hashing, IdP | Do lockout/rate limits avoid self-DoS? |
| User-defined filters | DB sort/group/aggregate | Are indexes, query plans, and execution budgets controlled? |

### 24.2. Configuration Smells to Review

- Timeouts set to infinite or omitted relying on unbounded defaults.
- Retry loops lacking max attempts.
- Unbounded batch/queue sizes.
- Pagination APIs skipping max checks.
- Reading entire streams/files into RAM prior to checking size.
- Using parsers allowing unbounded data expansion.
- Calling downstream services inside loops over unbounded items.
- Quotas enforced solely in the frontend or on one of multiple entry points.
- `@Async`/scheduled job spawners lacking per-tenant caps.
- Error handlers swallowing cancellation and continuing work.

These indicators are **analysis leads**, not automatic proof of vulnerabilities. Inspect framework defaults and live execution paths.

## 25. Semgrep: A Heuristic Rule to Review HTTP Clients Missing Timeouts

Availability issues can arise from **outbound HTTP** calls lacking finite deadlines. Example Python `requests` call with `timeout=None`:

```python
import requests

# Needs review because the HTTP client has no finite timeout.
result = requests.get(
    "https://dependency.example.test/status",
    timeout=None,
)
```

A **heuristic** Semgrep rule:

```yaml
rules:
  - id: training.python.review-explicit-no-timeout
    languages: [python]
    severity: WARNING
    message: >-
      HTTP request specifies timeout=None. Verify time budgets,
      retries, and connection-holding risks for this operation.
    metadata:
      category: security
      cwe: ["CWE-400"]
      confidence: LOW
    pattern-either:
      - pattern: requests.get(..., timeout=None, ...)
      - pattern: requests.post(..., timeout=None, ...)
```

**Rule limitations:**
- Misses `requests.get()` omitting `timeout` entirely, which may also lack defaults.
- Misses `Session` aliases, wrappers, or other HTTP libraries.
- Timeouts may be enforced at another layer, so matches are not automatically bugs.
- Matches may reside inside harmless test code unused at runtime.
- Must validate pattern syntax against your live Semgrep version and positive/negative fixtures.
- Measures neither connection counts nor deadline propagation.

Assuming the rule lives at `security/review-timeout.yml`, illustrative scan command:

```bash
semgrep scan \
  --config security/review-timeout.yml \
  --json --output semgrep-timeout.json .
```

Do not treat all matches at equal severity if some belong to mock tests or service-level timeboxes.

### 25.1. Positive and Negative Rule Tests

| Case | Code Snippet | Evaluation |
|---|---|---|
| P1 | `requests.get(url, timeout=None)` | Requires deadline review |
| P2 | Infinite retry wrapper calling HTTP without budget | Advanced rule / manual review |
| N1 | `requests.get(url, timeout=(2, 5))` | Has client timeout; still inspect retries |
| N2 | Client configured with timeout inside wrapper | Potential FP if inspecting bare calls only |
| N3 | Mock fake HTTP client in unit tests | Not a runtime risk |
| R1 | `requests.get(url)` omitting timeout | Missed by the narrow rule above |
| R2 | Java/Spring/WebClient or Node HTTP client | Needs stack-specific rules, not Python rules |

**SAST aids prioritization:** an HTTP call lacking timeouts on a user-triggered path with retries carries far higher risk than an offline maintenance script.

## 26. CodeQL: Analyzing Data and Control Flows

CodeQL can query source across supported languages; detection of missing timeouts, loops, expensive user-influenced queries, or SSRF depends on **query packs, library models, and custom queries**. Never assume built-in security suites catch every DoS or resource-abuse pattern.

Illustrative CLI commands for a Java project using Maven Wrapper:

```bash
codeql database create ./codeql-java-db \
  --language=java-kotlin \
  --source-root=. \
  --command="./mvnw -B -DskipTests compile"

codeql database analyze ./codeql-java-db codeql/java-queries \
  --format=sarif-latest \
  --output=codeql-availability-review.sarif
```

These commands require compatible CodeQL CLI/build tooling and **do not guarantee** specific pagination, queue, or timeout findings.

### 26.1. Questions When Triaging Code Paths

- Can request inputs influence record counts, loop iterations, or durations?
- Are validation/quotas enforced prior to expensive sinks?
- Do alternate routes, jobs, or message consumers bypass checks?
- Do timeouts/cancellations propagate into DBs and downstreams rather than stopping at HTTP clients?
- Can retries multiply work?
- Are queue/job rate caps and tenant isolation present?
- Can shared caches/workers let one tenant impact another?
- Were all modules/libraries actually extracted into the CodeQL database?
- Which release artifact does the finding correspond to?

**Zero findings** is meaningful only alongside known queries and source scope—never blanket proof that availability is protected.

## 27. Impact-Tiered CI/CD Integration

An effective pipeline **never fires heavy load on every PR**, yet still verifies core security invariants.

```mermaid
flowchart TD
    A["Pull request"] --> B["SAST: Semgrep / CodeQL"]
    B --> C["Unit: caps, quotas, timeouts, cancellation"]
    C --> D["Integration: mock DB/queue/downstream"]
    D --> E["Deploy isolated staging matching revision"]
    E --> F["ZAP passive / safe single requests"]
    F --> G{"Active boundary tests approved?"}
    G -- "No" --> H["Record deferred / coverage gap"]
    G -- "Yes" --> I["Small boundary tests + monitoring + stop triggers"]
    I --> J["Cleanup and verify system stability"]
    H --> K["Triage findings and release risk"]
    J --> K
```

### 27.1. Execution Tiers

| Stage | Tests | Why |
|---|---|---|
| **PR** | SAST rules, unit limit tests, fake clocks, mock cancellation | Fast, zero service impact |
| **Integration build** | Gateway/body size, queue quotas, permission guards | Verifies wiring and side effects in sandbox |
| **Staging deploy** | Passive DAST and tiny boundary smoke tests | Verifies runtime configuration |
| **Scheduled** | Approved authenticated API tests, metric reviews | Catches cumulative drift |
| **Pre-release** | Review untested sensitive operations and limit preconditions | Informed risk acceptance/mitigation |
| **Separate load/chaos program** | Measure SLOs under load, failure injection | Dedicated operational workflow |

### 27.2. Never Gate Solely on ZAP Severities

Distinguish:
- **Confirmed vulnerability:** proven policy violation where an endpoint lacks caps/timeouts/quotas.
- **Heuristic SAST alert:** needs code review and runtime checks where fitting.
- **Scanner incomplete:** tool errored, auth failed, routes unreachable, or monitoring absent.
- **Test deferred:** lacked approval or isolation prerequisites.
- **Environment failure:** staging failed pre-test or dependencies were down.
- **Limit working in bounded scenario:** near-threshold test passed; does not prove immunity to all DoS vectors.

Release gates must weigh **severity, scope, evidence, and coverage gaps**, never alert counts alone.

## 28. Descriptive Test Policy YAML

The policy below is **design pseudocode**, not an executable schema for ZAP, GitHub Actions, or GraphQL frameworks. Every condition must map to **real enforced mechanisms** and be verified.

```yaml
# Pseudocode: REQUIRES real scan harness/CI implementation.
availability_sensitive_scan:
  purpose: "verify bounded limits without service disruption"
  owner_approval: required
  environment: "isolated-staging"
  deployment_revision: "record-current-artifact"

  scope:
    host_allowlist:
      - staging.example.test
    operation_allowlist:
      - "GET /api/search"
      - "POST /api/validate"
    excluded:
      - "payments"
      - "production-webhooks"
      - "bulk-delete"
      - "live-email"

  identity:
    principal_alias: "availability-test-user"
    expected_role: "test-only"
    healthcheck_required: true

  budget:
    total_requests: 3
    per_operation_requests: 3
    max_concurrency: 1
    max_duration_seconds: 60
    retries: 0

  safety:
    fake_data_only: true
    dependency_sandbox_verified: true
    monitoring_ready: true
    stop_on_unexpected_5xx: true
    stop_on_unexpected_side_effect: true
    stop_on_missing_metrics: true
    cleanup_required: true

  evidence:
    - "response status and sanitized body"
    - "backend work count for rejected request"
    - "metrics before and after"
    - "execution scope and exact revision"

  report:
    distinguish:
      - "confirmed"
      - "false-positive"
      - "inconclusive"
      - "not-tested"
      - "scanner-failure"
```

**Warning:** `total_requests: 3` illustrates one tiny test, not a universal production default. `stop_on_unexpected_5xx` does nothing sitting in a doc; request caps, timeouts, and stop hooks must be implemented and tested in live pipelines.

## 29. Reading and Triaging Results Accurately

### 29.1. Seeing 429 Is Not "Absolute Safety"

An API returns 429 when exceeding quota. Verify:
- Did 429 trigger **before** creating expensive jobs/DB queries?
- Does the limit apply properly per **principal/tenant**?
- Can another route/operation bypass it?
- Do quota counters hold under concurrency?
- Can legitimate users resume valid actions after the limit window?
- Do retrying clients amplify load upon receiving 429?

You need not test all of these with live traffic; unit tests, config audits, and code reviews answer most.

### 29.2. A 500/503/504 Can Signal Failure, Not Defense

If an over-cap request produces 500, a parser/backend may have crashed before validation ran. Inspect traces and side effects. Never mark "pass" just because the server rejected with some error.

### 29.3. False Positives Require Evidence

Suppose Semgrep flags `timeout=None` inside a unit-test mock excluded from deployment. That can be a **runtime-risk false positive** once file/call-path provenance is confirmed. Yet if production wrappers use identical configs, never close the finding simply because a function name contains "test".

### 29.4. False Negatives Often Stem from Missing Surface

ZAP may raise zero alerts because:
- It crawled only the public homepage.
- It lacked auth to reach search/export endpoints.
- Matching rules were disabled.
- API schemas/operation inventories were omitted.
- No boundary values were sent.
- Post-202 worker execution was invisible.
- Scope silently excluded routes without recording it.

**Zero alerts** never proves zero resource-abuse risks.

### 29.5. Inconclusive and Deferred Are Honest Outcomes

Without isolated staging for exports:
- Record **deferred: safety preconditions unmet**.
- State exactly why it was not tested.
- Recommend mock/integration tests or sandbox provisioning.
- Document owner and residual risk.
- Never report "export resource safety verified".

## 30. Analyzing Typical Scenarios

### Scenario A — Bounded Search Yet Slow DB

`GET /search?pageSize=1` returns one record yet sorts without an index.

**Analysis:** small output size does not guarantee low DB cost. Inspect query plans and indexes with proper tools; unit/integration-test limits while avoiding huge datasets on shared staging.

### Scenario B — GraphQL Depth Cap Enabled

GraphQL allows shallow queries packed with numerous aliases or nested lists.

**Analysis:** depth caps are only one layer. Enforce cost, alias, pagination, and operation quotas; test near-boundary without sending massive queries.

### Scenario C — HTTP 504 After Client Timeout

Gateway emits 504 while the DB connection stays locked for minutes.

**Analysis:** cancellation/deadlines failed to reach the DB. Use a fake slow backend to test propagation and cleanup; never force timeouts in production.

### Scenario D — Export Returns 202 Quickly

The app spawns unbounded file-export jobs.

**Analysis:** short HTTP latency proves nothing about safety. Verify queue quotas, per-tenant caps, worker concurrency, and storage in labs.

### Scenario E — 429 Rate Limit Still Enqueues Jobs

A controller enqueues before checking quota.

**Analysis:** limits trigger too late. Assert `queue depth` stays zero on rejected calls, then fix check ordering.

### Scenario F — Scanner Uses Real Accounts

An active rule fires invalid logins and locks out a support account.

**Analysis:** stop immediately and restore per runbook; next time use dedicated test accounts and mock lockouts. Never let DAST disrupt real users.

### Scenario G — Staging Hits Real Payment Gateways

A payment test endpoint still holds live credentials.

**Analysis:** do not active-scan. Switch to sandboxes/mocks and verify isolation; keep the route excluded until prerequisites are met.

### Scenario H — Huge Upload "Just to Check the Cap"

File cap is 1 KiB, yet a tester plans to upload gigabyte files.

**Analysis:** unnecessary; 1,025 bytes proves validation per policy. Verify the server rejects before buffering/parsing via fake streams/instrumentation.

### Scenario I — Client Timeout Set While Worker Keeps Running

Browser tab closes while server jobs still build files.

**Analysis:** client timeouts do not cancel backend workers. Implement job policies, deadlines, cancellation, and cleanup, and check side effects.

### Scenario J — Multi-Layer Retries

Gateway, client, and app all retry an idempotent call.

**Analysis:** even with modest per-layer caps, total attempts multiply. Enforce end-to-end retry budgets and count total backend calls.

### Scenario K — Per-User Rate Limit Without Per-Tenant Cap

A tenant holds many accounts, each carrying its own quota.

**Analysis:** combined accounts can exceed tenant budgets; add per-tenant quotas or cost budgets per use case. Verify via fake clocks and multiple test principals, never floods.

### Scenario L — DAST Reports 0 Alerts While Metrics Spike

Scanner finishes "clean" while queue depth grows from an export endpoint.

**Analysis:** reports reflect only enabled rules and observed traffic, not hidden side effects. Stop, clean up, correlate metrics/IDs, and withhold clean sign-offs.

### Scenario M — ZAP Active Scan Accidentally Calls DELETE

Imported OpenAPI contains DELETE and active policies omit exclusions.

**Analysis:** risks deleting data. Enforce operation allowlists/exclusions and run strictly in rollback-capable sandboxes; never assume active scans infer business safety.

### Scenario N — Missing Monitoring While Owner Wants Tests

Staging lacks DB/queue metrics, leaving no stop signals.

**Analysis:** fail closed for A2/A3 tests lacking essential observability. Fall back to SAST, unit tests, and instrument monitoring first.

### Scenario O — Request Gets 403 Due to Missing Permissions

A tester sends an expensive query using an unprivileged role and gets 403.

**Analysis:** that tests authz, not cost limits. Test with an authorized principal or run cost validators in unit labs.

### Scenario P — 200 Response Triggers Delayed Side Effects

File-check API returns 200, then workers retry repeatedly and flood queues minutes later.

**Analysis:** inspect async tasks, retry caps, and cancellation. Never judge availability solely by immediate response times.

### Scenario Q — Autoscaling Drives Runaway Costs

Heavy requests trigger scale-out; users do not see immediate 5xx errors.

**Analysis:** availability and **unrestricted resource consumption** include cost dimensions. Enforce request/job/cost caps and budget alerts; never treat autoscaling as a substitute for quotas.

### Scenario R — Backend Healthy While Partner Service Throttles

Outbound HTTP client lacks timeouts/rate controls; partner returns 429.

**Analysis:** add proper retries/backoff, circuit breakers, per-dependency quotas, and sandboxes. Never load-test real partners.

## 31. Practice Exercise: Evaluating a DAST Plan Before Approval

Suppose a Spring Boot system exposes:
- `GET /api/search?pageSize=...`.
- `POST /api/exports`.
- `POST /api/files/preview`.
- `POST /graphql`.
- PostgreSQL, Redis, a worker queue, and an SMTP integration.

Test target is `https://staging.example.test` with account `availability-test-user`, isolated test dataset, and basic dashboards.

### 31.1. Impact Grouping

| Operation | Risk Hypothesis | Preferred Verification | Extra Prerequisites |
|---|---|---|---|
| `GET /api/search` | Unbounded pagination | Unit cap test, single `+1` call | Test dataset / DB metrics |
| `POST /api/exports` | Job quota / worker backlog | Fake queue test | Export sandbox, cleanup |
| `POST /api/files/preview` | Parser / worker cost | Fake parser + tiny file | Storage sandbox, decoded-size cap |
| `POST /graphql` | Depth/cost/alias/batching | Cost validator unit tests | Auth, operation allowlist |
| SMTP notification | Retries / side effects | Mail sink / mock | Zero real emails |

### 31.2. Design Questions

Answer for yourself:
1. Which operations **must not be active-scanned** before isolating workers?
2. Why does `pageSize=MAX+1` suffice for a boundary test?
3. If HTTP returns 429 yet a job lands in the queue, which invariant broke?
4. What simulations can replace live timeout testing?
5. When ZAP cannot reach an authenticated GraphQL operation, what is the status?
6. Which stop triggers should watch DB/queue metrics?
7. If staging sends real emails, what is the safe alternative?
8. What limits, permissions, and fixtures must every finding record?
9. How does SAST guide dynamic testing targets?
10. Does a 0-alert result prove zero availability risk?

### 31.3. Brief Answer Guidance

1. Exports, previews, and any side-effecting write operations must be sandboxed first.
2. The goal is verifying boundary enforcement, not stress-testing under load.
3. Quotas ran too late or lacked synchronization with queue insertion.
4. Fake slow dependencies, fake clocks, cancellable stubs.
5. **Inconclusive / coverage gap**, never pass.
6. DB latency/connections, queue depth/age, and backend error rates.
7. Mock SMTP or a sandbox mailbox sink.
8. Target, principal, operation, budget, revision, expected/actual, and side-effect evidence.
9. Locates missing caps/timeouts/retries to focus DAST checks.
10. No; it only shows scanners raised no alerts within executed scope.

### 31.4. Report Template for Learners to Fill

| Case | Safety Preconditions | Expected Evidence | Actual | Status |
|---|---|---|---|---|
| Search page cap | GET, 3 requests max, synthetic dataset | 20 allowed; 21 handled per contract | Not run | Not tested |
| Export quota | Fake queue, no real SMTP | Over-cap call never enqueues | Not run | Not tested |
| Preview timeout | Fake parser/worker | Deadline propagated, clean teardown | Not run | Not tested |
| GraphQL cost | Unit validator + 1 approved smoke | Over-budget rejected before resolver | Not run | Not tested |
| Outbound retries | Mocked dependency | Attempts stay within retry budget | Not run | Not tested |

Never write "PASS" under `Actual` without real test execution and supporting evidence.

## 32. Technical Report Template for a Verification Run

```yaml
# Illustrative report, NOT a mandatory ZAP schema.
availability_sensitive_scan_report:
  scan_id: "training-example-not-executed"
  status: "not-executed"
  environment: "isolated-staging"
  target: "https://staging.example.test"
  deployment_revision: "record-actual-commit-or-image-digest"
  principal_alias: "availability-test-user"
  owner_approval: "record-approval-reference"

  scope:
    approved_operations:
      - "GET /api/search"
    excluded_operations:
      - "POST /api/exports: worker not isolated"
      - "POST /api/files/preview: parser sandbox missing"

  budget:
    max_requests: 3
    max_concurrency: 1
    timeout_seconds: 60
    retries: 0

  preflight:
    authentication_verified: false
    monitoring_verified: false
    dependency_isolation_verified: false

  evidence:
    boundary_validation: "not tested"
    backend_side_effect_count: "not measured"
    metrics_before_after: "not captured"
    cleanup_status: "not applicable"

  findings:
    confirmed: []
    pending_triage: []
    inconclusive:
      - "All runtime checks deferred pending preflight"

  restrictions:
    load_stress_testing_performed: false
    real_user_data_used: false
    raw_credentials_logged: false
```

This template **intentionally states `"not-executed"`**. In live runs, never pre-fill `preflight: true` or `cleanup: pass` without real evidence. A strong report answers:
- What was tested, with which tools, rules, and versions?
- Against which target, commit, or image?
- Were all preconditions and authorizations met?
- How much of the budget was actually consumed?
- Did side effects or metrics shift?
- Which parts remain **inconclusive**?
- Who owns remediation and retesting?

## 33. Checklist Before, During, and After Availability-Sensitive Tests

### Before Running

- [ ] Explicit owner/approval and authorized testing window documented.
- [ ] Environment hostname/revision verified; zero risk of targeting production.
- [ ] Tests classified A0–A4 by operational impact and business risk.
- [ ] Operation/method allowlists defined, not solely host allowlists.
- [ ] Dedicated least-privilege test accounts, synthetic fixtures, and cleanup mechanisms ready.
- [ ] DB, queues, SMTP, payments, webhooks, and storage verified isolated.
- [ ] Request budget, concurrency, deadlines, retry budget, and hard stops configured.
- [ ] Baselines/metrics monitoring requests and side effects verified active.
- [ ] Rules defined for handling 401/403/429/5xx and inconclusive outcomes.
- [ ] Designated operator ready to halt/recover; verified how kill switches execute.
- [ ] Excluded oversized files/batches/queries or unnecessary load generation.

### During Execution

- [ ] Used strictly near-threshold calls or mocks/unit tests for higher-risk scenarios.
- [ ] Re-verified principal/role/tenant after session refreshes; abort on mismatch.
- [ ] Monitored real request counts, in-flight tasks, timeouts, 5xxs, and side effects.
- [ ] Verified rejected requests neither enqueued jobs nor wrote to DB.
- [ ] Avoided infinite retries and never raised concurrency to "beat" throttling.
- [ ] Aborted immediately on lost metrics, exceeded budgets, or user-impact signals.
- [ ] Never treated 504 as proof backend work aborted.
- [ ] Excluded tokens, cookies, and PII from logs/reports.
- [ ] Enabled only understood, approved active rules within matching policies.

### After Completion

- [ ] Halted new requests and confirmed no unintended test workers/jobs linger.
- [ ] Cleaned up/rolled back fixtures, storage objects, and test sessions per policy.
- [ ] Confirmed metrics/queues/backends stabilized, not merely scanner exit.
- [ ] Reconciled actual vs. expected statuses, side effects, and telemetry.
- [ ] Classified findings into confirmed, false positive, inconclusive, deferred, or scanner error.
- [ ] Documented all untested routes, operations, rules, and roles.
- [ ] Recommended fixes at proper layers: input caps, quotas, permissions, timeouts, retries, queues.
- [ ] Added unit/integration regression tests before repeating DAST.
- [ ] Linked SAST/DAST results to exact artifacts and tool versions.
- [ ] Never declared "DoS-proof" solely because boundary smoke tests passed.

### Key Takeaways

- **Availability risk is two-sided:** app weaknesses being hunted and operational impact induced by the test itself.
- **Safe scope spans host, operation, principal, fixture, dependencies, and request budget**—never merely a staging URL.
- **Near-boundary tests** and **simulations** usually prove validators, quotas, and timeouts without generating heavy load.
- **429, 403, 413, 503, and 504** must be judged alongside API contracts and side effects; status codes alone never prove backend safety.
- **Active DAST/ZAP** demands understanding rules, limits, and kill switches; baseline never means zero traffic.
- **SAST (Semgrep/CodeQL)** locates missing caps/deadlines/retry budgets; **DAST** verifies runtime enforcement within safe bounds.
- **Stop conditions and rollbacks must be actively enforced**, not merely written in docs.
- **Honest reports include coverage gaps and deferred tests**, never turning "0 alerts" into "0 risk".
