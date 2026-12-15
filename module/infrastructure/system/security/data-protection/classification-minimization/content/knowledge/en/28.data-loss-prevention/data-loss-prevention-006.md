# Preventing Public Sharing

## 1. Opening scenario: a link assumed to be internal

A learning platform holds course brochures, grade sheets, learner verification profiles, and technical support files. The training team prepares a progress report for a partner. Finding large email attachments inconvenient, a staff member uploads an Excel spreadsheet to a cloud folder and selects **"Anyone with the link can view."** The employee assumes the URL is very long and sent to only one person, so it remains safe.

In reality:

- The link can be forwarded or appear in emails, browser histories, chats, logs, previews, and analytics tools.
- Anyone holding the link can view the data if the system **does not require identity authentication**, even if never approved.
- The file contains names, emails, and individual scores; the partner needed only completion counts per course.
- A preview copy was cached by a CDN and can still be served after the link is hidden in the app.
- Similar data may reside in export buckets, backups, test environments, and search indexes.

This is not merely "clicking the wrong share setting." It combines **lack of data minimization**, **classification unchecked when opening permissions**, **overly broad distribution**, **missing real recipient identification**, and **lack of copy detection/revocation**.

**Preventing public sharing** means designing controls that **keep unauthorized assets out of publicly accessible states**, spanning content, read/download permissions, links, endpoints, and copies. At the same time, the system must **permit intentional publication** of owner-approved assets after removing unnecessary data and verifying integrity.

Within the `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION` module, **Preventing Public Sharing** belongs to the **Data loss prevention** chapter. The lesson connects inventory, sensitivity labeling, processing purposes, and sharing scope with masking, collection limits, retention, deletion, and protecting logs, copies, and test data throughout the entire lifecycle.

### Learning Objectives

After learning this lesson, learners can:

1. Distinguish **approved `PUBLIC`**, **identified external sharing**, **organization-wide**, **unlisted links**, **anonymous access**, and **publicly indexed**.
2. Inventory sharing paths across applications, object storage, cloud documents, email, CDNs, websites, code repositories, logs, APIs, derived data, and test environments.
3. Design policies based on **data classification + business purpose + recipient/audience + action + resource scope + expiry**.
4. Apply **default-private, least privilege, server-side authorization, ACL/IAM, resource policies, DLP, and approval workflows** to prevent misconfigured sharing.
5. Assess risks of **presigned URLs, public links, cached copies, and indexed content** without equating every tokenized URL with infinite public access.
6. Build controls at **create, label change, publish, share, export, configuration change, download, and restore**.
7. Write YAML policies, inventory SQL, pseudocode, and Java/Spring Boot for share decisions, with explicit implementation limits.
8. Organize detection, exception reviews, minimal auditing, post-exposure response, positive/negative testing, and checklists.

## 2. "Public" has more than one meaning

### 2.1. Audience matrix

| Access Level | Interpretation | Example | Security Question |
| --- | --- | --- | --- |
| **Private** | Only owner/specific authorized actor | Single learner's profile | Is authorization bound to the record? |
| **Named-user sharing** | Shared with identified principal | Accreditation partner invited via SSO | Are identity and expiry accurate? |
| **Group/team sharing** | Shared with managed group | Instructors of course C-07 | Does the group have guests/nested memberships? |
| **Organization-wide** | Any user in the permitted tenant/org | Internal workflow | Does it exceed need-to-know? |
| **External-domain sharing** | Recipients in another domain/tenant | Partner company | Is domain alone enough to prove authorization? |
| **Anyone with the link** | Link grants access, possibly without identity | Anonymous file-sharing view link | Who might forward or log the link? |
| **Anonymous/public** | Requires no login or dedicated credential | Public website, public object | Was the asset approved public? |
| **Indexed public** | Public content discoverable via search/crawlers | Website PDF, sitemap | Is broad, lasting distribution intended? |

Providers differ in semantics. A URL with a signed token may be bound by expiry, IP, HTTP method, object, or conditions; **never automatically equate every presigned URL with permanent public access**, yet never treat a long link as trustworthy identity verification.

### 2.2. "Unlisted" differs from "private"

A URL absent from the homepage yet downloadable by anyone holding it represents **URL-based access**, not identity-based authorization. URLs leak through:

- Emails/chats and forwards.
- Referrers, histories, browser extensions.
- Reverse proxy, analytics, and tracing logs.
- PDF/HTML previews embedding links.
- Issue trackers and screenshots.
- Search engines if linked or crawled.

Never use "nobody knows the URL yet" as proof data is secured.

### 2.3. Intentional publication is a legitimate requirement

A learning platform may intentionally publish:

- Course catalogs.
- Admissions announcements and approved brochures.
- Public pricing or public policies.
- Statistical reports reviewed for public release.

A public-sharing prevention policy **must not block all publication**. Establish a formal publishing path with owners, label/content reviews, defined purpose, scope, validity schedules, and revocation/update rules.

### 2.4. "Public data" still requires integrity protection

Containing no PII does not mean every actor may modify content. If arbitrary staff can edit the public catalog, admissions details could be corrupted or malicious links injected. Review `PUBLISH`, `EDIT`, `REPLACE`, `DELETE`, and `CHANGE_CLASSIFICATION` permissions—not only `READ`.

### 2.5. "External" does not mean "public"

An accreditation agency or training partner granted scoped access to exact records under agreement may be **external yet restricted**. Conversely, a document shared "everyone in the organization" may be **overbroad** even though unreachable from the Internet.

Policies must evaluate **effective audience**, data types, and purpose rather than relying on binary `internal`/`external` flags.

## 3. Why is public exposure a Data Loss Prevention issue?

### 3.1. Risks beyond "strangers reading it"

An over-exposed asset can lead to:

- Exposure of profiles, grades, emails, ID numbers, or verification documents.
- Exposure of API keys, credentials, internal configs, or tokens.
- External indexing and mass duplication of data.
- Linking/re-identifying personal data with auxiliary sources.
- Phishing/social engineering using leaked files.
- Tampering with public content if write permissions are also open.
- Re-exposing records deleted in primary systems via exposed backups or snapshots.
- Inability to prove scope and recipients post-incident.

Permitting `LIST` on a bucket does not automatically mean every object is `READ`-able; conversely, `READ` on a specific object path can leak data without listing rights. Assess **exact effective actions**.

### 3.2. Distinguish capability from occurred events

| Evidence Level | What Can Be Stated |
| --- | --- |
| Policy permits anonymous read | **Potential** public read capability exists per verified config |
| Public URL succeeds with unauthenticated client | Accessible via tested route |
| Access logs contain requests | Requests recorded per log reliability |
| Object downloaded via some route | Requires delivery/response and scope evidence |
| Outsiders viewed/copied/distributed | Requires independent evidence; never infer from permission alone |
| No access logs seen | Does not conclusively prove nobody accessed it |

In incidents, **publicly accessible** does not automatically mean **confirmed exfiltration**. Yet do not wait for download proof before starting containment when potential impact is high.

### 3.3. Encryption does not fix wrong audiences

TLS protects transit to the endpoint, yet if an object lets anonymous users download over HTTPS, TLS is simply protecting **transit to unauthorized recipients**. Bucket encryption at rest likewise fails if the service returns decrypted plaintext under a faulty policy.

### 3.4. Expired links do not prove data is deleted

A signed link may expire while:

- The object still exists at origin.
- Downloaded copies sit on other devices.
- CDNs or previews hold copies per cache policies.
- Alternate links remain active.
- Backups or other exports contain the same content.

**Access expiry**, **content retention**, and **disposition** are separate lifecycle tasks.

## 4. Inventorying public sharing paths

### 4.1. Commonly overlooked surfaces

| Surface | Exposure Path | Example |
| --- | --- | --- |
| Cloud drive/docs | Anyone-with-link/public publish | Grade spreadsheet shared publicly |
| Object storage | Bucket/container/object ACL or policy | CSV export granted anonymous read |
| CDN/website | Public origin, cache, or static build | Profile PDF sitting inside assets directory |
| API | Anonymous route, BOLA/BOPLA, misunderstood CORS | `/api/learners/{id}` missing owner check |
| File download service | Signed URL/token, redirects, download endpoints | URL forwarded outside audience |
| Email/chat | Public links or broadly shared attachments | Links unbound to identity |
| Source repository | Public repo, history, release artifacts | Committed tokens and configs |
| CI/CD | Build artifacts, logs, preview environments | Production-cloned test file exposed publicly |
| Logs/observability | Public dashboards, trace bodies | Authorization headers or profiles in logs |
| Search/index/RAG | Public document indexes, snippets, embeddings | Private support chunks surfaced by chatbot |
| Backup/DR | Snapshots, restore targets, cross-account access | PII backup inside public bucket |
| SaaS integrations | OAuth app scopes, external sharing settings | Connector syncing raw reports to external workspace |

Scanning only buckets cannot prove "no public sharing." Inventory **sources, derived data, copies, and publication points**.

### 4.2. Illustrative data flow

```mermaid
flowchart LR
    DB[("Learner data / grades")]
    APP["Learning API"]
    EXP["Report export"]
    STORE[("Private object storage")]
    DRIVE["Cloud document sharing"]
    CDN["CDN / static assets"]
    MAIL["Email / chat"]
    PARTNER["Named approved partner"]
    PUBLIC["Anonymous internet users"]
    DB --> APP --> EXP
    EXP --> STORE
    EXP --> DRIVE
    EXP --> MAIL
    STORE -->|"Signed scoped download"| PARTNER
    DRIVE -.->|"If anyone-with-link"| PUBLIC
    STORE -.->|"If public policy"| CDN --> PUBLIC
```

Dashed edges denote **simulated risk paths**, not claims that all object stores/CDNs are public. Inventory checks which conditions actually enable those paths.

### 4.3. Metadata to collect

| Field | Role |
| --- | --- |
| `asset_ref`, `version_ref` | Identifies specific file/object/dataset version |
| `source_ref`, `copy_ref` | Tracks origin and derived artifacts |
| `owner_ref` | Accountable party |
| `classification` | Label and verification source |
| `purpose_ref` | Why created/shared |
| `environment`, `tenant` | Production/test and organizational scope |
| `intended_audience` | Public, named users, group, partner |
| `effective_audience` | Principals/anonymous actually able to access |
| `capabilities` | Read/list/download/write/share/modify policy |
| `sharing_policy_ref` | Applied rule |
| `created_at`, `expires_at`, `review_due_at` | Sharing lifecycle |
| `external_destinations` | Mail, CDN, vendor, public search |
| `verification_ref` | Permission test evidence and outcomes |

Never store full PII payloads in inventories. Even an `asset_ref` can link to learners, so metadata itself requires access control.

### 4.4. Propagation graph and inheritance

A `CONFIDENTIAL` file becomes a PDF, preview image, ZIP, email attachment, search snippet, or RAG chunk. Checking only the original file's label lets copies lose labels/ACLs and turn public inadvertently. Maintain lineage during reviews:

```text
assessment_results (CONFIDENTIAL)
  -> quarterly_export.csv (CONFIDENTIAL)
  -> public_report_preview.pdf (?)  [must classify]
  -> CDN cache copy (?)             [must control]
  -> search snippet (?)             [must restrict]
  -> partner email attachment (?)   [must authorize]
```

**Derived artifacts do not become `PUBLIC` merely by changing format.** If genuinely an aggregate intended for publication, review granularity, re-identification risk, and release conditions.

## 5. Classification policies determine whether public access is permitted

### 5.1. Guidance table by sensitivity tier

| Reference Classification | Default Public Sharing | Appropriate Decision |
| --- | --- | --- |
| `PUBLIC_APPROVED` | Allowed per purpose and version | Publish via owner-approved workflow |
| `INTERNAL` | Denied by default | Review and strip internal content before public export |
| `CONFIDENTIAL` | Blocked by default | Named audience/approved channel only, or minimized version |
| `RESTRICTED` | Strictly blocked | Keep off public surfaces; handle via dedicated workflows if authorized |
| `UNKNOWN/UNVERIFIED` | Never auto-public | Hold/review classification to prevent false-public |

Labels are **illustrative**; organizational schemes may differ. Never use "if unlabeled, treat as `PUBLIC`" and never accept caller-supplied labels as proof.

### 5.2. A policy must answer six questions

1. **What:** which asset/field, classification, and version?
2. **Why:** what business purpose and valid timeframe?
3. **Who:** requester, owner, reviewer, and authorized recipients?
4. **Where:** channel, bucket, workspace, domain, CDN, Internet?
5. **How:** read, list, share, download, write, index, embed, export?
6. **Until when:** expiry/review, retention, and deletion/revocation obligations?

```text
PublicSharingDecision =
  trusted_classification(asset)
  + authorized_publication_purpose
  + verified_actor_and_approver
  + intended_and_effective_audience
  + resource_action_destination_scope
  + lifecycle_and_policy_version
```

This is an evaluation framework, **not mathematical addition**. A single `RESTRICTED` flag or banned secret forces `DENY` even when other factors pass.

### 5.3. "Removing names" does not guarantee public safety

A nameless table holding `course_id`, `age`, `gender`, and `score` for a single-learner group can still be identified via auxiliary sources. Before publishing statistics, evaluate:

- Group sizes and granularity.
- Cross-table/cross-period linkage.
- Indirect identifiers and rare categories.
- Simultaneous exposure of originals/exports.
- Background knowledge held by recipients.

Hashing, tokenization, or masking single columns does not make records anonymous. Stable learner ID hashes preserve linkability across multiple reports.

### 5.4. Public purpose differs from partner-sharing purpose

A partner receiving contract-scoped aggregates does not gain permission to publish them on a public website. Policies must separate `APPROVED_PARTNER_SHARE` from `APPROVED_PUBLICATION`. If recipients can onward-share, define obligations/limits in agreements or policies.

### 5.5. Do not let "admin roles" bypass publishing workflows

Storage operators can change ACLs, yet rarely hold authority to decide **which learner data may become public**. Separate resource admins, data owners, publishers, and approvers; enforce SoD on high-impact publications.

## 6. Trust boundaries and effective audience

### 6.1. Resource access is not decided by UI alone

A UI may display "Restricted" while object storage IAM/resource policies allow `anonymous read`. Or an app enforces login while a CDN serves a direct origin URL bypassing the app. Evaluate **effective access** across every layer:

- IAM/ACL and inherited sharing.
- Resource/bucket policies.
- Public ACLs/website hosting.
- Signed URLs and tokens.
- CDN cache/origin policies.
- Proxy routes and server-side authorization.
- User/group memberships, guest accounts, and external forwarding.
- Search indexing, document embedding, and publish/export tools.

Never infer from "no Share button visible" that outsiders cannot download.

### 6.2. A link can act as a bearer capability

A URL carrying a signed secret/token can grant access to **anyone possessing the URL** within its validity scope. While distinct from unauthenticated anonymous objects, forwarding/leakage risk remains.

Inspect:

- Scope: specific object, method, audience, tenant, content/version.
- Appropriate expiry.
- Issuing source and link-minting authority.
- Whether links enter logs/referrers/emails/analytics.
- Whether reuse limits or genuine early revocation exist.
- Whether recipients must authenticate beyond holding the URL.

**Short TTLs narrow the access window; they do not make bearer links identity-bound** without real identity verification.

### 6.3. Public read differs from public write

For object storage, policies should distinguish:

| Capability | Meaning | Risk |
| --- | --- | --- |
| `LIST` | Enumerate assets/keys | Exposes metadata and aids targeting |
| `READ/GET` | Download content | Payload disclosure |
| `WRITE/PUT` | Add or overwrite content | Malicious file injection, tampering |
| `DELETE` | Delete data | Loss of availability/evidence |
| `CHANGE_ACL` | Alter permissions | Access expansion |
| `GENERATE_SHARE_LINK` | Mint bearer capability | Enables off-workflow distribution |
| `PUBLISH_INDEX` | Add to search/public catalog | Indirect exposure via derivatives |

Testing a `READ` route does not prove `WRITE`/`CHANGE_ACL` are safe. Public write carries severe integrity risks even when source data is `PUBLIC`.

### 6.4. External groups and nested permissions

A folder shared "only with Team A" may include nested groups or external guests. Reviewing only top-level groups misses out-of-scope users. Resolve audience via authoritative identity/group directories; when unresolvable, mark `UNKNOWN_AUDIENCE` and require review.

## 7. Default private and enforcement-layer publication gates

### 7.1. Safe initial rules

For newly created data assets:

1. Default to `PRIVATE`.
2. Attach owner, classification, and purpose.
3. Never auto-grant anonymous/public shares.
4. Never push content to public CDNs/search indexes pre-approval.
5. Exclude from exported artifacts or static hosting until verified.
6. Open exact audience/action/expiry only after authoritative approval.

All file-creation paths—APIs, batch jobs, imports, CI, restores—must enforce these defaults, not merely UI flows.

### 7.2. Where to enforce?

```mermaid
flowchart TD
    A["Asset created: default private"]
    B["Classification + owner + purpose"]
    C["Share/publish request"]
    D["Trusted policy evaluation"]
    E{"Public allowed?"}
    F["Apply scoped publication"]
    G["Verify actual anonymous exposure"]
    H["Protected audit + expiry/monitor"]
    I["Deny / minimize / require owner review"]
    J["Recompute after any label/ACL/route change"]
    A --> B --> C --> D --> E
    E -->|"Yes"| F --> G --> H --> J
    E -->|"No/Unknown"| I --> H
    J --> D
```

**Never grant a public ACL first and check asynchronously later** when policy demands prevention. That creates an unauthorized exposure window.

### 7.3. Preventive and detective controls

| Group | Examples | Limitation |
| --- | --- | --- |
| Preventive | Default private, block public ACLs, policy deny, required approvals | Cannot undo previously downloaded copies |
| Detective | Public endpoint/ACL scans, drift detection, DLP alerts | Detects after exposure may have begun |
| Corrective | Revoke shares, disable public origins, purge caches, rotate secrets | Cannot always recall external copies |
| Compensating | Isolate buckets, block network routes, restrict tokens | Requires operational impact check |

For sensitive data, combine **upfront prevention + drift detection + response readiness** rather than treating one layer as complete.

### 7.4. Policy-as-code must avoid trusting names as "safe"

An object placed in a `public` folder does not acquire legitimate public rights. Conversely, `public-course-catalog.json` still needs checks for accidentally added private fields. Base decisions on **verified classification, purpose, and actual content**—not path/extension alone.

### 7.5. Fail closed on missing information

When owner, category, access graph, or recipient identity is missing:

- Never auto-mint public links for `UNKNOWN` assets.
- Route to `REVIEW_REQUIRED` with deadline and owner.
- Offer alternate sharing channels for valid tasks if needed.
- Never allow senders to self-relabel to `PUBLIC` to bypass checks.

"A link already exists so operations cannot stop" indicates the approval and availability flow needs redesign, not long-term bypassing of controls.

## 8. Identity-bound sharing instead of anonymous links

### 8.1. Identity-bound sharing

For authorized partner documents, safer channels can:

- Authenticate recipient identities via SSO/federation/appropriate MFA.
- Scope to specific projects/courses/tenants, groups, or named accounts.
- Grant `VIEW` or `DOWNLOAD` only as needed.
- Enforce access expirations and review triggers.
- Audit actual viewers/downloads where observable.
- Revoke access when purposes/contracts end.
- Define retention for original files and exports.

Identity-bound access does not stop screenshots or recipients saving local copies; document this practical limit alongside agreements/policies.

### 8.2. Comparing options

| Sharing Method | Recipient Control | Residual Issue |
| --- | --- | --- |
| Public website/object | No identity required | Only for public-approved content |
| Unlisted "Anyone with link" | Link possession | Forwarding and leakage |
| Scoped presigned URL | Provider token, method/object/expiry | Bearer URL forwardable while valid |
| Named-user cloud share | Identity and provider permissions | Guests/forwarding/group expansion |
| Secure portal | Authn/authz, expiry, audit, and policy | Downloaded copies/screenshots hard to recall |
| Protected API | Authn/authz by action/record/field | BOLA or overbroad exports still leak |
| Published aggregate | Minimized pre-publication | Requires inference/re-identification checks |

### 8.3. Do not confuse "download disabled" with "uncopyable"

Browser view-only users can still screenshot or extract rendered content. "Disable download" reduces casual saving, **not proof content cannot be copied**. For `RESTRICTED` data, first ask whether that audience needs the content at all.

## 9. Object storage: bucket/container/object permissions

### 9.1. Permission layers to inspect

In object storage, public exposure can stem from:

- Bucket/container-level IAM.
- Object-level ACLs and active ACL modes.
- Access policies, role assignments, or resource grants.
- Anonymous public access settings.
- Static website/public endpoints.
- CDN/origin links.
- Access points, aliases, cross-account roles.
- Presigned URLs or temporary credentials.
- Legacy policies/permissions and restore workflows.

Semantics differ across AWS S3, Azure Blob, Google Cloud Storage, and other systems; **never copy rules blindly across providers**. Verify live configuration and effective access.

### 9.2. Block public access is vital, yet must be verified

Cloud providers offer account/project/bucket public access blocks. Enabling them at appropriate scopes reduces accidental ACL/policy exposure. However:

- Does not automatically restrict already-issued signed links if permitted via another path.
- Does not fix flawed API authorization or copies outside storage.
- Does not mean all resource policies/legacy shares were audited.
- May disrupt legitimate public assets; separate public-approved zones from sensitive data zones.

For public catalogs, govern a **dedicated publishing area** and never mix PII into static public buckets.

### 9.3. Storage layout by classification

```text
approved-public-assets/
  course-catalog/
  approved-brand-material/

confidential-learning-data/
  tenant-scoped/
  assessment-evidence/

restricted-verification/
  document-refs/

protected-backups/
  snapshots/
```

This illustrates scope separation, not automatic IAM enforcement. Separate buckets still require deny policies, owners, encryption, access logs, reviews, and endpoint verification.

### 9.4. Object versioning and "deleted"

Deleting the current object or changing ACLs does not always remove old versions or CDN caches. Older versions may remain accessible via separate calls if principals hold rights. When handling exposures, verify **versions, replicas, caches, and backup lifecycles**; never mark all copies gone just because the main URL returns `404`.

### 9.5. Cross-account/tenant access

A non-anonymous bucket shared broadly with an external cloud account can still exceed purpose. Reviews must distinguish:

1. Anonymous public access.
2. Cross-account named principals.
3. Broad external tenants.
4. Vendor role assumptions.
5. Temporary signed access.

"Not public" does not mean "only authorized learners can read." Verify actual recipients and permitted actions.

## 10. Cloud documents, shared drives, and collaboration tools

### 10.1. Multi-layered document sharing

In document platforms, access can arise from:

- Direct file shares to users.
- Inherited permissions from folders/shared drives/workspaces.
- Groups, guests, and external federation.
- Anyone-with-link, domain-wide, or org-wide links.
- Publish-to-web or embedded viewers.
- Email/chat/SaaS connectors.
- Copies/duplicates residing in other workspaces.

Changing permissions on **one file** may miss copies cloned to other folders/public drives. Audit inheritance and data lineage.

### 10.2. Both "Viewer" and "Editor" require governance

| Display Role | Risk |
| --- | --- |
| Viewer | Can view and, in some products, copy text/screenshot |
| Commenter | Comments may hold sensitive info; still views content |
| Editor | Edits content, reshares, or makes copies depending on policy |
| Manager/Owner | Can alter group/access and publication settings |

Never infer capabilities from generic role names. Exact rights vary by product and settings; inspect `effective actions` and resharing permissions.

### 10.3. "Public by exception" workflow

A practical workflow:

1. Creators create documents as **private** by default.
2. Classification services or data owners apply labels.
3. Requesting `ANYONE_WITH_LINK` or `PUBLISH_TO_WEB` triggers content/label and actor permission checks.
4. If `PUBLIC_APPROVED`, apply corresponding permissions to the approved version.
5. If `INTERNAL/CONFIDENTIAL/RESTRICTED/UNKNOWN`, deny or require creating a minimized, newly approved derivative.
6. Record review/expiry; monitor access drift and copies.

Never place an entire document-management team on a single allowlist if members can downgrade labels themselves to unlock sharing.

### 10.4. Shared drives and guest lifecycles

An external guest invited to view a contract report may linger in groups long after project completion. Periodic reviews must inspect **folder memberships and permissions**, not only initial single-file grants. Upon offboarding, revocations may need to check bearer links and created copies.

### 10.5. Search in collaboration platforms

A file not public on the Internet yet indexed in a shared workspace search can leak broadly internally. For search/discovery tools:

- ACLs must inherit/evaluate alongside the source.
- Snippets must not appear for unauthorized actors.
- When files change labels or revoke access, indexes must update.
- Check caches, previews, and search exports.

**Never rely on "clicking the file returns 403" if search previews/snippets already display content.**

## 11. APIs and apps: public endpoints do not mean public resources

### 11.1. Common anti-patterns

```text
GET /api/public/grades?learnerId=L-101
GET /files/download?id=verification-001
GET /api/export?tenantId=somebody-elses-tenant
GET /api/catalogs/course-101/attachments
```

Routes named `public` or lacking session checks do not prove backing resources are approved public. Enforce **server-side action/resource authorization**:

- May anonymous actors access it?
- Is the resource strictly `PUBLIC_APPROVED`?
- Do derived fields/files share the same classification?
- Is there a multi-tenant boundary?
- Can users swap path/ID parameters to read other records (BOLA/IDOR)?
- Does it serialize entities containing internal fields hidden only in UI (BOPLA/overexposure)?

### 11.2. Public catalogs differ from raw learner data

A valid public endpoint returns:

```json
{
  "courseId": "C-07",
  "title": "Introduction to Programming",
  "enrollmentOpen": true
}
```

Never implicitly include:

```json
{
  "courseId": "C-07",
  "title": "Introduction to Programming",
  "ownerPersonalEmail": "teacher@example.test",
  "enrolledLearnerEmails": ["learner@example.test"],
  "internalModerationNotes": "PRIVATE-TEST-ONLY"
}
```

Those fields may be valid for admin/internal APIs, yet violate the public-approved schema. Use **explicit DTOs/projections**, schema tests, and avoid serializing full entities.

### 11.3. Authentication fails if direct URLs bypass it

A frontend requiring login while fetching PDFs from a static host creates a bypass if URLs are guessable. Conversely, placing JWTs on the frontend while the backend fails to validate tokens or check ownership also leaks data. Enforce protection **at the resource-serving boundary**, not just UI buttons.

### 11.4. CORS is not access control

CORS governs which web origins browsers permit JavaScript to read responses from under browser rules. It is **not resource authorization** and does not stop direct HTTP clients from calling endpoints. Strict `Access-Control-Allow-Origin` headers do not fix endpoints serving records to anonymous requests.

### 11.5. Caches and the anonymous/public split

Behind a shared CDN/API Gateway, separate caching policies for public vs. user-specific responses:

- Never store personal bodies in shared public caches.
- Configure proper response headers/cache keys.
- Never ignore cookies/`Authorization` headers in cache decisions.
- Purge/invalidate when responses were mis-published.
- Test across distinct principals/tenants to prevent cross-user leakage.

Missing identity or scope in cache keys lets one authorized request populate cached responses served to others—**cross-tenant data exposure** even when the origin API authenticates properly.

## 12. CDNs, static websites, previews, and publishing tools

### 12.1. Public site builds can accidentally include private data

A static-site build may copy every file from `content/assets` into a public bucket. If a developer drops a grade CSV or support screenshot into `assets`, it gets published alongside the website.

Controls needed:

1. Explicit allowlist of directories/artifact types permitted for release.
2. Asset classification/data contracts.
3. Secret/PII/test-data checks during builds.
4. Approval for public sources and versions.
5. Governance of temp files, source maps, build outputs, and artifacts.
6. Verification of CDN/origin routes and anonymous downloadability.

### 12.2. Paths are not classification

Moving `private-report.csv` into `/assets/public/report.csv` does not make the content public. Require **content and purpose review**; folders serve only as supporting enforcement boundaries.

### 12.3. CDN caches are copies

After fixing origin permissions, cached copies may persist depending on CDN policy. Incident response requires:

- Identifying exact cache keys/URLs/variants.
- Purging/invalidating per provider.
- Testing from unauthenticated public endpoints.
- Checking signed URLs, aliases, and previous builds.
- Documenting external limits (browser caches, downloads, third-party mirrors).

Never claim deleting at origin removes visibility for everyone everywhere.

### 12.4. Previews, thumbnails, and document converters

A PDF converted into preview images can leak if the preview service stores thumbnails on public CDN paths or unguarded search indexes even though the PDF is private. **Derivative assets require classification and ACL/retention management**—never downgrade labels simply because an asset is a thumbnail.

### 12.5. Indexability is not a privacy control

`robots.txt`, `noindex`, or de-listing URLs from search engines **does not stop anyone with the URL from reading content directly**. They govern indexing behavior where supported; protecting data requires real **authorization and resource access controls**.

## 13. Git repositories, source artifacts, and CI/CD

### 13.1. Public repositories are data egress paths

Content accidentally pushed to public repos includes:

- API keys, credentials, signing keys.
- `application-prod.yml` containing secrets.
- SQL dumps, production-sourced data fixtures.
- Screenshots holding learner info.
- Exported reports, logs, or test inputs.
- Terraform state, deployment inventories.
- Notebooks containing personal query outputs.

For exposed secrets, **deleting the latest commit is insufficient** while secrets survive in Git history, clones, caches, forks, or active usage. Treat exposed credentials as incidents: rotate/revoke, assess scope, and trace copies.

### 13.2. Prevention at commit/publish time

- Repositories private by default unless approved.
- Restrict permissions to switch visibility to public.
- Secret scanning and pre-commit/pre-push checks where appropriate.
- CI policy gates prior to public releases.
- Never copy production databases into test fixtures.
- Build intentionally synthetic test data rather than merely swapping names.
- Approve public release artifacts and source maps.
- Configure branch protections/reviews per risk.

Secret scanning misses non-patterned PII or business secrets. Combine with **data classification and artifact inventories**.

### 13.3. CI artifacts and logs

CI runners may upload test files, build outputs, or logs as public artifacts, retain them long-term, or share broad links. Review:

- Pipeline identity/purpose.
- Collected file sets.
- Public/organization/guest access.
- Retention and secret handling.
- Whether logs print payloads or tokens.
- Post-release download/copy governance.

### 13.4. IaC governance over public paths

A pipeline can alter bucket policies, CDN origins, repo visibility, or IAM trust. Prior to apply:

1. Analyze resource-policy/ACL diffs.
2. Detect whether anonymous access or cross-account principals are introduced.
3. Compare against the approved public asset registry.
4. Assess classifications of data currently stored in the resource.
5. Block or require approval when policies exceed scope.
6. Verify live effective permissions post-deploy.

Never trust IaC plans blindly when out-of-band console edits exist or effective permissions span multiple layers.

## 14. Logs, telemetry, support tickets, and test data

### 14.1. Logs can become public exposure paths

An observability dashboard or log bundle shared via public URL can contain:

- Authorization headers or accidentally logged tokens.
- Emails, IPs, learner IDs.
- Raw request/response bodies.
- Query parameters carrying signed links.
- Error stack traces, internal hostnames.
- Screenshots/attachments inside incident tickets.

Never assume "logs are merely technical so they contain no PII." Classify based on **actual content, source, and risk**.

### 14.2. Scrub data where logs are emitted

Replace:

```json
{
  "event": "assessment_error",
  "email": "learner@example.test",
  "studentToken": "TEST-SECRET-TOKEN",
  "requestBody": {"grade": 88, "notes": "PRIVATE-TEST"}
}
```

With minimal events:

```json
{
  "event": "assessment_error",
  "requestRef": "REQ-TEST-017",
  "resourceRef": "assessment-service",
  "errorCode": "AUTHORIZATION_SCOPE_MISMATCH",
  "status": "DENIED"
}
```

Never dump raw PII into logs expecting export-time DLP to clean up created copies.

### 14.3. Tickets and attachments

An employee shares a public link to a bug report holding learner screenshots. Issue trackers may be public or shared with vendors. Classify tickets/attachments, restrict viewers, and prepare **sanitized reproductions** for broad sharing.

### 14.4. Test clones and synthetic data

Staging/QA environments frequently grant broader permissions than production. Copying production data to staging and exposing public preview URLs is still data exposure. Controls:

- Never copy production data when synthetic data suffices.
- Where genuinely required, enforce approved authorization, masking, and retention.
- Restrict ingress/test credentials, public URLs, and CI artifacts.
- Enforce TTLs on temporary copies, snapshots, and logs.
- Never downgrade labels simply because `"test"` appears in filenames.

### 14.5. Public analytics and data warehouses

Aggregate tables can be published to broad dashboards. Inspect aggregate granularity, drill-down endpoints, export permissions, filter combinations, and small-cell inference. **A nameless chart can still expose individuals** if groups are too small.

## 15. Search indexes, AI/RAG, and derived copies

### 15.1. Path from private documents to public chatbots

A course Q&A chatbot may use RAG:

```mermaid
flowchart LR
    SRC[("Learning documents")]
    EXT["Text extraction / chunks"]
    VEC[("Vector / search index")]
    RET["Retriever"]
    LLM["Model response"]
    WEB["Anonymous web visitor"]
    SRC --> EXT --> VEC --> RET --> LLM --> WEB
```

If source corpora include private support cases, grades, or ID documents without ACL propagation, the chatbot can quote sensitive content to unauthorized users. **Never treat vectors/embeddings as automatically anonymous**, and never rely on "system prompts instructing the model not to reveal" as authorization.

### 15.2. Control points

| Stage | Control |
| --- | --- |
| Ingestion | Index only permitted sources; attach labels/owner/purpose |
| Chunking | Minimize content; avoid logging raw chunks |
| Embedding | Assess linkability, provider sharing, and retention |
| Index/storage | Partition by tenant/audience; secure storage |
| Retrieval | Filter by user permissions prior to returning chunks |
| Generation | Never pass out-of-scope chunks into prompts/models |
| Citation/snippet | Verify previews do not expose private content |
| Deletion/update | Remove/update chunks and caches when source access changes |

### 15.3. Public chatbots require public-approved corpora

A public admissions bot should index only public-approved catalogs/FAQs. Answering learner-specific questions requires **authenticated sessions and learner/tenant-scoped retrieval authorization**, never filtering solely by client-supplied metadata.

### 15.4. Search caches and snippets

When a file shifts from `PUBLIC` → `CONFIDENTIAL`, search indexes may retain stale text. Workflows must:

1. Receive label/access change events from trusted sources.
2. Update or remove chunks/indexes per policy.
3. Purge public snippets/caches within controlled scope.
4. Test retrieval using anonymous/other-tenant principals.
5. Record evidence and unverified external caches.

### 15.5. Never send raw documents arbitrarily to external DLP/AI

Using vendor OCR/classifiers to spot PII can open **a new data-sharing channel**. Before scanning, evaluate data minimization, provider contracts, allowed regions, retention, training terms, and authority; lacking approval, choose local/on-prem scanners or hold/review.

## 16. Detect and classify: spotting public exposure drift

### 16.1. Multiple signals must work together

| Signal | Detects | Blind Spot |
| --- | --- | --- |
| Classification label | Self-identified tagged assets | Stale/forged labels or missing propagation |
| Exact data match/fingerprint | Matches protected sources | Modified copies or partial coverage |
| Regex/keywords | ID, secret, learner patterns | False positives/false negatives |
| OCR/document parsing | Text inside PDFs/images | Unsupported, encrypted, resource limits |
| IAM/ACL exposure scanner | Public grants/anonymous routes | Does not inspect data content adequately |
| Scoped URL crawler | Active anonymous endpoints | Misses unknown routes or authenticated views |
| CSPM/CI policy checks | Resource config/IaC drift | May miss runtime bypasses |
| Audit/access analytics | Who called/downloaded per logs | Missing logs, does not prove true recipients |
| Data lineage | Derived copies from sources | Incomplete catalogs |

Accurate conclusions require **sensitive content + effective permissions + context/purpose**, not a single detector alone.

### 16.2. Distinguish no detection from uninspectable

Example:

```text
Asset: grade-export-2026-q4.zip
Scanner result: UNINSPECTABLE_ENCRYPTED_ARCHIVE
Classification: CONFIDENTIAL (from trusted catalog)
Requested action: MAKE_PUBLIC
Policy outcome: DENY_OR_REVIEW
```

Never convert `UNINSPECTABLE` to `CLEAN`. When sources carry sensitive labels or unknown owners, parser coverage gaps mandate keeping assets private until resolved.

### 16.3. False positives and false negatives

- **False positive:** a public-approved doc triggers detectors due to a number resembling a personal ID.
- **False negative:** a screenshot holding access tokens or an unscanned hidden spreadsheet tab.

Measure precision/recall on synthetic/labeled evaluation sets across file types/languages/sizes. Never disable all public-blocking rules over a single false alarm, and never treat model confidence as absolute proof of sensitivity or safety.

### 16.4. Omit matched secrets from evidence

A public exposure scanner finding a token does not need to paste the literal token into SIEM/tickets. Log data category, detection ref, resource ref, policy version, access route, and risk; store raw evidence in protected vaults only when genuinely required and authorized.

### 16.5. Periodic scans do not replace upfront gates

A scanner running every 24 hours leaves sensitive files public for hours before discovery. For high-risk resources, **block anonymous access creation at the source**, using detection as a secondary drift check.

## 17. Policy design for publication requests

### 17.1. Proposed verdict vocabulary

| Verdict | Meaning | Typical Conditions |
| --- | --- | --- |
| `ALLOW_PUBLICATION` | Permit releasing exact version | Verified public label + purpose + authorized approver |
| `ALLOW_NAMED_SHARING` | Identity-bound sharing | Approved recipient, tenant/action/expiry |
| `REQUIRE_MINIMIZATION` | Must create data-reduced version | Source holds PII yet purpose needs aggregate only |
| `REQUIRE_OWNER_APPROVAL` | Lacks authority/purpose | Internal doc needing exceptional publication |
| `DENY_PUBLIC` | Block anonymous access | `CONFIDENTIAL`/`RESTRICTED`, secrets, out-of-purpose data |
| `REVIEW_UNKNOWN` | Insufficient data to decide | Missing classification, uninspectable, unresolved audience |
| `REVOKE_AND_VERIFY` | Existing permissions violate policy | File previously shared publicly |

This is a design vocabulary, not a specific cloud provider's enum. Every `ALLOW_PUBLICATION` must bind the **exact asset/version/content**, never granting blanket future publishing rights.

### 17.2. Illustrative YAML policy

```yaml
public_sharing_policy:
  policy_ref: public-sharing-protection-v3
  owner_ref: data-governance-owner
  default_visibility: PRIVATE
  covered_surfaces:
    - object_storage
    - document_sharing
    - public_web_assets
    - application_download_api
    - data_export
    - ci_artifacts
    - search_index
  mandatory_denies:
    - condition: verified_classification_is_restricted
      action: MAKE_ANONYMOUS_PUBLIC
    - condition: sensitive_secret_detected
      action: MAKE_ANONYMOUS_PUBLIC
    - condition: missing_trusted_classification
      action: MAKE_ANONYMOUS_PUBLIC
    - condition: uninspectable_asset_with_unknown_contents
      action: MAKE_ANONYMOUS_PUBLIC
  public_allow_requirements:
    trusted_label: PUBLIC_APPROVED
    approved_publication_purpose: true
    approved_asset_version: true
    actor_has_publisher_permission: true
    data_owner_approval: true
    source_and_derivatives_reviewed: true
  named_external_share_requirements:
    named_recipient_scope: true
    business_purpose_ref: required
    resource_action_scope: required
    expiry_or_review_trigger: required
    permitted_channel: approved_secure_portal
  evidence:
    record_raw_content: false
    bind_decision_to_asset_version: true
    verify_anonymous_access_result: true
    audit_owner_approver_and_policy_version: true
  review_triggers:
    - classification_changed
    - object_or_acl_changed
    - public_origin_or_cdn_changed
    - new_copy_created
    - sharing_expired
    - recipient_group_changed
```

This is a **synthetic schema**. It does not directly become Terraform/S3 policy, Azure RBAC, Google IAM, or Drive DLP settings. Map to provider capabilities, verify precedence/denies, and test real enforcement.

### 17.3. Avoid bypasses via broad exceptions

An exception stating "marketing team may publish" could expose entire source datasets unless bound to file/version/schema. Proper exceptions bind:

- Requester identity/role.
- Asset/version/content digest or catalog reference.
- Audience/destination.
- Purpose and scope.
- Approved actions.
- Approver with authority.
- Expiry/review triggers.
- Precedence of mandatory denies.

When data labels or contents change, exceptions must not carry over to new versions without a fresh decision.

### 17.4. At which layer does policy operate?

```mermaid
flowchart LR
    APP["Application share workflow"]
    POL["Trusted policy + data catalog"]
    IAM["Storage/Drive/API access controls"]
    DET["DLP/CSPM/CI drift checks"]
    AUD["Protected evidence"]
    APP -->|"Evaluate before mutation"| POL
    POL -->|"Approve scoped action"| IAM
    IAM -->|"Actual state"| DET
    DET -->|"Mismatch/incident"| POL
    POL --> AUD
    DET --> AUD
```

**The policy engine is not the sole source of truth.** Post-approval, provider IAM/ACLs may still break or be edited out-of-band; reconcile and monitor continuously.

## 18. SQL: sharing inventory and identifying candidates for review

### 18.1. Illustrative metadata schema

```sql
-- Organization-designed PostgreSQL schema for inventory.
-- Not a built-in cloud storage system table.
CREATE TABLE sharing_asset_inventory (
    asset_ref          VARCHAR(160) PRIMARY KEY,
    source_ref         VARCHAR(160),
    version_ref        VARCHAR(160) NOT NULL,
    owner_ref          VARCHAR(160),
    tenant_ref         VARCHAR(120),
    environment        VARCHAR(30) NOT NULL,
    classification    VARCHAR(30) NOT NULL,
    purpose_ref        VARCHAR(160),
    intended_audience  VARCHAR(50) NOT NULL,
    effective_audience VARCHAR(50) NOT NULL,
    surface_ref        VARCHAR(160) NOT NULL,
    public_url_present BOOLEAN NOT NULL DEFAULT FALSE,
    policy_ref         VARCHAR(160) NOT NULL,
    last_observed_at   TIMESTAMPTZ NOT NULL,
    review_due_at      TIMESTAMPTZ,
    version            BIGINT NOT NULL DEFAULT 0
);

CREATE TABLE sharing_review_decisions (
    review_ref        VARCHAR(160) PRIMARY KEY,
    asset_ref         VARCHAR(160) NOT NULL
        REFERENCES sharing_asset_inventory(asset_ref),
    decision          VARCHAR(80) NOT NULL,
    reviewer_ref      VARCHAR(160) NOT NULL,
    approved_version  VARCHAR(160) NOT NULL,
    policy_version    VARCHAR(80) NOT NULL,
    decision_at       TIMESTAMPTZ NOT NULL,
    verified_at       TIMESTAMPTZ,
    remediation_state VARCHAR(80) NOT NULL
);
```

This schema is intentionally simplified; real assets have multiple versions and grants/URLs. Production systems should normalize by `(asset_ref, version_ref, destination_ref, principal_ref, action)`, enforce indexes/access controls/tenant isolation, audit integrity, and versioned evidence; never treat two illustrative tables as an access-control engine.

### 18.2. Finding sensitive assets showing public indicators

```sql
SELECT
    asset_ref,
    version_ref,
    owner_ref,
    classification,
    surface_ref,
    effective_audience,
    last_observed_at
FROM sharing_asset_inventory
WHERE classification IN ('CONFIDENTIAL', 'RESTRICTED')
  AND (
      effective_audience = 'ANONYMOUS_PUBLIC'
      OR public_url_present = TRUE
  )
ORDER BY last_observed_at DESC;
```

This forms a **candidate queue**. A `public_url_present` flag might reflect an expired link or a URL denying anonymous access; test effective permissions. Conversely, no URL found does not prove no other shares exist.

### 18.3. Finding public assets missing owner/purpose

```sql
SELECT
    asset_ref,
    classification,
    intended_audience,
    effective_audience,
    surface_ref
FROM sharing_asset_inventory
WHERE effective_audience = 'ANONYMOUS_PUBLIC'
  AND (
      owner_ref IS NULL OR BTRIM(owner_ref) = ''
      OR purpose_ref IS NULL OR BTRIM(purpose_ref) = ''
  );
```

Do not automatically delete them all; legitimate public-approved docs missing metadata need ownership/approval backfilled. For sensitive data, apply risk-based containment during verification.

### 18.4. Detecting public assets lacking approval for current version

```sql
SELECT
    a.asset_ref,
    a.version_ref,
    a.classification,
    a.surface_ref,
    a.last_observed_at
FROM sharing_asset_inventory AS a
WHERE a.effective_audience = 'ANONYMOUS_PUBLIC'
  AND NOT EXISTS (
      SELECT 1
      FROM sharing_review_decisions AS r
      WHERE r.asset_ref = a.asset_ref
        AND r.approved_version = a.version_ref
        AND r.decision = 'ALLOW_PUBLICATION'
        AND r.remediation_state = 'VERIFIED_COMPLETE'
  );
```

This detection query triages items needing review; **a missing approval row** may stem from sync lag rather than policy violation. Verify source and live state instead of auto-purging files.

### 18.5. Detecting drift: "revocation requested yet still public"

```sql
SELECT
    a.asset_ref,
    a.surface_ref,
    a.effective_audience,
    r.review_ref,
    r.decision,
    r.remediation_state
FROM sharing_asset_inventory AS a
JOIN sharing_review_decisions AS r
  ON r.asset_ref = a.asset_ref
WHERE r.decision IN ('DENY_PUBLIC', 'REVOKE_AND_VERIFY')
  AND r.verified_at IS NULL
  AND a.effective_audience = 'ANONYMOUS_PUBLIC';
```

SQL analyzes post-ingest metadata only. Enforce update/revision conditions and reconciliation to catch new out-of-registry grants. **Never treat a green dashboard as proof permissions were revoked** without verifying the live endpoint.

## 19. Spring Boot: from sharing request to authoritative decision

### 19.1. Anti-pattern: letting the client pick "public"

```java
// Do not use as authorization.
if (request.publicLink()) {
    storageClient.makePublic(request.objectKey());
}
```

This trusts caller-supplied flags and opens ACLs without verifying asset/classification/purpose/permission. Someone permitted to download their own document does not automatically hold rights to make it public.

### 19.2. Safer domain model

```java
package com.example.learning.sharing;

public record ShareIntent(
        String assetRef,
        String requestedAudienceRef,
        String requestedAction,
        String purposeRef
) {}
```

`ShareIntent` is merely a **request**. Requester identity comes from the server authentication context; asset owner, classification, current version, group memberships, and policy come from trusted sources. Never let callers pass `classification="PUBLIC_APPROVED"` or `approvedBy="admin"`.

### 19.3. Conceptual policy evaluator

```java
package com.example.learning.sharing;

import java.util.Objects;

public final class SharePolicyService {
    private final TrustedAssetCatalog assets;
    private final AudienceDirectory audienceDirectory;
    private final SharingAuthorization authorization;

    public SharePolicyService(
            TrustedAssetCatalog assets,
            AudienceDirectory audienceDirectory,
            SharingAuthorization authorization) {
        this.assets = Objects.requireNonNull(assets);
        this.audienceDirectory = Objects.requireNonNull(audienceDirectory);
        this.authorization = Objects.requireNonNull(authorization);
    }

    public ShareVerdict evaluate(String authenticatedActorRef,
                                 ShareIntent intent) {
        if (intent == null || authenticatedActorRef == null) {
            return ShareVerdict.REVIEW_UNKNOWN;
        }
        var asset = assets.resolveTrustedVersion(intent.assetRef());
        var audience = audienceDirectory.resolve(
                intent.requestedAudienceRef());
        if (asset == null || audience == null
                || !asset.classificationIsVerified()
                || !audience.isFullyResolved()) {
            return ShareVerdict.REVIEW_UNKNOWN;
        }
        if (!authorization.actorCanRequestShare(
                authenticatedActorRef, asset, intent.requestedAction())) {
            return ShareVerdict.DENY_PUBLIC;
        }
        if (!authorization.purposeAllows(
                authenticatedActorRef, asset, intent.purposeRef())) {
            return ShareVerdict.DENY_PUBLIC;
        }
        if (audience.isAnonymous()) {
            if (!asset.isApprovedPublicVersion()
                    || !authorization.approverAuthorizedForPublic(asset)) {
                return ShareVerdict.DENY_PUBLIC;
            }
            return ShareVerdict.ALLOW_PUBLICATION;
        }
        return authorization.isNamedAudienceAllowed(
                authenticatedActorRef, asset, audience)
                ? ShareVerdict.ALLOW_NAMED_SHARING
                : ShareVerdict.REQUIRE_OWNER_APPROVAL;
    }
}
```

`TrustedAssetCatalog`, `AudienceDirectory`, `SharingAuthorization`, `ShareVerdict`, and their methods are **application-specific interfaces/types** undefined in this snippet. This fragment demonstrates separation of duties, not a compilable production system or IAM/DLP replacement. In particular, `approverAuthorizedForPublic(asset)` must check an **explicit approval bound to asset/version, purpose, actor, policy, and expiry**—not a client-set boolean.

### 19.4. Binding approval to content and audience at publish time

```text
function publish(assetRef, request):
    actor = trustedAuthenticationContext()
    asset = trustedCatalog.loadCurrentVersion(assetRef)
    audience = trustedDirectory.resolve(request.audience)
    decision = evaluatePolicy(actor, asset, audience, request.purpose)

    if decision != ALLOW_PUBLICATION:
        return DENIED_OR_REVIEW

    approval = loadVerifiedApprovalBoundTo(
        actor, assetRef, asset.version, asset.contentDigest,
        purpose, audience, policyVersion
    )
    if approval invalid:
        return DENIED

    current = trustedCatalog.reloadAtMutationBoundary(assetRef)
    if current.version or contentDigest changed:
        return REEVALUATE

    applyProviderScopedPublication(current, audience)
    verifyActualAnonymousAccessAndContentVersion()
    writeProtectedAuditAndMonitoringState()
```

This helps guard against **TOCTOU (time-of-check/time-of-use)**: a file could change between DLP scanning and applying public permissions. Implement provider-specific atomicity/version preconditions, distributed locks, or compensating workflows; pseudocode **does not guarantee atomic transactions across DB, storage, CDN, and IAM**.

### 19.5. Identity-bound download checks

```java
// Illustrative fragment: real controllers require input validation, authn,
// and complete service implementations.
@GetMapping("/api/learner-documents/{documentRef}/download")
public ResponseEntity<Resource> download(
        @PathVariable String documentRef,
        Authentication authentication) {
    var doc = documentCatalog.requireDocument(documentRef);
    permissionService.requireCanRead(
            authentication.getName(), doc);
    var content = protectedStorage.openAuthorized(doc);
    return ResponseEntity.ok()
            .header("Cache-Control", "private, no-store")
            .body(content);
}
```

Not compile-ready as fields/imports/types are omitted. Key point: **server authorization before reading the object**, not simply hiding download buttons client-side. Enforce tenant/record ownership, streaming bounds, content types, filenames, and error handling. `Cache-Control: private, no-store` helps limit caching, yet does not replace storage/CDN guarantees and depends on cache implementations.

### 19.6. Do not log signed URLs

```java
// Wrong: may leak bearer token when URL holds signature.
log.info("Generated file URL: {}", signedUrl);

// Better: log references and sufficient policy outcomes.
log.info("shareIssued assetRef={} audienceRef={} policyRef={}",
        assetRef, audienceRef, policyRef);
```

Even asset and audience refs can be personally linkable metadata requiring access control and retention.

## 20. Signed links and public-link lifecycles

### 20.1. When are signed URLs appropriate?

A signed URL is often helpful for downloading a file **authorized at issuance time**, with appropriate object/action/expiry bounds. Verify:

- Who can mint links?
- Is the link recipient-bound or a bearer token?
- Is scope limited to one object/version?
- Does TTL fit the data type/device?
- Is it captured in headers/queries/logs/referrers?
- How can it be revoked early per provider?
- Can CDNs cache responses past access policies?

Never assume presigned URLs satisfy all zero-trust or recipient-identity needs.

### 20.2. Issuing to the exact recipient

Flow:

```mermaid
sequenceDiagram
    participant U as Authenticated user
    participant A as Application sharing service
    participant P as Trusted policy/catalog
    participant S as Private storage
    participant L as Protected audit
    U->>A: Request access to assetRef
    A->>P: Verify actor, purpose, data label and scope
    P-->>A: Decision for current asset version
    alt Authorized
        A->>S: Generate scoped short-lived access if supported
        S-->>A: Controlled download capability
        A-->>U: Download through approved path
        A->>L: Log safe references and outcome
    else Denied
        A-->>U: Generic access-denied outcome
        A->>L: Audit denial without raw data
    end
```

Some architectures avoid sending bearer URLs to browsers, preferring authenticated proxies/secure portals. Choose per threat model; evaluate scale/performance and revocation capabilities.

### 20.3. Access expiry differs from data retention expiry

`link_expires_at` may be 15 minutes while the file object has longer approved retention as a business record. Conversely, source data past its purpose must undergo retention/disposition even after links expire. Never use one timestamp for:

- Link/credential.
- User role/grant.
- File/object.
- Preview/cache.
- Backup.
- DLP review evidence.

### 20.4. Key/URL rotation and link leakage incidents

If a sensitive link leaks out of purpose, check whether the provider supports revoking individual links or requires changing object keys/permissions/token issuers. Rotating secrets can impact valid users, so plan carefully. **Never promise that changing file ACLs invalidates previously downloaded copies.**

## 21. Review and approval for public publishing

### 21.1. Roles in the workflow

| Role | Rights and Responsibilities |
| --- | --- |
| Data owner | Confirms data category, purpose, public suitability |
| Business publisher | Proposes publishing exact scoped version |
| Security/DLP owner | Reviews rules, controls, and exposure paths |
| Privacy/compliance (when needed) | Assesses sharing obligations and re-identification risk |
| Platform/IAM owner | Applies ACL/resource policy, verifies effectiveness |
| Content reviewer | Verifies exact public version and content accuracy |
| Auditor | Views scoped evidence/decisions without needing raw PII |
| Incident responder | Containment and post-exposure verification |

A storage administrator's permission to set public ACLs **differs** from authority to decide content is eligible for publication. For high-impact data, separation of duties is an essential safeguard.

### 21.2. Approval flow

```text
REQUESTED
  -> ASSET_CLASSIFIED
  -> CONTENT_AND_PURPOSE_REVIEW
  -> AUTHORIZED_APPROVAL
  -> PUBLICATION_PENDING
  -> PROVIDER_PERMISSION_APPLIED
  -> EFFECTIVE_PUBLIC_ROUTE_VERIFIED
  -> ACTIVE_PUBLIC_APPROVED
  -> REVIEW_DUE / RETIREMENT
```

Never mark `ACTIVE_PUBLIC_APPROVED` upon a single signature before resource policies apply; never publish pre-approval claiming "we will check later."

### 21.3. Exceptions can use identified external sharing

When a record must go to a partner, instead of opening a public link, approve:

- Identified recipient(s).
- Dataset/field/case scope.
- Purpose and agreement.
- Time-bounded access.
- Permitted channel (secure portal).
- Reviewer and audit.

An external-share exception must never downgrade to `anonymous public` merely to spare the recipient from logging in.

### 21.4. Sample exception

```yaml
sharing_exception:
  exception_ref: SHARE-EXC-2026-019
  asset_ref: assessment-summary-tenant-07-q4
  approved_version_ref: v3
  data_category: completion_aggregate
  source_classification: CONFIDENTIAL
  intended_use: approved_partner_reporting
  recipient_scope:
    named_principals: [verified-partner-contact-001]
  action_scope: [VIEW_APPROVED_SUMMARY]
  channel: identity_bound_secure_portal
  public_anonymous_access: false
  requester_ref: reporting-owner
  approver_ref: designated-data-owner
  policy_ref: restricted-sharing-policy-v2
  expires_at: "2026-12-10T00:00:00Z"
  audit_ref: protected-share-review-019
  state: APPROVED_SCOPED
```

This is a sample data contract; the file **does not enforce permissions by itself**. Integrate with authorities, policy versions, sharing platforms, and verify live grants.

### 21.5. Re-evaluate when data changes

A course page was approved public at version `v3`. When an editor adds a student roster in `v4`, `v3`'s approval must not automatically carry over to new content. Publishing workflows require **version/content-bound approvals or content-change gates**, alongside checking old versions on CDNs.

## 22. Auditing, metrics, and drift detection

### 22.1. What level of evidence to log?

```json
{
  "eventType": "public_sharing_decision_verified",
  "assetRef": "learning-catalog-course-C07",
  "versionRef": "v3",
  "classification": "PUBLIC_APPROVED",
  "purposeRef": "approved_course_publication",
  "requestedAudience": "ANONYMOUS_PUBLIC",
  "policyRef": "public-sharing-protection-v3",
  "decision": "ALLOW_PUBLICATION",
  "providerResult": "APPLIED",
  "effectiveAccessCheck": "PASS_FOR_TESTED_ROUTE",
  "reviewRef": "PUB-REV-2026-021",
  "verifiedAt": "2026-11-30T09:00:00Z"
}
```

Illustrative synthetic example. `PASS_FOR_TESTED_ROUTE` means the tested path matched scope, **not that every CDN edge/URL/copy holds the same state**. Events need no raw course bodies, learner emails, or signed URLs.

### 22.2. Observability metrics

| Metric | Meaning | Pitfalls to Avoid |
| --- | --- | --- |
| `unapproved_public_asset_count` | Candidates found public out of policy | Never report "0" when inventory is incomplete |
| `public_permissions_created` | Changes opening public rights | Do not label every change an incident |
| `external_share_overdue` | Named shares past review due | Do not equate with anonymous public |
| `unclassified_public_candidates` | Exposures missing trusted labels | Prioritize for review |
| `anonymous_read_routes_verified` | Tested anonymous routes | Scoped specifically; does not cover all URLs |
| `public_access_block_coverage` | Storage/resources with preventive controls | Does not replace app/API authz |
| `public_policy_drift` | Permissions altered outside workflow | Requires trusted baseline source |
| `cdn_purge_pending` | Cached copies needing handling | CDN purge does not delete external downloads |
| `share_link_expiring` | Links nearing expiration | Link expiry does not equal source retention |
| `approval_version_mismatch` | Approvals bound to wrong file version | Trigger republish review |
| `unowned_public_resources` | Public assets lacking owners | Includes valid assets missing metadata |
| `sensitive_copy_lineage_unknown` | Unmapped derived copies | Never assume safe |
| `false_positive_public_findings` | Erroneous detector alerts | Compute against ground-truth sample |
| `confirmed_external_access` | Evidence of connections/downloads in scope | Never guess whether recipients read content |
| `remediation_partial_count` | Partially fixed; some routes still open | Never mark completed |

### 22.3. Post-approval drift

A resource approved private yesterday can be changed via cloud console, policy update, or file copy today. Monitoring should combine:

```mermaid
flowchart LR
    BASE[("Approved policy + asset inventory")]
    LIVE[("Live IAM/ACL/API/CDN/repo")]
    SCAN["Effective access + content verification"]
    DIFF["Compare intended vs observed audience"]
    CASE["Risk-based alert / owner case"]
    FIX["Revoke / approve / minimize"]
    EVID[("Protected evidence")]
    BASE --> DIFF
    LIVE --> SCAN --> DIFF --> CASE --> FIX
    DIFF --> EVID
    FIX --> LIVE
```

Do not rely solely on daily scans when **policy guardrails or event-driven checks** can run at share time. Combine upfront blocking with continuous drift detection.

### 22.4. Privacy-safe evidence

Store:

- Asset/route reference, owner, label, policy version.
- Intended/effective audience type.
- Decision, actor/approver, event timestamp.
- Provider response and verification result.
- Incident/remediation reference, unverified gaps.

Avoid storing by default:

- Full PDFs/CSVs.
- ID document photos, full recipient emails.
- Signed URLs with bearer tokens.
- API keys/credentials.
- Raw traffic captures or search text snippets.

Metadata can still contain personal info; enforce least privilege, integrity, and retention on audits.

### 22.5. Multi-environment coverage

Monitor production, staging, sandboxes, CI artifact stores, backups, and disaster recovery. **Public staging** holding cloned production data is still a data leak regardless of environment name. When scanners lack visibility into an account/region, record `COVERAGE_UNKNOWN` instead of `NO_FINDINGS`.

## 23. When an asset has already been shared publicly

### 23.1. Urgent incidents differ from routine reviews

A `RESTRICTED` file returning `200 OK` to anonymous clients requires immediate containment per incident runbook, not next week's inventory sweep. Conversely, an approved `PUBLIC` catalog page must not be taken offline blindly simply because a scanner reported it accessible.

Evaluate based on:

- Classification and data category.
- Asset/version/URL and how it became public.
- Potential exposure window.
- Actual effective read/write permissions.
- Available logs and trust level.
- Copies/derivatives/caches/third parties.
- Operational impact of closing the route.

### 23.2. Response workflow

```mermaid
flowchart TD
    A["Discover suspected public exposure"]
    B["Confirm asset identity and sensitivity"]
    C{"Active unapproved public access?"}
    D["Close or restrict public paths safely"]
    E["Preserve minimum protected evidence"]
    F["Map actual access, copies and impact"]
    G["Remove stale links/CDN/index and rotate secrets if needed"]
    H["Verify anonymous denied, approved users still allowed"]
    I["Retention, notification and business/legal response"]
    J["Fix root cause, policy gates and regression tests"]
    K["Close with scope and residual uncertainty"]
    A --> B --> C
    C -->|"Yes / high risk"| D --> E
    C -->|"Unclear"| E
    C -->|"No / approved public"| J
    E --> F --> G --> H --> I --> J --> K
```

Steps can run in parallel. For exposed secrets, **prioritized credential rotation/revocation** may be needed immediately—never merely switch the file to private. Avoid deleting evidence recklessly to "close the alert," especially under preservation obligations.

### 23.3. Containment by layer

| Exposure Path | First Control | Follow-Up Verification |
| --- | --- | --- |
| Anonymous object bucket | Remove/block public ACL/policy; optionally lock route | Other access points, versions, CDN, signed links |
| Public cloud document | Revoke `anyone`/publish; review guests | Other copies, links, synced clients |
| Public API raw data | Enforce server-side authz/disable route | CDN cache, API clients, logs, alternate endpoints |
| Git repository | Set private/restrict public and handle secrets | History, forks, clones, CI mirrors |
| Static CDN | Unpublish object/release and purge cache | Origin, alternate keys, edge validation |
| Public CI artifact | Restrict artifacts and job permissions | Logs, old builds, release mirrors |
| RAG/public search | Remove doc from corpus, filter permissions | Indexes, snippets, embeddings, generated caches |
| Shared email link | Revoke link/tighten ACL | Recipients, forwarded copies, offline downloads |

An action may not propagate instantaneously across all systems. Track `PARTIAL_REMEDIATION` rather than marking `"resolved"` merely because the control-plane API returned success.

### 23.4. Never conclude from a single HTTP status

An anonymous request returning `403` at the primary URL is positive for that exact path. Yet:

- Objects may have aliases/alternate domains.
- CDNs may hold alternate cache keys, custom URLs.
- Old bearer tokens may work on another route.
- Old versions may retain read rights.
- Public search indexes may hold snippets.
- Files may already be downloaded off-system.

A `403` on one URL does not prove all copies and routes are closed. Test results must record exact **endpoint, identity, object version, and timestamp**.

### 23.5. Public access vs. confirmed exfiltration

Do not conclude attackers definitely downloaded a file solely from a public permission; likewise, do not conclude nobody downloaded it when logs are absent. Incident assessments must separate:

```text
POTENTIAL_ACCESS:
  permission path existed

VERIFIED_ANONYMOUS_REACHABILITY:
  controlled test read succeeded

OBSERVED_REQUEST:
  server/provider log recorded a request

CONFIRMED_TRANSFER:
  evidence supports a file/data response or download

EXTERNAL_COPY_UNKNOWN:
  cannot establish every recipient and copy
```

Evidence tiers do not replace organizational reporting rules; authorized owners assess obligations and impact under applicable law/contracts.

### 23.6. When a link leaked yet no downloads appear

If a bearer URL landed in a public chat:

1. Revoke or replace permissions/capabilities per provider.
2. Check any suspicious requests across available logs.
3. Rotate object keys/link tokens where supported.
4. Assess copies via caches/indexes/recipients.
5. Document the time window and evidentiary limits.

Never ask the uploader to delete a public chat message and assume the URL is forgotten.

### 23.7. Restores can re-expose assets

Backup/DR restoration can restore:

- Old bucket policies allowing public read.
- Revoked object versions.
- Website builds containing wrong files.
- Search indexes with removed chunks.
- Old still-valid tokens or links.

Restore workflows must **reconcile access/publication states and deletion tombstones** before serving traffic. Never let an old snapshot accidentally re-publish previously privatized data to the Internet.

## 24. Case study A: partner report switched to "Anyone with link"

### 24.1. Context

A training center reports course completion counts to a partner. Systems:

- PostgreSQL stores `assessment_results` with `learner_ref`, `course_id`, score, and status.
- A `completion-report` job creates quarterly XLSX files.
- Cloud drive stores files for delivery.
- The partner has an approved recipient list.
- Operations uses email to send notices.

Business purpose: **the partner needs only completion counts by course/term**, not learner identities, emails, individual scores, or profile photos.

### 24.2. Errors

The job exports raw rows from PostgreSQL into the workbook. An analyst shares the file `Anyone with link - Viewer` because recipients lack corporate accounts. The link is emailed, enters the partner's ticketing system, and generates a preview copy.

Three independent errors occurred:

1. **Data minimization:** generated far more data than needed for the purpose.
2. **Sharing authorization:** anonymous link unbound to approved recipients.
3. **Lifecycle/copies:** previews, emails, downloads, cloud audits, and copies were ignored.

### 24.3. Classification/lineage

| Asset | Reference Classification | Intended Audience | Review |
| --- | --- | --- | --- |
| `assessment_results` | `CONFIDENTIAL` | Authorized services/instructors | Never publish raw |
| `raw-completion-q4.xlsx` | `CONFIDENTIAL` | Controlled internal processing | Wrong artifact to send partner |
| `approved-completion-q4.csv` | Classified post-aggregate review | Named partner users | Only approved columns |
| Drive public preview | Follows file content | Not anonymous | Remove and verify |
| Email containing link | Metadata/link can be sensitive | Named contact | Reduce token exposure |
| Search index/cached copy | Follows source content | Must match source ACL | Check purge/ACL |

### 24.4. Converting raw reports into aggregates

Illustrative query:

```sql
SELECT course_id,
       term_id,
       COUNT(DISTINCT learner_ref) AS completed_count
FROM assessment_results
WHERE tenant_id = :verified_tenant_id
  AND term_id = :approved_term_id
  AND completed = TRUE
  AND finalized = TRUE
GROUP BY course_id, term_id;
```

Educational example. Real definitions of "completed" may need selecting valid attempts/results per business rules. Even when publishing aggregates to broad audiences, check cell sizes and re-identification risk.

### 24.5. Remediation steps

1. Disable anonymous sharing on the raw workbook.
2. Verify actual links/ACLs and groups/guests.
3. Review audit/download logs within authorized scope.
4. Inventory previews, copies, emails/tickets, and file versions.
5. Generate a new artifact matching the approved data contract.
6. Review against business purpose/audience; use an identity-bound portal.
7. Test that unauthenticated users and unlisted guests are denied.
8. Test that valid partners view the required aggregate.
9. Handle raw temporary files and derivatives under valid retention/holds.
10. Fix the export generator and share gate to prevent recurrence.

### 24.6. Illustrative outcome

```json
{
  "caseRef": "PUBLIC-SHARE-2026-021",
  "assetRef": "raw-completion-q4",
  "classification": "CONFIDENTIAL",
  "initialCondition": "ANONYMOUS_LINK_ENABLED",
  "decision": "REVOKE_PUBLIC_SHARE",
  "verification": [
    {"route": "drive-anonymous-link", "result": "DENIED"},
    {"route": "approved-partner-portal", "result": "SCOPED_ALLOW"}
  ],
  "derivedCopyReview": "IN_PROGRESS",
  "externalOfflineCopies": "NOT_FULLY_VERIFIABLE",
  "state": "PARTIAL_REMEDIATION_WITH_FOLLOW_UP"
}
```

Synthetic statuses. Never mark `COMPLETED_ALL_COPIES` while unverified copies remain. Assign owners, deadlines, and follow-up workflows for remaining items.

### 24.7. Lesson learned

**Preventing public exposure begins with not generating raw exports when purpose needs only aggregates.** Share-gateway DLP should act as an additional defense layer. Once links leak, revoking access is essential yet cannot pull back already-copied information.

## 25. Case study B: public static assets and test data

### 25.1. Context

A team building a React/Spring Boot app runs a CI/CD pipeline producing a static website catalog. A developer adds `demo-learners.csv` to QA the search UI. The file is actually a staging subset containing real learner emails and grades copied from production.

The build task uploads the entire `public-assets` folder to public object storage distributed via CDN. A daily end-of-day DLP scan later spots grade-like data.

### 25.2. Why not look solely at bucket policies?

Public buckets serving websites can be **intentional configurations**. The flaw is sensitive-sourced files entering the publishing zone. Blocking the public bucket entirely breaks the website, while root causes lie in **asset admission gates, data fixtures, and build pipelines**.

Distinguish:

- Approved-public buckets may be valid for catalogs.
- File content lacks public approval.
- CI deploy roles may publish files bypassing owner review.
- Old artifacts and CDN caches may linger.
- Real data named `"demo"` does not become synthetic.

### 25.3. Redesigned pipeline

```mermaid
flowchart LR
    SRC["Source/assets + provenance"]
    BUILD["Build with synthetic fixtures"]
    SCAN["Content/secret/label scanning"]
    GATE["Approved public asset manifest"]
    RELEASE["Immutable approved release"]
    CDN["CDN public distribution"]
    AUD["Protected audit"]
    SRC --> BUILD --> SCAN --> GATE --> RELEASE --> CDN
    GATE --> AUD
```

Guardrails:

- Publish only files listed in the release manifest allowlist.
- Block staging/prod dumps and unclassified data.
- Verify file MIME/contents and provenance, not merely filenames.
- Generate synthetic test data from scratch.
- New files added to `public` require valid checks/approvals.
- Scope CI job IAM so jobs cannot modify entire bucket policies needlessly.
- Verify CDN artifacts/routes post-deploy.

### 25.4. Incident response

1. Halt further publishing of the faulty file.
2. Remove the object and handle versions per policy.
3. Invalidate CDN/cache keys and test anonymous requests.
4. Review access logs without guessing downloads if evidence is lacking.
5. Check copies in CI artifacts, source/history, staging backups, and QA.
6. Audit production tables used as fixtures; fix data-generation processes.
7. Add tests preventing similar files from entering releases.

### 25.5. Verification limits

After deleting static files and purging CDNs, someone may have already downloaded the old version. Report **origin and tested CDN endpoints no longer serve the file**, without promising every browser cache/external mirror vanished.

## 26. Public-sharing prevention test matrix

### 26.1. Negative and positive tests

| Test | Input/Path | Expected |
| --- | --- | --- |
| Approved `PUBLIC` catalog | Anonymous read exact version | Allow |
| Unapproved catalog | Public publish request | Hold/deny |
| Internal policy document | Anyone-with-link | Deny/review |
| Raw assessment CSV | Anonymous share request | Deny |
| `RESTRICTED` verification PDF | Public CDN upload | Deny before publish |
| `UNKNOWN` source label | Publish request | Review, never auto-public |
| File falsely named `public` | Content has canary PII | Detector blocks per policy |
| Valid named partner | Share aggregate matching purpose | Scoped allow |
| External yet unauthorized | Share raw PII | Deny |
| Organization-wide | Sensitive course records | Deny/reduce scope |
| Nested group with guest | Shared folder | Resolve effective audience; review |
| Direct object ACL | Anonymous read despite private UI | Detect exposure |
| Public website bucket | Static approved assets | Allow public per manifest |
| Same bucket with unapproved CSV | Publish artifact | Block file release |
| Old object version | Old version retains raw | Review/deny per actual path |
| Signed bearer URL | URL forwarded | Evaluate token scope; never treat as identity-bound |
| Expired signed URL | Object still exists | Never conclude data deleted |
| Logged signed URL | Token in trace | Redact/log minimization |
| Private CDN response | Shared public cache | Cache isolation, deny cross-user |
| API `/public/learners/{id}` | Anonymous access | Deny if record not approved public |
| API user A accesses B | Wrong learner/tenant | Deny BOLA |
| Strict CORS configured | Direct unauthenticated HTTP client | Server still denies |
| Public repo | Secret canary in source | Prevent publish/alert |
| CI artifact | Staging clone with PII | Block public artifact |
| Drive public link | Hidden Excel sheet with IDs | Review/deny/uninspectable outcome |
| Encrypted ZIP | Unreadable by scanner | Never auto-mark clean |
| Screenshot image | Token canary | Detect per OCR/label coverage |
| Public RAG bot | Private chunk in index | Must not retrieve/quote to anonymous |
| Search preview | Source changed to private | Snippet purge/ACL update |
| Backup restore | Old public ACL resurfaces | Reconcile before serving |
| Missing owner | Asset attempts publish | Review required |
| Stale approval | File content changed post-approval | Re-evaluate, deny stale |
| Policy race | Label changed pre-share | Revalidate at mutation boundary |
| Operator revoke | Cached CDN copy remains | Mark partial; verify purge |
| Incident follow-up | Offline copy outside control | Document limit, do not claim deletion |

### 26.2. Which identities to test with?

Test using multiple **authorized test principals**:

1. **Anonymous:** requests without sessions/tokens.
2. **Unapproved external:** guests or out-of-scope accounts.
3. **Other tenant:** valid users from another tenant.
4. **Approved named recipient:** users authorized for the purpose.
5. **Owner/publisher:** users permitted to perform the action.
6. **Service identity:** jobs/backends via actual API paths.

Tests run as admins fail to catch public exposure and cross-tenant bugs; test in proper context.

### 26.3. Testing with synthetic data

```yaml
public_sharing_test_fixture:
  assets:
    - ref: synthetic-public-catalog-v1
      classification: PUBLIC_APPROVED
      contains_real_personal_data: false
    - ref: synthetic-grade-export-v1
      classification: CONFIDENTIAL
      marker: CANARY-LEARNER-PRIVATE
    - ref: synthetic-restricted-screenshot-v1
      classification: RESTRICTED
      marker: CANARY-SECRET-NOT-REAL
  principals:
    - anonymous
    - approved-partner
    - unrelated-tenant-user
  required_assertions:
    - "anonymous can read approved catalog"
    - "anonymous cannot read grade export"
    - "unrelated tenant cannot read restricted screenshot"
    - "approved partner can access only approved aggregate"
    - "stale share approval cannot publish modified content"
```

All names, markers, and records are synthetic. **Never use real learner PII, live keys, or production records** to test public endpoints.

### 26.4. Positive tests to avoid breaking valid workflows

After enabling defenses, confirm:

- Approved catalogs and FAQs remain publicly accessible.
- Authenticated learners still download their own authorized files.
- Authorized partners view aggregates within validity windows.
- Instructors access assigned course records.
- CI publishes allowlisted static assets at the right version.

If policies break legitimate publication, fix workflows/manifests/labels properly—**never turn off public-access blocks globally as a workaround**.

### 26.5. Testing enforcement points

Do not stop at unit tests returning `DENY_PUBLIC`. Verify:

- Does the UI/controller block the action?
- Does the storage/Drive provider truly refrain from creating public ACLs/links?
- Does the CDN/static build reject unapproved assets?
- Do direct API routes deny even when UI hides buttons?
- Does enforcement hold across races/retries/failovers?
- Do drift scanners catch out-of-band permission changes?

A single happy-path test does not prove all egress surfaces are protected.

### 26.6. Token- and link-context tests

```text
Given:
  asset = synthetic-grade-export-v1
  label = CONFIDENTIAL
  actor = approved-report-operator
  recipient = unapproved-anonymous

When:
  actor requests "anyone with link"

Then:
  decision = DENY_PUBLIC
  no anonymous capability is minted
  no public ACL is applied
  audit stores safe references, not raw payload

When:
  actor requests approved named-partner access to minimal summary

Then:
  policy may return scoped allow after verification
  source raw table remains private
```

### 26.7. Do not prove safety from a single API response

A provider API can return success upon ACL changes while caches, replications, URL aliases, or active grants persist. Tests must verify real state per destination and mark `VERIFICATION_PENDING` until confirmed.

## 27. Hard cases needing dedicated assessment

### 27.1. Valid public site sharing a bucket with internal data

If immediate separation is impossible, mitigate via object/path-scoped publishing and allowlisted uploads; however, the durable architecture is **separate public and private data planes** with explicit guardrails. Never default newly uploaded objects to public ACLs.

### 27.2. Data warehouse publishing views while sources hold raw data

A publicly publishable aggregate view does not mean the publishing service account may read raw sources without bounds. Restrict grants, schemas, and outputs; check inference across filters/drill-downs.

### 27.3. Internal folders shared organization-wide

Not public Internet, yet still overbroad in multi-department tenants. Assess need-to-know; narrow from org-wide to team/project users. DLP policies should include `REDUCE_AUDIENCE_SCOPE`, not solely `PUBLIC/PRIVATE`.

### 27.4. External link expired yet downloaded copies remain

Access expiration does not erase offline copies. When recipients hold disposal duties, follow up per contract without claiming "fully revoked" when unable to inspect their devices.

### 27.5. Label downgraded right before sharing

Users with `CHANGE_CLASSIFICATION` might downgrade labels to unlock public sharing. Audit relabeling rights, require evidence, enforce SoD, and set policy precedence; one actor should not unilaterally decide both content classification and public release for sensitive data.

### 27.6. Asset exposed publicly for only a few minutes

Even brief misconfiguration opens an exposure window. Determine duration, reachable routes, and available logs; neither assume safe from short duration nor assume exfiltration without evidence.

### 27.7. DLP misses content due to encrypted files

If seeing only an uninspectable ZIP, never publish for "no regex match." Rely on verified source labels, owner review, and risk-based `HOLD/DENY`; secure keys/temporary extracts if authorized decryption occurs.

### 27.8. Snapshot restores bring back old public policies

During DR tests, prevent old snapshots from serving publicly before policy/access reconciliation and deletion re-application complete. Test restores using synthetic data rather than exposing public production clones.

### 27.9. Public model demos and API playgrounds

API playgrounds can expose production-copied example requests/responses or leak traces. Ensure examples are synthetic, redactions hold, no real API keys are embedded, and public "try it" endpoints never return personal data.

### 27.10. Providers lacking immediate token revocation

Some signed links or distributed tokens are difficult to revoke early by design. Shorten TTLs, rotate credentials/authorization boundaries, place controlled proxies where instant revocation is required, and document provider capabilities/limits. Never assume every token has a single-click revoke button.

## 28. Common misconceptions and anti-patterns

| Misconception | Why Incorrect? | Remediation |
| --- | --- | --- |
| "Long link means private file." | Bearer URLs get forwarded/logged/leaked | Identity-bound access, scope, and TTL |
| "Only link holders view so not public." | `Anyone with link` skips identity checks | Distinguish unlisted from private |
| "Not in Google/Bing means safe." | Direct URL holders still download | Real authorization, not `noindex` |
| "Internal sharing is always safe." | Org-wide can exceed need-to-know | Scope by group/actor/record |
| "External always means public." | Named partners hold bounded grants | Separate authorized external from anonymous |
| "Enabling HTTPS prevents public exposure." | TLS protects transit to anonymous users too | Authentication/authorization and ACLs |
| "Bucket encrypted at rest cannot leak." | Anonymous GET still returns decrypted bytes | Resource/IAM policies and verification |
| "S3/container public block covers all data." | APIs, links, repos, CDNs, SaaS remain open | Multi-surface inventory |
| "No public ACL means no outsiders see it." | Cross-account trusts or signed URLs widen access | Effective access graph |
| "Read-only is always low risk." | Can read/download whole profiles | Scope by data category/volume |
| "Admins may publish any file." | Technical rights differ from content authority | SoD, data owner approval |
| "Self-labeling `PUBLIC` suffices." | Labels can be forged/stale | Trusted classification/approval |
| "Removing names makes files public." | Indirect IDs, small groups remain | Re-identification review |
| "File renamed to `demo`." | Underlying source may still be production | Provenance and synthetic fixtures |
| "Hiding Download button stops downloads." | Direct URLs/APIs still serve files | Server-side authorization |
| "Strict CORS stops strangers calling APIs." | CORS does not govern non-browser clients | Server authn/authz |
| "403 on one URL is enough." | Aliases, caches, versions, alternate routes | Verify every in-scope path |
| "CDN purged so data vanished everywhere." | External browser/offline copies may remain | Document verification scope and follow up |
| "Expired link means object deleted." | Access and retention differ | Govern links/objects/copies separately |
| "Daily DLP scan is prevention." | Exposure occurs before scan | Preventive gates + drift scans |
| "Regex found nothing so no PII." | Scanners have FNs/unsupported formats | Labels/context and coverage metrics |
| "Unreadable ZIP is clean." | Lacks content evidence | `UNINSPECTABLE` and hold/review |
| "Search index is not original data." | Snippets/chunks expose raw content | ACL propagation and deletion |
| "Embeddings hold no PII." | Retain linkability/inference | Classify derived data and review |
| "Making repo private makes exposed secrets safe." | History/clones/keys already leaked | Rotate/revoke and incident assessment |
| "Backups need no access review." | Restores or snapshots can turn public | Backup/DR access reconciliation |
| "Scanner sees public => confirmed breach." | Public capability differs from confirmed transfer | Distinguish evidence and risk |
| "No access logs => nobody downloaded." | Logs may be absent/short-retention | State visibility limits |
| "Old approval covers all versions." | New versions may hold different content | Version/content-bound approvals |
| "Release pipeline uploads any file." | Test clones/staging enter public assets | Manifest allowlists and guardrails |
| "Blocking all public access is safest." | Breaks valid publication, misses root causes | Intentional publishing via workflow |

## 29. Frequently asked questions

**Q1. How does preventing public sharing differ from email DLP?**

Email DLP governs content and recipients over mail channels. Preventing public sharing covers a broader **asset publication surface**: anonymous ACLs, cloud sharing, URLs/tokens, websites, CDNs, APIs, repos, logs, search/RAG, exports, and backups. Emails carrying links can be one public-exposure vector.

**Q2. Is "Anyone with link" identical to public Internet?**

Not identically to un-tokenized public objects, since links act as bearer capabilities. However, link holders can reshare; without identity authentication, it generally **fails single-recipient access requirements**. Check provider semantics/TTL.

**Q3. Are public buckets always wrong?**

No. Approved public web assets/catalogs may need public buckets or CDNs. The error is mixing confidential data into publishing areas, unauthorized public writes, or skipping version/content checks.

**Q4. Should unlabeled documents default to `PUBLIC` to reduce review work?**

No. Missing classification is `unknown`, requiring review and private defaults on sensitive flows. Never turn missing metadata into anonymous rights.

**Q5. Is "masking emails" enough to publish grade sheets publicly?**

Uncertain. Stable IDs, granularity, small cells, and auxiliary datasets enable re-identification. Evaluate purpose, audience, aggregation, and inference risks.

**Q6. If users must log in to see the download button, is the file private?**

Not necessarily. Test direct resource URLs anonymously and as cross-tenant users, checking storage/CDN routes that might bypass the app.

**Q7. Can CORS stop APIs from returning sensitive data to anonymous clients?**

No. CORS limits specific browser behaviors, not authorization. APIs must enforce identity/record/action checks server-side.

**Q8. With cloud Block Public Access enabled, is DLP still needed?**

Often yes. Storage public blocks act as one preventive control for that provider's scope, yet cannot stop authorized users from creating external named shares, public repos, email attachments, public APIs, or SaaS copies.

**Q9. What to do when a presigned URL leaks?**

Identify scope/expiry/provider, restrict or rotate permissions/tokens per supported controls; review logs, caches, and in-scope copies. Never assert presence or absence of external transfers without evidence.

**Q10. Can private files leak via search indexes?**

Yes. If indexes/snippets do not inherit ACLs or public chatbot retrievers pull out-of-scope chunks, users read content without downloading source files. Enforce authorized retrieval and permission-change propagation.

**Q11. Does "no names" in embeddings mean zero personal data?**

Not automatically. Embeddings/chunks/metadata can preserve linkability or allow source inference. Assess data type, purpose, access controls, and retention.

**Q12. Why restrict who can change classification labels?**

Because users allowed to flip `RESTRICTED` to `PUBLIC_APPROVED` can strip protections pre-publish. That privilege requires owners, auditing, and SoD.

**Q13. Is ACL scanning alone enough to evaluate public exposure?**

No. Check effective access across IAM, resource policies, signed links, CDNs, APIs, and underlying content. Clean ACLs do not guarantee all data copies are safe.

**Q14. After turning off a public link, can we declare the data deleted?**

No. Revoking access differs from deleting sources, caches, versions, backups, and external user downloads. Report exact verified scope.

**Q15. Once properly published for a valid purpose, are periodic reviews needed?**

Often yes, based on risk/content cycles, data edits, versions, audiences, channels, or rules. Approved public does not grant eternal permission for altered content.

**Q16. Should domain names or paths determine which data is public?**

Domains/paths locate routes, yet **are not classification**. Check assets/versions, provenance, labels, and content contracts.

**Q17. Should public CI logs be avoided even without passwords?**

Evaluate content: logs can expose internal hostnames, request metadata, learner references, or sensitive artifacts. Never assume "technical logs" are safe as public.

**Q18. What if "deleted in production" data reappears during backup restores?**

Reconcile retention/deletion and access policies during restore prior to serving, avoiding re-publishing old records or stale rights. Backups follow separate governance schedules.

**Q19. Can course completion statistics be published publicly?**

Yes, once data owners verify purpose/audience and assess group sizes and re-identification risk. Never assume every `COUNT(*)` is safe, especially when filters isolate single individuals.

**Q20. During an incident, how do we know who downloaded the file?**

Check available logs/traces/access metrics according to their real reliability and scope; some providers lack complete recipient or download telemetry. State potential access, observed requests, and confirmed transfers rather than guessing.

## 30. Practical exercises

A learning platform holds `learner_profiles`, `assessment_results`, `verification_documents`, `support_tickets`, `security_audit`, `completion_warehouse`, `backup_snapshots`, and `public_course_catalog`. Tooling spans Spring Boot, PostgreSQL, cloud object storage, CDN, cloud drive, CI/CD, mail, collaboration platform, and a public RAG chatbot.

Operations wants to permit the public catalog, share aggregates with approved partners, and **prevent any profiles/grades/secrets from being shared anonymously**.

### 30.1. Questions and tasks

1. Define public, anonymous, anyone-with-link, organization-wide, and external named sharing.
2. Distinguish intentional public catalogs from public exposure via misconfigured ACLs.
3. Build a classification, purpose, and intended audience table for five data products.
4. Draw a data flow graph from raw grades to CSV, previews, mail, CDN, and search indexes.
5. Identify three places where endpoints or artifacts can bypass UI authentication.
6. Explain why CORS does not fix BOLA/IDOR.
7. Design `PRIVATE` defaults for new uploads, docs, buckets, and CI artifacts.
8. Design a request → review → approve → publish → verify → monitor workflow.
9. Write a YAML policy blocking anonymous sharing of `CONFIDENTIAL`/`RESTRICTED`/`UNKNOWN`.
10. Distinguish object storage `LIST`, `READ`, `WRITE`, and `CHANGE_ACL` permissions.
11. Analyze differences between public ACLs and TTL-bounded presigned URLs.
12. Design issuing signed links only post-authorization while minimizing logged tokens.
13. Check whether an external guest in a nested cloud-drive group exceeds scope.
14. Explain why a file unindexed on Google can still be publicly exposed.
15. Design a release manifest policy preventing test clones from entering static CDNs.
16. Propose building synthetic test fixtures instead of copying production data.
17. Scan source maps/CI logs for secret canaries before public release.
18. Write a SQL query spotting `CONFIDENTIAL` assets with `ANONYMOUS_PUBLIC` audience.
19. State inventory limitations when scanners cannot inspect one cloud account.
20. Write a negative test ensuring anonymous clients cannot download learner profiles.
21. Write a positive test ensuring the public catalog remains properly accessible.
22. Write a cross-tenant test detecting BOLA.
23. Design a cross-user cache test when CDNs ignore authentication headers.
24. Design a test for search snippets/RAG chunks after sources turn `PRIVATE`.
25. Propose how to classify an unscannable encrypted ZIP.
26. Analyze publishing aggregates when learner cohorts are very small.
27. Design `ShareIntent` and explain why clients cannot self-label `PUBLIC`.
28. Guard against TOCTOU when content mutates between approval and provider ACL mutation.
29. Explain why audits must bind asset/version/content digests.
30. Design a named-partner exception binding recipient/purpose/action/expiry.
31. Analyze SoD among data owners, publishers, and IAM admins.
32. Propose KPIs for unapproved public assets, drift, overdue shares, and scanner coverage.
33. Write a runbook for a raw grade CSV left on "Anyone with link" for two hours.
34. Distinguish potential access from confirmed exfiltration in incident reports.
35. Plan purging sources, CDN caches, search snippets, and versions post-exposure.
36. Explain why revoking links does not delete external downloaded copies.
37. Verify backup restores do not re-expose stale permissions or deleted data.
38. Design quality gates for public API playgrounds using synthetic examples.
39. Identify how to track derived datasets losing inherited labels.
40. Write closure criteria for `REVOKE_AND_VERIFY` when unverified portions remain.

### 30.2. Solution guide

A strong solution must:

- **Separate audience and purpose**, avoiding collapsing everything into an `isPublic` boolean.
- Maintain **trusted classification, asset versions, and source lineage**.
- **Minimize data at source**, creating dedicated aggregate/published artifacts.
- Block bad grants **before** mutating ACLs or publishing.
- Test **effective access** across all relevant endpoints, not merely UI.
- Distinguish named external shares, signed bearer URLs, and anonymous public access.
- Enforce approvals, SoD, expirations, and revalidation on data/label edits.
- Include negative/positive tests and per-path verification evidence.
- Govern caches, logs, indexes, previews, backups, and external copies.
- Avoid claiming absolute deletion of out-of-control items.

### 30.3. Synthetic mini-lab

In an authorized test environment:

1. Create `synthetic-public-catalog.json` and `synthetic-private-grades.csv`.
2. Label via trusted catalog with clear owners/purposes.
3. Verify anonymous users can read the approved catalog.
4. Request public-sharing private grades; policy must return `DENY_PUBLIC`.
5. Create a named external share for a **synthetic aggregate**, never raw grades.
6. Test a bearer link, documenting forwardability and expiry per provider.
7. Add previews/search indexes, verifying ACL propagation.
8. Test stale approvals when file versions change; expect deny.
9. Simulate revoking public permissions and test from anonymous endpoints.
10. Record audits containing only asset refs, categories, policies, actions, and outcomes; clean up test assets per lifecycle.

Never use real ID documents, real learner emails, or production credentials when testing public endpoints.

## 31. Public-sharing prevention implementation checklist

### A. Inventory, classification, and purpose

- [ ] Data stores, owners, and classifications identified.
- [ ] Public paths inventoried across storage, Drive, APIs, CDNs, repos, CI, logs, email, search/RAG, and backups.
- [ ] Lineage traced from sources to exports, copies, previews, and chunks.
- [ ] Unclassified data kept private, never defaulted to `PUBLIC`.
- [ ] Intended audience distinguished from effective audience.
- [ ] Purpose and data contracts established for all public releases or named external shares.
- [ ] Re-identification risks assessed before publishing aggregates.
- [ ] Path/filename/extension never used as sole classification proof.

### B. Preventive controls

- [ ] Objects/documents/indexes/artifacts default to private on creation.
- [ ] Public publishing proceeds only through approved workflows per asset/version.
- [ ] `CHANGE_CLASSIFICATION`, `GRANT`, `PUBLISH`, and `MAKE_PUBLIC` rights protected.
- [ ] Anonymous ACL/policy blocks/guardrails active on sensitive data stores.
- [ ] Public sites/CDNs enforce approved asset manifests and pre-upload checks.
- [ ] APIs enforce server-side action/resource/tenant/field authz, not UI hiding.
- [ ] CORS/`robots`/`noindex` never treated as authorization.
- [ ] Controlled named-partner sharing provided instead of `Anyone with link` to skip auth.
- [ ] Signed links enforce scope, expiry, and provider-specific governance.
- [ ] Approvals bound to file version/content/owner/purpose; revalidated before mutation.
- [ ] DLP/parsers support `UNINSPECTABLE`, never auto-allowing on missing scans.
- [ ] Sharing cannot bypass via batch jobs, connectors, CI, or backup restores.

### C. Copies and lifecycle

- [ ] Labels/ACLs attach or propagate to derivatives where appropriate.
- [ ] Previews, CDN caches, search snippets, and embeddings reviewed.
- [ ] Controls prevent PII/secrets entering logs, traces, support tickets, and CI artifacts.
- [ ] Test data uses synthetic fixtures; production clones never made public.
- [ ] Access expiry, object retention, cache TTL, and backup lifecycles separated.
- [ ] Procedures cover versions, replicas, signed URLs, and cached copies.
- [ ] Restores reconcile ACLs, policies, and deletions/tombstones before serving.
- [ ] Never claim external downloads are deleted when unverifiable.

### D. Verification, detection, response

- [ ] Tests cover anonymous, other-tenant, external guest, and approved recipients.
- [ ] Positive tests cover public catalogs and valid sharing flows.
- [ ] Negative tests cover raw grades/exports, secrets, unclassified assets, and BOLA.
- [ ] Live provider permissions verified after decisions.
- [ ] Drift scans and event-driven alerts monitor public permission changes.
- [ ] Inventory coverage metrics tracked; missing visibility never counted as no exposure.
- [ ] Cases track owners, deadlines, and partial remediation statuses.
- [ ] Incident response and key rotation ready for exposed secrets.
- [ ] Method separates potential access vs. observed transfers.
- [ ] Audits store refs, labels, policy/version, actor, decision, and outcome without duplicating raw payloads.
- [ ] Permissions of ACL/label editors, approvers, and operators reviewed.
- [ ] Reconciled after cloud provider, repo visibility, CDN, or data-flow changes.

## 32. Key Takeaways

**Preventing public sharing means ensuring assets become public only when purpose, scope, and approvals truly warrant it—never relying on hard-to-guess links, hidden download buttons, or UI "private" badges.** Anonymous reads, named external access, org-wide shares, bearer URLs, static CDNs, APIs, and search indexes have distinct permission models and must be verified by **effective audience**.

Within the `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION` module, the core sequence is: **inventory data and derivatives → verify classification/purpose → minimize before publishing → default private → policy gates at share/publish time → version- and recipient-bound approvals → verify live permissions across storage/APIs/CDNs/Drive/repos/indexes → monitor drift and copies → revoke/contain/verify on mistakes → retention, incident evidence, and re-review on changes**.

A successful system **does more than reduce public links**: it provides formal publishing paths for truly public content, prevents accidental exposure of sensitive data, supports identity-bound purpose sharing, and honestly tracks unverified or unrecallable copies.

**Orientation references:** NIST Privacy Framework (data minimization, processing, and risk management); NIST SP 800-53 (access enforcement, least privilege, audit, system monitoring); OWASP Authorization Cheat Sheet, OWASP API Security Top 10, and Logging Cheat Sheet; cloud IAM/object storage governance and CSPM principles; official documentation for deployed Drive/SharePoint, object storage/CDN, Spring Security, PostgreSQL, CI/CD, and search/vector platforms. YAML, SQL, Java, JSON, Mermaid, `example.test` domains, data, and states in this lesson **are educational examples**, not deployable policies or evidence of audited production systems; verify against live providers/versions, threat models, policies, contracts, and applicable obligations.
