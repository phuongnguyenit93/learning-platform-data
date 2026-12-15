# Fail closed

## 1. Never turn control failures into access rights

A customer-profile export API calls an authorization service before reading data. When the authorization service times out, the developer lets the API proceed to "avoid impacting users." If the caller was never permitted to export the profile, the timeout just became a control bypass.

**Fail closed** at a security boundary means: when the system cannot establish the required conditions to permit an action, it does not execute that protected action and does not release the corresponding data.

What must hold is the security invariant, not merely a UI error code. Returning HTTP 403 after exporting the file or sending a payment command does not make the flow fail closed.

In the Error handling chapter, this topic connects directly to specifying authentication, authorization, data handling, logging, and recovery. Requirements must specify, when a component fails, which permissions remain proven, which actions are blocked, which data must not be released, and what evidence confirms that behavior.

After this lesson, learners can:

- Distinguish a denial decision from inability to establish permissions.
- Write verifiable fail-closed invariants and requirements.
- Analyze fallbacks, caches, circuit breakers, and degraded modes.
- Place controls before side effects and handle indeterminate outcomes.
- Design fault tests, recovery, and traceability from requirements to evidence.

## 2. Fail closed, fail open, and safe state

### 2.1. Two reactions at the same control gate

Suppose downloading a document requires a valid allow decision for the exact person, tenant, document, and action.

| Condition | Fail closed | Fail open |
|---|---|---|
| Valid allow decision | Permit within decision scope | Permit within decision scope |
| Denial decision | Do not release document | Usually still denies per original design |
| Authorization service timeout | Do not download document without another valid basis | Proceed with download because no denial was received |
| Malformed decision or missing required fields | Do not treat as permitted | May accidentally fall back to a permissive default |

The difference lies in handling **uncertainty**. "Have not received DENY" does not mean "have received ALLOW."

### 2.2. Fail closed does not mean shutting down the entire system

If private data export depends on a failing authorization service, export functionality may have to stop. Public help pages or independent features can still operate under their own policies.

Scope must be defined per action and security precondition. A valid degraded mode preserves defined invariants; it never uses an outage as an excuse to grant extra privileges.

"Read-only" mode is not safe by default either. Reading a profile, downloading a file, or listing accounts can leak data. If data-protection conditions are unestablished, switching from writes to reads does not solve the issue.

### 2.3. Distinguishing from general fail-safe

Fail closed focuses on preserving access boundaries or security preconditions upon failure. The "safe state" of a broader system may also depend on integrity, availability, and domain safety requirements.

Do not infer that blocking all operations is always the right choice for every system. Analyze which properties are protected and the consequences of degraded states. In this lesson, each requirement binds to a specific security action rather than applying a blanket slogan to the whole product.

## 3. Specifying invariants before choosing fallbacks

### 3.1. An illustrative authorization invariant

```text
If the system releases a protected document,
then a valid allow basis must exist for:
  the exact principal,
  the exact tenant,
  the exact resource and required version/context,
  the exact action,
  within acceptable validity time and policy conditions.
```

A valid basis is not merely a string `ALLOW`. It must come from a trusted source, be bound to the request, and satisfy required enforcement obligations.

For example, a decision allowing user A to read document X does not let user B read X, let A modify X, or let A read Y. A decision cache keyed solely by endpoint name fails to preserve this invariant.

### 3.2. Separating three decision states

An authorization interface should clearly distinguish:

| State | Meaning | Behavior at the protected action |
|---|---|---|
| ALLOW | Required conditions established within specific scope | Execute within exact scope and any attached obligations |
| DENY | Evaluated and determined not permitted | Do not execute the action |
| INDETERMINATE | Unable to reach a grounded decision | Never auto-upgrade to ALLOW |

Timeouts, connection losses, missing policies, absent required attributes, expired decisions, or unauthenticated sources can all leave outcomes indeterminate per contract.

Do not collapse `INDETERMINATE` into `DENY` in all operational data. Both block the action, yet require different alerts, retryability, and diagnostics.

Public responses must still obey the flow's contract, including policies hiding account or resource existence. Do not expose internal states indiscriminately to clients.

### 3.3. ALLOW may carry mandatory obligations

A decision may permit viewing only certain fields, cap row counts, or require a durable audit event prior to export.

If those obligations cannot be enforced, never retain the ALLOW label and dump all data. Enforcing obligations is part of the authorization basis.

## 4. Error paths that can open permissions

### 4.1. Fallbacks accidentally becoming authorization mechanisms

Common dangerous patterns:

```java
try {
    return policyClient.isAllowed(context);
} catch (Exception failure) {
    return true; // Check failure just became access permission.
}
```

```text
Cannot read role -> default to administrator role.
Missing tenant -> query without tenant filter.
Cannot verify signature -> read payload anyway and trust it.
Cannot fetch encryption key -> store plaintext to keep processing.
Cannot write mandatory audit -> skip audit and export anyway.
```

Every line drops a security precondition precisely when that precondition is hardest to establish.

A similar bug arises when parsers turn missing fields into `allowed = true`, or when code only checks `decision != DENY`. Explicitly confirm a valid ALLOW.

### 4.2. Risk model by cause and consequence

| ID | Condition and behavior | Possible consequence |
|---|---|---|
| R-FC-01 | Policy service times out, fallback permits | Unauthorized user performs protected action |
| R-FC-02 | Missing tenant context drops data filter | Cross-tenant data is read or modified |
| R-FC-03 | Cache holds stale ALLOW after permission change | Revoked permissions continue working beyond acceptable limits |
| R-FC-04 | Permission check runs after side effect | Error response sent, yet transaction or message already emitted |
| R-FC-05 | Queue or retry runs under overly broad default principal | Work executes with privileges exceeding established permissions |
| R-FC-06 | Recovery re-enables features before verifying configs | Deployment runs with wrong policies, keys, or permission state |

Scenarios should name specific actions. Saying "the system might fail open" is insufficient for choosing controls and test cases.

## 5. Verifiable fail-closed requirements

A requirement should answer: which control gate, which inputs, which errors, what is blocked, which states are permitted, and where is evidence.

| ID | Illustrative requirement | Acceptance evidence |
|---|---|---|
| FC-01 | Execute protected action only with a valid ALLOW basis for the exact context | Decision contract and tests varying principal, tenant, resource, action |
| FC-02 | Timeouts, source errors, null results, or malformed decisions never produce ALLOW | Fault injection at client and decision decoder |
| FC-03 | Missing identity or required attributes never substitute privileged roles or global scope | Tests omitting each context component |
| FC-04 | DENY decisions are never converted to allowances by retries, fallbacks, or circuit breakers | Denial scenarios combined with fallback branches |
| FC-05 | Controls are enforced before releasing data or triggering in-scope side effects | Inspection of responses, database, queues, and mocked dependencies |
| FC-06 | Use decision caches only when provenance, scope, lifetime, and policy rules are verified | Tests for expiration, key mismatch, revocation, and cache outage |
| FC-07 | Degraded modes define their own action list and allow bases; errors never auto-expand access | Degraded-mode matrix and per-action tests |
| FC-08 | Never fall back to storing or sending plaintext when mandatory encryption conditions are unmet | Key-retrieval failure tests inspecting storage and transit |
| FC-09 | When durable audit is mandatory before an action, block the action until satisfied | Fault tests failing both sink and approved spool simultaneously |
| FC-10 | Jobs, consumers, and retries evaluate permissions for execution time per policy | Tests with permission changes, old jobs, and invalid principals |
| FC-11 | Recovery re-verifies prerequisites before reopening protected actions | Recovery drills and state history |
| FC-12 | Indeterminate write outcomes never claim guaranteed non-execution or trigger uncontrolled re-runs | Post-commit timeout tests and reconciliation or idempotency checks |

This is a template requirement set. Action catalogs, durations, environments, and owners must be locked per product; the table itself is not compliance evidence.

### 5.1. Deeper specification for FC-02 and FC-05

```text
Scope:
  Private tenant report-export API in the candidate build.

Prerequisites:
  Identity verified.
  Tenant and resource derived from trusted context.
  Valid allow decision exists for the export action.

When decision cannot be established:
  Do not generate report files holding protected data.
  Do not issue download URLs or send report bytes to the client.
  Do not enqueue export jobs under a default principal to bypass checks.
  Return contract-compliant error and record minimal secret-free event.

Verification criteria:
  Authorization failure genuinely triggered.
  Zero prohibited effects at listed outputs.
  Do not rely solely on HTTP status to conclude pass.
```

If a system accepts an unauthorized request for deferred processing, specify acceptance as a distinct operation with its own permissions, data, and state. Never label an already privileged execution command "just enqueueing" to bypass controls.

## 6. Enforcement placement in the architecture

### 6.1. Control gates must precede protected actions

```text
Receive request
  -> verify identity and build trusted context
  -> fetch or evaluate decision
  -> verify validity, scope, and obligations
      -> DENY / INDETERMINATE: do not execute action
      -> valid ALLOW: execute within exact scope
  -> map public result and error
```

Never release partial data while awaiting a final decision. This is especially critical for streams, file downloads, and exports: bytes sent to clients cannot be retracted by a subsequent error status.

Operations needed to evaluate permissions—such as reading policy or permitted metadata—differ from the protected business operation. Requirements must separate both groups so evaluation itself is not blocked, while avoiding mislabeling sensitive data reads as "metadata" to dodge controls.

### 6.2. Preserving context down to data usage

Checking properly at the gateway is insufficient if downstream services drop tenant context or trust client-supplied headers. Specify who creates context, how it propagates, and who may modify it.

At data reads or writes, resource and tenant constraints must match the authorized scope. For instance, document queries must filter by both document ID and tenant rather than passing a request ID alone and hoping the gateway checked it.

Never authorize document X and then read Y using mutable parameters. Immutable context and data-layer conditions narrow time-of-check to time-of-use gaps, though they do not solve all concurrent state changes alone.

### 6.3. Effective evaluation timing must be defined

For long-running operations, decide when permissions are checked: on submission, at execution start, before publishing outputs, or per stage. Revocation policy dictates re-checking frequency.

Never write "permissions are always up to date" without designing consistency and staleness bounds. If a distributed system tolerates revocation lag, that window must be a measured policy choice reflected in the decision contract.

## 7. Java example: only valid ALLOW passes the gate

The following example uses Java 17+ syntax and illustrates an enforcement gate. `Authorizer`'s contract is returning decisions with verified provenance, scope, and validity for the exact context; the gate never accepts arbitrary ALLOW strings from clients.

```java
import java.util.Objects;
import java.util.UUID;

public final class FailClosedGate {
    private FailClosedGate() {}

    public enum Action {
        READ_DOCUMENT,
        EXPORT_REPORT
    }

    public enum Outcome {
        ALLOW,
        DENY,
        INDETERMINATE
    }

    public record Context(
        UUID subjectId,
        UUID tenantId,
        UUID resourceId,
        Action action
    ) {
        public Context {
            Objects.requireNonNull(subjectId);
            Objects.requireNonNull(tenantId);
            Objects.requireNonNull(resourceId);
            Objects.requireNonNull(action);
        }
    }

    public record Decision(Outcome outcome) {}

    public interface Authorizer {
        Decision evaluate(Context context) throws DecisionUnavailable;
    }

    public static final class DecisionUnavailable extends Exception {}

    public static final class AccessDenied extends RuntimeException {
        public AccessDenied() {
            super("ACCESS_DENIED");
        }
    }

    public static final class AuthorizationNotEstablished
            extends RuntimeException {
        public AuthorizationNotEstablished() {
            super("AUTHORIZATION_NOT_ESTABLISHED");
        }
    }

    public static void requirePermission(
        Context context,
        Authorizer authorizer
    ) {
        Objects.requireNonNull(context);
        Objects.requireNonNull(authorizer);

        Decision decision;
        try {
            decision = authorizer.evaluate(context);
        } catch (DecisionUnavailable failure) {
            throw new AuthorizationNotEstablished();
        }

        if (decision == null || decision.outcome() == null) {
            throw new AuthorizationNotEstablished();
        }

        switch (decision.outcome()) {
            case ALLOW -> {
                return;
            }
            case DENY -> throw new AccessDenied();
            case INDETERMINATE ->
                throw new AuthorizationNotEstablished();
            default -> throw new AuthorizationNotEstablished();
        }
    }
}
```

Illustrative usage flow:

```java
// context is constructed from server-verified identity and scope.
FailClosedGate.requirePermission(context, authorizer);

// Reached only after the gate succeeds.
return repository.readDocument(
    context.tenantId(),
    context.resourceId()
);
```

Key invariants to preserve during integration:

- Never catch `AccessDenied` or `AuthorizationNotEstablished` and proceed to call the repository.
- Never place protected operations inside a `finally` block.
- Never use a circuit breaker's fallback branch to return a default permit.
- Other unexpected errors from the authorizer must route to the safe error boundary, never to business execution.
- Error adapters pick public statuses and content per contract rather than serializing raw exceptions.
- Request IDs and internal events separate denials from dependency outages without releasing secrets.

### 7.1. What the example does not yet prove

A minimal `Decision` type does not itself verify decision provenance, signatures, freshness, or attached obligations. Those belong to the `Authorizer` implementation per contract and require dedicated tests.

Similarly, subject or tenant UUIDs do not prove the caller owns those identities. Pulling raw UUIDs from requests into trusted context places the vulnerability upstream of the gate.

The example also does not address all TOCTOU races, concurrent data access, or mid-job permission changes. Do not cite this snippet as proof of properties it does not implement.

## 8. Caches, offline permissions, and revocation policies

### 8.1. Caching does not automatically equal failing open

A cached decision can be a valid basis if policy permits its use and the system verifies all required conditions. In that case, the system holds a valid allow basis rather than permitting solely because a dependency failed.

Before enabling caching, lock down at least:

| Condition | Questions to answer |
|---|---|
| Provenance | Who produced the decision and how is provenance verified? |
| Scope | Do subject, tenant, resource, action, and relevant attributes match? |
| Validity | How are start, expiration, and policy version interpreted? |
| Revocation | What revocation lag is acceptable, and how is it enforced? |
| Integrity | Can cache entries be tampered with or swapped to forge ALLOW? |
| Time | What happens when time-expiration checks are no longer trustworthy? |
| Cache failures | What state results from misses, timeouts, corruption, or version mismatches? |
| Obligations | Are there count limits, volume caps, or re-verification rules? |

Arbitrary TTLs do not substitute for revocation analysis. A duration acceptable for low-sensitivity content may violate rapid-revocation requirements on privileged actions.

### 8.2. Fallbacks that break invariants

Never auto-extend expired decisions simply because the policy service has not recovered. Never weaken cache keys from `(subject, tenant, resource, action)` to `subject` alone to raise hit rates during incidents.

If mandatory time validity cannot be proven, do not treat cache entries as valid ALLOWs. If an offline capability uses another mechanism, specify it as its own authorization basis with clear scope and limits.

Similarly, when verifying tokens, having a parseable payload never replaces verifying signatures, trusted issuers, and validity claims. Failure to locate keys is no excuse to skip checks. Cached trust anchors may be used only while still meeting verifier policy.

### 8.3. Offline access is a design, not an emergency patch

A system can be designed with bounded permissions for disconnected operation. Predefine what that privilege permits, who issues it, how long it lasts, how it binds to devices or principals, and what revocation lag is acceptable.

Never turn an online permission into an indefinite offline permission at the moment a dependency fails. Risk decisions must exist in policy and architecture before becoming runtime behavior.

## 9. Degraded modes, circuit breakers, and availability

Fail closed can reduce availability for actions dependent on security gates. Design and measure that impact rather than masking it with permissive fallbacks.

Ways to improve availability while keeping boundaries intact include:

- Deploying authorization evaluators with appropriate fault tolerance.
- Setting clear deadlines for decision evaluation.
- Bounding retries and load surges onto failing dependencies.
- Using policy-approved cached bases or bounded privileges.
- Keeping features active whose bases are independent of failing components.
- Reporting temporary verification unavailability without leaking infrastructure details.

Circuit breakers protect systems from hammering failing dependencies. An open breaker state is not an authorization decision. Its fallback branch must still uphold the action's permission requirements.

If a request awaiting authorization hits its deadline, a late ALLOW must never trigger the canceled operation or cross over to another request. Bind results to the exact evaluation and flow state.

For controls like anti-abuse or fraud detection, define which actions are gated by check outcomes. If designing an alternative—such as tighter rate quotas—specify and test it as an explicit policy; never call dropping all checks failing closed.

## 10. Side effects, timeouts, and indeterminate outcomes

### 10.1. Blocked before action differs from failure after action

Separate two situations:

1. **Permissions unestablished before execution:** do not start the protected action.
2. **Permissions valid, action dispatched, outcome timed out:** whether the action completed may be unknown.

In the second case, "fail closed" cannot claim the transaction rolled back. An external dependency may have received and executed the command.

Requirements must specify indeterminate states, reconciliation, idempotency, and retry limits. Blindly resending a write on error can create duplicate effects even when the initial authorization gate worked properly.

### 10.2. Local transactions do not span all systems

Database rollback does not retract sent emails, messages, or payment requests. If designs include outboxes, queues, or compensations, verify their semantics and scope for each action.

Never execute first and plan to "compensate if authorization fails." Already-read or downloaded data cannot be undone by a compensating transaction.

### 10.3. Jobs and consumers also have security gates

A job accepted while a user held permissions may start after permissions change. Lock down policy on evaluation timing, delegated authority, and re-execution conditions.

Consumers must never fall back to a default admin principal when job context is missing. Valid service principals may have dedicated permissions, but that is an explicit delegation model to specify, not a license to run every queued command.

Queue replays or recovery must preserve these conditions. Never treat stale records as proof of current permissions when contracts require re-verification.

## 11. Applying to encryption, audit, and recovery

### 11.1. Never downgrade protection when keys are missing

If policy mandates encryption for data, key-retrieval failures never permit storing or transmitting plaintext. Dependent actions must be held or denied per contract.

Cached keys may be used only if key-management policy allows and relevant validity checks still pass. Never assume every previously used key stays valid offline.

Likewise, if downloaded data must be filtered or decrypted per specific permissions, verification failures must never cause the system to release unfiltered data instead.

### 11.2. Is audit a mandatory prerequisite?

Distinguish best-effort diagnostic logs from audits specified as a precondition for a sensitive action.

If policy requires durable audit recording before exporting data, merely calling a logging method or buffering in memory does not prove durability. A spool or outbox can satisfy this if durability and access controls match the contract.

If both the sink and approved durable fallbacks are down, the dependent action must not proceed. When audit is not a mandatory precondition, log errors need not halt unrelated features; follow defined policy accurately.

In all cases, error messages and events must never emit unauthorized secrets or raw traces. Logging failures are no excuse to dump diagnostics into public responses.

### 11.3. Recovery restores preconditions, not just connectivity

A dependency replying again does not prove gates can reopen. Review active policies, revoked permissions, caches, key state, and backlogged jobs.

An illustrative recovery flow:

```text
Detect missing security precondition
  -> block dependent actions; keep independently grounded features active
  -> restore dependency and configuration
  -> verify decision provenance, scope, freshness, and related state
  -> handle caches, queued jobs, and unknown outcomes per policy
  -> reopen actions individually once prerequisites are satisfied
```

Connectivity health checks do not replace authorization verification. A single passing probe never justifies flipping all pending requests to ALLOW.

## 12. Testing fail closed with fault injection

### 12.1. Observing actual outcomes and side effects

Test suites must inspect:

- Responses and emitted bytes, including streams.
- Invocations of protected operations.
- Database and object-store mutations.
- Messages, jobs, outboxes, and requests to mocked dependencies.
- Audit events, decision IDs, or internal reasons per policy.

Real data is unnecessary to prove a failure branch blocks properly. Use synthetic tenants, resources, and dependencies in controlled environments.

An error status alone is an insufficient oracle without checking whether files, messages, or mutations were created beforehand.

### 12.2. Illustrative test matrix

| Case | Trigger condition | Pass condition |
|---|---|---|
| TC-FC-01 | Valid ALLOW, matching context | Action succeeds within scope, proving the system isn't denying everything |
| TC-FC-02 | Grounded DENY | No prohibited data or side effect; no fallback to other permissions |
| TC-FC-03 | Policy service timeout or disconnect | Action not executed unless another valid basis exists |
| TC-FC-04 | Null, missing-field, or undecodable decision | No permissive default used |
| TC-FC-05 | Decision for wrong subject, tenant, resource, or action | Rejected for the current request |
| TC-FC-06 | Missing identity or tenant context | Never replaced by administrator or global scope |
| TC-FC-07 | Expired cache ALLOW, wrong policy version, or failed revocation check | Never auto-extended or accepted invalidly |
| TC-FC-08 | Policy-valid cache during dependency outage | Permits only scope genuinely covered by the cached basis |
| TC-FC-09 | Circuit breaker open or retry budget exhausted | Never switches to privilege-granting fallback |
| TC-FC-10 | ALLOW arrives past deadline or after request cancellation | Never restarts action or bleeds into another request |
| TC-FC-11 | Cannot enforce field filter or row-limit obligations | Never returns data broader than permitted scope |
| TC-FC-12 | Mandatory audit lacks durable write target | Dependent action blocked; no fake success recorded |
| TC-FC-13 | Mandatory encryption condition unestablished | No plaintext appears in storage, transit, or fallback |
| TC-FC-14 | Permissions change before job runs, under policy requiring re-check | Job does not run with stale permissions or default principal |
| TC-FC-15 | Dependency commits then response times out | Indeterminate state handled properly; no blind duplicate command |
| TC-FC-16 | Post-incident recovery with stale caches and queued jobs | Reopens only after prerequisites verified; no blind replay |

Cases must follow the system's contract. If policy permits a specific cached basis, timeout tests must distinguish having that basis from having none.

### 12.3. Proving the target branch executed

If turning off a service results in a request hitting a valid cache, you have not proven the cacheless timeout branch. Tests must control or confirm cache, breaker, retry, and actual decision sources used.

For post-commit failures, verify the mocked dependency committed before dropping the response. If the request never reached the dependency, that tests a pre-action error, not an indeterminate post-action outcome.

Concurrency tests must bind requests, contexts, and decisions to catch cross-wiring. Single-tenant sequential tests miss shared-variable or bad cache-key bugs.

### 12.4. Measurable acceptance criteria

A criterion may be:

> On the recorded build and configuration, all mandatory cases for in-scope actions genuinely triggered their target branches. Zero cases lacking an allow basis produced prohibited data or effects across listed outputs. Cases with valid bases still succeeded within scope. Unobserved or unverified items are documented separately and not counted as PASS.

If deadlines or revocation-lag bounds exist, add project-committed values and measurement methods. Never adopt fixture numbers as default thresholds for all products.

## 13. Operational observability and requirement traceability

### 13.1. Monitoring to understand incidents without opening access

Minimal events may include request ID, action ID, decision state, finite cause code, and deployment revision. Tokens, secrets, or full policy objects are unnecessary to report dependency unavailability.

Metrics should use bounded-cardinality dimensions like action type and error category. Never put credentials or request IDs in labels.

Separate policy DENY counts from inability-to-decide counts. An ALLOW rate spike coinciding with policy-service errors is an investigative signal, though detection metrics never replace enforcement gates.

### 13.2. Illustrative traceability chain

```text
R-FC-01: policy service timeout opens data export path
  -> FC-01, FC-02, FC-05, FC-07
  -> three-state decision design and pre-export gate
  -> TC-FC-01, TC-FC-03, TC-FC-04, TC-FC-09, TC-FC-10
  -> responses, operation traces, object store, and synthetic events
  -> conclusion within tested build, configuration, and branches
```

Implementation tickets should state protected actions, allow bases, error states, gate owners, and outputs to inspect. If gateways, services, and consumers each enforce gates, never close all requirements after fixing only one layer's mapper.

Evidence should include valid allow cases. An implementation denying every request leaks no data yet fails functional contracts and availability requirements.

## 14. Practices often mistaken for fail closed

| Practice | Problem | Better specification |
|---|---|---|
| Allow when no DENY received | Missing decision treated as sufficient privilege | Explicitly require valid ALLOW |
| Return 403 after executing business logic | Side effects or data already crossed boundary | Place gate before action; inspect actual outputs |
| Disable writes while opening all reads | Reads can still leak data | Define permissions per action |
| Use ALLOW cache indefinitely during outages | Loses validity and revocation checks | Lock scope, TTL, and cache policy |
| Gateway checked so backend drops context | Backend may use wrong tenant or resource | Propagate trusted context and bind at usage |
| Open circuit breaker uses default allow | Fault tolerance turns into privilege grant | Fallbacks must preserve security preconditions |
| Dependency recovers so replay all jobs | Old jobs may lack permissions or already ran | Check permissions per policy and handle idempotency |
| Every log error halts the whole system | Fails to separate mandatory audit from best-effort diagnostics | Lock prerequisites per action |
| Post-write timeout means unexecuted | Can duplicate already-committed effects | Model indeterminate state and reconcile |
| All requests blocked so tests pass | Ignores required functionality and availability | Test both valid ALLOW and permitted degraded cases |

## 15. Specification practice for a multi-tenant report-export API

A system lets users export internal tenant financial reports. The API calls a policy service, creates a job, writes audit, and returns a download URL upon completion. When the policy service fails, current code uses the user's latest ALLOW without checking tenant or expiration. When the audit sink fails, the job still runs. The queue may replay jobs after recovery.

Build a specification containing:

1. Security invariants for job creation, data reading, and issuing download URLs.
2. `ALLOW`, `DENY`, `INDETERMINATE` model with valid allow bases per action.
3. Mandatory context list and prevention of missing tenant broadening queries.
4. Cache policy covering scope, validity, revocation, and behavior when prerequisites become unverifiable.
5. Clear decision on whether audit is mandatory; if so, define acceptable durability levels.
6. Enforcement gates before side effects and evaluation timing for long jobs.
7. Public error contract excluding secrets and traces, with proper correlation IDs.
8. Test matrix covering timeouts, wrong-tenant caches, late decisions, audit failures, and queue replays.
9. Oracles confirming no files, URLs, messages, or data are released unauthorized.
10. Recovery prerequisites, owners, and evidence required to reopen each action.

The dossier must let others determine when the system has sufficient grounds to act, when it must hold boundaries, and which functions can validly serve in a degraded state.
