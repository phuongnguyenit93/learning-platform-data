# Idempotency key

## 1. When the client does not know whether the previous request succeeded

A learner clicks to enroll in a course. The server records the enrollment, creates a notification request, and sends a response. The connection drops before the client receives the response. If the client sends a fresh command, the system might create another enrollment, decrement seat capacity, or emit another notification.

The issue is not just users double-clicking. Timeouts, network drops, client restarts, proxy retries, and background tasks can all cause the same business intent to be transmitted multiple times. Clients usually cannot infer from a connection error that the server never executed the action.

An idempotency key is an identifier used by the application protocol to link retransmissions to the same operation intent. The server identifies requests within the same scope, verifies they truly represent the same content, and avoids re-executing side effects already accepted under the contract.

In security requirements design, the goal is to protect operation integrity and recoverability: retries must not arbitrarily create duplicate effects, yet keys must also not become a way to read someone else's results or bypass authorization.

After this lesson, learners can:

- Distinguish operation idempotency, deduplication, and exactly-once processing promises.
- Specify key scope, request fingerprinting, and guarantee lifetime.
- Design behavior for completed, in-progress, mismatched-payload, and unknown-outcome requests.
- Define transaction, concurrency, and external side-effect handling requirements.
- Write acceptance criteria for retries, network errors, permission changes, and resource limits.

## 2. What does a key solve and what does it not solve?

### 2.1. One intent, multiple transmissions

Distinguish:

- **Business intent:** a learner enrolling in a course during a specific cycle.
- **Request transmission:** the initial attempt and retries to obtain the outcome of that intent.
- **New operation:** a different request, even if similar to the prior request in data.

The client generates a key when forming a new intent and retains that key across retries. Generating a new key after each timeout makes the server see distinct intents and prevents using keys to deduplicate.

Conversely, reusing one fixed key across all of a user's actions merges or conflicts independent operations.

### 2.2. Idempotency does not require byte-identical responses

An operation is idempotent when repeated execution produces an expected effect equivalent to executing once under the contract. This does not automatically require every header, timestamp, or correlation ID across responses to match.

With a key mechanism, the API may commit to returning the stored business outcome, or returning a stable reference to query the outcome. The contract must specify which parts are replayed and which parts may be generated fresh per transmission.

Do not promise "replay everything verbatim" if the response contains cookies, short-lived links, or data readable only while current permissions remain valid.

### 2.3. Not a system-wide exactly-once guarantee

A key store can help avoid duplicating side effects within its designed scope. It does not automatically create a distributed transaction spanning the database, queue, and an external service.

If the server calls a notification service, that service accepts the work, and the response is lost, the server still needs an identification or duplicate-bounding mechanism on the integration side. Nor can "never executed" be inferred simply because a processing worker stopped.

Requirements must state which effects are guaranteed, where, over what duration, and by which mechanism. The phrase "processed exactly once" is insufficient without defining boundaries and failure conditions.

### 2.4. Does not replace authentication, authorization, or business constraints

A key is not a password, access permission, or proof that the caller is permitted to perform the function. Every request, even a retry solely to read an old result, still requires proper authentication and authorization.

Keys also do not replace business constraints. Two requests carrying two different keys could still try creating two enrollments in violation of a rule allowing only one enrollment per cycle. Uniqueness constraints or business consistency mechanisms must prevent that if policy requires.

## 3. API contract example

Suppose the platform provides a course enrollment operation:

```http
POST /api/enrollments
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: 8bdca4c3d9624bbd9b90f2da789a64c72

{
  "courseId": "course-27",
  "learnerId": "learner-184",
  "enrollmentCycle": "cycle-3"
}
```

The header name and structure above are an illustrative application profile. Do not assume every API or infrastructure supports identical behavior merely for sharing the header name.

This profile might specify:

1. Key is mandatory for the enrollment creation operation.
2. Transmissions of the same intent must use the same key and same content per the published fingerprint rule.
3. Keys are scoped to a stable identity, verified tenant, and business operation.
4. Same scope, same key, same fingerprint: do not recreate completed side effects within the guarantee window.
5. Same scope, same key, different fingerprint: return a conflict error; do not execute the new content.
6. Every call verifies current permissions per policy before returning result data.

The initial response might be:

```http
HTTP/1.1 201 Created
Content-Type: application/json

{
  "enrollmentId": "enrollment-542",
  "status": "CONFIRMED"
}
```

Valid retries receive the same business result per profile, rather than creating a new `enrollmentId`. If permissions were revoked or the result is no longer readable, the API must enforce current access policy; the key does not force the system to replay unauthorized data.

## 4. Designing key scope

### 4.1. Never use bare keys in a system-wide shared namespace

If lookups use only the client-sent key, two users accidentally picking the same value can collide or read each other's results. Someone who learns a key could also interfere with another user's operation if boundaries are absent.

A logical identifier key could be:

```text
(
  verifiedTenantId,
  stableActorId,
  operationId,
  clientIdempotencyKey
)
```

This is a design choice, not a mandatory structure for every system. Integration APIs may need to add an application identifier or delegation scope. Scope must match who is allowed to retry and who is allowed to read the outcome.

### 4.2. Use stable identity, not raw token strings as identity

Access tokens can be refreshed while a business intent remains active. If scope depends on the raw token string, a retry after token refresh may unexpectedly turn into a new operation.

Conversely, using a shared service account without distinguishing represented scope can merge requests from multiple parties. Contracts must derive stable principal and delegation context from verified sources.

Tenant from body or header is merely a scope selection input. The server must verify permission in that tenant and use trustworthy data to construct the execution scope.

### 4.3. Operation ID must have clear semantics

A key used for `enrollment.create` should not accidentally lock `enrollment.cancel`. Reusing keys across operations is governed by the published scope.

If multiple versions or aliases perform the same intent, decide whether they share an operation ID or stay separate. Do not let a URL change allow retries to bypass deduplication without an intentional design decision.

If a version change makes payloads or semantics incompatible, fingerprint rules and scopes must reflect that change.

### 4.4. Unpredictable keys still do not replace authorization

Keys should have low collision probability and be generated appropriately, such as a random value of sufficient length for usage scale. Do not put personal data, secrets, or unnecessary business info directly inside the key.

Example generating 16 random bytes and hex-encoding them in a browser environment with the corresponding API:

```javascript
function newIdempotencyKey() {
  const bytes = new Uint8Array(16);
  crypto.getRandomValues(bytes);
  return Array.from(bytes, value => value.toString(16).padStart(2, "0"))
    .join("");
}
```

This is only key generation. Clients also need to bind the key to the intent and persist it long enough for retries, including across app restarts if required by the contract. Never use key unpredictability as the sole condition for allowing result reads.

## 5. Fingerprint: does the same key really mean the same request?

### 5.1. Why identifying the key alone is insufficient

Suppose key K is first used to enroll in `course-27`, and later the same key is sent with `course-91`. If the server ignores the new content and returns the old result without reporting a conflict, the client may wrongly believe the new request succeeded. If the server executes the new content, the key loses its deduplication purpose.

Therefore, the server needs a request comparison rule. A fingerprint is a representation or digest identifying the parts that constitute the business intent per contract.

### 5.2. Identify meaningful parts

For the enrollment example, the fingerprint might derive from:

```text
operationId
courseId
effectiveLearnerId
enrollmentCycle
requestSchemaVersion
```

`effectiveLearnerId` is the actual requested target per API rules. If the API derives the learner from authenticated identity, do not use a fake client-sent field as an authority source.

Values varying per transmission such as trace IDs or send timestamps generally do not belong to the intent. Conversely, omitting a field that alters business effects makes two distinct requests look identical.

### 5.3. Byte comparison and semantic comparison are different profiles

One profile hashes raw body bytes and requires retries to remain byte-identical. Under that rule, whitespace or JSON property order changes can be treated as different requests. This is valid if published and clients preserve the body.

Another profile parses the request, validates the schema, and builds a canonical representation of meaningful fields. This approach must carefully define array ordering, default values, omitted fields, `null`, numeric types, and schema versions.

Do not call any arbitrary `stringify` call semantic canonicalization for every system. Rules must be deterministic and enforced uniformly across instances serving the same scope.

### 5.4. Fingerprints are not a confidentiality mechanism

Hashing content does not automatically make sensitive data harmless. Values from small domains can still be guessed if the digest leaks. Key, fingerprint, and result stores must be protected like operational data linked to user actions.

Digests protected by mechanisms suited to the threat model can be used, yet that does not replace access control, retention limits, and avoiding logging raw sensitive data.

## 6. Processing states and retry behavior

### 6.1. Do not model with a single "seen" flag

A set recording only "this key has been seen" is insufficient. It does not distinguish whether a request is running, completed, definitively failed, or has unknown side effects.

A conceptual model can be used:

```mermaid
stateDiagram-v2
    [*] --> ABSENT
    ABSENT --> IN_PROGRESS: atomically acquire processing lock
    IN_PROGRESS --> COMPLETED: success outcome persisted durably
    IN_PROGRESS --> REJECTED_FINAL: business rejection finalized
    IN_PROGRESS --> UNKNOWN: external effect not yet confirmed
    UNKNOWN --> COMPLETED: reconciliation confirms success
    UNKNOWN --> REJECTED_FINAL: reconciliation confirms non-execution
```

`UNKNOWN` represents a state needing reconciliation, not permission for another worker to re-execute. In a design built entirely on a single database transaction, some states may not need separate storage. The model must match the actual mechanism rather than adding states just to make a diagram look thorough.

### 6.2. Illustrative decision table

| State within same scope | Fingerprint | Behavior |
| --- | --- | --- |
| No record yet | Valid | Atomically acquire processing right |
| Completed | Matches | Check current permissions and return result per contract |
| Completed | Differs | Return conflict error; do not execute new content |
| In progress | Matches | Wait within bounds or return in-progress status per profile |
| In progress | Differs | Reject conflict; do not alter in-flight content |
| Unknown outcome | Matches | Reconcile or return unknown status; do not blindly re-run |
| Final business rejection | Matches | Replay finalized rejection if profile stores this outcome type |

For instance, a profile might return `409` with error code `KEY_PAYLOAD_MISMATCH` for differing fingerprints, and `409` with a distinct code `REQUEST_IN_PROGRESS` for in-progress requests. An asynchronous profile might return an accepted response with a status URL. These choices must be published; never assume an HTTP status code by itself conveys complete idempotency semantics.

### 6.3. Distinguish business rejections from technical failures

A schema validation error prior to accepting the operation might not create a key record. A business rejection after the server accepted the intent may be saved as a final outcome, depending on the profile.

For example, an enrollment request is rejected because course prerequisites are unmet. If the profile finalizes that outcome, retries with the same key still receive that result even if prerequisites later change. To submit a new intent after changing conditions, the client follows the new-operation contract.

Do not infer from a technical error code that zero effects occurred. An error response or connection drop after commit can still accompany a completed action. Retry decisions must rest on durable state and reconciliation mechanisms, not solely on response status code ranges.

## 7. Concurrency handling and atomicity

### 7.1. Check-then-insert can produce two winners

The following design is unsafe under concurrent multi-instance processing:

```text
If key not found:
    execute operation
    save key outcome
```

Two requests can both read "absent" and both trigger side effects before either record persists. In-memory locks on one instance also do not cover other instances.

An atomic arbitration point across the real shared scope is required: a unique constraint, an appropriate compare-and-set operation, or an equivalent mechanism with defined guarantees. The constraint must span the key's full logical scope.

### 7.2. Single-database design for local effects

If enrollment, seat adjustments, outbox, and key outcome live in the same database with suitable transactions, you can design:

1. Authenticate, check function permissions, and validate request structure.
2. Begin transaction.
3. Acquire or read the key record using a mechanism based on unique constraints and consistent conflict handling.
4. If already present, check fingerprint and handle per state; do not re-execute completed operations.
5. If this is the new processor, verify object permissions and required business conditions.
6. Create enrollment, adjust related data, and write outbox inside the transaction.
7. Persist business outcome or outcome reference in the key record within the same transaction.
8. Commit before returning success.

In this approach, an in-flight record may remain invisible to other transactions until commit. Competing requests may wait on the unique constraint or lock, then read the result. Do not assume every competing request observes `IN_PROGRESS` merely because the logical diagram includes that state.

If waiting exceeds bounds, the API must return specified behavior and the client retains the same key while polling. Bounded waits prevent holding connections and resources indefinitely.

### 7.3. Pseudocode for transaction boundaries

The snippet below states design obligations, not a specific library's API:

```text
principal = authenticate(request)
command = validateAndParse(request)
scope = deriveVerifiedScope(principal, operation, command)
authorizeFunction(principal, operation, scope)
fingerprint = fingerprintOfMeaningfulRequest(command)

result = transaction:
    entry = acquireOrReadAtomically(scope, key)

    if entry already existed:
        requireSameFingerprint(entry, fingerprint)
        requireCurrentAccessToResult(principal, entry)
        return resultAccordingToState(entry)

    attachFingerprint(entry, fingerprint)
    authorizeTarget(principal, command, scope)
    outcome = applyLocalBusinessCommand(command)
    writeOutboxForCommittedOutcome(outcome)
    saveFinalOutcome(entry, outcome)
    commit

return permittedRepresentation(result)
```

`acquireOrReadAtomically` requires an implementation that truly handles concurrency; a function name creates no guarantee. `applyLocalBusinessCommand` here includes only mutations inside the chosen transaction boundary. Do not silently call an external system and assume it rolls back with the database.

If a business rejection outcome is persisted, error handling and transactions must intentionally allow saving that record. An exception rolling back the entire transaction will not leave behind the rejection record expected by the design.

### 7.4. Separate claims, leases, and stale workers

Another design commits a claim record first, then executes work in another transaction or worker. This requires recovery rules when the claim holder stops working.

Lease expiration proves only that the lease expired under that mechanism, not that side effects never occurred. If letting a new worker take over, prevent the stale worker from returning and committing against current ownership, such as via ownership version or fencing tokens verified at the write target.

For external effects that do not support fencing, add mechanisms on the integration or reconciliation side. Never rely solely on a timed distributed lock and declare every case processed exactly once.

### 7.5. Never lose the link between effects and outcomes

Two dangerous gaps are:

- Side effects committed yet key record unsaved: retries can re-execute.
- Key record saved yet side effects uncommitted: retries can return false success.

The design must eliminate or explicitly handle both gaps within the committed scope. Sharing one transaction is one option for local data; effects outside the transaction require a different strategy.

## 8. Outbox and external side effects

### 8.1. Database transactions do not roll back network requests

If after creating an enrollment the application immediately calls an external notification service inside the transaction, the external service may receive the request even if the local transaction later rolls back. Keeping transactions open during network calls does not create cross-system atomicity.

One design pattern writes an outbox event in the same transaction as the enrollment. Post-commit, a worker delivers the event to the receiving system. When implemented correctly, this prevents publishing events for rolled-back local changes.

However, the worker may deliver the same event multiple times if uncertain whether the receiver processed it. An outbox does not by itself eliminate duplicate delivery.

### 8.2. Use stable identifiers across delivery attempts

If the receiving system supports idempotency or deduplication, the worker uses a stable identifier for the same event or command rather than generating a fresh ID on each delivery attempt.

If the receiving system lacks such support, requirements must define acceptable duplication levels, detection and reconciliation methods, or workflow adjustments. Do not promise zero duplicate deliveries based solely on the inbound API's key store.

### 8.3. Unknown outcomes need a recovery path

Suppose the worker sent a request and the connection dropped before the response. It may need to query by stable identifier or reconcile receiver state. If still uncertain, retain a state requiring workflow resolution instead of minting a new intent.

The goal is protecting business truth, not forcing the key table quickly into a tidy status. Operational recovery tools must have authorization, audits, and safeguards against causing additional duplicate effects.

## 9. Clients must preserve intent across retries

### 9.1. Generate key and body once per intent

Illustrative client example:

```javascript
const intent = {
  key: newIdempotencyKey(),
  body: JSON.stringify({
    courseId: "course-27",
    learnerId: "learner-184",
    enrollmentCycle: "cycle-3"
  })
};

async function sendEnrollmentIntent(intent) {
  return fetch("/api/enrollments", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "Idempotency-Key": intent.key
    },
    body: intent.body
  });
}
```

Authentication and request protection must follow application architecture. The example highlights keeping the key and body stable; it is not a complete client.

If a call times out client-side, that neither cancels the server transaction nor proves no enrollment occurred. The client continues with the same intent per contract, or queries status if supported by the API.

### 9.2. Bounded retries

Clients need to distinguish payload conflicts from in-progress states, transient errors, and permission errors. Do not retry every error indefinitely.

Policies may set retry caps, total deadlines, exponential backoff with jitter, and adherence to API retry guidance. Specific limits belong to the product's operational contract.

Once meaningful business content changes, the client must not reuse the old key as a retry. At the same time, before creating a fresh intent after an unclear failure, resolve the previous intent's outcome to avoid accidentally requesting two independent actions.

### 9.3. Persist keys across application restarts

If the product requires retrying after app restarts, clients must persist the link between key, payload, and intent state appropriately. Holding it only in an in-memory variable fails that requirement.

Client-persisted data must also be protected per sensitivity and needed lifetime. Do not persist tokens or secrets alongside the key merely to support retries.

## 10. Lifetimes and data lifecycle

### 10.1. State the guarantee window explicitly

Key stores cannot grow indefinitely. APIs must publish outcome retention durations and conditions under which retries remain recognized.

For instance, a profile selects a duration T after reaching a final outcome. Retries reading the outcome do not extend T indefinitely. Choose T based on real retry windows, outage tolerance, and operational needs; no single number fits every system.

In-progress or unknown-outcome records require different rules. Never delete them like final outcomes merely because a normal TTL expired, allowing a new request to run while old work might still proceed.

### 10.2. After expiration

Once the server purges a record, the same key may no longer be recognized as the prior operation. Contracts must clarify this and guide clients on overly stale intents.

For effects that must never duplicate even past key expiration, use business constraints or durable command identifiers. For instance, an enrollment uniqueness rule must reflect the exact tenant, learner, course, and cycle defined by business logic rather than blindly forbidding all future re-enrollments.

### 10.3. Minimal outcome data

Store outcome codes, resource identifiers, and fields needed to build contract responses rather than storing full responses containing sensitive data.

Never blindly replay `Set-Cookie`, tokens, or short-lived download links from an old snapshot. If responses need fresh links, regenerating the representation must obey current permissions without re-executing the business action.

Access permissions, policy-appropriate encryption, retention periods, and cleanup of key stores need design just like other operational data. Purging outcome data for lifecycle reasons does not mean allowing re-execution within a committed deduplication window; keeping a minimal trace may be required per chosen policy.

## 11. Security requirements around the key store

### 11.1. Never turn outcome replay into an authorization bypass

Every retry must check identity and appropriate permissions before returning data. If a user lost permission to view enrollments, output files, or admin actions, knowing an old key must not permit continued reading of that data.

Records must be looked up within the verified scope. If another person sends the same key string, responses must not disclose the original principal's record, payload, or job status.

Fingerprint mismatch errors must also not serve as an oracle to probe whether someone else's key exists. Scope isolation and permission enforcement must occur before exposing outcome details.

### 11.2. Keys are not a defense against all forms of replay

Idempotency keys recognize duplicates within a defined contract. They do not by themselves prove freshness, act as tamper-proof signatures, or stop an authenticated principal from sending many distinct keys.

If the system needs time-based replay protection or request-origin proof, add mechanisms and requirements matching that threat model. Never call a key a security token and rely on it instead of authentication or integrity checks.

### 11.3. Key input constraints

Profiles need to specify maximum length, allowed character set, case sensitivity, and handling of duplicate or invalid headers. The goal is preventing oversized keys, cross-layer mismatches, and unbounded storage costs.

If a profile treats keys as case-sensitive strings, do not let one layer lowercase them while another preserves case. Never truncate silently, as two distinct keys could collide into one value.

Scopes should be represented with structured fields or unambiguous encoding. Concatenating strings without clear delimiters can cause distinct combinations to collide unintentionally.

### 11.4. Resource limits and behavior when the key store fails

A user could send many valid new keys to fill the state store or spawn many concurrent tasks. Enforce per-identity or per-tenant quotas, concurrency caps, and suitable cleanup policies.

Authentication, schema validation, and relevant limits should run before creating unnecessary records. Yet legitimate users can still consume heavy resources, so those checks do not replace quotas.

For operations requiring idempotency, when state cannot be durably written or verified, never fall back to untracked execution. Behavior may be returning a temporary error per contract with zero side effects.

### 11.5. Multiple instances and multiple regions

The key store must provide a shared arbitration point across every place capable of executing the same operation. If two regions accept writes independently without proper guarantees, both could treat the same key as new.

Reading from a lagging replica before deciding to execute does not replace atomic checks at the authoritative source. Designs may pick a home region per scope, shared consistency mechanisms, or another approach, yet must specify behavior under network partitions.

Do not promise cross-region deduplication merely because every region has a table named idempotency.

### 11.6. Separate the idempotency store from HTTP caches

Stored outcomes for coordinating operations and HTTP response caches serve different goals. A shared cache keyed only on URL can serve one user's data to another if ignoring identity or cache policy.

Sensitive responses require appropriate HTTP cache policies. Operating a server-side idempotency store is no reason to let intermediaries store and replay every response. Nor should HTTP caches serve as the sole proof an action executed.

## 12. Turning into verifiable requirements

### 12.1. From general phrasing to concrete contracts

Weak requirement:

> The API must support idempotency to avoid duplicates.

This leaves unspecified who owns a key, how long it persists, what happens with differing payloads for the same key, and which effects are protected.

Clearer requirement:

> The enrollment creation operation must recognize identical intents within verified tenant, stable principal, and business operation scope. Within the published window, requests with the same key and fingerprint must not create extra enrollments or outbox events for an already-completed intent. Same key with a differing fingerprint must be rejected. Returning results remains subject to current permissions.

This requirement still needs completion with the product's exact fingerprint rules, lifetime, concurrency mechanism, and error behavior.

### 12.2. Illustrative requirement set

| ID | Requirement | Expected acceptance evidence |
| --- | --- | --- |
| IDEM-01 | Each operation requiring a key publishes scope, syntax, and mandatory cases | API contract and tests for missing or invalid keys |
| IDEM-02 | Keys must bind to verified identity, scope, and operation per design | Same-key cases across different principals and tenants |
| IDEM-03 | Same key with differing fingerprint must be rejected without executing new content | Cases varying each meaningful field |
| IDEM-04 | Processing right must be acquired via a shared atomic mechanism across involved instances | Multi-instance concurrency tests and storage constraints |
| IDEM-05 | Local effects and key outcomes must be atomic or have defined equivalent recovery | Process crash tests at commit boundaries |
| IDEM-06 | In-progress or unknown states must never automatically be treated as unexecuted | Timeouts, lease expirations, and stale worker return cases |
| IDEM-07 | Every retry and outcome read undergoes current authentication and authorization per policy | Cases changing or revoking permissions after the initial call |
| IDEM-08 | External side effects must have dedicated duplicate-handling or reconciliation mechanisms | Lost receiver responses and outbox redeliveries |
| IDEM-09 | Retention lifetime and post-expiration behavior must be published; retries never extend infinitely outside policy | Lifecycle and cleanup testing |
| IDEM-10 | Stored outcomes must be minimal and never replay secrets or unauthorized data | Inspect storage schemas and replay response construction |
| IDEM-11 | Limit new keys, storage size, concurrent jobs, and wait times per scope | Quota and load testing in controlled environments |
| IDEM-12 | When the state store cannot guarantee a decision, key-mandatory operations never run unprotected | Storage outages and network partition tests per design |

Identifiers are examples for structuring specifications, not standard codes. Every requirement needs an owner and real system scope bounds.

### 12.3. Traceability from risk to control

```text
Asset: enrollment count, seat capacity, and notification events
    ↓
Threat or fault: request retransmitted after timeout
    ↓
Requirement: identical intent creates no duplicate effects within committed window
    ↓
Design: scope + fingerprint + atomic arbitration + transaction/outbox
    ↓
Evidence: multiple same-key requests, pre/post-commit faults,
inspecting business state and emitted event counts
```

An idempotency table existing in a database does not prove the requirement is met. Evidence must observe the exact effects the user or system needs protected.

## 13. Acceptance criteria and fault-injection points

This section describes tests to run during implementation; it does not claim tests were executed on a specific product.

### 13.1. Behavior matrix

| Case | Setup | Outcome to prove |
| --- | --- | --- |
| Initial request | New key, valid permissions, valid data | Creates exact outcome and persists key–intent link |
| Retry after success | Same scope, key, and fingerprint | No duplicate effects; returns outcome per profile |
| Lost response after commit | Drop response while allowing commit to complete | Retry with same key finds existing outcome |
| Differing payload | Same key, changed course or learner | Conflict; new content is not executed |
| Concurrent requests | Multiple instances receive same key | Exactly one business effect within committed scope |
| Same key, different user | Two distinct stable identities | Neither reads the other's outcome nor locks their operation outside contract |
| Same key, different tenant | Two verified scopes | Scoped decision, zero cross-tenant leakage |
| Refreshed token | Same stable identity and intent | Does not accidentally create a new operation merely because token changed |
| Permission revoked | After initial call, before retry | Cannot use old outcome to bypass current permissions |
| Process stops pre-commit | Halt inside local transaction | Leaves no partial effects violating design |
| Lease expires, stale worker returns | Claim takeover possible | Never two workers writing effects violating ownership mechanism |
| Outbox redelivery | Receiver processed yet response lost | Handled per specified deduplication or reconciliation mechanism |
| Expired key | Past guarantee window | Contract-compliant behavior; business constraints still hold |
| Quota or key store failure | Unable to safely accept | No fallback to unprotected execution |

For byte-hashing profiles, whitespace changes may need to count as different requests. For semantic canonicalization profiles, include cases proving equivalent variations share the same fingerprint. Never mix both expectations in the same acceptance suite.

### 13.2. Observe effects, not just responses

For course enrollment, evidence may need to verify:

- Number of enrollment records per intent and business constraints.
- Number of seat capacity adjustments or related data mutations.
- Number of outbox events created for the same committed outcome.
- State and fingerprint of the key record.
- Delivery count to external systems and how receivers handle duplicates.
- Responses and data each identity is permitted to read.

Two identical responses do not prove only one effect occurred. Conversely, two different trace IDs do not prove two business operations occurred; they may be two transmissions of the same intent.

### 13.3. Fault boundaries to distinguish

```text
Before acquiring processing right
    ↓
After acquiring right, before business mutation
    ↓
After mutation, before local commit
    ↓
After commit, before sending response
    ↓
After sending external side effect, before learning outcome
```

Each boundary has a different recovery state. Fault injection only at request start misses the most critical gaps. Testing must occur in controlled environments with suitable observability.

### 13.4. Insufficient evidence

- Sending two sequential requests does not prove concurrency safety.
- One instance working does not prove the key store holds across all instances.
- A lock with a TTL does not prove a stale worker stopped producing effects.
- A `COMPLETED` record does not prove effects and outcome committed together.
- Not seeing a key record on a replica does not prove the key is absent at the authoritative source.
- An outbox written once does not prove external systems processed only once.

## 14. Operations, auditing, and recovery

### 14.1. Events to observe

Record intent creation, outcome replay, fingerprint conflict, processing wait, limit exceedance, and reconciliation-needed events. Observable fields can include operation, policy-minimized scope, request correlation ID, command ID, state, and profile version.

Do not necessarily log raw keys, bodies, or sensitive outcomes. When transmissions must be linked, use identifiers or digests matching data policies and access permissions.

### 14.2. Meaningful metrics

Useful metrics include replayed retry rate, payload conflict rate, waiting duration for competing requests, unknown-record counts, age of in-progress tasks, and state-store errors.

Rising replays can reflect network issues or buggy client retries rather than an attack. A surge in new keys can reflect legitimate traffic or resource abuse. Alerts need context and designed bounds.

### 14.3. Recovery tools must not create new duplication paths

When support staff handle an intent with an unknown outcome, tools must show verified facts and restrict actions. Avoid a "rerun" button that simply deletes the key and submits a new command without checking prior effects.

When manual intervention is required, enforce permissions, audits, recovery action IDs, and reconciliation procedures. The goal is confirming or completing the same intent per policy, never erasing traces so the next retry runs again.

## 15. Concise specification template

```text
ID: SEC-API-ENROLLMENT-IDEMPOTENCY

Objective:
Retransmissions of the same enrollment creation intent create no extra business
effects within the committed scope and duration.

Key scope:
Verified tenant + stable principal + enrollment.create + client key.
Never use raw authentication tokens as stable identity.

Fingerprint:
Includes course, actual learner, cycle, and schema version per
the chosen and published canonicalization or byte-comparison rule.

Behavior:
Same key and fingerprint: read or wait for outcome per state.
Same key, differing fingerprint: reject conflict, do not execute new content.
Unknown outcome: reconcile, never auto-rerun on timeout.

Atomicity:
Acquire processing right via a shared cross-instance mechanism.
Local effects, outbox, and key outcome reside in a transaction boundary
or proven equivalent recovery mechanism.

Access rights:
Every call and outcome return checks identity, permissions, and scope.
Keys do not grant permission to read data or invoke functions.

External integration:
Delivery IDs must be stable; receivers support deduplication or
reconciliation procedures. Do not infer exactly-once from outbox alone.

Lifecycle and limits:
Specify outcome retention, post-expiration behavior, handling of in-progress
or unknown records, quotas, and maximum wait times.

Failure behavior:
Never run unprotected when the state store cannot make a decision.
Never replay secrets or data for which access was revoked.

Evidence:
Retries, multi-instance concurrent requests, lost post-commit responses,
payload mismatches, permission revocation, integration faults, cleanup, recovery.

Owners:
API team manages profile and scope; data team ensures atomicity;
integration team handles duplicate delivery; operations manages reconciliation and lifecycle.
```

Idempotency keys provide value when they tie retransmissions to the same intent and are enforced with durable state and consistent arbitration. Security requirements must go beyond a header: protecting result access, binding payloads, defining committed effects, and preparing recovery when the system does not yet know whether an action occurred.
