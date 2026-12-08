# OSS Bucket, Object, Key, and Access Endpoint on Alibaba Cloud

In the **CLOUD_PROVIDERS_ALIBABA** module, learners build and operate Alibaba Cloud applications spanning accounts, access control, VPC, ECS, OSS, and databases through containers, serverless, and event integration. This lesson in the **Object Storage Service** chapter establishes the most important foundation for using **Alibaba Cloud Object Storage Service (OSS)**: understanding **buckets**, **objects**, **object keys**, and **endpoints**, and combining them into the exact address used to access a file.

Consider a learning platform that stores lecture videos, profile avatars, PDF files, and student submissions. The system does not need to attach an ECS disk for each file; instead, the application uploads objects to OSS via API. Each object resides in a bucket with a Region, access permissions, protection policies, and an endpoint domain name. A file can be viewed by users via a public/CDN domain, while private documents can only be downloaded with RAM permissions or a **time-limited signed URL**.

> **Key idea:** OSS is not an ECS POSIX filesystem. An object is identified by **bucket + key** (and **version ID** when versioning is used). The **endpoint** specifies the network path and service address for API calls; **an endpoint is not an authentication credential**, and **knowing a URL does not mean having permission to download a private object**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **object storage** from **block storage** and **file storage**, and choose the right storage type for an application.
2. Explain **bucket** attributes: name, Region, storage class, access control, redundancy, versioning, and lifecycle.
3. Describe **object** components: key, data, metadata, and version ID; know that keys are **case-sensitive**.
4. Explain why strings like `courses/2026/lesson-01.mp4` are **flat object keys** rather than three real Linux directories.
5. Distinguish **Region ID**, **OSS service endpoint**, **bucket domain**, and endpoint types: **public, internal, transfer acceleration, dual-stack, custom domain**.
6. Write proper **virtual-hosted-style** URLs and distinguish HTTP URLs from the `oss://bucket/key` syntax used by management tools.
7. Access objects following the principle of least privilege: private buckets, RAM, bucket policies, STS, presigned URLs, CORS, and HTTPS.
8. Use **ossutil 2.0** to create a test bucket, upload, list, inspect metadata, download, and issue signed URLs; interpret common error codes.
9. Design appropriate key structures, bucket names, and endpoints for applications with multiple environments, Regions, and security levels.

## 2. What Problem Does OSS Solve?

**OSS** is a managed **object storage** service. Applications interact with objects through APIs/SDKs without directly managing blocks, filesystems, or RAID of the underlying storage cluster. OSS can store images, documents, videos, backup files, logs, and artifacts with capacity scaling on demand.

Quick comparison:

| Storage Type | Model | Alibaba Cloud Example | How Applications Use It | Suitable Scenarios |
| --- | --- | --- | --- | --- |
| **Object storage** | Bucket holding objects, read/write by key | **OSS** | HTTP REST API, SDK, ossutil, presigned URL | Uploaded files, images, media, backups, logs, static assets |
| **Block storage** | Block volume attached to a machine | **ECS cloud disk** | Format ext4/XFS, mount in Linux | System disk, data disk, DB filesystem on ECS |
| **File storage** | Directories/files shared over network | **Apsara File Storage NAS** | Mount via NFS/SMB depending on service | Multiple ECS/containers needing the same POSIX namespace |
| **Database storage** | Records and queries | **RDS / PolarDB** | SQL, transactions, indexes | Business state, relationships, transactions |

**Do not place a transactional database directly on an OSS object like an ext4 data disk.** OSS does not provide the POSIX filesystem operations required by some applications (for example, direct random writes, locking, and fsync with block-disk semantics). Systems that need to use OSS as a mount path must evaluate **ossfs/OSS Connector** and the limitations of the emulation layer, rather than treating it identically to a local filesystem.

### 2.1. Role of OSS in Application Architecture

~~~mermaid
flowchart TB
  B["Browser/Mobile client"] --> API["API / Spring Boot on ECS or ACK"]
  API --> DB["RDS: file metadata, owner, object key"]
  API --> AUTH["RAM role / STS / URL signing"]
  B -->|"Authorized upload or GET"| OSS["OSS Bucket in Region"]
  API -->|"PutObject / GetObject / ListObjects"| OSS
  OSS --> CDN["Optional CDN and custom domain"]
  CDN --> B
  OBS["ActionTrail, OSS logs, CloudMonitor, billing"] -.-> OSS
~~~

The database typically stores **file ID, owner, bucket, key, moderation status, MIME type, and creation timestamp**, while the actual bytes of videos/PDFs reside in OSS. The backend authenticates users, checks permissions, and issues appropriate access paths. Separating **metadata** from **object content** helps the application scale without forcing ECS to keep millions of files on local disks.

## 3. Bucket: Storage Container and Governance Boundary

A **bucket** is the fundamental container for OSS objects. This resource belongs to an Alibaba Cloud account and is created in a **Region**. Every object belongs to a bucket; a bucket can configure ACLs, storage class, versioning, lifecycle, encryption, logging, and domains.

~~~mermaid
flowchart TD
  AC["Alibaba Cloud Account"] --> B1["Bucket: learning-public-assets"]
  AC --> B2["Bucket: learning-private-submissions"]
  B1 --> O1["Key: images/course-17/cover.webp"]
  B1 --> O2["Key: videos/course-17/intro.mp4"]
  B2 --> O3["Key: tenant-01/submissions/1234/answer.pdf"]
  O1 --> M1["Data + metadata + optional version ID"]
  O2 --> M2["Data + metadata + optional version ID"]
  O3 --> M3["Data + metadata + optional version ID"]
~~~

### 3.1. Bucket Naming Rules

According to OSS documentation updated in 2026:

- A bucket name must be **globally unique across all of OSS**, not just within the current account or Region.
- It may contain only **lowercase letters `a-z`, digits `0-9`, and hyphens `-`**.
- It must **start and end** with a lowercase letter or digit; it cannot end with `-`.
- Length must be **3 to 63 characters**.
- **A bucket cannot be renamed after creation.** When a different name is needed, you must create a new bucket and move/copy the data following an appropriate procedure.

| Example Name | Valid? | Reason |
| --- | --- | --- |
| `learning-lab-2026-01` | Syntactically valid | Lowercase/digits/hyphens; still need to verify availability |
| `coursefiles01` | Syntactically valid | Valid start/end characters |
| `Learning-Files` | No | Contains uppercase letters |
| `learning_files` | No | Uses underscores |
| `learning-files-` | No | Ends with a hyphen |
| `ab` | No | Shorter than 3 characters |

**Example names are not guaranteed to be available.** For labs, use a random/project suffix to reduce collision likelihood and avoid exposing emails, phone numbers, secret codes, or personal information in bucket names. Alibaba Cloud enforces bucket count quotas per account/Region; check current limits before automating creation of many buckets.

### 3.2. Region Cannot Be Changed After Creation

Choose a Region based on:

1. **Data residency and compliance**: customer data must be stored in an authorized jurisdiction.
2. **Latency to applications**: ECS and OSS in the same Region can usually use internal endpoints, reducing public network hops.
3. **User location**: globally distributed content may need CDN or transfer acceleration.
4. **Features and quotas**: storage classes, redundancy, IPv6, and service integrations are not necessarily available in every Region.
5. **Pricing**: storage, requests, retrieval, and Internet egress can vary by Region.

**A bucket's Region cannot be modified directly after creation.** To move from Singapore to another area, you must create a new bucket in the target Region, copy the required data and metadata, reconfigure permissions/domains, update endpoints in the application, and verify integrity.

### 3.3. Key Bucket Settings

| Attribute | Purpose | Decisions to Consider |
| --- | --- | --- |
| **Region** | Data storage location and endpoints | Choose based on compliance, latency, nearest ECS |
| **Storage class** | Storage tier and billing mechanism | Standard, Infrequent Access, Archive, Cold/Deep Cold depending on Region |
| **Redundancy** | Data replication level | LRS or ZRS depending on bucket type/Region; ZRS is not equivalent to an independent backup |
| **ACL** | Primary read/write permissions | **Private** is the recommended default |
| **Block Public Access** | Prevents unintended public configuration/exposure | Enable on buckets storing private data |
| **Versioning** | Retains history on overwrite/delete | Reduces accidental deletion risk; increases storage billing |
| **Lifecycle** | Transitions classes or deletes objects over time | Clean up logs, historical versions, and unfinished multipart uploads |
| **Encryption** | Protects data at rest | SSE-OSS or SSE-KMS as required; check key permissions |
| **Logging/audit** | Operation traceability | OSS access logs, ActionTrail, CloudMonitor as scoped |
| **Custom domain** | Address for websites/images and HTTPS | CNAME, certificate, CDN, caching, and access control |

Choosing a **storage class** is not based solely on storage unit price. Infrequent access and archive tiers may incur retrieval fees, restore times, minimum storage durations, or other constraints. Buckets should have `owner`/`environment` tags and clear retention/deletion policies.

## 4. Object: Data, Key, Metadata, and Versions

An **object** consists of these main parts:

| Component | Example | Purpose |
| --- | --- | --- |
| **Key** | `courses/17/intro.mp4` | Unique name of the object **within the bucket** |
| **Data** | MP4 file bytes | Stored content |
| **System metadata** | `Content-Type: video/mp4`, size, Last-Modified | Helps HTTP/clients interpret and manage the object |
| **User metadata** | `x-oss-meta-owner: course-17` | Custom labels following OSS rules |
| **Version ID (optional)** | An ID returned by OSS when versioning is enabled | Identifies a historical version of the same key |
| **ETag** | Value returned by OSS | Identifies content version / conditional matching; **not always an MD5** |

An object stored under key `courses/17/intro.mp4` is distinct from an object with the same key in another bucket:

~~~text
oss://learning-lab-a/courses/17/intro.mp4
oss://learning-lab-b/courses/17/intro.mp4

Two different objects because the buckets differ.
With the same bucket + key, overwrite behavior depends on versioning.
~~~

### 4.1. Object Key Naming Rules

According to current OSS documentation:

- Keys must be **UTF-8** encoded, **1–1,023 bytes** long (measured in **bytes**, not display characters).
- Cannot start with **`/`** or **`\`**.
- **Case-sensitive**: `images/Avatar.PNG` differs from `images/avatar.png`.
- Keys are scoped **within a single bucket**. The same key can be used in another bucket.
- Slashes **`/`** in a key are normally used only to **simulate directories** and group prefixes.
- When using a key in a URL, required characters must be **percent-encoded**; APIs/SDKs usually provide proper encoding mechanisms.

Safe, operable keys:

~~~text
avatars/user-5f2a/profile-v3.webp
courses/2026/course-017/lesson-001/intro.mp4
tenants/t-001/submissions/s-8824/answer.pdf
logs/2026/11/29/service-a/part-0001.jsonl
backups/db-cluster-1/2026-11-29/full.dump.gz
~~~

**Design recommendations:**

- Use immutable IDs/UUIDs to prevent collisions from user-uploaded filenames; do not trust the original filename as a unique key.
- Avoid keys containing tokens, emails, real names, or sensitive data because keys can appear in URLs, logs, metrics, and error messages.
- Avoid control characters, leading/trailing spaces, `../` sequences, or `?`/`#` characters that easily cause encoding/routing bugs.
- When updating a cached file, consider a **new key or version in the key** instead of overwriting the same URL and struggling to purge the CDN.
- Standardize clear conventions in multi-tenant systems, but **a prefix does not create a permission boundary by itself** unless RAM/bucket policies enforce corresponding restrictions.

### 4.2. "Folders" in OSS Are Not Like Linux

In the standard OSS object namespace model, objects are stored in a **flat key space**. For example:

~~~text
Bucket: learning-lab-a
Object key:  courses/17/intro.mp4
Object key:  courses/17/slides.pdf
Object key:  courses/18/intro.mp4
Object key:  images/cover.png
~~~

The Console UI displays a tree:

~~~text
courses/
  17/
    intro.mp4
    slides.pdf
  18/
    intro.mp4
images/
  cover.png
~~~

However, you do not need to create `courses` and `17` as real directories before uploading `courses/17/intro.mp4`. When listing with **`prefix=courses/17/`**, OSS returns objects whose keys begin with that string; the **delimiter=/** parameter lets clients group results into **CommonPrefixes** like virtual folders. Some tools such as ossutil `mkdir` create a **0-byte object whose key ends with `/`** to simulate an empty folder.

**New feature note:** OSS offers **hierarchical namespace (HNS)** in supported bucket types/modes with its own directory-management semantics. This lesson describes the **common flat object key model**. Do not assume folder rename/move is an equally cheap metadata operation across all bucket types; check HNS and the corresponding API documentation.

### 4.3. Overwrites and Versioning

| Bucket State | Upload Same Key | Delete Without Specifying Version |
| --- | --- | --- |
| **Versioning disabled** (default) | New object **overwrites** old object | Deletes object; recovery requires an external backup if available |
| **Versioning enabled** | Creates a **new version ID**, keeps previous versions | Creates a **delete marker**; old versions remain stored |
| **Versioning suspended** | Behavior with version `null` per specification | May add a `null` delete marker; existing history is preserved |

When versioning is enabled on a bucket, a standard `GET` returns the **current version**, while an authorized `GET` with `versionId` can retrieve historical versions. If the current version is a **delete marker**, a standard GET may return **404** even though older versions still exist.

**Versioning is not free for storage**: every old version can incur storage charges. Deleting a key without removing older versions does not necessarily stop billing. You need appropriate lifecycle and retention policies; for critical backups, add restore verification.

### 4.4. Metadata Directly Affects Clients

| Header/Metadata | Effect | Common Pitfall |
| --- | --- | --- |
| `Content-Type` | MIME type such as `image/png`, `application/pdf`, `video/mp4` | Uploading a PDF with `application/octet-stream` causes the browser to download instead of preview |
| `Content-Disposition` | `inline` or `attachment`, suggested filename | File downloads unexpectedly |
| `Cache-Control` | Browser/CDN caching directives | Content changes but stale version remains cached |
| `Content-Encoding` | Wire compression/encoding | Wrong gzip setting prevents client from reading properly |
| `x-oss-meta-*` | User-defined metadata | Should not contain secrets or personal data |
| `ETag` | Response identifier / conditional HTTP | Not always MD5 for Multipart/processing/encryption |

For an object with incorrect metadata, use APIs/tools that support **modifying metadata** or copy/replace via an appropriate workflow; you cannot edit object contents byte-by-byte like modifying a Linux file. OSS supports object types such as Normal, Multipart, Appendable, and Symlink, though typical application uploads mainly use **PutObject** or **MultipartUpload**.

## 5. Endpoint, Region ID, and Bucket Domain: Three Distinct Concepts

To access an object over HTTP, distinguish:

| Concept | Singapore Example | Meaning |
| --- | --- | --- |
| **Region ID** | `ap-southeast-1` | Region location identifier, commonly used in SDK config and **Signature V4** |
| **OSS dedicated Region ID** | `oss-ap-southeast-1` | OSS-specific identifier used when forming endpoints |
| **Public endpoint** | `oss-ap-southeast-1.aliyuncs.com` | **Regional OSS service-level** domain, without specifying a bucket |
| **Bucket domain** | `learning-lab-a.oss-ap-southeast-1.aliyuncs.com` | Domain containing **bucket + endpoint** |
| **Object key** | `courses/17/intro.mp4` | Path portion after the domain, must be properly encoded |
| **Object URL** | `https://learning-lab-a.oss-ap-southeast-1.aliyuncs.com/courses/17/intro.mp4` | Complete URL to GET the object **if authorized** |

**The standard access style is virtual-hosted style**, with the bucket in the hostname:

~~~http
GET /courses/17/intro.mp4 HTTP/1.1
Host: learning-lab-a.oss-ap-southeast-1.aliyuncs.com
~~~

Do not manually assemble legacy path-style URLs like `https://oss-ap-southeast-1.aliyuncs.com/learning-lab-a/courses/17/intro.mp4` and assume it is an equivalent REST call. Current OSS REST API documentation states that **only virtual-hosted style is supported** for standard OSS bucket/object requests. SDKs/ossutil know how to combine endpoint and bucket; **do not mechanically pass the bucket name into both the endpoint configuration and the bucket name parameter**.

### 5.1. Endpoint Types Table

| Type | Example Endpoint / Bucket Domain | When Used | Conditions and Cost |
| --- | --- | --- | --- |
| **Public network** | `oss-ap-southeast-1.aliyuncs.com` / `<bucket>.oss-ap-southeast-1.aliyuncs.com` | Browser/mobile, off-cloud apps, cross-Region access | Public network path, may incur **Internet outbound traffic** |
| **Internal network** | `oss-ap-southeast-1-internal.aliyuncs.com` / `<bucket>.oss-ap-southeast-1-internal.aliyuncs.com` | ECS/ACK/Function Compute in the **same Region** | Internal OSS traffic per product policy; not usable as a public Internet endpoint |
| **Transfer acceleration** | `oss-accelerate.aliyuncs.com` / `<bucket>.oss-accelerate.aliyuncs.com` | Long-distance upload/download over accelerated network | **Feature must be enabled**; acceleration fees apply, Region restrictions |
| **Dual-stack IPv4/IPv6** | `ap-southeast-1.oss.aliyuncs.com` / `<bucket>.ap-southeast-1.oss.aliyuncs.com` | Clients in IPv6 environments where Region supports it | Not available in every Region; check DNS/routing/pricing |
| **Custom domain (CNAME)** | `media.example.com` | Static assets, image preview, branding, and HTTPS | Map domain to bucket, configure CNAME and TLS; can use CDN |
| **PrivateLink** | Private endpoint provisioned inside VPC | Stronger isolation for private access path | Requires endpoint setup, policies/quotas/service fees |

**Region note:** if ECS is in Singapore and the bucket is in another Region, do not just append `-internal` and assume traffic takes a free internal path. Cross-Region or on-premises connectivity requires checking CEN/Peering, VIP CIDRs, and routes; **the internal endpoint does not automatically open a connection from any VPC/Region**.

### 5.2. Public Endpoint and Internal Endpoint

~~~mermaid
flowchart LR
  EXT["Laptop/Internet"] -->|"Public endpoint + TLS"| PUB["OSS public service endpoint"]
  ECS["ECS in same Region as OSS"] -->|"Internal OSS endpoint"| INT["OSS internal service endpoint"]
  PUB --> B["Bucket + object key"]
  INT --> B
  CDN["CDN / custom domain"] -->|"Origin fetch, proper policy"| PUB
~~~

An application running on ECS in the **same Region** should consider using the **internal endpoint** when calling OSS to avoid public Internet traffic fees and reduce latency. However, **the internal endpoint does not turn a private bucket into a public one**: RAM/STS/signatures and object permissions are still required.

Applications on user devices outside Alibaba Cloud typically use the public endpoint or a custom domain. Do not embed `-internal` endpoints in frontend browser code running outside the cloud.

### 5.3. Transfer Acceleration and Dual-Stack

**Transfer acceleration** routes uploads/downloads through Alibaba Cloud's acceleration network; suitable for geographically distributed clients or cross-region data exchange. The common endpoint is `oss-accelerate.aliyuncs.com`, distinct from regional endpoints. It must be enabled per bucket before use, and actual cost/bandwidth should be evaluated.

**Dual-stack** provides IPv4/IPv6 addresses in supported Regions. The endpoint syntax differs from `oss-<region>.aliyuncs.com`. Do not assume dual-stack is supported merely because IPv6 is enabled on a VPC; check the list of currently supported Regions and endpoint types.

### 5.4. Mainland China Public Endpoint Policy Exception

Starting **March 20, 2025**, per Alibaba Cloud's announcement, **new OSS users** performing specified **data API operations** on buckets in **Mainland China Regions** may be blocked when using the **default public endpoint**; a **custom domain (CNAME)** must be used instead. A typical error is `PublicEndpointForbidden`.

This rule **does not mean all global public endpoints are disabled**, nor does it mean you must enable public-read. Verify the **Region, whether the account falls within the affected scope, and the affected API types**, then use a custom domain as documented before designing the system.

## 6. Custom Domain, CNAME, HTTPS, and Browser Display Behavior

When serving images or PDFs to users, systems typically use an organization-owned domain, such as `media.example.com`, rather than exposing long default OSS domains on every page.

### 6.1. Steps to Configure a Custom Domain

1. Create a bucket in an appropriate Region; determine whether this bucket serves **public assets** or **private** resources.
2. Own a domain name, such as `media.example.com`. If the bucket is in Mainland China, verify **ICP filing** requirements and applicable regional regulations.
3. In **OSS Console → Buckets → [bucket] → Bucket Settings → Domain Names**, **Map Custom Domain Name** to the target bucket.
4. Create a **DNS CNAME** record for `media.example.com` pointing to the **CNAME domain** provided by OSS (recommended), or the documented target depending on configuration.
5. Configure a **TLS certificate** matching the domain. If serving directly from OSS, configure it on OSS; if going through CDN, configure HTTPS on **CDN**.
6. Fetch a real object via `https://media.example.com/<object-key>` and verify DNS, TLS, ACL, and response headers.
7. If using CDN, configure origin, cache keys, caching headers, access logs, and appropriate protection for private data.

**A CNAME does not grant read permission on objects.** The bucket still has bucket/object ACLs and policies. A private object must still use a signed URL or pass through a properly authorized distribution layer; attaching a friendly domain name does not make data public.

### 6.2. Why Are HTML/Images Downloaded Instead of Previewed?

Alibaba Cloud applies **forced download** policies on default OSS domains and certain accelerated endpoints. For specific file types and activation-date/bucket/Region conditions, the response may include:

~~~http
HTTP/1.1 200 OK
Content-Type: image/jpeg
Content-Disposition: attachment
x-oss-force-download: true
~~~

The browser will download the file instead of displaying it inline. This is not necessarily an upload or `Content-Type` error; sometimes it is a **protection policy when using the default OSS domain**. To display images/HTML inline, OSS documentation instructs you to **properly map a custom domain**, configure HTTPS, and test via the custom domain.

If the response **does not include** `x-oss-force-download` yet still triggers a download, check:

- Whether `Content-Disposition` metadata is set to `attachment`.
- Whether `Content-Type` matches the file's actual MIME type.
- Whether the browser supports that format, e.g., PDF, SVG, AVIF, or unfamiliar data.
- Whether CDN is serving stale cached headers.

**Do not disable bucket security or set public-read-write to "fix preview issues."** Display behavior and access authorization are two separate layers.

### 6.3. Custom Domains Do Not Replace Internal Endpoints

Custom domains mapped via DNS CNAME to OSS primarily serve **public access paths** and CDNs. For ECS applications communicating internally within the same Region, use the appropriate **internal endpoint** to avoid the public Internet. Do not create a public DNS CNAME pointing to `oss-...-internal.aliyuncs.com` expecting off-cloud devices to reach it.

## 7. URL Structure, Object Key Encoding, and Safe Path Construction

### 7.1. What Makes Up a Complete URL?

~~~text
https://learning-lab-a.oss-ap-southeast-1.aliyuncs.com/courses/17/intro.mp4
|----| |-------------------------------------------------| |------------------|
scheme                 bucket + OSS endpoint                         object key

https://media.example.com/courses/17/intro.mp4
|----| |---------------| |------------------|
scheme   custom domain        object key
~~~

Both URLs refer to the same object **only if** `media.example.com` is mapped to the right bucket and endpoint. Query parameters such as `versionId` or `x-oss-process` can select a version or image-processing operation. When a URL is signed, **query parameters participate in the signature process** and must not be altered arbitrarily after signing.

**The `oss://bucket/key` syntax is not a browser URL.** It is a shorthand URI for OSS SDKs/ossutil or integrated tools. You cannot paste `oss://...` into a browser and conclude that OSS public access is broken.

### 7.2. Encoding Keys in URLs

Suppose the actual stored object key is:

~~~text
courses/2026/Bài học 01.pdf
~~~

When building a URL, Unicode characters and spaces must be **UTF-8 percent-encoded**. Do not manually convert them into `courses/2026/B%C3%A0i...` by hand, as it easily causes double encoding or accidentally alters `/` characters.

Python example **that only constructs the URL string without accessing resources or signing the URL**:

~~~python
from urllib.parse import quote

bucket = "learning-lab-a"  # Example; the bucket name may not exist.
region = "ap-southeast-1"
key = "courses/2026/Bài học 01.pdf"

# Encode each segment, keeping / to simulate prefixes.
encoded_key = quote(key, safe="/")
url = f"https://{bucket}.oss-{region}.aliyuncs.com/{encoded_key}"
print(url)
~~~

Use the **OSS SDK or presigned URL generator** to build signed URLs instead of taking the output of `quote` and manually appending `Signature`. The SDK handles canonical requests, region, credentials, and query encoding according to the signing version (**Signature V4** recommended).

### 7.3. Conventions to Avoid Path Bugs

| Variant | Same Object? | Explanation |
| --- | --- | --- |
| `docs/Guide.pdf` vs `docs/guide.pdf` | **No** | Keys are case-sensitive |
| `images/a.png` vs `/images/a.png` | **Invalid per key rules** | Keys cannot start with `/` |
| `images/a.png` vs `images/a.png/` | **No** | Trailing `/` is part of the key |
| `a//b.txt` vs `a/b.txt` | **Should not be treated as identical** | Different key strings; tools/frontends may normalize inconsistently |
| `reports/2026/a.pdf` vs `reports/2027/a.pdf` | **No** | Different keys due to different prefixes |
| `oss://bucket/docs/a.pdf` vs HTTPS URL with same bucket/key | **Same logical object if mapped correctly** | Tool URI and HTTP URL are different access forms |

Do not use loose **string prefix matching** to enforce multi-tenant permissions. For example, checking only that a key starts with `tenant-1` can accidentally include `tenant-10`. Use delimited prefixes such as `tenants/tenant-1/` and RAM/bucket policies restricting the corresponding resources.

## 8. Accessing OSS: Endpoint, Identity, and Permission Are Three Layers

To download or upload an object, a request must satisfy all three:

1. **Correct network path/endpoint:** domain, Region, DNS, VPC routing, and TLS permit connectivity.
2. **Valid authentication:** RAM/STS, signature, or anonymous when the resource permits.
3. **Appropriate authorization:** ACL/policies do not deny `GetObject`, `PutObject`, or `ListObjects`.

~~~mermaid
flowchart TD
  REQ["Client requests object URL"] --> NET{"Endpoint + DNS + TLS valid?"}
  NET -->|"No"| NETERR["DNS/network/TLS/Region error"]
  NET -->|"Yes"| AUTH{"Valid authentication or public-read?"}
  AUTH -->|"No"| UNAUTH["AccessDenied / Signature error"]
  AUTH -->|"Yes"| IAM{"RAM/bucket/object policy allows?"}
  IAM -->|"No"| DENY["403 or corresponding permission error"]
  IAM -->|"Yes"| KEY{"Key/version exists and readable?"}
  KEY -->|"No"| NOTFOUND["NoSuchKey / Not Found / delete marker"]
  KEY -->|"Yes"| OK["Return object + metadata"]
~~~

### 8.1. Bucket ACL and Object ACL

| ACL | Effect | Recommendation |
| --- | --- | --- |
| **Private** | Only owner and authorized principals can read/write | **Recommended default** |
| **Public-read** | Anonymous can read; only authorized principals can write | Use only when data is **truly public** |
| **Public-read-write** | Anonymous can read **and write** | **Do not use** for normal websites/apps |
| **Default** (object ACL only) | Object inherits bucket ACL | Reasonable when overall bucket policy is appropriate |

According to current documentation, **Block Public Access is enabled by default on bucket creation**, and **the default bucket ACL is private**. Making data public requires deliberate evaluation and policy configuration. Never disable Block Public Access just to make an unsigned `curl` command succeed.

**RAM policies** control identities within an account, while a **bucket policy** is a resource-based policy that can govern principals, actions, resources, and conditions. **Object ACLs** apply per individual object. For systems with private data, prefer **private bucket + least-privilege policies + signed URLs when needed**, rather than making an entire bucket public.

### 8.2. Permissions for Basic Operations

| Operation | Example OSS Action | When Needed |
| --- | --- | --- |
| Create bucket | `oss:PutBucket` | Admin/provisioning |
| List buckets in account | `oss:ListBuckets` | Console, inventory |
| List objects in bucket | `oss:ListObjects` | Prefix browsing |
| Download object content | `oss:GetObject` | Backend, authorized users |
| Upload/create object | `oss:PutObject` | Upload service, STS-enabled clients |
| Delete object | `oss:DeleteObject` | Authorized cleanup per retention |
| Read bucket info | `oss:GetBucketInfo` | Troubleshooting/monitoring |
| Modify ACL/policy | Corresponding OSS admin permissions | Controlled admins only |

**Permission to read an object does not always imply permission to list the bucket.** A backend with `oss:GetObject` on `acs:oss:*:*:bucket/prefix/*` can read a known key without necessarily being able to run list commands if it lacks `oss:ListObjects` on the bucket. Conversely, listing filenames does not automatically grant permission to download all objects.

Example **read-only custom RAM policy** for a specific prefix, intended for a service authorized to read lecture materials:

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": ["oss:GetObject"],
      "Resource": [
        "acs:oss:*:*:learning-lab-a/courses/public/*"
      ]
    },
    {
      "Effect": "Allow",
      "Action": ["oss:ListObjects"],
      "Resource": [
        "acs:oss:*:*:learning-lab-a"
      ],
      "Condition": {
        "StringLike": {
          "oss:Prefix": ["courses/public/*"]
        }
      }
    }
  ]
}
~~~

This policy is **illustrative only**: adjust bucket names, prefix conditions, and attached identities to actual needs. Do not deploy directly to production without testing syntax and evaluating other required APIs. If the application only needs to read known keys, you can **omit `ListObjects`**, reducing object-name enumeration exposure.

### 8.3. Presigned URLs for Private Buckets

For private images or PDFs, the backend checks application permissions first and then generates a short-lived **presigned GET URL**. The recipient can use it within the validity window under the signed permissions, without **ever passing an AccessKey Secret** to the browser.

~~~mermaid
sequenceDiagram
  participant U as "Student browser"
  participant API as "Backend checking owner"
  participant OSS as "OSS private bucket"
  U->>API: GET /api/files/123/download
  API->>API: Verify auth, tenant, app ACL
  API-->>U: Presigned URL TTL 5 min
  U->>OSS: GET bucket-domain/key + signed query
  OSS-->>U: Object data if signature/policy valid
~~~

**A signed URL is temporary URL-scoped access**, not a user-bound login session. Anyone holding the URL before expiration can download the object, so avoid logging full URLs, embedding them in third-party analytics, or sharing them outside authorized boundaries. When early revocation is required, design appropriate controls (short TTLs, rotating keys/permissions, CDN token controls, revocation workflows) rather than assuming every issued URL can be recalled.

Use **RAM roles/STS** for ECS, ACK, Function Compute, and backend systems whenever possible. Never hardcode root account or long-lived RAM user AccessKeys in frontend or source code.

### 8.4. CORS Is Not an Access Control Mechanism

If an SPA at `https://app.example.com` calls `https://media.example.com` or an OSS domain, the browser enforces **CORS**. The backend/admin must configure appropriate AllowedOrigin/AllowedMethod/AllowedHeader rules on the bucket or CDN layer.

- CORS allows or blocks **browser JavaScript from reading cross-origin responses**; it **does not replace** OSS authorization.
- `AllowedOrigin=*` does not let outsiders download private objects if IAM/bucket policies still require signatures.
- Do not blindly configure `*` for credentialed requests; declare specific origins and test `OPTIONS` preflights for direct uploads.
- When uploading via signed POST/PUT or STS, CORS, `PutObject` permissions, and object key conditions must **all** be valid simultaneously.

### 8.5. Protecting Transport and Data

- Prefer **HTTPS**. Default OSS domains support HTTPS; custom domains must have TLS certificates configured on OSS or CDN depending on the path.
- Consider a **bucket policy denying HTTP** if security requirements mandate HTTPS.
- Enable **server-side encryption** based on data sensitivity; verify KMS permissions when using customer-managed keys.
- Track changes to bucket ACLs, policies, KMS, domains, and lifecycle via ActionTrail/logs.
- Do not use a public bucket for private student data simply because the frontend struggles to fetch URLs; separate **public media** and **private submissions** by design from the start.

## 9. Hands-On with OSS Console and ossutil 2.0

### 9.1. Prerequisites and Scope

The lab uses:

| Item | Illustrative Value |
| --- | --- |
| Region | `ap-southeast-1` (Singapore) |
| Bucket | A valid random name such as `learning-lab-oss-2026-a7f3` |
| Object key | `courses/17/notes.txt` |
| Content | **Non-sensitive** text file |
| ACL | **private** |
| Public endpoint | `oss-ap-southeast-1.aliyuncs.com` |
| Internal endpoint | `oss-ap-southeast-1-internal.aliyuncs.com` |
| Tool | **Alibaba Cloud CLI V3.0.304+ with `aliyun ossutil`**, or standalone ossutil 2.0 |

You need RAM permissions to create buckets and manipulate objects in a **lab account**. Only create buckets in authorized environments, monitor billing, and never place real customer data in labs. **Do not enable public-read just to test anonymous downloads.**

### 9.2. Creating a Bucket via Console

1. Go to **OSS Console → Buckets → Create Bucket**.
2. Choose a globally unique name and select a Region. Remember **the Region cannot be changed** after creation.
3. Use **Standard storage** for the lab; choose redundancy according to Region and purpose rather than assuming LRS/ZRS defaults for every case.
4. Set **ACL = Private** and keep **Block Public Access = Enabled**.
5. Review **Versioning**, lifecycle, and encryption options. If you do not need to test object history, configure versioning per lab design.
6. Create the bucket, and inspect **Bucket Name**, **Region ID**, **Internet Access Domain Name**, and **Internal Access Domain Name** on the Overview page.
7. Record the exact bucket name created; do not copy placeholder names into subsequent commands.

### 9.3. CLI Examples: Upload, List, Inspect Metadata, and Download

If using Alibaba Cloud CLI with integrated ossutil 2.0, configure a valid profile/Region and credentials following the CLI guide. In production systems, prefer RAM roles or STS; in labs, use only authorized credentials and never print secrets to terminals/logs.

The following commands are for **Bash on Linux/macOS**. Replace `BUCKET` with the **bucket name you just created**:

~~~bash
# Example: change value to a REAL bucket in an authorized environment.
BUCKET="learning-lab-oss-2026-a7f3"

# Check CLI version; the commands below require CLI support for 'aliyun ossutil'.
aliyun version

# Create a local test file with no personal data.
printf 'OSS bucket/object/key/endpoint lab\n' > oss-lab-note.txt

# Upload the file to an object key with a prefix.
aliyun ossutil cp ./oss-lab-note.txt "oss://$BUCKET/courses/17/notes.txt"

# List objects under the prefix.
aliyun ossutil ls "oss://$BUCKET/courses/17/" --recursive

# Read object metadata and type.
aliyun ossutil stat "oss://$BUCKET/courses/17/notes.txt"

# Download the object to another local file for byte comparison.
aliyun ossutil cp "oss://$BUCKET/courses/17/notes.txt" ./notes-from-oss.txt

# Compare with local tool; identical files produce no output.
cmp oss-lab-note.txt notes-from-oss.txt
~~~

**Do not re-run `cp` onto an active production object key** just to test: uploading the same key can **overwrite the current object** if versioning is off. For real applications, generate immutable keys or control overwrites and versions intentionally.

**Syntax differs by tool:** if standalone ossutil is installed, use `ossutil cp ...` instead of `aliyun ossutil cp ...`. Older Alibaba Cloud CLI versions have `aliyun oss` (ossutil 1.0), where some flags, default signatures, and commands differ; do not mix scripts across versions without testing.

### 9.4. Testing Private URLs and Generating Signed URLs

From a machine with Internet connectivity, test an **unsigned** URL:

~~~bash
# Replace with real bucket and uploaded object; DO NOT change ACL.
curl -I "https://$BUCKET.oss-ap-southeast-1.aliyuncs.com/courses/17/notes.txt"
~~~

For a **private** object, anonymous requests are normally denied. Do not treat `403 AccessDenied` as a network failure if the bucket name and endpoint resolved properly; this may be the **expected security behavior**.

Generate a short-lived **presigned GET URL** using **ossutil 2.0**:

~~~bash
# Output signed URL; do not expose the output in logs or tickets.
aliyun ossutil presign "oss://$BUCKET/courses/17/notes.txt" --expires-duration 5m
~~~

Copy the returned URL and test downloading within the validity window. Once expired, the same URL may be rejected even though the object still exists. **Do not modify the key, Region, HTTP method, or query parameters after signing**; such edits can cause `SignatureDoesNotMatch` or other signature errors.

Note the difference between `GET` and `HEAD`: a URL signed for GET **is not necessarily valid for HEAD**. Do not use `curl -I` (HEAD) alone to conclude a presigned **GET** URL is broken; test GET with the matching method using an appropriate tool.

### 9.5. Testing the Internal Endpoint from Same-Region ECS

Only when you have an ECS instance in Alibaba Cloud in the same Region with valid permissions:

1. Identify the **OSS internal endpoint** in the bucket's Overview section.
2. Configure the SDK/ossutil to use `https://oss-ap-southeast-1-internal.aliyuncs.com` according to that SDK/CLI version's conventions.
3. Read the same key using SDK/ossutil with credentials having `GetObject` permission.
4. Observe connectivity, latency, and traffic, comparing against the public endpoint.
5. From a **laptop outside Alibaba Cloud**, do not expect `-internal` to be publicly reachable like the public domain.

A private endpoint **does not automatically allow** on-premises machines to reach OSS; accessing it over CEN/peering requires checking routing/VIP CIDR and DNS requirements of the product.

### 9.6. Cleaning Up After the Lab

Clean up resources carefully; never delete shared buckets. Only after confirming this is a **lab-only bucket** with no dependencies:

~~~bash
# DELETE OPERATION: apply only to lab buckets you created yourself.
aliyun ossutil rm "oss://$BUCKET/courses/17/notes.txt"

# Verify the bucket has no objects, incomplete multipart parts,
# old versions/delete markers, or dependent resources.
aliyun ossutil ls "oss://$BUCKET" --recursive

# Only remove the bucket if truly empty and unused by others.
# aliyun ossutil rb "oss://$BUCKET"
~~~

Deleting an object in a **versioning-enabled** bucket may only create a delete marker; **historical versions still incur charges**. Check Billing, lifecycle rules, multipart parts, and resource retention before wrapping up. Never delete a production bucket based on a lab instruction.

## 10. Designing Buckets, Keys, and Endpoints for a Learning Platform

### 10.1. Separating Access Scopes with Buckets

Illustrative design:

| Bucket | Data | ACL | Access Pattern |
| --- | --- | --- | --- |
| `learning-public-assets-prod` | Thumbnails, covers, public CSS/JS | Private or controlled public-read per CDN architecture | Custom domain/CDN, appropriate policy |
| `learning-lesson-content-prod` | Licensed lecture videos, course PDFs | Private | Backend verifies license; issues signed URLs or CDN tokens |
| `learning-submissions-prod` | Student assignments and private files | **Private + Block Public Access** | Backend/workers with RAM role; authorized signed GET/PUT |
| `learning-backups-prod` | Database backups and critical content | **Private + encryption + retention** | Approved automation/restore principals only |
| `learning-oss-lab-*` | Experimental test files | Private | Console/ossutil in lab account |

You do not need a separate bucket per user; that makes quota and policy management difficult. Typically use **a small set of buckets organized by data type/Region/environment**, then partition via prefixes/tenant IDs and RAM/bucket policies. When legal or governance isolation requirements are very strict, separate buckets or accounts per tenant may be appropriate.

### 10.2. Key Naming Convention Template

~~~text
courses/
  {courseId}/
    lessons/{lessonId}/
      originals/{assetId}-{version}.mp4
      thumbnails/{assetId}-320.webp
      captions/{language}/{assetId}.vtt

tenants/
  {tenantId}/
    submissions/{submissionId}/
      {objectId}.pdf

system/
  exports/{date}/{jobId}.csv
  audit/{yyyy}/{mm}/{dd}/{eventId}.jsonl
~~~

The `{...}` tokens are application-generated business placeholders; never allow users to supply arbitrary `tenantId` values without permission checks. Store **bucket + key + owner + object version** in a metadata table rather than storing only a signed URL that stops working once its TTL expires.

For direct browser uploads:

1. Browser logs into the backend and requests upload permission.
2. Backend verifies tenant, file type, and size limit, and generates the **object key server-side**.
3. Backend issues STS credentials or a signed upload request constrained by **bucket/key, TTL, and content-type/size** per the chosen mechanism.
4. Browser uploads to OSS; if cross-origin, CORS must be configured properly.
5. Backend verifies the uploaded object, scans/validates per policy, transitions status `PENDING → READY`, and issues appropriate read URLs.
6. Never use original filenames as authorization keys, and never trust client-supplied `Content-Type` values blindly.

### 10.3. Choosing Endpoints by Workload

| Flow | Endpoint / Delivery Path to Consider | Notes |
| --- | --- | --- |
| Same-Region ECS Spring Boot reading/writing objects | **OSS internal endpoint** | IAM is still required; does not make all APIs/requests free |
| Users viewing public images | **Custom domain + CDN** | HTTPS, cache keys, object visibility, and forced-download policy |
| Students downloading private materials | **Signed URL** on OSS/custom domain or appropriate CDN token | Verify permissions first, short TTL, do not log URLs |
| Direct user uploads | Public OSS endpoint/custom domain as suited, signed POST/PUT or STS | CORS, key prefix policies, file validation |
| Distant users uploading large videos | **Transfer acceleration** if genuinely effective | Must be enabled; extra cost, benchmark first |
| IPv6-only connectivity apps | **Dual-stack endpoint** if supported by Region | Verify DNS, routing, and SDK |
| Infrastructure requiring private network isolation | **PrivateLink** where supported | Dedicated endpoint/policies and separate pricing |

## 11. Common Errors and Troubleshooting

| Symptom | Common Cause | How to Investigate |
| --- | --- | --- |
| Bucket creation fails: name exists | Name collides with another account's bucket on OSS | Rename with a unique suffix |
| Bucket creation fails: invalid name | Uppercase, underscores, special characters, wrong length | Follow `a-z`, digits, `-`, 3–63 chars |
| SDK calls wrong Region | Endpoint mismatches bucket Region or V4 signing region | Check Region ID and endpoint in OSS Console, reconfigure client |
| URL returns `NoSuchBucket` | Misspelled hostname or bucket does not exist | Verify bucket name, domain, Region |
| URL returns `NoSuchKey` / 404 | Key case mismatch, wrong prefix/key, current version is a delete marker | List exact prefix/versions with proper permissions |
| `AccessDenied` / 403 | Private bucket, Block Public Access, missing RAM/bucket policy, wrong request method | Verify auth + policies; do not blindly enable public access |
| `SignatureDoesNotMatch` | Wrong secret/region/canonical path, URL re-encoded, query altered after signing | Regenerate with SDK/ossutil V4; keep URL/method intact |
| `PublicEndpointForbidden` | Default public endpoint restriction on Mainland China buckets for affected users | Use a custom domain/CNAME per documentation |
| Browser downloads image instead of displaying | `x-oss-force-download`, `Content-Disposition: attachment`, or wrong MIME | Inspect response headers; map custom domain for preview |
| Custom domain DNS points correctly but access fails | Domain not mapped to bucket, wrong CNAME target, TLS cert error, or DNS TTL | Map first, verify DNS, HTTPS, and host |
| HTTPS certificate error | Custom domain lacks a cert or cert mismatches | Configure certificate on OSS or CDN accordingly |
| ECS cannot reach `-internal` | ECS in different Region, DNS/route/VIP CIDR issue | Check Region, private DNS, routes, security groups |
| Browser reports CORS error while cURL/signed URL works | CORS origin/method/header/preflight misconfigured | Inspect `OPTIONS` preflight, AllowedOrigin/Methods/Headers |
| Key appears in list but object download fails | Has `ListObjects` without `GetObject`, or specific key denied | Check actions, resource ARNs, and conditions |
| Upload makes old file disappear | Overwrote same key while versioning is disabled | Use immutable keys, enable appropriate versioning/backups |
| Deleted key yet storage charges remain | Bucket has versioning enabled, noncurrent versions, or multipart parts | Inspect versions/delete markers/lifecycle |
| ETag does not match local MD5 | Multipart upload, encryption, or image processing | Use appropriate checksums; do not assume ETag is always MD5 |
| CDN still serves old file | URL unchanged, cache TTL not expired | New key/version or planned purge |
| Download fails for Archive/Cold Archive object | Object needs restore and has retrieval latency/cost | Check storage class, issue appropriate restore request |
| AccessKey leaked via frontend | Embedded AK/SK in JavaScript or signed URLs in analytics logs | Revoke credentials, use short-lived STS/signed URLs, audit |

**Recommended diagnostic order:** **does the bucket exist? → are key and version correct? → are Region/endpoint correct? → do DNS/TLS connect? → authentication and permissions? → storage class/restore? → CORS/browser headers? → CDN cache?** Always capture **HTTP status, OSS error code, and Request ID** when available to pinpoint failures rather than just looking at "file won't open."

## 12. Monitoring, Cost, and Operational Principles

### 12.1. Where Do OSS Costs Come From?

Depending on bucket type/storage class and Region, costs may include:

- **Storage capacity**: bytes stored over time, including **historical versions**.
- **Requests**: PUT, GET, LIST, multipart, and related API calls per pricing policy.
- **Data transfer**: outbound Internet, cross-Region transfer, or CDN traffic depending on the flow.
- **Retrieval/restore**: Infrequent Access/Archive/Cold Archive may incur different fees and processing times than Standard.
- **Transfer acceleration/CDN**: separate charges when enabled.
- **Snapshots/logging/KMS/monitoring**: auxiliary services based on configuration.
- **Incomplete multipart uploads**: uncompleted parts can stay stored and incur charges.

**Internal OSS traffic** under supported conditions generally does not incur outbound fees like Internet traffic, but **that does not mean all internal OSS operations are free**: storage and request fees can still apply. Always verify pricing and quotas in Billing/OSS Console for the specific Region and resource types in use.

### 12.2. Metrics and Checks to Have in Place

| Group | Questions to Monitor |
| --- | --- |
| **Storage** | Total bytes, object count, storage class breakdown, ratio of old versions |
| **Traffic** | Outbound Internet, CDN cache hit ratio, cross-region transfer, download spikes |
| **Request volume** | GET/PUT/LIST rates and 4xx/5xx ratios, retry storms |
| **Security** | Which buckets changed ACL/policy, was Block Public Access disabled? |
| **Domain/TLS** | Are custom domains/CNAMEs valid, are certificates nearing expiration? |
| **Data integrity** | Are checksums valid, do restore tests succeed? |
| **Lifecycle** | Are old objects, noncurrent versions, and incomplete multipart uploads cleaned up? |
| **Cost** | Which bucket is seeing spikes in storage/egress/requests/acceleration/CDN? |
| **Application** | Database key mappings, uploads stuck in PENDING, signed URL failures? |

Use **CloudMonitor/OSS logging/ActionTrail** alongside appropriate application metrics; configure alerts per bucket and delivery path. Avoid writing full signed URLs, AccessKeys, or private data to centralized logs.

### 12.3. Security Handover Checklist for OSS

- Bucket has a clear **owner, Region, and purpose**.
- Bucket is private by default; public-read is used only for explicitly classified public data.
- Never use `public-read-write`; Block Public Access is modified only after review.
- RAM roles/STS enforce least privilege scoped by bucket/prefix and action.
- HTTPS and custom domain certificates are valid.
- CORS opens only required origins/methods and is never treated as auth.
- KMS/at-rest encryption and lifecycle/retention match requirements.
- Versioning/backups align with recovery objectives, with tested restores.
- Before changing bucket names/Regions, establish a **migration**, DNS cutover, and object reconciliation plan.
- Billing alerts, log retention, and credential revocation procedures are in place.

## 13. Case Study Exercise and Self-Check Questions

### Scenario: Lecture and Submission Management System

An educational platform deploys Spring Boot on ECS in Singapore. The system has:

- **100,000 image/thumbnail files** permitted for public display on web and mobile.
- **20,000 lecture videos** accessible only to users who purchased a course.
- **Student submissions and records** strictly barred from anonymous access.
- ECS and backend run in the same Region as OSS; learners reside in multiple countries.
- Requirements: optimize performance, use CDN where appropriate, maintain auditability, and control costs.

**Tasks:**

1. Propose the **number of buckets** and purpose of each: public assets, paid content, private submissions, backups; explain why a bucket per user is unnecessary.
2. Choose a Region and justify it; list the steps required if a bucket must move to another Region.
3. Design valid bucket naming rules and three example keys: avatar, lesson video, tenant submission.
4. Explain whether **`courses/2026/17/intro.mp4`** is a key or a physical directory structure.
5. Write the **public endpoint, internal endpoint, bucket domain, and object URL** for a sample bucket in `ap-southeast-1`.
6. Propose the **ECS → OSS internal endpoint** and **mobile → CDN/custom domain** flows; explain how to verify bandwidth and cost differences.
7. Design an authorization flow for paid videos: backend verifies course purchase, issues short-lived signed URLs, client fetches the private object.
8. Select a RAM/policy scope allowing the backend to read only the `courses/paid/*` prefix; distinguish `ListObjects` from `GetObject`.
9. Explain how browsers can upload directly to OSS without embedding long-lived AccessKeys in JavaScript; describe required CORS and file checks.
10. Test a `403` on an unsigned GET of a private object and demonstrate that changing the ACL is not the right fix.
11. Analyze the difference between **object metadata `Content-Type`**, **`Content-Disposition`**, and the **forced-download policy of default OSS domains**.
12. Plan lifecycle/versioning to protect against accidental deletion without letting old versions accumulate unbounded costs.

### Grading Criteria

| Criterion | Evidence |
| --- | --- |
| **Sound architecture** | Distinguishes OSS objects, ECS disks, and NAS; scopes buckets properly |
| **Keys** | Case-sensitive UTF-8 strings; does not confuse virtual folders with Linux folders |
| **Endpoints** | Separates Region ID, public/internal service endpoints, bucket hostname, and URL |
| **Security** | Private buckets, RAM least privilege, short-lived signed URLs, no AK/SK in browser |
| **Integration** | ossutil upload/list/stat/download, CORS, DNS/CNAME, and HTTPS |
| **Operations** | Versioning, lifecycle, cost monitoring, 403/404 handling, recovery |
| **Accuracy** | Does not confuse public domains with public permissions; understands forced download |

### Self-Check Questions

1. Can a bucket's name and Region be changed directly after creation?
2. Are bucket names case-sensitive, and do they allow underscores `_`?
3. Does OSS physically store objects in folders like `courses/17/` as Linux does?
4. Is `notes/Guide.pdf` equal to `notes/guide.pdf`?
5. What parts identify an object?
6. What is the difference between a service endpoint and a bucket domain?
7. Should a laptop outside Alibaba Cloud call an OSS `-internal` endpoint?
8. Does a public endpoint mean all objects can be read without authentication?
9. Does enabling CORS grant `GetObject` permission to a RAM principal?
10. Why shouldn't presigned URLs be stored as long-term file identifiers in a database?
11. When the same key is uploaded with versioning disabled, what happens?
12. With versioning enabled, does deleting an object without a version ID always permanently erase its bytes?
13. Why can an image with `Content-Type: image/jpeg` still download as a file on the default OSS domain?
14. If a system needs to serve images inline in browsers via a custom domain, what DNS/TLS steps are required?
15. Why is `oss://bucket/key` not a valid web URL?
16. Why should you store a separate byte checksum when uploading objects via multipart upload?

**Answer guide:** (1) no, create a new bucket and migrate; (2) lowercase/digits/hyphens only, no `_`; (3) object namespaces are normally flat, slashes act as prefixes; (4) no, keys are case-sensitive; (5) bucket + key, plus version if needed; (6) endpoint locates the regional service, bucket domain includes the bucket name; (7) no; (8) no; (9) no; (10) URLs expire and contain signatures; (11) it overwrites; (12) usually creates a delete marker, history remains; (13) forced-download policy; (14) map domain, CNAME, appropriate certificate; (15) it is an SDK/tool URI; (16) ETag is not always MD5.

## 14. Summary and References

A **bucket** is a named storage and governance boundary tied to a Region; an **object** holds bytes, a key, and metadata; a **key** identifies the object within a bucket and can use `/` to simulate prefixes; an **endpoint** routes requests to OSS over public, internal, accelerated, or custom domains. A valid URL still requires appropriate access permissions. In production applications, use private buckets, RAM/STS, signed URLs with sensible TTLs, proper CORS, custom domains/CDNs for public delivery, and versioning/lifecycle policies to balance security, performance, and cost.

### Official Alibaba Cloud Documentation (verify against current versions)

- [OSS — What is OSS?](https://www.alibabacloud.com/help/en/oss/user-guide/what-is-oss)
- [OSS — Bucket overview](https://www.alibabacloud.com/help/en/oss/user-guide/oss-bucket-overview)
- [OSS — Bucket naming conventions](https://www.alibabacloud.com/help/en/oss/user-guide/bucket-naming-conventions)
- [OSS — Create a bucket](https://www.alibabacloud.com/help/en/oss/user-guide/create-a-bucket-4)
- [OSS — Object overview and object key rules](https://www.alibabacloud.com/help/en/oss/user-guide/object-overview)
- [OSS — Regions and endpoints](https://www.alibabacloud.com/help/en/oss/user-guide/regions-and-endpoints)
- [OSS — Access OSS using endpoints and bucket domain names](https://www.alibabacloud.com/help/en/oss/user-guide/access-oss-via-bucket-domain-name)
- [OSS — Initiate RESTful API requests](https://www.alibabacloud.com/help/en/oss/developer-reference/overview-24)
- [OSS — Access OSS using a custom domain name](https://www.alibabacloud.com/help/en/oss/user-guide/access-buckets-via-custom-domain-names)
- [OSS — Access OSS over HTTPS](https://www.alibabacloud.com/help/en/oss/user-guide/access-oss-by-https-protocol)
- [OSS — Bucket ACL](https://www.alibabacloud.com/help/en/oss/user-guide/oss-bucket-acl)
- [OSS — Object ACL](https://www.alibabacloud.com/help/en/oss/user-guide/object-acl)
- [OSS — Access control overview](https://www.alibabacloud.com/help/en/oss/user-guide/permissions-and-access-control-overview)
- [OSS — Enable bucket versioning](https://www.alibabacloud.com/help/en/oss/user-guide/overview-78)
- [OSS — Manage versioned objects](https://www.alibabacloud.com/help/en/oss/user-guide/manage-objects-in-a-versioning-enabled-bucket)
- [Alibaba Cloud CLI — Manage OSS resources with ossutil 2.0](https://www.alibabacloud.com/help/en/cli/use-alibaba-cloud-cli-to-manage-oss-data)
- [OSS — ossutil cp upload/download](https://www.alibabacloud.com/help/en/oss/developer-reference/cp-upload-download-and-copy-files/)
- [OSS — ossutil presign](https://www.alibabacloud.com/help/en/oss/developer-reference/presign-generate-presigned-url)
- [OSS — OSS default domain forced downloads](https://www.alibabacloud.com/help/en/oss/how-to-ensure-an-object-is-previewed-when-you-access-the-object)
- [OSS — Delete buckets and stop billing](https://www.alibabacloud.com/help/en/oss/user-guide/delete-buckets)
