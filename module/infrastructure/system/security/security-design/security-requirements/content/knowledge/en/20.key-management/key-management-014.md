# Key usage auditing

## 1. Which questions must key auditing answer?

Key usage auditing is creating, protecting, and analyzing evidence of operations using cryptographic keys and changes affecting permissions to use those keys.

A useful audit trail helps answer:

- Which workload or principal requested the operation?
- Which key or version was requested and actually used?
- Was the operation encrypt, decrypt, sign, verify, wrap, unwrap, or MAC?
- What was the authorization decision?
- Did the key service succeed, deny, fail, or leave the outcome indeterminate?
- Which request or business purpose did the operation belong to?
- Are there signs of out-of-scope use, legacy key usage, or budget exceedance?
- Are there any evidence gaps requiring explicit disclosure?

The goal is not logging every byte of every request. The goal is sufficient evidence to verify policies, detect anomalies, and investigate incidents without turning logs into a new secret store.

### 1.1. Why is this a security requirement?

A key can be well protected against export yet still abused by a workload holding decrypt permissions.

Without usage evidence:

- You cannot tell which data may have been accessed.
- You cannot identify which identity used keys out of purpose.
- You cannot assess the impact of an overly broad grant.
- You cannot verify rotation or revocation took effect.
- You cannot detect call paths bypassing application control layers.

Therefore, access control and auditing must work together. Auditing does not replace blocking unauthorized operations, yet proves controls operated and bounds incidents when trust assumptions break.

### 1.2. Auditing differs from debug logs

| Data type | Purpose | Properties to prioritize |
|---|---|---|
| Debug logs | Diagnose development errors | Environment-appropriate detail; avoid leaking secrets |
| Metrics | Observe trends | Aggregated, bounded latency and cardinality |
| Traces | Link processing flows | Cross-component correlation |
| Audit events | Evidence of actions and decisions | Identity, outcome, integrity, scope, and clear retention |

A line reading "decrypt called" lacking actor, key reference, and outcome does not suffice as an audit event.

Conversely, an audit event must never contain raw keys or plaintext solely to assist debugging.

## 2. Scope operations and evidence sources

### 2.1. Key usage vs. key administration

Distinguish two groups:

| Group | Examples |
|---|---|
| Data-plane operations | Encrypt, decrypt, sign, verify, generate/verify MAC, wrap/unwrap |
| Control-plane operations | Create/import key, edit policy, create grant, swap alias, disable, revoke, rotate, destroy |

A grant change can be the root cause enabling thousands of subsequent decryptions. Investigating key usage therefore requires linking both groups.

Do not record only successful operations. Denials or errors can reveal out-of-scope probing, misconfigurations, or emerging incidents.

### 2.2. Application sources and key service sources

A flow may involve:

```text
Business request
    → application checks authorization
    → call KMS/HSM or local primitive
    → consume result
    → return response
```

There are at least three vantage points:

- The application knows business purpose and target objects.
- The key service knows API operations and calling identities.
- Audit infrastructure knows receipt, storage, and distribution timestamps.

No single source possesses complete context on its own.

For example, [AWS KMS integrates with CloudTrail](https://docs.aws.amazon.com/kms/latest/developerguide/logging-using-cloudtrail.html) to record key usage and management APIs. Trail configs can still exclude KMS events; certain sensitive fields are omitted from logs, and error logging scope varies by invocation type.

Consequently, never infer that "having KMS" means all needed audits are automatically stored in the right place with sufficient retention.

### 2.3. Provider operations are not business operations

One business request may produce:

- Zero KMS calls due to caching.
- One unwrap call followed by many local operations.
- Multiple calls due to multiple fields or chunks.
- Multiple attempts due to retries.
- One call denied prior to cryptography.
- One successful call followed by business failure afterward.

Never apply "one document read equals one Decrypt log" unless the architecture guarantees that correspondence.

To audit individual business data reads at the application, emit appropriate events at the application layer rather than merely counting KMS logs.

### 2.4. Classify events per platform contract

Services use different audit models. [Cloud KMS audit logging](https://docs.cloud.google.com/kms/docs/audit-logging) classifies APIs by permission type and audit category, while long-running operations emit start and completion events.

During implementation, verify exact APIs, log types, collection configs, and event schemas. Never map every provider entry into one generic "key used" field and strip away critical status details.

## 3. Event model: who, did what, with which key, and with what outcome?

### 3.1. Core fields

An application schema may include:

| Group | Illustrative fields |
|---|---|
| Event identity | `eventId`, `schemaVersion`, `eventType` |
| Timestamps | `occurredAt`, `receivedAt` |
| Correlation | `operationId`, `requestId`, `providerRequestId` |
| Principals | `workloadIdentity`, `actorReference`, verified `delegatedSubject` |
| Resources | `keyReference`, `keyVersion` if determinable, `environment` |
| Operation | `operation`, `purpose` |
| Decision | `policyDecision`, `policyVersion`, `reasonCode` |
| Outcome | `outcome`, `errorCategory` |
| Data scope | Classified `tenant`/`object` reference |
| Source | `producer`, `region` or `zone` as needed |

Not every event carries every field. Schemas must specify required fields, non-applicable fields, and trust levels per field.

### 3.2. Synthetic event example

```json
{
  "schemaVersion": 1,
  "eventId": "event-example-014",
  "operationId": "operation-example-014",
  "eventType": "KEY_OPERATION_RESULT",
  "occurredAt": "2026-01-01T10:00:00Z",
  "producer": "document-service",
  "workloadIdentity": "workload-document-production",
  "keyReference": "managed-key-reference",
  "keyVersion": "immutable-version-reference",
  "operation": "DECRYPT",
  "purpose": "DOCUMENT_READ",
  "scopeReference": "opaque-scope-reference",
  "policyDecision": "ALLOW",
  "policyVersion": "policy-version-18",
  "outcome": "SUCCEEDED",
  "providerRequestId": "provider-request-reference"
}
```

This is a schema illustration, not a real log from any provider.

Reference names and values need not include person names, emails, record numbers, or document contents.

### 3.3. Identities must come from trusted sources

If `actorReference` is copied verbatim from request JSON, audits record only a claim rather than proving who acted.

Distinguish:

- The workload actually authenticating to the key service.
- The authenticated end user calling the application.
- Delegated principals.
- Accounts or integrations mapped per policy.
- Unverified caller-supplied metadata.

A shared KMS role may not directly identify end users. Application correlation must preserve data provenance and trust boundaries.

### 3.4. Requested key vs. actual key

An alias or logical key may resolve to a version. Where platforms expose the actual version, audits should retain enough info to identify the version actually used.

Where platforms do not disclose material versions on that operation type, record that limit accurately. Never write `"latest"` into `actualVersion` and treat it as historical fact.

You can store:

```text
requestedReference
resolvedReference
providerReportedReference
```

per schema rather than blending three meanings into one string.

## 4. Distinguish attempt, decision, and execution outcome

### 4.1. A success event must state where success occurred

Distinct milestones:

```text
Request received
    → permission allowed
    → key operation sent
    → provider returns result
    → business commit
    → response sent
```

`policyDecision=ALLOW` does not mean the key operation succeeded.

A successful `sign` operation likewise does not mean the signature reached the client. Conversely, a lost response does not mean the provider failed to create a signature.

### 4.2. Outcomes to separate

| Outcome | Meaning |
|---|---|
| DENIED | A control point rejected |
| SUCCEEDED | Authoritative source for that milestone confirmed success |
| FAILED | Definitive failure outcome for that milestone |
| UNKNOWN | Actual outcome not yet determined |
| STARTED or PENDING | No terminal conclusion yet |

Never record a client timeout as "provider did not execute." The request may have executed before connectivity dropped.

Lacking confirmation, `UNKNOWN` is vital information for reconciliation and recovery.

### 4.3. Correlation does not mean exactly-once

One `operationId` can link multiple attempts. Each event or attempt needs appropriate identifiers to deduplicate and reconstruct history.

Audit systems usually must tolerate duplicate or late events. What must hold is preserving meaning, avoiding double-counting as distinct operations, and never claiming exactly-once unless the architecture actually delivers it.

### 4.4. Never treat application logs as provider confirmation

A compromised workload can emit events claiming "key unused" or "denied" while still calling the key service.

Evidence from an independent source such as the provider helps cross-check, within that source's trust scope.

Investigations must preserve source labels. An application-emitted event must not be presented as a provider-confirmed record merely because it carries a producer-written `providerRequestId`.

## 5. Data that must never be logged

### 5.1. Never put secrets into audits

By default, never log:

- Raw symmetric keys.
- Private keys.
- Plaintext data keys.
- Credentials or access tokens.
- Business plaintext.
- Passphrases or passwords.
- Memory buffers potentially holding material.
- Full cryptographic requests/responses.
- Unclassified exception text potentially carrying the items above.

Ciphertexts and authentication tags also require classification. Never assume they are broadly loggable merely because they are not plaintext.

### 5.2. Metadata can be sensitive data

A key reference, `tenantId`, `objectId`, or `purpose` can reveal business relationships.

Decide:

- Which references may be logged directly.
- Who may reverse-lookup opaque references.
- Which fields require masking or coarsening.
- What can be aggregated into metrics.
- Which fields are prohibited at the source.

Hashing a low-entropy identifier does not anonymize it. Anyone knowing the value space can brute-match. Never use "already hashed" as sole justification to lower protection.

### 5.3. Encryption context is not secret by default

Some services accept context on operations. That context can appear in provider-side logs.

For example, [AWS KMS encryption context](https://docs.aws.amazon.com/kms/latest/developerguide/encrypt_context.html) is unencrypted and logged in CloudTrail; docs require omitting sensitive information from it.

Therefore, wanting easier audit correlation does not permit putting emails, record numbers, or full sensitive paths into context.

Once sent to provider logs, redacting downstream in collectors does not erase the original record. Minimization must start where context is constructed.

### 5.4. Structured logging and field bounds

Untrusted data can carry control characters or oversized strings. Audit serializers need:

- Structured encoding.
- Per-field length limits.
- Explicit schema/version.
- Finite reason code lists.
- Policy-driven invalid-field handling.
- Never concatenating raw input arbitrarily into a log line.

Never allow callers to specify `eventType`, `outcome`, or `workloadIdentity` to forge trusted events.

## 6. Java example: material-free event

The Java 17+ example below models a constrained event type. It neither implements log storage nor proves trustworthy data provenance.

```java
import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

public record KeyUseAuditEvent(
        UUID eventId,
        UUID operationId,
        Instant occurredAt,
        String workloadReference,
        String keyReference,
        Operation operation,
        Outcome outcome,
        Reason reason
) {
    public enum Operation {
        ENCRYPT,
        DECRYPT,
        SIGN,
        VERIFY,
        GENERATE_MAC,
        VERIFY_MAC,
        WRAP,
        UNWRAP
    }

    public enum Outcome {
        STARTED,
        DENIED,
        SUCCEEDED,
        FAILED,
        UNKNOWN
    }

    public enum Reason {
        NONE,
        ACCESS_DENIED,
        KEY_NOT_ACTIVE,
        INVALID_AUTHENTICATION_TAG,
        PROVIDER_UNAVAILABLE,
        RESULT_NOT_CONFIRMED
    }

    public KeyUseAuditEvent {
        Objects.requireNonNull(eventId);
        Objects.requireNonNull(operationId);
        Objects.requireNonNull(occurredAt);
        Objects.requireNonNull(operation);
        Objects.requireNonNull(outcome);
        Objects.requireNonNull(reason);

        workloadReference = requireReference(
                workloadReference,
                "workloadReference"
        );
        keyReference = requireReference(
                keyReference,
                "keyReference"
        );
    }

    private static String requireReference(
            String value,
            String fieldName
    ) {
        Objects.requireNonNull(value, fieldName);

        if (value.isBlank()
                || value.length() > 256
                || value.chars().anyMatch(Character::isISOControl)) {
            throw new IllegalArgumentException(
                    "Invalid audit reference"
            );
        }

        return value;
    }
}
```

### 6.1. Key points of the example

- No `SecretKey`, private key, plaintext, or raw request fields.
- Operation, outcome, and reason are finite enums.
- References are length-bounded and reject control characters.
- Events carry dedicated IDs and `operationId` for correlation.
- Timestamps are structured data, not free-form strings.

Real schemas may add stage, actor, version, or provider request IDs. Valid combinations across stage/outcome/reason also require enforcement in producers or validators.

### 6.2. Schema-valid events are not proof of validity

The constructor does not verify:

- Workload was authenticated.
- Key reference sits within scope.
- Provider actually ran the operation.
- Producer clock is accurate.
- Event persisted durably.
- No events were dropped prior to instantiation.

Those guarantees belong to the pipeline and authoritative sources.

Never use this record to accept a user-submitted `SUCCEEDED` outcome directly into the audit trail as a system event.

### 6.3. Loggers should not invoke cryptography recursively

If a logger requires calling the key service on every event while auditing that very key service, unrecoverable loops or dependencies can arise.

Designs must separate log protection, credential mechanisms, and failure policies. Never tack encryption or MACs onto loggers mechanically without analyzing dependencies and keys protecting audits.

## 7. Completeness: logging sufficiently does not mean capturing everything

### 7.1. Build a coverage matrix

Example:

| Scenario | Required audit source |
|---|---|
| App denies before KMS | Application authorization event |
| KMS denies operation | Provider event plus correlation if available |
| KMS executes successfully | Provider outcome and application outcome per scope |
| Primitive runs with local key | Event at managed local boundary |
| Cached DEK reused | Application event or metric per contract; no new KMS call expected |
| Key policy/grant changed | Control-plane audit |
| Audit config changed | Configuration audit and alerts from appropriate source |

Never leave a cell reading "logged by another party" without naming who, which event type, and where stored.

### 7.2. Sampling requires explicit decisions

If requirements demand full auditing of a sensitive operation, 1% sampling fails even while dashboards show data.

Sampling suits traces or metrics not requiring per-operation evidence. Yet audit events and aggregated telemetry must remain distinct.

If one operation class is recorded only in aggregate by risk decision, disclose investigative limits. Never present it as full per-operation auditing.

### 7.3. Provider coverage has conditions

Verify:

- Enabled log types.
- Accounts/projects, regions, and keys in scope.
- Event selectors and exclusions.
- Sinks or routing.
- Write permissions to destinations.
- Retention.
- Errors that may not appear in expected sources.
- Provider schema migration states.

A logging configuration in staging does not prove production shares identical coverage.

### 7.4. Reconciliation

Cross-check:

- `operationId` between application and provider request IDs.
- Attempt counts, outcomes, and retries per milestone.
- `STARTED` events lacking outcomes.
- Workloads/keys at the provider lacking application context.
- Application events claiming success without expected corroboration.
- Silent gaps exceeding expected thresholds.

Never demand 1:1 count equality when architectures use caching or multiple calls per request. Reconciliation must follow documented mappings rather than subtracting raw totals.

## 8. Pipeline reliability and failures

### 8.1. Stages that can lose data

```text
Producer
    → buffer
    → transport
    → collector
    → storage
    → index
    → query/alert
```

An event may be stored yet unindexed, or sent yet unacknowledged. Define which milestone counts as "audit succeeded."

Logs sitting solely in process RAM vanish on crash. Container stdout logs also require collection and durable storage with matching guarantees.

### 8.2. Policy when audits cannot be written

Operations may require classification:

| Category | Example policy decision to evaluate |
|---|---|
| High-risk admin operations | Do not proceed without minimal durable evidence per policy |
| Sensitive data operations | Bounded buffer or fail closed per requirement |
| Flows with independent provider audits | Define minimal evidence and reconciliation window |
| Non-mandatory metrics | May drop detail within budget |

These are architectural choices, not universal defaults. Each choice must address max data loss, availability, and alerting.

Never fall back to writing raw requests to bypass serializer errors.

### 8.3. Do not promise atomic transactions where none exist

A flow may execute:

```text
Persist durable intent
    → invoke sign at provider
    → record outcome
    → return signature
```

If the provider signed yet recording the outcome failed, the cryptographic action may have occurred even though the application response failed.

Retain intent/operation IDs, flag outcomes indeterminate, and reconcile per mechanism. Never log `FAILED` implying "no signature created" without actual evidence.

Likewise, never retry blindly and log as though only one attempt occurred.

### 8.4. Buffers must be bounded and protected

Local spools help survive outages, yet require:

- Capacity limits.
- Retention limits.
- Access permissions.
- Data protection per classification.
- Flush, ACK, and retry rules.
- Deduplication.
- Full-buffer behavior.
- Handling when hosts are lost or compromised.

Unbounded buffers turn audit outages into disk exhaustion. Spools holding sensitive metadata also need their own lifecycles.

### 8.5. At-least-once delivery and late events

Pipelines can redeliver events. Consumers must handle duplicate event IDs without dropping genuinely distinct attempts.

Never reuse one ID across retries when distinct attempts must be tracked. You may maintain:

```text
businessOperationId
attemptId
auditEventId
providerRequestId
```

at the needed granularity.

Late events must preserve original `occurredAt` alongside collector-recorded `receivedAt`. Never overwrite occurrence times with ingestion times and distort investigation windows.

## 9. Protecting audit integrity and access

### 9.1. Separate key users from log administrators

A workload holding decrypt rights should not automatically hold rights to edit or delete its own audits.

Similarly, key policy edit rights and audit-disable rights require governance under suitable separation models.

Roles can separate into:

- Append-only producers.
- Collectors authenticating sources.
- Storage owners managing retention.
- Read-only auditors.
- Config managers under dedicated workflows.
- Monitoring for audit changes independent of producers themselves.

Not every team needs an identical org chart. Yet no single actor should have a trivial path to both abuse keys and erase all trails unchecked.

### 9.2. Append-only and retention

Append-only or retention-locked stores restrict edits/deletions within retention periods.

Requirements must specify:

- Object/event scope.
- Who may alter retention.
- Lock mechanisms and platform override capabilities.
- Backups or replicas.
- Retention periods and cleanup.
- Investigative access procedures.

Never call storage "immutable" if routine admin accounts can alter records unlogged.

### 9.3. Limits of hash chains or signatures

Hash chains, MACs, or signatures aid tamper detection when structures, keys, and anchors are managed properly.

Yet they do not prove:

- Every operation emitted an event.
- Producers omitted nothing prior to signing.
- Source timestamps are accurate.
- No off-pipeline key usage occurred.
- Entire store deletion would be noticed lacking an external anchor.

Integrity of recorded evidence differs from completeness of actions requiring recording.

### 9.4. Provider log verification example

[CloudTrail log file integrity validation](https://docs.aws.amazon.com/awscloudtrail/latest/userguide/cloudtrail-log-file-validation-intro.html) uses digests and signatures to detect post-delivery tampering/deletion.

Documentation also separates enabling digest generation from actually running validation. Requirements therefore need active verification tasks and error handling—not just a config checkbox.

That guarantee is scoped; it neither replaces application coverage matrices nor proves local operations were observed by the provider.

### 9.5. Securing log access

Audit readers can infer:

- Which objects were accessed.
- A principal's activity history.
- Tenant structure.
- Incident timelines.
- Key-to-data relationships.

Enforce authorization, access logging, export limits, and management of investigative copies. Audit trails are not public data for every technical staff member by default.

## 10. Purposeful analysis and alerting

### 10.1. Practical detection questions

Build detections for:

- Unusual decrypt spikes per workload/key.
- New identities using sensitive keys.
- Operations outside expected purpose or environment.
- Legacy versions used past creation cutoffs.
- Revoked keys used past effective windows.
- Sign or generate-MAC outside known business flows.
- Grant/policy edits followed by unusual usage spikes.
- Audit sources or sinks abruptly going silent.
- Out-of-schedule or out-of-process disable/destroy tasks.

Every rule needs scope, an owner, and response actions—not merely a dashboard chart.

### 10.2. Anomalies are not proof of intrusion

Spikes can stem from migrations, retries, data restores, or application bugs.

Alerts should include:

- Involved keys and workloads.
- Time window.
- Baseline or comparison criteria.
- Traceable `operationId`/provider references.
- Nearby policy changes.
- Evidence gaps or delays.
- Response runbooks.

Never assume every decrypt failure indicates tampering. Causes may be mismatched AAD, key versions, profiles, or corrupted data.

### 10.3. Event latency vs. detection latency

Distinguish:

```text
T_occurrence: operation occurs
T_receive: collector receives event
T_index: queryable
T_alert: rule fires alert
```

A target like "alert within 2 minutes" must state from which timestamp and for which sources. The number is illustrative, not a universal default for key audits.

Never report compliance because rules run fast post-ingestion while events take hours to reach collectors.

### 10.4. Audit changes that blind auditing

Monitor changes to:

- Event selectors or exclusions.
- Data-access log types.
- Sinks/routing.
- Retention.
- Log delete or read permissions.
- Signing/validation settings.
- Quotas and buffers.
- Sampling on non-samplable layers.

An "audit disabled" event must route/save along a path still observable per design. Logging solely into the very source being disabled risks losing the critical signal.

## 11. Translating decisions into security requirements

### 11.1. Vague statement

> The system must log every key usage.

This fails to specify which layer's "usage," how caches are handled, which events are mandatory, and how logs are protected.

### 11.2. Coverage requirement

> Cryptographic operations within production scope must have corresponding audit sources. Denials prior to providers emit application events; provider calls correlate via references where available. Local operations and cache hits must never be assumed covered by KMS logs.

### 11.3. Schema requirement

> Events must carry identifier, source, timestamps, verified principal, key reference, operation, processing stage, and outcome per versioned schema. `UNKNOWN` states must be preserved when outcomes go unconfirmed; timeouts never convert into proof an operation did not occur.

### 11.4. Sensitive data requirement

> Audits contain no raw keys, private keys, plaintext data keys, credentials, or business plaintext. Contexts and references follow classified allowlists. Data minimization runs at the producer before sending to providers or collectors.

### 11.5. Durability and failure requirement

> Each operation group has a pipeline-unavailability policy, buffer limits, and durable-write confirmation point. Tasks must never skip mandatory audits or log sensitive data to continue. Gaps and indeterminate outcomes must be detected, reconciled, and disclosed within defined deadlines.

### 11.6. Integrity and permission requirement

> Producers lack rights to alter/delete stored evidence beyond appending. Retention and audit admin rights are governed separately. Validation mechanisms execute and run periodic checks; enabling a setting is not proof logs were verified.

### 11.7. Traceability template

```text
ID: KEY-AUDIT-01
Assets:
    key usage evidence and key/data relationships
Scope:
    data-plane + related permission changes
Sources:
    application, provider, pipeline
Schema:
    actor + key reference + operation + stage + outcome
Prohibited data:
    material, credentials, and sensitive plaintext
Completeness:
    coverage matrix and reconciliation
Durability:
    ACK points, buffers, and failure policies
Integrity:
    append rights, retention, and validation
Evidence:
    synthetic test events across the entire pipeline
```

## 12. Risk matrix and acceptance evidence

| Risk | Control | Evidence |
|---|---|---|
| Key abuse lacking context | Schema and correlation | Workload, operation, and purpose identifiable |
| App denies without KMS call | Application decision event | Matching denial record exists |
| Caching hides KMS events | Dedicated local-use coverage | KMS counts never reported as all data accesses |
| Logs leak secrets | Source allowlists | Synthetic sensitive markers absent across pipeline |
| Producer spoofs actor | Verified identity provenance | Self-asserted metadata never logged as fact |
| Timeouts treated as non-execution | `UNKNOWN` outcomes and reconciliation | Investigative state preserved |
| Duplicate events double-counted | Explicit event/attempt IDs | Reconciliation preserves accurate meaning |
| Pipeline full or down | Bounded buffers and failure policies | Mandatory audits never dropped silently |
| Actor erases trails | Separation of duties and integrity storage | Unauthorized edits blocked or detected |
| Digests enabled yet unchecked | Validation workflow | Actual verification outcomes recorded |
| Audit disabled out of policy | Config monitoring | Changes detected and handled |
| Revoked key still used | Rules bound to policy time/version | Alerts fire within published deadline |

## 13. Verification design

The scenarios below serve as implementation testing baselines, not executed test results for a concrete system.

### 13.1. End-to-end synthetic events

Use non-sensitive test keys and data to execute operations within permitted scope.

Trace:

```text
Test request
    → decision
    → provider/local operation
    → outcome
    → collector
    → storage
    → index
    → reconciliation query
```

Verify critical fields match at every milestone. Never stop at seeing one console log line.

### 13.2. Success, denial, failure, and unknown

Cover:

- Valid operations.
- Under-privileged workloads.
- Inactive or revoked keys.
- Tag/MAC verification failures where applicable.
- Provider unavailability.
- Requests timing out after dispatch.
- Business failure after primitive success.
- Retries and late-arriving events.

Expected outcomes must match exact sources and milestones. Never force every system to emit identical events if providers differ, yet explain coverage gaps and apply appropriate compensating controls.

### 13.3. Data leakage tests

Inject synthetic markers into prohibited fields, then inspect in-scope locations:

- Application logs.
- Error handlers.
- Traces.
- Provider context.
- Local spools.
- Collector dead-letter queues.
- Indices.
- Investigative exports.

Never use production secrets to verify redaction. Inspect error paths as well as happy paths.

### 13.4. Pipeline failures and crashes

Cover:

- Disconnected producer–collector links.
- Collector errors.
- Full spools.
- Process crashes after key operations before result events.
- Lost ACKs causing event redelivery.
- Events present in storage yet unindexed.
- New schemas unsupported by consumers.
- Malformed events entering dead-letter paths.

Passing requires obeying failure policies without silently losing records or creating unmanaged raw-data stores.

### 13.5. Integrity and permissions

In test environments, verify:

- Producers cannot alter/delete stored events.
- Principals holding key usage rights alone cannot change retention.
- Audit readers do not automatically hold data decryption rights.
- Log file/object tampering is detected by validation per capability.
- Missing events are caught via reconciliation mechanisms.
- Audit configuration changes produce evidence.

Never equate integrity checks with complete coverage proof. Test both.

### 13.6. Caching and local operations

Run the same application flow in two states:

1. Cache miss, generating provider calls.
2. Cache hit or local use, generating zero new provider calls.

Verify the coverage matrix explains both. If per-access data auditing is required, matching events must exist at managed layers.

If only aggregate metrics exist for local use, conclusions must state that limit explicitly; never fabricate per-operation reports from counters.

### 13.7. Alerting and investigation

Construct synthetic scenarios testing:

- Key usage outside expected workloads.
- Operations on retired versions past creation limits.
- Audit sources going silent.
- Ingestion latency breaching thresholds.
- Exclusion config modifications.
- `STARTED` operations lacking completion.
- Provider calls missing expected correlation.

Verify recipients, actionable contents, and runbooks with owners. A rule sitting in configuration alone does not prove response paths work.

## 14. Retention, recovery, and change management

### 14.1. Retention by purpose

Retention periods must match:

- Incident detection and investigation windows.
- Data/key lifecycles.
- Operational commitments and applicable organizational requirements.
- Log sensitivity.
- Storage costs and queryability.
- Post-purpose deletion policies.

Never retain all fields indefinitely solely because they belong to audits. Conversely, never let indices expire after days when evidence needs span far longer without usable archives.

### 14.2. Audit trail recovery

Backups must preserve:

- Original events per schema.
- Source metadata.
- Reconciliation and dedup mechanisms.
- Digests/signatures/anchors if used.
- Permissions and keys needed to read encrypted logs.
- Tools or rules interpreting legacy schemas.

An unreadable archive or one stripped of integrity evidence fails investigative goals.

### 14.3. Schema versioning

When providers or applications alter formats, protect:

- Old fields from being misread semantically.
- New required fields from being silently dropped.
- Alerts still matching accurate operations/outcomes.
- Retention and indexing preserving schema versions.
- Historical queries handling format shifts.

Never change a mapping retroactively across all data without checking provenance and timestamps.

### 14.4. Changes requiring re-evaluation

- Enabling DEK caching.
- Moving operations from KMS to local.
- Changing providers.
- Changing workload identities or grants.
- Adding tenants/contexts.
- Adding regions or accounts.
- Changing sinks, collectors, or retention.
- Changing schemas, sampling, or event selectors.
- Enabling a new cryptographic operation type.
- Changing log protection mechanisms.

Such changes can break coverage even while business APIs keep running normally.

## 15. Common mistakes

### 15.1. Assuming KMS implies full audits

Verify event types, configuration, routing, retention, and local usage. Providers observe only within their own scope.

### 15.2. Logging plaintext to know which data was read

Use classified references and proper correlation instead. Logging real data creates extra exposure without improving evidence quality.

### 15.3. Recording timeouts as non-execution

Indeterminate outcomes must stay preserved accurately. Reconcile rather than inferring provider state from client errors.

### 15.4. Logging only successes

Denials, errors, policy edits, and audit config changes can all matter for investigations. Coverage must reflect identified risks.

### 15.5. Sampling and reporting complete per-operation coverage

Sampled data never replaces per-operation evidence. Where only aggregates exist, disclose the limit explicitly.

### 15.6. Signed logs mean complete logs

Signatures protect integrity of what was written, not against events dropped prior to writing.

### 15.7. One role both uses keys and deletes all logs

That trail-erasure path must be mitigated via authorization separation, independent storage, and change monitoring.

### 15.8. Enabling validation without running checks

Generating digests or retention configs does not replace actual verification results. Monitor and handle discrepancies actively.

## 16. Key takeaways

Key usage auditing provides structured evidence covering principals, keys, operations, decisions, and outcomes. It must combine application context with key service sources matching real boundaries.

Complete requirements specify coverage, prohibited fields, durable storage points, `UNKNOWN` handling, access permissions, retention, and validation. Caches and local operations easily create blind spots if relying solely on KMS logs.

Acceptance evidence must traverse the entire pipeline and cover successes, denials, failures, retries, disconnects, and config edits. A strong audit trail enables investigation without becoming another store of keys or plaintext.
