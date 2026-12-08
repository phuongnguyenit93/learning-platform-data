# Bucket Policies, ACLs, and Preventing Unintended Public Access in Alibaba Cloud OSS

**Object Storage Service (OSS)** stores objects under a **bucket → object key** model suited for images, contracts, uploads, logs, backups, artifacts, and application data. Common security incidents rarely stem from creating a bucket itself, but from seemingly harmless settings: leaving a bucket **private** while setting an object to **public-read**, or writing a bucket policy that accidentally grants **Principal = "*"** read access to all objects. A single slip can expose data to anyone with the URL and drive up Internet egress costs.

This lesson belongs to the **Object Storage Service** chapter of the **CLOUD_PROVIDERS_ALIBABA** module. Learners practice configuring OSS access for ECS/ACK/Function Compute apps, Spring Boot APIs, partner upload/download integrations, and secure repositories with auditing, recovery, and cost control.

> **Starting principle:** OSS data must be **private by default**. Use **RAM roles, bucket policies scoped to specific identities, STS, or presigned URLs** for conditional sharing. For data that does not require public access, enable **Block Public Access** at the account or bucket level. All bucket names, UIDs, IPs, VPCs, and policies here are illustrative examples; never paste them directly into production.

## 1. Learning Outcomes

After this lesson, learners will be able to:

1. Explain the differences between **Bucket ACL, Object ACL, Bucket Policy, RAM Policy, Resource Directory Control Policy, Access Point Policy**, and **Block Public Access**.
2. Distinguish the three ACL levels **private**, **public-read**, and **public-read-write**, plus the **default** Object ACL value.
3. Read a Bucket Policy JSON containing **Version, Statement, Effect, Action, Principal, Resource, Condition**, correctly identifying bucket-level versus object-level resources.
4. Explain **explicit deny**, **implicit deny**, and scenarios where a bucket with a private Bucket ACL can still be publicly accessed.
5. Enable and verify **Block Public Access** at the account/bucket level; analyze the consequences of turning off the safeguard without deleting legacy public permissions.
6. Design private upload/download workflows using **RAM role + STS** or **short-lived presigned URLs** instead of public buckets.
7. Test permissions across an **anonymous / owner / application role / partner** matrix, build monitoring checklists, and execute a data-exposure response playbook.

## 2. The Big Picture: OSS Authorization Has Multiple Layers

An OSS access request can be:

- **Signed request:** a request carrying a signature generated from RAM user/role/STS credentials or via a presigned URL.
- **Anonymous request:** an unsigned request, such as a user opening a public object link directly.

OSS evaluates applicable control mechanisms for each request, including ACLs, Bucket Policy, RAM Policy, Resource Directory policies, and Access Point policies when accessed through an access point. **Block Public Access** serves as a guard blocking public permissions. You can never determine effective access by looking at just one setting in isolation.

~~~mermaid
flowchart TD
    REQ["Request to OSS"] --> TYPE{"Signed or Anonymous?"}
    TYPE -->|Signed| SIGN["Verify signature, identity, STS/session"]
    TYPE -->|Anonymous| ANON["No signing identity"]
    SIGN --> CONTROL["Evaluate control policy / RAM / bucket / ACL / AP policy if present"]
    ANON --> CONTROL
    CONTROL --> DENY{"Matching Explicit Deny?"}
    DENY -->|Yes| REJECT["403 AccessDenied"]
    DENY -->|No| PUBLIC{"Is access public?"}
    PUBLIC -->|Yes| BPA{"Block Public Access enabled?"}
    BPA -->|Yes| REJECT
    BPA -->|No| ALLOW["Allow if valid grant exists"]
    PUBLIC -->|No| AUTH{"Valid Allow grant exists?"}
    AUTH -->|Yes| ALLOW
    AUTH -->|No| REJECT
~~~

This diagram illustrates **evaluation logic**, not the complete Alibaba Cloud policy engine algorithm. In setups with permission boundaries, control policies, or access point policies, **an Allow in one place is insufficient** if a boundary layer denies or omits it. Consult the **OSS authorization process** documentation when debugging complex permission cases.

### 2.1 Quick Comparison of Controls

| Mechanism | Attached To | What It Can Do | Main Limitation |
| --- | --- | --- | --- |
| **Bucket ACL** | Bucket | Sets private/public-read/public-read-write as bucket default | Cannot target specific RAM users, IPs, or prefixes |
| **Object ACL** | Single object or version | Sets private/public-read/public-read-write/default on an object | Can accidentally expose an object inside a private bucket |
| **Bucket Policy** | Bucket | Allows/denies Principal + Action + Resource + Condition | Misconfigured/overbroad JSON can expose the whole bucket |
| **RAM Policy** | RAM user/group/role | Defines which APIs an identity can call on which resources | Does not replace bucket-side data protection policies |
| **Resource Directory Control Policy** | Folder/member account | Sets org-level permission guardrails | Does not grant data access by itself |
| **Access Point Policy** | OSS Access Point | Dedicated policy per app/team endpoint | Must account for bucket/RAM policies; doesn't block all bucket-endpoint paths alone |
| **Block Public Access** | Account, bucket, access point, Object FC access point | Blocks **anonymous/public** permissions from ACLs/policies | **Does not block valid authorized signed requests** |

**Takeaway:** use ACLs for private defaults, RAM/Bucket Policies for identity-based access, and Block Public Access as a guardrail against unintended public configurations. Across multiple accounts, add centralized guardrails and periodic audits.

## 3. ACLs: Three Permission Levels and One Inherited Value

### 3.1 Bucket ACL

Bucket ACL supports three values:

| Value | Who Can Read Objects via ACL? | Who Can Write? | Risk |
| --- | --- | --- | --- |
| **private** (default) | Owner and authorized principals | Owner and authorized principals | **Recommended** |
| **public-read** | Anyone, including anonymous | Owner and authorized writers | Data leaks, uncontrolled downloads, outbound costs |
| **public-read-write** | Anyone | Anyone | **Extreme risk:** arbitrary edits, overwrites, injected content, storage/cost abuse |

**Public-read-write is dangerous not only because outsiders can download files.** They can also write, insert, or overwrite data within ACL-allowed behavior, corrupting served content and inflating storage/traffic bills. **Never use public-read-write in production.**

New buckets created in the OSS Console default to **private** with **Block Public Access** enabled. Starting October 13, 2025, Alibaba Cloud also began rolling out default Block Public Access for buckets created via API/SDK/ossutil across regions. **Despite safe defaults, automation must still read and verify live state** because rollout timing and legacy buckets can differ.

### 3.2 Object ACL Can Override Bucket ACL

Object ACL adds a fourth value, **default**:

- **default:** object inherits the bucket ACL.
- **private:** object accessible only to owner and authorized principals.
- **public-read:** object readable anonymously.
- **public-read-write:** object readable/writable anonymously; avoid.

**Object ACL takes precedence over Bucket ACL** for ACL evaluation on that specific object. Therefore:

| Bucket ACL | Object ACL | Block Public Access | Result for Anonymous Caller |
| --- | --- | --- | --- |
| private | default | OFF | Denied unless a public Bucket Policy allows it |
| private | public-read | OFF | **Can read object** despite private bucket |
| public-read | private | OFF | Object is private per ACL; Bucket Policy still checked |
| public-read | default | OFF | **Can read object** |
| private | public-read | ON | **Blocked** by Block Public Access |
| public-read-write | default | ON | **Public access blocked**, yet dangerous ACL still exists |

These rows evaluate **ACL + Block Public Access** only, excluding Bucket Policy, RAM, and control policies; an **explicit Deny** can alter the outcome. **Never treat a private Bucket ACL as proof that an entire bucket cannot be public** if object ACLs or policies remain unaudited.

### 3.3 Who Should Have Permission to Modify ACLs?

ACL management uses dedicated OSS actions such as **oss:GetBucketAcl**, **oss:PutBucketAcl**, **oss:GetObjectAcl**, and **oss:PutObjectAcl**. Applications that only upload/download **should not be granted PutBucketAcl/PutObjectAcl**, as they could change data visibility.

During uploads, APIs/SDKs allow setting ACL headers; a code bug or library defaulting to **public-read** can expose every new object. Defend with **Block Public Access** plus restricted IAM actions and upload tests.

## 4. Bucket Policy: Principles and Syntax

A **Bucket Policy** is a **resource-based** policy attached to a bucket. Each statement defines **who (Principal)** may do **what (Action)** on **which resources (Resource)** under **what conditions (Condition)**.

| Field | Meaning | Example |
| --- | --- | --- |
| **Version** | OSS policy schema version, fixed at **"1"** | "1" |
| **Statement** | List of rules | One or more JSON objects |
| **Sid** | Optional readable rule identifier | AllowPartnerReadPrefix |
| **Effect** | Allow or Deny | Allow |
| **Principal** | UID/account/role/valid principals | Specific partner UID rather than "*" |
| **Action** | OSS operations allowed or denied | oss:GetObject |
| **Resource** | ARN-style resource for bucket or object/prefix | acs:oss:*:UID:bucket-name/path/* |
| **Condition** | IP/VPC/HTTPS/prefix/time constraints | acs:SourceVpc or oss:Prefix |

**Important Resource distinction:**

~~~text
Bucket-level resource:
  acs:oss:*:<bucket-owner-uid>:orders-private-demo

Object-level resources:
  acs:oss:*:<bucket-owner-uid>:orders-private-demo/*
  acs:oss:*:<bucket-owner-uid>:orders-private-demo/exports/*

GetObject/PutObject -> generally require object-level resource
ListObjects         -> generally requires bucket-level resource
~~~

Angle brackets here are **placeholders**, not real UIDs. Listing a bucket and downloading a specific object are **separate actions**; a caller can fetch an object whose key it knows without holding `ListObjects`.

### 4.1 Example: Allowing a Specific Principal to Read a Report Prefix

This example assumes bucket **orders-private-demo** belongs to hypothetical UID **1234567890123456** and grants access to principal UID **2234567890123456**, allowing only **GetObject** under **reports/partner-a/**.

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Sid": "AllowPartnerReadSpecificPrefix",
      "Effect": "Allow",
      "Principal": [
        "2234567890123456"
      ],
      "Action": [
        "oss:GetObject"
      ],
      "Resource": [
        "acs:oss:*:1234567890123456:orders-private-demo/reports/partner-a/*"
      ]
    }
  ]
}
~~~

**Expected effect:** the specified principal can read objects matching the prefix once all applicable access controls are satisfied; it **does not gain PutObject, DeleteObject, or ListObjects**. This is an **illustrative policy**; replace UIDs/principals with real values per OSS Console/API and verify RAM/control policies in both accounts before deploying.

An account-level UID can be broader than a specific RAM role. To narrow access to an exact app or partner workload, use **RAM roles / STS sessions** with trust policies or explicit Alibaba Cloud principal formats rather than granting rights to an entire external account unnecessarily.

### 4.2 Restricting Listing to a Specific Prefix

**oss:ListObjects** operates at the bucket level, while the prefix filter is enforced using Condition **oss:Prefix**. Example additional statement:

~~~json
{
  "Sid": "AllowListOnlyReportsPrefix",
  "Effect": "Allow",
  "Principal": [
    "2234567890123456"
  ],
  "Action": [
    "oss:ListObjects"
  ],
  "Resource": [
    "acs:oss:*:1234567890123456:orders-private-demo"
  ],
  "Condition": {
    "StringLike": {
      "oss:Prefix": [
        "reports/partner-a/*"
      ]
    }
  }
}
~~~

This is an **illustrative statement**, valid only inside the **Statement array** of the full policy above—not a standalone policy document. Test the exact prefix forms your SDK sends (with or without trailing `/`) to avoid accidentally permitting broader listing than intended.

### 4.3 Explicit Deny and Boundary Principles

Evaluation priority:

1. **Matching Explicit Deny:** blocks immediately, overriding any Allow elsewhere.
2. **No Deny and required Allow exists:** request succeeds if all permission boundaries also permit it.
3. **No Allow:** denied by **implicit deny**.

For example, a **RAM Policy allowing `oss:GetObject`** cannot override a matching **Bucket Policy Deny**. Conversely, removing one Allow does not necessarily block access if another Allow remains active.

**Critical warning from Alibaba Cloud docs:** a Bucket Policy statement with **Principal "*" and a Condition** can affect **even the bucket owner**. A poorly written Deny can lock the owner out of their own data. Before applying broad Denies, verify an authorized admin/rollback path, test with a specific principal in a lab bucket, and never roll untested policies across multiple buckets automatically.

## 5. Configurations That Cause Unintended Public Access

### 5.1 Principal "*" Allowing Reads on All Objects

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Sid": "UNSAFE_PUBLIC_READ_EXAMPLE",
      "Effect": "Allow",
      "Principal": "*",
      "Action": "oss:GetObject",
      "Resource": "acs:oss:*:1234567890123456:orders-private-demo/*"
    }
  ]
}
~~~

**This is an UNSAFE example solely for recognition; do not apply it.** When Block Public Access is off, this policy lets any Internet user download objects. A private Bucket ACL **cannot protect** against a Bucket Policy granting valid anonymous Allow.

### 5.2 Confusing IP Restrictions with VPC Restrictions

The **acs:SourceIp** condition inspects only the source IP address—it **does not inherently distinguish** public IPs from private IPs originating in another VPC. Alibaba Cloud requires newer policies using SourceIp to pair appropriately with **acs:SourceVpc** to differentiate network paths. Because private ranges like `10.0.0.0/8` are reused everywhere, "IP in `10.0.0.0/8`" is not a trustworthy identity.

Likewise, **acs:SourceVpc = "vpc-*"** does not pin **a single specific VPC**. Block Public Access documentation treats wildcard conditions like this as potential public exposure. Always specify **exact VPC IDs** and **authorized Principals**, avoiding habitual wildcards.

### 5.3 CORS, Referer, and CDN Do Not Replace Authorization

- **CORS** governs browser cross-origin behavior; it **does not make a bucket private** and never stops non-browser HTTP clients.
- **Referer-based hotlink protection** deters casual scraping of public assets, yet Referer headers **can be spoofed**; never rely on it for sensitive documents.
- **CDN/WAF** caches, delivers, or filters traffic at another layer; verify a **private OSS origin**, origin access credentials, cache invalidations, and shared URLs. Putting CDN in front does not erase a public Bucket Policy.
- **Hard-to-guess object keys** are not security. If an object allows anonymous reads, leaking the URL via email, logs, or referrers exposes the data.

## 6. Block Public Access: Safeguard Against Public ACLs and Policies

**Block Public Access** neutralizes public grants from **bucket/object ACLs and bucket policies** and blocks creating new public grants within its scope. It exists at four levels with the following precedence:

~~~text
Account > Bucket > Access Point > Object FC Access Point
~~~

Enabling at a higher level enforces blocking across all lower levels. For example, **account-level ON** blocks public access on every bucket in the account, regardless of bucket-level or access-point-level settings.

### 6.1 What Block Public Access Is NOT

- **Not a "block all Internet access" switch.** Properly signed requests from authorized apps or valid presigned URLs can still succeed; restricting network paths requires policy/VPC conditions and network design.
- **Not data encryption.** You still need TLS and server-side encryption/KMS where required.
- **Not a cleanup tool for old policies/ACLs.** When turned on, existing public grants are **ignored**, **not automatically deleted**.
- **Not a substitute for IAM least privilege:** overly permissive RAM users/roles can still read or delete data via signed requests.

**Severe risk:** turning off Block Public Access **without first removing legacy public-read ACLs or public Bucket Policies** can **immediately reactivate public exposure**. Incident response must remediate **both the guardrail flag and the underlying permissions**, not just flip the switch and walk away.

### 6.2 Choosing the Right Protection Level

| Scope | Recommended Configuration | When to Consider Exceptions |
| --- | --- | --- |
| Internal-only accounts | Enable **Account-level Block Public Access** | No public websites needed in that account |
| Mixed private data and public sites | Separate **accounts/buckets** by data boundary; enable BPA on private buckets | Public workloads need formal approval and account-level policy design |
| Buckets with customer data/backups/logs | Enable **Bucket-level BPA**, private Bucket ACL, private/default Object ACL | Almost never appropriate to open publicly |
| Shared multi-team bucket | Private bucket + **Access Points** with team policies, BPA enforced | Do not rely solely on access point endpoints without restricting direct bucket access |
| Public website assets | Isolated public bucket/layer with scoped public-read only | Evaluate CDN, origin protection, traffic billing, and security |

**Important account-level planning:** When Block Public Access is enabled at the account level, you cannot simply turn it off on one small bucket to make it public; the account layer overrides it. For legitimate public assets, dedicate an explicit account or managed boundary with proper governance.

### 6.3 Enabling from the OSS Console

**Account level:**

1. Log into the OSS Console with an identity holding appropriate permissions.
2. Go to **Data Service → Block Public Access**.
3. Enable the setting, review the confirmation prompt, and ensure no approved legacy public apps are broken.

**Bucket level:**

1. Go to **Buckets → select bucket**.
2. Open **Permission Control → Block Public Access**.
3. Enable it; verify Bucket ACL, Object ACL, and Bucket Policy are reviewed.

Console labels may vary slightly across versions. For sensitive datasets, enable protection right when creating the bucket.

### 6.4 Enabling via ossutil 2.0 (Run Only When Authorized)

~~~bash
# Applies at the BUCKET level without altering other buckets.
# examplebucket is a placeholder; replace with your approved lab bucket.
ossutil api put-bucket-public-access-block \
  --bucket examplebucket \
  --public-access-block-configuration '{"BlockPublicAccess":"true"}'

# Only with ACCOUNT-level approval: enforces protection across the entire account.
ossutil api put-public-access-block \
  --public-access-block-configuration '{"BlockPublicAccess":"true"}'
~~~

Both commands **modify live configuration** and can impact public websites. **Never run them** against production accounts as a test. Quoting syntax may differ in PowerShell/CMD; check ossutil/API docs and verify the JSON payload before executing.

Minimum RAM actions for setting/reading/deleting account-level flags include **oss:PutPublicAccessBlock**, **oss:GetPublicAccessBlock**, and **oss:DeletePublicAccessBlock**; at bucket level, **oss:PutBucketPublicAccessBlock**, **oss:GetBucketPublicAccessBlock**, and **oss:DeleteBucketPublicAccessBlock**. Separate roles for **auditors**, **Bucket Policy editors**, and **principals allowed to disable BPA** to reduce risk.

## 7. Private Application Design: ECS, ACK, FC, Upload, and Download

Consider **orders-api** storing PDF invoices in bucket **orders-private-demo** in Singapore:

~~~mermaid
flowchart LR
  U["Authenticated user"] --> API["ECS / ACK / FC API"]
  API --> AUTH["Auth + verify invoice owner"]
  AUTH --> ROLE["RAM Role / STS"]
  ROLE --> OSS["OSS Bucket: Private + BPA ON"]
  API --> URL["Short-lived Presigned URL"]
  URL --> U
  U -. "HTTPS signed request for exact object" .-> OSS
  OSS --> AUDIT["OSS access logs / audit"]
~~~

**Never flip Bucket ACL to public-read just so browsers can download PDFs.** A safer workflow:

1. Client logs into the API; API verifies the user is **authorized to view that exact invoice**.
2. Backend uses a least-privilege RAM role/STS granting **oss:GetObject** on the target bucket/prefix or object.
3. Backend generates an **OSS V4 presigned URL** for one object, one HTTP method, and a short TTL, returning it over HTTPS.
4. Client uses the URL within its validity window; OSS checks signature and underlying permissions.
5. Log audit events with **object ID, business user ID, action, and request ID** while **excluding the full presigned query string**.

**A presigned URL is a bearer link:** anyone holding it before expiration can exercise the signed method/resource. Avoid long TTLs, never issue to unauthenticated callers, and keep URLs out of public docs, analytics, and referrers. If signed with STS temporary credentials, effective URL lifetime cannot outlive the STS token.

### 7.1 Direct Browser Uploads While Keeping Buckets Private

Options:

- **Presigned PUT/POST** scoped to a single object key and operation.
- **STS temporary credentials** tightly scoped by bucket/prefix, short TTL, and server-side policy; suited for clients needing multiple bounded upload calls.
- **Backend proxy upload** when strict synchronous content/sequence inspection is mandatory, at the cost of API CPU and bandwidth.

For avatars, enforce **server-determined** tenant/user prefixes, file type and size limits, magic-byte MIME validation, and malware scanning as needed—never letting clients set public ACLs or overwrite other users' files. CORS may be needed for browser uploads, yet **never grants access in place of signatures**.

### 7.2 Role of Internal Endpoints

When ECS/ACK or supported compute resides in the **same Region** as OSS, use the documented **OSS internal endpoint** to avoid unnecessary Internet routing and lower cost. However:

- Internal endpoints **do not replace Bucket Policy or RAM**.
- Verify whether traffic actually traverses private paths or public/NAT routes, especially with custom DNS, proxies, or multi-region setups.
- Before adding Conditions denying requests outside a VPC, account for admin workflows, CI/CD, replication, CDN origin fetches, cross-account access, and DR traffic.

## 8. Auditing OSS Security Posture Without Modifying Resources

Every bucket audit should answer **at least four questions**:

1. Is the Bucket ACL **private**?
2. Does any object carry **public-read/public-read-write** Object ACL?
3. Does the Bucket Policy contain **Allow public** statements or risky Denies?
4. Is Block Public Access enabled at the **account**, **bucket**, and relevant **access point** levels?

### 8.1 Read-Only ossutil 2.0 Commands

~~~bash
# Read Bucket ACL.
ossutil api get-bucket-acl --bucket examplebucket --output-format json

# Read bucket Block Public Access status.
ossutil api get-bucket-public-access-block \
  --bucket examplebucket --output-format json

# Have OSS evaluate whether the bucket policy grants public access.
ossutil api get-bucket-policy-status \
  --bucket examplebucket --output-format json

# Read full bucket policy to review Effect/Principal/Action/Resource/Condition.
ossutil api get-bucket-policy --bucket examplebucket --output-format json

# Check ACL of an owner-specified object.
ossutil api get-object-acl --bucket examplebucket \
  --key invoices/sample.pdf --output-format json
~~~

These commands **do not mutate resources**, yet still require read permissions; the tool returns 403 if unauthorized. Target the right **Region/endpoint**, substitute real lab bucket/key names, use short-lived credentials, and avoid leaving AccessKeys in shell history.

**GetBucketPolicyStatus** returns **IsPublic=true/false** for the **bucket policy**; **`IsPublic=false` does not prove all objects are private** if bucket/object ACLs are public and Block Public Access is off. Similarly, with Block Public Access on, **effective public access** is blocked, yet legacy public policies/ACLs should still be reviewed and removed.

### 8.2 Verifying Anonymous Access

In a **lab bucket you own**, create a non-sensitive test object and issue an **unsigned** request from a separate client:

~~~bash
# Illustrative only: unsigned HEAD request.
# Replace URL with your authorized lab test object URL.
curl -I https://examplebucket.oss-ap-southeast-1.aliyuncs.com/demo/test.txt
~~~

When objects and policies are private, anonymous requests are typically rejected (**HTTP 403/AccessDenied**). **Never rely on HTTP 404 alone as proof of privacy**: the object might be missing, the URL/endpoint wrong, or a policy may mask existence; verify alongside an authorized signed request and configuration inspection.

**Never enumerate buckets belonging to others.** If you spot a public organizational URL, report it through your security channel rather than probing unauthorized data.

### 8.3 Permission Test Matrix

| Caller | Get Own Invoice Object | Get Someone Else's Invoice | Put Object in Own Uploads | PutBucketAcl |
| --- | --- | --- | --- | --- |
| Anonymous | Deny | Deny | Deny | Deny |
| `orders-api` RAM role | Allow per policy/app logic | Only if role requires; business API blocks | Allow exact prefix | Deny |
| User A's STS upload | Omit if unneeded | Deny | Allow prefix A, short TTL | Deny |
| Partner role | Allow approved prefix only | Deny outside scope | Deny if read-only | Deny |
| Authorized administrator | Per duties and boundaries | Per audit duties | Per duties | ACL changes require separate approval |

**Separate OSS policies from business logic:** an application role often has permission to read many objects to serve all users; the backend **must still enforce per-user authorization** before issuing links. Having `GetObject` on the role does not entitle every logged-in user to read every invoice.

## 9. Controlling Public Access in Deployment Workflows

### 9.1 Checklist When Creating a New Bucket

1. Select the **Region** matching data residency and compliance.
2. Create the bucket with **Bucket ACL private** and **Block Public Access ON**.
3. Configure **encryption at rest** (SSE-OSS or SSE-KMS as needed) and TLS in transit.
4. Grant least-privilege RAM roles/STS; avoid `OSSFullAccess` for runtimes.
5. For multi-team shared buckets, consider **Access Points** with team-scoped policies instead of one giant Bucket Policy.
6. Enable **OSS access logging / real-time logs**, ActionTrail, and alerts on policy/ACL/BPA changes where supported.
7. Enable **versioning, backups/lifecycle, or object protection** per data criticality; test restores.
8. Attach cost-center/owner/environment tags and set budgets for traffic, storage, and logging.

### 9.2 IaC / Pipeline Policy Gate (Pseudocode)

~~~text
For every OSS bucket in a proposed change:
    REQUIRE bucket_acl == "private"
    REQUIRE bucket_public_access_block == true
    REJECT bucket_policy Allow with Principal "*" if not approved public workload
    REJECT object ACL public-read/public-read-write for sensitive datasets
    REQUIRE no runtime role has oss:PutBucketAcl or oss:PutObjectAcl by default
    REQUIRE resource prefixes and account IDs are known, not "*"

When policy changes:
    capture old state
    review deny/allow and owner lockout risk
    run permission matrix tests in staging
    require security approval for turning Block Public Access OFF
    record change and rollback
~~~

This is **pseudo-policy**, not code for a specific linter or Terraform rule. Real CI checks must account for account/region/access-point scopes and formally approved exceptions rather than blindly forcing approved public website buckets private.

### 9.3 Exception Handling: Public Website Assets

If an organization genuinely needs to serve public images/JS/CSS, **isolate public asset buckets** from contracts, backups, and unvetted uploads. For public buckets:

- Grant only **GetObject** on the specific public prefixes/objects; never allow public Put or Delete.
- Consider **CDN + origin protection**, hotlink protection, and rate limiting to control costs.
- Enforce policy reviews and access verification after every change.
- Account-level BPA requires formal exception handling; never disable protection across an entire account full of sensitive buckets just to publish one public folder.

## 10. Incident Response When a Public Object or Bucket Is Discovered

Suppose monitoring alerts that an invoice object returns HTTP 200 to anonymous requests.

### Phase A — Confirm and Scope

1. Record **bucket name, region, object key, timestamp, and HTTP evidence** within authorized scope; avoid downloading or spreading private payloads.
2. Check **Block Public Access** at account/bucket/access-point levels, Bucket ACL, Object ACL, and Bucket Policy.
3. Run **GetBucketPolicyStatus** plus manual review; check for wildcard Principals, `public-read` objects, or public write permissions.
4. Inspect ActionTrail/access logs for changes from pipelines, users, or apps; estimate the exposure window.

### Phase B — Block Exposure Without Destroying Evidence

1. For unintended public data, promptly **enable Block Public Access** at the appropriate scope to halt anonymous access quickly.
2. **Preserve necessary audit evidence**; avoid deleting logs or data outside incident-response procedure.
3. Remove/fix **public Allow Bucket Policies** and reset **Bucket ACL to private** and affected **Object ACLs to private/default**.
4. Audit **issued presigned URLs** and exposed/overbroad RAM roles, STS tokens, or AccessKeys; disable, revoke, or rotate per procedure.
5. Re-test anonymous access, legitimate signed application access, and critical integrations.

### Phase C — Fix the Root Cause

- Inspect upload code for public ACL headers or misconfigured CI templates.
- If policies are managed via automation, fix the **IaC/pipeline source** so public settings do not drift back.
- Alert on **PutBucketAcl, PutObjectAcl, PutBucketPolicy, DeleteBucketPublicAccessBlock**, and related admin APIs.
- Assess potential data access via access logs; follow internal and legal notification requirements.
- Check for cost anomalies: requests, outbound Internet GB, replication, or unauthorized uploaded objects.

**Critical reminder:** turning on Block Public Access **does not delete legacy public policies/ACLs**, so if someone disables it later, exposure immediately returns. Close an incident only after fixing **the guardrail flag, the root permissions, the change actor, and ongoing drift monitoring**.

## 11. Common 403 AccessDenied Scenarios

| Symptom | Likely Cause | How to Verify |
| --- | --- | --- |
| Browser gets 403 downloading object | Private object, missing/expired signed URL, BPA blocking public | Check V4 signature/expiry, STS TTL, ACL, and BPA |
| RAM role has GetObject yet gets 403 | Bucket Policy Deny, Control Policy boundary, session policy, or access point policy | Evaluate effective permissions across all layers |
| Cannot set ACL to public-read | Account/bucket Block Public Access is ON | **Expected protective behavior**; do not disable BPA to clear the error |
| Private bucket yet one file opens anonymously | Public Object ACL or public Bucket Policy; BPA is OFF | Run GetObjectAcl, GetBucketPolicyStatus, anonymous test |
| GetBucketPolicyStatus shows IsPublic=false yet file is exposed | Check inspects bucket policy only; Object ACL may be public | Inspect Object ACL and BPA status |
| BPA is ON yet app with signed URL still downloads | Valid signed requests are not anonymous/public grants | To block signed requests, update RAM/Bucket Policy or revoke credentials |
| Internal API gets 403 after adding VPC Deny | Wrong SourceVpc/SourceIp condition, traffic routing via public/NAT | Check endpoint, actual source path, and policy conditions |
| Only one partner gets 403 | Wrong Principal UID/role, account policy, or expired STS | Verify caller identity, request ID, and role assumption |
| Browser shows CORS error while backend succeeds | CORS missing origin/method/header; OSS auth may be fine | Inspect `OPTIONS` preflight, CORS rules, and signed request separately |
| Previously working public read suddenly fails | Account/bucket BPA was just enabled | Confirm whether public policy is approved; don't blindly disable BPA |

**Never "solve" a 403 by switching a bucket to public-read-write.** Pinpoint the exact **principal, action, resource, policy match, signature, network path, and timestamp** causing the denial.

## 12. Monitoring, Auditing, and Cost

| Source | What to Observe | Risks Detected |
| --- | --- | --- |
| **OSS Console / APIs** | Bucket ACL, Object ACL, Bucket Policy, account/bucket BPA | Public exposure and configuration drift |
| **GetBucketPolicyStatus** | Bucket Policy `IsPublic` flag | Public Allow rules |
| **ActionTrail** | Who modified ACLs, policies, BPA, Access Points, RAM | Unauthorized configuration changes |
| **OSS access logs / real-time logs** | Timestamp, source, object key, request, status, bytes | Abnormal downloads, anonymous hits |
| **CloudMonitor / Cost Management** | Request counts, outbound Internet traffic, storage growth | DDoS/hotlinking bill spikes, unexpected uploads |
| **Resource Directory control policy** | Account/folder permission boundaries | Member accounts disabling defenses |
| **Application logs** | Which user/tenant accessed which object, who received links | Business-layer authorization flaws |

**The cost of an exposed public bucket** extends beyond breached data: it can spike **GET/PUT requests, outbound Internet transfer, storage, CDN cache misses, and logging**. Attackers can repeatedly download large files or upload junk if ACLs are too open. Set **budgets and alerts per bucket/account**, isolating public and private workloads for clean billing analysis.

**Logs are sensitive data too:** access logs can reveal object keys, IP addresses, and request metadata. Restrict log read permissions, set retention windows, and never paste complete **signed presigned URLs** into dashboards or chat.

## 13. Lab: Configuring and Verifying a Private Bucket

**Scenario:** `orders-api` in Singapore stores customer PDF invoices. Bucket **orders-private-demo** must allow **no anonymous read/write**, while the ECS/ACK backend can write and fetch authorized objects. Users download invoices via presigned URLs **expiring after 5 minutes**.

**Safety rules:** practice only in **your own lab account and bucket** using non-sensitive test files; never flip production buckets to `public-read`/`public-read-write` for experiments.

### Part A — Permission Design

1. Create a private bucket with Block Public Access enabled.
2. Create a backend RAM role granting only **oss:GetObject** and **oss:PutObject** under prefix **invoices/**; omit PutBucketAcl, PutObjectAcl, and DeleteBucketPublicAccessBlock.
3. Upload a test object under `invoices/` and verify Object ACL is **default/private**.
4. Answer: why is a **private Bucket ACL** insufficient if an Object ACL gets set to **public-read** while BPA is off?
5. Author a Bucket Policy allowing a specific partner principal to read **reports/partner-a/** only; omit `ListObjects` unless listing is needed.

### Part B — Verification

| Test | How to Verify | Expected Result |
| --- | --- | --- |
| Bucket ACL | `ossutil get-bucket-acl` | `private` |
| Block Public Access | `ossutil get-bucket-public-access-block` | `BlockPublicAccess=true` |
| Policy public status | `ossutil get-bucket-policy-status` | `IsPublic=false` when policy grants no public access |
| Test Object ACL | `ossutil get-object-acl` | `default`/`private` |
| Anonymous GET | `curl` unsigned test object URL | `403` or denied per configuration |
| Backend signed GetObject | SDK with proper RAM role | Succeeds |
| Backend modifying Bucket ACL | Using lab role scope without making live writes if policy-only check | Denied by design |
| Customer presigned URL | Backend issues short-lived V4 URL after auth | Succeeds before expiry; rejected after expiry |
| Partner outside prefix | SDK with partner principal targeting another object | `AccessDenied` |

### Part C — Simulated Incident Review (Without Making Anything Public)

A teammate proposes this policy:

~~~json
{
  "Effect": "Allow",
  "Principal": "*",
  "Action": "oss:GetObject",
  "Resource": "acs:oss:*:1234567890123456:orders-private-demo/*"
}
~~~

1. Explain why a **private Bucket ACL cannot stop** this anonymous Allow when BPA is OFF.
2. If BPA is ON, can anonymous requests download objects? What happens if someone turns BPA OFF three months later?
3. Write a replacement policy using a **specific Principal + prefix**.
4. List three audit checks to run after the fix: verify **`IsPublic`**, test anonymous access, and inspect **ActionTrail**.
5. Explain why you must **delete the underlying public policy**, not just turn on BPA.

## 14. Self-Assessment Exercises

### Scenario 1 — Object ACL Overrides Bucket ACL

Bucket **media-private** has Bucket ACL `private` and BPA OFF. An upload SDK attaches **`public-read`** Object ACL during upload.

- Can anonymous users read that object? Why?
- What changes if BPA is turned ON?
- What can happen if BPA is turned OFF a month later without fixing the ACL?
- Which RAM permissions should be restricted to reduce recurrence?

**Hint:** Object ACL takes precedence over Bucket ACL; BPA blocks existing anonymous access but does not delete the Object ACL. Restrict `PutObjectAcl` on application roles.

### Scenario 2 — Explicit Deny

A backend role has a RAM Policy allowing **oss:GetObject** on the `invoices` prefix, while a Bucket Policy has a **Deny** on that role whenever requests do not originate from a designated VPC.

- Can the role run `GetObject` from a machine outside the VPC?
- If a validly signed request routes through a public endpoint or NAT, will the `SourceVpc` condition still match?
- Which fields should you inspect before modifying the Deny?

**Hint:** Matching Deny beats Allow. Never "fix" by granting `OSSFullAccess`; inspect exact **Caller, Action, Resource, Condition, and network path**.

### Scenario 3 — Sharing an Invoice with a Customer

A customer needs a one-time invoice download; the API has authenticated the user while keeping the bucket private.

- Choose `public-read`, STS, or a presigned URL?
- Does a 5-minute TTL prevent the link from being used by someone else if leaked within those 5 minutes?
- If signed using STS credentials, what limits the effective lifetime of the URL?
- Why must the business API still check whether the user is allowed to view the invoice?

**Hint:** Short-lived V4 presigned URLs fit single-object downloads; they are bearer links, requiring authorization before issuance and leak protection.

### Scenario 4 — Public Website and Sensitive Data in One Account

The frontend team wants public CDN assets; finance wants invoices kept private. Account-level BPA is ON.

- Why can't you simply turn BPA OFF on the public bucket to bypass the account-level setting?
- How should buckets/accounts be separated?
- What cost and monitoring controls are needed if public CDN/OSS is opened?
- Why don't Referer and CORS solve invoice access control?

**Hint:** Require formal account/bucket boundaries and security-reviewed exceptions; never disable account-wide protection merely to publish static assets.

## 15. Final Operational Checklist

- [ ] Bucket ACL is **private** for internal data.
- [ ] Object ACL is **private/default**; no unapproved public objects exist.
- [ ] Bucket Policy contains no **Allow `Principal="*"`** outside formally approved public workloads.
- [ ] `GetBucketPolicyStatus` checked, yet **never used alone** to declare a bucket safe.
- [ ] Block Public Access ON at appropriate account/bucket levels; permission to disable is tightly restricted.
- [ ] Runtime roles are denied **PutBucketAcl/PutObjectAcl** unless explicitly required.
- [ ] IAM/RAM policies enforce least-privilege principals, prefixes, and actions; no long-lived AccessKeys.
- [ ] Short-lived, tightly scoped presigned URLs/STS used for private sharing; signatures/tokens never logged.
- [ ] CORS, Referer, and CDN never mistaken for authentication.
- [ ] Anonymous and signed tests validated on lab objects; audit logs and budget alerts active.
- [ ] Versioning/backups and restore capability aligned with RPO/RTO targets.
- [ ] Public-exposure response runbook documented, covering **enabling BPA + deleting root public permissions**.

## 16. Official Alibaba Cloud Documentation

The links below reflect OSS documentation updated through **November 2026**; verify against your exact Region, bucket type, and live API permissions before applying:

- [OSS — Overview of permissions and access control](https://www.alibabacloud.com/help/en/oss/user-guide/permissions-and-access-control-overview) — choosing between ACLs, RAM policies, bucket policies, access points, control policies, and Block Public Access.
- [OSS — Authorization process](https://www.alibabacloud.com/help/en/oss/user-guide/authentication) — signed/anonymous requests, deny-first evaluation, and evaluation layers.
- [OSS — Bucket ACL](https://www.alibabacloud.com/help/en/oss/user-guide/oss-bucket-acl) — private, public-read, public-read-write, bucket creation.
- [OSS — Object ACL](https://www.alibabacloud.com/help/en/oss/user-guide/object-acl) — default and object-level overrides.
- [OSS — Bucket Policy](https://www.alibabacloud.com/help/en/oss/user-guide/oss-bucket-policy/) — JSON schema, Principal, Condition, SourceIp/SourceVpc, Deny scenarios.
- [OSS — RAM Policy](https://www.alibabacloud.com/help/en/oss/user-guide/ram-policy/) — identity-based permissions and resolving conflicts with Bucket Policies.
- [OSS — Block Public Access](https://www.alibabacloud.com/help/en/oss/user-guide/block-public-access) — mechanics, precedence hierarchy, and warnings about lingering legacy public grants.
- [OSS API — GetBucketPolicyStatus](https://www.alibabacloud.com/help/en/oss/developer-reference/getbucketpolicystatus) and [ossutil get-bucket-policy-status](https://www.alibabacloud.com/help/en/oss/developer-reference/get-bucket-policy-status) — checking `IsPublic`.
- [ossutil 2.0 — get-bucket-public-access-block](https://www.alibabacloud.com/help/en/oss/developer-reference/get-bucket-public-access-block) and [get-bucket-acl](https://www.alibabacloud.com/help/en/oss/developer-reference/get-bucket-acl) — auditing configuration.
- [OSS — STS temporary credentials](https://www.alibabacloud.com/help/en/oss/developer-reference/use-temporary-access-credentials-provided-by-sts-to-access-oss) — issuing temporary access.
- [OSS — Presigned URLs for upload](https://www.alibabacloud.com/help/en/oss/user-guide/upload-files-using-presigned-urls) — sharing permissions via signed URLs, expirations, and signature constraints.
- [OSS — Create a bucket](https://www.alibabacloud.com/help/en/oss/user-guide/create-a-bucket-4) — ACL/BPA defaults, encryption, versioning, logs, and backups.
