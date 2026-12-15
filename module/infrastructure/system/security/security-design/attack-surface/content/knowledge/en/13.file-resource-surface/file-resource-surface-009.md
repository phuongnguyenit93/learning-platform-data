# Static file server

A static file server serves pre-generated resources such as HTML, CSS, JavaScript, images, fonts, documents, downloadable files, and other static artifacts. This component typically resides in a web server, reverse proxy, object storage, or CDN. Because it is designed to return content directly and quickly, a static file server is sometimes configured more simply than business applications. However, an incorrect path, overly broad root directory, public access permission, or misconfigured cache policy can expose configuration files, private data, backups, or unpublished content.

**Static file server** is a component that maps a URL or object request to a static file and returns its content to the client without running business logic for each item. Its attack surface includes URL routing, document root, aliases/mounts, filesystem or object storage permissions, MIME types, caching, CDNs, HTTP methods, range requests, directory listing, symlinks, TLS, and content deployment workflows.

In the **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE** module, inventorying static file servers helps identify which files are public, which require authentication, which paths map to which storage, who can modify content, how long caches retain copies, and which components can reach the origin. The goal is to serve only permitted resources, restrict read/write privileges, prevent unintended data exposure, and track changes to static content.

## 1. Where does a static file server sit in the architecture?

Static content can be served in several ways:

- Web servers such as Nginx, Apache, or an application's embedded web server.
- Reverse proxies serving files directly from the filesystem.
- Object storage with buckets/containers and object keys.
- CDNs fetching content from origins and caching at the edge.
- Static site hosting for websites or documentation.
- Application servers providing download endpoints for files requiring permission checks.
- Artifact repositories or package registries serving packages, images, and release files.

Each model has distinct trust boundaries. For filesystems, control the document root, paths, and OS permissions. For object storage, control bucket policies, object ACLs, keys, and signed URLs. For CDNs, control cache keys, origin access, purging, and handling of private content.

### Distinguishing static serving from business file downloads

| Aspect | Static File Serving | Business File Download |
|---|---|---|
| Content | Public resources or files sharing a broad group policy | Files bound to a user, tenant, record, or transaction |
| Processing | Maps URL to file/object | Verifies identity, permissions, and object state |
| Caching | Can be cached long-term if versioned/public | Typically requires private caching or no-store |
| Examples | CSS, JS, logos, public images, fonts | Invoices, contracts, personal records, exports |
| Primary risks | Exposing files outside document root, mis-caching, active content | IDOR, tenant leakage, shared links |

Do not place private files in the document root simply for faster downloads. Files bound to access rights should be served via permission-checking mechanisms or scoped, time-limited signed URLs.

## 2. Mapping URL paths to resources

A static file server receives a request and maps a path or object key to content. Mapping can depend on hostname, prefix, rewrite rules, aliases, document root, symlinks, or bucket configuration.

Conceptual flow example:

~~~~mermaid
flowchart LR
    C["Browser / client"] --> E["CDN / edge"]
    E --> P["Reverse proxy / web server"]
    P --> R["URL routing and path mapping"]
    R --> F["Document root / object storage"]
    F --> P
    P --> E
    E --> C
    A["Admin / deployment pipeline"] --> F
    classDef external fill:#fff4e5,stroke:#b7791f,color:#553300
    classDef internal fill:#eaf2ff,stroke:#4776b8,color:#16365c
    class C external
    class E,P,R,F,A internal
~~~~

When inventorying, record:

- Hostnames and URL prefixes served.
- Document root, filesystem mounts, or buckets/containers.
- Rewrites, aliases, location mappings, and default index files.
- Permitted directories and blocked directories.
- Symlinks or mount points that may lead outside root.
- Content deployment source and identities with write permissions.
- CDNs, proxies, and cache layers sitting in front of the origin.
- Public resources, private resources, and admin-only content.

A URL appearing under `/assets/` does not prove the physical file sits inside a safe directory. Verify the actual mapping across web server, container, filesystem, and storage.

## 3. Document root and directory confinement principles

The document root is the root directory configured for the web server to serve. If the root points to an overly broad directory, the server may inadvertently serve source code, configuration files, logs, backups, or runtime data.

### Designing the document root

- Place only content genuinely intended to be public inside the document root.
- Separate public assets from source code, secrets, configurations, and application data.
- Never place `.env`, config files, logs, database dumps, backups, or temporary files inside public zones.
- Run the web server under a dedicated OS account with minimal read privileges.
- Separate deploy/write permissions from runtime/read permissions.
- Disallow the web server from writing into the document root if it only serves files.
- Restrict mounts and volumes in containers strictly to needs.
- Configure deny rules for dotfiles and metadata files not meant for clients.

### Example directory structure

~~~~text
/srv/site/
  public/
    index.html
    assets/
      app.4f2a1.js
      site.8b31.css
      logo.svg
  private/
    uploads/
  config/
  logs/
  backups/
~~~~

In this example, only `public/` is used as the document root. `private/`, `config/`, `logs/`, and `backups/` remain outside static serving scope. Actual paths must follow the organization's deployment architecture and OS permissions.

## 4. Path traversal and path normalization

Path traversal occurs when path inputs are processed unsafely, allowing access to files outside the intended scope. For static file servers, risks can arise from URL paths, rewrite rules, aliases, filenames, or path-joining logic.

Common causes:

- Concatenating URL paths directly onto filesystem paths.
- Checking strings before decoding percent-encoding.
- Inconsistent normalization across CDN, proxy, and backend.
- Inconsistent handling of forward slash and backslash separators.
- Allowing absolute paths or parent-directory segments.
- Checking prefixes with naive string comparisons.
- Failing to handle Unicode normalization and homoglyphs/equivalents.
- Using symlinks or mount points pointing outside the document root.

### Prevention rules

- Prefer mapping URLs to server-managed IDs or keys rather than concatenating client-sent paths directly.
- Normalize and decode in one deterministic step before checking permissions.
- Use platform path APIs rather than ad-hoc string concatenation.
- After resolving canonical paths, verify the result remains inside the permitted root.
- Check directory boundaries by path components rather than naive string prefix matching.
- Reject absolute paths, invalid segments, and control characters per policy.
- Clearly define how symbolic links and junctions are handled.
- Ensure proxies and origins apply identical canonicalization rules.

Do not simply strip parent-directory substrings from paths. Pattern-stripping approaches can miss encoded forms or separator variants while corrupting valid names. Use safe path resolution APIs and verify the final resolved result.

## 5. Symlinks, junctions, and mount points

A file located under the document root may be a symbolic link to another location. If the server follows symlinks without appropriate policy, content outside root can be served.

Points to review:

- Symlinks inside public directories or upload directories.
- Junctions or reparse points on Windows.
- Bind mounts or volume mounts inside containers.
- Shared folders mounted into the web root.
- Deployment workflows creating a `current` symlink to a release directory.
- Content where pipelines or users can alter links.

Measures:

- Disallow uploaded files from creating symlinks or special entries unless required.
- Inspect resolved targets and confirm targets remain inside permitted zones.
- Use web server options restricting symlinks where appropriate.
- Prevent runtime users from altering links or parent directories.
- Audit mounts and volumes to prevent exposing secrets or host filesystems into public zones.
- When using release symlinks, ensure every release target contains only approved content.

## 6. Directory listing and default index

Directory listing can let clients browse files in a directory when no index file exists. This can expose document names, versions, backups, artifacts, or internal structures.

Controls:

- Disable autoindex/directory browsing unless clearly required.
- Provide index files for public directories needing direct access.
- Do not treat hiding UI links as access control.
- Never store private files inside public directories even with directory listing disabled.
- Verify behavior when requesting directories lacking an index file.
- Check origin, CDN, and static hosting provider defaults, as each layer may differ.

Disabled directory listing does not make files in a directory secret. If URLs are known or guessed, clients can still fetch them directly unless authorization is enforced.

## 7. Dotfiles, backup files, and unexpected content

Files starting with a dot or carrying backup suffixes often hold information not meant for the public—such as config files, old copies, editor swap files, logs, or source control metadata.

Groups to review:

- Dotfiles such as `.env`, `.git`, `.svn`, and tool config files.
- Backups or old versions such as `.bak`, `.old`, `.orig`, `.save`.
- Temporary files, swap files, dumps, archives, and logs.
- Source maps or debug artifacts exposing source code and internal paths.
- Build/deploy configuration files and manifests revealing infrastructure details.
- Test files, fixtures, sample data, or internal documentation.

Measures:

- Publish only an approved artifact list rather than copying an entire workspace.
- Use a dedicated build output directory and an allowlist of releasable content.
- Block access to dotfiles and sensitive files at the web server/CDN.
- Scan artifacts prior to release to catch backups, secrets, and debug files.
- Do not rely solely on filename patterns, as sensitive files may have ordinary names.
- Include content and metadata review in the release pipeline.

Source maps can help debugging, so explicitly decide whether to publish them. If published, verify they contain no secrets, internal data, or source code not intended for release.

## 8. MIME types, content sniffing, and browsers

Static servers usually return `Content-Type` so browsers know whether content is HTML, JavaScript, CSS, images, PDFs, or something else. If MIME types are wrong or client-controllable, browsers can interpret content unexpectedly.

### Controls

- Assign `Content-Type` from content types determined in build manifests or trusted metadata.
- Never reflect client-supplied `Content-Type` for uploaded files.
- Include `X-Content-Type-Options: nosniff` on appropriate responses.
- Serve user-uploaded active content from an isolated origin when needed.
- Use `Content-Disposition: attachment` for file types that must not render inline.
- Configure CSP for websites and preview pages as needed.
- Never render untrusted HTML/SVG inside origins holding sensitive session cookies without proper isolation.

`nosniff` is a helpful control, but does not replace content verification and authorization. An HTML file served with the correct MIME type can still execute scripts in its own origin. Design origins and cookie scopes to limit impact.

## 9. Static content and XSS risks

Static file servers can serve HTML, JavaScript, SVG, or documents containing active content. If an attacker can place content into a public zone or tamper with an artifact, browsers can execute that content under a trusted origin.

Scenarios:

- Uploaded HTML or SVG served inline from the same origin as the application.
- JavaScript files replaced inside a bucket or CDN.
- Build artifacts modified prior to deployment.
- Public directories allowing user content writes.
- Document previews sharing an origin with session cookies.
- Static sites embedding user-supplied data unescaped at build time.

Measures:

- Separate user-controlled content from the main application origin.
- Prevent untrusted users or workers from writing to directories hosting application scripts.
- Enforce appropriate CSP and restrict inline scripts.
- Use content hashing or immutable asset versioning for static bundles.
- Protect pipelines, artifact registries, and deployment credentials.
- Configure cookies with prefixes and narrow scope where suitable to reduce transmission to untrusted subdomains.
- Control CORS and prevent untrusted origins from reading private content.

## 10. Caching, CDNs, and cache poisoning

CDNs reduce latency and origin load by caching content at the edge. However, misconfigured cache keys, headers, or origin permissions can serve content to the wrong user or leave it accessible after permissions change.

### Public and immutable content

Public resources carrying versions or content hashes in filenames can be cached long-term:

~~~~http
Cache-Control: public, max-age=31536000, immutable
~~~~

Apply long-lived policies only when URLs change with content or version and carry no private data. If content changes without changing the URL, caches may keep serving stale versions.

### Sensitive content

Personal files or tenant-scoped data require strict cache policies. Use `private` or `no-store` as needed, and verify CDNs do not cache responses bypassing authorization.

### Cache keys and headers

- Identify which `Host`, path, query, and header fields affect response content.
- Avoid caching based on client-controlled headers unnecessarily.
- Configure `Vary` when responses genuinely differ by request headers.
- Do not ignore query parameters that carry security or versioning significance.
- Never cache authorization error responses as public content.
- Verify CDN and origin use identical URL normalization for cache keys.
- Maintain purge/invalidation workflows when content is revoked or replaced.

Cache poisoning is not just one wrong header. Determine which responses caches store, how cache keys are computed, and whether a cached response can be served to another request.

## 11. Origin access and CDN protection

If a CDN is the sole public layer, the origin must not accept direct connections from arbitrary clients bypassing edge policies.

Measures:

- Restrict the origin to accept connections only from defined CDNs or proxies where supported.
- Use origin access identity/control or authentication between CDN and origin.
- Never leave buckets/object storage public if the CDN is expected to be the sole entry path.
- Protect origin hostnames and CDN configuration management.
- Align TLS, host routing, and cache policies between edge and origin.
- Audit IPv4/IPv6 paths and alternative endpoints.
- Maintain procedures to rotate origin credentials and signed URLs upon suspected compromise.

Do not rely on CDN IP ranges as the sole authentication control if stronger origin authentication is supported. IP lists can change and must follow provider update processes.

## 12. Public and private objects

Object storage can serve static content directly or via CDN. Access rights can stem from bucket policies, object ACLs, identity policies, signed URLs, or origin access.

### Public objects

Use only for content cleared for public release. Check:

- Does the bucket/container allow public listing?
- Do any prefixes hold unreleased files?
- Do newly uploaded objects become public automatically?
- Are older versions or deleted objects still accessible via alternate URLs?
- Does the CDN cache revoked content?

### Private objects

For private documents:

- Disable public access by default.
- Verify identity and permissions before issuing links.
- Use signed URLs with short lifetimes and narrow object scope when needed.
- Never log full URLs in logs or tickets.
- Revoke access and invalidate caches when documents are deleted or reclassified.
- Verify thumbnails, previews, and derivative objects share equal protection.

Unguessable object keys do not replace authorization. A shared link acts as a bearer credential for its validity period.

## 13. HTTP methods, range requests, and resource limits

Static servers normally need `GET` and `HEAD`. Other methods should be enabled only when specifically required and controlled.

### Method policy

- Allow only methods needed for the served content.
- Never enable `PUT`, `POST`, or `DELETE` on static roots unless dedicated upload/admin functions exist.
- Reject unsupported methods with consistent responses.
- Verify proxies and origins do not enforce conflicting method policies.
- Do not leave WebDAV or file-management features exposed out of scope.

### Range requests

Range requests let clients fetch partial content, useful for media and large files. Review:

- Number of ranges allowed per request.
- Total bytes returned and size per part.
- Behavior on overlapping or invalid ranges.
- CPU and memory cost when building multipart responses.
- Cache behavior for `206` responses.
- Rate limits and concurrency for large files.

You do not necessarily need to disable `Range` on every server. Bound and test it against content types, origin capacity, and client requirements.

### Compression

Content compression saves bandwidth but must be configured by file type. Avoid re-compressing already compressed files like JPEG or ZIP without benefit. For responses mixing secret data and attacker-controlled data, evaluate compression side-channel risks in context.

## 14. TLS, security headers, and server information

Static file servers still require transport and response header protection.

Controls:

- Serve sensitive content exclusively over HTTPS.
- Maintain managed TLS configurations and certificate lifecycles.
- Redirect HTTP to HTTPS per policy without forming redirects from untrusted `Host` headers.
- Configure HSTS where appropriate for the full domain/subdomain scope.
- Set `X-Content-Type-Options: nosniff` on suitable responses.
- Apply CSP, `Referrer-Policy`, and `Permissions-Policy` per website functionality.
- Avoid unnecessarily leaking server or framework versions.
- Configure error pages not to leak filesystem paths or internal configuration.

Security headers must be applied consistently at the authoritative layer. If both CDN and origin set a header, define which layer owns it and prevent conflicting values.

## 15. Filesystem permissions and deployment workflows

Static servers only need read access to serve files. If the runtime process holds write rights, another flaw in the web server or application could allow modifying public content.

Principles:

- Runtime users have read-only access to required static zones.
- Deployment identities have write access strictly to the target release directory or bucket prefix.
- Do not share deployment credentials with content-serving credentials.
- Prevent web processes from modifying executable/script assets.
- Use immutable release artifacts or versioned deployments where appropriate.
- Verify owner/group/mode and ACLs post-deploy.
- Prevent upload users from writing into asset directories.
- Separate build workspaces from the document root.
- Audit file and policy changes.

### Immutable release directories

A common pattern is building artifacts in a pipeline, inspecting contents, and deploying into a dedicated release directory. The web server reads only approved releases. Version switching can use symlinks or routing config, provided targets stay within valid releases and cannot be altered by untrusted users.

## 16. Dotfiles, artifacts, and pre-release secret scanning

Release pipelines must inspect content slated for public serving, not just source code.

Checklist items can include:

- No `.env`, private keys, tokens, credentials, or internal config files.
- No backups, logs, database dumps, temporary files, or source control metadata.
- No test fixtures containing real data.
- No out-of-policy source maps or debug artifacts.
- No private or upload directories copied into public root.
- No symlinks escaping the release root.
- No unapproved executables or scripts.
- No sensitive metadata inside public images, PDFs, or documents.
- Release manifest lists only approved files.

Secret scanning catches some credentials, yet does not replace artifact review. A file containing sensitive data may lack secret-like strings and still need to remain private.

## 17. Logging, monitoring, and change detection

Static servers should record sufficient request and config-change data for investigations while avoiding logging sensitive data or signed URLs.

Useful log fields:

- Timestamp, request ID, and edge/origin identifier.
- Host, method, normalized path, and status code.
- Internal object/file ID if applicable.
- Cache status, age, upstream status, and byte count.
- Source identity or access decision if the endpoint is authenticated.
- User agent and network source per policy.
- TLS/protocol version when needed for investigation.
- Release/version or deployment ID.
- Changes to document root, bucket policy, CDN config, and file permissions.

Never log tokens, cookies, full signed URLs, or queries holding secrets. Redact query strings, retaining only operationally required parameters.

### Alerts

- Spikes in accesses to dotfiles, backups, or nonexistent paths.
- Frequent rejections triggered by path normalization or method policies.
- Files modified inside document root outside deployment windows.
- New public objects created or bucket policies relaxed.
- Origins receiving direct requests outside the expected CDN path.
- Unusual spikes in `403`/`404`/`5xx` rates or byte transfers.
- Caches serving revoked content.
- File checksum changes outside approved releases.
- Directory listing enabled against policy.

## 18. Inventory for static file servers

Each static serving surface should have a record describing paths, content sources, and policies.

| Field | Content to Record |
|---|---|
| Surface ID | Identifier |
| Service/host | Application, hostname, and environment |
| URL prefix | Path or route served |
| Server/CDN | Web server, proxy, static host, or CDN |
| Origin mapping | Document root, mount, bucket, and object prefix |
| Content class | Public asset, document, media, package, or private file |
| Access policy | Public, authenticated, signed URL, or role-based |
| Methods | `GET`, `HEAD`, and permitted methods |
| MIME policy | `Content-Type`, `nosniff`, and disposition |
| Cache policy | `Cache-Control`, `Vary`, key, TTL, and purge |
| Path controls | Canonicalization, symlinks, directory listing, and deny rules |
| Runtime permissions | OS user, filesystem ACL, and storage IAM |
| Deployment source | Pipeline, artifact registry, and deploy identity |
| TLS/security headers | Certificate, HSTS, CSP, and response policy |
| Monitoring | Access logs, change logs, checksums, and alerts |
| Owner/evidence | Owning team, configuration, and verification timestamp |

### Discovery sources

- Web server and reverse proxy configurations.
- CDN distributions, origins, and cache policies.
- Object storage bucket/container policies.
- Container images, volume mounts, and runtime users.
- Deployment pipelines and release manifests.
- Filesystem permissions, ACLs, and symlink inventories.
- DNS, certificate, and hostname catalogs.
- Access logs, flow logs, and storage audit events.

Combine declarative configurations with runtime observation. A route may be configured yet inactive; a bucket may be public despite a catalog listing it private; a file may exist in the document root without appearing in the release manifest.

## 19. Controlled static file server testing

Testing must only target approved hostnames, origins, buckets, environments, and accounts. Prefer configuration inspection and staging; never try to access private files or generate heavy load on out-of-scope production services.

Verification steps:

1. Cross-check hostnames, URL prefixes, and document root/origin mappings against the inventory.
2. Verify only approved directories or object prefixes are served.
3. Check directory listing and default index behavior against policy.
4. Confirm dotfiles, backups, logs, and unreleased artifacts are unreachable.
5. Verify path normalization behaves consistently across CDN, proxy, and origin.
6. Confirm symlinks, junctions, and mounts do not lead outside permitted root.
7. Verify method policies and `Range` request limits.
8. Check `Content-Type`, `nosniff`, `Content-Disposition`, and origin isolation.
9. Verify cache keys, TTL, `Vary`, and purging for public/private content.
10. Verify origins cannot be reached directly bypassing CDN policies.
11. Confirm runtime permissions are read-only and separate from deployment permissions.
12. Check logs, alerts, checksums, and rollback workflows.

### Completion criteria

- Every host/prefix has an owner and content classification.
- Document roots hold only approved content.
- Path mappings and canonicalization are verified.
- Directory listing and sensitive files are blocked per policy.
- Symlinks/mounts do not expand read scope unintentionally.
- Public/private content enforces proper authorization and cache policies.
- Runtime holds read-only access; deployment holds scoped write access.
- CDN and origin enforce consistent access policies.
- Content and configuration changes have an audit trail.

## 20. Common design mistakes

| Mistake | Risk | Remediation |
|---|---|---|
| Document root pointing to entire project | Exposes configs, source, logs, or backups | Isolate a dedicated `public` directory |
| Directory listing enabled by default | Exposes filenames and structure | Disable listing and publish only needed artifacts |
| Path mappings validated via string prefix | Can resolve outside root | Canonical path resolution and boundary checks |
| Following symlinks unrestricted | Serves files outside document root | Validate targets and restrict symlinks |
| User uploads placed in asset directory | Active content runs same-origin | Separate storage/origin and write rights |
| Public bucket holding private files too | Data leakage | Separate buckets/prefixes and access policies |
| CDN caching private responses | Data served to wrong users | `private`/`no-store` cache policy and proper keys |
| Origin directly reachable | Bypasses CDN policies and logging | Origin access control |
| MIME type taken from client | Browsers misinterpret content | Trusted content-based MIME and `nosniff` |
| Web server runtime holding write rights | Runtime flaws can tamper with public content | Separate read-only runtime and deploy identities |
| Releases containing backups or secrets | Exposes internal data | Artifact allowlists and secret/content scanning |
| Skipping cache purge on revocation | Old content persists at the edge | Invalidation and cache expiry checks |

## 21. Prioritizing risk reduction

Prioritize based on content sensitivity, accessibility, write permissions, origin placement, and cache scope.

| Scenario | Potential Impact | Priority |
|---|---|---|
| Document root contains configs or backups | Exposure of secrets, source, or operational data | High |
| Public bucket contains private objects | Mass data leakage | High |
| User uploads served same-origin with app | Stored XSS or active content | High |
| Origin directly accessible bypassing CDN | Bypasses access policies and monitoring | High |
| Web server runtime has write access to assets | Tampering with public content if compromised | High |
| Shared cache serving user-specific content | Cross-user/tenant leakage | High |
| Directory listing enabled in artifact directory | Exposes structure and unexpected files | Medium to High |
| Long cache for versioned/hashed assets | Acceptable if content is public and immutable | Monitor |

Do not rank solely on whether a file server is public. A public static server can be safely designed when serving only approved artifacts; an internal endpoint can be high-risk if serving sensitive data without authorization.

## 22. Lifecycle and change management

Static file servers change when adding hostnames, switching CDNs, altering document roots, updating web servers, modifying bucket policies, or deploying new releases.

| Phase | Activities |
|---|---|
| Design | Classify content, define hosts/prefixes, origins, and access policies |
| Review | Inspect root, path mappings, MIME, caching, symlinks, and permissions |
| Release | Build artifact allowlists, scan content, and deploy via scoped identity |
| Operations | Monitor requests, caching, file changes, and storage policies |
| Change | Evaluate routes, hostnames, headers, origins, and cache keys |
| Decommission | Remove content, purge caches, revoke URLs, and verify copies |

Every exception—such as enabling directory listing, public objects, or extra methods—requires an owner, justification, scope, and expiration. Do not leave debug configs or temporary origins active after investigations end.

## 23. Applied example: static assets and public docs

An enterprise portal serves JavaScript, CSS, logos, and user guides from a CDN. The origin is object storage; the application also stores customer contracts and invoices in the same cloud account.

Initial review revealed public assets and private documents shared one bucket under different prefixes. Bucket policy allowed broad reads, and the CDN cached by path even though certain responses varied by header. The team redesigned the setup:

| Component | Design | Controls |
|---|---|---|
| Public assets | Separate bucket/prefix holding only release artifacts | Scoped public read, versioned keys, and immutable caching |
| Private documents | Separate non-public storage | Authorization via API or short-lived signed URLs |
| CDN | Fetches public assets only from allowed origin | Origin access control and explicit cache keys |
| Build pipeline | Builds artifacts from release manifest | Secret scanning, file allowlist, and approval |
| Web runtime | Does not write to asset storage | Read-only access |
| Download API | Grants access per user/tenant | Object-level authorization and auditing |

The team separated the document root from the source repository, disabled directory listing, and stripped out-of-policy backups and source maps. They set `Content-Type` from the manifest, added `nosniff`, and served uploaded content from a dedicated origin. For private documents, the CDN does not cache user-scoped responses; signed URLs enforce short lifetimes and single-object scope.

Staging tests verified public assets remain downloadable, private documents deny anonymous access, the origin cannot bypass CDN policies, caches do not share user responses, and runtime cannot alter releases. When an asset is revoked, the pipeline purges the cache and verifies the edge stops serving stale copies beyond policy limits.

This example demonstrates that public/private separation must span storage, identity, origins, and caching. Using two URL prefixes inside one public bucket does not establish a trustworthy security boundary.

## 24. Self-check list

Before considering static file servers managed, verify:

1. Have hostnames, URL prefixes, servers, CDNs, and origins been inventoried?
2. Do document roots or object prefixes contain only approved content?
3. Are private files separated from public zones with permission checks enforced?
4. Are path normalization and canonicalization consistent between edge and origin?
5. Are symlinks, junctions, and mount points confined within permitted roots?
6. Do directory listing and default index behavior comply with policy?
7. Are dotfiles, backups, logs, dumps, secrets, and debug artifacts excluded from releases?
8. Are MIME types derived from trusted metadata with `nosniff` applied appropriately?
9. Are HTML/SVG/upload contents origin-isolated or served as attachments when required?
10. Do cache keys, `Vary`, TTL, and purging distinguish public vs. private content?
11. Is origin access restricted so CDN policies cannot be bypassed?
12. Are HTTP methods, `Range` requests, and compression appropriately bounded?
13. Does the runtime user hold read-only access while deployment identities hold narrow write scope?
14. Are TLS, certificates, security headers, and error pages managed?
15. Are logs, alerts, checksums, and file/config changes traceable?

If any answer is missing, document the host, URL prefix, root/origin, content type, permissions, and accountable verifier. A well-managed static file server must prove only permitted content is served, paths cannot escape designated zones, caches cannot leak data, and only approved pipelines can modify public artifacts.
