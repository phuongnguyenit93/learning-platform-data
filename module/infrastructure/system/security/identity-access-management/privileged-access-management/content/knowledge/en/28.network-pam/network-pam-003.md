# Router administrator

## Lesson objectives

In the Network PAM chapter of the Privileged Access Management (PAM) module, a **router administrator** is an identity permitted to perform administrative operations on a router: modifying configurations, controlling management paths, handling routing, or managing components that affect the network.

This privilege can affect many systems behind the router. A small change to routes, ACLs, or management configuration can cause connectivity loss, open unintended access paths, or sever the very path used to recover the device.

This lesson focuses on controlling high-privilege access and does not replace platform-specific configuration documentation. Role names, policies, and pseudocode are design models. Examples involving Cisco IOS or IOS XE illustrate only the stated platform, not universal syntax for every router.

After this lesson, you will be able to:

- Identify all management paths to bring into PAM scope.
- Distinguish authentication, authorization, and accounting.
- Design task-based privileges instead of granting broad administration to everyone.
- Apply JIT, JEA, vaulting, and session controls.
- Execute changes with approvals, recovery plans, and independent verification.
- Link evidence across users, sessions, commands, and actual configuration state.

## 1. Why does router administration have a wide blast radius?

A router is not just a server to log into. It participates in forwarding traffic, maintaining control state, and exposing administrative interfaces.

Three planes can be analyzed:

| Plane | Conceptual role | Risk when improperly affected |
|---|---|---|
| Data plane | Forwards traffic per established state | Connectivity loss, misrouting, or service scope impact |
| Control plane | Maintains control information such as routing | Path changes or network instability |
| Management plane | Configures, monitors, and controls the device | Opening admin rights, disabling evidence, or locking out recovery paths |

A principal allowed to modify router configuration can impact all three. Therefore, protecting only the login password is insufficient.

### A single change can extend beyond one device

For example, an engineer modifies a routing policy to troubleshoot a service incident. If the policy applies more broadly than intended, impact can spread across multiple networks or sites.

PAM design must know:

- Which devices the user can operate on.
- Which configuration components may be edited.
- Which services and dependencies the task affects.
- Whether it can open more privileges or alter evidence.
- When the management path is lost, who can recover it and how.

Do not assess risk merely by counting commands in a ticket.

## 2. Inventorying every management path

A router can expose multiple administrative interfaces. Bringing only SSH through a bastion into PAM while an API or console retains broad rights creates uncontrolled paths.

| Access path | What must be defined |
|---|---|
| CLI via SSH | Identity, device verification, command privileges, and session |
| Web interface | Authentication, role, session, certificate, and evidence logging |
| Management API | Token, operation scope, duration, and logs |
| NETCONF or other configuration protocols | Identity, configuration data permissions, and transactional capability |
| SNMP | Protection level, read/write rights, and object scope |
| Direct console | Who has access, authentication method, and evidence |
| Console server or out-of-band path | Privileges on both the intermediate device and the router |
| Automation tools | Workload identity, artifact source, and device scope |
| Vendor support path | Users, duration, monitoring, and termination conditions |

SNMPv3 defines a security model with different levels; checking only the version number is not enough to conclude a management flow has both authentication and privacy. [RFC 3414: SNMPv3 USM](https://www.rfc-editor.org/info/rfc3414/)

### Device inventory

An administrative record should contain:

```text
device_id
platform_and_version
site_and_environment
owner_team
management_endpoints
trusted_host_identity
aaa_profile
supported_admin_interfaces
permission_profiles
credential_references
out_of_band_reference
evidence_sources
recovery_runbook
```

Do not store passwords, shared secrets, or private keys in the inventory. Use references to a protected vault.

IP addresses or hostnames should not be the sole proof of identity. Device verification mechanisms aligned with the protocol and a trusted registry are required.

### Out-of-band is also a privileged system

A console server can open access to many devices. If compromised, the blast radius can extend beyond a single router.

Console server login rights, port selection permissions, backup credentials, and session recording must be managed. Do not assume a path outside the data network is automatically safe.

## 3. Separating roles by task

Not everyone working with a router needs full administrative privileges.

| Illustrative role | Required capabilities | Privileges not granted by default |
|---|---|---|
| Observer | View appropriate state for diagnostics | Read secrets, modify config, or delete logs |
| Service operator | Run a defined set of operations | Edit AAA, open accounts, or change all routing |
| Configuration changer | Edit exact configuration part in plan | Modify privilege controls if task does not need it |
| AAA administrator | Manage access policies per workflow | Self-approve arbitrary network changes |
| Auditor | Read evidence and reconcile | Modify permissions or alter evidence |
| Automation identity | Execute artifacts within device scope | Open arbitrary shell or target any device |
| Emergency responder | Recover per designed scenario | Become a standing shared account |

Roles are design requirements. Actual separation depends on device capabilities, AAA, and intermediate tooling.

### "Read-only" still requires content control

A configuration-viewing command can display sensitive information, topology, or authentication-related values. Do not treat every command starting with `show` as harmless.

Classify output and provide only what the task requires. If a full configuration capture is needed for investigation, protect the capture as sensitive data.

### Granting permissions by action and context

A request should be more specific than "router admin":

```text
Subject: authenticated operator
Device: registered router
Task: replace approved policy
Scope: exact configuration object and permitted values
Duration: change window
Access path: controlled interface
Evidence: session, command or API, and before/after state
```

If the device only provides broad permissions, document that limitation and evaluate how brokers, runbooks, or additional controls constrain the work. Do not name a role "limited" and assume it is actually narrow.

## 4. AAA: three distinct decisions

AAA consists of:

- **Authentication:** who the subject is.
- **Authorization:** what the subject is permitted to do.
- **Accounting:** how activity is recorded.

TACACS+ provides separate authentication, authorization, and accounting components. Enabling one part does not automatically configure the other two in full. [Cisco IOS XE: Configuring TACACS](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/sec-vpn/b-security-vpn/m_sec-cfg-tacacs-0.html)

### Successful login does not prove correct authorization

A system may authenticate centrally yet place everyone into an overly broad privilege level. Or CLI may be controlled while an API uses a different role without the same limits.

Verify:

1. Who can establish a session.
2. Which role or privilege level is assigned.
3. Which commands or operations are permitted and denied.
4. Whether other interfaces enforce the same boundaries.
5. Behavior when AAA or evidence paths fail.

### Command authorization

On Cisco IOS XE, command authorization via TACACS+ can send administrator commands to AAA to decide allow or deny per configuration. [Cisco IOS XE: Hardening Guide](https://sec.cloudapps.cisco.com/security/center/resources/IOS_XE_hardening)

This is a useful mechanism, but should not be treated as a blanket guarantee across all commands, modes, APIs, and versions. The design must test exact supported scope and active configuration.

If only login is checked without checking sensitive actions, shortening the login window does not fully constrain work within the session.

### Protecting the AAA channel

Classic TACACS+ describes an obfuscation mechanism that does not meet modern encryption standards. The transport path must be protected and supported transport mechanisms verified on both ends. [RFC 8907: TACACS+ Security](https://www.rfc-editor.org/info/rfc8907/)

Do not conclude "we use TACACS+, so all administrative data is fully protected." Evaluate peer authentication, transport, shared secrets, and actual network boundaries.

## 5. Where does PAM sit in the management path?

An architecture might look like:

```text
User with individual identity
       |
       | authentication and access conditions
       v
PAM: eligibility, request, approval
       |
       | scoped session or operation as approved
       v
Broker / bastion / runner
       |
       | protected management protocol
       v
Router
       |
       +--> AAA: authorization decisions
       |
       +--> Independent evidence source
```

This is a model, not a mandate that every deployment contain identical components.

### Preserving accountability

Ideally, the device and AAA can distinguish individual identities. If an integration forces a shared technical identity at the router, PAM must link the originating user, session, and actual actions.

A shared username appearing in router logs does not by itself identify who made the request. Nor should shared credentials be handed to users while hoping all access goes through the broker.

### Verifying the right router

For SSH, an appropriate host key trust workflow is required. For TLS-protected APIs, check certificates and targets against trusted configuration.

Do not automatically accept a change in device identity merely because the hostname stayed the same. Hardware or keys may be legitimately replaced, but trust updates must be managed separately.

### Controlling direct access paths

If users can still connect directly using credentials retrieved from the vault, broker session recording does not cover that path.

Define permitted direct paths, authorized principals, and corresponding evidence. The goal is zero unintended privileged paths, not merely adding another tool to the diagram.

## 6. JIT and JEA for router administrators

### JIT restricts timing

A JIT entitlement can bind:

- Human or job identity.
- Device ID and management interface.
- Role or operation package.
- Ticket and immutable plan.
- Start time and deadline.
- Step-up authentication conditions.
- Approver and system owner.
- Session termination and verification method.

Checking expiration only at session start is insufficient if sessions can continue indefinitely. Define whether the deadline applies to session creation, each operation, or total session lifetime.

### JEA restricts work

A runbook might allow editing only one specific policy object with approved values. The user does not receive an arbitrary CLI.

Restrictions must cover parameters, artifacts, targets, and execution identity. If the user can inject arbitrary configuration snippets or modify the runbook, a narrow UI no longer provides real restriction.

### Do not check only command prefixes

A rule matching prefixes or simple expressions can misinterpret configuration modes, target objects, or syntax variants.

Rely on platform authorization capabilities and test meaningful cases. For automation, prefer a structured data model or change plan where appropriate.

Do not infer that an ACL on the SSH path enforces privileges for another management API.

### Privilege expiration differs from configuration rollback

A validly applied route or policy may need to remain after the JIT window closes. Ending privileges should not automatically delete business changes unless required by the plan.

Conversely, temporary resources or configurations created for an incident require a separate cleanup step. Clearly distinguish what expires:

```text
Ability to create new sessions
Privilege to act within a session
Active sessions
Temporary configuration
Retained business changes
```

## 7. Credentials and secrets require separate management

A router can involve multiple types of secrets:

| Type | Purpose |
|---|---|
| Individual or identity-linked credential | Authenticates human administrator |
| Technical credential for automation | Allows runner or broker access |
| Fallback local account | Recovers when central paths are unusable |
| Device-specific privilege-escalation secret | Unlocks elevated operation level if platform uses it |
| Shared secret with AAA | Links device with AAA service per supported mechanism |
| Secrets or keys for SNMP/API | Authenticates or protects respective management channel |
| Console server credential | Opens out-of-band path |

Do not lump them into a single "router password."

### Rotation requires knowing all consumers

Changing a local credential does not rotate an AAA shared secret. Changing a secret on the AAA server before the router updates can break authentication or evidence paths.

Procedures must define ordering, new-connection tests, and recovery paths. Do not confirm rotation solely from a session that existed before the change.

### Configurations and backups may hold authentication data

Configuration captures, transcripts, and support bundles require appropriate read permissions, storage, and retention. Do not attach full configurations to broadly visible internal tickets merely to prove work was done.

A value displayed in masked or transformed form should not automatically be treated as non-sensitive. Evaluate against actual capabilities and platform behavior.

### Fallback accounts must have a lifecycle

Emergency local accounts need an owner, secret storage, retrieval permissions, monitoring, and drills. After use, handle credentials and sessions per procedure.

Do not let fallback accounts become a routine operational path bypassing approvals.

## 8. Making changes without locking out the management path

A router change plan needs both business objectives and recovery capability.

### Before the change

Define:

- Device ID, platform, and version.
- Observed configuration baseline.
- Configuration objects to modify and permitted values.
- Expected impact on management, AAA, logging, and traffic.
- Whether the out-of-band path is actually usable.
- Rollback plan and trigger conditions.
- Person authorized to confirm results.
- How to handle command timeouts or session loss.

A line saying "backup console available" in an inventory does not prove the console works. Test according to organizational risk and policy.

### Protecting the baseline

If configuration changed after the plan was approved, a patch or script based on an old baseline may act incorrectly.

The runner should compare required state or appropriate revision before applying. Do not check only hostname.

When capturing configurations, keep original copies in a protected store. Diffs used for approval should mask secrets while preserving enough information to evaluate impact. Do not turn data masking into a reason to overlook critical privilege changes.

### During the change

Constrain tasks to the plan. When unexpected differences appear, halt or follow defined exception paths instead of widening privileges mid-session.

A command returning success proves only part of device processing. Read back state and verify actual impact within scope.

### After the change

Distinguish at least:

1. Device received configuration.
2. Active configuration matches intent.
3. Relevant operational state meets requirements.
4. Management paths and evidence remain usable.
5. Configuration is persisted as planned if platform requires it.
6. Privileges and sessions are properly terminated.

Do not close a ticket merely because the prompt returned.

## 9. Candidate, commit, and rollback are not the same on every router

Some platforms provide candidate configurations, commits, or change confirmation mechanisms. Other platforms apply changes differently.

NETCONF defines capabilities including candidate and confirmed commit. When the corresponding capability is supported, confirmed commit can revert configuration if not confirmed under defined conditions. [RFC 6241: NETCONF](https://www.rfc-editor.org/info/rfc6241/)

The design must verify real device capabilities and semantics rather than inferring them from having a NETCONF endpoint.

### Verification plan

A conceptual flow:

```text
Read baseline
    --> prepare change
    --> validate
    --> apply via appropriate mechanism
    --> independent verification
    --> confirm / save as planned
    --> re-read final state
```

Steps do not automatically form an atomic transaction across the whole network.

### Verifying from an independent path

If checks run only through the very session that modified the management path, some impacts may go undetected or confirmation may become impossible after disconnect.

The plan can use an independent probe for required conditions, such as management reachability or observable service status. Do not expand probes beyond assigned scope.

### Handling concurrent changes

A broad rollback can undo valid changes made by others. Know ownership, change windows, and locking or coordination supported by the platform.

A controller holding a lock in its own database does not prevent someone from configuring the router directly.

### Running configuration and startup configuration

Devices may separate active state from data used at startup. NETCONF also defines a separate startup capability. [RFC 6241: Configuration Datastores](https://www.rfc-editor.org/info/rfc6241/)

Therefore, the plan must specify whether persistence is required and how to verify it. Do not assume "commit succeeded" across all platforms carries the same meaning for surviving a reboot.

Do not actually reboot production merely to prove a PAM change persisted if that is not part of the plan.

## 10. Controlled automation flow

An immutable plan can be represented as:

```yaml
# Teaching model; not runnable configuration for a router or PAM.
changeId: network-change-351
revision: 2
requester: engineer-18
executor: network-runner
target:
  deviceId: router-site-A
  expectedPlatformProfile: registered-router-profile
  managementInterface: approved-interface
task:
  profile: update-approved-route-policy
  objectRef: policy-for-service-A
  artifactRef: reviewed-artifact-revision
  baselineRef: approved-baseline-reference
constraints:
  allowUserAdministration: false
  allowAaaChanges: false
  allowLoggingChanges: false
  allowOtherDevices: false
validity:
  start: approved-start
  deadline: approved-deadline
recovery:
  runbookRef: verified-recovery-runbook
verification:
  planRef: approved-verification-plan
```

Conditions in the model only take effect if mapped to real permissions and checks. Setting `allowAaaChanges=false` has no effect if the runner still accepts an arbitrary script capable of modifying AAA.

### Execution pseudocode

```text
function executeApprovedRouterChange(session, changeId):
    actor = authenticate(session)
    plan = loadImmutableApprovedPlan(changeId)

    require actorMayRequest(actor, plan)
    require approvalValidForExactRevision(plan)
    require trustedNow() within plan.validity

    target = trustedDeviceInventory(plan.deviceId)
    require target.allowedFor(plan.executor, plan.taskProfile)

    connection = openVerifiedManagementConnection(target)
    require observedDeviceIdentity(connection) matches target.identity

    observed = readRequiredBaseline(connection)
    require baselineCompatible(observed, plan.baselineRef)

    operation = reserveExecutionIntent(plan.id, plan.revision, target.id)
    artifact = loadTrustedArtifact(plan.artifactRef)
    require artifactMatchesApprovedTask(artifact, plan)

    result = applyWithSupportedRecoveryMechanism(
        connection,
        artifact,
        operation,
        plan.recovery
    )

    evidence = runApprovedVerification(plan.verification, target, result)

    if evidence.satisfiesPlan:
        finalizeAccordingToPlatformAndPlan(connection, plan)
        verifyFinalState(connection, plan)
    else:
        enterApprovedRecoveryPath(operation, plan, evidence)

    recordMetadataAndProtectedEvidence(operation, evidence)
    endAccessAccordingToPolicy(operation)
```

Functions represent design responsibilities. They do not guarantee every router offers identical transactions, rollbacks, or identity checks.

### Timeout does not mean no change occurred

A command or API call may have modified configuration while the response was lost. Do not resend a non-idempotent change merely because the client timed out.

Re-read state, reconcile journals, and decide next steps. If the outcome is unknown, record an undetermined state.

### Retries must not expand scope

Keep change ID, revision, target, and artifact fixed. A retry must not automatically pick an alternate device, escalate privileges, or use a broader credential unless permitted by the plan.

If the deadline expires while work is incomplete, have a safe handling branch. Do not extend indefinitely merely because a job has not finished.

## 11. AAA failure and break-glass paths

### Distinguishing denial from inability to authenticate

In Cisco IOS XE method lists, an authentication denial response differs from an error or no response; progression to the next method depends on that result. [Cisco IOS XE: Configuring Authentication](https://www.cisco.com/c/en/us/td/docs/routers/ios-xe/security-vpn/security-vpn/m_sec-cfg-authentifcn-0.html)

Key distinction to test:

```text
AAA is operational and denies the user
    versus
AAA is unavailable
```

Do not design local paths as an automatic bypass for every deny decision. Nor should you assume successful fallback authentication guarantees fallback authorization and accounting behave as intended.

### Break-glass must be prepared in advance

An emergency path should define:

- Conditions permitting use.
- Who may request and retrieve credentials.
- Authentication method when central systems fail.
- Permitted devices, interfaces, and tasks.
- Backup evidence when primary channels are unavailable.
- Termination, rotation, and post-recovery reconciliation.

If all recovery paths depend on the failing router or AAA system itself, adjust the design before an incident occurs.

### Do not turn connectivity loss into a reason to open all privileges

When a change breaks management access, follow the defined recovery runbook. Do not create a standing shared account or disable all controls across multiple routers to fix one device.

Responder privileges may be broader than daily tasks, but still require scope, accountability, and appropriate evidence.

### When logging is unavailable

The organization must decide beforehand which changes are blocked and which emergency mechanisms apply. Do not quietly treat missing logs as normal conditions.

If a backup evidence source must be used, protect it and reconcile when primary systems return. Do not log credentials in transcripts as a substitute for authentication evidence.

### Recovery is not the end

After the incident:

1. Check local accounts and paths that were used.
2. Handle related credentials and sessions.
3. Reconcile all configuration changes.
4. Restore AAA and collect evidence.
5. Verify no unintended emergency privileges remain.
6. Record incomplete items and accountable owners.

A break-glass account sitting in a vault still requires periodic review, even if unused for months.

## 12. Evidence from session to network state

There are at least four layers of evidence:

```text
Request and approval
    --> login / session
    --> command or API
    --> observed configuration and state
```

Do not use one layer to replace all others.

### Accounting and recording have different roles

Accounting can supply session or command events per configuration. Recording can help review interactive work. Coverage must be checked for both.

A transcript showing a user typed a command does not prove the command was accepted or that the final state is right. Nor does a configuration diff prove who performed it without identity linkage.

### Information to correlate

| Evidence group | Typical contents |
|---|---|
| Subject | Original identity, router identity, executor |
| Authority | Change ID, revision, approver, and scope |
| Session | Session reference, interface, start/end times |
| Device | Device ID, verified identity, platform |
| Operation | Permitted/recorded commands or APIs, results, and error codes |
| Configuration | Baseline, actual changes, and final state |
| Operations | Results of approved verification checks |
| Closure | Blocking new sessions, handling old sessions, revocation, and exceptions |

A correlation strategy across sources is required; do not assume every system shares a single session ID.

### Protecting sensitive content

Configuration outputs, support bundles, and recordings can contain secrets or internal data. Require:

- Read and export permissions.
- Appropriate classification and masking.
- Retention limits.
- Detection of deletion or collection stoppage.
- Ways to supply audit evidence without distributing credentials.

Do not grant full evidence-deletion rights to the same principal being monitored.

### Time and evidence gaps

Devices and services need appropriate time sources for reconciliation. If logs arrive late or have gaps, report limitations explicitly.

"No events found" can mean no activity occurred, or it can mean logging was interrupted. Verify collection health before concluding.

## 13. Vendors, support staff, and remote sessions

A support partner may need short-term diagnostic privileges. Do not issue a long-lived shared account with the same privileges as the internal admin team.

The plan should include:

- Verified identity.
- Device and support purpose.
- Accountable internal owner.
- Appropriate role or operation set.
- Time limit.
- Monitoring requirements if needed.
- Limits on downloading configurations or support bundles externally.
- Privilege termination and credential handling.

Do not assume a support engineer connecting via VPN constitutes full control of router privileges. VPN is only part of the access path.

### Distinguishing view and modify privileges

A support session can start with observation rights. If configuration needs changing, perform scoped changes through the workflow rather than pre-opening every capability just to avoid another approval.

When output must be shared, check for sensitive data and approved recipients within authorized scope.

## 14. Responding when an admin account is compromised

Changing a password is one step, not the whole response.

Assess:

- Surviving CLI, web, or API sessions.
- Newly created credentials or accounts.
- Modifications to trust, AAA, management paths, or logging.
- Changes to routing and traffic-filtering configuration.
- Modifications to persistent configuration or deployment artifacts.
- Secrets and backups that may have been accessed.

### Evidence-based response sequence

1. Protect recovery paths and appropriate evidence sources.
2. Block new sessions from affected paths.
3. Handle related sessions and credentials per device capability.
4. Re-read configuration and compare against a trusted baseline.
5. Check persistent privilege-creation paths.
6. Restore changes according to an authorized plan.
7. Independently verify management capability and service health.
8. Review other devices sharing affected credentials or policies.

Exact order depends on urgency. Do not wait to gather every detail if stopping ongoing impact must take priority.

### Do not rely solely on a compromised source as evidence

If an admin account could modify logging or configuration, cross-check against independent sources when available. A current running configuration may not reveal changes that occurred and were later deleted.

Nor does normal traffic at inspection time prove no persistent privilege changes remain.

## 15. Scenario: policy change severs path to AAA

### Context

An engineer is approved to modify a policy for a service. The change accidentally affects the path the router uses to reach AAA and log collection.

Existing sessions remain active, but a new login does not follow the intended path. Checking only the old session could mislead the team into thinking everything works.

### Points to verify

- Were the exact policy and scope applied?
- Can the router still reach AAA via the designed path?
- Can a new session authenticate and receive the correct privileges?
- Do accounting or logs reach their destination?
- Is out-of-band usable if recovery is needed?
- Is the configuration confirmed or saved as planned?

### Design handling

Put these conditions into the verification plan before the change. If they fail, follow the platform-appropriate rollback or recovery mechanism.

Do not simply open all fallbacks so logins work and declare the incident over. Restore proper privilege boundaries, check used emergency paths, and reconcile evidence.

This scenario shows that verifying new logins, authorization, and evidence must be built into the network change plan, not added afterward if time permits.

## 16. Lab exercise

Use authorized lab routers or models without connecting to production networks or using real secrets.

### Step 1: Map management paths

List existing CLI, API, web, SNMP, console, AAA, PAM, and automation tools.

For each path, record principals, roles, credential references, target verification method, and evidence sources.

### Step 2: Define three tasks

For example:

```text
Observe:
  view needed status, do not read secrets or edit config

Narrow change:
  edit one specific lab object per approved artifact

Emergency response:
  recover management path per controlled runbook
```

Map these to real device capabilities. Do not merely rename roles on paper.

On suitable Cisco IOS devices, observation commands such as `show version`, `show users`, or `show ip interface brief` can support practice. Check privileges and output content on the lab version; do not place raw sensitive data into reports.

### Step 3: Test scenarios

| Scenario | Expected result |
|---|---|
| Right person, right router, within window | Opens only task-scoped privileges |
| Observer attempts to edit config | Blocked |
| View command may expose sensitive config | Restricted or protected per classification |
| User changes target after approval | Old plan no longer valid |
| Artifact modified after approval | Not executed as the old artifact |
| Router identity mismatches inventory | Halt and investigate, do not auto-accept |
| CLI restricted while API retains broad rights | Identified as an out-of-design privilege path |
| AAA active and denies user | Does not automatically fall back to broad local rights |
| AAA unavailable | Fallback path operates per tested policy |
| Authentication succeeds but authorization wrong | Caught before declaring control complete |
| Config changes path to AAA or logging | Verification plan detects it |
| Command times out after possible application | Reconcile state, do not retry blindly |
| Concurrent change outside baseline | Halt or handle per plan, do not overwrite blindly |
| Rollback mechanism triggered | Restores exact scope and re-verifies |
| JIT expires while session remains alive | Handled per session policy, not just closing ticket |
| Credential rotation | New connections verified, old sessions handled separately |
| Break-glass usage | Evidence present, privilege ended and reconciled |
| Partner support session closed | No unplanned accounts or credentials left behind |
| Log and recording check | Links user, operation, target, and result; no secret leaks |
| Lab model restart if part of plan | Verifies persistent state per platform |

### Step 4: Finalize records

Records should include:

- Management path inventory.
- Task and privilege matrix.
- A JIT plan with an immutable artifact.
- Verification plan and recovery runbook.
- Evidence of one allowed operation and several denied attempts.
- A simulated AAA failure or management path loss.
- Post-lab handling of credentials, sessions, and temporary configurations.

If a capability is only modeled and not verified on a device, state that limitation explicitly. Do not substitute diagrams for execution results.

## 17. Common design mistakes

**Protecting only SSH while leaving other interfaces exposed.** All management paths and configuration write capabilities must be inventoried.

**Centralized authentication granting the same broad rights to everyone.** Authentication does not replace task-based authorization.

**Assuming every view command is safe.** Output may contain secrets or sensitive information.

**Using one shared administrative credential across multiple devices.** Blast radius and accountability difficulty increase; design appropriate identities and scopes.

**Treating fallback as a way to bypass every deny.** Distinguish AAA being unavailable from AAA returning a denial.

**Checking only the existing session after a change.** Verify new session creation paths, effective privileges, and related evidence sources.

**Assuming all routers share the same commit and rollback.** Check platform, capabilities, and configuration persistence mechanisms.

**Closing JIT without handling sessions.** Request deadlines and actual ability to act must be reconciled.

**Automatically rolling back all configurations on privilege expiration.** Privilege revocation differs from reverting business changes; follow the plan.

**Keeping break-glass as an everyday operational path.** Require scope, drills, usage controls, and post-recovery handling.

Router administrator is a privilege capable of altering both the network and the network's own management controls. PAM must bind identity to task, govern all access paths, and maintain evidence from approval through actual state. Combining narrow privileges, clear time limits, and tested recovery capabilities enables administrative rights to support work while remaining reconcilable.
