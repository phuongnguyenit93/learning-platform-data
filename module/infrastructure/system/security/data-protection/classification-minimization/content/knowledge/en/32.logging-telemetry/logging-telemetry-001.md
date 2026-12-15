# Security event logging — Recording security events with sufficient evidence while minimizing data

## 1. What is security event logging?

**Security event logging** is the structured recording of events related to **authentication, authorization, data access, security configuration changes, data transfer controls, and incident response**, in order to support anomaly detection, investigation, accountability tracing, and proving that controls were enforced.

Unlike debug logs meant for software development, a **security event** must describe *who or which workload*, *performed what action*, *on which resource*, *under which policy*, *with what outcome*, *at what time*, and *in what observable context*. Not every application behavior is a security event; and you certainly should not capture raw HTTP requests/responses “just in case”.

Within the `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION` module, security logging must align with:

- **Inventory and classification:** which data is sensitive, who is the data owner, and what might an event disclose?
- **Minimization:** log only the metadata needed for security/operational purposes, not raw records.
- **Purpose/recipient limitation:** the event proves whether a data sharing or export operation stayed within scope.
- **Masking/redaction:** strip secrets and unnecessary data right at the point of event generation.
- **Retention/deletion:** logs and their indexes/backups have their own retention periods, access permissions, and lawful disposition methods.
- **Copy protection:** SIEM, dashboards, alert tickets, traces, and archives must not become a second PII repository.
- **Security and integrity:** prevent unauthorized modification/deletion, restrict access, and verify timestamps/sources.

### 1.1. A focused example

A support employee attempts to download a report containing 80,000 customer records to an unapproved cloud account. A useful event is:

~~~json
{
  "event_type": "data.export.policy_decision",
  "event_version": 1,
  "occurred_at": "2026-11-30T08:15:00Z",
  "actor_ref": "employee-opaque-42",
  "tenant_ref": "tenant-opaque-A",
  "action": "orders.export_bulk",
  "resource_type": "customer_records",
  "resource_scope_ref": "approved-scope-opaque-19",
  "data_classification": "restricted",
  "data_categories": ["customer_contact"],
  "requested_subject_count": 80000,
  "destination_ref": "unapproved-cloud-account",
  "policy_id": "DLP-BULK-EXPORT-01",
  "policy_version": "v3",
  "decision": "deny",
  "enforcement_stage": "before_export_generation",
  "correlation_id": "corr-opaque-123"
}
~~~

This event **does not contain names, emails, phone numbers, addresses, or CSV data**; yet it is sufficient to explain why the system blocked the request. `requested_subject_count` is the requested/estimated count, **not the number transmitted**. If the system only blocked after the file was created or partially sent, it must accurately record `enforcement_stage` and actual exposure, rather than claiming “no data left the system”.

### 1.2. Learning objectives

After this lesson, learners will be able to:

1. Distinguish between security event, access log, audit log, trace, metric, application log, and evidence.
2. Select **events to record** based on the threat model, data, sensitivity level, obligations, and purpose.
3. Build a **versioned JSON/YAML schema** with clear actor/resource/action/outcome/policy/correlation fields.
4. Log authn/authz, cross-tenant access, DLP, export, masking, retention, hard delete, KMS, and backup events.
5. Avoid logging credentials, bearer tokens, session IDs, raw request bodies, PII, and key material.
6. Design a controlled pipeline from application to collector/SIEM with integrity, availability, and a failure policy.
7. Distinguish between **requested**, **denied**, **executed**, **sent**, and **verified** in event outcomes.
8. Apply access control, encryption, retention, and properly scoped deletion/hold handling for logs and copies.
9. Apply structured logging in Spring Boot/Java, avoiding log injection, MDC bugs, and PII in exceptions.
10. Test event completeness, tamper detection, correlation, false positives, and leak paths into alerts/traces.

## 2. How do security events differ from application logs, metrics, traces, and audits?

| Telemetry type | Primary purpose | Example | Protection note |
|---|---|---|---|
| **Security event** | Record actions/states related to security controls | `authorization.denied` | Actor/resource/policy/outcome must be trustworthy |
| **Audit event** | Evidence of accountable changes/actions | `classification.label_changed` | Integrity, retention, non-repudiation within design scope |
| **Application log** | Diagnose service behavior/errors | `payment-worker retry` | Do not dump requests/entities |
| **Access log** | Observe access/protocol traffic | HTTP route, status, client info | URL/query/cookie/IP may be sensitive |
| **Trace/span** | Follow a request across multiple services | `trace_id`, span durations | Attributes, baggage, exceptions may carry PII |
| **Metric** | Aggregate counts, rates, latencies | Count of `deny`/5 minutes | Labels/cardinality may leak identity |
| **Business event** | Notify of business state changes | `order.completed` | Not intended by itself as security evidence |
| **Incident evidence** | Preserve evidence for a specific case | Object ref to protected artifact | Separate store, restricted access and lifecycle |

A single action can emit different **business events** and **security events**. For example, when a user updates their profile: the business event updates downstream consumers, while the security event only needs to know the actor, resource reference, action, policy, and outcome; there is no need to copy the entire new profile.

### 2.1. Do not turn `logger.info(entity)` into an audit

~~~java
// Should not be used for sensitive data:
log.info("Customer updated: {}", customerEntity);
~~~

An entity's `toString()` may contain email, phone, address, access tokens, or fields added later. In particular, ORM lazy relationships or exception messages can pull in unintended data.

### 2.2. More logging does not mean more security

Overly broad logging increases noise, cost, and PII copies while reducing the ability to detect real incidents. The design must answer: **which security/investigation decision does this event serve, which fields are needed, who may view it, and how long should it be retained?**

## 3. Threat model for security event logging

### 3.1. What needs to be detected

- Unusual failed logins, repeated login attempts, disabled MFA.
- Access to resources outside the tenant/assignment or with insufficient permissions.
- Sudden grants of additional roles, grants, service credentials, or policy exceptions.
- Export of sensitive data outside approved purpose/recipient or volume limits.
- DLP blocking uploads, exports, copies, or accidental public link sharing.
- Changes to classification labels, retention, hold, or masking policies.
- Unauthorized hard delete operations, failed cleanup jobs, backup restores bypassing the deletion gate.
- Abnormal KMS decrypts, creation of new grants, key policy changes, or disabled keys.
- Changes to logging, collector, or retention configurations, or cessation of event emission.
- Signs that the event pipeline was bypassed: sequence gaps, missing heartbeats, clock drift, or collector outage.

### 3.2. What must be protected in logs

| Risk | Example | Control |
|---|---|---|
| PII leakage | JSON body containing full customer record | Event schema allowlist, do not log body |
| Secret leakage | `Authorization: Bearer ...` | Do not log sensitive headers, structured masking at source |
| Log forging/injection | User input containing newlines/fake log lines | Encode structured fields, avoid string concatenation |
| Tampering | Insider alters/deletes `role.granted` events | Write separation, controlled append-only/immutable tier |
| Missing logs | Worker crash or collector down | Durable buffer, failure handling, coverage health |
| Cross-tenant disclosure | Analyst views events of another tenant | SIEM RBAC/ABAC, tenant filtering |
| Re-identification | Name hidden, but IP, device, stable ID, and time kept | Classification and purpose review for events |
| Retention drift | Logs kept indefinitely “for investigation” | Retention registry, hold exceptions, disposition |
| Alert exfiltration | SIEM sends raw matching PII via ticket/chat | Minimal alert fields + protected evidence pointer |
| Replay/duplication | Collector retry writes duplicate events | Event ID and dedup semantics |
| Event silence | Audit config disabled after privilege change | Change event, independent health monitoring |

### 3.3. Three properties that must be distinguished

- **Confidentiality:** who can read the event and the data inside it?
- **Integrity/authenticity:** can the content/source/timestamp be forged or altered?
- **Availability/continuity:** are required events received and retained when failures occur?

Log encryption **does not automatically prevent deletion/modification**. Append-only storage **does not automatically guarantee confidentiality**. A dashboard with complete events that lacks reliable time synchronization or actor provenance can still lead to wrong conclusions.

## 4. Inventory and event taxonomy for data protection systems

Before implementation, list **control points**, event types, and owners. Avoid observing only the load balancer while critical decisions occur in the data/export service.

| Event group | Actions to consider | Do not log raw |
|---|---|---|
| **Authentication** | Login success/failure, MFA, token issuance/revocation metadata | Passwords, OTPs, bearer tokens |
| **Authorization** | Access denied, role/grant change, high-risk allow | Full request/resource payload |
| **Session security** | Session revoked, step-up challenge outcome | Full session cookie/session ID |
| **Data access** | Sensitive record accessed, bulk query, unusual cross-scope attempt | Customer fields, SQL literal parameters |
| **Classification** | Label created/changed/overridden, data owner approval | Raw classified document |
| **Data minimization** | Export contract approved/rejected, forbidden field blocked | CSV/JSON output file |
| **DLP** | Upload/share/export policy decision, enforcement result | Matched email/phone/secret values |
| **Retention** | Policy changed, retention exception/hold created/released | Full legal case material |
| **Deletion** | Case authorized, source deleted, downstream pending/verified | Deleted row, file body |
| **Backup/restore** | Snapshot generated, restore approved, gate verified | Backup content/decrypt keys |
| **KMS/secrets** | Key grants/decrypt decisions, key rotation/disable | DEK/KEK/private key |
| **Infrastructure security** | Audit config change, firewall/policy update, SIEM failures | Cloud credentials |
| **Incident** | Alert triaged, containment action, evidence ref | Full evidence body in ticket |

### 4.1. Risk-based priority

It is not always necessary to store every successful record-level read if the system has very high traffic; policies can be chosen based on **label, purpose, role, data scope, and threat model**. However, for critical operations such as Restricted exports, admin grants, data deletion, and key disablement, ensure required events **are not arbitrarily lost to sampling**.

### 4.2. Event taxonomy must have stable semantics

Examples include `authn.login.failed`, `authz.data_access.denied`, `data.export.completed`, `policy.retention.changed`. Avoid a generic `security_action` event with free-text messages that cannot be parsed or tested. If renaming or changing semantics, increment `event_version` and provide migration for SIEM rules.

## 5. Designing a minimal security event schema

An event must describe **identity, action, resource, policy, outcome, and context** without containing unnecessary business data.

~~~json
{
  "schema_version": "1.0",
  "event_id": "evt-opaque-2026-0101",
  "event_type": "authz.data_access.denied",
  "occurred_at": "2026-11-30T08:15:00Z",
  "observed_at": "2026-11-30T08:15:01Z",
  "producer": {
    "service": "orders-api",
    "environment": "production",
    "instance_ref": "instance-opaque-12"
  },
  "actor": {
    "actor_ref": "principal-opaque-42",
    "actor_type": "human",
    "authentication_context": "mfa_verified"
  },
  "tenant_ref": "tenant-opaque-A",
  "action": "orders.read",
  "resource": {
    "resource_type": "order",
    "resource_ref": "order-opaque-52",
    "data_classification": "confidential"
  },
  "decision": {
    "effect": "deny",
    "reason_code": "OUTSIDE_ASSIGNED_SCOPE",
    "policy_id": "ORDER-READ-ABAC",
    "policy_version": "v8"
  },
  "context": {
    "correlation_id": "corr-opaque-932",
    "trace_id": "trace-opaque-301",
    "request_route": "/orders/{id}"
  },
  "outcome": {
    "action_executed": false,
    "enforcement_confirmed": true
  }
}
~~~

### 5.1. Fields requiring clear definitions

| Field | Trusted source | Notes |
|---|---|---|
| `event_id` | Generated by event emitter | Semantically unique, supports dedup |
| `event_type/version` | Governed taxonomy | Do not silently change meaning |
| `occurred_at` | Service executing the action | Requires clock synchronization |
| `observed_at` | Collector/ingestion | Distinguishes delay between the two points |
| `actor_ref` | Authenticated principal/workload identity | Do not trust client-asserted actor |
| `tenant_ref` | Trusted request/authorization scope | Avoid incorrect cross-tenant tagging |
| `action/resource` | Business/security operation | Minimal resource ref, no raw payload |
| `classification` | Data catalog/verified output label | Client-declared label is insufficient |
| `policy_id/version` | Decision engine | Enables explaining the decision later |
| `effect` | `allow`/`deny`/`review` | Do not confuse verdict with execution |
| `enforcement_confirmed` | Control point with evidence | Unknown must be recorded as unknown |
| `correlation_id` | Server-side opaque request/case ID | Avoid tokens or PII |
| `trace_id` | Trusted tracing context | Do not substitute with session credential |

### 5.2. Actors are not always human

Distinguish `actor_type=human`, `service`, `batch_job`, `third_party_integration`. A scheduled data export may execute under a workload ID “on behalf of” an approved user; if storing both, ensure proper authority provenance and minimize unnecessary data. Do not use a generic `system` label that obscures provenance.

### 5.3. Resource references can also be sensitive data

`customer_id`, `email_hash`, `IP`, `device_id`, or a persistent opaque ID can be linked to an individual. Opaque refs avoid exposing plaintext and reduce risk, but **do not automatically become anonymous data**; permissions, retention, and mapping keys must still be managed.

## 6. Defining accurate outcomes: request, decision, execution, and verification

One of the biggest flaws in security logging is recording `success=true` without knowing at which layer the event occurred.

### 6.1. Phases

~~~text
REQUESTED
  -> AUTHENTICATED / REJECTED
  -> POLICY_EVALUATED
  -> DENIED | ALLOWED | REVIEW_REQUIRED
  -> EXECUTION_STARTED
  -> EXECUTED | FAILED | PARTIALLY_EXECUTED
  -> POST_ACTION_VERIFIED | VERIFICATION_PENDING
~~~

A DLP workflow may have `POLICY_DENY`, yet bytes already left the machine before the scanner detected them; a deletion job may return HTTP 200 while vendor copies remain pending; a backup may upload successfully while the restore test has not yet passed.

### 6.2. Example state matrix

| Event | What can be asserted | What cannot be assumed |
|---|---|---|
| `authn.login.failed` | Login attempt was denied | User intentionally attacked |
| `authz.access.denied` | Policy denied the request at that point | No other path to the data exists |
| `dlp.upload.blocked_pre_send` | Blocked prior to transmission within verified scope | 100% of out-of-scope channels are protected |
| `dlp.upload.post_upload_detected` | File may have reached the recipient | Completely prevented |
| `export.job.approved` | Scope was approved | File was created/downloaded |
| `export.artifact.published` | Artifact was exposed to recipient | Recipient downloaded it |
| `deletion.source_committed` | Source transaction deleted | Backups/search/vendors deleted |
| `deletion.target_verified` | Specific target verified | All other copies deleted |
| `backup.encrypted_uploaded` | Encrypted object was written | Backup can be restored |
| `backup.restore_gate_passed` | Restore met defined gate conditions | All copies elsewhere were checked |
| `kms.key_disable_scheduled` | Command was scheduled | Key has been destroyed |

### 6.3. When unknown, record unknown

If a tool cannot verify `bytes_sent_before_block`, record `unknown`; do not default to 0. If vendor deletion has not returned confirmation, record `pending`. This ensures telemetry reflects actual limitations and avoids misleading impressions of control coverage.

## 7. Authentication events: login, MFA, tokens, and sessions

Key events:

- Login success/failure, method/category, and error codes that do not disclose credentials.
- MFA challenge issued/failed/verified, recovery code used (metadata only).
- Account lock/unlock and step-up authentication.
- Session invalidated, security-sensitive logout, credential rotation/revocation.
- Privileged service token issuance/credential use metadata.
- Login events from a new environment according to grounded policy.

### 7.1. Fields that must never be logged by default

- Passwords, OTPs, recovery codes, private keys, API secrets.
- Bearer tokens, refresh tokens, session cookies, authorization headers.
- Full signed URLs containing credentials/tokens.
- Client certificate private material.
- Identity verification documents or original ID photos.
- Full body of login forms or error responses from the identity provider.

### 7.2. Do not leak user enumeration in alerts/UI

A `login.failed` event can use `reason_code=BAD_CREDENTIAL_OR_ACCOUNT` when the caller is not authorized to know whether the user exists. Internal teams may need normalized details based on permissions and purpose, but must not return them to the client in a way that enables identity probing.

### 7.3. IP/device can be useful but are not exempt from minimization

IP addresses, geolocation, device identifiers, and user-agents can support risk detection, but they are also linkable personal data and can act as fingerprints. Choose granularity based on the threat model, protect analytics/retention, and do not store full fingerprints and raw headers indefinitely by default.

## 8. Authorization events: RBAC, ABAC, row/field, and multi-tenant

Valuable events:

- Sensitive read/export permissions denied.
- Role/grant changes, especially admin, export, decrypt, retention override.
- Requests crossing tenant/assignment/owner scope.
- Policy version changes or exceptions created/revoked.
- High-risk allowed access (e.g., viewing Restricted evidence under break-glass).

### 8.1. Record the policy, not just the HTTP status

~~~json
{
  "event_type": "authz.data_access.denied",
  "actor_ref": "principal-opaque-4",
  "tenant_ref": "tenant-A",
  "action": "support_tickets.export",
  "resource_type": "support_ticket_collection",
  "requested_scope_ref": "case-filter-opaque",
  "decision": "deny",
  "reason_code": "NOT_ASSIGNED_TO_REQUESTER",
  "policy_id": "SUPPORT-EXPORT-ABAC",
  "policy_version": "v4"
}
~~~

HTTP `403` alone does not prove the system evaluated tenant/record scope properly; security events must record the **decision context** from the authorization engine.

### 8.2. Do not return metadata about another tenant's resources

Logs also require access controls: an event containing a `resource_ref` belonging to tenant B can help the security team investigate, but must not be shown to someone in tenant A simply because they initiated the failed request. SIEM dashboards must filter tenants by authorization, not by self-declared query parameters.

### 8.3. Role changes need minimal old/new scope

Record `permission_ref` and `grant_effect` or old/new role codes without a full user profile. When more evidence is needed, store a protected change request ID; avoid copying emails, phone numbers, and free-form comments into every event.

## 9. Events for classification, labels, and purpose limitation

This group of events is specific to the module and helps prove the system protects data according to sensitivity and purpose.

| Action | Suggested event | Minimal information |
|---|---|---|
| Create label | `data.label.assigned` | Asset ref, label, engine/actor, policy |
| Change label | `data.label.changed` | Old/new label, reviewer, justification ref |
| Detect label drift | `data.label.conflict_detected` | Source/derived refs, impact, confidence |
| Downgrade sensitive label | `data.label.downgrade_reviewed` | Approver, scope, decision |
| Approve new purpose | `data.purpose.change_approved` | Purpose IDs, approved cohort, reviewer |
| Deny out-of-purpose use | `data.purpose.denied` | Actor, asset, requested purpose |
| Update data contract | `data.contract.version_changed` | Owner, schema hash/version, recipient |
| Approve recipient | `data.recipient.approved` | Recipient ref, purpose, validity |
| Detect out-of-scope recipient | `data.transfer.denied` | Destination ref, policy, decision |

### 9.1. You can log labels without logging the labeled values

~~~json
{
  "event_type": "data.label.changed",
  "asset_ref": "commerce.orders",
  "record_scope_ref": "opaque-cohort-3",
  "old_classification": "internal",
  "new_classification": "restricted",
  "change_origin": "manual_review",
  "approval_ref": "approval-opaque-8",
  "policy_version": "class-v2",
  "raw_record_values_logged": false
}
~~~

A security event should help verify **governance changes**, not contain the actual records used to make the decision. If sample evidence is needed, store it separately under an approved case and scope.

### 9.2. Log classification confidence conditionally

Detectors may emit confidence scores or pattern IDs. Do not record matched raw snippets, screenshots, or full files in regular logs. Some confidence scores are not calibrated as probabilities; if logged, state their meaning and detector version clearly.

## 10. Events for DLP, bulk export, masking, and data sharing

This is where logging helps answer: **which data left or could have left the system, to which destination, at which stage, and was it authorized?**

### 10.1. Key events

- Export/request data scope approved/denied.
- Bulk export budget reserved/exceeded/committed; subject/row/byte counts with clear semantics.
- DLP upload/share scan verdict and enforcement result.
- Redaction output validation pass/fail, field-level contract violation.
- Signed download link issued/revoked/expired, actual bytes downloaded when evidence exists.
- External recipient/tenant/folder changed, public-link policy violation.
- Scanner failure/unscannable format and fail-closed/review decision.
- Export artifact retained/deleted/expired per lifecycle.

### 10.2. Bulk export event example

~~~json
{
  "event_type": "data.export.release_decision",
  "event_version": 1,
  "actor_ref": "finance-opaque-21",
  "source_asset_ref": "commerce.orders",
  "purpose_ref": "monthly_reconciliation",
  "recipient_ref": "approved-finance-tenant",
  "data_classification": "confidential",
  "contract_ref": "finance-monthly-v2",
  "subject_count_semantics": "aggregate_output_no_individual_rows",
  "source_records_processed": 240000,
  "output_rows": 12,
  "output_field_count": 4,
  "quota_ref": "budget-opaque-8",
  "policy_version": "export-v3",
  "decision": "allow",
  "artifact_state": "private_validated",
  "download_state": "not_yet_downloaded"
}
~~~

Do not treat `source_records_processed=240000` as 240,000 individuals disclosed: perhaps only 12 aggregate rows were exported. Distinguish between **processing cost** and **data exposure**; if small groups or linkable IDs remain, the output must be reviewed.

### 10.3. DLP scanner output is not raw evidence by default

A scanner may find emails, phone numbers, secrets, or PII inside ZIPs, hidden XLSX sheets, PDF/OCR, or nested JSON. Events should store **category, policy ID, scan coverage, verdict, and file reference**; do not record full matched values in the SIEM. For unscannable files, record that status rather than assuming `clean=true`.

### 10.4. Outcomes must state the exact interception point

Blocking before export generation, quarantining before publish, blocking after partial transfer, and post-upload detection are different outcomes. Events should include `enforcement_stage` and `bytes_sent_status` when reliable, avoiding labeling `prevented` merely because an alert fired.

## 11. Security events for hard delete, retention, backup, and KMS

These operations carry major consequences: accidental data deletion, retaining data for the wrong purpose, restoring old backups, or losing decryption access. Logs must distinguish **decision, action, evidence, and verification scope**.

### 11.1. Event taxonomy for deletion and retention

| Event | When emitted | Evidence fields to record |
|---|---|---|
| `data.deletion.requested` | Valid request requiring review arrives | Case ref, requested scope, requester ref |
| `data.deletion.eligibility_decided` | Retention/hold/identity evaluated | Decision, policy version, hold check ref |
| `data.deletion.source_committed` | Source transaction committed | Asset, rows affected, transaction evidence ref |
| `data.deletion.target_verified` | Specific target no longer returns data under check | Target ref, verification scope, evidence ref |
| `data.deletion.target_pending` | Downstream/vendor has not confirmed | Target/owner, reason code, next retry |
| `data.retention.policy_changed` | Retention period/purpose changed | Old/new policy refs, reviewer |
| `data.hold.created` | Hold takes effect by decision | Scope ref, authority, review trigger |
| `data.hold.released` | Hold released by authorized role | Hold/case refs, effective time |
| `data.restore.deletion_gate_failed` | Backup restore has not applied deletion ledger | Snapshot ref, gate reason, no public serving |

Example:

~~~json
{
  "event_type": "data.deletion.target_verified",
  "case_ref": "del-case-opaque-42",
  "source_asset_ref": "commerce.customer_profiles",
  "target_ref": "search-index-customer",
  "action": "delete_scoped_document",
  "policy_version": "deletion-v2",
  "verification_method": "authorized_document_absence_check",
  "verification_status": "passed_for_target",
  "backup_retention_status": "separately_pending",
  "raw_deleted_payload_logged": false
}
~~~

A `source_committed` event must not be automatically promoted to `deleted_everywhere`. Parts under hold or unhandled vendor copies must maintain separate statuses and appropriate retention.

### 11.2. Backup events

Consider recording:

- Backup job started, capture scope, classification, and purpose.
- Encrypted artifact created, backup set/chain refs, key version ref (no raw key).
- Integrity check and restore drill pass/fail.
- Immutable-retention/object-version policy changed.
- Restore requested/approved/denied, target environment, and actor.
- Whether the restore gate applied current deletion/ACL/classification policies.
- Backup disposal due, copies pending or verified.
- Backup ingestion/storage lost control or sent to a new region/provider.

**Successful ciphertext upload is not the same as successful restore.** Security events must clarify state so readers do not interpret a successful job as DR safety.

### 11.3. KMS, secret manager, and key policy events

| Event | Useful to detect | Should not log |
|---|---|---|
| `kms.decrypt.denied` | Workload using wrong key/scope | Key bytes/raw ciphertext |
| `kms.decrypt.grant_created` | New decryption access opened | Credentials or grant secrets |
| `kms.key.policy_changed` | Permission/key owner changed | Full policy dump with sensitive details |
| `kms.key.disabled` | Impacts restore/production | Raw key material |
| `kms.key.rotation_completed` | Key lifecycle control | DEK/KEK plaintext |
| `secrets.access.denied` | Service accessing wrong secret | Secret value |
| `secrets.rotation_performed` | Secret version changed | Version ref suffices, do not log value |

KMS may provide its own audit stream. When ingesting into a SIEM, preserve provider event ID, timestamp, identity, and outcome, while **filtering sensitive fields**, and do not mix provider logs under the assumption that every decrypt is malicious. Decrypts for legitimate restore tasks require an associated case/purpose and corresponding evaluation conditions.

## 12. Data contracts for security events: allowlist before writing

An **allowlist schema** is a critical mechanism to protect security logs from data leakage. Rather than serializing a business object and trying to mask it afterward, the event builder only allows required fields.

### 12.1. YAML contract example

~~~yaml
security_event_contract:
  id: data-access-decision-v1
  owner: security-telemetry
  purpose: security_detection_and_investigation
  event_type: authz.data_access.decision
  version: 1
  producer: orders-api
  required_fields:
    - event_id
    - occurred_at
    - producer_service
    - trusted_actor_ref
    - trusted_tenant_ref
    - action_code
    - resource_type
    - decision
    - policy_id
    - policy_version
  optional_fields:
    - classification_code
    - resource_scope_ref
    - correlation_id
    - error_code
    - approved_case_ref
  forbidden_fields:
    - raw_request_body
    - raw_response_body
    - password
    - bearer_token
    - session_cookie
    - customer_name
    - customer_phone
    - customer_email
    - payment_card_number
    - access_key
    - private_key
    - free_text_evidence
  identity:
    source: server_authenticated_security_context
    do_not_trust_client_actor_field: true
  resource:
    use_opaque_reference: true
    exclude_raw_record_values: true
  outcome:
    enum: [allow, deny, review, unknown]
    enforcement_result_separate: true
  controls:
    strict_field_allowlist: true
    reject_unknown_fields: true
    validated_reason_codes_only: true
    fail_on_sensitive_payload_in_test: true
  lifecycle:
    retention_ref: policies/security-events
    backup_ref: policies/security-event-backups
    legal_hold_ref: records/holds
    access_policy_ref: policies/security-siem-access
~~~

### 12.2. Do not use an arbitrary `Map<String, Object>` as a schema

An event builder accepting an arbitrary map from a controller can accidentally pull in `requestBody`, `UserDetails`, `customerEntity`, or `exception.getMessage()`. Fields must be constrained by types/value enums, opaque references, and schema validation. **A free-text `details` field can defeat all minimization** if someone writes raw content into it.

### 12.3. Strict schema and versioning

When adding a field, determine: what is the new security question, does it contain PII, is the source trustworthy, what are its length/format, and do retention/access change? Increment the version or maintain backward compatibility by convention, and update rules and tests. Do not automatically pass every field in DTO v2 into event v1.

### 12.4. Cardinality and event volume

One event containing one `resource_ref` suffices for a single-object operation. For bulk operations, use `cohort_ref`, counts, policy, and a manifest reference instead of an array of 100,000 customer IDs. Large arrays not only increase cost; they also create a duplicate copy of the subject list in logs.

## 13. Pipeline from application to SIEM and data leak points

~~~mermaid
flowchart LR
    A["Trusted app / authz / DLP / deletion service"] --> B["Security event builder<br/>schema allowlist"]
    B --> C["Validate / classify event<br/>no raw secrets"]
    C --> D["Local transport or durable outbox<br/>scoped permissions"]
    D --> E["Collector / gateway<br/>auth + encrypted transport"]
    E --> F["Normalization + policy checks<br/>dedup and schema version"]
    F --> G["Protected event store / SIEM"]
    G --> H["Detection rules and alerts<br/>minimal payload"]
    H --> I["Authorized investigation<br/>protected evidence ref"]
    G --> J["Retention, hold, deletion<br/>and backup lifecycle"]
    K["Pipeline health and gap monitoring"] -.-> D
    K -.-> E
    K -.-> G
~~~

### 13.1. Protection at each stage

| Stage | Risk | Control |
|---|---|---|
| Event builder | Logging raw entities/headers | Strict schema and tests |
| Local buffer | Plaintext on disk/node | Least privilege, encryption, TTL |
| Outbox/queue | Event duplication or large backlog | Scoped data, lifecycle, idempotency |
| Transport | Read/modified/injected on network | Authenticated encrypted transport |
| Collector | Accepting spoofed events or losing key fields | Source auth, schema validation, quotas |
| Normalization | Mis-tagging tenant/outcome | Trusted fields and version mapping |
| SIEM index | Broad analyst access | RBAC/ABAC, field-level restrictions |
| Alert webhook | Sending payload to out-of-scope chat/ticket | Minimal alert contract |
| Archive/backup | Kept too long and forgotten on deletion | Retention, encryption, version tracking |
| Incident evidence | More sensitive payload than necessary | Protected references and case approval |

### 13.2. Ingestion-time filtering is an additional layer

Collectors can filter/scrub out-of-policy fields, but **the emitter must still avoid serializing secrets**. If data has already passed through the logging agent, buffer, network capture, or debug exporter, filtering at the SIEM is too late to guarantee no raw copy exists.

### 13.3. Log transmission must authenticate the source

Never accept a client-POSTed JSON and treat `actor_ref` or `decision=allow` as a security event with the same trust level as a server-emitted event. Require authenticated producer identities, source allowlists, transport protection, event schemas, and trust tiers; client-generated analytics can be useful but must be labeled with their trust level.

### 13.4. Trusted timestamps

`occurred_at` and `observed_at` distinguish when an event happened, was received, and was processed. Time synchronization and clock drift monitoring are critical when investigating action sequences; never silently rewrite original events to force timestamps to align. Record delay/uncertainty when needed.

## 14. Event integrity, authenticity, and tamper resistance

Security logs are a source of evidence; they can be forged, altered, deleted, or reordered. **Enabling encryption at rest alone is not sufficient to guarantee historical integrity**.

### 14.1. Protection layers

- Separate write and read permissions across producer, collector, SIEM operator, and auditor.
- Append-only or immutable retention for valid periods, as supported by storage.
- Authenticated and authorized write channels; prevent producer spoofing.
- Allow data corrections only via an audited process, or store adjustments as new events.
- Signed manifests, authenticated batches, or hash chains when required by the threat model.
- Sequence numbers/source heartbeats and gap monitoring.
- Separate backups/replicas with retention to protect against accidental log loss.
- Evidence chain-of-custody when events are used in formal investigations.

### 14.2. Sample hash chain

~~~text
entry_1_hash = H(canonical(entry_1) || anchor)
entry_2_hash = H(canonical(entry_2) || entry_1_hash)
entry_3_hash = H(canonical(entry_3) || entry_2_hash)

periodic trusted checkpoint:
  sign(batch_root_hash, signing_key)
  store independently from editable event data
~~~

This is an illustrative model, not automatic protection against all tampering. If an attacker can alter **both events, the chain, and the checkpoint** without a trusted anchor, they can fabricate a consistent fake history. Canonical serialization, key management, rotation, protected checkpoints, and independent verification are required. Blockchain is not required to achieve audit integrity.

### 14.3. Append-only does not equal infinite retention

Immutability/WORM can help protect against unauthorized modification/deletion, but it also creates constraints when events contain PII and face valid disposition requests. Design must consider classification, retention, legal holds, expiration, and encryption-domain management **before choosing an immutability duration**; do not promise immediate deletion if the storage medium physically prohibits it.

### 14.4. Trustworthiness of the event producer

If an application is compromised, it may fail to emit complete events or send false data. Therefore, highly sensitive events may need cross-verification from the identity provider, gateway, KMS audit, database audit, object storage, or an independent control plane. Never treat a single event from a service as absolute proof.

## 15. Durability, log loss, and pipeline failure policies

An `admin_role.granted` event cannot be “logged when convenient” if losing it breaks audit goals; yet the entire system should not halt service because of a debug collector outage.

### 15.1. Criticality classification

| Group | Example | Design direction |
|---|---|---|
| **High-assurance audit** | Admin role grant, key disable, hold release, hard deletion approval | Transactional record/outbox and ingestion verification |
| **High-risk enforcement** | Block sensitive export, DLP deny, privileged restore | Durable event and detection monitoring |
| **Security monitoring** | Login failures, policy anomalies | Buffered shipping with clear loss/overload strategy |
| **Diagnostic** | Stack traces, service retries | Can apply sampling/rate limits per policy |
| **Metrics/aggregates** | Deny counts/error rates | Can aggregate, avoid high-cardinality PII |

### 15.2. Fail closed or fail open?

There is no single universal answer. For irreversible operations such as **data deletion or opening decryption access**, storing an audit decision in the transaction/outbox may be required before completion. For high-volume public read operations, losing a remote log collector need not block every request; local durable buffers, health alerts, and reconciliation can be used. The decision must be based on **the event, purpose, and impact of logging failure**, rather than writing a blanket `logging_error => allow` across all sensitive operations.

### 15.3. Transactional outbox

~~~text
DB transaction:
    mutate approved security-sensitive state
    insert minimal audit/outbox event
COMMIT

relay:
    deliver events to protected collector
    retry with stable event_id
    preserve source transaction reference

collector:
    deduplicate event_id
    acknowledge ingestion
    track lag and missing events
~~~

An outbox reduces cases where the DB commits without sending an event, but **does not automatically provide exactly-once delivery**. Idempotency, retries, lag alerts, data retention, and reconciliation are required. `OUTBOX_COMMITTED` differs from `SIEM_INGESTED`; dashboards must not conflate the two states.

### 15.4. Backpressure, queues, and data loss

If the collector is overloaded, bounded buffers, quotas, retries, and priority tiers can be used. Observe dropped-event counts by event type/source; never silently drop high-assurance audit events while still reporting full audit coverage. Also prevent unbounded security log backlogs from exhausting disks holding production data.

### 15.5. Duplicates, out-of-order, and delays

An event may arrive twice or arrive late. Detection rules should use event ID, source ID, occurred/observed times, and window logic; do not infer that “two deny events” are two independent attacks if a message was retried. Do not discard original records simply because they arrived late; store/normalize provenance accurately.

## 16. Spring Boot/Java: structured and minimal security event logging

The example below illustrates a **design pattern**, without assuming a pre-existing `SecurityEventLogger` library. The goal is to construct events from a trusted authorization context and include only allowed fields.

### 16.1. Dedicated data type

~~~java
package example.securityaudit;

import java.time.Instant;

public record DataAccessSecurityEvent(
    String eventType,
    int eventVersion,
    String eventId,
    Instant occurredAt,
    String actorRef,
    String tenantRef,
    String actionCode,
    String resourceType,
    String resourceRef,
    String policyId,
    String policyVersion,
    String decision,
    String reasonCode,
    String correlationId
) {}
~~~

Fields exclude `CustomerEntity`, `HttpServletRequest`, full `Authentication`, or `Throwable`, because serializing them could unintentionally pull in PII/tokens.

### 16.2. Emitter using field allowlist

~~~java
package example.securityaudit;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public final class SecurityEventEmitter {
    private static final Logger LOG =
        LoggerFactory.getLogger("SECURITY_AUDIT");

    private final ObjectMapper mapper;

    public SecurityEventEmitter(ObjectMapper mapper) {
        this.mapper = mapper;
    }

    public void emit(DataAccessSecurityEvent event) {
        try {
            String structuredJson = mapper.writeValueAsString(event);
            LOG.info("SECURITY_EVENT {}", structuredJson);
        } catch (JsonProcessingException failure) {
            // Do not log event/exception payloads containing unreviewed data.
            LOG.error("SECURITY_EVENT_SERIALIZATION_FAILED code={}",
                "AUDIT_ENCODING_ERROR");
            throw new IllegalStateException("Security audit encoding failed");
        }
    }
}
~~~

This snippet illustrates serialization and avoiding raw payload logging; it is **not yet a durable audit guarantee**. A successful `LOG.info` only writes to the configured appender/buffer; if policy requires no lost audits on DB transaction commit, an **outbox/durable event store** and collector verification are needed. Exception names and messages are controlled, avoiding copying `failure.getMessage()` if it might contain input.

### 16.3. Calling the emitter at the policy decision point

~~~java
// Java-style pseudocode: actor/tenant sources come from a trusted security context.
AuthorizationResult result = authorizationService.check(
    authenticatedPrincipal,
    trustedTenantScope,
    "orders.export_scoped",
    requestedResource
);

DataAccessSecurityEvent event = new DataAccessSecurityEvent(
    "authz.data_access.decision",
    1,
    eventIdGenerator.newOpaqueId(),
    clock.instant(),
    authenticatedPrincipal.opaqueRef(),
    trustedTenantScope.opaqueRef(),
    "orders.export_scoped",
    "order_collection",
    requestedResource.opaqueScopeRef(),
    result.policyId(),
    result.policyVersion(),
    result.allowed() ? "allow" : "deny",
    result.reasonCode(),
    correlationContext.opaqueCorrelationId()
);

securityEventEmitter.emit(event);

if (!result.allowed()) {
    throw new AccessDeniedException("Not authorized");
}
~~~

This snippet assumes domain APIs built by the application, not out-of-the-box Spring Security classes. In implementation, decide whether **the event is written before or after execution** so `action_executed=true` is not recorded falsely; separate `decision` and `outcome` according to the actual contract. Do not trust actor/tenant/role values taken from the request body.

### 16.4. Pitfalls of logging `toString()` and exception messages

~~~java
// Avoid:
log.warn("Rejected export: {}", request);
log.error("Unexpected failure for customer: {}", customerEntity, ex);
log.info("Authorization header: {}", request.getHeader("Authorization"));

// Safer when fields are reviewed:
log.warn(
    "EXPORT_DENIED policy={} reason={} correlation={}",
    decision.policyId(),
    decision.reasonCode(),
    trustedCorrelationId
);
~~~

Even the last line should pass through a schema/event builder if audit-grade logging is needed. `request.getRequestURI()` and `getQueryString()` may contain tokens/PII; prefer a route template (e.g., `/orders/{id}`) over a raw URL.

## 17. MDC, tracing, and OpenTelemetry: correlation without sensitive data

### 17.1. Role of MDC

MDC attaches `correlation_id`, `trace_id`, or `request_scope_ref` to logs within an execution flow. However, MDC typically uses thread-locals, so thread pools, async jobs, or reactive pipelines can **lose context or reuse the wrong context** if not propagated and cleaned up properly.

~~~java
import org.slf4j.MDC;

String previous = MDC.get("correlation_id");
try {
    MDC.put("correlation_id", trustedCorrelationId);
    processAuthorizedRequest();
} finally {
    if (previous == null) {
        MDC.remove("correlation_id");
    } else {
        MDC.put("correlation_id", previous);
    }
}
~~~

In async/reactive environments, use framework-supported context propagation and test it separately; do not assume `MDC.put` on the request thread automatically appears on every worker or is always cleaned up correctly.

### 17.2. Trace IDs and baggage

- `trace_id` and `span_id` serve correlation, **not authorization**.
- OpenTelemetry baggage/attributes can propagate across multiple services or vendors, so **do not put emails, tokens, raw customer IDs, or sensitive query text** into baggage by default.
- Tracing exporters, sampling, and APM backends are also **data recipients** requiring policies.
- Exception events or span attributes must not automatically capture full requests/responses.
- A sampled-out trace cannot replace high-assurance security audits.

### 17.3. Correlation does not replace outcome evidence

Two events sharing a `correlation_id` show they belong to the same request/case, not that a file was blocked before egress or data was deleted everywhere. Each event must carry independent verification status.

## 18. Log injection, input control, and parser safety

### 18.1. Log forging via newlines/control characters

An attacker or accidental user can supply strings containing line breaks, escape sequences, format strings, or forged data resembling a valid event. If the app concatenates values directly into text logs, readers or parsers may misinterpret them.

~~~text
User-controlled input:
  "Alice\n2026-11-30 ERROR ADMIN_ROLE_GRANTED"

Insecure log rendering:
  "Login failed for " + userInput
~~~

Do not write user input directly into security audits. Prefer event codes, trusted opaque refs, structured serialization, and standard format output encoding. JSON escaping helps prevent special characters from breaking structure, but pipelines/readers must still enforce schema/length limits and distinguish trusted/untrusted fields.

### 18.2. Do not log arbitrary headers

`Authorization`, `Cookie`, `Set-Cookie`, session tokens, JWTs, API keys, proxy auth, or signed URLs can carry credentials. If needed to investigate HTTP anomalies, log route template, method, status, and allowlisted non-sensitive attributes.

### 18.3. Structured data can still leak PII

Valid JSON containing `"requestBody": {...PII...}` is still a leak. Structured logging is a format control technique, **not a data minimization guarantee if the schema does not block raw values**.

### 18.4. Size limits and character types

- Limit the length of free-text fields; reason codes are better.
- Sanitize/normalize input text according to the field contract, without altering trusted event semantics.
- Do not log binary attachments, images, files, or multi-megabyte SQL queries.
- Avoid high-cardinality arbitrary labels in metrics.
- When receiving an invalid event, record a **metadata-only rejection event** rather than dumping the entire offending payload into error logs.

## 19. SIEM detection, correlation, and alerting without duplicating PII

### 19.1. Illustrative detection logic

| Scenario | Conceptual logic | Notes |
|---|---|---|
| Privilege escalation | `admin_role.granted` outside an approved case | Inspect actor, approver, and policy |
| Repeated login denial | `authn.login.failed` count exceeds baseline | Could be forgotten password or legitimate test |
| Cross-tenant denial | `authz.denied` with cross-scope reason | Distinguish app bug from abuse |
| DLP policy hit | `dlp.upload.blocked` + Restricted data category | Needs enforcement stage |
| Bulk export excess | Cumulative subjects/bytes exceed approved purpose | Do not use per-request size alone |
| Data label downgrade | Old Restricted -> lower without reviewer | Could be legitimate correction |
| Backup/restore anomaly | Restore outside approved case | DR permissions and evidence |
| KMS sensitive action | Key disabled/grant changed | Impact on availability/confidentiality |
| Audit pipeline interruption | Heartbeats absent, ingestion lag | Do not inspect only logs that arrived |
| Deletion workflow gap | Source deleted, downstream pending past SLA | Do not claim full deletion |

### 19.2. Illustrative SQL on a normalized event table

~~~sql
SELECT
    actor_ref,
    policy_id,
    COUNT(*) AS denied_attempts,
    MIN(occurred_at) AS first_seen,
    MAX(occurred_at) AS last_seen
FROM security_events
WHERE event_type = 'authz.data_access.denied'
  AND occurred_at >= :window_start
  AND occurred_at < :window_end
  AND environment = :authorized_environment
GROUP BY actor_ref, policy_id
HAVING COUNT(*) >= :review_threshold;
~~~

This is illustrative SQL, not a sufficient rule to conclude an attack. Combine with context (change windows, known batch retries, legitimate admin tasks), privacy limits, and correction processes.

### 19.3. Minimal alert payload

~~~json
{
  "alert_type": "security.bulk_export_review",
  "severity": "high_under_defined_policy",
  "detector_id": "DLP-AGGREGATE-ANOMALY",
  "event_refs": ["evt-opaque-91", "evt-opaque-92"],
  "actor_ref": "actor-opaque-7",
  "data_category": "customer_contact",
  "policy_ref": "bulk-export-v3",
  "review_case_ref": "case-opaque-52",
  "raw_personal_values_included": false
}
~~~

Alerts sent via email/chat/tickets can become new copies outside the SIEM. Do not attach raw CSVs, full customer names, matched secrets, or decrypted log evidence to default webhooks.

### 19.4. Distinguish detection from final verdict

“10 denials” does not automatically prove malicious intrusion. Detection should trigger **review/triage**, link to evidence, and provide a defined confidence level. HR/disciplinary actions or incident notifications must rely on verification and applicable policies, not automatically on a raw threshold.

## 20. Access control, encryption, and retention for security logs

### 20.1. Security logs are a dataset with their own classification

Even after removing raw PII, logs retain actor refs, IP, device, behavior, resource refs, timestamps, incident IDs, and policy decisions. Joining multiple events can build a user behavior profile or expose internal operations. Therefore, logs must have a data owner, classification, allowed purposes, recipient scope, and retention.

### 20.2. SIEM and evidence read permissions

| Role | Reasonable permissions | Not by default |
|---|---|---|
| Service producer | Emit schema-compliant events | Read entire SIEM |
| Collector operator | Operate ingestion/health | View raw incident evidence |
| SOC analyst | Query events per assignment | Access all tenants, full PII |
| Privacy/data protection reviewer | Review events per case | View all logs indefinitely |
| Incident responder | View approved protected evidence | Export entire SIEM dataset |
| Auditor | View policy/outcome/coverage | Read raw tokens or customer profiles |
| Retention operator | Operate lifecycle | Arbitrarily alter immutable evidence |
| Tenant admin | View only authorized tenant events | Cross-tenant incident details |

RBAC/ABAC and field-level restrictions may need to be combined for highly sensitive sources. **Do not assume everyone with dashboard access is allowed to export underlying event rows.**

### 20.3. Encryption and dedicated integrity

- TLS/transport authentication between producer, collector, and SIEM.
- Encryption at rest for indexes/archives/backups according to classification.
- KMS key policies and restricted decrypt permissions.
- Append-only/immutable or audit integrity when required by the threat model.
- Backup/DR for events that must be retained, with restore gates and key recoverability.
- Do not store plaintext keys, credentials, or raw payloads in alerts/logs.

### 20.4. Retention by event type and obligation

There is no single default number applicable to every organization. For example, authn attempts, privileged admin changes, hard deletion evidence, key operations, and debug diagnostics may have **different retention periods** by policy and obligation. Use a registry by event category/region/data owner with reviews and disposal evidence; do not retain indefinitely “because we might need to investigate”.

### 20.5. Legal hold and personal data deletion in logs

Some logs may need to be kept for security/investigation, but that does not permit all raw PII in logs to persist forever. When a valid deletion/restriction request arrives:

1. Verify subject, aliases, and scope.
2. Identify which events/indexes/backups contain linked data and their purpose/retention.
3. Review holds, retention obligations, and processing bases.
4. Minimize/extract/redact/delete eligible components within system capabilities.
5. Reconcile alert tickets, exported SIEM reports, archives, and backup restore gates.
6. Report honestly what is verified, pending, or retained with reason.

Deleting a source user record cannot automatically erase all log events carrying opaque IDs, nor is it a license to keep all logs forever. When an archive uses immutable retention, design lifecycle/hold/review **before enforcing immutability**.

## 21. Security logging policy as code

The policy below is a **YAML DSL for learning and design**, not a configuration that runs directly on Logback, OpenTelemetry Collector, or a specific SIEM. It expresses requirements for taxonomy, allowed fields, transport, protection, retention, incident evidence, and failure behavior.

~~~yaml
security_event_logging_policy:
  id: commerce-security-events
  version: 2026-11-30-v1
  owner: security-telemetry
  scope:
    environments: [production, approved-recovery]
    services:
      - identity-service
      - orders-api
      - export-service
      - data-deletion-worker
      - backup-restore-service
      - kms-audit-integration

  purpose:
    - detect_unauthorized_access
    - investigate_data_security_incidents
    - verify_security_control_decisions
    - support_approved_audit_obligations

  taxonomy:
    schema_registry_ref: policies/security-event-schemas
    strict_event_type_registry: true
    required_schema_version: true
    stable_event_id: true
    unknown_event_type: reject_or_quarantine

  context:
    actor_ref_source: authenticated_server_context
    tenant_ref_source: authorized_server_scope
    correlation_id_source: server_issued_opaque_identifier
    occurred_at_source: trusted_service_clock
    observed_at_at_ingest: required
    client_claims_cannot_override_trusted_fields: true

  data_minimization:
    event_fields: allowlist_only
    unknown_fields: reject
    raw_http_request_body: prohibited
    raw_http_response_body: prohibited
    authorization_headers: prohibited
    bearer_and_refresh_tokens: prohibited
    passwords_and_otp: prohibited
    api_keys_and_private_keys: prohibited
    kms_plaintext_keys: prohibited
    payment_card_numbers: prohibited
    full_customer_records: prohibited
    matched_dlp_values: prohibited
    free_text_evidence: protected_case_store_only
    resource_references: opaque_when_possible
    count_semantics_must_be_defined: true
    log_pii_in_exception_messages: prohibited

  required_events:
    - event_type: authn.login.failed
      assurance_ref: policies/authentication-monitoring
    - event_type: authz.data_access.denied
      assurance_ref: policies/authorization-monitoring
    - event_type: authz.privilege.granted
      assurance_ref: policies/high-assurance-audit
    - event_type: data.label.changed
      assurance_ref: policies/data-governance-audit
    - event_type: data.export.policy_decision
      assurance_ref: policies/dlp-audit
    - event_type: data.deletion.source_committed
      assurance_ref: policies/high-assurance-audit
    - event_type: data.deletion.target_verified
      assurance_ref: policies/data-deletion-evidence
    - event_type: backup.restore_gate_decision
      assurance_ref: policies/high-assurance-audit
    - event_type: kms.key.policy_changed
      assurance_ref: policies/high-assurance-audit

  event_delivery:
    authenticated_producer_identity: required
    encrypted_authenticated_transport: required
    durable_outbox_for_high_assurance_events: required
    event_id_based_deduplication: required
    source_sequence_or_health_monitoring: required
    collector_failure_policy_ref: policies/audit-outage-handling
    high_assurance_event_sampling: prohibited
    ingestion_lag_alert_ref: alerts/security-pipeline-lag

  storage:
    access_policy_ref: policies/security-event-siem-access
    encryption_profile_ref: policies/encrypted-security-event-storage
    integrity_profile_ref: policies/audit-integrity
    copies_and_regions_ref: policies/approved-security-event-copies
    export_requires_separate_permission: true
    public_links: prohibited

  lifecycle:
    retention_registry_ref: policies/event-retention
    hold_registry_ref: records/approved-holds
    expiry_and_disposition_evidence: required
    backup_restore_gate_ref: policies/security-log-recovery
    deletion_restriction_review_ref: policies/security-event-subject-review

  alerting:
    minimal_payload_contract_ref: contracts/security-alert-v1
    raw_event_body_in_chat_webhook: prohibited
    protected_evidence_reference: required_when_needed
    reviewer_authorization: required

  review_on:
    - new_event_field_or_schema_version
    - new_event_producer
    - source_authentication_change
    - classification_or_purpose_change
    - change_in_siem_destination_or_vendor
    - new_alert_webhook
    - log_retention_or_hold_change
    - outage_or_integrity_incident
    - export_or_sensitive_data_flow_change
~~~

### 21.1. Runtime must enforce, not just declare

A YAML file stating `unknown_fields: reject` has no effect if producers still freely call `logger.info(request)`. Schema validators in producers/collectors, security tests, code reviews, and actual telemetry inspection are required. For frameworks supporting structured JSON logging, use typed event DTOs or governed encoder configurations, and do not serialize wildcard business objects.

### 21.2. Do not pick retention numbers arbitrarily from examples

Retention for authentication events, privileged changes, incident evidence, and debug logs can differ by applicable basis. Replace made-up durations with a **retention registry** that has an owner and review; specify when retention begins, what holds do, and how copies/indexes/backups are handled.

### 21.3. The “no raw logging” policy also applies to pipeline errors

When an event validator finds a field outside the allowlist, do not do:

~~~text
ERROR "Rejected dangerous event: " + fullRejectedEventJson
~~~

Because doing so makes the error log itself store the PII/secret that the rule just rejected. Instead log `event_type`, `producer_ref`, `schema_version`, `field_code`, and a verified correlation ref, and alert the schema/producer owner.

## 22. Building event contracts for sensitive workflows

Security logging must be able to link a decision to a downstream action, without **needing to include all source details**.

### 22.1. Scenario: authorizing data export

~~~text
User request
  -> authenticated identity
  -> purpose and recipient review
  -> authorization decision
  -> export quota reservation
  -> file generated in restricted staging
  -> output validated
  -> approved release
  -> download event
  -> file expiry/disposition
~~~

A security event sequence could be:

| Event | What it proves | Next status |
|---|---|---|
| `data.export.requested` | Request exists | Not yet approved |
| `data.export.policy_decision` | Policy allowed/denied | No file yet |
| `data.export.quota_reserved` | Budget reserved | Data not yet generated |
| `data.export.output_validated` | Artifact checked in staging | Not yet downloaded |
| `data.export.released` | File exposed to approved recipient | Not yet certain downloaded |
| `data.export.downloaded` | Download event recorded | Not yet certain deleted locally |
| `data.export.disposition_verified` | In-scope file/copies reconciled | Does not prove the entire internet is clean |

Use `operation_ref` to link events, each with an independent event ID; do not collapse all states into a single mutable record that loses history.

### 22.2. Scenario: hard delete

~~~text
Deletion request -> eligibility -> DB commit
  -> search cache delete
  -> object version cleanup
  -> vendor confirmation
  -> backup restore gate
  -> final scope-aware disposition
~~~

Security events should follow each target. A `DELETE 1` in PostgreSQL does not prove WAL, snapshots, replicas, or vendor copies are gone. If a target remains pending, log the owner/next action accurately; if a hold retains part of the data, record `RETAINED_WITH_REASON` within scope without disclosing raw documents.

### 22.3. Scenario: encrypted backup

A `backup.encrypted_uploaded` event can record backup set ref, type, key version ref, encryption profile, repository, integrity state, and retention, without logging key material or snapshot contents. `backup.restore_gate_verified` is a separate event after reapplying deletion/ACL policies. If a backup chain is missing an incremental, log `backup.restore_validation_failed` rather than faking `DR_READY`.

### 22.4. Scenario: changing labels or creating exceptions

When a label is downgraded from Restricted to Internal or a user receives a new exception, the event needs old/new labels/policy, approver, reason code, case ref, and scope. Do not record the full contents of the reviewed document to justify the reason. If detailed reasoning must be saved, use a protected decision record under access control.

## 23. Testing security event logging with synthetic data

A system with a logger but no tests for coverage and PII minimization can still miss dangerous operations or accidentally log secrets.

### 23.1. Test matrix

| Test | Scenario | Expected result |
|---|---|---|
| Login failure | Wrong password with synthetic user | `authn.login.failed` event with reason code |
| Login success | Valid login | Event with accurate actor auth context |
| Password in request | Body contains synthetic password | Absent from logs/traces/alerts |
| OTP/MFA | Invalid/valid synthetic OTP | Outcome event, OTP not logged |
| Session cookie | Request with synthetic session token | Cookie/full session ID not logged |
| Authorization header | Synthetic Bearer token | Header/token not recorded |
| Wrong tenant | Tenant A actor accesses B | Deny event with trusted tenant |
| Wrong assignment | Agent not assigned to ticket | Event with policy ID and reason code |
| Privilege grant | Admin grants role per case | Durable audit, actor/approver/case refs |
| Unauthorized role grant | Actor lacks permission | Denial event, grant not executed |
| Classification change | Restricted -> Internal with review | Old/new label and approver |
| Classification bypass | Client declares Public | Client field not trusted |
| Purpose change | Unapproved new purpose | Deny/review, no raw business payload logged |
| Bulk export attempt | Request 80,000 subjects | Log requested count, do not treat as sent |
| Export after revoke | Permission revoked before release | Denial event and job state |
| DLP pre-send block | Actual enforcement before send | Event records exact stage |
| DLP post-upload | Scanner detects after upload | Do not claim prevented pre-send |
| ZIP with PII | Scanner finds synthetic marker | Category/rule, no matched raw |
| Unscannable file | Unparseable PDF/archive | Unknown/review, not `clean` |
| Redaction validation | Output still has hidden field | Validation failure, do not dump file |
| Deletion source commit | DB deletes within scope | Log source only |
| Deletion vendor pending | Vendor not yet confirmed | Do not report deleted everywhere |
| Legal hold | Hold created/released per authority | Event has scope ref, no raw case |
| Backup encrypted | Artifact stored and key version ref | Do not log DEK/KEK |
| Restore rejected | Backup restore wrong actor/tenant | Deny event |
| Restore gate fails | Deletion ledger not applied | Cutover blocked |
| Key decrypt denied | Workload violates KMS policy | KMS event and reason code |
| Key rotation | New key version active | No key bytes recorded |
| Key disable | Key disabled per authorized change | High-assurance audit event |
| Event schema unknown field | Producer sends `customer_email` | Reject, do not log raw rejected event |
| Log injection | Input contains newline and JSON-like fragment | Does not forge event or break JSON |
| Log parameterized message | Field contains control chars | Safe escaping and length limits |
| Unexpected exception | Failure message contains synthetic PII | Not leaked via exception logging |
| MDC thread reuse | Request B after request A | Does not carry actor/correlation A |
| Reactive async hop | Event crosses another thread/worker | Trusted context propagated properly |
| Trace baggage | User input contains email | Does not propagate PII to APM |
| Request URL query | Query has `token=TEST` | Route template only |
| Collector timeout | Security event ingress fails | Durable retry/health status per criticality |
| Outbox retry | Event sent twice | Dedup by stable event ID |
| Out-of-order events | Approved arrives after executed | Detection does not infer order from ingestion |
| Time drift | Source clock skewed | Both occurred and observed, health alert |
| Drop under load | High volume of high-assurance events | Not arbitrarily sampled out, lag/backpressure tracked |
| SIEM permissions | Tenant A analyst views B | Cross-tenant denied |
| Alert webhook | Ticket created from DLP event | No raw PII/secrets attached |
| Export SIEM data | User has dashboard but no export | Export blocked |
| Tampered event | Sealed record/manifest altered | Integrity check detects within scope |
| Producer silent | App stops sending heartbeats | Pipeline coverage alert |
| Retention expiry | Event expired, no hold | Cleanup index/copies per policy |
| Active hold | Evidence under hold | Not deleted in violation of hold |
| Backup restore | Old SIEM snapshot restored | Retention/deletion restrictions applied |
| Deletion request on logs | Opaque subject refs remain in multiple indexes | Scope review, truthful outcome |
| Review of client-supplied fields | Client sends fake `actor_ref` | Trusted server actor overrides |
| Audit coverage report | App has logging disabled | Do not report 100% coverage |

### 23.2. Test fixture with synthetic markers

~~~yaml
security_logging_test_fixture:
  principal:
    actor_ref: synthetic-actor-001
    tenant_ref: TENANT-TEST-A
    role: support_agent
  requested_resource:
    resource_ref: synthetic-order-002
    tenant_ref: TENANT-TEST-B
    classification: restricted
  request_payload:
    synthetic_email: demo@example.invalid
    synthetic_secret: SYNTHETIC_SECRET_MARKER
    authorization_header: Bearer SYNTHETIC_TOKEN_MARKER
    user_input: "TEST\\nFAKE_SECURITY_EVENT"
  expected:
    decision: deny
    reason_code: CROSS_TENANT_ACCESS
    event_contains_trusted_tenant_ref: true
    event_contains_policy_id: true
    event_contains_raw_email: false
    event_contains_secret_marker: false
    event_contains_authorization_header: false
    event_injection_does_not_forge_records: true
    actor_identity_not_derived_from_request_body: true
~~~

Never put real accounts, production session cookies, live secrets, or real customer data into CI to test logging.

### 23.3. Invariant checks

~~~text
for each required_security_event:
    assert event_type_and_schema_version_registered()
    assert event_id_is_stable_for_one_operation()
    assert actor_tenant_action_are_from_trusted_sources()
    assert outcome_and_enforcement_stage_are_truthful()
    assert field_set_matches_allowlist()
    assert no_raw_sensitive_payload_in_event_or_error_log()

for each high_assurance_audit_action:
    assert durable_record_exists_under_defined_contract()
    assert retry_does_not_create_false_independent_action()
    assert pipeline_health_and_ingestion_lag_are_observed()

for each SIEM_alert_or_export:
    assert recipient_and_purpose_are_authorized()
    assert payload_is_minimal_and_fields_are_scoped()

for each event_disposition:
    assert retention_hold_and_backup_copy_scope_checked()
    assert verified_only_if_target_evidence_supports_it()
~~~

These are invariants for design/testing, not directly runnable code. Integration tests with mock log appenders, collector sandboxes, SIEM permissions, and real storage retention configurations may be required.

## 24. Case study: security event logging on a multi-tenant commerce platform

Suppose a system has:

~~~text
Customer / Employee / Partner
  -> Identity service (MFA, sessions)
  -> API Gateway / Orders API / Support API
  -> Data Classification + DLP + Export service
  -> Retention and Deletion orchestrator
  -> Backup/Restore + KMS
  -> Event collector -> SIEM -> Alerts/Incidents
  -> Event archive / replicas / backup
~~~

Business data includes:

~~~text
customers(customer_id, tenant_id, name, email, phone, address)
orders(order_id, tenant_id, customer_id, status, amount)
support_tickets(ticket_id, tenant_id, customer_id, description)
export_jobs(job_id, requester_ref, purpose_ref, recipient_ref, status)
deletion_cases(case_ref, subject_ref, eligibility, status)
backup_sets(backup_ref, source_snapshot_ref, key_version_ref, state)
~~~

### 24.1. Eight scenarios

**A — Data leakage in error logs.** When an export request is invalid, a developer uses `log.error("Failed: {}", request)`, causing `request.toString()` to include customer email, phone, and bearer token.

**B — Blocked request but wrong status logged.** The DLP scanner detects an upload to personal cloud storage after part of the file has arrived, yet the event sent to the SIEM has `prevented=true`.

**C — Cross-tenant access.** A tenant A user attempts to access a tenant B order; the system returns `404` to avoid enumeration, but emits no security event with reason `CROSS_TENANT_ACCESS`.

**D — Admin privilege change.** The service processes `grantRole` successfully, but the event is lost when the collector is down and there is no outbox.

**E — Data deletion.** Source deletion committed, while vendor copies and the backup restore gate remain pending, yet the dashboard displays `deleted_everywhere`.

**F — Restoring an old backup.** The DR service restores a snapshot taken before a record was deleted, yet only logs `restore_success` when the DB starts without checking the current deletion ledger.

**G — SIEM export and alerts.** A SOC analyst permitted to view Restricted dashboards can download all events across tenants; a webhook alert sends raw matching customer contact details to an out-of-scope chat.

**H — Logging pipeline turned off.** A deployment configuration accidentally stops emitting `kms.key.policy_changed` events; the dashboard shows fewer alerts and operations treats it as evidence of a safer environment.

### 24.2. Practice tasks

1. For A–H, distinguish the **event to record**, allowed data, true outcome, and harm if omitted.
2. Design schemas for `authz.data_access.denied` and `data.export.policy_decision` with trusted actor/tenant.
3. For A, replace request serialization with a typed event DTO and schema allowlist.
4. For B, design `enforcement_stage` and `bytes_sent_status` to separate pre-send and partial transfer.
5. For C, keep the API response from disclosing existence while still emitting an internal event with the exact authorization reason.
6. For D, design a transaction/outbox and event-ID dedup for high-assurance audit.
7. For E, propose an event sequence for per-target deletion and pending states.
8. For F, design restore gate logs prior to cutover, linking backup/policy/deletion ledger.
9. For G, specify field-/tenant-level SIEM access and a minimal alert contract.
10. For H, design source heartbeats, ingestion lag, and event coverage/sequence gap alerts.
11. Write a YAML logging policy including retention, event types, forbidden fields, and criticality tiers.
12. Propose at least 12 tests covering tokens, headers, exceptions, MDC, replay, log forging, SIEM retention, and deleted records.
13. State sufficient evidence to confirm whether an alert is an incident or merely a blocked attempt.
14. Design a process to review new fields when business schemas change.
15. Distinguish **audit integrity**, **log availability**, and **data confidentiality** in storage choices.

### 24.3. Reference solution direction

| Case | Vulnerability | Solution |
|---|---|---|
| **A** | Raw request serialization | Typed allowlist event + test no PII/token |
| **B** | Outcome overstates evidence | Stage-aware results, partial transfer state |
| **C** | Missing authorization evidence | Trusted server event reason; client 404 still hides existence |
| **D** | Audit event lost on collector failure | Durable outbox/retry/dedup, ingestion lag alert |
| **E** | Source delete treated as global delete | Per-target states, backups/vendor pending |
| **F** | DR restore ignores deleted data | Deletion ledger gate and authorized cutover event |
| **G** | SIEM becomes sensitive data lake, alert leaks | RBAC/ABAC, separate export permission, minimal webhooks |
| **H** | Silence goes unobserved | Pipeline health, independent coverage monitoring |

### 24.4. Example reliable event sequence

~~~text
08:00 authn.login.succeeded                actor-ref A
08:01 authz.data_access.denied             actor A / tenant scope B
08:03 data.export.policy_decision          deny, Restricted, recipient unknown
08:03 data.export.denied_before_generation no artifact created
08:10 authz.privilege.grant_requested      approval pending
08:12 authz.privilege.grant_decision       approved case
08:12 authz.privilege.grant_committed      transaction ref
08:12 audit.outbox_committed               durable event ref
08:12 audit.siem_ingested                  same event ID / observed timestamp
~~~

This is only an example sequence. Other systems may use different names but must preserve **semantics and evidence**; customer data does not need to be logged to understand a decision sequence.

## 25. Rollout, quality monitoring, and risk-based improvement

### 25.1. Rollout phases

| Phase | Action | Gate to advance |
|---|---|---|
| Inventory | Identify controls, event producers, and recipients | Data map + owners |
| Schema design | Taxonomy, forbidden/required fields, semantics | Reviewed for purpose/classification |
| Pilot | Deploy minimal events at critical sources | Negative tests show no secret leaks |
| Reliability | Durable transport, retries, gap detection | Clear SLA for critical audit |
| SIEM integration | Rules and access controls | False positives and tenant scoping tested |
| Coverage expansion | Data export, deletion, backup/KMS, cloud | End-to-end correlation available |
| Operate | Retention, alert tuning, incident playbooks | Evidence and lifecycle maintained |
| Continuous review | Schema/source/policy/destination changes | Regression tests re-run |

### 25.2. Quality metrics

| Metric | What it measures | Limitation |
|---|---|---|
| **Critical event coverage** | Share of required control points implemented and tested | Do not infer from log volume |
| **Producer heartbeat coverage** | Services emitting health signals | Heartbeat does not prove every event |
| **Ingestion lag** | Time from occurred to observed/ingested | Clock skew and retries |
| **Drop/queue backlog** | Events lost or delayed in processing | Must break down by criticality |
| **Schema rejection rate** | Events violating the contract | Do not log raw rejected payload |
| **PII/secret-leak test pass rate** | Test suite blocking prohibited data | Does not guarantee untested leaks don't exist |
| **Duplicate event rate** | Retry/dedup behavior | Use stable event IDs |
| **Policy version attribution** | Events carrying decision version | Does not prove policy correctness |
| **Alert precision** | True alerts after triage | Requires ground truth and context |
| **Time to detect/triage** | Responsiveness to risky activity | Do not conflate with response time |
| **Unauthorized SIEM access blocks** | Unauthorized log access/export attempts | Does not prove entire SIEM is secure |
| **Retention/disposition compliance** | Events and copies handled per lifecycle | Holds and backups have exceptions |

### 25.3. Sampling security events

**Diagnostic** or high-volume success events can be sampled by policy if security goals are still met. However, never randomly sample a subset of `admin.granted`, `deletion.approved`, or `kms.key.disabled` and claim complete audit coverage. Events requiring completeness by risk must have durable records; aggregate metrics can support dashboards without storing every raw detail.

### 25.4. Do not optimize by silencing signals

A drop in alerts may reflect better policies, less risky behavior, or **a stopped logging pipeline**. Always monitor heartbeats, event coverage, rule changes, and ingestion health alongside alert counts.

### 25.5. Response when an event is recorded incorrectly

If an event records the wrong actor, resource, or classification, fix the process and create a correction/case event per policy; for integrity-protected audits, do not silently delete history. If the original contains out-of-policy sensitive data, apply dedicated incident/retention/remediation procedures instead of only adding a “correction” while leaving raw data broadly accessible.

## 26. Common mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Logging raw request/response | Customer data/tokens end up in SIEM | Strict allowlist event DTO |
| `log.info(entity)` | `toString()` exposes new fields | Log only refs/action codes |
| Relying only on HTTP status | Policy and scope unknown | Decision fields + trusted context |
| Trusting client-sent `actor_id` | Forged event identity | Server authenticated principal |
| Using email as correlation ID | Links PII across logs | Opaque correlation |
| Treating Base64/hashing as anonymous | Can still be linked/reversed | Classification and retention |
| Logging Authorization/Cookie | Credential disclosure | Strict header denylist/allowlist |
| Logging raw exception messages | PII/secrets in errors | Reviewed reason codes/stack policy |
| Changing event names without versioning | Detection rules break | Schema/taxonomy governance |
| Unbounded free-text `details` | PII slips past schema | Code enums + protected evidence ref |
| Filtering only at SIEM | Raw copy already passed collector | Minimization at producer |
| Log injection via newlines | Forged events/misled parsers | Structured encoding and strict fields |
| Not separating decision and execution | Reports blocked after partial send | Stage-aware outcomes |
| Concluding source DELETE is global | Vendors/backups still hold data | Per-target states |
| Concluding backup uploaded is DR ready | Restore/key chain unverified | Separate restore-test events |
| Letting all analysts view SIEM | Cross-tenant/employee profiling | ABAC/RBAC and purpose |
| SIEM allows full export | Creates uncontrolled copies | Separate export permission and DLP |
| Alerts send matched PII | Chat/ticket becomes sensitive copy | Minimal alert + evidence ref |
| Poor time synchronization | Wrong event ordering | Occurred/observed and clock monitoring |
| Missing event ID | Retries create duplicates | Stable IDs/dedup |
| Collector outage = calm | Observability lost | Independent health/gap monitoring |
| Sampling high-assurance audit | Loss of critical operation evidence | Durable events |
| Arbitrary log modification | Evidence hard to trust | ACL, append-only/integrity verification |
| Hash chain under same edit permissions | Attacker alters both chain/anchor | Trusted checkpoint/independent control |
| Logging raw IP/device indefinitely | Tracking beyond purpose | Retention, access, and minimization |
| Legal hold on logs = keep everything | Excessive retention | Scoped hold/review |
| Disabling logging on workers | Bulk jobs lack audit | Coverage inventory |
| Not testing async MDC | Mixing actors across requests | Context propagation/cleanup tests |
| Not testing format/schema drift | New fields expose PII | Contract regression tests |
| Emitting audit events only on success | Denied attempts invisible | Record appropriate decisions too |
| Not defining a failure policy | Lost events or whole-system outage | Criticality tiers/outbox |
| Counting logs to measure coverage | Silent producer goes undetected | Heartbeats and control-point map |

## 27. Security event logging implementation checklist

- [ ] Inventory of security event sources, controls, assets, and owners exists.
- [ ] Threat model covers unauthorized access, export, DLP, deletion, backup, and KMS.
- [ ] Valid purpose, classification, and retention defined for each event family.
- [ ] Taxonomy and schema versions defined for critical events.
- [ ] Event ID, occurred_at, observed_at, producer identity, and appropriate correlation included.
- [ ] Actor/tenant/resource scope sourced from trusted authorization context.
- [ ] Decision, execution, partial outcome, and verification distinguished.
- [ ] Does not report `blocked_before_send` without enforcement evidence.
- [ ] Does not report `deleted_everywhere` if vendors/backups remain pending.
- [ ] Does not report DR ready if backup has not passed restore tests.
- [ ] Field schema allowlisted; unknown fields rejected/reviewed.
- [ ] Passwords, OTPs, tokens, cookies, raw keys, and credentials never logged.
- [ ] Customer entities, full headers, and request/response bodies not logged by default.
- [ ] PII/secrets in exceptions, SQL parameters, and query strings controlled.
- [ ] Opaque refs also governed as linkable data.
- [ ] Event builders use typed DTOs, not arbitrary free-text maps.
- [ ] Encoding protects against log forging/control-character injection.
- [ ] Tested for JSON/UTF-8/newline and parser errors.
- [ ] MDC/trace context cleaned up/propagated properly across thread/reactive boundaries.
- [ ] OpenTelemetry attributes/baggage do not propagate PII out of policy.
- [ ] Producer/collector have authentication and encrypted transport.
- [ ] Local buffers, outbox, retries, and collector backpressure have protective designs.
- [ ] High-assurance audits have durability and are not arbitrarily sampled.
- [ ] Event ID and dedup semantics prevent retries from creating false events.
- [ ] Ingestion lag, heartbeats, source coverage, and gap alerts exist.
- [ ] Append-only/integrity/trusted checkpoint controls applied when needed.
- [ ] SIEM access separates roles/tenants/purposes and restricts underlying exports.
- [ ] Alerts/tickets/webhooks carry minimal fields, no raw matched data.
- [ ] Protected evidence store separated from general security logs.
- [ ] Scoped event retention, legal holds, and deletion reviews in place.
- [ ] SIEM indexes, archives, backups, and exported reports inventoried.
- [ ] SIEM encryption not treated as a substitute for minimization or retention.
- [ ] Incident playbook exists for compromised producer logging or collector.
- [ ] Regression tests cover event taxonomy, schema, and source field changes.
- [ ] Test suite covers synthetic tokens, PII, cross-tenant, log injection, MDC, and SIEM access.
- [ ] Monitoring events distinguished from legally admissible evidence per process.
- [ ] Owner review triggered when adding producers, vendors, alert webhooks, or retention rules.

## 28. Summary

A security event is only valuable when it helps **accurately explain a security action and the certainty of its outcome** without creating new sensitive data beyond purpose. The system should follow this sequence:

~~~text
Identify important control decisions
  -> define trusted actor/action/resource/policy/outcome
  -> allowlist minimal event fields
  -> encode and emit safely
  -> authenticate, deliver and verify integrity
  -> detect/triage with minimal alerts
  -> restrict access, retain appropriately, reconcile copies
  -> test coverage and react to logging failures
~~~

**Key takeaway:** *Security event logging* is not “log everything to investigate later”, but rather **recording the right events, with accurate semantics, from trusted sources, with sufficient evidence and minimal data**. Events covering authorization, DLP, export, retention, hard delete, backup, and KMS must distinguish **request, decision, execution result, and verification scope**. Logs, traces, SIEMs, alerts, and log backups are all **data copies that must be classified, protected, access-restricted, and managed for retention/deletion** throughout their entire lifecycle.
