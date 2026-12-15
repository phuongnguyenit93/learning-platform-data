# Public Storage Inventory: Inventorying Publicly Accessible Storage

Modern applications commonly store uploads, images, documents, backups, logs, analytics data, and deployment artifacts in cloud storage services. Some data must be distributed publicly, such as product images or website JavaScript files. However, a misconfiguration can expose internal documents, backups, customer data, or configuration files unexpectedly.

A **public storage inventory** is a verifiable catalog of storage assets potentially reachable from the Internet, the public access paths leading to them, and the policies governing who can read, list, upload, modify, or delete data. In attack surface management, this catalog informs the organization where data is published, why publication is needed, who is accountable, and when access permissions must be reviewed.

Inventorying must encompass both assets intentionally designed to be public and assets potentially exposed via configuration, policies, ACLs, endpoints, CDNs, or sharing links. An Internet-reachable URL alone is insufficient to conclude that underlying data permits anonymous access; actual access paths and effective permissions must be verified.

## 1. Public Storage and Forms of Exposure

Public storage can take the form of object storage, static website hosting, file shares, artifact repositories, content delivery systems, or storage services exposed to the Internet through a gateway. Common forms include:

- **Object storage:** buckets, containers, or namespaces holding objects such as images, documents, backups, and logs. Service examples include Amazon S3, Azure Blob Storage, and Google Cloud Storage.
- **Static website hosting:** storage regions directly serving HTML, CSS, JavaScript, images, or downloadable content to visitors.
- **File storage:** file shares or NFS/SMB systems connected over the Internet, VPN, gateways, or partner networks. Both network reachability and per-directory/file permissions must be recorded.
- **Backups, snapshots, and archives:** data copies, VM images, disk snapshots, database exports, or long-term archives. These assets can hold sensitive data despite not being designed to serve end users.
- **Storage origins behind a CDN or application:** storage without its own public domain whose contents are distributed through a CDN, reverse proxy, API, or custom URL.
- **Artifact and package storage:** registries or repositories distributing packages, images, build outputs, and technical documents. Some artifacts must be public; others are meant solely for developers or deployment systems.

Not every storage service with an Internet address makes data public. Distinguish these concepts:

| Status | Meaning | Verification Question |
|---|---|---|
| **Public endpoint** | The service has an endpoint or routing path reachable over the Internet | Does the endpoint respond from the Internet and to which sources is it restricted? |
| **Public read** | Unauthenticated users can read objects or files | Can content be downloaded without authentication? |
| **Public list** | Unauthenticated users can list object names, directories, or contents | Can resource listings or metadata be viewed? |
| **Public write/upload** | Unauthenticated users can create or write data | Can files be uploaded or existing content overwritten? |
| **Public delete** | Unauthenticated users can delete data | Can objects or contents be deleted? |
| **Authenticated external access** | External Internet users can access after authenticating or receiving authorization | Which identities are accepted, and are permissions bounded and still valid? |

Read, list, write, and delete permissions carry different impacts. A bucket allowing public product-image downloads without listing may be a valid design. A store permitting public writes can be abused to host unauthorized content, replace distributed files, or incur costs. Therefore, "public" status must be described by specific permissions, resource scope, and access conditions.

## 2. Inventory Scope: Finding the Right Asset Types

A catalog covering only buckets managed by the cloud team can miss exposure paths via CDNs, file shares, snapshots, or stores created independently by product teams. Define scope by both asset type and access path.

### 2.1. Storage Assets to Find

Depending on architecture, the catalog may include:

- Buckets, containers, object namespaces, and static website endpoints.
- File shares, volumes, NFS/SMB gateways, and file-transfer services.
- Snapshots, backups, data exports, archives, and cross-account or cross-region replicas.
- Log stores, telemetry stores, analytics data, and data lakes.
- Artifact stores, packages, container images, and build files.
- Stores owned by application teams, data teams, vendors, or other cloud accounts associated with the service.

Record assets at an actionable level of granularity. For object storage, a single bucket may hold multiple datasets with different classifications and access requirements. Where needed, supplement with key prefixes, directories, or critical datasets so permissions and sensitivity across all objects are not collapsed into one generic label.

### 2.2. Access Paths to Inspect

Do not inspect only the storage service's default endpoint. An asset can be accessed via:

- Cloud provider public endpoints.
- Custom domains, static website endpoints, or URLs embedded in websites.
- CDNs, reverse proxies, API gateways, or intermediary applications.
- Time-limited signed URLs (pre-signed URLs or signed URLs) issued to users.
- File-sharing mechanisms or tokenized links.
- Connections over VPNs, peering, private endpoints, or partner gateways.

Signed URLs can grant recipients access for a time window without logging in again with an organizational account. This is conditional access, not permanent anonymous read access. Still, a leaked signed URL can be used until expiration or revocation if the service supports revoking it. Thus, record lifetime, permission scope, issuance method, and where links are stored or shared.

CDNs also create a separate access layer requiring inspection. An origin may be access-restricted while the CDN distributes content publicly by design; conversely, the origin may still be directly reachable if network or authentication policies do not enforce proper boundaries. Maps must show both the CDN and origin along with their relationship.

## 3. Data Sources for Discovering Storage

Do not rely on a single source. Combine configuration management, cloud data, development systems, and access evidence to minimize missed assets.

| Source | Information Collectible | Limitations to Note |
|---|---|---|
| Cloud asset inventory or resource management APIs | Accounts, projects, buckets, containers, regions, states, and configurations | May miss accounts outside read-permission scope |
| CSPM and cloud configuration scanners | Public access policies, ACLs, encryption, logging, and misconfiguration findings | Results depend on integration scope and tool rules |
| Infrastructure as Code (IaC) | Planned configurations, storage modules, policies, and CDN origins | Declared configs may differ from deployed state |
| Cloud audit logs and configuration history | Who changed policies, ACLs, endpoints, or access permissions and when | Log retention and coverage may vary |
| DNS, CDN, load balancers, and API gateways | Domains, origins, routes, and content delivery paths | A domain may point to multiple services or change over time |
| Repositories and pipelines | Bucket references, file-fetch URLs, upload steps, and deployment configs | A URL string in code should not be treated as proof the asset is still active |
| CMDB, app catalogs, and owners | Business context, accountable teams, and criticality | May be stale or omit automatically provisioned assets |
| Access logs and flow logs | Access sources, timestamps, actions, and usage volume | Absence of logs does not prove the asset is unreachable |

Whenever an asset is discovered, record the discovery source and collection timestamp. If two sources disagree, keep an unverified status and assign an owner to reconcile rather than arbitrarily picking one result as truth.

## 4. Process for Building a Public Storage Inventory

### Step 1: Define Scope and Accountability

Specify organizations, cloud accounts, projects, subscriptions, environments, regions, applications, and vendors in scope. Identify teams authorized to manage configurations and teams owning data. Document unobservable accounts or regions so readers understand catalog limitations.

Scope may include third-party-operated assets if their content or distribution paths serve the application. For vendor assets, record contacts, data-sharing agreements, and evidence the organization can obtain.

### Step 2: Collect Assets from Approved Sources

Extract storage lists from cloud asset inventories, management APIs, CSPM, IaC, and CMDBs. Reconcile against CDN, DNS, gateway, repository, and pipeline configs to uncover stores missing from the main catalog. Distinguish active assets, decommissioned assets, replicas, and temporary assets.

Endpoint reviews or active access checks must be strictly limited to organization-owned or explicitly authorized assets. Do not expand scanning to other organizations' address ranges or storage simply because they are discoverable from the Internet.

### Step 3: Determine Access Paths and Effective Permissions

For each asset, inspect endpoints, domains, CDNs, origins, gateways, sharing links, and authentication mechanisms. Read policies, ACLs, public access blocks, network policies, and object- or file-level permissions where supported.

Record these capabilities separately:

- Whether anonymous users can read objects.
- Whether anonymous users can list objects, directories, or metadata.
- Whether anonymous users can upload, overwrite, or delete.
- What authenticated external users can do and under which roles.
- What permissions signed URLs or sharing links grant, which resources they cover, and when they expire.
- Whether access is restricted by IP, network, identity, device posture, or distribution layer.

Effective permissions can emerge from multiple policy layers. A seemingly private ACL does not guarantee the asset is non-public if a bucket policy, identity policy, CDN, or intermediary application still grants access. Evaluate combined results under the specific service's permission model.

### Step 4: Verify with Appropriate Evidence

Cross-check configuration against observed behavior within authorized scope. Use cloud management tools, policy analyzers, access logs, or a non-mutating check request against an organization-owned endpoint. Record the test identity or condition, timestamp, access path, and result.

Do not bulk-download content merely to prove a store is reachable. If read access must be verified, prefer a non-sensitive test object or provider-supported permission evaluation tools. Do not test upload, overwrite, or delete against production assets without prior approval and impact controls.

### Step 5: Classify Data and Required Publicity Level

Determine what content types reside in the store: public data, internal data, personal data, financial data, credentials, configurations, logs, backups, or partner-contracted data. Reconcile against data classification policies and publication intent.

Even a store designed to be public requires content inspection. Product images may belong in public distribution, yet the same bucket could accidentally hold data exports, logs, or configuration backups. When content groups have differing requirements, separate storage regions or apply distinct permissions per appropriate scope.

### Step 6: Assign Owners and Remediation Decisions

Each finding needs a technical owner, data owner or publication approver, business rationale, decision to keep public or restrict, deadline, and remediation status. Do not close a finding solely because a team says "this bucket is for the website"; confirm the actual contents, permissions, and distribution paths.

### Step 7: Update When Assets or Policies Change

Automatically re-collect when storage is created or deleted, ACLs/policies change, static website hosting is enabled, CDN origins are added, sharing URLs are issued, or data moves across accounts. Periodically review stores lacking owners, clear purpose, verification, or legitimate usage.

## 5. Minimum Data Fields per Record

A useful inventory must allow others to identify the asset, understand access paths, and inspect evidence. Use these fields:

| Field | Content |
|---|---|
| Asset ID | Unique identifier of the bucket, container, file share, or storage repository |
| Name and service type | Resource name, provider, storage type, and function |
| Account and location | Account/project/subscription, region, environment, and related tenant |
| Application or service | System using the asset and business purpose |
| Owners | Technical team, data owner, and publication approver |
| Endpoints and access paths | Native endpoint, domain, CDN, gateway, origin, and related sharing URLs |
| Exposure status | Private, intentionally public, unexpectedly public, or unverified |
| Effective permissions | Read, list, upload/write, overwrite, delete, and authentication conditions |
| Resource scope | Entire store, prefix, directory, object, or specific dataset |
| Data classification | Data type, sensitivity level, and retention requirements |
| Controls | Public access block, policies, ACLs, encryption, logging, versioning, and network controls |
| Publication rationale | Business need, target audience, and expiration if applicable |
| Evidence | Configuration sources, logs, verification results, and approval tickets |
| Timestamps | Discovery date, last verification date, and next review date |
| Remediation status | Approved, needs restriction, in remediation, closed, or risk accepted |

Illustrative example record:

| Field | Illustrative Value |
|---|---|
| Asset ID | `STOR-PROD-014` |
| Asset | `web-assets-prod` — object storage |
| Application | Production retail website |
| Access path | CDN `static.example.test` → storage origin |
| Effective permissions | Public read on prefix `images/`; no public list/write/delete |
| Data | Approved public product images |
| Owners | Web Platform Team; content owner is E-commerce Team |
| Controls | Origin accepts connections only from CDN; access logging enabled |
| Decision | Intentionally public; review when content or origin changes |
| Evidence | Cloud policy, CDN configuration, and verification result on recorded date |

Domains and values in the table are example data only. In a real inventory, use resource identifiers and evidence from the organization's own environment.

## 6. Assessing Risk and Prioritizing Findings

Not every public asset is an incident. A product-image store approved for public read can be low risk if content is controlled and write permissions are restricted. A backup holding customer data with anonymous read access can have severe impact even if the endpoint is obscure.

When assessing, evaluate together:

- **Data sensitivity:** does content contain personal data, credentials, trade secrets, internal logs, or backups?
- **Exposed permissions:** public read, list, write, overwrite, and delete create distinct impacts.
- **Resource scope:** do permissions apply to one object, one prefix, or the entire store?
- **Reachability:** directly public endpoint, via CDN, via sharing link, or requiring additional conditions?
- **Discoverability:** is data indexed, are links widely shared, or do endpoints appear in public source code?
- **Business impact:** data exposure, website defacement, malware distribution, service disruption, contract breach, or unexpected cost.
- **Mitigating controls:** do encryption, authentication, network restrictions, logging, versioning, object lock, and approval workflows reduce likelihood or impact?
- **Evidence confidence:** do results come from current configurations, recent logs, or outdated documentation?

For example, two stores may both have public read yet differ sharply in risk: the first holds only approved images; the second holds database exports and logs containing tokens. Conversely, public write into a store holding only temporary files still introduces malicious-content, cost, and integrity risks. Priority must reflect data, permissions, and real impact rather than a bare `public` label.

## 7. Remediating and Reducing Exposure

When unintended access permissions are found, choose actions matching the data and operational impact:

1. **Confirm scope:** identify the resource, access paths, effective permissions, affected content, and when configuration changed.
2. **Reduce access permissions:** remove unnecessary public rights, enable public access blocks, tighten ACLs/policies, or require authentication per service design.
3. **Protect content:** move sensitive data to private storage, revoke or replace sharing links, and rotate secrets if evidence shows exposure.
4. **Control distribution paths:** review CDNs, caches, custom domains, and origins. When sensitive content was cached or distributed, evaluate cache purging and copy retention per platform capabilities.
5. **Preserve required evidence:** save configurations, logs, discovery timestamps, and remediation changes per organizational response procedures.
6. **Verify post-remediation:** re-check effective permissions across all known access paths and confirm legitimate business flows still work.
7. **Prevent recurrence:** update IaC, policy templates, review workflows, alerts, and guidance for resource-creating teams.

Do not mechanically disable all public distribution if the application relies on that content to operate. Identify which content truly must be public, constrain scope and permissions, and then inspect both the origin and distribution layers. If signs show unauthorized access to sensitive data, handle under the organization's incident response and notification requirements.

## 8. Example: Distinguishing Intentional Publicity from Unintended Exposure

An e-commerce platform uses three storage repositories:

| Store | Content | Access State | Initial Assessment |
|---|---|---|---|
| `product-media` | Approved product images | CDN serves public read; no public list/write | Potentially acceptable if owner and contents are accurate |
| `customer-export` | Customer data exports | Internet endpoint has public read due to broad policy | Critical exposure; restrict immediately and assess access |
| `app-backup` | Application backups | Service endpoint exists but requires identity and allowed network | Not publicly anonymous per current evidence; continue checking for unintended rights |

For `product-media`, the accountable team confirms the prefix contains only approved content and public access is read-only. For `customer-export`, the team revokes public permissions, preserves relevant logs, identifies data types, and investigates whether any access occurred during exposure. For `app-backup`, the team documents authentication and network conditions so subsequent reviews detect if policies change.

This example shows the inventory must reflect each asset's specific state and purpose. Simply noting "public bucket exists" fails to distinguish authorized content distribution from exposed data backups.

## 9. Continuous Monitoring and Governance Metrics

A public storage inventory quickly becomes stale if created once. Resources can be provisioned automatically by pipelines, permissions altered by policies, signed URLs generated on demand, and CDNs pointed at new origins.

Tie inventory updates to these events:

- Creating, deleting, renaming, or moving storage across accounts, projects, or regions.
- Enabling public access, static website hosting, new ACLs, or new policies.
- Changing CDN origins, custom domains, gateways, or cache configurations.
- Creating sharing links, signed URLs, or new file-transfer integrations.
- Introducing new data into a store, changing classification, or changing retention periods.
- Changing owner, vendor, or application status.

Useful metrics include:

- Percentage of storage assets with owners and data classifications.
- Count of unapproved public read/list/write/delete stores.
- Count of public assets with unverified content or purpose.
- Count of active sharing links or signed URLs exceeding policy lifetimes.
- Count of assets with endpoints or origins not yet in the inventory.
- Time from exposure discovery to confirmation and remediation.
- Percentage of findings re-verified after configuration changes.

Metrics must be interpreted alongside scale and data type. A drop in public store count does not automatically prove risk dropped if remaining public permissions are broader or hold more sensitive data. Preserve source, timestamp, and confidence for each result so managers understand report limitations.

## 10. Common Mistakes

- **Inventorying buckets while ignoring distribution paths:** CDNs, custom domains, signed URLs, or gateways can create separate access paths.
- **Equating public endpoints with public data:** endpoints may require authentication or network restrictions; verify effective permissions.
- **Checking only read permissions:** list, write, overwrite, and delete each carry distinct impacts requiring evaluation.
- **Checking only store-level policies:** permissions can be granted at object, prefix, ACL, identity, or CDN layers.
- **Ignoring backups and snapshots:** backup data is often highly sensitive and reviewed less frequently than live application data.
- **Failing to classify content:** mixing public files and internal data in one store leads to overly broad permissions.
- **Believing encryption equals privacy:** encryption at rest does not stop authorized readers or public permissions from accessing content decrypted by the service.
- **Lacking owners and verification timestamps:** findings go unresolved and the catalog loses trust.
- **Skipping post-remediation verification:** policies may change while CDNs, sharing links, or alternate paths remain active.

## 11. Self-Check

1. Should a bucket with an Internet endpoint that requires a valid identity be recorded in a public storage inventory? How would you describe its exposure status?
2. Why must public read, public list, public write, and public delete be separated when assessing a store's permissions?
3. If the storage origin is restricted while a CDN serves content publicly, which components and evidence must the inventory record?
4. A store contains public images while also having a prefix containing internal logs. How would you classify and redesign its permission scope?
5. After removing a public policy, which access paths and evidence must be verified before closing the finding?

When you can answer these questions, you can build an inventory of Internet-reachable storage, accurately describe permissions and access conditions, distinguish intentional publication from unintended exposure, and tie every finding to data, owners, and evidence. This is an essential part of inventorying the attack surface across cloud and data supply chains, enabling evidence-based hardening prioritization and change tracking.
