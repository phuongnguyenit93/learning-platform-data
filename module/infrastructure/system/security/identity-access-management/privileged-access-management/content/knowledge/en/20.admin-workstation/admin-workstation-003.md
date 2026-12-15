# Hardening Admin Workstations

## 1. The admin workstation is part of the privileged path

An admin workstation is a device or work environment used to perform sensitive administrative tasks. Hardening is the process of reducing the likelihood of compromise, limiting impact if an incident occurs, and maintaining those protective conditions throughout the device's lifecycle.

In PAM, the workstation may open the portal, use MFA, activate grants, and control sessions to production machines. If the device is compromised, an actor can interfere with sessions, read displayed data, or perform actions under the signed-in user's identity.

Microsoft emphasizes that the assurance level of a privileged session is limited by the protection level of the initiating device. A well-protected jump server or target resource does not on its own eliminate risk from a compromised source endpoint. [Microsoft — Privileged access devices](https://learn.microsoft.com/en-us/security/privileged-access-workstations/privileged-access-devices)

Therefore, hardening is not just enabling an anti-malware product or marking a machine “compliant”. It must connect the device, identity, administrative tools, network, PAM, and operational evidence.

This lesson belongs to the Admin workstation chapter and focuses on devices serving administrators of sensitive infrastructure. The profiles and workflows below are reference models; actual configurations must fit the organization's operating system, hardware, administrative protocols, and enforcement capabilities.

## 2. Identifying assets to protect and usage boundaries

### 2.1. Not just protecting passwords

| Asset or capability | Why sensitive? |
|---|---|
| PAM/IdP login session | Can lead to activating or using privileges |
| Tokens, tickets, and credentials in memory | Can support subsequent protocol access |
| Authenticators and device private keys | Participate in proving identity |
| Data displayed in sessions | May contain configurations, logs, or sensitive information |
| Administrative tools and scripts | Can make changes across many resources |
| Workstation admin privileges | Can alter the very environment using special privileges |
| Agents and centralized management channels | Can deploy code or alter policies on the device |

MFA protects the authentication step, but does not confirm that every subsequent action reflects the user's true intent. Credentials not exported from an authenticator also do not automatically protect session contents from an already compromised endpoint.

### 2.2. Separating privileged work from high-risk content

A machine used for strong administrative tasks should have a clear usage scope. Routine email, arbitrary web browsing, personal accounts, entertainment tools, or uncontrolled code-testing environments increase the exposure surface.

Microsoft distinguishes general web browsing from using a browser to access a known set of administrative websites; PAW guidance restricts applications and activities outside privileged duties. [Microsoft — Device roles and profiles](https://learn.microsoft.com/en-us/security/privileged-access-workstations/privileged-access-devices)

In this lesson's design, the administrator has a separate standard work environment. Administrative accounts are not used as accounts for checking email or signing in arbitrarily on standard machines.

Merely creating another browser profile does not establish a boundary equivalent to two protected environments. Profiles can still share the operating system and underlying controls.

### 2.3. Virtual environments do not automatically create a clean source

A remote administrative desktop can help centralize management and restrict data, yet one must also examine the device controlling it. If the source host is untrusted, input, display, or session access channels from that host remain risks that must be addressed.

A VM should not be called a PAW merely because a few policies are enabled inside it. One must evaluate the hypervisor/host, management paths, authentication method, clipboard, redirected devices, and console access privileges.

## 3. Building a baseline from a controlled source

### 3.1. Inventory and ownership assignment

Each device needs an asset identifier, accountable person or group, administrative purpose, sensitivity level, and permitted systems to access.

The baseline should specify:

- Supported hardware types and operating systems.
- Installation sources, firmware, drivers, and applications.
- Required boot, encryption, and credential-protection configurations.
- Local privileges, executable software, and permitted network paths.
- Management, incident-detection, and evidence-forwarding agents.
- Conditions for PAM eligibility and handling of configuration drift.
- Device replacement, recovery, and revocation procedures.

Do not use a generic checklist and assume every machine has achieved the same level of protection. Certain controls depend on hardware, versions, or integration methods.

### 3.2. Provisioning before using strong privileges

An illustrative flow:

```mermaid
flowchart LR
    A[Intake and device inventory] --> B[Install from managed source]
    B --> C[Apply baseline, updates, and agents]
    C --> D[Verify actual state]
    D --> E[Register device identity]
    E --> F[Allow appropriate PAM path]
    F --> G[Monitor drift and maintain]
    G --> H[Revoke or reprovision as needed]
```

Enrolling a machine that already shows signs of compromise into the management system does not automatically make it safe. Without a basis for its initial state, it must be handled through an appropriate verification or reprovisioning process.

### 3.3. Desired state differs from effective state

A policy pushed down does not mean it is in effect. It may still be awaiting a reboot, unsupported by hardware, blocked by an agent error, or overridden by another configuration.

One must check the actual outcome and keep an evaluation reference. For instance, a record stating “encryption was requested” is not sufficient to conclude the volume is protected.

## 4. Protecting boot, storage, and physical access

### 4.1. Boot chain and firmware

Depending on the platform, the baseline may require managed firmware, boot verification mechanisms, boot configuration protection, and updates from approved sources.

One must verify real capabilities, appropriate configuration locking, and recovery procedures when replacing hardware or updating firmware. Do not enable a mechanism that renders the machine unbootable and then resolve it by disabling all protections.

Passing a boot check does not automatically prove that all software running afterward is vulnerability-free or un-abused. It is one protective layer in the chain.

### 4.2. Disk encryption and recovery keys

Volume encryption helps protect data if a device is lost, stolen, or improperly handled at disposal. BitLocker is an example on Windows; effectiveness and deployment requirements depend on configuration, hardware, and policy. [Microsoft — BitLocker](https://learn.microsoft.com/en-us/windows/security/operating-system-security/data-protection/bitlocker/)

In PAM design, recovery keys must also be protected:

- Stored in an organization-managed vault with separate access permissions.
- Recorded as to who viewed or used them.
- Retrievable when needed without depending entirely on the failing machine.
- Not stored in an easily accessible copy alongside the device or in ordinary tickets.
- Key lifecycle handled per events and platform capabilities.

Encryption of data on disk does not replace protection of open sessions. Once the system allows a legitimate user to read data, processes, sessions, and access rights in the running state must be controlled.

### 4.3. Screen lock and idle state

Devices must have a mechanism to lock when idle and an appropriate unlock policy. Closing the lid, sleeping, hibernating, or remote disconnecting may have different semantics depending on the platform.

One must define which states are acceptable in environments with device-loss risk, who may unlock, and the impact on PAM sessions. Not every form of “the screen is no longer visible” should be treated as equivalent to logging out or terminating privileges.

## 5. Local identity and credential protection

### 5.1. Operators should not be local admins by default

Device users may need strong privileges on target systems without necessarily needing full permissions to modify the source workstation every day.

Separating the ability to operate tools from the ability to disable agents, edit the trust store, install drivers, or change policies helps reduce privilege-escalation paths on the administrative source. When local maintenance is needed, bounded privileges can be used through a managed process.

Do not share one local admin password across all PAWs. Local backup accounts must be managed, restricted in use, and backed by corresponding evidence.

### 5.2. Reducing strong credentials on the workstation

Prefer a PAM model where a broker uses target credentials when integration supports it and the task does not require the user to see the secret value. Grant secret-reading capability only when needed and explicitly decided.

Do not place administrative passwords into scripts, shortcuts, command histories, or tool configurations. Credentials in environment variables, configuration files, and memory must also be examined per application type; not being visible in the UI does not mean they cannot be used.

Manage credential caches, browser sessions, SSH keys, tickets, and sign-in persistence mechanisms according to actual protocols. Do not apply one measure to all credential types and claim everything is protected.

### 5.3. Credential-isolation mechanisms have specific scopes

On Windows, Credential Guard uses VBS to isolate certain protected secrets, such as NTLM/Kerberos-related credentials within the feature's scope. It does not replace all other controls or protect every application token. [Microsoft — Credential Guard](https://learn.microsoft.com/en-us/windows/security/identity-protection/credential-guard/)

When applying it, verify hardware/software capabilities, actual running state, and application compatibility. Do not look solely at an OS name or a configuration checkbox.

For other operating systems, credential-protection choices must rely on mechanisms supported by that platform. Do not apply Windows feature names verbatim across all devices in the admin team.

### 5.4. Do not expand privileges through forwarding mechanisms

Credential delegation, agent forwarding, clipboards containing secrets, or configuration files copied to target machines can expand where authentication evidence is used.

One must know which mechanisms are enabled, whether the task truly needs them, and what the receiving side can do. Do not enable forwarding merely to save one prompt when it widens the trust scope beyond requirements.

## 6. Reducing executable software surface

### 6.1. Tool catalog sufficient for the job

An admin workstation needs necessary tools and clear provisioning sources: admin browser, PAM client, terminal, cloud tools, or approved task-support software.

Lack of tools can push users toward uncontrolled downloads or back to standard machines. Therefore, hardening must go hand in hand with a fast yet authorized software request and distribution path.

Do not use PAWs for experimental builds, running arbitrary packages, or testing scripts from the Internet. Tools with interpreters, plugins, or extensions must be managed as code-execution capabilities.

### 6.2. Application control must be designed and tested

Application control can restrict which software is allowed to run based on policy. Microsoft provides specific guidance on designing trust, code signing, managing plugins, and deploying audit/enforcement modes on Windows. [Microsoft — Application Control](https://learn.microsoft.com/en-us/windows/security/application-security/application-control/app-control-for-business/)

In the lesson's model, the rollout workflow includes:

1. Identify the set of legitimate tools and workflows.
2. Choose appropriate ways to establish trust, not relying solely on writable directories.
3. Check scripts, modules, interpreters, plugins, and update tools.
4. Observe real tasks in a pilot.
5. Apply enforcement when sufficient data and error-handling paths exist.
6. Monitor exceptions, version changes, and software no longer needed.

Signed software does not automatically mean it cannot be abused or has no vulnerabilities. The baseline still must manage versions, configurations, and capabilities provided by the tool.

A policy that only allows approved tools to run, yet lets those tools load and execute arbitrary code, may fall short of the goal. The entire execution flow must be examined rather than just the initial executable name.

### 6.3. Admin browsers need dedicated configuration

Browsers are often the gateway to IdP, PAM, and cloud consoles. Extensions, profiles, data sync, downloads, and allowed websites must be managed per duty.

Do not sync personal profiles or personal password stores into the privileged environment. Extensions can also access page content or sessions according to their permissions, so they must be restricted and reviewed.

Restricting websites does not replace checking TLS, service names, and phishing-resistant authentication. Conversely, strong MFA does not make every extension safe.

## 7. Network, protocols, and data crossing sessions

### 7.1. Open only necessary paths

Workstations must reach the right services to operate: IdP, PAM, broker, update sources, device management, DNS, time synchronization, and telemetry appropriate to the architecture.

An egress list must not omit required dependencies and thereby force users to disable the firewall. Primary, failover, and recovery paths must be inventoried and tested.

Paths to sensitive resources should follow the chosen model, such as reaching only the PAM/broker portal from user endpoints. If direct administrative paths still exist, one must know who may use them and which policies govern them.

Being on a VPN does not automatically satisfy all device conditions. Network source, identity, and workstation posture must be evaluated separately.

### 7.2. Do not bypass server identity checks

When a tool encounters certificate, host key, or trust-chain errors, do not configure it to skip verification just “to make it work”. Fix the proper trust source, service name, and valid changes.

An internal network path can also contain misconfigured or compromised components. Channel protection and peer verification remain meaningful.

Device management and update channels can deploy code to PAWs, so they also need dedicated identities, permissions, and protection. A broad support account on the management system can become a path affecting many privileged machines.

### 7.3. Clipboard, file transfer, and redirected devices

Side channels can move data or code across session boundaries. Each type must be decided:

| Channel | Questions to determine |
|---|---|
| Clipboard | Text or files allowed; could it contain secrets; which direction is permitted? |
| File transfer | Who may send/receive; where are files inspected and stored? |
| Drive redirection | Can the target machine access data on the PAW? |
| USB or redirected devices | Which tasks require it; does it affect authenticators? |
| Printing or export | How could sensitive data be moved outside? |
| Remote support | Who controls; is the user aware; what does audit cover? |

There is no need to mechanically ban every peripheral: authentication factors or assistive devices may need support. However, required capabilities must be granted intentionally and tested, rather than leaving all channels open by default.

## 8. Patching, telemetry, and anti-drift

### 8.1. Updating is a continuous activity

The baseline must cover the OS, firmware, drivers, browsers, PAM clients, SDKs/admin tools, and extensions. A machine with a current OS but outdated admin tools can still have gaps.

The organization must define remediation timelines by severity and impact, release sources, compatibility testing, pilot rings, and how to confirm updates took effect. No single timeframe fits every vulnerability and every device.

When rolling back, consider whether a version or configuration previously retired due to risk is being reintroduced. “The previous version worked” does not automatically mean it is acceptable for current privileged tasks.

### 8.2. Installed agent does not equal protected

One must know whether incident-detection, configuration-management, and log-forwarding agents are still running, disabled, or too long without check-in. This data must be tied to device identity and observation timestamps.

A “healthy” status does not prove zero compromise. It is one signal in a risk model, subject to detection and freshness limits.

### 8.3. Drift must lead to clear action

Examples of drift:

- A user added to local administrators outside the process.
- Application control no longer enforcing per baseline.
- A new extension with unapproved permissions.
- Telemetry service disabled or no longer fresh enough.
- Device failed to apply mandatory patches within deadline.
- Trust store or proxy settings modified outside authority.

Policy must specify which drift blocks new privileges, which sends the machine into remediation, and which triggers incident response. Do not merely build dashboards and leave machines free to continue using every grant.

## 9. Binding device posture to PAM decisions

### 9.1. Posture must have origin and freshness

A self-sent client payload like `compliant: true` is insufficient to prove a device meets the baseline. PAM must obtain data from a trusted source and link it to the right device, session, or interaction per the architecture.

Questions to answer:

| Question | Significance |
|---|---|
| How is device identity verified? | Avoid relying solely on hostname or self-declared labels |
| Who evaluates posture? | Know the data source and authority |
| Is the data still fresh? | Do not use an old result indefinitely |
| Which baseline is applied? | Distinguish administrative profiles from standard work machines |
| Is there an unknown state? | Do not turn missing data into meeting requirements |
| At which step is it checked? | Login, activation, reconnect, or re-evaluation |
| How does drift affect sessions? | Know how to block new privileges and handle active ones |

Not every organization has the same attestation or continuous evaluation capabilities. Document clearly what is actually measured and enforced, avoiding promising a protection level unsupported by data sources.

### 9.2. Good posture does not replace authorization

In this lesson's model, opening a production session requires simultaneously:

```text
Valid personal identity
AND appropriate authentication strength and freshness
AND device identity and posture meeting policy
AND role/assignment applied to the right scope
AND valid grant for the exact resource and profile
AND required broker/recording ready
```

A baseline-compliant machine does not give a user privileges on every system. An approved grant also does not allow use from a device failing mandatory conditions.

### 9.3. Boundary between initial and in-session checks

If posture is evaluated only at activation, do not describe it as checking every change throughout the session. Reacting when a device is flagged at risk requires an event channel, session mapping, latency bounds, and an enforcement point.

Ending a PAM session does not automatically stop all background tasks or credentials already exposed on the target. Revocation design must account for actual scope.

## 10. Example: PAW for production diagnostics

### 10.1. Objective

An on-call engineer needs to read limited status and operational logs on a payment machine. The task does not require downloading arbitrary tools, receiving target passwords, or opening a full-privilege administrative shell.

The organization provisions a PAW with a dedicated profile and a path to the broker. Email, general web browsing, and software development reside on another device/environment per the managed model.

### 10.2. Illustrative intent profile

```yaml
device_profile_ref: privileged-workstation-v5
usage:
  administrative_tasks_only: true
  personal_profile_sync: denied
local_privilege:
  operator_is_local_admin: false
  maintenance_requires_authorized_temporary_access: true
platform:
  supported_os_and_firmware: required
  approved_boot_protection: required
  disk_encryption_verified: required
  credential_protection_profile: required
software:
  managed_application_catalog: required
  execution_policy: approved_applications
  browser_extensions: approved_set
network:
  management_path_ref: approved-pam-broker-path
  arbitrary_management_bypass: denied
security_signals:
  device_identity: required
  posture_source_ref: approved-device-management
  freshness_policy_ref: privileged-device-freshness-v2
pam:
  grant_required: true
  target_profile_ref: diagnostic-readonly
  target_secret_disclosure: denied
  recording_required: true
```

This is mock data describing targets, not a configuration directly importable into an OS or PAM. Each requirement must map to a real control and be checked against actual state.

### 10.3. Usage flow

1. Device is provisioned from a controlled source and baseline applied.
2. Management service confirms device identity along with posture per policy.
3. Engineer signs in with personal identity and appropriate authentication method.
4. PAM checks posture, role, scope, and grant before opening the session.
5. Broker uses credentials for the right profile without disclosing the password to the endpoint.
6. Target account/JEA restricts diagnostic capabilities.
7. Recording and audit link actor, device, grant, and session.
8. Upon completion, bounded privileges and session state are reconciled.

A tool permitted to run on a PAW is not automatically allowed to operate on any resource. It must still use the right identity and pass authorization.

### 10.4. Scenarios requiring reaction

| Scenario | Desired behavior |
|---|---|
| Engineer uses standard work machine to activate grant | Not treated as meeting PAW profile |
| PAW lacks required posture data | Sensitive privileges not granted via normal branch |
| Agent reports severe drift | Block new privileges and handle affected sessions per policy |
| Need a tool not yet in catalog | Go through authorized distribution/exception flow |
| Recorder fails | Do not automatically fall back to direct path |
| Engineer needs to read password though grant is session-only | Require separate privilege; do not infer from session capability |
| Tool reports TLS error | Fix trust/configuration, do not skip verification arbitrarily |

## 11. Operations, exceptions, and device recovery

### 11.1. Changing baseline in verified rings

Hardening changes can affect tools, drivers, authenticators, or remote access flows. A test environment and pilot representative of real tasks are needed.

Processes should record before/after states, who made changes, tested tasks, and unverified parts. When a control causes an error, pinpoint the specific root cause before creating an exception.

Exceptions may apply only to one application, version, device, or duration. Avoid turning a localized compatibility issue into disabling protections for the entire admin team.

### 11.2. Recovery must not become a standing privilege-escalation path

Prepare for lost authenticators, broken devices, failed updates, or lost management connectivity. Managed spare devices built to baseline and dedicated recovery procedures may be needed.

Do not sign into strong administrative accounts on an arbitrary machine merely because the PAW is failing. If break-glass exists, it must have clear identity, scope, duration, evidence, and post-incident review.

PAW support privileges also need authorization and monitoring. Support personnel can control a workstation holding privileged sessions, so remote support is not benign merely because a ticket exists.

### 11.3. Isolating upon suspected compromise

A response flow may include:

1. Record the device, actor, time, and related sessions.
2. Restrict or isolate under proper authority, weighing operational impact.
3. Prevent the device from receiving new privileges.
4. Handle affected IdP, PAM, broker sessions, and grants.
5. Assess credentials or data potentially exposed.
6. Preserve necessary evidence.
7. Determine how to reprovision or recover from a trusted source.
8. Re-verify before allowing use of special privileges.

Merely killing a process or scanning with no alerts is insufficient to conclude automatically that the machine has returned to a trusted state. Recovery depends on incident type and required assurance level.

If reprovisioning the machine with a new device identity, retain investigative linkage to the old asset while not allowing old credentials or trust to revive automatically. Re-granting compliant status must be based on current results.

### 11.4. Retirement and handover

When a device finishes its duty, revoke device identity, access rights, related credentials, and handle data per procedure. Do not merely delete the device name from the management list.

Handing over to another person requires reviewing accounts, profiles, certificates, caches, and evidence to retain. An unchanged asset name does not mean all prior privilege relationships remain appropriate.

## 12. Evidence and effectiveness evaluation

### 12.1. What needs to be proven

| Evidence group | Question |
|---|---|
| Inventory | Which machine, who is accountable, what privilege tier is it used for? |
| Baseline | Which version, what changed, who had authority? |
| Effective state | Are controls actually active, when were they confirmed? |
| Software | Which tools and extensions are installed/running, from what source? |
| Local privilege | Who can modify the machine, how do temporary privileges start/end? |
| PAM use | Which device is tied to which actor, grant, and session? |
| Drift/incident | Which signals, what decisions, what enforcement outcomes? |
| Recovery | On what basis was the machine reprovisioned or returned to use? |

Secrets do not need to be copied to prove a tool can use credentials. Logs must avoid passwords, session tokens, private keys, recovery keys, and unnecessary data.

Device telemetry may also contain sensitive information about tasks or users. Viewing, export, and retention permissions must be managed commensurately with purpose.

### 12.2. Do not measure only policy-assigned machine count

Useful metrics can include the percentage of devices truly meeting baseline, posture freshness, drift duration, update compliance, overdue exceptions, and time to confirm privilege revocation upon device loss.

An “enrolled” device lacking data for a long time should not be treated as freshly verified. Conversely, hardening quality should not be judged solely by how many tools are blocked while ignoring the ability to complete tasks via the proper path.

### 12.3. Lab practice

Select a lab machine or test environment with no production credentials. Build a baseline for a narrow task: opening a diagnostic session via broker and reading permitted logs.

Define installation sources, local privileges, executable software, required networking, credential protection mechanisms, and posture conditions. Record how each requirement is verified rather than just writing “enabled”.

Then test the scenarios: uncataloged tool; unapproved extension; standard account attempting to alter policy; stale posture; changing proxy settings; certificate error; unavailable recorder; and requesting a session from a device failing the profile.

Finally, simulate a drift or lost-device report using mock data. Describe the block point for new privileges, how running sessions are reconciled, potentially affected credentials, and conditions for returning the device to PAM usage.

The output must demonstrate an administrative environment protected across its lifecycle, not merely a configuration snapshot on installation day. The workstation must support necessary work within a clear scope, while PAM remains responsible for checking identity, privileges, duration, and evidence for each privileged use.
