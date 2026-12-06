# Ensuring On-Call Responders Have Required Access, Tools, and Devices

A service with solid runbooks and comprehensive dashboards can still go unsupported on time if the on-call engineer cannot log in, lacks log-viewing permissions, fails to receive alerts, or uses a workstation that violates security requirements. When an incident strikes after hours, seemingly minor obstacles—such as broken MFA, an expired VPN session, an unpatched laptop, missing production access, or inability to join an incident bridge—can significantly prolong recovery time.

Ensuring on-call readiness means verifying before a shift that the right person can reach the right systems using the right tools on a compliant, secure device, with fallback options if an access component fails. Access must match role and duties; devices must be managed, updated, and protected; tools must work and have owners; and fallback access paths must be tested. These checks should happen prior to shift handover, whenever personnel or permissions change, and during pre-production Operational Readiness Reviews (ORR).

In DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, on-call readiness is part of service operability: clear ownership, SLIs/SLOs and alerts with recipients, executable runbooks, and responders equipped to diagnose and act. The module’s goal is evaluating operational readiness ahead of production—from ownership, SLIs/SLOs, and capacity to alerting, runbooks, and incident handling. Simply provisioning an account or issuing a laptop does not prove readiness; you must verify the entire path from receiving an alert to accessing evidence and executing authorized actions.

## 1. Identifying On-Call Responder Needs

### 1.1. Start from On-Shift Duties

Access and tooling lists should derive from what the responder actually has to do, not from whatever products the organization happens to own. For each service, determine what the on-call engineer needs to:

- Receive paging alerts and acknowledge them.
- Open SLI/SLO dashboards, metrics, logs, and traces to determine impact scope.
- Access runbooks, dependency maps, deployment history, and change records.
- Join incident channels/bridges and update tickets or timelines.
- Inspect workload, queue, database, and dependency health.
- Execute approved mitigation actions such as rollback, scaling, pausing consumers, or shifting traffic.
- Page the right service owner, incident commander, security/platform team, or vendor.
- Hand over open incidents to the next shift.

Not every on-call responder needs permission to perform every action. Some tasks require only observation and escalation; write/delete actions or permission changes may require an approver or dedicated executor.

### 1.2. Build a Task–Permission–Tool Matrix

For each task, document required systems, least-privilege permissions, tools, devices, and backup support if an action cannot be performed.

| Task | Typical permissions needed | Tools | Fallback |
|---|---|---|---|
| Receive and acknowledge alerts | Receive notifications, update acknowledgement | Paging/on-call platform | Backup paging channel and escalation policy |
| Evaluate SLIs/SLOs | Read dashboards and query metrics | Monitoring/observability | Backup dashboard or saved read-only queries |
| Investigate failed requests | Read authorized logs/traces | Log search, tracing | Authorized teammate assisting with query by incident ID |
| Inspect deployments | Read release/change history | CI/CD, deployment console | Release owner or platform on-call |
| Inspect workloads | Read-only cluster/project access | Cloud console, orchestrator CLI | Backup bastion/managed workstation |
| Update incidents | Create/edit tickets, join bridge | Incident management, chat, video | Approved out-of-band communication channel |
| Execute mitigations | JIT role or runbook-authorized permissions | Deployment/feature flag/control plane | Alternate approver and executor |
| Shift handover | Read/write handoffs and incident timelines | On-call schedule, ticketing | Direct phone escalation path |

The matrix must reflect the actual organizational model. If a permission is not granted yet, specify who can grant it and the expected turnaround time; never force responders to invent workarounds past controls during a live incident.

### 1.3. Classify Permissions by Impact Level

Permissions can be categorized as:

- **Read-only:** view status, logs, traces, metrics, configurations, and change history.
- **Operational:** restart, pause/resume, scale, or run predefined operations.
- **Privileged:** modify IAM, network policies, database schemas/data, or the control plane.
- **Emergency:** emergency access governed by trigger, scope, expiry, audit, and post-use review.

Responders should receive least-privilege access for their role. Privileged/emergency access requires approval workflows, time bounds, and post-use review per organizational policy.

### 1.4. Define Coverage and Replacements

Each shift needs a primary and secondary responder or equivalent escalation path. Define covered services, time zones, holidays, response times, and replacements if primary cannot take a shift. Avoid letting a single individual hold exclusive access or knowledge for a critical system.

## 2. Managing Identity and Access

### 2.1. Individual, Traceable Identities

Each on-call engineer should use a verified individual identity tied to their organizational account and on-call group. Never share usernames/passwords, API tokens, or sessions among team members. Shared accounts destroy attribution of who accessed or modified systems.

Service accounts belong strictly to automation or targeted workloads with dedicated owners and lifecycles. Never use a service account as a human stand-in to bypass MFA or auditing.

### 2.2. Least Privilege and Role-Based Access

Separate roles by service, environment, and action type. For instance, an on-call engineer may read production metrics/logs while only modifying workloads after JIT approval. Access to sensitive data must also be scoped to need; viewing a dashboard does not imply exporting raw payloads.

Verify effective permissions including inherited permissions from groups, projects, accounts, namespaces, and policies. A role named `oncall-readonly` might still hold write rights if another binding is attached.

### 2.3. JIT Access and Time Bounds

For production-modifying permissions, prefer time-bound and task-bound grants. Requests should attach an incident/change ID, role, resource scope, justification, and expiration. Responders must know how to request access and the target approval SLA.

Do not grant permanent privileged access just because someone is on an on-call roster. When a shift ends or roles change, temporary grants must expire or be revoked. Emergency/break-glass workflows must have distinct triggers, auditing, and post-use reviews.

### 2.4. MFA and Authentication Methods

Before a shift, confirm the responder can complete MFA using an approved method. Backup MFA devices must be managed and stored securely; do not store the only factor on the same device that could be lost or broken.

For critical services, examine failure modes when the identity provider, MFA provider, or primary authenticator fails. Backup methods must be sufficiently independent, tightly scoped, and rehearsed—never turned into unmonitored bypass accounts.

### 2.5. Access Checks Before Shifts and After Changes

Before going on call, verify required applications and environments are accessible using the responder’s actual identity. After personnel, team, role, or policy changes, re-verify effective permissions. Do not assume access works just because a user sees a group name in a portal.

When access is missing, file a request to the IAM/service owner per process and document which tasks are blocked. If access cannot be provisioned in time, assign a qualified replacement and update the escalation path.

## 3. Preparing Workstations and Devices

### 3.1. Managed Devices

Responders must use laptops/workstations meeting the organization’s security baseline, for example:

- Supported OS with current security patches.
- Disk encryption enabled with automatic screen lock.
- Endpoint protection/EDR active and receiving current policies.
- Host firewall and endpoint security configured to standard.
- No standing local admin account unless necessary.
- Device management, inventory tracking, and remote lock/wipe enabled per policy.
- Browsers, terminals, and administrative tools kept up to date.

Never use an unmanaged personal device to access production out of convenience. If BYOD is permitted in specific cases, enforce approved profiles, MDM/EDR, containers, or access conditions.

### 3.2. Authentication Hardware and Accessories

Prepare security keys, MFA tokens, or backup authentication methods per policy. Check battery levels, connectivity, device clock accuracy, and fallback options if primary hardware fails.

For long shifts or remote coverage, account for power, chargers, and backup internet connections. These accessories do not replace security controls, yet they reduce the risk of a responder going dark due to equipment issues.

### 3.3. Device Health and Access Eligibility

Lost, suspected compromised, or non-compliant devices must be reported and remediated before resuming production access. Never disable EDR, disk encryption, or endpoint controls to run a diagnostic tool without an approved exception process.

If switching to a spare workstation, confirm it belongs to managed inventory, meets security configuration, holds valid certificates/identities, and is authorized for the target environment.

### 3.4. Protecting Local Data

Never store passwords, private keys, kubeconfigs, database dumps, or sensitive logs in unsecured downloads folders. Use approved secret managers and secure workspaces. When storing local evidence is necessary, follow encryption, access control, and retention policies, and purge temporary copies post-handover.

Never put credentials into shell history, scripts, command-line arguments, or tickets. Avoid pasting screenshots containing secrets or personal data into broad chat channels.

## 4. Ensuring Connectivity and Remote Access

### 4.1. Primary Network and Fallbacks

Remote responders must know how to connect securely to internal systems: VPN/ZTNA, bastions, managed browsers, or other approved methods. Check DNS, certificates, routes, and policies before a shift if tasks depend on them.

Network fallbacks may include an independent authorized connection, an alternate work location, or a backup responder on another network. Never use unsecured public Wi-Fi or personal tunnels to bypass network policy.

### 4.2. Bastions and Privileged Access Workstations

For sensitive administration, use a bastion or privileged access workstation (PAW) per security architecture. Access paths must enforce MFA, session controls, auditing, and network restrictions. Never store production private keys or credentials on unmanaged machines.

Verify bastion/PAW reachability when needed, but do not run test writes on production just to verify connectivity. Use dedicated test endpoints or approved read-only checks.

### 4.3. Checking Certificates, DNS, and Proxies

A responder with a valid account may still be blocked by expired certificates, bad DNS, proxy blocks, or changed routes. Runbooks should include connectivity troubleshooting across device, identity, network, and endpoint layers.

Never disable TLS verification or ignore certificate warnings to connect faster. If a certificate is broken, escalate to the certificate/network owner and use an approved fallback path.

### 4.4. Failure Modes of Primary Connectivity

Define how to communicate and connect if primary VPN, ZTNA, internal DNS, or bastions fail. Fallbacks should sit in a reasonably separate failure domain while preserving authentication and auditing. Document activation criteria, approvers, and how to return to the standard path after recovery.

## 5. Preparing Operational Tooling

### 5.1. Paging and On-Call Schedules

Responders must be able to view schedules, receive pages, acknowledge alerts, and escalate. Check:

- Primary/secondary schedules and accurate time zones.
- Notifications on primary device and backup channels.
- Escalation policies on unacknowledged pages.
- Quiet hours, overrides, and shift-handover rules.
- Handling of misrouted or ownerless alerts.

Do not verify notifications just by spotting an old message. Run an organization-approved test page or verification check and confirm who receives it.

### 5.2. Monitoring and Observability

Verify access and links to:

- SLI/SLO, error budget, and burn rate dashboards.
- Availability, error, latency, and saturation metrics.
- Properly authorized and redacted logs.
- Distributed traces and dependency maps.
- Queue depth, consumer lag, oldest message age, and DLQs.
- Infrastructure health, deployment revisions, and change events.

Verify dashboards show fresh data for the right environment and service. An empty dashboard may mean the service stopped emitting metrics, permissions are missing, or the observability pipeline is broken; responders must know how to tell the difference.

### 5.3. Incident Management and Communications

Responders need access to the incident platform to create/update incidents, log timelines, severities, impact, owners, and action items. They must know how to open an incident bridge, use backup communication channels, and reach key roles.

Chat channels are not the sole system of record for critical decisions. Timelines and decisions must be captured in the designated incident/ticketing system for handover and auditing.

### 5.4. Runbooks and Knowledge Base

Runbooks must be linked from alerts or dashboards, have versions/owners, and specify diagnostic steps, stop conditions, authorized actions, verification, and escalation. Check read access before shifts; if write access is required, grant only when duties demand it.

Never keep critical steps exclusively in personal bookmarks or one person’s chat history. Links must live in a shared, maintained repository.

### 5.5. Deployment and Configuration Tools

Responders may need to inspect release history, deployment status, feature flags, config versions, and rollback status. Separate read permissions from modification permissions. If a rollback requires approval, the runbook must name the approver and contact method.

Do not store long-lived CI/CD tokens or cloud credentials locally. Use SSO/federated identity or short-lived platform credentials.

### 5.6. Data and Dependency Tools

Identify read-only access paths to databases, caches, brokers, object storage, and vendor APIs. For sensitive data, provide restricted views or query roles. Write operations require separate permissions and runbook approvals.

Prepare provider status pages, quota dashboards, support case workflows, and relevant contracts/SLAs when external dependencies affect the service. Document who is authorized to open support cases and what data may be shared.

## 6. Pre-Shift Readiness Checks

### 6.1. Pre-Shift Access Check

Before taking a shift, responders walk through an agreed checklist:

1. Device meets baseline, power/battery and connectivity are ready.
2. Log in with corporate identity and complete MFA.
3. Open paging tool, check schedule, and verify notification path.
4. Open SLI/SLO dashboards and confirm fresh data.
5. Open log/trace search and confirm appropriate query access.
6. Open runbooks, service catalog, dependency map, and change history.
7. Access incident platform, chat/bridge, and escalation contacts.
8. Verify role read-only/operational permissions and JIT workflow for elevated rights.
9. Confirm secondary responder and fallback plans if a tool goes down.

Checks must be lightweight enough to perform consistently while covering essential access paths. Never run production-mutating commands just to “test permissions.”

### 6.2. Recording Results and Exceptions

Mark each item `PASS`, `DEGRADED`, or `BLOCKED`, along with timestamp, verifier, and remediation. If a secondary tool is down with a tested fallback, `DEGRADED` may be logged with an owner and fix deadline. If essential paging, permissions, or connectivity are missing with no fallback, the shift should not be deemed ready.

### 6.3. Never Share Credentials During Handover

Handovers only record which systems were checked, which permissions are missing, and pending requests. Never include passwords, tokens, recovery codes, or private keys. Incoming responders authenticate using their own identities.

## 7. Readiness Matrix and Shift-Blocking Criteria

| Category | PASS when | DEGRADED when | BLOCKED when |
|---|---|---|---|
| Identity/MFA | Identity and MFA work | Secondary method works, follow-up needed | Cannot authenticate or identity unclear |
| Paging | Test page received and acknowledged | Primary channel fails, fallback tested | No reliable alert delivery path |
| Observability | Required dashboards/logs/traces accessible | Secondary source down, alternate available | Cannot assess service health |
| Runbooks | Correct version opens and has owner | Section needs update, SME available | No guidance for essential actions |
| Production access | Scoped permissions verified | JIT approval needed, approver/fallback ready | Missing minimum access with no alternate executor |
| Device | Device meets baseline | Compliant spare device ready | Unmanaged or insecure device |
| Network | Primary access path works | Primary down, fallback tested | No secure connectivity path |
| Incident communication | Bridge/channels and escalation work | Controlled secondary channel used | Cannot reach incident commander/owner |

Shift go/no-go decisions follow organizational policy and service criticality. If a `BLOCKED` item impairs alert receipt, impact assessment, or essential duties, reassign the shift to a qualified responder or activate alternate coverage.

## 8. Fallbacks When Tools or Devices Are Unavailable

### 8.1. Primary Device Lost or Broken

Report per process, revoke sessions/credentials tied to a lost or suspected compromised device, switch to a managed spare device, and re-verify MFA. Never log into production from an untrusted personal machine to save time.

### 8.2. MFA or Identity Provider Outage

Use the approved backup method, verify identity, and log a related incident. If emergency access is needed, adhere to triggers, scope, expiry, and auditing. Never send MFA codes or recovery codes over chat.

### 8.3. VPN, ZTNA, or Bastion Outage

Check connectivity service status and notify the platform/network owner. Switch to an approved fallback path if eligible. Never disable TLS checks, open arbitrary firewall rules, or use personal tunnels.

### 8.4. Paging Platform Outage

Activate the backup paging/phone tree per escalation policy. Record affected alerts, active primary/secondary holders, and paging restoration time. Post-incident, ensure no queued notifications were lost or flooded uncontrollably.

### 8.5. Observability Backend Outage

Check telemetry pipeline health and rely on prepared backup signals such as health probes, application status endpoints, or provider telemetry. Document confidence levels and data blind spots. Never conclude a service is healthy simply because dashboards show no errors while monitoring itself is dropping data.

### 8.6. Incident Channel or Video Bridge Outage

Use the backup communication channel and record decisions in the incident system once restored. Verify participants, roles, and data classification compliance for shared details.

## 9. Handover Between Shifts

### 9.1. Handover Content

Handovers must state:

- Service, shift, primary/secondary, and transition time.
- Open incidents, severities, impacts, and current statuses.
- Acknowledged alerts, pending alerts, and triggered escalations.
- Key evidence, timelines, and hypotheses under test.
- Actions executed, active JIT grants, and their expiration times.
- Degraded tools/devices/networks and active fallbacks.
- Decisions awaiting owner or approver confirmation.
- Next steps, owners, and deadlines.

### 9.2. Recipient Confirmation

The incoming responder must confirm shift receipt, access to incident records, and understanding of open issues. Do not treat sending a handover message as complete until the recipient acknowledges per process.

### 9.3. Revoking Access When Leaving Rotation

When a responder leaves the rotation or changes teams, revoke unnecessary on-call/JIT permissions, remove group memberships, and terminate sessions per policy. Confirm the incoming replacement holds access before altering coverage to avoid support gaps.

## 10. Lifecycle Management for Access, Tools, and Devices

### 10.1. Onboarding

Before adding someone to an on-call schedule, complete training, confirm roles, provision access, prepare devices, and conduct a supervised access check. New responders must know how to receive alerts, open incidents, read dashboards, locate runbooks, and escalate.

### 10.2. Role or Service Scope Changes

When adding new services, regions, or responsibilities, update the task/permission/tool matrix. Confirm new permissions do not inadvertently extend to unrelated systems. Re-test dashboards, runbooks, and escalation contacts.

### 10.3. Offboarding and Extended Leave

When a user leaves the organization or exits on-call, revoke permissions, sessions, tokens, and devices per process. Update schedules, groups, distribution lists, and contacts. Audit personal credentials or keys created during on-call service.

### 10.4. Hardware and Accessory Inventory

Maintain an inventory of primary devices, spares, security keys, and essential accessories. Track owners, condition, OS versions, last patch dates, and replacement schedules. Spare devices must be tested periodically; a laptop sitting in a cabinet for months may have a dead battery, expired certificates, or failed baseline compliance.

### 10.5. Periodic Access Reviews

Reconcile on-call rosters against actual groups and roles. Detect leftover permissions, overly broad roles, orphaned accounts, and unrevoked emergency grants. Review according to service criticality and organizational changes, not merely on a fixed calendar.

## 11. Example: Shift Preparation for Order API

Assume Order API runs production in two regions, depending on a database, message broker, and payment provider. On-call responders must receive alerts on success rate, p95 latency, queue lag, and payment failures; inspect logs/traces; view deployments; and execute approved mitigations.

**Access:** the responder uses an individual identity with MFA. They hold read access to dashboards, redacted logs, traces, deployment history, and queue metrics. Restart/scale rights are scoped to a namespace-limited role; rollbacks or network policy changes require incident-linked JIT approval.

**Device:** managed laptop with active disk encryption and EDR, patched OS, and security key on hand. A tested spare workstation is available if the primary fails.

**Tools:** test page delivered to primary/secondary devices; SLI/SLO dashboards show fresh data in both regions; log/trace queries work; rollback and queue backlog runbooks open; incident platform and bridge are reachable.

**Connectivity:** primary VPN/ZTNA and bastion verified. Network fallback and platform/network contacts are listed in the runbook. No kubeconfigs or long-lived cloud tokens reside on the laptop.

**Pre-shift check:** the responder records `PASS` for identity, paging, observability, runbooks, incident communication, and device. JIT rights are not standing; the responder confirms an approver is on call within policy response times. If no approver is available, the shift must have a confirmed alternate executor or escalation path.

**Fallback scenario:** if the payment provider slows down while the logging backend is also degraded, the responder uses provider status, service metrics, and available trace sampling to bound scope; opens an incident, pages the payment owner, and notes evidence limitations. If traffic shifting requires special privileges, they trigger the approval/JIT path instead of using shared credentials.

This example shows readiness goes beyond logging into Order API. Responders must verify alerting, evidence, coordination tooling, devices, and reachability of owners.

## 12. Evidence for Operational Readiness Review

| Area | Evidence to prepare | Verification method |
|---|---|---|
| On-call coverage | Primary/secondary schedule, time zones, escalation, and owners | After-hours alert tabletop and recipient check |
| Access matrix | Roles, resource scopes, actions, and environments | Effective permission check via representative identity |
| Identity/MFA | SSO, MFA, recovery/fallback policy | Test login and approved backup authentication |
| JIT/emergency | Approval path, grant expiry, and audit | Test workflow in representative environment and verify revocation |
| Device baseline | Inventory, OS patches, encryption, EDR, and lock policy | Check compliance status of on-call devices |
| Network | VPN/ZTNA, bastion, DNS, certificates, and fallback | Connect from managed device and drill primary-path failure |
| Paging | Notification routes, acknowledgement, and escalation | Send test page and verify primary/secondary delivery |
| Observability | SLI/SLO dashboards, logs, traces, and alert access | Responder opens and queries fresh data |
| Operational tools | Incident platform, deployment, feature flags, dependency consoles | Test read-only path and JIT approval for write actions |
| Runbooks/contacts | Runbook versions, owners, escalation contacts, provider support | Non-author executes tabletop |
| Handoff | Handoff template, incident ownership, active grant tracking | Simulate shift handover during an open incident |
| Lifecycle | Onboarding, offboarding, device return, access review | Walkthrough process with a simulated role change |

### 12.1. Readiness Criteria

A responder can be considered ready when:

- Schedules, primary/secondary, service owners, and escalation paths are clear.
- Individual identity, MFA, and required permissions are practically verified.
- Production access follows least privilege; write/privileged rights use JIT or proper approvals.
- Devices meet security baselines and spares exist.
- Secure connectivity and fallbacks are tested.
- Paging, SLI/SLO dashboards, logs/traces, and incident platform operate properly.
- Runbooks and contact lists are current, accessible, and owned.
- The responder knows how to open incidents, log timelines, escalate, and hand over.
- Procedures exist for identity, network, paging, or observability outages.
- Access, devices, and tools are reviewed at onboarding, role changes, and offboarding.
- Check evidence is logged and `BLOCKED` items are resolved before taking shift.

If someone holds an account yet cannot receive pages, access evidence, or use a secure device, they are not ready for solo on-call duty.

## 13. Pre-Shift Readiness Checklist

### Identity and Access

- [ ] Personal identity and MFA work.
- [ ] Read permissions exist for required dashboards, logs, traces, and runbooks.
- [ ] Appropriate visibility exists for deployment, queue, and dependency status.
- [ ] Responder knows how to request JIT/privileged access and approver is on call.
- [ ] Emergency path and fallback identities are known, with no secrets stored in docs.

### Devices and Connectivity

- [ ] Device is managed, OS supported and patched.
- [ ] Disk encryption, screen lock, and endpoint protection are active.
- [ ] Security key/MFA backup is ready per policy.
- [ ] VPN/ZTNA, bastion, DNS, and certificates work.
- [ ] Approved backup device or network path is available.
- [ ] No production credentials are stored locally outside approved mechanisms.

### Tools and Coverage

- [ ] Test page to primary/secondary succeeds.
- [ ] SLI/SLO dashboards show fresh data for the right service/environment.
- [ ] Log/trace search works with proper authorization.
- [ ] Incident platform, bridge, and backup channels are accessible.
- [ ] Runbooks, dependency maps, change history, and contact lists open properly.
- [ ] Replacement responder and escalation path are confirmed.

### Handover and Exceptions

- [ ] Open incidents and action items are handed over.
- [ ] Active JIT grants have clear owners and expiries.
- [ ] Degraded tools/devices have fallbacks, owners, and fix deadlines.
- [ ] `BLOCKED` items are reassigned to qualified personnel or alternate coverage.
- [ ] Handover is acknowledged by the incoming responder.

## 14. Common Mistakes

**Checking only whether an account exists.** An account may lack roles, MFA, or data permissions. Test with the real identity against actual tasks.

**Granting standing admin rights to every responder.** Increases blast radius and stale privilege. Separate read-only, operational, and privileged access; use JIT for risky actions.

**Skipping paging tests.** Schedules may look right while notifications are muted or misrouted. Test notifications and escalation per process.

**Using unmanaged personal devices.** Risks exposing credentials and evidence. Use compliant devices or approved fallbacks.

**Failing to prepare for IdP/VPN outages.** These outages themselves cause incidents. Design and drill audited fallback paths.

**Using personal bookmarks instead of shared runbooks.** Links rot or remain private to one person. Store them in an owned, versioned knowledge base.

**Leaving credentials in shell history or tickets.** Creates uncontrolled copies. Use secret managers, federated identity, and redaction.

**Checking only if a dashboard loads.** Dashboards can be stale or point to the wrong environment. Verify timestamps and live data.

**Overlooking replacements.** Primary can lose connectivity or go silent. Verify secondary and escalation paths.

**Not revoking access after leaving on-call.** Old permissions linger across role shifts. Integrate access removal with offboarding and reviews.

## 15. Sustaining Readiness Over the Service Lifecycle

On-call readiness evolves alongside personnel, architecture, tooling, and security policies. Whenever adding regions, databases, brokers, providers, or operational procedures, update the permission/tool matrix and runbooks. When changing paging platforms, IdPs, MFA, VPNs, bastions, or observability backends, re-test access paths and fallbacks before broad rollout.

Periodically drill a full on-call sequence: receive page, identify service/impact, open dashboards, query logs/traces, follow runbooks, open an incident, engage owners, and hand off. Drill outages of primary devices, identity providers, networks, and paging platforms too. Record completion times, blocked steps, and evidence rather than merely checking “attended.”

The service owner defines duties and required service permissions; the on-call manager maintains coverage and readiness checks; IAM/security owners govern identity, MFA, JIT, and audits; endpoint/network/platform owners maintain devices, connectivity, and infrastructure tooling; and observability/incident tooling owners keep dashboards, logs, traces, paging, and incident platforms running. All owners and backup contacts must appear in handover records.

Responders are ready when they can receive alerts, determine impact, access evidence, follow runbooks, and contact the right people from a secure device. Testing permissions, tools, devices, and fallbacks as an end-to-end chain shortens response startup and prevents minor access snags from extending production incidents.
