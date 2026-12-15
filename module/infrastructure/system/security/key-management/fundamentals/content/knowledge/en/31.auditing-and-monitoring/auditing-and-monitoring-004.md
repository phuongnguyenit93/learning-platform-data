# Key used event

A key used event records a cryptographic key operation such as encryption, decryption, signing, signature verification, key wrapping, or unwrapping. The event helps an organization answer crucial questions: which key was used, by which identity, for what operation, at what time, where the request originated, and what the outcome was.

In cryptographic key management, the key lifecycle does not end at creation, storage, and rotation. Organizations must also know how keys are being used in order to detect unauthorized access, investigate incidents, verify policy compliance, and prove sensitive operations are traceable. Key used events are part of the audit trail and monitoring, particularly for keys held in a KMS or HSM.

## 1. Learning objectives

After this lesson, you will be able to:

- Explain key used events and distinguish them from key administration events or application business events.
- Identify the fields needed in a key usage audit event.
- Distinguish between encrypt, decrypt, sign, verify, wrap, unwrap, and generate data key operations.
- Design an event collection, normalization, storage, and protection flow.
- Combine KMS/HSM events with application logs and identity systems.
- Detect anomalous key usage patterns and build investigable alerts.
- Understand audit event limitations when applications cache DEKs or execute cryptography outside the KMS.

## 2. What is a Key used event?

A key used event is a record describing an instance or request of using a key. In a KMS, the event is typically emitted when a key operation API is called, such as `Encrypt`, `Decrypt`, `Sign`, `Verify`, or `GenerateDataKey`. In an HSM, events may be logged at the appliance, partition, client library, or HSM management system, depending on the product.

For example, the Billing service calls the KMS to decrypt an encrypted data key to read an invoice record. A key used event can record:

- The key or key version requested.
- The authenticated principal, such as Billing's workload identity.
- The operation being decrypt or unwrap.
- Timestamp, request ID, and calling source.
- Permitted context or metadata.
- Authorization decision and operation outcome.

The event neither needs nor is allowed to contain plaintext key material, authentication secrets, or sensitive decrypted data. The goal is to capture evidence of key activity without creating another secret store.

A key used event may correspond to one API call, one cryptographic operation, or a batch aggregated by a provider. Understand the exact event semantics of your platform before building metrics or alerts on event counts.

## 3. Why record key usage?

Without usage data, an organization cannot easily tell whether a key is still needed, which workloads depend on it, or whether it is being used outside its intended purpose.

Key used events support the following objectives:

1. **Traceability:** identify principal, key, operation, and timestamp during an incident.
2. **Abuse detection:** recognize spikes in decrypt or sign, unfamiliar callers, or unusual off-hours activity.
3. **Authorization verification:** compare actual activity against approved roles and policies.
4. **Lifecycle management:** find unused keys, consumers still on old versions, or keys with unusual call frequencies.
5. **Incident investigation:** link KMS operations with application requests, end users, and affected resources.
6. **Auditing:** provide evidence of key usage and allow/deny decisions.
7. **Operations:** track errors, latency, quotas, and KMS/HSM availability.

A single event rarely proves whether behavior is legitimate or malicious. Its value grows when combined with identity, policy, key state, application logs, and normal usage baselines.

## 4. Distinguishing key used events from other event types

Key management systems generate multiple event groups. They should not be collapsed into one type because each group answers a different question.

| Event type | Examples | Primary question |
|---|---|---|
| Key lifecycle event | CreateKey, ImportKey, RotateKey, DisableKey, ScheduleDeletion | How was the key created or how did its state change? |
| Key used event | Encrypt, Decrypt, Sign, Verify, WrapKey, UnwrapKey | Who requested to use the key and what was the outcome? |
| Access control event | GrantRole, RevokeRole, SetKeyPolicy, DenyAccess | Who modified access permissions? |
| Authentication event | Login, AssumeRole, WorkloadIdentityTokenIssued | Which identity authenticated or was issued credentials? |
| Application event | ReadInvoice, ApprovePayment, ExportReport | Which business action did the application perform? |
| Infrastructure event | HSM restart, KMS outage, policy deployment | What changed or failed in the key-protecting infrastructure? |

For example, a `Decrypt` event shows a decryption operation was requested. It does not by itself prove the end user was authorized to read the invoice. To understand the business action, correlate the event with the application's request ID or trace ID and check authorization at the business layer.

Conversely, an application log stating "read invoice" is insufficient to prove which KMS decryption occurred. The two data sources complement each other.

## 5. Operations to monitor

Which operations are recorded depends on key type, service, and APIs offered by the system. Common groups include:

| Operation | Meaning | What to observe |
|---|---|---|
| Encrypt | Encrypt plaintext using a key or key management service | Principal, key ID/version, request count, errors, and caller |
| Decrypt | Decrypt ciphertext | Data scope, principal, frequency, errors, and timing |
| Sign | Create digital signature or MAC | Signing key, algorithm, workload, and signing volume |
| Verify | Verify digital signature or MAC | Caller, verification result, and error patterns |
| WrapKey | Wrap a DEK or key material using a KEK | Wrapping key, type of wrapped material, and context |
| UnwrapKey | Unwrap wrapped data key material | Principal, key version, and unwrap purpose |
| GenerateDataKey | Generate a DEK, typically returning plaintext DEK and its encrypted copy | Key ID, encryption context, generation count, and caller |
| ReEncrypt | Move ciphertext from one key or context to another | Source key, destination key, caller, and outcome |
| DeriveKey | Derive child key from a base key or secret | Derivation algorithm, context, and principal |

Some platforms do not emit separate events for all operations or may log them under different API names. Catalog event types based on your vendor's audit documentation and configuration.

Sensitive operations such as `Decrypt`, `UnwrapKey`, `Sign`, `Export`, or policy modifications generally require higher monitoring levels. However, `Encrypt` or `Verify` can also be abused to exhaust resources or probe information if an API responds differently based on input.

## 6. Structure of a key used event

A useful event needs enough information for investigation and correlation while limiting sensitive data. Fields can be grouped into:

| Group | Example fields | Purpose |
|---|---|---|
| Event identity | event_id, event_type, schema_version | Identify, classify, and handle schema versions |
| Time | event_time, observed_time | Timestamp of operation and timestamp of pipeline collection |
| Principal | principal_id, principal_type, session_id | Identify person or workload |
| Key | key_id, key_version, key_type, key_state | Identify the key used |
| Operation | operation, algorithm, mode | Identify operation and algorithm |
| Resource | project, account, tenant, region | Identify resource scope |
| Request | request_id, trace_id, source_service | Link to application request |
| Network | source_ip, source_region, user_agent, or workload metadata | Investigate caller origin where appropriate |
| Authorization | decision, policy_id, role, or permission context | Explain access decision |
| Outcome | result, error_code, latency_ms | Track outcome and operational metrics |
| Context | encryption_context or context fingerprint | Distinguish usage purpose without exposing data |

Not all platforms supply every field. Do not fabricate speculative values if the source does not record them; use null or mark as unavailable per the normalized schema.

### 6.1. Event time and observed time

Event time is when the operation occurred according to the event source. Observed time is when the pipeline received the event. The two timestamps may differ due to latency, retries, queues, or clock skew between systems.

Keeping both fields helps detect late-arriving events, calculate collection lag, and order events during investigation. Systems should synchronize clocks using a trusted source and store consistent time zones or UTC.

### 6.2. Key ID and key version

Key ID identifies the logical key. Key version identifies the specific material version or operational version used. Both fields are vital during rotation: a key may have multiple versions, where older versions are still needed to decrypt previously encrypted data.

If an event logs only the key ID, investigators may not know which version handled the request. Whenever the platform provides a version ID, store it alongside the version state at operation time.

### 6.3. Principal and workload identity

Principal must be recorded as a stable identifier linkable to IAM or an identity provider. Display names can change and are insufficient to uniquely identify an entity.

For workloads, record the service identity, service account, or workload principal. If a service shares one credential across multiple workloads, the audit event can identify only the shared credential, reducing accountability.

### 6.4. Authorization decision and outcome

Authorization decision indicates whether the policy engine allowed the request. Outcome indicates whether the actual operation succeeded or failed. These two fields are not identical:

- Deny: policy forbade the operation.
- Allow but operation failed: request passed permission checks but the operation failed due to malformed ciphertext, unavailable key version, quota, or service error.
- Allow and operation succeeded: operation was permitted and completed.

Keeping decision and outcome separate helps distinguish security issues from operational issues.

## 7. Event schema example

An illustrative JSON record:

~~~json
{
  "event_id": "evt-7f2a91",
  "schema_version": "1.0",
  "event_type": "kms.key.used",
  "event_time": "2026-11-28T03:15:22.481Z",
  "observed_time": "2026-11-28T03:15:23.017Z",
  "principal": {
    "id": "workload:billing-api-prod",
    "type": "workload"
  },
  "key": {
    "id": "key/billing-data-kek",
    "version": "v12",
    "purpose": "encryption"
  },
  "operation": {
    "name": "Decrypt",
    "algorithm": "AES-256-GCM"
  },
  "resource": {
    "project": "billing-prod",
    "region": "asia-southeast1"
  },
  "request": {
    "id": "req-91c4",
    "trace_id": "trace-6d20",
    "source_service": "invoice-reader"
  },
  "authorization": {
    "decision": "allow",
    "policy_id": "billing-decrypt-policy"
  },
  "outcome": {
    "result": "success",
    "latency_ms": 18
  }
}
~~~

This is an illustrative schema, not a standard format of a specific vendor. IDs are sample data as well. In real systems, the schema needs clear rules for required fields, optional fields, unavailable values, and compatible versions.

Do not place ciphertext, plaintext, keys, access tokens, client secrets, or entire request payloads into events merely to enrich investigative data. If linking to business data is needed, use a request ID, resource ID, or securely designed fingerprint.

## 8. Encryption context and sensitive data

Encryption context is an additional set of attributes used in some encryption systems to bind an operation to a context, such as tenant, record type, or data domain. Context may appear in audit events and aid investigations by indicating the operation's purpose or data domain.

Context is usually not secret and in some APIs is passed in plaintext. Therefore, do not put sensitive info such as customer names, account numbers, emails, personal data, or business content directly into context unless strictly required.

Prefer non-sensitive identifiers, classification tags, or controlled fingerprints. If context contains client-supplied values, treat it as untrusted input until validated and normalized.

Encryption context does not replace authorization. A context containing a valid tenant value does not prove the principal is allowed to access that tenant. Policies must verify the relationship between principal, resource, and context.

## 9. Event sources and trust levels

Sources that can generate key used events:

- **KMS control plane or data plane:** records API requests to use keys, principal, resource, and outcome on the key management service side.
- **HSM audit facility:** records operations inside the device or partition per vendor capabilities.
- **Client library or SDK:** writes application logs when calling KMS/HSM.
- **API gateway or service mesh:** records requests passing through intermediary layers.
- **Business application:** records business reason, end user, and request/trace ID.

Events emitted by KMS/HSM are typically the primary evidence of operations received or processed by the key management service. Application logs add business context. Client-written logs should not be treated as the sole proof that a key was used; a compromised application can modify or skip its own logging.

Conversely, KMS events may lack full end-user or business-purpose information. Combine sources using request ID, trace ID, principal ID, and resource ID.

## 10. Event collection and processing flow

An audit pipeline may consist of the following steps:

1. **Emission:** KMS/HSM generates an event when an operation is called or completes.
2. **Forwarding:** audit service, event stream, or agent sends the event to the collection layer.
3. **Source verification:** verify source identity, signatures, or channel protections per platform capabilities.
4. **Normalization:** map events to a common schema, normalizing timestamps, operations, principals, and key IDs.
5. **Controlled enrichment:** link owner, service, environment, policy, and necessary CMDB info.
6. **Storage:** write to an audit store with access controls, integrity protection, and appropriate retention.
7. **Analysis:** produce metrics, baselines, detection rules, and alerts.
8. **Investigation:** correlate events with application logs, identity providers, change records, and incidents.

~~~mermaid
flowchart TD
    A[KMS or HSM] --> B[Audit event source]
    C[Application logs] --> D[Event collector]
    B --> D
    D --> E[Verify and normalize]
    E --> F[Protected audit storage]
    E --> G[Metrics and detection]
    G --> H[Alert and investigation]
    F --> H
    H --> I[Incident response]
~~~

The pipeline must be monitored like a security service. If an event source stops sending, queues clog, or collectors lose connectivity, the organization can lose visibility without realizing it. Monitor heartbeats, event volume, ingestion lag, dropped events, and source verification errors.

## 11. Ensuring audit log integrity and reliability

Audit logs are only valuable when you can trust that events have not been tampered with or deleted without authorization. Appropriate controls may include:

- Sending events directly from KMS/HSM services to a separate audit account or zone.
- Restricting write and read permissions per least privilege.
- Separating key administration permissions from audit store administration permissions.
- Using storage with retention lock, immutability, or WORM mechanisms when appropriate.
- Enabling versioning and delete protections on storage if supported by the platform.
- Protecting transport channels, authenticating producers, and verifying signatures or checksums when available.
- Monitoring changes to audit configuration, subscriptions, sinks, retention, and access permissions.
- Backing up and testing recoverability of audit data.

Hash chains or digital signatures can help detect tampering if implemented properly, but do not by themselves prevent an attacker from deleting the entire chain or compromising the signing key. Protect data, verification keys, checkpoints, and administrative permissions together.

Retain original events or preserve retrievability of originals from a trusted source. When normalizing or enriching, avoid overwriting original data; store normalized fields separately and preserve source info, receipt time, and schema version.

## 12. Handling duplicate, late, and out-of-order events

Distributed pipelines can deliver events multiple times, late, or out of chronological order of occurrence. This often happens with retries, queues, network disruptions, or multi-region processing.

Processing design should:

- Use a stable event ID to deduplicate records when aggregating.
- Keep event time and observed time separate.
- Never assume arrival order equals operation order.
- Use time windows and watermarks when computing metrics or detecting action sequences.
- Implement gap detection, sequence discontinuity checks, or silent-source detection if supported by the platform.
- Retain raw events so reprocessing is possible if a parser or schema mapping has bugs.

Never drop an event simply because it arrived late. A delayed `Decrypt` event can be critical evidence in an investigation, even if it no longer fits a real-time dashboard window.

## 13. Tracking key usage baselines

A baseline describes normal usage behavior of a key or workload over a time period. Baselines can be built on:

- Request count by key ID, principal, operation, and environment.
- Ratio of Encrypt/Decrypt/Sign/Verify.
- Distribution by time of day and day of week.
- Caller origin, geographic region, service identity, or network zone.
- Latency, error rate, and quota consumption.
- Key versions used and version transition timing.
- Normalized encryption context or data domain.

For example, workload `invoice-reader-prod` normally calls `Decrypt` at a steady rate during business hours. A multi-fold spike in a short span, especially from a new principal or region, requires inspection.

Baselines should not be one static number for every system. Traffic can vary by season, batch jobs, month-end close, or migration waves. Combine statistical thresholds, operational schedules, and change management info to reduce false alerts.

## 14. Detecting anomalous activity

Patterns worth monitoring:

### 14.1. Decrypt spikes

A principal performing an unusually high number of `Decrypt` calls may be bulk-reading data, running legitimate batch processing, or abusing credentials. Compare against baseline, job schedules, tenants, key versions, and business logs.

### 14.2. Key usage from unfamiliar identities or sources

A production key invoked by an unregistered workload, new service account, or unexpected network source may indicate compromised credentials or overly broad policies.

### 14.3. Old version access

After rotation, continued use of an old version may be valid when decrypting historical data. However, if a workload performing new encryption still uses the old version past cutover time, inspect configuration and deployment status.

### 14.4. Anomalous signing

Sudden spikes in signing rate, new signers, or signing requests outside expected release flows can compromise authenticity of tokens, artifacts, or transactions. Correlate with signature-issuing systems and change records.

### 14.5. Sensitive operations outside change schedules

Disabling, exporting, importing, rotating, or modifying policy can disrupt services or alter protection levels. If an event lacks a corresponding ticket or approval, verify it.

### 14.6. Authentication and authorization failure patterns

Repeated consecutive denies, authentication errors from one principal, or attempts against many key IDs may signal permission probing or misconfiguration. Do not jump straight to concluding an attack; cross-check against rollouts, IAM changes, and application bugs.

### 14.7. Telemetry gaps

Event volume dropping to zero, lost heartbeats, rising ingestion lag, or disabled subscriptions may indicate a broken or tampered monitoring pipeline. This is a security signal warranting its own alert.

## 15. Building rules and alerts

A useful alert must clearly define conditions, severity, owner, and next steps. Examples:

| Rule | Suggested condition | Priority | Initial action |
|---|---|---|---|
| Decrypt spike | Decrypt count exceeds baseline by principal and key in short window | High | Verify batch/job, principal, tenant, and caller origin |
| Unknown principal | Sensitive key invoked by principal outside approved inventory | High | Check role bindings and identity credentials |
| Unexpected key version | Workload encrypting new data continues using old version post-cutover | Medium | Check config, caches, and rollout |
| Unusual signing | Sign surges or originates from a non-expected signer service | High | Check signed token/artifact and request source |
| Policy change without change record | Policy or role binding changed without linked change ticket | High | Verify actor and restore policy if needed |
| Audit pipeline gap | Lost heartbeat, anomalous event volume, or ingestion lag over threshold | High | Check event source, collector, queue, and config permissions |
| Repeated denied operations | Multiple denies on same principal or across multiple keys | Medium/High | Distinguish misconfiguration from permission probing |

Rule thresholds must be tuned to actual load. Alerts should link to related events, dashboards, owners, and runbooks. Avoid creating alerts that contain only a number without enough context to act.

## 16. Correlating KMS events with application logs

KMS events typically identify principal and key but may not know the end user, business record, or reason for reading data. Application logs typically have business info but may lack exact key version or KMS operation details.

To link both sources:

1. Generate a request ID or trace ID at the request ingress boundary.
2. Propagate the ID across service calls and supported KMS metadata if allowed.
3. Log request ID, trace ID, service identity, and resource ID in application logs.
4. Retain corresponding IDs in KMS events if supported by the API or provider.
5. Synchronize clocks and standardize ID formats.
6. During investigations, join events by ID first; use time windows and principal only as secondary criteria when IDs are missing.

Do not stuff personal data or business payloads into encryption context just for correlation. Random or opaque request IDs are usually more appropriate.

## 17. Observability limits with envelope encryption and caching

A common misconception is that every time an application encrypts data, it generates a key used event in the KMS. This is not always true.

In envelope encryption, an application may call the KMS to generate a DEK or unwrap an encrypted DEK, and then use the plaintext DEK in memory to encrypt many local records. If the DEK is cached, the KMS logs only the actual `GenerateDataKey`, `Decrypt`, or `UnwrapKey` calls made. Local AES-GCM operations will not emit events at the KMS.

Therefore:

- KMS events show calls to the key management service.
- Application telemetry can record actual data encryption operations performed with DEKs in-process.
- HSM audits can record operations inside the HSM if keys and algorithms execute inside the device.
- Cache lifetime and volume of data processed per DEK must be managed under the system's cryptographic policy.

If you rely solely on KMS events to count encrypted or decrypted records, reports may undercount reality. Explicitly state whether metrics measure KMS calls or application cryptographic operations.

## 18. Protecting event data and audit access permissions

Audit events can disclose architecture, service names, workload identities, access times, processing frequency, and tenant relationships. Even without key material, this remains sensitive data.

Apply these measures:

- Collect only fields needed for auditing and monitoring.
- Mask or exclude secrets, tokens, plaintext, unnecessary ciphertext, and personal data.
- Restrict event readers by role; business applications do not need permission to read all audit logs.
- Separate log viewing permissions from permissions to modify retention, delete, or alter pipelines.
- Encrypt audit data at rest and in transit.
- Monitor access, exports, and configuration changes of the audit store.
- Set retention per legal, contractual, investigative, and internal policy requirements.
- Delete or anonymize data when retention expires and deletion is permitted by policy.

Auditors need enough data to inspect without automatically needing access to plaintext or key usage rights. Log store administrators should likewise not gain permission to change key policies simply because they manage audit data.

## 19. Investigating a key used event

When a suspicious event appears, investigate in sequence:

1. Verify the event comes from a trusted source and inspect event ID, event time, and observed time.
2. Identify key ID, key version, operation, principal, and resource scope.
3. Inspect authorization decision, policy ID, role bindings, and recent permission changes around that time.
4. Look up workload owner, deployment, identity session, and network origin.
5. Correlate request ID or trace ID with application logs, API gateway, and business systems.
6. Compare frequency, timing, tenant, and operation against baseline.
7. Check change tickets, batch schedules, migrations, or legitimate operational activity.
8. Identify potentially affected data or functions; do not infer scope solely from event count.
9. If signs of abuse exist, engage incident response procedures to restrict permissions, revoke credentials, or disable keys based on impact assessment.
10. Preserve original events, document decisions, and record investigative findings.

Do not delete or modify suspicious events during an investigation. Analysis notes belong in a separate case management system linked by event ID.

## 20. Example: investigating an anomalous Decrypt burst

An alert reports that key `customer-record-kek-prod` saw `Decrypt` volume spike tenfold above baseline within ten minutes.

The operations team executes:

1. Group by key ID, key version, and principal to identify the workload causing the increase.
2. Match the principal against inventory; discover requests come from `report-export-prod`.
3. Look up trace IDs and application logs; find a newly deployed report export job.
4. Check change tickets and confirm the new job was approved, but pagination configuration had a bug causing the same data to be read repeatedly.
5. Pause the job, verify no unauthorized cross-tenant access occurred, and inspect completed operations.
6. Fix the bug, rerun with batch limits, then monitor metrics to confirm traffic returns to baseline.
7. Document root cause, scope, remediation decision, and adjust rules to distinguish approved batch runs from anomalous behavior in the future.

If the investigation showed an unrecognized principal or signs of compromised credentials, the response would escalate to security incident procedures: restricting or revoking permissions, preserving logs, and assessing affected data.

## 21. Operational metrics for the audit pipeline

Beyond key operation metrics, monitor the health of the pipeline itself:

| Metric | Meaning | Sign requiring action |
|---|---|---|
| Event ingestion rate | Number of events received over time | Sudden drop to 0 or abnormal spike |
| Ingestion lag | Latency from event time to observed time | Exceeds operational target |
| Dropped / rejected events | Events lost or invalid | Rising steadily or an entire source rejected |
| Duplicate rate | Percentage of duplicate events | Sharp rise after retries or queue changes |
| Source heartbeat | Whether event producer is active | Lost heartbeat or missing expected events |
| Parse failure rate | Percentage of events failing normalization | Rises after provider schema changes |
| Storage write failure | Errors writing to the audit store | Risk of losing evidence |
| Alert delivery latency | Time from event to alert | Alerts arrive too late to respond |

Set latency and completeness targets based on system criticality. Maintain a runbook for pipeline outages, because audit gaps can conceal key usage activity.

## 22. Key used event implementation checklist

- [ ] Identified key usage operations to audit at KMS/HSM.
- [ ] Understood vendor event types and telemetry limitations.
- [ ] Events include event ID, event time, observed time, and schema version.
- [ ] Events identify principal, key ID, key version, and operation when provided by source.
- [ ] Authorization decision and operation outcome are separate.
- [ ] Request ID or trace ID present to link with applications.
- [ ] No key material, secrets, tokens, plaintext, or unnecessary business data logged.
- [ ] Encryption context and metadata reviewed for sensitive data.
- [ ] Raw events preserved and pipeline verifies sources.
- [ ] Audit store has access controls, encryption, retention, and integrity protection.
- [ ] Handling in place for duplicates, delayed, out-of-order events, and schema errors.
- [ ] Baselines established per principal, key, operation, and environment.
- [ ] Rules configured for Decrypt spikes, unfamiliar principals, anomalous Sign, and telemetry gaps.
- [ ] Correlated with application logs, IAM, and change management.
- [ ] Dashboards and runbooks available to investigate alerts.
- [ ] Distinguished KMS calls from local crypto operations using cached DEKs.
- [ ] Periodic verification of audit log collection and recovery capabilities.

## Conclusion

Key used events capture evidence that a key was requested for a specific operation, by which identity, on which resource, and with what outcome. These events support traceability, auditing, abuse detection, and key lifecycle management. A sound audit system requires a consistent schema, reliable event times, key ID and version, principal, operation, authorization decision, outcome, and request IDs for correlation. Events must be collected from trusted sources, integrity-protected, stripped of sensitive secrets, and retained per policy. During analysis, combine KMS/HSM events with application logs and identity telemetry, while recognizing that DEK caching means many local encryption operations may not emit a KMS event per data access.
