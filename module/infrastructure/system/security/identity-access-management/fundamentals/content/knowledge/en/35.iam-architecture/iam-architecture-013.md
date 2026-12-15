# Fallback when IAM is unavailable

## 1. What must fallback in IAM achieve?

**Fallback when IAM is unavailable** is pre-designed behavior to handle requests when one or more IAM components cannot supply required results. The goal is maintaining functions that can continue within accepted bounds while preserving authentication, authorization, and credential-protection boundaries.

Fallback is not a rule saying "if IAM cannot be reached, let it through." Connection errors do not create a new identity, do not make expired tokens valid, and do not grant callers extra permissions.

For instance, an API can continue verifying a self-contained token type with managed, still-allowed public keys. Yet an administrative action needing current permission state verification may have to pause when that data cannot be retrieved.

A good fallback plan answers four questions: which functions continue, based on what evidence, for how long, and when they must stop. Post-IAM-recovery behavior is also part of the design, not merely the end of the incident.

## 2. Identifying which component is unavailable

IAM is not a single call. An outage in one component does not necessarily halt all identity functions together.

| Affected component | Potentially affected operations | What must not be assumed automatically |
|---|---|---|
| IdP or authentication service | New logins, re-authentication, some SSO flows | That all existing sessions must be accepted or all are invalid |
| MFA service | Completing additional authentication steps | That MFA can be skipped for actions needing it |
| Token endpoint | Issuing or refreshing tokens | That clients can self-extend old tokens |
| Key or metadata source | Updating verification keys and config | That keys or issuers supplied by requests can be trusted |
| Introspection | Checking token status per contract | That opaque tokens are active when lookup fails |
| Authorization decision service | Computing fresh authorization decisions | That every authenticated request has sufficient permissions |
| Attribute source | Fetching required status, relationships, or entitlements | That missing attributes can be replaced with caller-favorable defaults |
| Revocation or provisioning channel | Propagating and enforcing lifecycle changes | That emitted events mean all targets revoked access |
| Audit or telemetry | Recording evidence and observability | That all audit requirements can be dropped to proceed |

Before triggering fallback, isolate the failure scope: one deployment region, one issuer, one grant type, or the whole service. A generic health check might not reflect the state of individual processing paths.

## 3. Distinguishing unavailable from a deny decision

A timeout, a network error, and a credential rejection carry different meanings.

```text
Wrong credential or fails contract
    -> authentication does not succeed

Policy returns insufficient permissions
    -> action must not be performed

Unable to obtain required result from dependency
    -> error state or insufficient evidence
    -> consider only fallback defined for that case
```

Do not use fallback to try turning an explicit denial into an allow. If the system already knows an account is disabled or a credential is revoked, an old cached "allowed" entry must not override that fact.

Conversely, an infrastructure error should not be recorded internally as if the user definitely entered a wrong password. Accurate classification lets operations handle incidents without causing mass account lockouts due to a broken dependency.

External responses may limit details to avoid exposing configuration, yet authorized logs and metrics must distinguish causes sufficiently. Not performing an action due to missing evidence differs from concluding functionally that the subject lacks permission.

## 4. Classifying actions before choosing fallback

Do not apply one blanket fallback mode to every endpoint. Decisions depend on impact level, protected data, and evidence freshness requirements.

| Action category | Illustrative design direction |
|---|---|
| Reading content classified as public | Can continue under existing public policy; never convert private data to public |
| Low-sensitivity reads with valid credentials and valid local policy | Can continue if approved, bounded, and sufficiently evidenced |
| New logins unable to complete verification | Do not establish sessions from self-declared user info |
| Actions requiring MFA or fresh re-authentication | Do not drop conditions just because additional auth components fail |
| Granting privileges or altering trust configuration | Typically must halt if mandatory state or approvals are missing |
| Sensitive actions unable to check current permissions | Do not execute via a permit default |
| Permission revocation tasks | Need enforcement, monitoring, and failed-target handling; never mark done just because enqueued |
| Emergency operational access | Follow dedicated established procedure with scope and evidence |

These are design directions, not a permission table applicable directly to every system. Business and security owners must define which specific cases may proceed and which conditions are mandatory.

Fail-closed means not granting access when conditions required for an action are missing. It does not necessarily mean shutting down every feature, including ones not relying on the failing component.

## 5. Separating request-serving paths from administrative paths

Request-serving paths use credentials, policies, and state to verify and enforce access. Administrative paths create or modify that data, such as client registrations, key distribution, role assignments, or policy edits.

If the administrative path temporarily fails while enforcement points retain valid local configuration, some requests can continue per contract. This differs from enforcement points skipping checks.

```text
Administrative and update path
    -> trust config, policies, state, and events
    -> distribute to enforcement points

Request path
    -> verify credentials per allowed config
    -> evaluate policy and sufficiently fresh state
    -> execute action within scope
```

Know until when local data remains usable. A policy bundle downloaded successfully months ago does not become grounds for unlimited access when the administrative path disconnects.

Likewise, an API verifying signatures locally does not prove it can satisfy immediate revocation requirements. Offline continuity and freshness targets must be designed together.

## 6. Local token verification when IAM sources fail

### 6.1. Conditions that must be upheld

For self-contained tokens with appropriate verification mechanisms, receiving points can use managed configuration and keys per design. They must still verify token type, issuer, audience, lifetime, and relevant bindings.

The following must never be converted into valid tokens:

- Expired or not-yet-valid tokens.
- Tokens intended for another API.
- Unaccepted issuers.
- No valid key available to verify.
- Missing presenter-binding proof if required by contract.
- Trusted information indicating the credential or key source was revoked.

Do not disable signature, audience, or issuer checks to ride out an outage. Do not use unverified contents inside a token to locate an arbitrary key source and expand trust automatically.

### 6.2. Key caches are not unlimited access caches

Public key caches avoid calling key sources on every request. However, they need trusted sources, staleness limits, rotation handling, and procedures when keys are known compromised.

A token carrying a key ID absent from the allowed key set cannot be accepted just because an outage is occurring. Handle failures or dependency errors per contract while preventing storms of requests continuously triggering key fetches.

Do not retain a key known to be revoked merely to preserve login rates. Using local configuration is meaningful only while that configuration remains authorized for use.

### 6.3. Opaque tokens and status checks

If the contract requires introspection or state lookup, that step cannot be replaced by decoding a token that lacks appropriate self-verification evidence.

A cached introspection result, if allowed, must still have an expiration and bind to the exact token, source, audience, and required context. Policy must define impact on revocation lag; never treat a previously observed active status as forever active.

## 7. Bounded caching of authorization decisions

A cache storing only `user -> allowed` is usually insufficient. Decisions can depend on issuer, subject, tenant, resource, action, policy, attributes, and credential conditions.

For example, permission to read course A cannot be reused to edit course B. Permissions held in one tenant also do not carry over to another tenant based on matching usernames.

A cache used for fallback must specify:

- Which decision the cache key represents and all of its critical conditions.
- Policy version and state sources used.
- When the decision was created and when reusability expires.
- Invalidation mechanisms upon receiving changes or revocations.
- Which actions may use the cache while disconnected.
- Which signals force stopping even before TTL expires.

Actual usage limits must not exceed the earliest expiring requirement among necessary conditions. These may include token lifetime, decision cache lifetime, attribute freshness, and the approved end time of degraded mode.

Illustrative example:

```text
Token remaining validity:         4 minutes
Cached decision still usable:     2 minutes
Degraded mode still permitted:    3 minutes

If all other conditions remain satisfied:
    limit across these three conditions does not exceed 2 minutes
```

Numbers illustrate deriving the bound, not universal recommended thresholds. If a trusted revocation decision arrives during the first minute, do not wait out the full 2 minutes to apply it.

Caching deny results also has impact: newly granted valid permissions may not take effect until caches refresh. Both directions of change must be understood, not only permits.

## 8. State machine for degraded mode

A fallback mode should have explicit states rather than scattered exception handlers allowing requests through across code.

```text
NORMAL
    -> dependency failure meets trigger conditions
    -> DEGRADED_LIMITED if an approved plan and sufficient evidence exist
    -> BLOCKED for actions not meeting conditions

DEGRADED_LIMITED
    -> duration expires or required conditions lost -> BLOCKED
    -> dependency recovers -> RECOVERY_CHECK

RECOVERY_CHECK
    -> reconcile state, policies, keys, and unfinished tasks
    -> conditions met -> NORMAL
    -> not met -> maintain limits or BLOCKED per design
```

States can vary by issuer, region, dependency, or action group. There is no need to flip the entire system into one state just because a single connector fails.

Illustrative request logic:

```text
If trusted evidence of disablement or revocation exists:
    do not execute the action

If normal verification and decision path succeeds:
    enforce the authorization result

If credential is invalid or permissions insufficient:
    do not use fallback to change that outcome

If dependency cannot supply a result:
    check fallback plan applicable to this action
    verify complete credentials and still-permitted local state
    if all conditions are satisfied:
        execute within defined degraded scope
    else:
        halt without granting new permissions
```

This is pseudocode about responsibilities, not code capable of replacing verification libraries or policy engines.

## 9. Timeouts, retries, and circuit breakers

Slow IAM calls can hold threads, connections, and requests in dependent services. If every tier retries repeatedly, an initial failure can turn into a larger traffic surge.

Implement appropriate timeouts, total operation deadlines, retry limits, and concurrency caps. Backoff, retry jitter, and circuit breakers help curb continued traffic into failing dependencies.

An open circuit breaker is not a permit authorization result. It only indicates the dependency call path is operationally throttled; access behavior still passes through corresponding fallback or deny rules.

Retries also depend on operation nature. An authorization code exchange or refresh token operation may carry single-use constraints and have changed state even if the client missed the response. Do not blindly retry all token-issuance operations like side-effect-free reads.

When operation outcomes are unknown, preserve indeterminate state and handle per appropriate protocol or contract. Never assume "timeout means the server did nothing" and create duplicate permissions or credentials.

Do not switch users to a different IdP and link accounts solely by matching email to ride out an outage. Trust relationships and identity mappings for alternate paths must be established in advance.

## 10. Existing sessions, workloads, and asynchronous jobs

### 10.1. User sessions

Applications can maintain their own sessions after authenticating via the IdP. Temporary IdP unavailability does not automatically vanish those sessions, yet applications must still verify session lifetime, status, and conditions per design.

If an operation requires fresh re-authentication or MFA, an old session likely fails that requirement. Do not extend sessions or skip new authentication steps just because dependencies are broken.

If the session store is unreachable, do not turn an arbitrary cookie into a verified identity. Local verification capability depends on session type and actual evidence, not cookie names.

### 10.2. Workload identity

Workloads need still-valid, properly scoped credentials to keep calling services. An expired certificate or token must not be auto-extended just because the issuing service has not recovered.

Design credential issuance and refresh capacity, expiry alerts, bootstrap paths, and related dependencies. Never fall back to a shared admin secret or an operator's privileges to keep every workload running.

An acceptable backup mechanism needs dedicated identity, scope, and audit, rather than hiding workloads operating with broader permissions than originally contracted.

### 10.3. Provisioning and revocation

Asynchronous tasks can be durably stored and processed later if workflows allow. However, enqueuing a revocation request does not mean permissions at the target system have expired.

Surface per-target status, apply appropriate local bounding measures, alert when revocation is incomplete, and reconcile after recovery. Lingering permissions in a failing SaaS must not be masked behind an overall "offboarding succeeded" status.

For privilege-granting requests, do not treat queueing as effective permission before required conditions and approvals are met. Upon reprocessing, check ordering and current state so an old grant command never restores a recently revoked permission.

## 11. Emergency access is a separate workflow

An organization may prepare break-glass mechanisms so authorized responders can restore infrastructure when normal IAM paths fail. This mechanism must not be a secret privileged account used automatically for every failed request.

Design must define authorized users, verification methods, resource and time limits, activation conditions, audit, and how emergency access terminates. When appropriate, require approvals or multi-party controls per established procedures.

Inspect dependencies of the emergency path itself. If credentials sit in a vault unlockable only via the failing IdP, or all backup factors rely on one broken service, the plan may be unusable when needed.

Backup mechanisms must be protected per their threat model, inventoried, and rehearsed. Separating dependencies is no excuse for storing unprotected passwords or omitting evidence of who used them.

After use, terminate temporary sessions and privileges, handle credentials per procedure, reconcile operations, and retain proper evidence. Never let emergency mode become a routine long-term access path.

## 12. Audit and observability during outages

A system running in degraded mode must show operators those exact bounds. Tracking only HTTP success rates can hide that requests are using stale policies or delayed revocations.

Useful signals include:

- Which dependency failed, which scope is affected, and when it started.
- Request counts served normally, via fallback, or blocked due to missing conditions.
- Cache age, remaining degraded-mode duration, and state staleness.
- Token issuance or refresh errors, workload credential age, and retry counts.
- Revocation event lag, pending targets, and reconciliation discrepancies.
- Audit status, buffers, and evidence-recording capacity.

If audit is a mandatory condition for an action, uphold that contract. Buffering is appropriate only when designed with durability, protection, capacity limits, and full-buffer behavior. Do not silently drop events just to continue all operations.

Logs can record processing mode, policy version, fallback reason, and appropriate transaction references. Do not log tokens, cookies, secrets, or full profiles to debug outages.

Aggregated metrics should use bounded dimensions like region, dependency, and action group. Subject or credential details belong in authorized stores, avoiding cardinality explosions and data leaks through labels.

## 13. Controlled recovery

When a health check turns green, IAM components are not necessarily synchronized or ready for backlogged traffic spikes.

Recovery can include:

1. Verifying actual processing paths, not just running processes.
2. Gradually reopening calls to prevent all instances from retrying or refreshing caches at once.
3. Checking keys and trust configurations, never restoring revoked keys just because they appear in old snapshots.
4. Synchronizing policies, subject states, and newer permission changes.
5. Processing queues with ordering checks, idempotency, and current conditions.
6. Reconciling sessions, credentials, permissions, and unfinished revocation tasks.
7. Returning action groups to normal only when each group's conditions are met.

Temporary privileges or states created during emergency workflows must be reviewed and terminated appropriately. Do not automatically promote a fallback decision into permanent policy.

Post-incident, determine which requests used stale data, actual revocation lag, and what audit data is missing. Those findings help adjust bounds, capacity, or dependency architecture with evidence rather than simply raising TTLs on every cache.

## 14. Example and verification scenarios

Suppose the token endpoint is disrupted, yet the learning API can still verify an issued token type using still-allowed keys and sufficiently fresh local policies.

An approved plan may permit reading certain low-sensitivity content per classification, with still-valid credentials and full required access relationships. Operations granting roles, modifying issuer configs, or accessing resources needing fresh re-authentication remain paused when conditions are missing.

This continues enforcing a defined scope using still-permissible evidence. It neither lets everyone read data nor lets clients forge substitute tokens.

When a user's token expires and cannot be refreshed, subsequent requests must be handled as lacking valid credentials. Do not extend tokens at the API merely because earlier requests succeeded.

Verification scenarios should include:

| Scenario | Outcome to confirm |
|---|---|
| New login while IdP unresponsive | No sessions created from self-declared info or unqualified cache |
| MFA fails on operation requiring fresh MFA | Additional authentication condition is not dropped |
| Valid token with usable trusted key | Behavior adheres to defined fallback contract and scope |
| Wrong-audience or expired token during outage | Acceptance conditions are not widened |
| Token using unknown key | Verification is not skipped and arbitrary key sources are not trusted |
| Known revoked account or key | Stale cached permits do not override that state |
| Opaque token unable to verify status | Token is not assumed active |
| Cache for reading resource A used for writing B | Decisions are not reused out of context |
| One fallback time limit expires before others | System stops usage at the earliest relevant expiry |
| Circuit breaker opens | Not interpreted as a permit authorization result |
| Timeout after stateful token-issuance request | No blind retries or assuming server did nothing |
| Workload credential expires | No switching to admin secret or arbitrary lifetime extension |
| Permission revocation fails at one target | Incomplete status, alerting, and reconciliation exist |
| Audit buffer fills up | Behavior matches defined evidence requirements for the action |
| Break-glass is used | Right person, right scope, terminated cleanly, with evidence |
| IAM recovers after multiple state changes | Old permissions not re-granted and traffic not reopened before conditions met |

IAM fallback is valuable when systems sustain well-evidenced functions while explicitly marking what must pause. Conditions for local state usage, degraded-mode lifetimes, revocation handling, and recovery procedures must be verified beforehand so infrastructure outages do not become unintended privilege expansions.
