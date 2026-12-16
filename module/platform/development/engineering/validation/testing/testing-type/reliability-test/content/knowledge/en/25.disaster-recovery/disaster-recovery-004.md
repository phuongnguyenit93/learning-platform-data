# Accessibility of Backups, Secrets, DNS, and Identity Services

A disaster recovery plan may clearly describe how to restore databases and start applications, yet still fail if operations cannot access backups, retrieve decryption keys, resolve domain names, or log into administrative systems. These components are often treated as supporting infrastructure, whereas in practice they are dependencies required to begin and complete the recovery process.

Reliability testing must prove that the recovery environment can access essential resources with valid identities, over appropriate network paths and DNS, while utilizing the required backups and keys. The mere existence of a backup bucket, a running vault, or a visible DNS record in a management console is not enough to prove the system can recover. Tests must run from the actual DR environment, using the exact permissions, network paths, and procedures the operations team will use during a real incident.

## 1. Viewing disaster recovery as a dependency chain

Service recovery typically requires multiple layers working together:

1. Operators can authenticate and access orchestration tools.
2. The DR environment has network connectivity to necessary infrastructure services.
3. DNS properly resolves internal and external endpoints.
4. Identity services issue permissions to operators, machines, and workloads.
5. Secrets, certificates, and encryption keys can be retrieved securely.
6. Backup repositories can be accessed, verified, and read.
7. Databases, storage, and application components are restored in dependency order.
8. Traffic is routed to the restored service and SLIs meet criteria.

A dependency chain can be visualized as follows:

| Layer | Components | Question to answer |
|---|---|---|
| Operational access | Emergency accounts, MFA, administrative privileges | Can the recovery team log in when primary SSO is disrupted? |
| Connectivity | VPN, private links, routes, firewalls, proxies | Does the DR environment have paths to backup, vault, DNS, and identity endpoints? |
| Identity | IdP, directory, federation, service accounts | Can people and workloads authenticate and receive proper permissions? |
| DNS | Authoritative DNS, recursive resolvers, private zones | Do required domain names resolve properly in the recovery environment? |
| Secrets and keys | Vault, KMS, HSM, certificates | Can credentials be fetched and backups decrypted without depending on the lost site? |
| Backups | Repositories, catalogs, metadata, immutable copies | Can the right data point be located, read, verified, and restored? |
| Data and apps | Databases, object storage, queues, services | Can they be restored in order and checked for consistency? |
| Traffic serving | Load balancers, routing, certificates | Can users reach the restored service? |

Layers can depend on each other. For instance, accessing the vault requires DNS and identity; logging into identity may require DNS and certificates; reading encrypted backups requires repository credentials and KMS keys. If all recovery information resides inside the impacted zone, operations may fall into an unresolvable dependency cycle.

Build the dependency graph from real runbook steps. For each step, note which service must be ready, which endpoint is called, which identity is used, which secrets or keys are needed, and where evidence is stored. Focus on finding bootstrap dependencies: components that must work before the remaining components can be restored.

## 2. Verifying backup accessibility

### 2.1. Having backups does not guarantee ability to restore

A backup is useful only when it can be found, read, integrity-verified, decrypted, and restored within the allowed time. Common failures include:

- The repository resides in a region or account affected by the same disaster.
- Backups exist, but access credentials have expired or are stored only inside the primary system.
- Catalogs, manifests, or metadata needed to identify backup chains are lost.
- A backup depends on earlier incremental backups that are no longer accessible.
- Objects are encrypted, but decryption keys or KMS permissions are unavailable.
- Replicated copies are incomplete or corrupted.
- Data is readable but application-inconsistent because backups lacked application-consistent snapshots.
- Bandwidth, quotas, or API limits cause restores to exceed RTO.

Therefore, testing must traverse the full path from identifying a recovery point to starting up restored data. Listing objects successfully only proves list permissions; it does not prove contents can be downloaded, decrypted, and restored.

### 2.2. Location, independence, and deletion protection

Verify backups are stored in locations meeting the DR strategy: a different region, different failure domain, or separate administrative account where required. If backups and the primary system share administrative identities, keys, network paths, or delete permissions, a single security incident can compromise both.

For critical backups, check mechanisms such as:

- Copies outside the primary region or primary operational account.
- Immutable retention or object locks per policy.
- Delete permissions separated from backup read and write permissions.
- Retention change controls and audit trails.
- Offline or air-gapped copies if the threat model requires them.
- Detection of deleted, re-encrypted, or abnormally modified backups.

Do not verify only an immutable flag in configuration. Test actual permissions: what operations backup accounts, restore accounts, and admin accounts can perform; how long protection remains active; and whether recovery requires additional approvals.

### 2.3. Checking permissions and network paths from the DR environment

Run checks from the machines, subnets, accounts, or clusters intended for recovery. An account authorized to read backups from a production subnet may not have the same access from a DR subnet.

Verify:

- Repository endpoint DNS resolves from the DR environment.
- Routes, firewalls, security groups, proxies, and private endpoints allow connections.
- Endpoint TLS certificates are valid and trusted.
- Recovery identities hold exact permissions to read objects, manifests, and metadata.
- Quotas, rate limits, and connection limits do not block large downloads.
- Connectivity does not depend on a single VPN or gateway in the primary failure domain.

Test both reading a small object and downloading a representative backup set. For large datasets, actual throughput and sustained transfer matter more than a single short test request succeeding.

### 2.4. Checking integrity and restorability

A test restore should verify:

1. Locating the correct backup for the selected point in time or recovery point.
2. Reading catalogs and manifests, confirming full/incremental chains are valid.
3. Passing checksums or integrity validation mechanisms.
4. Downloading complete data over DR network paths.
5. Having sufficient keys and permissions to decrypt.
6. Restoring data in the database or application.
7. Checking schemas, record counts, relationships, and business invariants.
8. Recording durations of each phase to compute RTO.

For databases, clarify whether backups are crash-consistent or application-consistent, and whether transaction logs or point-in-time recovery are needed. For object storage, check versions, retention, metadata, and cross-object links. For multi-component systems, test restoring to a compatible point across databases, files, and messages.

### 2.5. Measuring restore speed and required capacity

Restore duration depends on data size, object count, read speed, bandwidth, decompression, decryption, IOPS, worker count, and application recovery steps. Record:

- Time restore request starts.
- Time backup reading begins.
- Time spent downloading, decrypting, and verifying.
- Time spent importing or replaying logs.
- Time database becomes ready for queries.
- Time application passes business checks.

Do not measure average speed alone. Observe throughput over time, retries, throttling, queues, and bottlenecks. A restore may start fast and slow down once hitting API or I/O limits.

## 3. Secrets, certificates, and encryption keys

### 3.1. Distinguishing secrets from encryption keys

Secrets are typically credentials or sensitive data such as passwords, API tokens, private keys, connection strings, and service account credentials. Encryption keys are keys used to encrypt or decrypt data. Some systems store secrets in a vault and use KMS/HSM to protect the keys encrypting those secrets.

During recovery, multiple layers of keys may be needed:

- Credentials to access backup repositories.
- Secrets to authenticate to databases, storage, brokers, or cloud APIs.
- KMS/HSM keys to decrypt data encryption keys.
- Certificates and private keys to establish TLS or mutual TLS.
- Signing keys or DNSSEC keys if DNS recovery procedures require them.

If one layer is inaccessible, subsequent layers may become unusable even when underlying data remains intact.

### 3.2. Avoiding dependency cycles when accessing the vault

A dangerous scenario occurs when the secret needed to access the vault can only be obtained from the inaccessible vault itself. For example, a service account needs a token issued by the primary identity provider, yet the identity provider depends on a database or DNS in the lost site.

Recovery design requires a controlled bootstrap path:

- Emergency accounts or credentials stored independently, strongly protected, with a clear access procedure.
- Ability to authenticate to the recovery control plane or vault without relying on the failed system.
- Copies or recovery mechanisms for keys needed to decrypt backups.
- Emergency privileges scoped to minimum required access, time-bound, and audited.
- Processes to rotate or revoke credentials after recovery.

Bootstrap credentials should not be timeless shared passwords. Define authorized personnel, approval workflows, logging, validity periods, storage locations, and periodic testing. Drills should use mock secrets or test accounts; never put real secret values into logs, tickets, or reports.

### 3.3. Checking KMS/HSM and decryption capability

Encrypted backups cannot be restored if keys were deleted, disabled, lost access permissions, or reside in an unavailable region. Check:

- Keys are active and the required version exists.
- Key policies, IAM roles, and grants allow the DR identity to perform decryption.
- KMS/HSM endpoints are reachable via DR network paths.
- Quotas, throttling, and request limits do not excessively slow restores.
- Key rotation processes retain older versions needed to decrypt older backups.
- Key copies or recovery procedures follow system policy.
- Decryption operations are audited without granting overly broad permissions.

A new key can encrypt new data but cannot replace an old key if earlier backups were encrypted with the old key. Therefore, test decrypting an actual selected backup using the exact permissions and key version used in recovery.

### 3.4. Secret rotation and expiring certificates

A prolonged DR exercise can fail if secrets or certificates expire mid-recovery. Check:

- Credential lifetimes cover both restore duration and post-recovery operations.
- Can tokens be refreshed from the DR environment?
- Are certificate chains, CA bundles, and system clocks valid?
- Have new secrets been distributed to all necessary components?
- Can both old and new application versions read the secrets?
- During rotation, is there a planned overlap window where both old and new credentials are accepted?

Do not assume all secrets refresh automatically. Some private keys or bootstrap credentials require controlled reissuance. Scenarios should cover soon-to-expire credentials, revoked credentials, and temporarily unavailable vaults.

## 4. DNS and routing capabilities in the DR environment

### 4.1. DNS layers to check

An application may depend on:

- **Authoritative DNS:** manages official records for the domain.
- **Recursive resolvers:** resolution servers used by clients or workloads.
- **Private DNS zones:** internal names for databases, vaults, storage, or service discovery.
- **Public DNS:** domains users reach from the Internet.
- **Split-horizon DNS:** the same name yields different answers depending on network or location.
- **DNSSEC:** cryptographic signatures validating DNS data if enabled.
- **Registrar and domain administration:** manages ownership, nameservers, and delegation changes.

Testing a public record from a laptop does not prove workloads in a private subnet can resolve internal names. Similarly, accessing the DNS admin UI does not prove active resolvers have received new records.

### 4.2. Checking records, TTL, and caching

During failover, DNS may be used to switch endpoints or serving regions. Verify:

- A/AAAA, CNAME, SRV, or required records point to the right target.
- TTLs align with switchover goals and client characteristics.
- Real resolvers have picked up new answers.
- Positive and negative caches do not retain stale results too long.
- Applications do not pin old IPs or connection pools past allowed windows.
- Private and public zones remain consistent with intended architecture.

Low TTLs do not guarantee immediate switching across all clients. Resolvers may enforce minimum cache floors; apps may cache DNS longer; open connections may continue using old endpoints. Measure switchover timing from real clients and workloads, not solely by reading TTL settings.

### 4.3. DNSSEC, certificates, and domain administration

If a domain uses DNSSEC, changing nameservers or signed records must preserve the validation chain. DS records at the registrar and DNSKEY records at authoritative DNS must match. Misconfiguration can cause validating resolvers to reject responses even when records exist.

Also check:

- Can domain registrar and DNS provider accounts be accessed if primary SSO fails?
- Do personnel updating records hold proper roles and approvals?
- Are DNSSEC signing keys and rollover procedures protected and recoverable?
- Do DR endpoint certificates have matching hostnames and trusted chains?
- Does certificate automation depend on DNS challenges or an identity service currently experiencing an outage?

Do not test registrar or production DNS changes ad hoc. Use test domains, test zones, or approved drill mechanisms to validate procedures and permissions.

### 4.4. Testing from the right vantage points

Perform resolution and connectivity tests from:

- DR administrative machines.
- Recovery workloads or subnets.
- External clients if the service faces the Internet.
- Surviving regions if the application is multi-region.

Record the resolver used, answer returned, remaining TTL, query timestamp, actual connected endpoint, and TLS outcome. Test both internal names and public endpoints. A correct DNS record still leaves the service unreachable if firewalls or routes are wrong.

## 5. Identity services and emergency access

### 5.1. Identity dependencies

A service may rely on one or more components:

- Directories such as Active Directory or LDAP.
- Identity providers for SSO and federation.
- MFA services or authentication devices.
- Service account and workload identity management systems.
- Certificate authorities or certificate issuance services.
- Cloud/IAM authorization systems and policy engines.

If the primary identity provider becomes unavailable, operators may be locked out of consoles, vaults, backups, or DNS. Workloads may also fail to obtain tokens for dependencies even while processes stay running.

### 5.2. Testing operator login paths

In a test environment, verify:

- Emergency accounts can log in via approved procedures when primary SSO is down.
- Backup MFA or fallback authentication actually works and does not depend on the same failed system.
- Permissions suffice for DR tasks without being broader than needed.
- Approval and audit logging workflows operate during emergencies.
- Runbooks and contact lists remain accessible when primary collaboration tools are disrupted.
- Post-drill, temporary privileges are revoked or reduced back to baseline.

Break-glass accounts are emergency access mechanisms, not shortcuts bypassing controls. They require designated owners, periodic testing, secure storage, usage monitoring, and post-incident review. Never store real login credentials in lessons or test logs.

### 5.3. Testing workload identities and service accounts

Not only operators need to log in. Applications, backup agents, restore workers, databases, and deployment pipelines may need workload identities or service accounts.

Verify:

- Identities issued in the DR environment have the right audience, issuer, and trust relationship.
- Tokens can be issued and refreshed when the primary identity provider is disrupted.
- Roles or policies allow exact required actions: reading backups, decrypting, writing to recovery storage, and calling dependencies.
- Credentials are not hard-pinned to primary-site instances or subnets.
- Service accounts are not disabled when switching regions or changing projects/accounts.
- Temporary permissions are revoked upon completion.

Test at least one end-to-end operation using real workload identities in the DR environment. Inspecting policies in an admin console only proves configuration is declared, not that real tokens are issued and enforced.

## 6. Testing dependency cycles and combined scenarios

A dependency may work individually yet become unreachable when another component fails. Examples:

| Component to recover | Hidden dependency | Verification question |
|---|---|---|
| Backup repository | DNS, network, service account, credentials | Can backups be read from DR when the primary site is lost? |
| Vault | DNS, identity, KMS/HSM, TLS | Can operators log in and retrieve required secrets when primary SSO fails? |
| KMS/HSM | IAM, endpoint, network, key policy | Can old backups be decrypted with the right key version? |
| DNS administration | Registrar, identity, MFA, signing keys | Can records or delegation be updated when the primary control plane is unreachable? |
| Database restore | Backups, KMS, secrets, DNS, storage | Can the database be restored and opened without calling back to the primary site? |
| Application post-restore | Identity, secrets, DNS, certificates, database | Can workloads authenticate and connect to all dependencies? |

Design tests in tiers:

1. **Per-dependency test:** verify endpoints, permissions, and basic operations.
2. **Bootstrap chain test:** use emergency privileges to access identity/vault/KMS, then read backups.
3. **End-to-end restore test:** restore a representative dataset in the DR environment and start the application.
4. **Dependency outage test:** make one component unavailable, such as the primary identity provider or DNS, then rerun dependent steps.
5. **Controlled combined test:** simulate the primary failure domain being unreachable while operations must use independent backups and credentials.

Do not start by breaking every dependency simultaneously. Identify each dependency cycle, test individual faults, and then combine well-understood scenarios. This helps pinpoint root causes when a recovery step fails.

## 7. Building measurable DR scenarios

### Step 1: Choose recovery objectives and scope

Identify services, data, regions, and failure domains to recover. Record RTO, RPO, SLIs/SLOs, mandatory dependencies, and allowed manual steps. Distinguish restoring a single database from restoring the entire user-facing service.

### Step 2: Build the dependency map

For each step in the runbook, record:

- Service name and endpoint.
- DNS zone/resolver used.
- Human or workload identity.
- Required secrets, certificates, or key versions.
- Network path, ports, and policies.
- Failure domain and backup copy location.
- Required personnel/approvals.
- Success evidence.

Highlight bootstrap components and dependencies sharing a failure domain with the primary system.

### Step 3: Verify permissions and connectivity from DR

Log in with drill accounts, acquire workload tokens, resolve DNS, and connect to repositories, vaults, KMS, and required endpoints. Perform meaningful actions such as reading a manifest, decrypting a sample backup, or fetching a test secret. Record identity, granted permissions, duration, and outcomes.

### Step 4: Perform an actual restore

Select a representative recovery point. Locate backups, verify chains, download, validate checksums, decrypt, and restore into an isolated environment. Reconcile data, start applications, and run end-to-end checks. Do not overwrite production during a routine drill.

### Step 5: Measure RTO/RPO milestones

Record incident start, time operations log in, time backups become accessible, decryption time, time data is ready, and time the service meets serving criteria. RTO must count until the service actually serves properly.

To measure RPO, compare the restored recovery point against confirmed transactions before the incident. Check for missing, duplicate, and unknown data. Do not infer RPO from a backup file timestamp without reconciling business data.

### Step 6: Verify teardown procedures

After the drill, revoke temporary permissions, rotate test credentials if needed, verify logs/audits, clean up test data per policy, and record any DNS or routing changes made. Ensure the environment is not left in an unintended failover state.

## 8. Example: restoring an ordering service when the primary zone is lost

Suppose an ordering service runs in zone A. Backups are stored in zone B in a separate storage account. Secrets sit in a vault, data keys are managed by KMS, internal DNS uses a private zone, and operators log in via SSO.

When zone A becomes unreachable, the recovery team discovers a problem: both primary SSO and the vault depend on endpoints available only in zone A. Even though backups in zone B are intact, the team cannot fetch credentials to read the repository or keys to decrypt the data.

A DR design can break this dependency cycle by:

- Maintaining a controlled emergency access path to the control plane and repository.
- Providing an identity/bootstrap path independent of the primary site.
- Allowing DR workloads to assume a restricted role to read backups and call KMS.
- Protecting required key versions and testing decryption periodically.
- Having backup DNS/resolvers along with appropriate domain admin rights.
- Storing runbooks and approval instructions where they remain readable when primary internal tools fail.

Test scenario:

1. Simulate loss of connectivity to zone A.
2. Operators log in using the emergency procedure in the drill environment.
3. The DR environment resolves repository, vault, KMS, and database endpoints.
4. Workload identities receive roles to read backups and decrypt.
5. Restore a selected recovery point; verify checksums and data.
6. Start the database and applications in the DR environment.
7. Update DNS/routing on a test zone and verify from clients.
8. Measure time from recovery start until test transactions work properly.
9. Revoke drill permissions and reconcile audits.

Suppose backups download in 18 minutes, decryption and restore take 32 minutes, and application startup takes 6 minutes, yet operations spent 25 minutes gaining access to identity and the vault. Total RTO cannot count only the 56 minutes of data and application steps; waiting for access is also part of recovery. Check which phases in the runbook run in parallel versus sequentially to compute realistic total duration rather than mechanically summing steps that can run concurrently.

## 9. Acceptance criteria and evidence to retain

A scenario should have clear criteria before execution:

| Item | Acceptance evidence |
|---|---|
| Operational access | Assigned personnel log in and execute required steps via emergency procedures |
| Network | DR reaches required backup, vault, KMS, DNS, and data service endpoints |
| DNS | Resolvers in DR return right endpoints; clients connect to new targets |
| Identity | Personnel and workloads receive right identities, tokens, and least-privilege access |
| Secrets/keys | Test secrets fetched and selected backup decrypted using the right key version |
| Backups | Recovery point located, downloaded, integrity-checked, and restored successfully |
| Data | Reconciliation satisfies invariants; data loss stays within RPO |
| Service | End-to-end checks meet defined SLIs/SLOs |
| Timing | Recovery milestones satisfy service-level RTO |
| Controls | Complete audit trail, temporary permissions revoked, environment returned to safe state |

Retain evidence including timestamps, request/job IDs, identities used, endpoints and resolvers, key versions (without storing key values), backup IDs, checksums, download/decrypt/restore durations, reconciliation results, SLIs, and audit events. Do not include real passwords, tokens, private keys, or secrets in reports.

## 10. Common mistakes during drills

- **Checking only that backups exist:** failing to download, decrypt, and restore.
- **Using production permissions:** the drill passes using permissions present at the primary site while DR lacks equivalent permissions.
- **Credentials depending on the failed system itself:** no bootstrap path to reach the vault or repository.
- **Failing to test old keys:** KMS works, yet key versions needed for backups were deleted or lack grants.
- **Testing only public DNS:** overlooking private zones, internal resolvers, split-horizon, and workload caches.
- **Not testing identity outages:** operator accounts or workloads fail to obtain tokens when primary IdP is lost.
- **Not measuring restore bandwidth:** backups are readable but download too slowly or get throttled.
- **Skipping data reconciliation:** restore finishes yet records or transactions are inconsistent.
- **Ignoring certificates and clocks:** TLS fails due to invalid chains, hostnames, or system time.
- **Failing to revoke drill permissions:** temporary credentials and break-glass privileges persist after the test.
- **Summing durations incorrectly:** omitting approval wait times or double-counting steps executed in parallel.

## 11. Checklist for DR plans and reports

| Category | Question to verify |
|---|---|
| Backups | Are copies in an independent failure domain, immutable, and accompanied by required catalogs/metadata? |
| Restore | Can backups be downloaded, integrity-checked, decrypted, and restored from the DR environment? |
| Network | Are routes, firewalls, private endpoints, VPNs, and bandwidth sufficient? |
| Secrets | Can backup and dependency credentials be retrieved when the primary site is lost? |
| KMS/HSM | Are older key versions usable; do DR identities hold decryption rights? |
| DNS | Have public/private zones, resolvers, TTLs, caching, DNSSEC, and domain admin rights been tested? |
| Identity | Do SSO, directory, MFA, break-glass, and workload identities have independent recovery paths? |
| Certificates | Do CA chains, private keys, hostnames, and validity match the DR environment? |
| Runbook | Can operators read and execute the runbook when primary collaboration tools are unavailable? |
| Data | Have recovery point, checksums, record counts, transactions, and business invariants been reconciled? |
| RTO/RPO | Are access acquisition, DNS, keys, backup download, restore, and service verification included? |
| Security | Is auditing complete, are secrets unexposed, and have temporary privileges been revoked? |

## 12. Test conclusion template

**DR Scope:** [service, source/target regions, failure domain, and recovery point].

**Backups:** [repository, location, backup ID, integrity, download time, and restore result].

**Network/DNS:** [connectivity paths, resolvers, records, TTLs, endpoints, and access results].

**Identity/secrets/keys:** [human and workload identities, granted permissions, vault, key version, and decryption results; do not record secret values].

**Data:** [checksums, record counts, confirmed transactions, discrepancies, and reconciliation outcomes].

**RTO/RPO and SLIs:** [milestones, time service met criteria, and actual data loss].

**Limitations:** [untested dependencies, steps requiring approvals, telemetry gaps, or differences from production].

**Next actions:** [runbook updates, added permissions or network paths, bootstrap dependency fixes, and redrill schedule].

Conclusions must specify which operations the DR environment executed using which permissions and network paths. “Backups accessible” must be backed by evidence of download, integrity validation, decryption, and restore. “Emergency account available” must be backed by an actual login and controlled task execution. “DNS updated” must be verified from real resolvers and clients.

## 13. Takeaways

Disaster recovery capability depends on accessing the entire support chain: backups, networking, DNS, identity, secrets, certificates, and encryption keys. These dependencies need appropriate failure domains, controlled access, and bootstrap paths that do not depend entirely on the primary site.

A meaningful drill must run from the DR environment using real identities and network paths, download and decrypt backups, restore data, start services, test DNS/routing, and perform business reconciliation. Measure RTO until the service meets serving criteria; measure RPO from confirmed data. Retain evidence without exposing secrets, revoke temporary privileges afterward, and update runbooks from discovered dependencies. Only when this chain is tested end-to-end does an organization have evidence that backups are truly usable in a disaster.
