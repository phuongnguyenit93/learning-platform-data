# Privileged Access Workstation — Workstation for Privileged Access

## 1. What is a PAW?

A **Privileged Access Workstation (PAW)** is a workstation built, managed, and operated at an appropriate level of protection to perform privileged administrative work.

A PAW protects the starting point of administrative operations: where the operator signs in, uses authentication factors, opens the PAM portal, runs administrative tools, and interacts with target systems.

A PAW is not merely a laptop with an extra administrator account. Its value comes from reducing unnecessary activity, protecting administrative identities and sessions, controlling software, managing device state, and restricting access paths.

In Privileged Access Management (PAM), the question commonly asked is:

> Who is authorized to administer which systems, by what means, and for how long?

PAW adds an essential question:

> Is that person operating from an environment with a sufficient level of trust?

For example, an engineer may successfully authenticate with MFA and receive approval to restart a service. However, if the machine being used has already been compromised, malware could attempt to obtain tokens, read session contents, or perform actions through the engineer's session.

A PAW helps reduce that risk. It still must be combined with least privilege, JIT, JEA, a vault, session controls, and target-system monitoring.

This lesson focuses on the purpose, trust boundaries, architecture, lifecycle, and verification of a PAW within a PAM flow.

## 2. Which assets does a PAW protect?

### 2.1. Not just passwords

An administrative machine may come into contact with many sensitive assets:

| Asset | Risk if exposed or abused |
|---|---|
| Checked-out passwords or credentials | Could be used outside the controlled session |
| Private keys and key-usage rights | Could be used to impersonate an identity or open connections |
| Cookies and tokens | Could allow continuing a session without repeating full MFA |
| Open administrative sessions | Someone else could operate with the current privileges |
| Terminal contents or administrative interfaces | Could contain configurations, system information, or sensitive data |
| Tool configuration files and CLI contexts | Could point to critical environments or contain authentication details |
| Scripts, modules, and tools | Could become a vehicle to execute code with elevated privileges |
| Logs, data exports, and temporary files | Could retain secrets after the task ends |

A design that hides passwords from display still needs endpoint protection. Whoever controls the workstation might not need to know the password if they can use an active session.

### 2.2. MFA does not make an endpoint clean

MFA helps prove identity according to the chosen mechanism. It does not automatically detect all malware on the machine.

A phishing-resistant mechanism can prevent using an authentication result for a fraudulent service, but it does not guarantee that every post-login action on a compromised endpoint reflects the user's intent.

Similarly, hardware-backed keys may be harder to extract. However, if the controlling environment is compromised, an attacker may attempt to request key usage or control the session within permitted bounds.

Therefore, both the authentication factor and the environment in which that factor is used must be protected.

### 2.3. System administration privileges differ from workstation administration privileges

An operator needing to administer production does not mean they must have standing local administrator privileges on the PAW.

If a user can arbitrarily disable protections, install software, or modify workstation policies, many PAW controls lose effectiveness.

Tools requiring elevated local privileges should be deployed via a management mechanism or bounded elevation. A clear distinction must be made between:

- Daily-use identity.
- Target-system administrative identity.
- Identity managing the PAW itself.
- Accounts or services operating the device management platform.

## 3. PAW, bastion, and PAM serve different roles

| Component | Primary role | What it does not guarantee on its own |
|---|---|---|
| PAW | Protects the administrator's endpoint environment | Does not automatically grant the right privileges or revoke all target sessions |
| Bastion or jump host | Creates an intermediary point for the administrative path | Does not automatically make the incoming client machine trustworthy |
| PAM portal and control plane | Coordinates requests, approvals, authorization, and lifecycle | Does not automatically remove malware on the user's machine |
| Vault | Manages credentials according to policy | Does not automatically prevent all actions through a hijacked session |
| Gateway or session proxy | Controls the connection path and supported observability | Does not necessarily understand or restrict every protocol operation |
| Target system | Enforces final permissions and actions | Does not automatically know full operator context if it only sees a technical account |

A reference flow:

~~~mermaid
flowchart LR
    A[Administrator and MFA] --> B[Managed PAW]
    B --> C[PAM: device check, request, and approval]
    C --> D[Gateway or bounded administrative task]
    D --> E[Target system]
    F[Device management, updates, and monitoring] --> B
    B --> G[Device and activity evidence]
    C --> G
    D --> G
    E --> G
~~~

The layers support one another. If a user can access a target system directly from an ordinary laptop using long-lived credentials, simply adding a PAW to the portal path does not resolve that access path.

The actual paths leading to administrative privileges must be identified and controlled.

## 4. Trust principles for the administrative environment

### 4.1. Do not use a high-exposure environment to control a more critical environment

A machine used for reading email, opening documents from many sources, browsing arbitrary websites, and installing personal tools has a large exposure surface.

If that same environment holds sensitive administrative sessions, an incident from routine work can impact higher privileges.

A PAW aims to reduce this mixing. Permitted activities should directly serve administrative work and workstation operability.

That does not mean blocking all network connections. A PAW still needs updates, authentication, name resolution, certificate checking, device management, and log forwarding over controlled paths.

### 4.2. Partition by impact level

Not every type of administration carries the same consequences if compromised.

For example, an account capable of modifying the IdP, CA, PAM, or device management platform can affect many other identities and systems. Work supporting a limited application has a different scope.

An organization can partition administration by impact level and trust boundary:

- Identity systems and components that determine trust.
- Infrastructure or platform.
- Applications, services, and data within specific scopes.

This is an illustrative classification, not a mandatory diagram for every organization.

It is necessary to decide which work groups can share a PAW and which require stronger isolation. Do not let credentials of a sensitive zone appear on an environment managed by a zone with a lower level of protection.

### 4.3. The PAW management system is also a privileged asset

A platform capable of pushing software or configurations down to a PAW has the ability to impact administrators.

Therefore, it is necessary to govern:

- Who can modify the baseline or install agents.
- Who can perform remote control.
- Who can modify the trust store or authentication policies.
- Who can read diagnostic data.
- Mechanisms for approving, logging, and revoking those privileges.

Do not tightly protect production accounts only to let an ordinary support account arbitrarily control every PAW.

## 5. Deployment models and their limitations

### 5.1. Dedicated physical device

A physical machine dedicated to administration helps separate this work from the daily environment.

The advantage is an easy-to-understand usage boundary and the ability to reduce unrelated software and data. In return, the organization must manage the device, updates, spares, and a workable user experience.

“Dedicated” does not automatically mean secure. The machine still needs a baseline, identity management, software restrictions, and monitoring.

### 5.2. Remote administrative machine or VDI

A remote administrative environment can centralize tools and reduce data residing on the client. However, the client can still view the screen, receive keyboard input, and interact with the session.

If the client is compromised, there may be risks of capturing content, controlling the session, or altering operations. Accessing VDI from any personal machine should not be assumed by default to achieve the assurance level of a managed PAW.

All of the following must be evaluated:

- The remote administrative environment.
- The incoming endpoint.
- The session protocol and configuration.
- Clipboard, file transfer, and device redirection.
- Identities, tokens, and revocation capability.

### 5.3. Administrative virtual machine on an ordinary laptop

If the host is compromised, it can affect the virtual machine through display, input, memory, storage, or virtualization components depending on the architecture.

Therefore, placing an administrative VM on a host without commensurate protection does not automatically create a trustworthy administrative environment.

Virtual machines can be useful, but one must examine who manages the host and the actual isolation boundary.

### 5.4. Strongly protected host with isolated routine-work environment

Another design places the administrative environment on a tightly managed host, while less-trusted routine work runs inside an isolated environment.

This approach still requires controlling the hypervisor, clipboard, shared drives, devices, and data transfer. No virtualization model eliminates all risks simply through a configuration option.

| Model | Points to verify |
|---|---|
| Physical PAW | Baseline, software, identity, management, and spares |
| Remote PAW | Trust level of both the client and the remote environment |
| Admin VM on ordinary host | Ability of the host to impact the administrative environment |
| Admin host with isolated work zone | Isolation boundary and data flows between zones |

The choice must be based on the threat model and operational requirements, not just hardware cost or convenience.

## 6. Baseline of a PAW

### 6.1. Deployment source and baseline state

A PAW must be deployed from a managed source with controllable configuration and change history.

Mechanisms such as boot protection, storage encryption, and integrity checking can help. However, they serve different purposes:

- Boot protection supports controlling the boot chain according to deployment capabilities.
- Storage encryption protects data if the device or drive is taken under the corresponding conditions.
- Configuration management helps maintain the baseline.
- Endpoint monitoring supports detection and response.

Disk encryption does not prevent malware from reading data through an open session. A “compliant” indicator also does not prove absolutely that the machine has not been affected.

### 6.2. Control groups

| Group | Design objective |
|---|---|
| Operating system and firmware | Maintain managed versions, configurations, and updates |
| Local privileges | Restrict standing administration by the operator |
| Applications | Deploy only necessary tools and control sources |
| Browser | Restrict extensions, sync, and inappropriate features |
| Identity | Separate administrative accounts from routine-work accounts |
| Credentials | Protect keys and limit long-lived secrets on the machine |
| Network | Restrict administrative paths and required connections |
| Monitoring | Observe state, changes, and anomalous signals |
| Data | Manage temporary files, exports, clipboard, and storage |
| Recovery | Ability to rebuild from a trusted source and manage spare media |

The specific list depends on the operating system, tools, and environment. Objectives must be mapped to enforceable capabilities rather than merely naming controls in documentation.

### 6.3. Updates and administrative tools

PAWs need patches and compatible tools. Delaying updates indefinitely to “preserve stability” can increase risk; untested updates can also break administrative paths.

Appropriate testing, deployment, monitoring, and recovery cycles are needed. New tools should pass through a managed distribution source.

Software signatures help verify origin and integrity according to the mechanism used, without automatically proving the software is appropriate or free of dangerous behavior. Source, version, permissions, and intended purpose must all be managed.

## 7. Identities, credentials, and sessions on a PAW

### 7.1. Separate identities by purpose

An administrative identity should be used for defined privileged work. Do not use it to read routine email, register for external services, or sync personal profiles.

Merely creating two accounts within the same environment does not automatically create a strong isolation boundary. One must examine how credentials, sessions, local privileges, and software can interact with one another.

### 7.2. Limit long-lived stored credentials

Prefer access paths that do not require the user to hold long-term secrets when the architecture allows, such as sessions through PAM or short-lived credentials.

Locations prone to retaining secrets must be managed:

- Terminal history.
- Configuration files and environment variables.
- Scripts.
- Tool or agent memory.
- CLI caches.
- Browsers and extensions.
- Snapshots, backups, and diagnostic files.

Do not check only for the presence of a `password.txt` file. Tokens and login contexts can also grant access.

### 7.3. MFA and protected keys

Risk-appropriate MFA helps protect sign-ins and sensitive actions. Phishing-resistant methods and hardware-backed key protection can be used per policy.

Distinguish among:

- Enrolled device.
- Authenticated user.
- User authenticated freshly enough for the action.
- Account with a valid entitlement.
- Approved request.

Do not use a device certificate as the sole proof that a specific individual is authorized to administer.

### 7.4. Sessions have their own lifecycle

A PAW must auto-lock when idle and manage login sessions. However, locking the screen does not automatically terminate PAM sessions or target privileges.

Similarly, logging out of the portal does not necessarily revoke all tokens or administrative sessions. Termination procedures appropriate to each tool and enforcement point are required.

Do not delete data arbitrarily to “clean the machine” if doing so destroys evidence that must be retained. Clearing caches and data must follow policy, scope, and tool capabilities.

## 8. Network, browser, and data transfer

### 8.1. Restrict connections by purpose

A PAW typically needs to reach services such as:

- IdP or authenticator services.
- PAM portal, vault, and gateway.
- Device management systems.
- Update sources and tool repositories.
- DNS, time, and certificate-checking services per the architecture.
- Log collection destinations.
- Permitted administrative endpoints.

Location on an internal network should not be treated as sufficient proof of trust. Connections still require corresponding authentication and authorization.

For remote access, a network path protected per policy is required. A VPN can provide a connectivity layer, but it does not prove on its own that the endpoint is healthy or the user is authorized.

### 8.2. Reduce unrelated web activity

A browser on a PAW may be needed to use administrative portals. That does not mean the same environment should be used for email, social media, or opening arbitrary links.

A separate browser profile helps organize work, but does not automatically create a security boundary equivalent to an isolated environment.

Extensions, sync, password saving, downloads, and website permissions must be managed as needed. Administrative interfaces can also display untrusted content, so browser and application protections remain necessary.

### 8.3. Bringing scripts and tools into the administrative zone

Copying a command snippet from a ticket or unreviewed document can introduce unintended behavior into a privileged session.

There should be a defined path for bringing tools and content into a PAW:

1. Identify source and purpose.
2. Inspect content, version, and dependencies according to risk level.
3. Distribute via a managed repository or mechanism.
4. Record the change and accountable person.
5. Restrict execution permissions.

The clipboard or uncontrolled file shares should not be used as the default distribution channel for all scripts.

### 8.4. Moving data out of the administrative zone

Logs, screenshots, and exports may contain sensitive information. It is necessary to define which data may be moved out, through which channels, and who may receive it.

For remote sessions, clipboard, drive redirection, printing, and file transfer capabilities should be decided based on need. Enabling everything by default can weaken data boundaries; disabling everything without an alternative workflow can push users to find workarounds.

## 9. Using device posture in PAM decisions

### 9.1. Device posture is an input with a trusted source

PAM can check whether a device is managed, its current baseline, monitoring state, or risk signals per the architecture.

Data must be obtained or verified from a trusted source, with freshness metadata and binding to the device.

Do not trust data such as:

~~~text
A self-sent client header: managed-device=true
A user-entered hostname
A screenshot proving an agent is installed
Browser User-Agent
An old report no longer bound to the current session
~~~

Device identity, proof of key possession, and device posture are distinct components. One must know what each component proves.

### 9.2. Missing or stale posture

A “healthy” state from long ago may not reflect the current machine. Policy should specify data age, re-evaluation conditions, and behavior when results are unavailable.

For sensitive privileges, unknown should not automatically be treated as passing. If the device management platform fails, a defined operational or emergency route is needed, rather than allowing any unmanaged machine to access as a fallback.

Active sessions also need their own policy: when new operations must be blocked, re-evaluation required, or sessions revoked. Do not indefinitely extend privileges just because the posture service is unresponsive.

### 9.3. Illustrative policy

The model below expresses design intent only:

~~~yaml
privileged_workstation_access:
  scope: "production-administration"

  device:
    managed_inventory_required: true
    accepted_baseline_required: true
    recent_trusted_posture_required: true
    unknown_posture_grants_new_privilege: false

  user:
    dedicated_administrative_identity: true
    suitable_mfa_required: true
    local_admin_is_not_automatically_required: true

  access:
    use_managed_pam_route: true
    require_scoped_entitlement: true
    current_approval_if_required: true
    enforce_access_window: true

  data:
    unmanaged_credential_storage: false
    controlled_tool_and_file_transfer: true

  operations:
    protect_device_management_plane: true
    monitor_security_relevant_changes: true
    maintain_tested_recovery_workstation: true
~~~

An attribute in configuration does not create a control on its own. One must determine which component verifies, which component enforces, and what evidence proves the outcome.

## 10. Reference workflow

### 10.1. Before access

Operators must know they are using the right PAW, the right administrative zone, and the right identity.

A standard flow may include:

- Confirming device posture through a managed mechanism.
- Signing in with the appropriate administrative identity.
- Performing MFA or step-up authentication per policy.
- Selecting the right resource and environment.
- Creating a request with the minimal action or role.
- Obtaining approval if required and checking the access window.
- Opening a session or task through a controlled path.

Device eligibility does not replace user authorization. A valid PAW does not allow its user to administer every system.

### 10.2. During operation

Perform only work within the granted scope. If broader privileges are needed, use the request-modification process.

Exercise caution with:

- Content copied from external sources.
- Credentials appearing in output.
- Running tools in debug mode that may log secrets.
- Switching to an unintended account or context.
- Opening additional sessions to another environment without noticing.
- Leaving sessions open when stepping away from the machine.

For tasks with packaged actions or JEA, use the granted capability rather than seeking a full-privilege shell merely for convenience.

### 10.3. After completion

Terminate sessions and privileges according to the system's lifecycle. Reconcile requests, leases, or entitlements if required by process.

Data that must be retained goes to the appropriate evidence store. Temporary files or exports no longer needed are handled per data policy, rather than accumulating on the PAW.

If background jobs continue running, they must have their own identity, accountability, and termination mechanism. Do not leave an interactive privileged session open indefinitely to sustain that job.

## 11. Monitoring and evidence

### 11.1. Linking device to actual privileges

A useful evidence chain:

~~~text
Device and baseline version
    → administrative identity
    → authentication evidence
    → request and approval
    → entitlement or lease
    → target session or action
    → outcome and revocation
~~~

Data may include device ID, posture timestamp, principal, request ID, session ID, resource, and outcome.

Do not put tokens, cookies, or private keys into logs for correlation convenience. Session recordings or outputs may contain sensitive data and require appropriate access controls and retention periods.

### 11.2. Changes to observe

Examples of notable events:

- Disabling or losing contact with endpoint protection mechanisms.
- Changes to the baseline or trust store.
- Installing applications or extensions outside the process.
- Adding local administrative privileges.
- Using unauthorized remote-control paths.
- Moving credentials or data outside scope.
- Accessing targets directly instead of through the PAM path.
- Using an administrative identity from an unapproved device.
- Sessions or privileges persisting after a revocation event.

A single indicator is not always enough to conclude compromise. Evidence and context must be combined, yet signals should not be ignored simply because work is urgent.

### 11.3. Operational observability

Beyond security, operational viability must be monitored:

- Percentage of PAWs meeting the baseline.
- Failed updates and tool deployments.
- Number of blocks due to stale posture.
- Ability to sign in and open sessions via the proper path.
- Whether spare devices remain usable.
- Time to rebuild and restore administrative work.

If the standard path frequently fails to work, operators may seek other paths. Root causes must be fixed and suitable backup routes provided.

## 12. When a PAW is lost or suspected compromised

### 12.1. Limit impact using a still-trustworthy environment

When there are signs a machine is compromised, do not continue using that same machine to handle all secrets and privileges for the incident.

Depending on the response process, it may be necessary to:

- Isolate the device or restrict connectivity.
- Collect and preserve evidence.
- Shift coordination to another eligible PAW.
- Block the device from receiving new privileges.
- Assess related sessions, tokens, certificates, and credentials.
- Identify target systems that were accessed.
- Track persistent privileges or changes on targets.

Decisions on evidence collection, isolation, or recovery must coordinate with operational requirements. Do not wipe the entire machine before considering what evidence must be preserved.

### 12.2. Revoke according to actual scope

An affected PAW may involve multiple layers:

| Layer | What needs assessment |
|---|---|
| Device sign-in | Lock or disable the ability to use the device |
| Administrative identity | Account status, authentication factors, and privileges |
| Portal, API, and CLI | Sessions, cookies, tokens, or contexts created |
| PAM | Requests, leases, entitlements, and active sessions |
| Target systems | Sessions, accounts, tasks, or configurations created |
| Credentials | Secrets disclosed or potentially used |
| PAW management platform | Ability to alter policies or distribute software |

Do not treat locking the screen or changing a password as sufficient to address all layers.

If a device is lost while encrypted and powered off, exposure may differ from losing a device with active open sessions. Actual state must be assessed; storage encryption does not replace revoking device identity when required.

### 12.3. Rebuilding and restoring trust

After a compromise, simply running a scan and resuming use may not provide sufficient basis to restore trust.

It may be necessary to rebuild from a managed source, re-issue device identity, handle keys, and verify the baseline before allowing new privileges.

If the deployment source or management platform itself was affected, rebuilding from that same source does not solve the problem. Trust boundaries and incident scope must be re-established.

Returning a PAW to service requires evidence of source, configuration, and appropriate verification steps.

## 13. Spares and break-glass

A PAW is a component of the administrative path, so it too can fail or be unavailable during an incident.

Backup means must be prepared to meet scenarios:

- Managed spare administrative devices or environments.
- Eligible personnel authorized to use them.
- Valid authentication factors.
- Necessary tools and network paths.
- Ability to record evidence when some central systems are down.
- Procedures to close out and return the device to a ready state.

Do not solve this by allowing any personal laptop to use emergency administrative accounts. A lower-assurance path, if genuinely required, must be an exception with clear authority, scope, and expiration.

Devices stored in inventory still need checks for updates, certificates, battery, connectivity media, and sign-in capability. “Having a spare machine” does not mean the recovery path is usable.

Exercises should also test scenarios where primary management or authentication services fail, within authorized scope.

## 14. Scenario: operating production from a PAW

An engineer uses a daily machine to read tickets and discuss incidents. When production operations are needed, the engineer switches to a PAW belonging to the appropriate administrative zone.

Workflow:

1. The PAW is identified and has posture fresh enough per policy.
2. The engineer uses a dedicated administrative identity and appropriate authentication.
3. The request is scoped to two service instances and the restart action.
4. The system owner approves a one-hour window.
5. PAM opens the task or session within the granted scope.
6. The engineer does not receive local admin privileges on the PAW merely because they administer production.
7. A script sent in a ticket is not run directly; if needed, it passes through the tool inspection and distribution path.
8. After the task, sessions and privileges are terminated, evidence is linked, and temporary data is handled.

If the daily machine is affected, the usage boundary helps reduce the likelihood of that incident directly reaching administrative sessions and credentials. However, the boundary only holds when there are no sync, control, or data-sharing paths that break the designed separation.

If the engineer can open the same production privileges from the daily machine via another path, policy enforcement scope must be reviewed.

## 15. Pre-production verification

Testing must cover the device, PAM flow, and recovery capability.

| Scenario | Expected outcome |
|---|---|
| Unmanaged machine requests privileged access | Blocked per policy |
| Client self-asserts managed status | Not trusted as valid evidence |
| Missing or stale posture | Not automatically treated as passing |
| Valid PAW but user lacks entitlement | Privilege is not granted |
| Daily identity uses sensitive administrative path | Handled per identity-separation policy |
| Operator installs tools or extensions outside process | Blocked or detected per control |
| User attempts to disable protections or alter baseline | Lacks arbitrary permission to do so |
| Calling APIs or accessing targets directly from another machine | No bypass path outside accepted scope |
| Transferring scripts, files, or clipboard across zones | Proper data boundaries applied |
| Open session when device is no longer eligible | Handled per published mechanism |
| Locking or signing out of PAW | Not mistaken for revoking all target sessions |
| Device reported lost | Can block, revoke, and track related layers |
| PAW management platform modifies configuration | Has authority, evidence, and monitoring |
| Device rebuild | Has source, baseline, and verification before granting privileges |
| Primary PAW unavailable | Spare means work within the designed scenario |
| Inspecting logs and diagnostic files | Do not contain uncontrolled reusable credentials or tokens |
| Task completion | Privileges, sessions, and data handled per lifecycle |

A PAW establishes a protected starting point for privileged work. For that boundary to be effective, the organization must manage the device, the device-control platform, identities, tools, data paths, and PAM sessions—while also verifying how to recover when the administrative workstation itself encounters an incident.
