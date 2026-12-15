# Storage outside web root — storing private files, separating uploaded data from public web resources

> **Chapter:** Files and paths  
> **Lesson:** Storage outside web root  
> **Scope:** Application Security — Injection Prevention  
> **Focus:** Files supplied by users or external systems must be stored where **the web server does not serve them directly**, unless a public-serving policy is explicitly designed.

## Learning objectives

After this lesson, you can:

1. Explain **web root/document root**, static directories, private upload storage, and the difference between **filesystem paths** and **public URLs**.
2. Describe why placing untrusted files inside directories served directly by a web server can lead to **data exposure, stored XSS, server-side code execution, file overwrites**, or authorization bypasses.
3. Design a **private storage outside web root** architecture using internal identifiers and download endpoints enforcing authentication/authorization.
4. Configure **filesystem permissions, container volume mounts, reverse proxy/static aliases, and object storage access** per least privilege.
5. Distinguish **storing outside web root** from path traversal prevention, file type validation, malware scanning, output encoding, `Content-Disposition`, and SSRF defense.
6. Write and analyze secure upload/download examples in **Node.js, Python, Java, Go, ASP.NET Core, and PHP**.
7. Apply **bounded streaming**, random storage keys, metadata records, atomic publishing, and tenant-level permission checks without concatenating `originalFilename` directly into filesystem paths.
8. Build a test matrix proving files cannot be accessed via static URLs, cannot be executed, and only authorized principals can download them.

## 1. What is storage outside web root?

The **web root** (or **document root**) is the location a web server or framework static middleware uses to serve resources over URLs without per-resource authorization logic.

For example, configuration may map:

```text
Filesystem path                     URL
/opt/app/public/logo.png        ->  /logo.png
/opt/app/public/style.css       ->  /style.css
```

If an application saves user-uploaded images, PDFs, or documents inside `/opt/app/public/uploads/` and the web server serves that directory automatically, anyone who knows or guesses the URL can access the resource—**unless the static serving layer explicitly enforces protections**.

**Storage outside web root** means placing files in an **area not mapped as public web resources**:

```text
/opt/app/
├── public/                 # Web server serves only approved static files
│   ├── assets/
│   └── index.html
└── private-storage/        # No public static mapping
    └── uploaded-files/
```

**Important:** Merely moving files into a folder named `private-storage` does not automatically make them private. You must verify web server, application, container, CDN, proxy, filesystem permission configurations, and all remaining download paths.

## 2. Why is storage location a security boundary?

Uploaded data is originally just **bytes**. Risk increases when a web server, framework, or browser **interprets those bytes in a different context**.

A user might upload files containing:

- HTML, SVG, or content browsers can treat as active content.
- Template syntax, server-side scripts, or configurations processed by a special handler.
- Sensitive files holding personal data or business secrets.
- Huge files, archives, or complex formats requiring scanning/conversion.
- Filenames containing path separators, unusual Unicode, or control characters.

If files reside inside a public web directory, the **distribution path** can bypass API permission checks and validation. In insecurely configured stacks, file extensions or handler mappings can even cause contents to be **executed** rather than merely downloaded.

**Storage outside web root reduces the chance of the server unexpectedly serving or interpreting files.** It does not solve every upload vulnerability, yet forms an essential defensive boundary.

## 3. Flawed architecture vs. recommended architecture

### Risky approach

```mermaid
flowchart LR
    U[User upload] --> A[Upload API]
    A --> W[public/uploads/original-name]
    W --> S[Static web server]
    S --> X[Direct URL access bypassing AuthZ]
    X --> B[Browser / downloader]
```

Warning signs:

- API produces predictable URLs like `/uploads/{filename}`.
- Users choose on-disk filenames themselves.
- Upload folder resides inside `public/` or `wwwroot/`.
- Static middleware/web server serves files immediately upon write.
- A download endpoint exists, yet the public URL still works and bypasses permissions.

### Recommended approach

```mermaid
flowchart LR
    U[Upload request] --> A[Authentication + input limits]
    A --> V[Validate + scan + quarantine]
    V --> P[Private storage outside web root]
    P --> M[Metadata DB: owner/tenant/status]
    D[Download request with fileId] --> Z[AuthN/AuthZ + status check]
    M --> Z
    Z --> R[Private file streaming]
    P --> R
    R --> C[Client receives response]
```

In the recommended architecture:

1. Clients send **file data and business metadata**, never choosing filesystem paths.
2. The server verifies authentication, upload permissions, file size/type, and quotas.
3. The server generates a **storage key independent of the client filename**.
4. Files are placed in a **private/quarantine location**.
5. After validation/scanning, the metadata DB marks the resource downloadable if policy is satisfied.
6. Clients receive only an **opaque file ID**.
7. Downloads always pass through **authorization** and server-controlled response headers; no public alias maps to private storage.

## 4. Threat model: what is protected?

| Asset | Risk if left public | Primary control |
| --- | --- | --- |
| Non-public avatars | Outsiders knowing URL read content | Private bucket/path or intentional publishing |
| Invoices, contracts, records | Cross-tenant data exposure | Object-level AuthZ + private storage |
| HTML/SVG documents | Stored XSS / active content in browser | Private download + safe content handling |
| Script/template uploads | Interpreted by server handlers if misconfigured | Keep out of executable/static handler paths |
| Raw files awaiting scan | Malware distribution prior to scan | Separate quarantine + status |
| Arbitrary filenames | Path traversal/overwrite | Random storage keys + path APIs |
| Huge/deeply compressed files | Memory/disk/CPU DoS | Quotas, streaming limits, decompression caps |
| Log/report exports | Data leakage via guessable links | Authorization + TTL/controlled downloads |
| Storage configs and credentials | Secret exposure | OS permissions, IAM, no public mapping |

This lesson focuses on **file storage location and delivery paths**; scanning, auth, file validation, and URL policies are mandatory complementary layers where applicable.

## 5. Easily confused terms

| Term | Meaning |
| --- | --- |
| **Document root/web root** | Directory mapped by the web server to URL resources |
| **Static directory** | Directory automatically served by middleware/frameworks |
| **Private storage** | File store with no default public direct-access path |
| **Quarantine storage** | Holding area awaiting scan/validation, not publicly downloadable |
| **Object storage bucket** | Object store with dedicated keys/ACLs/IAM/policies |
| **Storage key** | Object/file identifier inside backend storage |
| **Original filename** | Client-declared name; untrusted data |
| **File ID** | Metadata DB ID used by APIs to locate files after permission checks |
| **Signed URL** | Tokenized/signed URL granting scoped, time-limited access per provider policy |
| **Static alias** | Extra mapping from a URL prefix to a filesystem path |

A file **outside `public`** can still be served directly if an Nginx `alias`, Apache `Alias`, framework route, CDN origin, or another file server points to it. Hence **auditing all public mappings** is crucial.

## 6. The web root is not always named `public` or `wwwroot`

Across stacks, directories and mechanisms vary:

- Nginx `root`/`alias`.
- Apache `DocumentRoot`/`Alias` along with handler configuration.
- Express `express.static(...)`.
- Django static/media serving and built-in dev servers.
- Spring Boot `/static`, `/public`, `/resources`, or custom resource handlers.
- ASP.NET Core `wwwroot` and `UseStaticFiles`.
- PHP apps hosted in `public_html` or `htdocs`.
- CDNs, public object-storage buckets, or image transformation services.

**Never hardcode a directory list and assume everything else is safe.** Any storage path mapped to URLs by a web server or middleware without authorization becomes a public distribution surface.

### Two review questions

1. **Who can read bytes over URL paths?** Not only endpoints, but aliases, CDN caches, signed URLs, and public buckets.
2. **Who interprets those bytes and in what mode?** Static download, HTML/SVG rendering, script handlers, template engines, or file converters?

## 7. Storing outside web root differs from hiding URL names

Changing `/uploads/` to `/f/9b38c...` makes URLs harder to guess, yet does not replace **authentication/authorization**.

An unguessable URL can leak via:

- Browser history, referrers, logs, or analytics.
- Forwarded chats/emails.
- Screenshots and clipboards.
- Backend responses or shared caches.
- Other staff permitted to view metadata.

For private documents, **never rely on URL secrecy as the sole control**. When delivering files via signed URLs, the URL acts as a **bearer capability**; constrain its lifetime, scope, permissions, and sharing behavior.

## 8. Uploaded bytes must always be treated as untrusted data

An upload request can carry:

```http
POST /api/files HTTP/1.1
Content-Type: multipart/form-data; boundary=...

[multipart metadata + file bytes]
```

Values from the request:

- Multipart `filename`.
- Client-declared `Content-Type`.
- Extension, magic bytes, file contents.
- Form fields `folder`, `tenantId`, `documentType`.
- External URLs or related IDs.

They **never carry authority to pick write destinations, system names, access rights, or serving modes**.

### Never use original filenames as storage keys

```javascript
// DO NOT: external data chooses the destination path.
const destination = path.join(uploadDir, req.file.originalname);
await fs.promises.writeFile(destination, req.file.buffer);
```

This pattern risks overwrites, path traversal, or OS/framework filename quirks. Some upload middleware sanitizes names, yet **never base architectural security on implicit assumptions about middleware**.

Better: store files under **random server-generated IDs** and preserve original names in policy-governed metadata.

## 9. Storage keys, file IDs, and original filenames are three distinct concepts

Example metadata record:

```json
{
  "fileId": "f_481",
  "tenantId": "tenant_42",
  "ownerId": "user_7",
  "storageKey": "6dc02d3a-f4ed-4ba0-b1dd-9d39853b5d66",
  "originalName": "hop-dong-thang-11.pdf",
  "detectedMediaType": "application/pdf",
  "sizeBytes": 482190,
  "status": "READY"
}
```

- `fileId`: API/DB ID used to look up the resource.
- `storageKey`: **server-generated** object or filename, never taken from queries.
- `originalName`: display/download metadata only, never used as a filesystem path.
- `tenantId`/`ownerId`: binds permissions to the authentication context.
- `status`: processing/quarantine state.
- `detectedMediaType`: result of proper inspection, never blindly trusting multipart headers.

**Never expose `storageKey` or absolute paths unless required by the API.** Even with a storage key, callers must pass authorization.

## 10. Principles for placing private directories

A Linux example:

```text
/srv/myapp/
  public/                   # App CSS/JS/static images only
  config/                   # App config
/var/lib/myapp/
  private-uploads/          # Approved uploads, no static mapping
  quarantine/               # Uploads awaiting scan, never served
```

Key considerations:

1. **Separate from deployed code and web root**, avoiding accidental publishing on releases.
2. No symlinks or static aliases from public paths to private storage.
3. OS service identity holds only needed privileges, typically read/write within specific directories.
4. No execute permissions and no script-handler mappings on upload directories.
5. Cap object counts/sizes and monitor disk usage.
6. Separate serving policies for quarantine vs. ready files.
7. Never use shared temporary directories as long-term storage.
8. Manage backups and retention per data classification.

**Example paths are not mandatory locations.** Windows, containers, serverless, and PaaS use different filesystem layouts. **The standard is having no public static routes and no privilege escapes**, not one specific path string.

## 11. Only proper filesystem permissions make the boundary solid

At the OS level, verify:

- Which user/group runs the web server?
- Which user/group runs the application?
- Which process writes uploaded files?
- Which process scans for malware or generates thumbnails?
- Which process may read private files?
- Do container sidecars or jobs mount that volume?
- Do parent directory permissions allow traversal?
- Do ACLs or other policies grant overly broad access?

A separation model:

```text
Web static server identity:
  read /srv/myapp/public
  no direct access /var/lib/myapp/private-uploads

Application identity:
  read/write private-uploads (as needed)
  read public assets when needed

Scanner identity:
  read quarantine
  write scan result/status per workflow
```

**Splitting into separate OS users is not mandatory** in every deployment, yet privilege separation provides strong defense in depth. When web server and app share one user, the critical rule remains **configuring zero direct static serving** and enforcing permissions/logic properly.

### Umask and newly created file permissions

New files and directories require restrictive environment-appropriate permissions. On Linux, files are commonly created owner-only read/write, e.g., `0600`, alongside a safe umask. Still, **OS permissions do not replace metadata authorization** across tenants sharing one service identity.

## 12. "No execute" does not stop public file reads

A common misconception is that removing executable bits or mounting upload folders `noexec` stops web-based execution.

In reality:

- For many server-side script engines, whether a handler **reads and interprets a file as script** does not depend solely on the file's execute bit.
- `noexec` curbs certain direct executions yet does not stop interpreters like PHP/Python/Node from reading files as code.
- If the server exposes HTML/SVG to browsers, browsers can still execute active content regardless of OS `noexec`.
- If a download route returns private files with an inappropriate `Content-Type`/`Content-Disposition`, browsers can treat them as active documents.

**Root fix:** Never place uploads where servers map script/static handlers; use private storage, download endpoints, and browser content-handling policies. `noexec` is an extra layer, never a standalone solution.

## 13. How do MIME types, extensions, and "fake images" relate?

A file named `photo.jpg` or multipart `Content-Type: image/jpeg` **does not prove** the bytes are valid JPEG. Yet even when the file type is verified, placing it under a static public path can still leak private data.

Upload policies should:

1. Define business-permitted file types.
2. Check extensions appropriately, never relying on them alone.
3. Verify MIME/signatures and contents with specialized parsers where required.
4. Bound sizes, nesting depths, page counts, and metadata.
5. Scan for malware or run CDR when risk warrants it.
6. Hold files in **private/quarantine** until validation completes.
7. When generating thumbnails/previews, use updated libraries in sandboxes as needed.
8. Never move files to public serving unless business rules explicitly make them public.

**Storage outside web root does not replace content validation**, and content validation does not authorize static public access.

## 14. Stateful upload workflow

A controllable workflow:

```text
RECEIVING → QUARANTINED → SCANNING → READY
                   |            |
                   v            v
                REJECTED      REJECTED
                               |
                               v
                            DELETED
```

**State meanings:**

- `RECEIVING`: bytes being written, incomplete object.
- `QUARANTINED`: write finished, awaiting scan/policy checks.
- `SCANNING`: undergoing content inspection or required transforms.
- `READY`: approved metadata, downloadable by authorized callers.
- `REJECTED`: never served; deleted or retained as sample per policy.
- `DELETED`: no longer accessible, queued for cleanup.

Never decide downloadability solely by checking whether a file "exists." **Download endpoints must check status.** Partially written or pending-scan files must never be served via public URLs.

## 15. Atomic writes and avoiding half-written files

Never write files straight into a public/ready path and scan afterward. If upload or scan fails mid-way, callers can observe incomplete files.

A better workflow:

1. Generate a random storage key.
2. Write to a **private quarantine path** via exclusive file creation, disallowing overwrites.
3. Stream bytes with hard caps and error checks.
4. Sync/close files per durability needs.
5. Verify content type and run scanning.
6. Update metadata to `READY` only after all checks pass.
7. If moving between two directories on the same filesystem, use **renames with appropriate atomic semantics**.
8. On object stores or across filesystems, use **metadata status publishing** rather than assuming atomic renames.
9. Clean up orphaned files or aborted jobs via reconciliation.

**Renames are atomic only under specific filesystem/API conditions.** Never generalize atomicity across volumes, network shares, or multipart object uploads.

## 16. Directory traversal: storage outside web root does not fix path injection

If code lets clients specify paths, it can still read/write outside the intended zone even when the base directory lies outside the web root.

```python
# DO NOT: user_name comes from request.
destination = PRIVATE_DIR / user_name
destination.write_bytes(uploaded_bytes)
```

Inputs can contain `..`, path separators, absolute path syntax, or OS-specific quirks. Even a benign-looking path can cross a symlink/mount/junction to another location.

**Prefer never accepting user paths**: use random storage keys, server-chosen partitions/namespaces, and metadata DB lookups. When relative paths are truly needed, enforce a policy-driven resolver, path validation, **and** filesystem race defenses.

### Never rely on string prefixes alone

```javascript
// UNSAFE: rawPath is an unparsed string.
if (candidate.startsWith(baseDir)) {
  // Can match a sibling directory sharing the same prefix.
}
```

For path traversal, string normalization and lexical containment catch some bugs yet cannot prove the real file stays inside base when symlinks, hardlinks, or races exist. High-risk apps need **handle-based filesystem operations** and privilege isolation.

## 17. Symlinks, TOCTOU, and filesystem races

Suppose an application:

1. Verifies a path lies inside a private directory.
2. Pauses briefly before opening.
3. Another process swaps the path or a component for a symlink.
4. The application opens the path and accesses another location.

This is **time-of-check to time-of-use (TOCTOU)**.

### Mitigations

- Disallow users from writing/modifying directory entries in private storage namespaces.
- Server-generated filenames opened with exclusive creation.
- Restrict symlink following where OS/APIs support it.
- Use directory file descriptors and `openat`/`openat2`-style APIs with appropriate resolver constraints on Linux when needed.
- Maintain ownership and permissions across all parent directories.
- Never resolve a path beforehand and treat that string as immutable if directories can mutate.
- For object storage, enforce validated keys/namespaces and IAM policies rather than mechanically applying symlink mental models.

**Not every application needs custom low-level syscalls.** In most systems, the best architecture is a **storage namespace where attackers cannot alter directory entries**, random keys, scoped service identities, and authenticated downloads.

## 18. Never use `originalFilename` as the physical filename

Upload middleware typically provides `originalname` or client `filename`. That is **display metadata**, not a storage identifier.

Issues:

- Path separators `/` or `\`.
- Dot segments, absolute paths, drive letters.
- Name collisions overwriting older files.
- Unicode normalization and case-insensitive filesystems.
- NUL/control chars, reserved names, or OS-dependent trailing spaces/dots.
- Misleading extensions like `.pdf.html`.
- Extremely long values causing errors/DoS.
- Characters risking HTTP header injection in `Content-Disposition`.
- Characters causing XSS when rendered in UIs.

Save under server-generated keys such as random UUIDs; enforce bounds and escaping on metadata names when displaying/serializing. **Original names determine neither permissions, storage locations, nor MIME types.**

## 19. Node.js/Express: separating public assets from private upload directories

An Express app serving frontend assets:

```javascript
import express from "express";
import path from "node:path";

const app = express();
const PUBLIC_DIR = "/srv/myapp/public";

// Expose only intentionally published resources via static middleware.
app.use("/assets", express.static(path.join(PUBLIC_DIR, "assets")));
```

**Do not configure:**

```javascript
// DO NOT do this for private files:
app.use("/uploads", express.static("/var/lib/myapp/private-uploads"));
```

The second line turns a "private" folder into a **public static access** surface. Directory names convey zero security if middleware maps URLs to them.

### Uploading with server-generated keys

Example using `multer` and `fs/promises` illustrating private storage for small uploads:

```javascript
import crypto from "node:crypto";
import fs from "node:fs/promises";
import path from "node:path";
import multer from "multer";

const PRIVATE_DIR = "/var/lib/myapp/quarantine";
const MAX_FILE_BYTES = 2_000_000;

const upload = multer({
  storage: multer.memoryStorage(),
  limits: {
    files: 1,
    fileSize: MAX_FILE_BYTES,
    fields: 5
  }
});

app.post("/api/files",
  requireAuthenticatedUploader,
  upload.single("file"),
  async (req, res, next) => {
    if (!req.file) {
      return res.status(400).json({ error: "FILE_REQUIRED" });
    }

    // req.file.originalname is metadata ONLY.
    const fileId = crypto.randomUUID();
    const diskName = fileId + ".bin";
    const destination = path.join(PRIVATE_DIR, diskName);

    let handle;
    let created = false;
    try {
      // Directory pre-created and permission-locked at deploy time.
      // Clean up only if this exact request created the file.
      handle = await fs.open(destination, "wx", 0o600);
      created = true;
      await handle.writeFile(req.file.buffer);
      await handle.close();
      handle = undefined;

      // Assumed: persist DB record in QUARANTINED state,
      // taking tenant/owner from authenticated context.
      await insertQuarantinedFileRecord({
        fileId,
        storageKey: diskName,
        ownerId: req.auth.userId,
        tenantId: req.auth.tenantId,
        sizeBytes: req.file.size
      });

      res.status(202).json({ fileId, status: "QUARANTINED" });
    } catch (err) {
      if (handle) await handle.close().catch(() => {});
      if (created) await fs.unlink(destination).catch(() => {});
      next(err);
    }
  }
);
```

**This is an integration pattern, not a complete production endpoint.** `requireAuthenticatedUploader` and `insertQuarantinedFileRecord` are assumed helpers the app must implement. Handle Multer errors explicitly, cap **total HTTP bodies** at the gateway, handle transactions/scans, inspect content bytes, and enforce quotas. `memoryStorage` holds bytes in RAM, suiting only small files under bounded concurrency; stream large files to private quarantine storage with hard caps.

**Key safeguards:**

- `PRIVATE_DIR` sits outside `PUBLIC_DIR` with zero static mapping.
- `diskName` is server-generated, independent of `originalname`.
- `fs.open(..., "wx")` requires new creation and fails on existing names rather than overwriting.
- `mode: 0o600` is a POSIX creation hint; actual permissions depend on OS/umask/ACLs.
- API returns `fileId`, never a public static URL.
- Initial state is `QUARANTINED`, never auto-publishing uploaded data.

### Error and cleanup notes

Here, catches can occur after writing the file yet before persisting to DB. Cleanup removes the file to curb orphans, yet production also needs reconciliation for process crashes, DB timeouts, and scan jobs. Never delete another tenant's existing file on a key-collision bug; `wx` and strong random keys minimize that surface.

## 20. Node.js/Express: authorized download endpoint

A download endpoint must accept **fileId**, verify metadata permissions, and only then open the private file.

```javascript
import fsSync from "node:fs";
import fs from "node:fs/promises";
import path from "node:path";
import { pipeline } from "node:stream/promises";

const READY_DIR = "/var/lib/myapp/private-uploads";

app.get("/api/files/:fileId/download",
  requireAuthenticatedUser,
  async (req, res, next) => {
    try {
      const fileId = req.params.fileId;

      if (!/^[0-9a-f-]{36}$/i.test(fileId)) {
        return res.sendStatus(404);
      }

      // Must filter by principal/tenant in DB or auth service.
      const record = await findAuthorizedReadyFile({
        fileId,
        userId: req.auth.userId,
        tenantId: req.auth.tenantId
      });

      if (!record) return res.sendStatus(404);

      // StorageKey must be server-generated, never raw URL/path.
      if (!/^[0-9a-f-]{36}[.]bin$/i.test(record.storageKey)) {
        throw new Error("INVALID_STORAGE_KEY");
      }

      const diskPath = path.join(READY_DIR, record.storageKey);
      const stat = await fs.stat(diskPath);
      if (!stat.isFile()) return res.sendStatus(404);

      res.status(200);
      res.setHeader("X-Content-Type-Options", "nosniff");
      res.setHeader("Cache-Control", "private, no-store");

      // Framework formatter handles Content-Disposition.
      res.attachment(record.safeDownloadName || "download.bin");
      // res.attachment may infer Content-Type from extension;
      // enforce octet-stream policy after calling it.
      res.setHeader("Content-Type", "application/octet-stream");
      await pipeline(fsSync.createReadStream(diskPath), res);
    } catch (err) {
      // Once headers/stream start, cannot send a fresh 500 JSON.
      if (res.headersSent) {
        res.destroy(err);
      } else {
        next(err);
      }
    }
  }
);
```

**Assumed functions** `requireAuthenticatedUser` and `findAuthorizedReadyFile` must enforce real authorization. `safeDownloadName` is a policy-processed display name, **not a path**. In this snippet, `stat` followed by `createReadStream` leaves a TOCTOU window; it is appropriate only when `READY_DIR` is exclusively application-managed with no attacker ability to alter directory entries.

In systems where actors can swap files/symlinks, open via handles with appropriate no-follow/resolution constraints, check metadata on the **opened file handle**, and stream from that exact handle instead of relying on pre-open `stat`.

### Where must permissions be checked?

- The API may require login, yet **login alone is insufficient**.
- Verify `tenantId` and object-level permissions.
- Never serve files in `QUARANTINED`/`REJECTED` states.
- Deleted files or revoked permissions must immediately block downloads.
- If using CDNs/signed URLs, account for cache/TTL after revocation.
- Never treat guessable IDs as proof of permission.

## 21. Python/FastAPI: streaming uploads into private directories

Synchronous FastAPI endpoint demonstrating **exclusive open** and byte limits. The directory must be created and permission-locked **at deployment**:

```python
import os
import secrets
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, UploadFile

app = FastAPI()
QUARANTINE_DIR = Path("/var/lib/myapp/quarantine")
MAX_FILE_BYTES = 2_000_000
CHUNK_SIZE = 64 * 1024

@app.post("/api/files")
def upload_private_file(file: UploadFile = File(...)):
    # Authentication/tenant quota middleware must precede this route.
    storage_key = secrets.token_hex(16) + ".bin"
    destination = QUARANTINE_DIR / storage_key

    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    fd = os.open(destination, flags, 0o600)

    total = 0
    try:
        with os.fdopen(fd, "wb") as output:
            while True:
                chunk = file.file.read(CHUNK_SIZE)
                if not chunk:
                    break

                total += len(chunk)
                if total > MAX_FILE_BYTES:
                    raise HTTPException(413, "File too large")

                output.write(chunk)

        if total == 0:
            raise HTTPException(400, "Empty file not allowed")

        # Do not serve directly; update DB/quarantine
        # and trigger scan in real implementations.
        return {
            "storageKeyForDemo": storage_key,
            "status": "QUARANTINED"
        }
    except Exception:
        destination.unlink(missing_ok=True)
        raise
    finally:
        file.file.close()
```

**Limitations of this snippet:**

1. It **omits authentication, tenant authorization, metadata DB, and malware scanning**, so never copy it as a live public endpoint.
2. It returns `storageKeyForDemo` for illustration; **production should return only an opaque `fileId`**, keeping storage keys internal.
3. FastAPI/Starlette may spool uploads into temporary storage during multipart parsing. To block giant uploads, enforce **gateway/body limits prior to multipart parsing**, not solely inside the route.
4. Ensure `QUARANTINE_DIR` has restrictive permissions and **cannot be altered by other users**.
5. `os.O_EXCL` prevents name collisions; in environments with symlinks/attacker-writable directories, add no-follow/`dirfd`-based operations.
6. `Path.unlink(missing_ok=True)` requires a supporting Python version; crash-time cleanup/DB reconciliation needs a background job.
7. Under high traffic, use appropriate streaming architectures, concurrency caps, and timeouts rather than unbounded blocking disk I/O.

The core takeaway is that **files are never written into framework static directories**, while metadata and authorization remain separate checks.

## 22. Django: `MEDIA_ROOT` is not automatically private

In Django, settings like `MEDIA_ROOT` and `MEDIA_URL` handle uploaded content, yet **actual access depends on how the storage backend and web server are configured**.

Risky example:

```python
# Illustrative: when nginx/apache or the app maps /media/ publicly,
# files under MEDIA_ROOT can be downloaded directly.
MEDIA_ROOT = "/var/www/app/media"
MEDIA_URL = "/media/"
```

When business data includes invoices, contracts, or private images, do not rely on default `MEDIA_ROOT` and statically serve everything.

### Recommended design

- Use a dedicated **private storage backend** with no public mapping.
- Store `FileField`/storage-key metadata without exposing public `.url` links for private objects.
- Implement an **authenticated view** verifying object permissions and streaming the file.
- Use private object-storage backends with S3-compatible providers.
- Separate `public media` and `private media` into two explicit **storage policies**.
- Never use the dev helper `django.conf.urls.static.static` as a production mechanism for private files.
- When using Nginx `X-Accel-Redirect` or Apache `X-Sendfile` for performance, ensure the target mapping is **internal/protected** and headers are emitted only after AuthZ.

**Django's storage API abstracts file access, yet never authorizes individual files.** Enforce authorization in views/services and bucket/CDN policies.

## 23. Java/Spring Boot: storing outside static resource locations

Spring Boot serves static resources from framework- or app-configured locations. Never place private uploads on those paths.

Java example using `Files.newOutputStream` to create a file under a server-generated name:

```java
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.UUID;
import org.springframework.web.multipart.MultipartFile;

public final class PrivateFileWriter {
    private static final Path QUARANTINE =
        Path.of("/var/lib/myapp/quarantine");
    private static final long MAX_BYTES = 2_000_000L;

    public static String save(MultipartFile upload) throws Exception {
        if (upload.isEmpty() || upload.getSize() > MAX_BYTES) {
            throw new IllegalArgumentException("Invalid upload size");
        }

        String storageKey = UUID.randomUUID() + ".bin";
        Path target = QUARANTINE.resolve(storageKey);

        long total = 0;
        boolean created = false;
        try {
            try (InputStream in = upload.getInputStream();
                 OutputStream out = Files.newOutputStream(
                     target,
                     StandardOpenOption.CREATE_NEW,
                     StandardOpenOption.WRITE)) {
                created = true;
                byte[] buffer = new byte[64 * 1024];
                int count;

                while ((count = in.read(buffer)) != -1) {
                    total += count;
                    if (total > MAX_BYTES) {
                        throw new IllegalArgumentException("File too large");
                    }
                    out.write(buffer, 0, count);
                }
            }
        } catch (Exception err) {
            // If CREATE_NEW failed because the name existed,
            // never delete the pre-existing file.
            if (created) Files.deleteIfExists(target);
            throw err;
        }

        // Persist DB metadata, scan, and publish status in real apps.
        return storageKey;
    }
}
```

This is an educational helper **omitting authentication, DB metadata, virus scanning, schema/MIME checks, ownership, and request limits**. `MultipartFile.getSize()` is only an early check, not a substitute for hard caps in the streaming loop.

**Regarding permissions:** `Files.newOutputStream` creates files with permissions governed by filesystem/umask. On POSIX systems needing strict `0600`, consider `Files.newByteChannel` with `PosixFilePermissions`/`FileAttribute` at creation; on Windows, configure appropriate ACLs. The directory must be pre-created and non-public.

Never point `ResourceHandler` or `addResourceLocations` directly at private quarantine/ready directories. For downloads, controllers/services must **look up authorized metadata before opening resources**.

## 24. Java downloads: serve only authorized resources

A Spring controller can return `ResponseEntity<Resource>`, yet permissions must still be verified upfront:

```java
@GetMapping("/api/files/{fileId}/download")
public ResponseEntity<Resource> download(
        @PathVariable String fileId,
        Authentication principal) throws Exception {

    // Pseudocode: service returns record only if owned/accessible
    // by principal and status == READY.
    FileRecord record =
        fileService.requireAuthorizedReadyFile(fileId, principal);

    Path path = privateFileStore.resolveServerKey(
        record.getStorageKey()
    );

    Resource resource = new FileSystemResource(path);

    return ResponseEntity.ok()
        .header("X-Content-Type-Options", "nosniff")
        .header("Cache-Control", "private, no-store")
        .header("Content-Disposition",
            safeContentDispositionBuilder(record.getDisplayName()))
        .contentType(MediaType.APPLICATION_OCTET_STREAM)
        .body(resource);
}
```

**Integration pseudocode:** `FileRecord`, `fileService`, `privateFileStore`, and `safeContentDispositionBuilder` are application components you must implement. Never let callers choose `storageKey` directly. In real implementations:

- Validate `fileId` and metadata.
- Enforce AuthZ per principal, tenant, resource, and status.
- Open files without following out-of-policy symlinks if the threat model requires.
- Prevent private files from being served via another static handler.
- Handle objects deleted between check and stream.
- Use a standard builder for `Content-Disposition`; avoid concatenating raw filenames into headers.
- Test authorization across two tenants.

## 25. Go `net/http`: exclusive create in a private directory

Go's `os`, `path/filepath`, and `crypto/rand` packages help construct random storage keys.

```go
package files

import (
    "crypto/rand"
    "encoding/hex"
    "errors"
    "io"
    "os"
    "path/filepath"
)

const (
    maxFileBytes = 2_000_000
    privateDir = "/var/lib/myapp/quarantine"
)

func SavePrivate(src io.Reader) (string, error) {
    var nonce [16]byte
    if _, err := rand.Read(nonce[:]); err != nil {
        return "", err
    }
    key := hex.EncodeToString(nonce[:]) + ".bin"
    path := filepath.Join(privateDir, key)

    file, err := os.OpenFile(
        path, os.O_WRONLY|os.O_CREATE|os.O_EXCL, 0600)
    if err != nil {
        return "", err
    }

    total, copyErr := io.CopyN(file, src, maxFileBytes+1)
    closeErr := file.Close()

    if copyErr != nil && !errors.Is(copyErr, io.EOF) {
        _ = os.Remove(path)
        return "", copyErr
    }
    if total == 0 || total > maxFileBytes {
        _ = os.Remove(path)
        return "", errors.New("invalid file size")
    }
    if closeErr != nil {
        _ = os.Remove(path)
        return "", closeErr
    }
    return key, nil
}
```

**Limitations:**

- This helper writes a stream already bounded by the HTTP layer, without handling authorization/metadata.
- HTTP handlers need `http.MaxBytesReader` and multipart size/field caps. `ParseMultipartForm(maxMemory)` **is not a total request limit**; it primarily governs how much multipart data is buffered in RAM.
- `io.CopyN(..., maxFileBytes+1)` catches oversized payloads, yet request bodies may already have been parsed/spooled if the HTTP layer lacks limits.
- `0600` is a POSIX-style mode; Windows ACLs differ.
- Directory must stay outside static roots and not be attacker-writable.
- When unread trailing bytes remain in the source stream, handlers must stop/close cleanly to avoid tying up resources.
- Scanning, DB transactions, and status publishing are separate steps.

## 26. ASP.NET Core: never save inside `wwwroot`

In ASP.NET Core, `IWebHostEnvironment.WebRootPath` typically points to the static web assets directory such as `wwwroot`. Never use this path to store private documents.

Educational helper/controller example:

```csharp
using System;
using System.IO;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Http;
using Microsoft.AspNetCore.Mvc;

[ApiController]
[Route("api/files")]
public class FilesController : ControllerBase
{
    private const long MaxBytes = 2_000_000;
    private readonly string _privateRoot =
        "/var/lib/myapp/quarantine";

    [HttpPost]
    [RequestSizeLimit(MaxBytes + 100_000)]
    public async Task<IActionResult> Upload(
        IFormFile file, CancellationToken cancellationToken)
    {
        // Authorization and total multipart limits enforced by middleware.
        if (file is null || file.Length == 0 ||
            file.Length > MaxBytes)
            return BadRequest(new { error = "INVALID_FILE" });

        string storageKey = Guid.NewGuid().ToString("N") + ".bin";
        string fullPath = Path.Combine(_privateRoot, storageKey);

        bool created = false;
        try
        {
            await using (var stream = new FileStream(
                fullPath,
                FileMode.CreateNew,
                FileAccess.Write,
                FileShare.None,
                bufferSize: 64 * 1024,
                useAsync: true))
            {
                created = true;
                // file.Length + multipart/request limits exist;
                // production should hard-cap copied bytes.
                await file.CopyToAsync(stream, cancellationToken);
            }
        }
        catch
        {
            // Do not delete existing file if CreateNew failed on collision.
            if (created) System.IO.File.Delete(fullPath);
            throw;
        }

        // Illustrative only. Production persists metadata, scans,
        // returns opaque fileId, never public path/storage key.
        return Accepted(new { status = "QUARANTINED" });
    }
}
```

**Note:** `[RequestSizeLimit]` is illustrative and must coordinate with multipart body/form limits, reverse proxies, and streaming limits. Never rely solely on `file.Length` while omitting other quotas. Production still needs auth, DB, scanning, cleanup, status checks, OS ACLs, and authorized download endpoints.

On Windows or Linux containers, filesystem paths/permissions differ; read the storage root from **approved deployment configuration** and verify zero public static mappings rather than hardcoding around `wwwroot`.

## 27. PHP: uploading outside `public_html`

A PHP app layout might look like:

```text
/var/www/example/public_html/index.php
/var/lib/example/private-uploads/
```

Simple example:

```php
<?php

$privateDir = '/var/lib/example/quarantine';
$maxBytes = 2_000_000;

if (!isset($_FILES['document'])) {
    http_response_code(400);
    exit('FILE_REQUIRED');
}

$file = $_FILES['document'];

if ($file['error'] !== UPLOAD_ERR_OK ||
    $file['size'] <= 0 ||
    $file['size'] > $maxBytes) {
    http_response_code(400);
    exit('INVALID_FILE');
}

$storageKey = bin2hex(random_bytes(16)) . '.bin';
$destination = $privateDir . DIRECTORY_SEPARATOR . $storageKey;

if (!move_uploaded_file($file['tmp_name'], $destination)) {
    http_response_code(500);
    exit('UPLOAD_FAILED');
}

// Run only after moving into app-managed directory.
chmod($destination, 0600);

// Production: scan file, record metadata/tenant/status;
// never send destination or storageKey to client.
http_response_code(202);
header('Content-Type: application/json');
echo json_encode(['status' => 'QUARANTINED']);
```

**Important limitations:**

- `move_uploaded_file` has semantics that can **overwrite the destination if the filename already exists**. A random 128-bit key minimizes collision probability, yet if absolute exclusive creation is required, allocate keys/storage with explicit no-overwrite guarantees at the storage layer.
- The directory must **stay outside `public_html`** with no Apache/Nginx alias granting direct access.
- `upload_max_filesize`, `post_max_size`, file count, and timeouts are enforced by PHP/web server config. Checking `$_FILES['size']` does not replace those settings.
- Original filename extensions and `$_FILES['type']` are untrusted.
- `chmod` after moving does not eliminate race windows/ACL subtleties; directory permissions, temp locations, and deployment policies must also be secure.
- Authentication, CSRF protection where appropriate, metadata DB, malware scanning, and a download endpoint are still needed.
- Unless part of an intentionally public flow, **never move files back into the web server directory after scanning** just to build URLs easily.

## 28. Object storage: "outside web root" in cloud terms

In the cloud, files are often stored in **object storage** rather than a web server's filesystem. Bucket objects have no traditional directory "web root," yet the equivalent boundary is:

**Is the object publicly reachable via URL, or gated by IAM/authorization?**

A private object storage architecture:

```mermaid
flowchart LR
    U[Client] --> A[Upload API]
    A --> I[AuthN/AuthZ + quota]
    I --> P[Private bucket prefix / quarantine]
    P --> S[Scan + validation workflow]
    S --> M[Metadata DB: READY]
    D[Download API with fileId] --> Z[Object-level AuthZ]
    M --> Z
    Z --> B[Private object read / short-lived signed URL]
    B --> U
```

Requirements:

- **Block public access** using provider controls.
- Bucket/object policies and IAM grant access only to approved service roles.
- Never allow clients to dictate public-read ACLs.
- Never configure CDN origins to route arbitrary public requests to private buckets.
- Keys are server-generated, with tenant/namespace partitions where needed and consistent policies.
- Encryption, retention/lifecycle, and auditing matched to data sensitivity.
- Multipart uploads enforce cleanup/quotas.
- Downloads pass through the app or **short-lived signed URLs** issued after AuthZ.
- When using signed URLs, understand revocation, CDN caching, and token leakage risks.

**A bucket named "private" is not automatically private.** IAM policies, public bucket settings, CDN origins, and signed URLs decide actual accessibility.

## 29. Signed URLs: time-limited access, not permanent publicity

A signed URL allows clients to download or upload objects directly without streaming bytes through the application server. This helps with large files, yet the URL acts as a **bearer capability**: anyone possessing it can exercise it within its granted duration and scope.

### When issuing signed download URLs

1. Client sends `fileId`.
2. API authenticates caller.
3. API checks tenant/resource permissions and `status == READY`.
4. API generates a URL scoped to the **exact object key**, method, and approved TTL.
5. The URL must never grant bucket listing or access to other objects.
6. Responses apply cache/referrer/privacy headers per sensitivity.
7. Minimize/redact logs so raw signed URLs are never persisted.
8. Expiration/revocation/permission-change behavior must be understood per provider.

### When issuing signed upload URLs

1. Caller is authorized to upload.
2. Server assigns the key; never let callers edit arbitrary prefixes.
3. Bound request/content length or policy conditions if supported by the provider.
4. Enforce content type/method/checksum rules if used.
5. Upload targets the **quarantine prefix**.
6. Server verifies actual object existence, size/type/checksum, and scans before marking `READY`.
7. Clean up abandoned uploads and multipart sessions.
8. Never trust a client "upload succeeded" callback as sole proof.

**A short-lived signed URL does not replace authorization when issuing the URL.** Nor does it stop XSS/malware if browsers open the object in an active context.

## 30. CDNs and reverse proxies can create unintended public exposure

An infrastructure diagram:

```text
Internet
    |
    v
CDN
    |
    v
Nginx / Apache / application gateway
    |
    +-- /assets/  -> public static assets
    |
    +-- /files/   -> ?? vulnerability if aliased to private dir
    |
    +-- /api/     -> application authorization
```

Even when app code stores properly in `/var/lib/myapp/private-uploads`, a config like:

```nginx
# DO NOT do this for private files:
location /uploads/ {
    alias /var/lib/myapp/private-uploads/;
}
```

turns private files into public downloads.

### Nginx `internal` as a controlled option

Some systems use `X-Accel-Redirect`: the app performs AuthZ, then Nginx streams the private file from an **internal location**:

```nginx
# ILLUSTRATIVE PATTERN: production configs require path-mapping review.
location /_protected_files/ {
    internal;
    alias /var/lib/myapp/private-uploads/;
}
```

Workflow:

1. Client calls `GET /api/files/{fileId}`.
2. Application verifies auth, tenant, and `READY` status.
3. Application emits `X-Accel-Redirect` pointing only to a **normalized internal path built from the server storage key**.
4. Nginx checks that the request is internal and streams bytes.
5. Clients cannot directly request `/_protected_files/...` if `internal` is configured and enforced properly.

**Never pass raw client filenames/paths into `X-Accel-Redirect`.** Headers must adhere to valid syntax; storage keys must belong to an allowlist, and the internal location mapping must prevent traversal.

## 31. Containers and Kubernetes: volume mounts are not automatically private

In containers, a private directory may sit on a PVC, volume, or object-storage mount. Filesystem location does not inherently establish who has read access.

Check:

- Which containers mount the volume?
- Are mounts read-only on processes that only need reads?
- Does the web/static server container mount the private volume?
- Do service accounts hold overly broad cloud-storage permissions?
- Are security contexts `runAsUser`/`fsGroup` configured properly?
- Are there privileged containers or unintended `hostPath` mounts?
- Are files exposed via another ingress route or sidecar?
- Are ephemeral disk cleanup and quotas enforced?
- Do scan workers have read/write scope limited to the right partition?
- Do volume backups/snapshots have matching access policies?

**A private partition inside a pod can still be exposed by misconfigured APIs/CDNs.** At minimum, audit network routing, IAM, filesystem mounts, and application authorization.

## 32. Temporary directories: never treat temp files as long-term storage

Upload, conversion, or scanning libraries often use temporary directories. Some environments use `/tmp` or ephemeral container storage.

Risks:

- Files lingering after crashes without cleanup.
- Predictable temp filenames or collisions when apps generate names manually.
- Overly broad permissions or shared temp directories across processes.
- Symlink races when naming relies on client input.
- Disk exhaustion under concurrent requests/scan jobs.
- Sensitive temp contents appearing in backups/logs/crash dumps.
- Temp files readable by processes outside the trust boundary.

Principles:

1. Create files with secure temp-file APIs / random unique keys.
2. Use private directories with appropriate ACLs/ownership.
3. Never expose temp paths as URLs or long-term storage.
4. Enforce byte caps/disk quotas and cleanup in `finally`/defer.
5. Run post-crash reconciliation.
6. Distinguish **quarantine**, **ready private storage**, and **temporary working directories**.
7. Clean up temp files before publishing `READY` metadata if the pipeline dictates.

### Disk full is a mandatory test case

When disks fill up, writes can fail after a partial file is created. Never mark metadata `READY` or return downloadable URLs unless the write completed cleanly and passed validation.

## 33. File previews, SVGs, PDFs, and inline rendering

Private storage does not automatically make **how browsers consume data** safe. If a download endpoint returns:

```http
Content-Type: text/html
Content-Disposition: inline
```

with user-supplied HTML bytes, the browser can render the document as active content in a context carrying privileges depending on origin/sandbox. SVG, PDF, and other formats carry varying capabilities/risks depending on browser, parser, and embedding method.

### Safe default for untrusted files

```http
Content-Type: application/octet-stream
Content-Disposition: attachment; filename="download.bin"
X-Content-Type-Options: nosniff
Cache-Control: private, no-store
```

These headers illustrate a **download-as-attachment policy pattern**, not a rigid rule for every file. Use a standard formatter for `Content-Disposition` and filenames; never concatenate raw `originalName`.

If previews are required:

- Serve from a separate isolated origin without important session/auth cookies.
- Use appropriate sandboxes on iframes/renderers.
- Render only inspected media types.
- Scan/convert inside isolated processes with resource limits.
- Set exact `Content-Type`, CSP, `X-Content-Type-Options`, and referrer policies.
- Never inject raw HTML/SVG into the app's `innerHTML`.
- Never serve file previews from hosts having unauthenticated access to internal resources.

**`Content-Disposition: attachment` reduces inline rendering risks yet does not neutralize all content risks** if users intentionally open files in external desktop apps.

## 34. Caching, Range requests, and download responses

Large file downloads often use streaming, caching, or HTTP Range requests. These optimizations must respect permissions:

- **Authorization before file reads or signed URL generation.**
- Verify `READY` status and principal/tenant permissions.
- For private data, set appropriate `Cache-Control` and CDN policies.
- Prevent shared caches from returning Tenant A's content to Tenant B due to missing auth dimensions in cache keys.
- Serve HTTP Range requests **only after AuthZ**, with resource limits.
- Avoid leaking `ETag`/metadata that reveals private file existence across tenants if privacy policy forbids it.
- If signed URLs are issued, account for TTL/caching/revocation semantics in the threat model.
- When using Nginx internal redirects, ensure the app sets proper response headers and test through the edge.
- Handle CDN invalidation/cache TTL appropriately when deleting/revoking objects.

**An unguessable URL does not replace caching and permission policies.** Never use public CDNs to distribute private bytes without an explicit signed/protected delivery design.

## 35. Download headers: prevent filenames from becoming header injection

Stored original filenames can contain CR/LF, quotes, semicolons, or Unicode. If interpolated into `Content-Disposition`:

```javascript
// DO NOT:
res.setHeader(
  "Content-Disposition",
  'attachment; filename="' + record.originalName + '"'
);
```

an earlier uploaded file can trigger **second-order header injection** when someone else downloads it.

Controls:

1. Store `originalName` as untrusted metadata.
2. Enforce length/canonicalization policies on display names.
3. Use the framework's **Content-Disposition builder** with proper escaping/encoding.
4. Default to `attachment` when no preview policy exists.
5. Set `Content-Type` by policy, never trusting client multipart headers.
6. Never log raw storage paths, internal URLs, or signed URLs.
7. Test with Unicode, quotes, separators, CR/LF, and overly long filenames.

**Storage outside web root blocks direct static serving; header validation protects active file-serving endpoints.** Both layers complement each other.

## 36. Object-level authorization: private means only authorized users can read

An authenticated endpoint can still suffer **IDOR/BOLA** if users swap `fileId` to read others' files.

Anti-pattern:

```javascript
// DO NOT: only checks whether caller is logged in.
app.get("/api/files/:fileId/download", requireAuthenticatedUser,
  async (req, res) => {
    const file = await db.files.findById(req.params.fileId);
    if (!file) return res.sendStatus(404);
    // Serves file without checking tenant/owner/ACL.
  }
);
```

A proper design verifies:

1. **Authentication:** who is the caller?
2. **Tenant scope:** which tenant owns the file and which tenant is the caller in?
3. **Resource-level permission:** is the caller allowed to read this specific file?
4. **Status:** has the file passed scanning/validation and reached `READY`?
5. **Purpose:** download rights differ from preview, share, or delete rights.
6. **Time/revocation:** is access still valid?
7. **Audit:** log allow/deny outcomes without logging raw file contents.

Tenant-scoped pseudo-query:

```sql
SELECT file_id, storage_key, safe_download_name, detected_media_type
FROM private_files
WHERE file_id = :file_id
  AND tenant_id = :authenticated_tenant_id
  AND status = 'READY'
  AND deleted_at IS NULL;
```

Queries must use **parameter binding**, never concatenating raw inputs into SQL. Complex systems also require ACL/ownership checks on retrieved records. `tenant_id` must come from auth context, never the request body.

**Returning 404 for unauthorized resources** helps curb existence probing yet never replaces real authorization. Even when IDs are random UUIDs, permissions must still be enforced.

## 37. Partitioning namespaces by tenant without trusting client tenant paths

If objects are stored under tenant prefixes:

```text
private/
  tenants/
    tenant-42/
      9cf4...bin
    tenant-73/
      73af...bin
```

this helps apply IAM/quotas or lifecycles, yet **never let callers send `tenantId` and concatenate it into paths**.

Anti-pattern:

```javascript
// DO NOT:
const key = "tenants/" + req.body.tenantId + "/" + req.body.filename;
```

Replace with:

```javascript
function makeStorageKey(authenticatedTenantId) {
  // Tenant ID must be verified by framework/auth service.
  if (!/^tenant-[0-9]{1,12}$/.test(authenticatedTenantId)) {
    throw new TypeError("Invalid tenant");
  }
  return "tenants/" + authenticatedTenantId +
    "/" + crypto.randomUUID() + ".bin";
}
```

If the object store enforces prefix-based permissions, align key layout with IAM policies. Still, **key prefixes are not authorization**: service roles often read the whole bucket, so the app must still check metadata/tenants.

### Never create "cross-tenant caches"

Even with proper API AuthZ, CDNs/proxies/shared file caches can leak files if cache keys omit tenant/principal or cached responses span broad privileges. For private data, design delivery and caching policies guaranteeing bytes are never replayed to another tenant.

## 38. Exposure paths outside the primary API

Documents can leak through:

- Secondary static aliases or resource handlers.
- File browser/debug endpoints.
- Object storage buckets or public ACLs.
- Direct CDN origins.
- Default backup/snapshot URLs.
- Directory listings.
- Unscoped file index/search endpoints.
- Thumbnail/preview services generating public URLs.
- Signed URLs leaked in logs, emails, or Referer headers.
- Dev/test servers left enabled in production.
- Temporary directories mounted as static paths.
- Batch export APIs dereferencing object keys without permission checks.

**Never test only `/api/files/{id}`.** Test URLs and hosts that **should not work**, inspect edge/CDN configs, and maintain an inventory of all read paths.

A sound private-resource policy demands **zero unauthenticated/unauthorized alternate paths**.

## 39. Content validation, AV scanning, and quarantine state

Uploads can carry malware or exploit payloads targeting parsers/preview services. Placing files outside web root cuts direct execution/distribution risk, yet files can still be:

- Downloaded by users and opened in local apps.
- Processed by PDF, image, Office, ZIP, or media workers.
- Parsed by search engines/indexers.
- Rendered by thumbnail generators.
- Converted into active content by document-to-HTML services.

### Multi-layered pipeline

1. Cap file sizes/types per business rules.
2. Store into private quarantine storage.
3. Identify true format appropriately rather than trusting declared extensions/MIME.
4. Run malware/AV scanning if policy requires.
5. Run parsers/converters in low-privilege sandboxes with resource and network limits.
6. If running CDR/transcoding, separate **original files** from **processed outputs** with distinct statuses/keys.
7. Mark `READY` only after all mandatory checks pass.
8. Check permissions at the download endpoint.
9. Support re-scanning/revocation when threat intelligence or policies change.

**AV scanners are not guarantees of "absolute safety."** False negatives and signature delays exist; placement, sandboxing, content policies, and auth remain essential.

## 40. ZIPs, archive extraction, and internal entry paths

Even a ZIP stored outside web root can cause **path traversal during extraction** if the system uses archive entry paths unchecked.

Risk model:

```text
private-uploads/archive.zip
    |
    v
Extractor uses raw entry name
    |
    +-- relative path outside extraction folder
    +-- symlink/hardlink entry
    +-- huge file count or expanded byte count
```

This is commonly known as **Zip Slip/path traversal during extraction**.

### When extracting

- Prefer updated extractor libraries with safe APIs.
- Accept only appropriate file types.
- Never trust entry filenames or directory paths.
- Extract inside a dedicated **sandbox/quarantine root**, never into web root or config directories.
- Reject absolute paths, parent traversal, and out-of-policy paths.
- Block symlinks/hardlinks if unneeded, or enforce safe resolvers/permissions.
- Cap file count, total expanded bytes, compression ratio, depth, and time.
- Verify permissions and status of all outputs before use/publishing.
- Never generate public links to raw extracted files.

**Storage outside web root does not prevent archive extraction traversal.** It merely makes the initial boundary less exposed.

## 41. File converters and parsers: private files are still interpreted

A PDF/Office/image converter reads files and may resolve external resources, fonts, URLs, or templates. Files already outside web root remain **untrusted data**.

Tool-dependent risks:

- Parser/decoder vulnerabilities.
- Resource exhaustion from complex files.
- External network fetches/SSRF from embedded URLs.
- Command/argument injection if shell commands are built from filenames/options.
- Writing outputs to unintended paths.
- Active HTML/SVG content after transformation.
- Previews/metadata served publicly without AuthZ.

### Mitigations

1. Prefer shell-less library APIs; if spawning processes, use fixed executables + argv arrays.
2. Never let filenames or user-supplied options pick subcommands/flags.
3. Run workers with least privilege, dedicated filesystem read/write scopes, and restricted network egress.
4. Set CPU/memory/file-size/timeout quotas.
5. Keep inputs and outputs inside private/quarantine storage.
6. Use random output keys, never original filenames.
7. Validate/scan outputs before marking `READY`.
8. Never conflate "uploaded file" and "web-renderable preview" under one unpolicied object/key.

**A compromised scanner/converter must never hold permissions to read the entire private datastore or application secrets.** That is why roles/mounts and network policies are separated.

## 42. Backups, retention, and data deletion

Private storage affects not just upload/download, but long-term data security.

Design requirements:

- Encrypted, permission-scoped backups/snapshots.
- Never export backups to public object URLs or developer workstations out of policy.
- Data classification and retention rules by file type.
- TTLs for quarantine, temporary uploads, and abandoned multipart sessions.
- Workflows to delete or revoke metadata and objects.
- Orphan cleanup when DB and storage diverge.
- Replication/quorum per availability needs.
- Key management when using storage encryption.
- Audit logs for object/storage-bucket access.
- Legal hold or retention constraints where applicable.

### Deletion in object storage

A `DELETE /api/files/{id}` API may mark deleted in the DB first while a worker removes the object asynchronously. In the interim, endpoints must **block downloads**, even while bytes remain in storage. For already-issued signed URLs, understand TTL/revocation/CDN caching. Never claim "instant wipe of all copies" if backups/replicas persist per retention policy.

## 43. Migration: moving from public uploads to private storage

Many systems already have files sitting in `public/uploads`. Simply moving the folder can break legacy URLs or leave copies exposed in CDN caches.

A safe migration plan:

1. Inventory public URLs, filesystem paths, buckets, proxies, CDNs, and consumers.
2. Classify files: genuinely public, private, needing re-scan, or needing deletion.
3. Provision private storage with permissions/IAM/quotas and metadata schemas.
4. Implement the new AuthZ download API before moving data.
5. Move/copy objects and verify integrity/checksums.
6. Update DB mappings `fileId → storageKey` in transactions/idempotent jobs.
7. Mark `READY` only after files are verified and permissions set.
8. Cut off public static routes/aliases and remove old public copies.
9. Invalidate CDN caches/URLs appropriately per TTL/provider semantics.
10. Run regression tests confirming old public links no longer return private data.
11. Monitor 403/404/download failures and missing-file errors.
12. Maintain a rollback plan that **never re-enables public access** to private data.

**If data was once public, moving its storage location cannot recall previously downloaded copies.** Perform incident/privacy exposure assessments separately where warranted.

## 44. How to build a test suite for "outside web root"

Good tests prove **actual access behavior**, not merely assertions on path configuration strings.

Three mandatory categories:

| Category | Question | Test level |
| --- | --- | --- |
| **Placement** | Are actual files saved outside statically mapped regions? | Unit/config + integration |
| **Permissions** | Can unauthenticated users or other tenants download them? | API authorization tests |
| **Alternate paths** | Do static URLs, CDNs, proxy aliases, or object URLs return files? | End-to-end/infrastructure tests |

### Do not check on-disk paths alone

An assertion like:

```python
assert not str(file_path).startswith("/srv/myapp/public/")
```

is **insufficient** to conclude privacy: an Nginx `alias` can point elsewhere; a filesystem symlink can bridge directories; another static middleware can expose the private folder. String-prefix checks also fail when two directories share prefixes.

To verify the security property, test **real HTTP access paths** along with serving component permissions/configs.

### Testing with "markers" instead of real data

Store a dummy file containing:

```text
PRIVATE_TEST_MARKER_7f2d
```

Then verify:

1. Authorized users fetching `GET /api/files/{fileId}/download` receive the exact marker.
2. Unauthenticated users receive 401/403 per policy.
3. Another tenant receives 403/404 per policy with zero marker bytes.
4. Direct requests to static/public URLs never leak the marker.
5. `QUARANTINED`/`REJECTED` objects cannot be downloaded.
6. Uploads with unusual `originalName` values create no paths outside the private root.
7. Failed scans or failed writes never reach `READY` status.
8. Files exceeding size limits never create published copies.

**Never use real private data** to test access controls.

## 45. Node.js/Supertest: API never returns private files to other tenants

Example with `supertest`, assuming test fixtures boot Express, DB, and private storage; helpers like `seedPrivateFile` are project-implemented.

```javascript
import request from "supertest";
import { describe, it, expect } from "vitest";

// app and helpers are project fixtures, not built-in modules.
// import { app, seedPrivateFile, loginAs } from "./test-fixtures";

describe("private file download", () => {
  it("rejects unauthenticated guests", async () => {
    const file = await seedPrivateFile({
      owner: "user-a",
      tenant: "tenant-a",
      status: "READY",
      content: "PRIVATE_TEST_MARKER_7f2d"
    });

    const response = await request(app)
      .get("/api/files/" + file.fileId + "/download");

    expect([401, 403]).toContain(response.status);
    expect(response.text ?? "").not.toContain(
      "PRIVATE_TEST_MARKER_7f2d"
    );
  });

  it("never returns another tenant's file", async () => {
    const file = await seedPrivateFile({
      owner: "user-a",
      tenant: "tenant-a",
      status: "READY",
      content: "PRIVATE_TEST_MARKER_7f2d"
    });

    const token = await loginAs("user-b", "tenant-b");
    const response = await request(app)
      .get("/api/files/" + file.fileId + "/download")
      .set("Authorization", "Bearer " + token);

    expect([403, 404]).toContain(response.status);
    expect(response.text ?? "").not.toContain(
      "PRIVATE_TEST_MARKER_7f2d"
    );
  });

  it("files pending scan cannot be downloaded", async () => {
    const file = await seedPrivateFile({
      owner: "user-a",
      tenant: "tenant-a",
      status: "QUARANTINED",
      content: "PRIVATE_TEST_MARKER_7f2d"
    });

    const token = await loginAs("user-a", "tenant-a");
    const response = await request(app)
      .get("/api/files/" + file.fileId + "/download")
      .set("Authorization", "Bearer " + token);

    expect([403, 404, 409]).toContain(response.status);
    expect(response.text ?? "").not.toContain(
      "PRIVATE_TEST_MARKER_7f2d"
    );
  });
});
```

This is a **test blueprint** requiring real `app` and test helpers. Each helper must create/delete data strictly in isolated test DBs and storage, never touching production. For binary responses, configure response parsers properly and inspect bytes in `response.body` instead of assuming `response.text` is always populated.

### Why are authorization tests critical here?

Storing outside web root does not mean every file-reading API is correct. Complete security verification requires proving unauthorized callers **cannot retrieve bytes** even when knowing `fileId`.

## 46. Integration test: static URLs must never serve private bytes

In the test environment, create a marker-bearing private file and probe URL paths that could inadvertently serve it:

```text
/assets/<storageKey>
/uploads/<storageKey>
/media/<storageKey>
/static/<storageKey>
/files/<storageKey>
/_protected_files/<storageKey>
```

Never treat this as a fixed list. Derive candidate URLs from your application/infrastructure's **actual routing/static configuration**.

### Illustrative Playwright API test

```javascript
import { test, expect } from "@playwright/test";

test("private storage is not leaked via static URLs", async ({
  request
}) => {
  const storageKey = "test-private-marker.bin";

  // Deployment fixture must guarantee this file lives in
  // PRIVATE storage, not public assets.
  const candidatePaths = [
    "/assets/" + storageKey,
    "/uploads/" + storageKey,
    "/media/" + storageKey,
    "/_protected_files/" + storageKey
  ];

  for (const path of candidatePaths) {
    const response = await request.get(path);
    const body = await response.body();

    // SPA fallback might return 200 with HTML;
    // what matters is never serving private file bytes.
    expect(body.toString("utf8"))
      .not.toContain("PRIVATE_TEST_MARKER_7f2d");
  }
});
```

This illustrative test requires `baseURL` and configured fixture storage. Use distinct markers and test across corresponding domains/CDN origins; testing only the app domain does not prove a public object URL on another domain is private.

**The security expectation is "never serving private bytes to unauthorized callers,"** not necessarily status 404 in every architecture.

## 47. Testing filename/path traversal and symlinks

A test suite should exercise metadata filenames across these categories:

| Category | Illustrative input | What to confirm |
| --- | --- | --- |
| Dot segment | `../outside.txt` | Never becomes an out-of-root write path |
| Nested separators | `a/b/c.txt` | Creates no arbitrary subdirectories |
| Windows separators | `a\\b.txt` | Does not depend on OS parsing |
| Absolute path | `/tmp/example.txt` | Never picks filesystem destination |
| Drive-like name | `C:\\temp\\x.txt` | Never treated as Windows path |
| Dotfiles | `.env` | Cannot overwrite configs |
| Double extension | `report.pdf.html` | Extension alone never validates type |
| Unicode filename | `hợp-đồng.pdf` | Metadata serialized safely |
| CR/LF | `report\\nname.pdf` | Never injects headers on download |
| Very long name | Above policy limit | Rejected/truncated per contract |
| Repeated identical names | Two uploads sharing original name | Two distinct storage keys |
| Symlink to outside | Fixture on authorized test FS | Never reads/writes outside root |
| Concurrent uploads | Multiple simultaneous requests | No overwrites, consistent IDs/DB |

### Key assertions

- Storage keys are **never constructed from original filenames**.
- Exclusive-create operations never overwrite existing files.
- When exclusive-create fails on collision, cleanup **never deletes pre-existing files**.
- No spills into public directories.
- Files are stored inside the configured private root.
- Original filenames enter only metadata and `Content-Disposition` formatters.
- Filesystem/symlink tests match the real execution OS and user privileges.

**Never use a lexical path containment test to declare symlinks/TOCTOU safe.** If attackers can modify directory entries, test handle-based filesystem operations or use storage layers with matching guarantees.

## 48. Testing object storage, CDNs, and signed URLs

Cloud/infrastructure tests should confirm:

1. Anonymous requests cannot download private objects from provider endpoints.
2. Clients cannot attach public ACLs/bucket policies through upload flows.
3. CDN domains have no public routes reaching quarantine/private objects.
4. Signed download URLs are issued only after object-level AuthZ.
5. Signed URLs expire at their TTL and work only for the designated method/object.
6. Signed upload URLs permit writing only to the exact key/prefix, method, headers, and size per policy.
7. Post-upload objects not yet `READY` cannot be downloaded via the app.
8. After revocation/deletion, APIs issue no new signed URLs.
9. Systems handle revocation limits of previously issued signed URLs and caches.
10. Logs retain no raw signed URLs or credentials unnecessarily.
11. Service account object list/read privileges adhere to least privilege.
12. Bucket versioning, lifecycle, replication, and object ownership match real configuration.

**Run these tests only in authorized cloud test environments**, never sending destructive requests to production buckets or third parties.

## 49. Test matrix for Storage outside web root

| Scenario | Expected result |
| --- | --- |
| Valid PDF upload by authorized user | Stored in quarantine outside web root |
| Repeated uploads with identical original filename | Distinct storage keys, no overwrite |
| Upload filename containing `../` | Does not alter destination |
| Upload filename with slash/backslash | Creates no client-chosen path |
| Upload named like config file | Cannot overwrite config |
| Upload exceeding byte cap | Rejected, not `READY`, cleaned up |
| Multipart with excessive fields/files | Rejected per limits |
| Disk full mid-write | Partial file never published |
| DB insert fails | Cleanup/reconciliation, no public orphans |
| Scanner pending | Download denied |
| Scanner rejects | Not `READY`, kept/deleted per policy |
| Unauthenticated user | Cannot read private bytes |
| Different tenant knowing `fileId` | Cannot read private bytes |
| Authorized user, `READY` | Download succeeds |
| Static URL to private storage key | Returns no private bytes |
| Direct request to Nginx internal URL | Does not serve private file |
| Anonymous CDN direct object URL | Denied |
| Public object ACL in upload | Rejected |
| Signed URL without AuthZ | Not issued |
| Signed URL past TTL | Inaccessible per policy |
| Tenant revoked | API issues no new URLs |
| Filename with CR/LF | Never injects headers |
| HTML-like filename | UI renders as text |
| HTML/SVG upload | Not rendered on active origins out of policy |
| ZIP with path traversal | Extractor writes nothing outside sandbox |
| ZIP with excessive entries | Halted at limits |
| Symlink pointing outside root | Never reads/writes out of policy |
| Preview converter attempts network access | Blocked unless explicitly permitted |
| Object deleted while DB metadata remains | Returns no bytes; reconciled |
| Old public URL after migration | Returns no private data |
| CDN cache after revocation | Honors TTL/invalidation policy |
| Backup snapshots | No anonymous access |
| Same file across multiple tenants | No mixed cache/permissions/metadata |

**Adapt the matrix to the real backend**: local filesystems, object storage, CDNs, Nginx, or proxies have distinct APIs and failure modes.

## 50. Capstone scenario: multi-tenant contract storage platform

A service lets companies upload PDF contracts for internal review, original downloads, and preview generation.

### Risky initial design

- API saves files to `public/uploads/{originalName}`.
- PDFs are fetched via `/uploads/...` with no AuthZ.
- User filenames can choose paths or overwrite older files.
- Files become public immediately upon upload, prior to virus scanning.
- Previews convert PDFs using a tool with broad file/network privileges.
- Public URLs are persisted in emails, logs, and chat messages.
- When documents are deleted, CDNs continue serving cached copies.

### Redesigned architecture

1. **Authenticate/authorize:** identify user, tenant, and upload/read permissions.
2. **Ingest limits:** request bytes, file counts, sizes, and file types per contract.
3. **Random key:** server generates an opaque storage key, ignoring original filenames.
4. **Quarantine:** write to a private bucket or private filesystem directory.
5. **Validation/scan:** verify true PDF format, run malware scans, and cap complexity.
6. **Metadata:** DB records `fileId`, `tenantId`, `ownerId`, state, checksum, and size.
7. **Status publish:** transition to `READY` only after all steps pass; clean up on errors.
8. **Authenticated download:** API enforces `fileId` permissions; streams or issues short-lived signed URLs.
9. **Preview:** sandboxed worker builds safe previews; never serve raw HTML/SVG on privileged origins.
10. **Proxy/CDN:** zero public aliases into private storage; private caching policies.
11. **Audit:** structured logs record only `fileId`, actor/tenant, and outcome, never raw signed URLs.
12. **Delete/retention:** revoke metadata, remove objects per lifecycle, and handle cache/backups.
13. **Tests:** cross-tenant, direct static URLs, scanner states, filename traversal, symlinks, CDN, and migration.

```mermaid
flowchart TD
    A[Client uploads contract] --> B[AuthN/AuthZ + byte limits]
    B --> C[Random storage key]
    C --> D[Private quarantine]
    D --> E[Scan + type validation]
    E --> F{Meets criteria?}
    F -->|No| X[Reject + cleanup/audit]
    F -->|Yes| G[Metadata READY]
    H[Download fileId] --> I[Object-level AuthZ]
    G --> I
    I --> J[Stream / short-lived signed URL]
    J --> K[Authorized client]
    L[Public static/CDN path] --> M[No mapping to private storage]
```

**Architectural invariant:** Files from untrusted sources are stored as **private data**; any authorized distribution passes through an **intentional authorization decision**, never auto-generated static URLs.

## 51. Misconceptions to avoid

| Misconception | Accurate understanding |
| --- | --- |
| "The folder is named `private`, so it's safe." | Check static aliases, IAM, CDNs, and API routes. |
| "Outside `public`, nobody can download it." | Nginx `alias` or framework routes can still expose it. |
| "A random URL protects private documents." | Does not replace object-level AuthZ; URLs can leak. |
| "The download route requires login, so it's safe." | IDOR/BOLA still occurs without per-file permission checks. |
| "PDFs don't contain scripts, so public URLs are fine." | Sensitive contents and access rights still apply. |
| "Blocking `.php` extensions is enough." | Other server handlers/configs and active content remain risks. |
| "Just mount upload folders `noexec`." | Interpreters and browsers can still read/execute bytes. |
| "Multipart-declared MIME types are trustworthy." | Inspect real contents per business requirements. |
| "Saving `basename(originalName)` is always safe." | Collisions, reserved names, encodings, and OS rules remain. |
| "Normalized paths are immune to symlink races." | Filesystems have TOCTOU; handle/permission policies are needed. |
| "`chmod 0600` isolates tenants automatically." | Shared app identities still require DB/object AuthZ. |
| "Once scanned, files can be public." | Scanning does not grant privacy or public access rights. |
| "Private buckets never have public URLs." | IAM, public ACLs, CDNs, and signed URLs decide real access. |
| "Signed URLs work only for the owner." | Any bearer holding the URL can use it within its scope. |
| "Issuing signed URLs replaces AuthZ." | AuthZ is mandatory before issuing the URL. |
| "Files outside webroot have no path traversal." | Upload/extract/download paths still need traversal defense. |
| "Adding `Content-Disposition` stops all XSS." | MIME, origins, previews, and desktop viewers also matter. |
| "Nginx internal redirects are always safe." | AuthZ upfront and key/mapping validation remain required. |
| "Object storage files need no quotas." | Cost, request abuse, multipart cleanup, and DoS still apply. |
| "Moving paths from public to private revokes all exposure." | Old copies and caches can persist. |
| "Testing one download endpoint is enough." | Audit static URLs, CDNs, previews, backups, and IAM too. |

## 52. Review checklist: Storage outside web root

- [ ] Inventoried every place files can be stored or read: local disk, temp, network FS, buckets, CDNs, previews, backups?
- [ ] Explicitly separated web roots/static routes from private storage roots in deployment config?
- [ ] Private uploads **never mapped directly** via static URLs, Nginx/Apache aliases, or framework middleware?
- [ ] Web servers/sidecars lack unnecessary permissions on private storage?
- [ ] Object stores enforce block public access / least-privilege IAM, disallowing client-set public ACLs?
- [ ] Uploads enforce authentication and tenant/resource permissions?
- [ ] Storage keys server-generated with high entropy, never using original filenames?
- [ ] `originalFilename` kept strictly as metadata with length/encoding/display policies?
- [ ] API-exposed file IDs distinct from internal storage paths/keys?
- [ ] File creation uses exclusive-create without overwriting, and cleanup never deletes pre-existing files?
- [ ] Symlinks/TOCTOU controls match threat model and directory permissions?
- [ ] Byte caps enforced at gateway and during streaming, not only multipart `Content-Length`?
- [ ] File/field counts, request rates, concurrency, and per-tenant quotas enforced?
- [ ] File-type allowlists, MIME/content inspection, and risk-appropriate scanning implemented?
- [ ] Newly uploaded files remain quarantined, never `READY` before scanning and metadata commit?
- [ ] Rollback/cleanup/reconciliation handles write, DB, scan, or process crashes?
- [ ] ZIP/extraction enforces traversal, symlink, and decompression-bomb defenses?
- [ ] Converter/preview workers run with process isolation and CPU/memory/time/network caps?
- [ ] Downloads look up files by `fileId` and enforce **object-level AuthZ** before opening?
- [ ] Downloads check tenant, owner/ACL, `READY` status, and deletion/revocation?
- [ ] Zero alternate public paths remain via static aliases, previews, temp dirs, CDNs, or object origins?
- [ ] If using `X-Accel-Redirect`, mappings mark `internal` and headers build solely from trusted storage keys?
- [ ] If using signed URLs, AuthZ precedes issuance, TTLs/method/key scopes are tight, and URLs are redacted from logs?
- [ ] Signed upload URLs target quarantine keys only and are verified post-upload?
- [ ] File downloads use `Content-Disposition` formatters, `Content-Type` policies, `nosniff`, and proper cache headers?
- [ ] HTML/SVG/preview content never runs inside privileged origins out of policy?
- [ ] CDNs/shared caches cannot serve another tenant's files; revocation/caching behavior understood?
- [ ] Storage encryption, backups, retention, deletion lifecycles, and auditing properly configured?
- [ ] Tests cover unauthorized users and cross-tenant file IDs?
- [ ] Tests probe real direct public URLs and anonymous object access, not just path strings?
- [ ] Tests cover filename traversal, collisions, symlinks, and concurrent uploads?
- [ ] Tests cover size limits, disk full, scanner failures, and incomplete files?
- [ ] Tests confirm private files stay inaccessible after migration or permission revocation?
- [ ] Regression tests run after modifying Nginx/Apache, static middleware, bucket IAM, or CDN configs?

## 53. Key takeaways

**Storage outside web root** is a foundational principle of upload and file-handling security: **bytes supplied by users or external sources must never be placed where the web server automatically serves or interprets them as public resources**, unless business requirements explicitly demand it under a clear publishing policy.

A resilient design combines:

1. **Separating storage zones:** public static assets, private ready storage, quarantine, and temporary files maintain distinct boundaries.
2. **Never letting users pick paths:** use random server-generated storage keys, `fileId` metadata, and original filenames for display only.
3. **Per-object authorization:** every download/preview verifies authentication, tenant/resource authorization, and `READY` status.
4. **Minimizing execution and access rights:** zero static aliases to private storage; OS permissions, IAM, container mounts, CDNs, and object access follow least privilege.
5. **Hardening the pipeline:** input/body limits, content validation, malware scanning, atomic publishing, symlink/TOCTOU controls, sandboxed conversion, and cleanup.
6. **Safe file delivery:** streaming/download responses, `Content-Disposition` builders, MIME/`nosniff`/cache policies, and short-lived signed URLs when used.
7. **Outside-in verification:** do not merely read configs—test that unauthorized callers **cannot obtain private bytes through any alternate URL or API**.

**Core invariant:** **Files from untrusted sources must be stored as data inside a well-defined authorization zone; merely having bytes on disk or in a bucket never grants permission to serve, interpret, execute, or distribute that content to users on the Internet.**
