# Switch administrator

A technician needs to enable an access port, yet is granted an account that administers the entire switch. That account can also alter trunks, edit the management VLAN, disable logging, or create new users. One wrong action on an uplink can disconnect numerous systems, including the very access path needed to fix the mistake just made.

In Privileged Access Management (PAM), switch administrator is not just a username with elevated rights. It is the capability to change connectivity boundaries, availability, and network management paths. You need to know who may use this capability, on which device, at which port or functional scope, and for how long.

This lesson presents privileged access governance for switches from inventory, authorization, AAA, credentials, and session monitoring to change workflows, recovery, and revocation. Policy examples are illustrative models, not configurations to copy directly onto devices of every vendor.

## 1. Learning objectives

After this lesson, you will be able to:

- Define the impact scope of switch administrative privileges.
- Separate tasks for observation, port operations, network configuration, identity management, and platform maintenance.
- Distinguish authentication, session authorization, command authorization, and accounting.
- Design time-bound access through PAM while knowing effective privileges on the device.
- Consistently protect CLI, API, SNMP, console, and automation paths.
- Execute changes with evidence, recovery plans, and residual privilege checks.

## 2. What does switch administration affect?

A switch can serve many roles: access, aggregation, core, data center traffic distribution, or Layer 3 functions. Impact must be evaluated by actual configuration, not merely device name.

| Configuration group | Potential impact |
|---|---|
| Physical ports | Disconnect endpoints, servers, uplinks, or aggregated link members |
| VLANs and trunks | Change connectivity scope, isolation, and traffic across domains |
| Loop-prevention mechanisms | Affect network convergence and forwarding capability |
| Link aggregation or redundancy | Break fault-tolerant paths or cause improper traffic distribution |
| ACLs and filtering features | Allow or block data flows, including management paths |
| Routing if supported by device | Affect paths and reachability beyond a single VLAN |
| AAA and users | Change who can enter the device and which privileges are granted |
| Management, logging, and time | Cause loss of visibility, evidence, or traceability |
| Firmware and boot | Impact long-term device operability |

A change small in line count does not guarantee a small blast radius. Changing a VLAN on an uplink is completely different from changing a VLAN on an assigned endpoint port.

### 2.1. Three layers to view together

Analyze:

- **Management plane:** administrative paths such as CLI, API, web interface, SNMP, and control services.
- **Control plane:** mechanisms by which the device determines network state and forwarding behavior.
- **Data plane:** actual traffic forwarded or filtered by the device.

Privilege to alter the management plane can open control over the other layers. Conversely, data or routing changes can sever paths to AAA, PAM, and log systems.

Therefore, an administrative session must be designed alongside connection preservation or recovery plans.

### 2.2. Device boundaries and control system boundaries

A switch can be managed directly or via a controller, centralized configuration platform, and automation pipelines.

Someone with permission to edit desired state on the controller can indirectly impact many switches. A principal lacking a direct switch password does not prove they lack network administrative rights.

Inventory both where decisions are made and which principal executes commands on the device.

## 3. Define the task before choosing a role

Do not start from "this person is a network admin, so give them full rights." Describe the work:

> The technician is allowed to view status and bring a specified set of access ports into operational state per ticket; not allowed to modify uplinks, trunks, AAA, or logging.

Then check whether the device and authorization platform can enforce that description.

| Task | Privileges needed to start design | Privileges requiring separate review |
|---|---|---|
| Observation | Read port status, counters, and appropriate info | Read configs containing secrets, export all data |
| Access port operation | Change assigned attributes on specified ports | Uplinks, trunks, aggregated links, management VLANs |
| Network config change | Approved configuration on specific devices and scope | AAA, accounts, firmware, logging |
| Identity management | Users, roles, keys, and AAA integration | Unrelated forwarding configuration changes |
| Platform maintenance | Firmware, boot, restart per workflow | Grant standing privileges or disable audit |
| Automation | Job tasks and target device set | Arbitrary shell or config via full-privilege credential |

The table is not a mandatory role list. It helps separate scope before mapping to each platform's mechanisms.

### 3.1. Configuration read rights can also be sensitive

Configuration files may hold usernames, secrets, management routing, ACLs, integration details, or network metadata.

Do not assume every display command is safe for all users. Diagnostic or export commands can also consume resources, create files, or send data externally.

### 3.2. Privilege level does not describe the task

Some platforms use privilege levels, roles, command sets, or views. Level names and numbers carry platform-specific semantics.

Check effective session privileges and escalation paths. Do not use a privilege number in a record as sole proof that a subject only manages one port.

## 4. Inventorying entry paths and effective privileges

An administrative catalog should record:

| Component | Information to determine |
|---|---|
| Device | Identifier, location, network role, model, and version |
| Scope | Standalone device, stack, redundant pair, or controller domain |
| Management endpoint | Address, management network or VRF, connection port |
| Entry paths | SSH, HTTPS, API, SNMP, console, or centralized platform |
| Principals | Users, groups, workloads, and emergency accounts |
| Privileges | Device role, command set, interface or object scope |
| Credentials | Auth mechanism, storage location, owner, lifecycle |
| Evidence | Accounting, syslog, session recording, and before/after configs |
| Recovery | OOB, console server, on-site personnel, and related procedures |

### 4.1. Ports are more than labels

Link ports to their real function and owner. For instance, a port labeled "spare" in an old sheet may have become an uplink to another device.

For stacks or multi-member switches, verify the exact member identifier and interface. If hardware was replaced, port names may not reflect the same connectivity as before.

Do not rely on user-entered interface descriptions as the sole source for authorization decisions.

### 4.2. Commonly overlooked paths

- Unmanaged local accounts.
- Shared privilege-escalation secrets.
- SNMP with write privileges.
- Rarely used web interfaces or APIs still left open.
- Console servers with separate accounts.
- Configuration backup tools using administrative credentials.
- Controllers or automation agents with broad rights.
- Startup configurations or backup files retaining old credentials.

Every path must be brought into PAM scope or have clear justification, controls, and an owner.

## 5. Reference access architecture

```text
Operator with individual identity
                 |
                 v
       Authentication and PAM
    request, approval, session limits
                 |
                 v
    Proxy / bastion or permitted path
                 |
                 v
               Switch
    auth + session rights + action rights
                 |
                 v
       Actual configuration and state

AAA, accounting, device logs, and change records
are correlated with the same request.
```

PAM and AAA play related roles but do not replace each other.

PAM can govern requests, credentials, time limits, and session recordings. The device or controller still must enforce appropriate rights where operations take place.

### 5.1. Blocking gateway bypass paths

If all controls sit on the bastion yet users still know the password and can connect directly, effective privileges are wider than designed.

Restrict management sources, separate management networks, and protect credentials to keep the intended path enforced. Check protocols beyond SSH as well.

### 5.2. Gateways using a shared backend principal

If PAM logs into the switch using a shared principal, switch audit logs may show only that identity.

Correlate requester, session grant, backend principal, device, time, and action. If multiple concurrent users cannot be distinguished, document and address the accountability limitation.

Do not treat the bastion's IP address as a complete identity for the acting operator.

## 6. Authentication, authorization, and accounting

Three components must be designed separately:

- **Authentication:** proves which principal is requesting access.
- **Authorization:** decides which session the principal enters and what they may do.
- **Accounting:** records activity that occurred per deployment scope.

TACACS+ separates these three functions and supports device administration contexts, including command control or logging depending on deployment. Enabling TACACS+ authentication does not by itself prove command authorization and accounting are enabled. [RFC 8907](https://www.rfc-editor.org/rfc/rfc8907).

### 6.1. Human and workload authentication

Humans need individual identities or accountable correlation mechanisms. Automation tools need dedicated, purpose-bound principals.

Do not share one account across technicians, backup jobs, and configuration systems. When a credential is suspected compromised, it must be revocable at the exact scope without halting all operations at once.

Step-up authentication must be placed where the platform supports it and verified. A legacy switch does not enforce MFA per command just because the user entered a PAM portal with MFA.

### 6.2. Session privileges differ from command privileges

Someone may be allowed to open a shell without being permitted to enter configuration mode or run every command inside.

Verify:

- Which role or privilege level the session receives?
- Does the device send command authorization requests?
- Which commands, modes, and protocols are checked?
- Are there privilege-escalation paths via secrets or other mechanisms?
- When the authorization system stops responding, what is the behavior?

### 6.3. Protecting the AAA channel

Do not infer that classic TACACS+ provides a modern secure channel from its protocol name alone. RFC 8907 notes the limits of its obfuscation mechanism; RFC 9887 defines TACACS+ over TLS 1.3. Availability depends on actual device and server support. [RFC 8907](https://www.rfc-editor.org/rfc/rfc8907), [RFC 9887](https://www.rfc-editor.org/rfc/rfc9887).

Protect the transport path, verify compatibility, and manage both peers' identities per supported methods. Do not enable a transport option on the server and report that all clients already use that channel.

Device shared secrets and user credentials are two distinct types of secrets. They have separate lifecycles and blast radii.

## 7. Command authorization and functional limits

### 7.1. Scope must include parameters and context

Allowing a family of interface configuration commands does not guarantee restriction to the right access ports.

Evaluate interface names, interface sets, current mode, parameters, and effects. A command on an uplink or interface range can exceed a task approved for one port.

If device mechanisms cannot enforce that scope, narrower execution tools or appropriate controls are needed. Do not describe a broad command set as per-port authorization when no real boundary exists.

### 7.2. Check alternate forms of expression

A task can be executed via CLI, API, configuration file upload, or controller.

Check aliases, abbreviations, multi-line operations, import/replace features, scripts, and shell capabilities if present. The goal is to confirm controls cover the real action, not just one displayed command string.

Do not use a simple regex as sole proof that all ways of modifying AAA or creating users are blocked.

### 7.3. Control sensitive administrative functions separately

The following groups typically require separate rights or workflows:

- Creating users, roles, or login keys.
- Modifying AAA and fallback behavior.
- Changing management endpoints or management ACLs.
- Disabling audit, syslog, or time synchronization.
- Exporting configurations and diagnostic data.
- Changing firmware, boot settings, or rebooting.
- Enabling new management protocols.
- Changing privileges of controllers or automation accounts.

Cisco IOS XE documentation notes the role of command authorization, accounting, and configuration management in device control. Match specific models and versions when applying. [Cisco IOS XE Software Integrity Assurance](https://sec.cloudapps.cisco.com/security/center/resources/ios_xe_integrity_assurance.html).

## 8. JIT provisioning for switch tasks

A request can be described as:

```yaml
request_id: CHG-example-418
requester: engineer-example
device_ids:
  - SW-LAB-16
scope:
  interfaces:
    - access-port-12
  actions:
    - inspect-link
    - apply-approved-access-profile
change_artifact: profile-example-v3
approval_expires_at: "2026-01-12T04:00:00Z"
requires_recovery_path: true
```

This is an illustrative policy record, not switch configuration. The expiration field does not automatically make the switch terminate sessions or roles.

### 8.1. Server-side input validation

The authorization system must map `device_id` and interface to trusted assets, validating requester and approved artifact.

Do not trust a client-supplied label `access-port` to skip checks. Verify whether the real port is an uplink, aggregated link member, or carries other services.

### 8.2. Multi-layered expiration

Distinguish:

- Change approval expiration.
- Time window for user to obtain credentials or open a session.
- Grant expiration on AAA or device.
- Lifetime of an already-open connection.

An active SSH session may need separate handling when a grant ends. Idle timeout also does not automatically act as an absolute lifetime limit on an actively used session.

### 8.3. Short-lived credentials do not replace narrow rights

A short-lived full-privilege credential can still create users, change AAA, or alter configurations that persist after the session.

JIT must pair with scoped privileges and post-use inspection. Upon closure, verify whether any new grants, accounts, keys, or configurations exist outside approved content.

## 9. Protecting all management interfaces

### 9.1. Management network and access sources

Restrict management endpoints to permitted sources and paths. Use networks, VRFs, or management architectures suited to the platform and impact level.

A management VLAN is not automatically an independent out-of-band network. If it still traverses the same switch, uplink, or configuration being changed, an error can lose the control path too.

Distinguish:

- Everyday management paths.
- Observation or automation paths.
- Recovery paths when primary paths fail.
- Remaining shared dependencies among them.

### 9.2. CLI and web interfaces

Select protocols and authentication mechanisms appropriate to the device, protecting session confidentiality and integrity. Verify hosts or endpoints via supported methods.

Do not mechanically accept every host key or certificate change. A mistaken or spoofed endpoint can capture administrative credentials.

Disable unused services via change workflows. Before disabling, check whether management, monitoring, or recovery systems depend on them.

### 9.3. APIs and automation

API identities need privileges scoped by task and device set. A controller's API key should not be used as an individual account or handed out to every technician.

If CLI is restricted while the API permits modifying the full configuration, privilege boundaries are inconsistent.

For automated jobs, preserve linkage between the initiating user or workflow, approved artifact, executing principal, and switch result.

### 9.4. SNMP is a distinct privilege path

SNMP can serve monitoring and, depending on granted rights, modify managed objects.

SNMPv3 provides a message security model; choose appropriate authentication and privacy levels rather than merely enabling the version name and assuming data is protected. [USM Model](https://www.rfc-editor.org/rfc/rfc3414).

Read, write, and object-scope permissions must be reviewed separately. VACM describes access control by view and access type; monitoring identities do not by default need write rights. [VACM Model](https://www.rfc-editor.org/rfc/rfc3415).

Verify algorithms and capabilities supported on the real version. Do not copy legacy choices straight from a protocol example without evaluating current policy.

### 9.5. Console and physical paths

Console servers and local access can bypass part of the normal management path. They still require identity, authority, credential protection, and evidence.

Someone authorized to access the console server should not automatically access every switch connected to it. Authorize by console port and asset if the platform supports it.

Physical management, configuration storage media, upgrade media, and password recovery procedures also belong to administrative risk scope. Do not let an uninventoried recovery path become unmanaged admin privilege outside PAM.

## 10. Behavior when AAA or PAM fails

Availability and access control must be designed together.

### 10.1. Distinguish denial from unreachable

A server replying that a user is not permitted differs from the server failing to respond.

Do not configure or describe fallback as a mechanism transferring all denied requests to a broader local account. Exact behavior depends on device, method, and configuration, so test each case.

Matrix to verify:

| Scenario | Operational question |
|---|---|
| Auth server rejects | Does the device uphold the denial as designed? |
| Auth server unreachable | Is a fallback path permitted? |
| Auth succeeds but command auth fails | Is the command denied, held, or handled per what policy? |
| Accounting cannot send | Which tasks continue, buffer, or must stop? |
| One server in AAA cluster fails | Does failover to another server preserve policy? |
| PAM fails while switch and AAA still work | Can an emergency path open; who decides? |

A single successful login test does not prove all failure branches are safe.

### 10.2. Emergency local credentials

If local accounts are needed for recovery, clearly define:

- Purpose and usage conditions.
- Applicable devices.
- People authorized to receive credentials.
- Storage not wholly dependent on the path being backed up.
- Access scope and evidence capture.
- Post-use credential handling.

Do not distribute one shared local password across the entire network "in case AAA breaks."

### 10.3. Is the out-of-band path actually operational?

Check console networks, power, DNS, authentication, and physical custodians. If the console server still depends on the downed IdP, document that limitation.

OOB helps handle certain connectivity or configuration errors, but does not guarantee fixing hardware failures or unresponsive control planes. Escalation branches and on-site plans are needed.

### 10.4. Restoring access does not mean disabling all controls

If an AAA change causes lockout, prioritize fixing the exact misconfiguration from a trusted source.

Do not default to opening management from all addresses, dropping command authorization, or disabling logging. If an exception must apply under an authorized workflow, record scope, duration, and exception closure steps.

## 11. Credentials and rotation

A switch can have multiple types of secrets:

| Type | Scope example |
|---|---|
| User credentials | Individual or managed local identities |
| Privilege-escalation secrets | Mode-switching mechanism if platform has it |
| AAA secrets | Trust relationship between device and server |
| Automation credentials | Configuration, backup, or monitoring jobs |
| SNMP credentials | Authentication and message protection per configuration |
| Management keys or certificates | SSH, HTTPS, API, or corresponding mechanism |

Do not treat changing one password as rotating all management paths.

### 11.1. Limit shared scope

A secret shared across many devices carries wide blast radius if exposed. Designs should segment by capability and operational tier, with clear owners.

Do not equate having the same username across devices with requiring the same password. Nor should human credentials be used for scheduled jobs merely because the job already runs stably.

### 11.2. Changes require checking both ends

For shared secrets or trust relationships, out-of-order updates can sever AAA or automation paths.

Prepare platform-supported transition methods, verify new connections, and maintain valid recovery options. If a device supports multiple keys or transition phases, verify the exact mechanism before relying on it.

Do not assume every switch supports secret rotation without disruption.

### 11.3. Backups also hold secrets

Backed-up configurations can contain secrets or data sensitive enough to aid unauthorized access. Protect backup stores, download rights, version history, and transfer channels.

Restoring an old configuration can reintroduce revoked credentials, users, or policies. Check security contents before restoring.

Rotating current secrets does not turn an unprotected backup into safe public data.

### 11.4. When credential compromise is suspected

Identify which credential, devices, and paths are affected. Preserve appropriate evidence, then restrict usage per incident response procedures.

Check active sessions, new users or keys, AAA changes, and persistent configuration. Rotating a credential does not undo changes already made by whoever used it.

## 12. Safe configuration change workflow

### 12.1. Before the change

Define:

- Exact device, role, and physical or logical scope.
- Ports, VLANs, and related services.
- Prior configuration, intended artifact, and diff.
- Management paths, AAA, and logging that could be affected.
- Approver and execution window.
- Recovery plan and qualified operator.
- Success, halt, and escalation criteria.

Do not inspect a single interface in isolation if it belongs to an aggregated link or has dependencies on the peer device.

### 12.2. During the change

Verify principal and effective privileges, apply approved content, and observe step-by-step results per design.

If configuration is centrally managed, identify the source of desired configuration. Direct edits may be reverted by the controller; a flawed source can also repeatedly reapply errors.

Do not allow multiple people to make overlapping edits without coordination. Know who holds sessions and which changes are underway.

### 12.3. Commit, save, and rollback mechanisms differ

Platforms may use immediate active config, candidate config, commit, or save mechanisms to persist across reboot.

Know:

- Has the change affected forwarding yet?
- Does it survive a restart?
- Is there a separate confirm or save step?
- Do the operator's privileges permit that step?
- Which parts does rollback restore, and does it affect others' changes?

If the platform supports timed confirmation or automatic rollback, check exact conditions and effect. Do not assume this exists on every switch or completely replaces OOB.

### 12.4. After the change

Verify both configuration and operational state:

- Ports, links, and redundant paths match expectations.
- VLAN scope or connectivity functions did not expand beyond request.
- Related endpoints and applications operate.
- PAM, AAA, and logging paths remain usable.
- Active configuration and saved state match design.
- No sessions or grants remain outside the task.
- Centralized configuration source is properly synchronized.

A CLI message accepting a command does not prove end-to-end service works properly.

## 13. Audit and session monitoring

The evidence chain must link:

```text
Person or workload
  → request and approval
  → PAM session / device principal
  → commands or API operations
  → actual configuration change
  → impact and verification results
  → termination of privileges and sessions
```

### 13.1. Multiple evidence types complement each other

- Accounting helps record activity within configured scope.
- Syslog helps observe device events.
- Session recording shows interactions along the recorded path.
- Config diffs show state changes.
- Network and application tests show real impact.

Do not treat command accounting as full proof every change succeeded. Nor treat a config diff as proof of actor without identity and time correlation.

### 13.2. Sensitive data in records

Outputs, transcripts, accounting, and configurations can contain secrets, management addresses, or internal network details.

Protect read rights, retention limits, and exports. Avoid passing credentials in command arguments or broadly logged automation channels.

Do not arbitrarily delete evidence upon discovering secrets in logs. Handle secret exposure and preserve data per authorized procedures.

### 13.3. Signals worth investigating

- Administrative logins from unusual sources or times.
- Multiple rejections followed by local emergency account use.
- Creation of new users, keys, or escalation secrets.
- Changes to AAA, fallback, management, or logging.
- Enabling previously unused management protocols.
- Changes across multiple switches outside job scope.
- Creating mirroring or data export mechanisms outside the task.
- Unplanned firmware, boot, or persistent configuration changes.
- A backup-only principal beginning to edit configurations.
- Log gaps coinciding with high-privilege changes.

Signals do not by themselves prove an attack. Reconcile task, principal, device, content, and outcome.

### 13.4. Time synchronization and protecting storage

Time skew makes correlating sessions, commands, and events harder. Monitor time sources and document skew during investigations.

Someone with switch admin rights can alter logging components residing within device scope. Send evidence to protected storage and check permissions at collectors, storage, and management platforms.

Do not claim independent evidence solely because syslog sends to a different IP if the same principal can delete the entire destination.

## 14. Session termination and revocation

### 14.1. Closing every issued layer

When the task finishes:

1. Stop issuing new sessions or credentials for the request.
2. End grants on AAA, controller, or device per design.
3. Handle active CLI, API, or remaining connections.
4. Inspect newly created users, keys, and privileges.
5. Handle disclosed or shared credentials per policy.
6. Reconcile configuration against change scope.
7. Save evidence and document any residuals.

Closing a PAM page does not prove the switch session ended.

### 14.2. Check old sessions and new logins

Removing a user from a group may not immediately revoke privileges on previously authorized sessions. Behavior depends on the system and authorization type.

Test critical actions per real mechanisms. Distinguish "cannot open new sessions" from "can no longer operate in old sessions."

### 14.3. Residual privileges and configurations

Check especially for:

- Uninventoried local users or SSH keys.
- Altered roles, privileges, or escalation secrets.
- Broader AAA fallback than before.
- Newly enabled management services.
- Relaxed logging or management ACLs.
- Persistent configuration differing from approved config.
- Controllers potentially reapplying exceptions.
- Ports, VLANs, or mirror paths outside request scope.

Expired short-lived credentials do not make these changes vanish on their own.

## 15. Practical scenario: reconfiguring an access port

A technician is assigned to place a test endpoint onto an approved network on SW-LAB-16. Previously the system gave a full-privilege local account to do it themselves.

### 15.1. Determine real scope

Cross-check inventory and current state to confirm the target port is indeed the assigned endpoint port.

Verify it is not an uplink, aggregated link member, connected to a multi-service device, or serving other roles. An old description is not enough to conclude.

Identify the permitted profile or config section, peer device, and end-to-end test criteria.

### 15.2. Privilege design

Either use a tool applying an approved access profile on that exact port, or a narrow device role if the platform enforces both required functions and parameters.

The technician does not need to modify AAA, create users, download full configurations, or alter uplinks.

If the backend tool holds broad rights, it must validate port and artifact itself rather than accepting arbitrary command strings from the client.

### 15.3. Execution

The assigned person logs in using an individual identity and receives a time-bound session.

The system records device, interface, prior configuration, and target profile. The change is applied via a workflow checking results, saved state, and management paths.

If impact differs from expectation, halt or recover per defined criteria. Do not keep modifying multiple ports to hunt for connectivity without updating scope.

### 15.4. Task closure

Verify the endpoint is on the right network, required services work, and no changes occurred on uplinks or other ports.

End the session, revoke privileges, and reconcile audit. Confirm no new local users or exceptions remain.

A good outcome is not only that the endpoint has connectivity, but also that the operator retains zero privileges outside the task once finished.

## 16. Acceptance test suite

| Scenario | What must be proved |
|---|---|
| Observer reads permitted status | Completes legitimate task |
| Observer requests output with sensitive data | Read scope is controlled |
| Technician updates assigned access port | Executes exact function and parameters |
| Selecting uplink or broader interface group | Controlled per design |
| Using alternate command form, mode, or API path | Cannot bypass corresponding privilege boundary |
| Using SNMP or controller instead of CLI | Effective privileges remain consistent with purpose |
| A backup job requests config modification | Not permitted outside task |
| AAA returns denial | Does not auto-escalate to broad rights via fallback |
| AAA unresponsive | Fallback branch matches policy and produces evidence |
| Command authorization fails in authenticated session | Behavior tested explicitly |
| Accounting or log destination lost | Detected with defined behavior |
| Dual-end credential rotation | New connections work and old paths are handled |
| Grant expires while session remains open | Session restricted or terminated per design |
| User can access directly outside PAM | Bypass path detected and remediated |
| Old config backup restored | Does not silently reintroduce unmanaged users or secrets |
| Applied change not yet saved persistently | State recognized per platform |
| Controller reconciles after manual edit | Does not recreate faulty configs or out-of-scope exceptions |
| Primary management path lost | Recovery path remains usable in designed scenario |
| High privilege ended | No unexplained residual users, keys, sessions, or configs |

Tests that alter forwarding, AAA, or reboot devices must stay in authorized environments and scope. Do not cause production outages to prove recovery paths exist without an authorized plan.

## 17. Applied exercise

You inherit a group of switches with these conditions:

- The whole team uses one full-privilege local password.
- AAA is used only for login, without command authorization.
- SNMP monitoring and config backups share the same credential.
- Users can still log in directly outside PAM.
- Neither AAA loss nor management VLAN misconfiguration has been drilled.
- Config backups sit in a broadly shared folder.

Design a solution:

1. Inventory entry paths, principals, devices, and port scopes.
2. Separate roles for observation, access operations, network config, and identity admin.
3. Map privileges to device capabilities or narrow execution tools.
4. Build JIT and check active sessions.
5. Protect CLI, API, SNMP, controller, and console.
6. Design verifiable fallback and recovery paths.
7. Rotate credentials and protect backups.
8. Define audit and privilege-closure checks.

A strong answer specifies where each limit is enforced. Putting a password in a vault or enabling AAA login is not enough to solve the whole problem.

## 18. Completion criteria

Switch privileged access governance meets its goal when it can prove:

- Tasks, devices, ports, and impact scopes are precisely defined.
- Human and workload identities have owners and accountability.
- Session and operation privileges are tested against platform capabilities.
- Limitations unenforceable on the device are addressed and clearly documented.
- CLI, API, SNMP, controller, and console create no unmanaged bypass paths.
- Credentials and AAA trust relationships are protected across their lifecycle.
- Configuration changes carry approved content, checks, and recovery plans.
- Evidence links the actor to device state and service outcomes.
- Grants, sessions, and residual configs are reconciled at closure.
- Recovery paths are preserved and drilled against realistic scenarios.

Switch administrator holds the privilege to directly impact network connectivity and boundaries. Bringing this privilege into PAM means providing enough capability for the job, keeping execution scope clear, and proving both what changed and that privileges ended.
