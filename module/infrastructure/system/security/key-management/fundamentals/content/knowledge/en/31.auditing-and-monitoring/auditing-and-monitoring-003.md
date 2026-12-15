# Key accessed event

In a key management system, knowing which key is being accessed, who requested access, and whether the operation succeeded is essential for detecting abuse and investigating incidents. A **Key accessed event** is an audit event recording that an identity or workload accessed or requested an operation on a specific key.

Events may be generated when an application asks a KMS/HSM to encrypt, decrypt, sign, verify, wrap, or unwrap, or when an administrative workflow reads metadata, modifies policies, or exports key material. Exact scope depends on the service and provider; therefore, an organization needs a unified taxonomy so systems can analyze and compare events consistently.

Key accessed events help answer: who used the key, which key was used, what operation took place, at what time, from which workload or environment, what the allow or deny decision was, and what the outcome was. Events must contain enough detail for auditing without containing key material, passwords, plaintext, or unnecessary sensitive data.

## 1. What is a Key accessed event?

A key accessed event is a structured record of a key access or key usage request. Depending on architecture, the event may be emitted by a KMS, HSM, cryptographic provider, key management service, or an application layer orchestrating the operation.

An event typically represents a concrete action:

- `Encrypt` or `Decrypt` using a key ID.
- `Sign` or `Verify` using the corresponding key.
- `WrapKey` or `UnwrapKey` in envelope encryption.
- `GetKey`, `GetSecret`, or operations retrieving a key handle/metadata.
- `ExportKey` or `ImportKey`.
- `DescribeKey`, policy change, disable, enable, rotate, or schedule deletion.
- A denied request because the principal lacks permission, the key is inactive, or policy conditions fail.

Not every system calls all of these actions "key access". Some KMS platforms emit separate events for cryptographic operations, administrative operations, and export operations. It is important that the organization understands what the event source actually records and avoids misinterpreting a `Decrypt` event as proof that raw key material was read out.

## 2. Why record key access events?

Key accessed events support multiple security and operational goals:

1. **Accountability:** identify the principal or workload responsible for a key operation.
2. **Threat detection:** detect spikes in decryption frequency, access from unfamiliar workloads, or off-hours operations.
3. **Incident response:** reconstruct the sequence of actions before, during, and after a suspected key compromise.
4. **Compliance:** prove that the organization controls key usage permissions and preserves audit evidence.
5. **Capacity and reliability:** detect provider errors, KMS throttling, HSM unavailability, or workloads calling APIs excessively.
6. **Lifecycle governance:** determine where a key is still used before disabling, rotating, or destroying it.

For example, before revoking a KEK, the operations team can query events by key ID to see which workloads still call `Decrypt` or `UnwrapKey`. If legitimate activity remains, they must coordinate migrating workloads and data before disabling the key.

## 3. Distinguishing metadata access, key usage, and key material export

An event must clearly distinguish access types because risk levels differ.

| Action group | Examples | Audit meaning |
|---|---|---|
| Metadata read | `DescribeKey`, reading status or alias | Principal sees descriptive key info; not necessarily using key material |
| Crypto operation | `Encrypt`, `Decrypt`, `Sign`, `Verify`, `Mac`, `DeriveKey` | Principal asks the system to perform an operation with the key |
| Key wrapping | `WrapKey`, `UnwrapKey` | Another key is protected or unwrapped using a wrapping key; record key IDs of involved keys |
| Get key handle | Obtaining an object reference to the key in provider/HSM | Authorized to use per policy; not synonymous with exporting key bytes |
| Export | `ExportPlaintext`, `ExportWrapped` | Key material leaves the management boundary in a specific format |
| Administration | `CreateKey`, `DisableKey`, `RotateKey`, `SetPolicy`, `ScheduleDeletion` | Changes key state or how the key is managed |

Do not collapse all of these into a single `KEY_ACCESS` event without an `action` or `operation` field. If the system normalizes into a common taxonomy, retain detailed fields to separate metadata reads, crypto operations, and exports.

## 4. Event emission sources

Events should be recorded at the component capable of accurately observing the operation and its outcome.

| Source | Typically observable information | Limitations to note |
|---|---|---|
| KMS audit log | Principal, key ID, API action, policy result, timestamp, request ID | Field names and granularity depend on vendor; may lack application business context |
| HSM audit log | Session, object/handle, operation, login, device errors | May use internal object IDs requiring mapping to key inventory |
| Java security provider | Service/algorithm, provider, certain errors and wrapper-observed operations | Not all providers emit full audit events; app logs do not replace HSM audits |
| Application | User/workload, request ID, tenant, business purpose, and outcome | May be bypassed if app is compromised; not the sole authoritative source |
| IAM/policy engine | Allow/deny decision, principal, policy, and conditions | May not know whether the crypto operation actually completed |

For keys stored in a KMS/HSM, audits at the service or device boundary are usually the primary evidence of actual operations. Applications can enrich with business context such as `orderId` or `tenantId`, but should not self-declare success if the KMS/HSM returned an error.

## 5. Required data fields in a Key accessed event

A structured event should contain the following field groups:

| Group | Suggested fields | Purpose |
|---|---|---|
| Event identity | `eventId`, `eventType`, `schemaVersion` | Unique identification and schema evolution support |
| Timing | `eventTime`, `ingestTime` | Distinguish when the operation happened from when the pipeline received the log |
| Principal | `principalId`, `principalType`, `credentialId` | Identify user, service account, or workload |
| Resource | `keyId`, `keyVersion`, `keyType`, `keyOwner` | Identify the accessed key |
| Operation | `action`, `operation`, `accessMode` | Separate metadata, crypto operation, export, and administration |
| Decision | `authorizationDecision`, `policyId`, `denialReason` | Record allow/deny and policy basis |
| Outcome | `outcome`, `errorCode`, `durationMs` | Know whether operation completed, failed, or was denied |
| Context | `sourceService`, `environment`, `region`, `networkContext` | Support anomalous access detection |
| Correlation | `requestId`, `traceId`, `sessionId`, `correlationId` | Link events across requests and related logs |
| Governance | `changeTicket`, `approvalId`, `reason` | Trace privileged operations or approved changes |

Not every event has all fields. For instance, a `Verify` operation may use a public key; the event does not need `keyOwner` if inventory does not supply it. Mandatory fields should be defined in an internal schema, while optional fields should clearly indicate missing data.

Timestamps should be in UTC with appropriate precision. `eventTime` must reflect when the operation occurred at the source; `ingestTime` reflects when the pipeline received the event. Differences between the two help detect delayed logs or pipeline issues.

## 6. Structured event example

The JSON example below illustrates a KMS allowing a workload to decrypt data with a specific key version:

```json
{
  "eventId": "evt-01JKEYACCESS9M4Q",
  "schemaVersion": "1.0",
  "eventType": "KEY_ACCESS",
  "eventTime": "2026-11-28T04:25:12.481Z",
  "ingestTime": "2026-11-28T04:25:12.620Z",
  "principal": {
    "id": "workload:billing-api",
    "type": "SERVICE_ACCOUNT"
  },
  "resource": {
    "keyId": "kms/prod/billing-dek-kek",
    "keyVersion": "v7",
    "keyType": "SYMMETRIC"
  },
  "action": "Decrypt",
  "accessMode": "CRYPTO_OPERATION",
  "authorization": {
    "decision": "ALLOW",
    "policyId": "billing-api-decrypt-v3"
  },
  "result": {
    "outcome": "SUCCESS",
    "durationMs": 18
  },
  "context": {
    "environment": "production",
    "region": "ap-southeast-1",
    "requestId": "req-8f12a9",
    "traceId": "trace-43b7d1"
  }
}
```

This example contains no key bytes, passwords, plaintext, or ciphertext. If an event needs to indicate which data was decrypted, use an approved business identifier or data classification; avoid putting sensitive content into logs.

For a denied request, the event must record `decision=DENY`, outcome `DENIED`, and a reason code sufficient for investigation, such as `ACCESS_DENIED`, `KEY_DISABLED`, `INVALID_KEY_STATE`, or `POLICY_CONDITION_FAILED`. Do not log authentication credentials sent with the request.

## 7. Emitting events without exposing key material

Audits must record key usage without becoming a key leakage channel. Never include the following in events:

- Key bytes, private key encodings, or `SecretKey.getEncoded()` values.
- Passwords, PINs, API tokens, client secrets, or access tokens.
- Plaintext before encryption or after decryption.
- Wrapped keys if the organization classifies the blob as sensitive recoverable material and there is no explicit audit need.
- Nonces, ciphertexts, or AAD if they contain sensitive data or are unnecessary for audit goals.
- Full request/response payloads or stack traces that might contain secrets.

Typically, key ID, key version, action, principal, decision, outcome, and request ID suffice for auditing. If data inspection is needed, use a controlled reference ID rather than logging the data directly.

Logging should use an allowlist of permitted fields instead of serializing the entire request object. This reduces the risk that a newly added request field accidentally appears in the audit.

## 8. Java example: emitting audit events for key operations

Applications can enrich audits with business context after calling a KMS/provider. The example below illustrates an event record and publishing interface. In practice, authoritative KMS/HSM audit sources must still be enabled to capture operations at the key management boundary.

```java
import java.time.Instant;

public record KeyAccessEvent(
        String eventId,
        Instant eventTime,
        String principalId,
        String keyId,
        String keyVersion,
        String action,
        String authorizationDecision,
        String outcome,
        String requestId,
        long durationMs,
        String errorCode) {}

public interface KeyAuditSink {
    void publish(KeyAccessEvent event);
}
```

A wrapper can emit events for operation results:

```java
import java.time.Instant;
import java.util.UUID;
import javax.crypto.Cipher;
import javax.crypto.SecretKey;

public final class AuditedDecryptor {
    private final KeyAuditSink auditSink;

    public AuditedDecryptor(KeyAuditSink auditSink) {
        this.auditSink = auditSink;
    }

    public byte[] decrypt(
            SecretKey key,
            String keyId,
            String keyVersion,
            String principalId,
            String requestId,
            byte[] nonce,
            byte[] ciphertext) throws Exception {

        String eventId = UUID.randomUUID().toString();
        long startedAt = System.nanoTime();
        byte[] plaintext;
        try {
            Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
            cipher.init(Cipher.DECRYPT_MODE, key,
                    new javax.crypto.spec.GCMParameterSpec(128, nonce));
            plaintext = cipher.doFinal(ciphertext);
        } catch (Exception e) {
            try {
                auditSink.publish(new KeyAccessEvent(
                        eventId, Instant.now(), principalId, keyId, keyVersion,
                        "Decrypt", "ALLOW", "FAILURE", requestId,
                        (System.nanoTime() - startedAt) / 1_000_000,
                        e.getClass().getSimpleName()));
            } catch (RuntimeException auditFailure) {
                e.addSuppressed(auditFailure);
            }
            throw e;
        }

        auditSink.publish(new KeyAccessEvent(
                eventId, Instant.now(), principalId, keyId, keyVersion,
                "Decrypt", "ALLOW", "SUCCESS", requestId,
                (System.nanoTime() - startedAt) / 1_000_000, null));
        return plaintext;
    }
}
```

This is a simple example illustrating event structure, not a complete audit system. `authorizationDecision=ALLOW` in the example only reflects that the application allowed calling the wrapper; if the KMS/HSM performs separate policy evaluation, obtain the decision from the authoritative audit source. For operations denied before calling the provider, the application or policy engine must emit the corresponding deny event. Publishing the success event sits outside the decryption `try/catch` so an audit write error is not mistaken for a decryption error. Production should use a durable sink/outbox and clearly define behavior when the sink fails to avoid losing events or causing clients to retry an already completed operation.

In production, ensure audit events are not lost when the sink is temporarily unavailable. Use a durable queue or outbox, bounded retries, and alerts when backlog grows. Whether to block cryptographic operations when the audit sink fails must depend on security and availability requirements; for privileged or export operations, policy may require fail-closed behavior.

## 9. Protecting audit log integrity and availability

If an attacker can modify or delete events, audits cease to be reliable evidence. Therefore, systems must protect both logs at the source and the forwarding pipeline.

Common measures:

- Send logs to a centralized store with separate write permissions for agents and read permissions for auditors.
- Use storage with retention lock or tamper/deletion protection per policy.
- Sign or hash-chain log batches when change detection is required; protect audit signing keys independently of application keys.
- Synchronize time with a trusted source; monitor clock drift and delayed events.
- Encrypt logs in transit and at rest; manage log encryption keys separately from audited keys.
- Monitor pipelines, queues, collectors, dropped events, retries, and storage capacity.
- Separate KMS/HSM administrators from those with permissions to modify or delete audit logs.
- Test log retrieval during incidents and ensure retention meets policy.

Do not use the audited key itself to sign or encrypt its own audit logs if doing so creates a circular dependency or enables key administrators to alter evidence. Audit protection keys require separate ownership, permissions, and recovery procedures.

## 10. Monitoring and detecting anomalous access

Audit events serve as input for monitoring. An individual event may be valid, whereas a sequence of events or behavioral shift can indicate risk.

Some detection rules:

| Signal | Indicator requiring investigation |
|---|---|
| Sudden spike in `Decrypt` frequency | Workload may be bulk-reading data or credentials may be abused |
| New principal using a sensitive key | IAM permissions may be misgranted or an unfamiliar workload exists |
| Access outside expected environment/region | Possible misconfiguration or unauthorized activity |
| Repeated denied requests | Possible permission probing, stale credentials, or out-of-sync policy changes |
| Unusual `ExportKey` or `GetKeyMaterial` | Risk of key material leaving the protection boundary |
| `DisableKey`, `ScheduleDeletion` without change ticket | Risk of sabotage or erroneous administrative action |
| A key version suddenly stops being used | Rotation may be complete or a workload may be broken; reconcile against plan |
| Delayed or missing audit events | Pipeline may be disrupted or logs tampered with |

Monitoring should combine baselines by workload, key type, environment, active hours, and data volume. Do not set one fixed threshold for every key because a high-throughput encryption service behaves differently from a rarely used administrative signing key.

## 11. Metrics and dashboards for key access

Beyond individual events, track aggregate metrics to spot trends and operational issues.

Useful metrics include:

- Operations by `keyId`, `action`, `principal`, and `outcome`.
- Allow/deny ratio by workload and policy.
- KMS/HSM error rates, timeouts, throttling, and p50/p95/p99 latency.
- Counts of export, unwrap, decrypt, and sign over time.
- Counts of active, disabled, retired, and soon-to-expire key versions.
- Time from event occurrence to ingestion into the SIEM.
- Counts of dropped, retried, or overdue queued events.
- Count of new principals accessing a key and count of policy changes.

Do not use key material, tokens, or sensitive data as metric labels. `keyId` can have high cardinality; dashboards should consider grouping by owner, service, environment, or key classification, while detailed lookups use the log/event store.

## 12. Event correlation and incident investigation

A single business operation can generate multiple events: application receives request, policy engine evaluates permissions, KMS performs decrypt, database returns data, and application returns response. To investigate, link events using standardized `requestId`, `traceId`, `sessionId`, or correlation IDs.

When investigating a key ID, build a timeline including:

1. Key creation time and metadata/policy modification events.
2. Principals that accessed the key and operation types invoked.
3. Allow, deny, failure, and timeout events.
4. Changes to IAM permissions, roles, workload identities, and provider configurations.
5. Export, wrap, unwrap, backup, import, and rotation events.
6. Revocation, disable, schedule deletion, or destruction events.
7. Business requests and dependent data within the relevant time window.

If key compromise is suspected, determine not only who called the API, but also whether key material could have been exported or accessed via another path. A successful `Decrypt` event proves the decryption operation ran, but does not by itself prove that plaintext reached an authorized user or was not stored elsewhere.

## 13. Retention and audit access permissions

Audit logs may contain identities, system architecture, and sensitive activities. Access permissions and retention periods must be restricted based on investigative needs, legal requirements, and organizational policy.

A retention policy should define:

- Which event groups require longer retention, such as export, key policy changes, destruction, and root key operations.
- Hot retention for fast queries and archive retention.
- How archives are protected, encrypted, verified for integrity, and restored.
- Who may query, export, or delete logs; deletion must be controlled and separately audited.
- How to handle personal data or unnecessary business information in events.
- How to preserve evidence during an incident or legal hold request.

Do not retain every field indefinitely simply because it is possible. Minimal collection and targeted retention reduce privacy risks, costs, and the scope of exposed data if the logging system is compromised.

## 14. Key accessed event implementation checklist

- Define an event taxonomy covering metadata access, crypto operations, export, and key administration.
- Enable auditing at the KMS/HSM/provider wherever actual operations can be observed.
- Record principal, key ID/version, action, decision, outcome, timestamp, and request/correlation ID.
- Record allow, deny, failure, and sensitive administrative operations.
- Distinguish `eventTime` and `ingestTime`; synchronize clocks.
- Never log key material, passwords, tokens, plaintext, or unnecessary sensitive data.
- Enrich with application business context without replacing KMS/HSM audits.
- Protect logs from modification/deletion; separate log administration from key management permissions.
- Monitor dropped events, pipeline delays, queue backlogs, and storage capacity.
- Configure alerts for unusual exports, decrypt spikes, unfamiliar principals, and policy changes.
- Define retention, query permissions, archiving, and legal holds.
- Practice querying timelines by key ID and investigating an unauthorized access event.

The key accessed event is the foundation for turning key usage into auditable evidence and monitorable data. A good event must accurately identify the principal, key, operation, decision, and outcome; be emitted from a trusted source; preserve integrity and availability; and avoid logging key material or plaintext. By combining KMS/HSM audits with application context and baseline-driven monitoring, an organization can detect anomalous access, investigate incidents, and govern the key lifecycle based on evidence.

## References

- [NIST SP 800-57 Part 1 Rev. 5: Recommendation for Key Management](https://csrc.nist.gov/pubs/sp/800/57/pt1/r5/final)
- [NIST SP 800-92: Guide to Computer Security Log Management](https://csrc.nist.gov/pubs/sp/800/92/final)
- [NIST SP 800-53 Rev. 5: Security and Privacy Controls for Information Systems and Organizations](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final)
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html)
- [Java SE API: `java.security.Provider`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/security/Provider.html)
