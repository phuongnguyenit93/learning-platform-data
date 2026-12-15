# Network device admin

## 1. Network device administration is a privilege domain

Network device admin is the ability to manage the configuration, identity, state, and functionality of a network device or control system. The target can be a router, switch, firewall, load balancer, wireless controller, VPN appliance, or a controller managing multiple devices.

This privilege can affect more than a single resource:

- Change traffic paths.
- Open or block connectivity between zones.
- Change administrative authentication mechanisms.
- Access configurations containing credentials or keys.
- Disable or degrade evidence collection.
- Disrupt remote management capabilities.
- Create access paths that persist after the initial session ends.

In PAM, it is necessary to control both who is allowed to connect and what they can do after entering the device. Access to a bastion or VPN does not by itself prove that privileges on the device are least privilege.

For example, an engineer only needs to check the status of an uplink but receives the same administrative account as someone authorized to modify firewall policies. Two different needs are being merged into an overly broad permission scope.

After this lesson, you will be able to inventory management paths, separate roles by task, design appropriate AAA and JIT, manage credentials, and produce evidence of both changes and privilege termination.

## 2. Distinguishing the management plane, control plane, and data plane

A useful way to analyze this is to separate:

| Plane | Role | Examples of administrative impact |
|---|---|---|
| Management plane | Receives and processes administrative activity | Login, management APIs, configuration changes |
| Control plane | Builds network control state | Routing adjacencies, path selection information |
| Data plane | Processes and forwards traffic | Packet forwarding, enforcing forwarding rule sets |

Technical boundaries depend on device architecture. A management plane operation can cause the control plane to change and then broadly impact the data plane.

Therefore, an administrative task must be evaluated by its consequences, not just the command name.

For example:

- Reading interface status is an observation need.
- Shutting down an interface can cut off services or the management path itself.
- Modifying routing configuration can alter paths across multiple systems.
- Modifying AAA can change who is allowed to administer the device.
- Modifying audit settings can reduce detection and investigation capabilities.

Do not treat "network admin" as a uniform privilege. Describe the specific capabilities the organization is delegating.

## 3. Inventorying both devices and management paths

The inventory should cover physical devices, virtual devices, and the systems that control them.

### Profile of a resource

- Stable resource identifier.
- Network role and impact level.
- Owning team and accountable person.
- Environment, site, and administrative domain.
- Operating system, version, and relevant authorization capabilities.
- Approved management endpoints.
- Identity source and AAA.
- Roles in use.
- Local credentials and emergency accounts.
- Console or out-of-band channels.
- Controllers, automation, or APIs that can modify configuration.
- Audit sources and configuration backups.
- Recovery plan when access is lost.

### Commonly overlooked paths

| Path | Question to answer |
|---|---|
| SSH or command-line console | Who logs in, and which privilege context do they enter? |
| Web interface | Does it use the same identity source and policy as CLI? |
| Management API | Which token or certificate, and what scope? |
| NETCONF or RESTCONF | Who is allowed to operate on which operations and configuration data? |
| Monitoring protocols with write access | Can the monitoring identity modify the device? |
| Serial console or console server | Who manages the console server and device accounts? |
| Centralized controller | How many devices are affected by permissions on the controller? |
| Automation and backup | Which credentials are stored, retrieved, and used? |
| Cloud platform management portal | Can virtual appliances or network paths be changed outside the device channel? |

A device no longer used for interactive login may still retain credentials in automation tools.

When changing access architecture, parallel paths must be reconciled. Protecting only one SSH channel is not enough to claim that all administration goes through PAM.

## 4. Classifying tasks before assigning roles

Start from the requirement:

> Need to inspect an uplink interface error on device Edge-A and collect an approved status bundle for request INCIDENT-EX-017.

This requirement differs from:

> Need to modify the access policy set for the Orders service within window CHANGE-EX-042.

An illustrative matrix:

| Role group | Capabilities that may be granted | Capabilities not included by default |
|---|---|---|
| Operational observer | View required status and metrics | Read all secrets or modify configuration |
| Restricted operator | Defined recovery tasks within scope | Modify AAA, create admins, or alter audit |
| Configuration manager | Apply approved changes | Self-approve or expand own role |
| Access administrator | Manage identities and roles per workflow | Arbitrarily change routing or business policies |
| Auditor | Read evidence and appropriate configuration | Delete logs or modify policies |
| Emergency | Privileges needed for a specific incident | Everyday use or indefinite retention |

These are not standard vendor role names. Each cell must be mapped to concrete configuration on the real platform.

### Do not equate "view" with non-sensitive

Displayed configuration may contain internal addresses, topology, authentication information, or data that reveals security boundaries.

A read-only role still requires scoping and output data control. Do not grant permission to view the entire configuration merely because the user cannot write.

### Do not let job titles replace requirements

A team lead does not automatically need permission to modify every device. A backup tool does not automatically need permission to create administrative accounts.

Granting by task, resource, environment, and time allows the organization to explain why each privilege exists.

## 5. AAA: authentication, authorization, and accounting are three separate functions

AAA consists of:

1. Authentication: verifying the subject.
2. Authorization: deciding which actions or scope are permitted.
3. Accounting: recording activity for reconciliation.

TACACS+ is designed to separate these three functions; a deployment does not necessarily use all three in full. Therefore, a successful login through an AAA server does not prove per-command control and full accounting are in place. [RFC 8907: TACACS+](https://www.rfc-editor.org/rfc/rfc8907.html).

### Checking each stage

| Stage | Evidence required |
|---|---|
| Authentication | Correct identity, source, and account state |
| Role assignment | Correct group or role mapped to the device |
| Entering privilege context | Not automatically granted a stronger level beyond the requirement |
| Task execution | Command or operation subject to the configured policy |
| Recording | Events present with appropriate timestamp, subject, target, and result |
| Termination | Session and subsequent privilege-granting paths handled |

Human accounts, service accounts, and the identity of the device itself when calling AAA must be distinguished.

A device may support AAA differently across CLI, web, and API. Each channel must be verified rather than extrapolating from a single SSH login test to all administrative functions.

### Group-to-privilege mapping is also a privilege

Anyone who can modify user groups, AAA profiles, or role mappings can cause many people to receive additional privileges.

Change management must review all of the following:

- Group membership.
- Role contents.
- Activation conditions.
- Applicable devices or device groups.
- Accounting scope.
- Fallback rules.

Reviewing only the account list on the device can miss centralized sources of privilege.

## 6. Protecting the path from device to AAA

The SSH connection from user to device and the connection from device to AAA server are two different legs.

Classic TACACS+ uses a content obfuscation mechanism that is not equivalent to modern cryptographic protection; RFC 8907 requires the deployment environment to protect the transport path. Do not rely solely on a shared secret to conclude that the entire AAA channel is secure. [RFC 8907: Security Considerations](https://www.rfc-editor.org/rfc/rfc8907.html#section-10).

RFC 9887 adds TACACS+ over TLS 1.3. Usability depends on support and configuration of both the device client and the server; do not assume every TACACS+ deployment already uses TLS. [RFC 9887: TACACS+ over TLS 1.3](https://www.rfc-editor.org/rfc/rfc9887.html).

### Points that must be managed

- Which device sources are allowed to call AAA.
- Which AAA targets are trusted by the device.
- Appropriate network path and protection mechanisms.
- Device credentials or keys used to authenticate to AAA.
- Certificates and trust if used by the mechanism.
- Rotation policy.
- Time synchronization and reconciliation capability.
- Availability and failure behavior.

A protocol name does not replace configuration evidence. Record clearly which mode, which version, and which enforcement point provides protection.

## 7. Designing the management network and administrative channels

A dedicated management network or zone can reduce the number of sources reaching endpoints. However, naming a VLAN "management" does not automatically create authorization boundaries.

It is necessary to define:

- Permitted management sources.
- Permitted target resources and management ports.
- Role of the bastion or proxy.
- Separation of management traffic from untrusted sources.
- Out-of-band paths and any remaining shared dependencies.
- Authentication policy directly on the device.
- How direct access and access outside standard portals are observed.

### SSH and device verification

SSH provides server authentication and channel protection; proper client verification of the host key is part of the trust design. Do not skip device identity verification simply because the connection traverses an internal network. [RFC 4253: SSH Transport Layer Protocol](https://www.rfc-editor.org/rfc/rfc4253.html).

In operations:

- Manage device identities and host keys.
- Review legitimate host key changes during device replacement or rotation.
- Investigate mismatches instead of accepting them automatically.
- Protect both client-to-proxy and proxy-to-device if two hops exist.
- Select cryptographic configurations according to the version and policy in use.

A bastion may record sessions, but you must know whether it only forwards traffic or actually inspects and controls the channel. Do not assume a full transcript exists for an encrypted channel whose contents it cannot observe.

### Physical console and out-of-band

The console is an important recovery path but can become a bypass around normal policies.

Identities on the console server, port selection permissions, permissions at the device, physical location, and evidence must all be managed. A console server sharing an administrative account across multiple engineers still creates accountability issues.

Out-of-band also needs testing: if it shares the same network path, power source, or AAA system that is experiencing an outage, the degree of independence may not match the diagram.

## 8. Per-command privileges and per-operation privileges

### CLI: context matters more than character strings

A rule based solely on command prefixes may fail to describe:

- Current configuration context.
- Selected resource or interface.
- Parameters and value sets.
- Aliases or abbreviated forms.
- Commands that invoke scripts, shells, or the filesystem.
- Indirect impact on credentials and audit.
- Applying or saving changes.

Testing must be performed on the exact device version. A rule valid for one network operating system does not automatically apply to another.

Do not treat entering a "privilege level" as sufficient proof of JEA. If the user can still perform every configuration operation, task restriction is not being enforced.

### API: controlling operations and content

NETCONF or RESTCONF can enable management of structured data. NACM defines an access control model for operations and content in these protocols. Enforcement depends on actual implementation and configuration. [RFC 8341: Network Configuration Access Control Model](https://www.rfc-editor.org/rfc/rfc8341.html).

An API role should be evaluated by:

- Which operations may be invoked.
- Which objects or data branches may be read or modified.
- Device and environment scope.
- Execution actions such as reboot, reset, or activating changes.
- Permission to modify the authorization policy itself.
- Other API paths or interfaces granting equivalent privileges.

Do not port a CLI role to an API simply by renaming the role. The two channels may have different permission models.

## 9. JIT for human access

An illustrative flow:

~~~mermaid
flowchart LR
    A[Request tied to device and task] --> B[Verify identity and scope]
    B --> C[Appropriate approval]
    C --> D[Activate time-bound role]
    D --> E[Open session via approved channel]
    E --> F[Execute and collect evidence]
    F --> G[Expire or revoke]
    G --> H[Verify sessions and residual privileges]
~~~

Provisioning records must include the user, device or device set, role, reason, change ID, approver, start time, and end time.

### Do not let standing paths invalidate JIT

If an engineer still retains a local admin account or a directly accepted key, adding a JIT role at the gateway does not make effective privileges temporary.

Reconciliation must cover:

- AAA privilege assignments.
- Local accounts.
- Keys accepted by the device.
- API tokens.
- Controller permissions.
- Other consoles and bastions.
- Credentials in automation.

### Task expiration and configuration state are two separate lifecycles

A valid configuration change may need to persist after administrative privilege has ended. Lease expiration does not automatically require reverting every change.

What must be proved is that after the end timestamp, the subject does not continue using privileges outside the request, and artifacts such as new accounts or new tokens are handled according to plan.

## 10. Local credentials, keys, and emergency accounts

Device credentials span multiple types and lifecycles:

- Local administrative accounts.
- Passwords for privileged contexts if the platform uses them.
- SSH keys or certificates.
- Shared secrets with AAA.
- API tokens.
- Controller or automation credentials.
- Authentication credentials for monitoring mechanisms.
- Credentials to export configurations, back up, or call other services.

Inventory the exact types before designing rotation.

### Every credential needs an owner and a purpose

A local password reused across all devices increases blast radius upon compromise. If local credentials are required, they should have an appropriate management scope and be stored in a controlled vault.

Users should not receive long-lived administrative credentials merely to complete a short task when an appropriate session issuance mechanism exists.

If a legacy device forces use of a shared account, document the limitation and compensating controls such as:

- Issuance through PAM.
- Linking each use to an individual and task ID.
- Connection source control.
- Session monitoring to the extent practically feasible.
- Rotation per procedure.
- Reconciling remaining accounts, keys, and tokens.

These measures do not automatically put an individual identity into device logs if the device still only sees the same account.

### Rotation must include consumers

Changing an AAA shared secret on one side while the other side has not updated can break authentication. Changing an automation key can cause backup or configuration check jobs to stop running.

The runbook must include:

1. Affected credential and consumers.
2. Dual-version support capability if available.
3. Appropriate cutover sequence.
4. Testing new authentication and legitimate tasks.
5. Handling old sessions or credentials.
6. Recovery plan.
7. Evidence free of secrets.

Do not treat a successful password change as having terminated all active sessions.

## 11. AAA failure and fallback behavior

Fallback is part of the privileged access model, not merely an availability option.

Distinguish between:

| State | Meaning to understand |
|---|---|
| Authentication rejected | The authentication source responded with denial |
| AAA unreachable | Cannot verify through that source |
| Authorization denied | Identity may be valid but the operation is not permitted |
| Accounting failed | Evidence may be missing even though access is active |
| Group or policy source failed | Accurate scope may not be determinable |

These states must not be collapsed into "try another account until access succeeds."

Actual behavior depends on device, source ordering, and configuration. Rejections, timeouts, and related errors must all be tested.

### Intentional fallback design

One option is to reserve local accounts for an emergency console or restricted management sources, rather than letting all remote connections enter strong roles when AAA is unavailable.

Define:

- Who may activate it.
- Which sources may be used.
- Which privilege restrictions still apply.
- Which approval or notification requirements apply.
- Where evidence is kept when central accounting fails.
- How emergency privileges are terminated once AAA recovers.

Do not treat an AAA denial response as an infrastructure outage to automatically open strong privileges through another path.

### Avoiding circular dependencies

Network devices may sit directly on the path to AAA, PAM, DNS, time sources, and log storage. A configuration change can cause all of these management dependencies to lose connectivity.

A dependency graph should show:

~~~text
Management source
  -> Bastion or PAM
  -> Management network
  -> Device

Device
  -> AAA
  -> Time source
  -> Log destination
  -> Controller or configuration store
~~~

If multiple arrows traverse the same link or firewall being modified, the plan needs a truly independent recovery path or an evaluated outage window.

## 12. Safe configuration changes

Configuration privilege must be paired with a verifiable change plan.

### Before the change

- Identify devices and blast radius.
- Capture required baseline.
- Compare current configuration against requirements.
- Prepare approved diff or operation set.
- Identify affected management dependencies.
- Have a recovery copy and someone authorized to use it.
- Verify the recovery channel.
- Set success criteria and stop conditions.
- Identify who is authorized to confirm the final change.

Do not place raw credentials into a diff or ticket merely so reviewers can see the full configuration.

### During the change

Execute in appropriate small batches and verify after each critical point. For devices with candidate, validation, or confirmed commit mechanisms, understand the exact supported capabilities.

NETCONF defines capabilities such as candidate and confirmed commit. They are not a default guarantee on every server; the client must know the actual capabilities and semantics. [RFC 6241: NETCONF](https://www.rfc-editor.org/rfc/rfc6241.html).

A conceptual plan:

~~~text
Capture baseline
    -> Prepare properly scoped change
    -> Check or validate if supported
    -> Apply using platform mechanism
    -> Verify management path and network function
    -> Confirm or execute recovery handling
    -> Store final-state evidence
~~~

Do not rely on a familiarly named "save" operation to assume all network operating systems share the same configuration model.

### After the change

Distinguish between:

- Command was permitted.
- Device accepted the request.
- Configuration took effect.
- Configuration persists across restart as designed.
- Business traffic and functions behave correctly.
- AAA and audit continue operating.

A successful request in the management plane does not prove the data plane achieved the intended outcome.

If a controller reconciles configuration, confirm the desired state source has been updated properly. A direct edit may be reverted by the controller or create drift requiring handling.

## 13. Tasks with risk of locking out the management path

Notable changes include:

- Modifying management addresses or interfaces.
- Modifying routes to management sources.
- Modifying ACLs or firewalls protecting endpoints.
- Modifying AAA, role mappings, or credentials.
- Replacing host keys, certificates, and trust.
- Modifying controller configuration.
- Changing configuration saving or application mechanisms.

### Verify new access before closing the change

Within a controlled change window, test a new connection using the identity and source matching the design.

An already-open old session may still work even when the new login configuration is broken. Conversely, simply keeping an old session open is not a reliable recovery plan if the network path can be cut.

The plan must specify when the old session ends, who monitors it, and evidence of new access.

### Do not habitually test on all members simultaneously

A device pair or HA cluster may share or automatically synchronize certain configurations. Understand synchronization scope before modifying a member.

If both lose the same AAA path or both receive a faulty management configuration, having two devices does not create an independent recovery path.

The change window must account for health, connectivity paths, and actual rollback capability, not just device count.

## 14. Automation and monitoring system privileges

### Machine identities differ from human identities

Jobs that take backups or check status need separate identities, not the account of an engineer who has left the team.

Each automation needs:

- Owner.
- Target tasks and resources.
- Least-privilege permissions.
- Trusted execution source.
- Appropriate credential vault or issuance mechanism.
- Rotation and revocation.
- Job ID to correlate evidence.
- Controls over who modifies code and device lists.

Someone who modifies a pipeline can make automation run different commands under the machine identity. Therefore, permission to modify automation code is part of the privileged path.

### Monitoring can hold sensitive privileges

Distinguish reading telemetry, retrieving full configurations, and writing configurations.

With SNMPv3 USM, authentication and privacy mechanisms are components that must be configured per objective. Simply seeing the label "SNMPv3" does not prove appropriate protection levels and read/write permissions are in use. [RFC 3414: SNMPv3 USM](https://www.rfc-editor.org/rfc/rfc3414.html).

Do not copy legacy algorithm choices from protocol examples and treat them as current cryptographic policy. Configuration must fit the version, supportability, and environment requirements.

### Configuration backups are also sensitive data to protect

Backups may contain:

- Accounts and authentication configuration.
- Shared secrets or related data.
- Addresses, topology, and network policies.
- Certificates, keys, or secret references.
- Information that can restore old privileges.

Read permissions, appropriate encryption, lifecycle, and recoverability must be managed. A backup taken before revoking an admin may contain configuration that restores that privilege if applied without reconciliation.

## 15. Accounting, session recording, and configuration evidence

Three complementary types of evidence:

| Type | Can help prove | Limitations to note |
|---|---|---|
| AAA accounting | Identity, session, or commands per device-sent data | Does not by itself prove all impacts and final state |
| Session recording at PAM | Interactions passing through observation point | Does not cover other paths or unobservable content |
| Configuration snapshots and diffs | Before, after, and changed configuration | Does not prove who executed it without correlation |
| Telemetry and functional checks | How the system is operating | Does not replace administrative history |
| Controller or API logs | Orchestrated jobs and requests | May require reconciliation against each device's actual state |

They must be linked by request ID, time, device, identity, and session or job identifier.

### Do not infer execution results from authorization alone

A command permitted by AAA may still be rejected by the device due to state, syntax error, or other conditions.

An executed command may not yet persist across restart, depending on the platform model.

Therefore, audit state should distinguish allowed, sent, executed, verified, and persisted as required.

### Protecting logs from the monitored user themselves

A device administrator may have paths to modify local logs or log export configuration if their role is too broad.

An appropriately protected storage destination and separation of evidence administration privileges are required. In addition, govern capabilities to:

- Disable accounting.
- Change log destinations.
- Change time sources.
- Delete or replace backups.
- Modify PAM configuration.
- Change keys or trust protecting the collection path.

A recording containing passwords or keys in its contents becomes a secret store itself. Mask, minimize data, or control viewing permissions by purpose rather than recording everything and assuming more is automatically better.

### Time must be reconcilable

If device, AAA, and PAM clocks drift significantly, event correlation can be wrong.

Record time sources, drift detection methods, and reconciliation procedures. Do not attribute a command to a user solely because it appeared near a login without sufficiently reliable mapping.

## 16. Revoking privileges and handling active sessions

Revoking network admin requires handling multiple paths:

1. Permissions at the identity source and groups.
2. AAA or role mappings.
3. Local accounts.
4. Accepted SSH keys or certificates.
5. API tokens.
6. Permissions on controllers and automation.
7. Leases at PAM.
8. Active sessions on devices.
9. Artifacts or credentials created during prior sessions.

Do not assume removing a user from a group ends every session or blocks all subsequent commands. Behavior depends on the device and authorization check points.

### Must test both new access and old sessions

Within permitted scope:

- New connections via standard paths must be handled properly.
- Local or direct paths must not retain unintended privileges.
- Old sessions must not continue operating outside termination policy.
- Other tokens or keys belonging to the same subject are reconciled.
- Remaining legitimate business or observation permissions are not disrupted unnecessarily.

A network error is not proof that permissions were revoked. Verification requires authentication or authorization responses and actual state.

### Changes that outlive the session

During temporary access, a user could create another account, add a key, change AAA, or open network policy if permitted.

Lease expiration does not automatically remove these changes. Artifacts must be reconciled against the task and investigated if signs of scope overrun appear.

If the goal is to remove an unauthorized change, a separate recovery change or compensating action with impact assessment is required. Do not arbitrarily revert all changes made in the session if valid changes must be preserved.

## 17. Break-glass and recovery when AAA is unavailable

A design that works only when every system is healthy is insufficient for network administration.

An emergency path requires:

- Clear activation conditions.
- Authorized individuals or groups.
- Protected credentials.
- In-scope connection sources and devices.
- Time limits.
- Evidence or recording plan when central systems fail.
- Post-use review.
- Planned credential rotation or revocation.

### Testing recovery capability

Verify in a lab or approved window:

- Can the console server be reached when the primary management link is down?
- Does the emergency account have the right role and avoid being locked out by the new policy?
- How does the accountable person retrieve credentials?
- Are permissions sufficient to fix the configuration causing access loss?
- After recovery, how are emergency privileges terminated?
- Could restoring from backup accidentally reinstate revoked credentials or roles?

An emergency account left unused for a long time without testing may fail when needed.

Conversely, daily use of emergency accounts weakens JIT and accountability. Misuse must be detected and addressed.

## 18. Illustrative privilege grant record

The following template describes governance, not specific device or AAA configuration syntax:

~~~yaml
network_admin_access:
  request_reference: INCIDENT-EX-017
  user_reference: "<verified individual identity>"
  accountable_owner: network-operations

  target:
    device_reference: edge-a-training
    site_reference: lab-site-a
    environment: training
    management_endpoint_reference: "<registered target>"

  task:
    purpose: inspect-uplink-health
    role_reference: network-observer
    permitted_scope_reference: "<approved state set>"
    configuration_write_required: false

  access:
    authentication_source_reference: "<identity source>"
    aaa_policy_revision: "<effective revision>"
    approved_channel_reference: "<management channel>"
    approval_reference: APPROVAL-EX-017
    activation_start: "<timestamp with timezone>"
    activation_end: "<timestamp with timezone>"

  credential:
    mechanism_reference: "<actual mechanism>"
    vault_reference: "<reference if needed>"
    disclosure_to_user: "<actual policy>"

  evidence:
    aaa_record_reference: EVID-AAA-EX-017
    pam_session_reference: EVID-PAM-EX-017
    device_result_reference: EVID-DEVICE-EX-017
    raw_secret_logging: forbidden

  closure:
    new_access_verification_required: true
    existing_session_handling_reference: CLOSE-EX-017
    residual_access_review_required: true
~~~

Every field must map to configuration or a procedure with evidence.

For example, `configuration_write_required: false` does not prevent configuration edits if the role on the device remains full admin. When a mismatch is found, resolve the actual privilege rather than merely beautifying the record.

## 19. Real-world scenario: AAA change causes login lockout

### Context

The network team migrates Edge-A to a new AAA profile. They change role mapping and the path to AAA within the same window.

An already-open SSH session still works, so the operator declares success. After closing the session, new connections cannot log in. The console server also depends on the same path that was just modified.

### Issues in the plan

- Using the old session as evidence for new authentication.
- Bundling multiple interdependent changes without separate checkpoints.
- Not verifying an independent out-of-band path.
- Insufficient evidence of the role granted under the new mapping.
- Not testing AAA reject and unreachable states.

### Better design

Before the change, the team inventories management paths and prepares a tested recovery plan. They split changes by risk and define checks after each step.

After applying the mapping, an appropriately scoped identity opens a new connection. The team tests permitted tasks and operations that must be denied. They also reconcile accounting and configuration state.

Only when evidence of new access and proper results is obtained does the team close the change session according to plan.

If a check fails, the team halts progression, identifies the cause, and uses the evaluated fallback plan. Do not open administrative privileges to everyone just to quickly restore a login prompt.

### Change closure criteria

- Legitimate management sources can access the device.
- Roles match tasks and are not broader than intended.
- Out-of-scope operations are denied.
- AAA and audit operate properly.
- Recovery paths remain usable.
- Active configuration and saved state are verified.
- Temporary privileges, keys, or accounts created during the change are reconciled.

## 20. Test matrix

| Test case | Expected result |
|---|---|
| User outside granted set | Cannot open unintended privileges |
| Eligible user before activation | Cannot execute tasks requiring JIT |
| Observer role views permitted status | Succeeds |
| Observer role modifies configuration | Denied |
| Restricted operator modifies AAA | Denied if outside task |
| Switch to another device after approval | Re-evaluated or denied |
| Access via web or API | Subject to appropriate permission contract per channel |
| AAA returns reject | Does not escalate to strong privilege via out-of-policy fallback |
| AAA unavailable | Behavior matches designed fallback plan |
| Accounting failure | Signal raised and handled per policy |
| New connection after AAA change | Correct authentication and role |
| Unplanned host key change | Not automatically accepted |
| Expiration while session is open | Privileges and sessions handled per criteria |
| Key or token revocation | New issuance paths and old sessions checked separately |
| Automation credential rotation | Jobs use new version and preserve scope |
| Changes through controller | Desired state and device reconciled |
| Restore from backup | Does not unintentionally recreate revoked privileges |
| Break-glass usage | Evidence, time limit, and post-incident reconciliation present |

Execute in authorized environments and scope. Denial test cases should use low-impact operations; there is no need to cut production links to prove a role is restricted.

Results must record evidence sources and conclusion limits. "Unable to connect" due to a network fault is not equivalent to "IAM properly blocked access."

## 21. Common mistakes

### Using one admin account for the whole team

Weakens accountability, makes individual revocation difficult, and widens blast radius if credentials are compromised.

### Controlling only the VPN or bastion

Devices may still grant broad roles or expose other web, API, or console paths.

### Enabling AAA without authorization or accounting

Centralized login does not prove operations are restricted or adequately evidenced.

### Trusting role names or privilege level numbers

Must check actual tasks, context, parameters, and escalation paths.

### Treating configuration viewing commands as always low risk

Output may contain sensitive data or credentials.

### Assuming all TACACS+ deployments have the same protection level

Must know actual mode, transport path, and client-server deployment capabilities.

### Allowing strong fallback after every error

Can render a denial decision at the central source ineffective.

### Changing configuration without a recovery path

Can cut the very paths to AAA, PAM, and console currently in use.

### Testing with an old session then closing the change

An old session does not prove new authentication configuration works.

### Looking only at configuration without checking functionality

An accepted request does not prove control state and traffic behave correctly.

### Revoking group membership but forgetting keys and controllers

Other privilege paths may continue providing administrative capability.

### Keeping credentials in unprotected backups

Configuration backups can become a source of secret leaks or restore old privileges.

## 22. Hands-on lab

Design governance for a lab environment containing router Edge-A, switch Access-A, and the controller managing them.

Requirements:

- Support team only views required status.
- Operations team performs defined recovery tasks.
- Configuration changes require request and approval.
- AAA management is a separate privilege.
- Backup automation has its own identity.
- An emergency path exists when AAA is unavailable.
- An engineer can be revoked without disrupting legitimate administration for the team.

Deliverables:

1. Inventory of devices and management paths.
2. Dependency graph for AAA, PAM, time, logs, and out-of-band.
3. Role matrix by task, resource, and channel.
4. JIT flow for a change.
5. Fallback policy distinguishing rejection from unavailability.
6. Credential and rotation plan for humans, devices, and automation.
7. Change plan including new-connection verification.
8. Evidence chain across AAA, PAM, and device state.
9. Test matrix including denial and post-revocation cases.
10. Break-glass plan with post-use reconciliation steps.

If a lab device does not support a restriction, clearly document the gap and compensating controls. Do not claim command-level enforcement exists merely because a profile describes a desired set of operations.

## 23. Self-check questions

**Why does network device admin need PAM even with a dedicated management network?**

Because the network path is only one layer of control. Identities, roles, credentials, sessions, and device changes still require management.

**Does a successful AAA login prove all three functions are sufficient?**

No. Authentication, authorization, and accounting must each be verified as actually configured and used.

**Why is permission to edit role mappings also a privilege?**

Because it can grant stronger privileges to many principals without creating new accounts on the device.

**Does an active old SSH session prove an AAA change is correct?**

No. A new connection must be tested, checking both the assigned role and permitted tasks.

**Which states should fallback distinguish?**

At minimum, it must distinguish a denial response from the source, an unreachable source, and authorization or accounting errors, then apply the appropriate policy.

**Why does lease expiration not automatically revert configuration?**

The privilege lifecycle and the change lifecycle are two separate things. Valid changes may need to remain in place.

**Are configuration backups related to privilege revocation?**

Yes. They may contain old credentials or privilege assignments; restoring without reconciliation can reintroduce those privileges.

**What proves an administrative job has finished?**

Evidence of task outcome, final state, temporary privileges, active sessions, and residual access within the defined scope.
