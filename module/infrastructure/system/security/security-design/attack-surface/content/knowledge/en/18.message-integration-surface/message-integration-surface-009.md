# File transfer: inventorying and protecting the file transfer surface

**File transfer** is the process of moving files between users, internal systems, partners, or cloud services. Files can be transferred via SFTP, FTPS, HTTPS, API upload/download, SMB, NFS, rsync over SSH, or managed file transfer (MFT) platforms. In cloud environments, file transfers may also involve object storage, signed URLs, multipart uploads, event notifications, and automated workflows.

In attack surface management, the **file transfer surface** encompasses the endpoints, protocols, accounts, keys, certificates, directories, buckets, network paths, staging areas, and automated jobs capable of receiving or sending files. This surface spans both inbound connections from partners and outbound connections to partners; both interactive actions and scheduled batch jobs. An SFTP server closed to the public Internet remains an entry point if partners, VPNs, or other subnets can reach it. Even a short-lived signed URL remains a credential capable of exposure and reuse while valid.

Files must be treated as untrusted data throughout transfer and ingestion. Channel encryption protects data in transit, yet it does not prove the sender is authorized to submit that file, guarantee harmless contents, or prevent writing to the wrong tenant. A checksum detects changes relative to a reference value, yet it does not authenticate the origin if both file and checksum come from the same untrusted source. Therefore, combine mutual authentication, per-partner and per-path authorization, integrity checks, staging/quarantine, format controls, storage permissions, and auditing.

## 1. File transfer in the integration attack surface

File transfer is a common data-exchange mechanism across enterprise systems, partners, suppliers, and users. A typical file transfer flow comprises: file creation, recipient selection, connection setup, peer authentication, data transmission, integrity verification, landing-zone storage, processing, and completion confirmation.

Files may hold personal data, financial records, configurations, logs, backups, business documents, or inputs for automated processing. Consequently, upload and download permissions can equate to write/read access to a portion of a datastore. If a partner can write into a directory automatically consumed by a privileged pipeline, upload rights indirectly become the ability to trigger internal parsers or workflows.

Common impacts when controls are weak:

- Files intercepted or altered in transit due to unencrypted protocols or missing peer verification.
- Attackers abusing exposed accounts, SSH keys, client certificates, or signed URLs.
- Partners writing files into another tenant's directory or bucket.
- Unchecked files read or automatically processed by production consumers.
- Files overwritten, truncated, or swapped while pipelines are processing them.
- Filenames or paths causing path traversal, overwriting other files, or writing outside granted directories.
- Archives exhausting resources or containing dangerous entries.
- Job retries producing duplicates, replaying transactions, or resending files.
- Outbound files delivered to wrong recipients or leaked via unapproved channels.
- Insufficient audit trails to establish who sent, received, downloaded, or deleted a file.

### 1.1. Distinguishing file transfer protocols and services

| Component | Role | Control points |
|---|---|---|
| Transfer protocol | Governs how clients and servers exchange data | Encryption, peer verification, versions, and algorithms |
| Transfer endpoint | Hostname, IP, port, URL, or bucket | Exposure, DNS, routing, firewall, and owner |
| Client/partner identity | User, service account, SSH key, certificate, or token | Authentication, lifecycle, rotation, and revocation |
| Transfer authorization | Upload/download/list/delete permissions by scope | Tenant, directory, object, and operation |
| Landing/staging zone | Where files arrive prior to processing | Quarantine, ACLs, encryption, and retention |
| Transfer agent/MFT | Service orchestrating encryption, schedules, and workflows | Control permissions, credentials, and auditing |
| File processor | Parser, scanner, converter, or importer | Isolation, resource limits, and input validation |
| Destination/consumer | System receiving or consuming the file | Access permissions, confirmations, and downstream effects |

## 2. File transfer models

### 2.1. Push and pull

**Push** occurs when the sender actively connects to the receiver's endpoint and uploads a file—for example, a partner connecting via SFTP into an enterprise drop zone. **Pull** occurs when the receiver actively connects to a source system to download a file—for example, an internal job fetching reports from a supplier's SFTP server.

With push, control who can connect inbound, which directories are writable, and whether senders can list or read files. With pull, control target endpoints, host keys/certificates, client credentials, DNS/egress, and unauthorized source-configuration changes. Pull is not inherently safer than push; a job holding broad network privileges can be tricked into connecting to spoofed endpoints or downloading unwanted content.

### 2.2. Server-to-server vs. interactive users

Server-to-server flows typically use dedicated service identities, keys, or certificates and run on schedules or events. Interactive user flows may use SSO, MFA, portals, or desktop clients. Never share personal user credentials for batch jobs; never issue non-expiring service accounts to end users.

### 2.3. Managed File Transfer

MFT platforms orchestrate file exchanges, providing scheduling, routing, encryption, key management, approvals, retries, audits, and dashboards. MFT reduces ad-hoc script sprawl, yet it represents a sensitive control plane itself. Inventory admin consoles, APIs, agents, connectors, credential vaults, rights to alter routing rules, and capabilities to send files to new destinations.

### 2.4. Object storage and signed URLs

Object storage can act as an exchange zone via dedicated buckets/containers and prefixes. Signed URLs or pre-signed requests allow a client to execute a signed operation within a time window without holding long-term cloud credentials. Effective privileges depend on the provider, HTTP method, object key, headers, and signed policy.

A signed URL is a bearer capability: anyone holding the valid URL can exercise the granted permissions. Never log URLs, paste them in tickets, or share them in chat; enforce short appropriate expirations, constrain exact objects and methods, protect URL distribution channels, and apply extra bindings where supported by the provider. Never assume single-use enforcement unless the service explicitly enforces one-time use. To prevent overwrites, use unique object keys, conditional writes, or versioning per design.

## 3. File transfer protocols and security characteristics

Not everything casually called "FTP" behaves identically. Document the exact protocol, protection mode, and peer verification method.

| Protocol | Characteristics | Control guidance |
|---|---|---|
| FTP | Legacy file transfer protocol; credentials and data lack encryption by default | Avoid on untrusted networks; replace with SFTP/FTPS/HTTPS |
| SFTP | File Transfer Protocol over SSH; not FTP wrapped in TLS | Verify SSH host keys, use dedicated identities, restrict directories and algorithms per policy |
| FTPS | FTP protected by TLS; supports explicit or implicit mode | Verify certificates/hostnames, configure data channel encryption and passive port ranges |
| SCP | File copy over SSH; semantics and implementation vary by client/server version | Use when appropriate, verify host keys, and prefer modern tools with well-defined behavior |
| HTTPS upload/download | File transfer over TLS-protected HTTP | AuthN/AuthZ, size limits, method policies, signed URLs, and safe logging |
| SMB | Network file sharing, common in Windows environments | Prefer modern versions, require signing/encryption as needed, restrict shares and ACLs |
| NFS | Network filesystem access | Enforce supported authentication, restrict exports/clients, segment networks, and verify filesystem permissions |
| rsync over SSH | File synchronization over an SSH channel | Verify host keys, restrict modules/paths, write permissions, and delete behavior |
| Object storage API | Object upload/download over HTTPS APIs | Least-privilege IAM, bucket policies, object versioning, signed requests, and public access blocks |

### 3.1. SFTP and SSH

SFTP uses SSH to protect transfer sessions. Clients must verify the server host key to confirm they are reaching the genuine server; client authentication via username/password or public keys is insufficient if the client skips server verification. Never disable host key checking in batch jobs to "avoid connection errors." Manage `known_hosts` or host certificates through trusted processes and update them when hosts change.

Each partner or workload should hold dedicated keys. Store private keys in secret managers/vaults or equivalent protected storage; restrict key-file read permissions, never send keys via email/chat, and maintain revocation procedures when personnel or partners change. Confine users to required directories, disable shell/port forwarding unless needed, and configure safe default file permissions.

### 3.2. FTPS and TLS

FTPS protects control and data channels with TLS depending on configuration. Verify both channels are properly encrypted, certificates are valid, and hostnames match. With passive mode, firewalls typically open a data port range; narrow that range and restrict source networks rather than exposing wide port ranges. Never verify TLS solely on the control channel and assume the data channel is protected.

### 3.3. HTTPS and API transfers

HTTPS protects data in transit when TLS is configured properly and clients verify certificates. It does not automatically enforce business authorization. Upload/download APIs still require identity, per-object/tenant authorization, size limits, content-type validation, rate limits, concurrency caps, and delete/list controls. For server-to-server transfers, consider mTLS or workload identity rather than static shared API keys.

### 3.4. SMB and NFS

Internal file shares still require segmentation and authorization. SMB shares can be accessed laterally if ACLs or group memberships are broad; signing protects message integrity while encryption protects session content per version/config capabilities. Avoid SMB1 and disable guest/anonymous access. For NFS, restrict exports/clients, enforce supported authentication, and avoid treating `root_squash` or any single option as sufficient protection. Inspect actual filesystem permissions alongside network paths.

## 4. Inventorying the file transfer surface

Each transfer flow should have a dedicated record capturing send direction, receive direction, identities, and destinations. One endpoint may serve multiple partners, yet it must map users, directories, bucket prefixes, and permitted operations explicitly.

| Group | Fields to record | Questions to answer |
|---|---|---|
| Identification | Transfer ID, workflow, environment, region | Which flow is exchanging files? |
| Business purpose | Purpose, data class, SLA, frequency | Why is transfer needed and which data is allowed? |
| Direction | Inbound/outbound, push/pull, sender/receiver | Which side initiates the connection? |
| Endpoint | Hostname, IP, port, URL, bucket/container | Which endpoint do files traverse? |
| Protocol | SFTP, FTPS, HTTPS, SMB, NFS, object API | Which version and protection settings apply? |
| Peer identity | Partner ID, service account, certificate, SSH key | Who is on the other side? |
| Host verification | SSH host key/certificate, TLS hostname | How does the client verify the server? |
| Authorization | Upload/download/list/delete, path/prefix, tenant | What can the identity do and on which objects? |
| Network | Source/destination zone, NAT, firewall, VPN | How is the connection path constrained? |
| Storage | Landing zone, staging, archive, destination | Where are files stored and for how long? |
| File policy | Type, size, naming, archive, checksum/signature | What content is accepted? |
| Automation | Scheduler, retry, trigger, MFT agent | What triggers the transfer? |
| Secret | Key/cert/token reference, rotation, expiry | How are credentials protected and revoked? |
| Integrity | Hash, signed manifest, object version, completion marker | How are file accuracy and completeness verified? |
| Observability | Audit, metrics, alerts, correlation ID | Can send/receive/download/delete actions be traced? |
| Ownership | Business owner, technical owner, partner contact | Who owns and reviews the flow? |
| Lifecycle | Active, exception, expiry, last review | Is the flow still needed? |

### 4.1. Inventory data sources

Combine MFT catalogs, SFTP/FTPS server configs, SSH authorized keys, TLS certificate inventories, DNS, IPAM, firewalls/NAT, VPN/ZTNA, object storage policies, bucket access logs, IAM, schedulers, ETL jobs, CI/CD, secret managers, and audit logs. Reconcile configs against live connections, file activity, and schedules.

Do not inventory only currently active traffic. A partner may transmit monthly; an emergency job may run once; signed URLs may be minted by another workflow; legacy accounts may retain permissions after flows stop. Hunt for scheduled, dormant, manual, and emergency transfers.

## 5. Mutual authentication and identity management

Secure file transfers require verifying both sender and receiver. Client authentication does not substitute for server verification. If a client connects to a spoofed server, credentials or data can leak even with public-key authentication.

Principles:

- Assign dedicated identities per partner, service, or workflow.
- Prefer SSH public keys/certificates, TLS client certificates, OAuth/workload identity, or strong protocol-appropriate mechanisms.
- Verify server host keys/certificates and hostnames; never bypass certificate or host-key mismatches.
- Eliminate anonymous, guest, or shared credentials.
- Scope credentials to a single endpoint, tenant, directory, or bucket prefix.
- Store private keys, tokens, and certificate private keys in secret managers/vaults or equivalent stores.
- Maintain expirations, rotations, revocations, and owners for every credential.
- Separate transfer accounts from OS, database, or cloud administration accounts.
- Enforce MFA/SSO on portals and admin consoles; for automation, use workload identity or managed per-flow keys/certs.

### 5.1. SSH keys and host keys

Client authentication keys prove the client holds the matching private key. Server host keys let clients verify the endpoint. These serve distinct roles; manage both:

- Never store client private keys in repositories or plaintext scripts.
- Install public keys strictly on the corresponding account/directory.
- Pin or verify host keys via CAs/trusted processes.
- Verify new host keys out-of-band during changes; never blindly accept new keys simply to clear warnings.
- Revoke old keys when partners migrate systems or terminate contracts.
- Audit unused keys and keys holding permissions beyond the transfer flow.

### 5.2. TLS certificates and mTLS

For FTPS/HTTPS, clients must check certificate chains, hostnames, validity periods, and intended usage. mTLS adds client certificates so the server authenticates workloads/partners. Manage CAs, issuance, rotation, revocation, and mappings from certificate subjects/SANs to partner identities. Never treat holding a valid certificate as authorization to upload into every directory.

## 6. Authorization by partner, directory, and object

After authenticating the peer, the server must strictly constrain allowed operations. Permission to upload to a directory must not automatically include listing, downloading, renaming, or deleting another partner's files.

Permission models should define:

- Can the partner upload, download, or both?
- On which directories/prefixes can they operate?
- Can they list filenames or metadata?
- Can they overwrite, rename, delete, or create subdirectories?
- Can they re-download uploaded files or receive only acknowledgments?
- Can they access another tenant's or workflow's files?
- Which outbound files are sent to the partner and who approves them?

For SFTP, use chroot or appropriate virtual directories to confine filesystem views; inspect OS permissions across all parent directories and symlinks. For object storage, scope IAM/resource policies by bucket, prefix, object, and action; avoid granting `ListBucket` or broad wildcards unless needed. For SMB/NFS, pair share/export policies with ACLs and filesystem permissions.

### 6.1. Separating inbound, processing, and outbound directories

Never share one broadly readable/writable directory across all partners and workflows. Separate zones by partner, tenant, direction, and state—for example:

```text
/transfer/
  /partner-a/
    /inbound/
    /outbound/
    /archive/
  /partner-b/
    /inbound/
    /outbound/
    /archive/
  /internal-processing/
    /quarantine/
    /ready/
```

This layout is illustrative only. Access must be enforced via accounts, filesystem ACLs, bucket policies, or the storage control plane; directory names alone do not create security boundaries. Partners must never list or access internal, quarantine, or another party's archive directories.

### 6.2. Path traversal and symlinks

Never concatenate client-supplied filenames directly into filesystem paths. Canonicalize and validate paths post-decoding, strip/reject anomalous path separators/encodings per policy, generate server-assigned object IDs, and ensure final paths resolve within the granted root. Watch for symlinks, hardlinks, and time-of-check/time-of-use races between validation and opening files. Whenever possible, use storage APIs operating on server-managed object keys rather than arbitrary paths.

## 7. Network exposure and segmentation

File transfer endpoints are frequently exposed to partners or external networks, so place them in controlled ingress zones. Never grant a transfer server broad access to application networks or datastores merely to receive files.

Principles:

- Place SFTP/FTPS gateways or MFT edges in appropriate DMZ/transfer zones.
- Open only required ports/protocols from registered source ranges whenever possible.
- Restrict outbound connections from transfer servers to exact workflow destinations/ports.
- Separate transfer endpoints from management interfaces and admin consoles.
- Use private connectivity, VPN, or ZTNA for flows not requiring public access.
- Block partners from routing directly to databases, internal file shares, or management ports.
- Audit NAT, passive FTPS port ranges, load balancers, and IPv4/IPv6.
- Record owners, purposes, and expirations for temporary firewall rules.

### 7.1. DMZs and landing zones

A transfer gateway can accept files in the DMZ and forward them via a separate internal flow to staging. Partner accounts write only into the landing zone; internal importers use distinct identities to retrieve and process files. Never mount inbound directories directly into production applications with shared write permissions.

### 7.2. Outbound controls

A compromised transfer job could exfiltrate data to unintended destinations. Enforce destination allowlists, DNS/hostname verification, egress firewalls/proxies, and recipient approval policies. Never let users enter arbitrary hostnames into job configurations holding access to sensitive data.

## 8. Integrity, authenticity, and transfer confirmation

Channel encryption protects data in transit, but it does not prove a file is complete or originated from an authorized source. Verify integrity at receipt and bind outcomes to a specific object/file version.

Mechanisms:

- Compute hashes such as SHA-256 at sender and receiver and compare over an authenticated channel.
- Use signed manifests containing filename/ID, hash, size, batch ID, sender, recipient, and timestamp.
- Use digital signatures when source authenticity and tamper-resistance are needed; manage signing/verification keys separately.
- Use object versions or immutable IDs to prevent verdicts from binding to different versions.
- Record byte counts, transfer statuses, and completion timestamps.
- Verify files are closed/complete prior to consumer processing.

A hash is not a signature. If an attacker can alter both file and checksum over the same channel, the checksum does not prove origin. HMAC or digital signatures can authenticate manifests when keys are protected and receivers verify identity/key version.

### 8.1. Incomplete file transfers

Prevent consumers from processing files while uploads are still in progress. Upload to temporary names and atomically publish/rename upon completion if storage guarantees atomicity, or use completion markers/manifests after verification. In object storage, rename/atomicity semantics differ from traditional filesystems; use versioning, conditional writes, or commit markers per service capabilities.

### 8.2. TOCTOU and file replacement

TOCTOU arises when the file inspected differs from the file processed or released. For example, a scanner clears object version A, yet another upload overwrites the same key before the importer reads it. Bind scan verdicts to file ID, version, and hash; consumers must read the exact verified version. Never rely solely on filename, path, or timestamp.

## 9. File naming, formats, and archive handling

Filenames can contain path separators, control characters, differing Unicode normalizations, or spoofed extensions. Never use filenames as unique identities. Generate server-side transfer IDs/object IDs and retain normalized original names strictly as metadata.

Required controls:

- Business-driven format allowlists; never accept arbitrary file types by default.
- Cross-check extensions, MIME types, and file signatures/magic bytes where supported.
- Validate structure with proper parsers rather than relying solely on extensions.
- Cap file sizes, file counts, entry counts, and total decompressed bytes.
- Cap archive depth, compression ratios, CPU, RAM, and timeouts.
- Block path traversal, absolute paths, and unauthorized symlinks/hardlinks.
- Handle encrypted/password-protected files per policy; never auto-mark unscannable files clean.
- Never execute macros, scripts, or embedded objects when merely storing or reading data.

Extract archives inside isolated temporary directories with quotas and least privilege. Every extracted entry must be identified, path-checked, and processed like a newly uploaded file. Never extract into shared directories or directories served directly by web servers.

## 10. Landing zones, quarantine, and release

Inbound flows should separate newly arrived files from files approved for processing. A reference state model:

- **Receiving:** transfer session active; file unreadable by consumers.
- **Received:** transfer complete with ID/version/hash assigned.
- **Quarantined:** file isolated for inspection.
- **Validated:** provenance, integrity, format, and baseline policies passed.
- **Released/ready:** specific file version authorized for consumer handoff.
- **Rejected:** file violates policy or cannot be processed safely.
- **Revoked:** previously released file pulled back after new findings.
- **Archived/deleted:** file reached end of retention lifecycle.

Release only after provenance, permission, integrity, file-type, and policy-mandated AV/CDR checks succeed. Rejected files must retain no public URLs or regular consumer access paths.

### 10.1. Permissions by state

| State | Sending partner | Importer/scanner | Business consumer | Operations/security |
|---|---|---|---|---|
| Receiving | Write strictly to transfer session | Not yet processed | No access | Monitor status |
| Received/quarantined | Cannot edit; may upload new version per policy | Read exact object/version | No access | Controlled review |
| Validated | Cannot self-release | Finalize checks | No access if approval needed | Inspect evidence |
| Released | Access strictly per contract rights | Cannot overwrite approved version | Read exact approved version | Can revoke |
| Rejected/revoked | Cannot reuse old object | Analyze per workflow | No access | Incident/retention workflow |

### 10.2. Never serve inbound files directly

Never store unverified files in webroots or public buckets. When downloads are required, serve through authenticated endpoints or signed URLs scoped to the specific object, appropriate expiration, and current state. Never issue URLs before policy checks finish.

## 11. Outbound transfers and data-leak prevention

Outbound transfers carry risks of wrong recipients, wrong tenants, or unapproved channels. Before sending, verify recipient, data type, purpose, sharing authorization, and approved destination.

Controls:

- Destination allowlists by partner, hostname, bucket, account, and path.
- Verify recipient identity/host key/certificate prior to transmission.
- Classify data and apply DLP/redaction/tokenization as needed.
- Require approvals for sensitive data, large batches, or new recipients.
- Separate permissions to generate files, approve contents, and transmit files.
- Log file ID/hash, recipient, timestamp, and transfer outcome.
- Encrypt file contents when protection must hold at rest on the destination.
- Never send decryption passwords over the same channel as encrypted files.
- Maintain recall/notification procedures when wrong deliveries occur or recipients are compromised.

TLS protects transport, yet recipients can still store or forward files. For sensitive data, evaluate post-receipt permissions, retention, encryption at rest, and sharing agreements.

## 12. Credential, key, and secret lifecycles

Transfer credentials often live long-term in scripts or job schedulers. An exposed private key can allow persistent access until revoked. Manage credentials as assets with owners and lifecycles.

Principles:

- Dedicated key/certificate/identity per partner or workflow; avoid cross-environment reuse.
- Store secrets in vaults/secret managers and inject via workload identity where feasible.
- Never hard-code passwords/private keys in scripts, container images, repositories, or CI logs.
- Scope secret read permissions per job; do not let all operators read all keys.
- Rotate on schedule and on events; revoke immediately on suspected leaks or ended partnerships.
- Track expirations for certificates, SSH keys/certs, and tokens.
- Review account permissions after partner, endpoint, or owner changes.
- Protect MFT configuration backups/exports because they may hold credential references or sensitive routing rules.

If password-based auth is permitted by exception, use unique passwords stored in vaults, restrict source networks, enforce MFA/gateways where supported, and enforce rotation/lockout policies. Never transmit passwords over the file transfer channel itself.

## 13. Automation, retries, and anti-replay

Batch transfers typically retry automatically on timeouts or dropped connections. Retries can produce duplicate files, overwrites, or repeated business processing. Define idempotency by transfer ID and file version.

Controls to evaluate:

- Unique transfer IDs and end-to-end correlation IDs.
- Idempotency keys bound to source, batch, and object version.
- Explicit rules when a filename reappears.
- Conditional create/overwrite policies and versioning.
- Retry counts, backoff, timeouts, and dead-letter/manual review.
- Completion markers or manifests distinguishing complete files.
- Business duplicate detection based on ID/hash.
- Anti-replay on signed manifests/webhooks using timestamps, nonces, or event IDs.
- Confirming receiver outcome before the sender deletes source files.

Do not delete source files immediately after sending the last byte without reliable acknowledgment and state reconciliation. Conversely, do not retain failed or temporary transfers indefinitely; enforce retention and cleanup per policy.

## 14. Logging, auditing, and monitoring

Audits must answer who sent or received a file, via which protocol/endpoint, which file, when, using which identity, and with what outcome. Traceability does not require logging file contents or credentials.

Information to record:

- Transfer ID, file/object ID, hash, size, and version.
- Verified sender/receiver identities, partner ID, and tenant.
- Source/destination endpoints, protocol, and direction.
- Start/end timestamps, byte count, status, and retry count.
- Authentication, host verification, and authorization outcomes.
- File type, validation/scan results, and quarantine reasons.
- Approving actor, change/ticket references, and exception IDs.
- Object paths/prefixes as controlled metadata.
- Consuming systems and triggered downstream jobs.

Never record passwords, private keys, access tokens, full signed URLs, or sensitive payloads in logs. Use structured logs, redaction, access controls, retention, and synchronized clocks. Ship transfer server logs to centralized logging where partner accounts cannot modify or delete them.

Useful metrics and alerts:

- Connections from new or unexpected IPs/identities/host keys.
- Repeated authentication failures, key mismatches, or certificate expirations.
- Spikes in upload/download volumes or anomalous file sizes.
- Signed URLs generated for buckets/objects/recipients outside allowlists.
- Files overwritten, renamed, or deleted post-release.
- Transfer jobs running off-schedule or exceeding retry thresholds.
- Files read by consumers prior to release.
- Outbound destination changes or sensitive data sent to new recipients.
- Growing quarantine backlogs, parser errors, storage quotas, and transfer failures.
- Credentials/keys/certificates nearing expiry or persisting past partner offboarding.

## 15. Scoped file transfer testing

Testing must define allowed endpoints, partners, accounts, directories/buckets, protocols, source IPs, destinations, and file types. Use test accounts and synthetic files; never upload real sensitive data or live malware to production.

Appropriate verification steps:

1. Reconcile inventories against DNS, firewalls/NAT, transfer servers, MFT, buckets, and schedulers.
2. Verify live protocols and TLS/SSH configs; test server certificate/host-key validation.
3. Test valid identities, revoked identities, and unauthorized actions.
4. Verify each partner accesses only granted paths/prefixes and permitted operations.
5. Test list/download/delete/overwrite policies, not just uploads.
6. Verify incomplete uploads cannot be read by consumers.
7. Verify hashes/manifests, object versions, and acknowledgments bind to the exact file.
8. Test unusual filenames, path traversal, and symlinks using safe fixtures in a lab.
9. Verify file size limits, archive entry limits, expanded size caps, timeouts, and quotas.
10. Test retries, duplicates, replays, and mid-transfer disconnects.
11. Verify inbound quarantine and outbound destination allowlists.
12. Test signed URL expirations, object scopes, and overwrite behaviors per provider.
13. Review log redaction, audit completeness, and alerts.
14. Verify key rotations, host-key changes, and partner offboarding workflows.

Never scan or attempt logins against out-of-scope partner endpoints. Never attempt brute force, server exploitation, archive bombs, or live malware transfers in production. When testing parsers, malware scanners, or resource limits, use harmless fixtures in approved isolated environments.

## 16. Finding prioritization and remediation guidance

| Finding | Potential impact | Initial remediation |
|---|---|---|
| Unencrypted FTP over untrusted networks | Credential and content exposure | Migrate to properly configured SFTP, FTPS, or HTTPS |
| Clients skip SSH host-key/TLS cert checks | Connecting to spoofed servers or MITM | Enable peer verification and manage trust anchors |
| Shared keys/passwords across multiple partners | Hard revocation and broad exposure on leak | Per-partner identities, rotation, and revocation |
| Accounts holding shell or broad filesystem access | Uploads escalate to host access | Chroot/virtual directories, least privilege, disable shell/forwarding |
| Partners can list/download/delete another party's files | Data leakage or sabotage | Separate accounts/paths/prefixes and enforce ACLs |
| Files processed before upload completes | Parsers read truncated files or inconsistent state | Temporary objects, completion markers, and release gates |
| Inbound files stored in webroots/public buckets | Unchecked files publicly accessible | Private landing zones and quarantine |
| Missing hash/version binding | Files swapped post-inspection | Hashes, immutable object versions, and version-pinned releases |
| Overly broad or long-lived signed URLs | Bearer URL abuse | Scope object/method, shorten expiry, and protect URLs |
| Uncontrolled path traversal or symlinks | Reads/writes outside granted directories | Server-generated object IDs, path containment, and link policies |
| Unbounded archives | Resource exhaustion or path traversal | Cap entries, depth, expanded size, and timeouts |
| Arbitrary user-supplied outbound destinations | Data exfiltration to unauthorized servers | Destination allowlists, approvals, and egress controls |
| Non-idempotent retries | Duplicate files or repeated business actions | Transfer IDs, idempotency, versioning, and reconciliation |
| Missing audits/partner offboarding | Undetected anomalous access or stale credentials | Central audits, owners, and revocation workflows |

Assign high priority to public endpoints, shared credentials, flows carrying sensitive data, upload permissions into auto-processed directories, outbound transfers to new recipients, or transfer servers holding broad internal network reachability. Strong transport encryption cannot compensate for broken authorization or overly broad storage policies.

## 17. Example inventory of an inbound SFTP flow

The example below describes a partner uploading files to a dedicated drop zone, after which an internal importer retrieves files via a separate identity. Values illustrate inventory structure only.

```yaml
file_transfer:
  id: TRANSFER-PARTNER-A-IN-001
  purpose: receive-daily-settlement-files
  direction: inbound-push
  partner:
    id: partner-a
    owner_team: partner-integrations
    identity: partner-a-sftp-user
  endpoint:
    protocol: sftp
    hostname: transfer.example.internal
    port: 22
    exposure: restricted-transfer-zone
    source_allowlist: partner-a-approved-egress
    host_key_verification: pinned-and-managed
  authentication:
    client_identity: dedicated-ssh-public-key
    private_key_storage: managed-secret-vault
    shell_access: disabled
    port_forwarding: disabled
  authorization:
    upload_path: /partner-a/inbound/
    list_scope: partner-a-only
    download: prohibited
    delete: prohibited
    overwrite: prohibited
  storage:
    landing_zone: private-partner-drop
    quarantine: isolated-file-quarantine
    object_versioning: enabled
    public_access: disabled
  file_policy:
    allowed_types:
      - csv
    max_size: policy-defined
    archive_files: rejected
    checksum_manifest: required
  processing:
    completion_marker: required
    consumer_before_release: prohibited
    malware_and_schema_validation: required
    importer_identity: partner-a-importer-limited
  integrity:
    server_side_hash: required
    bind_to_object_version: true
    duplicate_detection: enabled
  observability:
    audit: enabled
    credential_values_in_logs: prohibited
    alert_on_new_source: enabled
  lifecycle:
    state: active
    credential_review: policy-defined
    last_reviewed: "2026-11-28"
```

During verification, confirm the SFTP user is genuinely confined to its directory, lacks shell/port forwarding, cannot list or read other partners' files, uses dedicated managed keys, has client-verified host keys, and that the importer reads only completed objects. Fields marked `policy-defined` must be reconciled against live configuration.

## 18. Example approved outbound flow

For outbound flows, generate files inside an export zone, validate data and recipients, and only then transmit to registered endpoints.

```mermaid
flowchart TD
    A[Approved export job] --> B[Create immutable export object]
    B --> C[Classify and validate data]
    C --> D[Recipient and destination authorization]
    D --> E{Approval required?}
    E -->|Yes| F[Owner approval and audit]
    E -->|No| G[Transfer service]
    F --> G
    G --> H[Verify TLS certificate or SSH host key]
    H --> I[Transfer and verify checksum]
    I --> J[Receiver acknowledgment]
    J --> K[Record delivery and retention state]
```

Approvals may not be needed for every minor file, yet rules must be defined by data class, new recipients, operation types, and impact. Never allow export jobs to alter destinations or transmit to arbitrary hostnames solely from payload values.

## 19. Partner lifecycles and change management

File transfer flows frequently outlive the projects that created them. Partners may change IPs, hostnames, host keys, certificates, personnel, directories, or receiving systems. Without inventory updates, stale configurations become ownerless access paths.

Reference lifecycle:

1. **Registration:** record business purpose, partner, owner, data class, and direction.
2. **Design:** select protocol, endpoint, network zone, identity, and storage zone.
3. **Approval:** confirm paths, actions, recipients, retention, and data controls.
4. **Provisioning:** issue dedicated keys/certificates, store in vault, and configure rotation.
5. **Deployment:** configure allowlists, ACLs, landing zones, validation, and auditing.
6. **Operations:** monitor transfers, file integrity, retries, recipients, and quotas.
7. **Review:** audit keys/certs, endpoints, source ranges, permissions, and ongoing need.
8. **Changes:** verify new host keys/certificates out-of-band, update DNS/firewalls, and run scoped tests.
9. **Offboarding:** stop jobs, revoke credentials, remove routes/ACLs, handle leftover files, and verify access is gone.

Changes that trigger reviews include new partners, endpoint changes, host-key/certificate rotations, new directories/bucket prefixes, data-class changes, new outbound recipients, MFT agent updates, firewall openings, retention changes, or automated workflow edits. Exceptions require owners, rationale, scope, compensating controls, and expiration dates.

## 20. File transfer inventory checklist

- [ ] All inbound/outbound, push/pull, manual, and scheduled flows are listed.
- [ ] Every flow has a business purpose, partner, owner, data class, and consumer.
- [ ] Exact protocols are identified: SFTP, FTPS, HTTPS, SMB, NFS, rsync, or object APIs.
- [ ] Unencrypted FTP is prohibited over untrusted networks.
- [ ] Clients verify SSH host keys or TLS certificates/hostnames.
- [ ] Every partner/workflow has a dedicated identity, key/certificate, and clear lifecycle.
- [ ] Private keys, tokens, and signed URLs do not appear in source code, scripts, or logs.
- [ ] Authorization scopes upload/download/list/delete/overwrite by partner, tenant, and path.
- [ ] SFTP users lack shell/forwarding unless needed; filesystem views are confined.
- [ ] Buckets/shares/prefixes are private and ACLs are verified across storage and filesystems.
- [ ] Transfer gateways reside in appropriate network zones; ingress/egress use allowlists.
- [ ] Inbound files are staged in landing/quarantine zones; consumers cannot read pre-release.
- [ ] File type, size, archive, path, symlink, and parser policies are defined.
- [ ] Hashes/signatures/manifests and object versions bind to the exact processed file.
- [ ] Completed uploads use completion markers or safe publishing mechanisms.
- [ ] Retries, duplicates, replays, overwrites, and acknowledgments follow explicit rules.
- [ ] Outbound recipients/destinations are allowlisted and approved per data class.
- [ ] Signed URLs enforce appropriate scope and expiry; single-use is never assumed unless supported.
- [ ] Credential rotation, host-key/certificate changes, and partner offboarding have procedures.
- [ ] Audits record sender, receiver, endpoint, file ID/hash, status, and actor.
- [ ] Logs exclude passwords, private keys, tokens, full signed URLs, or sensitive payloads.
- [ ] Testing uses only endpoints, partners, accounts, files, and environments within approved scope.
- [ ] Exceptions record owners, rationale, expiration dates, and compensating controls.

## Conclusion

File transfer is an integration surface capable of ingesting or distributing data across users, internal systems, partners, and cloud environments. Inventorying must encompass endpoints, protocols, mutual identities, directory/object permissions, network paths, landing zones, automation, and recipients. SFTP/FTPS/HTTPS protect transfers effectively only when peers are verified and authorization is scoped; hashes must bind to object versions, while signatures or HMAC provide origin proof when keys are properly managed. Separating inbound, quarantine, ready, and outbound zones; blocking processing of incomplete files; constraining paths/archives; and enforcing idempotency, acknowledgments, and auditing prevent misdirected writes, replays, and data leakage. Managing keys, host keys, certificates, partners, and exceptions across their lifecycles ensures every transfer flow maintains an owner, bounded scope, and verifiable control evidence.
