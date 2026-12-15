# Secret rotation event

## 1. Objectives and real-world scenario

In a Privileged Access Management (PAM) system, changing a service account password inside the vault is not enough to complete a secret rotation. An application may still hold the old password in memory, its connection pool may keep creating connections with the old credential, and monitoring systems may only see a successful password-change operation.

A **secret rotation event** is an event notifying interested parties of a meaningful change in the secret rotation lifecycle. It helps related components know when to reload credentials, confirm version cutover, investigate failures, or collect audit evidence.

For example, a payment service uses a database account managed by PAM. After the new credential is verified and published for use, an activation event is emitted. Each instance of the service receives the notification, fetches the credential via an authorized channel, prepares a new connection pool, and switches traffic. The old credential is revoked only when cutover policy is satisfied, or revoked immediately under an approved incident response procedure.

After this lesson, learners can:

- Distinguish a rotation request, a rotation result, and a consumer signal confirming credential adoption.
- Design event payloads that carry no secret values.
- Handle duplicate, late, and out-of-order events without reverting the application to an old credential.
- Coordinate reloading, health checks, credential revocation, and evidence retention under least privilege.
- Determine actions to take when events are lost, consumers fail, or an old credential is suspected compromised.

## 2. What does an event express?

A request such as "please rotate this secret" is a **command**. A notification such as "a new credential has been published for use" is an **event**. Consumers must understand the exact semantics of each type rather than treating every message containing the word `rotation` as a reload signal.

The names below are illustrative conventions for this lesson, not a mandatory schema for any specific product.

| Message type | Meaning | Typical action |
| --- | --- | --- |
| `RotationRequested` | A rotation has been requested | Orchestrate work, check policies and approvals |
| `RotationStarted` | The rotation workflow has begun | Track progress; do not ask applications to use the new credential yet |
| `CandidateValidated` | The candidate credential passed defined checks | Prepare to publish per policy; do not treat as active yet |
| `SecretActivated` | The new credential has been published for consumer use | Consumers check authoritative state and reload if needed |
| `SecretApplied` | A specific consumer confirms switching to the new version | Record convergence, support revocation decisions |
| `PreviousCredentialRevoked` | The prior credential has been invalidated on the target system | Correlate evidence, detect consumers still using old version |
| `RotationFailed` | A rotation stage encountered an error | Alert and handle according to actual state |

`SecretActivated` does not prove every consumer has updated. `SecretApplied` from one instance does not prove the entire cluster has updated. `PreviousCredentialRevoked` does not automatically prove login sessions already opened with the old credential were terminated.

Clearly define the word "completed": completing the change at the source, completing consumer cutover, or completing both revocation and reconciliation. With only a generic `SUCCESS` status, operations teams cannot easily tell which part of the workflow is missing.

## 3. Components and trust boundaries

An integration model comprises five responsibility groups:

| Component | Responsibility | Required permissions |
| --- | --- | --- |
| Rotation controller | Executes steps to change and validate credentials | Rotation permissions scoped to exact accounts, secrets, and environments |
| Secret store and authoritative state | Holds credentials, versions, and activation metadata | Enforces per-workload read/write policies |
| Broker or event channel | Delivers metadata to subscribers | Publish/subscribe scoped by topic and resource boundaries |
| Application consumer | Fetches authorized credentials, cuts over usage, and reports outcome | Reads exact secret via workload identity; no rotation permission needed |
| Audit and monitoring system | Persists trails, detects slow convergence and anomalies | Reads required metadata; does not implicitly read secrets |

The broker is not a password distribution channel. Events carry only identifiers and metadata needed for consumers to decide whether to inspect the authoritative source. Secret values travel over separately authenticated and authorized retrieval channels.

A consumer may be allowed to subscribe to events for a group of resources while only authorized to read one specific secret. Permission to listen to events must not turn into permission to read every path named in payloads. Consumers must validate resources against pre-provisioned configuration and policy.

## 4. Rotation lifecycle and when to emit events

A workflow can be described by these states:

```text
REQUESTED
   -> PREPARING
   -> CANDIDATE_CREATED
   -> TARGET_UPDATED
   -> VALIDATED
   -> ACTIVATED
   -> CONSUMERS_CONVERGED
   -> PREVIOUS_REVOKED
   -> CLOSED
```

This is a conceptual model. Exact step ordering depends on target system capabilities. When a target accepts only one password at a time, changing the password may invalidate the old password immediately before consumers can update; one cannot conjure an "overlap window" merely by editing vault metadata.

Conversely, a target may permit two credentials, two alternating accounts, or an equivalent mechanism. Then the new version can be created and validated first, consumers cut over, and the old version revoked. This capability must be verified on the target, not inferred from the vault supporting multiple versions.

The activation event should be emitted only after the activation state is durably persisted and defined conditions are met. Do not emit an "activated" notification immediately upon generating a random string.

```mermaid
sequenceDiagram
    participant R as Rotation controller
    participant T as Target system
    participant S as Secret store and metadata
    participant B as Event channel
    participant C as Application consumer
    R->>T: Provision new credential per target capability
    R->>T: Verify login and required permissions
    R->>S: Durably persist activation state
    R->>B: Publish SecretActivated, metadata only
    B-->>C: Deliver event, possibly duplicated or delayed
    C->>S: Read authoritative state and authorized credential
    C->>T: Prepare and validate new connection path
    C->>C: Cut over usage per current version
    C-->>B: Acknowledge message processing
    C-->>R: Report SecretApplied over authenticated channel
    R->>T: Revoke old version when policy permits
```

For targets supporting only a single credential, the diagram above does not promise zero-downtime operation during password replacement and consumer cutover. The workflow must include coordination mechanisms, retry capability, and an appropriate disruption budget—or alter the account design if higher availability is required.

## 5. Designing secret-free payloads

An illustrative activation event:

```json
{
  "schemaVersion": 1,
  "eventId": "evt-demo-8042",
  "eventType": "SecretActivated",
  "source": "pam-rotation-controller",
  "environment": "production",
  "secretResourceId": "secret-payment-db",
  "activationRevision": 42,
  "activeVersionId": "version-b",
  "previousVersionId": "version-a",
  "rotationId": "rot-demo-117",
  "correlationId": "change-demo-208",
  "occurredAt": "2026-04-12T08:30:00Z",
  "publishedAt": "2026-04-12T08:30:02Z",
  "reason": "scheduled",
  "producerIdentity": "workload-pam-rotator"
}
```

IDs in the example are dummy data. Key fields to specify in the integration contract:

- `eventId`: identifies an event to detect duplicate delivery. A producer generating a different event ID for the same business outcome can still happen, so consumers should not rely solely on this field.
- `secretResourceId`: stable resource identifier to check against the allowed list. No need to use vault paths that expose internal structure.
- `activationRevision`: monotonically increasing sequence number issued per secret by the authoritative state source. This is an illustrative design convention, not a default property of every vault.
- `activeVersionId`: credential version identifier. Do not compare version IDs lexicographically to infer which version is newer.
- `rotationId`: groups steps belonging to one rotation run. `correlationId` links to the related change, incident, or business flow.
- `occurredAt` and `publishedAt`: help measure latency; wall-clock timestamps and arrival order cannot replace authoritative activation order.

Do not place passwords, private keys, tokens, connection strings with credentials, old/new secret contents, or URLs with bearer tokens in payloads. Nor should you include raw password hashes for "safe comparison"; that can create extra material aiding password-guessing checks and is unnecessary for version identification.

Metadata can still be sensitive: admin account names, environments, and rotation schedules reveal system topology. Limit subscribers, retention, replay rights, and log viewing permissions accordingly.

## 6. Reliable event publishing

### 6.1. The gap between state updates and publishing

The following two operations do not automatically form a single transaction:

```text
1. Record that the new credential is active.
2. Publish SecretActivated.
```

If the process stops between the two steps, the credential is active yet consumers receive no event. If published before commit, consumers may receive a notification for a change that does not exist yet or ultimately fails.

When the controller manages business state in a transactional database, a **transactional outbox** can be used: the same transaction writes the activation state and the event record to emit; a separate publisher reads the outbox, retries publishing as needed, and marks it sent. The publisher can still send duplicates if it stops after publishing but before recording the result.

An outbox only guarantees atomicity among writes within that same database transaction. It does not automatically make changing the password on the target, writing to the vault, and writing to a separate database an atomic transaction. Those boundaries require a durable state machine, verification of actual outcomes, and idempotent recovery workflows.

If the secret source emits events via a built-in mechanism, understand its delivery contract, retries, retention, and state-querying capabilities. Do not assume you can add an outbox inside an external service you do not manage.

### 6.2. Designing for at-least-once delivery

A practical design should tolerate receiving the same rotation outcome multiple times. Consumers persist business processing markers and execute idempotent operations. Broker acknowledgement proves only that the message was processed under the consumer's contract; it is not evidence that the entire fleet has switched credentials.

Producers need mechanisms to detect and re-emit unsent records. Consumers need periodic reconciliation because events can exceed retention, suffer misconfigured subscriptions, or be missed during deployments.

## 7. Consumer algorithm: treat events as signals to inspect

Consumers should not take a naive approach like:

```text
Receive event -> fetch version in event -> replace current credential.
```

An old event replayed after a newer rotation will cause that approach to revert to an old version. A safer approach is to use events to trigger checking authoritative state.

### 7.1. State to track

For each `(consumer, secretResourceId)` pair, you can persist:

| Field | Purpose |
| --- | --- |
| `appliedRevision` | Revision actually applied by the consumer |
| `appliedVersionId` | Version bound to the currently used connection config |
| `processingState` | Distinguishes preparing, succeeded, and needs retry |
| `lastSuccessAt` | Measures update latency and detects left-behind consumers |
| `lastFailureCategory` | Aids troubleshooting without storing credentials |

Persisted state must be paired with runtime verification. When a process restarts, a record saying "applied revision 42" does not mean the new connection pool already exists in the newly started process. Startup must reload current state and establish connections before accepting traffic needing that secret.

### 7.2. Illustrative processing flow

The following is behavioral pseudocode, not a specific product API:

```text
handle(event):
    validate_schema_and_trusted_origin(event)
    require_resource_in_consumer_allowlist(event.secretResourceId)

    serialize_refresh_for_this_consumer_and_secret:
        desired = read_authoritative_active_metadata(event.secretResourceId)

        if runtime_is_ready_for(desired.activationRevision):
            acknowledge_message(event)
            return

        candidate = prepare_runtime_with_authorized_secret(desired.versionId)
        validate_candidate_access_and_health(candidate)

        current = read_authoritative_active_metadata(event.secretResourceId)
        if current.activationRevision != desired.activationRevision:
            dispose_candidate(candidate)
            schedule_refresh_again()
            keep_message_retryable()
            return

        switch_runtime_with_revision_guard(candidate, desired.activationRevision)
        persist_applied_state(desired)
        record_application_result_without_secret(desired)
        acknowledge_message(event)
```

Secret retrieval, connection preparation, authentication, and state persistence must all have timeouts. On error, the consumer must not record the revision as applied or report success simply because it received the message.

Re-reading metadata before switching narrows races with another rotation, yet does not create a distributed transaction between the vault and runtime. Serialize refreshes, verify revisions at the switch step, and run a reconciliation loop to keep converging if the authoritative source changes right after the final read.

`switch_runtime_with_revision_guard` must prevent a slow older refresh task from overwriting newer configuration within the same consumer. Use a single-threaded refresh coordinator or compare-and-set on runtime revision. If multiple processes control shared state, an expiring lease lock alone is insufficient to stop an old process from continuing to write; an ownership/fencing mechanism checked by the target state receiver is required.

### 7.3. Handling duplicates, out-of-order delivery, and replays

Suppose a consumer already applied revision 42 and then receives a notification for revision 41. The consumer checks authoritative metadata, sees revision 42 is active, and acknowledges the stale message without loading credential 41.

If a consumer receives revision 44 before revision 43, the goal is to converge to the current state confirmed by the authoritative source, not necessarily to apply every intermediate version sequentially. Audit events are still retained as required; optimizing runtime updates does not mean erasing history.

If rolling back to a prior credential value is required and permitted by policy, the activation change must be recorded as a new, higher revision. Never decrement `activationRevision` to represent a rollback, because consumers may treat it as a stale event. A credential suspected of compromise is not a valid rollback candidate simply because it used to work well.

## 8. Credential reload and connection pools

Updating a password variable does not guarantee the connection library is using the new password. Determine when credentials are read: at startup, per new connection, through a secret agent, or in a separate cache.

For applications using connection pools, a cutover workflow may include:

1. Fetch the authorized credential for the current version using the application's workload identity.
2. Build a candidate pool with appropriate resource limits, avoiding doubling connection counts beyond target capacity.
3. Verify login and minimal health checks; never use a real business write statement as a generic test.
4. Route new connection acquisitions to the candidate pool under the verified revision.
5. Let in-flight tasks on the old pool finish within a defined timeout, then close the pool and release resources.
6. Report adoption outcome with consumer ID, version/revision, timestamp, and outcome category.

Already-open connections may stay alive after a password changes, depending on the target system. Therefore, a health check that merely borrows an old connection does not prove the new credential works. The check must genuinely establish a new authentication path when verifying credentials.

Overlap durations, drain times, and revocation deadlines must be coordinated. If a target allows two credentials, still bound how long the old one is kept and who may extend it. If the target allows only one credential, keeping the old pool does not guarantee new connections opened from that pool will still succeed.

For processes that read secrets only at startup, the event handler may request a controlled rollout instead of an in-place reload. Deployment permission is a separate privilege; do not grant it indiscriminately to every subscriber just to handle rotation.

## 9. Revocation, deadlines, and emergency scenarios

In scheduled rotations, revocation decisions can rely on required consumers having converged, maximum transition time, and target state. "No more errors seen" does not equal "every consumer has switched." Maintain an expected consumer inventory, including infrequently running batch jobs, ephemeral instances, and scheduled tasks.

A plain percentage threshold can hide critical consumers: 99 updated instances while one privileged admin task remains un-updated is still a substantial risk. Policy must specify which consumers require confirmation, how terminated instances are handled, and how unscheduled jobs are checked.

When a credential is suspected compromised, the objective may shift to blocking unauthorized access as soon as possible. Incident response may demand invalidating the old version before all consumers converge, accepting service impact under an approved decision. Never extend overlap on your own to preserve availability in this scenario.

Changing a password also does not guarantee terminating all login sessions, tokens, or temporary rights issued earlier. For each target, identify additional objects requiring revocation. Those steps need their own permissions, audits, and must not be inferred as complete from a secret-change event.

## 10. Retries, poison messages, and reconciliation

| Scenario | Handling approach |
| --- | --- |
| Metadata or secret temporarily unreachable | Bounded retries with backoff and jitter; keep unapplied state |
| New credential fails authentication | Do not report success; retain or stop runtime per policy and alert controller |
| Consumer lacks secret read permission | Classify permission error; check identity and policy, do not self-expand permissions |
| Event has unsupported schema | Quarantine per contract, alert, and retain enough metadata to resolve |
| Event references resource outside allowlist | Reject processing; log necessary metadata for investigation |
| Another rotation arrives while preparing pool | Discard outdated candidate and re-check authoritative state |
| Consumer starts after event retention expired | Read current state at startup; do not depend entirely on replay |

A persistently failing message may move to a dead-letter queue (DLQ) after processing limits. Moving to a DLQ does not put the consumer into the applied state. Alerts, accountable owners, and replay procedures after fixing root causes are required.

Do not retry indefinitely at high frequency when errors stem from permissions or schemas. That increases load, causes alert noise, and can trigger account lockouts at the target. When replaying a large batch, limit concurrency so all instances do not hit the vault and open new connections simultaneously.

Reconciliation compares authoritative state with runtime and applied records on a cadence matching revocation requirements. This cadence needs jitter across instances. It does not necessarily perform a new rotation; its purpose is detecting and fixing consumers that missed prior rotations.

## 11. Security controls for the event channel

Consumers must trust the publisher via platform mechanisms: identity, publish policies, TLS, and subscriber controls. If the architecture uses message signing, verify signatures and manage corresponding keys; a self-asserted `producerIdentity` field in JSON does not prove producer identity.

Controls must tie to concrete risks:

- Restrict publishers so an ordinary application cannot spoof `SecretActivated` for an administrative account.
- Isolate topics, queues, and environments so test notifications cannot affect production consumers.
- Validate schema, size, event type, and resource identifier before fetching secrets.
- Never use an arbitrary URL in a payload as the address to fetch credentials. Map resource IDs via authorized configuration.
- Restrict replay rights and DLQ read access because metadata also describes sensitive resources.
- Use separate identities for the rotation controller, publisher, and consumer; avoid one shared administrative token.

A spoofed event might not obtain secrets yet still trigger continuous reloads and service disruption. Therefore, beyond authorization, rate-limit refreshes and coalesce requests for the same secret where possible, while still ensuring convergence to the current revision.

## 12. Observability and audit evidence

A rotation must link trails from request to revocation without logging secrets. At minimum, retain `rotationId`, resource ID, revision, acting identity, state timestamps, validation results, and related change or incident IDs.

For consumers, record instance/workload identity, applied revision, timestamp, outcome, and sanitized error categories. Consumer self-reports are one evidence source; when higher assurance is needed, combine with independent checks or target-side authentication data.

Useful metrics include:

| Metric | Question answered |
| --- | --- |
| Publish latency | How long from durable activation to placing the event on the channel? |
| Convergence latency | How long does a consumer take to actually apply the current revision? |
| Non-converged consumers | Which required workloads are still on old versions or unknown? |
| Post-rotation auth errors | Are consumers failing to reload or does the new credential have wrong permissions? |
| Outbox and DLQ record age | Are unsent or unprocessed events exceeding time limits? |
| Old credential remaining validity | Does revocation meet policy timelines? |

Do not use unbounded event IDs, rotation IDs, or secret IDs as high-volume metric labels if it causes time-series cardinality explosions. Keep granular details in controlled logs or traces and aggregate metrics along appropriate dimensions.

Retention periods, read access, and integrity protection of evidence must serve real audit policies. Saving only a single line saying "rotation successful" without linking versions and consumers is insufficient to prove cutover occurred.

## 13. Example progression and out-of-order failures

Suppose the payment application's service account supports a verified credential-overlap mechanism. Consumers are using revision 41; a rotation publishes revision 42.

| Time | Event / situation | Expected outcome |
| --- | --- | --- |
| T0 | Target and secret store reach activated state for revision 42 | Producer durably writes state and need to emit event |
| T1 | Instance A receives event 42 twice | A maintains one active refresh flow; duplicate does not revert to old version |
| T2 | Instance B temporarily cannot read secret store | B does not report applied; controlled retries occur |
| T3 | A subsequent rotation publishes revision 43 | Authoritative source shows revision 43 is active |
| T4 | B receives event 42 again | B checks authoritative source and moves to 43, without trying to apply 42 |
| T5 | A receives event 43 then receives replayed event 41 | A converges to 43 and ignores downgrade to old version |
| T6 | Required consumers converged and policy allows | Controller revokes credentials no longer permitted to remain |

If B sets a "saw event 42" state and stops retrying after a secret read failure, the workflow will leave this consumer behind. "Received" and "applied" markers must be kept separate.

If a batch job did not run during T0–T6, it cannot be assumed updated merely because no authentication errors occurred. The job must read current state when it starts, or be checked via an approved proxy mechanism.

## 14. Design exercise

Consider an application with three online instances and one end-of-day batch job. Each consumer has its own workload identity; database credentials are managed by PAM. Design the event contract and reload flow without using real passwords in the exercise.

Execute in an authorized model or test environment:

1. Clearly define which state allows emitting `SecretActivated` and who is the authoritative source of revisions.
2. Write a metadata-only payload alongside an allowlist rule for resource IDs.
3. Describe how consumers start up, build a new authentication path, and report adoption.
4. Simulate the same event delivered twice, an old event arriving after a newer event, and a secret read timing out.
5. Simulate a consumer stopping after switching pools but before recording the result; upon restart it must rebuild runtime from current state and handle replays safely.
6. Specify how to check the end-of-day job before revoking the old credential, plus the maximum deadline if the job does not respond.
7. Build an evidence table for rotation requests, activations, per-consumer adoptions, and revocations.

The expected outcome is a flow resilient to duplicate delivery and lost messages, never using events to carry secrets, and never equating successful publishing with fleet-wide credential cutover.

## 15. Design flaws to recognize

| Flaw | Consequence | Correction |
| --- | --- | --- |
| Sending new credentials inside events | Secrets copied into brokers, logs, and DLQs | Events carry metadata only; retrieve via authorized channels |
| Reloading immediately upon `RotationStarted` | Consumers use unverified or inactive versions | Process only activation states matching contract |
| Marking applied before verifying connectivity | False convergence reports, premature revocation | Record success after runtime switches and checks pass |
| Comparing version IDs as strings or event timestamps | Out-of-order events can cause version downgrades | Use authoritative revisions or equivalent state mechanisms |
| Trusting broker delivers exactly-once end-to-end | Misses failures between side effects and acks | Design idempotent operations and reconciliation |
| Keeping old credentials indefinitely on consumer failure | Extends usability of credentials needing revocation | Enforce deadlines, owner decisions, and exception handling |
| Auto-rolling back to suspected compromised credential | Restores attacker's access path | Generate clean credentials and follow incident procedures |
| Checking only already-open connections | Fails to prove new credential authenticates | Test a new authentication path matching target |

A complete secret rotation event integration must link three things: the authoritative source publishes the current credential, consumers actually transition to that state, and credentials no longer allowed are revoked per policy. Events coordinate these steps; authoritative state, access controls, and verifiable evidence determine the real outcome.
