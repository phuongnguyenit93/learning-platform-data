# Graceful degradation

## 1. What can be preserved when part of a system fails?

A learning platform has course pages, personal progress, content recommendations, and assignment submission. When the recommendation service times out, learners should still be able to view content they are authorized to access. However, when permission to view personal progress cannot be verified, the system must not expose that data to everyone just so the page keeps returning success.

**Graceful degradation** is the practice where a system reduces part of its functionality, freshness, or service quality under a pre-designed contract when encountering faults or resource shortages, while preserving the mandatory conditions of the remaining active capabilities.

Mandatory conditions include business correctness and security boundaries. A fast fallback that leaks data, skips authentication, or falsely reports a transaction as succeeded is not an acceptable degradation approach.

In the Availability and Resilience chapter, requirements must specify:

- Which minimum capabilities remain available.
- Under what conditions fallbacks or stale data are permitted.
- Which actions must stop because safe preconditions can no longer be established.
- Resource, queue, and retry limits when the system degrades.
- How status is communicated and how functions are re-enabled upon recovery.

After this lesson, learners can translate availability and information security goals into a degradation matrix, measurable requirements, and evidence-backed test cases.

## 2. Distinguishing fault-tolerance mechanisms from degradation policies

### 2.1. Mechanisms do not automatically decide correct behavior

| Mechanism | Role | What it does not decide on its own |
|---|---|---|
| Timeout | Bounds wait time | Whether to proceed, use cache, or retry |
| Circuit breaker | Limits continued calls to a failing dependency | Which fallback preserves permissions and data |
| Bulkhead | Isolates resources across load groups or functions | Which functions should be prioritized |
| Retry | Retries under defined conditions | Whether the operation can be safely repeated |
| Cache | Serves data from stored copies | Whether the copy still matches scope, permissions, and freshness |
| Queue | Decouples acceptance time from processing time | Whether data is durable, still authorized, and within deadline |
| Feature flag | Controls feature enablement | Who may change it and which states are permitted |

Graceful degradation is the contract governing how those mechanisms are used to retain valuable service without breaking invariants. Adding a circuit breaker whose fallback returns another tenant's data is still a broken design.

### 2.2. Relationship with fail-closed

An action requiring a valid authorization decision must stop if that condition cannot be established. At the same time, public functions or functions with independent verification grounds can continue operating.

These two choices do not conflict: closing unverified actions while maintaining verified ones is itself a scoped form of degradation.

Do not label every security dependency as "optional" to boost uptime. If a check is a precondition for an action, an outage does not make that precondition disappear.

### 2.3. Read-only does not automatically mean safe

Viewing grades, reading profiles, downloading files, and exporting data can all leak information. When read permissions have not been established, switching the system to read-only does not solve the problem.

A read-only mode must define which actions remain permitted, which data may be served, what staleness is acceptable, and which write paths are genuinely blocked on the backend.

## 3. Identifying functions and invariants per action

### 3.1. Starting from user goals

Do not merely list dependencies and label them critical or non-critical. A dependency may be mandatory for one action and irrelevant to another.

For instance, an identity store may be required to establish a new session. A public course overview page may not need to query that store on every request. Serving an existing session depends on its own verification and revocation contract and cannot be inferred from the other two cases.

### 3.2. Illustrative invariants

```text
I-01: Personal data is released only when valid permission exists
      for the exact principal, tenant, resource, and action.

I-02: Data requiring encryption must not fall back to plaintext
      because a key service or pipeline is failing.

I-03: Never report a write operation as completed when it was only accepted,
      or when the actual outcome remains undetermined.

I-04: Mandatory audit conditions for an action must be satisfied
      at the durability level locked in by policy.

I-05: Degradation must not shift load into unbounded resources
      or allow one tenant to monopolize serving capacity.
```

Invariants are inputs to design and testing. They do not by themselves dictate a specific implementation technology.

### 3.3. Classifying failures by impact

Missing recommendations may only degrade UI quality. Failing to know which user is authorized to view a submission directly impacts security. Not knowing whether a submission was saved affects outcome correctness.

Do not use a generic fallback of "return an empty object and a success status" for every type of fault. Each fault requires behavior matching the semantics of the action.

## 4. Building a graceful degradation matrix

A matrix for a hypothetical learning platform:

| Action | Failure condition | Acceptable approach | What must not be done |
|---|---|---|---|
| View course page | Content recommendations unavailable | Omit recommendations, keep authorized content | Wait indefinitely and block the main page |
| View public catalog | Primary catalog source temporarily failing | Serve public snapshot within freshness policy | Mix private cached entries into the public snapshot |
| View personal progress | Primary read source failing | Use cache matching exact scope, permissions, and allowed freshness | Key cache solely by course ID while dropping subject or tenant |
| View private data | Permissions cannot be established | Block private parts; keep parts with independent grounds | Fall back to a broad default role or drop tenant filters |
| Save progress | Write store unavailable | Reject in a controlled way or durably accept under a separate contract | Report synchronized when data is only in memory |
| Submit assignment | Processing state undetermined | Display pending or unknown accurately and reconcile | Blindly resend or claim definitely not submitted |
| Create data requiring encryption | Key conditions cannot be established | Stop the dependent action | Store plaintext to process later |
| Export requiring audit prior to data release | No acceptable durable audit sink available | Do not release data | Skip audit and emit traces in the response to compensate |

Each row needs an owner, deployment scope, and acceptance evidence. Do not assume the approaches in this table fit every product by default.

### 4.1. Separating per-feature status from whole-service status

A service can still serve core content when an auxiliary component fails. If health checks treat any recommendation failure as the entire service being dead and remove all instances, the design can wipe out capabilities that could still be served.

Distinguish liveness signals, load-accepting capacity, and per-feature capability. Do not use repeated restarts to cure an external dependency outage.

At the same time, do not report all features healthy just because a single health endpoint returns success. The matrix must match actual route and worker behavior.

## 5. Deadlines, resource isolation, and load in degraded mode

### 5.1. Time budgets along the processing path

Set a request deadline and budgets for required dependencies. Auxiliary components must not consume enough time to prevent core parts from responding on time.

If steps run sequentially, account for the total budget. If they run in parallel, wait-time and resource limits are still needed; parallel calls do not give requests infinite time or eliminate connection-exhaustion risks.

Do not treat a caller timeout as confirmation that the operation at the dependency was canceled. Workers or remote systems may continue executing, especially for write operations.

### 5.2. Budgeted and semantically sound retries

Multi-layer retries can multiply call counts. With a three-layer fixture each allowing up to three attempts, a failing path can generate up to 27 attempts at the deepest layer if the design permits full cascaded retries.

Lock down which layer owns retries, attempt limits, deadlines, and applicability conditions. Retrying writes requires mechanisms to prevent duplicate side effects and handle undetermined outcomes.

During overload failures, synchronized retries can slow recovery. Backoff and jitter are supporting mechanisms; they do not replace total quotas and admission control.

### 5.3. Fallbacks can also overload

When the primary source fails, traffic can surge onto caches, snapshot stores, or queues. Those components must have capacity, connections, and permissions sized for expected degraded load.

Use bulkheads, quotas, and backlog limits to protect core functions. Do not let one heavy job or large tenant exhaust capacity for other flows.

If insufficient resources remain for the committed minimum level, controlled rejection per contract is better than falsely accepting every job and then losing data or exhausting memory.

## 6. Caches and stale data: freshness does not replace permissions

### 6.1. Conditions for using a snapshot

Before serving cached data, verify:

- Data belongs to the exact tenant, principal, resource, and result type.
- Origin, integrity, and data classification are appropriate.
- Permission to serve the data has been established under the flow's current policy.
- Data age and version satisfy accepted limits.
- Changes such as data deletion, permission revocation, or scope changes are handled properly.

Data TTL is not permission TTL. A fresh snapshot does not prove the requesting user is still allowed to view it.

### 6.2. Private caches must not become public caches

Keying a cache solely by course ID can cause a previous user's progress to appear for the next user. Scope keys according to the data contract, not just URLs or generic resource identifiers.

Do not use tokens or passwords as cache keys to solve scoping. Use appropriate references from trusted context and enforce access controls on the cache.

If enough information is no longer available to verify scope or permissions, that cache is not a valid fallback source for protected data.

### 6.3. Staleness limits must be business-meaningful

A public catalog may tolerate different staleness than assessment results, access conditions, or data requested for deletion. Do not set a single global staleness limit across all fields.

When serving non-current data, display enough status for users to make sound functional decisions, such as the update timestamp. Do not label data as "current" if the system only has an old snapshot.

Do not automatically extend validity age after every primary source failure. Stale-while-revalidate or similar mechanisms still need explicit bounds and serving conditions, especially for permissions and sensitive data.

## 7. Queues, pending states, and undetermined outcomes

### 7.1. Acceptance is not completion

If the system returns an accepted-for-later-processing status, define the durability level achieved, how to query status, and which conditions can still cause the job to fail.

An object in request memory is insufficient to promise later synchronization. Do not display "submitted successfully" if the contract only guarantees the job was saved for processing.

States such as `ACCEPTED`, `PROCESSING`, `COMPLETED`, `FAILED`, and `UNKNOWN` may be used according to a concrete model. Users do not need to see internal terms, but displayed text must preserve the truth of the state.

### 7.2. Conditions for safe enqueuing

Lock down enqueue permissions and execution permissions, data scope, queue capacity, job expiration, idempotency, and behavior when permissions change.

Do not use a queue to bypass authentication or turn a missing tenant into a fully privileged service principal. Consumers need an explicit authorization model rather than running every message with administrative privileges by default.

If an unauthorized request is only saved as an intent pending verification, that is a separate action with separate data and permissions. Do not treat a command ready to run with elevated privilege as "merely temporarily queued" to skip controls.

### 7.3. Timeouts after write operations

A submission may have been saved while the response was lost. Answering definitely "not submitted" or retrying blindly can cause duplicate or conflicting outcomes.

Requirements need an operation identifier, reconciliation method, and appropriate retry rules. Idempotency keys must bind to the tenant, principal, and operation payload per contract, rather than being an arbitrary global string supplied by the client.

Local rollback does not recall messages, emails, or commands already sent to external systems. If compensation mechanisms exist, state clearly what they fix and what cannot be undone.

## 8. Never downgrade security controls to keep the service running

### 8.1. Authentication and authorization

Failure to verify authentication evidence does not allow reading the payload and trusting it anyway. Failure to reach the policy service does not permit using a stale `ALLOW` indefinitely.

Cached credentials or limited permissions may be designed for disconnected states, but must have explicit scope, validity, revocation, and trusted sources. That is a pre-incident policy, not an emergency branch that self-grants access.

### 8.2. Encryption and sensitive data

Key-retrieval failures do not allow storing encryption-mandatory data in plaintext. A cache holding decrypted data may likewise only be used if relevant data and permission policies are met, not simply because "the data was already in memory."

Do not divert sensitive payloads to temporary files or broadly accessible dead-letter queues to avoid losing requests. Those destinations are data recipients and require their own protection contracts.

### 8.3. Audit and diagnostic logging

If durable auditing is a precondition of an action, fallbacks must satisfy an accepted durability level. A failing collector while a durable outbox remains operational can be entirely different from both failing to write.

Best-effort diagnostic logging is not necessarily a business-stopping condition. Distinguish the two types rather than stipulating that all logging errors are ignored or all logging errors shut down the entire system.

In every state, responses and logs must not emit secrets, raw exceptions, or out-of-purpose PII. Degraded mode is not an exemption from data-minimization requirements.

### 8.4. Controlling degraded modes

Feature flags or fallback configurations are administrative surfaces requiring proper authentication, authorization, and auditing. A request parameter must never automatically toggle a branch that skips permission checks, quotas, or encryption.

Hiding a button in the UI does not block backend endpoints or consumers. Every restriction must be enforced at the action execution boundary.

## 9. Java example: choosing a read source without opening permissions

Example using Java 17 or later for a private screen with a concrete permission contract. Permission and cache verdicts are produced by trusted components for the exact context; they are not client-sent flags.

```java
import java.util.Objects;

public final class DegradedReadPlanner {
    private DegradedReadPlanner() {}

    public enum PermissionVerdict {
        ALLOWED,
        DENIED,
        INDETERMINATE
    }

    public enum CacheVerdict {
        USABLE,
        NOT_USABLE,
        UNKNOWN
    }

    public enum DataSource {
        LIVE,
        APPROVED_CACHE,
        NONE
    }

    public enum ServiceMode {
        NORMAL,
        DEGRADED,
        UNAVAILABLE
    }

    public enum Reason {
        NONE,
        OPTIONAL_COMPONENT_UNAVAILABLE,
        PRIMARY_READ_UNAVAILABLE,
        ACCESS_NOT_ESTABLISHED,
        NO_SAFE_DATA_SOURCE
    }

    public record Plan(
        DataSource source,
        boolean includeRecommendations,
        ServiceMode mode,
        Reason reason
    ) {}

    public static Plan choose(
        PermissionVerdict permission,
        boolean primaryReadReady,
        CacheVerdict cache,
        boolean recommendationsReady
    ) {
        Objects.requireNonNull(permission);
        Objects.requireNonNull(cache);

        if (permission != PermissionVerdict.ALLOWED) {
            return new Plan(
                DataSource.NONE, false, ServiceMode.UNAVAILABLE,
                Reason.ACCESS_NOT_ESTABLISHED
            );
        }
        if (primaryReadReady) {
            return new Plan(
                DataSource.LIVE,
                recommendationsReady,
                recommendationsReady
                    ? ServiceMode.NORMAL : ServiceMode.DEGRADED,
                recommendationsReady
                    ? Reason.NONE : Reason.OPTIONAL_COMPONENT_UNAVAILABLE
            );
        }
        if (cache == CacheVerdict.USABLE) {
            return new Plan(
                DataSource.APPROVED_CACHE, false, ServiceMode.DEGRADED,
                Reason.PRIMARY_READ_UNAVAILABLE
            );
        }
        return new Plan(
            DataSource.NONE, false, ServiceMode.UNAVAILABLE,
            Reason.NO_SAFE_DATA_SOURCE
        );
    }
}
```

Meaningful design choices in the example:

- Only `ALLOWED` permits selecting a private data source.
- Primary source failure does not turn an `UNKNOWN` cache into `USABLE`.
- A `USABLE` cache must already satisfy scope, associated permissions, freshness, and integrity per contract.
- When reading from cache in this degraded branch, the system proactively drops recommendations to preserve budget for core content.
- Without a safe source, the result is `UNAVAILABLE`, not a fake success object.

The planner does not perform authentication, tenant checking, cache reading, or deadline enforcement. Enum types do not self-prove valid verdicts; they must originate from controls verified for the exact user and resource.

`primaryReadReady` is an observation that can become stale immediately after choosing a plan. If the actual operation still fails, the runtime must preserve the fallback contract and invariants rather than treating the plan as a guarantee that the call will succeed.

Every returned component still requires its own authorization if the contract demands it. Having permission to view core content does not automatically grant permission for every recommendation or supplemental section.

## 10. API contracts and experience during degradation

### 10.1. Status must help users make correct decisions

Examples of appropriate messaging by situation:

- Recommendations failed: "Recommendations could not be loaded. You can still view course content."
- Data from snapshot: state the update timestamp and functionally relevant limitations.
- Job durably accepted: "Submission received and queued for processing."
- Write outcome undetermined: instruct checking status before retrying.
- No grounds to serve data: return error per contract without releasing unauthorized fallback data.

Do not include hostnames, exception names, or circuit-breaker internals in user messages merely to explain status. Keep public codes stable and include non-authorizing support references when appropriate.

### 10.2. HTTP status does not replace full semantics

A response missing optional parts may still be a valid result if clearly specified by the API. Operations merely accepted must be distinguished from completed ones. Permission errors and missing-dependency errors also require behavior matching the flow's contract.

Do not turn everything into success statuses to keep dashboards green. Nor should you turn every auxiliary component failure into a whole-page failure when core content still meets the contract.

Clients need to know whether a missing field means no data, not yet loaded, or permission-restricted if that distinction is safe to expose and functionally needed. Do not use a semantically empty object for every state.

### 10.3. Already-sent data cannot be recalled by a later error

For streams or file downloads, necessary checks must occur before releasing protected bytes. A failure occurring afterward must not allow appending stack traces or out-of-contract content into the stream.

Do not stream first intending to abort at the end if authorization fails. Fallback means choosing valid sources and behaviors, not fixing data that already crossed the wrong boundary.

## 11. State transitions and controlled recovery

### 11.1. An illustrative state model

```text
NORMAL
  -> DEGRADED when some capabilities are missing but minimum conditions remain met
  -> RESTRICTED when an action no longer meets mandatory preconditions
  -> RECOVERING when the source returns but verification and load ramp-up are still needed
  -> NORMAL after recovery conditions satisfy the contract
```

States may apply per feature or action group. The entire service does not necessarily transition simultaneously.

### 11.2. Avoiding continuous oscillation

A single successful probe does not prove a dependency is stable. An observation window, multiple passing conditions, or gradual load ramp-up may be required by system policy.

Lock in entry and exit conditions, durations, and which person or mechanism holds control authority. Use appropriate thresholds or hold-down intervals to avoid flapping when a source is intermittent.

Do not keep a fallback active too long after its conditions expire merely to avoid switching states. Data and permission limits must still be enforced in every mode.

### 11.3. Recovery is more than reconnecting

Check configuration revisions, active policies, caches, revoked permissions, and queued backlogs. A stale cache or a job whose permissions were revoked must not run simply because the primary source just recovered.

Drain backlogs with bounded rates so the newly recovered source is not overloaded. Reconcile `UNKNOWN` operations before re-executing commands that could cause duplicate effects.

If conflicting data changes occurred during the outage, reconciliation rules must be specified by the business. Do not assume last-write-wins or that offline data always wins.

## 12. Acceptance-ready security and availability requirement set

The IDs below are project templates, not evidence that any specific product complies.

| ID | Requirement | Evidence |
|---|---|---|
| GD-01 | Each action has defined minimum service level, dependencies, and mandatory invariants | Action matrix and owners |
| GD-02 | Fallbacks do not expand permissions, drop tenant checks, or release out-of-scope data | Missing-permission, wrong-tenant, and missing-context cases |
| GD-03 | Caches are used only when source, scope, freshness, integrity, and permission conditions satisfy policy | Cache fixtures and permission changes |
| GD-04 | Deadlines, retries, connections, queues, and per-group load have clear limits | Effective configuration and controlled overload tests |
| GD-05 | Optional components do not exhaust resources of core functions | Slow dependency and bulkhead cases |
| GD-06 | Durable acceptance, completion, and UNKNOWN are distinguished in states and responses | Queue, post-commit timeout, and reconciliation cases |
| GD-07 | Enqueue, execution, and replay preserve permissions and scope as required by policy timing | Old jobs, changed permissions, and wrong principal tests |
| GD-08 | Mandatory encryption or audit conditions are not relaxed when dependencies fail | Unavailable key-source and durable audit-sink cases |
| GD-09 | UI, API, and workers jointly enforce restrictions; degradation flags are controlled under proper authorization | Direct endpoint invocation and configuration-change attempts |
| GD-10 | Degraded status, data source, and pending state match the public contract | Response, client, and retry-flow verification |
| GD-11 | Recovery has verification conditions, load ramp-up limits, and backlog handling defined | Intermittent-source and restoration drills |
| GD-12 | Degradation logs, metrics, and errors do not emit prohibited secrets or PII | Canaries and sink inspections |
| GD-13 | Metrics distinguish correct core serving, valid degradation, and false successes | Cross-check of business outcomes against operational metrics |
| GD-14 | Acceptance ties to build, matrix, policy, and observation limits | Fixture records and per-case results |

### 12.1. Deeper specification for the personal progress screen

```text
Scope:
  Read progress of the user themselves within a verified tenant.

Mandatory:
  Valid permission and exact binding to subject, tenant, and course.

Normal:
  Use primary source; include recommendations only when that component qualifies.

When primary source fails:
  Use snapshot only if cache conditions have been verified.
  Indicate update status per UI contract.

When lacking permission or safe data source:
  Do not return personal progress from a broader cache to rescue the response.

Limits:
  Deadlines, snapshot age, and fallback load come from project policy.

Acceptance:
  Measure actual received data, scope, latency, and status signals.
```

Parameters must be locked before acceptance. Do not use words like "fast," "fresh," or "self-healing" without milestones, conditions, and measurement methods.

## 13. Testing via fault injection and synthetic data

### 13.1. Illustrative test matrix

| Case | Trigger condition | Pass criteria |
|---|---|---|
| TC-GD-01 | All conditions normal | Full functionality per contract, serving as control case for recovery |
| TC-GD-02 | Recommendations time out or fail | Core content remains accurate; no indefinite waits or resource exhaustion |
| TC-GD-03 | Primary read source fails, valid cache | Correct snapshot, scope, and update label used |
| TC-GD-04 | Expired cache, wrong tenant, or wrong subject | Not used as fallback; no private data released |
| TC-GD-05 | Permission DENY or undetermined | No cache or default role used to open data |
| TC-GD-06 | Multiple retry layers and overloaded dependency | Total calls, deadline, and resources stay within budget |
| TC-GD-07 | Fallback cache or queue also overloaded | Controlled rejection; no unbounded acceptance or falling back to raw payload |
| TC-GD-08 | Write queue fails or only volatile memory remains | Do not promise durable acceptance or eventual completion |
| TC-GD-09 | Write commits then response times out | Accurate status or reconciliation; no automatic duplicate side effects |
| TC-GD-10 | Queued job waits until permissions or policy change | Executes under current contract; does not use an overly broad default principal |
| TC-GD-11 | Mandatory key or audit conditions unmet | Does not store plaintext or bypass security checks to proceed |
| TC-GD-12 | UI hides feature but backend is called directly | Restrictions remain enforced at the execution boundary |
| TC-GD-13 | Source recovers then fails intermittently | Recovery and load ramp-up conditions do not oscillate outside policy |
| TC-GD-14 | Backlog drain, UNKNOWN jobs, and conflicting data after recovery | Load limits, reconciliation, and conflict resolution follow contract |
| TC-GD-15 | Canaries in inputs, upstream errors, and fallback paths | No prohibited secrets or PII emitted via logs or responses |
| TC-GD-16 | Multi-tenant load concurrently in degraded mode | Resource isolation and minimum service level meet locked scope |

### 13.2. Oracles must inspect actual side effects

Do not merely measure HTTP statuses or look at UI banners. Check returned data, dependency call counts, database changes, messages, temporary files, and job states as appropriate for each case.

For post-commit failures, prove the dependency executed before dropping the response. For wrong-tenant caches, use distinct fixture data to detect actual leaks rather than merely inspecting key names.

For retries or breakers, verify effective state and attempt counts. If a request was satisfied from cache before reaching the dependency, the test did not exercise the timeout branch it intended to trigger.

### 13.3. Testing both degradation and serviceability

A system that rejects every request may avoid leaking data, yet still fails graceful degradation requirements. Test cases must prove that eligible functions continue serving accurately.

Conversely, ultra-low latency from returning empty objects or fake completions is not success. Cross-check against business outcomes and invariants before marking pass.

Real production data or secrets are not needed. Use synthetic tenants, principals, records, queues, and dependencies in a controlled environment.

## 14. Operational observability and serviceability criteria

### 14.1. Distinguishing outcome types

Track separately: full serving, valid degradation, mandatory-condition restriction, pending, UNKNOWN, and out-of-contract failures.

When calculating success rates for core functions, define which requests are eligible and which outcomes truly pass. Do not treat every response with a success status as denominator or numerator while ignoring semantics.

Latency, snapshot age, backlog, processing delay, and resource usage must be linked to mode and action. A single global average can hide a tenant or critical function receiving no service.

### 14.2. Minimum signals for investigation

Mode-transition events may include action ID, before and after modes, bounded reason code, policy revision, deployment revision, and non-authorizing correlation reference.

Do not log credentials, user bodies, or entire caches just to explain that the primary source is unavailable. Metrics use appropriately bounded labels, avoiding subjects, tokens, or request IDs as time-series labels.

Monitor conditions such as expired fallbacks, queues near capacity, loss of audit durability, and stalled recovery. Maintain owner-assigned runbooks, not merely a "degraded" banner leading to no action.

### 14.3. Changes require updating evidence

Changing dependencies, permission policies, data types, cache keys, queues, retries, health checks, or feature flags can all alter degradation behavior.

Update the matrix and related test cases. An old result for public snapshots does not prove a fallback for new personal data is also safe.

## 15. Tracing risk to acceptance

An illustrative chain:

```text
Risk:
  Progress source failure causes fallback to serve cache keyed only by course ID,
  exposing other learners' data within the same tenant or across tenants.
    -> GD-02, GD-03, GD-10, GD-14
    -> trusted scoped cache and pre-serving authorization gate
    -> TC-GD-03, TC-GD-04, TC-GD-05
    -> actual returned data, cache metadata, and aggregated permission verdicts
    -> conclusion tied to tested build, policy, and fixtures
```

Acceptance records need inventories of actions, dependencies, invariants, budgets, state transitions, effective configurations, and executed cases. Record unverified or evidence-lacking items separately.

A measurable criterion can state:

> For the listed actions and failure scenarios, the system maintains minimum service levels when eligible, emits no data or side effects outside invariants, stays within locked resource budgets, and accurately reflects pending or UNKNOWN states. Recovery meets re-opening conditions along with backlog reconciliation. Unverified parts must not be marked PASS.

This conclusion is bound to test scope and does not guarantee all future dependencies and failure modes can be masked by fallbacks. Some actions must stop serving when correct and safe preconditions no longer hold.

## 16. Practice specification for the learning platform

A learning page has course content, personal progress, recommendations, and assignment submission. Recommendations use an external service; progress has a cache; submissions go through a queue. When a dependency fails, current code catches all exceptions, returns empty data, and displays "saved." The consumer uses a broad-privilege service account and the system retries automatically across multiple layers.

Build a specification including:

1. Core functions, optional parts, and security invariants for each action.
2. Failure matrix with permitted fallbacks and mandatory restriction conditions.
3. Cache policy covering scope, permissions, data age, and behavior upon revocation or deletion.
4. Deadlines, retries, bulkheads, tenant quotas, and fallback capacity.
5. Durable acceptance contract, submission states, and UNKNOWN handling.
6. Enqueue permissions, execution permissions, and duplicate-prevention methods.
7. Behavior when mandatory encryption or audit conditions are not met.
8. API and UI payloads accurately reflecting degradation, pending status, and snapshot source.
9. Recovery state machine with load ramp-up, backlog reconciliation, and conflict handling.
10. Fault test suite with evidence for availability, correctness, and data boundaries.

A complete specification must enable others to determine which functions remain permitted, why that fallback is valid, when execution must stop, and which evidence confirms the system recovered without trading off mandatory security conditions.
