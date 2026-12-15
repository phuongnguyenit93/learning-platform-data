# Replay interface

A replay interface is an API, operational tool, or administrative feature that selects stored messages and instructs the system to re-emit them for reprocessing. It is commonly used when consumers fail, a bug fix must be applied to historical data, synchronization pipelines are interrupted, or state needs rebuilding from event history. Replay can be a legitimate and necessary operation, yet it can also re-trigger side effects, reprocess stale data, bypass current permissions, or generate sudden load spikes across integration systems.

Distinguish business replay from a replay attack. Business replay is an intentional, authorized, scoped action to reprocess existing messages. A replay attack occurs when an attacker reuses a previously captured valid request, token, or message to repeat an unauthorized or obsolete action. A secure replay interface must prevent both risk classes: controlling who can request replays and ensuring replayed messages do not cause wrong, duplicated, or cross-boundary impacts.

The attack surface of a replay interface encompasses endpoints/APIs, admin UIs, source and destination selection rights, message filters, time ranges, cursors or offsets, archive and dead-letter queue (DLQ) access, approval workflows, execution workers, audit logs, and receiving consumers. A flaw in the interface can trigger thousands of replayed events—duplicating notifications, recreating orders, re-executing transactions, or leaking data across tenants.

This lesson focuses on designing and securing replay interfaces: authenticating requesters, scoping authorization by source and extent, verifying event integrity and provenance, enforcing idempotency and ordering, capping volume, requiring approvals for sensitive operations, monitoring, and incident response.

## 1. What is a replay interface?

A replay interface is a control point allowing a user, service, or operator to request reprocessing of persisted messages. Depending on the architecture, it may be:

- An administrative API requesting replays by event ID, topic, queue, or time range.
- An operations UI selecting DLQ messages to re-inject into processing flows.
- A re-drive tool moving messages from archives or quarantine to destinations.
- A feature resetting consumer group offsets or cursors.
- A workflow rebuilding projections from an event store.
- A batch job re-emitting events for a specific tenant or business entity.
- An approval-gated workflow replaying messages after consumer bug fixes.

Replay interfaces usually drive a worker or orchestration service. Callers do not necessarily connect directly to the broker; they submit a request, the system verifies authorization, and a tracked replay run is created with status, scope, and evidence.

### 1.1. Distinguishing replay, retry, redelivery, and backfill

| Concept | Meaning | Key control points |
|---|---|---|
| Retry | Producer or client resends after transient failure | Retry budget, event ID, and backoff |
| Redelivery | Broker delivers unacknowledged message again | Delivery count and consumer idempotency |
| Replay | Intentional re-emission of stored messages on demand | Authorization, scope, approval, and audit |
| Backfill | Processing historical data to populate or regenerate outputs | Data scope, versioning, and throughput |
| Offset reset | Moving a consumer group's read position backward | Consumer group ownership and impact review |
| DLQ re-drive | Returning failed messages into processing | Poison message review and bounded retries |

These concepts can appear in the same workflow, yet they should not be used interchangeably. Automated retries may live inside producer code; replays are typically broader administrative actions requiring separate controls.

## 2. Why replay interfaces expand the attack surface

Replays can reactivate actions that already happened. When messages replay, consumers may resend emails, update state, generate invoices, issue provisioning commands, or call partner APIs.

Common risks:

- Unauthorized users replaying events belonging to other tenants or systems.
- Operators choosing wrong destinations or overly broad time ranges.
- Stale events processed against incompatible current state.
- Non-idempotent consumers duplicating side effects.
- Old tokens or signatures accepted past intended expirations.
- Messages tampered with inside archives or DLQs prior to replay.
- Replay interfaces allowing arbitrary URLs, topics, or paths.
- Massive replay requests creating backlogs, cost spikes, or consumer outages.
- DLQs containing malicious messages pushed back into production uninspected.
- Payloads or replay results exposed via UIs, exports, or logs.
- Replay runs lacking audits, preventing attribution of who replayed what.
- Operators sharing accounts or holding overly broad administrative rights.

A message that was once valid is not guaranteed to remain valid at replay time. Policies, actor privileges, account statuses, pricing configurations, and business rules may have changed.

## 3. Replay flow and trust boundaries

A controlled replay flow typically involves the following steps:

~~~mermaid
flowchart TD
    O[Operator or authorized service] --> I[Replay API / admin UI]
    I --> A[Authenticate and authorize]
    A --> R[Create replay request]
    R --> P[Policy, scope and approval]
    P --> Q[Replay scheduler]
    Q --> S[Read immutable source]
    S --> V[Verify provenance, schema and integrity]
    V --> D[Replay worker]
    D --> B[Approved destination]
    B --> C[Consumer processing]
    Q --> L[Replay audit and status]
    V --> L
    D --> L
    L --> M[Monitoring and alerting]
~~~

Explicitly determine:

1. Who can create replay requests?
2. Who approves and who executes them?
3. Is the replay source an archive, DLQ, event store, or broker retention?
4. How granularly can requesters pick events, tenants, topics, and time ranges?
5. Who verifies events remain intact and originate from trusted sources?
6. Are destinations policy-fixed or caller-supplied?
7. Do consumers enforce idempotency and side-effect protections?
8. Do replay workers cap rate, concurrency, and retries?
9. Can runs be halted and exact replayed messages identified?
10. Are audits stored independently from the replay system?

Critical boundaries lie between requesters, orchestration services, message stores, workers holding publish rights, and consumers executing side effects. Each component needs dedicated identity and permissions.

## 4. Inventorying replay interfaces

Organizations must know every entry point capable of requesting or executing replays, including internal tools, support endpoints, and operational scripts.

Inventory sources:

- API gateways and admin API catalogs.
- Web consoles and internal operations portals.
- Broker management tools and DLQ consoles.
- Event stores, archives, and replay services.
- Consumer group management and offset-reset tools.
- Batch jobs, workflow engines, and scheduled tasks.
- CI/CD pipelines or runbooks holding re-drive rights.
- Replay worker service accounts and credentials.
- Audit logs and control-plane events.
- Support tools or vendor integrations capable of replay.

Inventory fields should include:

| Field | Content |
|---|---|
| Interface ID | Interface identifier |
| Name / endpoint | Feature name or API path |
| Environment | Production, staging, test |
| Owner | Responsible team |
| Caller types | Operator, service, or support role |
| Authentication | SSO, workload identity, MFA, or mTLS |
| Authorization | Role, scope, and policy |
| Source store | Broker, DLQ, archive, or event store |
| Allowed destination | Topic, queue, or consumer group |
| Replay modes | Event ID, range, cursor, DLQ, backfill |
| Max scope | Event count, duration, and tenant bounds |
| Approval | Conditions and approvers |
| Worker identity | Executing principal |
| Audit destination | Evidence storage location |
| Rate / concurrency | Processing limits |
| Expiry / review | Review date and exception lifespan |

Inventories should omit payloads and tokens. Record references, policies, and owners to aid investigations without duplicating sensitive data.

## 5. Authenticating replay requesters

Replay interfaces must identify the human or workload initiating a request. Never share one administrative account across all operators.

Principles:

- Use organization-approved SSO or identity providers.
- Require MFA for high-impact production operations.
- Use workload identity for service-to-service requests.
- Bind requests to specific individual or service principals.
- Verify session, issuer, audience, and expiration.
- Revoke sessions when users are locked or leave teams.
- Never trust client-supplied usernames or roles in request bodies.
- Record the authenticated principal in replay requests and audit logs.
- Protect admin sessions against session fixation and CSRF.
- For APIs, verify tokens and TLS; never rely on network location as identity.

Authentication answers who is calling the interface. It does not answer whether that principal holds permission to replay the specific messages.

## 6. Authorization by action and scope

Replay spans multiple actions with varying impact. Do not bundle everything into one coarse admin role.

Separate:

- `inspect`: view metadata and status.
- `request`: create replay requests.
- `approve`: approve requests.
- `execute`: start authorized runs.
- `cancel`: halt running jobs.
- `export`: export metadata or evidence.
- `manage-policy`: edit limits and policies.
- `purge`: delete replay data or sources.

Scope permissions by:

- Environment and account.
- Tenant or business domain.
- Source topic, queue, archive, or DLQ.
- Event type or schema.
- Permitted destinations.
- Time range and message count.
- Side-effect category or sensitivity level.

For example, a notification system operator may replay email events in staging yet remain barred from replaying production payment events. Metadata read access must not automatically imply full payload access or replay execution rights.

## 7. Separation of duties and approvals

Production replays can carry high or irreversible impact. For operations exceeding risk thresholds, separate requester, approver, and execution service.

Mechanisms may include:

- Requester supplies rationale, incident/ticket ID, and scope.
- Policy engine evaluates source, destination, tenant, time range, and volume.
- Approver reviews previews, impact estimates, and side-effect risks.
- Approver must differ from requester for sensitive actions.
- Replay workers execute only approved, non-expired requests.
- Any post-approval scope edit requires a fresh request.
- Emergency replays require expirations and mandatory post-review.
- Invalidate approvals if underlying policies or source versions change.

Manual approval is unnecessary for every minor replay, yet thresholds must scale with impact: message counts, tenants, event types, production side effects, and rollback feasibility.

## 8. Designing a secure replay API

APIs should accept structured, explicitly bounded requests. Avoid endpoints letting callers pass arbitrary shell commands, broker URLs, or topic names.

Illustrative request example:

~~~json
{
  "source_id": "orders-archive-prod",
  "selection": {
    "mode": "event_ids",
    "ids": ["evt-1001", "evt-1002"]
  },
  "destination_id": "orders-recovery-approved",
  "reason": "INC-2026-042",
  "dry_run": true
}
~~~

APIs should:

- Use registered opaque identifiers instead of arbitrary URLs or paths.
- Validate sources and destinations against allowlists.
- Enforce per-tenant and per-event-type authorization.
- Cap ID counts, filter lengths, and time ranges.
- Reject unsupported fields rather than silently ignoring them.
- Validate schemas and data types on every field.
- Return request IDs, statuses, and clear rejection reasons.
- Omit plaintext payloads from default responses.
- Disallow callers from altering requester identity or approval state.
- Require idempotency keys when creating requests.

Never interpolate input directly into queries, filesystem paths, broker destinations, or URLs. Use server-side mappings and parameterized queries.

## 9. Selecting sources and destinations

Replay sources can be event archives, immutable event stores, broker retention, DLQs, or snapshots. Destinations can be original topics, recovery topics, or dedicated consumer groups.

Risks when wrong sources or destinations are selected:

- Replaying from archives holding unverified events.
- Pumping staging messages into production.
- Routing tenant A messages into tenant B destinations.
- Delivering old messages to newer consumers with shifted semantics.
- Re-emitting events already processed successfully.
- Corrupting data via improper destinations.
- Using caller-specified destinations to hit sensitive streams.

Designs should:

- Register sources and destinations in catalogs.
- Bind each source to owners, classifications, and retention.
- Define valid destinations per event type and environment.
- Block cross-environment replays by default.
- Block cross-tenant replays unless governed by explicit policy.
- Require approvals when altering destinations.
- Verify compatibility between source schemas and target consumers.
- Record actual source snapshots/versions and destinations.

Replay workers should resolve destinations independently from approved policies. Never let requests alter destinations post-approval.

## 10. Selecting messages: event IDs, time ranges, cursors, and filters

Replay interfaces often offer multiple selection modes. Each presents distinct risks and verification needs.

| Selection mode | Risks | Controls |
|---|---|---|
| Event ID | Predictable IDs or accessing cross-tenant events | Per-event authorization |
| Time range | Overly broad windows | Max duration, count estimates, and approvals |
| Cursor / offset | Replaying too far back or wrong partitions | Validate source, partition, and retention |
| DLQ selection | Broken or malicious messages | Quarantine review and schema validation |
| Entity ID | Exposure of other entities' data | Ownership checks and filter allowlists |
| Query/filter | Injection or heavy table scans | Query builders, allowlisted fields, and quotas |
| Full topic | Extreme impact | Privileged roles only, previews, and strong approvals |

Do not check permissions solely on the source store. Verify the requester is authorized for every selected event or tenant. Count estimates can shift as new data arrives; lock snapshot or cursor boundaries so requests maintain deterministic scopes.

## 11. Defending against replay attacks

Replay attacks reuse captured old requests or messages to repeat actions. Replay interfaces must distinguish authorized procedural replays from attacker-replayed requests.

Controls:

- Enforce nonces or unique request IDs on replayable control commands.
- Apply timestamps and expirations to replay authorizations.
- Bind idempotency keys to requester, scope, and normalized request body.
- Persist request states to reject out-of-policy repetitions.
- Verify message signatures or MACs when mandated by event contracts.
- Validate event IDs, sequences, and provenance.
- Reject expired or wrong-audience tokens.
- Enforce anti-CSRF on web UIs.
- Ensure `GET` requests never cause side effects.
- Protect APIs against request capture and resubmission.

Retain nonces and idempotency keys long enough to span request reuse windows. Never treat standalone timestamps as anti-replay proof without clock-skew controls and state tracking.

## 12. Event integrity, provenance, and freshness

Messages stored in archives or DLQs can be altered, swapped, or tagged with wrong metadata prior to replay. Even a validly signed old event may no longer fit current state.

Verify:

- Event ID and source identity.
- Event type and schema version.
- Hashes or signatures per event contracts.
- Occurrence timestamp and storage timestamp.
- Sequence number or aggregate version.
- Tenant and business entity.
- Provenance from trusted producers or gateways.
- Whether the event was revoked, superseded, or processed.
- Whether the event remains within valid retention and legal holds.

For signed events, verify canonical representations and key versions. Never assume a valid signature proves an event remains authorized today. Replay decisions must account for current business state and active policies.

## 13. Idempotency and side-effect protection

Replays can emit the same event multiple times. If consumers send emails, create invoices, charge cards, or provision resources on every receipt, duplicates inflict real-world damage.

Designs must:

- Preserve original event IDs across replays.
- Attach distinct replay run IDs to trace each replay execution.
- Use stable idempotency keys for side effects.
- Track processing state per event ID and operation type.
- Distinguish processed, in-progress, and replay-eligible events.
- Pass idempotency keys to third-party side-effect APIs when supported.
- Clarify when full reprocessing vs. read-model projection rebuilds apply.
- Never mint new event IDs to evade duplicate detection.
- Maintain reconciliation workflows when side-effect outcomes are ambiguous.

Some replays aim solely to rebuild read models or caches and should not re-trigger emails, payments, or external commands. Use dedicated replay modes updating projections only or isolated recovery consumers.

## 14. Time, ordering, and current business state

Historical events can arrive out of order relative to newer events. Consumers risk overwriting newer state with stale data or applying invalid state transitions.

Determine:

- Is ordering guaranteed per aggregate, partition, or unguaranteed?
- Does replay preserve original ordering or reorder events?
- Do consumers verify sequences/versions prior to applying updates?
- Can an individual event be replayed mid-stream for an entity?
- Have subsequent events already been processed?
- Does current business state allow the historical transition?
- Which timestamp applies: occurred time, published time, or replay time?
- How are clock skew and untrusted timestamps handled?

Never overwrite newer state with older events simply because they replayed later. Consumers should enforce versions/sequences or precondition checks. For order-sensitive workflows, replay per aggregate or partition and inspect for gaps before starting.

## 15. Replay metadata and preserving original events

During replays, preserve original event contents and identities per contract; attach replay metadata in separate envelope or transport headers.

Metadata may include:

- `replay_run_id`: identifier of the replay execution.
- `replay_request_id`: approved request ID.
- `replay_requested_by`: requesting principal.
- `replay_approved_by`: approving principal.
- `replay_started_at`: execution timestamp.
- `original_event_id`: original event ID.
- `original_occurred_at`: original business timestamp.
- `replay_reason`: incident/ticket ID or rationale.
- `replay_mode`: projection rebuild, side-effect processing, or recovery.

Never overwrite `occurred_at` with the replay timestamp. Consumers must distinguish original business occurrence time from replay time. Replay metadata must be attached by trusted replay services, never accepted unverified from callers.

## 16. DLQs, quarantine, and untrusted messages

DLQs typically retain messages failing after retry budgets. Causes range from transient faults and schema incompatibility to invalid data or malicious payloads. Never batch-replay every DLQ message blindly.

Safe workflow:

1. Determine why messages entered the DLQ.
2. Verify source identities, event IDs, schemas, and integrity.
3. Separate fixable failures from messages requiring rejection.
4. Check whether messages carry sensitive data or anomalous payloads.
5. Verify consumer versions and dependency health.
6. Route only into approved quarantine/recovery queues.
7. Test on samples or in sandboxes.
8. Cap message counts and re-drive rates.
9. Monitor delivery counts and DLQ bounce-backs.
10. Record outcomes and disposition decisions per group.

Poison messages can keep crashing consumers or spinning retry loops. Cap replay attempts and support permanent quarantine or manual review.

## 17. Per-tenant replay and data boundaries

Replay interfaces must ensure requesters touch only data within their scope. Operators scoped to tenant A must not pull tenant B events or archives by swapping IDs.

Controls:

- Derive tenant scope from server-side identity and policy.
- Check authorization per event or partition.
- Never trust tenant IDs supplied inside filters or payloads.
- Restrict sources, destinations, and archives per tenant.
- Require separate approvals for cross-tenant or cross-region replays.
- Shield exports, previews, and error details from leaking other tenants' payloads.
- Log tenant references in audits without unnecessary payload data.
- Test cross-tenant access using test principals.
- Maintain playbooks for accidental cross-tenant replays.

On shared topics, checking topic names alone is insufficient. Replay services must filter and verify tenants against trustworthy metadata and caller authorization.

## 18. Production replays and impact limits

Production replays should be treated as operational changes capable of side effects. Before execution, systems should present previews showing intended scope and estimated impact.

Previews should display:

- Source and destination.
- Tenant, event types, and schema versions.
- Time range or event ID list.
- Estimated message count and total payload bytes.
- Consumers or workflows likely to receive messages.
- Potential side effects.
- Idempotency readiness.
- Rate, concurrency, and estimated duration.
- Already-processed or superseded events where detectable.
- Approvals and rollback/compensation plans.

Use dry-runs to validate scope, policies, and counts without publishing messages. Dry-runs do not prove consumers will succeed; they only validate pre-execution conditions.

## 19. Rate limits, concurrency, and backpressure

Replays can emit messages faster than consumers handle them. Large replays can create backlogs, raise latency, breach quotas, or disrupt live services.

Cap:

- Maximum events per request.
- Total events per replay run.
- Messages/second per producer, tenant, and destination.
- Concurrent workers.
- Batch size and byte size.
- In-flight messages and acknowledgment timeouts.
- Total run duration.
- Retries for failing messages.
- Budgets per environment or business domain.

Support controlled pause, resume, and cancel. Base backpressure on consumer lag, broker health, and downstream capacity. Never auto-accelerate replays when backlogs climb without diagnosing why.

## 20. Retries, resuming, and replay run consistency

Replay runs can pause or fail due to worker crashes, broker timeouts, or operator cancellations. Resuming must not blindly re-emit everything from the beginning.

Replay services should persist:

- Replay run ID and request ID.
- Source snapshots or selection boundaries.
- Processed lists or cursors.
- Event IDs and publish outcomes.
- Retry counts and last errors.
- Destination and policy versions.
- Start, pause, resume, and completion timestamps.
- Creating, approving, and controlling principals.
- Partial success states.

On resume, rely on checkpoints and idempotency to avoid duplicate sends. If uncertainty exists over whether a message published before a timeout, reconcile against the broker or event ID before retrying. Never treat timeouts as proof a message went undelivered.

## 21. Data controls and payload viewing permissions

Replay interfaces often let operators preview messages before replaying. Payloads may contain personal info, payment data, tokens, or confidential details.

Principles:

- Display redacted metadata and previews by default.
- Separate payload-viewing rights from replay execution rights.
- Never display secrets or credentials in UIs.
- Mask fields according to data classification.
- Restrict exports and copying.
- Audit full-payload views.
- Limit browser/cache retention of previews.
- Exclude payloads from URLs, analytics, and frontend error telemetry.
- Enforce retention and access policies on replay reports.
- Use synthetic samples in test environments.

Do not let operators download entire archives to laptops to pick messages. Provide bounded server-side queries returning minimal metadata.

## 22. Replay audits and evidence

Every replay request and run needs a traceable record. Audits must reconstruct who requested, who approved, what scope was selected, and which messages actually emitted.

Audit fields should include:

| Field | Purpose |
|---|---|
| Request ID | Request identifier |
| Replay run ID | Execution identifier |
| Requester | Requesting principal |
| Approver | Approving principal |
| Executor | Worker workload identity |
| Reason / ticket | Business justification |
| Source / destination | Read and emit targets |
| Selection | Event IDs, cursor, or time range |
| Tenant scope | Data boundary |
| Policy version | Evaluated policy |
| Approval timestamp | When approved |
| Start/end time | Execution duration |
| Counts | Selected, published, skipped, failed |
| Event references | IDs for reconciliation, not payloads |
| Status | Completed, partial, cancelled, or failed |

Ship audit logs to an independent store with separated write/read/delete rights. Replay operators must never delete or edit evidence of their own runs.

## 23. Monitoring and anomaly detection

Monitor both replay requests and worker/downstream behavior.

Signals to monitor:

- New replay requests from unusual principals or locations.
- Requests with time ranges or volumes above baselines.
- Uncommon destinations or tenants.
- Repeated denied requests or failed approvals.
- Prolonged replay runs or runs breaching caps.
- Rising publish rates, broker lag, or consumer errors.
- Duplicate events or repeated side effects.
- Messages bouncing back into DLQs post-replay.
- Workers accessing out-of-allowlist sources/destinations.
- Edits to replay policies, rate limits, or approval thresholds.
- Audit logging interruptions.
- Replay requests lacking valid tickets or rationale.

Tie alerts to owners and playbooks. Runs may auto-pause on threshold breaches while preserving checkpoints and audits so operators can assess state.

## 24. Scoped replay interface testing

Testing should use test sources, destinations, and synthetic events in approved environments. Never replay production events capable of real side effects merely to verify permissions.

### 24.1. Test matrix

| Case | Check | Expected result |
|---|---|---|
| Authentication | Call API without token or with wrong audience | Rejected |
| Role separation | Requester self-approves when policy requires separation | Rejected |
| Source scope | Select out-of-scope archive | Rejected |
| Destination scope | Select unallowlisted topic | Rejected |
| Tenant isolation | Supply event ID belonging to another tenant | No payload leaked; rejected |
| Time range | Select window exceeding max | Rejected or requires approval |
| Duplicate request | Resubmit same idempotency key | No duplicate run created |
| Expired approval | Execute after approval expires | Rejected |
| Event integrity | Replay tampered or invalid-signature fixture | Quarantined |
| Idempotency | Replay already-processed sandbox event | Zero duplicate side effects |
| Ordering | Replay out-of-sequence event | Consumer rejects or isolates |
| DLQ | Re-drive poison message fixture | Retries bounded; no infinite loop |
| Rate limit | Replay above test quota | Paused or rejected controllably |
| Resume | Kill worker mid-run and resume | Checkpoints prevent out-of-policy duplicates |
| Audit | Request, approve, execute, cancel | Captures principals, scope, and counts |
| Payload privacy | Inspect previews and exports | Redacted per role |
| Cancel | Cancel active run | Stops at checkpoint and records status |

### 24.2. Methodology

- Use dedicated test archives, DLQs, and destinations.
- Use event fixtures free of customer data.
- Use separate requester, approver, and worker principals.
- Test policies via simulators or dry-runs when available.
- Use synthetic payloads and event IDs.
- Cap volume and concurrency.
- Record request ID, run ID, policy version, and outcomes.
- Verify auditing and redaction.
- Clean up fixtures and credentials post-test.

### 24.3. Safety boundaries

- Never replay entire production topics without explicit approval.
- Never target destinations capable of executing real payments or provisioning.
- Never attempt approval bypasses on production systems.
- Never export sensitive payloads.
- Never delete archives, DLQs, or audit logs during testing.
- Stop immediately if messages reach out-of-scope consumers.

## 25. Responding to replay abuse

When unauthorized, mis-scoped, or duplicate-inducing replays are detected:

1. Record request ID, replay run ID, and timeframe.
2. Pause or cancel the run per playbook if still controllable.
3. Identify requester, approver, worker identity, and session.
4. Identify source, destination, tenant, event range, and emitted counts.
5. Revoke abused sessions/tokens or replay privileges.
6. Preserve audit logs, checkpoints, and broker evidence.
7. Identify consumers that received events and executed side effects.
8. Apply idempotency/reconciliation to stop or repair duplicate impacts.
9. Inspect event integrity, source archives, and replay policies.
10. Determine whether payloads or tenant data were exposed.
11. Restore policies, credentials, and destination allowlists.
12. Audit related replay runs within the same timeframe.
13. Add tests and monitor post-recovery.

Never delete runs or messages to conceal an incident. If replays triggered transactions, notifications, or data mutations, coordinate with business owners on compensation and reconciliation.

## 26. Common mistakes

**Treating replay like ordinary retries.** Replays carry far broader scope and side effects. Enforce dedicated authorization, previews, and audits.

**Checking permissions only on topics.** Callers may replay events belonging to other tenants. Enforce per-event or per-data-scope authorization.

**Letting callers pick arbitrary destinations.** Messages can enter sensitive flows. Enforce destination catalogs and server-side policies.

**Replaying old events under stale business state.** Permissions or state may have shifted. Validate current preconditions and event versions.

**Minting new event IDs on replay.** Breaks duplicate detection against the original event. Preserve event IDs and attach replay run IDs.

**Using replay to re-trigger all side effects.** Emails, payments, or provisioning can duplicate. Separate projection rebuilds from side-effect processing.

**Trusting dry-runs to guarantee safe live runs.** Data and load can shift after previews. Lock snapshots, bound scopes, and revalidate before executing.

**Replaying entire DLQs.** Poison messages re-enter failure loops. Classify and re-drive in small groups.

**Leaving rates unbounded.** Replays can overwhelm consumers. Enforce quotas, concurrency caps, and backpressure.

**Resuming from the start after worker crashes.** Previously emitted messages get resent. Use checkpoints and event ID reconciliation.

**Showing full payloads to every operator.** Replay UIs become data leaks. Separate payload-viewing rights and redact fields.

**Failing to store audits independently.** Anyone holding replay privileges might erase evidence. Segregate privileges and store logs independently.

## 27. Replay interface review checklist

- [ ] APIs, UIs, tools, scripts, and workers capable of replay are inventoried.
- [ ] Requesters authenticate with individual identities and MFA for sensitive actions.
- [ ] Inspect, request, approve, execute, cancel, export, and purge rights are separated.
- [ ] Replay permissions are scoped by environment, tenant, source, destination, and event type.
- [ ] Sources and destinations resolve from catalog allowlists.
- [ ] Event selections bound IDs, time ranges, cursors, and filters.
- [ ] Replay requests capture reasons, request IDs, and idempotency keys.
- [ ] Approvals separate requester from approver when policy requires it.
- [ ] Approvals expire and scopes cannot be altered post-approval.
- [ ] Event integrity, provenance, schemas, and sequences are verified.
- [ ] Original event IDs are preserved and replay run IDs are added.
- [ ] Consumers enforce idempotency and side-effect protections.
- [ ] Replay modes separate projection rebuilds from side-effect processing.
- [ ] DLQ messages are triaged prior to re-drive.
- [ ] Rates, volumes, concurrency, and durations are bounded.
- [ ] Workers support pause, resume, cancel, and checkpointing.
- [ ] Payload previews are redacted with separated viewing permissions.
- [ ] Audits log requester, approver, executor, scope, counts, and outcomes.
- [ ] Monitoring detects anomalous volume, destinations, and principals.
- [ ] Tests cover tenant isolation, duplicates, ordering, approvals, and resume.
- [ ] Playbooks cover containment, reconciliation, and compensation.

## 28. Expected deliverables

A replay interface review should produce:

1. **Replay interface inventory:** APIs/UIs/tools, owners, callers, authentication, and environments.
2. **Replay permission matrix:** actions, principals, sources, destinations, tenants, and scopes.
3. **Replay workflow diagram:** requests, policies, approvals, schedulers, sources, workers, and consumers.
4. **Source/destination catalog:** stores, topics, queues, archives, DLQs, and compatibility rules.
5. **Selection policy:** event IDs, time ranges, cursors, filters, max counts, and snapshot boundaries.
6. **Approval standard:** thresholds, separation of duties, expirations, and emergency procedures.
7. **Integrity and provenance policy:** signatures/hashes, schemas, event IDs, sequences, and freshness.
8. **Idempotency standard:** original event IDs, replay run IDs, side-effect handling, and reconciliation.
9. **Rate and recovery profile:** quotas, concurrency, checkpointing, pause, resume, and cancel.
10. **Data access policy:** payload redaction, exports, retention, and auditing.
11. **Monitoring plan:** replay volumes, duplicates, lag, DLQ recurrence, and policy changes.
12. **Test evidence:** principals, request/run IDs, fixtures, policy versions, and results.
13. **Incident playbook:** contain, revoke, determine downstream impact, and compensate.
14. **Exception register:** full-range replays, cross-tenant operations, legacy consumers, and remediation deadlines.

Deliverables must connect replay requests to principals, approvals, sources, destinations, event selections, workers, and consumers. When replaying data after an incident, operators can prove which scope was approved, which messages emitted, what impacts occurred, and how reconciliation was executed.

A replay interface is a control capable of reactivating many actions across integration systems. When identities and scopes are bounded, events are verified, idempotency and ordering are guarded, large operations require approvals, rates are capped, and audits are stored independently, organizations can recover message flows without opening paths for replay abuse or unintended side effects.
