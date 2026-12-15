# Exception classification

## 1. What decisions does exception classification drive?

**Exception classification** is the translation of a failure detected in software into structured information sufficient to decide how to respond, recover, record, and protect the system.

A class name like `TimeoutException` or `IllegalArgumentException` does not answer enough questions:

- Does the failure stem from an invalid request, business denial, unavailable dependency, or programming defect?
- Did the operation already apply side effects, or is the outcome still indeterminate?
- Should it be retried, by whom, and within what budget?
- What information is the caller permitted to learn?
- At what level should it be logged, metered, audited, or escalated?

If misclassified, the system can do far worse than returning the wrong HTTP status. It can bypass authorization, write duplicate records, leak information, stall the wrong workflow, or mask an incident needing investigation.

In the Error handling chapter of the security requirements module, the goal is specifying these decisions through contracts and test evidence. Taxonomies, error codes, and parameters in this lesson are illustrative designs, not a mandatory naming standard for all applications.

## 2. Java's classification differs from security classification

### 2.1. Checked, unchecked, and Error

Per the [Java Language Specification, Chapter 11](https://docs.oracle.com/javase/specs/jls/se25/html/jls-11.html), `RuntimeException` and `Error` are unchecked; checked exceptions are subject to compile-time declaration/handling checks. `Error` is separated from `Exception` to represent serious conditions from which normal programs are typically not expected to recover like ordinary exceptions.

This division helps language-level contracts, yet does not directly determine risk level, HTTP status, or retry eligibility.

| Classification | What it describes | What it does not prove |
|---|---|---|
| Checked/unchecked | Java language checking rules | Whether risky; who is at fault; whether to retry |
| Domain/technical | Whether failure belongs to business or technical layer per design | How much callers may know; whether effects occurred |
| Expected/unexpected | Whether part of a designed scenario | That expected is always low-severity or unexpected is always an attack |
| Transient/persistent | Judgment on whether failure conditions might change | Whether retrying the operation is safe |
| Security-relevant | Failure touches security controls or signals | That it is definitely an intrusion |

For example, `IllegalArgumentException` at controlled input parsing may relate to an invalid request. The exact same class thrown by misusing an internal API may be a programming bug. Never map every `IllegalArgumentException` to a client error.

Similarly, a library exception labeled "transient" is only one input to recovery decisions. It knows nothing of overall business effects or external service calls already executed.

### 2.2. Never use broad catches to erase failure meaning

A boundary may need to catch unknown exceptions to emit a safe response, yet must not catch broadly and return the same validation error for everything.

Never adopt a blanket policy to "catch all `Throwable` and keep running normally." Severe resource or runtime errors require application, runtime, and infrastructure handling; returning a response does not prove the process remains trustworthy to serve.

## 3. Threat model for misclassification

| ID | Misclassification | Consequence to prevent |
|---|---|---|
| R1 | Unreachable authorization system treated as user having permission | Fail-open, unauthorized access |
| R2 | Technical exceptions passed straight into public errors | Leaks SQL, tokens, stack traces, topology, or cross-tenant data |
| R3 | Timeouts flagged retryable without considering effects | Duplicate effects or multiple transactions |
| R4 | Unknown bugs tagged as client or routine business errors | Masks programming defects, data corruption, or system outages |
| R5 | Routine access denials always tagged as critical attacks | Alert noise, burying real incidents |
| R6 | Wrappers or cleanup errors lose original context | Wrong responses, compensations, or retries |
| R7 | Cancellations/deadlines treated as infinitely retryable errors | Resource waste, unintended continued processing |
| R8 | Protocols or workers use inconsistent taxonomies/mappings | Inconsistent contracts, security bypass paths |

Illustrative design invariants:

1. Never classify an indeterminate condition as permission approval or confirmed success.
2. Retry decisions must examine operation effects and contracts, not merely exception names.
3. Public responses use only context- and permission-approved information.
4. Unknown, absent, denied, and confirmed-failed are distinct states.
5. Every classification decision carries rule, version, and context evidence sufficient for investigation.

## 4. Using multiple classification axes instead of one label

### 4.1. Internal category

Category describes the failure's meaning within the application, such as `VALIDATION_FAILURE`, `ACCESS_DENIED`, or `DEPENDENCY_UNAVAILABLE`.

This need not be a class name and need not go to clients. Multiple technical classes can share a category, while one class may be classified differently depending on origin and processing phase.

### 4.2. Operation effect outcome

| Illustrative outcome | Meaning | Required evidence |
|---|---|---|
| `NOT_APPLIED` | In-scope operation effects were not applied | Evidence from execution stage or authoritative source |
| `APPLIED` | Effects were confirmed | Durable result or appropriate acknowledgment |
| `PARTIALLY_APPLIED` | Some effects occurred, others did not | Partial results, e.g., in workflows or batches |
| `UNKNOWN` | Insufficient evidence to conclude | Note missing confirmation source and reconciliation path |

Outcome must match scope. Rolling back a local database transaction does not prove emails were unsent or payment services did not process. If those effects belong to the business operation, never label the whole operation `NOT_APPLIED`.

`UNKNOWN` is a meaningful state, not a value to hide to make dashboards look prettier. It may require reconciliation or status queries before deciding next steps.

### 4.3. Recovery action

Actions may include:

- `NO_RETRY`: do not auto-retry under current conditions.
- `CORRECT_REQUEST`: caller fixes input per contract.
- `REAUTHENTICATE`: perform appropriate re-authentication.
- `RETRY_WITHIN_BUDGET`: retry only when safety conditions hold and budget remains.
- `RECONCILE_STATUS`: inspect operation outcome before deciding.
- `CANCEL_OR_STOP`: halt per cancellation/deadline.
- `ESCALATE`: hand off to owner because no safe automated recovery rule exists.

An action is a policy directive, not permission to skip controls. Retries or compensations must still preserve tenant, identity, authorization, and business conditions.

### 4.4. Disclosure and observability levels

Classification must also decide public code, message, permitted data, event type, and operational priority. Never collapse everything into one `fatal` or `retryable` boolean.

For example, a single permission denial may warrant audit without waking on-call engineers. An unusual burst of denials, combined with other evidence, may become a notable security signal.

## 5. Illustrative taxonomy and usage

| Category | Example context | Decisions to specify |
|---|---|---|
| `VALIDATION_FAILURE` | Input violates public schema/constraints | Helpful fix info, safe fields, do not retry identical input |
| `AUTHENTICATION_FAILURE` | Invalid or unqualified credentials | Auth contract, anti-enumeration, no credential leaks |
| `ACCESS_DENIED` | Policy denies in-scope resource | Stop action, disclose per policy, log appropriately |
| `DOMAIN_REJECTION` | Disallowed business state transition | Stable business code, hide storage details |
| `CONCURRENCY_CONFLICT` | Resource version changed | Re-read/resolve conflict or conditional retry |
| `DEPENDENCY_UNAVAILABLE` | Dependency down, connection lost | Fail closed for security dependencies; verify outcome before retry |
| `RESOURCE_LIMIT` | Quota exceeded or processing resources scarce | Separate caller limits from system overload |
| `DATA_INTEGRITY_ANOMALY` | Invariant broken outside known conflicts | Halt unsafe flow, investigate, do not blame client by default |
| `CANCELLED_OR_DEADLINE` | Caller canceled or budget expired | Stop/cancel where feasible; do not spawn new retry chains |
| `DEFECT_OR_UNCLASSIFIED` | Bug or failure lacking trusted rule | Safe fallback, no auto-allow, triage |

This is a starting point for a service. Avoid creating hundreds of categories just to mirror every library class. Conversely, lumping everything into `SYSTEM_ERROR` discards distinctions needed for different decisions.

Unique constraint errors illustrate context sensitivity: they can represent a known business conflict or a bug/migration anomaly. Never map every integrity error to `DOMAIN_REJECTION` and tell clients data already exists.

Internal categories are also not HTTP statuses. Two failures in one category may require different responses depending on route, caller, and contract; other protocols have separate mappings.

## 6. Decision flow and rule ordering

### 6.1. Gathering trusted context

Classifiers need boundary, operation, phase, workload identity, permission scope, and effect evidence. Never take decision values like `trusted=true`, `retryable=true`, or categories from unverified client payloads.

Useful context includes:

```text
operation: CREATE_ENROLLMENT
phase: WAITING_FOR_COMMIT_ACK
boundary: HTTP_REQUEST
authorizationState: VERIFIED
sideEffectEvidence: NO_AUTHORITATIVE_RESULT_YET
deadlineState: STILL_WITHIN_BUDGET
idempotencyProfile: ENROLLMENT_COMMAND_V2
```

These values come from actual execution tracking. `WAITING_FOR_COMMIT_ACK` does not conclude the commit failed; it tells the classifier where confirmation is missing.

### 6.2. Specific rules first, safe fallback last

A workflow may be:

1. Recognize cancellation/deadlines and runtime conditions needing boundary-specific handling.
2. Identify trusted business exceptions or established policy results.
3. Use appropriate adapters to interpret dependency errors and origin context.
4. Assess outcome from evidence, retaining `UNKNOWN` when data is insufficient.
5. Select recovery action based on operation, permissions, deadline, and idempotency.
6. Select public response per allowed disclosure level.
7. Emit controlled events and diagnostic evidence.
8. If no trusted rule matches, use fallback; never downgrade to client error or permit continuing.

Exact ordering must fit the service. The core requirement is deterministic, scoped rules that outer broad catches cannot erase.

### 6.3. Never infer meaning from free-form messages

Substring matching for "denied," "duplicate," or "timeout" in messages can break across locales, versions, inputs, or origins. An `access denied` on a database credential does not mean the end user was denied by policy.

Prefer exception types, structured codes, and verified adapter contracts for the respective source. When provider-specific mappings are needed, isolate them inside adapters rather than leaking vendor codes into public contracts.

Malicious input may appear inside messages; never let that text alter classifier priority, enable debug, or trigger retries.

## 7. Wrappers, causes, and illustrative Java data model

### 7.1. The deepest cause is not always the most meaningful

Async exceptions get wrapped; cleanup resource errors appear as suppressed exceptions. Reading only the outermost message loses useful causes. Reading only the deepest cause loses outer business context.

Unwrapping rules must specify recognized wrappers, retained metadata, and stopping criteria. When traversing cause/suppressed graphs, enforce depth/node limits and cycle detection so classifiers cannot hang or exhaust resources.

Never treat every suppressed exception as the primary cause. Connection-closing errors deserve observation without overwriting confirmed commit state or established business errors.

### 7.2. Separating internal classification from public responses

Example Java model:

```java
enum FailureCategory {
    VALIDATION_FAILURE,
    ACCESS_DENIED,
    DEPENDENCY_UNAVAILABLE,
    DEFECT_OR_UNCLASSIFIED
}

enum OperationOutcome {
    NOT_APPLIED,
    APPLIED,
    PARTIALLY_APPLIED,
    UNKNOWN
}

enum RecoveryAction {
    NO_RETRY,
    RETRY_WITHIN_BUDGET,
    RECONCILE_STATUS,
    ESCALATE
}

record ClassifiedFailure(
    FailureCategory category,
    OperationOutcome outcome,
    RecoveryAction recovery,
    String ruleId,
    int policyVersion
) {}

record PublicFailure(
    String code,
    String message,
    String requestId
) {}
```

The enums show only part of a taxonomy to illustrate structure; the record does not automatically enforce all valid combinations. Policy must still prevent, say, an `UNKNOWN` failure from receiving unconditional retries.

Never add `Throwable`, SQL, tokens, or vendor messages to `PublicFailure`. Internal records and public DTOs are distinct contracts even if code can serialize both.

Pseudocode connecting decisions:

```text
handleFailure(error, trustedContext):
    classification = classify(error, trustedContext, activePolicy)
    action = authorizeRecovery(classification, trustedContext)
    publicFailure = choosePublicContract(classification, trustedContext)

    recordSanitizedEvidence(classification, action, trustedContext)
    executeOnlyPermittedRecovery(action, trustedContext)
    return serializeApprovedPublicFields(publicFailure)
```

Response timing and recovery execution depend on sync/async contracts. The pseudocode does not imply all retries run inside the HTTP handler or block requests until reconciliation finishes.

## 8. Same timeout, different decisions

### 8.1. Course-enrollment scenario

An enrollment command passes through authentication, authorization, eligibility checks, persistence, and event publication. Timing out at each stage means different things.

| Point and evidence | Illustrative category/outcome | Appropriate behavior |
|---|---|---|
| Command not yet sent to dependency, evidence of no other effects | `DEPENDENCY_UNAVAILABLE` / `NOT_APPLIED` | May retry within budget if contract permits |
| Unable to get authorization decision | Security dependency failure, no allow decision | Do not run protected action; do not fake valid auth |
| Waiting for write commit acknowledgment | `DEPENDENCY_UNAVAILABLE` / `UNKNOWN` | Reconcile via operation ID/idempotency contract; no blind resend |
| Side-effect-free read query timed out | Dependency failure on read operation | Retry only if budget remains and access scope holds |
| Client canceled after write was confirmed | Cancellation with confirmed `APPLIED` outcome | Do not assume rolled back merely because caller missed response |
| Transaction aborted on conflict with proven rollback and no external effects | Conflict with `NOT_APPLIED` in that scope | May retry per business policy within attempt limits |

The table relies on actual flow state and evidence rather than exception class names alone. Whenever external effects outside the database remain unknown, preserve that uncertainty.

### 8.2. Separating permission denials from inability to decide

`ACCESS_DENIED` should represent a denial established by the authorization system per contract. Inability to reach the policy service is a different condition, even though both stop the operation.

Preserving the internal distinction lets operations see whether users lack rights or a dependency is broken. Public responses may be constrained by policy to prevent unnecessary disclosure, yet dependency outages must never become allowances.

Fail-closed here means not executing protected actions without mandatory allow preconditions. It does not mean returning all system errors to clients as their own permission failures.

## 9. Mapping to public contracts is a separate decision

### 9.1. Do not export raw technical taxonomies

Callers generally need a stable code, safe explanation, and valid next step. They do not need driver names, exception classes, or internal diagnostic rules.

The [OWASP Error Handling Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Error_Handling_Cheat_Sheet.html) describes returning suitable responses for unexpected errors while retaining server diagnostics. Within a service, concretize this as a public catalog and diagnostic data policy rather than just a default catch.

Example public payload for unconfirmed outcome:

```json
{
  "code": "OPERATION_STATUS_UNCONFIRMED",
  "message": "Unable to confirm outcome yet. Please check status using the operation identifier.",
  "operationId": "operation-demo-42",
  "requestId": "request-demo-918"
}
```

This example only fits APIs that genuinely provide operation IDs and authorized status-lookup paths. Operation IDs must never grant status or data-read rights on their own. Never publish instructions the product cannot fulfill.

Never blindly return HTTP 202 for every indeterminate outcome: asynchronous acceptance status must reflect actual contract acceptance. Similarly, never assert a write failed simply because a handler caught an exception.

### 9.2. HTTP statuses do not replace categories or outcomes

For HTTP, choices like 4xx validation, 409 conflict, 500 server error, or 503 temporary dependency outage must follow route semantics. Avoid rigid formulas like "unchecked exceptions are 500, checked are 400."

If adopting Problem Details, [RFC 9457](https://www.rfc-editor.org/rfc/rfc9457.html) standardizes error descriptions and extensions. Contents still require control: `type`, `detail`, and extensions must never carry library messages, causes, or sensitive data. Body `status`, if included, must match the server's HTTP status.

One category can map differently across HTTP, RPC, or async jobs. What must stay consistent is semantics, disclosure permissions, and recovery policies, not forcing every protocol to share one number.

### 9.3. Expected does not mean disclosable

Duplicate-email or nonexistent-resource errors are expected scenarios that still pose enumeration risks. Catalogs must account for caller and in-scope resources.

Never return another user's values, cross-tenant data, or constraint names just to explain why a business rule rejected the request. A more precise internal rule does not mean public responses should get more verbose.

## 10. From classification to recovery policy

### 10.1. "Transient" is insufficient to permit retries

A retry decision must examine at least:

- Whether failure conditions are likely to clear within remaining time.
- Outcome and effect evidence across the full protected operation.
- Idempotency contracts or proof the command was not applied.
- Whether permissions, tenant, credentials, and policies remain valid at retry time.
- Deadlines, attempt counts, rates, load levels, and cancellation state.

[RFC 9110, Section 9.2.2](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.2) distinguishes idempotent methods and restricts auto-retrying non-idempotent requests without corresponding safety grounds. In applications, bind this principle to concrete business effects rather than inspecting HTTP verb names alone.

Backoff, jitter, and attempt caps prevent load storms, yet cannot fix an inherently unsafe retry. Retrying more slowly still creates duplicates if the prior command committed.

### 10.2. One place must own the budget

If SDKs, services, workers, and gateways all retry independently, call counts multiply. Contracts must state which layer retries which scenarios, the end-to-end budget, and deadline propagation.

An illustrative example might allow up to 3 attempts for a read query within a 2-second budget, preserving scope and halting if the caller cancels. These are example design parameters, not universal defaults.

Write commands with `UNKNOWN` outcomes do not inherit read-query policies. They may require `RECONCILE_STATUS`, reusing the payload-bound idempotency key, or controlled escalation.

### 10.3. Cancellation, interruption, and compensation

Cancellation signals not to proceed per contract; it is not proof all effects were undone. Separate halting new work from canceling in-flight tasks on remote systems.

In Java, when handling interruption, never swallow the interrupt signal and loop infinitely on retries. Propagate or preserve the interrupt per layer contract. Recovery loops must still honor deadlines and stop signals.

Compensation is a new business operation that can itself fail and requires its own permissions. Never equate "caught exception" with "rolled back all systems"; never escalate privileges or bypass checks to compensate faster.

## 11. Observability and ensuring classifiers create no new leak paths

### 11.1. Separating severity, security signals, and category

These fields answer distinct questions:

| Attribute | Question |
|---|---|
| Category | What does the failure mean in the application? |
| Outcome | How far have effects been confirmed? |
| Severity | What is the incident's operational priority? |
| Security signal | Are there control or security-behavior facts to record? |
| Owner | Which team owns investigation/recovery? |

An `ACCESS_DENIED` may be normal system enforcement. A `DEPENDENCY_UNAVAILABLE` on a key store or authorization system may warrant high priority without any sign of attack. Never brand users as attackers simply because a dependency failed.

Illustrative event:

```yaml
eventType: FAILURE_CLASSIFIED
operation: CREATE_ENROLLMENT
category: DEPENDENCY_UNAVAILABLE
outcome: UNKNOWN
recoveryAction: RECONCILE_STATUS
ruleId: enrollment.commit-ack-missing
policyVersion: 4
publicCode: OPERATION_STATUS_UNCONFIRMED
requestId: request-demo-918
correlationId: trace-demo-117
```

Audit data excludes raw inputs, SQL, secrets, or full exception messages. Access to traces or reconciliation info still requires authorization; request IDs are not credentials.

### 11.2. Do not lose the trail by logging at every layer

Logging the same failure repeatedly in repositories, services, handlers, and workers can trigger duplicate alerts for one incident. Specify where primary events emit, where context attaches, and how they correlate.

Metrics use finite category and outcome sets, never individual messages or stack traces as labels. Monitoring fallback rates helps spot missing mappings, though impact and context dictate prioritization.

Unusual spikes in expected business errors can also matter. Do not drop all expected events from monitoring just because they are not server errors.

### 11.3. Fallbacks for the classifier itself

Classifiers should have bounded execution and minimal dependencies. Never call back into the failing service to decide whether to retry it, unless as part of a separate controlled recovery flow.

When rules are missing, context is incomplete, or classification policy fails to load, fall back safely. Never turn "unclassified" into authorization approval, false success, or infinite retries.

Logger or serializer errors must likewise never push public responses to default stack traces. Behavior when the runtime lacks resources to process normally must be assigned explicitly to outer boundaries and infrastructure.

## 12. Sample verifiable security requirements suite

| ID | Requirement | Risk and evidence |
|---|---|---|
| CLASS-01 | Taxonomy separates category, outcome, recovery, and disclosure level; has definitions, owners, and versions | R3, R4; catalog with examples/conditions per axis |
| CLASS-02 | Rules use trusted context and source contracts; never rely solely on messages or client-supplied labels | R1, R2; spoofed metadata, altered messages, same class in varied contexts |
| CLASS-03 | Without valid authorization decisions, do not run protected actions; denials and indeterminate states separated internally | R1, R4; policy denials, timeouts, and dependency outages |
| CLASS-04 | Outcomes bind to evidence and effect scope; missing confirmation stays `UNKNOWN` | R3, R6; disconnects around commit and multi-system workflows |
| CLASS-05 | Retries granted by idempotency, outcome, permissions, deadline, and budget; never solely due to transient exception | R3, R7; fault injection, writes/reads, and layered retries |
| CLASS-06 | Wrappers unwrapped within bounds, preserving context; causes/cleanup never overwrite established outcomes | R4, R6; nested wrappers, cause graphs, and cleanup failures |
| CLASS-07 | Public responses built from approved catalog; never serialize exceptions or internal classification verbatim | R2; schemas, canaries in messages/causes, and open protocols |
| CLASS-08 | Cancellations/deadlines halt new retries per contract; never turn into infinite retries | R7; cancellations before, during, and after effects |
| CLASS-09 | Severity and security signals determined by impact/evidence; never treat expected as harmless or denied as attacks by default | R4, R5; event rules and escalation flows |
| CLASS-10 | Fallbacks for unknown errors never fail open, report false success, or leak details | R1, R2, R4; new exceptions, missing context, and broken classifier |
| CLASS-11 | Sync, async, transaction, and protocol boundaries share classification semantics and matching public contracts | R6, R8; errors at commit, serialization, callbacks, bulk, and jobs |
| CLASS-12 | Library, taxonomy, or mapping updates undergo regression checks and preserve rule history; audits keep minimal controlled evidence | R2, R4, R8; policy migrations, regressions, and telemetry reviews |

Detailed specification example for retries:

```yaml
id: CLASS-05
asset: enrollment-command
trigger: A dependency failure occurs during command execution
requiredBehavior:
  - Determine operation outcome from trusted execution evidence
  - Preserve UNKNOWN if the commit result cannot be established
  - Authorize retry only under the operation idempotency profile
  - Recheck authorization, cancellation and remaining budget
forbiddenBehavior:
  - Retry solely because the exception class is marked transient
  - Report NOT_APPLIED without evidence for the relevant effects
measurement:
  retriesOutsideApprovedPolicy: 0
  failureDecisionsWithRuleAndPolicyVersionPercent: 100
evidence:
  - Commit-acknowledgment loss test
  - Reconciliation and idempotency test
  - Layered-retry and deadline test
owner: application-platform
```

Metrics above apply to the defined test scope and decision points. Seeing `ruleId` in logs does not prove the rule is right; reconcile against real state and effects in authoritative sources.

## 13. Property-based test matrix

These are test design criteria, not QA results of a specific implementation. Use synthetic data and fault injection in authorized environments.

| Scenario | Expected result |
|---|---|
| Bad input at designed validation boundary | Classified as validation, safe response, no auto-retry of identical request |
| Same `IllegalArgumentException` from internal bug | Client not blamed by default |
| Policy returns denial | Action stopped; category and audit per contract |
| Policy service unreachable | Not permitted; distinguished internally from policy denial |
| Database or service fails before dispatch with evidence | Outcome reflects evidence; retry only if qualified |
| Lost acknowledgment after commit | Remains unknown or reconciles; never falsely asserts rollback |
| Local transaction rolled back while remote side effect occurred | Entire workflow not labeled `NOT_APPLIED` |
| Transient exception on write lacking idempotency contract | No automatic retry based solely on class name |
| SDK, gateway, and worker all configure retries | Total attempts and deadline do not exceed end-to-end operation policy |
| Caller cancels or deadline expires during backoff | No new attempt issued contrary to contract |
| Client cancels after confirmed effect | Cancellation not treated as evidence of non-application |
| Wrapper holds business exception with key context | Meaning preserved; does not blindly pick deepest cause |
| Cleanup/suppressed error follows clear outcome | Does not overwrite outcome with guesses |
| Deep cause graph or cyclic references generated in test | Classifier terminates within bounds and falls back safely |
| Message contains SQL, tokens, or category-like strings | Does not hijack classification or leak into public response |
| Unmapped new integrity error | Does not expose duplicate values or constraint names |
| Unusual burst of expected denials | Signal emitted per policy; neither silently ignored nor labeled attacks indiscriminately |
| Failure at commit, async callback, or serialization | Semantics and disclosure level stay consistent across boundaries |
| Classifier, catalog, or diagnostic sink fails | Does not fail open, leak secondary errors, or falsely report success |
| Driver, wrapper, or rule version change | In-contract case behaviors preserved or changed with approval |

Evidence must cover classification result, actual executed actions, public response, data state, and observed events. Asserting a returned enum alone does not prove the classifier avoided extra retries or bad disclosures.

For `UNKNOWN` cases, simulate lost confirmation at the exact point and verify authoritative sources. A test throwing a timeout before doing anything does not prove post-effect timeout handling.

For authorization errors, test valid denials, missing decisions, and expired decisions. None of the three may accidentally share a permissive branch.

## 14. Governing taxonomies across the development lifecycle

Each rule should define recognized exception sources or dependency codes, required context, concludable outcomes, permitted recovery, public mappings, events, and owner. Changing any axis requires assessing downstream decision consumers.

For example, changing an error's category does not merely rename a dashboard label. It can trigger retries, alter HTTP statuses, or route workflows into compensation. Classification policies therefore need versioning and impact review rather than ad-hoc edits like display labels.

Tracking unclassified items improves coverage, yet resist cramming new incidents into old categories just to shrink metrics. Keep safe fallbacks during investigation and add rules once evidence suffices.

Common specification mistakes:

- **"Checked is client error, unchecked is server error."** Confuses language rules with operation semantics and responsibility.
- **"Transient means retry."** Ignores outcomes, idempotency, and already-applied effects.
- **"Timeout means unrecorded."** Confuses missed confirmation with absence of effect.
- **"Expected needs no monitoring."** Overlooks counts, patterns, and critical control events.
- **"Every denial is an attack."** Creates noise and misreads evidence.
- **"Deepest cause is always right."** Loses business, transaction, or wrapper context.
- **"One catch Exception finishes the job."** Leaves fallbacks, recovery, cancellation, and other boundaries unspecified.
- **"More detailed internal codes mean clients should see them too."** Confuses diagnostic utility with disclosure permission.

Exception classification has value when it drives accurate, verifiable decisions. A sound specification separates failure nature, effect state, recovery authority, and disclosure level; preserves uncertainty when evidence is lacking; and links every decision to owners, policies, and acceptance tests.
