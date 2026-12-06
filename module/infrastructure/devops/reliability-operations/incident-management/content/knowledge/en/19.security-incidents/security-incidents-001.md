# Identifying Security Incident Signals During Operations

> **Chapter:** Security Incidents  
> **Module:** `DEVOPS_INCIDENT_MANAGEMENT`  
> **Focus:** Recognize signals that may indicate intrusion, identity abuse, unauthorized changes, data leakage, and sabotage during operations; **verify and escalate safely** without losing evidence or prematurely asserting a root cause. This lesson connects detection with impact severity classification, Incident Command, mitigation, recovery, communications, blameless postmortems, runbooks, and drills.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish between **security vulnerabilities**, **security events**, **suspicious signals**, **indicators of compromise**, **suspected incidents**, and **confirmed incidents**.
2. Recognize signals from authentication, authorization, secrets, audit logs, applications, cloud/IAM, Kubernetes, CI/CD, databases, object storage, endpoints, and network traffic.
3. Correlate multiple related signals by identity, resource, time, scope, and business activity; know how to reduce false positives without missing high-consequence risks.
4. Build defensive monitoring with structured logging, behavior-based alerting, integrity checks, and independent evidence sources.
5. Triage urgency, know **when to page security incident response**, privacy/legal, and system owners; separate investigation work from Incident Command coordination.
6. Record detection timestamps, evidence, confidence levels, and chain of custody; avoid altering the scene unintentionally.
7. Choose **safe containment/mitigation** approaches that balance business continuity, user protection, and evidence preservation requirements.
8. Verify recovery not only with HTTP 200, but by confirming **access controls are correct**, secrets have been handled, risk scope has been reviewed, and data and logging are trustworthy.
9. Practice on a scenario involving a suspected abused CI account and draft a blameless response runbook.

## 2. How Do Security Incidents Differ from Reliability Incidents?

An outage usually surfaces through error rates, latency, saturation, or the number of users unable to complete a task. **A security incident can occur while all user-facing SLIs remain green.**

Examples:

- A legitimate service identity is used outside its intended purpose, reads sensitive data, and returns HTTP 200.
- Cloud administrative permissions are granted outside the change process; infrastructure continues operating normally.
- An API returns valid data that **does not belong to the caller's authorized scope**.
- A CI/CD pipeline modifies deployment configuration or secrets without approval while the service still meets its SLO.
- Monitoring/audit logs are disabled; users do not see errors yet, but the ability to detect misconduct is lost.

Security assessments typically examine the three **CIA** properties:

| Property | Question | Impact Example |
| --- | --- | --- |
| **Confidentiality** | Was information viewed, copied, or disclosed to someone without authorization? | Unauthorized reading/exporting of customer data |
| **Integrity** | Were data, access permissions, or software modified without authorization? | Modifying account balances, changing IAM policies, releasing tampered artifacts |
| **Availability** | Was a service or data prevented from being used without authorization? | Data destruction, ransomware, denial of service |

One incident can affect all three. **Do not treat security and reliability as two unrelated tracks:** an abused account can cause both data loss and an outage; in such cases, the Incident Commander must coordinate both service recovery and security response.

### 2.1. Three Principles of Action

1. **Suspicion is not conclusion.** Unusual behavior may be maintenance, approved testing, or a telemetry bug; maintain hypotheses until verified.
2. **High risk does not wait for red SLOs.** Signals of unauthorized data access, administrative privilege changes, or exposed secrets may require immediate escalation.
3. **Protect people and evidence.** Mitigate safely, restrict access to evidence, and document decisions; do not "clean up" the scene just to turn dashboards green again.

## 3. From Event to Incident: Classifying Confirmation Levels

| Concept | Meaning | Example | Appropriate Action |
| --- | --- | --- | --- |
| **Vulnerability/weakness** | A condition that could be exploited, not yet proven exploited | A vulnerable library or overly broad IAM permissions | Assess exposure, remediate, monitor |
| **Security event** | An observed security-related action or state | Failed login, IAM role change, API key creation | Audit log per contract/policy |
| **Suspicious signal** | Unusual or policy-violating event, insufficient to conclude | Login from a new environment, repeated permission changes | Triage with context |
| **IOC — Indicator of Compromise** | Artifacts that may be associated with intrusion activity | Artifact, domain, hash, or account previously seen in an incident | Check freshness, source, and context; may overlap with legitimate activity |
| **IOA — Indicator of Attack / behavioral signal** | Sequence of actions suggesting an abuse technique | Authentication attempts → unusual successful login → new permission grant | Correlate and verify intent/authorization |
| **Suspected security incident** | Signals are credible enough or carry potential impact requiring security procedures | An identity suspected of unusually accessing sensitive resources | Escalate to security IR, preserve evidence, assess risk |
| **Confirmed security incident** | Unauthorized behavior/policy violation or security impact verified under organizational process | Confirmed unauthorized account usage to exfiltrate data | Coordinate containment, eradication, recovery, obligation assessment |

**Not every failed login is an attack**, and not every engineer logging in with an administrative account is acting without authorization. However, even a small group of events can warrant escalation if it involves sensitive resources or high privileges.

### 3.1. Keep Observations, Hypotheses, and Conclusions Separate

Example:

- **Observation:** A pipeline API key appears from an access source outside the defined workplace location list, followed by a permission-modification operation.
- **Hypothesis:** The key was obtained and is being used without authorization.
- **Unknowns:** Could the network location be a newly provisioned authorized runner? Does the permission change have a ticket or approval?
- **Next verification:** Cross-check runner inventory, change requests, IAM audit, and the key owner.
- **Interim decision:** Escalate to security on-call, preserve logs, and block privilege expansion if policy permits.

Describing the situation as "we have been hacked" upon first seeing an unfamiliar IP address is an overreach. Saying "there is no risk because the API still returns 200" is unsafe.

## 4. Signals to Look For Across System Layers

| Layer/Source | Signals Worth Investigating | Context to Verify |
| --- | --- | --- |
| **Identity / SSO / IdP** | Spike in failed logins per user/IP, success after a string of failures, MFA changes, unusual new sessions | Managed devices, VPN, travel schedule, conditional access policy, helpdesk changes |
| **IAM / cloud audit** | High-privilege grants, trust policy changes, credential creation, logging disabled, data storage policy changes | Change tickets, IaC apply, approved break-glass, actor and resource |
| **Application/API** | Cross-tenant data access, unusual 403→200 sequences, admin actions mismatching role | Endpoint semantics, domain-level authorization checks, instrumentation bugs |
| **Database** | Sensitive data queries or exports outside schedule, unusual privilege/DDL changes, failed integrity checks | Scheduled ETL, BI queries, authorized service accounts |
| **Object storage** | Sudden spike in reading or listing sensitive objects, access policy changes, enabling public access | Backups, migrations, data classification, access policies |
| **Network / egress / DNS** | Unusual egress to new destinations, data volume diverging from baseline, C2/IOC per threat intel | CDNs, proxies, new vendors, legitimate encrypted traffic |
| **Endpoint / runtime** | Malware detection, out-of-policy processes, audit/EDR tampering, execution from unknown source | Software updates, approved SRE tools |
| **Kubernetes / container** | Creating privileged workloads, changing service account/role bindings, unusual Secret access, exec into sensitive pods | Testing jobs, approved operational tasks |
| **CI/CD / artifact** | Unrecognized runner, newly issued tokens, workflows edited outside review, invalid artifact/signature | Release pipelines, IaC changes, schedule changes |
| **Secrets / vault** | Bulk secret reads, credentials used from new environments, unusual rotation | Rotation schedules, migrations, and service accounts |
| **Audit/monitoring** | Sudden log loss, shortened retention, skewed clock/collector, silenced rules, or changed EDR config | Approved maintenance, telemetry outages, permission errors |

**Do not set a single threshold across all sources.** An unapproved privileged IAM change may require immediate review; conversely, hundreds of object reads during a legitimate backup job may be normal.

## 5. Identity and Sessions: Where to Look First

### 5.1. Notable Behavioral Patterns

- Multiple failed authentications on **one account** or across multiple accounts, followed by an unexpected success.
- Use of service account credentials from a **runtime, region, or device type** not in the approved inventory.
- Unscheduled changes to MFA, account recovery methods, or trust policies.
- Privileged logins that do not match an approved change.
- Revoked tokens still recorded as being used, or sessions lasting unusually long compared to policy.
- Granting permissions and quickly accessing sensitive data that the identity has never needed before.
- Sequential login/permission-change/data-read actions across unusual failure domains.

All of the above signals are **triage leads**, not conclusions that an identity has been compromised. Geographic "impossible travel" can be a false alarm due to proxies/VPNs, IP geolocation errors, or token mechanics; evaluate device, session, authentication method, and network path rather than calculating distance alone.

### 5.2. Does the Behavior Match Permissions and Purpose?

An actor with technical permissions can still perform an operation that is **not authorized by business purpose**. For example, an automation account may read certain secrets for deployment, but uses them to enumerate the entire vault outside any pipeline window. Check:

1. **Who:** principal/service account and owner, credential type.
2. **Where:** workload, runner, managed device, cloud account, region, or network boundary.
3. **What:** API action, new permissions, sensitive resources, access volume.
4. **When:** change schedule, deployment, rotation, emergency access, audit window.
5. **Why legitimate:** ticket, approval, identity purpose, and least-privilege contract.
6. **Outcome:** were permissions/data changed or was access successful?

Do not post user IDs, sensitive full IP addresses, session tokens, or secrets into broad notification channels. Use **access-controlled references** and aggregated data.

### 5.3. Credential Stuffing, Password Spraying, and Legitimate Login Errors

A `login_failed` spike may be caused by users forgetting passwords, automated bots, or credential stuffing. To evaluate:

- Login numerator/denominator by application, account, and access source.
- Number of distinct identities involved, failure–success sequences, MFA results.
- Any signs of successful logins from sessions inconsistent with the device?
- Is account lockout impacting real users?
- Are there SSO, DNS, certificate, or client version changes explaining the failures?

Do not block users en masse solely due to an elevated failure rate without a plan to limit blast radius and protect legitimate accounts. Security and the IdP owner must agree on actions per policy.

## 6. IAM and Unexpected Privilege Changes

### 6.1. Changes Requiring Strong Auditing

| Activity | Why It Is Sensitive | Context Checks |
| --- | --- | --- |
| Creating new administrative privileges | Can expand access scope and alter configuration | Actor, approval, scope, validity duration |
| Changing trust policy / service account binding | Can allow another principal to assume permissions | IaC diff, source principal, target role |
| Creating access keys/tokens for privileged accounts | Expands credential surface exposed to abuse | Owner, expiry, key inventory, environment |
| Disabling audit logging or security controls | Reduces detection and reconstruction capability | Change ticket, control plane health, log coverage |
| Changing bucket policy from private to public | Can expose data | Data classification, access review, object ACL |
| Modifying cross-tenant data read permissions | Confidentiality/integrity risk | Domain authorization tests, scope of change |
| Changing network policy/firewall/security groups | Can open exposure or remove controls | Change review, routes, traffic sources, rollback plan |

**A suspicious change may come from legitimate automation.** However, for high privileges and sensitive data, an **escalation path based on potential impact** is required, rather than bundling it into a maintenance ticket when proof of approval is missing.

### 6.2. "Change" Time and "Effective" Time May Differ

An audit event showing a policy was updated at 10:05 does not by itself prove the new permissions were used at 10:05. You may need to examine:

- Permission creation/modification events.
- When the configuration was applied and took effect.
- Assume-role/authorization events by principal.
- Data/API access after the change.
- Cases where a permission is rolled back, yet old session tokens remain valid depending on product mechanics.

When recording the incident timeline, distinguish **control-plane events**, **data-plane activity**, and **actual scope**, avoiding inferring "data was leaked" solely because a bucket had a risky configuration for a brief period.

## 7. Applications and APIs: HTTP 200 Does Not Guarantee Proper Authorization

An API can return HTTP 200 very quickly while **returning someone else's data**, meaning confidentiality is compromised while reliability metrics stay green.

### 7.1. Application-Layer Signals

- A principal accesses an unusual number of resources inconsistent with its role.
- Authorization logs record `deny`/`allow` decisions inconsistent with granted permissions.
- Operations modifying ownership, tenant boundaries, or read permissions without valid audit trails.
- A sensitive data endpoint experiences an unusual spike in volume or objects read.
- Rising `403`/`401` counts followed by an unusual string of `200`s for the same resource type.
- Domain integrity mismatches, e.g., an order pointing to a different tenant.
- Business output queries showing data was returned, but the recipient is not in the authorized group.

**Verify against actual authorization grant data**, rather than relying solely on HTTP status. Endpoint errors like 403/401 can also be the **correct** result when blocking unauthorized access.

### 7.2. Designing Structured Authorization Logs

A safe audit event might contain:

```json
{
  "event_type": "authorization_decision",
  "occurred_at": "2026-12-01T02:11:04Z",
  "service": "orders-api",
  "environment": "production",
  "request_class": "read_order_detail",
  "principal_ref": "principal-redacted-742",
  "resource_class": "order",
  "tenant_match": false,
  "decision": "deny",
  "policy_version": "policy-17",
  "trace_ref": "restricted-trace-ref",
  "outcome": "blocked"
}
```

This is a hypothetical example; do **not** log raw tokens, order payloads, credentials, emails, or payloads containing sensitive information. `principal_ref` is only a reference identifier for access-controlled investigations. Decisions from enforcement points must be cross-checked against **what was actually sent to the client**; otherwise, a blocked request might be misinterpreted as successful access.

### 7.3. Outside-In Testing

Beyond logs and metrics, synthetic testing with **approved fixtures and test accounts** is needed—for example, verifying that account A cannot read tenant B's objects. Tests must be designed safely, without using real customer data as probes and without intentionally attacking systems outside approved scope.

## 8. Cloud, Kubernetes, and Runtime Environments

### 8.1. Cloud Control Plane

Use cloud audit logs or corresponding monitoring tools to track:

- Creation/modification of roles, policies, and privileged identities.
- Public access changes on object storage.
- Disabling logs, altering retention, or modifying protection configurations.
- Changes to networking, encryption keys, snapshots, backups, and secrets configuration.
- Resource creation from identities or runtime sources not in inventory.
- Sensitive data access incompatible with workload purpose.

A major risk is **losing audit visibility right when needed**. Check ingest, retention, read-only permissions, and log storage paths isolated from the account that could be abused. If the audit system disappears, never treat "no signs of attack" as proof of safety.

### 8.2. Kubernetes and Workload Identity

Behaviors worth investigating include:

| Signal | Why It Matters | What to Confirm |
| --- | --- | --- |
| New RoleBinding/ClusterRoleBinding granting high privileges | Opens cluster access | Change/IaC approval, actor, scope |
| Pod created with special privileges outside baseline | Risk of breaking isolation or host access | Deployment policy, workload owner |
| Exec/attach into sensitive workloads outside ops windows | Could be legitimate debugging or abuse | Ticket, identity, audit logs |
| ServiceAccount accessing Secrets outside expected set | Secret exposure risk | Workload identity, permission list |
| Admission policy disabled | Could bypass security controls | Change approval, control plane audit |
| Runtime detection flags unusual execution | Possible out-of-policy behavior | EDR/runtime source, image provenance, action context |

Do not treat a single `kubectl exec` event as proof of intrusion: on-call engineers may need to debug. What must be verified are **authorization, timing, purpose, target, and outcome**. Monitoring policies should be tested against legitimate maintenance scenarios to reduce false positives.

### 8.3. IaC and Drift

A discrepancy between live deployed configuration and approved IaC may stem from:

- An emergency change with audit trail and a plan to resynchronize.
- An automation task not yet committed back to the repository.
- Accidental drift from manual intervention.
- An out-of-process change, potentially related to a security incident.

Detection systems should record **resource, sanitized diff, actor, timestamp, and change owner**; never assert "compromise" solely from an unreconciled drift.

## 9. Data: Confidentiality, Integrity, and Unusual Export Signals

### 9.1. Unusual Data Reads

A DB query exporting millions of rows from a sensitive table might be a legitimate BI job or a severe risk. Dimensions to distinguish them:

- Dataset and sensitivity classification.
- Actor/service account, purpose, and approved permissions.
- Job schedule, expected ETL/backup runs, recent deployment events.
- Row/byte counts and object counts compared against the same cohort's baseline.
- Export destination and access method.
- Anomaly level of the preceding behavior sequence (permission change, token creation, audit disabled).
- Evidence confirming the job ran the approved script/approval.

**High outbound traffic does not by itself prove exfiltration.** Cross-check payload class, authorization, legitimate receiving partners, source, and outcome. Do not push sensitive data contents into a SIEM just to aid investigation.

### 9.2. Data Integrity

Signals of integrity risk include:

- User records or permissions modified without a valid business event.
- Balance or inventory changes without a corresponding transaction source.
- Schema migrations outside change windows.
- Artifact or backup hashes/signatures mismatching trusted sources.
- Consumers or read models returning incorrect data while returning HTTP 200.

Discrepancies between replicas can stem from **eventual consistency** or late-arriving data. Use common cutoffs/watermarks and authoritative sources when reconciling. For financial data, check **logical events and final state**, not just totals, since discrepancies can offset each other.

### 9.3. Privacy and Notification Obligations

When there are signals of sensitive data access, coordinate security/privacy/legal according to organizational process. Deadlines and notification obligations depend on **data type, contracts, and applicable law**; do not hardcode a single legal deadline into a technical runbook. Clearly record **suspicion detection time**, **scope confirmation time**, **data types**, and decisions from authorized stakeholders.

## 10. CI/CD, Software Supply Chain, and Secrets

### 10.1. Signals During Deployment

- CI workflows modified outside code review or by a non-owner identity.
- Runners appearing from regions/infrastructure outside inventory.
- Deployed artifacts having digests/signatures differing from built/approved artifacts.
- CI service accounts unexpectedly creating new IAM permissions, reading numerous secrets, or acting outside deploy scope.
- Branch protection, security tests, SBOM/attestation, or signing pipelines disabled.
- A token used after the runner terminates or from an invalid environment.
- Secrets unexpectedly appearing in logs/artifacts/public repositories.

Maintain linkage across **commit → build → artifact → approval → deploy**. An anomaly at one link does not prove released artifacts are compromised; however, it justifies **pausing related rollouts and verifying provenance** when risk is high.

### 10.2. Suspected Secret Exposure: Two Distinct Questions

1. **Was the secret exposed/accessed without authorization?** Classify source, scope, exposure duration, and privilege level.
2. **Has the secret been used without authorization?** Audit usage, principal, environment, resources, and related actions.

Even before unauthorized use is proven, high-privilege credentials with signals of exposure may require **immediate controlled revocation/rotation** per policy, because the cost of delay is high. Coordinate with the service owner to avoid taking down entire services or breaking recovery paths. Never post raw secrets into incident channels or ask engineers to screenshot tokens as proof.

### 10.3. Preserving Evidence When Rollback Is Needed

If artifact tampering is suspected, preserve metadata, commit/digest, audit logs, deploy timestamps, and resource states per procedure. Rolling back the application may need to happen quickly to protect users, but do not **immediately delete images, logs, or audit trails** before security IR determines appropriate collection steps. Detailed forensic steps and isolation decisions depend on infrastructure, authority, and organizational playbooks.

## 11. Designing Telemetry for Security Detection

### 11.1. What Should a Security Event Contain?

| Field/Group | Meaning | Notes |
| --- | --- | --- |
| `occurred_at` and `ingested_at` | When the behavior occurred and when the system received the log | UTC/offset, lag, source clock |
| `event_type` / `action` | Action type: login, assume role, policy update, data export | Use standardized names, not unbounded free-form strings |
| `outcome` | Success, failure, blocked, unknown | Distinguish attempts from successful execution |
| `actor_ref` / `principal_type` | Identity and credential type | Access-controlled lookup, limit PII |
| `resource_type` / `resource_ref` | Target resource accessed | Mask sensitive details in notifications |
| `environment` / `region` / `tenant_class` | Scope and failure domain | Bounded-cardinality labels |
| `source_context` | Runtime/runner/managed device/network class | Do not rely solely on IP geolocation |
| `request_ref` / `trace_ref` | Correlate logs/traces per investigation permissions | Do not put dynamic IDs into metric labels |
| `auth_policy_version` / `change_ref` | Related rules and approvals | Helps distinguish legitimate changes |
| `collector_health` / `source_id` | Source quality and provenance | Detect audit/log loss |
| `classification` | Sensitivity level of the event or dataset | Controls retention and access permissions |

Data must comply with information protection policies, avoiding storing passwords, session tokens, private keys, or personal payloads in routine telemetry. **Less data that is accurate and verifiable** is better than logging everything uncontrollably.

### 11.2. Detecting Security Blind Spots

Signals requiring self-monitoring:

- Audit source suddenly stops sending while the control plane remains active.
- Log collector/SIEM ingestion delay increases; queue/dropped events rise.
- Endpoint agent/EDR loses heartbeat or stops reporting health.
- Cloud audit logging is disabled or retention is changed without approval.
- Time between event and detection increases unusually.
- Rules/notifications are disabled or overly broadly silenced.
- A region/tenant has fewer audit sources than expected in inventory.

When security sources go dark, **never treat a clean dashboard as proof the service is safe**. Use out-of-band evidence sources and assess the possibility of a masked incident while investigating the monitoring outage.

## 12. Detection Analytics: From Single Thresholds to Behavioral Sequences

An alert for "failed logins exceeded threshold" can be noisy during concurrent IdP or client errors. In many cases, **correlated event sequences** reflect risk better.

### 12.1. Example Sequence Requiring Verification

```mermaid
flowchart LR
    A[Unusual failed logins] --> B[Successful login]
    B --> C[Permission change / credential creation]
    C --> D[Spike in sensitive resource access]
    D --> E[Security triage]
    E --> F{Activity approved and matches inventory?}
    F -- Yes --> G[Classify legitimate / tune alert]
    F -- No or unclear --> H[Escalate + preserve evidence]
```

This diagram is a **correlation model**, not an assertion that A→B→C→D was performed by a single attacker. Ensure the same principal/credential or a proven actor–resource relationship applies, clocks are compatible, and activities from multiple users are not conflated.

### 12.2. Signal Priority Levels

| Observation Type | Example | Handling Path |
| --- | --- | --- |
| **Unusual threshold but low risk** | Login failures spike on test accounts | Check baseline, IdP health, owner; ticket if needed |
| **Unapproved high-privilege change** | New role able to read secrets or modify audits | Urgent security triage, verify actor/change |
| **Chained behavior** | New credential → privilege change → bulk object reads | Prioritize verification by principal and resource |
| **Evidence of integrity violation** | Confirmed unauthorized data modification | Immediate security incident and domain owner |
| **Suspected data exposure risk** | Unusual log/object access to sensitive datasets | Interim risk controls, engage privacy/security |
| **Security telemetry lost** | Audit logs stop while control plane keeps running | Restore visibility, external verification, and risk triage |
| **Single threat intel IOC match** | Flagged IP address/domain | Verify quality, freshness, and context; avoid blind blocking |

### 12.3. Do Not Use Risk Scores as Conclusions

Internal risk scores can help prioritize queues, but must clearly document:

- Evidence types, reliability, and independence.
- Potential impact: data classification, privileges, resources.
- Sample counts and valid observation windows.
- Maintenance/allowlist context with owner and expiry.
- Mandatory escalation conditions independent of score.
- Feedback loops and false positive/false negative measurement.

Never treat an unexplained `risk=0.97` as the sole basis to declare an account compromised.

## 13. Defensive Query Examples: Logs and Metrics

The following examples are solely for **training detection and verification methods**. Rename tables/metrics, normalize schemas, enforce query permissions, and check coverage and sample sizes before using in production.

### 13.1. SQL: Grouping Failed Logins by Principal

Assume `auth_audit_events` has fields `event_time`, `principal_ref`, `source_class`, `outcome`, `environment`. Illustrative PostgreSQL query:

```sql
SELECT
  principal_ref,
  source_class,
  COUNT(*) AS failed_attempts,
  MIN(event_time) AS first_seen,
  MAX(event_time) AS last_seen
FROM auth_audit_events
WHERE environment = 'production'
  AND event_time >= NOW() - INTERVAL '15 minutes'
  AND outcome = 'failure'
GROUP BY principal_ref, source_class
HAVING COUNT(*) >= 20
ORDER BY failed_attempts DESC;
```

**Do not treat ≥20 as an industry standard threshold.** Choose thresholds from baselines, risk levels, functionality, account counts, and log quality. Check integration accounts, IdP outages, client-generated retries, and total successful sessions following failures.

This query does not directly expose IP addresses, passwords, or secrets; retrieve details during investigation via access-controlled tools. Do not copy raw principal lists into broad channels.

### 13.2. SQL: Privileged Changes Needing Approval Reconciliation

Assume `iam_audit_events` stores executed actions and `approved_changes` holds valid change IDs within the same time range.

```sql
SELECT
  a.event_time,
  a.actor_ref,
  a.resource_ref,
  a.action,
  a.change_ref
FROM iam_audit_events AS a
LEFT JOIN approved_changes AS c
  ON a.change_ref = c.change_ref
 AND a.resource_ref = c.resource_ref
 AND a.event_time >= c.valid_from
 AND a.event_time < c.valid_until
WHERE a.environment = 'production'
  AND a.event_time >= NOW() - INTERVAL '1 hour'
  AND a.action IN (
    'grant_admin_role',
    'create_privileged_credential',
    'disable_audit_logging'
  )
  AND c.change_ref IS NULL;
```

This example shows **reconciliation finding no matching approval in available sources**, not proof that the action was unauthorized: `change_ref` might be missing, approval might live in another system, clocks might be skewed, or break-glass might have been authorized. Review these cases with the owner/security and audit trail.

### 13.3. PromQL: Authentication Failure Ratio

If counter `auth_attempts_total` is consistently initialized with labels `result` and `service`:

```promql
sum by (service) (
  rate(auth_attempts_total{result="failure"}[10m])
)
/
sum by (service) (
  rate(auth_attempts_total[10m])
)
```

Use sample counts, principal counts, and baselines to interpret the ratio. **An absent `failure` series or zero denominator must not be treated as zero failures.** For high-risk security behavior, whether a privilege escalation event needs investigation should not depend on the overall service failed-login rate.

### 13.4. Audit Data Loss State

An audit source with an independent heartbeat, e.g., `security_audit_source_heartbeat_timestamp_seconds`:

```promql
(
  time() -
  security_audit_source_heartbeat_timestamp_seconds{
    source="cloud-audit",
    environment="production"
  }
) > 300
```

If the series disappears completely, the expression may return no data. Monitor `absent_over_time` and **expected sources inventory**, while checking ingestion/notification delivery:

```promql
absent_over_time(
  security_audit_source_heartbeat_timestamp_seconds{
    source="cloud-audit",
    environment="production"
  }[10m]
)
```

Thresholds of 300 seconds / 10 minutes are illustrative only. With multiple accounts/regions, check **each expected source**; a metric still present in `region-a` does not prove `region-b` is sending. Collection-pipeline heartbeats also do not prove the audit source emitted **every event**, so check completeness and upstream audit logging capability.

### 13.5. Pseudocode for Correlation Rules

```yaml
# Conceptual logic, NOT syntax for any specific SIEM.
rule: privileged_access_sequence_needs_review
window: 30m
scope: same_principal_and_environment
conditions:
  - successful_login_from_unrecognized_runtime
  - privileged_policy_change
  - access_to_sensitive_resource
context_required:
  - approved_change
  - managed_runner_inventory
  - credential_owner
  - audit_source_health
outcome: security_triage
notes:
  - "Do not conclude compromise before verification."
  - "Maintain separate escalation path for unauthorized data access."
```

The strength of this model is forcing designers to specify **same principal, same scope, and time window**. Watch out for: the actor may be a shared service account; events may arrive late; log sources may be missing precisely when suspicion arises. In production, rules must be tested against historical data and legitimate cases.

## 14. Corroborating Evidence and Reducing Misjudgment

A security signal often has multiple explanations. Do not count red charts; ask what each source actually proves.

### 14.1. Hypothesis Table

| Hypothesis | Supporting Signals | Counter-Signals or Items to Check | Safe Verification |
| --- | --- | --- | --- |
| **Automation credential exposed** | Used outside runner inventory, unusual IAM changes and secret reads | Newly provisioned runner or emergency change | Cross-check runner/approval, IAM audit, usage trail, and owner |
| **Legitimate maintenance** | Change ticket, responsible actor, matching time/scope | Operations extending beyond ticket or missing approval event | Verify via owner/change control |
| **Client auth bug** | Failed logins spike without unusual successes, new version deployed | Multiple distinct accounts and unexpected login successes | RUM/IdP health, break down by version/device |
| **Unauthorized data read** | Actor lacks business purpose, sensitive dataset accessed, wrong tenant | Approved ETL/backup job with same scope | Domain authorization, approval, data access audit |
| **Telemetry loss rather than disabled audit** | Logs vanish, collector errors/full queues | Audit control plane records `disable logging` command | Compare external audit sources, expected source inventory |
| **Software/artifact tampered** | Digest mismatch, unusual workflow changes | Legitimate build from different commit with unupdated attestation | Check provenance, signed artifact, release owner |

Do not merge reports from different teams if they have separate failure domains or consequences. **A security incident can happen alongside an outage** without sharing the same root cause.

### 14.2. Alert Storms and Security-Specific Noise Reduction

During an SSO incident, thousands of `login_failed` events may fire simultaneously. Alerts can be **grouped** by IdP, environment, and symptom type to avoid paging storms, while still preserving:

- A separate path for unusual successes on privileged accounts.
- A separate path for privilege changes, disabled auditing, and sensitive data access.
- Block/allow outcomes, not just failed request counts.
- Identity and timestamp evidence stored in protected systems.
- Lost-monitoring signals so dashboards do not stay green when logs are cut.

Maintenance silences must be narrow, with owner/expiry; never silence all security alerts just to reduce noise.

## 15. Recording and Preserving Evidence Early

A suspicion may turn into a formal security investigation, requiring evidence with provenance and protection against arbitrary modification.

### 15.1. Fields to Record

```text
Security incident candidate: SEC-2026-0XX
Detected at (UTC): [timestamp of actionable channel]
First source: [IdP / SIEM / cloud audit / support / partner / manual]
Observation: [events, actions, outcome; do not assert root cause]
Scope: [environment, principal class, resource type, region]
Potential impact: [confidentiality / integrity / availability]
Evidence references: [ID, access-controlled link, provenance]
Event time vs received time: [kept separate]
Confidence: [observed / suspected / confirmed / unknown]
Data classification: [public / internal / restricted per policy]
Preservation action: [who, when, where, access-controlled]
Owner: [security on-call + service owner]
Next verification and deadline: [specific verification check]
Decision: [severity, IC, containment approval if any]
```

Do not force filling in "attacker identity," "root cause," or "data breach confirmed" before sufficient evidence exists.

### 15.2. Chain of Custody

For evidence requiring strict preservation, at a minimum record:

| Component | Required Content |
| --- | --- |
| **Source** | System, account, region, log/snapshot type, version |
| **Collector/tool** | Identity, authority, and method per playbook |
| **Timestamps** | Source time, collection time, copy time, receipt time |
| **Integrity** | Hash/checksum when appropriate, append-only/immutable storage mechanism |
| **Storage location** | Protected evidence repository, identifier, and retention |
| **Access history** | Who viewed, exported, copied, or transferred |
| **Limitations** | Any missing logs, sampling, clock skew, or missing regions? |
| **Transfer** | Recipient, purpose, timestamp, and access rights |

Detailed forensic procedures must follow the organization's security/forensics guidelines. **Do not unilaterally run scanning tools, delete data, reboot hosts, or alter suspected accounts** before weighing risks and response policies. In ongoing high-risk situations, the security incident lead may prioritize emergency containment; record the rationale and impact on evidence.

### 15.3. Imperfect Logs

- Audit events can arrive late due to queues or outages.
- Clients/partners may have skewed clocks.
- Logs may be sampled or fail to cover all tenants.
- Async flow traces can break.
- Timestamps from a suspected compromised source may be less trustworthy than logs collected from an independent system.

Keep **event_time, received_at, source, and error margins** separate. Never turn "no logs seen" into proof that behavior did not occur.

## 16. Security Incident Triage Workflow in Operations

```mermaid
flowchart TD
    A[Signal: identity / audit / EDR / data / partner] --> B[Intake: source, time, scope, evidence]
    B --> C{High risk or ongoing behavior?}
    C -- Yes --> D[Security on-call + Incident Command per policy]
    C -- Unclear --> E[Check telemetry, baseline, change approval]
    E --> F[Cross-check independent audit, owner, and business outcome]
    F --> C
    D --> G[Assign evidence, containment, service impact, comms]
    G --> H[Evaluate safe containment and evidence preservation]
    H --> I[Execute approved actions]
    I --> J[Verify access, data, artifacts, secrets, audit coverage]
    J --> K{Risk controlled, service stable, and evidence sufficient?}
    K -- No --> G
    K -- Yes --> L[Recovery per policy, reporting, postmortem]
```

### 16.1. Ten Initial Questions

1. **What is the initial signal?** Source, timestamps, freshness, coverage, `allow/deny/success/failure` outcome.
2. **Which assets are involved?** Identity, tenant, cloud account, secret, application, data store, CI runner.
3. **What is the potential impact?** Data confidentiality, integrity, availability, customer trust, compliance obligations.
4. **Is the activity ongoing?** New logs/sessions, permission changes, data reads, policy changes?
5. **Do approved changes overlap this window?** Approved tickets, deploys, break-glass, rotations, pentests.
6. **Is auditing complete?** Missing logs, collector outages, clock skew, silenced rules?
7. **Which independent sources corroborate?** IdP, cloud audit, domain logs, object access, endpoint telemetry, change history.
8. **What needs immediate protection?** Privileged credentials, data export paths, tenant permissions, artifact pipelines.
9. **Who holds decision authority?** Security incident lead, Incident Commander, service/data owner, privacy/legal.
10. **What are the next steps and update cadence?** Investigation owner, escalation conditions, and evidence to collect.

Exact response times depend on organizational severity/policy. For high-consequence signals, **do not wait for all ten answers** before escalating.

### 16.2. Distinguishing Triage from Root-Cause Investigation

Rapid triage determines **whether actionable risk exists** and the appropriate response track. Investigating root cause, actor attribution, and lateral spread can take hours or days. Do not leave services exposed simply because root cause is incomplete; conversely, do not execute sweeping irreversible changes without assessing side effects.

## 17. Severity Classification and Coordinated Escalation

Security severity has different dimensions than reliability: an account reading sensitive data without authorization can be critical even at very low traffic. Use **internal policy** to assign SEV, rather than applying a rigid universal scoring table.

| Scenario | Suggested Risk | Response Track |
| --- | --- | --- |
| Multiple failed logins without success during valid SSO change | Likely false positive or probing attempt | Security triage, verify context, monitor |
| High-privilege production credential suspected exposed | Privilege misuse and data access risk | Urgent security on-call, credential owner, prepare containment |
| Privileged IAM change outside approval | Possible unauthorized access expansion | Security IR and cloud owner, verify actor and effective permissions |
| Confirmed cross-tenant read or unauthorized data edit | Confidentiality/integrity likely violated | Activate security incident and domain owner immediately |
| Signs of destructive malware/ransomware | Urgent availability/integrity risk | Security incident lead, containment coordinated with service |
| Audit data vanishes on sensitive systems | High-risk detection blind spot | Security + observability, external verification |
| Vulnerability with no evidence of exploitation | Risk needing prioritized remediation | Vulnerability management; escalate if high exposure/impact |
| Approved IaC change triggers alert rule | Not a security incident once verified valid | Classify benign, tune detection with owner |

### 17.1. Who Needs to Participate?

- **Security incident lead / SOC / IR:** decisions on suspected intrusion, containment, evidence, and investigation scope.
- **Incident Commander:** coordinates timeline, severity, goals, dependencies, status meetings, and integrated decisions.
- **Service owner / SRE:** assesses service impact, applies safe mitigations, verifies reliability.
- **Identity/cloud/platform owner:** IAM, secrets, control plane, Kubernetes, audit trail.
- **Data owner / privacy / legal:** data classification, potential access or leakage, related obligations.
- **Communications / support:** verified messaging, customer/partner liaison.
- **Dedicated forensics (when needed):** evidence collection/preservation under appropriate procedures.

In smaller organizations, one person may wear multiple hats, but **containment approval and data modification authority must remain distinct**. IC/SRE alone lack authority to declare a data breach if policy requires security/privacy/legal confirmation.

### 17.2. Maintain Two Coordination Cadences

In a combined security and service incident, you may need:

1. **User-impact reduction cadence:** SLIs, traffic, rollback/failover, backlog, correctness.
2. **Security response cadence:** credential scope, data access exposure, evidence, containment, notification obligations.

A quick action like deleting pods or rotating keys can improve immediate symptoms while destroying volatile evidence or disrupting other services. The two tracks must align before destructive steps, unless an emergency playbook authorizes immediate action.

## 18. Safe Containment and Evidence Trade-Offs

### 18.1. Commonly Considered Measures

| Measure | Goal | Risks/Conditions to Consider |
| --- | --- | --- |
| Revoke or rotate credentials | Prevent use of suspected exposed credentials | Dependent services, still-valid sessions, rollback path |
| Narrow IAM policy / lock sensitive role | Reduce privileges open to abuse | Could it break recovery/backups or impact customers? |
| Isolate workload/endpoint | Limit further access or lateral spread | Will it lose volatile evidence, break prod traffic, or hinder investigation? |
| Pause CI/CD rollouts | Prevent distributing unverified artifacts | Are other urgent security patches blocked? |
| Block risky data export paths | Limit potential damage | Impact on legitimate partners, backups, business pipelines |
| Preserve snapshots/logs/artifacts | Support investigation and reconciliation | Permissions, security, cost, time, method validity |
| Recover from trusted artifacts/backups | Return system to controlled state | Need to verify integrity and reinfection risk |
| Increase controlled monitoring logging | Gather more evidence to classify behavior | Avoid over-collecting PII/secrets and overloading pipelines |

**Do not automatically "delete all suspect resources"** or run unapproved inspection tools. Measures must follow authorized decisions, urgency, side-effect risk, and evidence preservation requirements.

### 18.2. When Real Harm Risk Is Ongoing

There are cases where waiting to complete forensics before blocking is untenable. The security incident lead may require **immediate containment** if leaving the system running causes severe harm. In that case:

1. Record the evidence/risk driving the decision.
2. Timestamp, identify the approver, and define measure scope.
3. Collect feasible evidence **without unsafe delay**.
4. Check side effects on services and data.
5. Establish recovery conditions and controlled rollback options.

The goal is reducing harm while retaining **enough trace** to understand what happened; both goals cannot always be optimized simultaneously.

## 19. Communicating When Suspicion Is Unconfirmed

One of the worst mistakes is announcing a definitive "attack/breach" from an unverified alert; the opposite mistake is denying all risk because stolen data has not yet been seen.

### 19.1. Internal Update Template

```text
Security incident candidate: [SEC-ID]
Detected at: [timestamp UTC]
Initial source: [cloud audit / IdP / data access / EDR / partner]
Observed:
- [Specific operations, outcomes, affected resources/roles]
- [Timestamps and checked scope]

Suspected:
- [Identity abuse / unauthorized change hypothesis]
- [Actor or data exposure not yet confirmed]

Unknown:
- [Credential scope, data read, start time]
- [Is telemetry complete across all accounts/regions?]

Current action:
- Security lead is cross-checking approvals and independent audits.
- Service owner is evaluating containment and service impact.
- Evidence is stored in access-controlled repository.

Next update: [timestamp, timezone, owner]
```

### 19.2. External Communications

Only authorized personnel—typically coordinating security, privacy/legal, support, and communications—decide on notifications to customers, partners, or regulators per process. Content must separate:

- **What is verified** and service/data scope.
- **What is under investigation** and current limitations.
- **Measures taken** to protect systems and users.
- **User actions required** when warranted (e.g., changing passwords per official instructions).
- **Next update time** and support channels.

Do not share sensitive internal IoCs, payloads, or unnecessary personal data; never promise a guaranteed recovery time without sufficient evidence.

## 20. Case Study: CI Identity Suspected of Abuse After Deployment

### 20.1. Hypothetical Scenario

A platform uses a CI pipeline to build and deploy services. The CI service account should only create production deployments after approval and read a minimal set of secrets. Overnight, cloud audits record privileged role bindings, secret queries, and unusual object storage access. API metrics and user SLOs remain green.

**All details below are hypothetical for training purposes and do not describe a real incident.**

| UTC Time | Signal | Initial Assessment and Next Step |
| --- | --- | --- |
| **01:00** | Official CI pipeline finishes; signed artifact matches release | Baseline; preserve build/approval provenance |
| **01:08** | Audit logs CI principal logging in from runtime absent from inventory | Anomaly; check new runners, proxies, and auth context |
| **01:10** | Principal creates credential with higher privileges than standard policy | High risk; security on-call needs immediate review |
| **01:12** | Cloud audit shows IAM role change and metadata queries on sensitive secret group | Cross-check change approvals and effective scope |
| **01:14** | Storage audit records sharp spike in objects read | Do not assert data exfiltration yet; check backup/ETL jobs |
| **01:16** | Correlation detection rule fires alert to security triage | Record `detected_at`, source, audit links, and confidence |
| **01:18** | Security on-call ACKs; CI owner confirms no matching approved runner/change | Raise priority; prepare containment |
| **01:21** | Incident Commander activated per policy, assigns security/CI/cloud/data | Coordinate suspicion, preserve scene and user service status |
| **01:25** | Audit evidence logged into access-controlled vault; security lead approves privilege reduction | Limit expansion capability without deleting logs |
| **01:32** | Suspected credential revoked/rotated under control; related pipeline paused | Containment; monitor release/service impact |
| **01:45** | Check independent cloud audits, artifact provenance, and storage access within known scope | Determine what operations occurred and whether telemetry is sufficient |
| **02:15** | No further actions from credential; service operates normally | Sign of containment, not yet proof all risks are gone |
| **Post-investigation** | Data exposure scope, actor attribution, and artifact integrity evaluated by security/data owner | Update status per evidence and communication workflow |

### 20.2. Why Is This a Security Suspicion Despite Green SLOs?

- The CI service account holds **privileges affecting infrastructure and secrets**; out-of-inventory behavior can cause security impact without raising 5xx rates.
- The chain new login → privileged credential → IAM role change → secret/object reads contains multiple **correlated events** warranting verification.
- Increased object reads **do not prove exfiltration**; it could be a legitimate backup or unauthorized access. Cross-check source, data classification, approval, and evidence of successful access.
- One cannot conclude "all artifacts were tampered with" while build digests remain valid; verify **deployment path and production state**.
- Containment actions may cut the pipeline; security and SRE must coordinate to preserve emergency patch release capability if needed.

### 20.3. Investigation Findings Must Be Recorded by Confidence Level

For example, an internal report might split:

**Verified:** CI principal executed cloud/audit-logged API calls outside a change window; special privileges were created; security revoked the credential and auditing remains active.

**Under investigation:** Whether the credential was used by an unauthorized actor or a validly created out-of-inventory runner; which objects were actually read; whether sensitive data left control boundaries; whether artifacts were modified.

**No evidence at this time:** Service SLIs have not degraded. This **does not rule out** confidentiality/integrity impact.

### 20.4. Action Items That Can Be Drawn

1. Maintain runner/workload identity inventory and verify where credentials are used.
2. Narrow CI privileges, enforce credential lifetimes, and establish safe rotation workflows.
3. Alert on all unapproved privileged IAM changes with a clear security IR path.
4. Add artifact provenance signing/verification and test pipeline recovery.
5. Isolate audit logs from suspected principals and monitor for missing telemetry.
6. Classify object storage data and standardize dataset-level access auditing.
7. Run drills for suspected CI key abuse **without customer outage**, so teams do not wait for red SLOs to react.
8. Blameless postmortems focus on privilege scope, detection quality, and coordination decisions, avoiding personal attribution without evidence.

## 21. Counter-Case Study: Unusual Alert That Was Legitimate Maintenance

An approved SSO change caused increased failed logins for test accounts and numerous token refresh events. The SIEM fired a threshold alert, but:

- A matching change ticket, approver, and maintenance window existed.
- Actors and devices were in managed inventory.
- No new privileges existed outside the reviewed change.
- No unusual sensitive data access occurred.
- User SLIs did not degrade significantly; synthetic logins for valid accounts still passed.
- The security owner confirmed valid activity and complete telemetry.

This is **benign activity causing a false positive**. However, do not create an indefinite environment-wide allowlist just to stop alerts. The right improvement is adding change context, tuning grouping/thresholds, and setting owner-bound expiry rules while keeping alerts active for behavior **exceeding approval scope**.

The lesson is that good detection balances **context verification** with **rapid escalation**. The goal is neither treating all automation as a threat nor exempting all automation from scrutiny.

## 22. Confirming Recovery After a Security Incident

A system responding again with error rate at 0 **does not guarantee safety**. Verify according to risk type:

| Recovery Dimension | Appropriate Evidence |
| --- | --- |
| **Unauthorized access blocked** | Related permissions/credentials/sessions narrowed, revoked, or controlled per policy; audit confirmed |
| **Identity scope reviewed** | Service accounts, tokens, roles, runners, and related resources checked |
| **System integrity** | Config/IaC, artifacts, runtime, images, and data compared against trusted sources |
| **Sensitive data** | Potentially accessed/read/exported scope assessed; privacy/legal engaged as appropriate |
| **New events ceased** | Detection rules, independent audits, and fresh telemetry show no further anomalous behavior over an adequate window |
| **Monitoring and alerting healthy** | Audit collectors, expected log sources, EDR/IdP, routing/paging, and retention working |
| **User functionality** | SLIs/SLOs, synthetics, and domain outcomes stable after containment/rollback |
| **Residual impact** | Backlogs, incorrect permissions, modified data, lingering credentials, and required customer actions have owners |
| **Closure decision** | Security incident lead/IC confirms per policy; timeline and evidence preserved |

**"No more bad events" is insufficient** if auditing is down, rules are silenced, or the suspect actor pivoted to another account. Verify detection system coverage and traces across related resources/identities.

### 22.1. Three Distinct Timestamps

1. **Threat activity contained at:** when suspected behavior can no longer continue within the verified scope.
2. **Service impact ended at:** when user-facing functional impact ceased (if any occurred).
3. **Investigation/recovery completed at:** when scope review, integrity, data, recovery steps, and follow-up responsibilities meet criteria.

These three timestamps can differ widely. A security incident may be contained at 02:00 while data investigation continues; do not collapse them into a single `resolved` timestamp.

## 23. Exercise: Verifying Signals of IAM Changes and Data Reads

### 23.1. Hypothetical Data

At 15:00 UTC, a production operations team receives these observations:

| ID | Source | Observation | Time | Reliability/Limitations |
| --- | --- | --- | --- | --- |
| **A** | IdP | Service account `batch-report` logged in from a new managed runner | 14:43 | Runner may have just been provisioned |
| **B** | Cloud audit | This principal created role `data-admin-temp` | 14:45 | Audit recorded successful action |
| **C** | Change system | Maintenance ticket exists for report pipeline 14:30–16:00 | 14:30 | Ticket only authorizes timeout changes, mentions no IAM |
| **D** | Storage audit | Sensitive object reads spiked 4× normal | 14:48 | Analytics job exists; unclear if actor is authorized |
| **E** | Metrics/SLI | HTTP 5xx and latency of report API remain normal | 14:50 | Does not measure confidentiality |
| **F** | Security logging | This account's collector lost heartbeat starting 14:51 | 14:51 | Blind spot present; alternate audit source needed |
| **G** | Support | No customer complaints reported | 15:00 | Does not prove absence of security risk |

**Tasks:**

1. Classify observations into **events**, **suspicious signals**, and **unknowns**; avoid assigning root-cause conclusions.
2. State three reasons why green service SLIs do not rule out a security incident.
3. Select the next pieces of evidence to check to verify the runner, approval, permissions, and data access.
4. Propose risk-based severity/escalation, who must participate, and why you must not wait for user bug reports.
5. List what must be **preserved before changing configuration**, provided it does not dangerously delay containment.
6. Propose conditional containment measures and two side effects when executing them.
7. Define recovery/closure criteria, including log verification after the collector failure.
8. Propose three post-incident action items and one drill exercise.

### 23.2. Suggested Solutions

**Question 1:** A, B, D, and F are source-observed events; B is a successful privileged change, D is elevated data reads, and F is telemetry loss, creating a suspicion worth verifying. C is limited valid context that does not authorize IAM admin; E and G merely indicate no observed availability degradation or tickets. Unknowns: whether the runner was authorized, whether the role fits its purpose, which objects were successfully read, and whether the collector dropped due to failure or tampering.

**Question 2:** Confidentiality/integrity can be impacted alongside HTTP 200; IAM actions occur on the control plane outside API SLIs; lost security logs create an observation gap. Therefore, IAM and data access audits are required rather than waiting for red SLOs.

**Question 3:** Check managed runner inventory and approval; CI job/build artifacts; actor/session and IAM role diff; change ticket scope; resource classification and object access audits from independent sources; collector health and other regions/accounts. Enforce proper permissions and do not distribute customer data.

**Question 4:** Granting sensitive data permissions outside approval alongside object reads and lost auditing is a **high-risk suspicion** requiring escalation to security on-call/IR per policy, engaging cloud/data owners and an Incident Commander if needed. Do not assign SEV1 solely from alert counts; assess impact and ongoing capability.

**Question 5:** Record source timestamps/audit IDs, cloud events, IAM changes, tickets, CI workflows, identity usage, and snapshot/config metadata per playbook; ensure hashing/auditing in storage where appropriate. If harmful behavior is ongoing, the security lead may contain before full collection, but must log the decision and potentially affected evidence.

**Question 6:** Temporarily restrict the role/revoke credentials, block data read paths by scope, and pause related pipelines upon approval. Side effects: breaking production reporting/backups and losing volatile evidence or causing missing data; assign mitigations, owners, and rollback plans.

**Question 7:** Verify no lingering out-of-scope permissions/usage, review object access, confirm integrity, confirm audit collector is active and the blind spot evaluated via independent sources, and ensure service outcomes still pass; privacy/legal assess if data is involved. Close per security policy, not because of HTTP 200.

**Question 8:** Improve the "unapproved privilege change" rule, isolate audit log storage from production accounts, build runner/credential inventory; drill a non-outage incident involving suspected CI abuse and telemetry loss. Every action item requires an owner, deadline, and acceptance criteria.

### 23.3. Extension Question

If evidence shows a credential was exposed, yet logs show no unauthorized use, should it immediately be marked `not incident`?

**Guidance:** No. Classify per policy, privilege/exposure level, exposure duration, possibility of missing logs, and potential impact. The security lead may require rapid rotation/revocation even without observed unauthorized usage, while preserving evidence and checking consequences. "Not observed" does not mean "did not happen."

## 24. Runbook: Detecting Suspected Security Incidents

```text
TRIGGER
- Identity/SSO: anomalous login, MFA, session, or credential activity
- IAM/cloud/K8s: unapproved changes to permissions, logging, Secrets, or trust policies
- App/data: broken authorization, cross-tenant reads, integrity, or unusual data exports
- CI/CD: runner/role/artifact/workflow mismatching provenance
- Endpoint/network: runtime detection, egress, lost audits, or contextualized IOCs

INTAKE & CLASSIFY
1. Record source ID, source/receiver timestamps, actor/resource class, outcome.
2. Keep observations separate from hypotheses; state CIA risk and confidence.
3. Identify data classification, principal, environment, region, owner.
4. Check log freshness/coverage, clock skew, sampling, telemetry loss.
5. Do not put PII/secrets/sensitive payloads into broad chats/tickets.

CORROBORATE
6. Cross-check managed inventory, change approvals, break-glass records.
7. Cross-check IdP, cloud audit, app authorization, data audit, CI provenance.
8. Examine action sequences for the same principal/resource, cutoffs, and time range.
9. Document unknowns and verification checks; do not guess actor/root cause.

ESCALATE
10. Page security on-call/IR per policy when risk is high or verified.
11. IC assigns owners for security, service, IAM/cloud, data, comms/privacy as needed.
12. Record severity, rationale, and authorized containment decisions.

PRESERVE & CONTAIN
13. Preserve evidence sources and audit trails per playbook.
14. Assess risk of rotating/revoking credentials, isolation, rollout pauses.
15. Execute measures with defined scope/owner and log timestamps and side effects.
16. Use independent sources when primary audits or telemetry degrade.

RECOVER & CLOSE
17. Comprehensively check permissions, credentials, artifacts, data, and audit systems.
18. Verify both security containment and service SLIs pass.
19. Handle residual impact and notify per security/privacy/legal decisions.
20. Record timeline, scope, unknowns, and closure conditions.

LEARN
21. Blameless postmortem; review detection and access control gaps.
22. Action items with owners: telemetry, least privilege, tests, runbooks, drills.
```

## 25. Operational Readiness Checklist

- [ ] Clear definitions distinguishing event, anomaly, IOC/IOA, suspected/confirmed incident, and vulnerability.
- [ ] Service owners know where security on-call/IR is and specific escalation thresholds.
- [ ] Identity, IAM, cloud, Kubernetes, CI/CD, DB, storage, and endpoints have fit-for-purpose audit sources.
- [ ] Logging protects secrets/PII, includes UTC/offset timestamps, and provides access-controlled evidence links.
- [ ] Audit sources have health/inventory checks; no-data never defaults to "no attack."
- [ ] Rules exist for high-privilege changes, out-of-inventory runtime activity, secret access, and disabled logging.
- [ ] False positives from maintenance, rotation, VPNs, new CI runners, and automated backups have been tested.
- [ ] Critical journeys verify authorization/correctness, not just HTTP 5xx/latency.
- [ ] Behavioral and correlation detection paths exist, not just IOCs or single failed-login thresholds.
- [ ] Evidence preservation methods, clock sources, and chain-of-custody management follow policy.
- [ ] Containment requires clear owners/authority, assessing service impact and volatile evidence.
- [ ] Clear role split among IC, security incident lead, service owner, cloud/identity, and data/privacy/legal as appropriate.
- [ ] Message templates separate observed, suspected, confirmed, and unknown without leaking sensitive data.
- [ ] Severity is never assigned solely by alert count; consider confidentiality, integrity, availability, data, and permissions.
- [ ] Separate security and reliability recovery criteria exist; never close solely because alerts cleared.
- [ ] Re-verification exists for credentials/sessions, permissions, artifacts, data, and residual impact.
- [ ] Post-incident blameless postmortems produce action items with owners/acceptance criteria.
- [ ] Drilled at least one green-SLO credential-abuse scenario and one lost-audit scenario during suspicion.

## 26. Key Takeaways

**Security incidents do not necessarily slow down services or return errors.** In operations, you must recognize anomalies across identity, permissions, access behavior, configuration changes, software supply chain, and data integrity—alongside signs of lost audit/telemetry. An anomalous signal is an **investigative lead**, not proof of intrusion; corroborate context, authorization, timing, independent sources, and potential impact. When risk is serious, escalate to security IR per policy even while SLOs are green, preserve evidence, and coordinate via Incident Command to choose safe containment. Recovery is only complete when **access capabilities are controlled, data and artifacts are verified, monitoring is trustworthy, and residual impacts have assigned owners**. Blameless postmortems and drills improve both detection speed and decision quality under incomplete information.
