# Bucket Design by Environment, Tenant, and Region on Alibaba Cloud OSS

> **Chapter:** Object Storage Service  
> **Module:** `CLOUD_PROVIDERS_ALIBABA`  
> **Context:** Building and operating Java/Spring Boot applications on Alibaba Cloud with ECS, VPC, RDS, OSS, containers, serverless, networking, authorization, monitoring, and cost control. This lesson focuses on **organizing OSS buckets and objects by deployment environment, tenant, and Region**, while defining security boundaries, scalability, recovery, and cost models.

## 1. Design Problem and Objectives

A SaaS product built with Spring Boot manages documents, invoices, and images for multiple enterprise customers. The system runs across `dev`, `staging`, and `production` environments; users may be located in Vietnam, Singapore, or other regions. Data is stored in **Alibaba Cloud Object Storage Service (OSS)**.

The design questions go well beyond "how many buckets should we create?":

- Should production buckets be shared with staging?
- Can tenant A and tenant B's documents reside in the same bucket? If so, how do we enforce data boundaries?
- Which Region should buckets be placed in to meet latency, data residency, and redundancy requirements?
- When a tenant requests data deletion or Region migration, how do we ensure all objects, object versions, and related metadata are completely deleted or copied?
- As the Spring Boot application scales out on ECS/SAE/ACK, how do instances obtain OSS credentials and permissions?
- How can we attribute costs by environment/tenant without creating thousands of unnecessary buckets?

A solid design must simultaneously achieve **proper isolation, least-privilege access, operational simplicity, compliance with applicable regulations, scalability, and cost measurability**.

**Learning Outcomes:**

1. Understand the OSS hierarchy **account → Region → bucket → object key/prefix**, avoiding confusion between a prefix and a bucket or directory with independent ACLs.
2. Compare three tenancy strategies: **shared bucket with per-tenant prefixes**, **dedicated bucket per tenant**, and **separate account per tenant/group needing strong isolation**.
3. Design clear separation and bucket naming for `dev`, `staging`, `prod`, and Regions.
4. Build RAM policies, STS, bucket policies, and Spring Boot safeguards to prevent cross-tenant access.
5. Understand decisions around encryption, versioning, retention, lifecycle, replication, and logging.
6. Outline workflows for upload/download, tenant migration, permission testing, and budgeting.

**Lesson Scope:** architectural design and reference examples; API names, permissions, quotas, replication/storage-class support, KMS, endpoints, pricing, and limits may vary by Region and service version. Before production deployment, consult current Alibaba Cloud documentation for your exact account and Region. All bucket names, domains, tenant IDs, and object keys in this lesson are illustrative examples.

## 2. OSS Data Model: Account, Region, Bucket, and Object

OSS is an **object storage** service, not a block volume. Applications send HTTP/API requests to store or read objects by **bucket** and **object key**.

The hierarchy can be visualized as:

```text
Account / ownership boundary
  └── Region (where the bucket is created and data is stored)
        └── Bucket (e.g., acme-prod-sg-docs-7f31)
              ├── tenants/t-17/invoices/2026/11/inv-001.pdf
              ├── tenants/t-17/avatars/a-01.webp
              └── tenants/t-26/invoices/2026/11/inv-002.pdf
```

In this model:

- **Account** owns the resources and serves as a key boundary for IAM, billing, and operations.
- **Region** of a bucket is chosen at creation time; you cannot simply "change the Region" of an existing bucket like editing a tag. Moving geographies generally requires creating a target bucket, copying data, and updating applications and permissions.
- **Bucket** is the primary governance container for OSS policies and features: access control, encryption, versioning, lifecycle, logging, replication, CORS, and product-level limits.
- **Object key** is the object's name inside the bucket. The string `tenants/t-17/invoices/` is a **prefix within the key name**; `/` helps organize and list by logical path, without creating directories with independent ACLs like a traditional filesystem.
- **Object versions** exist when versioning is enabled. Versioning is not equivalent to a full backup, and deletions typically require understanding both delete markers and older versions.

**Bucket names must be unique within the OSS namespace per service rules**, so avoid short, generic names or embedding sensitive internal details. Each bucket lives in a specific Region; endpoints and policies depend on where data is stored.

### 2.1. How OSS Differs from Shared File Systems

| Criterion | OSS Object Storage | NAS / File Storage | ECS Cloud Disk |
| --- | --- | --- | --- |
| Unit of operation | Object by key and HTTP API | File/directory over file protocol | Block device + OS filesystem |
| Data separation | Bucket, prefix, object metadata, and permissions | File/share permissions | Mount, partition, filesystem |
| Scaling | Per object service capacity | Per NAS service and quota | Resize disk and extend filesystem |
| Java access | OSS SDK / REST / signed URLs | Java NIO via mount depending on env | `java.nio.file` on mounted disk |
| Multi-ECS sharing | OSS API for many clients | Can mount on multiple clients | Depends on disk type and attachment |
| Best suited for | Images, documents, backups, exports, artifacts | Shared POSIX-like files | OS disk, local filesystem workloads |

If an application currently stores files in `/var/uploads` on a single ECS instance, moving to OSS decouples data from instance lifecycle when Auto Scaling scales in. However, migrating to OSS requires designing object keys, authorization, upload lifecycles, and eventual workflows—not merely swapping a `Path` for a URL.

## 3. Three Design Axes to Decide Independently

Three critical axes:

1. **Environment:** `dev`, `staging`, `prod`, sandbox, disaster recovery.
2. **Tenant:** customer/enterprise/data unit that the application must isolate.
3. **Region:** where the bucket is physically created, near compute or per data requirements.

An architecture might choose a structure such as:

```mermaid
flowchart TB
    Product["SaaS document service"] --> Env["Environments"]
    Env --> Dev["Dev account / sandbox"]
    Env --> Stage["Staging account"]
    Env --> Prod["Production account"]
    Prod --> Sg["Singapore Region"]
    Prod --> Other["Other Region (per policy)"]
    Sg --> Shared["Public assets bucket"]
    Sg --> Private["Private documents bucket"]
    Private --> TA["Prefix tenants/t-17/*"]
    Private --> TB["Prefix tenants/t-26/*"]
    Other --> DR["Replication/DR target bucket if needed"]
```

This diagram is an organizational example, not a mandate that every company maintain a separate account per Region. In practice, **account and bucket** choices must balance isolation, quotas, operational overhead, and organizational structure.

### 3.1. Do Not Conflate Objectives

Putting `prod` in an object key does not make that object production-safe. Likewise, creating `tenants/t-17/` does not automatically block other tenants from accessing it. And putting `sg` in a bucket name does not move data to Singapore: **the actual Region is fixed when the bucket is created**.

| Objective | Primary Control Layer | Required Evidence |
| --- | --- | --- |
| Separate prod/staging | Account/bucket/role/network/config | Staging principal cannot read prod objects |
| Tenant isolation | App authorization + RAM/bucket policy + key namespace | Tenant A cannot read/write/list B's data |
| Store in right Region | Bucket Region + replication/migration policy | Bucket metadata and verified data flow |
| Prevent public exposure | Block Public Access, policies, signed URLs | Anonymous requests are rejected |
| Region outage recovery | CRR/backups + failover runbook | Tested restore/cutover and verified RPO/RTO |
| Track tenant costs | Keys/tags/inventory/metrics and accounting data | Consistent cost-allocation reporting |

## 4. Designing by Environment: dev, staging, and production

Environment separation is a major risk reduction measure because developers, pipelines, and test automation typically operate at a different trust level than production.

### 4.1. Minimum Isolation Baseline

A practical baseline:

- **Production uses dedicated buckets** with appropriate permissions, encryption, and logging; never mix real customer files into test buckets.
- **Staging has dedicated buckets**, synthetic or anonymized data, and different permissions from prod.
- **Development has dedicated buckets or sandboxes**, short lifecycles, and capped budgets.
- **Shared public assets** and **private documents** represent different access-risk profiles; many systems use separate buckets for each.
- Never use production tokens/credentials in dev pipelines for "testing convenience."
- When feasible and warranted by organizational needs, separate **Alibaba Cloud accounts** between prod and non-prod to shrink the blast radius.

Naming examples:

| Environment | Illustrative Bucket | Data | Access |
| --- | --- | --- | --- |
| Dev | `acme-dev-sg-docs-7f31` | Synthetic documents | Restricted dev role |
| Staging | `acme-stg-sg-docs-7f31` | Test/anonymized data | CI/staging runtime role |
| Prod | `acme-prod-sg-docs-7f31` | Real documents | Prod runtime role, non-public |
| Prod public | `acme-prod-sg-assets-7f31` | Authorized public CSS/JS/images | CDN/origin access per design |
| DR | `acme-dr-other-docs-7f31` | Replicas/backups per policy | Dedicated recovery role |

The `other` token in DR is purely illustrative: use an actual approved Region code during implementation. The string `7f31` is a collision-avoidance suffix, not a security mechanism.

### 4.2. Separate Accounts or Just Separate Buckets?

| Model | Advantages | Drawbacks |
| --- | --- | --- |
| Single account, separate bucket per env | Simple to start, minimal account setup | Shared IAM/administrator blast radius, harder billing isolation |
| Separate prod and non-prod accounts | Better permission boundaries, auditing, and budgets | More complex multi-account management and pipelines |
| Separate account per environment | Strongest administrative isolation | Higher operational overhead, policy management, cross-account access |

**Guidance:** systems handling real customer documents generally benefit from separating production and non-production accounts. However, separate accounts do not exempt you from least privilege, auditing, encryption, backups, and secrets management within each account.

### 4.3. Preventing Production Data Copies into Staging

A common mistake is bulk-copying prod objects into staging and giving developers read access to all of staging. To mitigate this:

1. Define data policies and the legal basis for processing real data.
2. Prefer **synthetic data**; if a copy is unavoidable, perform required anonymization/pseudonymization.
3. Use controlled pipelines; never grant developers wildcard permissions on prod.
4. Audit copy operations and enforce short retention on test data.
5. Test that dev/staging credentials cannot read prod buckets.

## 5. Three Multi-Tenant Models on OSS

A **tenant** is the unit authenticated, authorized, and billed by the application—for example, enterprise customer `t-17`. The tenant ID must be a stable identifier managed by the backend, not a raw query-string value trusted blindly.

### 5.1. Model A — One Shared Bucket, One Prefix per Tenant

```text
bucket: acme-prod-sg-docs-7f31
  tenants/t-17/invoices/2026/11/001.pdf
  tenants/t-17/uploads/4f8c/original.jpg
  tenants/t-26/invoices/2026/11/002.pdf
  tenants/t-26/uploads/3d11/original.jpg
```

**Advantages:**

- Few buckets; simpler management of default policies, lifecycle, logging, and infrastructure.
- Bucket count does not grow with customer count; ideal for SaaS with many small tenants.
- Can organize by prefix for listing, inventory, and background jobs.

**Drawbacks and risks:**

- Bucket policies and many bucket-level settings (versioning, default encryption, replication, bucket-level lifecycle) are **shared resources**. One misconfiguration impacts many tenants.
- If keys are constructed from untrusted `tenantId` values, data can be written or read cross-tenant.
- Listing, deleting, or restoring a single tenant requires careful design, especially with object versions.
- Cost, request, and retention attribution per tenant requires extra metadata, tags, or application tracking.

**When suitable:** many small tenants, uniform data-policy requirements, a centralized backend authorization layer, and strong isolation testing discipline.

### 5.2. Model B — One Bucket per Tenant

```text
acme-prod-sg-tenant17-docs-7f31
  invoices/2026/11/001.pdf
  uploads/4f8c/original.jpg

acme-prod-sg-tenant26-docs-7f31
  invoices/2026/11/002.pdf
```

**Advantages:**

- Easy to apply distinct bucket-level policies: retention, lifecycle, logging, replication, or encryption.
- Smaller blast radius for policy changes when permissions are configured properly.
- Easier storage-capacity measurement per bucket and customer-specific recovery in some cases.

**Drawbacks:**

- Buckets, policies, replication rules, alerts, and IaC resources scale linearly with tenants.
- **Bucket quotas, API limits, and operational overhead** can become bottlenecks; check account/Region limits.
- Onboarding a new tenant may require waiting for bucket provisioning and policy verification before uploads.
- An IAM administrator or overly broad policy can still reach multiple buckets; separate buckets **do not automatically guarantee total isolation**.

**When suitable:** fewer, larger tenants or tenant tiers with substantially different retention/encryption/replication needs; operations teams with automated bucket provisioning and quota monitoring.

### 5.3. Model C — Separate Account per Tenant or Tenant Group

Each tenant or customer group uses a dedicated Alibaba Cloud account under an organizational structure, connected via authorized roles/cross-account access.

**Advantages:** stronger independent IAM, audit, budget, and governance boundaries; can satisfy bespoke operational requirements.

**Drawbacks:** provisioning, billing, cross-account roles, secrets, monitoring, keys, policy upgrades, and customer support become far more complex; requires disciplined multi-account governance.

**When suitable:** major enterprise customers, contractual or administrative isolation mandates, dedicated deployments, or certain regulated workloads. Unnecessary to create separate accounts for every small end-user.

### 5.4. Quick Comparison Table

| Criterion | Shared Bucket + Prefix | Bucket/Tenant | Account/Tenant |
| --- | --- | --- | --- |
| Buckets to manage | Few | Scales with tenants | Scales with tenants, many accounts |
| Bucket-level policy isolation | Lower | Better | Stronger at account level |
| Quotas/automation | Simple | Requires quota tracking | Complex org operations |
| Tenant cost tracking | Needs prefix/tag aggregation | Easier per bucket | Cleanest account/billing split |
| Custom retention/KMS | Must verify policy capability | More flexible | More flexible and permission-isolated |
| New customer onboarding | Create logical namespace/permissions only | Provision bucket/policy | Provision account + components |
| Best fit | SaaS with many small tenants | Large tenants, differing needs | Dedicated / strong compliance/isolation |

**Neither "one bucket for all tenants" nor "one bucket per user" is a universal answer.** Architectures can combine models: shared buckets for small tenants, dedicated buckets for enterprise tiers, and dedicated accounts for strict-isolation customers.

## 6. Choosing a Region: Locality, Residency, Latency, and DR

Region is a foundational constraint of bucket design. For example, if a Spring Boot backend runs in one Region and the OSS bucket sits in another:

- Every upload/download transfers data cross-region, potentially increasing latency and network cost.
- Access paths require appropriate endpoints; internal endpoints are generally unavailable from VPCs in other Regions.
- Documents may be subject to geographic data residency laws or customer contracts.
- Cross-region replication and disaster recovery must be designed as explicit features—they do not exist automatically just because a bucket exists.

### 6.1. Region Decision Matrix

| Factor | Questions to Answer | Impact |
| --- | --- | --- |
| Compute location | Which Region runs ECS/SAE/ACK/FC? | Placing buckets near workloads reduces latency and cross-region traffic |
| User location | Where do users download images/docs from? | Consider CDN for public objects or suitable download models |
| Residency | Must data stay within a specific country/region? | Do not enable replication/copies outside permitted boundaries |
| KMS | Which Region/permissions must keys belong to? | Encryption and roles carry Region-scoped conditions |
| DR | Target RPO/RTO during a Region outage? | Needs replication + failover testing, not just DNS changes |
| Pricing | Storage, requests, transfer, replication rates in that Region? | Analyze total cost, not just storage per GB |
| Product support | Are needed storage classes, replication, lifecycle supported? | Check feature matrix and quotas |

### 6.2. Separating Buckets by Region

```text
acme-prod-sg-docs-7f31     (bucket in Region A)
acme-prod-my-docs-7f31     (bucket in Region B if supported)
acme-prod-dr-docs-7f31     (standby bucket in approved Region)
```

**Important:** codes like `sg` and `my` are only naming conventions; the real Region **must be verified in bucket configuration metadata**. Never assume every country code maps to an available OSS Region or shares the same compliance posture.

### 6.3. Do Not Confuse Cross-Region Replication with Complete Backup

OSS provides service-managed replication, but you must verify:

- Replication type (same-region/cross-region) and whether the Region pair is supported.
- Sync behavior for new objects, modifications, delete markers, metadata, tags, and versioning.
- Replication lag, backlog monitoring, and error handling.
- Encryption/key rules on source/target buckets and KMS permissions.
- Whether data existing **before enabling replication** requires historical backfill.
- Whether target-bucket deletion/retention policies meet recovery goals.

Replication is typically asynchronous with lag and **does not automatically guarantee RPO = 0**. If an object under replication is accidentally deleted, the replica may also be impacted depending on configuration. You need independent backups, versioning, restore testing, and failover/failback procedures.

### 6.4. Single-Writer Design to Avoid Conflicts

An application can read from a Region close to users while writing to the data-owning (*home*) Region to reduce conflicts. For active-active multi-region setups, clearly define handling for concurrent writes, object versions, tombstones, and RDS metadata. Never assume two buckets in different Regions will automatically merge changes in the exact order the application expects.

## 7. Operable Long-Term Bucket and Object Key Naming

Bucket names get referenced in code, endpoints, policies, and logs. Poor naming creates friction when migrating environments, provisioning new buckets, or generating reports.

### 7.1. Bucket Naming Convention

A template:

```text
<organization>-<environment>-<region-tag>-<purpose>-<unique-suffix>
```

Illustrative examples:

```text
acme-dev-sg-assets-7f31
acme-stg-sg-docs-7f31
acme-prod-sg-docs-7f31
acme-prod-sg-assets-7f31
```

During implementation, obey OSS character, length, and uniqueness rules. In general, stick to lowercase letters, digits, and hyphens per service rules; avoid special characters, spaces, personal data, or secrets. The unique suffix prevents name collisions—it is not a secret and must never substitute for access control.

**Never embed usernames, emails, national IDs, medical conditions, contract numbers, or AccessKey strings into bucket names.** Resource names can surface in URLs, logs, policies, or observable telemetry.

### 7.2. Object Key Naming Convention

Example in a shared bucket:

```text
tenants/<trusted-tenant-id>/<resource-type>/<year>/<month>/<uuid>.<ext>
```

Concrete example:

```text
tenants/t-17/invoices/2026/11/7fa2d4c8.pdf
tenants/t-17/uploads/2026/11/bd23ae90.bin
tenants/t-26/invoices/2026/11/3c61e5ac.pdf
```

Prefer **opaque IDs** or UUIDs over client-submitted filenames because they:

- Prevent collisions when multiple users upload `invoice.pdf`.
- Limit sensitive data exposure in URLs and logs.
- Reduce reliance on encoding spaces, Unicode, `/` characters, or suspicious strings.
- Produce immutable object keys that pair cleanly with versioning and idempotency tokens.

**Object keys should be constructed by the backend from authenticated identities**, never trusting a `tenantId` string from request bodies or query parameters as proof of access rights.

### 7.3. Prefixes Are Not Security Directories

A prefix like `tenants/t-17/` does not create an independent ACL or identity boundary. In OSS, the object namespace is essentially a flat key collection; prefix-based listing helps locate objects but does not isolate tenants on its own.

When using bucket/RAM policies to restrict access by prefix, separately verify:

- `GetObject`, `PutObject`, and `DeleteObject` permissions on object resources.
- Bucket listing permissions constrained by prefix and service-supported conditions.
- Multipart uploads, object copies, tags/metadata, versioned operations, and other APIs.
- Whether users can alter target keys or inject encoded delimiters to bypass application logic.
- Whether SDKs/policies distinguish bucket-level actions from object-level actions.

Proper security usually requires **two layers**: API-level authorization and OSS resource-scoped policies/roles. Never rely solely on naming conventions.

## 8. Designing the Access Path from Spring Boot to OSS

A common architecture:

```mermaid
flowchart LR
    User["Browser/mobile"] --> API["Spring Boot API\nAuth tenant + RBAC"]
    API --> RDS[("RDS: object metadata + owner")]
    API --> Role["Instance/Workload RAM role\ntemporary credential"]
    Role --> OSS["Private OSS Bucket\nCorrect Region"]
    API --> Url["Short-lived signed URL if permitted"]
    Url --> User
    User -. "Direct upload/download\nonly when authorized" .-> OSS
```

RDS can store metadata such as:

```text
file_id: f-001
tenant_id: t-17
bucket_id: acme-prod-sg-docs-7f31
region: <actual-region>
object_key: tenants/t-17/uploads/2026/11/uuid.bin
content_type: application/pdf
size_bytes: 123456
checksum: <expected-checksum>
status: PENDING | VERIFIED | AVAILABLE | DELETED
created_at: ...
```

**Keeping object metadata in RDS** lets the backend verify who may read a file, track business versions, and issue time-limited download URLs. The OSS object key should not replace the entire ownership and authorization model.

### 8.1. Proxy Through Server or Signed URLs?

Two primary patterns (plus scoped STS):

| Option | Flow | Advantages | Risks / Mitigations |
| --- | --- | --- | --- |
| **Proxy via Spring Boot** | Client → Spring Boot → OSS → Client | Full backend control over auth/streaming | Adds compute load, egress, memory/timeout pressure |
| **Time-limited signed URL** | Client requests access → API verifies → issues URL → client calls OSS | Offloads API bandwidth, efficient for large downloads | URL is a bearer capability; enforce short TTL, narrow scope, prevent log/referer leaks |
| **STS scoped credentials** | API authenticates → issues scoped temporary creds → client SDK uploads | Suited for multipart uploads | Least-privilege policy, bounded TTL, prevent scope creep, manage refresh/revoke |

**Never generate a signed URL before verifying access permissions.** A cryptographically valid URL will still leak data if the backend signs another tenant's object by trusting an unverified key from the client.

### 8.2. Secure Direct Upload Flow

```mermaid
sequenceDiagram
    actor Client as Tenant t-17 Client
    participant API as Spring Boot
    participant DB as RDS
    participant OSS as OSS private bucket
    participant Worker as Scanner/Verifier
    Client->>API: POST /files/upload-intents
    API->>API: Authn + tenant authz + quota
    API->>DB: Create PENDING file record with server-generated key
    API-->>Client: Short-lived upload URL/scoped STS
    Client->>OSS: Upload exact key, method, and limits
    OSS-->>Client: Confirm object receipt
    Client->>API: POST /files/{id}/complete
    API->>OSS: HEAD/check object metadata, size, checksum
    API->>Worker: Scan content or validate per policy
    Worker-->>API: VERIFIED or REJECTED
    API->>DB: Mark AVAILABLE or REJECTED
```

**Note:** a client calling `complete` is not proof that the object is safe, belongs to the right tenant, or matches the expected checksum. The backend must inspect the real object, policy, content type, size, and run any required scan. If scanning is asynchronous, keep the status as `PENDING/QUARANTINED` until cleared; do not expose the object before verification.

### 8.3. Uploading Through the Backend API

For small files or workflows needing tight stream inspection, Spring Boot can accept multipart uploads and forward them via SDK. Ensure you:

- Enforce limits on size, content type, timeouts, and concurrency.
- Stream bytes rather than buffering large files entirely in the JVM heap.
- Guard against zip bombs and malware per product requirements.
- Generate object keys server-side.
- Update RDS metadata transactionally where appropriate and handle gaps between OSS and RDS.
- Support retries and idempotency for upload requests.

For large files, direct upload via signed URLs/STS with multipart workflows is typically preferable, provided permissions are tight and incomplete multipart uploads are cleaned up.

## 9. RAM, STS, Bucket Policies, and ACLs

**Security boundaries must be enforced by real policies**, not prefixes alone.

### 9.1. Control Layers

| Layer | Responsibility |
| --- | --- |
| Application authn/authz | Which tenant does the client belong to? May they view file `f-001`? |
| RAM role/STS | Which OSS actions, on which resources, and for how long can the process or client call? |
| Bucket policy | Who may access the bucket/objects under supported conditions? |
| Object/bucket ACL | Additional access controls per OSS mode and features |
| Block Public Access | Reduces risk of unintended public exposure |
| Encryption/KMS | Protects stored data and enforces key access permissions if applied |
| VPC/endpoint/network | Secure transport path to OSS; does not replace authorization |

**Default posture:** buckets storing customer invoices/records are **private**, block public access, and applications obtain temporary credentials via suitable RAM roles. Never embed long-lived AccessKeys in source code, user data, Docker images, or deployment YAML.

### 9.2. Least Privilege by Bucket and Prefix

Logical policy example for tenant t-17's workload:

```text
Allow:
  read object under bucket/private/tenants/t-17/*
  write object under bucket/private/tenants/t-17/uploads/*
Deny / not granted:
  read tenant t-26 objects
  delete bucket
  modify bucket policy
  list all objects across all tenants
  disable encryption or audit
```

This is a **policy description**, not executable OSS/RAM JSON. When authoring actual policies, use exact Alibaba Cloud action/resource/condition syntax for required APIs; check both **bucket-level** actions (like list) and **object-level** actions (like get/put). If a shared RAM role serves the entire backend, the backend must strictly enforce tenant ownership to prevent data leaks via application bugs.

When issuing STS for tenants/clients, use product-supported AssumeRole/role-session mechanisms with scoped policies; never let clients supply broad IAM policies. Afterward, **intentionally test an out-of-bounds request** to prove one tenant cannot read or list another tenant's keys.

### 9.3. When Not to Issue Direct OSS Credentials to Clients

If the application involves document approval workflows, watermarking, complex authorization rules, or permissions that cannot be expressed cleanly via prefix/resource policies, proxying through the API or issuing **tightly scoped signed URLs** after authorization gives better control.

An STS token allowing `oss:GetObject` across an entire bucket when only a single file is needed widens the risk surface. Short credential lifetimes limit exposure time but **do not fix an overly broad policy**.

### 9.4. CORS, Referer, and Signed URLs Do Not Replace Authorization

- **CORS** only governs whether a browser lets JavaScript read cross-origin responses under policy; it **does not block non-browser clients**.
- **Referer-based anti-hotlinking**, where available, is a supplemental control and does not prove tenant identity.
- **Signed URLs** must be issued only after authorization, with strict method/key/expiry and signed conditions; never leak sensitive URLs into analytics or public logs.
- **Hard-to-guess bucket names** are not a security control.

## 10. Integrating Java/Spring Boot Without Trusting Client Object Keys

A clean pattern is letting the backend dictate object locations. Clients only request uploads and supply metadata for validation; **tenant ID comes from the authenticated principal**, never from a `tenantId` query parameter.

### 10.1. Storage Model and Abstraction

```java
import java.io.InputStream;
import java.time.Instant;
import java.util.UUID;

public record ObjectLocation(
        String bucket,
        String region,
        String key) {}

public record UploadRecord(
        String fileId,
        String tenantId,
        ObjectLocation location,
        String status,
        Instant createdAt) {}

public interface ObjectStorageGateway {
    void put(ObjectLocation location, InputStream data,
             long contentLength, String contentType);
    InputStream open(ObjectLocation location);
    void delete(ObjectLocation location);
}
```

`ObjectStorageGateway` is a project-implemented adapter wrapping the appropriate **Alibaba Cloud OSS Java SDK**. This lesson avoids hardcoding SDK class names or constructors tied to an unverified version. The adapter should obtain credentials from an instance/workload role provider, configure retries/timeouts, close streams properly, and emit metrics and logs without leaking secrets.

### 10.2. Server-Side Bucket Selection by Environment and Region

```java
import java.util.Map;

public final class BucketRegistry {
    private final Map<String, String> bucketByEnvRegion =
            Map.of(
                "prod:sg", "acme-prod-sg-docs-7f31",
                "stg:sg",  "acme-stg-sg-docs-7f31",
                "dev:sg",  "acme-dev-sg-docs-7f31"
            );

    public String resolve(String environment, String regionTag) {
        String bucket = bucketByEnvRegion.get(
                environment + ":" + regionTag);
        if (bucket == null) {
            throw new IllegalArgumentException(
                    "Unsupported environment or region");
        }
        return bucket;
    }
}
```

This illustrates a fixed mapping. In production, manage mappings centrally, review changes, isolate permissions across environments, and record real Region IDs. **Never accept an arbitrary bucket name from a user and read it using server credentials.**

### 10.3. Generating Keys Only from Trusted Tenants

```java
import java.util.UUID;

public final class ObjectKeyFactory {
    public String newUploadKey(String trustedTenantId) {
        if (trustedTenantId == null ||
                !trustedTenantId.matches("t-[a-zA-Z0-9-]{1,40}")) {
            throw new IllegalArgumentException(
                    "Invalid internal tenant identifier");
        }
        return "tenants/" + trustedTenantId
                + "/uploads/" + UUID.randomUUID() + ".bin";
    }
}
```

`trustedTenantId` must come from **backend authentication/authorization or an internal registry**, never a raw path parameter. The illustrative regex only validates format—it **does not prove tenant ownership**. Use UUIDs in keys and store original filenames separately as sanitized, encoding-safe metadata.

For existing objects, query RDS by `fileId` and `tenantId` first, retrieve bucket/key from the record, and never let clients pass arbitrary keys:

```java
// Service-layer pseudocode:
FileRecord file = repository.findById(fileId);
authorization.assertCanRead(
    currentPrincipal, file.tenantId(), file.acl());
ObjectLocation location = file.location();
return storage.open(location);
```

This is pseudocode: `repository`, `authorization`, and `storage` are project-defined interfaces. Do not copy directly into controllers and skip per-call authorization checks.

### 10.4. Choosing the OSS Endpoint

SDKs typically require the **Region/endpoint matching** the bucket. Conceptually:

```text
Application deployed in Region R
  -> OSS bucket in Region R
  -> OSS endpoint suited to network and Region
  -> SDK with role-based temporary credentials
```

For ECS instances in the same Region, internal endpoints can be used where supported and routed properly to optimize network paths; from the Internet, developer machines, or other Regions, internal endpoints may be unreachable. Do not construct endpoints by string-concatenating `oss-<region>` without verifying valid hosts for the product, Region, and access style (virtual-hosted/path-style).

## 11. Multi-Tenant Authorization Backed by RDS

OSS stores **object bytes**, while RDS typically holds **ownership and business metadata**. At minimum, a document system should track:

| Field | Meaning |
| --- | --- |
| `file_id` | System-generated opaque ID, non-sequential unless required |
| `tenant_id` | Owner/tenant group |
| `bucket_name`, `region`, `object_key` | Current physical location |
| `object_version` (if used) | Version ID for exact reads/restores |
| `content_type` and `size_bytes` | Type and size controls |
| `checksum` | Integrity verification |
| `state` | PENDING, VERIFIED, AVAILABLE, DELETED/QUARANTINED |
| `created_by`, `created_at` | Auditing and traceability |
| `classification`, `retention_until` | Data protection and deletion policy |

**Do not store long-lived signed URLs in RDS as file identifiers.** Signed URLs expire and may contain tokens; store metadata and generate fresh URLs on each authorized request.

### 11.1. Preventing IDOR/BOLA Vulnerabilities

If an API accepts `GET /files/123` and fetches object `files/123` without checking the tenant, users can guess IDs belonging to other tenants (*Broken Object Level Authorization*).

Safe flow:

1. Authenticate the principal.
2. Determine tenant identity and roles.
3. Query metadata by file ID.
4. Verify the file belongs to the tenant or has a valid sharing grant.
5. Only then generate a signed URL or stream content.
6. Log audit records at an appropriate level.

A RAM role may be scoped to a prefix, yet if the backend uses a role spanning multiple tenants, **application-level authorization remains mandatory**.

### 11.2. Cross-Tenant Sharing

Some products allow tenant A to share a document with tenant B. Avoid copying the file into prefix B or opening the bucket publicly as a shortcut. Instead:

- Record a **sharing grant** in RDS with owner tenant, recipient, resource, permissions, and expiration.
- Authorization checks both ownership and active grants.
- Signed URLs are issued only after verifying an active grant.
- Support revoking/expiring grants; remember previously issued signed URLs may still work until they expire per service mechanics.
- If immediate revocation is required, prefer proxying/edge auth or very short URL lifetimes with an appropriate invalidation strategy.

## 12. Data Protection: Encryption, KMS, TLS, and Public Access

### 12.1. Encryption at Rest

OSS offers **server-side encryption** options depending on features, which may include service-managed keys or **KMS** integration. Choose according to required control:

| Mechanism | Objective | What to Verify |
| --- | --- | --- |
| Default server-side encryption | Reduce exposure risk at storage layer | Confirm buckets/objects are actually encrypted; check SSE type |
| SSE-KMS when used | Key access control/audit/rotation via KMS capabilities | Key Region, role permissions, KMS quotas/costs |
| Client-side encryption | Only clients/apps with keys can decrypt | Key management, key loss risk, metadata, harder search/preview |
| TLS in transit | Protect client ↔ OSS traffic | HTTPS endpoint, certificate validation |

**Do not confuse encryption with access control.** SSE-KMS data can still be read by any principal holding both OSS and KMS permissions. Conversely, disabling or deleting a key improperly can render valid data undecryptable.

### 12.2. Separate Keys per Tenant?

- **One shared key** is simpler but carries a larger blast radius.
- **Separate keys per tenant tier or bucket** can satisfy audit/permission separation.
- **Separate key per tenant** improves administrative separation but increases policies, rotation, and lifecycle management; may hit quotas/costs.

Choose a key design only when OSS/KMS supports it and key retention/recovery processes exist. Never delete or disable a KMS key to "delete tenant data" without evaluating the impact on every object and version encrypted under that key.

### 12.3. Public Bucket or Private Bucket for Assets?

Separate the two categories:

- **Private documents:** private by default, Block Public Access and appropriate bucket policies; download via API or short-lived signed URLs.
- **Public static assets:** can be served via CDN/OSS using proper origin-protection configuration; it is not always necessary to open the entire bucket for anonymous reads. Use the origin-access mechanism suited to your CDN.

If a CDN accidentally caches a private response, fixing the OSS policy will not immediately purge edge copies. Check cache keys, headers, and run explicit purges/invalidations. `Cache-Control` and CORS headers **do not replace OSS policies**.

## 13. Versioning, Lifecycle, and Tenant Data Deletion

### 13.1. Versioning and Recovery

When OSS versioning is enabled on a bucket, replacing an object under the same key can create a new version instead of immediately losing the old one. Deleting by key can insert a **delete marker**, leaving older versions intact.

Advantages:

- Recovery from accidental user or application overwrites.
- Supports auditing and restoring prior document versions when permitted by policy.

Risks:

- **Storage costs for multiple versions** grow with update frequency.
- Data deletion requests must handle current/noncurrent versions and delete markers per policy.
- Retention/replication/object lock may block deletion under policy rules.
- Versioning does not protect against all account-level errors or high-privilege actions.

### 13.2. Lifecycle Policies

Example business objectives:

| Object Group | Lifecycle Objective | Considerations |
| --- | --- | --- |
| `uploads/pending/*` | Delete abandoned objects after approved window | Do not delete files still undergoing valid processing |
| `invoices/*` | Retain per contractual/regulatory retention period | Object versions, legal holds, and deletion authority |
| `exports/temp/*` | Delete after 7 days if approved policy | How long do users need to download exports? |
| `assets/versioned/*` | Transition class or expire per release lifecycle | Do CDNs/clients still reference them? |
| Noncurrent versions | Retain or expire on controlled schedule | Restore capability and retention policies |
| Incomplete multipart uploads | Clean up after reasonable period | Do not disrupt active uploads |

**The day counts above are design examples, not mandatory compliance rules.** If tenant A requires 3-year retention while tenant B requires 90 days, a shared bucket needs prefix/tag rules compatible with OSS capabilities. If this cannot be expressed and verified safely with available policies, separate buckets per tenant may be simpler.

### 13.3. What Does Full Tenant Deletion Really Mean?

You cannot simply run "delete prefix" and declare all tenant data gone. A tenant may have:

- Current objects and noncurrent versions.
- Delete markers, incomplete multipart uploads, inventories/snapshots/copies/replicas.
- Logs, RDS backups, and metadata/URL caches.
- DR buckets in another Region.
- Retention/Object Lock/legal holds preventing or delaying deletion.

Deletion procedures must define **scope**, **legal retention**, **proof of deletion**, **exceptions**, and **timelines**. Never try to bypass valid retention locks just to delete faster. Irreversible deletions require approval and auditing.

## 14. Replication, Backup, and Disaster Recovery

A bucket in one Region survives individual ECS failures, but a Region outage or high-privilege operational mistake requires a different plan.

### 14.1. Active-Passive Pattern

```mermaid
flowchart TB
    AppA["Spring Boot production\nRegion A"] --> DB1[("RDS Region A")]
    AppA --> OSSA["Primary OSS bucket\nRegion A"]
    OSSA -. "Replication / backup\nwith lag" .-> OSSB["DR OSS bucket\nRegion B"]
    DB1 -. "Separate DB DR" .-> DB2[("RDS Region B")]
    AppB["Standby app\nRegion B"] --> DB2
    AppB --> OSSB
    Operator["Failover runbook"] --> AppB
```

**Critical condition:** business records in RDS and objects in OSS may replicate at different points in time. After failover, an RDS record might reference an object that has not yet reached the DR bucket, or vice versa.

Design for:

- Measurable RPO and RTO.
- Reconciliation between RDS metadata and object inventory, with retry/backfill mechanisms.
- Recovery ordering across database, buckets, encryption keys, and service endpoints.
- Application role/STS permissions in the DR Region—not just copying objects.
- Policies for replaying/reprocessing interrupted jobs.
- Periodic failover/failback drills using synthetic data.

### 14.2. Do Not Treat DNS as a DR Silver Bullet

Pointing `files.example.com` to Region B's endpoint does not prove all objects exist, KMS keys are valid, or the authorization database is in sync. Furthermore, signed URLs are typically bound to endpoint/host/method/expiry under signing rules; existing URLs may fail after an infrastructure switch. In DR runbooks, **re-issue signed URLs** once the backend has failed over and data/roles are ready.

## 15. Cost: Buckets Are Not the Only Cost Unit

OSS billing typically spans multiple dimensions:

- **Storage capacity** by storage class, retention time, and versioning.
- **API requests** such as PUT/GET/LIST and other operations.
- **Outbound traffic** to Internet/CDN or cross-Region per service model.
- **Replication** or cross-Region data copy if enabled.
- **KMS** requests/key usage when SSE-KMS is used.
- **Lifecycle/storage-class retrieval** or minimum storage duration charges depending on class.
- **Monitoring, inventory, logs, and related services**.

One bucket per tenant does not reduce total stored bytes; sometimes extra rules, logs, and policies increase operational overhead. Conversely, a shared bucket does not automatically provide accurate per-tenant cost attribution.

### 15.1. Tenant Cost Attribution

Combine:

1. Recording `tenant_id` in RDS metadata for every file.
2. Applying object tags by tenant/cost center where service and tag rules permit.
3. Aggregating storage bytes by prefix or OSS inventory for analysis.
4. Tracking request counts and outbound bytes via application/CDN/logs.
5. Reconciling internal reports with actual bills, noting differences in request/replication pricing.

**Conceptual calculation example:**

```text
cost_tenant =
    storage_gib_month * price_storage
  + request_count_by_type * price_request
  + outbound_gb * price_egress
  + replication_and_kms_allocation
  + shared_operational_overhead
```

This is a governance formula, not an official price sheet. In shared buckets, items like replication, list/inventory, and logging require allocation rules. Never tell a tenant "cost = capacity × price/GiB" while ignoring traffic, versioning, and retrieval charges.

### 15.2. Choosing Storage Classes by Lifecycle

Frequently accessed data has different latency requirements than archive data. Before transitioning to cheaper tiers, evaluate minimum retention, retrieval fees, restore times, and costs. If users expect instant invoice downloads, storing all invoices in a class requiring prior restore can break SLAs.

Storage class and feature availability vary by Region and conditions; verify at design time. Lifecycle policies should reflect **actual access patterns**, not purely cost-cutting targets.

## 16. Operating Multi-Account and Multi-Region via IaC

Manually creating buckets for every new tenant invites configuration drift. Maintain **declarative templates** in Git using appropriate tooling, such as Terraform's Alibaba Cloud provider or Resource Orchestration Service (ROS).

Conceptual configuration schema:

```yaml
# Conceptual pseudocode manifest; NOT an official Terraform/ROS schema.
environment: prod
region: approved-region-id
purpose: private-documents
bucket_name: acme-prod-sg-docs-7f31
visibility: private
block_public_access: enabled
server_side_encryption: required
versioning: enabled_if_approved
access_logging: required
object_key_pattern: tenants/<trusted-tenant-id>/<type>/<uuid>
replication:
  enabled: false
  approval_required: true
lifecycle:
  - category: temporary-exports
    retention_days: approved_by_policy
```

**Do not apply this YAML directly to Alibaba Cloud:** it is an architectural contract for engineers to translate into proper IaC/policies. Before writing modules, verify provider schemas, RAM actions/resources/conditions, quotas, and Region feature support.

### 16.1. Controlling Configuration Drift

Check regularly:

- Has any bucket policy been opened publicly or had an anonymous ACL added?
- Have production accounts/roles been granted wildcards?
- Have encryption, versioning, logging, or retention settings changed?
- Do DR buckets show healthy replication status without errors?
- Are there uninventoried buckets lacking owners/tags?
- Do long-lived credentials remain in CI or instances?
- Are any environments accidentally pointing to each other's buckets?
- Are resources exceeding quotas or residing in unapproved Regions?

Use ActionTrail/auditing and monitoring per OSS/Alibaba Cloud capabilities to track changes and alert by risk severity. Do not check for public buckets only at initial launch—configurations can drift over subsequent releases.

## 17. Migrating from a Shared Bucket to a Dedicated Bucket

When a large tenant requires a dedicated bucket, separate KMS key, and custom retention, migration is more than copying objects:

1. **Discovery:** object counts, capacity, current/noncurrent versions, tags, ACLs, metadata, multipart uploads, lifecycle, encryption.
2. **Create target bucket:** right account/Region, private policy, roles, KMS, logging, lifecycle, and quotas.
3. **Build mapping:** `file_id → source bucket/key/version → destination bucket/key/version`, persisted in a migration tracker.
4. **Copy data:** use appropriate OSS API/batch copy/replication, watching permissions, checksums, retries, and cross-region costs.
5. **Sync changes:** during copying, new uploads arrive; use controlled dual-write, change logs, or a freeze window.
6. **Reconcile:** counts, sizes, checksums, and permissions; never treat HTTP 200 on copy as completion of the whole migration.
7. **Cutover:** switch application metadata/registry so tenant files use the new bucket; issue signed URLs from the new location.
8. **Monitor:** reads/writes/404s/403s, CDN caches, replication lag, business metrics, and logs.
9. **Rollback:** keep the old bucket during a soak window with a plan to revert metadata if issues arise.
10. **Decommission:** delete source data once approved, including versions/replicas per retention; update cost allocation and IaC.

### 17.1. Dual-Write and Consistency Notes

Dual-writing to OSS A and B is not an atomic transaction. Writing to A can succeed while B fails, or vice versa. Prefer a **single primary write source** paired with events/outbox and idempotent retried sync. Cut over only after backfills are verified and lag is within acceptable bounds.

### 17.2. Region Migration for Residency Requirements

If a tenant mandates that data reside strictly in Region X, also verify:

- Do originals, replicas, or backups remain in Region Y?
- Do replication policies or logs holding sensitive data leave Region X?
- Where are KMS keys and key access policies located?
- Do CDN caches or intermediate endpoints affect compliance rules?
- Where are RDS records and search indexes holding metadata/file contents stored?

**Bucket location alone is not complete proof of data residency.** Compliance conclusions require assessing the entire data flow and applicable legal/contractual obligations.

## 18. Three Practical Architecture Scenarios

### 18.1. Multi-Tenant SaaS with Many Small Tenants

**Problem:** 2,000 businesses use an invoice management app, each with modest file counts and similar retention needs.

**Starting approach:** shared private bucket per environment and Region using `tenants/<id>/*`; metadata/authorization in Spring Boot + RDS. Runtime OSS permissions scoped to the bucket; clients receive signed URLs only after permission checks. Include inventory, tagging, auditing, and shared versioning/lifecycle policies.

**When to change:** when a tenant needs custom retention or encryption that cannot be safely expressed in the shared bucket, or requires stricter administrative separation, migrate them to a dedicated bucket/account.

### 18.2. Enterprise Tenants Requiring High Isolation

**Problem:** 20 large customers, each with distinct data retention, encryption, and audit commitments.

**Approach:** dedicated bucket per tenant in production account or dedicated account as required. Use a provisioning module for bucket policies, KMS, logging, lifecycle, quotas, DR, and alerts. The application consults a `tenant → bucket/Region` registry and forbids client overrides.

**Trade-off:** buckets and policies multiply, increasing resource orchestration; automated onboarding/offboarding must be built before tenant count grows.

### 18.3. E-Commerce Platform with Global Public Assets

**Problem:** public product images alongside private invoice documents.

**Approach:**

- Public product assets use a separate bucket/namespace with CDN and tuned cache keys/TTLs.
- Invoices use a private bucket, server-side authorization, and short-lived download URLs.
- The private bucket's Region matches compute placement and data residency rules, while public asset delivery leverages CDN per policy.
- Never apply `public, max-age=1y` caching rules to invoice download APIs or personalized responses.

**Trade-off:** two distinct security and invalidation pipelines; logs and costs must be tracked separately in operations.

## 19. Lab: Designing Buckets by Environment, Tenant, and Region

**Lab goal:** validate a secure OSS design with zero leakage between `dev` and `prod` or between tenants `t-17` and `t-26`, while analyzing the benefits and limits of prefix isolation.

**Prerequisites:** an authorized Alibaba Cloud lab account, appropriate budget, at least one supported OSS Region, OSS API/SDK testing tools, and a mock app with two tenant principals. Never use production data or credentials. If multiple accounts/Regions are unavailable, test feasible branches and document unimplemented design parts.

### 19.1. Phase 1 — Classification Table

```text
Environment: dev, prod
Tenant IDs: t-17, t-26
Object categories: invoices, avatars, temp-exports
Region: approved lab region
Confidentiality: private invoices, public demo assets
Retention: invoices per lab policy; short-lived temp exports
```

Choose valid, unique bucket names with owners/tags. Create one lab bucket for dev and one for prod, **or** simulate prod using a separate sandbox environment if creating real production resources is not permitted.

### 19.2. Phase 2 — Default Policies

1. Set document buckets to private and enable supported public-access blocking mechanisms.
2. Configure encryption suited to the Region and budget.
3. Grant the app RAM role only required permissions; withhold bucket deletion or policy modification rights.
4. Create at least two test objects:

```text
tenants/t-17/invoices/lab-a.pdf
tenants/t-26/invoices/lab-b.pdf
```

5. Use two application principals, each authorized to read only its own tenant's files.
6. Test querying the other tenant's file ID and direct URL/key: the API must reject the request and never issue overly broad credentials.

### 19.3. Phase 3 — Upload/Download and CORS Checks

1. Client t-17 requests an upload intent.
2. Backend determines tenant from principal and generates a key under `tenants/t-17/*`.
3. Client uploads a mock file via signed URL or scoped STS.
4. Backend verifies size and checksum, transitioning state to AVAILABLE.
5. Client t-17 downloads the file after authorization.
6. Client t-26 attempts to download using t-17's file ID: API refuses to issue a URL.
7. Test anonymous GET on the bucket/object and cross-origin browser requests.
8. Verify that CORS is not authorization; never treat "browser blocked it" as proof that a private object is secure.

### 19.4. Phase 4 — Lifecycle Rules and Cost

1. Create a mock file under `temp-exports/` and an approved lab-duration lifecycle rule.
2. If versioning is enabled, create two versions of a test key and verify listing/restoration.
3. Measure storage size, object count, and mock request count during testing.
4. Estimate relative costs across storage/requests/traffic/replication.
5. Simulate migrating tenant t-26 to a dedicated bucket using **mock data**, verifying pre/post mappings.
6. Clean up lab resources per policy; never delete real data or shared keys.

### 19.5. Evidence to Capture

| Test | Expected Result |
| --- | --- |
| Dev/prod bucket separation | Dev role cannot read prod bucket |
| Private bucket | Anonymous access blocked |
| Tenant t-17 upload | Backend-generated key under t-17 prefix |
| Tenant t-26 reads t-17 file via API | Authorization denied |
| Scoped STS/signed URL | Cannot list/get other tenants |
| Object versions | Versions managed per policy |
| Lifecycle | Rule applies only to approved keys/tags |
| Encryption | Metadata/config reflects intended state |
| Cost allocation | Distinguishes storage, requests, traffic, and shared overhead |
| Region | Actual bucket belongs to chosen Region, not inferred from name |
| Lab migration | Object count/size/checksum match after copy |
| Cleanup | No stray buckets, objects, tokens, or unmanaged lab resources left |

## 20. Common Issues and Troubleshooting

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| User t-26 reads t-17's file | IDOR/BOLA or broad backend role, client-controlled key | Inspect authorization, RDS metadata, RAM/bucket policy |
| Anonymous GET succeeds | Public bucket/object policy or ACL | Check Block Public Access, bucket policy, and ACL |
| Upload returns 403 | Role/policy wrong resource/action, expired URL, wrong endpoint | Check request ID, key, expiry, and principal |
| ListObjects exposes other tenants' keys | Overly broad bucket-level list permission, prefix filtered only in UI | Inspect ListBucket permissions and conditions |
| CORS fails while curl works | Browser-origin policy, not network auth | CORS rules/preflight and request headers |
| Signed URL expires early | Clock skew, TTL, re-encoded URL, expired credentials | Track signing timestamp, method/key/host |
| File exists in OSS but RDS stays PENDING | Callback/verify worker failed, lost event | Check HEAD/checksum, retry/outbox, record status |
| RDS AVAILABLE but OSS 404 | Failed copy, accidental delete, wrong Region/bucket/key | RDS mapping, object existence, versions/delete markers |
| Public image does not update | CDN/browser cache or unversioned URL | Cache-Control, CDN purge/key, and object version |
| Rising costs | Versioning, traffic, requests, replication, incomplete multipart | Storage class reports, inventory, CDN/OSS billing |
| Incomplete replication | Policy/source filter, permission/KMS error, backlog | Check replication status and source/destination |
| SSE-KMS error on GET | Wrong KMS permissions/key state/Region | Audit keys/roles and policies |
| Tenant deletion incomplete | Noncurrent versions, replicas, backups, legal retention | Build inventory, restore/retention plan |
| Bucket created in wrong Region | Misconfigured registry/config or wrong selection | Bucket/endpoint metadata, app mapping |
| Hard to rename bucket | Name affects endpoints/policies, not arbitrarily renameable | Create new bucket + controlled migration/cutover |

**Layered investigation workflow:**

1. Identify the request's principal, tenant, environment, and Region.
2. Check API authorization and file owner metadata in RDS.
3. Determine the exact bucket/key/version/endpoint used.
4. Inspect RAM role/STS policies, bucket policies, ACLs, and encryption/KMS.
5. For signed URLs, check method, expiry, host, headers, and system clock.
6. Verify object existence, versioning/delete markers, lifecycle, and replication.
7. If behind CDN, determine whether the response came from edge or OSS origin; check cache policy.
8. Fix the root cause; never make a bucket public or grant `oss:*` to work around a 403.
9. Retest with both an authorized and an unauthorized principal, and log audit/events.

## 21. Production Readiness Checklist

- [ ] Every environment has reviewed bucket/role or account isolation.
- [ ] Tenancy model (shared-prefix, per-bucket, or per-account) chosen based on risk, quotas, and cost.
- [ ] Tenant IDs supplied by trusted backend; object keys never taken directly from client input.
- [ ] Bucket Region chosen per compute placement, data residency, latency, and DR plan.
- [ ] Private document buckets block anonymous access; Block Public Access and policies tested.
- [ ] Least-privilege RAM roles/STS in place; no long-lived AccessKeys in code/CI/JARs.
- [ ] Bucket/object policies verified across GET/PUT/DELETE/LIST/COPY/MULTIPART/VERSION.
- [ ] Application validates RDS ownership before every download, signed URL, or STS issuance.
- [ ] Signed URLs are short-lived, tightly scoped, and excluded from analytics and logs.
- [ ] Encryption at rest and TLS verified; KMS has proper permissions and key recovery mechanisms.
- [ ] Lifecycle/versioning/retention approved against real data and compliance rules.
- [ ] Tenant deletion procedure covers object versions, replicas, multipart uploads, backups, and metadata.
- [ ] Auditing/logging, public exposure / policy drift detection, and cost alerts configured.
- [ ] Replication/DR tested for recovery; RPO=0 is not assumed.
- [ ] Bucket/Region migration and rollback plan based on object inventory ready.
- [ ] File uploads validated for size, content type, checksum, and malware where needed.
- [ ] Tenant quotas, rate limiting, multipart cleanup, and lifecycle policies in place.
- [ ] Cost allocation separates storage, requests, traffic, KMS, replication, and lifecycle/retrieval.
- [ ] IaC/provisioning modules reviewed; tagging/ownership clear; quotas monitored.
- [ ] Cross-tenant and cross-environment tests prove isolation.

## 22. Review Questions and Design Scenarios

1. How do an OSS bucket, object key, prefix, and Region differ?
2. Why does having `tenants/t-17/` alone not prove data isolation?
3. With 5,000 small tenants sharing the same retention policy, why is a shared bucket often more sensible than one bucket per tenant?
4. When an enterprise tenant requires dedicated encryption and retention, what benefits do bucket-per-tenant or account-per-tenant models provide?
5. Why shouldn't production and staging data share the same bucket?
6. Through what paths can a backend authorized to read an entire bucket leak data across tenants?
7. Why store file metadata and tenant ownership in RDS instead of trusting a client-supplied key?
8. How does CORS differ from OSS access control?
9. What are the strengths of signed URLs and STS, and what authorization still belongs in Spring Boot?
10. Why doesn't naming a bucket with `sg` prove the data resides in a desired Region?
11. Does cross-region replication guarantee RPO=0 and replace backups? Why or why not?
12. With versioning enabled, does deleting an object key guarantee all versions are deleted?
13. How do you ensure tenant deletion requests also cover DR buckets and metadata?
14. When moving a tenant from a shared prefix to a dedicated bucket, what must be handled besides copying objects?
15. What costs can accrue beyond stored bytes?
16. Why can an already issued signed URL make immediate access revocation difficult?
17. If a KMS key is disabled, which tenants are affected? How do you design to reduce blast radius?
18. As Spring Boot scales out, how should RAM roles/temporary credentials be consumed?
19. How do you verify that tenant t-26 **cannot** list or GET t-17's objects?
20. When should you use NAS instead of OSS, and when is an ECS cloud disk more appropriate?

**Capstone Exercise:** Design a `document-service` platform serving 800 small tenants and 12 enterprise customers. The system has prod/staging, users across multiple regions, a Spring Boot backend behind ECS/ALB, and metadata in RDS. Propose bucket names, Region mapping, tenancy model, RAM/STS setup, object keys, upload/download flows, encryption, versioning/lifecycle, replication/DR, cost model, and tenant deletion/migration procedures. Explain at least two alternatives and justify your final choice.

**Success criteria:** learners clearly separate **naming conventions**, **actual authorization**, **storage locality**, and **lifecycle policies**; demonstrate zero cross-access between two principals; and provide runbooks for onboarding, restore, migration, cost reporting, and tenant deletion.

## 23. Official Documentation to Cross-Check

Prioritize Alibaba Cloud documentation matching your exact Region and version:

- **Alibaba Cloud OSS — Buckets and Regions:** bucket creation, naming rules, endpoints, quotas, permissions, and Region-specific features.
- **OSS Access Control / Block Public Access / Bucket Policy / ACL:** anonymous access, cross-account access, object-level authorization, and policy conditions.
- **Alibaba Cloud RAM / STS / ECS instance roles:** temporary credentials, AssumeRole, object-prefix resource scoping, and list permissions.
- **OSS Java SDK:** credential providers, upload/download/multipart, presigned URLs, metadata, checksums, timeouts/retries.
- **OSS Server-Side Encryption / KMS:** SSE options, key permissions, auditing, Region availability, and pricing.
- **OSS Versioning / Lifecycle / Object Lock:** version IDs, delete markers, noncurrent versions, retention, legal holds, and object deletion.
- **OSS Replication / Backup / Disaster Recovery:** cross-region replication, lag, historical object sync, failover/failback, and consistency.
- **OSS Inventory / Monitoring / Billing:** storage classes, object counts/bytes, request metrics, usage reports, budgets, replication costs.
- **Alibaba Cloud ECS/SAE/ACK/FC and VPC:** internal endpoints, network routing, role credentials, and compute-to-OSS access paths.
- **Spring Boot / Java security:** file upload validation, business authorization / IDOR prevention, streaming, auditing, and RDS metadata management.

**Final principle:** **Buckets isolate resources; prefixes organize objects; IAM/policies and the application actually enforce permissions; Region determines where data resides; lifecycle/replication govern retention and recoverability.** Only when all of these layers align is a multi-environment, multi-tenant, multi-Region OSS design both secure and operable.
