# Object storage: access control and protecting object data

Object storage is a storage model that holds data as independent objects inside a logical storage space, commonly called a bucket or container. Each object typically consists of data content, an identifier/key, and metadata. Applications access objects via cloud provider APIs or endpoints rather than operating directly on block devices or traditional filesystems. This model suits images, videos, documents, logs, backups, artifacts, analytics datasets, and static website content.

Object storage is a critical part of the **data store attack surface** because data can be accessed from many workloads, users, accounts, projects, or external services. An accidentally public bucket, overly permissive policy, leaked signed URL, service account with full read permissions, or mis-scoped replication can create a leakage path. Write permissions matter too: attackers can alter content, overwrite objects, inject malicious inputs into processing pipelines, or delete data and backups.

Within the **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE** module, inventorying object storage spans buckets/containers down to data groups, policies, identities, endpoints, encryption keys, replication, and lifecycle rules. The objective is to determine what data exists, who can read/write/delete/share it, which services process it, where copies are kept, and whether access evidence is recorded. Effective design combines data classification, least privilege, tenant boundaries, encryption, retention, logging, and distribution controls.

## 1. What is object storage?

In object storage, data is stored as objects. An object typically includes:

- **Object key/name:** identifier of the object within a bucket/container.
- **Object data:** actual content, such as an image, PDF file, archive, or backup.
- **Metadata:** descriptive details such as `Content-Type`, size, creation time, checksum, or custom metadata.
- **Version:** version of the object if versioning is enabled on the service.
- **Policy/context:** effective access permissions derived from identity policies, resource policies, ACLs, or equivalent mechanisms.

A bucket/container holds objects and is typically where policies, versioning, lifecycle, encryption, logging, replication, and network access are configured. Object key structures may resemble directory paths, yet in many systems they are flat identifier strings with prefixes. A prefix is not inherently a directory or a security boundary.

### 1.1. Object Storage vs. File Storage vs. Block Storage

| Model | Storage Structure | Common Access | Example Use Cases |
|---|---|---|---|
| Object storage | Objects with keys and metadata in buckets/containers | HTTP API, SDK, CLI, cloud endpoints | Images, documents, logs, backups, artifacts, data lakes |
| File storage | Files and directories in a filesystem tree | SMB, NFS, or file protocols | Shared drives, home directories, apps requiring filesystem semantics |
| Block storage | Data blocks presented as volumes | Block device attached to VM/server | OS disks, database volumes, transactional workloads |

Object storage offers massive scalability and tight integration with cloud services, but applications must respect provider API semantics, consistency, versioning, metadata, and policies. Never mount a bucket as a filesystem and assume rename, locking, or permission semantics match a file server.

## 2. Cloud provider models

Platforms use different resource hierarchies and terminology:

| Provider | Container | Object Identifier | Common Permission Mechanisms |
|---|---|---|---|
| AWS | S3 bucket | Object key | IAM policies, bucket policies, access point policies, legacy ACLs where enabled |
| Google Cloud | Cloud Storage bucket | Object name | Bucket/project IAM policies, uniform bucket-level access, or legacy compatibility ACLs |
| Microsoft Azure | Storage account and Blob container | Blob name | Azure RBAC, role assignments, container access levels, SAS, and Storage authorization mechanisms |

Do not treat AWS buckets, Google Cloud buckets, and Azure containers/storage accounts as identical resource tiers. An Azure storage account holds multiple services and containers; AWS S3 and Google Cloud Storage have their own models. When inventorying across multiple clouds, record exact resource levels, principals, policies, and endpoints.

## 3. Mapping the object storage attack surface

A typical object storage flow:

~~~mermaid
flowchart LR
    User["User / partner"] --> App["Application and API"]
    App -->|Upload / download| Bucket["Bucket / container"]
    Bucket --> Event["Event notification"]
    Event --> Worker["Worker / serverless processor"]
    Worker --> Scan["Scan / transform / index"]
    Scan --> Approved["Approved object store"]
    Approved --> CDN["CDN / download endpoint"]
    CDN --> Browser["Content recipient"]
    Bucket --> Backup["Replication / backup"]
    Bucket --> Audit["Access logs / audit events"]
    App --> Identity["Workload identity"]
    Identity --> Bucket
~~~

Trust boundaries to document:

- Users or partners submitting objects to the application.
- API authenticating callers and determining tenant/object scope.
- Workload identities accessing the bucket.
- Object storage enforcing policies and encryption.
- Event notifications triggering workers on untrusted data.
- Workers writing processed outputs to another storage tier.
- CDNs or signed URLs distributing objects externally.
- Replication copying data across accounts, projects, or regions.
- Audit/log pipelines recording access trails.

A bucket is rarely the end of a data flow. Objects may be copied, transformed, exported, replicated, indexed, previewed, or sent to third-party systems. Inventory all copies and consumers alike.

### 3.1. Discovery Sources

- Cloud asset inventories and resource managers.
- IaC repositories, storage modules, and deployment pipelines.
- Bucket/container policies, ACLs, and access points.
- IAM bindings, service accounts, managed identities, and role assignments.
- Storage access logs, data access audits, and event notifications.
- CDNs, static websites, custom domains, DNS, and signed URL services.
- Backup, replication, lifecycle, and data export configurations.
- Secret managers/KMS and key policies.
- Applications, SDKs, environment variables, and configured storage endpoints.
- Tickets/data catalogs documenting owners, classifications, and retention.

Checking IaC alone is insufficient. Buckets may be created manually, policies altered in consoles, or auxiliary objects/buckets created by managed services. Reconcile desired state against live cloud inventory.

## 4. Bucket and object inventory

Inventories should reflect assets, data, permissions, and distribution paths.

| Field | Details to Record |
|---|---|
| Storage ID | Full resource ID of the bucket/container/storage account |
| Provider and scope | Provider, organization/account/project/subscription, and region |
| Name and endpoint | Bucket/container name, endpoint, custom domain, and access point |
| Owner | Business owner, technical owner, and operations team |
| Purpose | Storage purpose and consuming applications |
| Data classification | Public, internal, confidential, restricted, or organizational tier |
| Data subjects | Personal, customer, financial, log, or system data types if present |
| Access model | IAM, resource policy, ACL, SAS/signed URL, access point, and public access |
| Principals | Users, groups, service accounts, workload identities, and external principals |
| Network exposure | Public endpoint, private endpoint, VPC endpoint, firewalls, and CDN |
| Encryption | TLS, encryption at rest, key type, KMS key reference, and key owner |
| Versioning/retention | Versioning, soft delete, object lock, legal hold, and lifecycle |
| Replication/backup | Destination, account/project, region, key, and retention |
| Events/integrations | Queues, functions, workers, data pipelines, and third-party consumers |
| Logging | Data access audits, storage access logs, retention, and log destinations |
| Public distribution | Website hosting, CDN, signed URLs, and cache policies |
| Lifecycle | Active, archived, migration, pending deletion, or decommissioned |
| Evidence/review | Policy snapshots, audit evidence, last review, and remediation owner |

Never store object contents, secrets, signed URLs, or tokens in the inventory. For sensitive data, record resource IDs, classified prefixes, data catalog references, and minimal metadata.

## 5. Data classification and storage purpose

The same policy cannot govern every bucket. Public website assets, database backups, security logs, and customer documents have distinct access, retention, and distribution needs.

A practical classification scheme may include:

- **Public:** approved publishable content, such as marketing images and public docs.
- **Internal:** organizational documents not intended for public Internet access.
- **Confidential:** customer data, contracts, internal reports, or sensitive business records.
- **Restricted:** credentials, backups containing sensitive data, regulated data, or high-impact secrets.

Tie classification to an owner and purpose. A bucket holding mixed data classes may need splitting into separate buckets/containers or prefixes with enforced policies. If using prefixes, verify policies actually constrain principals by prefix; a prefix name alone creates no permissions.

### 5.1. Separating Buckets by Trust Boundary

Separate buckets/containers when significant differences exist in:

- Sensitivity levels and authorized readers.
- Owning teams or data lifecycles.
- Production versus non-production environments.
- Public distribution versus private storage.
- Retention, legal holds, or object locks.
- Region/data residency.
- KMS keys and key administrators.
- Replication destinations or backup requirements.

Separate buckets allow independent policies, yet do not automatically isolate access if account/project IAM is overly broad or service identities hold permissions across all buckets. Evaluate effective access across every policy tier.

## 6. IAM, bucket policies, and ACLs

Object storage frequently involves layered authorization. A request can be governed by identity policies, bucket/container policies, access points, ACLs, organization policies, network policies, or provider-specific mechanisms.

### 6.1. Identity-Based and Resource-Based Policies

- **Identity-based policies:** attach permissions to users, groups, roles, service accounts, or principals.
- **Resource-based policies:** attach policies directly to buckets/containers/objects or access points.
- **ACLs:** legacy or supplementary per-object/per-bucket permissions in certain platforms/configurations.
- **Organization guardrails:** org/account/subscription-level policies restricting allowable actions.

A bucket policy can grant access to external accounts/projects. Conversely, an identity policy can grant bucket read access invisible when inspecting only the bucket policy. Analyze effective permissions using provider tools and check for external principals.

### 6.2. Least Privilege by Operation

Never collapse all storage permissions into a bucket-wide read/write role when an application needs a subset. Distinguish operations:

- Listing buckets or listing objects by prefix.
- Reading/getting objects and metadata.
- Creating/putting objects.
- Overwriting objects.
- Deleting objects or deleting versions.
- Getting/setting object ACLs or metadata.
- Setting bucket policies, CORS, lifecycle, replication, or website configurations.
- Managing encryption/key settings.
- Reading bucket inventories, access logs, or audit configurations.

An upload workload may only need object creation within its own prefix, without listing the whole bucket or deleting prior objects. An image-processing worker may need read access on an input bucket and write access on an output bucket, without changing bucket policies.

### 6.3. ACLs and Legacy Permission Models

ACLs obscure effective access because permissions attach per object or bucket outside the primary policies teams usually review. Where platforms support centralized permission management such as uniform bucket-level access or disabling ACLs, consider adopting it after verifying compatibility to reduce complexity.

Never toggle ACL modes abruptly on active buckets with dependent consumers. Before changing, inventory existing ACLs, granted principals, consuming apps, and migration behavior; then test and transition systematically.

## 7. Public access and bucket exposure

A public bucket can be legitimate for intentionally public content, whereas unintended public access is usually a critical finding. Risk goes beyond reading objects: public write allows defacing website assets, injecting malicious files into pipelines, or incurring high storage costs.

### 7.1. Paths to Public Access

- Bucket/container policies allowing anonymous principals.
- ACLs granting public access to buckets or objects.
- Access points or auxiliary endpoints with broad policies.
- Static website hosting endpoints.
- Overly broad or long-lived signed URLs/SAS tokens.
- Misconfigured CDN origin policies or custom domains.
- External IAM roles or federated principals granted access.
- Cross-account/project resource policies allowing unintended principals.
- Objects copied to public buckets or unprotected export areas.

### 7.2. Verifying Effective Public Access

Do not merely grep a policy line for `public` or wildcard principals. Verify:

1. Which anonymous or wildcard principals are permitted?
2. Are permissions list, read, write, delete, or policy admin?
3. Does the policy span the entire bucket or specific objects/prefixes?
4. Do any ACLs or access points grant extra access?
5. Do organization/account-level guardrails block public access?
6. Do CDNs, website hosting, or custom domains create separate access paths?
7. Are signed URLs/SAS active and shareable?
8. Do old public objects or cached copies persist after policies are fixed?

Having an Internet-reachable service endpoint does not mean objects are public. Cloud services often use public endpoints while enforcing authentication and authorization. Conversely, private networks do not protect objects if identities hold broad permissions or data is distributed via signed URLs.

### 7.3. Blocking Public Access by Default

For private data, enable the provider's public access prevention/block controls and enforce organization guardrails where applicable. Allow exceptions only for public buckets with documented owners, purposes, approved data, and review dates. Monitor policy/ACL changes and detect non-compliant new buckets.

## 8. Object keys, prefixes, and tenant isolation

Object keys are identifier strings. Applications often use prefixes to organize data by tenant, user, or content type, for example:

~~~text
tenant-a/uploads/2026/contract.pdf
tenant-b/uploads/2026/avatar.png
~~~

Prefixes aid organization, lifecycle rules, and policy conditions, yet are not security boundaries if the application trusts client-supplied key names.

### 8.1. IDOR Risks in Object Storage

Suppose an API accepts an object key from a client and generates a signed URL without checking that the object belongs to the caller's tenant. A user can swap keys to obtain URLs for another tenant's documents. This is an application-layer IDOR/BOLA vulnerability even when bucket policies are private.

Mitigations:

- Derive tenant/user identity from verified sessions; never trust client-supplied tenant IDs.
- Look up object ownership in protected metadata/databases or policy mappings.
- Generate object keys server-side or use unguessable IDs paired with real authorization.
- Verify per-object permissions before generating signed URLs or streaming downloads.
- Never treat unguessable UUIDs as substitutes for authorization.
- Scope list operations strictly by prefix and tenant.
- Use separate workload identities or policy conditions where supported.

### 8.2. Prefixes Do Not Replace Authorization

If an app lets callers supply both `tenantId` and `key`, an attacker can alter both. Bucket-policy prefix conditions only help when principals and conditions bind to trusted tenant identities. Never use client-declared labels, metadata, or object keys as proof of ownership.

### 8.3. Object Keys and Filenames

Avoid using user-supplied filenames directly as object keys whenever possible. Filenames can contain control characters, confusing Unicode, personal data, or strings affecting URLs/logs. Generate keys using server-side IDs and store validated original filenames as metadata if display is required.

## 9. Signed URLs, SAS, and capability links

Signed URLs (such as S3 presigned URLs or Google Cloud signed URLs) and Azure SAS are temporary credentials authorizing a specific set of operations on a resource. Anyone holding the URL/token can exercise those signed privileges within its validity window and scope without authenticating through the application's standard login flow.

This is useful for direct uploads/downloads, offloading backends, and avoiding issuing cloud credentials to clients. However, a signed URL acts as a **bearer capability**: whoever holds a valid URL can use it within its granted scope.

### 9.1. Scope and Lifetime

When issuing signed URLs/SAS:

- Scope to a single specific object or minimal range.
- Permit only required HTTP methods/operations, such as `GET` or `PUT`.
- Set short expirations aligned with actual operational need.
- Constrain content type, content length, or checksums where supported and appropriate.
- Never grant list-bucket or broad prefix access for single-object downloads.
- Require HTTPS.
- Never log full URLs to logs, analytics, tickets, or chat.
- Avoid placing signed URLs in query parameters of pages that may leak `Referer` headers where avoidable.
- Control who can sign URLs and which signing credentials are used.

### 9.2. Risks of Signed URLs

- URLs leaking via browser history, proxy logs, analytics, screenshots, forwarded emails, or referrers.
- Overly long lifetimes widening the window for leaked capability abuse.
- `PUT`-enabled URLs used to upload unintended objects or overwrite existing ones.
- Over-scoped URLs granting more operations than needed.
- Applications issuing URLs without checking tenant/object ownership.
- URLs remaining valid until expiration unless invalidated via platform-supported mechanisms.

Not every signed URL can be revoked individually on demand. Revocation options depend on signing credentials, keys, policies, objects, versions, and providers. Design short lifetimes and establish exposure response procedures.

### 9.3. Direct Uploads via Signed URLs

A secure upload flow:

1. Client logs in and requests an upload.
2. Backend verifies tenant, permissions, and allowed data types.
3. Backend generates a server-managed object key.
4. Backend issues a short-lived signed URL permitting `PUT` only on that exact object.
5. Client uploads the object directly.
6. Backend verifies upload completion, size, checksum, and metadata against policy.
7. Workers scan/inspect content before marking the object approved for use.
8. Unverified objects remain in a quarantine bucket or prefix, blocked from public distribution.

Never treat client upload completion as object approval. The backend must verify the actual object and processing status independently rather than trusting client callbacks.

## 10. Encryption and key management

Object storage generally supports TLS in transit and encryption at rest. These address different risks:

- **Encryption in transit:** protects data traveling between clients, applications, proxies, and storage endpoints.
- **Encryption at rest:** protects stored data on storage infrastructure per provider mechanisms.

Encryption does not replace authorization. If a principal is permitted to read an object via API, the service typically returns decrypted data. An encrypted bucket can still be public; a signed URL can still grant read access.

### 10.1. Server-Side Encryption

Common models:

- Provider-managed keys: the provider manages keys and rotation.
- Customer-managed keys (CMK/CMEK): the organization manages keys in KMS or equivalent services.
- Customer-provided keys: some services accept caller-supplied keys; lifecycle and availability require extreme care.

Choose based on compliance, data residency, key control, cost, and operational capacity. For sensitive data, define who can use keys, who administers policies, who can disable/destroy keys, and how recovery works.

### 10.2. Separating Key Usage from Key Administration

Separate encrypt/decrypt (`use`) rights from key/policy administration rights. If one principal can read data, alter key policies, and delete audits, the blast radius is severe. Enforce KMS auditing, key rotation, separation of duties, and approval-gated disable/destroy workflows.

When object storage uses keys in another project/account, verify cross-account/project grants and replication permissions. Disabling a key can break application reads or backups. Conversely, broad decrypt rights allow reading data unexpectedly if principals also reach ciphertext.

### 10.3. Client-Side Encryption

Client-side encryption encrypts data prior to upload. Storage sees only ciphertext, while keys/plaintext remain externally managed. This limits provider or storage-only principal exposure, yet complicates search, previews, malware scanning, key recovery, and sharing.

Designs must define:

- How keys are generated, distributed, rotated, and revoked.
- What metadata remains exposed despite encrypted payloads.
- How content is scanned/validated before or after encryption.
- Who can recover keys when personnel leave the organization.
- Whether ciphertext backups and key material are protected independently.

## 11. Versioning, soft delete, and deletion protection

Versioning retains object versions upon overwrite or deletion per service semantics. Soft delete or retention keeps objects for a window before permanent deletion. These mechanisms aid recovery from operator errors and certain ransomware incidents.

### 11.1. Versioning

With versioning enabled, new writes create new versions; deletes may create delete markers or logical delete states depending on platform. APIs may permit reading, deleting, or listing specific versions.

Controls:

- Determine which buckets require versioning.
- Restrict permanent version-deletion permissions.
- Check lifecycle rules governing noncurrent version expiration.
- Monitor version counts and storage costs.
- Protect version history from over-privileged principals.
- Verify applications do not accidentally read stale versions or overwrite metadata.

Versioning is not an independent backup. Principals with bucket admin rights can purge multiple versions or alter policies/lifecycles unless guardrails exist.

### 11.2. Object Lock, Retention, and Legal Hold

Some services offer retention policies, WORM (write once, read many), or legal holds preventing modification/deletion during a window. Governance modes may allow privileged overrides under conditions; compliance modes are stricter and resist shortening retention. Names and semantics vary by provider.

Before enabling:

- Confirm legal, contractual, and retention requirements.
- Distinguish default bucket retention from per-object retention.
- Define who can place/remove legal holds or override governance mode.
- Check interactions with replication, lifecycle, and post-retention deletion.
- Test recovery and decommissioning workflows.

Never set unnecessarily long retention periods just to feel safer; doing so raises costs and retains personal data longer than justified.

### 11.3. Independent Backups

Replication and versioning can propagate deletions or encrypted/overwritten objects depending on configuration. Ransomware-resilient backups require an independent admin boundary and retention, segregated delete rights, tested restores, and copies that production workloads cannot arbitrarily modify/delete.

## 12. Replication and data residency

Object replication copies data across buckets, accounts/projects, regions, or tenants for availability, disaster recovery, latency, and residency compliance.

Risks:

- Confidential data replicated into unauthorized regions.
- Replication roles holding overly broad read/write/delete permissions.
- Destination buckets carrying weaker policies than sources.
- Destination encryption keys lacking protection or owners.
- Unintended replication of deletions/overwrites.
- Replication lag leaving backup data stale during recovery.
- Metadata, ACLs, or tags failing to replicate as expected.

When configuring replication:

- Document source, destination, account/project, region, and data classification.
- Use dedicated least-privilege replication identities.
- Verify policies and public access blocks at destinations.
- Confirm encryption and key access at both ends.
- Define delete-marker/version replication and retention behavior.
- Check object lock/retention compatibility.
- Monitor replication status, failures, and lag.
- Periodically test restores from destinations.

Never treat replication as backup if source and destination share credentials or admin privileges capable of wiping both. Backups require verified recoverability, not merely a copy.

## 13. Lifecycle, retention, and data deletion

Lifecycle rules automatically transition objects across storage classes, archive them, or delete objects/versions after set intervals. Flawed rules can delete needed data, retain sensitive data too long, or move data to tiers with different retrieval SLAs.

Designing lifecycles:

- Tie rules to data classification and business owners.
- Distinguish current versions, noncurrent versions, incomplete multipart uploads, and delete markers.
- Align retention periods with business/legal requirements.
- Check sequencing across replication, retention, object locks, and lifecycle rules.
- Never delete objects before backup/replication achieves required state.
- Test rules on test prefixes/buckets before broad rollout.
- Audit lifecycle changes and keep rollback options where supported.
- Monitor storage costs and transitioned/deleted object counts.

Deleting data in object storage does not guarantee immediate disappearance from all copies, versions, backups, caches, or replication targets. Document retention and deletion semantics clearly in the inventory.

## 14. Event notifications and object processing pipelines

Object storage can emit events when objects are created, deleted, or metadata changes. Events commonly trigger queues, topics, functions, or workers for malware scanning, thumbnailing, indexing, or data processing.

Event-driven pipelines expand the attack surface because untrusted objects trigger automated parsers or code.

Controls:

- Subscribe only to needed events and restrict buckets/prefixes/event types.
- Validate event sources and resource IDs before processing.
- Never treat an event payload as proof an object was scanned.
- Use idempotency keys or object version/generation to avoid duplicate processing.
- Prevent event loops when workers write outputs into the same bucket/prefix.
- Cap sizes, formats, and retry counts.
- Run parsers/workers in sandboxes without broad storage rights or arbitrary network egress.
- Hold unapproved objects in quarantine.
- Record scan status, version/hash, and policy version so downstream services verify state.

Events can arrive multiple times or out of order. Workers must verify current object version/generation and process idempotently. Never assume exactly-once or strict ordering.

## 15. Static websites, CDNs, and caches

Object storage can host static websites or act as a CDN origin, making buckets/objects directly visible to Internet users.

Check:

- Are bucket/website endpoints intentionally public-read?
- Are only approved objects published?
- Who can upload or overwrite content?
- Can CI/CD overwrite JavaScript, HTML, CSS, or config files?
- Are `Content-Type` and `Cache-Control` headers set accurately?
- Is CDN origin access restricted strictly to the CDN?
- Do cache purges/invalidations work when content is retracted?
- Do custom domains, DNS, and certificates have owners?
- Does CORS allow only required origins and methods?
- Were source maps, backups, build artifacts, or config files published accidentally?

Public website buckets usually allow anonymous reads while enforcing tight write controls. Use dedicated deployment identities, artifact signing/reviews, versioning, and auditing. Never let developers or runtime applications write arbitrarily into production website buckets without controls.

### 15.1. CORS Is Not Authorization

CORS is a browser policy governing whether pages at another origin can read responses for certain cross-origin requests. CORS does not block non-browser clients like `curl`, server-to-server calls, or direct endpoint access. It does not replace IAM, bucket policies, or authentication.

Never configure wildcard `Access-Control-Allow-Origin` alongside credentials without clear justification and understanding of browser limits. Allow only necessary origins, methods, and headers. Verify CORS behavior at live endpoints including CDNs and custom domains.

## 16. Multipart uploads and resource abuse

Multipart uploads split large objects into parts for parallel or resumable uploading. If clients initiate uploads and abandon or fail to complete them, orphan parts consume storage and incur costs.

Controls:

- Cap object sizes and concurrent uploads per user/tenant.
- Enforce upload completion deadlines.
- Auto-abort incomplete multipart uploads via lifecycle rules.
- Authenticate callers before issuing upload capabilities.
- Limit part counts and part sizes where supported.
- Verify checksums/object integrity upon completion.
- Monitor open upload sessions, temporary part storage, and costs.
- Prevent single users from creating excessive upload sessions beyond quotas.

For direct uploads, backends must manage upload session IDs and object keys. Never let clients pick arbitrary buckets or write into another tenant's prefix.

## 17. Metadata, tags, and exposed details

Object metadata and tags can contain usernames, emails, customer IDs, document types, upload sources, or business states. Metadata can surface in API responses, logs, inventories, or event notifications even when object contents are unread.

Principles:

- Store only necessary metadata.
- Never put secrets, tokens, sensitive IDs, or personal data into keys/tags unnecessarily.
- Never treat object tags as authorization if uploaders can set or alter them.
- Protect permissions to set/get metadata and tags.
- Validate metadata post-upload; never trust client-supplied `Content-Type` or custom metadata.
- Redact sensitive metadata in logs and events.
- Enforce retention and deletion workflows for metadata when objects expire.

Tags may drive lifecycle rules, billing, or policy conditions. If a principal can mutate tags to alter policies or retention behavior, tag mutation becomes an attack vector requiring control.

## 18. Logging and data access monitoring

Control-plane audits log changes to bucket policies, IAM, lifecycles, or encryption. Data-plane logging captures object reads and writes. Both evidence streams complement each other.

### 18.1. Events to Monitor

- Get/read/download object.
- Put/upload/overwrite object.
- Delete object or delete version.
- List bucket/objects by prefix.
- Bucket/container policy or ACL changes.
- Public access block, CORS, website hosting, or access point changes.
- Signed URL/SAS creation or usage where auditable by the platform.
- Encryption, KMS key policy, and key state changes.
- Versioning, retention, object lock, and lifecycle changes.
- Replication rule creation/deletion or destination changes.
- Logging, event notification, CDN origin, or cache policy changes.
- Access denied events, anomalous requests, and access from unfamiliar sources.

Data access logging may require explicit activation, incur costs, and carry service limits. Verify event types, coverage, retention, and latency before treating logs as complete evidence.

### 18.2. Protecting Logs

- Ship critical logs to a dedicated security account/project.
- Separate rights to create, read, export, alter retention, and delete logs.
- Enable immutability/retention locks for critical logs where appropriate.
- Never log full signed URLs, authorization headers, or secrets.
- Redact object keys if keys embed personal data or sensitive business identifiers.
- Synchronize clocks and correlate request ID, principal, bucket, and object version.
- Monitor changes to log configurations and destinations.

### 18.3. Anomaly Signals

- A principal reading far more objects than baseline.
- Sudden download spikes or access across unrelated prefixes.
- A workload reading buckets outside its job scope.
- New public access or cross-account policies appearing.
- Mass object overwrites/deletions or bulk version deletions.
- Signed URLs issued with long lifetimes or broad scopes.
- Replication destinations altered outside deployment windows.
- KMS keys disabled, policies modified, or decrypt spikes.
- Rapid growth in incomplete multipart uploads.
- New buckets created lacking owners/classifications.

A large read burst may be a legitimate backup or data pipeline. Correlate principal, request pattern, change tickets, source networks, and object classifications before concluding.

## 19. Controlled object storage testing

Reviews must check both configuration and actual access behavior. Use only test buckets/objects or approved read operations; never delete, overwrite, or download real data out of scope.

### 19.1. Review Workflow

1. **Lock scope:** accounts/projects/subscriptions, buckets/containers, regions, endpoints, and environments authorized for testing.
2. **Confirm owners and data:** purpose, classification, retention, and consumers.
3. **Collect policies:** IAM, bucket/container policies, ACLs, access points, org guardrails, and signed access models.
4. **Check public exposure:** anonymous access, website hosting, CDNs, custom domains, and public objects.
5. **Check tenant isolation:** list/read/write/delete rights by tenant, prefix, and object ownership.
6. **Check credentials:** workload identities, access keys, SAS, signed URLs, expiry, and secret storage.
7. **Check encryption:** TLS, at-rest encryption, KMS policies, key rotation, and cross-project access.
8. **Check lifecycles:** versioning, retention, legal holds, delete behavior, replication, and backups.
9. **Check event pipelines:** source validation, retries, idempotency, quarantine, and worker permissions.
10. **Check distribution:** CDNs, caches, CORS, `Content-Type`, and origin restrictions.
11. **Check auditing:** data access logs, policy change audits, retention, redaction, and alerts.
12. **Model attack paths:** principal → policy/capability → bucket/object → consumer/replica/CDN.
13. **Remediate and verify:** narrow privileges, fix policies, and retest with test identities.

### 19.2. Test Matrix

| Test Case | Expected Outcome |
|---|---|
| Anonymous read of private bucket | Denied |
| Anonymous list of private bucket | Denied |
| Workload restricted to Tenant A upload prefix | Cannot write to Tenant B prefix |
| Tenant A user requests Tenant B object | Backend denies before issuing signed URL |
| Signed URL scoped to `GET` on one object | Cannot `PUT` or read another object |
| Expired signed URL | Request rejected |
| Client uploads object with spoofed metadata | Backend validates and normalizes metadata |
| Principal lacking version-delete rights | Cannot delete versions |
| Replication destination policy broader than source | Detected and flagged for remediation |
| Worker receives duplicate event | Idempotent processing, no duplicate outputs |
| Unscanned object requested for download | Blocked or held in quarantine |
| Out-of-process public policy added | Triggers alerts and audit evidence |
| KMS key disabled | Alerts fire and recovery procedure applies |
| Abandoned multipart uploads | Cleaned up by lifecycle/quotas |
| CDN caches private object | Never distributed publicly or cross-tenant |
| Logs containing signed URLs/tokens | Not logged or redacted |

Record bucket ID, test identity, mock object ID, policy version, request ID, timestamp, and outcome. Never record signed URLs, credentials, or real data contents in reports.

## 20. Example: multi-tenant document upload/download

A SaaS app lets each customer upload and re-download documents after login. It uses a shared bucket with keys structured as `customerId/fileName`. The backend takes `customerId` and filename from requests, then generates signed URLs for direct client upload/download.

Review uncovered three issues:

- The backend trusted the client-supplied `customerId` without checking session membership.
- Download signed URLs were generated for arbitrary object keys without verifying tenant ownership.
- A shared service account held broad bucket list rights; an image-processing worker also held bucket-wide delete permissions.

Improved design:

1. Backend derives tenant ID from verified identity and checks resource permissions.
2. Server generates object keys using random/internal IDs; validated original filenames remain display metadata only.
3. Signed URLs permit only one method, one object, short lifetimes, and HTTPS.
4. Uploads land in a quarantine bucket/prefix; workers verify size, checksum, file type, and scan results.
5. Workers hold read rights only on input and write rights only on approved output; they cannot delete buckets or alter policies.
6. Downloads are issued only after the backend confirms tenant ownership and object status.
7. Buckets are private with public access prevention enabled; CDNs serve approved public content from a separate origin.
8. Versioning/retention and backups follow classification; version-delete permissions are segregated.
9. Data access audits ship to a security project; alerts trigger when one identity reads across multiple tenants.
10. Periodically audit policies, signed URL lifetimes, and cross-project permissions.

In this design, prefixes aid organization while authorization relies on verified identity and ownership metadata. Signed URLs offload the backend while staying constrained as temporary capabilities. Workers process untrusted files with least privilege, and unapproved objects never enter distribution paths.

## 21. Object storage security baseline

| Domain | Recommended Baseline |
|---|---|
| Ownership | Every bucket/container has an owner, purpose, and data classification |
| Public access | Private by default; public exceptions require approval, owner, and review date |
| IAM | Least privilege by operation, bucket, and prefix; review inherited policies |
| ACLs | Disable or phase out legacy ACLs when platform and apps support it |
| Tenant isolation | Backend verifies object ownership; prefixes do not replace authorization |
| Signed access | Narrow method/object scope, short expiry, HTTPS, never log capability URLs |
| Uploads | Server-generated keys, size/checksum validation, quarantine, and content scanning |
| Encryption | TLS and at-rest encryption; KMS policies/rotation aligned to classification |
| Versioning | Enabled for recoverable data; restrict version deletion |
| Retention | Lifecycle, legal holds, and object locks aligned to real requirements |
| Replication | Destinations maintain matching policies, keys, owners, and data residency |
| Events | Source verification, idempotency, retry limits, and worker isolation |
| Distribution | CDN/origin restrictions, cache policies, CORS, and accurate `Content-Type` |
| Logging | Data access audits, policy change audits, redaction, and log retention |
| Recovery | Independent backups and periodic restore tests |
| Lifecycle | Workflows for bucket creation, review, archival, migration, and decommissioning |

Exceptions require justification, owner, scope, expiration, and compensating controls. Never enable public access or grant cross-account permissions merely as a quick fix for an app error.

## 22. Common mistakes

- **Assuming a private bucket is safe:** IAM or workload identities may still hold overly broad read rights.
- **Checking only bucket policies:** overlooks identity policies, ACLs, access points, org policies, or signed URLs.
- **Treating prefixes as security folders:** object keys are identifiers; apps must still verify per-object permissions.
- **Relying on unguessable object IDs:** UUIDs do not replace authorization.
- **Issuing overly broad or long-lived signed URLs:** widens exposure and misuse risk if leaked.
- **Logging signed URLs:** turns logs into stores of bearer credentials.
- **Trusting client-uploaded metadata:** `Content-Type`, filenames, and custom tags can be spoofed.
- **Granting workers bucket-admin rights:** a single parser bug can wipe or read all data.
- **Treating encryption as authorization:** encrypted data remains readable to any principal authorized through the service.
- **Treating versioning as backup:** privileged attackers can delete versions or alter retention.
- **Treating replication as independent backup:** deletions or encryption can propagate to destinations.
- **Ignoring CDNs/caches:** revoked objects may continue serving from cache.
- **Treating CORS as access control:** CORS is primarily a browser policy and does not block non-browser clients.
- **Leaving multipart uploads unmanaged:** orphan parts consume storage and inflate bills.
- **Omitting data access audits:** leaves no reliable record of who read or wrote objects.
- **Ignoring destinations and copies:** data can replicate to regions/accounts with weaker policies.

## 23. Self-check

1. How does object storage differ from file storage and block storage?
2. Why do object key prefixes fail to create tenant security boundaries by themselves?
3. How can IAM policies, resource policies, and ACLs combine to form effective access?
4. How does a public endpoint differ from public object access?
5. How do signed URLs/SAS behave as bearer capabilities, and which attributes must be restricted?
6. Why do direct uploads via signed URLs still require quarantine, validation, and scanning?
7. How do encryption at rest and KMS fail to replace authorization?
8. How do versioning, object locks, replication, and backups differ in objective?
9. Why is CORS not an authorization mechanism for object storage?
10. What must an inventory capture to connect buckets, identities, objects, replication, CDNs, and audit evidence?

Once you can answer these questions, you can inventory object storage by data, privileges, endpoints, and lifecycle; detect public exposure and cross-tenant access; constrain signed URLs; protect keys; and verify copies, event pipelines, and distribution paths. Object storage security must be maintained from bucket creation, object upload, processing, and sharing through retention, replication, backup, and data deletion.
