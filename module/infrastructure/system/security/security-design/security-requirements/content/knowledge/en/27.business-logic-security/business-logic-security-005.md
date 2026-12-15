# Replay protection

## 1. Goal of Defending Against Replay Behavior

**Replay protection** is the capability to detect and handle the resubmission of a previously used request, message, or authorization evidence, in order to prevent creating unintended business effects beyond what was permitted.

A request may once have been completely valid: right user, valid signature, valid data, and valid permissions at the initial time. If resending that request still grants additional access, extends validity, or re-executes a sensitive operation, the system may suffer from a business logic flaw even without syntax or cryptographic errors.

In the **Business logic security** chapter, the requirement to protect is not merely "requests must not duplicate." What must be specified is:

> An authorized business intent must not produce additional effects when the same evidence or same operation is resubmitted outside permitted rules.

After this lesson, learners will be able to:

- Distinguish replay, retry, idempotency, and business state constraints.
- Choose deduplication scope, expiration, and context to bind.
- Write requirements to verify and consume evidence atomically.
- Link requirements to architecture, logging, concurrency testing, and recovery.

**Time thresholds and quantities in this lesson are specification examples, not default values for every system.**

## 2. Running Scenario: Access Grant Approval

### 2.1. Business Flow

A multi-tenant platform allows managers to approve tickets granting read access to a dataset. A tenant is an organizational boundary; data and permissions across tenants must be isolated.

A ticket must contain the grantee, resource, role, duration, and content revision. Before approving, the manager reviews the content and receives a single-use challenge issued by the server for that exact operation.

Example:

```text
Tenant:          tenant-12
Ticket:          req-81
Approval cycle:  cycle-3
Version:         7
Approver:        manager-9
Grantee:         user-31
Resource:        dataset-27
Role:            READER
Grant duration:  24 hours
```

The approval cycle is managed by the server. The client must not arbitrarily change the cycle ID to turn a resubmission into a new operation.

### 2.2. Potential Failures

After the initial approval, an old request is replayed. The system might:

- Create an additional grant record.
- Reset the expiration timestamp to "24 hours from now," unintentionally extending access.
- Resend the grant command to another service.
- Accept the same challenge for another resource or another ticket version.
- Create additional effects even though the request uses a new idempotency key.

Therefore, checking "whether a grant row already exists" is not necessarily sufficient. A repeated effect can be updating a timestamp, sending a command, or transitioning state, rather than necessarily inserting a new data row.

### 2.3. Invariants to Protect

In this example:

1. Each approval cycle of a ticket has at most one effective approval state transition.
2. Authorization evidence applies only to the exact confirmed tenant, approver, ticket, cycle, version, and content.
3. Resubmission must not extend grant duration or create additional effects.
4. When material content changes, old evidence no longer permits approving the new version.
5. Every decision must still satisfy current permissions and business rules.

OWASP emphasizes enforcing authorization server-side, controlling state transitions, and scoping evidence per operation. It also notes that uniqueness and expiration alone are insufficient if evidence can still be accepted multiple times. [Source: Transaction Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html).

## 3. Distinguishing Replay from Related Concepts

| Concept | Nature | Related Requirement |
| --- | --- | --- |
| Intentional replay | Resending old data or evidence to trigger unintended effects | Detect used, expired, or wrong-context evidence |
| Valid retry | Client resends due to lost response or transient error | Create no duplicate effects; provide result lookup |
| Idempotency | Multiple executions of the same operation do not multiply effects beyond one per contract | Stable key, matching content, durable state and outcome |
| Authentication | Proving identity or request source | A valid identity can still resend an old request |
| Authorization | Checking whether subject may perform action on resource | Permissions must hold at decision time |
| CSRF protection | Preventing forged requests via browser context | Does not automatically create a single-use evidence consumption mechanism |
| Business state check | Permitting only valid state transitions | Prevent swapping keys or nonces to re-execute the same intent |
| Rate limit | Limiting request rate | A single replay can still cause severe impact |

The server often cannot know for certain whether a duplicate request comes from an attacker or a client with network loss. The design should rely on permissible outcomes: returning existing state, rejecting used evidence, or requiring fresh confirmation without creating extra effects.

Idempotency does not replace authorization. Nor is an idempotency key a password allowing anyone who knows the key to read someone else's result.

## 4. Threat Model and Replay Protection Scope

### 4.1. Data That Can Be Replayed

Inventory the surfaces:

- APIs that mutate data or approve sensitive operations.
- Confirmation tokens, single-use links, and challenge responses.
- Signed webhooks.
- Messages redelivered by a broker.
- Inter-service commands.
- Operational replay or data recovery tasks.
- Requests cached temporarily at clients, proxies, or integration systems.

Sources may be legitimate users, retry bugs, compromised devices, leaked logs, or a faulty producer. Transport protection remains necessary, but does not eliminate an endpoint resending a request.

If an adversary compromises a signing key or credentials authorized to create new operations, they can mint fresh evidence. That risk goes beyond detecting old requests; it requires key protection, proper authentication, authorization, and business controls.

### 4.2. Dimensions of Scope

A deduplication identifier must have a clear scope. Example business key:

```text
(tenant_id, request_id, approval_cycle_id, operation_type)
```

An idempotency key may be scoped as:

```text
(tenant_id, authenticated_subject_id, operation_type, idempotency_key)
```

Challenge usage keys must bind to the server-issued challenge and stored context. Do not take client-declared tenant or subject as trustworthy.

Requirements must specify:

- Do multiple replicas share the same state?
- Can two deployment regions receive requests simultaneously?
- Do legacy APIs, admin APIs, and workers enforce the same constraints?
- Does rotating API keys or signing keys break the deduplication scope?
- Can restoring from backup resurrect already-used evidence?

An in-RAM "used nonces" store per node is insufficient to protect the whole system when requests hit different nodes or processes restart.

## 5. Control Layers Must Work Together

### 5.1. Authenticity and Integrity

Signatures or MACs can help verify source and protected components. A validly signed request can still be replayed intact.

RFC 9421 describes signature replay risks and combining signed component coverage, nonces, and timing information. Signatures are only as useful as the application's full verification policy. [Source: RFC 9421, Section 7.2.2](https://www.rfc-editor.org/rfc/rfc9421.html#section-7.2.2).

For signed APIs, the protocol profile must identify elements affecting meaning:

- Method and target destination, including meaningful path or parameters.
- Operation type and business object.
- Payload or content digest actually verified against the received body.
- Tenant, subject, or linkage to the verified key identity.
- Nonce, creation time, expiration, and protocol version information.

Do not merely verify a signature over a digest field while skipping computing and comparing the digest against the body. Do not trust an unprotected tenant header merely because other fields in the request are signed.

Proxy handling, path normalization, and content representation rules must be consistent. Use well-defined protocols and libraries rather than ad-hoc ambiguous string concatenation for signing.

### 5.2. Temporal Freshness

Timestamps or expirations help bound the window in which a request may be accepted. They do not prevent multiple replays within that window.

The specification must document:

- Authoritative time source.
- Maximum age and allowed clock skew.
- Rules for future timestamps.
- Inclusive or exclusive expiration boundary.
- Behavior when clocks cannot be trusted.

In the example challenge flow, the server sets issuance and expiration timestamps; the client must not extend them. A challenge is valid when server time at the decision point is strictly less than the expiration timestamp. At the exact expiration timestamp, it is rejected.

### 5.3. Uniqueness and Single Consumption

A **nonce** is a value used to distinguish a single exchange or evidence item. A nonce provides no protection merely by appearing in a request. The server must check which context it belongs to, whether it is still valid, and whether it has been used.

For server-issued secret challenges, policy might require at least 128 bits of randomness from a cryptographically suitable generator. Do not use predictable timestamps or sequence numbers as secrets. Randomness and single-use consumption are distinct requirements.

If the code merely performs:

```text
if nonce does not exist:
    execute
    store nonce
```

two concurrent requests can both pass the check. A unique constraint, conditional update, or equivalent coordination mechanism is required so only one party wins effective authority.

### 5.4. Context and Business State

A challenge must bind to the content the user confirmed. For an access grant ticket, this includes grantee, resource, role, duration, version, and approval cycle.

If the grantee changes from `user-31` to `user-72` or the role changes from `READER` to `ADMIN`, the old challenge must no longer be valid.

Once a ticket is approved, even a fresh nonce or fresh idempotency key must not approve the ticket again. This is a business constraint layer independent of duplicate request detection.

### 5.5. Idempotency to Support Safe Retries

Clients need a stable key for the same intent within the permitted retry window. The server stores a fingerprint of the business content and the corresponding outcome.

The fingerprint should include data that alters effects: ticket, cycle, version, grantee, resource, role, and duration. Metadata that can vary on retry, such as a fresh signature or fresh transport timestamp, should not alter the fingerprint of the same intent.

Fingerprint canonicalization rules must be versioned and unambiguous regarding data types. Reject JSON with duplicate keys or representations not accepted by the contract, rather than letting two parsers interpret them differently.

Same key and same fingerprint may return the prior state if the current caller is permitted to view it. Same key with different payload must be rejected, never silently updating the content bound to the key.

## 6. Specifying Challenge and Operation Lifecycle

### 6.1. Issuing a Challenge

Before issuing a challenge, the server must authenticate and verify permission to request approval. Content to be confirmed is fetched from server state, not solely from a client-sent copy.

The challenge must bind to:

```text
tenant + approver + request + cycle + expected_version
+ beneficiary + resource + role + duration
+ purpose + issued_at + expires_at
```

Context can be stored server-side or protected by a defined structure. If a self-contained structure only has a signature and expiration, a single-use consumption mechanism is still needed when business rules require it.

Issuing a challenge does not itself grant data access to the grantee. Effects occur only after a valid approval step.

### 6.2. Minimum States

```mermaid
stateDiagram-v2
    [*] --> ISSUED
    ISSUED --> CONSUMED: Valid approval and commit
    ISSUED --> EXPIRED: Expired
    ISSUED --> INVALIDATED: Related content or permissions changed
    ISSUED --> INVALIDATED: Failed attempt limit exceeded
    CONSUMED --> [*]
    EXPIRED --> [*]
    INVALIDATED --> [*]
```

This model assumes consumption and effect happen in the same transaction. If the architecture requires an in-progress state, durable state and recovery rules must be added. Do not clear an in-progress flag and allow re-execution when it is unknown whether the effect occurred.

### 6.3. When a Request Fails

The specification must distinguish:

- Failure before effect, with the transaction completely rolled back.
- Effect committed, but the response was lost.
- Unclear outcome due to cross-system failure.
- Data or permissions no longer valid.
- Invalid evidence due to guessing or tampered content.

Do not treat every HTTP error as "not executed." Clients need the old key or a lookup endpoint to distinguish outcomes.

In the example, full rollback of effects allows retrying with the same intent if the challenge remains valid and uninvalidated. Committed effects must be recognized via the outcome record and not re-executed.

Failed evidence attempts must be counted and limited per separate policy. Do not let unauthenticated requests arbitrarily consume someone else's challenge merely by knowing a public identifier.

## 7. Atomicity, Concurrency, and External Effects

### 7.1. Processing Path Within One Database

A design can use a transaction to bind changes:

- Idempotency record.
- Consumed challenge state.
- Ticket transition from `PENDING` to `APPROVED`.
- Granted access with fixed start and end timestamps.
- Business outcome and notification intent if applicable.

Conceptual logic:

```text
authenticate_current_caller()
validate_request_schema_and_transport_proof()
authorize_operation_or_result_lookup()

begin_transaction()
    lock_relevant_rows_in_defined_order()

    if matching_idempotency_result_exists():
        verify_same_fingerprint()
        return_existing_result_without_new_effect()

    verify_current_authorization_and_business_rules()
    verify_request_is_pending_for_expected_cycle_and_version()
    verify_challenge_binding_unused_and_unexpired()

    create_idempotency_record_with_unique_scope()
    consume_challenge_conditionally()
    transition_request_conditionally()
    create_grant_with_unique_business_operation()
    persist_result_and_outbox_if_required()
commit_transaction()

return_result()
```

This describes invariants, not directly runnable code. The design must handle contention, timeouts, and actual rollbacks per the chosen technology.

Permission or version checks outside the transaction can change before writing. Decisions must be bound to state protected at execution time, rather than checked only once at the start of the request.

### 7.2. Constraints Independent of Idempotency Key

Beyond the idempotency key, a unique constraint by business intent is required, such as:

```text
UNIQUE (tenant_id, request_id, approval_cycle_id, operation_type)
```

This constraint prevents creating multiple effects for one approval cycle when the sender changes the idempotency key. Conditional state updates must also prevent using stale versions or disallowed transitions.

A grant may have only one row yet still be extended multiple times. Therefore, fields such as expiration time must come from the initial commit result; retries must not recalculate from current time.

### 7.3. When Calling Another Service

If approval must subsequently call an external authorization system, "at most once" cannot be inferred from a local transaction.

The call intent can be stored in an outbox within the same transaction, then forwarded using a stable operation ID. The receiver must deduplicate effects by operation ID, or have a reconciliation protocol for unclear states.

If the provider does not support idempotency and outcomes cannot be reliably queried, the requirements must document the limitation and manual handling or compensation workflows. Do not endlessly retry after a timeout that may already have created effects.

### 7.4. Multiple Replicas, Multiple Regions, and State Store Outages

Replay protection state must guard every point capable of producing effects. If two regions both accept a challenge without sharing consumption state, two effects can occur.

For sensitive operations, options include an appropriately consistent store, a single authoritative processing region, or equivalent coordination. When state cannot be verified, do not execute anew under the assumption that the challenge is unused.

If restoring from backup loses consumption records while preserving external effects, old challenges may appear unused. Recovery procedures must reconcile business state and effect sources, not merely reload a nonce cache.

## 8. Retention Windows and Impact of Data Cleanup

There are three distinct durations:

| Duration | Purpose |
| --- | --- |
| Evidence lifetime | Limits the window in which evidence can be used for initial authorization |
| Idempotency window | Window supporting retries and returning old outcomes per contract |
| Business trail retention | Preserves completed operation constraints, audit, and prevents re-execution |

For example, a challenge expires in two minutes; the idempotency key supports retries for 24 hours. That does not mean after 24 hours the old cycle can be approved again.

When purging idempotency records, ticket state and effect constraints must still prevent re-execution. Expired challenges must be rejected even if detailed records were purged; do not treat "not found" as "unused and valid."

For nonces in signed requests, retention must cover the entire window in which the request remains acceptable, plus clock skew and declared synchronization mechanisms. Deleting nonces earlier while signatures remain valid reopens replay opportunities.

Do not reuse IDs of closed tickets or approval cycles. If data policies require deleting sensitive content, a minimal trail or identifier design that cannot resurrect operations may be needed; analyze separately so data is not retained beyond necessity.

## 9. Common Extension Cases

### 9.1. Webhooks and Message Redelivery

For webhooks, distinguish:

- Business event identifier.
- Delivery attempt identifier.
- Signature, nonce, and timestamp of the delivery attempt.

An event may be redelivered with a new signature or new timestamp. Deduplicating only by signature will not prevent reprocessing the same event.

Event identifiers must be protected by an authenticated source and scoped appropriately by issuer, subscription, or tenant. Do not let an unauthenticated party send a fake event ID beforehand to claim the deduplication record of a legitimate event.

Consumers must persist receipt and effects via a durable protocol. When a broker redelivers after commit but before acknowledgment, return processed status without creating additional effects.

### 9.2. Single-Use Tokens vs. Access Tokens

A token with an expiration or unique identifier field does not automatically become a single-use token. Single use requires state or an appropriate consumption confirmation protocol.

Standard access tokens may be designed for multiple requests. Do not apply single-use consumption rules to every token and treat them as the same requirement. Identify token type, purpose, and effects to restrict.

Replay protection on old evidence also does not guarantee the legitimate user wins a race against someone who intercepted the evidence. Single-use limits only bound valid uses per design; protect secrets and bind context to reduce unauthorized initial use.

### 9.3. Counters or Sequence Numbers

Sequence numbers can help detect stale messages, but require rules for concurrency, packet loss, out-of-order delivery, and state recovery.

Accepting only numbers strictly greater than the last value may falsely drop valid delayed messages. If using a replay-protection window, define window size, how received numbers are marked, and window expiration conditions. Do not arbitrarily apply a protocol mechanism to a business workflow with different semantics.

### 9.4. TLS Early Data

TLS protects transport, but HTTP sent in early data carries specific replay risks. RFC 8470 describes the issue and handling mechanisms for early data in HTTP. [Source: RFC 8470 — Using Early Data in HTTP](https://www.rfc-editor.org/rfc/rfc8470.html).

For the approval endpoint in this example, the policy is not to execute permission-changing operations from early data. Ensure early-data signaling is handled accurately through trusted proxies; clients must not self-declare headers to dictate security paths.

Transport-layer controls do not replace application-level deduplication invariants.

## 10. Sample Acceptable Requirements Set

### RP-001 — Scope and Effects

Every approval path, including public APIs, internal APIs, workers, and admin tools, must ensure one approval cycle produces at most one effective access grant effect.

Effects include creating the grant, setting the expiration timestamp, and emitting grant commands to other systems. Resubmission must not extend or duplicate any part of the approved operation.

### RP-002 — Challenge and Content Binding

Challenges are issued after authentication and authorization; contain at least 128 bits of randomness per example policy; and expire at most 120 seconds after server issuance.

Challenges bind tenant, approver, ticket, cycle, version, grantee, resource, role, duration, and purpose. Clients must not modify expiration or alter any meaningful field while reusing old evidence.

When material content changes, old challenges are invalidated. Nonexistent, consumed, expired, or wrong-context challenges must not create new effects.

### RP-003 — Time and Permission Checkpoints

Current permissions, ticket state, and challenge expiration are checked at the atomic decision point tied to the state transition, not only when the HTTP request starts.

The challenge must remain unexpired at that decision point; exact expiration time is rejected. Do not extend expiration because a request was queued or passed an earlier check.

If permissions, time, or consumption state cannot be reliably verified, do not approve anew. Provide stable responses and rejection-reason metrics rather than temporarily skipping checks to preserve throughput.

### RP-004 — Retries and Idempotency

The endpoint supports idempotency keys up to 128 ASCII characters per published format and a 24-hour result lookup window.

Same key within the same scope and same fingerprint must return status corresponding to the prior operation without creating new effects. Same key with different fingerprint must return a conflict error per contract.

The path returning old results is a lookup path, still requiring valid authentication and current read permissions to view the result. Consumed or expired challenges must not authorize further actions; returning old results does not extend the challenge or granted access.

If an in-progress request has no final outcome yet, return processing status or allow lookup per contract; do not start a parallel execution.

### RP-005 — Atomicity and Concurrency

Checking unused status, consuming the challenge, transitioning ticket state, creating local effects, and persisting the result must reside in the same transaction or a protocol with proven equivalent invariants.

With 100 concurrent requests across at least three replicas for the same approval cycle, only one state transition and one effect commit. This must hold whether requests share the same key or use different idempotency keys.

For failures after commit before response, resubmission must recognize the prior outcome. For full rollback prior to effects, retry policies must not leave unrecoverable orphaned consumed states.

### RP-006 — System Boundaries and Retention

Deduplication records apply across all replicas and execution paths. If two regions cannot coordinate to preserve invariants, only the authoritative region may create effects, or the operation must be rejected per incident policy.

Do not purge protective state while evidence may still be accepted. After the idempotency window expires, business constraints must still prevent re-executing the old cycle.

After restart, failover, and restore, used evidence must not be treated as fresh. Tests must include reconciling local and external effects if applicable.

### RP-007 — Errors, Limits, and Observability

The API uses stable application error codes for expired evidence, wrong context, idempotency conflict, unsuitable business state, and unavailable state store. HTTP mappings must be published; do not disclose state of other tenants or existence of challenges outside authorized scope.

Example policy limits at most five invalid evidence attempts for an authenticated subject's challenge before invalidating; issuing new challenges must also be rate-limited. Do not let anonymous requests arbitrarily burn quota on others' challenges.

Log replay rejections, fingerprint conflicts, concurrency contention, and state store errors. Do not log raw tokens, secrets, full challenges, or signatures that could be reused. Diagnostic events may be aggregated within budget, while mandatory audit must be persisted per separate policy.

## 11. Control Architecture and Test Evidence

### 11.1. Checkpoints

```mermaid
flowchart TD
    A[Client or producer] --> B[Authentication and integrity verification]
    B --> C[Schema and input limit validation]
    C --> D[Current permissions and tenant scope]
    D --> E[Transaction: lock, fingerprint, business state]
    E -->|Valid prior result exists| R[Return prior result per lookup permissions]
    E -->|Valid unused evidence| F[Consume and commit effects]
    E -->|Duplicate, expired, wrong context| X[Reject without creating effects]
    F --> O[Outbox if forwarding]
    O --> P[Receiver deduplicates by operation ID]
    B -.-> L[Budgeted audit and metrics]
    E -.-> L
    F -.-> L
```

Optimization order may vary, provided invariants are preserved. For example, input shape may be checked early to reduce cost; sensitive results must not be returned from an idempotency cache prior to authentication and authorization.

### 11.2. Acceptance Matrix

| ID | Requirement | Scenario | Outcome to Prove |
| --- | --- | --- | --- |
| T-01 | RP-001, RP-004 | Resend succeeded request with same key | No additional effects, grant expiration unchanged |
| T-02 | RP-001, RP-005 | Same intent with multiple nonces or new keys | Approval cycle invariant still holds |
| T-03 | RP-002 | Change tenant, grantee, resource, role, duration, or version | Old evidence does not apply to new content |
| T-04 | RP-003 | Just before, at, and after expiry; queued request past expiry | Decided at final checkpoint, not initial receipt time |
| T-05 | RP-004 | Same key with different fingerprint | Reject conflict, does not overwrite old operation |
| T-06 | RP-005 | 100 concurrent requests across multiple replicas | One effect commits; remaining requests run no new effects |
| T-07 | RP-005 | Process dies before commit, or after commit before response | Proper rollback or result lookup; consumption trail not lost |
| T-08 | RP-003, RP-004 | Revoke permissions after issuing challenge; read result as another identity | No unauthorized approval or result disclosure |
| T-09 | RP-006 | State store failure, network partition, failover | No uncontrolled acceptance path opened |
| T-10 | RP-006 | Idempotency cleanup, restart, and restore from old backup | Does not resurrect used cycle or challenge |
| T-11 | Webhook scope | Redeliver same event ID with fresh signature or delivery attempt | Creates no additional business effects |
| T-12 | Message integrity | Valid signature, but body mismatches digest, wrong target, or method | Rejected before effects |
| T-13 | Early data | Approval request sent over early data through proxy | Does not execute permission changes via prohibited path |
| T-14 | RP-007 | Flood new keys or guess invalid challenges | Limits effective; logs do not exhaust resources or leak evidence |

Counting HTTP success codes is insufficient to prove replay protection. Verify state transition counts, created grants, final expiration timestamps, outbox command counts, and effects at receivers.

Test records must capture policy version, topology, test identities, redacted inputs, timestamps, injected faults, and before/after states. Cross-check logs against committed data to detect requests that returned errors yet created effects.

## 12. Common Pitfalls and Maintaining Requirements

| Pitfall | Why It Is Insufficient | What to Add |
| --- | --- | --- |
| "HTTPS prevents replay" | Endpoints, producers, or retry paths can still resend | Application-level effect binding |
| "Valid signature means run it" | Old signatures may still be valid | Expiration, context, single consumption, and state |
| "Five-minute timestamp is enough" | Can replay multiple times within window | Nonce or appropriate deduplication |
| "Random nonce needs no storage" | Randomness does not prove unused status | Consumption state and atomic check |
| "New idempotency key means new operation" | Sender can change key to bypass constraints | Business keys and valid state transitions |
| "GET checks then POST executes" | State can change between the two steps | Re-check bound to effect creation time |
| "Expired cache TTL means fresh" | Can resurrect old evidence or intents | Independent expiration and business trails |
| "Webhook changed signature so not duplicate" | Same event can be re-signed | Stable event ID and trusted source |
| "HTTP error means not executed" | Commit may occur before response loss | Result lookup and unclear state handling |
| "Fallback to skipping checks on store outage" | Infrastructure outage becomes a security bypass | Defined rejection or safe coordination policy |

During analysis, list sensitive operations and invariants to preserve when requests or events appear repeatedly. Identify side effects such as extensions, notifications, and commands to other systems.

During design, lock down key scopes, bound content, expirations, atomic protocols, lookup permissions, and state-store failure behavior. Do not let legacy APIs or operational tools bypass the same invariants.

During implementation, manage configuration and canonicalization versions, server-side authorization, unique constraints at commit points, and reconcilable recovery data. Rotating signing keys must not erase history of effective operations.

During testing and operations, monitor rejected replays, conflicts, and long-running processing states. Use concurrency tests, mid-step faults, and recovery drills to prove outcomes; do not merely send the same request twice sequentially.

A complete replay protection requirement must connect **risk → business intent → evidence and context → expiration → atomic consumption → policy-compliant effects → test and recovery evidence**. This linkage helps the system support legitimate retries while preventing old evidence from granting extra permissions or unintended effects.
