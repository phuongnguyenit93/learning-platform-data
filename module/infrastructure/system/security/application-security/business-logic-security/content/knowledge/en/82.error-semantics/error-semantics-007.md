# Error disclosure boundary

## 1. An error is also data returned to the caller

In the **Error Semantics** chapter, the *error disclosure boundary* defines what a caller is permitted to learn when an operation fails or its outcome is undetermined. This boundary covers messages, error codes, HTTP statuses, headers, response timing, and every related output channel.

An API might properly block an unauthorized refund yet still return:

```json
{
  "code": "REFUND_LIMIT_EXCEEDED",
  "message": "Order can refund up to 850000 VND more",
  "ownerEmail": "owner@example.test",
  "approvalState": "APPROVED"
}
```

If the caller is not permitted to know about that order, the error leaked its existence, owner, approval state, and limit. Simply withholding the refund is not enough to protect the full business rule.

The goal is giving authorized users enough information to resolve their situation without turning the API into a tool for object enumeration, policy inference, or unauthorized data reads.

Invariant to uphold:

> Every public detail in an error response must match the recipient's permission to know that information—not merely their permission to call the endpoint.

Not all errors need to look identical. A user acting on their own order may need to know it lacks approval. Someone probing IDs of another tenant must not receive that same detail. Designs must distinguish both cases explicitly rather than choosing between “expose everything” and “every error is generic.”

## 2. Distinguishing permission to act from permission to know

### 2.1. Being allowed to invoke an action does not grant access to every fact

An actor may have permission to request a refund without being allowed to view risk formulas, profit margins, or internal partner limits. A support agent may view processing status without seeing destination payout account details.

Evaluate at least three questions:

```text
mayDiscover(actor, object)
  Is the caller allowed to know this object exists?

mayPerform(actor, action, object)
  Is the caller allowed to perform this action?

mayKnow(actor, detail, object, context)
  Is the caller allowed to know this specific error detail?
```

These decisions do not substitute for one another. Consent for one purpose does not grant permission to inspect another subject's consent status. Knowing an object ID or idempotency key does not prove permission to read the object or historical outcomes.

### 2.2. Classifying information that can flow through errors

| Information type | Example | What to determine |
|---|---|---|
| Public syntax | Missing required field, invalid amount format | Can this be explained without reading secret state? |
| Existence | Valid order ID, registered account | Does the caller have object-discovery permission? |
| Business state | Approved, paid, refunded | Do they have permission to read that state in the current context? |
| Business values | Remaining limit, partner price, balance | Is returning the exact figure necessary and permitted? |
| Defensive policies | Abuse detection thresholds, risk score, exception rules | Which details belong strictly to internal investigation? |
| System internals | SQL, stack trace, internal service, connection string | Never expose on public APIs by default |
| Execution outcome | Not applied, committed, outcome unknown | Does the system have sufficient evidence to assert it? |

The same internal reason can map to different public phrasings depending on recipient permissions. Conversely, multiple internal reasons can map to one public error when distinguishing them would leak information.

## 3. Disclosure channels beyond the message

### 3.1. Error codes and HTTP statuses

Two identical messages saying “Unable to perform request” paired with statuses 404 and 409 still reveal two distinct branches. A code like `ORDER_EXISTS_BUT_NOT_YOURS` leaks existence even when the message omits the order name.

If the contract conceals out-of-scope objects, “non-existent” and “not discoverable” must share the same public error shape—such as `RESOURCE_UNAVAILABLE` with HTTP 404. This is a contract choice for that boundary, not a rule that all authorization errors across the system must use 404.

For objects the caller is permitted to know exist, you can return specific action-denial or state-conflict errors provided that content is also permitted. HTTP status does not replace stable business codes; business codes must not circumvent the disclosure policy either.

### 3.2. Headers and response structure

Places to inspect include:

- `Location` headers pointing to an operation or object the caller cannot view.
- ETags, object versions, or update timestamps appearing only when the object exists.
- `Retry-After` or overly detailed cooldown info tied to another subject.
- `errors`, `details`, `extensions` arrays, or nested `cause` fields carrying data stripped from the main message.
- Differences in length, field count, and pagination between hidden objects and non-existent objects.
- Divergent error templates across JSON, HTML, legacy API versions, and alternative HTTP methods on the same resource.

If a response depends on identity or carries private data, design matching cache policies. A public cache keyed solely by URL can serve an authorized user's detailed error to someone else.

### 3.3. Timing and secondary behavior

A branch returning immediately when an ID does not exist versus a branch running multiple queries when it does can create a timing signal. Uniform JSON errors alone do not eliminate this.

Reduce flow-induced differences: query within permitted scope, do not fetch sensitive data solely to build an error, and do not invoke dependencies conditional on secret state before returning a single generic phrase. For sensitive flows like account recovery, asynchronous intake and uniform contract responses can help.

Do not treat adding random delays as proof that a leak is fixed. Noise can be averaged out across repeated samples while adding operational cost. Timing risk must be evaluated by execution paths, sample counts, and threat model; never promise strict constant time across arbitrary business operations.

## 4. Context-based disclosure policy

A decision matrix keeps individual exceptions from picking their own messages:

| Verified context | Internal result | Usable public response |
|---|---|---|
| Unauthenticated on a login-required endpoint | Missing valid identity | Auth error per contract; do not look up object details to explain |
| Actor cannot discover object | Missing or out of scope | Uniform `RESOURCE_UNAVAILABLE` error |
| Actor knows object, lacks action permission | Action not allowed | Action-permission error if it leaks no other state |
| Actor authorized and allowed to read approval state | Missing approval | `APPROVAL_REQUIRED` with valid next guidance |
| Actor allowed to request operation, cannot view risk details | Risk rule rejected | Generic condition failure; do not return score or thresholds |
| Authoritative state unreadable | Dependency failure | Transient error; do not pretend the object does not exist |
| Lost response after effect may have occurred | Outcome unknown | Unknown-outcome error or status with valid check path |

Status codes and code names in this lesson are illustrative API contract examples. Systems must choose consistent mappings and test them—never assuming every `deny` becomes one status or every exception is a user error.

Separate three tiers of information:

```text
Public error:
  Stable code, safe message, appropriate guidance, correlation reference.

Diagnostic event:
  Internal reason, rule, phase, data-minimized technical context.

Audit/business record:
  Decisions and effects requiring durable retention with dedicated read controls.
```

Internally retained details still need protection for sensitive data. Do not dump raw stack traces containing tokens into logs and assume hiding them from the API completes the security boundary.

## 5. Evaluation ordering dictates the error boundary

### 5.1. Do not evaluate secrets before establishing authorization

A dangerous ordering:

```text
Read order by arbitrary orderId
→ check payment status
→ check remaining limit
→ only if all pass, check whether caller has permission
```

An out-of-scope caller can observe `NOT_PAID`, `LIMIT_EXCEEDED`, or `FORBIDDEN` in turn to infer facts. Rewriting every message to a generic sentence at the end is insufficient if status, reason, or timing still differs.

A better controlled ordering:

```text
Authenticate identity
→ validate public syntax independent of secret state
→ resolve object within discoverable scope
→ verify current action permissions
→ determine permitted disclosure level
→ evaluate invariants and execute transaction
→ map error per disclosure policy
```

Public syntax validation can run early: missing fields, malformed formats, or non-positive amounts when those are public input rules. Data-dependent checks such as remaining limits or approval states require proper authorization context before disclosing results.

Querying by tenant is necessary in many models yet often insufficient: two users in the same tenant may still have different object visibility. If the query cannot express the full policy, run proper authorization checks before reading extra details or crafting object-specific errors.

### 5.2. Illustrative Java flow

The pseudocode below expresses ordering and responsibilities, not a drop-in production refund implementation:

```java
@Transactional
public RefundReceipt requestRefund(
        VerifiedActor actor,
        RefundCommand command) {

    publicInput.validateSyntax(command);

    // Scope comes from verified identity, never from client-supplied tenantId.
    RefundTarget target = orders.findDiscoverableRefundTargetForUpdate(
        actor.scope(), command.orderId());

    if (target == null) {
        throw failures.resourceUnavailable();
    }

    if (!permissions.mayRequestRefundNow(actor, target)) {
        // Action-denied error used here only because discovery permission was respected.
        throw failures.actionForbidden();
    }

    DisclosureGrant disclosure = disclosurePolicy.forRefund(actor, target);
    RuleOutcome outcome = refundRules.evaluate(target, command);

    if (outcome.isError()) {
        throw failures.evaluationUnavailable(outcome.internalReason());
    }

    if (outcome.isDenied()) {
        throw failures.ruleDenied(
            outcome.internalReason(),
            disclosure,
            EffectStatus.NOT_APPLIED);
    }

    return refundWriter.applyWithCommitGuards(target, command);
}
```

Accompanying contracts:

- `VerifiedActor` must never be built by copying client-declared role, tenant, or user ID.
- The repository returns only discoverable objects per policy; infrastructure read failures must raise infrastructure errors rather than returning `null` and masquerading as non-existent.
- Action permissions and state used for writes need consistency controls if they can change concurrently. A pre-transaction check alone does not protect all invariants.
- `DisclosureGrant` is created server-side for the exact actor, object, and action—never a client flag turning on verbose errors.
- `NOT_APPLIED` applies only to branches proven to have no side effect. Never reuse that claim for timeouts after external calls.
- Handlers build the public error DTO only after observing the true transaction outcome; never serialize raw exceptions or `DisclosureGrant` into responses.

Mappers should not re-query objects solely to “polish” messages. That can open new race conditions, read out of scope, or introduce timing signals. Carry the minimal disclosure context established at the business boundary, defaulting to restrictive when context is missing.

## 6. Designing error DTOs and controlled mapping

### 6.1. Public DTOs have their own schema

Example error for a caller allowed to read approval state:

```json
{
  "code": "APPROVAL_REQUIRED",
  "message": "The request must be approved before proceeding.",
  "correlationRef": "corr-generated-by-server",
  "nextAction": "REVIEW_APPROVAL"
}
```

Example for an undiscoverable object:

```json
{
  "code": "RESOURCE_UNAVAILABLE",
  "message": "No accessible resource found.",
  "correlationRef": "corr-generated-by-server"
}
```

Server-controlled correlation references help locate internal events. They are not credentials granting permission to view logs or operation status. Never attach an internal dashboard link or privileged lookup token as a bonus inside an error.

When adding `nextAction`, guidance must fit the recipient's permissions. Never point an out-of-scope user to `/approvals/{secretApprovalId}` or reveal the approver's name on a confidential record.

### 6.2. Mapping against an allowlist

A mapping table for refund rules might be:

| Internal reason | Disclosure condition | Public code |
|---|---|---|
| `object_missing` | Any case at the existence-concealment boundary | `RESOURCE_UNAVAILABLE` |
| `object_outside_discovery_scope` | Same boundary as above | `RESOURCE_UNAVAILABLE` |
| `approval_missing` | Permitted to know object and approval state | `APPROVAL_REQUIRED` |
| `approval_missing` | Knows object, disallowed from viewing state details | `ACTION_NOT_AVAILABLE` |
| `risk_rule_rejected` | Not permitted to know policy details | `ACTION_NOT_AVAILABLE` |
| `remaining_exceeded` | Permitted to know refund conditions | `REFUND_AMOUNT_NOT_ALLOWED`, without exposing exact limit by default |
| `dependency_unavailable` | Cannot evaluate reliably | `TEMPORARILY_UNAVAILABLE` |
| Unclassified failure | Insufficient safe context | `INTERNAL_ERROR`, no raw message leaked |

The `ACTION_NOT_AVAILABLE` rows apply only after discovery rights and action context are established; never use them in place of existence-concealing errors on another branch and accidentally create a distinguishing signal.

A specific error code need not expose every fact behind the decision. For example, a user may learn the requested amount is invalid without learning the secret risk-threshold formula or partner overrides.

### 6.3. Shortcuts that break boundaries

```java
// Never use exception messages as the public contract.
return error(exception.getMessage());

// Never serialize raw error objects containing cause, stack, or internal context.
return json(exception);
```

Also control framework validation errors: many default handlers include `rejectedValue`, class names, or messages echoing raw inputs. Return only allowed field paths and static prompts; never echo tokens, account numbers, or sensitive values just to say they are invalid.

Messages can be localized, while codes and disclosure policies stay constant. Translations must not accidentally add details that another language version hid. Never let `debug=true` query parameters, arbitrary headers, or unverified roles enable public stack traces.

## 7. Transactions and races limit what can be asserted

### 7.1. A failed update does not identify a single cause

Suppose a refund update uses a compound condition:

```sql
UPDATE refund_budget
SET refunded_amount = refunded_amount + :amount,
    revision = revision + 1
WHERE tenant_id = :tenant_id
  AND order_id = :order_id
  AND revision = :expected_revision
  AND refund_approved = TRUE
  AND refunded_amount + :amount <= refundable_amount;
```

When zero rows are updated, the revision might have changed, approval might have been revoked, remaining budget might be insufficient, or no object exists in scope. Do not infer “remaining limit is X” or “order does not exist” from zero rows.

For a caller allowed to know the object, return a safe conflict and ask them to re-read state if permitted by contract. Returning a more specific reason requires authoritative facts and honoring the disclosure boundary. Re-reading outside the transaction may observe newer state differing from the original cause of failure; do not present it as certain proof of the past.

If a database constraint error embeds constraint names, duplicate key values, or row data, translate it strictly to the chosen public code. Never return raw SQL exceptions to tell the caller why a transaction rolled back.

### 7.2. Pre-commit, post-commit, and undetermined failures

| Situation | What the system can know | Phrasing to avoid |
|---|---|---|
| Blocked before side effects, no external steps | Protected action was not executed | Do not invent specific unauthorized causes |
| Confirmed local transaction rollback | Changes inside transaction had no effect | Do not overgeneralize that external calls also rolled back |
| Commit succeeded, response serialization failed | Effect already occurred | “Operation failed, please create a new request” |
| Timed out after calling external partner | May have been accepted or executed | “Definitely no refund was issued” |
| Commit confirmation not received | Insufficient evidence of final state | Returning a definitive conclusion merely because client saw an error |

Error responses must both protect data and stay honest about outcomes. A general statement like “Unable to complete response” can be more accurate than asserting “Operation cancelled” when the system has not determined the effect.

If the contract supports unknown states, use a code like `OPERATION_STATUS_UNKNOWN` paired with instructions to check an operation the caller is allowed to view. Never use a diagnostic correlation reference as an access token to query operations.

### 7.3. Retry instructions also sit inside the error boundary

A “please retry” message can trigger duplicate effects if the operation is unprotected. For requests that may already have taken effect, reuse the operation's idempotency mechanism per contract or check status first rather than automatically minting a new key.

Reusing a key also does not grant permission or guarantee external systems avoid duplicate processing. Guidance must match implemented controls and verifiable state. Never return `retryable=true` merely because the status is 500 or 503.

Status-checking paths must verify actor, tenant scope, operation permissions, and viewable detail level. Knowing an operation ID or receipt does not grant permission to read someone else's amounts, recipients, or outcomes.

## 8. Idempotency can persist over-privileged errors

### 8.1. Response caches are data stores requiring authorization

An idempotency implementation might store both status and body and replay them verbatim when a key repeats. If that body contains limits, approval state, or object facts, the cache becomes another read path for that data.

Maintain these conditions:

- Scope keys by tenant, actor or principal, and operation per contract; never use one shared global namespace.
- Requests with the same key but different business content must be handled as conflicts, never reinterpreted as another operation.
- Check read permission and disclosure level against current state when serving stored data—especially if roles, ownership, or consent changed.
- Minimal receipts and detailed payloads may require distinct read policies.
- Never serve old errors or results to another actor simply because they know the key.

Returning `IDEMPOTENCY_CONFLICT` need not include the prior payload, hashes of sensitive data, creator, or prior amount. Distinguishing an absent key from another actor's key can also leak existence if an endpoint allows probing a shared namespace.

### 8.2. Do not freeze old permissions inside a cached response

Suppose a staff member previously had read access to a record and received an error naming the approver. Later, their permissions are revoked. Resending the key must not become a way to re-read the approver's name from the response cache.

Either persist normalized business results and rebuild the projection under current permissions, or enforce authorization before returning stored responses. Either way, preserve effect idempotency without treating cached content as a perpetual disclosure grant.

If the operation already committed yet the actor no longer has permission to view details, protect the data without falsely claiming the operation never existed or rolled back. A read-permission error aligned with the public boundary can pair with controlled support channels instead of leaking old outcomes.

## 9. Common business scenarios

### 9.1. Enumerating objects by varying IDs

A caller tries order IDs sequentially. If missing orders return 404, others' orders return 403 with `APPROVED`, and already-refunded orders return 409, they can classify orders without read permission.

The solution is establishing discovery boundaries first, returning the same error shape for “no accessible object” at that boundary, and never reading secret state to craft explanations for out-of-scope callers. Rate limits and enumeration detection reduce abuse yet do not fix responses that already leak.

### 9.2. Inferring approval state

`approve` or `execute` endpoints can expose approvers, remaining steps, or hold reasons. The requester is not automatically entitled to know internal approval rules.

You can return “Request does not meet execution requirements” to callers permitted only to learn availability, while users allowed to view the workflow receive `APPROVAL_REQUIRED` with appropriate guidance. Never return a link to an approval record the recipient cannot open.

### 9.3. Tampering with price and probing acceptance thresholds

If an error returns the submitted price, secret floor price, maximum discount, and adjustment formula, a caller can probe repeatedly to learn internal rules.

The server must still compute valid prices itself and protect transactions. Responses should only return quotes or terms the actor is permitted to see—such as prompting to refresh the session's own quote. Do not confuse “hiding thresholds” with skipping price verification; real protection stays in server-enforced rules.

A `quoteId` must also bind to the right actor, scope, and content per design. Quote errors must not disclose someone else's quote or allow reusing old quotes to bypass new conditions.

### 9.4. Account recovery and contact verification

A flow can return the same acknowledgment for existing and non-existent addresses, such as “If the details match, instructions will be sent to the registered channel.” Do not definitively claim “sent” if merely queued or if no matching account exists.

Check status, headers, timing, quotas, and delivery-provider errors too. Asynchronous responses only reduce part of the difference; they do not automatically eliminate every inference channel. Authentication proofs, verification codes, and recovery links must never appear in errors.

Infrastructure outages must not be disguised as a false account conclusion. Intake policies, queues, and service-unavailability states must align without turning account existence into an unintended public signal.

### 9.5. Batches, GraphQL, WebSockets, and background jobs

The boundary does not end at REST controllers. Batch result arrays, partial error fields, WebSocket messages, status emails, and webhooks can all carry the same sensitive details.

In batches, never return reasons distinguishing “does not exist” from “exists but not yours” for out-of-scope IDs. Separate counts for those two categories can also leak, even without returning individual records. Return only totals or categories at the level the recipient is permitted to know.

A job created while an actor had permission that finishes after permissions changed must not automatically push old details to notification channels. Enforce permissions and disclosure policies at result-delivery time as required by the system—not solely at enqueue time.

## 10. Keeping internal diagnostics without leaking through other channels

### 10.1. Store internal reasons separately from public codes

A data-minimized diagnostic event might record:

```json
{
  "event": "business_operation_rejected",
  "operation": "refund",
  "rule": "refund_approval_required",
  "internalReason": "approval_missing",
  "publicCode": "ACTION_NOT_AVAILABLE",
  "disclosureClass": "object_visible_details_restricted",
  "effectStatus": "not_applied",
  "correlationRef": "corr-generated-by-server"
}
```

The divergence between `internalReason` and `publicCode` is intentional. Internally, operators need to separate business conditions from dependency failures; externally, callers learn only what the contract permits. Do not collapse all internal errors into one reason just to hide info and blind operations.

These fields come from defined enums rather than raw messages or request values. When object references are needed for investigation, use appropriate formats, storage locations, and read permissions; never put emails, object IDs, or correlation references into metric labels.

`effectStatus` must rest on execution evidence. It must not default to `not_applied` for every exception. Unknown cases need a matching state instead of a value that makes dashboards appear more certain than reality.

### 10.2. Support channels also have boundaries

A support agent holding a correlation reference does not automatically gain read access to every detail of the case. Lookup tools must authenticate operators, restrict scope, and audit access appropriately.

Never paste internal errors containing tokens, queries, or payment data into tickets to compensate for brief public messages. When escalating investigations, pass references and filtered facts through properly authorized channels.

Error paths in proxies, servlet containers, and fallback handlers must share the same policy. A safe controller mapper helps little if exceptions outside controllers trigger a default error page rendering stack traces and environment variables.

## 11. Managing the error contract as systems evolve

### 11.1. Restrictive defaults for new errors

When introducing a new domain exception, do not make its message public by default. Determine:

1. At which stage does it arise, and which facts have already been verified?
2. Does it disclose object existence, state, or values?
3. Which recipient groups are permitted to know each detail?
4. Was the effect prevented, committed, or left undetermined?
5. What are the public code, status, and next guidance?
6. Which internal reason and audit data must be kept?

Mappers should rely on a managed allowlist of mappings with a safe fallback for unknown cases. Never guess policy by searching for `permission`, `amount`, or `approval` inside exception messages.

### 11.2. Changes that must be reviewed together

Changing a message while keeping an overly specific code does not close the boundary. Switching 403 to 404 while still emitting a real ETag is also insufficient. When updating policy, inspect body, status, headers, caching, format, and result-readback paths together.

Clients may branch on codes to decide retries or open approval flows. Thus, renaming codes or merging reasons must be managed as contract changes. Do not patch a leak in a way that tricks clients into re-sending potentially duplicating requests.

More verbose policies should only activate under verified privileges and contexts. Production must never accept debug settings from requests. Admin tools genuinely needing richer data can use dedicated endpoints or channels with specialized read permissions rather than a toggle that sends raw exceptions to everyone.

### 11.3. When an error is found to be leaking data

Handle it in order:

- Pinpoint the exact leaking field or signal, not just the prose message.
- Fix the check ordering or mapping at the right boundary; remove dangerous default serializers.
- Audit response caches and idempotency stores that may retain old bodies.
- Inspect parallel channels such as batches, legacy API versions, WebSockets, and background notifications.
- If access secrets were returned, evaluate revoking or rotating them; merely stopping future leaks does not invalidate already copied secrets.
- Add test cases for the leaked signal while preserving diagnostics over protected internal channels.

Never put real leaked data into test suites or reproduction docs. Use recognizable synthetic data and authorized event references for investigation.

## 12. Testing disclosure boundaries and business behavior

### 12.1. Compare cases that must remain indistinguishable

For existence-concealment boundaries, prepare at least two test objects:

```text
A: ID guaranteed not to exist.
B: ID that exists but lies outside the actor's discovery scope.
```

Send identical requests and compare status, code, fields, headers, format, and cache behavior. If correlation references or timestamps legitimately vary, compare semantics after normalizing dynamic fields rather than demanding byte-for-byte equality.

Run variations with malformed syntax, valid syntax but invalid state, and all supported methods/formats. A boundary holding on “clean” payloads can still break via validation ordering on another error branch.

Check timing across repeated samples in a controlled environment while inspecting query/dependency paths. A single test run cannot disprove a timing channel; raw numbers also do not replace understanding why two code paths diverge.

### 12.2. Test case matrix

| Scenario | What to verify |
|---|---|
| Unauthenticated call to protected endpoint | Does not read or disclose object state to explain errors |
| Non-existent ID vs. out-of-scope ID | Identical public contract at the existence-concealment boundary |
| Two users in the same tenant with different object rights | Tenant match alone does not grant detail-reading permission |
| Actor knows object but cannot perform action | Error reflects action permission without leaking other state |
| Subject authorized to read approvals | Receives usable guidance without unnecessary internal data |
| Actor disallowed from viewing risk details | No scores, thresholds, rule expressions, or secret exceptions |
| Validation failure with token or account number in input | No `rejectedValue`, echoed input, or nested cause leaking the value |
| Evaluation dependency fails | Internally classified as error; never returns false claim object does not exist |
| Conditional update affects 0 rows | Does not guess an unproven specific cause |
| Known transaction rollback | No success recorded or returned; assertions stay scoped to the transaction |
| Commit succeeds, response serialization fails | Does not direct client to create a new request as if no effect occurred |
| External service timeout | Unknown-outcome semantics and proper check/retry path |
| Replay after actor loses permission | Does not replay privileged data from stale idempotency body |
| Same idempotency key, different payload | Does not return prior request's payload, creator, or facts |
| Client sends `debug=true` or spoofed role | Verbose details stay off; disclosure policy unchanged |
| Batch mixing out-of-scope IDs and non-existent IDs | Neither per-item errors nor counts distinguish the two groups |
| Request through proxy or non-controller handler | No default error page, stack trace, or internal headers |
| Switching language or response format | Same disclosure policy, not merely identical phrasing in one language |
| Cache holds authorized actor's response | Never served to another actor over the same URL |

Every error test must also inspect real side effects. A safe response paired with an unauthorized commit is still a failure. Conversely, a protected transaction paired with a leaking response also violates the defined boundary.

### 12.3. Preserving usability for authorized callers

Include positive error-path cases for valid subjects: they should still learn which fields to supply, which version to refresh, or which approval flow they are permitted to start. If every error collapses to `INTERNAL_ERROR`, the system may hide data yet cause client mishandling, extra retries, and support load.

Testing aims for the right detail, for the right caller, in the right context, with honest certainty about effects—not blindly stripping every field regardless of business semantics.

## 13. Design self-review

1. Who is allowed to know the object exists, who may perform the action, and who may see specific reasons?
2. Are all secret-data-dependent checks evaluated after the proper authorization boundary?
3. Do statuses, codes, headers, bodies, caches, and timing inadvertently distinguish what must stay hidden?
4. Can raw exceptions, `rejectedValue`, SQL, or request inputs leak through default serializers?
5. Does any response claim no effect when the system merely lacks confirmation?
6. Do retry instructions preserve idempotency semantics and current readback permissions?
7. Do batches, background notifications, and legacy API versions enforce the same policy as the primary path?
8. Does internal logging retain enough reasons and evidence for investigation without turning logs into a new data leak?

The error disclosure boundary holds when every response contains only assertions the system can prove and the recipient is permitted to know. That requires object-level authorization, proper check ordering, transactions, and idempotency—not merely tweaking the final prose right before sending a response.
