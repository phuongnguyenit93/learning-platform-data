# Object Storage Bucket

## Learning Objectives

After this lesson, you will be able to:

- Identify buckets and object storage in applications, APIs, cloud platforms, and data pipelines.
- Map the control plane, data plane, principals, resource policies, network paths, and object consumers.
- Assess risks of public buckets, ACLs, IAM, cross-account policies, and overly broad access permissions.
- Design access controls using least privilege, tenant isolation, and workload identities.
- Manage signed URLs, encryption, KMS keys, versioning, retention, and object deletion.
- Identify risks from replication, event notifications, static website hosting, CORS, and lifecycle rules.
- Build inventories, logging, monitoring, and response procedures for exposed object storage.
- Test bucket configurations within approved scope using test data and read-only actions where appropriate.

## 1. What is an object storage bucket?

**Object storage** is a model for storing data as objects. Each object typically has content, metadata, and an identifier or key within a logical storage container. A **bucket** is the container for objects and is usually the unit for configuring permissions, policies, encryption, lifecycle, logging, or replication.

Object storage is used to store:

- Documents, images, videos, and attachments.
- Reports, export files, and backups.
- Logs, telemetry data, and analytics data.
- Build artifacts, packages, and release content.
- Datasets, dumps, and data for machine learning.
- Static website content and downloadable assets.
- Data exchanged with partners or external systems.

Cloud platforms have different names and implementations. AWS S3 uses buckets and object keys; Azure Blob Storage organizes data in storage accounts and containers; Google Cloud Storage uses buckets and objects. This lesson uses the term bucket in a general sense; cross-reference details against the deployed provider.

Buckets are part of the cloud attack surface because permission configurations, policies, endpoints, encryption keys, replication, and integrated services determine who can read, write, list, share, or delete data.

## 2. Why do buckets need to be inventoried?

An organization may have hundreds or thousands of buckets across multiple accounts, subscriptions, projects, and regions. A bucket might be created by an application team, automatically by a pipeline, or by a cloud service to store logs and backups.

Without a complete inventory, an organization struggles to answer:

- Which buckets hold sensitive data?
- Who owns the bucket and is responsible for reviewing it?
- Does the bucket have public access or cross-account access?
- Which workloads are reading or writing objects?
- Which key encrypts the objects?
- Where are copies and old versions located?
- Are there active signed URLs or shared links?
- Is the bucket used as a website origin or download source?
- Are access logs and audit events collected?
- When permissions must be revoked, where must policies be modified?

### 2.1. Minimum inventory

| Field | Content |
|---|---|
| Bucket ID/name | Bucket identifier per provider |
| Provider/account/project | Cloud provider and ownership scope |
| Region/location | Storage location |
| Owner | Responsible team |
| Environment | Production, staging, development, or backup |
| Data classification | Data classification level |
| Access model | IAM, resource policy, ACL, signed URL, or public |
| Public access state | Status of blocking or allowing public access |
| Encryption | Encryption mechanism and KMS key |
| Versioning | Version management state |
| Retention/lifecycle | Retention period and deletion rules |
| Replication | Replication destinations and policies |
| Logging/audit | Data events and access log configuration |
| Network controls | Endpoints, private access, and network policies |
| Integrations | CDN, website, events, analytics, and backups |
| Review evidence | Evidence and review date |

The inventory must cover production, backup, log, artifact, and temporary buckets. Do not assume a bucket is unimportant solely from its name or size.

## 3. Object storage security model

A bucket typically has two distinct planes:

- **Control plane:** creating buckets, changing policies, enabling public access, configuring encryption, versioning, lifecycle, replication, and logging.
- **Data plane:** listing buckets/objects, reading, writing, deleting, tagging, modifying metadata, or downloading objects.

A principal with configuration management permissions can alter how every object is accessed. A principal with only data plane permissions can still read or write large volumes of data.

### 3.1. Components of access permissions

- Identity policies attached to users, roles, or service principals.
- Resource policies attached to the bucket or resource.
- ACLs if still used by the provider or legacy systems.
- Organization policies, service control policies, or higher-level guardrails.
- KMS key policies and grants.
- Network policies, private endpoints, and firewalls.
- Signed URLs, signed cookies, or SAS tokens.
- Permissions of integrated services such as CDN, backup, logging, or replication.

Effective access is the combined outcome of policy layers, trust relationships, and provider mechanisms. A bucket cannot be evaluated from a single IAM screen or a single policy file alone.

### 3.2. Reference data flow

~~~mermaid
flowchart TD
    A[User / Workload identity] --> B[Application or API]
    B --> C[Authorization decision]
    C --> D[Bucket endpoint]
    D --> E[Bucket policy and identity policy]
    E --> F[(Object storage)]
    F --> G[KMS encryption service]
    F --> H[CDN / download client]
    F --> I[Event notification]
    I --> J[Queue / worker]
    F --> K[Audit and data access logs]
    F --> L[Replication destination]
~~~

Conceptual diagrams must be adapted per provider. Some providers integrate encryption services at the storage layer; some signed URL flows allow clients to access storage directly after the backend grants authorization.

## 4. Bucket access patterns

### 4.1. Private buckets

Private buckets allow access only to authorized principals. This is typically the appropriate choice for internal data, customer data, backups, and artifacts.

Private does not mean unexposurable. Overly broad IAM policies, stolen credentials, shared signed URLs, or misconfigured replication can still open access paths.

### 4.2. Public buckets

Some buckets are configured to let anonymous principals read objects or list contents. Public access may be required for websites or public assets, but must have a clear scope.

Distinguish between:
- Public object read: unauthenticated users can read known objects.
- Public list: unauthenticated users can enumerate objects or keys.
- Public write: unauthenticated users can upload or modify objects.
- Public delete: unauthenticated users can delete objects.

These permissions carry very different impacts. Public write/delete carry high risk and should only exist in specially evaluated designs.

### 4.3. Cross-account or cross-project access

A bucket can grant permissions to principals belonging to another account, subscription, or project. Verify the partner identity, action scope, specific resources, and integration purpose.

Do not grant permissions to an entire partner account or organization if only one workload needs access to a prefix or a set of objects.

### 4.4. Access via intermediary services

CDNs, website hosting, data processing services, or backup services may access buckets on behalf of users. Verify service principals, origin access mechanisms, trust policies, and resource scopes.

## 5. Public access and data exposure risks

Public buckets can leak data due to misconfiguration, policy changes, or misunderstanding the difference between public read and public list.

Common root causes:

- A bucket created as public for testing and forgotten.
- Policies allowing wildcard principals on broad resources.
- Legacy object ACLs retaining public permissions.
- Block-public-access or guardrails not enabled at the account/organization level.
- CDN origin granted overly broad permissions.
- Static website hosting pointing to a bucket that also holds internal files.
- Deployment pipelines altering policies without review.
- Backup or export buckets copied into public environments.

### 5.1. Public access is not a single state

Evaluations must determine:
- Who can read objects?
- Who can list the bucket?
- Who can write, overwrite, or delete?
- Does public access apply to the entire bucket or a prefix/object?
- Do ACLs and resource policies yield the same result?
- Can it be accessed via website endpoints, API endpoints, or CDNs?

### 5.2. Public-blocking guardrails

Providers offer different mechanisms to block public access at the organization, account, storage account, bucket, or container level. Enabling appropriate guardrails prevents unintended public configurations.

Guardrails do not replace reviewing policies and approved public flows. If an application needs to distribute public content, use a separate bucket or a prefix isolated from private data.

### 5.3. Responding to unintended public buckets

- Identify the owner, data, and possible exposure timeframe.
- Preserve policies, audit events, and configuration evidence.
- Restrict or revoke public access per incident procedure.
- Inspect access logs and data events to identify accesses.
- Evaluate signed URLs, CDN caches, and replicas.
- Determine whether data was downloaded or copied.
- Rotate credentials or keys if there is evidence of impact.
- Update guardrails and test to prevent recurrence.

Do not delete the bucket or logs immediately upon discovery if doing so could destroy needed evidence.

## 6. IAM policies and bucket resource policies

### 6.1. Identity-based policies

Identity policies attach to users, roles, or service principals to define which actions and resources the identity can access.

Avoid broad wildcard permissions such as allowing all actions on all buckets when a workload only needs to read one prefix.

### 6.2. Resource-based policies

Bucket policies or resource policies specify which principals are allowed to perform actions on a bucket/object. Policies can grant access to cross-account principals or cloud services.

Review:
- Are principals explicitly specified?
- Are actions minimized to what is needed?
- Are resources constrained to the exact bucket and prefix?
- Are conditions such as source account, source service, VPC endpoint, or encryption appropriate?
- Are there deny statements or guardrails protecting sensitive data?
- Are there unexplained wildcards or exceptions?

### 6.3. Policy evaluation

Policy outcomes depend on the provider's model. An explicit deny typically overrides allow in many IAM systems, but organization policies, session policies, boundaries, trust policies, and resource policies follow specific combination rules.

Do not deduce effective permissions solely by reading a single statement. Use the provider's policy simulator or official evaluation tools when permitted.

### 6.4. Policy principle example

Conceptual pseudo-policy illustrating permission scope:

~~~yaml
principal: reporting-service-role
resource:
  bucket: finance-reports
  prefix: published/monthly/
actions:
  - object:read
  - object:list_with_prefix
conditions:
  environment: production
  encryption: required
  transport: tls
deny:
  - bucket: "*"
    actions:
      - public_access_change
      - policy_admin
~~~

This is a conceptual model, not directly deployable policy syntax for a cloud provider. Real policies must use the platform's official schema and semantics.

## 7. Least privilege and workload identity

Workloads should access buckets using service identities with clear scopes. Avoid using static access keys or shared personal credentials in applications.

### 7.1. Task-scoped permissions

Examples:
- Image processor only reads input objects and writes thumbnails to a separate prefix.
- Reporting worker only reads aggregated data and writes reports to a published prefix.
- Backup service only reads sources needing backup and writes to a separate backup bucket.
- CDN only reads public objects or approved prefixes.

### 7.2. Workload identity

Use roles, managed identities, service accounts, or provider federation mechanisms to issue short-lived credentials. Avoid storing access keys in source code, images, CI variables, or config files.

### 7.3. Environment separation

Separate buckets and principals across production, staging, development, and backups. Do not allow test environment credentials to read production data without an approved requirement.

### 7.4. Administrative permissions

Separate permissions to read objects from permissions to change bucket policies, public access, lifecycle, encryption, and deletion protection. Storage administration should have appropriate approvals and auditing.

## 8. ACLs and legacy compatibility permissions

Some platforms or legacy configurations support Access Control Lists (ACLs) at the bucket or object level. ACLs can coexist with IAM/resource policies and cause confusion when evaluating access.

Risks:
- Objects having public ACLs even when the bucket policy is not public.
- ACLs copied along with objects during replication.
- Upload clients setting unintended ACLs.
- Legacy applications depending on ACLs and blocking migration to centralized policy models.
- Owner or canonical user permissions not fully inventoried.

Controls:
- Inventory ACLs on buckets and objects if supported by the provider.
- Define the authoritative permission model for each bucket.
- Disable ACLs or migrate to centralized policies when supported by the platform and applications.
- Prevent upload clients from setting public ACLs.
- Test permissions post-migration.
- Monitor for new objects with ACLs deviating from baseline.

Do not assume every provider has ACLs or applies identical semantics. Check documentation and the actual state of the service in use.

## 9. Bucket naming, namespaces, and endpoint discovery

Bucket names or endpoints can appear in URLs, application configurations, logs, documentation, DNS, and artifacts. Hard-to-guess names are not an access control mechanism.

Considerations:
- Namespace rules and uniqueness per provider.
- Bucket names can leak via URLs or logs.
- Bucket names may become reusable after deletion depending on provider and timing.
- Region-specific or account-specific endpoints.
- Static website endpoints and API endpoints behave differently.
- CNAMEs or custom domains may point to deleted or unowned buckets.

### 9.1. Dangling buckets and subdomain takeover

If a domain or CNAME still points to a bucket/service no longer controlled by the organization, another party may register or claim the corresponding resource depending on provider mechanics. This is a domain ownership and cloud resource lifecycle risk.

When decommissioning a service:
- Remove DNS aliases and custom domains.
- Verify CDN origins and website endpoints.
- Delete or transfer bucket ownership per procedure.
- Check URLs embedded in applications and documentation.
- Monitor for unowned records.

## 10. Object keys, prefixes, and data boundaries

An object key is an object's identifier inside a bucket. Prefixes are often used to organize data by tenant, environment, file type, or date.

Example:

~~~text
tenant-a/contracts/2026/contract-001.pdf
tenant-b/contracts/2026/contract-014.pdf
public/assets/logo.svg
internal/exports/monthly/report.csv
~~~

Prefixes help organize and constrain policies, but do not automatically create security boundaries if policies are not applied properly.

### 10.1. Tenant isolation

If multiple tenants share a bucket, policies and application authorization must ensure tenant A users cannot read tenant B objects. Do not rely solely on client-supplied prefixes or tenant IDs.

### 10.2. Key normalization

Object keys are typically identifier strings and do not necessarily share filesystem path semantics. However, applications may decode, normalize, or turn keys into paths during processing. Avoid confusing object keys with filesystem paths.

### 10.3. Metadata and tags

Object metadata or tags may be used for classification, lifecycle, and access policies. If clients can set sensitive tags such as `approved`, `public`, or `retention-exempt`, they may subvert policies. Allow only trusted producers to assign security-relevant tags.

## 11. Signed URLs, SAS, and temporary access

Signed URLs, Shared Access Signatures (SAS), or similar mechanisms grant temporary access to objects or storage scopes.

They are commonly used to allow clients to upload or download directly without issuing long-lived cloud credentials.

### 11.1. Treat signed URLs as bearer credentials

Anyone holding a valid URL can exercise the permissions it represents within the granted duration and conditions. URLs can leak via browser history, logs, analytics, emails, chat, tickets, or Referer headers.

### 11.2. Constraining permissions

Signed URLs should constrain:
- The single object or smallest necessary prefix.
- Specific method such as GET or PUT.
- Short duration per need.
- Mandatory content type or headers if supported by the provider.
- IP or network conditions if appropriate and safe for legitimate users.
- Overwrite or object creation permissions per policy.

Do not grant bucket listing permissions if a client only needs to download a single object.

### 11.3. Issuing links

The backend must authenticate the caller, verify permissions on the object, determine the method and expiry, and only then sign the URL. Never let clients choose arbitrary buckets, keys, permissions, or durations exceeding policy.

### 11.4. Revocation and rotation

Signed URLs typically lack a simple per-link revocation mechanism. Understand how the provider supports revocation: rotating signing keys, altering policies, deleting/replacing the object, restricting credentials, or waiting for expiration.

Key rotation can affect multiple URLs and workloads sharing the key. Plan ahead and track issued links.

### 11.5. Uploading via signed URLs

For PUT-enabled URLs, constrain keys, content length, content type, metadata, and overwrite rights per provider capabilities. Newly uploaded objects should land in a quarantine area before being published or processed.

## 12. Encryption at rest and in transit

### 12.1. Encryption at rest

Object storage typically supports server-side encryption. Models may include:
- Provider-managed encryption keys.
- Customer-managed keys in KMS.
- Customer-provided keys in certain services.
- Client-side encryption before upload.

Selection depends on data classification, compliance requirements, rotation capabilities, and key access permissions.

### 12.2. Encryption in transit

Use HTTPS/TLS for APIs and object endpoints. Applications should not send credentials or sensitive data over unencrypted HTTP.

Policies can be used to deny insecure requests if supported by the provider.

### 12.3. KMS key policies

Customer-managed key encryption is only effective when key usage permissions are properly controlled. Review:
- Who has encrypt/decrypt permissions?
- Which workloads can use the key?
- Who can change the key policy or grants?
- Is the key shared across multiple tenants or environments?
- Are audit events logged for decrypts and policy changes?
- If the key is disabled or scheduled for deletion, does data become inaccessible?

### 12.4. Encryption does not replace authorization

Principals with permission to decrypt and read objects can still access data. Encryption at rest does not prevent public access or overly broad IAM policies.

### 12.5. Default encryption and enforcement

Enable default encryption so new objects are encrypted. If policy requires customer-managed keys, verify actual objects use the right key and reject non-compliant uploads when supported by the platform.

## 13. Versioning, delete markers, and data recovery

Versioning retains multiple versions of the same object key. This aids recovery from accidental overwrites or deletions, but also creates additional data copies requiring protection.

### 13.1. Risks from old versions

Old versions may hold sensitive data removed from the current version. If policies only cover current objects or users misunderstand version listing, old data may be unexpectedly accessible.

### 13.2. Delete markers

In some systems, deleting an object in a versioned bucket creates a delete marker rather than deleting all versions. Old objects still exist and can be restored or read by version ID if a principal has permissions.

### 13.3. Version management permissions

Separate permissions to read current objects, read versions, delete versions, and alter versioning. Do not grant permanent deletion permissions to workloads that only need logical deletion.

### 13.4. Recovery and retention

Define version retention periods, costs, and recovery requirements. Lifecycle rules must be tested to avoid accidentally deleting versions needed for investigation or recovery.

## 14. Object Lock, retention, and legal hold

Some object storage supports WORM or Object Lock to prevent objects from being modified/deleted for a defined period.

Concepts:
- Retention period: duration an object must be kept.
- Governance mode: specially privileged principals may bypass per policy.
- Compliance mode: stricter bypass restrictions depending on provider.
- Legal hold: preserves an object until the hold is lifted.

Evaluate:
- Who has permission to place or remove legal holds?
- Who can modify retention?
- Can any principal bypass governance mode?
- Do versions and replicas share identical retention?
- Do lifecycle rules conflict with retention?
- Is there a process for handling personal data or deletion requests?

Object Lock protects immutability but does not ensure confidentiality. Locked objects can still be read if access permissions are overly broad.

## 15. Lifecycle policies and object deletion

Lifecycle rules can transition storage classes, archive, or delete objects/versions based on data age.

Risks:
- Rules accidentally deleting still-needed data.
- Old versions retained indefinitely and increasing costs.
- Temporary objects not cleaned up.
- Overly broad prefix filters affecting multiple data types.
- Unreviewed lifecycle policy changes.
- Objects moved to archive causing slow or unavailable recovery.

Controls:
- Assign an owner and purpose to each lifecycle rule.
- Inspect prefixes, tags, and expiration periods.
- Use dry-run or inventory simulation if supported by the provider.
- Separate legal retention from technical cleanup.
- Audit policy changes.
- Maintain a backup/restore plan and periodically test recovery.

## 16. Replication and cross-region copies

Replication can support disaster recovery, reduce latency, or share data across regions/accounts.

However, replication increases the number of places holding data and the number of policies to control.

Check:
- Destination bucket and account/project.
- Principals allowed to replicate.
- Encryption keys at the destination.
- Versioning requirements.
- Replication of delete markers or delete events.
- Object Lock/retention compatibility.
- Ownership and ACL behavior.
- Region and data residency requirements.
- Logging and auditing on both source and destination.
- Procedures to delete and revoke copies.

Replication can copy sensitive objects or unintended configurations. Restrict prefixes/tags and do not default to replicating every object in a source bucket.

## 17. CORS and bucket endpoints

CORS specifies whether browsers may perform or read certain cross-origin requests. CORS is not an authentication or authorization mechanism for buckets.

### 17.1. CORS policy

Review:
- Are allowed origins exact?
- Are allowed methods constrained?
- Are allowed headers necessary?
- Do exposed headers leak metadata?
- Is max age appropriate?
- Is credentialed browser access handled properly?

Do not use broad wildcard origins for private data merely because a frontend needs to fetch objects. The bucket must still enforce authorization at the storage or application layer.

### 17.2. Static website hosting

Static website hosting makes objects public by design. Separate website buckets from buckets holding internal data, backups, and uploads.

If using a CDN in front of a website bucket, prefer provider-supported origin access mechanisms instead of opening the entire bucket publicly if unneeded.

### 17.3. CORS and signed URLs

CORS can restrict browser JavaScript from reading responses, but does not make a signed URL private. Anyone holding the URL can still use other clients within the allowed duration.

## 18. Event notifications and downstream integrations

Object storage can emit events when objects are created, deleted, re-tagged, or replicated.

Events commonly go to queues, functions, workflows, or analytics services.

Risks:
- Spoofed or unauthenticated events.
- Replayed or duplicate events.
- Workers with overly broad permissions.
- Object keys in events used unsafely.
- Events causing infinite loops between buckets and workers.
- Unscanned object contents processed prematurely.
- Dead-letter queues containing sensitive metadata.
- Silent event delivery failures without alerting.

Controls:
- Verify event sources using provider mechanisms.
- Validate schemas and event types.
- Use idempotency and handle duplicates.
- Constrain worker identities by bucket/prefix.
- Route new uploads into quarantine before processing.
- Design to avoid event loops.
- Monitor retries, dead-letter queues, and processing latency.

## 19. Object uploads and write paths

Buckets are not only at risk of unauthorized reads. Write permissions can allow attackers to replace content, plant malicious files, or corrupt data pipelines.

### 19.1. Direct uploads

If clients upload directly using signed URLs, the backend must bind key, method, expiry, and content conditions. Do not grant arbitrary write permissions to public prefixes or buckets containing trusted artifacts.

### 19.2. Quarantine

Separate untrusted upload zones from release zones. After upload:
1. Verify object and metadata.
2. Scan for malware or inspect content per policy.
3. Verify file type and size.
4. Check permissions, owner, and tenant.
5. Move or copy to the approved zone.
6. Record audit logs and update status.

### 19.3. Object overwrites

If multiple producers write to the same key, race conditions or data replacement can occur. Use unique keys, versioning, conditional writes, or locking mechanisms supported by the provider.

### 19.4. Metadata and content types

Do not trust client-supplied `Content-Type`. Verify format based on content or policy and set appropriate response metadata before serving objects.

## 20. CDN, origin access, and caching

CDNs serve objects faster and offload storage, but introduce an additional authorization and caching layer.

Verify:
- CDN origin points to the correct bucket.
- Origin access identity/control is configured properly.
- The bucket does not need to be public if the CDN can authenticate to the origin.
- Cache keys do not omit queries or headers affecting permissions.
- Signed URLs/cookies are verified at the edge.
- Private responses are not unintentionally cached in shared caches.
- Purge/invalidation occurs when objects are revoked.
- CDN logs do not store full credentials.
- Error pages and origin fallbacks do not leak information.

When a bucket is public for CDN access, any client can call the origin directly unless additional guardrails exist. Test direct access paths, not just CDN URLs.

## 21. Logging, auditing, and monitoring

Object storage produces different event categories. Distinguish control-plane events from data access events.

### 21.1. Control-plane auditing

Monitor:
- Bucket creation or deletion.
- Bucket policy, ACL, and public access setting changes.
- Encryption, KMS key, or retention changes.
- Versioning, lifecycle, and replication changes.
- CORS, website hosting, and notification changes.
- Logging or endpoint configuration changes.
- Principal and service role permission changes.

### 21.2. Data-plane events

Monitor appropriate actions:
- Get/read object.
- Put/upload object.
- Delete object or version.
- List bucket/objects.
- Metadata or tag changes.
- Access via signed URLs or CDNs when provider logs are available.

Not every provider enables data events by default or logs every request completely. Confirm configuration, cost, retention, and coverage.

### 21.3. Anomaly signals

- Bucket transitioning from private to public.
- Policies adding wildcard principals or broad actions.
- Bulk object reads from unfamiliar principals.
- Sudden upload spikes.
- Unscheduled object deletions or overwrites.
- Abnormal KMS decrypts or policy changes.
- Changes to replication destinations.
- Spikes in signed URL issuance.
- Data access from unexpected regions or workloads.
- Logging or auditing disabled.

### 21.4. Protecting logs

Logs may contain object keys, user identities, source IPs, or signed URL query strings. Mask credentials and restrict log read permissions. Do not log full signed URLs unless necessary.

## 22. Data classification and data protection

Buckets must be classified by the data they store, not just by name or owner.

Categories may include:
- Public: content approved for public release.
- Internal: data for internal use.
- Confidential: sensitive business data.
- Restricted: personal data, financial data, credentials, or specially regulated data.
- Backup/archive: copies requiring dedicated protection and retention.

### 22.1. Separating buckets by sensitivity

Separate public assets from private documents, backups, and logs. This keeps policies, encryption, lifecycle, and ownership clear.

### 22.2. Tags and metadata

Use tags for owner, environment, classification, retention, and application. Ensure critical tags cannot be modified by untrusted principals.

### 22.3. Data residency

Bucket and replica regions can impact legal, contractual, and access requirements. Inspect regions, replication, backups, and downstream processing services.

### 22.4. Data minimization

Do not retain unnecessary data. Set expirations for exports, temporary objects, and logs. Delete copies per policy while preserving data subject to legal hold.

## 23. Bucket administrative privileges and configuration changes

Administrative permissions can alter public access, policies, encryption, retention, versioning, or delete buckets. These are high-impact permissions.

Controls:
- Separate administrative roles from object read/write roles.
- Use MFA or strong authentication for critical administrative actions.
- Require approval for public access, broad policies, and bucket deletion.
- Restrict permissions to create or change KMS key policies.
- Use policy-as-code and change reviews.
- Monitor drift between desired and actual configurations.
- Maintain controlled and audited break-glass roles.

Do not give an application pipeline permissions to change bucket policies or public access if it only needs to upload artifacts.

## 24. Backups and resilience

Object storage is frequently used as a backup destination. Backup buckets must be separated from the administrative permissions of source workloads.

Examine:
- Backup identities hold only required permissions.
- Backups cannot be deleted simultaneously by source application principals.
- Versioning, immutability, or Object Lock per requirements.
- Are encryption keys protected independently?
- Does replication create copies in a separate account/region?
- Are restores tested periodically?
- Are there alerts when backup jobs fail or capacity changes abnormally?
- Does retention meet recovery and legal requirements?

A successfully created backup that cannot be decrypted or restored is not a useful backup. Verify the entire chain from objects to keys and recovery procedures.

## 25. Response procedure when a bucket or object is exposed

When an unintended public bucket, leaked credential, or abnormal object access is detected:

### Step 1: Record

Record bucket ID, provider/account, region, owner, policy, object scope, timestamp, and discovery source. Do not place full signed URLs or credentials into tickets.

### Step 2: Identify data

Determine classification, tenants, object counts, versions, replicas, and downstream copies potentially affected.

### Step 3: Preserve evidence

Save policy snapshots, control-plane audits, data events, CDN logs, KMS events, and deployment history per procedure. Restrict access to evidence.

### Step 4: Containment

Depending on the situation:
- Revoke public access or unintended policies.
- Disable compromised credentials or roles.
- Revoke or shorten signed URLs per provider capabilities.
- Block access via CDN or origin if needed.
- Pause affected upload/replication pipelines.
- Protect backups and keys.

Execute under the incident commander and owner; avoid changes that destroy evidence.

### Step 5: Assess access

Review data events, access logs, CDN, and audits to identify which objects were read, written, deleted, or listed. Determine exposure duration and involved principals.

### Step 6: Remediate

Narrow IAM/resource policies, fix ACLs, enable guardrails, separate buckets, fix signed URL flows, update KMS policies, and add upload controls.

### Step 7: Recover

Verify object integrity, restore versions or backups if needed, check replicas and caches. Confirm legitimate applications remain operational.

### Step 8: Lessons learned

Identify root cause, owner, missing controls, pipeline changes, and needed alerts. Update the inventory and regression tests.

## 26. Controlled bucket testing process

### Step 1: Confirm scope

Record provider, account/project, bucket, region, test principal, environment, permitted actions, and stop conditions. Do not test buckets outside authorized scope.

### Step 2: Collect configuration

Retrieve bucket policies, relevant IAM policies, ACLs if present, public access blocks, encryption, versioning, lifecycle, replication, CORS, website hosting, and logging.

### Step 3: Check public exposure

Use the console or read-only APIs to determine anonymous access, public list/read/write, and paths via CDN/website endpoints. Do not download sensitive data to prove public access; use approved object fixtures.

### Step 4: Check effective access

Use a policy simulator or provider tools to evaluate whether the test principal can list, get, put, delete, or administer the bucket. Account for identity policies, resource policies, ACLs, organization guardrails, and KMS policies.

### Step 5: Check signed URLs

Use object fixtures to verify method, object scope, expiry, and expired-URL handling. Do not record real URLs in logs or reports.

### Step 6: Check encryption

Verify default encryption, key used, and decrypt permissions. Use test objects; do not alter production keys during tests.

### Step 7: Check versioning and lifecycle

Create fixtures in a test bucket, observe versions/delete markers, and simulate lifecycle with appropriate tools. Do not delete production data to test retention.

### Step 8: Check logging and alerting

Confirm control-plane and data-plane events are logged, with owners and alerts when public policies or broad permissions change.

### Step 9: Check replication and events

Verify destinations, principals, encryption, and event consumers. Use object fixtures to test idempotency and retries.

### Step 10: Record evidence

Record bucket ID, policy version, test principal, timestamp, outcome, and owner. Redact access keys, signed URLs, tokens, and sensitive object contents.

## 27. Example read-only configuration inspection commands

The following commands illustrate reading configuration for an AWS S3 bucket within approved scope. Replace the bucket name with a fixture or bucket the team is authorized to inspect.

Check public access block:

~~~bash
aws s3api get-public-access-block --bucket example-private-bucket
~~~

Check bucket policy public status:

~~~bash
aws s3api get-bucket-policy-status --bucket example-private-bucket
~~~

Check default encryption:

~~~bash
aws s3api get-bucket-encryption --bucket example-private-bucket
~~~

Check versioning:

~~~bash
aws s3api get-bucket-versioning --bucket example-private-bucket
~~~

Check lifecycle configuration:

~~~bash
aws s3api get-bucket-lifecycle-configuration --bucket example-private-bucket
~~~

These commands only read configuration and do not prove full effective access. Also inspect relevant IAM, resource policies, ACLs, organization guardrails, KMS key policies, and CDN configurations. Other providers have their own tools and API names.

## 28. Practical example: bucket containing customer reports

A SaaS platform generates monthly reports and stores PDFs in object storage. The backend issues signed URLs for users to download directly. The bucket has a CDN to accelerate delivery.

Review process:

1. **Map:** identify the API, reporting worker, bucket, KMS key, CDN, users, and tenants.
2. **Classify:** confirm reports hold confidential data and must not be public.
3. **Write permissions:** reporting worker only writes to the report prefix of the tenant being processed.
4. **Read permissions:** backend checks user and tenant before signing URLs.
5. **Signed URL:** restricted to a single object, GET method, and short lifetime.
6. **Bucket policy:** allows only verified workloads and CDN origin identity; blocks unintended public access.
7. **Encryption:** enable default encryption with an appropriate key and constrain decrypt permissions.
8. **CDN:** configure origin access, cache keys, and invalidation to prevent serving the wrong report.
9. **Audit:** record user, tenant, object ID, and link issuance time; do not log full URLs.
10. **Lifecycle:** delete temporary exports per retention and retain versions per requirements.
11. **Test:** use two tenant fixtures to confirm user A cannot request or use tenant B's link.
12. **Monitor:** alert on public policy changes, abnormal read counts, and out-of-pattern KMS decrypts.

The desired outcome is a private bucket, workloads with minimal required permissions, short-lived shared URLs, and all data copies having clear owners and policies.

## 29. Inventory template for object storage buckets

Illustrative metadata example:

~~~yaml
bucket_id: CUSTOMER-REPORTS-001
provider: cloud-object-storage
account_or_project: production-data
region: approved-region
owner: reporting-platform
environment: production
classification: confidential
access:
  model: private
  public_access: blocked
  identity_policy: reporting-worker-minimal
  resource_policy: allow-approved-workloads
  acl_mode: disabled_or_not_used
object_layout:
  tenant_prefix: true
  public_prefix: none
delivery:
  model: backend-issued-signed-url
  method: GET
  expiry: short_lived
encryption:
  at_rest: enabled
  key_type: customer_managed
  key_policy_reviewed: true
  in_transit: tls_required
data_protection:
  versioning: enabled
  retention: approved-policy
  object_lock: as_required
  lifecycle_reviewed: true
replication:
  enabled: false
logging:
  control_plane: enabled
  data_access_events: enabled
  signed_url_values: masked
integrations:
  cdn: approved-origin-only
  event_consumer: reporting-audit-worker
review:
  owner: reporting-platform
  date: "2027-05-01"
~~~

Values are illustrative only. Real inventories must reflect verified providers, policies, data classifications, and owners.

## 30. Common mistakes

**Assuming a private bucket is enough:** IAM, signed URLs, CDNs, replication, and credentials can still expose objects.

**Inspecting only bucket policies:** identity policies, ACLs, organization guardrails, and KMS key policies also affect effective permissions.

**Using hard-to-guess names instead of authorization:** bucket names and object keys do not replace access controls.

**Granting wildcard permissions:** overly broad principals or actions expand blast radius when credentials leak.

**Assuming CORS protects a bucket:** CORS only affects cross-origin browsers; it does not replace authorization.

**Treating signed URLs like normal URLs:** signed URLs are bearer credentials and can be copied.

**Failing to control PUT permissions:** attackers or buggy clients can overwrite objects, plant malicious files, or alter CDN-served content.

**Encrypting while ignoring KMS policies:** principals with broad decrypt permissions can still read data.

**Overlooking old versions:** sensitive data may persist in versions or replicas even after the current object changes.

**Treating replication as a complete backup:** replication can copy deletions or misconfigurations; test restores independently.

**Not enabling data access logging:** control-plane audits do not show who read objects.

**Public websites sharing data buckets:** policy errors can expose backups, exports, or internal files.

**Deleting buckets without checking DNS:** remaining CNAMEs or custom domains can create dangling resource risks.

**Not testing caching:** CDNs can continue serving objects after permissions are revoked.

## 31. Object storage bucket review checklist

- [ ] Inventoried buckets by provider, account/project, region, and owner.
- [ ] Buckets have clear data classification and purpose.
- [ ] Public access is blocked by default or has approved exceptions.
- [ ] Public read, list, write, and delete are checked separately.
- [ ] Identity policies, resource policies, and ACLs (if any) are reviewed.
- [ ] Principals, actions, resources, and conditions follow least privilege.
- [ ] Cross-account access has an owner, purpose, and review expiration.
- [ ] Workloads use managed identities or short-lived credentials where appropriate.
- [ ] Production, staging, development, and backups have separated permissions.
- [ ] Tenant isolation is tested in both application and storage policies.
- [ ] Object keys, prefixes, and metadata are not used in place of authorization.
- [ ] Signed URLs/SAS constrain object, method, and expiry.
- [ ] Full signed URLs are not logged in logs, analytics, or tickets.
- [ ] Default encryption and TLS are configured per policy.
- [ ] KMS key policies, grants, decrypt permissions, and rotation are reviewed.
- [ ] Versioning and version read/delete permissions are managed.
- [ ] Retention, Object Lock, and legal holds meet requirements.
- [ ] Lifecycle rules are reviewed and do not accidentally delete data.
- [ ] Replication destinations, encryption, and delete behavior are controlled.
- [ ] CORS permits only necessary origins, methods, and headers.
- [ ] Static website buckets are separated from private data.
- [ ] Event notifications verify sources, schemas, idempotency, and worker permissions.
- [ ] Uploads pass through quarantine or appropriate content checks.
- [ ] CDN origin access, cache keys, and purging are tested.
- [ ] Control-plane and data-plane audits are enabled per requirements.
- [ ] Alerts exist for public access, policy changes, bulk reads/writes/deletes, and KMS anomalies.
- [ ] Backups are protected independently and restore-tested.
- [ ] Response procedures exist for exposed buckets/objects.
- [ ] Owner, evidence, and review date are kept current.

## 32. Conclusion

Object storage buckets are cloud assets that may contain public, internal, or sensitive data and are often shared by many workloads. The attack surface extends beyond bucket policies to identity policies, ACLs, KMS keys, signed URLs, object keys, CDNs, CORS, replication, lifecycle rules, and event consumers.

Secure management requires a complete inventory, data classification, blocking unintended public access, least privilege, tenant and environment separation, protecting credentials and encryption keys, controlling versions and replicas, and enabling appropriate auditing. Testing with test principals and object fixtures confirms effective permissions; monitoring policy changes and data access enables early detection of data exposure or abuse.

## Key terms to remember

- **Object storage:** a model storing data as objects alongside metadata and identifiers.
- **Bucket:** a logical container in object storage.
- **Object key:** an object's identifier inside a bucket.
- **Control plane:** the plane managing cloud configurations and resources.
- **Data plane:** the plane executing object read, write, list, or delete operations.
- **Resource policy:** a policy attached to a resource defining allowed principals and actions.
- **ACL:** Access Control List, a mechanism granting permissions at the resource or object level.
- **Least privilege:** granting only the minimum necessary permissions.
- **Signed URL:** a cryptographically signed URL granting temporary access.
- **SAS:** Shared Access Signature, a mechanism granting scoped access in Azure Storage.
- **KMS:** Key Management Service, a service managing encryption keys.
- **Versioning:** a mechanism retaining multiple versions of the same object key.
- **Delete marker:** a logical deletion marker in versioned storage systems.
- **Object Lock:** a mechanism keeping objects immutable under retention or legal hold.
- **Replication:** copying objects to another bucket or region.
- **CORS:** a policy permitting or restricting browser cross-origin resource access.
- **Quarantine:** an isolation zone for unverified or unapproved objects.
- **Data access event:** an event recording data read, write, list, or delete operations.
