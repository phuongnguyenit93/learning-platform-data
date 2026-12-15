# Storage outside web root — Security requirements specification for storing files outside public serving zones

## 1. Security objective of storing outside web root

The web root is the content area mapped to HTTP by a web server or static-serving component. If a file resides in that area, the system may return its contents without passing through the application's authorization flow.

Storing files outside the web root separates two concerns: where the application keeps data and where the web server is permitted to serve content directly. This is a critical boundary for customer documents, case attachments, report exports, backups, and user-uploaded files.

In the `SECURITY_SECURITY_DESIGN_SECURITY_REQUIREMENTS` module, requirements must move beyond "put uploads in a separate directory" to verifiable conditions:

- Which components can map a storage path to a URL?
- Which files are permitted to be served publicly, and which must pass authorization?
- Are temporary files, previews, and exports kept at the same protection level?
- Who is authorized to read, write, or modify file-serving mappings?
- How does the download API identify the exact tenant and resource?
- If web server, CDN, or object storage configuration changes, what proves the boundary still holds?

This lesson uses a multi-tenant case management portal as an example. Documents in cases are private; only users currently authorized on the case may download them. Numbers appearing in examples are design assumptions, not mandatory thresholds for all systems.

## 2. Web root is a serving mapping, not just a directory name

A layout may be designed as follows:

```text
/srv/portal/public/
    app.css
    app.js
    logo.png

/srv/portal-private/
    objects/
    quarantine/
    temporary-exports/
```

In this example:

- `/srv/portal/public/` is mapped to serve public static assets.
- `/srv/portal-private/` is a private data area with no static mapping exposed to clients.
- The application or file-access service uses dedicated privileges to read required content.
- Clients request resources using a resource ID rather than sending storage paths as the basis for reading files.

On Windows, the same concept can be represented by paths such as `D:/apps/portal/wwwroot` and `D:/data/portal-private`. Drive letters or directory names do not create security guarantees; guarantees come from serving configurations, access permissions, and actual processing flows.

### 2.1. Aliases can re-expose private zones

A directory outside the document root can still become public if an alias, static route, volume mount, reverse proxy, or other component maps it to HTTP.

Logical example:

```text
Document root: /srv/portal/public

Additional mapping:
    /files/* → /srv/portal-private/objects/*
```

In this case, the filesystem location sits outside the document root, yet content still has a direct serving path. A requirement that checks only directory location will miss that access path.

All mappings capable of reaching the data must be inventoried: primary web server, application static middleware, sidecar containers, admin ports, CDNs, origins, and relevant deployment environments.

### 2.2. Web root differs from project root

Source code directories, process working directories, and the document root may differ. A file outside the project can still be served by another server; a file inside the project may not be mapped externally.

Therefore, specifications should describe serving boundaries and permissions rather than relying on names like `uploads`, `private`, or relative placement to source code.

### 2.3. Object storage lacks the same physical directory concept

In object storage, a prefix like `private/` is usually just part of the object identifier. Prefix names do not create privacy permissions.

Specify bucket/container, policies, service identities, endpoints, public-access settings, and CDN/origin configurations. The equivalent objective is that private objects have no public read path outside approved access mechanisms.

## 3. Why is this a business logic security requirement?

A case portal may enforce permissions properly in `GET /documents/{id}`, yet if the same file is reachable via `/uploads/filename.pdf`, users can bypass the business decision.

The risk is not merely guessing filenames. URLs can leak via browser history, logs, messages, metadata, or a previously authorized account. Hard-to-guess names reduce random discovery but do not replace authorization.

Beyond data leakage, storing user content in an executable or renderable zone can also create untrusted-content execution risks. For example, a file processed as a script or template can enter a dangerous flow depending on platform configuration.

Placing files outside the web root cuts off direct access paths, yet the application must still control how files are read, processed, and returned. If the application loads uploaded files as code or templates itself, residing outside the web root does not stop that behavior.

### 3.1. Three distinct objectives that must coordinate

| Objective | Question to answer |
| --- | --- |
| Restrict servability | Are there any static or public paths to private data? |
| Business access control | Is the current subject authorized to read the specific resource? |
| Safe content processing and delivery | Can files be executed, rendered, or used outside policy? |

A solution satisfying the first objective must still prove the remaining two across system scope.

## 4. Threat model and assets to protect

| Scenario | Consequence | Requirement direction |
| --- | --- | --- |
| Private files placed in static zone | Bypasses application authorization | Private zone has no public serving mapping |
| Alias or static middleware points into private zone | Re-exposes data despite moving folders | Inventory and test all mapping paths |
| Client sends path instead of resource ID | Reads out-of-scope resources | Server maps IDs to controlled storage references |
| User swaps resource ID of another tenant | Accesses unauthorized documents | Authorize resource and tenant before returning metadata/content |
| Temp files created in public directory | Brief exposure window | All retention stages remain in protected zones |
| Thumbnails, previews, or exports stored publicly | Leaks derived versions of sensitive data | Derived artifacts retain matching classification and access policy |
| Public bucket or origin | Private API bypassed via another endpoint | Control policies and origin access |
| Symlinks or path changes at read time | Escapes storage zone boundary | Resolve resources using traversal- and race-resistant mechanisms |
| CDN caches content after permission changes | Distributes data under stale state | Cache policy compatible with revocation requirements |
| Uploaded file used as code/template | Affects server or users | Never treat upload data as code; isolate processing/display flows |
| Logs or error messages expose authorized URLs | Leaks access capability or storage layout | Limit logged data, redact sensitive info |
| Private storage grows unbounded | Disk exhaustion impacting availability | Quotas, file limits, cleanup, and capacity monitoring |

Assets include original content, derived artifacts, sensitive metadata, access rights, and distribution-path control. Never check only the original file while ignoring previews or files copied to another environment.

## 5. Access architecture through authorization control

For private documents, a logical architecture may look like:

```text
Client
   |
   | GET /documents/{resource_id}/content
   v
Application access point
   |
   +--> Authenticate subject
   +--> Determine tenant from trusted context
   +--> Read metadata and current policy
   +--> Authorize specific case/document access
   +--> Verify document state is releasable
   |
   v
Storage access service
   |
   | server-managed storage reference
   v
Private storage zone, no public static path
   |
   v
Deliver content per delivery policy and audit
```

### 5.1. Metadata separated from user filenames

A resource record may contain:

```json
{
  "resource_id": "doc-482",
  "tenant_id": "tenant-07",
  "parent_record_id": "case-915",
  "storage_reference": "object-ref-a83",
  "storage_version": "version-4",
  "original_filename": "ho-so.pdf",
  "classification": "private",
  "release_state": "APPROVED_FOR_DOWNLOAD",
  "content_type": "application/pdf",
  "size_bytes": 248120
}
```

This illustrates server-side metadata. Returning `storage_reference` to the client is not required. The original filename is for display and should not be used directly as an authorized read path.

Hard-to-guess resource IDs do not replace authorization checks. Tenant relationships, parent cases, state, and policy must be verified from an authoritative source.

### 5.2. Prevent clients from choosing read locations

An API accepting `path=/some/location` or arbitrary object keys can turn the application into an unintended file reader. Design should prefer receiving business identifiers, which the server maps to managed resources.

If a feature genuinely requires path-structured input, requirements must define value domains, boundaries, and safe resolution mechanisms. Never assume URL decoding or directory joining handles all issues.

### 5.3. Pseudocode for the download path

```text
download(resource_id, request_context):
    identity = authenticate(request_context)
    tenant = verified_tenant(identity, request_context)

    metadata = load_resource_in_tenant(resource_id, tenant)
    authorize_read(identity, metadata, current_policy)
    require_downloadable_state(metadata)

    handle = private_storage.open_managed_reference(
        metadata.storage_reference,
        metadata.storage_version
    )

    record_access_decision_without_secrets(identity, metadata)
    return stream_with_approved_headers(handle, metadata)
```

Pseudocode does not replace implementation design. `open_managed_reference` must open only valid backend resources, protecting storage boundaries and versions. It must never be implemented by trusting a client-supplied path.

Release state must bind to the exact inspected content or version. If an object can be overwritten after approval, checking a flag on the resource alone does not ensure served content remains approved.

## 6. Protecting storage boundaries on the filesystem

### 6.1. Least privilege by role

If the architecture separates static-serving processes from the application, static processes can be restricted to reading only the public zone, while the application or file service reads the private zone as needed.

An illustrative permissions matrix:

| Subject | Public zone | Private zone | Mapping-change permission |
| --- | --- | --- | --- |
| Dedicated static process | Read published content | No read if architecture does not require it | No |
| Application/file service | Per deployment needs | Only necessary operations | Cannot alter web server config |
| File processing worker | Never write user content into public zone | Read/write assigned zone | No |
| Controlled deployment pipeline | Update app assets per process | No default read of customer documents | Change via permissions and config review |
| Authorized administrator | Per duty | Per duty, audited | Per approved process |

The matrix must reflect actual deployment. If the static server and application share a process or identity, do not claim OS-level privilege separation as two independent subjects. Describe the boundary's limits and remaining defense layers instead.

### 6.2. Prevent user content from becoming deployed code

Upload write paths must not overwrite application assets, serving configs, or executable code. Public zones and deployment artifacts should be protected from unnecessary write access by file-processing flows.

Never use upload directories as sources for scripts, templates, or dynamic configurations. A mount disabling direct execution does not prevent an interpreter from reading the content and executing it as code.

Specifications should focus on the outcome: user data must not become privileged code or configuration of the application across any inventoried paths.

### 6.3. Path boundaries and symlinks

If the backend uses filesystem paths, control ways access can escape the permitted zone:

- Parent-directory traversal components.
- Absolute paths or platform-special forms.
- Decoding, separator, or normalization discrepancies.
- Unexpected symlinks, links, or mounts.
- File or path modification between check and open.

Checking whether a string starts with a prefix is insufficient to prove the actual resource resides in the permitted zone. Canonicalizing and then opening later can also race if another actor can alter intermediate paths.

Choose resource-opening mechanisms and permission controls suited to the platform and test on the target OS. Risk can be reduced by preventing untrusted actors from creating directory structures or links inside zones used by the application.

This lesson specifies boundary requirements rather than prescribing a single path-handling function for every platform.

### 6.4. Content identifiers and versions

The application should manage storage identifiers independently from user-supplied names. When guaranteeing post-inspection content cannot change, bind release state to versions, immutable content, or equivalent mechanisms.

Never mark a resource downloadable and allow another upload path to replace the underlying object without re-evaluation. Storage outside the web root does not close this gap on its own.

## 7. Covering the entire file lifecycle

### 7.1. Temporary files also contain real data

An upload flow may pass through:

```text
Receive data
    → protected temporary zone
    → processing/inspection waiting zone
    → managed private storage zone
    → release via authorization control
    → expiration/deletion per policy
```

Never create files in a public directory and move them out afterward. Even a brief window is an exposure window, especially when names or URLs are predictable.

Identify temporary areas used by libraries, frameworks, workers, and the OS under deployment configuration. The application choosing a safe final folder does not prove every prior stage stayed outside serving zones.

### 7.2. Derived artifacts must retain policy

Thumbnails, previews, OCR outputs, compressed archives, and exports can reveal all or part of the original data.

A sound requirement is that every derived artifact links to the resource and appropriate policy, never downgraded to public simply for being a small image or intermediate file.

If there is an intentional feature to make a document public, require a dedicated release decision with proper permissions and version. Never use preview generation as an implicit publication step.

### 7.3. Cleanup and capacity

Private zones can still fill disk or storage. Bound sizes, counts, total capacity, temp-file age, and processing jobs within chosen scopes.

Cleanup must delete only system-managed resources per policy. Never use client-sent paths to build the deletion set.

If storage is shared across tenants or resources, check references and permissions before deleting. Internally deduplicated content does not make read or delete permissions identical across resources.

### 7.4. Backup, migration, and restore

Backups, migrated data, and restored data must likewise never land in a zone with unintended public mappings.

After restore, verify policies, mappings, permission metadata, and versions before opening downloads. A recreated bucket with different defaults can break boundaries even if content restored accurately.

Deleting a document from source does not automatically remove backups, caches, or user-downloaded copies. Retention and data-handling requirements must distinguish these scopes.

## 8. Controlled content delivery paths

### 8.1. Application file streaming

The application can check authorization and then read and stream the file. Bound resources such as concurrent downloads, duration, bandwidth, or size based on risk.

Never load every large file into memory just to avoid static serving. Delivery mechanisms must satisfy both security and availability.

The key requirement is that read permission is evaluated for the exact resource and version returned, rather than merely placing a login-protected endpoint in front.

### 8.2. Internal handoff after authorization

Some architectures let the application authorize and then hand off file transfer to the web server via an internal mechanism.

That mechanism must ensure:

- Clients cannot call internal paths directly to bypass the application.
- Only trusted components generate handoff instructions.
- Clients cannot choose target paths, headers, or privileged storage references.
- The handed-off resource matches the checked resource.
- Configuration does not turn the internal zone into a public alias.

Returning a header from the main API does not prove safety. External access paths and control over that instruction must be tested.

### 8.3. Temporarily authorized URLs

A temporarily authorized URL may be used in an approved architecture. It typically grants access capability to the URL holder within the issued conditions.

Specify object, version, method, expiration, shareability, revocability, and where the URL may be logged. Short TTLs reduce the usage window without guaranteeing immediate revocation.

For example, if the requirement mandates rejecting every new request immediately after revocation at the decision point, a URL remaining usable for 5 minutes without re-checking permissions may fail that requirement.

In this lesson's case-portal example, the default path is downloading through authorization checks. Adding temporary URLs requires an explicit architectural decision and acceptance criteria rather than treating it as a security-neutral implementation detail.

### 8.4. HEAD, Range, and preview paths

Authorization checks must cover methods and variants capable of returning content or sensitive metadata, including `HEAD`, partial downloads, previews, and converted artifacts.

Do not guard only full `GET` while another path returns size, partial content, or previews to unauthorized users.

Similarly, cache-validation or metadata responses must not disclose resource existence outside the chosen error policy.

## 9. Headers, rendering, and caching

### 9.1. Controlling how content is returned

For downloaded files, the server must choose content type and delivery mode per policy. User-supplied filenames are not trusted sources for building raw headers.

An illustrative response for a private download might include:

```http
Content-Type: application/octet-stream
Content-Disposition: attachment; filename="document.pdf"
Cache-Control: private, no-store
```

This illustrates a private download case, not the sole configuration for every document type. Actual filenames must be encoded and handled using platform-appropriate mechanisms, preventing control characters or structures that alter headers.

Forcing `attachment` helps control UX and lowers some unintended rendering risks, but does not replace authorization or active-content isolation designs.

If in-browser preview is allowed, separately evaluate content type, origin, cookies, executability, and access rights. Never enable inline display for all uploads based on extensions.

### 9.2. Caches can bypass authorization checks

If a shared cache stores responses by URL while ignoring authorization context, another user may receive data without hitting the origin.

Specify clearly:

- Which layers may cache private content.
- Whether cache keys and sharing scopes match permissions.
- How distribution stops when permissions change or documents are revoked.
- How items cached prior to policy changes are handled.
- Whether downloads via origin and CDN carry equal protection.

Adding a header today does not purge previously cached copies. Configuration changes must include checking and handling lingering content per platform mechanisms.

### 9.3. Scope of permission revocation

A policy may require every new download request to verify current permissions. Clarify behavior for transfers already authorized prior to revocation: continue or interrupt based on capability and risk.

Never promise that permission revocation deletes data already downloaded onto user devices. That lies outside the guarantees of storing outside the web root.

## 10. Object storage, CDN, and origin

### 10.1. Do not rely on the name "private"

For object storage, check effective bucket/container and object permissions, not just prefix names.

Paths to inspect include object read endpoints, website-hosting endpoints if enabled, CDNs, direct origins, temporary URLs, and sharing tools. Blocking object listing does not block reading when the exact key is known.

Applications need least-privilege identities. Upload permissions do not inherently need permission to edit policies or make objects public; read access for one feature does not inherently need access to all buckets.

### 10.2. CDNs need proper origin access controls

A protected CDN does not prevent leaks if clients can read origin objects directly. Conversely, a private origin can still be exposed publicly through overly broad CDN distribution rules.

Architecture must protect both directions: who can fetch from the origin and who can receive content from the distribution layer. Constraints must match the chosen platform's mechanisms.

### 10.3. Configuration is part of the security boundary

Manage changes to aliases, static routes, bucket policies, identity permissions, and CDN rules. A convenient debugging change can open a new public path.

Automated checks of known configurations can combine with external access probes. Configuration analysis and behavioral testing complement each other; either alone can miss divergences from expectations.

Never use an internal privileged check path to conclude public clients are blocked. Permission groups and network paths must match the threat model.

## 11. Illustrative set of security requirements

The requirements below apply to private documents in the case portal. Filesystem or object-storage requirements apply per actual backend; do not assume an architecture must use both.

| ID | Verifiable requirement | Owner | Acceptance evidence |
| --- | --- | --- | --- |
| OWR-01 | Maintain an inventory of public zones, private zones, and all HTTP/CDN/origin mappings capable of serving them; private documents must not reside in out-of-policy static serving zones. | Platform/service owner | Reconcile effective configs, mounts, and routes; probe from real entry points. |
| OWR-02 | Private files must be stored outside the web root with no alias, static route, or equivalent public path reaching that zone. | Platform | Use private fixtures with recognizable markers; direct probes across all inventoried paths return no content outside approved mechanisms. |
| OWR-03 | All temporary, pending-inspection, derived, and export stages must maintain protection matching classification; never create temporary public copies to move later. | Application/worker | Observe locations and permissions throughout flows including failures and cancellations; previews/exports have no separate leak path. |
| OWR-04 | APIs accept resource IDs and map them to storage references; clients must not choose read locations or system fields governing storage placement. | Application | Modifying paths, keys, storage references, and original filenames yields no out-of-scope read/write. |
| OWR-05 | Each new download request must authenticate and authorize exact tenant, resource, parent case, and current state at the specified decision point. | Security/application | Authorized subjects download exact content; outside tenants, revoked subjects, and unreleased resources are blocked per policy. |
| OWR-06 | Delivered content version must match the approved version; replacing content must not preserve release validity outside workflow. | Application/storage | Swapping object or version post-check does not serve new content; test races during mapping and opening. |
| OWR-07 | Filesystem permissions or storage policies must follow least privilege per role; upload flows must not alter code, serving configs, or make private resources public. | Platform/security | Test permissions per real identity; mapping/policy changes require controlled authorization and audit trails. |
| OWR-08 | Resource-opening mechanisms must protect backend boundaries against traversal paths, links, and concurrent changes per applicable platform. | Application/platform | Test special paths, out-of-zone links, and intermediate swaps; no data read outside managed set. |
| OWR-09 | `HEAD`, `Range`, previews, derived downloads, and internal handoffs must preserve controls equivalent to primary downloads; clients cannot invoke internal paths directly. | Application/platform | Test each variant and probe internal paths directly; no out-of-policy content or metadata returned. |
| OWR-10 | Delivery and caching must align with classification and revocation requirements; filenames must not construct raw headers, and errors must not leak sensitive locations. | API owner/platform | Inspect headers, bodies, shared caches, permission changes, and error responses; no cross-subject leaks. |
| OWR-11 | For object storage/CDN, origin objects and distribution paths must enforce approved policies; blocking listing is insufficient if key-based `GET` remains public. | Platform | Test object, website, CDN, and origin endpoints per architecture; unauthorized identities cannot fetch fixtures. |
| OWR-12 | Access decisions and serving-boundary changes must be traceable; logs must not contain credentials or out-of-policy authorized URLs. | Operations/security | Audit linking actor, tenant, resource, decision, and config changes; verify logs hold no access secrets. |
| OWR-13 | Temporary and private zones must enforce quotas, retention age, cleanup, and capacity alerts per approved budgets. | Service owner/operations | Load test to limits; system rejects or sheds load properly, cleanup never deletes out-of-scope resources. |
| OWR-14 | Changes to serving config, storage migrations, or restores must re-verify public accessibility, permissions, and release states prior to opening traffic. | Service owner | Post-change verification evidence; fixtures do not become public via new default policies/mappings. |

`OWR-02` must be read together with `OWR-05`: having no static public path does not mean the application endpoint checks permissions properly. Both distribution boundaries and authorization decisions must pass.

If the system intentionally uses temporary URLs or publishes public documents, separate classifications and policies are required. Do not flag every direct path as a bug when it is an approved mechanism, but prove scope, expiration, and issuance permissions.

### 11.1. Detailed specification template

```text
ID: OWR-02
Objective: prevent bypassing authorization via static URLs or public origins
Risk: R-FILE-02 — private documents served outside controlled paths
Scope:
  - Originals, temp files, previews, and exports classified as private
  - Inventoried HTTP entry points, static middleware, proxies, CDNs/origins
Conditions:
  - Located outside public serving zones on the corresponding backend
  - No alternative mapping re-exposing the same data
  - No public object policy outside approved mechanisms
Acceptance:
  - Use existing fixture with known content marker and metadata
  - Test anonymous, authenticated unauthorized user, and another tenant
  - Test both expected URLs and effective mapped paths
  - Return no sensitive content/metadata outside policy
Owner: platform team, coordinating with application and security teams
Tests: T-OWR-01, T-OWR-02, T-OWR-08
Evidence: effective configuration, HTTP outcomes, and fixture comparison
```

Project specifications must replace generic role names with concrete owners and list enough entry points for testing. "All URLs are safe" cannot be verified without knowing which serving paths exist.

## 12. Acceptance test matrix

Test in controlled environments with synthetic files rather than using real documents solely to prove public access. Fixtures must be distinct enough to differentiate file contents from login pages, error pages, or default app pages.

| Test ID | Test condition | Expected result | Traceability |
| --- | --- | --- | --- |
| T-OWR-01 | Create private fixture and attempt direct reads across inventoried static/web-root mappings. | No fixture content returned outside approved paths, even with known filename or guessed location. | OWR-01, 02 |
| T-OWR-02 | Inspect configs for aliases/static middleware/mounts pointing to private zone; in controlled test, inject a misconfigured mapping to verify detection. | Config checks and behavioral probes catch public exposure; not relying solely on directory placement. | OWR-01, 02, 14 |
| T-OWR-03 | Download via API as authorized user, anonymous, another tenant, unauthorized user, and newly revoked user. | Only subjects authorized at decision point receive content; error policy reveals no out-of-scope resources. | OWR-04, 05 |
| T-OWR-04 | Tamper with resource ID, path, object key, filename, storage reference, and platform path components. | Cannot select files outside allowed metadata; no out-of-boundary read/write. | OWR-04, 08 |
| T-OWR-05 | Create links or modify intermediate paths under race conditions permitted by the privilege model. | Resource-opening mechanism does not escape zone or return wrong resource; permissions block out-of-policy link creation. | OWR-06, 07, 08 |
| T-OWR-06 | Monitor running, failed, and cancelled uploads; generate previews and exports. | All temp/derived copies retain protection; zero window of appearance in public zones. | OWR-03, 13 |
| T-OWR-07 | Replace content/object version after release approval and request download. | Never serves new content on stale verdict against policy; actual version matches inspection. | OWR-05, 06 |
| T-OWR-08 | For object storage/CDN, try `GET` by known key, listing, direct origin, website endpoint, and CDN route. | No out-of-policy public path; denying listing does not mask open `GET`. | OWR-02, 11 |
| T-OWR-09 | Try `HEAD`, partial `Range`, previews, derived documents, and direct calls to internal handoff paths. | All variants retain controls; clients cannot choose internal destinations. | OWR-09 |
| T-OWR-10 | Download while authorized, revoke permissions, then retry new requests as prior owner and others; test through cache/CDN. | Matches published revocation and cache requirements; one user's response not served to another. | OWR-05, 10 |
| T-OWR-11 | Use filenames with special characters; induce backend errors; inspect audits and logs. | Headers constructed safely; no leaked paths/credentials/out-of-policy authorized URLs; audit reconciles cleanly. | OWR-10, 12 |
| T-OWR-12 | Drive storage or temp zone to quota, run cleanup, and test multi-tenant isolation. | No out-of-budget exhaustion; cleanup affects only in-scope policy-eligible resources. | OWR-13 |
| T-OWR-13 | Restore or migrate to an environment with different serving config, then run checks before opening traffic. | Mappings/policies/permissions verified; private data does not accidentally become public. | OWR-14 |

If temporarily authorized URLs are used, add tests for expiration, wrong resource/version, out-of-scope sharing, and revocation per published guarantees. Do not extrapolate API-proxy flow results to direct URL flows.

### 12.1. What constitutes insufficient evidence?

- Root directory returns 403 while a specific file still downloads.
- One URL returns 404 while another alias or origin returns content.
- Directory listing is disabled yet `GET` by key remains public.
- Unauthenticated users are blocked at the API while the static route stays open.
- Filename is hard to guess yet an exposed URL still works.
- Original file is private yet its preview or export is publicly cached.
- Source config is correct yet running config differs from expectations.

Content, metadata, and actual serving paths must be verified. An HTTP 200 might just be a default app shell; an HTTP 403/404 on one path does not prove remaining paths are blocked.

### 12.2. Recording test scope

Reports should include application version, effective config, route/origin list, backend, test identities, fixtures, requests, responses, and content comparisons.

Never include real documents, credentials, or still-valid authorized URLs in reports. Use synthetic data and redact reusable access details.

## 13. Traceability across the development lifecycle

Minimum traceability chain:

```text
Data security objective
    → Access path capable of bypassing controls
    → OWR-xx requirement
    → Storage zone, mapping, permissions, and download mechanism
    → T-OWR-xx test
    → Audit, change checks, and recovery checks
```

| Objective | Risk | Requirements | Design/verification |
| --- | --- | --- | --- |
| Prevent document leaks via static | Private file has public mapping | OWR-01, 02 | Private zone and mapping inventory; T-OWR-01, 02 |
| Preserve tenant boundaries | Swapped ID or storage reference | OWR-04, 05 | Authoritative metadata and resource authorization; T-OWR-03, 04 |
| Prevent leaks via intermediates | Public temp/preview/export | OWR-03 | Protected file lifecycle; T-OWR-06 |
| Serve exact approved content | Object modified after check | OWR-06 | Version binding; T-OWR-07 |
| Prevent CDN/origin bypass | Distribution layer right but origin public | OWR-10, 11 | Origin and cache policies; T-OWR-08, 10 |
| Preserve boundaries after changes | New mappings or policies differ from defaults | OWR-14 | Post-deploy/migrate/restore checks; T-OWR-13 |

Whenever adding previews, changing temp-file locations, enabling CDN, switching static-serving frameworks, or adding volume mounts, re-evaluate scope.

Permission to alter configuration is also part of design. If every worker can edit policies or write files into the web root, boundaries are hard to sustain over time even if initial configuration was right.

Exceptions require data classification, scope, expiration, residual risk, compensating controls, and approver. A debug route must never silently bypass private-document policies.

## 14. Common specification pitfalls

| Phrasing or implementation | Why it is insufficient | How to improve |
| --- | --- | --- |
| "Rename `uploads` to `private`." | Name does not change mappings or policies | Check serving zones and effective permissions |
| "Outside document root means safe." | Aliases or other servers can re-expose | Inventory all entry points and test real content |
| "Random names so nobody can download." | URLs can leak or be shared | Enforce authorization or conditionally issued capability |
| "API login is enough." | Static/origin paths can bypass API | Protect both indirect and direct paths |
| "No listing means private." | Knowing key still permits `GET` | Enforce read authorization on specific objects |
| "Move outside after upload finishes." | Exposure window exists in public zone | Pick protected temp zone from the start |
| "Previews have little data so can be public." | May leak sensitive content or metadata | Keep classification and permissions matching original |
| "Only `GET` needs authorization." | `HEAD`, `Range`, or other variants can leak | Enforce controls on all distribution paths |
| "Adding `no-store` clears all caches." | Stale copies can linger | Define explicit cache and change-handling plans |
| "Mounting non-executable is enough." | App can still read and interpret as code | Never feed user content into execution flows |
| "App sends the path itself, so it's trusted." | Path may originate from client or tampered metadata | Server-managed storage references and controlled write rights |
| "Once data is restored, open the service." | New policies or mappings may differ | Re-verify boundaries and permissions before opening traffic |

## 15. Applied exercise

A platform receives job-application documents. Originals sit in the application's upload folder, previews are generated into the static folder, and exports are placed in a URL-readable bucket. The case API checks permissions, yet file URLs are sent directly to browsers.

Perform the following:

1. List all paths capable of reading content without passing through case authorization decisions.
2. Define public zones, private zones, temporary zones, and derived artifacts.
3. Propose an architecture: resource ID → metadata → authorization → storage reference → distribution.
4. Write six requirements with ID, scope, pass conditions, owner, and acceptance evidence.
5. Design tests for public aliases, another tenant, previews, caches, origins, and restores.
6. Explain the difference between hard-to-guess object names and authorized access mechanisms.
7. If temporary URLs are used, state scope, expiration, shareability, and revocation limits.
8. Identify additional controls needed so user files never become code or out-of-policy processed content.

A strong answer must prove documents have no out-of-policy serving path throughout their lifecycle while preserving resource authorization and appropriate delivery.

## 16. Requirement acceptance checklist

- Have web root, project root, and other mappings been distinguished?
- Is there a complete inventory of static routes, aliases, CDNs, and origins?
- Is private data outside all out-of-policy public serving zones?
- Do temporary files, quarantine, previews, and exports share appropriate protection levels?
- Are clients prevented from choosing paths or privileged storage references?
- Does every new request check tenant, resource, state, and current permissions?
- Does actual content match the approved version?
- Do write permissions prevent uploads from modifying code, configs, or serving policies?
- Do file-opening mechanisms protect boundaries and races per platform?
- Are `HEAD`, `Range`, previews, and internal handoffs controlled?
- Are caches and temporary URLs compatible with published revocation guarantees?
- Is object storage tested with key-based `GET`, not just listing?
- Are auditing, quotas, cleanup, and retention specified?
- Are boundaries re-checked after migrations or restores before opening traffic?
- Do tests reconcile actual fixture contents across all inventoried paths?

Storing outside the web root delivers security value when data location, serving mappings, and access control together form a verifiable boundary maintained consistently from file creation through distribution and end of lifecycle.
