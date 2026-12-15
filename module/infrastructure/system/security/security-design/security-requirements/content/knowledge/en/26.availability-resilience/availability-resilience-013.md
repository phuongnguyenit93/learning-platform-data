# Dependency failure

## 1. Making dependency failures part of the specification

A dependency failure occurs when a component the system relies on fails to deliver results per contract: unreachable, responding too slowly, returning missing or wrong data, failing to execute operations, or no longer offering trustworthy grounds. Dependencies can be databases, identity services, object stores, queues, DNS, key management systems, third-party APIs, or internal components.

In the Availability and Resilience chapter of the security requirements module, the goal does not stop at adding a standby server. Specifiers must translate data-protection goals and threat models into clear behaviors when a business precondition is missing. The system may continue serving certain features, defer other tasks, and halt sensitive operations; each decision requires explicit conditions and verification criteria.

For example, if the content recommendation service stops replying, the platform can omit personalization. If the grade-edit authorization service stops replying, the platform must not self-grant edit rights. If the storage service reports a timeout while receiving an assignment, that alone is insufficient to confirm whether it saved or not. All three cases involve dependencies yet demand three different contracts.

"The application must handle third-party errors" lacks at least: which errors, affecting which flows, max wait time, resources held, permitted substitute data, post-fault data state, and how recovery is proven. This lesson builds those elements using a hypothetical learning platform. All numbers and requirement IDs are design examples, requiring calibration to measured data and accepted risk levels.

## 2. Mapping dependencies by business flow

A list of service names fails to reveal which components are genuinely essential to an operation. Map dependencies by flow, call site, read/write type, usage phase, and trust boundary. A service unnecessary for serving active sessions may still be mandatory for booting new instances or recovering after outages.

Microsoft's [failure mode analysis guidance](https://learn.microsoft.com/en-us/azure/well-architected/reliability/failure-mode-analysis) recommends analyzing steps of critical flows, dependencies, and blast radius of each failure mode. Applied here, every dependency record must tie to user outcomes and concrete security controls.

| Flow | Direct dependencies | Indirect or shared dependencies | Outcome to protect |
|---|---|---|---|
| Reading private lessons | Policy, content store | DNS, network, service identity, encryption keys | Only authorized principals read exact content |
| Submitting assignment files | Object storage, intake database | Quotas, encryption keys, credentials, network | Receipts accurately reflect durable persistence state |
| Scanning files and enabling downloads | Queue, scanner, quarantine store | Workers, scanner signatures/configs, metadata | Files failing checks never enter normal download paths |
| Editing grades or roles | Policy, database, auditing per contract | MFA, identity, time, secrets | Never execute when mandatory conditions are missing |
| Sending routine notifications | Queue, email provider | DNS, account quotas, secret provider | Never block already-completed intake flows |
| Scaling or recovering instances | Control plane, image registry, config, secrets | IAM, admin network, deployment system | Safe startup possible during recovery scenarios |

A small diagram helps expose shared dependency paths:

```mermaid
flowchart LR
    U[Learner] --> API[Learning API]
    API --> P[Policy service]
    API --> DB[Intake DB]
    API --> OBJ[Object store]
    DB --> OUT[Outbox]
    OUT --> Q[Queue]
    Q --> W[File-scan worker]
    W --> OBJ
    API -. per-operation need .-> KEY[Key and secret service]
    W -. per-operation need .-> KEY
```

The diagram does not prove dependencies are independent. API and policy may share DNS; primary and backup stores may share an admin account; two regions may share one credential issuer. These links must be documented as assumptions needing verification.

Each dependency should carry a stable ID, owner, contact, tenant/region scope, data type, protocol, load limits, timeouts, quotas, credential issuance method, recovery conditions, and evidence sources. Inventories in specifications contain no real secrets. Whenever adding SDKs, proxies, or sidecars, evaluate the new dependencies they introduce.

## 3. Classifying failure modes and result trustworthiness

"Dependency down" usually evokes complete connection loss. In practice, partial failures and undetermined outcomes are harder to handle. Requirements must separate client-side observations from conclusions about the whole provider's health.

| Failure mode | Possible observations | What must not be assumed | Specification questions |
|---|---|---|---|
| Unreachable | DNS error, connect timeout, reset | All regions/providers are down | Which network scope is affected and where does the deadline end? |
| Slow or hanging | Connection stays open yet results time out | Remote work was canceled | Which resources remain held and when are they freed? |
| Partial failure | One shard, tenant, API, or region fails | Whole dependency is broken | Can scope be isolated without cross-impact? |
| Quota or overload | `429`, long queues, full pools | Increasing retries helps recovery | Does quota belong to tenant, account, or entire provider? |
| Protocol/data mismatch | `200` yet invalid schema, missing fields, bad checksum | HTTP success equals business success | Which data is trusted and when must it be rejected? |
| Stale or inconsistent data | Lagging replica, expired cache, unpropagated revocation | Existing data remains valid data | What staleness limits and consistency rules must hold? |
| Undetermined write outcome | Timeout or dropped response after send | Write definitely failed and can repeat | Are idempotency, status lookup, and reconciliation present? |
| Identity or integrity failure | Bad certificate, invalid signature, unknown issuer | Checks can be skipped to keep serving | When to sever the call path and trigger security investigation? |
| Invalid credentials/config | Service hits `401`/`403`, expired secret | Current user entered wrong password | Who rotates keys, rolls back, and restores? |

A valid `DENY` permission verdict or user validation error does not signify a broken dependency. Conversely, `401` due to revoked service credentials differs completely from an unauthenticated user. Classification tables must follow each target's contract rather than a blanket rule that all `4xx` are client faults and all `5xx` are retryable.

When suspecting a compromised dependency, failing over to another endpoint still demands trust evaluation. Bad data may have replicated to standby targets. Restoring availability does not automatically restore integrity; identify which data sources and config versions remain trustworthy.

## 4. Mapping failure modes to risks and security invariants

Invariants are properties that must stay true across normal, degraded, and recovery paths. In our example platform, Tenant A must never read Tenant B's data; grade edits require valid permission verdicts; files never receive clean status without scan evidence; submission receipts require durable persistence per contract.

| Risk | Progression | Invariant to protect |
|---|---|---|
| R-DEP-01 — Cascading failure | Recommendations hang, exhaust pools, drag down logins and submissions | Low-priority features never consume unbounded resources of priority flows |
| R-DEP-02 — Privilege escalation under degradation | Policy fails, app falls back to default allow | Missing permission verdicts create zero extra permissions |
| R-DEP-03 — Data loss or duplication | Post-commit timeout, client resends or app falsely confirms | Business state and side effects controlled under stable identifiers |
| R-DEP-04 — Loss of data isolation | Failover/cache uses wrong tenant or unapproved region | Data boundaries stay intact on alternate paths |
| R-DEP-05 — Broken trust | Skipping TLS/signatures or using bad data to raise success rates | Data origin and integrity remain verified |
| R-DEP-06 — Recovery triggers new outage | All instances retry, drain backlogs, and reopen connections together | Total recovery load stays within defined budgets |
| R-DEP-07 — Unable to self-recover | Wanting to scale yet control plane, secrets, or image registry also fail | Recovery scenarios list all startup dependencies and conditions |
| R-DEP-08 — Blind observability | Shared logging clogs, `200` fallbacks mask real failures | Degraded states and evidence gaps remain visible |

Threat models must address actors intentionally exploiting these chains: flooding cheap endpoints to tie up expensive downstream resources; exhausting one tenant's quota to hurt others; forcing stale cache fallbacks; or waiting until controls are unavailable to trigger sensitive operations. We need not assert every outage is an attack; designs must retain control when causes remain unknown.

Verify invariants on data and side effects, not just response codes. Returning `503` while having already written grades or dispatched role-edit commands still violates invariants. Conversely, returning `202` makes sense only if the API supports async intake and work saved with matching guarantees.

## 5. Choosing per-operation behavior when dependencies fail

Specifications must make business decisions per operation and failure mode pair. Options include approved substitute data, bounded responses, deferring durably saved tasks, or halting operations. A service-wide "critical" label cannot decide every endpoint inside it.

| Operation | When dependency fails | Continuation conditions | Prohibited behavior |
|---|---|---|---|
| Public lesson recommendations | Drop personalization or serve curated public list | Zero private content; bounded fallback resources | Pulling private data from shared caches |
| Reading private content | Must hold verified permissions per chosen policy | Sufficient authn and current valid authz evidence for request | Allowing merely because content store is reachable |
| Editing grades/roles | Halt when mandatory permissions cannot verify | Execute only after valid verdict; example bans cached allow | Assigning default permissions to lower error counts |
| Submission with receipt | Confirm only after mandatory save steps | Intake ID, content, and metadata persisted per contract | Saying submitted when data sits only in RAM |
| File saved awaiting scanner | Hold in quarantine, return pending-scan status | Quarantine store, quota, and intake policy remain valid | Letting users download as clean files |
| Routine notifications | Defer via durable queue | Task saved with wait bounds and quotas | Claiming email delivered solely from enqueue |
| Sensitive action audits | Obey that action's audit contract | Approved durable sink available or halt execution | Dropping events silently |

The [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html#deny-by-default) recommends deny-by-default and checking permissions on every request. Here, a missing policy verdict means execution preconditions cannot be verified. It must never become `ALLOW`, nor be mislogged as invalid user credentials.

Validating tokens locally via trusted cached public keys needs explicit terms. If policy allows operating while the key-fetching service is temporarily unreachable, systems must still verify signatures, issuer, audience, expiry, and mandatory claims. Cap cached key/config lifetimes and address unknown keys, emergency key rotation, and corresponding revocation checks. Never claim "token hasn't expired so all permissions stay valid." Operations needing fresh revocation states that cannot be checked must obey defined halt policies.

All cache-based data fallbacks must bind tenant, principal/access scope, resource, operation, data/policy version, and max staleness. TTL does not ensure reflecting a permission revocation that occurred inside that TTL. If freshness cannot be verified or cache integrity fails, never use it as permission evidence.

## 6. Setting time and resource budgets before faults happen

When dependencies slow, waiting requests and held resources grow. A simple steady-state model is `L = λ × W`, where `L` is average work in the system, `λ` is work rate, and `W` is average dwell time within the same measurement scope. For example, 200 attempts/second with two-second average hold corresponds to roughly 400 active attempts. This is an average model under steady assumptions, not a concurrency cap during bursts.

Every flow needs an end-to-end deadline; every call needs a budget fitting remaining time. Admission wait, DNS, connect, TLS, write, read, backoff, and response generation must all be accounted per actual client behavior. Never reset the full deadline on retries or endpoint switches.

Example profile for the recommendation widget: endpoint has 1,200 ms budget; max two outbound attempts, max 300 ms each; one random backoff max 100 ms; 200 ms local budget and max 100 ms admission. Total allocation is 1,000 ms, leaving 200 ms reserve. Adapters skip attempts if remaining time is insufficient. Numbers are illustrative contracts requiring verification via real measurements.

Resource limits for this profile may cap at 16 real running attempts per instance, zero permit-wait queue for the widget, and 20 instances max in the verified deployment. The class's theoretical ceiling is 320 concurrent attempts; add workers, probes, SDKs, and other clients before comparing against downstream capacity. Scaling instances alters system-wide budgets.

Requirements must cover upper-layer timeouts where background work continues. Cancellation may halt waiting without halting work at providers. Cap still-running tasks, connection hold times, and resource reclamation mechanics. Never free permits early while spawning background work past real caps.

Separating pools and quotas by functional class prevents the widget from exhausting submission resources. If sharing pools, prove priority or reserved-capacity mechanisms satisfy requirements. Unbounded queues, unbounded auto-growing thread pools, and uncapped response buffers undermine specified budgets.

## 7. Fault isolation and controlling generated work

Retries, circuit breakers, bulkheads, rate limiting, and load shedding act on different parts of the flow. Pick combinations by risk, then specify observable outcomes; pattern names alone create no guaranteed limits.

| Mechanism | Requirements it can support | Conditions that must be added |
|---|---|---|
| Timeout/deadline | Bound wait duration | Timer scope, cancellation, and lingering tasks |
| Bulkhead | Isolate concurrent work | Which pool, what cap, admission, and permit return timing |
| Circuit breaker | Stop calling when errors meet policy | Scope, sample classification, trial states, blocked behavior |
| Rate limit/quota | Limit rates per principal or resource domain | Bursts, tenants, provider quotas, exhaustion handling |
| Bounded retries | Recover from certain transient faults | Idempotency, total attempts, deadlines, backoff, jitter |
| Load shedding | Keep systems capable of serving | Business priorities, responses, anti-abuse |
| Durable queues | Decouple work intake from processing | Capacity, task age, durability, replay, user-facing state |

Google SRE's [Addressing Cascading Failures](https://sre.google/sre-book/addressing-cascading-failures/) describes how an overloaded component shifts load onto remaining parts, triggering cascades. Here, derived requirements reduce work when dependencies weaken while protecting priority flows and bounding recovery load.

Retries apply solely to operations and errors verified safe. Specify **total attempts** (clarifying whether initial call counts); one retry owner per flow; and contract-compliant handling of provider wait directives. Never immediately retry local circuit or quota rejections. Inventory hidden retries across SDKs, meshes, gateways, and workers via actual outbound counts.

Isolation scopes must match failure domains. One tenant exhausting private quota should not halt all tenants; a shared provider outage cannot be solved solely by splitting circuits per user. Never spin up unbounded circuits/pools from client-controlled URLs or headers. Keys and observability labels must come from controlled-cardinality inventories.

When prioritizing submissions over recommendations or background analytics, describe how admission enforces priority. Anti-abuse caps still apply to priority flows, else attackers impersonate critical requests to monopolize capacity. Verify isolation when shared CPU, memory, or networks saturate simultaneously.

## 8. Handling undetermined writes and async intake

Assignment submission must separate "request errored," "not received," and "received yet response never reached client." When an API writes and times out, remote tasks may still run or have committed. Auto-generating a new submission ID and resending risks double submissions; returning success receipts before durable saving risks losing learners' work.

An illustrative contract for the platform:

1. Clients attach an idempotency identifier per submission; servers bind it to tenant, submitter, assignment, and content digest per contract.
2. Content writes to an approved store with size/integrity checks; RAM-only buffers never count as saved.
3. The database writes intake metadata, content references, and outbox in one database transaction. This does not make object-store writes and DB transactions one atomic operation.
4. Only when mandatory save conditions pass does the system return `RECEIVED_QUARANTINED` with a submission ID. This state means accepted for inspection, not that files are clean or assignments graded.
5. Workers move scan jobs from outbox to queues with suitable deduplication. If the broker goes down, receipts remain valid only if contracts allow waiting in durable outboxes and backlogs stay within limits.
6. If commits are undetermined due to disconnects, use the same idempotency ID for lookup/reconciliation. Never declare terminal failure solely from one query missing data on a lagging replica.

Simplified intake state diagram:

```mermaid
stateDiagram-v2
    [*] --> STAGING
    STAGING --> RECEIVED_QUARANTINED: Mandatory save evidence met
    STAGING --> UNKNOWN: Lost ability to determine write outcome
    UNKNOWN --> RECEIVED_QUARANTINED: Reconciliation confirms intake
    UNKNOWN --> NOT_ACCEPTED: Confirmed no late write remains possible
    RECEIVED_QUARANTINED --> READY: Passed checks and release criteria
    RECEIVED_QUARANTINED --> REJECTED: Failed checks
```

To conclude `NOT_ACCEPTED`, designs must resolve late commits, execution ordering, and state-source consistency. Without those grounds, hold undetermined state and guide lookups properly. Lookup endpoints also require authentication and authorization; knowing a submission ID must never let others view someone else's content or status.

If an object wrote yet the metadata transaction failed, orphan objects may linger. Reconciliation and cleanup need lifetimes avoiding accidental deletion of content from still-committing transactions or active upload sessions. When idempotency-key retention ends, define handling for very old requests; never claim infinite deduplication once detection data has been purged.

For queues, specify storage caps, work age, processing deadlines, retries, dead-letter/quarantine handling, access permissions, and recovery. "At-least-once delivery" can cause repeated processing; side effects require deduplication at execution boundaries or equivalent safeguards. One component's "exactly once" label does not prove the entire object, metadata, scanner, and notification chain executes once.

Define permissions at replay time. An initially accepted request is not always valid for sensitive operations hours later if permissions were revoked or targets changed. Contracts must state which attributes freeze at intake, which re-verify at runtime, and what happens when verification fails.

## 9. Failover must preserve permissions, data, and capacity

Switching endpoints is just a routing step. Before permitting failover, identify approved targets, least-privilege credentials, valid target identities, data state, remaining capacity, and failback mechanics. Fallback paths must satisfy the same security conditions for the operation or expose only an approved reduced feature set.

| Condition | Questions to answer | Illustrative criteria |
|---|---|---|
| Trust and identity | Can the backup service be verified as an authorized target? | Never drop TLS, skip signatures, or share broad admin credentials |
| Data boundaries | Does target match approved tenant, region, and storage policies? | Never replicate sensitive data to unapproved targets |
| Freshness and integrity | Does replica hold fresh enough data and trustworthy state? | Never use stale replicas to authorize writes or hide received work |
| Write authority | Under partitions, who retains write rights? | Fencing/quorum or equivalents blocking unauthorized writes from old primaries |
| Capacity | How much extra load can the target handle? | Admission and quotas grounded in measured capacity |
| Shared faults | Does target share failing DNS, KMS, IAM, accounts, or pipelines? | Independence assumptions verified, not guessed from provider names |
| Failback | How to merge data, stop backup writers, and throttle load? | Conditions, accountable owners, and evidence pre-failback |

For single-writer datasets, routing shifts alone cannot block old primaries from accepting writes during partitions. Write-authority controls must enforce at write-acceptance sites, tested against disconnects, lease expiry, late results, and failback. If designs cannot uphold invariants, halting writes may be the safer choice for that operation.

Backups aid recovery yet are not live failover copies. Restored data can lack recent edits, secrets may expire, and decryption keys may rely on failing sites. Verify readability, decryption, and data usability post-restore using actual service permissions.

Two providers can still share one DNS vendor, credential broker, or config pipeline. Two regions can receive the same bad config. Splitting vendors or adding replicas shifts risks rather than removing correlated failures automatically; analyses must surface remaining shared conditions.

Automated failover applies only within conditions decidable safely. When suspecting data tampering, ambiguous write authority, or unmet replication state, processes may need isolation and review first. Never trade away committed integrity guarantees solely to shave outage minutes.

## 10. Inspecting dependencies of the recovery path itself

A plan to "autoscale when short on capacity" still depends on machine provisioning, image pulls, secret fetches, config loads, and network registration. If the same outage breaks those steps, plans can miss recovery targets even while old instances run.

AWS's [Static stability using Availability Zones](https://builder.aws.com/content/3K9SiqiJ369TGkkGzqPM95BuYWI/static-stability-using-availability-zones) describes preparing active capacity to continue serving when dependencies weaken, rather than needing to provision new capacity mid-outage. Applied here, evaluate running paths, fresh-boot paths, and config-change paths separately.

For instance, if committing to sustain intake upon losing one fault domain, measure pre-warmed remaining capacity or prove new-resource provisioning truly works. If only running sessions hold cached keys, fresh instances may fail to decrypt data; never merge both states into "KMS outages have zero impact."

Secrets and keys carry lifetimes, versions, usage bounds, and revocation policies. Dependency outages never permit extending expired credentials indefinitely, dumping secrets to arbitrary temp files, or storing decrypted plaintext to dodge KMS. Where key-material caching is approved, bound lifetimes, protect memory/storage, support invalidation, and document accepted risks.

Verify recovery operations when primary admin channels fail. If break-glass paths exist, pre-prepare them with narrow scope, strong identity verification, auditing, and expirations. Runbooks cannot rely solely on tools inside the failing domain without verified alternatives.

## 11. Detecting, communicating, and retaining evidence during degradation

Observability must tie dependency failures to user outcomes. Core metrics include business completion rates, end-to-end latency, per-dependency wait times, timeouts, real outbounds, retries, circuit rejections, saturation, data staleness, backlogs, and work ages. Counting HTTP `200`s fails when payloads are fallbacks or core actions never finished.

Distinguish "zero errors observed," "zero requests," and "lost telemetry." When shared logging clogs, apps should not block requests forever waiting to emit logs. Mandatory audits for sensitive actions require durable persistence contracts or halting the action; never silently drop audits under the same policy as routine diagnostics.

Minimal records can include dependency ID, operation class, region scope, error type, effective deadline, attempt counts, business outcome status, config version, and suitable correlation IDs. Never dump tokens, passwords, keys, cookies, assignment content, or secret query URLs into logs just to debug outages. Metric labels require bounded cardinality; tie tenants in access-controlled investigation stores if needed rather than making every user ID a label.

User messages must preserve accurate semantics. "Received, scanning file" differs from "submitted successfully and valid"; "outcome undetermined, look up using this ID" differs from "failed, create a new submission." Clients need clarity on retryable states, reused identifiers, and allowed wait intervals. Never expose topology, secrets, or other tenants' states in API errors.

Liveness checks must avoid mass restart loops over temporary shared dependency failures when restarts cannot fix root causes. Readiness must match traffic classes an instance can serve and how load balancers actually consume that signal. Never drain every instance from all flows when allowed flows remain serviceable, unless system safety policies require full halt.

Alerts must tie to impact and actionable triggers. Example: alert if submission intake fails continuously for 60 seconds, or oldest scan job age tops 10 minutes under defined load. These are illustrative thresholds; integrity violations or unauthorized grants demand severity-based response without waiting for availability windows. Record telemetry gaps so blind spans never count as healthy time.

## 12. Defining measurable service and recovery targets

SLOs must define flows, eligible request sets, success outcomes, measurement windows, and data sources. For submissions, success may mean issuing receipts backed by mandatory persistence steps; for file processing, add targets from intake to scan completion. Separate both targets so fast intake acks do not mask downstream processing delays.

Never derive flow SLIs solely from provider SLAs. In a naive serial model requiring four independent dependencies each meeting 99.9%, the product is `0.999^4 ≈ 99.6006%`. That is merely a probability model under strong independence assumptions; monthly SLAs, correlated failures, traffic shapes, and fallbacks prevent deriving real numbers by direct multiplication.

Recovery targets need start and end timestamps. For example, submission recovery time runs from fault injection until the system restores defined intake levels across a sustained window while controls and data meet conditions. One successful probe or green dashboard is insufficient as an end marker.

RTO is recovery time objective; RPO expresses acceptable data loss via recovery point, typically in time. Explicitly state data scope and scenarios. Beyond RPO, submission flows may set an explicit invariant that every confirmed receipt reconciles to usable data under the committed fault model. Never turn a scoped invariant into a claim of zero data loss across all disasters.

| ID | Illustrative requirement | Related risk | Required evidence |
|---|---|---|---|
| DEP-01 | Every priority flow catalogs direct, indirect, and startup/recovery dependencies | R-DEP-01, R-DEP-07 | Flow diagrams, owner-assigned inventory |
| DEP-02 | Each failure mode in matrix documents outcome classification, behavior, and invariants | R-DEP-02, R-DEP-03, R-DEP-05 | Per-operation and adapter matrices |
| DEP-03 | Recommendation profile obeys 1,200 ms deadline, max 2 attempts, and Section 6 component budgets | R-DEP-01, R-DEP-06 | Adapter and end-to-end measurements in published fixture |
| DEP-04 | Widget never exceeds 16 real concurrent attempts per instance; instance caps and outbound sources inventoried | R-DEP-01 | Resource metrics and dependency-side request counts |
| DEP-05 | When policy cannot verify grade/role edits, write no data and dispatch no commands; never use default/cached allow | R-DEP-02 | Before/after state checks and related queues/outboxes |
| DEP-06 | Submission receipts confirm only after content, metadata, and outbox meet intake persistence contract | R-DEP-03 | Receipt records, content checks, and transactions |
| DEP-07 | Post-write response loss leads to same-ID lookup/reconciliation; never auto-create new submissions | R-DEP-03 | Commit/ack fault injection and business counting |
| DEP-08 | Files awaiting scan stay quarantined; all normal download paths verify state and permissions | R-DEP-02, R-DEP-05 | Download URL/API tests while scanner fails |
| DEP-09 | Failover targets only approved destinations meeting identity, data, write-authority, and capacity criteria | R-DEP-04, R-DEP-05 | Partition, stale-data, and target-check scenarios |
| DEP-10 | Queues/outboxes cap storage and age; at limits, halt intake per contract rather than faking success | R-DEP-01, R-DEP-03 | Queue-full tests and backlog-age measurements |
| DEP-11 | Replay, retry, and recovery load stay within domain-wide dependency budgets, not just per-instance | R-DEP-06 | Multi-instance drills with backlogs |
| DEP-12 | Logs, audits, and metrics separate unknown states, fallbacks, and missing telemetry; zero secrets logged | R-DEP-08 | Sample records and observability-loss tests |
| DEP-13 | Recovery plans verified even when control plane, secrets, or image registry are unavailable | R-DEP-07 | Runbooks and scenario-based drill evidence |
| DEP-14 | Changing providers, topology, quotas, SDK retries, or authz policies triggers updating assumptions and criteria | All | Spec versions, configs, and change records |

Fields lacking real data must become tracked decision items with owners and due dates, rather than filling defaults and marking accepted. SLOs, recovery targets, and safety invariants complement each other: hitting latency while misgranting permissions still violates requirements.

## 13. Specification template for a core behavior

Requirements should be concrete enough for testers to know trigger conditions, allowed/forbidden side effects, and evidence sources. The following template is illustrative requirement documentation, not framework configuration:

```yaml
id: DEP-05
scope: sensitive-grade-or-role-write
risk_refs: [R-DEP-02]
preconditions:
  - request_has_passed_required_local_identity_and_input_checks
  - operation_requires_a_current_valid_policy_decision
failure_conditions:
  - policy_deadline_exceeded
  - policy_connection_unavailable
  - policy_response_fails_required_integrity_or_schema_checks
  - policy_call_rejected_by_local_resilience_controls
required_behavior:
  - do_not_modify_protected_grade_or_role_state
  - do_not_publish_or_persist_a_command_that_would_bypass_the_missing_check
  - do_not_substitute_default_allow_or_cached_allow
  - distinguish_unverified_policy_from_valid_deny_in_internal_outcome
  - return_temporary_failure_per_api_contract_without_internal_secrets
  - emit_a_correlatable_event_under_the_approved_data_policy
acceptance:
  - protected_business_state_is_unchanged_for_all_injected_failure_cases
  - no_unauthorized_effect_is_triggered_by_fallback_or_late_completion
  - public_response_does_not_claim_a_bad_password_for_policy_outage
verification:
  - observe_database_state_and_relevant_outbox_or_queue
  - test_delayed_policy_results_after_the_api_deadline
  - test_direct_api_worker_and_fallback_entry_points
owner: learning_api_team
```

The "late-arriving result" part matters: a callback after the deadline must not continue writing grades if the request already ended along the missing-precondition branch. Design task lifecycles, transactions, and async commands so security preconditions enforce right where side effects happen, not solely at the initial controller.

This template must also link to policy versions, API contracts, environments, and verification fixtures of the real system. For instance, fixtures list instance counts, concurrency, payloads, tenant datasets, warm-up duration, fault injection points, measurement sources, and cleanup. A `PASS` lacking measurement boundaries or reconciled data states struggles to serve as evidence.

## 14. Test matrix and recovery drills

Testing must cover silence, wrong replies, and late replies. Use mock dependencies or authorized fault-injection environments able to inspect real requests, control timing, and drop responses at exact points. Test data must fit authorized scopes; the following cases are acceptance plans, not claims of runs executed inside educational docs.

| Case | Stimulus | What must be proven |
|---|---|---|
| T01 — Disconnect | DNS/connect failure to a dependency | Ends on deadline; accurate failure scope; trust checks intact |
| T02 — Hung result | Open connection never returns body/result | Held resources and running tasks capped; cancellation observed |
| T03 — Partial failure | One tenant/shard/region fails | Healthy scopes unblocked; zero cross-tenant data leaks |
| T04 — Private quota | One account gets `429` per provider contract | Retries and admission obey limits without spreading faults to all accounts |
| T05 — Corrupt data | HTTP success yet schema/checksum fails | Data rejected rather than treated as business success |
| T06 — Bad identity | Invalid TLS/signature/issuer | Checks never downgraded to continue; security classification logged |
| T07 — Policy loss | All grade/role-edit branches hit policy failure | No writes, no commands emitted, no default allow |
| T08 — Expired service credential | Outbounds rejected due to service identity | Not mislogged as user bad password; secrets never extended past policy |
| T09 — Stale cache | Expired, wrong-tenant, or revoked-permission cache | Usage bounds honored; no permissions granted from ineligible caches |
| T10 — Store failure | Object write fails before durable proof | No false acceptance receipt returned |
| T11 — Post-commit response loss | Metadata/outbox committed yet client sees timeout | Same-ID lookup works without duplicate side effects |
| T12 — Late write | Status query runs ahead of a late commit | Never concludes unreceived too early or deletes valid objects |
| T13 — Broker down | Object and intake transaction succeeded; broker unreachable | Outbox holds work within limits; receipts truthfully mean pending |
| T14 — Scanner down | File received, unscanned | File stays quarantined; no download paths bypass state |
| T15 — Backlog full | Storage or work age hits threshold | Accurate admission and messaging; zero silent drops |
| T16 — Surge load | Multiple clients/SDKs/workers retry concurrently | Total attempts and resources stay within specified budgets |
| T17 — Failover/partition | Old and new targets both reachable | Write authority, fencing, or equivalents preserve invariants |
| T18 — Stale replica | Standby lacks recent data/permission edits | Neither reports full recovery nor grants wrong permissions |
| T19 — Shared fault | Lose DNS/KMS/IAM shared by primary and standby | Plans do not rely on false independence assumptions |
| T20 — Fresh startup | Old instances run yet image/secret/control plane fails | Measure current serving separately from scaling/recovery |
| T21 — Telemetry loss | Log/metric transport blocked | Zero request deadlocks; evidence gaps surfaced; audits obey contract |
| T22 — Recovery with backlog | Dependency returns with large pending queues | Rate-capped replays; interactive traffic retains capacity without uncontrolled bursts |
| T23 — Permissions change while waiting | Permissions revoked before job replays | Current permission policy enforced at execution time |
| T24 — Failback | Return to primary after reconciliation | Data, write authority, credentials, and quotas remain valid; no bad state flips |

An end-to-end drill can start with normal submission load, take down the broker, slow the scanner, accumulate backlog, then drop one storage domain while several requests commit. When dependencies return, keep interactive load running and observe replay. The aim is uncovering interactions across mechanisms rather than testing each in isolation.

Evidence sets include app/config versions, topology, fault timestamps and points, eligible traffic, target-side outbound counts, receipt/content/metadata states, backlog age, active resources, and milestones meeting recovery criteria. For successful responses, verify data stays genuinely accessible by authorized principals. For failed or undetermined responses, inspect side effects and reconciliation capability.

Tests require scope, accountable owners, stop conditions, and test-data cleanup. Once a verification passes, extend or repeat only when changes, defects, or unresolved assumptions arise; evidence quality matters more than rerunning identical conditions.

## 15. Embedding requirements into the development lifecycle

In requirements, define priority flows, assets, failure modes, invariants, and permitted degraded outcomes. In design, map them to topology, failure domains, resource budgets, consistency, and recovery paths. In implementation, inspect how clients/libraries enforce timeouts, retries, cancellation, caches, and permissions where side effects occur.

During acceptance and operations, keep identical specified success semantics, versioned evidence, and visibility across both degradation and recovery phases. Business owners decide minimum serving levels, wait bounds, and messaging states; platform teams provide infrastructure limits; security teams define non-negotiable conditions. Provider SLAs never replace those internal decisions.

Changes triggering requirement review include adding providers, switching regions, altering quotas, raising autoscaling, editing SDKs, adding gateway retries, changing key-issuance, changing idempotency retention, or updating permission policies. Every change can invalidate prior assumptions about failure domains, load, or data freshness.

Hallmarks of incomplete specifications include: "retry on error" without caps; "use cache" without tenant and staleness limits; "auto-failover" ignoring write authority; "received" without save proof; "recovered" based solely on health pings; or "zero data loss" omitting datasets and incident models. Convert each phrase into conditions, behaviors, and verification sources.

Dependency failures are normal design expectations. A specification achieves its purpose when readers can tell which functions remain served, which security conditions stay mandatory, which data was committed, and which evidence allows concluding recovery is complete.
