# Developer workstation

A developer workstation is the computer and working environment engineers use to write code, review changes, run builds/tests, and access source control, package registries, cloud consoles, CI/CD, and internal systems. Workstations may be organization-managed laptops, office desktops, development virtual machines, remote development environments, or policy-permitted personal devices.

Within the Development and CI/CD attack surface, the developer workstation is an asset holding substantial access to the software supply chain. Machines commonly store source code, tokens, SSH keys, certificates, login sessions, package caches, test data, and connection configurations. If a workstation is compromised by malware, infostealers, malicious extensions, or unauthorized users, attackers can steal credentials, alter source before commits, tamper with build outputs, access repositories, or use active sessions to enter cloud and CI environments. Therefore, workstations must be governed as privileged entry points into development systems.

Securing workstations is not merely installing antivirus. It requires inventorying devices and software, enforcing OS baselines, controlling admin rights, protecting identities and secrets, restricting network paths, managing IDEs/extensions and package tools, isolating build environments, protecting local data, monitoring activity, and revoking access when devices are lost or personnel leave.

## 1. Role of the workstation in the software supply chain

Workstations participate in numerous steps before code runs in production:

1. Developers authenticate with identity systems and open repositories.
2. IDEs or editors read source code, project configurations, and extensions.
3. Package managers download dependencies from registries or mirrors.
4. Developers run scripts, tests, containers, or local services.
5. Changes are committed, signed, and pushed to source control.
6. Pull requests are reviewed and CI executes builds/tests.
7. Artifacts are released and deployed through pipelines.

Workstations can hold permissions to read private source, create branches, approve changes, access development secrets, or log into clouds. Some engineers also hold production privileges for incident response. If a machine is compromised, attackers can exercise these legitimate privileges without directly exploiting CI servers.

Model both data flows and control flows. Source code, packages, secrets, and test data enter the machine; commits, artifacts, API requests, and configuration edits leave it. User identities link workstations to downstream systems, so trust boundaries do not end at the device.

## 2. Threat model and attack paths

Scenarios to assess:

- Infostealers extracting cookies, refresh tokens, SSH keys, or stored credentials.
- Malicious IDE extensions reading source, tokens, or open files.
- Malicious packages running install scripts inside terminals or IDE tasks.
- Malware modifying source code or build outputs prior to commit.
- Attackers reusing active cloud sessions to access out-of-scope resources.
- Lost or stolen laptops with unencrypted disks.
- Developers accidentally committing `.env` files, private keys, or customer data.
- Local services binding to all network interfaces and exposing data or debuggers.
- Docker sockets or VM admin rights allowing containers to escape expected boundaries.
- Remote access or SSH agent forwarding exposing credentials.
- Unpatched devices serving as entry points for lateral network movement.
- Personal backups or cloud sync copying source and secrets to unapproved storage.

For each scenario, document assets, entry points, principals, permissions, data, trust boundaries, impacts, and detection signals. Assess situations where a workstation is compromised while the account remains valid, since attackers can act under the developer's identity.

## 3. Device and software inventory

Organizations cannot enforce baselines or assess risk without knowing which workstations are active and what access they hold.

Inventories should record:

| Attribute | Content |
|---|---|
| Device ID | Management identifier, serial, or asset tag |
| Owner | User and accountable team |
| Device type | Laptop, desktop, VM, or remote development host |
| OS/version | Operating system, edition, and build |
| Management | MDM/UEM, endpoint management, or unmanaged status |
| Security posture | Disk encryption, Secure Boot, EDR, firewall, and patch status |
| Identity | Organizational account and authentication methods |
| Privileges | Local admin, sudo, privileged groups |
| Development tools | IDEs, SDKs, compilers, package managers, container runtimes |
| Access | Permitted repositories, registries, cloud, CI/CD, and environments |
| Data | Source, caches, test data, and classification |
| Network | VPN, proxies, Wi-Fi, and remote access |
| Lifecycle | Issue date, review date, warranty, and return/wipe date |

Software inventories must track IDEs, extensions, browsers, shells, Git clients, package managers, SDKs, container runtimes, VPNs, remote access tools, and file sync software. Portable software or tools installed inside user profiles can create new endpoints invisible to centralized management tools.

## 4. Workstation classification and trust levels

Not all workstations need identical permissions or baselines. Classify by data and access scope:

- **Standard development:** accesses repositories and development environments.
- **Privileged development:** holds administrative access to repositories, registries, or cloud accounts.
- **Production operations:** used to operate or troubleshoot production.
- **Build/release workstation:** builds or signs release artifacts.
- **Remote development host:** workspace running on VMs or cloud workspaces.
- **BYOD/contractor device:** personal or third-party devices governed by dedicated policies.

High-privilege accounts and devices require stricter controls, potentially separate workstations or privileged access workstations for sensitive operations. Avoid running production admin sessions on machines used for testing untrusted packages, casual web browsing, and executing unverified code whenever separation is feasible.

Explicitly define which devices may access production, sign releases, or administer identities. Conditional access policies should check device posture alongside identity, not merely successful sign-in.

## 5. OS baselines and patch management

The operating system and drivers underpin all developer tooling. Unpatched devices can be exploited via browsers, system services, libraries, kernels, or drivers.

Baselines should mandate:

- Using vendor-supported OS versions.
- Enabling automatic security updates or clear rollout SLAs.
- Prioritizing actively exploited and high-severity vulnerabilities.
- Removing unnecessary software, services, and features.
- Disabling legacy or insecure protocols where compatible.
- Restricting app installation to approved sources.
- Standardizing firewall and endpoint protection configurations.
- Protecting browsers, PDF readers, archive utilities, and remote access tools.
- Monitoring firmware, BIOS/UEFI, and driver versions.
- Verifying compliance after updates or baseline changes.

Avoid forcing major OS upgrades across all devices simultaneously without checking developer tool compatibility. Rollout rings can be used, paired with deadlines and compensating controls for unpatched machines.

## 6. User accounts and local administrator privileges

Developers need to install and debug certain tools, yet permanent local administrator accounts amplify malware or malicious script impact.

Principles:

- Use standard non-admin work accounts for daily tasks.
- Separate admin accounts or elevation mechanisms for privileged operations.
- Grant temporary or just-in-time admin rights where appropriate.
- Require re-authentication for installing drivers, changing security settings, or accessing credential stores.
- Review local Administrators, `sudoers`, and privileged groups.
- Never share local admin passwords across machines.
- Use dedicated per-device local admin password management where needed.
- Limit services running under high-privilege accounts.
- Revoke privileges upon role or device changes.
- Audit elevation and administrative actions.

Rights to create containers or access the Docker daemon can also equate to very high host privileges. Do not assume omitting a user from local Administrators suffices if they control privileged runtimes or VMs.

## 7. Identity, SSO, and multi-factor authentication

Workstations are where developers use multiple identities: OS accounts, SSO, source control, registries, cloud, CI, and partner services. Manage them consistently and avoid storing long-lived credentials.

Controls:

- Use dedicated organizational identities for work.
- Enable MFA, preferring phishing-resistant authentication like passkeys or security keys for high privileges.
- Use SSO and conditional access whenever possible.
- Bound session lifetimes and refresh tokens by risk.
- Require device compliance for accessing sensitive repositories, clouds, and CI.
- Separate personal and work accounts across browsers and developer tools.
- Revoke sessions and refresh tokens when devices are lost or suspected compromised.
- Never share accounts or use personal API keys as automation credentials.
- Review group and project permissions periodically.
- Maintain separately controlled break-glass accounts.

MFA reduces account takeover risk, yet does not stop infostealers from extracting active session cookies or tokens. Protect browser profiles, endpoints, and sessions; for privileged actions, require re-authentication and approvals.

## 8. Secure Boot, TPM, and disk encryption

Workstations can store source code, credentials, local databases, and customer data. If a device is lost, unencrypted disks can leak data even when the account is locked.

Requirements:

- Enable Secure Boot to verify boot components as supported by the platform.
- Use TPM or equivalent hardware protection.
- Enable full-disk encryption such as BitLocker, FileVault, or LUKS.
- Escrow recovery keys in a protected management system, never in the same laptop bag or on the disk itself.
- Restrict access to recovery keys.
- Verify encryption status and key escrow in device management.
- Configure screen locks and require authentication on resume.
- Securely wipe data when returning or reprovisioning devices.
- Test recovery procedures without losing user data.

Disk encryption protects data when devices are powered off or locked as designed, yet does not prevent malware from reading data while the user is signed in. Pair encryption with endpoint protection, access controls, and session management.

## 9. Endpoint protection and application control

EDR/endpoint protection detects malware behavior, credential theft, persistence, process injection, and anomalous activity. Configurations must be centrally managed and tamper-protected from arbitrary disabling by developers.

Requirements:

- Install organization-approved EDR agents and verify telemetry heartbeats.
- Enable real-time protection and tamper protection where supported.
- Monitor malware, suspicious processes, persistence, and credential access.
- Apply application control or allowlisting on privileged device groups where appropriate.
- Restrict macros, unsigned scripts, and binaries from untrusted locations.
- Protect agents from removal or disabling by standard accounts.
- Govern exceptions with owners, justifications, and expiration dates.
- Verify EDR coverage across WSL, VMs, and container hosts per product capabilities.
- Integrate alerts with incident response workflows.
- Never exclude entire source or build directories, as they can harbor malware.

Some developer tools generate high volumes of files, processes, and binaries, warranting narrow exceptions. Exceptions must target well-understood paths, signers, or behaviors; avoid disabling protection workspace-wide.

## 10. Host firewalls and network exposure

Workstations connect to office networks, VPNs, home Wi-Fi, clouds, and Internet services. Local development servers, debuggers, databases, or container ports can accidentally listen on all interfaces.

Requirements:

- Enable host firewalls with default-deny inbound rules where appropriate.
- Permit only needed services and restrict source networks.
- Bind local-only services to loopback when remote machine access is unnecessary.
- Inspect listening ports after installing SDKs, containers, or debug tools.
- Disable file sharing and remote desktop when unused.
- Restrict discovery and inbound connections on public networks.
- Separate work Wi-Fi from untrusted networks if policy mandates.
- Use VPN or zero-trust access per organizational config.
- Restrict egress to sensitive endpoints by device group.
- Never disable firewalls to bypass persistent connection issues.

For example, a local dev server should bind to `127.0.0.1` instead of `0.0.0.0`. Binding all interfaces can expose services to LANs or VPNs depending on firewalls and routing.

## 11. VPNs, proxies, and remote access

Remote access opens additional pathways to internal networks and resources. VPN clients, SSH, RDP, remote desktops, browser-based workspaces, and bastions must be inventoried as attack surface components.

Principles:

- Use managed clients and gateways.
- Enforce strong authentication and bind sessions to device posture.
- Restrict routes and subnets per need.
- Never allow workstations to reach the entire production network by default.
- Use bastions or access proxies for administrative systems.
- Disable remote access services when unneeded.
- Protect SSH keys and enforce host key verification.
- Never enable broad SSH agent forwarding, as remote hosts can exercise the agent during the session.
- Never store remote access passwords in scripts or unprotected config files.
- Audit privileged sessions and access timestamps.

If using remote development, determine whether source code, extensions, terminal processes, and credentials actually execute locally or on remote hosts. Remote workspaces still need their own baselines, patches, identities, and network policies.

## 12. Source control and repository credentials

Workstations create commits and interact with source control. Exposed credentials or misconfigured Git settings can let attackers push code, read private repositories, or spoof authors.

Requirements:

- Use managed SSH keys or credential helpers, preferring short-lived tokens where supported.
- Protect private keys with passphrases and OS credential stores.
- Never share keys across multiple people or devices.
- Enable MFA and branch protections in source control.
- Verify server host keys or TLS certificates.
- Review remote URLs prior to pushing.
- Sign commits/tags if required by policy and manage signing keys securely.
- Never store tokens in remote URLs, shell history, or plaintext configs.
- Separate read-only and write credentials where appropriate.
- Revoke keys/tokens when devices are lost or personnel leave.

Example Git remote configurations should use verified official hostnames. Never suppress host key warnings globally; verify fingerprints via trusted channels.

## 13. IDEs, editors, and extensions

IDEs and editors typically hold permissions to read entire workspaces, invoke shells, access networks, run tasks, and interact with Git. Extensions can execute code with the user's or IDE process's privileges.

Requirements:

- Install extensions only from approved marketplaces or sources.
- Verify publishers, package names, permissions, and update histories.
- Restrict extensions by allowlist for sensitive project groups.
- Uninstall unused extensions and inspect extension dependencies.
- Review auto-update policies and version pinning where needed.
- Restrict extensions accessing tokens, terminals, or workspaces if unnecessary.
- Never open untrusted workspaces in trust modes permitting automatic task execution.
- Review `.vscode/tasks.json`, launch configs, devcontainers, and editor settings prior to running.
- Disable or limit telemetry per data policies.
- Never store credentials in workspace settings or launch arguments.

Workspace trust can prevent tasks or extensions from running automatically when opening unfamiliar repositories. However, it does not replace reviewing source and extensions. Project config files can still contain commands executed when a developer clicks Run or opens a task.

## 14. Browser profiles and login sessions

Workstation browsers frequently hold active sessions for source control, cloud consoles, ticketing, documentation, package registries, and admin systems. Stolen cookies or refresh tokens let attackers hijack logged-in sessions.

Requirements:

- Separate work and personal browser profiles.
- Restrict browser extensions and site-data permissions.
- Use an approved password manager.
- Never store work credentials in personal profiles.
- Enable screen locks and protect profiles per OS.
- Clear sessions on shared devices.
- Use phishing-resistant MFA for privileged systems.
- Avoid opening untrusted links or files in high-privilege browser profiles.
- Inspect extension permissions and sync policies.
- Revoke sessions upon detecting device compromise.

Do not let unnecessary browser extensions read data across all websites. Extensions holding read/modify page permissions can access data after users authenticate, even without knowing passwords.

## 15. Package managers, SDKs, and local dependencies

Developers frequently install packages and toolchains directly on workstations. Dependencies can execute install scripts or fetch binaries, so registry configurations and package sources must be standardized.

Requirements:

- Use official registries or approved mirrors.
- Protect internal package namespaces and mappings.
- Commit lockfiles and use locked modes where appropriate.
- Inspect package names, maintainers, and origins before adding critical dependencies.
- Keep package managers, SDKs, and compilers updated.
- Restrict global packages or unowned tools.
- Run install scripts in least-privilege environments.
- Never provision production secrets during dependency installation.
- Verify checksums, signatures, or provenance per ecosystem capabilities.
- Purge caches or quarantine packages when compromise is discovered.

Workstation configurations should match CI to prevent local builds from pulling packages from different sources. Even so, never copy production publish tokens into global configs merely for local convenience.

## 16. Secret management and local credential data

Workstations can hold API tokens, cloud credentials, SSH keys, certificates, signing keys, database passwords, and `.env` files. Local secrets often leak via backups, sync, screenshots, terminal history, or logs.

Principles:

- Prefer SSO, workload identities, and short-lived credentials.
- Store secrets in OS credential stores or secret managers.
- Never place secrets in source, workspace settings, or committed files.
- Use `.gitignore` and secret scanning as supporting layers, never as the sole defense.
- Separate development secrets from staging and production.
- Never download production secrets to machines without approved need.
- Restrict file and directory permissions holding credentials.
- Avoid recording secrets in command lines, shell history, debug logs, or crash dumps.
- Rotate credentials after suspected exposure.
- Purge secret caches when projects end or devices are returned.

An example `.gitignore` can exclude local configuration files:

~~~gitignore
.env
.env.*
!.env.example
*.pem
*.key
secrets/
.local/
~~~

This is an example only; adjust so valid project certificates or fixtures are not excluded. `.gitignore` does not stop already-tracked files from continuing to be committed and does not replace secret scanning or access controls.

## 17. Shells, terminals, and script execution

Shells are powerful tools for running builds, deploys, cloud administration, and file modifications. Scripts downloaded from the Internet or commands pasted from issues/chat execute with developer privileges.

Requirements:

- Use managed shells and toolchains.
- Review scripts before running, especially commands with admin rights.
- Verify sources and checksums of downloaded scripts/binaries.
- Avoid running commands from clipboards or web pages without understanding impact.
- Never pipe Internet-fetched content directly into shells in privileged environments.
- Enforce platform execution policies and script signing where appropriate.
- Enable appropriate logging/auditing without logging secrets.
- Limit terminal process privileges.
- Separate work and personal shell profiles if needed.
- Verify working directory and target prior to delete, reset, or overwrite commands.

Commands run from a workstation can impact numerous repositories or cloud resources. For destructive operations, verify target, environment, and scope before executing; use plan/dry-run where tools support it.

## 18. Containers, VMs, WSL, and local development environments

Containers, VMs, and WSL help reproduce environments while introducing additional boundaries and services. Identify which host controls which guest, where images/volumes reside, and which credentials are mounted.

Requirements:

- Keep container runtimes, VM software, and WSL updated.
- Never mount the Docker socket into untrusted containers.
- Restrict privileged containers, host networking, and host paths.
- Avoid mounting entire home directories or SSH directories unnecessarily.
- Use images from approved registries and pin digests.
- Never place secrets in image layers or retained build arguments.
- Restrict published ports and bind local-only where appropriate.
- Separate sensitive data volumes from shared workspaces.
- Configure host-guest networking per need.
- Inspect VM snapshots, shared clipboards, shared folders, and guest integrations.

Docker daemons or container runtimes can wield high host privileges. Users controlling the daemon can typically access host filesystems or processes depending on configuration. Treat runtime privileges as privileged rights, not merely application execution.

## 19. Local services, databases, and debuggers

Developers may run web servers, databases, message brokers, caches, debuggers, or admin UIs on workstations. These services may hold test data and are not designed for public exposure.

Requirements:

- Inventory listening ports and processes.
- Bind services to loopback if only local access is required.
- Enable authentication on databases, brokers, and admin UIs.
- Never use default passwords or anonymous access.
- Restrict firewall sources and ports.
- Disable remote debuggers or bind only to protected interfaces.
- Never expose local development servers via public tunnels without approval.
- Use synthetic or sanitized test data.
- Keep local services and images updated.
- Delete data, volumes, and credentials when projects finish.

`localhost` is not an absolute boundary if browsers, plugins, other processes, or malware on the same machine can send requests. Sensitive services still require authentication and CSRF protections if exposing HTTP interfaces.

## 20. Development and test data

Workstations may hold database copies, customer files, production logs, or incident reproduction data. Real data on developer machines multiplies access points and complicates retention.

Requirements:

- Prefer synthetic or masked data.
- Grant production data only with specific purpose and approval.
- Minimize fields and records to debugging needs.
- Encrypt local files and databases.
- Never sync sensitive data to personal clouds or removable media.
- Restrict directory and backup access permissions.
- Define retention and delete data once work finishes.
- Never put real data into test fixtures, screenshots, or bug reports.
- Redact PII, tokens, and payment data before sharing.
- Record dataset source, owner, and classification.

Masking must preserve properties needed for testing while preventing reconstruction of real identities. For multi-table relational data, apply consistent methods to avoid re-identification via joins or quasi-identifiers.

## 21. File sync, backups, and removable media

File sync and backups aid source recovery, yet can replicate credentials and data broadly. Removable media can be lost or introduce malware onto workstations.

Requirements:

- Use organization-approved backups/sync.
- Encrypt backup data and restrict restore permissions.
- Never sync secret directories, credential stores, or sensitive data out-of-policy.
- Control USB storage and peripherals per risk.
- Scan removable media before use.
- Never use unknown-origin USB drives.
- Maintain lost-device reporting and remote wipe procedures where supported.
- Check backup retention and deletion.
- Protect recovery keys independently.
- Verify restores do not reintroduce malware or stale configs.

Never treat personal cloud sync as managed backup. Upon device compromise, attackers can access synced folders or abuse sync tokens to exfiltrate further data.

## 22. Building, signing, and artifacts on workstations

Some workflows permit developers to build artifacts or sign packages directly on workstations. This introduces risk because machines lack the controls of CI runners.

Requirements:

- Prefer release builds inside managed CI runners.
- Never store production signing keys on regular workstations.
- Use remote signing services or HSM/KMS where appropriate.
- If local signing is mandatory, protect keys with hardware-backed storage and approvals.
- Bind artifacts to source commits, toolchains, and build evidence.
- Verify artifact digests before publishing.
- Prohibit substituting locally built binaries for pipeline artifacts unless policy explicitly allows.
- Separate development privileges from release privileges.
- Audit signing and publish operations.
- Verify artifact origin during promotion.

Workstation builds are useful for development, yet release artifacts demand traceable, verifiable origins. A compromised developer machine must not be able to silently release trusted artifacts.

## 23. Physical security and work environments

Workstations face physical access risks when left unlocked, used in public spaces, or shared. Physical access can let attackers extract data, plug in devices, or boot alternate environments if boot protection is weak.

Requirements:

- Enforce automatic screen locking on idle.
- Never leave devices unattended in public places.
- Protect laptops during transit and storage.
- Never keep recovery keys or passwords alongside devices.
- Use privacy screens in environments involving sensitive data where appropriate.
- Never plug in USB devices from unknown sources.
- Protect BIOS/UEFI settings and boot order.
- Report lost devices immediately to revoke sessions and initiate remote wipe if possible.
- Follow policies for remote work and restricted areas.
- Never use shared admin accounts during technical support.

Remote wipe has limitations if machines are offline or unmanaged. Disk encryption and rapid identity revocation remain vital defenses even before remote wipe executes.

## 24. Workstation monitoring and auditing

Workstation telemetry detects credential theft, anomalous processes, unauthorized software, and out-of-pattern system access.

Signals to monitor:

- EDR disabled, lost heartbeats, or tamper events.
- Local admin group modifications.
- New extensions, drivers, or remote access tools installed.
- Unusual processes accessing credential stores, browser profiles, or SSH keys.
- Tokens or credentials used from unfamiliar devices/addresses.
- Code pushes or package publishes outside schedules and workflows.
- Connections to unapproved registry, cloud, or domain endpoints.
- New local services opening ports or binding all interfaces.
- Disk encryption, Secure Boot, or firewalls disabled.
- Devices long unpatched or falling out of compliance.
- Large data transfers to USB or out-of-policy cloud sync.

Audits should record device ID, user, process, action, destination, timestamp, and outcome. Avoid collecting personal content beyond security needs and privacy policies. Separate security telemetry from performance monitoring and restrict telemetry access.

## 25. Onboarding, role changes, and offboarding

Workstation security is an ongoing lifecycle. Permissions and software must adjust when staff join, switch teams, change projects, or leave.

**Onboarding:**

- Issue devices from managed sources and enroll in MDM/UEM.
- Apply OS, encryption, EDR, and firewall baselines.
- Provision role-based identities and permissions.
- Install approved IDEs, SDKs, and extensions.
- Configure registries, source control, and secret managers.
- Train on data handling, credentials, and incident reporting.
- Verify compliance prior to sensitive system access.

**Role changes:**

- Review repository, cloud, registry, and production access.
- Revoke unneeded privileges.
- Purge out-of-scope credentials, clones, or datasets.
- Update groups, device policies, and privileged access.

**Offboarding:**

- Revoke SSO sessions, refresh tokens, SSH keys, API tokens, and certificates.
- Disable accounts and strip repository/cloud/CI permissions.
- Revoke remote access and VPN permissions.
- Retrieve or delete data per policy.
- Recover hardware, inspect assets, and wipe/reimage.
- Preserve required handover work data per procedure.
- Verify credentials do not linger in backups, caches, or automation.

Never merely disable the primary account and assume offboarding is complete. Tokens, SSH keys, cloud credentials, and sessions may still remain valid elsewhere.

## 26. Testing workstation baselines

Testing should verify live configurations and access paths, not merely declared policies.

Verification categories:

1. **Inventory:** devices and software appear in management systems.
2. **Patching:** OS, browsers, IDEs, SDKs, and drivers are supported and patched.
3. **Privileges:** daily accounts lack unnecessary local admin rights.
4. **Disk protection:** encryption, Secure Boot, and recovery key escrow operate properly.
5. **Endpoint protection:** EDR runs and reports telemetry.
6. **Firewalls:** inbound rules and local listeners match baselines.
7. **Identity:** MFA, SSO, device compliance, and session revocation are enforced.
8. **Source control:** secure credentials, host verification, and branch protections.
9. **IDEs:** extension allowlists, workspace trust, and task execution are controlled.
10. **Secrets:** secret scans, credential stores, and file permissions are verified.
11. **Containers/VMs:** daemons, mounts, networks, and privileged modes are restricted.
12. **Local services:** local databases, debuggers, and dev servers are not accidentally public.
13. **Data handling:** test data is masked and local retention is clear.
14. **Remote access:** VPN, SSH, RDP, and proxies follow policy.
15. **Incident readiness:** ability to lock sessions, revoke credentials, and isolate devices.
16. **Recovery:** ability to restore work data without restoring secrets or malware.

Document device class, baseline version, timestamp, pass/fail controls, and exceptions. For privileged workstations, enforce tighter periodic checks and continuous compliance.

## 27. Incident response for compromised or lost workstations

When workstation malware, device loss, or credential exposure is suspected, address both the endpoint and all identities accessible from it.

Reference workflow:

1. Identify device ID, user, timestamp, network, and initial indicators.
2. Isolate the device from the network per playbook while preserving needed evidence.
3. Revoke at-risk sessions, refresh tokens, SSH keys, API tokens, and certificates.
4. Inspect source control, registry, cloud, CI, and remote access audits.
5. Determine which repositories, packages, artifacts, test data, and secrets may have been accessed.
6. Inspect commits, branches, releases, and builds for unauthorized edits.
7. Rotate exposed credentials and check for token reuse.
8. Preserve disk images, EDR telemetry, and logs per forensic procedures.
9. Reimage or replace devices from trusted baselines when needed.
10. Restore source and data from verified origins; never automatically restore old secrets.
11. Re-grant least-privilege permissions after posture checks pass.
12. Update detections, baselines, and training based on root cause.

Never merely run antivirus and immediately restore production access. If attackers extracted tokens or SSH keys, credentials can continue working from other devices. Revoke credentials and audit activity occurring after the compromise point.

## 28. Workstation security management metrics

Track:

- **Percentage of workstations inventoried and owned:** measures asset coverage.
- **Percentage of devices compliant with baseline:** covers OS, encryption, EDR, and firewalls.
- **Percentage of devices with full-disk encryption and Secure Boot:** protects data on device loss.
- **Count of workstations with standing local admin:** tracks standing privileges.
- **Percentage of devices patched within SLA:** measures currency.
- **Percentage of healthy EDR heartbeats:** measures detection coverage.
- **Percentage of privileged workstations using phishing-resistant MFA:** reduces account takeover.
- **Count of non-allowlisted extensions or apps:** tracks software exposure.
- **Count of secrets detected in workspaces or commits:** measures hygiene and leakage.
- **Count of local services listening outside baseline:** tracks network exposure.
- **Time to revoke credentials after device loss/incident:** measures responsiveness.
- **Percentage of offboardings completing credential/device checklists:** reduces lingering privileges.

Never let a composite compliance score hide a critical control failure. A device running EDR yet lacking disk encryption or holding broad admin rights remains high risk.

## 29. Common mistakes

- **Treating workstations as ordinary personal PCs:** ignores their access to source, cloud, and CI.
- **Using local admin daily:** amplifies malware and malicious script impact.
- **Enabling MFA alone:** ignores token theft and session hijacking.
- **Skipping disk encryption:** data is readable upon device loss.
- **Installing arbitrary extensions:** expands access to source and sessions.
- **Sharing SSH keys or API tokens:** impedes tracing and revocation.
- **Storing production secrets on machines:** enlarges compromise impact.
- **Binding dev servers to all interfaces:** exposes services to other networks.
- **Mounting Docker sockets or broad host paths:** opens host control paths.
- **Treating `.gitignore` as sufficient:** already-tracked files and history secrets persist.
- **Installing packages without verifying origin:** can run malicious scripts.
- **Using personal cloud sync:** copies source and data out of governance.
- **Failing to audit extension and software changes:** misses newly introduced entry points.
- **Only disabling accounts at offboarding:** other credentials and sessions remain active.
- **Returning machines to service after malware scans:** ignores stolen tokens and keys.
- **Using ordinary workstations to sign releases:** weakens artifact trust.

## 30. Practical checklist

When designing or reviewing developer workstations, check:

- [ ] Do all workstations, VMs, and remote development hosts have owners and inventory records?
- [ ] Are OSes, firmware, browsers, IDEs, and SDKs supported and patched within SLA?
- [ ] Are OS, firewall, and application control baselines centrally managed?
- [ ] Do daily accounts lack unnecessary local admin or broad `sudo`?
- [ ] Are MFA/SSO, device posture, and session revocation enforced?
- [ ] Are Secure Boot, TPM, and full-disk encryption enabled and verified?
- [ ] Are recovery keys stored independently with tested recovery workflows?
- [ ] Is EDR active with tamper protection and telemetry?
- [ ] Are VPN, proxies, SSH, RDP, and remote access open strictly per need?
- [ ] Do host firewalls block unneeded inbound traffic and local services bind proper interfaces?
- [ ] Are source control credentials, SSH keys, and signing keys protected individually?
- [ ] Do IDE/editor extensions have clear origins, publishers, and allowlists?
- [ ] Are workspace tasks, devcontainers, and repository scripts reviewed before execution?
- [ ] Do package managers use standard registries, lockfiles, and package origin checks?
- [ ] Are secrets fetched from secret managers with scopes/expiries and absent from source/logs?
- [ ] Are downloaded shell scripts and binaries verified prior to execution?
- [ ] Do containers/VMs/WSL avoid unnecessary privileged mounts, sockets, or networking?
- [ ] Do local databases, debuggers, and dev servers enforce authentication and exposure limits?
- [ ] Is development/test data synthetic or masked with defined retention?
- [ ] Are backups/sync/removable media encrypted and governed by policy?
- [ ] Are release builds and signing performed in controlled environments?
- [ ] Do audits log privilege elevation, extension/software changes, and sensitive accesses?
- [ ] Do onboarding, role change, offboarding, and device disposal workflows exist?
- [ ] Do playbooks cover device isolation, session/key revocation, and post-compromise investigation?

The developer workstation connects humans, source code, dependencies, credentials, and release systems. When devices are inventoried, baselines enforced, admin rights restricted, identities and secrets protected, extensions and tools controlled, network exposure narrowed, local data managed, and credentials rapidly revocable, organizations reduce the risk of workstations being leveraged to breach repositories, CI/CD, clouds, or the software supply chain.
