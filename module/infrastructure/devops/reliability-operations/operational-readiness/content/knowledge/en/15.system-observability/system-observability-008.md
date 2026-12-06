# Setting Retention Periods, Sampling Rates, and Data Access Permissions

Observability data helps operations teams understand what happened in a system, identify incident root causes, and prove whether services meet targets. However, logs, metrics, traces, and events can grow rapidly. Keeping all data indefinitely increases storage and query costs, widens exposure of sensitive data, and makes critical signals harder to find. Deleting too early or sampling improperly can cost on-call engineers the evidence needed to investigate rare incidents, identify long-term trends, or reconcile specific transactions. Overly broad access permissions can turn observability data into a leak vector for personal information, tokens, customer identifiers, or infrastructure details.

A **retention policy** specifies how long observability data is kept, in which storage tier, and when it is deleted or transitioned. A **sampling strategy** determines what data is collected or retained at what level of detail to balance visibility, cost, and processing load. **Access control** defines who can view, search, query, download, share, or alter data and related policies.

In the DevOps Reliability Operations module, these three decisions must support incident detection, investigation, and recovery while meeting security, privacy, compliance, and budget requirements. They must be designed according to telemetry type, usage purpose, sensitivity level, and service criticality. The Operational Readiness Review (ORR) requires evidence that critical data is retained long enough, sampling does not drop essential signals, and access permissions are granted to the right people for the right purpose with auditing.

## 1. Classify Observability Data Before Setting Policies

Do not apply a single retention period or sampling rule to all data. Logs, metrics, traces, events, and audit records differ in structure, investigative value, sensitivity, and cost.

### Telemetry Types

| Data Type | Typical Contents | Operational Value | Risks to Manage |
|---|---|---|---|
| Logs | Events, errors, application messages, context | Debug failures, trace sequence of actions | May contain PII, tokens, payloads, or secrets |
| Metrics | Time-series numeric values, counters, gauges, histograms | Dashboards, alerts, SLIs/SLOs, and trends | High cardinality, labels holding sensitive identifiers |
| Traces | Spans and cross-service relationships within a request | Locate bottlenecks and dependency failures | May contain request attributes, IDs, and sensitive content |
| Events | Structured business or infrastructure events | Reconciliation, audit, correlation, and workflows | Must ensure ordering, completeness, and traceability |
| Audit records | Who did what, when, on which object | Security investigation and accountability evidence | Must prevent modification/deletion, enforce strict access and policy retention |
| Profiles | CPU, heap, allocations, locks, or call stacks | Deep performance analysis | May expose code structure, function names, or in-memory data |
| Dumps / snapshots | Heap dumps, core dumps, packet captures | Analyze hard-to-reproduce bugs | High risk of containing secrets, personal data, and full payloads |

The same record may serve multiple purposes. For instance, payment logs may aid debugging, transaction reconciliation, and security investigations. Those purposes carry different retention and access requirements. Identify which records are operational logs versus audit or financial records under internal rules; never assume application logs automatically replace ledgers or dedicated audit systems.

### Classification by Sensitivity

Internal classification tiers can include:

- **Public / low sensitivity:** information posing negligible risk if disclosed, such as aggregate metrics stripped of identifiers.
- **Internal:** operational information restricted to authorized staff, such as service names, topology, or deployment versions.
- **Confidential:** data revealing customer activity, tenants, transactions, or detailed infrastructure layout.
- **Restricted:** data potentially containing sensitive personal information, authentication secrets, special payloads, or strictly protected investigative evidence.

Tier names must match the organization's data classification policy. Each telemetry type should have an owner, purpose, sensitivity level, storage region, retention, and authorized access groups.

### Data Inventory for Observability

A useful inventory should record:

| Field | Question to Answer |
|---|---|
| Dataset / signal | Which log, metric, trace, event, or audit record is this? |
| Producer | Which service, agent, collector, or platform produces it? |
| Owner | Which team is responsible for its content and policy? |
| Purpose | Used for alerts, debugging, SLOs, audits, security, or analytics? |
| Sensitivity | Does it contain PII, customer identifiers, credentials, or confidential topology? |
| Location | In which region, account, project, or platform is it stored? |
| Retention | How long is it kept online, archived, and in total? |
| Sampling | Collected in full or sampled; which rules apply? |
| Access groups | Who can read, query, export, or administer it? |
| Deletion | How is it deleted from indexes, archives, replicas, and secondary copies? |
| Evidence | Where are policies, audit logs, tests, and approvals stored? |

Do not create an inventory just to fill out a form. It must help operations teams know which data can be used during incidents, which data has expired, and who can grant access.

## 2. Determine Purpose and Retention Periods

Retention must start from usage purpose and business requirements. A log used for request debugging may need only short-term retention; audit records for permission changes or critical transactions may require longer periods under legal, contractual, or internal policies.

### Questions to Determine Retention

1. What is the data used to detect, investigate, reconcile, or prove?
2. How long does it typically take to detect an incident?
3. How much history is needed to establish baselines and trends?
4. After how long might an incident be reopened or investigated?
5. Are there legal, contractual, or audit requirements on retention duration?
6. Can the data be reconstructed from another source?
7. Does the data contain PII, secrets, or sensitive payloads?
8. What are the storage, indexing, and query costs?
9. Is archival needed for long-term but infrequent access?
10. Upon expiration, how is data deleted across all copies?

Retention must be long enough to support defined purposes, yet never extended merely because storage space is available. Retaining data longer also extends exposure windows if an account is compromised and increases scope during deletion requests.

### Distinguish Operational Retention from Record-Keeping Obligations

Observability data does not automatically become an official record of authority. For example, a log showing a payment request succeeded does not replace the transaction ledger. If financial or audit record-keeping obligations exist, identify the system of record and its retention policy.

Avoid retaining all application logs for years solely to meet audit requirements when dedicated audit records with proper schemas, integrity, and access control can be stored instead. This lowers costs and keeps purposes distinct.

### Retention by Signal Type

The following table provides directional examples, not production defaults:

| Data Type | Online / Searchable | Archive or Total Duration | Considerations |
|---|---:|---:|---|
| Routine debug logs | 7–14 days | 30 days if needed | Recent failure debugging, indexing cost |
| Error / warning logs | 14–30 days | Per incident policy | Finding error trends and post-release comparisons |
| Security events | Per SOC policy | Per investigation/compliance need | Investigating unauthorized access and anomalies |
| Detailed application metrics | 15–30 days | Longer when aggregated | Debugging and short-term variance comparisons |
| Aggregated metrics | 90 days or more | 6–13 months or as needed | Seasonality analysis and capacity trends |
| Traces | 3–14 days | Selective archive only | Request and dependency tracing |
| Audit records | Per audit policy | Per record-keeping obligations | Proving changes and accountability |
| Heap/core dumps | Per ticket or incident | Delete once purpose ends | May contain sensitive data |
| Packet captures | Very short, controlled | Keep only per approved incident | May contain payloads or credentials |

Actual retention periods must be confirmed by data owners, security/privacy, and compliance where relevant. Account for online retention, archive retention, backup retention, and residual existence in secondary systems.

## 3. Design a Multi-Tier Storage Lifecycle

Not all data needs to stay in an instantly searchable system. Split the lifecycle into tiers based on access frequency, cost, and recovery needs.

### Storage Tiers

- **Hot / searchable:** recent data typically used for alerts, dashboards, and active incident investigation. Requires indexing and fast queries, at higher cost.
- **Warm:** less frequently accessed data that still needs retrieval within reasonable time. Can reduce replicas, shards, or index detail.
- **Cold / archive:** rarely accessed data with lower storage costs, though restore and query times can be long.
- **Deleted / expired:** data past its purpose or retention period that must be deleted per procedure and verified.

### Lifecycle Flow

~~~mermaid
flowchart TD
    A["Telemetry generated"] --> B["Classify, redact, and validate"]
    B --> C["Hot searchable storage"]
    C -->|"Hot retention expired"| D["Aggregate or move to warm"]
    D -->|"Warm retention expired"| E["Archive if purpose remains"]
    E -->|"Retention expired / no legal hold"| F["Delete per policy"]
    C --> G["Approved incident hold"]
    D --> G
    E --> G
    G --> H["Review and release hold"]
    H --> F
~~~

Tier transitions must preserve enough metadata to locate and interpret data: timestamp, dataset, schema version, service, region, retention class, and checksums or integrity metadata if required. If archives are not directly searchable, runbooks must describe restore requests and expected turnaround times.

### Total Retention Is Not Just Time in the Hot Tier

If logs stay 14 days in hot, 30 days in warm, and 180 days in archive, total retention may be 224 days depending on how lifecycle rules count. Explicitly state whether retention counts from event time, ingest time, or archive time.

Late-arriving data can distort calculations if retention starts at ingest time. For audits or events carrying source timestamps, distinguish event time from ingestion time while accounting for clock skew and replayed data.

### Deletion Must Cover All Copies

Upon expiration, data may still reside in:

- Primary storage and indexes.
- Replicas or shard copies.
- Object archives.
- Backups or snapshots of the observability platform.
- Downloaded exports.
- Caches, search result caches, or materialized views.
- Data lakes or downstream analytics systems.
- Tickets, attachments, or incident evidence created from that data.

Not every copy can be deleted immediately if legal holds or separate backup retentions exist. Document actual deletion timelines, exceptions, and approvers. If data resides in immutable backups, policies must explain when those copies expire and how access is restricted in the meantime.

## 4. Calculate Storage Costs and Capacity

Long retention raises costs beyond raw byte counts. Logs and traces typically require indexes, replicas, metadata, compression, and query capacity. Even modest data volumes with high cardinality can cost far more than expected due to series or index term counts.

### Capacity Estimation

A simple estimate for logs:

\[
V_{\text{raw/day}} =
E_{\text{per second}} \times S_{\text{avg}} \times 86{,}400
\]

Where:

- \(E_{\text{per second}}\) is average events per second.
- \(S_{\text{avg}}\) is average serialized event size.
- 86,400 is seconds per day.

For example, if a service emits 500 log events/s averaging 1 KB each:

\[
500 \times 1 \text{ KB} \times 86{,}400
\approx 43.2 \text{ GB/day}
\]

This is approximate raw volume before indexing, replicas, metadata, compression, bursts, and overhead. Retaining 30 days already reaches roughly 1.3 TB raw before additional factors.

### Realistic Cost Formula

This can be modeled as:

\[
C_{\text{total}} =
C_{\text{ingest}} +
C_{\text{index}} +
C_{\text{storage}} +
C_{\text{query}} +
C_{\text{egress}} +
C_{\text{archive}} +
C_{\text{operations}}
\]

Providers bill differently: per ingested GB, series count, span count, index size, query units, retention tier, or user seats. Use your platform's actual unit prices and usage.

### Factors Causing Unexpected Cost Spikes

- Debug logging or full request logging enabled across all instances.
- Retries generating numerous records for the same error.
- Trace sampling surging alongside traffic spikes.
- Metric labels containing user IDs, request IDs, or dynamic URLs.
- Indexing entire large JSON payloads.
- Keeping multiple copies or replicas for high availability.
- Dashboards and queries continuously scanning full history.
- Archives lacking lifecycle rules or budgets.
- Data exported to multiple unowned systems.

### Cost Budgets and Alert Thresholds

Service owners and observability platform owners should set budgets per service or tenant. Dashboards can track:

- Daily ingest volume by signal type.
- Index size, series count, and trace span count.
- Cost per service or cost per 1,000 requests.
- Percentage of data dropped or sampled.
- Storage growth versus forecast.
- Archive backlog and deletion lag.
- Top cost-consuming datasets or tenants.
- Rate of large-scan queries and export volume.

When budgets are exceeded, do not automatically disable essential telemetry. Identify which signals can reduce detail, shorten retention, or shift tiers without losing the ability to detect critical incidents.

## 5. Choose a Sampling Strategy by Purpose

Sampling reduces the volume of data to ingest, store, and process by keeping only a subset or lowering granularity. It is especially common for traces and high-volume logs. Sampling must be designed around observability goals rather than setting one blanket rate system-wide.

### Head-Based Sampling

Head-based sampling decides whether to collect a trace right as the request begins, based on information available at the start.

Advantages:

- Early decision reduces load across the entire pipeline.
- Simple to implement in SDKs or at ingress.
- Sampling rate can be steady and cost-predictable.

Limitations:

- Final request outcome (error or slowness) is not yet known.
- Can miss rare error traces if the sampling roll skips them.
- Downstream services must stay consistent with the sampling decision so traces do not break.

Head-based sampling suits high, steady traffic when a representative subset suffices alongside separate mechanisms capturing critical signals.

### Tail-Based Sampling

Tail-based sampling defers the decision until part or all of the trace is observed—for example, once status, latency, or completion attributes are known.

Can prioritize keeping:

- Traces with errors or exceptions.
- Traces exceeding latency thresholds.
- Traces crossing critical dependencies.
- Traces involving retries, timeouts, or fallbacks.
- A percentage of normal traces as a baseline.

Its strength is retaining high-value failure and slow traces for investigation. Its limitation is that collectors must buffer spans in memory or temporary storage, requiring sufficient capacity and potentially creating bottlenecks. Tail sampling can also miss traces lost before the collector receives all spans.

### Log Sampling

For logs, options include:

- Keeping all error/security/audit events per policy.
- Rate-based sampling of routine request logs.
- Reducing repetition via rate limits or deduplication.
- Retaining a fixed sample count per error type and interval.
- Temporarily increasing detail with time limits during approved incidents.

Do not sample mandatory audit records, critical security events, or logs required to prove transactions when policy mandates completeness. When deduplicating repeated logs, maintain counters for suppressed occurrences so actual severity remains visible.

### Metrics Differ from Traces

Metrics are typically already time-series aggregates. Rather than randomly sampling points, choose resolution, scrape intervals, aggregations, histogram buckets, and label cardinality.

Lowering resolution can hide short spikes or mask errors. Reducing label cardinality saves substantially while requiring essential dimensions like service, environment, region, or outcome. Avoid unbounded labels like request ID, user ID, or raw URL.

### Comparing Sampling Strategies

| Strategy | Decision Point | Strengths | Risks / Limitations |
|---|---|---|---|
| Head-based | At request start | Cheap, simple, reduces load early | Final outcome unknown |
| Tail-based | After collecting trace | Intentionally keeps errors and slow traces | Needs buffers, collector capacity, and complete spans |
| Probabilistic | By probability | Predictable rates | May miss rare events |
| Rate-limited | By quota per interval | Caps ingest and absorbs bursts | May drop signals once quota fills |
| Adaptive | Adjusts to load or signals | Balances cost and visibility | Needs guardrails, hysteresis, and auditing |
| Content / rule-based | By event type or attributes | Protects critical signals | Complex rules prone to error without review |

### Keep Traces Consistent Across Services

If ingress decides to sample a trace while a downstream service decides independently, middle spans may go missing. Propagate sampling decisions or trace context per the chosen standard. With tail sampling, collectors must receive all spans from relevant services and route by trace ID within the same policy domain.

Never let sampling rules drop parts of a trace solely because one service uses a different local rate. Test propagation, sampling flags, retries, and async boundaries.

## 6. Protect Critical Signals During Sampling

An average sampling rate does not reveal which data was dropped. A sound strategy distinguishes critical signals from routine traffic.

### What Should Always Be Kept?

Depending on policy, full retention may be required for:

- Audit events for privileged actions or configuration changes.
- Security events relating to authentication, authorization, and intrusion detection.
- High-severity error events.
- Transactions or events required for business reconciliation.
- Events indicating data loss, invariant violations, or indeterminate states.
- Telemetry for health checks, SLIs/SLOs, and critical alerting.

Keeping in full does not mean storing full payloads. Retain events with minimal schemas, correlation IDs, outcomes, timestamps, and necessary metadata while stripping sensitive contents.

### Retain Representative Samples of Normal Traffic

Keeping only errors prevents teams from knowing system baselines or comparing normal requests with failing ones. Retain a representative percentage of normal traces or logs, stratified by route, region, tenant tier, or workload type when needed.

With probabilistic sampling, record the sampling rate or weight for statistical analysis. A dashboard counting retained traces without knowing the sampling rate will misjudge error rates or latency distributions.

### Priority-Based Sampling

Illustrative policy:

| Request Type | Retention Rule | Rationale |
|---|---|---|
| 5xx error requests | Retain trace via tail sampling policy | Error investigation |
| Requests exceeding latency threshold | Retain trace | Tail latency analysis |
| Normal requests | Small probabilistic sample | Baseline and trends |
| Frequent internal health checks | Keep aggregate metrics, sample logs | Avoid saturating ingest |
| Critical security events | Keep in full per policy | Investigation and audit |
| Permission-change audits | Keep in full, tamper-resistant | Accountability traceability |
| Requests with sensitive data | Redact before storage; sampling does not replace redaction | Reduce data exposure |

Sampling is not a privacy control replacing data minimization and redaction. A sampled trace can still contain secrets; strip or mask sensitive data before writing to the backend.

### Record Sampling Metadata

Store or propagate metadata such as:

- Sampling decision and sampling rate.
- Deciding policy/version.
- Reason for keeping or dropping.
- Collector or SDK applying the rule.
- Timestamp of policy changes.
- Percentage of data dropped due to quotas or overload.

This metadata separates "no errors occurred" from "no traces exist because they were sampled out or dropped".

## 7. Set Access Permissions by Role and Purpose

Observability data often reveals far more than a public dashboard. Logs can hold emails, addresses, tokens, or request contents; traces can show customer IDs, internal routes, and dependency topology; metric labels can reveal tenants or identifiers.

Access control must follow least privilege, separation of duties, and purpose limitation. Permission to view dashboards does not imply permission to view raw payloads or bulk-download data.

### Role Groups

| Role | Appropriate Permissions | Required Limits |
|---|---|---|
| Service developer | View telemetry of assigned services | Do not default to viewing other tenants' sensitive data |
| On-call / SRE | Query data needed to resolve incidents | Scoped by service and time window |
| Observability platform operator | Manage collectors, backends, and pipelines | Do not default to reading all payloads |
| Security analyst | Access security events per assignment | Audited and scoped to investigation |
| Auditor / compliance | Read authorized audit evidence | Cannot modify or delete data |
| Service owner | View operational dashboards and data | Separate raw data export permissions |
| Tenant support | View data for assigned tenants | Row-level or tenant-level isolation |
| Administrator | Manage platform configuration | Reading sensitive payloads is not automatically included |

One person may hold multiple roles, yet effective permissions must stay explicit and never exceed task needs. Storage infrastructure admin rights do not require log content read access; data viewers should not automatically be able to alter retention or sampling policies.

### RBAC and ABAC

**RBAC (Role-Based Access Control)** grants permissions by role such as on-call, developer, or auditor. It is straightforward and auditable when roles are stable.

**ABAC (Attribute-Based Access Control)** evaluates permissions by attributes like service, environment, tenant, incident ID, data classification, location, or expiration. It is useful when restricting access across multiple dimensions.

A policy might require:

- The user belongs to the on-call group.
- An incident is currently active.
- The service is within the user's ownership scope.
- The dataset is classified internal or confidential.
- Access expires after a bounded duration.
- Restricted raw payloads require additional approval.

Test permissions across UI, API, query endpoints, exports, and direct storage access. Hiding menu items in the UI is not authorization.

### Tenant Isolation

If the observability platform is shared across tenants or teams, enforce queries by tenant/service scope. Never rely on users manually adding filters to queries. The backend must enforce access boundaries so queries cannot bypass filters or access other indexes.

Verify:

- Which tenant the user belongs to.
- Which services fall within scope.
- Whether shared dashboards leak out-of-scope data.
- Whether alert notifications send raw payloads to unauthorized recipients.
- Whether exports and API tokens retain identical tenant restrictions.
- Whether cross-dataset correlations or joins can expose another tenant's data.

## 8. Manage Temporary and Emergency Access

During incidents, on-call engineers may need access to sensitive data to identify root causes. Access workflows must not be so slow they hinder response, yet must not grant broad permanent permissions.

### Just-in-Time Access

A JIT workflow can include:

1. On-call requests access specifying incident ID, purpose, and target dataset.
2. The system verifies role, ownership, and data classification.
3. An authorized approver approves if required.
4. Access is granted for a bounded duration.
5. All queries, exports, and policy changes are audited.
6. Access expires automatically or is revoked when the incident closes.
7. Owners review post-incident access.

### Break-Glass Access

Break-glass is for emergencies when normal access mechanisms fail or immediate action is vital. Requirements:

- Dedicated identity, MFA, and strong security controls.
- Minimum necessary permission scope.
- Record reason, incident reference, and timestamp.
- Alert when the account is used.
- Session recording or query auditing if supported by the platform and policy.
- Automatic revocation or mandatory post-use review.
- Periodic testing to ensure accounts are not disabled and credentials have not expired.

Do not use shared team accounts or store break-glass passwords in ordinary runbooks. Emergency access must be controlled and owned.

### Separation of Duties

Someone permitted to alter retention or delete data should not self-approve deletion requests. Anyone authoring sampling rules should not unilaterally drop mandatory security/audit events. High-impact actions require independent approval or risk-based policy gates.

## 9. Protect Privacy and Secrets in Telemetry

Logs and traces often gain attributes for debugging. Without controls, they can record request contents, access tokens, cookies, emails, phone numbers, addresses, or payment data.

### Data Minimization

Record only attributes needed for operations. Instead of saving entire request bodies, record:

- Route templates instead of raw URLs.
- HTTP status and error category.
- Correlation IDs carrying no direct identifying meaning.
- Tenant tier or classified group rather than tenant identifier when identity is unneeded.
- Payload size rather than payload contents.
- Validation results rather than sensitive field values.

### Redaction and Tokenization

Redaction strips or masks sensitive fields before storage. Tokenization replaces values with tokens mapped in a separately controlled system if linkage is needed.

Place redaction early in the pipeline, before data reaches collectors or backends whenever possible. If redaction occurs only in the dashboard, raw values still reside in storage, indexes, and exports.

Fields commonly needing control:

- Authorization headers, access tokens, refresh tokens, and cookies.
- Passwords, API keys, private keys, and secrets.
- Emails, phone numbers, addresses, names, and personal identifiers.
- Payment card data or account information.
- Request/response bodies and query parameters containing sensitive data.
- Session IDs and identifiers capable of linking to users.

Do not rely solely on simple regexes when payloads are complex. Use schema-aware redaction, test with sample data, and detect unexpected sensitive fields.

### Keep Secrets Out of Trace Attributes

Trace attributes like `db.statement`, `http.url`, or exception messages can inadvertently hold sensitive values. Normalize URLs, strip sensitive query strings, limit attribute lengths, and avoid logging raw SQL parameters. For investigation, use correlation IDs to query systems with appropriate access controls.

### Privacy Review

Before adding new fields to telemetry, evaluate:

- Collection purpose.
- Whether less sensitive data achieves the goal.
- Who needs to see it.
- Required retention.
- Whether it crosses to external providers or other regions.
- Whether notice, consent, or processing basis is required by policy.
- How it can be deleted or fulfill data-subject requests.

## 10. Control Queries, Exports, and Data Sharing

Permission to view dashboard charts differs from permission to download raw data. Exports often bypass centralized controls because files can end up on personal machines, tickets, or external systems.

Distinguish permissions for:

- Viewing aggregate dashboards.
- Querying logs or traces within scope.
- Viewing raw payloads.
- Downloading files or snapshots.
- Creating shared dashboards and alerts.
- Creating API tokens or service accounts.
- Changing retention, sampling, or access policies.
- Deleting data or applying legal holds.

### Query Guardrails

Options include:

- Default time-range limits.
- Row count and result size caps.
- Timeouts and concurrency limits.
- Blocking unfiltered queries on large datasets.
- Restricting queries by tenant and service scope.
- Alerting when queries or exports exceed thresholds.
- Auditing queries of raw payloads and restricted data.
- Rate-limiting API tokens.

Guardrails protect both cost and availability of the observability platform. An unbounded query can consume resources, slow other teams' dashboards, and drive up bills.

### Exports and Sharing

Before exporting, establish purpose, recipients, classification, and allowed file lifetime. Masking, encryption, watermarks, or expiring links may be required. Never send raw logs or traces through unapproved chat/email channels.

Shared dashboards must verify inherited permissions and filter scopes. A dashboard may hold fixed queries, yet viewers might alter variables or drill down into other data if the backend does not enforce authorization.

## 11. Audit and Manage Policy Changes

Retention, sampling, and access policies directly impact investigability. Every production change requires an owner and an audit trail.

Audit records should capture:

- Changed policy or dataset.
- Before and after values.
- Acting user or service account.
- Timestamp, environment, and revision.
- Reason and incident/change reference.
- Approver if required.
- Affected services, tenants, or signals.
- Rollout outcome and effective timestamp.
- Errors or instances that have not yet received the policy.

### Retention Change Process

1. Owner defines the purpose and new duration.
2. Security/privacy/compliance reviews if sensitive data or record-keeping obligations are affected.
3. Estimate storage, cost, and incident investigation impact.
4. Test lifecycle rules on a sample dataset.
5. Approve and deploy per environment.
6. Confirm policy enforcement across all storage tiers.
7. Monitor deletion lag and actual storage usage.
8. Save audit records and update the inventory.

### Sampling Change Process

Assess signal-loss risks before increasing sampling aggressiveness or shortening retention. Pilot by comparing a full-capture control subset against the new policy, checking error capture, trace completeness, and SLI calculation accuracy. Never apply global changes just because costs spiked on one anomalous day.

### Access Change Process

- Identify requester, approver, and purpose.
- Verify role and scope.
- Grant least privilege.
- Test positive and negative access.
- Audit the change.
- Set expiration and auto-revoke for temporary permissions.
- Periodically review obsolete permissions.

## 12. Link Retention and Sampling to SLIs/SLOs

Observability data is itself a service requiring quality targets. If telemetry is delayed, lost, or improperly sampled, teams may miss SLO breaches or miscalculate results.

Trackable SLIs:

- **Ingestion availability:** ratio of valid telemetry accepted by ingest.
- **Ingestion lag:** time from creation until queryable.
- **Dropped data rate:** ratio of data dropped due to sampling, quotas, or errors.
- **Trace completeness:** ratio of traces containing all critical spans.
- **Metric freshness:** freshness of metrics on dashboards.
- **Alert delivery latency:** time from condition occurrence until alert reaches on-call.
- **Retention compliance:** ratio of datasets conforming to retention policies.
- **Access review coverage:** ratio of permissions reviewed on time.
- **Unauthorized access attempts:** count of denied or anomalous access attempts.

### Make Sampling Transparent in Analysis

If only 10% of normal requests are kept while 100% of errors are kept, error rates calculated directly from stored traces will be skewed. Record sampling decisions and apply appropriate statistical weighting. For critical SLIs, measure at the source using counters/histograms or pipeline metrics independent of trace sampling.

Never use sampled traces as the sole denominator for availability or error rates unless sampling guarantees representativeness and uses proper weighting.

### Alert When Telemetry Degrades

Configure alerts for:

- Ingestion lag exceeding threshold.
- Collector queues filling or drops rising.
- Trace sampling rates shifting abnormally.
- Metric series counts or cardinality spiking.
- Storage nearing capacity.
- Retention jobs failing to run or deletion backlogs growing.
- Alert pipelines failing to send notifications.
- Incomplete policy propagation.
- Access control services or audit pipelines failing.

The observability platform needs minimal independent monitoring to detect when it is losing data or failing to deliver alerts.

## 13. Process for Designing Retention, Sampling, and Access Control

Can be implemented through the following steps:

1. **Build a telemetry inventory.** List signals, producers, owners, purposes, sensitivity, and locations.
2. **Classify data.** Identify operational, security, audit, personal, or restricted data.
3. **Determine goals and obligations.** Record incident, SLO, forensic, legal, contractual, and business needs.
4. **Set tiered retention.** Define hot, warm, archive, deletion, and legal hold rules.
5. **Calculate costs and capacity.** Forecast ingest, index, storage, query, export, and archive costs.
6. **Design sampling.** Select head/tail/probabilistic/rate-limited/adaptive per signal and goal.
7. **Protect essential signals.** Define data exempt from sampling or unapproved drops.
8. **Design the access model.** RBAC/ABAC, tenant scope, JIT, break-glass, and separation of duties.
9. **Apply privacy controls.** Data minimization, redaction, tokenization, and export control.
10. **Test policies.** Verify retention expiry, sampling completeness, positive/negative access, and audits.
11. **Monitor and review.** Alert on cost, dropped data, policy drift, expired access, and deletion lag.
12. **Record evidence in ORR.** Owners, approvals, runbooks, residual risks, and review dates.

~~~mermaid
flowchart TD
    A["Inventory telemetry and owners"] --> B["Classify purpose and sensitivity"]
    B --> C["Set retention and lifecycle"]
    B --> D["Choose sampling strategy"]
    B --> E["Design RBAC / ABAC"]
    C --> F["Estimate cost and test deletion"]
    D --> G["Test signal completeness and SLIs"]
    E --> H["Test permissions, audit, and export"]
    F --> I["Privacy, security, and compliance review"]
    G --> I
    H --> I
    I --> J["Approve, deploy, and record evidence in ORR"]
~~~

## 14. Observability Data Policy Template

The template below illustrates how to document policy for a service. It is not a schema for a specific platform.

~~~yaml
observability_policy:
  service: order-api
  owner: commerce-platform
  review_date: "YYYY-MM-DD"

  datasets:
    - name: application-logs
      classification: confidential
      purpose:
        - troubleshooting
        - service-health
      retention:
        hot_days: 14
        warm_days: 30
        archive_days: 0
      sampling:
        strategy: rule-based
        keep_errors: true
        keep_security_events: true
        normal_request_rate: 0.10
      redaction:
        - authorization_header
        - cookies
        - payment_fields
        - personal_identifiers

    - name: distributed-traces
      classification: internal
      purpose:
        - latency-analysis
        - dependency-debugging
      retention:
        hot_days: 7
        archive_days: 0
      sampling:
        strategy: tail-based
        keep_errors: true
        keep_slow_requests: true
        baseline_rate: 0.05

    - name: service-metrics
      classification: internal
      purpose:
        - alerting
        - sli-slo
        - capacity-planning
      retention:
        raw_days: 30
        aggregated_days: 400
      sampling:
        strategy: resolution-and-aggregation
        preserve_required_dimensions: true

  access:
    roles:
      developer:
        scope: owned-services
        raw_payload: false
      oncall:
        scope: assigned-services
        raw_payload: just-in-time
      security-analyst:
        scope: approved-investigations
        raw_payload: approval-required
      auditor:
        scope: audit-datasets
        read_only: true
    mfa_required: true
    audit_queries: true
    export_requires_approval: true
    break_glass:
      enabled: true
      max_duration_minutes: 60
      post_use_review: required

  lifecycle:
    legal_hold_supported: true
    deletion_audit: true
    verify_all_replicas: true
~~~

Values in the template are illustrative only. Retention, sampling rates, classifications, roles, and break-glass durations must be validated against SLOs, data policies, vendors, and threat models. Do not copy templates directly into production configs without review.

## 15. Test Policies Before Production

Policies must be tested as part of release and readiness, not merely visually inspected.

### Retention Testing

- Expired data transitions tiers or deletes on schedule.
- Data within retention is not deleted prematurely.
- Legal holds or incident holds apply correctly and are audited.
- Deletion covers indexes, replicas, and archives per policy.
- Late-arriving data is handled properly.
- Observability platform backups have separate retention and do not unintentionally retain expired data out of policy.
- Failed deletion jobs trigger alerts and safe retries.

### Sampling Testing

- Critical error and security signals are preserved per policy.
- Normal traffic sampling rates stay close to target with metadata attached.
- Tail sampling keeps error/slow traces per rules.
- Trace context propagates consistently across multiple services.
- Sampling does not distort SLIs or dashboards.
- Quota overload is distinguished from intentional sampling.
- New rules do not trigger ingest spikes or drop key tenant/route cohorts.

### Access Control Testing

- In-scope users can view required data.
- Out-of-scope users are denied across UI, API, queries, and exports.
- Developers cannot view restricted raw payloads without authorization.
- On-call can request JIT access during incidents.
- Break-glass works, is audited, and gets revoked.
- Unauthorized users cannot change retention, sampling, or access policies.
- Tenant isolation holds when dashboards are shared or queries are edited.
- Exports cannot bypass redaction or access filters.

### Audit Testing

- Policy changes record before/after, actor, timestamp, and reason.
- Raw data queries and exports are logged as required.
- Audit records cannot be altered by monitored users.
- Alerts trigger on privileged or anomalous actions.
- Audit logs remain accessible if the primary observability backend fails, if required by the threat model.

## 16. Incorporate Results into the Operational Readiness Review

ORR must confirm observability data suffices to operate the service for the required timeframe, sampling does not obscure critical signals, and access permissions are controlled.

Questions to answer:

- Does the inventory include owners, purposes, and classifications for every dataset?
- Is retention justified by incident needs, SLOs, legal, and privacy requirements?
- Have hot/warm/archive lifecycles and deletion been tested?
- Is expired data removed from indexes, replicas, archives, and downstream systems per policy?
- Does sampling distinguish errors, normal traffic, security events, and audit records?
- Does sampling metadata clarify how much data is kept versus dropped?
- Are critical SLIs/SLOs computed from sources free of sampling bias?
- Is redaction applied before sensitive data enters backends?
- Do RBAC/ABAC scope by service, environment, and tenant?
- Do JIT and break-glass have owners, expirations, audits, and review workflows?
- Are queries, exports, dashboard sharing, and API tokens controlled?
- Are there alerts for cost budgets, ingest lag, dropped data, and storage growth?
- Do runbooks cover investigating missing telemetry, failed retention, or blocked access?
- Do remaining risks have risk acceptors and review dates?

Three ORR states can be used:

| State | Conditions Related to Observability Data |
|---|---|
| **Ready** | Retention, sampling, and access policies are clear and tested; essential signals and investigation access meet operational needs |
| **Ready with actions** | Gaps remain within acceptable limits; compensating controls, owners, due dates, and approvers are documented |
| **Not ready** | Essential data is deleted or sampled uncontrollably; raw data access is overly broad; unable to investigate or prove access permissions |

## 17. Example: Observability Policy for an Ordering API

An ordering API generates substantial request logs and traces, some involving payment or inventory errors. The team needs enough data to investigate incidents without storing every request payload long-term.

The policy can be designed as follows:

- Application logs retained 14 days in hot tier; error logs retained longer per incident policy.
- Security and audit events routed to a dedicated dataset with separate access control and retention.
- Trace sampling keeps all error traces and traces breaching latency thresholds via tail sampling, alongside a baseline percentage of normal traces.
- Metrics retain short-term raw resolution and longer-term aggregated metrics for SLO/capacity analysis.
- Authorization headers, cookies, payment fields, and personal identifiers are redacted before ingest.
- Developers view telemetry only for assigned services; on-call uses JIT access for raw traces during incidents.
- Raw payload exports require approval and auditing.
- When an incident opens, an incident hold preserves relevant evidence per procedure; upon closure, owners review and release the hold.
- Dashboards track ingest lag, trace completeness, drop rates, storage growth, and costs.

If payment errors rise, on-call queries error traces within service scope. If restricted raw payloads are needed, they request JIT access under the incident ID. Sampling rules capture errors for debugging without using sampled traces as the sole denominator for the payment success SLI. SLIs are computed from verified counters or event pipelines.

ORR reviews evidence of retention expiry, sampling tests, redaction tests, tenant access tests, JIT audits, and cost dashboards. Once all critical criteria pass and owners confirm, the service can hand over with clear policies.

## 18. Common Mistakes

**Keeping all logs indefinitely.** Costs and data exposure risks grow over time. Define purpose, owners, retention, and deletion.

**Using one retention period for all signals.** Audits, metrics, traces, and debug logs carry different values. Classify by purpose and obligation.

**Counting only raw size.** Indexes, replicas, metadata, queries, and archives create substantial overhead. Calculate total cost.

**Sampling all requests uniformly.** Can miss rare errors or very slow requests. Retain critical signals via rules while keeping a representative baseline.

**Using sampled traces directly for SLIs.** Biased sampling distorts error rates. Base critical SLIs on appropriate, sampling-aware sources.

**Treating sampling as redaction.** A sampled record can still contain secrets or PII. Apply data minimization and redaction before ingest.

**Granting admin rights to all on-call engineers.** Broad permissions widen blast radius. Scope by service, with audited JIT and break-glass.

**Protecting only the dashboard UI.** APIs, exports, tokens, or direct storage can bypass UI filters. Enforce authorization in the backend.

**Not controlling exports.** Downloaded files can persist outside retention and access policies. Require approvals, encryption, expiry, and audits.

**Ignoring downstream systems.** Deleting from the log backend does not remove copies from data lakes, tickets, or archives. Inventory the entire data flow.

**Not testing deletion and legal holds.** Policies may delete needed data prematurely or hold expired data too long. Test both directions.

**Not monitoring dropped telemetry.** When collectors drop data, dashboards look calm even as observability vanishes. Monitor ingestion and drop rates independently.

## Conclusion

Setting retention periods, sampling rates, and data access permissions are three interconnected pillars of observability governance. Retention must stem from investigative needs, SLOs, record-keeping obligations, privacy, and cost; sampling must preserve critical error, security, and audit signals while keeping representative normal samples; access control must restrict by role, service, tenant, purpose, and time.

A policy is operational when inventories have owners, lifecycles and deletions are tested, sampling includes metadata without skewing SLIs, redaction occurs before ingest, queries/exports are audited, and JIT/break-glass support incidents. This evidence helps ORR confirm operations teams have the data needed to detect and investigate incidents while controlling cost, privacy, and access risk.
