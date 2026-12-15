# Default credential

Default credentials are pre-configured authentication details installed by vendors, developers, or deployment systems to allow initial access to a device, application, service, or environment. Default credentials can be usernames/passwords, API keys, tokens, private keys, certificates, shared secrets, or service accounts. Some products share identical credentials across all installations; some generate per-device initial credentials; others require operators to configure them yet retain sample accounts or embedded secrets in images.

Default credentials create risk when default values persist after deployment, are guessable, are shared across multiple instances, or lack lifecycle management. Attackers can try publicly documented credentials, common vendor values, data embedded in firmware/images, or secrets leaked from repositories. If that account holds administrative privileges, access can lead to configuration changes, data reads, malware installation, new account creation, or device takeover.

Not every credential created during provisioning is a weak default credential. A random, per-instance unique secret that is protected and forced to rotate under a controlled workflow can be a valid bootstrap credential. The deciding factors are whether the credential is predictable or reused, how broad its privileges are, how long it persists, and whether it can be revoked.

In configuration attack surface management, inventory all initial accounts and secrets; identify generation sources, privileges, scopes, and owners; eliminate shared/default values from production; use time-bound provisioning identities; enforce changing or disabling initial credentials; store secrets in vaults; monitor logins and credential changes; and verify within authorized scope whether default credentials remain active.

## Learning objectives

After this lesson, you can:

- Explain default credentials and distinguish them from unique bootstrap credentials.
- Identify default credentials in devices, firmware, appliances, cloud images, containers, databases, and applications.
- Classify human, service, installer, vendor, support, and emergency accounts.
- Inventory usernames, secret sources, scopes, privileges, owners, and lifecycles.
- Design provisioning workflows ensuring no shared default secrets persist in production.
- Generate random, unique, time-bound credentials.
- Protect passwords, API keys, tokens, certificates, and private keys.
- Remove, disable, or rotate default accounts within product capabilities.
- Detect hardcoded credentials across source, images, configs, and logs.
- Monitor default logins, password spraying, and credential reuse.
- Respond to incidents when active default credentials are discovered.
- Test credential inventories safely without brute forcing or accessing out-of-scope targets.

## 1. Default credentials in the attack surface

Credentials are authentication proofs a principal uses to prove identity or access rights. Default credentials are credentials pre-established during development, packaging, or installation.

Examples:

- Admin accounts with passwords printed on labels or in manuals.
- Shared username/password across all devices of a model.
- Database accounts created inside images with fixed passwords.
- API keys embedded in sample applications.
- Shared SSH private keys or certificates baked into images.
- Setup or installer accounts left enabled after installation.
- Service accounts with secrets committed to repositories.
- Management consoles using vendor default passwords.
- Vendor support accounts remaining active after handover.

### 1.1. Types of default credentials

| Type | Example | Risk |
|---|---|---|
| Shared default password | Same username/password across many devices | One leaked value impacts the entire fleet |
| Predictable password | Derived from serial, MAC, or device name | Guessable from metadata |
| Hardcoded secret | Keys inside source or binaries | Cannot be protected by UI obscurity |
| Installer account | Setup account left enabled | Leaves a persistent access path post-deployment |
| Vendor support account | Shared maintenance account | Hard to attribute and control |
| Default API key | Sample keys in SDKs/demos | Abused if reused in real environments |
| Bootstrap credential | Initial secret issued to an instance | Dangerous if never rotated/expired |
| Factory reset credential | Values restored upon reset | Devices revert to predictable states |
| Certificate/private key reuse | Same key across multiple nodes | Compromising one node impacts many nodes |

### 1.2. Default credentials vs. bootstrap credentials

Bootstrap credentials establish initial identity or configuration. They can be safe when:

- Generated randomly from an appropriate entropy source.
- Unique per device or instance.
- Granted minimal privileges restricted solely to bootstrapping.
- Short-lived or revoked immediately after enrollment.
- Distributed over secure channels.
- Excluded from images, source code, or logs.
- Audited for generation, receipt, usage, and revocation.

A shared password in vendor documentation fails these criteria. Even a random password printed on a label requires evaluation of storage, distribution, and post-installation replacement.

### 1.3. Credentials are part of configuration

Default credentials can reside in many places:

- Application configuration.
- Firmware, BIOS/BMC, and network appliances.
- Virtual machine images and cloud-init/`user-data`.
- Container images, Helm charts, and Kubernetes manifests.
- Database initialization scripts.
- Terraform/Ansible/Chef/Puppet configurations.
- CI/CD variables, runner images, and deployment scripts.
- Sample projects, test fixtures, and documentation.
- Backups, snapshots, exported configs, and support bundles.

Checking only login screens is insufficient. Trace credentials from creation through storage, deployment, usage, and revocation.

## 2. Risk scenarios

### 2.1. Shared credentials

A network appliance ships with the same username/password across every unit in a product line. If the organization skips changing the password, attackers only need the value from manuals or another unit. When management interfaces are reachable from broad networks, blast radius can span the entire environment.

### 2.2. Credentials in images

A VM image or container image is built with an admin account and fixed password. Every instance deployed from the image shares that credential. Removing the password from the repository after building the image does not fix already-published images.

### 2.3. Leftover installer or setup accounts

An application creates a setup account to complete initial configuration. If the account is not disabled, rotated, or restricted post-setup, it becomes a persistent access path operations may overlook.

### 2.4. Predictable secrets

Credentials are generated from hostnames, serial numbers, install dates, or structured strings. Attackers collect partial metadata and derive the value. Never use public identifying attributes as secret entropy.

### 2.5. Factory resets

A device resets to factory settings and restores default credentials. If handover procedures omit re-enrollment or secret replacement, resets can reopen shared accounts.

### 2.6. Vendor/support credentials

A support account is retained for vendor troubleshooting. If shared, lacking MFA, lacking expiration, and lacking per-person audits, the organization struggles to determine who accessed the system and when.

## 3. Account and credential inventory

An inventory establishes visibility into which credentials are created automatically, which remain active, and who is accountable.

### 3.1. Inventory fields

| Group | Fields |
|---|---|
| Identity | Principal ID, username/account name, principal type |
| Asset | Device, application, service, image, environment |
| Source | Vendor default, bootstrap, installer, generated, manual |
| Credential type | Password, API key, token, certificate, SSH key |
| Uniqueness | Shared, per-model, per-instance, per-user |
| Privilege | Role, permissions, resource scope |
| Lifecycle | Created, activated, rotated, expiry, revoked |
| Owner | Technical owner, business owner, vendor owner |
| Storage | Vault reference, device secure storage, identity provider |
| Distribution | Enrollment channel, operator, provisioning workflow |
| Exposure | Public management, internal network, local console |
| Control | MFA, rotation, lockout, disablement, auditing |
| Evidence | Scans, configuration, attestation, test results |
| Exception | Risk owner, reason, compensating controls, expiry |

Never store plaintext passwords, tokens, or private keys in the inventory. Record secret references, key IDs, or certificate fingerprints instead.

### 3.2. Discovery sources

Cross-reference:

- Asset inventories and CMDBs.
- Account lists from identity providers and directories.
- Device configurations and firmware manifests.
- VM images, container images, and package inventories.
- IaC, deployment templates, and bootstrap scripts.
- Secret managers and key management inventories.
- Database users and service accounts.
- CI/CD variables and runner configurations.
- Vendor documentation and security advisories.
- Authentication logs and management-plane telemetry.
- Backups, snapshots, and exported configurations.

### 3.3. Prioritization

High priority applies when credentials:

- Hold admin privileges or access sensitive data.
- Are shared across multiple assets.
- Are reachable from the Internet or broad networks.
- Lack MFA or rate limiting/lockout.
- Lack owners or known consumers.
- Reside in downloadable images/source/logs.
- Cannot be rotated/revoked rapidly.
- Span multiple environments or tenants.

Low-privilege credentials still need control if they enable privilege escalation, reading other secrets, or reaching management planes.

## 4. Identifying default credential sources

A review process must find where credentials are created and where they are applied.

### 4.1. Vendor defaults

Read installation and security guides for the exact model/version. Determine:

- Whether factory default credentials exist.
- Which accounts are enabled by default.
- Whether first-login password changes are forced.
- Whether credentials are shared across devices.
- Whether support or maintenance accounts exist.
- Whether resets/firmware updates restore defaults.
- How accounts can be disabled or usernames changed.
- Whether vendors published advisories on default accounts.

Do not rely on outdated documentation if firmware or models changed.

### 4.2. Application defaults

Search for accounts created by migrations, seed data, startup scripts, sample configs, or first-run wizards. Inspect both production builds and test profiles. Accounts created for tests can accidentally ship in releases.

### 4.3. Image and infrastructure defaults

Inspect:

- VM images and cloud marketplace images.
- Container base images and application layers.
- Golden images and configuration management.
- Cloud-init, `user-data`, startup scripts.
- Kubernetes Secrets, ConfigMaps, and Helm values.
- Database initialization scripts.
- IaC variable defaults and local overrides.
- SSH `authorized_keys`, certificates, and bootstrap tokens.

Images must be inspected before publishing and after building. Clean source can still receive secrets via build arguments or layer history.

### 4.4. Samples and documentation

Credentials in READMEs, tutorials, example apps, or test fixtures must never be reused in production. Mark placeholders clearly and use secret managers or environment injection per workflow. Avoid samples whose passwords look like real credentials.

## 5. Eliminating default credentials

The goal is ensuring zero shared or predictable default credentials remain active in production.

### 5.1. First-login password change

If a product supports first-login password changes:

- Require changing prior to enabling management access.
- Prevent skipping via query parameters or alternate APIs.
- Reject common, leaked, or default-pattern passwords.
- Enforce appropriate password policies.
- Record completion status.
- Invalidate the old credential immediately upon change.
- Never leak the new password via logs or insecure notifications.

A password-change prompt is insufficient if APIs, SSH, alternate ports, or local management interfaces still accept the old value.

### 5.2. Disabling or deleting accounts

When default accounts are unnecessary, disable or delete them per vendor guidance. Prior to deletion, verify dependencies, services, support workflows, and recovery paths. Never delete mandatory system accounts without understanding impact; use dedicated accounts, least privilege, and compensating controls if disablement is impossible.

### 5.3. Unique per-instance credentials

Every device/instance should carry unique credentials. Generate credentials with a cryptographically secure random generator or proper identity issuance mechanism. Never use serial numbers, MAC addresses, timestamps, or hostnames as secrets.

Where products support secure enrollment, prefer certificate-based or hardware-backed identity enrollment. Bootstrap secrets need restricted scope, lifetime, and usage counts.

### 5.4. Disabling unused accounts

Installer, guest, demo, sample, vendor support, or maintenance accounts must be disabled when unneeded. If retained, record owner, purpose, scope, authentication strength, expiration, and usage alerts.

## 6. Password policies and password storage

Default credentials often lead to weak or reused passwords. Apply modern password policies and store passwords securely.

### 6.1. Password selection

- Use long, unpredictable passwords.
- Block common, breached, or default-pattern passwords.
- Avoid rigid complexity rules that drive users toward predictable patterns.
- Allow password managers and pasting.
- Never share passwords across users or devices.
- Never use public metadata such as device names or deployment dates.
- Never ask users to record passwords in shared documents.

### 6.2. Password storage

Applications should not store plaintext passwords or decryptable encrypted passwords unnecessarily. Use dedicated password hashing with per-credential salts, appropriate cost factors, and hash upgrade mechanisms over time. Options include Argon2id, scrypt, bcrypt, or platform-supported equivalents configured properly.

Never use plain SHA-256 for password hashing. Never hardcode a shared salt across all accounts. Protect peppers if used and manage them in a secret/key manager.

### 6.3. Password resets

- Reset tokens must have high entropy and single-use enforcement.
- Tokens must have short expirations and secure storage.
- Do not reveal account existence in responses.
- Revoke sessions or refresh tokens per policy after reset.
- Send appropriate security notifications.
- Audit reset requests and completions.
- Never use a default password as a shared temporary reset password across users.
- If temporary passwords are needed, generate unique, short-lived values and force change before accessing sensitive functions.

## 7. API keys, tokens, and service credentials

Default credentials are not limited to passwords. API keys, bearer tokens, and service secrets can also come pre-packaged.

### 7.1. API keys

- Never embed secret keys inside mobile apps or browser bundles.
- When clients need public identifiers, restrict by domain/app, API scope, quota, and abuse protection.
- Issue distinct keys per app, environment, and integration.
- Never share one key across multiple customers or tenants.
- Support revocation/rotation without re-releasing the entire system.
- Never put keys into URLs, logs, or analytics.
- Record owner and purpose for every key.

### 7.2. Service tokens

- Use workload identity or federation whenever possible.
- Issue short-lived tokens with explicit audiences and scopes.
- Separate dev/staging/production.
- Never use human admin tokens inside automation.
- Never store long-lived tokens in images or repositories.
- Verify token issuer, signature, expiry, and audience.
- Monitor token issuance, usage, and revocation.

### 7.3. SSH keys and certificates

Never bake shared private keys into golden images or firmware. Generate per-instance keys or issue certificates from managed CAs. Maintain rotation, revocation, expiration, and inventory processes. SSH `authorized_keys` must link to owners and be removed when personnel or workloads offboard.

## 8. Credentials in firmware, appliances, and IoT

Network devices, cameras, routers, firewalls, NAS, BMCs, printers, and IoT devices often expose multiple management interfaces.

Review:

- Web admin interfaces.
- SSH, Telnet, or consoles.
- SNMP communities and management protocols.
- APIs/CLIs and remote support.
- Debug ports and maintenance modes.
- Local service accounts.
- Recovery/reset mechanisms.
- Firmware update accounts and certificates.
- Cloud management identities.
- Default Wi-Fi or provisioning secrets.

### 8.1. Firmware and hardcoded secrets

Firmware can embed shared usernames/passwords, API keys, certificates, or private keys. When credentials live inside firmware, changing a password on one device does not remove copies in firmware images or other units.

Inspect firmware per vendor procedures and policies; prefer unique device identities, hardware-backed key storage, and secure enrollment. Never ship images carrying shared private keys.

### 8.2. Management protocols

Disable Telnet, insecure management interfaces, and unneeded services. Use encrypted protocols and individual identities. Replace default SNMP communities with unique credentials or proper SNMPv3. Confine management planes to isolated network segments and authenticate every principal.

### 8.3. Factory resets and RMAs

Determine whether resets restore default passwords. RMA/repair workflows must wipe previous owner data and credentials, then re-enroll. Never return devices to inventory containing customer secrets or shared vendor passwords.

## 9. Credentials in VMs, containers, and cloud images

Images multiply configuration across deployments. One secret inside an image propagates to every instance spawned from it.

### 9.1. Golden images

- Contain no human account passwords or shared SSH private keys.
- Contain no production API keys.
- Retain no secrets in shell history or image layers.
- Delete cloud-init state and temporary bootstrap files after provisioning.
- Inspect user accounts, `sudoers`, SSH configs, and service accounts.
- Scan filesystems and image metadata before publishing.
- Record image digests and build provenance.
- Provision unique identities at instance boot.

### 9.2. Container images

- Never use `ENV` or `ARG` to embed secrets into image layers.
- Never copy credentials into build contexts.
- Use runtime secret injection or workload identities.
- Inspect image history, layers, and config.
- Never leave default admin passwords in entrypoint scripts.
- Run under unprivileged runtime users.
- Separate secrets per deployment and environment.
- Rebuild images after secret leaks; rotate old secrets.

### 9.3. Cloud-init and user-data

`user-data` can store bootstrap scripts and secrets. Determine who can read metadata/`user-data`, logs, and console output. Transmit secrets over secure channels, use short-lived tokens, restrict metadata access, and remove bootstrap artifacts upon completion. Never assume `user-data` is safe password storage.

### 9.4. Kubernetes

Never place default credentials in ConfigMaps or public manifests. Use Secrets with encryption at rest, restricted RBAC, and appropriate secret manager integrations. Assign dedicated service accounts per workload, disable token automounting when unneeded, and never grant `cluster-admin` by default.

## 10. Secrets management and provisioning

Secrets managers provide centralized storage, access policies, versioning, rotation, and auditing. They do not protect secrets automatically if every workload holds read access to the whole vault.

### 10.1. Provisioning flow

~~~mermaid
flowchart LR
    A[Approved asset or workload] --> B[Enrollment identity]
    B --> C[Provisioning service]
    C --> D[Generate unique credential]
    D --> E[Store in secret manager or secure device store]
    E --> F[Deliver short-lived bootstrap proof]
    F --> G[Workload enrolls]
    G --> H[Issue scoped operational identity]
    H --> I[Revoke bootstrap credential]
    J[Audit and monitoring] <-->|Events| C
    J <-->|Events| H
    J <-->|Events| I
~~~

Workflows should ensure bootstrap credentials serve strictly for enrollment and are revoked once the workload holds its own operational identity.

### 10.2. Secret manager controls

- Authentication by workload/user identity.
- Access policies per secret path, purpose, and environment.
- Short-lived secrets where supported.
- Audits for read/write/rotate/revoke.
- Rotation with compatibility checks.
- Protected backups and recovery.
- Separate, approved break-glass access.
- Alerts when secrets are read by unusual principals or locations.

### 10.3. Rotation strategy

Plan rotations to prevent outages:

1. Create a new version.
2. Distribute to consumers in sequence.
3. Verify consumers switched to the new version.
4. Monitor authentication errors and legacy usage.
5. Revoke the old version.
6. Confirm no consumers continue using the old credential.
7. Update inventories and evidence.

Do not merely update the value in the vault and assume every service reloaded. Some services hold secrets in memory or caches.

## 11. Configuration as Code and CI/CD

Default credentials can appear in IaC, pipelines, and build scripts.

Review:

- Terraform variables and `.tfvars`.
- Ansible inventories/group vars.
- Helm values and Kubernetes manifests.
- Dockerfiles, compose files, and entrypoints.
- Cloud-init and provisioning scripts.
- CI/CD variables and environment files.
- Test fixtures and sample configs.
- Database seeds/migrations.
- Git history and release artifacts.
- Build caches and generated packages.

### 11.1. Policy gates

CI can block:

- Common passwords or known defaults in configs.
- Literal secrets in source or manifests.
- Shared SSH keys/private keys.
- Sample API keys used in production.
- Ownerless admin accounts.
- Secrets inside image layers.
- Service accounts with abnormally broad privileges.
- Bootstrap credentials lacking expiry/revocation.
- Public management endpoints using default credentials.

Secret scanners can emit false positives and miss custom credential formats. Combine policies, reviews, inventories, and runtime evidence.

### 11.2. IaC secret handling

Never store passwords directly in Terraform state or outputs without proper safeguards. State files can capture sensitive values. Use secret references, protected remote state, encryption, access controls, and auditing. Never print secrets to pipeline logs.

### 11.3. Image builds

Build pipelines should not receive production secrets merely to construct images. Separate build identities from runtime identities. When artifact signing is needed, only protected signing jobs may access signing keys.

## 12. Detection and monitoring

Detect active default credentials, abnormal credential usage, and unauthorized credential changes.

### 12.1. Authentication signals

- Successful logins using known default usernames.
- Logins from unusual IPs, ASNs, devices, or regions.
- Multiple devices authenticating with the same credential.
- Logins to installer or vendor support accounts.
- Logins after an account was marked disabled.
- Repeated attempts using common credentials.
- Logins from unauthorized network segments.
- Service accounts operating outside baseline hours or workloads.
- Old credentials still used post-rotation.

Never log attempted passwords or raw secrets. Record principal, asset, auth method, source metadata, outcome, and correlation ID.

### 12.2. Configuration drift

Monitor:

- Re-enabled accounts.
- Skipped password rotations.
- New secrets created outside workflows.
- New images introducing unbaselined users/secrets.
- SSH key or certificate changes.
- Newly opened admin ports.
- Default configs restored after firmware updates.
- Factory resets or RMA events.
- Broadened secret manager policies.

### 12.3. Metrics

| Metric | Purpose |
|---|---|
| Assets with default accounts | Measures remaining default credential footprint |
| Shared credentials in production | Detects reuse |
| Bootstrap credentials past expiry | Catches unrevoked enrollment secrets |
| Accounts without owners | Finds unmanaged identities |
| Secrets without rotation policies | Finds secret lifecycle gaps |
| Successful default-account logins | Detects active access |
| Images containing credentials | Assesses image exposure |
| Privileged accounts without MFA | Tracks authentication weaknesses |
| Rotation completion rate | Measures remediation effectiveness |
| Revoked credentials still used | Finds consumers failing to switch |

## 13. Safe default credential testing

Testing must target approved assets, environments, and accounts. Never test default credentials on devices, services, or networks outside authorized scope.

### 13.1. Inventory review

- Reconcile vendor documentation with exact model and version.
- Identify factory, setup, installer, support, and maintenance accounts.
- Inspect images, manifests, IaC, and provisioning scripts.
- Confirm secrets are unique per instance rather than shared.
- Verify owners, scopes, expirations, and rotation.
- Verify bootstrap credentials are revoked after enrollment.

### 13.2. Configuration verification

Prefer reading configuration via authorized administrative interfaces or inventory APIs. Verify:

- Default accounts are disabled or have changed credentials.
- No shared passwords exist in production.
- No shared keys reside in firmware/images.
- Management interfaces are reachable only from approved networks.
- Password changes apply across all interfaces.
- Factory resets/recovery follow secure enrollment workflows.
- Service accounts hold least privilege.

### 13.3. Authentication testing

If login testing is approved, use an isolated test asset and an owner-provided list of test credentials. Execute bounded requests without brute forcing, password spraying real users, or testing public systems. Confirm factory/sample credentials are rejected once onboarding finishes.

### 13.4. Image and repository scanning

- Scan source, image layers, manifests, and build artifacts.
- Inspect git history under secret-scanning procedures.
- Confirm zero shared private keys.
- Inspect output logs and build caches.
- Verify runtime secret injection.
- Rebuild test images from clean pipelines and compare results.

### 13.5. Rotation testing

Use test secrets to verify:

- New versions are issued.
- Consumers switch cleanly.
- Old credentials are rejected post-revocation.
- Audits record rotation and actor.
- Rollbacks never restore compromised secrets.
- No consumers continue reading old secrets.

### 13.6. Stop conditions

Halt testing upon encountering out-of-scope devices or accounts, discovering credentials appearing to belong to real users, risking account lockouts, disrupting services, or altering production. Never test common password lists across many accounts. Record asset ID, test principal, redacted credential reference, timestamp, and result; never record secrets. Notify points of contact per Rules of Engagement.

## 14. Responding when active default credentials are found

When default credentials remain active in production, assess scope and eliminate safely.

### 14.1. Containment

1. Identify asset, account, credential type, and privileges.
2. Restrict management networks or temporarily block entry points if appropriate.
3. Disable the account or rotate the credential per change/incident processes.
4. Revoke related sessions, tokens, API keys, certificates, or SSH keys.
5. Preserve authentication logs, configuration history, and network evidence.
6. Check whether the credential was used on other assets.
7. Never delete logs or images before gathering evidence.

### 14.2. Scope analysis

- Determine whether the credential was shared.
- Locate all assets and environments sharing the secret.
- Determine the exposure window during which the credential was reachable.
- Find successful logins and related admin actions.
- Check for newly created accounts, keys, persistence, or config drift.
- Identify affected data, tenants, and services.
- Check whether source/images/backups hold the credential.

### 14.3. Recovery

- Generate unique, least-privileged credentials.
- Rotate all instances sharing the credential.
- Rebuild images if the secret resided in images.
- Update provisioning and IaC.
- Revoke old credentials across every interface.
- Confirm service accounts and consumers transitioned cleanly.
- Increase monitoring during the observation period.
- Update inventories and remediation records.

If credentials were embedded in firmware, changing runtime passwords alone may be insufficient. Evaluate firmware updates, issuing new device identities, or replacing hardware per vendor guidance.

## 15. Example: provisioning a new appliance

A network management appliance is deployed in production. The manufacturer supplies a setup account for initial enrollment.

Target workflow:

1. Device is registered in the asset inventory with serial, model, firmware, and owner.
2. Device connects strictly to a controlled provisioning network.
3. Enrollment service verifies device identity via unique certificate or proof.
4. Unique, short-lived bootstrap credential is issued over a secure channel.
5. Operator completes setup, changes or disables the factory account.
6. Device receives a certificate/service identity for routine administration.
7. Bootstrap credential is revoked.
8. Management interfaces permit access only from management networks and authorized identities.
9. Audits log asset, principal, enrollment, credential rotation, and outcome.
10. Health checks confirm the default account no longer works.

Inventory example:

~~~yaml
device_credential:
  asset_id: network-appliance-042
  owner: network-operations
  vendor_default:
    account_present: true
    production_enabled: false
    disabled_after_enrollment: true
  bootstrap:
    type: one_time_credential
    unique_per_asset: true
    expiry: short_lived
    secret_reference: vault/device-042/bootstrap
    revoked_after_enrollment: true
  operational_identity:
    type: device_certificate
    issuer: enterprise-device-ca
    scope: network-management
    rotation: managed
  management_access:
    network: restricted_management_segment
    mfa_for_human_admin: required
  audit:
    enrollment: required
    credential_change: required
    login: required
~~~

Fields are illustrative metadata, not a universal schema across devices. Map them to actual provisioning services, vendor interfaces, certificate authorities, vaults, and monitoring.

## 16. Common mistakes

**Changing only the web admin password.** Devices may retain SSH, API, console, or service accounts with default credentials. Inspect every interface.

**Using one new password across the fleet.** One leak still compromises many assets. Generate per-instance unique secrets.

**Deriving passwords from serial numbers or MACs.** Metadata is often discoverable or guessable. Use secure random generators or device identities.

**Leaving installer accounts post-deployment.** Setup accounts become long-lived entry points. Disable or narrow them per lifecycle.

**Embedding secrets in images.** Every spawned instance inherits the secret and image layers can be extracted. Use runtime injection and rebuild clean images.

**Deleting secrets from source without rebuilding artifacts.** Old images/releases still hold credentials. Rotate secrets and publish new artifacts.

**Assuming private networks suffice.** Internal hosts can be compromised. Enforce identity, authorization, and segmentation.

**Ignoring factory resets.** Resets can restore default credentials. Re-enroll and verify post-reset.

**Using shared support accounts.** Prevents actor attribution. Use individual identities, approvals, and audits.

**Scanning only source code.** Credentials can hide in firmware, images, backups, CI variables, or logs. Inspect across layers.

**Failing to revoke bootstrap credentials.** Initial secrets remain usable post-enrollment. Automate revocation and verify.

**Rotating without checking consumers.** Services keep using old secrets or suffer outages. Monitor transitions and revoke deliberately.

**Logging passwords to debug.** Logs spread wider than secret stores. Redact and inspect output.

**Testing default passwords broadly.** Can trigger lockouts and disrupt systems. Use inventories, authorized config inspection, and test assets.

## 17. Default credential review workflow

A review cycle can proceed in this sequence:

1. Enumerate devices, applications, databases, images, services, and management interfaces.
2. Gather vendor documentation for exact models/versions and default-created accounts.
3. Reconcile account lists, secret managers, IaC, images, firmware, and provisioning scripts.
4. Classify shared, predictable, per-instance, and bootstrap credentials.
5. Record owners, privileges, scopes, storage, distribution, expirations, and rotation.
6. Identify unnecessary accounts and disable them per procedure.
7. Force changing or revoking factory/setup credentials post-onboarding.
8. Issue unique credentials and workload/device identities per asset.
9. Verify MFA, management networks, sessions, lockouts, and audits.
10. Scan source, images, firmware, backups, and build artifacts per policy.
11. Test and verify using test assets and in-scope test credentials.
12. Remediate active default credentials, rotate/revoke, and assess reuse.
13. Monitor logins, configuration drift, and credential lifecycles.
14. Update inventories after firmware updates, image rebuilds, factory resets, or vendor changes.

Each asset requires recorded statuses for default accounts, bootstrap credentials, operational identities, owners, privileges, storage references, expirations, and verification evidence. When inventories connect to provisioning, secret managers, image pipelines, and authentication telemetry, organizations prevent default credentials from surviving deployment and catch reuse of old credentials early.

## Conclusion

Default credentials are a widespread weakness because initial values can be known in advance, reused, or persist past bootstrapping. Risks extend beyond admin login pages to API keys, service tokens, SSH keys, certificates, installer accounts, firmware, VM/container images, and cloud provisioning. Defense requires complete inventories, unique per-asset credentials, removal or disablement of default accounts, revocation of bootstrap secrets, vault-based secret management, restricted privileges and lifetimes, plus login and configuration drift monitoring. Testing must verify on approved assets while avoiding brute force or lockouts. Managing credentials end-to-end from build through decommissioning lowers the risk of unauthorized access via pre-existing credentials.
