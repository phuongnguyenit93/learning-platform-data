# Public object storage

Public object storage is a service for storing files and data as objects where part or all of the objects can be accessed from the Internet without internal identity. Cloud platforms typically organize data into buckets or containers; each object has content, a key, metadata, and access attributes. Common examples include object storage used for images, downloadable documents, frontend build artifacts, published logs, backups, or static website content.

Within the file and resource attack surface, public object storage is a prominent exposure point because a single policy change, ACL, website configuration, or CDN permission can turn internal data into public resources. The impact is not limited to reading files. If public writes or deletes are allowed, attackers can alter content, host malicious files, destroy data, or consume organizational storage capacity.

Not all object storage needs to be private. Certain resources are intended to be public, such as product images, user guides, or website assets. What matters is identifying clearly which objects are public, for what purpose, who approved them, which access paths are used, and how to revoke access when no longer needed.

## 1. Object storage model and components

Object storage stores data as objects rather than providing a traditional filesystem. An object typically includes content, an identifying key, metadata, and attributes related to versioning or access permissions.

Common components:

| Component | Role | Security Question |
|---|---|---|
| Account or project | Cloud administrative boundary | Who can manage resources and billing? |
| Bucket or container | Object container | Is public access configured? |
| Object or blob | Stored unit of data | Is content sensitive or owned by someone? |
| Object key | Identifying name within the bucket | Does it expose personal data, internal IDs, or system structure? |
| Bucket/container policy | Container-level access rules | Which principals can read, write, list, or delete? |
| ACL | Permissions attached to buckets or objects depending on platform | Are there legacy or individual permissions overriding policy? |
| Identity and role | Application or operator identity | Are permissions properly scoped and time-bounded? |
| Access point or endpoint | Object access path | Which endpoints are public, private, or internal-only? |
| CDN or website hosting | Delivering content to users | Can the origin be reached directly bypassing the CDN? |
| Encryption key | Key protecting stored data | Who can use, rotate, or revoke the key? |
| Audit and access logs | Activity tracking | Can you tell who accessed or changed policies? |

A bucket or container name is not the sole security boundary. An object can be exposed publicly via bucket policies, individual ACLs, access points, website endpoints, CDN origins, or proxy applications. The inventory must describe all access paths.

## 2. What does public access mean?

An object is considered public when users lacking organization-issued identities can still access it through a public endpoint. Distinguish between permission levels:

- **Public read:** Internet users can read objects.
- **Public list:** users can list objects or keys in a bucket/container.
- **Public write or upload:** users can create or write objects.
- **Public overwrite:** users can replace existing object contents.
- **Public delete:** users can delete objects.
- **Public configuration change:** users can modify policies, ACLs, or related configurations.

Public read does not equate to public list. An object may be readable when the URL is known while the bucket disallows listing contents. Conversely, if listing is allowed, object names and key structures can disclose information about systems, customers, projects, or unpublished data.

Public write and delete generally carry far higher risk than public read. Assess read, list, write, overwrite, delete, and configuration-change permissions individually rather than applying a single generic `public` label.

A resource may not be public in bucket policy yet still be shared via signed URLs, CDNs, or intermediary applications. Evaluate public exposure from the end-access-path perspective, not by reading a single isolated config.

## 3. When is public object storage legitimate?

Public object storage can be an appropriate choice when content is intended for wide distribution and contains no sensitive data. Examples:

- Images, icons, and static files of public websites.
- User guides or reports approved for publication.
- Publicly distributed installers or artifacts.
- Public media content served via CDN.
- Open data vetted and cleared for release.

Before making content public, identify:

- Content owner and release approver.
- Data classification and intellectual property rights.
- Exact set of objects made public.
- Any metadata, versions, filenames, or embedded content requiring removal.
- Requirements around release duration, caching, takedown, or retention.
- Mechanisms verifying only approved objects enter the public zone.

Do not make an entire bucket public just because a few objects need public access. Separating public buckets or containers from private zones helps reduce the risk of an internal file accidentally inheriting public read rights.

## 4. Causes of object storage exposure

Public exposure typically results from a combination of access rights, infrastructure configuration, and release processes.

Common causes:

- Policies granting read access to all principals or anonymous users.
- Bucket or object ACLs retaining public rights from legacy configs.
- Public access block features disabled or unapplied at account/project level.
- Container anonymous access enabled to serve a single application.
- Website hosting exposing an entire prefix containing unintended files.
- Broadly configured CDN origins allowing direct access bypassing the CDN.
- Signed URLs with overly long lifetimes or shared beyond intended recipients.
- Deployment pipelines accidentally syncing config files, backups, or source maps.
- Overly broad CI/CD roles holding policy-modification privileges.
- Sensitive data uploaded to public buckets due to environment mix-ups.
- Cleanup workflows failing to revoke rights or URLs after campaigns end.

Review both current configurations and change histories. A bucket may have been temporarily public and later locked down; not being public today does not prove data was never accessed.

## 5. Bucket policies, container policies, and ACLs

Object storage platforms typically support policies at multiple levels. Policies can attach to buckets/containers, identities, access points, or objects. ACLs are legacy or fine-grained permission mechanisms present on certain platforms or compatibility configurations.

During review, determine:

- Which principals are allowed access?
- Which actions are allowed: read, list, write, delete, tag, or policy modification?
- Which resources are affected: whole bucket, a prefix, or an object?
- Are access conditions bounded by TLS, network, organization, identity, or time?
- Do other policies override, supplement, or broaden permissions?
- Are ACLs still active and how do they interact with modern policies?
- Are there unexpected cross-account or cross-project grants?

Prefer a unified policy model that is easy to audit and minimizes reliance on individual ACLs. If the platform supports account- or project-level public access blocks, consider enabling them as a baseline guard and opening public access only for approved cases via dedicated mechanisms.

Do not simply grep for the string `public` in policies and draw conclusions. Evaluate policy semantics, principals, actions, resources, conditions, inherited permissions, and how the platform resolves allow/deny conflicts.

## 6. Principle of least privilege for object storage

Access rights must be bounded by task and data scope. An application that only uploads images to one prefix should not have read, delete, or bucket-policy-modification rights across the entire bucket.

Principles:

- Separate read, write, delete, list, and administrative permissions.
- Scope resources strictly to required buckets and prefixes.
- Use roles or workload identities instead of static credentials where supported.
- Separate runtime application permissions from deployment and administrative permissions.
- Never grant bucket policy modification rights to accounts that only upload objects.
- Apply conditions for environment, network, or encryption where appropriate.
- Audit cross-account grants and provider permissions.
- Revoke unused identities and credentials.
- Verify effective permissions using platform policy analyzers or equivalents.

Prefixes look like directories visually, yet are typically just parts of the object key. Never assume prefixes form a security boundary unless policies explicitly enforce permissions on the corresponding resource ARNs or scopes.

## 7. Signed URLs and time-limited sharing

A signed URL is a URL carrying a signature or temporary authentication material allowing anyone possessing it to perform a specific object operation without logging into the main system. It is commonly used for downloads or direct uploads.

A signed URL is a bearer capability: anyone holding a valid URL can exercise the granted permissions. Therefore, protect URLs like credentials.

Safe design:

- Short lifetimes aligned with real operational needs.
- Restricted to one object or minimal scope.
- Restrict HTTP method, such as `GET` only for downloads or `PUT` only for uploads.
- Constrain content type, size, or checksum where supported by the platform.
- Never log full URLs into logs, analytics, tickets, or chats.
- Avoid placing signed URLs on public pages or where referrers might forward them.
- Have procedures to revoke or invalidate permissions upon suspected exposure.
- Avoid creating long-lived URLs for sensitive data.
- Do not use upload URLs in ways that allow overwriting critical objects unnecessarily.

Signed URLs do not make objects permanently public, but sharing URLs externally opens access for their validity window. Inventory active URLs if the platform supports it, and treat URL issuance as a privilege-granting operation.

## 8. Public websites, CDNs, and origin access

Object storage often serves as an origin for static websites or CDNs. In this architecture, clarify whether objects are directly public or accessible only by the CDN using an identity or origin access mechanism.

A generally safer pattern is:

1. Bucket/container keeps content private.
2. CDN uses an origin access identity or equivalent service-to-service mechanism.
3. Only the CDN is permitted to read objects intended for distribution.
4. Internet users access content through the CDN domain.
5. The origin blocks direct Internet access outside design.
6. Cache policies and invalidation are managed via release workflows.

If content is truly public and direct access is required, public read may be enabled for approved objects or prefixes. Even then, do not enable public list or write without explicit business need.

Review CDN hostnames, origin endpoints, alternate domains, website endpoints, and redirect configs. Locking down the CDN path while leaving the origin publicly accessible can bypass WAFs, rate limits, or edge controls.

## 9. Sensitive data and object metadata

File contents are not the only source of information disclosure. Object keys and metadata can reveal customer names, project codes, organizational structure, data types, or business status.

Data classes requiring attention:

- Personal data, customer records, and HR documents.
- Contracts, financial reports, and internal documents.
- Database backups, snapshots, dumps, and exports.
- Logs containing tokens, email addresses, session IDs, or identifiers.
- Source code, source maps, configurations, and build files.
- Private keys, certificate private material, secrets, or credential files.
- Temporary files, drafts, and unapproved documents.
- Metadata such as tags, custom headers, object keys, and version labels.

Before publishing, classify data, scan for secrets and sensitive information, strip unneeded metadata, and confirm the owner. Never treat renaming files or using unguessable object keys as access control.

## 10. Uploads to public zones and content control

Allowing direct uploads into public buckets risks hosting malicious, forged, or policy-violating content. If content is served from the same origin as the application, risk increases because browsers interpret files by MIME type or content.

A safe upload flow should:

- Receive files into a quarantine/private zone first.
- Verify identity and upload permissions.
- Check size, file type, magic bytes, and content as needed.
- Scan for malware or malicious content per policy.
- Generate server-controlled object names to prevent overwriting other objects.
- Normalize `Content-Type` and `Content-Disposition`.
- Never execute or render unverified content inside a trusted origin.
- Move objects to the public zone only after approval.
- Record audit events and owners for published content.

If user-uploaded files must be served, consider a dedicated domain for untrusted content, `attachment` downloads, and protective response headers. Never rely on file extensions or client-declared `Content-Type`.

## 11. Encryption and key management

Encryption at rest protects data on storage media, yet does not stop authorized or anonymous principals from reading objects through public endpoints. If an object allows public read, server-side encryption is typically decrypted by the service before returning content to the caller.

Distinguish between:

- **Encryption at rest:** protects data on storage infrastructure.
- **Encryption in transit:** protects connections between clients, CDNs, services, and object storage using TLS.
- **Client-side encryption:** data encrypted prior to upload; only parties holding the appropriate key can decrypt.

Key management requires owners, usage permissions, rotation, backups, auditing, and revocation workflows. For sensitive data, evaluate whether client-side encryption or envelope encryption fits the model.

Never use encryption at rest as a justification for enabling public access. Access control and encryption mitigate distinct risks and must be deployed together.

## 12. Versioning, delete protection, and lifecycle

Versioning preserves multiple object versions and aids recovery after overwrites or deletions. However, versioning does not prevent public access; an older object version may hold data removed from the current version yet remain accessible if permissions allow.

Review:

- Is versioning enabled on critical buckets?
- Who can read or delete older versions?
- Are MFA delete, retention locks, or object locks configured appropriately?
- Do lifecycle rules delete old versions according to policy?
- Does replication copy policies or metadata too?
- Are objects removed from public access still served from CDN caches?
- Do backups and archives carry the same protection level as primary data?

Delete protection and immutable retention help defend against sabotage or ransomware, though they must align with retention obligations and data erasure rights. Backups can also contain sensitive data and must never be left public.

## 13. Detecting public exposure and periodic inventory

Detection must combine control-plane configuration with external reachability checks. Inspecting only policies can miss signed URLs, CDNs, website endpoints, or rights granted via alternative access points.

Data sources to combine:

- Cloud asset inventories and resource graphs.
- Bucket/container policy and ACL exports.
- Public access block or anonymous access settings.
- IAM roles, service accounts, and cross-account grants.
- Access logs, audit logs, and data events.
- CDN distributions, origin configurations, and website hosting.
- Signed URL or share link inventories where available.
- Data classification, DLP, and secret scanning.
- Service catalogs and owner registries.

An inventory record should include:

| Field | Meaning |
|---|---|
| Resource ID | Bucket/container and account/project identifier |
| Owner | Accountable team and approver |
| Environment | `production`, `staging`, `development`, or `archive` |
| Data classification | `public`, `internal`, `confidential`, or `restricted` |
| Public access mode | `private`, `object public`, `prefix public`, `bucket public`, or `signed access` |
| Permissions | Read, list, write, overwrite, delete, and policy admin |
| Access paths | Direct endpoint, website, CDN, access point, or signed URL |
| Policy evidence | Policy, ACL, block settings, and collection timestamp |
| Last reviewed | Most recent verification time |
| Exposure status | `expected`, `unexpected`, `unknown`, or `remediating` |
| Remediation owner | Person or team accountable for resolution |

Detect new resources, policy drift, and out-of-process public permissions. Every policy change should carry a change record, approver, and justification.

## 14. Responding when an exposed bucket or object is detected

When data may be unexpectedly public, respond quickly while preserving evidence and scoping impact.

Reference workflow:

1. **Confirm:** identify resource ID, account, endpoint, object/prefix, and active permissions.
2. **Assess data:** determine data type, sensitivity, owner, and potential exposure window.
3. **Contain:** block public access or narrow policies per approved response procedures.
4. **Preserve evidence:** save policies, ACLs, audit logs, access logs, and modification timestamps.
5. **Inspect access:** search for anonymous or anomalous requests, download volumes, and access sources if logs exist.
6. **Check secondary paths:** CDN caches, website endpoints, signed URLs, replicas, and copies.
7. **Rotate credentials:** if files held secrets, tokens, or keys, revoke and replace affected credentials.
8. **Restore service:** confirm legitimate users retain access via approved paths.
9. **Notify and remediate data:** execute incident, privacy, and compliance obligations.
10. **Prevent recurrence:** fix pipelines, policy baselines, guardrails, and drift alerts.

Do not merely delete exposed objects while ignoring copies, old versions, CDN caches, or active signed URLs. Also never delete logs before evidence preservation is complete.

## 15. Logging, monitoring, and alerting

Audit logs must record changes to policies, ACLs, public access settings, lifecycles, encryption, replication, and identity permissions. Data access logs identify which objects were read or written, though they can incur significant cost and data volume.

Events to monitor:

- Buckets/containers switching from private to public.
- Public access blocks disabled or altered.
- ACLs or policies granting anonymous access.
- List, write, overwrite, or delete rights opened up.
- Origin or CDN distribution changes.
- Signed URLs generated with unusual lifetimes or scopes.
- Files uploaded into public prefixes from unusual identities.
- Sudden spikes in download volume or bulk object access.
- New buckets created without owners or data classifications.
- Changes to encryption keys, versioning, or retention locks.

Logs must not store full signed URLs, secrets, object contents, or credentials. Use resource ID, principal, action, source, timestamp, and request ID for investigations. Configure alerts on high-impact configuration changes and define receiving teams.

## 16. Example: website requiring public product images

A website needs to publish product images from object storage. Initially, the bucket holds approved images, drafts, vendor contracts, and internal exports. The development team enables public read on the entire bucket so the frontend can fetch images.

Redesigned approach:

1. Separate approved content into a dedicated public bucket or prefix.
2. Keep the source bucket and working files private.
3. Have the pipeline copy only reviewed and scanned objects into the public zone.
4. Apply public access strictly to objects or prefixes requiring distribution; omit public listing if unneeded.
5. Use a CDN with origin access when caching and origin protection are needed.
6. Prevent the frontend from writing directly into the public zone.
7. Use signed uploads to a quarantine zone if user-upload functionality exists.
8. Attach owner, data classification, and release metadata to every publish.
9. Test anonymous access and confirm internal objects cannot be read.
10. Set alerts whenever policies or ACLs change.

This organization allows public content distribution without exposing all working data to the same risk level.

## 17. Metrics for tracking public object storage

Use the following metrics:

- **Count of public buckets/containers:** categorized by purpose and data classification.
- **Percentage of public resources with owners:** reflects accountability.
- **Percentage of approved public resources:** separates intentional from unintended exposure.
- **Count of resources allowing public list/write/delete:** tracks high-impact permissions.
- **Percentage of accounts/projects with default public access block enabled:** baseline coverage.
- **Policy drift count:** public access changes outside baseline.
- **Time to detect and contain exposure:** from change to alert and mitigation.
- **Percentage of public objects data-classified:** helps prevent accidental releases.
- **Count of policy-exceeding signed URLs:** inappropriate lifetimes or scopes.
- **Percentage of origins reachable only via CDN:** where architecture mandates CDN-only paths.
- **Recurrence rate of findings:** measures guardrail and pipeline effectiveness.

Do not set a zero target for all public objects if the organization operates legitimate websites or open data. Target ensuring every public access has a purpose, owner, minimal scope, and approval evidence.

## 18. Common mistakes

- **Making an entire bucket public to serve a few files:** expands the scope of potentially leaked data.
- **Confusing public read with public list:** overlooks exposure of object names and key structures.
- **Checking only bucket policies:** misses ACLs, signed URLs, CDNs, or access points.
- **Trusting unguessable object names:** hard-to-guess URLs are not access control.
- **Treating signed URLs as strictly private:** anyone holding a valid URL can use its granted rights.
- **Using encryption at rest instead of access control:** public data can still be served decrypted by the service.
- **Allowing direct uploads to public zones:** risks publishing malicious files or unapproved data.
- **Forgetting CDN caches and object versions:** data may keep serving after policy updates.
- **Granting runtime applications bucket-admin privileges:** amplifies impact if credentials leak.
- **Ignoring cross-account access:** resources may be shared outside the organization.
- **Omitting audit logs:** hinders determining exposure window and scope.
- **Lacking owners or sunset workflows:** public objects outlive their original purpose.

## 19. Practical checklist

When designing or reviewing public object storage, check:

- [ ] Does every bucket/container have an owner, account/project, environment, and data classification?
- [ ] Are the public access purpose and approved object/prefix list clearly defined?
- [ ] Are public read, list, write, overwrite, delete, and policy-admin permissions evaluated separately?
- [ ] Have bucket/container policies, ACLs, access points, and cross-account grants been reviewed?
- [ ] Are public access blocks or anonymous access guardrails enabled by default?
- [ ] Do runtime, CI/CD, and admin identities follow least privilege?
- [ ] Do signed URLs enforce appropriate lifetimes, objects, methods, and scopes?
- [ ] Can CDN origins be reached directly bypassing the CDN against design?
- [ ] Are object keys, metadata, and contents free of sensitive information or secrets?
- [ ] Do uploads go through quarantine, validation, and scanning prior to becoming public?
- [ ] Are `Content-Type`, `Content-Disposition`, and file-serving domains appropriate?
- [ ] Do encryption, key management, versioning, retention, and delete protection meet requirements?
- [ ] Are logs enabled for policy changes and critical data accesses?
- [ ] Are alerts configured for public access drift, anonymous writes, and abnormal downloads?
- [ ] When handling exposures, have CDN caches, signed URLs, replicas, and old versions been checked?
- [ ] Is external anonymous access tested for both permitted objects and objects that must stay private?
- [ ] Do workflows for revoking public access, invalidating links, and updating inventories have clear owners?

Public object storage is a critical part of the file and resource attack surface because permission settings can expose data to the entire Internet or permit altering distributed content. By separating public and private zones, scoping policies to objects/prefixes, managing signed URLs, protecting origins/CDNs, classifying data, and monitoring changes, organizations can publish required content while controlling exposure scope and impact.
