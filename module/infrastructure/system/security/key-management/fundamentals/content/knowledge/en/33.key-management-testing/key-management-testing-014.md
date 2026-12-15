# Test audit event

Audit event testing verifies that a key management system accurately records what happened, the exact actor, resource, operation, outcome, and sufficient evidence for future investigation. An Encrypt API returning success does not prove auditing works. Tests must verify events are created, traverse the pipeline, preserve exact semantics, expose no key material, and are queryable by request or correlation ID.

In key management, audit events are part of the security controls. Operations such as create/import/rotate/disable/destroy, encrypt/decrypt/wrap/unwrap/sign, key policy updates, grant issuance, backup restores, and secret access all require recording per applicable requirements. Events lacking actor or key version can leave incident responders unable to tell who used which key. Events logged as success before the provider finishes can fabricate false evidence. Events containing plaintext, private keys, or tokens turn logs into a leakage channel.

This lesson explains how to design audit event tests from schema contracts to end-to-end pipelines: defining coverage, checking event semantics, success/denied/failure paths, correlation, timestamps, retries/deduplication, gap detection, integrity, provenance, redaction, access control, retention, and investigation readiness.

## 1. Objectives and scope

After this lesson, readers should be able to:

- Explain audit events and their role in key management.
- Distinguish audit events from application logs, metrics, traces, alerts, and incidents.
- Build an event coverage matrix for every operation and lifecycle transition.
- Verify schemas, mandatory fields, data types, versions, and compatibility.
- Verify actor, action, resource, key version, tenant, outcome, and reason.
- Test differences between attempted, accepted, completed, denied, and failed events.
- Test events across KMS/HSM, IAM, secret managers, PKI, and applications.
- Verify request IDs, trace IDs, correlation IDs, and provider operation IDs.
- Test timestamps, clock skew, event ordering, late arrivals, and duplicates.
- Detect missing, out-of-order, tampered, or forged events.
- Verify redaction and prevent logs from leaking key material, secrets, tokens, or plaintext.
- Test access controls, retention, exports, and evidence integrity.
- Write unit, contract, integration, and end-to-end tests.
- Design safe, repeatable fixtures and test data.
- Evaluate test coverage and handle audit pipeline failures.

The scope is testing audit events in cryptographic key management systems. Actual field names and semantics must conform to your deployed providers, internal schemas, and audit policies.

## 2. What is an audit event?

An audit event is a structured record describing a security-relevant action, decision, or state transition. Events must contain enough information to answer who did what, to which resource, when, from where, with what result, and which request the operation belonged to.

Examples:

- Workload payments-api called Decrypt on key version 7.
- An operator modified a key policy.
- IAM granted Unwrap permission to a service account.
- KMS denied a request because the key was disabled.
- HSM recorded an operator login or tamper alarm.
- Secret manager issued a new lease or revoked a lease.
- A workflow scheduled deletion and the provider returned pending deletion.

Audit events should be emitted by trusted components observing the operation. Never treat client-asserted payloads as proof of actor or outcome unless verified through identity/provider context.

## 3. Distinguishing audit events from logs, metrics, traces, and alerts

| Data type | Purpose | Example |
|---|---|---|
| Audit event | Evidence of an action or decision | Principal A called Decrypt on key K |
| Application log | Diagnostics for execution flows | Request validation failed |
| Metric | Time-series volume/status measurement | decrypt_requests_total |
| Trace | Following a single request across services | Trace from API to KMS adapter |
| Alert | Signal notification requiring investigation | Decrypt spike above baseline |
| Incident | Response coordination record | Workload credential suspected exposed |

A trace may hold span metadata, but does not replace audit records with proper retention and integrity. Metrics show total Decrypt counts without identifying specific key versions. Alerts are analysis outputs, not source events.

Audit event tests must inspect the exact required data type and storage sink. Never treat an application log line saying "decrypt succeeded" as proof that a KMS audit event was recorded.

## 4. Audit sources to test

| Source | Events to verify |
|---|---|
| KMS | Create, import, encrypt, decrypt, wrap, unwrap, sign, verify, disable, rotate, schedule deletion, destroy |
| HSM | Login, logout, role change, partition change, key generation, backup/restore, tamper |
| IAM/Identity | Authentication, MFA, role assignment, grant, policy change, session revoke |
| Secret manager | Read, version create, rotate, lease issue, renew, revoke, access denied |
| PKI/CA | Certificate issue, renew, revoke, CRL/OCSP update, CA policy change |
| Key service/application | Business authorization, key reference, request outcome, tenant context |
| Backup/recovery | Backup create, restore start/completion, integrity failure |
| CI/CD | Workload identity, secret injection, pipeline permission change, deployment |
| Audit pipeline | Collect, parse, normalize, enrich, store, export, retention/delete |

Each source needs an owner, audit enablement method, retention, delivery mode, failure behavior, and test method. Providers may omit events for some operations or emit them only via control-plane audit services. Confirm actual semantics before writing assertions.

## 5. Event coverage matrix

Before testing, list operations and expected events. This exposes gaps that a handful of happy-path tests miss.

| Operation | Expected event | Key fields |
|---|---|---|
| Create key | key.created | actor, key ID, algorithm, purpose |
| Import key | key.imported | actor, source/reference, key ID, custody context |
| Encrypt | key.encrypt | principal, key ID/version, request ID, outcome |
| Decrypt | key.decrypt | principal, key ID/version, tenant, outcome |
| Wrap/unwrap | key.wrap / key.unwrap | KEK ID/version, wrapped-key reference, outcome |
| Rotate | key.rotated | old/new version, reason, workflow ID |
| Policy update | key.policy.changed | actor, policy revision, before/after reference |
| Grant create/revoke | key.grant.created / revoked | grantee, action, resource scope |
| Disable | key.disabled | actor, key ID/version, reason |
| Schedule deletion | key.destroy.scheduled | approval reference, deletion date |
| Destroy | key.destroyed | provider operation ID, final state |
| Access denied | key.operation.denied | actor, action, resource, reason |
| Backup restore | key.restore.started/completed | backup ID, key ID/version, result |

Event names in the table are an illustrative taxonomy. If providers emit different names, mappers must preserve the original event name and map to a versioned canonical event type.

The coverage matrix should also include columns for test ID, source, expected outcome, required fields, privacy rules, retention class, and owner. Every security-relevant operation needs at least one success test and one denial/failure test.

## 6. Event schema and required fields

An audit schema typically requires these field groups:

| Group | Example fields | Purpose |
|---|---|---|
| Identity | event_id, source_event_id | Identification and deduplication |
| Type | event_type, schema_version | Event interpretation |
| Time | event_time, observed_time, ingested_time | Timeline and latency |
| Actor | actor_id, actor_type, auth_context | Who performed it |
| Action | action, operation_category | What occurred |
| Resource | key_id, key_version, tenant_id | Which key was affected |
| Context | environment, workload_id, source_ip | Operation context |
| Correlation | request_id, trace_id, correlation_id | Linking workflows |
| Result | outcome, reason_code, provider_status | Actual outcome |
| Provenance | source_system, collector_id, integrity_ref | Origin and integrity |

Not every source provides all fields. Schemas must distinguish required, optional, nullable, and unavailable fields. If a source lacks a field, record absent/unknown explicitly per schema; never backfill fake values to force tests to pass.

### Example event metadata

~~~~json
{
  "eventId": "evt-8c21",
  "schemaVersion": "1.2",
  "eventType": "key.decrypt",
  "eventTime": "2026-11-28T04:15:22.418Z",
  "observedTime": "2026-11-28T04:15:22.611Z",
  "sourceSystem": "kms-prod",
  "sourceEventId": "provider-784120",
  "actor": {
    "id": "workload:payments-api",
    "type": "workload"
  },
  "resource": {
    "keyId": "key-payments-tenant-42",
    "keyVersion": "v7",
    "tenantId": "tenant-42"
  },
  "action": "Decrypt",
  "requestId": "req-7b3a",
  "traceId": "4bf92f3577b34da6a3ce929d0e0e4736",
  "correlationId": "payment-job-2026-11-28-01",
  "outcome": "success",
  "reasonCode": null
}
~~~~

This sample event holds metadata only. Never include key bytes, plaintext, passwords, bearer tokens, secret values, or raw Authorization headers.

## 7. Testing event semantics

An event must accurately reflect the phase of the operation. Common states:

- attempted: request was sent or received for processing.
- accepted: provider accepted the request, though the operation may not yet be finished.
- completed: operation finished with a confirmed outcome.
- denied: policy or authorization rejected the operation.
- failed: operation was processed but failed.
- unknown: outcome cannot be determined, typically due to timeout or connection loss.

Never emit completed/success events before having proof the operation completed. For asynchronous deletion, a schedule-accepted event does not mean the key is already destroyed. On provider timeouts, the outcome may be unknown and require reconciliation.

Tests must verify both event type and outcome. Checking merely that an event exists is insufficient.

## 8. Distinguishing actor, requester, and executor

In automated workflows, the initiating user may differ from the executing workload:

- requester: person or service initiating the request.
- approver: person confirming/approving the request.
- executor: service identity calling KMS/HSM.
- effective principal: identity recorded by the provider as calling the API.
- resource owner: person/team accountable for the key.

Schemas should distinguish these roles where relevant. Never log the requester as the actor of a provider event when an executor service actually called KMS. Tests should verify actor_id in the KMS event matches the provider principal while requester/approver are linked via workflow audit events.

## 9. Testing schema contracts

Contract tests verify that producers and consumers interpret the same schema identically.

Assertions:

- Schema version is valid.
- Event type belongs to the published taxonomy.
- Required fields are non-null and non-empty.
- Timestamps parse in the specified format.
- Outcome belongs to the valid enum.
- Key ID/version is not replaced by an ambiguous alias.
- Numeric/string/boolean fields have exact types.
- Event payloads comply with size limits.
- Unknown fields follow compatibility policy.
- Legacy events remain supported by consumers during migration windows.
- Breaking changes increment schema version and provide migration plans.

Run contract tests against payloads generated by actual producers as well as fixtures representing every supported version. Handwritten JSON samples can miss real serializer bugs.

## 10. Unit tests for audit publishers

Unit tests focus on ensuring components emit accurate events on success and failure.

Verify:

- Event type and action are exact.
- Actor is derived from authenticated security context.
- Resource is the resolved key ID/version.
- Tenant and environment are accurate.
- Request/correlation IDs propagate.
- Outcome reflects the real result.
- Reason codes are present on denied/failed events.
- No secrets or plaintext appear in fields.
- A single operation does not emit duplicate success events.
- Exceptions in the audit publisher are handled per policy.

Do not mock all logic and assert only that publish was called. Verify event contents and exact emission timing relative to operation state.

## 11. Testing the success path

For a successful Encrypt or Decrypt, tests should execute the operation through the service or provider test double and then query the audit sink.

Example conditions:

1. Valid principal calls the operation.
2. Provider returns success.
3. Event arrives within the delivery SLA.
4. Event carries exact actor, action, key ID/version, and tenant.
5. Outcome is success/completed per semantics.
6. Provider operation ID or request ID is persisted.
7. No field contains key material or plaintext.
8. Event is retrievable by event ID and correlation ID.

Tests must prove events reflect the real operation. If the provider errors after the application already emitted success, the test must fail.

## 12. Testing denied and authorization failure paths

Denied events matter because consecutive denials can signal brute force, privilege probing, or misconfiguration.

Test cases:

- Principal lacking Decrypt permission.
- Principal from another tenant.
- Disabled or revoked key.
- Unsuitable key purpose.
- Approval missing required quorum.
- Request using an invalid key version.
- Unsatisfied policy condition.
- HSM partition disallowing the operator.
- Expired credential or revoked session.

Events must record outcome denied and a reason code specific enough for analysis. Never log the credential, token, or secret content that triggered denial. Never emit a success event when the provider denies the operation.

## 13. Testing provider failures and indeterminate outcomes

Provider failures differ from authorization denials. Scenarios:

- KMS returns service unavailable.
- HSM loses connection.
- Request times out before knowing whether the provider received it.
- Provider returns throttling.
- Asynchronous operation not yet complete.
- Response parsing fails.
- Network connection resets after the provider executed.

Tests must verify events carry the appropriate failure or unknown outcome. On timeouts, never assume the operation failed. If the provider returned an operation ID, events must preserve that ID for reconciliation.

Never emit two completed events merely because the client retried. An attempted event per try is acceptable, while operation-level completion must bind to the same operation identity and provider state.

## 14. Testing events across the key lifecycle

The key lifecycle has multiple steps, and each step must be logged per semantics.

~~~~mermaid
flowchart TD
    A[Create key]
    B[Activate]
    C[Use key]
    D[Rotate]
    E[Retire old version]
    F[Schedule deletion]
    G[Destroy confirmed]
    A --> B --> C --> D --> E --> F --> G
~~~~

Test per transition:

- Create: key ID, algorithm, purpose, and owner.
- Activate: state transition and actor.
- Rotate: old/new versions and workflow reference.
- Retire: no new-write operations per policy.
- Schedule deletion: deletion date and approval reference.
- Cancel deletion: actor, reason, and provider state.
- Destroy: emit completed only when the provider confirms final state.

If a state transition is rejected, events must reflect denied/failed and key state must not be recorded as transitioned.

## 15. Correlation and propagation tests

Audit events from multiple services must link via stable identifiers.

Common IDs:

| ID | Scope |
|---|---|
| event_id | Single event |
| source_event_id | Single event at source |
| request_id | Single request boundary |
| trace_id | Single distributed trace |
| correlation_id | Long-running workflow |
| provider_operation_id | Single KMS/HSM operation |
| incident_id | Later-linked incident |

Test propagation across API gateways, applications, key services, KMS adapters, and event collectors. Verify IDs are not altered or dropped across async queues, retries, and batch workers.

Do not assume events sharing a correlation ID represent the same action. Inspect actor, resource, and operation. A rotation workflow may emit thousands of events; correlation is only a grouping attribute.

## 16. Timestamps, ordering, and clock skew

Pipelines may receive events late or out of order. Tests must distinguish:

- event_time: when the source recorded the action occurring.
- observed_time: when the collector received the event.
- ingested_time: when storage wrote the event.
- processed_time: when the detection engine processed the event.

Test:

- UTC timestamps parse properly.
- Original timezone preserved if provided by source.
- Late-arriving events are still stored.
- Event ordering relies on event_time/sequence appropriately, not solely ingest_time.
- Out-of-bounds clock skew receives a quality flag.
- Anomalous timestamps do not cause silent event drops.
- Sequence gaps are detected.
- Causal order is not inferred merely from close timestamps.

Tests should use controllable clocks or fixed timestamp fixtures rather than sleeping or depending on test runner wall clocks.

## 17. Duplicates, retries, and idempotency

Many pipelines use at-least-once delivery, meaning events can arrive multiple times. Consumers must handle duplicates safely.

Test:

- Resending the same source_event_id.
- Sending events with identical content yet distinct event IDs.
- Retries after collector timeouts.
- Provider responses lost after operation completion.
- Consumer restarts mid-processing.
- Batches replayed from dead-letter queues.

Deduplication typically keys off source system + source event ID or a defined idempotency key. Never deduplicate solely by timestamp and payload, since two distinct valid operations can appear identical.

Expected outcome: raw deliveries may appear multiple times per delivery semantics, but normalized events/incidents/actions must not be duplicated outside policy.

## 18. Completeness and audit gap detection

Completeness tests determine how many operations occurred versus how many events were collected.

Reconciliation approaches:

- Provider operation counts against received event counts.
- Sequence numbers or checkpoints.
- Collector offsets and queue lag.
- Event ID ranges.
- Batch manifests and checksums.
- Periodic synthetic canary operations.
- Provider reconciliation APIs where supported.

Tests generate an intentional operation and verify end-to-end event arrival. Also inject collector outages or queue saturation to ensure gaps are detected and alerted.

You cannot prove zero log loss merely by querying a few present events. Verify completeness per source, time window, and operation scope.

## 19. Integrity and provenance tests

Audit events can be modified, deleted, or forged before reaching storage. Integrity tests must cover:

- Hashes/digests computed at ingestion boundaries.
- Digests verified upon readback.
- Signatures/manifests verifiable against an independent trust anchor.
- Source systems and collector identities recorded.
- Sequences/checkpoints detecting missing or suspiciously reordered events.
- Events tampered post-ingest failing verification.
- Unauthorized deletes/updates rejected.
- Exported evidence preserving digests and provenance.
- Audit signing keys kept outside the blast radius of the audited system.

Hashes only prove data matches stored digests; they do not inherently prove the event source is trustworthy. Signatures also do not prove event semantics are truthful if the producer was compromised. Tests must verify both source trust and integrity chains.

## 20. Privacy and redaction tests

Audits require sufficient forensic data without storing secrets.

Never log:

- Raw DEKs, KEKs, private keys, or HSM PINs.
- Passwords, API keys, client secrets, or bearer tokens.
- Plaintext before or after Decrypt.
- Full Authorization headers or cookies.
- Secret manager response bodies.
- Recovery shares or escrow packages.
- Wrapped key blobs unless permitted by policy.

You may log key ID/version, secret ID/version, operation, actor, outcome, provider operation ID, and safe evidence references.

Redaction tests should use synthetic sentinels such as TEST_SECRET_DO_NOT_STORE, then scan raw events, normalized events, dead-letter queues, error logs, and test reports. Checking only UI masking is insufficient; raw storage must also remain free of sensitive values.

## 21. Access control and retention tests

Verify who can read, export, modify, or delete audit events.

Tests:

- Analysts read only events within their granted scope.
- Application runtimes lack permissions to modify/delete audits.
- Key operators cannot alter evidence of their own actions.
- Exports require authorization and emit access audits.
- Retention policies apply appropriately per event type.
- Legal holds block deletion when active.
- Expired events are processed per retention policy.
- Backup/restore of the audit store preserves integrity.
- Search APIs block unauthorized cross-tenant queries.
- Redaction or privacy deletion does not break integrity of remaining retained evidence.

Test retention using controllable clocks/test environments or lifecycle policy simulators. Never delete real production logs to prove retention.

## 22. Testing the audit pipeline end-to-end

A reference pipeline:

~~~~mermaid
flowchart LR
    K[KMS/HSM operation]
    P[Provider audit source]
    C[Collector]
    N[Normalize and validate]
    Q[Durable queue]
    S[Audit storage]
    I[SIEM/search]
    K --> P --> C --> N --> Q --> S --> I
~~~~

End-to-end tests must verify:

1. Execute an operation in a test account/project.
2. Provider emits an audit event.
3. Collector retrieves the exact source event.
4. Parser preserves the raw event and produces the normalized event.
5. Schema validation succeeds.
6. Queue delivery neither drops nor semantically duplicates the event.
7. Storage persists the event with retention/access policies.
8. Search API retrieves by event ID, key ID, and request ID.
9. SIEM receives the event or detection signal within SLA.
10. Exported evidence retains provenance and integrity.

When provider auditing has variable latency, use bounded polling with explicit deadlines instead of fixed sleeps. Tests must report timeouts with diagnostics covering source, collector lag, and queue state.

## 23. Testing audit pipeline failures

An audit sink may go down while key operations continue. Policy must define behavior by operation class.

| Operation | Applicable failure policy |
|---|---|
| Encrypt/decrypt runtime | Durable local buffer, alert, and handle per risk/availability policy |
| Change key policy | Halt if mandatory audit cannot be written |
| Export key material | Fail closed or ban export per policy |
| Schedule deletion/destroy | Halt if mandatory audit cannot be written |
| HSM ceremony | Use approved alternate audit path and reconcile later |
| Read-only metadata | May queue events if controls are not weakened |

Tests must prove actual behavior matches the chosen policy. Never assume every operation fails closed or fails open. When using buffers, test durability, capacity, encryption, access control, and post-recovery replay.

## 24. Java 17: modeling an audit event

The record example below stores operation metadata. It has no fields for key bytes, plaintext, or secret values.

~~~~java
import java.time.Instant;
import java.util.Objects;

public record KeyAuditEvent(
        String eventId,
        String schemaVersion,
        String eventType,
        Instant eventTime,
        Instant observedTime,
        String sourceSystem,
        String sourceEventId,
        String actorId,
        String actorType,
        String action,
        String keyId,
        String keyVersion,
        String tenantId,
        String requestId,
        String correlationId,
        String outcome,
        String reasonCode
) {
    public KeyAuditEvent {
        Objects.requireNonNull(eventId);
        Objects.requireNonNull(schemaVersion);
        Objects.requireNonNull(eventType);
        Objects.requireNonNull(eventTime);
        Objects.requireNonNull(observedTime);
        Objects.requireNonNull(sourceSystem);
        Objects.requireNonNull(sourceEventId);
        Objects.requireNonNull(actorId);
        Objects.requireNonNull(actorType);
        Objects.requireNonNull(action);
        Objects.requireNonNull(keyId);
        Objects.requireNonNull(keyVersion);
        Objects.requireNonNull(tenantId);
        Objects.requireNonNull(outcome);

        if (eventId.isBlank() || sourceEventId.isBlank()
                || keyId.isBlank() || actorId.isBlank()) {
            throw new IllegalArgumentException(
                    "Required audit identifiers are missing"
            );
        }
    }
}
~~~~

In production, event time and observed time may invert due to clock skew or differing collector/source clocks. Do not throw exceptions merely because observedTime precedes eventTime; retain the event and attach a timestamp quality flag. This record shows only basic field validation; timestamp anomalies belong in the normalizer.

## 25. Java 17: testing publishers with JUnit 5

The example below verifies events are emitted after successful operations without logging secrets. AuditSink acts as a test double to inspect event contents.

~~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotNull;

import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;

final class KeyAuditPublisherTest {
    record AuditEvent(
            String actorId,
            String action,
            String keyId,
            String keyVersion,
            String outcome,
            String requestId,
            String payload
    ) {}

    interface AuditSink {
        void publish(AuditEvent event);
    }

    static final class InMemoryAuditSink implements AuditSink {
        private final List<AuditEvent> events = new ArrayList<>();

        @Override
        public void publish(AuditEvent event) {
            events.add(event);
        }

        List<AuditEvent> events() {
            return List.copyOf(events);
        }
    }

    static final class KeyService {
        private final AuditSink sink;

        KeyService(AuditSink sink) {
            this.sink = sink;
        }

        String decrypt(
                String actorId,
                String keyId,
                String keyVersion,
                String requestId
        ) {
            String plaintext = "test-data";
            sink.publish(new AuditEvent(
                    actorId,
                    "Decrypt",
                    keyId,
                    keyVersion,
                    "success",
                    requestId,
                    null
            ));
            return plaintext;
        }
    }

    @Test
    void publishesMetadataAfterSuccessfulDecrypt() {
        InMemoryAuditSink sink = new InMemoryAuditSink();
        KeyService service = new KeyService(sink);

        String plaintext = service.decrypt(
                "workload:payments",
                "key-tenant-42",
                "v7",
                "req-123"
        );

        assertEquals("test-data", plaintext);
        assertEquals(1, sink.events().size());

        AuditEvent event = sink.events().get(0);
        assertEquals("workload:payments", event.actorId());
        assertEquals("Decrypt", event.action());
        assertEquals("key-tenant-42", event.keyId());
        assertEquals("v7", event.keyVersion());
        assertEquals("success", event.outcome());
        assertEquals("req-123", event.requestId());
        assertNotNull(event.keyId());
        assertFalse(String.valueOf(event.payload()).contains("test-data"));
    }
}
~~~~

This snippet uses List.get(0), compatible with Java 17. The test double illustrates the contract only; production services must emit events based on real provider results, handle denied/failure cases, and ensure audit exceptions do not corrupt operation outcomes.

## 26. Testing denied paths and preventing secret logging

Additional tests should verify both denial and redaction:

~~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

@Test
void redactsCredentialMaterialBeforePublishingDeniedEvent() {
    InMemoryAuditSink sink = new InMemoryAuditSink();
    String fakeToken = "TEST_SECRET_DO_NOT_STORE";
    String rawPayload = "reason=POLICY_DENIED; credential=" + fakeToken;
    String safePayload = AuditRedactor.redact(rawPayload);

    AuditEvent event = new AuditEvent(
            "user:operator-7",
            "Decrypt",
            "key-prod-42",
            "v3",
            "denied",
            "req-denied-9",
            safePayload
    );
    sink.publish(event);

    String storedPayload = sink.events().get(0).payload();

    assertEquals("denied", sink.events().get(0).outcome());
    assertFalse(storedPayload.contains(fakeToken));
    assertTrue(storedPayload.contains("[REDACTED]"));
}
~~~~

AuditRedactor is the application's redaction component that must be tested separately; tests must call the actual production implementation rather than writing a substitute function inside tests. Use synthetic sentinels, never real credentials. In real pipelines, scan raw events, normalized events, retry queues, dead-letter queues, application error logs, and exported test reports. Redaction only at the search UI is insufficient.

## 27. Testing event contracts across schema versions

When schemas evolve, consumers may misparse or drop critical fields. Tests should include:

- Fixtures for every supported schema version.
- Required field validation.
- Enum validation.
- Backward compatibility tests.
- Unknown field handling.
- Migration tests across schema versions.
- Payload size limits.
- Invalid timestamp/type tests.
- Producer serialization tests.
- Consumer parser tests.

Never silently drop unparseable events. Route raw events to access-controlled quarantine/dead-letter storage, alert on parser failures, and support replay after fixing parsers.

## 28. Safe test data and environments

Audit tests can generate long-lived logs. Use test accounts/projects, dummy keys, and synthetic data.

Principles:

- Never use production keys or production secrets.
- Use freshly generated test keys with lifecycle cleanup.
- Never place real secrets in fixtures or test assertions.
- Use synthetic tenants and test workload identities.
- Never log sensitive plaintext in test logs.
- Never test destroy on keys protecting real data.
- Run destructive lifecycle tests in sandboxes or provider simulators.
- Verify logs/test reports also leak no material.
- Clean up test resources per TTL and policy.
- Attach test markers to distinguish test events from production events.

When verifying real provider auditing, use isolated accounts/projects and restrict scope. Never weaken production logging or retention just to speed up tests.

## 29. Testing audit store access control

Audit stores often hold sensitive metadata such as tenant IDs, actors, key usage, and incident context. Access control tests must cover:

- Runtime workloads lack permission to modify/delete audit events.
- Key operators read only events within their granted role/scope.
- Auditors can retrieve evidence without modifying contents.
- Cross-tenant searches are denied.
- Exports require authorization and generate access events.
- Retention admins cannot silently delete events under legal hold.
- Break-glass access has a TTL and is audited.
- Search results never return redacted secrets.
- Backup/restore preserves integrity metadata.

Test with identities holding distinct permissions rather than mocking a simple isAdmin boolean.

## 30. Testing retention and archiving

Retention policies must be verified per event type and organizational requirements.

Tests:

- Events persist for the duration required by their retention class.
- Expired events are processed per retention policy.
- Legal holds block deletion within scope.
- Archives include manifests/hashes/signatures if required by design.
- Archive restores preserve event IDs, source IDs, and timestamps.
- Search can retrieve archived events per procedure.
- Archive access is audited.
- Lifecycle deletion does not purge events still required for incidents.

Test retention using clocks/test environments or lifecycle policy simulators. Never run tests that purge batches of real production logs.

## 31. Testing detection rules built on audit events

Audit events feed SIEM rules. Detection tests must confirm events carry enough data for rules to trigger accurately.

Example:

~~~~text
WHEN
  key.operation.denied occurs 10 times
  for the same principal within 2 minutes
AND
  at least one later key.operation succeeds
THEN
  create a high-severity alert
  attach source event IDs, principal, key IDs and time range
~~~~

Some tests:

- Decrypt spikes by principal/key/tenant.
- Denied-then-success sequences.
- Policy changes preceding privileged operations.
- Scheduled destruction lacking an approval reference.
- Key usage from unseen workloads/regions.
- HSM tamper or anomalous operator logins.
- Event ingestion gaps during hours with active operations.
- Audit sink outages and synthetic canary failures.

Tests must check false positives with batch jobs, scheduled rotations, and maintenance windows. Detection rules should not assume a single isolated event always indicates compromise.

## 32. Metrics and pass criteria

Trackable metrics:

- Event coverage per operation.
- Percentage of operations with audit events.
- Required-field completeness.
- Schema validation failure rate.
- Collector availability and ingestion lag.
- Duplicate rate.
- Late event rate.
- Sequence gap count.
- Redaction violation count.
- Integrity verification failures.
- Unauthorized audit read/write attempts.
- Retention/archive restore test outcomes.
- Time to search events by request/key ID.

Pass criteria should be explicit:

- Every mandatory operation emits events matching defined semantics.
- Actor/resource/outcome are never lost.
- Denied/failed operations are never misrecorded as success.
- Events contain no secrets or plaintext.
- Correlation IDs and provider operation IDs are preserved.
- Duplicates/gaps are handled per policy.
- Tampering/access-control tests are rejected or detected.
- Search/export/retention meet requirements.

Do not set a blanket coverage percentage without specifying which operations count and which events are mandatory.

## 33. Common testing mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Asserting only API success | Does not prove event was recorded | Query audit sink and assert payload |
| Testing only happy paths | Misses denied/failure paths | Add negative paths |
| Trusting client-generated events | Actor/outcome can be spoofed | Verify provider/authenticated context |
| Comparing timestamps for exact equality | Flaky tests due to clock skew | Use tolerances and quality flags |
| Fixed sleeps waiting for logs | Slow and flaky | Poll with deadlines |
| Not testing duplicates | Incidents get duplicated | Deduplicate by source event ID |
| Not reconciling event counts | Log gaps go undetected | Sequences/checkpoints/reconciliation |
| Masking only in UI | Raw storage still leaks secrets | Redact before ingestion |
| Hashing without checking source | Provenance unassured | Test source/collector trust |
| Using production credentials | Tests risk leakage | Use test identities and dummy secrets |
| Testing destroy on real keys | Risk of data loss | Sandboxes/provider simulators |
| Not testing retention/archiving | Evidence may be lost | Lifecycle and restore tests |

## 34. Real-world scenarios

### Scenario A: Successful Decrypt missing key version

A service calls Decrypt successfully, yet the normalized audit event records only the alias. Incident responders cannot tell which version was used after a rotation.

Contract tests must require immutable key ID/version or equivalent provider resource references. Integration tests create two versions and verify events point to the exact version used.

### Scenario B: Denied request logged as success

The application emits a success event immediately upon receiving a request, before KMS returns a result. KMS denies due to policy, yet the SIEM receives success.

Tests must inject provider-denied responses and verify no completed/success event exists. An attempted event may exist, but outcome must remain clearly distinct.

### Scenario C: Retry creates duplicate audit

The provider completed an operation while the response was lost. The client retried and the publisher emitted two success events for one provider operation.

Tests simulate post-commit timeouts, retry with the same idempotency key, and verify events link via operation ID; consumers deduplicate per source semantics.

### Scenario D: Secret written to dead-letter queue

A parser failed when an event contained an extended field and routed the raw payload to a DLQ. The payload inadvertently held an Authorization header.

Redaction must execute prior to queueing or at a defined boundary. Tests scan the DLQ, retry store, and exports to verify dummy tokens never appear.

## 35. Implementation checklist

### Event contract and coverage

- [ ] Event taxonomy and schema versions defined.
- [ ] Coverage matrix covers key lifecycle and key usage.
- [ ] Actor/resource/action/outcome fields clearly specified.
- [ ] Provider source event names and IDs preserved.
- [ ] Success, denied, failure, and unknown carry distinct semantics.
- [ ] Key ID/version and tenant recorded accurately.

### Pipeline and integrity

- [ ] Contract tests run against realistic producer payloads.
- [ ] Unit, integration, and end-to-end tests exist.
- [ ] Request/trace/correlation/provider operation IDs propagate.
- [ ] Duplicate handling and idempotency implemented.
- [ ] Sequence/gap monitoring and reconciliation implemented.
- [ ] Timestamps and clock skew handled.
- [ ] Integrity/provenance verified.

### Privacy and operations

- [ ] Redaction occurs before storing raw events.
- [ ] Zero key material, secrets, tokens, or plaintext.
- [ ] Audit store enforces access controls and cross-tenant isolation.
- [ ] Retention/legal holds tested.
- [ ] Archive restores preserve integrity.
- [ ] Audit sink failure policies tested.
- [ ] Detection rules have positive and false-positive tests.
- [ ] Test data uses no production secrets.

## 36. Self-check questions

**1. What does audit event testing verify?**

It verifies the system creates, transports, stores, and serves accurate events containing actor, action, resource, outcome, and provenance.

**2. Does an API returning success prove auditing passed?**

No. Query the audit sink and inspect the event payload.

**3. How do audit events differ from application logs?**

Audit events are records with schemas, provenance, integrity, and retention for accountability; application logs primarily support diagnostics.

**4. Why is an event coverage matrix needed?**

To define which operations require events and avoid missing lifecycle transitions or denied paths.

**5. Who should the actor be in a provider event?**

The actual principal authenticated by the provider, typically the workload/executor identity.

**6. Can requester and executor differ?**

Yes. Workflows must link requester/approver to executor/provider events via request or correlation references.

**7. How does attempted differ from completed?**

Attempted indicates only that the request was sent/received; completed requires proof the operation finished.

**8. Is a provider timeout always a failure?**

No. The outcome may be unknown if the provider executed the operation yet the response was lost.

**9. Why does key version matter?**

Aliases can change targets; key version pinpoints the exact material used.

**10. Are request ID and trace ID the same?**

No. Request ID identifies a single request boundary; trace ID follows a distributed flow.

**11. How should duplicate events be handled?**

Deduplicate by source system/event ID or defined idempotency identity.

**12. How are missing events detected?**

Reconcile operation counts, sequences/checkpoints, collector offsets, canaries, and provider reconciliation.

**13. Can ingest timestamps replace event time?**

No. Retain both to handle late arrivals and clock skew.

**14. Does an event hash prove a trusted source?**

No. Hashes verify content; source and collector provenance must be authenticated separately.

**15. May plaintext be logged to aid investigations?**

No. Log metadata and safe references, never key material or plaintext.

**16. Why scan dead-letter queues?**

Raw payloads can land in DLQs upon parser errors and expose sensitive data if redaction happens too late.

**17. When an audit sink goes down, must all key operations stop?**

There is no universal rule. Behavior must match operation risk, durable buffering, and fail-open/fail-closed policy.

**18. Why test retention and restore?**

To ensure evidence persists long enough and remains verifiable after archiving/restoration.

**19. What should detection rule tests check besides alerts?**

Event references, principals, key IDs, time ranges, severity, deduplication, and false-positive behavior.

**20. When is audit event testing considered complete?**

When coverage, semantics, schemas, delivery, integrity, privacy, access, retention, and end-to-end retrieval have all been verified.

## 37. References

- NIST SP 800-53 Rev. 5 — Security and Privacy Controls, Audit and Accountability (AU) family.
- NIST SP 800-92 — Guide to Computer Security Log Management.
- NIST SP 800-61 Rev. 3 — Incident Response Recommendations and Considerations for Cybersecurity Risk Management.
- NIST SP 800-57 Part 1 Rev. 5 — Recommendation for Key Management.
- RFC 5424 — The Syslog Protocol.
- RFC 8785 — JSON Canonicalization Scheme, where canonical JSON applies.
- W3C Trace Context — Distributed tracing context propagation.
- Audit logging, event schema, retention, and key lifecycle documentation for your deployed KMS/HSM/secret manager.
- Internal policies on audit evidence, privacy, incident response, and log retention.
