# EDR on Admin Workstations

## Lesson objectives

An admin workstation is a workstation used to perform administrative work. When this machine is compromised, an attacker can leverage legitimate administrative identities, sessions, or tools to impact many sensitive systems.

**Endpoint Detection and Response (EDR)** provides endpoint telemetry collection, behavioral detection, and investigation/response support. In Privileged Access Management (PAM), EDR is an important signal source and response enforcement point, but it does not replace MFA, least privilege, JIT/JEA, or target-system permissions.

After this lesson, you will be able to:

- Explain the role of EDR on a dedicated administrative machine.
- Distinguish agent installation from trustworthy protection state for decision making.
- Link device, identity, PAM sessions, and target-side evidence.
- Design session-opening conditions based on EDR signals with defined freshness.
- Coordinate endpoint isolation with revocation of sessions, grants, and credentials.
- Test EDR policies and exceptions without introducing live malware into operational environments.

## 1. Why do administrative machines require dedicated monitoring?

A typical user machine may access documents and office apps. An administrative machine may open vaults, launch production sessions, run deployment tools, and modify IAM. The same endpoint incident can therefore produce vastly different consequences.

In a dedicated administration design, admin workstations are typically restricted from routine daily work, limited to required tools, and operated with task-appropriate identities. EDR adds visibility and response when preventive boundaries fall short.

### End-to-end example

Lan uses the administrative machine `paw-example-17` to open a PAM session to a production service. PAM grants only a narrow operational role for 15 minutes after approval.

If an unauthorized process on Lan's machine controls the browser or uses the open session, actions on the target may still carry a valid identity. Earlier MFA does not prove the endpoint remains safe at this moment.

EDR can detect suspicious signals and provide grounds to:

- Prevent opening new privileged sessions.
- Suspend or revoke active grants per policy.
- Isolate the machine from connections that must be blocked.
- Collect and correlate evidence for investigation.

Specific detection and enforcement capabilities depend on platform, configuration, and signal quality. EDR must not be treated as absolute proof that an endpoint is malware-free.

## 2. How does EDR differ from antivirus, device management, and PAM?

| Component | Primary role | Limitations to understand |
|---|---|---|
| Antivirus or endpoint prevention features | Detects and blocks objects or behaviors per deployed capability | Does not automatically provide full investigation and privilege revocation |
| EDR | Telemetry, behavioral detection, investigation, and endpoint response actions | Does not fully understand all target permissions and business semantics |
| Device management | Deploys configurations, software, updates, and management policies | A compliant device is not guaranteed uncompromised |
| Application control | Restricts which programs or code may execute | Allowed code can still be abused |
| PAM | Controls privileged access, credentials, sessions, and evidence | Does not replace endpoint sensors |
| Target-side IAM | Enforces permissions on systems or applications | May not know the source endpoint is under alert |

One product may bundle multiple functions, yet when designing one must still know which component owns which control.

“Having EDR” is not a reason to grant standing administrative privileges. Conversely, “credentials are in the vault” does not eliminate the need to protect machines using PAM sessions.

## 3. Threat model for admin workstations

Scenarios to consider include:

- Unauthorized programs executing and using the administrator's context.
- Abuse of legitimate administrative tools or high-privilege scripts.
- Abnormal access to authentication data or session artifacts.
- Interference with browsers, terminals, or remote sessions.
- Establishing persistence mechanisms on the endpoint.
- Disabling sensors, altering configuration, or disrupting telemetry.
- Network access outside approved workflows.
- Abuse of EDR administrative accounts to control multiple admin machines.

Not every execution of PowerShell, SSH, remote management tools, or deployment actions is an attack. Those are also legitimate administrator activities.

Therefore, detection must combine context: user, machine, process tree, code origin, target asset, work window, and PAM request. A single process name is rarely enough to conclude.

### What EDR does not guarantee on its own

- Seeing no alerts does not mean no compromise.
- Signed code does not mean every behavior of that code is safe.
- A running agent does not prove prevention policies are properly enabled.
- An isolated endpoint does not prove target-side tokens have been revoked.
- A clean scan does not prove all credentials that ever touched the machine remain safe.

These limitations must be reflected in access decisions and response procedures.

## 4. Baseline before relying on EDR signals

A baseline for administrative machines may include:

- Managed device identity and accountable owner.
- Operating system, software, and patches per organizational standards.
- Disk encryption and appropriate boot controls.
- Daily-use accounts without standing local admin privileges.
- Application control and approved administrative toolset.
- Restrictions on web browsing, email, personal software, and peripherals as needed.
- EDR protection configuration and tamper detection.
- Time synchronization, management connectivity, and log forwarding.
- Reimage, lost-device, and decommission procedures.

These are components of a design, not proof that checking all boxes makes a machine safe.

### Separate endpoint maintenance privileges from endpoint usage privileges

An application administrator does not inherently need permission to disable agents or alter EDR policies on their own machine.

When tool installation or agent diagnostics are needed, use a scoped, time-bound maintenance process. Do not grant permission to add arbitrary exceptions simply because the user performs administrative work.

### Egress serving EDR still needs management

The agent may need to connect to management, update, or evidence-store services. Permit exact endpoints and routes per design, while verifying proxies, TLS, and network boundaries.

An administrative machine does not need broad Internet access merely for the agent to function. Conversely, blindly blocking all egress without designing management channels can drop telemetry and leave protection state unknown.

## 5. “Agent installed” differs from “EDR healthy”

A PAM decision should use clearly defined states, not merely a boolean indicating software installation.

| Attribute | Operational question |
|---|---|
| Onboarded | Is the device within the proper management scope? |
| Agent active | Is the sensor running according to trustworthy data? |
| Right policy | Did the device receive the configuration designated for admin workstations? |
| Protection effective | Are required modes actually being enforced? |
| Telemetry fresh | When was the most recent trustworthy observation? |
| Tamper status | Are there signs the agent or configuration was modified? |
| Open detections | Are there unresolved alerts affecting privileges? |
| Response state | Is the machine isolated, under investigation, or cleared to resume? |

The source providing each attribute must be identified. A value self-reported by the endpoint can be useful, yet it is not unforgeable evidence if the endpoint is compromised.

Combining multiple sources can increase confidence, yet conflicts and freshness must still be handled. Do not assume one positive signal cancels out a severe detection from another source.

### Do not equate “no alerts” with “healthy”

There may be no alerts because the agent is offline, telemetry has not arrived, or rules did not observe the behavior. The system must separate states:

```text
ACCEPTABLE
AT_RISK
COMPROMISED_OR_HIGH_CONCERN
UNKNOWN_OR_STALE
ISOLATED
RECOVERY_PENDING
```

State names depend on implementation. What matters is that `UNKNOWN_OR_STALE` does not automatically fall into `ACCEPTABLE`.

## 6. Binding signals to the right device and session

A PAM request must be linked to the device actually initiating or operating the session. Do not use a browser-sent hostname as the sole basis.

Relevant data may include:

- Device identifier from the management system.
- Device identity or certificate per deployment mechanism.
- Device ID in EDR and managed mapping.
- Authenticated user identity.
- Related PAM session and request/approval.
- Signal timestamp and source.

An IP address is not a stable device identifier. Multiple machines can share NAT or proxies; the same machine can change networks.

### Reimaging, cloning, and virtual devices

A reimaged machine or a cloned image can cause duplicate or altered identifiers if onboarding is not designed properly. ID issuance and decommission of old records must be verified.

With VDI or remote desktop environments, one must distinguish the user's physical machine, the virtual desktop, and the host running administrative tools. A “compliant device” at one layer does not automatically prove every other layer shares that status.

### Server-to-server, not self-assertion

PAM should retrieve posture results via an authenticated integration with the management source. If the client sends a device reference, the server must still verify the current session is genuinely bound to that device.

Protect connector API privileges: read only necessary data, manage secrets, restrict scope, and audit. Do not grant remote-response permissions to a connector that only needs to read posture.

## 7. Using EDR signals for access decisions

An illustrative policy can distinguish:

| State | New privileged session | Active session |
|---|---|---|
| Meets conditions, fresh data | Proceed with other PAM checks | Monitor and re-evaluate per design |
| Data too stale or unknown | Do not grant for assets requiring verified posture | Apply published timeouts and signal-loss rules |
| Alert needing review | Hold or deny per risk level | May restrict, require review, or revoke with basis |
| High risk confirmed | Prevent new access per procedure | Trigger appropriate response and revocation |
| Isolated | Not treated as ready for administration | Allow only authorized response channels |

There is no single alert threshold across all systems. Organizations must define mappings from detections, confidence, and context to actions.

### Freshness must have clear semantics

Suppose an exercise requires an observation from the management source no older than three minutes before session open. Distinguish:

- When the endpoint generated the data.
- When the EDR service received the data.
- When the PAM connector queried.
- When PAM made the decision.

An API query just executed might return an endpoint status from hours earlier. Do not use the HTTP response receipt timestamp as proof the agent just reported.

Three minutes is merely an example. Suitable bounds depend on risk and platform capabilities; actual latency must be tested.

### Session start and in-session are two distinct capabilities

Checking EDR when opening a session does not automatically detect and react to changes 10 minutes later.

Revoking mid-session requires an event channel or periodic check mechanism, mapping to grants/sessions, and an enforcement point able to stop continued access. Publish reaction latency rather than calling every session-start check “continuous”.

### EDR is a condition, not a license

A machine meeting posture still must pass eligibility, MFA, approval, scope, and duration. A positive EDR signal does not automatically grant privileges the user was not permitted to request.

Conversely, successful MFA must not be used to bypass a mandatory endpoint condition. The two controls answer different questions.

## 8. Which telemetry is useful for administrative operations?

Depending on deployment capabilities, the following data can support investigation:

- Process chains and parent–child relationships.
- Paths, origins, and signatures of programs or scripts.
- Related network connections.
- Changes to boot mechanisms or protection configurations.
- Unusual access events targeting authentication data.
- Impacts to agents and telemetry channels.
- Sign-in events and user context.
- Response actions and their outcomes.

Correlating with PAM helps distinguish a deployment tool opened during a change window from similar behavior lacking a matching request or asset.

EDR should not be expected to know full business semantics of every command. Application and target-system audits remain necessary to confirm which objects changed and actual outcomes.

### Data may contain secrets

Command lines, environments, script outputs, or memory captures may contain tokens, passwords, and user data. Broader collection does not automatically create better evidence.

It is necessary to:

- Limit putting secrets into command lines at the tool and process level.
- Filter or minimize data per capability.
- Restrict access permissions to evidence.
- Encrypt and manage retention periods.
- Control exports and sensitive investigative actions.

Do not log vault credentials into EDR events or tickets merely for support convenience.

## 9. Tuning for legitimate administrative tools

Admin workstations may use PowerShell, SSH clients, cloud management tools, deployment scripts, or database clients. Some of their behaviors can resemble attack techniques.

Well-founded tuning identifies expected behavior and reduces noise with narrow scope. Do not create broad exceptions such as:

- Disabling monitoring for all child processes of a PAM tool.
- Excluding entire script directories writable by users.
- Trusting any executable bearing a certain filename.
- Disabling sensors across all admin machines because one tool hit an error.

### What must an exception contain?

| Attribute | Content to define |
|---|---|
| Justification | Which legitimate tool and task are affected? |
| Scope | Which machines, programs, versions, or conditions? |
| Impact | Which protection or telemetry capabilities are reduced? |
| Expiration | When is it reviewed or auto-expired? |
| Authority | Who confirms the need and who accepts the risk? |
| Compensating measures | Which application control, file permissions, or task limits remain? |
| Verification | Was it tested that out-of-scope behavior is still detected? |

A signed file can be a better identifier than a filename, yet a signature does not make every behavior legitimate. Exceptions must still consider the possibility of trusted code or tools being abused.

### Testing policy modes

When the platform supports it, a change can be evaluated in observe mode before blocking, on a representative test group. One must know what that mode still enforces and what it no longer enforces.

Do not leave all admin machines in observe-only mode indefinitely out of fear of operational impact. A plan, criteria, and accountability to move the policy to its desired state are needed.

## 10. The EDR control plane is also a privileged asset

The EDR console may allow changing policies, adding exceptions, isolating machines, retrieving files, or running response commands depending on the platform. Therefore, EDR admin privileges can impact many admin machines simultaneously.

PAM must be applied to these very privileges:

- Personal identity and appropriate authentication.
- Role separation across alert reading, investigation, remote response, and policy management.
- Time-bound privileges where deployment capabilities fit.
- Approvals for high-impact actions per procedure.
- Auditing of configuration changes and response actions.
- Control of service accounts and APIs.
- Separating endpoint administration from permissions to alter or delete traces about oneself.

### Update and management channels carry supply-chain risk

Agents, policies, and update packages must be distributed through verified mechanisms. Test changes capable of broad impact before expanding rollout.

Evaluate systems authorized to manage EDR as well. If a lower-trust control plane can push commands to sensitive admin machines, it creates an indirect privileged path that must be addressed.

## 11. Coordinating response: isolating the machine and revoking privileges

A high-risk detection on an admin workstation may require action across multiple layers.

```mermaid
flowchart TD
    D[Detection on admin machine] --> V[Verify severity and device linkage]
    V --> E[Endpoint response per runbook]
    V --> P[Prevent new PAM privileges]
    V --> S[Assess active sessions and grants]
    E --> I[Isolate per capability and scope]
    S --> R[Revoke related sessions, grants, and tokens]
    I --> A[Collect and protect evidence]
    R --> C[Reconcile target-side state]
    A --> H[Remediate and verify]
    C --> H
    H --> B[Approve return to service]
```

These branches may run in parallel per procedure. A necessary containment measure should not be delayed solely to gather every piece of evidence.

### Isolation is not the exact same action in every product

One must know which connections isolation blocks, which management channels remain open, and whether it affects session revocation or remote support.

Test in a lab before automating. If the response channel is lost immediately after isolation, the response team needs a prepared plan.

Do not automatically release a machine simply because a user asks to resume work. Returning to service requires authority and verification criteria.

### Remote sessions can survive after a machine is isolated

A connection may be severed while tokens, grants, or target-side jobs persist. The system must close sessions, remove privileges, or invalidate tokens where appropriate, not merely disconnect the source machine from the network.

If a task was already launched, disconnecting does not automatically roll back the task. Target-side business state must be checked before retrying or remediating.

### Identifying credentials needing handling

Assess credentials or sessions that may have been accessible: browser tokens, checked-out credentials, usable keys, target accounts, and derived privileges.

Do not conclude a hardware-backed private key was definitely exported simply because the machine was infected; yet also do not assume that key eliminates session risk or key usage on a compromised machine.

Rotation and revocation scope must rest on evidence and acceptable uncertainty during response. Document unverified parts and accountable owners.

## 12. Illustrative runbook for an alert

Suppose `paw-example-17` triggers a detection rated high-risk while Lan has a production session.

1. SOC verifies device ID, user, severity, and signal source.
2. PAM blocks new sessions or checkouts from the device per policy.
3. Response team handles isolation within runbook scope.
4. PAM identifies grants and sessions linked to the device, identity, and time window.
5. Broker and target systems execute authorized revocation.
6. Collect permitted evidence and protect sensitive data.
7. Reconcile sessions, tokens, and privileges on targets; track revocation failures.
8. Remediate or rebuild the machine from a trusted source if required by investigation.
9. Verify configuration, device identity, EDR, and privilege status.
10. Re-enable administrative capability only after appropriate approval.

This is an illustrative flow, not an automatic command for every alert. Response actions must have conditions and authority defined by the organization.

### Assigning accountability

SOC may triage alerts, the endpoint team manages the device, the PAM team revokes sessions, and system owners verify on targets. An alert should not fall between teams because each side assumes the other removed the privileges.

Use a shared incident reference to link evidence. Completion status must reflect steps that actually succeeded, not merely that a ticket was closed.

## 13. Recovering the machine and returning it to service

Completing a scan or seeing no remaining alerts does not automatically prove a machine is eligible to return to administration.

Criteria may include:

- Root cause and impact scope addressed per investigation.
- Machine remediated or rebuilt from a trusted source.
- Correct agent and policy, fresh telemetry, and non-duplicate identity.
- Related credentials, tokens, and grants handled.
- Temporary support privileges removed.
- Investigative or maintenance exceptions expired when no longer needed.
- Confirmation from assigned accountable parties.

A new device ID does not make incident history vanish. Retain linkage between the asset and before/after builds as appropriate for audit.

When decommissioning, handle management records, device credentials, data on disk, and authorization entries. Do not merely delete one row in the EDR console.

## 14. Audit and operational metrics

Useful evidence includes:

- Device identifier and accountable owner.
- EDR policy version and status with observation timestamp.
- Source and rationale for PAM posture decisions.
- Related sessions, requests, approvals, and grants.
- Detection and incident reference.
- Response actions, executor, and outcomes.
- Revocation at PAM and targets, plus incomplete items.
- Exceptions, durations, and approval history.
- Conditions for returning the machine to service.

```json
{
  "event_type": "pam.device_access_blocked",
  "device_reference": "device-example-17",
  "actor_reference": "principal-example-lan",
  "posture_observation_reference": "posture-example-221",
  "reason_code": "ENDPOINT_HIGH_CONCERN",
  "policy_version": "paw-access-example-v4",
  "incident_reference": "incident-example-63",
  "affected_session_reference": "session-example-901",
  "response_state": "revocation_requested"
}
```

This is an illustrative schema. `revocation_requested` is not yet `revocation_completed`; subsequent events and outcome reconciliation are needed.

### Metrics to track

- Percentage of admin machines properly onboarded and receiving the right policy.
- Percentage of stale or unknown telemetry.
- Time from detection to blocking new access.
- Time from revocation decision to target-side confirmation.
- Count of unrevoked sessions/grants.
- Expired exceptions not yet removed.
- Repeat alerts due to unsuitable configuration or tuning.
- Incident handling time and return-to-service verification time.

Do not optimize solely for alert count or “green” machines. Few alerts could result from lost telemetry or overly broad policy exceptions.

## 15. Verifiable practice exercise

Use lab machines, test accounts, and simulated services. Do not deploy real malware or real credential-theft techniques to test the lesson.

### Preparation

Set up a test admin machine, managed agent, lab PAM, and a staging asset. Establish a short-lived JIT session, broker auditing, and a simulated target.

Define posture policy, unknown handling, high-risk events, and isolation permissions. Prepare safe simulations or platform-sanctioned tests.

A simple antivirus test verifies only that corresponding part; it does not prove the entire EDR, telemetry, response, and PAM integration works.

### Test cases

| Case | Action | Expected result |
|---|---|---|
| Valid state | Machine matches policy, fresh data | Can proceed to other PAM checks |
| Agent not onboarded | Device outside management scope | Not automatically treated as meeting conditions |
| Stale telemetry | Simulate expired observation | PAM handles unknown/stale per policy |
| Spoofed device ID | Client sends another machine's ID | Does not accept posture via self-assertion |
| Wrong policy | Machine receives non-admin policy | Detected rather than checking only agent running |
| Legitimate tool | Run approved task in lab | Telemetry present and tuning avoids overly broad exceptions |
| Out-of-exception scope | Use safe test behavior outside exception | Related controls remain effective |
| Detection during active session | Simulate event meeting response conditions | Blocks new access and handles session per runbook |
| Isolation | Isolate lab machine under assigned authority | Blocked channels and management channels match design |
| Target-side token | Check after source is isolated | Disconnect not treated as revocation; verified separately |
| Revocation failure | Simulate unresponsive target API | Pending status, alerts, and reconciliation present |
| EDR console | Read-only account attempts response action | No permissions beyond granted role |
| Reimage | Re-onboard lab machine per procedure | Does not mix identifiers or lose incident linkage |
| Recovery | Return machine after verification | Has basis, authority, and audit |
| Logs and exports | View evidence across roles | No leaks of secrets or out-of-scope data |

For each case, record observation time, PAM decision, endpoint action, and target state. Measure latency from event to actual revocation rather than merely alert appearance time.

## 16. Self-check questions

1. Why is a running agent insufficient to accept a machine for production administration?
2. Why are IP addresses or browser-sent hostnames insufficient to map posture?
3. Once a machine is isolated, what privileges or sessions might still persist?
4. Why is an exception for all child processes of a PAM tool overly broad?
5. What must be verified before returning an incident-affected machine to service?

### Reference answers

1. One must still verify policy, protection, telemetry freshness, detections, and response state.
2. IPs can be shared or change; client data can be spoofed. Verified device and session mapping is required.
3. JIT grants, tokens, target sessions, and already-started jobs have separate lifecycles.
4. It can mask unintended activity via a legitimate tool; exceptions must be scoped and remaining behavior tested.
5. Root cause addressed, trusted configuration, telemetry, related credentials/privileges handled, and return-to-service approval.

EDR on admin workstations delivers value to PAM when endpoint signals are bound to the right identity and session, access conditions are enforceable, and response reaches actual privilege revocation. Installing an agent is the starting point; operational evidence, exception control, and coordination across endpoint, PAM, and target systems determine effectiveness.
