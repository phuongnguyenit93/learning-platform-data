# Access Control for Rule Creation, Routing Changes, and Silencing

Permissions to modify alerting can directly affect incident detection capability. Someone could accidentally raise a threshold too high, route pages to an unmonitored receiver, or create an overly broad silence that prevents the on-call team from receiving critical signals. Therefore, the alerting system must be governed as part of production infrastructure: every action must have a clear permission scope, an accountable owner, an audit trail, and a recovery path.

In `DEVOPS_ALERTING_STRATEGY`, alerts must reflect service health, SLOs, and user impact, while using grouping, inhibition, and routing to deliver the right signal to the right on-call team. Access control must ensure that service owners can maintain their own rules, platform administrators control shared configurations, changes to delivery routes have controls proportional to their blast radius, and on-call engineers can temporarily suppress noise within safe boundaries.

After this lesson, learners will be able to:

- Distinguish between permissions to create/edit rules, permissions to modify routing, and permissions to create silences or disable rules.
- Design roles following least privilege, separation of duties, and service/environment scoping.
- Determine which changes require review, dual approval, or emergency procedures.
- Constrain silences with matchers, reason, owner, and automatic expiration.
- Manage configuration changes through version control, CI validation, controlled deployment, and rollback.
- Inspect audit logs, conduct periodic access reviews, and detect inappropriate alert suppression.

## 1. Separating Permissions by Action Type

Do not bundle every operation in the alerting system into a single "manage alerts" permission. Creating rules, modifying notification routes, and temporarily suppressing alerts carry different levels of risk.

| Action | Impact | Risk if granted too broadly |
|---|---|---|
| Create or edit alert rule | Changes detection conditions, severity, labels, and runbook | Missed incidents, false pages, or owner reassignment |
| Modify route/receiver | Changes target team, destination channel, match order, and fallback | Pages sent to the wrong place, sent to an inactive endpoint, or lost |
| Create silence | Temporarily stops notifications for alerts matching matchers within a time window | Masks real alerts if matchers are broad or duration is too long |
| Disable rule or integration | Stops evaluation or stops forwarding a group of signals | Loss of detection across a large scope and hard to notice without independent monitoring |
| Modify user/service account permissions | Expands ability to edit rules, routes, or silences | Privilege escalation and uncontrolled changes |

A silence usually only stops notifications; the rule is still evaluated and the alert may remain in the firing state. Disabling a rule may stop the condition from being evaluated altogether. Disconnecting a receiver or integration can break the delivery path for many alerts. UIs may name these operations differently, so policies must be based on actual impact rather than just button labels.

## 2. Principles of Permission Design

### Least privilege — grant only the permissions needed

Users should only operate on the services, environments, and resource types required for their work. The owner of `checkout` can edit `checkout` rules within their assigned scope, but does not automatically have permission to edit the root route, shared receivers, or another service's rules. On-call responders can create bounded silences for alerts during their shift, but do not need permission to modify global routing configurations.

### Separation of duties — separate proposer and approver

Changes with a large blast radius require a second person to review or approve. A rule author should not self-approve root route changes that could redirect pages for multiple services. Anyone creating a long or broad silence needs an accountable person to verify the reason and scope. For small, low-risk changes within a service scope, the process can be lighter while still recording identity and history.

### Explicit scope and default deny

Permissions should be bound to attributes such as `service`, `team`, `environment`, `region`, `resource_type`, and `action`. If scope information is missing or there is no policy for the action, deny the change and require appropriate authorization. Never use shared accounts to bypass identity controls.

### Temporary and revocable permissions

Elevated administrative privileges should be granted for a limited duration or specific task, with a documented reason and expiration date. After completing an emergency change, revoke the elevated permissions and verify the configuration. Never allow temporary admin permissions to become permanent.

## 3. Roles and Responsibilities

A practical role model can include the following groups. Role names are examples; map them to your organization's IdP groups, RBAC, or policy engine.

| Role | Typical permissions granted | Responsibilities and limits |
|---|---|---|
| Service owner / Alert author | Create and edit rules within service scope; edit related annotations, dashboards, and runbooks | Accountable for alert semantics, SLOs, and recipients; cannot self-edit global routes |
| Rule reviewer | Review rule content, labels, thresholds, and tests; approve within assigned scope | Verify impact and actionability; does not necessarily have direct deploy rights |
| Platform alert administrator | Manage shared config, root route, receivers, integrations, and policies | Accountable for delivery pipeline safety; major changes require review/approval |
| On-call responder | View alerts/incidents, acknowledge handling, create narrow and short-lived silences per policy | Must not disable rules or change global routes just to reduce pages during a shift |
| Incident commander | Coordinate incidents, approve emergency suppression within incident scope | Record reason, duration, and exit criteria; ensure impact alerts remain tracked |
| Security / Audit | Read policies, audit logs, change history, and access permissions | Verify compliance and investigate; does not need production config write access |
| Automation service account | Perform the exact actions required by a pipeline or integration | Uses a dedicated identity, scoped permissions, lifecycle-managed credentials, and separate audit |

Small organizations do not necessarily need a separate group for every role. However, maintain separation of responsibilities: who proposes, who reviews, who deploys, who creates silences, and who inspects history. When one person must wear multiple hats during an emergency shift, document the exception and perform a post-incident review.

## 4. Permission Matrix for Three Core Operations

The matrix below is a starting point for building policies. Organizations can adjust it to their scale, but must keep routing edits and rule disabling under stricter controls than editing rules within a single service.

| Role | Create/edit service rule | Modify service route | Modify root route/shared receiver | Create narrow silence | Create broad/long silence | Disable rule/integration |
|---|---:|---:|---:|---:|---:|---:|
| Service owner | Yes | Propose | No | Yes per policy | Requires approval | No |
| Rule reviewer | Review/approve | Review/approve | Review as assigned | Can review | Approve if delegated | No |
| Platform alert admin | Yes | Yes | Yes, with approval | Yes | Yes, with approval | Only when delegated and controlled |
| On-call responder | No or via emergency PR | No | No | Yes, short TTL | No | No |
| Incident commander | Not by default | Emergency approval | Approval via break-glass procedure | Yes | Only during incident, with post-review | Only via emergency procedure |
| Security/Audit | Read | Read | Read | Read | Read | Read |
| CI/CD service account | Deploy approved version | Deploy approved version | Deploy protected pipeline | Not by default | No | Not by default |

"Yes" in the table does not mean unlimited permission. For example, permission to create a narrow silence must restrict matchers, duration, environment, and alert count. Permission to edit service rules must be restricted to the corresponding folder/project or label scope.

## 5. Applying RBAC and ABAC for Service Scope

RBAC (Role-Based Access Control) assigns permissions by role. ABAC (Attribute-Based Access Control) adds conditions based on attributes of the user, resource, and context. You can use RBAC to define that the `service-owner` group has rule-editing permissions, and ABAC to allow it only when `resource.service` belongs to the list of services that user owns and `resource.environment` is an allowed environment.

Example policy in pseudocode:

```yaml
policy:
  role: service-alert-author
  actions:
    - alert_rule.create
    - alert_rule.update
  resource_scope:
    service: "owned_services"
    environment:
      - development
      - staging
      - production
  conditions:
    require_change_record: true
    require_valid_owner_team: true
    deny_global_route_changes: true
```

This is an illustrative model, not ready-to-use policy syntax for every product. When implementing, map it to the actual permission model and verify how the system handles folders, labels, projects, organizations, inherited permissions, and service accounts.

Items to verify:

- Do permissions on a parent folder accidentally grant permissions to all child folders?
- Can someone edit the `service` label to move a rule outside their owned scope?
- Can users add themselves to the reviewer or admin group?
- Can a service account call an API to modify receivers or silences outside its scope?
- Does read access expose endpoints, internal details, or sensitive content in annotations?
- When someone leaves a team or changes roles, are old permissions revoked on time?

Do not check permissions only in the UI. Check APIs, provisioning, Terraform/GitOps, and service account tokens as well, because those paths may have separate permissions.

## 6. Governing Permissions to Create and Edit Alert Rules

Rules determine which signals are detected. Service owners need enough permission to update thresholds and alert semantics as their service evolves, but every production rule must have an owner, severity, scope, actionable description, and runbook.

A rule change should go through these steps:

1. The owner opens a PR or change request, stating the reason and the incident/SLI scenario to address.
2. CI validates syntax, rule names, required labels, severity, owner, runbook URL, and naming conventions.
3. Unit/rule tests run against normal, failure, recovery, and boundary-case fixtures.
4. Reviewers inspect thresholds, time windows, volume guards, `for`, grouping labels, and risks of false pages or missed alerts.
5. An authorized approver confirms production scope; the pipeline uses a service identity to deploy the reviewed version.
6. After deployment, verify alert state, notifications, routing, and quality metrics; be ready to roll back to the previous version.

Never leave a production rule without an owner or runbook. If a temporary rule is created for investigation, record its review/removal date and the person accountable for promoting it to an official rule or deleting it.

## 7. Governing Routing and Receiver Changes

Routing can affect many services at once. Changing `group_by`, matchers, route ordering, `continue`, the default receiver, fallback, or contact points can redirect pages without touching any alert rule. Therefore, permission to modify the root route and shared receivers should belong to the platform alert administrator group or an explicitly delegated group.

A routing change should describe:

- Which alerts or services are affected; how the new and old matchers differ.
- Receivers before/after the change and who is on call for those channels.
- Whether parent routes, child routes, evaluation order, or fallback behavior changes.
- Where alerts that do not match the new route will go; whether a monitored fallback receiver exists.
- Whether grouping delays urgent pages or merges unrelated regions/services.
- How to test notification delivery and roll back if the receiver does not receive alerts.

Example of scoping a service route change within that service's branch:

```yaml
route:
  receiver: platform-default
  routes:
    - matchers:
        - 'service="checkout"'
        - 'environment="production"'
      receiver: checkout-oncall
      group_by: [alertname, service, region]
```

This snippet illustrates scoping only. Matcher syntax and route inheritance depend on the Alertmanager version or product in use. Before deploying, inspect the full route tree, default receiver, route ordering, and behavior when labels are missing. Do not allow a service owner to alter the default receiver or edit another service's branch simply because they have write access to a shared config file.

For shared route changes, require two people: a proposer and an independent reviewer/approver. The pipeline should validate the config and run routing tests for matching alerts, non-matching alerts, multiple matching branches, fallback, and unavailable receivers.

## 8. Governing Silences and Alert Suppression

A silence is a mechanism to temporarily mute notifications for alerts matching specific matchers over a time window. It is useful during maintenance, while investigating a confirmed noisy alert, or when handling an incident with multiple symptoms. Silences must not be used as a permanent fix for a broken rule.

A valid silence must include:

- **Narrow matchers:** match only the specific alert/service/environment/region to suppress; avoid empty matchers or matching only a broad `severity`.
- **Reason:** describe the maintenance, incident, or condition making notifications temporarily unnecessary.
- **Creator:** an individual identity or authorized service account; never a shared account.
- **Time window:** explicit `startsAt` and `endsAt`; use the shortest duration sufficient for the work.
- **Reference:** change ID, incident ID, or ticket if required by process.
- **Accountable owner:** the person monitoring the silence and verifying behavior upon expiration.

Illustrative silence record example:

```yaml
silence:
  matchers:
    - name: alertname
      value: CheckoutSyntheticProbeFailed
      isRegex: false
  startsAt: "2026-12-01T22:00:00Z"
  endsAt: "2026-12-01T22:30:00Z"
  createdBy: "oncall-user-42"
  comment: "Synthetic probe maintenance per CHG-1842"
```

Field names may differ between the Alertmanager API and other alerting products; this example shows the governance information required rather than replacing an official API schema. Do not include credentials, URLs with tokens, or customer data in comments.

### Distinguishing Silence, Mute Timing, and Disabling Rules

| Mechanism | Effect | When to use | Required controls |
|---|---|---|---|
| Silence | Temporarily mutes notifications for alerts matching matchers | Maintenance or noise handling with a specific scope and duration | Narrow matchers, owner, reason, TTL, and audit |
| Mute timing | Suppresses notifications during a pre-defined recurring schedule | Maintenance windows or off-hours where paging is unnecessary per agreed policy | Schedule, timezone, active dates, exceptions for critical pages, and review |
| Disable alert rule | Stops rule evaluation or stops alert generation depending on system | Only when a rule is obsolete, replaced, or requires controlled emergency shutdown | Approval, change record, duration, replacement monitoring, and rollback |
| Disable receiver/integration | Stops forwarding a group or all notifications | Only when handling an integration incident or planned endpoint change | Owner, alternate receiver plan, delivery test, and duration |

Do not treat these mechanisms as equivalent. If a rule is misconfigured, creating an indefinite silence only hides the symptom and leaves the broken config in place. If a receiver fails, silencing alerts does not fix the delivery path; independent alerting on the delivery pipeline is needed.

### Limiting Duration and Scope

Set maximum durations by policy — for example, on-call-created silences have a short TTL, while longer silences require approval. These are internal policy values to be determined by risk level, not universal defaults across all systems. The system should alert when a silence is broad, long-lasting, ownerless, or about to expire while the alert is still firing.

Avoid silencing with overly broad matchers like `environment=production` or `severity=page` without special approval. A production-wide silence can hide alerts across many services and regions. Prefer matchers on `alertname`, `service`, `region`, and specific dependencies; verify how many alerts match before saving.

## 9. Risk-Based Approval Workflows

Not every change needs the same workflow. Classify changes by scope and impact:

| Risk level | Examples | Appropriate controls |
|---|---|---|
| Low | Editing summary/runbook, adding annotations, tuning warning thresholds in dev/staging | Single reviewer or automated checks; change audit |
| Medium | Changing a production threshold for one service, editing a service route within its own branch | Service owner proposes, independent reviewer approves, CI tests, and canary |
| High | Editing root route, default receiver, shared contact point, or matchers affecting multiple services | Dual approval, platform owner, routing regression suite, and rollback plan |
| Very high/emergency | Temporarily disabling a critical paging rule, disabling an integration, broad silence during an incident | Break-glass with documented reason, incident commander or delegated approver, short TTL, notification, and mandatory post-review |

The process must clearly state who can approve each level, who performs deployment, and who verifies after the change. A merged PR alone does not prove the change works correctly; verify actual notification delivery to an appropriate test or canary receiver.

## 10. Break-Glass for Emergency Situations

During a severe incident, temporary authority to bypass normal workflows may be needed — for example, switching receivers when the active channel goes down or silencing a flapping alert that impedes response. Break-glass must be a controlled exception, not a daily shortcut.

Minimum procedure:

1. Identify the incident, customer impact, and why the normal process cannot be waited for.
2. A break-glass-authorized person confirms scope and action; if a second person cannot approve immediately, document the reason and require post-incident review.
3. Use an individual identity with MFA or strong authentication; never share admin passwords.
4. Grant only the needed permissions for a short duration; every operation must generate an audit event.
5. Maintain an alternate alerting path or manual watcher if a critical signal must be disabled.
6. After stabilization, revoke temporary permissions, remove silences/restore routes, and verify alert operation.
7. Conduct an independent post-review, link the change record to the incident, and record lessons learned.

If a critical paging alert is disabled, there must be a replacement signal or a designated person monitoring manually for the entire duration. Never let an emergency change end with no one knowing which alerts remain disabled.

## 11. Managing Configuration as Code

Whenever possible, store alert rules, routes, silence policies, and permission policies in version control. Making changes via pull requests enables diff inspection, reviewers, history, testing, and rollback. Never store receiver secrets in config files or Git history; reference secrets from a secret manager or appropriate credential mechanism.

A pipeline can execute the following flow:

```mermaid
flowchart TD
    A[Author creates change] --> B[Static validation and schema check]
    B --> C[Rule and routing tests]
    C --> D{Checks pass?}
    D -->|No| E[Return errors to author]
    D -->|Yes| F[Independent reviewer approves]
    F --> G[Protected deployment pipeline]
    G --> H[Canary or staging receiver]
    H --> I{Delivery and alert state correct?}
    I -->|No| J[Rollback and create incident/change record]
    I -->|Yes| K[Promote to production and audit]
```

At minimum, the pipeline should check:

- Configuration parses cleanly and matches the schema of the running version.
- Rules have unique names, owner, severity, and required labels and annotations.
- Routes have a default/fallback receiver and no branch accidentally swallows alerts.
- Matchers and `group_by` do not create overly broad scopes or unnecessary cardinality.
- Inhibitions do not mask impact alerts and are tested across regions/services.
- Silence policies enforce duration limits and required metadata.
- Only the pipeline identity is allowed to deploy approved production configuration.
- Previous artifacts/versions are retained for rollback and audit.

If some silence operations are performed directly via UI/API instead of Git, still record audit events and enforce equivalent runtime policies. Never let out-of-band operations become a blind spot.

## 12. Audit Logs and Evidence to Retain

Audit logs answer who did what, on which resource, when, from where, and with what outcome. For alerting changes, log:

- User or service account identity; groups/roles at the time of the action.
- Action: create, update, delete, approve, deploy, silence, unsilence, disable, or enable.
- Resource ID, service, environment, region, and affected scope.
- Before/after values or configuration version/hash.
- UTC timestamp, request/change ID, and success/failure outcome.
- Reason, incident/ticket/change reference, and approver.
- Duration of silence/temporary permission and expiration time.

Audit logs must be protected from tampering by the very people who have permissions to modify alerting configuration. Ship logs to a storage system with separated access controls and retention per policy. Avoid logging secrets, tokens, or sensitive payloads. During investigations, correlate audit events with the incident timeline and deployment records.

## 13. Periodic Access Reviews and Anomaly Detection

Alerting permissions evolve with organization and service ownership changes. Review periodically and on staffing or architectural changes:

- Have people who changed teams, left the company, or finished assignments had old permissions revoked?
- Do service owners still own the corresponding services?
- Who has permission to modify the root route, default receiver, and integrations?
- Are there inactive personal or service accounts that still hold admin privileges?
- Are there silences without an owner, past expiration, with broad matchers, or repeatedly renewed?
- Are any production rules disabled without a change record or replacement alert?
- Were any direct production changes made outside the protected pipeline?

Governance metrics to track:

- Number of production changes without a valid reviewer/approval.
- Number of accounts with admin permissions and number of expired temporary permissions.
- Number of active silences by service, severity, duration, and creator.
- Percentage of silences expiring on time; number of silences extended multiple times.
- Time to detect and recover after a misconfigured route/receiver change.
- Number of disabled rules/receivers lacking replacement monitoring.

Do not use a low silence count as the sole target. A team may legitimately need silences during maintenance. Look for anomalous behavior such as broad scope, long duration, missing reason, unauthorized creator, or repeated silences used to hide a broken rule.

## 14. Testing Permissions and Changes

Permission testing must include both positive cases and negative cases. Do not just prove that admins can do their job; prove that unauthorized users cannot act outside their scope.

| Role/scenario | Operation | Expected result |
|---|---|---|
| Checkout service owner | Edit checkout rule in production via workflow | Allowed within scope with corresponding review/approval |
| Checkout service owner | Edit another service's rule | Denied |
| Service owner | Edit default receiver or root route | Denied or allowed only as a proposal via protected workflow |
| On-call responder | Create silence for a specific alert within allowed TTL | Allowed; stores creator, reason, matchers, and expiry |
| On-call responder | Create long silence for all production pages | Denied or requires special approval |
| Unauthorized user | Disable alert rule or receiver | Denied and audit event recorded |
| Reviewer | Approve own change when policy forbids self-approval | Denied |
| CI service account | Deploy approved artifact | Allowed within pipeline scope |
| CI service account | Modify permissions or secrets outside its mandate | Denied |
| Break-glass identity | Perform emergency change with reason and duration | Allowed per policy; generates audit and requires post-review |
| Silence expires | Alert is still firing | Notifications resume via normal route |

Beyond permissions, test actual behavior: after a route changes, notifications reach the new receiver; after rollback, the old receiver works; after a silence expires, alerts are sent again; after a rule is re-enabled, the evaluator resumes evaluating it. Test both UI and API if both are used.

## 15. Runbook When Detecting Anomalous Changes or Silences

When a critical alert fails to reach the on-call team or a silence has an unusual scope, responders should:

1. Identify the alert, service, region, severity, and expected notification time.
2. Check alert state to distinguish whether the rule is not firing, notifications are silenced/inhibited, or the receiver is failing.
3. Inspect audit logs to find the creator, action, matchers, duration, and most recent route changes.
4. Verify whether the creator had permission and whether the change/incident reference is valid.
5. If suppression is erroneous, expire the silence or restore the route using emergency privileges; verify notifications reach a test receiver or the right team.
6. Assess the blind-spot window and look for incidents that may have been missed.
7. Revoke inappropriate permissions, preserve evidence, and initiate a post-incident review.

The runbook must specify how to contact the platform alert admin and incident commander. Never delete audit records or alter history to cover up a bad change.

## 16. Checklist Before Granting Permissions or Deploying Policy

- [ ] Roles are separated across rule author, reviewer, platform admin, on-call, and auditor.
- [ ] Permissions are bound to service/environment/resource scope; default deny when scope is missing.
- [ ] No self-approval for high-risk production changes.
- [ ] Root route, default receiver, and shared integrations have separate approval.
- [ ] Silences require narrow matchers, creator, reason, reference, and expiry.
- [ ] Broad/long silences and disable actions require approval or break-glass.
- [ ] Temporary permissions have TTL, MFA or strong auth, and are revoked after the task.
- [ ] Production configs go through version control/CI or have equivalent auditing.
- [ ] Audit logs capture actor, action, resource, before/after, timestamp, and outcome.
- [ ] Negative tests exist for out-of-scope access and positive tests for valid roles.
- [ ] Tests cover delivery, rollback, silence expiry, and alert restoration.
- [ ] Periodic reviews are scheduled for permissions, active silences, and disabled rules/receivers.

## 17. Completion Criteria

An alerting access-control policy is ready for operations when every action type has a clear owner and permission scope; rule-editing permissions are restricted by service; shared routing changes have proportional review and approval; silences require matchers, reason, owner, and expiration; rule or integration disabling is tightly controlled; and every change is traceable, testable, and reversible.

The goal of governance is not to slow down every change. The goal is to enable accountable people to do their necessary work within their assigned scope, while preserving evidence and recovery capability whenever a change degrades incident detection.
