# Managing Monitor Ownership, Tags, and Edit Permissions

A monitor with an accurate query can still become an operational weak spot if nobody is responsible for maintaining it, tags route notifications to the wrong team, or edit permissions are broad enough that unrelated users accidentally alter the configuration. Monitor governance must tie accountability, searchability, and operational permissions into a single verifiable workflow.

This lesson belongs to the **Notification Routing** chapter, focusing on ownership, monitor tags, and edit permissions in Datadog. All illustrative teams, services, metrics, and policies are self-constructed for the lab. The content guides learners to design and verify within their assigned scope; the article does not alter permissions, edit monitors, change organizational policies, or send real notifications.

## 1. Separate Four Questions Often Lumped Together

Before modifying settings, answer four questions separately:

| Aspect | Question to answer | Evidence to inspect |
|---|---|---|
| Ownership | Who is accountable for keeping the monitor useful and maintained? | Owning team, backup contact, and handoff process |
| Tags | Which service, environment, or purpose does the monitor belong to? | Metadata attached to the monitor, plus value conventions |
| Action permissions | Who may view, edit, or mute notifications? | Role permissions and resource-level restrictions |
| Routing | Who actually receives notifications for this transition/group? | Active recipients, templates, and notification rules |

A monitor linked to team `checkout-lab` does not prove that team's on-call responder received a Page. A `team:checkout-lab` tag is also not enough to conclude only that team can edit the monitor. You must inspect the ownership, access, and routing mechanisms configured in the organization.

On the other hand, do not claim tags never affect permissions. Datadog has Team-based Restriction Policies currently in Preview and Team-based mechanisms; when an organization adopts them, tags/teams can participate in permission policies. Refer to [Manage Your Access with Teams](https://docs.datadoghq.com/account_management/guide/teams-and-access/).

Therefore, the right approach is to inspect the actual active policies, rather than inferring permissions from tag names or assuming metadata changes never have side effects.

## 2. Ownership Is Maintenance Accountability, Not Just the Creator's Name

The creator indicates who created the resource; the operational owner is the person or team accountable for the monitor's goal, configuration, and lifecycle. The two roles may match initially and then diverge as staff or systems change.

A team owning a monitor should know:

- Which symptom or service/infrastructure goal the monitor protects.
- Which metric, log, or trace the query uses; what the unit and data scope are.
- The rationale behind the threshold, evaluation window, and missing-data behavior.
- Where notifications go, who acts as primary handler, and how recovery is handed off.
- Who can edit settings, who can mute during incidents, and how to reach backups.
- When to adjust, transfer, or retire the monitor.

For example, the checkout team owns the latency monitor for payment endpoints, while the platform team maintains the Datadog Agent. When latency spikes, checkout investigates the request path; when telemetry drops, platform can help restore the data source. A primary monitor owner and clear coordination path are needed, avoiding assigning multiple teams where each assumes another is responsible.

You do not need to turn every small edit into a new approval workflow. Pre-define the scope a team may edit autonomously, cross-impact cases needing coordination, and how change reasons are logged. Specific policies are agreed upon by the organization, not an automatic workflow Datadog infers from ownership.

## 3. Represent the Owning Team with a Stable Identity

Datadog Teams help organize resources by team. A team page has Resources and a separate On-Call configuration section; owned resources and on-call schedule settings must be verified separately. See [Team Management](https://docs.datadoghq.com/account_management/teams/manage/).

A lab ownership record might include:

```text
Monitor: [LAB] Checkout latency
Primary owner: checkout-lab
Telemetry coordination contact: platform-lab
Goal: detect latency requiring lab investigation
Authoritative configuration source: location designated by the group
Intake destination: verified lab route
Responder/team when primary owner is unavailable: per lab procedure
```

This is a responsibility description, not an API payload. When linking a team in the UI, choose the exact existing Team and verify its handle, membership, and managers. Similar display names do not guarantee the same team.

Prefer a team with a clear lifecycle over an individual's name in the title. Still, attaching a Team alone does not solve ownership if membership is stale, nobody reads the route, or nobody knows the monitor's goal.

Some foundational monitors span multiple services. For those, the platform team can own the shared configuration while specifying coordinating application teams. Do not attach `service:checkout` to a cluster-wide monitor just to reuse checkout's route if that metadata misleads readers about scope.

## 4. Distinguish Monitor Tags, Query Tags, and Group Tags

Three pieces of information may share the same key name while living in different places:

| Location | Example | Effect to understand |
|---|---|---|
| Tag attached to monitor | `team:checkout-lab`, `env:lab` | Describes the monitor resource; may participate in search, rules, or matching policies |
| Filter in query | `{env:lab,service:checkout}` | Selects the telemetry queried |
| Grouped dimension | `by {host}` | Creates value groups for query/config evaluation |

Datadog defines the monitor's `tags` field separately from the `query` field; see [Monitors API — Create a monitor](https://docs.datadoghq.com/api/latest/monitors/create-a-monitor/). Adding metadata to a monitor does not alter the measurement's filter.

Self-constructed query example for a lab metric, hypothetical unit milliseconds:

```text
avg(last_5m):avg:lab.checkout.duration_ms{env:lab,service:checkout} > 300
```

Corresponding metadata could be:

```json
{
  "tags": [
    "env:lab",
    "service:checkout",
    "team:checkout-lab",
    "monitor_purpose:latency"
  ]
}
```

These are only two illustrative fragments, not a complete monitor creation payload, and have not been executed. The metric, window, and threshold are not production recommendations.

If metadata remains `env:lab` while the query is edited to `env:prod`, the monitor may evaluate production while people searching metadata or rules treat it as lab. If the query correctly says `env:lab` while metadata gets tagged `env:prod`, routing or resource management can fail in the opposite direction.

When changing tags, always ask "where does the tag live?" first. Editing metadata tags to help find monitors does not fix missing tags on incoming telemetry. Changing dimensions in the query can also change group counts and alerting behavior; that is an evaluation logic change requiring separate review.

## 5. Build a Small, Meaningful Tag Convention

A good tag set serves search, assignment, and policies that are genuinely needed. There is no need to copy every host or container tag onto the monitor.

Example lab convention:

| Illustrative key | Sample value | Lab design rule |
|---|---|---|
| `service` | `checkout` | Stable service name matching target scope |
| `env` | `lab` | States environment matching how the monitor is used |
| `team` | `checkout-lab` | Matches real Team and active ownership convention |
| `monitor_purpose` | `latency` | Classifies goal from an agreed category list |
| `managed_by` | `platform-config` | Indicates where configuration maintenance lives |

`monitor_purpose` and `managed_by` are self-constructed conventions, not universal Datadog required keys. Do not treat a tag name as an automation guarantee without a mechanism that actually reads and enforces it.

The convention should also define edge cases:

- Which value do multi-environment monitors use, or should they split into separate monitors?
- Who owns multi-service shared monitors, and do they really need a single-value `service` tag?
- Who updates ownership when a service moves teams?
- How are legacy values renamed so search and routing rules are not left orphaned?
- Which tags can be dropped, and which must stay for active policies or integrations?

Avoid putting personal emails, credentials, request IDs, or user content into monitor governance tags. Such values rarely help stable ownership and can make metadata hard to manage or leak information.

Monitor governance tags and tags on custom metrics are two separate layers. Adding a tag onto a monitor does not increase metric timeseries counts; conversely, modifying instrumentation to emit extra tags on telemetry has its own cardinality/ingestion impact that must be assessed per product settings.

## 6. Use Tag Policies to Enforce Conventions

Datadog Monitor Settings has three tag policy modes: required key with values from a list; required key allowing free-form values; or optional key where, if present, the value must be valid. Policies apply to all monitors in the organization. See [Monitor Settings — Tag policies](https://docs.datadoghq.com/monitors/settings/#tag-policies).

Hypothetical design:

| Lab policy | Meaning |
|---|---|
| Require `env`, accepting only agreed values | Avoid multiple spellings of environment causing governance scope drift |
| Require key describing owner per org model | Prevent creating new resources lacking assignment metadata |
| Optional monitor purpose; if present must be in list | Support classification without forcing every monitor type into one mold |

Syntactically valid tags do not guarantee real ownership. A `team:checkout-lab` value may be spelled right while the team has no remaining managers or does not own that service. Policy validation and operational verification complement each other.

Existing non-compliant monitors continue alerting/notifying, yet tags must be fixed to satisfy the policy before editing other settings. Therefore, rolling out a policy requires checking impact on existing resources rather than assuming a new policy automatically halts non-compliant monitors.

Permission to edit org configuration policies differs from permission to edit a monitor. Compare `monitor_config_policy_write` in [Role Permissions — Monitors](https://docs.datadoghq.com/account_management/rbac/permissions/#monitors). In exercises, only design policies unless the assigned scope includes changing org policies; do not turn on an org-wide policy just to fix one lab tag.

## 7. Read Underlying Permissions by Required Action

Role permissions form one layer of effective access. Datadog lists individual monitor permissions; do not infer permissions solely from a role's display name. Refer to [Datadog Role Permissions — Monitors](https://docs.datadoghq.com/account_management/rbac/permissions/#monitors).

| Permission | Action scope to distinguish |
|---|---|
| `monitors_read` | View monitors |
| `monitors_write` | Edit, delete, and resolve individual monitors |
| `monitors_downtime` | Set downtimes to mute, while also satisfying permissions on the monitor |
| `monitor_config_policy_write` | Manage monitor configuration policies |
| `monitor_notification_rules_write` | Manage monitor notification rules |

Someone needing to read configurations for investigation does not inherently need org-wide policy management permissions. Someone needing to adjust one monitor also does not necessarily need permission to edit rules affecting multiple teams.

A lab assignment design example:

| Job role | Actual need | Question before granting access |
|---|---|---|
| Reader | Read required states and settings | Do they genuinely need edit actions? |
| Checkout lab maintainer | Edit monitors within team scope | Which monitors fall under their responsibility? |
| On-call responder | Investigate and possibly mute per procedure | Can muting be separated from editing config in this org? |
| Policy administrator | Maintain tag/routing/access standards | Are cross-team impacts clear? |
| Automation | Apply managed configurations | What are the identity, scope, and permitted resources? |

This is a needs matrix, not five mandatory built-in roles in the product. When implementing, inspect actual roles and permission grants held by the accounts.

If a user is denied access, distinguish missing underlying permissions from resource-level restrictions. Adding an overly broad base permission to fix every access error can over-privilege users while still failing to explain monitor-level restriction policies.

## 8. Restricting Permissions on Individual Monitors

Datadog allows restricting actions on a monitor by Team, role, or user; restrictions apply across both UI and API. By default behavior, the creator holds edit rights. See [Configure Monitors — Permissions](https://docs.datadoghq.com/monitors/configuration/#permissions).

Levels on a restricted monitor to distinguish:

| Resource level | Described capability |
|---|---|
| Viewer | View monitor |
| Muter | View and mute; cannot edit/delete |
| Editor | View, mute, edit, and delete |

Muter and downtime access controls are currently marked Preview in documentation; organizations without Muter must check the supported model. Do not promise that every account can grant mute-only access through the same UI.

In an authorized lab environment, the documented flow is opening **Define permissions and audit notifications → Edit Access → Restrict Access**, choosing principals and access levels. The dialog requires keeping at least one role or team that the configurator belongs to as Editor before saving. See [Granular access controls for monitors](https://docs.datadoghq.com/monitors/configuration/#granular-access-controls).

Before saving, reconcile against the desired model:

```text
Checkout lab monitor
- Confirmed maintaining team: appropriate edit permissions
- Read-only users: cannot edit configuration
- On-call responders: necessary handling permissions per available mechanism
- Config deployment identity: permissions matching governance workflow
- Permission recovery path during handoff: accountable principal exists
```

This checklist does not grant base permissions. Conversely, having appropriate base permissions does not mean bypassing monitor restrictions. Verify actions under the real working identity, not solely from an admin account that can open the Edit button.

Edit restrictions help govern changes; they should not be described as automatically hiding all monitor content or telemetry from others. Read permissions and data access controls must be verified at their respective layers.

## 9. Mute Permission Differs from Changing Alert Logic

Muting silences notifications per the active mechanism; it does not fix the error source or prove the system is healthy. An on-call responder may need to mute partially during a maintenance window without needing to change queries, thresholds, or delete monitors.

Under current monitor permission rules, muting also requires **Manage Downtimes**; Viewer permission on a monitor is not enough to mute via downtime. Where Muter is available, it can separate this capability from edit rights. Compare [Monitor access levels](https://docs.datadoghq.com/monitors/configuration/#access-levels).

When designing on-call permissions, document clearly:

- Which targets are allowed to be silenced: a single group or a broader scope?
- Where are mute duration and reason recorded?
- Who monitors expiration or restoration of notification delivery?
- If thresholds/queries need changing, who is the config owner to escalate to?

Do not grant Editor permission just for mute convenience if the organization has an appropriate mute-only mechanism and defined need. If none is available, document the existing limitation accurately and assign handling per current processes; do not pretend a permission exists that the product does not support on that account.

In a multi-group monitor, responders must understand the scope of their action beforehand. The goal "temporarily quiet noise from a lab host" differs from silencing the entire service. That is an operational duty beyond whether the UI lets you click the button.

## 10. Team Membership Is Part of Access Governance

If resource permissions are granted to a Team, who can join that Team becomes an access-control question. Per [Team Management — Team modification permissions](https://docs.datadoghq.com/account_management/teams/manage/#team-modification-permissions), invite-only teams can serve as access-control recipients; open teams that let anyone in the organization edit membership cannot be used that way.

Do not pick a Team as a principal while ignoring who can add members. Verify:

| Governance item | What needs to be known |
|---|---|
| Team members | Who genuinely needs access to the monitor? |
| Membership managers | Who can add/remove members and under what process? |
| Parent/child teams | Are any permission inheritance settings involved? |
| Identity sync source | Is membership managed directly or synced from an identity provider? |
| Offboarding members | Do other roles or individual grants still retain access? |

Leaving a Team does not prove someone lost all access if they still hold grants via another role or individual grant. Conversely, a new member may remain blocked if base roles, resource permissions, or data permissions do not meet requirements.

Team-linked Roles and Team-based Restriction Policies have their own support statuses. Check [Manage Your Access with Teams](https://docs.datadoghq.com/account_management/guide/teams-and-access/) and confirm which mechanisms the organization has enabled. A `team` tag used for UI filtering does not prove that same mechanism governs access permissions.

When transferring a service to a new team, hand over ownership, valid membership/principals, and routing together. Changing only the team name in the description leaves old grants or old notification paths behind if they are managed separately.

## 11. API and Automation Must Follow the Same Accountability Model

A monitor deployed by a pipeline still needs an operational owner. The automation account creating the resource does not replace the team deciding the goal and responding when configs miss alerts.

Datadog provides `restricted_roles` to restrict by role; `null` opens editing to users with appropriate Monitors Write permissions, not to the public. The Restriction Policies API supports team/user management beyond roles; mute-only uses the corresponding policy mechanism rather than being inferred from `restricted_roles`. See [How to set up RBAC for Monitors](https://docs.datadoghq.com/monitors/guide/how-to-set-up-rbac-for-monitors/).

No API calls or credentials are needed to complete this design exercise. When implementing real automation, specify:

1. Which identity executes requests and who manages that identity.
2. Which permissions/scopes and restrictions are needed to modify the right resources.
3. Which file or system is the team-recognized source of truth.
4. How temporary UI edits are handled when the pipeline next reapplies configuration.
5. How failed requests, drift, and unintended edits are detected.

Datadog service accounts are non-interactive identities that can own application keys; using them for automation avoids depending on personal application keys that stop working when an individual is disabled. Refer to [Service Accounts](https://docs.datadoghq.com/account_management/org_settings/service_accounts/). A service account still needs appropriate permissions and accountable managers; it is not automatically an administrator.

If a pipeline treats a file as source of truth, UI edits may be overwritten on the next deploy depending on pipeline design. During emergency fixes, valid changes should be brought back into the managed source or recovery steps agreed upon. Attaching a `managed_by` tag does not create synchronization between the UI and a repository.

Do not share personal keys so another team can "edit on your behalf." Hand over resource permissions and deployment identities via established governance mechanisms, keeping secrets in designated stores.

## 12. Monitor Permissions Do Not Replace Sensitive Telemetry Controls

Monitor view/edit permissions, direct telemetry read permissions, and content exposed in notifications are separate layers to review. Permission to edit a monitor does not grant permission to read all logs in Explorer; permission to read certain logs also does not define all data a monitor can evaluate.

Specifically, [Data Access Control — Monitors](https://docs.datadoghq.com/account_management/rbac/data_access/#monitors) notes that monitors run under a system user with full data access, while users querying directly are bounded by their own data permissions. Therefore, govern who can create/edit monitors reading sensitive data and what content they emit; do not assume a monitor only sees what its creator sees in Explorer.

Self-constructed example: a team maintaining an error-counting monitor needs to protect customer data. The message only needs service, environment, symptom, and the appropriate investigation link. Copying raw logs containing customer payloads into a broad channel creates data copies in places not controlled like the original source.

When reviewing a monitor change, ask:

- Does the query reach data beyond the protected target?
- What information could the message, snapshot, or template variables expose?
- Who can read the notification destination, including people blocked from opening source logs?
- Does the handling team have permission to access needed investigation resources within their assigned scope?

Do not fix a responder's inability to open logs by arbitrarily granting broad permissions or copying all data into messages. Choose permission grants and context fitting the investigation goal.

## 13. Assess How Tags and Ownership Impact Routing

Monitor notification rules match on the notification tagset, rather than simply reading names in the title. Recipients can come from rules outside the message; see [Monitor Notification Rules](https://docs.datadoghq.com/monitors/notify/notification_rules/).

If rules rely on `team`, `service`, or `env`, editing metadata can alter destinations per active rule configurations. For multi-group monitors, check per relevant group/transition and Recipient Summary; do not assume every filter in the query turns into the same routing metadata set.

Example changing owning team from `checkout-lab` to `commerce-lab`:

| Component | What to reconcile during handoff |
|---|---|
| Team linked to monitor | Is the new team truly the owner accepting accountability? |
| Monitor tag `team` | Is it used by rules, permission policies, or management tools? |
| Query | Does the detection scope change, or only the maintainers? |
| Recipients in message | Are old handles written directly inside the template? |
| Recipients from rules | Which rules apply before/after the change and on which groups? |
| Access principals | Who can edit/mute after ownership changes? |
| Related resources | Do runbooks, dashboards, and data read permissions need handoff? |

Do not attach every team name variant "to guarantee a match" if they create conflicting signals. Establish clear conventions for whether multi-owner monitors are supported and which source governs actual routing.

When an organization uses dynamic routing, eligibility conditions and service/Team configs also participate. Documentation currently marks dynamic routing as Preview; verify whether the account uses it before relying on it for handoff.

Editing tags may not alter threshold breaches yet still changes who learns about incidents or who holds edit rights. Hence metadata is operational configuration with impact, not merely decoration for the monitor list.

## 14. A Clearly Scoped Change Workflow

The following workflow is suggested for lab teams and can be adapted to existing organizational practices. It links change intent with evidence to retain.

1. **Pin down the problem.** Are you fixing a wrong owner, missing tag, overly broad permissions, or an on-call responder unable to act? Do not bundle everything into one hard-to-explain edit.
2. **Identify the exact resource.** Use monitor ID, organization/site, and environment; matching titles are not enough.
3. **Record prior state.** Capture ownership, tags, query, recipients, and related access policies via authorized management methods, without secrets.
4. **Define desired state.** Who is accountable, who edits/mutes, who reads only, where notifications go, and which policies apply.
5. **Check cross-impacts.** Inspect routing rules, tag policies, deployment identities, and who must retain access after saving.
6. **Execute within assigned scope.** Favor one resource or a small defined set before applying in bulk.
7. **Verify outcome and hand off.** Check saved settings, needed effective permissions, and affected notification paths; record unverified parts.

If only changing ownership, avoid accidentally changing windows, queries, or thresholds at the same time. If the goal genuinely requires changing multiple components, document their relationship and expected outcome.

Rollback plans must also be concrete. "Change the tag back" is insufficient once role principals, routing rules, or deployment sources changed. State which component goes back to which state and who still holds permission to do it.

Having permission to act does not determine change authority. An engineer holding Editor via a support role must still follow agreed team boundaries. Conversely, a business owner lacking edit rights needs an appropriate coordination channel, not a colleague's shared account.

## 15. Track Who Changed Settings and What Changed

Auditing helps when current state fails to explain a past alert or when permissions/tags change unexpectedly.

If the organization has Audit Trail enabled and learners hold view access, monitor changes can be filtered using the official example:

```text
@evt.name:Monitor @asset.type:monitor @action:modified
```

Then use facets such as Asset ID to narrow down to the exact monitor and timeframe. Documentation guides inspecting the actor, summary, and **Inspect Changes (Diff)**; see [Track Monitor Access and Configuration Changes](https://docs.datadoghq.com/account_management/audit_trail/guides/track_monitor_access_and_configuration_changes/).

This is an illustrative lookup query, not executed in this lesson. Do not assume infinite history retention or identical capabilities on every account; record the timeframe and actual observed evidence.

When reading a change, connect it to impact:

| Change | Operational question |
|---|---|
| Owner/Team | Did the new team confirm responsibility and appropriate access? |
| `env`, `service`, `team` | How were routing, search, or access policies affected? |
| Access restriction | Were unexpected grants added, or did maintainers lose access? |
| Query/threshold | Was this an intended logic change or an unintended side edit? |
| Recipient/rule | Do trigger and recovery paths remain appropriate? |

Datadog also provides audit notification settings for monitor edits under the editor's permissions/audit section. If used, document who receives them and note that enabling them can emit notifications per config. Audit notifications are an observation signal, not a replacement for edit restrictions or handoff workflows.

A log showing who edited something does not prove the edit met the right goal. Review the reason, before/after settings, and related results. For edits via service accounts, the pipeline team must help link automated identities to specific deployments or change requests within available logging capabilities.

## 16. Illustrative Scenario: Naming a Team Without Controlling Access

Suppose the lab has a checkout latency monitor. The creator attached `team:checkout-lab` assuming only that team could edit it. An engineer from another team still modified the query because effective permissions had not been restricted as the creator assumed.

This scenario does not show Datadog ignoring ACLs. The first hypothesis to test is which ACL/policies actually exist, instead of treating a tag as an ACL.

An analysis sequence:

1. Identify the monitor ID and read its current access state.
2. Verify base roles of the editing identity and permitted principals on the monitor.
3. Check whether the organization has an active Team-based Restriction Policy or only metadata tags.
4. Cross-check audit records to see what changed and when.
5. Design grants for the maintaining team and handling capabilities for responders based on real needs.
6. After authorized edits, verify both allowed cases and denied cases.

Next, suppose the monitor carries metadata `env:lab` yet its query points to production. Updating ACLs lowers the risk of further unintended edits, but does not fix the wrong existing query scope. The owner must review logic, scope, and notification paths with accurate facts.

Finally, if the team transitioned from checkout to commerce yet the message still holds checkout handles, changing the linked Team will likely not remove old handles hardcoded in the template. Routing must be handed off separately.

These examples are self-constructed and make no claims about real accounts. They illustrate three tasks needed together: fixing bad state, governing edit permissions, and confirming who retains maintenance accountability.

## 17. Practice Exercise with a Lab Monitor

The goal is producing a verifiable ownership dossier, tag contract, and permission matrix. There is no need to alter org-wide roles or policies to finish the design portion.

### Step 1: lock down the target and owner

Select one lab monitor within assigned scope, or use a hypothetical description if lacking account access. Record reference monitor ID if available, site, service, environment, goal, and primary owner.

Read the query to separate data scope from governance tags. If grouped, list relevant dimensions; do not guess them from the title.

### Step 2: write the desired-state table

The example below is a lab design, making no claims about real users' permissions:

| Identity/role | View | Edit config | Mute | Notes |
|---|---|---|---|---|
| Lab reader | Per granted read access | Not needed | Not needed | Investigates authorized info only |
| Checkout lab maintainer team | Yes | Yes within assigned scope | Per valid access mechanism | Owner of goal and configuration |
| Lab responder | Yes | Not needed by default | If assigned and supported | Consider Muter and Manage Downtimes |
| Deployment identity | Enough for workflow | Managed resources only | Only if workflow requires | Do not use shared personal accounts |

Explicitly record capabilities absent in the organization, e.g., Muter not enabled. Do not mark "mute-only separated" just because the ideal table model includes that column.

### Step 3: draft the tag contract and review routing

Propose metadata consistent with the goal, such as `env:lab`, `service:checkout`, the matching real Team, and a purpose classification. Check existing policies; propose org policy edits only if inside assigned scope.

Identify whether recipients come from the message or notification rules. If changing Team/tags, record expected before/after destinations and transitions needing retesting. Flag production-related paths so they stay excluded from lab testing.

### Step 4: verify permissions appropriately

Prefer inspecting effective permission configurations and using test identities provisioned for the lab. If the exercise allows testing edits, make a small reversible edit on a lab monitor and verify that exact change. Do not try deleting real resources or bypassing restrictions to "prove it blocks."

Include both positive and negative cases: assigned maintainers can perform needed tasks; read-only users cannot edit outside design. If inspecting only via an admin account, note that reader/responder behavior was not directly verified.

Muting or sending test notifications has separate side effects and must be inside exercise scope. Testing edit permissions does not require causing incidents, silencing alerts, or paging responders.

### Step 5: record outcomes and remaining gaps

Separate conclusions:

- Is ownership confirmed by the team or merely labeled?
- Do tags comply with conventions and match target scope?
- Is the desired access policy saved; which identities were verified?
- Is routing impacted and to what extent was it tested?
- Does the automated config source need updating to prevent overwrites?

The exercise succeeds when learners can explain who is accountable, who can act, and which evidence supports each conclusion. One valid tag or a screenshot of a permissions dialog does not answer all of those questions.

## 18. Maintaining the Inventory and Handling Team Changes

Monitor List supports search and management actions, including bulk tag and Team edits. See [Monitor List](https://docs.datadoghq.com/monitors/manage/) and [Search Monitors](https://docs.datadoghq.com/monitors/manage/search/). Start by searching/reading resources in the right scope; do not select all to bulk edit before confirming the affected set.

An inventory review can look for these problem categories:

| Problem category | What needs clarification |
|---|---|
| Unclear owner | Which team confirms the goal and accepts maintenance accountability? |
| Missing or conflicting tags | Is metadata wrong, contract missing, or query scoped differently than expected? |
| Only one individual holds needed access | Is there a handoff plan and backup principal? |
| Stale grants after team transfer | Which users/roles still hold access through other sources? |
| Pipeline-managed monitor edited out-of-band | Which change is valid and what will the next deploy do? |
| Stale routing | Which template, rule, or team setting still points wrong? |
| Monitor no longer serves a goal | Are there dependencies or obligations to address before retiring? |

Do not delete a monitor just because you do not recognize the owner's name. It might protect an under-documented goal or feed other resources. First find the responsible party and assess the decision's impact.

When members leave a team or a service changes owners, hand over using stable team/role identities and audit personal grants, automated credential sources, routing, and investigation docs. Do not bulk-revoke credentials or strip grants without knowing which identity deploys configs.

When applying bulk edits, use a monitor set identified by ID/scope and preserve before/after reconciliation. The same tag can serve different routing or policies across teams; changing a common value can affect more than anticipated.

Governance metrics such as percentage of monitors with confirmed owners or count of unexplained grants can help prioritize work. They do not prove monitors accurately detect incidents; alert quality assessment requires separate evidence of behavior and goals.

## 19. Monitor Governance Record Template

Use this template to connect ownership, tags, access, and routing in a single handoff record:

```text
Monitor ID / organization / site:
Name and goal to protect:
Service / environment / query scope / grouping:
Primary owner and coordinating teams:
Backup contact or handoff procedure:
Monitor tags and meaning of each key:
Authoritative config source; deployment identity if any:
Required role permissions:
Principals and access levels on resource:
Does Team membership/policy participate in access:
Mute scope and accountable watcher:
Direct recipients and related notification rules:
Transitions/groups tested for routing:
Telemetry read access and context exposed in notifications:
Change timestamp, rationale, and before/after evidence:
Verified identities/actions; unverified portions:
Rollback method and principals still authorized to execute:
Triggers requiring review when service, team, or policy changes:
```

The record holds no tokens or secrets. It needs enough detail for a new owner to find settings, understand the goal, and know their responsibilities.

Ownership ensures monitors have maintainers; tags organize, search, and drive matching rules; edit restrictions bound who can change behavior. Governing all three together, then checking routing and data permissions, keeps metrics, logs, and traces serving the right operations teams across system changes.
