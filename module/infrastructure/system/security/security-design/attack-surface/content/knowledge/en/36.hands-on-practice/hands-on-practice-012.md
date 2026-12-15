# Writing an Exposure Handling Runbook

In the **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE** module, this lesson belongs to the **Hands-on Practice** chapter. It teaches how to build and operate a runbook for handling an asset or interface exposed beyond intended scope. A runbook guides responders in verifying signals, scoping impact, selecting containment measures, preserving evidence, coordinating with owners, and confirming the exposure is eliminated or controlled.

## 1. What Is an Exposure Handling Runbook?

An **exposure handling runbook** is an operational document detailing step-by-step actions when a service, endpoint, dataset, identity, or infrastructure resource may be accessible beyond policy. A runbook must be specific enough for on-call responders to execute under pressure while specifying authorities, stop conditions, communication channels, and required evidence.

Exposures may include:

- APIs, admin portals, debug endpoints, or listeners unexpectedly opened to the public.
- Buckets, databases, dashboards, snapshots, or object storage allowing broad access.
- Security groups, firewalls, routes, ingresses, or load balancers creating unapproved entry paths.
- DNS records or hostnames pointing to unmanaged resources.
- Credentials, tokens, certificates, or service accounts exposed or overprivileged.
- Webhooks, queues, integrations, or callbacks accepting inputs from untrusted sources.
- Workloads, control planes, or management interfaces reachable from inappropriate network zones.

An exposure does not necessarily mean exploitation has occurred. The runbook must distinguish misconfiguration findings, unauthorized access indicators, and confirmed compromise evidence to select the proportionate response.

## 2. Objectives and Operating Principles

The primary objectives are reducing asset reachability, limiting impact, and enabling investigation. Every step must serve a clear goal:

1. Verify the alert and accurately identify the asset.
2. Determine actual exposure, scope, and potentially affected data.
3. Assess urgency and decide on containment.
4. Preserve essential evidence before or during changes.
5. Coordinate service owners, security, SRE, cloud/platform, and stakeholders.
6. Remediate the root cause and verify effective configuration.
7. Perform controlled recovery, monitor, and close the incident.

Operating principles to uphold:

- Operate strictly under organization-approved runbooks and response authorities.
- Verify asset ID, account, region, environment, and owner before applying changes.
- Prefer containment with minimal blast radius, verifiable impact, and rollback capability.
- Never delay urgent containment during active threats; capture minimum viable evidence in parallel.
- Never delete logs, snapshots, or suspected compromised resources to "clean up" before investigation.
- Never publish or paste secrets, tokens, or personal data into tickets or standard chat channels.
- Record timestamps, operators, approvals, before/after configurations, and outcomes.

## 3. Scope and Runbook Triggers

Runbooks can be triggered by SIEM alerts, CSPM/CNAPP findings, WAFs, vulnerability scanners, cloud audit events, bug reports, threat intelligence, or user reports.

Typical triggers:

- Public access enabled on a resource intended to be private.
- Management listener or internal API appearing on the Internet.
- New DNS record, certificate, or endpoint lacking a change record.
- Credentials exposed in repositories, logs, tickets, or artifacts.
- Unexpected expansion of IAM permissions or trust policies.
- Anomalous data access or egress traffic from sensitive assets.
- Signs of active exploitation or targeted probing on an endpoint.
- Telemetry indicating a critical control was disabled or bypassed.

Before executing actions, record:

- Incident ID, detection timestamp, and alert source.
- Asset ID, service, hostname, IP, port, resource ID, account/project, and region.
- Environment, owner, criticality, and data classification.
- Exposure type, access source, principals, and relevant policies.
- Any change record or exception that might explain the configuration.
- Initial evidence, confidence, and unresolved unknowns.

If the asset lacks a clear owner or may belong to a customer or vendor, restrict activities to passive verification and escalate to confirm ownership, handling authority, and contractual scope.

## 4. Roles and Responsibilities

| Role | Incident Responsibilities |
|---|---|
| Incident commander | Coordinate, set priorities, decide escalation, and log decisions |
| Security/on-call | Triage alerts, analyze threats, recommend containment, preserve evidence |
| Service owner | Confirm functionality, dependencies, user impact, and recovery plans |
| Cloud/platform/network | Execute policy, route, listener, resource, or workload changes per authority |
| IAM owner | Handle principals, roles, tokens, keys, certificates, and trust relationships |
| SRE/operations | Monitor availability, telemetry, rollout, rollback, and on-call support |
| Data owner/privacy | Assess exposed data, notification obligations, and retention |
| Legal/compliance/vendor contact | Advise on contractual/legal duties and coordinate with vendors as needed |

For minor incidents, one person may hold multiple roles if policy permits. High-impact or irreversible actions require authorized approvers per the delegation of authority matrix.

## 5. Severity Classification

Classify severity based on exposure, reachability, data, exploitation evidence, and blast radius. The table below is a reference framework; organizations should adapt it to internal policies.

| Level | Indicators | Recommended Response |
|---|---|---|
| Critical | Active exploitation; sensitive data or control plane accessed; privileged credentials compromised | Trigger incident response immediately, appoint incident commander, emergency containment, executive escalation |
| High | Public exposure of critical asset; broad privileges or sensitive data potentially accessed; scope incomplete | Prioritize immediate handling, inspect access logs, contain within emergency window |
| Medium | Limited exposure with compensating controls and no unauthorized access observed | Assign owner, set short deadline, track and verify remediation |
| Low | Non-sensitive exposure, narrow scope, no actual reachability, or already controlled | Log finding, resolve via change/vulnerability process, review on schedule |

When evidence is lacking on a high-sensitivity asset, never default to low severity. Document uncertainty and adopt a cautious response tier until better data arrives.

## 6. Overall Handling Workflow

```mermaid
flowchart TD
    A[Exposure alert / report] --> B[Open incident and identify asset]
    B --> C[Validate exposure and scope]
    C --> D[Classify severity and assign roles]
    D --> E[Preserve initial evidence]
    E --> F[Choose and apply containment]
    F --> G[Verify exposure is restricted]
    G --> H{Unauthorized access or compromise?}
    H -->|Yes| I[Expand incident investigation]
    H -->|No / not found| J[Remediate root cause]
    I --> J
    J --> K[Retest and controlled recovery]
    K --> L[Monitor, document and close]
```

Detailed steps:

1. Receive alert and open incident record.
2. Verify asset, owner, environment, and exposure.
3. Determine affected scope, data, principals, and dependencies.
4. Classify severity; appoint incident commander and responders.
5. Capture initial evidence provided it does not delay urgent containment.
6. Select containment measures and record approvals.
7. Apply changes and verify enforcement from relevant access zones.
8. Investigate unauthorized access, persistence, or data exposure if indicators exist.
9. Fix root cause, update source configurations, and retest.
10. Perform controlled recovery, monitor, and close incident once criteria are met.

## 7. Step 1 — Triage and Exposure Verification

Triage establishes whether the alert reflects real exposure and which asset is impacted. Check:

- Resource ID and runtime state in the exact account, project, subscription, and region.
- DNS records, hostnames, public/private IPs, listeners, routes, gateways, and effective policies.
- Reachable principals or sources: anonymous, user, partner, workload, or admin.
- Data types or functionality behind the entry point.
- Recent change records, deployments, exceptions, and actors.
- Access logs, audit events, WAF events, flow logs, and relevant telemetry.
- Exposure start time, discovery time, and current state.

Compare desired state against effective state. An IaC file may declare `private` while runtime policy permits `public`; a scanner may report a false positive due to a CDN or proxy. If data is insufficient, keep status as "under investigation" and execute only safe actions within granted authority.

## 8. Step 2 — Determining Scope and Blast Radius

List potentially impacted assets, flows, and principals:

- Endpoints, IPs, hostnames, ports, routes, API versions, and regions.
- Accounts, tenants, databases, buckets, objects, queues, and backups.
- Service accounts, IAM roles, OAuth clients, tokens, certificates, and secrets.
- Workloads, clusters, nodes, containers, serverless functions, and deployment pipelines.
- Partners, vendors, customers, or shared systems.
- Dependent services, batch jobs, webhooks, event consumers, and scheduled tasks.

Assess data potentially read, altered, or exfiltrated. Inspect logs spanning the exposure window; explicitly note retention limits and telemetry gaps. Never conclude "no access occurred" if logs are missing or omit parts of the entry path.

## 9. Step 3 — Preserving Evidence

Prior to altering configurations, save necessary evidence if circumstances allow:

- Incident ID, timezone-aware timestamps, and detection source.
- Resource ID, account, region, hostname, IP, port, and exposure configuration.
- Before/after policies, security groups, firewall rules, routes, DNS, and gateway mappings.
- Audit logs, access logs, WAF events, flow logs, identity events, and request/trace IDs.
- Principals, sessions, roles, grant timestamps, and credential metadata; never record secret values.
- Forensic snapshots or copies per approved procedures, with hashes and chain of custody as needed.
- Operator, commands/change IDs, approvals, and containment timestamps.

Never delete suspected compromised instances, buckets, images, logs, or snapshots before assessing forensic needs. When immediate isolation is necessary, prefer controlled network or access-policy changes while preserving investigative artifacts. Protect evidence from alteration/deletion and restrict access.

## 10. Step 4 — Selecting Containment Measures

Select actions matching the exposure type, urgency, and dependencies. Prefer the narrowest measure sufficient to block the exposure path.

| Exposure Type | Containment Options to Consider | Post-Action Checks |
|---|---|---|
| Unnecessary public API/route | Disable route, restrict methods, or enforce gateway/WAF policy | Direct origin, other routes/versions, IPv4/IPv6, and cache |
| Open admin/debug endpoint | Remove from public listener, restrict to approved management paths | DNS, proxy, direct origin, sessions, and MFA |
| Public storage/database | Disable public access, tighten ACL/policy, or restrict principals | Inherited policies, signed URLs, replicas, snapshots, access logs |
| Misconfigured firewall/security group | Narrow sources, destinations, ports, and protocols | Host rules, NAT, load balancers, routes, and policies across all instances |
| Exposed credential/secret | Revoke/rotate keys, tokens, certificates, and related sessions | Legitimate consumers, refresh tokens, trusts, and subsequent usage |
| Suspected compromised workload | Network isolate, restrict egress, or quarantine | Shared nodes, service identities, metadata access, persistence |
| Abused webhook/integration | Pause subscription, verify signatures, or block bad sources | Retries, replays, queue backlogs, and generated side effects |
| Dangling DNS/legacy endpoint | Remove or update records in safe order | Authoritative DNS, resolver caches, and resource claimability |

Do not shut down an entire service if disabling a single route or rule suffices for containment. Conversely, if multiple bypass paths exist or compromise is spreading, isolate more broadly per incident commander and owner decisions. For shared assets, assess impacts prior to deleting or altering policies.

## 11. Step 5 — Executing Containment and Recording Changes

Before applying, confirm:

- Exact asset, environment, and target scope.
- Operator authority and proper approver sign-off.
- Reviewed dependencies and business impacts.
- Essential evidence preserved to the extent feasible.
- Rollback plan or restoration criteria prepared.

Execute via the control plane or organization-approved change workflow. Record before/after configs, operator, timestamps, change IDs, commands or actions, results, and errors. If an action fails or causes unintended impact, halt subsequent steps and escalate.

For credentials, identify all consumers prior to revocation if conditions allow. If a credential is actively abused, prioritize revocation per emergency playbooks and transition legitimate consumers to new credentials. Never record new secrets inside incident tickets.

## 12. Step 6 — Verifying Containment

Never consider containment successful merely because a configuration call returned success. Verify effectiveness from the access source's perspective:

1. Probe from the Internet or unauthorized zone; confirm endpoint is blocked.
2. Check secondary hostnames, direct origins, IPv4, IPv6, proxies, CDNs, and alternate routes.
3. Re-read effective policies across cloud, gateway, host, or platform.
4. Confirm public access, listeners, firewalls, and routes updated across all relevant instances/regions.
5. Test revoked credentials/tokens in an appropriate test setting; verify rejection.
6. Confirm isolated workloads cannot connect outside permitted boundaries.
7. Verify logging, alerting, and telemetry remain operational post-containment.
8. Monitor new requests, retries, DNS queries, and failover traffic.
9. Confirm remaining legitimate functions operate or document acceptable impact.

Record each check's outcome, test source, timestamp, request ID, and redacted evidence. If any path remains reachable, continue containment and update scope.

## 13. Step 7 — Investigating Access and Impacted Data

If unauthorized access is indicated, expand into full incident response investigation:

- Establish exposure start and end timestamps.
- Identify requests, sessions, principals, source IPs, user agents, object IDs, and actions.
- Determine which data may have been viewed, downloaded, modified, or deleted.
- Inspect for privilege escalation, lateral movement, persistence, and credential reuse.
- Correlate logs across gateway, application, identity, database, storage, and network.
- Preserve evidence and assign confidence levels to conclusions.
- Evaluate notification obligations to customers, partners, regulators, or authorities per legal procedures.

Never assert data was stolen solely from a single anomalous hit. Distinguish "potentially reachable," "accessed," "read/exported," and "confirmed exfiltrated." Explicitly state gaps unverifiable due to missing logs or insufficient retention.

## 14. Step 8 — Remediating Root Cause

Containment reduces immediate risk; remediation fixes why the exposure arose. Common root causes:

- IaC or templates defaulting to public access.
- Change reviews failing to catch new routes, listeners, or permissions.
- Overly broad IAM roles or trust policies lacking principal restrictions.
- Gateways failing to block direct origins or legacy API versions.
- DNS records left behind after decommissioning.
- Secrets committed to repositories, images, logs, or tickets.
- Deployment pipelines reapplying flawed configurations.
- Inventories lacking owners or lifecycle updates.
- Monitoring missing change coverage or suffering telemetry drops.

Fixes may include patching IaC, narrowing privileges, updating API authorization, rotating secrets, adding policy guardrails, improving reviews, and adding detections. Attach owners, deadlines, acceptance criteria, and test cases to every action. Audit sibling environments and assets sharing the same templates or dependencies to prevent repeat issues.

## 15. Step 9 — Controlled Recovery

Restore functionality only when:

- Root cause is fixed or approved compensating controls are active.
- Retesting confirms exposure is eliminated and bypass paths checked.
- Associated credentials, roles, certificates, and sessions are secure.
- Data, backups, and dependent systems are verified.
- Monitoring, alerts, on-call, and runbooks are ready.
- Service owner, security, and approvers consent per policy.

Roll out recovery in stages, restrict access sources, monitor health, and keep rollback ready. Never re-open endpoints purely due to operational pressure while causes or risks remain unclear. If temporary exposure must persist, log an exception with residual risk, owner, compensating controls, and expiration date.

## 16. Communication and Incident Record Management

The incident commander coordinates stakeholder updates per severity and policy. An operational update should state:

- Incident ID, timestamps, and affected assets.
- Verified exposure and remaining unknowns.
- Applied containment, current status, and service impact.
- Ongoing actions, owners, and next update milestone.
- Guidance for affected users or operations teams.
- Escalation triggers and communication channels.

Avoid sharing sensitive hostnames, personal data, tokens, or exploitation details beyond need-to-know. External or customer notifications must be issued by authorized roles per legal/communications procedures. Record decisions, timestamps, and approvers in the incident record.

## 17. Example Runbook: Publicly Exposed Storage

A cloud alert flags a production bucket whose policy allows anonymous read. The bucket may hold customer documents and scheduled exports.

**Triage:** confirm account, region, bucket ID, owner, effective policy, and modification timestamp. Locate change record, actor, and alert source. Inspect storage access logs, audit events, inventory, and data classification.

**Severity:** classify High or Critical depending on data type, reachability, and actual access evidence. Appoint incident commander and data owner.

**Evidence:** preserve current policy, audit events, access logs, object metadata, and timestamps. Do not bulk-download data to "check"; rely on metadata and approved samples.

**Containment:** disable anonymous/public access or apply policy restricted to approved principals. Verify inherited policies, ACLs, signed URLs, replicas, and equivalent endpoints.

**Verification:** test anonymous access against an appropriate test object; inspect effective policy and fresh logs. Confirm legitimate apps retain access via workload identities.

**Remediation:** fix IaC/templates, add guardrails blocking public buckets, audit sibling buckets, and alert on public access changes.

**Closure:** data owner and security confirm scope, evidence, notification duties, retests, and open action items. Monitor subsequently to ensure policy is not reverted.

Example operational checklist:

```text
incident_id: IR-EXPOSURE-2026-014
asset: production-customer-export-bucket
exposure: anonymous-read-enabled
severity: high
owner: data-platform-oncall

triage:
  - verify_account_region_resource: complete
  - confirm_effective_policy: complete
  - identify_data_classification: complete
  - review_change_and_access_logs: in_progress

evidence:
  - policy_snapshot: preserved
  - cloud_audit_events: preserved
  - storage_access_logs: preserved

containment:
  - disable_anonymous_access: approved
  - check_acl_and_replica: pending

verification:
  - anonymous_access_test: pending
  - workload_access_test: pending
  - new_access_log_review: pending

remediation:
  - fix_iac_template: assigned
  - add_public_access_guardrail: assigned
  - review_similar_buckets: assigned

closure:
  - data_owner_signoff: pending
  - security_retest: pending
  - incident_review: pending
```

This illustrates structure. Statuses must reflect actual outcomes; never mark `complete` without evidence.

## 18. Incident Closure Criteria and Post-Incident Review

Close an incident only when:

- Exposure has been eliminated or bounded per authorized decision.
- Equivalent access paths and bypasses have been checked.
- Affected asset and data scope assessed, noting investigation limits.
- Evidence, timeline, decisions, and changes preserved.
- Remediation and retests have results; open actions have owners and deadlines.
- Any risk acceptance/exception holds approver, scope, expiry, and review triggers.
- Monitoring and alerts tested post-recovery.
- Stakeholders notified per procedure.

Post-incident reviews must answer: why the exposure arose, why it was not caught earlier, which controls failed, whether containment worked, which data was missing, and which changes prevent recurrence. Focus on process, design, and control improvements without dropping owner accountability and action deadlines.

## 19. Testing the Runbook

Runbooks should be tested periodically via tabletop or safe simulation exercises:

1. Create a mock new public endpoint finding in a lab and verify incident creation.
2. Simulate a misconfigured public storage policy and confirm the right owner receives alerts.
3. Simulate an exposed credential; test revocation, rotation, and session invalidation.
4. Simulate a shared asset to practice dependency assessment prior to containment.
5. Simulate a missing log source to practice handling uncertainty and evidence gaps.
6. Verify who holds approval authority versus emergency execution authority.
7. Verify communication trees, on-call escalation, and incident records.
8. Execute post-containment retests and check bypass paths.
9. Rehearse phased recovery and rollback.
10. Measure time to detect, triage, contain, verify, and capture lessons learned.

Never conduct production-impacting drills without separate scope, approvals, notices, and stop conditions.

## 20. Exposure Handling Runbook Checklist

- [ ] Triggers, scope, and activation conditions defined.
- [ ] Asset ID, owner, environment, account, and region verified.
- [ ] Severity grounded in exposure, data, exploit evidence, and blast radius.
- [ ] Incident commander, technical owner, and emergency contacts designated.
- [ ] Dependencies, shared assets, and third parties evaluated.
- [ ] Initial evidence preserved with timestamps.
- [ ] Containment matches exposure type with approval and rollback conditions.
- [ ] Effective state verified post-containment.
- [ ] DNS, IPv4/IPv6, origin, secondary routes, and related credentials checked.
- [ ] Unauthorized access, affected data, and telemetry gaps investigated.
- [ ] Root cause assigned remediation owner, deadline, and retest criteria.
- [ ] Recovery approved, staged, and monitored.
- [ ] Incident record, communications, sign-off, and post-incident review completed.
- [ ] Runbook updated following drills or real incidents.

## Conclusion

An exposure handling runbook converts an exposure alert into an actionable, verifiable response workflow. The workflow must verify the right asset, assess scope and severity, preserve evidence, apply exposure-specific containment, investigate impacted data, fix root causes, and execute controlled recovery. Recording owners, approvals, retest outcomes, and post-incident lessons shrinks exposure windows and prevents recurring errors across the entire attack surface.
