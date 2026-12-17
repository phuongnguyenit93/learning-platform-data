# Trading Off Security Against Performance

> **Chapter:** Security by design  
> **Module:** `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`  
> **Goal:** Apply secure design principles such as least privilege, secure by default, defense in depth, and fail-secure error handling; evaluate architectural decisions before deployment, especially when security measures impact latency, throughput, and resources.

## 1. Why Do Security and Performance Often Create Trade-Offs?

Most security controls consume a share of system resources: authentication requires processing identity data; authorization checks require reading policies; encryption consumes compute; file inspection can demand CPU and I/O; audit logging requires storage. If controls are placed in the wrong spot or implemented expensively, the system can become slow, overloaded, or hard to use. Conversely, stripping controls to gain speed can open unauthorized access paths or amplify damage when a component is compromised.

**Security by design** requires bringing both security goals and performance requirements into architectural decisions early. The right question is not "if we turn on security, will it be slow?", but rather:

> What risk does this control mitigate, what is its measured cost, and is there a way to achieve the same protective objective with lower latency or resource usage?

Trade-offs must consider **normal-load performance**, **behavior under high load**, and **the system's ability to protect itself under abnormal or malicious traffic**. An API that responds very fast when idle yet exhausts resources when flooded with failed authentication requests is not an effective design.

After this lesson, learners will be able to:

1. Identify where security overhead arises in a request flow and distinguish that cost from architectural bottlenecks.
2. Define security requirements that must be preserved alongside measurable performance targets.
3. Propose optimizations such as connection reuse, eliminating redundant queries, resource limits, and asynchronous processing without losing authorization checks.
4. Analyze trade-offs among speed, permission freshness, availability, and data protection levels.
5. Document justified design decisions, residual risks, and verification criteria.

## 2. What to Measure Before Making Decisions

You cannot evaluate a trade-off using vague remarks like "encryption is pretty slow" or "caching is faster." First characterize representative load and define appropriate metrics.

| Aspect | Commonly Used Metrics | Questions to Answer |
|---|---|---|
| **Latency** | End-to-end p50, p95, p99 response times | How many requests exceed user-acceptable latency, even across multiple security steps? |
| **Throughput** | Requests/tasks completed per second | As traffic grows, does the system still execute all required controls? |
| **Resource consumption** | CPU, memory, connections, I/O, bandwidth | Which control drives the main pressure? Are there limits or ways to reuse resources? |
| **Traffic spikes** | Queues, timeouts, rejected requests, recovery time | Does the system degrade under control or lose protective capability? |
| **Security correctness** | False allows/denials, permission revocation delay, log integrity | Do optimizations weaken access rules or forensic capability? |
| **Availability** | Success rate, downtime, throttled requests | How do security controls impact legitimate users? |

**Percentiles are not averages.** p95 = 250 ms means roughly 95% of measured requests have latency not exceeding 250 ms within the observed sample. Never add component p95 values together to claim end-to-end p95; measure the entire request flow.

For example, an internal document-reading service might set hypothetical design targets:

- At **800 requests/second** with representative access distribution: end-to-end p95 **at most 250 ms**, p99 **at most 450 ms**.
- Every document read must authenticate identity and check permissions on the **exact requested document**.
- Do not disclose documents when the authorization check service fails to respond or returns an indeterminate decision.
- Revoked admin access permissions must take effect on sensitive operations per business requirements; caching mechanisms must not implicitly allow access using expired privileges.

These numbers are **hypothetical for instructional purposes**, not universal performance standards. Choosing SLOs must be grounded in business needs, real load, and risk levels.

Here, the authorization check and indeterminate-permission handling are **security invariants**: optimization options must still preserve them. If an option is faster because it skips authorization checks, it does not solve the same design problem and cannot be compared as an equivalent improvement.

## 3. Common Sources of Security Overhead

### 3.1. Authentication, Authorization, and Policy Lookup

A request may need to validate a session/token, identify the caller, look up resource permissions, and evaluate role- or attribute-based policies. Calling a remote policy service repeatedly at every layer can increase latency, especially in multi-service architectures.

**Sensible optimization directions:**

- Verify identity at the appropriate point and propagate a protected context between components; never trust client-supplied identity headers.
- Eliminate duplicate queries, add suitable indexes on policy lookup paths, and batch related checks while preserving exact permission semantics.
- Use caching with keys clearly scoped by **subject, resource, action, and policy context**; define TTLs, invalidation mechanisms, and limits on cached information.
- For especially sensitive operations, consider checking current permission status at an authoritative source rather than relying on potentially stale cached decisions.

**Do not optimize by:** treating a valid token as equivalent to permission to read all resources; reusing user A's `allow` decision for user B; or omitting API permission checks because the UI hid the action button.

### 3.2. Encryption and Trusted Transport Channels

TLS and cryptographic mechanisms carry processing, handshake, key management, and memory overhead. Costs escalate easily when a request traverses too many services, constantly opens fresh connections, or makes unneeded KMS calls on the hot path.

**Sensible optimization directions:**

- Reuse secure connections via connection pooling, HTTP/2, or appropriate multiplexing; use TLS session resumption when supported and securely configured.
- Reduce inter-service hops, batch suitable operations, or restructure data flows.
- Use vetted cryptographic implementations and supported hardware acceleration; measure effectiveness in a realistic deployment environment.
- Consider envelope encryption, key lifecycles, and key-material caching **under an explicit security policy**; weigh key exposure risks, decryption privileges, and revocation.

**Do not optimize by:** disabling TLS, skipping certificate validation, using obsolete algorithms, caching keys indefinitely, or sending secrets over unprotected channels. Measure to locate whether cost comes from handshakes/connections, call counts, or encryption operations themselves.

### 3.3. Data Validation, Content Parsing, and File Inspection

Checking formats, sizes, schemas, content signatures, and malware can consume CPU, memory, or wait time. User-submitted data must generally be treated as **untrusted** at the ingestion boundary, even if already validated in the UI.

**Sensible optimization directions:**

- Check cheap, immediately rejectable conditions early: size, count, timeouts, mandatory structure.
- Cap concurrency, memory, CPU, and processing time for complex files; isolate parsers from high-privilege services.
- For time-consuming inspections, receive files into a **quarantine zone**, scan asynchronously, and transition to publishable state only after passing all checks.

**Do not optimize by:** allowing uninspected files to be downloaded via publishing paths, dropping input limits, or assuming a file-scanning worker catches all malicious content.

### 3.4. Audit Logging and Monitoring

Writing events synchronously at every step can increase latency and I/O. Yet dropping critical events can make incidents untraceable. Logging can also exhaust resources itself or accidentally store secrets.

**Sensible optimization directions:**

- Classify events that must be durably persisted versus routine observability events.
- Use bounded queues, batching, async processing, and durable write paths suited to requirements; protect log integrity and access permissions.
- Define clearly what happens when queues fill up, log stores fail, or connections drop: which requests must be blocked, which can continue, and which alerts must fire.
- Log only necessary data, avoiding tokens, passwords, and unneeded sensitive contents.

An operation requiring **mandatory audit evidence before succeeding** cannot simply shift all logging to a lossy queue for speed. That alters the security property, not merely the implementation.

### 3.5. Rate Limiting, Anti-Abuse, and Resource Isolation

Rate limiting, quotas, timeouts, concurrency caps, and resource partitioning can lower completed request counts during bursts. Yet under attack, they prevent exhausting all CPU, connections, memory, or queues.

Designs must pick suitable rate-limiting keys (per user, API key, tenant, network address, or combinations) so legitimate users sharing an IP are not unfairly penalized. Set distinct limits for login, resource-heavy APIs, admin operations, and routine flows; responses can advise retrying without disclosing sensitive state.

## 4. Four Security Principles Governing Performance Decisions

| Principle | Temptation When Optimizing Performance | Right Design Direction |
|---|---|---|
| **Least privilege** | Grant a service broad read permissions to reduce check counts. | Keep permissions narrow; reduce redundant calls via data optimization, batching, or service structure. |
| **Secure by default** | Make new resources public to avoid checking sharing rules. | Keep private by default; design explicit grants, properly scoped caches, and verified revocation. |
| **Defense in depth** | Skip data-layer authorization checks because the gateway authenticated. | Distinguish authentication from object authorization; retain independent controls that protect against compromise. |
| **Fail securely** | Allow access when the policy service times out to hit SLOs. | Deny operations requiring permission verification, return trackable errors; improve policy service availability properly. |

One principle that directly helps performance is **minimize attack surface**: removing unused endpoints, dropping unneeded input formats, closing out-of-scope admin ports, and reducing service dependencies can simultaneously reduce system load. In these cases, both security and performance improve together.

However, not every requirement has a "better in every dimension" solution. For example, long permission-cache TTLs reduce queries yet widen the window where revoked privileges remain usable. This is a real risk that must be measured, classified per operation, and approved based on business requirements.

## 5. Scenario: Per-User Document Reading API

Suppose an enterprise application lets users view documents by project group. Person A must not read group B's documents. Each document can change owners or have permissions revoked; the system has a dedicated policy service.

```mermaid
flowchart TD
    U["User / client"] --> G["API Gateway: authenticate, rate-limit"]
    G --> D["Document API"]
    D --> P{"Authorized to read this document?"}
    P -->|"Indeterminate / missing data / error"| X["Deny and record failure"]
    P -->|"No"| N["Deny access"]
    P -->|"Yes"| S["Read from data store under service permissions"]
    S --> R["Return document"]
    subgraph C["Authoritative policy service/source"]
        Q["Rules, versions, and revocation state"]
    end
    Q --> P
```

The diagram describes security conditions, not a mandate that every system call a remote policy service over the network on **every** request. Authorization decisions can be optimized or evaluated locally provided correctness, freshness, and trust boundaries remain satisfied.

### 5.1. Comparing Options with Hypothetical Measurements

The development team builds three options in the same environment and runs identical distributions of users, documents, background load, and **800 requests/second**:

| Option | How It Works | End-to-End p95 | End-to-End p99 | Security Issue |
|---|---|---|---|---|
| **A — Remote policy checks at multiple steps** | Each processing step queries permissions independently with duplicates. | 285 ms | 520 ms | Full checks, yet exceeds latency targets. |
| **B — Cache `allow` decisions for 60 seconds** | Skips re-checking until TTL expires; no invalidation mechanism. | 225 ms | 405 ms | Revoked permissions can remain valid up to ~60 seconds; may fail sensitive access policies. |
| **C — Eliminate duplicate queries and reuse connections** | Single object-level permission check at an authoritative point; eliminate redundant queries, use connection pooling and suitable indexes. | 238 ms | 428 ms | Preserves deny-on-indeterminate requirement; must verify via permission and dependency-failure tests. |

The numbers above are **purely illustrative**, not product benchmark results. Design targets are p95 ≤ 250 ms and p99 ≤ 450 ms. In the example, A violates the SLO; B hits latency targets yet must address revocation risk; C meets measurable targets while preserving the stated permission checks.

From A to C, p95 drops by **47 ms** (about **16.5%**) and p99 drops by **92 ms** (about **17.7%**) in the hypothetical test suite. Never extrapolate identical gains under different loads, data, or policy-service failures; re-measure under those conditions.

**Lesson:** Do not trade away access control for speed while optimization paths remain that preserve protection goals. If caching must still be used, design expiration, invalidation, handling of sensitive operations, and behavior when cache states fail.

### 5.2. Permission Caching: Faster, Yet How to Control Freshness?

An authorization cache easily breaks if the key contains only `document_id`: the first permitted reader can cause others to receive `allow`. Even with full keys, caches can still serve revoked permissions.

Conceptual key example:

```text
authorization_cache_key = (
    subject_id,       # verified true identity
    resource_id,      # exact target object
    action,           # read / update / delete
    tenant_id,        # data isolation boundary
    policy_version    # relevant policy version
)
```

This key only illustrates **dimensions to distinguish** and does not guarantee safety in every model. If outcomes depend on object state, time, group membership, location, session attributes, or revocation state, include those factors in evaluation/verification or avoid caching decisions where correctness cannot be ensured.

Three common options:

1. **Do not cache authorization decisions:** suitable when the freshest permission data is needed and cost is acceptable; avoid pointless duplicate queries.
2. **Cache with TTL and invalidation:** suitable for lower-sensitivity operations if bounded staleness is acceptable and invalidation events are monitored. TTL alone is insufficient when business logic requires immediate revocation.
3. **Tier by sensitivity:** use appropriate caching for low-risk content, while requiring live checks against authoritative sources for permission changes, sensitive data exports, or admin actions.

When the authorization service or revocation state is unavailable, never take an expired `allow` entry and treat it as sufficient proof. Denial, retry, error display, and exception-access behavior must be separately designed, controlled, and logged per policy.

### 5.3. Reducing Hops and Avoiding Redundant Checks

A request traversing a gateway, API, document service, policy service, and database can generate many connections and round trips. Consolidating checks into a controlled lookup, reducing hops, and reusing connections should usually be tried before reducing security checks.

However, gateway authentication only proves **who is calling**, not automatically **whether that person has access to document X**. If the document service is later called directly by a worker or another API, the design still needs appropriate authorization boundaries. This is why trust boundaries and assumptions must be documented when passing authentication results between components.

## 6. Under High Load or Dependency Failure

Performance must also be evaluated when attackers intentionally consume resources. A security mechanism that increases validation or decryption cost can become a bottleneck if every malicious request reaches the most expensive code path.

| Scenario | Behavior to Design | What to Verify |
|---|---|---|
| Surge in failed logins | Multi-signal rate limiting; reserve resources for legitimate users; responses do not reveal account existence. | Ensure one shared IP does not lock out excessive legitimate users; system stays stable under spike load. |
| Policy service times out | Deny operations needing indeterminate permissions, return proper errors, cap timeouts/retries, alert. | No path permits access when permission checks fail or return incomplete results. |
| File inspection queue full | Limit new ingestion or hold in a safe pending state; unverified files cannot be published. | Unapproved files cannot be downloaded via alternate endpoints or direct URLs. |
| Database slow | Bounded connection pools, timeouts, and per-tenant/per-task consumption isolation; never drop permission filters for speed. | No cross-tenant data mixing; overload states are monitored. |
| Audit log service fails | Per event classification, pre-decide which actions must halt vs. use durable buffering/shed non-critical features. | Mandatory evidence is never silently lost; retries do not leak secrets. |

A helpful approach is **controlled degradation**: reduce recommendations, defer background tasks, or pause heavy operations while keeping authorization checks and data privacy intact. "Fail securely" does not mean zero service errors; it demands that failures never convert into unauthorized access.

Resource limits must also be placed at the right point. Rejecting an oversized request before decompression or content parsing lowers attack surface and processing cost. Conversely, unbounded queues trying to "never drop requests" can grow memory until the entire system crashes.

## 7. Evidence-Based Architectural Decision Process

A short review workflow usable before deployment:

1. **Define protection goals:** list assets, actors, data flows, and trust boundaries. Clearly state what must never happen, e.g., "users must not read another group's documents."
2. **Define load and SLOs:** specify request types, user/resource distributions, normal and peak load, p95/p99, throughput, and cost caps.
3. **Measure baseline:** gather metrics for the flow with all required controls active; collect traces, CPU/I/O usage, and dependency call counts. Never conclude from a single average measurement.
4. **Locate true cost drivers:** distinguish cryptographic CPU, connection counts, network hops, permission queries, audit I/O, lock contention, or unoptimized data access.
5. **Propose options:** prioritize removing duplicate work, shrinking attack surface, bounding resources, optimizing data access, and offloading work safely to async flows.
6. **Evaluate new risks:** how does each option affect permission freshness, confidentiality scope, failure states, abuse potential, or auditing?
7. **Test representatively:** measure end-to-end under identical load and data conditions; test unauthorized access, permission revocation, dependency failures, cache errors, and overload.
8. **Record decision and residual risk:** lock in the chosen option, rationale, measurements, validity limits, owner, and post-launch monitoring plan.

### Sample Decision Record (Abbreviated ADR)

| Field | Example Applied to Document API |
|---|---|
| **Problem** | p95 for permission checks and document reads exceeds the 250 ms target under representative load. |
| **Security invariant** | Every read must be authorized for the right subject, action, document, and tenant; indeterminate results must deny. |
| **Options** | A: Repeated policy queries; B: 60s `allow` cache; C: eliminate duplicate queries, optimize indexes and connections. |
| **Decision** | Choose C based on measurements and permission revocation requirements. |
| **Trade-offs** | Must maintain pools and indexes; must test policy service failures and cross-tenant document moves. |
| **Pre-release evidence** | Normal/peak load benchmarks, cross-tenant tests, permission revocation, timeouts, identity header spoofing. |
| **Residual risk** | If the policy source fails, legitimate users may temporarily lose access; requires alerting and availability improvements. |
| **Monitoring** | p95/p99, authorization errors, cache ratios (if any), revocation lag, denial rates, resource utilization. |

There is no universal "fixed security cost" across all projects. When load, data structures, service counts, or revocation requirements change, re-measure and update the decision. Speedups from an architectural change must be verified for both **latency/scalability** and **security correctness**.

## 8. Common Reasoning Mistakes

| Misleading Claim | Why Is It Wrong? | Better Question to Ask |
|---|---|---|
| "TLS is slow, so internal traffic doesn't need TLS." | Internal networks still have trust boundaries and eavesdropping/spoofing risks; slowness may come from repeated connection opens. | Have we measured handshake overhead and optimized connection reuse? |
| "Gateway already authenticated, so the service doesn't need authorization." | Authentication does not guarantee object permissions; multiple call paths can bypass the gateway. | Which step checks subject, action, and resource? |
| "Caching every authorization decision will be faster." | Decisions can be served to the wrong user, wrong context, or fail to revoke in time. | How are cache keys, freshness, and invalidation guaranteed? |
| "When auth fails, let traffic through to keep uptime." | Turns a dependency outage into an access vulnerability. | How do we fail securely, maintain auth service availability, and report errors properly? |
| "Async logging is always safe." | Queues can lose mandatory events or grow unbounded. | Are there durable write requirements before completing the transaction? |
| "Measuring average response time is enough." | Averages hide very slow requests and peak-load failures. | How do p95, p99, error rates, and resource usage behave? |
| "Skipping input validation increases throughput." | Malformed data can exhaust resources or cause safety bugs; early checks often avoid bigger downstream costs. | Which conditions can be rejected early and resource-bounded before deep processing? |

## 9. Practice Exercise

**Scenario:** A report-export API containing customer data must achieve p95 under 500 ms at normal load. Reports currently have a p95 of 640 ms. The development team proposes one of three approaches:

- **Option 1:** Drop per-customer access checks and authenticate the caller once at the gateway.
- **Option 2:** Generate the report file asynchronously, keep it in a private store, and issue a download path only after checking permissions by user, customer, and data scope.
- **Option 3:** Pre-cache public download links for 24 hours to avoid permission checks on every download.

Answer:

1. For each option, what are the unauthorized access risks and critical trust boundaries?
2. If choosing Option 2, under what conditions must pending files, export outputs, and download URLs be protected?
3. When the report worker fails or a user has permissions revoked while waiting, how must the system respond?
4. Which metrics must be measured to know the new option is both secure and meets the SLO?

**Analysis hints:**

- Option 1 equates authentication with object-level authorization; if an authenticated caller is not permitted to view that customer, the vulnerability remains.
- Option 3 increases data dissemination risk via URLs and makes revocation hard; a 24-hour public link is not automatically safe just because the export API checked permissions earlier.
- Option 2 can reduce **request-acceptance latency**, yet time-to-report-ready must be measured separately. Check permissions at creation and download, bind download paths to appropriate subject/object/lifetime limits, isolate outputs, and never publish failed files. When permissions are revoked, do not keep granting downloads based on an old decision.
- Required measurements: task-acceptance latency, completion time, p95/p99 per user journey, throughput, CPU/I/O, queue depth, error rates, revocation effectiveness, and cross-tenant test cases.

## 10. Checklist Before Accepting an Optimization

- [ ] Are the risks, assets, principals, and trust boundaries protected by the security measure stated?
- [ ] Is authentication distinguished from authorization by resource, action, and context?
- [ ] Are there SLOs, representative loads, baseline metrics, and post-change metrics?
- [ ] Does the optimization preserve default deny, least privilege, and needed independent controls?
- [ ] Do caches, queues, async jobs, and retry mechanisms have explicit expiration, revocation, and failure policies?
- [ ] Does the service enforce connection, memory, concurrency, timeout, and rate limits suited for abnormal traffic?
- [ ] Has it been tested under unavailable dependencies, anomalous inputs, revoked user permissions, and heavy traffic spikes?
- [ ] Has it been verified that mandatory audit events are still stored completely without leaking information?
- [ ] Are the decision, trade-offs, residual risks, and post-deployment monitoring metrics documented?

**Key takeaway:** Trading off security against performance is an architectural decision-making activity grounded in **risk and measured evidence**. Strive to cut unnecessary implementation overhead while proving that the system still upholds security invariants and fails securely. This forms the foundation for continuing architecture reviews, shrinking the attack surface, and verifying decisions before putting the system into operation.
