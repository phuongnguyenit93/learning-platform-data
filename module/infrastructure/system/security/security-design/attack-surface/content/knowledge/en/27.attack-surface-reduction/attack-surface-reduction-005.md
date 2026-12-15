# Close unused management path

## Learning objectives

After this lesson, you will be able to:

- Explain management paths and distinguish the management plane from the business data plane.
- Inventory endpoints, ports, protocols, accounts, routes, and tools capable of administering the system.
- Identify management paths that lack an owner, lack a purpose, or are no longer used.
- Assess dependencies and operational risks before closing a management path.
- Plan safe disablement/decommissioning across network, identity, DNS, certificate, secret, and application layers.
- Revoke associated permissions, credentials, trust relationships, and access grants.
- Maintain break-glass and recovery capabilities without leaving overly broad permanent management paths.
- Verify no alternate routes, listeners, accounts, or automation continue using closed paths.
- Monitor for configuration drift, shadow management paths, and changes that cause old paths to reappear.
- Record evidence, rollback conditions, and owners for closing management paths.

## 1. What is a management path?

A **management path** is an access path that allows a human or workload to administer, configure, monitor, deploy, recover, or alter the state of a system. This path may traverse an admin API, remote shell, VPN, bastion, cloud console, Kubernetes API, hypervisor console, database management interface, CI/CD controller, backup console, or out-of-band management network.

Management paths typically hold higher privileges than the data plane. If exposed or abused, an attacker can alter configurations, create credentials, deploy code, disable logging, read data, or take control across multiple workloads.

**Close unused management path** is the process of identifying and disabling management paths that are no longer needed, after verifying dependencies and ensuring an approved operational/recovery alternative remains available. Closing unused paths reduces the attack surface, removes hard-to-monitor entry points, and reduces the chance of attackers using an old interface as a pivot point.

### 1.1. Why are management paths especially sensitive?

- Can grant permissions to modify configurations or identities.
- Can access multiple assets simultaneously.
- Often hold privileged credentials, certificates, or roles.
- May bypass certain controls intended for user-facing applications.
- Sometimes receive low usage and therefore lack monitoring.
- Can persist long after a project or vendor engagement ends.
- Can be opened temporarily and forgotten.

### 1.2. Unused does not mean safe

A rarely used endpoint can still be discovered and called by an attacker. An account without recent logins may still hold valid tokens or keys. A port with no traffic for a week might only be used for monthly maintenance. Verify purpose, owner, dependencies, and lifecycle before concluding a path is unused.

## 2. Management plane vs. data plane

Distinguishing the management plane from the data plane helps identify the proper scope to close.

| Plane | Purpose | Examples |
|---|---|---|
| Management plane | Administration, configuration, and control | Admin API, SSH, cloud console, K8s API |
| Data plane | Processing business traffic | Public API, application service, database queries |
| Control/automation plane | Automating changes and deployments | CI/CD, IaC runner, deployment controller |
| Observability plane | Collecting and investigating telemetry | Monitoring console, log search, tracing UI |
| Recovery plane | Backup, restore, and emergency access | Backup console, DR interface, break-glass |

A single component may serve multiple roles. For example, a monitoring agent might both ship telemetry and expose a remote management interface. Inventories must separate these functions and their respective permissions.

### 2.1. Management paths are more than administrative ports

A management path can be:

- HTTPS admin endpoints.
- SSH/RDP or remote desktop gateways.
- VPNs, bastions, or zero-trust access proxies.
- Cloud provider consoles and APIs.
- Kubernetes APIs, dashboards, and admission controllers.
- Database admin endpoints.
- Hypervisor/BMC/IPMI/serial consoles.
- CI/CD runners, artifact registries, and deployment APIs.
- Backup, storage, and key management consoles.
- Vendor support tunnels or remote agents.

### 2.2. Internal does not mean necessary

An endpoint reachable only from a private network is still part of the attack surface. If it lacks an owner or purpose, keeping it can create a pivot path once an internal workload is compromised.

### 2.3. Management paths and service identities

An automation service may have no UI yet still hold administrative privileges. Scheduled jobs, service principals, deployment bots, and integration credentials must also be inventoried as management paths.

## 3. Inventorying management paths

You cannot close a management path if you do not know where it exists and who uses it.

### 3.1. Inventory sources

- Approved network scans and port/service inventories.
- Cloud asset/configuration inventories.
- API gateway and load balancer routes.
- Firewalls, security groups, network ACLs, and VPN policies.
- DNS zones, certificate inventories, and service discovery.
- Identity providers, IAM roles, service principals, and local accounts.
- Kubernetes ingresses, services, API servers, and RBAC.
- CI/CD workflows, runners, and deployment controllers.
- Monitoring, backup, hypervisor, and out-of-band consoles.
- Vendor integrations, support tunnels, and remote access agents.

### 3.2. Minimum required fields

For each management path, record:

- Path ID and owner.
- Asset, environment, account, region, and network zone.
- Endpoint, IP/DNS, port, protocol, and route.
- Principal, authentication method, and privileges.
- Business/operational purpose.
- Users, teams, automation, and vendor consumers.
- Last successful use and expected schedule.
- Dependencies, monitoring, and incident runbooks.
- Approval, expiry, and decommission status.

### 3.3. Runtime discovery

Reconcile IaC/source code with runtime state. A firewall rule may be created manually; an endpoint may be toggled by a feature flag; a vendor tunnel may be configured outside the repository. Do not rely solely on code searches or architecture diagrams.

### 3.4. Shadow management paths

Look for team-created interfaces, temporary bastions, debug ports, legacy VPNs, local admin accounts, unmanaged agents, and vendor tools. Shadow paths typically lack owners, logging, and review processes.

## 4. Classifying exposure and privilege levels

Not all management paths carry the same risk.

### 4.1. Exposure

- Public Internet.
- Partner/vendor network.
- Corporate network.
- Private application subnet.
- Dedicated management network.
- Local console or out-of-band network.
- Workload-to-workload management API.

### 4.2. Privilege

- Read-only status.
- Operational restart/scale.
- Configuration changes.
- Deployment/release.
- Identity and access administration.
- Network/security policy administration.
- Key/secret management.
- Backup/restore and data export.
- Hypervisor/host/root access.

### 4.3. Risk context

Evaluate asset criticality, privilege, public exposure, authentication strength, monitoring, usage frequency, and blast radius. A rarely used management path with root privileges on production still requires priority review.

### 4.4. Risk classification

Paths can be ranked critical, high, medium, or low per policy. Public paths with high privilege, no owner, and no MFA usually require prompt handling. Do not use low access frequency as the sole criterion for closure.

## 5. Determining whether a path is truly unused

Determination requires combining owner confirmation and telemetry.

### 5.1. Signs of being unused

- No remaining service or team owner.
- Project, vendor, or environment has been retired.
- DNS/routes point to decommissioned assets.
- Credentials have no remaining valid consumers.
- No traffic across multiple operational cycles.
- Automation has been replaced.
- Endpoint has migrated to another control plane.
- Contract/support agreement has ended.

### 5.2. Checking long cycles

A path may be used only during patching, DR tests, quarterly maintenance, or emergencies. Observation must span full operational cycles and schedules. Consult the owner about rare use cases before disabling.

### 5.3. Verifying consumers

Inspect logs, connections, authentication events, scheduled jobs, scripts, monitoring probes, and vendor access. Consumers may not show up in traffic dashboards if they use private paths or indirectly invoked credentials.

### 5.4. Absence of telemetry does not prove non-use

If logs are missing, flows are uninstrumented, or clocks are unsynchronized, absence of evidence is not evidence of absence. Add monitoring or confirm with owners and dependencies before closing.

## 6. Dependency mapping before decommissioning

A single management path may serve multiple valid workflows.

### 6.1. Dependencies to check

- Deployment and rollback.
- Monitoring/health checks.
- Backup and restore.
- Patching/updates and vulnerability remediation.
- Incident response and forensic access.
- Database maintenance.
- Certificate/key rotation.
- Vendor support and license management.
- Disaster recovery and business continuity.
- Compliance evidence and auditing.

### 6.2. Dependency graph

~~~text
Operator / Automation
        |
        v
VPN / Bastion / Access proxy
        |
        v
Management endpoint
        |
   +----+-----+
   |          |
   v          v
Config API   Deployment controller
   |          |
   v          v
Production assets / workloads
~~~

If a path is used by multiple consumers, identify every consumer and replacement option before disabling.

### 6.3. Alternate paths

Verify replacement paths are approved, have owners, and enforce adequate controls. Do not create a new, broader management path merely to replace an old one.

### 6.4. Dependency owners

Each consumer must confirm migration or retirement. If no owner exists, escalate to the service owner or risk owner per policy.

## 7. Ownership, approval, and decommission records

Closing a management path is an operational change that can impact availability and recovery.

### 7.1. Owners

Identify the technical owner, service owner, security reviewer, and operations owner. For vendor paths, identify both the internal sponsor and vendor contact.

### 7.2. Approvals

Approvals should record:

- Path ID and asset.
- Reason for closure.
- Consumers and dependencies checked.
- Disablement timestamp.
- Expected impact.
- Rollback conditions.
- Remaining emergency access.
- Approver and change reference.

### 7.3. Change windows

Select low-impact timing avoiding overlaps with deployments, maintenance, or DR tests. In production, canary disablement or staged rollouts may be required.

### 7.4. Decommission evidence

Save before/after configurations, firewall diffs, IAM changes, DNS/certificate updates, test results, and owner confirmations. Evidence must be sufficient to prove the path is closed and no valid consumers were disrupted.

## 8. Process for closing a management path

A controlled process helps avoid accidental closures or leftover credentials.

### 8.1. Steps

1. Identify the exact path and asset.
2. Verify owner, purpose, and consumers.
3. Check usage across full operational cycles.
4. Build the dependency map and alternate access plan.
5. Identify associated credentials, roles, certificates, and secrets.
6. Prepare change record, approvals, and rollback conditions.
7. Disable the path at the appropriate layers step-by-step.
8. Revoke unnecessary access grants and credentials.
9. Remove old routes/DNS/ports/agents/configurations.
10. Verify valid consumers and business workflows.
11. Verify no listeners or alternate paths remain.
12. Monitor telemetry post-decommission.
13. Update the inventory and decommission record.

### 8.2. Disable first, delete later

When possible, disable or deny the path first to observe impact. After confirming stability, delete unneeded configurations, credentials, and resources. Some secrets must be revoked immediately if compromise is suspected.

### 8.3. Atomicity and sequencing

Do not delete DNS before checking dependencies; do not revoke shared certificates before splitting consumers. Sequence steps according to dependencies and use a change plan to avoid half-closed, half-open states.

### 8.4. Close all layers

A path may span DNS, gateways, firewalls, IAM, service listeners, and credentials. Closing only one layer can leave access open via direct IP or another account. Verify every related layer.

## 9. Closing network routes, ports, and listeners

Network controls are often the first visible layer, though not the only layer.

### 9.1. Firewalls and security groups

Delete or narrow rules only after confirming source/destination/port and consumers. Avoid wildcard rules or temporary rules without expiries. Check both ingress and egress.

### 9.2. VPNs and bastions

Remove unneeded routes, group memberships, peers, client profiles, and access policies. Verify other tunnels or bastions do not grant equivalent access.

### 9.3. Listeners and services

Shut down unneeded services, ports, admin consoles, or management interfaces on hosts/containers. Check process supervisors, sidecars, host networks, and port mappings to ensure listeners do not restart automatically.

### 9.4. Load balancers and gateways

Remove routes, target groups, listeners, health checks, and backend mappings. Verify no direct backend access bypasses the gateway.

### 9.5. Network verification

Use approved configuration reviews and connectivity tests to confirm sources can no longer connect. Test from relevant network zones, not only from an administrator's workstation.

## 10. Revoking identities, roles, and credentials

Closing a network path while leaving credentials active can preserve another access route.

### 10.1. Identity inventory

Locate related users, local accounts, service principals, API keys, SSH keys, certificates, robot accounts, tokens, and vendor identities.

### 10.2. Access grants

Remove unneeded group memberships, IAM roles, RBAC bindings, database grants, sudo rules, resource policies, and delegated permissions.

### 10.3. Credential revocation

Revoke tokens, API keys, SSH certificates, client certificates, and passwords per lifecycle policy. If a credential is shared with other consumers, rotate and migrate consumers before revoking.

### 10.4. Federation and trust

Remove retired trust relationships, OIDC/SAML integrations, cross-account role trusts, or client registrations. Verify whether audiences, subjects, and redirect URIs remain accepted elsewhere.

### 10.5. Sessions and caches

Revoke sessions/refresh tokens, clear credential caches, and check token lifetimes. Removing an access grant does not necessarily invalidate already-issued tokens immediately.

## 11. DNS, certificate, secret, and configuration cleanup

Old references can keep a management path alive.

### 11.1. DNS

Delete or update records, aliases, private zones, and service discovery entries. Check TTLs, caches, and split-horizon DNS. Never leave old hostnames pointing to resources reusable by external parties.

### 11.2. Certificates

Revoke or expire unused certificates per policy. Remove trust anchors, client certificate mappings, and certificate automation. Avoid revoking shared certificates before identifying all consumers.

### 11.3. Secrets and keys

Remove secret references, rotate shared credentials, and revoke unneeded keys. Check secret manager versions, CI variables, local configs, and backups.

### 11.4. Configuration

Remove feature flags, environment variables, IaC resources, deployment manifests, and legacy automation scripts. Do not disable manually only if IaC will recreate them on the next deploy.

### 11.5. Certificate/secret reuse

One credential may serve multiple paths. Before deleting, identify all consumers. If the credential was exposed, prioritize revoking/rotating and handling consumers per incident procedures.

## 12. Cloud, container, and Kubernetes management paths

Management interfaces in cloud-native environments can be distributed across multiple control planes.

### 12.1. Cloud console/API

Review accounts, roles, access keys, federation, service principals, support access, and management endpoints. Remove unowned permissions and restrict root/admin access.

### 12.2. Kubernetes

Check API server exposure, dashboards, kubeconfigs, service accounts, RBAC bindings, admission webhooks, node SSH, and management ports. Remove unused bindings or endpoints; verify automation and operators have migrated to approved paths.

### 12.3. Container platforms

Disable unnecessary debug endpoints, remote shells, Docker/container runtime sockets, and management ports. Never mount the host socket into workloads merely for convenience.

### 12.4. IaC and GitOps

Update configuration sources so resources are not recreated. Review plans/diffs before applying. Check for post-deployment drift and record change evidence.

### 12.5. Cloud resource policies

Inspect resource-based policies, bucket policies, KMS key policies, peering, private endpoints, and cross-account trusts. Remove old principals or routes at both source and destination.

## 13. Legacy, debug, and vendor management paths

Legacy paths frequently exist outside standard processes.

### 13.1. Legacy interfaces

Identify superseded protocols, API versions, admin consoles, and remote access methods. Verify active clients before disabling.

### 13.2. Debug and diagnostics

Disable debug ports, profilers, actuator endpoints, test consoles, verbose diagnostics, and temporary support interfaces in production. If needed, restrict to private access and time-bound windows.

### 13.3. Vendor support tunnels

Identify vendor accounts, remote agents, VPN tunnels, support tokens, and maintenance windows. Revoke once tickets/contracts conclude; require re-approval for future support sessions.

### 13.4. Out-of-band management

BMC, IPMI, serial consoles, and hypervisor consoles can operate independently of the data-plane network. Inspect dedicated networks, local accounts, firmware, and credentials. Do not skip them simply because they are not routed over the application network.

### 13.5. Shadow IT

Locate team-deployed tools, unmanaged remote access, and shared administrator accounts. Bring them into inventory and assign owners before closing.

## 14. Maintaining break-glass and business continuity

Closing legacy management paths does not mean eliminating all emergency access capabilities.

### 14.1. Emergency access paths

Maintain an approved break-glass option with dedicated identities, MFA, narrow scope, expiry, alerts, and post-use review. Do not keep multiple unowned emergency paths.

### 14.2. Separation

Separate emergency credentials from daily operational credentials. Protect storage, custody, rotation, and usage procedures.

### 14.3. Recovery testing

Verify operators can recover systems via the approved path. DR/restore tests must validate identity, network, and dependencies.

### 14.4. No hidden bypasses

Break-glass must never become an unaudited secret route. Every usage requires an incident/change reference and post-event review.

### 14.5. Continuity plans

Determine who can access systems when the primary VPN, IdP, or management gateway is unavailable. Maintain an independent yet protected and periodically tested fallback.

## 15. Logging, backups, and post-closure evidence

Closing a path can affect investigative and recovery capabilities.

### 15.1. Preserve evidence

Save before/after configuration snapshots, access logs, owner approvals, identity grants, and test results. Do not store plaintext secrets in change records.

### 15.2. Backup and restore

Check backup consoles, restore roles, and snapshot access. A management path unused in normal production may still be needed during recovery; if so, keep a dedicated controlled path rather than an always-open route.

### 15.3. Log access

Remove unnecessary access permissions to log/monitoring consoles. Preserve log retention and integrity for auditing or incident response.

### 15.4. Deletion and retention

Delete configurations/credentials per policy while retaining required evidence under legal hold and retention rules. Document whether resources were deleted, disabled, or retained for recovery.

## 16. Monitoring and detecting management paths returning

Closed paths can reappear via IaC, vendor changes, or old credentials.

### 16.1. Signals

- Old ports/listeners or routes reappearing.
- DNS records or certificates recreated.
- Old roles, groups, or service principals granted permissions.
- New VPN peers, bastion hosts, or remote agents.
- Cloud security groups reopening management ports.
- New Kubernetes services/ingresses or RBAC bindings.
- Access attempts to decommissioned endpoints.
- Vendor tunnels or support accounts activated.

### 16.2. Drift detection

Compare runtime state against baselines and IaC. Alert when routes, roles, listeners, or trust relationships exceed policy. Every exception requires an owner and expiry.

### 16.3. Usage reviews

Periodically review remaining approved management paths. Confirm owner, purpose, consumers, privileges, and last-use evidence.

### 16.4. Alert quality

Correlate network, identity, and configuration events. A newly opened port combined with a role assignment may be more significant than either alert alone.

## 17. Decommission testing and verification

A path is considered closed only when evidence shows access paths are removed and valid consumers continue working.

### 17.1. Technical checks

- Routes, listeners, and ports are disabled/removed.
- Gateways/load balancers have no remaining backend routes.
- Firewalls/security groups/ACLs are updated.
- DNS/service discovery no longer holds old endpoints.
- Identities, roles, tokens, and certificates are revoked or migrated.
- IaC/GitOps does not recreate resources.
- Vendor tunnels/agents are shut down.
- Break-glass and recovery paths continue functioning per policy.

### 17.2. Consumer checks

Verify deployments, monitoring, backups, patching, incident response, and vendor support are uninterrupted. Observe across sufficient operational cycles.

### 17.3. Testing from proper boundaries

Test from relevant network zones, principals, and environments. Confirming unreachability from a host lacking a route does not prove all other principals are blocked.

### 17.4. Evidence

Save test cases, timestamps, source principals, destinations, expected/actual results, configuration diffs, and owner sign-offs. Do not use a single screenshot as sole proof when multi-layer verification is needed.

## 18. Rollback and handling decommission incidents

A management path might be closed mistakenly or a dependency missed.

### 18.1. Rollback conditions

Predefine rollback conditions such as lost monitoring, failed backup/restore, blocked deployments, or inaccessible incident response. Do not roll back merely because a legacy client has not migrated without verifying owner and necessity.

### 18.2. Controlled rollback

Restore the minimum required route or permission, restricting source, principal, and duration. Record approval, alerts, and expiry. Never re-enable the entire broad legacy rule.

### 18.3. Troubleshooting

Check DNS caches, stale tokens, certificate chains, proxy routes, service discovery, and policy propagation before reopening a path. Failures may stem from un-updated clients rather than a need to restore broad management access.

### 18.4. Post-change review

Identify missed dependencies, update the inventory, revise the migration plan, and reschedule decommissioning. Never allow a rollback to become a permanent state without an expiry.

## 19. Scoped testing for closing unused management paths

Testing must specify the path ID, asset, environment, source zone, principal, consumers, and change window. Do not scan or attempt access against systems outside the approved scope.

| Category | Case to verify | Expected outcome |
|---|---|---|
| Inventory | Management interface absent from source map | Discovered and assigned an owner |
| Usage | Zero traffic over a short period | Not concluded unused before sufficient cycles |
| Dependencies | Backups/deploys using old path | Migration or replacement recovery path exists |
| Network | Port/route closed | Out-of-scope sources cannot connect |
| Gateway | Direct backend access | Cannot bypass gateway |
| Identity | Legacy roles/accounts | Permissions revoked or migrated |
| Tokens | Old tokens still valid | Rejected per revocation/lifetime policy |
| DNS | Legacy hostnames | No longer point to management endpoints |
| Certificates | Legacy certificates | No longer trusted if retired |
| IaC | Stack redeployed | Path is not recreated |
| Kubernetes | Legacy RBAC/service/ingress | Removed or restricted per policy |
| Vendor | Expired support tunnel | Can no longer connect |
| Break-glass | Emergency access | Functions with auditing and narrow scope |
| Recovery | DR/restore workflows | Executable via approved paths |
| Monitoring | Old path reappears | Drift alert triggers |
| Rollback | Valid consumer impacted | Minimal restoration with expiry and audit |

### 19.1. Post-change testing

Re-evaluate when:

- Changing VPN, bastion, gateway, or remote access providers.
- Changing cloud accounts, network zones, or management subnets.
- Changing IAM/RBAC, federation, or break-glass setups.
- Changing CI/CD, backup, monitoring, or DR tooling.
- Adding vendors or support integrations.
- Changing DNS, certificates, or secrets.
- Changing IaC/GitOps modules or policies.
- Incidents occur or new management paths are discovered.

Attach path ID, asset, owner, consumers, configuration evidence, test results, and decommission status to every finding.

## 20. Example: closing legacy SSH management paths after migrating to an access gateway

An operations team previously used direct SSH over VPN to multiple VMs. The organization migrated to an access gateway with MFA, session recording, and identity-based authorization. Legacy firewall rules, SSH keys, and local accounts still remained.

### 20.1. Risky design

- SSH port remains open from the entire corporate VPN.
- Shared local admin accounts.
- Public/private DNS retains old records.
- SSH keys present in home directories and automation.
- Backup agents and monitoring probes still use SSH.
- IaC still declares legacy firewall rules.
- No alerts for direct SSH.

### 20.2. Decommission plan

1. Inventory VMs, SSH routes, accounts, keys, and consumers.
2. Confirm monitoring, backups, patching, and incident response support the gateway.
3. Migrate automation to approved workload identities/agents.
4. Test the access gateway with operators and emergency workflows.
5. Disable direct SSH rules in canary groups.
6. Monitor failed connections and business/operations signals.
7. Revoke unneeded shared keys/local accounts.
8. Delete DNS/routes and update IaC.
9. Retest from VPN, application subnets, and external zones.
10. Keep a dedicated break-glass console with approvals, MFA, and auditing.
11. Update inventory, runbooks, and decommission evidence.

### 20.3. Reference flow

~~~text
Operator
   |
   v
Identity provider + MFA
   |
   v
Approved access gateway
   |
   v
Scoped session / target authorization
   |
   v
Managed VM
~~~

Legacy direct SSH routes are disabled after verifying all consumers have migrated. An emergency console is retained separately per policy.

### 20.4. Post-closure verification

- No firewall rules remain for direct SSH from the broad VPN.
- No unnecessary local/shared credentials remain.
- IaC does not recreate legacy rules.
- Monitoring and backups operate through new paths.
- Gateway logs actor, target, session, and result.
- Break-glass access is tested and audited.

## 21. Common mistakes

- **Closing based on short-term traffic:** misses long-cycle maintenance or DR paths.
- **Only closing the firewall:** credentials, DNS, listeners, or other routes remain.
- **Ignoring IaC:** subsequent deployments recreate old paths.
- **Retaining shared admin credentials:** the network path is closed while credentials remain usable elsewhere.
- **Failing to inventory vendor access:** support tunnels and remote agents are overlooked.
- **Deleting DNS before checking consumers:** automation breaks or hostnames get reused.
- **Revoking shared certificates:** disrupts unrelated services.
- **Lacking break-glass:** incident response or recovery becomes impossible.
- **Unaudited break-glass:** creates a secret administrative path.
- **Ignoring direct backend access:** the gateway is protected yet backends remain reachable.
- **Ignoring out-of-band interfaces:** BMCs/consoles remain open.
- **Not monitoring drift:** old rules or roles reappear.
- **No rollback conditions:** operational incidents lead to reopening broad rules.
- **Not saving evidence:** inability to prove the path was closed.
- **Not updating inventory:** other teams continue using or recreating old paths.

## 22. Checklist for reviewing closed unused management paths

- [ ] Management paths are inventoried by endpoint, port, protocol, asset, and owner.
- [ ] Management plane, data plane, automation, and recovery planes are distinguished.
- [ ] Exposure, privilege, and business criticality are assessed.
- [ ] Usage is observed across full operational cycles.
- [ ] Consumers, dependencies, and vendor access are identified.
- [ ] Alternate paths are approved and tested.
- [ ] Decommissioning has owner, approval, change window, and rollback conditions.
- [ ] Network routes, firewalls, listeners, gateways, and direct backend access are addressed.
- [ ] VPNs, bastions, peering, and out-of-band paths are reviewed.
- [ ] Users, service principals, local accounts, roles, and RBAC bindings are revoked/migrated.
- [ ] Tokens, keys, certificates, and federation trusts are handled.
- [ ] Legacy DNS, service discovery, secrets, and configurations are updated.
- [ ] IaC/GitOps does not recreate closed management paths.
- [ ] Cloud/Kubernetes/vendor/debug interfaces are inspected.
- [ ] Break-glass and recovery paths remain available per policy.
- [ ] Backups, monitoring, patching, and incident response are uninterrupted.
- [ ] Logs, evidence, and decommission records are saved.
- [ ] Tests from proper network zones and principals confirm the path is unreachable.
- [ ] No uninventoried alternate credentials or routes exist.
- [ ] Drift detection alerts if closed paths reappear.
- [ ] Rollback reopens minimal scope only, with expiry and audit.
- [ ] Inventory and runbooks are updated post-decommission.
- [ ] Testing is performed within approved scope and post-change.

## Conclusion

Closing unneeded management paths directly reduces the attack surface by eliminating high-privilege routes that no longer serve a clear purpose. The process must start with inventory and usage evidence, verify dependencies, owners, and recovery requirements, and then synchronously close network routes, listeners, identities, credentials, DNS, certificates, and IaC configurations. Break-glass access must be maintained separately with defined scope, expiry, and auditing. Post-decommission, test from proper boundaries, confirm valid automation continues running, and monitor for drift so old paths do not return. Maintaining evidence and ownership removes unnecessary entry points while preserving operational and recovery capabilities.
