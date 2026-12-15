# Public exposure review

## 1. Opening scenario: does choosing "Public" mean it is safe to publish?

An online learning platform prepares to open course registration. The content team needs to publish **course titles, descriptions, start schedules, and listed fees** for learners to browse. A staff member exports `courses_2026.xlsx` from the admin system and uploads it to a shared folder with a public URL.

The spreadsheet contains hidden sheets: enrolled learner lists, contact emails, support notes, and partner-specific discount plans. The website preview displays only four public columns, yet anyone knowing the URL can download the full file. Search engines and preview services then create additional copies or snippets.

The problem is not publishing course schedules—that is a legitimate purpose. The problem is that **the organization exposed an asset broader than needed** and failed to check actual access paths.

**Public exposure review** is the process of evaluating before, during, and after an asset or information becomes broadly accessible, to answer:

1. **Is there a specific purpose for public release?**
2. **Which exact data items and versions are permitted to be public?**
3. **Who can actually access it?** Unauthenticated visitors, anyone with a URL, authenticated users, search engines, crawlers, or third parties?
4. **Does the asset contain direct, hidden, derived, or inferable sensitive information?**
5. **Can a reduced copy be published instead of the original source?**
6. **Are approvals, technical enforcement points, expirations, tests, and revocation capabilities in place?**

Within the `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION` module, **Public exposure review** belongs to the **Sharing Minimization** chapter. It ties together **inventory, sensitivity labeling, sharing purpose and scope, collection limits, masking/redaction, retention, deletion, and protecting logs, copies, and test data** across the lifecycle.

### Learning objectives

After this lesson, learners can:

1. Distinguish **publicly accessible**, **publicly intended**, **anonymous access**, **link-based access**, **authenticated internet access**, **indexed/discoverable**, and **approved public data**.
2. Inventory **public exposure surfaces** across websites, APIs, object storage, CDNs, buckets, repos, dashboards, file exports, search, and copies.
3. Design a review workflow driven by **purpose, owner, classification labels, categories, versions, recipients, duration, and data minimization**.
4. Build **public derivatives** with projections, aggregation/redaction, and verified metadata without exposing source data.
5. Verify actual behavior of share links, signed URLs, APIs, search indexes, previews, caches, and anonymous permissions.
6. Establish review evidence, owner approvals, post-release verification, drift monitoring, and revocation handling.
7. Respond to accidental public exposure without equating "reachable" with "confirmed downloaded."
8. Build test suites and checklists ensuring sharing serves business needs while strictly bounding public exposure.

## 2. Public exposure and public sharing: defining terms accurately

### 2.1. "Public" encompasses distinct states

| State | Meaning | Considered approved public data? |
|---|---|---|
| **Publicly intended** | Organization intentionally releases with owner and approved terms | Only for exact approved content, version, and scope |
| **Anonymous access** | Accessible without identity/login | No; merely a technical access state |
| **Anyone with link** | Anyone holding the URL/token can access per link rules | Not automatically; URLs can be forwarded |
| **Authenticated over internet** | Internet-reachable endpoint requiring an account | Does not mean data is public |
| **Internet reachable, access denied** | Address/port reachable yet permissions deny | Network exposure surface exists; does not prove content is public |
| **Indexed/discoverable** | Search engines or directories discovered page/file | Does not prove publication was authorized |
| **Accidentally exposed** | Permissions or config leak data beyond intended audience | Must be assessed and handled as a risk event |
| **Approved public artifact** | Output checked, verified, and released via approved channel | Publicly releasable within approved scope/version/duration |

Do not infer "it appears in Google/Bing" means it was approved. Nor infer "the API requires login" means every logged-in user may view every record.

### 2.2. Public release, partner sharing, and in-app viewing differ

An external auditor may need learning evidence without needing public access. Dedicated access can be granted by recipient, purpose, timeframe, and processing terms. **Restricted sharing must never be replaced by public links merely for convenience.**

Conversely, a textbook approved for public release should be published cleanly. Reviews do not "ban all sharing"; they ensure **exact approved content goes out without carrying excess data or sensitive copies**.

### 2.3. Four dimensions of exposure

A review should evaluate at least:

- **Audience:** who can actually view/download, and are identities enforced?
- **Content:** which fields, rows, documents, metadata, and derivatives are accessible?
- **Action:** read-only, download, search, reshare, edit, or bulk API calls?
- **Time and persistence:** how long do permissions/URLs remain valid, and how do copies/caches/indexes persist?

Also assess **scale** (record counts, call rates), **discoverability** (indexing/search), and **context** (purpose, contracts, regions, versions) when relevant.

### 2.4. "Hard-to-guess URL" is not authorization

A long unguessable URL acts as a **bearer capability**: anyone holding it can access it while valid. It can still be forwarded or saved in logs, browser history, chat, or observability tools. Never treat a URL omitted from navigation menus as proof of identity-based protection.

Similarly, `robots.txt` or `noindex` may influence certain crawlers, yet **are not access controls** and do not replace authentication, authorization, or storage configuration.

## 3. Publish as little as possible while achieving the goal

### 3.1. From business need to data contract

A request to "Make course data public" is too broad. Write instead:

> "Publish on the admissions page the course title, approved description, start schedule, listed fee, and registration link for currently open courses; omit learner data, partner-specific pricing, internal notes, or drafts."

This yields concrete decisions:

| Decision | Example |
|---|---|
| **Purpose** | Learners browse and register for courses |
| **Public audience** | Website visitors, no login required |
| **Data unit** | One open-registration course |
| **Needed columns** | `course_slug`, `public_title`, `public_description`, `schedule`, `listed_fee` |
| **Not needed** | Learner emails, partner contracts, support notes, internal budgets |
| **Content permissions** | Viewable; only authorized team may edit |
| **Approval source** | Content version approved by owner for publication |
| **End trigger** | Enrollment closes or newer version supersedes |
| **Post-release controls** | URLs, CDN, indexing, versioning, monitoring, update workflow |

Once purpose is clear, "should we expose the source table publicly?" can usually be answered by **creating a dedicated public copy**.

### 3.2. Order of sharing options

For each need, consider:

1. **Do not share** if no permitted purpose exists.
2. **Return aggregated results** or statuses instead of personal records if sufficient.
3. **Create a reduced copy** (projection, redaction) if only part needs publishing.
4. **Share by verified identity** with specific partners/staff rather than publicly.
5. **Publish an approved public copy** when broad audiences are genuinely needed.

This order structures least-exposure thinking; **it does not force every artifact through steps 1–4**. Materials created specifically for public distribution can go straight to option 5 after proper review.

### 3.3. Public derivative: a dedicated copy for publication

```mermaid
flowchart LR
    SOURCE[("Source system: internal content, records, and metadata")]
    SCOPE["Approved public purpose + row scope"]
    SELECT["Column/document selection"]
    TRANS["Redact / aggregate / sanitize metadata"]
    VALIDATE["Review content, version, inferable data"]
    PUBLIC[("Public artifact / public API")]
    INTERNAL[("Source remains protected")]
    SOURCE --> SCOPE --> SELECT --> TRANS --> VALIDATE --> PUBLIC
    SOURCE --> INTERNAL
```

A public derivative is **a new asset**: it has a version, owner, purpose, classification, release timestamp, channel, retention, and lineage. Approving a derivative never turns the source label into `PUBLIC`.

### 3.4. "Masked" does not automatically mean "publishable"

| Action | Risk potentially reduced | What must still be verified? |
|---|---|---|
| Drop email column | Stops raw email release | Do remaining IDs or columns still link individuals? |
| Replace learner ID with hash | Hides direct identifier | Can hashes be brute-forced/joined; still pseudonymous? |
| Round average scores | Reduces published precision | Do tiny groups or overlapping queries still disclose? |
| Aggregate completions per course | Avoids row-level export | Single-student course; cross-period differencing? |
| Redact ID numbers in PDFs | Limits visible content | Are text layers, attachments, metadata truly removed? |
| Delete private XLSX sheets pre-post | Shrinks file contents | Hidden names, comments, formulas, pivot caches, external links? |
| Strip EXIF from images | Removes metadata | Does image foreground/background show sensitive info? |

**No single technique turns any data into public data.** Inspect final files and linkage risk against external information.

## 4. Public exposure surface inventory: where can data leak?

### 4.1. Common exposure paths

| Surface | Examples | What reviews must inspect |
|---|---|---|
| **Website/CMS** | Course pages, attachments, draft previews | Versions, widgets, metadata, preview rights, publish state |
| **REST/GraphQL APIs** | Public endpoints, GraphQL resolvers | Record/field authz, rate/volume, nested fields, enumeration |
| **Object storage** | Buckets/containers, object URLs, ACLs | Public reads, bucket/object policies, inherited rights, versions |
| **CDN/edge cache** | Cached files or API responses | Cache keys, TTL, invalidation, origin routing, private caching |
| **Share links/signed URLs** | Download links for lectures or reports | Who holds links, expiry, actions, revocation, issuance history |
| **BI/dashboards** | Reports shared via URL or iframe | Underlying data exports, drill-downs, filters/facets, small groups |
| **Search indexes** | Indexed pages/files, snippets, autocomplete | Accidental private indexing, `noindex`, search permissions |
| **Public repositories** | Docs, examples, CI artifacts, source maps | PII/secrets in files, commit history, issues, release artifacts |
| **Static file hosting** | `/uploads`, `/exports`, backup archives | Directory listings, stale/temp files, route bypasses |
| **Previews/thumbnails** | PDF thumbnails, transcripts, thumbnails | Extracted content lacking source permissions |
| **Documentation/wikis** | Public guides, API samples, screenshots | Real data in screenshots, endpoints, sample payloads |
| **Logs/observability** | Accidentally public logs or dashboards | Tokens, signed URLs, PII-bearing queries, export rights |
| **Development/test** | Staging sites, demo data, test buckets | Production copies? Auth disabled? Config drift? |
| **Third-party distribution** | Embeds, partners, social media, archives | Copies, caches, ongoing usage rights, takedown capability |

Some paths are public **at the network layer** yet non-public **at the data layer**; others are internal URLs easily leaked via collaboration tools. Inventories must capture both **effective permissions** and **data paths**, not simply "external/internal" labels.

### 4.2. Multi-copy data flows

```mermaid
flowchart TD
    SRC[("Source DB / files: rich data")]
    JOB["Public derivative job"]
    ART[("Reviewed file/JSON output")]
    WEB["Website / API"]
    OBJ[("Object storage")]
    CDN["CDN / edge"]
    SEARCH["Search engine / snippets"]
    THIRD["Third parties / downloaders"]
    BACK[("Backup / versions / archive")]
    SRC --> JOB --> ART
    ART --> WEB
    ART --> OBJ --> CDN
    WEB --> SEARCH
    WEB --> THIRD
    CDN --> THIRD
    ART --> BACK
    OBJ --> BACK
```

Once published, data can become multiple **unsynchronized copies**. Deleting the website source **does not prove** caches, search results, archives, downloads, or reshares were removed.

### 4.3. Minimal exposure inventory

```yaml
public_exposure_inventory:
  asset_id: public-course-catalog
  owner: learning-content-owner
  source_ref: course-management-system
  public_artifact_ref: public-course-catalog-v5
  authorized_purpose: learner_course_discovery
  classification: PUBLIC
  classification_state: REVIEWED
  source_label: CONFIDENTIAL
  approved_version: v5
  exposure_type: anonymous_read
  entrypoints:
    - public_course_api
    - course_catalog_web
    - content_delivery_cdn
  public_fields:
    - course_slug
    - public_title
    - public_description
    - schedule
    - listed_fee
  prohibited_fields:
    - learner_email
    - partner_private_terms
    - internal_notes
    - verification_documents
  share_action: read_only
  retention_policy_ref: public-catalog-publication-lifecycle
  next_review_trigger: source_or_permission_change
```

This metadata is **illustrative**, not live IAM config or active policy. Source labels need not always be `CONFIDENTIAL`; the example highlights separating public artifacts from richer source systems needing protection.

## 5. Labeling: PUBLIC is a verified conclusion, not an assumption

### 5.1. Illustrative taxonomy

| Classification tier | Characteristics | Conditions for public consideration |
|---|---|---|
| `PUBLIC` | Content approved for broad release | Exact approved version and actions only |
| `INTERNAL` | Content for internal operations | Do not make public without release/change workflow |
| `CONFIDENTIAL` | Personal or restricted business data | Never publish as-is; assess separate public derivative |
| `RESTRICTED` | High-risk content, secrets, sensitive documents | Exclude from standard public paths; specialized workflow if legally mandated |
| `UNKNOWN/UNVERIFIED` | Insufficiently known content, source, or scan state | Default to no release until verified |

Labels, examples, and measures depend on organizational taxonomy. Certain personal data may be published under specific conditions/bases; **never replace legal or business conclusions with this simple table**.

### 5.2. Distinguish source labels from release-artifact labels

An `INTERNAL/DRAFT` syllabus can produce an approved `PUBLIC` PDF. A `PUBLIC` label on an earlier release **does not make subsequent edits automatically public**; new comments, embedded images, or metadata can alter risk.

Recommended process:

1. Tag the source version.
2. Generate the derived file with permitted portions.
3. Scan and review **the final file**.
4. Owner confirms purpose, version, and channel.
5. Apply release label/state to **that exact artifact**.
6. Block swapping underlying content under an outdated approval.

### 5.3. "No PII detected" is not a safety certificate

Tools can:

- Fail to read password-protected archives.
- Miss text inside images/OCR.
- Ignore speaker notes, layers, or embedded objects.
- Miss personal content inside free-form prose.
- Know nothing of contractual obligations or trade secrets.

When scans are incomplete or conflicting, mark `NEEDS_REVIEW`, restrict access, and require accountable verification. **Never rely on high detector confidence scores to open public access automatically.**

### 5.4. Separate publishing rights from viewing rights

Staff authorized to view `INTERNAL` or `CONFIDENTIAL` data internally **do not automatically hold public release rights**. Separate:

- `READ`: view content per duty.
- `DOWNLOAD`: create local copies.
- `EXPORT`: extract/process datasets.
- `SHARE_EXTERNAL`: send to recipients outside trust boundaries.
- `PUBLISH_PUBLIC`: make content broadly available.
- `EDIT_PUBLIC_ARTIFACT`: modify public content.
- `REVOKE_PUBLICATION`: withdraw publication within control scope.

Users holding `PUBLISH_PUBLIC` need not be allowed to export the entire source database. Permission models can separate creating derivatives from approving them.

## 6. Exposure review decision matrix

### 6.1. Decision dimensions

| Dimension | Sample review questions |
|---|---|
| **Purpose** | Why does the public audience need this information? |
| **Source/content** | Which file/table/document, and which exact fields are emitted? |
| **Data category** | PII, academic records, secrets, contracts, IDs, third-party data? |
| **Actual audience** | Unauthenticated, anyone-with-link, internal staff, specific partner? |
| **Action** | View, download, search, edit, print, bulk API? |
| **Version** | Was this exact object/file/commit/version/hash approved? |
| **Discovery** | Can it be indexed, previewed, excerpted, or reshared? |
| **Volume** | How many rows, fields, objects; risk of enumeration/bulk download? |
| **Time** | Open how long, expiration trigger, review cadence? |
| **Destination** | Website, CDN, public bucket, partner, repo, other platform? |
| **Obligations** | Contractual duties, children's data, retention, sharing terms? |
| **Evidence** | Anonymous access test results, scans, owner sign-off present? |

### 6.2. Illustrative action matrix

| Scenario | Initial decision | Handling conditions |
|---|---|---|
| Approved syllabus version, public content only | `ALLOW_PUBLIC_AFTER_VERIFY` | Check metadata, origin/CDN permissions, links |
| Individual grade sheet with names/emails | `DENY_PUBLIC_RAW` | Share individually per recipient, or use aggregates |
| Course schedule page carrying internal fields | `TRANSFORM_AND_REVIEW` | Build dedicated public DTO/schema |
| Partially unscannable ZIP/PDF | `NEEDS_REVIEW` | Never publish automatically without evidence |
| Report page showing single-learner class | `DISCLOSURE_REVIEW` | Assess inference, granularity, and release thresholds |
| Signed link to confidential file for a specific partner | `RESTRICTED_SHARE_REVIEW` | Do not equate with anonymous public; check expiry, channel, recipient |
| Staging folder containing production data | `DENY_OR_CONTAIN` | Restrict permissions, handle copies and environment |
| Backups or tokens in a public repository | `INCIDENT_CONTAINMENT` | Do not merely relabel; investigate/cut access paths |
| Public pricing page containing client-specific terms | `TRANSFORM_AND_REVIEW` | Publish only permitted prices/terms |

This provides **decision guidance**, not automatic classification of all cases. When mandatory obligations conflict with technical policies, authorized roles must resolve them; never let file creators bypass rules.

### 6.3. Do not treat "approved" as a universal wildcard

An approval must bind to **content, version, purpose, audience, action, and duration**. Approving a report for an auditor for 7 days does not legitimize making the entire folder public. Someone authorized for editorial approval may lack authority to approve publishing personal records.

### 6.4. Evaluate confidentiality and integrity consequences

Reviews ask more than "is any secret exposed?" If outsiders can **alter syllabi, price tables, or safety instructions** on official channels, even for public content, severe integrity harm can occur. Distinguish **public read** from **public write**; uncontrolled public write rights are rarely justified on publishing channels.

## 7. Pre-publication review workflow

### 7.1. Lifecycle workflow

```mermaid
flowchart TD
    A["Publication proposal or new public path discovered"]
    B["Identify owner, purpose, audience, actions"]
    C{"Source, content, label, and version sufficiently known?"}
    D["Keep restricted / gather evidence / owner review"]
    E["Design minimal public artifact"]
    F["Check fields, hidden content, metadata, inference"]
    G{"Meets policy and applicable obligations?"}
    H["DENY or require revisions"]
    I["Owner/approver confirms exact artifact/version"]
    J["Publish via controlled channel"]
    K["Test actual access, scope, cache"]
    L["Monitor changes/TTL/end-of-life"]
    M["Revoke/update/re-review as needed"]
    A --> B --> C
    C -->|"No"| D --> C
    C -->|"Yes"| E --> F --> G
    G -->|"No"| H --> E
    G -->|"Yes"| I --> J --> K --> L --> M
```

This process supports both **intended releases** and **auditing already-exposed assets**. When accidental public exposure of sensitive data is discovered, execute **emergency containment** per incident procedures without waiting for full publishing paperwork.

### 7.2. P0 — Identify asset, version, and owner

Before publishing, confirm:

- `asset_id`, source, classification, and owner.
- Actual content and format; attachments/subfiles.
- `source_version` and `artifact_version` or hash if suitable.
- Approval status, target audience, purpose.
- Existing public paths/copies.

A user sending "the Drive file named `final-new-2.xlsx`" is insufficient basis to approve content. Verifiable objects/versions are required.

### 7.3. P1 — Necessity check and alternatives

Ask:

1. Is public exposure to everyone genuinely necessary?
2. Can an aggregated page/file replace raw data?
3. Can only permitted columns/pages/sections be published?
4. If only one partner needs it, why not grant scoped access?
5. Can release windows be bounded or auto-expire when tasks end?
6. Does the channel protect metadata, previews, attachments, and copies?

Never publish personal records merely to cut down partner support requests.

### 7.4. P2 — Build and inspect the public artifact

For tabular data:

- Row filtering to permitted publishable set.
- Field allowlist instead of `SELECT *`.
- Aggregate or suppress groups posing inference risks.
- Normalize public values; never rely on hidden fields.
- Output schema validation.

For documents:

- Verify version, comments/track changes.
- Check speaker notes, hidden sheets, form data, attachments, thumbnails, text layers.
- Real redaction, not visual boxes over text.
- Strip unnecessary metadata, including author names or locations if risky.
- Review previews and final downloadable files.

### 7.5. P3 — Approvals and enforcement points

A valid review records:

- Requester and business owner.
- Content/version evidence.
- List of published data and excluded items.
- Audience and permitted actions.
- Authorized approver matching label/risk.
- Retention, link, owner, and review milestone terms.
- Technical policy verification and rollback plan.

**Do not simply write `approved=true` in a database and trust every publisher.** If an artifact is swapped or a route/CDN changes, re-verify approvals per trigger rules.

### 7.6. P4 — Post-release testing

Verify:

1. Only exact permitted public paths open unauthenticated.
2. Unapproved source endpoints/files remain denied.
3. Query parameters, object IDs, GraphQL/nested fields cannot widen data.
4. Downloaded files contain no forbidden columns/metadata/attachments.
5. CDN/edge exhibits correct caching without placing personal responses in public caches.
6. Links carry exact audience, expiry, and download action config.
7. Audits/monitoring log needed metadata without logging secrets or tokenized public URLs broadly.

Where permissions propagate asynchronously, verify **effective live state**, not just admin UI settings.

### 7.7. P5 — Event-driven reviews and end of publication

Re-review when:

- Asset content/version changes.
- Labels/categories/purposes or obligations change.
- Origin, bucket, CDN, reverse proxy, or gateway permissions change.
- New endpoints, exports, or vendors appear.
- Files expire, links are forwarded, or owners leave roles.
- Scanners detect PII/secrets or suspected exposure occurs.

Never keep a permanent `PUBLIC` approval for "all future files in a folder" if the folder can receive different data types.

## 8. Role-based responsibilities and approvals

### 8.1. Role matrix

| Role | Primary responsibility | Must NOT do by default |
|---|---|---|
| Content/business owner | Defines purpose and publishable content | Bypass data/vendor protection rules |
| Data steward | Inventory, labels, categories, lineage, minimization | Alter production permissions without controls |
| Privacy/legal (in scope) | Assesses applicable obligations when needed | Approve content not yet reviewed by owner |
| Security/infra | Verifies public access, CDN, buckets, APIs, controls | Decide business content without owner |
| Publisher/developer | Builds public derivatives and deploys exact versions | Relabel source data merely for deployment ease |
| Reviewer/auditor | Checks evidence, limits, review schedules | Access data beyond task scope |
| Incident responder | Containment, evidence, scoping, coordination | Promise absolute recall of external downloads |

Smaller organizations may combine roles while maintaining **separation between approval and execution commensurate with risk**.

### 8.2. Approval matched to action nature

- Posting course schedules via approved templates: automated flows with fixed contracts and controls may apply.
- Releasing a new PDF: owner verifies final version content and metadata.
- Publishing sensitive statistics: may require data disclosure, small-group, and export reviews.
- Publishing raw personal data/records: never via standard self-service; requires assessment under applicable obligations.
- Public bucket policies or new origins: requires engineering and permission governance independent of editorial work.

Do not bury safe, technically constrained public schemas under heavy bureaucracy; nor treat "we have a template" as permission to push unverified fields onto the internet.

### 8.3. Sample public review record

```yaml
public_exposure_review:
  review_id: PUBREV-2026-021
  asset_ref: public-course-catalog-v5
  source_ref: course-management-system
  requester_role: content_publisher
  business_owner_ref: learning-content-owner
  purpose_id: learner_course_discovery
  exposure_type: anonymous_public_read
  allowed_actions: [VIEW, DOWNLOAD_APPROVED_CONTENT]
  output_schema_ref: public-course-catalog-schema-v2
  content_version: v5
  classification: PUBLIC
  classification_review: PASSED
  content_checks:
    - schema_allowlist
    - personal_data_and_secret_scan
    - hidden_content_and_metadata_review
    - derivative_and_small_group_review_if_applicable
  infrastructure_checks:
    - only_approved_entrypoints_public
    - origin_and_cdn_scope_verified
    - anonymous_access_test
    - unauthorized_source_access_denied
  approval_status: APPROVED_FOR_VERSION
  approved_by_ref: responsible_publisher
  policy_ref: public-content-publication-policy
  rollback_route_ref: approved_publication_rollback
  recheck_trigger: version_or_permission_change
```

This schema is illustrative and unsafe if clients can overwrite any field. **Approvals, policies, and object versions must originate from trusted sources.** Keep evidence references inside authorized stores; never paste tokens, PII, or sensitive source documents into review tickets.

## 9. S3, Blob storage, GCS, and public access configurations

### 9.1. Two configuration layers

In object storage, public access can emerge from combinations of:

- Bucket/container and object settings.
- IAM/resource policies or ACLs where products still support them.
- Identity groups permitting anonymous/all users.
- Fronting endpoints, website hosting, or gateways/proxies.
- Signed URLs, share tokens, and lifetimes.
- CDNs pointing to origins with differing permissions.
- Account/organization public-access blocks or policy guardrails.

Exact details depend on service and version. **Never treat one cloud's configuration example as definitive proof for another.**

### 9.2. Common mistakes

| Mistake | Why dangerous? | What to verify |
|---|---|---|
| Public read on whole bucket vs. single object | Any new file can leak under policy | Review resource/prefix scope and account guards |
| Public listing permission | Leaks object names/paths aiding discovery | Restrict listing; disabling listing alone fails if direct URLs stay public |
| Mixing private and public assets in one bucket | Easy permission or inheritance mistakes | Separate public and personal-data zones where sensible |
| Object keys containing email/personal IDs | Metadata and paths already leak info | Use PII-free object keys named after public content |
| New file overwrites approved object | Approved version no longer matches content | Version/hash pinning and publish workflows |
| Long-lived or logged signed URLs | Any URL holder can download within expiry | Limit expiry, scope, channels; never log tokens |
| CDN caches private API responses | Content served to wrong audience | Cache keys, headers, auth-aware rules, live testing |
| Staging bucket holds production copies | Public path exposes real data | Synthetic test data, ACLs, and inventory |

### 9.3. Architectural principle

A safer pattern is **creating a dedicated publishing zone containing only approved artifacts**, fed by pipelines validating schemas and permissions, rather than enabling public access on source buckets. Publishing zones can use CDNs/object stores/gateways depending on architecture; ensure no bypass paths reach original files.

### 9.4. Public ACLs, CORS, encryption, and network restrictions

- **CORS** governs browser JavaScript reading cross-origin responses; it **does not replace authentication/authorization** and does not block direct fetches from other clients.
- **Encryption at rest** does not stop principals with read permissions from reading contents.
- **HTTPS** protects transit, without proving assets may be public.
- **Hiding directory listings** does not block direct access to known object URLs.
- **Network firewalls** restrict certain paths, yet check whether CDNs, gateways, routes, or links remain open.
- **Public access blocks** or org guardrails (where supported) reduce errors, yet verify effectiveness across specific origins and distribution paths.

### 9.5. Safe testing

For organization-authorized assets, test **anonymous**, **out-of-scope accounts**, **exact approved accounts**, and **CDN/gateway paths** using non-real test assets whenever feasible. Never probe, download, or copy data from buckets outside authorized test scope.

## 10. Signed URLs and sharing links: not identical to public permissions

### 10.1. What is a bearer URL?

A signed/presigned URL typically embeds a time-bounded grant or token allowing **whoever holds the URL** to perform a scoped action. Depending on the system, URLs may bind to identity, network, or other conditions; never assume all providers enforce identically.

Key points:

- URLs do not automatically mean **unconditional anonymous access**, yet recipients can **forward URLs** to others during validity if identity binding is absent.
- Unguessable URLs only reduce random discovery; **they are not leak-proof**.
- A one-hour TTL limits download windows without recalling already-downloaded files.
- Logging tokenized URLs into APM, referrers, tickets, or chat creates new leak paths.
- Removing a URL from UI does not necessarily revoke the signed token at the origin.

### 10.2. Link sharing matrix

| Mechanism | Who can use it? | What requires review |
|---|---|---|
| Public object URL | Visitors if origin policy permits | Approved public content, version, expiry if applicable |
| Anyone-with-link | Anyone holding link per share rules | Is such broad audience needed, TTL, forwarding risk |
| Identity-unbound signed URL | Token holder within expiry | Expiry, object/action, distribution channel, revocability |
| Login-required portal | Verified actor permitted by policy | Row/object/recipient scope, auth, download audit |
| Group-ACL internal link | Group members granted access | Overbroad groups, external members, stale links |
| Partner-specific link | Approved recipient | Purpose, identity, contract/terms, expiry, copies |

No single option fits every use case. Truly public documents can use public URLs. Documents with personal scores for partners must traverse **purpose-appropriate controlled delivery paths**, not public links for convenience.

### 10.3. Risk of URLs embedding sensitive information

Never construct paths like:

```text
/public/reports/learner-a@example.test/score-86.csv
```

Even if the server later denies content, filenames and paths appear in logs, browsers, proxies, or trackers. Use appropriate opaque identifiers and protect metadata. **Opaque IDs are not authorization**; servers must still verify permissions.

### 10.4. Valid link issuance workflow

1. Check `SHARE/EXPORT/DOWNLOAD` action permission.
2. Verify exact artifact/version and recipient/purpose.
3. Choose the minimal link type fulfilling the task.
4. Apply proportionate expiration and action scope.
5. Keep tokens out of unnecessary channels/displays.
6. Write metadata audits (no raw tokens) for issuer, asset, timestamp, and outcome.
7. Verify link expiry/revocation against provider semantics.
8. Manage downloaded or recipient-retained copies under applicable conditions.

## 11. CDNs, caches, previews, and search engines

### 11.1. CDNs can keep serving content after origin changes

Once a public file is cached, changing a database label or locking a source object **does not instantly purge content from every edge**. Ensure:

- Define cache keys and TTLs.
- Check whether shared caches can store responses.
- Configure product-specific invalidation/purging.
- Verify content post-change from authorized test paths.
- Account practically for browser, proxy, and downloaded copies outside direct control.

For private APIs, caches must never serve User A's response to User B. Check query params, cookies, `Authorization`, and tenant variation in cache keys/behavior.

### 11.2. Previews are copies too

Many services generate previews from PDFs/videos/images or Office files, including thumbnails, text indexes, OCR, transcripts, and page renders. If the source only became public after redaction, previews of **earlier versions** might still leak pre-redaction text.

Reviews must check:

1. Which version generated the preview?
2. Which service processed the raw content?
3. Do preview/index labels and ACLs match content?
4. Can preview caches genuinely be refreshed/purged?
5. Was it sent to third-party vendors or public embeds?

### 11.3. Search indexing is not permission evidence

`robots.txt`, `noindex`, or search-removal requests help limit **discovery or display**, yet do not block users holding URLs from hitting origins. Indexed pages can also leave external snippets or caches outside full organizational control.

**Protecting sensitive data requires blocking access at origins/gateways and fixing public copies**, not merely blocking crawlers or de-indexing results.

### 11.4. Search APIs, facets, and autocomplete

A search endpoint may return three public columns yet leak more via:

- Result counts after filtering on sensitive attributes.
- Snippets containing emails or personal notes.
- Autocomplete suggesting learner names.
- Sort orders revealing individual scores.
- "Related documents" linking to private files.

Inspect **field-level, record-level, and inference exposure**, not merely a single sample JSON result.

## 12. Public APIs: verifying rows, fields, volume, and inference

### 12.1. Public course API example

Suppose endpoints exist:

```text
GET /public/api/courses
GET /public/api/courses/{slug}
```

A purpose-fit public API might return:

```json
{
  "courseSlug": "spring-boot-foundations",
  "title": "Spring Boot Foundations",
  "summary": "Giới thiệu các thành phần cốt lõi",
  "publicStartDate": "2026-12-15",
  "listedFee": 1200000,
  "registrationStatus": "OPEN"
}
```

Amounts/dates are synthetic examples. The API must not emit `instructorPrivateEmail`, `learnerList`, `partnerPricing`, `internalNotes`, or `draftContent` simply because `CourseEntity` contains them.

### 12.2. Projections, not serialized entities

Do not write:

```java
// Anti-pattern: entity may hold internal data or newly added fields.
@GetMapping("/public/api/courses/{slug}")
public CourseEntity getPublicCourse(@PathVariable String slug) {
    return courseRepository.findBySlug(slug).orElseThrow();
}
```

Dedicated DTO example:

```java
package com.example.learning.publication;

import java.math.BigDecimal;
import java.time.LocalDate;

public record PublicCourseView(
        String courseSlug,
        String title,
        String summary,
        LocalDate publicStartDate,
        BigDecimal listedFee,
        String registrationStatus
) {}
```

This is a **data contract model**, not the full API. Repositories must select only permitted columns; backends must verify `publicationStatus=APPROVED`, exact tenant/channel, version, and timing. Never accept `isPublic=true` from clients as an approval decision.

### 12.3. Allowlisted SQL query

```sql
SELECT public_slug,
       public_title,
       public_summary,
       public_start_date,
       listed_fee,
       registration_status
FROM approved_public_courses
WHERE publication_status = 'PUBLISHED'
  AND visible_from <= :now_utc
  AND (visible_until IS NULL OR visible_until > :now_utc)
  AND public_slug = :requested_slug;
```

`approved_public_courses` is a **hypothetical public view/data product** holding only public fields. Queries do not ensure security if DB roles can query raw tables or other endpoints expose private content. Note `now_utc` must come from a trusted server/time source, not caller parameters unlocking unreleased schedules.

### 12.4. Enumeration and bulk extraction

Public APIs must verify:

- Can object IDs be swapped to read drafts or private records?
- Do "hidden" listing endpoints return private metadata?
- Can paging/limits be bypassed via large parameters?
- Can search/filters or GraphQL nested resolvers fetch out-of-contract data?
- Do `/debug`, `/admin`, or `/export` paths bypass policies?
- For valid public data, are rate/volume limits needed to protect availability or curb scraping?

Rate limiting never turns sensitive data into publishable data; **access controls and exact field selection come first**.

### 12.5. Data leaks via statuses/errors

Differing 403/404 responses, error messages, or headers can expose learner IDs, record existence, owners, or private filenames. Never return raw exceptions/queries or internal objects in public error responses. Keep operational troubleshooting info behind request IDs or safe error codes.

## 13. Files and unstructured data: checking final release artifacts

### 13.1. Office/PDF files

| Format | Commonly missed items pre-publication |
|---|---|
| Word | Comments, tracked changes, hidden text, author, embedded objects |
| Excel | Hidden sheets, named ranges, formulas, pivot caches, external links |
| PowerPoint | Speaker notes, off-slide content, embedded objects |
| PDF | Text layers, form fields, attachments, annotations, metadata |
| ZIP/Archives | Nested files, duplicates, old versions, unreadable content |
| Images | EXIF, coordinates, thumbnails, people/objects in frame |
| Video/Audio | Subtitles, transcripts, metadata, background content, personal info |
| Markdown/HTML | Comments, private links, embedded scripts/configs, source maps |

In PDFs, drawing black rectangles over text can leave copyable/searchable text layers intact. **Redaction must physically strip content from final artifacts** via verified tools. For unreadable encrypted ZIPs or content, never certify "safe for publication" merely because scanners returned empty results.

### 13.2. Metadata is data

Even after cleaning body text, filenames, paths, authors, timestamps, comments, revision counts, EXIF, sheet names, or embedded URLs can reveal personal or internal info.

Pre-publication file checklist:

1. Exact version, public filename, and owner.
2. Content authorized for release; no hidden parts.
3. Metadata assessed.
4. Embedded attachments/links do not point to private sources.
5. Test-download **the final file**, not just inspect thumbnails.
6. Review old versions, caches, previews, and release history.

### 13.3. Public repositories, code samples, and release artifacts

Risks include:

- Commits holding tokens, private keys, or environment config files.
- API examples containing real learner data.
- Debug screenshots showing emails or sensitive info.
- Source maps exposing code/paths beyond necessity.
- Published build logs, CI artifacts, package metadata, or archives.
- Git history retaining secrets deleted only in newer commits.

Do not assume "deleting a secret from the current file" always suffices. If real credentials leaked, assess revocation/rotation, copies, and history per incident processes. Public repositories serve valid goals, yet **are never places to store production test data**.

## 14. Inference risks from statistics and derived data

### 14.1. Fewer fields do not guarantee unidentifiability

A public report contains:

```csv
course_id,period,completed_count
C-ONE,2026-Q4,1
```

If the public knows course `C-ONE` had only one learner, anyone can infer that person's completion status. Similarly, releasing two overlapping reporting periods lets observers deduce single-person changes by differencing.

### 14.2. Ways to reduce risk

- Group courses/periods into sufficiently large cohorts when aligned with purpose.
- Limit temporal/geographic/group precision.
- Apply owner-approved suppression or release thresholds.
- Check overlapping queries, complementary disclosure, and joins against other public sources.
- Share granular details solely via authorized portals when broad audiences do not need them.
- Preserve data quality; never round arbitrarily to the point of severely distorting reports.

Do not declare one universal group-size threshold for all contexts. Safety also depends on dataset characteristics, reference sources, and query patterns.

### 14.3. Hashing and pseudonymization are not magic

A public table of `learner_hash` and `score` can still be linked if hashes are stable or guessable. Even without reversing hashes, persistent tokens enable tracking individuals across periods. Evaluate linkability and **never publish per-person rows when purpose requires only aggregates**.

### 14.4. Audience determines disclosure level

A contracted auditor may legitimately receive finer-grained data than the general public. Maintain **two data contracts and two sharing channels**, rather than relaxing controls by publishing everything publicly hoping partners limit themselves.

## 15. Designing backend and release-pipeline controls

### 15.1. Action-based authorization

Evaluate publication requests against:

```text
principal + approved_purpose + source/derived_artifact
  + content_version + public_fields + target_channel
  + action(PUBLISH_PUBLIC) + approval + current_policy
```

This is a conceptual model. Attributes must originate from trusted sources; never let clients send `approved=true`, `label=PUBLIC` to self-publish.

### 15.2. Pseudocode for creating public releases

```text
function proposePublicRelease(actor, request):
    if not canRequestPublicPublication(actor, request.assetRef):
        return DENY

    source = loadTrustedAssetMetadata(request.assetRef)
    if source is UNKNOWN or source.labelState != VERIFIED:
        return NEEDS_REVIEW

    purpose = validatePublicationPurpose(actor, source, request.purpose)
    if purpose not permitted:
        return DENY

    contract = loadApprovedPublicContract(source.assetType, purpose)
    if contract missing:
        return NEEDS_REVIEW

    derived = buildMinimalPublicArtifact(
        authorizedSource=source,
        allowedRows=contract.publicRows,
        allowedFields=contract.publicFields,
        requiredTransforms=contract.transforms
    )
    if scanCoverageIncomplete(derived):
        return QUARANTINE_AND_REVIEW
    if not satisfiesDisclosureAndMetadataChecks(derived, contract):
        return DENY_OR_REWORK

    review = persistReviewForExactVersion(derived, contract, purpose)
    return PENDING_APPROVAL(review.id)

function publishApprovedArtifact(reviewId, targetChannel):
    review = loadTrustedReview(reviewId)
    artifact = loadExactReviewedArtifact(review.artifactRef)
    if not isApprovalValidNow(review, artifact, targetChannel):
        return DENY
    if not targetChannel.hasVerifiedPublicGuardrails:
        return DENY

    publishVersionAtomicallyOrSafely(artifact, targetChannel)
    schedulePostPublishVerification(artifact, targetChannel)
    auditMinimalReleaseMetadata(review, artifact)
    return PUBLISHED_PENDING_VERIFICATION
```

This pseudocode omits full race-condition, version-pinning, signing, and atomic-deployment details; real systems must prevent **files changing between review and publication**. `PUBLISHED_PENDING_VERIFICATION` underscores that successful upload does not prove all exposure paths are verified.

### 15.3. Public output schemas must be locked

Example data contract:

```json
{
  "contractId": "public-course-catalog-v2",
  "purpose": "learner_course_discovery",
  "allowedFields": [
    "courseSlug",
    "title",
    "summary",
    "publicStartDate",
    "listedFee",
    "registrationStatus"
  ],
  "forbiddenCategories": [
    "learner_personal_data",
    "authentication_secret",
    "private_partner_terms"
  ],
  "sourceVersionRef": "content-approved-v5",
  "publicationMode": "anonymous_read",
  "requireOutputValidation": true
}
```

Contracts should enforce **default deny for new fields**. Adding `privateDiscountNote` to an entity must not expose it on existing endpoints. Output validators should also inspect nested objects and files/metadata; top-level field allowlists miss hidden data.

### 15.4. CI/CD publication controls

Practices include:

1. Managing public routes/buckets via IaC and code review.
2. Checking resource policies to block unintended broad public grants.
3. Building artifact pipelines emitting only approved schemas.
4. Scanning repos and example docs for secrets/PII using controlled test data.
5. Comparing manifests/hashes between reviewed and deployed artifacts.
6. Running public content tests and post-deploy smoke tests.
7. Recording release owner, rollback target, and TTL/review triggers.

Scanners miss edge cases, so **CI security checks supplement**—rather than replace—business reviews and final-version inspections.

## 16. Testing public exposure within authorized bounds

### 16.1. Actor × channel × asset matrix

| Test | Actor/check path | Expectation |
|---|---|---|
| Approved course page | Anonymous browser | Reads exact public columns only |
| Class grade sheet | Unauthenticated anonymous browser | Cannot read data |
| Another class grade sheet | Unassigned instructor | Denied despite being logged in |
| Source file post-derivative release | Anonymous object URL | Cannot read source |
| CDN URL for approved file | Anonymous client | Reads exact artifact/version |
| CDN URL for unapproved file | Anonymous client | Returns no sensitive content |
| Expired share link | Link holder | Blocked per designed semantics |
| Forwarded share link | Non-recipient when identity-bound required | Cannot bypass recipient check |
| Public API with `fields=email` | Anonymous caller | Forbidden field excluded |
| Public GraphQL nested field | Anonymous caller | Returns no private nested objects |
| Swap public object ID for private | Anonymous caller | Leaks no private content |
| Search by email | Public search | Leaks no out-of-purpose profile/snippets |
| Public PDF copy | Download final file | No sensitive metadata/comments/attachments |
| Public XLSX copy | Download and inspect hidden sheets/pivots | No out-of-contract data |
| Public repo | Inspect samples/commit history within authorized scope | No credentials or real data |
| Staging/test portal | Anonymous browser | Exposes no production copies |
| Label upgraded higher | Old links/caches/CDN | Restricted/handled per workflow and real limits |
| Backup restore | Public endpoints post-restore | Does not republish revoked content/permissions |

### 16.2. Negative tests and positive tests

**Positive:** unauthenticated visitors view approved public course pages; URLs, CDN, and downloads return accurate content.

**Negative:** anonymous users, unauthorized logged-in users, stale-URL holders, or parameter-tampering callers never obtain grade sheets, ID documents, source files, or secret fields.

Testing only "public page returns 200" without testing "private source returns 403/404 per contract" **is insufficient**. Conversely, testing only 403s leaves publishing broken.

### 16.3. Testing with canary data

Place synthetic canary markers deliberately in **prohibited publication fields**:

```json
{
  "courseSlug": "spring-boot-foundations",
  "publicTitle": "Spring Boot Foundations",
  "privateReviewerEmail": "canary-private@example.test",
  "internalNote": "CANARY-DO-NOT-PUBLISH",
  "testDocumentRef": "CANARY-PRIVATE-DOCUMENT"
}
```

Verify canaries never appear in:

- Public APIs, nested JSON, HTML source, or script-injected state.
- Actual downloaded CSV/XLSX/PDF files.
- CDN origins and edge responses.
- Search indexes, previews, thumbnails, sitemaps, or public docs.
- Public repos, CI build artifacts, or source maps.
- Publicly accessible telemetry/logs/dashboards.

**Not seeing a canary on one endpoint does not prove other channels are safe.** Test multiple paths and post-deployment changes.

### 16.4. Exposure testing must not become over-collection

Testing live assets must stay within authorized scope and minimization rules:

- Prefer synthetic fixtures/test assets.
- Test only designated, authorized resources.
- Never bulk-download real data "just to see if it opens."
- Never paste tokens/PII into test reports or chat.
- Retain only minimal result metadata/evidence.
- If real exposed files are discovered, **stop extracting content** and escalate to incident response.

### 16.5. Regression tests after changes

Re-run tests when modifying:

- Dataset schemas.
- Public DTOs, serializers, or GraphQL schemas.
- Resource policies/IAM/CDN configs.
- File content or versions.
- Search indexes, preview services, or CMS.
- Export/reporting logic.
- Cloud providers/SDKs/infra modules.
- Retention, owner, or audience rules.

A single go-live review does not suffice in continuously deployed environments.

## 17. Drift monitoring and detecting anomalous public exposure

### 17.1. Signals to monitor

| Signal | Reason |
|---|---|
| Bucket/container/object public policy change | May widen audience beyond approval |
| CDN/origin config change | May bypass auth or cache private responses |
| Public route/API/schema field addition | May expose out-of-contract data |
| New share links with broad rights/long TTL | Increases forwarding opportunity |
| Public file overwritten out-of-workflow | Approval no longer matches content |
| Search index holds private asset ID/snippet | May have extracted out-of-scope content |
| Repo contains secrets or real data files | Credential/data leak via code release |
| Staging exposes public endpoint from prod copy | Unintended exposure |
| Large/anomalous downloads | Review volume controls and abuse risk |
| Unpublished object still served by CDN | Invalidation/retention incomplete |
| Owner/permission/label changed | May invalidate prior public approval |

Prioritize signals by **label, data volume, audience, and real impact**; not every download of a public file is an incident.

### 17.2. Drift control architecture

```mermaid
flowchart LR
    INVENTORY[("Approved publication registry")]
    ACTUAL["Observed routes / ACLs / CDNs / API schemas"]
    COMPARE["Compare approved vs. effective exposure"]
    ALERT["Risk triage / owner review"]
    FIX["Rollback, restrict, reapprove"]
    AUDIT[("Audit and test evidence")]
    INVENTORY --> COMPARE
    ACTUAL --> COMPARE
    COMPARE --> ALERT --> FIX
    COMPARE --> AUDIT
    FIX --> ACTUAL
```

An approved registry that **never measures effective exposure** misses bypass paths. Conversely, scanning public configs without knowing purpose/owners cannot tell approved public syllabi from leaked grade sheets.

### 17.3. Operational metrics

| KPI | Interpretation |
|---|---|
| % public assets with owner, purpose, version | Content governance coverage |
| % public entrypoints reconciled with registry | Controls gap between live vs. approved |
| Unlabeled/under-scanned assets published | Process failures needing priority fix |
| Public artifacts with out-of-allowlist fields | Projection/serializer quality |
| Unapproved public access configs | IaC drift or manual changes |
| Pass rate of anonymous and unauthorized checks | Access control effectiveness |
| Cases of public cache serving private content | Critical cache risk |
| PII/secret detections in public data | Prevention and detector quality |
| Links persisting post-purpose | Lifecycle weakness |
| Time from detection → containment | Response capability |
| Incident closures verifying copies | Remediation quality, beyond closing tickets |

Never use **"fewer public files is always better"** as an absolute KPI: legitimate public materials create product value. Aim for **minimal excess data and minimal unapproved exposure paths**, not banning authorized publications.

## 18. Logging and auditing public exposure

### 18.1. Sample review event

```json
{
  "eventType": "public_release_approved",
  "reviewRef": "PUBREV-2026-021",
  "artifactRef": "public-course-catalog-v5",
  "purposeRef": "learner_course_discovery",
  "approvalVersion": 2,
  "targetChannelRef": "public-course-catalog",
  "result": "APPROVED",
  "auditTime": "2026-11-30T08:00:00Z"
}
```

This data is illustrative. Audits should record approver identity source, policy/version, and appropriate action evidence without **copying source files or email/document contents** into events. Asset references remain linkable and require access controls.

### 18.2. Never log signed URLs

Error logs should avoid full URLs holding tokens or query signatures. Log instead:

- `artifact_ref`.
- `delivery_action`.
- `request_ref`.
- `expiry_class` or timeframe as metadata if needed.
- Policy decision and coded errors.

Never log `Authorization` headers, cookies, session IDs, or full HTTP query strings into APM just to prove download requests happened.

### 18.3. Ensuring audit integrity

Review outcomes and publication actions are consequential. Govern:

- Who may create/edit/approve reviews.
- Tamper protection on approval records.
- Traceability to policy and artifact versions.
- Recording publish, download (when purpose requires), revocation, and permission changes.
- Role-based log/audit access and retention.

Audits support investigation yet **never replace checking effective access**: a "publication revoked" log entry does not prove CDNs/caches stopped serving everywhere.

## 19. Retention, revocation, deletion, and control limits

### 19.1. Distinguishing lifetimes

| Lifetime | Meaning |
|---|---|
| **Purpose validity** | Does the publication purpose still exist? |
| **Approval validity** | Does approval still cover this version/audience? |
| **Link/credential expiry** | Are links or tokens still usable? |
| **Origin artifact retention** | Until when are files kept at origin? |
| **CDN/cache lifetime** | Can cached copies still be served? |
| **Search/index lifetime** | Do indexes or snippets still appear? |
| **Recipient copy retention** | How long do recipients keep downloaded/reshared copies? |

Milestones differ. **Expiring links do not delete downloaded files**, and deleting origin objects does not guarantee all copies everywhere disappeared.

### 19.2. Unpublishing is a workflow, not a button

1. Identify artifact/version/source and all traceable entrypoints.
2. Stop issuing new public links/paths.
3. Revoke or restrict permissions at origin/gateway.
4. Invalidate/purge CDN/previews/indexes per technical capabilities and process.
5. Handle artifacts, version histories, backups, and internal copies per retention.
6. Verify from authorized test paths that content is no longer public.
7. Assess external copies, search snippets, and recipient notices when needed.
8. Record **verified** outcomes and remaining limitations.

Never promise "complete removal from the internet" in every case. Downloads, screenshots, or external archives lie beyond instant technical recall.

### 19.3. Backups/restores can re-expose data

Old backups can restore:

- Revoked public ACLs.
- Removed objects or unredacted versions.
- Unreviewed CMS drafts.
- Stale CDN/origin configs.

Post-restore, reconcile approvals, relabeling, revocations, and deletions **occurring after the snapshot**. Never auto-publish unverified artifacts from restores; inspect in isolated environments before opening public paths.

## 20. Responding to unintended public exposure

### 20.1. Priority workflow

**Improper public exposure** can warrant rapid action because the viewer audience cannot be bounded completely. Reference workflow:

```mermaid
flowchart TD
    DETECT["Detect suspected exposure"]
    CONTAIN["Contain spread: restrict/revoke/disable path"]
    EVIDENCE["Preserve minimal evidence and timeline"]
    SCOPE["Determine asset, fields, version, paths, recipients"]
    IMPACT["Assess impact, obligations, verification bounds"]
    CLEAN["Remediate origin, CDN, search, exports, backups where possible"]
    TEST["Test live permissions and regressions"]
    LESSON["Root cause, policy/CI fix, evidence closure"]
    DETECT --> CONTAIN --> EVIDENCE --> SCOPE --> IMPACT --> CLEAN --> TEST --> LESSON
```

In practice, containment and evidence preservation run in parallel; never let investigation tasks delay stopping ongoing exposure.

### 20.2. Scenario A — grade sheet opened via share link

Staff created an `anyone_with_link` URL for `grades.xlsx`. Steps:

1. Revoke/restrict the link within authorized capabilities and stop further sharing.
2. Identify asset, contents, affected learners, metadata, link type, open duration.
3. Check observed views/downloads and where the link was sent.
4. Verify source permissions, previews, versions, caches, exports, and recipients.
5. Evaluate applicable obligations and support/notification options if required.
6. Fix sharing mechanism: send only needed slices via recipient-specific paths.
7. Regression-test default configs and UI microcopy.

**A public URL does not prove data was downloaded**, yet **missing download logs do not prove nobody saw it**. Document both observed evidence and unverified gaps.

### 20.3. Scenario B — secret in a public repository

A Spring Boot sample file in a public repo contains a credential:

- Stop using the credential; assess revocation/rotation and impact per process.
- Remove secret from current source and assess git history/clones.
- Inspect access logs or anomalous actions where appropriate, keeping raw secrets out of tickets.
- Use managed secret managers/environment variables properly.
- Add secret scanning and pre-commit/CI checks, plus review code samples.

Deleting a commit or flipping repository visibility **cannot ensure external clones disappeared**.

### 20.4. Scenario C — CDN serves another account's response

Private endpoint `/api/learners/me` was cached publicly because cache keys ignored identity. User A receives B's data.

Response:

1. Restrict or disable misconfigured caching immediately to stop serving personal data.
2. Audit routes, cache keys, response headers, and potentially affected subjects.
3. Purge edge copies and inspect origin/auth behavior.
4. Use canary requests/test identities to confirm tenant/user cache isolation.
5. Assess access events/impact and handling duties.
6. Add tests detecting cache leakage across private routes.

Fixing `Cache-Control` in one place while edge override rules remain broken fails to resolve exposure. Measure **actual live behavior** across delivery paths.

### 20.5. Scenario D — aggregated report exposes individual data via inference

A public report by class and month shows a single-learner class marked "incomplete." Without emails, the public knows who that sole student is.

Remediation must assess **granularity, source combination, release rights, and report redesign**, not just run more PII scanners. Group cohorts or route detailed reports to authorized partners only.

## 21. End-to-end case study: publishing course catalogs and training reports

### 21.1. Context

A learning system has:

- `course_catalog`: titles, descriptions, schedules, fees, draft notes, internal plans.
- `learner_profiles`: IDs, emails, phones, account states.
- `assessment_results`: course, learner, scores, completion times.
- `verification_documents`: verification docs and certificates.
- `support_tickets`: support threads potentially holding personal info.
- `content_assets`: PDFs, videos, slides, Office files.

Visitors need **the admissions catalog**; an auditor needs **completion stats**; learners need **to view their own certificates**. These three needs cannot share one "public folder."

### 21.2. Sharing decisions

| Need | Audience | Appropriate delivery method |
|---|---|---|
| Course catalog | Public | Approved public DTO/files holding admissions content only |
| Auditor completion report | Specific partner | Scoped aggregates, recipient-bound channel and agreement |
| Learner certificates | Authenticated learners | Ownership-checked self-service endpoint, not default public |
| Published syllabus | Public if owner-approved | Metadata/attachment-scrubbed PDF/video |
| Support error logs | Assigned support team | Minimal event metadata, never public |
| System test data | Authorized devs/CI | Synthetic fixtures, never production in public staging |

### 21.3. Catalog publishing pipeline

**Step 1 — Contract:** only `course_slug`, `public_title`, `summary`, `public_schedule`, `listed_fee`, and `registration_status`.

**Step 2 — Row scope:** only courses approved by owner for enrollment within active release windows; omit drafts or internal-only courses.

**Step 3 — Transform:** build dedicated JSON or static pages. Never join learner or support tables.

**Step 4 — Content review:** verify descriptions, links, and media. Never point to private-bucket docs lacking authorization flows.

**Step 5 — Publish:** push exact artifact to publishing zone with public-read only; write access restricted to authorized publishers.

**Step 6 — Verify:** anonymous requests get exact output, private origins/endpoints stay closed, CDN serves right version.

**Step 7 — Lifecycle:** when enrollment closes, decide whether to hide from catalog, keep archival info pages, or redirect per approved purpose/retention.

### 21.4. Completion-stats pipeline

The auditor needs completions per course/term. Query pattern:

```sql
SELECT r.course_id,
       COUNT(DISTINCT r.learner_id) AS completed_count
FROM assessment_results AS r
WHERE r.tenant_id = :verified_tenant_id
  AND r.term_id = :approved_term_id
  AND r.course_id IN (:server_authorized_course_ids)
  AND r.completed = TRUE
  AND r.finalized = TRUE
GROUP BY r.course_id;
```

`learner_id` enables distinct-person counting without appearing in output. The query omits emails and documents. Post-computation, assess small-group risks and release rules. **Do not place this on the public web merely because it omits names**; the real need is sending only to a specific partner.

### 21.5. Verification URL scenario for certificates

The platform wants employers to verify certificate authenticity via QR code. That does not mean `/certificate/{id}` must return full personal profiles.

One approach is a **verification portal returning only genuinely needed, permitted attributes**, with anti-enumeration controls and linkability assessment. Depending on purpose, portals may authenticate verifiers, use flow-designed tokens/consent, or return bounded verification statuses; **unguessable QR codes are not authorization**.

### 21.6. When a syllabus changes after approval

Version `v2` was approved public; authors create `v3` with speaker notes quoting private feedback from a learner. If the system overwrites the shared URL's file, `v2`'s approval breaks.

Reviews must enforce version binding, isolate drafts from public zones, publish `v3` only after stripping private content, refresh CDN/previews, and keep audits/rollbacks. **Never relabel the entire courseware repository** merely because one document was approved public.

## 22. Frequently asked questions

**Q1. If a file sits in a private bucket with a signed URL, is it public?**

Not necessarily an "anonymous public object." Yet anyone holding the signed URL can download within token scope, so evaluate **who receives URLs, forwarding risk, expiry, content, and effective permissions**. Never label `PUBLIC` merely because a URL was generated.

**Q2. If Google hasn't indexed a file, is it safe?**

No. Anyone knowing the URL can still fetch it if origins permit. Indexing and authorization are separate layers.

**Q3. With HTTPS and storage encryption enabled, can anyone view it?**

No. Encryption protects transit/storage under specific models; it does not decide **who may receive what content**.

**Q4. If PII is removed from a CSV keeping hashed IDs, can it go public?**

Not automatically. Hashes can be linked or guessed; derived data can allow inference from other sources. Assess final contents and purpose.

**Q5. Once an owner approves a file, are new versions public automatically?**

Only if workflows enforce explicit rules ensuring changes pass appropriate controls. Never treat old-version approvals as licenses for unreviewed content.

**Q6. If an API requires login yet is internet-callable, is that exposure?**

An internet-accessible surface exists, yet does not make data public. Test authentication, authorization, object scope, field scope, and bypasses.

**Q7. Disabling bucket listing stops URL-holders from downloading?**

Not necessarily. Listing permissions and object-read permissions are distinct actions.

**Q8. Once CDN is purged, is revocation complete?**

Not guaranteed. Verify origins, all edges, browser/proxy caches, indexes, links, and downloaded copies within practical reach.

**Q9. If an aggregated report lacks names/emails, does it skip review?**

Review remains necessary when small groups or public sources enable inference, plus check contractual terms and release conditions.

**Q10. Should AI scan everything before publication?**

Approved detectors can assist, yet miss edge cases especially in images/attachments/context. Feeding data into AI tools is itself a governed processing/sharing flow. Never send sensitive records to unapproved services.

**Q11. When finding an accidental public link, immediately delete all evidence?**

No. Prioritize stopping exposure while preserving minimal necessary evidence within authorized bounds to scope impact, without duplicating raw data into unprotected places.

**Q12. When websites must publish info widely, does minimization hinder functionality?**

Proper minimization clarifies **exact sufficient public data**, stabilizing publishing channels and preventing accidental leaks of internal content. It never prohibits releasing authorized public information.

## 23. Practical exercise

A training center runs Spring Boot, object storage, CDN, BI dashboards, search, and Git repos. Staff request:

1. Publishing the course catalog from a spreadsheet containing a hidden sheet of learner data.
2. Publishing course PDFs with instructor comments and speaker notes.
3. Sending per-course/term completion reports to an auditor via link.
4. Issuing QR codes for employers to verify certificates.
5. Opening `GET /public/learners/{id}` for "support convenience."
6. Putting a production DB copy into a staging bucket for demos.
7. Showing public statistics for a one-learner class.
8. Making a repo public that includes screenshots and app config samples.
9. Caching both `/api/courses` and `/api/learners/me` via CDN.
10. Revoking permissions on an exposed file whose previews/search snippets remain.

### Tasks

1. Identify **business purpose**, audience, action, and duration for each request.
2. Specify which fields or documents **must not go public**.
3. Classify scenarios into **public**, **restricted share**, **create derivative**, **needs review**, or **deny/contain**.
4. Inventory website, APIs, buckets, CDN, repos, search, backups, and exports.
5. Design a JSON/schema contract for the public catalog with default-deny on new fields.
6. Propose a workflow to strip metadata/comments/hidden sheets pre-release.
7. Explain why signed URLs do not guarantee exclusive use by the intended person.
8. Explain why `robots.txt` is not an anti-leak mechanism.
9. Write three public-access test cases for anonymous, out-of-scope user, and authorized user.
10. Write a test modifying object IDs or field selections to catch BOLA/BOPLA within authorized testing boundaries.
11. Design publishing PDF `v3` without accidentally reusing `v2`'s approval.
12. Build a CDN cache checklist preventing leakage of private learner data.
13. Analyze inference risk from single-learner class stats and propose transforms.
14. Outline closing a public link and where to hunt for lingering copies.
15. Explain differences between "URL reachable," "views logged," and "downloaded."
16. Design an audit event omitting PII, secrets, and link tokens.
17. Propose KPIs measuring drift between **approved registries** and **actual exposure**.
18. Outline incident handling for credentials committed to public repos.
19. Define review triggers when changing API schemas or enabling new CDNs.
20. Build a regression test plan keeping production data from going public via staging.

### Reference checklist

| Scenario | Required conclusion |
|---|---|
| Catalog with hidden sheet | Do not publish raw spreadsheet; build verified minimal copy |
| PDF with comments | True redaction/metadata strip and verify exact final version |
| Report for one partner | Consider recipient-specific portal over public links |
| QR certificate verification | Return minimal attributes; consider enumeration and verifier auth |
| Public learner endpoint | Never expose profiles publicly for support convenience |
| Staging holding production | Restrict/contain; swap with synthetic data and verify permissions |
| Single-person group report | Assess inference; aggregate/suppress or narrow audience |
| Repo with screenshots/config | Check secrets, PII, history; rotate/remediate leaked credentials |
| CDN caching private endpoint | Wrong boundary; fix cache rules and test cross-user isolation |
| Preview retains content | Unpublishing exceeds origin deletion; check previews/indexes/copies |

Strong answers explain **why items can or cannot be public** given specific needs, not merely list labels. For uncertain sensitive content, default away from opening access; for authorized public content, prove exact schema/version and live access paths.

## 24. Public exposure review checklist

### Pre-release

- [ ] Public purpose, owner, audience, and needed actions defined.
- [ ] Restricted sharing channels considered before public when audiences are small.
- [ ] Object ID/source/version identified and labels/categories checked.
- [ ] Source records and public artifacts kept separate.
- [ ] Minimal publishable rows/fields/pages selected.
- [ ] Data categories reviewed including PII, secrets, contracts, third-party data.
- [ ] No full entities, `SELECT *`, or raw excess-data files used.
- [ ] Redaction/masking/aggregation verified on actual outputs.
- [ ] Small groups and inference risks checked for statistical outputs.
- [ ] Hidden sheets, comments, notes, attachments, EXIF, text layers, metadata checked.
- [ ] Incomplete scanner reads never treated as "no issues."
- [ ] Authoritative approval bound to exact version, channel, and duration.
- [ ] Origin/CDN/API/storage configured default-deny outside approved public zones.
- [ ] Signed URLs, share links, list/read permissions, indexing, and previews evaluated.
- [ ] Rollback/containment path and post-release test plan prepared.

### Post-release and ongoing operations

- [ ] Anonymous tests receive exact public artifacts without reading private sources.
- [ ] Authenticated users cannot access other tenants' resources.
- [ ] APIs/GraphQL emit no out-of-contract fields/nested objects.
- [ ] CDN caches match audience/version without leaking private responses.
- [ ] Downloaded files contain no forbidden data or stale versions.
- [ ] Logs/audits omit signed tokens, cookies, passwords, or raw data.
- [ ] Public asset registry tracks owner/purpose/label/version/entrypoints.
- [ ] Resource policies, share links, API schemas, and search indexes monitored for drift.
- [ ] Review triggers exist when assets, owners, policies, labels, or vendors change.
- [ ] Lifecycles cover links, origins, CDN caches, previews, search, backups, derivatives.
- [ ] Revocation workflows record verified live states.
- [ ] Canary tests and post-version/post-restore permission checks run.
- [ ] Accidental public exposure prioritizes containment and assessment over simply removing UI links.
- [ ] Reports clearly distinguish verified outcomes from unrecallable recipient limits.

## 25. Key takeaway

**Public exposure review evaluates the gap between content *permitted to be public* and content *actually reachable publicly*.** A `PUBLIC` label holds meaning only when bound to exact data, version, and purpose; a working URL is not approval evidence, and deleting UI links does not guarantee all copies vanished.

In `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, the workflow is **inventory and classification → purpose/audience/action → build minimal public derivative → check fields, hidden content, metadata, and inference → versioned approval → enforce on APIs/storage/CDN → test actual exposure → monitor drift, retention, revocation, and copy handling**.

The objective is not halting publication, but **releasing exact needed information to the exact right audience and permissions while keeping everything unneeded off the public surface**.

**Orienting references:** OWASP Authorization Cheat Sheet, OWASP API Security Top 10 (Broken Object Level Authorization, Broken Object Property Level Authorization, Security Misconfiguration), OWASP Logging Cheat Sheet; NIST Privacy Framework on data minimization and risk management; NIST SP 800-53 on access control, audit, and information protection; official documentation of deployed object storage, CDN, CMS, search, and signed URL platforms to verify real semantics. Matrices, YAML/JSON, SQL, Java, and diagrams are strictly educational and must be checked against organizational policies, contracts, technologies, and applicable obligations.
