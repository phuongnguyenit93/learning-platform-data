# Detecting Anomalous Behavior from Logs and Audit Trails

> **Chapter:** Infrastructure and Application Protection  
> **Module:** `CLOUD_PROVIDERS_ALIBABA` – building, deploying, and operating applications on Alibaba Cloud with ECS, VPC, OSS, databases, containers, serverless, and event integration, emphasizing security, scalability, monitoring, and cost.  
> **Scope:** Using Alibaba Cloud ActionTrail, Simple Log Service (SLS), Security Center, and app/infra logs to detect anomalous access, permission changes, network edits, and unexpected data reads. All account names, IPs, rules, thresholds, and timestamps in examples are simulated.

An application may return zero HTTP errors while underlying infrastructure is altered without authorization: a RAM user creates a new AccessKey, a Security Group opens admin ports to the Internet, or a principal reads thousands of OSS objects overnight. These actions leave **audit trails** and specialized logs. Security observability's value lies in stitching those traces into evidence answering **who did what, to which resource, from where, and whether it was legitimate in context**.

Detecting an anomaly does not automatically mean an attack occurred. A new source IP could be a VPN shift; a large download spike could be an approved backup job. Operators must know when to alert, which evidence to inspect, and how to contain risk without causing self-inflicted outages.

## 1. Learning Objectives and Context

After this lesson, learners will be able to:

1. Distinguish cloud control-plane audit trails from data-plane, OS, network, database, and application logs.
2. Configure ActionTrail delivery to SLS/OSS with retention, access controls, and completeness checks.
3. Normalize `actor`, `action`, `resource`, `source_ip`, `result`, `event_time`, and `region` fields to author detection rules.
4. Design rules combining thresholds, baselines, event sequences, and approved change context.
5. Correlate Security Center, SLS Alerting, and WAF/ALB/ECS/ACK/RDS/OSS signals across multiple sources.
6. Write runbooks for preserving evidence, responding to suspected credential compromise, and evaluating detection effectiveness.
7. Run drills using simulated data to measure false positives, false negatives, detection latency, and cost.

**Scenario:** An e-commerce system runs a Java backend on ACK/ECS behind ALB, stores orders in RDS, invoices in OSS, and uses RAM for permissions. At 02:10, a console sign-in arrives from a new IP; at 02:12, the same account creates an AccessKey; at 02:16, a Security Group changes; by 02:18, OSS read calls surge. The system must detect this suspicious chain, link actor and resources, check change tickets, and notify the security team.

## 2. Log Source Map and Visibility Scope

| Source | What It Can Reveal | Use Case | Limitations to Remember |
| --- | --- | --- | --- |
| **ActionTrail – management events** | Console, API, and SDK actions on Alibaba Cloud resources and permissions | Creating AccessKeys, editing RAM policies, changing Security Groups, disabling trails, console logins | Does not capture SSH sessions, all SQL queries, or every HTTP request |
| **ActionTrail – data events** | Data operations on supported services/resources (e.g., reading OSS objects) | Bulk reading of sensitive data | Not collected by default; requires enabling a data-event trail on target scope |
| **SLS** | Collects, stores, indexes, queries, aggregates, and alerts on ingested logs | Searching events, sequence analysis, alerting | Does not ingest sources automatically without configured delivery/collection |
| **Security Center** | Host logs and security alerts per plan: logins, processes, malware, baselines | Unusual ECS logins, malware, suspicious processes | Log analysis and threat detection vary by edition and region |
| **WAF/ALB access logs** | HTTP metadata, WAF rule hits, statuses, URLs/rates | Endpoint scanning, brute force, suspicious request spikes | Does not show who modified a RAM policy |
| **VPC Flow Logs** | Network flow metadata for enabled interfaces/network scopes | Connections to unknown IPs, port scans, unusual egress | Contains no payload; requires enabling collectors and scope |
| **ECS/ACK/OS logs** | Auth, processes, container logs, Kubernetes API audits if enabled | Unusual SSH/sudo, suspect Pods, service-account rights | ActionTrail is not equivalent to kube-apiserver audit logs |
| **RDS audit / SQL logs** | Database activity depending on engine/feature | Anomalous queries, unauthorized DB logins | Requires compatible tier, scope, and permissions |
| **OSS access logging** | Object/bucket access metadata via OSS native logging | High download counts, unusual source IPs | Distinct from ActionTrail data events |
| **Cloud Config** | Configuration state/history and compliance evaluations | Public buckets, network config drift | Useful to verify resulting state, insufficient alone to identify actors |

Distinguish two views: **ActionTrail shows management calls made**; current resource state shows **whether the resulting change persists**. For failed API calls, check `errorCode` before assuming a resource changed.

### Overall Detection Pipeline

~~~mermaid
flowchart LR
    A["ActionTrail management/data events"] --> L["SLS indexed Logstores"]
    A --> H["OSS archive / audit retention"]
    B["WAF / ALB / VPC / RDS / host logs"] --> L
    C["Security Center alerts"] --> N["Enrichment + correlation"]
    L --> N
    N --> D["Detection rules / anomaly scoring"]
    D --> E["Alert routing + on-call"]
    E --> F["Triage and investigation"]
    F --> G["Containment / recovery"]
    F --> T["Rule tuning, baselines, playbooks"]
    T --> D
~~~

This is a conceptual architecture diagram. Routing WAF, VPC, DB, or Security Center logs into a Logstore requires configuring each source explicitly; never assume logs automatically centralize.

## 3. ActionTrail: Control Plane, Data Plane, and Retention

### 3.1. Default Management Events vs. Optional Data Events

Alibaba Cloud **ActionTrail** tracks account operations via Management Console, OpenAPI, and developer tools. Official docs distinguish:

- **Management events:** create/modify/delete resource calls and admin actions such as `ConsoleSignin`. By default, management event history is queryable for the **last 90 days**.
- **Data events:** read/write operations on supported service data, such as OSS object calls. **Not collected or stored by default**; you must create a trail and enable them for specific resources, event types, and destinations.
- **Long-term storage:** create a **trail** delivering events to SLS or OSS; if pre-trail history is needed, check backfill mechanisms and supported permissions.

Absence of ActionTrail data events in your analysis dataset does not mean nobody read objects. To detect OSS exfiltration, verify an appropriate access-log source covers the right buckets within active retention.

**Delivery latency:** ActionTrail captures and delivers events asynchronously; events reach SLS/OSS after a delay rather than synchronous sub-second streaming. Measure end-to-end latency from `eventTime` to rule firing. For near-real-time prevention, add inline controls from WAF and IAM rather than relying solely on scheduled SLS alerts.

### 3.2. Configuring an Investigation-Grade Trail

1. Identify accounts, regions, monitored sources, and storage regions complying with data governance rules.
2. Open **ActionTrail → Trails**, create a single-account or multi-account trail matching org structure; document name, owner, and covered sources.
3. Enable **management events** for critical admin operations. Enable **data events** selectively on supported services/resources starting with sensitive data stores to evaluate volume/cost.
4. Select **SLS** for querying/alerting and/or **OSS** for archival retention. Check trail status, delivery role permissions, and storage compliance.
5. Configure encryption, read roles, retention, and restrict log deletion/modification. Alert on any trail modification, disabling, deletion, or delivery failure.
6. Perform a harmless test action (e.g., verify a routine read-only query event) and locate it in both ActionTrail and SLS to confirm timestamps and schema.
7. Document which sources are **not** enabled so missing data events are never mistaken for full coverage.

**Note:** With multiple trails, avoid duplicating identical event types from the same region into the same destination, which inflates costs. Across multiple accounts, verify query scopes, cross-account permissions, and target storage rules.

### 3.3. Protecting Logs Against Tampering

Investigative logs must be protected independently of privileges a suspected attacker might already hold. Recommended practices:

- Separate RAM roles for **reading audits**, **managing detection rules**, **managing trails**, **deleting logs**, and **security investigation**.
- Place archives inside an isolated storage boundary where feasible; enable encryption and immutable retention/tamper protection where supported by product and region.
- Record both event time and ingestion time, standardize UTC, and preserve event IDs plus queries used to extract evidence.
- Never delete raw events after normalization; keep raw event references and checksums on exported evidence packages.
- Monitor actions that could disable audit sources; set up logging-gap alerts driven by an independent check.
- When changing retention or data permissions, record review/approval history; even "maintenance" changes must remain traceable.

## 4. Reading ActionTrail Structure and Normalizing Logs

### 4.1. Key Fields

| ActionTrail Field | Meaning During Investigation | Common Traps |
| --- | --- | --- |
| `eventId` | Event identifier for lookup/deduplication | Do not confuse with incident ID |
| `eventTime` | Occurrence timestamp in UTC | Not the log ingestion timestamp |
| `eventName` | Operation/API name | One action type may have multiple API variants |
| `eventType` / `eventRW` | Activity type and read/write flag if present | Does not directly indicate risk severity |
| `serviceName` | Related Alibaba Cloud product | Value may differ from internal service names |
| `userIdentity.type` | RAM user, assumed role, root account, system, etc. | Services acting on a user's behalf may log different identities |
| `userIdentity.userName` / `principalId` | Identity / role session | Not every event includes `userName` |
| `sourceIpAddress` | Request origin or `Internal`/service identifier | May not be the real end-user public IP |
| `acsRegion` / `isGlobal` | Region and global flag if present | Some events are global rather than single-region |
| `referencedResources` / `resourceName` | Referenced resources | Can be an object/array rather than a plain string |
| `requestId` / `requestParameters` | API request and parameters | May contain sensitive information |
| `errorCode` / `errorMessage` | Error when request fails | Handle empty strings, `null`, and missing keys explicitly |
| `eventAttributes.SensitiveAction` | Sensitive-action flag if present | Does not cover every risky action |

Console logins use `eventName` `ConsoleSignin`. MFA indicators appear in nested attributes such as `additionalEventData.isMFAChecked` or `mfaChecked` variants depending on sign-in flow. Never hardcode "missing MFA field = no MFA"; inspect real sample events.

### 4.2. Illustrative Audit Record

~~~json
{
  "eventId": "c4e9e79a-26cd-4d57-9db4-f763c3f61ec8",
  "eventTime": "2026-11-29T02:12:17Z",
  "eventName": "CreateAccessKey",
  "eventType": "ApiCall",
  "eventRW": "Write",
  "serviceName": "Ram",
  "acsRegion": "cn-hangzhou",
  "sourceIpAddress": "203.0.113.24",
  "userIdentity": {
    "type": "ram-user",
    "userName": "deploy-automation",
    "principalId": "example-principal-id"
  },
  "requestId": "req-example-81ab",
  "errorCode": ""
}
~~~

This is **simulated data**. IP `203.0.113.24` belongs to documentation-reserved ranges. This event proves only that key creation was invoked; determining whether it is malicious requires checking success/failure, target principal, change calendar, roles, and subsequent key usage.

### 4.3. Multi-Source Normalized Schema Example

~~~json
{
  "event_id": "c4e9e79a-26cd-4d57-9db4-f763c3f61ec8",
  "event_time": "2026-11-29T02:12:17Z",
  "ingest_time": "2026-11-29T02:12:44Z",
  "cloud": "alibaba",
  "account_alias": "commerce-production",
  "region": "cn-hangzhou",
  "source": "actiontrail-management",
  "actor_type": "ram-user",
  "actor_id": "example-principal-id",
  "actor_name": "deploy-automation",
  "action": "CreateAccessKey",
  "service": "Ram",
  "resource_id": "example-ram-resource",
  "source_ip": "203.0.113.24",
  "result": "success",
  "environment": "production",
  "risk_tags": ["credential_change", "unusual_source"],
  "change_id": null,
  "schema_version": 1,
  "raw_event_ref": "sls://audit-project/actiontrail-logstore?event_id=..."
}
~~~

This is an **illustrative internal schema**, not JSON natively emitted by Alibaba Cloud with these exact fields. Pipelines must handle nested events, success/failure states, unknown actors, and duplicate events—never replacing raw audits with normalized summaries.

A solid schema contract specifies required fields, nullable fields, `result` enums, `actor_id` mapping, schema versioning, `requestParameters` parsing, and resource-ownership joins. Never place API keys, secrets, or user data directly into metrics or alert notifications.

## 5. Designing Anomaly Detection Use Cases

### 5.1. Recommended Rule Catalog

| Code | Signal to Watch | Minimum Sources | Context Needed | Suggested Priority |
| --- | --- | --- | --- | --- |
| D01 | Root/privileged console sign-in from unusual source or time | ActionTrail `ConsoleSignin` | MFA, on-call roster, VPN, approved changes | High in production |
| D02 | Brute-force logins or repeated failures followed by success | ActionTrail sign-in, host auth | Actor/source, rate, NAT IP, privilege level | Medium → high |
| D03 | Key creation or RAM policy expansion out of process | ActionTrail RAM events | Creator, target principal, privilege delta, change ID | High |
| D04 | Security Group/ACL unexpectedly opens management ports wide | ActionTrail + VPC/ECS state | CIDR/port, exposure, owner, timestamp | High |
| D05 | Trail/audit/log collection disabled or redirected | ActionTrail + collector health | Actor, permissions, delivery status, change ID | High |
| D06 | Sudden surge in OSS object reads | ActionTrail data events / OSS access logs | Sensitive bucket, actor, bytes, IP, backup jobs | High for sensitive data |
| D07 | Unusual ECS login/`sudo` or suspicious processes | Security Center / OS logs | User, host, binary hash, changes | Medium → high |
| D08 | Web scanning/exploitation paired with unusual successful requests | WAF/ALB/app logs | Route, response, session, host impact | High if impact seen |
| D09 | RDS data access from unusual principal/source | DB audit + network logs | SQL user, volume, timestamp, sensitivity | High |
| D10 | Chain: login → privilege edit → network open → data reads | Multiple sources above | Shared actor/session/resource chain | Higher than individual rules |

Every rule should define **signal**, **firing criteria**, **owner**, **triage steps**, **evidence sources**, and **common false positives**. Do not classify every anomalous event as an attack.

### 5.2. High-Value Static Rules

Actions with immediate security consequences warrant fast alerts:

- Root account sign-in outside break-glass procedures.
- RAM principal granted overly broad policies or a new AccessKey created outside change windows.
- ActionTrail trail disabled/edited, delivery target changed, or audit-log deletion permissions altered.
- Security Group opening `0.0.0.0/0` or `::/0` to SSH/RDP or sensitive admin ports; check whether the rule actually applies to assets.
- Sensitive OSS bucket changing ACL/policy to allow public reads.
- Automation account credentials used from unapproved sources while creating out-of-scope resources.

`eventName` alone is insufficient. A successful `AuthorizeSecurityGroup` call could be a legitimate health-check update; inspect CIDR, port, target group, and resulting state. Denied calls still merit tracking as permission-probing, though they **do not prove** a resource changed.

### 5.3. Baselines by Actor and Environment

A batch script reading 10,000 objects/day is normal; that same volume from an account logging in twice a month is suspicious. Build baselines over comparable windows, grouped by:

- Actor/role, account, region, day of week, and active hours.
- API call counts per operation, permission-denied counts, and source IPs.
- Objects/bytes read from buckets, modified resource counts, and policy-edit frequency.
- Network egress volume, sensitive API endpoints, and blocked action ratios.

An outlier-resistant deviation score:

\[
z_{\mathrm{robust}}(x) =
\frac{x-\operatorname{median}(X)}
     {1.4826 \cdot \operatorname{MAD}(X)+\epsilon}
\]

Where `X` represents historical values over comparable windows. High scores yield **anomaly candidates**; thresholds must be tuned to volume, seasonality, risk, and real datasets. For new actors lacking history, use static rules or time-bound allowlists with manual review. When baseline values hover near zero, add a minimum count threshold so a single call does not flood alerts.

### 5.4. Correlating Events into Attack Chains

~~~text
02:10  ConsoleSignin succeeded from IP unseen in 30 days
02:12  CreateAccessKey invoked by newly signed-in principal
02:14  RAM policy attached granting new rights to production role
02:16  Network rule altered to open management port
02:18  OSS data read events spike on invoice bucket
~~~

Not every step shares identical `userIdentity.userName` when roles are assumed via STS. Correlate across `account`, `principal/session`, resource IDs, timestamps, and dependency maps; avoid chaining solely by IP because NATs are shared.

Detection policy pseudocode:

~~~yaml
# Internal logical convention; not an SLS or Security Center import schema.
rule_id: suspicious-privilege-change-and-data-access
window: 15m
correlation_keys: [account_alias, actor_id]
required_signals:
  - privileged_signin_from_new_source
  - accesskey_or_policy_change
  - network_exposure_or_sensitive_data_read
severity: high
route_to: cloud-security-oncall
allow_exception:
  - approved_change_with_matching_scope_and_time
evidence_fields: [event_id, event_time, resource_id, raw_event_ref]
~~~

When all three stages appear together, escalate priority above isolated alerts. If only one stage appears, preserve evidence and alert according to that single action's severity.

## 6. Implementing Queries and Alerts in SLS

### 6.1. Preparing Data and Indexes

Before writing queries, verify ActionTrail delivers to the right SLS Logstore, region, timestamps, and sample events. For nested JSON events, inspect ingest/index settings: fields may be stored as JSON strings, extracted fields, or raw full-text. **Never assume** `userIdentity.userName` is directly queryable in SQL in every Logstore.

A clean instructional setup uses a learning Logstore `normalized-security-events` with flat indexed fields: `event_time`, `actor_id`, `action`, `source_ip`, `result`, `resource_id`, `source`, `account_alias`. Ensure indexes are enabled for queried fields. In production, retain raw event references and original access controls.

### 6.2. Query: Repeated Login Failures Within 5 Minutes

Assuming the Logstore contains the **normalized flat fields** above:

~~~sql
* | SELECT actor_id, source_ip,
           COUNT(*) AS failed_attempts
    WHERE action = 'ConsoleSignin'
      AND result = 'failed'
    GROUP BY actor_id, source_ip
    HAVING COUNT(*) >= 8
    ORDER BY failed_attempts DESC
    LIMIT 100
~~~

Schedule an SLS Alert Monitoring Rule with a **5-minute** window and frequency accounting for ingestion lag; trigger when query results return at least one row. This sample SQL targets flat fields, **not every raw ActionTrail Logstore verbatim**. Confirm how error codes map to `result='failed'` against live logs.

Eight failures in 5 minutes is a starting threshold; if one source fails across multiple accounts then succeeds once, correlate to escalate severity. Never auto-lock an actor solely for appearing from a new IP.

### 6.3. Query: Sensitive Permission Changes

~~~sql
* | SELECT actor_id,
           COUNT(*) AS sensitive_changes,
           COUNT(DISTINCT source_ip) AS source_ip_count
    WHERE source = 'actiontrail-management'
      AND action IN (
        'CreateAccessKey',
        'AttachPolicyToUser',
        'AttachPolicyToRole',
        'CreatePolicyVersion'
      )
      AND result = 'success'
    GROUP BY actor_id
    HAVING COUNT(*) >= 2
    ORDER BY sensitive_changes DESC
    LIMIT 100
~~~

Cross-check exact `eventName` values for your RAM APIs/regions and include inline policies, role assumptions, or equivalent operations. **High-impact single actions** still warrant standalone rules even if fewer than two events occur.

### 6.4. Query: Unusual OSS Reads

~~~sql
* | SELECT actor_id, resource_id AS bucket_or_resource,
           COUNT(*) AS read_calls
    WHERE source = 'actiontrail-data'
      AND action = 'GetObject'
      AND result = 'success'
    GROUP BY actor_id, resource_id
    HAVING COUNT(*) > 1000
    ORDER BY read_calls DESC
    LIMIT 100
~~~

If OSS data events are not enabled for a bucket, zero query results **do not mean zero reads**. Alongside read counts, examine bytes transferred, data sensitivity, source IPs, backup/migration jobs, and Internet paths.

### 6.5. From Query to Accountable Notification

In SLS:

1. Open the Project/Logstore, run the query in **Query and Analysis** over the right time range, and validate against valid test events.
2. Create an **Alert Monitoring Rule** specifying query, evaluation cadence, and trigger condition (e.g., rows returned or count threshold exceeded).
3. Attach labels for account, environment, rule ID, severity, service/resource owner, and runbook.
4. Configure an **Alert Policy** for grouping/deduplication and scoped silencing, plus an **Action Policy** routing to on-call channels.
5. Test alert firing, notification delivery, latency, recovery, and deduplication so a single incident does not spam pages.
6. Monitor query/ingest costs and permissions, since alert payloads themselves can inadvertently leak account IDs or IPs.

Use built-in Security Center detection rules where supported, evaluating **Threat Analysis and Response** correlation capabilities per edition/region. Pair those with SLS custom rules without firing duplicate un-correlated alert streams.

## 7. Evaluating Context, Confidence, and Reducing Noise

An action warrants higher priority when multiple risk factors align:

| Signal | Potentially Benign When | More Suspicious When |
| --- | --- | --- |
| Login from new IP | VPN, CI runner, or on-call engineer relocated | Root account, off-hours, no MFA, followed by privilege edits |
| Added Security Group rule | Approved change, narrow port, exact CIDR | Opened admin port to Internet, no ticket |
| Heavy OSS object reads | Scheduled batch export/backup by dedicated role | Sensitive bucket, new actor, odd IP, outbound surge |
| Many denied API calls | Misconfigured client being fixed | Probing varied sensitive APIs as if mapping permissions |
| Loss of ActionTrail delivery | Network/collector/permission glitch | Follows actions reducing logging rights or deleting trails |

Systems can apply internal risk scoring to prioritize triage queues:

\[
R=w_I I_\mathrm{identity}+w_A I_\mathrm{action}
+w_T I_\mathrm{target}+w_C I_\mathrm{context}
+w_S I_\mathrm{sequence}
\]

Values of `I` and weights must be calibrated against historical incidents and real reviews. **Scores assist triage prioritization**; they do not prove attacker intent or identity.

Reduce noise properly: group by account + actor + rule + resource while keeping raw events; define allowlists with owner, change ID, and expiration; separate staging from production; never silence log-deletion or broad-permission rules merely because of a deployment. Pair this with independent health alerts checking trail/collector/destination delivery.

## 8. Investigating and Responding to an Anomalous Chain

### 8.1. Sample Incident Timeline

| Time UTC | Evidence | Investigative Questions |
| --- | --- | --- |
| 02:10 | `ConsoleSignin` from new IP | Who is the actor? Valid MFA/VPN? |
| 02:12 | `CreateAccessKey` | Did the API succeed? Which principal owns the key? |
| 02:14 | RAM policy changed | Which permissions expanded? Change ticket present? |
| 02:16 | Security Group changed | Which CIDR/port opened; is it actually exposed? |
| 02:18 | OSS reads surged | Sensitive bucket? How many objects/bytes? |
| 02:19 | Correlation alert | Any related host/WAF/DB alerts? |

Answer before closing an incident: are raw events genuine and from the right account/region; are duplicates excluded; was the actor a RAM user, assumed role, or system; was source IP NAT or `Internal`; did the operation succeed and change state; was there a valid job/maintenance; and was the new credential/session used subsequently?

### 8.2. Simulated Investigation Ticket

~~~yaml
# Internal template, not an Alibaba Cloud API payload.
incident_id: SEC-20261129-014
detected_at: "2026-11-29T02:19:00Z"
priority: P1
status: investigating
owner: cloud-security-oncall
subject: "Unexpected privilege change followed by OSS access"
account_alias: commerce-production
actors: ["example-principal-id"]
resources: ["invoice-bucket", "orders-prod-security-group"]
raw_event_ids:
  - event-signin-example
  - event-key-create-example
  - event-policy-example
  - event-object-read-example
change_ticket: null
evidence_refs:
  - "sls://audit-project/actiontrail-logstore"
  - "oss://audit-archive/security-case/SEC-20261129-014/"
~~~

In tickets, separate **facts** (observed in events), **hypotheses** (unproven), and **response actions** (taken by responders). Never paste sensitive `requestParameters` into public tickets.

### 8.3. Response Runbook

1. **Verify and preserve:** record incident ID, time window, sources, raw event IDs, queries, log references, and findings; restrict evidence access. Preserve evidence before remediation.
2. **Scope:** identify account, principal/session, AccessKey/role, resources, VPC, region, hosts, buckets, and affected data. Correlate ActionTrail with Security Center, VPC/WAF, and DB/OSS access logs.
3. **Assess confidence and impact:** check change tickets, on-call logs, CI/CD, MFA, and owners; look for follow-on actions, modified resources, and potentially accessed data.
4. **Contain risk per procedure:** with sufficient evidence and authority, revoke/rotate credentials, strip unauthorized policies, restrict Security Groups, or isolate suspect workloads. Before disabling a production role, prepare replacement credentials/services to prevent unintended outages.
5. **Verify:** unauthorized access blocked, logs intact, no persistence remaining, critical apps healthy, and new controls/approvals active.
6. **RCA and improve:** document verified timeline, root cause, impact, missing rules, alert recipients, and detection latency; update playbooks and retest.

Never auto-delete hosts, event logs, buckets, or accounts en masse just to clear alerts: it destroys forensic evidence. If using auto-remediation via Function Compute/EventBridge or SOC tools, enforce least privilege, idempotency, rate limits, and audit trails.

## 9. Operating Security Center, Multiple Accounts, and Cost Control

**Security Center** includes Log Analysis and Threat Analysis and Response to correlate multi-source logs/alerts via detection/correlation rules depending on edition and supported regions. Always check which log sources actually populate and current product policies. Certain network-log delivery flows in Security Center Log Analysis/CTDR changed starting March 2025; do not assume they guarantee full DNS, network session, or Web log coverage.

Across multiple accounts, define ownership boundaries: app teams read service logs, security queries and authors detections, audit holds evidence-read access, and platform maintains pipelines; anyone able to edit ActionTrail should not simultaneously be able to delete archive copies unchecked. Use short-lived RAM roles/STS and least-privilege access.

Costs stem from ActionTrail data-event volume, network/web/DB logs, indexed fields, long-term storage, scheduled alert queries, and external notification channels. Prioritize:

- Retaining **sensitive control-plane actions** completely with long-term investigative capability.
- Scoping data events to sensitive buckets/resources, measuring actual volume before expanding.
- Keeping hot searchable logs in SLS per investigative need, with secure long-term OSS archival.
- Never disabling a source solely for cost savings when it is the sole evidence for a critical use case; document explicit **coverage gaps**.
- Monitoring delivery errors, ingest lag, quotas, and missing logs as dedicated monitoring incidents.

## 10. Measuring Detection Effectiveness

| Metric | Definition | What to Watch Out For |
| --- | --- | --- |
| Coverage | Use case has active data source + fields + rule + recipient | Having a rule alone is insufficient if data events are off |
| Detection latency | `alert_time - event_time` | Depends on trail delivery, log indexing, and evaluation cadence |
| MTTD | Time from start of malicious activity to substantiated detection | Requires true incident start, not just final event timestamp |
| MTTA | Time from alert delivery to responder acknowledgment | Requires reliable on-call rotations and channels |
| Precision | True positives / total evaluated alerts | High precision does not guarantee high recall |
| Recall | True positives / total known test scenarios detected | Hard to measure without ground truth / purple-team drills |
| False positives | Alerts triggered by benign activity requiring no action | Group by rule, account, region, and hour |
| Missing-log duration | Gap duration when an active source stops emitting | Log loss may be a bug or deliberate tampering |
| Notifications / incident | Alert volume per real incident | Over-grouping can mask distinct incidents |
| Cost / use case | Collection, analysis, and operational cost per use case | Trade off against accepted risk |

To measure false negatives, maintain a test suite of known anomalous patterns, run periodic drills, compare independent telemetry, and review incidents discovered only by users or external audits.

## 11. Hands-On Exercise: Tracing a Suspicious Activity Chain

**Task:** In an Alibaba Cloud test account, use ActionTrail management events, SLS, and simulated data to build a detection workflow. If enabling data events, use only a test bucket with dummy data and check costs. Never create overly broad AccessKeys, open admin ports to the Internet, or touch production customer data.

### Steps

1. Create/verify an ActionTrail management-event trail to SLS; confirm a benign admin event arrives. Record region, account, Logstore, and retention.
2. Create a test Logstore with the normalized schema and ingest 100–500 normal events plus a simulated 5–10 event chain from D01–D10. Never overwrite ActionTrail's managed Logstore.
3. Run queries for login failures and sensitive privilege edits; add a simulated correlation rule keyed by account/actor/time window.
4. Configure alert routing by severity, owner, channel, and grouping/dedup; fire a canary alert to verify delivery.
5. Simulate a logging gap (without disabling production trails) and test gap detection.
6. Investigate the timeline, documenting hypotheses, evidence, and response recommendations.
7. Measure false positives, detection latency, notification count, coverage, and cost; record post-tuning rule updates.

### Minimum Test Suite

| Scenario | Input | Expected Outcome |
| --- | --- | --- |
| T01 | Sign-in from approved IP during normal hours | Queryable in logs, does not page P1 |
| T02 | Nine login failures within 5 minutes | Repeated-failure alert fires |
| T03 | New-source login → create key → policy update | High-priority correlation alert |
| T04 | Unusual network rule widening | Alert tagged with resource/CIDR/port |
| T05 | 2,000 object reads on sensitive bucket | Alert fires if data-event coverage enabled |
| T06 | Collector stops sending despite source test events | Logging-gap alert fires |
| T07 | Valid CI/CD IP change with change ticket | Alert suppressed with explicit scope + TTL |
| T08 | Two independent incidents in two accounts | Not merged into a single incident |
| T09 | Simulated webhook notification failure | Delivery-failure telemetry triggers fallback channel |

**Acceptance criteria:** raw-to-normalized field mapping and event IDs; queries working on test Logstore; detection of suspicious chains and logging gaps; dangerous events never masked; alerts carry owners/runbooks; evidence free of secrets/PII; containment plan verifies impact and blast radius; disabled sources explicitly logged as coverage gaps.

## 12. Design Mistakes to Avoid

1. **Equating ActionTrail with all activity logs:** it does not record every SQL query, SSH session, or HTTP request.
2. **Assuming data events are enabled automatically:** data-level operations require properly scoped trails.
3. **Relying solely on default 90-day retention:** long-lived incidents exceed default lookup windows.
4. **Detecting on `eventName` alone:** ignores actor, outcome, parameters, and actual resource impact.
5. **Treating source IP as identity:** IPs may be shared NATs, `Internal`, or service identities.
6. **Allowing suspected actors to delete logs:** protect audit logs with strict permissions and integrity checks.
7. **Applying fixed thresholds across all users:** batch jobs trigger noise while single high-risk edits slip past.
8. **Auto-locking every principal on a new IP:** causes outages for legitimate users without sufficient evidence.
9. **Ignoring logging gaps:** zero alerts can mean broken telemetry rather than zero attacks.
10. **Ignoring false negatives:** reviewing only alerts that fired leaves blind spots unmeasured.
11. **Correlating solely by IP:** misgroups users behind NAT and misses role/session switches.
12. **Treating an alert as a final verdict:** alerts are leads that must be verified per runbook.

## 13. Alibaba Cloud References

Capabilities vary by region, edition, console version, and date; verify in your active environment:

- [ActionTrail – Product overview](https://www.alibabacloud.com/help/en/actiontrail/product-overview/what-is-actiontrail): management/data events and delivery.
- [ActionTrail – Management event structure](https://www.alibabacloud.com/help/en/actiontrail/user-guide/management-event-structure): `eventName`, `userIdentity`, `errorCode`, `requestParameters`, and audit fields.
- [ActionTrail – Create a single-account trail](https://www.alibabacloud.com/help/en/actiontrail/user-guide/create-a-single-account-trail): event types, destinations, permissions, and backfill.
- [ActionTrail – Single-account trail overview](https://www.alibabacloud.com/help/en/actiontrail/user-guide/single-account-trail-overview): delivery and storage.
- [ActionTrail – Query events quickly](https://www.alibabacloud.com/help/en/actiontrail/quick-query-events): querying management event history.
- [ActionTrail – Security for auditing](https://www.alibabacloud.com/help/en/actiontrail/use-cases/guarantee-the-security-of-events-for-auditing): protecting audit events from tampering.
- [SLS – Create an alert rule](https://www.alibabacloud.com/help/en/sls/create-an-alert-monitoring-rule-for-logs): log-query alert rules.
- [SLS – Alerting](https://www.alibabacloud.com/help/en/sls/sls-alerting/): architecture, queries, alert management, and action policies.
- [Security Center – Manage log data](https://www.alibabacloud.com/help/en/security-center/user-guide/manage-log-data): host/security log analysis.
- [Security Center – Detection rules](https://www.alibabacloud.com/help/en/security-center/rule-management): predefined/custom rules and correlation.
- [Security Center – Notice on log analysis changes](https://www.alibabacloud.com/help/en/security-center/notification-log-analysis-and-threat-analysis-and-response-function-update): 2025 network-log support updates.
