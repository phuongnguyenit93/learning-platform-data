# DLP incident count — Measuring data loss control incidents based on evidence and monitoring scope

## 1. What is DLP incident count?

**DLP incident count** is the number of **incidents related to Data Loss Prevention (DLP) policies** identified according to a **clear classification, grouping, state, and time-window rule**. This metric helps an organization understand situations where sensitive data was **attempted to be shared, exported, uploaded, copied, or published outside authorized scope**, assess control effectiveness, and prioritize remediation.

Within the `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION` module, DLP incident count is used to measure enforcement of policies covering **data inventory, classification and labeling, purpose limitation, field minimization, masking, retention, deletion, and copy/recipient governance**. DLP monitoring is an observation layer; this metric does not by itself replace preventive controls, permission checks, or retention-obligation decisions.

For example: an employee attempts to export a list of 500 customers three times to the same external address; the export is blocked before any file is created; DLP generates 3 events and 3 alerts. After triage, all three may belong to **one policy case** with three blocked attempts. If each attempt is counted as a "confirmed data breach", the dashboard will misreport both quantity and impact severity.

Conversely, if a sent email contains datasets from three tenants sent to three unapproved recipients, the organization may have **one incident case with multiple affected scopes**, or multiple incidents if handling workflows and obligations are independent under contract. There is no single correct count without first defining the **grain**.

### 1.1. Distinguish three questions

1. **How many DLP signals were observed?** — `event_count` or `alert_count`.
2. **How many independent incidents were triaged?** — `DLP incident count`, based on rules and triage decisions.
3. **How many cases involved actual data disclosure or dissemination?** — `confirmed_disclosure_count`, only when backed by appropriate evidence.

These three questions can yield different numbers; they must not be collapsed into one red KPI.

### 1.2. Learning objectives

After this lesson, learners can:

1. Distinguish DLP signals, policy violations, blocked attempts, security incidents, and confirmed disclosures.
2. Define a measurement contract covering **incident identity, inclusion/exclusion, time window, and denominator**.
3. Design a taxonomy by classification, actor, source, destination, action, purpose, and control outcome.
4. Correlate multiple events/alerts into a case with root-cause and evidence records.
5. Separate severity, triage confidence, policy state, and impact confirmation.
6. Design SQL, dashboards, and Prometheus/OpenTelemetry metrics that avoid double-counting and high-cardinality labels.
7. Measure DLP effectiveness via coverage, precision, recall estimation, detection lag, and blocked vs delivered outcomes.
8. Cover email, endpoint, cloud, SaaS, API, public sharing, logs, CI, AI/LLM, and vendor use cases.
9. Protect privacy in evidence and reporting without copying raw sensitive content into the SIEM.
10. Write tests for correlation, time windows, duplicate events, false positives, policy changes, and partial evidence.
11. Execute runbooks for anomaly analysis, containment, copy cleanup, and prevention improvements.
12. Report metrics alongside verification limits rather than equating "no alerts" with "no leaks".

## 2. Measurement language: event, alert, violation, case, and incident

DLP vendors use varying field names. A trustworthy counting system must maintain an **internal taxonomy**, decoupled from vendor naming.

| Term | Working definition | Should it automatically be an incident? |
|---|---|---|
| **Activity** | Action of sending email, upload, download, export, clipboard, print | No |
| **DLP signal/event** | Sensor observing an activity or policy match | No |
| **DLP alert** | Triggered alert condition | No |
| **Policy match** | Content/action matched a detector rule | Does not by itself confirm sensitive data |
| **Prevented attempt** | Unauthorized behavior blocked within scope | Can be a policy incident, yet **is not a confirmed disclosure** |
| **Policy violation** | Actual behavior violating an active policy | Requires triage, authorization/context |
| **Security case** | Investigation/correlation record and owner | Can contain multiple alerts |
| **DLP incident** | Case confirmed or eligible for counting under the measurement contract | Yes; this is the counting unit |
| **Confirmed disclosure** | Evidence that data reached an out-of-scope party | One outcome, not default for all DLP incidents |
| **False positive** | Signal matched but not a violation based on substantiated decision | Usually excluded from confirmed count; still track detector quality |
| **Benign/approved activity** | Activity within purpose/recipient/approval | Not an incident |
| **Near miss** | Risky behavior stopped prior to impact | Can be tracked separately |
| **Incident reopened** | Prior case reopened due to new evidence or recurring violation | Clear ID/count decision to avoid double-counting |
| **Duplicate detection** | Multiple collectors observing one activity | Deduplicate/correlate |
| **Unverified/unknown** | Insufficient data to determine violation/impact | Keep pending; do not mark as success |

### 2.1. One incident may consist of multiple events

For example, an employee uploads the same file via a web app three times; the endpoint agent logs 3 attempts and the web proxy records 3 more events. If sharing the same actor, asset, recipient, policy, and causal workflow, the organization may group them into **one incident with six observations**. Event counts remain useful as a separate prevention/behavior metric, without inflating incident count.

### 2.2. One event may trigger multiple workstreams

A misdirected file containing data from two enterprise customers may require separate privacy, contractual notification, and security responses. Do not force each affected subject/tenant into a single incident or automatically multiply incidents; store affected memberships/impact dimensions separately with an **approved case granularity**.

### 2.3. A DLP incident differs from a legal "data breach"

A blocked export attempt can be a DLP policy incident with no evidence data reached any recipient. Conversely, a confirmed personal-data breach may happen through a channel unmonitored by DLP. **Never use `DLP_incident_count` directly in place of statutory notifiable breach counts**; that determination requires authorized roles, legal grounds, content review, and specific context.

### 2.4. Do not rely solely on `block` or `allow` actions

An agent reports blocked even though the payload reached the vendor before blocking completed; an audit-only rule reports allowed while the data is a legitimate synthetic test. Outcomes require **enforcement point, timing, channel, delivery evidence, and current policy**. When unclear, record `outcome_unknown`.

## 3. Applicable scope under the data protection module

DLP signals are only meaningful when understanding **which data is sensitive and why transferring it violates purpose**.

### 3.1. Data sources within control scope

- Identity data: contact details, accounts, government IDs, payments.
- HR, contract, customer support, and confidential documents.
- Linkable behavioral data: device IDs, precise timestamps, event histories.
- Masked/tokenized data that remains re-linkable.
- Production databases, backups, snapshots, and exports.
- Logs, traces, exception reports, CI artifacts, and test fixtures.
- AI prompts, responses, RAG chunks, embeddings, and evaluation outputs.
- Secrets, credentials, certificates, and key material.
- Small aggregates or reports permitting unauthorized drill-through.
- Data held by external processors/subprocessors.

### 3.2. Not all sensitive data carries identical risk

DLP policies must bind to **classification labels, data categories, source lineage, tenant scope, and effective audience**. A table with one customer email column differs from a full database backup. Yet a file without emails may still hold stable IDs enabling re-identification. Testing/detection must assess content and provenance, not merely regexes.

### 3.3. Data sent externally is not always a violation

Sending a delivery address via an approved API to a logistics partner is necessary operation; sending a support ticket to a vendor under a DPA with restricted fields can be legitimate. DLP triage must examine **purpose, contract, recipient, user approval, field minimization, and retention duration**. Never turn every external transfer into an "incident".

### 3.4. DLP does not cover every exposure path

An endpoint compromise, privileged DB query, or SaaS-to-SaaS connector may emit zero events from a particular DLP sensor. `0 incidents` from that sensor means **0 observed incidents within current scope**, not a conclusion that the organization has zero incidents.

## 4. Threat model and common DLP scenarios

| Channel | Behavior to observe | Exposure/counting pitfalls |
|---|---|---|
| Email | Attachment, body, forwarding, BCC | One email with multiple recipients, retries |
| Cloud upload | Upload file to personal drive/bucket | Proxy + CASB both catching one transfer |
| SaaS collaboration | Create public/anyone link | Access grant does not prove download |
| Endpoint | USB copy, clipboard, print, screen capture | Offline attempts, local caches |
| Web/API | Bulk export, out-of-scope responses | One API request generating multiple objects |
| Database | SQL dump, backup download, query extraction | Queries/events do not equal materialized files |
| Git/CI | Secret pushed, artifact published | Commit history, forks, duplicate scanners |
| Logs/APM | Raw PII/tokens automatically captured | One source → multiple telemetry sinks |
| Messaging | Kafka event, DLQ, webhook payload | Message fan-out and replay |
| Third-party | Vendor receives excess fields | Contractual purpose vs actual recipient |
| AI/LLM | Prompt upload, file attachment, tool call | Redacted vs raw prompt, model provider retention |
| Public dashboards | Guest/embed, drill-through, download | Public configuration vs observed access |
| Backups/restore | Old data copy resurrected | No current egress event yet privacy impact |

### 4.1. Building an outcome model along the attack path

~~~mermaid
flowchart TD
  A["Sensitive source / data lineage"] --> B["Attempted action"]
  B --> C["DLP policy evaluation"]
  C --> D{"Decision / enforcement"}
  D -->|"Blocked before transfer"| E["Prevented attempt"]
  D -->|"Warn / override"| F["Approved or unapproved override review"]
  D -->|"Allowed / audit-only"| G["Destination/path verification"]
  E --> H["Policy incident or near miss"]
  F --> I["Check purpose, recipient, evidence"]
  G --> I
  I --> J{"Outside approved scope?"}
  J -->|"No"| K["Approved or false positive"]
  J -->|"Yes / unknown"| L["Incident investigation"]
  L --> M["Confirmed impact / no observed impact / unknown"]
~~~

### 4.2. Do not equate successful interception with total safety

An endpoint agent blocks a file in the browser, yet the employee sent another copy via email or the file resides in an overly permissive shared drive. A DLP incident case should link **related attempts and known copies**, while preserving each attempt's outcome; never mark the whole case `blocked_no_impact` from a single event.

### 4.3. Intent is not the sole condition

A DLP incident can be accidental or intentional. Incident counts do not measure "bad employees"; attribution requires trustworthy actor identity and investigation. Service accounts or automation causing unintended leaks still require remediation. Never infer human intent from a policy match.

## 5. Measurement contract for DLP incident count

A measurement contract must fix the **unit, event sources, case identity, inclusion rules, time basis, and reporting scope**. It must be versioned so rule changes do not distort trends.

### 5.1. Contract table

| Attribute | Illustrative value | Meaning |
|---|---|---|
| `metric_id` | `dlp_confirmed_policy_incidents` | Name separated from alerts |
| `unit` | Distinct incident cases | Not event count |
| `grain` | Incident ID × metric version | One incident equals one unit |
| `time_basis` | `first_detected_at` | Window keyed by first detection |
| `source_scope` | Approved DLP sensors and cases | Disclose missing channels |
| `included_states` | `VALIDATED_POLICY_INCIDENT` | Requires sufficient triage criteria |
| `excluded_states` | `FALSE_POSITIVE`, `APPROVED_ACTIVITY` | Not counted as violations |
| `pending_states` | `TRIAGE_PENDING` | Reported separately |
| `dedupe_rule` | Canonical incident identity | Prevents duplicates |
| `reopen_rule` | Reopen same case vs new causal episode | Prevents double-counting |
| `case_owner` | Security/data governance | Accountability |
| `classification_version` | Label/policy epoch | Explains reclassification shifts |
| `reporting_timezone` | UTC, display local timezone explicitly | Prevents period drift |
| `definition_version` | v1 | Keeps trends comparable |
| `coverage_fields` | Sensors, last scan, gaps | Zero alerts ≠ safe |

### 5.2. YAML example

~~~yaml
dlp_incident_measurement_contract:
  metric_id: dlp_confirmed_policy_incidents
  version: v1
  owner: security-and-data-governance
  grain: canonical_incident_ref
  time_basis: first_detected_at
  timezone: UTC

  include_incident_states:
    - validated_policy_incident
    - active_investigation_confirmed
    - contained_confirmed
    - closed_confirmed

  exclude_incident_states:
    - false_positive
    - approved_activity
    - duplicate_case_merged

  report_separately:
    - triage_pending
    - blocked_attempts
    - confirmed_disclosures
    - enforcement_unknown
    - sensor_coverage_gaps

  incident_identity:
    use_stable_case_ref: true
    preserve_merge_history: true
    reopening_same_case_not_new_count: true
    new_causal_episode_requires_new_decision: true

  publication:
    include_definition_version: true
    include_data_cutoff: true
    include_maturity_window: true
    include_detection_coverage: true
    no_unqualified_breach_claim: true
~~~

This is an **illustrative DSL** for policy metrics, not an out-of-the-box configuration for any DLP vendor, SIEM, or Prometheus setup.

### 5.3. Measurement contracts must be reviewed alongside policies

If a new policy alters `bulk_export_threshold`, alert/violation counts may shift despite identical user behavior. Dashboards must annotate rule-change dates, coverage shifts, and triage model updates, or recompute comparable periods when permitted raw event metadata is available.

### 5.4. Never treat incident count as a "must hit 0 at all costs" target

A standalone KPI can incentivize disabling DLP sensors, muting rules, or avoiding opening cases. Combine prevention, detection, coverage, triage latency, disclosure outcomes, and data minimization to measure effectiveness accurately.

## 6. How is an incident identified?

Deduplication cannot rely solely on message text, email sender, or raw file hash. A **canonical incident identity** must represent **the same episode/related action chain** with explicitly documented decision rules.

### 6.1. Correlation dimensions

- Trusted actor/workload identity, not merely user-supplied email.
- Source dataset/asset lineage and classification.
- Tenant/workspace/account and owner.
- Intended and actual recipient/destination.
- Action type: email, upload, export, share, print, API, commit.
- Policy rule and approval status at occurrence time.
- Causal workflow/case/request/job or file resource identity.
- Temporal proximity and state/attempt sequence.
- Effective transfer state and known derivatives.
- Sensor/provider event IDs and dedup history.

### 6.2. Multi-layer deduplication

~~~text
Raw observations
  -> idempotent event dedupe by provider_event_id
  -> link equivalent sensor observations to action_ref
  -> correlate action_refs into causal episode
  -> map episode to canonical incident_ref after triage
  -> publish distinct incident count
~~~

Two sensors seeing one upload do not produce two independent incidents. Three consecutive uploads by the same actor/asset/recipient can form one case while keeping `attempt_count=3`. Conversely, two separate data disclosures to distinct recipients with distinct impacts may require two cases despite the same user and file.

### 6.3. Do not use a single fixed time window to merge everything

One actor creating two different files 30 seconds apart is not automatically one incident; retrying the same file 60 minutes later may still be one episode. Rely on evidenced identifiers, purpose/recipient, and triage; time windows are correlation hints, not absolute oracles.

### 6.4. Record merge/split decisions

When merging two cases after triage, retain `merged_into` and history so alerts/evidence are not lost. When splitting one case into two independent incidents, log the causal rationale and time basis. Historical metrics require audited recalculation rather than silently altering numbers.

### 6.5. Never hash PII as a public incident ID

Hashed emails or user IDs can still be guessed. Use opaque/random canonical refs, protected mappings, and RBAC. Never put full recipient addresses, customer-named filenames, or signed URLs into Prometheus labels.

## 7. Incident lifecycle and inclusion criteria

### 7.1. Illustrative state machine

~~~mermaid
flowchart TD
  A["Sensor match / raw event"] --> B["Normalized alert"]
  B --> C["Deduplicated investigation case"]
  C --> D{"Triage decision"}
  D -->|"Approved / false positive"| E["Excluded; detector analytics"]
  D -->|"Insufficient evidence"| F["Pending review"]
  D -->|"Policy violation verified"| G["Validated DLP incident"]
  G --> H["Impact: prevented / delivered / unknown"]
  H --> I["Containment and copy/recipient review"]
  I --> J["Closed with scope & evidence"]
  F --> D
  J --> K["Reopen if new evidence / recurring episode"]
  K --> C
~~~

### 7.2. Non-interchangeable states

| State | Meaning | Included in confirmed count by default? |
|---|---|---|
| `SENSOR_EVENT` | Technical observation | No |
| `ALERT_OPEN` | Policy detector emitted signal | No |
| `TRIAGE_PENDING` | Violation not yet confirmed | No; report pending |
| `APPROVED_ACTIVITY` | Activity within scope/purpose | No |
| `FALSE_POSITIVE` | Rule matched erroneously/inappropriately | No |
| `DUPLICATE_MERGED` | Duplicate case | No extra count |
| `VALIDATED_POLICY_INCIDENT` | Meets DLP policy violation criteria under contract | Yes |
| `IMPACT_UNKNOWN` | Violation verified, exposure undetermined | Can count incident; do not count confirmed disclosure |
| `PREVENTED_NO_DELIVERY_OBSERVED` | Blocked with no delivery observed in evidence scope | Incident/near miss per contract; not automatically a breach |
| `DELIVERY_OBSERVED` | Destination received payload per source | Check classification/scope to determine confirmed disclosure |
| `CONTAINED` | Ongoing exposure stopped along verified path | Retains incident count |
| `CLOSED` | Workflow closed with evidence/exceptions | Retains incident count |
| `REOPENED` | New evidence or continued handling | Does not auto-increment count if same case |

### 7.3. Separate handling state from impact state

A case may be **closed operationally** while backup/recipient confirmations remain pending under an approved policy. Conversely, a case may remain under investigation even after delivery is confirmed. Store `investigation_state`, `policy_decision`, `enforcement_outcome`, and `disclosure_assessment` independently.

### 7.4. Publish counts with maturity time windows

Triage may take several days; reporting “validated incidents detected this week” today can change as pending cases are reviewed. Record **data cutoff, maturity window, pending backlog**, and provisional/revised status.

### 7.5. Closing a case does not erase the incident from history

Last month's incident count typically measures incidents that occurred/were detected, and does not shrink when closed. A separate `open_incident_backlog` metric tracks unresolved work. Never confuse stock (currently open cases) with flow (new incidents in a period).

## 8. Outcome taxonomy: blocked, delivered, accessed, and unknown

### 8.1. Evidence-backed assurance levels

| Outcome | Example | What can be concluded |
|---|---|---|
| `ACTION_DENIED_PRE_TRANSFER` | Proxy blocked request pre-egress | Attempt was blocked at that point |
| `OBJECT_NOT_CREATED` | Export service refused file creation | No file generated by that workflow |
| `UPLOAD_ACCEPTED` | Vendor endpoint accepted request | Transfer reached endpoint; content needs verification |
| `EMAIL_SUBMITTED` | Mail relay accepted for processing | Does not prove recipient opened/received |
| `DELIVERY_CONFIRMED` | Destination/provider confirms delivery in scope | Payload reached recipient per contract/logs |
| `PUBLIC_ACCESS_CONFIGURED` | Anyone-link active | Access is possible via path |
| `PUBLIC_REACHABILITY_VERIFIED` | Authorized probe read test object/path | Publicly reachable along tested path |
| `DOWNLOAD_OBSERVED` | Reliable provider log records download event | Download activity observed |
| `EXFILTRATION_CONFIRMED` | Investigation proves out-of-scope data departure | Impact established |
| `NO_DELIVERY_OBSERVED` | No delivery seen in scoped logs | Does not absolutely prove zero receipt |
| `ENFORCEMENT_UNKNOWN` | Endpoint offline/proxy timeout | Cannot assert block or allow |

### 8.2. A blocked incident still holds prevention value

A DLP-blocked export attempt may warrant coaching, permission adjustments, workflow fixes, or behavioral review. Organizations can count it as `validated_prevented_incident` under contract while setting `confirmed_disclosure=false`. Do not discard significant near misses simply to lower counts.

### 8.3. DLP "allow" does not mean approved activity

An audit-only rule merely observes and lets transfers proceed even when purpose/recipient lack approval. Triage evaluates real policy, not binary enforcement actions.

### 8.4. Never infer confirmed exposure from "public share" alone

An open public link creates potential exposure without proving anyone downloaded it. Conversely, an exposed active credential carries abuse risk even before access logs appear. Separate incident likelihood/severity from observed impact.

## 9. Severity, confidence, and impact are three distinct fields

### 9.1. Severity grounded in risk and business context

| Factor | Question |
|---|---|
| Classification | Public/Internal/Confidential/Restricted? |
| Data volume | One contact or full DB dump? |
| Linkability | Can IDs/pseudonyms/free text identify individuals? |
| Destination | Approved processor, personal email, public endpoint, or unknown? |
| Effective access | Named recipient vs anonymous Internet? |
| Enforcement | Blocked pre-transfer or delivered? |
| Duration | How long was it exposed, and is start time known? |
| Tenant scope | Single tenant or multiple tenants? |
| Existing obligations | Privacy, contract, retention, legal hold, DR? |
| Containment | Can links be revoked / tokens rotated / sync stopped? |
| Copies | Are there downloads, CDN caches, vendor copies, forks, backups? |
| Actor trust | How trustworthy is actual user/service identity? |

### 9.2. Confidence measures evidence quality

A DLP detector matching an ID regex may have high policy-match confidence but low actual-sensitive-data confidence if a test fixture mimics the format. A CASB sensor may have high confidence in an upload event without knowing which copies the vendor stored. Evaluate and store `detection_confidence`, `classification_confidence`, and `impact_evidence_quality` separately.

### 9.3. Never define "Critical" by event count

One public full customer dump can be Critical; 500 pre-egress blocked attempts might represent a recurring governance issue with a different impact profile. Prioritize by **data risk and observed/possible consequences**, not raw event or incident volume.

### 9.4. Severity can change after triage

If a case starts `medium` because it looked synthetic and later verification confirms production customer raw data, severity rises. Severity charts may shift historically depending on **snapshot-of-severity** vs **current-severity** contracts; annotate and audit decision changes.

## 10. Classification and source provenance define incident meaning

### 10.1. A policy match must link back to the data source

A file named `customers.csv` can contain real data, synthetic fixtures, or stripped identifiers. Filename or regex alone is insufficient. DLP signals should link to **source asset, classification label, data categories, transformation history, and approved sharing scope**.

| Metadata field | Purpose |
|---|---|
| `source_asset_ref` | Identifies source asset |
| `lineage_version` | Tracks which transformation produced output |
| `classification` | Effective sensitivity level |
| `classification_policy_version` | Explains label changes |
| `data_categories` | Contacts, payments, credentials, free text |
| `synthetic_provenance` | Pure fake test fixture vs transformed production |
| `approved_purpose_ref` | Processing purpose |
| `recipient_contract_ref` | Approved recipient |
| `record_scope_ref` | Allowed dataset/tenant/subject scope |
| `masking_contract_ref` | Whether output was filtered/masked per rules |
| `retention_ref` | Retention duration and hold obligations |
| `approval_ref` | Active exception conditions |

### 10.2. Masked data can still trigger incidents

An export with masked emails that preserves unique account IDs, exact timestamps, and ZIP codes can still permit re-identification. Sending it to a recipient without purpose/contract can still violate DLP. Do not assign `no_sensitive_data` merely because no email strings matched.

### 10.3. Classification drift must trigger re-evaluation

Suppose a document was labeled Internal and made public under an exception; later it is overwritten with restricted customer records while the share link stays identical. **Content/label change** events must re-trigger DLP assessment rather than watching only new sharing events.

### 10.4. Content inspection must not spawn extra copies

A DLP engine might download files to scan, forward payloads to another AI/DLP vendor, store snippets in evidence, or write them into logs. Monitoring itself must obey **minimization, authorization, retention, source labeling, and recipient governance**. Prefer metadata-first approaches and approved classifiers within proper trust boundaries; restrict and minimize samples to strict necessity.

## 11. Classifying incidents by origin point and data flow

### 11.1. Email and collaboration

One email may carry multiple recipients, attachments, and forwarded replies. Correlation must use trustworthy email/message IDs, attachment/source refs, and per-recipient decisions. **One email sent to three recipients** can be one transfer episode with three impacted recipients rather than defaulting to `count=3` incidents. DLP blocking before SMTP handoff differs from messages accepted by relay or delivered.

### 11.2. Cloud/object storage and public sharing

Bucket ACLs, public website hosting, CDN routes, or `anyone_with_link` settings can create exposure without any new outbound upload event. DLP cases should combine config changes, effective audience evaluation, content classification, and access/download logs where available. A public grant may be blocked by a higher-level deny; avoid false confirmed exposures from grants alone.

### 11.3. APIs and bulk exports

One export request may produce multiple CSV parts, signed download links, or temporary objects; HTTP request counts, object copies, and incidents differ. Link job ID, approved field/row scope, tenant, recipient, retention, and delivery. Blocking before materialization is a prevention outcome; if an object sits in an accessible bucket, add copy/recipient reconciliation.

### 11.4. Endpoints: USB, clipboard, print, and screenshots

Endpoint agents may record attempts without knowing whether a user moved data via an unmanaged device or photographed the screen. Never treat missing events as zero copied data. Test policies using managed workspaces and authorized device permissions; never inspect private personal data on personal devices arbitrarily.

### 11.5. Git/CI and development artifacts

A secret in public Git history, CI logs, screenshots, heap dumps, or debug artifacts can emit repeated events across commit scans. Deleting the file at HEAD does not eliminate forks/caches/history. Incidents require root cause and copy scope rather than counting each scanner run as a separate breach.

### 11.6. Messaging and observability

Kafka records, dead-letter queues, access logs, tracing baggage, and APM can automatically capture sensitive payloads. API-gateway DLP sensors may miss broker/log sinks. An event fanned out to three sinks requires recipient representation rather than tracking only the source transport.

### 11.7. AI/LLM, RAG, and model services

Someone might paste a contract into a personal chatbot, an app might send an unredacted prompt to an LLM provider, a tool agent might export data via a function call, or a RAG pipeline might leak chunks into prompts/logs. DLP detectors must understand **payload, recipient/provider, policy-allowed purposes, logging/retention terms, tool egress, and data classification**. A model safety filter does not mean the provider never received the input.

### 11.8. Vendor-to-vendor transfers

A processor may forward data to a subprocessor or copy it into another SaaS connector. A receipt/contract does not guarantee DLP visibility. Maintain vendor inventories, audit/incident notification agreements, and `external_channel_coverage_unknown` states when direct sensors are absent.

## 12. Multi-tenant and multi-subject scope: avoid arbitrary inflation

### 12.1. Incident grain differs from affected-tenant grain

One file containing data from tenants A and B uploaded once can be **one incident case** with two impacted tenants. If each tenant needs its own impact report, use an `incident_affected_scopes` relationship table rather than duplicating the canonical case in the global incident count.

### 12.2. Quantitative example

~~~text
Episode 1:
  Source: export job E1
  Action: upload file F1 to unapproved destination D1
  DLP observations: endpoint event, proxy event, CASB event
  Affected tenants: A, B
  Triage: one validated policy incident
  Incident count (global) = 1
  Event count = 3
  Affected-tenant memberships = 2
  Confirmed disclosures = depends on delivery evidence
~~~

When dashboards break incidents down by tenant, Episode 1 can appear in both tenant groups. **Total tenant-group counts = 2**, yet the global distinct count remains 1; never sum per-group counts to infer global incidents.

### 12.3. Restrict access to incident metadata

Even without leaking file contents, exposing recipient names, peer tenant IDs, legal holds, or record counts across tenants leaks sensitive metadata. Apply trusted tenant scoping, role-based case access, and protected affected-scope mappings.

### 12.4. Purpose validity can vary by tenant

An export covering tenants A/B might be authorized for A while unapproved for B. Triage must store **approved_vs_unapproved_scope** per membership rather than applying the same violation uniformly to every row inaccurately.

### 12.5. Never trust requester-supplied tenant headers as truth

DLP webhooks or HTTP requests carrying a client-supplied `X-Tenant-ID` must be validated against trusted identity, resource ownership, and data lineage before publishing cases or triggering containment.

## 13. Measurement architecture: from sensors to incident metrics

~~~mermaid
flowchart TD
  A["Endpoint / email / CASB DLP"] --> E["Authenticated ingestion + dedupe"]
  B["Cloud/SaaS sharing monitors"] --> E
  C["API/export/DB event monitors"] --> E
  D["Git/CI/APM/AI egress telemetry"] --> E
  E --> F["Normalize event taxonomy"]
  G["Data catalog / classification"] --> H["Policy and recipient evaluation"]
  F --> H
  H --> I["Correlate action and episode"]
  I --> J["Case registry with canonical IDs"]
  J --> K["Triage: valid / approved / false / pending"]
  K --> L["Impact and containment states"]
  L --> M["Versioned measurement snapshots"]
  M --> N["Dashboard + Prometheus/SIEM"]
  J --> O["Response & copy/recipient reconciliation"]
  O --> J
  P["Coverage/health/last successful scan"] --> M
~~~

### 13.1. Sensor ingestion does not decide incidents

An email gateway or CASB can emit raw alerts. The central pipeline should verify sources, normalize identities, correlate events, and run **governed triage** before entering confirmed counts. Never let a connector field `severity=high` auto-promote to a confirmed incident.

### 13.2. Latency exists between discovery events and case state

A case may be classified hours or days later. Real-time `new_alerts` and weekly-cohort validated incidents therefore differ. Dashboards should present **provisional counts, pending backlogs, and last reconciled/cutoff timestamps**, never labeling fresh alerts as "final".

### 13.3. System of record for incidents

Use a canonical case registry with an audit trail or event-sourced state with reconciliation. Avoid counting from unstructured ticket titles or treating every SIEM alert document as an independent incident. If teams track cases across multiple tools, map case IDs and merge links into one canonical incident identity.

### 13.4. Retain sufficient evidence without defaulting to raw payloads

Normalized events should contain opaque asset/actor/recipient refs, policy version, outcome, confidence, timestamps, target type, and protected evidence pointers. Full email bodies, signed URLs, or raw customer files do not belong in the metric database.

### 13.5. Pipeline failures are independent signals

If the email DLP connector goes offline, falling incident counts do not prove better controls. Track `sensor_status`, event lag, dropped/unparsed events, permission errors, channel coverage, and alert on monitoring blind spots.

## 14. Normalized DLP events and provenance

### 14.1. Illustrative JSON event

~~~json
{
  "event_ref": "evt-dlp-opaque-42",
  "source_event_ref": "vendor-event-42",
  "sensor_ref": "approved-email-dlp",
  "sensor_contract_version": "sensor-v3",
  "event_type": "dlp.policy_match",
  "action_ref": "action-opaque-42",
  "source_asset_ref": "catalog/customer-contact-export",
  "asset_version_ref": "version-2",
  "tenant_scope_ref": "tenant-opaque-A",
  "actor_ref": "actor-opaque-9",
  "source_classification": "confidential",
  "matched_data_categories": ["customer_contact"],
  "destination_class": "external_unapproved",
  "recipient_ref": "recipient-opaque-X",
  "channel": "email",
  "operation": "send_attachment",
  "policy_ref": "dlp-approved-recipient-v4",
  "policy_match": true,
  "enforcement_action": "block",
  "enforcement_point": "pre_transfer_gateway",
  "delivery_evidence_state": "no_delivery_observed_at_gateway",
  "sensor_occurred_at": "2026-11-30T08:00:00Z",
  "received_at": "2026-11-30T08:00:02Z",
  "evidence_protected_ref": "protected/dlp-events/42",
  "raw_sensitive_content_in_event": false
}
~~~

All values are synthetic, not any specific vendor's schema. `delivery_evidence_state` describes only the gateway's scope; it does not guarantee no alternative delivery route existed.

### 14.2. Verify provenance and prevent spoofing

A public endpoint accepting `{"enforcement_action":"block"}` could be invoked by an attacker to disguise a real incident. Verify provider identity (signing/mTLS/OAuth per contract), transport, tenant/account, schema version, event ID, and replay protection before persisting or computing metrics.

### 14.3. Missing fields must not become negative evidence

If a sensor sends only `action=block` with no timing context, never fabricate `no_delivery=true`. If classification is unknown, record `classification_unknown` for review; never default to Public.

### 14.4. Sensitive metadata still requires controls

`actor_ref`, `source_asset_ref`, and `recipient_ref` can be linkable. Restrict access, retention, and auditing on the event store; keep full IDs out of metric labels and Slack alerts. Email hashes are not automatically anonymous.

### 14.5. Timestamp semantics

- `occurred_at`: when the sensor observed the activity, not necessarily actual first exposure.
- `received_at`: when the collector ingested the event.
- `first_detected_at`: initial case milestone per measurement contract.
- `triaged_at`: when violation vs false positive was decided.
- `contained_at`: when access restriction was verified.
- `closed_at`: when the case closed.
- `evidence_cutoff_at`: dataset cutoff used to compute reports.

Never mix timestamp semantics across quarters. When a source omits timezone, normalize/validate against trusted source contracts rather than guessing.

## 15. Correlation and suppression: when to merge, when to split?

### 15.1. Technical deduplication layer

Deduplicate by `sensor_ref + source_event_ref` (or equivalent provider identity). If a source resends the same event ID, ingest once while keeping retry/duplicate telemetry. If `source_event_ref` is unstable or absent, fall back per provider contract rather than using raw payload as a public dedup key.

### 15.2. Equivalent-action correlation layer

An HTTP upload may be seen by CASB, network proxy, and endpoint agent. Correlate via request/job refs, trusted source/destination IDs, stable resource version, time proximity, and causal direction to resolve one action. Merge into `action_ref` while preserving all three observations and sensor confidences.

### 15.3. Incident episode layer

A single case may span multiple actions tied to the same purpose misuse (retries, alternative channels). Rules:
- Same workflow/asset/recipient/policy with close temporal coupling → merge candidate.
- Different recipient purpose, independent disclosure, or distinct root cause → split candidate.
- Repeated independent behavior after containment/closure → triage whether it constitutes a **new episode**.
- Never merge all events from one actor within 24h solely because of the same user.
- Never split cases by the number of files in a single bulk export within one episode, unless policy mandates per-file granularity.

### 15.4. Properly scoped suppression

| Situation | Appropriate choice |
|---|---|
| Controlled synthetic test | Tag test-case and exclude from production incident KPIs |
| Approved recipient/export | Approved activity, store decision reference |
| Known false-positive pattern | Fix detector + time-bound scoped suppression |
| Repeated identical sensor alerts | Deduplicate; retain event audit |
| Existing open case same episode | Attach observation; keep one incident identity |
| New affected tenant/version | Reassess impact; do not auto-suppress |
| Policy exemption expired | Re-open review; do not reuse expired approval |
| Sensor health degraded | Alert on coverage gap; never mute incident detection |

### 15.5. Suppression must not mask updated policies

If data classification rises from Internal to Restricted or recipient approval expires, re-evaluate rules. Never allow perpetual wildcard exceptions like `allow_*.csv` or org-wide ignores just to shrink dashboard counts.

### 15.6. Correlation rule changes must be versioned

Changing grouping from "one case per user/day" to "one per causal export episode" can cut counts sharply without any real risk reduction. Store `correlation_rule_version`, reprocess history when permitted, or annotate structural breaks. **Never claim real DLP improvement** from grouping changes alone.

## 16. False positives: detector quality and count distortion

### 16.1. Typical causes

- Regex matching test identifiers or dummy payment numbers.
- Approved data sent to the right processor while the recipient allowlist lags.
- DLP triggering on a sensitive filename when content is a public catalog.
- Hashed customer ID in a non-linkable context with outdated risk rules.
- Public link blocked by a higher-level deny, rendering reachability claims false.
- Sandbox test events leaking into production telemetry.
- Stale or erroneous source classification labels.
- Sensor replaying historical events after an upgrade.
- Overly broad policy rules false-matching benign text.

### 16.2. False positives do not prove everything is safe

A false email signal does not rule out data leaking via an unmonitored API or public bucket. Fix detection rules/provenance while maintaining coverage/triage. Never auto-set every future pattern match to `ignore` off one case.

### 16.3. Important secondary quality metric

\[
\operatorname{TriagePrecision}
=
\frac{\text{validated policy incidents in reviewed cases}}
     {\text{all reviewed candidates with a final decision}}
\]

If using a case-level denominator, deduplicate first; never compare raw alert denominators directly against incident cases. Precision applies **only to reviewed cases**, carries selection bias, and does not measure recall.

### 16.4. "Not reviewed" is not "false positive"

When backlogs grow, never bulk-mark unreviewed cases as false positives to inflate precision. Keep `TRIAGE_PENDING` with priority/owner, age, and deadline. If sampling, publish selection methodology and confidence limits.

### 16.5. Feedback loop

Every substantiated false positive should examine detection logic, approved recipient mappings, classification sources, test fixtures, account/role context, and matching semantics. Maintain versioned regression tests instead of permanently muting a user/destination.

## 17. False negatives, blind spots, and zero-incident claims

### 17.1. Zero alerts does not prove zero leaks

Reasons:
- DLP is not deployed on a channel or account.
- Agent offline/disabled, egress occurring over a personal network.
- API/cloud connector lacks IAM permissions.
- Payload encrypted/compressed/binary and uninspectable.
- Data embedded in images, PDFs, free text, encodings, or nested objects.
- SaaS-to-SaaS integrations and third-party exports outside visibility.
- Data newly labeled sensitive after the transfer occurred.
- Sensor checks file uploads only, missing public links/BI drill-through.
- Overly narrow regex rules missing linkable identifiers.
- Logs/sensor events dropped/rate-limited/backlogged.
- Credential abuse or unauthorized DB access occurring outside egress rules.

### 17.2. Coverage metrics to publish alongside incident count

| Coverage axis | Example |
|---|---|
| `sensor_coverage` | Email, endpoint, SaaS, cloud, API, Git, AI |
| `account_coverage` | Integrated cloud accounts/regions/tenants |
| `asset_coverage` | Classified datasets vs unknown assets |
| `channel_coverage` | Transfers, shares, exports, downloads, logs |
| `inspection_capability` | Text, binary, encrypted, image/OCR, structured |
| `event_delivery_health` | Dropped events, ingestion lag, webhook validity |
| `policy_enforcement_coverage` | Block/audit-only/monitor mode |
| `recipient_visibility` | Internal + vendor/subprocessor coverage |
| `lookback_window` | Available/retained historical events |
| `detection_test_coverage` | Synthetic positive/negative scenarios |

### 17.3. Separate sensor coverage from prevention effectiveness

A channel may have 100% sensor deployment running audit-only without blocking transfers. Conversely, a proxy with strict network rules may block egress while DLP telemetry is missing. Report **visibility**, **enforcement**, **policy**, and **operational health** separately.

### 17.4. Synthetic challenge tests

Place synthetic files/tokens in an isolated environment and run approved flows to verify DLP detects and blocks/warns per contract. Never use production customer data to test scans, never publish live tokens, and never bypass controls outside test scope.

### 17.5. There is no known denominator for all latent incidents

True incident recall is rarely measurable because total missed incidents are unknown. Track **synthetic scenario detection rate** or controlled audit sample coverage; never advertise “99.99% leak detection” based solely on test fixtures.

## 18. Triage workflow, responsibilities, and final decisions

### 18.1. Who does what?

| Role | Responsibility |
|---|---|
| DLP engineering | Detector quality, policy matching, sensor health |
| SOC/security | Incident triage, containment, technical evidence |
| Data owner | Source classification, approved purposes, scope |
| Privacy/records | Personal data impact, legal hold, retention and notification assessment |
| Application/platform owner | API/export/DB/CI root cause and fixes |
| Vendor management | Third-party contracts, deletion confirmations, escalation |
| Business process owner | Legitimate sharing workflows and usability |
| Auditor/governance | Measurement contract, traceability, and reported count quality |

### 18.2. Triage checklist

1. Verify sensor origin, event identity, and resource/account/tenant.
2. Deduplicate identical events/actions and link to existing cases.
3. Verify source data/labels/provenance and actual data categories.
4. Verify purpose, recipient, role, approval, contract, and retention.
5. Distinguish attempted, blocked, delivered, public-access config, and actual access evidence.
6. Assess data volume, blast radius, classification, and trust boundaries.
7. Decide `APPROVED`, `FALSE_POSITIVE`, `PENDING`, or `VALIDATED_POLICY_INCIDENT`.
8. Record severity, confidence, and impact outcome separately.
9. Execute authorized containment/copy reviews.
10. Record canonical case ref, decision rationale, approver, and policy version.
11. Identify affected scopes and external recipients.
12. Create prevention actions, tests, and post-incident reconciliation.

### 18.3. Avoid actor bias

A service account is not benign merely because it is automated; an employee is not malicious merely because an endpoint agent triggered. Rely on evidence, policy, and context. Audit access to actor attribution to prevent unnecessary privacy surveillance.

### 18.4. Containment need not wait for complete information

When a restricted customer export has a verified public path, revoke the unauthorized link or rotate secrets under approved incident controls before mapping every recipient. Still, never delete held data/logs improperly, never abuse broad root/admin rights out of scope, and never mark impact confirmed without evidence.

### 18.5. Pending triage needs an accountable owner

A case pending for 30 days is not “resolved by silence”. Assign an owner, reason, escalation path, and review deadline driven by **applicable policy/contract/law** rather than hardcoding an arbitrary universal number.

## 19. Formulas for Data Loss Prevention incident count

### 19.1. Canonical incident set

Let `I(W,v)` be the set of **distinct canonical incident IDs** satisfying measurement contract version `v`, with `first_detected_at` inside window `W` and in an eligible policy state at the specified data cutoff.

\[
\operatorname{DLPIncidentCount}(W,v)
=
\left|\operatorname{distinct}\left(I(W,v)\right)\right|
\]

Conditions:
- `W` is a half-open interval `[start,end)` in UTC if specified by contract.
- `v` fixes inclusion, dedup, and classification rules.
- `TRIAGE_PENDING` cases are excluded from confirmed counts and reported as backlog separately.
- Canonical IDs merged into another case must not be counted twice.
- `DATA_CUTOFF` fixes which state snapshot is evaluated when generating the report.

### 19.2. Outcome breakdowns preventing misinterpretation

\[
\operatorname{PreventedIncidentCount}
=
|\{i\in I:\operatorname{prevention}(i)=\mathrm{verified}\}|
\]

\[
\operatorname{ConfirmedDisclosureCount}
=
|\{i\in I:\operatorname{disclosure}(i)=\mathrm{confirmed}\}|
\]

One incident may involve **one blocked attempt and one delivered attempt**, appearing in both prevention-related incidents and confirmed disclosures by definition; never sum the two subsets to infer the global count. To enforce mutually exclusive groups, define a precedence-ordered `final_outcome_category` explicitly.

### 19.3. Alert-to-incident ratio

\[
\operatorname{AlertsPerIncident}
=
\frac{\text{alerts linked to validated incidents}}
     {\text{distinct validated incident count}}
\]

This measures **alert fan-out/triage workload**, not success rate or risk level. When the denominator is 0, return `N/A`; never divide by zero or report a misleading 0.

### 19.4. Comparable activity-normalized incident rate

~~~text
validated_incident_rate_per_10000_eligible_transfers
= 10000
  * validated_incidents_in_scope_and_window
  / eligible_transfer_attempts_observed_in_same_scope_and_window
~~~

If one case spans three attempts, an incident-level numerator over an attempt-level denominator must be interpreted cautiously. For a rate of **transfer episodes**, align the denominator to canonical episodes at matching grain. Scaling by 10,000 transfers is solely for readability, not a statutory threshold.

### 19.5. Coverage adjustment is not simple division

If monitoring covers only 70% of systems, you cannot simply estimate total incidents as `observed_count / 0.7` when channels vary in risk, volume, and policy. Separate statistical sampling/estimation may be reported with explicit assumptions and uncertainty, but **never mix estimates into the observed validated count**.

### 19.6. Incident counts by source, tenant, and classification

One incident may involve multiple tenants/data categories. Global counts use distinct IDs; per-dimension breakdowns count memberships. Sums across breakdowns **can exceed the global count**, especially for classification or tenant. Dashboards must display a clear note.

## 20. Measurement timing: occurrence, detection, validation, and closure

### 20.1. Align time windows to the question

| Time basis | Question | Pitfall |
|---|---|---|
| First attempted at | When did the behavior start? | Sensors may have blind spots |
| First detected at | When did the system detect it? | Historical discoveries bump counts |
| First triaged/validated at | When was the violation confirmed? | Triage lag builds backlogs |
| First delivered at | When did data reach recipient? | Evidence not always available |
| Contained at | When was ongoing exposure halted? | Multiple paths/copies may exist |
| Closed at | When did the workflow conclude? | Not the incident date |
| Reopened at | When did investigation resume? | Not automatically an independent case |

### 20.2. Half-open time windows

A daily UTC report uses `2026-11-30T00:00:00Z ≤ first_detected_at < 2026-12-01T00:00:00Z`. Half-open bounds ensure an event at exact midnight belongs to only one period. When displaying Vietnam local time, convert explicitly rather than silently changing the underlying contract while comparing numbers as identical periods.

### 20.3. Late-arriving evidence

An incident detected Nov 27 and validated Dec 2 belongs to the **Nov 27 cohort** if reports key by `first_detected_at` with a post-triage cutoff. Provisional November numbers adjust once the case validates: this is a **controlled restatement**, not an error when maturity/cutoff windows are published.

### 20.4. Discovering historical exposures

A public share created three months ago but first detected today has `first_detected_at=today`, while earliest plausible exposure start carries uncertainty. Never backdate the incident three months or claim it started today without evidence. Keep `first_known_exposure_at` and `first_detected_at` separate.

### 20.5. Current-open backlog is stock, not flow

`open_dlp_incident_backlog(t)` counts validated cases still unclosed at timestamp `t`. `new_dlp_incidents(W)` counts cases first-detected in `W`. A case open across two months remains **one case**, appearing in both monthly backlogs without becoming two new incidents.

### 20.6. Reopen policy

If new evidence pertains to the same episode and shifts impact, reopen the **same canonical ID**. If an independent new transfer happens after containment, triage as a new case. Base decisions on causal separation, not reopen timestamp alone.

## 21. SQL data model for an auditable incident registry

### 21.1. Separating events, cases, triage decisions, and affected scopes

~~~sql
-- Illustrative PostgreSQL DDL using opaque refs and synthetic metadata.
-- Production requires indexes, migrations, access controls, and constraints.
CREATE TABLE dlp_cases (
    incident_ref text PRIMARY KEY,
    canonical_incident_ref text NOT NULL,
    incident_state text NOT NULL,
    policy_decision text NOT NULL,
    severity text NOT NULL,
    enforcement_outcome text NOT NULL,
    disclosure_assessment text NOT NULL,
    first_detected_at timestamptz NOT NULL,
    last_observed_at timestamptz NOT NULL,
    contained_at timestamptz,
    closed_at timestamptz,
    policy_version text NOT NULL,
    correlation_version text NOT NULL,
    owner_ref text,
    evidence_ref text,
    updated_at timestamptz NOT NULL
);

CREATE TABLE dlp_events (
    event_ref text PRIMARY KEY,
    incident_ref text REFERENCES dlp_cases(incident_ref),
    sensor_ref text NOT NULL,
    provider_event_ref text NOT NULL,
    action_ref text,
    channel text NOT NULL,
    classification text NOT NULL,
    enforcement_action text NOT NULL,
    occurred_at timestamptz,
    received_at timestamptz NOT NULL,
    UNIQUE (sensor_ref, provider_event_ref)
);

CREATE TABLE dlp_affected_scopes (
    incident_ref text NOT NULL REFERENCES dlp_cases(incident_ref),
    affected_tenant_ref text NOT NULL,
    source_asset_ref text NOT NULL,
    recipient_ref text,
    impact_state text NOT NULL,
    PRIMARY KEY (incident_ref, affected_tenant_ref, source_asset_ref)
);

CREATE TABLE dlp_triage_history (
    decision_ref text PRIMARY KEY,
    incident_ref text NOT NULL REFERENCES dlp_cases(incident_ref),
    policy_decision text NOT NULL,
    reason_code text NOT NULL,
    reviewer_ref text NOT NULL,
    policy_version text NOT NULL,
    decided_at timestamptz NOT NULL,
    protected_evidence_ref text
);

CREATE TABLE dlp_metric_snapshots (
    metric_snapshot_ref text PRIMARY KEY,
    measurement_version text NOT NULL,
    data_cutoff_at timestamptz NOT NULL,
    generated_at timestamptz NOT NULL,
    coverage_status text NOT NULL,
    pending_case_count integer NOT NULL
);
~~~

This design **explains relationships**, not a complete production schema. `dlp_cases` needs constraints ensuring `canonical_incident_ref` points to a valid case or a dedicated merge-identity mechanism. Multi-tenant systems must enforce RLS/application authorization on cases/affected scopes, retention, protected evidence stores, and audited mutations.

### 21.2. Events do not always have an immediate incident

`dlp_events.incident_ref` may be NULL at ingestion prior to correlation. Preserve events without auto-counting them as incidents. Separate `action_refs`/`episode_refs` tables clarify correlation at scale.

### 21.3. Merges/splits require historical lineage

The example supports `canonical_incident_ref`; on merge, update canonical mapping while preserving decisions. In production, use `dlp_case_aliases` or immutable mapping history to preserve auditability rather than overwriting IDs and forgetting prior memberships.

### 21.4. Time-travel and reporting snapshots

If `policy_decision` changes on Dec 5, re-querying a Nov 30 report later yields different results. To reproduce historical reports, use **append-only decision history/as-of querying** or materialized frozen metric snapshots recording cutoff and measurement version. `dlp_metric_snapshots` above stores only metadata; persist computed counts or lock versions to truly reproduce reports.

### 21.5. Never store raw payloads in the registry

Columns should hold opaque identifiers, bounded classifications, outcomes, and protected evidence refs. Forensic samples belong in a restricted evidence vault with permissions, retention, minimization, and redaction. Never dump full emails, PII-laden file paths, or raw prompts into the DB for debugging convenience.

## 22. SQL queries computing incident counts at the right grain

### 22.1. Counting canonical validated incidents in a period

~~~sql
-- Illustrative: queries current registry state at runtime.
-- Strict historical cutoff reporting requires snapshots/as-of history.
SELECT
    COUNT(DISTINCT canonical_incident_ref) AS validated_dlp_incident_count
FROM dlp_cases
WHERE first_detected_at >= TIMESTAMPTZ '2026-11-01 00:00:00+00'
  AND first_detected_at <  TIMESTAMPTZ '2026-12-01 00:00:00+00'
  AND policy_decision = 'validated_policy_incident'
  AND incident_state <> 'duplicate_case_merged';
~~~

The query uses distinct canonical IDs to eliminate duplicate case refs. However, if an alias holds a different `first_detected_at` than the canonical case, resolve the **earliest canonical first-detection** before window filtering so one canonical incident cannot span multiple windows.

### 22.2. More accurate canonical time-basis CTE

~~~sql
WITH canonical_cases AS (
  SELECT
      canonical_incident_ref,
      MIN(first_detected_at) AS first_detected_at,
      BOOL_OR(policy_decision = 'validated_policy_incident'
              AND incident_state <> 'duplicate_case_merged') AS is_validated
  FROM dlp_cases
  GROUP BY canonical_incident_ref
)
SELECT COUNT(*) AS incidents_first_detected_in_window
FROM canonical_cases
WHERE is_validated
  AND first_detected_at >= TIMESTAMPTZ '2026-11-01 00:00:00+00'
  AND first_detected_at <  TIMESTAMPTZ '2026-12-01 00:00:00+00';
~~~

This CTE still reads the **current registry**, not historical state. Missing alias timestamps or linking issues require validation checks. Production queries should rely on a canonical case dimension with one verified `first_detected_at` instead of deriving everything from aliases.

### 22.3. Grouping by outcome without double-counting

~~~sql
SELECT
    disclosure_assessment,
    COUNT(DISTINCT canonical_incident_ref) AS incidents
FROM dlp_cases
WHERE policy_decision = 'validated_policy_incident'
  AND incident_state <> 'duplicate_case_merged'
  AND first_detected_at >= TIMESTAMPTZ '2026-11-01 00:00:00+00'
  AND first_detected_at <  TIMESTAMPTZ '2026-12-01 00:00:00+00'
GROUP BY disclosure_assessment;
~~~

Ensure exactly one **authoritative current outcome per canonical ID** before aggregating. If aliases hold differing outcomes, this query counts one canonical incident in multiple outcome buckets. Use a canonical case table/CTE with resolved outcomes, and do not sum buckets as exclusive without a defined rule.

### 22.4. Pending triage backlog

~~~sql
SELECT COUNT(DISTINCT canonical_incident_ref) AS triage_pending_cases
FROM dlp_cases
WHERE incident_state = 'triage_pending'
  AND policy_decision = 'undetermined';
~~~

This is a current stock metric. To measure pending items within a cohort, filter by `first_detected_at`; never blend it into validated counts.

### 22.5. Event fan-out per canonical incident

~~~sql
SELECT
    c.canonical_incident_ref,
    COUNT(DISTINCT e.event_ref) AS raw_events_observed,
    COUNT(DISTINCT e.sensor_ref) AS sensors_observing
FROM dlp_cases AS c
JOIN dlp_events AS e
  ON e.incident_ref = c.incident_ref
WHERE c.policy_decision = 'validated_policy_incident'
GROUP BY c.canonical_incident_ref;
~~~

Avoid `COUNT(*)` after joining `dlp_affected_scopes` to prevent multiplying events by tenant memberships. When joining multiple many-to-many tables, **aggregate each independently before joining**.

### 22.6. Per-tenant incident memberships

~~~sql
SELECT
    s.affected_tenant_ref,
    COUNT(DISTINCT c.canonical_incident_ref) AS affected_tenant_incidents
FROM dlp_cases AS c
JOIN dlp_affected_scopes AS s
  ON s.incident_ref = c.incident_ref
WHERE c.policy_decision = 'validated_policy_incident'
GROUP BY s.affected_tenant_ref;
~~~

Tenant-grouped counts must not be summed into a global total. Real queries must enforce viewer tenant authorization; never allow arbitrary `tenant_ref` querying by unauthorized clients.

### 22.7. Distinct blocked attempts observed

~~~sql
SELECT
    COUNT(DISTINCT e.action_ref) AS blocked_actions_observed
FROM dlp_events AS e
WHERE e.enforcement_action = 'block'
  AND e.received_at >= TIMESTAMPTZ '2026-11-01 00:00:00+00'
  AND e.received_at <  TIMESTAMPTZ '2026-12-01 00:00:00+00'
  AND e.action_ref IS NOT NULL;
~~~

This counts observed actions by `action_ref`, not incidents. If block telemetry cannot tell whether blocking occurred **pre-transfer or post-transfer**, do not label the metric `prevented_disclosures`.

## 23. Prometheus/OpenTelemetry: publishing metrics safely

### 23.1. Difference between counter and gauge

- **Counter** for newly validated incidents at triage time or ingested events: measures throughput, yet faces corrections under duplicates/reclassifications/retractions without a reconciliation strategy.
- **Gauge** for incidents in a rolling/reporting window or current open backlog recomputed from the canonical registry.
- **Histogram** for triage/detection/containment latency within appropriate scopes.
- **Health/coverage gauge** for sensor uptime, last success, ingestion lag, and known blind spots.

Because canonical incident counts can restate after merges/false positives, a gauge driven from the authoritative registry/materialized report is usually cleaner than incrementing a counter on every alert.

### 23.2. Illustrative metric series

~~~text
# Synthetic values solely to illustrate semantics.
dlp_validated_incidents_in_window{period="2026-11",severity="high",channel_group="external_transfer"} 12
dlp_validated_incidents_in_window{period="2026-11",severity="critical",channel_group="public_sharing"} 2
dlp_current_open_incidents{severity="high"} 4
dlp_triage_pending_cases{channel_group="email"} 7

dlp_policy_match_events_total{sensor_class="email",action="blocked"} 138
dlp_unique_blocked_actions_total{channel_group="email"} 91
dlp_confirmed_disclosures_in_window{period="2026-11"} 3

dlp_sensor_coverage_ratio{channel_group="email"} 0.98
dlp_sensor_coverage_ratio{channel_group="cloud_saas"} 0.76
dlp_ingestion_errors_total{sensor_class="casb",reason="auth_failure"} 4
dlp_last_successful_ingestion_timestamp_seconds{sensor_class="email"} 1796000000
~~~

`period` labels require bounded retention to prevent unbounded series cardinality, or store monthly reports in dashboards/data warehouses instead of Prometheus. When severity/channel groups overlap in membership, **never sum all series** into global incidents unless dimensions are contractually mutually exclusive.

### 23.3. Avoid high cardinality and sensitive data

Never put `incident_ref`, `actor_ref`, email, destination URL, file path, customer ID, secret fingerprint, or tenant-sensitive names into Prometheus labels. Choose bounded values: severity, channel group, environment, classification tier, policy category, normalized outcome. Full evidence stays in the RBAC-protected case store.

### 23.4. Separate real-time event telemetry from case-based metrics

`dlp_policy_match_events_total` is a signal counter; `dlp_validated_incidents_in_window` reflects triage/reconciliation. Never display both under the same "DLP incidents" label for dashboard convenience.

### 23.5. Stale data risks

Stopped exporters can leave stale samples; when sensors go offline, flat or dropping counts do not prove fewer incidents. Publish `last_reconciliation_at`, `sensor_coverage`, `pending_case_count`, dataset cutoff, and stale-data warnings.

### 23.6. DLP pipeline traces/logs also require DLP

A classifier may log matched snippets (emails/secrets) into exception logs or span attributes. Test log allowlists, tracing baggage, vendor APM, alert payloads, and retention so **the measurement pipeline does not create new incidents**.

## 24. Dashboards: displaying incident counts alongside certainty

### 24.1. Recommended views

| Dashboard component | What it answers |
|---|---|
| Validated DLP incident count | How many distinct incidents under the contract? |
| Pending triage backlog | How many cases still lack decisions? |
| Confirmed disclosure cases | How many cases have evidence of actual disclosure? |
| Prevented incident cases | How many cases carry evidence of pre-transfer block? |
| New alerts vs cases | Detector noise/duplication ratio? |
| Severity/classification | Which data types concentrate risk? |
| Channel/source/destination | Which egress paths need stronger prevention? |
| Affected tenant/subject scopes | Multi-tenant/group impact without inflating global count |
| Time to triage/contain | Response effectiveness and bottlenecks? |
| False-positive review rate | Operational triage burden from detectors? |
| Synthetic detection coverage | Are test patterns being missed? |
| Sensor health and blind spots | What share of channels/accounts is covered? |
| Policy version changes | Did counts shift due to rule changes or behavior? |
| Copy/recipient reconciliation | Where do unresolved data copies still reside? |
| Historical restatements | Which periods shifted due to triage/merges? |

### 24.2. KPI tiles require explicit metadata

A “**12 DLP incidents**” tile should display:
- `definition_version=v1`.
- Reporting period and `first_detected_at` time basis.
- `data_cutoff_at` and provisional/final status.
- Included validated states.
- Scoped providers/environments.
- Pending triage count.
- Sensor coverage/known gaps.
- Link to role-authorized drilldown dashboard.

### 24.3. Never interpret trends along a single axis

A 40% monthly increase in incidents may reflect a new vendor connector, stricter policy, or quality improvements. A 50% drop may mean a sensor went offline. Analyze cohorts across **same-scope channels**, exposure volume, data sensitivity, detection coverage, and policy changes.

### 24.4. Do not compare teams when coverage/risk differ

A team with full DLP sensor coverage will log more reported incidents than an un-onboarded team. A "fewest incidents leaderboard" can reward blind spots. Evaluate within **coverage-adjusted context**, purpose risk, and responsiveness instead of raw rankings.

### 24.5. Dashboards are themselves data assets

Incident counts sliced by small tenant, user, subject category, or timestamp can reveal individual behavior or customer existence. Apply RBAC, k-anonymity/small-group suppression for broad audiences, analytics retention, and hide protected case refs from unauthorized viewers.

## 25. Alerting, SLOs, and DLP program effectiveness

### 25.1. Measure prevention and response, not just incident counts

| Operational metric | Interpretation | Limitation |
|---|---|---|
| `attempts_blocked_pre_transfer` | Actions blocked pre-egress per sensor | Not total attacks |
| `validated_prevented_incidents` | Distinct violation cases with prevention outcome | Not confirmed disclosures |
| `confirmed_disclosure_cases` | Cases with evidence of out-of-scope delivery | May understate total bytes/recipients if visibility lacks |
| `triage_latency` | Time from detection to decision | Policy backlogs can bias |
| `containment_latency` | Time from detection to verified containment | Does not equal erasing all copies |
| `unknown_enforcement_cases` | Unknown allow/block outcome | Must not be classified as prevented |
| `evidence_completion_rate` | Cases meeting schema evidence rules | Schema coverage does not guarantee adequacy |
| `policy_match_precision` | Validated matches / reviewed candidates | Selection bias |
| `synthetic_detection_rate` | Controlled test scenarios detected | Not true org-wide recall |
| `sensor_coverage` | Channels/accounts/assets with DLP deployed | Does not prove enforcement |
| `last_scan_age` | Age of inventory/scan data | Not exposure timeline |
| `reopened_case_rate` | Cases requiring further investigation | Depends on reopen policy |
| `recipient_cleanup_pending` | Known copies still awaiting disposition | Do not merge into DLP incident count |

### 25.2. Set SLOs by business risk and capability

Organizations can enforce tighter response targets for Restricted data/public Internet exposures than internal team warnings. Concrete deadlines must reflect **risk policy, staffing, contracts, and applicable law** rather than imposing one universal constant across all organizations.

### 25.3. Measure alert quality by actionability

A useful alert pinpoints asset/tenant, approved purpose, effective recipient, timestamp, policy version, current outcome, owner, and next action. An alert saying only “Sensitive data detected” without source/recipient builds backlogs without reducing risk.

### 25.4. Rising alerts sometimes signify better detection

Deploying a new cloud egress sensor can raise incident counts by uncovering historical blind spots. Annotate rollout milestones and compare matched cohorts. Never infer worsening controls from raw counts alone.

### 25.5. Drops in counts can be an outage warning

If `dlp_policy_match_events_total` plunges alongside `sensor_coverage` dropping to 40%, that is monitoring degradation rather than data-protection success. Trigger health alerts on connector failures, expired tokens, queue backlogs, or disabled SIEM rules.

### 25.6. Never auto-delete solely because an incident fired

DLP spotting a sensitive file in a public bucket does not make wiping the entire bucket safe or lawful. Appropriate containment is revoking public access, restricting routing, rotating secrets, and blocking egress; deletion must pass retention/legal hold/DR/tenant checks.

## 26. Evidence vault, privacy, and data minimization in metrics

### 26.1. DLP evidence can itself become a sensitive data copy

A DLP vendor may capture matched snippets, content samples, file hashes, email headers, recipients, user IDs, or full files. Unnecessarily dumping entire payloads into SOC tickets/SIEM **amplifies leak risk and multiplies data copies**.

### 26.2. Minimum-necessary evidence

| Evidence field | Should store? | Notes |
|---|---|---|
| Opaque incident/event refs | Yes | Protected mapping |
| Rule/policy version | Yes | Needed to reproduce decisions |
| Source asset/lineage ref | When needed | Avoid raw filenames with PII |
| Classification/data category | Yes | Bounded tags |
| Actor/destination opaque refs | When needed | RBAC and retention |
| Enforcement point/outcome | Yes | Distinguish observed vs inferred |
| Timestamps/case decisions | Yes | Normalize timezone |
| Data volume band | When needed | Avoid exact customer row dumps unless necessary |
| Provider operation/audit ref | Yes | Protected pointer |
| Raw email body/file bytes | Not by default | Exception-only with authority |
| Active secret/token | No | Rotate/revoke; keep out of metrics |
| Signed URL | No | Bearer capability |
| Customer contact values | Not by default | Minimization |
| Full webhook payload | Only when security evidence strictly requires it | Restricted vault, TTL/hold |

### 26.3. A post-triage audit event

~~~yaml
dlp_triage_audit_event:
  event_ref: evt-dlp-triage-42
  incident_ref: DLP-INC-OPAQUE-42
  canonical_incident_ref: DLP-INC-OPAQUE-42
  occurred_at: 2026-11-30T08:40:00Z
  decision: validated_policy_incident
  policy_version: dlp-monitoring-v4
  decision_reason_code: unapproved_external_recipient
  data_classification: confidential
  affected_tenant_scope_ref: protected/affected-scopes-42
  enforcement_outcome: blocked_pre_transfer
  disclosure_assessment: not_confirmed_for_observed_transfer
  evidence_ref: protected/dlp-evidence/42
  reviewer_ref: privacy-security-reviewer
  data_cutoff_at: 2026-11-30T08:40:00Z
  raw_customer_payload_in_audit: false
  raw_signed_link_in_audit: false
~~~

`not_confirmed_for_observed_transfer` only states no confirmed disclosure evidence exists on the observed path; it does not prove zero exposure across all channels.

### 26.4. Evidence integrity and access control

- Verify provider callback origin/signatures per contract.
- Protect logs/receipts against unauthorized tampering/deletion; audit corrections.
- Separate permissions to view incident metadata from permissions to read forensic contents.
- Align retention to incident purpose/records holds rather than keeping raw evidence forever.
- Avoid attaching data copies across multiple tickets/chats/PRs.
- Hashes/fingerprints can be linkable; do not treat them as anonymous by default.
- Never abuse an audit retention exception to retain full production payloads permanently.

### 26.5. Dashboards should not rank individuals publicly

Per-employee DLP event volume can mislead when roles handle heavy or approved export workloads. Restrict actor-level analytics, weigh purpose/workload and fairness, and never treat raw counts as proof of motive or misconduct without investigation.

## 27. Retention, deletion, copies, and the incident lifecycle

### 27.1. DLP incidents frequently leave generated copies behind

An export may materialize in a bucket before a link goes to a vendor. An email may be downloaded, a notebook shared, a Git commit forked, or a public CDN cache populated. `DLPIncidentCount=1` does not indicate **how many copies require cleanup**.

### 27.2. Related metrics with different units

| Metric | Unit |
|---|---|
| `dlp_incident_count` | Canonical incidents |
| `dlp_affected_asset_count` | Distinct affected source assets |
| `dlp_affected_tenant_count` | Affected tenants |
| `dlp_known_external_recipient_count` | Known recipients |
| `dlp_known_copy_target_count` | Copy locations in incident scope |
| `dlp_pending_copy_deletion_count` | Targets pending disposition |
| `dlp_confirmed_disclosure_count` | Incidents with confirmed disclosure |
| `dlp_notification_workflow_count` | Separate decisions/tasks, not incidents |
| `dlp_evidence_retained_copy_count` | Separately governed evidence objects |

One incident might require cleaning 10 known copies and three recipients. Do not multiply DLP incidents by copy count, yet do not close out cleanup obligations simply because the incident was counted.

### 27.3. Stop re-ingestion to prevent recurrence

If CRM/export schedulers or webhook retries keep regenerating file/recipient copies post-containment, apply **source suppression, purpose checks, versioned deletion barriers, approved job changes, and replay gates**. Reopening a case for the same root cause should not blindly increment counts; if data is sent to a new recipient post-containment, triage as a new episode.

### 27.4. Soft deletion, backups, and legal holds

Removing an active share link does not erase downloaded copies or provider backups. A DLP incident can be operationally contained while copies remain `RETENTION_WITH_REASON` or `VENDOR_CONFIRMATION_PENDING`. Case closure statements must separate **active exposure contained** from **all copies resolved**.

### 27.5. Restores can resurrect the problem

An old snapshot with a public ACL or deleted subject records can be restored, reintroducing sensitive data into QA/API/BI. Test restore gates enforcing the current deletion ledger, data classification, and access policy. Whether `DLP incident count` rises depends on episode correlation; `restore_policy_violation_count` is a key companion metric.

### 27.6. Never treat deletion confirmations as proof of zero breach

A vendor receipt confirming deletion of an active contact demonstrates target remediation, not that unauthorized access never occurred beforehand. Incident exposure assessment and deletion confirmation are distinct evidence domains.

## 28. Policy as code for DLP incident metrics and triage

~~~yaml
dlp_incident_metrics_policy:
  id: dlp-incident-count-v1
  owner: security-data-governance
  effective_version: 2026-11-30-v1

  scope:
    metric_unit: distinct_canonical_incident_case
    classification_policy_ref: governance/data-classification
    approved_purpose_and_recipient_ref: governance/data-sharing
    sources:
      - email_dlp
      - endpoint_dlp
      - cloud_and_saas_dlp
      - api_export_monitoring
      - git_ci_secret_and_data_scans
      - messaging_and_observability
      - ai_and_vendor_egress
    missing_source: coverage_gap_not_zero

  event_ingestion:
    authenticated_provider_source: required
    schema_and_account_mapping: required
    event_dedupe: required
    action_episode_correlation: required
    versioned_rules: required
    original_sensitive_payload_in_metrics: prohibited

  incident_decision:
    human_or_governed_automated_triage: required
    require_classification_and_approved_scope_review: true
    include:
      - validated_policy_incident
    exclude:
      - false_positive
      - approved_activity
      - duplicate_case_merged
    pending: report_separately
    reopening_same_episode: no_extra_incident
    split_or_merge: preserve_audit_history

  outcomes:
    blocked_attempt_not_confirmed_disclosure: true
    no_observed_delivery_not_proof_of_absence: true
    unknown_enforcement: separate_state
    confirmed_disclosure_requires_evidence: true
    multi_tenant_memberships_not_new_global_incidents: true

  measurement:
    cohort_by: first_detected_at
    timezone: UTC
    interval_semantics: half_open
    data_cutoff_and_maturity_window: required
    contract_and_correlation_versions: required
    historical_restated_counts: annotate
    current_open_backlog_separate_from_new_incidents: true

  safeguards:
    actor_and_recipient_refs: opaque_and_restricted
    raw_customer_values_in_logs_or_metrics: prohibited
    raw_signed_urls_in_alerts: prohibited
    physical_delete_without_hold_review: prohibited
    evidence_retention_ref: policies/dlp-evidence

  reporting:
    include:
      - validated_incident_count
      - pending_case_count
      - prevented_incident_count
      - confirmed_disclosure_count
      - false_positive_quality_metrics
      - channel_and_sensor_coverage
      - ingestion_freshness
      - recipient_and_copy_followups
    no_unqualified_data_breach_claim: true
    no_user_credential_metric_labels: true
    no_automatic_zero_safe_claim: true

  review_on:
    - new_dlp_vendor_or_sensor
    - policy_or_classification_change
    - case_correlation_or_merge_rule_change
    - new_data_recipient_or_export_channel
    - provider_outcome_semantics_change
    - legal_hold_or_retention_change
    - unusual_count_drop_with_coverage_gap
    - reimport_or_restore_incident
~~~

This is an **illustrative DSL**, not a drop-in configuration for a SIEM or DLP product. Real implementations require policy engines, privileged review workflows, provider adapters, tests, and permission boundaries.

### 28.1. Rule precedence

1. Missing authorization/trusted actor/tenant or provider source → do not mark confirmed from unverified payloads.
2. No approved recipient/purpose for sensitive data → candidate violation requiring risk triage.
3. Detection state pending → exclude from confirmed incidents without dropping from backlog.
4. Substantiated false-positive/approved decisions → exclude from confirmed count.
5. Validated policy incident → count once per canonical ID regardless of alert volume.
6. Impact outcome and copy lifecycle are independent dimensions; they do not change incident count unless split/merged per contract.
7. Sensor health/coverage gaps → report explicitly, never infer `count=0`.
8. Auto-remediation executes only under scoped authority without breaking backups/holds or legitimate business flows.

### 28.2. Policy change governance

Adding a rule blocking personal drive uploads can spike event volume and incidents. Annotate rollout/measurement version rather than comparing before/after months as if coverage were static. Build synthetic positive/negative regression tests, obtain change approval, and maintain rollback plans if false positives disrupt operations.

### 28.3. Report-level validation

A monthly report must not be marked finalized if data cutoff, unknown totals, policy version, or critical sensor outages are omitted. Publish provisional/partial numbers with explicit gaps and follow-up owners rather than delaying indefinitely or faking precision.

## 29. Test matrix for DLP incident count

Tests must use **synthetic subjects, mock/sandbox DLP sensors, destinations, and webhooks**. Never use production customer files, active credentials, or live public shares to simulate leaks.

### 29.1. Counting unit, duplicates, and correlation

| Test | Scenario | Expected |
|---|---|---|
| One validated case | One event, violation decided | Incident count = 1 |
| Three attempts same episode | Same actor/source/destination, three actions | One canonical incident, 3 attempts |
| Duplicate provider event | Same `source_event_ref` delivered twice | One raw observation identity |
| Same upload from two sensors | Endpoint + CASB observe same action | One action ref, one case |
| Five alerts one incident | Different detectors on same causal event | One validated incident |
| Same actor, unrelated assets | Two independent transfers | Two incidents when policy splits |
| Same file, two independent recipients | Transfers in distinct workflows | Review/possibly split |
| One file, ten affected tenants | One episode with memberships | Global count = 1 |
| One tenant, two separate incidents | Distinct causal episodes | Global count = 2 |
| Parent/child case merge | Alias points to canonical | No double-count |
| Split after investigation | One case split into two episodes | Recompute + audit |
| Reopen same case | New evidence on same episode | No extra count |
| New independent recurrence | Post-containment new recipient/episode | New count after review |
| Correlation rule changed | V1 vs v2 grouping | Version annotation/restatement |
| Provider resends after outage | Old event reingested | Idempotent |
| Event without stable ID | Vendor schema lacks ID | Fallback review; do not silently count |
| Empty case with no events | Manually created ticket | Count only when validated per contract |
| Missing source/tenant map | Source identity unknown | Pending review |
| Case from two systems | SIEM + ticket duplicate | Canonical mapping |
| Event counted as case | 100 un-triaged raw alerts | Expected confirmed count ≠ 100 |

### 29.2. Policy decisions, outcomes, and impact

| Test | Scenario | Expected |
|---|---|---|
| Approved partner transfer | DLP regex match, valid contract | Exclude from violations |
| Synthetic test fixture | Test marker detected | Exclude from production incident count |
| False regex match | Non-sensitive file | False positive, no confirmed incident |
| Triage pending | Insufficient evidence | Pending separate |
| Validated blocked export | Pre-transfer denial verified | Incident/near miss per contract, no confirmed disclosure |
| Block after forwarding | Gateway reports block after delivery occurred | Do not mark prevented/no impact |
| Delivery confirmed | Unauthorized recipient received payload | Confirmed disclosure sub-metric |
| Email relay accepted | Only mail submission known | Do not infer opened/downloaded |
| Anyone-link configured | Public access possible | Potential exposure, not confirmed download |
| Higher-level access deny | Public ACL grant blocked by effective deny | Reassess reachability claim |
| Object disappeared after alert | Possibly moved/permission issue | Not necessarily deleted |
| Provider returned HTTP 202 | Deletion pending | Not closure of copy target |
| DLP audit-only | Rule allowed transfer, policy forbids recipient | Valid violation candidate |
| Enforcement unknown | Agent offline mid-transfer | Unknown, not blocked |
| No access log | Link public while logs missing | Actual access unknown |
| Raw secret in public repo | Valid real credential in history | Incident triage + revoke/rotate |
| Old Git commit scanned 20 times | Same known historical leak | Not 20 new incidents |
| AI provider prompt upload | Unapproved raw contacts sent to vendor | Incident per purpose/recipient scope |
| Approved masked export | Fields/rows within contract | No incident |
| Masking incomplete | Stable IDs and free text still sensitive | Sensitive policy review |
| Source classification upgraded | New label on existing public object | Re-evaluate current violation |
| Held data export | Legal hold applies to source | Hold is not blanket permission for external sharing |

### 29.3. Time, backlog, and reporting

| Test | Scenario | Expected |
|---|---|---|
| Exact midnight UTC | 00:00 at period boundary | Half-open membership counted once |
| Local timezone display | UTC vs Asia/Ho_Chi_Minh | Same underlying timestamp basis |
| Case validated later | Detected Nov, triaged Dec | Nov cohort restates with cutoff |
| First known exposure unknown | Public link creation time missing | Do not invent date |
| Closed case | Resolved in following month | Not recounted as new |
| Reopened case | Old incident reopened | Count unchanged for old episode |
| Open backlog | Case still under investigation | Stock counted at snapshot time |
| Policy v2 rollout | Stricter rule shifts matches | Annotate methodology change |
| New sensor deployed | Historical events uncovered | Coverage/rule attribution |
| Case merged after publication | Two aliases one canonical | Controlled restatement |
| Case split after publication | Separated independent incidents | Controlled restatement |
| Missing data cutoff | Monthly count irreproducible | Report validation fails |
| Unknown timezone from provider | Timestamp ambiguous | Review/normalize |
| Late event after retention | Original raw event missing | Preserve honest evidence gap |
| Severity changes | Medium → High after triage | Clear historical as-of/current semantics |
| Monthly sum of tenant groups | One case affects A and B | Not equal to global count |
| Incidents counted from alert docs | Alerts duplicated | Test catches overcount |
| Query joins events and scopes | Many-to-many rows multiply | `COUNT DISTINCT`/canonical pre-aggregation |

### 29.4. Sensor coverage, data minimization, and security

| Test | Scenario | Expected |
|---|---|---|
| Email DLP offline | Zero alerts during outage | Coverage warning, not zero-safe |
| CASB token expired | Permission denied | Sensor health alert |
| Events dropped by queue | Backlog/rate limit | Ingestion gap and reconciliation |
| Unsupported encrypted file | No content inspection | Unknown capability, not safe |
| New SaaS connector | Unregistered | Coverage discovery trigger |
| New subprocessor | Transfer chain altered | Contract/recipient review |
| Nested JSON PII | Regex-only scanner misses | Negative coverage finding |
| PDF/image data | Detector cannot inspect | Capability gap |
| Hashed customer IDs | Still linkable | Classification/risk assessment |
| Endpoint unmanaged | No agent allowed/installed | Explicit endpoint coverage gap |
| AI tool invocation | Sensitive data sent via tool | Egress contract test |
| Raw body in alert | Full contact/credential displayed | Privacy-safe schema test fails |
| Sensitive URL in metric label | Signed URL, email, user ID | Reject high-cardinality/PII |
| Forged webhook | Invalid source authentication | Reject without altering cases |
| Signed callback wrong tenant | Authenticated but wrong workspace | Reject/flag mismatch incident |
| Replay callback | Duplicate provider event ID | Idempotent |
| Out-of-order status | Closed arrives before pending | Monotonic/validated transition |
| Unauthorized tenant dashboard | A reads B's case | Deny |
| Evidence retention expired | No active hold | Disposition per policy |
| Evidence on legal hold | Requires restricted retention | Do not auto-delete |
| Raw data in test log | Only synthetic markers expected | No production data in QA pipeline |
| DLP scanner copies full file externally | Unapproved vendor | Treat as separate outbound data risk |

### 29.5. SQL and export regression tests

- [ ] Query counts distinct canonical IDs, not event or table row counts.
- [ ] Query uses the approved detection cohort time basis and half-open window.
- [ ] Merged aliases cannot cause counting across multiple months.
- [ ] Current-state queries are not presented as historical as-of without snapshots/history.
- [ ] Unknown states stay out of confirmed counts and inside pending backlogs.
- [ ] Outcome buckets are summed only when contractually mutually exclusive.
- [ ] Per-tenant groupings are not summed into global totals.
- [ ] False positives and approved activities are excluded only post-decision.
- [ ] Reopening the same episode does not increment cumulative distinct count.
- [ ] Confirmed disclosure requires separate verified evidence.
- [ ] Coverage drops and sensor errors display alongside incident counts.
- [ ] Exported dashboard data excludes raw PII, signed URLs, and credentials.

### 29.6. Synthetic test fixture

~~~yaml
dlp_metric_test_fixture:
  environment: isolated-dlp-sandbox
  measurement_contract_ref: dlp-confirmed-policy-incidents-v1
  observation_period:
    start: 2026-11-01T00:00:00Z
    end_exclusive: 2026-12-01T00:00:00Z

  cases:
    - incident_ref: CASE-C1
      canonical_incident_ref: CASE-C1
      decision: validated_policy_incident
      episode: blocked-customer-export
      tenant_refs: [TENANT-TEST-A]
      attempted_actions: [A1, A2, A3]
      sensor_observations_per_action: 2
      enforcement_outcome: blocked_pre_transfer
      disclosure_assessment: not_confirmed

    - incident_ref: CASE-C2
      canonical_incident_ref: CASE-C2
      decision: validated_policy_incident
      episode: unapproved-anyone-link
      tenant_refs: [TENANT-TEST-A]
      sensor_observations: 1
      enforcement_outcome: access_configured
      disclosure_assessment: unknown

    - incident_ref: CASE-C3
      canonical_incident_ref: CASE-C3
      decision: approved_activity
      episode: approved-delivery-partner
      sensor_observations: 1

    - incident_ref: CASE-C4
      canonical_incident_ref: CASE-C4
      decision: false_positive
      episode: synthetic-pattern-match
      sensor_observations: 1

    - incident_ref: CASE-C5
      canonical_incident_ref: CASE-C5
      decision: validated_policy_incident
      episode: confirmed-vendor-delivery
      tenant_refs: [TENANT-TEST-A, TENANT-TEST-B]
      sensor_observations: 2
      disclosure_assessment: confirmed

    - incident_ref: CASE-C6
      canonical_incident_ref: CASE-C6
      decision: triage_pending
      episode: unknown-upload
      sensor_observations: 1

    - incident_ref: CASE-C7
      canonical_incident_ref: CASE-C1
      decision: duplicate_case_merged
      duplicate_of: CASE-C1
      sensor_observations: 0

    - incident_ref: CASE-C8
      canonical_incident_ref: CASE-C8
      decision: validated_policy_incident
      episode: independent-new-destination
      tenant_refs: [TENANT-TEST-A]
      sensor_observations: 1
      disclosure_assessment: unknown

  expected:
    raw_sensor_observation_count: 13
    unique_blocked_actions_observed: 3
    validated_canonical_incident_count: 4
    validated_prevented_case_count: 1
    confirmed_disclosure_case_count: 1
    triage_pending_case_count: 1
    approved_activity_case_count: 1
    false_positive_case_count: 1
    duplicate_alias_extra_count: 0
    tenant_A_membership_count: 4
    tenant_B_membership_count: 1
    sum_of_tenant_memberships_equals_global_count: false
    sample_data_contains_real_customer_values: false
~~~

The fixture separates **13 observations**, **3 blocked actions**, and **4 validated canonical incidents**. In real metrics, each case carries timestamps and evidence refs; this fixture focuses on cardinality. Never test by transmitting real data over the Internet.

## 30. Case study: DLP incidents in a multi-tenant commerce platform

### 30.1. Context

A commerce platform operates tenants A/B, customer/support databases, object storage, analytics warehouse, CI/CD, support SaaS, third-party delivery, and a support LLM integration. DLP is deployed on the email gateway, cloud/CASB, endpoint agents, and outbound API gateway; Git scanners operate, whereas vendor subprocessor coverage remains incomplete.

~~~mermaid
flowchart TD
  A["Customer/order sources"] --> B["Support exports"]
  A --> C["Analytics data"]
  A --> D["Delivery API"]
  B --> E["Email gateway DLP"]
  B --> F["Cloud SaaS DLP"]
  C --> G["BI downloads"]
  D --> H["Approved logistics vendor"]
  B --> I["AI support prompt pipeline"]
  J["CI artifacts / Git history"] --> K["Secret & data scans"]
  E --> L["Central event ingest"]
  F --> L
  G --> L
  I --> L
  K --> L
  L --> M["Correlation + case registry"]
  N["Classification and purpose catalog"] --> M
  M --> O["Incident metric with coverage"]
~~~

### 30.2. Twelve key scenarios

**A — Export blocked three times:** A support agent in tenant A attempts to email a customer CSV to a personal address three times; both email and endpoint sensors detect the attempts. Available logs confirm the gateway blocked before message handoff.

**B — Public folder still open:** A support folder holding one restricted file is set to `anyone_with_link`; DLP fires an event, yet reliable external download logs are absent.

**C — Valid logistics transfer:** The app sends a shipping address to an approved delivery provider under contract; DLP matches a phone pattern, yet the transfer lies within approved scope.

**D — Regex match on synthetic fixture:** CI runs a synthetic document with a string resembling a government ID; the scanner warns inside an isolated test environment.

**E — Wrong recipient and two tenants:** One bulk export containing records for tenants A and B is uploaded once to an unapproved SaaS; the cloud provider confirms the file arrived in an out-of-policy workspace.

**F — Insufficient evidence:** The endpoint was offline during an upload; SIEM records network metadata without knowing payload or whether blocking succeeded.

**G — Duplicate SIEM case:** Another SOC analyst opens a case from proxy logs for event A while endpoint DLP already created the primary case.

**H — Independent new episode:** After case A was contained, the same actor uses a new channel and a different recipient to attempt pulling new data; causal evidence warrants a separate incident.

**I — Vendor backup pending:** The external SaaS in case E removes the active copy yet confirms backups/subprocessors are still pending cleanup.

**J — Restore from old snapshot:** QA restores deleted subject records, allowing the export service to regenerate a sensitive CSV; the DLP sensor fires only upon export request.

**K — Artificial metric drop:** An expired CASB token drops cloud DLP events to 0 while data export jobs continue running.

**L — Mid-month policy change:** DLP shifts from monitoring only bulk exports to checking small files containing restricted IDs; alert counts jump post-rollout.

### 30.3. Exercises

1. Apply the measurement contract to count events, attempts, incidents, confirmed disclosures, and pending triage across A–H.
2. Contrast A and G: when do duplicate sensors/cases not create a new incident?
3. Contrast A and H: when does recurring behavior form a new causal episode?
4. From B, explain why public access does not automatically prove downloads occurred.
5. For C, verify approved recipient/field/row purpose before calling a violation.
6. For D, specify how to exclude synthetic tests from production incident KPIs without muting real rules.
7. For E, represent affected tenant A/B memberships without double-counting the global case.
8. For F, record pending state and sensor coverage gaps instead of guessing blocked/allowed.
9. For I, separate incident counts from copy deletion confirmation and vendor backup obligations.
10. For J, design a restore/deletion ledger gate preventing resurrected copies/PII.
11. For K, design a dashboard health warning when counts drop due to missing collection.
12. For L, propose how to annotate policy changes and compare equivalent cohorts.
13. Write normalized event JSON for A, E, and K using opaque refs.
14. Write SQL counting distinct canonical IDs in `2026-11`.
15. Build a regression suite covering duplicate email/proxy/CASB events, wrong tenant, spoofed callbacks, and late triage.
16. Propose containment actions that avoid accidentally wiping backups or held evidence.
17. Design KPIs covering validated cases, confirmed disclosures, prevented cases, pending cases, coverage, and time-to-contain.
18. Draft a board-level report that does not treat DLP KPIs as statutory breach determinations.
19. Enumerate data copies spawned in case E and required SaaS/subprocessor evidence.
20. Run a retrospective aimed at eliminating unnecessary exports rather than merely lowering alerts.

### 30.4. Reference solutions under the selected measurement contract

| Scenario | DLP case status | Count as validated incident? | Confirmed disclosure? |
|---|---|---|---|
| A | Validated, blocked attempts | Yes: 1 | Not confirmed |
| B | Validated sharing violation | Yes: 1 | Access/download unconfirmed |
| C | Approved activity | No | Not a violation |
| D | Synthetic test/false production alarm | No | No |
| E | Validated with provider receipt | Yes: 1 | Yes within verified scope |
| F | Pending/unknown | Not yet | Unconfirmed |
| G | Duplicate merged into A | No extra count | Follows A |
| H | New independent episode | Yes: 1 | Depends on evidence |
| I | Copy remediation follow-up for E | Does not auto-create new case | Does not alter impact history |
| J | Separate restore policy violation investigation | Needs triage; no auto count | Do not infer |
| K | Monitoring coverage gap | Not a DLP incident from missing events alone | Unknown |
| L | Methodology/policy change | Not an incident itself | No |

Across illustrative A–H, there are **4 validated canonical incidents**, **1 confirmed disclosure case**, and **1 triage pending case**. Organization-wide real incident counts must also account for J and all uncovered channels; the numbers above hold strictly for the demo cases.

### 30.5. Sample report with explicit confidence

~~~yaml
dlp_incident_report:
  report_ref: DLP-MONTHLY-TEST-42
  metric_contract_ref: dlp-confirmed-policy-incidents-v1
  period_start_utc: 2026-11-01T00:00:00Z
  period_end_exclusive_utc: 2026-12-01T00:00:00Z
  data_cutoff_at: 2026-12-05T00:00:00Z

  observation:
    raw_sensor_events_in_fixture: 13
    unique_blocked_actions_in_fixture: 3
    validated_canonical_incidents: 4
    confirmed_disclosure_cases: 1
    triage_pending_cases: 1
    duplicate_cases_excluded: 1
    approved_cases_excluded: 1
    synthetic_false_positive_cases_excluded: 1

  coverage:
    email_and_endpoint: included_in_test
    cloud_saas: partial_due_to_connector_failure_case
    downstream_vendor_subprocessors: unknown
    policy_change_in_period: annotated

  report_state: provisional_scope_limited
  known_copy_followups:
    - vendor_backup_confirmation_pending
  statement:
    all_security_breaches_known: not_claimed
    no_unobserved_exfiltration: not_claimed
    raw_customer_records_in_report: false
~~~

Numbers are derived from the fixture for illustration; real systems require full case registry state and snapshot cutoffs. A report showing `cloud_saas: partial` must never proclaim "4 incidents is the complete total across all channels".

## 31. Runbook when DLP incident count spikes or drops unexpectedly

### 31.1. Step 1 — Verify whether the shift is measurement or reality

~~~text
incident metric anomaly
  -> inspect measurement contract version, cutoff and time basis
  -> compare known sensor coverage/ingestion health
  -> compare raw events, distinct actions, pending and validated cases
  -> check merge/split/reopen and false-positive decisions
  -> attribute policy/rule and provider rollout changes
  -> identify true new causal episodes and affected sources
  -> prioritize actual sensitive-data risk
  -> contain active exposure under approved authority
  -> reconcile copies, recipients and retention exceptions
  -> correct report and implement prevention/regression controls
~~~

### 31.2. Unexpected increases

| Signal | First question | Action |
|---|---|---|
| `validated_incidents +50%` | Was a new sensor/policy rolled out? | Split by same-scope cohorts |
| `raw_alerts +500%` while cases stay flat | Duplicate events/sensor retries? | Fix correlation/ingestion |
| `confirmed_disclosures rising` | Which recipients/copies received data? | Security/privacy incident response |
| `blocked_attempts rising` | Rule blocking valid workflow or real misuse? | Review policy and business need |
| `public sharing incidents rising` | New folder/CDN/link setting? | Verify effective audience |
| `CI secret incidents rising` | New test artifact or logging drift? | Credential rotation/source prevention |
| `AI egress incidents rising` | New vendor SDK/tool calling? | Egress contracts/prompt minimization |
| `cross-tenant incidents rising` | Authorization/export regression? | High-priority isolation testing |
| `pending triage rising` | Workload/owner/staffing bottleneck? | Prioritize and escalate |

### 31.3. Unexpected drops

| Signal | Risk of misinterpretation | What to inspect |
|---|---|---|
| Event count hits 0 | Sensor offline, not safer | Last-success and queue health |
| Validated cases drop | Growing triage backlog | Pending volume and case age |
| Alerts plunge right after rule change | Overly broad suppression | Rule revision, synthetic tests |
| Incident count drops after merges | Changed correlation granularity | Alias history and report restatement |
| Confirmed disclosures drop | Missing access logs or evidence | Investigation coverage |
| External leaks drop | Vendor connector lacks visibility | Contract/recipient coverage |
| High severity drops | Classification downgrade | Label quality and source data |
| DLP policy match rate drops | Export volume fell or data shifted channels | Activity denominator, new egress paths |

### 31.4. Step 2 — Triage incidents carrying active risk

Prioritize **out-of-scope accessible Restricted/Confidential data, active credentials, bulk exports, cross-tenant leaks, public links, and provider transfers**. Inspect current effective access, actual delivery evidence, owner, and legal/records obligations. Never wait for finalized aggregate counts before revoking active secrets or share links under authority.

### 31.5. Step 3 — Check copies and recipients

A DLP case can touch disseminated files, active vendor datasets, SaaS subprocessors, CI logs, Git history, caches, and backups. Build a target manifest keyed by source/tenant/recipient/version, keeping `pending` for unknowns. **Deleting an active file does not erase previously downloaded copies**. Where data is under legal hold, restrict access instead of unlawfully deleting.

### 31.6. Step 4 — Correct telemetry with evidence

If caused by duplicate provider events, fix deduplication while preserving the raw audit trail, add regression tests, and annotate restated monthly counts. If caused by a coverage outage, backfill authorized data, log the gap, and avoid confident claims across the unmonitored window.

### 31.7. Step 5 — Root-cause remediation and effectiveness review

- Why did the export generate raw data instead of a scoped projection?
- Were approval/purpose/recipient mappings in place?
- Were DLP rules aware of labels/sources and actual effective access?
- Were endpoint/server controls bypassed via privileged roles or misconfigurations?
- Are there unmonitored channels (AI, SaaS, CI, logs, mobile, cloud)?
- Were false positives triggered by synthetic/test data?
- Did the response reduce exposed copies and prevent re-import/restore?
- Were regression tests added to catch defects in the release pipeline?
- Did data owners change retention/purpose/labels requiring policy updates?

### 31.8. Step 6 — Proportionate closure reporting

Closure reports should include **distinct validated incident count, scope/period/version, pending count, sensor status, evidenced outcomes, verified actions, remaining copies/recipients, and unknowns**. Never infer “completely erased” or “no breach” merely from closing an incident case.

## 32. Common mistakes when measuring DLP incidents

| Mistake | Consequence | Correct approach |
|---|---|---|
| Counting every DLP event as an incident | Inflated count | Canonical case grain |
| One action seen by 3 sensors counted as 3 cases | Double-count | Equivalent-action correlation |
| Counting every blocked attempt as a breach | Wrong impact | Prevention vs disclosure |
| Counting every `200` upload as read by recipient | Overclaim | Delivery/read evidence scope |
| Treating public link = confirmed download | Overclaim | Exposure vs observed access |
| Missing logs = zero downloads | False assurance | Unknown evidence |
| "0 alerts" = zero incidents | Blind spots | Sensor/coverage reporting |
| Dismissing false positives directly at detector | Suppresses valid risks | Governed triage |
| Treating pending cases as false positives | Underreporting | Pending backlog |
| Counting approved transfers as violations | False positives | Purpose/recipient validation |
| Mixing synthetic fixtures into production KPIs | Noise | Test tags and scope |
| Number of email recipients = number of cases | Wrong grain | Affected memberships |
| Summing affected tenants into global total | Double-count | `COUNT DISTINCT` canonical case |
| Changing rules without annotations | False trend | Measurement versions |
| Keying by `closed_at` while labeling `detected` | Wrong cohort | Explicit time basis |
| Late triage failing to restate period | Underreports historical cohort | Cutoff/maturity policy |
| Reopened case always increments count | Duplicate history | Causal episode policy |
| Case merge deleting old audit trail | Lost evidence | Alias/decision history |
| SQL joining events × tenants then `COUNT(*)` | Overcount | Aggregate per grain |
| Summing non-exclusive outcome buckets | Inflated total | Document memberships |
| Incrementing counters on every alert | Drifts from verified incidents | Registry-derived stock/flow |
| Not separating open backlog from new incidents | Misleading charts | Gauge vs flow |
| Regex match = personal-data breach | Missing context | Classification and review |
| Treating masked data as anonymous | Linkability ignored | Risk/purpose check |
| Filename deciding sensitivity | Wrong label | Source lineage/content |
| Monitoring email only | Misses cloud/SaaS/AI/CI | Multi-channel coverage |
| DLP logs storing raw content | Spawns new leak copies | Metadata-only evidence |
| Using email as Prometheus label | PII/high cardinality | Bounded labels |
| Scanning raw files via unapproved vendor | Adds risky recipient | Data egress governance |
| Driving incidents to 0 by disabling rules | Blindness | Coverage + quality KPIs |
| Skipping root-cause analysis | Repeat incidents | Prevention and regression |
| Revoking active link while forgetting downloaded copies | False closure | Copy/recipient reconciliation |
| Deleting evidence under legal hold | Violates obligations | Restricted retention/hold |
| Failing to block restore/replay | Data resurrection | Deletion ledger gates |
| Using DLP incidents in place of statutory breaches | Compliance error | Separate legal assessment |
| Scorecards comparing teams without context | Bad incentives | Coverage/workload-aware review |
| Treating vendor receipt as absolute forensic proof | Overclaim | Scoped assurance |
| DLP pipeline accepting spoofed webhooks | Fake blocked/success states | Verify source and anti-replay |
| Reporting by current severity silently | Confusing history shifts | State snapshot semantics |
| Missing event IDs/contract versions | Unreproducible counts | Provenance/versioned ingestion |

## 33. Implementation checklist for DLP incident count

### 33.1. Metric definition and data governance

- [ ] Owner-approved metric contract with version and grain.
- [ ] Clear separation of raw events, alerts, blocked actions, policy incidents, and confirmed disclosures.
- [ ] Defined canonical incident identity, episode correlation, and merge/split rules.
- [ ] Distinct handling for reopening same case vs independent recurrence.
- [ ] Explicit inclusion/exclusion/pending states.
- [ ] Defined time basis, half-open window, timezone, and data cutoff.
- [ ] Maturity window/historical restatement policy for late triage.
- [ ] Annotations for measurement/policy/correlation rule changes.
- [ ] Never use DLP incident count directly as statutory breach count.
- [ ] Linked data classification, purpose, and recipient registries.

### 33.2. DLP pipeline and security

- [ ] Inventory of sensors/accounts/channels and provider-specific semantics.
- [ ] Webhooks/events authenticate issuer, schema, tenant, and replay protection.
- [ ] Duplicate source events handled idempotently.
- [ ] Equivalent actions across endpoint/proxy/CASB correlated.
- [ ] Source assets, actor/recipient refs, and data labels normalized.
- [ ] Missing evidence never becomes “blocked” or “no disclosure”.
- [ ] Enforcement/delivery/access states separated cleanly.
- [ ] Scanners do not spawn unauthorized raw content copies.
- [ ] Raw signed URLs, credentials, and customer profiles excluded from logs/metrics.
- [ ] Evidence vault and DLP event store enforce access/retention/hold controls.
- [ ] Alerts configured for adapter health, queue lag, dropped events, and scan coverage.
- [ ] Unknown cloud/SaaS/AI/endpoint scopes reported separately.

### 33.3. Triage and incident response

- [ ] Triage verifies asset, tenant, classification, purpose, recipient, and approval.
- [ ] Evidenced decisions for false-positive/approved/validated/pending.
- [ ] Severity, confidence, and observed impact tracked as distinct dimensions.
- [ ] Pre-transfer blocks never presented as confirmed disclosures.
- [ ] Confirmed disclosures backed by scoped evidence.
- [ ] Multi-tenant incidents tracked via memberships without double-counting.
- [ ] Pending cases carry assigned owners and review deadlines.
- [ ] Containment follows least privilege and authorized actions.
- [ ] Access revocation separated from physical deletion, with per-copy follow-ups.
- [ ] External vendor/subprocessor confirmations tracked as pending/verified.
- [ ] Retention/legal hold/DR guards checked before irreversible deletion.
- [ ] Restores/replays cannot resurrect validly deleted data.
- [ ] Case closure does not hide unknown copies or missing evidence.
- [ ] Post-incident root-cause remediation and regression tests implemented.

### 33.4. Metrics, dashboards, and QA

- [ ] Queries count `DISTINCT canonical_incident_ref`.
- [ ] Many-to-many joins aggregate without multiplying incident counts.
- [ ] Snapshots/versions preserve reproducibility for historical reports.
- [ ] Reports display pending counts, coverage, cutoff, time basis, and methodology.
- [ ] Open backlog stock separated from new incident flow.
- [ ] Validated incident gauges separated from raw signal counters.
- [ ] Incident/customer/recipient IDs kept out of high-cardinality metric labels.
- [ ] False-positive precision and synthetic detection coverage tracked.
- [ ] Tests cover spoofed/duplicate/out-of-order events and provider outages.
- [ ] Tests cover thresholds, version shifts, late triage, merges/splits, reopens.
- [ ] Tests cover unmonitored channels and incomplete content inspection.
- [ ] Tests verify one incident affecting two tenants creates no global double-count.
- [ ] Tests ensure no observed download never implies zero external access.
- [ ] Dashboards do not equate teams operating under unequal coverage.
- [ ] Alerts fire when incident drops coincide with sensor health drops.
- [ ] Conclusively complete reports withheld whenever critical gaps remain unstated.
- [ ] Reports embed metric version, included states, and scope evidence.

## 34. Summary: a reliable DLP incident count counts real incidents and states its limits

**DLP incident count** is not simply the total number of alert lines in a SIEM. It measures **distinct established DLP policy violation cases**, achieved through source authentication, normalization, deduplication, purpose/recipient/label evaluation, evidence-based triage, and reporting under **a reproducible measurement contract**.

~~~text
Classified sources + approved purposes/recipients
  -> DLP sensors across relevant channels
  -> authenticated normalized observations
  -> event/action dedupe and causal episode correlation
  -> governed triage: approved / false / pending / validated
  -> explicit enforcement and disclosure outcomes
  -> canonical incident registry and versioned cohorts
  -> incident metrics with coverage, cutoff and confidence
  -> authorized containment and copy/recipient review
  -> source minimization, regression tests and honest reporting
~~~

**Key takeaway:** *A blocked attempt does not prove data was leaked; a public permission does not prove a download occurred; and zero DLP alerts do not prove an organization has no incidents.* A useful incident count must always appear alongside **pending cases, coverage status, detector quality, data sources, severity/impact, copies/recipients needing action, and mid-period policy changes**. The real goal is not pushing dashboards “to 0” by shrinking visibility, but **reducing out-of-purpose data transfers, detecting early, preventing impact, governing copies, and protecting data within proper bounds across its lifecycle**.
