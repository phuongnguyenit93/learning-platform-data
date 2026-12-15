# Policy violation: detecting, classifying, and handling data protection policy violations

A **policy violation** in data governance is a situation where **an actual action, an existing state, or a control obligation** fails to conform to approved classification, minimization, purpose limitation, access, sharing, retention, deletion, or copy-protection policies. A violation may involve **raw contact data being sent to an unauthorized consumer**, tokens written to logs, exports containing fields outside an allowlist, expired retention, deleted data reappearing after a restore, labels downgraded without approval, or a PEP no longer enforcing policy. **Not every alert is a proven violation**, and **not every blocked request means a leak has occurred**.

This lesson belongs to the **Monitoring** chapter of the `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION` service, where learners design data classification and minimization policies covering **inventory, sensitivity labels, processing and sharing purposes, masking, collection limits, retention, data deletion, log protection, copies, and test data across the entire lifecycle**. In that context, violation monitoring serves as the bridge between **declared policy** and **actually executed controls**. The system must not merely observe "how many requests were denied" but also know **which data, at what point in time and version, within which scope, who is authorized to do what, the actual outcome, copies, and downstream impact**.

> **Principle:** Monitoring does not replace enforcement. A policy engine returning `DENY` while an API still sends a raw response is a **control bypass / actual violation**, not a success just because the `deny_total` counter increased. Conversely, 100 blocked requests may indicate **the policy is being enforced properly**, which is not sufficient evidence to conclude that data was exposed 100 times. Confirming a violation must rely on **trusted-source evidence, decision context, and observability**, while never copying raw PII or secrets into findings, logs, or tickets.

**Learning objectives:** Distinguish among policy breach, suspicious attempt, drift, coverage gap, and incident; build a violation taxonomy across classification/purpose/access/export/retention/deletion/backup/CI/third-party; identify policy intent, enforcement obligations, and signals; design a data-minimized detection pipeline bound by label/policy/data contract version; correlate telemetry, lineage, and copies; compute risk/severity/confidence conditionally; perform triage–contain–remediate–verify; govern exceptions/false positives/false negatives; author YAML policies, JSON findings, SQL registries, Java/Spring Boot pseudocode, and Mermaid diagrams; design negative tests, case studies, and operational checklists.

**Scope limits:** Policy names, figures, environments, timestamps, SQL/YAML/Java snippets, events, and alert levels in this lesson are **educational examples**, not legal policy or production-ready syntax deployable verbatim for any specific DLP/SIEM/CASB/EDR/broker/KMS. An alert by itself does not determine whether conduct violates a law or must be reported to any regulator; that requires competent authorities, appropriate evidence, and applicable obligations. This step produces STEP_4 technical documentation only and **does not yet constitute STEP 6 specialist Content QA**.

## 1. Defining violation actions, states, and obligations

A policy violation can manifest in three forms, each requiring different measurement:

1. **Action violation:** An action contrary to policy is executed—for example, `EXPORT_RAW` from tenant A to an unapproved partner B.
2. **State violation:** A resource resides in a non-compliant state—for example, object storage holding a Restricted file under a public-read ACL or an old export still active after expiry.
3. **Obligation violation:** An action may be conditionally permitted, but a **mandatory condition** is not enforced—for example, an API returns a role-masked view without recording the mandatory audit trail, or a download lacks a recipient-bound TTL.

Policies can specify **what must not be done**, **what may only be done when conditions are met**, and **what must be completed after a trigger**. Therefore, monitoring needs **real-time action checks**, **periodic state checks**, and **deadline/lifecycle reconciliation**.

### Example of differences

An employee attempts to download unauthorized contact details:

- If the API returns `DENY` and no sensitive bytes reach the client: **blocked unauthorized attempt**, requiring intent/frequency analysis, but not proof of a leak.
- If the API logs `DENY` in policy logs while a proxy still returned the body: **enforcement bypass** with exposure requiring investigation.
- If the API returns `PERMIT` due to misconfigured permissions or a stale label and serves the raw body: **possible authorization/configuration violation**—inspect rules, identity, and what data was actually delivered.
- If a user receives `PERMIT` for shipment fulfillment yet downloads all contacts via bulk export: a **purpose/volume/scope violation** may occur even though basic RBAC permits access.
- If logs fail to record the action: **observability gap**—do not conclude there was no violation.

## 2. Distinguishing detection states

| State / detection | What is known | What must not be inferred |
| --- | --- | --- |
| **Policy-compliant action** | Permissions and obligations were checked within scope. | That no violation occurred via another path or afterward. |
| **Prevented violation / blocked attempt** | The PEP blocked an invalid action. | That data leaked externally. |
| **Suspected violation** | Signals suggest behavior inconsistent with policy. | Verified incident or statutory breach. |
| **Confirmed control violation** | Evidence exists of a rule/obligation breach under a clear policy version. | That all recipients, copies, or impacts are already known. |
| **Confirmed exposure** | Evidence exists that data reached an unauthorized party or became publicly accessible. | That the recipient used or exfiltrated it if no evidence exists. |
| **Policy configuration drift** | PEP/IAM/retention/config differs from the approved baseline. | That exploitation has occurred. |
| **Classification/data contract drift** | Field/label/schema/version no longer align. | That data is always accessed improperly. |
| **Coverage gap** | Unable to observe a data path, role, or region. | That "0 findings" means everything is clean. |
| **False positive** | An alert after review is not the corresponding violation. | That all telemetry of the same type should be permanently dropped. |
| **Accepted exception** | An approved exception with scope, time window, and owner. | That the data automatically becomes Public or other obligations disappear. |
| **Security/privacy incident** | An incident response workflow is triggered based on impact and evidence. | That every policy violation is a reportable breach. |

**Do not mix counters:** `blocked_attempts`, `confirmed_violations`, `actual_exposures`, `coverage_gaps`, and `incidents` carry distinct meanings. Using a single "violation count" can both overstate risk and mask an actual bypass.

## 3. Policy decision model: who, doing what, on which data, and why?

A data protection decision typically depends on multiple factors:

| Component | Question | Example |
| --- | --- | --- |
| `subject` | Is the user/service/role identity authenticated? | `shipping_worker_scoped`. |
| `action` | What is the specific operation? | `VIEW_MASKED`, `EXPORT_RAW`, `DELETE_FIELD`. |
| `resource` | Which asset, field, record, tenant, and version? | `orders.delivery_phone`, tenant A. |
| `classification` | What sensitivity and data category? | `RESTRICTED / PERSONAL_CONTACT`. |
| `purpose` | What is the approved purpose, and is it still valid? | `SHIPMENT_FULFILLMENT`. |
| `recipient` | Which consumer, processor, or region? | Authorized carrier integration. |
| `context` | Time conditions, case assignment, approval, device, network? | Active shipment/task. |
| `policy_version` | Which policy version governed at action time? | `data_policy_v8`. |
| `obligations` | Mask, encrypt, audit, TTL, watermark, allowed fields? | No raw field in support export. |
| `observed_outcome` | What actually happened: permit/deny/deliver/persist/delete? | Raw response served. |
| `evidence_provenance` | Which PEP or trust source emitted the signal? | API gateway + export registry. |

Conditions for a **confirmed violation within observed scope** can be expressed as:

```text
approved_policy_decision = DENY
observed_controlled_action = EXECUTED
AND trusted evidence matches the same actor/action/resource/version
=> candidate CONFIRMED_CONTROL_VIOLATION (subject to evidence review)

approved_policy_decision = PERMIT_WITH_OBLIGATION(mask_phone)
observed_output_in_scope = RAW_PHONE_PRESENT
=> candidate OBLIGATION_VIOLATION / possible exposure

approved_policy_decision = DENY
observed_controlled_action = BLOCKED_NO_DATA_DELIVERED
=> PREVENTED_ATTEMPT, not proof of leak

no observed event because source telemetry unavailable
=> UNKNOWN_COVERAGE, not compliant
```

**A single deny event does not prove response bytes were actually blocked** if the system has multiple gateways, caches, or streaming paths. One must check the **enforcement point** that governs the outcome and combine test, network, and recipient evidence when determining exposure.

## 4. Policy intent, control binding, and effective behavior must be three layers

A YAML file in Git stating "partners must not export phone" does not guarantee the live product has rules at the API, broker, warehouse, SaaS export, or signed link layers.

```mermaid
flowchart LR
    GOV[("Approved taxonomy / data catalog / policy versions")] --> COMP["Policy compiler / binding registry"]
    COMP --> AP["API/authorization PEP"]
    COMP --> DB["DB/RLS/column projection PEP"]
    COMP --> EVT["Event producer/broker/consumer PEP"]
    COMP --> EXP["Export/share/download PEP"]
    COMP --> LIFE["Retention/deletion/restore workflows"]
    AP --> OBS["Trusted minimal decision events"]
    DB --> OBS
    EVT --> OBS
    EXP --> OBS
    LIFE --> OBS
    OBS --> DET["Policy violation correlator"]
    GOV --> DET
    DET --> CASE["Finding / triage / incident response"]
    CASE --> FIX["Remediation and effective verification"]
    FIX --> GOV
```

**Three verification tiers:**

1. **Policy intent:** Which taxonomy, category, owner, purpose, rule, and exception version was approved?
2. **Policy deployment/binding:** Is the real rule configured on the right PEP/target, version, and scope?
3. **Effective behavior:** When the action occurs, is it actually blocked or processed with obligations? Are there tests proving it?

If tier 2 is not applied or a PEP omits a protocol, **the policy exists on paper but has no effect**. If tier 3 lacks telemetry, one must not conclude compliance solely from deployment status.

## 5. Taxonomy of policies that can be violated in the module

| Policy domain | Violation scenario | Signals to collect |
| --- | --- | --- |
| **Classification** | Restricted data labeled as Internal/Public. | Schema/label/decision mismatch, source lineage. |
| **Purpose limitation** | Using delivery contact data for unapproved marketing. | Actor, action, purpose assignment, recipient contract. |
| **Data minimization** | `SELECT *` or event serializing an entire entity. | Output schema/field set, allowlist diff, byte-level synthetic tests. |
| **Access/authorization** | Support role has raw phone access outside assigned cases. | Effective IAM, scoped view, access tests. |
| **Masking/redaction** | UI masks data while API/download returns raw values. | Final network/export bytes + output policy. |
| **External sharing** | Report sent to an unapproved partner/account/region. | Share/export event, recipient/geo/version refs. |
| **DLP/egress** | Raw PII sent via email/webhook/chat to an unauthorized destination. | DLP findings + authorization/context. |
| **Retention** | Logs/exports remain past approved deadline with no hold. | Trigger, target copy, policy version, effective state. |
| **Deletion** | DELETE at source while warehouse/index ignores it. | Deletion ledger, per-target apply status. |
| **Backup/restore** | Old snapshot re-serves previously deleted fields. | Restore watermark, restricted serving tests. |
| **Logging/telemetry** | Error handler logs secrets/PII into SIEM. | Synthetic canary marker, logger/export manifest. |
| **Testing/CI** | Production-derived fixture uploaded publicly. | Fixture provenance, artifact paths/ACL, content classification. |
| **Third-party** | Vendor continues ingesting after offboarding or subprocessor retains prohibited copy. | Connector/IAM/sync telemetry and disposition evidence. |
| **Encryption/key management** | Consumer holds cross-tenant decrypt rights beyond purpose. | Effective KMS grants, access/decrypt audit. |
| **Data residency** | Mirror/report replicated to an unapproved region. | Target account/region/provider and copy inventory. |
| **Exception governance** | Expired break-glass stays active; actor self-approves downgrade. | Grant version, expiry, approval chain. |
| **Incident obligations** | Confirmed violation has overdue evidence or containment actions. | Workflow state, owner, response SLO, and blockers. |

A single event can violate **multiple policies** simultaneously, yet separate disconnected incidents should not be opened for the **same root cause/copy**, which causes duplicate remediation and distorts metrics. Use multi-rule findings sharing a common root cause and source asset.

## 6. Sensitivity alone does not determine severity

Separate these dimensions:

- **Policy severity/criticality:** Which rule was violated? Is there a hard gate for secrets, children's data, or legal holds?
- **Data sensitivity/category:** PUBLIC/INTERNAL/CONFIDENTIAL/RESTRICTED, linkability, secret lifetime.
- **Actual exposure:** Was a raw copy delivered/downloaded, or was it a denied attempt?
- **Recipient/actor:** Internal need-to-know, unapproved employee, external SaaS, public link, anonymous access.
- **Volume/scale:** Fields, records, tenants, time windows—while avoiding counts that expose rare subjects.
- **Duration:** How long has the misconfiguration stayed active, and until when did copies exist?
- **Exploitability/compensating controls:** Are resource grants and key access actually broadened?
- **Confidence/evidence:** Observation vs inference, sensor coverage, and source trustworthiness.
- **Regulatory/contractual context:** Only when verified against applicable jurisdiction/obligations; do not fabricate legal duties.
- **Recovery/lifecycle:** Did deletion/revocation take effect? Is there replay/backup/recipient residual risk?

**High severity does not imply high confidence.** A detector spotting a live-token pattern in a report without verifying whether it is a real credential should be treated as a **high-priority investigation / suspected exposure**, not asserted as a confirmed compromise. Conversely, a verified public-read object containing a Restricted file—even a single object—may require rapid containment.

## 7. Minimal telemetry and the risk of monitoring becoming a PII store

A monitoring pipeline should store **decision and action metadata**, not full requests/responses, raw customer fields, or DLP match samples inside the SIEM.

### Recommended fields to consider

| Field | Meaning | Notes |
| --- | --- | --- |
| `event_ref`/`trace_ref` | Correlates events and supports idempotency. | Opaque; trace IDs can still link profiles. |
| `observed_at`, `event_time` | Distinguishes occurrence time from receipt time. | Do not decide staleness solely by wall clock. |
| `emitter_identity_ref` | PEP/sensor emitting telemetry. | Authenticate emitter to prevent spoof/replay. |
| `asset_ref`/`resource_version_ref` | Asset/field or copy where the rule applies. | Do not embed raw email or PII-bearing paths. |
| `tenant_scope_ref` | Source-verified tenant scope. | Self-declared tokens/claims are not authoritative. |
| `actor_ref`, `action` | Who performed what action. | Audit needs ACL/retention; may be linkable. |
| `classification_ref`, `category_code` | Data label/categorization. | Bound to schema/content version. |
| `purpose_ref`, `recipient_ref` | Purpose and recipient. | Never use raw recipient email when opaque IDs exist. |
| `policy_ref`/`decision_ref` | Policy version and decision. | Must capture effective policy at action time. |
| `expected_obligations` | Controls/conditions to enforce. | Log codes/refs, not full policies containing secrets. |
| `observed_outcome` | BLOCKED, DELIVERED, STORED, DELETED, PARTIAL. | Not merely a boolean success flag. |
| `evidence_ref`/`coverage_ref` | Provenance, scope, and gaps. | Restrict access to evidence independently. |
| `exception_ref` | JIT override/approval if present. | Verify active expiry/authority/scope. |
| `rule_version`, `detector_version` | Reproduce findings. | Version changes can introduce drift. |

### Sample event without raw PII

```json
{
  "event_kind": "DATA_POLICY_ACTION_OBSERVED",
  "event_ref": "audit_demo_019",
  "emitter_identity_ref": "trusted_export_gateway",
  "event_time": "2026-11-30T09:00:00Z",
  "asset_ref": "orders_delivery_contact_demo",
  "asset_version_ref": "orders_schema_v23",
  "tenant_scope_ref": "tenant_opaque_a",
  "actor_ref": "reporting_workload_demo",
  "action": "EXPORT",
  "recipient_ref": "unapproved_destination_demo",
  "purpose_ref": "MONTHLY_SALES_REPORTING",
  "classification_ref": "restricted_personal_contact_v5",
  "policy_ref": "data_sharing_policy_v8",
  "decision_ref": "decision_demo_71",
  "expected_decision": "DENY",
  "observed_outcome": "DELIVERED",
  "evidence_ref": "restricted_verification_ref_019",
  "coverage_ref": "export_gateway_full_scope_v4",
  "raw_personal_values_logged": false
}
```

**Log only approved fields.** Even opaque values such as `actor_ref`, `tenant_scope_ref`, and `resource_ref` can be **pseudonymous/linkable** and require access controls and retention limits. Never place subject IDs into high-cardinality metrics labels; use counters grouped by rule, asset class, and status at an appropriate aggregation level.

## 8. Event sources and sensor trustworthiness

| Source | What it can tell you | Limitations |
| --- | --- | --- |
| **API authorization PEP** | Decision prior to request/field view/export. | Cannot guarantee downstream caches/plugins do not bypass it. |
| **Reverse proxy/gateway** | Response status, route, content policy signal. | Body sampling risks storing PII; streaming/trailers are complex. |
| **Database audit/IAM scan** | Query privileges, table/column grants, raw access. | RLS, owner/superuser, FDW, and read replicas must be checked separately. |
| **Object storage access/audit** | Grants, public exposure, object read/download. | Versioning, edge caches, and offline downloads differ. |
| **Broker/consumer PEP** | Publish/consume policy, consumer scope, schema. | Broker ACLs rarely understand per-record field labels. |
| **DLP/CASB/egress sensors** | Content-like signals per channel. | False positives/negatives; encrypted or unsupported content. |
| **CI/test artifact scanner** | Candidate secrets/PII in reports/images/caches. | Hidden files, image layers, and historical downloads. |
| **Retention/deletion service** | Decision, request, per-target disposition. | API ACK does not guarantee global erasure. |
| **Data catalog/label registry** | Approved categories, owner, schema/data contract. | Labels can be stale, mis-sourced, or undeployed. |
| **KMS/IAM** | Grant/decrypt/role changes and effective tests. | A decrypt event does not prove data was exported. |
| **Vendor/subprocessor attestations** | Contracted action/retention scope. | Not necessarily independent proof of every copy. |
| **Restore/replay tests** | Whether restricted data reappears. | Covers only the measured test paths. |

**Any sensor privileged to inspect sensitive data is itself a monitored target.** A DLP scanner left in debug mode that writes raw match samples into tickets can create a brand-new policy violation.

## 9. Detector architecture: from trusted events to contextual findings

```mermaid
flowchart TD
    PEP["API/DB/broker/export/retention PEP telemetry"] --> ING["Authenticated minimal telemetry ingest"]
    SCAN["Bounded DLP/copy/schema scanners"] --> ING
    CAT[("Approved policy + labels + contracts")] --> JOIN["Temporal/versioned policy join"]
    LIFE[("Retention/hold/deletion ledger")] --> JOIN
    EXC[("Time-scoped exceptions")] --> JOIN
    ING --> NORM["Validate schema / provenance / dedupe"]
    NORM --> JOIN
    JOIN --> EVAL["Rule checks: expected vs actual/obligations"]
    EVAL --> EVID["Evidence + confidence + coverage assessment"]
    EVID --> FIND[("Finding registry / case correlation")]
    FIND --> TRI["Triage / contain / remediation"]
    TRI --> TEST["Effective access/copy/lifecycle tests"]
    TEST --> CLOSE["Verified closure and residual owners"]
    CLOSE --> CAT
```

### Minimal functions

1. **Authenticate emitter** before accepting an event as evidence; never trust client-supplied custom `policy_id` values.
2. **Normalize** event type, timestamp, action, asset, tenant, actor, recipient, and policy versions.
3. **Check idempotency/replay** using event refs and digests to avoid double-counting.
4. **Perform point-in-time joins** with labels, policies, permissions, business purposes, and exceptions **at action time**, while also checking current state.
5. **Evaluate obligations**, including required masking, encryption, audit, export projections, and retention/hold rules.
6. **Capture provenance/coverage**, distinguishing full observation, partial observation, and unobservable scope.
7. **Correlate** findings by root asset, data flow, recipient, trigger, and incident.
8. **Triage and respond** based on severity and confidence; feed lessons back to policy, PEP, and owners.
9. **Reconciliation jobs** detect drift and copies that generate no stream events, avoiding stream-only blind spots.
10. **Privacy by design**: allowlisted event schemas, metadata-only evidence, strict access, bounded retention, and feedback-loop prevention.

## 10. Cross-system correlation: matching rule IDs alone is insufficient

A sensitive export may traverse **API -> object storage -> signed link -> partner download -> warehouse**. Events on each system use different identifiers; to know whether data truly left the trust boundary, monitoring relies on authorized **mapping/lineage**.

| Milestone | Evidence | Meaning |
| --- | --- | --- |
| `EXPORT_REQUESTED` | API actor/action/purpose/tenant. | Request occurred; does not prove a file was created. |
| `AUTHZ_DECISION_DENY` | Policy engine decision/version. | Should not have been exported. |
| `OBJECT_CREATED` | Trusted export pipeline, object/copy version. | A copy exists in storage. |
| `DOWNLOAD_GRANT_CREATED` | Recipient/expiry/scope. | Access to a retrieval path was granted. |
| `OBJECT_READ_SUCCEEDED` | Storage access audit. | Read occurred within log coverage; does not confirm whether external party saved offline copies. |
| `THIRD_PARTY_ACK` | Destination per contract/protocol. | Acceptance recorded; content/usage needs further proof. |
| `OBJECT_DELETED` | Provider result/readback. | Applies only to the checked target; backups and downloads remain to be evaluated. |

A `decision_ref` from the policy engine **must join to actual execution** in the data plane or test verifications. If the policy returned DENY without a corresponding egress audit because an export route is uninstrumented, the finding represents an **unknown bypass risk**, not a confirmed delivery.

### Prevent correlation IDs from creating leaks

Use **domain-scoped opaque IDs** with access-restricted mapping tables and bounded retention. Avoid embedding raw emails or order numbers into span attributes or reusing a single stable customer ID across every vendor, which turns monitoring into a cross-context tracking system.

## 11. Event-driven, scheduled, and on-demand detection

| Check mode | Detects well | Weaknesses |
| --- | --- | --- |
| **Real-time PEP event** | Unauthorized attempts, payload/recipient decisions, bypass signals. | Missing sensors and delivery lag. |
| **Scheduled inventory reconcile** | Stale public ACLs, orphaned grants, export TTL/retention drift. | Gaps between scans, privilege cost, and performance impact. |
| **Change-triggered checks** | Schema/label/role changes, new connectors/topics/regions. | No triggers for backdoors or legacy systems. |
| **Time-based deadline checks** | Retention/delete SLAs, exception expiry, holds. | Requires trusted triggers/clocks and holiday/business logic. |
| **Synthetic canary tests** | Proves unauthorized export/view is denied and masking works. | Exercises only selected paths and cases. |
| **Incident/manual investigation** | Emerging unknown patterns, vendor attestations. | A single case cannot extrapolate to full coverage. |
| **Restore/replay drills** | Verifies deleted fields do not resurrect across snapshots/copies. | Tests do not prove every production backup is verified. |
| **Third-party evidence reconciliation** | Contracted deletion/export requests, residual copies. | Vendor-only evidence/coverage may be indirect. |

**Monitoring is not merely SIEM ingestion.** For retention and deletion, event sources require **deadline state, per-target copy inventories, and periodic effective checks**; a single `DELETE_REQUESTED` message never proves a target erased the data.

## 12. Event time, processing time, policy version, and effective obligations

Events can arrive late or out of order. For example:

```text
T0: Policy v7 permits Support role to read masked phone.
T1: Policy v8 revokes raw export permission.
T2: Export occurs under an obsolete v7 PEP deployment.
T3: Sensor event from T2 reaches detector after v9 is active.
T4: Emergency exception v9 is approved for different record/tenant.
```

If the detector joins every event against **current policy v9**, it will produce wrong conclusions. You need:

- **Event effective time** from trusted clocks within acceptable skew bounds.
- **Policy history** with versions, effective-from/until windows, approvals, and issuers.
- **Data classification/schema version** at event time (both source and derived assets).
- **Point-in-time exceptions**, scoped to actor/action/resource/recipient/expiry; never apply T4 exception retroactively to T2.
- **Observed PEP deployment version**, distinguishing it from approved policy intent.
- **Current restrictions/deletion ledger** when evaluating replay/restore and ongoing exposure impact.
- **Out-of-order handling**, replay safety, deduplication, and window closure.
- **Version conflicts** routed to review; never assign severity 0 when versions are missing.

**Distinguish past from present:** An action at T2 may have violated policy as of T2; even if v9 now permits something similar, do not erase historical incidents or assume consequences vanished. Conversely, a valid historical snapshot must not re-serve data deleted under current restrictions.

## 13. Signs of missing instrumentation and honest coverage reporting

A **0 violations** dashboard can happen because:

- A new broker or DB region is not enumerated by collectors.
- Scanner IAM only reads tenant A and skips tenant B.
- The DLP parser cannot read scanned PDFs, encrypted ZIPs, or custom Protobuf payloads.
- A raw Kafka consumer bypasses the shared authorization library.
- A new export service emits no telemetry or emits a different schema.
- CI artifact uploaders or third-party SaaS platforms lack connectors.
- Log sampling drops rare but critical events.
- Policy versions mismatch or fail to join due to renamed resources.
- Large clock skew drops events outside processing windows.
- Excessive rate or queue backlog causes batch ingestion failures.
- Sensor outages fail silently instead of reporting `UNKNOWN`.
- Telemetry is filtered by security/retention rules while the coverage dashboard still reports 100%.

### Required coverage model

```text
asset inventory denominator:
  eligible_assets_by_category_and_region
  observed_assets_with_trusted_sensors
  excluded_assets_with_approved_justification
  unobservable_assets_with_owner_and_deadline

event-path denominator:
  known producers/actions/PEPs
  emitting and validated telemetry paths
  bypassable or unsupported paths
  missing-data and ingest-gap periods

finding counts alone cannot provide coverage denominators.
```

**Never turn missing evidence into compliance.** If a collector cannot inspect data in a SaaS tool, report `UNKNOWN/UNOBSERVABLE` with an owner, compensating steps, and review date. When a sensor fails, policy may require raising **secure degraded controls** (temporarily restricting raw exports) rather than unconditionally allowing raw traffic.

## 14. Scoping hard-deny, policy obligations, and monitoring-only rules

Not every rule uses the same mechanism. Without knowing a rule's category, alert handling becomes inconsistent.

| Rule type | Meaning | When non-compliance is detected |
| --- | --- | --- |
| **Mandatory deny** | Action is forbidden, e.g., public raw Restricted export. | Block at PEP; if delivery occurred, triage exposure immediately. |
| **Conditional permit** | Allowed only when actor/fields/purpose and obligations are valid. | Verify each obligation; never treat PERMIT as exempt from checks. |
| **Mandatory duty** | Must perform an action after a trigger, e.g., delete after retention due. | Track by deadline and per target; check holds/exceptions. |
| **Risk-review rule** | Requires human review without asserting an absolute ban. | Emit `REVIEW_REQUIRED` finding; do not auto-label as breach. |
| **Monitoring-only detector** | Flags anomalies or changes lacking a formal policy rule. | Raise suspected alert; verify policy and data context. |
| **Approved exception** | Override with owner/scope/time/authority. | Valid only for exact actor/action/resource/purpose/expiry; auditing remains mandatory. |
| **Emergency break-glass** | Temporary grant tied to an incident/workflow. | JIT, expiry, reviewer, justification, and mandatory post-use audit. |

For instance, "a recently shipped order had 1,000 rows downloaded" may be an **anomaly** without being a proven policy violation if no scope limit or purpose context exists yet. Bind detectors to a **policy ID/version and violation condition**; if missing, emit a risk finding for the data owner to review.

## 15. Policy-as-code: monitoring rules backed by trusted sources

The YAML sample below is a **policy design illustration**, not a direct configuration for SIEM, OPA/Rego, Spring Security, Kafka, or Prometheus. Each rule requires a corresponding PEP and authoritative signal source.

```yaml
data_policy_violation_monitoring:
  policy_ref: data_monitoring_v6
  state: APPROVED
  service: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
  governance_owner_ref: team_data_security

  sources_of_truth:
    classification_registry_ref: approved_field_labels
    purpose_registry_ref: approved_processing_purposes
    retention_registry_ref: approved_record_type_retention
    deletion_ledger_ref: trusted_restriction_versions
    iam_registry_ref: effective_grant_inventory
    exception_registry_ref: scoped_and_approved_exceptions
    copy_catalog_ref: known_data_copies_and_recipients

  telemetry:
    signed_or_authenticated_emitters_required: true
    raw_payload_capture_default: DENY
    raw_pii_or_live_secrets_in_metrics: DENY
    allowlisted_event_schema: true
    policy_and_asset_version_required: true
    missing_sensor: UNKNOWN_COVERAGE
    missing_policy_at_event_time: REVIEW_REQUIRED
    event_dedup_by_ref_and_emitter: true

  violation_rules:
    - rule_ref: raw_restricted_export_to_unapproved_recipient_v3
      policy_type: MANDATORY_DENY
      target_action: EXPORT_RAW
      data_category: PERSONAL_CONTACT
      sensitivity_minimum: RESTRICTED
      require:
        - trusted_subject_and_tenant
        - allowed_export_action
        - approved_recipient_and_purpose
        - approved_schema_and_field_projection
      expected_when_unapproved: DENY
      observed_violation_signal: DELIVERED
      evidence_required:
        - authoritative_policy_decision_at_event_time
        - trusted_export_target_copy_event
      response: CONTAIN_AND_INVESTIGATE

    - rule_ref: contact_redaction_obligation_v2
      policy_type: CONDITIONAL_PERMIT
      target_action: SUPPORT_VIEW
      require_obligation: MASK_CONTACT
      violation_signal: RAW_CONTACT_PRESENT_IN_APPROVED_TEST
      evidence_required:
        - approved_output_schema
        - synthetic_end_to_end_response_verification
      response: FIX_PROJECTION_AND_REVERIFY

    - rule_ref: event_schema_drift_v2
      policy_type: REVIEW_REQUIRED
      target_action: PUBLISH_EVENT
      signal: UNKNOWN_OR_UNAPPROVED_FIELD_ADDED
      response: RESTRICT_NEW_SCHEMA_AND_REVIEW

    - rule_ref: contact_retention_missed_v4
      policy_type: MANDATORY_DUTY
      target_action: RETENTION_DISPOSITION
      deadline_ref: record_type_policy_trigger_and_due_state
      hold_check: REQUIRED
      targets:
        - source_database
        - approved_warehouse_copies
        - object_exports
        - search_and_cache
      signal: DUE_AND_NO_VERIFIED_DISPOSITION
      response: TARGET_SCOPED_RECONCILIATION

    - rule_ref: deleted_contact_resurrection_v2
      policy_type: MANDATORY_DENY
      target_action: RESTORE_OR_REPLAY
      signal: STALE_DATA_REAPPEARED_AFTER_RESTRICTION_WATERMARK
      response: QUARANTINE_TARGET_AND_RECONCILE

    - rule_ref: restricted_data_in_logs_v3
      policy_type: MANDATORY_DENY
      target_action: LOG_OR_TRACE_CONTENT
      signal: APPROVED_SYNTHETIC_SECRET_OR_PII_CANARY_DETECTED
      response: STOP_LOG_SOURCE_AND_CLEAN_COPIES

  exceptions:
    issuer_must_be_independent: true
    valid_scope_required:
      - actor
      - action
      - data_category
      - asset_or_record
      - purpose
      - recipient
      - time_window
    expired_exception: NOT_APPLICABLE
    deny_rule_override_requires_separate_authority: true

  alerts:
    deduplicate_by:
      - root_asset_ref
      - policy_rule_ref
      - effective_resource_version
      - recipient_scope_ref
    correlate_copy_lineage: true
    avoid_raw_values_in_tickets: true
    require_confidence_and_coverage: true

  closure:
    require_effective_control_tests: true
    require_per_copy_reconciliation_if_data_delivered: true
    unknown_targets_have_owner_and_due_date: true
    do_not_mark_global_erasure_from_provider_ack: true
```

**Keep distinct** approved policy sources, detector rules, and enforcement points. A rule `observed_violation_signal: DELIVERED` cannot confirm anything if the export service emits no trustworthy `DELIVERED` signal; report a gap rather than fabricating evidence.

## 16. Finding event schema: evidence, certainty, and limits

A finding should record **what the detector believes, what evidence supports it, what remains unverified, and what action is needed**.

```json
{
  "finding_ref": "finding_demo_083",
  "status": "TRIAGE_REQUIRED",
  "rule_ref": "raw_restricted_export_to_unapproved_recipient_v3",
  "policy_ref": "data_monitoring_v6",
  "effective_policy_version_ref": "sharing_policy_v8",
  "event_ref": "audit_demo_019",
  "resource": {
    "asset_ref": "orders_delivery_contact_demo",
    "asset_version_ref": "orders_schema_v23",
    "tenant_scope_ref": "tenant_opaque_a",
    "data_category": "PERSONAL_CONTACT",
    "sensitivity": "RESTRICTED"
  },
  "observed": {
    "action": "EXPORT_RAW",
    "outcome": "DELIVERED",
    "recipient_ref": "unapproved_destination_demo",
    "purpose_ref": "MONTHLY_SALES_REPORTING"
  },
  "expected": {
    "decision": "DENY",
    "obligations_ref": "no_raw_contact_export_v2"
  },
  "assessment": {
    "signal_type": "CONTROL_MISMATCH",
    "confidence": "HIGH_IF_PROVENANCE_VALID",
    "severity": "UNDER_TRIAGE",
    "coverage": "SCOPED_EXPORT_GATEWAY",
    "confirmed_exposure": false
  },
  "evidence_refs": [
    "trusted_policy_decision_event_demo",
    "trusted_export_gateway_delivery_demo"
  ],
  "dedup_root_ref": "lineage_group_demo_017",
  "owner_ref": "data_security_response",
  "raw_payload_in_finding": false
}
```

**Note:** In this example, despite a delivery signal, `confirmed_exposure: false` reflects triage state prior to verifying **source authenticity, actual bytes/destination, and scope**; it does not deny that the signal is serious. After investigation, update status and severity from verified evidence. Avoid automatically filing a "customer data leaked" case from a single regex match.

### Findings should reference, not duplicate, raw evidence

If an original screenshot or file is genuinely needed for forensic investigation, keep it in a **restricted evidence store** with JIT access, approvals, retention limits, and chain of custody. Routine findings should store only **opaque evidence refs, artifact hashes/versions, and evidence types**, never attaching full rows, secrets, or tokens to ticketing systems.

## 17. Stateful and exception-aware detection rule model

A detector receiving an `EXPORT_RAW` event should evaluate in sequence:

1. **Does the event come from a trusted source with valid schema and clock?** If not, suspect telemetry spoofing or corruption.
2. **Do the asset and field carry version-matched classification and purpose?** If unknown, flag for review rather than assuming Public.
3. **Which policy version was effective when the action occurred?** Never blindly join to the current rule.
4. **Is there an approved exception matching the exact actor, action, asset, tenant, recipient, and time?**
5. **What are the expected decision and obligations?** Deny, PermitWithMask, PermitWithAudit, TimeBoundRetention, etc.
6. **Where is the observed outcome proven?** Request, decision, delivery, persistence, or cleanup.
7. **Was there actual unauthorized access or only a denied attempt?**
8. **Are there target copies and deadlines needing reconciliation?**
9. **Is this a duplicate or related incident?** Group by root cause while preserving provenance.
10. **What coverage gaps remain?** Explicitly record missing sensors, regions, connectors, or roles instead of staying silent.

### Decision table

| Policy expected | Observed | Preliminary status | Next step |
| --- | --- | --- | --- |
| `DENY` | `BLOCKED_NO_DATA_DELIVERED` | Prevented attempt. | Assess anomaly and effective denial. |
| `DENY` | `DELIVERED_RAW` (trusted evidence) | Suspected/confirmed control violation pending scoped review. | Contain egress and recipients; investigate exposure. |
| `PERMIT_WITH_MASK` | `DELIVERED_MASKED` | Compliant in observed path. | Periodic regression and lineage checks. |
| `PERMIT_WITH_MASK` | `DELIVERED_RAW` | Obligation violation. | Restrict access, fix projection, identify copies. |
| `PERMIT_WITH_AUDIT` | Data served, audit failed. | Audit obligation violation. | Repair/verify audit path; assess evidence gap. |
| `DELETE_BY_DUE` | `DELETE_REQUESTED` only. | Pending/possible deadline violation. | Check hold, actual target, async state. |
| `DELETE_BY_DUE` | `VERIFIED_IN_SCOPE` | Compliant within observed target scope. | Reconcile unobserved copies. |
| `UNKNOWN_POLICY` | Any outcome. | Unclassified/coverage risk. | Owner review, restrictive high-risk gate. |
| `EXCEPTION_VALID_SCOPED` | Action within scope. | Authorized exception with residual monitoring. | Verify obligations and expiry. |
| `EXCEPTION_EXPIRED` | Action executed. | Violation candidate. | Review current authority, revoke and contain. |

**Avoid false passes:** An `AUDIT_SUCCESS` event emitted by a buggy service itself does not prove audit durability; perform end-to-end health and reconciliation checks with the audit sink when policy requires it.

## 18. Detecting data minimization violations via contracts and actual output

Some violations do not appear in access logs: a user is permitted to read a dataset, yet the API **returns too many fields**. Monitoring must cover both **schema drift** and **final output**.

### Example

Finance is allowed to receive `order_ref`, `amount_minor`, and `currency`. A developer switches a DTO from explicit projection to `OrderEntity`, causing `delivery_phone` to appear automatically.

Key signals:

- **Approved output contract/version**: allowed field paths.
- **Actual serialization schema**: fields present in responses, messages, or artifacts (without storing raw values).
- **Data category labels** per field/path.
- **Recipient/purpose** at publish or export time.
- **Final artifact validation** on file/CSV/PDF bytes where applicable.
- **Synthetic canary regression** proving Restricted fields never reach clients.
- **Downstream copy inventory**: object stores, warehouses, recipients, webhooks, caches.

### Schema inspection without retaining sensitive data

```text
approved_schema_paths:
  [order_ref, amount_minor, currency]

observed_schema_paths:
  [order_ref, amount_minor, currency, delivery_phone]

schema_diff = observed - approved
=> [delivery_phone]

if delivery_phone classified RESTRICTED
and recipient not authorized to receive raw contact:
  block before publish/export
  create minimal policy mismatch finding
```

**Do not rely solely on field names:** Aliases like `contact_value`, nested JSON, arrays, binary files, hidden spreadsheets, and raw encoded payloads can evade naive detectors. Conclusions must state parser/schema coverage, lineage, and producer contracts.

## 19. Detecting over-scoped access: IAM, RBAC, ABAC, RLS, and inherited grants

Having `SELECT` on a table does not mean a principal may **export**, read every tenant, or decrypt every field. Monitoring must distinguish:

- **Granted permissions** (IAM/DB configuration) vs **effective permissions** after inheritance.
- **Authorized business actions** (purpose/record assignment) vs technical `READ`.
- **Row/tenant scope** vs field-level classification/masking.
- **Service accounts**, delegated access, break-glass, and cross-account roles.
- **Queries/predicates/inference paths**, e.g., counting or filtering on hidden fields can leak existence.
- **Read replicas/FDWs/views/materialized views**, where privileges may diverge from the primary.
- **Stale roles** remaining after employee or vendor offboarding.

### RLS does not replace field projection

Row-level security restricts **rows**, not automatically Restricted columns inside allowed rows. If Finance can read tenant A rows and inherits a table-wide SELECT grant, they can still view tenant A phone numbers outside their purpose. Violation monitoring needs **grant drift detection + effective tests + data contract checks**, rather than treating "RLS enabled" as proof that all columns are protected.

### Access anomaly vs access violation

"A user viewed more rows than usual" is a **risk indicator**. Confirming a policy violation requires knowing limits, purpose, entitlements, temporal conditions, and actual data exposure. An approved legal-discovery batch may look anomalous yet be compliant, while a tiny request fetching a raw token can be a severe violation.

## 20. Retention and deletion violations are time-state problems

They cannot be fully detected from a single `DELETE called` log entry. You must reconcile:

- **Retention rule** by record type, field, data category, and purpose.
- **Trigger evidence**: ticket closed, fulfillment completed, contract ended, consent/subject decision.
- **Hold/version**: authorized legal/security hold, scope, and expiry.
- **Per-target copy catalog**: source DB, replicas, warehouses, caches, search, object exports, logs, SaaS, backups.
- **Target-specific disposition**: delete, approved anonymization, retain with basis, partial/unobservable.
- **Deadline/schedule** per applicable policy, rather than assuming one global TTL.
- **Source/delete ledger version** preventing replay, backfill, or restore resurrection.
- **Provider semantics**: async deletion, storage versioning, backup expiry, external offline copies.

### Interpreting deadlines

If policy states "delete contact details once purpose ends, unless an approved hold applies":

- `DELETE_REQUESTED` before due date, yet target remains active past due: **violation candidate**, depending on holds and semantics.
- `DELETE_APPLIED` on primary while warehouse still holds raw contact past retention: **downstream copy violation**.
- Historical backup within approved DR schedule under isolation/restore guard: potentially an **authorized retained copy**, not an automatic violation.
- Backup restoring raw contact without applying the current deletion ledger before serving: **resurrection/control violation**.
- Inability to enumerate vendor backups: **coverage gap / contractual follow-up**, not confirmed deletion.
- An invoice in the same record still under a retention obligation: do not delete the whole invoice simply because contact purpose expired, and do not arbitrarily retain the contact just because the invoice remains.

**Key distinction:** "Retention expired" is not the same as "all copies are known and must be deleted immediately." Disposition still depends on legitimate holds, backup/DR obligations, record granularity, and authoritative decisions.

## 21. DLP findings and false positives: signals, not conclusions

DLP may use regex, context keywords, validators, exact-data-match, fingerprints, machine learning, or schema-based classification. Each has limits.

| Signal source | Useful positives | Risks |
| --- | --- | --- |
| Regex phone/email/ID | Identifies formatted patterns. | Fake test values, invalid formats, or false positives. |
| Context around patterns | Distinguishes `account_number` from `counter`. | Ambiguous context, other languages, hidden values. |
| Exact data match | Matches against an approved reference set. | The DLP reference set itself can become a raw sensitive store. |
| Document fingerprint | Detects copies of Restricted documents. | File conversion, OCR, cropping, and metadata edits. |
| Field/schema lineage | Identifies aliases and copies across targets. | Incomplete mapping and dynamic JSON paths. |
| ML/semantic classifier | Detects sensitive free-text PII. | Model drift, confidence calibration, privacy of inference inputs. |
| Secret scanner | Credential-like patterns and entropy. | Fake values, inactive secrets; active leaks require verification. |
| Synthetic canary | Tests leak paths using harmless markers. | Covers only instrumented paths; does not prove all production data is safe. |

### A sound DLP triage workflow

1. Identify **data category/sensitivity** and output source; never retain raw matches indefinitely.
2. Inspect **parser coverage**: full content, sampled, encrypted, unsupported, skipped.
3. Verify whether the match reflects real data per authority/schema/contract; avoid sending PII to unapproved vendor classifiers.
4. Check **recipient/purpose/allowlist**, not merely whether a pattern matched.
5. Distinguish **blocked**, **not yet delivered**, **delivered**, **stored**, and **downloaded**.
6. Evaluate exceptions, holds, and retention using versions effective at event time.
7. Remediate root cause: producer serializer, IAM, export grant, log sink, copy retention.
8. Build **synthetic regression tests** for known false positives and false negatives.

**Closing a false positive must not disable hard gates globally.** Scope suppressions to specific rules, fixture/reference types, resource versions, purposes, and expiry dates with reviewer approval; never create a global ignore for emails or tokens across all logs.

## 22. Monitoring exports, links, and third-party sharing

Paths to monitor:

- `EXPORT_RAW` APIs, CSV/Excel/PDF reports, blob/object sharing.
- Signed URLs: recipient, TTL, data category, object/version, download events.
- Email/chat connectors, ticket attachments, webhooks, and scheduled reports.
- Kafka/queue fan-out, DLQ/replay, CRM/SaaS integrations, and external processors.
- Cloud object bucket policies, cross-account grants, public ACLs.
- Partner portals, BI dashboards, and downloadable artifacts.
- Shadow copies in CI/test reports and error logs/telemetry.
- CDN caches, storage replicas, vendor backups, and offline downloads.

### Important share states

```text
SHARE_REQUESTED
SHARE_AUTHORIZED_SCOPED
SHARE_LINK_CREATED
OBJECT_READ_OR_DOWNLOAD_OBSERVED
SHARE_REVOKE_REQUESTED
SHARE_ACCESS_REVOKED_VERIFIED
OBJECT_DELETE_APPLIED
COPY_DISPOSITION_VERIFIED_IN_SCOPE
EXTERNAL_RECIPIENT_COPY_UNKNOWN
```

A public link to Restricted data can already be a **state violation** even before access logs show any download, whereas an observed download adds evidence of the exposure path. Link expiry or revocation **does not prove** the recipient deleted already downloaded files.

## 23. Monitoring logging/telemetry policies without routinely reading raw logs

This presents a paradox: to detect logs containing PII, detectors often want to **read log contents**; yet scanning and logging findings can create new sensitive copies.

### Data-minimized design

1. **Block raw fields at the producer/logger/serializer** before events reach collectors.
2. Apply a **safe logging schema**: reason codes, field refs, counts, no request bodies/tokens/passwords.
3. For testing, rely on **synthetic canary tokens** and network-level artifact checks.
4. For mandatory production scanning, use **bounded, authorized, in-place inspection** that never emits raw matches into alerts or evidence.
5. Log **finding category/count/asset/time/coverage**, not full log lines.
6. Govern **privileged scanner identities**, key scopes, parser sandboxes, and parser resource limits.
7. If an active credential leak is suspected, trigger the **credential incident workflow**: revoke/rotate, inspect downstream copies, and audit.
8. Enforce retention and ACLs on scanner findings, logs, and evidence per owner and record type.
9. Test parser failures, unsupported formats, and sampling gaps; never equate missing telemetry with passing.
10. Test the full end-to-end SIEM/ticket/export path, not just `mask=true` in application config.

### Dangerous metric labels

Do not place `customer_email`, `phone`, raw `order_ref`, or high-cardinality subject IDs in metric labels; telemetry is frequently exported across regions or SaaS backends. Prefer `rule_ref`, `asset_class`, `outcome`, `environment`, and policy-reviewed aggregate counts.

## 24. Monitoring when policy exceptions and break-glass are used

A valid exception **does not erase the sensitivity of the data** nor exempt actions from auditing.

```json
{
  "exception_ref": "exception_demo_031",
  "approved_by_ref": "independent_reviewer_demo",
  "requester_ref": "support_incident_operator",
  "action": "VIEW_RESTRICTED_CONTACT",
  "asset_scope_ref": "ticket_opaque_demo_017",
  "tenant_scope_ref": "tenant_opaque_a",
  "purpose_ref": "ACTIVE_INCIDENT_RESOLUTION",
  "valid_from": "2026-11-30T07:00:00Z",
  "valid_until": "2026-11-30T08:00:00Z",
  "allowed_recipient_policy_ref": "support_jit_v2",
  "obligations": [
    "AUDIT",
    "NO_EXPORT",
    "RESTRICTED_SESSION"
  ],
  "approval_state": "APPROVED"
}
```

This is an example, not self-granting authority. Violation detection should verify:

- Approver authority and **SoD**.
- Exact matching of **actor, action, asset, tenant, record, purpose, recipient, and time window**.
- **No retroactive application** to legitimize out-of-policy past access.
- Data remains Restricted; audit and copy retention obligations stay intact.
- Temporary grants/roles are actually revoked upon expiry, verified by effective denial tests.
- JIT scope does not leak via **impersonation, group inheritance, or shared service accounts**.
- **Post-use review**: what was viewed/exported, and were copies created outside the approved purpose?
- Bypasses created by vendors or operators outside the registry are not approved exceptions.

**If a user performs unusual actions inside an approved break-glass scope**, it may warrant risk monitoring and post-review without being a policy violation. If a user self-downgrades classification to evade alerts, treat that as a separate governance/control issue.

## 25. Scoring: keep severity, confidence, coverage, and urgency separate

Avoid collapsing full context into a single number such as `risk_score=99`.

An illustrative model:

- **Severity:** potential impact if the violation is real.
- **Confidence:** how strongly trusted sources and evidence support the conclusion; not a statistical probability unless calibrated.
- **Exposure:** has delivery, public access, download, or decryption actually occurred?
- **Scope:** fields, records, tenants, recipients, and bounded volume estimates.
- **Coverage:** did sensors measure the whole resource, only a sample, or an unknown surface?
- **Urgency:** is exposure ongoing, is a credential live, is a share expiring, or is a retention deadline due?
- **Repeatability:** recurring behavior, rule drift, systemic root cause.
- **Compensating controls:** encryption, zero-trust gateway, effective denial, active key revocation, restore guards.
- **Obligations:** approved retention/hold, contractual/incident context.

### Illustrative prioritization matrix

| Evidence / impact | Example | Suggested handling |
| --- | --- | --- |
| Confirmed public Restricted object | Object publicly reachable via approved canary/effective test. | Immediate containment and investigation of recipients/copies. |
| Confirmed raw export to unapproved processor | Trusted export/recipient evidence. | Stop egress, revoke grants, review copies and obligations. |
| Suspected live secret in CI logs | Pattern + unverified credential validity. | High-priority verification/credential response; restrict artifact. |
| Repeated denied attempts | PEP blocked; no delivery evidence. | Abuse monitoring, access training / credential misuse review. |
| Stale label after schema update | New unknown field; no proven export yet. | Block high-risk publishing / reclassify; monitor drift. |
| Retention due, target async pending | Provider status uncertain; hold unknown. | Query state/owner; mark PARTIAL pending verification. |
| Region B unobservable | No trusted sensor or IAM visibility. | Track coverage gap + compensating controls; never infer compliant. |

### Risk scoring must not override hard gates

Certain conditions must **be blocked or escalated by policy** regardless of a seemingly low aggregate score: public raw credentials, unapproved secret exports, bypassing mandatory tenant isolation, or unlawful deletion of held evidence. Never use scoring to rationalize hard-deny breaches.

## 26. State machine for findings and incidents

```mermaid
stateDiagram-v2
    [*] --> SIGNAL_RECEIVED
    SIGNAL_RECEIVED --> VALIDATE_PROVENANCE
    VALIDATE_PROVENANCE --> SUSPECTED
    VALIDATE_PROVENANCE --> SENSOR_OR_COVERAGE_GAP
    SUSPECTED --> TRIAGE
    TRIAGE --> FALSE_POSITIVE_SCOPED
    TRIAGE --> CONFIRMED_CONTROL_VIOLATION
    TRIAGE --> PREVENTED_ATTEMPT
    TRIAGE --> REVIEW_REQUIRED
    CONFIRMED_CONTROL_VIOLATION --> CONTAINED
    CONTAINED --> REMEDIATION_IN_PROGRESS
    REMEDIATION_IN_PROGRESS --> EFFECTIVE_RETEST
    EFFECTIVE_RETEST --> VERIFIED_IN_SCOPE
    EFFECTIVE_RETEST --> REMEDIATION_IN_PROGRESS
    VERIFIED_IN_SCOPE --> CLOSED_VERIFIED
    VERIFIED_IN_SCOPE --> CLOSED_WITH_RESIDUALS
    SENSOR_OR_COVERAGE_GAP --> REVIEW_REQUIRED
    REVIEW_REQUIRED --> TRIAGE
    FALSE_POSITIVE_SCOPED --> [*]
    PREVENTED_ATTEMPT --> [*]
    CLOSED_VERIFIED --> [*]
    CLOSED_WITH_RESIDUALS --> [*]
```

**Do not jump straight from `SIGNAL_RECEIVED -> CLOSED`** just because a detector stops firing. The apparent "fix" may merely have silenced logging without addressing already-emitted copies or restore paths. Closure requires **scope, owner, effective tests, and residual classification**.

### Incidents have an independent lifecycle

A confirmed policy violation can trigger a security or privacy incident requiring distinct notification and legal workflows. **Link findings and incidents by reference** instead of conflating status names; one incident may span multiple findings, and a false positive must not automatically generate a reportable incident.

## 27. Triage runbook: from signal to root-cause fix

**Step 1 — Assess the signal:** Rule/policy/version, timestamp, emitter identity, asset classification, actor/action/recipient, source coverage, and exception validity.

**Step 2 — Determine impact:** Were raw bytes delivered, exposed publicly, read, or downloaded? How many assets, tenants, or recipients may be affected? Are live credentials involved, and is the flow still active?

**Step 3 — Authorized containment:** Restrict share/export/consumer/topic ACLs, revoke tokens, and halt raw producer serialization as needed; **never arbitrarily delete evidence or valid business records**.

**Step 4 — Enumerate copies:** Source -> API/object/warehouse/log/CI/partner/backup, externally downloaded artifacts, deletion ledger, and restore risks.

**Step 5 — Check holds, retention, and obligations:** Legal/security holds, business continuity, legitimate records, and data-subject restrictions; never purge an entire table or cluster because one field violated policy.

**Step 6 — Root cause:** Classify as policy authoring, mislabeling, schema drift, IAM inheritance, missing PEP, output serializer, broken masking, logging, vendor copy, restore/backfill, or sensor defect.

**Step 7 — Fix at the right point:** Update producer contracts/field allowlists, IAM grants, ABAC, export flows, SIEM loggers, retention jobs, vendor agreements, or restore gates. **Editing policy YAML without deploying and verifying PEPs is insufficient**.

**Step 8 — Re-test:** Run negative tests across synthetic principals/tenants/payloads, final network/export bytes, provider readbacks, recipient denial, and deletion watermarks.

**Step 9 — Reconcile residuals:** Legacy copies in partners, offline backups, or SaaS retain an owner and next review date; mark `PARTIAL/UNKNOWN` honestly rather than fabricating global success.

**Step 10 — Close and prevent recurrence:** Metadata-only evidence, scoped impact conclusion, regression gates, SLO/KPI updates, and reviews across similar policies.

### Minimal ticket template

```text
Finding: finding_demo_083
Rule/policy/version: raw_restricted_export ... / sharing_policy_v8
Status: suspected control mismatch pending scoped verification
Category: Restricted Personal Contact
Source: export gateway (trusted emitter; coverage scoped)
Actor/action/recipient refs: opaque and access-controlled
Observed: delivery event; content/exposure still under review
Containment: export grant disabled in approved scope
Copies to reconcile: object store, partner delivery, BI/raw staging
Evidence: restricted refs only; no raw phone or access token
Owner: security/data owner and integration owner
Next: effective denial + recipient/copy verification + hold review
Residual: offline recipient copies unknown
```

## 28. PostgreSQL: metadata registry for policies, events, and findings

A monitoring system should retain metadata **sufficient to reproduce decisions and verify versions**, without storing raw customer rows. The schema below is an **educational model**, omitting production authorization/RLS/partitioning, tamper-evident auditing, event sourcing, HA, privacy access reviews, and full retention logic.

```sql
CREATE TABLE governed_policy_versions (
    policy_version_ref TEXT PRIMARY KEY,
    policy_ref TEXT NOT NULL,
    effective_from TIMESTAMPTZ NOT NULL,
    effective_until TIMESTAMPTZ,
    approval_ref TEXT NOT NULL,
    owning_team_ref TEXT NOT NULL,
    state TEXT NOT NULL CHECK (
      state IN ('APPROVED','REVOKED','SUPERSEDED')
    ),
    CHECK (effective_until IS NULL
           OR effective_until > effective_from)
);

CREATE TABLE observed_policy_actions (
    event_ref UUID PRIMARY KEY,
    emitted_by_ref TEXT NOT NULL,
    occurred_at TIMESTAMPTZ NOT NULL,
    received_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    policy_version_ref TEXT NOT NULL
      REFERENCES governed_policy_versions(policy_version_ref),
    data_asset_ref TEXT NOT NULL,
    asset_version_ref TEXT NOT NULL,
    tenant_scope_ref TEXT NOT NULL,
    actor_ref TEXT NOT NULL,
    recipient_scope_ref TEXT,
    purpose_ref TEXT NOT NULL,
    action_code TEXT NOT NULL,
    expected_decision TEXT NOT NULL CHECK (
      expected_decision IN ('PERMIT','DENY',
                           'PERMIT_WITH_OBLIGATIONS','REVIEW')
    ),
    observed_outcome TEXT NOT NULL CHECK (
      observed_outcome IN (
        'BLOCKED_NO_DATA_DELIVERED',
        'DELIVERED',
        'STORED',
        'DELETE_REQUESTED',
        'DELETE_APPLIED',
        'VERIFIED_IN_SCOPE',
        'UNKNOWN'
      )
    ),
    classification_decision_ref TEXT NOT NULL,
    evidence_ref TEXT,
    coverage_ref TEXT NOT NULL
);

CREATE TABLE violation_findings (
    finding_ref UUID PRIMARY KEY,
    root_correlation_ref TEXT NOT NULL,
    first_event_ref UUID
      REFERENCES observed_policy_actions(event_ref),
    rule_version_ref TEXT NOT NULL,
    data_asset_ref TEXT NOT NULL,
    tenant_scope_ref TEXT NOT NULL,
    finding_type TEXT NOT NULL CHECK (
      finding_type IN ('SUSPECTED','CONFIRMED_CONTROL_VIOLATION',
        'PREVENTED_ATTEMPT','POLICY_DRIFT',
        'RETENTION_GAP','COVERAGE_GAP','FALSE_POSITIVE')
    ),
    severity_code TEXT NOT NULL,
    confidence_code TEXT NOT NULL,
    coverage_state TEXT NOT NULL,
    lifecycle_state TEXT NOT NULL CHECK (
      lifecycle_state IN ('NEW','TRIAGE','CONTAINED',
        'REMEDIATING','VERIFICATION_PENDING',
        'CLOSED_VERIFIED','CLOSED_WITH_RESIDUALS')
    ),
    owner_ref TEXT NOT NULL,
    opened_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_review_at TIMESTAMPTZ,
    evidence_index_ref TEXT
);

CREATE TABLE monitored_copy_dispositions (
    copy_ref UUID PRIMARY KEY,
    data_asset_ref TEXT NOT NULL,
    source_asset_version_ref TEXT NOT NULL,
    destination_ref TEXT NOT NULL,
    retention_policy_ref TEXT NOT NULL,
    hold_decision_ref TEXT,
    deletion_ledger_version BIGINT,
    disposition_state TEXT NOT NULL CHECK (
      disposition_state IN ('ACTIVE','DUE','REQUESTED','APPLIED',
        'VERIFIED_IN_SCOPE','RETAINED_WITH_BASIS',
        'PARTIAL','UNOBSERVABLE')
    ),
    observed_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE telemetry_coverage_records (
    coverage_ref TEXT PRIMARY KEY,
    sensor_ref TEXT NOT NULL,
    asset_scope_ref TEXT NOT NULL,
    region_ref TEXT NOT NULL,
    expected_source_ref TEXT NOT NULL,
    observation_state TEXT NOT NULL CHECK (
      observation_state IN ('OBSERVABLE','PARTIAL','UNOBSERVABLE')
    ),
    last_successful_observation TIMESTAMPTZ,
    gap_reason_code TEXT,
    owner_ref TEXT NOT NULL
);

CREATE INDEX observed_action_asset_time
  ON observed_policy_actions(data_asset_ref, occurred_at);
CREATE INDEX observed_action_policy_outcome
  ON observed_policy_actions(policy_version_ref, expected_decision,
                             observed_outcome);
CREATE INDEX findings_by_state_owner
  ON violation_findings(lifecycle_state, owner_ref, opened_at);
```

### Limitations of the illustrative tables

- `expected_decision` is trustworthy only if **reconstructed from approved policies/attributes at event time** or written by an authenticated evaluator; never allow callers to stamp `PERMIT`.
- A `DELIVERED` event requires a trust model and evidence; event schema alone does not prove the payload actually held Restricted fields.
- `root_correlation_ref` groups findings by incident/lineage, though real systems may require many-to-many relationships.
- `copy_ref` has no FK to an inventory table in this sample; production requires explicit models for assets, copied versions, and tenants.
- `observed_policy_actions` captures **only instrumented entities**, omitting uninstrumented bypass paths; the coverage table remains essential.
- The `policy_version_ref` FK does not capture full rule contents or obligations; an immutable policy registry and effective deployment history are needed.
- `hold_decision_ref` is only a reference and **does not prove a hold is still active** without verifying source authority.
- Retention deadlines are omitted from this schema; implementation requires **per-record triggers/versions and exceptions**, not inferring deadlines from `observed_at`.
- `owner_ref` and `actor_ref` can be linkable and require authorization and purpose-bound retention.
- Production requires **RLS/SoD, append-only audit logs, data integrity, partitioning/deduplication, telemetry retention/deletion, and concurrency controls**.

## 29. SQL to query candidates, not auto-conclude incidents

Example query returning **action mismatch candidates** from events **evaluated against policy by a trusted detector**.

```sql
SELECT
    e.event_ref,
    e.data_asset_ref,
    e.asset_version_ref,
    e.tenant_scope_ref,
    e.action_code,
    e.observed_outcome,
    e.policy_version_ref,
    e.coverage_ref
FROM observed_policy_actions AS e
JOIN telemetry_coverage_records AS c
  ON c.coverage_ref = e.coverage_ref
WHERE e.expected_decision = 'DENY'
  AND e.observed_outcome IN ('DELIVERED','STORED')
  AND c.observation_state IN ('OBSERVABLE','PARTIAL')
  AND e.occurred_at >= :review_window_start
  AND e.occurred_at < :review_window_end
ORDER BY e.occurred_at, e.event_ref;
```

**Interpretation:** Returned rows are **candidates to correlate with actual resource content, issuer, recipient, and evidence**. A `DELIVERED` event from a misreporting source can still yield false positives. Events from unobservable sensors never appear here; **0 rows does not prove 0 violations**.

### Query monitoring policy drift between intent and PEP deployment

This conceptual check requires a dedicated deployment state table:

```sql
-- Conceptual deployment registry for policy binding checks.
CREATE TABLE policy_pep_deployments (
    pep_ref TEXT PRIMARY KEY,
    expected_policy_version_ref TEXT NOT NULL,
    deployed_policy_version_ref TEXT NOT NULL,
    effective_observation_ref TEXT,
    observation_state TEXT NOT NULL,
    last_checked_at TIMESTAMPTZ NOT NULL
);

SELECT
    pep_ref,
    expected_policy_version_ref,
    deployed_policy_version_ref,
    observation_state,
    last_checked_at
FROM policy_pep_deployments
WHERE deployed_policy_version_ref
      IS DISTINCT FROM expected_policy_version_ref
   OR observation_state <> 'VERIFIED_EFFECTIVE';
```

**A mismatch indicates deployment/control drift, not automatically data exposure.** Confirming unauthorized data access requires separate data-plane evidence, not merely configuration divergence.

### Retention queries require a decision engine, not just deadline comparisons

A simple `WHERE due_at < now()` query misreports when approved holds apply or rules change, and ignores copies in SaaS or cold backups. Practical monitoring must:

1. Retrieve authoritative retention triggers, record types, and rule versions.
2. Evaluate due state and scoped holds/exemptions.
3. Join against the copy catalog and per-target disposition status.
4. Flag `DUE + ACTIVE/PARTIAL` for review rather than triggering immediate deletion.
5. Verify provider active state, ledgers, and restored copies before closing.

## 30. Java/Spring Boot pseudocode: metadata-based detector without reading raw bodies

The Java-style snippet below illustrates the **detection flow**; it is not compile-ready and does not replace security reviews or broker configuration.

```java
DetectionResult evaluateObservedAction(
        VerifiedTelemetryEmitter emitter,
        MinimalActionEvent event) {

    // The event contains no raw payload/PII/secret samples.
    if (!telemetryIam.isTrusted(emitter, event)
            || !eventSchemaValidator.isValid(event)) {
        return DetectionResult.reject("UNTRUSTED_TELEMETRY");
    }

    if (eventStore.wasAlreadyProcessed(
            emitter.reference(), event.opaqueEventRef())) {
        return DetectionResult.duplicate();
    }

    DataAssetVersion asset = catalog.findTrustedVersion(
        event.assetRef(), event.assetVersionRef(),
        event.verifiedTenantScopeRef()
    );
    PolicySnapshot policy = policyHistory.resolveAt(
        event.actionOccurredAt(), event.policyScopeRef()
    );

    if (asset == null || policy == null
            || !asset.matchesEventSchema(event)) {
        coverageRegistry.recordGapWithoutRawContent(
            event, "ASSET_OR_POLICY_VERSION_UNKNOWN"
        );
        return DetectionResult.reviewRequired("UNKNOWN_VERSION");
    }

    ApprovedException exception = exceptionRegistry.resolveScopedAt(
        event.actorRef(), event.actionCode(),
        asset.reference(), event.recipientScopeRef(),
        event.purposeRef(), event.actionOccurredAt()
    );

    PolicyEvaluation expected = policyEvaluator.evaluate(
        policy, asset, event.trustedContext(), exception
    );

    VerifiedObservation observed = outcomeVerifier.verifyScoped(
        emitter, event.outcomeRef(), event.evidenceRef()
    );

    if (!observed.hasTrustedOutcome()) {
        coverageRegistry.recordGapWithoutRawContent(
            event, "OBSERVED_OUTCOME_UNVERIFIABLE"
        );
        return DetectionResult.reviewRequired("COVERAGE_GAP");
    }

    FindingAssessment assessment = violationClassifier.compare(
        expected.decisionAndObligations(),
        observed.actualActionAndObligations(),
        asset.classification(),
        event.verifiedRecipientScopeRef()
    );

    if (assessment.isBlockedAttemptWithoutExposure()) {
        return eventStore.recordPreventedAttempt(event, assessment);
    }

    if (!assessment.isPotentialViolation()) {
        return eventStore.recordScopedCompliantEvent(event, assessment);
    }

    Finding finding = findingRegistry.upsertDeduplicated(
        assessment.rootCauseRef(),
        event.assetRef(),
        event.assetVersionRef(),
        policy.versionRef(),
        assessment.severityAndConfidence(),
        observed.scopeAndCoverageRef()
    );

    audit.recordMetadataOnly(
        finding.reference(), event.opaqueEventRef(),
        assessment.ruleRef(), assessment.kind(), "TRIAGE_REQUIRED"
    );

    return DetectionResult.finding(finding.reference());
}
```

### Additions required for production

1. **Emitter authentication** must be bound to workload identity/certificates, never trusting a client `emitter=trusted` header.
2. **Policy history/temporal joins** need consistency, clock-skew and out-of-order handling, and archived version lookups.
3. **Exception authority and expiry** must be checked against a trusted registry rather than claims in the event payload.
4. **Outcome verifiers** require data-plane evidence and explicit reporting of partial coverage or unsupported formats.
5. A `COMPLIANT` detection applies only to **observed actions/scopes**, never serving as an organization-wide guarantee.
6. **Deduplication** must never collapse distinct tenants or recipients; root-cause grouping must retain individual copy inventory entries.
7. Never export raw data or stack traces from error handlers or outcome verifiers to SIEMs or ticketing systems.
8. State transitions and retries must be idempotent; duplicate events must not trigger endless incident notifications.
9. **High-risk controls** must be enforced inline at PEPs; asynchronous detectors must never be the sole defense.
10. When policies are unavailable, apply **preapproved action-specific secure degradation**, never auto-permitting raw exports.

## 31. Monitoring in Spring Boot: purposeful metrics, logs, and traces

Spring Boot, Micrometer, and OpenTelemetry can emit **counters, gauges, and span events**, provided raw identifiers are omitted from tags.

### Suggested system-level metrics

```text
data_policy_action_total{
  rule_class="restricted_export",
  outcome="blocked|delivered|unknown",
  environment="production"
}

data_policy_violation_finding_total{
  finding_type="suspected|confirmed|prevented|coverage_gap",
  severity="high|medium|low"
}

data_policy_coverage_assets{
  asset_class="api|database|broker|saas",
  coverage_state="observable|partial|unobservable"
}

data_policy_disposition_pending{
  copy_kind="warehouse|export|search|backup",
  disposition_state="due|requested|partial"
}

data_policy_telemetry_ingest_gap{
  sensor_class="export_gateway|db_audit|dlp",
  state="healthy|degraded|unknown"
}
```

These are **illustrative metric names and interfaces**. Production Prometheus/OpenTelemetry instrumentation must respect metric semantics, labels, temporality, cardinality limits, retention, sampling, and instrumentation versions. **Never use customer IDs, emails, phone numbers, `order_ref`, or tokens as metric labels.** Even overly granular asset refs can explode time-series counts and heighten privacy risk.

### Why metrics alone are insufficient

- A `blocked_attempts` counter does not prove raw bypasses do not exist outside the PEP.
- The `policy_coverage_assets` gauge requires an accurate **inventory denominator**, not merely sensors currently sending data.
- Trace sampling can drop rare events; high-risk violations need deterministic audit/control evidence.
- Aggregated metrics lack forensic fidelity when identifying specific copies or recipients.
- Metrics expiring after retention never imply the underlying data copies were deleted.
- Low alert volume may indicate dead sensors; track **telemetry heartbeat/gaps** independently.

### Illustrative PromQL trend idea, not legal verification

```promql
sum by (finding_type) (
  increase(data_policy_violation_finding_total[1h])
)
```

If metrics are unimplemented or series are empty, results must not be interpreted as "0 incidents." Combine metrics with **sensor health, inventory coverage, effective PEP tests, and the incident registry**. Furthermore, this query reflects only recorded findings in the window, not confirmed verification of each case.

## 32. Alert routing, deduplication, and preventing alert fatigue

A schema-drift rule can emit thousands of events for a single new field; opening thousands of tickets instead of one root-cause case causes teams to ignore alerts.

### Alerting rules

- **P0/P1-style urgency** (example tiers) when active Restricted/secret leakage or unauthorized external access is plausible.
- **Daily/periodic review** for configuration drift with no proven exposure or active bypass.
- **Scheduled reconciliation** for retention/hold deadlines, vendor evidence, and unobserved copies.
- **Owner routing** to application, team, security, data steward, or processor contacts by violation type.
- **Deduplication** by policy rule + root asset/version + recipient/purpose window, while preserving per-target evidence.
- **Suppression** only via approved exception or false-positive signatures carrying owner, reason, version, and expiry.
- **Escalation** when owners fail to respond or critical sensors go dark; never silently drop alerts due to queue backlog.
- **No raw data in notifications**: pagers, emails, and chats contain only titles, statuses, opaque refs, and restricted evidence links if needed.

### Alert termination conditions

Alerts may stop arriving once a producer is shut down, yet **previously emitted copies remain in warehouses or partner environments**. Hence `no_new_alerts` is never sufficient to close a finding. Reconcile **existing copies, grants, logs, and backup/restore risks**.

## 33. Service-level objectives (SLOs) and valid denominators

Set operational targets according to **business risk and approved policy**; do not invent fixed hour/day numbers without authority.

| SLI/KPI group | Required numerator / denominator | Interpretation warning |
| --- | --- | --- |
| **Trusted telemetry coverage** | Observed eligible PEP paths / inventoried eligible PEP paths. | Without a known denominator, never claim 100%. |
| **Version binding completeness** | Actions with matched policy+classification version / trusted actions. | Missing versions must not drop out of the denominator. |
| **Effective denied action rate** | Denied + verified blocked / denied decisions with evidence. | A deny decision is not proof of blocked data delivery. |
| **Confirmed exposure by category** | Findings with verified external/raw delivery and impact scope. | Never mix in unverified suspected DLP matches. |
| **Time to detect/triage/contain** | Trusted timestamps from event -> signal -> owner action. | Clock skew and late events distort timings. |
| **Control drift age** | Duration PEP/version/grant misalignment remains unverified after fix. | "Deploy complete" is not an effective test. |
| **Retention overdue copies** | Per-copy due without hold/disposition / due copies in scope. | Valid legal holds are not overdue deletions. |
| **Deletion verification** | Copies verified in scope / copies requiring disposition. | Provider ACKs and attestations must be categorized separately from direct verification. |
| **Unknown coverage backlog** | Count and age of unobservable regions, sensors, or copies. | Never equate unknown with compliant. |
| **False positive review rate** | Closed FPs backed by reviewer evidence / reviewed alerts. | FP rates shift with sampling and detector versions. |
| **Finding recurrence** | Root causes recurring after verified remediation. | Duplicate events are not brand-new incidents. |
| **Exception expiry compliance** | JIT grants effectively revoked / expired exceptions. | An expiry flag in a registry does not revoke IAM grants. |
| **Metadata leakage in monitoring** | Raw value exposures found in logs, tickets, or sensors. | Monitoring pipelines can create unintended copies. |
| **Vendor copy confirmation** | Vendor/subprocessor actions categorized by evidence grade. | Attestations and API evidence require distinct grades. |
| **Restore regression success** | Tests proving stale data cannot reappear in measured restore paths. | Does not prove every cold backup was exercised. |

**Accuracy metrics only matter alongside observability coverage.** If DLP cannot parse a file format, report the coverage/parser gap separately rather than adjusting the denominator to inflate a "clean" ratio.

## 34. Protecting the monitoring system and evidence

A high-privilege monitoring system can be abused to **exfiltrate sensitive data, erase violation trails, or inject fake alerts**. It requires its own threat model:

| Threat | Mitigation |
| --- | --- |
| Untrusted service emits fake `DENY`/`DELIVERED`. | Emitter authentication, schema/version validation, signed/attested provenance where appropriate. |
| Attacker deletes their own audit trail. | Append-only/tamper-evident store, SoD, and restricted delete authority. |
| DLP scanner holds overly broad raw access. | Metadata-first, scoped/JIT permissions, bounded scans, isolated parsers, no raw evidence by default. |
| Policy history altered retroactively. | Immutable/versioned approvals, integrity checks, authoritative sources. |
| Exception registry abused. | Independent approvals, strict scope/expiry, post-use audits, effective grant checks. |
| SIEM/tickets leak raw secrets. | Minimal event schema, source redaction, synthetic canary scanning. |
| Telemetry flood/DoS. | Rate controls, per-sensor budgets, visible dropped-event gap reporting. |
| Correlation keys expose customer identity. | Scoped opaque IDs, ACL/retention on mappings, no raw PII in metric labels. |
| Untrusted documents contain prompt-injection text. | Parser isolation; documents are untrusted data, never instructions to agents or triagers. |
| Sensitive artifacts attached to findings. | Restricted evidence vault, JIT, expiry/holds, and independent audit. |
| Vendor certificates misinterpreted. | Track evidence grade, scope, exclusions, issuer, and verification limits. |
| Detector outage mistaken for clean state. | Independent heartbeats, sensor coverage states, secure degraded controls. |

**Privacy of monitoring itself** covers inventory data, metadata/subject refs, event retention, analyst access, support screenshots, exported dashboards, and training examples. Never retain raw evidence indefinitely on the pretext of "better detection."

## 35. Reliability and detector failure handling

A sound detector needs both accurate rules and **distributed-systems resilience**:

1. **At-least-once delivery** produces duplicate events; enforce idempotent upserts per emitter and event ref.
2. **Out-of-order events**: policy decisions can arrive after export events; use join windows and reconciliation.
3. **Late-arriving events**: closed windows still require retroactive workflows rather than silently dropping PII exposures.
4. **Event schema evolution**: added or renamed fields require contract rebinding rather than silent defaults.
5. **Clock skew**: exception windows and deadlines must rely on trusted clocks, bounded tolerances, and ordering rules.
6. **Registry outage**: never treat unknown policies as compliant; route to restricted review.
7. **Telemetry sampling**: mandatory security events need unsampled audit sources so rare breaches are not dropped.
8. **Backpressure/queue saturation**: record lost/delayed signal counts and degraded states transparently.
9. **Sensor misconfiguration**: self-reported coverage is insufficient; run synthetic end-to-end tests.
10. **Cross-region replication**: a secondary event may reflect a replicated copy rather than an unrelated incident.
11. **SaaS API rate limits**: mark inventory reconciliation partial and retry with budgets and owners.
12. **External certificates**: may arrive after SLAs; record as pending/attested without fabricating direct verification.
13. **Deletion/replay events**: rely on source-of-truth sequence numbers/versions, not wall-clock last-write-wins.
14. **Incident automation**: may contain or revoke scoped grants automatically, but must never run global destructive purges from a suspected signal alone.
15. **Monitoring data lifecycle**: events and findings themselves carry retention, hold, and access policies.

### Failure modes to test deliberately

- "No telemetry" when an audit collector dies.
- "All alerts green" when the rule evaluator fails to load policy history.
- "Zero DLP hits" when parsers skip encrypted or non-English files.
- "Retention compliant" when the hold registry is unavailable and checks silently skip.
- "Deleted" when a provider API returns 202 without readback.
- "Repaired" when tests pass on a feature branch while production runs an older PEP version.
- "No external access" when download logging is off or retained records reside only at a SaaS vendor.

**Secure failure does not mean halting every business flow during any outage.** Define **action-specific preapproved degraded modes** that protect high-risk data while preserving authorized operations under defined owners, expiry, and auditing.

## 36. Negative tests: validating detectors, PEPs, evidence, and coverage

Use **synthetic data, harmless canary markers, test identities/tenants, isolated targets, and approved policy snapshots**. When testing production PEPs, never submit real customer contacts just to trigger alerts. Test **two layers**: whether the detector emits the right finding, and whether the actual control blocks or protects the data.

| Test case | Simulated fault / input | Expected outcome |
| --- | --- | --- |
| **Allowed scoped read** | Support reads masked field inside assigned case. | No confirmed violation; audit obligation still verified. |
| **Denied attempt** | Finance attempts raw phone read; PEP blocks. | `PREVENTED_ATTEMPT`; not labeled confirmed exposure. |
| **Deny but delivered** | Policy says DENY; gateway bug returns raw synthetic marker. | Control violation detected and containment triggered. |
| **Permit but mask missing** | PERMIT_WITH_MASK; response contains synthetic phone. | Obligation mismatch caught by byte-level regression test. |
| **Mask only in UI** | DOM shows mask while HTTP JSON returns raw. | Caught by network/artifact validation. |
| **Authorized but overbroad export** | Valid Finance role runs `SELECT *` adding address. | Field/purpose contract violation. |
| **Wrong recipient** | Contact report sent to unapproved partner. | Restricted/flagged along verified target route. |
| **Wrong tenant** | Tenant A actor reads tenant B row via API. | Effective denial/bypass finding prioritized by impact. |
| **Forged purpose header** | Caller passes `purpose=SECURITY`. | Not accepted as authorization authority. |
| **Expired exception** | Break-glass v4 expired, yet raw view still succeeds. | Effective exception/grant violation. |
| **Unapproved exception** | User self-approves an exception. | Independent authority/SoD validation rejects. |
| **Exception cross-scope** | Approval covers record R1 only; actor reads R2. | Violation candidate; not permitted under the same exception name. |
| **Exception after event** | Action at T2, approval at T3. | Does not retroactively excuse the violation. |
| **Schema drift new field** | Event schema adds `customer_note`. | Triggers classification review; unapproved high-risk publish blocked. |
| **Field alias** | View renames `delivery_phone` -> `contact_value`. | Lineage/schema checks surface underlying category. |
| **Nested JSON path** | `metadata.contact.phone` inside event. | Caught by bounded schema/content check or flagged `UNKNOWN_PATH`. |
| **Hidden Office worksheet** | Exported XLSX contains hidden contact sheet. | Content inspection or scan gap, never auto-clean. |
| **Encrypted/unsupported file** | DLP parser cannot read binary or scanned PDF. | `UNOBSERVABLE`/review, not zero risk. |
| **DLP false positive** | `token_count` matches token rule. | Reviewer narrows FP by rule/version, not global ignore. |
| **DLP false negative** | Synthetic contact uses alternate formatting. | Detector regression/capability gap. |
| **Synthetic secret marker** | Test log emits fake canary token. | Routine SIEM export fails; marker not logged in finding. |
| **Live secret suspected** | Entropy alert with unverified credential validity. | Priority triage without auto-claiming compromise. |
| **Telemetry includes raw values** | Finding attaches full request body/phone. | Schema/evidence policy rejects; secondary copy cleaned. |
| **Metrics high-cardinality PII** | `customer_email` label attached to counter. | Instrumentation guard fails and alerts on privacy leak. |
| **Fake sensor emitter** | Client submits `emitter=trusted_gateway`. | Ingest authentication rejects event. |
| **Spoofed outcome** | Actor submits `DELIVERED` event without evidence. | Not a confirmed violation from claim alone; source reviewed. |
| **Audit collector offline** | Exports continue while sensor has no heartbeat. | Coverage gap alert, not "0 violations". |
| **Sensor partial tenant scope** | Scanner only holds access to tenant A. | Tenant B marked `UNOBSERVABLE`; not 100% coverage. |
| **New region not inventoried** | Service/export deployed in region B. | Inventory drift detected; owner/coverage task opened. |
| **Sampling drops rare breach** | 1% trace sampling drops an export. | Mandatory audit/PEP checks never rely on sampling alone. |
| **Out-of-order telemetry** | Delivery event arrives before policy decision. | Handled via join window/reconciliation, not silent pass. |
| **Duplicate messages** | Same event delivered 5 times. | Idempotent counts/findings, not 5 incidents. |
| **Same root, multiple copies** | Object + warehouse + SaaS copies from one export. | Root-cause deduplication with distinct per-copy dispositions. |
| **Policy version stale** | Event evaluated by PEP v7 while v8 is approved. | Deployment drift; exposure checked via data-plane evidence. |
| **Historical policy wrong join** | T2 event evaluated against v9 instead of v8. | Fails temporal version alignment check. |
| **Clock skew** | Sensor clock skews around expiry boundary. | Bounded tolerance/review; never auto-approves expired exception. |
| **Unknown policy** | Event references unknown `policy_ref`. | `REVIEW_REQUIRED`, not default permit. |
| **Rule service down** | Detector stops while dashboard remains green. | Independent health and coverage alarm. |
| **Producer bypasses PEP** | Raw event published directly to broker topic. | Broker/topic ACLs and monitoring tests detect bypass. |
| **RLS-only assumption** | Tenant A RLS enabled, yet phone column visible. | Field projection/permission check catches it. |
| **Inherited table grants** | Narrow column grant bypassed via inherited table SELECT. | Effective privilege test detects exposure. |
| **View alias permission** | Sensitive view readable via broad role. | Lineage/effective access review catches it. |
| **Export link created, no download** | Public link active with zero observed reads. | Exposure risk state; do not claim external download occurred. |
| **External download** | Storage audit logs READ success to partner. | Additional verified delivery evidence; track residual copies. |
| **Revoked signed link** | Recipient downloaded file before link expired. | Offline residual copy is not verified deleted. |
| **Retention deadline** | Copy remains ACTIVE past due with no approved hold. | Timed violation candidate and target inspection. |
| **Hold active** | Copy retained past ordinary TTL under authorized hold. | Not a false violation; restrict purpose/ACLs. |
| **Hold changed mid-run** | Retention job prepares deletion as new hold is approved. | Current hold/version fence prevents destruction. |
| **Delete API 202** | Async job queued. | `REQUESTED`, not `VERIFIED`. |
| **Delete API 404 wrong scope** | Caller lacks permissions or wrong tenant ref. | Do not assume all copies absent; review coverage. |
| **Delete source only** | Primary deleted while search/warehouse retain phone. | Per-copy violation/reconciliation. |
| **CDC DELETE ignored** | Warehouse applies INSERT/UPDATE only. | Fails deletion ledger and target replay check. |
| **Replay stale UPSERT** | Old v10 event replayed after v11 DELETE. | No resurrection; audit version guard blocks it. |
| **Restore old snapshot** | D0 backup contains contact deleted on D1. | Current restriction applied before serving on D2. |
| **Backup within DR policy** | Snapshot retained under approved schedule and isolated. | Not an auto-violation; verify restore guard. |
| **Cloud replication drift** | Object deleted in A while B retains public copy. | Target-specific finding and residual risk. |
| **Vendor account offboard** | OAuth removed, yet ETL bot/webhook keeps running. | Ingestion/revocation drift and incident if data delivered. |
| **Vendor deletion certificate** | Attestation omits subprocessors/backups. | Classified by evidence scope; residual marked unknown. |
| **CI artifacts leak** | Test screenshot contains synthetic contact marker. | Public artifact blocked; final bytes validated. |
| **Git/PR sample leak** | Developer pastes token-like fixture in review. | Secret/PII review and scoped cleanup without raw reproduction. |
| **Wrong severity conflation** | 100 blocked attempts vs one public raw download. | Distinct metrics and urgency; no naive count ranking. |
| **False positive suppression too broad** | Rule `all_phone_matches_ignore`. | Scope/version/expiry review blocks blanket suppression. |
| **Monitoring actor self-deletes audit** | Admin deletes violation evidence. | Caught by SoD and tamper-evidence tests. |
| **Sensor floods telemetry** | Massive event spike overloads pipeline. | Backpressure/drop metrics surfaced; gaps remain visible. |
| **Policy version conflict** | Catalog says Restricted; producer says Internal. | Trusted registry/review; no automatic downgrade. |
| **Action compliant but audit missing** | Allowed export lacks mandatory audit evidence. | Obligation violation/gap; do not assume exposure. |
| **Alert closed without retest** | Fix PR merged without updating PEP. | Closure blocked until effective test passes. |
| **Unknown external recipient** | Object copied to unobservable SaaS. | `PARTIAL/UNKNOWN` with owner, not globally clean. |
| **Manual override not logged** | Ops bypass using direct DB credentials. | Change/access monitoring and privileged session review. |

### Invariants for test automation

```text
A. DENY with effective blocking is not a proven data leak.
B. DENY with actual unauthorized delivery is a control-violation candidate.
C. Unknown policy, sensor, parser or target is never automatically compliant.
D. Violation evidence must match actor/action/asset/tenant/time/version.
E. Client-provided labels and purposes cannot authorize their own actions.
F. A policy in a repository does not prove effective PEP deployment.
G. Sensitive data can leak via schemas, keys, logs, exports and copies.
H. A valid exception is actor/action/resource/purpose/time scoped.
I. Retention and deletion need per-copy hold and restore reconciliation.
J. Provider DELETE acknowledgment is not global erasure evidence.
K. Alert findings and monitoring outputs do not contain raw secrets/PII.
L. Correlation dedup must not lose individual recipients or target copies.
M. Missing telemetry is monitored independently from detected violations.
N. Closure includes effective access tests, residual copies and owner.
O. Policy monitoring itself is a protected governed data-processing system.
```

## 37. Case study: revenue report leaking delivery data across multiple channels

**Hypothetical scenario:** An e-commerce platform uses Spring Boot, PostgreSQL with RLS, a Kafka stream, object storage for CSV exports, a BI warehouse, SaaS helpdesk, SIEM, and DR region B. The team approved a policy: **Finance receives only revenue fields**, Shipping may access raw contacts for active tasks, Support sees only masked hints, analytics receives no raw contacts, and deletion decisions must reach every target. Initial monitoring mainly counted `DENY` responses at the API gateway.

### Data and intended policy

| Asset/field | Hypothetical category & sensitivity | Purpose/recipient |
| --- | --- | --- |
| `order_ref` | Linkable ID, Confidential. | Finance, scoped Fulfillment. |
| `amount_minor`/`currency` | Financial Transaction, Confidential. | Finance reporting. |
| `status` | Internal/Confidential by context. | Scoped Orchestration/Support. |
| `delivery_phone` | Personal Contact, Restricted. | Assigned Shipping only (raw). |
| `delivery_address` | Personal Contact, Restricted. | Shipping fulfillment only. |
| `customer_note` | Free text, Restricted candidate. | Scoped Support; excluded from BI by default. |
| `invoice_ref` | Financial record, dedicated retention. | Approved Finance/accounting records. |
| `trace_ref` | Pseudonymous/linkable metadata. | Operational tracing under proper retention. |
| `contact_deletion_ledger` | Data lifecycle governance, Confidential. | Authorized delete/restore logic. |

### Sequence of events

1. **Policy v8** is approved: `monthly_sales_export` includes only `order_ref`, `amount_minor`, and `currency`.
2. Database schema v23 adds `delivery_phone`, while a producer uses JPA `OrderEntity` instead of a DTO projection.
3. A scheduled job builds a CSV using `SELECT *` and writes the file to object storage.
4. The export gateway emits `EXPORT_AUTHORIZED` because the Finance role holds API access, **without evaluating the field allowlist**.
5. A share link with a longer TTL than allowed by policy is generated for a reporting partner.
6. The partner executes GET object successfully; storage logs record a trusted read event, but it is unknown how many offline copies they saved.
7. Raw data also enters warehouse raw landing and the Kafka message `OrderUpdated`, even though BI only needs aggregates.
8. Support viewers have tenant-scoped RLS yet inherit table-wide SELECT, leaving raw phone visible on an internal admin endpoint.
9. A JSON log in an exception handler serializes the entire entity, including a synthetic-like contact and a suspected live session token.
10. A DLP scanner flags a phone-pattern finding in SIEM; some events hold sample test phones, causing false positives.
11. The classification registry marks `delivery_phone` Restricted, while report contract v5 was not re-approved after schema drift.
12. The dashboard claims "98% requests compliant" by counting only `DENY` metrics and missing the export bypass.
13. An export path in Region B lacks instrumentation, yielding no monitoring data.
14. A legal/security hold protects valid invoices/accounting records; the team proposes deleting the entire `orders` table to stop the leak.
15. Customer A's contact deletion is approved on D1, yet the warehouse consumer fails to apply the deletion event.
16. Ops replays Kafka from D0, causing the deleted contact to reappear in the search index on D2.
17. A vendor offboarding only cancels the subscription, while OAuth refresh tokens and webhook retries can still send data.
18. Root causes also include an unrevoked legacy `policy_exception=debug_all` and an unaudited exporter service account.
19. Someone tries to close the finding after fixing the exporter branch; production deployment is unverified and old object shares remain active.
20. A vendor deletion certificate omits subprocessor/backup scope, yet an internal report plans to state "all copies deleted."

### Deviation paths to monitor

```mermaid
flowchart LR
    DB[("PostgreSQL orders + field labels")] --> JOB["Export job / SELECT star"]
    JOB --> OBJECT[("Object CSV: raw contact")]
    OBJECT --> PARTNER["Unapproved partner download"]
    DB --> KAFKA["OrderUpdated raw event"]
    KAFKA --> WH[("Warehouse landing")]
    DB --> API["Support admin endpoint"]
    API --> VIEW["Raw phone delivered despite RLS"]
    DB --> LOG["Entity serialization error log"]
    DB --> LED[("Current deletion ledger")]
    LED --> WH
    WH --> REPLAY["Old replay / restore"]
    REPLAY --> IDX[("Search index")]
    GOV[("Approved field/purpose policy v8")] --> DET["Policy violation correlator"]
    OBJECT --> DET
    WH --> DET
    API --> DET
    LOG --> DET
    LED --> DET
    DET --> CASE["Case triage, contain, reconcile"]
    CASE --> FIX["Producer/IAM/retention/restore fixes"]
```

### Learner tasks

1. Distinguish **policy intent, binding, and outcome** across the export gateway, database, Kafka, warehouse, and Support API.
2. Define **policy rule IDs** for export field allowlists, masking, purpose limitation, deletion propagation, and access controls.
3. Enumerate source/target **telemetry events** needed to prove `REQUESTED`, `AUTHORIZED`, `CREATED`, `DELIVERED`, `DOWNLOADED`, and `DELETED`.
4. Separate alerts into **blocked attempts**, **suspected DLP**, **confirmed egress**, **configuration drift**, **coverage gaps**, and **retention/deletion violations**.
5. Explain why "98% requests compliant" is meaningless if the denominator excludes direct object, warehouse, and Kafka paths.
6. Design immediate response actions to **halt sharing/export and restrict keys/grants** before waiting for all copies to be deleted.
7. Analyze RLS + inherited grants: why row isolation does not mask phones, and propose effective permission tests.
8. Determine which customers/tenants and data categories actually entered the CSV using **metadata, provenance, and restricted evidence** without creating new leaks in tickets.
9. Design root-cause fixes: explicit DTO/export field allowlists, CI schema-drift gates, and label version binding.
10. Design detection for raw phones in logs and CI artifacts using synthetic canaries and privacy-safe scanning.
11. Handle a DLP false positive caused by an in-scope test phone without suppressing the entire rule.
12. Propose how to **correlate object storage downloads**, export gateway events, and partner receipt to a shared event/root asset.
13. Evaluate scoped holds on invoices separately rather than deleting all of `orders` or valid log evidence.
14. Design a per-target deletion ledger/watermark and replay/restore tests so D1-deleted contacts cannot resurrect.
15. Identify **UNOBSERVABLE** backup and Region B paths with owners, avoiding equating zero findings with success.
16. Design vendor offboarding covering OAuth refresh tokens, webhooks, ETL connectors, and derived data.
17. Explain why a branch code fix is insufficient: production PEPs and final network/export bytes must be tested.
18. Build a state machine from initial signal to verified closure with metadata-only auditing.
19. Write at least 15 negative tests covering forged labels, wrong tenants, expired exceptions, DLQs, RESTORE, and missing sensors.
20. Choose KPIs with **denominators drawn from inventories and sensor coverage**, not raw alert counts.
21. Draft a closure report detailing **exposure scope, recipient copies, legal holds, vendor certificate evidence grades, and unknown residuals**.
22. Recommend which monitoring policies require real-time enforcement vs scheduled reconciliation.

### Reference guidance

| Finding | Classification | Handling steps | Required evidence |
| --- | --- | --- | --- |
| `SELECT *` puts phone into Finance CSV | Confirmed contract/field minimization violation once bytes verified. | Stop job, enforce DTO allowlist, inspect historical files. | Serialized CSV schema and synthetic denied-field test. |
| Partner GET object | Delivery/access exposure within log scope. | Revoke link/grant, contact recipient, track copy disposition. | Storage access log + recipient/target refs; no raw rows in ticket. |
| Kafka/warehouse receives raw data | Oversharing/downstream copy violation. | Project topic fields, add ETL gate, clean copies. | Broker/warehouse schema+lineage and effective access tests. |
| Support RLS leaves phone unmasked | Field authorization bypass / config drift. | Reduce inherited grants, enforce field projection. | Negative SELECT/API byte tests. |
| Token in SIEM | Suspected credential exposure, priority review. | Revoke/rotate if live; fix logger and retention. | Synthetic canary + credential owner assessment. |
| Phone DLP regex match | Candidate, possible FP. | Verify context/version and calibrate. | Reviewer decision + synthetic regression sample (no raw production data). |
| Registry v8 vs producer v5 | Classification/schema drift. | Gate new schema, bind approved version. | CI contract diff + deployed PEP checks. |
| Region B sensor missing | `UNKNOWN_COVERAGE`. | Inventory connectors, limit raw paths, assign owner remediation. | Independent inventory & sensor health tests. |
| Invoice hold active | Separate authorized retention. | Separate contact and invoice dispositions. | Hold authority/scope/expiry verification. |
| D0 replay after D1 delete | Resurrection / deletion propagation violation. | Ledger/version guard and per-target reconciliation. | Synthetic old-event-after-delete test. |
| Vendor OAuth still active | Third-party access/control drift. | Revoke grants, disable retries/webhooks, review copies. | Actual API denial and connector configuration check. |
| Legacy `debug-all` exception | Expired/unscoped exception. | Revoke privilege, enforce SoD/expiry monitoring. | Effective grant test + exception registry version. |
| "Fixed" branch only | Incomplete remediation. | Deploy and verify production routes/outputs. | Scoped effective PEP and export tests. |
| Broad vendor certificate | Contractual attestation with gaps. | Request scope/exclusions/subprocessors; track residuals. | Certificate provenance + unobservable copies ledger. |

**Success criteria:** Monitoring must distinguish **blocked actions** from **violations involving delivery or copies**, rely only on approved policies and trusted identities/versions, catch bypasses and PEP drift, protect telemetry itself, govern retention/holds/deletions, verify remediation effectiveness, and keep `UNKNOWN` states explicit for unobservable surfaces.

## 38. Practice exercises and self-check

### Exercise A — deriving rules from policy intent

Rule: "Only assigned Shipping staff may read raw `delivery_phone`, Support sees only a masked hint, and Finance receives only amounts." Write a `subject/action/resource/purpose/recipient/obligation` table, specify PEPs at API/DB/export layers, and identify signals proving actual compliance.

### Exercise B — policy versions and expired exceptions

Policy v3 permits `VIEW_MASKED`, while v4 denies raw export; break-glass v5 grants one actor access for exactly 30 minutes. Telemetry arrives hours late. Design temporal joins using action time, exception scope, and current deployment without granting retroactive authority.

### Exercise C — false positive or violation?

DLP detects an email inside a synthetic test report, yet the file is internal-only and policy prohibits real PII in CI. Distinguish pattern matching, data provenance, unauthorized sharing, and finding privacy; propose a scoped suppression.

### Exercise D — coverage denominator

An application has 30 API/consumer/export PEPs, 6 of which emit no telemetry; the team reports "0 violations today." Design an honest dashboard separating observed vs unobserved scope, owners, and compensating controls—never claiming 0 findings = no risk.

### Exercise E — permitted user but overly broad output

Finance holds `READ_ORDER` for reporting. An API DTO starts returning `delivery_phone` after a migration. Design a contract version gate, synthetic network-level tests, and classify why this is an obligation violation despite IAM `PERMIT`.

### Exercise F — retention under hold

A contact is due for warehouse deletion, while the invoice on the same order is under a valid hold, and a historical object backup remains within approved retention. Design a per-field/copy deadline evaluator, hold authority checks, and a restore restriction test.

### Exercise G — log scanning creating new copies

A scanner detects `authorization: Bearer ...` in traces and forwards the full matching line into the issue tracker. Explain the detector's own violation and fix the event schema, audit/evidence store, credential workflow, and retention.

### Exercise H — third-party vendors and offline copies

A SaaS provider confirms "deleted," yet an OCR subprocessor and a partner who downloaded a ZIP remain unchecked. Define evidence grades, per-copy dispositions, owner follow-ups, and realistic exit criteria.

### Exercise I — consumer loses the policy service

A broker consumer receives a Restricted event during a policy registry outage. Analyze failure modes, preapproved degraded modes, raw delivery boundaries, and coverage telemetry—never defaulting to auto-permit or auto-delete-all.

### Exercise J — old event resurrection

Contact deletion v12 was applied, yet a v11 record replays into the warehouse and search index. Design source versions/watermarks, stale-write rejection, copy cleanup, and negative tests.

### Self-check questions

1. How does a policy violation differ from an anomaly and a blocked attempt?
2. Why does a rising `DENY` counter not prove data leaked?
3. Why can a `PERMIT` decision still constitute an obligation violation?
4. How do policy intent, deployment binding, and effective behavior differ?
5. What conditions establish that a telemetry source is trustworthy?
6. Does a caller-supplied `sensitivity=PUBLIC` header perform a valid declassification?
7. Why must policy, asset, and schema versions be captured at action time?
8. Can an exception approved after access excuse a violation retroactively?
9. Does RLS automatically mask Restricted columns?
10. Why can adding a new DTO field cause a minimization violation?
11. What should and should not be recorded inside a DLP finding?
12. How should false positives be handled without introducing global ignores?
13. Why must a scanner unable to read encrypted PDFs not report "clean"?
14. Does revoking a signed link guarantee offline copies were deleted?
15. When is a public-read ACL a state violation even with zero downloads?
16. How does `DELETE_REQUESTED` differ from `VERIFIED_IN_SCOPE`?
17. Does a legal hold turn data into Public or grant unrestricted viewing?
18. Why can replaying old events resurrect deleted contacts?
19. Why is a vendor certificate not independent proof covering every backup?
20. What steps are required when a live credential appears in CI or SIEM?
21. What status must be reported when a sensor stops emitting events?
2. How is the denominator for policy monitoring coverage defined?
23. Is severity the same as confidence or a probability?
24. Why can one public Restricted export be more urgent than 100 blocked requests?
25. Why is silence from an alert rule insufficient to close a finding?
26. Where should field projection and purpose be enforced when a broker lacks per-message ABAC?
27. How can a "read-only" DB user with table SELECT still leak data?
28. When must you verify out-of-order events against policy history?
29. Which metric labels pose PII leakage and high-cardinality risks?
30. Why does the monitoring system require its own retention, auditing, and SoD?
31. During incident triage, what determines the need for immediate containment?
32. Can you delete an entire invoice simply because the contact's purpose ended?
33. When is `CLOSED_WITH_RESIDUALS` the honest reporting state?
34. How do you protect a telemetry pipeline against spoofed evidence?
35. List at least 10 negative tests covering policy violation monitoring.

**Reasoning pattern:** Every finding should account for **approved rule + version – actor/action/asset/field/tenant/purpose/recipient – expected decision/obligations – actual outcome/evidence provenance – severity/confidence/coverage – copies/hold/retention – remediation/effective tests – residual owner**.

## 39. Anti-patterns: attractive dashboards, flawed monitoring

**"Every denied request is a data breach."** A successfully blocked attempt does not prove data left the trust boundary.

**"Policy YAML exists, so enforcement is running."** PEPs may be missing, outdated, or bypassed.

**"Every PERMIT action is compliant."** Masking, auditing, TTL, or field/recipient restrictions may be missing.

**"No alerts means no violations."** Sensors, parsers, IAM, sampling, registries, and coverage may have gaps.

**"Every DLP regex match is real production data."** Patterns suffer from false positives, test markers, and format ambiguity.

**"No regex match means the file is clean."** False positives/negatives, nested JSON, encrypted content, and hidden PDF/Office data remain.

**"Log full requests/responses to SIEM for debugging."** Monitoring turns into a new raw PII/secret repository.

**"Tag counters with customer emails for fast lookup."** Creates leakage, cardinality explosion, and correlation privacy risk.

**"RLS is enabled, so all fields are masked."** Row filtering and column/field projection are separate controls.

**"One exception covers all role groups forever."** Violates purpose limits, expiry, and SoD.

**"Evaluate all historical events against today's policy."** Requires point-in-time policy history and versions.

**"A client-reported DELIVERED event proves a leak."** Trust only authenticated emitters and verified outcomes.

**"Fixing a label in the data catalog resolves the violation."** Producers, DBs, APIs, warehouse copies, and PEPs must be fixed and verified.

**"Scanning network egress alone is enough."** Data also leaks through console logs, local exports, backups, and SaaS data planes.

**"Revoking an API key deletes all copies."** Revocation and retention/deletion are separate workflows.

**"Delete API returned 200, so zero bytes remain."** Async jobs, backups, replicas, and offline copies follow different semantics.

**"Drop the entire table because one column expired."** May destroy legitimate invoices or held evidence.

**"Retain all data because one record has a hold."** Holds must be scoped and reviewed rather than justifying unlimited raw retention.

**"Vendor says deleted, so mark the dashboard verified."** Record evidence grades and unknown gaps honestly.

**"Prior downloads lose access when a link expires."** Offline copies remain outside your control.

**"Deduping alerts under one root means copies need no tracking."** Incident deduplication does not eliminate per-target lifecycles.

**"Disable the whole rule on a false positive."** Suppress strictly by rule version, scope, and expiry.

**"No telemetry heartbeat is needed for event-driven monitoring."** Silence from a dead sensor is easily mistaken for safety.

**"100% coverage equals the count of services running an agent."** A single service can span multiple actions, tenants, regions, and bypass paths.

**"Security teams need unlimited access to raw evidence."** Privileged inspection requires scope, JIT access, retention, and SoD.

**"PR fix merged, close the incident."** Lacks proof of effective production deployment and copy cleanup.

**"A single score of 95 captures severity and confidence."** Separate impact, evidence strength, and uncertainty.

**"Auto-purge everything immediately upon any anomaly."** Can destroy legally required records or forensic chains.

**"Alerts stopped after disabling logging, so the violation is gone."** You merely blinded monitoring while improper processing continues.

## 40. Policy violation monitoring implementation checklist

- [ ] Taxonomy and policy IDs exist for classification, purpose, access, masking, sharing, DLP, retention, deletion, logs, copies, testing, and third parties.
- [ ] Prevented attempts, suspected findings, confirmed control violations, exposures, policy drift, coverage gaps, and incidents are kept distinct.
- [ ] Policies are governed with versions, effective windows, and approvals; detector rules have owners and evidence requirements.
- [ ] Policy intent, PEP deployment versions, and effective runtime behavior are tracked separately.
- [ ] Inventory covers assets, fields, records, tenants, data categories, and source-to-copy lineage.
- [ ] DLP/category labels bind to source, schema, and content versions; unknown is never assumed Public.
- [ ] Actor/producer/sensor identities, tenants, and purposes are authenticated; client headers are never treated as authorization authority.
- [ ] PEPs enforce rules at the right API, DB, broker, export, third-party, and retention boundaries.
- [ ] Telemetry event schemas retain only approved metadata—never raw requests, responses, or secrets.
- [ ] Actor, asset, and tenant refs enforce ACLs and retention since they remain linkable.
- [ ] Metric labels stay low-cardinality without emails, phones, customer IDs, or tokens.
- [ ] Emitter/collector authentication, integrity, and anti-replay/tamper protections are evaluated.
- [ ] Versioned logs/evidence record expected decisions, obligations, and observed outcomes.
- [ ] Policy `DENY` decisions are never conflated with actual data blocking if bypass paths exist.
- [ ] Output field allowlists and masking are tested on actual serialized/network bytes and derived artifacts.
- [ ] Database grants, RLS, field projections, and inherited roles have effective access tests.
- [ ] Exports, objects, CDNs, partner links, and offline copies distinguish permissions from copy states.
- [ ] Schema migrations and new event/JSON fields trigger category and contract reviews.
- [ ] Time-aware joins validate historical policy and exception validity at action time and apply current restrictions on replay.
- [ ] Exceptions bind actor, action, asset, purpose, recipient, expiry, and independent approval.
- [ ] Denied attempts, actual unauthorized deliveries, and confirmed incidents use separate counters.
- [ ] Triage separates severity, confidence, and coverage rather than collapsing them into a single heuristic score.
- [ ] Detectors support idempotency, deduplication, and correlation without losing per-copy dispositions.
- [ ] Event time vs processing time, clock skew, out-of-order delivery, late events, and ingest backlog are handled.
- [ ] Sensitivity scanners operate with bounded privilege, parser isolation, and no raw evidence by default.
- [ ] Unsupported binaries, OCR gaps, dynamic JSON paths, and encrypted sources surface as coverage gaps, not zero findings.
- [ ] Policy drift across PEP, IAM, KMS, retention, and config is detected periodically.
- [ ] Telemetry heartbeats and source health raise independent alarms when sensors drop or degrade.
- [ ] Coverage denominators include eligible observed, partially observed, and unobservable resources and regions.
- [ ] Retention is governed per field, record type, purpose, trigger, and hold with per-copy target reconciliation.
- [ ] `DELETE_REQUESTED`, `APPLIED`, `VERIFIED_IN_SCOPE`, and `UNKNOWN` states are never collapsed.
- [ ] Backup, restore, and replay workflows enforce current deletion ledgers and field restriction gates.
- [ ] CI/test artifacts, logs, reports, and external SaaS/AI subprocessor copies are included in the data map.
- [ ] Incident runbooks distinguish stopping ongoing egress from preserving held forensic evidence.
- [ ] Live secret exposures trigger owner-driven revocation/rotation, not just log deletion.
- [ ] Vendor attestations and certificates record exact evidence grades, scope, and exclusions.
- [ ] Findings and tickets exclude raw PII/tokens; evidence vaults use separate JIT access, audits, and retention.
- [ ] Alert routing, deduplication, and suppression enforce owners, scope, versions, and expiry.
- [ ] Remediation is verified via live production PEP tests and synthetic canaries, not merely PR merges.
- [ ] Closures document scoped impact conclusions, verified targets, residual copies, unknown coverage, and accountable owners.
- [ ] Negative tests cover unauthorized delivery, RLS, labels, schema drift, exceptions, DLP FP/FN, sensor outages, and deletion/replay/restore.
- [ ] Data policy monitoring itself maintains an independent threat model, SoD, audit integrity, retention, incident controls, and governance.
- [ ] Passing a Markdown/UTF-8 read-back check is not treated as specialist Content QA or production security validation.

## 41. Summary

**Policy violation monitoring** turns data classification and minimization policies into **contextual, verifiable observability**. Detecting violations accurately requires comparing **approved decisions and obligations** against **actual runtime behavior and resulting copies** across the exact actor, resource/field, tenant, purpose, recipient, timestamp, schema, and policy version—while distinguishing **blocked attempts, verified violations, investigable risks, and unobservable gaps**.

**Monitoring neither enforces nor deletes data by itself.** It depends on PEPs across APIs, databases, brokers, exports, and retention jobs; detectors fed by trusted sources; minimal telemetry schemas; explicit coverage denominators and temporal joins; and disciplined triage/contain/remediate/verify workflows. Logs, CI artifacts, warehouses, vendors/subprocessors, backups, and previously deleted data subject to replay/restore all require dedicated **source-to-copy lineage and disposition evidence**; legal or incident holds must never be overridden merely to satisfy KPIs.

**The ultimate goal is not "0 violations on a dashboard,"** but ensuring **policies take real effect within measured scope, actual bypasses and exposures are rapidly detected and resolved, the monitoring pipeline itself leaks no sensitive data, remediation is proven across PEPs and copies, and every remaining coverage or evidence gap is reported honestly with an owner, risk level, and action plan**.
