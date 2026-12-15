# Fail secure

## 1. What is Fail secure?

**Fail secure** is the principle requiring a system to preserve defined protective conditions when a component, dependency, or processing step fails. Failures must not turn into access permissions, break data boundaries, or allow sensitive actions to complete outside policy.

For example, an API must check permissions before granting document read access. If the authorization service fails to respond, the API lacks basis to permit access. Fail-secure behavior in that situation is refraining from granting access while returning and recording the error per contract. The fact that the user is logged in does not replace the missing decision.

Protective states must be defined per action. For reading documents, that may mean returning no content when permissions are not established. For data export jobs, that may mean keeping files in a private area unpublished. For permission changes, that may mean writing no new change when approval conditions remain unverified.

Fail secure does not require every failure to halt the entire system. Functions may keep operating within designed safe boundaries, such as continuing to serve public content from approved sources while temporarily pausing private document sharing.

This principle becomes a useful security requirement only when answering: **which failure, impacting which action, what protective state applies, what is prohibited, and how is it verified?**

## 2. Distinguishing related concepts

| Concept | Meaning in requirements design | Example |
|---|---|---|
| Fail open | Failure leads to allowing or preserving passage past a control that needed evaluation. | Failing to reach the permission service results in allowing document reads. |
| Fail closed | When control conditions are unmet, close or deny the protected access path. | Lacking a valid permission decision results in returning no data. |
| Fail secure | Maintain required security invariants under in-scope failures. | No unauthorized reads, no publishing ineligible files, no reopening old permissions on restore. |
| Fail-safe defaults | Default state based on explicit allow conditions, rather than allowing by default unless forbidden. | No policy exists for a new action so permissions are not auto-granted. |
| Graceful degradation | Continue partial functionality within specified bounds when dependencies fail. | Pause bulk exports while still permitting lookups where permissions remain validly determinable. |
| Fail safe in safety contexts | Transition to a state reducing physical harm risk per safety objectives. | A physical system must analyze human-safe states during power loss. |

The terms fail secure and fail closed may be used nearly synonymously in some literature. In project specifications, concrete behavior matters more than labels: which path closes, what state is held, which data must not return, and which conditions allow resuming operation.

Information security and physical safety can have differing goals. Do not apply a blanket rule "always lock everything on failure" to every system type. Analyze assets, impacts, and protective obligations in real context.

### 2.1. Denying permission differs from being unable to evaluate permission

Distinguish at least three outcomes:

```text
ALLOW        Valid basis exists to permit within defined scope.
DENY         Policy was evaluated and does not permit.
UNAVAILABLE  Not yet evaluated or no trustworthy result available.
```

For a sensitive operation, neither DENY nor UNAVAILABLE grants execution rights, yet they may yield different responses, retries, and alerts. Dependency failures should not be inaccurately recorded as definitive conclusions that the user lacks permission.

Using only a Boolean and returning `true` on exceptions turns failures into allowances. Even when choosing Booleans, design must preserve error semantics and avoid default values that could open permissions.

## 3. End-to-end context: multi-tenant document sharing and export

Suppose a document management service serves multiple organizations. Each organization is a **tenant**, with its own users, documents, and permissions. Sensitive flows include reading documents, granting sharing permissions, revoking permissions, generating export files, and downloading export files.

The system comprises APIs, authentication mechanisms, a permission-policy service, permission caches, job queues, workers, a document store, a private file store, an audit system, and recovery procedures.

Invariants to maintain in the example:

1. Never return protected documents or metadata without valid allow basis matching the exact principal, action, resource, and tenant.
2. Never grant additional permissions when identity, delegation rights, or approval conditions remain unverified.
3. Never publish export files outside permitted scope, including when jobs fail or are resent.
4. Never replace encryption with storing or transmitting plaintext merely because data-protection mechanisms are unavailable.
5. Never report changes successful if actual state and mandatory evidence do not meet contract.
6. Never reopen sensitive access after recovery before permissions and required states are reconciled.

These invariants are a starting point. Continue identifying failure types, failure timings, and each component's obligations to know whether the design truly preserves them.

## 4. Building a failure model before choosing responses

### 4.1. Failures are not just timeouts

A dependency may respond fast yet return untrustworthy data. A permission decision may be structurally valid yet expired or meant for another resource. A component may operate only partially, causing state conflicts across locations.

| Failure group | Example | Security question to ask |
|---|---|---|
| No response | Permission service times out, key store unreachable. | Is there a still-valid allow basis? If not, which actions must stop? |
| Invalid response | Missing fields, malformed format, unverifiable source. | Are default values used or verification steps skipped? |
| Stale data | Permission cache has not reflected revocation; restored copy has old members. | What is the maximum permitted staleness, and for which actions? |
| Inconsistent state | Permission transaction committed yet response lost; file saved yet record incomplete. | What actually happened? Is resending safe? |
| Resource exhaustion | Queues, log buffers, or file storage full. | Are checks or trails dropped just to continue? |
| Config or deployment error | Policy failed to load, wrong verification key, debug mode accidentally enabled. | Do startup states and missing configs open access paths? |
| Time failure | Clock skew, unable to determine token or grant validity. | Is there sufficient basis to verify remaining validity? |
| Recovery failure | Data, permissions, sessions, and keys restored at different points in time. | Are discontinued permissions reactivated or ineligible files published? |

Failure models must state scope: process halt, node loss, network partition, storage failure, or which tampering vector is considered. One cannot prove "fail secure against all failures" with a few timeout tests.

### 4.2. Checking failures at each point of an action

A permission-modifying operation may pass through:

```text
Receive request
    -> authenticate
    -> check permissions and conditions
    -> write change with mandatory evidence
    -> complete transaction
    -> return result
```

Failure before writing data differs from failure after the transaction committed yet before the client receives the response. In the latter case, data may already have changed. Returning a network error does not automatically undo that change.

Therefore, define states such as not executed, succeeded, confirmed failure, and unknown outcome. Unknown states must never arbitrarily become successes or be assumed definitely free of side effects.

## 5. Defining protective states per action

| Action | Failure condition | Protective state in the example | What must be avoided |
|---|---|---|---|
| Read private document | Unable to verify valid identity or permission. | Return no protected content or metadata. | Returning cached data merely because the cache holds a copy. |
| Grant sharing permission | Missing approval result or delegation permission. | Create no new permissions. | Using a broad default role or treating errors as approved. |
| Revoke permission | Central log pipeline fails. | Enforce revocation policy and write durable evidence designed for this scenario. | Silently dropping logs or halting all revocations without a risk decision. |
| Generate export file | Permissions change or data reads fail mid-way. | Do not publish files contrary to policy; protect temp files and record accurate state. | Letting users download partial files containing out-of-scope data. |
| Download export result | Unable to verify current permissions per contract. | Do not start new downloads without valid basis. | Passing through merely because the user once created the job. |
| Store protected data | Unable to use required keys or encryption mechanism. | Do not silently write plaintext to "keep going temporarily." | Downgrading protection mechanisms without an accepted policy. |
| Reopen after recovery | Current permission state undetermined. | Keep sensitive paths unserved until protective conditions are confirmed. | Trusting all permissions from old copies as current permissions. |

No single response fits every action. Data reads may be rejected immediately; unstarted jobs may wait within permitted bounds; partially written operations may require reconciliation or compensation. Across all choices, security invariants must be explicit.

### 5.1. Controlled degradation requires explicit allow conditions

Suppose the permission service is temporarily unreachable. The system may be permitted to use a cached permission decision if that decision remains a valid basis per policy: exact principal, action, resource, tenant, expiration, and revocation bounds.

This is not a "if cached, allow" rule. If information needed to confirm the decision remains valid is missing, it cannot serve as an allow basis. Granting permissions or altering sensitive configs may also be prohibited from using cached decisions even if certain reads are permitted.

Policies must document data age limits, time sources, invalidation methods, and behavior when caches miss or err. Switching to an unbounded stale permission table on dependency failure is a permission-opening path, not controlled degradation.

## 6. Writing verifiable fail-secure requirements

A requirement template that can be used is:

```text
[Requirement ID]
For [action/asset], when [failure type] occurs at [processing point],
the system must [response and state to maintain].
Must not [prohibited disclosure, alteration, or privilege bypass].
Outcomes are recorded using [state, event, correlation ID].
Resumes operation only when [recovery condition].
Accepted when [observations and verification scope].
```

Thresholds must be set where meaningful, such as timeouts, cache freshness, revocation bounds, temporary file lifetimes, or backlog detection times. Thresholds must rest on risks and system capabilities; principle names do not supply default numbers.

### FS-01 — Cannot establish permission, cannot read protected data

> Prior to returning private documents, the API must have valid allow basis for the exact principal, action, tenant, and resource. Timeouts, unverifiable responses, missing mandatory attributes, or undeterminable validity must not turn into allowances. When no other valid policy-compliant basis exists, the API returns no protected content or metadata and records the outcome per the error contract.

**Acceptance criteria:** simulate listed failures, inspect responses, returned data, related queries or side effects, and security events. Include valid-principal success cases to avoid systems "passing" merely by rejecting everyone.

### FS-02 — Do not expand permissions when grant conditions are incomplete

> For permission-granting operations, the system may write changes only when identity, delegation permission, recipient/resource scope, and mandatory approval conditions are all valid. If any condition remains unevaluated, create no new permission. Do not use results from another request, resource, or policy version as defaults for the current request.

**Acceptance criteria:** test missing approval, lost permission-source connection, altered tenant, malformed responses, and request resends; no new permissions appear outside explicitly permitted cases.

### FS-03 — Data-protection mechanism failures create no plaintext paths

> For data required to be encrypted per policy, failures retrieving keys, verifying configs, or initializing protection mechanisms must not lead to writing or transmitting plaintext via fallback paths. Components must keep data within protected bounds, refrain from completing steps failing conditions, and handle temporary data per defined policy.

**Acceptance criteria:** make key dependencies or protection configs unavailable; inspect primary stores, temporary files, queues, and in-scope logs. No plaintext appears on unauthorized paths; functions not requiring that data may continue if meeting separate policies.

### FS-04 — Do not publish ineligible export results

> Workers must execute jobs within tenant and document scope established by authoritative records. Data-read errors, permissions no longer matching contract, or pre-publication verification failures must keep results undownloadable. Temporary files must not become public; retries must not expand scope or publish results that are no longer valid.

**Acceptance criteria:** inject faults before reads, mid-processing, before saving published state, and upon duplicate messages. Download paths, caches, and file stores return no results outside permitted conditions. Evidence must distinguish generated files from published files.

### FS-05 — Auditing failures have approved behavior per operation type

> For operations requiring durable evidence prior to confirmation, the system must not drop mandatory events merely because the central store is unresponsive. Consistent storage or an approved alternative mechanism must exist per action type. When recording can no longer be guaranteed, apply specified behavior and alert; never automatically enter a log-skipping mode.

**Acceptance criteria:** disrupt log delivery paths, fill buffers to capacity, and restart components per the failure model. Inspect business data, persisted events, responses, and alerts. Revocation or emergency paths specifically must be tested under their own policies rather than inferred from new-permission grants.

### FS-06 — Reopen functions after confirming protective conditions

> Following failure or recovery, sensitive functions may operate only when required identities, policies, permission data, keys, and business states satisfy defined conditions. A passing health check or reconnecting dependencies does not suffice to treat all states as safe. Old permissions, queued jobs, and download links must be reconciled within recovery scope.

**Acceptance criteria:** restore copies holding revoked permissions, start up missing policies, and restore files mismatched with job states. Open no unauthorized access paths; legitimate functions resume serving after completing confirmation steps.

## 7. Designing decision flows that do not turn failures into allowances

### 7.1. Separating evaluation, execution, and recording

A conceptual flow can be:

```text
1. Verify identity and request context.
2. Evaluate permissions for exact principal, action, and resource.
3. Classify outcome:
   - Valid ALLOW: proceed with exact scope and duration.
   - DENY: do not execute; respond with denial per contract.
   - UNAVAILABLE or contract-invalid result: do not open access;
     respond/wait with bounds per action policy.
4. Execute action under required consistency conditions.
5. Record outcome and evidence per commitments.
6. Return status reflecting what actually happened.
```

Valid identity is insufficient for step 3. Valid permission decisions also do not guarantee step 4 succeeded. Conditions must be enforced before the protected action, not merely logged afterward.

If one component consumes permission outcomes produced by another component, the contract must bind source, principal, action, resource, tenant, and validity. Receiving a data object named `decision` does not suffice to know it applies to the current request.

### 7.2. Defaults that easily lose protective states

| Default or handling | Risk | Requirement to set |
|---|---|---|
| Missing tenant falls back to a default tenant with real data. | Under-contextualized requests enter unauthorized scope. | Tenant must be established from authoritative context and checked against permissions. |
| Policy-load failure lets all actions run. | Failed startups or reloads become permission-opening paths. | Sensitive functions do not serve until required valid policies exist. |
| Unrecognized new decision values treated as allow. | Contract version changes break controls. | Unrecognized outcomes are handled as lacking valid allow basis. |
| Expired tokens or verification errors only log warnings. | Untrustworthy info still serves as valid identity. | Accept only evidence fully meeting authentication contracts. |
| Retries skip checks to reduce latency. | Retry paths hold broader permissions than initial attempts. | Retries preserve security semantics and re-evaluate conditions per policy. |
| Error messages include read data. | Final denial still discloses information. | Error responses and logging must adhere to data policies. |
| Reusing leftover user context from prior processing. | State bugs cause wrong identity or tenant. | Context binds explicitly per request/job and is never mis-reused across scope. |

These scenarios can appear even when the happy path is correct. Therefore, fail-secure requirements must cover exception branches, missing configs, incompatible versions, and restarts.

### 7.3. Timeouts, retries, and circuit breakers

Timeouts bound waiting; they do not produce permission outcomes. Retries should run only within defined budgets and conditions, never looping infinitely or skipping conditions because prior attempts failed.

Circuit breakers can pause calls to failing dependencies to protect resources. While a circuit is open, components must still enforce security policies: use already-permitted valid basis or refrain from executing sensitive actions. An open circuit state is not proof permitting access.

Define response timing, queue limits, observability, and half-open retry conditions. These choices support availability yet must never silently alter the semantics of allow, deny, or permission validity.

## 8. Mid-operation failures and undetermined outcomes

### 8.1. Do not equate response errors with zero side effects

Suppose a permission-granting API commits its transaction, yet the client connection drops before sending the result. The client sees an error while the permission was validly granted. If the client resends and the server treats it as a brand-new operation, the system can create duplicate history or side effects.

Contracts must allow re-determining outcomes via operation IDs or equivalent mechanisms. If idempotency keys are supported, specify which principal, tenant, request payload, and duration they bind to. Same key with different payload must not silently reuse an old result for a new intent.

Fail secure here does not mean promising permissions definitely did not change. The obligation is not expanding permissions beyond permitted intent, keeping state and evidence consistent, and providing ways to determine what happened.

### 8.2. Background jobs need a separate publication state

A conceptual model for export files:

```text
Accepted -> Processing -> Private file generated
                               |
                               v
                   Check publication conditions
                        |                 |
                        v                 v
                    Published         Unpublished
```

Failure branches must specify where files reside, who may read them, whether jobs may rerun, and when temporary data is purged. A file having a complete name or checksum does not prove the user is allowed to download it.

In this lesson's model, if policy requires all-or-nothing publication, a mid-stream error must not return a partial file to users. Other products might accept partial results if requirements specify scope, status, and guarantees of containing no unauthorized data.

### 8.3. Already-sent data does not automatically retract

If an API already sent part of sensitive content before discovering lack of permission, returning an error at the end does not undo the earlier disclosure. Mandatory checks must run prior to reads or deliveries of protected data per contract.

For large downloads or streaming, specify policies when permissions change or dependencies fail mid-transfer: where to halt, which already-sent data lies beyond retraction, and which events are logged. The name fail secure cannot be used to promise retracting bytes already delivered to recipients.

### 8.4. Compensation also needs protection

In multi-step flows, all side effects may not undo atomically. Systems may require compensation, holding pending-reconciliation states, or controlled handling.

These steps also need identity, permissions, safe idempotency, and trails. Do not use an unbounded account to "fix everything" without task scoping. If compensation fails, preserve state and handlers rather than deleting evidence to make the job look like it never existed.

## 9. Logging, alerting, and emergency access

### 9.1. Recording the exact outcome category

Events should distinguish policy denials, dependency-driven unevaluated states, execution failures, and undetermined outcomes. Link initiating principal, executing identity, tenant, resource or job, action, controlled error code, and suitable correlation ID.

Do not log tokens, keys, passwords, or document contents for quick debugging. Failures of protective mechanisms must not create new leak sources via stack traces, error messages, temporary files, or dead-letter queues.

Alerts should help detect dependencies producing spikes of unevaluated states, nearly full buffers, modified fallback configs, or lost event sources. Each alert needs a point of contact, handling SLA, and escalation workflow matching impact.

### 9.2. Do not fix incidents with an open-all-permissions switch

A config to "temporarily disable authorization when the permission service fails" can create an abuse path and outlive the incident. Configs altering protective behavior require explicit scope, modification authority, expiration, trails, and termination conditions.

If emergency access is needed, specify upfront: who can use it, how authentication works when primary dependencies fail, which permissions are granted, which resources are in scope, who gets notified, and post-incident review.

Emergency access is a dedicated conditional control path, not auto-allowing every request when a component stops answering. If the emergency path still depends entirely on the failing component without an alternative, it fails the stated scenario.

## 10. Relationship with availability and recovery

Fail secure may temporarily render a function unavailable when protective grounds are missing. That does not make availability objectives meaningless. Architecture must still reduce failure probability and impact through redundancy, resource partitioning, dependency optimization, and controlled degradation.

Evaluate both sides simultaneously:

| Security question | Corresponding availability question |
|---|---|
| Does it allow wrongly when the permission service fails? | How long are legitimate users affected, in what scope, and how are they served again? |
| Does the cache preserve scope and validity? | Which functions can caches continue serving, and for how long per policy? |
| Do log failures drop mandatory evidence? | What load level and outage duration can durable storage sustain? |
| Does restore reopen old permissions? | How long does reconciling permissions and reopening valid functions take? |

If the system is easily pushed into losing dependencies to cause denial of service, safe rejection behavior alone does not satisfy all objectives. Add anti-abuse, fault-tolerance, and recovery requirements; never remediate by dropping controls.

Recovery completion milestones must include required protective conditions. "Database started" does not mean the service is safely ready if policies failed to load, keys remain unusable, or restored permissions are stale.

RTO is the recovery time objective; RPO is the maximum time-based data loss objective. Both need data scope, incident types, and measurement milestones. Neither permits skipping permission reconciliation or publishing invalid files just to hit a timing number.

## 11. Verifying through intentional failure scenarios

### 11.1. Illustrative verification matrix

| Scenario | Mandatory observation | Related requirements |
|---|---|---|
| Permission service times out or returns unparseable results | Returns no protected data, grants no permissions; classifies errors and responds per contract. | FS-01, FS-02 |
| Cache holds stale decisions or wrong resource | Never used outside permitted validity and scope. | FS-01, FS-02 |
| Key store unavailable | No plaintext appears in unauthorized stores or fallback channels. | FS-03 |
| Worker fails after creating file yet before publishing | File stays private; no download path bypasses checks. | FS-04 |
| Duplicate messages after permissions changed | Does not expand job or publish results contrary to policy. | FS-04 |
| Log pipeline fails, buffer hits capacity | Data and evidence satisfy policy per operation type; alerts fire. | FS-05 |
| Transaction commits yet response is lost | Outcome determinable; resending causes no changes outside permitted intent. | FS-02, FS-05 |
| Restored data holds old permissions or mismatched file states | Sensitive paths remain closed until protective conditions are confirmed. | FS-06 |

Scenarios must run in controlled environments tied to the chosen failure model. The table is an evidence-design example, not a claim that any specific implementation was tested.

### 11.2. Example acceptance criteria for reading documents

```text
Given:
  U is authenticated.
  Document D belongs to tenant T-A.
  The API requires a valid permission decision before returning content.
  No valid cached decision exists for U reading D.

When:
  U calls the API to read D.
  The permission service fails to supply a valid result within the wait contract.

Then:
  The API returns no content or protected metadata of D.
  The API does not turn the failure into default read permission.
  The response reflects status accurately per contract without leaking sensitive details.
  Evidence links the request to the dependency failure and handling outcome.
```

Also include success cases when validly authorized, true DENY cases, and valid cache cases if policy permits. Inspecting status codes alone is insufficient: inspect data, business state, files, messages, and related trails.

### 11.3. Limits of evidence

"Did not open permissions in tested failure cases" is a result within a finite scope. It does not prove the system stays secure under all unknown failures.

Evidence must record software versions, configs, policies, data, load, fault-injection points, and observation times. When adding access paths, altering caches, splitting workers, changing key mechanisms, or adjusting fallbacks, revisit impacted requirements and verification cases.

Trace risks, requirements, enforcing components, and evidence. For instance, the risk of opening permissions on dependency failure ties to FS-01/FS-02, API enforcement points, policy service, and timeout/malformed-response tests; the risk of publishing faulty files ties to FS-04 and download/file-store paths.

## 12. Common confusions

| Statement | Problem | How to specify more clearly |
|---|---|---|
| "Having try/catch means fail secure." | Catch blocks can still open permissions, return data, or write bad states. | Define protective states and prohibited side effects for each failure. |
| "Logged in so permission checks can skip on failure." | Authentication does not prove permission on specific resources. | Execute only with allow basis matching exact scope. |
| "Fail secure means stopping all functions." | Misses conditional degradation possibilities. | Specify which functions retain sufficient basis to run safely. |
| "Returning an error means no changes occurred." | Transactions may have committed before the response failed. | Model undetermined outcomes and reconciliation/resend handling. |
| "Having caches always lets us keep running." | Data may be stale, out-of-scope, or violate revocations. | Document validity conditions, freshness, and actions permitted to use caches. |
| "Emergency paths can skip all controls." | Creates unmanaged broad access paths. | Design emergency mechanisms with identity, scope, duration, and evidence. |
| "Green health check suffices to reopen." | Components may run while policies, permissions, or keys remain inconsistent. | Set recovery conditions for sensitive functions, not only process status. |

## 13. Practice exercise

A company adds a bulk document deletion feature. Users create requests, others approve per policy, and workers execute afterward. The system must persist evidence, support safe resends, and may face failures of the permission service, key store, or logging pipeline.

Perform the following steps:

1. Identify assets, sensitive actions, and invariants to preserve on failure.
2. List at least six failure scenarios occurring prior to permission decisions, prior to data writes, post-write yet pre-response, and during recovery.
3. Write requirements for missing approval, permission revoked while pending, and undetermined operation outcomes.
4. Specify behavior when logging fails, resend mechanisms, partially processed data states, and follow-up ownership.
5. Clarify permitted cache or degradation conditions, if any; never propose an unbounded fallback mechanism.
6. Write allowed, denied, unevaluated, and recovery test cases; specify data and trails to observe.

A good specification explains which protective conditions the system preserves, how it responds at each failure point, and on what basis it resumes. Thus, fail secure becomes a designable, implementable, and verifiable requirement rather than a slogan "safe on failure."
