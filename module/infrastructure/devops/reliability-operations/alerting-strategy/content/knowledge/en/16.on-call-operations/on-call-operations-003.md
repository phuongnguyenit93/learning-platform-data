# Setting Up Required Access and Tools Before Going On Call

On-call responders can only act fast when they are already logged into the required systems, know where to find the right data, and hold permissions for their assigned tasks. Discovering a production alert only to be locked out of dashboards, logs, or team contacts lengthens incident recovery. Conversely, granting overly broad permissions or relying on shared accounts creates security risks and breaks auditability during incidents.

In `DEVOPS_ALERTING_STRATEGY`, pre-shift readiness is part of alerting system reliability. Responders must verify their identity, devices, network, permissions, observability tools, communication channels, and runbooks before taking on-call duty. The goal is to hold sufficient access to execute responsibilities, know how to request emergency privileges when needed, and keep every action auditable.

## 1. Why Prepare Before Going On Call

Access is typically governed across multiple systems and teams: identity providers, cloud platforms, Kubernetes clusters, logging, tracing, paging, incident management, secret stores, and internal documentation. An account might authenticate cleanly yet still lack permissions on a specific data source, project, or environment.

Waiting until an incident strikes to check access exposes responders to:

- Broken MFA or a dead/offline authenticator device.
- Expired VPN access, endpoint posture checks, or client certificates.
- Missing membership in the right on-call group or expired production access.
- Ability to view dashboards without permission to query logs, traces, or deployment history.
- Inability to open runbooks, service catalogs, or incident channels.
- Not knowing how to request temporary access, forcing delays while user impact grows.
- Missing CLI versions, contexts, or plugins, causing diagnostic commands to fail.

Being on-call-ready does not mean giving everyone admin access. It means every role has the exact minimum privilege set granted and verified, backed by a rehearsed and approved emergency elevation workflow.

## 2. Defining Responsibility Scope and Permission Matrix

Before your shift, confirm which services, environments, regions, and incident types you cover. Based on that scope, build a matching tool and permission matrix.

| System Category | On-Call Purpose | Typical Permissions Needed |
| --- | --- | --- |
| SSO / Identity provider | Log in and verify identity | Active individual account, working MFA, assigned to proper on-call group |
| Paging / On-call | Receive pages, acknowledge, and escalate | View schedule, receive notifications, acknowledge/assign incidents by role |
| Incident management | Track status, owner, timeline, and updates | Create/update incidents, add responders, record role-based notes |
| Metrics / dashboards | Check SLIs, SLOs, burn rates, traffic, and resources | Read dashboards and query in-scope data sources |
| Logs / traces | Investigate errors and request paths | Query permitted data filtered by service/region/time range |
| Deployment / CI/CD | Inspect recent changes and rollout status | Read deploy, build, release history, and pipeline state |
| Cloud / Kubernetes | Inspect workloads and infrastructure state | Read access by namespace/project; write access only when role authorizes |
| Secrets / configuration | Verify config and dependencies | Read metadata or JIT-approved secrets; no access to unrelated secrets |
| Runbooks / service catalog | Find owners, dependencies, and procedures | Read docs, dashboard links, and escalation contacts |
| Chat / bridge / voice | Coordinate with relevant teams | Join designated channels, start bridges, or initiate calls per policy |

The matrix should specify who owns granting each permission, how to request it, expiration windows, environments, and verification steps. If a privilege is needed only for specific incident types, mark it as Just-in-Time (JIT) rather than standing access.

## 3. Individual Identity, SSO, and MFA

Every responder must use an individual named account. Never use shared team accounts, borrow a colleague's session, or send passwords or MFA codes over chat.

Before your shift, confirm:

- Your corporate account is active and not nearing expiration.
- You can sign into SSO from the exact device and network you will use on call.
- MFA is enrolled with an organization-approved method and a valid backup method exists in case your primary device fails.
- Security keys, authenticators, or hardware tokens are charged and have accurate system clocks.
- Recovery methods are stored per security policy—not in public notes or on the same easily lost device.
- Required on-call permission groups are assigned and synced to downstream applications.
- Session timeouts, re-authentication intervals, and trusted-device rules are clear.

Test signing into core systems before the shift starts, without sharing cookies, access tokens, MFA enrollment QR codes, or recovery codes. If MFA fails, contact the helpdesk or identity team via defined channels. Never attempt to bypass MFA or use someone else's credentials for speed.

## 4. Least Privilege and Just-in-Time Access

Least privilege means responders only hold permissions needed for their duties within an approved scope. Read access is usually sufficient for initial incident triage; production write permissions should be used only with proper justification, role authorization, and approval.

A structured permission model can separate:

- **Standing read-only:** view dashboards, metrics, logs/traces, deployment history, service catalog, and workload status within assigned scope.
- **Response permissions:** acknowledge pages, open incidents, update timelines, contact owners, and run safe diagnostics.
- **Role-based change permissions:** restart workloads, roll back, shift traffic, or update config when authorized by runbooks and policy.
- **JIT / elevated access:** time-bound elevated permissions that require approval, produce audit logs, and expire automatically after the needed window.

Do not grant `cluster-admin`, cloud owner, or blanket secret-read access to all on-call engineers just to avoid requesting access during incidents. Broad standing access magnifies the blast radius of operator errors or compromised accounts.

### Clear JIT Request Workflow

A JIT request should specify:

1. Incident ID or related ticket.
2. Purpose and planned actions.
3. Target service, environment, region, project, or namespace.
4. Specific role/permissions and duration required.
5. Policy-defined approver.
6. How commands/actions will be logged and revocation verified.

For example, a responder may need permission to restart a deployment in the `checkout` production namespace for 30 minutes per the runbook. Scope the request strictly to that namespace and action rather than granting cluster-wide admin rights.

## 5. Break-Glass Access for Emergencies

Break-glass access is an emergency mechanism for severe situations when normal access paths cannot meet incident urgency. It is not a backup admin account for daily convenience.

A secure break-glass policy must define:

- Trigger conditions, such as a critical outage where normal approval workflows cannot be awaited.
- Who can approve, or an approved emergency dual-control mechanism.
- Individual identity and strong authentication; avoid untraceable shared accounts.
- Minimal privilege scope and shortest feasible duration.
- Comprehensive logging of actions, timestamps, approvers, and justification.
- Notifications to security/platform owners per policy.
- Permission revocation, credential rotation if applicable, and post-incident review.

If your organization stores emergency accounts in a vault, access them only through the approved process with dual approval or equivalent controls. Never store break-glass passwords in runbooks, chat, local files, or unprotected environment variables.

Every break-glass use requires follow-up review: were permissions revoked, do credentials need rotation, did actions stay within approved bounds, and does the standard access flow need improvement?

## 6. Endpoints and Network Connectivity

On-call devices must comply with organizational endpoint policies. Check before your shift:

- Operating system and security agents are patched per policy.
- Disk encryption, screen lock, and endpoint protection are active.
- System clock is synchronized so logs, MFA, and timelines do not drift.
- Supported browser, password manager, and client certificates work properly.
- Battery, power adapter, headset, and internet connection are ready for the shift.
- Backup connectivity or a plan to switch to another managed device is ready if your ISP drops.
- VPN/ZTNA and internal DNS work; never use untrusted public Wi-Fi for production access.

Test VPN/ZTNA by accessing an authorized internal endpoint and verifying DNS, TLS, and proxy behavior. Do not test connectivity by scanning networks or probing systems outside your scope.

If personal devices are prohibited for production access, do not switch to a personal machine to bypass policy. Contact administrators or use a managed backup device.

## 7. Preparing Paging and Incident Coordination Tools

Verify both notification delivery and your ability to respond:

- Paging app is logged in and notifications are enabled.
- Schedule, time zone, current shift, and backup responder appear accurately.
- Device handling calls/push alerts has volume up, notification permissions enabled, and stable connectivity.
- You can acknowledge a test page in a non-production/test environment.
- You know how to create or join an incident, open a conference bridge, and update incident status.
- You know how to reach the secondary, incident commander, and central operations.
- You know fallback procedures if the paging app or provider is down.

Never trigger test pages against live production rotations without permission. Use sandboxes, test schedules, or test receivers. A successful send to the provider does not prove your device received the push; confirm delivery status and acknowledgment in a test environment.

## 8. Preparing Observability Tools: Metrics, Logs, and Traces

These are the primary tools used right after an alert arrives. Open key dashboards before your shift and verify data source access.

### Metrics and Dashboards

- Service overview dashboards showing traffic, error rate, and latency.
- SLI/SLO, error budget, and burn rate panels across key windows.
- Breakdowns by environment, region, cohort, or dependency where relevant.
- Workload health, saturation, queue depth, and oldest message age.
- Panels linked to underlying queries so you can verify alert conditions.

Verify service/environment/region filters, time ranges, and time zones. A dashboard may load cleanly yet display the wrong region or empty charts due to mismatched URL variables. Confirm at least one metric renders recent data and verify how to expand the time range.

### Logs

- Ability to query logs for your assigned services and namespaces.
- Knowing how to filter by timestamp, severity, trace ID, or correlation ID.
- Understanding retention and ingestion lag so you do not mistake delayed logs for missing logs.
- Knowing how to mask or avoid querying unnecessary sensitive data.

### Traces

- Permission to open traces by trace ID from logs or dashboards.
- Knowing how to spot slow spans, errors, and dependency calls.
- Understanding sampling limits; never conclude there are no errors simply because no trace is shown.

Metrics show trends and blast radius; logs provide detailed events; traces expose request paths and dependencies. All three complement each other and none fully replaces the others.

## 9. Preparing Cloud, Kubernetes, and Deployment Access

Depending on your role, you may need to inspect infrastructure or rollouts. Confirm the exact scope granted:

| Tool | Pre-Shift Check | Permissions to Review |
| --- | --- | --- |
| Cloud console | Sign into the right account/project/subscription | Read-only for relevant projects and regions |
| Kubernetes | Correct context, namespace, and cluster | Read pods, deployments, events, services, and logs; write access per role |
| CI/CD | Access pipelines and release history | Read build/deploy status; rollback or approval rights per process |
| Feature flags / config | View flag states and change history | Standing read-only; edit via approval/JIT |
| Database tooling | Connect to authorized endpoints and inspect health | Read-only/metadata; writes or heavy queries require approval |

Check your context before running commands. A terminal may retain a cluster or namespace context from an earlier session. Never run state-changing commands to "test permissions"; use safe read operations or sandbox tests. Before any production action, confirm the account, cluster, namespace, region, resource name, and runbook.

## 10. Secret Managers and Credentials

Secret managers provide controlled credential access. Responders must know:

- Which vault or secret manager stores secrets for the service.
- Login and JIT/approval procedures.
- Which secrets belong to your shift scope and who owns them.
- How to retrieve short-lived credentials and how they expire.
- How to rotate or revoke credentials if exposure is suspected.
- Which audit logs record secret access.

Never copy secrets into terminal history, tickets, chat, screenshots, or runbooks. Never paste credentials into prompts or unapproved tools. Prefer short-lived tokens and workload identities over static keys.

If you only need to verify that a secret exists or check its version, use permitted metadata/status endpoints rather than reading the secret value. If an incident requires reading secret contents, document the justification and follow the approved process.

## 11. Documentation, Service Catalog, and Contact Directories

Before your shift, verify you can open:

- Service catalog: owners, tiers, dependencies, environments, regions, and SLOs.
- Runbooks for alerts likely to fire during your shift.
- Incident playbook: how to open incidents, assign roles, post updates, and close.
- Change calendar and deploy/maintenance schedules.
- Contact directories for primary/secondary on-call, service owners, platform, security, and vendor support.
- Escalation and fallback procedures if a primary team has no responder scheduled.
- Documentation on known issues, maintenance windows, and open incidents carried over from earlier shifts.

Check that links still work and match the currently running service version. If a runbook only links to an outdated overview page or dead contact, log it for the owner to fix before it is needed.

Do not store copies of directories containing personal phone numbers in uncontrolled locations. Use the internal directory with access controls and an official update process.

## 12. Testing Permissions with Safe Scenarios

You do not need destructive actions to prove you have access. Use read checks and sandbox tests:

| Scenario | How to Test | Expected Evidence |
| --- | --- | --- |
| Receive page | Send test alert to test receiver/schedule | Device receives notification and responder acknowledges |
| View SLI | Open service dashboard and query recent time range | Data renders for correct service/environment/region |
| Query logs | Query logs by test trace/correlation ID | Results match service and read permissions work |
| View trace | Open test trace from dashboard or logs | Trace displays spans and dependencies per access |
| Check deploys | Open release history and change calendar | Latest deploy and owner are identifiable |
| Inspect Kubernetes | Run read commands in target context/namespace | Authorized resources visible; no `cluster-admin` needed |
| Open incident | Create a test/drill incident per workflow | ID, owner, timeline, and coordination channel created |
| JIT access | Test request flow in test environment/workflow | Approver, duration, and revocation path confirmed |

If an organization lacks a test environment for a tool, verify permissions via official check pages or ask the owner to confirm. Never trigger fake incidents in production just to test permissions.

## 13. Pre-Shift Checklist

Complete this brief checklist before handoff:

### Identity and Device

- [ ] SSO works, MFA is verified, and a valid backup method is ready.
- [ ] Device complies with endpoint, disk encryption, and screen-lock policies.
- [ ] VPN/ZTNA, DNS, and backup network connection work.
- [ ] Battery, power, headset, and notification permissions are ready.

### Permissions and Tools

- [ ] Assigned to correct on-call group, service, environment, and region.
- [ ] Read access verified for dashboards, metrics, logs, and traces.
- [ ] Access verified for deployments, workloads, and service catalog in scope.
- [ ] Paging app, schedule, acknowledgment, and escalation verified.
- [ ] Incident management, chat/bridge, and contact directories accessible.
- [ ] Runbooks and JIT/break-glass procedures read and understood.

### Handoff and System State

- [ ] Reviewed open incidents, ongoing alerts, and maintenance windows.
- [ ] Aware of recent deploys/changes and active risks under observation.
- [ ] Know primary/secondary, incident commander, and fallback contacts.
- [ ] Know how to report tool or access failures immediately during the shift.
- [ ] Confirmed outgoing responder and official time of responsibility transfer.

Adjust this checklist by service tier, but verify critical items with concrete checks rather than relying on memory.

## 14. When Missing Access or Broken Tools Are Discovered

Fix failed checks before taking the shift whenever time remains. If an issue arises mid-shift:

1. Identify the exact system, service, environment, and blocked action.
2. Record the error message or request ID without capturing or sharing secrets or tokens.
3. Contact the permission owner or helpdesk via the escalation path.
4. Request the minimum necessary privilege, including the incident ID and time limit if JIT.
5. Notify the incident commander/secondary if missing access slows response.
6. Use approved fallback procedures while waiting for access.
7. Confirm access was granted, used strictly within scope, and revoked upon expiration.

Never borrow someone else's account, share MFA codes, use personal credentials to bypass corporate controls, or edit role bindings yourself to escalate your own privileges. If a lack of access prevents an action, state the limitation clearly and hand that action to someone authorized.

## 15. Handing Off Access Between Shifts

At shift change, hand off both context and active access states:

- Incoming responder confirms account, device, MFA, and paging app are ready.
- Outgoing responder briefs open incidents, firing alerts, maintenance, and risks.
- Both confirm owners, escalation contacts, and next actions.
- Active JIT privileges are reviewed; privileges no longer needed are revoked.
- Outgoing responder's elevated sessions or tokens are logged out/revoked per policy.
- Incoming responder confirms ownership transfer in the incident/on-call platform.

Never share sessions or let the incoming responder use the outgoing responder's account to skip login steps. If a tool lacks formal ownership transfer, record the new owner in the incident log and verify the schedule reflects the update.

## 16. End-to-End Example: Starting an On-Call Shift for Production Checkout

An engineer starts an on-call shift covering `checkout` production across two regions. Before handoff, they:

1. Sign into SSO with their individual account and verify MFA works.
2. Connect to VPN/ZTNA from their managed device; verify internal DNS and monitoring endpoints resolve.
3. Open the `checkout` dashboard and check error ratio, p95 latency, burn rate, and per-region filters.
4. Open log/trace data sources, verify a test query succeeds, and confirm trace ID lookup works.
5. Open deployment history, service catalog, `checkout` runbooks, and `payments` on-call contacts.
6. Verify the paging app receives a test notification from a test receiver and can acknowledge it.
7. Confirm read-only access for cloud/Kubernetes in target namespaces; verify the JIT flow if rollback or traffic shifting is required.
8. Read open incidents, maintenance windows, and pending actions carried over from the prior shift.
9. Confirm secondary on-call, central operations, and incident commander are reachable.
10. Accept formal handoff and note any active JIT permissions needing revocation or renewal.

When a `checkout` alert fires, the engineer can immediately open the right dashboard, inspect queries, read logs/traces, and coordinate with owners. If a rollback is needed, they request JIT access per the incident and runbook rather than scrambling for broad permissions mid-outage.

## 17. Common Preparation Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Testing only SSO login | May still lack data source, project, or receiver access | Verify every tool in the permission matrix |
| Using shared accounts | Breaks audit trails and increases credential risk | Individual accounts, SSO, and MFA |
| Granting standing admin to everyone on call | Larger blast radius from mistakes or compromised accounts | Least privilege, JIT, and auditing |
| Skipping pre-shift MFA check | Locked out when paged | Verify device and valid backup method |
| Skipping paging delivery tests | Push/provider failures discovered only during real outages | Safely test receiver/schedule before shift |
| Dashboard stuck on wrong region/time range | Investigating wrong scope or missing trends | Verify template variables and time zone |
| CLI pointing to wrong cluster context | Risk of reading or altering the wrong environment | Confirm account, cluster, namespace before every command |
| Storing secrets in notes or chat | Credential exposure and difficult rotation | Use secret managers and short-lived credentials |
| Ignoring JIT/break-glass workflows | Delays when emergency privileges are required | Read and rehearse flows before shift |
| Not handing off active elevated access | Privileges linger too long or incoming lacks access | Review, transfer ownership, and revoke on schedule |

## 18. Key Principles to Remember

- Confirm services, environments, regions, and on-call scope before checking permissions.
- Use individual identity, SSO, and MFA; never share accounts or sessions.
- Apply least privilege; use JIT for elevated tasks and controlled break-glass flows for true emergencies.
- Separately verify paging, incident management, metrics, logs, traces, deployments, cloud/Kubernetes, secret managers, and runbooks.
- Validate permissions via safe read operations or test environments—never by making unnecessary production changes.
- Ensure devices, VPN/ZTNA, DNS, backup internet, and contact channels work.
- Maintain a permission matrix listing owners, request flows, and expiration rules per system.
- Never discover missing tools or permissions for the first time during an active outage; report and clear blockers before going on call.
- Hand off incidents, schedules, and JIT access cleanly; revoke sessions and elevated privileges when shifts or windows end.
