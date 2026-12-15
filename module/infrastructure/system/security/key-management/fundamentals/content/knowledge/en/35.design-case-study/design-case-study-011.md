# Designing Auditing for Key Usage

Problem statement: a multi-tenant SaaS document storage platform must prove **which user or workload used which key, for what operation, at what time, and with what outcome**. When an anomalous service account is detected, security teams must trace related decryptions, signings, data-key generations, and permission changes, while determining which tenants and data may be impacted.

Auditing key usage is more than writing one log line when calling KMS. The system must combine application-emitted audit events, independent KMS/HSM audit logs, policy decisions, administrative changes, and business metadata. These sources must correlate via request IDs and correlation IDs, remain protected from tampering, and never contain key material, plaintext, or credentials.

This case study uses envelope encryption: documents are encrypted using DEKs with AES-GCM; DEKs are wrapped by KEKs inside KMS. Applications never export KEKs. The problem focuses on end-to-end audit design across key usage operations and investigative workflows.

## 1. System Context and Requirements

The platform comprises:

- API Gateway authenticating incoming user requests.
- Document Service handling document reads/writes across multiple tenants.
- Key Access Adapter calling KMS to generate or unwrap DEKs.
- KMS managing KEKs, policies, versions, and its own audit logs.
- Audit Publisher emitting application events to a durable event stream.
- Central Audit Store retaining long-term evidence.
- SIEM/Monitoring analyzing behavior and generating alerts.
- Security Operations investigating suspicious events.

Each tenant has its own logical key or key hierarchy per data-partitioning policy. Certain tenants may have dedicated KEKs; others may share grouped keys where risk models and isolation requirements permit. Every encrypted record must persist a key version ID or sufficient metadata to identify the exact version used.

Business and security requirements:

1. Trace encryption, decryption, signing, and key administration operations.
2. Distinguish end users from the workloads actually calling KMS.
3. Correlate application operations with corresponding KMS/HSM requests.
4. Record successes, denials, failures, and throttling.
5. Detect a principal accessing abnormally many keys or tenants.
6. Protect audit evidence even if the Document Service is compromised.
7. Never log plaintext, DEKs, KEKs, tokens, or sensitive ciphertext.
8. Scope impact when credentials or keys are compromised.
9. Meet organizational retention and access-control mandates.
10. Never let audit pipeline failures silently drop evidence.

## 2. Audit Scope and Event Categories

Distinguish three event categories because they are emitted across different boundaries.

| Category | Examples | Primary Sources |
|---|---|---|
| Key usage | Encrypt, Decrypt, Sign, Verify, GenerateDataKey, Unwrap/Wrap | Applications and KMS/HSM |
| Key administration | Create, Import, Rotate, Disable, ScheduleDeletion, Destroy, PolicyChange, Grant | KMS/HSM and control plane |
| Access governance | Authentication, AuthorizationDecision, JITGrant, Approval, Revoke | Identity Provider, policy engine, access broker |

KMS audits record that `Decrypt` was invoked on a KEK to unwrap a DEK. However, once the DEK returns, the application may perform AES-GCM directly in-process. KMS cannot observe that in-memory data decryption. Therefore, application-level events are needed for DEK usage, while KMS audits provide independent proof of the unwrap operation.

Conversely, never emit an application event assuming KMS succeeded before receiving the KMS response. Events must reflect actual execution boundaries: request sent, provider returned outcome, and application completed or denied the business operation.

## 3. Proposed Audit Architecture

Illustrative document read flow:

~~~mermaid
flowchart LR
    U[User / Client] --> API[API Gateway]
    API --> DOC[Document Service]
    DOC --> KMSA[Key Access Adapter]
    KMSA --> KMS[KMS / HSM]
    DOC --> APPLOG[Application Audit Event]
    KMS --> KMSLOG[Provider Audit Log]
    APPLOG --> STREAM[Durable Audit Stream]
    KMSLOG --> COLLECT[Independent Log Collector]
    STREAM --> STORE[Central Immutable Audit Store]
    COLLECT --> STORE
    STORE --> SIEM[SIEM / Detection]
    SIEM --> SOC[Security Operations]
~~~

Key boundaries:

- API Gateway authenticates the user and establishes request context.
- Document Service resolves tenant, business resource, and operation.
- Key Access Adapter authenticates workload identity to KMS.
- KMS/HSM emits server-side audits independently of application loggers.
- Application Audit Events record business context and DEK operations invisible to KMS.
- Central Audit Store ingests logs from two independent pipelines.
- SIEM correlates events to detect anomalies.

KMS audit logs should ship to an account, project, or storage system with administrative privileges separated from Document Service. If the application is compromised, attackers must have no permission to delete or alter KMS-side evidence.

## 4. Identifying Actors Executing Operations

A document read request can involve multiple identities:

- **Initiating actor:** user or system initiating the business request.
- **Authenticated principal:** identity verified by the API Gateway.
- **Workload principal:** service account or workload identity calling KMS.
- **Approver:** approver for JIT or privileged operations if applicable.
- **Effective principal:** identity evaluated by the policy engine for the final access decision.

Never collapse all of these into a single `user ID` field. For example, user A requests a document download, and Document Service uses workload identity `document-reader` to unwrap the DEK. Audits must record both actor A and workload principal `document-reader`, linked via correlation ID.

Never trust a client-supplied actor ID. Actors must come from verified tokens or trusted identity contexts. Tenant IDs and resource IDs must come from checked authorization contexts, never trusted directly from arbitrary headers.

## 5. Schema Design for Key Usage Events

A structured event enables consistent querying, correlation, and alerting. Example schema:

| Field | Meaning | Notes |
|---|---|---|
| event_id | Unique event identifier | UUID or system-assigned ID |
| schema_version | Event schema version | Keeps parsers and detection rules compatible |
| event_time | UTC timestamp of occurrence | Uses synchronized clocks |
| event_type | `KEY_USAGE` or `KEY_ADMINISTRATION` | Distinguishes event categories |
| outcome | `SUCCESS`, `DENIED`, `FAILED`, `THROTTLED` | Actual result |
| operation | `ENCRYPT`, `DECRYPT`, `SIGN`, `UNWRAP`, `ROTATE`... | Standardized enum |
| actor_id | Initiating user/system | From authenticated identity |
| actor_type | `HUMAN`, `SERVICE`, `WORKLOAD` | Avoids ambiguity |
| workload_id | Workload actually calling KMS | E.g., service account |
| tenant_ref | Authorized tenant | May be pseudonymized |
| resource_ref | Business document or resource | Internal ID, never content |
| key_ref | Logical key or key ID | Restrict read access to this field |
| key_version | Key version used | Never use alias in place of version |
| operation_scope | Purpose and scope | E.g., `document-read` |
| policy_decision | `ALLOW` or `DENY` | Include policy version where applicable |
| request_id | ID from KMS/HSM or target service | Populated only after response |
| correlation_id | Links API, app, KMS, and SIEM | Created at request boundary |
| source_service | Component emitting event | Document Service, KMS collector, etc. |
| environment | `DEV`, `STAGING`, `PROD` | Standardized labels |
| failure_category | `AUTH`, `POLICY`, `KEY_STATE`, `PROVIDER`... | Populated only on failure |
| approval_ref | Related JIT/ticket/approval | Never record sensitive ticket contents |

The schema can be extended per platform while keeping field names and semantics stable. Schema changes should be versioned so parsers and detection rules do not misread historical events.

Never include in events:

- Raw key material, private keys, DEKs, or KEKs.
- Passwords, access tokens, refresh tokens, session cookies, or credentials.
- Document plaintext, request bodies, or customer data.
- Full ciphertext unless required for investigation.
- Secrets embedded in exception messages or stack traces.
- Personal data unnecessary for auditing objectives.

Key IDs and tenant references can still be sensitive because they reveal system topology. Restrict log access, encrypt logs, and consider pseudonymization on broad dashboards.

## 6. Distinguishing Application Events and KMS/HSM Events

A document read using envelope encryption can produce this event sequence:

| Step | Event | Source | What Must Be Proven |
|---|---|---|---|
| 1 | `DOCUMENT_READ_REQUESTED` | API/Application | Actor requested to read document |
| 2 | `KEY_ACCESS_DECISION` | Policy Engine | Workload authorized to use key in context |
| 3 | `KMS_DECRYPT_REQUEST` | KMS audit | Workload called KMS to unwrap encrypted DEK |
| 4 | `KMS_DECRYPT_RESULT` | KMS audit | KMS allowed or denied operation |
| 5 | `DATA_DECRYPT` | Document Service | DEK used to decrypt payload in-app |
| 6 | `DOCUMENT_READ_COMPLETED` | Application | Business read completed or denied |

Not every system emits every event in this table. Some providers emit one combined event with request and outcome; others separate API call and result. Adapters must map to actual provider log schemas, preserve request IDs, and never fabricate events the provider did not emit.

If the application logs only `DOCUMENT_READ_COMPLETED`, investigators cannot tell which key operation occurred. Relying solely on KMS logs tells them a workload unwrapped a DEK, without revealing which business document or tenant was read. Both perspectives are required to reconstruct the full chain.

## 7. Correlation IDs and Linking Evidence

Every business request needs a correlation ID generated by a trusted boundary. This ID propagates across internal services and is attached to application audit events. When calling KMS, the adapter passes the correlation ID in encryption context or request context if supported, while storing the returned KMS request ID.

Principles:

- Correlation IDs are not credentials and grant no permissions.
- Never reuse one static ID across independent requests.
- Preserve the same ID across retries of one logical operation, or attach distinct attempt IDs.
- Persist both the provider's request ID and the application's correlation ID.
- Never embed sensitive data inside correlation IDs.
- If KMS lacks custom metadata support, store the `request ID <-> correlation ID` mapping in application audit events.

For batch or fan-out flows, each key operation can carry its own operation ID sharing a parent correlation ID. This allows investigating one business request triggering multiple KMS calls without mixing operations across requests.

## 8. Event Emission Flow in a Java Application

Application events should be emitted at the boundary where the application knows actor, tenant, resource, logical key, and operation outcome. The example below illustrates event emission when an adapter unwraps a DEK from KMS. KMS retains its independent audit log; application events add business context and correlation.

~~~java
import java.time.Clock;
import java.time.Instant;
import java.util.UUID;

public final class KeyUsageAudit {
    public enum Operation {
        UNWRAP_DATA_KEY,
        DATA_ENCRYPT,
        DATA_DECRYPT
    }

    public enum Outcome {
        SUCCESS,
        DENIED,
        FAILED
    }

    public record KeyUsageEvent(
            String eventId,
            int schemaVersion,
            String eventType,
            Instant eventTime,
            String actorId,
            String workloadId,
            String tenantRef,
            String resourceRef,
            String keyRef,
            String keyVersion,
            Operation operation,
            Outcome outcome,
            String policyDecision,
            String correlationId,
            String providerRequestId,
            String failureCategory) {
    }

    public record UnwrappedDataKey(byte[] keyBytes, String providerRequestId) {
    }

    public interface KmsPort {
        UnwrappedDataKey unwrap(
                String keyRef,
                String keyVersion,
                byte[] encryptedDataKey) throws KmsFailureException;
    }

    public interface AuditPublisher {
        // publish must return only after the event is durably accepted.
        void publish(KeyUsageEvent event) throws AuditUnavailableException;
    }

    public static final class KmsFailureException extends Exception {
        private final String failureCategory;
        private final String providerRequestId;

        public KmsFailureException(
                String message,
                String failureCategory,
                String providerRequestId) {
            super(message);
            this.failureCategory = failureCategory;
            this.providerRequestId = providerRequestId;
        }

        public String failureCategory() {
            return failureCategory;
        }

        public String providerRequestId() {
            return providerRequestId;
        }
    }

    public static final class AuditUnavailableException extends Exception {
        public AuditUnavailableException(String message, Throwable cause) {
            super(message, cause);
        }
    }

    private final KmsPort kms;
    private final AuditPublisher audit;
    private final Clock clock;

    public KeyUsageAudit(KmsPort kms, AuditPublisher audit, Clock clock) {
        this.kms = kms;
        this.audit = audit;
        this.clock = clock;
    }

    public byte[] unwrap(
            String actorId,
            String workloadId,
            String tenantRef,
            String resourceRef,
            String keyRef,
            String keyVersion,
            String correlationId,
            byte[] encryptedDataKey) throws Exception {

        try {
            UnwrappedDataKey result = kms.unwrap(
                keyRef,
                keyVersion,
                encryptedDataKey
            );

            try {
                audit.publish(new KeyUsageEvent(
                    UUID.randomUUID().toString(),
                    1,
                    "KEY_USAGE",
                    clock.instant(),
                    actorId,
                    workloadId,
                    tenantRef,
                    resourceRef,
                    keyRef,
                    keyVersion,
                    Operation.UNWRAP_DATA_KEY,
                    Outcome.SUCCESS,
                    "ALLOW",
                    correlationId,
                    result.providerRequestId(),
                    null
                ));
            } catch (AuditUnavailableException auditFailure) {
                java.util.Arrays.fill(result.keyBytes(), (byte) 0);
                throw auditFailure;
            }

            return result.keyBytes();
        } catch (KmsFailureException failure) {
            try {
                audit.publish(new KeyUsageEvent(
                    UUID.randomUUID().toString(),
                    1,
                    "KEY_USAGE",
                    clock.instant(),
                    actorId,
                    workloadId,
                    tenantRef,
                    resourceRef,
                    keyRef,
                    keyVersion,
                    Operation.UNWRAP_DATA_KEY,
                    "AUTHORIZATION".equals(failure.failureCategory())
                        ? Outcome.DENIED : Outcome.FAILED,
                    "AUTHORIZATION".equals(failure.failureCategory())
                        ? "DENY" : "NOT_EVALUATED",
                    correlationId,
                    failure.providerRequestId(),
                    failure.failureCategory()
                ));
            } catch (AuditUnavailableException auditFailure) {
                failure.addSuppressed(auditFailure);
            }

            throw failure;
        }
    }
}
~~~

This is an illustrative adapter. In real implementations:

- KMS SDKs must map exceptions to stable failure categories rather than parsing messages arbitrarily.
- `actorId` and `workloadId` must originate from trusted security contexts.
- `keyRef` and `keyVersion` must come from verified metadata.
- `AuditPublisher` must enforce durable acknowledgment; returning before durable persistence violates that guarantee.
- When a success audit cannot be durably persisted, zeroing the DEK buffer is a fail-closed choice; the application must handle the exception and avoid returning plaintext.
- For less sensitive operations, policy may allow durable local queuing and alerting instead of blocking requests; document that decision.
- Never log `encryptedDataKey`, `keyBytes`, or plaintext inside events.
- Consumers must perform best-effort clearing of DEK buffers after completing data operations; never cache DEKs longer than required.

When decrypting payloads in-app with the DEK, emit an additional `DATA_DECRYPT` event at the application boundary using the same correlation ID and key version metadata, without logging DEK or ciphertext.

## 9. Ensuring Audits Are Not Lost

Audit pipelines can fail due to network, broker, quota, storage, or credential issues. Define explicit publish semantics:

| Approach | Pros | Risks / Conditions |
|---|---|---|
| Synchronous durable publish | Proceeds only once event is durably persisted | Increases latency and can reduce availability |
| Transactional outbox | Writes event in business transaction then relays asynchronously | Must handle duplicates, relay lag, and outbox access |
| Durable local queue | Decouples request path from broker | Must protect queue, disk, capacity, and replay |
| Best-effort logger | Simple, minimal request impact | Can lose evidence; unsuitable for high-risk operations |

Sensitive data decryption may require failing closed when durable audit acceptance cannot be guaranteed. Low-risk telemetry events may use durable queues with backlog alerts. Avoid a single uniform rule for every event; classify by operation and audit requirements.

Transactional outbox prevents business commits succeeding without audit persistence. Relays may deliver duplicates, so Central Audit Store needs idempotency on `event_id`. Duplicates must be deduplicated without erasing evidence of retries.

Monitor the audit pipeline like a production service: queue depth, oldest event age, publish failures, delivery lag, dead-letter counts, storage rejections, and sequence gaps if sequences are used.

## 10. Protecting Audit Evidence Integrity and Availability

Audit stores should sit outside the routine administrative reach of event-producing applications. Measures:

- Route KMS/HSM audits directly to an independent collector.
- Use append-only or immutable retention storage where appropriate.
- Separate permissions for writing, reading, managing retention, and deleting logs.
- Audit reads, exports, policy changes, and deletions on the audit store itself.
- Encrypt logs in transit and at rest.
- Protect signing keys used for log batch manifests under an independent workflow.
- Synchronize clocks via trusted sources and monitor clock drift.
- Back up and test restores of audit evidence.
- Alert on configuration changes to logging, collectors, and retention.

Hash chains or digital signatures over batches help detect post-creation tampering, yet cannot prevent an attacker from skipping log writes or disabling pipelines before signing. Combine independent log sources, separated administration, heartbeats/sequences, and infrastructure controls.

Never allow the same workload authorized to decrypt data with a key to delete audit logs proving usage of that key.

## 11. Protecting Privacy and Minimizing Sensitive Data

Audits must be detailed enough to investigate without becoming a honeypot of sensitive data. Apply data minimization:

- Use resource references rather than document titles or contents.
- Pseudonymize tenants/users on broad dashboards; resolve mappings only during authorized investigations.
- Never log request bodies, plaintext, DEKs, KEKs, tokens, or secrets.
- Standardize failure codes rather than logging exception messages that might leak credentials.
- Classify audit fields and apply retention per class.
- Restrict queries/exports by role and audit every access to evidence.
- Purge or anonymize fields no longer needed per retention policy.

Key IDs are not always secret, yet can expose topology or tenant relationships. Access controls on the audit store should be as strict as an internal security system.

## 12. Detection Rules and Alerting

From the event schema, build detection rules across principal, key, operation, tenant, time, and outcome.

| Detection Pattern | Illustrative Condition | Response |
|---|---|---|
| Decrypt burst | A workload exceeds baseline `DECRYPT` counts in a short window | Temporarily throttle principal; verify job and tenant |
| Cross-tenant access | A workload accesses a key outside assigned tenants | High-severity alert; inspect authorization boundary |
| Key enumeration | A principal probes many `key_ref` values with `DENIED` outcomes | Investigate resource scanning |
| Unusual workload | Key used from a previously unseen workload or environment | Verify deployment and credentials |
| Admin change before usage | Policy/grant changes followed by anomalous key usage | Correlate admin events with usage events |
| Audit pipeline gap | Missing heartbeats or broken sequence continuity | Treat as logging incident; never assume zero activity |
| Decrypt outside JIT window | Key usage event occurs after grant expired | Inspect cache/session semantics and policy enforcement |
| Rotation anomaly | Writers continue using old key versions post-promotion | Inspect consumers, caches, and configs |

Never apply one static threshold across all tenants. Baselines must distinguish batch jobs, peak hours, special workloads, and key sensitivity. One cross-tenant key access can be far more severe than hundreds of denials from an expired token.

Alerts must include event ID, correlation ID, principal, protected key reference, operation, outcome, timestamp, detection rule, and evidence link. Never put plaintext or tokens inside notifications.

## 13. Investigation Case: Compromised Workload

Suppose at 02:14 UTC, SIEM detects workload `document-reader` executing massive DEK unwraps across multiple tenants. Application events show numerous `DATA_DECRYPT` entries with distinct correlation IDs; KMS audits confirm `Decrypt` requests came from the same workload principal.

Investigation workflow:

1. Check KMS request IDs and correlation IDs to rule out duplicate events.
2. Verify workload identity, deployment version, host/cluster, and network source.
3. Compare `tenant_ref` and `key_ref` against the service's assignments.
4. Inspect recent policy/grant changes around the earliest event timestamp.
5. Cross-check JIT approvals, maintenance windows, and registered batch jobs.
6. Identify accessed `resource_ref` entries and timestamps of successful operations.
7. If unauthorized, revoke workload credentials/grants and isolate the workload.
8. Assess whether plaintext could have been returned to callers or written downstream.
9. Rotate credentials and keys if compromise scope warrants; avoid blindly rotating every KEK without impact assessment.
10. Record evidence, timeline, decisions, and blast radius in the incident record.

If KMS logs show successful unwraps while application events are missing, the application may have crashed after receiving the DEK or the application audit pipeline may be broken. Treat that as an investigative lead, not proof no data was decrypted. Check event gaps, process crashes, queues, and workload telemetry.

## 14. Retention, Access, and Audit Store Operations

Retention must reflect data classification, investigative needs, contracts, and applicable regulations. Never retain all audit fields indefinitely nor purge too early to investigate incidents.

Operational design must specify:

- Separate retention periods for key usage, admin events, authentication, and debug telemetry.
- Role-based access: SOC analysts, auditors, platform operators, and data owners.
- Legal hold workflows during incidents or investigations.
- Encryption, backups, restores, and integrity checks.
- Evidence export procedures recording actor, justification, and chain of custody.
- Periodic access reviews for read and retention-admin privileges.
- Monitoring of storage capacity, ingest lag, and collector config changes.

An analyst permitted to read events should not by default hold permission to export raw logs or resolve tenant identity mappings. Separating read, query, export, and retention-admin rights reduces audit data abuse.

## 15. Audit Design Test Plan

Tests must prove completeness, accuracy, and resistance to evidence loss.

| Test Category | Scenario | Expected Result |
|---|---|---|
| Event completeness | Successful Encrypt/Decrypt/Sign/Unwrap | Event emitted with accurate operation and outcome |
| Denied access | Principal lacks permissions | `DENIED` event and matching provider audit if request reached KMS |
| Identity binding | User A calls via Workload B | Events capture both actor A and workload B |
| Correlation | One request triggers multiple KMS calls | Application and provider events correlate |
| Tenant isolation | Workload tries another tenant's key | Policy denies and detection triggers |
| Secret leakage | Inspect events/logs/reports | Zero key bytes, plaintext, tokens, or sensitive payloads |
| Audit outage | Broker or store unavailable | Fail-closed/queue behavior matches policy; no silent event drop |
| Duplicate delivery | Relay delivers same event multiple times | Idempotency prevents corrupted duplicate records |
| Tamper attempt | Application principal tries altering/deleting audits | Denied and alerted |
| Clock drift | One node clock skews | Drift detected; timeline remains reconcilable |
| Retention | Events expire per policy | Handled properly while honoring legal holds |
| Restore | Restore audit store | Evidence and indexes remain queryable |

Beyond automated tests, rehearse investigating a simulated incident from application events to KMS audits, policy decisions, and resource references. If analysts cannot stitch sources within target timelines, improve the schema or pipeline.

## 16. Design Decisions and Trade-Offs

| Decision | Recommended Choice | Trade-off |
|---|---|---|
| Evidence sources | Combine application audits and KMS/HSM audits | Two pipelines requiring schema sync and correlation |
| Event emission | Durable stream or transactional outbox | Adds operational components and latency |
| Audit failure behavior | Fail-closed for sensitive operations; durable queue where policy permits | Availability tied to risk classification |
| Tenant identifiers | Reference/pseudonymized IDs | Requires controlled mapping lookup during investigations |
| Integrity | Immutable storage, separated permissions, signed batches if needed | Raises storage and governance overhead |
| Event detail | Sufficient metadata for tracing without payloads | Investigations may query business systems separately |
| Correlation | Application ID + provider request ID | Needs mapping when providers lack custom context |

No single audit configuration fits all systems. Decisions must balance data sensitivity, key criticality, regulatory mandates, KMS/HSM availability, and pipeline operability.

## 17. Deployment Checklist

Before taking key usage auditing to production, confirm:

- [ ] Inventory established for keys, versions, owners, tenants, and consuming workloads.
- [ ] Key usage, key administration, and access governance events distinguished.
- [ ] Application audits cover DEK operations invisible to KMS.
- [ ] Independent KMS/HSM audits ship to a dedicated collector.
- [ ] Schema captures actor, workload, key/version, operation, outcome, request ID, and correlation ID.
- [ ] Actors and tenants derive from authenticated/authorized contexts.
- [ ] Events omit key material, plaintext, tokens, or sensitive payloads.
- [ ] Durable delivery, idempotency, and policy-driven audit outage handling exist.
- [ ] Audit store separates write, read, export, retention, and delete privileges.
- [ ] Detections cover bursts, cross-tenant attempts, enumeration, admin changes, and pipeline gaps.
- [ ] Retention, legal holds, backups, restores, and chain of custody exist.
- [ ] Denied access, tampering, duplicates, clock drift, and incident investigations tested.
- [ ] Playbooks exist to revoke credentials/grants, isolate workloads, and assess key/data impact.

## 18. Common Mistakes and How to Prevent Them

| Mistake | Consequence | Prevention |
|---|---|---|
| Relying solely on application logs | Compromised app can alter or erase evidence | Collect independent KMS/HSM audits |
| Relying solely on KMS logs | Misses business tenant/resource or in-app DEK operations | Emit application-level events |
| Conflating actor and workload | Cannot distinguish initiator from key-calling service | Log initiating actor and workload principal separately |
| Omitting key versions | Difficult to tell exact key version used | Persist immutable key version IDs |
| Lacking correlation IDs | Cannot stitch steps of one request | Generate and propagate correlation across services |
| Logging plaintext or tokens | Audit store becomes a leak source | Log minimal metadata only |
| Best-effort logging everywhere | Risk losing evidence for sensitive operations | Classify risk and require durable acknowledgment |
| Not monitoring pipeline health | Log gaps mistaken for zero activity | Heartbeat, sequence, and ingest-lag alerts |
| One alert threshold for all keys | False positives or missed severe behavior | Baseline by principal, key, operation, and tenant |
| Same role uses keys and deletes audits | Attacker can cover key usage tracks | Separate privileges and use independent storage |

## 19. Design Conclusion Principles

Key usage audit design must answer three questions: **who requested it**, **which workload actually used the key**, and **what was the outcome**. Answering completely requires joining application audits with independent logs from KMS/HSM, identity providers, and policy engines.

Event schemas should be stable, carrying key versions, operations, outcomes, actors, workloads, tenant/resource references, and correlation. Pipelines need durable delivery, idempotency, integrity protection, retention, and missing-log alerts. Sensitive fields such as key material, DEKs, KEKs, tokens, and plaintext must never enter audits.

When tested across successes, denials, audit outages, tampering, and incident drills, organizations can rely on audit evidence to investigate key usage, catch privilege abuse, and scope compromises. Auditing does not by itself prevent key abuse; it supplies the observability and proof needed for policies, monitoring, and incident response to act in time.
