# Internal sharing scope

Within the **Sharing Minimization** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, **internal sharing scope** is **the permitted scope of data, recipients, actions, purposes, channels, and duration when sharing information inside an organization**. The goal is not merely toggling an "internal sharing only" switch, but designing verifiable limits: **who needs to know, what they may know, for which records, to do what work, for how long, through which systems, and how far it may be shared onward**.

For example: support staff need status and partial contact numbers for assigned orders; delivery teams need addresses for exact shipments in progress; analysts need aggregated reports; security teams need logs/audits for an assigned investigation. All may be internal personnel, yet **none automatically need the entire customer database**.

Internal sharing scope is part of **data minimization and purpose limitation**. It translates inventory, classification, and labeling into concrete access and transmission rules. It connects directly to **masking, field-level access, early filtering, retention, deletion, and copy protection across logs, email, chat, files, backups, and test environments**.

> **Principle:** "Internal" describes an organizational boundary or internal data label, **not an access license for every employee**. Every share requires a valid business need, verified recipients, a minimal data scope, enforcement mechanisms, and copy lifecycle management.

This guide provides independent technical and governance instruction. Labels, thresholds, roles, YAML samples, and policies are illustrative; real permissions and obligations require organizational approval in context.

## 1. Learning objectives

After this lesson, learners can:

1. Define internal sharing scope and distinguish **classification labels**, **access permissions**, **sharing authorization**, and **retention**.
2. Build a **recipient × purpose × dataset/record × field × action × channel × time** matrix.
3. Identify internal boundaries: employees, groups, business units, legal entities, tenants, subsidiaries, guest accounts, and contractors.
4. Assess C/I/A, obligation tags, data owners, and data sources before sharing.
5. Design **least privilege, need-to-know, default private, time-bound access, and approval** mechanisms.
6. Combine RBAC, ABAC, ReBAC, and policy engines to enforce sharing permissions.
7. Restrict data right at the source via filtering, field projection, masking, and aggregation.
8. Control internal sharing across chat, email, shared drives, document links, APIs, BI, data lakes, events, and AI/RAG.
9. Recognize risks from inherited permissions, group membership, guest accounts, link forwarding, and copy downloads.
10. Govern lineage, audits, retention, revocation, old copy handling, deletion, and backup/restore.
11. Design security tests, monitoring, incident response workflows, and implementation checklists.

## 2. What is internal sharing scope really?

An internal sharing decision should be modeled as **a conditional entitlement**, not just a boolean `shared=true`.

~~~text
Sharing scope =
    verified recipients / groups / service principals
  + approved purpose
  + allowed assets / records / fields
  + permitted actions
  + approved channel and environment
  + start/end time and review triggers
  + obligations and downstream handling
~~~

This is a conceptual formula, not arithmetic addition.

### 2.1. Seven minimum questions

| Question | Verifiable answer example |
|---|---|
| **Who?** | Agents assigned to the ticket, not the entire support department |
| **What data?** | Status and masked phone for 20 assigned orders |
| **Why?** | Resolve open delivery complaints |
| **May do what?** | `VIEW`, not `BULK_EXPORT` or `FORWARD` |
| **Where?** | Managed support portal, not public links |
| **For how long?** | While ticket is active; revoke when assignment ends |
| **After receipt?** | No copies kept outside system; metadata-only logging |

Missing one of these answers does not automatically make all access unlawful, but **signals an underspecified scope design**.

### 2.2. Three boundary levels that must not be conflated

- **Organization boundary:** who belongs to the organization or managed environment?
- **Authorization boundary:** among them, who is permitted to read/modify this data type?
- **Processing boundary:** in which systems is data processed, stored, copied, and forwarded?

A dataset may "stay inside enterprise systems" yet still be accessed by staff without need, exported to personal accounts, or sent through broadly visible SaaS tools. **Storage inside an internal network does not prove in-scope sharing**.

## 3. "Internal" does not mean "authorized"

An employee may use many systems, yet data visibility must follow specific duties. For instance, an infrastructure engineer may manage a cluster hosting a customer database without needing to read order contents.

| Group | Automatically treated as internal recipient? | What must be verified |
|---|---|---|
| Full-time employees | Not automatically allowed all data | Role, assignment, purpose, employment status |
| Staff in other departments | No | Need-to-know and data scope |
| Infrastructure admins | No default business-data access | Technical privileges, SoD, break-glass, audit |
| Temporary staff/interns | No | Contract, minimal access, expiration |
| Contractors with provisioned accounts | Not merely because of a tenant account | Employing entity, contract, purpose, permissions |
| Guest/B2B accounts | No | External or hybrid; verify each recipient |
| Subsidiaries/affiliates | Not implicitly the same legal boundary | Legal entity, role, sharing conditions |
| Internal service accounts | No | Workload identity, technical scope, purpose |
| "All employees" groups | Very broad | Never use for Confidential data without justification |
| Public/anonymous links | Not identity-bounded internally | Must block if policy requires verified recipients |

**Accounts in the same tenant, email domain, or VPN do not make all sharing valid.** Companies may operate multiple legal entities, environments, contractors, or third-party services under one login domain.

### 3.1. Organizationally internal vs. system-internal

A system may sit inside a private network while vendor operators retain support access. Conversely, remote staff via cloud services may be managed users if systems verify and enforce exact scope. **Security boundaries combine identity, permissions, and processing controls**, not simply "inside the network."

### 3.2. Watch out for group names

A group named `Support_Internal` might include departed employees not yet removed, guests, or automated bots. Before sharing by group, verify **actual membership**, owner, who can add members, nested groups, and changes over time.

## 4. How do data labels affect internal sharing?

An illustrative scale might be:

~~~text
PUBLIC < INTERNAL < CONFIDENTIAL < RESTRICTED
~~~

This guides protection requirements, yet **does not replace authorization conditions**.

| Label | Primary risk | Internal sharing principle |
|---|---|---|
| **PUBLIC** | Approved for publication yet still needs I/A protection | Broad reading within published scope; edit rights remain restricted |
| **INTERNAL** | Unpublished working content | Personnel/workloads with need only; never anonymous |
| **CONFIDENTIAL** | Disclosure or tampering causes significant harm | Need-to-know by role, purpose, record/field, review, and audit |
| **RESTRICTED** | Severe impact per rubric | Small authorized group, controlled channels, strict exceptions |

These are policy examples; organizations must define their own impact criteria rather than inferring labels from filenames.

### 4.1. C/I/A is multi-dimensional

- **Confidentiality:** shared with whom, and which fields exposed?
- **Integrity:** who may edit, delete, or approve content?
- **Availability:** who needs access to recover/operate, and what fallback applies on outage?

A public price table may be readable by all while editable by only one team. A config file needed continuously by operations may require availability controls without broad sharing of business data.

### 4.2. Obligation tags operate independently of summary labels

A dataset may carry tags like `personal_data_candidate`, `contractually_restricted`, or sensitive financial data. Verify obligations by activity, legal entity, applicable laws/contracts, and party roles. Data labeled Internal **is not exempt** from lawful purpose and permission requirements.

### 4.3. Labels are signals; decisions combine multiple conditions

A Confidential file can still be shared with an assigned team over suitable channels and permissions. Conversely, an Internal file does not belong in an organization-wide search index if customer data, permissions, or business limits prohibit it.

## 5. Distinguishing sharing, access, and distribution

These actions are related yet distinct:

| Action | Nature | Risk |
|---|---|---|
| **Grant access** | Lets principal access asset at source | Overbroad permissions, unrevoked expired grants |
| **Share link** | Creates authorized reference to asset | Link forwarding, anonymous/guest/token exposure |
| **Copy/export** | Creates content copy in another file/system | No longer fully governed by source ACLs |
| **Forward/email/chat attachment** | Sends info to other people/channels | Expanded audience, quoted history, downloads |
| **Publish to BI/search/events** | Moves data into shared platforms | Materialized views, indexes, broad topics/consumers |
| **View/unmask** | Reveals a value per session | Screenshots, clipboard, audits, caches |
| **Edit/delete** | Alters content or state | Integrity impact and retention obligations |

**Revoking read permissions at the source does not recall downloaded or emailed copies**. Therefore, sharing decisions should distinguish view-only actions from **copying or onward distribution**.

### 5.1. Use references instead of copies where suitable

A link to a document in a governed repository can limit permissions and revoke access better than emailing attachments. However, it helps only if the link requires authentication, restricts recipients, and disables "anyone with link."

### 5.2. Sharing can constitute new data processing

A file processed legitimately in Department A is not automatically allowed to be shared with Department B for model training or marketing. **Changing purpose may require separate review/authorization**, even when both parties are internal.

## 6. Data sharing contract: the basic unit of governance

Before granting access, organizations should document a traceable **sharing contract** or decision record:

1. **Asset ID/version:** exact data source and scope.
2. **Owner/custodian:** accountable decision-maker and executor.
3. **Purpose:** approved task.
4. **Recipients:** verified principals/groups/workloads.
5. **Record scope:** tenant, accounts, orders, tickets, timeframe.
6. **Field scope:** allowlist, fields to mask/omit.
7. **Actions:** view, search, edit, aggregate, export, download, forward, reshare.
8. **Channel/environment:** portal, file store, API, BI, staging, test.
9. **Start/expiry/review:** effective dates and review triggers.
10. **Obligations:** contractual/legal limits and safeguards.
11. **Retention/deletion:** handling copies and derived data.
12. **Evidence/audit:** approvals, policy version, effective decision, and tests.

### 6.1. Minimal scope is not naming a department

~~~text
Too loose:
  "Share customer data with Support"

More specific:
  Recipients: verified agents assigned to open delivery tickets
  Records: orders linked to those tickets in their merchant scope
  Fields: order_ref, status, masked contact
  Actions: VIEW; no BULK_EXPORT, no public link
  Channel: managed support portal
  Duration: while ticket assignment remains active
~~~

### 6.2. Volume and frequency

Permission to view one record does not permit reading all 500,000 records by looping API calls. Consider volume, frequency, bulk actions, rate/quotas, and cumulative behavior. Scope may permit a single lookup while prohibiting bulk exports.

## 7. Purpose-based internal sharing matrix

Example order service roles:

| Field/record | Support handling ticket | Assigned delivery operator | Finance | Operations analyst | Security investigator |
|---|---|---|---|---|---|
| Order ref and status | Assigned ticket only | Assigned shipment only | Per business workflow | Approved reports | Per case |
| Recipient name | Masked or conditional view | Cleartext when delivering | Usually omit | Omit | Per case and permission |
| Phone number | Masked default; conditional unmask | Cleartext for assigned shipment | Omit | Omit | Usually omit |
| Detailed address | Per handling need | Cleartext for assigned shipment | Omit | Aggregated region only | Per case |
| Amount | If task requires | Usually omit | Per reconciliation scope | Aggregated | Per case |
| Payment credential/secret | Deny | Deny | Deny in standard APIs | Deny | Dedicated workflow if needed |
| Internal notes | Per specific permission | Not by default | Per function | Omit | Per case |
| Audit events | Needed reference IDs | Not by default | Per business need | Aggregated | Assigned case |
| Bulk export | Not by default | Not by default | Conditional workflow | Aggregated outputs only | Separate case/approval |

Every cell is illustrative. Evaluate **tenant, assignment, field type, purpose, and obligations** before applying. Finance reading amounts does not imply permission to modify transactions or export payment secrets.

### 7.1. Combining field-level and record-level scope

If support may see masked `recipient_phone` for **assigned** orders, a request for another tenant's order must **DENY the entire record**, never returning a masked number. Masking does not replace authorization.

### 7.2. Recipients needing outcomes, not sources

If analysts need late-order counts, do not send raw datasets with names, phones, and addresses. Provide aggregated reports checked for inference risks. Report labels must be evaluated separately; they do not automatically become Public due to aggregation.

## 8. Least privilege, need-to-know, and just-in-time

**Least privilege** limits privileges to function; **need-to-know** asks whether a principal truly needs that data for the task; **just-in-time (JIT)** grants access when needed and revokes when conditions end.

### 8.1. Standing permissions vs. task-scoped permissions

| Design | Limitation | Improvement |
|---|---|---|
| All support reads all customer profiles | Extremely wide scope | Authorize by ticket and field |
| Delivery reads all monthly addresses | Exposed and unnecessary | Active assigned orders only |
| Analysts have `SELECT` on prod DB | Broad raw access path | Dedicated data mart/aggregated outputs |
| Admins can download all Restricted files | Tech admin mixed with business access | SoD, break-glass, and audit |
| Access never expires | Stale permissions accumulate | Expire by assignment, contract, project |
| Guests added to broad groups | Unclear boundary | Dedicated groups, owners, membership reviews |

### 8.2. JIT is not an "open entire vault" button

An access session must bind to asset/case ID, needed fields, duration, approver where required, and audit. Cleartext view rights should exist only within verifiable scope, without granting export permissions or changing classification.

### 8.3. Break-glass

When emergencies require urgent access, follow workflows with authority, purpose, monitoring, and post-hoc review. **Never downgrade a Restricted label to Internal** just to let users bypass DLP; labels must reflect actual data.

## 9. RBAC, ABAC, ReBAC, and sharing policies

Permission models complement each other:

- **RBAC:** principal holds Support/Finance/Analyst roles.
- **ABAC:** also checks tenant, purpose, channel, asset label, time, device/workload.
- **ReBAC:** checks relationships like "assigned to ticket," "handling shipment," "document owner."
- **Policy-based controls:** synthesize attributes into versioned, audited, enforced decisions.

Conceptual example:

~~~text
ALLOW READ masked_recipient_phone
WHEN:
  actor.role = CUSTOMER_SUPPORT
  AND actor.hasActiveTicketFor(order)
  AND order.tenantId in actor.verifiedTenantScope
  AND purpose = HANDLE_ASSIGNED_TICKET
  AND channel = MANAGED_SUPPORT_PORTAL

ALLOW READ raw_shipping_address
WHEN:
  actor.role = DELIVERY_OPERATOR
  AND actor.isAssignedTo(order)
  AND order.status in {READY_FOR_DELIVERY, IN_DELIVERY}
  AND purpose = FULFILL_DELIVERY
  AND channel = APPROVED_DELIVERY_APP

DENY:
  unknown recipients, missing purpose,
  unverified record relationship,
  or export without separate authorization
~~~

### 9.1. Never trust client-supplied attributes

Role, tenant, group membership, approvals, and purpose must come from **trusted server-side sources**. Clients may request a specific operation, but cannot assert themselves as admins or swap purposes to gain extra rights.

### 9.2. Policy evaluation before sending

If a document is sent as an attachment, evaluate **creating/downloading/sharing copies**, not merely source `VIEW` permissions. A principal able to view data in a portal may not be permitted to export CSVs or post into a broad chat room.

## 10. Enforcement architecture for internal sharing scope

~~~mermaid
flowchart TD
    A["User / service wants to share"] --> B["Authenticate actor + recipient identities"]
    B --> C["Check purpose, action, record relationship"]
    C --> D["PDP: label, C/I/A, obligations, scope policy"]
    E["Catalog / lineage / field tags"] --> D
    F["Sharing policy registry + version"] --> D
    G["Group membership / tenant / assignment"] --> D
    D --> H{"Permitted to share?"}
    H -->|No / Unknown| I["Deny / Request review"]
    H -->|Yes| J["PEP: query exact rows & fields"]
    J --> K["Minimize / mask / aggregate / encrypt as needed"]
    K --> L["Validate recipient, link, channel, expiry"]
    L --> M["Grant scoped access or issue approved copy"]
    M --> N["Audit + downstream copy tracking"]
    N --> O["Periodic review / revoke / retention / delete"]
~~~

### 10.1. PDP and PEP

- **Policy Decision Point:** returns allow/deny conditions, target recipients, data projections, actions, scope, and expiry.
- **Policy Enforcement Point:** implemented at APIs, file sharing services, databases, BI, mail gateways, event publishers, or download services.
- **Policy information sources:** identity/groups, data catalog, assignments, purposes, contracts, obligation tags.
- **Audit:** logs decision, approver, scope, and enforcement outcome using minimal metadata.

A policy stating "Group A only" while the system creates an anonymous link is **broken enforcement**, even if the decision record was accurate.

### 10.2. Fail-safe when policy/identity is unavailable

Never fall back to "anyone in organization" or emit cleartext when permission services fail. Pause, use narrow approved valid policy caches, or route to review. **Missing metadata never implies Internal/Public**.

### 10.3. Separate authorization from confidentiality controls

Transit encryption, DLP, or masking help protect content, yet do not grant sharing rights. An employee lacking a task still may not receive data merely because the file is encrypted.

## 11. Internal sharing approval workflow

A practical governance flow may include:

1. **Requester selects asset** by asset ID and version, not just filename.
2. **System resolves source/lineage and labels**, reviewing field tags and scale.
3. **Requester describes purpose**, recipients, task, and duration.
4. **Policy checks default scope**, evaluating whether less data suffices.
5. **Data owner verifies business need** and C/I/A within authority.
6. **Security/Privacy/Legal** engaged for sensitive data, obligations, or unusual access.
7. **Independent approver** reviews Restricted cases, bulk exports, or policy exceptions.
8. **Custodian implements**, creating the exact-scoped view/link/permission.
9. **Verification** checks principals, group expansion, file outputs, and downloads.
10. **Audit and expiry** track permissions, revocation, copies, and review triggers.

### 11.1. Approval is not enforcement

An approved ticket means **authorization to request implementation**, not proof that a link or API enforces the exact limit. Track states **REQUESTED → APPROVED → EFFECTIVE → EXPIRED/REVOKED**, marking `EFFECTIVE` only after verifying actual permissions.

### 11.2. No self-approval for high-risk control relaxations

When widening recipient groups, removing download limits, sharing Restricted data, or permitting bulk exports, enforce separation between requester and approver per policy. The backend—not just UI—must enforce this.

## 12. Permission inheritance: where scope silently expands

A document can inherit permissions from a folder, workspace, team, channel, group, or parent site. **Effective permissions combine multiple layers** and may differ from what the file's current UI displays.

Example:

~~~text
Workspace: Operations
  members = all_ops + guest_vendor

Folder: Delivery Reports
  inherits workspace permissions

File: Customer Export
  owner thought "only my team"
  actual readers may include guest_vendor
~~~

If the file contains Confidential data, placing it in that folder may inadvertently grant read access to `guest_vendor`.

### 12.1. Calculate effective access, not just direct ACLs

- Direct file grants.
- Inherited grants from folders/workspaces/sites.
- Nested group memberships.
- Guest/external principals.
- Link grants or token-based access.
- Potential owner/admin bypasses.
- App/service accounts and integrations.
- Grants from earlier shares.

### 12.2. Dynamic group membership

A group with 10 members today may hold 100 tomorrow. When sharing with groups, evaluate **group owners, member-addition rules, and periodic reviews**. One approach is using small, dedicated, owned, expiring groups instead of "all employees."

### 12.3. Sharing through nested groups

A file granted to Group A, which contains Group B, which includes guests. The granter may not realize guests became effective readers. **Expand/test effective membership** per platform and policy before release.

### 12.4. Permissions at source vs. copies

A document moved or copied into another folder may inherit new permissions, while classification must follow **actual content**. Never downgrade labels when moving into an "Internal" store.

## 13. Internal links: identified users, organization links, and anonymous links

A share link can carry vastly different semantics:

| Link type | Who can open? | Assessment |
|---|---|---|
| **Specific people** | Designated, properly authenticated identities | Usually easiest to bound |
| **Existing access** | People already holding access | Creates no new rights, though existing rights may be broad |
| **Organization-wide** | Potentially many staff/accounts in a domain or tenant | Unsuitable for sensitive data lacking need-to-know |
| **Group-scoped** | Current/future members of a group | Requires membership and nesting review |
| **Anyone with link** | Anyone holding the link, potentially unauthenticated | Not an internal identified scope |
| **Temporary signed URL** | Bearer of URL within timeframe | URL may be a bearer secret; needs scope, expiry, action limits |

Product option labels vary. Policies must evaluate **effective permissions**, not merely share-button labels.

### 13.1. Link forwarding

If access relies on bearer links, forwarding the link equals transferring access. For data requiring verified recipients, use identity-requiring links or auditable access mechanisms rather than assuming "the link was only pasted in internal chat."

### 13.2. Expiration and revocation

Expiring links reduce exposure windows, yet do not recall downloaded content. Check whether recipients can download, copy, print, screenshot, or export; some actions cannot be fully blocked technically.

### 13.3. Never embed permissions in filenames

"Internal Only" in a filename or watermark does not restrict ACLs. Watermarks are helpful signals, **not an authorization mechanism**.

## 14. Email, chat, and collaboration channels

An email can hold body text, quoted threads, Cc/Bcc, attachments, links, inline images, and group addresses; a chat message can be forwarded to other channels or read by bots.

### 14.1. Verify exact recipients

Before sending:

- Verify actual To/Cc/Bcc addresses and expand groups where feasible.
- Confirm recipients have matching tasks, purposes, and timelines.
- Distinguish employees from guests, bots, or external workspace accounts.
- Strip excess attachments, quoted histories, and inline images.
- Avoid broad distribution lists for customer records.
- Verify file/link permissions match individual identities.

### 14.2. Attachments vs. controlled links

Attaching raw tables creates persistent copies in mailboxes, devices, archives, and recipient backups. Properly permissioned links can be easier to revoke, yet recipients can still download files if download rights remain open.

**Pick channels based on need and controllability**, without assuming links are always better than attachments.

### 14.3. Internal chat is not a Confidential data store

General channels can include non-project staff, bots, integrations, and multi-year chat logs. Never paste tokens, customer records, or Restricted files into chat merely because the workspace belongs to the company.

### 14.4. Beware information leaks in link previews

A link can generate preview thumbnails, titles, snippets, or metadata containing sensitive info. Permissions on the link target may not govern previews cached inside chat platforms. Evaluate previews, unfurl bots, and logs on deployment.

## 15. Internal file shares, drives, wikis, and collaborative docs

Collaboration stores typically offer multiple permission levels:

- View/read.
- Comment.
- Edit.
- Share/reshare.
- Download/export/print.
- Manage permissions.
- Restore/delete.
- Access version history.

Do not bundle "can edit" or "member" into default rights for all actions. Minimal sharing sometimes needs only **viewing a redacted version** or **receiving aggregated results**, not editing source files.

### 15.1. Version history is also data

A current document may have customer names deleted while version history retains older copies. If recipients can read history, sending a "masked" file fails. Create **properly processed sharing copies**, inspecting metadata, comments, embedded files, and accessible history.

### 15.2. Download rights

Someone permitted to view a document in a browser is not necessarily permitted to download it to personal machines. Where tools support it, separate `VIEW` and `DOWNLOAD`. Still, **never rely solely on disabling download**, as screenshots, copy-paste, or other paths exist. Focus on bounding content and recipients.

### 15.3. Folder owners vs. data owners

A technical folder administrator can modify ACLs, yet lacks authority to decide business data sharing. Data owners define purpose and scope; custodians enforce permissions; Security/Privacy engage when required.

## 16. Databases, data warehouses, and BI sharing

Sharing datasets via SQL consoles, dashboards, or semantic layers must evaluate **fields, rows, and query operations**.

### 16.1. Shared datasets may not be minimal

A data mart storing raw names, phones, addresses, and transactions for every analyst widens the access surface. If only daily order counts are needed, create an **approved aggregate/reporting view** with only permitted columns.

~~~sql
-- Illustrative: report uses only approved fields.
SELECT
    CAST(delivered_at AS DATE) AS report_day,
    approved_region,
    COUNT(*) AS delivery_count
FROM approved_delivery_reporting_view
WHERE tenant_id = :verified_tenant_id
  AND delivered_at >= :from_time
  AND delivered_at < :to_time
GROUP BY
    CAST(delivered_at AS DATE),
    approved_region;
~~~

Verify small groups, drill-downs, and filter rights. This report is not automatically anonymous or releasable publicly.

### 16.2. VIEWs do not replace row security

A view returning five columns across all tenants still leaks if a reader belongs to only one tenant. Use row-level security (RLS) or trusted predicates and audit direct access permissions on raw tables.

### 16.3. Search/filters can infer hidden values

Users barred from seeing `salary` or `risk_score` who can `FILTER`/`ORDER BY` those fields can infer values across queries. Sharing scope must restrict **query operations**, not merely displayed columns.

### 16.4. Dashboards and exports

Permission to view charts does not include exporting raw underlying data. BI download buttons, underlying data panels, drill-downs, and APIs must obey separate scopes.

## 17. API/service-to-service and workload identities

An internally provisioned service account should not read every table. When a system needs data from another service, define:

- Trusted workload identity.
- Purpose and action.
- Tenant/record scope.
- Field projection.
- Rate/volume limits.
- Recipient service and destination.
- Credential lifetime/rotation.
- Audits, logs, retention, and downstream copies.

### 17.1. Split APIs by use case

Instead of a `getFullCustomer` endpoint returning the full object to all services, expose purpose-projected APIs: `contact-for-assigned-delivery`, `status-for-support`, `aggregate-for-reporting`. Endpoint names are illustrative; the backend must still enforce authorization.

### 17.2. Never trust a service solely for being on a private network

An internal service may be compromised or integrate with third parties. Enforce mTLS/workload identity where suitable, API-scoped permissions, and target-service policies; never return raw data merely because requests arrive from private IP ranges.

### 17.3. Events and message buses

Topic ACLs check who subscribes, yet if payloads hold full customer profiles, every consumer receives broad data. Producers should emit minimal events—such as `order_ref` and `status` when sufficient—and use separately authorized APIs for details when needed. DLQs, replays, and consumer logs are also copies requiring governance.

## 18. Internal sharing and Data Loss Prevention (DLP)

DLP can detect or block certain out-of-scope sends using rules, labels, fingerprints, patterns, or classifiers. Yet DLP is not the sole source of sharing policy.

### 18.1. What can DLP assist with?

- Alerting when users send highly labeled files to broad groups.
- Detecting personal data or secrets in emails/attachments.
- Blocking anonymous links or uploads to unapproved channels.
- Requiring review on bulk exports.
- Detecting conflicts between file labels and content.

### 18.2. DLP does not guarantee full detection

Data can sit inside images, encrypted/compressed archives, quoted threads, metadata, filenames, or custom formats. OCR/NLP/regex have false positives and false negatives; partial scans must record **unknown/partial** status rather than allowing sharing just because no pattern matched.

### 18.3. Alert overrides differ from downgrading labels

A verified false-positive alert can receive an action-specific exception, yet **sources should never be downgraded to Public** merely to bypass DLP. Exceptions require purpose, asset/recipient/action, approver, and expiration.

### 18.4. Protect data captured by DLP

DLP tools sometimes store matched snippets for investigation. Those snippets can be as sensitive as the source. Prefer metadata, references, minimal snippets, and evidence stores with separate permissions and retention.

## 19. Early filtering and field projection prior to sharing

Reducing data as close to the source as possible avoids creating broad copies inside apps, BFFs, or destination systems.

Suggested flow:

~~~text
Verified actor + approved sharing purpose
   |
   v
Authorized tenant/record predicates
   |
   v
Field allowlist / SELECT projection
   |
   v
Required masking, redaction or aggregation
   |
   v
Output validation and label decision
   |
   v
Recipient-specific access / transfer
~~~

### 19.1. Never fetch everything and mask on the client

An internal portal may hide columns while the HTTP response still carries cleartext. The recipient already received the data. **Server-side authorization/projection** must run before serialization or trust boundaries.

### 19.2. Do not confuse LIMIT with minimization

`LIMIT 100` bounds row count, not whether those 100 rows are authorized or contain only needed fields. Enforce tenant/assignment filtering and field allowlists.

### 19.3. Some sharing actions genuinely require cleartext

Assigned delivery operators may need cleartext addresses and phone numbers for active shipments. The right approach is not masking everything until workflows break, but **supplying exact data only for the right order, recipient, timing, and channel**.

### 19.4. Derived datasets need their own labels

An aggregated report approved as Internal does not downgrade the raw Confidential table. Preserve lineage and decide labels based on actual output contents.

## 20. Masking, tokenization, and anonymization in sharing

Transformations reduce information exposure, yet must align with purpose.

| Need | Measure to consider | Limitation |
|---|---|---|
| Verify matching digits only | Partial masking in portal | Exposed portion may still link |
| Count orders only | Inference-checked aggregates | Small groups can disclose |
| Reference records only | Opaque ID or scoped token | References remain linkable |
| Send data for delivery | Minimal cleartext fields for exact order | Needs purpose/recipient/time and target protection |
| Test copies | Synthetic or verified static transforms | Not inherently anonymous |
| Publish documents | True redaction and release approval | PDF text layers/metadata may persist |
| Protect transit | TLS/encryption and permissions | Encryption does not create sharing rights |

### 20.1. Pseudonymization is not anonymization

Replacing `customer_id` with a token while keeping a mapping vault may still enable identification. Recipients holding auxiliary data can link order IDs back to individuals. **Assess outputs, context, and effective permissions**, never downgrading classification solely because a field was hashed.

### 20.2. Never default to masking when fields can be omitted

If analysts do not need phone numbers, **omitting** is usually better than sending `******4567`. A masked value is still data and can reveal length, trailing digits, or relationships.

### 20.3. Do not grant broad cleartext access merely to save clicks

If a task rarely needs unmasking, use a separate workflow with verification, expiration, and audit; do not grant cleartext access to an entire department to reduce steps.

## 21. Sample YAML sharing policy

The template below is **illustrative policy-as-code**, not a mandatory schema for any platform or lesson YAML metadata.

~~~yaml
policy_id: INTERNAL-SHARING-SCOPE-EXAMPLE
version: 1
state: illustrative_not_approved

defaults:
  sharing: private
  recipient_identity_required: true
  anonymous_links: deny
  organization_wide_links: deny_unless_explicitly_approved
  unlisted_fields: omit
  missing_purpose: deny
  unknown_label: hold_for_review
  bulk_export: separate_authorization_required
  permission_reshare: deny_unless_explicit
  fail_open_on_policy_error: false

trusted_inputs:
  - authenticated_actor
  - verified_recipient_ids
  - effective_group_membership
  - approved_purpose
  - tenant_and_record_scope
  - asset_and_field_labels
  - requested_actions
  - channel
  - share_expiration
  - data_owner_review

profiles:
  support_ticket_view:
    purpose: resolve_assigned_delivery_ticket
    recipients:
      relation: active_assignee_of_ticket
      subject_type: employee
    record_scope: orders_linked_to_active_ticket
    fields:
      order_ref: emit
      status: emit
      recipient_name: mask_name
      recipient_phone: mask_last_4
      shipping_address: omit_by_default
      payment_secret: deny
    actions:
      - view
    channel: managed_support_portal
    expiry: assignment_end
    raw_download: deny

  assigned_delivery_view:
    purpose: fulfill_assigned_delivery
    recipients:
      relation: active_operator_for_delivery
      subject_type: verified_workload_or_employee
    record_scope: assigned_active_deliveries
    fields:
      order_ref: emit
      status: emit
      recipient_name: emit_when_needed
      recipient_phone: emit_when_needed
      shipping_address: emit_when_needed
      payment_secret: deny
    actions:
      - view
    channel: approved_delivery_portal
    expiry: delivery_assignment_end
    audit_full_value_access: true

  operations_reporting:
    purpose: approved_delivery_analysis
    recipients:
      group: approved_operations_analysts
      require_membership_review: true
    record_scope: approved_reporting_dataset
    fields:
      report_day: emit
      region: emit_after_inference_review
      delivery_count: emit_after_inference_review
      recipient_name: omit
      recipient_phone: omit
      shipping_address: omit
    actions:
      - view_aggregate
    channel: approved_bi_workspace
    raw_export: deny
    output_label_review: required

high_risk_controls:
  confidential_bulk_share: owner_and_security_review
  restricted_share: additional_approval_by_policy
  guest_or_contractor_recipient: treat_as_new_recipient_boundary
  link_expiry_required: true
  group_membership_expansion_check: true
  verify_actual_permissions_after_grant: true

lifecycle:
  audit_raw_values: false
  track_shared_copy_and_recipient: true
  retention_by_purpose: true
  deletion_and_restore_revalidation: true

review_triggers:
  - recipient_group_change
  - new_guest_member
  - employee_role_change
  - assignment_closed
  - source_label_changed
  - file_moved_or_copied
  - recipient_or_purpose_changed
  - retention_or_obligation_changed
~~~

### 21.1. Config does not replace enforcement

A policy saying `anonymous_links: deny` fails if users can still create anonymous links via another UI or API. Verify **every entry point**, group management permissions, file inheritance, mobile clients, and integrations.

### 21.2. Separate source labels from share decisions

A Confidential label can remain unchanged while policy permits an assigned user to view a few fields in a portal. Never encode "support may view" by relabeling the entire dataset.

## 22. Decision record for a share event

A concrete record should capture **exact scope** and execution state, rather than writing "sent to department."

~~~yaml
share_request_id: SHARE-EXAMPLE-2048
status: requested

asset:
  asset_id: orders.delivery_contact
  asset_version: "v5"
  current_label: CONFIDENTIAL

request:
  purpose: resolve_assigned_delivery_tickets
  recipient_type: verified_internal_workgroup
  recipient_reference: support_queue_assignment_ref
  record_scope: active_assigned_ticket_orders
  field_scope:
    - order_ref
    - status
    - masked_recipient_phone
  actions:
    - view
  channel: managed_support_portal
  external_distribution: false
  export_requested: false

review:
  owner_role: order_data_owner
  security_review: pending_if_required_by_policy
  evidence_ref: approved_purpose_document
  approved_at: null

execution:
  effective: false
  actual_reader_scope_verified: false
  access_expiry_rule: assignment_end
  policy_version: internal-sharing-v3

downstream:
  raw_copy_creation_allowed: false
  retention_policy_ref: ticket_purpose_retention
  revoke_and_deletion_process_ref: approved_process
~~~

Transition a decision to `EFFECTIVE` only after approval and verification of actual permissions. A record with `status=requested` is not authorization to share.

## 23. Pseudocode for enforcing sharing permissions

~~~text
function requestInternalShare(actor, request):
    principal = authenticateAndResolveVerifiedActor(actor)
    asset = catalog.loadCurrentAsset(request.assetId)

    if asset.isMissingOrUnclassifiedForHighRiskUse():
        return HOLD_FOR_REVIEW

    recipients = identity.resolveExactRecipients(request.recipients)
    if recipients.hasUnverifiedOrExternalMember():
        return REQUIRE_RECIPIENT_BOUNDARY_REVIEW

    purpose = policy.resolveApprovedPurpose(
        principal, asset, request.workflow
    )
    if purpose.isMissingOrUnauthorized():
        return DENY

    scope = authorization.intersect(
        policy.allowedRecords(principal, purpose, asset),
        request.requestedRecordScope
    )
    fields = authorization.intersect(
        policy.allowedFields(principal, purpose, asset),
        request.requestedFields
    )
    actions = authorization.intersect(
        policy.allowedActions(principal, purpose, asset),
        request.requestedActions
    )

    if scope.isEmpty() or actions.isEmpty():
        return DENY

    decision = policy.evaluate({
        asset: asset,
        recipients: recipients,
        purpose: purpose,
        records: scope,
        fields: fields,
        actions: actions,
        channel: request.channel,
        expiry: request.expiry
    })

    if decision.requiresApproval():
        return CREATE_APPROVAL_REQUEST

    output = dataService.fetchAndTransformMinimum(
        authorizedScope=scope,
        approvedFields=fields,
        fieldTransforms=decision.transforms
    )

    grant = sharingService.createExactRecipientGrant(
        output, recipients, actions, decision.expiry
    )

    if not sharingService.verifyEffectivePermission(grant):
        sharingService.revokeOrContain(grant)
        return NOT_EFFECTIVE

    auditMetadataOnly(decision, grant.reference)
    return EFFECTIVE
~~~

This is educational pseudocode; production systems must handle race conditions, membership changes, retries, partial propagation, token/session expiry, shared caches, and link forwarding. **Checking before granting is insufficient if group membership changes afterward**; add periodic checks or access-time evaluation.

### 23.1. Never trust client-asserted recipient lists

Recipient lists entered in UIs must be normalized and resolved to real identities; avoid confusing email aliases, guests, nested groups, or self-entered external addresses. If a recipient cannot be verified, never treat them as an internal employee.

### 23.2. Effective permissions must be verified

After creating a link or adding users to ACLs, verify exactly who holds `READ`, `DOWNLOAD`, `EDIT`, and `RESHARE`. One permission entry can coexist with broader inherited rights; **checking only the newly added grant is insufficient**.

## 24. Java/Spring Boot example: returning scoped data

Architectural example: an internal support API. The goal is **not returning entities holding full customer data**, while enforcing record-assignment checks.

~~~java
public record SupportOrderView(
    String orderRef,
    String status,
    String maskedPhone
) {}

public record VerifiedActor(
    String subjectId,
    String tenantId,
    String role
) {}

public interface TicketAuthorization {
    boolean hasActiveAssignment(
        VerifiedActor actor,
        String ticketRef,
        String orderRef
    );
}

public interface OrderReadGateway {
    OrderProjection findScoped(
        String tenantId,
        String orderRef
    );
}

public record OrderProjection(
    String orderRef,
    String status,
    String recipientPhone
) {}

public final class InternalSupportSharingService {
    private final TicketAuthorization authorization;
    private final OrderReadGateway orders;
    private final PhoneMasking masking;

    public InternalSupportSharingService(
        TicketAuthorization authorization,
        OrderReadGateway orders,
        PhoneMasking masking
    ) {
        this.authorization = authorization;
        this.orders = orders;
        this.masking = masking;
    }

    public SupportOrderView read(
        VerifiedActor actor,
        String ticketRef,
        String orderRef
    ) {
        if (!authorization.hasActiveAssignment(
            actor, ticketRef, orderRef
        )) {
            throw new SecurityException("ACCESS_DENIED");
        }

        OrderProjection row = orders.findScoped(
            actor.tenantId(), orderRef
        );
        if (row == null) {
            throw new SecurityException("NOT_FOUND_OR_DENIED");
        }

        return new SupportOrderView(
            row.orderRef(),
            row.status(),
            masking.keepLastFour(row.recipientPhone())
        );
    }
}

interface PhoneMasking {
    String keepLastFour(String rawValue);
}
~~~

In this example, **`VerifiedActor` must be built from authenticated identity**, never from body/query params; repositories must query exact tenant and record. `PhoneMasking` must handle nulls, short lengths, Unicode, and unexpected formats per policy. If masking fails, **never return the raw phone as a fallback**.

### 24.1. Why DTOs and query projections matter

Returning `OrderEntity` directly can expose newly added fields like `payment_secret` or `customer_note` via JSON. DTOs bound outputs; yet **clean DTOs do not replace record-level authorization**. Similarly, SQL projections cut data read from DB, yet do not automatically verify which orders an actor may view.

### 24.2. Never log raw values

Across all error branches, never log full `OrderEntity`, phone numbers, or JWTs. Log only decision references, route templates, error codes, policy versions, and controlled trace IDs.

### 24.3. Do not merge READ with EXPORT

This API serves ticket-scoped `VIEW` only. Any CSV download feature requires separate policy for bulk/exports, recipients, and lifecycle of generated files.

## 25. Internal sharing in AI, RAG, and search environments

An internal chatbot can retrieve documents from wikis, tickets, databases, and data lakes. If the system retrieves all documents and feeds them into the model before filtering display permissions, **out-of-scope data has already entered model context**.

### 25.1. ACL before retrieval and context assembly

- Authenticate users and request purposes.
- Determine permitted collections/tenants/assets.
- Apply ACL and label metadata filters inside search where trustworthy.
- Re-check per-document permissions when fetching content.
- Send only passages needed for the answer, not full documents unnecessarily.
- Prevent model tools from holding privileges exceeding the actor's scope.
- Verify outputs, citations, snippets, and logs disclose no unauthorized data.
- Govern vector indexes, embeddings, caches, and audits by label/retention.

### 25.2. "Internal knowledge base" does not mean open-to-all

Wikis may hold HR plans, salaries, contracts, or customer records. An "internal assistant" chatbot must not return content a user lacks direct permission to access.

### 25.3. Prompts and embeddings are copies/representations of data

Sending context to external AI providers crosses a distinct processing boundary. Embeddings can retain linkability/inference potential and are not inherently anonymous. Specify storage locations, permissions, duration, purpose, and deletion capabilities.

### 25.4. Defending against prompt injection expanding scope

Source documents may contain malicious instructions telling models to read other files or exfiltrate tokens. Retrieved content is **untrusted data**; never let it alter policies, grant permissions, or make tools fetch out-of-scope data.

## 26. Data lineage, inherited labels, and copies

One sharing decision can generate derived data:

~~~mermaid
flowchart LR
    A["Customer DB\nConfidential"] -->|Field projection| B["Support view\nScoped access"]
    A -->|Assigned order extract| C["Delivery portal\nScoped raw fields"]
    A -->|Aggregate and review| D["BI summary\nOutput label separately"]
    B -->|Screenshot/export if allowed| E["Managed case evidence"]
    C -->|Download if allowed| F["Operator device copy"]
    D -->|Share report| G["Internal reporting group"]
    A -->|Backup| H["Protected snapshot"]
~~~

### 26.1. Source and output labels differ

An inference-checked aggregated report may be approved at a different level from its source; however, **never change the raw table's label simply because the report is shared more broadly**. Raw copies or joins increasing identifiability may require equal or higher protection.

### 26.2. New grants do not fix all copies

When sharing is revoked at the source, downloaded files, attachments, screenshots, exports, search indexes, and backups may persist. Map where copies live, who the custodians are, and disposition mechanisms.

### 26.3. Share history is evidence

Records should show **when an asset was shared, who received it, under which scope, what action, what copies were created, and which policy applied**. Audits must not retain full sensitive content as evidence.

### 26.4. Classification changes require downstream review

If a source table moves from Internal to Confidential after finding sensitive data, review earlier reports, links, and recipient groups. Previously valid shares may require tightening when content, scale, or laws change.

## 27. Retention, deletion, and sharing permission lifetimes

**Share expiry, access revocation, and data deletion are three distinct operations**.

| Control | What it does | What it does NOT do automatically |
|---|---|---|
| **Link expiry** | Stops link use after timestamp | Delete already downloaded files |
| **ACL revocation** | Removes read/edit rights at source | Recall screenshots, attachments |
| **Session/token expiry** | Bounds access session | Delete caches/copies at destinations |
| **Retention expiry** | Triggers lifecycle policy handling | Automatically erase all backups/partners unless implemented |
| **Deletion request** | Requests data disposition under valid conditions | Override legal holds or retention duties |
| **Masking** | Reduces info in outputs | Delete raw data at source |

### 27.1. Retention by purpose, not group name

A project export may carry its own expiration; transactional source data may require retention under other bases. Never assume "Internal keeps forever" or "Confidential deletes in 7 days." Policy must reflect purpose, start milestones, obligations, and exceptions.

### 27.2. Project closure and offboarding

When projects close or staff leave teams:

1. Revoke group/role/JIT grants and privileged links.
2. Review shared files/portals/APIs/dashboards.
3. Identify manageable exports/downloads and copies.
4. Check service accounts/bots still holding permissions.
5. Apply retention/deletion or ownership transfer per policy.
6. Record evidence and review permissions that cannot be revoked technically.

### 27.3. Backups/restores

Old snapshots can restore broad ACLs or validly deleted data. After restores, **reapply current permissions, labels, deletion states, retention, and group memberships** before exposing to users.

### 27.4. Legal hold

When approved preservation orders exist, in-scope data must be retained under valid conditions even after routine access is revoked. Holds are never justification to open data to all staff.

## 28. Logs, audits, caches, and test environments

### 28.1. Sufficient accountability without retaining excess data

Illustrative event:

~~~json
{
  "share_decision_ref": "SHARE-2048",
  "asset_ref": "orders.delivery_contact",
  "recipient_scope": "active_support_ticket_assignees",
  "purpose_code": "RESOLVE_ASSIGNED_TICKET",
  "action": "VIEW",
  "field_profile": "MASKED_CONTACT",
  "policy_version": "v3",
  "result": "EFFECTIVE"
}
~~~

Never log raw phones, addresses, secrets, message bodies, or full datasets in audits. **Asset references and recipient scopes can still link to people**, so audits also need permissions and retention.

### 28.2. Logs/traces can break minimization

An API may mask properly before sending while APM middleware logs full requests/responses pre-masking. That causes **observability systems to receive broader data than users need**. Filter at source, enforce field allowlists, and test actual sinks.

### 28.3. Caches can mix permissions across groups

If cache keys use only `order_ref`, responses built for raw-read users can be served to masked-only staff. Caches must key on tenant, principal scope, field profile, policy version, and expiry—or avoid shared raw caches.

### 28.4. Test data does not lower sensitivity labels

Copying production databases to QA/dev exposes real data to many engineers. Prefer synthetic data or linkability-assessed transforms. When real data is unavoidable, enforce scope, permissions, purpose, retention, and cleanup of snapshots/logs/CI artifacts.

### 28.5. Exports and alerts to other tools

A DLP/incident alert can copy payload excerpts into emails/chat/tickets. Protect these channels with dedicated policies, avoiding extra copies merely for investigation.

## 29. Testing internal sharing permissions

Tests must inspect **actual effective access**, not just the Share button state in the UI.

| Test case | Expected result |
|---|---|
| User outside granted group | Cannot view asset |
| User in authorized nested group | Handled accurately per group expansion decision |
| Guest added to sensitive group | Blocked or routed to review per policy |
| Departed employee with active session | Cannot retain unauthorized access |
| Group gains members post-share | Effective access re-evaluated |
| Folder inherits broader rights than file | Broad scope detected; never assumed restricted |
| Selecting "organization-wide link" for Confidential | Disallowed if policy requires small group |
| Anonymous link forwarded | Grants no rights outside approved scope |
| Expired link | Cannot grant new access |
| File downloaded before revocation | Logged as copy requiring separate handling |
| Support switches `order_ref` to another tenant | Deny entire record |
| Support requests cleartext phone without active ticket | Denied or masked per policy |
| Analyst attempts drill-down to raw customer rows | Blocked without separate permission |
| Client tampers with `purpose=SECURITY_AUDIT` | Backend ignores self-asserted value |
| `VIEW`-only user calls export endpoint | Exports have separate policy and may be denied |
| Infra admin accesses content without task | SoD/break-glass and audit enforced |
| API serializer adds new field | Field allowlist prevents emission |
| Email has Restricted attachment, Internal body | Scope reflects attachment; never downgraded |
| File moved to folder with new inherited ACLs | Policy detects/reviews effective readers |
| Group permission revoked | Caches/indexes/sessions reviewed/revoked |
| Chat link preview contains sensitive info | Not exposed to unauthorized viewers |
| XLSX export contains hidden sheet | File inspected prior to sharing |
| BI dashboard has small group | Not auto-released if inference possible |
| RAG chatbot retrieves cross-tenant | Unauthorized docs excluded from model context |
| Policy service times out | Never fails open to share-to-all |
| App logs raw payload on denied share | Test catches and blocks log leak |
| Source data deleted while share index remains | Deletion and index cleanup verified |
| Old ACL backup restored | Current policies/permissions reapplied |
| Project closed with lingering links | Stale grants detected and revoked |

### 29.1. Test data with synthetic sentinels

Create two tenants, support groups, guests, contractors, and synthetic files with distinct markers. Test sharing, downloads, link forwarding, resharing, search, and exports; search for sentinels in **responses, files, logs, alerts, traces, and caches**. Never use real customer records to test for leaks.

### 29.2. Negative and positive tests

- **Negative:** unauthorized principals receive no data, not even masked views for wrong records.
- **Positive:** tasked staff receive **exact minimal data** to work; policies must not block all legitimate workflows.
- **Temporal:** permissions expire on assignment/project end.
- **Propagation:** ACL, identity group, and downstream changes propagate accurately.

## 30. Monitoring and governance metrics

| Metric | Meaning |
|---|---|
| Share of shares scoped to specific recipients | Measures trend toward recipient minimization |
| Count of organization-wide/anonymous links | Detects overly broad sharing |
| Groups with guests/contractors holding sensitive access | Examines identity boundaries |
| Expired permissions still effective | Detects access creep |
| Share of shares with defined purpose and asset scope | Assesses record completeness |
| Bulk exports by role/team | Tracks large-copy creation |
| Out-of-scope reshares | Detects permission sprawl |
| Unreviewed new fields | Schema-drift leak risk |
| Incidents from wrong recipient/group | Measures scope failures |
| Raw files persisting at recipients post-purpose | Measures lifecycle quality |
| Effective-permission test pass rate | Measures enforcement effectiveness |
| On-time offboarding revocation rate | Reduces stale permissions |
| Assets lacking owner/retention | Governance blind spots |
| JIT raw-field access counts | Evaluates demand and anomalies |
| Share decisions revoked/modified | Tracks decision quality |

**Do not make "reducing share counts" the sole goal.** Organizations need data exchange to operate; success means **necessary data reaches the right people at the right time without unnecessary expansion**.

### 30.1. Periodic access reviews

Review whenever staff change teams, contractors end contracts, files change labels, groups add guests, or data enters new purposes. Restricted access may warrant shorter review cycles per internal policy.

### 30.2. Analyzing access anomalies

Signals like bulk downloads after hours, groups granted whole-store access, or repeated link forwarding may merit investigation. Never conclude violations from one signal alone; verify actual purpose and permissions.

## 31. Internal mis-sharing incidents

A common incident: an analyst saves a Confidential file into an Operations folder with broad inherited ACLs including guests or unrelated departments. Even without hitting the internet, **it is still out-of-scope sharing**.

Suggested response steps:

1. **Stop propagation:** revoke links, restrict folders/files, disable exports, or close channels where appropriate.
2. **Scope exposure:** asset/version, label, storage locations, direct/inherited permissions, actual recipients.
3. **Inspect history:** who read, downloaded, forwarded, copied, edited, or exported data.
4. **Isolate copies:** email, chat attachments, browsers/caches, local downloads, search indexes, archives, backups.
5. **Assess C/I/A and obligations:** info types, affected subjects, recipients, and purposes.
6. **Coordinate contacts:** Data owner, Security, Privacy/Legal, and custodians per workflow.
7. **Remediate:** revoke, delete/restrict controllable copies, require recipients to handle under appropriate terms.
8. **Check credentials:** if real secrets or tokens leaked, assess revocation/rotation and access logs.
9. **Fix design flaws:** default sharing, inherited ACLs, broad groups, missing membership reviews, or missing DLP.
10. **Regression tests and evidence:** document what was verified vs. what cannot be fully recalled.

**Revoking ACLs does not prove already-downloaded files were recalled.** Reports must clearly state verified scope and control limits.

## 32. End-to-end scenario: delivery support

Suppose a business has a customer and order database classified **Confidential** under its internal rubric. Data serves three purposes:

- Support team: resolve delivery-related tickets.
- Delivery team: execute assigned shipments.
- Operations analytics: compute on-time delivery rates.

### 32.1. Flawed design

An `Operations` folder is created readable by all staff. The data team exports a CSV with names, phones, addresses, amounts, and notes into that folder, letting teams filter in Excel.

Issues:

- Data exceeds the needs of many viewers.
- No row/field scope by assignment.
- Exported files can be downloaded or forwarded.
- Retention and copies are hard to govern.
- Group membership drift widens scope.
- Audits cannot explain who needed which fields for which tasks.

### 32.2. Scoped design

| Flow | Recipients | Data | Mechanism | Expiration |
|---|---|---|---|---|
| Support | Agents with active tickets | Order ID, status, masked phone | Ticket-scoped portal | Ticket assignment ends |
| Delivery | Operators for active shipments | Needed contact and address | Record-scoped API | Delivery completes or reassigned |
| Analytics | Approved analysts | Daily/regional aggregated reports | BI with field allowlist | Per project/role and policy |
| Security case | Assigned investigator | Minimal metadata/logs | Restricted case workspace | Case closed; handle per retention |

Raw source tables remain protected at the source. A new report may carry its own reviewed classification without downgrading the entire database.

### 32.3. Verification plan

Verify Agent A cannot view Ticket B; operators cannot view unassigned orders; analysts cannot drill down to phones; exports enforce field allowlists; adding guests to groups does not grant automatic access; logs and backups hold no unmanaged copies.

## 33. Common anti-patterns

| Mistake | Consequence | Remedy |
|---|---|---|
| "Same company so anyone can see it" | Violates need-to-know | Scope by task and principal |
| Using All Employees for Confidential | Extremely broad scope | Specific recipients/small groups |
| Checking email domain only | Misses guests, contractors, other legal entities | Verified identity and boundaries |
| Sharing files into inherited-ACL folders | Unintended wider audience | Effective access review |
| Anyone-with-link in internal chat | Link can be forwarded externally | Authenticated recipient-scoped links |
| Groups without owners or expiry | Permission creep | Group governance and reviews |
| Sharing raw CSVs for teams to filter | Excess copies, sensitive fields | Source-side projection/filtering |
| `VIEW` paired with default `DOWNLOAD` | Creates hard-to-revoke copies | Separate action permissions |
| Treating masking as sharing permission | Fails to solve tenant/purpose | Authorize before masking |
| Downgrading Restricted labels to pass DLP | Weakens source protection | Separate controlled sharing/exceptions |
| Admins hold default business access | Concentrates risk | SoD and break-glass |
| Policy YAML without checking real ACLs | Enforcement drift | Verify effective permissions |
| Revoking access without handling downloads | Data persists | Lineage and copy lifecycle |
| Copying raw to BI and hiding in UI | Warehouse still holds raw | Separate data marts/projections |
| RAG filtering after model sees docs | Unauthorized context left source | ACL before retrieval/context |
| Logging decisions without checking recipients | Audit fails to prove scope | Decision + enforcement validation |
| Sharing test data broadly ("not prod") | May hold raw production | Synthetic or reviewed transforms |
| Treating link expiry as deletion | Files persist at source/copies | Separate retention and deletion |
| Securing current file, ignoring version history | Old contents remain accessible | Review history, separate release copies |
| Treating tenant contractors as staff | Wrong boundary | Authority and contract review |
| Not re-checking groups after adding guests | Scope shifts silently | Membership drift monitoring |
| Treating missing labels as Internal | Releases unassessed data | Appropriate unknown/hold/deny |

## 34. Scenario exercises

### Scenario A — Department folder sharing

Operations puts a Confidential customer table into a folder named `Internal Operations`. The folder inherits workspace permissions containing all staff and one guest.

**Question:** Why can we not conclude data is shared strictly internally?

**Hint:** Inspect effective ACLs, group expansion, guests, download/reshare rights, purpose, and field scope. Folder names and labels do not enforce authorization.

### Scenario B — Organization-wide link

An employee creates a "people in organization" link to a document with customer contacts and pastes it into a small support chat. The link is not anonymous, yet any employee can open it.

**Question:** Is scope minimal?

**Hint:** No; link permissions exceed the target group. Use links for specific people or small controlled groups, limiting actions and duration.

### Scenario C — Contractor with a company account

A contractor with a corporate-domain email wants to view HR reports from another project. A manager says "they're internal."

**Question:** What must be verified?

**Hint:** Domain accounts do not prove need, authority, legal entity, or contract terms. Verify identity, actual role, purpose, asset label, and sharing conditions.

### Scenario D — BI raw row exports

Analysts can view aggregated charts and also have "Download underlying data" including phones and addresses.

**Question:** What is wrong?

**Hint:** `VIEW_AGGREGATE` differs from `EXPORT_RAW`. Enforce field/row scope and action controls at the API/export layer, not just UI.

### Scenario E — Guest enters a nested group

A file is granted to Group A. Later, Group B containing guests is nested into Group A.

**Question:** Must a new sharing decision be triggered?

**Hint:** Effective permissions expanded. Monitor membership drift, verify new recipients, and review/revoke per policy rather than relying on the original grant.

### Scenario F — Link expired while file sits on disk

Staff revoke permissions after a project. Earlier, someone downloaded a CSV with contacts to a personal laptop.

**Question:** Are revocation and data handling complete?

**Hint:** No evidence regarding the copy. Check device policies, download audits, retention, deletion/restriction under valid authority/obligations; never claim revocation deletes downloaded files.

### Scenario G — DLP misses images

An internal email attaches a screenshot of a customer table; DLP scans only text and raises no alert.

**Question:** Can the send be assumed safe?

**Hint:** No. Scan coverage was incomplete; verify attachments/images, recipients, purpose, and permissions. Never treat "no match" as approval.

### Scenario H — Sharing with an internal chatbot

IT wants a chatbot to index all company documents so "anyone can find anything," filtering answers by role afterward.

**Question:** Where is the risk?

**Hint:** Retrieval/context may already include out-of-scope data before output filtering. Apply ACL/tenant/record filters before retrieval and check documents against actor permissions.

### Scenario I — Downgrading labels for collaboration

A team wants to change a Confidential table to Internal so Finance staff in another team can use it easily.

**Question:** Should the label be downgraded?

**Hint:** Not merely for sharing convenience. Assess purpose, genuinely needed fields/records, and grant scoped permissions/controlled views; preserve source labels.

### Scenario J — Linkability in reports

A report shows only hourly order counts by neighborhood; one cell has a single buyer. The team wants to share it organization-wide.

**Question:** Can it be treated as an anonymous aggregate?

**Hint:** Not yet; assess small groups, auxiliary info, repeated queries, drill-downs, and recipient scope. Coarsening time/area before sharing may be needed.

### Scenario K — Over-privileged service account

An internal service needing only order status receives a DB token with `SELECT` on all columns and full-customer export privileges.

**Question:** What must be narrowed?

**Hint:** Workload identity, record predicates, field projections, actions, rates, timing, secret rotation, and audit. Private networks do not replace authorization.

### Scenario L — Incomplete offboarding revocation

An employee transfers departments yet stays in a customer-data sharing group. HR updated their role, while wiki ACLs stayed unchanged.

**Question:** What is the operational weakness?

**Hint:** Provisioning/deprovisioning and group/ACL sync are out of sync. Trigger reviews on role changes and check effective access, sessions/tokens/caches, and residual rights.

## 35. Internal sharing scope implementation checklist

- [ ] Data inventory, asset ID/version, owner, and source labels exist.
- [ ] C/I/A and obligation tags assessed within actual scope.
- [ ] Purpose clearly defined prior to opening permissions.
- [ ] Managed internal users distinguished from users permitted to view specific data.
- [ ] Employees, contractors, guests, legal entities, and service accounts verified.
- [ ] Recipients identified by verified identity, not merely email domains.
- [ ] Specific principals/small groups preferred over organization-wide based on risk.
- [ ] Direct ACLs, inherited ACLs, nested groups, links, and high-privilege admins evaluated.
- [ ] Group owners and membership-change reviews governed.
- [ ] Server-verified row/tenant/assignment scope enforced.
- [ ] Field allowlists and projections applied prior to sharing.
- [ ] Omit/aggregate prioritized when recipients do not need raw data.
- [ ] Masking does not replace authorization or automatically anonymize data.
- [ ] `VIEW`, `EDIT`, `DOWNLOAD`, `EXPORT`, `SHARE`, `RESHARE`, and `ADMIN` distinguished.
- [ ] Expirations/review triggers enforced on JIT, guest, and project permissions.
- [ ] Client-asserted purpose/role/tenant not trusted.
- [ ] Labels never downgraded merely to bypass DLP.
- [ ] Actual link types, anonymous settings, recipients, and expiries verified.
- [ ] Email groups, quoted threads, attachments, screenshots, and link previews reviewed.
- [ ] Policies cover APIs, databases, BI, events, search, and AI/RAG.
- [ ] Cross-tenant retrieval blocked before inserting data into model contexts.
- [ ] Policies govern raw exports, bulk downloads, and derived data.
- [ ] Audit metadata recorded without copying unneeded raw payloads into logs.
- [ ] Caches, APM, crash/debug logs, alerts, and CI artifacts checked.
- [ ] Data lineage covers exports, copies, dashboards, emails, and archives.
- [ ] Retention/deletion based on purpose and obligations, not inferred from group/label names.
- [ ] Revocation never mistaken for deleting downloaded copies.
- [ ] Backup restores reapply current ACLs, labels, deletions, and retention.
- [ ] Test/dev prioritize synthetic or reviewed transformed data.
- [ ] Effective access, nested groups, guests, expired links, exports, and logging tested.
- [ ] Access creep, group drift, and expired permissions monitored.
- [ ] Incident response process exists for internal mis-sharing.
- [ ] Owner/approver/custodian and approval, enforcement, and review evidence recorded.

---

**Key takeaway:** **Internal sharing scope** bounds **recipients, records, fields, actions, purposes, duration, and channels** during intra-organizational data sharing. "Internal" never means all staff or all tenant accounts may view data; inspect **effective permissions, group memberships, guests, inherited rights, and released copies**. Prioritize minimal data and task-based access, enforce at sources/APIs/file services, preserve accurate labels and obligations, check DLP/logs/caches, and manage **retention, revocation, deletion, and backups** across the full data lineage.
