# Vault Administrator Separation

## 1. What Is Vault Administrator Separation?

In Privileged Access Management (PAM), a vault protects credentials for administrative accounts, service accounts, and sensitive infrastructure. Vault operators may need to maintain availability, configure integrations, or troubleshoot incidents, yet do not need to use every account stored in the vault.

**Vault administrator separation** is the design separating responsibilities and privileges among those who administer the vault, manage policies, use credentials, manage keys, recover the system, and review evidence. The goal is limiting any single subject's ability to self-create, use, and conceal a special privilege.

An example of the desired outcome:

> An operator can inspect service health and perform permitted maintenance tasks, but cannot modify policies to read production credentials. A requester seeking broader permissions cannot approve that request themselves. An auditor can read evidence, but cannot alter credentials or delete traces.

This is a requirement on effective privileges, not merely creating three accounts with different names. If the same person holds all accounts and can re-grant themselves permissions, separation provides minimal benefit.

### Three Related Concepts

| Concept | Core Question |
|---|---|
| Least privilege | Does each subject hold only the rights needed for their duties? |
| Separation of duties — SoD | Are dangerous combinations of tasks or permissions separated? |
| Dual control / independent approval | Does a sensitive action require another authorized party's participation before execution? |

The three mechanisms reinforce each other. A low-privilege account can still participate in a dangerous combination; a ticket involving two people does not create technical dual control if the executor can bypass the ticket and call the API directly.

## 2. Define Assurance Scope Before Splitting Roles

Clearly separate vault API rights from control over the system running the vault. Someone lacking permission to read secrets via the API may still be able to swap binaries, install plugins, alter auth configs, read memory, or restore data into a system they control.

Therefore, never assert "a vault admin cannot extract secrets" solely based on UI roles. The design must identify which rights are blocked technically, which are governed procedurally, and which components remain in a special trust domain.

Scenarios to include in analysis:

- An administrator accidentally edits a policy or connector with the wrong scope.
- An administrative account is compromised and used to self-expand privileges.
- Someone deliberately combines multiple privileges to read or use credentials.
- An infrastructure administrator or pipeline replaces code running inside the vault/broker.
- A backup and key manager restores data outside the permitted scope.
- Multiple subjects collude, or one person controls both the approving identity and the executing identity.

### Privilege Layers That Must Be Examined Together

```mermaid
flowchart TB
    I[Identities / groups / token issuance rights] --> P[Vault policies and admin rights]
    P --> S[Read or use credentials]
    C[Broker / connector / plugin configs] --> S
    H[Infrastructure / runtime / deployment pipeline] --> C
    H --> S
    K[Keys / backup / restore] --> S
    P --> A[Evidence and monitoring]
    C --> A
    H --> A
    K --> A
```

The diagram illustrates paths to analyze, not a claim that every product enables these operations identically. Each path must be verified against implementation capabilities: who can execute it, under what conditions, whether independent approval exists, and where evidence resides.

## 3. Building an Inventory of Administrative Operations

Before creating roles, break work down into concrete operations. Generic permissions named `administrator` or `manage` often obscure actions with vastly different impacts.

| Work Domain | Example Operations | Risks to Consider |
|---|---|---|
| Service operations | View health, restart, update permitted configs | Service disruption; runtime modification rights can lead to secret access |
| Policy administration | Create rules, edit ACLs, change authorized groups | Self-granting rights or widening scope for other subjects |
| Identity administration | Configure auth sources, role mappings, issue/revoke tokens | Impersonating or creating a trusted identity |
| Secret management | Create, write versions, read, use, delete, move | Credential exposure, data loss, breaking policy bindings |
| Rotation and integrations | Edit connectors, choose target accounts, rotate credentials | Changing the wrong account, sending secrets to untrusted targets |
| Key management | Use, rotate, disable, or recover keys per mechanism | Loss of access or creating decryption/recovery paths |
| Backup and restore | Create, download, restore, choose restore target | Cloning secrets and policies into another domain |
| Evidence management | Configure log destinations, read permissions, retention | Concealing actions or exposing sensitive content |
| Emergency access | Activate rescue roles or recovery credentials | Bypassing normal constraints if left uncontrolled |

Some operations require finer splitting. For example, permission to request rotation need not include permission to export credentials; viewing connector status should not include editing target connection addresses. Splitting granularity depends on the product and enforcement mechanisms.

## 4. Designing Roles by Duty

The table below is a target responsibility model for design, not a vendor's built-in role list. Indirect infrastructure privileges still require separate evaluation.

| Role | Direct Permissions Needed | Permissions to Separate or Restrict |
|---|---|---|
| Vault operator | Observe health, perform scoped operational tasks | Reading all secrets, self-assigning roles, disabling audit, or arbitrary code changes |
| Policy author | Propose and validate policies for assigned resources | Self-approving and publishing all sensitive changes |
| Approver | Confirm changes/requests within responsibility scope | Self-using credentials or self-approving own requests |
| Resource / secret owner | Confirm needs, consumers, rights, and lifecycle | Administering the entire vault or another unit's secrets |
| Rotation service | Rotate credentials for assigned target accounts | Editing policies, picking arbitrary targets, or exporting all secrets |
| User / workload | Use the exact credential or connection for a task | Administering vault, listing entire store, or fetching other credentials |
| Auditor | Read required evidence and metadata | Editing policies, reading secrets unless specifically required, deleting logs |
| Key / recovery custodian | Participate in assigned key and recovery tasks | Single-handedly controlling enough components to bypass process |
| Infrastructure admin | Manage infrastructure per approved tasks | Unmonitored runtime access, out-of-process code deployment |

Not every organization has enough staff for nine separate roles. Low-conflict duties may be combined, provided prohibited combinations are identified and suitable controls are applied. Never draw a multi-role diagram while ignoring that the same person holds all effective privileges.

Workload rights also belong in this model. An automation configuring policies can wield greater impact than many human operators despite having no interactive login UI.

## 5. Identifying Dangerous Privilege Combinations

Separation of duties must evaluate both direct rights and rights reachable in one or more steps.

| Privilege Combination | Possible Control-Bypass Path |
|---|---|
| Edit policy + self-assign role | Self-grant permissions to use or read credentials |
| Manage identity groups + approve access | Add self to eligible group and approve access |
| Edit connector + use credentials | Change connector target or behavior to exfiltrate secrets |
| Deploy plugins/runtime + operate service | Run code able to observe secrets during processing |
| Read backups + control keys/restore | Restore secrets outside intended management domain |
| Perform sensitive action + delete/disable audit | Hinders detection and investigation |
| Request + self-approve + self-publish | One person completes the entire granting chain |

Not every combination guarantees successful exploitation in every product. The table is a basis for verifying real permissions and enforcement mechanisms rather than merely checking off two roles with different names.

### Static SoD vs. Transaction-Level SoD

- **Static SoD:** prevents a subject from simultaneously holding conflicting roles, such as production policy publisher and approver for the same scope.
- **Transaction-level SoD:** lets a person participate in multiple task types, but forbids approving a request they created or executed within the same transaction.

When checking independence, rely on the accountable person's identity, not just usernames. Two accounts controlled by the same individual do not make two independent approvers. For machine identities, inspect which person or system controls that automation.

Also inspect nested groups, inherited roles, parent-level rights, long-lived tokens, and unrevoked temporary permissions. A role that looks narrow on paper yet holds broader effective privileges undermines the control.

## 6. Turning Approval into an Enforcement Condition

For sensitive changes, workflows may require another person's approval before publishing. However, an approved ticket provides enforcement only when the real execution path is forced to verify that condition or is equivalently controlled.

Sample flow for a production policy change:

1. The requester describes justification, granted subject, secret/resource, action, and duration.
2. The system records a version or content digest of the proposed change to prevent approving one version and publishing another.
3. An authorized approver, distinct from the requester per SoD rules, reviews scope and impact.
4. The publishing point verifies the approval is valid, matches the exact content and scope, and has not been revoked.
5. A dedicated execution identity deploys the exact accepted change within its privilege scope.
6. The system records execution status, policy version, and verification results; failed or erroneous changes follow the plan.

If the requester can still directly call a policy-edit API outside this flow, remove or restrict that path, or explicitly record that assurance is procedural only. Guarding the approval gate is insufficient if config-database edits, pipelines, or deployment identities allow bypassing it.

### Example Change Contract

```json
{
  "change_id": "change:policy-482",
  "scope": "vault:prod-payments",
  "action": "policy.publish",
  "proposed_version": "payments-access-v12",
  "requester_id": "person:linh",
  "approver_id": "person:nam",
  "approval_reference": "approval:482",
  "executor_id": "automation:policy-publisher",
  "expires_at": "2026-11-26T05:00:00Z"
}
```

This is illustrative data, not a product schema or self-authenticating proof. The engine must verify trusted origin, bind approval to exact content, verify party authority, check expiration, and prevent out-of-scope reuse.

## 7. JIT/JEA for Vault Administrative Work

Administrators do not necessarily need standing high privileges. Routine observation rights can be separated from privileges temporarily activated for specific tasks.

For instance, an engineer views service health regularly. When production maintenance is required, they request a maintenance role for a limited window via appropriate authentication and approval. That role allows only needed tasks and does not implicitly include reading secrets or publishing policies.

| Task | Suggested Privilege Scope | Conditions to Verify |
|---|---|---|
| View health | Operational metrics and allowed metadata | No secret leakage via diagnostic endpoints |
| Planned maintenance | Defined administrative tasks | Right window, scope, recoverability, and evidence |
| Manual rotation | Specific target account and operation | Properly scoped connector, verified result |
| Edit identity mappings | Specific configuration with assessed impact | Independent approval and anti-self-escalation checks |
| Emergency recovery | Minimum viable rescue rights | Activation conditions, evidence retention, post-use reconciliation |

JEA is meaningful only when boundaries are enforced. A narrow task menu that still allows dropping into a full-privilege shell on the vault host may fail to maintain the intended scope. Runtime manipulation rights must be counted even without API secret-read rights.

At JIT expiration, do not merely remove the role in the UI. Check whether admin tokens, API sessions, shell sessions, and infrastructure privileges remain active. Systems must distinguish requesting revocation from verifying revocation.

Temporary rights also do not replace SoD. Granting full privileges for a short window can still let someone edit policies, grab credentials, and alter traces if those paths are not separated.

## 8. Separating Key, Unlock, and Recovery Privileges

Key management is a separate responsibility domain because keys can govern decryption, service unlocking, or data recovery. Yet the role of each key type varies across architectures.

| Mechanism | What It Can Support | What Should Not Be Inferred |
|---|---|---|
| Encryption at rest | Protects data when taken outside normal access paths | No runtime administrator can access plaintext |
| KMS/HSM | Controls key usage and protects keys per implementation | Service controllers with decrypt calls cannot abuse them |
| Threshold split of unlock/recovery material | Prevents one individual from holding full material for that task | Every secret read requires the same quorum |
| Multi-party approval for changes | Reduces unilateral actions when enforced properly | Absolute immunity against collusion or bypass paths |

For example, a mechanism requiring two of three custodians holding recovery material shares can protect a specific unlock or recovery action. It does not mean two people must approve each secret-read request after the service is running. Conversely, a two-person policy-approval workflow does not replace key protection.

Document who holds each share, how participants are verified, storage locations, replacement on role change or departure, and recovery testing. Different share custodians must be genuinely independent as required; storing all shares under one cloud account or administrator defeats the threshold intent.

Never store recovery material solely inside the very vault it is meant to reopen. There must be an access plan for expected failure scenarios, suitably protected without creating uncontrolled copies.

### Backup and Restore Are Also Secret-Access Privileges

Someone unable to read production secrets via API may still hold rights to take backups and restore them into a system they control. Consequently, review separately who creates/downloads backups, who manages keys, who authorizes restores, and who controls the restore destination.

Restores may bring back policies, tokens, or auth configs depending on data types. Procedures must define what is restored, what must be reissued, and how revoked permissions are prevented from reopening.

Furthermore, older backups may no longer match credentials rotated on targets. Successfully restoring the datastore does not prove admin or application accounts work properly; reconcile credentials and target states before acceptance.

## 9. Protecting Evidence from the Actor Performing the Action

If an administrator can perform a sensitive action and erase all related logs, separation lacks a critical component. Design write, read, configuration, and deletion rights for evidence appropriately across different administrators.

Practical principles include:

- Ship events to storage protected under a separate privilege scope when required.
- Restrict who can alter audit configuration or delete evidence.
- Log changes to log destinations, log permissions, retention periods, and collection outages themselves.
- Use integrity, retention, and access-control mechanisms supported by the platform.
- Monitor forwarding latency, delivery errors, and evidence gaps rather than merely checking whether a log file exists.

An "immutable" log store still requires checking who can alter retention policies, administer the infrastructure account, or delete the entire resource. Never claim absolute tamper-proofing if the same subject controls all those layers.

Integrity of received records does not guarantee a compromised component generated complete, accurate events. Cross-checking traces from identity systems, pipelines, infrastructure, target resources, and independent enforcement points may be required.

| Event | Evidence to Consider |
|---|---|
| Granting admin role | Requester/approver, receiving subject, scope, duration, granting source |
| Publishing policy | Version, identified content, participants, execution identity, outcome |
| Using secret or broker | Subject, secret/resource, action, decision, execution outcome |
| Editing connector/plugin | Version, target config, deployment process, accompanying permissions |
| Key/restore operations | Participants, scope, activation conditions, destination, confirmation result |
| Revocation | Request timestamp, enforcement point, tokens/sessions/rights handled, unverified remainder |
| Break-glass | Justification, identity, actions, duration, alerts, post-use reconciliation |

Never log passwords, full tokens, private keys, or recovery material to prove an operation. Metadata and session records also require suitable read permissions. Auditors do not inherently need credential values to confirm rights were granted properly.

## 10. Controlling Permission Lifecycles and Administrative Changes

Separation of duties may be sound at deployment and gradually erode as staff change roles, nested groups shift, or automations accumulate permissions. Manage effective privileges throughout the lifecycle.

### When Granting or Changing Permissions

1. Confirm identity, accountable owner, and task to be performed.
2. Define role, resource scope, environment, and duration.
3. Check conflicts against existing permissions, including via groups, infrastructure, pipelines, keys, and backups.
4. Complete approvals within authorized scope.
5. Grant permissions via controlled paths and verify effective privileges.
6. Record evidence alongside revocation method and review schedule.

Role changes are not solely vault operations. Adding someone to a group in the identity provider may automatically grant vault admin privileges. Therefore, rights to edit groups, claims, trusts, and issued tokens must also fall inside SoD scope.

For automation, determine who can alter its code, configuration, or bootstrap secrets. A narrowly scoped deployment identity can still be misdirected if any engineer can modify the pipeline step running under that identity.

### Upon Role Change or Revocation

Address obsolete roles, admin tokens, existing sessions, infrastructure rights, and related recovery material. Never simply disable a login account while leaving previously issued tokens or held keys untouched.

If there is risk a privileged credential was known or copied, rotate it under an impact-controlled process. Removing group membership does not invalidate a credential copy outside the system.

Periodic reviews should inspect effective permissions and actual usage, not merely nominal role lists. Unused roles, out-of-scope rights, overdue temporary grants, and unowned exceptions must be resolved.

## 11. Controlled Bootstrap and Break-Glass

Vault initialization may require a very powerful privilege to configure initial identity sources, policies, and governance controls. If initialization credentials or equivalent privileges remain uncontrolled, they become a bypass around every separation built.

Post-bootstrap, handle initialization privileges per platform capability: reduce scope, revoke, or secure under designed emergency governance. Verify no routine script, config file, or pipeline depends on broad bootstrap privileges.

### Designing the Emergency Path

Break-glass is used when normal processes cannot handle an expected emergency, such as an unavailable identity source or a misconfiguration locking out administration. It must never become an everyday convenience admin account.

Define:

- Activation conditions and authorized decision-makers.
- Which identity or credential is used, where it is protected, and how it is retrieved when central systems fail.
- Scope, duration, and genuinely required tasks.
- Feasible independent participation in that scenario, plus fallback if one party is unavailable.
- How evidence, alerts, and reconciliation are preserved when central channels are disrupted.
- How privileges are closed, sessions/tokens handled, and credentials rotated post-use when needed.

If the goal is handling an identity-source outage, retrieval of the rescue credential cannot depend solely on logging into that very source. Likewise, requiring approval via a broken service needs a pre-approved contingency.

Avoid implicit exceptions like "grant full access whenever the policy engine fails." Emergency paths must be recognized as part of the authorization model, with owners and appropriately scoped drills.

## 12. Verifying Separation Through Concrete Scenarios

Verification must answer both sides: can assigned staff perform required duties, and can they cross into conflicting privileges? The scenarios below guide test design in authorized environments, not automated execution against live systems.

| Scenario | Expected Outcome per Separation Model |
|---|---|
| Operator views service health | Succeeds without returning secret values |
| Operator calls secret-read API directly out of scope | Denied, not merely hidden in the UI |
| Policy author publishes own sensitive change | Cannot complete without mandatory independent approval |
| Policy content changes after approval | Prior approval does not apply to altered out-of-scope content |
| Dev admin assigns self a production role | Blocked by scope and entitlement source |
| Rotation connector rotates right account credential | Succeeds with target confirmation |
| Connector receives arbitrary out-of-catalog target | Denied before execution |
| Auditor tries to edit policy or delete logs | Denied per designed permissions |
| JIT role expires while admin token remains | New requests/sessions/tokens handled per defined revocation mechanism |
| Single person attempts multi-party recovery task | Cannot complete without meeting real enforcement conditions |
| Operator tries to disable audit or redirect logs | Blocked or routed through defined independent admin path |
| Automation code altered while holding publish identity | Pipeline controls block unauthorized code from running with that privilege |

For infrastructure rights, document analysis findings rather than assuming API ACLs protect the runtime. If a special privilege can still reach plaintext or bypass controls, place it inside the trust domain and apply commensurate safeguards.

### Acceptance Criteria

A design should have evidence for:

- Operation inventory, roles, and effective permissions match assigned duties.
- Dangerous combinations are identified, blocked, or documented as owned exceptions.
- Mandatory approvals bind to exact changes and cannot easily be bypassed via other APIs/pipelines.
- Runtime, identity, key, backup, and evidence privileges are included in analysis.
- Temporary roles, tokens, sessions, and target rights have verified revocation workflows.
- Bootstrap/emergency paths have bounds, access procedures, and feasible reconciliation.
- Operators can still complete legitimate duties within assigned privileges.

## 13. Illustrative Scenario: Production Vault Administration

A team uses a shared admin account to check health, edit policies, run rotations, and troubleshoot incidents. Multiple people know the shared account credential. The same account can alter log configs and approve production credential requests.

### Problems

It is uncertain who actually performed an action; one person can self-grant access and use credentials. Altering logs can cause missing evidence. Additionally, the team has not inventoried who can deploy code to vault servers or download backups.

### Privilege Organization Plan

1. Issue individual human and machine identities, addressing the shared credential and its dependencies before revoking it.
2. Separate routine monitoring/operations from policy edits and secret reads/usage.
3. Use a proposal, independent approval, and policy-publishing flow; the deployment identity applies only accepted content.
4. Scope rotation by target account and connector, preventing callers from selecting arbitrary out-of-scope targets.
5. Ship evidence to a protected store and separate config-edit/deletion rights from actors performing sensitive tasks.
6. Control runtime, pipeline, key, and backup rights as privileges able to affect secrets; state clearly what stays in the special trust domain.
7. Use JIT for maintenance work, with revocation and pre-designed emergency paths.

During a maintenance event, an engineer receives a time-bound role for a defined task. When needing to adjust an identity mapping, they must submit a separate request because that task affects access rights. Another authorized person approves, and automation publishes the exact confirmed content.

If the engineer also holds rights to arbitrarily edit the publishing automation's code, that separation remains insufficient. The team must protect that deployment path or document the missing assurance. Simply having "requester" and "approver" fields in a ticket does not close that bypass.

### Evidence Required After the Task

Records must link requester, approver, content/version changed, execution identity, outcome, duration, and revocation confirmation. When maintenance sessions are recorded per policy, recording references tie into the same chain. Records must contain no secret values or emergency credentials.

## 14. Common Mistakes and Self-Check Questions

| Mistake | Consequence | Remediation |
|---|---|---|
| Treating a role named "vault admin" as a standard privilege level | Misses product and configuration differences | List concrete actions and effective permissions |
| Hiding UI features while APIs remain open | Controls can be bypassed | Enforce at enforcement points and test actual APIs |
| One person holding multiple approving identities | Pro-forma approval, not independent | Check who or what actually controls those identities |
| Policy editors able to self-assign roles | Self-escalation | Separate publishing, role assignment, and approval by scope |
| Ignoring identity group or pipeline privileges | Indirect rights bypass every vault rule | Include entitlement sources and deployment paths in SoD |
| Thinking key shares mean every read needs a quorum | Misjudges protection level | Document which tasks actually require threshold participation |
| Granting backup/restore without evaluating data access | Creates secret access path outside APIs | Protect keys, backups, restore destinations, and participants |
| Only removing roles when JIT expires | Tokens/sessions retain privileges | Revoke and reconcile across relevant enforcement points |
| Operators able to delete or disable all logs | Hinders detection and investigation | Separate evidence rights; monitor config changes and audit gaps |
| Using bootstrap privileges forever in operations | Retains uncontrolled all-powerful path | Remediate post-bootstrap and govern emergency mechanisms |

To self-check a design, answer:

1. Through what steps could someone move from operational rights to reading or using secrets?
2. Who can modify identity sources, groups, pipelines, or code of the privilege-publishing component?
3. Is the approver genuinely independent from both the requester and whoever controls execution automation?
4. Which operations does multi-party participation protect: vault unlock, restore, policy edits, or individual secret uses?
5. Who can take backups, use keys, and choose restore targets? Does any single subject control the entire chain?
6. When temporary rights expire, how are tokens, sessions, and infrastructure privileges verified to be terminated?
7. Which evidence remains trustworthy if an administrator attempts to disable logs or alter the runtime?

Vault administrator separation must reflect both daily duties and indirect privilege paths. An operable model binds least privilege, conflicting-combination controls, enforced approvals, key/recovery governance, and evidence into one lifecycle of granting, using, and revoking privileges.
