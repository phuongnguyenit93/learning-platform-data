# Safe binding failure handling

Binding is the process of converting input data into values or objects used by the application. Failures can occur when a field has the wrong type, lacks required facts, has an invalid structure, or falls outside the contract.

In the context of mass assignment, the danger is not merely returning the wrong error code. A binder may have already assigned several attributes before encountering an error. If the target object is a managed entity, a collection with persistence relationships, or a principal used for authorization, partial changes can affect business logic even when the response reports failure.

This lesson belongs to the **Mass Assignment** chapter in business logic security. The focus is ensuring failed binding never produces an accepted command, never persists partial data, and never breaks permission, state, pricing, or idempotency boundaries.

## 1. Distinguish binding errors from other error types

| Error category | Example | Meaning |
|---|---|---|
| Read or parse | Truncated body, invalid syntax | No trustworthy input structure to interpret yet |
| Contract structure | Unknown field, duplicate key, object instead of list | Does not match the shape permitted by the operation |
| Binding or type conversion | expectedVersion is a string unconvertible to accepted type | Fails to construct complete values per contract |
| Value validation | quantity equals 0 when positive number required | Interpreted successfully, yet value is invalid |
| Permission or reference | productId belongs to another tenant | Structurally valid input does not prove right to use |
| Business guard | Order already approved so draft cannot be edited | State or invariants disallow it |
| Storage, concurrency | Version changed, write error, or uncertain commit | Execution outcome requires transaction and contract handling |
| Programming or config bug | Mapper uses wrong internal type | Should not automatically be blamed as a user error |

An application may group certain errors in its API. Internally, however, it must preserve sufficient classification so it never continues processing incomplete input or masks system errors as default data.

### 1.1. Draft order edit command example

Allowed contract:

```json
{
  "expectedVersion": 17,
  "purpose": "Equipment for deployment team",
  "lines": [
    { "productId": "PRD-10", "quantity": 2 }
  ]
}
```

The following request may bind only partially:

```json
{
  "expectedVersion": "not-a-version",
  "purpose": "Modified content",
  "lines": [
    { "productId": "PRD-10", "quantity": "many" }
  ],
  "status": "APPROVED"
}
```

The application must block command execution. Never use the bound purpose, replace version with 0, drop the bad line, and still save the remainder.

Status does not belong to the content-editing command; it must never be bound into the domain even if the binder eventually returns an error list.

### 1.2. Having errors does not guarantee the object stayed untouched

A binder may process sequentially or collect multiple errors while still assigning readable fields.

Do not infer:

```text
BindingResult has errors
    → all objects remain unchanged
```

You need to know what the binder touched, what setters do, and whether the object sits in a persistence context. A better approach is designing binding to affect only isolated input data.

## 2. Failure contract: without a complete command, do not execute

For a single business command, the illustrative policy is:

```text
Any parse, structural, binding, or mandatory validation error
    → do not invoke business mutation flow
    → do not produce a success outcome
    → return safe error per contract
```

Invariants to preserve:

1. A failed-binding object must not be used as a complete command.
2. No successfully bound field is saved as an out-of-contract partial success.
3. Tenant, identity, roles, and permissions are not overwritten by binding.
4. Owner, state, price, and server-managed fields are never accepted through broad binding.
5. No success events or external side effects are emitted before knowing the command is valid and accepted.
6. Save or commit failures are not masked as a successful binding.
7. Retries must start from appropriate fresh data and context, never reusing a dirtied object.
8. Rejection traces are distinguished from successful business audits.

### 2.1. Do not "rescue" commands with dangerous defaults

| Fallback approach | Risk |
|---|---|
| Invalid version falls back to 0 or latest version | Loses stale-data protection condition |
| Invalid amount falls back to 0 | Can create free transactions or violate limits |
| Invalid role falls back to special role to continue | Turns input error into privilege escalation |
| Unbindable owner keeps value from another body field | Loses authoritative source or targets wrong object |
| Invalid list falls back to empty list | Can wipe all relationships or skip required steps |
| Drop each invalid field and update remaining fields | Executes a different intent from the original request |

Valid default values must be defined by the contract for appropriate cases, typically an allowed omitted option. They are not automatically a way to handle any submitted value that fails interpretation.

### 2.2. Validation does not undo binding

Value checks running after binding can detect errors, yet do not automatically restore entities, collections, or services already touched by setters and converters.

Similarly, an annotation or an error list does not guarantee the controller will halt. The call path needs explicit blocking gates verified along the real request ingestion path.

## 3. Isolate input objects from domain and principal

A pipeline should separate stages:

```text
Raw input
    → bounded parsed structure
    → completely bound input
    → value-validated command
    → authorized and business-checked change
    → persisted and committed data
```

Failure at one stage must not produce fake values as though it had passed that stage.

### 3.1. Bind into per-intent dedicated DTOs

For example, the draft-edit command contains only:

```text
expectedVersion
purpose
lines[].productId
lines[].quantity
```

Never bind into an entity containing owner, tenant, status, approvedBy, or security assignments. Never bind into a principal and then use those newly received attributes for authorization checks.

DTOs must also not hold mutable references to loaded entities. A new DTO holding an entity's collection can still mutate the domain during binding.

### 3.2. Full structural checks

Schemas must specify root, nested objects, element types, accepted fields, required flags, nullability, and bounds.

Duplicate names or conflicting aliases must be detected before parsers or mappers drop information. Never let the validation layer see one value while the persistence layer uses another.

Out-of-contract fields must be handled explicitly. In this lesson's strict model, they fail the command before business side effects.

### 3.3. Converters must have no business side effects

Converters should interpret into IDs or appropriate values, never automatically:

- Save or update an entity.
- Change owner, grant roles, or transition state.
- Send emails, emit messages, or call payment services.
- Increment business usage counters as if an attempt was accepted.
- Load a global object and attach it to the graph while bypassing tenant scope.

Reference lookups or authorization checks belong in flows with the right context. Never turn reading a string into a domain-mutating action before the entire command is checked.

A value object constructor may validate local values. It should not launch workflows or emit success events merely because the parser is attempting to construct an input candidate.

## 4. Java example: binding results never hold partial values

The snippets below illustrate the contract in Java. Reader, schema, and path types are abstract ports, not configurations of a specific library.

An outcome can have only two valid forms:

```text
success: complete input present, zero binding errors

failure: errors present, no input available for caller to continue with
```

### 4.1. Result type preventing use of broken objects

```java
record FieldIssue(String code, InputPath path) {}

record BindingOutcome<T>(
        Optional<T> value,
        List<FieldIssue> issues) {

    BindingOutcome {
        Objects.requireNonNull(value);
        issues = List.copyOf(issues);

        if (value.isPresent() && !issues.isEmpty()) {
            throw new IllegalArgumentException(
                    "VALUE_AND_BINDING_ERRORS_CANNOT_COEXIST");
        }

        if (value.isEmpty() && issues.isEmpty()) {
            throw new IllegalArgumentException(
                    "BINDING_OUTCOME_MUST_HAVE_VALUE_OR_ERRORS");
        }
    }

    static <T> BindingOutcome<T> complete(T value) {
        return new BindingOutcome<>(
                Optional.of(value), List.of());
    }

    static <T> BindingOutcome<T> failed(List<FieldIssue> issues) {
        return new BindingOutcome<>(
                Optional.empty(), issues);
    }

    T requireComplete() {
        if (!issues.isEmpty()) {
            throw new InvalidCommandInput(issues);
        }
        return value.orElseThrow();
    }
}
```

Type names do not guarantee valid data by themselves. The binder must genuinely create the value only after completing all checks within its responsibility.

Constructor errors from misusing the outcome contract are programming bugs and should not be turned into client invalid-field errors by a broad catch block.

### 4.2. Binder creates only fresh data, never touches domain

```java
record LineInput(String productId, int quantity) {}

record UpdateDraftInput(
        long expectedVersion,
        String purpose,
        List<LineInput> lines) {}

BindingOutcome<UpdateDraftInput> bindUpdateDraft(byte[] rawBody) {
    RawJsonObject root = bodyReader.readStrictObject(
            rawBody, requestLimits);

    List<FieldIssue> issues = new ArrayList<>();

    draftSchema.collectStructuralIssues(root, issues);

    Long expectedVersion = fieldReaders.requiredLong(
            root, "expectedVersion", issues);

    String purpose = fieldReaders.requiredText(
            root, "purpose", issues);

    List<LineInput> lines = lineReader.readRequiredLines(
            root, "lines", issues);

    if (!issues.isEmpty()) {
        return BindingOutcome.failed(issues);
    }

    UpdateDraftInput input = new UpdateDraftInput(
            expectedVersion,
            purpose,
            List.copyOf(lines));

    return BindingOutcome.complete(input);
}
```

Helper contracts:

- Readers enforce bounds and preserve facts needed by the schema to detect duplicate names.
- The schema validates all accepted fields at root and nested objects, along with required structures.
- Missing or mistyped required fields must record an issue or stop with a classified input error; never return a default value alongside a success outcome.
- When zero issues remain, all required values are complete and validly typed to construct the input.
- The line reader may use local variables while reading, yet must never return a "valid-lines-only" list as though the entire command were complete.
- No helper holds references to entities, principals, or collections shared with the domain.
- Unrecoverable parse errors must terminate reading safely; never guess remaining content.

Success here means only complete binding per schema and types. Value validation, permissions, references, and business invariants still require subsequent steps.

### 4.3. Adapter halts before handler

```java
ApiResponse updateDraft(
        String requestIdFromPath,
        byte[] rawBody,
        VerifiedRequest verifiedRequest) {

    BindingOutcome<UpdateDraftInput> outcome =
            inputBinder.bindUpdateDraft(rawBody);

    UpdateDraftInput input = outcome.requireComplete();

    ValidatedUpdateDraft command = commandFactory.validateAndCreate(
            requestIdFromPath, input);

    DraftUpdated result = draftHandler.handle(
            verifiedRequest, command);

    return presenter.updated(result);
}
```

Exception adapters can translate `InvalidCommandInput` or classified parse errors into appropriate responses. They never invoke the handler on the error branch.

`requestIdFromPath` is taken per the path contract, while `verifiedRequest` is constructed from an authoritative authentication flow. The body is never bound into those two facts.

All paths calling the handler must be controlled. If another controller still passes a broken DTO, having `ValidatedUpdateDraft` in one place is insufficient.

## 5. Transactions and managed entities

### 5.1. Why can a normal error return still persist?

Common pseudocode pitfall:

```java
return transactions.required(() -> {
    PurchaseRequest managed = requests.findForUpdate(id);

    BindReport report = unsafeBinder.bindInto(rawBody, managed);

    if (report.hasErrors()) {
        return errorResponse(report);
    }

    return successResponse();
});
```

If the object sits inside a dirty-tracking persistence context, attributes modified by the binder can be flushed when the transaction commits.

Returning an error response is a normal return statement in the snippet. It does not guarantee the transaction adapter will roll back. Rollback behavior must be configured and verified for the mechanism in use.

Not calling `repository.save` does not mean zero writes occur. Cascades, collection mutations, or flushes can write the graph depending on the persistence model.

### 5.2. Design to avoid dirtying entities from the start

One arrangement:

```text
Outside domain mutation:
    read body within bounds
    validate structure
    bind isolated DTO
    validate input

Inside business transaction:
    load object in exact tenant
    verify current permissions
    verify version, state, and related facts
    compute content from authoritative sources
    apply explicit changes
    save alongside audit, outbox, and command outcome if applicable
    commit
```

Authorizing certain request types or checking credentials may need to happen earlier. The key point is that binding never modifies the business graph before the command is eligible.

### 5.3. If a legacy system already binds into an entity

You must block partial saves and fix the architecture according to actual scope. At minimum, know every object touched and ensure the corresponding transaction never commits when binding fails.

Do not rely on the following as sufficient automatic solutions:

- Catching exceptions and returning errors without preserving rollback semantics.
- Calling `save` inside `finally`.
- Detaching or clearing the persistence context and assuming already-flushed writes are undone.
- Restoring a few sensitive fields while missing collections or new attributes.
- Reusing the partial entity for the next retry.
- Restoring only the root table while child relationships already changed.

Database rollback also cannot recall already-sent emails or external commands. Therefore, binding-path converters, setters, and callbacks must never produce such effects.

### 5.4. Commit errors are not binding errors

Binding can succeed while failures occur during write or commit. Never return success before the transaction adapter confirms per contract.

If the failure is due to version, handle conflict. If the commit outcome is uncertain due to connection loss, reconcile using a stable command identifier before retrying. If caused by configuration or programming bugs, route to system error handling.

Do not collapse every post-binding exception into a single "invalid input data" code, as clients and operations will not know how to recover properly.

## 6. Nested objects, collections, and references

### 6.1. Do not share collections between DTO and entity

A DTO with a `lines` field pointing to the same list as the entity can still mutate the domain while reading input.

Keep input data isolated, then construct validated changes. Shallow-copying a graph can also leave shared mutable child objects behind.

With persistence using cascades or managed child relationships, adding, removing, or replacing collection items before knowing the entire command is valid can produce unintended updates.

### 6.2. Do not drop invalid lines and re-index

Suppose line 0 is valid, line 1 fails, and line 2 is valid. Dropping line 1 and using the remaining positions to update existing lines can modify the wrong line.

For the single command in this lesson, one invalid line invalidates the entire command. Error paths must preserve original positions.

If the payload accepts `lineId`, verify the line belongs to the exact parent and tenant. Successfully converting an ID's type does not prove update permission.

### 6.3. Limit paths and automatic object creation

Some binding mechanisms support collection or child-object paths. Restrict allowed paths, depth, indices, and element counts before uncontrolled graph growth occurs.

Do not permit a path merely because the mapper can resolve it to a setter. A binder's technical capability is broader than the business contract.

For fields like owner, tenant, or security, type-conversion errors or null values must never cause downstream layers to try another self-declared source and continue.

### 6.4. References should be verified in context

Binders can construct `productId` or `attachmentId` as value types. Loading and using them require appropriate tenant, parent, and permission scopes.

Avoid converters returning a global entity and letting the binder modify internal attributes afterward. That both opens a mass assignment graph and blurs the authorization check point.

## 7. Patches, batches, and streaming imports

### 7.1. Patch does not mean ignoring invalid fields

A partial edit command may let an absent field mean keep unchanged. That differs from a field sent with an invalid type.

For example:

```text
purpose omitted:
    keep unchanged if contract allows

purpose sent with unaccepted type:
    error, never reinterpret as keep unchanged
```

If invalid fields are simply ignored, the client does not know which parts of its intent were executed. For operations with coupled fields like amount and currency, partial updates can also break invariants.

Patch formats need explicit rules for operations, paths, null, sources, and targets. Never feed a patch directly into a managed entity before knowing it can be applied validly.

You can interpret and trial-apply onto an isolated representation per contract, verify the result and permissions, and only then mutate the domain inside a transaction. The trial copy must hold no mutable references to the real domain.

### 7.2. Batches must define their unit of atomicity

Two distinct contracts exist:

| Contract | Handling |
|---|---|
| Whole batch succeeds or fails together | One mandatory failure blocks all changes in the batch |
| Each record has its own outcome | Each record is validated and saved separately; one record failing never means saving half of that record |

Distinguish envelope errors from per-record errors. Invalid tenant, identity, or outer structure may prevent safely processing any record.

Partial success must be intentionally designed, with clear input identifiers and per-item results. It should never be an accidental byproduct of a binder dropping failed lines and continuing.

### 7.3. Do not recover by guessing data boundaries

When outer syntax breaks, never trim a few bytes or guess the next delimiter and continue business actions.

A streaming reader may continue only when the format, parser, and contract unambiguously define record boundaries and recovery conditions. Otherwise, fields can bleed into another record.

Structural errors are not a reason to swap tenant, target, or control values with defaults.

### 7.4. Staging is not business acceptance

For large inputs, data may need to be saved in private staging storage for parsing and validation. Having received a file or bytes must be distinct from having accepted the commands inside.

Only records or batches passing all contract checks enter the business write flow. Never let a worker read a broken DTO queued as if it were a valid command.

Staging data needs an appropriate lifecycle, scope, and cleanup. Cleanup must never backfill default fields or retry saving entities "so imported parts aren't lost."

## 8. Idempotency and retries after binding failure

### 8.1. Do not mark success when no command exists

If binding fails, the system has no complete command per contract. Never record an idempotency outcome stating the order was edited or a decision was recorded.

Rejections may be stored for observability or under a dedicated failure-memory contract. That record must accurately reflect failure, carry clear scope, and never be treated as permission to execute commands.

A syntactically valid idempotency key also does not make an invalid payload valid.

### 8.2. Normalize only after knowing data is accepted

For strict endpoints:

```text
parse and check structure
    → complete binding
    → validate input-responsibility values
    → construct command representation
    → compute fingerprint per contract
```

Never strip invalid fields, replace mistyped values with defaults, and then compute a fingerprint as though that were the user's submitted intent.

If reusing a key from a previous command while the new payload contains out-of-contract fields, the new payload must still go through input policy. Never use the replay branch to skip all structural checks.

Permission to view historical results must also be protected; knowing a key does not grant permission on the object.

### 8.3. Fixing a request and reusing the key

This depends on the contract:

- If a failed-binding command did not claim the key as an accepted command, the corrected request may be processed from scratch per system rules.
- If the system records failures by key and fingerprint, reuse must follow that policy, potentially requiring a new key.

Never return false success and never execute a different command under a key already bound to prior content.

Document this clearly for clients, rather than letting behavior depend accidentally on whether an exception occurred before or after a command-log write.

### 8.4. Do not retry using an already-mutated graph

Type-conversion errors are not transient faults that heal themselves when re-invoking the same binder on the same entity.

If retrying after a technical error, fresh domain state, current permissions, and valid preconditions are required. Never reuse an entity with partially assigned fields or collections.

A valid immutable command may be reused under a retry contract, yet mutable domain conditions must still be re-read and re-checked. Never reuse stale permission or pricing results beyond chosen guarantees.

If commit status is uncertain, reconcile via a stable identifier before repeating effects. Never assume it was a binding failure merely because the client observed the final error.

## 9. Resource bounds and error-path side effects

Binding failures can be triggered repeatedly or carry massive payloads. Error paths also need bounds.

Bounds may cover body size, depth, field count, element count, name length, numeric representation length, and collected error budget.

Once the error budget is exhausted or safe continuation is impossible, halt with failure. Never treat stopping checks as a sign that remaining fields are allowed.

### 9.1. Type conversion must not be an unbounded operation

Overly long values or out-of-contract precision can consume resources before out-of-range detection fires.

Readers, type converters, and validators must coordinate. Checking a monetary limit only after parsing an unbounded representation may fail to protect the ingestion path.

Type and range rules must align with business semantics. Never use arbitrary truncation or rounding as a catch-all fix for unbindable values.

### 9.2. Do not trigger side effects field-by-field

If a setter or converter spawns an asynchronous task, halting the handler afterward does not guarantee that task stops.

Never send notifications, grant permissions, reserve resources, or call external systems while merely attempting to interpret input. Side effects belong after corresponding checks and inside the chosen consistency protocol.

For external integrations, local rollback is insufficient. Persisting a durable intent after the command is valid and letting an executor process it per contract may be necessary.

### 9.3. Finally blocks do only failure-appropriate cleanup

Closing streams or releasing local resources can be appropriate inside `finally`. Calling `save`, emitting success events, or advancing a workflow there can turn a binding failure into a business mutation.

Temporary or staging files must be cleaned within the exact ownership and state scope. Never use an unverified path from a failed payload to delete resources.

## 10. Safe error responses and auditing

A response might look like:

```json
{
  "code": "INVALID_COMMAND_INPUT",
  "errors": [
    {
      "code": "TYPE_MISMATCH",
      "path": "$.expectedVersion"
    },
    {
      "code": "TYPE_MISMATCH",
      "path": "$.lines[0].quantity"
    }
  ],
  "correlationId": "CORR-707"
}
```

There is no need to return the entire broken DTO to help the client fix errors. A partially bound value might still contain information that should not be reflected or might mislead the client into thinking it was saved.

### 10.1. Classify for proper handling

| Situation | Appropriate behavior |
|---|---|
| Unaccepted syntax or type | Report classified input error; do not call business logic |
| Missing or invalid required value | Report path per contract |
| Insufficient permission or cross-tenant | Respond per access policy; never leak out-of-scope data |
| Changed version or state | Report conflict or business condition per API |
| Internal mapper or schema bug | System error and internal diagnostics |
| Uncertain save or commit | Reconcile; do not report false binding success or failure |

HTTP status codes can vary by contract; stay consistent and never wrap everything in a catch-all turning all exceptions into field errors.

### 10.2. Do not echo rejected values arbitrarily

Failed fields may contain passwords, tokens, personal data, huge strings, or control characters.

Return error codes and safely formatted paths; echo values only with explicit reason and policy. Never serialize all properties of a binding error by default.

Input-influenced path names must also be escaped, bounded, and structured. Never let an unknown field inject forged log lines.

### 10.3. Preserve root cause without continuing execution

Translate only recognized parse or type-conversion errors into client errors. An internal null pointer or database error should not be swallowed and continued with a default DTO.

Multiple field issues can be collected within bounds, yet the outcome remains failure if any mandatory error exists. Never treat a few readable fields as justification to run the handler.

Rejection audits must differ from "updated" audits. If a transaction rolls back, success traces must not survive as a valid commit. Rejection observability must be designed not to vanish unintentionally along with the rollback.

Do not log the entire payload or graph to investigate a binding error. Keep sufficient endpoint, contract, error codes, safe paths, and `correlationId` within access bounds.

## 11. Keep the same policy across all adapters

A business capability may flow through controllers, forms, imports, messages, or admin tools. Every adapter must construct commands under the same required bounds.

Do not protect JSON with a dedicated DTO while letting a form binder or consumer bind directly into entities.

Shared layers should help guarantee:

- Error paths never provide partial values to callers.
- Exception translation is classified and does not invoke the handler downstream.
- Schemas, converters, and validators agree on names, types, nullability, and requiredness.
- Server-managed fields do not open when attributes are added to entities or other DTOs.
- Helpers have no business side effects or shared mutable references.
- Transactions and response paths preserve exact commit semantics.
- Batch outcomes reflect the exact unit of atomicity.

Test through real ingestion paths. A test invoking a validator on a pre-built DTO does not prove the binder prevented unknown fields, duplicate names, or side-effecting setters.

When upgrading mapper versions or changing configurations, re-verify these guarantees. Labels like "strict" or "validated" do not replace actual runtime behavior.

## 12. Testing binding failures and residual effects

### 12.1. Scenario matrix

| Scenario | Outcome to verify |
|---|---|
| First field binds, later field mistyped | First field not saved as a partial success |
| Required version missing or mistyped | Default not used to drop concurrency checks |
| Out-of-command status, owner, or role field | Never enters domain or principal |
| Child object has out-of-contract field | Not blocked solely at root |
| Last element of list fails | Prior lines not saved in atomic command |
| Duplicate names or conflicting aliases | Detected before losing information |
| Null, empty, and missing lists | Distinct behavior per contract |
| Validly typed reference outside tenant | Blocked at appropriate permission and reference step |
| Binder targets a managed entity | Tests catch any partial-write risk; safe paths avoid that target |
| DTO holds a shared collection | Input changes cannot mutate domain before validation gate |
| Converter tries writing or emitting messages | Zero side effects from binding path |
| Request uses huge collection path | Bounded before uncontrolled graph growth |
| Patch has later invalid operation | Prior operations not retained in atomic command |
| Batch has one failing record | Follows all-or-nothing or per-record contract, never half-record |
| Unparseable batch envelope | Never guesses tenant, target, or boundaries to proceed |
| Same key, new payload fails binding | Creates no new success outcome and does not lose old outcome |
| Mapper throws programming bug | Not swallowed into default DTO to continue |
| Failure during write or commit | Never labeled as a completed successful binding |
| Error object contains sensitive data | Responses and logs do not serialize arbitrarily |
| Import or message adapter serves same flow | No broader binding path than primary controller |

### 12.2. A case for detecting partial saves

Prepare a draft order with known purpose and lines.

Send a request containing:

```json
{
  "expectedVersion": "wrong-type",
  "purpose": "Content that must not be saved",
  "lines": [
    { "productId": "PRD-10", "quantity": 3 },
    { "productId": "PRD-11", "quantity": "invalid" }
  ],
  "status": "APPROVED"
}
```

Expectation:

```text
error response per contract
purpose in data store remains prior value
all order lines remain intact
state, owner, tenant, rowVersion, and contentRevision unchanged
no new decision or execution
no outbox reporting successful update
no external side effects
```

This case must traverse the actual reader, binder, adapter, and transaction. Inspecting only an error list does not prove data was not written.

### 12.3. Re-read across the transaction boundary

For dirty-tracking persistence, inspect from the data source after the request-handling transaction ends, using an appropriate read context.

Do not inspect only the in-memory object just bound. Also do not let the test harness's automatic rollback mask that the real handler treated an error return as a commit path.

Tests should clarify test vs. request boundaries. If a request joins an outer transaction held by the test, behavior can differ from real execution.

Beyond the root table, inspect child tables, relationships, success audits, outbox, and related side-effect traces.

### 12.4. Inject failures at critical points

Points worth testing:

1. Reader encounters an error after part of a valid body.
2. Binder reads `purpose` yet fails to construct `version`.
3. Line reader holds a local candidate list yet one element fails.
4. Input validation fails after complete binding.
5. Business guard fails before or during application.
6. Root update succeeds in transaction yet child or audit write fails.
7. Commit succeeds yet response is lost.
8. Rejection telemetry write fails.

For input errors, never reach business mutations. For transaction errors, rollback must preserve corresponding invariants. For uncertain commits, never repeat side effects before reconciling per contract.

Telemetry failures must never turn invalid input into a permitted command.

### 12.5. Testing the binding-outcome contract

If using a result type like the example:

- Failed outcomes contain no partial value.
- Successful outcomes contain no unhandled field issues.
- Cannot construct an empty outcome lacking both value and errors as a silent success.
- Mandatory helpers do not silently return null or defaults on type mismatch.
- Helper configuration errors are not turned into an empty command.
- Adapter never calls handler when `requireComplete` fails.

These are boundary checks, not merely testing one `if` statement. Add tests across every real adapter capable of invoking the same handler.

## 13. Application exercise

Design the edit path for draft order content with a line list and expected version.

1. Classify parse, structural, type-conversion, validation, authorization, and storage errors.
2. Choose units of atomicity for single commands, patches, and batches.
3. Design DTOs alongside binding outcomes that never expose partial objects to the handler.
4. Identify helpers and converters that must remain pure and return no entity references.
5. Draw transaction boundaries so errors never dirty the root or collections.
6. Define safe responses and idempotency behavior when requests are corrected after failures.
7. Point out how other adapters might inadvertently bind more broadly and how to prevent it.
8. Write a test detecting dirty flushes after error returns via an independent read.
9. List changes and side effects that must be absent after each rejection.

Binding failure is handled properly when it terminates interpretation of an invalid command without letting partially read data turn into business changes. Isolating inputs, blocking clearly before the handler, and maintaining exact transaction boundaries protect rules on permissions, state, values, and object integrity.
