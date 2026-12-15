# Device-Based Permissions

## Lesson Objectives

In the **Least privilege** chapter, device-based permission is the approach of restricting privileges based on which devices are permitted to be administered and which devices are accepted as access sources. This lesson belongs to the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_PRIVILEGED_ACCESS_MANAGEMENT` module and applies to administrative accounts, service accounts, and sensitive infrastructure.

After this lesson, you can:

- Distinguish source devices from target devices in an authorization decision.
- Map tasks to permissions on clearly scoped individual devices or device groups.
- Explain differences between device identity, protection posture, and user permissions.
- Coordinate device-based policies with JIT/JEA, vault, credential rotation, and session monitoring.
- Handle device lifecycles, loss of trust, and audit evidence without turning a managed device into an excuse for overly broad permissions.

## 1. Two Dimensions of Device-Based Permissions

An administrative request always raises the question "which devices may be administered?". In many systems, it also asks "from which devices may access originate?". These two dimensions must be distinguished.

| Control dimension | Question | Example |
|---|---|---|
| Target device | What can the subject do on which devices? | Only restart service A on two servers within assigned responsibility |
| Source device | Does the device requesting or performing access meet requirements? | Only open production admin sessions from approved admin environments |

Target devices can be servers, workstations, VMs, network appliances, or identifiable compute resources in infrastructure. Source devices can be admin workstations, remote-support machines, or automated task runners.

**Device-based permission does not mean granting every privilege to someone simply because they use a company device.** An appropriate device is one access condition, while identity, task, action, resource, and duration still require specification.

For example, from the same admin workstation, an app operator can only handle assigned app servers; an identity administrator has a different scope. Sharing the same machine type does not confer identical permissions.

## 2. Describing a Complete Access Request

A device-based request should correlate the following facts:

```text
Which human or workload requests?
    -> From which source device?
    -> Does the source device meet required conditions?
    -> What action is requested?
    -> On which target device?
    -> Under which task and authorization decision?
    -> Within what time limit?
```

Example:

```text
Subject: on-call engineer for inventory-api service
Source: identified and approved admin workstation
Target: two production hosts within inventory-api scope
Actions: view status, read scoped logs, restart service
Task: valid incident handling request
Duration: permission window granted per policy
Evidence: identity, source, target, decision, session ID, and outcome
```

An allow decision must bind critical facts together. Do not take a "healthy device" result and apply it across all users, actions, or resources.

## 3. Restricting Permissions on Target Devices

### 3.1. Start from the Task

The task "inspect service A" does not mean administering the entire host running the service. Analyze actions and data actually required.

| Task | Permissions to evaluate | Target device scope |
|---|---|---|
| View service health | Read status and relevant metrics | Host or host group running that exact service |
| Restart service | Execute constrained restart operation | Hosts confirmed by the owner |
| Update network config | Edit config portion belonging to task | Assigned devices or config domains |
| User workstation support | Support tasks per procedure | Machine currently assigned for handling |
| Deploy application | Update exact app, check outcome | Exact environment and resource group |

An account permitted on one machine should not automatically hold permissions on every machine with the same OS, network, or similar name.

### 3.2. Device Is Only One Scope Dimension

Even when restricted to the right host, permissions can still be too broad. For instance, OS admin permissions on a database host can impact more apps and data than needed to support one service.

Combine device limits with action, service, data, and time bounds. If the platform only offers overly broad rights, consider dedicated roles, task interfaces, or managed admin workflows.

### 3.3. Check Indirect Permissions

Permission to restart a service is no longer as narrow as expected if the user can also edit executables or configs altering service behavior. Permissions on a management device can also enable impacting many other devices.

Evaluate scope by actual capabilities, including indirectly controlled resources, readable credentials, and high-privilege tools.

## 4. Device Identity: Look Beyond Hostname or IP Address

A hostname or network address can change, be reused, or fail to prove the connecting device is a managed one. MACs, hostnames, and IP addresses help operations but should not stand alone as strong proof of device identity.

Data that may need linking includes:

| Data | Value | What to verify |
|---|---|---|
| Asset ID or managed device ID | Links device to ownership record | Can it be reused or edited outside control? |
| Platform resource identifier | Identifies a specific VM or resource | Does it match current environment and lifecycle? |
| Device certificate or key | Helps prove possession of device identity | Who issues, how keys are protected, how revoked? |
| Hostname, IP, network location | Aids routing and investigation | Can it change or collide over time? |
| Owner and device role | Explains intended usage | Is data confirmed and kept current? |

A device certificate can prove one side possesses the corresponding key under the implemented protocol. It does not prove the machine is patched, malware-free, or that the operator holds admin authority.

If a device is reinstalled or replaced, clarify whether it represents the same asset in a new lifecycle or a different device. A new machine sharing an old hostname should not inherit privileges based solely on the old name.

## 5. Device Groups and Silent Scope Creep Risks

Managing individual devices can be hard at scale. Permissions can be granted to device groups by application, environment, or operational duty, provided group-membership conditions are protected.

Target group example:

```text
Admin group: inventory-api-prod
Scope conditions:
  - belongs to identified production environment
  - serves inventory-api
  - owner confirms resource is managed by ops team
  - added to group via controlled workflow
Permissions: defined operational actions
```

Clarify the following:

- Who can add devices or alter labels deciding group membership?
- Do new devices enter scope automatically or require confirmation?
- How are unlabeled devices or conflicting metadata handled?
- When owners change or environments shift, are old permissions removed?
- Can permission holders expand the target set themselves?

A condition like "all hosts labeled app A" can be useful, yet if permission recipients can freely edit labels on any host, the boundary weakens.

Unclassified resources must not automatically become broadly administrable. Define how to deny or route into proper handling when mandatory metadata is missing.

## 6. Conditions on Source Devices

Source devices are where credentials, tokens, admin data, or session controls can reside. Therefore, privileged access must consider the trustworthiness of the source environment.

Signals may include:

- Device registered and managed per policy.
- Protection configuration suitable for the task.
- Patch level, disk encryption, and endpoint protection per requirements.
- Locked, lost, revoked, or risk-flagged status.
- Freshness of assessment data.
- Device purpose: daily workstation versus dedicated admin environment.

Not all signals are equally available or trustworthy. Policy must define data sources, minimum requirements, and handling when evaluation fails.

### Registered Does Not Always Mean Secure

Belonging to a management system is just one data point. A machine can be lost, compromised, or stop reporting fresh status. An overly stale "compliant" label is insufficient to conclude current posture.

Similarly, info self-reported by browsers or clients should not be trusted as verified by authoritative systems. Verify issuer, integrity, freshness, and binding to the request session where mechanisms support it.

### A Healthy Device Does Not Replace User Identity

On a shared machine, multiple people can operate. Permissions must tie to the specific human or workload identity, not just the machine. An unlocked admin workstation must not become an excuse to skip auth checks and session timeouts.

## 7. Coordinating Source, Target, and Task-Based Permissions

An illustrative matrix helps avoid collapsing every case into a "corporate device" condition:

| Source device | Subject/task | Target device | Illustrative design outcome |
|---|---|---|---|
| Approved admin workstation | Engineer authorized for inventory-api | Approved inventory-api hosts | Can grant just-enough permissions if other conditions pass |
| Same admin workstation | Engineer lacking identity-tier task | Identity server | Not allowed merely because source is healthy |
| Standard work laptop | Production admin request | Production server | Redirect to suitable flow/environment if policy rejects this source |
| Unassessed personal device | Privileged request | Sensitive resource | Do not auto-open access; handle per defined policy |
| Risk-flagged machine | Otherwise eligible user | In-scope target | Do not treat prior eligibility as overriding risk posture |
| Identified automated runner | Staging deployment pipeline | Exact staging app | Evaluate workload identity and run scope |

The matrix is a design example, not a mandatory rule for every organization. What matters is that each cell derives from task, risk, and enforcement capability.

## 8. Illustrative Policy Model

This is a logical description, not configuration syntax for a product:

```text
ALLOW operational request when:
  human/workload identity is verified
  AND has matching task and permissions
  AND action belongs to allowed operation set
  AND target device belongs to owner-confirmed scope
  AND source device is identified via trusted mechanism
  AND mandatory source protection conditions are met
  AND posture data is sufficiently fresh per policy
  AND authentication, approval, and grant duration are all valid

IF ALLOW BASIS IS MISSING:
  do not execute protected operation
  log denial or evaluation error appropriately

ON COMPLETION:
  handle permissions, sessions/tokens, and credentials per design
  store evidence correlating person, source, target, and action
```

In real systems, also evaluate other permission sources: groups, roles, resource policies, and usable credentials. A device condition at one gateway does not eliminate direct access permissions received elsewhere.

Do not assume deny and allow rules combine in the same order across all platforms. Determine policy semantics and verify final outcomes.

## 9. Enforcement Architecture and Preserving Context Through Intermediaries

```mermaid
flowchart TD
    A[Human or workload] --> B[Source device]
    B --> C[Access gateway or PAM]
    D[Identity and task record] --> E[Policy evaluation]
    F[Trusted device posture source] --> E
    G[Target device inventory and scope] --> E
    C --> E
    E --> H{Valid allow?}
    H -- No --> I[Deny or return appropriate error]
    H -- Yes --> J[Scoped and time-bounded session or permission]
    J --> K[Target device enforces controls]
    C --> L[Evidence linking source and target]
    K --> L
```

If connections pass through bastions or proxies, the target system may only see the intermediary host. Do not treat that as proof the original source device met conditions.

Define where source evaluation occurs and how context is protected across intermediaries. User, device, and decision data must be properly verified; a client-set header or parameter is insufficient evidence.

For direct access paths, apply matching controls or block those paths per design. If users can fetch target credentials and connect outside PAM, device conditions at PAM can be bypassed.

## 10. Admin Sessions, Tokens, and Device State Changes

Checking the source at login only reflects conditions at that moment. A session can persist while the machine goes offline, gets flagged for risk, or user permissions change.

Clarify:

- When must source posture be re-evaluated?
- Which sensitive actions require extra checks?
- How long are evaluation results retained?
- If posture data is lost, how are active sessions handled?
- When a device is revoked, which systems can block sessions or tokens?

Do not promise immediate effect for every change if infrastructure lacks support. Document latency, token lifetimes, and session termination capabilities per the actual system.

### Tokens Do Not Auto-Bind to a Device Just Because Issued There

A token or cookie can be copied depending on protection mechanisms. Requiring a compliant device at issuance does not prove the token cannot be used from elsewhere.

Evaluate token protection, binding to sessions or devices if supported by the platform, resource scope, and lifetimes. Mechanisms using device keys or certificates must be deployed and tested per actual tech capabilities, not assumed from feature names.

### Remote Environments Still Depend on the Source

Virtual workstations or remote admin sessions help isolate work environments, yet the source device can still influence inputs, display, or transferred data. Assess clipboard, file transfer, peripherals, and management permissions on the hosting servers.

## 11. Vault, Credentials, and Per-Device Permissions

A common mistake is restricting permissions in the UI while sharing the same admin credential across a whole set of hosts. If leaked in one place and accepted elsewhere, blast radius can exceed the device being handled.

Where technology allows, manage credentials along appropriate device or purpose boundaries, with owners and rotation. Someone handling one machine does not implicitly need secrets for every machine in the same vault.

Vaults must also control:

- Who can retrieve or use credentials.
- Which device and purpose each credential belongs to.
- Whether direct reading is allowed or brokered use only.
- Duration, approval, and access source.
- Permissions to rotate secrets, edit policies, or read old versions.

Rotation must check dependents such as services, jobs, or management tools using the credential. Afterward, verify functionality and old-value invalidation per design. This does not automatically terminate previously created sessions/tokens.

Domain accounts or platform-admin accounts can impact many devices. Opening a session to one host does not shrink the account's underlying rights to just that host. Restrict at actual authorization mechanisms, not just the UI target list.

## 12. Service Accounts and Automated Execution Machines

For workloads, distinguish **task identity** from **the device running the task**. A managed runner can execute multiple pipelines with different permissions; running on that runner is insufficient basis for every privilege.

Staging deployment pipeline example:

| Component | Scope to define |
|---|---|
| Workload identity | Specific deploy flow and run trust conditions |
| Execution source | Approved runner or environment |
| Target devices/resources | Staging resources of the assigned application |
| Actions | Deploy, verify, and recover within confirmed scope |
| Credentials | Short-lived if suitable, or coordinated static secret management |
| Evidence | Run ID, identity, source, artifact, target, and outcome |

Check who can modify pipelines, runner configs, execution identities, and target device groups. Someone administering those components can create an impact path without direct deploy rights.

With ephemeral infrastructure that spins up and tears down hosts frequently, do not keep permissions or credentials for decommissioned machines. Admitting new machines into scope must rely on provisioning sources and trusted metadata, not merely reused names.

## 13. Device Lifecycle and Loss-of-Trust Events

A device-based policy must cover onboarding through retirement:

| Phase | Controls to evaluate |
|---|---|
| Onboarding | Identity, owner, purpose, config, and verification source |
| Scoping | Confirm source/target groups and task-based permissions |
| Operations | Posture updates, monitoring, permission and credential reviews |
| Purpose or owner change | Re-evaluate groups, roles, and access paths |
| Lost or suspected compromise | Block new grants, handle sessions/tokens/credentials, and investigate |
| Reinstall or replacement | Verify identity and trust credentials of the new lifecycle |
| Decommissioning | Revoke auth media, permissions, secrets, and related records per policy |

If an admin workstation is lost, identify identities, tokens, and credentials that may have resided on it. Revoking device certificates or locking management records can be part of response, yet does not ensure all services terminated sessions.

Remote lock or wipe capabilities also depend on connectivity and functioning management agents. Do not treat a sent command as sole proof that data or access capability was removed.

When a target device changes owner or role, review permissions of the prior ops team. Lingering accounts, credentials, and policies can retain access paths beyond new needs.

## 14. Missing Posture Data and Emergency Access

Device management or posture evaluation services can experience outages. Missing data must not turn into trusted status by default.

Design must define maximum acceptable data staleness, scope for continuing valid decisions, and when to deny or require alternative flows. Those limits must reflect risk, not an error-handling branch opening full access.

Backup workstations or break-glass paths may be needed for primary admin-environment outages. Approaches must be prepared, safeguarded, and rehearsed; do not allow arbitrary personal laptops by default when posture sources fail.

Emergency access needs activation conditions, authorized personnel, permission scope, evidence, and post-use handling. If extra risk must be accepted, record and review it rather than silently dropping device conditions.

## 15. Verification and Audit Evidence

A verification matrix should cover both source and target dimensions:

| Case | Expected outcome |
|---|---|
| Right person, approved source, in-scope target and action | Legitimate work succeeds |
| Healthy source but unauthorized person | Denied |
| Authorized person but source fails mandatory conditions | No privilege auto-granted |
| Right person and source but wrong target device | Denied by scope |
| New device reusing old hostname | Does not inherit permissions from name alone |
| Client self-declaring trusted state | Rejected without proper verification |
| Self-editing labels to expand target group | Blocked or routed through proper authority |
| Source revoked during an existing session | Handled per design, recording latency and actual state |
| Using credentials or APIs to bypass gateway | Matching control on real path |

Tests must stay within authorized scope, using safe operations or suitable environments. Observe target resource state too, not only UI prompts.

A useful evidence chain includes:

```text
Human or workload
    -> task and authorization decision
    -> source device ID and posture evaluation source
    -> timestamp/freshness of data and policy version
    -> target device ID, action, and data scope
    -> session ID or run ID
    -> outcome at target
    -> revocation and session/token/credential handling where applicable
```

No need to copy all endpoint telemetry into PAM records. Store only what is needed to explain decisions, protect device identifiers, and restrict view/export access. Do not place raw secrets or tokens in evidence.

During incidents, source and target data helps isolate which machines may have cached credentials, which were affected, and which sessions need handling. Logs need sufficient timestamp consistency to correlate across gateways and targets.

## 16. Scenario Exercise

### Prompt

A team may operate services only on three staging machines. The PAM gateway lets anyone in the group open sessions from corporate machines. Target groups select by hostnames prefixed `stg-`, and engineers can edit hostnames in inventory themselves. Admin passwords are shared across both staging and production. The gateway checks source device posture only at login, while direct APIs do not check this condition.

Analyze:

1. Is target device scope properly protected?
2. Why is "corporate machine" insufficient to describe source conditions?
3. What scope-bypass paths do shared credentials and direct APIs create?
4. What needs verification when a source device is flagged risky or a staging machine is replaced?
5. What evidence proves permissions have been narrowed?

### Analysis Hints

Hostname prefixes and self-editable data governing group selection allow scope expansion. Trusted identifiers, owner confirmation, and protection over target-group membership changes are needed. Replacement hosts should not inherit rights merely by reusing names.

Source conditions must specify identifier, required posture, verification source, and data freshness. A corporate machine can be compromised or unmanaged. Even when the source passes, users still need task-based permissions.

Shared credentials can be used outside staging hosts if other resources accept them. Direct APIs are paths needing matching controls; PAM-level conditions do not cover them. Address credential scope and target permissions alongside access paths.

When source posture changes, verify new grants, cached decisions, tokens, and active sessions per design. Evidence includes before/after scope, trusted source data, allowed/out-of-scope test results, and confirmed revocation.

## 17. Key Takeaways

Device-based permissions must cover both **permitted target devices** and **accepted source devices**. These two dimensions complement human or workload permissions rather than replacing task, action, and duration.

Effectiveness depends on trusted identifiers, fresh posture data, protected resource groups, and controls across all real access paths. JIT/JEA, vault, credential rotation, and session monitoring must coordinate with device lifecycles, trust-loss handling, and evidence linking source, target, subject, and outcome.
