# Network administrator identity

## 1. What is a network administrator identity?

A **network administrator identity** is an identity granted the capability to administer network components or network control mechanisms. Those components can include routers, switches, firewalls, VPN appliances, load balancers, network management systems, controllers, or virtual network resources in cloud platforms.

This identity may belong to an internal administrator, an external support specialist, or an automation tool. In PAM — Privileged Access Management, it is essential to know who the real actor or workload is, what actions are allowed, over which scope, and for what duration.

Network administrative privilege is not merely logging into a device. An identity can be highly sensitive if it is permitted to:

- Modify routing, firewall policies, or network segmentation.
- Grant VPN access or alter administrative access conditions.
- Change authentication, authorization, and administrative accounting settings.
- Edit controller configurations pushed down to many devices.
- Retrieve configuration backups containing sensitive information or access packet-capture mechanisms.
- Disable logs, change log destinations, reboot devices, or erase configurations.
- Create accounts, issue tokens, or alter administrative roles of others.

An account not named `admin` can still hold these capabilities. Conversely, two identically named accounts across two network domains can have completely different impact scopes. Evaluate **effective permissions and actual impact paths**, rather than inferring from account names.

### Identity is not a network address

An IP address, device name, or a connection arriving from a management network provides access context, but does not identify the user. Multiple people can traverse the same jump host or the same NAT address.

A log entry showing only "logged in from management host" is insufficient to link an operation to an individual. The chain to track is:

```text
Human or workload
    -> Authenticated identity
    -> Granted role and scope
    -> CLI / web / API / console session
    -> Affected device, controller, or network resource
    -> Actual change and outcome
```

## 2. Why is this a sensitive privileged identity?

The network connects applications, data, identity systems, and operational tools. Consequently, a single network change can impact multiple systems simultaneously even if the administrator lacks admin accounts on those servers.

| Administrative capability | Potential impact if abused or misoperated |
|---|---|
| Edit firewall policies or network rule groups | Open unintended access paths, block services, or break zone boundaries |
| Change routing | Disrupt connectivity or divert traffic along unintended paths |
| Edit VLAN, VRF, or equivalent segmentation | Alter connectivity scope and trust boundaries |
| Administer VPN or remote access | Expand reachability into internal systems or lock out valid users |
| Configure packet capture or traffic mirroring | Expose content or metadata within what the observation mechanism permits |
| Administer controllers or central management systems | Push changes across many devices and sites |
| Edit AAA, local accounts, or management policies | Self-expand permissions, maintain access paths, or weaken traceability |
| Administer logs and config backups | Destroy evidence, expose sensitive details, or hinder recovery |

Changing routing does not automatically defeat all end-to-end encryption mechanisms. Ability to read or tamper with content still depends on protocols, endpoint identity checks, and other controls. However, path alterations can still severely impact availability and access boundaries.

**Blast radius** is the extent of damage that can arise from a single compromised point. For network admin identities, that scope can be one device, one site, one network zone, or the entire infrastructure managed by a controller. A controller admin account sometimes holds a larger scope than many individual device admin accounts combined.

## 3. Understanding network planes and the role of AAA

### 3.1. Management, control, and data planes

A common conceptual view is:

| Plane | Function | Relevance to admin identities |
|---|---|---|
| Management plane | Configure, monitor, and operate devices or platforms | Entry point for admin sessions and requests such as CLI, web, API |
| Control plane | Maintain state and control decisions for network behavior | Users with config rights can alter control behavior, such as routing policies |
| Data plane | Forward, filter, or process traffic per state and policy | Administrative changes can impact production traffic |

Exact implementation boundaries depend on architecture. This classification illustrates how one session entering the management plane can trigger changes across both the control plane and data plane.

Placing management interfaces in a dedicated zone reduces reachability, but does not replace authentication and authorization. Users reaching the management zone should not automatically hold full rights across all devices.

### 3.2. AAA: authentication, authorization, and accounting

**AAA** comprises three functions:

- **Authentication:** which principal is accessing and whether authentication conditions are met?
- **Authorization:** which tasks is that principal permitted to perform on which device or platform?
- **Accounting:** which access, privilege-usage, and operational events are recorded?

Mechanisms such as TACACS+ or RADIUS may participate in AAA depending on platform and integration. Support levels for command authorization, action logging, session handling, and interface types vary across devices. Do not assume enabling an AAA protocol automatically provides complete controls across CLI, web, and API.

Centralized AAA helps manage identities and policies more consistently. PAM can add access-request workflows, credential management, session brokering, and evidence. Both components must be designed alongside on-device or controller permissions rather than treating PAM login as a substitute for all target-side authorization.

### 3.3. Local accounts and fallback behavior

Many devices have local accounts or fallback access mechanisms when AAA systems are unavailable. Know clearly:

- Under what conditions does the device fail over to fallback authentication?
- Over which interfaces can local accounts be used?
- How are target permissions determined when the central system is down?
- Are events buffered locally and collected once connectivity returns?
- Is there any way to exploit connectivity loss to enter a weaker fallback path?

Do not arbitrarily disable every fallback path without a recovery plan. At the same time, an all-powerful local account used routinely with a shared password and minimal observation can undermine central controls.

## 4. Identity types that must be inventoried

| Identity type or access mechanism | Example purpose | How to link accountability |
|---|---|---|
| Personal network admin account | An engineer managing devices in an assigned area | Link to specific person, job role, and permission scope |
| Controller admin role | Manage policies for a region or group of devices | Link to human or workload assuming role and resource scope controlled by controller |
| Device local account | Recovery or limited support when AAA fails | Record authorized users, managed credentials, and activation criteria |
| Vendor identity | Time-bound device support or troubleshooting | Link to external individual, task, accountable owner, and end date |
| Network automation identity | Config backups, policy deployment, or compliance checks | Link to workload, service owner, and execution run |
| Out-of-band access admin identity | Manage console servers or recovery platforms | Link to person, permissions per port or device group |
| Management API credentials or tokens | Call device or network management platform APIs | Specify human vs. workload usage, scope, and lifecycle |

A device's own identity used to communicate with other services is not inherently a human admin identity. Still, that credential requires review if exposure could create a privileged path. Distinguish the using subject from the actual capability of each credential.

### Admin paths go beyond SSH

Inventory scope must examine all existing paths, such as:

- CLI over SSH or platform-equivalent interfaces.
- Web management interfaces.
- APIs on devices, controllers, or cloud platforms.
- Direct consoles, console servers, and out-of-band management paths.
- Network management tools or automation platforms with configuration rights.
- Monitoring mechanisms capable of writing or altering configs, if enabled.
- Recovery or support accounts and credentials.

Routing only SSH through PAM while leaving broad API tokens accessible from many places leaves privilege paths outside expected monitoring.

## 5. Defining permissions by task and network scope

### 5.1. Avoid equating every job with full control

An engineer checking port status does not necessarily need rights to alter routing or create admin accounts. A config backup job does not thereby need permissions to wipe configs or edit AAA.

The matrix below illustrates decomposing needs, not built-in roles on every device:

| Task | Scope to describe | Permissions or capabilities to evaluate |
|---|---|---|
| Health monitoring | Assigned device group or zone | View relevant status, do not automatically expose all sensitive details |
| Connectivity diagnostics | Affected devices, network, and incident timeframe | Allowed diagnostic actions; limit packet capture and collected data |
| Edit access policies | Relevant rule set, network objects, and environment | Modify only assigned section, check impact, and log change |
| Device maintenance | Devices and maintenance window | Load configs, reboot, or update software per task |
| AAA administration | Policies, identity groups, and admin scope | Ability to create, assign, and revoke rights; control tightly due to impact on many admins |
| Config backup | Source devices and copy destination | Required read rights, protect content, and restrict backup destruction rights |
| Emergency access | Defined recovery resources and scenarios | Sufficient rights to resolve situation, with usage criteria and post-access handling |

### 5.2. Read-only permissions can still be sensitive

Network configs may contain topology, addressing, trust relationships, or authentication material in various forms. Depending on device and storage, some secrets may be masked, encrypted, or non-exportable. Do not assume every config file is safe to share.

Permission to view configs, download backups, or capture packets can create data-security exposure even without device-modification rights. Clarify exactly what data is visible, where outputs are stored, and who can access them afterward.

### 5.3. Indirect privileges and concentration on controllers

Someone permitted to edit a template applied to hundreds of devices can exert massive impact without directly logging into each device. Someone editing automation repositories or swapping deployment-tool credentials can also drive network changes indirectly.

When evaluating a role, inspect the ability to:

- Apply policies to device groups outside the task.
- Alter management scope or add resources into controlled groups.
- Edit templates, scripts, or workflows running with elevated privilege.
- Retrieve device admin credentials from the platform.
- Create tokens, assign roles, or alter authorization policies.
- Disable controls and erase evidence.

An identity on a controller must be assessed by the entire resource set it actually controls, not solely the single host running the controller.

## 6. Applying PAM to network administration

### 6.1. Linking to individuals and separating admin context

Administrators should have personal identities to request and exercise privileges. Separating daily work from administrative contexts can be implemented via separate admin accounts, temporary roles, or platform-appropriate combinations.

The goal is avoiding broad privilege during unnecessary activities while preserving linkage from initiator to target account and session. When forced to use a shared target account, PAM must help control operators and restrict out-of-band direct logins.

### 6.2. JIT: bounding the administrative window

**JIT — just-in-time access** grants or activates privilege on demand for a defined duration. For example, an engineer receives permission to modify a zone's firewall only during an approved change window.

Control role-request eligibility, device scope, and renewal capability as well. An account able to self-activate every role indefinitely still holds a very broad privilege path.

For network devices, understand when role changes take effect: at next login, upon new command execution, or via another mechanism. Expiring privileges centrally does not necessarily invalidate existing CLI sessions, web sessions, or API tokens.

### 6.3. JEA and restricting operations

**JEA — just-enough administration** limits administrative capability to exact required tasks. In networking, this can be realized via controller roles, on-device authorization, task endpoints, or command-restriction mechanisms supported by the platform.

Do not rely solely on a list of command names while overlooking:

- Parameters that widen operational scope.
- Command modes, abbreviations, or equivalent expressions.
- Ability to spawn shells, run scripts, load files, or chain nested commands.
- Alternate interfaces carrying equivalent rights without the same controls.
- Configuration edits today that grant broader rights on subsequent access.

Command authorization and task restrictions must align with actual device behavior. One policy cannot be assumed portable intact across every network operating system.

### 6.4. Vaults and credential lifecycle

Vaults help manage target credentials, control who can use or read them, and support rotation. Where platform integration permits, operators can launch sessions without seeing device passwords.

Avoid reusing the same admin credential across multiple independent network domains. If exposed, the blast radius can span every device reusing it.

Rotation must consider dependencies such as network management systems, backup tools, and automation tasks. An uncoordinated password change can break legitimate operations. Conversely, keeping a shared credential forever to avoid disruption increases reuse risk if exposed.

Changing a password does not automatically revoke all previously issued sessions or tokens. Revocation plans must specify affected objects and actual system mechanisms.

### 6.5. Protecting administrative paths

A sound design can use management network zones, jump hosts, device conditions, and source restrictions to reduce where management interfaces are reachable. These controls must pair with authentication and target-side authorization.

Examine out-of-band paths and console servers too. These can be critical recovery routes, yet carry very high privileges. Console-server admin accounts must not become unmonitored paths to reach every device.

Recovery path design must account for dependencies on networking, DNS, identity systems, and PAM. A path labeled out-of-band that still depends entirely on the very component needing recovery may fail in the expected scenario.

## 7. Inventorying network identities and privileges

An inventory record should describe both the identity and the set of affected devices or resources.

| Information group | Details to know |
|---|---|
| Subject | Specific human or workload; unit, vendor, and owner |
| Principal | Account at identity system, controller, device, or cloud platform |
| Scope | Devices, device groups, network zones, sites, tenants, and environments |
| Capabilities | Tasks, roles, config-edit rights, grant rights, and sensitive data read access |
| Access paths | CLI, web, API, automation tools, console, or out-of-band path |
| AAA mechanism | Authentication source, role mapping, and behavior when central system fails |
| Credentials | Managed-object reference, lifecycle, and dependencies; do not store secret values |
| Duration | Standing vs. temporary rights, expiration time, renewal conditions |
| Evidence | Request ID, session, target events, and change history |
| Recovery and revocation | How to stop access, handle credentials, preserve logs, and restore configs |

Example record describing a time-bound admin permission:

```json
{
  "subjectRef": "person-073",
  "identityType": "human",
  "principalRef": "idp:network-operator-073",
  "resourceScope": {
    "site": "branch-a",
    "environment": "production",
    "deviceGroup": "branch-a-access-switches"
  },
  "allowedTasks": [
    "read-approved-port-status",
    "apply-approved-port-configuration"
  ],
  "excludedCapabilities": [
    "manage-administrator-identities",
    "change-aaa-policy",
    "export-sensitive-configuration"
  ],
  "grantMode": "time-bound",
  "requestRef": "network-change-317",
  "credentialRef": "managed-reference-only"
}
```

This is illustrative data for inventorying and expressing requirements, not an enforcement policy or product schema. Excluded capabilities are genuinely blocked only when mapped and enforced by corresponding mechanisms across all relevant access paths.

Never place device passwords, VPN keys, API tokens, or configs containing secrets into this record. Where references are needed, use identifiers of managed objects with separate access controls.

## 8. Privilege-controlled network change flow

Identity management and change management are closely related but do not replace each other. An approved change can still run under an overly broad role; a properly scoped role can still be used to push a wrong change.

A reference flow:

1. **Define task and impact:** describe devices, connectivity paths, dependent services, intended operations, and work boundaries.
2. **Prepare recovery options:** keep an appropriate config snapshot, identify recovery paths, and ensure reachability if management connectivity drops.
3. **Grant appropriate privileges:** bind request to individual or workload, role scope, auth conditions, and duration.
4. **Execute via controlled path:** open session or use defined deployment tool, logging relevant events.
5. **Verify actual state:** check that changes applied to the right scope and business connectivity still meets requirements.
6. **End privilege:** handle permissions, sessions, and credentials per defined mechanism; link results back to the original request.

Some platforms support config validation, transactional changes, or automatic rollback if unconfirmed. These are helpful when available, but must not be assumed present on every device.

Do not treat successful command execution as sufficient. Changes may remain unsaved per device behavior, be overwritten by a controller, or impact unobserved traffic paths. Evidence must distinguish what was requested, what was executed, and the final state.

## 9. Session recording and forensic evidence

To answer "who changed the network and what changed", multiple evidence sources must be linked.

| Source | Information it can provide | Limits to know |
|---|---|---|
| Identity system and AAA | Authentication, role mapping, some privilege-usage events | Logged content depends on features and configuration |
| PAM | Request, credentials used, covered sessions, and operations | Does not automatically observe bypass paths |
| Network device | Login events, config edits, commands, or state changes per support | Local logs may be lost or altered if unprotected |
| Controller or NMS | API caller, deployment jobs, resource groups, and config versions | Must correlate central jobs with per-device outcomes |
| Config history repository | Diffs between versions and restore capability | Config diffs alone do not identify the initiator |
| Monitoring system | Outage timing, connectivity shifts, and service impact | Does not replace authorization and action evidence |

Correlation IDs, resource identifiers, and consistent time help reconcile log sources. Time synchronization and evidence-storage protection must be treated as part of traceability design.

Recording a CLI session does not guarantee coverage of APIs, web UIs, or controller-pushed jobs. Even within CLI, recording commands does not mean knowing the full final impact.

Session recordings and config diffs can contain sensitive information. Restrict viewers, avoid logging credentials when mechanisms allow, and protect evidence data. Those making network changes should not inherently have rights to modify or erase all central evidence.

## 10. Example: granting an engineer access to edit branch configs

Minh needs to adjust port configurations on a switch group at branch A under an approved change request. Minh's job does not include editing central firewalls, changing system-wide routing, or managing admin accounts.

### Initial error-prone design

The team shares one full-privilege account across many branches. The password is stored in an internal document. Minh can SSH directly, use the web UI, and download config backups. Target logs record only the shared account name.

If the credential leaks or Minh makes a mistake, blast radius can extend beyond branch A. Attributing each change to an individual is also harder because multiple people know the same password.

### Task- and identity-aligned design

| Component | Illustrative design |
|---|---|
| Subject | Minh authenticates with personal identity |
| Scope | Only the assigned switch group at branch A |
| Actions | View required status and apply approved port changes |
| Out-of-scope rights | No ability to edit AAA, create admins, alter routing, or access other branch devices |
| Duration | Privilege window follows change window; session termination mechanism defined |
| Access path | Through controlled management path; restrict alternate interfaces outside granted scope |
| Credentials | Provided by appropriate management mechanism; avoid sharing common admin passwords |
| Evidence | Correlate request, Minh's identity, session, config changes, and device outcomes |
| Recovery | Have config backup and recovery path ready if changes disrupt connectivity |

Granular rights can only be separated as above if the device or platform offers sufficiently suitable mechanisms. Where task-level restriction is not feasible, document remaining broad permissions, apply viable compensating controls, and do not claim unenforced limits.

### When AAA connectivity drops mid-session

Distinguish active sessions from new login attempts. Active sessions may continue or be affected depending on device mechanics. New logins may use fallback paths if configured.

What is needed beforehand is understanding that behavior, protecting backup accounts, and knowing how to recover. Do not wait for an incident to discover that everyone knows a shared local password across all devices.

### If a change breaks the management path

Revoking permissions or closing sessions does not automatically revert applied configurations. Operations must use rollback mechanisms or appropriate recovery paths. This is why permissions, sessions, config changes, and recovery capability must be considered together.

## 11. Revocation and response when a network admin identity is compromised

When an incident is suspected, first identify the principal, access paths, and potentially affected resources. Scope covers not only logged-in devices, but also controllers, deployment tools, tokens, and credentials usable by that identity.

Items to inspect include:

- Personal accounts and ability to request or activate admin roles.
- Active CLI, web, API, and console sessions.
- Tokens, keys, and credentials issued or potentially read.
- Newly created local accounts, roles, access keys, or policies.
- Changes to AAA, logging, routing, firewalls, or central controllers.
- Config backups and resources containing credentials or sensitive data.
- Automation tools that might continue pushing changes after a user is disabled.

Disabling a central account can block some new logins without stopping all existing access. Rotating credentials also does not automatically end old tokens or sessions. Determine actual behavior, coordinate revocation steps, and verify results at targets.

Response plans must avoid cutting off the sole recovery path. Operation ordering must weigh severity, retention of control, and active dependencies.

After containment, reconcile configurations against trusted states, hunt for persistence paths, and verify observability is restored. Ending only the suspicious session without inspecting executed changes misses lingering consequences.

## 12. Design verification and common mistakes

### 12.1. Verification questions

In an authorized environment or scoped drill, test:

| Question | Expected outcome |
|---|---|
| Can the operator execute valid tasks on the assigned device group? | Valid task succeeds with correlated evidence |
| Can the same identity reach other devices or zones? | Out-of-scope access is denied per policy |
| CLI is restricted, yet do API or web UI allow equivalent actions? | Related paths do not grant privileges beyond objective |
| What happens when access expires or is revoked while a session is active? | Behavior matches stated design for each session and token type |
| When AAA or PAM is unavailable, who can use the fallback path? | Managed recovery path exists without unconditional open access |
| Can a change on a device be tied back to an individual or workload? | Evidence suffices to connect request, identity, session, and target outcome |
| Can someone editing configs also wipe central logs and recovery copies? | Cannot bypass designed administrative boundaries |

These are verification prompts for learners, not claims of testing performed on a live system.

### 12.2. Mistakes to avoid

| Practice or belief | Why it is insufficient |
|---|---|
| Searching only for accounts named `admin` | Misses controller roles, indirect privileges, and API tokens |
| Giving every admin full rights across every branch | A single compromised identity carries an excessive blast radius |
| Using source IP to identify the operator | Jump hosts or NAT can be shared by multiple users |
| Central AAA means no need to check local accounts | Fallback and console paths may still exist outside expected controls |
| Placing only SSH behind PAM | Web, API, controllers, and automation remain alternate privileged paths |
| Treating config-read rights as non-sensitive | Configs and diagnostics can contain sensitive information needing protection |
| Changing password completes revocation | Sessions, tokens, keys, and newly created permissions may remain valid |
| Session recording prevents dangerous actions | Logging does not replace permission limits and change control |
| Closing all fallback paths without a recovery plan | Risks losing response capability when network or identity systems fail |

## 13. Practice scenario

An organization has 30 branches. Network engineers log into the controller with personal accounts, yet everyone holds a system-wide admin role. The controller stores full-privilege device credentials. Switches also have a shared local account accessible directly from multiple zones. A backup tool uses a token belonging to an engineer who transferred teams.

Analyze:

1. Which identities belong to humans, which serve workloads, and where are the two mixed?
2. Which identity carries the largest blast radius if compromised? Why consider both the controller and managed credentials?
3. Does changing only the local account password address all privileged paths?
4. How should permissions be granted to an engineer maintaining only one device group at one branch?
5. What evidence must be retained to link a request to the final change on a switch?
6. When AAA fails, what usage and recovery conditions must the fallback path meet?
7. How should the backup tool's token be handled when its creator no longer owns the work?

Hint: start by mapping relationships across people, principals, roles, credentials, tools, and devices. Then bound role scopes, separate automation identities, govern local and fallback paths, and verify revocation across each interface.

## 14. Key takeaways

Network administrator identities can control connectivity, access policies, and operational paths of many systems. Therefore, managing them must span individual devices, controllers, automation, APIs, and recovery paths.

A sound PAM design links humans or workloads to effective permissions and actual changes; bounds rights by task, resource, and time; protects credentials; maintains traceability; and revokes effectively while preserving network recovery capability.
