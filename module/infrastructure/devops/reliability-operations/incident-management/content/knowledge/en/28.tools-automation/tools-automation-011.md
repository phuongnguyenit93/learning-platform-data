# Integration Testing, Event Delivery Failures, and Fallback Capabilities

02:18 UTC. Monitoring detects a spike in error rates on a critical API. The alerting service generates an incident event and dispatches it to the automation workflow to open an incident record, page on-call, spin up a bridge, post into the command channel, and initialize investigation tasks. The dashboard shows the alert was emitted, yet no incident record appears. The on-call responder receives two phone calls for the same incident. A retry workflow creates a duplicate record; a stale webhook keeps posting updates to a closed channel. The response team must now deal with both the service outage and a broken automation toolchain.

Individual components can report "healthy" while the end-to-end integration flow still fails. A producer emitted an event, yet the broker may not have stored it durably. The broker accepted a message, yet the consumer may not have processed it. A consumer returning HTTP 200 might only confirm request receipt, not completed action. A workflow might create an incident yet fail when calling the paging provider. Retries can recover from a timeout, yet they can also cause duplicate actions if the target lacks idempotency. When automation breaks, on-call responders need to know which functions remain trustworthy, how to switch to fallback procedures, and how to reconcile once systems recover.

**Integration testing must verify the entire event path, inter-component contracts, business outcomes, and behavior when a dependency fails.** A good integration test does not merely check whether two APIs can talk to each other. It proves events are neither lost nor misprocessed beyond acceptable bounds, retries create no duplicate side effects, permissions and data stay protected, failures are observable, and humans can still coordinate incidents when automation degrades.

This lesson belongs to the **Tools and Automation** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module. The module builds service incident management capabilities from detection, impact classification, and Incident Command organization through investigation, mitigation, and recovery verification, alongside emergency communications, blameless postmortems, runbook improvement, and response drills. This lesson focuses on integration testing, event flow reliability, and falling back to degraded operation when a link in the response chain fails.

## 1. Learning Objectives

After completing this lesson, you can:

1. Describe the end-to-end event flow of incident response tooling and identify owners at each boundary.
2. Distinguish events being created, sent, received, processed, and actions completed.
3. Design event contracts with clear schemas, versions, identities, timestamps, correlation IDs, and semantics.
4. Evaluate delivery semantics, duplicates, out-of-order arrivals, delays, loss, and poison messages.
5. Design retries, backoff, idempotency, deduplication, ordering, and dead-letter handling.
6. Verify schema compatibility and safely evolve producers/consumers.
7. Apply timeouts, circuit breakers, bulkheads, backpressure, and rate limiting to stop cascading failures.
8. Protect event pipelines via authentication, authorization, replay protection, and data minimization.
9. Establish telemetry tracking events across multiple services/providers.
10. Build a test strategy spanning unit, contract, integration, end-to-end, resilience, and recovery tests.
11. Execute controlled fault injection without unintended production side effects outside approved scope.
12. Design fallback/manual operations when automation or integration providers fail.
13. Reconcile state, events, and actions after systems recover.
14. Write test matrices, runbooks, acceptance criteria, and metrics to sustain fallback readiness.

## 2. What Components Make Up Event-Driven Incident Response?

### 2.1. A Typical Flow

An automated response chain may include:

1. Monitoring/alert source detects a symptom.
2. Alert adapter normalizes data into an incident event.
3. Event broker or integration gateway receives and distributes the event.
4. Correlation/deduplication service decides whether the event belongs to an existing incident or opens a new one.
5. Incident management system creates or updates the incident record.
6. Paging/on-call service contacts responders.
7. Collaboration integration opens a bridge or posts into the command channel.
8. Workflow engine creates tasks, triggers runbook automation, or requests approvals.
9. Status/communication service updates stakeholders.
10. Audit/event store logs outcomes and evidence.

Each step may run on a different system, provider, or failure domain. Testing must establish where events are created, where they are acknowledged, where actions truly complete, and how failures are observed at every boundary.

### 2.2. Integration Flow Diagram

~~~mermaid
flowchart LR
    A["Monitoring / Alert Source"] --> B["Event Adapter"]
    B --> C["Broker / Integration Gateway"]
    C --> D["Correlation & Deduplication"]
    D --> E["Incident Management"]
    D --> F["On-call / Paging"]
    E --> G["Collaboration / Bridge"]
    E --> H["Workflow / Task Automation"]
    H --> I["Approved Action / Human Approval"]
    E --> J["Audit & Event Store"]
    F --> J
    G --> J
    H --> J
    C --> K["Dead-letter / Quarantine"]
    K --> L["Operator Review"]
~~~

The diagram is conceptual. Real systems may use webhooks, queues, event buses, polling, scheduled jobs, or synchronous APIs. Regardless of architecture, identify boundaries, retry owners, records of truth, and fallback paths.

### 2.3. Distinguishing States at Every Boundary

| State | What is proven | What is not yet proven |
| --- | --- | --- |
| `CREATED` | Producer created the event | Event has left the producer |
| `PUBLISHED/SENT` | Producer sent request or published | Broker/receiver durably persisted it |
| `ACCEPTED` | Receiver confirmed receipt of request/message | Business action completed |
| `ENQUEUED` | Broker persisted message per configured semantics | Consumer processed it |
| `CONSUMED` | Consumer pulled the message | Action succeeded |
| `PROCESSED` | Consumer executed logic and saved outcome | Downstream side effects verified |
| `COMPLETED/VERIFIED` | Outcome met acceptance criteria and was confirmed | All other dependent systems are in sync |

Never use a single HTTP 200 or "green" status to assert an entire incident workflow succeeded. Event pipelines must record boundary states and support reconciliation.

## 3. Defining Event Contracts and Ownership

### 3.1. Minimum Event Contract

An event contract must define:

- Event type/name and purpose.
- Schema and version.
- Unique event ID.
- Source/producer and owner.
- Related subject/entity.
- Incident/service/environment scope.
- Event time and received/processed times.
- Correlation ID and causation/parent references.
- Severity/priority per unified taxonomy.
- Payload fields, units, allowed values, and optionality.
- Data classification and retention.
- Delivery/ordering expectations.
- Retry, deduplication, and idempotency keys.
- Authentication/authorization requirements.
- Consumer ownership and compatibility policy.

Never embed passwords, API tokens, session secrets, or unnecessary personal data in payloads. When sensitive data must be referenced, use protected references governed by access policies.

### 3.2. Sample Event Envelope

~~~json
{
  "event_id": "evt-example-000184",
  "event_type": "incident.alert.triggered",
  "schema_version": "2.1",
  "source": "monitoring-adapter",
  "subject": "service.checkout",
  "occurred_at": "2026-12-01T02:18:00Z",
  "published_at": "2026-12-01T02:18:02Z",
  "correlation_id": "corr-example-incident-17",
  "causation_id": "alert-example-091",
  "environment": "production",
  "service": "checkout",
  "severity": "major",
  "deduplication_key": "checkout:region-a:api-error-rate",
  "data_classification": "internal",
  "payload": {
    "signal": "http_5xx_rate",
    "value": 0.14,
    "unit": "ratio",
    "window_seconds": 300,
    "region": "region-a"
  }
}
~~~

IDs and data are hypothetical. Real contracts must specify formats, ID issuers, clock assumptions, units, precision, allowed values, and invalid-field handling.

### 3.3. Event Time vs. Processing Time

Distinguish:
- **Occurred/event time:** when the event occurred at the source.
- **Published time:** when the producer emitted it.
- **Received time:** when the receiver/broker received it.
- **Processed time:** when the consumer processed it.
- **Completed time:** when the action or workflow reached completion.

Storing only a single timestamp makes it difficult to locate delays across producer, network, broker, consumer, or downstream. Clock sync must be accurate enough for investigation; preserve timezones or standardize on UTC.

### 3.4. Boundary Ownership

| Component | Owner to designate | Responsibilities |
| --- | --- | --- |
| Event producer | Service/monitoring owner | Schema, event ID, publish results, local retries |
| Adapter/gateway | Integration owner | Validation, mapping, auth, throttling |
| Broker/transport | Platform owner/provider | Durability, partitioning, retention, delivery |
| Consumer | Workflow/service owner | Idempotency, processing, ACKs, error handling |
| Incident system | Incident tooling owner | Correlation, state transitions, auditing |
| Paging/collaboration provider | Tool/vendor owner | Contact paths, delivery statuses, fallbacks |
| Event/audit store | Data/platform owner | Retention, integrity, access, and queryability |
| Incident Commander | Incident authority | Operational decisions, fallbacks, and priorities |

An event crosses multiple owners. Designate clearly who owns troubleshooting when publishing succeeds yet the consumer produces no action.

## 4. Delivery Semantics: Do Not Mistake Sending for Correct Processing

### 4.1. Common Delivery Models

- **At-most-once:** messages may be lost, yet are never delivered more than once by design. Fits reconstructible signals; unsuitable where lost events drop critical actions.
- **At-least-once:** messages retry until ACKed, so consumers may receive duplicates. Requires idempotency/deduplication.
- **Effectively-once:** combines delivery, idempotency, transaction boundaries, and deduplication to yield single-execution business outcomes within defined limits.
- **Exactly-once:** some brokers provide guarantees within narrow scopes, yet never assume side effects across multiple SaaS/API/database systems execute strictly once without proven protocols and semantics.

Practical designs usually pair at-least-once delivery with consumer idempotency. Explicitly bound every guarantee; never treat "exactly once" as a slogan.

### 4.2. Where Does the ACK Occur?

A receiver may ACK when:
- Request is authenticated.
- Payload is validated.
- Message is written to a durable queue.
- Consumer completes its transaction.
- Downstream action completes.

These are distinct points. Contracts must state what ACK signifies and when producers may stop retrying. ACKing before durable storage risks losing events on crash. ACKing after a side effect but before persisting deduplication state risks duplicate actions on retry.

### 4.3. Testing Boundaries

For each integration:
1. Send a valid event and verify event ID creation.
2. Confirm publish outcome and broker receipt per semantics.
3. Confirm consumer receives exact payload/version.
4. Confirm processing state and outputs.
5. Confirm downstream business side effects happen once.
6. Resend the same event and verify duplicate behavior.
7. Interrupt the consumer before and after ACK.
8. Verify restarts/replays recover cleanly without corrupting state.

## 5. Duplicates, Idempotency, and Deduplication

### 5.1. Why Do Duplicates Happen?

- Producer times out after receiver accepted the event but before receiving ACK.
- Broker redelivers after consumer crashes.
- Consumer finishes processing yet dies before committing offset/ACK.
- Workflow retries when target API already executed the side effect.
- Alert source emits multiple events for the same symptom.
- Responder clicks retry or reruns a workflow.
- Webhook provider resends notifications when response arrives late.

### 5.2. Idempotency

An idempotent operation can run multiple times under the same identity without extra side effects beyond the contract. For instance, "ensure incident record exists for deduplication key K" is safer than "create a new incident record" when backed by an upsert and uniqueness constraint.

Idempotency keys must:
- Remain stable across retries for the same business operation.
- Differ across genuinely distinct operations.
- Have clear scope: event, incident, action, or transaction.
- Outlast retry/replay windows.
- Exclude PII/secrets unless necessary.
- Persist durably alongside side-effect state.

Never generate a fresh event ID on each retry if the goal is recognizing the same event.

### 5.3. Deduplication Is Not Just Payload Comparison

Two events with identical payloads can be two valid distinct occurrences. Two events with different payloads can describe the same incident. Deduplication keys must reflect business identity and correlation rules—such as `service + symptom + scope + time window`—while avoiding merging independent incidents.

### 5.4. Sample Consumer Logic

~~~text
on_event(event):
    validate_schema(event)
    validate_source_and_scope(event)

    key = event.idempotency_key

    begin_transaction()

    if processed_event_exists(key):
        record_duplicate_delivery(event.event_id, key)
        commit()
        acknowledge_message()
        return

    reserve_processing_key(key)

    result = apply_business_operation(event)

    persist_result_and_processed_key(key, result)
    commit()

    acknowledge_message()
~~~

This is illustrative pseudocode. When side effects span outside transaction boundaries, use outbox/inbox patterns, downstream idempotency keys, or reconciliation. Never ACK before required state persists durably per contract.

## 6. Retries, Timeouts, and Backoff

### 6.1. When to Retry?

Retries suit transient failures such as:
- Network timeouts.
- HTTP 429/rate limits with retry guidance.
- Recoverable provider 5xx errors.
- Temporarily unavailable brokers/consumers.
- Bounded lock contention.

Retries rarely help with:
- Invalid payloads/schemas.
- Denied authentication/authorization.
- Business rule rejections.
- Missing resources due to misconfiguration.
- Poison messages repeating identical errors.
- Completed side effects with lost ACKs on non-idempotent operations.

Classify errors before retrying. Retrying everything raises load and hides config bugs.

### 6.2. Exponential Backoff and Jitter

Retry strategies increase wait times and add jitter so clients do not stampede back simultaneously after an outage. Illustrative intervals: 1s, 2s, 4s, 8s with random jitter, capped by total duration and max attempts. Real values must follow provider guidance, SLOs, and event criticality.

Include:
- Max attempts.
- Max elapsed time.
- Retryable vs. non-retryable classification.
- Jitter.
- Honoring `Retry-After` if supported.
- Retry budgets to prevent amplification.
- Circuit breakers on continuously failing dependencies.
- Parking/queue paths for exhausted events.

### 6.3. Timeouts Must Be Bounded

Overly long timeouts tie up workers and connections; overly short timeouts trigger retries while downstream is still processing. Tune timeouts to latency distributions, operation types, and provider contracts. Separate connect timeouts, request timeouts, processing timeouts, and end-to-end deadlines.

### 6.4. Retry Amplification

If the producer retries 5 times, the gateway retries 5 times, and the consumer retries 5 times, a single event can generate hundreds of calls. Assign retry ownership to one layer per boundary; cap attempts and elapsed time; monitor retry rates; avoid simultaneous multi-layer retries.

## 7. Ordering, Late Events, and Event Time

### 7.1. When Order Matters

An incident workflow might receive:
- Alert fired.
- Severity escalated.
- Incident acknowledged.
- Mitigation started.
- Recovery detected.
- Incident resolved.

If `recovery detected` arrives ahead of `alert fired` due to network delays or retries, the state machine can transition incorrectly. Identify which events may arrive out of order and which state transitions are legal.

### 7.2. Ordering Scope

Ordering can be maintained:
- System-wide.
- Per partition/key.
- Per entity/incident.
- Unordered.

Global ordering is expensive and rarely needed. For incident states, partitioning by incident ID or aggregate key works well while watching for hot partitions.

### 7.3. Late/Out-of-Order Handling

- Use event time plus sequence/version when producers supply them.
- Never rely on wall-clock timestamps alone for strict ordering.
- Validate legal state transitions.
- Ignore or quarantine stale events per policy while keeping audit logs.
- Never let late events overwrite newer state.
- Reconcile states when late events arrive.
- Separate duplicate events from stale events.

### 7.4. Sample State Machine

~~~mermaid
stateDiagram-v2
    [*] --> Detected
    Detected --> Acknowledged
    Acknowledged --> Investigating
    Investigating --> Mitigating
    Mitigating --> Monitoring
    Monitoring --> Resolved
    Monitoring --> Mitigating: Regression
    Resolved --> Reopened: New verified impact
    Reopened --> Investigating
~~~

Permit only policy-valid transitions. Invalid events must never silently alter incident state.

## 8. Schema Evolution and Producer/Consumer Compatibility

### 8.1. Types of Changes

- Adding optional fields.
- Adding required fields.
- Renaming or deleting fields.
- Changing types/units/enums.
- Changing semantics without changing schemas.
- Changing defaults or null interpretation.
- Changing event types/versions.
- Changing ordering or delivery guarantees.

Adding optional fields is usually more compatible than altering types or dropping fields, yet still check whether serializers, validators, or consumers enforce strict schemas.

### 8.2. Compatibility

- **Backward compatible:** old consumers can read new events.
- **Forward compatible:** new consumers can read old events.
- **Full compatible:** both directions within schema policy scope.
- **Breaking change:** consumers/producers require coordinated migration.

Never assume every JSON parser ignores unknown fields. Strict consumers may reject events carrying new fields.

### 8.3. Schema Change Procedure

1. Propose change and assign owner.
2. Increment schema version or apply compatibility rules.
3. Run schema validation and contract tests.
4. Test new producer against old consumer.
5. Test new consumer against old events.
6. Deploy compatible consumers first when required by strategy.
7. Roll out producers in stages.
8. Monitor rejections, unknown-field warnings, and processing errors.
9. Remove deprecated fields/versions only after zero consumers remain.
10. Prepare rollback/compatibility plans and communications.

### 8.4. Sample Contract Test Matrix

| Producer | Consumer | Expected outcome |
| --- | --- | --- |
| v1 | v1 | PASS |
| v2 with new optional field | v1 strict consumer | Per policy: PASS or controlled explicit reject |
| v2 | v2 | PASS |
| old v1 event | v2 consumer | PASS if forward compatibility required |
| Event missing required field | any consumer | Reject/quarantine with reason |
| Event with unknown enum | strict consumer | Do not crash; apply unknown-value policy |

## 9. Dead-Letter Queues and Poison Messages

### 9.1. When to Send to DLQ/Quarantine?

- Retry budget exhausted.
- Invalid or incompatible schema.
- Repeated business processing failures.
- Event unprocessable due to prolonged dependency outage.
- Malformed message or security concern.

A DLQ is not a trash bin. It requires an owner, alerts, retention, access controls, and a resolution process.

### 9.2. DLQ Procedure

1. Log reason, error class, attempt count, and first/last seen timestamps.
2. Preserve original event/reference per policy.
3. Alert the consumer or event-type owner.
4. Classify errors: transient, permanent, schema, security, or business.
5. Fix root cause and verify consumer compatibility.
6. Choose replay, controlled transform, suppress, or close per authority.
7. Replay in small approved batches/partitions/scopes.
8. Verify idempotency and side effects before/after replay.
9. Reconcile event counts, states, and business outcomes.
10. Write audit records and close the DLQ item.

### 9.3. Do Not Replay Blindly

Replays can cause duplicate actions, re-send pages, open duplicate incidents, emit stale notices, or execute expired workflows. Before replaying, verify:
- Is the event still timely and contextually valid?
- Has the incident already resolved/reopened?
- Did previous side effects already complete?
- Is the idempotency key still active?
- Can the current consumer version handle the schema?
- Is a dry-run or manual review needed?
- Who approves and who verifies?

## 10. Integration Resilience Patterns

### 10.1. Timeouts and Circuit Breakers

Circuit breakers stop calling a dependency once error thresholds trip, giving it time to recover and preventing request storms. Define closed/open/half-open behaviors, thresholds, cooldowns, and probe strategies. Never let a circuit breaker block critical events indefinitely without fallback/alerts.

### 10.2. Bulkheads

Isolate worker pools, queues, or concurrency by event type/priority so one slow integration does not consume all capacity. Critical paging events must not get stuck behind analytics or low-priority notifications where architectures allow separation.

### 10.3. Backpressure and Rate Limiting

When consumers fall behind:
- Slow down producers or admission rates.
- Cap concurrency.
- Configure adequate queue retention.
- Prioritize critical events per policy.
- Monitor queue age and oldest messages.
- Never blindly bump retries or concurrency.

### 10.4. Fallbacks and Degraded Mode

Examples:
- Collaboration API down: switch to approved voice bridges and contact trees.
- Paging provider down: switch to backup provider or rehearsed phone tree.
- Incident API down: log in a protected offline incident log.
- Workflow engine down: IC/authorized operators execute runbook steps manually.
- Event store down: use durable buffers or policy-defined temp records, then reconcile.

Fallbacks need owners, triggers, authority, data rules, and switchback conditions. Never jump onto personal apps or unapproved channels.

### 10.5. Retries Do Not Replace Fallbacks

Retries address brief transient glitches. Extended dependency outages require circuit breakers, fallbacks, or manual mode. Time-sensitive events need escalation before retry budgets run out.

## 11. Security and Authority in Event Automation

### 11.1. Event Source Authentication

- Verify producer identity.
- Enforce signing/mTLS/tokens per security standards.
- Check signatures, timestamps, and replay windows on webhooks.
- Restrict allowed sources, event types, and scopes.
- Rotate credentials via secret manager.
- Never log secrets or full authorization headers.
- Alert on unexpected sources or invalid signatures.

### 11.2. Action Authorization

Not every valid event may trigger every action. An alert may open an incident record without automatically:
- Revoking credentials.
- Disabling production services.
- Running database repairs.
- Purging/replaying queues.
- Altering firewalls/routing.
- Sending public notices.
- Accepting business risk.

High-impact actions require policies, approvals, human-in-the-loop, or explicit allowlists. Separate permissions to publish events, consume events, create records, and run mitigations.

### 11.3. Least Privilege and Blast Radius

- Dedicate a service identity per integration.
- Scope by service/environment/action.
- Separate read-only diagnostics from write/mitigation permissions.
- Use short-lived credentials and rotation.
- Audit who/what/when/why.
- Maintain kill switches or authorized integration disables.
- Bound how many services and tenants a leaked credential could affect.

### 11.4. Data Minimization

Events should carry routing/correlation details—not full raw logs. Link to access-controlled evidence stores. Keep PII, payment data, and secrets out of notification payloads, DLQs, retry logs, and trace attributes.

## 12. End-to-End Event Pipeline Observability

### 12.1. Three Observability Layers

- **Technical telemetry:** publish latency, broker lag, consumer throughput, error rates, retries, DLQs, connection pools, saturation.
- **Business/operational telemetry:** incidents created, pages delivered/ACKed, bridges opened, tasks assigned, actions verified.
- **Traceability/auditing:** event IDs, correlation IDs, causation IDs, schema versions, producers/consumers, timestamps, state transitions.

A dashboard showing only a healthy broker is insufficient to prove pages reached on-call.

### 12.2. Essential Metrics

| Metric | Meaning | Signs to investigate |
| --- | --- | --- |
| Publish success rate | Producer publish success ratio | Sudden drops, rising retries |
| End-to-end event latency | Event time to action/ACK | Exceeding incident response objectives |
| Consumer lag / queue age | Gap between arrival and processing | Growing backlogs, aging oldest events |
| Processing error rate | Consumer failures | Schema/dependency/business errors |
| Duplicate delivery rate | Redelivered events | ACK boundaries or consumer crashes |
| DLQ rate | Unprocessable events | Poison messages or incompatibilities |
| Paging delivery/ACK rate | Responders contacted and confirmed | Paging provider or contact issues |
| Workflow completion rate | Workflows meeting acceptance criteria | Downstream action failures |
| Fallback activation time | Time to enter manual/backup mode | Unclear runbooks/authority |
| Reconciliation gap | Drift across events/actions/incidents | Lost or duplicated state |

### 12.3. Correlation and Tracing

Propagate correlation IDs across producers, brokers, consumers, and downstream calls. Keep parent/causation references across fan-outs for backtracking. Never replace individual event IDs with one shared identifier. Trace sampling must fit needs; critical errors and state transitions require durable records even when sampling drops traces.

### 12.4. Alerting for Automation Itself

Automation needs monitoring independent of itself. Examples:
- No incident record created within target time after a critical alert.
- Paging event published with no delivery/ACK.
- Queue oldest age exceeds threshold.
- Unusual DLQ spikes.
- Stuck or timed-out workflow runs.
- Event source loses heartbeat.
- Fallback unacknowledged after activation.

Do not merely alert "automation service down"; alert on business outcomes.

## 13. Integration Testing Strategy

### 13.1. Test Layers

| Test type | Scope | Examples |
| --- | --- | --- |
| Unit | Local logic | Deduplication keys, retry classification, state transitions |
| Schema/contract | Producer-consumer interface | Required fields, version compatibility, enums |
| Component integration | Service with mocked broker/provider | Publish, ACK, timeouts, auth failures |
| End-to-end | Complete incident flow | Alert → incident → page → ACK → task |
| Negative tests | Invalid payloads/permissions/dependencies | Invalid signatures, missing fields, 403s |
| Resilience tests | Failures and recovery | Delays, duplicates, consumer crashes, broker outages |
| Security tests | Trust boundaries | Replays, unauthorized sources, excess permissions |
| Recovery/reconciliation | Post-outage | Backlog replays, state repairs, duplicate audits |

Never substitute one happy-path run for full testing. Incident response systems must prove failure paths too.

### 13.2. Contract Tests

- Producer emits events matching published schemas.
- Consumers accept versions within compatibility windows.
- Missing required fields fail explicitly.
- Unknown optional fields follow policy.
- Unknown enums never crash consumers or silently map to low severity.
- Unit and timestamp semantics never drift silently.
- Invalid auth/signatures are rejected and audited.
- Event size/retention limits are handled cleanly.

### 13.3. End-to-End Acceptance Criteria

A scenario might require:
- One critical alert creates exactly one incident record within correlation scope.
- Accurate severity and service/region recorded.
- Right on-call role receives page and can ACK.
- Bridge/task created exactly once.
- Audit record includes event IDs, timestamps, and correlation.
- Duplicate events cause zero extra side effects.
- Consumer outages are detected and fallbacks activate.
- Post-recovery event/action states reconcile cleanly.

Set latency/ACK targets from your organization's response policy. Never treat lesson examples as default SLAs.

## 14. Safe Fault Injection and Failure Mode Testing

### 14.1. Faults to Simulate

- Network timeouts or connection resets.
- Broker unavailability or throttling.
- Consumer crashes before ACK.
- Consumer crashes after side effect but before ACK.
- Provider 429/5xx responses.
- Invalid webhook signatures.
- Duplicate deliveries.
- Out-of-order events.
- Late events.
- Poison messages/schema mismatches.
- Expired credentials.
- Unreachable DLQ storage.
- Event store lag.
- Paging provider delivery failures.
- Collaboration API unavailability.
- Clock skew or bad timestamps.
- Exceeded quotas/rate limits.

### 14.2. Fault Injection Rules

- Run only in approved environments with defined scopes and owners.
- Never break production brokers/providers without change approval and safety plans.
- Use synthetic events and fake data.
- Bound traffic, tenants, partitions, and duration.
- Enforce stop conditions, rollbacks, and observers.
- Notify monitoring teams so drills are not mistaken for real incidents.
- Never disable auth/audit controls during realistic tests.
- Ensure tests never dispatch real pages/SMS/customer notices outside scope.
- Verify cleanup and event reconciliation after testing.
- Document failure modes that could not be simulated.

### 14.3. Consumer Crash Tests

A crucial test injects crashes at two points:
1. Prior to committing side effects.
2. After side effects but prior to ACK/offset commit.

Expected behaviors depend on design, yet must guarantee zero lost events and zero duplicate business actions beyond defined semantics. If downstream actions lack idempotency, the test should expose the gap and require deduplication/reconciliation before sign-off.

### 14.4. Replay and DLQ Tests

Use synthetic events, pre-defined event IDs/keys, bounded batches, and pre/post state checks. Never replay real customer data merely to prove a command works. Verify operator approvals, auditing, idempotency, ordering, and stop controls.

## 15. Sample Test Matrix

| ID | Failure mode | Injected condition | Expected behavior | Evidence |
| --- | --- | --- | --- | --- |
| IT-01 | Happy path | Valid event | One incident record, page, audit | Correlation ID and action records |
| IT-02 | Duplicate | Send same idempotency key twice | No duplicate side effects | Duplicate metric and single action |
| IT-03 | Producer timeout | Receiver accepts yet response drops | Safe retry, event reconciled | Publish/receive/process timestamps |
| IT-04 | Consumer crash pre-ACK | Crash before commit | Message redelivered | Consumer logs and event state |
| IT-05 | Consumer crash post-side-effect | Crash after action before ACK | Dedup/reconciliation prevents repeat | Downstream record |
| IT-06 | Broker unavailable | Broker refuses connections | Buffer/retry/fallback per policy | Queue/publish failure logs |
| IT-07 | Schema mismatch | Missing required field | Reject/quarantine, alert owner | Validation error/DLQ |
| IT-08 | Out-of-order | Recovery arrives before detected | State machine avoids invalid regression | State transition audit |
| IT-09 | Provider 429 | Rate limit | Backoff, honor `Retry-After` | Retry timings |
| IT-10 | Invalid credential | Invalid signature/token | Reject, audit, alert | Security logs |
| IT-11 | DLQ growth | Poison events | Alert, quarantine, owner assigned | DLQ age/count |
| IT-12 | Paging failure | Provider fails delivery | Backup contact/fallback | Delivery/ACK/fallback records |
| IT-13 | Collaboration outage | API unreachable | Voice/approved manual mode | Fallback activation time |
| IT-14 | Recovery | Dependency returns | Safe backlog drain, reconcile | Counts/state comparison |

## 16. Fallbacks and Manual Operation

### 16.1. When to Switch to Manual Mode?

- Critical integrations miss response objectives.
- Paging shows no delivery/ACK after escalation windows.
- Incident management API fails to create/update records.
- Event broker lag or unavailability breaches thresholds.
- Automation behavior is untrustworthy due to suspected compromise.
- Duplicate/ordering bugs risk corrupting state.
- Provider outages prevent workflow completion.

The IC or delegated authority decides fallback per policy. If pipelines auto-trigger fallbacks, enforce hysteresis/guardrails to prevent flapping back and forth.

### 16.2. Required Elements of Manual Fallback

- Activation criteria.
- Approved contact tree/voice bridge.
- Protected offline or alternate incident log.
- Role/authority matrix.
- Manual steps replacing automated actions.
- Marking manually executed events/actions.
- Temporary source of truth and owner.
- Preventing duplicates when automation recovers.
- Switchback and reconciliation checklist.

### 16.3. Sample Manual Incident Record

~~~text
[MANUAL FALLBACK RECORD]
Incident ID:
Automation component unavailable:
Failure mode:
Fallback activated by / authority:
Activated at UTC:
Temporary source of truth:
Manual action ID:
Event ID / correlation reference:
Action performed:
Owner:
Approval:
Result / evidence:
Duplicate-prevention marker:
Next checkpoint:
Reconciliation owner:
~~~

### 16.4. Never Run Uncoordinated Manual and Automated Actions in Parallel

When manual mode activates:
- Record which actions were performed manually.
- Set markers or states so automation does not repeat them.
- Pause/disable workflows under authority if needed.
- Upon recovery, reconcile event/action states prior to resuming.
- Confirm open actions and notify owners.
- Switch back only with IC/tool owner confirmation and a switchback plan.

## 17. Recovery, Backlog Draining, and Reconciliation

### 17.1. Healthy Dependencies Do Not Mean Clean Backlogs

Post-outage remnants may include:
- Pending messages.
- Waiting retries.
- DLQ items.
- Stuck workflows.
- Incident records missing updates.
- UnACKed pages.
- Duplicate or out-of-order events.
- Unsynced manual actions.

Maintain per-boundary recovery plans.

### 17.2. Recovery Sequence

1. Confirm provider/broker/consumer stability.
2. Verify credentials, schemas, and permissions.
3. Inspect queue age, DLQs, retry backlogs, and capacity.
4. Evaluate whether queued events remain valid given time/context.
5. Inspect manual actions and idempotency markers.
6. Replay/drain in approved batches/priorities.
7. Monitor rates, errors, duplicates, and downstream saturation.
8. Cross-check event counts against incident/action records.
9. Verify valid state transitions and zero dropped tasks.
10. Announce switchback, close fallback, and log residual risks.

### 17.3. Reconciliation Matrix

| Source | Reconcile against | Question |
| --- | --- | --- |
| Alert source | Published events | Which alerts were dropped or double-published? |
| Broker | Consumer processed store | Which events are pending, duplicate, or DLQed? |
| Consumer | Incident records | Are any events processed yet missing records? |
| Incident system | Paging provider | Are any critical incidents missing pages/ACKs? |
| Workflow engine | Manual action log | Which actions ran manually and need duplicate suppression? |
| Audit store | State transitions | Are any transitions out of order or missing approvers? |
| DLQ | Remediation/replay records | Which events were handled, skipped, or need escalation? |

### 17.4. Fallback Closure Criteria

- Critical event backlogs processed or given approved dispositions.
- Zero unresolved duplicate actions.
- Incident records and paging statuses match.
- DLQ items have owners and dispositions.
- Manual actions reconciled.
- Metrics back within guardrails.
- Confirmed by IC/tool owner.
- Runbooks and incident timelines updated.

## 18. Case Study: Alert Emitted Yet Incident Automation Fails to Complete

Hypothetical scenario; IDs, timestamps, and figures are for practice only.

### 18.1. Context

02:18 UTC, monitoring emits a critical alert for `checkout`. Event adapter publishes cleanly. Consumer pulls the event and calls Incident API to create a record, yet the request times out. Incident API actually created the record before the response dropped. Consumer retries and creates a second record because requests lack stable idempotency keys. Paging workflow receives two incident IDs and calls on-call twice. Collaboration API is also degraded, so no bridge opens.

### 18.2. Investigation

The team uncovers:
- Publish success only proved the producer sent successfully.
- Consumer timeout did not prove Incident API avoided side effects.
- Retries used fresh request IDs, preventing deduplication from recognizing the same operation.
- Incident API lacked uniqueness constraints per correlation key.
- Paging workflow trusted each incident ID as an independent incident.
- No end-to-end metrics tracked correlation IDs.
- Manual fallback lacked markers to suppress duplicate actions.

### 18.3. Response

1. IC activates manual fallback and designates one incident record as the source of truth.
2. Incident Tool Owner reconciles both records while keeping audit trails.
3. Paging owner halts duplicate pages per authority and verifies on-call ACK.
4. Bridge opens on an approved backup channel.
5. Scribe logs event IDs, incident IDs, manual actions, and next checkpoints.
6. Duplicate records are never deleted; marked `duplicate`/`linked` per policy.
7. Once APIs recover, workflow retries are audited and reconciled prior to resuming.

### 18.4. Improvements

- Adopt stable idempotency keys derived from correlation/business operations.
- Enforce uniqueness constraints or atomic upserts per incident correlation scope.
- Separate `accepted`/`created`/`completed` states.
- Add end-to-end latency and duplicate metrics.
- Test crashes/timeouts after side effects but before ACKs.
- Add manual action markers and switchback reconciliation.
- Rehearse collaboration API outages concurrent with incident API timeouts.

### 18.5. Lesson Learned

Never infer "timeout means not created." Retries require idempotency; incident records require correlation; paging requires per-incident deduplication; fallbacks require a single source of truth and reconciliation. Monitoring individual service health alone misses end-to-end failures.

## 19. Sample Runbook: Integration Event Flow Degraded

~~~markdown
# Incident automation integration degraded

## A. Detection
- Incident ID / severity / UTC:
- Event source:
- Producer / adapter:
- Broker / transport:
- Consumer / workflow:
- Downstream system:
- Failure mode:
- First observed / last good event:
- Correlation ID / event references:

## B. Impact
- Critical events delayed/lost/duplicated:
- Incident records affected:
- Paging delivery/ACK affected:
- Workflow actions affected:
- Customer/business impact:
- Unknowns:

## C. Containment and authority
- IC / delegated authority:
- Integration owner:
- Security owner if suspected compromise:
- Change/fallback approval:
- Stop conditions:
- Manual mode activated? At UTC:
- Temporary source of truth:

## D. Pipeline checks
- Producer publish status:
- Broker receipt/lag:
- Consumer status/error:
- Retry attempts/budget:
- DLQ count/age:
- Schema version:
- Auth/signature status:
- Downstream response and side effect:
- Duplicate/idempotency state:

## E. Recovery
- Dependency health verified:
- Credential/schema/permission verified:
- Backlog and DLQ disposition:
- Manual actions reconciled:
- Replay approval and scope:
- Duplicate/action suppression:
- End-to-end synthetic event result:
- IC/tool owner switchback approval:

## F. Closure
- Critical event coverage:
- Incident/paging/action records reconciled:
- Residual risk:
- Open actions / owners / due dates:
- Evidence references:
- Post-incident review owner:
~~~

## 20. Metrics and SLOs for Integration Reliability

### 20.1. Measuring Business Outcomes

A critical integration should have outcome-based objectives, such as:
- Percentage of critical alerts converted into scoped incident records.
- Percentage of pages delivered and ACKed within targets.
- End-to-end event latency from source to action.
- Rate of duplicate events causing unintended side effects.
- DLQ event rate and oldest message age.
- Time to activate fallback.
- Time to reconcile post-recovery.
- Percentage of incident actions with complete audit trails.

Define denominators, severities, business hours, exclusions, and observation windows. API availability SLOs cannot substitute for event-to-action SLOs.

### 20.2. Leading and Lagging Indicators

| Leading indicator | Lagging indicator |
| --- | --- |
| Queue age, retry budget, consumer lag | Missed critical page |
| Contract test pass rate | Schema-related incident |
| Synthetic event success | Incident workflow failure |
| DLQ alerts and age | Permanently unprocessed event |
| Credential expiry monitoring | Auth outage |
| Fallback drill success | Response delay during live outage |
| Reconciliation gap monitoring | Late discovery of duplicate or missing actions |

### 20.3. Do Not Hide Failures Behind Retries

If a final retry succeeds yet latency breached the response objective, the integration may still have failed operationally. Record initial failures, retry counts, and end-to-end delays. Retry success does not erase the original failure.

## 21. Anti-Patterns and Fixes

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| Treating HTTP 200 as action complete | Misses downstream failures | Separate accepted/processed/completed/verified |
| Retrying every error | Amplifies load and repeats side effects | Classify errors, retry budgets, backoff |
| New idempotency key per retry | Duplicates go undetected | Stable key per business operation |
| Assuming end-to-end exactly-once | Lost or doubled side effects | At-least-once + idempotency + reconciliation |
| Monitoring broker health alone | Unknown whether actions succeeded | E2E synthetic events and outcome metrics |
| Replaying entire DLQ unreviewed | Stale/duplicate actions trigger | Review, approve, scope, and reconcile |
| Raising concurrency on backlog | Overloads downstream | Backpressure and capacity guardrails |
| Schema changes without contract tests | Consumer crashes or misparses payloads | Versioning and compatibility matrices |
| Single event timestamp | Cannot locate delay hops | Store occurred/published/received/processed |
| Fallback lacking manual markers | Automation repeats actions post-recovery | Shared source of truth and dedup |
| Shared credentials | Wide blast radius, poor audits | Dedicated identities, least privilege |
| Logging full payloads | Leaks PII/secrets | Data minimization and redaction |
| Fault injection without safety controllers | Tests create live incidents | Scope, approvals, stop rules, cleanup |
| Unowned DLQs | Events sit forever | Owners, alerts, retention, and dispositions |
| Closing incidents when queue depth hits 0 | Messages may be dropped or misprocessed | Reconcile business state and event counts |

## 22. Practice Exercises and Suggested Answers

### Exercise 1 — Timeout After Side Effect

Consumer calls Incident API. Request times out, yet the incident record may have been created.

**Suggested answer:** Never retry as a new operation. Query by correlation/idempotency key; if absent, retry with the exact same key. Test duplicate paths and preserve audit trails.

### Exercise 2 — Consumer Crash After Processing

Consumer completes an action, then crashes prior to ACK.

**Suggested answer:** Broker may redeliver. Consumer needs idempotency/deduplication or idempotent downstream operations; tests must confirm zero duplicate side effects.

### Exercise 3 — Out-of-Order Recovery Event

A recovery event arrives before `alert fired`.

**Suggested answer:** State machine must reject illegal transitions or hold pending events for reconciliation; never let stale events overwrite newer state. Log audits and alert on sequence/time inconsistencies.

### Exercise 4 — Schema Adds New Enum

Producer introduces a severity value unknown to old consumers.

**Suggested answer:** Contract tests catch unknown enums. Consumers apply safe policies like quarantine/unknown state instead of mapping arbitrarily to low severity. Roll out with compatibility windows.

### Exercise 5 — Retry Storm

Producer, gateway, and consumer each retry every error 5 times.

**Suggested answer:** Assign retry rights by boundary, set overall retry budgets, add exponential backoff + jitter, circuit breakers, and retry-amplification metrics.

### Exercise 6 — DLQ Spike

A schema mismatch rapidly fills the DLQ.

**Suggested answer:** Alert owner, classify events/versions, restore consumer/schema compatibility, confirm replay safety, replay in small batches, watch duplicates, and reconcile.

### Exercise 7 — Paging Provider Failure

Critical events enter the broker, yet the paging provider sends no pages.

**Suggested answer:** Monitor delivery/ACK outcomes, trigger approved backup provider/phone tree, record manual action markers, and never treat publish success as responder notified.

### Exercise 8 — Expired Credential

Webhook signatures fail right after credential rotation.

**Suggested answer:** Inspect rotation sequence, consumer secret version, and clock/replay window; never turn off signature validation. Recover via secret manager, test valid/invalid signatures, and audit.

### Exercise 9 — Queue Age Drops Yet Actions Are Missing

After replay, queue depth hits 0, yet the incident record lacks certain actions.

**Suggested answer:** Queue depth does not prove completion. Reconcile event sources, broker, consumer processed stores, incident records, and manual logs; locate missing events/actions and resolve with approval.

### Exercise 10 — Manual and Automation Running Together

IC activates manual fallback, yet automation recovers on its own and starts creating tasks.

**Suggested answer:** Enforce a shared source of truth, set manual action markers, pause/guard automation under authority, and reconcile prior to resuming. Never let both paths execute the same action.

### Exercise 11 — Duplicate Alert or Two Incidents?

Two events share the same service and symptom within a short window.

**Suggested answer:** Compare scope, correlation, affected entities, and business context. Deduplication relies on more than matching payloads or proximity in time; apply grouping and reopen policies.

### Exercise 12 — Late Event After Incident Resolved

An old alert arrives after the incident has closed.

**Suggested answer:** Check event time, sequence, source, and incident correlation. Never auto-reopen without verified new impact; record the stale event and follow state transition policies.

### 40-Minute Tabletop Drill

- **Minutes 0–5:** Facilitator injects synthetic critical alert and asks to verify event flow.
- **Minutes 5–10:** Event API times out after creating incident record; consumer retries.
- **Minutes 10–15:** Broker delivers duplicate; paging provider sends two pages.
- **Minutes 15–20:** New schema version causes one consumer to reject events.
- **Minutes 20–25:** Collaboration API goes unavailable; IC switches to manual fallback.
- **Minutes 25–30:** Provider recovers; DLQ backlog needs handling.
- **Minutes 30–35:** Team reconciles manual actions and automation state.
- **Minutes 35–40:** Debrief, findings, owners, and retest plan.

Observer checks:
- Did the team separate publish/accept/process/complete?
- Did they use correlation and idempotency keys?
- Was retry amplification avoided?
- Did duplicates/out-of-order events corrupt state?
- Did DLQs have owners and replay controls?
- Were security/authorization maintained?
- Did fallback have a single source of truth and markers?
- Did recovery include reconciliation and evidence?
- Did metrics reflect business outcomes?

## 23. Operational Checklist

**Before deploying integrations**
- [ ] Event contracts, schema versions, and owners are published.
- [ ] Producer/consumer compatibility is tested.
- [ ] Delivery/ACK semantics are documented.
- [ ] Idempotency, deduplication, and ordering are designed.
- [ ] Retry budgets, timeouts, backoff, and DLQs have owners.
- [ ] Auth, authorization, secret rotation, and data classification are verified.
- [ ] End-to-end correlation and auditing are configured.
- [ ] Fallback/manual procedures are approved.

**During an incident**
- [ ] Identify which boundary is failing.
- [ ] Inspect event IDs/correlation IDs and timestamps.
- [ ] Separate publish, accepted, processed, and completed.
- [ ] Check duplicates, lag, retries, and DLQs.
- [ ] Never replay or retry blindly.
- [ ] Activate fallback under authority when triggers fire.
- [ ] Record manual actions and suppress duplicates.
- [ ] Update stakeholders from the authoritative source of truth.

**Post-recovery**
- [ ] Broker/consumer/provider are stable.
- [ ] Backlogs/DLQs have dispositions.
- [ ] Manual actions are reconciled.
- [ ] Event, incident, paging, and task records match.
- [ ] End-to-end synthetic tests pass.
- [ ] Residual risks and open actions have owners.
- [ ] Postmortem and contract/runbook updates are scheduled.

## 24. Key Takeaways

An integration is trustworthy only when events flow from source to business outcome with accurate semantics, full observability, and safe recovery. Define contracts, owners, and ACK boundaries; distinguish delivery from processing; apply idempotency on retries; handle duplicates, out-of-order arrivals, schema mismatches, and poison messages; cap retries to prevent amplification; and assign DLQ owners and replay controls. Protect pipelines with least privilege, authentication, authorization, and data minimization. Measure end-to-end event-to-action instead of individual component uptime.

Testing must span happy paths, negative paths, fault injection, and recovery/reconciliation. Rehearse fallbacks with manual markers and a single source of truth. Once dependencies recover, never blindly flip automation back on; reconcile events, actions, incidents, and paging records prior to switchback. A published alert does not mean on-call was notified; an empty queue does not mean all actions completed.

**Good automation helps humans respond quickly and consistently. Trustworthy automation also signals when it is no longer reliable, stops on time, and hands coordination safely back to humans.**
