# Disable default account

Disabling default accounts is the measure of removing or disabling pre-created accounts, sample accounts, initial setup accounts, or shared accounts that are no longer required in a system. These accounts commonly appear in operating systems, network devices, databases, middleware, appliances, applications, cloud platforms, SaaS, container images, and IoT devices. They often feature predictable names, published default passwords, broad administrative privileges, or no specific owner.

In attack surface reduction, default accounts represent entry points that can let attackers bypass complex exploitation steps. If an account remains active, it may allow logins from untrusted networks, accept default credentials, or use passwords shared in deployment docs. Even when passwords are changed, shared and unowned accounts undermine attribution, access reviews, and revocation.

The objective is discovering all default accounts, determining which are genuinely needed for operations, disabling unneeded accounts, rotating default credentials on accounts that must remain, restricting login paths, controlling privileges, and monitoring all exceptions. Changes must rely on owners, dependencies, and recovery plans to avoid locking out systems or disrupting services.

## 1. What is a default account?

A default account is an identity pre-created by a vendor, image, installer, template, or provisioning workflow. It may serve first-time login, administration, installation, demos, maintenance, recovery, or running services.

Examples:

- Administrator/root accounts enabled after OS installation.
- Default administrative users on routers, firewalls, NAS, or appliances.
- Database administrator accounts created during database installation.
- Demo/sample accounts in applications or sample environments.
- Default administrative accounts for hypervisors or management consoles.
- Pre-created users inside container images or virtual machine templates.
- Vendor/support or maintenance accounts.
- IoT/firmware accounts configured by the manufacturer.

Default accounts do not always have default passwords. One account may be pre-created yet require setting an initial password; another may be disabled by default yet enabled by scripts or upgrades. Inventories must record both account state and actual login capability.

## 2. Distinguishing default, built-in, and service accounts

| Type | Characteristics | Handling |
|---|---|---|
| Default account | Pre-created for setup or initial access | Disable if unneeded; change credentials if required to keep |
| Built-in system account | Serves OS/platform functions | Keep if needed; restrict login and privileges |
| Service account | Identity running a service/job | Dedicated owner, scope, credentials, and lifecycle |
| Break-glass account | Controlled emergency access | Keep minimal count, protect, and audit |
| Demo/sample account | Used for trials or illustrations | Delete/disable before production |
| Vendor/support account | Intended for vendors | JIT, approval, expiry, and session monitoring |

Do not blindly disable every account with familiar names like `root`, `Administrator`, `SYSTEM`, or OS-managed accounts. Some accounts are mandatory operational components. Determine functionality, dependencies, and platform-supported hardening before modifying them.

## 3. Why do default accounts expand the attack surface?

Default accounts introduce risk because:

- Account names are often predictable or published in documentation.
- Initial credentials may be shared across multiple devices.
- Accounts may hold admin or installation privileges.
- Accounts are untied to individuals, hindering accountability.
- Accounts may be omitted from access reviews.
- Some devices permit password changes only rather than disabling the account.
- Accounts can be re-enabled after factory resets, firmware updates, or redeploys.
- Old accounts can linger in backups, images, templates, and lab environments.

Attackers can try default accounts from the Internet, VPN, internal networks, or exposed management interfaces. A shared credential leaked from one device can compromise many devices of the same model or configuration.

## 4. Classifying accounts by state and purpose

Before disabling, classify:

- **Enabled/active:** account can log in or is used by a service.
- **Disabled/locked:** account exists yet is prevented from logging in under current mechanisms.
- **Expired:** account expired per policy.
- **Dormant/orphaned:** lacks an owner or long-term activity.
- **Installer/bootstrap:** used during initial setup.
- **Maintenance/vendor:** used for support or maintenance.
- **Service/system:** required by processes or platform functions.
- **Emergency:** used when normal access workflows fail.

Console-displayed status alone does not prove an account cannot be used. Check local logins, remote logins, APIs, consoles, SSH/RDP, database connections, scheduled tasks, and credential caches.

## 5. Finding default accounts in inventories

Discovery must combine multiple sources:

- Asset inventories and configuration management databases.
- OS images, VM templates, golden images, and container images.
- Network devices, firewalls, storage, hypervisors, and appliances.
- Databases, middleware, application servers, and admin consoles.
- Cloud accounts, SaaS tenants, and identity directories.
- IaC, deployment manifests, installer scripts, and bootstrap automation.
- Vendor hardening guides and product security advisories.
- Account lists, authentication logs, and configuration scans.

Record model/version, environment, network exposure, account name, account type, state, privilege, owner, and discovery source. Do not scan solely for common names; vendors may use custom names or create accounts during upgrades.

## 6. Default credentials vs. default accounts

A default credential is a pre-issued or shared password, API key, PIN, certificate, or secret. A default account is the principal holding that credential. The two are related yet require separate checks:

- Account disabled while credentials remain inside images or backups.
- Account still active while password was changed.
- Account lacking a password yet permitting key-based login.
- Default credential shared across multiple devices.
- Installer automatically creating a new account after the default account is disabled.

Controls must address both account state and credential state. If a credential was exposed, change passwords or rotate keys even if the account is subsequently disabled.

## 7. Identifying owners and dependencies before disabling

Every account needs a technical owner and purpose. Before disabling, determine:

- Which services, jobs, scripts, or integrations use the account?
- Do scheduled tasks, cron jobs, backup agents, or monitoring agents depend on it?
- Is it used in recovery, firmware updates, or support workflows?
- Are credentials stored in secret managers, config files, or automation?
- Does the account hold privileges on other systems?
- Do replacement owners and emergency access methods exist?
- Can dependencies be tested in staging or a maintenance window?

Never disable an account solely by name or last login. A service account may run on long cycles; inspect schedules and dependencies before concluding it is unused.

## 8. Disable, delete, rename, and lock differ

| Action | Effect | Notes |
|---|---|---|
| Disable | Prevents login via platform mechanisms | Typically reversible; check existing sessions/tokens |
| Delete | Removes account object | Can break ownership, audit mappings, or dependencies |
| Rename | Changes display/login name | Does not invalidate credentials or the account |
| Lock | Temporarily locks due to policy or failed logins | May auto-unlock or be reset |
| Expire | Time-limits the account | Verify how the platform enforces expiration |
| Restrict | Limits protocols, sources, roles, or scope | May be needed when disabling is unsupported |

Renaming is not a substitute for disabling. A renamed account can still log in via UID, SID, keys, or legacy aliases. Select actions according to platform semantics and save evidence of final state.

## 9. Safe disabling procedure

A sound procedure includes:

1. Identify account, asset, owner, purpose, and environment.
2. Verify whether the account is default/demo/unused or a system dependency.
3. Inspect logs, processes, scheduled jobs, and active integrations.
4. Identify associated credentials, sessions, keys, and roles.
5. Test the change in staging or an equivalent device.
6. Prepare verified personal admin or break-glass accounts.
7. Disable the account following vendor guidance.
8. Revoke old sessions/tokens/keys if needed.
9. Test login rejection across all protocols and management interfaces.
10. Verify service health, backups, monitoring, and recovery.
11. Log change record, owner, timestamp, and evidence.
12. Monitor post-change and close exceptions once no longer needed.

Changes on critical devices require a maintenance window, rollback plan, and accountable owner. Never perform operations capable of locking out all management paths before verifying a recovery channel.

## 10. Operating systems and endpoints

Operating systems can include built-in, guest, administrator, root, installer, or recovery accounts. Policies vary across Windows, Linux, Unix, and distributions.

Review:

- Is the guest account disabled when unneeded?
- Are local administrators restricted with per-device managed credentials?
- Is root login over SSH restricted per policy?
- Are installer/demo accounts removed after provisioning?
- Are local accounts inventoried and reviewed?
- Do service accounts lack unnecessary interactive login rights?
- Are recovery consoles and single-user modes physically protected?

Prefer personal administrative accounts or audited privilege escalation mechanisms. When a system account must exist, restrict interactive login, network sources, permissions, and usage.

## 11. Network devices, firewalls, and appliances

Routers, switches, firewalls, VPN gateways, NAS, load balancers, and appliances often ship with built-in admin accounts.

Controls:

- Change default credentials before connecting to production networks.
- Disable setup/demo accounts if permitted by the vendor.
- Create dedicated named admin accounts for operators.
- Restrict management interfaces to the management network.
- Enable MFA/AAA or centralized identity where supported.
- Disable Telnet/HTTP and unneeded management protocols.
- Restrict local fallback accounts and audit their usage.
- Verify whether accounts are recreated after resets or firmware upgrades.

Some devices require a local recovery account. If it cannot be disabled, assign per-device credentials stored in a vault, restrict network access, alert on every usage, and inspect post-maintenance.

## 12. Databases and middleware

Databases, message brokers, caches, application servers, and middleware may create admin, sample users, or setup accounts.

Review:

- Are default administrative accounts still active?
- Do sample schemas/users and demo databases exist?
- Is anonymous or guest access enabled?
- Do service accounts hold excessive DBA/admin privileges?
- Are management consoles publicly exposed?
- Are credentials hardcoded in connection strings or scripts?
- Do replication, backups, and monitoring use default accounts?

Disable unneeded accounts, rotate credentials that must remain, and separate administrative rights from application rights. Check all nodes/replicas and test environments capable of reaching production.

## 13. Cloud accounts and management planes

Cloud providers may create accounts/roles/service identities while provisioning tenants, subscriptions, or managed services. Some identities are system-managed and should not be deleted manually.

Controls:

- Review root/owner/global administrator identities and their usage.
- Enable strong MFA on emergency/root identities.
- Use named users and role assignments instead of shared admins.
- Disable old demo/trial accounts or credentials when no longer needed.
- Restrict permissions to create credentials, roles, and federations.
- Monitor unowned service principals or those lacking consumers.
- Audit default network credentials and bootstrap tokens.
- Follow provider guidance for platform-managed identities.

Never delete provider-managed identities or service principals without verifying dependencies. Prioritize removing unneeded privileges and revoking organization-managed credentials/assignments.

## 14. Container images and virtual machine templates

Default accounts can be baked into images and replicated across environments. Manual fixes on running instances do not fix source images.

Review:

- Do images contain sample users/passwords or shared SSH authorized keys?
- Do VM templates contain local admins or cloud-init credentials?
- Do container images include unnecessary shell accounts?
- Do build scripts create default accounts on startup?
- Are old images still deployed by autoscaling or disaster recovery?
- Are secrets embedded in image layers or build caches?

Fix source images and pipelines, rebuild, scan, and redeploy. Check old images in registries and caches as well; disabling accounts solely on running instances will not prevent their return on redeploy.

## 15. Kubernetes and platform service accounts

Kubernetes includes default service accounts per namespace, and many controllers/operators hold dedicated identities. Do not arbitrarily delete platform accounts; control their permissions and token usage instead.

Review:

- Are default service accounts bound to unnecessary Roles/ClusterRoles?
- Do Pods auto-mount tokens unnecessarily?
- Do workloads use dedicated service accounts?
- Do demo/test service accounts still hold production permissions?
- Do projected tokens have appropriate TTLs and audiences?
- Who can create or edit RoleBindings?
- Do operators/controllers hold cluster-wide rights beyond requirements?

Create dedicated service accounts per workload, disable token automounting when unneeded, and restrict RBAC. Inspect default accounts across every namespace along with inherited bindings.

## 16. SaaS, applications, and tenants

SaaS applications may create initial administrators, demo users, trial accounts, support users, or integration accounts.

Controls:

- Complete initial admin setup and remove bootstrap access.
- Disable demo/sample accounts before placing tenants into service.
- Separate named administrators from shared support accounts.
- Scope integration accounts by permissions and expiration.
- Review guests, external users, and vendor accounts.
- Enforce MFA and conditional access for privileged roles.
- Check whether accounts can be recreated via SCIM or invitations.
- Monitor logins by support/vendor identities.

For SaaS platforms disallowing disabling the built-in owner, protect it with MFA, unique credentials, session controls, alerts, and vendor recovery procedures.

## 17. IoT, firmware, and embedded devices

IoT devices may carry accounts or credentials shared across every unit of the same model. If one device is compromised, shared credentials can unlock sibling devices.

Measures:

- Provision unique per-device credentials during onboarding.
- Disable unnecessary administrative interfaces/accounts.
- Segment management networks from user/data networks.
- Patch firmware and verify reset behavior.
- Never expose telnet/SSH/web admin publicly.
- Use certificate/device identities where supported.
- Maintain serial/model/firmware/owner inventories.
- Check default credentials after factory resets and RMAs.

If a vendor prohibits changing or disabling an account, isolate the device, restrict source access, monitor logins, and schedule replacement per support lifecycle.

## 18. Service accounts and non-interactive identities

Some default accounts are effectively service identities. Disabling them incorrectly can break backups, monitoring, replication, or scheduled jobs.

Controls:

- Attach owners and consuming applications/services.
- Separate identities by workload and environment.
- Disable interactive login if unneeded.
- Use short-lived credentials or managed identities where suitable.
- Restrict permissions and network sources.
- Establish rotation, expiry, and decommission workflows.
- Track last-used timestamps alongside dependencies, not merely interactive logins.

Do not retain default accounts merely because "we might need them later." If required for a specific service, migrate to a purpose-built identity with explicit scope and owner.

## 19. Break-glass and emergency accounts

Break-glass accounts may be needed if the IdP or centralized management plane fails. They are not an excuse to keep every default admin account.

Requirements:

- Minimal count with assigned owners.
- Unique, strong credentials stored under protective custody.
- MFA or additional verification if supported by the platform.
- Used solely when normal workflows are unavailable.
- Immediate alerts and independent auditing upon activation.
- Periodic testing and credential rotation procedures.
- Post-use review of all executed actions.
- Session revocation and return of privileges to baseline.

Emergency accounts must be tested before emergencies strike. Never disable the sole account capable of recovering the management plane without a verified alternate recovery path.

## 20. Named administrators and accountability

Personal admin accounts tie actions to specific operators. Shared default admins erode attribution and prevent selective credential revocation.

Practices:

- Create named accounts for each administrator.
- Grant permissions by role and least-privilege scope.
- Enforce MFA/strong authentication.
- Use JIT/PIM for elevation whenever possible.
- Never share passwords or private keys among operators.
- Log actor, session, source device, and actions.
- Revoke access upon role transfers or offboarding.

A shared account may be vaulted for emergencies if required, yet must never serve as a daily working account.

## 21. Credential rotation and secret cleanup

After discovering or replacing a default account, check where credentials may have been copied:

- Installer logs and deployment artifacts.
- Image layers, VM snapshots, and backups.
- Config files, environment variables, and CI secrets.
- SSH authorized keys, API keys, and certificates.
- Password managers, runbooks, and support tickets.
- Provisioning scripts and scheduled tasks.

Rotate credentials per consumer inventory, confirm consumer migration, then revoke old values. If default credentials were shared across devices, issue distinct credentials per device to prevent repeat exposure.

## 22. Network restrictions and login surface

When an account cannot be disabled, reduce reachability by restricting where and how it can be used.

Measures:

- Allow management access solely from jump hosts or management networks.
- Disable unnecessary remote login protocols.
- Restrict source IPs, device posture, and time windows per policy.
- Require MFA/step-up for administrative access.
- Limit console/API scopes.
- Block password login if only certificate/key authentication is needed.
- Alert on every use of fallback or vendor accounts.

Network restrictions are compensating controls; they do not replace unique credentials, least privilege, and auditing. Inspect alternate interfaces or local consoles outside network policies.

## 23. Automation and configuration as code

Default accounts can be recreated by installers, bootstrap scripts, configuration management, IaC, or operators.

Controls:

- Search scripts and templates for account creation.
- Encode disablement/credential rotation in desired state.
- Use policy-as-code to block images or deployments holding demo accounts.
- Scan source, images, and configuration artifacts.
- Detect drift post-deployment and post-upgrade.
- Restrict automation permissions to modify accounts.
- Review exceptions and expiries.
- Verify rebuilds/recoveries do not recreate accounts.

Do not apply manual production fixes alone. Fix the source creating the account so future deploys or restores do not re-enable default accounts.

## 24. Monitoring and detection

Monitor for:

- Successful/failed logins of default or built-in accounts.
- Disabled accounts being re-enabled.
- Credential or password changes outside change windows.
- Default accounts accessed from new source networks.
- Accounts using unusual protocols or devices.
- Service accounts performing interactive logins.
- Local admin or group membership modifications.
- Factory resets, firmware upgrades, or image redeploys.
- Vendor/support accounts activated.

Alerts must include asset, account, source, protocol, timestamp, change reference, and owner. Do not alert solely on failed logins; successful logins using default accounts are often a far more severe signal.

## 25. Audits and change records

Every disable, delete, rename, rotation, or exception requires evidence.

Change records should include:

- Asset, model/version, environment, and owner.
- Account name/type, before and after states.
- Rationale for retaining or disabling.
- Dependencies checked.
- Credential rotation and session revocation status.
- Approver, operator, and timestamp.
- Test results, service health, and rollback.
- Exceptions, expiry, and review date if disablement is infeasible.

Protect audit logs from the account being modified. Store metadata and secret-store references; never write passwords or tokens into tickets.

## 26. Exceptions when disabling is not possible

Some systems require built-in accounts or disallow disabling them. Exceptions require compensating controls and expiries.

Exception records must include:

- Technical rationale and evidence of vendor limitation.
- Specific account, asset, and environment.
- Owner and approver.
- Unique credential, rotation, and storage details.
- Network/protocol restrictions.
- MFA or compensating controls.
- Alerting on every usage.
- Expiry, review date, and replacement plan.

Never accept indefinite exceptions merely because disabling is inconvenient. Review after each firmware/major version and when the vendor adds new controls.

## 27. Scoped testing for disabling default accounts

Testing must specify the asset, account, management interface, and permitted operations. Use test devices/instances or approved maintenance windows.

Plans should record:

- Asset ID, model/version, environment, and owner.
- Accounts and protocols/login paths in scope.
- Verified dependencies and recovery paths.
- Whether disabling, restricting, or rotating is authorized.
- Prohibition against testing default credentials on out-of-scope devices.
- Prohibition against locking out production or factory-resetting outside approval.
- Stop conditions, rollback, and contacts.
- Evidence confirming the account is no longer active.

Verification steps:

1. Reconcile accounts against vendor baselines and inventory.
2. Verify account type, owner, dependencies, and current state.
3. Check permitted local/remote/API login paths.
4. Execute disablement in sandbox or maintenance window.
5. Confirm account denial across relevant protocols.
6. Verify named admin, service, and break-glass accounts still operate.
7. Verify application health, backups, monitoring, and automation.
8. Confirm old credentials are absent from new configs or images.
9. Test reboot/upgrade to verify accounts do not self-reenable.
10. Verify audits, alerts, and change records.
11. Post-remediation, update inventory and exceptions.

Do not brute-force passwords, run bulk login attempts against out-of-scope devices, or disable the sole recovery-capable account.

## 28. Responding to default account abuse

When anomalous logins via a default account are detected, scope the account, device, credential reuse, and related resources.

Procedure:

1. Identify account, asset, source, protocol, and timestamp.
2. Preserve authentication logs, config history, and network telemetry.
3. Isolate the management interface or disable the account per runbook if safe.
4. Determine whether credentials are shared across other assets.
5. Rotate passwords/keys/certificates and revoke sessions/tokens.
6. Inspect for new accounts, group changes, persistence, and config changes.
7. Inspect workloads, firmware, scheduled tasks, and downstream credentials.
8. Determine which data or systems were accessed.
9. Restore configurations from verified sources.
10. Verify break-glass and named admins still operate.
11. Update inventory, alerts, and exceptions.

Do not change passwords solely on the accessed device if identical credentials remain on other assets. Determine the reuse scope and remediate every instance.

## 29. Inventory for default accounts

Inventories must link accounts to assets, owners, credential references, login paths, and dependencies.

| Field group | Suggested fields | Purpose |
|---|---|---|
| Asset | Asset ID, model, version, environment | Identify device/system |
| Account | Name/UID, type, default source | Identify account |
| State | Enabled, disabled, locked, expired | Current status |
| Privilege | Role, group, scope, admin flag | Assess privileges |
| Login surface | Console, SSH, RDP, API, local, remote | Login attack surface |
| Credential | Secret reference, rotation date | Secret governance |
| Dependency | Service, job, vendor, recovery use | Prevent outages |
| Network | Allowed sources, management zone, protocol | Restrict access |
| Ownership | Technical owner, business owner, vendor | Accountability |
| Governance | Change, approver, exception, expiry | Control |
| Monitoring | Last used, alerts, audit source | Detection |
| Evidence | Last verified, test, review date | Verification |

Example record:

```yaml
default_account_id: appliance-local-admin-01
asset:
  asset_id: edge-firewall-042
  model: managed-network-appliance
  environment: production
account:
  name: factory-admin
  type: vendor_default_admin
  state: disabled
  privilege: device_administrator
login_surface:
  management_protocols:
    - https-console
  allowed_source: management-network-only
credential:
  status: rotated-before-disable
  secret_reference: vault://network/edge-firewall-042/admin
dependency:
  owner: network-operations
  recovery_account: approved-break-glass
governance:
  change_reference: approved-change-record
  exception: none
verification:
  last_test: recorded-in-evidence
  login_denied: true
```

Values are illustrative only. Never store passwords or tokens in inventories; store only secret references, rotation statuses, and masked evidence.

## 30. Risk prioritization and management metrics

Prioritize by public exposure, privilege, credential reuse, asset count, and safe-disable feasibility.

| Factor | Evaluation question |
|---|---|
| Exposure | Is the management interface reachable from the Internet or user networks? |
| Privilege | Does the account hold admin/root or security-configuration rights? |
| Credential | Is the default credential public or shared? |
| Reuse | How many assets share the same account/secret? |
| Dependency | Do services or recovery paths depend on it? |
| State | Is the account active and over which protocols can it log in? |
| Ownership | Does it have an owner and review date? |
| Detection | Are logins and re-enablements alerted? |
| Recovery | Are named admin/break-glass accounts tested? |
| Lifecycle | Do upgrades/resets re-enable the account? |

High-priority cases:

- Default accounts with admin rights and public management interfaces.
- Default credentials shared across multiple devices.
- Unowned accounts or accounts lacking login audits.
- Demo/sample accounts active in production.
- Service accounts with interactive login and broad privileges.
- Disabled accounts that automation can re-enable.
- Lacking alternate recovery paths prior to disablement.
- Vendor/support accounts without expiry or approval.

Trackable metrics:

| Metric | Meaning |
|---|---|
| Percentage of assets with default account inventory | Measures coverage |
| Percentage of default/demo accounts disabled | Measures remediation |
| Active high-privilege default accounts | Tracks exposure |
| Assets sharing default credentials | Measures credential reuse |
| Retained accounts with owner and exception | Measures governance |
| Percentage of named admins with MFA | Measures admin access hardening |
| Successful default account logins | Detects abuse |
| Accounts self-reenabling post-upgrade/reset | Detects configuration drift |
| Time to disable/rotate post-detection | Measures containment |
| Percentage of tests confirming login denial | Measures effectiveness |

Define scope, denominator, data sources, and cadence for each metric. Do not count disabled accounts alone; verify credentials, alternate login paths, and account recreation risks.

## 31. Practical example: default administrator on a network appliance

A branch firewall was deployed from a vendor template. The device includes a default admin account whose initial password is shared across devices of the same model, and the management UI is reachable from the user network. Operations created a named admin account yet left the factory account active "as a backup."

| Observation | Risk | Handling |
|---|---|---|
| Factory account still active | Attackers can try well-known credentials | Disable per vendor guidance |
| Initial password shared | Single leak compromises multiple devices | Rotate per device individually |
| Management UI on user network | Increases reachability | Move to management network |
| No tested break-glass | Lockout risk on disable | Test emergency recovery first |
| Upgrade may restore account | Unsustainable remediation | Check template/firmware and alert on drift |

The team verified named admins, console recovery, and break-glass operation; then disabled the factory account, rotated credentials, restricted the management UI to the management network, and added alerts for re-enablement. Post-reboot/upgrade testing confirmed the account stayed disabled and operations functioned normally.

This example shows disabling default accounts must pair with credential rotation, network restrictions, recovery readiness, and post-upgrade verification.

## 32. Common mistakes

- **Only changing the default password:** the account remains and can be brute-forced or abused.
- **Only renaming the account:** UIDs, keys, or legacy login paths can still work.
- **Disabling all built-in accounts:** can break OS functions or recovery.
- **Ignoring dependencies:** disrupts backups, monitoring, or automation.
- **Fixing only running instances:** images/templates recreate the account.
- **Using one new password for all devices:** preserves credential reuse.
- **Keeping shared admins for convenience:** loses attribution and complicates revocation.
- **Not checking factory resets/upgrades:** default accounts can reappear.
- **Equating disabled accounts with revoked credentials:** old sessions/keys/tokens may still work.
- **Ignoring vendor/support accounts:** external access persists unreviewed.
- **Ignoring local consoles:** network rules do not block physical access paths.
- **Lacking break-glass alternatives:** disabling can lock out administration.

## 33. Default account management checklist

- [ ] Inventoried default, demo, sample, bootstrap, and vendor accounts across assets.
- [ ] Classified accounts as default, built-in, service, emergency, or vendor.
- [ ] Verified owner, purpose, privileges, and dependencies.
- [ ] Disabled or deleted unnecessary default/demo accounts per vendor guidance.
- [ ] Rotated default credentials uniquely on retained accounts.
- [ ] Revoked old sessions, tokens, keys, and credentials as needed.
- [ ] Named administrators have owners, MFA, and least privilege.
- [ ] Service accounts lack interactive login when unneeded.
- [ ] Management interfaces are restricted to appropriate networks.
- [ ] Audited cloud, OS, databases, appliances, SaaS, containers, and IoT.
- [ ] Images/templates/installers do not recreate default accounts.
- [ ] Kubernetes default service accounts and RBAC are reviewed.
- [ ] Break-glass/recovery paths were tested before disabling.
- [ ] Vendor/support access has approval, scope, expiry, and auditing.
- [ ] Exceptions have owner, compensating controls, and review date.
- [ ] Monitoring detects anomalous logins or re-enablements.
- [ ] Audits log actor, account, asset, change, and outcome.
- [ ] Tests confirm accounts cannot log in via relevant paths.
- [ ] Reboots, redeploys, resets, and upgrades do not re-enable accounts.
- [ ] Incident response covers credential reuse and related assets.
- [ ] Inventory maintains evidence, review dates, and lifecycle status.

Disabling default accounts eliminates predictable entry points and shared credentials. When organizations properly inventory account types, verify dependencies, disable unnecessary accounts, rotate retained credentials, protect recovery paths, and test after deployments or upgrades, the login surface shrinks while operations remain traceable and safely recoverable.
