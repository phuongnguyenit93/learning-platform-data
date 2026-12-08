# Authorization denial behavior: behavior when denying authorization

## 1. Denial must be an explicit business outcome

A user without approval rights sends a request to approve a payout proposal. The API returns `403`, yet before checking permissions, the application already saved state `APPROVED` or emitted a message instructing a worker to disburse funds.

To the UI, the request failed. To the business, the unauthorized action still occurred. This is not a successful denial.

**Authorization denial behavior** is the set of behaviors a system must execute when a subject is not permitted to perform an action, or when the system cannot yet establish sufficient conditions to allow that action.

A denial contract must cover at least:

- Recording no unauthorized state transition or business decision.
- Emitting no external effect or message authorizing such an effect.
- Disclosing no data the caller is not permitted to know.
- Never falling back to a higher-privileged execution path to complete the request.
- Returning an appropriate outcome so the client knows whether to authenticate, fix the request, wait for a service, or stop.
- Recording sufficient trace data for operations and investigation per system policy.

In business logic security, permission checks and post-check behavior must be treated as one unified mechanism. An accurate authorization expression can still be defeated if the denial branch partially persists data, swallows exceptions, or keeps running in the background.

## 2. Distinguishing denied from unable to evaluate

Not every non-`PERMIT` result shares the same cause.

| Evaluation result | Meaning | Behavior toward requested action |
|---|---|---|
| `PERMIT` | Mandatory authorization conditions established per policy | May proceed with business checks and execution |
| `DENY` | Grounded basis confirming the subject is not allowed | Do not execute the action |
| `NOT_APPLICABLE` | No applicable rule or no allow path found per design | Do not execute by default; log configuration issue if needed |
| `INDETERMINATE` | Cannot conclude due to missing mandatory attributes, authority source error, or evaluation error | Do not execute; handle as insufficient basis to permit |

Enum names may vary. What matters is never turning “saw no reason to forbid” into “permitted”.

### 2.1. Fail closed means blocking the action without sufficient basis

For example, the permission store times out during approval:

```text
Wrong:
    cannot read role → use default role APPROVER → proceed

Right:
    cannot read required condition → do not approve
    → return appropriate service error and record cause
```

Fail closed does not mean returning `403` for every error. Someone genuinely lacking permission and someone unevaluated due to a dependency failure must be distinguished operationally and usually in the API contract as well.

An unexpected programming bug must also never lead to an unauthorized action, yet it should not be disguised as a normal policy decision. The system may return an internal error, roll back, and alert according to its error-handling design.

### 2.2. Policy combining rules must be explicitly defined

Suppose one rule allows managers to approve while another forbids self-approval. Combining them with `isManager || isOwner` lets the creator bypass the prohibition via an overly broad allow branch.

Define combination semantics explicitly: action capability, object scope, and mandatory prohibitions must all be respected together. If choosing deny-overrides, enforce and test that exact behavior.

Business exceptions, if any, must be conditional rules with their own audit trail. Never treat policy-load errors, missing rules, or timeouts as a default allow exception.

## 3. Denying on the right identity, object, and snapshot

An authorization decision typically depends on:

```text
subject + tenant + action + object
+ state + business attributes + permission context
```

If input data is untrusted, both allow and deny branches can be wrong. The server must establish identity from authentication mechanisms, verify the active tenant, and load the object from authoritative sources.

Never accept self-declared `role`, `actorId`, `approvedBy`, `fromState`, or `tenantId` in the body as proof of permission. An ID appearing in the URL also only identifies the request target, never proving rights over that target.

### 3.1. Missing data must not be interpreted as absence of conflict

Dangerous examples:

- Failing to load the initiator and concluding the caller is not the creator.
- Failing to resolve linked secondary accounts and treating two accounts as independent people.
- Failing to read delegation relationships and falling back to the calling service's permissions.
- Failing to find limit configuration and assuming an infinite limit.

If an attribute is a mandatory condition, lacking it must block the action or enter a separate authorized handling workflow. Never use default values that expand permissions.

### 3.2. Structural checks differ from disclosing object rules

Malformed JSON or oversized requests can be rejected before loading the object. However, messages like “record already approved by director X”, “total exceeds limit Y”, or “currently awaiting payout” can leak data.

Return object-attached details only after establishing the caller is permitted to receive that information. An invalid request does not grant permission to disclose target contents.

## 4. HTTP contract and client messaging

HTTP status codes should reflect the outcome category without replacing business controls.

| Situation | Common code | Meaning for client |
|---|---|---|
| No valid identity or invalid credentials | `401` | Must authenticate via API-supported mechanism |
| Authenticated but lacking permission for action/object | `403` | Do not automatically continue action with current request |
| Nonexistent, or application conceals out-of-scope existence | `404` | Provides no object information to that caller |
| Permitted, yet state or version no longer matches | `409` | Handle conflict per contract; may need to re-read data |
| Malformed structure or failed data rules | `400` or `422` | Fix payload per API contract |
| Mandatory authorization source temporarily unavailable | `503` or design-appropriate dependency error code | Cannot process yet; never implies skipping checks |

For `401`, responses must align with the authentication scheme in use, including protocol-required challenges. Never switch to `401` and force clients into infinite re-login loops when the true cause is lacking permission scope.

### 4.1. Stable messages without leaking internal policy

A response for someone allowed to know the record exists might be:

```http
HTTP/1.1 403 Forbidden
Content-Type: application/json
Cache-Control: no-store

{
  "code": "ACTION_NOT_ALLOWED",
  "message": "You are not permitted to perform this operation.",
  "correlationId": "req-8f21"
}
```

Internal logs can record specific reasons such as self-approval prohibited, out of department, or permission revoked. Clients receive only the detail level allowed by disclosure policy.

Never return stack traces, queries, policy expressions, internal role lists, tokens, or other users' details to explain a denial.

### 4.2. Never report fake success for forbidden commands

For a single approval command, returning `200` with empty data while silently doing nothing often misleads clients into thinking it succeeded. Also never return “queued” when the system already knows the caller is unauthorized and no valid queued action exists per contract.

This differs from list APIs returning only objects the caller may view: an empty list can be a genuine success outcome. Batches with partial results can also use a success envelope with explicit per-item outcomes. Contracts must separate valid queries from denied actions.

## 5. Never leak existence or data through denial branches

### 5.1. Choose consistently between 403 and 404

If the caller is permitted to know the record exists yet cannot approve it, `403` may fit. If they must not know it exists, the app may return `404` identically to not-found within permitted scope.

When choosing to conceal existence, also inspect:

- Error codes and body structure.
- Names, amounts, owners, or states accidentally appearing in messages.
- Headers, links, and debug payloads.
- Other endpoints like search, counts, file downloads, or status queries.
- Timing or response-size differences exploitable in practical settings.

Changing only the status code to `404` does not guarantee eliminating all inference channels. Reduce unnecessary differences and test meaningful leakage paths; do not blindly add fixed delays to every request by default.

### 5.2. Response caching and decision caching

Responses with sensitive or caller-dependent content must never be accidentally shared across subjects. `Cache-Control: no-store` fits many sensitive responses; if caching intentionally, partition and invalidate strictly per contract.

A `404` generated to hide a record from user A must not become a shared response served to user B who has read rights. Likewise, never serve B's prior success response to A.

Authorization decision caching is a separate concern. Keying only by `resourceId` is insufficient: subject, tenant, action, and relevant versions/attributes are usually also needed. Caching denies too long can keep blocking after access is granted; caching permits too long can keep allowing after revocation.

If caching, define acceptable staleness, invalidation conditions, and actions prohibited from using stale decisions. Never use cache as an unbounded allow fallback when the authority source fails.

## 6. Ensuring no unauthorized business mutations occur

### 6.1. Check before effects, protect until commit

The basic sequence of a new command is:

```mermaid
flowchart TD
    A[Authenticate and validate shape] --> B[Load scoped business snapshot]
    B --> C[Evaluate required authorization]
    C -->|Permit| D[Check state and business guards]
    D --> E[Conditional update and transactional records]
    E --> F[Commit]
    C -->|Deny or no applicable grant| G[Return safe denial]
    C -->|Cannot determine| H[Return suitable service error]
    G --> I[Record denial outside rolled back business work]
    H --> I
```

The diagram emphasizes logical relationships. Audit implementation may vary, yet non-permit branches must never fall through into updates.

### 6.2. Java illustration for an approval command

The following example uses application-implemented dependencies and assumes transactions roll back when the callback exits with an exception. This is contract-illustration code, not a complete application.

```java
enum DecisionKind {
    PERMIT, DENY, NOT_APPLICABLE, INDETERMINATE
}

record AuthorizationDecision(
        DecisionKind kind,
        String internalReason,
        String policyVersion) {}

ApprovalReceipt approve(UUID requestId, ApproveCommand command) {
    Actor actor = identity.requireAuthenticatedActor();
    validateShape(command);

    return transactions.required(() -> {
        PaymentRequest request = requests
                .lockByTenantAndId(actor.tenantId(), requestId)
                .orElseThrow(NotFound::new);

        AuthorizationDecision decision = authorization.evaluate(
                actor, "APPROVE", request);

        switch (decision.kind()) {
            case PERMIT -> { }
            case DENY, NOT_APPLICABLE ->
                    throw new AccessDenied(decision.internalReason());
            case INDETERMINATE ->
                    throw new AuthorizationUnavailable();
        }

        request.requireExpectedVersion(command.expectedVersion());
        request.requireState(RequestState.IN_REVIEW);
        businessRules.requireApprovalReady(request);

        int changed = requests.markApproved(
                actor.tenantId(), request.id(), request.version(),
                request.basisPackageId(), actor.userId());
        if (changed != 1) {
            throw new Conflict("CONCURRENT_MODIFICATION");
        }

        ApprovalReceipt result = new ApprovalReceipt(
                request.id(), request.version() + 1, "APPROVED");

        audit.appendSuccessfulApproval(actor, request, decision, result);
        outbox.appendRequestApproved(request, result);
        return result;
    });
}
```

Conditions of the example:

- `actor.tenantId()` belongs to a verified tenant context.
- `authorization.evaluate` uses trusted permissions and object relationships; expected dependency errors can be represented as `INDETERMINATE`.
- Unexpected exceptions still fail the transaction; no catch branch returns permit.
- `markApproved` binds source state, version, and inspected basis, and must check affected row count.
- Mandatory success writes stay in the same transaction; no `APPROVED` write occurs in a separate transaction prior to authorization.
- Error handling outside the transaction maps `AccessDenied` or service errors into appropriate responses and records denials via a separate mechanism.

Never pass raw `internalReason` to clients if it exceeds permitted disclosure bounds.

### 6.3. Rollback must genuinely take effect

Common bugs include catching exceptions and still committing, writing inside a separate already-committed transaction, or ORMs flushing tracked dirty state while the request finishes on a success branch.

Do not rely on “threw an exception” without checking rollback configuration. With a specific transaction manager, configure exception rules and transaction boundaries per design.

A denial may still record audits, rate-limit counters, or valid technical processing state. The invariant is **no unauthorized business mutations**, not that the entire system writes zero bytes.

## 7. External effects and asynchronous processing

### 7.1. Never execute first and check permissions afterward

Sending approval confirmation emails, calling payment gateways, or provisioning external permissions before evaluating authorization is the wrong order. Local transaction rollbacks cannot recall effects already dispatched externally.

With an outbox, effect-authorizing messages must be written alongside the accepted business decision. The denial branch may record security monitoring events per policy, yet must never emit an event consumers interpret as authorized payout.

Do not simply rename an event and assume every consumer understands. Maintain an explicit contract distinguishing “someone attempted an action” from “business action was accepted”.

### 7.2. Check at intake or when the worker runs?

Define when permission conditions must hold:

| Design | What must be guaranteed |
|---|---|
| Permission must still hold when worker runs | Check appropriately at execution time; revoked permissions block unexecuted steps |
| Accepted command creates bounded execution delegation | Persist trusted delegation basis with exact scope and expiration; worker never widens it |
| Service fulfills a system obligation independently | Service holds dedicated permission for that task; never impersonates users or drops object controls |

Never silently fall back from user permissions to broader service permissions when the user is denied. If workers are permitted to proceed under a finalized delegation, that must be an intentional design, not a fallback due to missing data.

`202 Accepted` may confirm only job intake per contract, not necessarily completion. If authorization is decided in the background, clear failed/denied states are required and effects must never run before that decision.

### 7.3. Denials must not become infinite retry loops

Confirmed lack of permission usually does not resolve itself through repeated retries. Workers must distinguish permission errors, transient errors, and states needing intervention.

Dependency errors can be retried with bounds and appropriate backoff. Every attempt must preserve mandatory authorization checks; never drop checks after several failures.

### 7.4. Denying new actions does not erase past effects

If a payout already succeeded and the user's permission is later revoked, blocking them from issuing new commands does not turn transferred funds back into untransferred. The system still needs to reconcile or finish obligations through an appropriately authorized subject.

Never auto-refund, cancel orders, or delete history simply because a subsequent request is denied. Compensation actions are separate workflows with corresponding conditions, authority, and idempotency.

## 8. Concurrency and permission revocation timing

An allow or deny decision is meaningful only when you know which snapshot it evaluated and how far it is protected.

Example:

```text
T1: Reads caller still holds approval permission.
T2: Revokes permission and commits.
T1: Writes APPROVED based on previously read permission.
```

The system must decide whether this execution schedule is forbidden under its guarantees. If policy requires no approval transaction to commit using stale rights after a revocation commits, strong synchronization between revocation and approval paths is needed.

Merely reading permissions inside a transaction does not provide that guarantee. Locking related records, atomic permission-version checks, or another consistency design may be required. When the permission store lives outside the business database, acknowledge local transaction limits.

### 8.1. Business snapshots can also change

An approver may be authorized for a one-million record but not for a hundred-million record. If the amount changes after checking and the update matches only by ID, the system can execute an action that should have been denied.

Locks or conditional updates must cover decision-affecting data. If data resides in child tables, all edit paths must participate in shared revision/version rules or matching locks.

### 8.2. Conflicts differ from missing permission

When version changes, return a conflict error to callers permitted to know that detail. After the client re-reads and sends a new command, the server evaluates permissions on the new basis.

Never auto-retry by accepting arbitrary changed data on the user's behalf. A changed amount or recipient may require explicit review and re-confirmation.

## 9. Retries, idempotency, and stored outcomes

### 9.1. Denials must not trigger retries with higher privilege

A client or gateway must never see `403` and automatically swap to an admin token, switch tenants, use a service account, or hit another endpoint to fulfill the same intent.

If the user is granted permission later, they may submit again through a valid flow. That differs from automatic privilege escalation to bypass the current decision.

For transient errors, clients may retry per contract using appropriate idempotency keys if commands risk duplication. The server must still evaluate fully before new effects.

### 9.2. Never return idempotency responses before checking permission to receive the outcome

Suppose a command succeeded and its result is stored under a key. Another caller or someone who lost permission must not receive the full outcome merely by knowing that key string.

Scopes and fingerprints must prevent cross-use across tenants, subjects, actions, objects, and command contents per design. Before returning a stored result, verify current permission required to receive it.

The replay branch is not a new command: it does not re-execute state transitions or require the old source state to remain. Yet it is also not a path bypassing access checks.

### 9.3. Storing denial outcomes requires explicit policy

Never let a forbidden request reserve a key in a shared scope and block valid subjects from running their commands. Also never serve a denial response containing sensitive data in the wrong context.

Some APIs may persist certain error outcomes under an idempotency contract. If so, separate historical processing outcomes from current permissions and rules for fresh attempts. Never cache denies indefinitely by default, blocking a newly authorized user from acting.

Idempotency outcomes of successful commands, policy caches, and denial audits are three distinct data types. They serve different purposes and have different reuse conditions.

## 10. Batches, list APIs, and alternative actions

### 10.1. Atomic batches

If the contract is all-or-nothing, one denied item must result in zero business mutations committed for the batch. Never execute each item in a separate transaction and merely return an error at the end as if everything rolled back.

Check every object and preserve consistency until write time. One generic role check is insufficient when a batch may contain the caller's own records, cross-tenant records, or mixed states.

### 10.2. Batches with partial outcomes

If the contract permits partial processing, outcomes must be explicit per item: succeeded, denied, conflicted, or transient error within permitted disclosure bounds.

Clients need a way to retry incomplete items without repeating effects on succeeded ones. Never return a blanket `success = true` flag misleading users into thinking every request was accepted.

### 10.3. Queries and result filtering

A search API may return a list containing only viewable resources. That is normal query behavior per contract, not hiding a forbidden command behind an empty response.

Verify total counts, pagination, filters, search suggestions, and error messages so out-of-scope data is never disclosed. Permission to view a list does not grant permission to execute actions on individual objects.

### 10.4. Never silently change intent after denial

For instance, a user cannot approve yet can ask someone else to approve. Those are two different commands. An application may guide toward valid next actions, but must never falsely record that approval succeeded.

If a design includes automatic fallback actions, they must live in an explicit contract and be independently authorized. Denial is never a license to downgrade to a less-controlled business path or trigger unconsented side effects.

## 11. Auditing, observability, and operations

A useful denial record typically includes:

- Server timestamp and appropriately verified correlation/request ID.
- Subject, tenant, and requested action.
- Object reference within permitted logging bounds.
- Outcome (`DENY`, no rule, or unable to evaluate).
- Internal reason code, policy version, and relevant attribute sources when needed.
- Where execution stopped and whether a preexisting operation existed.

Never dump tokens, secrets, credentials, or full records into logs merely to explain permission errors. For untrusted request inputs, sanitize strings capable of corrupting log structure.

### 11.1. Recording after rollback

If a denial audit is inserted inside a transaction that rolls back due to `AccessDenied`, that record may vanish too. Use an appropriate observability mechanism such as writing outside the business transaction boundary or a dedicated recording channel designed for this purpose.

If the audit mechanism fails, never flip deny to allow. Error handling or missing-audit policies depend on operational requirements, yet forbidden actions must still never execute.

### 11.2. Distinguishing attacks from configuration incidents

Repeated denies across sequential IDs may indicate resource enumeration. A spike of `NOT_APPLICABLE` after deployment may indicate missing policies. Rising `INDETERMINATE` rates may indicate a failing permission store.

Lumping everything into “forbidden” destroys diagnostic visibility. Conversely, operational diagnostics need not appear in public responses.

### 11.3. Prevent logs from becoming a resource-exhaustion vector

Denied requests can arrive in high volume. Apply rate limiting, aggregation, or observability-channel protections as needed while keeping required traceability data.

Log-flood protections must never alter authorization decisions or silently blind detection of critical event classes. Separate operational resource protection from action-allowing logic.

## 12. Common denial behavior pitfalls

| Implementation | Risk | Fix |
|---|---|---|
| Save state first, check permission later | Returns error while business state changed | Check before effects and guard conditions until commit |
| Catch all exceptions and allow | Dependency failures become privilege escalation | Refuse execution when basis is lacking; classify errors clearly |
| Return `403` when permission store is down | Hides outages; client cannot react properly | Distinguish deny from unable to evaluate |
| Switch to service token after deny | System performs unauthorized action for caller | Preserve true authority or use explicit delegation |
| Return `404` with names and amounts in message | Still leaks existence and data | Design status, body, and related endpoints consistently |
| Cache solely by resource ID | Serves wrong outcomes across users | Scope caches and invalidation by full context |
| Return idempotency outcome solely by key | Leaks data or reuses another context's outcome | Bind key/fingerprint and check outcome-viewing permission |
| Deny API yet job still runs | Unauthorized effect happens later | Explicit queue contract and execution-time checks |
| Batch commits partially then reports full rollback | Misleads client into duplicate retries | Implement and enforce atomic or partial mode accurately |
| Log denial inside transaction that rolls back | Loses investigative trail | Record via appropriate channel outside rolled-back work |
| New denial deletes prior sent operation | Loses track of uncertain external effects | Preserve history and reconcile via authorized subject |
| Assert only error status returned | Misses mutated data or emitted events | Assert on state, decisions, and side effects |

## 13. Testing denial behavior

### 13.1. Minimum scenarios

| Scenario | What must be verified |
|---|---|
| No valid credentials | No access/effect; response matches authentication contract |
| Valid identity, lacks action permission | Explicit deny, zero business mutations |
| Has role, outside tenant/department | Generic role cannot bypass object scope |
| Creator has baseline rights, tries self-approval | Blocked by anti-self-approval invariant |
| No rule for valid application action | Never default-permits; emits configuration trace |
| Policy or identity store times out | Zero effects; error properly classified |
| Body spoofs role, actor, tenant, or source state | Does not alter decision basis |
| Out-of-scope user hits multiple endpoints for same object | No data leaked via messages, counts, files, or states |
| Fails after mandatory write before commit | Atomic business data rolls back properly |
| Worker receives job then loses permission per chosen semantics | Never executes against execution-time guarantees |
| Key replayed by caller unauthorized to view result | Does not return stale response across permissions |
| Batch contains forbidden element | Matches published all-or-nothing or partial mode |
| Permissions or data change concurrently | Behavior matches consistency guarantees, never uses unauthorized stale snapshot |
| Denial audit unavailable | Audit failure never lets forbidden action pass |

### 13.2. Inspecting data and effects after the response

For a denied command, compare business projections before and after: state, basis, approver, counted votes, and execution operations. Verify no action-authorizing event was inadvertently emitted.

Do not demand the entire database remain byte-immutable if audits, rate limits, or request traces are validly recorded. Clearly distinguish observability records from business outcomes.

At external boundaries, use fakes or observability hooks to confirm no forbidden instruction was sent. Mocking that a policy function was called does not prove no effect ran before or after the denial branch.

### 13.3. Positive tests and isolating root cause

Add cases where an authorized user succeeds, catching implementations that always deny. When testing anti-self-approval, grant the maker sufficient roles and limits so the failure is genuinely caused by that invariant.

When testing policy failures, keep other conditions valid and inject the fault at the exact point. Do not accept an accidental fixture error as proof of production fail-closed behavior.

### 13.4. Concurrency, rollback, and caching

Control timing of two transactions reading permissions, altering bases, revoking, and committing to reproduce dangerous schedules. Do not fire random concurrent requests and conclude safety just because no failure appeared.

Test response caches between two users, permit caches after revocation, deny caches after grant, and colliding idempotency keys across contexts. Verify timing bounds against the system's actual commitments.

For transactions, locks, and constraints, use integration tests against the deployed database engine where needed. For identity boundaries and error mapping, test APIs through real authentication paths rather than pre-populated unit test contexts alone.

## 14. Self-reviewing the denial contract

Before finalizing a sensitive action, be able to answer:

1. How does the system distinguish missing identity, missing permission, missing rule, and unable to evaluate?
2. Without `PERMIT`, can any path still persist outcomes or emit effects?
3. Do exceptions genuinely roll back mandatory writes, and has any separate transaction already committed earlier?
4. Do responses match the contract and contain only information the caller is allowed to know?
5. Could caches, idempotency, or retries return outcomes or widen permissions in the wrong context?
6. At what point in time and under what scope are asynchronous tasks authorized?
7. Under what guarantee are permission revocations and data changes between check and update protected?
8. Do batches and admin paths preserve the same invariants?
9. Do denial audits survive business rollbacks without logging unnecessary secrets?
10. Do tests assert on state and side effects rather than only HTTP status codes?

A proper denial must halt unauthorized actions, preserve business invariants, and return feedback strictly within permitted information bounds. That must continue to hold during dependency failures, request retries, permission changes, and asynchronous processing.
