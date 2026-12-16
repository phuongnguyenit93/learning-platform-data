# Idempotency When Applying the Same Specification Multiple Times

In a desired-state system, operators describe the state the system needs to reach, such as a service having three replicas, an account being active, or a software package having to be installed. A controller reads the specification, observes the current state, determines the delta, and then performs changes to bring the system to the desired state.

Controllers typically run repeatedly: they can be woken up by events, run periodically, restart after crashes, or retry when an operation times out. Therefore, the same specification may be applied multiple times. **Idempotency** ensures that repeated applications do not cause unintended business state changes.

An idempotent operation can be executed multiple times while the final observed state remains the same as executing it once. However, it is necessary to clarify which state is being considered, which side effects fall outside that state, and whether the system guarantees the operation has completed. An API call timing out does not indicate that the server-side operation failed; it may have succeeded while the response was lost.

This article explains the meaning of idempotency in desired state, how to design safe re-runnable reconciliation loops, how to handle duplicate API requests and messages, limitations when side effects and concurrency exist, as well as testing and operational procedures.

## 1. What Is Idempotency?

In mathematics, a transformation f is idempotent if applying it twice to the same state produces no different result from applying it once:

\[
f(f(x)) = f(x)
\]

Here, x is the initial state and f is the operation. If setting a resource to the ACTIVE state, that operation can be idempotent: after the first call the resource is ACTIVE, and the next call keeps the ACTIVE state unchanged.

For example:

~~~text
set_status(resource, ACTIVE)
set_status(resource, ACTIVE)
~~~

The final resulting state is still ACTIVE.

Conversely, an operation that increments a counter is not idempotent:

~~~text
increment_counter(resource, 1)
increment_counter(resource, 1)
~~~

If the counter is initially 5, after two calls it is 7; after one call it is 6. Repeating the operation changes the result.

### 1.1. Idempotency Depends on the Observed State

An operation can be idempotent with respect to one part of the state while still producing side effects elsewhere.

For example, updating a resource to the same configuration may keep the stored configuration unchanged, yet the system still records an audit event on each incoming request. If you measure event count as well, two calls are no longer identical to one call.

Therefore, when calling an operation idempotent, clarify:

- Which part of the state must remain unchanged after repeated application?
- Are audit events, logs, or metrics considered out-of-scope side effects?
- Are external services called again?
- Is the result evaluated immediately after a single call or after controller convergence?

In desired state, the goal is usually that the state of the controller-managed resource eventually matches the target state. Logs of reconciliation runs, retry counts, or activity metrics may still increase.

### 1.2. Idempotency Does Not Mean No Changes

The first application can produce real changes. If desired state requires three replicas while currently only one exists, the controller must create two more replicas. The next application, once the system already has all three replicas, should not create more.

Idempotency describes behavior when repeating an operation under the same conditions; it does not mean the first call must be a no-op.

## 2. Idempotency in Desired State and the Reconciliation Loop

A desired-state specification describes the target state. The controller is responsible for comparing that state with the observed state and making necessary changes.

A reconciliation loop typically has the form:

~~~text
Read desired state
       |
       v
Observe actual state
       |
       v
Compute delta
       |
       v
Plan changes
       |
       v
Apply changes
       |
       v
Re-observe state
       |
       v
Converged yet?
   /          \
  No          Yes
  |            |
  v            v
Reconcile     Wait for next
again         event
~~~

For example, a specification requires a service to have three replicas:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
spec:
  replicas: 3
~~~

The controller observes only two replicas currently exist. It creates one more replica. If the next reconciliation pass runs again when three replicas already exist, the controller should not create a fourth replica. It only confirms that the state has reached the target.

The key point is that the controller must interpret the specification as a target state: the replica count must equal 3. If implemented as a command to increase the replica count by 3 on every run, the same specification would produce 2, then 5, then 8 replicas. That is a non-idempotent implementation.

### 2.1. Desired, Observed, and Actual State Model

Three concepts can be distinguished:

- **Desired state:** the state declared by the user or system to be reached.
- **Observed state:** the state the controller reads from resource management systems.
- **Actual state:** the real state of the resource at the moment of observation; in distributed systems, observed information may lag or be incomplete.

A controller should not assume a configuration write immediately means the resource is ready. For instance, the API accepted a Pod creation request, but the Pod is still waiting for an image or has not passed health checks.

The reconciliation loop must re-observe state after a change request is accepted. It can keep running until the resource meets readiness conditions or reports an error condition requiring intervention.

### 2.2. Reconciliation as Driving State Toward a Fixed Point

For a fixed desired state d, reconciliation can be pictured as a transformation \(R_d\) on the current state:

\[
R_d(R_d(s)) = R_d(s)
\]

This is the ideal design target when a reconciliation pass completes fully and dependent operations succeed. In practice, reconciliation may only partially execute due to timeouts, network errors, or unconverged state. In that case, multiple runs with the same d are expected to gradually bring the system to a fixed point consistent with d.

Therefore, distinguish:

- **Idempotent operation:** a repeated operation does not further change the considered state.
- **Convergent reconciliation:** subsequent reconciliation passes continue narrowing the delta and progressing toward the target state.
- **Retryable workflow:** a workflow that can resume after an error or interruption without creating duplicate business effects.

These three properties are related but not synonymous. A controller can converge to the final state yet still send emails multiple times along the way if emailing is not protected by a deduplication mechanism.

## 3. State-Setting Commands vs. Relative-Change Commands

An important way to design idempotent operations is to prefer describing target states over requesting relative changes from the current state.

### 3.1. Commands That Set Absolute Values

~~~text
set replicas = 3
set status = ACTIVE
ensure package version = 2.4.1
ensure user exists = true
~~~

These commands state what value the system needs to reach. When re-run, if the state is already correct, no further change is needed.

### 3.2. Commands That Increment, Decrement, or Append Elements

~~~text
increase replicas by 1
toggle status
append item to list
charge account by 100
create another copy
~~~

These commands describe a relative transition. Repeating them continues changing the state.

Not all relative operations are wrong. They may be necessary in a specific transaction or business command. However, if the system may retry after a timeout, a relative command needs an operation identifier or check mechanism so it is not executed twice.

### 3.3. Comparison Examples

| Requirement | Potentially idempotent design | Design prone to unintended duplication |
|---|---|---|
| Replica count | Set replica count to 3 | Increment by 1 |
| Account status | Set status to ACTIVE | Toggle status |
| Group membership | Ensure user U is in group G | Insert a new membership record every time |
| Software package | Ensure version 2.4.1 is installed | Run install command without checking state |
| Access permission | Ensure role R has permission P | Add duplicate grant or create a new grant record |
| Quota | Set quota to 100 | Add 100 |

If the business logic genuinely requires incrementing or adding, treat it as a command with its own identity and processing state. Do not assume a relative operation automatically becomes idempotent just because it is invoked by a declarative controller.

## 4. Distinguishing Idempotency from Other Properties

Several concepts are often confused with idempotency.

| Concept | Meaning | Relationship to idempotency |
|---|---|---|
| Idempotency | Repeating an operation causes no further change to the considered state | Direct property to design for |
| Determinism | Same input and context yield the same result | Supports predictability, but is insufficient to guarantee idempotency |
| Commutativity | Reordering operations does not change the result | Different from repeating the same operation |
| Atomicity | Operation or transaction is treated as completing entirely or not at all | Prevents half-baked states, but does not protect against duplicate requests |
| Exactly-once processing | Each message or request takes effect exactly once within a guarantee scope | Hard to achieve across systems; idempotency is usually the practical way to handle duplicates |
| Eventual consistency | Replicas or systems eventually converge when updates stop and propagation continues | Can be combined with repeated reconciliation |
| No-op | Call needs no state change | A case where state is already at target, not the full definition of idempotency |

### 4.1. Deterministic Does Not Mean Idempotent

A counter-increment function can be deterministic: given state 5 and an increment-by-1 command, the result is always 6. But applying it twice produces 7, so it is not idempotent.

Conversely, an operation setting status to ACTIVE may return different processing times or produce different logs, yet still be idempotent with respect to the status field.

### 4.2. Idempotent Does Not Mean Commutative

Setting status to ACTIVE twice is idempotent. However, setting ACTIVE then setting DISABLED produces a different outcome from setting DISABLED then setting ACTIVE. The two commands do not commute.

In controllers with multiple update sources, priority order, specification versions, or conflict policies must be defined. Idempotency of individual operations does not resolve conflicts between different specifications.

### 4.3. Atomicity Does Not Automatically Protect Against Retries

A transaction increasing a balance by 100 can be atomic: either the balance is increased once, or it does not change. Yet if the client does not receive the response and resends the transaction, the balance may increase a second time.

An idempotency key or a business rule with a unique key is needed to recognize a re-sent request.

### 4.4. Exactly-Once Must Usually Be Understood Within a Scope

In distributed systems, timeouts can prevent the sender from knowing whether the receiver processed a request. A message broker can redeliver a message, a worker can restart, or a request can be resent.

Instead of relying on an end-to-end "runs exactly once" promise across all components, systems typically design consumers to handle receiving messages multiple times while producing only one business effect per message ID. This guarantee still requires defining key storage scope, transactions, and target systems.

## 5. Idempotency in HTTP APIs

HTTP defines several methods with idempotent semantics. This helps clients and intermediaries know which requests may be retried per protocol semantics, though how the application implements them still matters.

### 5.1. PUT Typically Sets Resource State

For example:

~~~http
PUT /users/42/preferences
Content-Type: application/json

{
  "language": "vi",
  "notifications": true
}
~~~

The request describes the desired resource representation. Sending the same request multiple times should leave the resource in the same final state.

The server may still record access logs or metrics for each request. Side effects outside resource state do not alter the HTTP method's idempotent semantics, but must be accounted for if the application sends emails, charges fees, or emits events on each call.

### 5.2. DELETE Can Be Idempotent Even with Different Responses

~~~http
DELETE /users/42/sessions/old
~~~

The first call may delete the session and return 204. The next call finds the resource gone and may return 404. Responses do not need to be identical; what matters is that the deletion effect on the target state does not compound after the first call.

Idempotency is about the effect of an operation, not requiring every response to be byte-for-byte identical.

### 5.3. POST Typically Creates Resources or Executes Commands

~~~http
POST /payments
Content-Type: application/json

{
  "account": "A17",
  "amount": 100
}
~~~

If each POST creates a new transaction, resending it may create two payments. For financial actions or commands with side effects, APIs often need an idempotency key.

~~~http
POST /payments
Idempotency-Key: payment-order-2026-0042
Content-Type: application/json

{
  "account": "A17",
  "amount": 100
}
~~~

The server stores the key along with the processing result. If it receives the same key and same payload again, the server can return the stored result instead of executing the transaction again.

Behavior when the same key is sent with a different payload must be defined. Usually, the server should reject it because a key identifies a specific request; silently reusing a key for a new payload can cause serious confusion.

### 5.4. PATCH Depends on the Update Operation Type

A PATCH replacing a field with a fixed value can be idempotent:

~~~json
{
  "status": "ACTIVE"
}
~~~

However, an append or increment PATCH may not be idempotent:

~~~json
{
  "operation": "increment",
  "field": "retryCount",
  "by": 1
}
~~~

The method name alone does not guarantee every payload is idempotent. You must examine the update operation's semantics and the API contract.

## 6. Idempotency Keys for Requests with Side Effects

An idempotency key is an identifier generated by the client or obtained from an orchestration system to identify a business request. The server uses that key to detect duplicate requests.

A typical design includes these steps:

1. The client generates a stable key for a business operation.
2. The server checks the key within the account or endpoint scope.
3. If not present, the server records the request as in-progress and executes the operation.
4. The server stores the success result or continuation state.
5. If a request with the same key is sent again, the server returns the stored result or in-progress status.
6. If the payload differs from the request bound to that key, the server rejects or handles it per published policy.

### 6.1. Key Storage Table

Conceptual schema example:

~~~sql
CREATE TABLE idempotency_records (
    scope_id       VARCHAR(100) NOT NULL,
    idempotency_key VARCHAR(200) NOT NULL,
    request_hash   VARCHAR(128) NOT NULL,
    status         VARCHAR(30) NOT NULL,
    response_body  TEXT,
    created_at     TIMESTAMP NOT NULL,
    updated_at     TIMESTAMP NOT NULL,
    PRIMARY KEY (scope_id, idempotency_key)
);
~~~

The composite primary key prevents two requests with the same scope and key from creating two independent processing records. `request_hash` helps detect cases with the same key but different payloads.

This is a structural example, not a universal schema for all systems. You need to decide how much of the response to store, whether it contains sensitive data, key retention duration, partitioning strategy, and policies for handling in-flight requests.

### 6.2. Key Recording and Business Changes Must Be Consistent

If the server writes an idempotency record and stops before executing the action, a resent request needs to know whether it can resume or needs reconciliation. If the business action committed but the idempotency record was not saved, a retry may execute it again.

When both business data and the idempotency record live in the same database, they can be written in a single transaction. If the action involves external services, a database transaction cannot automatically cover that service. Dedicated protocols are needed, such as outbox, inbox, downstream idempotency keys, and reconciliation workflows.

### 6.3. Key Scope and Retention

A key must be sufficiently unique within the scope the server uses to detect duplicates. Determine:

- Is the key globally unique, per tenant, per account, or per endpoint?
- How long does the server retain the key?
- After the key expires, can a re-sent old request create a new side effect?
- Can old results be looked up by key?
- How are two concurrent requests with the same key coordinated?

If the key retention period is shorter than the window during which a client may retry, duplicates can occur after the record is deleted. For critical operations, long-term processing markers keyed by business ID may be needed instead of relying solely on short TTLs.

## 7. Consumers and Message Delivery May Receive Duplicate Messages

Message queue systems often favor at-least-once delivery in many configurations. When a consumer finishes processing but has not yet acknowledged, the broker may redeliver the message. Consumers must be able to handle duplicates.

Example message:

~~~json
{
  "eventId": "evt-9821",
  "type": "AccountActivated",
  "accountId": "A17",
  "version": 8
}
~~~

A consumer can use `eventId` to record processed messages.

### 7.1. Inbox or Deduplication Table

An inbox table can store message IDs:

~~~sql
CREATE TABLE processed_messages (
    consumer_name VARCHAR(100) NOT NULL,
    event_id      VARCHAR(200) NOT NULL,
    processed_at  TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
~~~

The consumer executes within a transaction:

~~~text
BEGIN

INSERT event_id into processed_messages
    if duplicate:
        do not apply business update
    else:
        apply business update

COMMIT
ACK message
~~~

The critical point is that recording the processed marker and applying the business update must be atomic in the same transaction when sharing a database. If the marker is recorded first and the process crashes before the business update, redelivery could be skipped even though the main effect never happened. If the business update happens first and the process crashes before recording the marker, redelivery could apply the update again.

If the consumer must call an external service, a local transaction does not cover that side effect. An idempotency key on the receiving service or a stateful workflow with reconciliation is required.

### 7.2. Event ID Differs from Aggregate Version

`eventId` identifies a specific message. Aggregate version identifies the state version of an entity.

For example, account A17 has version 8 and then version 9. A consumer can use version to detect stale or out-of-order events. Yet two messages with different `eventId`s both describing version 8 still require a deduplication or version-checking policy.

Timestamps should not be used as unique keys if clocks can skew or multiple events occur at the same timestamp.

## 8. Idempotency in Controllers and Desired-State Systems

A controller often receives many events for the same resource: creation, update, deletion, retry, or events from dependencies. It must reconcile based on the latest state rather than treating every event as a command that must execute once.

### 8.1. Ensure-Present and Ensure-Absent

Account management example:

~~~text
desired:
    user "service-reader" must exist
    role "reader" must be assigned
~~~

The controller can:

- Look up the user by a stable identifier.
- If it does not exist, create the user.
- If it already exists, update managed attributes.
- If the role is already assigned, do not create a duplicate grant record.
- If the role is missing, add the grant.

On re-run, the controller sees the user and grant already exist, so it creates no new records. For ensure-absent, the controller confirms the resource no longer exists and does not repeat unnecessary delete actions.

### 8.2. Stable Identifiers for Resources

To recognize the same resource across multiple applications, a controller needs stable identity keys, such as:

- Namespace and resource name.
- Tenant and external ID.
- Resource ID stored in state.
- Business key protected by a UNIQUE constraint.

If each apply generates a new random ID with no way to link back to the old resource, the controller may create duplicate resources instead of recognizing existing ones.

Identifiers must reflect the proper scope. A database name unique only within a tenant may need a composite key of `tenant/name`.

### 8.3. Managing Field Ownership and Avoiding Unintended Overwrites

In systems with multiple controllers or operators, multiple parties may update the same resource concurrently. A controller should clearly identify which fields it owns and which belong to others.

If every apply overwrites the entire resource using an old snapshot, the controller can wipe out valid changes made by another system. Field-scoped patches, server-side apply, merge strategies, or equivalent platform-appropriate mechanisms should be used.

Idempotency of a single controller does not resolve ownership conflicts. It only ensures that repeating the same intent within a defined scope creates no additional unintended changes.

## 9. Side Effects Outside Managed Resources

A controller may set resource state correctly while still generating duplicate side effects.

For example, every time a deployment is detected as ready, the controller sends a "Deployment succeeded" email. If reconciliation re-runs, the email may be sent again even though the deployment did not change.

Distinguish:

- **Desired resource state:** the target state of the resource.
- **Transition event:** an event describing a state change that just occurred.
- **Notification:** a message sent to people or other systems.
- **Audit record:** a trace recording an evaluation or action.

If a notification should only be sent when state transitions from not-ready to ready, the controller must detect the transition and record that a notification was sent for that version or generation. It should not send a notification merely because the current state is READY.

### 9.1. Only Trigger Side Effects on Valid Transitions

Before and after states can be compared:

~~~text
if previous.status != READY and current.status == READY:
    create notification command
~~~

However, if the controller crashes after sending the email and before saving the sent marker, the next run may still resend it. A stable command ID or an outbox is needed to record the notification intent and delivery state.

### 9.2. Transactional Outbox

If resource state and the event to publish reside in the same database, both can be written in one transaction:

~~~text
BEGIN

update resource state
insert outbox event with stable event_id

COMMIT
~~~

A separate publisher reads the outbox and sends events. If the publisher crashes after sending but before marking as sent, it may resend. The consumer needs to deduplicate by `event_id` or the receiving operation must be idempotent.

An outbox prevents losing events between database commit and publish, but by itself does not provide exactly-once delivery.

### 9.3. Irreversible Side Effects

Some operations like sending emails, sending SMS, processing payments, or triggering external workflows cannot be simply undone. Before calling them, verify:

- Is the event genuinely new?
- Is there a stable command ID?
- Does the receiving service support idempotency?
- On timeout, can status be queried by ID?
- Is there a reconciliation or manual handling procedure?

Non-repeatable side effects should not be placed directly inside a state calculation loop that may run multiple times.

## 10. Partial Failures, Retries, and Recovery

In practice, an apply pass can stop midway:

- Resource created, but status not updated yet.
- Database updated, but event not published yet.
- Request sent to an external service, but response lost.
- Some items in a list applied, while others failed.
- Controller restarted while an operation was pending.

Idempotency makes retries safer, but incomplete states and continuation logic still need to be defined.

### 10.1. Timeouts Are Uncertain Outcomes

Suppose a controller sends a request to create resource R. The server creates it successfully, but the response is lost. The controller sees a timeout and does not know whether the resource was created.

If the controller sends a new create command with a random ID, it may create R2 as a duplicate of R. If it uses a stable name or ID and an ensure-present operation, the controller can re-query the resource and continue from the current state.

A good strategy after a timeout is:

1. Do not assume the request definitely failed.
2. Re-read the resource state by its stable ID.
3. If the desired state is already reached, record success.
4. If not yet reached, continue with an operation that is safe to retry.
5. If state is unclear or conflicting, escalate to reconciliation.

### 10.2. Backoff and Retry Limits

Continuous retrying can overload a failing service. Controllers typically use exponential backoff and jitter to increase intervals between attempts, along with count or time limits.

However, exhausting retry attempts does not mean desired state was reached or the resource is unrecoverable. The system must report degraded, retry pending, or needs intervention status, continue monitoring, and not mark false success.

### 10.3. Distinguishing Transient Errors from Configuration Errors

For example:

- Timeouts or network errors may be transient.
- Missing permissions may require fixing configuration or granting access.
- Invalid schemas generally cannot be resolved by retrying the exact same request.
- Desired state conflicting with policy may require operator adjustment.
- A deleted referenced resource may require recreating it or updating references.

Retries should depend on error classification and current state. An infinite retry loop on the same configuration error only adds load and obscures the underlying issue.

## 11. Concurrency and Conflicts Between Multiple Applies

Two controllers or two requests can read the same stale state and concurrently try to update a resource.

For example:

1. Controller A reads replicas = 2, desired = 3.
2. Controller B also reads replicas = 2, desired = 4.
3. A writes replicas = 3.
4. B writes replicas = 4.

Each controller may be idempotent with respect to its own desired state, yet two different specifications are competing. The final state depends on conflict policy and write ordering.

### 11.1. Optimistic Concurrency and Versioning

A resource can carry a `version` or `resourceVersion`. The controller reads version V7 and submits an update conditional on the version still being V7. If another party already updated it to V8, the stale request is rejected and the controller must re-read and recompute.

This prevents blind overwrites from stale snapshots. It does not by itself decide which desired state takes precedence; ownership policies, generations, or source-of-truth rules still need to be defined.

### 11.2. Generation and Observed Generation

A specification can have a generation that increments whenever users change desired state. The controller records `observedGeneration` after processing that generation.

If `observedGeneration` is less than the current generation, the controller knows there is a newer configuration not yet processed. This helps distinguish which specification a reconciled status corresponds to.

Do not look only at READY status while ignoring generation. A resource can be READY for an old configuration while a new configuration has already been submitted.

### 11.3. Leases and Leader Election

Some controllers use leases or leader election to limit active processing of a resource scope to a single instance at a time. This reduces contention, but does not replace version checks or idempotency. Leases can expire, an old process may still be running briefly, or an in-flight request may still be executing.

Write operations still need protection via locks, versioning, or idempotency.

## 12. Idempotency in Declarative Tools and Models

Desired-state tools typically provide operations describing end states rather than step-by-step scripts. Yet actual idempotency still depends on providers, modules, scripts, and external services.

### 12.1. Configuration Management Tools

A task like ensuring a package version is installed can check state before installing. When re-run, if the package is already at the right version, the task needs no changes.

Conversely, a task that simply runs an install shell command every time without checking state may repeatedly download, write files, or restart services. When using shell commands, declare appropriate check conditions, markers, or idempotency mechanisms.

### 12.2. Infrastructure as Code

An infrastructure tool can compare declarative configuration against stored state and real resources. When there is no delta, the plan can indicate no changes are needed.

However, providers can have side effects, external resources can drift, state can be stale, or create operations can time out after the cloud already created the resource. Use stable identities, state refresh, import, or reconciliation per the specific tool.

Do not interpret "applying the same config file multiple times" as an absolute guarantee that no provider or API can ever create duplicate resources.

### 12.3. Kubernetes and Controllers

Kubernetes uses object specs to describe desired state, while controllers observe the cluster and reconcile. Applying the same manifest multiple times generally aims to maintain the same object configuration. However, multi-party managed fields, admission webhooks, defaulting, and other controllers can make observed state differ from the original text.

Distinguish updating the object spec from the workload being ready. A second apply does not necessarily leave every field in the entire cluster immutable; status, `resourceVersion`, events, and update timestamps can change.

## 13. Testing Idempotency

Testing must confirm that business effects do not multiply when the same request is executed again. Checking for a successful response alone is insufficient.

### 13.1. Post-Multiple-Apply State Testing

Given the same desired state d and initial state s:

1. Apply d once, record managed state s1.
2. Apply d again, record state s2.
3. Compare managed fields: s2 must be equivalent to s1.
4. Verify counts of resources, grants, reservations, or payments did not increase unexpectedly.
5. Verify whether side effects such as notifications were duplicated.

Define comparison to ignore fields that legitimately change, such as `lastObservedAt`, `resourceVersion`, or audit timestamps. Do not compare the entire object byte-for-byte if the system has dynamic metadata.

### 13.2. Fault Injection Testing

Simulate crash points:

| Failure point | What to verify |
|---|---|
| Before sending request | Retry executes operation once |
| After server execution but before response | Retry does not create duplicate resources or transactions |
| After DB write but before publish | Outbox still publishes event |
| After publish but before marking | Consumer deduplicates message |
| Mid-way through a multi-resource list | Subsequent run resumes from reached state |
| Two requests with same idempotency key | Only one business effect is produced |
| Same key with different payload | Request conflict is detected |
| Two competing desired states | Version/ownership policy handles correctly |

### 13.3. Property-Based Testing

General properties can be tested instead of just single examples:

~~~text
apply(desired, apply(desired, state))
    == apply(desired, state)
~~~

Compare only over the state portion the operation commits to manage. Generate diverse initial states, desired states, missing-resource cases, and partial failures to search for counterexamples.

For asynchronous controllers, also test convergence: when desired state stays constant, the system has sufficient retry opportunities, and dependencies eventually work, the managed state must progress toward the target state.

### 13.4. Testing Duplicates and Ordering

Beyond resending the exact same request, test:

- The same message delivered multiple times.
- Two different messages sharing the same command ID.
- Stale events arriving after newer events.
- Two different specifications managing one resource concurrently.
- Consumers processing the same key in parallel.
- An apply canceled while the server-side request is still running.

These cases test both idempotency and conflict/ordering policies.

## 14. Observability and Operations

To know whether a controller is idempotent and converging well, observe both resource state and reconciliation behavior.

Useful metrics:

- Reconciliation count per resource and generation.
- Ratio of reconciliations producing no changes.
- Retry counts and reasons.
- Version conflict error counts.
- Time from desired state change to convergence.
- Count of duplicate resources or deduplicated requests.
- Pending outbox events and age of oldest event.
- Duplicate consumer message counts.
- Number of decisions in partially applied or needs reconciliation state.

Logs should include resource ID, generation, operation ID, idempotency key, or event ID to correlate retries. Do not log sensitive data merely for investigative convenience.

A controller continuously reconciling with no changes can be normal when running periodic checks. However, if API call counts or side effects surge while desired state has not changed, there may be a state comparison bug, constantly changing timestamps, unstable patches, or non-idempotent operations.

## 15. Common Design Mistakes

- **Using increment/decrement commands for desired state:** every reconciliation creates additional changes.
- **Generating random IDs on each apply:** the controller fails to recognize existing resources.
- **Treating timeouts as definite failures:** the request may have been processed on the server.
- **Recording processed markers before business updates:** a crash can lose the primary effect while duplicates are ignored.
- **Applying business updates before recording processed markers:** a crash can cause redelivery to apply again.
- **Improperly scoped idempotency keys:** two distinct operations accidentally share a key, or a repeated operation goes unrecognized.
- **Allowing the same key with a different payload:** an old result may be returned for a request with different intent.
- **Expiring keys too early:** old requests retried after TTL can trigger side effects again.
- **Sending emails whenever status remains READY:** confusing current state with a new transition.
- **Assuming outbox yields exactly-once:** the publisher can resend and consumers still need deduplication.
- **Ignoring concurrency:** two controllers writing from stale snapshots can overwrite each other.
- **Overwriting the entire object:** changes from other controllers or operators can be lost.
- **Testing byte-for-byte over the whole object:** dynamic metadata breaks tests even when managed state is unchanged.
- **Marking convergence prematurely:** the API accepted the request, but the resource has not met readiness conditions.

## 16. Designing Re-runnable Apply Operations

1. **Define the managed state.** Specify clearly which fields and resources are the controller's responsibility.
2. **Choose stable identities.** Use resource IDs, `namespace/name`, or clearly scoped business keys.
3. **Describe target values.** Prefer ensure-present, ensure-absent, and set-value where appropriate.
4. **Compute deltas before writing.** If state is already right, avoid unnecessary business changes.
5. **Protect requests with side effects.** Use idempotency keys, unique constraints, or stable command IDs.
6. **Handle transactions and messages.** Record processing markers alongside business updates when possible; use outbox/inbox across system boundaries.
7. **Control concurrency.** Use appropriate versioning, generations, ownership, or leases.
8. **Re-observe after apply.** Confirm actual state meets conditions rather than relying only on request-accepted responses.
9. **Retry by error type.** Use backoff, limits, and reconciliation states for uncertain outcomes.
10. **Test repetition and partial failures.** Apply multiple times and simulate timeouts, crashes, duplicates, and concurrent updates.
11. **Monitor convergence.** Measure time to target state and alert when a controller loops without progressing.

## 17. Principles to Remember

Idempotency allows the same intent to be re-applied without producing unexpected business effects. In desired state, controllers should set resources to target values, use stable identities, observe current state, and apply only the necessary delta.

Idempotency of resource state does not automatically protect emails, payments, messages, or external side effects. Those operations require command IDs or idempotency keys, transactions, outbox/inbox, deduplication, and proper reconciliation workflows. Likewise, idempotency does not resolve conflicts between two different specifications; versioning, generations, and ownership policies are required.

**A specification can be applied multiple times; each reconciliation pass must bring the system closer to the target state without duplicating business effects.** To achieve that, clearly design the managed state, operation identity, side-effect boundaries, and failure recovery.
