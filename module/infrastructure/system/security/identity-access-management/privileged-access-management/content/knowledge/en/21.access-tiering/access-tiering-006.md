# Separating security tool admins

## 1. Why does security tool administration need to be separated?

A security tool admin is a human or automation identity with administrative permissions over a security tool. Scope may include EDR configuration, SIEM log sources, SOAR playbooks, scanners, credential management platforms, or identity integrations.

These tools often possess broad visibility, execute operations across many endpoints, or use special credentials. Consequently, tool administration permissions can create greater impact than their title implies. An account not named “Domain Admin” can still impact identity systems if it controls a tool capable of administering those systems.

In Privileged Access Management (PAM), separating security tool admins aims to constrain control scope, avoid bundling operational rights with rights to alter monitoring mechanisms, and preserve traceability during incidents.

After this lesson, learners will be able to:

- Determine sensitivity levels of tool permissions based on actual impact capabilities.
- Distinguish analysts, responders, content engineers, and platform administrators.
- Separate accounts, scopes, access paths, and automation identities.
- Apply JIT, approvals, and change controls to sensitive operations.
- Test effective permissions and protect independent evidence.

## 2. Scenario: one account administers every layer

A security team has a shared group used to read alerts, isolate endpoints, edit detection rules, manage connectors, and grant additional permissions in the console. Some members also use that same account to administer the operating system and log store.

This design is convenient at first, yet creates many overlapping capabilities. One compromised identity can alter detection mechanisms and then act on endpoints. A single configuration error can affect the entire environment instead of one resource group.

If the same identity also administers where audits are held, investigating that very identity's changes becomes difficult to assure. Separating duties solely through paper responsibility descriptions fails to address bundled technical permissions.

A better design divides capabilities by job function, identifies operations requiring temporary privileges, and controls which path each identity may use. This does not require every organization to assign a separate person to every button; the goal is reducing standing privileges and avoiding unevaluated permission combinations.

## 3. Tiering by control capability, not product label

Before assigning a tier, ask what the tool can do and on which systems:

- Does it run tasks or change configurations on endpoints?
- Does it manage agents, update packages, or broadly deployed scripts?
- Does it use or issue credentials accessing other systems?
- Does it modify identity policies, assign roles, or alter authentication methods?
- Does it read, alter, halt collection of, or destroy critical evidence?

Microsoft places administration of management or security tools with agents on highly sensitive systems within scope requiring commensurate privileged access protection. The design implication is that indirect control relationships must be evaluated, not merely an account's direct sign-in rights. [Guidance on privileged access security levels](https://learn.microsoft.com/en-us/security/privileged-access-workstations/privileged-access-security-levels).

Do not assume everyone reading alerts belongs in the same tier as someone able to deploy enterprise-wide tasks. Conversely, do not place a console in a less sensitive tier simply because it is called a “monitoring” tool.

Organizations must define their own tiering rules. Microsoft's enterprise access model extends the traditional AD tier model across control, management, and data/workload planes. Therefore, legacy tier numbers should not be copied verbatim onto every cloud service while ignoring control meaning. [Enterprise access model](https://learn.microsoft.com/en-us/security/privileged-access-workstations/privileged-access-access-model).

## 4. Mapping a tool's indirect permission graph

A simple relationship diagram helps visualize blast radius:

```mermaid
flowchart LR
    A[Tool platform administration] --> C[Console and policies]
    C --> G[Agents or integrations]
    G --> E[In-scope endpoints and servers]
    A --> P[Playbooks or automation content]
    P --> I[Execution identity]
    I --> R[Resources the identity is permitted to act on]
    C --> L[Log and evidence flows]
```

Every arrow must be verified. Not every tool possesses all capabilities in the diagram, and a capability may be constrained by configuration or role.

In particular, permission to edit a playbook can create impact matching the playbook execution identity's permissions, even if the editor lacks a corresponding direct role on target resources. Agent update permissions must likewise be examined based on where agents have rights to operate.

The underlying platform beneath the console must also be examined: cloud tenant, server hosting the tool, configuration database, package store, release pipeline, IdP, and recovery system. Separating roles inside the application may be insufficient if the same person still holds full privileges over the underlying server or subscription housing that application.

## 5. Dividing duties into capabilities

Start from real tasks, then map to platform-supported roles. Do not treat role names as sole proof that scope is appropriate.

| Work group | Required capabilities | Capabilities that should not be bundled by default |
|---|---|---|
| Security analysis | Read appropriate data, triage, and update incidents | Administer IAM, alter retention, or configure protection across all endpoints |
| Incident response | Perform authorized actions on target scope | Edit arbitrary policies or use unrelated credentials |
| Detection engineering | Author, test, and release content per workflow | Disable evidence for that very change |
| Platform administration | Operate connectors, service configuration, and permitted updates | Self-grant full privileges bypassing controls |
| Access administration | Assign permissions per authorized decision | Perform routine security tasks using IAM admin privileges |
| Evidence management | Protect storage and support retrieval per duty | Arbitrarily alter or delete trails related to one's own activity |

The table reflects design intent and does not claim every product ships with exactly six roles. If a product offers only broad roles, excess permissions, compensating controls, and risk-reduction options must be identified.

A practical example is Microsoft Sentinel having separate roles for viewing data, managing incidents, editing resources, and running playbooks. Documentation also warns that permissions are cumulative across roles assigned to the same principal. Therefore, effective permissions must be evaluated rather than inspecting only a newly added restrictive role. [Sentinel roles and permissions documentation](https://learn.microsoft.com/en-us/azure/sentinel/roles).

## 6. Illustrative permission separation matrix

Suppose an organization operates a SIEM, an endpoint tool, and SOAR. Capabilities in the table are illustrative internal names, not vendor roles:

| Identity/work | Read alerts | Scoped endpoint response | Edit detection content | Edit integrations/platform | Assign administrative rights |
|---|---|---|---|---|---|
| Analyst | Per permitted data | No by default | Propose or test if granted separately | No | No |
| Incident responder | Per incident | Conditional, exact endpoint group | No by default | No | No |
| Detection engineer | Per development scope | No by default | Per release workflow | Only necessary parts if granted separately | No |
| Platform operator | Per operational need | No by default | No by default | Scoped tasks, JIT when appropriate | No by default |
| Access administrator | Only data needed for provisioning | No | No | No by default | Per workflow and scope |

A table alone cannot guarantee separation. Nested groups, inherited cloud roles, local accounts, API tokens, service principals, and permissions beneath the application must be reconciled.

Data read rights also require scope. Alerts, logs, and artifacts may contain personal information, business data, or accidentally logged secrets. “Read-only analyst” does not mean reading all data across all environments.

Response actions also carry operational impact: isolating an endpoint or blocking a critical object can cause disruption. Responder scope and authority must be designed proportionally rather than assumed lower-risk than every configuration task.

## 7. Separating identities and usage paths

One person may hold multiple responsibilities, yet should not always perform everything using one identity holding all privileges. Individual identities can be used for routine work alongside dedicated administrative identities for tasks requiring high privilege, according to organizational architecture.

Identity separation must be paired with usage paths:

- Tool administration identities are used only from permitted devices and channels.
- Do not use sensitive administrative sessions to read email or do unrelated work.
- Do not share administrative accounts or credentials across an entire team.
- Do not merge application tokens, browser profiles, and recovery methods in ways that defeat separation.

Two different usernames belonging to the same standing full-privilege group create no meaningful boundary. Similarly, two accounts do not guarantee separation of duties if the same person can self-approve and execute controlled changes.

Source devices, MFA, and posture must meet the task's protection level. Completing MFA does not shrink the blast radius of a very broad role; it only satisfies part of the authentication requirement.

## 8. Partitioning tools by resource and sensitivity level

An enterprise-wide tool can touch systems at different sensitivity levels. Evaluate scope-separation capabilities across roles, device groups, workspaces, tenants, or deployment models.

Responder rights can be designed for workstation groups without granting the same capability on identity systems. Operations on more sensitive system groups require commensurate identities, access paths, and approvals.

Do not separate display screens alone. If an API or automation identity still holds permissions across every resource group, UI partitioning may fail to constrain real actions.

Options such as separating instances or management tenants can help when a product cannot guarantee needed scoping, yet increase operational and reconciliation demands. Evaluate by control relationships rather than treating this as mandatory for every organization.

The goal is preventing a lower-assurance administrative domain from controlling a higher-protected domain via an intermediary tool. Also ensure centralized data or connectors do not silently reconnect the scopes just separated.

## 9. Using PAM to grant tool administration privileges per task

For infrequent and sensitive tasks, JIT permissions can be granted instead of standing administrative rights. Requests must specify the tool, tenant or instance, capability, resource set, duration, and business justification.

Example:

```text
Task: update connector configuration per CHG-LAB-106.
Platform: security-platform-lab-a.
Scope: payment application connector in staging.
Permission: edit configuration of the specified connector.
Duration: 20 minutes within the lab change window.
Conditions: individual identity, compliant device, MFA per policy,
            scoped approval, and change evidence retention.
```

This is an operational example, not product configuration. If the actual role allows editing every production connector, scope divergence must be resolved before calling this least privilege.

When using a vault, grant only the ability to retrieve or use the exact required credential. Do not grant read rights over the entire vault merely because the user needs to administer one tool. If credentials can be used via proxy or injection mechanisms, verify which capabilities the user receives and which evidence is retained.

When permissions expire, reconcile effective roles, remaining sessions, and tokens. Clearing an active state in PAM does not by itself prove a long-lived API token has lost validity in the console.

## 10. Controlling sensitive changes inside security tools

Certain changes require dedicated controls because they can weaken protection or expand privileges:

| Change | Risk to evaluate | Controls to consider |
|---|---|---|
| Disable rule or add exclusion | Reduced detection capability | Change justification, scope, expiry, post-application reconciliation |
| Edit agent config or deployment package | Multi-endpoint impact | Content review, release source, target set, and rollback plan |
| Edit connector or log routing | Data loss or misrouting | Source/destination testing, credential rights, and flow monitoring |
| Edit playbook | Changes actions under runtime rights | Separate authoring–approval–release and inspect execution identity |
| Assign role or create token | Creates new persistent access | Provisioning workflow, scope, expiry, and inventory |
| Change retention or audit location | Impacts evidence | Separate governance responsibility and suitable storage controls |

Not every change requires the same number of approvers. Design must align with risk and include clear emergency branches. However, proposers must not bypass mandatory separation-of-duties requirements simply by using another account.

After changes, inspect both saved configuration and actual behavior. A connector showing `enabled` does not prove data still reaches the right store; an existing detection rule does not prove the intended revision is running.

## 11. Automation identities: the frequently overlooked part

Separating human rights while keeping one shared full-privilege service principal still leaves a very broad control point. Automation identities must be inventoried alongside permissions, owners, purposes, and usage locations.

Specifically, distinguish:

- Who can author automation content.
- Who can publish or swap running revisions.
- The execution identity and permissions on target resources.
- Who can modify permissions or credentials of the execution identity.

If a playbook editor can exercise full runtime permissions through new content, the playbook-editing role must be evaluated by that impact. Do not check only whether this person is directly assigned a resource-administration role.

Automation identities can be split by tool, environment, and task type. Use credentials or workload identities with appropriate lifecycles; constrain issuance and usage locations. Do not store full-privilege credentials in repositories, personal scripts, or tickets.

For credentials that must remain long-lived due to platform limits, apply vault management, procedural rotation, and dependency reconciliation. Do not assert all components can use short-lived credentials if real integrations do not yet support them.

## 12. Protecting evidence independently from tool modifiers

Tool administrators may need to view logs for operations. That differs from being able to arbitrarily edit or delete all evidence of their own activity.

Designs should consider forwarding critical audits to independently controlled storage, restricting retention changes, and monitoring pipeline changes. If using immutable storage features or equivalent protections, verify configurations and permissions capable of altering that mechanism.

Do not separate rights inside the application while overlooking storage admins, cloud owners, or encryption-key holders underneath. Control over evidence-storage infrastructure also belongs to the permission graph requiring evaluation.

Events must link principal, session or token, task, scope, configuration version, approval, and outcome. Do not log full passwords, private keys, or tokens merely to build correlation.

When an audit source stalls, pipeline health alerts are needed. Having zero alerts from a tool that stopped reporting is not proof everything is normal.

## 13. Checking effective permissions instead of only desired roles

When implementing permission separation, list every path granting privileges to a principal: direct roles, nested groups, inherited roles, federated identities, local accounts, and infrastructure permissions.

A restrictive role does not cancel a broad role remaining at tenant or subscription level. An account whose rights were removed in the UI may still retain previously created API tokens or sessions depending on platform behavior.

An intent policy description might look like:

```json
{
  "subject_reference": "idp-lab:user-an-secops",
  "capability": "endpoint-response-limited",
  "allowed_resource_group": "workstation-lab-group-a",
  "excluded_sensitive_scope": "identity-control-systems",
  "activation": "approved-jit-request",
  "maximum_duration_minutes": 15,
  "prohibited_capabilities": [
    "role-assignment-manage",
    "organization-wide-protection-configure",
    "audit-retention-manage"
  ]
}
```

The JSON is an illustrative contract, not deployment syntax. Prohibited items must be enforced by appropriate mechanisms; listing a capability in `prohibited_capabilities` does not automatically override permissions granted from another system.

If the platform lacks explicit deny or cannot separate to the desired scope, design differently and disclose limits. Do not mask gaps with a restrictive-sounding custom role name.

## 14. Revocation, job changes, and emergency access

When users change responsibilities, check standing privileges, JIT eligibility, groups, tokens, credentials, and automation editing rights. Revoking one role does not automatically guarantee all issued artifacts are invalidated.

Upon ending a temporary administrative shift, reconcile closing of grants, sessions, and permissions created during the session. In particular, prevent API token creation rights from becoming a way to retain administrative capability after JIT expiry.

Emergency access must retain sufficient capability to recover the tool while staying controlled: authorized users, activation triggers, credential storage, scope, and evidence. Do not create a routinely used shared account named `break-glass` to bypass permission separation.

After emergency use, review changes, accessed credentials, and remaining temporary access. Rotate or process credentials per mechanism used and risk assessment while preserving necessary evidence.

If PAM or the IdP itself lies in the recovery path, evaluate circular dependencies. An emergency plan holds value only when it still functions in the exact scenarios it was designed to handle.

## 15. Step-by-step rollout plan

A practical roadmap may include:

1. Inventory tools, identities, agents, integrations, and indirect permissions.
2. Classify impact levels by resources and control capabilities.
3. Split work into capabilities, identifying standing versus temporary privileges.
4. Map to real roles/scopes, inspecting cumulative rights and underlying infrastructure.
5. Prepare accounts, devices, MFA, PAM workflows, and automation identities.
6. Pilot on a small resource set, testing both legitimate tasks and prohibited operations.
7. Reconcile revocation, auditing, and emergency procedures prior to expansion.

Prioritize addressing rights that can control sensitive systems, mint long-lived credentials, or destroy evidence broadly. Afterward, refine remaining excess privileges based on real work.

Do not split roles in bulk without working alternative task paths. If operators cannot complete required duties, they tend to rely on broad exceptions routinely—a sign the design needs adjustment.

## 16. Lab acceptance test suite

Use only authorized test tenants, endpoints, and data. Do not disable production detection or protection merely to test permission separation.

| Test | What needs to be proven |
|---|---|
| Analyst reads and updates incidents in scope | Can perform necessary work without platform admin |
| Analyst attempts role assignment or retention edit | Cannot perform per design |
| Responder acts on permitted endpoint | Correct action type and resource group |
| Same responder requests out-of-scope system | Not allowed merely by sharing one console |
| Detection engineer authors content | Can develop per workflow without bypassing mandatory release steps |
| Playbook editor lacks direct target role | Impact of runtime rights is still evaluated, not only human role |
| Platform operator holds inherited broad role | Excess privilege breaking separation is detected and remediated |
| JIT expires | Related rights and sessions/tokens handled per commitment |
| Test UI and API with same identity | All paths satisfy desired boundaries |
| Sensitive configuration change | Has approval, events, and reconciliation outcome |
| Tool admin attempts editing/deleting independent evidence | Constrained per design with appropriate events |
| Audit source stops sending | Health alert fires rather than falsely reporting zero activity |
| Use emergency path | In scope, accountable, and processed post-use |

Testing must read back state on the platform and targets. A hidden button or “insufficient permissions” message on one screen does not prove all APIs, resource groups, and inherited paths are constrained.

## 17. Exercise in separating administration of a security tool

Select a lab tool with at least data viewing, operational tasks, and configuration modification rights. Draw the tool–agent–automation identity–resource graph to determine impact levels.

Build a capability matrix for analyst, responder, and platform operator based on real duties. Identify privileges requiring JIT, operations needing independent approval, and where audits reside. Inventory cumulative roles, tokens, and infrastructure permissions to find paths that could defeat separation.

Finally, run allow and deny test cases, verify permission expiration, and describe emergency procedures. The outcome succeeds when every task has an adequate execution path, one identity does not inherently administer every layer, and indirect permission impacts have been incorporated into tiering.
