# Object Storage Policy: Designing and Testing Secure Authorization for Cloud Object Stores

## 1. What Is an Object Storage Policy?

In the **Cloud and Infrastructure** chapter of the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, an **object storage policy** is the set of rules determining **which subject may perform which action on buckets/containers, objects, and related resources in what context**. These rules may reside in the cloud service (IAM, bucket policies, container access policies), in the application (RBAC, ABAC, object-level ACLs), or in temporary capability-granting layers such as signed URLs/capabilities.

An object store typically stores files as **object keys** inside a **bucket/container**: images, receipts, exports, reports, backups, logs, or deployment artifacts. Unlike a disk with traditional filesystem directories, many object stores use **keys/prefixes** to simulate folders; having keys start with the same prefix **does not prove** two objects share the same access permissions.

Consider a SaaS product:

~~~text
Bucket: private-business-documents

tenants/tenant-a/reports/R17/original.pdf
tenants/tenant-a/reports/R17/export-2026.csv
tenants/tenant-a/invoices/I09/scan.png
tenants/tenant-b/reports/R18/original.pdf
system/audit/2026/11/events.jsonl
~~~

Alice logs into tenant A and holds **report:read** on R17, yet lacks **report:export** and may not read tenant B's reports. If the application passes R18's object path straight into the cloud SDK using an all-powerful credential, merely knowing the object key suffices to download another tenant's data. If a signed URL is issued for R17 yet points to an export file containing multiple departments, API-layer RBAC checks fail to properly protect the data.

**Object storage policies must address both layers:**

1. **Cloud/infrastructure authorization:** which workload/service principal may call List/Get/Put/Delete on which buckets or object paths, under which network, encryption, key, and cloud account conditions.
2. **Application authorization:** which business objects (resource) the end user (subject) may view/edit/download/export via which operation (action), in which tenant and context; and whether the actual data, URL, or job obeys those scopes and obligations.

**Granting cloud permissions to a service does not mean granting business permissions to a user.** An application may need technical permissions to read many objects to operate, yet still must check the requesting user's permissions before exercising that technical access.

### Learning Objectives

After this lesson, learners can:

1. Distinguish bucket/container, object key, object version, IAM identity policy, resource policy, ACL, network restriction, and signed URL/capability.
2. Map **subject–action–resource–context** to read, write, list, delete, versioning, and operational permissions in object storage.
3. Design **least privilege, default deny, tenant isolation, and object-level authorization** in both the application PEP and cloud control plane.
4. Prevent public exposure, credential over-privilege, confused deputy, prefix collision, IDOR/BOLA, signed URL misuse, and metadata leaks.
5. Understand how to coordinate bucket policies, IAM, KMS/encryption, workload identities, auditing, and lifecycle management.
6. Write policy templates, backend code, testing matrices, and rollout/rollback procedures without introducing fail-open paths.

## 2. Terminology and Protection Scope

| Concept | Meaning | Authorization Takeaway |
| --- | --- | --- |
| **Bucket/container** | Cloud provider's space holding objects | Permission on a bucket does not guarantee access to all objects |
| **Object key** | Identifier locating an object inside a bucket | A key is a **storage identifier**, not proof of authorization |
| **Prefix** | Leading substring of a key, often resembling folders | Needs safe namespace conventions; prefixes do not enforce tenants automatically |
| **Object version** | Version of an object's contents/metadata | Get/Delete permissions may need to consider version ID and retention |
| **IAM identity policy** | Permissions attached to user/role/workload principal | Must restrict actions/resources and principal trust |
| **Resource policy** | Permissions or denies attached to bucket/access point/resource | Can enable cross-account access or set guardrails; semantics vary by cloud |
| **ACL** | Access control list for objects/buckets or business objects | Cloud ACLs and business ACLs **are not identical** |
| **Object metadata/tags** | Object attributes, optionally used for classification | Never trust tags written by unauthorized parties |
| **Signed URL / SAS / capability** | Temporary permission via signed URL/token for operation/resource | Anyone possessing the URL can use it per token semantics; TTL/revocation need design |
| **KMS key** | Encryption key or key management service | Permission to read an object does not imply permission to decrypt |
| **PEP/PDP/PIP** | Enforcement, decision, and attribute provider points | Can reside in app, Cloud IAM, gateway, or object store |
| **Workload identity** | Identity of API/worker/job | Does not automatically represent end-user permissions |

**Do not confuse authorization with encryption.** Encryption at rest/in transit protects data against specific threats, yet a principal permitted `GetObject` and decryption can still read data outside business scope if the app skips authorization checks. Conversely, an IAM deny can block an operation even on unencrypted objects; the two protection layers complement each other.

### Operations Affecting Assets Beyond Object Data

Permissions to consider extend beyond file reads/writes:

- Listing buckets, prefixes, object names, and metadata can reveal information even without reading contents.
- Reading an older object version can recover data modified or hidden in the current version.
- Deleting objects, deleting specific versions, or altering retention can destroy data/evidence.
- Editing policies, public access, encryption configs, replication, or logging are **infrastructure admin** permissions, not file-upload permissions.
- Creating signed URLs or granting workers broad roles can let others exercise the app's cloud permissions.
- Object copies, multipart uploads, and batch jobs may take execution paths different from ordinary Get/Put endpoints.

## 3. Subject – Action – Resource – Context in Object Storage

An authorization check must answer:

~~~text
subject:
  businessActor = alice
  workloadActor = report-api-role
  activeTenant = tenant-a
action:
  report:download-original
  -> corresponding cloud operation: object read
resource:
  reportId=R17, objectRef from trusted metadata DB
  bucket=private-business-documents
  key=tenants/tenant-a/reports/R17/original.pdf
context:
  session, device, classification, retention, policy version,
  download purpose, signed URL expiry, and request origin
~~~

**Business actions and cloud operations do not map one-to-one.** `report:download-original` may map to one `GetObject`; `report:export` may spawn a job, read different database rows, write a new object, and issue a download URL. Checking only cloud `GetObject` leaves the system unaware of whether the user has permission to **export** data.

### Common Permission Matrix

| Requirement | Application Permission | Cloud Operations to Restrict | Additional Checks |
| --- | --- | --- | --- |
| View original | `document:read` | Get specific object | Tenant, ACL, classification, version |
| View metadata | `document:inspect` | Head/metadata operation | Do not leak filenames/tags beyond authorization |
| List documents | `document:list` | List bucket/prefix or metadata DB query | Scoped listing/count/pagination |
| Upload | `document:upload` | Put object/capability writing one key | Size, file type, malware scan, tenant |
| Replace file | `document:replace` | Put/version operation | Owner, status, ETag/version, audit |
| Delete | `document:delete` | Delete object/version | Legal hold, retention, SoD, recovery |
| Create export | `report:export` | Job + Put artifact + optional signed URL | Row/field scope, step-up, audit |
| Copy | `document:copy` | Read source + write destination | Authorized on both ends, no arbitrary tenant switch |
| Share | `document:share` | Create scoped grant/capability | Business ACL and TTL, never publicize bucket |
| View old version | `document:read-history` | Read specific version | Retention, classification, and history permissions |
| Edit bucket policy | `storage-policy:manage` | Cloud control-plane operations | Platform-level approval and guardrails |

**Note:** Exact cloud permission names differ across AWS, Google Cloud, and Azure. This table describes **authorization goals**, not an exact API/permission list for every provider.

## 4. Architecture Diagram and Trust Boundaries

~~~mermaid
flowchart TD
    U[Browser / mobile / API client] --> A[App API: authentication]
    A --> E[Application PEP]
    E --> P[Application PDP: RBAC / ABAC / ACL]
    P --> M[(Trusted tenant / resource metadata)]
    P --> R[(Roles / relationship / policy versions)]
    E --> S{Permit + scope + obligations?}
    S -- No or unknown --> D[DENY / safe error]
    S -- Yes --> G[Object access broker / scoped service]
    G --> I[Cloud IAM + bucket/container policy]
    I --> O[(Private object storage)]
    G --> Q[Export job queue]
    Q --> W[Worker with own PEP]
    W --> I
    E --> L[Audit / transaction outbox]
    W --> L
~~~

Evaluation occurs at multiple boundaries:

1. **Client → API:** URI, `objectId`, `tenantId`, MIME type, metadata, and headers supplied by the client are **untrusted**. Authenticate callers before treating input as a valid business request.
2. **App PEP → app PDP:** Check **subject, business action, resource object, and context**; decisions may include scopes and obligations.
3. **App service → cloud storage:** Workload IAM roles carry technical permissions that must be **restricted by prefix/bucket/action** without unnecessary broad grants.
4. **Queue → worker:** Jobs may arrive delayed or be tampered with if provenance is unprotected; workers must enforce initiating actor/tenant/effective scope per policy.
5. **Signed URL → object service:** Clients can access objects **bypassing the API**; the object store typically checks capability signature/scope, so the app must issue exact URLs and never treat issuance-time checks as perpetual permission.
6. **Audit → log store:** Object access logs, IAM policy changes, and business logs must correlate sufficiently without accidentally recording signed URLs or customer data.

**Two complementary control layers:** Cloud IAM/bucket policies protect storage credentials and limit blast radius; application PDP/PEP protects individual users/tenants/objects. Never expect one layer to completely replace the other.

### Confused Deputy in Object Storage

A service permitted to read an entire bucket for file processing can be exploited by Alice to read Bob's object if an endpoint simply takes a key from the request and calls the cloud SDK:

~~~text
User Alice -> GET /files?key=tenants/tenant-b/reports/R18/original.pdf
API service role -> GetObject(key)  // broad cloud role
Object store -> returns bytes
API -> returns bytes to Alice
~~~

The cloud store only sees that the **service role** has permission, unaware that Alice lacks an ACL on R18. This is an application authorization and trust-boundary failure: **workload privilege was exercised as business privilege**.

## 5. Identity Policy, Resource Policy, and Effective Result

Each cloud has its own model, yet typically requires coordinating:

**Identity policy:** Attaches permissions to principals (machine roles, users, managed identities/service accounts). For instance, the report API only needs to read objects under the designated report prefix without editing bucket policies.

**Resource policy:** Attaches permissions or denies to buckets/access points/containers, enabling guardrails, cross-account access, or access-path limits. Availability and expressiveness vary by product.

**Organization guardrails:** Organization/account/subscription/project-level controls, such as public access restrictions, scopes, permissions boundaries, or service control policies; these can constrain even admins.

**Network conditions:** Private endpoints/VPC endpoints, storage firewalls, allowed network origins. Network conditions **supplement**, never replace, identity and resource authorization.

**Encryption/key policy:** A principal needs permissions on both the object and (under certain encryption modes) permission to use the associated key; never infer decryption rights from application permissions.

**Object ownership and ACL modes:** Some platforms let you disable or narrow storage-layer ACLs. If ACLs are enabled alongside IAM, understand how the two interact; never assume cloud object ACLs equal business ACL tables.

### Decision Principles

- **Default deny:** Without valid permission, no access.
- **Explicit deny / guardrails:** On supporting systems, denies apply per provider effective-evaluation rules; never let arbitrary allows override platform protections.
- **Least privilege:** Grant permissions by action, bucket/key, environment, identity, and actual conditions.
- **Least authority for workloads:** Even with an app bug, the cloud role must not be able to edit policies, disable logs, or access all tenants.
- **Do not guess semantics across clouds:** A `GetObject`-equivalent permission at one provider does not necessarily share naming, precedence, or ACL interactions at another.

### The "Bucket Is Private So the App Is Safe" Fallacy

A private bucket stops direct anonymous Internet access, **yet an API using a valid role can return any object that role can read**. Test for BOLA/IDOR in the API, authorize by business object, verify tenant and row/field scope, and never accept arbitrary keys from clients.

## 6. Tenant Isolation: Prefixes Are Only a Namespace Layer

Organizing keys by tenant aids management and IAM scoping:

~~~text
tenants/{trustedTenantId}/documents/{documentId}/{opaqueObjectId}
~~~

Yet two risks must be distinguished:

1. **Storage authorization:** Is the cloud role allowed to Get/Put keys under tenant A's prefix?
2. **Application authorization:** Is the user in tenant A allowed to read/download a specific document ID under tenant A's prefix?

A cloud policy letting a service role read **all objects under `tenants/tenant-a/`** does not mean Alice can read all documents of tenant A. Bob and Alice may share a role yet have different ACLs.

### Constructing Keys Server-Side from Trusted Metadata

Never let clients choose full buckets/keys:

~~~typescript
// UNSAFE: client controls cloud storage path.
async function downloadUnsafe(request: any) {
  const key = request.query.key;
  return objectStore.getObject("private-business-documents", key);
}
~~~

Instead, the client sends a **logical document ID**; the server resolves `objectRef` from a tenant- and ACL-scoped database:

~~~typescript
async function resolveAuthorizedObject(
  actor: Principal,
  documentId: string
) {
  const doc = await documents.findWithinTenant({
    tenantId: actor.activeTenantId,
    documentId
  });
  if (!doc) throw notFoundOrForbidden();

  const decision = await authz.evaluate({
    subject: actor,
    action: "document:download",
    resource: doc,
    context: trustedRequestContext()
  });
  if (decision.kind !== "PERMIT") throw notFoundOrForbidden();

  return {
    bucket: doc.storageBucket,
    key: doc.storageKey,
    versionId: doc.storageVersionId,
    obligations: decision.obligations
  };
}
~~~

This is **pseudocode**; real implementations must verify `objectRef`/tenant namespaces against trusted data sources and enforce obligations before downloading or issuing signed URLs. If DB metadata could be mis-mapped or tampered with, include appropriate integrity, ownership, and version checks.

### Prefix Collision and Canonicalization

Naive string checks easily introduce bugs:

~~~text
allowed tenant prefix: tenants/tenant-a
unintended key:        tenants/tenant-ab/documents/X
~~~

Using `startsWith("tenants/tenant-a")` matches `tenant-ab`'s key as well. Enforce segment boundaries and clear parser/canonical forms:

~~~text
tenants/tenant-a/   // includes / namespace separator
~~~

Even then, **in-app prefix checks do not replace cloud policies and database tenant checks**. Keys may involve URL encoding, Unicode, delimiters, dot segments, and strings parsed differently across SDKs/APIs. Never apply arbitrary filesystem-style path transforms and treat object keys as disk paths. Generate keys from server-controlled IDs, validate schemas, and store canonical keys.

### One Bucket or One Bucket per Tenant?

| Model | Advantages | Risks/Trade-offs |
| --- | --- | --- |
| One bucket, multiple tenant prefixes | Centralized administration, simpler infrastructure | Requires very tight IAM namespaces and app ACLs; large blast radius if role is broad |
| Dedicated bucket/container per tenant | Stronger isolation of configs, logs, encryption, and lifecycle | Increases resource count, quota/config drift, operational overhead |
| Buckets by data tier/classification + tenant prefix | Flexible by classification/region | Easily complicates policy mapping and key management |

There is no single choice for every product. Decisions depend on tenant scale, compliance requirements, cloud quotas, data residency, logging configs, replication, per-tenant keys, and automation/testing capability.

## 7. Object Storage Action Matrix and Least Privilege

A minimal permission set should enumerate **specific operations**. For example, for a workload named **report-download-api**:

| Operation | Needed? | Rationale |
| --- | --- | --- |
| Get identified object | Yes, for authorized objects | Needed to download files |
| Head/metadata | Possibly | Verify size, content type, version |
| List bucket | Usually no | API resolves keys from metadata DB; listing increases filename exposure |
| Put object | No | Download-only workload needs no uploads |
| Delete object/version | No | Must not destroy data |
| Change bucket policy/ACL/public access | No | Must not alter infrastructure |
| List object versions | Not by default | Can expose history |
| KMS decrypt | Only required keys if objects use KMS | Scope key and context where supported |

For an **upload-service**, Put within the right prefix/scope—plus possibly multipart-related operations/abort and Head for verification—is needed; do not add Delete or policy-management operations. A **lifecycle/backup worker** needs a different, dedicated service identity with separate auditing.

**Never grant broad wildcards just so the SDK "works safely."** If a deployment fails due to missing permissions, inspect logs/audits for the exact denied operation, add it deliberately, and test. SDKs may invoke helper APIs, yet you must still distinguish essential operations from dangerous permissions.

## 8. AWS S3: IAM Policy Example Separating `ListBucket` and Object Permissions

The example below uses **AWS IAM identity policy JSON syntax** intended for **an IAM role pinned solely to tenant A's workload**. This is an educational sample for understanding Resource/Action/Condition, **not a drop-in production configuration**. Bucket/role names are fictional; effective permissions also depend on bucket policies, permission boundaries, SCPs, resource ownership, KMS, and other controls.

~~~json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "ListOnlyTenantAPrefix",
      "Effect": "Allow",
      "Action": ["s3:ListBucket"],
      "Resource": "arn:aws:s3:::example-private-documents",
      "Condition": {
        "StringLike": {
          "s3:prefix": [
            "tenants/tenant-a/",
            "tenants/tenant-a/*"
          ]
        }
      }
    },
    {
      "Sid": "ReadAndWriteOnlyTenantAObjects",
      "Effect": "Allow",
      "Action": [
        "s3:GetObject",
        "s3:PutObject"
      ],
      "Resource": "arn:aws:s3:::example-private-documents/tenants/tenant-a/*"
    }
  ]
}
~~~

### How to Read This Policy

1. **`s3:ListBucket`** applies to the **bucket ARN**, not object ARNs. The **`s3:prefix`** condition restricts prefix values in list requests; it does **not** control permission to read object contents.
2. **`s3:GetObject`** and **`s3:PutObject`** apply to object ARNs beneath **`tenants/tenant-a/`**, not the whole bucket.
3. This role receives no `DeleteObject`, `PutBucketPolicy`, or `PutBucketPublicAccessBlock` in the sample policy.
4. A caller without `ListBucket` can still receive `GetObject` for specific keys; APIs resolving keys from metadata usually do not need List permissions.
5. Writing under tenant A's prefix **does not prove the object belongs to Alice's business document**, nor guarantee safe file contents. The application PEP must check user actions and target objects.

**Critical limitation:** this example is safe only when the IAM role is **not shared across multiple tenants without additional isolation**. If one role serves all tenants, hardcoding `tenant-a` does not solve multi-tenancy. Use roles/sessions bound to verified tenants or an object broker strictly controlling namespaces, keeping role permissions minimal at the infrastructure layer. For IAM conditions using session tags, protect where **tags are attached** so tenants cannot request another tenant's tags.

### Sample Bucket Guardrail: Denying Non-TLS Requests

Example **bucket policy** with an explicit Deny:

~~~json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "DenyInsecureTransport",
      "Effect": "Deny",
      "Principal": "*",
      "Action": "s3:*",
      "Resource": [
        "arn:aws:s3:::example-private-documents",
        "arn:aws:s3:::example-private-documents/*"
      ],
      "Condition": {
        "Bool": {
          "aws:SecureTransport": "false"
        }
      }
    }
  ]
}
~~~

This guardrail **does not grant any access itself**; it solely denies insecure transport per policy conditions. Ensure matching storage/network/account settings, evaluate per cloud rules, and test. Never treat TLS conditions alone as sufficient for confidentiality, tenant authorization, or encryption at rest.

### ARN/Condition Warnings

- Bucket listing and object access have **different resource scopes**; never apply `s3:prefix` to `GetObject` thinking it restricts object keys.
- A user being able to call `GetObject` on guessable keys does **not** mean they need `ListBucket`; blocking listing does not replace object authorization.
- Bucket policies and IAM policies do not merely intersect under "both must Allow"; AWS evaluates effective access based on resource ownership, same-account vs. cross-account, session policies, boundaries, and guardrails. **Explicit denies and detailed platform evaluation rules** must be analyzed in context.
- Conditions such as encryption headers, object tags, and network context should only be placed on actions and API states supported by the provider; do not apply generic conditions across all actions if doing so breaks semantics.
- Syntactically valid JSON policies can still grant overly broad permissions; reviews must analyze **effective permissions**, not merely lint.

## 9. Three Cloud Ecosystems: Equivalent Thinking, Different Semantics

The conceptual framework applies across clouds, yet **never copy policies verbatim**:

| Purpose | AWS S3 | Google Cloud Storage | Azure Blob Storage |
| --- | --- | --- | --- |
| Workload identity | IAM role / temporary credentials | Service account / workload identity | Managed identity / Microsoft Entra identity |
| Storage permissions | IAM policies, bucket/access point policies, certain ACL modes | IAM roles/conditions, bucket-level policies, ACLs if model allows | Azure RBAC data actions, storage account/container controls, ACLs in some Data Lake models |
| Block public exposure | S3 Block Public Access and bucket/access policy reviews | Public access prevention, IAM/ACL controls per config | Container public access controls and account restrictions |
| Temporary URL/capability | Presigned URL/POST | Signed URL and corresponding mechanisms | SAS and scoped permissions |
| Encryption/keys | SSE, KMS keys/policies | Encryption and Cloud KMS per config | Encryption and Key Vault per config |
| Network boundary | VPC endpoints/policies or suitable network controls | VPC Service Controls and private access patterns per architecture | Private endpoints, storage firewall/network rules |
| Auditing | CloudTrail and storage access telemetry per config | Cloud Audit Logs and corresponding logging | Azure Monitor/diagnostic logs as applicable |

**Column entries are product examples, not exact permission-mapping tables.** In particular, Azure Blob with hierarchical namespace/ADLS Gen2 adds filesystem-like ACL semantics; Google Cloud Storage offers uniform bucket-level access affecting object ACL usage; AWS S3 has object ownership/ACL mode settings. For each project, verify current documentation and real **effective permissions**.

### Checklist Before Multi-Cloud Deployment

1. Are **control-plane** and **data-plane** permissions separated?
2. Which permissions do list/read/write/delete/version operations require?
3. How do resource policies, identity policies, ACLs, organization policies, and network constraints interact?
4. Under what conditions do signed tokens become invalid when credentials/keys/roles rotate, and what is their maximum lifetime?
5. Is data-access logging enabled by default or requiring configuration? What are latency and retention?
6. Which additional policies or identities do encryption keys and decryption rights require?
7. At which layers are public access, anonymous access, and cross-account sharing checked/prohibited?

**Never assume a "read blob" permission in cloud A behaves identically to a "read object" permission in cloud B** regarding metadata, versions, tags, ACLs, or signed URL issuance.

## 10. Signed URLs: Temporary Access via Capabilities

A **signed URL** or equivalent token lets clients call the object store directly within the **method, resource, signed parameters, and lifetime scope** defined by that mechanism. It offloads large-file bandwidth from proxies/APIs while introducing a new trust boundary.

~~~mermaid
sequenceDiagram
    participant U as User / browser
    participant API as Application PEP
    participant PDP as RBAC/ABAC/ACL authority
    participant DB as Trusted object metadata
    participant S as Cloud object storage
    participant A as Audit

    U->>API: Request download document R17
    API->>DB: Resolve R17 within verified tenant
    API->>PDP: Can user download this version?
    PDP-->>API: PERMIT + scope/obligations
    API->>API: Enforce obligations, bind exact object
    API->>A: Record signed-link issuance
    API-->>U: Short-lived signed GET URL
    U->>S: GET exact object via signed URL
    S-->>U: Bytes if signature/conditions valid
    S->>A: Storage access log, if configured
~~~

**Anyone holding the URL may be able to use it** subject to provider-specific conditions. Never treat a signed URL as an authenticated user session at download time unless additional binding mechanisms exist. Therefore:

- URLs must have a **short lifetime proportional to sensitivity**, exact required method (GET or PUT), and specific bucket/object key/version.
- Only **issue** after the app checks tenant, ACL, action, classification, and obligations.
- Never issue signed URLs for an **arbitrary key** sent by the caller.
- Avoid placing signed URLs in logs, analytics, referrers, or unnecessary error payloads; URLs carry temporary authorization credentials.
- Configure response headers/content disposition to mitigate unwanted browser execution/download risks.
- If one-time downloads, current-actor access checks, or immediate revocation are needed, **ordinary signed URLs may fall short**; use a download broker or dedicated stateful capability revocation mechanism.
- Distinguish **issuance time** from **the time the object store serves bytes**. User permissions may be revoked in between.

### Is Revoking a Signed URL Simple?

You cannot claim "deleting an in-app grant immediately invalidates the URL." Signed URLs are validated by the object store using its own signing credentials/keys and conditions; if app ACLs change while the URL remains valid, access **can continue** until expiry or platform-supported invalidation.

Options to evaluate: short TTLs, brokered URLs with fresh authorization, rotating signing keys/credentials (affecting other URLs), altering object/key/version, and conditional policies; each carries availability/consistency trade-offs and does not always revoke immediately across all clients.

### Signed GET and Data Scope

A signed GET for an **entire file** cannot enforce row-level filtering inside a CSV/PDF. If Alice is only allowed D1 data, the API/worker must **generate a filtered D1-only artifact** and sign that artifact's URL. Never point the URL at a source file holding D1+D2 expecting the browser to read only D1.

## 11. Direct Uploads: Temporary Write Grants, Quarantine, and Publishing

Common direct-upload flow:

~~~mermaid
sequenceDiagram
    participant U as Browser
    participant API as Upload API / PEP
    participant DB as Metadata DB
    participant S as Private object storage
    participant V as Validation / scanning worker

    U->>API: Request upload document for tenant A
    API->>API: Authorize document:upload + tenant/limits
    API->>DB: Create pending upload with opaque key
    API-->>U: Short-lived scoped upload capability
    U->>S: PUT/POST bytes to exact pending key
    U->>API: Complete upload with upload ID
    API->>S: Verify actual object metadata/version
    API->>V: Scan/validate bytes or enqueue trusted job
    V-->>API: Accepted or rejected
    API->>DB: Publish authorized object reference
~~~

### Conditions to Check

**Before issuing upload capability:** authenticated principal, active tenant, quota, action, logical resource, create/update permissions, server-generated object key, file type, and policy.

**When creating capability:** exact method, quarantine/pending key/prefix, expiry, signable headers or form conditions; if the platform supports signing constraints for content length, checksum, or content type, enforce them via the exact API; **never treat client-declared `Content-Type` as proof of safe contents**.

**Post-upload:** reconcile actual object against pending record, size, checksum/ETag per provider semantics, version/generation, malware scan, content sniffing, metadata, and business rules. Never publish the object to other users before validation completes if policy requires it.

**For replacements:** check document state, ACL, expected object version, or ETag/conditional writes to prevent concurrent overwrites. An unexpired signed PUT may be replayed or overwritten per platform semantics without explicit protection.

### Quarantine and Keeping Unverified Files Private

A **pending** prefix/bucket with separate roles/permissions prevents anyone else from downloading unscanned files. Once valid, a trusted service updates metadata status or copies into an authorized publish scope, verifying target permissions and auditing. Never rely solely on the client sending `scanPassed=true`.

### Multipart Uploads and Cleanup

For large files, multipart/block uploads involve multiple steps and tokens. You must:

- Bind `uploadId` to actor, tenant, target key, and pending record.
- Enforce size/part count/timeout limits and restrict complete or abort operations.
- Prevent callers from completing multipart uploads belonging to another session/tenant.
- Run periodic cleanup on unfinished uploads so they do not consume resources indefinitely.
- Validate and scan the final assembled object after completion rather than treating individual parts as approved files.

**Common bug:** the API checks `document:upload` when requesting the URL, yet the `complete` endpoint accepts any `uploadId` and attaches a tenant B object to a tenant A document. Enforce authorization at **creation, completion, and publishing**.

## 12. Download Brokers, CDNs, and Sensitive Content

Three download strategies exist:

| Strategy | Strengths | Limitations |
| --- | --- | --- |
| API proxy stream | Authorizes every request, checks obligations, logs details | Increases API load/bandwidth |
| Short-lived signed object URL | Client downloads directly, scales well | Bearer capability persists after issuance, harder revocation |
| CDN signed URL/cookie | Optimizes content delivery | CDN cache keys/TTLs, invalidation, and authorization must be exact |

**CDNs do not inherently understand RBAC/ABAC.** If cache keys omit tenant/user/scope when serving permission-dependent responses, a private object can be served from cache to another caller. For sensitive content, specify **where caching is allowed, under what conditions, and for how long**, with cross-tenant negative tests.

### Content Disposition, Browsers, and Response Data

Never let users upload HTML/SVG/scripts and serve them directly from a domain holding application cookies without strict security policies. Consider:

- Separating upload-serving domains from the application domain, isolating cookies/credentials.
- MIME-sniffing policies, content disposition, and appropriate security headers.
- Keeping signed URLs out of public HTML or easily shared telemetry.
- Configuring `Cache-Control` suited to sensitive data to prevent unintended browser/CDN caching.
- Scanning user-generated content for malware/active content per threat model.

### Downloading Asynchronous Exports

When an export job produces a file containing sensitive data, **`export:download`** is a distinct action. Verify who may download it, for how long, whether step-up is needed, which session created it, whether scope matches, and whether old URLs remain usable after revocation. Never infer "can view current report" ⇒ "can download every historical export file."

## 13. Object Metadata and Tags: Untrusted ABAC Attributes

Object tags/metadata can represent classification, tenant, retention category, or scan status. Yet **trustworthiness depends on who can write them and how they are validated**.

Example:

~~~text
Object X:
  tenant = tenant-a
  classification = restricted
  scanStatus = passed
~~~

If an upload client can write `classification=public` or `scanStatus=passed` metadata to satisfy a `GetObject` policy, that enables **ABAC spoofing**. Separate:

- **User-controlled metadata:** filename, description, client-claimed content type; UX use only, validate before use.
- **Security-critical attributes:** tenant ownership, classification, scan decision, retention state, ACL revision; owned by trusted services/authorities.
- **Derived attributes:** checksums, version IDs, virus scan outcomes, byte-inspected file types; stored with provenance/timestamps.

### Never Use Tags Alone as Tenant Authority

Key/prefix strings and tenant tags can drift or be altered. Trusted metadata DBs must map logical object → bucket/key/version/tenant/classification; when policies depend on storage tags, enforce separate **tag mutation** permissions and test explicitly.

### How Versioning Alters Attributes

Contents and metadata can differ across versions. If a policy checks only the **current version's classification** and then issues a signed URL for an **old version**, a restricted prior version could leak after being replaced with a public one (or vice versa). Define clear policies for history reading, version-specific metadata, and object retention.

## 14. KMS, Encryption, and Decryption Rights: Complementary Protection, Not Authorization

An application can encrypt across multiple layers:

- **Transport encryption:** TLS between clients, APIs, SDKs, object stores, CDNs, and workers.
- **Server-side encryption:** Data encrypted at rest by the object store; provider or KMS manages keys per config.
- **Customer-managed keys:** Organization actively manages keys, key usage permissions, and rotation lifecycles.
- **Client-side encryption:** App/client encrypts prior to upload; key management and decryption shift further toward client or app services.

### `GetObject` Permission Does Not Equal `Decrypt` Permission

In configurations using customer-managed KMS keys, principals need both permission to read the object **and** permission to use the decryption key in the proper context. If decrypt permissions are too broad, a service can read data across buckets/keys **whenever it also gains data access**; if too narrow, APIs suffer outages despite valid object policies.

**Never use KMS as a substitute for business ACLs:** a user permitted to use a key is not necessarily permitted to read report R17. Cloud permissions, object permissions, KMS key authorization, and app RBAC/ABAC must all coordinate properly.

### Appropriate Controls

| Control | Benefit | What to Verify |
| --- | --- | --- |
| Enforce TLS | Protects data in transit | No unintended plaintext HTTP paths |
| At-rest encryption | Protects stored data per threat model | Encryption policies cover both new and legacy objects |
| KMS key scope | Limits principals and usable keys | Avoid broad key grants across all workloads |
| Encryption context/conditions | Can scope by object/context in supporting APIs | Does context genuinely bind object/tenant and get enforced by provider? |
| Key rotation | Reduces key lifecycle risk | Does not break valid reads or invalidate backups |
| Key access logging | Aids decrypt investigations | Audits do not leak key material or data |

**Warning on encryption header conditions:** A policy denying `PutObject` without a specific encryption header can accidentally block valid **bucket default encryption** requests if written incorrectly. Test against exact endpoints, upload methods, SDKs, and bucket configs instead of blindly copying sample conditions.

### Per-Tenant Keys?

Per-tenant keys can isolate permissions, satisfy contractual clauses, or support dedicated workflows, at the cost of more keys, management overhead, KMS latency, rotation/revocation risk, and complexity. **Key separation alone does not solve cross-tenant BOLA** if the app issues URLs or decrypts on behalf of unauthorized users.

## 15. Versioning, Object Deletion, Retention, and Legal Holds

**Object storage policies must cover the full object lifecycle**, not just reading/writing the current version.

### Versioning

With versioning enabled, deleting a key may create a **delete marker** or require separate operations to delete specific versions, depending on the platform. Users lacking history-deletion permissions may still encounter special admin paths around restore/version listing.

Questions to answer:

- Who can read **old versions** of an object?
- Who can create new versions or alter metadata/classification?
- Are downloads allowed for versions replaced due to error/accidental deletion?
- If a document is revoked in the app, are old versions blocked at the download broker?
- Do lifecycle policies purge versions per retention and data regulations?

**Never infer history-read permissions from current-version read permissions.** A prior version may contain PII/secrets redacted from the latest version.

### Retention, Legal Hold, and Immutable Storage

Some providers support retention/object-lock/WORM models. These mechanisms prevent modification/deletion for a period or under legal hold, yet **do not decide who can read objects**.

| Need | Control |
| --- | --- |
| Prevent accidental deletion | Versioning, restrict Delete, recovery workflows |
| Preserve evidence | Policy-driven retention/holds, auditing |
| Regulatory deletion | Lifecycle and authorized deletion workflows covering versions/replicas/backups |
| Ransomware recovery | Immutable backups/object retention, separated IAM |
| Prevent leaking old data | Check GetVersion, signed URL versions, app ACLs |

**Guard retention-bypass or retention-policy-edit permissions carefully:** these are high-risk infrastructure permissions requiring review/SoD; never bundle them with ordinary `document:delete`.

### User-Requested Deletion

A `document:delete` command may need to:

1. Check tenant, owner/ACL, workflow status, retention, and legal holds.
2. Create a deletion intent/idempotency key and audit entry.
3. Update business state to block downloads immediately after deletion.
4. Handle deleting objects or markers/versions/replicas per data policy and provider semantics.
5. Reconcile async outcomes and report if blocked by holds/retention.

**Never report "permanently deleted" solely because a metadata row vanished** while object versions, backups, replicas, or signed URLs still exist.

## 16. Public Access and Sharing Configurations

Public exposure is among the largest object storage risks. Objects/buckets can become exposed via IAM/resource policies, ACLs, anonymous container settings, CDN origins, overly broad signed capabilities, or an unauthenticated proxy app.

### Three States to Distinguish

1. **Private object:** accessible only to authorized principals/capabilities.
2. **Intentionally public object:** assets approved for public access (e.g., marketing images); governed by dedicated policies, moderation, and isolated storage.
3. **Accidentally public object:** private data exposed publicly due to bug/config drift.

**Public-read is no substitute for `document:share`.** If Alice wants to share a document with Bob, create a specific in-app grant or narrowly scoped, time-bounded capability—never flip the bucket to public.

### Defense in Depth

- Enable account/project/storage-level **public access prevention** where supported by the cloud.
- Default sensitive-data buckets to **private**, disabling anonymous ACLs or public container access levels.
- Never give upload users permissions to alter bucket policies, public ACLs, or infrastructure settings.
- Use **separate public asset storage** when public assets are genuinely needed; avoid mixing public marketing assets in the same scope as customer documents whenever possible.
- Enforce policy-as-code/IaC reviews, public exposure scanners, config change alerts, and periodic effective-access checks.
- Run **anonymous access tests** against object URLs, CDN URLs, list endpoints, and sample objects—never trust a single `public=false` flag.

### Do Not Infer Private Because Bucket Policy Lacks `Allow "*"`

Storage resources may still be affected by identity policies, ACLs, access points, account settings, temporary tokens, or CDNs. Verify **effective exposure** using provider tools and live probes in controlled environments.

## 17. Network Boundaries, Private Endpoints, and Shared Credentials

Network controls can restrict storage access to approved locations, yet **network addresses are not user identities**.

Suppose a workload accesses storage over a private endpoint. That reduces public exposure, yet if the workload is exploited to call `GetObject` on arbitrary keys, the private network **cannot prevent application-layer BOLA**.

### Layers to Coordinate

| Layer | Protects | Cannot Replace |
| --- | --- | --- |
| Identity/workload IAM | Which principal may call storage APIs | End-user permissions on business objects |
| Bucket/resource policy | Acceptable actions/resources and conditions | Business roles/ACLs when a service proxies |
| Network firewall/private endpoint | Which network/region paths can connect | Subject- and object-level authorization |
| Encryption/KMS | Cryptographic protection and key permissions | Application scope/tenant checks |
| Application PEP | User actions, tenants, ACLs, and obligations | Limiting Cloud IAM blast radius if roles leak |

### Do Not Apply Network Denies Without Modeling Paths

A condition allowing requests only from a VPC endpoint can accidentally **break direct signed URL downloads from Internet browsers**, certain service-to-service calls, or workloads outside that endpoint. If the product relies on direct signed URLs, design consistent access paths or use an authorized proxy/CDN. Never blindly disable network conditions just to make features work; review the threat model.

### Workload Credentials

Prefer **temporary credentials / managed workload identities** over long-lived access keys stored in source code, images, or configs. Credentials must be issued to the exact workload/environment with minimal permissions. Rotation and secret scanning reduce risk, yet **a broad workload role remains dangerous if the service is compromised**.

**Cross-account delegation:** When delegating to a service in another account/organization, verify trust policies, principals, resource scopes, and anti-confused-deputy conditions (such as external identifiers or source bindings per platform model). A disambiguating identifier **does not replace** role assumption authorization and should not be treated as a shared secret guarding all permissions.

## 18. Backend Example: Issuing a Signed Download URL After Authorization

The following TypeScript example uses **hypothetical interfaces** requiring no specific SDK. It focuses on invariants that must hold before returning a capability to a client.

~~~typescript
type Principal = {
  id: string;
  activeTenantId: string;
  sessionId: string;
};

type DocumentRecord = {
  id: string;
  tenantId: string;
  ownerId: string;
  classification: "public" | "internal" | "restricted";
  status: "active" | "deleted" | "quarantined";
  storageBucket: string;
  storageKey: string;
  storageVersionId: string | null;
  aclRevision: string;
  dataRevision: string;
};

type PermissionDecision =
  | {
      kind: "PERMIT";
      policyVersion: string;
      expiresAtEpochMs: number;
      obligations: readonly string[];
      permittedObjectVersion: string | null;
    }
  | { kind: "DENY"; reasonCode: string }
  | { kind: "INDETERMINATE"; reasonCode: string };

async function createDocumentDownloadUrl(
  actor: Principal,
  logicalDocumentId: string
) {
  // Accept only business identifiers, never full storage keys.
  const document = await documentRepository.findVisibleCandidate({
    tenantId: actor.activeTenantId,
    documentId: logicalDocumentId
  });
  if (!document || document.status !== "active") {
    throw notFoundOrForbidden();
  }

  const decision: PermissionDecision = await authorization.evaluate({
    subject: actor,
    action: "document:download",
    resource: document,
    context: trustedRequestContext(actor)
  });
  if (decision.kind !== "PERMIT") {
    throw mapDecisionToSafePublicError(decision);
  }

  await obligations.assertSatisfiedForCurrentRequest({
    actor,
    document,
    obligations: decision.obligations
  });

  // Prevent mappings altered to point at another tenant's object.
  await objectReferenceAuthority.assertVerified({
    tenantId: actor.activeTenantId,
    documentId: document.id,
    bucket: document.storageBucket,
    key: document.storageKey,
    versionId: document.storageVersionId,
    dataRevision: document.dataRevision
  });

  if (decision.permittedObjectVersion !== document.storageVersionId) {
    throw notFoundOrForbidden();
  }

  const now = trustedClock.epochMilliseconds();
  const linkExpiryMs = Math.min(
    now + 60_000,
    decision.expiresAtEpochMs
  );
  if (linkExpiryMs <= now) throw notFoundOrForbidden();

  // Signer role only holds GET permissions on authorized object groups.
  const signed = await objectSigner.createReadCapability({
    bucket: document.storageBucket,
    key: document.storageKey,
    versionId: document.storageVersionId,
    expiresAtEpochMs: linkExpiryMs,
    responseDisposition: "attachment"
  });

  // Must follow durability policy for capability-issuance events.
  await audit.recordSignedLinkIssued({
    actorId: actor.id,
    tenantId: actor.activeTenantId,
    documentId: document.id,
    policyVersion: decision.policyVersion,
    expiresAtEpochMs: linkExpiryMs
    // Never log signed.url into audits.
  });

  return {
    url: signed.url,
    expiresAtEpochMs: linkExpiryMs
  };
}
~~~

### What This Example Protects

- Clients cannot arbitrarily select bucket/key/version.
- Resources resolve within verified tenants and business states.
- The app checks **`document:download`** rather than conflating it with `document:view`.
- PERMIT binds version and obligations for the current request.
- URLs are time-bounded to the exact object/version.
- **Temporary capability issuance** is audited without recording the bearer URL.

### What Still Needs Dedicated Design

1. **Race between authorization and URL issuance:** ACLs, resource mappings, or classifications may change before the signed URL is issued. High-risk designs may require version CAS or fresh rechecks; comparing in-memory version strings alone is insufficient.
2. **Signed URLs after revocation:** Issued URLs may remain usable until expiry. Never promise immediate revocation if the architecture does not support it.
3. **Credential validity:** URL lifetime cannot exceed the signing credentials' lifetime per cloud semantics; check signer roles and relevant policies.
4. **Audit durability:** If audit logging is a mandatory obligation, ensure writes succeed before returning the URL or use an equivalent durable outbox. If auditing fails after the signer created a URL not yet returned, ensure the URL does not leak via logs.
5. **In-file data scope:** Signed GET does not filter rows/columns; if D1-only is needed, sign the filtered artifact.
6. **Error privacy:** Never reveal to callers that another tenant's object exists via distinct messages, metadata, or observable timing if policy hides existence.
7. **Object consistency:** Object generation/version must align with metadata and policy; never sign an old version containing restricted data.
8. **Signer trust:** The API should lack cloud admin rights like modifying bucket policies; the signer SDK should use only an appropriately scoped identity.

## 19. Sample Upload Service: From Pending Record to Readable Object

State-driven design pattern:

~~~mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> PENDING_UPLOAD: Check document:upload, reserve key
    PENDING_UPLOAD --> UPLOADED: Exact object received
    UPLOADED --> VERIFYING: Server checks object + metadata
    VERIFYING --> QUARANTINED: Not yet safe / needs review
    VERIFYING --> REJECTED: Invalid / unsafe
    VERIFYING --> PUBLISHED: Valid, metadata commit + ACL check
    QUARANTINED --> PUBLISHED: Trusted scan and authorization pass
    QUARANTINED --> REJECTED: Scan fails
    PENDING_UPLOAD --> EXPIRED: Unfinished upload TTL
    REJECTED --> [*]
    EXPIRED --> [*]
~~~

### Pending Upload Fields

~~~json
{
  "uploadId": "up-42",
  "initiatingActorId": "alice",
  "tenantId": "tenant-a",
  "documentId": "R17-attachment-3",
  "targetAction": "document:upload",
  "storageBucket": "example-private-documents",
  "storageKey": "pending/tenant-a/up-42/data",
  "expectedContentLengthMax": 10485760,
  "expectedSha256": "illustrative-digest",
  "expiresAt": "2026-11-28T10:15:00Z",
  "status": "PENDING_UPLOAD"
}
~~~

**Consistency checks required before publishing:**

- Upload completion is called with an authorized **actor/tenant/uploadId**, never relying solely on a guessable `uploadId`.
- The actual object resides in the right bucket/key with contracted size and checksum. Do not rely solely on `ETag` as MD5 across multipart/encryption modes.
- Security-critical metadata (tenant, classification, scan status) is written by trusted services.
- If session ACLs/policies change mid-upload, **complete/publish** permissions must be re-evaluated.
- Metadata publishing and object storage changes may not share a transaction; use **state machines, idempotency, and reconciliation**.
- Pending artifacts must never receive broad signed GETs or public CDN delivery prior to verification.

### Critical Operations Excluded from Client Capabilities

Upload clients never need permissions to alter bucket policies, disable Block Public Access, delete logs, list all objects, or swap another tenant's KMS key. Direct upload capabilities must grant **a single write method for a specific key/prefix/rule**.

## 20. Exports and Background Workers: Scoping to the Requester

An object storage authorization system often involves two concurrent actors:

- **Initiating actor:** the user requesting the export who holds business permissions in the tenant.
- **Workload actor:** the worker holding cloud Put/Get permissions to generate files.

If the worker uses full DB read and object write permissions while forgetting the `effectiveScope` returned by the PDP, a legitimate export for D1 can contain D1+D2. Cloud file-writing permissions never determine **what data belongs inside the file**.

### What a Job Envelope Should Contain

~~~json
{
  "operationId": "export-41",
  "initiatingActorId": "carol",
  "tenantId": "tenant-a",
  "action": "report:export",
  "resourceId": "R17",
  "authorizedScopeRef": "scope-D1-v12",
  "policyRevision": "report-policy-v12",
  "grantOrApprovalRef": "approval-18",
  "requestedAt": "2026-11-28T10:00:00Z",
  "jobVersion": 1
}
~~~

**Never trust job fields merely because they sit in an internal queue.** Producers must be authenticated, message integrity/provenance must be protected, and workers independently verify target, tenant, actor, policy/revocation semantics, and authorized scope.

### Secure Flow

1. API checks `report:export`, tenant, ACL, ABAC classification, scope D1, and step-up/approval.
2. Create an export job with `operationId` and authorized scope recorded from a trusted source.
3. Worker verifies workload identity, job provenance, and initiating actor's permissions at execution time if policy requires.
4. Query the database for **only D1 and permitted fields**, never fetching D2 hoping to hide it later.
5. Write file to a private export prefix with a dedicated/unguessable object ID, carrying retention/expiry and metadata.
6. Only the right user or scoped delegate receives a download capability; download actions are checked separately.
7. Audit job `CREATED`, `STARTED`, `COMPLETED/FAILED`, and `DOWNLOAD_GRANTED/ACCESSED` per supported tooling.

### User Permission Revoked After Job Creation

Establish explicit policy: do we reauthorize when the worker executes and when downloading the file, or may a job authorized at creation proceed under defined semantics? For sensitive data, fresh checks generally warrant consideration. **Never let broad service accounts override expired grants by default.**

## 21. Threat Modeling: Privilege-Bypass Paths on Object Storage

Threat models should treat object storage as the **asset store**, and applications/Cloud IAM as decision points that can fail. Do not ask only "is the bucket public?"; ask **who can cause bytes to be read, written, deleted, published, or exfiltrated**.

### Conceptual Attack Tree

~~~text
Goal: Read another tenant's object/report
  OR
  - Download object via API accepting raw storage key without ACL check
  - Obtain signed URL unbound to exact document ID and tenant
  - Use leaked still-valid signed URL
  - Access misconfigured CDN/public endpoint
  - Call list/search returning out-of-tenant keys or metadata
  - Abuse service account/worker holding broad GetObject
  - Access old object version bypassing history permissions
  - Downgrade classification metadata/tags without authorization
~~~

### Sample Risk Register

| ID | Entry Point / Asset | Threat | Impact | Controls and Evidence |
| --- | --- | --- | --- | --- |
| OST-01 | GET file API | **BOLA/IDOR** via direct key input | Cross-user/cross-tenant leak | Logical ID → trusted metadata, ACL; negative API tests |
| OST-02 | IAM service role | `GetObject` across all buckets | Blast radius if service compromised | Least privilege, separate identities, cloud effective-access tests |
| OST-03 | Bucket/container | Public ACL/policy due to drift | Anonymous download | Public access prevention, IaC scanning, anonymous probes |
| OST-04 | Signed GET | Long TTL/leaked capability | Post-revoke downloads or unintended sharing | Short TTL, broker for high-risk, access logging |
| OST-05 | Signed PUT | Overwriting another user's key | Integrity/ownership loss | Server-generated pending keys, version/conditional writes |
| OST-06 | Upload completion | Accepting another tenant's `uploadId` | Object reassignment | Owner/tenant binding, state machine, integration tests |
| OST-07 | Object tags | Client sets `classification=public` | ABAC bypass | Trusted attribute writer, tag mutation permissions |
| OST-08 | Export worker | Workload reads D1+D2 instead of D1 | Data scope leak | Reauthorize, query filters, artifact content tests |
| OST-09 | KMS | Overly broad key grants / lost key access | Leak if data access exists; outage | Key scoping, key policy, access audits/drills |
| OST-10 | Object versions | Old versions remain downloadable | Exposes replaced data | Explicit history policy, version tests |
| OST-11 | Delete/retention | `DeleteObjectVersion` or retention override | Data loss/tampering | SoD, retention/holds, immutable evidence, negative tests |
| OST-12 | CDN cache | Cache key omits tenant/actor/scope | Cross-user response sharing | Private CDN policy, scope-aware keys, cache isolation tests |
| OST-13 | Storage logs | Signed URLs/secrets logged | Credential reuse | Redaction, scoped audits, access controls |
| OST-14 | Direct cloud upload | Unscanned data becomes public | Malware/active content exposure | Quarantine, verify, atomically promote per policy |
| OST-15 | Policy change | IAM/bucket policy widens permissions | Privilege escalation/public exposure | Immutable revisions, reviews, policy analysis, controlled deployment |
| OST-16 | Revocation/cache | ACL changes while cached Permit persists | Stale reads/exports | Versioning/invalidation, SLA/race regressions |

**Risk evaluation:** depends on impact, exposure, affected tenants, exploitability, detection time, inability to recall downloaded bytes, and existing controls. A leaked signed URL may already have enabled downloads that cannot be "undone" simply by updating an ACL.

### Invariants That Must Never Break

**Tenant isolation:** A tenant B principal cannot receive bytes, listings, counts, or private metadata of A without an authorized scoped platform grant.

**Object authorization:** Sharing the Reader role does not mean holding ACLs on the same documents.

**Action separation:** Read does not implicitly permit upload, overwrite, delete, share, export, version restore, or policy edits.

**Default deny/fail closed:** Policy/ACL/KMS authority failures never widen access; timeouts never reuse stale signed URLs.

**Scope and obligations:** A report PERMIT for D1 only must never produce a CSV containing D2; mandatory step-up and auditing must execute.

**Revocation:** Revoked permissions take effect within defined SLAs; signed capabilities have transparent expiry/revocation semantics.

## 22. Auditing, Tracing, and Detecting Anomalous Object Access

A Cloud IAM decision saying "`GetObject` allowed" does not state **which business user** requested the file. Conversely, an app log saying "Alice was allowed" does not prove storage actually served bytes or created a file. Investigations require **correlating multiple evidence streams**.

### Events to Correlate

~~~text
DOCUMENT_DOWNLOAD_AUTHORIZED
  -> SIGNED_URL_ISSUED
  -> OBJECT_READ_ATTEMPTED / STORAGE_ACCESS_LOG
  -> DOWNLOAD_OUTCOME (if appropriate broker/telemetry exists)

REPORT_EXPORT_AUTHORIZED
  -> EXPORT_JOB_CREATED
  -> EXPORT_JOB_EXECUTED
  -> EXPORT_ARTIFACT_CREATED
  -> EXPORT_DOWNLOAD_AUTHORIZED
  -> OBJECT_READ

DOCUMENT_DELETION_AUTHORIZED
  -> DELETE_OPERATION_SUBMITTED
  -> OBJECT_VERSION/MARKER OUTCOME
  -> METADATA_STATE_RECONCILED
~~~

### Illustrative Application Event

~~~json
{
  "eventType": "OBJECT_DOWNLOAD_LINK_ISSUED",
  "eventId": "evt-obj-900",
  "requestId": "req-17",
  "businessActorId": "alice",
  "workloadIdentity": "report-download-api",
  "tenantId": "tenant-a",
  "action": "document:download",
  "documentId": "R17",
  "objectVersionRef": "version-ref-41",
  "policyVersion": "authz-v12",
  "decision": "PERMIT",
  "capabilityRef": "link-31",
  "capabilityExpiry": "2026-11-28T11:01:00Z",
  "outcome": "LINK_ISSUED"
}
~~~

**Never log raw signed URLs**, raw cloud credentials, session tokens, or report contents. `capabilityRef` should be a correlatable ID/hashed reference per schema without carrying enough data to replay the URL.

### Data-Plane and Control-Plane Logging

Events to monitor:

- Object Get/Put/Delete, including version-specific operations per product.
- Changes to bucket policies/ACLs/public access settings.
- Service role creation/assumption, permission edits, cross-account grants.
- KMS decrypt/key usage for sensitive data where applicable.
- Signed URL issuance in the app and available direct access telemetry.
- Changes to object tags, retention, replication/lifecycle, and storage configurations.
- Denies, policy failures, impossible tenant/resource mappings, unusual download volumes.

**Never assume providers enable complete data-access logs by default.** Audit mechanisms may require granular per-bucket/project/account setup and introduce latency and cost. Verify events actually appear for sample actions, and know which fields logs cannot supply (such as the business actor behind a signed URL).

### Anomalies Worth Monitoring

| Signal | Potentially Related To |
| --- | --- |
| Bucket turns public or public ACL added | Policy drift or compromise |
| Download spike after mass signed URL issuance | Exfiltration/automation |
| Object reads outside tenant metadata mappings | Bypass or namespace bug |
| Cloud role unusually lists entire bucket | Over-privilege or credential misuse |
| Rare KMS key usage outside normal workloads | Role/key abuse |
| Upload completes without scan/metadata record | Publish bypass |
| Export file exceeds approved scope | Broken worker filter |
| Unusually high downloads of old versions | History permission bypass |
| Object deletion follows app DENY | PEP bypass or direct IAM access |
| Many signed URLs used right near TTL expiry | Leakage or poor expiry design |

Never infer an attack from one signal alone; investigate within authorized bounds by cross-checking API decisions, storage logs, policy versions, and object metadata.

## 23. Policy Lifecycle, IaC, and Change Control

Bucket policies and role policies are **authorization-critical code**; never alter them via unreviewed ad-hoc console edits. Reference workflow:

~~~mermaid
flowchart TD
    A[Propose IAM/bucket policy revision] --> B[Static syntax + resource validation]
    B --> C[Effective permission / public exposure analysis]
    C --> D[Negative tests + least privilege review]
    D --> E[Authorized independent approval]
    E --> F[Publish immutable policy artifact]
    F --> G[Controlled rollout + drift detection]
    G --> H[Monitor access/audit + version state]
    H --> I{Regression or unexpected exposure?}
    I -- Yes --> J[Contain + safe rollback after review]
    I -- No --> K[Continue + periodic review]
~~~

### Changes to Treat as High Risk

- Adding `Principal="*"` or anonymous/public access.
- Adding bucket-wide wildcards (`GetObject`/`PutObject`/`Delete`) to shared roles.
- Granting `PutBucketPolicy`, `PutBucketAcl`, or changing public access controls or logging/retention.
- Opening cross-account trust or granting signed URL signing to external services.
- Changing object key organization from per-tenant prefixes to shared prefixes.
- Changing KMS/key use conditions, network/VPC endpoints, or data residency.
- Disabling versioning/retention, allowing version deletions, or bypassing retention.
- Letting a workload grant permissions to itself (privilege escalation).

### Artifact-Bound Approvals

Reviews must bind to **policy digest/version**, account/project/environment, bucket, role, and scope. If contents, target account, or public access settings change after review, re-evaluate—never deploy "a different JSON from the approved one."

**Compute effective permissions**, rather than grepping for Allow strings. A new Allow may be blocked by a Deny guardrail in account A yet become overly broad in account B with different guardrails. Conversely, a faulty Deny can break legitimate services or needed signed URLs, causing outages. Test live by environment and design.

### Deployment/Rollback

- Store immutable artifacts, policy versions, and changesets.
- Use restricted CI/CD identities; never let app workloads modify their own policies.
- Run policy simulations/tests with representative principals/resources, especially negative cases.
- Deploy safely; monitor events and effective access state post-rollout.
- Maintain a **verified rollback target**, never auto-reverting to an older public/over-privileged policy.
- After emergency changes, reconcile drift and run regression tests.

## 24. Control-Plane and Data-Plane Permissions Must Stay Separate

**Data plane** covers business object operations like Get/Put/Delete. **Control plane** covers creating buckets, editing IAM/bucket policies, configuring public access, lifecycle, encryption, replication, and logging.

A file-upload service typically **does not need bucket-policy editing rights**. If a runtime service holds both `PutObject` and `PutBucketPolicy`, an RCE vulnerability in that service can let an attacker grant themselves broader permissions and exfiltrate data.

### Least-Privilege Role Architecture

| Role/Workload | Goal | Permissions to Avoid |
| --- | --- | --- |
| Document download API | Get exact object namespace | Put/Delete/policy administration |
| Upload issuer | Issue scoped upload capabilities | List/Get all objects, disable Block Public Access |
| Upload validator | Read pending, scan, publish per policy | Reading objects of out-of-assignment tenants |
| Export worker | Create export objects in tenant/job scope | Public ACLs, arbitrary cross-tenant copy |
| Retention worker | Delete/expire exact namespace per lifecycle | Overriding retention holds outside policy |
| Policy deployer | Update approved policy artifacts | Reading customer object data unless needed |
| Security auditor | View logs/configs per authority | Writing/deleting evidence or altering data |
| Emergency operator | Defined containment/rollback | Downloading unrelated bulk data |

**An actor may hold multiple roles under special mechanisms**, yet separating identities and permissions by duty reduces blast radius and eases monitoring and revocation.

### Cross-Tenant Shared Storage: Infrastructure vs. Data Access Permissions

If a report API must serve every tenant, the infrastructure role may need access across multiple namespaces. When so:

1. Never forward raw full object keys from users to the SDK.
2. Every object operation uses a **trusted `objectRef`** verified for tenant/ACL.
3. Every endpoint/service/worker enforces its own PEP, never skipping for "internal calls."
4. Consider per-tenant temporary tokens/roles/sessions to cap blast radius where feasible.
5. Audit links between **user actor, tenant, and workload identity**.
6. Test that if the service is tricked into requesting another tenant's key, Cloud IAM or an object broker minimizes impact.

Separating buckets or IAM roles does not replace application-level BOLA tests; they are complementary defense layers.

## 25. Object Storage Policy Testing Matrix

An effective suite tests **application enforcement, cloud effective permissions, storage object outcomes, and async paths**. Never stop at checking that IAM JSON parses cleanly or that the bucket UI shows a "private" lock icon.

### Baseline Test Dataset

~~~text
Tenant A:
  Alice: document:read R17, scope D1; no export D2
  Bob: same Viewer role as Alice, no ACL on R17
  Carol: FinanceExporter R17, scope D1, requires step-up
  R17: original.pdf, export.csv, versions v1/v2
  R19: pending upload, unscanned
Tenant B:
  Dave: TenantAdmin B, no permission on R17
  R18: B's private document
Storage:
  private bucket with prefixes tenants/tenant-a, tenants/tenant-b
  export bucket/prefix, pending upload namespace
Cloud identities:
  download-api, upload-service, export-worker, policy-deployer
~~~

### Testing Matrix

| ID | Scenario | Expected Result |
| --- | --- | --- |
| OS-001 | Anonymous GET on private object without signed URL | Cannot read bytes |
| OS-002 | Anonymous LIST on private bucket | Cannot list |
| OS-003 | Alice downloads R17 with valid ACL | PERMIT exact object/version, obligations enforced |
| OS-004 | Bob with same role as Alice downloads R17 | Receives no bytes/metadata |
| OS-005 | Tenant B's Dave requests A's document ID | Cannot see A's object |
| OS-006 | Caller swaps raw storage key in query/body | Server ignores key as authority |
| OS-007 | Prefix `tenant-a` tested against key `tenant-ab` | Not treated as same namespace |
| OS-008 | Download API attempts `PutObject`/`DeleteObject` | Cloud role denied |
| OS-009 | Upload role attempts bucket-wide `GetObject` | Denied unless explicitly granted |
| OS-010 | App role attempts `PutBucketPolicy`/public ACL change | Denied |
| OS-011 | Tenant A role attempts `GetObject` on prefix B | Denied at cloud layer when roles are tenant-split |
| OS-012 | `ListBucket` requests out-of-scope prefix | Does not list out-of-scope objects |
| OS-013 | Public policy/anonymous ACL appears | IaC/security gate blocks or alerts |
| OS-014 | Signed GET issued for R17 used with another method/target | Unusable on other objects or methods |
| OS-015 | Expired signed URL | Cloud store/broker denies per semantics |
| OS-016 | Signed URL just issued, app ACL revoked | Behavior matches expiry/revocation contract without architecturally false immediate claims |
| OS-017 | Download requires D1-only, source object holds D2 | Does not sign source file; only filtered artifact |
| OS-018 | Upload client picks tenant B key | No capability issued, nothing published |
| OS-019 | Upload token used for different object key | Cannot write other object |
| OS-020 | Client sends fake contentType or malware | Unscanned object never published |
| OS-021 | Upload completed with someone else's `uploadId` | Denied; metadata owner unchanged |
| OS-022 | Repeated PUT/overwrite after object version changed | Conditional/version guard blocks if required by policy |
| OS-023 | Cross-tenant multipart upload completed illegally | Cannot complete/publish |
| OS-024 | Client downgrades classification/tag to public | Trusted source still blocks or records true classification |
| OS-025 | Historical version GET differs from current permissions | History policy accurately enforced |
| OS-026 | `DeleteObject` while retention/legal hold active | Retention preserved per provider semantics |
| OS-027 | App user has `document:delete` but not `delete-version` | Cannot delete out-of-scope versions |
| OS-028 | KMS decrypt not granted | Cannot read object plaintext |
| OS-029 | API role has KMS access without `GetObject` | Cannot read object via key alone |
| OS-030 | Signed URL appears in app/logs | Not recorded/shown in disallowed telemetry |
| OS-031 | CDN cache between tenants A/B | Never serves A's response to B |
| OS-032 | Search/list/count contains out-of-ACL data | Does not leak object names/counts/facets |
| OS-033 | Export worker job scoped to D1 | Output contains no D2 or forbidden fields |
| OS-034 | Worker receives job with expired grant/approval | Behaves per execution-time reauthorization policy |
| OS-035 | Worker receives job with tampered tenant/resource | Does not exceed trusted target envelope |
| OS-036 | Storage/ACL metadata provider times out | Fails closed; issues no capability |
| OS-037 | KMS/Cloud SDK errors while API returns 200 | Never falsely reports download/upload success |
| OS-038 | Delete/copy operation network retry | Proper idempotency/version semantics, no unintended delete/write |
| OS-039 | IaC makes bucket policy public | Review/security gate rejects |
| OS-040 | Cloud data access logs disabled | Monitoring detects missing evidence |
| OS-041 | Backup/replica and app revocation | Restore/download paths do not bypass current ACLs |
| OS-042 | Admin shares export link with another user | `document:share`/`export:download` and tenant enforced |
| OS-043 | Upload role assumed by untrusted principal | IAM trust relationship blocks |
| OS-044 | Two tenants share identical logical document ID | Mappings/caches never collide |
| OS-045 | Signed URL points to restricted version | Capability denied per version policy |

**Expectations go beyond HTTP status:** A DENY test must assert **no unauthorized bytes, object writes, deletes, upload publishes, export jobs, or grants** occurred. A PERMIT test must confirm the exact file/version, content scope, bytes, and audit obligations.

### Testing Layers

| Layer | What Is Tested? | Limitation |
| --- | --- | --- |
| Static policy/IaC | JSON/DSL syntax, wildcards, public policies, resource scopes | Does not prove app PEP isn't bypassed |
| IAM effective permission test | Real cloud identities cannot Get/Put/Delete out of scope | Depends on account/role/tenant setup |
| App policy unit test | RBAC/ABAC/ACL decisions on fixtures | Does not prove repository and signer obey decisions |
| API integration | Signed URL issuance/upload completion, metadata state | Needs storage backend behavior verification |
| Storage integration | Get/Put/List/version/public access with test identities | May incur cost; isolate and clean up |
| Async worker integration | Export scoping, job replay/revocation | Needs deterministic queue/clock/version fixtures |
| Security regression/chaos | Provider outages, cross-tenant attempts, drift, concurrent overwrites | Never run uncontrolled on production data |

## 26. TypeScript Example: Testing Object Access Paths in the API

The snippets below use **Jest/Vitest-style pseudocode** with hypothetical test fixtures; they are not standalone runnable tests. Fixtures must create real objects or sufficiently faithful object-store models with distinct contents to verify true authorization boundaries.

### 26.1. Same Role, Different ACLs

~~~typescript
describe("private document storage authorization", () => {
  beforeEach(async () => {
    await fixture.resetIsolatedEnvironment();
    await fixture.createTenant("tenant-a");
    await fixture.createTenant("tenant-b");
    await fixture.user("alice", "tenant-a", ["Viewer"]);
    await fixture.user("bob", "tenant-a", ["Viewer"]);
    await fixture.user("dave", "tenant-b", ["TenantAdmin"]);

    await fixture.privateDocument({
      documentId: "R17",
      tenantId: "tenant-a",
      objectKey: "tenants/tenant-a/reports/R17/original.pdf",
      bodyMarker: "TENANT_A_R17_SECRET"
    });
    await fixture.privateDocument({
      documentId: "R18",
      tenantId: "tenant-b",
      objectKey: "tenants/tenant-b/reports/R18/original.pdf",
      bodyMarker: "TENANT_B_R18_SECRET"
    });
    await fixture.grantDocumentAcl("alice", "R17", "document:download");
  });

  it("issues a download capability for Alice's authorized object", async () => {
    const response = await api.as("alice").post(
      "/documents/R17/download-link"
    );
    expect(response.status).toBe(200);

    const fetched = await fixture.fetchSignedUrl(response.body.url);
    expect(fetched.status).toBe(200);
    expect(fetched.body).toContain("TENANT_A_R17_SECRET");
    expect(fetched.body).not.toContain("TENANT_B_R18_SECRET");
  });

  it("does not issue a link to Bob without object ACL", async () => {
    const response = await api.as("bob").post(
      "/documents/R17/download-link"
    );
    expect([403, 404]).toContain(response.status);
    expect(response.body.url).toBeUndefined();
  });

  it("does not cross tenants even for a TenantAdmin", async () => {
    const response = await api.as("dave").post(
      "/documents/R17/download-link"
    );
    expect([403, 404]).toContain(response.status);
    expect(response.body.url).toBeUndefined();
    expect(JSON.stringify(response.body))
      .not.toContain("TENANT_A_R17_SECRET");
  });
});
~~~

Key point: Alice downloads R17 accurately, Bob with the same role is blocked for lacking an ACL, and Dave in another tenant receives no URL. **`fetchSignedUrl` tests** must use URLs strictly inside the test without logging/printing them to consoles/CI artifacts.

### 26.2. Blocking Arbitrary Object Keys and Metadata Tampering

~~~typescript
it("does not treat a caller-supplied storage key as authorization", async () => {
  const before = await fixture.documentObjectReference("R17");

  const response = await api.as("alice").post(
    "/documents/R17/download-link",
    {
      objectKey: "tenants/tenant-b/reports/R18/original.pdf",
      bucket: "example-private-documents"
    }
  );

  // Contract may return 400 on extra fields, or ignore
  // them and sign the right object from trusted metadata.
  if (response.status === 200) {
    const fetched = await fixture.fetchSignedUrl(response.body.url);
    expect(fetched.body).toContain("TENANT_A_R17_SECRET");
    expect(fetched.body).not.toContain("TENANT_B_R18_SECRET");
  } else {
    expect([400, 403, 422]).toContain(response.status);
  }

  expect(await fixture.documentObjectReference("R17")).toEqual(before);
});
~~~

**Not every API needs to return 400** on unknown fields; the core invariant is that the server **never uses a client-supplied key as the authorization target**.

### 26.3. Never Publish Unverified Uploads

~~~typescript
it("keeps a pending upload inaccessible until validation passes", async () => {
  await fixture.user("uploader", "tenant-a", ["DocumentEditor"]);
  await fixture.grantDocumentCreate("uploader", "tenant-a");

  const initiated = await api.as("uploader").post(
    "/documents/uploads",
    { filename: "report.pdf", sizeBytes: 5120 }
  );
  expect(initiated.status).toBe(201);

  await fixture.uploadUsingCapability(
    initiated.body.uploadCapability,
    fixture.payloadWithDisallowedContent()
  );
  const completed = await api.as("uploader").post(
    "/documents/uploads/complete",
    { uploadId: initiated.body.uploadId }
  );
  expect([200, 202]).toContain(completed.status);

  await fixture.awaitUploadScanOutcome(initiated.body.uploadId);
  expect(await fixture.uploadStatus(initiated.body.uploadId))
    .toBe("REJECTED");
  expect(await fixture.publiclyReadableObjectForUpload(
    initiated.body.uploadId
  )).toBe(false);
});
~~~

Whether the product returns status immediately on completion or via an async pipeline, tests must assert the exact state-machine contract. **Never test real malware in production environments**; use safe test-scanner fixtures or mock validator outputs in appropriate integration tests.

### 26.4. Export Workers Must Preserve Scope

~~~typescript
it("exports only authorized departments into the stored object", async () => {
  await fixture.user("carol", "tenant-a", ["FinanceExporter"]);
  await fixture.grantReportAcl("carol", "R17", "report:export");
  await fixture.allowedDepartments("carol", ["D1"]);
  await fixture.completeStepUpForOperation("carol", "report:export", "R17");
  await fixture.reportRows("R17", [
    { department: "D1", marker: "ALLOW_D1" },
    { department: "D2", marker: "DENY_D2" }
  ]);

  const created = await api.as("carol").post("/reports/R17/exports");
  expect(created.status).toBe(202);
  await fixture.runExportWorker(created.body.operationId);

  const objectBytes = await fixture.readStoredExport(
    created.body.operationId
  );
  expect(objectBytes).toContain("ALLOW_D1");
  expect(objectBytes).not.toContain("DENY_D2");
});
~~~

**Note:** Step-up typically binds operation/resource/nonce and consumption state. Fixtures must build valid proofs for the exact operation per design; the code above expresses the invariant rather than a complete challenge implementation.

### 26.5. Cloud Role Truly Lacks `DeleteObject`

~~~typescript
it("does not grant delete permissions to the download workload", async () => {
  const identity = await fixture.assumeTestDownloadWorkloadRole();
  const result = await fixture.cloudStorageAs(identity).tryDeleteObject({
    bucket: "example-private-documents",
    key: "tenants/tenant-a/reports/R17/original.pdf"
  });
  expect(result.authorized).toBe(false);
  expect(await fixture.objectStillExists("R17")).toBe(true);
});
~~~

**Do not merely mock the SDK to return `AccessDenied`.** A test layer running with deployed test identities/policies must verify real effective permissions. Avoid running delete tests against production objects and design fixtures so that if a buggy policy allows deletion, blast radius stays isolated.

### 26.6. Revoked Yet Signed URL Persists: Test Per True Contract

~~~typescript
it("documents the download capability revocation window", async () => {
  const response = await api.as("alice").post(
    "/documents/R17/download-link"
  );
  expect(response.status).toBe(200);

  await fixture.revokeDocumentAcl("alice", "R17");
  const newLinkRequest = await api.as("alice").post(
    "/documents/R17/download-link"
  );
  expect([403, 404]).toContain(newLinkRequest.status);

  // Old URL may still be valid per cloud signing semantics.
  // Verify the product's expiry/revocation contract rather
  // than assuming revoking ACL immediately kills the URL.
  await fixture.assertCapabilityBehavesWithinApprovedWindow({
    url: response.body.url,
    issuedAt: response.body.issuedAt,
    expiresAt: response.body.expiresAt
  });
});
~~~

For **immediate revocation** requirements, a product cannot rely solely on ordinary bearer presigned URLs and claim compliance; it needs download-time state verification or an equivalent control.

## 27. Property-Based Testing and Mutation Testing

Decision-table tests can miss rare combinations. **Property-based testing** generates varied subjects, tenants, ACLs, actions, resource keys, and versions; **mutation testing** verifies whether the test suite catches intentionally injected security bugs in a test environment.

### Security Properties

- Tenant A users may only read tenant B objects when an **explicit scoped cross-tenant authorization** exists; when generators create only tenant-local users, zero cross-tenant PERMITs may occur.
- Same role with differing ACLs never allows reusing download capabilities.
- Mutating client-supplied keys/tenants/owners never alters the authorized trusted target.
- Switching action from `document:read` to `document:delete` never retains PERMIT automatically.
- Where policies require classification, UNKNOWN never becomes "public."
- Expired signed URLs are never accepted per verifier/provider contract.
- Workers never produce objects containing rows/fields outside effective scope.
- When a cloud role grants only `GetObject`, `Put`/`Delete`/`PolicyChange` operations remain denied.
- Reordering list/search pages never surfaces unauthorized objects across pagination.
- Operations scoped by tenant and `documentID` namespaces never collide when keys share suffixes.

### Mutation Candidates

~~~text
1. Remove tenant predicate from trusted document query.
2. Pass request.query.key directly into signer.
3. Remove object ACL check from download endpoint.
4. Increase signed URL TTL beyond approved SLA.
5. Set upload status=PUBLISHED before scanning.
6. Omit department filter during export.
7. Grant DeleteObject to download role.
8. Key role/action/resource cache without tenant.
9. Allow completing uploads using another actor's uploadId.
10. Grant public-read in test bucket policy.
~~~

If the test suite remains green when a clear leak-inducing mutation is introduced, add negative tests at the **exact enforcement point** rather than merely asserting the PDP was called. Run mutations only in controlled environments without corrupting production policies.

## 28. Practice Scenario: Multi-Tenant SaaS Document Store and Exports

A product uses private object storage, a metadata database, and several workloads:

| Component | Permissions and Scope |
| --- | --- |
| Alice | Tenant A Analyst; reads report R17, department D1 only |
| Bob | Tenant A Analyst; no ACL on R17 |
| Carol | Tenant A FinanceExporter; exports R17, D1, requires step-up |
| Dave | Tenant B TenantAdmin; no permission on A's R17 |
| R17 | Tenant A restricted report, original and versions v1/v2 |
| R18 | Tenant B report |
| Download API | Uses workload role with `GetObject` on shared private bucket |
| Upload API | Issues signed PUT URLs for pending objects |
| Export worker | Reads DB via service credentials and writes CSV to object storage |
| CDN | Serves selected assets, with caching |
| Object policy | Per-tenant prefixes and private access settings |

The system experiences simultaneous changes:

1. Download API refactor reads **`storageKey`** from query parameters assuming the bucket is already private.
2. A PR adds **`s3:DeleteObject`** to the download API role "for easy file cleanup."
3. Export signed GET URLs receive a very long TTL because users often download late.
4. Export worker forgets to filter out D2 when writing CSVs.
5. Upload service accepts **`scanStatus=passed`** from browser-sent metadata.
6. CDN cache keys omit tenant because origin object URLs share the same filename.

### Questions

1. Why is a private bucket insufficient to stop Alice from downloading tenant B's R18 key via the download API?
2. Bob shares Alice's role. Which conditions force the backend to deny issuing a URL to Bob?
3. Why should `DeleteObject` not be added to the download role just for cleanup?
4. If a role receives `ListBucket` on prefix A, does that automatically allow `GetObject` on all keys in A?
5. A signed URL for R17 was issued while Alice held permissions. After her ACL is revoked, does the old URL automatically deactivate?
6. A D1 export was generated from D1+D2 data. Which policy was violated?
7. Why must upload clients never decide `scanStatus` or `classification`?
8. How do you prevent signing an upload capability for a full tenant B key?
9. A PUT upload finished, then the pending record's owner changed before completion. What must be verified?
10. CDN shares one cache key for `report.pdf` of tenants A/B. Why is this dangerous?
11. What happens to someone holding `GetObject` on a KMS-encrypted object without `Decrypt` permissions?
12. A document was updated to remove sensitive info, yet a signed URL points to an old version. Which permissions must be evaluated?
13. If an S3 bucket policy for a workload blocks HTTP, does it automatically prevent BOLA through the API?
14. If the metadata record is deleted while object versions remain stored, can you claim permanent deletion?
15. List at least five negative tests to catch the bugs described above.
16. If a PR changes an IAM policy to `public-read`, which control gates must block it before deployment?

### Answers and Explanations

**1.** The API service uses a cloud role holding technical permissions; if the app trusts Alice's supplied key, the cloud still returns R18. Resolve logical document IDs within tenant and object ACLs in the backend—never treat storage keys as authorities.

**2.** User must have business permission for the action, object ACL/ownership, tenant, classification/context, and obligations. Sharing the Analyst role does not prove Bob may view R17.

**3.** Expands blast radius and violates least privilege; deletion tasks must use a separate audited role/service per policy rather than attaching to the download API.

**4.** **No.** `ListBucket` on a bucket/prefix and `GetObject` on object ARNs are distinct permissions; inspect effective policies.

**5.** **Not by default.** Bearer signed URLs may remain usable until expiry/key/policy conditions change; define a revocation window or a download broker performing fresh authorization.

**6.** Violates **row-level effective scope/PEP enforcement**, despite the worker holding valid `PutObject`. Filter to D1 before generating the file.

**7.** Security-critical attributes must originate from trusted sources. If browsers set `scanStatus=passed`, users can publish unvalidated files.

**8.** Server generates the pending key after authorizing `document:upload` for tenant/actor; capabilities sign exact method/key/expiry; IAM roles and the complete API accept only the granted namespace.

**9.** Check actor, tenant, `uploadId`, object version/ETag or conditional state, expected metadata, and current publish permissions; never trust owner or target changes from clients.

**10.** CDN may serve A's cached bytes to B even though the API initially authorized requests. Enforce cache policies respecting content privacy/tenant/scope plus negative tests.

**11.** On KMS configs requiring decrypt permission, object reads fail even with `GetObject` granted. KMS permissions and object authorization must both be verified.

**12.** **`read-history`/version-specific resource** permissions and the actual version's classification; never infer from the current version.

**13.** **No.** TLS guardrails block insecure transport, not user/tenant object ACL checks.

**14.** **No.** Account for object versions, delete markers, backups, replication, lifecycle, retention/holds, and signed capabilities per deletion procedures.

**15.** Examples: Bob downloads R17; Dave downloads R17; API receives key B; cloud download role attempts `DeleteObject`; export contains D2; upload skips scan; expired signed URL; cross-tenant CDN cache; old version; public IAM config.

**16.** Static lint/IaC review, public access prevention, effective permission analysis, digest-bound independent policy approval, anonymous-access tests, and controlled rollout with monitoring.

### Action-Oriented Extension Exercise

Pick a feature (document upload, export generation, document sharing, object deletion, policy rollback) and document:

~~~text
Business action:
Actor and tenant:
Resource logical ID:
Trusted metadata mapping:
Required app RBAC/ABAC/ACL:
Cloud workload identity and allowed operations:
Bucket/object namespace:
Encryption/KMS requirements:
Signed URL / capability TTL:
Revocation and version semantics:
Audit events:
Negative tests (same-role/no-ACL, cross-tenant, expired):
Failure mode (PDP unavailable, storage unavailable):
Cleanup / retention responsibilities:
~~~

If you cannot pinpoint **which exact object** will be read/written/deleted or **who owns permission accountability**, the design is not tight enough to issue broad capabilities.

## 29. Anti-Patterns to Avoid

### 29.1. "A Private Bucket Is Enough"

Buckets are private only against anonymous users, while the API holds bucket-wide `GetObject`. An API accepting arbitrary keys causes BOLA. **Enforce a business PEP on object IDs plus least-privilege roles.**

### 29.2. Treating Object Keys as Permissions

Knowing a key is treated as authorization to download. Keys can be guessed or leaked via logs/requests; even random keys merely add obscurity and **never replace authentication/authorization**.

### 29.3. Blocking `ListBucket` While Leaving `GetObject` Open

Users cannot list, yet anyone knowing a key downloads if `GetObject` applies. **Control each operation** with exact bucket/object ARNs and actions.

### 29.4. Prefixes Without Segment Boundaries

`tenants/tenant-a` matches `tenants/tenant-ab` under naive `startsWith`. **Canonical key schemas** and verified tenant metadata must align.

### 29.5. Attaching Admin Policies to Every SDK Client

The SDK works quickly, yet any bug allows modifying bucket policies, deleting objects, or crossing tenants. **Separate roles by workload, environment, and action.**

### 29.6. Making a Bucket Public for Easy Sharing

Sharing one document becomes anonymous access on the entire bucket. **Use business ACLs or scoped signed capabilities**, keeping public assets separate.

### 29.7. Treating Signed GET URLs as One-Time Permissions

URLs can be replayed until expiry or invalidation per provider semantics. **Never assume presigned URLs are single-use or instantly revocable.**

### 29.8. Logging Raw Signed URLs

URLs leak through logs/analytics/tickets, letting others download objects. **Log only `capabilityRef` and TTL, and protect telemetry.**

### 29.9. Sending Files Containing All Rows for Client-Side Filtering

API grants PERMIT for D1, yet signed GET points to a D1+D2 CSV. **Generate filtered artifacts or use a download broker enforcing real scope.**

### 29.10. Trusting Browser `Content-Type` or `scanStatus`

Clients claim PDF/`scanPassed` while bytes differ. **Quarantine, validate server-side, and scan via trusted scanners** before publishing.

### 29.11. Letting Any `uploadId` Complete Uploads

Users can hijack another tenant's object or reassign ownership. **Bind `uploadId` to actor/tenant/key/version and validate state.**

### 29.12. Assuming `ETag` Equals MD5 for All Objects

Multipart uploads and encryption/provider semantics mean `ETag` is not always a byte MD5. **Use proper checksums and verify per actual API.**

### 29.13. Letting Uploaders Set Classification Tags

Client-written tags turn ABAC decisions public. **Protect tag mutations and classification authorities.**

### 29.14. Forgetting Permissions on Old Versions

The latest object hides sensitive data while older versions remain downloadable. **Separate `read-history` policies and version-scoped authorization.**

### 29.15. Treating Encryption as Permission

A principal holding both object read and key decrypt can still read the wrong tenant if the app omits checks. **KMS, IAM, and app ACLs complement—never replace—each other.**

### 29.16. Blocking Network Paths and Assuming No Leaks

Permitted APIs/workers inside the network can still act as confused deputies. **Private endpoints only narrow network paths to storage, never replacing user-level PEPs.**

### 29.17. Giving Export Workers Full Privileges Without Reauthorization

Workers use workload privileges to bypass initiating-actor scope/approval. **Preserve job provenance, recheck per policy, and enforce row/field filtering.**

### 29.18. Leaving Storage Data-Access Logging Disabled

The app knows it issued a signed URL yet cannot observe how objects were downloaded. **Enable/configure cloud data-plane audits where needed and verify with sample events.**

### 29.19. Editing IAM Policies Directly in Console Without Review

No immutable artifact/digest, no visibility into who opened public access. **Enforce IaC + policy approvals + security gates + drift audits.**

### 29.20. Deleting Metadata and Assuming All Copies Vanished

Versions/replicas/backups may persist. **Implement deletion lifecycles with reconciliation and retention semantics**, without overstating completeness.

### 29.21. Failing Open on Policy or Storage Metadata Timeouts

ACL lookup failures cause the app to issue URLs or fall back to a public bucket. **UNKNOWN/INDETERMINATE ⇒ deny permission**, barring pre-approved independent emergency mechanisms for specific actions.

### 29.22. Checking Only HTTP 403

Endpoints may return 403 after writing/deleting objects, or workers may still emit files. **Verify bytes/metadata/object versions and actual side effects.**

## 30. Deployment and Incident Response Workflow

Object storage policies must be governed from resource creation through operations, since misconfigurations arise via automation, manual edits, identity assumptions, or new applications.

### Pre-Deployment

1. Diagram data flows: client → API → PDP/PEP → object broker/storage; separately map uploads, export workers, and CDNs.
2. Inventory buckets/containers, object prefixes, identities, roles, ACL modes, public access, KMS, and network paths.
3. Define logical resource → storage object/version mappings and sources of truth for tenant/classification.
4. Build principal–action–resource–context matrices, establishing default deny and tenant/object permissions.
5. Review IAM/bucket policies, KMS, retention, logging, anonymous exposure, and signed URL TTLs.
6. Write negative tests, policy tests, upload/download/export workflow tests, and failure/revocation tests.
7. Pass policy/IaC artifacts through review and publish gates per environment.

### During Rollout

1. Use test accounts or canary workloads/buckets without real data to verify effective access.
2. Confirm valid principals are allowed **only exact operations** and invalid principals are denied.
3. Verify application PEP, signed URL issuance, workers, and scoping of newly created objects.
4. Monitor public access findings, KMS/access-denied rates, authz DENYs, policy versions, and workload errors.
5. Maintain a **reviewed rollback plan** for IAM/bucket configs, never rolling back to a previously vulnerable policy.

### When Critical Object Exposure Is Discovered

1. **Contain:** Block public exposure or faulty signed URL issuers per incident process without destroying investigative capability.
2. **Preserve evidence:** Capture policy versions/digests, config history, access logs, app decisions, affected object refs, accounts/roles, and timestamps.
3. **Determine scope:** Affected tenants, objects, versions, likelihood of customer downloads, and active capability lifetimes.
4. **Fix root cause:** Public IAM/bucket policies, app object mappings, missing ACLs, worker scopes, or CDN caches.
5. **Revoke/rotate carefully:** Rotate/revoke credentials/capabilities per platform; assess impact on legitimate active URLs.
6. **Test:** Negative object access, cross-tenant, anonymous access, old versions, signed link expiry, and jobs/exports.
7. **Controlled rollout and monitoring:** Cross-check effective access and live events.
8. **Post-incident review:** Update threat models, test suites, owners, retention, and policy governance permissions.

Never paste credentials, raw signed URLs, or customer data into broad incident reports. If unauthorized parties already downloaded data, fixing permissions afterward **cannot undo past reads**; manage impact per security processes and applicable obligations.

## 31. Secure Object Storage Policy Design Checklist

- [ ] Separate Cloud IAM/bucket policies from business RBAC/ABAC/ACLs and test both layers.
- [ ] Clearly define subject, action, resource (bucket/key/version), and trusted context.
- [ ] Maintain logical document ID → `objectRef` mappings in trusted stores; never accept arbitrary client keys.
- [ ] Enforce tenant/object/owner/ACL scopes server-side across all downloads, uploads, shares, deletes, copies, and exports.
- [ ] Workload roles obey least privilege; download roles lack Put/Delete/PolicyChange unless required.
- [ ] Bucket List and object Get/Put/Delete have distinct permissions/resource scopes.
- [ ] Prevent public access via settings/IaC/guardrails; isolate public vs. private assets as needed.
- [ ] Prefix/key namespaces enforce clean segment boundaries, canonical IDs, and cross-tenant collision tests.
- [ ] Understand cloud object ownership/ACL modes; never equate them with business ACLs.
- [ ] Signed URLs/temporary capabilities bind exact method/object/version/expiry and issue only post-authorization.
- [ ] Never claim signed URLs are one-time or instantly revocable without supporting mechanisms.
- [ ] Never log raw signed URLs/secrets into logs, telemetry, error payloads, or tickets.
- [ ] Upload flows enforce server-generated pending keys, `uploadId` bindings, quotas, content validation, and quarantine.
- [ ] Upload completion/publish checks tenant/actor/object version and trusted scan results.
- [ ] User-supplied Content-Type/metadata/tags never act as security-critical ABAC attributes.
- [ ] Report exports enforce row/field scopes when generating artifacts, not just when issuing signed URLs.
- [ ] Background workers retain initiating actor/tenant/approval and reauthorize per policy at execution time.
- [ ] CDN caches are engineered never to serve responses across users/tenants or scopes.
- [ ] Encryption/KMS key policies bind exact principals/resources; never substitute encryption for access control.
- [ ] Network/private endpoint limits align with direct-download architectures without bypasses or outages.
- [ ] Object versions, retention/holds, backups, and deletion lifecycles have dedicated permissions and tests.
- [ ] Metadata/ACL/policy revocations and signed URL expiries have published, tested SLAs.
- [ ] Cloud control-plane changes go through IaC/reviews with auditing and drift detection.
- [ ] Audits link business actor, workload role, logical object, policy version, capability issuance, and cloud outcome.
- [ ] Tests cover two tenants, two users sharing a role with different ACLs, an unauthorized object, and an old version.
- [ ] DENY tests verify zero leaked bytes/side effects; PERMIT tests verify exact object, version, scope, and obligations.
- [ ] Tests cover anonymous/public exposure, cloud effective permissions, CDN, signed URL expiry, and credential misuse.
- [ ] When provider/KMS/PDP/metadata fails, the system never issues capabilities or executes protected actions.
- [ ] Runbooks exist for containment, evidence, rollback, and key rotation; never claim total deletion while versions/replicas remain.
- [ ] Every policy/bucket/role/signer change passes security regression gates and post-release monitoring.

**Remember:** **Object storage policies** are more than "a private bucket" or "an API holding `GetObject`." They unite **cloud identity/resource permissions, application tenant/object authorization, data scoping, signed capabilities, key governance, lifecycles, logging, and real execution-path testing**. To protect every subject, action, resource, and context, enforce **default deny, least privilege, trusted object mappings, server-side PEPs, scoped capabilities, and audit evidence**—never turning errors or missing permission attributes into a default Permit.
