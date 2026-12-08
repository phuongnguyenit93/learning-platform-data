# Validation Error Semantics — Error Semantics in Business Data Validation

## 1. An Error Message Is Part of the Business Contract

When an API returns an error, the client needs to understand not only the wording but also the processing semantics: was the request accepted, must data be edited, can it be retried, and could retrying create duplicate side effects?

For example, the following three situations cannot be safely represented by the same `"Invalid data"` message:

- The record lacks a payment purpose and has not been submitted.
- The record was modified by someone else, and the request used a stale version.
- The payment command may already have been accepted, yet the response was lost.

If the client interprets the last situation as a data error, it might create a new request with a new key and trigger a second payout. If the server returns details too early, the error message might also disclose an invoice, recipient, or state of an object outside the caller's access rights.

**Validation error semantics** is defining precisely what an error means for inputs, access control, business state, processing outcomes, and recovery actions.

This lesson uses the payment-request submission workflow as an example, while also highlighting differences when asynchronous commands or external-system side effects are involved.

## 2. Do Not Collapse All Failures into Validation Errors

| Failure category | Primary question | Example | Common recovery path |
| --- | --- | --- | --- |
| Syntax or data type | Can the request be parsed per contract? | Malformed JSON, invalid ID format | Fix how the request is constructed |
| Authentication | Has a valid identity been established? | Invalid credentials | Re-authenticate via system mechanism |
| Authorization | May the principal act on or know details of this object? | Using a record ID from another tenant | Deny unauthorized access; never just edit fields and retry |
| Business validation | Does the candidate satisfy the rules? | Missing justification or ineligible evidence | Edit data or supply evidence |
| State or version conflict | Is the request based on a still-applicable state? | Draft was modified or record is closed | Re-read resource and decide again |
| Duplicate intent or key misuse | Retrying the same command or creating a different one? | Same key with changed content | Follow the idempotency contract |
| Transient failure of required source | Can eligibility even be evaluated? | Verification source unavailable | Wait or retry per policy |
| Indeterminate processing outcome | Can the server confirm the command was not accepted? | Disconnect near commit or provider timeout | Query status or retry exact command; never create a new effect |

Categorization exists to guide proper actions and preserve invariants—not to assign a fixed HTTP code to every similarly named situation.

An inability to evaluate policy due to a missing source does not mean the input is wrong. A timeout after sending an external request does not prove the business operation failed.

## 3. Identify Which Action and Which Candidate the Error Belongs To

Validation must bind to a specific business intent:

```text
validate(candidate, action, policy_revision, trusted_context)
```

A draft may be saved while incomplete, yet must not be submitted for approval. A submitted record must not have critical fields edited via the draft-saving endpoint.

Examples:

| Action | Situation | Appropriate semantics |
| --- | --- | --- |
| Save draft | Purpose is still blank and policy permits gradual drafting | Not necessarily an error |
| Submit for approval | Purpose is required yet blank | Submission-condition error |
| Submit for approval | Record is no longer in `DRAFT` | Action conflict with current state |
| Approve | Evidence belongs to an older content version | Insufficient evidence for the content under approval |
| Accept for execution | Approval expired at the gate | No longer eligible to grant new execution authority |

Do not use a single `valid=false` flag without knowing which step it refers to. Also never report errors against an old data copy while persisting a different candidate.

### 3.1. Boundary Between Business Conditions and Technical Failures

"Missing required evidence" differs from "cannot reach the evidence store." The first guides the user to upload evidence. The second must never push the user to upload more files or alter content to bypass a system outage.

## 4. What Components Make Up an Error Contract?

An illustrative structure:

```json
{
  "code": "PAYMENT_SUBMISSION_INVALID",
  "message": "Cannot submit yet. Please review the highlighted fields.",
  "operationOutcome": "NOT_ACCEPTED",
  "recovery": {
    "action": "EDIT_INPUT"
  },
  "violations": [
    {
      "code": "REQUIRED_FOR_SUBMISSION",
      "field": "purpose"
    },
    {
      "code": "USABLE_EVIDENCE_REQUIRED",
      "field": "evidenceReferences"
    }
  ],
  "correlationId": "req-c7c2f04b"
}
```

This is the application contract chosen for the lesson, not a mandatory set of fields for every API.

| Component | Meaning |
| --- | --- |
| `code` | Stable action-level failure category code |
| `message` | User-appropriate explanation; may be localized |
| `operationOutcome` | What the server knows about acceptance of the corresponding intent |
| `recovery.action` | Structured recovery guidance, not a new grant of authority |
| `violations` | Field or rule errors permitted for disclosure |
| `correlationId` | Links the call to server-side investigative data |

Never force the client to parse the `message` string to decide whether to retry or keep the same key. Translated strings may change without altering processing semantics.

### 4.1. Error Codes Differ from Exception Names

Names such as `NullPointerException`, driver error codes, or internal constraint names should never automatically become the public contract.

The server must map known situations to stable business codes. A programming bug must not be relabeled as a user error solely to avoid returning a system error.

### 4.2. Message Parameters Require an Allowlist

Valid limits such as maximum item counts may be returned if the caller is authorized to know them. Never automatically attach full rejected values, account numbers, tokens, or referenced-object data.

Parameters need types, size caps, and display rules. Never pass `exception.getMessage()` or entire entities straight into responses.

## 5. Processing Outcomes Must Be Expressed Separately

A useful model includes:

| `operationOutcome` | Guarantee required |
| --- | --- |
| `NOT_ACCEPTED` | The intent being answered has not been accepted under the action's contract |
| `ACCEPTED` | A command or mutation has been durably accepted; downstream work may still be pending |
| `UNKNOWN` | The server lacks sufficient evidence to conclude acceptance or related effects |

Return `NOT_ACCEPTED` only when the system truly has grounds for that assertion. Never infer from a `500`, timeout, or disconnect that all changes definitely rolled back.

### 5.1. Validation Before Persisting Data

If the action has created no command, written no effects, and validation rejected the candidate before the write step, the server can usually conclude the intent was not accepted.

If data was already written before an error occurred, know under what guarantees the transaction rolled back. If commit status is unclear or effects escaped the transaction, the response must never claim an outcome the system does not know.

### 5.2. Acceptance Does Not Mean Completion

An asynchronous request may return `202 Accepted` with an operation ID or status URL. That does not mean funds moved or every step succeeded.

If final business validation is performed by a worker, the API must make clear it only accepted the work rather than concluding all downstream conditions pass. Later failures must appear in the operation outcome under the defined state model.

### 5.3. Avoid Misinterpreting Key-Reuse Errors

When the same key is sent with different content, rejecting the new content does not prove the original command was not accepted. The client must inspect the original command if needed, rather than reading an error code and assuming it is safe to create a new side effect.

The scope of every outcome statement must be explicit: which intent, which key, and which command is being discussed.

## 6. HTTP Status Codes and Business Codes Support Each Other

A consistent mapping for the example:

| Situation | Illustrative HTTP | Illustrative business code |
| --- | --- | --- |
| Unreadable JSON or wrong data types | `400` | `INPUT_MALFORMED` |
| Request exceeds size limit | `413` | `REQUEST_TOO_LARGE` |
| Invalid identity | `401` | `AUTHENTICATION_REQUIRED` |
| No permission for action on a discoverable object | `403` | `ACTION_NOT_ALLOWED` |
| Object absent from allowed lookup scope | `404` | `RESOURCE_NOT_FOUND` |
| Readable candidate fails submission rules | `422` | `PAYMENT_SUBMISSION_INVALID` |
| Version or state no longer eligible | `409` | `RESOURCE_VERSION_CONFLICT` or `STATE_CONFLICT` |
| Same key with different intent | `409` | `IDEMPOTENCY_KEY_REUSED` |
| Required source temporarily unavailable | `503` | `VALIDATION_DEPENDENCY_UNAVAILABLE` |
| Unexpected failure | `500` | `PROCESSING_FAILED` |

Systems may split some input errors differently, provided it is consistent and documented. Never cram every error into `400`, and never return `200` with `success=false` expecting intermediaries to understand the same semantics.

An HTTP status code alone does not reveal whether a command committed. A `500` can occur before or after the durable acceptance point. Recovery guidance must also rely on the operation and idempotency contracts.

### 6.1. `403` vs. `404` Is a Disclosure Decision

You can return not-found for both non-existent objects and out-of-scope objects if policy aims to restrict existence confirmation.

Do not merely swap the status code while still returning `currentState`, `owner`, or `"invoice belongs to tenant B"`. Structure, fields, and error details must follow the same disclosure policy.

## 7. Field Errors, Cross-Field Errors, and Action-Level Errors

### 7.1. Single-Field Errors

For example, `purpose` is required or `quantity` must be positive. Field paths must be stable per the API contract rather than Java property names or database columns leaking outward.

```json
{
  "code": "REQUIRED_FOR_SUBMISSION",
  "field": "purpose"
}
```

### 7.2. Cross-Field Relationship Errors

For instance, a request type requires exactly one of two supporting sources, or end date must follow start date. Never arbitrarily pin the error on one field and mislead the user into fixing the wrong place.

```json
{
  "code": "EXACTLY_ONE_SOURCE_REQUIRED",
  "relatedFields": ["invoiceId", "advanceRequestId"]
}
```

Related fields and error codes must be determined by server-side rules from an allowlist. Never construct internal response paths from an arbitrary client-supplied string.

### 7.3. Errors with No Editable Field

A closed record or stale version does not necessarily have an editable field that resolves the problem. Return an action-level error with guidance to reload the resource or follow the next workflow step.

Do not mark the amount field as invalid when the real issue is revoked permissions or an unreachable verification service.

### 7.4. Errors Inside Lists

A path like `items[2].quantity` is meaningful only if it refers to the exact order of the evaluated candidate. For reorderable lists, an optional stable `clientItemId`—validated for length and uniqueness—can be used.

`clientItemId` helps correlate lines, not prove ownership. Object IDs and tenants must still be verified separately by the server.

## 8. Validation Order Directly Affects Security

An appropriate flow for submission can be:

```text
Request limits and safe parsing
  → authentication
  → resolve tenant and object-level permissions
  → check already-accepted idempotency
  → check version and state for new submission
  → build candidate from permitted sources
  → evaluate business rules
  → accept mutation, write audit and outbox
```

Some syntactic checks or size bounds must run before full context exists. That never authorizes reading unauthorized objects just to craft detailed business errors.

### 8.1. Do Not Turn Validation into an Object-Enumeration Tool

Dangerous example:

```text
Caller lacks permission on invoice X.
Server responds: X exists, is verified, missing approval from manager Y.
```

That information can be sensitive even if the server created no transaction. Check scope before building or disclosing errors that depend on protected data.

### 8.2. Do Not Blindly Aggregate Errors Across Every Layer

Multiple field errors can be aggregated once the caller is confirmed authorized to view candidate contents. Never bundle authorization errors, out-of-scope reference details, and internal content into one response "for frontend convenience."

A generic message may be the right choice for an unusable reference error, while the audit log keeps detailed reason codes under investigative access controls.

### 8.3. Do Not Promise Perfect Concealment Solely by Changing Text

Consistent messages, statuses, and response bodies reduce leakage. Processing timing, cache paths, or result counts can still create differences. Test those channels per your threat model rather than claiming identical error strings eliminate all inference.

## 9. Point-in-Time and Version Semantics of Errors

Validation reflects the candidate and policy at a specific evaluation instant, not a permanent verdict.

For example:

- Evidence failing today may be accepted after verification completes.
- Limits can change before the next submission attempt.
- A draft may be edited by someone else immediately after the API returns an error.
- A new policy may require additional information.

The client must tie errors to the submitted form version. Never keep an error stuck on a field the user already fixed or treat it as a verdict on a new candidate.

### 9.1. A Preview Is Not Execution Authority

A pre-check endpoint can help surface errors early. When accepting the actual action, the server still validates current data or verifies a permitted snapshot.

A `"validation passed"` response must never become a bearer token for arbitrary future content. If a permit is issued, it must strictly bind action, object, version, content, expiration, and obligations via its own mechanism.

### 9.2. Version Errors Should Not Be Silently Auto-Fixed

When an expected version is stale, never fetch the new version and re-execute without checking whether the user is confirming the exact content. Especially for prices, amounts, recipients, and approval conditions, reloading may present a different intent requiring explicit re-confirmation.

## 10. Transactions: Reporting an Error Must Align with Data State

### 10.1. An Error Response Does Not Automatically Roll Back Data

Error-prone example:

```java
@Transactional
public SubmitResult submit(Command command) {
    repository.changeSomething(command);
    try {
        validator.requireBusinessRules(command);
    } catch (BusinessValidationException ex) {
        return SubmitResult.invalid(ex.publicViolations());
    }
    return SubmitResult.accepted();
}
```

If the exception is caught and the method returns normally, the transaction can commit earlier changes. Certain database errors mark rollback-only, yet you must never rely on that side effect to rescue a design that catches and swallows business exceptions.

Validate candidates before creating side effects whenever possible. For operations that must write first to detect contention, exceptions and transaction settings must guarantee rollback of all unaccepted mutations.

### 10.2. Never Call External Systems and Report Validation Failure as If Nothing Happened

Once a transfer command or external side effect is dispatched, rolling back the local database does not undo that effect. A subsequent error cannot simply be described as `NOT_ACCEPTED` without appropriate proof.

Use durable commands, outbox, idempotency, and reconciliation along business boundaries. Required data validation should finish before accepting side effects, while failures during command execution must follow that command's state machine.

### 10.3. Never Emit Success Events Before Commit

A failed submission must never leave behind an external notification or audit asserting submission succeeded while the transaction rolled back.

Mandatory success logs and outbox records should sit inside the same transaction as local changes. Failed attempts need their own event types and write paths if tracking is required.

## 11. Java Example: Separating Domain Errors from HTTP Representation

### 11.1. Exceptions Carry Only Controlled Public Data

```java
public record PublicViolation(
        String code,
        String field,
        List<String> relatedFields) {
}

public final class SubmissionValidationException extends RuntimeException {
    private final List<PublicViolation> violations;

    public SubmissionValidationException(
            List<PublicViolation> safeViolations) {
        super("Submission requirements were not met");
        this.violations = List.copyOf(safeViolations);
    }

    public List<PublicViolation> violations() {
        return violations;
    }
}
```

Codes and fields inside `PublicViolation` must originate from controlled rules, never raw data or arbitrary caller-supplied paths. In production code, enums or value types can reduce misconfiguration and constrain what gets serialized.

This example assumes `relatedFields` is created immutable and valid by the mapper. `List.copyOf()` on the exception does not automatically make nested objects immutable or safe.

### 11.2. Service Preserving Business Semantics

```java
@Transactional(rollbackFor = Exception.class)
public SubmissionReceipt submit(
        VerifiedActor actor,
        SubmitCommand command) {

    PaymentRequest request = requests.lockForUpdate(
            actor.tenantId(), command.requestId())
        .orElseThrow(ResourceNotFoundException::new);

    authorization.requireSubmissionAccess(actor, request);

    var previous = idempotency.findAccepted(actor, command, request);
    if (previous.isPresent()) {
        previous.get().requireSameFingerprint(command);
        return previous.get().receipt();
    }

    request.requireDraftAtVersion(command.expectedVersion());

    SubmissionCandidate candidate = candidates.fromTrustedSources(
            actor, request, command);
    ValidationResult validation = rules.validateForSubmission(candidate);

    if (!validation.isValid()) {
        throw new SubmissionValidationException(
                publicViolations.allowedFor(actor, request, validation));
    }

    // Only from here do we persist business changes of the command.
    SubmissionReceipt receipt = requests.submit(candidate);
    audits.appendSubmitted(actor, candidate, receipt);
    outbox.appendSubmitted(candidate, receipt);
    idempotency.recordAccepted(actor, command, receipt);
    return receipt;
}
```

Repositories and helpers are components to implement, not a complete application. The example assumes the actor is authenticated, the command passed syntactic validation, needed data is protected under proper transaction protocols, and no external effect calls occur inside the transaction.

The service must be invoked through active transaction management. With standard proxy-based Spring transactions, self-invocation within the same instance does not start a new transaction boundary.

Validation exceptions in this pattern occur before the command creates business mutations. Other failures occurring after writes begin require dedicated rollback and mapping, rather than labeling everything pre-acceptance validation.

### 11.3. HTTP Layer Mapping Known Errors

```java
@RestControllerAdvice(assignableTypes = PaymentSubmissionController.class)
public class SubmissionErrorHandler {
    private final CorrelationIds correlationIds;

    public SubmissionErrorHandler(CorrelationIds correlationIds) {
        this.correlationIds = correlationIds;
    }

    @ExceptionHandler(SubmissionValidationException.class)
    public ResponseEntity<ApiError> invalidSubmission(
            SubmissionValidationException ex) {

        ApiError error = new ApiError(
                "PAYMENT_SUBMISSION_INVALID",
                "Cannot submit yet. Please check the request details.",
                OperationOutcome.NOT_ACCEPTED,
                RecoveryAction.EDIT_INPUT,
                ex.violations(),
                correlationIds.current());

        return ResponseEntity.unprocessableEntity().body(error);
    }

    @ExceptionHandler(StaleResourceVersionException.class)
    public ResponseEntity<ApiError> staleVersion(
            StaleResourceVersionException ex) {

        ApiError error = new ApiError(
                "RESOURCE_VERSION_CONFLICT",
                "The record has changed. Please reload before submitting.",
                OperationOutcome.NOT_ACCEPTED,
                RecoveryAction.REFRESH_RESOURCE,
                List.of(),
                correlationIds.current());

        return ResponseEntity.status(HttpStatus.CONFLICT).body(error);
    }
}
```

`ApiError`, enums, and controller are illustrative types to define; serialized structure must align with the chosen API contract. Framework authentication and authorization errors must be handled along appropriate paths rather than assuming they flow through this handler.

`NOT_ACCEPTED` in both handlers relies on the contract that the respective exceptions occur before the current command accepts mutations and are disclosed only after proper permission checks. Never reuse them for indeterminate commit errors or external system timeouts.

Unexpected errors need a separate handler with minimal public information. When the processing outcome cannot be determined, recovery guidance must reflect uncertainty rather than claiming rollback occurred.

## 12. Controlled Mapping of Database Errors

Some constraints can only be decided with certainty in the database under concurrency, such as a business source already claimed by another request.

You may map a known constraint to a stable business error if:

- The exact constraint and protected scenario are identified.
- The transaction is properly handled after failure.
- The caller is permitted to know the disclosed information.
- The error code does not expose entities, SQL statements, or another party's data.

For instance, return `SOURCE_ALREADY_IN_USE` for a source the caller is authorized to manage, rather than leaking the ID and owner of the record currently using it.

Never convert every integrity error into `"invalid invoiceId"`. A foreign-key error can reflect changing reference data, a cross-tenant write bug, or a programming error. Equating them obscures investigation signals and misleads users into editing the wrong input.

Never send raw driver messages, stack traces, or internal table names to clients.

## 13. Retries, Idempotency, and Indeterminate Errors

### 13.1. Editing Input Differs from Retrying the Same Command

| Situation | Recovery intent |
| --- | --- |
| Validation failed and definitely not accepted | Edit data; form new intent and key per API contract |
| Stale version | Re-read, review changes, and re-confirm intent if needed |
| Same key and same already-accepted content | Read back receipt or status of old command |
| Same key with different content | Do not reinterpret old key; inspect original command and follow contract for new intent |
| Timeout or indeterminate outcome | Look up or retry exact command with same key per supported mechanism |
| Command currently processing | Track operation; never create an equivalent command with a new key |

Do not let clients swap keys automatically on every generic error. That can turn a retry into a duplicate effect.

### 13.2. A `retryable` Flag Is Usually Insufficient

`retryable=true` does not specify whether to retry the same content or edited content, same key or new key, immediately or after reading state.

Provide structured recovery guidance or sufficiently clear documentation. For example, `RETRY_SAME_COMMAND` differs from `REFRESH_RESOURCE`, and both differ from `CHECK_OPERATION_STATUS`.

Even for transient errors, retries need bounds, appropriate backoff, and preserved effect identifiers. For deterministic business errors like missing fields, retrying unchanged data rarely helps.

### 13.3. Access Control Still Applies When Reading Old Results

Knowing an idempotency key or operation ID does not replace read permissions. If access has been revoked, returning receipts or statuses must still obey the current policy of that read endpoint.

Conversely, permission to read an outcome does not automatically grant permission to trigger a new action. Distinguish these two decisions in both services and client contracts.

## 14. Error Aggregation, Ordering, and Resource Limits

### 14.1. Aggregate Errors After Appropriate Guardrails

For a candidate the caller is authorized to view, collecting multiple field errors lets the user fix everything in one pass. Still, do not keep running expensive or unevaluatable checks when foundational data is missing.

For example, without a usable invoice, rules based on the invoice amount cannot be accurately evaluated. Return the foundational source error rather than fabricating `"no high-value evidence needed"`.

### 14.2. Bound Error Response Sizes

A huge array can produce tens of thousands of errors. Limit request size, element count, evaluation cost, and returned violations.

If errors are truncated, include a flag such as `violationsTruncated=true`. That indicates the displayed list is incomplete—never implying unlisted fields are guaranteed valid.

Once input is known to fail, skip unnecessary checks by design. Yet the acceptance path must still satisfy every mandatory condition; never turn evaluation limits into acceptance from partial checks.

### 14.3. Ordering and Deduplication

Sort errors by published field order or priority so output is deterministic. Do not let ordering depend arbitrarily on hash maps or queries, making UI behavior and tests confusing.

Deduplicate by code, field, and relevant related object. Never merge two distinct errors merely because their localized messages happen to sound alike.

## 15. Batches and Partial Results

A batch requires an explicit contract:

| Mode | Meaning |
| --- | --- |
| All-or-nothing | One mandatory failure prevents the batch from creating effects excluded by the atomic contract |
| Partial acceptance | Each item has its own accepted, rejected, or indeterminate outcome |
| Asynchronous acceptance | API accepts batch; final per-item results are queried on the corresponding operation |

For example, partial results can use an envelope:

```json
{
  "batchId": "batch-123",
  "mode": "PARTIAL",
  "results": [
    {
      "clientItemId": "row-1",
      "operationOutcome": "ACCEPTED",
      "operationId": "op-456"
    },
    {
      "clientItemId": "row-2",
      "operationOutcome": "NOT_ACCEPTED",
      "error": {
        "code": "PAYMENT_SUBMISSION_INVALID",
        "violations": [
          {"code": "REQUIRED_FOR_SUBMISSION", "field": "purpose"}
        ]
      }
    }
  ]
}
```

Clients must never retry the entire batch with new keys just because one item failed. Identifiers and idempotency must align with the design's unit of effect.

When shared limits exist, each item being individually valid does not prove the whole set can be accepted. Preserve global invariants across competing items.

If processing stops before later items, distinguish unprocessed items from validation-rejected items. Never fabricate validation failures for data the server never evaluated.

## 16. Localization, Auditing, and Operations

### 16.1. Messages Serve Users; Codes Serve Contracts

Wording in Vietnamese or other languages may evolve while keeping codes and recovery actions stable. Clients must never drive logic by substring-matching `"missing"`, `"already exists"`, or `"try again"`.

When renaming fields in the API, maintain a compatibility strategy for error paths. Never let an internal entity refactor silently alter public error contracts.

### 16.2. Audits Need More Than Public Responses

Access-controlled internal logs can record the action, actor, tenant, object ID, version, policy revision, evaluated rules, operation outcome, and correlation ID.

Do not dump full request bodies, tokens, or sensitive documents for debugging convenience. Correlation IDs should be system-managed per policy rather than letting an arbitrary client string break log structure or spoof another request's identity.

### 16.3. Distinguish User Errors from System Signals

| Signal | What to investigate |
| --- | --- |
| Surge of required-field errors on one client version | UI or client may be unaware of a new policy |
| Surge of cross-tenant references | Potential object probing or scoping bug |
| Increase in version errors | Contention, stale data, or unsuitable update patterns |
| Repeated keys with different fingerprints | Client misusing keys or altering intent outside contract |
| Spike in validation-source unavailability | Must not be masked as invalid input |
| Rise in `UNKNOWN` around commits or providers | Check query, retry, and reconciliation capabilities |
| Error responses paired with emitted success events | Possible transaction boundary bug or pre-commit event emission |

When alerting, retain enough context to separate client bugs, policy rollouts, and abuse; never classify every validation failure as an attack.

## 17. Testing Error Semantics as Part of Security

### 17.1. Contract Testing

| Scenario | Result to prove |
| --- | --- |
| Malformed JSON or wrong types | Stable syntax code; never enters business logic |
| Missing required field at submission | Action-appropriate field error and grounded `NOT_ACCEPTED` |
| Draft permitted to omit fields | Not falsely rejected by applying submission validator |
| Single-field, cross-field, and action errors | Paths and error levels point accurately to what needs handling |
| Changing message language | Codes, outcome, and recovery semantics remain unchanged |
| Excessive violations | Response bounded per contract; never grants acceptance from partial checks |
| Sensitive rejected values | Never reflected into responses or logs outside policy |

### 17.2. Testing Non-Disclosure Beyond Permissions

Compare responses for a non-existent ID and an out-of-scope ID under the system's disclosure policy. Inspect body, code, metadata, and object-dependent details.

An unauthorized caller must never learn via validation whether an invoice is verified, the owner's name, the amount, or which approver is missing. At the same time, authorized callers still need actionable repair guidance within permitted bounds.

Test batch, search, import, and preview endpoints—not only the primary submission API.

### 17.3. Testing Transactions and Indeterminate Outcomes

Inject controlled faults at key points:

```text
A. Validation rejects before write step.
   Result: no mutations, commands, or new success events.

B. After mutating state but before mandatory audit or outbox.
   Result: transaction rolls back all mandatory local changes;
   response never relies on an uncommitted success record.

C. Commit succeeds but response is lost.
   Result: retry with same key finds old command; creates no new effect.

D. Dispatched to provider with unknown outcome.
   Result: never reports invalid input or guides creating a new command;
   follows lookup or reconciliation by effect identifier.
```

If commit status is indeterminate, tests must verify the contract does not assert an ungrounded `NOT_ACCEPTED`. Mocking repositories cannot prove real rollback behavior or connection failures near actual commits.

### 17.4. Testing Retries, Versions, and Batches

1. Same key and accepted content returns the receipt without re-running creation effects.
2. Same key with different content returns a conflict without erasing traces of the original command.
3. Version errors require reloading, never silently swapping `expectedVersion` and executing.
4. Editing input after a confirmed non-accepted failure obeys the API's key contract.
5. Partial batches do not cause succeeded items to re-execute when another item fails.
6. Unevaluated items are never recorded as failed validation.
7. When receipt read permission is revoked, knowing the key never becomes an unauthorized data-access path.
8. Parsers, validators, and mappers never leak stack traces, SQL, or internal entities.

### 17.5. Key Assertions

Do not assert only HTTP `422` or message text. Verify error codes, field paths, operation outcome, recovery action, disclosure bounds, and post-request persisted state.

For multilingual content, prioritize asserting structured codes and parameters for client logic. Display-text tests serve a separate purpose and should not be the sole foundation of the API contract.

## 18. Design Mistakes to Avoid and Exercise

| Practice | Why it causes business bugs | Alternative approach |
| --- | --- | --- |
| Every failure is `"invalid input"` | Clients fix the wrong thing or recreate effects | Categorize by input, authorization, state, and processing outcome |
| Returning an error means nothing happened | Commit or external effect may already have occurred | Grounded outcomes and status-lookup mechanisms |
| Retrying with a new key after every error | Can duplicate an already-accepted command | Retry same intent with same key when outcome is unclear |
| Assuming error response rolls back automatically | Method returning normally can still commit | Explicit exception and transaction boundaries |
| Exposing raw exceptions | Leaks schema, data, or secrets | Stable public codes and access-controlled internal details |
| Aggregating errors before object authorization | Creates a data-enumeration oracle | Disclose errors only within caller's permitted scope |
| String messages driving retry logic | Localization or rewording breaks logic | Structured code, outcome, and recovery |
| Treating preview as execution authority | Candidate or policy may have changed | Re-validate at the gate or strictly bound permits |
| Treating every SQL constraint as a single-field error | Masks system bugs and risks data leaks | Map known constraints accurately |
| One batch failure triggers retrying all items | Re-executes already-accepted items | Per-effect-unit outcomes and idempotency |

Design the error contract for the payment-request submission action covering: missing purpose, unusable invoice, unverified evidence, stale version, reused key, failing policy source, and indeterminate commit outcome.

For each case, determine:

1. Which details is the caller permitted to know?
2. Which error code, field path, and HTTP status are chosen?
3. Which outcome can the server assert and based on what evidence?
4. Must the client edit data, reload the resource, retry the same command, or query status?
5. What state do the transaction and audit leave behind?
6. What tests prove the response neither triggers duplicate effects nor leaks out-of-scope objects?

A sound error contract helps users fix the right problem, helps clients recover the right intent, and preserves truth about access permissions and business processing state.
