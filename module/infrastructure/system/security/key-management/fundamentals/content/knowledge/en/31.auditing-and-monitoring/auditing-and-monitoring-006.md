# Key revoked event

A key revoked event is an audit or monitoring event recording that a cryptographic key has been revoked, marked as untrusted, or is no longer permitted for use per policy. This event enables dependent systems to recognize trust state changes, stop using affected keys, evaluate associated data, and preserve evidence for investigation.

In module SECURITY_KEY_MANAGEMENT_FUNDAMENTALS, the key revoked event links the key lifecycle with auditing and monitoring. Key revocation may stem from suspected key material exposure, policy changes, expired trust periods, or operational requirements. The system must clearly record who performed the action, which key was affected, the reason, the effective time, and subsequent actions. Events must never contain key material, private keys, secrets, or plaintext data keys.

## 1. What is a Key revoked event?

A key revoked event is a structured record describing that a key or key version has been revoked. It is a domain/security event that may be emitted by a KMS, HSM, CA, key management system, or an application control plane.

An event may be generated when:

- An administrator revokes a key version due to suspected exposure.
- A CA revokes a certificate containing a public key because the corresponding private key was compromised.
- A key is no longer accepted under current policies or cryptographic standards.
- A credential or principal is compromised, leading the organization to invalidate related keys.
- An old key is superseded and no longer allowed for new operations.

The event must describe a security-meaningful change. Merely writing a log line like "key revoked" without key identifier, actor, reason, and timestamp is insufficient for systems to react or investigate.

Revocation is a decision about trust state and usage permission. It does not necessarily mean key material has been deleted from every copy, HSM, backup, cache, or offline device.

## 2. Distinguishing revoke, disable, expire, and destroy

KMS/HSM platforms and PKI do not use identical state models. Business meanings should be normalized before emitting events:

| Action/state | Meaning | Reversibility | Typical consequence |
|---|---|---|---|
| Revoke | Declares a key or credential no longer trusted/permitted per policy | System-dependent; revocation decisions should generally not be auto-reversed | Relying systems must stop accepting the key per policy |
| Disable / Deactivate | Temporarily blocks operations using a key within a service or device | Usually re-enabled if policy permits | New crypto operations may be rejected; historical data remains |
| Expire | Configured validity period has elapsed | Usually requires renewal or issuing a new version | Key/certificate rejected past expiration time |
| Destroy / Delete | Removes or renders key material unusable via system mechanism | May be irreversible | May permanently lose ability to decrypt data encrypted with that key |

Some KMS platforms do not have a state named `Revoked` for symmetric keys. Platforms may express a revocation decision via `DisableKey`, modifying a key policy, revoking a grant, or equivalent operations. For X.509 certificates, CAs publish revocation status via CRL or OCSP. Therefore, normalized events should retain both the vendor's original event and the mapped business state.

Do not treat `disable` as `destroy`. Disabling typically blocks service operations without deleting key material; destroying can make data unrecoverable. Likewise, do not assume revoking automatically deletes exported copies or previously issued plaintext data keys.

## 3. Why is a key revoked event important?

If a key is revoked while applications, gateways, caches, or verification systems keep accepting it, the security decision has not been fully enforced. The event acts as the signal for related components to update state and act consistently.

Key revoked events support:

- **Detection:** recognizing a key was revoked due to compromise, expiration, or policy changes.
- **State distribution:** notifying services that verify signatures, decrypt, issue data keys, or validate certificates.
- **Damage containment:** preventing new requests from using the revoked key once state takes effect.
- **Investigation:** linking the revocation decision to actor, ticket, incident, and prior operations.
- **Compliance:** proving the timing, reason, and approval process behind revocation.
- **Recovery:** triggering transition to a replacement key version or credential.

The event is only useful when reliably emitted, delivered to the right consumers, and processed within a timeframe commensurate with the risk level.

## 4. Sources of revocation events

Sources that can emit or provide evidence for a key revoked event:

| Source | Example signals | Content to collect |
|---|---|---|
| KMS control plane | Disable key, revoke grant, key policy change, scheduled deletion | Key ID/version, actor, action, request ID, state |
| HSM | Key object modification, client permission revocation, partition or credential disable | Device/partition, object reference, principal, operation |
| Certificate Authority | Certificate revocation due to compromise, cessation of operation, or policy reason | Serial number, issuer, reason code, revocation time |
| Key management service | Marking a key version compromised or untrusted | Key version, reason, effective time, replacement plan |
| Incident response system | Decision to revoke after detecting compromised credentials or hosts | Incident ID, scope, approver, action |
| Policy engine | Key no longer meets algorithm or cryptoperiod requirements | Policy version, key reference, rejection reason |

Not every source emits an event named `KeyRevoked`. Some systems provide audit records only for `DisableKey` or `RevokeCertificate`. The integration layer must map source events into a normalized schema without losing the original action name.

## 5. Lifecycle of processing a key revoked event

~~~mermaid
flowchart TD
    A[Key revoked or untrusted] --> B[Event source]
    B --> C[Normalize and validate event]
    C --> D[Audit store and event stream]
    D --> E[Alerting and incident workflow]
    D --> F[Consumers update trust/policy caches]
    D --> G[Workloads switch to replacement key]
    E --> H[Investigate and assess scope]
    F --> I[Verify new requests are denied]
    G --> J[Monitor migration]
    H --> K[Close incident and preserve evidence]
    I --> K
    J --> K
~~~

The general process includes:

1. An authoritative system executes or confirms the revocation decision.
2. The event source emits an audit record or domain event.
3. The ingestion layer authenticates the source, validates schema, and normalizes metadata.
4. The event is durably stored and distributed to consumers.
5. Monitoring evaluates severity and creates appropriate alerts.
6. Consumers update trust state, deny new operations, or switch to a replacement key.
7. Operations teams inspect potentially affected data, credentials, and key copies.
8. Outcomes and evidence are linked back to the original event.

Do not allow an untrusted consumer to unilaterally trigger key revocation simply by sending a message. Revocation decisions must originate from the control plane or authorized workflows; the event stream distributes and records that decision.

## 6. Designing the schema for a key revoked event

An event needs a unique identifier and sufficient metadata for consumers to identify the key, actor, scope, and timing. Conceptual schema:

~~~json
{
  "eventId": "evt-7f82a9",
  "eventType": "key.revoked",
  "schemaVersion": "1.0",
  "occurredAt": "2026-11-28T04:30:00Z",
  "effectiveAt": "2026-11-28T04:30:00Z",
  "source": "kms-control-plane",
  "key": {
    "keyId": "key-prod-signing-01",
    "keyVersion": "v7",
    "algorithm": "RSA-3072",
    "usage": "SIGN"
  },
  "actor": {
    "principal": "workload://security/key-admin",
    "type": "service"
  },
  "reason": {
    "code": "COMPROMISE_SUSPECTED",
    "description": "Private key exposure investigation"
  },
  "scope": {
    "environment": "production",
    "tenant": "billing"
  },
  "correlationId": "incident-2026-1042",
  "sourceEvent": {
    "action": "DisableKeyVersion",
    "requestId": "req-91a4"
  }
}
~~~

This is an illustrative schema, not a mandatory format of a specific KMS. Important fields:

- **eventId:** unique identifier for deduplication and tracing.
- **eventType/schemaVersion:** event type and schema version.
- **occurredAt/effectiveAt:** when the action occurred and when the decision took effect.
- **source/sourceEvent:** event-emitting system and original action.
- **keyId/keyVersion:** exact identification of the affected key or version.
- **actor:** principal or person who executed the action, if supplied by source.
- **reason:** standardized reason code and brief description.
- **scope:** environment, tenant, or data domain involved.
- **correlationId:** link to incident, change request, or operational workflow.

Never place key bytes, private keys, secrets, passwords, access tokens, or plaintext data keys into events. Events should carry necessary references and metadata, not secret material.

## 7. Revocation reasons and severity levels

Revocation reasons should be standardized so alerts and response procedures categorize them consistently:

| Reason code | Meaning | Suggested response level |
|---|---|---|
| COMPROMISE_CONFIRMED | Confirmed compromise of key material or protection boundary | Urgent; assess scope and replace key |
| COMPROMISE_SUSPECTED | Signs of suspected key compromise | High; restrict usage and investigate immediately |
| POLICY_VIOLATION | Key violates policy or cryptographic requirements | Based on severity and data classification |
| CRYPTOPERIOD_ENDED | End of usage validity per policy | Per rotation schedule |
| SUPERSEDED | Replaced by a new key version | Monitor migration and legacy data |
| CERTIFICATE_REVOKED | Certificate containing public key revoked by CA | Update PKI state and relying systems |
| OWNER_REQUEST | Owner or administrator requested retirement | Per approval workflow |

A reason code is an operational classification, not proof that a key was exposed. For instance, `COMPROMISE_SUSPECTED` indicates suspicion needing investigation, whereas `COMPROMISE_CONFIRMED` demands stronger impact containment.

Separate technical reason codes from free-text descriptions. Descriptions should not contain sensitive data or restricted investigative details. Incident references can point to details inside access-controlled systems.

## 8. How audit logs, event streams, and alerts differ

These three components serve related purposes but do not replace one another:

| Component | Purpose | Primary requirement |
|---|---|---|
| Audit log | Evidence of an action that occurred | Durable, integrity-protected, restricted access, queryable |
| Event stream/message bus | Distribute events to consumers | Reliable delivery, retries, schema management, and duplicate handling |
| Alert/notification | Draw attention when action is needed | Proper severity, owner, response SLA, and avoiding alert fatigue |

A key revoked event should be stored in the audit log before or concurrently with distribution. If the event bus fails, the system still needs an audit source to replay or reconstruct state. Do not treat email/chat notifications as the sole audit evidence.

The audit store should separate write/read permissions, enforce policy-based retention, and detect tampering/deletion. For high assurance, use append-only or immutable/WORM storage, time synchronization, and access controls over log administration.

## 9. Handling duplicate, delayed, and out-of-order events

Event pipelines typically guarantee at-least-once delivery. Consequently, consumers may receive the same event multiple times. Networks, retries, replays, or multiple audit sources can also cause delayed or out-of-order delivery.

Consumer design must:

- Use `eventId` to recognize and skip already processed events.
- Implement idempotent handlers; repeated processing produces no new side effects.
- Preserve `occurredAt` and `effectiveAt`, rather than relying solely on receipt time.
- Use `keyId`/`keyVersion` as a partition key if per-key ordering is needed.
- Validate `schemaVersion` and reject or quarantine unrecognized events.
- Retry transient errors with backoff; route persistent failures to a dead-letter queue for investigation.
- Support replay from the audit store and record processing status.

Never discard a revocation event merely because another event arrived before or after it. Consumers should compare state versions, sequence numbers, or an authoritative source of truth so an older event cannot restore trust that was revoked.

If two events conflict—such as a disable event and an enable event arriving out of order—consumers must consult key/policy version or revision and current state from the control plane. Never infer new state solely from message arrival order.

## 10. Consumer reactions upon receiving a key revoked event

Actions depend on key type and consumer role:

- **Signing services:** stop generating new signatures with the revoked key version; switch to an approved key version.
- **Signature verification services:** update trust status; decide acceptance of historical signatures based on timestamps, compromise time, and verification policy.
- **Decryption services:** stop requesting decryption with the revoked key if required by policy; evaluate re-encryption or key migration options.
- **Certificate validators:** update CRL/OCSP or trust caches and reject revoked certificates per policy.
- **KMS clients/gateways:** purge related metadata/permission caches, refresh policies, and deny unauthorized requests.
- **Monitoring/SIEM:** raise alerts, correlate incidents, and verify consumers applied the new state.

For encrypted data, not every revocation demands immediate re-encryption. If a key was revoked due to cryptoperiod expiration without compromise, the organization may retain legacy data decryption capability during a controlled transition window. If key material was compromised, evaluate re-encryption and the risk that data was previously decrypted.

## 11. Caches, offline verifiers, and revocation propagation limits

A key revoked event does not instantly make every system stop trusting the key. Applications may cache public keys, certificate statuses, policies, or verification outcomes; offline devices may miss events; open sessions may keep using previously loaded keys.

Determine:

- Cache TTLs for key metadata, certificate status, and authorization decisions.
- Push vs. polling mechanisms for status updates.
- Maximum duration a consumer may operate when unreachable from the status source.
- Fail-open vs. fail-closed behavior when revocation status cannot be checked.
- Handling of offline devices or systems restored from backups.
- Mechanisms to revoke active sessions, tokens, and in-process key handles.

For high-risk operations, consider fail-closed when revocation status cannot be verified per policy. However, that choice impacts availability and must be defined per data class, key type, and business requirements.

For certificates, CRL/OCSP may have update delays and caching. Relying parties must perform status checks per policy and not assume a revoked certificate is rejected instantaneously by all clients.

## 12. Integrating with Java and monitoring systems

Java applications can receive events from a message broker, webhook, or vendor SDK. Normalize events into an internal model before passing them to business consumers.

Example Java event model (Java 17 or newer):

~~~java
import java.time.Instant;

public record KeyRevokedEvent(
        String eventId,
        String keyId,
        String keyVersion,
        String reasonCode,
        String actor,
        Instant occurredAt,
        Instant effectiveAt,
        String correlationId,
        String sourceEventAction) {
}
~~~

Conceptual handler:

~~~java
public void handle(KeyRevokedEvent event) {
    if (processedEventStore.contains(event.eventId())) {
        return;
    }

    keyStatusRepository.markRevoked(
            event.keyId(),
            event.keyVersion(),
            event.reasonCode(),
            event.effectiveAt());

    alertService.publishKeyRevokedAlert(event);
    processedEventStore.markProcessed(event.eventId());
}
~~~

This is pseudocode; repositories and services must be implemented using your system's persistence and event broker mechanisms. In production, updating state and recording the event as processed should sit in the same transaction or use an appropriate transactional inbox/outbox pattern to prevent updating state and crashing before marking the event.

Do not fire alerts before idempotency checks if retries could emit duplicate alerts. Use `eventId` as the idempotency key for both state updates and notifications. Restrict consumer permissions so it can only update assigned key inventory/trust caches, without arbitrary permissions to alter key policies or delete keys.

## 13. Alerts and metrics to monitor

Not all key revoked events carry the same severity. Alerts should consider reason code, key type, environment, dependent data, actor, and scope:

- Production key revoked due to confirmed compromise: urgent alert to security and service owners.
- Signing key or CA certificate revoked: monitor signature-issuing/verifying services and certificate statuses.
- Key revoked on schedule due to cryptoperiod end: planned operational notice, not necessarily an incident.
- Staging key revoked: alert scoped to the corresponding environment.
- Event by unexpected actor or outside change window: escalate priority and inspect authorization.

Useful metrics:

| Metric | Meaning |
|---|---|
| Revocation events by reason | Event counts grouped by reason |
| Event delivery latency | Latency from emission to consumer receipt |
| Revocation propagation time | Time from decision to consumer enforcement |
| Consumer processing failures | Events failing processing or routed to dead-letter queues |
| Revoked-key operation attempts | Requests attempting to use a revoked key |
| Active consumers behind | Consumers that have not confirmed the new state |
| Unauthorized revocation attempts | Denied revocation requests |

Set alert thresholds based on baselines and service requirements. A single production key revocation due to compromise may warrant an immediate alert, whereas scheduled periodic revocations can be summarized by change window.

## 14. Incident response upon receiving a revocation event

When an event indicates a key was revoked due to confirmed or suspected compromise:

1. Verify the event originates from an authoritative source and cross-check original request IDs/audit records.
2. Identify key ID, key version, algorithm, usage purpose, principal, and dependent systems.
3. Block new operations using the affected key per policy; inspect caches, sessions, tokens, and offline devices.
4. Create or activate a replacement key per approved procedures; verify workload access permissions.
5. Assess potentially accessed ciphertexts, data keys, backups, key copies, and plaintext.
6. If the key was for encryption and exposure risk exists, plan re-encryption or wrapping-key rotation based on impact.
7. If the key was for signing, assess signatures created during the suspect window and historical signature verification policies.
8. Review audit logs for anomalous activity before and after revocation time.
9. Track when each consumer received and applied the event; remediate lagging consumers.
10. Close the incident once impact scope, remediation actions, and evidence are confirmed.

Revoking a signing key does not automatically invalidate all prior signatures. Evaluate trustworthy signing timestamps, estimated compromise time, timestamping, certificate status, and policies for accepting historical signatures.

For encryption keys, revoking usage rights cannot erase plaintext decrypted earlier. If an attacker obtained plaintext or data keys, handle it as a data/key exposure incident per dedicated procedures.

## 15. Risks and common mistakes

| Mistake | Consequence | Remediation |
|---|---|---|
| Event missing key ID/version | Consumers cannot identify which resource to update | Include key ID and version in schema |
| Emitting event without durable audit storage | Loss of evidence or inability to replay | Write append-only audits and verify delivery |
| Confusing disable with destroy | Misjudges recoverability or lingering data access | Standardize states/actions and retain source actions |
| Event contains private keys or plaintext data keys | Logs/event bus leak key material | Transmit only non-secret references and metadata |
| Consumers process events repeatedly | Duplicate alerts or repeated side effects | Use `eventId` and idempotent handlers |
| Out-of-order events | Stale state overwrites new revocation state | Use versions/sequences and authoritative state sources |
| Consumers miss events | Workloads keep trusting revoked keys | Monitor delivery, propagation, and consumer lag |
| Relying solely on event bus without audit source | Cannot reconcile or recover lost events | Retain original audit logs and support replay |
| Treating revocation as deleting all key copies | Misses exported keys, caches, or issued data keys | Assess key material and issued data keys separately |
| Ignoring historical signature status | Accepts signatures forged during compromise window | Apply timestamps and historical verification policies |

## 16. Implementation checklist

- [ ] Clearly define business meanings of revoke, disable, expire, and destroy.
- [ ] Identify event sources and map source actions to standardized event types.
- [ ] Record `eventId`, `schemaVersion`, `keyId`/`keyVersion`, `actor`, `reason`, `occurredAt`, and `effectiveAt`.
- [ ] Link events with request IDs, change requests, or incident IDs.
- [ ] Never place key material, credentials, or plaintext data keys into events/logs.
- [ ] Store audit events durably, restrict edit/delete permissions, and synchronize clocks.
- [ ] Distribute events with retries, dead-letter queues, replay, and schema governance.
- [ ] Design idempotent consumers handling duplicates, delays, and out-of-order events.
- [ ] Monitor event delivery latency and propagation time to consumers.
- [ ] Update trust caches, certificate statuses, and authorization policies appropriately per key type.
- [ ] Test online, offline, stale-cache consumers, and replayed events.
- [ ] Maintain incident response, key replacement, and re-encryption procedures when needed.
- [ ] Preserve evidence confirming principals/workloads stopped using the revoked key.

The key revoked event is a crucial signal that turns a revocation decision into consistent system-wide enforcement. Good design distinguishes key states, records events with identifiers and reasons, protects audits, processes messages safely, and verifies that consumers stop trusting the key on time.
