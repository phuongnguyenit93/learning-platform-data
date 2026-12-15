# Data exfiltration path

A data exfiltration path is the route by which data is taken outside an organization's control boundary, from its original source to staging points, transport channels, and final receiving destinations. This path may pass through a legitimate API, a compromised user account, a cloud workload, a public storage repository, a SaaS service, email, a backup system, or an outbound connection that operations teams have not yet identified. Data leaving a system does not automatically constitute exfiltration: a data export flow can be legitimate business activity if it has a valid purpose, authorized actor, scope, approval, and appropriate safeguards. Risk arises when data is accessed, aggregated, transferred, or stored outside approved policies.

An exfiltration path is rarely a single request. It can involve multiple steps: compromising or abusing an identity; discovering data; expanding privileges; collecting data in an intermediate location; compressing or encrypting; transmitting through an ordinary-looking channel; and erasing tracks or maintaining access. Some attacks use direct network channels; others abuse legitimate features such as export, sync, file sharing, backups, webhooks, API tokens, or third-party apps. Consequently, merely blocking a port or scanning for malware is insufficient to control leakage paths.

In attack surface management, you must map from data assets to destinations, identify principals and services able to read the data, document every intermediate hop, evaluate trust boundaries, control egress and sharing permissions, monitor anomalous read/collection behaviors, and maintain the capability to revoke credentials and block data flows when an incident occurs. Controls must be combined across data sources, identity, applications, storage, network, endpoints, SaaS, and telemetry. The objective is to minimize feasible exfiltration paths, give each path a clear owner and boundaries, detect deviations from baseline early, and preserve evidence during investigation.

## Learning Objectives

After this lesson, you will be able to:

- Explain data exfiltration paths and distinguish them from legitimate data transfers.
- Model chains of data sources, principals, staging points, transport channels, and destinations.
- Classify data and determine impact levels when exposed externally.
- Identify exfiltration paths across applications/APIs, cloud storage, identities, endpoints, email, SaaS, backups, and CI/CD.
- Recognize risks from compromised credentials, overly broad permissions, public sharing, and service integrations.
- Identify trust boundaries, data owners, and control owners at each hop.
- Design least privilege, export approvals, egress policies, and data minimization.
- Combine DLP, CASB/SSE, CSPM, SIEM, auditing, and network telemetry.
- Detect collection, staging, unusual transfers, DNS/HTTPS anomalies, and abuse of legitimate channels.
- Build containment, scope analysis, recovery, and evidence preservation procedures.
- Design controlled exfiltration testing without accessing or transferring real data out of scope.
- Maintain inventories and regression tests for data paths after system changes.

## 1. Concepts and scope

### 1.1. What is data exfiltration?

Data exfiltration is the accessing and moving of data outside its intended control perimeter without authorization or out of compliance with approved purpose, scope, lifetime, or safeguards. Such data may include:

- Personally identifiable information, customer records, or HR data.
- Financial, payment, contract, and business intelligence data.
- Source code, designs, internal documents, and intellectual property.
- Credentials, API keys, tokens, certificates, and secrets.
- Database dumps, file exports, backups, snapshots, and object archives.
- Logs, traces, telemetry, crash dumps, and support bundles.
- Network configurations, system architectures, asset inventories, and operational information.
- Model data, prompts, training sets, embeddings, or analytical outputs.

Exfiltration can be carried out by external attackers, insiders, vendors, third-party apps, or compromised workloads. It can also stem from accidental misconfiguration, such as public buckets, non-expiring sharing links, or backups synced to personal accounts.

### 1.2. Distinguishing legitimate transfers from exfiltration

An authorized data flow requires:

- Specific business purpose.
- Identified data owner and receiving party.
- Verified principal or service identity.
- Minimal data scope.
- Approved destination and channel.
- Legal/contractual basis if regulated data is involved.
- Appropriate encryption, retention, and deletion.
- Auditing, approval, and revocation capability.

A flow becomes a risk when one or more of these conditions are violated. For example, an employee authorized to export reports for one customer is not permitted to download data for all other tenants; a service allowed to send invoices to a vendor is not allowed to transmit credentials or database backups.

### 1.3. Exfiltration is not just file upload

Common forms:

| Form | Example | Control points |
|---|---|---|
| Bulk export | Downloading a database or large report | Export permission, approval, volume |
| API extraction | Repeated API calls harvesting records | Scope, rate, object authorization |
| Cloud object copy | Copying objects to another bucket/account | IAM, bucket policy, auditing |
| SaaS sharing | Sharing documents to an external tenant | Sharing policy, OAuth, recipient |
| Email transfer | Sending attachments or content via email | DLP, recipient, classification |
| Endpoint copy | Syncing to USB or personal cloud | Device control, endpoint DLP |
| Backup export | Downloading snapshots or archives | Backup access, encryption, retention |
| Log/trace leakage | Writing payloads or tokens into telemetry | Redaction, access, retention |
| Service integration | Using external webhooks or connectors | Egress, scopes, vendor review |
| Covert channel | Abusing DNS or other protocols | Egress baseline, protocol analytics |

## 2. Modeling an exfiltration path

### 2.1. Phases

An exfiltration path may involve the following phases:

1. **Initial access** — attacker obtains initial access via phishing, credential reuse, vulnerability, compromised endpoint, or workload.
2. **Identity abuse** — using compromised sessions, tokens, service accounts, or roles.
3. **Discovery** — identifying data stores, APIs, tenants, buckets, databases, backups, and current permissions.
4. **Privilege expansion** — abusing overly broad permissions, trust relationships, or improper role assignments.
5. **Collection** — reading, querying, exporting, or syncing data from multiple sources.
6. **Staging** — gathering data into temporary storage, archives, caches, or an intermediate service.
7. **Transport** — transmitting via HTTPS, email, file sharing, object storage, APIs, DNS, or other protocols.
8. **Destination** — delivering data to external accounts, domains, tenants, storage, or unmanaged devices.
9. **Concealment/persistence** — deleting temporary files, altering logs, creating new tokens, or maintaining access for ongoing collection.

Not every incident includes all phases. A public bucket can expose data directly without staging; a leaked API key can allow immediate data downloads.

### 2.2. Overview diagram

~~~mermaid
flowchart LR
    A[Compromised identity or workload] --> B[Discovery and authorization abuse]
    B --> C[Data source: DB, files, SaaS]
    C --> D[Collection and staging]
    D --> E[Outbound channel]
    E --> F[External destination]
    G[Identity and access controls] -.-> B
    H[Data classification and DLP] -.-> C
    I[Egress and network policy] -.-> E
    J[Audit and detection] -.-> D
    J -.-> E
    J -.-> F
~~~

The diagram is a conceptual model. In real mapping, replace nodes with concrete services, accounts, storage, endpoints, network zones, and destinations; capture both synchronous and asynchronous flows.

### 2.3. Data exfiltration graph

A useful graph includes at least five node types:

- **Data asset:** databases, tables, objects, file shares, documents, backups.
- **Principal:** human users, service accounts, workload identities, OAuth apps.
- **Processing/staging:** query services, report generators, export jobs, caches, archives.
- **Channel:** APIs, HTTPS, email, brokers, file sync, removable media.
- **Destination:** approved partners, external SaaS tenants, public buckets, personal accounts, unknown hosts.

Edges describe relationships such as reads, exports, copies, shares, publishes, syncs, or downloads. Each edge should include permissions, data classification, owner, purpose, volume baseline, and audit source.

### 2.4. Trust boundaries

Mark boundaries where data:

- Leaves an application or tenant.
- Moves from production to non-production.
- Crosses from a private network to the public Internet.
- Moves from an organization tenant to an external SaaS tenant.
- Moves from a database to analytics or observability.
- Moves from a workload to the cloud control plane.
- Moves from a backup system to an archive or vendor.
- Moves from a managed endpoint to removable media/personal devices.
- Crosses from one jurisdiction/region to another.

At each boundary crossing, identify applicable policies, data owners, receiving parties, and evidence.

## 3. Data classification and blast radius

Protection cannot be prioritized without knowing which data is valuable and what happens if exposed.

### 3.1. Data classification

A sample taxonomy:

| Level | Description | Examples | Common requirements |
|---|---|---|---|
| Public | Approved for public release | Approved marketing content | Integrity and publication approval |
| Internal | Internal organizational use | Internal process documentation | Authenticated access |
| Confidential | Can cause harm if disclosed | Contracts, customer data | Least privilege, encryption, auditing |
| Restricted | Very high impact or strictly regulated | Credentials, payment data, sensitive personal data | Strong identity, strict access, monitored exports |

Classification names may differ across organizations. What matters is clearly defining criteria, owners, handling rules, and where they apply.

### 3.2. Identifying data owners and custodians

- The data owner decides usage purpose, classification level, and authorized recipients.
- The data custodian operates storage, backups, access policies, and retention.
- The application owner is responsible for code paths, APIs, and export features.
- The identity owner manages principals, roles, tokens, and federation.
- The network/security owner manages egress, gateways, and monitoring.
- The vendor owner manages contracts, integrations, and subprocessors.

Do not assume a database administrator is authorized to approve every export operation. Separate technical administration from data approval.

### 3.3. Impact assessment

Consider:

- Record count, size, and data types.
- Number of individuals, customers, tenants, or business units affected.
- Whether credentials could enable further privilege expansion.
- Whether the data can be used for fraud, impersonation, or competitive harm.
- Incident notification obligations or contractual requirements.
- Potential for data to be copied and retained in multiple places.
- Ability to revoke, delete, or restrict use of leaked data.

### 3.4. Prioritizing exfiltration paths

A qualitative model can be used:

**Priority = Data impact × Exposure × Access ease × Detection gap**

Score each factor on an internal scale, such as 1–5. This is a tool to order reviews, not a probabilistic formula or substitute for formal risk assessment. Paths to restricted data with public exposure, broad permissions, and weak auditing should be prioritized.

## 4. Inventorying data sources and read paths

### 4.1. Data source inventory

Include:

- Primary databases and read replicas.
- Data warehouses, lakes, and analytics platforms.
- Object storage, file shares, and document management systems.
- Search indexes, caches, and in-memory stores.
- Backups, snapshots, archives, and disaster recovery copies.
- Source repositories, artifact registries, and package stores.
- Identity directories and secret managers.
- SaaS applications and collaboration platforms.
- Logs, metrics, traces, crash dumps, and support bundles.
- Endpoint local storage and mobile application caches.

A data store may be replicated or exported automatically. Inventories must track copies and derived datasets, not just the primary source.

### 4.2. Read path inventory

For each source, document:

| Field | Question |
|---|---|
| Asset ID | Stable identifier of the data asset? |
| Owner | Who is accountable for the content? |
| Classification | Which data classification applies? |
| Read principals | Which users or services can read? |
| Read interfaces | API, SQL, console, export, sync, or file access? |
| Scope | One record, tenant, collection, or entire store? |
| Query controls | Row-level/column-level security, filters, limits? |
| Copy paths | Snapshots, replicas, caches, exports, backups? |
| Audit | Are reads/exports/downloads logged? |
| Retention | How long do copies persist? |

### 4.3. APIs and bulk reads

APIs can become exfiltration paths even without a download button. A caller can paginate, query across multiple filters, or call endpoints repeatedly.

Controls should include:

- Object-level authorization on every request.
- Tenant binding derived from the verified identity.
- Scope by action and field.
- Pagination and query cost limits.
- Rate limits by principal, tenant, and data asset.
- Dedicated bulk exports with approval and auditing.
- Detection of anomalous sequential access.
- Prevent clients from arbitrarily widening filters to read entire datasets.

Rate limits do not replace authorization. An attacker can harvest slowly to stay below thresholds; long-term baselines and multi-request correlation are needed.

## 5. Exfiltration via identity and credentials

### 5.1. Compromised credentials

Common sources:

- Phishing and session theft.
- Password reuse or weak passwords.
- Tokens in browser storage, logs, or URLs.
- API keys in repositories, images, or CI variables.
- Copied SSH keys/private keys.
- Leaked OAuth refresh tokens.
- Service accounts with long-lived secrets.
- Workload identities abused via SSRF or runtime compromise.

A valid credential can make exfiltration look like normal access. Therefore, detection must combine principal, device, workload, data access patterns, destination, and business context.

### 5.2. Least privilege

Grant permissions by:

- Specific principal.
- Specific data asset.
- Specific action.
- Field or row scope.
- Tenant/environment.
- Purpose and duration.
- Context such as device posture or approval.

Do not use one service account with read access to an entire database across multiple applications. Do not give report generators access to raw credentials or tables irrelevant to reporting.

### 5.3. Privileged access and JIT

Permissions to export large datasets or read restricted data may require just-in-time access. The workflow needs a request, purpose, data scope, approver, expiry, and audit. Requesters must not self-approve their own access. When the task finishes, revoke the role/session/token and verify access has ceased.

### 5.4. OAuth applications and delegated access

OAuth apps can read or sync data via APIs on behalf of users or tenants. Review:

- App publisher and owner.
- Requested scopes vs. actually granted scopes.
- Admin consent and user consent.
- Token lifetimes and refresh token policies.
- Data access and sharing behavior.
- External tenants/recipients.
- App installation and removal audits.
- Vendors/subprocessors and retention.

Do not accept broad scopes like reading all files or all mailboxes if the use case only needs one folder or one mailbox. Periodically review apps without an owner or no longer in use.

## 6. Exfiltration via applications and APIs

### 6.1. Application export features

Legitimate export features can be abused when:

- Users can export across multiple tenants.
- Backend fails to check object ownership.
- Export jobs run under an overly broad service account.
- Jobs store files in public object storage.
- Download links never expire.
- Links can be forwarded to anyone.
- Temporary files are not deleted.
- Auditing or approvals are missing.
- Exports can be invoked via API outside the UI.

Export flow design should separate permissions to request, approve, generate, download, and share.

### 6.2. Export controls

- Verify data owner and business purpose.
- Limit records, fields, tenants, and timeframes.
- Enforce approval based on classification/volume.
- Use minimally scoped job identities.
- Encrypt files at rest and in transit.
- Generate short-lived signed URLs bound to appropriate audiences/recipients.
- Never use public buckets.
- Watermark or record export metadata when needed.
- Delete temporary files per retention policy.
- Audit from request through download and expiration.

### 6.3. GraphQL, search, and reporting APIs

Aggregation endpoints can allow querying multiple sources. Check resolvers, field-level authorization, query depth/cost, pagination, and tenant scope. Do not rely on the frontend hiding fields. For reporting, prefer materialized views or datasets stripped of sensitive data rather than granting raw database access.

### 6.4. Webhooks and callbacks

Outbound webhooks can transfer data to caller-configured endpoints. Allow only approved destinations; validate domains and resolve IPs per policy; handle redirects safely; disallow destinations pointing to metadata or private services. Limit payloads and redact sensitive fields. Inbound webhooks also require signature verification to prevent forged triggers for data exports.

## 7. Exfiltration via cloud and object storage

### 7.1. Public exposure

Common flaws:

- Public buckets/containers caused by ACLs or policies.
- Objects shared via non-expiring links.
- Overly broad cross-account policies.
- Snapshots or backups copied to external accounts.
- CDN origins or static hosting exposing objects.
- Access points with policies out of sync with the bucket.
- Storage keys or SAS tokens with excessive permissions.

### 7.2. Storage controls

- Block public access by baseline, except for approved exceptions.
- Use private endpoints and network policies where appropriate.
- Scope IAM by principal, prefix, bucket, and action.
- Separate read, write, list, delete, and policy administration.
- Disable ACLs where the platform supports safer policy-based access.
- Encrypt at rest with clear key ownership.
- Audit object reads, downloads, policy changes, and sharing.
- Use lifecycle policies to delete temporary objects.
- Detect anomalous cross-account replication or copies.
- Review lifetimes of signed URLs, SAS tokens, and pre-signed requests.

### 7.3. Cloud account and organization boundaries

A service might copy data to another bucket within the same cloud provider. Controls must consider accounts, subscriptions, projects, organizations, regions, and owners. Do not check only public Internet exposure. Cross-account trusts, replication roles, and data transfer services are all exfiltration paths requiring inventory.

### 7.4. Snapshots and backups

Backups often hold complete data and are accessed less frequently. Review snapshot create/share/copy/restore permissions, encryption keys, cross-region replication, backup vaults, retention locks, and access logs. Separate backup operations privileges from backup content read privileges. Do not assume an immutable backup is confidential if multiple principals can download or restore it.

## 8. Exfiltration via network and egress

### 8.1. Egress paths

Egress is traffic leaving a workload, network zone, or organization. Each workload should have an inventory of dependencies and legitimate destinations. Unrestricted egress lets a compromised service send data to previously unknown hosts.

Review:

- Public Internet egress.
- NAT gateways and firewalls.
- HTTP/HTTPS proxies.
- DNS resolvers and outbound DNS.
- Service mesh egress gateways.
- Cloud NAT, transit gateways, and peering.
- VPNs and private connectivity.
- SMTP relays.
- File transfer services.
- Remote support/tunnels.
- SaaS/API integrations.

### 8.2. Egress controls

- Default-deny egress at appropriate workloads/segments.
- Allowlist destinations by service, domain, port, and purpose.
- Use authenticated, logged proxies/gateways.
- Block unnecessary protocols.
- Restrict DNS resolvers and monitor new domains.
- Apply data-aware inspection where lawful and feasible.
- Separate production, staging, and developer egress.
- Require exception owners, expiries, and reviews.
- Monitor volume, destination novelty, and unusual timing.
- Avoid overly broad allowlists such as all domains of a cloud provider when only a specific API is needed.

Egress policies must balance security and operations. An allowlist change can affect legitimate dependencies; test in appropriate environments and monitor false positives.

### 8.3. HTTPS and TLS

HTTPS is a legitimate channel for many services, so looking solely at port 443 cannot distinguish good transfers from bad ones. Use proxy telemetry, destination reputation, identity, SNI/hostname where appropriate, request metadata, volume, and endpoint/application DLP. TLS inspection impacts privacy, certificate pinning, and security; deploy only under approved policies, laws, and architectures.

### 8.4. DNS and covert channels

DNS is necessary for operations yet can be abused as a data transport channel. Indicators may include unusual query volumes, high domain entropy, long labels, elevated NXDOMAIN rates, or a workload querying rare domains. Do not conclude exfiltration from a single metric alone; correlate asset owner, process, DNS resolver logs, endpoint telemetry, and threat intelligence.

### 8.5. Network segmentation

Separate data stores, management planes, user-facing services, backups, and external integrations. Restrict which services can connect to data sources and egress gateways. Segmentation reduces paths, though it does not replace authorization, encryption, or data classification.

## 9. Exfiltration via email, collaboration, and SaaS

### 9.1. Email

Email can move files externally via attachments, cloud links, forwarding rules, or mailbox delegation. Review:

- External recipient and domain policies.
- Auto-forwarding rules.
- Mailbox delegates and shared mailboxes.
- OAuth apps with mailbox read permissions.
- Attachment sizes/types and DLP.
- Link sharing and expirations.
- Bulk downloads or mailbox exports.
- Admin eDiscovery/export access.

### 9.2. Collaboration and file sharing

Collaboration platforms can share content through links, guest accounts, external workspaces, sync clients, and app integrations. Controls:

- External sharing defaults.
- Anonymous link policies.
- Guest invitations and expirations.
- Domain allow/block lists.
- Download/sync restrictions.
- Sensitivity labels and DLP.
- App consent and connector scopes.
- Auditing of shares, downloads, syncs, and permission changes.
- Reviewing external collaborators who no longer need access.

### 9.3. SaaS connectors and third-party apps

Connectors can sync data across multiple systems. Evaluate vendor, publisher, scopes, data location, retention, subprocessors, incident response, and deletion. Use app allowlists, admin consent workflows, and periodic access reviews. When a connector loses its owner, revoke consent/tokens and verify data deletion per agreement.

### 9.4. Browsers and endpoint sync

Browser extensions, desktop sync clients, and mobile apps can pull data down to endpoints. Govern extensions, device posture, local caches, clipboard, printing, screen capture, and offline storage by risk. Do not allow unmanaged devices to access restricted data unless policy explicitly permits it.

## 10. Exfiltration via endpoints and physical devices

### 10.1. Local copies

A user or process may save data to Downloads, temp directories, local databases, browser caches, or removable drives. Review endpoint DLP, device management, disk encryption, EDR, and local admin rights.

### 10.2. Removable media

USBs and removable media can create leakage or infection paths. Policies may include block-by-default, allowlists of encrypted devices, read-only modes, approvals, device IDs, and auditing. Exceptions need an owner, expiry, and business purpose.

### 10.3. Printing, clipboard, and screen capture

These channels are difficult to observe fully through network telemetry. Use sensitivity labels, endpoint controls, watermarking, access policies, user awareness, and document-handling workflows. Choose controls proportional to the data; do not assume all data types require identical surveillance.

### 10.4. Mobile devices

Control managed/unmanaged devices, app protection, local backups, offline caches, copy/paste to personal apps, and remote wipe. Restricted data should have dedicated download and retention policies.

## 11. Exfiltration via backups, logs, and observability

### 11.1. Backups and archives

Backups can contain database dumps, credentials, attachments, and data deleted from primary systems. Copies may persist longer than source retention. Review backup operators, restore operators, archive tiers, replication, and vendor access.

### 11.2. Logs and traces

Logs are often treated as operational data yet may contain:

- Authorization headers or session tokens.
- Query strings containing PII.
- Request/response bodies.
- SQL parameters.
- Emails, phone numbers, or customer identifiers.
- Secrets in exceptions or debug output.
- File contents or prompts.
- Internal hostnames, IPs, and architecture metadata.

Apply structured logging, pre-write redaction, field allowlists, sampling, and access controls. Do not rely on redacting after logs have already been shipped to external systems.

### 11.3. Telemetry pipelines

Telemetry may be sent to SaaS vendors or multiple workspaces. Inspect endpoints, data residency, tenants, API keys, retention, subprocessors, and support access. Separate security audits from telemetry analytics when protecting integrity and access.

### 11.4. Crash dumps and support bundles

Crash dumps can contain memory, tokens, or payloads. Support bundles must be generated selectively, redacted, encrypted, and shared via expiring channels. Avoid automatically shipping full bundles to vendors without reviewing data content and contracts.

## 12. Exfiltration via CI/CD and software supply chain

### 12.1. Pipeline identities

Build agents often have access to repositories, artifacts, secrets, and production environments. If a job executes untrusted code while holding strong credentials, an attacker can use the pipeline as a path to extract secrets or data.

Controls:

- Separate build/test/deploy/signing identities.
- Never supply production secrets to untrusted pull requests.
- Use short-lived workload identities.
- Protected environments and approvals.
- Runner isolation and ephemeral runners where appropriate.
- Artifact access policies.
- Secret masking does not replace withholding secrets.
- Audit artifact downloads and secret accesses.

### 12.2. Artifact and package registries

Review pull/export permissions for packages, container images, source archives, debug symbols, and build artifacts. An artifact may contain config files, embedded keys, or test data. Apply access controls, provenance, scanning, and retention.

### 12.3. Repositories and code search

Source code may hold sample data, test fixtures, credentials, internal endpoints, and sensitive schemas. Enforce team-based repository access, branch protection, secret scanning, and history reviews. When a secret is committed, deleting it from HEAD does not revoke the exposed secret; rotate it and assess clones/forks/caches.

## 13. Sample attack paths

### 13.1. Compromised user account → SaaS export

1. Attacker compromises a session or OAuth token.
2. Token carries broad scopes permitting document reads.
3. Attacker locates workspaces and folders holding confidential data.
4. Data is downloaded or external sharing links are created.
5. Data is synced to an external tenant.

Control points: phishing-resistant MFA, session protection, OAuth scope reviews, external sharing restrictions, download telemetry, DLP, and token revocation.

### 13.2. Compromised workload → cloud object storage

1. Application vulnerability permits code execution in the workload.
2. Workload identity has list/read permissions across all buckets.
3. Attacker uses the workload identity to query objects.
4. Data is copied to a destination outside the organization.
5. Outbound traffic passes over legitimate HTTPS.

Control points: per-service workload identities, bucket/prefix scoping, object read audits, egress policies, anomaly detection, and incident revocation.

### 13.3. Public export link → external download

1. User is authorized to generate reports.
2. Export job writes a file to storage.
3. Signed URL has no expiration or overly broad scope.
4. Link is forwarded or exposed in logs.
5. Unauthorized parties download the file.

Control points: short-lived URLs, recipient binding where feasible, least privilege, encryption, download auditing, deletion, and link revocation.

### 13.4. Backup operator → snapshot copy

1. Principal has backup management permissions.
2. Those permissions include reading, copying, and sharing snapshots.
3. Snapshots contain full production data.
4. A snapshot is copied to an external account.
5. Object-level audits or cross-account alerts are absent.

Control points: separate backup administration from data access, vault locks, cross-account policies, encryption key separation, snapshot copy audits, and dual approval.

### 13.5. CI runner → secrets → data store

1. An untrusted pull request runs in a runner authorized to read secrets.
2. Secrets are used to call a database or storage.
3. Runner is abused to access data.
4. Data leaves via pipeline logs/artifacts or outbound connections.

Control points: ephemeral runners, untrusted job isolation, OIDC federation, no production secrets in PR context, egress restrictions, and artifact auditing.

### 13.6. Log pipeline → third-party observability

1. Application logs full request headers.
2. Tokens or PII are written into logs.
3. Agent ships logs to a SaaS workspace.
4. Vendor users or other workspaces can view the data.
5. Data persists longer than source retention.

Control points: redaction at source, schema allowlists, vendor reviews, workspace access controls, retention, and deletion verification.

## 14. Prevention: multi-layered controls

### 14.1. Data-layer controls

- Row-level and column-level security.
- Field masking/tokenization.
- Database views for reporting.
- Dedicated read replicas with restricted scopes.
- Export quotas and approvals.
- Query auditing and anomaly detection.
- Encryption at rest and key separation.
- Data retention and deletion.
- Classification metadata attached to assets.

### 14.2. Identity controls

- MFA and phishing-resistant authentication for sensitive privileges.
- Least privilege and separation of duties.
- JIT/PAM for bulk exports and admin reads.
- Short-lived tokens and workload identities.
- OAuth consent reviews.
- Session revocation and credential rotation.
- Periodic access reviews.
- No shared accounts.

### 14.3. Application controls

- Server-side authorization on every API.
- Tenant/object ownership validation.
- Rate limits and query cost limits.
- Export workflows with approvals.
- Short-lived signed links.
- Input validation and SSRF protection.
- Data minimization.
- Idempotency and auditing.
- Do not expose unnecessary debug/export endpoints.

### 14.4. Storage and cloud controls

- Private-by-default.
- Block public access.
- IAM by bucket/prefix/object/action.
- Cross-account access reviews.
- Snapshot/backup policies.
- Key ownership and encryption.
- Object-level auditing.
- Lifecycle and temporary file cleanup.
- CSPM/configuration drift monitoring.

### 14.5. Network and egress controls

- Risk-based default-deny egress.
- Proxies/egress gateways.
- Domain/service allowlists.
- DNS logging and anomaly detection.
- Network segmentation.
- Block unnecessary protocols.
- Rate/volume baselines.
- External destination inventories.
- Exception expirations.

### 14.6. Endpoint and SaaS controls

- Managed device requirements.
- Endpoint DLP/EDR.
- Removable media policies.
- Browser extension governance.
- SaaS sharing restrictions.
- CASB/SSE visibility.
- OAuth app governance.
- External collaborator reviews.
- Local disk encryption and remote wipe.

## 15. Detection and telemetry

No single indicator proves exfiltration. Combine identity, data access, endpoint, application, storage, DNS, proxy, firewall, and SaaS audits.

### 15.1. Data access signals

- Principal reading data outside job duties.
- Sharp spikes in accessed records or objects.
- Multiple tenants or partitions read in a short span.
- Queries showing unusual sequential patterns.
- Large exports outside business hours.
- User downloading many files not previously accessed.
- Service account accessing new tables or buckets.
- Read access occurring shortly after role elevation.

### 15.2. Staging signals

- Large archives or temporary files appearing in unusual paths.
- Many objects copied to an intermediate bucket.
- Export jobs producing volume above baseline.
- Data warehouse queries creating unscheduled new datasets.
- Temporary files not deleted per retention.
- A service reading from many sources and writing to a rarely used destination.

### 15.3. Egress signals

- New destinations or rare domains.
- Steep increases in outbound byte volume.
- Workload transmitting data at unusual hours.
- Unusual DNS query entropy/volume.
- TLS connections to endpoints missing from dependency inventories.
- Unusual SMTP or file transfers.
- Increases in cross-region/cross-account transfers.
- Increases in SaaS external sharing or downloads.

### 15.4. Identity signals

- Logins from new devices/locations preceding bulk exports.
- Newly granted broad OAuth consent scopes.
- Service account tokens used from different workloads.
- Refresh tokens persisting after a user leaves the organization.
- Role/permission changes immediately preceding data collection.
- Unusual MFA resets or recoveries.
- New API keys or access keys created prior to an egress spike.

### 15.5. Audit fields

Record:

- Event ID and synchronized timestamp.
- Actor/principal and principal type.
- Source asset/workload/device.
- Data asset, tenant, and classification.
- Action: read, list, query, export, copy, share, download.
- Record/object count and byte count where appropriate.
- Destination/service/recipient.
- Approval/ticket/purpose.
- Policy decision and outcome.
- Request/correlation/trace ID.
- Egress metadata and network zone.
- Credential/key ID reference, never secrets.

### 15.6. Correlation

Example detection rule logic:

- The same principal recently had an anomalous login,
- then reads many objects or across many tenants,
- next generates an export/archive,
- then transmits outbound to a new destination.

A linked sequence of events is typically far more valuable than an isolated byte threshold. Establish baselines by role, workload, business calendar, and data class to reduce false positives.

## 16. DLP, CASB, CSPM, and tool limitations

### 16.1. DLP

Data Loss Prevention can detect or block data based on classification, patterns, labels, destinations, and context. DLP can operate at endpoints, email, web, SaaS, or storage.

Limitations:

- Encryption, compression, and custom formats can make content hard to analyze.
- False positives can disrupt business workflows.
- DLP does not know every business purpose.
- Data can leave via unintegrated channels.
- Policies can be bypassed if service accounts or APIs are unmonitored.

### 16.2. CASB/SSE

CASB or Security Service Edge can provide visibility and policy enforcement for SaaS, user activity, app discovery, and external sharing. Integrate with identity, tenant context, DLP, and vendor governance.

### 16.3. CSPM/CNAPP

Cloud Security Posture Management and cloud-native security platforms can detect public buckets, permissive IAM, exposed snapshots, cross-account trusts, and configuration drift. Map findings to owners and data classifications to prioritize accurately.

### 16.4. SIEM/XDR

SIEM correlates events across identity, endpoints, networks, storage, and SaaS. XDR/EDR provides process/host telemetry. Detection quality depends on coverage, timestamps, asset identities, retention, and parsers. Do not treat having a tool installed as proof that exfiltration paths are fully monitored.

## 17. Controlling destinations and data sharing

### 17.1. Approved destination registry

Maintain a registry of destinations authorized to receive data:

- Organization/tenant/account ID.
- Domain, endpoint, or bucket.
- Receiving party and owner.
- Business purpose.
- Permitted data classification.
- Protocol and encryption requirements.
- Retention/deletion commitments.
- Region/residency.
- Contract/DPA reference if needed.
- Approval, review date, and expiry.

### 17.2. External sharing

- Disable anonymous links by default.
- Restrict recipient domains or tenants.
- Enforce expiration and recipient verification.
- Disallow external users from re-sharing unless needed.
- Log downloads and permission changes.
- Periodically review guests and shared links.
- Revoke access when contracts or projects end.

### 17.3. Third-party transfers

Before transferring data to a vendor, define data minimization, encryption, purpose limitation, access, subprocessors, retention, deletion, and incident notification. API keys must be dedicated per integration with narrow scopes. Do not send full production datasets if a vendor only needs a subset or synthetic data.

## 18. Responding when an exfiltration path is detected

### 18.1. Triage

1. Identify data asset, classification, and owner.
2. Identify involved principal, workload, or device.
3. Identify source, staging, channel, and destination.
4. Verify whether the transfer was approved.
5. Estimate data volume, time window, and affected tenants.
6. Preserve logs, traces, object metadata, endpoint evidence, and network flows.
7. Identify potentially compromised credentials or trust relationships.

Do not rush to delete files, revoke every service account, or shut down all egress if doing so destroys evidence or causes an uncontrolled outage. Coordinate with the incident commander and owners for orderly containment.

### 18.2. Containment

Depending on the confirmed path:

- Revoke sessions/tokens/API keys or workload identities.
- Disable OAuth apps or external sharing.
- Block signed URLs, public objects, or misconfigured access policies.
- Restrict export endpoints or bulk queries.
- Block specific destinations/egress.
- Isolate compromised workloads or endpoints.
- Pause abused connectors/sync jobs.
- Narrow database/storage permissions.
- Enable enhanced logging for involved assets.

Prioritize blocking the exact graph edge rather than blindly blocking the entire network. If data is still actively transferring, consider emergency containment per approved procedures.

### 18.3. Scope analysis

- Find earliest and latest access timestamps.
- Determine what data was read, exported, copied, or shared.
- Identify all receiving destinations and accounts.
- Check temporary files, archives, backups, and replicas.
- Look for new tokens/keys or role changes.
- Determine whether exposed data contained secrets.
- Check whether logs/traces leaked additional data.
- Identify vendors/subprocessors and downstream copies.
- Assess ability to delete, revoke, or restrict use of copies.

### 18.4. Recovery

- Rotate/revoke exposed credentials.
- Fix policies at source, API, storage, and egress.
- Delete or revoke invalid links/objects.
- Rebuild workloads from clean images if needed.
- Revalidate external integrations.
- Verify legitimate consumers before re-enabling flows.
- Add detection/regression tests.
- Update inventories, data flows, and risk records.
- Fulfill notification obligations per applicable policies, contracts, and regulations.

### 18.5. Lessons learned

Identify root causes: overly broad permissions, missing inventories, unapplied data classification, unapproved exports, public sharing, leaked secrets, unrestricted egress, telemetry gaps, or weak vendor controls. Each remediation requires an owner, deadline, evidence, and verification method.

## 19. Safe testing of data exfiltration paths

Testing must be restricted to approved assets, identities, data, and destinations. Prefer synthetic data or canary records; never extract real personal data externally just to prove capability.

### 19.1. Data path walkthrough

- Select a data asset and data class.
- Trace principals permitted to read it.
- Map query/export/copy/share paths.
- List staging and temporary storage.
- Document outbound channels and destinations.
- Identify log/audit sources.
- Verify owners and approvals for each hop.

### 19.2. Authorization tests

Using test identities:

- Users read only their own tenant.
- Services read only granted fields.
- Standard users cannot invoke bulk exports.
- Tenant admins cannot read other tenants.
- OAuth apps cannot exceed scopes.
- Expired/revoked tokens cannot read data.
- Export jobs do not use service identities broader than their purpose.
- Direct storage access is denied without permission.

### 19.3. Destination tests

- Upload synthetic canaries to an approved test destination.
- Verify destinations outside the allowlist are blocked.
- Verify signed links expire and are revocable.
- Verify external shares require approval.
- Verify cross-account copies trigger audits/alerts.
- Verify egress policies per workload identity.

### 19.4. DLP and detection tests

Use synthetic markers, not real data. Verify:

- DLP detects test labels or patterns.
- Alerts include asset, principal, and destination.
- Correlation IDs link application and network events.
- False positives are handled appropriately.
- Raw secrets or PII are never written into alerts.
- Alerts route to the right owner/on-call.

### 19.5. Backup/log tests

- Use test backups to verify read/copy/share permissions.
- Check log redaction with synthetic tokens.
- Verify support bundles contain no secrets.
- Verify retention/deletion of temporary files.
- Verify backup audits are protected from routine operational principals.

### 19.6. Stop conditions

Stop immediately if:

- Testing touches out-of-scope data or tenants.
- Real data is sent to an unapproved destination.
- There is risk of lockout, outage, or filling storage.
- Egress tests could impact third-party systems.
- Real credentials or private keys are discovered.
- Testing creates unintended side effects or sharing links.

Record asset ID, test principal, synthetic marker, endpoint, destination, timestamp, and correlation ID. Never store raw data, tokens, or secrets. Report to contacts per the Rules of Engagement.

## 20. Example: controlling customer data exports

A reporting service needs to generate a report for tenant A. The requester is a tenant analyst permitted to view only certain approved fields. The file is delivered via a short-lived signed link.

~~~yaml
data_export:
  id: tenant-report-export
  data_asset:
    name: customer-report-view
    classification: confidential
    owner: customer-data
  requester:
    identity: workforce_or_tenant_identity
    required_permission: report.export.request
    tenant_binding: required
  approval:
    required_for:
      - large_volume
      - restricted_fields
      - external_recipient
    separation_of_duties: true
  query:
    allowed_fields:
      - report_period
      - aggregate_metric
    prohibited_fields:
      - password_hash
      - access_token
      - payment_secret
    row_scope: requester_tenant_only
    max_records: policy_defined
  execution:
    service_identity: reporting-export-worker
    least_privilege: true
    audit: required
  storage:
    location: private_export_bucket
    encryption: required
    public_access: denied
    temporary_object_ttl: short_lived
  download:
    signed_url: true
    expiry: short_lived
    recipient_binding: required_when_supported
    download_audit: required
  egress:
    destination: approved_tenant_download
    default: deny
  monitoring:
    unusual_volume_alert: enabled
    external_share_alert: enabled
~~~

These fields are reference metadata, not a mandatory schema of any cloud provider or application. Map them into actual authorization engines, reporting services, approval workflows, object storage, signed URL services, egress controls, and SIEMs.

### 20.1. Request flow

1. Tenant analyst authenticates with a valid identity.
2. API checks permissions and tenant binding.
3. Policy determines allowed fields, row scope, and volume.
4. If required, approval is granted by another principal.
5. Export worker uses a dedicated service identity and queries a restricted view.
6. File is written to private encrypted storage.
7. Short-lived download link is issued per policy.
8. Download and expiration are audited.
9. Temporary file is deleted per lifecycle.
10. Detection correlates volume, requester, tenant, and destination.

### 20.2. Failure behavior

If the approval service, policy engine, or data classification lookup is unavailable, sensitive exports must be denied or queued pending review per policy. Never fall back to exporting all data. If a download link leaks, you must be able to revoke the object/link and identify downloads that occurred.

## 21. Common mistakes

**Monitoring only outbound bytes.** Slow transfers or legitimate API usage may stay below thresholds. Correlate identity, data reads, exports, and destinations.

**Blocking only unusual ports.** HTTPS, SaaS, and cloud APIs are legitimate channels. Control by identity, destination, data, and purpose.

**Allowing a service account to read the entire database.** Compromising one workload creates a huge blast radius. Separate identities and scope per data asset.

**Protecting only the primary database.** Replicas, backups, snapshots, caches, and exports can hold equivalent data. Inventory copies too.

**Assuming encrypted data cannot be exfiltrated.** Authorized principals can read plaintext and transmit it externally. Combine authorization, DLP, and egress controls.

**Public sharing links without expiration.** Links can be forwarded and persist indefinitely. Enforce expirations, recipient restrictions, auditing, and revocation.

**Not governing OAuth apps.** Third-party apps can hold broad scopes and long-lived refresh tokens. Review consent, owners, and usage.

**Not checking export APIs.** Hiding an export button in the UI does not block the API. Enforce server-side authorization and approvals.

**Logging full requests for debugging.** Logs can become a new leakage data store. Redact prior to shipping and restrict access.

**Backup operators having read access to all snapshots.** Operational rights can become data extraction rights. Separate backup control planes from data access.

**Trusting cloud-provider destinations as safe.** Cross-account buckets can still sit outside the organization. Verify account, tenant, region, and owner.

**Treating DLP as the sole solution.** DLP may miss protocols, encrypted payloads, or service APIs. Combine source controls and telemetry.

**Not tracking data flows after changes.** Adding connectors or services can open new paths. Review changes and update the graph.

**Containment immediately deleting all files.** This can destroy evidence and obscure scope. Preserve evidence and follow incident commander direction.

## 22. Data exfiltration path review workflow

A review cycle can follow this sequence:

1. Select a data asset and identify owner, classification, and business impact.
2. List principals, services, apps, and roles capable of reading the data.
3. Gather API, query, export, share, sync, backup, and replication paths.
4. Draw the graph: source → processing/staging → channel → destination.
5. Mark trust boundaries, tenants/accounts/regions, and external parties.
6. Check object/row/field authorization, OAuth scopes, and service identities.
7. Review public storage, signed URLs, snapshots, and cross-account policies.
8. Inspect email, SaaS, webhooks, endpoint sync, and removable media.
9. Assess egress, DNS, proxies, network segmentation, and external destinations.
10. Inspect logs/traces, crash dumps, support bundles, and CI/CD artifacts.
11. Verify DLP, CASB/SSE, CSPM, SIEM, and audit coverage.
12. Execute tests using synthetic data, test identities, and approved destinations.
13. Remediate excessive permissions, unauthorized destinations, and telemetry gaps.
14. Assign owners, exception expiries, and regression tests for each path.
15. Update the graph when new services, datasets, vendors, regions, or integrations are added.

Each path should have a status: approved, restricted, monitored, blocked, or unknown. Unknown paths to confidential/restricted data should be prioritized for clarification. Never let a destination, connector, or export job exist without an owner and purpose.

## Conclusion

A data exfiltration path is a chain of relationships linking data, principals, intermediate services, staging locations, transport channels, and destinations. Risk can flow through compromised credentials, abused legitimate APIs/exports, public cloud storage, backups, SaaS sharing, email, endpoint sync, log pipelines, or CI/CD. Effective defense requires data classification, complete inventories and graphs; asset/action/tenant-level authorization; least privilege; export and external sharing controls; egress policies; multi-layered DLP and telemetry; plus the ability to revoke credentials, invalidate links, and isolate workloads. Testing must use synthetic data and approved destinations. When every data flow has an owner, purpose, scope, destination, and evidence, organizations can minimize feasible leakage paths, detect anomalies early, and limit impact when an identity or workload is compromised.
