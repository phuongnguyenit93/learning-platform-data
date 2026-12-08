# CORS and Direct Browser Uploads to Alibaba Cloud OSS

## 1. Problem Statement: Uploading Files to OSS Without Routing Bytes Through Spring Boot

In a learning platform backed by **Alibaba Cloud Object Storage Service (OSS)**, students submit PDF assignments, images, or videos while instructors upload courseware to the library. A traditional design sends files from the browser to a **Spring Boot** API on ECS, where Java reads the file and uploads it again to OSS:

~~~mermaid
flowchart LR
    B["Browser"] -->|"Uploads entire file"| API["Spring Boot / ECS"]
    API -->|"Uploads file a second time"| OSS["OSS Bucket"]
~~~

This passes data through the application server twice, consuming bandwidth, memory/buffers, and connections. Uploading a large video can tie up requests, cause timeouts, raise costs, or degrade course-serving APIs.

With **browser direct upload**, Spring Boot **still verifies identity and submission permissions**, yet issues only a time- and scope-limited upload capability. File bytes travel **directly from the browser to OSS**:

~~~mermaid
sequenceDiagram
    participant U as Student / Browser
    participant API as Spring Boot API
    participant STS as STS / OSS signing service
    participant OSS as OSS Bucket
    U->>API: Request upload permission (filename, type, size)
    API->>API: Authenticate and check course permissions
    API->>STS: Generate scoped credentials/signature
    STS-->>API: Credentials / policy / signed URL
    API-->>U: Short-lived upload ticket
    U->>OSS: OPTIONS preflight if needed
    OSS-->>U: Appropriate CORS headers
    U->>OSS: PUT / POST / SDK multipart upload
    OSS-->>U: Upload response
    U->>API: Notify upload sent (object key)
    API->>OSS: Verify object using server permissions
    API-->>U: Confirmed or pending moderation status
~~~

This lesson belongs to the **Object Storage Service** chapter of the **CLOUD_PROVIDERS_ALIBABA** module, connecting RAM, STS, VPC, ECS, Spring Boot, security, monitoring, and cost. The goal is to understand **CORS**, pick the right direct upload method, build a **secure short-lived authorization flow**, and operate it at scale.

After this lesson, learners will be able to:

1. Explain **same-origin policy, OPTIONS preflight**, and the fields of an OSS CORS rule.
2. Distinguish **CORS**, **RAM/STS authorization**, **bucket policies**, **signatures**, and **TLS**.
3. Compare **presigned PUT URLs**, **POST form policies**, and **STS + OSS Browser.js SDK**.
4. Design a Spring Boot API issuing upload tickets without long-lived AccessKeys.
5. Restrict students to exact prefixes, enforce file limits, and verify upload outcomes.
6. Troubleshoot CORS, signature, HTTP method, endpoint, and multipart upload errors.
7. Monitor performance, request counts, storage, traffic, costs, and abuse prevention.

## 2. What Is CORS? Why Do Browsers Enforce It?

### 2.1. Same-Origin Policy

An **origin** is defined by the tuple **scheme + hostname + port**. Browsers enforce the **same-origin policy** to restrict JavaScript from reading responses from a different origin unless the target service permits it via **Cross-Origin Resource Sharing (CORS)**.

| Page Loaded | Target Resource Called | Cross-Origin? | Reason |
| --- | --- | --- | --- |
| `https://app.example.com` | `https://app.example.com/api/uploads` | No | Same scheme/host/port |
| `https://app.example.com` | `https://api.example.com/uploads` | Yes | Different subdomain |
| `https://app.example.com` | `http://app.example.com/uploads` | Yes | Different scheme |
| `https://app.example.com` | `https://app.example.com:8443/uploads` | Yes | Different port |
| `https://app.example.com` | `https://learning-uploads.oss-cn-hangzhou.aliyuncs.com/file.pdf` | Yes | OSS domain differs from frontend domain |

In browser direct uploads, a page at **`https://app.example.com`** calls the **OSS endpoint**, making the request cross-origin.

**CORS is not a firewall, not IAM, and does not prove the caller is a logged-in student.** `curl`, backend apps, server-side SDKs, or custom HTTP clients send requests without enforcing browser CORS restrictions. Even if a CORS rule allows only one website, anyone holding valid credentials can still call the API from non-browser clients if RAM and OSS permit it.

### 2.2. Simple Requests vs. Preflight

Certain CORS requests qualify as **simple requests** and skip the preflight check—for example, GET/HEAD or POST with standard-safelisted Content-Types and no non-safelisted custom headers.

The following requests typically trigger a **preflight**:

- `PUT` to OSS, even for tiny files.
- `POST` with a Content-Type outside the simple-request safelist.
- Requests carrying headers such as `Authorization` or `x-oss-*`.
- Requests from the OSS Browser SDK carrying signatures and metadata headers outside the CORS-safelisted set.

The browser sends an `OPTIONS` request first, describing the **intended main request**:

~~~http
OPTIONS /assignments/student-42/report.pdf HTTP/1.1
Host: learning-uploads.oss-cn-hangzhou.aliyuncs.com
Origin: https://app.example.com
Access-Control-Request-Method: PUT
Access-Control-Request-Headers: content-type,x-oss-meta-upload-id
~~~

OSS matches the origin, method, and request headers against the **bucket's** CORS rules. When matched, the response can include:

~~~http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Methods: PUT,POST
Access-Control-Allow-Headers: content-type,x-oss-meta-upload-id
Access-Control-Max-Age: 600
Vary: Origin
~~~

These headers are **illustrative examples**, not guaranteed verbatim across every OSS version. Based on the preflight response, the browser decides whether to send the actual request.

### 2.3. CORS Rules Do Not Include OPTIONS in Allowed Methods

When configuring OSS bucket CORS, **Allowed Methods** lists the methods for actual requests—such as **GET, PUT, POST, DELETE, HEAD**. You do not manually add **OPTIONS** as a business method here; OSS handles `OPTIONS` preflights automatically per rule.

If the actual request uses `PUT` while the rule only permits `POST`, preflight rejects `PUT`. If the rule permits `PUT` without allowing the required `content-type` header, preflight also fails.

### 2.4. How CORS Behaves on Upload Success or Failure

- **Preflight fails:** the browser normally **never sends** the actual PUT/POST. Developer Tools logs "blocked by CORS policy."
- **Preflight succeeds yet OSS returns 403:** the request reached OSS and was rejected by signature, permissions, policy, or other rules. If the error response lacks matching CORS headers, the browser may display a CORS error that masks the underlying 403.
- **Upload succeeds yet JavaScript cannot read ETag:** likely because **Exposed Headers** omits that header.
- **CORS allows the origin yet credentials expired:** the upload still fails; CORS never makes an expired signature or STS token valid.

When troubleshooting, inspect **`OPTIONS`** and **`PUT/POST`** separately—checking HTTP status, response headers, OSS request ID, and audit logs.

## 3. Configuring CORS Rules on an OSS Bucket

### 3.1. Key Fields

| OSS CORS Field | Meaning | Production Example |
| --- | --- | --- |
| **Origin** | Website allowed to call from browsers | `https://app.example.com` |
| **Allowed Methods** | Actual HTTP methods | `PUT`, `POST`; `GET`/`HEAD` only if used |
| **Allowed Headers** | Request headers permitted in preflight | `content-type`, `x-oss-*`; expand only as needed |
| **Exposed Headers** | Response headers readable by JavaScript | `ETag`, `x-oss-request-id` |
| **Cache Timeout (Seconds)** | How long browsers cache preflight results | `600` seconds as a baseline value |
| **Vary: Origin** | Separates intermediate caches by Origin when needed | Enable when using multiple origins or wildcards |

Values in this table are **sample settings**, not fixed defaults. Exact settings depend on endpoints, SDK headers, and frontend architecture.

### 3.2. Creating a Rule via Console

Reference workflow in the OSS Console:

1. Go to **OSS Console → Buckets** and select the target bucket and region.
2. Open **Content Security → CORS** (or the equivalent CORS section in the current UI).
3. Click **Create Rule**.
4. Set Origin to `https://app.example.com`—avoid `*` when private uploads shouldn't allow every website.
5. Select **PUT** for presigned PUT, **POST** for form uploads, or both if actually used.
6. Set Allowed Headers to match what `fetch`, HTML forms, or the Browser SDK send; prefer explicit declarations in production where feasible.
7. Set Exposed Headers such as `ETag` and `x-oss-request-id` so JavaScript can capture results and diagnostics.
8. Set Cache Timeout per performance needs and config agility.
9. Enable **Vary: Origin** when allowing multiple websites or wildcards.
10. Save, test directly in the browser, and verify the `OPTIONS` result.

**OSS evaluates CORS rules in order and applies the first matching rule.** A broad rule placed ahead of a narrow rule can alter matching behavior. Review rule ordering, not merely whether a rule exists.

### 3.3. Descriptive Configuration Example

~~~yaml
# Readable illustration, NOT an API payload accepted by OSS.
ossBucketCors:
  - origin: "https://app.example.com"
    allowedMethods:
      - PUT
      - POST
    allowedHeaders:
      - "content-type"
      - "x-oss-*"
    exposedHeaders:
      - "ETag"
      - "x-oss-request-id"
    maxAgeSeconds: 600
    varyOrigin: true
~~~

If the OSS Browser SDK sends additional headers, update the list based on actual **`Access-Control-Request-Headers`** observed during preflight. Alibaba Cloud docs sometimes show Allowed Headers = **`*`** when SDK headers are numerous or hard to predict; however, for strict environments, restrict methods and headers to actual usage rather than defaulting to wildcards.

### 3.4. Why Avoid Origin = *?

If every website passes CORS, JavaScript on an unrelated domain can access matching responses whenever it holds a valid URL or credential. That **does not directly grant** OSS write permissions, yet removes a useful browser boundary unnecessarily.

Across multiple environments:

- `https://app.example.com`: production.
- `https://staging.example.com`: staging.
- `http://localhost:5173`: developer workstations, only when explicitly approved.
- Avoid overly broad `http://localhost:*` or `https://*.example.com`, which may include untrusted subdomains.

You can define separate rules per origin or list multiple origins as supported by OSS. Especially with wildcards or multiple origins, enable **Vary: Origin** when intermediate caches exist so one origin's CORS headers are never cached and served to another origin.

### 3.5. CORS Behind CDN or Custom Domains

If the frontend calls **OSS via a CDN domain** instead of the bucket endpoint directly, the CDN may handle requests first. CORS may be configured at CDN or OSS per product capabilities, provided responses never emit **duplicate conflicting `Access-Control-Allow-Origin` headers** or wrong cached headers.

**Upload** paths should target the OSS endpoint or a supported custom upload domain rather than assuming a static-delivery CDN domain suits PUT/POST. With custom domains, verify DNS CNAME, TLS certificates, endpoints, and `Host` signing behavior.

## 4. Three Ways to Authorize Direct Browser Uploads

OSS Browser.js SDK documentation updated in 2026 outlines **three main approaches**:

| Approach | What the Browser Does | What the Server Issues | Multipart/Resume? | Best Fit |
| --- | --- | --- | --- | --- |
| **Presigned PUT URL** | `fetch(url, {method: "PUT", body: file})` | Presigned URL for one object and signed headers | Does not support multipart via a single PutObject URL | Images, PDFs, small/medium files, simple flows |
| **POST policy + form upload** | Submits **FormData**/HTML form with policy and signature | Signature, policy restricting prefix, size, type, expiry | No; PostObject/form upload has a size cap | Forms needing strict upfront constraints |
| **STS credentials + Browser.js SDK** | SDK signs requests using temporary credentials | Temporary STS AccessKey ID, Secret, Security Token, and scope | Supports multipart/resumable uploads | Huge files, videos, interrupted transfers, multi-request flows |

All three require the backend to **authenticate and authorize before issuing credentials or tickets**; primary credentials (where used) stay on the server and are never shipped in client HTML/JavaScript.

**Important limit note:** per OSS documentation dated September 23, 2026, **form upload/PostObject does not support multipart/resumable uploads and caps objects at 5 GB**. For huge videos or flaky networks, consider Browser.js SDK multipart or a dedicated per-part signed multipart flow.

### 4.1. Quick Selection Guide

- **One-shot profile avatar:** presigned PUT URL with server-generated unique key, short expiry, and post-upload verification.
- **PDF assignment needing upfront size cap in upload policy:** POST form with **`content-length-range`** and prefix conditions.
- **Multi-GB video needing resume, progress, and concurrency:** tightly scoped STS credentials + OSS Browser.js multipart/resumable uploader.
- **Non-browser clients:** CORS rarely applies; still verify RAM, signatures, TLS, and endpoints.
- **Highly sensitive workflows:** add antivirus/quarantine, assignment-deadline checks, overwrite protection, and server-side validation.

## 5. Security Architecture: Never Ship Long-Lived AccessKeys to Browsers

### 5.1. Identities in the Model

| Identity | Where It Lives | Responsibility |
| --- | --- | --- |
| Logged-in student | App session / JWT | Determines which assignments the user may submit |
| Spring Boot backend | ECS/ACK or server runtime | Verifies permissions, issues tickets, validates objects |
| Backend instance RAM role | Alibaba Cloud runtime | Calls STS/OSS under approved permissions; avoids static AccessKeys |
| Upload RAM role / STS session | Browser receives temporary creds if using STS | Touches OSS strictly within granted prefix/actions |
| Presigned URL or POST signature | Browser receives via authenticated API | Temporarily authorizes a signed operation and conditions |
| OSS bucket policy / ACL | OSS | Enforces principal, action, resource, and related conditions |

CORS governs **browser JavaScript behavior**, whereas RAM/bucket policies and signatures enforce **actual API authorization**.

### 5.2. Partitioning Object Keys by User/Assignment

Example bucket **`learning-uploads-private`** key layout:

~~~text
assignments/
  course-101/
    student-42/
      9b7d4f2e-20261129-report.pdf
  course-102/
    student-88/
      ab09df52-project.zip
~~~

Object keys must be **generated by the server**, never trusting raw paths sent by browsers. A student must never edit `student-42` to `student-88` and get a valid signature. The server verifies the authenticated student's enrollment and assignment access, then constructs keys using **verified IDs + random nonce/UUID**.

Never put card numbers, emails, tokens, or PII in object keys, because keys surface in logs, signed URLs, and audits.

### 5.3. Least-Privilege RAM Policy Example

This **limits permissions for a single upload session's role**; never share one broad role across all students unless a per-session policy further restricts each caller:

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": ["oss:PutObject"],
      "Resource": [
        "acs:oss:*:*:learning-uploads-private/assignments/course-101/student-42/*"
      ]
    }
  ]
}
~~~

In STS flows, combine a **base role permission policy** as an upper bound with a **session policy** narrowing scope to each student/prefix. For multipart uploads, include the additional **OSS API actions** required for initiate/upload/complete/abort/list parts per SDK and business needs—never assume `oss:PutObject` alone covers everything.

**Never grant:** `oss:*`, `oss:DeleteObject`, `oss:ListBuckets`, or `AdministratorAccess` to browsers merely uploading assignments.

### 5.4. Mandatory Backend Controls

Before issuing an upload ticket:

1. Authenticate session/JWT; enforce CSRF protection on state-changing cookie/session endpoints.
2. Verify write permission for the assignment and submission deadline.
3. Enforce rate limits (uploads per user/course/minute) and total storage quotas.
4. Sanitize display filenames and validate extensions, expected MIME types, and declared sizes.
5. Generate a fresh object key server-side; ignore client-proposed keys.
6. Set a short expiry (e.g., a few minutes suited to user connectivity).
7. To enforce size caps **at the OSS layer**, consider POST Policy with **`content-length-range`**. With presigned PUT, **do not assume** a client-declared `size` causes OSS to block oversized payloads automatically.
8. Save a **PENDING** upload record bound to principal and object key, never logging signed URLs or STS tokens.
9. Post-upload, query OSS directly to confirm the object before marking **VERIFIED/READY**, running malware/metadata checks as needed.

A signed URL acts as a **bearer capability**: anyone holding it before expiration can exercise its exact permissions. Keep URLs out of logs, referrers, tickets, analytics, and public responses.

## 6. Option A: Presigned PUT URL

### 6.1. Basic Flow

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant S as Spring Boot
    participant OSS as OSS
    B->>S: POST /api/uploads/presign
    Note over B,S: Valid login session, file metadata
    S->>S: Check permission, build object key, sign PUT
    S-->>B: putUrl, objectKey, contentType, expiresAt
    B->>OSS: OPTIONS preflight PUT
    OSS-->>B: CORS response
    B->>OSS: PUT raw file bytes + signed headers
    OSS-->>B: 200/204 or defined response
    B->>S: POST /api/uploads/complete
    S->>OSS: HEAD object / check size, metadata
    OSS-->>S: Object metadata
    S-->>B: Upload verified or pending scan
~~~

Here, the backend **transfers zero file bytes**, acting solely as ticket issuer and post-upload verifier.

### 6.2. Illustrative API Contract

Request from frontend to Spring Boot (JSON, no file bytes):

~~~http
POST /api/uploads/presign HTTP/1.1
Host: api.example.com
Content-Type: application/json
Authorization: Bearer <app-session-token>

{
  "assignmentId": "assignment-101",
  "filename": "bai-tap.pdf",
  "contentType": "application/pdf",
  "sizeBytes": 204800
}
~~~

Backend response:

~~~json
{
  "uploadId": "upl_91d2f0",
  "method": "PUT",
  "putUrl": "https://<bucket-endpoint>/<object-key>?<signed-query>",
  "objectKey": "assignments/course-101/student-42/uuid.pdf",
  "contentType": "application/pdf",
  "expiresAt": "2026-11-29T08:05:00Z"
}
~~~

URL fields use **placeholders**, not live links. The server never returns an AccessKey Secret; signatures are computed server-side using OSS V4 signing.

### 6.3. Browser JavaScript Upload via fetch

~~~javascript
async function uploadAssignment(file, assignmentId) {
  if (!file) throw new Error("No file selected");

  // Backend must authenticate, check permissions, and supply server-created objectKey.
  const ticketResponse = await fetch("/api/uploads/presign", {
    method: "POST",
    credentials: "same-origin",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      assignmentId: assignmentId,
      filename: file.name,
      contentType: file.type || "application/octet-stream",
      sizeBytes: file.size
    })
  });

  if (!ticketResponse.ok) {
    throw new Error("Upload permission denied");
  }

  const ticket = await ticketResponse.json();

  // PUT sends raw bytes; DO NOT send FormData for presigned PutObject.
  // Content-Type must match the header signed by the backend (if signed).
  const ossResponse = await fetch(ticket.putUrl, {
    method: "PUT",
    headers: { "Content-Type": ticket.contentType },
    body: file
  });

  if (!ossResponse.ok) {
    throw new Error("OSS upload failed: " + ossResponse.status);
  }

  // Never transition to READY solely on the browser's word.
  const completeResponse = await fetch("/api/uploads/complete", {
    method: "POST",
    credentials: "same-origin",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ uploadId: ticket.uploadId })
  });

  if (!completeResponse.ok) {
    throw new Error("Upload finished but backend could not verify");
  }

  return await completeResponse.json();
}
~~~

If your API relies on cookie auth requiring CSRF tokens, attach the CSRF token per your security framework. This snippet illustrates flow only, omitting HTML forms, progress bars, retries, and UI rendering.

### 6.4. Java/Spring Boot: Signing Belongs on the Server

The snippet below is an **illustrative controller skeleton**, not a standalone compilable project; `UploadTicketService` must integrate the OSS SDK, app identity, authorization, and upload record persistence:

~~~java
@RestController
@RequestMapping("/api/uploads")
public class UploadTicketController {
    private final UploadTicketService uploadTicketService;

    public UploadTicketController(UploadTicketService uploadTicketService) {
        this.uploadTicketService = uploadTicketService;
    }

    @PostMapping("/presign")
    public UploadTicket presign(Principal principal,
                               @RequestBody UploadIntent request) {
        // Service must verify principal can submit to this assignment.
        // Service generates objectKey + expiry; never trusts client-supplied keys.
        // Then uses OSS SDK to sign PUT request with Signature V4.
        return uploadTicketService.authorizeAndSign(principal, request);
    }

    // Illustrative contract; records require a compatible Java version.
    public record UploadIntent(String assignmentId,
                               String filename,
                               String contentType,
                               long sizeBytes) {}

    public record UploadTicket(String uploadId,
                               String putUrl,
                               String objectKey,
                               String contentType,
                               Instant expiresAt) {}
}
~~~

Inside the signing service:

1. Use a compatible **OSS Java SDK** and runtime **credentials provider** (preferring ECS RAM role/STS).
2. Target the exact region/bucket and build `GeneratePresignedUrlRequest` with **`HttpMethod.PUT`** (or current equivalent).
3. Use **Signature V4 (`OSS4-HMAC-SHA256`)** per current guidance; never hand-roll HMAC when the SDK provides it.
4. When signing `Content-Type`, bind the **exact content type** in the request so the client sends that exact header.
5. Enforce short expiry, return URL and server-generated key, and never log the full URL.
6. Persist the PENDING upload record so verification accepts only that `uploadId`'s exact object key.

**Important:** a signed PUT URL is not a form POST. Never pass **`FormData`** as the body of a presigned PUT, or OSS stores `multipart/form-data` boundaries inside the file itself.

### 6.5. Why Does SignatureDoesNotMatch Happen So Often?

Signatures depend on HTTP method, Host/endpoint, canonical URI, query parameters, timestamps, and **signed headers**. Common causes include:

- Backend signed `Content-Type: application/pdf`, while browser sent `application/octet-stream`.
- Backend signed an `x-oss-meta-*` header that the client omitted or altered.
- Client sent **POST** to a signed URL created for **PUT**.
- URL got decoded/re-encoded, altering the signed query string.
- Host switched to a CDN/custom domain not matching the signed Host.
- Clock skew on signing server, wrong region, signature version, or invalid temporary token.

**HTTP 403 `SignatureDoesNotMatch`** is a request/auth mismatch at OSS—**never try to "fix" it by loosening CORS**.

## 7. Option B: POST Policy and HTML Forms

### 7.1. When Is POST Policy a Good Fit?

**PostObject** fits when browsers upload a single file via **`multipart/form-data`** and the backend wants a signed policy enforcing:

- Target bucket.
- Key prefix or exact object key.
- Expiration timestamp.
- Acceptable byte size via **`content-length-range`**.
- Content type and policy-constrained form fields.
- Other OSS-supported form attributes.

Unlike presigned PUT, **POST policy explicitly enforces structural conditions** on fields—ideal for making OSS reject oversized files upfront instead of trusting client-reported `sizeBytes`.

### 7.2. Illustrative Policy JSON

~~~json
{
  "expiration": "2026-11-29T08:05:00.000Z",
  "conditions": [
    {"bucket": "learning-uploads-private"},
    ["starts-with", "$key", "assignments/course-101/student-42/"],
    ["content-length-range", 1, 10485760]
  ]
}
~~~

This allows files from **1 byte to 10 MiB** via `content-length-range`. It shows only the **pre-signing policy body**, not a full ready-to-send OSS ticket. Under **Signature V4**, additional required form fields and conditions apply (signature version, credential scope, algorithm, timestamp, and security token for STS) per signing rules. Use the official SDK/OSS guide to build all fields rather than copying legacy V1 snippets into V4 systems.

### 7.3. HTML Form Upload Using Backend-Signed Fields

Backend can return:

~~~json
{
  "host": "https://<oss-bucket-host>",
  "objectKey": "assignments/course-101/student-42/uuid.pdf",
  "formFields": {
    "key": "assignments/course-101/student-42/uuid.pdf",
    "policy": "<base64-encoded-policy>",
    "x-oss-signature-version": "OSS4-HMAC-SHA256",
    "x-oss-signature": "<signature>",
    "x-oss-credential": "<scoped-credential>",
    "x-oss-date": "<signed-date>"
  }
}
~~~

**This contract uses placeholders**, not a complete universal field list for every signature type. When signing with temporary credentials, include the version's required token field. The backend returns **exact SDK-generated fields**, and the browser leaves them unmodified.

Frontend illustration:

~~~javascript
async function uploadWithPostPolicy(file, ticket) {
  const form = new FormData();

  // Signed fields must retain exact names and values supplied by backend.
  for (const [key, value] of Object.entries(ticket.formFields)) {
    form.append(key, value);
  }

  // Append file after policy fields per PostObject requirements.
  form.append("file", file);

  const response = await fetch(ticket.host, {
    method: "POST",
    body: form
    // DO NOT manually set Content-Type: multipart/form-data here.
    // The browser must attach the multipart boundary automatically.
  });

  if (!response.ok) {
    throw new Error("POST upload failed: " + response.status);
  }

  return response;
}
~~~

Configure **CORS Allowed Methods: POST** and required headers; while simple POST forms sometimes skip preflight, **never assume form uploads never trigger preflight**, as custom headers or submission mechanics can trigger it.

### 7.4. Important Form Upload Limitations

- Per OSS docs, **PostObject/form upload caps object size at 5 GB**.
- Offers no multipart/resumable upload support.
- Policies expire; submissions past expiration are rejected.
- `starts-with` prefix checks restrict prefixes only—they **do not authenticate** users or validate course/student mappings on their own.
- A declared PDF `Content-Type` **does not guarantee safe PDF bytes**; backend verification remains mandatory.
- To prevent overwriting keys, issue unique keys or use OSS conditional controls where supported.

## 8. Option C: STS Credentials and Browser.js SDK

### 8.1. Why Does STS Fit Large Files?

**Security Token Service (STS)** lets the backend assume a RAM role and issue temporary credentials comprising:

- Temporary **AccessKey ID**.
- Temporary **AccessKey Secret**.
- **Security Token**.
- **Expiration**.

The Browser.js SDK uses these credentials to sign OSS requests while the session stays valid. For large files, the SDK supports **multipart/resumable upload**, issuing multiple requests for parts.

**Security distinction:** the STS AccessKey Secret **is sent to the browser** and remains a sensitive secret despite its short lifetime. Issue short sessions, narrow scopes, protect the STS-issuing endpoint, and defend against XSS—never treat "temporary = no protection needed."

### 8.2. STS Issuance Flow

~~~mermaid
sequenceDiagram
    participant B as OSS Browser.js SDK
    participant API as Spring Boot API
    participant STS as Security Token Service
    participant OSS as OSS
    B->>API: Request upload credentials for assignment
    API->>API: Authn, authz, quota, and object prefix
    API->>STS: AssumeRole (scoped session policy)
    STS-->>API: Temporary AK / Secret / Token / expiry
    API-->>B: STS credentials and bucket/region/prefix
    B->>OSS: Init multipart + UploadPart + Complete
    OSS-->>B: Completed object
    B->>API: Send uploadId/objectKey confirmation
    API->>OSS: HEAD / verify object
~~~

Here, the server **proxies zero file bytes** while retaining control over authorization and final object validation.

### 8.3. Scoping Each Session

Assuming a base role authorized for bucket **`learning-uploads-private`**, the backend attaches a session policy narrowing access to one student:

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "oss:PutObject"
      ],
      "Resource": [
        "acs:oss:*:*:learning-uploads-private/assignments/course-101/student-42/*"
      ]
    }
  ]
}
~~~

This illustrates a **single-upload action**. For multipart, add the exact OSS API actions invoked by the SDK per OSS docs without over-granting. A session policy **narrows** the base role's permissions; it can never expand them.

Size the STS lifetime appropriately for upload duration. For huge videos, overly short expirations break late parts; support refreshing tokens via an authenticated endpoint rather than widening permissions to "fix" token expiry errors.

### 8.4. Browser.js SDK Best Practices

- Install and configure the supported **`ali-oss`** or Alibaba Cloud Browser.js SDK version.
- Pass only temporary credentials and required bucket/region/endpoint parameters to the client.
- Use the SDK's token-refresh hooks; discard expired tokens promptly.
- Configure CORS covering every method and header the SDK actually emits.
- Never log temporary AccessKey Secrets or Security Tokens to console logs, error trackers, or persistent `localStorage`.
- Distinguish **part upload completion** from **`CompleteMultipartUpload` success**; an object is complete only after Complete succeeds.
- Clean up incomplete multipart uploads per OSS rules so stale parts do not linger.
- If using backend upload callbacks, validate callback authenticity/signatures per docs rather than trusting plain client notifications.

## 9. Multipart and Resumable Upload for Large Videos/Lectures

### 9.1. Three Multipart Stages

**Multipart upload** splits a file into parts, uploads each part, and assembles the object:

~~~mermaid
flowchart TD
    FILE["Large video file"] --> INIT["InitiateMultipartUpload -> UploadId"]
    INIT --> P1["UploadPart 1"]
    INIT --> P2["UploadPart 2"]
    INIT --> P3["UploadPart N"]
    P1 --> COMPLETE["CompleteMultipartUpload"]
    P2 --> COMPLETE
    P3 --> COMPLETE
    COMPLETE --> VERIFY["HEAD / verify object and status"]
    INIT -. "Abandoned upload" .-> ABORT["AbortMultipartUpload / lifecycle cleanup"]
~~~

This enables retrying only failed parts and resuming from checkpoints when supported by the SDK. Per-part uploads involve extra requests, permissions, and state; calling one presigned PutObject URL never turns into multipart automatically.

### 9.2. Designing Part Size and Concurrency

Factors to measure:

- File size, student uplink bandwidth, and RTT to the OSS region.
- Part count, part size, and OSS product limits; per multipart docs, non-final parts have minimum size thresholds while the last part has separate rules.
- Parallel request count: excessive concurrency saturates uplinks, spikes CPU, and increases request charges.
- Browser memory: avoid pulling multi-GB videos entirely into RAM when chunked streaming works.
- Resumability across tab refreshes and browser checkpoint storage limits.
- Temporary credential expiry mid-upload and clean token renewal.
- Storage costs of uncompleted multipart uploads: configure Abort and lifecycle cleanup.

### 9.3. When NOT to Use Multipart

A 300 KiB avatar is far simpler via presigned PUT. Multipart adds initiation/completion overhead, extra requests, and state tracking; adopt it only when file size or network instability clearly justifies it.

## 10. Verifying Uploads: Never Trust Client Success Claims

### 10.1. Two Distinct States

An HTTP success response from OSS confirms **OSS accepted the upload API call**. It is **not enough** to confirm:

- The uploader was still authorized for that assignment at evaluation time.
- The bytes represent a valid PDF/video free of malware.
- The object matches expected size, true MIME type, and checksum.
- The file is complete and safe for instructors to download.
- Database metadata aligns with the stored object key.

The backend should track states such as:

~~~text
PENDING       -> upload ticket issued
UPLOADING     -> client uploading (advisory status)
UPLOADED      -> client reported completion, unverified by server
VERIFYING     -> server HEADing object / checking metadata
QUARANTINED   -> awaiting scan / moderation
READY         -> verified, safe to expose in app
REJECTED      -> invalid file type, content, or permission
EXPIRED       -> ticket expired without valid upload
~~~

### 10.2. Server-Side Verification

When the browser calls **`POST /api/uploads/complete`** with **`uploadId`**:

1. Spring Boot loads the PENDING record and authenticates the user/session.
2. Uses the **server-recorded `objectKey`**—never an arbitrary key supplied by the client.
3. Calls **HEAD object** in OSS with server credentials to confirm existence.
4. Verifies size, trusted Content-Type/metadata, and version/ETag as appropriate.
5. For sensitive files, routes through **malware scanning**, MIME sniffing, content inspection, and moderation rules.
6. Marks `READY` once checks pass; otherwise quarantines and purges/revokes per policy.
7. Associates the file with the assignment/tenant in the DB only after validation succeeds.

**Never assume ETag equals whole-file MD5.** With multipart uploads, server-side encryption, or API variants, ETag may not be a simple MD5. For integrity guarantees, rely on OSS-supported checksums/metadata and dedicated validation.

### 10.3. Preventing Overwrites and "Confused Deputy" Bugs

An unexpired PUT URL can be reused to **overwrite the signed object key** depending on request conditions. Generate a **unique random object key per ticket**, and never sign PUT URLs for keys currently served publicly.

Never let users dictate the bucket, endpoint, Key Prefix, or Role ARN signed by the backend. That creates a **confused deputy** vulnerability where a privileged backend signs writes into unintended resources.

## 11. Testing CORS and Uploads with Developer Tools and curl

### 11.1. Testing Preflight via CLI

With a real OSS bucket/endpoint, simulate **`OPTIONS`**:

~~~bash
# Purely illustrative URL; replace with your real bucket endpoint and object key.
OSS_OBJECT_URL="https://learning-uploads.oss-cn-hangzhou.aliyuncs.com/assignments/test.txt"

curl -i -X OPTIONS "$OSS_OBJECT_URL" \
  -H "Origin: https://app.example.com" \
  -H "Access-Control-Request-Method: PUT" \
  -H "Access-Control-Request-Headers: content-type,x-oss-meta-upload-id"
~~~

Check whether the response returns matching **`Access-Control-Allow-Origin`**, **`Allow-Methods`**, and **`Allow-Headers`**. If a rule exists yet fails, check **rule order**, cached preflights, exact endpoint, and wildcards.

**curl does not enforce CORS like a browser**; this command merely shows OSS's CORS response headers. Always validate end-to-end in Browser Developer Tools.

### 11.2. Testing Signed PUT Uploads via curl

When the backend issues a real test presigned URL usable on your test host:

~~~bash
# Run only with a URL issued specifically for a test environment.
# Never paste real presigned URLs into tickets or public logs.
curl --fail-with-body -X PUT \
  -H "Content-Type: application/pdf" \
  --upload-file "./sample.pdf" \
  "<PRESIGNED_PUT_URL>"
~~~

**Note:** `--fail-with-body` requires a supporting curl version. `Content-Type` must match the signed header value if included in the signature. Even if unsigned, follow exact OSS/SDK/URL requirements rather than adding arbitrary headers.

### 11.3. What to Inspect in the Network Tab

When the browser reports a "CORS error," check:

1. Was an `OPTIONS` request sent?
2. What **Origin** did it send? Does **scheme/host/port** match the rule?
3. Was **`Access-Control-Request-Method`** PUT or POST?
4. Which headers appeared in **`Access-Control-Request-Headers`**?
5. What status and CORS headers came back on `OPTIONS`?
6. If preflight passed, was the actual PUT/POST sent?
7. Did PUT/POST return 403, 405, 404, 413, or 5xx?
8. Does the response include **`x-oss-request-id`** for investigation?
9. Did the backend ticket expire, or mismatch method/objectKey?
10. Did any CDN, proxy, custom domain, or redirect alter Host or headers?

### 11.4. Positive and Negative Test Matrix

| Scenario | Condition | Expected Result |
| --- | --- | --- |
| Authorized site uploads PUT | Exact Origin, unexpired ticket | `OPTIONS` and `PUT` succeed |
| Non-whitelisted site | Origin mismatch | Blocked by browser CORS |
| Wrong method | POST sent to presigned PUT | Rejected; don't "fix" by allowing all methods |
| Mismatched signed Content-Type | Backend signed PDF, client sends octet-stream | Signature error when header is signed |
| Expired URL | Sent past `expiresAt` | Rejected by OSS |
| Key outside prefix | Properly scoped STS/session policy | `AccessDenied` |
| User A requests URL for student B | Backend resource authorization | Ticket issuance denied |
| File exceeds POST policy cap | `content-length-range` smaller than file | Rejected by OSS |
| Frontend cannot read ETag | Missing Exposed Header | Upload may succeed while JS fails to read ETag |
| Upload succeeds yet scan fails | File fails validation | Never transitions to READY |
| Abandoned multipart upload | No Complete/Abort | Cleaned via lifecycle and runbook |
| Accessed via curl | Non-browser client | CORS does not replace RAM/signatures |

Never test malware, overwrites, deletions, or heavy load on real student documents. Use authorized test buckets and accounts.

## 12. Common Errors and How to Tell Them Apart

### 12.1. Troubleshooting Table

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| "No Access-Control-Allow-Origin" | Origin/method/header mismatch; proxy/CDN cache | `OPTIONS`, rule order, hostname, and CDN |
| Preflight 403 | Missing Allowed Methods/Headers or unapproved Origin | Compare `Access-Control-Request-*` with CORS rules |
| Browser reports CORS while OSS returned 403 | OSS denied auth/signature and error lacks CORS headers | Request ID and response body via safe check |
| HTTP 403 `SignatureDoesNotMatch` | Wrong method, Host, Content-Type, signed headers, or edited URL | Compare actual request against signed parameters |
| HTTP 403 `AccessDenied` | RAM/STS/bucket policy blocks prefix/action | Principal, Action, Resource, expiry |
| HTTP 405 `Method Not Allowed` | POST sent to PUT URL or wrong API endpoint | Verify method and upload mode |
| HTTP 404 `NoSuchBucket`/`NoSuchKey` | Wrong bucket, region, object key, or route | Check host, key, and region |
| Request 413 or file-size error | Exceeds object/policy/proxy limit | Check POST policy, file size, endpoint |
| Upload works yet ETag unreadable | `Exposed Headers` missing | CORS Exposed Headers |
| Browser upload hangs | User network, expiry, huge file, poor retries | DevTools, timeouts, and multipart |
| File in OSS yet DB un-updated | Complete callback unverified, verify job failed | Upload record, HEAD object, queue |
| Upload fails in another environment | CORS whitelist only lists production | Dev/staging origins, protocols/ports |
| STS upload fails on late parts | Temporary token expired mid-upload | Expiration, token-refresh flow, and retries |
| Different behavior through CDN | Cached/duplicate CORS headers or CDN lacks PUT support | Check upload path and `Vary: Origin` |
| Browser console "mixed content" | HTTPS page calling HTTP endpoint | Use valid HTTPS for OSS |
| Data API fails in Mainland China region | Custom domain mandates for certain newer accounts | Check OSS region/CNAME policies |

### 12.2. Anti-Patterns to Avoid

**Opening CORS `Origin = *` to "authorize" submissions.** Wrong: CORS is not IAM; use STS, signatures, and student permission checks.

**Shipping long-lived AccessKey Secrets in JavaScript bundles.** Anyone downloading the bundle gets the key. Use server-side URL signing or short-lived STS.

**Trusting client-declared size/type.** `file.type`, filename, and `sizeBytes` can be forged; verify server-side and enforce via OSS policies where possible.

**Passing client-provided `objectKey` straight into the signer.** Lets students overwrite others' files or escape prefixes.

**Signing PUT and sending `FormData`.** Corrupts PutObject payloads or triggers `SignatureDoesNotMatch`.

**Signing `Content-Type` while letting the client swap its value.** Signatures bind signed headers, causing failure.

**Marking submissions complete solely from frontend responses.** Clients can spoof success; always server-HEAD objects and scan/verify.

**Skipping cleanup of incomplete multipart uploads.** Lingering parts accumulate storage and fees.

**Using a `public-read-write` bucket for student uploads.** Leaks data broadly; keep buckets private and scope reads/writes per business logic.

**Using public GET URLs to check private uploads.** Private buckets return 403 even when the object exists; HEAD with an authorized server principal.

**Deleting upload metadata while leaving objects indefinitely.** Enforce lifecycle rules for `PENDING`/`EXPIRED`, orphan objects, and retention.

## 13. Spring Boot + OSS Architecture for a Learning Platform

### 13.1. Hypothetical Requirements

The platform includes:

- **Frontend SPA** at `https://app.example.com`.
- **Spring Boot API** at `https://api.example.com` on ECS/ACK.
- Dedicated private OSS bucket `learning-uploads-private` in a supported region.
- Students submit **PDFs up to 10 MiB** for enrolled assignments.
- Instructors upload multi-GB videos using resumable multipart upload.
- Backend enforces user/tenant/assignment auth and never exposes unverified files.
- Includes file validation, metadata persistence, and OSS cost monitoring.

### 13.2. Proposed Architecture

~~~mermaid
flowchart TB
    B["Browser: app.example.com"] -->|"JSON upload ticket"| API["Spring Boot API"]
    API --> DB[("RDS: upload records / permissions")]
    API -->|"AssumeRole or generate signature"| IAM["RAM / STS / OSS signer"]
    B -->|"Presigned PUT for PDF"| OSS[("Private OSS bucket")]
    B -->|"STS + multipart for video"| OSS
    API -->|"HEAD object / verify"| OSS
    OSS -. "Event/callback if deployed" .-> WORKER["Scanner / Metadata Worker"]
    WORKER --> DB
    API -. "Logs / metrics" .-> OBS["CloudMonitor / SLS / Audit"]
    OSS -. "Requests, storage, egress, cost" .-> OBS
~~~

In this model, the **browser** gets narrow, short-lived upload rights; **Spring Boot** retains business validation, classification, malicious content removal, and authorized signed download issuance. Never share upload credentials for reading other users' private files.

### 13.3. Implementation Steps

**Step 1 — Create a private bucket.** Pick a region close to users meeting residency policies. Keep public writes disabled. Evaluate server-side encryption, versioning, lifecycle, and logging.

**Step 2 — Create RAM role / signer identity.** On ECS, prefer instance RAM roles/STS over static AccessKeys in `application.yml`. Scope least-privilege rights to bucket/prefix. For multipart, verify all required actions.

**Step 3 — Configure CORS.** Allow only `https://app.example.com` and approved environments, PUT/POST methods, SDK headers, and expose ETag/request ID. Set sensible MaxAge and `Vary: Origin` for multiple origins.

**Step 4 — Build ticket APIs.** `POST /api/uploads/presign` for PDFs; STS/session endpoint for videos. Apply session auth/CSRF as needed, rate limits, and quotas. Generate object keys server-side.

**Step 5 — Frontend upload.** PDFs send raw bytes via presigned PUT; videos use Browser.js multipart. Display progress/retries and expiry cleanly. Never log signed URLs or tokens.

**Step 6 — Verification.** Browser calls complete; server HEADs object and checks metadata. Route through quarantine/scanning as needed before marking `READY`.

**Step 7 — Protect downloads.** Keep the bucket private; instructors/students receive signed GET URLs or authorized streams only after backend permission checks.

**Step 8 — Failure testing.** Wrong CORS origin, Content-Type mismatch, expired presigned URL, cross-student prefix attempt, oversized file, failed scan, abandoned multipart.

**Step 9 — Monitoring.** Track upload success, 403s, timeouts, p95 duration, bytes, OSS request counts/storage, and billing.

**Step 10 — Operations.** Runbooks for key/STS role rotation, bucket CORS updates, lifecycle cleanup, incident response, and deletion/revocation.

### 13.4. Sample Upload Record

~~~json
{
  "uploadId": "upl_91d2f0",
  "ownerUserId": "student-42",
  "assignmentId": "assignment-101",
  "bucket": "learning-uploads-private",
  "objectKey": "assignments/course-101/student-42/uuid.pdf",
  "declaredContentType": "application/pdf",
  "declaredSizeBytes": 204800,
  "status": "PENDING",
  "expiresAt": "2026-11-29T08:05:00Z",
  "verifiedAt": null
}
~~~

This is illustrative data. Enforce per-tenant access controls on records; never embed presigned URLs, AccessKey Secrets, STS tokens, or policy signatures.

## 14. Performance, Availability, and Cost

### 14.1. Benefits and Trade-Offs

Direct uploads:

- Eliminate file bytes passing through ECS/Spring Boot.
- Reduce backend memory pressure and long-held HTTP connections.
- Isolate upload load from core course-delivery APIs.
- Better support large files via multipart/resumption.

Yet introduce other costs and latencies:

- Browsers send **OPTIONS preflights** for many requests; `MaxAge` cuts repeated preflights.
- OSS request fees, storage, Internet egress, or cross-region traffic per product pricing.
- KMS encryption, snapshots/backups, and file scanning if enabled.
- Multi-part uploads multiply API calls; abandoned sessions leave uncompleted parts.
- Backend still calls STS/OSS HEAD and runs verification/post-processing.
- Users far from the OSS region experience higher RTT; benchmark regional throughput.

### 14.2. Capacity Sizing Exercise

Suppose **2,000 students** daily submit files averaging **4 MiB**:

~~~text
2,000 × 4 MiB = 8,000 MiB ≈ 7.81 GiB per day.

Over 30 days:
7.81 GiB/day × 30 ≈ 234.4 GiB new data.

Excluding:
- Versioning and historical revisions.
- Rejected files awaiting cleanup.
- Incomplete multipart uploads.
- Replicas, KMS, scanning, requests, logs, and data transfer.
~~~

This estimates raw capacity only, **not an actual bill**. Video workloads can multiply storage by tens or hundreds of times. Use live OSS pricing for your exact region, storage class, requests, and traffic.

### 14.3. Metrics to Monitor

| Metric | Meaning |
| --- | --- |
| Upload tickets issued/succeeded/expired | Issuance and completion conversion |
| CORS OPTIONS failures | Preflight mismatches by origin/method/header |
| OSS 403s by error code | Distinguishes signatures, permissions, expired tokens |
| Upload duration p50/p95/p99 | End-user upload experience |
| Bytes uploaded / student / course | Capacity and quota tracking |
| Incomplete multipart count/bytes | Abandoned data and cost |
| Verification failures | Bad/missing files, scan failures, metadata mismatches |
| STS issuance rate / errors | Credential-issuing stability and security |
| OSS request/traffic/storage cost | Budget and growth tracking |
| Backend CPU/bandwidth before/after | Savings achieved by direct uploads |

Never log **raw Authorization headers, STS Security Tokens, AccessKey Secrets, or signed URL queries**. For HTTP 403/500 errors, log error codes and `x-oss-request-id` where available to trace root causes.

## 15. Security and Operations Checklist

- [ ] OSS bucket is private, never `public-read-write`; public and private assets separated.
- [ ] Frontend and OSS endpoints use HTTPS with valid hostnames, certificates, and regions.
- [ ] CORS Origins match exact scheme/domain/port without unnecessary wildcards.
- [ ] CORS Allowed Methods, Allowed Headers, and Exposed Headers match real usage.
- [ ] Both `OPTIONS` preflight and actual `PUT`/`POST` verified separately in DevTools.
- [ ] `Vary: Origin` enabled when using multiple origins/wildcards behind caches.
- [ ] Ticket/STS endpoints require authN, authZ, and CSRF protection where applicable.
- [ ] Browsers never receive long-lived AccessKeys; STS/tokens/signed URLs are short-lived and protected.
- [ ] RAM/session policies restrict actions and prefixes to the minimum needed.
- [ ] Object keys generated server-side; users cannot pick arbitrary buckets or prefixes.
- [ ] Never trust client-declared extensions/MIME/sizes; enforce policies and server checks.
- [ ] Presigned PUT sends raw bytes; `Content-Type` and signed headers match verbatim.
- [ ] POST policy specifies expiration, prefix, and `content-length-range`.
- [ ] Multipart handles abort/cleanup, resume, bounded retries, and token expiry.
- [ ] Post-upload, backend HEADs/verifies objects before transitioning to `READY`.
- [ ] Malware scanning/moderation active for user-uploaded documents.
- [ ] Quotas, rate limits, and guardrails prevent cost abuse on OSS.
- [ ] Auditing and clear ownership exist for edits to CORS, roles, policies, and bucket settings.
- [ ] Dashboards monitor upload errors, request counts, bandwidth, storage, and cost.
- [ ] Runbooks cover CORS rollback and diagnosing `SignatureDoesNotMatch`, `AccessDenied`, and HTTP 5xx.

## 16. Review Questions

1. Which components define an Origin? Why are `app.example.com` and `api.example.com` cross-origin?
2. Why does a browser `PUT` upload to OSS usually trigger an `OPTIONS` preflight first?
3. Should you add `OPTIONS` to OSS Allowed Methods? Why or why not?
4. Is CORS enough to block an attacker using `curl` with valid credentials?
5. How do Allowed Headers and Exposed Headers differ?
6. When should `Vary: Origin` be enabled?
7. How does a presigned PUT URL differ from a POST policy form upload?
8. Why shouldn't `fetch` PUT send `FormData`?
9. Why can changing `Content-Type` from what was signed trigger `SignatureDoesNotMatch`?
10. Which condition in POST policy enforces file size limits?
11. Why does STS + Browser.js fit multipart/resumable uploads better than a single signed PUT?
12. Do temporary STS credentials still need to be protected like secrets?
13. Why should the backend generate object keys instead of trusting student-submitted filenames?
14. If the browser reports upload success, why must the backend still HEAD/verify the object?
15. Why isn't ETag always the whole-file MD5?
16. Do abandoned multipart uploads affect billing?
17. If preflight succeeds yet OSS returns 403, what should you check before loosening CORS?
18. For private buckets, why shouldn't you use a public GET URL to check whether an object exists?
19. Which costs can still climb even though file bytes bypass Spring Boot?
20. How would you design 3 GB video uploads for students on flaky mobile networks?

**Answer guide:** (1) Scheme/host/port; different subdomains are different origins. (2) PUT is not a simple method, so browsers check CORS first. (3) No; CORS Allowed Methods lists actual requests, and OSS handles preflight automatically. (4) No; CORS is browser-enforced, whereas API access depends on credentials/IAM. (5) Allowed governs request headers during preflight; Exposed lets JS read response headers. (6) When using multiple origins/wildcards with intermediate caches. (7) PUT signs one object operation; POST signs a policy with form fields. (8) PUT expects raw file bytes. (9) Signed headers must match exactly. (10) `content-length-range`. (11) STS SDK signs multi-request parts and supports resume. (12) Yes, they can still be abused while valid. (13) Prevents overwrites and prefix escapes. (14) Clients can spoof success or upload bad metadata. (15) Multipart/encryption uses different ETag semantics. (16) Yes, requires cleanup. (17) Method, signed URL, token, RAM/bucket policies, and request ID. (18) Private buckets return 403 even when objects exist. (19) OSS requests, storage, egress, multipart parts, scanning/KMS/logging. (20) Narrow-scoped STS role, Browser.js multipart/resume, bounded concurrency, token refresh, and verify/cleanup.

## 17. Official Alibaba Cloud Documentation

Specifications vary by region, date, and SDK version. Before production rollout, verify against these references:

- [OSS: CORS](https://www.alibabacloud.com/help/en/oss/user-guide/configure-cross-origin-resource-sharing) — origins, allowed methods/headers, exposed headers, preflight, cache timeout, and `Vary: Origin`; updated October 26, 2026.
- [OSS: Upload files directly from a client](https://www.alibabacloud.com/help/en/oss/user-guide/uploading-objects-to-oss-directly-from-clients/) — transferring bytes client-to-OSS without server relay.
- [OSS Browser.js SDK: Authorizing access](https://www.alibabacloud.com/help/en/oss/developer-reference/authorize-access-6) — comparing STS, POST policy, and presigned URLs; updated August 26, 2026.
- [OSS: Server-side signing for direct upload](https://www.alibabacloud.com/help/en/oss/user-guide/obtain-signature-information-from-the-server-and-upload-data-to-oss) — implementing POST policy and server-side signatures.
- [OSS: Form upload](https://www.alibabacloud.com/help/en/oss/user-guide/form-upload) — PostObject, 5 GB limit, and signing conditions.
- [OSS: Use a presigned URL to handle object uploads](https://www.alibabacloud.com/help/en/oss/user-guide/upload-files-using-presigned-urls) — PutObject URLs, expiry, and signing requests.
- [OSS: V4 signatures in presigned URLs](https://www.alibabacloud.com/help/en/oss/developer-reference/add-signatures-to-urls) — recommended signing version.
- [OSS: Multipart upload](https://www.alibabacloud.com/help/en/oss/user-guide/multipart-upload) — Initiate, UploadPart, Complete, retries, and abandoned upload cleanup.
- [OSS: Browser.js SDK multipart upload](https://www.alibabacloud.com/help/en/oss/developer-reference/multipart-upload-11) — uploading huge files directly from browsers.
- [OSS: cors-options command](https://www.alibabacloud.com/help/en/oss/developer-reference/cors-options) — testing preflights and rule matching via OSS CLI.

**Conclusion:** CORS lets **browsers call OSS from another origin**; it never grants bucket write permissions. Sound direct upload architecture pairs **RAM/STS or short-lived signatures**, **scoped object keys and policies**, **server-side verification**, **private data protection**, **retry/multipart support**, and **cost monitoring**. Done right, Spring Boot handles orchestration and business logic while OSS ingests large payloads directly, keeping the Alibaba Cloud platform stable and scalable.
