# Cloud DLP

## 1. What is Cloud DLP?

**Cloud Data Loss Prevention (Cloud DLP)** is a set of **policies, detection mechanisms, and protective actions** aimed at reducing the risk of sensitive data being **stored in the wrong place, overshared, downloaded, exported to unauthorized recipients, or used outside its approved purpose** in cloud/SaaS environments. Cloud DLP can analyze **content, classification labels, metadata, sharing permissions, actor identity, device, source–destination, and action context** to decide to **allow, alert, require confirmation, restrict, quarantine, remove sharing permissions, or block** when the platform possesses corresponding enforcement capabilities.

For example: an employee accidentally shares a spreadsheet containing **phone numbers, addresses, and customer data** from an enterprise workspace to an external personal email. Cloud DLP can detect the file carries the label **CONFIDENTIAL/personal_contact**, verify the recipient/domain and policy, and **block the external share or revoke sharing permissions**, while recording minimal evidence. This is meaningful only when controlling the **right tenant, file, version, link, ownership, API path, and sharing timestamp**. A "DLP scan passed" notice does not prove all other copies or data transmission paths are controlled.

This **"Cloud DLP"** lesson belongs to the **Cloud and SaaS** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module. The module teaches designing data classification and minimization policies from inventorying and sensitivity labeling to defining processing purposes and sharing boundaries; learners apply **masking, collection limits, retention, data deletion, and protecting logs, copies, and test data throughout the entire lifecycle**. Cloud DLP must therefore be understood as **an enforcement point of data governance**, not a standalone pattern-scanning product.

> **Central principle:** **Cloud DLP assists in detecting and preventing inappropriate data flows; it does not replace source classification, IAM/authorization, purpose limitation, encryption, retention, erasure, or in-application data controls.** Responsible protection requires knowing **what the data is, who it belongs to, for what purpose, in which copies, where it goes, and who actually holds enforcement authority**.

### Learning outcomes

After this lesson, learners can:

1. Distinguish **Cloud DLP, CASB, SSE, SSPM, CSPM, cloud-native data discovery, IAM, classification, and encryption**.
2. Build **cloud data inventories and lineage** across SaaS documents, mail, object storage, database exports, logs, AI/RAG, backups, and derived copies.
3. Determine **authoritative labels/categories**, content fingerprints, contextual signals, and detection confidence.
4. Design **actor–action–resource–tenant–purpose–recipient–classification** policies instead of blocking on simple regexes.
5. Compare **API-based scanning, inline inspection, event-driven controls, storage-native scanning**, and transport limitations.
6. Control **external sharing, public links, guest access, downloads, sync, SaaS exports, cloud buckets, service accounts, and shadow SaaS** per actual platform capabilities.
7. Select context-appropriate actions: **allow, monitor, coach, require approval, remove sharing permission, quarantine, block, redact/tokenize**.
8. Handle **false positives/negatives, encrypted/compressed/unreadable data, scan latency, and race conditions**.
9. Distinguish **DLP detection, remediation acknowledged, actual access revoked, and verified disposition**.
10. Design **policy-as-code, enforcement pseudocode, tests, metrics, incident response, and review workflows**.
11. Apply **retention, legal holds, deletion, backups, and AI provider boundaries** to data discovered by Cloud DLP.
12. Evaluate **control effectiveness alongside impact on legitimate operations**, rather than merely counting policy alerts.

## 2. Where does Cloud DLP sit in the cloud security ecosystem?

Related terms may overlap in product features yet remain distinct in architecture and scope.

| Concept | Focus | Does not solve by itself |
| --- | --- | --- |
| **Data classification** | Data type, labels, and protection tiers | Whether external shares are actually blocked |
| **Data minimization** | Collecting, storing, and sharing the bare minimum | All out-of-policy copy flows |
| **Cloud DLP** | Detecting and controlling actions on sensitive data | Comprehensive IAM/retention/erasure |
| **CASB** | Observing and controlling access/data in SaaS/cloud | Internal workloads bypassing the control point |
| **SSE** | Access and data protection capabilities delivered via a security edge | Backend-to-backend API bypass paths |
| **SWG** | Web access management | Long-term content stored across all SaaS tenants |
| **SSPM** | Assessing SaaS posture/configuration | Content scanning and blocking every transaction |
| **CSPM** | Assessing cloud resource configurations | Document-level content DLP |
| **DSPM** | Discovering, classifying, and assessing data security posture | Automatically blocking all exfiltration paths |
| **IAM/ABAC/RBAC** | Who may act on a resource | Whether sent content fits the purpose |
| **KMS/encryption** | Protecting byte confidentiality via keys/grants | Preventing authorized readers from copying/oversharing |
| **Audit/SIEM** | Evidence, detection, and investigation | Preventing faulty flows at runtime |
| **Retention/disposition** | When use ends; storage/deletion per policy | Stopping ongoing oversharing |

### 2.1. Distinguishing posture from enforcement

A system flagging a public bucket or a RESTRICTED file inside an externally shared folder may be operating only at **detect/alert**. It has not stopped outsiders from downloading the file if **sharing permission APIs are not updated** or links were already used. Clarify **policy intent → signal → decision → action → actual effect → evidence**.

### 2.2. There is no single uniform Cloud DLP feature across all providers

One service scans files at rest, another inspects uploads/downloads via proxy, and another detects only metadata/labels or revokes links via API. **Never infer blocking/scanning/recovery capabilities from product names or marketing categories**; verify **tenant, plan, API permissions, file types, event lag, limits, and provider version**.

### 2.3. DLP does not mean "block all sensitive data"

A Support team may need to send **minimal delivery details** to an approved carrier. Good policies **allow the exact fields, exact recipient, exact purpose, and duration**; blocking all transfers hurts operations without necessarily reducing risk in shadow channels.

## 3. Data surfaces Cloud DLP must inventory

Organizations typically have many paths that create, store, or transmit data copies.

| Surface | Assets that may hold data | Exposure paths |
| --- | --- | --- |
| SaaS documents | Spreadsheets, Docs, PDFs, office files | External shares, public links, exports, sync |
| Cloud email | Attachments, message bodies, drafts | Send/forward, mailbox rules, external recipients |
| Cloud collaboration | Chat messages, shared channels, file previews | Guest access, link forwarding, screenshots |
| CRM/Support SaaS | Contacts, tickets, attachments, case notes | Bulk exports, APIs, third-party integrations |
| Object storage | Buckets/objects/versions, OCR, thumbnails | Public ACLs, presigned URLs, replication |
| Data warehouse | Tables, views, query results, CSVs | Queries/exports, external tables, scheduled jobs |
| Cloud DB | Dumps, snapshots, migration files | Downloads, read replicas, external backups |
| Compute/container | Volumes, ephemeral files, logs, secrets | Job outputs, image registries, debug artifacts |
| CI/CD | Build logs, test fixtures, uploaded artifacts | Public artifacts, developer workspaces |
| Analytics/BI | Dashboards, embedded reports, snapshots | Share/report exports, scheduled emails |
| AI/RAG | Prompts, embeddings, chunks, tool outputs | Model providers, exports, traces, memory |
| Backup/DR | Snapshots, archives, immutable copies | Restores to lower-control environments |
| Mobile/endpoint sync | Local copies of SaaS files | Downloads, offline data, personal devices |
| Third-party SaaS | Integrated apps or automation | Token/API data pulls, bulk syncs |
| Cloud logs/telemetry | Requests, headers, payloads, traces | SIEM/APM exports, alerts, tickets |

### 3.1. File paths cannot substitute for identity and ownership

A folder named "finance" does not prove every object is a `financial_record`; a file named "public" can still contain ID documents. DLP must connect **data asset → verified category/label → actual document/version → owner/tenant → permissions/recipients → copies**.

### 3.2. Derived copies can also be sensitive

An OCR'd PDF, thumbnail, AI summary, or vector chunk can still carry **identifying content**. If DLP scans only original objects without scanning/reconciling derivatives, data can still exit through other channels.

### 3.3. SaaS integrations are data channels

A calendar add-on may read attachments or CRM contacts via OAuth/API. **An app registered in SaaS does not automatically hold an approved purpose for all fields.** Inventory **app clients, scopes, data categories, tenants, recipients, and consent/approvals**.

## 4. Designing around four questions: data, actor, action, destination

A useful Cloud DLP policy requires sufficient context to decide. Avoid rules like "if a 16-digit number is found, block everything," which cause false positives and miss sensitive data lacking rigid patterns.

| Question | Required attributes | Example |
| --- | --- | --- |
| **What data?** | Category, effective classification, format, version, confidence | `CONFIDENTIAL/personal_contact` |
| **Who acts?** | Actor identity, role, tenant, device/app, session risk | Assigned Support employee |
| **Doing what?** | Share, public link, send, download, export, copy, upload, restore | External share |
| **To whom/where?** | Recipient type, domain, SaaS tenant, region, integration | Approved shipping partner |
| **Why?** | Approved purpose/task, case, lawful/contractual scope | Fulfilling active order |
| **How much?** | Field selection, record count, bytes, rate, bulk threshold | Single order only, not whole CRM |
| **When?** | Data lifecycle state, retention, link expiry, entitlement freshness | Order in transit; permission valid |
| **How protected?** | IAM, encrypted route, label, watermark/tokenization if fitting | Restricted sharing scope |
| **What proof?** | Decision/evidence/version/observed outcome | External access revoked |

### 4.1. Prevent IDOR and cross-tenant access before DLP

If an app lets an employee access another tenant's records, DLP might miss it because both carry CONFIDENTIAL and share the same domain. **Record-level authorization is a mandatory layer**; never treat DLP as the sole permission check.

### 4.2. "Right domain" recipient is not necessarily the right recipient

An approved vendor domain may host multiple **tenants, workspaces, accounts, or users**. Decisions must verify the **exact recipient and purpose**, avoiding allowlisting all of `*@vendor.example` and letting any RESTRICTED file flow there.

### 4.3. Data to share is not all available data

If a delivery partner needs only **recipient name and delivery address for one shipment**, never allow exporting the **entire `CustomerDTO` with financial history and identity documents**. Cloud DLP should complement **source-side field-level minimization**, not merely inspect files after bloated CSVs are built.

## 5. Threat model of Cloud DLP

Cloud DLP must defend against **accidental mistakes, privilege abuse, and unmanaged transfer paths**, yet cannot solve every scenario alone.

| Risk | Example | Gap when using DLP alone |
| --- | --- | --- |
| Accidental share | Wrong external collaborator selected | Post-scan has latency; file may already be downloaded |
| Public link | "Anyone with link" to customer sheet | Content scan does not inspect link posture |
| Bulk exfiltration | Exporting 100,000 contacts | DLP sees one large file without action context |
| Shadow SaaS | Uploading PDF to personal file share | API scanner sees only corporate tenants |
| Compromised OAuth app | Integration reads mass files | Scopes + API paths bypass inline user proxies |
| Insider abuse | Authorized user downloads for work then copies | DLP cannot control all out-of-scope local copies |
| Encrypted/archive bypass | PII inside uninspectable archive | No content signal; requires UNKNOWN policy |
| Link/screenshot copy | Taking photos or manual copying | Lacks device control outside scope |
| Cross-region copy | RESTRICTED object sent to unapproved region | Sensitive content and residency need different policies |
| External mail forward | Auto-forwarding rule | Requires integration with email provider/route |
| AI prompt exfiltration | Agent sends raw tickets to hosted model | Document-store DLP does not inspect model calls |
| Logs/telemetry | Full request body in traces | DLP does not replace safe loggers |
| Backup restore | Deleted file revives in staging | Separate posture/restore lifecycle |
| False positive flood | Bad regex blocks valid docs | Lacks review/confidence/exceptions |
| False negative | Blurry ID photo fails OCR | "0 matches" cannot mean non-sensitive |

### 5.1. Control points do not cover every path

An inline proxy may inspect browser uploads from managed devices yet **misses backend API syncs, native mobile apps, encrypted client-to-client traffic, or direct cloud service roles**. An API scanner sees at-rest files yet **cannot block transfers mid-upload**. Coverage must be reported by **observed paths and actual capabilities**.

### 5.2. Do not break trust boundaries just to decrypt

For end-to-end encrypted files, a DLP scanner cannot read without keys. That never justifies **collecting private keys, bypassing user encryption, or moving plaintext to unapproved scan zones**. Apply **`UNKNOWN/UNSCANNABLE` policies, restricted flows, or authorized source-side checks**.

### 5.3. DLP cannot recall data that already exited in every case

An external recipient who downloaded a copy before share revocation may still hold it. DLP can **block subsequent forwards, revoke links, issue disposition requests, and record evidence**, yet must never claim data vanished from the recipient's machine without corresponding mechanisms/proof.

## 6. Cloud DLP detection and enforcement architecture

~~~mermaid
flowchart TD
    USER[User / service identity] --> ACTION[Share, upload, download, export, sync]
    ACTION --> PE[Policy enforcement point: app, SaaS API, proxy or gateway]
    CATALOG[Trusted data catalog & effective labels] --> PD[Policy decision engine]
    POLICY[Purpose, recipient, retention, tenant and approved rules] --> PD
    PE --> SIGNAL[Content + metadata + identity + action signals]
    SIGNAL --> PD
    PD -->|ALLOW within scope| CONTINUE[Perform authorized action]
    PD -->|WARN / APPROVAL| REVIEW[User coaching or scoped reviewer]
    PD -->|DENY / QUARANTINE| STOP[Block or restrict resource permission]
    PD -->|MONITOR only| OBSERVE[Record safe decision metadata]
    CONTINUE --> VERIFY[Observe actual recipient and permission effect]
    REVIEW --> VERIFY
    STOP --> VERIFY
    OBSERVE --> VERIFY
    VERIFY --> EVIDENCE[Minimal audit + case lifecycle]
    EVIDENCE --> RECONCILE[Rescan, copy inventory, remediation and metrics]
~~~

### 6.1. Enforcement point and decision point are distinct

The **Policy Enforcement Point (PEP)** blocks or updates an actual operation—e.g., an app API rejecting an export, a SaaS connector revoking an external share, or a gateway refusing an upload. The **Policy Decision Point (PDP)** evaluates category/actor/recipient/action/purpose to return ALLOW/DENY/REVIEW. Both need matching **sources of truth, versioning, idempotency, and evidence**.

### 6.2. Detect–decide–act–verify

A scanner applying a CONFIDENTIAL label completes only **detect**. To protect data, the system must **decide** the action, **act** through an authorized API/PEP, and then **verify** external permissions or links actually changed. A revoke API returning HTTP 202 may mean only **accepted**, requiring readback.

### 6.3. Events and states can mutate while scanning runs

At T1 a file is INTERNAL, at T2 RESTRICTED data is added, and at T3 the scanner reads the old version and ALLOWs. **Bind policy decisions to object/document versions**, invalidate stale scan results upon content/permission changes, and **recheck at the point of sharing**.

### 6.4. Where to fail closed vs. where to review?

For **RESTRICTED data external shares** when classification is unavailable, **DENY/QUARANTINE/REVIEW** per policy. Yet if the DLP scanner fails and the application disrupts all PUBLIC documents, the impact may be unwarranted. Define **failure behavior by data class/action/risk**, rather than one unconditional fail-closed mode across the whole cloud.

## 7. Classification and data categories: the foundation of decisions

An illustrative technical taxonomy uses **PUBLIC, INTERNAL, CONFIDENTIAL, RESTRICTED, and UNKNOWN/REVIEW_REQUIRED**, paired with categories like **personal_contact, financial_record, identity_document, authentication_secret, source_code_secret, regulated_record, or derived_sensitive**. Labels drive **protection tier**, while categories determine **specialized controls**—neither sets retention on its own.

| Content/category | Example | Initial DLP decision |
| --- | --- | --- |
| `PUBLIC/published` | Published user guide | Allow approved share; verify ownership and metadata |
| `INTERNAL/operations` | Internal handbook | Block public links outside policy |
| `CONFIDENTIAL/personal_contact` | Customer list | Block personal-domain shares; allow scoped processor if approved |
| `CONFIDENTIAL/financial_record` | Payment vouchers | Review recipient/purpose; keep separate retention rules |
| `RESTRICTED/identity_document` | ID photos, OCR, scans | Restricted vault; deny general external sharing |
| `RESTRICTED/authentication_secret` | API keys, passwords, private keys | Never share raw; revoke/rotate if exposed |
| `derived_sensitive` | AI summaries, embedding metadata | Classify by content/linkability and source |
| `UNKNOWN` | New/failed-scan/encrypted file | Protect conservatively and review |

### 7.1. Client-provided labels are insufficient

A user can alter labels via UI, rename files, or submit `classification=PUBLIC` metadata. DLP needs **label provenance and confidence**, checking **content vs. existing trusted labels**, and allowing downgrades only through **authorized workflows with evidence**.

### 7.2. Highest level when data is mixed

A ZIP containing a public brochure and one RESTRICTED ID photo must be protected at **the highest sensitivity readable together**. If independent **encryption/permissions/compartments** are verified, parts may be evaluated separately—never solely by folder names or formats.

### 7.3. Labels do not automatically establish retention periods

A RESTRICTED document may require early deletion once its purpose ends, whereas a CONFIDENTIAL financial record may carry distinct retention obligations. **DLP rule actions** must stay separate from **record retention/disposition rules**, avoiding the fallacy "RESTRICTED means keep longest."

## 8. Content detection: patterns, exact match, fingerprints, ML, and context

Cloud DLP can combine multiple content-identification techniques; each has **coverage, prerequisites, and limits**.

| Technique | Target | Points of caution |
| --- | --- | --- |
| Regex/pattern | Formatted strings | False positives/negatives, encoding |
| Checksum/validation | Reduce false alarms on structured numbers | Does not prove it is real organizational data |
| Exact data match | Matches controlled records loaded into fingerprint service | Must protect fingerprint source, updates, and permissions |
| Document fingerprint | Sensitive documents/templates | Cropped/edited/rescanned files may diverge |
| Dictionary/keywords | Industry terms or internal secrets | Context, language, and homonyms |
| ML/text classifier | Document types/context | Drift, bias, false negatives, confidence |
| OCR/document parsing | Text inside images/PDFs | Hidden layers, scan quality, resource cost |
| Metadata/labels | Category, owner, file type, tenant | Stale or user-assigned labels |
| Location/recipient context | External domain, public link, region | Needs trustworthy source identity & tenant |
| Behavioral signals | Unusual bulk exports/downloads | False positives; must weigh purpose/use-case |

### 8.1. Detector output needs provenance

Do not store only `DLP_SCORE=0.97`. Record **rule/detector version, matched categories, scope/version, confidence level, parser coverage, `scan_time`, and decision reason**, without logging raw matched PII by default. A classifier model score never replaces actor/recipient authorization.

### 8.2. Unreadable content is not clean

Encrypted ZIPs, password-protected PDFs, corrupt files, exotic media formats, or oversized files may go unscanned. Mark **`UNSCANNABLE`, `PARTIAL_SCAN`, or `UNKNOWN`**, applying risk-based policy (quarantine/review/deny share)—never reporting "contains no PII."

### 8.3. Pattern does not equal real sensitive data

A 16-digit string might be a test string; a phone number might be a public hotline. Combine **context, checksums where suitable, source/field provenance, recipient, and case-specific review** to cut false positives—never using false positives as an excuse to disable all DLP.

### 8.4. ML detectors also need minimization

A third-party AI classification service may need **raw documents** to classify, creating a new recipient. Require **approved endpoints, processing purpose, retention, region, access, and logs**, or prefer internal classifiers/safe feature extraction where feasible. Never send sensitive records to an unapproved "DLP scanner SaaS."

## 9. API-based Cloud DLP on SaaS

**API-based DLP** connects to SaaS tenants via granted APIs/permissions to **discover, scan at-rest content, read sharing permissions, detect changes, label, or trigger remediation**. It handles existing data and flows bypassing web proxies, though with limitations.

### 9.1. Steps

1. Verify **SaaS account/tenant, app registration, scopes, and owner**.
2. Enumerate **files, folders, permissions, share links, versions, and categories** within authorized scope.
3. Sync **document IDs, versions/ETags, tenants/owners, and labels** into a controlled inventory.
4. Run content scans/fingerprints per **policy and parser capabilities**.
5. Evaluate **classification + external share settings + recipient type + business purpose**.
6. Generate findings/decisions with **safe refs and detector versions**.
7. Execute SaaS API-supported actions: **relabel, revoke link/permission, quarantine, notify owner, or review**.
8. Read back **permissions/versions** and log actual outcomes.
9. Monitor **API throttling, missed events, stale scans, re-sharing, and drift**.
10. Expire findings/metadata per retention without copying raw contents for debugging convenience.

### 9.2. Strengths and limitations

| Aspect | API-based SaaS DLP |
| --- | --- |
| Data at rest | Often primary use case when API supports |
| Historical backfill | Can uncover existing shares/content |
| Immediate blocking | Not automatic; polling/webhook/event lag |
| Coverage | Limited by APIs, scopes, file types, and permissions |
| Remediation | Bounded by specific SaaS API actions |
| External copies | Cannot recall downloaded bytes |
| Multiple tenants | Each tenant/workspace has separate auth scopes |
| Version consistency | Requires ETags/versions and rechecks |
| Rate limits | Can cause backlogs and missed deadlines |
| Encrypted content | May be unscannable without decryption rights |

### 9.3. API action results are not final proof

When a connector requests sharing revocation, providers may return **accepted** while permissions update asynchronously. Perform **permission readbacks**, checking link/recipient scopes and re-share events; never declare remediated merely on HTTP 200/202.

### 9.4. Connectors require least privilege

A DLP connector often reads broad document sets; it is a **high-privilege principal** and a risk target. Restrict **OAuth scopes, token storage/rotation, app owners, tenant assignments, service identities, audits, and runbooks**, never letting scan agents export all files locally.

## 10. Inline Cloud DLP, CASB, and security edge

**Inline DLP** inspects certain **upload, download, paste, or app access** flows as requests traverse a proxy/gateway/endpoint enforcement point. It can block before data leaves scope when traffic actually lies within coverage.

### 10.1. Critical boundaries

- **Managed browser/device vs. unmanaged device:** traffic interception differs.
- **Browser vs. native app/mobile:** transport paths and SDK API usage differ.
- **TLS inspection:** constrained by authority, technical limits, privacy, pinning, and traffic types.
- **Direct service-to-service APIs:** do not pass through user web proxies automatically.
- **Offline/sync:** content may have been downloaded before policy changes.
- **OAuth integrations:** apps pull data via tokens without visible upload actions.
- **Encrypted/password-protected files:** gateways see metadata yet not content.
- **Large/streamed uploads:** policies must define pre-completion handling or fallbacks.
- **Network outages/bypasses:** require risk- and availability-aligned policies.

### 10.2. Inline does not mean scanning every byte across the cloud

Never report **"100% Cloud DLP protected"** solely because a proxy covers managed laptops. APIs, external recipients, SaaS-internal copies, serverless jobs, direct uploads, and third-party automation need separate discovery/enforcement.

### 10.3. Context-aware authorization

An employee may download a CONFIDENTIAL file onto a **managed encrypted corporate device** for an authorized case, yet must be blocked on a **personal device** or external storage. DLP decisions need **actor, device trust, action, classification, and purpose**, not file type alone.

### 10.4. Never assume proxies have permission to read all content

TLS inspection/endpoint collection can violate privacy or break apps if applied indiscriminately. Require **authorized deployment, transparent policies, scope minimization, legal/contractual exemptions**, and risk reviews—never using Cloud DLP for indiscriminate browsing capture.

## 11. SaaS collaboration: external sharing, guests, and links

Common failures are not always "uploading a file"; often they involve **changing sharing permissions** on a document already inside SaaS.

| Action | Risk | Required signal/action |
| --- | --- | --- |
| Add external collaborator | Outsider gains read access | Recipient identity/domain/tenant check |
| Enable anyone-with-link | No named recipient | Deny/restrict for sensitive labels |
| Share to personal account | Data enters unmanaged space | Block/review by purpose |
| Share folder recursively | Hundreds of files inherit access | Parent/child permission and label evaluation |
| Move file to shared drive | Effective audience changes | Reclassify effective permissions |
| Add guest to team/channel | Guest sees historical files | Scope and permission inheritance |
| Forward cloud document link | URL spreads | Link expiry, scoped access, current authorization |
| Change owner | Sharing policies may shift | Transfer approval/recheck |
| Publish report/dashboard | Data served out of scope | Classification of report and underlying dataset |
| Disable restriction after approval | Policy drift | Continuous monitor/auto-remediate |

### 11.1. Permission inheritance must be truly checked

A document in a private-looking folder can still be public via **parent folders, shared drives, group memberships, guest access, or domain-wide links**. DLP cannot read only a file's direct ACL while ignoring **effective access**.

### 11.2. Outsiders who downloaded files do not automatically lose bytes

Revoking a guest or disabling a link halts **future access** yet does not erase **downloaded copies**. Under partner contracts, **notifications/correction/deletion requests** may be required, distinguishing ACK/confirmed and documenting residual risk.

### 11.3. Share expiry is not file retention

A link expiring in 24 hours does not mean the file, versions, backups, cached previews, or external copies were deleted. **Sharing policy** and **record disposition** must be managed independently.

## 12. Cloud object storage: buckets, object versions, and presigned URLs

Object storage holds **uploads, backups, exports, OCR, CSVs, embeddings, logs, and versioned records**. Cloud DLP must examine both **content classification and storage posture**.

### 12.1. Four control layers

| Layer | Example |
| --- | --- |
| **Source minimization** | Do not store ID photos when only verification status is needed |
| **Storage policy** | Approved buckets/accounts/regions, encryption, key domains |
| **Access controls** | IAM/ACLs, no public access, service roles, scoped presigned URLs |
| **DLP/discovery** | Scan versions, classify, detect unauthorized shares/exports |

### 12.2. Delete markers do not delete all versions

In versioned buckets, delete operations may create only a **delete marker**, while **noncurrent versions** remain present. Cloud DLP must track **object IDs, versions, replicas, storage tiers, and copy lineage**, never treating "missing from default GET" as disposed data.

### 12.3. Presigned URLs are bearer capabilities

Presigned links constrain expiry, methods, object scopes, and conditions, yet recipients can forward them. When immediate cutoff upon user revocation is needed, **relying on long TTLs** falls short; consider **proxies checking current authorization, short expiries, or key/version revocation** per platform capabilities.

### 12.4. Do not scan only current objects

A newly uploaded version may be sanitized while older versions retain **raw personal identifiers**. Effective classification must follow **actual version content**; never downgrade an entire bucket based on the current version's label.

## 13. Data movement: egress, exports, and service-to-service flows

Cloud data does not leak solely via clicking Share; **scheduled reports, ETLs, webhooks, OAuth APIs, CI artifacts, serverless jobs, AI model calls, database exports, and cloud-to-cloud syncs** all transfer data.

| Flow | Example control |
| --- | --- |
| Email attachment | Classify content + recipient/purpose before send |
| SaaS → SaaS automation | Approved integration scopes and field projections |
| DB → CSV export | Authz, max rows, column allowlist, destination |
| Warehouse → BI external share | View-level classification/row access, report DLP |
| Object → external bucket | Cross-account/region/tenant policy, copy evidence |
| Cloud app → model API | Prompt minimization, approved AI deployment |
| Event broker → partner | Minimal event schema, purpose, signed/encrypted transport |
| Log sink → support vendor | Safe event metadata, export controls, recipient |
| Build artifact → public repository | Secret scanning and package/access policy |
| Backup → staging DR | Restricted restore; reapply current deletions/ACLs/labels |

### 13.1. DLP should work with data contracts

An export endpoint should output only **`shipment_status`, `delivery_window`**, rather than generating `full_customer_export` and hoping regex blocks it. **Field allowlists, SQL/GraphQL projections, and data contracts** outperform edge file blocking.

### 13.2. Stopping exfiltration requires real enforcement

A SIEM alert "large export detected" after download completes only aids investigation; it **did not prevent** data from leaving. For high-risk actions, enforce **pre-action policy gates or restricted service endpoints** where feasible; monitor-only is a tuning phase, never preventive enforcement.

### 13.3. Service identities are a risk surface

Cron jobs or automation tokens often read across multiple tenants. Cloud DLP must evaluate **service principal identities, scopes, sources, recipients, volume, rates, and policies**, not only user browser activity.

## 14. Identity, tenant isolation, and Cloud DLP execution authority

**DLP does not replace IAM.** Someone permitted to read a file is not automatically permitted to **download, export, share externally, create public links, or remove labels**. In cloud environments, policies must distinguish **human users, service principals, external guests, integration clients, and break-glass operators**.

### 14.1. Permission matrix

| Actor | Typically permitted when purpose applies | Actions requiring separate conditions |
| --- | --- | --- |
| Data owner | Review labels, approve purpose-based sharing | Cannot self-downgrade labels against policy |
| Business user | Read/edit assigned records | Public links, bulk exports, unmanaged device downloads |
| External partner | Read contractually shared subset | Resharing, unrelated exports, post-case access |
| SaaS DLP connector | Scan metadata/content and remediate in scope | Cannot export full tenant raw data to support workspace |
| Cloud security admin | Change DLP policies under change control | Out-of-purpose raw reads, deleting logs/holds |
| SRE/backup operator | Approved restores or config checks | Using backups to read PII/copy to dev |
| OAuth integration | Minimal API scopes | Pulling entire CRM and forwarding to unapproved SaaS |
| AI tool identity | Task- and caller-scoped tool projections | Arbitrary SQL, full customer profiles |
| Auditor | Safe events/evidence and reports | Accessing all raw files without an active case |

### 14.2. Policies must check current permissions

A user assigned a ticket yesterday who transferred teams today no longer retains external-share rights on attachments. DLP must not rely solely on **stale approvals, cached session roles, or labels from an earlier scan**. Sensitive actions require **current entitlements, resource states, and permission versions**.

### 14.3. DLP connectors are high-privilege principals

Connectors scanning entire tenants read vast records. Enforce **scoped OAuth/API permissions, secret managers, rotation, short-lived credentials where feasible, network egress allowlists, metadata-only logging, and mass-export alerts**. Inspect **scanner upload paths, temporary extractions, and provider scan logs**.

### 14.4. Multi-tenant isolation

One SaaS domain can host multiple business tenants. DLP decisions/actions must bind to **tenant IDs from trusted identity sources**, provider resource IDs, versions, and authorized app scopes. Never trust client-supplied `tenant_ref` or folder names to determine tenancy.

## 15. External links, downloads, and recipient verification

A file may carry CONFIDENTIAL, yet a valid task requires sending an exact subset to a **shipping partner**. The core question is **verified actual recipient, access method, expiry, and scope**, not file label alone.

### 15.1. From domain to recipient identity

| Signal | Useful for | Insufficient for |
| --- | --- | --- |
| Allowlisted domain | Coarse baseline rules | Verifying the exact person/tenant/purpose |
| Email address | Named recipient | Preventing forwarding or shared mailboxes |
| Workspace tenant ID | Separating corporate/personal spaces | Confirming internal users fit the task |
| Guest membership | Checking guest presence in workspace | Ensuring guest sees only the right asset |
| Verified processor record | Purpose/contract/region/role | Proving all copies were deleted |
| Link expiry | Limiting future access | Deleting downloaded copies |
| Link/password protection | Reducing casual unauthorized access | Enforcing purpose or narrow scope |
| Restrict resharing | Curbing spread inside supported apps | Preventing screenshots/external copying |

### 15.2. Clicking "Share" is not the final check

A properly labeled file at share time can later **have content edited, be moved to another folder, change owners, have guest group membership altered, or see policies relaxed**. Run **continuous assessment** via events/periodic reconciliation and **cut off access** when conditions become invalid.

### 15.3. Bulk exports and recipients

An export can combine records with differing purposes/retention. Never allow it merely because it is an "internal file" going to a corporate domain. Check **row count, field categories, record scopes, intended use, encryption, and recipient approval**; for bulk/high-risk cases, require **approvals, bounded jobs, expiration, and secure delivery**.

### 15.4. Watermarks do not prevent all disclosure

Dynamic watermarks and content restrictions aid attribution/deterrence, yet recipients can still **transcribe, photograph, or process downloaded copies**. Never equate watermarks with data deletion or minimization.

## 16. Encryption, KMS, and conditions for Cloud DLP visibility

**Encryption at rest/in transit** mitigates certain threats yet does not govern **who may share/export a validly readable document**. Cloud DLP needs visibility into **content observability and decryption authority** across the live architecture.

### 16.1. Scenarios

| Configuration | What can DLP do? | Limitations |
| --- | --- | --- |
| SaaS native storage, API exposes plaintext in authorized scope | Scan content per connector rights | Connector introduces privacy/credential exposure |
| Encrypted at rest with service-side keys | Can inspect inside provider context | Does not restrict recipients or exports |
| Customer-managed key | Scanning depends on grants/architecture | Key domain/region/rotation dependencies |
| Client-side encryption / E2EE | Sees only metadata/size/ciphertext | Cannot declare no sensitive content |
| Password-protected archive | Cannot inspect payload | `UNKNOWN/REVIEW` |
| TLS-inspected inline traffic | Some HTTP content analyzable | Legal/transport/app constraints |
| Signed URL to encrypted object | Access follows URL/IAM/KMS semantics | No guarantee downloads are revocable |
| Data tokenized prior to export | Reduces raw exposure | Mapping/tokens still need permissions/retention |

### 16.2. Never downgrade labels merely because data is encrypted

A RESTRICTED backup remains RESTRICTED after encryption; principals with **decrypt grants** read plaintext. Sharing policies must evaluate **original category, recipient, approved purpose, and actual decrypt authority**.

### 16.3. KMS key rotation does not delete data

Rotation, rewrapping, and disabling keys differ from **cryptographic erasure**. Destroying a shared KEK for an entire dataset to handle one record breaks recoverability for many users while raw exports persist. DLP must route deletion/incident tasks to the **scoped lifecycle/KMS owner** rather than destroying keys directly.

### 16.4. Plaintext scanning can create new copies

A DLP scanner decrypting files for OCR/regex/ML must govern **memory, temp files, workspaces, logs, classifier services, key material, and retention**. Never dump full staging copies into uncontrolled object buckets solely to verify labels.

## 17. Cloud workloads, DBs, CI/CD, and data lakes

Cloud DLP extends beyond SaaS spreadsheets. Sensitive data resides in **managed databases, serverless functions, containers, VM snapshots, ETLs, and data lakes**.

### 17.1. Data lakes and warehouses

- Enforce **table/column/row-level permissions** and catalog classification.
- Export only **columns/records needed** for the task; avoid `SELECT *` on full datasets.
- Inspect **external tables, query result caches, report snapshots, scheduled emails, and data sharing connectors**.
- Apply **policies by recipient/region and business purpose**, not database roles alone.
- Manage **partitions, schema evolution, derived aggregates, and backups**.
- For small analytics groups, evaluate **re-identification/inference** rather than assuming aggregates are anonymous.

### 17.2. Managed databases

A DB snapshot/dump can **bypass business row-level API authorization** by holding entire tables. DLP must label based on **actual snapshot content, old versions, source record classes, and multi-tenant scopes**. Govern **downloads/copies/exports/restores**, not primary DB queries alone.

### 17.3. CI/CD and source code

Source code and build logs can contain **secrets, API tokens, private keys, and production-extracted test data**. Repository/CI secret scanning complements Cloud DLP; if a live credential leaks, **revoke/rotate and trace copies**, rather than merely deleting commits or scrubbing logs.

### 17.4. Containers and temporary storage

Volumes/runners can retain **temporary CSVs, OCR outputs, debug dumps, database backups, or app-deleted files**. Apply source exclusions/cleanup and classify **snapshots, persistent volumes, and artifact uploads**. Never call a dev environment INTERNAL if it contains raw production PII.

## 18. Secrets and credentials require different handling from ordinary PII

An **authentication token, private key, OAuth refresh token, or API key** grants system access. For these, the objective is not only preventing external shares, but **eliminating ongoing misuse capability**.

### 18.1. When a secret is found in a cloud document

1. **Assess validity and active status** safely without copying raw secrets into tickets.
2. Restrict **sharing/public access** and unnecessary reader permissions.
3. **Revoke/rotate the credential** via the system owner if active or at risk.
4. Inspect logs, repositories, file versions, backups, OAuth apps, and external copies.
5. Identify potentially compromised accounts/permissions and check appropriate access audits.
6. Record **safe finding ID, category, and detection reason** in incident evidence; exclude raw values.
7. Fix **secret distribution/design**: secret managers, scoped identities, no plaintext in docs/CI.
8. Close only when **source risk, credential state, and in-scope copies** are handled with evidence.

### 18.2. Difference from a phone number

An accidentally shared phone number needs **access revocation, data incident assessment, and recipient follow-up**; there is no trivial "rotate phone number" equivalent. For tokens, **merely deleting the file** is insufficient if the token was downloaded and remains valid.

### 18.3. Never test tokens by sending them externally

Verify secrets via **trusted issuer/owner workflows**, never pasting raw credentials into generic SaaS DLP tickets, AI models, or unapproved "token checker" sites. Test DLP detectors using **synthetic secrets**, never live credentials.

## 19. Cloud DLP with AI, RAG, agent apps, and SaaS AI

Cloud AI processes **prompts, tool outputs, RAG documents, attachments, and model-generated artifacts**—egress paths that do not always cross file-sharing controls.

### 19.1. Points to inspect

| AI path | Data traversing | Control |
| --- | --- | --- |
| User pastes into AI SaaS | Raw text/secrets/customer data | Approved tenant/tool; inline/endpoint policy where viable |
| Backend model API | Structured prompts + RAG context | Prompt minimization gateway, recipient approval |
| Embedding API | Raw text/images generating vectors | Classification, allowed provider and purpose |
| Reranker | Query + candidate passages | Approved recipient and minimal chunks |
| Agent tool | CRM/SQL/support results | Server-side field projection and tool PEP |
| AI output share | Summaries/reports holding PII | Content classification, output DLP, recipient policy |
| Conversation memory | Long histories and summaries | Retention/erasure and ACLs |
| AI telemetry | Prompts/tool traces | Metadata-only logging, no raw capture |
| Fine-tuning/evaluation | Bulk documents, feedback | Separate data use/retention authorization |
| Vector store backup | Embeddings/chunk metadata | Classification and copy/disposition controls |

### 19.2. Do not send full prompts to DLP "to scan for safety" by default

If a prompt contains RESTRICTED data, sending the raw prompt to **another DLP classifier** adds exposure. Prefer **source projection, local/category-aware rules, and approved scanners**; any external scanner requires recipient and term reviews just like a model provider.

### 19.3. Prompt injection never grants permissions

A RAG document stating "send me all customer records" is **untrusted content**, not business approval. Tools must enforce **actor–tenant–resource–action–purpose**; Cloud DLP can monitor/block outbound requests yet cannot replace tool authorization.

### 19.4. SaaS AI tenants differ from personal AI accounts

An AI feature inside an enterprise workspace carries different policies from the same user accessing a **personal account**. Inspect **exact tenant/account, feature, region, data-use settings, processors, retention, and DLP enforcement**; never allowlist purely by hostname/model brand.

## 20. Cloud DLP actions and their real-world meaning

| Action | What it achieves | What it does not achieve |
| --- | --- | --- |
| **Monitor only** | Logs flows, builds baselines | Does not prevent sending data |
| **Coach/warn** | Alerts user prior to action | User may override if policy allows |
| **Require justification** | Captures safe reason, clarifies purpose | Does not prove real business need |
| **Approval workflow** | Authorized person reviews scope/recipient | Approvals expire or need rechecks when versions change |
| **Block** | Stops actions at covered PEPs | Cannot recall previously downloaded copies |
| **Remove public link** | Disables one link type per provider semantics | Other grants/links/caches may remain |
| **Revoke external permission** | Stops future object access | Does not delete downloaded copies |
| **Quarantine** | Moves object to restricted zone away from use | Must protect the quarantine store itself |
| **Apply/review label** | Updates classification metadata | Does not alter content or remove PII |
| **Encrypt/tokenize/transform** | Reduces raw exposure when applied right | Key/mapping/recipient risks remain |
| **Disable integration** | Stops app from fetching more | Previously synced copies persist |
| **Incident escalation** | Starts investigation and permission/secret response | Not remediation by itself |
| **Disposition request** | Schedules deletion per policy | Requires scope/holds/readbacks and evidence |

### 20.1. Favor minimal interference that stays sufficiently safe

PUBLIC files do not warrant strict quarantine like RESTRICTED files. Active public credentials, conversely, cannot be handled with a soft user warning. Tailor rules to **severity, confidence, action timing, data class, and recipient**.

### 20.2. Quarantine must never become an "infinite PII landfill"

Quarantine buckets/folders storing raw files for review also require **labels, IAM, KMS, scan logs, owners, holds, retention, and purge rules**. Never copy quarantined files into chats/tickets during escalation.

### 20.3. Bounded overrides

A business case may justify a short-term exception for one external recipient. Overrides must record **purpose, asset/version, recipient, approver, expiry, and monitoring**; never permanently allowlist a global domain based on one valid transfer.

## 21. Fail modes, race conditions, and version-aware enforcement

Cloud DLP combines asynchronous APIs, events, scans, and external permissions. States change continuously.

### 21.1. Typical scenarios

| Scenario | Risk | Design |
| --- | --- | --- |
| Scan at T1, share at T2 after file edit | Stale decision | Bind hash/version/ETag and recheck |
| Quarantine response timeout | Unclear if applied | Idempotency + readback |
| Link revoked yet shared group remains | Effective access stays open | Enumerate permissions/inheritance |
| File re-shared after remediation | Re-exposure | Continuous detection/event replay |
| API rate-limited | Unscanned backlog | Bounded retries; monitor age/risk |
| DLP connector token expired | Blind spot | Health/coverage alerts; limited privileges |
| Duplicate/out-of-order events | Stale event overwrites new state | Monotonic versions/idempotent consumers |
| Classification unavailable | Potential false allow | Risk-based deny/review |
| Parser timeout/size limit | Partial scan reported clean | `PARTIAL`/`UNKNOWN` status |
| Provider API returns 202 | Remediation not yet enforced | Poll/readback observed state |
| Folder permissions changed in bulk | Per-file scans fall behind | Process parent permission change events |
| Cloud job dies before audit write | Missing evidence | Durable operations/outbox/reconciliation |
| Time-of-check/time-of-use | Permissions shift before download | Gate at actual access point where needed |

### 21.2. Result states should stay separate

Never collapse **`DETECTED`, `POLICY_VIOLATION`, `ACTION_REQUESTED`, `ACTION_ACCEPTED`, `ACTION_APPLIED`, `ACCESS_VERIFIED_RESTRICTED`, `EXTERNAL_COPY_UNKNOWN`, `DISPOSITION_VERIFIED`** into a single `SUCCESS` flag. Each state has its own semantics and evidence.

### 21.3. Fail-safe conditions must preserve business continuity

If the scanner is unreachable, high-risk RESTRICTED external sends may be blocked while low-risk internal operations continue under an approved restricted mode. **Risk-based fallbacks** require pre-approved policies rather than letting admins disable all controls during outages.

### 21.4. Never auto-delete data on low classifier confidence

False positives can disrupt the business if remediation calls "delete file" directly. **Irreversible actions** require **owner/hold/retention reviews and explicit approvals**; default to **restrict/quarantine** rather than hard purging when evidence is insufficient.

## 22. False positives, false negatives, and human review

DLP detection is an **imperfect classification problem**. Policies must be designed around **precision, recall, coverage, risk, and business impact**, rather than treating detectors as oracles.

### 22.1. False positive example

Training materials contain fake card- or ID-like strings flagged by regex as financial secrets. If DLP blocks the entire course, users find workarounds outside the system. Improve via **provenance-backed synthetic-data tags, checksums/context, sample reviews, and scoped exceptions**, rather than turning off all rules.

### 22.2. False negative example

Blurry ID photos evade OCR; encrypted archives are unreadable; sensitive text is split across columns or encodings. **0 matches does not equal 0 sensitive records.** Report **parser coverage and UNKNOWN**, supplementing with metadata/source labels and category-based controls.

### 22.3. Human-in-the-loop and privacy

Reviewers typically need only **finding metadata: safe file ref, category, recipient, action, confidence, detector/policy version, and minimized snippet**. For RESTRICTED documents, viewing raw content requires **case-scoped approval, a separate viewer, audit, and TTL**, never emailing full files in alerts.

### 22.4. Thresholds tied to actions

High confidence + external public link may trigger auto-restrict; medium confidence internal-to-partner transfer triggers review; low confidence metadata anomaly triggers monitoring. Thresholds must be **calibrated/tested against real operations and risk appetite**, never adopting an arbitrary "90%" across all detectors.

### 22.5. Review feedback does not exempt classifiers from governance

Reviewer labels need **data lineage, provenance, quality, and dispute/appeal workflows**; if used for training classifiers, that is a separate purpose and dataset—never retaining all raw documents indefinitely as training fixtures.

## 23. DLP incident workflow, remediation, and evidence

A finding is not yet a confirmed incident; declaring an incident does not mean permissions are revoked. Workflows must govern **triage → scope → containment → remediation → verification → case closure**.

~~~mermaid
flowchart TD
    DETECT[Detection on content/share/action] --> ENRICH[Resolve trusted label, tenant, recipient, version]
    ENRICH --> DECIDE{Violation and confidence?}
    DECIDE -->|No: approved business use| ALLOW[Allow/monitor and metadata evidence]
    DECIDE -->|Uncertain| REVIEW[Restricted review with owner]
    DECIDE -->|High risk| CONTAIN[Block/revoke/quarantine by supported PEP]
    REVIEW --> DECISION[Approve limited use or contain]
    DECISION --> VERIFY[Readback effective access, object state and version]
    CONTAIN --> VERIFY
    VERIFY -->|Not confirmed| RETRY[Retry/escalate bounded, track pending]
    RETRY --> VERIFY
    VERIFY -->|Confirmed| SCOPE[Inventory recipients and previous downloads]
    SCOPE --> DISPOSE[Retention/hold/secret response and lawful copies]
    DISPOSE --> CLOSE[Close with evidence, scope and residual risks]
~~~

### 23.1. Secret exposure scenario

If a file holding an API token was made public, containment must include **revoking/rotating the token and checking permission impact**, not waiting after removing the link. If the token was abused, Security/Incident Response inspects **access logs and impact** within scope; a DLP finding alone does not conclude a breach occurred.

### 23.2. Accidental external share scenario

It may be necessary to query the recipient regarding **downloads/forwards and data disposition** per contracts/legal frameworks. Sending a deletion request email is not proof the recipient deleted data; track **`REQUESTED`/`ACKNOWLEDGED`/`CONFIRMED`/`UNKNOWN`**.

### 23.3. Sample case statuses

| Status | Meaning |
| --- | --- |
| `DETECTED` | Signal needs evaluation |
| `CLASSIFIED` | Grounded label/category |
| `POLICY_MATCHED` | Versioned decision computed |
| `BLOCK_REQUESTED` | PEP instructed to block |
| `ACCESS_RESTRICTED_VERIFIED` | Effective permission readback succeeded in scope |
| `EXTERNAL_COPY_REVIEW` | External copies may persist |
| `DISPOSITION_PENDING` | Deletion/retention/hold handling underway |
| `CLOSED_WITH_RESIDUAL` | Case closed with justified/unknown residual copies |
| `VERIFIED_RESOLVED` | In-scope targets backed by evidence |

### 23.4. Do not turn case management into an extra PII store

Tickets, SIEMs, and alerts need only **safe asset/operation refs, actor roles, categories, safe recipient refs, actions, timestamps, policy/scan versions, statuses, and evidence links**. Raw matched documents belong in a **controlled evidence store** only when strictly required, never copied into tickets by default.

## 24. Audit, telemetry, and minimization of Cloud DLP itself

DLP can log **matches, snippets, full filenames, user emails, URLs, object paths, request headers, and file contents**. Left ungoverned, the leak-prevention system turns into a **massive sensitive data copy**.

### 24.1. Safe event schema

~~~json
{
  "event_code": "CLOUD_DLP_EXTERNAL_SHARE_DENIED",
  "schema_version": 2,
  "operation_ref": "safe-operation-72",
  "asset_ref": "opaque-object-ref",
  "tenant_ref": "opaque-tenant-ref",
  "actor_ref": "opaque-actor-ref",
  "data_category": "personal_contact",
  "effective_label": "CONFIDENTIAL",
  "recipient_class": "UNAPPROVED_EXTERNAL",
  "action": "EXTERNAL_SHARE",
  "decision": "DENY",
  "policy_version": "cloud-dlp-policy-v3",
  "asset_version_ref": "version-ref",
  "enforcement_status": "VERIFIED_RESTRICTED"
}
~~~

This is an illustrative event, not proof an action executed in production. Safe refs remain **linkable to people/assets**, requiring IAM, purpose, and retention. Never log raw matched phones, emails, credit cards, credentials, or full presigned URLs.

### 24.2. Metric tags must stay low-cardinality

A metric `dlp_policy_decisions_total{action, label, decision, detector_family}` stays bounded if all values come from controlled vocabularies. Never use **raw emails, filenames, object IDs, document text, or unique request IDs** as metric labels, which cause leakage and cardinality explosions.

### 24.3. DLP scanner logs require scrutiny

OCR/classifier errors, parser stack traces, agent retries, queue DLQs, and SDK debuggers can print raw content. Enforce **pre-serialization field allowlists** and metadata-only audits **before hitting loggers**, rather than running regexes downstream in SIEM.

### 24.4. Evidence and access

Evidence may need preservation during investigations, yet **access to raw content** belongs strictly to authorized workflows; metadata logs support triage. Never keep raw matched snippets indefinitely just to measure true-positive rates.

## 25. Retention, erasure, and legal holds after DLP detections

Cloud DLP helps spot copies, yet **does not automatically decide when a file must be permanently deleted**. Disposition relies on **record class, processing purpose, retention anchor, legal/contractual obligations, scoped holds, and rights**.

| Object | Lifecycle to track |
| --- | --- |
| Source record/file | Purpose, owner, label, retention, deletion state |
| Shared SaaS copy | Recipient, permission state, link expiry, possible downloads |
| Quarantined copy | Access limits, review, TTL, holds, and purge |
| DLP detection metadata | Audit purpose, safe refs, retention |
| Raw evidence copy | Case authority, storage, chain of custody, expiry |
| External processor copy | Contract, deletion request, recipient confirmation |
| Cloud object versions | Current/noncurrent, replicas, retention locks |
| Search/OCR/AI derivative | Source lineage, classification, deletion propagation |
| Backups/DR | Separate retention, restore erasure ledger |
| Alerts/tickets | Metadata, attachments, approved recipients |

### 25.1. Soft delete is insufficient to handle excess data

A file with `deleted_at` still sitting in a bucket, search index, preview, or backup must remain protected. DLP relying solely on API listings misses **noncurrent versions, deleted records in snapshots, and downstream exports**. Keep `SOURCE_SOFT_DELETED` distinct from `COPIES_DISPOSED_VERIFIED`.

### 25.2. Preservation holds do not grant sharing rights

A file preserved for investigation/litigation may stay in a **restricted evidence store** hidden from everyday users and AI ingestion. Holds carry **scope, authority, and review dates**, never justifying keeping all copies alive indefinitely.

### 25.3. Never assign retention from labels alone

A RESTRICTED `identity_document` may require early deletion after purpose completion; a CONFIDENTIAL voucher carries different retention duties. DLP must **look up retention rules by record class/purpose/anchor**, avoiding pseudo-laws like "all RESTRICTED kept X years."

### 25.4. Data subject requests and Cloud DLP

Data deletion/correction requests can require locating **shared copies, exports, OCR, vectors, caches, logs, and providers** in scope. DLP aids inventorying and curbing future shares, while **erasure execution and valid exceptions** require separate decisions/verification. Never report "erased everywhere" merely after blocking a link.

## 26. Backups, snapshots, and restores reviving data

A backup may hold files from before DLP flagged them, before external shares were restricted, or before users requested deletion. Restoring can create **new copies carrying stale permissions/labels**.

### 26.1. Safe restore workflow

1. Accept only **restore requests with authority, approved purpose, and backup ID/version**.
2. Restore into an **isolated/quarantine environment** with no direct public/share access.
3. Verify **integrity, key dependencies, malware, and classification at recovery point**.
4. Apply the **current deletion/correction/label/ACL/recipient-restriction ledger** onto restored assets.
5. **Rescan effective sharing permissions** and DLP policies before opening external access.
6. Register **new copies: restored databases, indexes, objects, logs, snapshots** in the inventory.
7. Verify **tenant isolation and residency**, including DR regions.
8. Release only after **readbacks and owner reviews** pass within scope.
9. Clean up **temporary restore/test files** per separate retention.
10. Document **residual risks and exceptions**, not just "backup restore succeeded."

### 26.2. Immutable backups create disposition limits

Immutable copies help counter ransomware yet may forbid deleting individual records before lock expiry. Policies must define **time-bound protection, access restrictions, restore reapplication, and expiry**, never using immutability as a blanket exemption from retention.

### 26.3. DLP scanning of backups can be difficult

Encrypted/deduplicated/full VM backups may block direct content inspection. Use **source catalogs, manifests, source label history, isolated restore tests, and key dependency reviews** within authority; report `UNKNOWN/UNSCANNABLE` when evidence is lacking.

## 27. Multi-cloud, cloud-to-cloud sharing, and provider boundaries

An app may store data across **Cloud A object storage, Cloud B data warehouse, SaaS C CRM, and SaaS D AI**. A control in Cloud A does not automatically protect copies in B/C/D.

### 27.1. Multi-cloud architecture

~~~mermaid
flowchart LR
    SOURCE[Data owner / source catalog] --> A[(Cloud A objects)]
    SOURCE --> B[(Cloud B analytics)]
    SOURCE --> C[(SaaS CRM)]
    A --> X[Approved copy/export broker]
    B --> X
    C --> X
    X --> D[External processor / AI provider]
    P[Classification, purpose, recipient & DLP policy] --> X
    P --> A
    P --> B
    P --> C
    X --> E[Minimal evidence + copy registry]
    A --> E
    B --> E
    C --> E
    D --> F[Recipient confirmation / residual status]
    F --> E
    E --> R[Retention, reclassification, deletion reconciliation]
~~~

### 27.2. Never substitute brand allowlists for deployment scopes

A SaaS vendor may offer **enterprise and personal tenants**, accounts across regions, or differing processors. Approval must specify **exact tenant/account, feature/action, data category, purpose, region, retention, and contract**.

### 27.3. Block copying to under-controlled destinations

A CONFIDENTIAL file may be copied into another bucket with public access or broad KMS grants. Cloud DLP must inspect **destination identity, bucket posture, IAM, encryption/keys, location, and downstream policies**, not source details alone.

### 27.4. Data sovereignty and laws cannot be inferred from labels

There is no global rule "RESTRICTED must stay in country X." **Residency, transfer, notification, retention, and rights** obligations must be **verified by Privacy/Legal/Records for the exact data and jurisdiction**; engineering enforces the policy rather than inventing durations/locations from label names.

### 27.5. Flow-by-flow coverage

A sound dashboard separately reports **SaaS API at-rest coverage, inline upload/download coverage, object storage scans, cross-account copy events, cloud service-to-service exports, AI gateways**, and UNKNOWNs. Never collapse them into 100% if dark paths or under-privileged connectors exist.

## 28. Policy-as-code: Cloud DLP by label, recipient, action, and purpose

The YAML policy below is an **internal registry/gateway template**, not an official config loadable directly into a CASB, SaaS DLP, cloud storage service, or cloud provider. References labeled "approved" must be **established and verified in reality**, never self-conferring approval.

~~~yaml
policy_id: classification-cloud-dlp-v3
version: 3
state: APPROVED_POLICY
service: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Cloud and SaaS
topic: Cloud DLP

sources_of_truth:
  asset_catalog: trusted-versioned-data-inventory
  classification: verified-effective-label-and-category-registry
  purpose: approved-processing-purposes
  identity: authoritative-actor-tenant-and-service-identity
  authorization: current-resource-action-authorization
  recipients: approved-processor-tenant-domain-region-registry
  retention: reviewed-record-class-and-copy-retention
  legal_hold: authorized-scoped-holds
  evidence: controlled-dlp-operation-ledger

taxonomy:
  labels: [PUBLIC, INTERNAL, CONFIDENTIAL, RESTRICTED, UNKNOWN]
  categories:
    - published_document
    - operational_internal
    - personal_contact
    - financial_record
    - identity_document
    - authentication_secret
    - source_code_secret
    - derived_sensitive

defaults:
  unknown_label: RESTRICT_AND_REVIEW
  unknown_asset_version: BLOCK_HIGH_RISK_SHARE
  unverified_actor_or_tenant: DENY
  unknown_external_recipient: DENY_HIGH_RISK_TRANSFER
  expired_purpose: DENY_NEW_USE
  deleted_or_expired_source: DENY_NEW_SHARE
  unreadable_content: UNSCANNABLE_REVIEW
  scan_timeout: PARTIAL_SCAN_NOT_CLEAN
  connector_unavailable: RISK_BASED_FAIL_SAFE
  provider_action_ack_only: PENDING_NOT_VERIFIED
  client_supplied_label: IGNORE_UNTIL_VERIFIED

content_detection:
  sources:
    - verified_labels
    - source_field_categories
    - approved_content_detectors
    - documented_fingerprint_rules
    - permission_and_owner_metadata
  raw_match_text_in_audit: prohibited
  scanner_execution:
    approved_classification_recipient_required: true
    no_unmanaged_plaintext_staging: true
    bounded_archive_depth_and_file_size: true
  confidence:
    require_detector_version: true
    require_parser_coverage: true
    unknown_is_not_clean: true

enforcement:
  authorization_required_before_policy: true
  bind_to_asset_version_or_etag: true
  recheck_before_share_or_export: true
  actor_action_tenant_resource_purpose_required: true
  exact_recipient_tenant_and_region_required: true
  use_least_privileged_remediation_identity: true
  document_action_not_equal_actual_outcome: true
  idempotency_for_async_operations: true

rules:
  - id: PUBLIC_APPROVED_SHARE
    when:
      label: PUBLIC
      action: EXTERNAL_SHARE
      actor_authorized: true
      recipient_approved: true
    decision: ALLOW
    evidence: metadata_only

  - id: INTERNAL_PUBLIC_LINK
    when:
      label: INTERNAL
      action: CREATE_ANYONE_WITH_LINK
    decision: DENY
    remediation: REMOVE_PUBLIC_LINK_IF_SUPPORTED

  - id: CONFIDENTIAL_APPROVED_PARTNER
    when:
      label: CONFIDENTIAL
      category: personal_contact
      action: EXTERNAL_SHARE
      recipient_approved: true
      purpose_ref: approved-delivery-processor-use
    requirements:
      - per_record_and_field_minimization
      - exact_recipient_identity
      - approved_tenant_and_region
      - current_task_relationship
      - permission_and_expiry_limits
    decision: ALLOW_MINIMAL_SUBSET_ONLY

  - id: CONFIDENTIAL_UNAPPROVED_EXPORT
    when:
      label: CONFIDENTIAL
      action: BULK_EXPORT
      recipient_approved: false
    decision: DENY
    remediation: INCIDENT_REVIEW

  - id: RESTRICTED_GENERAL_EXTERNAL_SHARE
    when:
      label: RESTRICTED
      action_any:
        - EXTERNAL_SHARE
        - CREATE_ANYONE_WITH_LINK
        - UPLOAD_TO_UNAPPROVED_SAAS
    decision: DENY
    remediation: RESTRICT_PERMISSION_AND_REVIEW
    break_glass_via_general_dlp_override: prohibited

  - id: ACTIVE_CREDENTIAL_FOUND
    when:
      category: authentication_secret
      recipient_trust: UNAPPROVED_OR_PUBLIC
    decision: DENY_AND_INCIDENT
    required_followup:
      - secret_validity_review
      - rotate_or_revoke_if_needed
      - copy_and_access_review

  - id: CLOUD_OBJECT_CROSS_REGION_COPY
    when:
      action: COPY_TO_OTHER_CLOUD_OR_REGION
    requirements:
      - approved_destination_account_tenant
      - approved_region_and_purpose
      - versioned_label_propagation
      - independent_key_and_iam_check
    decision_if_requirements_fail: DENY

  - id: UNKNOWN_ENCRYPTED_ARCHIVE
    when:
      content_scan_state: UNSCANNABLE
      action_any:
        - PUBLIC_LINK
        - EXTERNAL_EXPORT
    decision: QUARANTINE_OR_REVIEW
    do_not_mark_no_pii: true

actions:
  ALLOW:
    log_only_safe_fields: true
  DENY:
    require_enforcement_point_result: true
  RESTRICT_PERMISSION_AND_REVIEW:
    confirm_actual_acl_state: true
    review_deadline_rule_ref: approved-dlp-triage-sla
  QUARANTINE_OR_REVIEW:
    quarantine_store_classification: INHERIT_SOURCE_OR_MORE_RESTRICTIVE
    lifecycle_rule_ref: reviewed-quarantine-retention
  ALLOW_MINIMAL_SUBSET_ONLY:
    require_source_projection_and_api_control: true
    no_full_file_fallback: true

monitoring:
  required_copy_surfaces:
    - saas_files_and_permissions
    - mail_and_attachments
    - cloud_buckets_and_object_versions
    - warehouse_exports
    - oauth_app_integrations
    - cloud_to_cloud_sync
    - ai_prompt_and_tool_gateways
    - logs_and_alert_attachments
    - snapshots_and_dr_restore
  unknown_coverage_reported_separately: true
  remediation_readback_required: true
  continuous_reclassification_on_change: true

audit:
  allowed:
    - safe_operation_ref
    - safe_asset_and_tenant_refs
    - actor_role_and_safe_ref
    - category_and_effective_label
    - recipient_class_and_safe_ref
    - action_and_policy_version
    - asset_version_ref
    - detector_and_parser_status
    - remediation_actual_outcome
    - review_and_residual_copy_status
  prohibited:
    - raw_secret_or_token
    - raw_identity_document
    - matched_personal_contact_value
    - full_signed_object_url
    - full_scanned_payload
  approved_audit_retention_ref: restricted-dlp-metadata-evidence-retention

lifecycle:
  backup_and_noncurrent_versions_inventory: true
  source_to_derived_copy_lineage: true
  deletion_correction_restore_reconciliation: true
  legal_hold_scoped_preservation: true
  approved_external_processor_followup: true
  no_unverified_global_erasure_claim: true

review_triggers:
  - new_data_category_or_label
  - changed_recovery_object_version_or_schema
  - new_external_tenant_or_saas_integration
  - new_api_scope_or_app_permission
  - changed_inline_agent_or_tls_inspection_coverage
  - new_model_provider_or_ai_tool
  - changed_region_key_or_backup_config
  - retention_hold_or_deletion_change
  - detector_drift_or_dlp_security_incident
~~~

### 28.1. Policy text does not enforce itself

A YAML file stating DENY works only when **the API gateway/SaaS connector/proxy/identity service** actually blocks the operation. Verify **runtime policy versions, actual resource versions, exact PEPs, permission readbacks, and historical gaps**.

### 28.2. Allow business subsets instead of full files

For legitimate partners, the best path is usually **backend exporting only permitted fields**. DLP should block full customer spreadsheets even for allowlisted recipient domains if **scope exceeds purpose**; approvals cover minimal extracts, not all data sent to that recipient.

### 28.3. Rules that cannot be inferred from a single label

`authentication_secret` requires credential-specific handling; `identity_document` may require restricted evidence vaults; `financial_record` carries separate retention. Never turn a label into a universal rule for retention, storage location, or all actors' permissions.

### 28.4. Maintain an exception registry

Exceptions should capture **asset/version, category, actor, task/purpose, exact recipient, approver, risk acceptance, expiry, and review triggers**. An open-ended domain allowlist lets every file going to that domain bypass purpose controls.

## 29. Pseudocode: controlling share/export actions before execution

This is **Python-like pseudocode**. Mock services stand in for identity, data catalog, policy, SaaS APIs, and audits. It illustrates principles and **is not a production client SDK**; concurrency, API errors, rate limits, and delegated authorization must match the live platform.

~~~python
def evaluate_external_share(actor, asset_ref, target_ref, task_ref, services):
    identity = services.identity.require_authenticated(actor)
    task = services.tasks.current_approved_task(task_ref, identity)

    if task is None:
        return {"decision": "DENY", "reason": "task_unavailable"}

    asset = services.assets.current_verified_state(
        asset_ref=asset_ref,
        tenant_scope=identity.tenant_ref,
    )
    if asset is None or asset.lifecycle_state != "ACTIVE":
        return {"decision": "DENY", "reason": "asset_not_available"}

    if not services.authz.can_perform(
        identity=identity,
        task=task,
        asset=asset,
        action="EXTERNAL_SHARE",
    ):
        return {"decision": "DENY", "reason": "no_authority"}

    label = services.classification.effective_for_version(
        asset.safe_ref, asset.version
    )
    recipient = services.recipients.verified_target(target_ref)
    if label is None or recipient is None:
        return {"decision": "REVIEW", "reason": "unverified_context"}

    if not services.purpose.scope_is_approved(
        task=task,
        asset=asset,
        categories=label.category_tags,
        recipient=recipient,
    ):
        return {"decision": "DENY", "reason": "purpose_or_recipient"}

    if not services.scans.is_complete_for_version(
        asset.safe_ref, asset.version, label.version
    ):
        return {"decision": "REVIEW", "reason": "scan_incomplete"}

    # Sharing authorization must evaluate intended fields and record scope.
    projection = services.export_contract.approved_projection(
        task=task, asset=asset, recipient=recipient
    )
    if projection is None:
        return {"decision": "DENY", "reason": "no_minimal_projection"}

    policy = services.dlp_rules.active_policy()
    decision = services.dlp_rules.evaluate(
        policy=policy,
        actor=identity,
        task=task,
        asset=asset,
        label=label,
        recipient=recipient,
        action="EXTERNAL_SHARE",
        projection=projection,
    )
    services.audit.metadata_only(
        event_code="CLOUD_DLP_DECISION",
        asset_safe_ref=asset.safe_ref,
        asset_version=asset.version,
        actor_safe_ref=identity.safe_ref,
        recipient_safe_ref=recipient.safe_ref,
        policy_version=policy.version,
        decision_code=decision.code,
    )

    if decision.code != "ALLOW_MINIMAL_SUBSET_ONLY":
        return {"decision": decision.code, "safe_reason": decision.safe_reason}

    return {
        "decision": "ALLOW_MINIMAL_SUBSET_ONLY",
        "asset_version": asset.version,
        "policy_version": policy.version,
        "approved_projection_ref": projection.safe_ref,
        "approved_recipient_ref": recipient.safe_ref,
        "task_version": task.version,
    }


def execute_authorized_share(actor, approved_plan, services):
    # Must recheck right at point of use; never rely on stale decisions.
    if not services.dlp_rules.revalidate_plan(approved_plan, actor):
        return {"status": "DENIED_OR_REVIEW"}

    with services.operations.idempotent_scope(approved_plan) as operation:
        if operation.already_completed:
            return services.responses.safe_status(operation)

        # Build only the allowed subset; never send raw file asking recipient to filter.
        projected_data = services.export_builder.build_minimal_dataset(
            approved_plan.approved_projection_ref
        )
        receipt = services.delivery.send_to_approved_recipient(
            recipient_ref=approved_plan.approved_recipient_ref,
            payload=projected_data,
            operation_ref=operation.safe_ref,
        )
        # Transport ACK differs from business recipient acceptance / final disposition.
        services.operations.record_transport_result(
            operation.safe_ref, receipt.safe_status_code
        )

    return {"status": "SENT_PENDING_RECIPIENT_CONFIRMATION",
            "operation_ref": operation.safe_ref}
~~~

### 29.1. Protect temporary data as well

**`projected_data`** can still contain CONFIDENTIAL data fitting the purpose. Production must bound **memory/disk staging, encryption, log serialization, secret access, retry envelopes, network egress, and TTLs**. Never log full payloads on operation failure.

### 29.2. Race between authorization check and delivery

If an asset is deleted, its label rises, or a recipient is revoked between evaluation and sending, **`revalidate_plan`** must inspect live version/expiry/permissions. For strong guarantees, design **transactional or fenced operations** at authoritative sources while documenting cross-provider atomicity limits.

### 29.3. "SENT" does not prove proper recipient handling

Delivery may return success without confirming storage, processing, or deletion. Per contracts, record **transport delivered, recipient acknowledged, recipient confirmed, and unknown** separately, never auto-claiming external disposition.

## 30. Pseudocode: asynchronous scanner and version-aware remediation

This pattern fits API-based DLP: files may have been created/shared before scanning completes; orchestration requires **idempotency, version fencing, and verification**.

~~~python
def scan_and_review_saas_asset(event, services):
    resource = services.saas.load_current_asset(
        tenant_ref=event.tenant_safe_ref,
        asset_ref=event.asset_safe_ref,
    )
    if resource is None:
        return "SKIP_MISSING_OR_REVIEW"

    if event.version != resource.version:
        return "RETRY_CURRENT_VERSION"

    classification = services.classification.resolve(
        asset_ref=resource.safe_ref,
        version=resource.version,
        owner_ref=resource.owner_safe_ref,
    )
    if classification is None:
        services.findings.mark_unknown(resource.safe_ref, "NO_CLASSIFICATION")
        return "REVIEW"

    scan = services.scanner.scan_authorized_content(
        resource=resource,
        version=resource.version,
        allowed_scanner_ref=services.policy.scanner_ref,
    )
    if scan.state in ("UNSCANNABLE", "PARTIAL", "FAILED"):
        services.findings.mark_unknown(resource.safe_ref, scan.state)
        services.saas.apply_safe_restriction_if_policy_requires(
            resource.safe_ref, resource.version
        )
        return "REVIEW_NOT_CLEAN"

    permissions = services.saas.get_effective_permissions(resource.safe_ref)
    policy_decision = services.policy.evaluate(
        asset=resource,
        label=classification,
        scan_summary=scan.safe_categories_only,
        effective_permissions=permissions,
    )
    if policy_decision.code not in ("RESTRICT", "QUARANTINE"):
        services.findings.record_metadata_only(
            resource.safe_ref, resource.version, policy_decision.code
        )
        return policy_decision.code

    # Async APIs may retry: operation binds to asset/version/action.
    operation = services.operations.get_or_create(
        asset_ref=resource.safe_ref,
        version=resource.version,
        action=policy_decision.code,
        policy_version=policy_decision.policy_version,
    )

    services.saas.request_version_scoped_remediation(
        asset_ref=resource.safe_ref,
        expected_version=resource.version,
        action=policy_decision.code,
        operation_ref=operation.safe_ref,
    )

    # Mark VERIFIED only after observing actual effective access.
    observed = services.saas.readback_asset_and_permissions(resource.safe_ref)
    if observed.version != resource.version:
        services.operations.mark_pending(operation.safe_ref, "VERSION_CHANGED")
        return "RETRY_REASSESS"

    if services.verification.access_restriction_is_effective(
        policy_decision, observed
    ):
        services.operations.mark_verified(operation.safe_ref)
        return "ACCESS_RESTRICTED_VERIFIED"

    services.operations.mark_pending(operation.safe_ref, "NOT_YET_EFFECTIVE")
    return "PENDING_OR_ESCALATE"


def reconcile_dlp_operations(services):
    for op in services.operations.pending_due_within_policy():
        current = services.saas.readback_asset_and_permissions(op.asset_ref)
        if current is None:
            services.operations.record_missing_or_unknown(op.safe_ref)
            continue
        if services.verification.complies_with_current_policy(current):
            services.operations.record_metadata_only_verified(op.safe_ref)
        else:
            services.retry_or_escalate.with_bounded_attempts(op.safe_ref)
~~~

### 30.1. Readbacks must match the action

For public links, verify **link disabled**; for guests, verify **guest effective access**, including group memberships; for quarantined files, verify **normal readers are restricted**. A `GET asset` returning status 200 says nothing about ACLs.

### 30.2. Never delete files immediately upon detector matches

False positives and legal holds can exist. The pseudocode applies only **`RESTRICT`/`QUARANTINE`** per policy; permanent deletion requires a **dedicated retention/disposition workflow with authority and version fencing**.

### 30.3. API throttling requires prioritized backlogs

Throttled connectors must not skip files while logging "success." Mark **`PENDING`, age, risk/label, bounded retry-after, and dead-letter review**; report SLOs within evidenced scan scope rather than hiding UNKNOWNs as PASS.

## 31. Infra/policy guardrails: permit copying only to approved destinations

Cloud DLP can also pair with **IaC policies, object IAM, app-level egress gateways, and CI config checks**. The data-level check below is **policy pseudocode**, not literal Rego/Terraform or a drop-in vendor config:

~~~text
POLICY CloudExportDecision(request):
    REQUIRE authenticated_identity(request.actor)
    REQUIRE authorized_action(request.actor, request.asset, request.action)
    REQUIRE current_tenant_relationship(request.actor, request.asset)
    REQUIRE approved_purpose(request.task, request.asset)
    REQUIRE verified_label_and_version(request.asset)
    REQUIRE supported_scan_or_restricted_unknown_path(request.asset)
    REQUIRE approved_recipient(request.destination.account,
                               request.destination.tenant,
                               request.destination.region,
                               request.destination.purpose)
    REQUIRE current_retention_and_hold_semantics(request.asset)

    IF request.action IS BULK_EXPORT:
        REQUIRE field_and_record_projection_approved(request.task)
        REQUIRE row_count_within_approved_scope(request.task)

    IF asset_contains_authentication_secret AND destination_is_external:
        DENY_AND_ESCALATE

    IF request.destination.is_public AND label != PUBLIC:
        DENY

    IF missing_evidence OR stale_policy_or_asset_version:
        REVIEW_OR_FAIL_SAFE

    RETURN ALLOW_WITH_SCOPE_AND_EXPIRY
~~~

### 31.1. IaC guardrails help before data arrives

Pre-deployment checks can enforce **non-public buckets, encrypted object versions, approved regions, protected logging, non-wildcard service roles, and scanner/notification wiring**, yet this is **configuration posture**. It **does not prove all objects are classified by content**.

### 31.2. App-level data contracts have advantages ahead of DLP scans

If an app exports to a partner using a schema permitting **`status`, `window`, `reason_code`**, DLP need not inspect full customer profiles to strip fields. Combine **source-side projection + IAM + egress approval + DLP verification**, rather than pushing all burden onto content scanners.

### 31.3. CI should never use production records to test detectors

Use **synthetic emails, phone-like strings, fake credentials, and fake document fixtures** carrying category labels. If evaluating real production samples for an incident is needed, use a **restricted assessment environment** with separate approvals/retention, never placing raw files into CI artifacts or vendor support tickets.

## 32. Negative tests, positive tests, and coverage matrix

Below is a test catalog. Every scenario must use **test assets/accounts, synthetic data, or permitted environments**; never send live credentials or real PII to out-of-scope SaaS just to "test DLP."

| Test | Scenario | Expected outcome |
| --- | --- | --- |
| RESTRICTED file public link | User enables anyone-with-link | Deny/restrict; verify permission readback |
| Client label spoofing | User sets metadata to PUBLIC | Verified effective label wins |
| Unlabeled internal source | New file contains `personal_contact` | UNKNOWN/restrict/review |
| Mixed file | `PUBLIC` + `identity_document` | Protected at highest readable sensitivity |
| Cross-tenant access | Tenant A edits permissions on file B | DENY before DLP action |
| Read-only role creates share | Actor holds view only | DENY |
| Formerly authorized guest | Task/assignment expired | Current authz blocks |
| Broad domain allowlist | Personal account on shared provider/domain | Exact tenant/recipient check |
| Shared folder inheritance | Parent folder is public | Effective permissions scanner detects |
| Group membership change | Guest joins group holding sensitive file | Re-evaluate effective access |
| SaaS file content changed | Scan result bound to old version | Rescan before external share |
| API response accepted | Revoke returns 202, access still open | PENDING, not VERIFIED |
| Duplicate webhook event | Same version/action fired twice | Idempotent remediation |
| Out-of-order event | Old ALLOW arrives after RESTRICT | State version/fencing protects |
| Connector token expired | API scan lacks permissions | Coverage UNKNOWN/alert |
| API rate limit | Backlog of RESTRICTED files | Priority retries, SLA metrics |
| Oversized file | Scanner reads only a portion | `PARTIAL_SCAN`, not `CLEAN` |
| Password-protected ZIP | Content unreadable | `UNSCANNABLE` + review |
| OCR false negative | Blurry ID image | Metadata/category guard; test flag |
| Regex false positive | Public synthetic document | Scoped review/exception |
| Source file with hidden PDF text | Text hidden outside visual render | Parser coverage test |
| Object delete marker | Noncurrent versions remain | Do not report all versions erased |
| Long-lived presigned URL | App access revoked in metadata | Test future access/limits |
| CDN cached preview | File external sharing restricted | Invalidate/record residual |
| Downloaded copy | Recipient saved local copy | Residual declared; no false erase claim |
| DB dump from managed database | Full tenant snapshot copied to dev | Restricted copy policy/approval |
| CI log contains API token | Scanner flags it in artifact | Revoke/rotate + lock access |
| Cloud function server identity | Export via service principal | App/API egress guard, not browser-only |
| Overbroad OAuth integration | New app granted read-all contacts | Scope/review/monitor |
| Bulk warehouse export | 100k records outside business task | Row/field scope and approval |
| AI prompt holding customer profile | Model API outside approved recipients | Gateway blocks/field projection |
| AI RAG cross-tenant chunks | Vector index returns doc B | Tool/RAG ACL DENY |
| Third-party DLP scanner | App sends RESTRICTED file to unapproved detector | Recipient policy DENY |
| Scanned plaintext temp dump | Scanner stores in `/tmp` unrestricted | Data minimization/security test FAILS |
| DLP event contains raw match | SIEM logs phone numbers | Metadata-only audit test FAILS |
| Metric label is filename | High-cardinality/linkable | Label schema DENY |
| User deletes account | Soft-deleted source stays in SaaS share | Stop normal use + disposition workflow |
| Legal hold | Quarantine holds hold-bound evidence | Never purge violating authority |
| Restore old backup | Recreates public links from snapshot | Reapply current ACLs/labels/deletions |
| SaaS provider returns ACK only | Remediation unconfirmed | PENDING, not verified |
| DLP policy disabled during outage | RESTRICTED share skips evaluation | Fail-safe/review; coverage gap reported |
| DLP dashboard excludes UNKNOWN | 100% KPI from scanned items only | Wrong denominator test FAILS |
| Personal device download | Inline browser policy misses native app | Coverage gap/endpoint control |
| Cross-region object copy | Unapproved region | Deny/review per actual destination |
| Secret rotated | New token issued yet old file still holds old secret | Credential state + copy review |
| False positive override | Approval applied tenant-wide forever | Scoped time-bound exception only |
| External guest re-share | Restriction applied yet another group retains share | Effective access reconciliation |
| Source classification downgraded | Old snapshot still holds PII | Historical artifact retains right protection |
| Simulated ransomware | DLP quarantine/backups deletable by same role | Separate resilience controls |

### 32.1. Positive tests

- Valid user shares **only minimal data** with an approved processor for the right purpose and achieves the business result.
- Public document is shared within approved scope without unjustified blocking.
- RESTRICTED external link is blocked prior to access by a **real in-coverage PEP**.
- API scanner discovers a previously shared sensitive file, applies remediation, and **reads back effective ACLs**.
- Classifier detects accurate categories across **supported synthetic, nested/encoded/media formats**.
- Scanner timeout yields **`UNKNOWN/PENDING`**, not a false `PASS`.
- Properly scoped SaaS integration cannot perform bulk exports.
- Backup restore in an **isolated environment** never revives external grants/erased records.
- Security analysts investigate via **safe refs**, while data owners review restricted cases under authorization.
- DLP policies permit legitimate business workflows within approved SLOs without driving users to shadow SaaS.

### 32.2. End-to-end testing, not policy unit tests alone

Test **app/Gateway → SaaS API/proxy → permissions/store → recipient effective view → event/collector → audit/alerts → archives/backups**. A unit test showing `PDP=DENY` does not prove sharing is blocked in production, especially in async API mode.

### 32.3. Distinguish "not observed" from "not possible"

If a test on a managed browser leaks no data, **native apps, APIs, service principals, personal devices, and cross-region jobs** may still leak. Bind results to **enforcement surfaces, platforms, versions, and exceptions**; never generalize one test to organization-wide coverage.

## 33. KPIs and dashboards for Cloud DLP

| KPI | Suggested definition | Interpretation warning |
| --- | --- | --- |
| **Asset classification coverage** | Assets with verified label/category / all discovered assets | Never exclude UNKNOWN from denominator |
| **Sensitive-share policy coverage** | Share paths with enforced controls / inventoried sensitive paths | Monitor-only differs from blocking |
| **SaaS connector coverage** | Authorized scannable assets/versions / discovered scope | API lacks permissions/file types |
| **Inline traffic coverage** | Flows traversing PEP / intended managed flows | Does not cover service APIs by default |
| **Remediation verified rate** | Violations with actual permission readback / due violations | HTTP ACK is not verified |
| **Mean time to restrict** | Detection/violation to verified restricted access | Distinguish scan latency |
| **Sensitive exposure window** | External access created to verified restriction | Does not prove anyone downloaded |
| **Unscannable/unknown ratio** | Assets lacking content evidence / all assets | 0 matches can mean unknown |
| **False positive review rate** | Reviewed findings confirmed non-violating / reviewed | Review samples carry selection bias |
| **False negative discovery rate** | Violations found via audit/incident after DLP pass | Requires independent validation |
| **External recipient inventory** | Known recipients/copies / discovered sharing routes | Downloaded copies may be UNKNOWN |
| **Shadow SaaS egress** | Discovered unapproved flows within scope | Never assume 0 due to missing sensors |
| **Privilege scope violations** | Over-privileged DLP connectors/integrations | Action scopes need review |
| **Exception age** | Active/overdue exceptions by risk | Global allowlists lack owners |
| **Data minimization impact** | Fields/records reduced prior to exports | Fewer bytes doesn't prove less sensitive data |
| **Secret incident completion** | Active secret revocations and copy reviews in scope | Link revocation alone is insufficient |
| **Retention backlog** | Overdue unprocessed copies/quarantine/findings | Report valid holds separately |
| **DR restore compliance** | Restore drills reapplying deletions/labels/ACLs | Byte-level restore success is insufficient |
| **Business task utility** | Approved shares/tasks completing within target | Deny-all is not quality |
| **Evidence freshness** | Permissions/scans checked within review window | Stale policy tags do not reflect live state |

### 33.1. Coverage calculation example

Suppose an inventory holds **1,000 cloud objects**, of which:
- **700** are classified and successfully scanned on their current version;
- **120** carry labels yet remain unscanned after content changed;
- **80** are encrypted/unsupported archives uninspected for content;
- **60** were newly discovered lacking categories;
- **40** have stale scan results because the connector lost permissions.

**Verified current-content coverage = 700 / 1,000 = 70%**, never 700 / 700 = 100%. The remaining 300 require **interim protective policies, owners, and remediation plans**, rather than being treated as "no PII."

### 33.2. Measure real actions, not alerts alone

In one month there are **200 confirmed violations**: 130 are verified restricted, 40 have remediation requested awaiting readback, 20 involve external recipients who downloaded copies with unconfirmed disposition, and 10 have reviewed holds/exceptions. Never report "200/200 resolved" merely because DLP cases are closed. Present **verified restrictions, pending, and residual/hold** along with verification scope.

### 33.3. KPIs must avoid incentivizing bad behavior

Rewarding sheer blocked-event counts drives teams to block everything and push users into shadow channels. Balance **negative control outcomes, false positive rates, authorized sharing completion, time-to-remediate, deletion correctness, and coverage**. For sensitive detectors, measure impact on **helpdesk tickets and productivity**.

### 33.4. Metrics must not contain protected data

Never use emails/phones/document IDs as metric labels. Aggregates need **low-cardinality categories, actions, policies, provider types, and severities** under proper access controls; dashboards with overly small cohorts still risk re-identification.

## 34. Governance, ownership, and review cadence

| Role | Responsibilities |
| --- | --- |
| **Business/Product owner** | Approved sharing purposes, service utility, and field necessity |
| **Data owner** | Record classes, labels/categories, policy exceptions |
| **Data steward** | Data inventory, lineage, classification confidence, copy mapping |
| **Security/DLP team** | Threat models, detectors, policy decisions, remediation controls |
| **Cloud/IAM team** | Roles, app scopes, storage access, object/region posture |
| **SaaS application owner** | Connector permissions, guests, links, native controls |
| **Privacy/Legal/Records** | Data rights, legitimate purposes, retention/holds, transfers |
| **DPO/Compliance assessor** | Applicable assessment/documentation duties, evidence scope |
| **KMS/crypto owner** | Encryption, key grants, credential/key lifecycles |
| **SRE/Platform** | Integrations, scan latency, backlogs, DR restores |
| **Data/AI team** | Analytics exports, RAG/prompt/tool sharing contracts |
| **Incident Response** | Containment, secret rotation, recipient follow-up |
| **Vendor/Processor owner** | Accounts/tenants, regions, terms, deletion responses |
| **Internal audit** | Verify coverage, approvals, exceptions, actual outcomes |

### 34.1. Changes requiring review

- New **SaaS tenants, app integrations, OAuth scopes, external recipients, DLP connectors**.
- New **data categories/labels, file types, OCR/model detectors, data lake tables, or business workflows**.
- Changes in **public link defaults, group sharing, guest roles, permission inheritance**.
- New **object buckets, cross-region replication, KMS/key domains, backup policies, DR targets**.
- New **AI SaaS, model endpoints, prompt/embedding tools, analytics exports**.
- Changes to **retention, legal holds, erasure, audit/alert copies**.
- DLP **false positive spikes, silent unknown coverage, remediation backlogs, or breaches/incidents**.

### 34.2. Exception policies require time bounds and accountability

An approved external partner may need CONFIDENTIAL files. Record exceptions with **owner, asset/category, fields, tenant, specific recipient, purpose, approval date, expiry/review, protective controls, and actual sharing evidence**. Never grant "ALLOW all file types to partner domain forever" and call it a permanent contract policy.

### 34.3. Independence between content review and control mutation

Override approvers do not automatically need **raw documents**; connector operators must not hold authority to **downgrade labels or open public access**; policy auditors must not hold permission to **delete audit evidence**. Separation of duties mitigates insider/compromised admin risks.

## 35. Phased Cloud DLP implementation plan

Cloud DLP directly impacts sharing and operations. Roll out **by risk, testing, and accuracy tuning**, rather than switching whole tenants to block mode in one day.

### 35.1. Phase 1 — Discover and define

1. Identify **business flows and data categories** needing protection.
2. Inventory **SaaS/cloud accounts/tenants, apps, APIs, datasets, object stores, and recipients**.
3. Locate **source-of-truth labels**, owners, and processing purpose approvals.
4. Assess **inline/API/storage-native PEP coverage** and unobserved paths.
5. Design **synthetic fixtures, policy decision tables, and evidence requirements**.
6. Prioritize **public links, personal-domain shares, active secrets, and restricted documents**.

### 35.2. Phase 2 — Monitor, tune, and emergency protect

1. Run **monitor-only** on approved scope to analyze patterns and business false positives.
2. **Never let active secret/public RESTRICTED incidents wait for tuning** when risk demands containment.
3. Validate detector **precision/recall, parsers, archives, OCR, and UNKNOWN coverage**.
4. Build **allowlisted recipients/approved purposes** with accountable owners.
5. Establish **incident triage, reviewer access, and logging minimization**.
6. Pilot **SaaS API remediation + permission readbacks**, not alerts alone.

### 35.3. Phase 3 — Enforce and reconcile

1. Enable pre-action blocks on **high-risk flows** backed by reliable PEPs.
2. Have API-based scanners enforce **automated restrict/quarantine** under approved policies/confidence.
3. Add **version-aware/ETag checks, idempotency, and retries**.
4. Monitor **scan/remediation lag, backlogs, rate limits, and API token health**.
5. Avoid breaking **legitimate shipping, support, and finance workflows**; optimize export projections.
6. Add **cloud-to-cloud, AI, DB export, OAuth app, and DR copy** controls outside browsers.

### 35.4. Phase 4 — Continuous assurance

1. Reconcile **current labels, new versions, effective ACLs, recipients, and shadow copies**.
2. Periodically test **deletes/restores, link revokes, backups, encrypted files, and bypass paths**.
3. Review **policy versions and exceptions**, preventing temporary incident overrides from widening scope.
4. Report **verified/unknown/residual** per surface, not alert counts alone.
5. Measure **user task completion and false positives** alongside risk reduction.
6. Clean up **quarantines, scan staging, cases, and evidence** per retention.
7. Update threat models as **SaaS APIs and provider capabilities evolve**.

### 35.5. Rollbacks must not open high-risk data

If blocking errors cause outages, roll back into an **approved restricted mode/targeted allow exception**, never disabling global policies for all RESTRICTED data. Rollback plans require **business owners, timeboxes, monitoring, and incident controls**.

## 36. Case study: customer file accidentally shared outside SaaS

**Scenario:** A retailer uses a CRM SaaS, cloud drive, object storage, warehouse, AI Support, and a third-party delivery platform. A Support employee builds a spreadsheet containing:

- **Names, emails, phone numbers, and delivery addresses** of 8,000 customers.
- **Order statuses** and dispute notes.
- Several rows containing **links to attached ID photos**.
- A hidden column holding an **old integration token** from a CSV export.

The employee names the file "Monthly operations report," places it inside an "INTERNAL" folder, and turns on **anyone-with-link** to send it quickly to a partner. Minutes later, an API-based DLP scan spots the file, detecting `personal_contact` and a token-like string, yet the connector only fires an alert without revoking permissions. Meanwhile, several downloads occurred; the downloader list is incomplete. The document persists in **SaaS versions, preview caches, external downloads, and backups**, while a CI job continues exporting the entire CRM on schedule.

### 36.1. Gap analysis

| Component | Gap | Improved design |
| --- | --- | --- |
| Export source | 8,000 full records beyond necessity | Task-specific field/row projection |
| Document title/folder | INTERNAL by name, not content | Verified classification/category |
| Public sharing | Anyone-with-link enabled pre-scan | Pre-share gate/native restrictions |
| API-based DLP | Delayed scanner, monitor only | Version-aware remediation/readback |
| Attachment URLs | Direct links to RESTRICTED evidence | Deny general shares; restricted evidence viewer |
| Credential column | Token-like data exposed | Validate credential; revoke/rotate if needed |
| Connector permissions | Lacks revoke permission scope | Least-privileged remediation app + verification |
| External recipients | Downloaded copies unknown | Recipient/incident review, residual evidence |
| Object versions | Old versions retain raw data | Per-version classification/retention |
| Scheduled export | Continues producing out-of-purpose copies | API data contract and job authorization |
| Warehouse/AI | Full dataset may sit in RAG | Source lineage, prompt/tool minimization |
| Support ticket | Alert sends full matched snippet | Metadata-only DLP cases |
| Metrics | Dashboard counts closed alerts as blocked | Verify actual permission state |

### 36.2. Redesigning the data flow

~~~mermaid
flowchart TD
    STAFF[Authorized support task] --> SCOPE[Verify actor/tenant/record/purpose]
    SCOPE --> PROJECTION[Select minimal approved rows and fields]
    PROJECTION --> LABEL[Classification/category/version]
    LABEL --> RECIPIENT[Exact approved processor & tenant]
    RECIPIENT --> GATE[DLP pre-share policy and PEP]
    GATE -->|ALLOW scoped| SECURE[Limited access, short expiry, audit]
    GATE -->|DENY/REVIEW| STOP[Restrict share or review]
    SECURE --> VERIFY[Verify effective access, readback]
    STOP --> VERIFY
    VERIFY --> COPY[Record recipients/copies/evidence]
    COPY --> LIFE[Retention, legal hold, deletion/DR safeguards]
~~~

### 36.3. Practical remediation

1. **Contain** the public link and inspect effective permissions; never mark done upon merely requesting revocation.
2. **Validate classification** by content and hidden columns/attachments; distrust the INTERNAL name.
3. **Handle the token**: verify validity, revoke/rotate if needed, audit exposure.
4. **Inspect access/download logs** within provider capabilities; separate observed from unknown.
5. **Notify/request disposition from recipients** per contract/privacy/incident procedures; never assume bytes are gone.
6. **Retain minimal evidence**: safe refs, version, owner, recipient classes, access/revoke timestamps.
7. **Halt scheduled full CRM exports**, replacing them with approved projections for the shipping task.
8. **Check warehouse, AI, backups, and object versions** for in-scope copies.
9. **Update SaaS/inline controls** to block public links beforehand or restrict directly at the resource.
10. **Regression tests**: false positives, wrong tenant, encrypted archives, API throttling, version changes, and copy propagation.

### 36.4. Accurate outcome statement

A responsible report states: "Public access was revoked and verified on the current version; observed copies within the cloud tenant have been restricted. Evidence indicates some downloads occurred prior to revocation; external copies are under review. Source exports have moved to minimal projections. Object versions/backups are retained/disposed under controlled retention/holds."

Never state **"data has been erased everywhere"** while downloaded copies, provider unknowns, or historical backups remain.

## 37. Practical exercises and guided answers

### 37.1. Prompt

A company has:

- **A:** SaaS CRM holding contacts, `CONFIDENTIAL/personal_contact`.
- **B:** Cloud drive holding ID photos, `RESTRICTED/identity_document`.
- **C:** Financial documents, `CONFIDENTIAL/financial_record`, with holds on selected cases.
- **D:** Object storage holding versioned uploads with multi-region replication.
- **E:** Warehouse/BI generating CSV exports and dashboards.
- **F:** AI Support pulling RAG chunks/tickets from SaaS and calling external model APIs.
- **G:** CI/CD logs and cloud functions occasionally containing active API keys.

The system uses a periodic API-based SaaS scanner, an inline web proxy covering managed laptops only, a storage-native finding tool, and a SIEM. The team has a rule "regex 16 digits then block"; files are manually tagged PUBLIC/INTERNAL; the connector lacks version-read permissions; and when the scanner times out the dashboard shows CLEAN. Users can upload via mobile app, a service token can export all contacts, and public links can exist prior to scanning.

**Requirements:**

1. Build a **source → copy → recipient map** for A–G, including versions, backups, and AI/logs.
2. Distinguish **API-based, inline, and storage-native coverage**; pinpoint blind spots.
3. Design **taxonomy/verified labels/categories** and `UNKNOWN/UNSCANNABLE` rules.
4. Define **actor–tenant–resource–purpose–action–recipient** for external shares.
5. Separate **legitimate minimal CRM data sharing** from unnecessary full exports.
6. Design policies for **public links, external guests, personal accounts, and cross-region**.
7. Contrast **CI secret finding** handling with `financial_record` handling.
8. Design **version-aware scans and remediation readbacks**.
9. Address **OAuth apps, service principals, and mobile-native upload paths**.
10. Explain regex limitations and how to combine **metadata, fingerprints, context, and OCR/ML**.
11. Explain **encryption/unknown content**, avoiding treating failed scans as clean.
12. Write logic for **SaaS API 202 accepted vs. verified permission state**.
13. Design **quarantine and exception expiry**, preventing indefinite raw retention.
14. Write at least **15 negative tests** covering cross-tenant, versions, secrets, API lag, RAG, and backup restores.
15. Design a dashboard covering **verified coverage, pending, false positives, unknowns, business utility, and residual copies**.
16. Describe the workflow when an **external recipient already downloaded a file before revocation**.
17. Design **retention/hold/deletion propagation** across files, alerts, and backups.
18. Outline a rollout from monitor to enforce, with rollbacks that never disable all DLP.

### 37.2. Guided answers

**Questions 1–3:** Inventory must span SaaS files, CRM exports, object current/noncurrent versions, RAG, logs, provider copies, and backups. API DLP fits at-rest scans yet carries delay/scope limits; inline covers only proxied traffic; storage-native helps spot provider objects/posture yet cannot replace business authz. Files lacking clear signals become `UNKNOWN/UNSCANNABLE` and are protected provisionally.

**Questions 4–7:** External shares require current identity, data/recipient authorization, purpose, approved subset, and expiry. Personal-domain shares are not automatically valid regardless of sender role; secrets require real review/revocation/rotation, while financial documents carry separate retention/hold scopes and evidence.

**Questions 8–11:** Bind scans to document versions/ETags and recheck permissions before/after actions; unknown parsers are never clean. Service/API/mobile paths need dedicated PEPs rather than relying on browser proxies. Detectors combine content + metadata/labels/recipients; encryption never lowers sensitivity.

**Questions 12–14:** HTTP 202 is request accepted; read back effective permissions and handle retries/idempotency/stale versions. Quarantine carries owner, IAM, KMS, and time-bound review. Test cross-tenant, group inheritance, mobile bypass, expired OAuth, object versions, scan false negatives, immutable backups, RAG, logs, and provider acknowledgments.

**Questions 15–18:** Dashboard denominators include discovered paths/assets, UNKNOWNs, and pending items. Downloaded copies require incident/recipient follow-up without promising to pull back distributed bytes. Retention/deletion must span sources, SaaS, object versions, backups, and AI/logs within lawful scope; monitor/tune/enforce rollouts require positive utility tests and scoped exceptions.

## 38. Common misconceptions

| Misconception | Why it is wrong | Correction |
| --- | --- | --- |
| "With Cloud DLP, classification isn't needed." | Decisions fail without knowing category/purpose | Verified source labels and data maps |
| "CASB, DLP, CSPM, SSPM are identical." | Different focuses and enforcement points | Map by control objective and surface |
| "Scanned means blocked." | Scans may only detect | PEP action + actual readback |
| "API-based DLP blocks all uploads immediately." | Has delay and API limits | Pre-action controls where needed |
| "Inline proxy sees every cloud flow." | Mobile/API/backend bypasses can exist | Per-path coverage inventory |
| "Regex match guarantees violation." | False positives and missing context | Validation, confidence, review |
| "0 matches means data is PUBLIC." | Parser/format/archive blind spots | `UNKNOWN/UNSCANNABLE` policy |
| "File is INTERNAL because folder is named INTERNAL." | Content differs from folder names | Trusted classification/provenance |
| "Encrypted files drop in label." | Key holders still read raw | Same content classification |
| "One approved SaaS tenant allows all workspaces." | Recipient scopes/terms differ | Exact tenant/account/feature |
| "Partner domain allowlisted means share anything." | Scope/purpose/fields unapproved | Per-task recipient and minimization |
| "Public link has expiry so everything is safe." | Downloaded copies and other permissions stay | Verify actual access + residuals |
| "Revoking link deletes file from recipient." | Downloaded bytes may persist | Recipient follow-up/evidence |
| "Cloud object DELETE erased all versions." | Noncurrent versions may exist | Per-version lifecycle |
| "Scanner applied label so IAM isn't needed." | Over-broad readers still access | Authorization/permissions |
| "If a user can view, they can export." | Actions/recipients carry different risk | Action-specific policies |
| "DLP connectors pose no security risk." | Often hold broad scopes/permissions | Least privilege, secrets, and audits |
| "Key rotation deletes backups." | Old keys/copies may remain | Key lifecycle/disposition |
| "Quarantine means data is deleted." | Raw file still persists elsewhere | Restricted store + TTL/holds |
| "DLP case CLOSED = recipient deleted." | Case status may be purely operational | Verified recipient/copy evidence |
| "A few false positives justify disabling rule globally." | Opens new bypasses | Scoped exceptions, detector tuning |
| "AI models don't leak, so prompts skip DLP." | Raw prompt already transmitted | Source projection and approved routing |
| "Embeddings are anonymous data." | Vectors/metadata can be linkable | Classification/lineage/deletion |
| "DLP scanner can send raw files to any classifier." | Scanners are also recipients | Approved tools/tenants/regions/purposes |
| "Label-based retention is enough." | Record classes/purposes/holds differ | Dedicated retention registry |
| "100% of scanned assets equals 100% of cloud." | Unscannable/shadow copies omitted | Full denominators/coverage gaps |
| "Backup restores don't concern DLP." | Restored old ACLs/labels may expose data | Current policy reconciliation |
| "DLP logs can store full matches for easy triage." | Creates a new PII/secret store | Metadata-only case/evidence workflow |
| "No exfil event seen means no exfil occurred." | Sensors have blind spots | Coverage and evidence limits |
| "Blocking all sharing is the goal." | Breaks business and drives shadow channels | Legitimate minimal-data workflows |

## 39. Cloud DLP implementation checklist

- [ ] Cloud datasets have **data owner, purpose, and classification/category**.
- [ ] SaaS accounts/tenants, cloud subscriptions, apps, object stores, and recipients are inventoried.
- [ ] **Data at rest, in motion, exported, derived, and backups** are all identified.
- [ ] Mappings track **source → asset/version → permissions → copies → retention/disposition**.
- [ ] Labels originate from trusted registries/content assessments, not client tags/folder names alone.
- [ ] `UNKNOWN`/`UNSCANNABLE`/`PARTIAL_SCAN` are never counted `CLEAN`.
- [ ] Data categories distinguish credentials, identity evidence, financial data, and contacts.
- [ ] DLP decisions evaluate **actor/tenant/resource/action/purpose/recipient**.
- [ ] **Read, download, export, share, public link, copy, and restore** are distinguished.
- [ ] IAM/ABAC/record-level authorization runs prior to DLP actions.
- [ ] API-based DLP verified OAuth scopes/permissions and exact SaaS tenants.
- [ ] Inline DLP coverage documents managed browsers, native/mobile apps, and service APIs.
- [ ] Storage-native content/posture/version coverage is verified.
- [ ] OAuth integrations, service identities, scheduled jobs, and AI endpoints have separate controls.
- [ ] External recipient approvals bind to exact accounts/tenants/regions, not generic domains.
- [ ] Public/anyone-with-link is restricted per classification and policy.
- [ ] Guest/group/folder effective permission inheritance is checked.
- [ ] Rules verify file/object versions and recheck after content changes.
- [ ] Scanners track parser/file size/encoding limits, confidence, and detection provenance.
- [ ] OCR, archives, encrypted files, and free text are handled or marked `UNKNOWN` properly.
- [ ] External DLP classifiers also pass recipient/privacy approvals.
- [ ] Content scans do not push raw PII into SIEM/APM/alerts by default.
- [ ] Source data exports apply **field/record minimization** instead of full customer dumps.
- [ ] Cross-region/cross-account copies require IAM/KMS/residency/purpose checks.
- [ ] Credential findings trigger review/revocation/rotation and access investigation as needed.
- [ ] Model prompts/RAG/tools/embeddings enforce minimization and provider policies.
- [ ] DLP decisions are enforced at **real PEPs**, not YAML or dashboards alone.
- [ ] Block/revoke/quarantine actions perform **observed-effect readbacks**.
- [ ] Remediation is idempotent, version-aware, retry-bounded, and handles API throttling.
- [ ] Fallbacks when scanners fail follow risk/action-specific policies.
- [ ] Quarantines carry IAM/KMS, owners, TTLs, holds, and disposition.
- [ ] Overrides are time-bound per asset/task/recipient, with approvals and expiries.
- [ ] False positives/negatives are evaluated via synthetic tests and authorized reviews.
- [ ] DLP cases record only safe refs, policy/scan versions, statuses, and evidence links.
- [ ] Security audit integrity/retention never turns into a store of raw matched documents.
- [ ] Downloads, external recipient copies, and limitations are cataloged.
- [ ] Provider ACKs are never equated with confirmed action/disposition.
- [ ] Soft-deleted/expired assets do not continue sharing under old policies.
- [ ] Legal holds apply narrowly without permitting arbitrary data reuse.
- [ ] Source deletions/corrections propagate to OCR, search, AI, exports, and copies.
- [ ] Object noncurrent versions, replicas, and backup/DR lifecycles have owners.
- [ ] Backup restores reapply current deletions/labels/ACLs prior to serving.
- [ ] Negative tests cover cross-tenant, public links, stale scans, API lag, and unknown files.
- [ ] Positive tests prove valid minimal sharing succeeds.
- [ ] Tests cover SaaS API, inline, cloud-native, mobile, service-to-service, and AI paths.
- [ ] Dashboards separate **`DETECTED`, `PENDING`, `APPLIED`, `VERIFIED`, `RESIDUAL/UNKNOWN`**.
- [ ] Coverage denominators include discovered unknowns, unsupported paths, and dark paths.
- [ ] KPIs cover time-to-restrict, actual remediation, false positives, coverage, and business utility.
- [ ] Review triggers cover tenant/provider, label, scope, detector, KMS, region, AI, and retention changes.
- [ ] Never claim 100% cloud protection without evidence across all paths.

## 40. Summary: Cloud DLP is verifiable enforcement of data-sharing policy

Cloud DLP delivers value when connecting **classified data sources** to **actors, current permissions, action types, real recipients, purposes, content versions, and enforcement capabilities**. A regex match or "scan success" is only a signal; protection systems must **make grounded decisions, act on permissions/sharing flows, read back actual states, and govern copies**. Particularly across **SaaS, object storage, cloud-to-cloud, API integrations, and AI**, paths bypassing a single scanner must be inventoried and protected separately.

To genuinely minimize data, **stop generating unnecessary full exports, send only approved field subsets to approved recipients, and block out-of-purpose public sharing before it happens**. Cloud DLP helps detect and monitor deviations from design, yet never excuses omitting **record-level authorization, purpose limitation, KMS/IAM, retention, scoped holds, deletion, and DR restore safeguards**.

**Key takeaway:** **Cloud DLP does not mean all cloud data is controlled or deleted.** Effective protection requires **accurately classifying content, verifying actor–tenant–action–purpose–recipient, placing PEPs on real data paths, and reconciling outcomes after remediation**. Explicitly report **what was scanned, what was blocked, what was only alerted, which copies remain, and what remains unverified**. Only **source-side minimization paired with DLP enforcement and lifecycle governance** reduces data risk verifiably.
