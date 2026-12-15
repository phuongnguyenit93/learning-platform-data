# Alerting on key abuse

Alerting on key abuse is the mechanism for timely detection and notification of cryptographic key usage deviating from approved purposes, scopes, or operational rhythms. Its objective is to detect unauthorized access, abuse of legitimate privileges, key material leakage, suspicious policy changes, and operations capable of breaking data decryption or verification.

A successful KMS call is not automatically safe. An attacker can hijack a valid workload identity and invoke `Decrypt` or `Sign` through legitimate APIs for illicit purposes. Therefore, detection must combine audit events from KMS/HSM, identity providers, applications, control planes, and infrastructure; then compare principal, key, operation, context, timing, caller origin, and baseline deviations.

In cryptographic key management, alerting must help operations teams answer: who used the key, which key was used, what operation ran, what the outcome was, where the request originated, whether it matches workload/purpose/tenant, and what containment is needed. Alerts must contain enough detail for triage without including passwords, plaintext, DEKs, KEKs, private keys, or sensitive data.

## 1. Why alert on key usage behavior?

A key can protect vast volumes of data or represent an authoritative identity. An abused key can result in:

- Unauthorized data decryption or retrieval of plaintext DEKs.
- Signing forged artifacts, transactions, or messages.
- Generating wrapped keys outside permitted tenants or purposes.
- Abusing HMAC/MAC to forge message authentication codes.
- Modifying policies, creating grants, or expanding permissions for other principals.
- Disabling keys, swapping aliases, or scheduling deletion to disrupt services.
- Probing multiple operations to enumerate key IDs, test permissions, or locate access paths.
- Using a hijacked workload identity to perform API-valid yet business-anomalous operations.

Authorization policies stop many unauthorized requests before operations execute. Alerting catches behaviors that bypass authorization, control-plane changes, and anomalies within authorized principals' behavior. Both layers complement each other.

## 2. Defining "key abuse"

Key abuse is the use of a key or key-usage permissions outside approved purposes, scopes, conditions, or activity levels. It does not mean only that key material was exported.

| Abuse type | Example | Observable signals |
|---|---|---|
| Unauthorized access attempt | Principal attempts to decrypt out-of-scope key | Access denied, policy violation, unfamiliar principal |
| Credential compromise | Attacker uses stolen workload identity | Valid principal yet unusual source, device, region, or time |
| Excessive decrypt | Service decrypts far above baseline | Sudden jump in operation count, bytes, or DEKs |
| Signing abuse | Signing key signs outside release window or unknown artifact | Sign volume, caller, digest metadata, approval reference |
| Key export/extraction | Export request or action capable of exposing key | Export request, unwrap, key retrieval, HSM attribute change |
| Policy tampering | Altering key policies, grants, roles, or aliases | Control-plane change events |
| Destructive operation | Disabling, scheduling deletion, or destroying key | State transitions, deletion schedules, unusual actor |
| Cross-tenant use | Using another tenant's key/context | Encryption context mismatch, resource/context inconsistency |
| Reconnaissance | Listing keys, describing metadata, probing aliases | Metadata read bursts, repeated access denied, key enumeration patterns |
| Availability abuse | Flooding KMS calls to exhaust quotas | Throttling, latency, request rates, error bursts |

Not every anomaly is an attack. A backfill, rotation, disaster recovery, or new deployment can legitimately raise operations. Alerts require context and verification workflows rather than jumping straight to compromise conclusions.

## 3. Data sources to collect

A good alerting system combines multiple sources. KMS/HSM audits tell what operations were requested and executed; application data explains business intent; identity and deployment metadata help verify callers.

| Source | Events to collect | Purpose |
|---|---|---|
| KMS audit/control plane | Encrypt, Decrypt, Sign, GenerateDataKey, Wrap/Unwrap, key state, policies, grants, rotation, deletion | Primary source for key operations and administrative changes |
| HSM audit | Login, session, mechanism, key objects, sign/decrypt, backup/restore, tamper/status | Verify operations inside hardware security boundary |
| IAM/identity provider | Role assumptions, token issue/revoke, service identities, MFA, failed authentication | Link operations to principals and credential lifecycles |
| Application audit | Business purpose, tenant, record class, approval, request ID | Distinguish legitimate business ops from abuse of valid permissions |
| Network/security telemetry | Source IP, VPC/subnet, private endpoint, proxy, egress, device/workload location | Detect unusual callers and out-of-boundary access |
| Deployment/CI/CD | Releases, rollouts, job identities, maintenance windows, config/policy changes | Reduce false positives and catch unapproved changes |
| Certificate/PKI | Certificate issuance, renewal, revocation, signing profiles | Track private keys and trust changes |
| Data platform | Tenants, data volume, access patterns, object/record counts | Detect decrypt/sign deviating from business activity |

Collect data following least-necessary principles. Never send plaintext, raw keys, passwords, PINs, bearer tokens, or full payloads into the SIEM merely to improve searchability.

## 4. Normalizing audit events

Sources typically use different field names and schemas. Before writing detection rules, normalize events into a common schema so KMS, HSM, IAM, and application events can be compared.

Recommended fields:

| Field | Meaning | Notes |
|---|---|---|
| `event_time` | Operation occurrence timestamp | Keep original timestamp and timezone; synchronize clocks |
| `ingest_time` | Timestamp system received event | Used to measure ingest latency |
| `actor_id` | Authenticated principal/workload | Use stable ID, not display name alone |
| `actor_type` | User, role, workload, service principal | Supports grouping detections |
| `source` | KMS, HSM, IAM, application, control plane | Preserve event origin |
| `action` | Normalized operation | E.g., `DECRYPT`, `SIGN`, `PUT_KEY_POLICY` |
| `key_id` | Immutable key identifier | Never rely on alias alone |
| `key_version` | Version/material version if available | Distinguish rotations and history |
| `key_purpose` | Encrypt, sign, MAC, wrap, CA | Enrich from trusted inventory |
| `result` | Success, denied, error, throttled | Avoid collapsing all errors into one type |
| `request_id` | Correlation ID from KMS/HSM | Aids looking up vendor logs |
| `source_ip` | Source address if available | Combine with private endpoint/network metadata |
| `region` | Region/partition | Used to detect out-of-region access |
| `workload_id` | Workload identity/deployment | Enrich from IAM or orchestrator |
| `environment` | Production, staging, development | Obtain from inventory/deployment authority |
| `tenant_ref` | Tenant reference if permitted | Pseudonymize when needed |
| `encryption_context_ref` | Normalized context or fingerprint | Exclude unnecessary secrets/PII |
| `approval_ref` | Change/incident/release approval | Used to verify privileged operations |
| `bytes_or_items` | Processed volume if provided by source | Avoid logging payloads; use count/size metadata |

Not every provider supplies all fields. When missing, retain `unknown`/null and feed into quality metrics; never guess principals, tenants, or key purposes. Store raw original events in a protected audit store, while detections evaluate normalized schemas with trusted enrichment.

## 5. End-to-end alerting architecture

A typical pipeline ingests audit events, normalizes, enriches, applies detection rules, and routes alerts to the right responders.

```mermaid
flowchart LR
    A[KMS / HSM audit] --> E[Event collector]
    B[IAM / workload identity] --> E
    C[Application / deployment audit] --> E
    D[Network / data telemetry] --> E
    E --> F[Normalize + validate]
    F --> G[Enrich inventory, owner, purpose, baseline]
    G --> H[Detection rules + anomaly models]
    H --> I{Risk and confidence}
    I -->|High| J[Page SOC / on-call]
    I -->|Medium| K[Create investigation alert]
    I -->|Low| L[Metric / dashboard / scheduled review]
    J --> M[Triage and containment]
    K --> M
    M --> N[Incident record + feedback]
```

Pipelines must preserve event identity and correlation IDs from source to alert. If collectors drop events, timestamps skew, or enrichment uses stale inventory, detections can miss attacks or trigger false positives. Monitor the alerting pipeline itself, not only cryptographic operations.

## 6. Signals to detect

No single rule catches all forms of key abuse. Build detections across multiple categories and combine related signals.

### 6.1. Anomalous operation frequency

- Sharp `Decrypt` surge compared to key/principal baseline.
- Workload calling `GenerateDataKey` in unusually high numbers.
- `Sign` spikes or occurrences outside release windows.
- A key receiving operations from multiple new workloads in a short window.
- Bytes/items processed far exceeding expected business volume.

### 6.2. Unfamiliar principal or caller origin

- New principal using a production key for the first time.
- User role or workload identity that rarely uses keys suddenly invoking sensitive operations.
- Source IP, network, region, or private endpoint deviating from baseline.
- Workload identity calling KMS from an unapproved namespace, cluster, or account.
- A new session/credential operating across multiple unrelated keys.

### 6.3. Operations deviating from key purpose

- Signing key used for decryption or an operation violating key type/purpose.
- CA key used outside certificate issuance workflows.
- KEK receiving direct `Encrypt`/`Decrypt` calls on large payloads instead of wrap/unwrap DEKs per design.
- Decrypt-only or verify-only key used to create new data.
- Appearance of `ExportKey`, `GetPrivateKey`, or equivalent sensitive operations.

### 6.4. Control-plane modifications

- Key policy edited outside change windows.
- New grant or role binding created for a principal absent from inventory.
- Alias repointed to another key outside rotation workflows.
- Key enabled/disabled or scheduled for deletion without approval.
- Key attributes such as extractable/sensitive/use flags altered unexpectedly.
- Logging/audit trails disabled, destination changed, or retention shortened.

### 6.5. Failures and permission probing

- Repeated `AccessDenied` across multiple keys or actions in a short span.
- Principal probing multiple aliases/key IDs sequentially.
- Workload calling actions outside its allowlist.
- Failed logins/token issuance followed by anomalous successful operations.
- Throttling or errors rising alongside heavy request bursts.

### 6.6. Tenant or context mismatches

- `tenant_ref` in request mismatches the key's owner.
- Encryption context missing required fields or changing abruptly.
- Workload using contexts of multiple tenants outside assigned scope.
- Wrapped DEKs unwrapped by a service outside the data domain.

## 7. Classifying detections by severity

Severity should reflect potential impact, signal confidence, and urgency of response. Do not assign severity solely by operation name.

| Level | Example | Recommended handling |
|---|---|---|
| Critical | Private key export, broad policy expansion, unapproved key deletion, heavy decryption from compromised-looking principal | Page SOC/on-call immediately; initiate incident response and containment per playbook |
| High | Anomalous decrypt/sign on sensitive key; new production principal; unfamiliar grant; cross-tenant context | Urgent investigation, verify owner/approval, consider revoking session/grant |
| Medium | Access denied burst, moderate volume increase, off-hours operation possibly from valid job | Create investigation alert, cross-check deployments/maintenance and baselines |
| Low/Informational | Approved routine changes, successful rotations, baseline events | Dashboards, audit reviews, or notice to change owner |

Each organization must define severity based on data classification, key purpose, blast radius, ingestion latency, and response capability. For instance, a `Decrypt` burst on a healthcare data key may require higher severity than the same spike on a test key.

## 8. Establishing baselines per key and principal

Baselines describe normal activity by key, principal, action, environment, and time. An account-wide baseline is normally too coarse: batch services and interactive services exhibit very different rhythms.

Dimensions to track:

- Operation counts per 5 minutes / 1 hour / 1 day.
- Bytes, records, or data keys processed where reliable metadata exists.
- Counts of new principals, source IPs, regions, and workloads.
- Success/denied/error/throttled ratios.
- Active hours aligned with service, batch, and release schedules.
- Operation distribution by key purpose and tenant.
- Counts of policy/grant/alias changes and approvers.
- Latency and quota utilization.

Baselines should be built from verified normal operational windows, excluding incidents and test noise. When batch schedules or workloads change, update baselines through an audited change process; never auto-learn all new changes as legitimate, as attackers can poison baselines.

## 9. Threshold rules vs. anomaly detection

Combine deterministic rules with anomaly detection. Deterministic rules are easy to explain and suit unambiguously dangerous events; anomaly models catch shifts hard to express as static thresholds.

Deterministic rule examples:

- Alert immediately when `ScheduleDeletion` or `PutKeyPolicy` occurs outside approved change windows.
- Alert when a non-allowlisted principal executes `Decrypt` or `Sign` on a production key.
- Alert on `ExportKey` requests against keys marked non-exportable by policy.
- Alert when a workload accesses another tenant's key.
- Alert when audit logging is disabled or event delivery stops.

Anomaly examples:

- `Decrypt` count far above the same hour/day median in the baseline.
- Distinct key count accessed by a principal jumps sharply.
- Operation rate diverges from normal batch cycles.
- Principal uses a key from a never-before-seen region or network segment.
- `AccessDenied` rate climbs sharply and then flips to `Success`.

Never apply one universal threshold like "100 decrypts/hour" across all keys. Thresholds must reflect baseline, sensitivity, throughput, tenant size, batch schedules, and alert capacity. Numbers in example rules only illustrate rule structure; tune them using operational data.

## 10. Correlation: combining multiple signals

An isolated signal may be inconclusive. Correlation boosts confidence by joining events sharing principal, key, session, request ID, or time window.

Suspicious sequence example:

1. A workload identity obtains a token from a never-seen source IP.
2. Principal attempts `DescribeKey` across multiple keys.
3. Multiple `Decrypt` requests are denied.
4. A `Decrypt` request succeeds on a production key.
5. Processed bytes/DEKs surge rapidly.

Individual events might each have benign explanations; together, the sequence signals probable compromise. Another sequence is editing a key policy, creating a new grant, and then using that grant to decrypt or sign. Detections must preserve links between the actor altering permissions and the actor subsequently using the key.

Correlation must handle delayed events, duplicates, and clock skew. Use event time for behavioral analysis, ingest time for latency measurement, and deduplicate by event ID/request ID where supported by sources.

## 11. Example rule configuration

The YAML below expresses conceptual detection logic, not a specific SIEM schema:

```yaml
rules:
  - id: key-policy-change-outside-window
    severity: critical
    match:
      action: PUT_KEY_POLICY
      environment: production
    condition:
      approved_change_ref: missing
    response:
      - page_security_oncall
      - preserve_control_plane_audit

  - id: unexpected-decrypt-principal
    severity: high
    match:
      action: DECRYPT
      environment: production
    condition:
      actor_id_not_in_key_allowlist: true
    response:
      - alert_key_owner
      - correlate_identity_events

  - id: decrypt-volume-anomaly
    severity: high
    match:
      action: DECRYPT
      group_by: [key_id, actor_id]
      window: 10m
    condition:
      count_above_dynamic_baseline: true
      or_bytes_above_dynamic_baseline: true
    response:
      - create_security_investigation

  - id: key-deletion-without-approval
    severity: critical
    match:
      action: SCHEDULE_DELETION
    condition:
      approval_ref: missing
    response:
      - page_security_oncall
      - notify_key_custodian
```

Detection engines must understand semantics of `missing`, null, and un-ingested fields. Never treat an approval field missing due to pipeline lag as proof of missing approval; raise a data-quality alert while escalating investigation.

## 12. Example pseudo-SQL SIEM queries

The query below illustrates finding principals with anomalous decryption spikes over a 10-minute window. Syntax is pseudo-SQL and must be adapted to your SIEM's SPL/KQL/SQL dialect.

```sql
SELECT
    key_id,
    actor_id,
    COUNT(*) AS decrypt_count,
    COUNT(DISTINCT source_ip) AS source_count
FROM normalized_key_events
WHERE action = 'DECRYPT'
  AND result = 'SUCCESS'
  AND event_time >= CURRENT_TIMESTAMP - INTERVAL '10' MINUTE
GROUP BY key_id, actor_id
HAVING COUNT(*) > baseline_decrypt_count(key_id, actor_id, '10m') * 5
   OR COUNT(DISTINCT source_ip) > 3;
```

Multiplier `5` and source count `3` are purely illustrative, not production thresholds. `baseline_decrypt_count` is also a placeholder function; production systems must store baselines by hour, day of week, environment, and workload schedules. Avoid alerting solely on `COUNT(*)` when valid retries can generate multiple events.

Another query finds policy or grant modifications outside change windows:

```sql
SELECT event_time, actor_id, action, key_id, request_id
FROM normalized_key_events
WHERE action IN ('PUT_KEY_POLICY', 'CREATE_GRANT', 'UPDATE_GRANT')
  AND environment = 'production'
  AND approved_change_ref IS NULL;
```

If approval metadata arrives from another system, join via verified change ID and handle delayed events. Never ignore an event simply because approval has not landed yet; hold in a pending-correlation state for a bounded window and escalate severity if unverified.

## 13. Alerting on policies, grants, and key state changes

Control-plane changes carry high impact because they alter who can use a key in the future.

Alert when:

- A key policy adds new principals or widens wildcard resources/actions.
- A new grant confers `Decrypt`, `Sign`, `UnwrapKey`, or sensitive operations.
- A principal grants permissions to itself or alters policy to open access paths.
- An alias repoints to another key outside a rotation plan.
- A key toggles enabled/disabled outside change windows.
- A key is scheduled for deletion or its deletion window is shortened/changed.
- Key attributes shift toward exportable or expanded usage.
- Audit trails, retention, or event destinations are altered/disabled.

Alerts should contain sanitized diffs: added/removed principals, changed actions, resource scope, policy version, and approval reference. Never expose credentials or secrets from policy documents inside notifications.

## 14. Alerting on signing keys

Signing keys can produce artifacts or transactions trusted by consumers. An abused signing key can cause damage even if the private key was never exported.

Detections should monitor:

- Signature counts by release pipeline, repository, project, or tenant.
- Principal and workload identity calling `Sign`.
- Artifact type, digest reference, or controlled approval reference.
- Signing timing relative to release schedules.
- Key version/certificate serial used.
- Denied signing requests or use of out-of-profile algorithms/parameters.
- Key used from an unapproved region/runner.

Artifact contents need not be stored in the SIEM. Use classified artifact IDs, digest references, or build provenance. For transaction signing, correlate with transaction IDs and approval systems.

## 15. Alerting on decryption and envelope encryption

With envelope encryption, KMS audits show `Decrypt`/`UnwrapKey` on the KEK, yet may not reveal the end record or tenant if context was omitted or not logged.

To detect abuse:

- Require applications to pass encryption context with purpose/resource/tenant per schema.
- Record wrapped DEK references and key ID/version in application audits without logging plaintext DEKs.
- Compare `Decrypt`/`UnwrapKey` counts against records read or approved jobs.
- Detect a workload unwrapping DEKs across many out-of-scope tenants.
- Track decryptions against retired key versions or outside decrypt-only windows.
- Detect KMS operations lacking matching request IDs in application audits.
- Correlate KMS request IDs with application request IDs where supported by SDK/API metadata.

Not every KMS logs full encryption context into audit events; fingerprints or application-side references may be needed. If context contains PII, pseudonymize or log only essential fields.

## 16. Alerting on HSMs

HSMs can emit dedicated audit events for logins, sessions, mechanisms, and key objects. Events to watch:

- Repeated login failures, PIN lockouts, or logins from new hosts/sessions.
- Sign/decrypt operations outside workload or application allowlists.
- Key object attribute changes such as sensitive, extractable, or usage flags.
- Key import/export, backup/restore, or cloning outside approved ceremonies.
- Changes to HSM partitions, security domains, quorum, or roles.
- Tamper alarms, device resets, firmware updates, or audit logging interruptions.
- Unusual session counts, operation rates, or latency.

Event names and granularity depend on vendor/firmware. Normalize events while keeping raw vendor codes for investigation. Do not assume an HSM always detects an application abusing an otherwise authorized operation; correlate identity and business context outside the device.

## 17. Alert delivery and preventing alert fatigue

Alerts without recipients, without owners, or firing excessively lose value. Every rule must define owner, severity, channel, SLA, runbook, and closure criteria.

| Component | Design approach |
|---|---|
| Routing | Route by key owner, service owner, severity, and environment |
| Deduplication | Aggregate events with same key/principal/rule inside a time window |
| Suppression | Suppress only with valid change/maintenance reference and expiry |
| Escalation | Escalate if unacknowledged within SLA or extra compromise signals appear |
| Enrichment | Attach key purpose, owner, data class, workload, change reference, and runbook link |
| Notification | Pager for critical/high; tickets/chat/dashboards for lower tiers per policy |
| Closure | Record disposition: true positive, benign change, false positive, or data-quality issue |

Never suppress all operations during a maintenance window. Scope suppressions by principal, key, action, and time; keep alerting on out-of-scope behaviors or destructive key states.

## 18. False positives and rule tuning

False positives frequently stem from rotations, backfills, batch jobs, disaster recovery, releases, scale-outs, or network changes. Enrich detections with operational schedules and change management.

Tuning workflow:

1. Collect sample events and establish normal baselines.
2. Assign owners and purposes to keys/principals.
3. Cross-check change/release/batch schedules.
4. Split rules by key class and workload type.
5. Use dynamic thresholds or multi-signal rules instead of static cutoffs.
6. Apply time-bounded, narrowly scoped suppressions for approved work.
7. Track false-positive rates and missed detections from exercises.
8. Review rules after every key policy, architecture, or KMS provider change.

Never downgrade severity solely to cut alert counts. If a rule generates excessive false positives, improve enrichment or conditions; keep critical alerts for high-impact events like unapproved key deletion.

## 19. Alert triage

Alert recipients need sufficient context to verify quickly without manually searching across disparate systems.

First questions:

- What data or identity does this key protect? What are its owner and data class?
- Who is the actual principal? When was the workload/session/token issued?
- Which operation, on which key ID/version, succeeded or denied?
- Which source IP, region, network, and deployment sent the request?
- Is there a related release, batch, rotation, backup, recovery, or change approval?
- Is this a normal pattern for that principal/key in the same time window?
- Were there prior policy/grant/alias changes?
- Are similar operations happening on other keys/tenants?
- Is there evidence raw key material was exported or plaintext was accessed?

Never dismiss an alert as a false positive solely because the principal is valid. Valid credentials can be stolen; verify sessions, origins, workload integrity, and business requests.

## 20. Containment runbook for suspected key abuse

Containment must balance stopping attackers against preserving decryption/recovery capability. Never auto-disable every key upon an unverified anomaly.

1. **Preserve evidence:** retain KMS/HSM/IAM audits, request IDs, policy versions, identity events, and application correlations in protected storage.
2. **Validate scope:** identify affected keys, principals, operations, tenants, timeframes, and data classes.
3. **Contain identity:** revoke sessions/tokens, disable workload identities, or revoke grants once compromise evidence exists.
4. **Block operations:** tighten policies or add explicit denies for suspicious operations per incident plan; verify propagation.
5. **Protect key state:** consider disabling the key if ongoing abuse risk exists and impact to decrypt/verify/backups has been assessed.
6. **Rotate/recover:** create new keys, replace certificates/credentials, or rewrap/re-encrypt data depending on key type and compromise level.
7. **Check downstream:** inspect potentially accessed plaintext, artifacts, signatures, wrapped DEKs, backups, and consumers.
8. **Hunt:** search for the same principal/session/source across other keys and related operations.
9. **Restore safely:** restore access only under reviewed policies, verified key versions, and clean workloads.
10. **Document:** record timeline, impact, decisions, owners, true/false-positive disposition, and corrective actions.

If raw key material leaked, revoking usage rights in the KMS does not revoke copies the attacker already holds. Handle as a key compromise, rotate/revoke, and evaluate re-encryption or certificate trust. If only a workload was breached while the key remained non-exportable, you must still revoke identity/operation permissions because the attacker can continue invoking the key.

## 21. Automated response: when to use and avoid

Some actions can be automated more safely—such as filing tickets, enriching owners, revoking short-lived sessions per policy, or pausing identified jobs. Destructive actions like disabling keys, scheduling deletion, or mass-rotating keys can cause outages or data decryption loss.

| Action | Suggested automation level | Conditions |
|---|---|---|
| Create alert/ticket and enrich | Automated | Does not alter permissions/key state |
| Collect audit evidence | Automated | Storage protects integrity/access |
| Revoke short-lived session | Can be automated | Verified identity, approved playbook, clear rollback |
| Pause CI job or release | Can be automated | Correlated with pipeline ID and policy |
| Add temporary explicit deny | Cautious | Narrow scope, expiry, dual control or approval per severity |
| Disable key | Usually needs incident authority | Impact to decrypt/verify and recovery assessed |
| Schedule deletion/destroy | Never auto-trigger from single anomaly | Approval, dual control, retention/recovery review |
| Rotate/re-encrypt data | Per runbook | Confirmed key compromise and consumer impact |

Never let an anomaly model autonomously delete keys or rotate all keys solely from a score. Automation requires idempotency, auditing, timeouts, expirations, and circuit breakers when detection data is incomplete.

## 22. Java example: safe audit event for key operations

Applications can emit business audit events adding context unknown to the KMS. Events carry only permitted metadata, never key material or plaintext.

```java
import java.time.Instant;

public record KeyOperationEvent(
    Instant eventTime,
    String actorId,
    String workloadId,
    String action,
    String keyId,
    String keyVersion,
    String purpose,
    String tenantRef,
    String requestId,
    String result,
    String approvalRef
) {}
```

Example creating an event after an operation:

```java
KeyOperationEvent event = new KeyOperationEvent(
    Instant.now(),
    authenticatedPrincipalId,
    "orders-api-prod",
    "DECRYPT",
    "orders-data-kek",
    "v7",
    "order-record-encryption",
    pseudonymousTenantRef,
    requestId,
    "SUCCESS",
    null
);

auditPublisher.publish(event);
```

Variables must come from verified sources. Never take `actorId`, `tenantRef`, `keyId`, or `approvalRef` straight from unvalidated request bodies. `auditPublisher` must ship to a pipeline with authentication, retries, integrity, and monitoring; if auditing is mandatory for sensitive operations, define behavior when the audit sink is unavailable before deployment.

`Instant.now()` reads the local process clock; distributed systems need clock synchronization and should prefer timestamps from KMS/HSM audits for operation timing. Preserve both source event IDs and request IDs for correlation.

## 23. Java example: sliding-window volume spike detection

The following illustrates counting successful operations per key and principal in a time window. Production detection usually runs inside a stream processor/SIEM; never hold full state inside a single JVM instance when running multiple replicas.

This example uses Java records (Java 16 or newer) and standard collections.

```java
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.HashMap;
import java.util.Map;

record CounterKey(String keyId, String actorId) {}

final class DecryptWindowCounter {
    private final Duration window;
    private final Map<CounterKey, Deque<Instant>> events = new HashMap<>();

    DecryptWindowCounter(Duration window) {
        this.window = window;
    }

    synchronized int record(
            String keyId, String actorId, Instant eventTime) {
        CounterKey key = new CounterKey(keyId, actorId);
        Deque<Instant> timestamps = events.computeIfAbsent(
            key, ignored -> new ArrayDeque<>()
        );

        Instant cutoff = eventTime.minus(window);
        while (!timestamps.isEmpty()
                && timestamps.peekFirst().isBefore(cutoff)) {
            timestamps.removeFirst();
        }
        timestamps.addLast(eventTime);
        return timestamps.size();
    }
}
```

This is an educational example. It assumes events arrive in chronological order; production must handle out-of-order events, duplicates, event time vs. ingest time, state eviction, memory bounds, partitioning, and clock skew. Count success/denied/error separately; never mix results into one metric.

Never hardcode a static threshold inside this class. Detection services should look up thresholds/baselines by key class, principal, time-of-day, environment, and business schedules. When breached, emit an evidence-backed signal rather than auto-disabling keys.

## 24. Metrics to measure alerting effectiveness

Alerting must be measured as an operational system:

| Metric | Meaning | Usage |
|---|---|---|
| Event ingestion delay | Latency from event time to ingest | Detect slow pipelines or lost events |
| Event coverage | Share of operations/keys with audit events | Spot un-audited sources or missing permissions |
| Detection latency | Time from event to alert | Evaluate detection timeliness |
| Mean time to acknowledge (MTTA) | Time until responder acknowledges alert | Measure on-call responsiveness and routing |
| Mean time to contain (MTTC) | Time to containment | Measure runbook/authority effectiveness |
| True-positive rate | Confirmed true alerts over verified alerts | Evaluate rule quality |
| False-positive rate | False alerts over verified alerts | Guide tuning/enrichment |
| Missed detection | Exercise/incident activity failing to alert | Find detection gaps |
| Alert volume per owner | Alerts per key/service owner | Detect alert fatigue |
| Audit completeness | Share of events with full actor/action/key/result | Control evidence quality |

Do not optimize solely to cut false positives; that can raise missed detections. Evaluate by use case and impact, and run purple-team/tabletop exercises to validate rules.

## 25. Detection testing and exercises

Detection rules must be tested against both simulated attacks and valid behaviors.

- **Positive tests:** decrypt bursts, new principals, policy tampering, anomalous grants, unapproved key deletions, cross-tenant contexts.
- **Negative tests:** approved batch jobs, rotations, backups/restores, release signing, disaster recovery, and normal retries.
- **Correlation tests:** identity anomaly + denied burst + successful decrypt; policy change + grant + sign.
- **Pipeline tests:** duplicate events, delayed events, missing fields, malformed events, collector outages, and clock skew.
- **Response tests:** alert routing, escalation, runbook links, session revocation, key owner notification, and evidence preservation.
- **Recovery tests:** verify keys were not inadvertently disabled/deleted; restores and historical decryption still work.

Use only test keys and synthetic data in exercises. Never run destructive actions against real production keys to prove alerting works. When testing production pipelines, use isolated test principals/keys with explicit scope and approval.

## 26. Real-world scenario: breached workload and anomalous decryption

An Orders service holds `Decrypt` permission on a KEK used to unwrap DEKs for transaction data. An attacker exploits an SSRF bug to query the metadata endpoint and steals `orders-api`'s workload identity to call the KMS. Because the principal is valid and policy permits `Decrypt`, the KMS allows the requests.

The alerting system spots three signals: a new source network, successful `Decrypt` volume exceeding the workload's baseline, and a sharp rise in distinct tenant contexts. The correlation engine links the calls to a session just issued from an anomalous origin. A High alert fires to SOC and the Orders owner with key ID/version, operation IDs, workload identity, time window, and runbook.

Responders preserve audits, revoke the session/workload credential, narrow decrypt permissions during investigation, and identify accessed DEKs/tenants. They do not immediately delete the KEK because historical data depends on it; after scoping the compromise, the team rotates the workload identity, evaluates exposed DEKs/ciphertexts, and deploys new keys/policies. Negative and positive tests are added to catch new source networks and unusual tenant fan-outs.

This scenario shows that valid authorization never replaces behavioral monitoring. Alerts must catch a principal invoking legitimate APIs in the wrong context or volume.

## 27. Common mistakes when building key abuse alerts

- **Alerting only on AccessDenied:** misses attackers using stolen valid credentials with successful operations.
- **Monitoring only account-wide volume:** fails to notice per-key/principal baseline deviations.
- **Lacking key owner/purpose inventory:** alerts cannot tell which operations are anomalous.
- **Not correlating IAM and application events:** lacks session, tenant, and business request context.
- **Static threshold across all keys:** causes false positives or misses workloads with differing baselines.
- **Trusting every event bearing an approval:** approvals may be mis-scoped or compromised.
- **Not detecting control-plane changes:** attackers expand permissions before using keys.
- **Not monitoring the audit pipeline:** events drop while dashboards appear calm.
- **Auto-disabling keys from a single anomaly:** can cause outages or loss of decryption.
- **Alerts without owners/runbooks:** nobody knows how to respond.
- **Overly broad suppressions:** maintenance windows hide out-of-scope abuse.
- **Putting secrets in alerts:** notifications replicate key material into email/chat/tickets.
- **Not handling delayed/duplicate events:** causes miscounts and broken correlation.
- **Skipping exercises:** rules exist on paper while routing and containment remain unverified.

## 28. Key abuse alerting implementation checklist

- [ ] KMS/HSM auditing enabled for critical operations and control-plane events.
- [ ] IAM, workload identity, application, deployment, and network events correlated.
- [ ] Event schema includes actor, action, key ID/version, result, timestamp, and request ID.
- [ ] Inventory tracks owner, purpose, environment, data class, and principal allowlists.
- [ ] Detections monitor decrypt/sign/wrap/unwrap/generate volumes and out-of-purpose operations.
- [ ] Detections monitor new principals/sources/regions/workloads and cross-tenant contexts.
- [ ] Changes to policies, grants, aliases, key state, attributes, and audit configs trigger alerts.
- [ ] Separate baselines maintained by key, principal, action, environment, and workload schedules.
- [ ] Rule thresholds tuned with real data and approved by owners.
- [ ] Correlation handles delayed events, duplicates, clock skew, and missing fields.
- [ ] Severity, routing, deduplication, suppression, and escalation defined.
- [ ] Alerts include adequate metadata and runbooks without exposing secrets/plaintext/key material.
- [ ] Runbooks cover preserving evidence, validating scope, containing identity, blocking operations, and recovery.
- [ ] Automation never disables/deletes keys from a single anomaly without clear policy.
- [ ] Event ingestion, coverage, detection latency, MTTA/MTTC, and false positives measured.
- [ ] Positive/negative/correlation/pipeline/response tests executed.
- [ ] Tabletop or purple-team exercises verify detection and containment.
- [ ] Alert dispositions and feedback improve rules without poisoning baselines automatically.

## 29. Self-check questions

1. How does key abuse differ from raw key material export?
2. Why can a successful KMS operation still represent abuse?
3. Which event sources should be combined to detect key abuse?
4. Which fields belong in a normalized key event?
5. Which patterns may signal anomalous decryption or signing?
6. Why must control-plane changes such as key policies, grants, and aliases trigger alerts?
7. Along which dimensions should baselines be segmented?
8. When should deterministic rules be used versus anomaly detection?
9. Why should one common threshold not apply to all keys?
10. How does correlating identity anomalies, denied bursts, and successful decrypts help?
11. How do you detect cross-tenant misuse in envelope encryption?
12. Which HSM events may indicate altered key objects or security boundaries?
13. Which factors should determine alert severity?
14. How do deduplication and suppression differ?
15. Upon receiving a High alert, what must be verified before containment?
16. Why should keys not be auto-disabled solely from a single anomaly score?
17. Once a private key has been exported, does revoking KMS permissions resolve it?
18. Which metrics reflect alerting and audit pipeline quality?
19. How do you test detections without impacting production keys?
20. What metadata should a useful alert carry, and what data must it avoid?

Alerting on key abuse must catch both denied requests and successful operations that deviate from approved purpose, principal, context, or baseline. When audit events are normalized, enriched from trusted inventory, evaluated with rules and baselines, routed with clear owners/runbooks, and backed by rehearsed containment, organizations can detect key abuse early while preserving decryption, verification, and service recovery capabilities.
