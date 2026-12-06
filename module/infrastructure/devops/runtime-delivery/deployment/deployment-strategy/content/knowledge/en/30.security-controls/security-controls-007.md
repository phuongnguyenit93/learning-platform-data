# Setting Expirations, Monitoring, and Post-Use Reviews for Exception Permissions

## 1. Why Do Exception Permissions Need Expirations and Post-Use Reviews?

In the **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY** module, you learn how to compare Recreate, Rolling Update, Blue-Green, and Canary by downtime, resources, and risk levels; practice traffic shifting, health checks, release observation, data compatibility assurance, and rollback on Kubernetes or cloud platforms. These activities sometimes require privileges higher than day-to-day operational access: modifying traffic routing, updating production workloads, reading secrets to restore a service, adjusting network policies, or intervening in controllers when a release runs into trouble.

An exception permission is access or an action temporarily permitted outside the normal baseline to address a specific need. Examples: an on-call engineer needs permission to update a Deployment in the `production` namespace for 45 minutes; a pipeline needs permission to promote an approved image; an incident response team needs to read logs containing sensitive data; or a release requires a controlled exception to a maintenance window.

Without an expiration date, explicit scope, and accountable owner, temporary privileges easily become permanent privileges. Without monitoring, an organization cannot tell what the privilege was actually used for. Without post-use review, lingering privileges may remain, actions go unrecorded, or an inappropriate exception gets repeated in subsequent releases.

A sound process must specify: who receives the permission, why it is needed, what can be done, on which resources, for how long, who approves it, which actions are monitored, how it is revoked, and how it is verified afterward.

After this lesson, you can:

- Distinguish permanent permissions, exception permissions, and break-glass permissions.
- Assess risk and define least-privilege scope.
- Set start times, maximum durations, and automated revocation.
- Design workflows for requesting, approving, granting, and extending privileges.
- Monitor activities of human identities, service accounts, and pipelines.
- Bind exceptions to release IDs, incident IDs, change records, and audit trails.
- Handle exception permissions in Kubernetes and cloud IAM.
- Conduct post-use reviews, verify revocation, and improve baselines after incidents.

## 2. What Is an Exception Permission?

An exception permission is a privilege or condition permitting deviation from standard permission configurations within an approved scope and timeframe. It may be supplemental access, a temporarily unlocked administrative action, or an exemption from a release-control policy.

Examples:

- An engineer granted permission to patch one production Deployment during an incident.
- An operator allowed to read one specific secret to diagnose a misconfiguration.
- A pipeline granted permission to adjust Canary traffic weights during a release window.
- A team allowed to open a temporary network rule to test connectivity between two services.
- An emergency release allowed to proceed outside the normal change window after approval and added guardrails.

An exception permission does not mean dropping controls. Exceptions require justification, an owner, scope, expiration, mitigating controls, and post-use review evidence.

### 2.1. Distinguishing Three Types of Permissions

| Permission Type | Characteristics | Example |
| --- | --- | --- |
| Permanent permission | Granted by role and steady-state job needs | Read-only workload status access in a namespace |
| Time-bound exception permission | Privilege elevation for a specific goal and bounded duration | Patching one Deployment for 45 minutes |
| Break-glass | Emergency privileges used when normal processes cannot meet RTO or during severe incidents | Emergency administrative access when the primary identity provider fails |

Break-glass is a special category of exception permission, typically carrying higher privileges and stricter procedures. It must never become a convenient shortcut to avoid routine approvals.

### 2.2. Permission Exceptions vs. Policy Exceptions

Distinguish between:
- **Access permission exception:** allows an identity to perform an action absent from its current role.
- **Policy exception:** allows a release or resource to temporarily deviate from a baseline rule, such as releasing outside a maintenance window or accepting a finding under controlled conditions.
- **Process exception:** allows reordering or shortening an approval step during an emergency.

All three may occur together, yet must be recorded distinctly. Granting deploy access does not automatically approve skipping security scans; holding a policy exception does not automatically grant cluster-admin rights.

## 3. Principles of Exception Permission Governance

### 3.1. Least Privilege

Grant only actions required for the specific objective. If a workload needs a restart, do not grant cluster-wide admin privileges. If one secret must be read, restrict to that exact secret and namespace. If traffic weights need adjustment, do not grant permissions to modify databases or IAM.

### 3.2. Just-in-Time Access

Grant access only when needed, after approval, and immediately prior to execution. Once expired or once the task finishes, revoke it immediately. JIT reduces the window during which an identity can perform sensitive actions.

### 3.3. Time-Bound by Default

Every exception permission must have an expiration time. Never leave statuses like "until further notice" or blank end dates. Maximum duration depends on risk tier and organizational policy.

### 3.4. Scope-Bound

Bind privileges to specific resources, environments, namespaces, clusters, accounts/projects, actions, and release/incident IDs. Avoid wildcards unless explicitly justified and approved.

### 3.5. Separation of Duties

Requesters should not self-approve high-risk exceptions. Approvers must have sufficient context to assess impact. For break-glass, retrospective approval may be used when emergencies cannot wait, provided an independent review occurs immediately afterward.

### 3.6. Auditability

Record identity, timestamps, justification, scope, approval, actual actions taken, outcomes, and revocation timestamp. Audit logs must be tamper-resistant per organizational retention policies.

## 4. When Should an Exception Permission Be Requested?

Request an exception only when permanent permissions cannot accomplish a specific task and no safer lower-privilege alternative exists.

Common deployment scenarios:

- A rollout stalls and requires controller or traffic route intervention.
- A production incident requires restarting, rolling back, or scaling a workload.
- A specific secret must be read to investigate authentication failures.
- A security group, network policy, or firewall needs a temporary adjustment.
- An emergency release must execute outside the change window.
- A high-privilege migration or reconciliation must run briefly.

Never use exception permissions to:
- Bypass normal code review or approval workflows.
- Trial commands with unknown impact directly on production.
- Share one admin account across multiple people.
- Retain admin privileges "just in case."
- Bypass security guardrails without risk analysis and compensating controls.

### 4.1. Pre-Request Checks

Before opening an exception, identify:
1. The exact task to accomplish.
2. Which actions are missing from current permissions.
3. Which resources will be affected.
4. Whether an existing role or safer automation can be used instead.
5. Impact if an action goes wrong or the credential leaks.
6. How outcomes will be observed and verified.
7. When the task must end and privileges be revoked.

## 5. Risk Tiering and Expiration Durations

Expiration durations must reflect privilege scope, environment, and blast radius. No single duration fits every organization; policy should specify maximum durations per risk tier and corresponding approval rules.

| Risk Level | Example | Minimum Controls | How to Determine Duration |
| --- | --- | --- | --- |
| Low | Read-only metrics view for one namespace | Ticket, narrow scope, audit | Sufficient for investigation session or shift |
| Medium | Restart or scale one production workload | Approval, JIT, audit, and health checks | Aligned with defined change/incident window |
| High | Edit traffic routing, network policies, or secret access | Two-party review, MFA, heightened monitoring | Shortest time sufficient to complete the action |
| Very High | Cluster/account admin or break-glass | Strong auth, dual control where feasible, immediate alerts, mandatory post-review | Very short duration per emergency policy |

Risk does not depend solely on role names. Read-only access can be high risk if it reads secrets, personal data, or sensitive logs. Deploy permission can be overly broad if it allows replacing any image and configuration in production.

## 6. Recording Exception Requests

Every request needs a structured record to enable review and automation.

### 6.1. Mandatory Fields

| Field | Meaning |
| --- | --- |
| Exception ID | Unique identifier |
| Requester | Requesting person or workload |
| Approver | Approving person and role |
| Business reason | Justification and expected outcome |
| Incident/change/release ID | Link to the specific work item |
| Principal | User, group, service account, or pipeline identity |
| Resource scope | Cluster, namespace, project, account, service, or secret |
| Allowed actions | Permitted actions |
| Denied actions | Explicitly forbidden actions if clarification is needed |
| Start time | Effective start timestamp |
| Expiry time | Absolute expiration timestamp |
| Maximum duration | Duration cap per policy |
| Risk tier | Risk classification |
| Compensating controls | Supplemental guardrails |
| Monitoring plan | Events and alerts to watch |
| Revocation method | How revocation happens and accountable owner |
| Post-review owner | Person conducting the post-use review |

### 6.2. Why Absolute Timestamps Are Required

Durations like "for 60 minutes" cause ambiguity when a ticket is approved early but privileges are granted later. Record both start and expiration timestamps in UTC or a standardized timezone. When the system grants access, log the actual grant time and actual expiry for reconciliation.

### 6.3. Linking to Releases and Incidents

If an exception serves a release, attach the release ID, artifact digest, environment, and change record. If it serves an incident, attach the incident ID, severity, commander, and runbook. Linking shows post-use reviewers the exact context in which privileges were exercised.

## 7. Designing Expirations and Automated Revocation

### 7.1. Expiry Is a Mandatory Attribute

Never create an exception without an expiry. If the privilege system does not natively support expirations, use external automation or management workflows to revoke on time. Test both grant and revocation paths before deploying to production.

### 7.2. When Does the Duration Clock Start?

Distinguish:
- `Requested at`: when the request is submitted.
- `Approved at`: when approval occurs.
- `Granted at`: when privileges actually take effect.
- `Expires at`: when privileges terminate.

Calculate duration from grant time or per clearly defined policy—never infer it vaguely from when the requester opened the ticket.

### 7.3. Automated Revocation

An expiry controller or access workflow can:
- Read approved exception records.
- Grant the scoped role/binding.
- Log the grant timestamp.
- Schedule revocation at expiry.
- Send pre-expiration warnings.
- Revoke bindings, group memberships, or credentials via platform APIs.
- Verify privileges have ceased to take effect.
- Write the result to the audit record.

If automation fails, fire an alert and fail over to a manual revocation process with a named owner. Never assume a job succeeded merely because a ticket shows an `expired` status.

### 7.4. Do Not Rely on Deleting a Single Object

Effective permissions can stem from multiple sources: group memberships, inherited roles, direct bindings, cloud policies, cached tokens, or separate credentials. Deleting one `RoleBinding` may not remove access if the identity still inherits an equivalent role from another group. Verify effective permissions after revocation.

### 7.5. Still-Valid Tokens and Sessions

Issued tokens or sessions may remain valid until their TTL expires even after role assignments are removed. Revocation mechanics depend on the platform and credential type. Design short token lifetimes, session revocation, or credential rotation where needed; test actual behavior rather than assuming binding deletion invalidates every active session immediately.

## 8. Extending Exceptions

Extension is a fresh decision, not a default step when work runs long.

Before extending:
1. Explain why work did not finish.
2. Verify the exception was used strictly within scope.
3. Inspect logs and alerts from the elapsed period.
4. Assess whether current privileges are still required.
5. Narrow scope if possible.
6. Set a new expiry and record the approver.
7. Notify the owner and monitors.

Never auto-extend merely because activity occurred near expiration. If recurring operations are needed, design a standard role or short-lived JIT workflow per session.

## 9. Break-Glass and Emergency Access

Break-glass is used when standard privileges or normal approval systems cannot meet recovery RTOs. Because these privileges are typically broad, they require strict controls.

### 9.1. Activation Conditions

- Active severe incident or scenario defined in emergency policy.
- Designated coordinator in charge.
- Stated justification, scope, and planned actions.
- Strong authentication and alerting.
- Record created for immediate post-incident review once stabilized.

### 9.2. Emergency Credentials

Store break-glass credentials in a vault or equivalent secure manager with access controls and rotation. Never share admin passwords in chat or documents. Every use must trigger an alert and log the user, timestamp, and reason.

Whenever possible, temporarily elevate individual accounts rather than using shared accounts. If platform constraints force a shared emergency account, enforce checkout/approval, auditing, and immediate rotation after the session.

### 9.3. Post-Use Review After Break-Glass

Immediately upon completion:
- Revoke or disable the privileges/credentials.
- Rotate any secrets or credentials potentially exposed.
- Verify no leftover temporary bindings or policies remain.
- Review every action performed.
- Inspect production changes for signs of persistence.
- Document why standard processes were insufficient.
- Create remediation items to reduce future reliance on break-glass.

## 10. Monitoring While an Exception Is Active

Monitoring must track the identity, resources, actions, timestamps, and exception objective. Simply enabling audit logs without alerts or human review is insufficient for high-risk privileges.

### 10.1. Events to Record

- Grant, deny, approval, renewal, and revocation.
- Logins, MFA, session start/end, and credential usage.
- API calls or administrative commands.
- Changes to roles, groups, RoleBindings, ClusterRoleBindings, or IAM policies.
- Secret reads, network rule edits, workload updates, and traffic route changes.
- Changes to images, commands, replicas, service accounts, or admission policies.
- Creation of new tokens, keys, credentials, or service accounts.
- Out-of-scope or post-expiry actions.
- Revocation automation failures and lingering permissions.

### 10.2. Essential Alerts

| Signal | Meaning | Response |
| --- | --- | --- |
| Privilege granted without approval | Workflow or policy may have been bypassed | Verify requester and revoke if invalid |
| Out-of-scope action | Privilege being misused | Alert owner, terminate session, and investigate |
| IAM/RBAC change | Unexpected privilege expansion | Review diff and verify effective permissions |
| Anomalous secret read | Risk of sensitive data access | Verify justification, source, and rotate if needed |
| Post-expiry usage | Revocation failed or token still valid | Revoke sessions/credentials and fix automation |
| Missing audit events | Logging pipeline may be broken | Halt new exception grants for affected scope per policy |
| Break-glass activated | Emergency action occurring | Notify incident commander and security on-call |
| Out-of-window change | Possible unapproved action | Reconcile against change/incident records |

### 10.3. Correlating Logs

Use Exception ID, principal, session ID, release ID, and incident ID as correlation keys. Synchronize clocks across identity providers, clusters, cloud audits, and pipelines. Skewed timestamps make post-use timelines unreliable.

### 10.4. Monitoring Owner

Every exception must name who receives alerts and who holds authority to halt execution. For production, assign the incident commander, service owner, and security on-call. Never route alerts only to an unmonitored channel.

## 11. Kubernetes: Granting Time-Bound Exception Permissions

Kubernetes RBAC provides `Role`, `ClusterRole`, `RoleBinding`, and `ClusterRoleBinding` to express permissions. RBAC objects themselves do not natively provide a general TTL mechanism. Automated expiration requires a workflow/controller/automation managing the lifecycle and verifying revocation.

### 11.1. Namespace Scoping

Prefer `Role` and `RoleBinding` within a namespace when work impacts only one namespace. `ClusterRoleBinding` applies cluster-wide and demands higher approval. Check inherited permissions from groups and other bindings as well.

### 11.2. Conceptual Exception Policy Example

The example below illustrates a governance record, not a Kubernetes manifest or standard product schema:

~~~yaml
exception:
  id: EX-2026-0042
  principal: user:oncall-operator
  purpose: rollback orders-api during incident INC-2048
  environment: production
  resource_scope:
    cluster: prod-cluster-a
    namespace: orders
    workload: deployment/orders-api
  allowed_actions:
    - get
    - list
    - patch
  denied_actions:
    - delete
    - create-secret
    - modify-rbac
  risk_tier: high
  approved_by: platform-duty-manager
  granted_at: "2026-11-30T16:00:00Z"
  expires_at: "2026-11-30T16:45:00Z"
  release_or_incident_id: INC-2048
  monitoring:
    audit_required: true
    alert_on_out_of_scope: true
  post_review_owner: service-owner
~~~

Action and resource names must be verified against actual API groups and verbs. For instance, patching a Deployment does not inherently require reading Secrets. Avoid wildcard grants when only a single resource is needed.

### 11.3. Checking Effective Permissions

Before starting, confirm the identity holds only needed privileges and nothing broader than expected. After revocation, re-verify via the cluster's authorization tools and test a forbidden action in an appropriate test environment.

### 11.4. Do Not Overlook Service Accounts

Pipelines, operators, and controllers are principals too. If a pipeline needs an exception permission, use a dedicated identity scoped to namespace/resource, time-bound or run-bound, and log the run ID. Never reuse a cluster-admin service account across all pipelines.

## 12. Cloud IAM: Sessions and Temporary Privileges

Cloud IAM spans multiple layers: users/groups, role assignments, policies, sessions, workload identities, and resource policies. Expiration and revocation behavior vary by provider.

General principles:
- Prefer temporary roles/sessions over long-lived credentials wherever supported.
- Bound session durations per policy.
- Apply conditions by resource, action, tag, environment, or source identity.
- Require MFA or approvals for sensitive privileges.
- Record principal/session identities in audit logs.
- Check effective permissions after role assignment revocation.
- Rotate/revoke credentials if sessions or keys risk exposure.

A role assignment may expire while previously issued session tokens remain active until their TTL ends. Understand provider revocation mechanics and keep sessions short enough for the task. Never treat policy deletion as proof that every issued credential is immediately invalidated.

## 13. Exception Permissions in CI/CD and GitOps

Deployment pipelines often hold rights to publish images, update manifests, promote environments, or modify traffic. Pipeline privileges must be segmented by stage.

### 13.1. Separating Identities by Duty

- Build identity: reads source and pushes artifacts to registries.
- Promotion identity: updates release references or creates change requests.
- Deploy identity: applies resources within granted scope.
- GitOps controller: reads desired state and reconciles target clusters/namespaces.
- Break-glass operator: audited emergency intervention rights.

Never use one all-powerful credential for build, promotion, and deploy when roles can be separated.

### 13.2. Release Exceptions

For example, a release may temporarily need permission to adjust traffic weights or run outside a maintenance window. The record must bind:
- Release ID and image digest.
- Environment and service.
- Requester/approver.
- Compensating guardrails.
- Exception expiry.
- Automatic halt or rollback conditions.
- Post-release verifier.

A release timing exception does not waive image signatures, vulnerability policies, or health checks unless those controls are explicitly within the approved exception scope.

### 13.3. Protecting Pipelines

Restrict who can edit workflows, secrets, environment protections, and deploy credentials. Block untrusted pull requests from accessing production secrets. Log pipeline run IDs and actors; never print credentials or tokens to logs.

## 14. Compensating Controls When Standard Controls Cannot Apply

Emergencies sometimes prevent satisfying the full baseline. Define alternative controls to reduce risk during the exception window.

Examples:
- Cannot get two pre-approvers in an incident: require incident commander, MFA, and independent post-use review afterward.
- Cannot wait for a full security scan: use a signed artifact from a trusted builder, run a fast policy scan, and set a deadline to complete the full scan.
- Need emergency production access from an unusual location: use a managed session, record session transcripts, and restrict resources.
- Need to open a network rule: restrict source/destination/port, set expiry, and enable flow logging.
- Need immediate rollback: limit privileges to the target workload, verify image digest, and monitor health.

Compensating controls must be documented in the exception record with an owner and closure criteria. Never write "monitored" without specifying which logs, who receives alerts, and how they will respond.

## 15. Revocation and Post-Expiration Verification

At expiry, revoke privileges via the defined mechanism. Never wait for users to remember to remove permissions themselves.

### 15.1. Revocation Sequence

1. Stop issuing new sessions or credentials.
2. Remove temporary role assignments, group memberships, or bindings.
3. Revoke active sessions/tokens if supported and required.
4. Rotate credentials if shared or potentially exposed.
5. Inspect inherited/effective permissions.
6. Confirm service accounts and pipelines no longer hold temporary rights.
7. Confirm no temporary policies or network rules remain on resources.
8. Record revocation results and evidence in the exception record.

### 15.2. If Revocation Fails

If automation fails to revoke, trigger an appropriately severe alert, assign an owner, and act immediately per incident procedure. This may require disabling the principal, revoking sessions, or using alternate admin controls. Record detection time, actual revocation time, and the impact of the delay window.

### 15.3. Inspecting Modified Resources

Revoking privileges does not undo changes already made. Inspect Deployments, traffic routes, firewalls, secrets, IAM policies, autoscaling settings, and other touched resources. Restore temporary configurations when needed with proper approval.

## 16. Post-Use Review After Using Exception Permissions

Post-use review confirms the exception served its intended purpose, left behind no unexpected privileges or changes, and has complete evidence. For high-risk or break-glass privileges, post-use review is mandatory.

### 16.1. Review Checklist

| Item | Question |
| --- | --- |
| Business reason | Was the exception genuinely necessary? |
| Approval | Did the right approver authorize it via the right process? |
| Scope | Did the principal touch only authorized resources/actions? |
| Duration | Were privileges revoked on schedule? |
| Activity | Were there any anomalous or out-of-purpose actions? |
| Change outcome | Was the objective met without unintended side effects? |
| Compensating controls | Did the compensating controls function as intended? |
| Residual access | Do any tokens, groups, bindings, or keys remain active? |
| Configuration drift | Do any temporary policies, routes, or resources remain? |
| Evidence | Are logs, tickets, approvals, and release records fully linked? |
| Improvement | Can standard processes or automation eliminate future need for this exception? |

### 16.2. Review Timing

Post-use review deadlines depend on risk tier and incident policy. Low-risk exceptions can be reviewed in the next operational cycle; high-risk and break-glass exceptions require prompt review once stabilized rather than waiting for periodic audits. Specify clear deadlines and independent reviewers.

### 16.3. Review Outcomes

Every record closes with an explicit status:
- `Closed`: goal met, privileges revoked, evidence complete.
- `Closed with findings`: privileges revoked, but issues require remediation.
- `Extended`: re-approved with a new expiration.
- `Revoked early`: revoked before expiry because no longer needed or due to risk.
- `Incident follow-up`: requires separate remediation or investigation.

Never close a ticket merely because time expired; require verified revocation evidence.

## 17. Tying Post-Use Reviews to Deployment Strategies

Exception permissions used during a release must be reviewed alongside rollout outcomes.

### 17.1. Recreate

If an operator received privileges to stop old workloads or launch new ones, review:
- Verify actual downtime and readiness duration.
- Check replica counts and resource quotas.
- Verify no temporary privileges or maintenance flags remain.
- Check health and data integrity after service resumption.

### 17.2. Rolling Update

If an exception allowed changing surge, unavailable limits, or rollout pauses:
- Review changed values and who changed them.
- Confirm old/new Pods reached desired state.
- Inspect capacity, Pending Pods, restarts, and traffic.
- Restore standard rollout policies if the exception was single-release only.

### 17.3. Blue-Green

If an exception allowed creating a new pool or shifting traffic:
- Inspect old and new pools, routes, targets, and connection draining.
- Confirm no test routes or temporary rules remain.
- Check whether the old pool was kept beyond the rollback window.
- Revoke permissions to create/edit target groups or traffic rules.

### 17.4. Canary

If an exception allowed raising traffic weights or temporarily altering analysis gates:
- Record every stage, weight, timestamp, and decision maker.
- Verify metric gates and promote/abort rationale.
- Confirm traffic ultimately settled on a stable version.
- Restore standard analysis thresholds and revoke route-editing privileges.

A successful release does not prove the exception was well governed. Reviews must examine privilege granting, actual usage, and revocation.

## 18. Example Lifecycle of an Exception Permission

An on-call engineer must roll back `orders-api` in production because a new release spiked payment failures. Permanent permissions allow viewing workload status only. The incident commander opens request `EX-2026-0042`, links `INC-2048`, and defines:
- Principal: the on-call engineer's individual identity.
- Scope: one Deployment in the `orders` namespace of the production cluster.
- Actions: read status, view ReplicaSets, and patch the image reference to an approved digest.
- Prohibited: edit RBAC, read secrets, delete namespaces, or modify network policies.
- Risk tier: high.
- Approval: incident commander and authorized platform owner.
- Expiry: 45 minutes from grant time.
- Monitoring: audit events, alerts on out-of-scope actions, release ID tracking.
- Post-review owner: service owner.

Once granted, the engineer rolls back to the known-good image digest. Health checks, error rates, and synthetic payment journeys are verified. Automation revokes the temporary `RoleBinding` and session at expiration. The reviewer inspects audit logs, image digest, traffic, and database compatibility, confirming no temporary privileges or policies remain.

If the engineer needed more time, they would request an extension with justification and a new expiry. If revocation failed, an alert would page platform on-call; the owner would verify effective permissions and revoke manually. The record closes only with evidence.

## 19. Hands-On Exercise: Designing Exception Access for an Emergency Release

A `checkout` release requires rollback outside its change window. The on-call operator has read-only access and cannot modify traffic routes. The incident commander requests temporary permission to shift traffic from Canary back to stable. The stack uses Kubernetes, an ingress controller, and cloud audit logs.

Design:

1. An exception record with requester, approver, incident ID, and risk tier.
2. Minimum principal and resource scope.
3. Allowed actions and denied actions.
4. Start time, expiry, and maximum duration.
5. Approval and identity authentication.
6. Monitoring events and alerts.
7. Automated revocation method.
8. How to verify sessions/tokens are no longer valid.
9. Post-use review of traffic, health, and data.
10. Handling if privileges fail to revoke on time.

### Reference Solution Approach

Grant privileges to the operator's individual identity, scoped to the relevant route or ingress resource in the specific namespace/service. Permit only actions needed to shift traffic; do not grant cluster-admin or IAM administration rights. Bind the incident ID and release ID, require approval from the incident commander and platform owner, and enforce a short expiry per emergency policy.

While active, audit all route modifications and alert if the principal touches any other resource. After shifting traffic, confirm stable receives full requests, Canary receives zero unplanned traffic, and health/business journeys pass. Automation revokes the binding or role assignment; the reviewer verifies effective permissions and session behavior. If revocation fails, raise an alarm, revoke sessions/credentials or disable the principal per runbook, and document the window during which privileges lingered.

The post-use review must verify traffic changes are logged in the change record, no test routes remain, temporary privileges are gone, and the root cause requiring the exception is addressed. If teams frequently need this intervention, build a standard rollback workflow with integrated JIT privileges rather than continuing manual exceptions.

## 20. Operational Checklists and Principles

### Before Granting

- [ ] Business justification, incident/change/release ID documented.
- [ ] Individual principal or workload identity identified.
- [ ] Minimum resource scope and allowed actions chosen.
- [ ] Risk tier and compensating controls evaluated.
- [ ] Requester, approver, and post-review owner assigned.
- [ ] Start time, expiry time, and maximum duration set.
- [ ] Monitoring plan and revocation method defined.
- [ ] No shared credentials used when individual identities are available.

### While Active

- [ ] Audit logs capture grant, session, and actions.
- [ ] Alerts configured for out-of-scope or post-expiry actions.
- [ ] Exception ID correlated with incident/release.
- [ ] Alert recipients and halt authority assigned.
- [ ] Extensions go through fresh review and new expirations.
- [ ] Active tokens/sessions tracked per platform mechanics.

### At Revocation and Post-Use Review

- [ ] Temporary roles/bindings/group memberships or policies removed.
- [ ] Tokens/sessions/credentials revoked or expired per policy.
- [ ] Effective permissions verified.
- [ ] No unintended temporary network rules, routes, or resources remain.
- [ ] All actions and release outcomes reviewed.
- [ ] Potentially exposed credentials rotated.
- [ ] Post-use review assigned a reviewer and deadline.
- [ ] Findings have owners, remediation plans, and closure deadlines.

### Operational Principles

Exception permissions require a clear objective, minimum scope, an approver, an expiration, and a tested revocation path. JIT shrinks the active privilege window; monitoring shows how privileges were used; post-use review verifies results and catches lingering permissions or changes.

Never treat an expired ticket as proof that privileges are gone. Verify effective permissions, sessions, and credentials according to platform behavior. For deployments, link exceptions to releases or incidents so you know who altered traffic, workloads, or policies and when. Repeated exceptions for the same task signal a need to improve standard roles, automation, or runbooks.
