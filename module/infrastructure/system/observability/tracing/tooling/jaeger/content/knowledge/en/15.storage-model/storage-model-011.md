# Selecting and Archiving Traces for Long-Term Investigation

Traces in Jaeger are typically retained in the primary store for a window suited to daily queries. When a severe incident is discovered days later, relevant traces may already be nearing retention expiration or about to be deleted by the backend. Archiving allows operations teams to select traces with investigative value and store them in a dedicated storage area so they can be looked up longer per organizational policy.

In Jaeger v2, applications send traces via OpenTelemetry/OTLP; pipelines ingest and process spans before writing to primary trace storage. Archiving is a deliberate storage workflow depending on the capabilities of Jaeger Query, storage extensions, and backends in the deployed build. Do not assume adding an archive backend automatically moves all old traces into it. You must define which traces merit preservation, which archive actions the environment supports, how to verify saved copies, and how to query them again when needed.

## 1. What Problem Does Archiving Solve?

Primary trace storage serves frequent queries: finding traces by service, operation, time, tags, or trace ID. To control capacity and costs, backends normally enforce bounded retention. Upon expiration, traces can be deleted by lifecycle policies.

Archiving serves a different purpose: preserving selected high-value traces after they leave the standard retention window. Examples include:

- Traces representing a high-impact production incident.
- Traces capturing rare, hard-to-reproduce bugs or errors triggered only under specific load conditions.
- Traces of critical business transactions needing review during postmortems.
- Traces serving as technical evidence in post-incident analyses.
- Before-and-after traces across major architectural changes for long-term behavior comparison.

Archiving does not replace primary storage. The primary store still serves investigations of recent traces; the archive retains chosen traces under a separate workflow. Archiving is also not synonymous with backups: archiving is selective storage for lookup, whereas backups serve disaster recovery when data or backends are corrupted, accidentally deleted, or unavailable.

## 2. Distinguishing Archive, Retention, and Backup

| Concept | Data Scope | Goal | Operations |
|---|---|---|---|
| Primary retention | Traces ingested into the primary store | Keep recent data for fast queries | Backend auto-deletes expired data per retention/lifecycle |
| Archive | Selected and separately saved traces | Preserve evidence or samples for long-term investigation | Users or archive workflows push traces into the archive store |
| Backup/snapshot | Backend data copies within backup scope | Recover from outages or destructive actions | Backup schedules, integrity checks, and restore procedures |

Do not treat archive as an automatic cold storage tier. A backend may support storage-level lifecycle tiering, yet that is a backend mechanism configured separately. Jaeger's archive feature generally involves saving a specific trace into archive storage via a supported UI action or API.

Do not assume archiving deletes traces from the primary store either. In many workflows, archiving creates a separate copy; the original trace remains until primary retention deletes it. Verify the semantics of your running version and backend before designing capacity or deletion workflows.

## 3. Which Traces Should Be Archived?

Not every trace warrants long-term retention. Archiving every trace drives costs up rapidly and turns long-term storage into a duplicate primary store. Establish selection criteria grounded in investigative value.

| Criterion | Example | Reason to Archive |
|---|---|---|
| Severe incident | Cross-service error trace during a major outage | Preserve path and spans for postmortem review |
| Rare error | Timeout appearing only under specific load conditions | Difficult to reproduce once the incident subsides |
| Anomalous latency | Trace with an unusual critical path | Analyze bottlenecks and compare with normal traces |
| Critical transaction | Business flow exhibiting abnormal state | Support investigation tied to internal case IDs |
| Pre/post-release change | Sample traces of old and new versions | Compare behavior after deployment |
| Security investigation | Trace linked to suspicious activity | Preserve technical evidence per approved procedure |

A trace with high duration is not automatically worth archiving. Assess whether it represents an ongoing investigative case or a one-off anomaly with no lasting value. Conversely, a trace without `ERROR` status may still matter if it illustrates a rare business path or pre/post-change behavior.

Define who holds archive permissions, approval criteria, retention durations, and mandatory justification fields. For major incidents, save a representative set combining error traces, slow traces, and corresponding healthy traces for comparison.

## 4. Inspecting Traces Before Archiving

Before saving, open the trace in Jaeger and verify it contains enough required information. A trace preserved long-term yet missing vital spans helps little during follow-up investigations.

Content checklist:

- Trace ID matches the incident or case requiring preservation.
- Root span and critical downstream spans are present.
- `service.name`, `service.version`, and environment clearly identify the origin.
- Parent span IDs and span links reflect expected relationships.
- Timestamps and durations look reasonable; note any clock skew across hosts.
- Status, attributes, and events contain sufficient technical evidence.
- No out-of-policy sensitive data is stored in the trace.
- Sampling or filters did not strip important sections from the trace.

If a trace is partial due to sampling, exporter drops, or incomplete instrumentation, document that limitation in case metadata. Never describe an incomplete trace as the full request journey. When multiple related traces must be kept, archive each Trace ID individually or via platform-supported batch workflows; do not assume archiving one trace automatically captures related traces.

## 5. Archive Workflow from Discovery to Verification

A controlled workflow can include:

1. **Detection:** dashboards/alerts or investigations identify a valuable trace.
2. **Selection:** filter traces by service, operation, time, status, or Trace ID.
3. **Inspection:** open the trace and check spans, attributes, events, and completeness.
4. **Record justification:** link the trace to an incident/case ID and reason per organizational records procedures.
5. **Archive:** trigger the archive action via Jaeger UI or API if supported by the build and storage backend.
6. **Verify:** re-query from archive storage and compare Trace ID, span count, and key contents.
7. **Track retention:** log retention deadline, owner, and review/deletion date.
8. **Close record:** store reference details so other teams can locate the trace later.

Do not rely solely on a UI/API success toast as sole proof. Query the trace back from the archive read path, verify the Trace ID, and inspect key spans. If the archive operation runs asynchronously, wait for completion status via system mechanisms before marking the case saved.

## 6. Jaeger v2 Components Involved in Archiving

Jaeger v2 uses an OpenTelemetry Collector-based architecture. The primary write flow typically comprises receivers, processors, and storage exporters. The Query service reads traces from primary storage. Archive storage, if supported and configured, is a separate backend used by Query/API for archive actions and reading archived traces.

Roles to distinguish:

- **Receivers:** ingest OTLP from applications or upstream Collectors.
- **Processors:** batch, filter, sample, or normalize data prior to writing.
- **Storage exporter:** writes new traces into the primary trace backend.
- **Storage extension/backend:** provides connectivity to trace and archive backends supported by the build.
- **Query/API:** searches primary store traces and exposes archive/retrieval functions if enabled.

Do not assume archiving is configured simply by adding an arbitrary backend name to any YAML file. Extension structure, archive backend declarations, and API features depend on the Jaeger v2 distribution version. Follow the exact build's schemas and sample configs; verify the binary includes required components and Query points to the intended archive backend.

Conceptual model:

    Applications --OTLP--> Jaeger v2 receiver
                               |
                           processors
                               |
                        storage exporter
                               |
                               v
                        Primary trace store
                               |
                          Jaeger Query
                               |
                     Archive operation/API
                               |
                               v
                         Archive store
                               |
                     Archive retrieval/query

This diagram depicts logical roles and does not guarantee a specific endpoint or component name exists in every release. Before deploying, check archive support in your actual Jaeger UI/API and backend.

## 7. Archiving via UI or API

If the deployment exposes an archive action in the Jaeger UI, operators typically select the viewed trace and trigger the save-to-archive option. If using an API, workflows must call the exact API supported by the deployed Jaeger version with proper credentials.

An API integration workflow should cover these logical steps:

- Accept a selected Trace ID and verify it belongs to the target environment.
- Confirm the trace is still queryable in primary storage.
- Send the archive request matching the version's API contract.
- Handle authentication errors, missing traces, unavailable backends, or request timeouts.
- Check the archive outcome and re-query from archive storage.
- Record status, timestamp, actor, and case ID in the incident management system.

Do not guess endpoints or hardcode APIs from a different Jaeger version. Read the API/route docs for your running Jaeger v2 distribution, checking authentication and response semantics. If the UI/API lacks archive support, choose another tested storage workflow; never label an ad-hoc data copy script as native Jaeger archiving.

## 8. Metadata Accompanying Archived Traces

A Trace ID identifies the dataset, yet rarely explains why the trace was preserved. Manage case metadata outside the trace if the archive backend does not support custom metadata.

An internal manifest might include:

| Field | Example | Purpose |
|---|---|---|
| `case_id` | `INC-2026-0412` | Link to incident |
| `trace_id` | Jaeger Trace ID | Locate trace |
| `service` | `checkout-api` | Identify involved service |
| `environment` | `production` | Distinguish environment |
| `reason` | payment timeout after release | Explain preservation rationale |
| `archived_by` | operations team | Action accountability |
| `archived_at` | UTC timestamp | Track lifecycle |
| `retention_until` | expiration date | Enforce retention policy |
| `completeness` | `full`/`partial`/`unknown` | Document trace completeness |

This is an example case-tracking manifest, not a default Jaeger schema. Never store secrets, access tokens, or personal data in manifests. When linking to tickets/incidents, store only reference IDs and use an access-controlled case management system.

## 9. Verifying Traces After Archiving

After archiving, confirm the saved copy is queryable and preserves necessary content. Verification steps:

1. Grab the Trace ID from the archive record.
2. Query the trace via the deployment's archive retrieval feature.
3. Confirm the trace came from the archive backend rather than confusing it with the copy still in primary storage.
4. Compare span count and Span ID sets with pre-archive data if available.
5. Inspect parent span IDs, links, timestamps, durations, status, attributes, and events.
6. Confirm resource attributes like service/version/environment are intact.
7. Log verification results and timestamp.

If the archive backend transforms or serializes data differently, inspect critical fields after reading back. A trace findable by ID that lost key events or attributes may fail investigative needs.

While the primary store still holds the trace, verify which store the query actually hit. Test in staging with a dedicated trace, confirming archive retrieval after deleting the primary copy via test procedures if semantics and policy permit. Never delete production traces merely to prove archiving works.

## 10. Archive Retention and Lifecycle

Archives typically keep data longer than primary stores, yet should not retain infinitely without clear justification. Policies should specify:

- Which incident types or traces qualify for archiving.
- Who approves and who executes.
- Retention periods by severity level.
- How to extend retention while an incident remains open.
- How to delete safely upon expiration.
- How to handle legal holds or special preservation if organizational procedures exist.
- How to verify traces are not deleted from archive prematurely.

Example policy:

| Category | Example | Illustrative Period |
|---|---|---:|
| Routine incident traces | Resolved error needing short-term postmortem | 30 days |
| Severe incident | Impacting multiple services or customers | 90 days |
| Release analysis traces | Before/after samples of major changes | 60 days |
| Special internal request | Separately approved case | Per owner decision |

These timelines are examples only—not Jaeger defaults or legal mandates. Organizations must apply data retention and deletion policies suited to internal compliance rules.

## 11. Archive Capacity and Cost

Archive costs depend on archived trace count, span sizes, retention durations, replication, compression, and backend choice. Traces averaging heavy attributes/events or high span counts consume more space than simple traces.

Initial estimate:

    archive_bytes
      ≈ archived_trace_count
        × average_trace_size_bytes
        × replication_or_storage_factor

Measure `average_trace_size_bytes` from your actual backend. Never take average span count while ignoring attributes/events, indexes, or metadata. If the archive backend has higher read costs than primary, account for expected query counts and retrieval latencies as well.

Cost controls:

- Archive only traces with investigative value.
- Avoid saving duplicate copies of the same trace without cause.
- Leverage compression or appropriate storage classes if supported by the backend.
- Differentiate retention by incident severity.
- Track capacity, trace counts, archive rates, and archive errors.
- Periodically review expired traces and enforce policy deletion.

## 12. Security and Access Control

Traces can contain URLs, database statements, exceptions, user metadata, and business attributes. Because archives retain data longer, the consequences of unauthorized access last longer as well.

Controls to apply:

- Allow only authorized groups or service accounts to perform archiving.
- Separate archive read, write, and delete privileges if the backend supports it.
- Use TLS/mTLS between the Query service and storage backends when supported.
- Manage credentials through a secret manager or platform secret mechanisms.
- Restrict sensitive attributes before traces enter storage.
- Audit archive/retrieve/delete actions per system capabilities.
- Protect manifests and linked incident IDs.
- Apply consistent retention and data deletion across both primary and archive.

An archive is not an excuse to keep out-of-policy sensitive data just because it is accessed rarely. Sanitize/redact data prior to ingest and enforce role-based query access.

## 13. Troubleshooting Archive Failures

| Symptom | Possible Cause | Investigation Path |
|---|---|---|
| No archive option visible in UI | Feature disabled or unsupported by build | Check Jaeger version, Query config, and capabilities |
| Archive API returns errors | Wrong route/contract, missing permissions, or backend error | Check version-specific API docs, auth, and Query logs |
| Archive request succeeds yet trace not found | Backend write unfinished, or query points to wrong archive store | Check operation status, storage health, and archive query path |
| Archived trace missing spans | Source trace already lacked spans, or write/read dropped fields | Compare Span IDs and metadata before/after archiving |
| Trace exists in primary but missing in archive | Archiving was never triggered or failed | Verify workflow and results from archive API/UI |
| Archive storage grows abnormally | Overly broad archiving or duplicate traces | Check selection policies, duplicate IDs, and retention |
| Traces expire before being archived | Archive workflow runs too late or lacks alerts | Establish earlier selection/saving and pre-expiration alerts |
| Users cannot query archive | Missing permissions or Query service lacks archive backend config | Check RBAC, credentials, and query configuration |

Investigation workflow:

1. Confirm the trace still exists in the primary store with the exact Trace ID.
2. Confirm the Jaeger v2 deployment has archive support enabled and a configured backend.
3. Verify the actor/service account holds archive permissions.
4. Check archive operation logs/responses and backend health.
5. Re-query via the supported archive retrieval path.
6. Compare span count, attributes, and events against the source trace.
7. Inspect retention, lifecycle, capacity, and access controls.

## 14. Controlled Archive Automation

Some organizations want to archive traces based on incident severity or operational triggers. Automated workflows can be built, yet require explicit criteria and bounds to avoid archiving excessive volumes.

Logical flow example:

    Incident flagged for postmortem
              |
       Query related traces
              |
       Verify trace completeness
              |
       Check permissions and retention
              |
       Submit archive operation
              |
       Re-query from archive
              |
       Record manifest and outcome

An automated workflow needs:

- Idempotency or duplicate-archiving prevention.
- Bounded retries with backoff.
- Graceful handling when traces have already left the primary store.
- Per-incident trace caps and storage budgets.
- Audit logging of actor, timestamp, and reason.
- Post-archive verification before closing status.
- Fallback or error handling when the archive backend is unavailable.

Never unconditionally archive every trace with status `ERROR`. One outage can produce millions of error traces; pick representative samples, high-value traces, or an approved subset. Also never automatically delete source traces right after archiving without verifying semantics, data integrity, and retention policies.

## 15. Best Practices

- Select traces by investigative value; never archive everything by default.
- Verify traces hold complete spans and vital metadata before saving.
- Tie traces to case/incident IDs in a record management system.
- Use the official UI/API archive features supported by your Jaeger v2 version.
- Do not assume archiving automatically migrates old data or deletes primary copies.
- Verify by re-querying the archive and comparing Trace IDs, Span IDs, attributes, and events.
- Define dedicated retention, access controls, auditing, and deletion workflows for the archive.
- Protect credentials, use TLS, and sanitize sensitive data in traces.
- Monitor archive operation failures, storage capacity, and near-expiration traces.
- Keep automated workflows bounded, idempotent, retried safely, and verified post-action.
- Test backup/restore for the archive backend; archiving does not replace backups.
- Verify capabilities and schemas against your actual Jaeger v2 distribution before configuring.

## 16. Summary

Archiving enables selecting and preserving traces of long-term investigative value beyond the standard retention window of primary trace storage. Prioritize traces of severe incidents, rare errors, anomalous latency, or critical transactions; check completeness and sensitive data before saving. Archiving differs from primary retention and backups: it is a selective trace preservation workflow, not an automatic mechanism moving all old traces to cold storage.

In Jaeger v2, archive capabilities depend on Query/API, storage extensions, and backends in the deployed build. Perform archiving via supported mechanisms, verify by querying traces back from the archive, compare spans and metadata, and manage retention, access controls, and audits. A solid archive workflow preserves essential post-incident evidence while controlling cost and data lifecycles.
