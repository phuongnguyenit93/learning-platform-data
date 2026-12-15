# Static resource policy

## 1. Objective of static resource policy

**Static resource policy** is the set of requirements specifying which file-based resources may be served, who may read or modify them, through which paths, with which content types and caching policies, and how they are released and revoked.

Static resources can include JavaScript, CSS, fonts, images, icons, documents, and public application configuration files. "Static" describes how content is distributed; it does not determine whether a resource is public.

For example, a UI CSS file may be intended for everyone. A static contract PDF still requires authorization checks. A user-uploaded HTML file can contain active content even when stored like an ordinary object.

In the **File and resource security** chapter, policy must protect three objective groups:

- Never expose private files, secrets, or unreleased artifacts.
- Never allow untrusted content to run as code under application privileges.
- Deliver the exact version, content type, and cache scope, even through CDNs or operational failures.

After this lesson, learners can convert those objectives into measurable requirements tied to threat models, architectural design, and test evidence.

**Paths, domains, and numeric thresholds in this lesson are specification examples, not universal configurations for every system.**

## 2. Scenario and threat model

Suppose a multi-tenant case management platform has:

- The application at `app.example.test`.
- Pipeline-published UI assets at `static.example.test`.
- Case files accessed through an authenticated resource gate.
- A quarantined upload zone not permitted to serve users.
- A CDN serving public assets.

Tenant is the organizational boundary; read rights on case files depend on tenant, user, resource, and file state.

| Scenario | Risk to prevent |
| --- | --- |
| Placing the entire build folder or workspace into web root | Exposes configs, source maps, or unintended artifacts |
| Treating every URL ending in `.css` or `.png` as public | Private responses cached or skip authorization |
| Letting users write where JavaScript is distributed | Uploaded content becomes application code |
| Sensitive files entering shared caches | Others receive a prior user's response |
| Blocking only at CDN while origin stays public | Access bypassing policy |
| Paths normalized differently across layers | Reading outside folders or hitting wrong routes |
| Files returned with wrong MIME types | Browsers handle content differently than intended |
| CDN or external dependencies alter asset contents | Unapproved code loaded into the application |
| Rolling back HTML while deleting old assets too soon | Pages reference missing resources |
| Revoking private files while stale caches or URLs keep working | Effective access outlives commitment |

### Sample traceability chain

| Element | Example |
| --- | --- |
| Risk | Private PDF cached by CDN as a public static asset |
| Objective | Prevent sharing private responses across users or tenants |
| Requirement | Private files traverse authorization gate; shared caches must not store them |
| Design | Layered route and storage separation, cache bypass, proper headers, private origin |
| Evidence | Same URL invoked sequentially by authorized user, another user, and anonymous |

Enabling "static middleware" in config cannot replace these decisions.

## 3. Classify before choosing delivery mechanisms

### 3.1. Policy table by resource class

| Class | Examples | Read rights | Write or publish rights | Reference caching |
| --- | --- | --- | --- | --- |
| Public app assets | Approved JS, CSS, fonts, logos | May be anonymous | Pipeline or release role | Long cache if URL embeds immutable version |
| Public entry HTML | App shell identical for everyone | May be anonymous | Release pipeline | Revalidate or short TTL per update needs |
| Public config files | Public endpoints, non-sensitive feature flags | Per product disclosure | Config role | Explicitly defined TTL |
| Private business files | Cases, tenant documents | Per current permissions | Controlled business flow | In example: no HTTP cache storage |
| Untrusted user content | Uploads, unapproved previews | Only authorized inspection components | Upload flow | Never served publicly |
| Internal artifacts | Secrets, backups, logs, unapproved source maps | Not via public asset paths | Internal processes | Outside release catalog |

Never infer class from file extensions. Classification must rely on authoritative routes, release manifests, or resource metadata.

A private image does not become public because its MIME is `image/png`. A public JSON file must also not hold secrets merely for being called runtime config.

### 3.2. Public means copyable

All JavaScript, CSS, or config sent to browsers must be treated as readable by users. Minifying, obfuscating variables, or hiding paths does not protect secrets.

Never embed passwords, private keys, service credentials, or server-only values in bundles, source maps, or public configs.

Identifiers or keys intentionally public per product design still require proper scope and usage limits. Policy must distinguish them from secrets rather than relying on whether a field name contains `"key"`.

### 3.3. Source maps and auxiliary artifacts

Source maps can serve valid debugging needs, yet require explicit release decisions. In the example, source maps sit outside public artifacts; copies used by observability tools travel over authorized channels.

Also classify backup files, suffixed copies, environment configs, VCS directories, test fixtures, and build reports. Blocking one filename does not replace an allowlisted release manifest.

## 4. Storage boundaries, paths, and write rights

### 4.1. Serve only selected artifacts

The public web root must be built from approved release artifacts rather than pointing at the whole workspace or runtime data directories.

A manifest may enumerate:

```text
logical_name
public_path
content_digest
content_type
content_length
release_id
cache_profile
```

Only the pipeline holds write permissions to public asset storage. Application accounts, upload users, and case-processing workers must never modify published JS or CSS.

Static handlers must not execute server-side scripts inside this zone. A file accidentally placed in the web root must never trigger PHP, JSP, or unintended execution engines.

### 4.2. Keep paths within permitted scope

When mapping URLs to filesystems:

- Parse and normalize under uniform rules across proxies and origins.
- Reject ambiguous or invalid representations per contract.
- Verify the final path sits within the permitted root directory.
- Maintain policies for symlinks and OS path separators.
- Never rely on simple string prefix comparisons.

For example, starting with `/srv/public` does not prove containment in that folder if the real path is `/srv/public-backup`. Checks must evaluate path-component boundaries and the real object opened.

With object storage, bind bucket, prefix, object key, and authorized roles. Never let clients pass arbitrary paths for server accounts to read using broader privileges.

Immutable access paths via manifests or resource IDs narrow scope, yet still require permission and storage-config checks.

### 4.3. Prevent fallbacks from widening access

Directory listing must be disabled unless a specifically designed, authorized listing feature exists.

SPAs may return entry HTML for permitted UI routes. Never apply that same fallback to APIs, private files, internal config paths, or missing assets.

A request to `/assets/missing.js` must yield a contract-accurate missing-resource response rather than silently returning an HTML login page with a success status.

A route carrying a static-looking suffix must not trick CDNs or proxies into treating dynamic responses as public. Test this explicitly to prevent data leaks via cache misclassification.

### 4.4. Origins are not bypass paths

If policy mandates traversing a CDN or resource gate, direct origin paths must enforce matching controls.

Use service identities, network policies, and storage permissions matching architecture. Never rely solely on a secret header clients could spoof if the origin stays open to all sources.

Check secondary hostnames, bucket endpoints, legacy aliases, and lingering deployments within management scope.

## 5. Content types and browser handling

### 5.1. Server determines MIME

`Content-Type` must derive from authoritative artifact manifests or inspection verdicts. Never use uploader-declared MIME as the final decision.

Example policy:

| Resource | Example `Content-Type` | What to verify |
| --- | --- | --- |
| Application JavaScript | `text/javascript` | Never returns error HTML under same success URL |
| CSS | `text/css` | Content and route match exact artifact |
| PNG | `image/png` | Matches inspected object |
| Public JSON | `application/json` | Contains no per-user data or secrets |
| Private download | Per accepted type | Appropriate permissions, state, and `Content-Disposition` |

`X-Content-Type-Options: nosniff` helps prevent MIME sniffing in spec-defined contexts, notably scripts and stylesheets. It must accompany an accurate `Content-Type`. [Source: WHATWG Fetch — X-Content-Type-Options](https://fetch.spec.whatwg.org/#x-content-type-options-header).

This header does not make an HTML file declared as `text/html` passive content. Never treat `nosniff` as a substitute for classification or active-content isolation.

### 5.2. Untrusted content does not belong on the app execution origin

HTML, SVG, or potentially active content needs usage-context policies. In the example, user content must never run as trusted scripts or documents on the application origin.

Where previews are needed, use preview pipelines or isolated origins with appropriate permissions and headers. `Content-Disposition: attachment` helps control downloads without replacing authorization or content checks.

Separating subdomains does not guarantee separating cookies. If session cookies span the whole parent domain too broadly, they can travel to a subdomain that must not receive them. Policy must check cookie scope and real request flows.

### 5.3. Error response headers must also be right

Do not check only 200 responses. Redirects, 304s, permission denials, origin errors, and CDN errors must behave consistently with the resource class.

Error responses must never carry stack traces, internal paths, secrets, or private data and then get cached under public asset policies.

Where pre-compressed copies exist, servers must return matching `Content-Encoding` and `Content-Type` for the representation. Auxiliary `.br` or `.gz` files do not become public outside manifests merely by sitting in the same folder.

## 6. Caching is part of the data boundary

### 6.1. Distinguishing directives

| Directive | Meaning to get right |
| --- | --- |
| `public` | Permits shared caches under remaining conditions |
| `private` | Prohibits shared caches from storing responses per directive scope |
| `no-store` | Directs caches not to store responses in HTTP caches |
| `no-cache` | May store, yet must revalidate before reuse per rules |
| `max-age` | Freshness lifetime of the response |

Never read `no-cache` as "do not store." Cache rules and responses to requests carrying `Authorization` are defined in RFC 9111; never assume authentication makes all layers self-configure safely. [Source: RFC 9111, Sections 3.5 and 5.2](https://www.rfc-editor.org/rfc/rfc9111.html#section-5.2).

In the example, private files use `Cache-Control: private, no-store` and route cache bypass. Disabling HTTP caching still neither erases user-downloaded copies nor app-persisted storage.

### 6.2. Cache keys must match content variance

If responses vary by tenant, permissions, language, encoding, or request origin, every meaningful dimension must be keyed properly or shared caching disabled for that path.

Never build cache keys solely from file extensions. Never rely on arbitrary query strings as "proof of distinct user" when CDNs can strip query parameters from keys.

`Vary` helps describe response dimensions without replacing authorization checks. Never treat `Vary: Cookie` or keying by user ID as sufficient if CDNs can still fetch content before authentication.

### 6.3. Example responses by class

Public asset with immutable content-addressed URL:

```http
Content-Type: text/javascript
Cache-Control: public, max-age=31536000
X-Content-Type-Options: nosniff
```

Public entry HTML shared across everyone requiring revalidation:

```http
Content-Type: text/html; charset=utf-8
Cache-Control: no-cache
X-Content-Type-Options: nosniff
```

Private file inside a case:

```http
Content-Type: application/pdf
Cache-Control: private, no-store
Content-Disposition: attachment
X-Content-Type-Options: nosniff
```

Examples show only partial headers. Entry HTML carrying personal data must not receive public policies simply for sharing the name `index.html`.

### 6.4. HEAD, Range, and conditional requests

Authorization and file-state checks must run before returning private details, even for header-only requests, byte ranges, or `ETag` revalidations.

Never return 304 to a revoked user simply because `ETag` matches. Never let `HEAD` or `Range` expose metadata or data that full `GET` would deny.

If ranges are supported, budget range counts, bytes, and connections. Many small requests must not enable unbounded consumption against large resources.

### 6.5. Service workers and application caches

HTTP caches are not the only browser storage. Where service workers or app code manage caches, policies must define which resource classes may be stored.

In the example, app caches store only manifest-listed public assets; never case files, personal-data responses, or capability URLs.

Service workers require owners, versions, scopes, and update mechanisms. Logout or revocation tests must inspect this cache layer rather than just origin headers.

## 7. CORS, CSP, and asset integrity

### 7.1. CORS is not authorization

CORS governs certain cross-origin response-reading abilities in browsers. It does not replace server authorization and never stops non-browser clients from downloading public resources.

For JS modules, fonts, or cross-origin assets, define policies matching how they load. For genuinely public assets, multi-origin reads may be intentional; never treat every wildcard as a flaw.

For private or credentialed responses, specify allowed origins, credential handling, and origin-keyed caching. Never echo arbitrary client-sent `Origin` headers and treat that as an allowlist.

If responses vary by `Origin`, configure `Vary` and cache keys accordingly or disable shared caching.

### 7.2. CSP restricts where and how code loads

The application document's Content Security Policy must list allowed script, style, font, image, and related sources. Policy must match the execution model, using nonces or hashes where needed.

Permitting an origin in `script-src` is a trust decision for code loaded from there. Never include an origin hosting untrusted uploads on that list merely because it belongs to the organization.

`Report-Only` mode observes violations without blocking. Acceptance must verify the enforced policy and actual browser behavior. [Source: OWASP Content Security Policy Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Content_Security_Policy_Cheat_Sheet.html).

CSP is a defense-in-depth layer; it cannot fix an asset maliciously altered inside a trusted source if the model permits that code to run.

### 7.3. Subresource Integrity

**Subresource Integrity (SRI)** lets browsers verify fetched assets against expected digests in supported contexts. It helps with scripts or stylesheets pinned at exact versions. [Source: W3C Subresource Integrity](https://www.w3.org/TR/2016/REC-SRI-20160623/).

Digests must come from approved artifacts and be embedded into documents via trusted release flows. For cross-origin assets, CORS configs and loading attributes must satisfy browser SRI rules.

Never pull digests from a source that can alter both code and expected hash dynamically at runtime and treat that as independent pinning. If both app document and digest are compromised together, SRI cannot protect against that change.

Hash-containing URLs also do not make browsers verify bytes. Immutability must still be enforced in pipelines and storage; SRI adds an independent verification check when applied.

## 8. Release, rollback, and revocation

### 8.1. Never overwrite content at immutable URLs

If `/assets/app.a1b2c3.js` represents specific content, never replace bytes at that same URL expecting all caches to refresh in lockstep.

Pipelines must emit new URLs when content changes and protect write rights on published assets. Manifests or entry documents point to compatible version sets.

Release ordering must avoid new HTML pointing to nonexistent assets. A flow may upload new assets first, verify them, and then atomically switch entry documents.

### 8.2. Preserve rollback capability

Rolling back entry documents requires retaining assets of corresponding versions across the support window. Deleting all old assets immediately post-deploy can break open tabs or mid-transition clients.

Never confuse version rollback with continuing to run a version known to be dangerous. Plans must identify known-good releases and how problematic artifacts are blocked at controllable infrastructure.

### 8.3. Long-lived caches limit revocation

Public assets cached for one year may remain on clients even after origin deletion. CDN purges affect CDN-managed layers only; they do not guarantee removing browser-cached or downloaded copies.

Therefore, never apply the same long-lived cache model to private documents needing fast permission revocation.

An illustrative rollback target: within five minutes of decision, new entry-document requests reaching infrastructure receive the approved version. This does not promise swapping code inside already-open tabs or clearing offline caches.

If products demand tighter client lifetimes, design client lifecycles, API compatibility, and caching policies accordingly, and test within exact scope.

### 8.4. Revoking private files

In the example, private downloads always traverse an authorization gate; shared caches are bypassed and no long-lived direct URLs are issued.

The target is rejecting all new read requests per policy within 60 seconds of revocation taking effect. Where permission caches exist, factor propagation lag and TTL into that budget.

Data already delivered to clients before revocation cannot be clawed back via a header or server state flip. Active transfers need dedicated rules if business requirements mandate mid-stream termination.

## 9. Sample verifiable requirements

### SR-001 — Resource catalog and publication rights

Every file-serving route must define data class, owner, release source, read rights, write rights, MIME, cache profile, and lifecycle rules.

Only artifacts in an approved manifest enter the public asset root. By default, never publish secrets, logs, backups, internal configs, or unapproved source maps.

Never determine whether business data is public solely from URL extensions or folder placement.

### SR-002 — Isolating write and serving locations

Only authorized release pipelines may write to the public asset root. Upload accounts, business workers, and users hold zero permissions to modify app artifacts.

Quarantine upload zones, private stores, and public zones maintain clear permission boundaries. Server-side code must never execute from static roots; directory listing is disabled.

Static delivery permits `GET` and `HEAD` only in the example. `OPTIONS` if needed follows separate protocol policy; write operations must never traverse public asset paths.

### SR-003 — Paths, routes, and origins

All paths resolve within permitted roots, buckets, or prefixes. Normalization is consistent and rejects ambiguous inputs; no escapes via traversal, aliases, or out-of-policy symlinks.

Never apply SPA fallbacks to APIs, private files, internal artifacts, or missing assets. Origins and alternate hostnames enforce controls equivalent to published paths.

Where internal reverse proxies serve files post-authorization, clients must not invoke internal paths directly to skip authorization.

### SR-004 — Private read authorization

Every `GET`, `HEAD`, `Range`, or conditional request for private resources must verify identity, tenant, current permissions, and version state prior to returning protected content or metadata.

Ineligible or revoked files must not be served by altering URL extensions, hitting origins directly, or presenting stale `ETag`s.

Unauthorized callers receive responses per published error policy without internal object keys, capability URLs, or other tenants' metadata.

### SR-005 — MIME and active content

`Content-Type` derives from authoritative metadata or manifests. In-scope resource responses send `X-Content-Type-Options: nosniff` per header profile.

User content must never be served as trusted code or documents on the application origin. Previews if supported require dedicated boundaries and policies.

Download filenames and headers must be built safely without inserting control characters or unvalidated values into response headers.

### SR-006 — Caching per data class

Public immutable-URL assets may use `max-age=31536000` seconds in the example. Public entry HTML must revalidate via `no-cache`; entries with personal data apply private policies.

Private files use `private, no-store`, CDN cache bypass, and must not be stored in service-worker app caches in the example model.

Never publicly cache private responses simply because a request has a static suffix. Headers and CDN configs must align across successes, errors, redirects, and revalidations.

### SR-007 — Loading sources and integrity

External scripts, stylesheets, and fonts require owners and approved versions. Never load code from arbitrary URLs derived from user input.

Application documents enforce appropriate CSP. External scripts or stylesheets requiring pinning must carry SRI alongside tested cross-origin configs.

Digests, manifests, and artifacts are generated via appropriately privileged release paths. Overwriting bytes at immutable URLs must be rejected or caught pre-publication.

### SR-008 — Release and recovery

Prior to switching entry documents, pipelines verify every referenced asset exists with exact manifest digest and headers.

Maintain known-good releases and rollback workflows. Within five minutes of a rollback decision, new entry-document requests hitting infrastructure receive the approved version within defined measurement scope.

Rollback profiles must state limits for cached clients or running tabs. Never claim CDN purges clear all client copies.

### SR-009 — Revocation and permission caches

For private files via the resource gate, new read requests must be blocked within 60 seconds of revocation taking effect. Permission caches and all enforcement points must fit inside this budget.

If adding signed URLs, private CDNs, or offline modes, re-evaluate token lifetimes, cache keys, authorization points, and revocability before retaining the same commitment.

Never let permission-source failures fail open or serve unapproved stale entries.

### SR-010 — Observability and change governance

Log release ID, artifact digest, cache profile version, publishing actor/service, timestamp, and change result. Private accesses are audited per data and business needs.

Never log session tokens, capability URLs, or sensitive queries into public/CDN logs outside policy. Metrics avoid arbitrary paths or file IDs as unbounded labels.

Changing routes, hostnames, CDN rules, bucket policies, MIME mappings, or service workers must be treated as security-boundary changes with matching verification.

## 10. Reference architecture

```mermaid
flowchart TD
    CI[Authorized release pipeline] --> M[Approved artifacts and manifest]
    M --> A[Public asset zone, read-only]
    A --> CDN[CDN with public cache profile]
    CDN --> B[Application browser]

    U[User upload] --> Q[Private quarantine zone]
    Q --> V[Mandatory checks and versioning]
    V --> P[Private business file store]
    B --> G[Resource gate: identity, tenant, permissions, state]
    G --> P

    M -.-> L[Release audit and monitoring]
    CDN -.-> L
    G -.-> L
```

Public and private paths may share a provider without implicitly sharing permissions, routes, or cache rules.

The resource gate must decide before data stores or reverse proxies serve content. Public assets skip user-session checks for reads, yet asset creation and modification remain controlled.

Origin, cache, and browser endpoints are all part of acceptance; checking config on one server alone is insufficient.

## 11. Test matrix and evidence

| ID | Requirements | Scenario | Outcome to prove |
| --- | --- | --- | --- |
| T-01 | SR-001 | Compare manifest against files fetchable from public root | Zero uncatalogued artifacts |
| T-02 | SR-002 | Upload account or worker tries modifying assets | Rejected; pipeline privileges unshared |
| T-03 | SR-003 | Traversal paths, invalid encodings, aliases, and symlinks in test env | Never escapes root or hits wrong routes |
| T-04 | SR-003 | Missing assets, API routes, and internal artifact paths | Fallbacks never alter data class |
| T-05 | SR-003 | Probe origin, bucket endpoints, and secondary hostnames | Zero policy-bypass paths |
| T-06 | SR-004 | Same `file_id` requested by authorized user, another user, another tenant, and anonymous | Permissions enforced across all paths and states |
| T-07 | SR-004 | `HEAD`, `Range`, `ETag` post-revocation or with wrong permissions | Zero leaks of protected content or metadata |
| T-08 | SR-005 | Wrong MIME, HTML error response under script URL, uploaded active content | No out-of-policy execution; accurate real headers |
| T-09 | SR-006 | Warm cache as user A then fetch as user B and anonymous | Private responses never reused |
| T-10 | SR-006 | Private URL with `.css` or `.png` suffix; varying queries and encodings | Never classified public by URL appearance |
| T-11 | SR-006 | Browser cache, CDN cache, and service worker post-logout | No app cache serving private files out of privilege |
| T-12 | SR-007 | External asset bytes swapped; unapproved origin; CSP report-only | Detected or blocked at right layer; never confuse report with enforce |
| T-13 | SR-008 | Deploy missing asset or roll back version | Never references missing sets; hits entry-update target |
| T-14 | SR-009 | Revoke while permission cache remains warm | New requests blocked within published 60s bound |
| T-15 | SR-010 | CDN generates errors, logs queries, or odd-path volume spikes | Never caches wrong data, leaks credentials, or breaks log budgets |

Cache testing must inspect both responses and whether the origin or authorization gate was actually invoked. A response showing right headers while the CDN serves a forbidden cached copy fails acceptance.

Acceptance records require release IDs, route configs, storage permissions, cache profiles, per-layer headers, and outcomes across identities and cache states. For browser tests, record environments and supported versions rather than extrapolating one fresh load across all cache paths.

Use synthetic or authorized data in controlled environments to test cross-user leaks. Never place real secrets into the public root just to test blocking.

## 12. Common mistakes and maintaining policy

| Insufficient practice | Consequence | What to add |
| --- | --- | --- |
| "Static files are public" | Leaks private documents | Classify by data and permissions |
| Dumping whole workspace into web root | Exposes unintended artifacts | Curated artifacts and manifests |
| Blocking only at UI or CDN | Origin may stay open | Control every entry path |
| Picking caching by URL extension | Dynamic private responses reused | Route metadata and authoritative data class |
| Using `no-cache` to mean do not store | Caches can still retain data | Understand directives and test across tiers |
| `Vary` or CORS replacing authorization | Other clients can still access | Server-side authorization gate |
| `nosniff` replacing active-content checks | Content still runs under declared MIME | File types, origins, and usage contexts |
| Hash URLs yet allowing overwrites | Caches hold differing bytes under same URL | Immutable artifacts and release rights |
| Reporting `Report-Only` CSP as blocking | Violations are only logged | Enforce and test in browsers |
| Treating CDN purge as revoking all copies | Clients keep caches or downloaded data | Commit within actually controllable scope |

At analysis, build a resource inventory and data boundaries: what is public, permission-dependent, untrusted, and unreleased.

At design, pin storage, origins, routes, write rights, MIME, caching, and lifecycles. Identify trusted script or style sources with integrity and isolation rules.

At implementation, manage artifacts, manifests, and infrastructure configs with versions. Separate release privileges from runtime privileges; ensure CDN rule edits never silently expose private data.

At testing, reconcile policy on real requests through origin, CDN, and browsers using varied identities, cache states, methods, and resource versions.

At operations, watch unmanifested artifacts, storage permission shifts, cache profiles, loading sources, and release errors. On incidents, roll back or revoke strictly within committed scope and preserve evidence.

A verifiable static resource policy must connect **risk → resource classification → read and write rights → serving path → MIME and caching → version integrity → release, revocation, and test evidence**. Through this chain, static file delivery becomes an explicit part of security design.
