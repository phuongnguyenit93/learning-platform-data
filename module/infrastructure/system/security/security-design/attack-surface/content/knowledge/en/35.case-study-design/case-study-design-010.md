# Designing Monitoring

In module **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE**, this lesson belongs to the **Case Study Design** chapter. It guides how to design monitoring to detect changes and anomalous behavior across the attack surface of applications, APIs, cloud, identities, networks, and the supply chain. A solid design links critical assets to observable signals, detection rules, accountable owners, and response actions, while identifying telemetry gaps to avoid confusing "no alerts" with "no risk."

## 1. What Is Attack-Surface Monitoring?

**Attack-surface monitoring** is the activity of collecting, analyzing, and alerting on exposure state, configuration changes, connection flows, and behaviors related to system entry points. Monitoring helps detect when new assets appear, endpoints widen access permissions, credentials are used abnormally, or a security control stops working.

Monitoring is not limited to tracking uptime or CPU. It must also observe:

- **Asset exposure:** domains, IPs, listeners, API routes, storage, cloud resources, and public services.
- **Identity:** logins, privilege grants, role changes, tokens, service accounts, and trust relationships.
- **Network and traffic:** ingress, egress, east-west connections, DNS, firewall decisions, and data transfers.
- **Application and API:** request patterns, authentication failures, authorization denials, errors, abuse, and schema changes.
- **Data access:** reads, exports, downloads, permission changes, and anomalous behavior on data stores.
- **Configuration and lifecycle:** drift, resource creation/deletion, policy changes, certificates, and decommissions.
- **Supply chain:** repositories, build runners, artifacts, dependencies, signing, and deployment events.
- **Security control health:** agents, audit sources, log forwarding, alert pipelines, and policy enforcement.

## 2. Starting from Objectives and Risks

Do not create alerts simply because a log field exists. First define detection objectives and risks to reduce:

1. Which assets or attack paths must be protected?
2. Which events indicate exposure or privileges have changed?
3. Which behaviors could signal scanning, exploitation, lateral movement, or exfiltration?
4. Which controls could be disabled or bypassed?
5. Who must receive alerts and what actions must be taken?
6. Which signals suffice to distinguish normal operations from events worth investigating?

Example objectives: detect a security group opening a management port to the Internet; detect a service account granted wildcard permissions; detect an API experiencing an abnormal spike in authorization denials; detect a new workload accessing a database outside baseline; detect audit logs from a critical cloud account stopping transmission.

Each objective should tie to assets, threat scenarios, priority, data sources, and detection criteria. This helps review whether monitoring truly covers risks rather than merely collecting generic logs.

## 3. Defining Assets and Monitoring Scope

Assets must be monitored according to criticality and exposure. A minimal inventory should include:

| Asset Group | Attributes to Monitor |
|---|---|
| Public endpoint | Hostname, IP, port, route, certificate, DNS, and access sources |
| API/application | Service, version, route, auth mode, errors, rate, and owner |
| Cloud resource | Account/project, region, resource ID, public access, and policies |
| Identity | Principal, role, group, scope, credentials, federation, and sessions |
| Network | Security groups, firewalls, routes, ingress/egress, and flows |
| Data store | Databases, buckets, keys, access policies, exports, and backups |
| Workload | VMs, containers, pods, serverless functions, service identities, and images |
| Supply chain | Repositories, branches, runners, registries, artifacts, and deploy pipelines |
| Security control | Agents, audit logs, policy engines, alert routes, and telemetry heartbeats |

Every asset needs an owner, environment, criticality, data classification, lifecycle, and dependencies. If the inventory lacks owners or stable identifiers, alerts are hard to route and resolve accurately.

Distinguish production, staging, development, and sandbox. Do not apply identical thresholds across all environments when traffic levels, exposure, and consequences differ. Shared or vendor-operated assets must be flagged to clarify visibility permissions and data limits.

## 4. Building a Monitoring Coverage Matrix

A coverage matrix links risks to signals and actions. Example:

| Risk / Use Case | Telemetry Source | Detection Signal | Initial Action |
|---|---|---|---|
| New public exposure | Cloud audit, resource inventory, DNS | New public IP, listener, or storage policy | Verify change record and owner; restrict exposure if unauthorized |
| Abnormal IAM privilege increase | IAM audit, identity provider | New role, wildcard action, trust policy change | Inspect actor, approval, and permission scope |
| API abuse | API gateway, WAF, application logs | Request bursts, auth failures, route probing | Rate limit, verify source, and protect accounts |
| Cross-tenant access | Application audit, authorization logs | Anomalous denial/allow patterns, out-of-tenant object access | Investigate principal, resource, and query scope |
| Data exfiltration | Storage audit, flow logs, DLP | Large exports, unusual downloads, new egress | Constrain flow, preserve logs, and assess data |
| Lateral movement | Network flows, EDR, workload identity | New east-west connections or unusual admin protocols | Isolate workload and check credentials |
| Config drift | IaC state, cloud config, audit events | Observed state differs from desired state | Verify change and restore per procedure |
| Audit source signal loss | Agent heartbeats, log pipeline metrics | Missing events or heartbeats past threshold | Inspect pipeline and handle as coverage gap |

The matrix should also add owner, severity, target detection latency, retention, and test cases. A use case lacking a data source or assignee cannot yet be considered complete monitoring.

## 5. Designing Telemetry Architecture

A common architecture consists of these layers:

1. **Sources:** cloud audit, API gateway, WAF, applications, identity providers, firewalls, DNS, hosts/EDR, databases, storage, CI/CD, and control plane.
2. **Collectors/forwarders:** agents, API integrations, event subscriptions, syslog, OpenTelemetry collectors, or cloud-native exports.
3. **Transport and buffering:** message buses, queues, or forwarders with retry and backpressure.
4. **Normalization and enrichment:** standardizing timestamps, asset IDs, principals, environments, regions, request IDs, and threat context.
5. **Storage and analytics:** log stores, SIEM, data lakes, detection engines, and dashboards.
6. **Alert and response:** routing, on-call, ticketing, SOAR/playbooks, and incident management.

```mermaid
flowchart LR
    subgraph SRC[Telemetry sources]
        C[Cloud audit]
        I[Identity]
        N[Network / DNS]
        A[API / Application]
        W[Workload / EDR]
        P[CI/CD and supply chain]
    end
    SRC --> F[Collectors and forwarders]
    F --> Q[Buffer / transport]
    Q --> X[Normalize and enrich]
    X --> S[Log store / SIEM]
    S --> D[Detection rules and dashboards]
    D --> R[Alert routing / incident response]
```

Layers require authentication between collectors and backends, encryption in transit, least-privilege access, and auditing on log query or deletion operations. Telemetry data can contain hostnames, IPs, account IDs, and user details; classify and protect it accordingly.

## 6. Normalizing and Correlating Events

Log sources often use different field names, timestamp formats, and identifiers. Normalization enables correlating events across layers.

Useful fields can include:

- `event_time` and `ingest_time` to distinguish occurrence time from receipt time.
- `event_id`, `source`, `event_type`, and `action`.
- `asset_id`, `service`, `environment`, `account`, `region`, and `resource_id`.
- `principal_id`, `role`, `session_id`, and `authentication_result`.
- `src_ip`, `dst_ip`, `src_port`, `dst_port`, `protocol`, and `hostname`.
- `request_id`, `trace_id`, `tenant_id`, and `route` where applicable.
- `policy_decision`, `severity`, `change_id`, and `owner`.

Synchronize time across systems and retain both event time and ingest time to detect delayed or dropped events. Never use IP addresses as the sole identifier for assets because IPs can change, be shared, or be reassigned. Combine resource IDs, identities, and the inventory for enrichment.

Never log access tokens, passwords, private keys, session cookies, or full sensitive payloads. If correlation is needed, use safe IDs or fingerprints and restrict access to raw data.

## 7. Designing Detection Use Cases

A detection use case should describe:

1. **Threat scenario:** what behavior or change must be detected.
2. **Scope:** applicable assets, environments, principals, and groups.
3. **Data source:** required logs/events and data quality conditions.
4. **Logic:** conditions, thresholds, time windows, baselines, or correlations.
5. **Severity:** priority level and rationale.
6. **Triage context:** information to display to the analyst.
7. **Response:** safe initial actions and accountable owner.
8. **Test:** how to simulate events and verify alerts.
9. **Limitations:** false positives, false negatives, and telemetry gaps.

Example descriptive detection logic:

```text
Use case: New public management listener
Scope: production cloud accounts
Signal:
  - security_group_rule_created OR firewall_policy_changed
Condition:
  - destination_port in management_ports
  - source_range includes unrestricted_internet
Enrichment:
  - asset_owner, service_criticality, change_record
Severity:
  - high unless approved exception is current
Response:
  - notify cloud-security-oncall
  - verify actor and approval
  - restrict rule if unauthorized under incident playbook
```

Logic must account for inherited policies, IPv6, host-level rules, load balancers, and valid changes. Relying solely on a rule-creation event can cause false positives if a rule is created and immediately deleted; re-read effective state or correlate event sequences.

## 8. Tracking Attack Surface Changes

Change events commonly requiring monitoring:

- New domains, DNS records, certificates, public IPs, listeners, or routes.
- Changes to security groups, firewalls, network ACLs, ingress, egress, and peering.
- Public access enabled on buckets, databases, dashboards, or the control plane.
- Added API routes, debug endpoints, webhooks, or integrations.
- Modified IAM roles, trust relationships, OAuth apps, service accounts, or permissions.
- Created, deleted, or modified workloads, images, serverless triggers, and deployments.
- Agents, audit sources, logging, encryption, or backups disabled.
- New resources lacking an owner or absent from the inventory.

Compare events against desired state, change records, and owners. An approved change must still be recorded; unauthorized changes require escalation. Do not automatically treat every after-hours change as malicious, nor automatically accept a change merely because the actor holds administrative privileges.

## 9. Detecting Anomalous Behavior and Attack Paths

Monitoring can combine multiple signals to spot behavioral sequences:

- Endpoint or route probing followed by rising authentication failures.
- Successful login from an unusual principal or source followed by a privilege change.
- New workload connecting to a database, metadata endpoint, or control plane.
- Service account reading data above baseline then opening egress to a new destination.
- CI runner pulling unusual dependencies, producing new artifacts, and deploying to production.
- Firewall or audit policy change preceding data access activity.

When correlating, preserve links among principals, assets, request IDs, sessions, traces, and change IDs. A single event may look normal; a timeline and asset relationship sequence can reveal an emerging attack path.

Do not rely solely on anomaly scores. Combine policy-based rules, time-bound allowlists, behavioral baselines, and analyst investigation. For systems with seasonal or business-cycle traffic variations, baselines must be tuned contextually.

## 10. Designing Actionable Alerts

A good alert tells recipients what to do. Alert contents should include:

- Use case name, severity, and trigger reason.
- Timestamp, asset, environment, account/tenant, and owner.
- Involved principal, source, destination, route, or resource.
- Raw event, correlation chain, and link to evidence.
- Related change record or exception if found.
- Potential impact and first triage step.
- Accountable assignee/on-call and response SLA.

Avoid alerts saying only "suspicious activity detected" without asset or context. Group repeated events by incident key when appropriate, yet never aggregate so aggressively that distinct assets or principals are obscured.

Define severity based on exposure, criticality, action, data, and exploitation evidence. Levels like critical/high/medium/low can be used, provided each has concrete criteria, response SLAs, and escalation rules.

## 11. Measuring Monitoring Quality

Do not measure alert volume alone. Useful metrics:

- **Coverage:** percentage of critical assets with appropriate telemetry and use cases.
- **Detection latency:** time from event occurrence to detection.
- **Ingestion latency:** time from event time to ingest time.
- **MTTA:** mean time from alert to human acknowledgment.
- **MTTR/containment time:** time from detection to containment or recovery.
- **False positive rate:** percentage of alerts requiring no action after triage.
- **False negatives:** simulated or known events missed by detection.
- **Telemetry health:** percentage of active sources, heartbeats, and log pipeline successes.
- **Alert actionability:** percentage of alerts with clear owners, context, and responses.
- **Exception age:** age and count of overdue exceptions or allowlists.

Break down metrics by asset criticality, environment, and use case. A high overall coverage rate can mask missing telemetry on a critical identity provider or control plane.

## 12. Managing False Positives and Telemetry Gaps

False positives commonly arise when:

- Resources are created by valid deployments before change records sync.
- IPs or hostnames shift due to autoscaling or CDNs.
- Scheduled activities generate traffic differing from baseline.
- An event is delivered in duplicate or arrives late.
- Rules ignore inherited policies or time-bound exceptions.

Reduce false positives by enriching assets/owners, normalizing events, confirming effective state, correlating change records, and tuning time windows. Never create indefinite suppressions for an alert simply because it fires frequently.

Telemetry gaps are themselves findings. If audit logs are turned off, agents lose heartbeats, or collectors stop receiving events, monitoring must generate a dedicated alert. Never interpret the absence of logs as proof of no activity.

## 13. Protecting Telemetry and Privacy

Logs can expose topology, accounts, hostnames, IPs, user behavior, and personal data. You must:

- Encrypt logs in transit and at rest.
- Enforce role- and purpose-based query permissions.
- Audit reads, exports, deletions, and retention changes.
- Minimize collected data and mask secrets/sensitive payloads.
- Set retention per legal, contractual, and investigative requirements.
- Protect integrity against unauthorized tampering/deletion and maintain proper backups.
- Separate workload administration privileges from audit evidence deletion privileges.
- Check storage regions and cross-border telemetry transfers where applicable.

Do not collect full payloads merely to ease searchability when metadata suffices for detection. When payloads are required for investigation, restrict sources, duration, access rights, and storage methods.

## 14. Operational Workflow and Incident Response Integration

Monitoring has value only when alerts trigger action. Operational procedures should specify:

1. Who receives alerts and within what SLA they must acknowledge?
2. Which assets, principals, changes, evidence, and attack paths must the analyst check?
3. When should the incident commander, service owner, or cloud/security on-call be paged?
4. Who holds containment authority: disable routes, revoke credentials, restrict networks, or isolate workloads?
5. Which evidence must be preserved before making changes?
6. When does a finding transition into vulnerability management or the change lifecycle?
7. What are the recovery and incident closure criteria?

Playbooks should prescribe safe actions per alert type. For example, public storage exposure may require verifying effective policy, restricting public access, preserving audit logs, and assessing accessed data. An IAM privilege change alert may require checking actor, approval, sessions, and new permissions.

## 15. Case Study Example: Monitoring for a Multi-Tenant SaaS Platform

A SaaS platform has a public API gateway, identity provider, profile service, shared database, object storage, and CI/CD pipeline. Core risks are public exposure, cross-tenant access, credential compromise, data exfiltration, and unauthorized production changes.

Use case design:

| Use Case | Sources | Core Logic | Assignee |
|---|---|---|---|
| Public endpoint changed | Cloud audit, DNS, gateway inventory | New host/port/public policy lacking a change record | Cloud security on-call |
| Cross-tenant access anomaly | Application authorization logs | Principal accesses out-of-tenant objects or anomalous denial/allow pattern | Application security |
| Privilege escalation | Identity audit | Role/scope expansion or trust policy modification | IAM on-call |
| Unusual data export | Storage audit, application logs, egress flows | Volume or destination deviates from baseline | Data security / incident response |
| Build-to-production anomaly | SCM, CI/CD, registry, deployment audit | Runner or artifact lacking valid provenance | Platform security |
| Telemetry interruption | Agent heartbeats, collector metrics | Critical source stops sending logs past threshold | Monitoring operations |

Example detection record:

```yaml
use_case_id: AS-DET-007
name: unexpected-public-storage-access
scope:
  environments: [production]
  asset_class: object-storage
sources:
  - cloud-audit-log
  - storage-access-log
signal:
  - public_access_policy_changed
  - anonymous_object_read
correlation:
  - asset_owner
  - change_record
  - data_classification
severity: high
owner: cloud-security-oncall
response:
  - verify_effective_policy
  - preserve_access_evidence
  - restrict_unauthorized_public_access
  - assess_data_exposure
```

This is a design example. Thresholds, event names, and responses must match the actual platform, approved permissions, and organizational playbooks.

## 16. Testing Monitoring Before Production Rollout

Test both detection logic and the entire alert pipeline:

1. Trigger a public exposure change in a test environment; confirm the event is collected and the alert reaches the right owner.
2. Add out-of-baseline IAM permissions; confirm detection identifies the principal, resource, and modified permissions.
3. Generate anomalous API requests with a test account; confirm the rule fires without logging tokens or sensitive payloads.
4. Simulate a workload connecting to an out-of-baseline east-west target; verify network telemetry and alerts.
5. Disable an audit source or collector in the lab; confirm the telemetry-health alert triggers.
6. Inject duplicate, delayed, or incomplete events; verify pipeline handling and data-quality flagging.
7. Perform a valid change with a change record; confirm the alert carries context or classifies properly.
8. Test escalation, on-call acknowledgment, and ticket creation.
9. Run tabletop exercises for public exposure, credential compromise, and data exfiltration.
10. Retest after rule tuning to measure false positives and detection latency.

For each test, record use case version, event source, timestamp, expected result, actual result, and limitations. Never perform production-impacting activities without dedicated scope and approval.

## 17. Monitoring Design Checklist

- [ ] Detection objectives tie to assets, threat scenarios, and risk owners.
- [ ] Inventory includes owners, criticality, environments, and lifecycle.
- [ ] Coverage matrix links use cases, telemetry, logic, severity, and responses.
- [ ] Log sources span cloud, identity, network, API, workloads, data, and supply chain.
- [ ] Timestamps, asset IDs, principals, and correlation fields are normalized.
- [ ] Detection logic specifies scope, conditions, thresholds, enrichment, and limitations.
- [ ] Alerts include owners, triage context, severity, and escalation.
- [ ] Loss of telemetry or agents is detected separately.
- [ ] Logs are protected for confidentiality, integrity, access, and retention.
- [ ] Playbooks integrate containment, evidence preservation, and incident response.
- [ ] Coverage, latency, false positives, and alert actionability are measured.
- [ ] Detections are tested, reviewed, and updated when the attack surface changes.

## Conclusion

Monitoring design must start from assets and threat scenarios, then connect each risk to telemetry, detection logic, owners, and response actions. Coverage must encompass exposure, identity, networks, APIs, data, cloud, supply chain, and the health of the monitoring system itself. End-to-end testing, log protection, and tracking telemetry gaps ensure alerts remain actionable and support attack-surface reduction throughout the system lifecycle.
