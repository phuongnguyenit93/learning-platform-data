# Block Remote Access Paths

## 1. Objective of Blocking Remote Access

When a privileged account is suspected of compromise, an anomalous administrative session appears, or a bastion shows signs of intrusion, the immediate objective is to prevent the actor from continuing to control systems. In the context of Privileged Access Management (PAM), this goes beyond locking an account or shutting down a VPN tunnel. It requires simultaneously controlling the accessor, granted privileges, active sessions, and every network path capable of reaching sensitive resources.

**Blocking remote access paths** is a coordinated set of actions aimed at preventing the creation, re-establishment, or continued use of remote administrative paths within the incident scope. The desired outcome is that unauthorized control is no longer effective, while the response team retains a controlled administrative channel for investigation and recovery.

A disabled account with an open SSH session may not yet be contained. A disconnected—but not logged-off—RDP session may retain an active login state on the target machine. A blocked VPN when the server still accepts direct connections from another management network also falls short. Therefore, success criteria must tie to actual access paths and states, not merely a "success" notification from one tool.

After this lesson, learners should be able to:

- Identify remote access paths associated with an identity, device, session, or target host.
- Distinguish identity locking, privilege revocation, secret revocation, session termination, and network blocking.
- Choose containment scope matching severity and the trustworthiness of management infrastructure.
- Sequence blocking actions with clear owners, verification evidence, and an active response channel.
- Establish reopening conditions grounded in least privilege, JIT/JEA, and observability.

## 2. Scope: Which Administrative Paths Must Be Considered?

Remote access in PAM encompasses every mechanism enabling a subject to control or modify a resource from another location. It is not limited to remote desktop interfaces.

| Access Path Category | Examples in Administrative Environments | What to Inspect During an Incident |
| --- | --- | --- |
| Network ingress | VPN, identity-aware access gateway, dedicated management network | Active connections, source devices, network routes, and target reachability |
| Administrative intermediaries | Bastion, jump host, PAM proxy, session gateway | Proxied sessions, permissions to open new sessions, backup paths |
| Target host protocols | SSH, RDP, web admin interfaces, remote OS management services | Listeners, login sessions, local privileges, and authentication mechanisms |
| API-based administration | Infrastructure APIs, cloud control planes, orchestration tools | Tokens, roles, identity-linked sessions, and submitted tasks |
| Agent-maintained access | Remote support tools, connectors, management agents | Outbound channels, agent identity, command origin |
| Emergency or infrastructure channels | Management consoles, out-of-band channels, break-glass accounts | Degree of independence, authorized users, and activity logs |

A path to a target may comprise multiple components:

```text
Administrative device
    -> Network access gateway
    -> Bastion or PAM session gateway
    -> Administrative service on target host
    -> Privileges to execute commands or alter configuration
```

However, alternate paths may also exist, such as direct connections from internal subnets, backup gateways, outbound-connecting agents, or control-plane APIs. Blocking the standard path does not prove all paths within the incident scope are blocked.

The scope of this lesson is **containment of remote privileged access**. This isolation does not by itself remove malware, scheduled tasks, configuration changes, or exfiltrated data. Those issues must continue to be investigated and addressed in the incident response process.

## 3. Separating Five Commonly Confused Controls

### 3.1. Locking Identities

Locking or temporarily disabling an identity aims to prevent it from authenticating further or receiving additional privileges under active mechanisms. This is a necessary control layer when a privileged account is suspected of compromise.

Effect on old sessions depends on the system. A target host may have accepted authentication earlier and not re-query account status during the session. Cached tokens or credentials may also have independent lifecycles.

Therefore, never use an "account disabled" event as sole proof that all sessions are invalidated.

### 3.2. Revoking Privileges and Blocking New Issuance

This category includes canceling active JIT grants, removing membership from temporary admin groups, suspending pending approval requests, and preventing new privilege grants to affected resources.

Examine the provisioning workflow too. If current privileges are removed while an approval flow or automation continues re-granting them, the access path may reopen right after the response team blocks it.

For JEA, restricting allowed commands reduces blast radius, but does not replace terminating a session actively controlled by an adversary.

### 3.3. Revoking or Replacing Authentication Material

Authentication material may include passwords, SSH keys, certificates, tokens, agent secrets, or vault-issued credentials. Choose measures based on credential type and how target hosts validate them.

- Changing a password invalidates the old password where updated, but does not automatically terminate already authenticated sessions.
- Removing trusted keys from targets helps only on targets receiving the change; inventory everywhere the key is valid.
- Revoking a certificate works only if verifiers enforce the corresponding revocation mechanism. Do not assume all targets check the same revocation source.
- Issued tokens may continue being accepted until expiration or until revocation takes effect at enforcement points.
- Rotating service account secrets requires coordinating with consuming applications to avoid causing additional operational outages.

An exposed secret must undergo credential lifecycle handling alongside containment of sessions and access paths.

### 3.4. Terminating Existing Sessions

Sessions may exist at VPN gateways, PAM gateways, bastions, target hosts, or API control planes. One user may simultaneously hold multiple sessions and multiple tokens, including across standby nodes.

Clearly distinguish:

- **Disconnect:** the UI or transport channel drops; target login state or tasks may persist.
- **Terminate or logoff:** the session ends per system mechanisms; detached tasks must still be checked.
- **Revoke session or token:** authentication state is revoked per specific mechanisms; verify enforcers received and applied it.

Never infer that a gateway operation definitely cleared all sessions, processes, or privileges on target hosts.

### 3.5. Blocking Network Paths

Network blocking stops administrative traffic from traversing a control point: firewalls, network segmentation, port access policies, or host firewalls.

This layer is useful when identity revocation has latency or when the identity system is not yet trusted. However, new network policies may affect only new connections; handling of established connections depends on the device, connection state, and how rules are applied.

Verify new and existing connections separately. When connection state must be flushed, do so selectively per approved plan and assess impact on legitimate flows.

## 4. Determining Containment Scope from Evidence

### 4.1. Ask Questions Across Four Object Types

Before selecting controls, identify suspected affected objects:

1. **Identities:** human admin accounts, shared accounts, service accounts, federated identities, or emergency accounts.
2. **Source devices:** admin workstations, VPN clients, automation hosts, or remote support devices.
3. **Intermediaries:** bastions, PAM proxies, gateways, connectors, or command-dispatch systems.
4. **Target resources:** servers, network devices, secret vaults, databases, or control planes.

The same anomalous login event can yield different response scopes. If evidence shows a credential leaked while the admin device remains trusted, containment can focus on the identity, sessions, and reachable targets. If the admin workstation is compromised, accounts used on that machine also enter investigation scope. If a bastion is compromised, all sessions passing through it and credentials reachable from it must be evaluated.

### 4.2. Build a Minimum Access Map

A containment map needs only to answer "who can reach where via which path," without waiting to complete a full infrastructure diagram.

Minimum fields include:

- Identities and related privilege groups.
- Source devices or source network zones.
- Access gateways, bastions, proxies, or intermediate connectors.
- Reachable target hosts and administrative services.
- Credential types, issuers, acceptors, and validity periods.
- Active sessions, session IDs, and observation timestamps.
- Fallback mechanisms and paths capable of bypassing PAM.
- Control owners, planned actions, and log sources for verification.

A single IP address rarely suffices to identify a subject. NAT, shared hosts, proxies, and dynamic addresses can cause multiple activities to share one source IP. Combine IP with identity, device ID, session ID, and time.

### 4.3. Do Not Wait for Perfect Data While Harm Continues

If an actor is making dangerous changes or exfiltrating data, the response team may need to immediately isolate an identified zone within authorized scope. Document rationale, assumptions, and expected impact, then refine the map from gathered evidence.

Conversely, when suspicion is low and availability requirements are high, narrower controls can be applied while verifying further. Decisions rely on ongoing risk, evidence reliability, and operational consequences; do not apply a single fixed wait time across all incidents.

## 5. Selecting Isolation Level

| Observed Situation | Potentially Suitable Initial Containment Scope | Conditions to Verify |
| --- | --- | --- |
| Individual admin account suspected compromised | Stop issuing privileges to identity, end related sessions, block exposed credentials | No sessions or alternate paths remain for that identity in scope |
| Admin device compromised | Block device at ingress gateways and relevant segments, review identities used on device | Access paths from device no longer work; response team uses clean device |
| Bastion or gateway compromised | Isolate that component via still-trusted control points, switch response channel | Targets unreachable via suspected component; independent admin capability intact |
| Target host controlled by adversary | Restrict admin paths to target and paths target could use to propagate | Unauthorized access blocked; investigation channel narrowly scoped |
| Identity unknown while active harm occurs | Isolate zone or target set per evidence and emergency authority | Scope stops impact; business impact monitored |

This table illustrates reasoning, not an automated rulebook. Expanding or narrowing scope must be decided by the incident commander in coordination with system owners under pre-arranged authority.

A useful principle is selecting the **smallest scope sufficient to stop the observed threat**, paired with explicit expansion criteria if evidence of other paths emerges. A narrow scope that misses an ingress path fails containment; an overly broad scope can strip the response team of control and disrupt unrelated systems.

## 6. Preparing the Response Channel Before Locking Yourself Out

### 6.1. Response Channel Must Have Appropriate Independence

Before blocking components currently used by the response team, test a sufficiently trusted alternate administrative path—for instance, an infrastructure-team console or pre-prepared out-of-band channel.

"A break-glass account exists" is not enough. Verify:

- Emergency credentials remain usable and are retrieved via controlled procedures.
- The accessing device does not fall within suspected compromised scope.
- The network path to the console does not traverse the very gateway about to be isolated.
- Authentication does not depend entirely on a service currently lacking trust.
- Assigned personnel can actually reach the exact targets.
- Emergency activity continues to be logged, or an approved alternate logging plan exists.

A network-level out-of-band channel might still share an identity provider or management platform with the affected system. Independence must therefore be checked across network, identity, and control plane.

### 6.2. Controlling Emergency Exceptions

Response channels must not become indefinite bypass paths. Every exception needs an accountable owner, access source, target set, allowed permissions, expiration, and closing conditions.

If normal session recording is untrusted, the response team must log that limitation and use alternate evidence sources per organizational workflow. Never treat missing recordings as a default excuse to skip tracking users and changes.

Testing the response channel should use harmless operations sufficient to confirm reachability and needed privileges. Never make destructive changes merely to prove privileged access works.

## 7. Coordinated Blocking Workflow

### Step 1 — Log Incident and Establish Decision-Maker

Open an incident record with a unique ID. Record timestamps under a unified standard, alert source, suspected targets, critical resources, and ongoing activity.

Assign the incident commander, PAM operator, identity administrator, network controller, and target system owner. One person may fill multiple roles in small organizations, but accountability for each action must remain clear.

Emergency actions must follow established authority. Record who decided, on what basis, and which scope was authorized, even when policy permits acting first and completing paperwork afterward.

### Step 2 — Capture Critical State When Conditions Permit

Collect session states at PAM, gateways, bastions, and relevant targets; record session IDs, accounts, sources, targets, start times, and observation timestamps. Save available logs and recordings via approved mechanisms.

For control changes, record current configurations sufficiently for comparison and targeted restoration. Avoid exporting secrets or unnecessary sensitive data into incident tickets.

Never prolong state capture if it lets harmful activity continue. When blocking first is required, explicitly note which data could not be captured and why.

### Step 3 — Verify Clean Admin Channel and Recovery Plan

Confirm the chosen independent channel is usable. Verify that planned blocks will not simultaneously sever routes, identities, or policies protecting that channel.

The recovery plan must specify which changes are reversible, who is authorized to revert them, and what evidence indicates it is safe to do so. Restoring connectivity never means restoring exposed credentials or re-enabling untrusted components.

### Step 4 — Prevent Re-Issuance and Reconnection

Suspend new privileged access grants within incident scope, cancel or hold pending approval requests, and prevent automation from re-provisioning revoked privileges.

Depending on risk, simultaneously apply blocks at remaining trusted ingress points so the actor cannot keep opening new sessions while the team terminates old ones. If teams execute in parallel, align on a coordinated effective time and one consolidator of outcomes.

Do not wait for all credential tasks to finish before blocking network paths when harmful activity continues.

### Step 5 — Terminate Sessions and Revoke Auth Validity

Use reconciled session and account identifiers to terminate sessions across required layers. Check sessions on backup gateways, direct host sessions, and API sessions invisible in the PAM UI.

Revoke JIT entitlements, tokens, or authentication material per each platform's capabilities. Add potentially exposed credentials to replacement and usage-inspection plans.

For session recordings, ensure data recorded before termination is preserved if supported. Never delete sessions or logs merely to make the UI display "inactive."

### Step 6 — Block Remaining Paths to Resources

Apply network and host-level controls to eliminate remaining open paths in scope. Consider direct access, internal network routes, agent channels, and other management planes.

For a suspected compromised bastion, do not rely solely on confirmations reported by the bastion itself. Use trusted control points outside the suspected scope, such as network segmentation or independent infrastructure management suited to the architecture.

Changes must reference the incident ID and rule or config IDs. Avoid overwriting entire policy sets just to block one flow unless necessary.

### Step 7 — Verify from Multiple Observation Points

Confirm no new sessions can open via blocked paths, old sessions ended per objective, and target systems no longer accept activity over those paths.

Cross-check results among PAM, network gateways, and target hosts. A suspected compromised component must never be the sole source confirming success.

If a path cannot yet be tested, mark it unverified and assign an owner. Never flip that status to "blocked" simply because no new activity appeared.

### Step 8 — Monitor Reconnection Attempts and Hand Off Investigation

Monitor attempts to reopen sessions, re-grant privileges, alter policies, or use related identities from other sources. If new paths surface, update the access map and expand containment within authority.

Hand off surviving target-side states to the investigation team. Running processes, submitted jobs, or saved changes can keep causing harm even after remote access paths are gone.

Steps above have dependencies, though strict sequential execution is not mandatory. When impact is ongoing, blocking layers can be coordinated in parallel once authority, response channel, and verification methods are established.

## 8. Commonly Missed Paths

### 8.1. Direct Access Bypassing PAM

Targets may allow administration from both a PAM proxy and a legacy management subnet. Stopping only the PAM session leaves the direct path intact.

During containment, inspect the policies actually enforced by target hosts and networks. While routing all privileged access through managed paths is a long-term goal, immediate incident handling requires blocking identified unauthorized paths directly rather than waiting for a re-architecture project.

### 8.2. Outbound Connections Maintained by Agents

A remote support tool may hold an outbound channel from the target host to a relay service. Blocking inbound SSH or RDP does not necessarily break this channel.

Identify the command-issuing platform, agent identity, access privileges, and related connectivity policies. If disabling the agent or blocking its destination is required, assess impacts on observability and system management as well.

### 8.3. Protocols, Addresses, and Backup Paths

Do not assume a single rule for one port and one address family covers every path. Target hosts may have multiple interfaces, services on alternate ports, or separate IPv4 and IPv6 reachability.

Standby gateways or incompletely replicated policies can keep accepting sessions. Enforcement evidence must cover the full node set receiving changes, not just the node open in an operator's console.

### 8.4. Tokens and APIs Replacing Interactive Sessions

An actor can continue sending administrative operations via API even after desktop sessions close. API identities, tokens, and role privileges must enter containment scope where relevant.

Revoking new privileges does not automatically cancel tasks already accepted by the system. The response team must check running jobs and scheduled changes per platform capabilities.

### 8.5. Local and Shared Accounts

Locking a centralized identity does not necessarily affect local accounts on target hosts. Shared accounts further complicate attribution and distinguishing legitimate sessions.

When a shared account must be blocked, coordinate with the service owner to assess impact. If users cannot be separated immediately, it may be necessary to block all paths for that account within incident scope and provide a controlled alternate channel for legitimate users.

## 9. Verifying Containment with Observable Criteria

### 9.1. Verification Matrix

| Objective | Controlled Verification Method | Evidence to Retain | What Cannot Be Concluded from This Test Alone |
| --- | --- | --- | --- |
| Cannot open new sessions | Test from authorized test source to exact target set over blocked path | Time, source, target, outcome from enforcement point | Untested paths are also blocked |
| Old sessions ended | Reconcile session IDs at intermediary and target | End event, session state, timestamp | All processes spawned by the session stopped |
| Privileges do not auto-reissue | Inspect pending requests, policies, and related automation | Suspension decision, grant/deny events | No other credentials exist beyond reviewed set |
| Network block effective | Observe decision at exact control point and authorized test flows | Rule ID, config snapshot, logs, or telemetry | No API or agent uses another path |
| Response channel usable | Run harmless operation from clean device over approved path | Tester, route, target, and result | All management infrastructure is clean |

A timed-out test does not by itself prove a firewall blocked properly. Timeouts can stem from routing errors or an offline target. Whenever possible, corroborate with enforcement-point decisions and target resource health.

Similarly, no new access logs is only a signal. If log pipelines are delayed or collectors do not cover that path, silence does not confirm containment.

### 9.2. Scope and Timestamp of Conclusions

A good conclusion specifies subjects, paths, timestamps, and testing limits. Example:

> As of verification time, listed sessions of the affected admin account have ended on the gateway and both target hosts. Authorized tests from relevant source zones failed to open new sessions via the gateway and identified direct path. The response console channel remains operational. The path through the backup connector awaits testing and is not yet confirmed.

This conclusion is far more useful than "account locked, incident handled," because it avoids conflating containment with root cause eradication and full recovery.

### 9.3. Post-Block Observation Window

Select observation duration based on risk, policy sync latency, token lifetimes, automation cycles, and log collection latency. No single minute count fits every environment.

If a policy applied on some nodes while unconfirmed nodes remain, status stays partially blocked for that scope. The team must resolve ineffective nodes or apply another sufficiently trusted blocking layer.

## 10. Evidence and Change Logs

Containment records should allow others to reconstruct what happened, why decisions were made, and how systems changed.

Each significant action should record:

- Incident ID, approver, and executor.
- Request, execution, and verification timestamps with time zone or time standard.
- Related identities, devices, targets, session IDs, or rule IDs.
- Before/after states, tool outputs, and independent evidence if available.
- Business impact, retained exceptions, and exception deadlines.
- Paths to preserved logs, recordings, or configuration snapshots.
- Open follow-up items, owners, and reopening conditions.

Do not record passwords, private keys, or bearer tokens in tickets. To reference a credential, use its vault object ID or a controlled reference.

Raw logs should be preserved with appropriate access controls. Hashes verify whether data changed after collection, but do not prove collected data was complete or accurate. Record provenance, collection method, and chain of custody per organizational procedure.

If sources exhibit clock skew, retain original timestamps and document adjustments when building timelines. Never alter originals merely to make timestamps appear aligned.

## 11. Example: Admin Account with Unscheduled Sessions

### 11.1. Context

A system has two application servers administered through a PAM gateway. Admins use VPN from dedicated workstations. Beyond the standard path, a legacy management subnet can still directly reach administrative services on both servers.

Monitoring detects the admin account opening sessions to both servers outside maintenance windows. The account owner confirms they are not performing the activity. Further evidence shows the session modifying sensitive configurations.

The incident commander authorizes containment for the account, related sessions, and administrative paths to both servers. A console channel is prepared for the response team from a clean device.

### 11.2. Actions to Coordinate

The PAM team halts new privilege grants for the affected identity, suspends pending requests, and records session IDs. The identity team locks the account per procedure. The network team applies blocking policies to stop reconnections from the source and across identified paths, including the direct route from the legacy management zone.

Operations terminates sessions on the gateway and verifies login states on both target hosts. Potentially exposed credentials enter replacement planning. If a credential also serves automated jobs, the service owner coordinates replacement and job checks.

Actions align under the same incident record. When parallel execution is needed to stop ongoing impact, each team reports enforcement timestamps and outcomes to the consolidator.

### 11.3. Hypothetical Verification Outcomes

- Both initially observed sessions show end events on the gateway and no longer appear logged in on targets.
- Authorized tests over standard and direct paths fail to establish new sessions within blocked scope.
- The response console operates from a clean device and is restricted to assigned personnel.
- Related privilege requests are neither auto-approved nor recreated.
- A task created on a target host prior to blocking persists and is handed off for investigation.

The final point shows blocking remote access limited further control, yet did not automatically resolve all artifacts or effects already produced on target hosts.

## 12. Modeling Actions to Avoid Blind Operations

A containment plan should specify preconditions, actions, verification tests, and exit criteria. The example below illustrates plan structure only; it is not a configuration for any PAM product or deployment script:

```yaml
incident: IR-DEMO-001
objective: prevent unauthorized administrative access to identified targets
scope:
  identity: privileged-user-demo
  targets:
    - application-node-a
    - application-node-b
actions:
  - name: suspend-new-access
    owner: pam-operator
    verify: no remaining requests or policies re-granting privileges in scope
  - name: terminate-observed-sessions
    owner: system-operator
    verify: reconcile session identifiers at intermediary and target hosts
  - name: block-remaining-paths
    owner: network-operator
    verify: test standard and inventoried direct paths
emergency_access:
  owner: incident-commander
  path: approved-console
  source: verified-clean-admin-device
  expiry: explicit-time-approved-in-incident-record
reopen_gate:
  - related root cause addressed or residual risk approved
  - exposed credentials replaced within verified scope
  - access paths restricted and monitored
```

When partially automating the workflow, preserve the ability to halt and require authorized human intervention when outcomes are ambiguous. Never transition directly to completed solely because an API acknowledged the request.

```text
If scope or authority is invalid:
    stop and escalate to accountable owner

Confirm response channel matches planned actions
Capture critical state if conditions permit
Prevent new issuance or re-creation of privileges in scope
Coordinate blocking access paths and terminating sessions
Verify outcomes at relevant enforcement points

If unverified paths remain or an action failed:
    keep containment status incomplete
    assign owner and consider alternate blocking layer
Else:
    record containment within verified scope
    continue monitoring and hand off investigation
```

Automation must handle safe re-runs: recognizing existing rules, already terminated sessions, or already revoked privileges. It must also avoid reverting legitimate changes from other teams or automatically reopening access paths when a later step fails.

## 13. Reopening Access After Containment

### 13.1. Set Risk-Based Reopening Gates

Never reopen simply because a user reports inability to work or a fixed interval elapsed. Evidence must satisfy established recovery conditions.

Typical conditions to evaluate include:

- Source device is confirmed trustworthy or replaced with a clean device.
- Identities and related authentication methods have been handled per investigation findings.
- Exposed credentials have been replaced everywhere verified to use them.
- Affected bastions, gateways, or connectors have been restored per appropriate workflow.
- Direct paths and network exceptions have been reviewed so bypasses are not inadvertently reopened.
- Logging, recording, alerting, and session termination capabilities are functional.
- System owner and incident commander accept residual risk within their authority.

If a component lacks sufficient trust, continue using a controlled alternate channel rather than restoring the entire legacy model.

### 13.2. Reopen in Small Increments

Start with one remediated identity, one clean device, a limited target set, and minimal privileges. Enforce JIT for truly needed duration, JEA for appropriate operations, and closely monitor initial reopened sessions.

One successful trial reopening does not justify restoring all identities and all targets. Every expansion requires corresponding justification and monitoring.

If re-compromise indicators emerge, invoke the standing containment plan to re-block relevant scope. Recovery plans should restore systems to a defined safe state, never restoring passwords or keys known to be exposed.

### 13.3. Close Exceptions and Revoke Emergency Privileges

Once normal access is safely restored, close break-glass sessions, revoke temporary rights, handle emergency credentials per lifecycle policy, and remove no-longer-needed temporary rules.

Reconcile each exception with its owner and change record. Do not delete every rule appearing "temporary" without verifying which incident it belongs to and whether it is still required.

## 14. Common Mistakes

**Only changing the password and concluding containment.** New credentials do not automatically terminate all old sessions. Check sessions, tokens, and network paths too.

**Dropping the RDP UI without checking target state.** Disconnect can leave a login session alive. Distinguish from logoff and inspect related tasks.

**Blocking only the source IP in logs.** That address may be NAT or a proxy, and the actor can use another source. Combine identity, device, session, and access scope.

**Trusting all reports from a suspected compromised bastion.** That component may no longer be a sole trusted source. Verify through independent control layers or observers.

**Shutting one gateway while ignoring standby nodes and direct paths.** Access path inventory must cover all paths still accepted by target hosts.

**Blocking the entire management network before checking the response console.** Responders can lock themselves out. Verify response paths against blocking scope unless immediate emergency action is required.

**Rotating shared credentials without identifying dependencies.** Legitimate services may fail while unauthorized sessions remain alive. Coordinate credential handling with containment.

**Treating no new logs as absolute proof.** Check pipeline latency, coverage, and health.

**Restoring the entire old configuration once alerts go quiet.** That can recreate the exact exploited path. Reopening requires gates and controlled scope.

## 15. Lab Simulation Exercise

Construct a tabletop exercise or isolated lab environment with one admin device, one gateway, two simulated target hosts, and one direct admin path bypassing the gateway. Use only lab-dedicated identities and credentials.

Assign the scenario: an identity has a privileged session unacknowledged by the account owner, actively accessing one of the two target hosts. The practice team must plan blocking actions while preserving an identified response channel.

Required deliverables:

1. Access path map, including the path outside the gateway.
2. Isolation scope and rationale for choosing it.
3. Sequence or coordination of privilege, session, credential, and network actions.
4. Verification matrix for old sessions, new sessions, direct path, and response channel.
5. Evidence record scrubbed of secrets and sensitive data.
6. Reopening conditions under JIT/JEA and steps to close emergency privileges.

Add a complicating twist: privileges were revoked yet a session remains active; or the gateway reports session termination while the target host retains a created task. Learners must explain why these two states do not contradict each other and whether follow-up belongs to containment or target-host investigation.

Real intrusion actions are unnecessary to test learning objectives. The focus is proving coordinated controls and scoped, evidence-backed conclusions.

## 16. Self-Check

**Why is locking an account insufficient to block remote access?** Because authenticated sessions, valid tokens, local accounts, or alternate paths may continue operating. Verify each relevant layer.

**When is blocking outside the PAM system necessary?** When paths bypass PAM, privilege revocation has latency, or PAM components themselves are suspected untrusted. Blocking points must sit at layers still trustworthy enough to enforce.

**How do you know a session termination action actually took effect?** Cross-check identifiers and states at intermediaries and target hosts, verify activity over that path, and distinguish ended sessions from detached processes.

**Should full evidence always be collected before blocking?** No. Collect when conditions allow, but never prolong collection while harmful activity continues. Record uncollected data and emergency rationale.

**What evidence is required before reopening?** Evidence that relevant factors within investigation scope were handled, suitable credentials exist, access paths are bounded, observability functions, and residual risk acceptance is documented.

Effective remote access blocking means simultaneously controlling privilege issuance, credential usability, existing sessions, and paths to resources. Every conclusion must specify what was blocked, on which path, at what time, and what limits remain. That provides the basis for responders to continue investigation and restore privileged access under control.
