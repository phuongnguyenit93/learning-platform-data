# Fail closed: preserving access boundaries when IAM controls fail

## 1. Check failures must not turn into access permissions

**Fail closed** is the principle of maintaining a state that refuses to execute a protected action when the system cannot verify a mandatory security condition required to allow that action.

In IAM, failures can occur in many places: unreachable session stores, authorization service timeouts, missing membership data, unverifiable MFA results, or a policy engine returning malformed data.

The key rule is:

```text
Unable to verify a mandatory condition
    does not mean
The condition has been satisfied
```

For example, Lan requests to export An Binh's contracts. Policy requires Lan to hold valid export permission and satisfy corresponding authentication conditions. If the permission service fails to respond and the system has no policy-permitted substitute evidence, the request must not run automatically merely to avoid work disruption.

Fail closed does not necessarily halt the entire application. Public landing pages can keep operating while the contract export API rejects processing due to insufficient evidence. Affected scope should follow the control requirements of each resource and action.

## 2. Distinguishing fail closed, fail open, and deny by default

| Concept | Primary situation | Example |
| --- | --- | --- |
| Deny by default | No applicable allow basis exists | A user without a resource read grant is denied |
| Fail closed | A mandatory check cannot be completed | Unable to read permission revocation state, so operations needing that state do not run |
| Fail open | A check failure causes conditions to be skipped or allowed | PDP times out, so access is treated as permitted |
| Controlled degradation | A defined policy permits a bounded capability with still-valid evidence | Only allow reading a granted data type when all conditions of that mode are met |

Fail closed and deny by default reinforce each other yet answer different questions. A system can deny by default when permissions are absent, yet let every request through when the permission service fails. That system still has a fail-open path.

Operational errors must also be distinguished from failed verifications:

- A token with an invalid signature is unacceptable evidence.
- A service needed to check tokens being unreachable is an unverifiable condition.
- A subject with a valid identity lacking permission is a business denial decision.

All three may result in not executing the action, yet require distinct internal reasons, responses, and remediation.

## 3. Identifying which conditions are truly mandatory

Fail closed cannot be applied accurately if the system has not clearly defined which inputs a decision requires.

A contract export request might need:

1. Authenticated identity of the requester.
2. Token or session valid for the exact service being protected.
3. Account and membership still acceptable.
4. Export permission for the right tenant and resource.
5. Step-up authentication condition if policy requires it.
6. Obligations such as data restrictions or mandatory audit recording.

Not every request must call all of these services online. The architecture may allow using verified evidence that remains valid within an explicit time window.

The question to ask is: "Under this action's security contract, is currently available evidence sufficient?". Never turn the question into "Are all dependencies online?" or "Whenever any network error happens, block the whole application".

For instance, if an API is designed to verify tokens using a valid key already in a trusted key set, a temporary outage of the key-distribution service does not necessarily invalidate that evidence immediately. However, if a token references an unrecognized key, a key-fetch failure is not a reason to skip signature verification.

## 4. Common places where fail open arises

### 4.1. Exception handlers returning allow

Dangerous pseudocode:

```text
function canExport(request):
    try:
        return authorizationService.isAllowed(request)
    catch anyError:
        return true
```

Any connection failure, formatting error, or bug can turn into data export permission.

A more appropriate rule:

```text
Only a valid ALLOW decision proceeds.
Errors, missing results, or unrecognized results do not run the action.
```

### 4.2. Using broad default values

Default values can create control bypasses:

```text
roles = loadRoles() or ["admin"]
tenantId = verifiedTenantId or "all-tenants"
mfaRequired = loadPolicy() or false
```

When data is missing, these defaults widen permissions.

For mandatory inputs, represent missing or error states explicitly. Never use `null`, an empty list, or a sentinel value to mean both "no data" and "unrestricted".

### 4.3. Falling back to a weaker authentication path

If SSO or MFA checks fail, the application should not automatically open an alternative login path skipping mandatory conditions.

A fallback path can be valid if designed and protected by its own dedicated policy. It must not appear as a convenient branch inside the primary flow's error handler.

### 4.4. Letting data pass before checks finish

Returning data before calling the PDP, starting file export while awaiting checks, or executing part of an operation prior to full verification defeats fail closed.

A denial response after side effects already occurred cannot undo the created impact.

## 5. Processing flow at the enforcement point

A policy enforcement point must hold the request in an unauthorized state until a valid decision arrives and obligations can be fulfilled.

```text
Receive request
    -> verify identity and scope
    -> fetch mandatory evidence
    -> evaluate policy
    -> validate decision and obligations
    -> execute action
```

If any pre-execution step fails to complete, the protected action is not run.

Illustrative pseudocode:

```text
function exportContracts(request, credential):
    identity = validateCredential(credential)
    scope = establishVerifiedScope(identity, request.tenantId)

    try:
        evidence = resolveRequiredEvidence(identity, scope)
        decision = policyEngine.evaluate(
            subject = identity.subject,
            action = "contract:export",
            resourceScope = scope,
            evidence = evidence
        )
    catch requiredDependencyFailure:
        recordAuthorizationUnavailable(request)
        return temporaryFailureWithoutStartingExport()

    if decision is missing or not wellFormed:
        recordInvalidAuthorizationResult(request)
        return failureWithoutStartingExport()

    if decision.type != "ALLOW":
        return denyWithoutStartingExport()

    if not decisionMatchesCurrentRequest(decision, identity, scope):
        return denyWithoutStartingExport()

    if not requiredObligationsCanBeEnforced(decision):
        return failureWithoutStartingExport()

    return executeExportWithinDecision(decision)
```

An `ALLOW` result must match the right subject, action, resource, scope, and validity. Never reuse an old result for a different request or drop obligations merely because an allow string appeared.

In real implementations, identity and scope verification steps must also handle errors safely. Never leave them outside fail-closed design merely because they sit before the permission service example.

## 6. Applying across IAM layers

### 6.1. Authentication and token verification

If a token's signature, issuer, audience, or mandatory validity conditions cannot be verified, never use the self-asserted identity inside the token to open access.

Never fall back from "cannot verify signature" to "just decode payload to get user ID".

If an API requires online token status checks and has no accepted substitute evidence mechanism, a lookup error must not be interpreted as the token being active.

For local verification, enforce the configured key set and trust boundaries. Never fetch or accept a key from an arbitrary URL requested by the token just to bypass key-lookup errors.

### 6.2. Session stores

If the application must read a session store to confirm a session remains valid, a read error must not turn into an authenticated session.

Nor should a new signed-in session be created merely because the old session record could not be read.

A public read path can continue serving as public access if explicitly designed. It must not accidentally return personalized content or unverified-session permissions.

### 6.3. Authorization and tenant context

Failing to retrieve membership relationships does not mean the user is treated as a default member.

Missing tenant context does not mean dropping the tenant filter. Inspect dynamic query builders carefully: if a filter is added only when `tenantId != null`, a tenant-resolution failure can expand the query across all data.

### 6.4. MFA and step-up authentication

Additional authentication results must be verified and bound to the right subject, flow, and purpose.

If the MFA service fails, do not automatically alter policy to "MFA not required". If a callback lacks verification data, do not mark completion based on client-supplied parameters.

An error state also does not prove the user entered a wrong code. Classify accurately to prevent infrastructure errors from turning into unnecessary account lockouts.

### 6.5. Account registration and recovery

If recovery evidence cannot be verified, do not change passwords, add MFA methods, or re-grant admin permissions.

A weak recovery flow during primary system outages can become a bypass across all other login controls.

### 6.6. Workloads and background jobs

A valid service identity does not suffice to skip task-level permissions.

If a job lacks required scope or delegation permissions, do not execute with all technical privileges of the worker. The job can be placed in a waiting state or failed with a clear reason for controlled resumption once dependencies recover.

Retries must not skip verification steps merely because the previous attempt failed.

## 7. Valid cache does not equal fail open

Caches are often needed to reduce latency and dependency load. The issue is not whether caching is used, but whether cached evidence still satisfies the decision's contract.

Example record:

```text
subject: user-lan
tenant: tenant-an-binh
action: contract:export
resourceScope: project-27
policyVersion: policy-24
validatedAt: verification timestamp
validUntil: accepted bound
decision: ALLOW
```

It may be reused if all applicable conditions remain satisfied per design. Never use this record to export another tenant or a broader dataset.

A cache policy must specify:

- Which components compose the cache key.
- Which timestamp anchors freshness calculations.
- Which policy version or state invalidates entries.
- Which actions allow cached evidence vs. require fresh data.
- How to handle expired cache entries that cannot be refreshed.

Never refresh evidence age merely by reading from the cache again. If every read resets the expiration without re-verifying required sources, a stale decision can persist indefinitely.

Similarly, a known valid policy snapshot may be used when meeting the system's versioning and validity conditions. Never fall back to an older, broader, or revoked policy merely because the current version failed to load.

## 8. Permissions changing while operations are in progress

Fail closed must also account for long-lived connections and multi-step work.

### 8.1. Gap between checking and execution

A request may be permitted at the start, yet the resource or permissions change before writing data.

For sensitive actions, identify which conditions must remain true at execution time. Re-checking, version binding, or appropriate transactional mechanisms may be needed.

There is no single approach for every business workflow, but avoid assuming an initial decision applies indefinitely.

### 8.2. Connections and data streams

An established connection might keep sending data after the permission source fails or permissions are revoked.

Design must specify re-evaluation intervals and how to halt data transmission or close connections when mandatory evidence is no longer sufficient. Do not let connections live forever merely because they authenticated on open.

### 8.3. Multi-step and bulk work

For report exports or batch processing, define the unit of authorization and the unit of side effects.

If the contract requires checking everything before running, a failure on one mandatory condition must prevent unauthorized side effects. If partial execution is supported, process only items whose permissions are established per contract.

Once an irreversible side effect has occurred, the system must not claim a final denial erased the impact. Record actual state for recovery and investigation.

## 9. Mandatory auditing and logging failures

Not every telemetry failure carries the same security meaning.

If operational observability metrics fail temporarily while access controls and mandatory auditing remain functional, blocking all requests may not be necessary. Conversely, if a privileged action requires a durable audit trail before completion, failing to record that trail can be a condition blocking the action.

Separate clearly:

| Data type | Purpose | Behavior on failure to define |
|---|---|---|
| Operational metrics | Track load and latency | Observability may degrade per policy |
| Diagnostic logs | Assist troubleshooting | Should not by default cut off all access |
| Mandatory audit | Record sensitive actions and accountability | Must meet required durability guarantees |

If audits are sent asynchronously, define when recording is considered durable. A record sitting only in process memory can be lost if the process stops.

Durable persistence or coordination with business transactions may be needed. Never merely catch a log-send error and proceed with an action whose policy requires auditing to succeed.

Error records must also never contain tokens, passwords, or secrets for "easier investigation".

## 10. Reducing disruption while staying fail closed

### 10.1. Bounding timeouts

An unresponsive control can leave requests hanging and tie up resources.

Timeouts need bounds suited to the processing flow. Upon timeout, requests must not execute the protected action and should return an appropriate error state.

Avoid unbounded retries or multi-layer cascading retries that turn a dependency outage into system-wide overload.

### 10.2. Circuit breakers do not grant permissions

Circuit breakers help stop hammering a failing service. When the circuit is open, fallback behavior must still uphold security conditions.

A "skipped calling PDP because circuit is open" outcome is not an `ALLOW` result.

### 10.3. Redundancy and narrowing blast radius

Availability can be improved using redundant data sources, valid policy replication, and separating dependencies across functional groups.

For example, failure of a special-condition service for data export need not block public pages. Yet it must still block exports if that condition is mandatory.

What must be protected are each action's conditions, not a goal of making all features succeed or fail together.

### 10.4. Controlled degradation must be designed beforehand

A degraded mode is valid only when subjects, data, actions, duration, and accepted evidence have been explicitly defined.

Never build this mode by catching exceptions and dropping the failing condition. If an action requires current revocation state, a failure in the state source does not create permission to rely on stale state indefinitely.

## 11. Recovery and emergency access

A fail-closed system still needs incident management when primary IAM dependencies fail.

Emergency procedures may use separately protected identities or administrative paths, yet must include:

- Activation criteria and accountable owners.
- Verified identity of the executor.
- Restricted action and resource scope.
- Bounded usage duration.
- How activities are recorded while some services are degraded.
- How to revoke and review after recovery.

A client-sent `skipAuthorization=true` parameter is not an emergency procedure. A shared password sitting in internal docs is not a proper trust foundation either.

Recovery paths must be tested before an incident. Discovering only during a primary IAM outage that all recovery tools depend on that very component pushes operations toward disabling controls ad hoc.

After recovery, evaluate pending requests or jobs against current permissions. Never blindly replay all tasks using pre-outage allow decisions.

## 12. Observing failures without mistaking them for unauthorized access

An internal record might look like:

```json
{
  "eventType": "PROTECTED_ACTION_NOT_EXECUTED",
  "subjectId": "user-lan",
  "tenantId": "tenant-an-binh",
  "action": "contract:export",
  "result": "AUTHORIZATION_UNAVAILABLE",
  "dependency": "membership-state",
  "sideEffectStarted": false,
  "correlationId": "corr-92"
}
```

Distinguish at least:

- Denied because policy does not grant permission.
- Unable to evaluate due to dependency failure.
- Invalid evidence.
- Expired or insufficiently fresh evidence.
- Decision obligations unable to be enforced.

This information helps operations fix the right problem. Do not lock users out en masse merely because a verification service is timing out.

External responses should inform clients that the request was not executed and how to proceed appropriately, without disclosing sensitive details about resources or policies.

Useful metrics include mandatory check failure rates, requests blocked due to dependencies, wait latencies, expired cached decisions, and queued work awaiting authorization.

## 13. Proactive failure testing

Fail closed should not be tested solely with requests from unauthorized users. Actively inject faults at relevant control points.

| Failure scenario | What must be confirmed |
|---|---|
| PDP times out | Protected action does not run |
| PDP returns empty or malformed result | Not interpreted as allow |
| Unable to read session store | Does not create signed-in identity from unverified data |
| Unable to fetch unknown token key | Does not skip signature verification |
| Valid trusted key exists in cache | Behavior aligns with defined verification contract |
| Unable to read membership relationship | Does not grant default membership |
| Missing tenant context | Does not drop tenant filter or process system-wide |
| MFA service unresponsive | Does not mark step-up authentication complete |
| Permission cache expires | Does not extend lifetime without sufficient basis |
| Unable to record mandatory audit | Enforces defined execution condition |
| Circuit breaker is open | Does not use fallback branch to allow unconditionally |
| A check fails mid-way in a multi-step task | Creates no further side effects beyond established scope |
| IAM source recovers after outage | Pending tasks are evaluated properly before resuming |
| Public endpoint independent of failing check | Can continue per explicit public policy |

Beyond responses, inspect databases, export files, notifications, events, and external side effects. If a request returns an error yet the file was already sent, the control did not fail closed at the required point.

Include post-recovery success cases as well to verify the system returns to normal operation under valid policies, rather than only testing that everything is blocked.

## 14. Applying to Lan's contract export request

Lan has a valid session and requests to export An Binh's contracts. The API must confirm export permission remains appropriate alongside other mandatory conditions before creating the job.

If the membership-state source is down, the system checks whether currently held evidence still satisfies the export operation's policy. If insufficient, the API does not create the job and records an evaluation failure.

If cached evidence remains valid and policy-accepted for that exact request, using it must preserve scope, duration, and conditions; never expand it to all contracts or all tenants.

Once the service recovers, Lan can resubmit the request per the application's retry contract. The system re-evaluates and exports data only when a valid allow decision is obtained.

Fail closed prevents control failures from turning into privilege bypass opportunities. Operability is maintained through dependency design, bounded valid evidence, and clear recovery procedures, rather than dropping checks whenever the system hits trouble.
