# Configuration Backups and Backup Protection

## 1. Role of Backups in Network Device and Service Hardening

**Configuration backup** is the process of preserving configuration state usable for comparison, restoration, or rebuilding network devices and services after operator errors, failed updates, hardware failures, compromises, or loss of management infrastructure. Within the **Network Device and Service Hardening** chapter of the **SECURITY_NETWORK_SECURITY** module, backups serve as a defensive layer that sustains and restores network segmentation, firewalls, VPNs, IDS/IPS, DNS, wireless networks, and cloud environments.

For example, a firewall ACL change might block application VLANs from reaching internal DNS. With a pre-change configuration copy, version metadata, and a verified restore procedure, operations can pinpoint the offending change and restore the intended policy. Conversely, configuration files left in an uncontrolled shared folder can expose credentials, VPN pre-shared keys, hostnames, internal IPs, and network topology. That backup itself then becomes a high-value target for attackers.

Two objectives must be satisfied simultaneously:

1. **Recoverability:** having complete, point-in-time, platform-compatible versions verified to be usable.
2. **Backup protection:** safeguarding confidentiality, integrity, and availability of backup data, especially against operational mistakes or compromised administrative accounts.

Backups do not replace baseline configs, change management, drift monitoring, authorization controls, or disaster recovery plans. They form one part of defense and incident response.

After this lesson, learners should be able to identify which data must be backed up, design backup lifecycles, choose secure storage techniques, verify integrity, run restore tests, and evaluate risks when backing up network device configurations.

## 2. Distinguishing Active, Saved, and Auxiliary Configuration Data

On network devices, terms like **running configuration**, **startup configuration**, **candidate configuration**, **committed configuration**, or **configuration database** can carry different meanings depending on the vendor.

| Data Type | Content | Why It Matters |
| --- | --- | --- |
| **Running/active config** | Configuration currently enforced at capture time | May contain changes not yet saved for reboot persistence |
| **Startup/saved config** | Configuration loaded by the device on boot, platform-dependent | May differ from active config and reintroduce bugs after reboot |
| **Candidate config** | Staged changes awaiting commit | Useful for reviewing pending changes |
| **Committed version** | Confirmed/applied device revision | Aids rollback where supported by platform |
| **Configuration as Code / IaC** | Desired config in Git, templates, or management tools | Does not prove live device state matches desired intent |
| **Secret/PKI dependencies** | Certificates, private keys, PSKs, service accounts, secret references | May be stored separately or omitted from exports |
| **Software and system state** | Firmware, OS image, licenses, modules, plugins, packages | May be mandatory prerequisites for a restore to work |
| **Runtime/session state** | NAT sessions, ARP, dynamic routes, VPN SAs, HA state | Usually cannot be restored from config files alone |

Never assume every device's config export captures all components. A device may store local users in a separate database, keep certificates/private keys in a dedicated store, or omit secrets in a re-importable form. Explicitly document **what is inside the file**, **what depends on external services**, and **what must be regenerated during recovery**.

### 2.1. Scope of Devices and Services to Back Up

| System | Critical Objects | Risk If Missing |
| --- | --- | --- |
| Router / switch | VLANs, VRFs, routes, routing policies, ACLs, interfaces, SNMP/AAA settings | Loss of segmentation, outage, or reduced visibility |
| Firewall / NGFW | Zones, objects, rules, NAT, IPS profiles, URL filtering, identity integrations | Security policy lost or mis-restored |
| VPN gateway | Tunnels, peers, proposals, routes, certificate refs, identity policies | Branches or remote users lose connectivity |
| DNS / DHCP | Zones, forwarders, resolver policies, leases/configs, DNSSEC dependencies | Incorrect name resolution or IP allocation |
| WAF / load balancer | Listeners, TLS profiles, VIPs, backends, health checks, WAF rules | Services misrouted or unprotected |
| IDS/IPS / NDR | Sensor settings, rulesets, tuning, exceptions, forwarding configs | Loss of detection or excessive false alerts |
| Wi-Fi controller / NAC | SSIDs, VLAN mappings, RADIUS, 802.1X, certificates, and policies | Clients fail authentication or land in wrong zones |
| Cloud networking | Route tables, security groups/NSGs, NACLs, gateways, LBs, policies/IaC | Loss of defensive architecture and cross-zone paths |
| Kubernetes / service mesh | NetworkPolicies, Ingress, Gateway API, CNI configs, mesh auth policies | Out-of-scope workload communication |
| Management systems | Inventory, AAA, automation templates, backup tool configs, CA/PKI metadata | Unable to manage or consistently rebuild |

**Do not dump every secret into one shared config file for restore convenience.** Determine which secrets can be reissued or injected from a separate secret vault versus which must be preserved to restore data or identity, then apply matching protection policies.

## 3. Threat Model for Configuration Backups

A configuration backup can be **stolen, altered, deleted, replaced, or rendered unrecoverable**. Common attack paths and failures include:

| Risk | Impact | Primary Control |
| --- | --- | --- |
| Compromised backup account, token, or SSH key | Reads system-wide configs, potentially accesses devices | Least privilege, MFA for admin, secret manager, rotation |
| Backup content leakage | Exposes topology, ACLs, private keys, or credentials | Encryption, access control, secret minimization |
| Backup deletion/tampering via hijacked admin account | Loss of recovery points or injected malicious configs | Immutable/offline copies, separate write and delete rights, audit |
| Backup contains bad changes or backdoors | Restore repeats outages or compromises | Versioning, diff reviews, selecting clean points |
| Stored only on source device | Lost alongside device on hardware failure | Independent off-device copies |
| Stale backups | Restore reverts legitimate policy updates | Scheduled backups and backups after major changes |
| Export missing certificates or licenses | File exists but services fail to start | Dependency inventory and restore testing |
| Unable to decrypt when needed | Keys resided on lost system or were revoked | KMS/escrow and decryption drills |
| Overly broad backup account scope | One breach exposes multiple zones | Segment repositories and roles by sensitivity |
| Logs or Git accidentally record secrets | Exposure even if backups are encrypted | Redaction, secret scanning, ban raw file commits |

**Confidentiality, integrity, and availability** must be evaluated independently. Encryption protects confidentiality while keys remain safe, yet does not prevent deletion. A hash can detect byte changes when compared against a trusted reference, yet does not prevent tampering if an attacker can modify both the file and the hash.

## 4. Backup Policy: Timing, Frequency, and Recovery Objectives

### 4.1. Scheduled and Event-Driven Backups

Combine two triggers:

- **Periodic:** e.g., daily for frequently modified devices, weekly for stable gear; frequency depends on risk and recovery needs.
- **Change-driven:** capture **before and after** every approved major change; tag with change ticket and operator.
- **Lifecycle-driven:** after new deployments, firmware upgrades, platform migrations, PKI/AAA changes, topology shifts, failovers, or before recovery drills.
- **Incident-driven:** preserve current config snapshots and logs during investigations, without treating a potentially tampered snapshot as a clean restore baseline.

Capture active/saved configs in line with how the vendor manages commits. If a change applies only to running config without being saved, clearly flag the discrepancy. Capturing both states may be necessary.

### 4.2. Configuration RPO and RTO

**RPO (Recovery Point Objective)** is the maximum acceptable loss of configuration changes measured backward to the recovery point. **RTO (Recovery Time Objective)** is the target duration for restoring service to defined operating levels.

For example, if firewall policies change several times daily and RPO requires losing no approved changes, nightly scheduled backups are insufficient; export after every successful commit. If a VPN gateway RTO is 30 minutes yet locating decryption keys and certificates takes hours, the plan fails its target.

RPO/RTO must be agreed upon per **business service** and its dependencies rather than applying one uniform value to every switch, firewall, and DNS server.

### 4.3. Retention and Versioning

Policies must specify retention periods for recent copies, weekly/monthly snapshots, pre-major-change snapshots, and incident-related snapshots. Distinguish **operational retention** from **legal hold/investigation** where applicable. Versions must carry UTC timestamps, asset IDs, and state types—avoid vague names like `latest-config.txt` overwritten repeatedly.

A newer backup file does not automatically justify deleting older versions: retain enough restore points to roll back before a faulty change discovered late.

## 5. Resilient Backup Storage Architecture

Reference **3-2-1** rule: three copies of data (including production), across two media types or independent fault domains, with at least one copy off-site. The **3-2-1-1-0** variant emphasizes an additional immutable/offline copy and zero unresolved errors across backup/restore checks. These figures are a design framework and **do not automatically guarantee** security or restore success.

~~~mermaid
flowchart LR
    D[Network device / config API] -->|Authenticated management channel| C[Least-privilege collector]
    C -->|Controlled staging write| S[Restricted staging store]
    S -->|Validated and encrypted| R[Primary backup repo]
    R -->|Replication + checks| O[Off-site / separate trust domain repo]
    R -->|Object lock, WORM, or offline| I[Immutable / offline copy]
    M[KMS / HSM key store] -. Independent key management .-> R
    M -. Key recovery policy .-> O
    A[Audit and monitoring] -.-> C
    A -.-> R
    A -.-> O
~~~

A second copy placed in another folder on the **same disk, under the same delete-capable account, on the same compromised host** offers no meaningful fault-domain independence. For critical systems, separate repositories, admin accounts, encryption keys, or at minimum management/delete rights between production and backups.

### 5.1. Differences Between Immutable, Offline, and Off-Site

| Storage Method | Purpose | Limitations |
| --- | --- | --- |
| Off-site | Protects against primary-site disasters | If the same credentials are compromised, copies can still be deleted |
| Immutable / WORM | Prevents modification/deletion during retention lock | Must audit lock settings and super-admin overrides; does not stop bad configs |
| Offline/air-gapped | Limits online attacker reachability | Requires procedures to transfer data in/out and test restores |
| Versioned repository | Reverts to earlier config states | Versioning does not replace mass-deletion protection or independent backups |

Verify exact platform behavior: retention locks can be misconfigured, super-admin accounts might hold bypass rights, or replication might propagate deletions. Rehearse scenarios where **backup credentials are compromised** and **production is completely lost**.

## 6. Encryption, Transport, and Key Protection

### 6.1. Transferring Configurations Over Secure Channels

Prefer **SSH/SFTP, SCP, TLS-authenticated APIs, and secure vendor-native backup mechanisms**. Enable target identity verification: proper SSH host keys or TLS certificates, avoiding skipping host/certificate verification just to get scripts running quickly.

**TFTP, FTP, Telnet, and plaintext HTTP** can expose content or credentials across untrusted networks. If legacy devices support only unencrypted transfers, isolate them on a dedicated management network, restrict paths, plan upgrades, and never assume transit confidentiality.

Separate management paths from user paths, restrict via ACLs/security groups, and allow collector connections only to **exact addresses/ports**. Never open inbound Internet access to management interfaces for backup convenience.

### 6.2. Encryption at Rest and Key Lifecycle

Encrypt backups at rest using vetted organizational mechanisms with keys or envelope encryption managed by KMS/HSM/secret management. Determine:

- Who holds permission to **encrypt**, **decrypt**, **rotate keys**, **disable**, or **delete copies**?
- Are backup keys stored alongside files under the same read permissions?
- Can recovery occur in an isolated environment if primary-site KMS is unavailable?
- After rotating/revoking keys, can older versions still be decrypted throughout their retention period?
- Are all decryption events and key-policy changes audited and alerted?

**Never place passwords or private keys in shell arguments, console output, tickets, or source repositories.** If a config contains PSKs, password hashes, API tokens, or certificate private keys, treat the raw file as sensitive even if some characters are masked.

### 6.3. Managing Secrets Needed for Recovery

Many devices export **references** to secrets, certificates, or PKI objects rather than re-importable private keys. Runbooks must specify legitimate recovery sources: secret managers, CAs, separate PKI backups, certificate reissuance flows, and cases requiring **post-incident credential rotation**.

A system might restore firewall rules yet fail to bring up VPNs without trust chains or PSKs; verify dependencies before declaring backups complete.

## 7. Access Control, Separation of Duties, and Auditing

Apply **least privilege** across roles:

| Role | Minimum Privileges | Key Restrictions |
| --- | --- | --- |
| Collector service | Read/export device configs; write to staging | Cannot alter configs or delete immutable copies |
| Backup operator | Monitor jobs, view metadata, handle failures | No default plaintext read/full decryption rights |
| Security reviewer | View redacted diffs or compliance reports | No need to download secret-bearing copies |
| Restore operator | Approved to decrypt/restore during incidents | Production restores follow change/incident processes |
| Key administrator | Manage KMS keys or key policies | Cannot simultaneously delete and read backup copies |
| Backup repository admin | Configure storage and retention | Restricted from altering keys or reading plaintext |
| Auditor | View access logs, changes, and test results | Read-only privileges |

Exact permissions vary by platform, but the goal is preventing **one account from collecting, altering, deleting, decrypting all backups, and erasing audit logs**. Require MFA for interactive admin access; give service identities automated credential provisioning, narrow scope, and rotation. Manage job SSH keys/API tokens securely rather than hardcoding them in scripts or public config files.

Monitor events: failed backups, plaintext access, anomalous decryptions, version deletions, retention changes, KMS policy updates, disabled auditing, and lost collector heartbeats.

## 8. Integrity, Provenance, and Verifiability

A usable backup requires **complete content**, **source metadata**, **integrity**, and **clarity on which config it represents**. Verify across layers:

1. Export returns success, file is non-empty, and matches expected platform structure.
2. Record asset ID, hostname, hardware/model, OS/firmware version, config type, UTC timestamp, collector/version, method, and change ID.
3. Compute hashes upon receipt and store hashes and metadata in a location with separate write/modify rights.
4. Where deliberate tampering resistance is needed, use **digital signatures/MACs or signed manifests** with protected keys and signer verification; a hash saved beside the file with identical write permissions is insufficient.
5. After replication, verify bytes, metadata, copy readability/decryption, and retention lock status.
6. Run periodic **restore tests**. A valid hash alone does not prove the device can boot or load the config.

Example manifest describing a firewall backup:

~~~yaml
backup_id: NET-EXAMPLE-20261128-001
asset_id: fw-edge-01
device_role: segmentation-firewall
configuration_type: active
captured_at_utc: "2026-11-28T05:00:00Z"
collected_by: network-backup-collector
collection_method: authenticated-management-api
platform: example-vendor
firmware_version: "example-10.2"
change_id: CHG-EXAMPLE-042
content_file: "fw-edge-01-20261128T050000Z.enc"
content_sha256: "<insert_actual_file_hash>"
encryption_key_reference: "kms/backup/network/example-key"
retention_class: network-critical
restore_test_reference: "TEST-EXAMPLE-019"
notes:
  - "Must restore certificates from separate PKI"
  - "Does not contain runtime sessions or NAT table"
~~~

This manifest is **illustrative**, not a mandatory schema. When recording hashes, specify whether the hash applies to **plaintext**, **ciphertext**, or both; re-encrypting changes ciphertext hashes even when configuration content is identical.

### 8.1. Using Hashes Appropriately

~~~bash
# Compute SHA-256 for a captured file inside a restricted directory:
sha256sum fw-edge-01-backup.enc

# Verify against a reliably protected hash list:
sha256sum -c fw-edge-01-backup.enc.sha256
~~~

A matching hash confirms file bytes match the reference; it does not prove the file came from the right device, lacks malicious edits, or can restore. **Hashes and manifests must be protected against simultaneous modification.**

## 9. Safe Backup Automation Workflow

A typical pipeline:

~~~mermaid
flowchart TD
    A[Asset and version inventory] --> B[Select management channel and least-privilege identity]
    B --> C[Read active/saved/candidate per platform]
    C --> D{Capture succeeded and structure valid?}
    D -->|No| E[Mark failure, alert, keep prior version]
    D -->|Yes| F[Record metadata, hash, and version]
    F --> G[Encrypt and transfer to backup repository]
    G --> H[Replicate to independent domain, apply retention/immutability]
    H --> I[Verify integrity and retrieval conditions]
    I --> J[Monitor, diff, and rehearse restores]
~~~

### 9.1. Example SSH Capture into Staging

The shell snippet below **illustrates only a local export step** on a Linux collector with a protected staging directory. The `show running-config` command is an example for certain network OSes; syntax, read-only permissions, and non-interactive behavior must be verified per vendor. Many devices require dedicated APIs/exports.

~~~bash
#!/usr/bin/env bash
set -euo pipefail
umask 077

device=fw-edge-01.example.internal
backup_dir=./restricted-network-backup-staging
stamp=$(date -u +%Y%m%dT%H%M%SZ)

mkdir -p "$backup_dir"
chmod 700 "$backup_dir"
tmp=$(mktemp "$backup_dir/.capture.XXXXXX")
trap 'rm -f "$tmp"' EXIT

# SSH key/host key trust must be established securely beforehand.
# Backup account only holds permissions to read/export allowed configs.
ssh -o BatchMode=yes -o StrictHostKeyChecking=yes \
    -o ConnectTimeout=10 \
    "backup@$device" 'show running-config' > "$tmp"

# Basic check; production deployments must parse/validate per vendor.
test -s "$tmp"
final="$backup_dir/$device-$stamp.cfg"
test ! -e "$final"
mv "$tmp" "$final"
chmod 600 "$final"
sha256sum "$final" > "$final.sha256"
~~~

The example above lacks encryption, off-site/immutable transfer, and signed manifests, and is **not a complete production backup pipeline**. Staging must reside on systems with strict permissions and disk encryption, avoiding retaining plaintext longer than needed. Config files may contain secrets; promptly encrypt using approved mechanisms, verify the destination copy, and purge staging files per policy. Never push plaintext to Git, pipeline logs, or tickets.

Never disable `StrictHostKeyChecking` to bypass verification errors; instead, update the host-key inventory via administrative processes. If an SSH export fails or produces an empty file, the job **must fail** rather than overwriting the last good backup with invalid data.

### 9.2. Organizing Backup Filenames

Filenames should include **asset ID + UTC timestamp + config type or version**, never passwords or tokens. If multiple collectors run concurrently, include a unique capture session ID to prevent naming collisions and overwrites.

Example:

~~~text
network-backups/
  asset=fw-edge-01/
    2026-11-28T05-00-00Z-active.enc
    2026-11-28T05-00-00Z-active.manifest.json
    2026-11-28T05-00-00Z-active.signature
  asset=core-sw-02/
    2026-11-28T05-05-00Z-saved.enc
    2026-11-28T05-05-00Z-saved.manifest.json
~~~

This naming layout is illustrative; do not assume a `.enc` extension guarantees a file is properly encrypted. Verify encryption metadata and decryption capability.

## 10. Versioning, Diffing, and Configuration Drift

**Backups** capture configuration state at a point in time. **Source of truth/IaC** stores desired configuration intent. **Drift detection** compares them to uncover anomalous or unapproved changes.

A safe comparison process:

1. Retrieve the latest config and prior version while keeping originals untouched.
2. Normalize vendor-generated dynamic fields **only in working copies for diffing**, never modifying raw backups.
3. Mask/redact secrets when generating reports for unprivileged viewers.
4. Correlate changes with change tickets, deployments, config audits, and administrators.
5. Inspect differences affecting firewall allow/deny rules, NAT, VPN peers, AAA, DNS, routes, syslog, and IDS/IPS profiles.
6. When unapproved changes appear, investigate origin and impact before choosing to roll back.

High-priority changes to alert on: disabling logging/IDS/IPS, overly broad rule expansions, new admin accounts, changing trusted CAs, unusual DNS/route/egress edits, or modifying backup destinations.

**Do not treat raw text diffs as complete proof** when configs rely on rule ordering, object references, binary blobs, or auto-generated policies; verify semantics via vendor tools/APIs.

## 11. Restoration: Dependencies and Execution Order

Restores directly impact routing, management networks, ACLs, identity, or production connectivity. Before applying, establish **recovery targets**, **expected impact**, **change window**, and **backout plans on failure**.

### 11.1. Not Every Configuration Restores Immediately

| Dependency | What Must Be Verified |
| --- | --- |
| Model and hardware | Do port counts, modules, speeds, and interface names match? |
| OS/firmware | Are config syntax versions and features compatible? |
| Licenses/subscriptions | Are required licenses active for VPN, IPS, WAF, or HA? |
| PKI and secrets | Can private keys, certificates, trust chains, PSKs, and secret refs load? |
| AAA and management | Is recovery access available if RADIUS/SSO is not yet up? |
| Routing/HA | VRFs, BGP/OSPF neighbors, HA pairs, cluster IDs, node-specific settings |
| Firewall/WAF objects | Network objects, address groups, profiles, rule ordering |
| External dependencies | DNS, NTP, syslog, KMS, upstream APIs, and monitoring |
| Device-specific identity | Serials, MAC bindings, hostnames, cloud resource IDs, and management IPs |

Never take node A's config and load it verbatim onto node B if it contains hardware-bound identities, port mappings, HA peers, or certificates. Some elements must be reissued or templated for the target device.

### 11.2. Topology-Dependent Restoration Order

There is no single fixed order for every system. Often you must restore **management access and identity/PKI**, then **underlay connectivity, routes/VLANs/VRFs**, followed by **firewall policies, VPNs, load balancing, DNS, and application services**. Where out-of-band management exists, use it to avoid losing access while changing routes or ACLs.

Before restoring to production, save the current config and incident evidence under proper authority. During suspected compromises, select a verified clean backup and inspect changes to avoid restoring malicious accounts or ACLs; credential rotation may be required.

## 12. Restore Testing and Measuring Real RPO/RTO

A technically **successful backup** is not yet a **successful recovery**. Rehearse in labs, VMs, or isolated staging environments with matching firmware and sufficient dependencies to confirm configurations actually apply.

| Step | Verification Method | Evidence to Save |
| --- | --- | --- |
| Select backup | Valid version, asset, timestamp, change ID, hash/signature | Backup ID and manifest |
| Retrieve | Retrievable from off-site/offline during simulated primary-site outage | Retrieval logs, operator |
| Decrypt | KMS/escrow and decryption permissions function | Results without logging keys |
| Import/parse | Config accepted by target OS/firmware | Secret-redacted validation output |
| Restore dependencies | PKI, licenses, AAA, interfaces, HA, and objects map cleanly | Dependency checklist |
| Network checks | Routes, ARP/ND, segmentation, DNS, VPN, health checks pass | Test outputs and timings |
| Security checks | ACL allow/deny, IDS/IPS, WAF, syslog/audit, MFA accurate | Positive and negative test cases |
| Measure outcomes | Recovery point meets RPO; service restoration meets RTO | Simulated incident timeline |
| Close drill | Manual steps and gaps documented into runbooks | Report, owner, fix deadlines |

For instance, a firewall restore that succeeds functionally yet accidentally opens an **any-to-any** rule or disables audit logging **fails secure recovery requirements**. Tests must check both permitted flows and blocked flows.

### 12.1. Testing Frequency

Schedule drills based on device criticality and after major changes to firmware, PKI, storage, KMS, hardware models, or automation. Nightly checks that merely confirm a file opens do not replace periodic real restore exercises.

## 13. Incident Scenario: Firewall Tampered and Backups Targeted

Suppose at 09:10 UTC, the SIEM alerts on a new firewall rule permitting management access from an unapproved subnet. Simultaneously, backup jobs fail and deletion requests hit multiple repository versions.

### 13.1. Priority Evidence to Gather

| Source | Questions |
| --- | --- |
| Firewall config audit | Who edited the rule, when, and via which management session? |
| AAA/identity logs | Were there unusual logins, MFA anomalies, or credential misuse? |
| Backup job logs | Where did export fail, and do pre/post-change copies exist? |
| Repository audit | Who requested deletions, retention edits, or plaintext reads? |
| KMS logs | Were there unusual decrypt, rotate, or key-disable calls? |
| Network telemetry | Any suspicious management connections or egress from device/collector? |
| Signed manifests/offline copies | Which timestamped clean copy has verified integrity? |

### 13.2. Controlled Recovery

1. Activate incident response and preserve audits, current config, prior versions, key-usage logs, and change trails.
2. Isolate or revoke suspected compromised credentials per incident command decisions; protect immutable/offline stores.
3. Identify the **last known trusted version**, reviewing change history and firmware/PKI compatibility.
4. In staging, diff and test rules, routes, NAT, VPN, and management reachability.
5. Apply recovery per change/incident procedures; monitor both allowed and denied flows.
6. Rotate keys/tokens/certificates commensurate with suspected exposure; never restore stolen passwords and assume safety.
7. Confirm logging/auditing/IDS/IPS resume functioning and verify replication/immutable retention.
8. Record timeline, business impact, verified root cause, and actions to prevent recurrence.

If a backup was taken **after** malicious tampering, restoring the newest file can reintroduce the backdoor. Rely on trusted points and content inspection rather than blindly picking the newest timestamp.

## 14. Monitoring Backup Quality

Observe both **completion** and **actual recoverability**:

| Metric / Alert | Meaning |
| --- | --- |
| Job success rate per asset | Whether a device group is being missed |
| **Age of last verified backup** | How long since a valid, checked copy was captured |
| Asset coverage | How many critical assets lack jobs or recent versions |
| Versioning and retention | Whether pre-change points are retained around key edits |
| Export size/schema anomalies | Unexpectedly small files, sudden shifts, or broken structure |
| Replication lag | Whether off-site/immutable copies are falling behind |
| Restore test pass rate | Real reliability of recovery paths |
| Achieved RPO/RTO | Ability to meet agreed recovery objectives |
| Privileged actions | Decrypts, version deletes, KMS/retention edits, audit disables |
| Drift/change mismatch | Live config diverges from approved changes or baselines |

A backup with a matching hash that lacks **decryption keys, certificates, or any restore testing** remains a major risk. Track “job success” alongside **verified restores** and **coverage by criticality**.

Avoid using ultra-high-cardinality asset IDs or backup IDs indiscriminately as metric labels if your monitoring backend cannot handle them; keep granular details in inventories/logs and aggregate dashboards by zone, device group, and status.

## 15. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Storing backups only on the router/firewall itself | Lost with hardware or compromised account | Separate repo, replication/off-site |
| Treating config export as complete | Missing PKI, licenses, secrets, firmware | Dependency inventory and restore tests |
| Capturing only startup config | Misses unsaved running changes | Account for active/saved/candidate semantics |
| Overwriting prior copies with `latest` | Loses clean baseline before bad edit | Versioning, retention, immutability |
| Putting plaintext in Git or tickets | Exposes secrets and topology | Encryption, restricted repos, redacted diffs |
| Storing decryption keys with backups under same rights | Encryption defeated if account compromised | Separate privileges, KMS/escrow, MFA, auditing |
| Saving hash alongside file | Attacker alters both file and hash | Signed/trusted manifests in separate domain |
| Trusting job exit code alone | Empty files, parse errors, partial exports | Content validation and restore tests |
| Using FTP/TFTP on untrusted networks | Intercepted or tampered configs | SSH/SFTP/TLS and management segmentation |
| Disabling host-key/TLS cert checks | Risk of connecting to spoofed endpoint | Trust inventory, pin/verify identity |
| Leaving repository delete rights open | Attacker wipes all backup copies | Separate duties, immutable/offline copies |
| Restoring newest backup post-breach | Reintroduces malicious configuration | Select clean point, review change history |
| Never testing on matching platforms | Missing dependencies discovered during outage | Lab restores and firmware/PKI mapping |
| Missing owner or UTC metadata | Unclear which device or time a file represents | Asset inventory, manifests, and audits |
| Never measuring RPO/RTO | Backups exist but recovery misses deadlines | Rehearse against business objectives |

## 16. Design Exercise: Backups for Three Network Layers

**Context:** the environment comprises edge routers, segmentation firewalls, and VPN gateways. Firewall rules change daily; routing changes per deployment wave; VPNs use internal PKI certificates. The business requires pre/post-change restore points for every approved change, recovery even if the primary site is lost, and minimal config exposure risk.

Complete the planning table:

| Asset | When to Back Up | Data and Dependencies | Backup Storage | Verification |
| --- | --- | --- | --- | --- |
| Edge router | Scheduled + pre/post route changes | Active/saved config, VRFs, route policies, OS version | Off-site/immutable | Lab routing tests, reachability, rollback |
| Segmentation firewall | Scheduled + after each policy commit | Rules, NAT, zones, objects, profiles, licenses | Off-site/immutable | Allow/deny matrix, logging, diffs |
| VPN gateway | Scheduled + on peer/cert/crypto edits | Tunnels, routes, cert refs, PKI recovery plan | Off-site + separate secret vault | Peer/auth tests, tunnel recovery |

**Expected outcome:** asset catalog, schedules and triggers, collection/decryption/restore roles, secret governance, versioning, retention, replication, integrity checks, and restore test plans. If the PKI exists only at the primary site, add PKI recovery or certificate reissuance procedures; backing up the VPN config file alone is insufficient.

## 17. Operational Deployment Checklist

- [ ] Identified devices, network services, and owners requiring backups.
- [ ] Distinguished active/running, saved/startup, committed, and IaC desired states.
- [ ] Mapped what exports directly versus what restores from PKI/secret manager/licenses.
- [ ] Defined RPO/RTO based on service criticality.
- [ ] Configured scheduled backups, pre/post-change captures, and post-commit triggers.
- [ ] Recorded versions, UTC timestamps, asset IDs, firmware, and change references.
- [ ] Secured transport with authentication and encryption; eliminated plaintext channels on untrusted nets.
- [ ] Encrypted backups at rest with independently managed keys/decryption rights and key recovery plans.
- [ ] Placed at least one copy in an independent fault domain, with immutable/offline storage per risk.
- [ ] Separated read, write, delete, restore, decrypt, and audit privileges.
- [ ] Validated export contents, hashes/manifests, completeness, and replication.
- [ ] Reviewed diffs on unexpected config changes without leaking secrets in reports.
- [ ] Tested restores in compatible environments, checking both permitted connections and blocked flows.
- [ ] Enabled alerts for overdue backups, job failures, replication lag, retention/KMS edits, and unusual decrypts.
- [ ] Documented recovery runbooks for production, primary-site, or backup-account compromise.

**A configuration backup holds defensive value only when it can be retrieved, verified, and safely restored on time.** Network device backup design must balance configuration completeness, secret protection, separation of privileges, tamper/deletion resistance, and realistic platform restore drills. When these practices work together, organizations can rapidly restore firewall, VPN, DNS, routing, and network services without turning the backup store into a new vulnerability.
