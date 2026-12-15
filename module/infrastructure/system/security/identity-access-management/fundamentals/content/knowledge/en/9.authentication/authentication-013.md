# Authentication event

An IAM system does not merely need to know whether a user managed to log in. It must also answer: when did this authentication start, which methods were used, at which step did it fail, was a session created, and which components need the outcome. An authentication event is a structured record describing something that occurred during identity verification.

For example, “login request accepted”, “challenge issued”, “challenge verified”, and “authentication flow completed” are distinct events. Collapsing them into a single “login” line makes MFA bugs hard to spot, hinders incident investigation, and causes single-step successes to be mistaken for complete logins.

This lesson covers defining, producing, distributing, and consuming authentication events within IAM. The principles also apply to workload identity authentication, though subject types, methods, and transaction lifecycles must be modeled accordingly.

## 1. What does an authentication event describe?

An authentication event must carry clear enough semantics for other components to understand without parsing free-form messages.

Example:

> The authentication service verified the challenge for transaction `atx_7c91`, yet the transaction is not complete because policy still requires another step.

This record describes one authentication step. It does not claim a session was created, a token was issued, or the user is permitted to access resources.

Distinguish these concepts:

| Concept | Meaning | Example |
| --- | --- | --- |
| Command | Request for an action; may not be processed yet | `CompleteAuthentication` |
| Authentication event | Something that happened during authentication | `authentication.completed` |
| Authorization event | Something related to granting or denying permissions | `authorization.denied` |
| Session event | Something in the session lifecycle | `session.created`, `session.revoked` |
| Audit record | Record supporting traceability, accountability, and inspection | A record storing an auth outcome with its producing source |
| Metric | Aggregated value for system observability | Authentication failure rate over an interval |

An authentication event may be ingested into an audit store and used to compute metrics. However, a broker receiving an event does not mean it is durably stored in the audit archive; nor do aggregated metrics replace per-authentication records.

Access rights must still be decided on the actual request, the authenticated identity, and active policy. A historical success event is not sufficient proof to authorize a new request.

## 2. Units of observation: transaction, attempt, and step

Before naming events, clarify which unit the system is recording.

- **Authentication transaction:** an entire flow aiming to satisfy authentication requirements for a specific purpose.
- **Attempt:** one submission of data for verification within that transaction.
- **Step/challenge:** a part of the flow, such as checking a password or verifying device-based proof.
- **Session:** state created or updated after the system accepts the authentication result per design.
- **Step-up:** an additional authentication transaction for an action requiring higher assurance.

One transaction can contain multiple attempts. One wrong code attempt does not necessarily end the transaction. Nor does sending a challenge mean the user received or completed it.

Example:

```text
Transaction atx_7c91
  ├─ attempt_1: password verification succeeded
  ├─ attempt_2: additional step verification failed
  └─ attempt_3: additional step verification succeeded
       → transaction authentication requirements satisfied
       → create session per policy
```

Not every flow has two separate steps. A single authentication method can satisfy multiple requirements in one interaction. Thus, “two success events” is not how MFA is defined; outcomes must rest on method properties, verified evidence, and applied policy.

Token refresh runs in a different lifecycle and does not inherently involve fresh interactive user authentication. If the system emits events for refreshes, name them to reflect that activity instead of inflating “successful login” counts.

## 3. Building a consistent event vocabulary

No single naming set fits every product. What matters is that each name carries exact semantics agreed upon by producers and consumers.

An illustrative vocabulary:

| Event | Valid time to emit | What must not be inferred |
| --- | --- | --- |
| `authentication.started` | Server accepted and created an auth transaction | That the subject is verified |
| `authentication.challenge.issued` | System generated or issued a challenge | That the user received or answered correctly |
| `authentication.step.succeeded` | Evidence for one step was verified | That the entire authentication policy passed |
| `authentication.step.failed` | One step verification failed | That the transaction has definitely ended |
| `authentication.completed` | Server confirmed transaction meets auth policy | That all permissions or all tokens are valid |
| `authentication.failed` | Transaction ended with unsuccessful auth outcome | That the user definitely had malicious intent |
| `authentication.expired` | Transaction expired per time limit | That wrong credentials were submitted |
| `authentication.cancelled` | Transaction closed via supported cancellation flow | That a system error occurred |
| `authentication.step_up.required` | System determined step-up auth is required | That step-up has completed |
| `authentication.processing_error` | Unable to process step/transaction due to technical error | That user-submitted evidence was wrong |

These are illustrative names for an internal contract, not a mandate to rename vendor built-in events.

Distinguishing `failed`, `expired`, and `processing_error` separates guessing behavior, user abandonment, and infrastructure outages. If the verification service cannot reach its database, never record “wrong password”.

Systems must also define which events terminate a transaction. For instance, after `authentication.completed`, the same transaction must not transition back to awaiting a challenge. A subsequent step-up requirement should start its own transaction linked to the active session.

## 4. Who has authority to assert an event?

Event provenance matters as much as payload content.

A browser can report “user clicked login button”, but has no authority to assert `authentication.completed`. Only the service responsible for verifying evidence and deciding authentication outcomes may emit completion events.

In federated identity flows, external messages are not yet the target application's conclusion either. The authentication component must verify protocol evidence and bindings, then map the identity into the proper scope. Only accepted results become internal events at the matching trust level.

Example with an OIDC flow:

```text
Receive response from identity provider
  → verify response per protocol and trust config
  → determine identity and tenant from verified info
  → apply local authentication policy
  → confirm transaction outcome
  → emit internal event
```

Never copy a client-claimed `tenant_id`, `subject_id`, or outcome into a trusted record without source verification. Tenant may be established from controlled routing context before the subject is known; identity only attaches at the right assurance level after verification.

For workloads, the producer may be the component verifying service certificates or credentials. Distinguish the authenticated workload identity from the human operator who deployed that workload; those two subjects are not automatically identical.

## 5. Designing event data structures

An event should contain stable identification metadata alongside fields conveying that event type's semantics.

The example below represents completion of a user transaction:

```json
{
  "schema_version": 1,
  "event_id": "evt_8f9d2c01",
  "event_type": "authentication.completed",
  "producer": "iam-auth-service",
  "occurred_at": "2026-01-15T08:30:15.120Z",
  "recorded_at": "2026-01-15T08:30:15.135Z",
  "tenant_id": "tenant_north",
  "subject": {
    "id": "usr_4b72",
    "type": "human"
  },
  "authentication_transaction_id": "atx_7c91",
  "attempt_id": "attempt_3",
  "correlation_id": "corr_a29e",
  "sequence": 5,
  "outcome": "success",
  "context": {
    "purpose": "interactive_login",
    "client_id": "customer-portal",
    "methods": ["password", "totp"],
    "policy_id": "interactive-login",
    "policy_version": "7",
    "session_created": true,
    "session_audit_ref": "sar_e391"
  }
}
```

IDs in the example are illustrative identifiers, not credentials, and must never be used directly as session cookies.

### 5.1. Identification fields

**`event_id`** identifies a single recorded occurrence. When resending the same event after network errors, the producer preserves the same ID; generating a fresh ID per retry makes it hard for consumers to distinguish duplicates from new events.

**`authentication_transaction_id`** groups events belonging to one transaction. It differs from `event_id`: one transaction can emit many events.

**`attempt_id`** distinguishes attempts. Include this field only when the event ties to a concrete attempt; never fabricate an attempt ID for an expiration detected by a background job.

**`correlation_id`** connects traces across services. Client-supplied values must be validated or mapped to internal IDs rather than blindly trusting arbitrary, oversized, or log-injectable strings.

**`subject.id`** is a stable internal identifier within a clearly defined scope. It should not default to email, login name, or phone number.

**`session_audit_ref`** is an investigative lookup reference separate from cookies or tokens usable for access. Resolving it to session data must be access-controlled.

### 5.2. Time and ordering

`occurred_at` represents when the occurrence happened per the producer's clock. `recorded_at` represents when the producer durably recorded it per contract. Receivers can append `received_at` to measure latency while keeping original timestamps intact.

Timestamps help build timelines yet do not guarantee total ordering across machines. Clocks skew, and events can sit in queues before delivery.

If using `sequence`, specify its scope: for instance, monotonically increasing within a transaction and assigned atomically with transaction state updates. Never interpret one producer's sequence number as global system order. One state transition does not always correspond 1:1 with one event unless the contract specifies so.

### 5.3. Outcomes and context

`outcome` must align with event type. An `authentication.completed` event with outcome `failure` is contradictory data.

`methods` reflects methods actually verified during the transaction, not the list of methods enrolled on the account.

`policy_version` helps investigate which policy the system enforced. Avoid embedding full policy documents in every event, especially if they contain sensitive rules.

If including an assurance-level field, define the evaluation model and attesting source. Never stamp an assurance label merely because multiple steps or multiple log lines occurred.

## 6. What data must be excluded from events?

Events are commonly replicated to brokers, log stores, alerting systems, and archives. A secret logged once can spread to many stores with differing lifecycles.

Exclude from authentication events:

- Passwords, OTPs, recovery codes, or account recovery answers.
- Raw access tokens, refresh tokens, ID tokens, or authorization codes.
- Cookies, session secrets, API keys, private keys, and workload credentials.
- `Authorization` headers, full request bodies, or protocol responses holding sensitive data.
- Full URLs whose query strings carry tokens, verification codes, or unnecessary personal data.

Never hash passwords or OTPs and log them assuming it is safe. Low-entropy values can still be guessed and matched; logs are not a place to store secondary representations of secrets.

Data such as IP addresses, user agents, and device IDs help detect anomalies, yet need clear purpose, length limits, access controls, and suitable retention. Reduce granularity or use pseudonymous IDs when investigative needs still hold.

Pseudonymous IDs can still link a person's activity across events. They curb direct exposure without automatically making data anonymous.

For non-existent accounts, never fabricate `subject.id` from the entered login string. Depending on design, omit the subject field and retain only the transaction plus internal reason in a restricted store. If tracking account-probing campaigns is needed, design controlled correlation separately rather than broadcasting raw inputs to every consumer.

A pragmatic safeguard is **field allowlisting**: emit only approved fields into the schema. That is easier to control than serializing entire authentication objects and trying to scrub secrets afterward.

## 7. A typical success flow

The diagram below illustrates a system sharing a database between the transaction/session store and an outbox:

```mermaid
sequenceDiagram
    participant U as User
    participant A as Auth service
    participant D as State store and outbox
    participant R as Event relay
    participant B as Broker
    participant C as Consumer
    U->>A: Submit evidence for transaction
    A->>A: Verify and apply policy
    A->>D: Transaction: complete transaction, create session, write outbox
    D-->>A: Commit succeeds
    A-->>U: Return result and establish session
    R->>D: Read committed outbox records
    R->>B: Publish event with stable ID
    B->>C: Deliver event
    C->>C: Validate, process, and deduplicate
```

In this design, `authentication.completed` is committed in the same transaction that completes the flow and creates the session. If session creation lives in a separate system outside that transaction, define a different boundary: completed authentication must not implicitly assert the session already exists.

Illustrative handling:

```text
Verify evidence outside long transactions, if needed

BEGIN TRANSACTION
  Lock/check current transaction state
  Recheck validity, version, and anti-reuse conditions
  Confirm authentication requirements are met
  Update transaction to COMPLETED
  Create session or update session state in same store
  Insert authentication.completed event into outbox
COMMIT

Return response to client
```

Pre-transaction verification does not permit skipping concurrency checks. A challenge could expire or be consumed while verification runs. The system must enforce final conditions at acceptance time and guarantee two concurrent requests cannot both consume a single-use operation.

Never emit a success event before required state is durably persisted. If a transaction rolls back after an event fires, consumers might send login alerts or build risk profiles for an outcome that never took effect.

Conversely, the HTTP response can be lost after the transaction commits. In that case, the success event remains valid even if the user saw a network error. Client retries must follow transaction state and idempotency policy rather than creating another session or another completion event.

## 8. Durable writes and reliable delivery

### 8.1. The dual-write problem

Suppose a service executes two independent operations:

```text
1. Save session to database
2. Publish event to broker
```

If the process crashes between the two calls, the session exists while the event was never emitted. Reversing the order risks the broker holding a success event when saving the session fails.

Transactional outbox solves this boundary when business state and outbox rows share one database transaction. A separate relay process forwards committed records to the broker.

Outbox does not guarantee every consumer processes once. The relay may publish successfully and crash before marking sent; the next run re-publishes the same event.

### 8.2. Consumers must tolerate duplicates

A common model is at-least-once delivery paired with consumer-side deduplication.

Deduplication keys must align with the identity contract, for example:

```text
(tenant_id, producer, event_id)
```

If `event_id` is globally unique, the key can be simpler. Consumers must read these fields only after authenticating the sender and validating schema; a self-claimed producer field in payload establishes no trust.

For effects inside the same database:

```text
BEGIN TRANSACTION
  Attempt inserting event key into inbox with unique constraint
  If key already exists: finish as valid duplicate
  If new event: update projection or processing state
COMMIT

ACK after transaction commits
```

The inbox key and data update must share the transaction. Marking “processed” first and updating projections in a separate command risks losing the intended effect if a crash occurs in between.

For external side effects like sending email, database transactions do not span the email service. A downstream outbox plus target-service idempotency keys may be needed. Where targets lack idempotency, document duplicate possibilities and mitigate impact; never call the whole pipeline “exactly once” merely because the broker offers a flag.

Deduplication key retention must also exceed redelivery and replay windows. Pruning keys too early lets old events reprocess as new.

### 8.3. Late or out-of-order events

Consumers can receive `authentication.completed` before a step event due to differing paths. Pick handling based on purpose:

- Analytics systems can use time windows and adjust aggregates when late data arrives.
- Per-transaction projections can compare versions or per-scope sequence numbers.
- Alerting systems must distinguish live occurrences from historical data being replayed.
- Order-sensitive streams can partition by tenant and transaction while managing broker and producer limits.

Never let a late step event revert a completed transaction back to “pending”. Nor drop all late events: older events may still be needed for investigative timelines.

### 8.4. When delivery fails

Define retry schedules, backoff, buffer limits, and dead-letter handling. Invalid or unprocessable events can route to a dead-letter queue with alerts and reprocessing workflows.

Dead-letter queues still hold authentication data, so enforce access controls, retention, and payload hygiene like any other store.

A broker outage need not halt all logins immediately if the outbox can still persist durably and policy permits continuing. However, when the outbox fills or mandatory audit records cannot persist, enforce the defined policy for that operation type. Privileged operations can hold stricter rules than routine logins.

Never silently drop mandatory events just to “keep things running”, nor assume every telemetry stream must block authentication on failure. Design this trade-off upfront with clear operational indicators.

## 9. Using authentication events in IAM

### 9.1. Investigation and auditing

Events allow reconstructing a transaction: start, challenges, attempts, final outcome, and session linkage.

For useful timelines, preserve provenance, timestamps, schema versions, and outcome semantics. Letting users arbitrarily edit historical records weakens accountability. Separate write, read, update, and delete permissions to match the storage model.

TLS protects data in transit yet does not prove records remained unaltered after entering storage. If tamper-evidence is required, design suitable storage and verification controls.

### 9.2. Anomaly detection

A detection system can monitor:

- Many failed transactions targeting the same account.
- Many accounts probed from one source or source cluster.
- Surges in challenge requests with few completed transactions.
- Successful authentication after an unusual failure streak.
- Workloads suddenly using unexpected authentication methods or contexts.

These are analytical signals, not definitive attack verdicts. Users forgetting passwords, shared devices, and network changes can produce similar shapes.

If a consumer recommends locking an account or revoking sessions, route that action through an authoritative service that resolves the exact tenant/subject, checks current conditions, and prevents duplicates. Consumers should not mutate permission stores directly just because an event carries a severe-sounding reason.

### 9.3. Operational observability

Metrics must separate transaction counts from attempt counts. For example:

```text
Transaction success rate =
  Successfully completed transactions
  / Transactions reaching a terminal state in the defined observation set
```

Formulas must specify how expired, canceled, and technical-error transactions are counted. Comparing completions in one minute against starts in that same minute can skew results for transactions crossing minute boundaries.

Never use `subject_id`, `event_id`, IP, or transaction ID as general metric labels. Those fields create huge cardinality and spread identifiers; keep them inside access-controlled event stores for lookup when needed.

Beyond auth outcomes, track oldest outbox record age, consumer lag, dead-letter rates, and duplicate rates. An authentication system that “lets users log in” can still lose alerting visibility if its event pipeline backs up.

### 9.4. Notifications and user experience

Events can trigger new-login alerts, activity histories, or prompts to review sessions.

Consumers must deduplicate alerts, minimize notification details, and exclude credentials. A “new login” alert should not include cookies, tokens, or unnecessary technical addresses.

User-facing activity logs can show less detail than internal investigative archives. Internal failure reasons need not be returned verbatim to clients; preserve responses that avoid leaking account existence or auth configurations.

## 10. Protecting the pipeline and event stores

An event pipeline is part of the security system, not mere utility plumbing.

Producers must use service identities scoped to least privilege. Brokers should restrict which producers write to which streams and which consumers read them. Consumers must verify origin via infrastructure trust mechanisms rather than trusting a producer name inside JSON.

In multi-tenant systems, read authorization must bind to tenant scope. An event from tenant A must never leak into tenant B's dashboards, alerts, or account actions.

Input fields like user agent or client name need size caps and safe encoding on display. Structured logging separates data from log syntax, yet dashboards must still prevent rendering untrusted strings as executable HTML.

Retention limits should reflect data type and purpose. Do not assume brokers, logs, deduplication inboxes, and audit archives share identical retention. When deleting or downsampling data, account for replicas, dead-letter queues, and access across related stores.

Replaying events is also a privileged operation. Replaying history to rebuild projections should not automatically resend all emails or trigger mass account-lock actions. Provide replay context and per-consumer controls while preserving original event IDs.

## 11. Evolving schemas without breaking consumers

When schemas change, protect both historical records and un-updated consumers.

For example, adding an optional context field is usually more compatible than changing `subject.id` from a string to an object. Changing `authentication.completed` from meaning “auth policy passed” to “password matched” is a major semantic break even when JSON remains syntactically valid.

A contract should specify:

- Required fields, data types, sizes, and accepted value sets.
- How unknown values are represented: omitted field, `null`, or a defined sentinel.
- Uniqueness scope for IDs and scope for sequence numbers.
- How consumers handle new fields, unsupported event types, and unknown versions.
- Rules preserving identifiers and timestamps across retries or replays.

Never silently treat an unrecognized event as successful authentication. An analytics consumer can store it for later; a consumer driving sensitive actions needs safe-fail behavior aligned with the contract.

Schema validation catches only part of bugs. A syntactically valid payload claiming completion prior to policy checks remains logically wrong. Correctness starts where authentication state is decided.

## 12. End-to-end example: admin portal login

Suppose an admin portal requires a transaction to satisfy a step-up authentication policy before creating a new session.

| Step | Occurrence | Illustrative event | Transaction state |
| --- | --- | --- | --- |
| 1 | Server creates transaction | `authentication.started` | In progress |
| 2 | Primary evidence accepted | `authentication.step.succeeded` | Incomplete |
| 3 | System issues next challenge | `authentication.challenge.issued` | Awaiting evidence |
| 4 | Invalid challenge response | `authentication.step.failed` | Retry allowed per policy |
| 5 | Valid evidence and final checks pass | `authentication.step.succeeded` | Ready to complete |
| 6 | Transaction completes and session/outbox persist | `authentication.completed` plus session event if any | Completed |

Events in steps 5 and 6 may be written in the same transaction if required by design. The table separates semantics to avoid mistaking one valid proof for the full outcome.

Afterward, consumers can record timelines, update metrics, and send new-login alerts. When the user opens an admin screen, the app still validates the active session and resource permissions. Step 6's event does not replace authorization checks.

If the broker stalls temporarily, the outbox holds committed events for delivery. If the email consumer receives the same event twice, deduplication keys and designed send logic curb or prevent duplicate emails. If a step event arrives late, the timeline can append it without reverting the completed transaction back to pending.

If the browser response drops after step 6, the system still holds a completed transaction. User support and retry logic must consult that authoritative state instead of assuming a network error means authentication failed.

## 13. Common design mistakes

| Mistake | Consequence | Mitigation direction |
| --- | --- | --- |
| Client self-emits login-success events | Outcomes can be forged | Trusted producers emit after server decisions |
| Logging valid password as entire flow completed | Misses additional requirements | Separate step events from terminal events |
| Publishing event before commit | Consumers act on unpersisted results | Pair state with outbox or proper consistency mechanism |
| Generating new event ID per retry | Hard to deduplicate | Preserve the same event's ID across retries |
| Logging full requests or tokens | Secrets spread across stores | Allowlist and minimize from producer |
| Using timestamps for total ordering | Broken timelines or projections | Define ordering scope, versions, and late-data rules |
| Mixing wrong credentials with infra faults | Skewed alerts and stats | Separate auth outcomes from processing errors |
| Relying on old events to authorize new requests | Current permissions or session go unchecked | Check current state and policy at access points |
| Replays re-triggering all side effects | Duplicate emails, repeated account actions | Design replay modes and consumer deduplication |
| Monitoring only logins, ignoring pipeline | Lost alerts go unnoticed | Monitor outbox age, lag, and error events |

Authentication events are valuable when they preserve exact occurrence semantics, originate from authoritative sources, and follow reliable delivery paths. A sound design links steps into timelines, protects credentials and personal data, and enables consumers to handle duplicates, delays, and schema changes without corrupting IAM state.
