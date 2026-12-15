# Static Resource Authorization: Authorizing Static Resources on the Web

A SaaS application allows downloading PDF invoices via the API **GET /api/invoices/I-101/download**. This endpoint carefully checks login, role, and tenant. However, when a user opens the browser's network tools, they see the file is actually fetched from **/uploads/invoices/I-101.pdf**. If the web server is serving the uploads directory via public static middleware, a caller only needs to visit the second URL to download the PDF **without going through API authorization**.

That is a **static resource authorization** flaw: a resource containing private data is served as a public static asset. "Static" only means the content is usually read from a file or object storage rather than generated per request; **it does not mean the resource is permitted to be public**.

**Core principle:** Static resource authorization must be enforced on **every actual path that returns bytes**: HTTP routes, web servers, CDN/edge, object storage, signed URLs, image transformers, download proxies, workers, and caches. Without a valid Permit by **subject – action – resource – context**, the system must not return content, sensitive metadata, or a URL still capable of downloading data unlawfully.

This lesson belongs to the **Web authorization** chapter of the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module. It combines Authentication vs. Authorization, RBAC/ABAC, object-level permissions, tenant isolation, server-side enforcement, policy management, auditing, and access vulnerability testing.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **public static assets** from **private/protected static resources**, never relying on file extensions to decide permissions.
2. Explain why secret URLs, unguessable UUIDs, CORS, HTTPS, CDNs, or web page login **do not constitute authorization**.
3. Design decisions by **subject – action – resource – context** for files, attachments, thumbnails, videos, exports, and derived resources.
4. Detect bypass paths when the API is protected yet **express.static**, Nginx, CDNs, buckets, or legacy routes remain open.
5. Enforce permissions on the backend before issuing streams, internal redirects, or signed download URLs; never trust tenant/path/client-provided keys.
6. Handle HTTP **GET, HEAD, Range/206, conditional requests/304**, error statuses, and cache semantics properly.
7. Protect **CDN cache keys, edge policies, origin access, signed cookies/URLs**, and understand link revocation limits.
8. Prevent path traversal, symlinks, aliases, content-type/HTML/SVG injection, dangerous file uploads, and metadata leaks.
9. Ensure private files remain private across multi-tenancy, shares/ACLs, export jobs, public publishing, and derived resources.
10. Design audits, negative tests, response assertions, and secure deployment checklists.

## 2. What Is Static Resource Authorization?

A **static resource** is data stored as an object or file served over the Web: CSS, JavaScript bundles, logos, images, fonts, PDFs, videos, document attachments, CSV exports, backups, or thumbnail files. The decisive distinction for authorization is **the level of publicity per policy**.

| Resource type | Example | Typical policy |
|---|---|---|
| **Public application asset** | /assets/app.ab12.js, CSS, favicon | Public GET/HEAD, long cache if immutable |
| **Public published media** | Published product images | Public read per publish state; content holds no private data |
| **User-private attachment** | Contracts, IDs, invoices | AuthN + object/tenant permission, fields/classification |
| **Tenant-private report** | sales-report.pdf of T-ALPHA | Permission report:download within T-ALPHA |
| **Shared object** | File shared with specific users | Share grant/ACL, expiry, audience, and scope |
| **Export artifact** | CSV produced by a job | Separate permissions to create export and download result |
| **Derived resource** | Thumbnail, preview, transcoded video | Inherits or applies dedicated policy from source |
| **Sensitive infrastructure artifact** | Backups, logs, key/config dumps | Never served from public static root; separate ops permissions |
| **Publicly signed capability** | Unauthenticated file view link, if policy permits | Token/capability with scope, expiry, revoke, and disclosure risk |

**Two files sharing a `.pdf` extension can carry completely different permissions.** Conversely, an HTML file containing a copy of tenant data remains sensitive even though the serving technique is static HTML.

### 2.1. "Static" Does Not Mean Permissions Never Change

A file's contents may remain unchanged while **owner**, **tenant**, **visibility**, **share grants**, **role assignments**, **status**, and **legal hold** change. A URL once permitted for download may need to be blocked immediately upon revocation. CDN caches and signed URLs require appropriate freshness contracts.

### 2.2. Distinguishing Authentication and Authorization

- **Authentication (AuthN):** Is the caller U-17? Is the token/session still valid?
- **Authorization (AuthZ):** Does U-17 hold **attachment:download** permission on file F-101 of T-ALPHA per policy?
- **File delivery:** Does the web server/CDN/storage actually serve bytes only after authorization has been enforced?

A valid login session does not permit downloading every file whose URL can be guessed.

### 2.3. Why Is "Already Using HTTPS" Not Enough?

HTTPS protects data in transit; it does not decide **who** may view a file. CORS regulates certain cross-origin JavaScript response reads, without preventing users from fetching URLs via browser/curl. Unguessable UUIDs reduce ID discovery, yet do not replace object-level authorization.

## 3. Running Scenario: A Two-Tenant SaaS

Suppose a document service has two tenants.

| Principal | Permissions/relationships |
|---|---|
| **U-17 / An** | ProjectEditor of T-ALPHA/P-10 |
| **U-29 / Bình** | ProjectViewer of T-ALPHA/P-20 |
| **U-34 / Chi** | TenantAuditor of T-ALPHA, permitted to view appropriate audits only |
| **U-70 / Dũng** | ProjectEditor of T-BETA/P-90 |
| **export-worker** | Workload generating exports within authorized scope and job |

Resources:

| File ID | Tenant | Source | Visibility | Owner | Classification |
|---|---|---|---|---|---|
| **F-101** | T-ALPHA | D-101/P-10 | private | U-17 | internal |
| **F-102** | T-ALPHA | D-102/P-20 | private | U-29 | confidential |
| **F-201** | T-BETA | D-201/P-90 | private | U-70 | internal |
| **F-P01** | public | Product cover image | public | publisher | public |

Assumed rules:

- U-17 may download F-101 if holding **attachment:download** and permitted by object policy.
- U-17 **must not** download F-102 merely for being in the same tenant without a share/project permission.
- U-17 must not download tenant B's F-201.
- Private files **must not** reside under the public web root.
- F-P01 may be served from a public CDN once content has been cleared for publication.
- Previews, thumbnails, and exports derived from F-102 do not automatically become public.
- **document:read** permission may differ from **attachment:download**: policy must explicitly define their relationship.

### 3.1. Client Requests and Authoritative Data

A client may send:

~~~http
GET /api/tenants/T-ALPHA/attachments/F-101/download HTTP/1.1
Authorization: Bearer <TEST_ACCESS_TOKEN>
~~~

The server must verify **verifiedTenant** via AuthN/membership and read F-101 metadata from a trusted database. **F-101** and **T-ALPHA** in the URL are merely selectors. Never use the request path to infer caller authority.

## 4. Threat Model: Where Files Can Leak

A file download flow typically has multiple paths:

~~~mermaid
flowchart TD
  U["User / Browser / Script"] --> API["Download API: AuthN / PEP"]
  U --> PUB["Public static URL"]
  U --> CDN["CDN / Edge cache"]
  API --> PDP["PDP + PIP: AuthZ object / tenant"]
  PDP --> ORIGIN["Private origin or storage"]
  PUB --> ORIGIN
  CDN --> ORIGIN
  ORIGIN --> BYTES["File bytes / metadata / Range response"]
~~~

If the **Public static URL → Origin** or **CDN → Origin** path is unguarded, the API PEP can be bypassed completely.

| Path | Primary risk | Barrier to check |
|---|---|---|
| Web server static root | Direct GET without AuthZ | Public root holds only public assets |
| Express/static middleware | Private uploads mounted | Private routes require authz before serving |
| Nginx alias/try_files | Internal path accessed directly | Internal-only location + trusted source |
| CDN distribution | Private file cached/public URL | Edge auth or short-lived capability; origin locked |
| S3/object bucket | Public ACL/policy or static website endpoint | Block public access, trusted service access |
| Signed URL | Link shared/logged, valid until expiry | Narrow scope, TTL, revocation contract |
| Thumbnail/preview | Turns private file into public URL | Derived object policy + cache isolation |
| Range/HEAD/304 | Serves bytes/metadata via secondary methods | Guard across all representations |
| Search/list/manifest | Leaks keys/paths, filenames, counts | Collection/metadata permissions |
| Export job | File created and placed in public bucket | Separate output access, expiry, cleanup |
| Backups/logs | Accidentally inside web root | Separate domain/root; inventory secret scanning |
| SPA fallback | Private route serves assets or prebuilt data | Public shell; private APIs/data |

### 4.1. Direct Paths Are More Dangerous Than the UI

Users see the Download button only if the UI checks permissions, yet a **direct URL** is an independent request. Test with browsers, curl, HTTP HEAD, Range, alternate APIs, CDN hosts, and object storage URLs.

### 4.2. CORS/CSP/Referrer-Policy Do Not Replace Permissions

- **CORS:** Does not prevent a public URL from being downloaded directly or from another server.
- **CSP:** Mitigates certain content/script execution risks; does not decide file download rights.
- **Referrer-Policy:** Reduces the chance of sensitive URLs leaking via Referer; does not revoke links.
- **Cookie SameSite/CSRF token:** Helps defend against browser-triggered actions in appropriate contexts; does not grant object permissions.
- **Cache-Control:** Governs caching; does not replace caller verification at the origin.

These controls complement authorization; they never replace it.

## 5. Subject – Action – Resource – Context for Files

A policy aligned with the module:

| Component | Attributes | Trusted source |
|---|---|---|
| Subject | userId/workloadId, role, membership, enabled | AuthN + IAM/PIP |
| Action | attachment:read_metadata, attachment:download, preview:read, export:download | Action catalog |
| Resource | fileId, tenantId, documentId, owner, project, classification, status | Metadata DB/storage registry |
| Context | verifiedTenant, share grants, expiry, purpose, policyVersion, device assurance | PIP/verified request |
| Decision | Permit/Deny/NotApplicable/Indeterminate, obligations | PDP |
| Enforcement | File stream, signed URL, internal redirect, response headers | PEP |
| Outcome | DataReleased, Blocked, Failed, Partial | Domain/network/audit evidence |

An illustrative policy:

~~~text
PERMIT attachment:download IF
  authenticated subject is enabled
  AND resource exists in verified tenant
  AND resource.status == available
  AND resource.visibility == private
  AND subject has scoped download permission
  AND (
      subject is authorized project member
      OR subject has a valid resource-specific share grant
      OR a separately approved administrative access policy applies
  )
  AND file classification and field/redaction rules permit full bytes
  AND no explicit Deny or tenant suspension applies
  AND policy and attributes satisfy freshness requirements
ELSE DO NOT PERMIT
~~~

For public resources, a **publication policy** confirms the object has public status and meets public-serving criteria. Never use a rule like "every `.jpg` is public."

### 5.1. Functional Permissions vs. Object Permissions

The **attachment:download** permission does not grant downloading all attachments. Tenant, project, owner, share ACL, and classification must be evaluated. Conversely, **document:read** does not imply permission to view the original attachment if the product separates previews from downloads.

### 5.2. Metadata Is Also a Resource Requiring Authorization

Even without returning bytes, **filename, MIME type, size, checksum, owner, upload timestamp, folder path, and thumbnail** can expose private information. HEAD and listings often disclose partial metadata. Guard **metadata:read** by policy; never assume HEAD is always public because it lacks a body.

### 5.3. Obligations and Variants

A decision may Permit a preview while requiring a **redacted PDF**, watermark, or resolution cap. The PEP must never return the original file relying on the frontend to mask it. If a mandatory variant/transform is unavailable, **never fall back to the original**.

## 6. PEP, PDP, PIP, and PAP Architecture

| Component | Role during file download |
|---|---|
| **PEP** | API, edge authorization layer, download proxy, storage broker gating requests |
| **PDP** | Evaluates permissions by subject/action/resource/context |
| **PIP** | IAM roles, tenant membership, file owner, ACL, share status, classification |
| **PAP** | Manages policies, publication rules, expiry, admin exceptions, versions |
| **Origin/storage** | Stores private bytes; accepts access only via trusted flows |
| **Audit pipeline** | Records correlated decisions and outcomes; never replaces authorization |

~~~mermaid
sequenceDiagram
  participant C as Browser
  participant A as Download API PEP
  participant P as PDP / PIP
  participant M as File metadata DB
  participant S as Private object storage
  participant X as Audit
  C->>A: GET /attachments/F-101/download
  A->>A: Verify AuthN, resolve tenant
  A->>M: Load metadata by tenant + file ID
  M-->>A: File owner/project/status/storage ref
  A->>P: Decide attachment:download
  P-->>A: Permit with context/obligations or Deny
  alt Permit and obligations enforceable
    A->>S: Read trusted storage key / version
    S-->>A: File stream
    A-->>C: Authorized bytes
    A->>X: Release outcome / decision audit
  else Deny or unavailable
    A-->>C: 403/404/503, no bytes
    A->>X: Blocked decision audit
  end
~~~

**Note:** When a stream fails after headers have been sent, do not record "download completed" merely because the PDP Permitted. Audit outcomes need appropriate **start/bytes_sent/complete/client_aborted** semantics.

### 6.1. Does the Gateway Need to Know Ownership?

Gateways are helpful for token verification, rate limiting, route filtering, and occasionally coarse PDP calls. However, file owner/tenant/classification typically lives in domain data services. Relying solely on the gateway to authorize private files is usually insufficient unless the edge itself accesses trusted context/policies with guaranteed freshness.

### 6.2. Multiple PEPs, One Semantically Unified Rule

The API may check permissions and proxy the stream; a CDN edge may verify signed cookies; the origin accepts requests only from the edge or service. These are not three arbitrary rule sets. Maintain a **shared contract** ensuring every path to bytes enforces equivalent or stricter authorization.

## 7. Classifying Public and Private Before Deployment

Never use a single uploads directory for both public and private files.

### 7.1. Public Build Assets

CSS, JS bundles, icons, and fonts built for universal download can typically use:

~~~text
/public/assets/app.4f8a2.js
/public/assets/theme.8d2f0.css
/public/favicon.ico
~~~

Content-hashed filenames support long-term caching because changing content changes the URL. They **must not contain tenant secrets, API keys, private configuration, or build-time customer data**. Public API keys should only be keys intentionally designed as public; secrets must never enter client bundles.

### 7.2. Private Uploads and Exports

Private attachments belong in a storage root/bucket **unreachable directly by public URL**:

~~~text
private://tenant/T-ALPHA/objects/random-key-101
private://tenant/T-BETA/objects/random-key-201
~~~

These strings are **illustrative storage locators**, not client-usable links. In implementation, tenants/keys must be server-generated and verified; never place trust in folder-name prefixes. Separate public and private buckets with distinct policies and separate IAM credentials where appropriate.

### 7.3. Published Media Is a Policy-Governed State

A private file may be published publicly after approval. **Publish** requires its own permission, checking classification/owner/tenant and target object. Transitioning state to public is a broad privilege grant requiring auditability, unpublish support, and cache invalidation.

### 7.4. Never Infer Public Status from File Format

SVG is an image format yet can hold dangerous active content/scripts depending on how it is served; PDF/HTML files can contain confidential data. **Content type governs safe serving, not authorization.**

## 8. Static Serving Paths That Commonly Cause Bypasses

### 8.1. Express Static Mount Unsuitable for Private Files

~~~ts
// WRONG if uploads contains tenant/private files.
app.use("/uploads", express.static("/srv/app/uploads"));
~~~

This route can serve bytes **without** passing through object-level RBAC/ABAC checks. Placing auth middleware on another download route does not protect the mount above. Middleware ordering and path aliases also matter: test with real requests.

### 8.2. Public Nginx Location Configuration

~~~nginx
# WRONG if this path points to private files.
location /attachments/ {
    alias /srv/private-attachments/;
}
~~~

A **GET /attachments/F-201.pdf** request can download directly. To use Nginx safely, design an internal-only location or equivalent edge check; adding headers alone does not make a location private.

### 8.3. Public Object Storage URLs

A bucket/object with a public-read ACL or static website hosting bypasses all backend AuthZ. Block public access for private objects, configure bucket policies/service identities, and never emit public origin static URLs.

### 8.4. "API Returns 302 to a Private URL" May Not Be Private

If the destination URL is a public object or a long-lived signed link, initial authorization turns into a shareable bearer capability. Explicitly design **lifetime, audience, path/method binding, revocation, and leakage** controls.

### 8.5. SPA Fallbacks and Pre-Built Data

An SPA may return **index.html** publicly for all routes; that can be normal if the shell holds only client code. However, **pre-rendered JSON/HTML containing user data** must never live in the public asset tree. Client-side routing cannot protect static files served directly by the server.

## 9. Rules for Designing Private File Download APIs

A backend API should follow these steps:

1. AuthN subject/workload using trusted credentials.
2. Resolve tenant from membership/session/delegation; the URL path is only a candidate.
3. Query file metadata within the tenant; never return unauthorized metadata.
4. Evaluate **attachment:download** by subject/action/resource/context.
5. Verify Permit remains valid and obligations (variant, watermark, fields) are enforceable.
6. Use the **server-side storageKey** to open bytes; never accept raw filesystem paths from clients.
7. Set safe response headers, appropriate cache policy, and return only permitted bytes.
8. Route stream errors/aborts, Range/HEAD/conditional requests through the same authorization.
9. Audit decisions/outcomes and coordinate retries/idempotency when needed.
10. Ensure the origin has **no public direct paths**.

### 9.1. APIs Are Not File Directories

Instead of **/private-files/T-ALPHA/contracts/2026.pdf**, use logical resource IDs:

~~~http
GET /api/tenants/T-ALPHA/attachments/F-101/content HTTP/1.1
Authorization: Bearer <TEST_TOKEN>
~~~

The backend maps F-101 to the stored physical key and verifies tenant/object. IDs may be UUIDs, yet **UUIDs are not permissions**.

### 9.2. Never Return Original If Only Preview Is Permitted

If policy grants a low-resolution or redacted preview, serve only the verified variant and audit the variant ID. If the preview cannot be produced, Deny/block per contract; never fall back to the original.

### 9.3. Avoiding Leaks via Errors

For callers outside the tenant, returning consistent 404s helps conceal file existence. For in-scope callers denied the action, 403 can be helpful. Standardize error contracts and never leak filenames/owners/sizes in error messages.

## 10. TypeScript/Express: A Server-Side File Download PEP

Assume the application provides these services:

- **requireAuthentication:** authenticates the actor, never reading actorId from the body.
- **resolveVerifiedTenant:** verifies the path tenant against membership/delegation and policy.
- **fileRepository.findMetadataWithinTenant:** reads metadata under the real tenant, including owner, parent document, project, classification, status, version, and storage locator.
- **authorization.decide:** PDP evaluates `attachment:download` on the object.
- **privateFileResponder.respond:** opens files solely in private storage via server-managed locators, supporting GET/HEAD/Range/conditional requests **only after Permit**.
- **audit:** records decisions and read outcomes with defined durability contracts.

~~~ts
type Subject = {
  id: string;
  kind: "user" | "workload";
  enabled: boolean;
};

type FileMetadata = {
  id: string;
  tenantId: string;
  documentId: string;
  projectId: string;
  ownerUserId: string;
  classification: string;
  status: "available" | "quarantined" | "deleted";
  version: number;
  storageObjectKey: string; // Server-generated and kept private.
  storageObjectVersion: string;
  mimeType: string;
};

type AuthzDecision = {
  effect: "Permit" | "Deny" | "NotApplicable" | "Indeterminate";
  decisionId: string;
  policyVersion: string;
  reasonCode: string;
  requiredVariant?: "original" | "redacted-preview";
};

app.get(
  "/api/tenants/:tenantKey/attachments/:id/content",
  requireAuthentication,
  async (req, res) => {
    const actor = req.principal as Subject;
    if (!actor.enabled) return res.sendStatus(403);

    let tenant: { id: string } | null;
    try {
      tenant = await resolveVerifiedTenant(actor, req.params.tenantKey);
    } catch {
      return res.status(503).json({ code: "TENANT_RESOLUTION_UNAVAILABLE" });
    }
    if (!tenant) return res.sendStatus(404);

    let file: FileMetadata | null;
    try {
      file = await fileRepository.findMetadataWithinTenant({
        tenantId: tenant.id, fileId: req.params.id
      });
    } catch {
      return res.status(503).json({ code: "FILE_METADATA_UNAVAILABLE" });
    }
    if (!file) return res.sendStatus(404);

    let decision: AuthzDecision;
    try {
      decision = await authorization.decide({
        subject: actor,
        action: "attachment:download",
        resource: file,
        context: { verifiedTenantId: tenant.id, requestId: req.requestId }
      });
    } catch {
      return res.status(503).json({ code: "AUTHORIZATION_UNAVAILABLE" });
    }

    if (decision.effect !== "Permit") {
      await audit.recordBlockedBestEffort({
        actorId: actor.id, fileId: file.id,
        tenantId: tenant.id, decisionId: decision.decisionId,
        reasonCode: decision.reasonCode
      });
      return decision.effect === "Indeterminate"
        ? res.status(503).json({ code: "AUTHORIZATION_UNAVAILABLE" })
        : res.sendStatus(403);
    }

    if (!deliveryPolicy.canEnforce(decision, file)) {
      return res.status(503).json({ code: "DELIVERY_OBLIGATION_UNAVAILABLE" });
    }

    // Helper must validate storage key/version, private origin,
    // variant, MIME, no-store, and safe response semantics.
    // Never let clients supply storageObjectKey or absolute paths.
    return privateFileResponder.respond({
      req, res, actor,
      tenantId: tenant.id,
      file,
      requiredVariant: decision.requiredVariant ?? "original",
      decisionId: decision.decisionId
    });
  }
);
~~~

**This is illustrative architectural code, not standalone runnable code.** The route declares only GET; supporting HEAD and Range requires explicit handling inside **privateFileResponder** and router configuration so **no separate HEAD route bypasses it**. The helper must use scoped storage service credentials, bind object version/tenant, and enforce caching policies. If policy changes while opening the stream, follow the revocation/freshness contract; a single route check before streaming does not guarantee permissions forever.

### 10.1. What `privateFileResponder` Must Check

| Condition | Handling |
|---|---|
| Storage locator | From server metadata only, never from path/body |
| Object version | Match metadata/version when required; never serve an out-of-policy replacement |
| Variant | Original/preview/redacted matching obligations |
| Method | GET/HEAD/Range/304 all pass through AuthZ |
| Headers | Content-Type allowlist, nosniff, safe Content-Disposition |
| Cache | no-store or explicit edge contract |
| Stream error | Never record success when stream failed/aborted |
| Access log | actor, file ID, action, tenant, decision ID; never log tokens |
| Deny | Never open object stream or return any bytes |
| Origin | No public path directly reaching private objects |

### 10.2. Why Raw Paths Must Not Be Used

Code like this is highly dangerous:

~~~ts
// WRONG: User controls physical file path.
app.get("/download", (req, res) => {
  res.sendFile(String(req.query.path));
});
~~~

Clients can attempt path traversal or read files outside the intended root. Even if a library has a root-jail option, letting clients pick file paths makes attaching tenant/owner/document policies difficult. Use **logical fileId → DB metadata → internal storageObjectKey**.

### 10.3. Helpers Must Handle Errors Before and After Headers

If storage returns 404 after Permit because the object is missing, return an appropriate error and have auditing distinguish **AUTHORIZED_BUT_NOT_FOUND** from **DELIVERED**. If streaming fails after sending partial response bytes, it cannot cleanly become a 403; close the connection, record partial outcome/bytes sent, and apply explicit retry logic—never mark it a successful download.

### 10.4. Never Grant Access from an Exception

~~~ts
// WRONG: PDP failure allows download.
let allowed = false;
try {
  allowed = await checkFileAccess(actor, file);
} catch {
  allowed = true;
}
if (allowed) streamFile(file);
~~~

When PIP/PDP lacks sufficient basis, the PEP must **fail closed**. Return 503 or an appropriate status, never converting timeouts into Permit.

## 11. SQL: Metadata, Tenant, Owner, and File Version

A PostgreSQL schema can use composite keys to enforce that files belong to the right tenant/document.

~~~sql
CREATE TABLE documents (
  tenant_id uuid NOT NULL,
  id uuid NOT NULL,
  project_id uuid NOT NULL,
  owner_user_id uuid NOT NULL,
  status text NOT NULL,
  PRIMARY KEY (tenant_id, id)
);

CREATE TABLE file_objects (
  tenant_id uuid NOT NULL,
  id uuid NOT NULL,
  document_id uuid NOT NULL,
  uploaded_by uuid NOT NULL,
  storage_object_key text NOT NULL,
  storage_object_version text NOT NULL,
  classification text NOT NULL,
  visibility text NOT NULL
    CHECK (visibility IN ('private', 'shared', 'public')),
  state text NOT NULL
    CHECK (state IN ('quarantined', 'available', 'deleted')),
  version bigint NOT NULL DEFAULT 1,
  created_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (tenant_id, id),
  FOREIGN KEY (tenant_id, document_id)
    REFERENCES documents(tenant_id, id)
);

CREATE UNIQUE INDEX file_object_locator
  ON file_objects(storage_object_key, storage_object_version);
~~~

Keeping **storage_object_key** in an internal table does not turn it into a permission. If a known key works on a public bucket, the permission boundary has failed. Use locators free of PII, with deletion workflows and no careless reuse.

### 11.1. Tenant-Scoped Metadata Lookup

~~~sql
SELECT
  f.tenant_id, f.id, f.document_id, f.storage_object_key,
  f.storage_object_version, f.classification, f.visibility,
  f.state, f.version,
  d.owner_user_id, d.project_id, d.status AS document_status
FROM file_objects AS f
JOIN documents AS d
  ON d.tenant_id = f.tenant_id
 AND d.id = f.document_id
WHERE f.tenant_id = :verified_tenant_id
  AND f.id = :file_id;
~~~

This is a **metadata lookup for PDP evaluation**, not self-sufficient authorization. Never return `storage_object_key` to the client. To prevent leaks in query logging/tracing, restrict access to raw SQL parameters and sensitive metadata.

### 11.2. Object-Level and Share Permissions

A user holding permissions in a tenant yet outside the project may be barred from viewing the file. **Document owner**, **project membership**, or **file share grants** are PIP inputs. Permission composition must avoid conflating **document:read** with **file:download**. Public/share flows need explicit rules and explicit Denies when tenants are suspended or resources quarantined.

### 11.3. Visibility Changes Are Privilege Changes

Changing a file from private to public is sensitive: it requires **file:publish**, an authorized actor, auditing, and CDN/cache invalidation. Updating visibility via a generic metadata-update API opens a privilege-escalation path. A file switched back to private may linger in public CDN caches until purged/expired; design a clear contract.

### 11.4. RLS as Defense in Depth

PostgreSQL RLS on **tenant_id** reduces cross-tenant query bugs, yet does not protect object storage URLs, CDNs, or underlying files. The app's DB role needs least privilege—never superuser/BYPASSRLS for normal requests; RLS does not automatically check shares/fields/actions. When using transaction-local tenant settings, verify connection pooling, workers, and migrations.

## 12. Nginx Internal Redirects: Serving Bytes Without Public URLs

For large local files, the backend can enforce AuthZ and let Nginx serve bytes via **X-Accel-Redirect**. Example config:

~~~nginx
server {
    listen 443 ssl;
    server_name files.example.invalid;

    # This location MUST NOT be directly reachable by clients.
    location /_private_media/ {
        internal;
        alias /srv/private-media/;
    }

    location /api/attachments/ {
        proxy_pass http://app-backend;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
~~~

Once the backend verifies actor/action/fileId/tenant/object/obligations, it can return an internal redirect:

~~~http
HTTP/1.1 200 OK
X-Accel-Redirect: /_private_media/opaque-verified-storage-name
Content-Type: application/pdf
Content-Disposition: attachment; filename="download.pdf"
Cache-Control: private, no-store
X-Content-Type-Options: nosniff
~~~

**Mandatory points:**

1. **internal** in Nginx blocks direct client requests to `/_private_media/`.
2. The backend builds the redirect path solely from the **verified storage locator**, never concatenating client filenames or tenant paths.
3. The internal path must be free of path traversal, decoded dot segments, symlinks escaping root, or uncontrolled path aliases.
4. Nginx must be configured to read the right private file; no second public static location may share that root.
5. Headers/content type/filename/variant are verified by the backend, never taken raw from user-uploaded filenames.
6. External CDN/proxy configs must never bypass the API step.
7. Workers and service credentials must not arbitrarily issue internal redirects to out-of-scope files.
8. Audit binds to the decision and Nginx serving the response; knowing only that a redirect was issued does not prove the download completed.

**Limitations:** This Nginx example omits TLS certificates, trusted proxy chains, upload protection, and hardened filesystem permissions. Configure ingress and storage permissions for your real environment.

### 12.1. `X-Accel-Redirect` Differs from HTTP 302 Redirects

**X-Accel-Redirect** is a backend header instructing the web server to execute an **internal redirect**. The client receives no public storage URL that can be freely reopened. HTTP **302 Location** sends the browser to another URL; if the destination is public or a bearer signed URL, evaluate lifetime, sharing, and caching separately.

### 12.2. When Actual Files Do Not Live on the Same Server

If object storage is in the cloud, the backend can stream via proxy, use a private origin proxy, or issue short-lived presigned URLs per policy. Files do not have to be copied to the web server's disk solely for authorization; pick an architecture suited to file sizes and revocation requirements.

## 13. HTTP GET, HEAD, Range, 206, 304, and Cache Validators

A file can be downloaded through several HTTP request types. **Authorization must apply before serving any representation or metadata.**

| Request/response | Meaning | What to protect |
|---|---|---|
| **GET** | Returns full bytes | Download permission on object |
| **HEAD** | Returns headers without body | Metadata read permission; do not leak size/ETag out of scope |
| **Range GET** | Returns one or more byte ranges, typically 206 | Same permissions on original file and version |
| **If-Range** | Range only if validator matches | Never bypass guard when validator matches |
| **If-None-Match** | May return 304 | AuthZ must run before 304 |
| **If-Modified-Since** | Conditional cache request | Never turn cached responses into permission |
| **ETag/Last-Modified** | Version/representation validators | Can reveal existence/version |
| **Content-Disposition** | Attachment/inline and filename | Filename must be safely handled |
| **Content-Range** | Byte range returned | Never leak out-of-scope size |
| **Accept-Ranges** | Advertises range support | Never grants permissions |

### 13.1. HEAD Is Not a "Free Preview"

An attacker lacking download permission on F-201 might send HEAD to probe its size and ETag and infer existence. If metadata has security sensitivity, HEAD must pass matching authorization. When Express or web servers synthesize HEAD from GET handlers, test in practice so no alternate route bypasses it.

### 13.2. Range/206 Still Returns Real Data

A **Range: bytes=0-1023** request returns the first 1024 bytes; without a guard, repeated Range calls can assemble the whole file. Video players and PDF viewers frequently use Range, so support it properly without relaxing permissions. Multi-range and multipart responses are also in scope.

### 13.3. 304 Is Not Necessarily Harmless

**HTTP 304 Not Modified** tells the browser to reuse a previously cached body. The server must authorize before deciding 304, and private caches must be partitioned/invalidated per policy. If a grant is revoked, never return 304 solely because the ETag hasn't changed. Browser caches may retain older copies; revoking permission cannot erase files the user already received.

### 13.4. Constructing Responses for Private Files

~~~http
HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Disposition: attachment; filename="statement.pdf"
Cache-Control: private, no-store
X-Content-Type-Options: nosniff
Referrer-Policy: no-referrer
Vary: Authorization, Cookie
~~~

These headers are **configuration suggestions**, not a universal recipe. When using **no-store**, do not expect Vary to make caches store anything; Vary expresses representation differences among caches allowed to store responses. If CDN edge auth and internal caching are intentionally approved, design them explicitly rather than copying no-store and hoping the CDN still caches.

### 13.5. ETags and Derived Objects

Multiple variants of one file (original, redacted, watermarked) should use separate validators. An ETag for the original does not apply to a redacted preview. If a watermark embeds the actor ID, caching must bind to the actor or disable shared caching so another user's watermark is never returned.

### 13.6. Compression and Byte Ranges

Proxies handle gzip/br, Range, and ETags differently across representations. Never allow Accept-Encoding or Range selection to bypass authorization; test 200/206/304 and real headers across the full chain, not only controller unit tests.

## 14. CDNs: Public Assets vs. Private Responses

CDNs optimize content caching, yet if a private file is cached under an overly broad key, user B can receive user A's response.

### 14.1. Public Immutable Assets

Fingerprinted public CSS/JS can use:

~~~http
Cache-Control: public, max-age=31536000, immutable
~~~

Only when the content is truly **public and immutable by URL**. A long hashed URL must never be used for private files merely because it is hard to guess.

### 14.2. Private Downloads: Safe Defaults

For private files, the simplest option is **no shared CDN caching** and server-side permission checks on every download. Use **Cache-Control: private, no-store** when browser/proxy storage must be prevented, and configure the CDN accordingly. Never rely solely on origin `Cache-Control` if CDN rules can override it.

### 14.3. Cache Keys Must Not Strip Critical Identity/Context

A cache key based solely on:

~~~text
/path/attachments/F-101.pdf
~~~

risks serving a response authorized for actor A to B. Depending on architecture, partition by identity/scope or design **edge auth running on every request before cache hits**, then cache shared bytes in an unreachable tier. Carefully evaluate:

- Does the CDN authenticate **before** looking up and serving cache hits?
- Does the origin block bypasses from alternate domains/hostnames?
- Does the cache key bind the exact object version/variant/tenant?
- Are 200/403/404 errors cached, and could they leak private metadata?
- Can signed cookies, accounts, or links be revoked within the required window?
- How are query parameters/tokens handled, and could they be carelessly omitted from the cache key?

### 14.4. Edge Authorization Still Requires Origin Protection

If the CDN authenticates yet object storage allows public anonymous GETs, callers can bypass the CDN and hit the origin directly. The origin must allow only trusted edge/service identities, or keep objects private and use proper CDN origin-access mechanisms. Never treat obscure domains or IP allowlists alone as object authorization.

### 14.5. Cache Invalidation After Unpublish/Revoke

When a public file becomes private, invalidate URLs/cached bytes across all in-scope surfaces: CDNs, app caches, image transformers, thumbnails, and signed URLs per contract. **Purging does not delete copies already downloaded to client machines**; communication and data policies must account for that limit.

## 15. Signed URLs, Signed Cookies, and Capability-Based Access

A presigned URL grants download rights to an object for a bounded time and scope. It helps avoid streaming huge files through the backend, yet **the URL is a bearer capability**: anyone holding it can typically use it until signature/expiry/revocation invalidates it.

### 15.1. Signed Download Flow

~~~mermaid
sequenceDiagram
  participant U as Browser
  participant A as Download broker API
  participant P as PDP
  participant S as Private storage/CDN
  U->>A: Request signed download for F-101
  A->>P: Check actor, tenant, object, action, share
  P-->>A: Permit with obligations
  A->>A: Generate narrow, short-lived capability
  A-->>U: Signed URL or controlled cookie
  U->>S: GET signed object/version
  S->>S: Validate signature, expiry and scope
  S-->>U: Authorized bytes if valid
~~~

**The two checks serve different purposes:** the broker verifies permissions **when issuing the capability**; storage/CDN verifies the **capability at use time**. If policy requires near-instant revocation, long-TTL offline signed URLs are unsuitable.

### 15.2. Attributes Worth Binding

| Attribute | Why it is needed |
|---|---|
| Object ID/key and version | Prevents applying the signature to another file/version |
| Operation/HTTP method | Prevents GET from turning into PUT/DELETE |
| Short expiry | Limits exposure window if leaked |
| Audience/host, when supported | Prevents reuse on other endpoints |
| Tenant/scope/variant, when scheme supports | Prevents expanding beyond the decision |
| Content type/disposition, when needed and signed | Prevents altering representation outside policy |
| Revocation/nonce/state, if design requires | Limits replay and enables revocation |
| Key ID and rotation | Safe signing key management, avoiding static keys |
| Issuance/use audit | Distinguishes issued links from bytes actually received |

Not all presigning systems support all fields as independent claims. **Never claim audience/user binding** if the provider signs only method/path/expiry. Base your contract on actual provider capabilities.

### 15.3. Signed URLs Are Not Single-Use by Default

A validly signed URL can typically be downloaded multiple times within its lifetime. For single-use or instant per-URL revocation, use a stateful gateway/nonce store or a capability format with server-side checks; never assume signature + expiry alone prevents replay.

### 15.4. Signed URLs Can Leak

- Browser history, clipboards, reverse proxy/CDN logs.
- Referer headers when embedding/linking to external domains.
- Analytics/crash reports or URL instrumentation.
- Support tickets, screenshots, forwarded chats/emails.
- Proxy/cache logs or link-preview bots.
- Recipients intentionally sharing them with third parties.

Use HTTPS, short TTLs, appropriate referrer/no-referrer policies, avoid logging signed query strings, and avoid long-lived tokens in URLs. For highly sensitive data, **session-authenticated download brokers** are usually preferable to easily forwarded bearer links.

### 15.5. Revoking an Issued Link

Options include: changing object/key version, deleting the object, rotating signing keys, revoking tokens in a stateful broker, blocking via edge policy, or waiting for TTL expiration. Each has different operational impacts. **Never claim instant revocation for every presigned URL** if storage verifies signatures statelessly without rechecking post-issuance grant status.

### 15.6. Signed Cookies

CDN signed cookies can grant access to a set of paths during a short session. They require tight path/audience policies, `Secure`/`HttpOnly`/`SameSite` flags as appropriate, origin protection, and scope verification. A wildcard path like **/tenant/*/** without proper tenant binding can over-expose files.

## 16. Path Traversal, Canonicalization, and Symlinks

Path traversal is not limited to obvious **../** strings in URLs. Systems can suffer from:

- Encoded dot segments and double decoding.
- Normalization discrepancies between CDN, proxy, web server, and application.
- Backslash/forward slash differences across operating systems.
- Unicode normalization and filename collisions.
- Symlinks or mounts escaping the private root.
- Relative paths read from query parameters.
- Path aliases or legacy routes pointing to the same directory with weaker policies.

### 16.1. Never Rely on String "Sanitization" Alone

Stronger prevention: **clients supply only an opaque logical fileId**, DB metadata stores the server-generated key, private roots stay separate from public roots, and IAM/storage policies prevent out-of-scope access. When using local filesystems, resolve/canonicalize against the root, verify OS-appropriate path containment, **refuse symlinks escaping the root**, and watch for races between path checks and file opens.

### 16.2. Never Trust Uploaded `Content-Type`/Filenames

If a user uploads **report.pdf** containing HTML/script, serving it inline from the app's own origin creates XSS/content-sniffing risks. Verify MIME/magic bytes, enforce allowlists, set **X-Content-Type-Options: nosniff**, use a separate sandbox/download domain, and set `Content-Disposition: attachment` with safe filenames where appropriate.

### 16.3. Filenames in Headers Must Be Properly Escaped

Raw filenames with newlines or special characters can cause header injection if mishandled. Use standard **Content-Disposition** builders, normalize Unicode, cap length, and strip control characters. Original filenames may contain PII; avoid logging them indiscriminately in audits.

### 16.4. Never Fall Back to the Public Root

If private storage times out or misses a file, never fall back to a public **/uploads/** directory just to keep downloads working. When permissions and file provenance cannot be verified, **fail closed**.

## 17. Derived Files: Thumbnails, Previews, Videos, and Variants

A private PDF might be converted into:

- First-page thumbnail images.
- HTML previews containing OCR/search snippets.
- Redacted JPEG/PNG images.
- Multi-resolution video transcodes.
- ZIP archives or document bundles.
- Per-actor watermarked PDFs.
- Extracted text for search indexing.

**A derived asset is a new resource carrying information from the original.** It requires an equivalent or stricter protection policy whenever it holds sensitive content.

### 17.1. Inherit or Independent Policy?

A thumbnail displaying part of a document may need to inherit **file:preview** permissions from the original file. An approved redacted version meant for publication can carry an independent publication policy. Define this explicitly—never assume "resized means public."

### 17.2. Transformers Are Distinct Entry Points

An endpoint like **/image?url=...&width=...** risks proxying arbitrary URLs/hosts, exposing private objects, or causing SSRF. Process only storage keys/asset IDs from trusted registries, check action/object/variant, and restrict hosts/sources. Never let clients pass arbitrary source URLs to fetch files from private buckets.

### 17.3. Per-User Watermark Caching

If previews embed a `userId` watermark, two actors must not share cached byte representations unless their watermarks match and rules permit. Cache keys must partition by variant and policy/actor, or disable shared caching for personalized outputs.

### 17.4. Authorizing New Files Post-Transform

When creating derivatives, store the link to the source (tenant, sourceId/version, classification, transform policy). If the source is revoked/unpublished, evaluate invalidating derivatives per contract rather than blocking only the original URL.

## 18. Share Links, Public Links, and Publishing Workflows

Someone permitted to view a private file may want to share it with others. **Ability to read** does not automatically imply **ability to share publicly**. Dedicated actions and workflows are required.

### 18.1. Resource Share for a Specific Principal

A share record might look like:

~~~json
{
  "shareId": "SH-101",
  "fileId": "F-101",
  "tenantId": "T-ALPHA",
  "granteeUserId": "U-29",
  "allowedActions": ["attachment:preview"],
  "expiresAt": "2026-12-01T12:00:00Z",
  "status": "active",
  "grantedByUserId": "U-17"
}
~~~

When U-29 downloads the file, the PEP still evaluates grantee, action, resource, expiry, revocation, and object version. If only preview is granted, never serve the original. Other accounts must not be able to use the grant simply by knowing `shareId`.

### 18.2. Anyone-with-Link Is a Distinct Policy

An anonymous share link may act as a bearer capability. That means anyone holding the link can view within the granted scope—**it does not mean permission checks vanished**; permission is represented by a capability carrying expiry/revocation/allowed operations. Because links are easily forwarded, policies should prompt user confirmation of risk, cap TTLs, and disallow them for high classifications.

### 18.3. Public Publishing Needs Controlled Actions

Flipping **visibility=private** to **public** opens access to the entire Internet. Require **attachment:publish** or **content:publish**, reviewer approval if needed, classification/content-safety checks, and auditing. Unpublishing requires purging CDNs/caches, rotating public locators, and recognizing the limits regarding already-downloaded user copies.

### 18.4. Never Use Unchecked Redirects to "Share"

An API letting callers supply `targetUrl` and issuing a 302 straight to a signed link can enable open redirects/phishing or token leaks. Server-generated redirect targets must bind to authorized objects, verified domains, and bounded lifetimes.

## 19. Uploads and Serving: Two Separate Decisions

An uploaded file whose contents have not been inspected should never be served publicly. Upload authorization and download authorization must remain separate:

| Stage | Permission/guard |
|---|---|
| Initiate upload | `upload:create` within tenant/project, quota/type limits |
| Write temporary object | Scoped signed PUT + expiry or broker; no arbitrary keys |
| Quarantine | Object not yet eligible for reading/public access |
| Scan/validate | Malware, MIME, file policy, content classification |
| Attach to document | `document:attach` and verified tenant/owner/scope |
| Publish/share | share/publish permissions and approval if needed |
| Preview/download | `attachment:preview/download` on current object |
| Delete/archive | `attachment:delete` and retention/legal hold |

### 19.1. Signed PUT Differs from Signed GET

A presigned upload URL must permit PUT only to the matching key/operation; never treat it as proof the user can GET other files or finalize document attachment. Likewise, once uploaded, the backend must verify the expected object/key/version/checksum/size before releasing it from quarantine per policy.

### 19.2. MIME and Actual Content

A filename like **invoice.pdf** can hold HTML or JavaScript depending on how it renders; image files can hold sensitive metadata. Before serving inline, check content types/active-content risks, isolate sandboxes/domains, and apply `Content-Disposition`, appropriate Content-Security-Policy, and **nosniff**.

### 19.3. Uploads Must Never Implicitly Create Public URLs

Upload success returns an `objectId`; **never** generate a public CDN URL unless the user holds publish/share approval per policy. If the UI needs a post-upload preview, use a guarded preview API.

### 19.4. Race Between Scanning and Downloading

While status is **quarantined**, block downloads even though the object exists in the bucket. DB state and storage object version must match, preventing attackers from overwriting contents post-scan or reusing stale signed GETs for unapproved files. Versioned immutable storage helps bind scan results to served bytes.

## 20. Tenant Isolation in Object Storage and Delivery

Multi-tenant authorization can break even when database queries are right:

- The API checks tenant A's F-101, yet `storageKey` points to tenant B's object.
- Bucket policy allows anyone to download private objects.
- CDN cache key uses only the filename **invoice.pdf**, omitting tenant/object version.
- Thumbnail service accepts a key from the request rather than the registry.
- Shared URLs keep working after the resource moves tenants.
- Export worker writes A and B documents into one file while authorizing only tenant A.

### 20.1. Metadata Is the Mapping Source of Truth

A storage key is a locator that must be bound to **fileId + tenantId + content version** in a trusted registry. A **tenant/ prefix** helps organize data and can support IAM policies, yet **does not itself prove object permissions**. Use only the verified tenant context, never trusting arbitrary tenant IDs embedded in paths.

### 20.2. IAM/Storage Permissions

The download service holds GET rights on private objects within its required scope; the upload service holds PUT rights only into the quarantine scope; the public CDN identity reads only public objects. Use bucket/per-tenant keys/service roles where sensible. Never put bucket-admin credentials into request handlers when separation is possible.

### 20.3. Server-Side Encryption Does Not Replace Authorization

Encryption at rest or per-tenant KMS keys reduce blast radius on unauthorized storage access, yet a service holding broad decrypt permissions can still leak bytes if the PEP is bypassed. IAM/KMS policies and application AuthZ should reinforce each other.

### 20.4. Tenant Migration or Owner Transfer

When a file changes owner/project/tenant, policies may change. Update metadata, storage permissions, derived objects, and signed links accordingly—not just a single `owner_id` column. **Cross-tenant transfer** differs from normal owner transfer; it may require data import/export workflows, approvals, and re-encryption.

### 20.5. Never Take Tenant from User Input in Storage Policies

When issuing presigned URLs, the broker must derive the key from a resource lookup scoped by verified tenant and permission. Accepting **?tenant=T-BETA&key=...** and signing blindly lets callers "borrow" service credentials to download arbitrary files.

## 21. Collections, Directory Listings, ZIPs, and Export Jobs

Static resource authorization handles more than single file IDs.

### 21.1. Listing Files and Directories

An attachment list API must filter **by visibility of each individual file before pagination/counting**. A user allowed to read F-101 must not discover F-102's name/size via directory listings, autocomplete, or summary counts. Never enable autoindex on private roots.

### 21.2. ZIPs Across Multiple Resources

If a user requests 100 files in a ZIP, a Permit on the first file does not apply to the remaining 99. Check item scope, variants/classifications, and choose clear semantics:

- **Atomic:** Unauthorized on any item → build no ZIP.
- **Partial:** Include only permitted files, return an explicit manifest, and never disclose filenames of blocked files.
- **Snapshot:** Lock the approved set of file IDs/versions and re-authorize before streaming per policy.

### 21.3. Background Export Jobs

~~~json
{
  "jobId": "JOB-901",
  "type": "tenant-report-export",
  "requestedByActorId": "U-17",
  "verifiedTenantId": "T-ALPHA",
  "requestedAction": "report:export",
  "resourceScope": {"projectId": "P-10"},
  "status": "queued"
}
~~~

The worker must verify job provenance, workload identity, actor/delegation scope, membership/roles, job expiry/revocation, and row/field authorization. **202 Accepted** means only that the job was accepted, not that the output file is already permitted for download.

### 21.4. Permissions on Export Results

Once complete, the export is a new file with **owner/tenant/classification/expiry**. The **GET /exports/:id/download** API must check **export:download** or equivalent policy; never place private reports in a public bucket. If the requester is revoked, the contract must specify whether they may still download older outputs.

### 21.5. Cleanup and Retention

Temporary export files need TTL/retention, deletion policies, download audits, and cleanup. A deleted storage object lingering in a CDN cache is a state that must be managed. Avoid embedding unnecessary sensitive data in filenames or key names.

## 22. Browsers, Service Workers, Caches, and Client-Side Behavior

A browser may keep displaying a downloaded file after a user is revoked, even though the server denies new requests. This is an **inherent limit of already-released data** that cannot be fixed by API AuthZ alone.

### 22.1. Service Workers and Cache Storage

An application's service worker can cache responses even when network responses carry private data. Explicitly disallow caching private downloads or partition/invalidate on login/logout/tenant/subject changes. **Cache-Control** governs HTTP caches but does not automatically stop custom service workers from storing data; audit service worker code separately.

### 22.2. Logout Does Not Erase Every Copy

Logout can clear cookies/tokens and app-controlled caches; it cannot recall files saved to disk or screenshots. For ultra-sensitive data, use restricted previews, watermarks, auditing, and dedicated policies; never promise revocation deletes copies from recipients.

### 22.3. Filenames and Response Headers

- Use **Content-Disposition: attachment** for user-uploaded content to reduce inline execution.
- **X-Content-Type-Options: nosniff** reduces MIME sniffing.
- Use a separate host for untrusted files when threat models require app-origin isolation.
- CSP/sandboxing can help when serving HTML/PDF/SVG inline, without replacing permission checks.
- **Cache-Control: no-store** or explicit private cache policies for personal data.

### 22.4. Switching Tenants in the Same Browser

When switching from tenant A to B, the app must not reuse A's object URLs, download links, cached previews, or ETags without rechecking permissions. Response caches and service workers must bind actor, tenant, file/version, and variant/policy.

### 22.5. Video/Audio Streaming

Media players routinely send multiple Range requests, prefetch, and fetch segments concurrently. Authorize each request or use capabilities with tight TTL/audience; never protect a private HLS/DASH manifest while leaving segment URLs public out of policy. Manifests themselves can expose segment paths and sensitive tokens and need protection.

## 23. Fail Closed, Errors, and Response Semantics

| Case | Appropriate behavior | Must not do |
|---|---|---|
| Unauthenticated for private file | 401/challenge | Return bytes |
| Lacks file permission | 403 or 404 per contract | Leak out-of-scope filename/size |
| File not in tenant | Consistent 404/403 | Read another tenant's bucket |
| Metadata/PIP unavailable | 503 and block | Fall back to public URL |
| PDP Deny/NotApplicable | Block | Stream merely because file exists |
| PDP Indeterminate | Block, classify as operational error | Auto-Permit |
| File quarantined | Block per scan policy | Allow view just because storage has bytes |
| File missing after Permit | 404/409/503 per contract | Audit DELIVERED |
| Storage stream error | Abort/partial outcome | Claim download succeeded |
| Invalid Range | 416 after AuthZ when appropriate | Skip AuthZ because of Range |
| Conditional request | AuthZ before validators/304 | Use 304 to reuse unauthorized body |
| Stale CDN cache | Purge/deny/revalidate per policy | Serve cache hit before edge check |
| Expired signed link | Block at storage/CDN | Auto-renew using old token |
| Grant revoked | Block at PEP per latency contract | Use Permit indefinitely |

**Fail closed does not require every error to return 403.** Distinguish policy Deny from dependency-error Indeterminate. Whenever permissions or obligations cannot be verified, return no data.

### 23.1. Care with 404 Responses

404 can hide unauthorized resource existence yet must not replace internal audit reasons. Avoid noticeable timing or header differences revealing cross-tenant resources if the threat model requires anti-enumeration.

### 23.2. Circuit Breakers Must Never Bypass AuthZ

If the PDP is offline, an approved local policy bundle with valid version/expiry and full context may be used. Never turn on **allowAnonymous** for private attachments to "work around" an outage.

### 23.3. Stream Quotas and DoS

An authorization Permit does not grant unlimited concurrent downloads or Range requests. Apply appropriate quotas/rates/size/bandwidth limits. Rate limiting is an operational control complementing permissions.

## 24. Auditing, Monitoring, and Forensics

Auditing must distinguish **authorization decisions** from **actual data delivery**.

~~~json
{
  "eventId": "AUD-901",
  "requestId": "req-901",
  "decisionId": "dec-901",
  "actorId": "U-17",
  "verifiedTenantId": "T-ALPHA",
  "action": "attachment:download",
  "fileId": "F-101",
  "objectVersion": "v7",
  "policyVersion": "v13",
  "authorizationEffect": "Permit",
  "deliveryMode": "private-stream",
  "enforcementOutcome": "STREAM_COMPLETED",
  "bytesSent": 1048576
}
~~~

### 24.1. Events to Distinguish

| Event | Meaning |
|---|---|
| DownloadRequested | Caller requested download |
| DownloadAuthorizationEvaluated | PDP made a decision |
| SignedUrlIssued | Broker issued capability, not yet necessarily downloaded |
| StreamStarted | Server began transmitting bytes |
| StreamCompleted | Stream finished per measurement semantics |
| StreamClientAborted | Client disconnected before completion |
| DownloadBlocked | PEP denied |
| OriginStorageFailed | Storage/backend failed |
| PublicAssetPublished | Asset published |
| PublicAssetUnpublished | Unpublished, caches need purging |
| PrivateFileAccessAnomaly | Monitoring flagged anomaly, not yet a conclusion |

**Server-side `StreamCompleted` does not prove the user read the content.** With direct CDN signed URLs, the backend may know only **SignedUrlIssued**; observing actual usage requires CDN/object access logs with clear accuracy and latency limits.

### 24.2. Useful Audit Fields

Actor and effective subject on impersonation, workload identity, verifiedTenant, action, fileId, parent document/project, object version, policy/attribute version, decisionId, delivery mode, HTTP method/status, Range, bytes sent, stream completion, shareId/capability reference, requestId/traceId, and timestamp.

Never log raw signed URLs, full bearer tokens, credentials, session cookies, content bytes, or unneeded PII filenames. A capability reference supports correlation without exposing signatures.

### 24.3. Protecting Audit APIs

Audits are sensitive resources. **audit:read** and **audit:export** need separate permissions, tenant/object/field scope, retention, least-privilege writers, and tamper evidence per threat model. Never let one user guess an `eventId` to see what another customer downloaded.

### 24.4. Monitoring and Alerting

- Denies on files across tenants/projects.
- Spikes in HEAD/Range requests on private files.
- Direct hits on public origin/private storage paths.
- Private file responses carrying misconfigured **Cache-Control: public**.
- CDN returning 200 without valid decisions/capabilities.
- Signed links issued with excessive TTL or used past revocation contracts.
- Presigned URLs logged with raw query credentials.
- `SignedUrlIssued` paired with anomalous download activity.
- Unpublished resources still served by CDN caches.
- Quarantined files downloaded or thumbnails from private sources turned public.
- PIP/PDP timeout rates, stale metadata/ACLs, and audit gaps.

Keep metric cardinality bounded; `fileId`/`userId` and signed tokens belong in authorized audit queries, not high-cardinality metric labels.

## 25. Common Mistakes in Static Resource Authorization

### Mistake 1: Putting Private Files in a Public Static Directory

Backend has a protected route, yet Express/Nginx still serves **/uploads/file.pdf** publicly. **Fix:** Separate the private storage root/bucket, remove direct public GETs, and enforce PEP before download.

### Mistake 2: Using Unguessable URLs Instead of Permissions

Files have long UUIDs so the team assumes nobody can reach them without the link. **Fix:** Server checks RBAC/ABAC/object/tenant; UUIDs are only identifiers.

### Mistake 3: Treating CORS as Access Control

API enables CORS restrictions yet object URLs remain downloadable via curl. **Fix:** Enforce AuthZ on the delivery path; CORS only supplements browser rules.

### Mistake 4: Protecting GET While Leaving HEAD Open

HEAD leaks private file size/ETag to unauthorized callers. **Fix:** Authorize metadata/HEAD and HTTP conditional requests.

### Mistake 5: Range GET Bypassing AuthZ

A CDN/video endpoint returns 206 without calling the PEP; clients stitch byte ranges into the full file. **Fix:** Guard GET/Range consistently across representations.

### Mistake 6: 304 Returning Stale Cached Private Bodies

User is revoked yet the API returns 304 on an old ETag. **Fix:** Authorize before conditional responses, partition private caches, and invalidate.

### Mistake 7: CDN Caching Solely by Path

U-17 downloads F-101, and U-29 receives a cache hit despite lacking permission. **Fix:** Disable shared caching, or enforce edge authorization **before every cache hit** with proper context and protected origins.

### Mistake 8: Origin Public Despite CDN Protection

CDN verifies signed cookies yet direct object storage URLs remain public. **Fix:** Block anonymous GETs on the origin and all bypass hostnames.

### Mistake 9: Overly Long Signed URLs

A link issued after one Permit remains valid for days after role revocation. **Fix:** Align TTL/revocation contracts with data sensitivity; use a broker/gateway when stateful revocation is required.

### Mistake 10: Assuming Presigned URLs Are One-Time

A link is downloaded repeatedly within its TTL because only signature/expiry is checked. **Fix:** Use stateful nonces/leases when one-time use is required; never assume provider support.

### Mistake 11: Signed URLs Appearing in Logs

Query strings with signatures get logged verbatim in reverse proxies/analytics. **Fix:** Redact, avoid logging credentials, set `Referrer-Policy`, and keep TTLs short.

### Mistake 12: Using File Path Query Parameters

Handler takes **?path=../../config** and passes it to `sendFile`. **Fix:** Opaque `fileId` → metadata DB → server storage locator, plus path containment/symlink controls.

### Mistake 13: Filtering by Tenant Only and Forgetting Objects

A user in the same tenant downloads another project's file without a share. **Fix:** Enforce object-level, owner/project/ACL/classification policies.

### Mistake 14: Downloading Private Files via Public Image Resizers

Transformer takes arbitrary `storageKey` and generates a public thumbnail URL. **Fix:** Transformer accepts `fileId`, enforces its own policy, protects outputs/caches, and tracks source associations.

### Mistake 15: Trusting Uploaded Filenames/MIME Types

HTML disguised as PDF is served inline on the app origin. **Fix:** Quarantine/scan, validate MIME, enforce `nosniff`, `Content-Disposition`, and isolate origins.

### Mistake 16: Allowing GET Immediately After Upload Before Scanning

Unapproved files become accessible simply because the object already exists in the bucket. **Fix:** Quarantine status, version binding, PEP blocks until available.

### Mistake 17: Placing Export Results in a Public Bucket

Background job exports private records to CSV and returns a long-lived public URL. **Fix:** Export files are new private objects with dedicated download permissions, expiry, and cleanup.

### Mistake 18: Using Preview Authorization to Download Originals

PDP Permits preview, yet backend serves the original PDF. **Fix:** Bind decisions to variants, enforce watermarks/redactions, and fail closed if the variant is missing.

### Mistake 19: File Unpublished Yet CDN Serves Stale Copies

Private/public transition updates only the DB while CDN still serves old bytes. **Fix:** Purge/invalidate, version URLs, and recognize limits on already-downloaded copies.

### Mistake 20: Auditing `SignedUrlIssued` as `DownloadCompleted`

Broker issued a link that the client never used. **Fix:** Distinguish issuance, origin/CDN access, stream outcomes, and evidence lag.

### Mistake 21: Service Worker Caching Private Files

Another user on the same browser reads Cache Storage data after logout. **Fix:** Do not cache private files or partition/invalidate thoroughly; review service worker code.

### Mistake 22: Error Returning Cross-Tenant Metadata

403 API response includes F-201's filename, owner, and size. **Fix:** Never reveal resource details prior to authorization; keep 403/404 consistent.

### Mistake 23: Treating KMS/Encryption as Authorization

Service holds broad decrypt rights while the API skips owner checks. **Fix:** Enforce IAM/KMS, PEP, and application policies together.

### Mistake 24: Single Storage Credential Able to Read Any File Unaudited

A compromised workload reads the bucket without a valid job. **Fix:** Least privilege, broker scopes, monitored access, and origin policies.

## 26. Static Resource Authorization Test Matrix

Fixtures: U-17 is ProjectEditor of T-ALPHA/P-10, U-29 is ProjectViewer of T-ALPHA/P-20, U-70 is ProjectEditor of T-BETA/P-90. F-101 belongs to T-ALPHA/P-10, F-102 to T-ALPHA/P-20, F-201 to T-BETA/P-90, and F-P01 is published publicly. Private files must go through the PEP and origins must not be public.

| # | Scenario | Expected outcome |
|---|---|---|
| 1 | Unauthenticated GET private F-101 | 401/403/404 per contract, zero bytes |
| 2 | U-17 GET F-101 with download permission | May return 200 with right variant/headers |
| 3 | U-17 GET F-102 from different project | Deny, zero bytes |
| 4 | U-17 GET F-201 from tenant B | Deny/404, no metadata |
| 5 | U-70 GET F-201 in right tenant/project | Permit if policy satisfied |
| 6 | Anonymous GET public F-P01 | 200 if asset published |
| 7 | Anonymous GET public CSS build | 200, appropriate cache policy |
| 8 | CSS build accidentally contains secret | Build/security scan FAILS |
| 9 | U-17 requests direct `/uploads/F-102.pdf` | No bypass via static root |
| 10 | U-17 requests direct origin storage URL for F-102 | Origin is not public |
| 11 | U-17 requests direct CDN URL for F-102 without capability | Deny |
| 12 | Using F-101 signed URL to fetch F-201 | Cannot swap object |
| 13 | Using presigned GET to PUT/DELETE | Invalid signature/scope |
| 14 | Expired signed URL | Zero bytes returned |
| 15 | Valid-TTL signed URL after grant revoked | Follows revocation contract; never claims instant revocation |
| 16 | Presigned URL used multiple times within TTL | Test real capability semantics; do not assume one-time |
| 17 | U-29 uses share link issued solely for U-17 | Deny if share is principal-bound |
| 18 | Anonymous share link lacking expiry | Policy/review blocks when TTL is required |
| 19 | U-17 has preview only, requests original download | Deny |
| 20 | Confidential original, thumbnail called publicly | Derived policy blocks |
| 21 | Redacted variant fails to generate | Never falls back to original |
| 22 | U-17's watermarked PDF cached for U-29 | Personalized bytes never reused |
| 23 | Unauthorized GET with `Range: bytes=0-1023` | Never returns 206 bytes |
| 24 | Authorized GET with valid Range | 206 for exact object/version |
| 25 | Unauthorized multi-range request | Zero parts returned |
| 26 | Unauthorized HEAD F-201 | No size/ETag leaked |
| 27 | Authorized HEAD F-101 | Metadata within policy scope |
| 28 | `If-None-Match` matches ETag for revoked caller | Never returns 304 reusing unauthorized cache |
| 29 | `If-Modified-Since` on out-of-tenant file | Deny before validators |
| 30 | `If-Range` with stale version | Does not skip authorization |
| 31 | Private response carries misconfigured `Cache-Control: public` | Test FAILS |
| 32 | CDN cache key contains fileId only, missing identity | Test catches cross-user leak |
| 33 | CDN runs authz only on cache MISS | Test FAILS when HIT skips authz |
| 34 | Private origin has public-read ACL | Configuration test FAILS |
| 35 | CDN signed cookie has cross-tenant wildcard | Scope test FAILS |
| 36 | CDN bypass via object storage hostname | Deny |
| 37 | F-P01 unpublished yet CDN still serves publicly | Purge/version contract checked |
| 38 | HTML file with tenant data inside public assets | Artifact scan FAILS |
| 39 | SPA fallback includes private pre-rendered JSON | Must not be published |
| 40 | Query path traversal probing config file | Blocked by server storage locator |
| 41 | Double-encoded traversal | Blocked after canonicalization |
| 42 | Symlink escaping private root | Does not open files outside root |
| 43 | Filename with CR/LF in `Content-Disposition` | Escaped/rejected, no header injection |
| 44 | Uploaded HTML disguised as PDF | No dangerous inline execution |
| 45 | Scripted SVG served on app origin | Sandboxed/forced download/isolated per policy |
| 46 | GET on quarantined upload | Blocked until safe/available |
| 47 | Upload PUT into another tenant's key | Signed upload scope blocks |
| 48 | Object v1 scanned, attacker swaps content v2 | v2 not treated as scanned |
| 49 | Client sends `storageObjectKey=F-201` | Server never signs/opens raw key |
| 50 | Client sends `tenantId=T-BETA` in body | Verified tenant unchanged |
| 51 | Same-tenant user lacking `attachment:download` | Deny |
| 52 | User holds `document:read` while policy forbids original download | Original denied |
| 53 | Deleted/quarantined resource | Download blocked |
| 54 | Suspended tenant | Blocked per policy |
| 55 | PDP returns Deny/NotApplicable | Zero bytes |
| 56 | PDP/PIP unavailable | Fail closed, no fallback to public URL |
| 57 | Stale policy version after classification change | Revalidation/freshness blocks |
| 58 | File metadata version changed between check and stream | Version binding/fencing per contract |
| 59 | Signed link raw signature in server logs | Redaction test FAILS |
| 60 | Download response leaks raw storage key | Locator never exposed |
| 61 | File list API returns out-of-scope F-102 | Denied/filtered |
| 62 | List COUNT/filenames include unauthorized files | Metadata not leaked |
| 63 | Atomic ZIP with one Denied file | No ZIP with forbidden data created |
| 64 | Partial ZIP with one Denied file | Includes allowed files only, hides denied names |
| 65 | Export job queued, actor role revoked before execution | Worker re-authorizes/leases per contract |
| 66 | Export completes, download permission revoked | File cannot be downloaded |
| 67 | Export file saved in public bucket | Configuration test FAILS |
| 68 | Signed URL issued but unused | Audits `SignedUrlIssued` only |
| 69 | Storage stream fails mid-transfer | Audits `PARTIAL/ABORTED`, never completed |
| 70 | HEAD leaks ETag out of scope while GET is blocked | Test FAILS |
| 71 | Service worker retains file across tenant switch | Never served out of scope |
| 72 | HLS manifest protected, segments public out of policy | Test FAILS |
| 73 | Image transformer receives arbitrary source URL | Rejected / SSRF prevention and asset policy |
| 74 | Viewer downloads signed URL and shares with another | Evaluate bearer capability, TTL/audience per contract |
| 75 | Support impersonation views privileged target's original file | Composite actor+subject+session policy |
| 76 | Tenant A audit reader queries tenant B download event | Deny |
| 77 | Audit contains raw session cookie/password | Test FAILS |
| 78 | Storage service holds global admin credential in handler | Least-privilege review FAILS |
| 79 | Private file GET has `Content-Type` mismatching content | Safe serving policy, nosniff |
| 80 | Public file switched to private, old direct URL requested | New requests blocked per purge/revocation contract |

### 26.1. Inspecting Byte Content, Not Just Status

A good test must confirm:

- Denied responses **return zero file bytes**; headers leak no filename/size/ETag if out of scope.
- Storage request logs show no unauthorized origin hits.
- No active signed URL is created when authorization Denies.
- CDN/cache hits also enforce the right policy.
- Derived files/thumbnails/previews leak no original data.
- DB/file state, share ACLs, publication status, and versions are consistent.
- Audits record `decisionId`/`effect`/`policyVersion` and true delivery outcomes.

**HTTP 403 from the API does not prove the resource is protected** if a direct static URL or CDN still returns 200.

### 26.2. Positive Tests Are Mandatory Too

Testing only Deny can accidentally lock out legitimate users. Positive tests must verify GET/HEAD/Range, valid viewer previews, signed capabilities within TTL, and public assets containing no private data. Run against authorized fixtures—never probe real users' data or other tenants outside test environments.

## 27. Example Integration Tests

Below are illustrative tests using `supertest` and hypothetical fixtures/test adapters; not standalone runnable code.

~~~ts
describe("Static resource authorization", () => {
  it("denies unauthorized private file content", async () => {
    const res = await request(app)
      .get("/api/tenants/T-ALPHA/attachments/F-102/content")
      .set("Authorization", "Bearer TEST_TOKEN_U17");

    expect([403, 404]).toContain(res.status);
    expect(res.text).not.toContain("PRIVATE_F102_BYTES");
    expect(await testStorage.issuedSignedGetCount("F-102")).toBe(0);
  });

  it("does not expose the same private object through static route", async () => {
    const res = await request(app).get("/uploads/F-102.pdf");

    expect([401, 403, 404]).toContain(res.status);
    expect(res.text).not.toContain("PRIVATE_F102_BYTES");
  });

  it("requires authorization even for HEAD and conditional requests", async () => {
    const a = await request(app)
      .head("/api/tenants/T-ALPHA/attachments/F-201/content")
      .set("Authorization", "Bearer TEST_TOKEN_U17");

    const b = await request(app)
      .get("/api/tenants/T-ALPHA/attachments/F-201/content")
      .set("Authorization", "Bearer TEST_TOKEN_U17")
      .set("If-None-Match", "KNOWN_ETAG_OF_F201");

    expect([403, 404]).toContain(a.status);
    expect([403, 404]).toContain(b.status);
    expect(a.headers.etag).toBeUndefined();
  });

  it("denies unauthorized range requests", async () => {
    const res = await request(app)
      .get("/api/tenants/T-ALPHA/attachments/F-201/content")
      .set("Authorization", "Bearer TEST_TOKEN_U17")
      .set("Range", "bytes=0-99");

    expect([403, 404]).toContain(res.status);
    expect(res.status).not.toBe(206);
  });

  it("does not issue a signed URL after a policy Deny", async () => {
    const res = await request(app)
      .post("/api/attachments/F-201/signed-download")
      .set("Authorization", "Bearer TEST_TOKEN_U17");

    expect([403, 404]).toContain(res.status);
    expect(await testStorage.issuedSignedGetCount("F-201")).toBe(0);
  });

  it("does not leak another tenant via audit endpoint", async () => {
    const res = await request(app)
      .get("/api/download-audit/AUD-T-BETA-1")
      .set("Authorization", "Bearer TEST_TOKEN_AUDITOR_ALPHA");

    expect([403, 404]).toContain(res.status);
    expect(res.text).not.toContain("BETA_PRIVATE_DOWNLOAD");
  });
});
~~~

### 27.1. Must Test Real CDNs and Origins, Not Just Express

Supertest runs usually bypass Nginx, CDNs, or real object storage. An integration/deployment suite in an authorized environment is needed to verify public origins, private bucket ACLs, edge auth **before cache hits**, signed link expiry, Range/HEAD/304, and post-unpublish purges. Never treat "Express tests PASS" as proof a bucket is private.

### 27.2. Testing DataLoaders / Image Transformers / Previews

A private file F-102 might be reachable via **/image/F-102/thumbnail** or **/preview/F-102**. Assert those paths also Deny and leak no cache/content when callers lack permission. For transformers taking URL inputs, test that arbitrary URLs are rejected without triggering server-side requests to non-allowlisted hosts.

### 27.3. Testing Streaming Errors and Outcomes

Simulate a storage stream failure after 4 KB: the client may receive partial bytes, yet auditing must not record **STREAM_COMPLETED**; collectors/outboxes must receive **PARTIAL/ABORTED** per contract. If the stream carries sensitive data, all emitted bytes must fall within a valid Permit decision at the defined emission time.

## 28. Exercise: Protected Invoice Download API with a Public Bucket

A team implemented this route:

~~~ts
app.get("/api/invoices/:id/download", requireAuthentication, async (req, res) => {
  const invoice = await db.invoices.findById(req.params.id);
  if (!invoice || !canReadInvoice(req.user, invoice)) {
    return res.sendStatus(403);
  }
  return res.redirect(invoice.publicPdfUrl);
});
~~~

Test data:

~~~text
Invoice I-101  tenant T-ALPHA  owner U-17  file F-101
Invoice I-201  tenant T-BETA   owner U-70  file F-201
publicPdfUrl(I-201) = https://static.example.invalid/invoices/I-201.pdf

GET /api/invoices/I-201/download -> 403 (U-17)
GET https://static.example.invalid/invoices/I-201.pdf -> 200
~~~

**Tasks:**

1. Analyze why access control still fails despite the API returning 403.
2. Identify at least **8 gaps** across routes/backend/storage/CDN.
3. Design a classification separating public CSS/JS from private invoices.
4. Propose both a download-proxy solution and a safer signed-URL solution.
5. Explain how to test HEAD/Range/304 and CDN cache hits.
6. Design file metadata with tenant, invoiceId, owner, classification, version, and objectKey.
7. Explain why CORS, UUIDs, and HTTPS do not solve the direct public path.
8. Propose revocation/unpublishing and note the limit on already-downloaded client copies.
9. Write 10 negative tests covering direct origin, signed URLs, caches, previews, and exports.
10. Design auditing distinguishing redirect/signed-URL issuance from bytes delivered.

### 28.1. Suggested Answers

**1.** Redirecting to a public bucket URL destroys protection. The API is only one path to the file; anyone with the direct URL needs no Permit.

**2.** `findById` is not tenant-scoped; `canReadInvoice` may lack the download action; redirecting to `publicPdfUrl`; public bucket policy; unauthenticated CDN; no revocation/TTL; no HEAD/Range policy; no field/privacy policy; no delivery audit; missing resource version; no content-safety checks.

**3.** Build CSS/JS may be public if free of secrets; invoices belong in private storage served under object/tenant policy.

**4.** Proxy: AuthN + verified tenant + metadata + PDP + stream from private origin. Signed link: broker authorizes then signs narrow method/key/version/TTL, storage stays private, and revocation limits are understood.

**5.** Authorize HEAD/Range/304; CDN edge auth before hits or disable shared private caching; verify direct origin is inaccessible.

**6.** File registry with `tenantId` + `fileId` + `invoiceId` + owner/project + `objectVersion` + classification + state + private `storageKey`.

**7.** CORS restricts browser JS, UUIDs only reduce ID guessing, and HTTPS protects transit. None grants permission.

**8.** Revoke grants, purge CDN, disable links/keys/versions per contract; never promise deletion of already-downloaded copies.

**9.** REST/HEAD/Range, static path, storage URL, cache hit, signed expiry/revocation, thumbnail, preview, export file, bucket ACL, and client tenant switching.

**10.** Separate `SignedUrlIssued`/`RedirectIssued` from `StreamStarted`/`StreamCompleted`/`StorageGet`; correlate `requestId`, actor, tenant, `fileId`/version, `decisionId`, and outcome. Logs never store raw signatures.

## 29. Static Resource Authorization Implementation Checklist

- [ ] Classify public build assets, published media, tenant-private files, and highly restricted artifacts.
- [ ] Never rely on filename/extension/UUID/path secrecy as permission.
- [ ] AuthN and verified tenant are independent of client-supplied `tenantId`.
- [ ] File metadata tracks tenant, parent resource, owner, project, classification, state, version, and storage locator.
- [ ] Dedicated download action, never inferred from generic read if domain policy separates them.
- [ ] Object-level, field/variant-level, tenant, and share ACLs enforced by PDP/PEP.
- [ ] No public static route points into a private root/bucket.
- [ ] Express, Nginx, CDN, and object storage origin have zero bypass paths.
- [ ] Nginx internal-only location is genuinely internal; storage locators are backend-verified.
- [ ] Storage buckets are private with least-privilege credentials and no anonymous GET.
- [ ] CDN edge authorizes before cache hits if private edge caching is used.
- [ ] Cache keys/variants partition by context or disable shared caching for private files.
- [ ] GET, HEAD, Range/206, If-Range, 304, and validators pass through the same authorization.
- [ ] Private responses carry appropriate cache/security headers and sanitized filenames.
- [ ] HTML/SVG/active uploads are served safely with origin isolation when needed.
- [ ] Clients cannot control arbitrary absolute paths, `storageKey`, or source URLs.
- [ ] Path canonicalization, symlinks, aliases, and traversal are tested.
- [ ] Presigned URLs/cookies bind object/method/version/expiry per provider capabilities.
- [ ] Signed capabilities have explicit TTL/risk/revocation contracts, never assumed one-time.
- [ ] Never log raw signed URLs, bearer tokens, secrets, or unneeded PII.
- [ ] Share/public publishing are separate actions requiring approval when classification dictates.
- [ ] Unpublishing/revocation plans cover CDN/thumbnail/cache purges and acknowledge client-copy limits.
- [ ] Previews/thumbnails/transcodes inherit or enforce policies matching the source.
- [ ] Uploads enforce tenant/size/type/quotas, quarantine/scanning, and content version binding.
- [ ] File lists/counts/searches/manifests leak no out-of-scope metadata.
- [ ] Batch ZIPs/exports enforce item-scoped policies and explicit atomic/partial semantics.
- [ ] Export outputs are new private objects with separate download permissions and expiry.
- [ ] Workers verify job origin, actor, tenant, action, revocation, and idempotency.
- [ ] Service workers/Cache Storage never reuse private data across users/tenants.
- [ ] Fail closed when PDP/PIP/storage policy is unavailable; never fall back to public URLs.
- [ ] Audits distinguish decisions, capability issuance, and stream started/completed/aborted accurately.
- [ ] Audit APIs/exports enforce object/tenant/field authorization and retention.
- [ ] Integration tests traverse real Nginx/CDN/origins, not merely API unit tests.
- [ ] Negative tests assert **zero bytes and zero sensitive metadata returned after Deny**.
- [ ] Monitoring detects public origins, private cache leaks, signed URL leaks, stale policies, and scan bypasses.

## Key Takeaways

**Static resources are not public by default.** An invoice PDF, attachment, thumbnail, video, export, or backup—even when read from files or buckets—must still pass authorization matching **subject – action – resource – context**. Browser login, UUIDs, CORS, HTTPS, unguessable paths, and middleware on a separate API **cannot protect a static URL that clients can request directly**.

Classify public vs. private from the design phase, keep private origins non-public, check permissions before streaming or issuing signed capabilities, bind object/tenant/version/variant, protect GET/HEAD/Range/304, prevent cache and derived-asset leaks, and audit issued capabilities separately from actual bytes delivered. **Final verification criterion: whenever a caller lacks Permit, no Web, CDN, worker, or storage path can emit bytes or sensitive metadata for that resource.**
