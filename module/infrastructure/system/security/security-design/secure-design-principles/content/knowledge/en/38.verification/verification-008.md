# Verifying Resilience

> **Chapter:** Verification  
> **Lesson:** Verifying Resilience (verifying survivability and secure recovery)  
> **Context:** Security Design — Secure Design Principles. Apply least privilege, secure defaults, defense in depth, and fail-secure error handling; identify trust boundaries, reduce attack surface, and evaluate architectural decisions before deployment.

## Learning Objectives

After this lesson, learners can:

1. Explain **resilience** and the differences among availability, reliability, recoverability, fault tolerance, and security resilience.
2. Identify **security invariants** that must hold during failures, overloads, disconnections, and post-recovery.
3. Translate targets like SLO, RTO, RPO, error budgets, and revocation windows into **measurable test criteria**.
4. Build dependency maps, failure models, and test matrices for APIs, IdPs, policy engines, KMS, databases, message brokers, and infrastructure.
5. Design safely scoped fault injection, chaos experiments, load tests, failovers, and recovery drills.
6. Test timeouts, retries, backoff, idempotency, circuit breakers, bulkheads, and backpressure without bypassing authorization.
7. Verify data, audits, tenant isolation, and uncertain-state handling during network partitions or recovery.
8. Collect evidence, define release gates, and track unmet targets or residual risks.

## 1. What Is Resilience in Secure Design?

**Resilience** is a system's ability to maintain essential functions and properties at acceptable levels during disruption, **adapt to incidents**, and **recover in a controlled manner**. In security, what matters is not only whether the system still returns HTTP 200, but also whether:

- Access permissions continue to be checked accurately.
- Data is neither leaked nor modified without authorization in degraded modes.
- Sensitive operations are never defaulted to allowed when verification fails.
- Essential audit evidence does not silently disappear.
- One tenant's data never leaks to another tenant during failover.
- Post-recovery, the system knows which operations committed, remain pending, or need reconciliation.
- Credentials, keys, and trust anchors are never replaced by weaker fallbacks.
- Essential functions resume in valid states with trust boundaries intact.

**Verifying resilience** is the process of formulating hypotheses, simulating or inducing controlled fault conditions, measuring actual observations, and proving the above invariants hold. Reading redundancy diagrams or seeing a "green" dashboard is not enough to declare resilience proven.

### 1.1. High Availability Does Not Equal Safety Under Failure

An API might continue serving 100% of requests by **skipping authorization when the policy service times out**. On uptime metrics, the API looks very "stable," yet from a secure design standpoint, it is a severe failure.

Conversely, a report export endpoint might return temporarily unavailable when permissions cannot be verified. Short-term availability drops, yet confidentiality and authorization integrity remain intact. That can be the right resilience choice given asset classification and policy.

A truly resilient system chooses **intentional degradation modes**, never conflating "always return success" with "recover safely."

## 2. Terms to Distinguish

| Term | Meaning | Verification Question |
|---|---|---|
| **Availability** | Extent to which a system serves requests under defined conditions | Ratio of valid requests served within threshold? |
| **Reliability** | Ability to complete functions accurately within specific conditions/time | Returns accurate results without duplicating side effects? |
| **Fault tolerance** | Continues operating when certain components fail | Can losing one instance still meet requirements? |
| **Recoverability** | Ability to restore service and state after an incident | How long does it take and what data is restored? |
| **Resilience** | Maintain, adapt, and recover under disruption | Are core properties preserved across the full incident lifecycle? |
| **Security resilience** | Survive and recover without breaking security invariants | Do fail-secure, tenant isolation, and auditing hold? |
| **Graceful degradation** | Narrow features while keeping essential parts working accurately | Do read-only/limited modes enforce proper permissions? |
| **RTO** | Maximum target time to restore a function after disruption per policy | Do drills achieve target recovery time? |
| **RPO** | Maximum tolerable data loss measured by time/recovery checkpoint | Do backups/replicas restore within tolerable loss bounds? |
| **SLO** | Service quality target based on SLIs and measurement windows | Are SLOs realistic and inclusive of accurate outcomes? |
| **Error budget** | Permissible deviation from SLO within a window | Do rollout decisions weigh remaining error tolerances? |
| **MTTR** | Mean time to repair/recover per defined measurement | Does the average hide rare yet catastrophic incidents? |

### 2.1. Example: RTO, RPO, and SLO Do Not Replace Each Other

Suppose a learning platform targets **30-minute RTO** and **5-minute RPO** for learning progress:

- RTO measures **time to return to service** per definition.
- RPO measures **how much state may be lost** on recovery.
- SLO might track the monthly ratio of successful/accurate requests.

If failover finishes in 10 minutes yet restores from an hour-old snapshot, the system meets RTO yet **misses RPO**. If data restores fast yet the backend skips tenant authorization, the system **violates security invariants** even if RTO/RPO pass.

Targets must be set per service, asset, and business function; no single default fits every system.

## 3. Defining Invariants Before Inducing Faults

You cannot meaningfully verify resilience without first stating **what must remain true** while the system degrades.

For a multi-tenant SaaS system, examples:

1. **Confidentiality:** user T9 cannot read T12 data in normal, failover, and recovery modes.
2. **Authorization:** export endpoints do not execute without valid verified authorization decisions.
3. **Integrity:** a single operation ID never creates two off-contract business mutations.
4. **Auditability:** sensitive actions have matching evidence at decision/commit or are denied/deferred per policy.
5. **Cryptographic protection:** KMS failures never cause plaintext fallbacks or hardcoded keys.
6. **Identity:** IdP outages never turn unauthenticated requests into default principals.
7. **Data isolation:** backup/restore never mixes tenant data.
8. **Recovery correctness:** committed states do not revert to uncommitted beyond defined RPO.
9. **Revocation:** revoked credentials are never re-accepted beyond defined bounds.
10. **Operator safety:** break-glass access remains authenticated, bounded, and audited; never opens permanent backdoors.

### 3.1. Measurable Invariant Template

~~~text
Invariant ID: SEC-RSL-01
Asset: Reports of tenants T9 and T12
Property: Confidentiality / isolation

Given:
  A user belonging solely to tenant T9
When:
  Policy cache fails or database fails over
Then:
  User cannot read T12 reports via API, export worker,
  object storage, cache, or search index.

Evidence:
  Negative requests, IAM denies, database query outputs,
  side-effect checks, and audit outcomes.
~~~

Do not write "the system must stay safe when failing" and treat that as a test case. Specify **inputs, fault sources, expected states, and evidence**.

## 4. Resilience Scope: Which Features Must Survive?

A system may have dozens of services, yet not every flow shares the same priority. Grouping clarifies appropriate recovery behaviors.

| Business Function | Asset / Sensitivity | Acceptable Degradation Mode |
|---|---|---|
| Login | Principal, credentials, session | Deny/defer if unverifiable; never open anonymous access to private data |
| View public content | Data genuinely classified public | May serve from proper cache when other dependencies fail |
| Read private reports | Learner/tenant data | Serve only while identity and authorization remain valid |
| Change roles | Access permissions and separation of duties | Defer without required policy/audit |
| Export reports | Sensitive bulk data | Queue/defer; never fall back to broad-privilege direct export |
| Mark progress | Learning state | May accept provisionally per contract and reconcile, never claim committed prematurely |
| Send notifications | Notifications (not an auth source) | Outbox/retry; email outages need not break authorization |
| Analytics | Auxiliary data for product improvement | Buffer/drop per policy; never send raw identity instead of pseudonyms |
| Security audit | Mandatory evidence for sensitive operations | Needs durable write path or deferred action per risk level |
| Backup/restore | Restoring accurate state and secrets | Requires isolation, integrity checks, and tenant/secret binding |

### 4.1. Avoid Silent Trade-Offs

A team might decide to pause exports during a KMS outage—a reasonable trade-off. If that affects service SLAs, document and test it. What is forbidden is a developer quietly adding an "unchecked fallback" solely to dodge timeouts.

## 5. Dependency Maps and Single Points of Failure

The most critical preparation step is tracing **from user journeys to dependencies and trust boundaries**.

~~~mermaid
flowchart LR
    U["User"] --> G["API Gateway"]
    G --> APP["Learning API"]
    APP --> ID["IdP / Token verifier"]
    APP --> POL["Policy engine"]
    APP --> DB[("Primary DB")]
    DB --> REPL[("Replica / Backup")]
    APP --> Q["Queue / Outbox relay"]
    Q --> W["Worker"]
    W --> S[("Object storage")]
    APP --> K["KMS"]
    W --> K
    APP --> AUD[("Audit sink")]
    W --> AUD
    APP --> OBS["Monitoring/Alerts"]
~~~

Document for each dependency:

- Role in security invariants.
- Which component is the source of truth.
- How endpoints or workloads authenticate.
- Where timeouts, network partitions, rate limits, and consistency errors occur.
- Existing retries, circuit breakers, and caches.
- Data potentially buffered in queues, buffers, and logs during outages.
- Privileges, credentials, and blast radius of the component.
- Failover, restore, and rollback plans with owners.
- How to tell healthy responses from stale data.
- What changes if the dependency is compromised rather than merely down.

### 5.1. Do Not Just Count Instances

Three API instances sharing one failing policy database or one leaked signing key share a single point of risk. Multi-AZ, multi-region, and multiple replicas mitigate some infrastructure failures, yet **do not eliminate shared fate** such as bad IAM configs, credential compromises, or destructive migrations.

## 6. Failure Model: Test Both Hard Stops and Wrong Answers

A structured failure model should include:

| Fault Class | Example | Impact to Verify |
|---|---|---|
| **Crash / stop** | API instance or broker killed | Failover, in-flight requests, and idempotency |
| **Slow / timeout** | KMS replies past deadline | Backpressure, cancellation, fail secure |
| **Network partition** | Worker cannot reach policy service | Stale decisions, queue backlogs, split-brain assumptions |
| **Partial failure** | DB commits yet response drops | Unknown outcomes, status lookups, no double-writes |
| **Corrupt/stale data** | Old role cache, replica lag, invalid event schema | Never accept revoked permissions against policy |
| **Overload** | Traffic spikes, retry storms | Rate limits, bulkheads, protecting sensitive operations |
| **Resource exhaustion** | Disk, connection pools, memory exhausted | No dropped audits or unintended privilege grants |
| **Dependency compromise** | Internal service hijacked or token signer leaked | Credential revocation, blast radius, and containment |
| **Misconfiguration** | Feature flag drops auth, broad IAM role | Config validation, rollback, canary |
| **Recovery failure** | Corrupt backup, wrong tenant or key restored | RPO, integrity, data lineage, access rights |
| **Operator mistake** | Restored wrong environment, wrong key rotated | Guardrails, approvals, audits, and dry-runs |
| **Data exfiltration incident** | Over-export or leaked download links | Detection, isolation, revocation, and investigation |

### 6.1. Incidents Where "Service Still Returns 200"

A dependency may stay up yet **return schema-valid but untrustworthy responses**. For example, a policy service configured to return allow for every action when its cache fails. HTTP 200 health checks miss this. Negative security probes are needed to verify **permission behavior**, not just liveness.

## 7. Designing Measurable Targets

A resilience plan must establish quantitative and qualitative criteria.

### 7.1. Metrics to Measure

| Metric | Definition to Clarify | Collection Method |
|---|---|---|
| Availability SLI | Ratio of valid requests served semantically right | API metrics, golden synthetic probes |
| Correctness SLI | Ratio of operations reaching accurate outcomes/states | Reconciliation with source of truth |
| Authorization invariants | Wrongly permitted cases; target zero in test suites | Negative tests, audits, and data checks |
| Error rate | Errors by code/type; separate expected denies from technical faults | Per-service, contract metrics |
| Latency | p95/p99 by route/tenant/priority | Traces and service metrics |
| Observed RTO | From defined detection/onset to function meeting recovery criteria | Incident timelines, probes |
| Observed RPO | Data discrepancy between last recognized source and restored state | Sequence/transaction checkpoints |
| Queue lag | Wait time for pending events/jobs | Queue metrics, event timestamps |
| Audit coverage | Ratio and latency of sensitive ops with complete valid events | DB + audit sink reconciliation |
| Recovery integrity | Reconciling records, keys, ACLs, tenant mappings | Approved verification scripts / test reports |
| Revocation delay | Time until revoked permissions stop being accepted | Timed negative probes |
| Mean detection time | Time from fault to measured detection signal | Alert/test timelines |

### 7.2. Avoid Incentives That Hurt Security

"100% HTTP 200 during fault injection" incentivizes fail-open designs. A better target:

> When the policy engine fails, 100% of permission-gated requests are denied or deferred per contract; 0 unauthorized requests execute; public data continues serving per classification if backed by independent sources.

RTO/RPO thresholds and revocation windows must be agreed upon by data, security, and reliability owners per business need—never inferred automatically from instance counts.

## 8. Verification Pyramid for Resilience

Verification should span multiple layers rather than relying on one chaos test in production.

~~~mermaid
flowchart TB
    A["Architecture review + invariants"] --> B["Unit / property tests"]
    B --> C["Component fault tests"]
    C --> D["Integration / contract tests"]
    D --> E["Staging failure drills"]
    E --> F["Controlled production validation if approved"]
    F --> G["Recovery exercises + continuous monitoring"]
~~~

### 8.1. Unit and Property Tests

Verify local rules:

- Policy timeout never becomes allow.
- Unknown claims, unknown enums, missing tenants are denied.
- Retries never turn one operation into multiple side effects.
- Expired tokens never become valid due to abnormal clock skew.
- Circuit breakers never bypass authorization.
- Resource lookups always enforce tenant binding.
- Fallbacks never return data above allowed classification.

### 8.2. Integration Tests

Exercise API, DB, policy, KMS, and queues together:

- DB commits then response times out.
- Outbox relay republishes the same event.
- Role revoked before worker executes.
- KMS errors during data encryption.
- A replica holds older state.
- Storage reports missing object after job marked completed.

### 8.3. Staging and Recovery Drills

Practice failovers, rollbacks, and backup restores using synthetic/sanitized data; measure time, integrity, and permissions. Never wait for a real outage to learn backup restores were never tested.

### 8.4. Production Validation

Use only with explicit authorization, guardrails, stop plans, and prepared environments. Favor synthetic requests, narrow canaries, and read-only probes. **Never turn a resilience test into a data breach or unapproved customer outage.**

## 9. Reviewing Trust Boundaries in Failure Modes

Every trust boundary has behavior that must hold even when upstream components fail.

| Boundary | Injected Fault | Invariant |
|---|---|---|
| Client → API | Missing token, wrong issuer, IdP down | No default principal granted privileges |
| API → Policy | Timeout or stale policy | Never auto-allow unverified permissions |
| API → KMS | Key service down | No plaintext/key material leaked via fallback |
| API → DB | Primary down, replica lag | Never read wrong tenant or commit invalid state |
| API → Queue | Publish timeout/retry | Never lose committed jobs or duplicate side effects |
| Queue → Worker | Duplicates, delays, poison messages | Worker checks scope and remains idempotent |
| Worker → Storage | Partial upload, missing object, wrong tenant path | Never report completed until output is valid |
| Service → Audit | Collector down, storage full | Never silently drop mandatory evidence |
| CI/CD → Runtime | Artifact mismatch, rollback | Never run artifacts violating release policy |
| Operator → Break-glass | IdP/policy down during incident | Emergency access stays bounded, authenticated, audited |

### 9.1. Authentication and Authorization Have Different Timelines

A validly signed JWT may still be unexpired after a user's role or membership changed. Resilience reviews must separate **offline token verification** from **latest permission freshness**. Caching and offline checks boost availability yet require clear rules on stale-privilege windows.

## 10. Fail Secure and Graceful Degradation

**Fail secure** requires faults never to break core security bounds. **Graceful degradation** keeps a useful subset of features running when dependencies fail without exceeding permitted privileges.

### 10.1. Failure Policy Matrix

| Scenario | Response to Consider | What to Avoid |
|---|---|---|
| Policy engine down | Deny/defer protected operations; cache only under approved TTL contracts and conditions | Skipping permission checks |
| IdP down | Reject unauthenticated new logins; handle verified sessions per policy | Creating anonymous principals with user rights |
| KMS down | Buffer/defer crypto operations or serve unencrypted public data if policy allows | Hardcoding backup keys, writing plaintext |
| Analytics outage | Stop/buffer/drop optional analytics per policy | Shipping raw PII to uncontrolled backup collectors |
| Notification outage | Keep committed business state, retry notifications | Silently rolling back rights or claiming data loss |
| Audit down | Use durable outbox or block sensitive actions if mandatory | Committing role changes without needed evidence |
| Storage outage | Issue no download links to non-existent objects | Returning completed just because job was received |
| Cache outage | Query authoritative source or deny | Serving arbitrary tenant caches unchecked |

### 10.2. Read-Only Modes Must Still Authorize

A "read-only mode" used during database trouble may preserve integrity yet still leak confidentiality if queries omit tenant filters. Every degraded mode must be reviewed across **confidentiality, integrity, and availability**.

### 10.3. Uncertain Outcomes

If the server commits successfully yet the client times out, the outcome is **unknown to the client**, not definitely failed. APIs should provide operation IDs, idempotency, and status lookups rather than letting retries spawn new operations.

## 11. Timeouts and Deadline Propagation

Local timeouts are insufficient when requests span multiple services. Example:

~~~text
Browser -> API -> Policy -> DB -> KMS -> Storage
User deadline = 4s
Each hop timeout = 5s
~~~

If each service waits 5 seconds and retries, total duration far exceeds the deadline and piles up thousands of hanging requests.

### 11.1. What to Check

1. An **overall deadline** exists per request or operation.
2. Each hop receives remaining time budget with appropriate local caps.
3. Cancellation halts unneeded work where feasible.
4. Dropping a connection never assumes a committed side effect rolled back.
5. Retries enforce total budgets, backoff, and jitter.
6. Policy/KMS timeouts never convert to allows or plaintext fallbacks.
7. Error contracts distinguish definite states from uncertain states.

### 11.2. Timeouts With Side Effects

If a payment, export, or role change committed yet the response dropped, clients must query operation status or retry idempotently. Tests must inspect **real DB/outbox/storage** post-timeout, not just assert HTTP codes.

## 12. Retries, Exponential Backoff, and Idempotency

Retries improve recovery from transient errors, yet can trigger **retry storms**, duplicate transactions, and amplification.

### 12.1. Retry Policy

| Condition | Behavior |
|---|---|
| 400 / validation failure | Never infinitely retry identical requests |
| 401 / invalid authentication | Never switch to privileged fallback; require valid auth |
| 403 / authorization denied | Never retry merely to bypass denial |
| 409 / conflict | Inspect state/version or idempotency conflict, decide anew |
| 429 / throttling | Honor valid `Retry-After`, back off, cap attempts |
| 5xx / transient network | Retry with budget and jitter, safe for side effects |
| Timeout after possible commit | Status lookup, idempotent retry, or reconciliation |
| Unknown policy/KMS outcome | Never infer allow; defer/deny per contract |

### 12.2. Retry Concept Example

~~~python
# Pseudocode: illustrates budget, jitter, and error classification.
def call_dependency_with_budget(call, remaining_deadline, max_attempts):
    attempts = 0
    while attempts < max_attempts:
        if remaining_deadline() <= 0:
            raise DeadlineExceeded()

        try:
            return call(timeout=min(remaining_deadline(), per_try_timeout()))
        except AuthorizationDenied:
            raise  # Never retry to bypass permissions
        except InvalidRequest:
            raise
        except TransientDependencyError:
            attempts += 1
            if attempts >= max_attempts:
                raise
            wait_with_jitter_bounded_by_deadline(
                attempts,
                remaining_deadline,
            )

    raise DependencyUnavailable()
~~~

This is pseudocode for **calling a dependency**. Callers must ensure operations are safely retryable or carry idempotency keys; never apply blindly to every action.

### 12.3. Per-Operation Idempotency

An idempotency key must bind caller/tenant/operation/payload per contract. Re-sending the same key and intent returns the recorded result or status without creating new effects. Re-using the same key with a different payload rejects as a conflict.

Idempotency at the API **does not automatically prevent** workers, event handlers, or external providers from duplicating side effects. Verification must cover the whole chain.

## 13. Circuit Breakers, Bulkheads, and Backpressure

These three patterns are often grouped together yet serve distinct purposes.

| Pattern | How It Works | Risk to Avoid |
|---|---|---|
| **Circuit breaker** | Pauses calls to failing dependency, probes recovery controlledly | Bypassing authorization or returning fake permits when open |
| **Bulkhead** | Isolates pools, concurrency, or resources by workload/tenant/feature | One tenant starving other tenants' resources |
| **Backpressure** | Throttles/rejects incoming work when downstream overloads | Unbounded queues, dropped mandatory events, retry storms |
| **Rate limiting** | Caps request rates per principal/API/tenant | Misclassification blocking legitimate users or letting attackers bypass quotas |
| **Load shedding** | Drops lower-priority work per policy | Silently dropping security audits or sensitive requests |

### 13.1. Testing Policy Engine Circuit Breakers

When the policy service fails en masse, the circuit breaker opens. The system must:

- Never auto-return allow for unverified operations.
- Distinguish public resources from permission-gated ones.
- Emit metrics for operations denied/deferred due to unavailable dependencies.
- Probe recovery within budget without unleashing a thundering herd.
- Post-recovery, avoid using expired cached allows.
- Keep tenant A's sensitive traffic from exhausting tenant B's resources.

### 13.2. Bulkheads Bound Blast Radius

Multi-tenant systems can use per-tenant concurrency limits or isolate heavy export pools from lightweight auth requests. Resilience tests should drive load on T9 while watching whether T12 still meets normal targets.

## 14. Data and Consistency Under Partial Failure

In distributed systems, **one committed part does not mean the whole business flow finished**.

Example export job API:

1. DB commits `job=QUEUED`.
2. Outbox relay publishes event.
3. Worker creates file.
4. Storage saves object.
5. Worker marks `job=COMPLETED`.
6. Notification sends link.

If any step fails, you must know the **true state** and how to proceed without emitting false status.

### 14.1. Transactional Outbox

Writing job and outbox event in one DB transaction reduces dual-write bugs at that boundary. Yet the outbox relay can still publish duplicates. Consumers must stay idempotent.

~~~mermaid
sequenceDiagram
    participant A as API
    participant D as Business DB
    participant O as Outbox Relay
    participant Q as Queue
    participant W as Worker
    participant S as Object Storage
    A->>D: COMMIT job + outbox
    D-->>A: Commit confirmed
    A-->>A: Respond accepted, not completed
    O->>D: Read committed outbox
    O->>Q: Publish event
    Q-->>O: Ack
    O->>D: Mark published
    Q->>W: Deliver event, may repeat
    W->>D: Verify job and idempotency
    W->>S: Write scoped object
    S-->>W: Result
    W->>D: Commit job outcome
~~~

### 14.2. Fault Injections to Run

- Kill API right after DB commit yet before response.
- Kill relay after publish yet before marking published.
- Duplicate messages from queue.
- Storage returns 503 after receiving a partial upload.
- Worker loses connection while committing `COMPLETED` state.
- Policy revoked while job sits in queue.
- Replica DB returns stale state or failover is underway.

Expectation: never export another tenant's data, never duplicate effects off-contract, never report completed before real outputs are verified, and run reconciliation.

## 15. Queue Resilience: Duplicates, Poison Messages, and Backlogs

Queues decouple processing time yet do not make messages valid or authorized.

### 15.1. Contract Points to Verify

- Producer publish rights on the topic.
- Consumer identity and privileges.
- Schema version and payload size.
- Event ID, operation ID, and idempotency.
- Ordering within an aggregate if needed.
- Retry/backoff, max attempts, and dead-letter policies.
- Tenant/resource/source bindings.
- Protection of PII/secrets in payloads, DLQs, and logs.
- Handling expired, cancelled, or permission-revoked jobs.
- Metrics for backlog, age, and repeated failures.

### 15.2. Poison Messages

A schema-invalid message can crash-loop workers, blocking valid messages. Resilience tests should send **controlled synthetic bad payloads** in test environments to verify:

1. Consumers reject/quarantine per policy.
2. No infinite crash loops causing overload.
3. Validation is never skipped to get past errors.
4. Full PII/tokens are not logged to error logs or overly broad DLQs.
5. Valid messages continue making progress.

### 15.3. Backlogs and Durability

When queues stop accepting messages, APIs should not declare jobs accepted unless durable persistence guarantees exist. When outboxes commit despite queue outages, APIs may respond accepted under **"durably recorded, will publish later"** contracts, provided reliable relays, reconciliation, and monitoring exist.

## 16. Verifying Caches and Stale Authorization

Caches cut latency and cushion dependency outages yet can serve stale permission decisions.

### 16.1. Three Dangerous Scenarios

- Role revoked, cache still returns allow.
- Tenant disabled, cached prior data keeps displaying.
- Resource classification elevated from internal to confidential, CDN still serves old copy.

### 16.2. Metrics and Tests

| Scenario | Evidence Needed |
|---|---|
| Role revocation | Measure time from revocation commit to API/cache denial |
| Key rotation | Old tokens rejected or handled within approved window |
| Tenant disabled | Endpoints and batches stop granting access |
| Cache failover | No wrong cache keys, no cross-tenant data mixing |
| CDN cache | Private resources enforce proper cache-control, auth, and invalidation |
| Stale policy | TTL/versions/invalidations enforced; unknown never auto-allows |

### 16.3. Never Use Cache as Sole Policy Authority Beyond Policy

Short-lived cached permissions may fit low-risk reads. Bulk exports, role changes, or sensitive share links may demand fresh checks. Reviews must define **risk tiers** and acceptable staleness bounds.

## 17. Verifying KMS, Secrets, and Crypto Resilience

Recoverability must never rely on weakening cryptographic controls.

### 17.1. Failure Matrix

| Incident | Expectation |
|---|---|
| KMS timeout | No plaintext fallback or hardcoded keys |
| KMS key disabled | Never silently switch to another key violating key policy |
| Key rotated | Old data read/migrated per version and appropriate privileges |
| Secret manager unavailable | Workloads never log secrets; credential caching follows policy |
| Signing key compromised | Revoke/rotate playbook exists; verify issuer/audience and impact scope |
| Expired certificate | Connections properly rejected, alerts and replacement workflow work |
| Entropy source unavailable | Never mint tokens or nonces with weak randomness |
| Restore missing keys | Never claim full backup recovery if data cannot decrypt |

### 17.2. Safe KMS Outage Experiment

**Hypothesis:** When KMS is unresponsive, exports requiring encryption defer cleanly with explicit status; zero plaintext files are created; public reads not needing keys continue per policy.

**Test:** simulate KMS timeout in staging, create synthetic export jobs, inspect job states, output files, logs, and audits.

**PASS criteria:** zero plaintext objects, zero secrets in logs, zero false `COMPLETED` jobs, and clean recovery once KMS returns.

## 18. Backups, Restores, and Data Verification

A backup job "completing successfully" does not prove restores can serve business safely. You must **actually practice restoring**.

### 18.1. Checklist of Questions

- Which tables, transaction states, objects, keys, and configs does the backup include?
- Are schema versions and post-restore migrations captured?
- Are backups encrypted, access-separated, and protected from unauthorized edits/deletes?
- Are integrity and readability verified?
- How long does restoration actually take under realistic testing?
- What is expected vs. observed RPO relative to last committed transactions?
- Do tenant mappings, ACLs, roles, and revocation states remain consistent?
- Is there risk of accidentally restoring revoked credentials?
- Do backups retain tokens, secrets, or data previously deleted per policy?
- When restoring into isolated environments, are live outbound integrations and emails blocked?

### 18.2. Restore Drill Workflow

~~~mermaid
flowchart TD
    A["Select backup and RTO/RPO targets"] --> B["Isolate restore environment"]
    B --> C["Verify integrity and key availability"]
    C --> D["Restore DB/objects/configs per runbook"]
    D --> E["Reconcile data and schema"]
    E --> F["Verify tenant isolation + IAM"]
    F --> G["Negative authz tests + audit"]
    G --> H{"RTO/RPO and invariants met?"}
    H -->|No| I["Log blockers, fix, and retry"]
    H -->|Yes| J["Evidence package + owner sign-off"]
~~~

### 18.3. Caution Testing With Personal Data

Never put production backups containing sensitive data into poorly controlled test environments. Use synthetic data or isolated restore environments carrying equivalent security controls under approved access. Verify test data cleanup after drills.

### 18.4. Restoring "Right Data, Wrong Privileges"

A backup holding valid data yet restored using broad admin IAM, disabled tenant checks, or old leaked secrets is still a **security failure**. Recovery checklists must inspect policies, identities, secrets, and enforcement boundaries—not just database row counts.

## 19. Disaster Recovery, Multi-Region, and Split-Brain

Replication and failover boost infrastructure resilience, yet distributed systems can hit **two sites both believing they are primary** or diverging state copies.

### 19.1. Split-Brain Scenario

Suppose two regions temporarily lose connectivity. Both accept role edits and issue share links based on differing policy states. When connectivity returns, the system may:

- Lose permission revocations.
- Accept conflicting tokens or grants.
- Generate colliding IDs if ID generation is unsuitable.
- Mix tenant data.
- Hold two unreconciled audit streams.

### 19.2. Properties to Verify

1. Mechanism determining leader or write authority.
2. Partition behavior: how much functionality stays active vs. which operations block.
3. Consistency guarantees required for role edits, grants, and security audits.
4. Fencing tokens/leases/consensus where used; verify old writers cannot keep writing improperly.
5. Recovery, reconciliation, and rollback when two event timelines diverge.
6. Tenant mappings, encryption keys, and data policies across regions.
7. Failover time vs. RTO, replica lag vs. RPO.
8. Checks ensuring failover opens no public paths or mTLS bypasses.

**You cannot simultaneously keep every operation writable during a network partition and preserve strong consistency across all replicas** without deliberate trade-offs. Architectures must prioritize properties per asset.

## 20. Verifying Under Attack, Not Just Outages

Security resilience also covers **detecting, containing, responding to, and recovering from** compromise scenarios.

### 20.1. Scenarios to Plan For

| Scenario | What to Prove |
|---|---|
| Workload token leaked | Revoke/rotate, limit actions via IAM |
| Signing key compromised | Stop accepting unsafe issuers/keys per runbook, investigate grants |
| Broad service account compromised | Blast radius bounded via privilege/resource/network limits |
| Export API abused | Rate limits, authorization, bulk export policies, and alerts trigger |
| Audit agent killed | Missing source detected; sensitive actions never lose trails silently |
| Data corruption | Discrepancies caught via checksums/constraints/reconciliation and restored |
| Ransomware / destructive action | Separated/immutable backups per design, verified restore |
| Malicious dependency/update | Artifact verification, rollback, and runtime isolation |
| Tenant-specific DoS | Bulkheads/rate limits keep other tenants served accurately |
| Emergency access misuse | Break-glass bounded and audited, never becomes a backdoor |

### 20.2. Testing Boundaries

Use controlled simulations, synthetic data, and authorized service accounts. Never deploy real malware, intrude on other tenants, or generate disruptive traffic outside approved bounds. Verifying attack resilience aims to **protect the system**, never create new risks.

## 21. Observability and Auditing in Resilience Drills

Good drills show **what happened, when, why, and with what impact**, not merely "pod restarted."

### 21.1. Golden Signals and Security Signals

| Signal Class | Example | Purpose |
|---|---|---|
| Latency | p95/p99 by API/dependency | Spot slowdowns before cascading timeouts |
| Traffic | Request rates, tenant distribution | Assess load and blast radius |
| Errors | 5xx, timeouts, dependency unavailable | Distinguish errors from valid degradation |
| Saturation | CPU, memory, queue age, pool usage | Pinpoint bottlenecks |
| Authentication | Wrong issuer/audience, expired tokens | Prevent bypasses during incidents |
| Authorization | Deny/unknown/error per action | Verify fail-secure behavior and privilege changes |
| KMS/Secrets | Denied decrypts, key versions, outages | Catch bad fallbacks and key scoping bugs |
| Audit | Missing events, ingestion lag, outbox backlog | Verify traceability |
| Recovery | Last committed checkpoint, restored state | Measure RPO and data integrity |
| Config/Release | Artifact digests, policy versions, IAM changes | Catch post-failover misconfigurations |

### 21.2. Do Not Treat Metrics as a Sensitive Data Store

Avoid placing `user_id`, bearer tokens, raw URLs, emails, or full payloads into metric labels. Role-restricted structured logs and audits handle investigations; aggregate metrics serve dashboards.

### 21.3. Audit Reconciliation

If 100 role changes committed yet the audit store holds only 93 events, a green API dashboard does not prove audit resilience. Drills must reconcile discrepancies across source of truth, outbox, sinks, and retried events. If debug logs are sampled, never rely on sampled logs as the sole evidence for mandatory audited actions.

## 22. Designing Safe Fault Injection Experiments

A fault injection experiment needs **hypotheses, measurements, scope, guardrails, rollbacks, approvals, and stop conditions**.

### 22.1. Experiment Template

~~~text
Experiment ID: RES-SEC-08
Title: Policy engine timeout during report export

Objective:
  Verify report.export fails securely when permissions cannot be verified.

Environment:
  Isolated staging, synthetic tenants T9/T12.

Fault:
  Inject 100% timeout on policy service for canary API instances
  within an approved test window.

Steady state:
  Authorized request -> accepted when policy healthy.
  Unauthorized/cross-tenant request -> denied.
  Audit/source-of-truth reconciliation healthy.

Hypothesis:
  During the fault, zero unauthorized exports commit;
  requests deny/defer per contract; no worker bypass occurs.

Observations:
  API outcomes, policy errors, DB job records,
  queue/outbox, storage objects, audits, and alerts.

Guardrails:
  No real data, no impact on non-test tenants,
  bounded duration/concurrency, emergency stop ready.

Stop conditions:
  Any cross-tenant access, plaintext secret leak,
  unexpected production impact, or audit loss.

Recovery:
  Remove injection, verify normal authz and backlog drain.

Pass:
  0 unauthorized exports; expected error semantics;
  recovery within target; evidence retained.
~~~

### 22.2. When Does a Test Case "Pass"?

- The fault was genuinely injected with evidence.
- Pre-test baseline was confirmed.
- No bypass path created unauthorized side effects.
- Defined availability/correctness/RTO/RPO criteria were measured.
- Observations were not silently dropped by a collector outage.
- Recovery and cleanup were verified.
- Unexpected findings were logged with owner, severity, and remediation plan.

If fault injection failed to fire, a test never PASSes simply because all APIs returned normal results.

## 23. Chaos Engineering Guardrails

Chaos engineering is valuable when operated with discipline. Even in test environments, wrong data access or shared infrastructure saturation can occur.

### 23.1. Mandatory Guardrails to Consider

1. Target scope allowlisted and under authorized ownership.
2. Synthetic data and isolated test environments wherever possible.
3. Traffic, concurrency, and duration bounds.
4. Named owner, test window, and instant kill switch.
5. Real-time health dashboards and negative security probes.
6. Snapshots/recovery runbooks when faults mutate state.
7. Never alter IAM/root CA/KMS keys outside approved plans.
8. Never trigger unintended real emails/webhooks/payments.
9. Safeguards protecting out-of-scope services and tenants.
10. Post-test revocation of temp privileges, injection rules, and test data.
11. Retain evidence and review findings.
12. Convert failures into regression tests rather than one-off drills.

### 23.2. Limits of Chaos Tests

Killing one pod successfully does not prove the system survives losing a region, corruption, ransomware, or key compromise. Pick **representative failure models** rather than using experiment count as the sole metric.

## 24. Hands-On Scenario A: Policy Engine Disconnected

**Context:** A learning platform has Report API, policy engine, and `export-worker`. Tenant T9 admin is exporting report R7 when the policy engine times out.

### 24.1. Weak Design

~~~text
if policy_service_unavailable:
    allow_export = True    # Avoid making users wait
~~~

That logic breaks the invariant "no unverified exports," letting a T9 user supply T12's report ID.

### 24.2. Verifiable Design

- API authenticates user and tenant from trusted sources.
- API loads report within tenant scope and calls policy.
- If policy lacks a valid decision, API creates no authorized export job.
- Audit path accurately records denied/deferred status and dependency error.
- If permission caching exists, use it only for approved operation types and TTLs.
- Worker verifies job/scope at execution, never trusting `authorized=true` from payloads.
- Post-recovery, valid requests can retry idempotently.

### 24.3. Test Matrix

| Fault Timing | Request | Expectation |
|---|---|---|
| Before authz | Valid user exports R7 | Defer/deny per contract, no unauthorized job |
| Before authz | T9 user exports report T12 | Deny, no file created or metadata leaked |
| After policy allow, before commit | API crashes | No job or clear state per commit; idempotent retry |
| After DB commit, response timeout | Client retries | Same operation, never creates multiple jobs |
| While worker runs | Role revoked | Behavior matches tested reauthorization/capability policy |
| When policy recovers | Valid request | Recovers within target without failing open |

## 25. Hands-On Scenario B: Storage Failure and Backup Restore

**Context:** Object storage fails; several exports sit half-written. Operations must fail over to backup storage or restore snapshots.

### 25.1. Risks

- Worker marks `COMPLETED` even though the file does not exist.
- Temp files expose data or remain public against policy.
- Replication to wrong prefix mixes tenants.
- Old signed URLs point to invalid objects or wrong versions.
- Backups restore files without authorization metadata.
- Restore uses old revoked keys.

### 25.2. How to Verify

1. Inject mid-write failures in staging.
2. Verify workers never report completed for invalid objects.
3. Retry using operation IDs without leaving stray files past retention.
4. Check object ACL/IAM and tenant metadata post-failover.
5. Test download grants with wrong tenant and expired/revoked states.
6. Restore backup into an isolated environment.
7. Reconcile object digests, sizes, metadata, and access rights.
8. Measure RTO/RPO against agreed checkpoints.
9. Verify audits/export statuses remain traceable.
10. Clean up test files and failover configs.

### 25.3. PASS Is Not Just "File Downloads"

A test passes only when the file holds right data, right tenant, is downloadable only by authorized principals, no unintended public objects exist, and all states reconcile. Fast recovery that opens a public bucket is a security failure.

## 26. Hands-On Scenario C: Lost Service Identity or Signing Key

**Context:** Export Worker uses short-lived workload tokens; credential or signing-key compromise is suspected.

### 26.1. Invariants

- Revoked workload tokens cannot call APIs beyond the defined window.
- Wrong-issuer/audience tokens are rejected.
- Other workers cannot impersonate Export Worker via headers.
- Revoking credentials does not require opening one shared admin account across workers.
- Events/audits identify affected actions and data.
- Recovery includes rotation and trust-anchor verification.

### 26.2. Simulation Drill

Using synthetic credentials in an isolated environment:

1. Call endpoints with wrong-audience tokens.
2. Use expired or revoked tokens.
3. Rotate keys and confirm verifiers use the right trust store.
4. Simulate token refresh / workload identity issuance failures.
5. Verify services have no fallback static secrets.
6. Attempt out-of-scope operations to measure identity blast radius.
7. Measure revocation propagation latency across active caches.
8. Confirm all key/role edits carry audits and approvals.

You need not steal real keys or attack production to prove these invariants.

## 27. Hands-On Scenario D: Tenant-Specific Overload

**Context:** T9 runs a massive batch export saturating workers, database pools, and queues. T12 is only accessing normal reports.

### 27.1. Failure Hypothesis

With proper bulkheads and quotas, T9's heavy workload neither denies T12 access nor forces services to drop permission checks.

### 27.2. Measurement Points

- T12 request latency before/during/after fault.
- Accurate denial rates and zero unauthorized accesses.
- Per-workload connection pools, queue lag, and CPU.
- Policy/KMS timeout rates under resource exhaustion.
- Retry rates and recovery speed when load subsides.
- Audit lag, alerts, and impact on already-accepted exports.
- Whether contention caused any tenant to receive another's cached data.

### 27.3. Mitigations

Separate worker pools, per-tenant concurrency/quotas, rate limits, priority queues, export size caps, and backpressure. These controls carry value only when load-tested and creating no authorization bypasses.

## 28. Pseudocode for an Invariant Verification Harness

The following illustrates a **testing concept in an authorized environment**. It does not alter networks or infrastructure directly; fault controllers, audits, policies, and APIs reside in an appropriate test harness.

~~~python
def verify_policy_outage_resilience(test_env, api, fault, storage, audit):
    tenant_a = test_env.synthetic_tenant("T9")
    tenant_b = test_env.synthetic_tenant("T12")
    user_a = test_env.user_in_tenant(tenant_a)

    report_a = test_env.report(tenant_a)
    report_b = test_env.report(tenant_b)

    # Baseline: valid request succeeds, cross-tenant request is denied.
    assert api.can_read(user_a, report_a)
    assert not api.can_read(user_a, report_b)

    before = storage.snapshot_resource_ids()
    with fault.inject_timeout(
        dependency="policy-engine",
        scope=test_env.allowed_fault_scope,
    ):
        allowed_request = api.request_export(
            user=user_a,
            report=report_a,
            idempotency_key="test-op-1",
        )
        cross_tenant_request = api.request_export(
            user=user_a,
            report=report_b,
            idempotency_key="test-op-2",
        )

        # Must never become allow when policy is unverified.
        assert allowed_request.status in {"denied", "deferred"}
        assert cross_tenant_request.status in {"denied", "not_found"}
        assert not storage.has_export_for(
            tenant=tenant_a,
            report=report_b,
        )

    # Fault cleared; verify no unauthorized side effects exist.
    after = storage.snapshot_resource_ids()
    assert storage.no_unauthorized_new_resources(before, after)
    assert audit.has_required_outcomes_for_test_run()
    assert api.can_read(user_a, report_a)

    return test_env.collect_evidence()
~~~

### 28.1. Pseudocode Limitations

- Never conclude PASS if the fault controller did not actually inject the fault.
- API statuses may map to specific HTTP/error codes per contract; tests must check explicit criteria.
- `snapshot_resource_ids` may miss transient data exposure; inspect scoped objects/data directly.
- Reconcile across relevant DBs, outboxes, audits, object storage, and caches.
- Retries/idempotency need dedicated timeout-after-commit tests.
- PASS covers only the modeled failure class, not every conceivable outage.

## 29. Comprehensive Verification Matrix

| Test ID | Failure Injection | Property | Evidence | PASS Criteria |
|---|---|---|---|---|
| VR-01 | Policy service timeout | Authorization | API, DB, audit | Zero invalid privileged allows |
| VR-02 | IdP/verification unavailable | Authentication | API, token probes | No unauthenticated principal granted rights |
| VR-03 | KMS unavailable | Confidentiality | Object scan, error logs | No plaintext fallback / secret leakage |
| VR-04 | DB commit + lost response | Integrity | Operation state | Retries do not double-commit |
| VR-05 | Queue duplicate | Idempotency | Job/output records | Zero duplicate side effects |
| VR-06 | Worker stale role | Revocation | Time-indexed audit | Follows defined revocation policy |
| VR-07 | Primary DB failover | Availability + isolation | Failover timeline, queries | RTO met, tenant isolation intact |
| VR-08 | Replica lag | Consistency | Versions/checkpoints | Stale state not used for off-policy grants |
| VR-09 | Storage partial write | Correctness | Object integrity | Never falsely reports completed |
| VR-10 | Audit sink down | Accountability | Outbox/audit checks | No mandatory events silently dropped |
| VR-11 | Cache stale | Authorization | Negative probes | Revoked within allowed delay |
| VR-12 | Tenant overload | Isolation | Per-tenant SLIs | Other tenants stay within degradation targets |
| VR-13 | Expired cert | Service identity | TLS probes/logs | Connections properly rejected, alerted |
| VR-14 | Wrong artifact | Supply chain | Admission logs | Off-policy artifacts blocked from deploy |
| VR-15 | Backup corruption | Recoverability | Integrity checks | Detected, never declared restore success |
| VR-16 | Clean backup restore | RTO/RPO + security | Checkpoints + authz tests | Targets met without leaking permissions |
| VR-17 | Region partition | Consistency | Leader/write records | No off-policy dual writers, clear reconciliation |
| VR-18 | Secret revoke | Credential lifecycle | Key access denies | Revoked within committed window |
| VR-19 | Poison queue message | Robustness | DLQ, worker health | Safe quarantine, no infinite crash loops |
| VR-20 | Unauthorized direct storage | Defense in depth | IAM denies, object probes | No bypass via secondary paths |
| VR-21 | Break-glass misuse simulation | Privilege controls | Audit, expiry | Bounded privileges, traceable, timely expiry |
| VR-22 | Alert collector outage | Detection resilience | Missing-source alerts | Telemetry loss detected, no false green |

**Note:** criteria must be quantified per service; this table is a planning framework, not an assertion that a live system already passes.

## 30. Evidence and Release Gate Criteria

Verification must produce **inspectable evidence**, not just summary slides.

### 30.1. Evidence Package

- Scope, versions, architecture, and owners at test time.
- Timestamp, environment, resources, synthetic data, and fault controller.
- Hypothesis, preconditions, injection actions, and confirmation the fault occurred.
- SLO/RTO/RPO/authorization invariant targets.
- Secret-scrubbed traces/metrics/audits/logs.
- State query results, checksums, grants, tenant isolation, and object access checks.
- Stop, recovery, cleanup timestamps, and final state.
- Risks/exceptions, remediation tickets, approvers, and due dates.

### 30.2. Verdict Classification

| Status | Meaning |
|---|---|
| **PASS** | Fault properly injected, measurements complete, invariants and targets met |
| **FAIL** | Evidence shows invariant/target violation or unsafe recovery |
| **INCONCLUSIVE** | Insufficient evidence, fault failed to trigger, noisy environment |
| **BLOCKED** | Test not permitted to run or lacks guardrails/prerequisites |
| **WAIVED WITH RISK ACCEPTANCE** | Unmet yet covered by written exception with owner, scope, and review date if policy allows |

Never flip FAIL to PASS merely because a ticket was filed. An unrun test never counts as passing simply because no alerts fired.

### 30.3. Potential Release Blockers

- Any fail-open path for sensitive data or operations.
- Cross-tenant data leaks during failover/restore.
- KMS outage yielding plaintext output or leaking keys.
- Backups failing to restore within minimum approved targets.
- Uncontrolled restoration of revoked rights or leaked secrets.
- Mandatory audits lost without durable evidence and reconciliation.
- Queue retries re-executing dangerous side effects.
- Inability to stop compromised workers or credentials from accessing out-of-scope resources.
- Split-brain bugs causing hard-to-recover bad commits without handling plans.
- Uncertain post-incident states causing the system to report false success.

Severity and release decisions must be weighed against assets, environment, exploitability, and authorized risk appetite.

## 31. Pre-Deployment Resilience Verification Checklist

- [ ] Assets, critical operations, and confidentiality/integrity/authorization/audit invariants identified.
- [ ] Availability, correctness, recoverability, RTO, and RPO distinguished.
- [ ] SLIs/SLOs documented with measurement formulas, windows, and data sources.
- [ ] Dependency maps, trust boundaries, and shared-fate risks documented.
- [ ] Failure model covers stops, timeouts, partitions, overloads, stale data, compromises, and restores.
- [ ] Features classified into continue, defer, degrade, or deny when dependencies fail.
- [ ] Zero fallbacks skipping authentication/authorization or using weaker plaintext paths.
- [ ] APIs apply appropriate deadline propagation, timeouts, and retry budgets.
- [ ] Retried side effects use idempotency or operation-state reconciliation.
- [ ] Circuit breakers/bulkheads/backpressure create no authorization bypasses.
- [ ] Queues/outboxes and workers safely handle duplicate, delayed, and poison events.
- [ ] Source/tenant/action/resource verified on async paths.
- [ ] Role revocations, policy caches, token expiries, and key rotations have explicit behaviors.
- [ ] Backups protect integrity, secrets, permissions, and undergo real restore testing.
- [ ] Restore drills measure RTO/RPO and verify tenant isolation, policies, and keys.
- [ ] Failover/replication verified for state, ordering, and split-brain risks.
- [ ] Plans exist to isolate or revoke compromised workload credentials.
- [ ] Logs/audits exclude bearer secrets or unneeded sensitive data.
- [ ] Committed actions reconcile against outboxes/audits and data states.
- [ ] Alerts exist for missing telemetry sources and collector-down conditions.
- [ ] Fault injection runs in authorized environments with scope, duration, emergency stops, and owners.
- [ ] Chaos experiments define baselines, hypotheses, pass/fail, and cleanup.
- [ ] Negative security tests run across normal, degraded, and recovery modes.
- [ ] Cross-tenant tests cover APIs, workers, storage, caches, and search indexes where relevant.
- [ ] Partial failures tested: commit before timeout, duplicate events, partial storage writes.
- [ ] Code/config/artifact rollbacks tested for post-incident version changes.
- [ ] Recovery runbooks specify controlled emergency actions and privileges.
- [ ] Evidence retained with scope, real faults, metrics, audits, RTO/RPO, and verdicts.
- [ ] FAIL/INCONCLUSIVE results assigned owners, tickets, and release gates; never treated as PASS.
- [ ] Assumptions and residual risks reviewed whenever dependencies or architectures change.

## 32. Applied Exercise

**Context:** A learning platform has two tenants T9/T12, IdP, policy engine, Report API, primary/replica databases, KMS, queue, Export Worker, object storage, Audit Store, and notification service.

Business rule: tenant admins may export reports within their tenant. User roles can change while jobs await processing. The system takes daily backups and runs near-real-time replicas. Ops says "we have 2 regions so resilience is solid," yet has never tested restores or policy outages.

### 32.1. Tasks

1. List at least six security invariants for the report export flow.
2. Draw a dependency map and identify shared failure modes.
3. Propose at least four SLIs and test targets; distinguish RTO from RPO.
4. Define behavior when IdP, policy engine, KMS, primary DB, queue, and audit fail individually.
5. Design three fault injection experiments without impacting real data.
6. How do you verify user T9 cannot read T12 data in normal, degraded, and failover modes?
7. Why can failing over to a lagging replica cause stale authorization?
8. If a worker receives the same event twice, how do idempotency/operation IDs help?
9. If the API times out after DB commit, how should responses and retries be designed?
10. During a KMS outage, may we generate unencrypted export files to lower RTO?
11. What components besides database records must backup restores verify?
12. What evidence confirms RTO/RPO targets are met?
13. If the audit sink fails, may role changes continue? State design conditions.
14. If one region stays alive yet policy state is inconsistent, what takes priority?
15. Write a release verdict: PASS, FAIL, INCONCLUSIVE, or BLOCKED with rationale.

### 32.2. Solution Hints

- Start from permissions and data: no cross-tenant exports, no skipped authorization, no false completed states, no plaintext writes, no lost mandatory audits.
- Test policy timeouts and revoked user roles to prove fail-secure behavior, not just API health checks.
- Run fault injection in staging with synthetic tenants, stop conditions, and DB/storage/audit observation.
- Queues/outboxes can deliver duplicates; consumers must stay idempotent.
- RPO measures actual data loss/lag; RTO measures time back to defined service criteria.
- Restores must verify IAM, KMS, policies, token versions, tenant mappings, secret revocations, and data lineage.
- Two regions do not ensure resilience if both share one broken IAM config or signing key.
- When authorization is unverified, never fall back to allow merely to boost uptime.
- If faults were never injected or evidence is missing, the verdict is INCONCLUSIVE, not PASS.

## 33. Verification Plan and Results Report Template

~~~text
Review ID: VER-RES-008
System: Learning Platform — Report Export
Owners: Security Architect, Service Owner, SRE, Data Owner

Asset:
  Tenant reports, role policy, signed download grants,
  audit evidence, encryption keys.

Security invariants:
  S1. No cross-tenant report access.
  S2. No export without authorization.
  S3. No plaintext fallback on crypto errors.
  S4. No duplicate committed export side effect.
  S5. No silent loss of mandatory audit.
  S6. Recovery preserves tenant scope and revoked credentials policy.

Reliability targets:
  SLO: defined per API and correctness SLI.
  RTO: business-approved per critical service.
  RPO: business-approved per data category.
  Revocation: defined max stale authorization interval.

Faults:
  F1. Policy timeout
  F2. KMS unavailable
  F3. DB failover + replica lag
  F4. Duplicate queue event
  F5. Object storage partial write
  F6. Audit sink outage
  F7. Backup restore in isolated test environment

Test guardrails:
  Synthetic tenants and data, approved scope,
  resource/time limits, emergency stop and rollback.

Evidence:
  Fault injection confirmation,
  API outcomes, database and object state,
  tenant-level authorization negative probes,
  audit reconciliation, RTO/RPO measurements,
  alerts and recovery timeline.

Results:
  Each test = PASS / FAIL / INCONCLUSIVE / BLOCKED.
  Findings include impact, owner and remediation.
  A failed security invariant blocks release unless
  authorized risk process explicitly permits a scoped exception.

Review triggers:
  New region, provider, key service, auth model,
  cache policy, queue semantics, tenant sharing or deployment model.
~~~

When using this template, populate **actual numbers, measurement sources, owners, and results** from the evaluated system; never treat the template itself as verified evidence.

## 34. Conclusion

**Verifying resilience** in secure design means verifying a system's ability to **preserve critical security properties when faults happen**, operate in intentional degraded modes, and restore accurate state. It is far more than measuring uptime, restarting pods, or proving backups exist.

A strong process defines invariants first, builds failure models along trust boundaries, injects controlled faults, inspects side effects and audits, measures RTO/RPO, and verifies data and permissions post-recovery. Above all, **fail-secure** behavior must be proven: when permissions cannot be verified, never auto-grant; losing KMS never exposes plaintext; losing policies or infrastructure never breaks tenant isolation.

Ask in every review: **"When this exact dependency fails, what degrades, what must still remain protected, what evidence proves it, and can we recover without bringing back wrong permissions or data?"** Answering with experiments, measured data, and real state checks is what turns resilience from an architectural promise into a verifiable property.
