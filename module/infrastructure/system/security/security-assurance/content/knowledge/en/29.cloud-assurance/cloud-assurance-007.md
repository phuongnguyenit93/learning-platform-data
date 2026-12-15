# Cloud Logging

A company develops a multi-organization document management SaaS platform on the cloud. The organization enabled API Gateway logs and routed application logs to a centralized system. When an account compromise is suspected, the SOC wants to know who modified IAM policies, whether any buckets were opened publicly, who accessed another tenant's documents, and whether a worker exfiltrated data to an unapproved destination. They discover only HTTP access logs exist; cloud audit logs in a secondary account were never collected, object storage data-access logs were not enabled on sensitive resources, and a configuration change had broken application log forwarding two days earlier.

The system **has logs**, yet **lacks sufficient evidence to answer critical security questions**. This is the exact problem of **Cloud logging** in **Cloud assurance**: not merely configuring a place to write logs, but having solid grounds that required events **are generated, collected, protected, delivered where needed, retained for the right duration, and usable for investigation, detection, and auditing**.

In module **SECURITY_SECURITY_ASSURANCE**, Cloud logging serves the goal of building evidence-backed confidence in security controls. The required traceability chain is **risk / threat → security requirement → logging control → event source → effective configuration → test → evidence → finding / remediation → assurance decision**. A dashboard showing huge log volume does not prove that a specific unauthorized action can be traced.

## 1. What Is Cloud Logging?

**Cloud logging** is the set of mechanisms that generate and govern logs related to resources, APIs, identities, workloads, and connections in a cloud environment. Logs can originate from the **cloud provider**, **managed infrastructure**, **clusters/containers**, **applications**, **identity providers**, or intermediate security layers.

A log event can describe:
- Who or what component performed the action?
- What action was performed, on what type of resource?
- Timestamp, outcome, and relevant environment?
- What is the request path / correlation ID?
- Was there a policy change or data access?
- Are there signs of privilege abuse, authentication failures, configuration changes, or logging pipeline outages?

**Cloud logging assurance** evaluates the trustworthiness of the entire chain from **originating source** to **evidence usability**, rather than checking only a "logging enabled" flag.

### 1.1. Logs, Metrics, Traces, and Audit Evidence Differ

| Concept | Purpose | Example | Limitations |
|---|---|---|---|
| **Application log** | Records events from applications | Decision `document.download denied` | May lack cloud identity and infrastructure path |
| **Cloud audit log** | Records cloud API/management activities | IAM policy modified | Does not automatically log all business actions inside apps |
| **Access / request log** | Records requests at gateway/proxy/service | Method, route, status, and duration | Does not necessarily show per-document authorization decisions |
| **Network / flow log** | Records network flow metadata | Source, destination, port, action | Usually cannot read application payload or end-user identity |
| **Metric** | Aggregated values over time | Failed logins per minute | Loses individual event granularity |
| **Distributed trace** | Links spans across components | API request → queue → worker → storage | May use sampling; not a complete audit trail |
| **Security evidence record** | Controlled artifact supporting a claim | Logs + configuration + test run + reviewer | Trustworthy only when scope, source, and integrity are clear |

**Observability** typically combines logs, metrics, and traces. **Security logging** emphasizes completeness of audit-worthy events, attribution, data protection, and usability for detection/investigation. A sampled tracing system cannot substitute for mandatory audit logs on critical actions.

### 1.2. Concepts to Distinguish

- **Event generated:** the system produces a record.
- **Event emitted:** the application or service sends the record out to a collection mechanism.
- **Event ingested:** the collector/stream receives the record.
- **Event retained:** data is stored in a location with a retention policy.
- **Event searchable:** records can be found in the index/investigation system.
- **Event actionable:** alerts or queries support detection/investigation with sufficient context.
- **Event trustworthy:** backed by verified provenance, integrity, timestamps, access controls, and documented limits.

An event printed only to container stdout can be lost when a pod is replaced, even if the developer sees `logger.info(...)` executed.

## 2. From Threat Model to Logging Requirements

Never start with "enable all logs across the entire cloud." Log types differ in value, cost, privacy impact, and storage mechanics. Start from **risk scenarios** and **security requirements** to define what must be observed.

### 2.1. Risks That Logging Must Support

| Risk / threat scenario | Investigation question | Critical logs / evidence |
|---|---|---|
| Cloud admin key compromised | Who called APIs to alter permissions or create new keys? | Identity/control-plane audit, actor, source context |
| Sensitive bucket opened broadly | When did the policy/ACL change and by which identity? | Cloud configuration/audit events, resource snapshots |
| User reads another tenant's document | Which principal requested which object, and what was the auth decision? | Application authorization event, object/tenant context |
| Export worker reads abnormally high data | Which job, who created it, which worker identity, and where was output written? | API/job/worker events, storage access logs per scope |
| Workload contacts unfamiliar destination | Which source workload connected to what target, and was it blocked? | Network flow, proxy/egress, DNS logs where applicable |
| Security logging disabled | Who changed config, when did the last log arrive, and was an alert raised? | Independent audit, config drift, delivery heartbeat |
| Secret read in violation of policy | Which role accessed which secret? | Secret manager data-access audit where supported |
| Deployment opens unintended rights | How did release, config, IAM/SG change? | CI/CD audit, cloud activity, deployment provenance |

One finding may require **multiple complementary log sources**. For instance, `download=200` at the API does not prove the user was authorized; you need principal, authorization decision, and object ownership within permissible logging data boundaries.

### 2.2. Sample Security Requirements

> **SR-LOG-01 — Auditability:** All cloud administrative privilege changes and access policy modifications on in-scope sensitive resources must leave an audit event traceable to actor, action, resource, timestamp, and outcome per platform capabilities.

> **SR-LOG-02 — Authorization events:** Sensitive application data access actions must emit a security event sufficient to identify principal, resource type, allow/deny decision, and correlation ID, without logging document contents or secrets.

> **SR-LOG-03 — Logging pipeline health:** When a mandatory log source stops operating, undergoes configuration changes, or fails to deliver events under expected conditions, operations must detect and investigate per policy.

> **SR-LOG-04 — Evidence protection:** Audit-scope logs are protected against unauthorized access, modification, or deletion, with retention and data-handling policies enforced.

These requirements must be made **testable**. Saying "complete logs" is vague; specify event types, resource sources, expected fields, environments, retention, recipients, and proving test cases.

## 3. Shared Responsibility in Cloud Logging

The **shared responsibility** model splits duties across IaaS, PaaS, SaaS, and individual services. The cloud provider operates underlying platform infrastructure, while customers remain typically responsible for configuring, selecting event sources, log viewing permissions, retention, and alert responses within their managed scope.

| Layer | What the provider may manage | What the customer typically must do |
|---|---|---|
| **Cloud control plane** | Generate certain audit/event records per service | Enable needed settings, organize collection/retention/alerts across accounts/projects |
| **Managed database / storage** | Support audit/data-access/configuration logs | Choose required log levels, protect data, verify instance/bucket scope |
| **Virtual machines** | Cloud provides infrastructure/metadata | Install agents or configure OS and app logging, monitor agent health |
| **Managed Kubernetes service** | Some control-plane components | Choose control-plane audit options, workload/stdout, CNI/network, RBAC, and log sinks |
| **Identity integration** | IdP records or supplies audit/auth events per feature | Configure ingestion, authorization, test events, and handle incidents |
| **Third-party SaaS** | Provider operates the service and source logs | Contracts, audit export/APIs, scope, SLAs, and evidence handoff capabilities |

**Never assume "cloud has audit logging enabled" means every action is saved.** Inspect service, region, event types, enabled features, access permissions, service tiers, and specific limitations. With managed SaaS, log export capabilities can differ substantially from IaaS.

### 3.1. Responsibility Along the Event Path

In an incident, an event may start in a browser, pass through a gateway, application, queue, worker, and cloud object storage. The provider may log the object-storage API call; yet only the application understands the **end-user principal**, **tenant**, **business job**, and document-level authorization decision. Both sources must correlate without falsely assuming the provider principal is the end user.

## 4. Cloud Log Categories to Distinguish

### 4.1. Control-Plane / Management Activity Logs

Record administrative operations, e.g., creating VMs, changing roles/policies, altering security groups, toggling service configs, or changing log destinations. These events are crucial for detecting **privilege escalation, persistence, weakened security controls, and configuration drift**.

Not every management log records full *before/after* state. Sometimes resource snapshots, IaC plans, and change records must be correlated to determine exactly which rule was broadened.

### 4.2. Data-Plane / Data-Access Logs

Describe data read/write operations or resource API calls, such as accessing objects in a bucket or calling sensitive data services. These can **differ by default** from management logs and incur high costs; classify by resource and risk.

Storage data-access events typically show the **cloud/service principal executing the request**, not necessarily the downstream app user. Therefore correlate app/worker logs with storage access using correlation IDs and permission mapping.

### 4.3. Identity / Authentication Logs

Include logins, MFA failures, tokens/sessions, credential creation/revocation, role/binding edits, privileged account usage, and certain service account activities. Logs from cloud IAM, IdPs, directories, and applications may differ.

Never put passwords, access tokens, refresh tokens, private keys, or full authorization headers into audit events. **Log authentication events**, not the secrets used to authenticate.

### 4.4. Network, DNS, Load Balancer, and WAF Logs

Used to inspect network flows, ingress requests, WAF verdicts, DNS queries, or outbound connections. Useful for triaging SSRF, anomalous egress, traffic to admin endpoints, and attack indicators.

Network flow logs are typically **metadata** subject to feature-dependent aggregation/sampling; they are not full packet captures. A flow logged as `ACCEPT` at the network layer does not prove the application permitted that business operation.

### 4.5. Compute, Container, and Orchestration Logs

Include process/OS audits, container stdout/stderr, Kubernetes audits, control-plane activities, scheduler/cluster logs, and workload events. Distinguish pod events from application security events.

If an application writes only to local files inside a container without a shipper or persistent mechanism, logs can vanish when the container is replaced. For Kubernetes, verify node-level collection mechanisms, log rotation, scanned namespaces, and pod/host coverage.

### 4.6. Application, Business, and Security Decision Logs

Critical events often known only to the application:
- Login/session state and resource-level authorization outcomes.
- Creating/editing/sharing documents, changing owners/tenants in controlled workflows.
- Export jobs created, executed, failed, or completed.
- Denied access to sensitive APIs.
- Business policy or user permission modifications.
- Product API key issuance/revocation activities.

**Business audit events must describe decisions and minimal context**, without turning the logging system into a replica of customer data.

## 5. Specifics on AWS, Azure, and Google Cloud

Platforms differ in service names, log classifications, default scopes, and export configurations. Check current documentation for **the exact service and features in use** before claiming a source is fully collected.

| Cloud | Example control-plane source | Example data / network / workload | Verification points |
|---|---|---|---|
| **AWS** | AWS CloudTrail management events | CloudTrail data events per resource, VPC Flow Logs, WAF/ALB logs, workload logs via CloudWatch or other pipelines | Trails/event data stores, event selectors, account/region/organization scope, and destinations |
| **Microsoft Azure** | Azure Activity Log | Azure resource logs via diagnostic settings or integrations, network/identity logs per service | Subscription/resource scope, diagnostic categories, export destinations, retention, and tenant identity |
| **Google Cloud** | Cloud Audit Logs, including Admin Activity and service-supported types | Data Access audit logs when configured and supported, VPC Flow Logs, Cloud Logging workloads | Project/folder/organization, log categories, exclusions, sinks, bucket retention, and access permissions |

### 5.1. AWS: Management Events Differ from Data Events

CloudTrail can record different activity types; **seeing some management events should not be treated as proof that all object-level access is logged**. Check data event selectors and selected resources if tracking those operations is required. Across multiple accounts/regions, assess centralized governance and actual organizational coverage.

Not every event appears immediately in search destinations. Account for collection latency, permissions, resource selection, and storage mechanisms.

### 5.2. Azure: Activity Log and Resource Logs Are Not Uniform

Activity Log primarily covers subscription/control-plane operations. Resource/service logs may require **diagnostic settings** or separate export mechanisms, and not all categories share identical content. When assessing, inspect originating sources, subscription/resource scopes, destinations, and retention policies.

Identity logs may live in the identity service under separate access/export mechanisms; never assume subscription Activity Log covers all user sign-in events.

### 5.3. Google Cloud: Audit Categories and Sinks

Google Cloud distinguishes Cloud Audit Logs categories by service capability; certain Data Access logs are not necessarily enabled or configured identically to Admin Activity. Verify coverage across project/folder/organization, routing configurations, exclusions, log buckets, retention, and IAM on audit logs.

A created sink does not automatically prove every source event reaches the desired destination, especially when exclusions, missing permissions, or wrong scopes exist.

### 5.4. Multi-Cloud Needs a Common Model Without Erasing Differences

Fields like `actor`, `action`, `resource`, `event_time`, `outcome`, and `cloud_scope` can be normalized for analysis. However, retain the **raw event/reference** alongside provider-specific semantics. For example, "success" in an API event does not always mean business-level success, and a source carrying only management logs must not be mis-normalized as "full audit coverage."

## 6. Reference Cloud Logging Architecture

```mermaid
flowchart LR
    CP["Cloud control-plane audit"] --> COL["Collectors / subscriptions / sinks"]
    DATA["Data-access + storage audit"] --> COL
    ID["Identity + auth events"] --> COL
    NET["Network / DNS / gateway logs"] --> COL
    APP["API, queue, worker audit"] --> COL
    COL --> Q["Stream / durable buffer"]
    Q --> N["Normalize + redact + validate"]
    N --> HOT[("Search / SIEM / detections")]
    N --> ARCH[("Protected archive / retention")]
    HOT --> SOC["SOC triage / incident response"]
    ARCH --> AUD["Assurance / audit evidence"]
    Q -. "Health, lag, dropped events" .-> MON["Pipeline monitoring / alerts"]
    MON --> SOC
```

This is a **logical architecture**, not a requirement to use a single product. Small systems may use managed logging directly; large enterprises may run multiple collectors, buses, and repositories. What matters is that **each step has an owner, failure handling, and verifiability**.

### 6.1. Where Log Loss Can Occur

- Event source not enabled or lacks emission/export permissions.
- Newly created resources fall outside collection configurations.
- Collector/agent not running on new nodes/pods.
- Queue full, network failures, or quota/rate throttling.
- Filters mistakenly drop security events.
- Schema transformations strip actor/tenant/resource context.
- Hot index expires before investigation while archive failed to receive records.
- Query permissions prevent SOC from seeing logs even though data exists.
- Key/permission changes block consumers from decrypting logs.
- Attackers hold rights to alter logging config or delete logs within the same account.

**Logging pipeline health** must be controlled like a security control itself, rather than merely watching total event counts.

## 7. Establishing an Inventory and Log Coverage Matrix

Before enabling detectors, identify **which assets must produce which log types**.

### 7.1. Illustrative Matrix for SaaS

| Asset / boundary | Expected event | Source | Owner | How to prove |
|---|---|---|---|---|
| Organization cloud accounts | IAM/security config changes | Provider control-plane audit | Cloud security | Test event + account/region scope |
| Sensitive object storage | In-scope object reads/writes | Provider data-access audit | Data platform | Object access test and event arrival at destination |
| Public API Gateway | Requests, routes, outcomes | Gateway access logs | Platform | Request test with request ID |
| Document API | Authorization allowed/denied | Application security events | Service owner | Negative/positive authorization tests |
| Export queue / worker | Job created/started/completed/denied | App/queue/worker logs | Backend owner | Test job and correlation to output |
| Identity provider | Sign-in/MFA/role changes | Identity audit export | IAM owner | Test identity event |
| Private network | Egress, DNS, flow metadata | Flow/proxy/DNS logs per platform | Network team | Approved flow test |
| CI/CD / registry | Deploys, role use, artifact changes | CI and registry audits | DevSecOps | Release event and artifact reference |
| Logging infrastructure | Log config/sink changes, access, deletions | Independent audit/admin logs | Security operations | Change event + delivery heartbeat |

The matrix must bind **environment/account/region/project/cluster**, especially when only certain locations hold sensitive data. A service spanning two regions may log in one region yet omit the other.

### 7.2. Distinguishing Coverage States

| Status | Meaning |
|---|---|
| `REQUIRED` | Clear requirement exists for event/source |
| `CONFIGURED` | Configuration is declared |
| `ENABLED` | Runtime/effective setting is enabled |
| `GENERATED` | Test or activity generates an event at source |
| `DELIVERED` | Record arrives at the right collector/destination |
| `SEARCHABLE` | Reviewers can find and interpret the event |
| `ALERT_TESTED` | Signal is interpreted into a proper alert |
| `INCOMPLETE` | Gap, timeout, lack of identity, or missing log type |
| `EXEMPTED` | Exception with owner, scope, and expiry |
| `NOT_APPLICABLE` | Evidence-backed rationale for non-applicability |

**CONFIGURED does not mean VERIFIED.** If a resource produces no events, checking an empty dashboard once does not prove the configuration works.

### 7.3. Log Source Owner and Data Owner

Logs can contain personal information or multi-tenant data. The **source owner** ensures correct event generation, the **pipeline owner** ensures collection and delivery, the **security owner** defines detection capabilities, and the **data/privacy owner** sets usage/retention limits per applicable obligations. Do not dump all responsibility onto a SOC team merely because the SOC reads logs.

## 8. Designing Structured Security Events

Free-text logs are easy to write yet hard to query, validate fields on, and correlate. For critical security events, use **structured logging** and versioned schemas.

### 8.1. Fields to Consider

| Field | Purpose | Notes |
|---|---|---|
| `event_id` | Identify record for deduplication / audit | Needs sufficiently stable ID generation |
| `event_type` | Event category | Governed dictionary of event types |
| `event_time` | Timestamp recorded by source | Include timezone/UTC; do not substitute ingestion time |
| `ingested_at` | Timestamp pipeline received event | Measures latency; may differ from event time |
| `environment` | Production/staging | Avoid mixing data |
| `cloud_account/project` | Cloud scope | May be sensitive information |
| `service / version` | Source and artifact | Aids release-level investigation |
| `actor_type / actor_id` | Human, service, workload, or automation | Never store secrets |
| `tenant_ref` | Related tenant scope | Use opaque IDs and access control |
| `resource_type / resource_ref` | Target object acted upon | Never log raw data contents |
| `action` | Read, export, policy_update... | Follow consistent conventions |
| `outcome` | Allowed, denied, error... | Do not equate API success with authorization success |
| `reason_code` | Policy or condition | Avoid exposing unnecessary details |
| `request_id / trace_id` | Cross-service correlation | Traces may be sampled |
| `job_id` | Link async workflows | Not standalone proof of permission |
| `source_context` | Needed IP/region/client metadata | Requires privacy policy and data minimization |
| `schema_version` | Manage parser changes | Needs migration/tests |

Not every event requires every field. **Cloud management events and business events have different semantics**. Fields must match risks, privacy, and source generation capabilities.

### 8.2. Safe JSON Audit Event Example

```json
{
  "schema_version": "1.0",
  "event_id": "evt-test-0007",
  "event_type": "document.authorization",
  "event_time": "2026-01-01T12:00:00Z",
  "environment": "staging",
  "service": "document-api",
  "service_version": "rc-example",
  "actor": {
    "type": "user",
    "ref": "user-test-b"
  },
  "tenant_ref": "tenant-test-b",
  "resource": {
    "type": "document",
    "ref": "doc-test-a"
  },
  "action": "download",
  "outcome": "denied",
  "reason_code": "cross_tenant_access",
  "request_id": "req-test-42",
  "trace_id": "trace-test-42"
}
```

**This is simulated data.** The record shows an authorization decision without containing bearer tokens, session cookies, object contents, or customer documents. In a real system, pairing actor ID and tenant ID may itself require protection; apply corresponding access controls and retention.

### 8.3. Common Event Schema Mistakes

- Logging `success=true` without clarifying success of the **HTTP handler**, **authorization**, or **job**.
- Missing actor field, preventing accountability attribution.
- Using local timestamps without timezone or a reliable time source.
- Logging full URLs containing tokens/query secrets.
- Logging stack traces containing credentials or personal data.
- Silently changing schemas, causing SIEM parsers to drop events.
- Reusing the same `request_id` across unrelated requests.
- Trusting client-supplied actor/tenant data without binding to the authenticated principal.

### 8.4. Events Are Not the Sole Source of Truth

An event may be emitted before a transaction commits and subsequently fail. For actions needing precise auditing, design **event emission timing** and clear semantics: `attempted`, `authorized`, `committed`, `failed`. When audit events must align with transaction state, consider transactional outbox or equivalent patterns, while handling duplication and delivery failures. Never promise "exactly once" if the system provides only at-least-once delivery.

## 9. Java: Logging Security Decisions and Request Correlation

Example Java API using SLF4J to log when a document download request is denied. The goal is illustrating how to preserve **structured context without logging tokens**. This snippet does not implement a full authorization service or JSON encoder configuration.

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.slf4j.MDC;

public final class DocumentAccessAudit {
    private static final Logger LOG =
        LoggerFactory.getLogger(DocumentAccessAudit.class);

    public static void recordDownloadDecision(
            String requestId,
            String authenticatedActorRef,
            String trustedTenantRef,
            String documentRef,
            boolean allowed) {

        try {
            MDC.put("request_id", requestId);
            MDC.put("actor_ref", authenticatedActorRef);
            MDC.put("tenant_ref", trustedTenantRef);

            LOG.info(
                "security_event={} action={} resource_type={} " +
                "resource_ref={} outcome={}",
                "document.authorization",
                "download",
                "document",
                documentRef,
                allowed ? "allowed" : "denied"
            );
        } finally {
            MDC.remove("request_id");
            MDC.remove("actor_ref");
            MDC.remove("tenant_ref");
        }
    }
}
```

**Technical notes:**
- `authenticatedActorRef` and `trustedTenantRef` must originate from a trusted post-authentication context, not arbitrary client headers.
- Depending on the logging backend, MDC can be emitted as JSON fields if an appropriate encoder is configured; the code above **does not automatically format output as JSON**.
- MDC is typically thread-bound; for asynchronous/reactive execution, design explicit propagation or context logging rather than assuming context crosses threads.
- In systems with nested MDC scopes, `remove` on a key can wipe prior context; design save/restore or scope helpers when needed.
- Never log documents, passwords, private keys, bearer tokens, session IDs, or sensitive request bodies.
- Logging a security decision does not replace **enforcing** authorization; it only records the control's outcome.

### 9.1. Trace IDs and Span IDs Are Not Security Principals

A correlation ID links APIs, queues, and workers, yet **does not prove who holds permissions**. Audit events should carry trusted identities confirmed at each trust boundary; when passing jobs through queues, protect source attributes and verify appropriate authorization before execution.

### 9.2. Logging High-Reliability Events

If an audit event is mandatory for a sensitive operation, design failure behavior when logging fails: deny the action, persist to a durable outbox, or degrade in a controlled way depending on threat/risk and availability needs. **No single fail-open/fail-closed policy fits every log type.** A failing debug log should not always halt the app; a sensitive administrative action should not silently lack an audit trail when required.

## 10. Reliable Log Collection and Transport

### 10.1. Producer, Collector, Buffer, Sink

- **Producer:** cloud API/service, agent, app, or workload generating events.
- **Collector:** agent, service connector, subscription, or log forwarder.
- **Buffer / stream:** retains data during downstream slowdowns or outages.
- **Processor:** parses schemas, validates fields, filters, and redacts.
- **Destination:** search/SIEM, object store/archive, detection engine.
- **Monitoring:** tracks health, latency, dropped events, and config changes.

At each step, identify failure modes, owners, retries/timeouts, quotas, permissions, and delivery guarantees.

### 10.2. At-Most-Once, At-Least-Once, and Duplicate Events

A pipeline can drop events during network errors or duplicate them on retries. Never assume every log pipeline provides **exactly-once semantics**.

With at-least-once delivery, use event IDs/sequences or appropriate deduplication; SIEM detections should not count repeated copies of one record as multiple new actions if the semantics represent one event. If log-loss gaps occur, detect and handle them rather than silently ignoring them.

### 10.3. Backpressure and Quotas

When search/SIEM systems fall behind:
- Buffers have finite capacity and retention;
- Alerts fire when queue age/lag or dropped events cross thresholds;
- Runbooks exist for log-receiving outages;
- Critical audit/security events are prioritized per policy;
- A noisy log type must not crowd out entire security event streams;
- Status of dropped or parse-failed events is recorded.

Balance **application availability**, **audit assurance**, and **cost** by risk. Explicitly document which logs cannot be lost without a risk decision.

### 10.4. Testing Whether Events Reach Destinations

An **approved and clearly identifiable** test event should be generated at the source, then verified through ingestion/search/archive. Checking only that a collector job is running does not prove the source emits events or the sink receives them properly.

## 11. Protecting Log Integrity and Access Permissions

Security logs are an attacker target: intruders may try to **erase trails**, alter contents, block event delivery, or harvest tokens/data from reports.

### 11.1. Control Principles

1. **Least privilege:** application producers hold only needed write permissions, unable to alter/delete archives.
2. **Separation of duties:** workload administrators do not inherently hold permissions to delete related investigative logs.
3. **Centralization:** route critical sources to an appropriately secured account/project/tenant.
4. **Encryption:** protect data in transit and at rest; govern keys, access, and rotation.
5. **Integrity controls:** versioning/immutability/WORM or equivalent mechanisms where required.
6. **Access auditing:** log who viewed, modified permissions, exported, altered retention, or deleted logs.
7. **Retention enforcement:** enforce durations and legal holds aligned with obligations.
8. **Tamper detection:** detect disabled logging, altered sinks, deleted archives, or abnormally broad permissions.
9. **Recovery:** ability to restore and query logs when primary analytics systems fail.

### 11.2. Immutable Storage and Practical Conditions

Object storage with immutability/WORM, retention locks, or equivalents strengthens archive protection. However, you must properly configure **protection modes, admin accounts/permissions, key lifecycles, durations, storage regions, and post-expiry deletion**. Enabling versioning alone does not equal WORM protection against intentional deletion.

Never claim "logs are unmodifiable" if super-admins, key admins, or backup workflows still have a path to render data inaccessible. Assurance claims must state **the threat model and tamper/deletion resistance within scope**.

### 11.3. KMS and Decryption Rights

Encrypting logs protects confidentiality yet can render logs unusable if keys are deleted/revoked or SOC lacks decryption rights. Control key lifecycles, separation of duties, platform backups/retention, and test that investigators can access needed evidence when required.

### 11.4. Securing the Logging Platform

SIEMs, object storage archives, log forwarders, and service accounts are sensitive assets themselves. They require patching, IAM, network restrictions, auditing, backups, and security monitoring; never treat the logging platform as unconditionally trusted.

## 12. Data Privacy and Log Minimization

"Logging as much as possible" can cause **data leaks** and expand personal-data processing obligations. Security logging must comply with data classification, privacy requirements, and the principle of retaining only information needed for audit purposes.

### 12.1. Data Not to Log by Default

- Passwords, OTPs, recovery codes, private keys, secrets, API tokens, or session cookies.
- Authorization headers / bearer tokens.
- Full request/response bodies containing documents, health info, financial info, or customer records.
- Database connection strings containing credentials.
- Object storage contents or cross-tenant data just for "easier debugging."
- Presigned download links, reset tokens, or URLs containing query secrets.
- Personal identifiers unnecessary for investigative purposes.

Some events require identity for traceability, yet must **choose an appropriate identifier level**: opaque references, pseudonymization, masking, role-based access, and bounded retention. Hashing a field does not automatically strip its personal-data nature if it can be linked back to a user.

### 12.2. Where Should Redaction Happen?

Redaction can occur at the **source** before emission, in collectors, and prior to indexing/export. Prefer avoiding secret capture at the origin; redacting only at the SIEM after raw records traversed multiple hops is insufficient. Test parsers, exception logging, HTTP middleware, and error paths because they frequently log unintended request bodies/headers.

### 12.3. Multi-Tenant Log Isolation

A SaaS platform may share a log store yet must restrict access by environment, team, tenant, or processing purpose. Never allow customer A to query logs holding customer B's events/data through an observability portal. For platform-wide security operations, also regulate who can query multi-tenant data, for how long, and why.

### 12.4. Retention, Deletion, and Legal Hold

Retention depends on organizational policy, applicable laws/contractual duties, event characteristics, and investigative needs. **No single day count fits all logs.**

Distinguish:
- **Hot searchable retention:** data kept in the search system.
- **Archive retention:** long-term storage with different costs/access methods.
- **Backup retention:** backup copies governed by their own rules.
- **Legal hold:** extended preservation when specific obligations arise.
- **Deletion / disposal:** timely removal, including copies and temporary data where applicable.

Ensure deletion workflows do not silently destroy evidence for active incidents or retain data beyond legal/policy limits without justification.

## 13. Time, Event Ordering, and Cross-Service Correlation

### 13.1. Event Time Differs from Ingestion Time

A record typically carries at least two timestamps:
- `event_time`: when the producer recorded the action;
- `ingested_at`: when the pipeline received the event.

Latency is derived from the two timestamps, though affected by clock skew. Events may arrive out of order due to buffering, retries, or asynchronous processing. Never construct an investigation timeline solely from display order in a SIEM.

### 13.2. Clock Synchronization

VMs/nodes/containers and distributed components should use appropriate time sources. When reading across events, record UTC, timezones, precision levels, and potential clock skew; inspect provider timestamp semantics and collector transformations.

Never treat client-supplied timestamps as trustworthy as server timestamps. If an attacker controls a timestamp in a request body, it is merely a **claimed client time**, not server audit time.

### 13.3. Correlation Across API, Queue, and Worker

Example:
1. User B calls the API to create an export.
2. The API logs request ID and authorization decision.
3. The message queue receives a job with job ID and correlation context.
4. The worker logs actor/workload identity alongside job ID and status.
5. Object storage logs the cloud principal/service identity of the request.
6. Investigators stitch the chain via job ID, trace ID, resource reference, and time window.

IDs should be **generated and verified at trust boundaries**, avoiding trusting raw client-sent values to attribute actions to another user.

### 13.4. Sampling

Sampling may suit high-volume debug traces or request logs, yet must be distinguished from **audit-mandatory logs**. If a security requirement demands every administrative privilege change be logged, random sampling fails the requirement. Where sampling is acceptable for other goals, reports must disclose sampling rates, rules, and inference limits.

## 14. Detecting Incidents from Cloud Logging

Logs deliver value when turned into **detection, investigation, and response signals**, not merely archived for audits.

### 14.1. Example Detection Use Cases

| Use case | Signal | Additional correlation / triage needed | False positive risk |
|---|---|---|---|
| Abnormally broad IAM role change | Control-plane policy update | Actor, scope, change ticket, timestamp | Approved deployment |
| Audit logging disabled or altered | Log config change / missing heartbeat | Independent audit source, modifier rights | Approved maintenance |
| Storage public access changed | Resource config event | Effective policy snapshot, sensitive data | Public-by-design resources |
| Abnormal spike in secret access | Data-access audit | Service identity, workload, deploy schedule | Rotation or migration |
| Bulk API authorization denials | Application authz events | Principal/tenant/resource, network context | Testing or client bug |
| Abnormal export volume | Job + storage/object access | Requester, tenant, business justification | Legitimate batch export |
| Egress to unfamiliar destinations | Flow/proxy/DNS data | Asset owner, policy baseline, threat signals | Vendor IP change |
| Repeated privileged login failures | IdP/auth logs | MFA, location, device context | Mistyped password or test |
| Unauthorized SIEM queries | Logging platform access logs | Actor and accessed data scope | Legitimate audit review |

### 14.2. One Alert Does Not Replace Risk Assessment

Threshold rules firing on sudden request spikes can misfire during legitimate user activity. Conversely, a dangerous actor may make very few requests while accessing highly sensitive resources. Triage should combine sensitivity, identity, baseline behavior, business context, and other evidence sources.

### 14.3. Detecting Interrupted Logging Is Its Own Use Case

If a log pipeline stops or emits no events, the SIEM can go "silent" right when needed most. Use **heartbeats, canary events, or expected source activity** for verification. Do not automatically alert "logs lost" simply because a low-activity service emits nothing for a few minutes; expected conditions must reflect configuration and operational cadence.

### 14.4. Preserve Trails During Incident Response

When compromise is suspected, preserve audit sources, determine coverage start/end windows, and verify log permissions and trustworthiness. If an attacker held log-deletion rights in a source account, pull corroborating evidence from independent security accounts, identity providers, network telemetry, or backup snapshots. Never assume **no events = action did not occur**.

## 15. Testing Logging Controls with Purposeful Tests

An assurance program must prove logs actually capture **mandatory events**, retain required fields, reach destinations, are searchable, and do not leak data.

### 15.1. Illustrative Test Matrix

| Test ID | Action in authorized environment | Expected | Evidence |
|---|---|---|---|
| `LOG-01` | API test denies user B reading document A | `authorization denied` event with identity and request ID | API response + structured audit event |
| `LOG-02` | User A reads valid test object | Access event per requirement, no object body | Positive access + event |
| `LOG-03` | Test identity updates role via approved workflow | Cloud/IdP audit records actor and change | Change ID + audit record |
| `LOG-04` | Test principal calls data-access operation on test object | Data-access event reaches sink per scope | Provider event + archive search |
| `LOG-05` | Test worker creates and completes export job | API/worker/job events correlate | Request ID, job ID, output metadata |
| `LOG-06` | Emit canary log from mandatory source | Collector, SIEM, and archive receive exact event | End-to-end delivery timestamps |
| `LOG-07` | Simulate collector/destination failure in sandbox | Alert/backpressure/loss signal per policy | Alerts, queue metrics, recovery |
| `LOG-08` | Test identity lacking archive read permissions | Denied, with appropriate access audit | IAM test + audit |
| `LOG-09` | Modify logging config in authorized test environment | Change logged and/or drift alert fires | Config snapshot and detection |
| `LOG-10` | Send request containing test-only dummy token | Raw sensitive dummy string not logged in forbidden places | Redaction test |
| `LOG-11` | Trigger event in secondary account/region | Log routed to central store | Account/region log lookup |
| `LOG-12` | Test event on new app version | Schema/parser/detection still function | Versioned test result |

**Limitations:** tests must be authorized. Never disable live production logging merely to prove a detector works; use sandboxes, simulations, or appropriate safe checks.

### 15.2. Positive Controls and Negative Controls

- **Positive:** required events are generated and found at the appropriate destination.
- **Negative:** unauthorized users cannot read/modify/delete logs; dummy tokens do not appear in outputs; logs from out-of-scope environments are not routed into broadly readable locations.
- **Failure-path:** when pipelines fail, systems detect and report `INCOMPLETE` or `DEGRADED` status per policy.

A query returning zero records can mean the event never occurred, the pipeline dropped it, indexing lagged, query rights were missing, or the time window was wrong. Thus **negative tests for privacy/access** need corresponding positive controls to prevent false conclusions.

### 15.3. From Event to Archive / Search

```mermaid
flowchart TD
    A["Test event with ID and preconditions"] --> B["Producer / cloud service"]
    B --> C["Collector / sink"]
    C --> D["Buffer / processor"]
    D --> E["Search / SIEM"]
    D --> F["Protected archive"]
    E --> G{"Correct fields, scope, latency?"}
    F --> H{"Retained + protected?"}
    G -->|"No"| I["Finding + investigation"]
    H -->|"No"| I
    G -->|"Yes"| J["Linked evidence"]
    H -->|"Yes"| J
    I --> K["Fix / controlled retest"]
    K --> A
```

### 15.4. Statuses That Must Not Collapse Into PASS

- `NOT_RUN`: test not executed.
- `SOURCE_NOT_ENABLED`: event source not turned on.
- `EVENT_NOT_GENERATED`: no stimulus or faulty source.
- `EVENT_NOT_DELIVERED`: lost in pipeline.
- `NOT_SEARCHABLE`: data exists yet reviewers cannot retrieve it.
- `SCHEMA_INVALID`: parser fails or mandatory fields missing.
- `UNAUTHORIZED_ACCESS`: logging store violates permissions.
- `SENSITIVE_DATA_EXPOSED`: prohibited data recorded.
- `INCONCLUSIVE`: missing preconditions, versions, or information.
- `PASS`: all criteria executed and met within scope.
- `EXCEPTION_APPROVED`: time-bound exception exists, **not** a passing control.

If `LOG-04` shows no data-access events, never conclude "no data access occurred" when event-recording capability itself is unverified.

## 16. Multi-Tenant SaaS: End-to-End Case

### 16.1. Flows to Observe

Suppose the system includes:
- Public gateway for REST APIs;
- Document API reading/writing metadata;
- Database storing tenant/object ownership;
- Queue and export worker;
- Object storage holding documents and export files;
- Cloud IAM/workload identities;
- Identity provider for users;
- Centralized logging pipeline.

```mermaid
flowchart LR
    U["User A/B"] --> GW["API Gateway"]
    GW --> API["Document API"]
    API --> DB[("Document metadata")]
    API --> Q[("Export queue")]
    Q --> W["Export worker"]
    W --> OS[("Object storage")]
    API --> AL["Application audit"]
    W --> AL
    GW --> GL["Gateway access"]
    OS --> CL["Cloud data-access audit"]
    IAM["Cloud IAM control plane"] --> CL
    AL --> SIEM[("Security log platform")]
    GL --> SIEM
    CL --> SIEM
```

### 16.2. Two Identities That Must Not Be Equated

**User B** calls the API. The export worker's **workload identity** calls object storage. Storage audits may see only the worker identity, not B. To investigate, link:
- authenticated principal B at the API;
- tenant and object ownership;
- authorization decision;
- request/job ID;
- worker identity and executed action;
- storage operation and output ID.

Never log credentials or dump raw request bodies just for "easier linking." Use minimal references generated inside trusted systems.

### 16.3. A Hypothetical Incident

Post-deploy, the dashboard detects many `export_job.created` events for user B. The SOC needs to know whether B exported A's documents.

**Evidence-backed triage steps:**
1. Confirm which service, environment, and release emitted the events.
2. Check actor, tenant, job ID, and object IDs at permitted reference levels.
3. Check authorization outcomes at the API and worker.
4. Correlate job transitions with storage data-access logs.
5. Determine whether outputs were created and who can access them, without opening customer data outside authorization.
6. Check for missing events or latency during the window of interest.
7. If privilege abuse is indicated, follow incident response; preserve logs and assess blast radius.
8. Link findings to root cause, fixes, negative regression tests, and retest evidence.

**If the pipeline lost worker events**, never assume the worker did nothing. Conclusions must document the gap and use corroborating sources where available.

### 16.4. Security Conclusions Must Be Scoped

If test `LOG-01` passes on staging, a valid claim is "for this API build and test fixtures A/B, authorization-denied events are recorded and retrievable in the logging platform." That is insufficient to claim "every unauthorized access request across all production regions is logged."

## 17. IaC and Policy-as-Code for Logging

Cloud logging should be governed like other controls: with baselines, code review, traceable changes, effective readback, and drift detection.

### 17.1. Infrastructure Policy Requirements

- Which accounts/projects/subscriptions and regions must have audit logging.
- Which sensitive services need data-access logs and appropriate event selectors.
- Log destinations, retention, encryption, and least-privilege access settings.
- Permissions to alter/delete logging and approval workflows.
- Network/agent permissions allowing logs to ship.
- Alerts if sinks, audit sources, KMS permissions, or storage permissions change anomalously.
- Log source coverage checks when provisioning new resources.
- Which data is prohibited from logging, requires redaction, or needs special controls.

### 17.2. Policy Logic Example (Not Executable Configuration)

```yaml
# Governance model example, not specific cloud provider syntax.
cloud_logging_policy:
  id: "SEC-CLOUD-LOGGING"
  version: "1.0"
  required_scope:
    environments: ["production"]
    cloud_accounts: ["<approved-account-inventory>"]
    regions: ["<approved-region-inventory>"]
  controls:
    management_audit:
      enabled: true
      centralized: true
    data_access:
      selection_based_on_asset_classification: true
    application_security_events:
      required_event_types:
        - "document.authorization"
        - "export_job.authorization"
        - "security_policy.changed"
    pipeline_health:
      expected_canary: true
      alert_on_delivery_failure: true
    evidence_protection:
      encryption: true
      write_only_producer: true
      retention_policy_ref: "<policy-ref>"
      immutable_archive_where_required: true
  validation:
    require_effective_config_readback: true
    require_end_to_end_event_test: true
    missing_required_source: "BLOCK_OR_NEEDS_REVIEW"
    expired_exception: "BLOCK"
```

### 17.3. Source Configuration Is Not Effective Enforcement

A pull request containing Terraform resources for audit logging may be reviewed and merged yet remain unapplied, applied to the wrong region, or altered out-of-band. You must:
1. Read back **effective provider configurations**;
2. Reconcile accounts/resources actually in scope;
3. Generate an authorized test event;
4. Locate the event at the destination;
5. Verify permissions/retention and detection;
6. Save evidence with timestamp, config version, and owner.

Never transition a finding to `VERIFIED_FIXED` solely because a PR was merged.

### 17.4. Change Impact Analysis

Changes to IAM, account onboarding, service migrations, logging frameworks, queue schemas, or SIEM parsers can break evidence trails. Pipelines should run targeted logging regression tests and enforce mandatory tests on high-risk paths even when a PR does not directly touch logging files.

## 18. Continuous Monitoring and Detecting Logging Drift

### 18.1. Drift Examples

- Cloud organization adds a new account lacking audit export.
- Data-access event selector misses a newly created bucket.
- Diagnostic setting / resource log category gets disabled.
- Log sink destination changes or loses permissions.
- A collector DaemonSet fails to schedule on new nodes.
- Library update renames `actor_ref`, breaking SIEM detections.
- IAM grants archive-delete rights to an application role.
- Retention policy is shortened without approval.
- SIEM parser drops events due to a new schema.
- A new region lacks alerts/canaries.
- Query logs are purged early by retention during an active incident.

### 18.2. What Pipeline Monitoring Should Measure

| Metric / signal | Meaning | Limitations |
|---|---|---|
| **Expected source heartbeat** | Are mandatory sources still emitting events? | Requires understanding real traffic cadence |
| **Ingestion latency** | How delayed are incoming events? | Clock skew and batch delivery |
| **Delivery success / failure** | Are sinks/collectors receiving data? | Collector success does not guarantee searchability |
| **Dropped / rejected events** | Are records dropped due to quotas or parse errors? | Some sources lack complete drop counts |
| **Queue age / backlog** | Is the pipeline backing up? | May delay alerts without losing logs |
| **Active vs. expected sources** | Which sources disappeared? | Inventory must stay current |
| **Schema validation errors** | Do events lack mandatory fields? | May reflect valid release schema changes |
| **Access / retention change events** | Who altered permissions/deleted/changed retention? | Needs auditing independent of the modified source |
| **Alert execution health** | Are detections still running? | Having logs does not guarantee functioning alerts |
| **Canary end-to-end success** | Do sample events arrive and remain queryable? | Represents only the tested path and conditions |

Never conclude "no logs lost" solely from a steady ingest rate; one critical source may have vanished while noisy debug logs keep volumes high.

## 19. Release Gates and Logging Exceptions

A release or cloud infrastructure change can create audit blind spots. Gates should follow risk policy rather than merely counting existing events.

| Condition | Illustrative decision direction |
|---|---|
| Required sources, retention, and delivery verified in scope | `PASS` for corresponding logging controls |
| Mandatory source disabled or unverified | `BLOCK` or `NEEDS_REVIEW` |
| Test results missing due to agent/collector errors | `INCOMPLETE`, never PASS |
| Logging platform risks exposing tokens or sensitive data | Prioritize remediation and impact assessment |
| Time-bound exception approved with compensating controls | `CONDITIONAL_APPROVAL` if policy permits |
| Lost KMS/archive permissions render evidence unreadable | `BLOCK/NEEDS_REVIEW` per requirement |
| Dashboard fails to show events while archive is complete | Investigate index/query/permissions; do not assume investigative readiness |

### 19.1. Exceptions Require Conditions

For example, a vendor service cannot yet export data-access logs. If policy allows an exception, record:
- affected log sources and resources;
- risk/rationale and exploitation conditions;
- compensating controls such as application audits or network logs and their **limitations**;
- owner and approver;
- expiration date and reassessment triggers;
- vendor ticket/SLA and remediation plan;
- alternative alerts or controls;
- evidence still missing relative to the assurance claim.

**Risk acceptance does not turn unrecorded data into existing data.** Reports must remain transparent about investigation blind spots.

## 20. Claim – Argument – Evidence for Cloud Logging

An assurance case must specify **which security claims the log evidence supports and under what conditions**.

### 20.1. Scoped Claim

> **CLM-CLOUD-LOG-01:** For the cloud accounts, regions, workloads, and releases in assessment scope, mandatory log sources covering cloud configuration changes, identities, and sensitive data actions are configured, verified for generation/collection, and protected per logging policy; remaining gaps and residual risks are recorded.

This claim **does not assert** the system is vulnerability-free, that every event organization-wide was captured, or that detections will catch every attack.

### 20.2. Argument

1. Risks and security requirements map to required event types.
2. Account/project/resource inventory and event coverage match scope.
3. Logging configuration is governed via permissions, reviews, and appropriate IaC.
4. Effective provider settings and collector configs are read back.
5. Event generation tests run from real sources in authorized environments.
6. Events reach the right destinations, preserve fields, and are queryable.
7. Logs are protected against unauthorized edit/deletion/access and sensitive data is minimized.
8. Delivery, parser, archive, and detection health are monitored.
9. Missing sources, test failures, sampling, exclusions, and exceptions are documented.
10. Release/assurance decisions link to artifacts/configs, timestamps, and evidence.

### 20.3. Evidence Matrix

| Evidence ID | Artifact | Supports conclusion | Limitations |
|---|---|---|---|
| `EV-CLOG-01` | Risk/requirements and event coverage matrix | Why sources/events are needed | Inventory may miss assets |
| `EV-CLOG-02` | Logging IaC, policy version, reviews | Intended configuration approved | Does not prove deployment |
| `EV-CLOG-03` | Provider effective config snapshot | Configured sources/destinations | Point-in-time at read |
| `EV-CLOG-04` | Test event generation records | Source can emit events | May not represent all actions |
| `EV-CLOG-05` | Collector/SIEM/archive query results | Events arrive and are queryable | Does not prove zero global event loss |
| `EV-CLOG-06` | IAM, encryption, retention, and tamper checks | Logs protected per policy | Limits depend on key/admin threat model |
| `EV-CLOG-07` | Redaction/negative access tests | No forbidden data logged or unauthorized read in tests | Only tested fields/paths |
| `EV-CLOG-08` | Pipeline heartbeat/latency/drop metrics | Delivery monitoring exists | Blind spots may remain |
| `EV-CLOG-09` | Detector tests and incident runbooks | Logs support response in specific scenarios | Does not guarantee detecting all attacks |
| `EV-CLOG-10` | Findings, fixes, retests, and exceptions | Risk remediation loop exists | Must verify production scope |

### 20.4. Assurance Record Template

```yaml
cloud_logging_assurance:
  claim_id: "CLM-CLOUD-LOG-01"
  service: "document-platform"
  assessed_at: "<UTC-timestamp>"
  scope:
    environments: ["production"]
    accounts_or_projects: ["<approved-scope>"]
    regions: ["<approved-regions>"]
    workloads: ["document-api", "export-worker"]
    exclusions: ["<unassessed-scope-and-reason>"]
  requirements:
    - "SR-LOG-01"
    - "SR-LOG-02"
    - "SR-LOG-03"
    - "SR-LOG-04"
  source_inventory:
    manifest_ref: "<source-coverage-matrix>"
    required_sources:
      - "cloud-control-plane"
      - "sensitive-storage-data-access"
      - "application-authorization"
      - "identity"
      - "pipeline-health"
  configuration:
    policy_version: "<approved-version>"
    iac_ref: "<commit-or-plan>"
    effective_settings_ref: "<provider-snapshot>"
    sink_and_route_ref: "<destination-config>"
  end_to_end_tests:
    plan_ref: "<approved-test-plan>"
    runs:
      - test_id: "LOG-01"
        run_ref: "<redacted-test-run>"
        event_ref: "<event-id>"
        result: "<pass|fail|inconclusive>"
      - test_id: "LOG-06"
        run_ref: "<canary-run>"
        event_ref: "<canary-event>"
        result: "<pass|fail|inconclusive>"
    tested_artifact_or_config: "<release-or-config-id>"
  evidence_protection:
    iam_review_ref: "<least-privilege-review>"
    encryption_and_key_ref: "<approved-config>"
    retention_ref: "<retention-policy>"
    immutable_storage_ref: "<if-required>"
    redaction_test_ref: "<privacy-test>"
  pipeline_health:
    last_canary_ref: "<test-ref>"
    ingestion_latency_report: "<metric-ref>"
    loss_or_drop_report: "<metric-ref>"
    alert_test_ref: "<detector-test-ref>"
  findings:
    open: ["<finding-id>"]
    verified_fixed: ["<finding-id>"]
    exceptions: ["<approved-exception-id>"]
  assurance_decision:
    status: "<pass|block|needs-review|conditional>"
    reviewer: "<authorized-reviewer>"
    decided_at: "<UTC-timestamp>"
    residual_risks: ["<risk-or-coverage-gap>"]
    limitations: ["<assumptions-or-untested-paths>"]
```

The YAML template is an **academic example**; placeholders are not generated evidence. An evidence reference carries value only when pointing to a real artifact with proper access control, complete metadata, and tamper protection.

## 21. Traceability from Logging Requirement to Assurance Decision

```mermaid
flowchart LR
    R["Threat / risk"] --> SR["Security requirement"]
    SR --> INV["Asset + log source inventory"]
    INV --> CONF["Logging policy + config"]
    CONF --> RUN["Effective source / sink"]
    RUN --> TEST["End-to-end test"]
    TEST --> EV["Log / archive / access evidence"]
    EV --> FIND["Finding + triage / remediation"]
    FIND --> DEC["Scoped assurance decision"]
    DEC --> MON["Continuous coverage monitoring"]
    MON --> INV
```

During review, requirement `SR-LOG-02` may be supported by an API authorization-deny test, SIEM log readout, and retention configuration. Yet this does not prove document access via download links, queues, or other services is also logged. **Mapping requirements → event types → sources → test cases → evidence** must specify which critical paths are covered.

## 22. Accountable Roles

| Role | Responsibility | Evidence |
|---|---|---|
| **Cloud platform owner** | Account/project inventory, audit configs, sinks, and IAM | Provider configs, IaC, changes |
| **Application / service owner** | Business/security event semantics, trusted identities, and redaction | Schemas, application tests |
| **Identity owner** | Sign-in, credential, policy change event coverage | IdP/identity audit exports |
| **Network owner** | Flow/DNS/proxy logs and egress governance rules | Network source configs |
| **Security engineering / SOC** | Detection use cases, coverage, triage, and incident runbooks | Detector tests, alert outcomes |
| **Data / privacy owner** | Log classification, identifier levels, retention, and access policies | Privacy/retention assessments |
| **SRE / observability team** | Collectors, ingestion, queues, archive health, and availability | Metrics, SLOs/alerts |
| **Risk owner** | Assess residual risk and approve exceptions | Risk acceptances |
| **Assurance / audit reviewer** | Verify claim scope and evidence quality | Audit workpapers, review decisions |

Small organizations may combine roles, yet **permissions to alter logging + permissions to delete archives + permissions to approve exceptions** should follow appropriate separation of duties.

## 23. Metrics for Evaluating Cloud Logging Effectiveness

| Metric | Question | Avoid misinterpreting |
|---|---|---|
| **Required source coverage** | How many assets have mandatory log sources? | "Configured" does not mean events reach destinations |
| **End-to-end canary success** | Do sample events travel from source to SIEM/archive? | Canaries do not prove every event arrives |
| **Audit event field completeness** | Are actor, action, resource, outcome present in tests? | Complete fields do not prove accurate semantics |
| **Delivery latency P50/P95** | How delayed are logs? | Clock skew can distort numbers |
| **Dropped / rejected event rate** | Are events lost/dropped in the pipeline? | Some sources lack full drop statistics |
| **Schema / parser error rate** | Did a new release break correlation or detectors? | Must track event versions |
| **Retention / access compliance** | Are logs retained and accessed per policy? | Hot index and archive differ |
| **Logging config drift age** | How long have out-of-standard changes persisted? | Must determine start timestamp |
| **Detection test coverage** | Do key threat scenarios have alert tests? | Detector tests do not prove every attack is caught |
| **Time to triage alert** | Do alerts reach responders and get handled? | High alert volume does not guarantee utility |
| **Unresolved blind spots** | How many sources/regions cannot be verified? | Risk may be high despite low finding counts |
| **Expired logging exceptions** | Are expired exceptions still open? | Exceptions are not fixes |
| **Cost per useful signal** | Can noisy logs be cut without losing mandatory audits? | Never optimize costs by disabling critical events |

Never use "GB of logs/day" as the sole security KPI. A system emitting vast debug logs yet missing IAM audits or authorization-denied events still has severe blind spots.

### 23.1. Risk-Weighted Coverage Measurement

For example, 95% of assets having logging yet the missing 5% being critical databases and admin audit accounts may be unacceptable. Segment by **critical assets, threat scenarios, and sensitivity levels**, not merely an organization-wide average.

## 24. Common Anti-Patterns

| Mistake | Consequence | Improvement |
|---|---|---|
| Enabling only gateway logs and calling it full cloud audit | Blind to who altered IAM/storage policies | Separate control-plane and data/business logs |
| Assuming management logs cover all data access | Misses object-level or secret access | Check selectors/categories per service |
| Keeping logs only locally on pods/VMs | Lost when nodes replace or get compromised | Centralized collection and archiving |
| App has `logger.info` so assuming audit exists | Events may never reach collectors | End-to-end canaries |
| Using sampled traces instead of mandatory audit events | Misses actions requiring complete records | Dedicated audit stream when needed |
| Omitting role/tenant/resource from events | Hard to investigate unauthorized behavior | Trusted structured security schemas |
| Logging tokens or document bodies to debug | Exposes secrets/data inside log stores | Data minimization and redaction tests |
| Giving every developer archive deletion rights | Can cover tracks | Least privilege and separation of duties |
| Assuming encryption guarantees tamper protection | Encryption does not create immutability | Additional integrity/retention controls |
| Enabling object versioning and calling it WORM | Versions may still be deleted via permissions | Verify actual immutability policies |
| Log parser changes fields without testing | Detections go silent | Schema contracts + regression tests |
| SIEM has no alert when logs stop arriving | Prolonged blind spots | Heartbeats, delivery monitoring, and tests |
| No events arriving means "no attack" | Inferring from missing data | Separate missing/unknown from clean results |
| Long archive retention yet unable to decrypt | Useless as evidence | KMS/access recovery verification |
| Inspecting only one region/account | Misses secondary environments or new accounts | Scoped inventory and coverage |
| Omitting timezones/ingest latency | Faulty investigation timelines | UTC, event/ingestion times, and clock checks |
| Letting users view another tenant's logs | Indirect data exposure | Multi-tenant log access controls |
| Disabling noisy security logs to cut cost | Loses vital detection/audit trails | Classify, tier storage, tune with review |
| Closing findings right after fixing IaC | Runtime may not reflect changes | Effective readback and retest |
| Watching only green dashboards instead of each requirement | Lots of logs yet missing needed events | Requirement–source–test–evidence matrix |

## 25. Operational and Assessment Checklist

- [ ] Security objectives, threat scenarios, and testable logging requirements defined.
- [ ] Inventory of cloud accounts/projects/subscriptions, regions, clusters, and critical resources exists.
- [ ] Control-plane, data-access, identity, network, and application audit logs distinguished.
- [ ] Shared responsibility/owner assigned per source and pipeline.
- [ ] Event categories/selectors match resource types and risks.
- [ ] New resources/accounts onboarded into logging baseline via provisioning/admission.
- [ ] Log sources, sinks, processors, and destinations versioned and reviewed.
- [ ] Effective provider configurations read back, not just IaC files.
- [ ] End-to-end test events executed for mandatory sources.
- [ ] Evidence shows events reach the right destination, keep fields, and are searchable.
- [ ] Authorization/session/job/security decisions logged with trusted identities.
- [ ] Correlation across API, worker, storage, and cloud identities exists where needed.
- [ ] Passwords, tokens, private keys, or unnecessary customer data never logged.
- [ ] Redaction tests exist for request/error/logging middleware.
- [ ] Log destinations enforce encryption, key management, and least-privilege IAM.
- [ ] Log modify/delete permissions separated from producer rights when threat model requires.
- [ ] Retention, archive, legal hold, and deletion align with in-scope obligations.
- [ ] Where immutability is required, enforcement mechanisms verified beyond feature names.
- [ ] Auditing enabled for log access and logging config changes.
- [ ] Heartbeats/canaries and alerts configured for pipeline lag/dropped events.
- [ ] Parse/schema errors and retries/duplicate events handled.
- [ ] Detector/alert tests executed end-to-end to SOC per approved scenarios.
- [ ] Coverage map exists across environment/region/tenant/workload.
- [ ] Scan/test failures, missing sources, exclusions, and sampling documented.
- [ ] Absence of logs never interpreted as absence of attack.
- [ ] CI/CD gates distinguish PASS, BLOCK, INCOMPLETE, and time-bound exceptions.
- [ ] Findings tied to owners, remediation plans, retests, and per-release evidence.
- [ ] Assurance claims state exact scope and residual risks.

## 26. Scenario Questions and Solutions

### Scenario A: CloudTrail Exists Yet Object Access Is Missing

Operations sees audits for IAM role changes and concludes all object storage operations are logged. When asked who read a sensitive object, no event is found. Was the initial assumption well-founded?

**No.** Distinguish management from data-access events, check selectors and resource scope, timestamps, storage locations, and query rights. Never infer data auditing from management logs.

### Scenario B: App Logs Events Yet Collector Fails

Developers confirm `log.info` was invoked, yet the collector stopped shipping logs after an upgrade. Can the auditability requirement be marked met?

**No.** Evidence must verify the path from producer through collector to queryable/retained storage. Current status is incomplete/degraded; fix the pipeline and retest.

### Scenario C: Logs Contain Bearer Tokens

Middleware logs all HTTP headers for debugging and stores bearer tokens in the SIEM. Is this merely a log storage cost issue?

**No.** It creates credential leakage and unauthorized access risks. Stop logging that field, assess potential token exposure, revoke/rotate where appropriate, and handle stored data per security/privacy workflows.

### Scenario D: SOC Sees No Events and Reports Safe

A new cloud account is not yet connected to the central platform. The SIEM shows zero alerts from the account last week, and a report writes "no incidents." Is the conclusion valid?

**No.** The source is not collected, so there is no observational basis. Record the blind spot, add audit export, and verify with a test event.

### Scenario E: Storage Audit Shows Service Identity, Not User

Storage logs show the worker role reading a file; the app needs to identify which end user triggered it. Can every worker request be attributed to whichever user logged in most recently?

**No.** Substantiated correlation requires API/job/worker events, identities, and object references. Correlating solely by closest timestamp risks misattribution.

### Scenario F: Immutability Enabled Yet Admin Can Delete Keys

An archive is protected against object deletion, yet an admin holds permission to delete the decryption key. Can evidence be declared "unlosable"?

**No.** Examine the threat model, key lifecycle, admin rights, and recovery. Immutable storage does not keep logs readable if the key no longer exists.

### Scenario G: Test Sees 403 at API, No Audit Event

A security regression test confirms user B is denied reading document A. Yet the SIEM has no authorization-denied event. Can both authorization and logging requirements be marked passed?

**Only the authorization requirement is supported** by the test's denial behavior. The logging requirement fails or lacks sufficient evidence; investigate producer, schema, collector, and sink.

### Scenario H: Field Renamed in New Release

The app renames `principal_ref` to `actor_ref`, the SIEM parser still reads only the old name, and access-denied alerts disappear. Is this because the app has zero risk?

**No.** This is a schema/detection regression. Implement versioned schema contracts, parser tests, detector canaries, and roll forward per policy.

### Scenario I: Retaining All Logs for 10 Years

A team proposes keeping all request bodies and logs for 10 years "just in case of audits." Is this appropriate?

**Not automatically.** Assess purpose, data classification, cost, privacy/retention requirements, and applicable obligations. Auditability does not justify collecting secrets or unnecessary data.

### Scenario J: Query Shows No Events Proving Zero Network Traffic

A VPC flow logging source uses sampling/aggregation and its config is unverified. SOC finds no flows to anomalous destinations. Can this prove no connection existed?

**No.** Absence in logs is interpretable only within coverage, aggregation, retention, query, and event-loss limits. Network path checks and corroborating sources may be needed.

### Scenario K: Canary Reaches SIEM Yet Misses Archive

The collector delivers a canary event to the SIEM, while the archival sink lost write permissions. Search dashboards stay green. Can logging assurance PASS overall?

**No if archiving is a mandatory control.** Distinguish searchable from retained; restore permissions and verify the canary appears in both destinations per policy.

### Scenario L: Production Deploys Different Build from Staging

Security logs were tested on image A in staging; production runs image B with different log settings. Can staging test results declare production fully compliant?

**Not automatically.** Prove artifact/config equivalence with what was tested or run appropriate verification in the target environment within approved scope.

### Scenario M: Logging Disabled During Incident Investigation

SOC detects a config change halting audit delivery and wants to restore it immediately in production. What must be done to preserve evidence?

Invoke authorized incident/change procedures, record timestamps and current state, preserve independent audit sources, assess impact, and restore in a controlled manner. Never alter trails arbitrarily without an audit trail.

### Scenario N: High Data-Access Log Costs

A service handles huge object request volumes; enabling all data-access logs is very expensive. Should all of them be disabled?

**Not solely due to cost.** Classify sensitive resources, requirements, event selection, retention tiers, logging scope, and compensating controls; adjust with review/risk acceptance if policy permits. Never disable mandatory auditing without a formal decision.

## 27. Conclusion

**Cloud logging** is a security control serving **traceability, detection, investigation, and evidence generation** in the cloud. A trustworthy program manages **cloud audit, data-access, identity, network, and application events** together against security requirements, never collapsing these sources into a single "logging enabled" icon.

To achieve **cloud assurance**, an organization must prove not only configuration presence, but that **events are actually generated, collected, retain exact fields, are searchable, protected from unauthorized modification/deletion/access, and usable in detection/investigation scenarios**. Manage privacy, retention, encryption, IAM, schema changes, pipeline failures, and drift as services, resources, or regions evolve.

In **SECURITY_SECURITY_ASSURANCE**, Cloud logging bridges **security requirements, controls, testing, audits, findings, remediation, and assurance decisions**. A valid conclusion openly states asset/region/time scope, which sources were verified, what data is missing, and remaining residual risk.

**Cloud logging builds justified trust only when an organization can prove that required security events are not merely written out, but arrive at the right destination, remain protected, and serve as evidence precisely when needed.**
