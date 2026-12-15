# Transport and Format Controls

A partner school asks the learning platform to send learners' quiz results. Operations exports an Excel file containing full names, emails, grades, submission contents, support notes, and student IDs; compresses it into a password-protected ZIP; and emails it to a contact who previously worked with the school. Along the way, the email can be sent to the wrong person, the password might travel in the same channel, and the file may hide extra columns, out-of-scope data, and formula cells populated from untrusted inputs. **The file is "encrypted," yet disclosure can still hit the wrong recipient, serve the wrong purpose, exceed scope, or carry unsafe content.**

Another scenario: an engineer uses HTTPS and a valid API token to send JSON from `learning_service` to an analytics vendor. The payload uses `SELECT *` on the learner table, silently carrying a newly added health-note field. TLS protects transit against eavesdropping, **without guaranteeing that the data is authorized for sharing, conforms to schema, fits permissions, avoids logs, or avoids misuse at the destination**.

This lesson belongs to the **Data Sharing and Disclosure** chapter of module **SECURITY_DATA_PROTECTION_PRIVACY**, focusing on **transport and format controls** when supplying personal data to internal teams, partners, processors, other controllers, or data subjects themselves. It links to purpose specification, collection minimization, Privacy by Design, transparent notice, choices/consent where applicable, access limits, retention/deletion, and privacy impact assessments across the **entire data lifecycle**.

> **Principle:** A share meets requirements only with **right basis/purpose, right source and recipient, right fields and subjects, right channel/format, right technical safeguards, and right lifecycle**. **HTTPS, SFTP, password-protected ZIPs, PDFs, or CSVs each solve only a slice**; no mechanism alone legitimizes sharing.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Separate **transport controls** from **format and content controls**, identifying confidentiality, integrity, authenticity, availability, and privacy properties.
2. Describe the `source → transform → approve → transmit → receive → use → retain/delete` flow, noting trust boundaries and control points.
3. Verify purposes, sender/recipient roles, legal conditions, and consent/exception scopes where applicable **prior to transmission**.
4. Select appropriate channels across HTTPS APIs, webhooks, SFTP, upload portals, email, download links, message brokers, warehouse shares, and subject-rights exports.
5. Explain TLS, mTLS, OAuth/short-lived tokens, request signatures, checksums, digital signatures, end-to-end encryption, anti-replay, partner authentication, and key management.
6. Design schema allowlists, field projections, data classification, MIME/file-signature checks, and size/depth caps.
7. Identify format-specific hazards in CSV/XLSX, PDF, JSON/XML, ZIP, Parquet, and files holding metadata, hidden fields, formulas, macros, or nested payloads.
8. Design export/download workflows protecting tenants, subjects, fields, recipients, link expirations, revocation, and minimal audits.
9. Track copies at destinations, processors, caches, queues, logs, staging stores, and backups; coordinate access, rectification, restriction, and erasure requests where applicable.
10. Test failure paths: misdirected deliveries, invalid certificates, excess payloads, webhook replays, CSV injection, ZIP bombs, cross-tenant leaks, expired links, and unverified vendor deletion.

## 2. "Transport" and "Format" Are Two Distinct Layers

**Transport/channel** answers: where data travels from and to, over which protocol, which technical principals send/receive, how it is protected from interception/tampering/spoofing, and who can access copies along the path.

**Format/representation** answers: what structure represents the data, which fields and metadata live inside, whether data types are trustworthy, and whether hidden data, attachments, or executable content exist when opened by another tool.

| Question | Transport Controls | Format Controls |
| --- | --- | --- |
| Is the recipient the approved partner? | Endpoint auth, entity identity, mTLS/tokens | Appropriate recipient/dataset metadata; do not trust filenames |
| Can data be eavesdropped or altered in transit? | TLS, cert validation, integrity, link protection | Data hashes/signatures when end-to-end integrity check needed |
| Are wrong fields being sent? | Channels do not enforce this alone | Schema allowlists, projection, redaction, validation |
| Is hidden data exposed? | No | Hidden sheets, PDF metadata, nested JSON, extra ZIP entries |
| Can recipients access after expiry? | Token/URL expiry, revocation, access gates | Downloaded copies require retention and separate duties |
| Could out-of-scope inputs harm recipient apps? | Restrict recipients, gateways | Content-types, strict parsers, safe serialization |
| Is data minimized to the bare minimum? | Not a property of HTTPS | Field selection, aggregation, identity scoping |

**Transport security ≠ privacy compliance.** A malware-free file is not automatically authorized for sharing; a purpose-fit payload still needs a secure channel.

## 3. Distinguishing Types of Sharing

A "recipient" may be internal staff, another legal entity, a vendor processing on instructions, or the data subject themselves.

| Flow | Example | What Must Be Determined |
| --- | --- | --- |
| Internal within organization | Academic ops sends assigned class roster to instructor | Role, purpose, tenant, fields, retention |
| Cross-organization | School transfers grades to certification body | Each party's role, disclosure/receipt conditions |
| Organization → processor | Platform sends service emails via provider | Instructions, contracts, subprocessors, erasure |
| Controller → another controller | Passing outcomes to recruiters for independent use | Purpose, basis, notice, independent obligations |
| Organization → data subject | Returning copy upon rights request | Verification, personal scope, third-party info |
| Organization → analytics/AI | Grades, events, prompts, features | New purpose, minimal data, model/vendor |
| Service → service within org | Events flowing from learning to warehouse | Service identity, purpose binding, schema/consumers |
| Backups/migrations | Data center moves and copies | Region, retention, admin access, targets, restores |

**"Internal" alone is insufficient:** BI accounts, shared folders, and corporate email can still expose personal data to staff lacking a task. **"Processor" alone is insufficient** if the vendor uses data for its own purposes.

## 4. Legal Frameworks and Foundational Duties

### 4.1. Vietnam

The **Personal Data Protection Law No. 91/2025/QH15**, effective **January 1, 2026**, together with **Decree 356/2025/ND-CP** guiding implementation, are key references when assessing personal data sharing and disclosure in Vietnam. Aspects to cross-check per specific activity:

- Purpose, scope, and processing conditions; consent where applicable, purpose-specific consent, and demonstrability.
- Rules on **providing personal data to other organizations/individuals**, including cases requiring consent and cases governed by other statutory provisions.
- Subject rights and party obligations when data is transferred, stored, used, or rights are exercised.
- Data protection duties aligned with data nature/categories, activities involving sensitive data, children, and special contexts.
- Processing/transfer impact assessments when statutory duties arise; technical, organizational, and recipient-management measures.

**Articles 9, 15, and 19** of the Law are key points to check regarding consent, data provision, and processing cases not requiring consent under applicable conditions. **Never assume every share requires re-obtaining consent**, nor assume a contract or HTTPS waives required conditions. Classify clearly which share, which parties, which activity, and which laws apply.

### 4.2. GDPR

When the **GDPR** falls within scope, evaluate per case:

- **Article 5**: lawfulness, fairness, transparency, purpose limitation, data minimization, accuracy, storage limitation, integrity/confidentiality, and accountability.
- **Article 6** (and **Article 9** for special categories where relevant): lawful bases/conditions for processing.
- **Articles 13–14**: information duties regarding recipients/categories of recipients, purposes, and related details.
- **Articles 25, 32**: Privacy by Design/Default, risk-appropriate technical and organizational measures.
- **Articles 26, 28**: allocation of duties among joint controllers and contracts with processors as applicable.
- **Articles 33–34**: personal data breach notification duties where conditions apply.
- **Chapter V**: transfers of personal data outside the EEA where in scope.

**GDPR and Vietnamese law are not identical** in conditions, scope, or procedures. TLS, schemas, and DLP controls reduce technical risk **without replacing lawful bases, contracts, or impact assessments**.

### 4.3. Technical Practice Standards

- **RFC 8446 (TLS 1.3):** protecting communications via authenticated encrypted sessions.
- **NIST SP 800-52 Rev. 2:** guidance on selecting and configuring TLS appropriately.
- **OWASP API Security Top 10** and cheat sheets on transport layers, file uploads, and API authorization: mitigating broken auth, object-level access flaws, file handling risks, and data exposure.
- **NIST Privacy Framework:** lifecycle privacy risk management framework.

These are **technical references**, not mandates claiming every system must enforce identical ciphers, formats, or tools.

## 5. End-to-End Model: Sharing Is a *Workflow*, Not a One-Click "Send"

```mermaid
flowchart TD
    A["Sharing proposal: business purpose + recipient"] --> B["Legal / Privacy / Data Owner Review"]
    B --> C{"Processing conditions and scope clear?"}
    C -->|"Not yet"| D["Do not send; supplement basis or narrow scope"]
    C -->|"Yes"| E["Filter subjects, tenant, fields, timeframe"]
    E --> F["Serialize safely per versioned schema"]
    F --> G["Scan/validate payload, sensitivity, integrity"]
    G --> H["Select channel + authenticate recipient"]
    H --> I["Transmit with appropriate encryption/auth/anti-replay"]
    I --> J["Target verifies sender and validates content"]
    J --> K["Store/use strictly for purpose, retention, access"]
    K --> L["Reconcile receipt, minimal audit, rights/expiry"]
    L --> M["Return/delete/restrict on end per conditions"]
```

### 5.1. Mandatory Ownership Points

1. **Data owner** accountable for datasets and accuracy.
2. **Business/purpose owner** justifies sharing purpose and need.
3. **Privacy/Legal** evaluates legal conditions and rights where relevant.
4. **Security/Engineering** designs and enforces channels, schemas, authorization, and logs.
5. **Receiving owner / vendor owner** accountable for target, contracts, usage, and retention.
6. **Support/DSAR owner** coordinates when individuals request access/rectification/erasure/restriction.
7. **Operations/SRE** monitors availability, delivery, and errors without default content viewing access.

Small organizations may combine titles, yet never leave a transfer **with nobody governing its content and destination**.

## 6. Six Pre-Send Control Gates

| Gate | Question to Answer | Suggested Evidence |
| --- | --- | --- |
| **Purpose/legality** | Are purpose, conditions, and recipient evaluated? | Review reference, scope, notice/consent versions if applicable |
| **Recipient/role** | Who/where is the target, in what role, with what authority? | Partner registry, contracts, tenant/role, recipient ID |
| **Minimization** | Are excess fields/records/metadata stripped? | Field allowlist, dataset snapshot schema, synthetic sample |
| **Content/format** | Are format, encoding, file, and metadata safe? | Schema validation, malware/content scans, checksum |
| **Transport/auth** | Do channel, certs, keys/tokens, expiry, anti-replay pass? | Protocol policy, endpoint identity, client/server tests |
| **Lifecycle/evidence** | How long kept, how are rights and incidents handled? | Retention, DSAR contact, audits/ACKs, offboarding |

**A strong control cannot compensate for a missing control.** For instance, a digital signature does not fix signing a **file containing out-of-purpose health columns**.

## 7. Threat Modeling Across Every Segment

| Stage | Threat | Countermeasure |
| --- | --- | --- |
| Data prep | Wrong class/tenant picked, excess columns exported | Source authorization, projection, approvals |
| Serialization | New columns leak into JSON/CSV | Allowlists and contract versioning |
| Staging | Plaintext files on shared drives | Storage access, encryption, TTLs |
| Target resolution | Spoofed email/URL, wrong recipient | Recipient registry, out-of-band verification where needed |
| Connection | MITM, invalid cert, downgrade | Hardened TLS, hostname verification |
| App auth | Leaked API keys, overly broad roles | Scoped short-lived tokens, mTLS where suitable |
| Messages/webhooks | Forgery, replays, misordering | Signatures, timestamps, nonces/idempotency |
| File content | CSV injection, macros, spoofed MIME | Content validation, format-aware sanitization |
| Destination | Payload logging, broad access, forwarding | Processing limits, DPA/contracts, audits |
| Post-receipt | Kept forever, purpose misuse, uncoordinated erasure | Retention, lineage, DSAR/reconciliation |
| Recovery | Backups restore restricted/erased data | Restore rights replay and recovery checks |

**Threat models must center affected individuals.** Ask not only "can an attacker read it?", but also "could an authorized recipient misuse it, leak others' data, or retain it too long?"

## 8. Authenticate the Exact **Recipient** Before Encrypting/Transmitting

A TLS channel does not fix safely transmitting data to the **wrong partner**.

Measures:

- **Recipient registry:** legal entity ID, role, purpose, endpoint/domain, contact, agreement, review date.
- **Endpoint allowlists:** never let callers type arbitrary URLs for sensitive payloads.
- **Out-of-band verification:** when adding or changing high-risk endpoints/emails, verify via a separate trusted channel rather than trusting one email request.
- **Tenant binding:** an export job for School A must never switch recipients to School B.
- **Domain/IP:** verify domain and certificate chain/hostname; IP allowlists add defense-in-depth rather than replacing identity verification.
- **Change approvals:** changing webhook URLs, vendor regions, keys, subprocessors, or receiving accounts requires appropriate review.
- **Target separation:** service email, CRM, academic partners, and AI APIs must not share a generic `external_share` permission.

Never place personal data in URL query parameters for convenience: URLs surface in logs, history, proxies, referrers, and monitoring tools.

## 9. HTTPS and TLS: Encrypted Channels Still Require Proper Validation

**TLS (Transport Layer Security)** protects data **over a network hop**, providing confidentiality and integrity under proper configuration. With HTTPS, clients must validate server certificates and hostnames against trusted chains.

### 9.1. Essential Practices

- Prefer **TLS 1.3** where ecosystems support it; when TLS 1.2 is needed, configure policy-compliant versions/ciphers and disable weak/unsupported configurations.
- Enable **certificate verification and hostname validation** in every client.
- Protect server private keys, automate certificate renewal, and monitor errors/expiry.
- Never send sensitive data over plaintext HTTP before redirecting.
- Never disable certificate checks in production using flags like `verify=false`.
- Audit proxies, load balancers, TLS termination, and internal hops after termination.
- Enforce API auth and object authorization **at the application layer**, never relying solely on TLS.
- Avoid putting tokens, emails, personal IDs, or sensitive data in URLs where better alternatives exist.

### 9.2. Where Does TLS Terminate?

```mermaid
flowchart LR
    C["Client"] -->|"HTTPS/TLS"| L["Ingress / Load Balancer"]
    L -->|"Internal hops must also be protected appropriately"| S["Application Service"]
    S -->|"mTLS/TLS where needed"| V["Vendor API"]
    S --> LOG["Audit/Trace: do not log excess payloads"]
```

When TLS terminates at a load balancer, payloads can appear at proxies, WAFs, logs, or internal links. Assess **every hop**, never assuming a browser padlock guarantees end-to-end protection down to databases or vendors.

### 9.3. Transport Encryption Differs from End-to-End Encryption

TLS protects between two TLS endpoints of one hop. **End-to-end payload encryption**, where required, protects content from intermediaries lacking decryption keys. Yet if the recipient lacks authorization to use the data, end-to-end encryption does not legitimize receipt. **Key governance** (custody, rotation, revocation, recovery) is mandatory in design.

## 10. mTLS, OAuth, and API Credentials: Each Technique Has a Role

| Measure | What It Provides | What It Does Not Provide |
| --- | --- | --- |
| Server-authenticated TLS | Channel protection and server auth | Per-record permissions or purpose |
| **mTLS** | Mutual TLS endpoint authentication when properly designed | Implied client rights to read all data |
| OAuth 2.0 tokens | Application authorization via scopes and lifetimes | Lawful basis to process data |
| JWT (properly verified) | Claims on principal/scopes | Per-record update rights or fresh consent |
| HMAC request signature | Payload authentication with shared keys | Content confidentiality without encryption |
| Digital signature | Authenticity and integrity checks when properly deployed | Authority to share the underlying data |
| IP allowlist | Reduces connection surface by origin | App identity or data scope |
| VPN/private link | Isolates path from public Internet | Field minimization, DSARs, or recipient legitimacy |

### 10.1. Tokens Need Purpose- and Resource-Bound Scopes

For example, a study-alert service needs `notification.send_course_update`, not `read_all_students_and_grades`. Access tokens should carry context-appropriate short lifetimes issued strictly to needed clients/recipients; refresh tokens and secrets must be protected and rotated.

**Valid tokens are insufficient:** if an API returns any profile by `studentId` without checking subject/tenant, tokens authenticate the caller without blocking Broken Object Level Authorization (BOLA).

## 11. Webhooks: Preventing Spoofing, Replays, and Wrong Origins

Webhooks are handy when processors notify of erasure status, enrollment changes, or certificate issuance. Yet webhook URLs get scanned; attackers or misconfigured senders can replay stale events.

### 11.1. Safe Intake Flow

1. Accept only on endpoints for approved partners; never auto-register broad sensitive feeds.
2. Verify TLS/certificates and trusted origins.
3. Cap request sizes, content-types, rates, and structural depth.
4. Check **raw-body signatures** using proper keys; never parse and re-serialize before verifying if doing so alters signed bytes.
5. Check timestamps against configured windows plus nonces/event IDs to curb replays.
6. Match source ID/tenant/purpose, schema version, and event type.
7. Use idempotency keys to avoid duplicate records upon retries.
8. Never equate `ErasureRequested` with `ErasureCompleted`; inspect event types and evidence.
9. Log minimally; never dump full payloads into error logs.
10. Reject/handle errors safely without returning others' personal info in responses.

### 11.2. Signatures Do Not Replace Scope Checks

A webhook validly signed by Partner A might still carry Tenant B's event due to partner bugs. Gateways must verify **both origin authenticity and resource/tenant validity**, not merely HMAC pass.

## 12. SFTP and File Transfers: Channel Encryption Does Not Inspect Content

**SFTP runs over SSH**, differing from plaintext FTP and distinct from FTPS. SFTP requires verifying host keys and confining accounts to directories/actions.

Checklist:

- Verify **SSH host key fingerprints** from trusted sources on setup/host change.
- Use dedicated accounts/service keys per partner with minimal upload/download permissions.
- Isolate directories per partner and per tenant; never use one shared public folder.
- Limit file types, sizes, counts, names, and paths.
- Apply antivirus/content scanning and schema allowlists before ingestion.
- Use atomic renames/manifests or completion markers so partial uploads are never read prematurely.
- Generate checksums/manifests when verifying complete, unmixed batch delivery.
- Set TTLs on staging files, failed files, and copies.
- Reconcile recipient ACKs **separately** from concluding business processing succeeded.

### 12.1. Additional File Encryption

Where files require **payload-level encryption**, use sound cryptographic solutions (such as properly governed public-key or envelope encryption). Manage recipient keys, rotation, access expiry, and key-exchange paths; **never rely on weak-password ZIPs alone for high-risk data**, and never email passwords alongside files out of habit.

## 13. Email: Convenient Channel Prone to Misdelivery and Copying

Email can use server-to-server TLS when configured, yet **does not guarantee only intended recipients read contents**, nor delete attachments in intermediate mailboxes.

### 13.1. Controls for Personal Data

- Verify recipients via directories/recipient registries, especially when autocomplete suggests lookalike names.
- Minimize fields, limit scope, and use aggregate reports where sufficient.
- Avoid CC/BCC exposing contact lists beyond purpose.
- For high-risk documents, prefer authenticated time-bound download portals over direct attachments.
- Verify new or unusual destination addresses via a second channel proportional to risk.
- When files must be sent, apply content/channel protections and separate key management.
- Never place sensitive details in **subjects**, filenames, or previews.
- Enforce email forwarding, retention, DLP, and misdelivery policies.
- Include copies on mail servers, recipient devices, and archives in lifecycle assessments.

**Clicking "Recall message" is no proof recipients lost read access.** Upon misdelivery, follow incident procedures: contain impact, identify data and recipients, assess legal duties, and remediate rather than merely asking recipients to delete.

## 14. Download Portals, Object Storage, and Signed Links

Another approach places files in managed staging storage, letting recipients download via an authenticated portal.

```mermaid
flowchart TD
    A["Approved export request"] --> B["Field/tenant/recipient check"]
    B --> C["Generate minimal file, encrypt, and set TTL"]
    C --> D["Object storage: private ACL"]
    D --> E["Portal: authenticate downloader and authorize"]
    E --> F{"Right person + valid + approved?"}
    F -->|"No"| G["Deny + minimal audit"]
    F -->|"Yes"| H["One-time/short-lived download capability"]
    H --> I["Download + checksum/manifest"]
    I --> J["Clean temp files and verify retention"]
```

### 14.1. Signed URLs Do Not Mean "Right Person Only" If Bearer Links

A signed URL is often a **bearer capability**: anyone holding an unexpired link can download if storage skips extra identity checks. For sensitive cases, require **authenticated portals, recipient binding, short TTLs, and link-leak controls**. When generating URLs:

- Never log URLs into logs/chats/tickets/analytics.
- Constrain objects/paths, HTTP methods, expiries, and headers per platform capabilities.
- Never use public bucket prefixes for personal data files.
- Never substitute hard-to-guess UUID filenames for file authorization.
- Never embed emails or personal IDs into URLs or paths.
- Delete temp objects per retention even after links expire.
- Never claim **downloaded copies** were retracted merely by revoking URLs.

### 14.2. Use Per-Task Temp Files, Never Overwritten Shared Files

A file `all_students_latest.csv` overwritten daily raises version-mismatch risks and can let older links point to **newer, broader data**. Bind each export to an immutable job ID, schema version, scope, and specific recipient.

## 15. Event Buses, Queues, and Streaming: Channels Rarely Seen in UI

Event systems transmit personal data across Kafka, Pub/Sub, SQS, or similar platforms. TLS is one layer; check **producer identity, topic ACLs, consumer groups, retention, DLQs, replays, and schema contracts**.

| Component | Control |
| --- | --- |
| Producer | Emit only approved events and approved field sets |
| Topic/stream | Publish/subscribe ACLs per group and purpose |
| Consumer | Read access scoped to exact events/tenants; no default broadcast |
| Payload | Strip emails, tokens, submissions, and sensitive data when unneeded |
| Dead-letter queue | Narrow access, TTLs; never retain failed payloads forever |
| Replay | Respect consent/rights state and policy version |
| Observability | Log event IDs and statuses; omit full bodies by default |
| Downstream | Never let AI/CRM consumers auto-subscribe to academic streams |
| Retention | Separate event and snapshot durations per purpose |

### 15.1. Separating Topics Fails If Events Carry Excess Fields

A `course_metrics` topic with tight ACLs still over-exposes if payloads carry emails, grade histories, and submission text. Enforce **content limits at producers** and **schema allowlists at consumers**, not ACLs alone.

## 16. Multi-Tenant Boundaries and Processing Locations

School A gets School A's files, never School B's gradebooks. In multi-tenant architectures, bugs arise from:

- Queries trusting client-supplied `tenantId`.
- Batch jobs merging IDs across tenants.
- Object keys, folders, or URLs lacking tenant scoping.
- Caches/signed URLs reusing keys across two recipients.
- Event subscriptions missing tenant filters.
- Vendor accounts holding cross-organization privileges.
- ZIP archives accidentally compressing multiple tenant folders together.

**Verify tenants at backend and data-retrieval layers**, not merely filenames or declared metadata. Never use email as a sole cross-tenant key. When moving data via clouds or overseas recipients, evaluate **laws and transfer conditions**, including backups, remote access, and subprocessors—not solely the first endpoint's location.

## 17. *Content Minimization*: Stripping Excess Fields Before Serialization

If the purpose is **exam schedule notifications**, a needed contact address, course, and schedule timestamp may suffice. Omit prior years' grades, full birth dates, or support notes from payloads.

| Source Field | Send for Exam Alert? | Illustrative Decision |
| --- | --- | --- |
| Scoped `recipient_ref` | May be needed | Short tenant/purpose-scoped ID |
| `contact_email` | May be needed by channel | Only if conditions/delivery fit |
| `exam_datetime` | Needed | Core field |
| `course_ref` | May be needed | Internal code avoiding excessive exposure |
| `full_date_of_birth` | Not automatically | Omit from export |
| `previous_scores` | Unneeded | Omit |
| `health_notes` | Unneeded | Do not serialize |
| `support_ticket_text` | Unneeded | Do not serialize |
| `marketing_profile` | Different purpose | Prohibited by default |
| `consent_evidence_raw` | No need to transmit | Keep reference in control system where applicable |

### 17.1. New DB Columns Must Never Spill into Files

Never write `SELECT *` then `JSON.stringify(row)` or export full objects assuming "the frontend drops extra fields." **Serializers must select exact columns/types**, schemas must reject unknown fields, and regression tests must inspect actual payloads after source schema changes.

## 18. JSON Format: Clear Structure, Still Prone to *Over-Sharing*

JSON dominates REST APIs, webhooks, and message payloads. Guard against:

- **Versioned schema contracts:** field lists, types, length caps, enums, nesting depth, max items, and unknown-field behavior.
- **Unknown fields:** reject or handle fail-safe per contract; never ingest into dynamic maps and store blindly.
- **Nested sensitive paths:** `student.profile.contact.phone`, `metadata.notes`, or `debug.rawRequest` are easily missed.
- **Identifier keys:** avoid exposing IDs/PII in URLs, logs, or unnecessary headers.
- **Numbers/dates:** explicit timezones, avoiding unit confusion and corrupt record updates.
- **Unicode/encoding:** standardize UTF-8, inspect control chars and invalid encodings per parser.
- **Large JSON arrays:** cap batches and paginate; never let a single-record token pull full rosters.
- **Client-supplied purpose/tenant:** treat as unverified requests requiring backend checks.

### 18.1. Illustrative Allowlist JSON Schema

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "Exam schedule notification",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "tenantRef",
    "recipientRef",
    "examAt",
    "courseRef"
  ],
  "properties": {
    "tenantRef": { "type": "string", "minLength": 1 },
    "recipientRef": { "type": "string", "minLength": 1 },
    "courseRef": { "type": "string", "minLength": 1 },
    "examAt": { "type": "string", "format": "date-time" }
  }
}
```

**Limitations:** JSON Schema does not determine lawful basis, recipients, object permissions, or consent; many validators require enabling **format validation** explicitly rather than treating `format` as an annotation. Every API must still check tenant/purpose and approved content. Never let client-sent schema metadata dictate readable columns.

## 19. CSV and TSV: *Text* Is Not Always Safe When Opened

CSV/TSV cleanly exchanges tables, yet users open them in spreadsheets and diverse parsers. Risks include:

- **CSV formula injection:** cells starting with characters spreadsheets parse as formulas (e.g., `=`, `+`, `-`, `@`), or control/whitespace chars bypassing naive filters.
- **Delimiter confusion:** commas, semicolons, tabs, or newlines in values shifting columns if improperly quoted.
- **Encoding issues:** BOM, UTF-8, or charset mismatches garbling names/addresses or mis-joining people.
- **Spreadsheet type inference:** leading zeros stripped from student IDs, long numbers rounded, or dates coerced.
- **Out-of-contract headers:** newly added columns like `health_note` imported unreviewed.
- **Third-party data:** free-text notes mentioning multiple individuals.
- **Spoofed file extensions:** `grades.csv.exe` or other formats disguised with `.csv`.
- **Missing provenance:** file loses origin, timestamp, and sharing conditions.

### 19.1. CSV Export Rules

1. Select allowed columns **before** generating the file.
2. Use a CSV library handling quoting/escaping under a consistent dialect; never concatenate strings with commas.
3. Use UTF-8 and specify encoding, delimiters, and column types for consuming tools.
4. Preserve identifiers as **text** so leading zeros or dates are not mangled.
5. When Excel/Sheets is the target, apply **formula-injection defenses suited to target apps**, checking prefixes, tabs/controls, quoting, and live open behavior; never assume HTML escaping or blindly prepending an apostrophe works universally.
6. Treat incoming CSVs as **untrusted data** at receivers; disable formula execution.
7. Never place personal data in filenames, upload logs, or public manifests.
8. Verify every row and column matches tenant, fields, and purpose—not just headers.

**Syntactically valid CSV does not mean in-scope data or spreadsheet safety.** Test with target spreadsheet versions rather than only checking parser column counts.

## 20. Excel/XLSX: Sheets, Formulas, Macros, Links, and Hidden Data

An `.xlsx` file can hold multiple sheets (including hidden ones), arbitrary column names, metadata, formulas, external links, comments, author histories, and out-of-view cells. Never inspect only a visual preview to conclude a file contains no personal data.

### 20.1. Pre-Export / Pre-Intake Checks

| Element | Risk | Control |
| --- | --- | --- |
| Hidden/very hidden sheets | Extra tabs hold personal profiles | Audit and strip out-of-scope sheets |
| Hidden rows/columns | Data remains inside file | Remove rows/columns from data, do not merely hide |
| Formula cells | Reference external data or dangerous open behavior | Export static values needed; disable/escape where appropriate |
| External links/connections | Call external sources or expose connection info | Strip/disable unneeded connections |
| Pivot caches/charts | Cached copies of underlying rows | Inspect embedded data and pivot sources |
| Comments/notes | Personal remarks, PII | Strip or minimize within permitted scope |
| Document properties | Author names, accounts, file paths | Scrub metadata appropriately |
| Macro-enabled files | Executable code runs when opened | Avoid by default; accept only via controlled processes |
| Duplicate tab copies | Another tenant's data left in workbook | Audit every sheet; never trust filenames |
| Type coercion | Leading zeros/long IDs corrupted | Enforce verified text cell types |

**Renaming `.xlsm` to `.xlsx` does not scan for macros or clean content.** Use reliable read/write libraries, strict format acceptance rules, and real file-content inspection.

### 20.2. Common Mistake Example

An academic coordinator hides a "Sensitive Notes" sheet using *Hide* before emailing a school. That is purely a UI toggle; data remains readable via Unhide or parsers. **Build a fresh workbook from allowed fields**, rather than copying full files and hiding parts.

## 21. PDFs and Documents: Seeing Less Than What the File Holds

A PDF report can contain:

- Overlooked unrelated pages;
- Annotations, bookmarks, attachments, embedded files;
- Author, software, path, or timestamp metadata;
- Extractable text sitting behind image overlays;
- Searchable content underneath black rectangles;
- Fonts, form fields, hidden layers, or incremental PDF revisions;
- QR codes/links exposing IDs or tokens;
- Digital signatures/timestamps needing verification when integrity matters.

### 21.1. Redaction Must Remove Content, Not Just Mask Visually

**Anti-pattern:** drawing black rectangles over ID numbers in a PDF and saving. Underlying text often remains searchable and copyable. **Proper redaction** strips sensitive content from underlying PDF structures, scrubs related metadata/attachments, and re-verifies both visual rendering and text/object extraction with appropriate tools.

If a PDF is digitally signed, editing or redacting invalidates the old signature; establish proper workflows to issue clean versions and explain verification status. Never alter an original document required for preservation without managing provenance.

### 21.2. Converting PDF to Images Does Not Eliminate Personal Data

Images still hold identifiable content, QR codes, faces, or grade tables. Rasterized pages still require the same purpose, permissions, and retention. OCR or AI parsing constitutes further processing; if sent to a vendor, assess the new flow.

## 22. XML and Complex Structured Formats

Some academic systems or document exchanges use XML. Verify:

- XSD schemas **do not replace authorization** or field minimization;
- Disable unneeded external entities or network resolution: **XXE** lets parsers access unintended resources;
- Limit size, node counts, nesting depth, and entity expansion to curb DoS;
- Use hardened parsers; never build XML via string concatenation;
- Prevent multi-layer HTML/XML decoding bypasses;
- Enforce namespace/element/attribute allowlists per contract;
- Never trust sender-declared extensions or MIME types;
- When signing XML, verify canonicalization and exact signed subtrees to avoid partial-signing confusion.

**Example:** A `result.xml` carries `<student privateNote="...">` outside legacy schemas; if an importer parses needed tags yet stores the full raw blob indefinitely, excess data is still captured and exposed.

## 23. ZIP, Archives, and Binary Files

Compressing files saves bandwidth yet introduces attack surface:

| Issue | Example | Control |
| --- | --- | --- |
| Zip Slip/path traversal | Entry `../../private/file` | Normalize and validate extracted paths inside sandboxes |
| Archive bomb | Small archive expanding enormously | Cap uncompressed bytes, entry count, ratio, depth |
| Nested archives | ZIP inside ZIP multiple levels | Limit recursion and allowed file types |
| Symlinks/hardlinks | Entries pointing outside folder | Never follow unauthorized links |
| Encrypted archives | Cannot scan content while encrypted | Key-intake workflow and scan after valid decryption |
| Disguised executables | File `grades.pdf.exe` | Verify MIME/magic bytes and allowlist; ignore names |
| Duplicate names | Two entries sharing one name | Explicit collision rules preventing overwrites |
| Permission bits | Restoring overly permissive file modes | Apply controlled permissions; ignore sender bits |
| Hidden metadata | Filenames holding names, classes, IDs | Sanitize and use data-minimized manifests |
| Parser vulnerabilities | Buggy decompression libraries | Patch dependencies and sandbox |

### 23.1. Safe Processing Flow

Decompress **only after** verifying receipt permissions, input caps, and isolating in a sandbox; enforce CPU/disk/time quotas without system write access or execution privileges. Scan for malware and sensitive data once lawfully readable; never keep both archives and extracted contents forever out of convenience.

**Password-protected ZIPs do not replace sharing permissions:** anyone holding the password can read every file inside, including other tenants' files if bundled together.

## 24. Parquet, Avro, ORC, and Analytics Data Sharing

Columnar/binary formats carry schemas, row groups, metadata, and column statistics. A Parquet file can retain **more sensitive rows and columns than displayed query results**, especially when exported straight from warehouses.

Controls:

- Inspect actual file schemas, not just table/view names.
- Export only allowlisted fields and rows matching tenant, purpose, and period.
- Check whether row-group/statistics metadata leaks unintended details when shared.
- Never equate pseudonymized with anonymized; assess crosswalk linkage.
- Govern schema evolution: new columns must not auto-flow to all consumers.
- Limit bucket read permissions and query APIs; "analyst read" does not grant file export.
- Verify actual compression/encryption; binary format **does not mean encrypted**.
- Manage lakehouse snapshots, file versions, compaction, vacuuming, retention, and deletion semantics.
- Never confuse "row deleted in catalog" with purging every physical object and backup.
- Distinguish sharing warehouse tables from sharing unretractable file copies.

### 24.1. Watch Out for Inference in Analytics Targets

An aggregate report for a cohort of two learners can still reveal grades contextually despite lacking IDs. Apply cohort thresholds, overlapping-query reviews, or statistical disclosure controls per risk. **Never declare a file anonymous simply because it lacks an email column.**

## 25. Format Allowlists and Content-Types Cannot Be Trusted Alone

An uploaded file may have:

- Filename `marks.csv` while holding a ZIP or executable;
- Client-supplied `Content-Type: application/pdf` when bytes are not PDF;
- Double extensions, Unicode confusables, or path traversals;
- Polyglot content parsed differently by distinct tools;
- Declared header size differing from actual size;
- Valid MIME carrying macros/scripts/unsafe attachments;
- Validly parsed data whose processing purpose is unlawful.

### 25.1. Sender and Receiver Inspection Layers

1. **Business intake policy:** is this file permitted for this purpose?
2. **Protocol:** method, endpoint, authentication, signature, content length.
3. **Size/quantity limits:** bytes, pages, rows, columns, entries, nesting, decompression.
4. **Extension + MIME + magic bytes:** combine signals; trust no single indicator.
5. **Strict parsing:** handle encoding, overflows, unknown fields, external entities, and errors safely.
6. **Field-level schema:** types, columns, tenant, IDs, sources, freshness.
7. **Content security:** malware, formulas, active content, metadata/attachments, sensitive data.
8. **Storage:** governed quarantine, encryption/ACL, TTL, non-public.
9. **Post-validation release:** pass only validated data into approved sinks/purposes.
10. **Audit/outcomes:** log status/metadata needed without copying content into logs.

**Quarantine is still storage/processing**, requiring valid conditions to receive and inspect. If the source lacks conditions, never use "permanent quarantine" as an excuse to ingest first and decide later.

## 26. Integrity and Authenticity: Checksums, MACs, and Signatures

These terms are not interchangeable:

| Tool | What It Verifies | Limitation |
| --- | --- | --- |
| Checksum/cryptographic hash | File bytes match reference digest | If attacker alters both file and hash, no origin proof |
| HMAC/MAC | Integrity and authenticity between secret holders | Key management, rotation; does not prove purpose |
| Digital signature | Integrity and binding to trusted signing key | Must validate cert/key and exact signed byte scope |
| TLS | Confidentiality/integrity of one valid transit session | Does not protect files resting at source/destination |
| Hash in manifest | Verifies complete batch version received | Manifest itself needs protection and batch/tenant binding |
| Timestamp + nonce | Reduces replays, separates stale requests | Requires validity window and nonce/idempotency tracking |
| Application ACK | Recipient confirms one stage | Does not prove proper purpose use or deletion |

### 26.1. When to Use Manifests

For nightly certificate batches, a **manifest** can record `batchId`, source, recipient, purpose ID, schema version, file count, row count, digest, timestamp, and policy/version. Avoid placing learner names/emails in filenames or manifests when opaque references suffice.

Workflow:

1. Sender builds files matching approved schema and scope.
2. Sender hashes **actual bytes** and signs the manifest if end-to-end authenticity is required.
3. Receiver verifies origin/keys, manifest, timestamp, and idempotency.
4. Receiver recomputes digests, checks file/row/schema counts, and rejects mismatches.
5. Ingest into target systems only after validation; return separate ACKs for receipt, validation, and processing.

**Hashing a file holding out-of-purpose data does not authorize sharing it.** Signatures prove "who signed these bytes" under a trust model, not legal authority to disclose data.

## 27. Content Encryption and Key Governance

Message/file encryption protects data if exposed in temporary storage or across multiple intermediaries. Design:

- **Key model:** match partners/file types/purposes rather than reusing one shared password across all exports.
- **Decryption authority:** strictly authorized recipients with verified identity and key custody.
- **Rotation/revocation:** handle expired keys, departed staff, or compromised credentials.
- **Key storage:** KMS/HSM or dedicated vaults—never hardcode in source, wikis, or logs.
- **Authenticated encryption:** use vetted algorithms/modes detecting tampering; never roll custom crypto.
- **Envelope encryption:** separate data encryption keys and key-encryption keys where suitable.
- **Backup/recovery:** protect both data and keys; losing keys loses recovery capability.
- **Scope:** never substitute "full-file encryption" for field minimization or object permissions.

**Avoid obsolete algorithms or passwords derived from field names/birth dates.** When passwords must be transmitted to open files, use an independent channel and recipient verification commensurate with risk; avoid sending passwords inside the same conversation as the file without extra safeguards.

### 27.1. Do Not Confuse Encryption with Anonymization

Parties holding keys can decrypt records, so encrypted data **can remain personal data** carrying full duties. Pseudonymization also does not equal anonymization while linkage paths to identity remain.

## 28. Malware Scanning, DLP, and Sensitive Content Checks

**Malware scanners** catch malicious files; **DLP (Data Loss Prevention)** helps spot/block out-of-policy disclosures. No tool alone proves valid purpose or zero leakage.

| Control | What It Does | Blind Spots |
| --- | --- | --- |
| Antivirus/malware scanner | Detects known malicious patterns/actions | Novel malware, undecrypted encrypted files |
| Content type/magic | Catches basic mismatches | Format-valid files still hold excess data |
| DLP pattern matching | Detects IDs, emails, tokens, numbers by pattern | False positives/negatives, misses context |
| Data classification/labels | Guides policies and sharing routes | Mislabeling or unenforced labels |
| Schema allowlist | Blocks out-of-contract fields | Valid field types can still be wrong scope |
| Egress proxy | Governs outbound domains/endpoints | Encrypted/opaque payloads not always inspectable |
| Scoped human review | Analyzes exceptions and context | Reviewers themselves may view excess PII |
| Runtime tests | Proves live payloads and recipients | Covers only tested scenarios |

### 28.1. Do Not Create New Leaks via Scanners

Uploading real files to an external scanning service **is itself a data-sharing flow**. Assess the vendor, role, sent data, retention, and processing location. Where possible, run organization-managed scanners in approved regions and use minimal/synthetic samples for testing.

## 29. Error Handling, Retries, and Observability

Transfer errors frequently cause leaks: services log raw HTTP request bodies, exceptions dump JSON, or file paths expose emails/CSV lines while debugging.

### 29.1. What Should Logs Contain?

| Useful to Log | Avoid Logging by Default |
| --- | --- |
| Transfer ID, batch/job ID | Full CSV/JSON/PDF |
| Sender/recipient registry references | API tokens, keys, signed URLs |
| Purpose ID, policy/schema version | Unneeded full names/emails/personal IDs |
| Channel and verification status | Private keys, passphrases |
| Record/byte counts processed | Raw support notes, health data |
| Digest/manifest ref if needed | Attachments or memory dumps |
| Timestamps, retry counts, error categories | `Authorization` headers, cookies |
| Per-target workflow status | Others' data contents inside error messages |

A file digest does not waive data-reduction principles: on small/predictable datasets, hashes can aid inference. Assess purpose, access permissions, and retention for evidence too.

### 29.2. Retries Must Be Idempotent and Never Widen Scope

When resending a batch after timeout:

- Retry only the approved **batch, version, recipient, and purpose**.
- Never switch endpoints to another host just "to make it work."
- Never strip validation to bypass errors.
- Use idempotency keys/nonces to prevent duplicate writes.
- Re-check tokens/policies/consent/rights against runtime conditions.
- Never retain full payloads in DLQs indefinitely.
- Separate transport ACKs, validation ACKs, and business processing ACKs.
- When rejected for legal/purpose reasons, **do not auto-retry continuously** like a network blip.

## 30. Channel- and Format-Bound Data-Sharing Contracts

A data contract prevents teams from arbitrarily picking formats/channels, adding columns, or swapping recipients without review.

```yaml
shareContractId: exam-schedule-disclosure-v2
owner: education_operations
purpose:
  id: approved_exam_schedule_notification
  reviewRef: PRIVACY-REVIEW-REQUIRED
  noticeRef: NOTICE-VERIFIED-BY-OWNER
source:
  system: course_exam_service
  tenantScope: school-A
recipient:
  registryRef: authorized-notification-processor
  roleReviewRef: PROCESSOR-ROLE-REVIEW
  authorizedPurpose: approved_exam_schedule_notification
data:
  subjectGroups: [registered_learners]
  allowlistFields:
    - tenantRef
    - recipientRef
    - courseRef
    - examAt
  excludedFields:
    - fullDateOfBirth
    - assessmentScore
    - healthNotes
    - rawSupportTicket
  maxRecordsPerBatch: 500
  dataClassReview: REQUIRED
format:
  type: application/json
  schemaRef: exam-schedule-notification-schema-v2
  rejectUnknownFields: true
  maxPayloadBytes: 2097152
transport:
  channel: https
  minimumProtocolPolicyRef: TLS-POLICY-CURRENT
  recipientIdentityRef: APPROVED-ENDPOINT-REGISTRY
  requestAuthentication: short_lived_scoped_token
  replayProtection: timestamp_and_idempotency
  requestSignature: optional_per_contract_review
security:
  logging: metadata_only
  temporaryObjectTTLRef: EXPORT-TTL-POLICY
  recipientAcknowledgement: required_when_applicable
lifecycle:
  destinationRetentionRef: PROCESSOR-RETENTION-APPROVED
  rightsChannelRef: RIGHTS-SYNC-CHANNEL
  expiryAction: delete_or_restrict_as_applicable
governance:
  approvalStatus: proposed_example_only
  requiredChangeReview:
    - new_recipient
    - new_field
    - new_purpose
    - new_transport
    - new_format
    - new_region
    - retention_change
```

**This is a synthetic configuration**, not proof of lawful basis. Live policies must sit in controlled, versioned stores with authorized approvers; never let senders supply `approvalStatus` or `recipientIdentityRef` in requests to self-authorize.

## 31. TypeScript Example: Pre-Transmission Validation

Senders should emit payloads only after obtaining a **valid decision from a trusted registry**. This function illustrates **technical checks** across channel, recipient, tenant, purpose, format, and fields; **it makes no legal conclusions**.

```ts
type ShareContract = {
  contractId: string;
  approved: boolean;
  senderId: string;
  recipientId: string;
  tenantId: string;
  purposeId: string;
  dataClass: "ordinary_personal" | "sensitive_personal";
  allowedFields: readonly string[];
  allowedFormat: "json" | "csv";
  approvedChannel: "https" | "sftp";
  expiresAtMs: number;
};

type ShareRequest = {
  authenticatedSenderId: string;
  recipientId: string;
  tenantId: string;
  purposeId: string;
  format: "json" | "csv";
  channel: "https" | "sftp";
  fields: readonly string[];
  dataClass: ShareContract["dataClass"];
};

type ShareDecision =
  | { allow: true; contractId: string }
  | { allow: false; reason: string };

function validateShareScope(
  contract: ShareContract,
  request: ShareRequest,
  nowMs: number,
): ShareDecision {
  if (!contract.approved || nowMs >= contract.expiresAtMs) {
    return { allow: false, reason: "contract_not_active" };
  }
  if (request.authenticatedSenderId !== contract.senderId) {
    return { allow: false, reason: "sender_mismatch" };
  }
  if (request.recipientId !== contract.recipientId) {
    return { allow: false, reason: "recipient_mismatch" };
  }
  if (request.tenantId !== contract.tenantId) {
    return { allow: false, reason: "tenant_mismatch" };
  }
  if (request.purposeId !== contract.purposeId) {
    return { allow: false, reason: "purpose_mismatch" };
  }
  if (request.dataClass !== contract.dataClass) {
    return { allow: false, reason: "data_class_mismatch" };
  }
  if (
    request.format !== contract.allowedFormat ||
    request.channel !== contract.approvedChannel
  ) {
    return { allow: false, reason: "format_or_channel_denied" };
  }
  const allowed = new Set(contract.allowedFields);
  if (
    request.fields.length === 0 ||
    new Set(request.fields).size !== request.fields.length ||
    request.fields.some((field) => !allowed.has(field))
  ) {
    return { allow: false, reason: "field_scope_denied" };
  }
  return { allow: true, contractId: contract.contractId };
}
```

### 31.1. What This Example Does Not Yet Do

- Does not verify **legal conditions** for contents or subject rights; those require separate reviews and policies.
- Does not authenticate recipient identity via TLS/OAuth; `recipientId` must bind via trusted endpoint registries.
- Does not inspect actual payloads to ensure keys match `request.fields`. Parse/serialize per approved schemas, checking **final bytes**.
- Does not verify row/tenant scope in data sources, live consent states, or rights at use time.
- Does not handle checksums, digital signatures, retries, payload sizes, token scopes, logs, file TTLs, or malware scans; those require additional layers.
- Does not directly govern multi-tenant exports; those need separate review and batch isolation.
- `approved` in this sample cannot be supplied by clients; production needs audited server-side registries.
- View permissions on one record never grant bulk dataset export.

**Goal:** learners see **where to place gates** and what must integrate, without mistaking sample code for a production crypto library or legal solution.

## 32. Vitest Example: Verifying Denial of Wrong Channels and Contents

```ts
import { describe, expect, it } from "vitest";

const contract: ShareContract = {
  contractId: "exam-notice-demo",
  approved: true,
  senderId: "course-exam-service",
  recipientId: "authorized-processor",
  tenantId: "school-A",
  purposeId: "exam_schedule_notice",
  dataClass: "ordinary_personal",
  allowedFields: ["tenantRef", "recipientRef", "courseRef", "examAt"],
  allowedFormat: "json",
  approvedChannel: "https",
  expiresAtMs: 2000000000000,
};

const valid: ShareRequest = {
  authenticatedSenderId: "course-exam-service",
  recipientId: "authorized-processor",
  tenantId: "school-A",
  purposeId: "exam_schedule_notice",
  dataClass: "ordinary_personal",
  fields: ["tenantRef", "recipientRef", "courseRef", "examAt"],
  format: "json",
  channel: "https",
};

const nowMs = 1900000000000;

describe("secure disclosure scope", () => {
  it("allows only the approved scope", () => {
    expect(validateShareScope(contract, valid, nowMs))
      .toEqual({ allow: true, contractId: "exam-notice-demo" });
  });

  it("denies another tenant", () => {
    expect(validateShareScope(
      contract,
      { ...valid, tenantId: "school-B" },
      nowMs,
    )).toEqual({ allow: false, reason: "tenant_mismatch" });
  });

  it("denies a different recipient even with HTTPS", () => {
    expect(validateShareScope(
      contract,
      { ...valid, recipientId: "unapproved-ai-vendor" },
      nowMs,
    )).toEqual({ allow: false, reason: "recipient_mismatch" });
  });

  it("does not reuse one purpose for another", () => {
    expect(validateShareScope(
      contract,
      { ...valid, purposeId: "marketing_segmentation" },
      nowMs,
    )).toEqual({ allow: false, reason: "purpose_mismatch" });
  });

  it("denies newly added sensitive fields", () => {
    expect(validateShareScope(
      contract,
      { ...valid, fields: [...valid.fields, "healthNotes"] },
      nowMs,
    )).toEqual({ allow: false, reason: "field_scope_denied" });
  });

  it("denies a channel or format not approved", () => {
    expect(validateShareScope(
      contract,
      { ...valid, format: "csv", channel: "sftp" },
      nowMs,
    )).toEqual({ allow: false, reason: "format_or_channel_denied" });
  });

  it("denies inactive or expired contracts", () => {
    expect(validateShareScope(
      { ...contract, approved: false },
      valid,
      nowMs,
    )).toEqual({ allow: false, reason: "contract_not_active" });
    expect(validateShareScope(
      contract,
      valid,
      contract.expiresAtMs,
    )).toEqual({ allow: false, reason: "contract_not_active" });
  });
});
```

These tests are **illustrative examples, not claimed as executed**. In real implementations, add integration tests covering live endpoints/certificates and identities, final serialization, tenant queries, minimization, MIME/parsers, CSV injection, signed URLs, malware/quarantine, vendor acknowledgements, and cross-system subject rights.

## 33. Post-Receipt: Use, Retention, Onward Sharing, and Rights Fulfillment

A successful transfer **does not end data protection obligations**. Destinations may store data in databases, caches, logs, staging files, warehouses, pass to subprocessors, build AI features, or snapshot backups. Govern copies under the same **purpose scope and actual roles**, applying per-activity conditions and retention.

| Stage at Destination | Question to Answer | Evidence |
| --- | --- | --- |
| Receive | Did recipient authenticate exact origin and scope? | Verified receipt ID |
| Validate | Do schema, checksum, tenant, data class, and purpose match? | Validation status |
| Import | Did data enter only approved systems? | Sink mapping, job status |
| Use | Are new consumers using it out of purpose? | Access/purpose policy |
| Retain | Which rule governs files, logs, and backups? | Retention policy/version |
| Change | Are corrections/consent updates synced? | Versioned events and reconciliation |
| Rights | Who handles access, provision, rectification, restriction, objection, erasure? | Per-party workflows/statuses |
| End | When purpose/contract ends, how are return/deletion/restriction handled? | Scope-bound confirmation/verification |

### 33.1. Do Not Confuse Three Acknowledgement Levels

- **Transport ACK:** bytes reached the endpoint or server.
- **Validation ACK:** contents verified against schema, checksum, origin, and technical rules.
- **Processing ACK:** records ingested into business functions within scope.
- **Lifecycle/rights completion:** lifecycle/rights requests executed and reconciled where required.

If a vendor returns "HTTP 200" without schema checks, do not conclude data was processed cleanly. If a vendor returns "Deletion request received," do not conclude **deletion is done**.

### 33.2. Post-Transfer Rectification and Erasure

Suppose a school sent certificate copies containing misspelled learner names. Upon correction, clarify who may edit the source, which recipients must update, whether historical retention duties apply, and how to reconcile. If a subject requests erasing data sent for marketing, separate activities that must halt from academic records retained under independent grounds. **There is no universal "undo transfer" button**: downloaded files may persist; recipient governance and cooperation agreements are essential.

### 33.3. Backups, DLQs, and Replays

In event-driven systems, an approved erasure may delete rows at source while a **DLQ/replay job** later resends stale records to recipients. Enforce version/tombstone/restriction guards at export and import points, plus restore processes re-applying active rights decisions. **Setting a `deleted` flag in the primary DB does not invalidate exported files or processor backups.**

## 34. Responding to Misdirected Recipients, Wrong Payloads, or Wrong Channels

Sharing incidents arise from wrong emails, wrong endpoints, plaintext channels, uncleaned files, leaked keys, or recipients forwarding out of purpose. Maintain runbooks graded by **impact on affected individuals**, not solely technical severity.

### 34.1. Response Steps

1. **Early detection and reporting:** discoverer logs timestamp, transfer/job ID, registry recipient, data categories, and symptoms; never post raw files in public channels.
2. **Contain impact:** pause flows, revoke tokens/links where appropriate, block consumers, instruct recipients to halt use/onward sharing per procedure.
3. **Preserve minimal evidence:** policy versions, checksums/manifests, bytes/row counts, endpoints, download/recipient acknowledgement statuses; never delete evidence needed for investigation.
4. **Determine scope:** count of people, data categories, actual recipients, downloaded/forwarded files, children/sensitive data.
5. **Assess obligations:** Privacy/Legal/Security evaluate risk and statutory notification timelines/conditions under actual applicable law. Staff must never dismiss obligations merely because "we asked the recipient to delete."
6. **Remediate:** fix data contracts, endpoint registries, sender/recipient validation, export permissions, confirmation UIs, or delivery channels.
7. **Post-incident follow-up:** gather processing statuses and evidence from recipients; track open actions.
8. **Re-drill:** test equivalent scenarios with synthetic data and update training.

### 34.2. Never Promise What Cannot Be Proven

You may report "link access revoked" when true; **never state "nobody read the file"** without solid evidence. Even with provider access logs, logs rarely prove data was unseen via other routes. Report honestly on known scope, unknowns, and next steps.

## 35. Release Gates and Continuous Controls

### 35.1. Changes That Must Trigger Re-Evaluation

- Adding columns, sensitivity, subject types, or data volume.
- Changing recipients, webhook URLs, mail addresses, regions, or subprocessors.
- Switching formats from aggregate JSON to raw CSV/Excel.
- Exposing new fields in API responses or nested objects.
- Pivoting from quality reports to AI/marketing/other partners.
- Extending retention in staging, topics, files, logs, or object storage.
- Changing authentication/tokens, TLS termination, certificates, secrets, or keys.
- Changing consent, rights designs, or special-status subject data.
- Enabling new export/download/file-forwarding features.
- Moving from SFTP to cloud shared buckets or from portals to email.
- Upgrading parsers/serializers, spreadsheet libraries, archive tools, or API gateways.
- Detecting repeated exports, tenant bugs, DLP false negatives, or incidents.

### 35.2. CI/CD and Runtime Gates

| Test Level | What It Should Catch | Example |
| --- | --- | --- |
| Static/schema review | New fields/formats, full-object serialization | PR diffs and data contracts |
| Unit | Purpose/tenant/recipient/field checks | Functions rejecting bad scopes |
| API integration | TLS/auth, responses, and endpoints | Network payloads match allowlist |
| File integration | Real CSV/Excel/PDF/ZIP outputs | No hidden data, formula execution risk |
| Object storage | ACLs, signed URL expiry, link sharing | Only exact principal downloads |
| Event/queue | ACLs, replays, DLQs, retries | No re-emission of restricted data |
| Vendor sandbox | Schema contracts, ACKs, and errors | Receiver avoids logging full payloads |
| Restore/tabletop | Rights/retention and incidents | Permissions hold post-snapshot |
| Production monitoring | Schema/purpose drift, key expiry | Alerts/pauses upon violation |

**Never test security on real personal records without valid conditions and safeguards.** Prefer synthetic data, mock tenants, test accounts, and contract fixtures. If production verification is ever needed, establish dedicated scope and risk-reduction safeguards.

## 36. Transport and Format Controls Test Matrix

The scenarios below serve as a test catalog for learners and engineering teams; **not every item applies identically to every channel**.

| ID | Scenario | Expected Outcome |
| --- | --- | --- |
| SHARE-01 | Transmit file with emails over plaintext HTTP | Rejected by transport policy |
| SHARE-02 | HTTPS uses untrusted certificate | Client refuses to skip certificate validation |
| SHARE-03 | Valid certificate issued for another domain | Hostname mismatch rejected |
| SHARE-04 | Client sets `verify=false` to "fix errors" | Test/config review fails |
| SHARE-05 | TLS terminates at proxy; next hop unprotected properly | Reviewed and internal segment hardened |
| SHARE-06 | Valid mTLS client lacks dataset permissions | Application authorization denies |
| SHARE-07 | Active API token lacks export scope | Action-level denial |
| SHARE-08 | Tenant A token/service account requests Tenant B data | Backend blocks cross-tenant |
| SHARE-09 | Partner name in request differs from recipient registry | Denied/routed to review |
| SHARE-10 | Operator swaps webhook URL to unknown host | Change approval/endpoint allowlist blocks |
| SHARE-11 | Partner changes recipient email post-approval | Recipient locked; re-approval needed |
| SHARE-12 | Encrypted file carries out-of-purpose health fields | Field/purpose validation fails |
| SHARE-13 | HMAC header altered after signing | Signature verification fails |
| SHARE-14 | Valid HMAC yet wrong tenant inside event | Tenant/business gate fails |
| SHARE-15 | Webhook resent with identical event ID | Idempotency prevents duplicate records |
| SHARE-16 | Stale event replayed with out-of-window timestamp | Anti-replay rejects |
| SHARE-17 | Parser re-serializes JSON before verifying raw-body HMAC | Exact bytes checked; mismatch detected |
| SHARE-18 | Filename contains `../` traversal | Rejected/safely normalized |
| SHARE-19 | SFTP host key changes unexpectedly | Never blindly ignore host identity |
| SHARE-20 | Partner A's SFTP account reads Folder B | ACL/chroot or isolation blocks |
| SHARE-21 | Incomplete batch upload ingested by ETL | Manifest/atomic completion blocks |
| SHARE-22 | Imported file bytes altered against old manifest | Digest/signature check fails |
| SHARE-23 | Sender delivers hash over same unauthenticated channel | Single hash not accepted as proof of origin |
| SHARE-24 | Email autocomplete selects out-of-contract person | Recipient verification warns/blocks |
| SHARE-25 | ZIP password sent inside same attached email | Policy requires stronger separate mechanism |
| SHARE-26 | CC leaks multiple learners' emails | Out-of-scope lists never sent |
| SHARE-27 | PII file sent to broadly accessible shared mailbox | Recipient/access review fails |
| SHARE-28 | Signed URL outlives contractual window | Expiry/cleanup policy fails |
| SHARE-29 | Signed URL forwarded to another person | Evaluate portal auth/recipient binding |
| SHARE-30 | Link revoked after recipient already downloaded | Do not claim downloaded copies retracted |
| SHARE-31 | Object bucket public by default | Storage ACL test fails |
| SHARE-32 | Link URL holds learner email/query token | Never put PII/secrets in URLs |
| SHARE-33 | JSON serializer auto-emits new `healthNotes` column | Unknown-field allowlist blocks |
| SHARE-34 | JSON carries nested sensitive `debug.rawRequest` | Schema/content review catches |
| SHARE-35 | Client claims valid purpose without backend verification | Deny trusted-purpose mismatch |
| SHARE-36 | Batch export mixes IDs from two tenants | Every record checked, not just header |
| SHARE-37 | CSV contains value starting with `=` opened in spreadsheet | Prevent unintended formula execution from untrusted data |
| SHARE-38 | CSV contains newlines/quotes/delimiters in fields | Parser round-trips columns and data cleanly |
| SHARE-39 | Leading zero in learner ID stripped by spreadsheet | Export/import as text preserves identifiers |
| SHARE-40 | CSV lacks encoding contract | Prevents garbled names or mis-merges |
| SHARE-41 | Excel holds hidden sheet from another school | Never send files with out-of-scope sheets |
| SHARE-42 | Workbook holds external links/sensitive pivot caches | Strip/restrict unneeded contents |
| SHARE-43 | `.xlsm` with macros renamed to `.xlsx` | Inspect actual content, never trust extension |
| SHARE-44 | PDF covers ID numbers with black rectangles | Redaction text/object check fails |
| SHARE-45 | PDF retains attachments/metadata with emails and names | Metadata/attachment scan catches |
| SHARE-46 | PDF digital signature invalidated after edits | Never claim old signature stays valid |
| SHARE-47 | XML parser enables external entities | Parser hardening test fails |
| SHARE-48 | XML contains elements/attributes outside allowed XSD | Rejected or safely handled per contract |
| SHARE-49 | ZIP contains `../../outside.txt` | Sandboxed extraction writes nothing outside |
| SHARE-50 | Tiny ZIP decompresses past quota | Uncompressed size/recursion caps enforce |
| SHARE-51 | Archive contains disguised executable | File allowlist/content scan blocks |
| SHARE-52 | Parquet exported from view retains extra raw columns | Inspect schema/row groups and scope |
| SHARE-53 | Pseudonymous data called strictly anonymous | Assess linkability and mapping |
| SHARE-54 | Dashboard aggregate cohort holds one learner | Disclosure guard blocks inference |
| SHARE-55 | Data contract shifts from aggregate to row-level unreviewed | Schema/purpose change gate blocks |
| SHARE-56 | New event consumer is marketing CRM | Denied auto-access to academic topics |
| SHARE-57 | DLQ keeps personal payloads indefinitely | TTL/ACL and cleanup tests fail |
| SHARE-58 | Logs print raw `Authorization` headers or signed URLs | Redaction test fails |
| SHARE-59 | Retry auto-fails over to another URL on network error | Block failover to unapproved targets |
| SHARE-60 | Vendor ACKs HTTP 200 despite schema error | Never mark business processing succeeded |
| SHARE-61 | Vendor reports deletion received, completion unconfirmed | Rights workflow stays pending |
| SHARE-62 | Restore brings back erased file | Rights reapply/reconciliation |
| SHARE-63 | Learner A requests copy; export includes B's group work | Strip/protect others' info |
| SHARE-64 | Signing cert present yet signature omits extra files | Verify signature/manifest scope |
| SHARE-65 | Recipient forwards file to unagreed AI vendor | Downstream-use governance blocks/remediates |
| SHARE-66 | Cloud storage region/remote support changes | Re-assess jurisdiction and transfer conditions |
| SHARE-67 | External scanner receives sensitive files unreviewed | Block/assess separate processor and purpose |
| SHARE-68 | View user triggers full-warehouse export | Separate export authz, volume, and purpose |
| SHARE-69 | `Content-Type` claims PDF yet bytes differ | MIME/magic/parser verification |
| SHARE-70 | Tool returns errors containing full file contents | Error response/log minimization |
| SHARE-71 | Valid-schema upload holds out-of-scope children's data | Legal/data-class gate blocks use |
| SHARE-72 | Signed URL logged into app telemetry | Scanner/logging catches capability leak |

### 36.1. Expectations for the Test Suite

Each case should specify **synthetic data, actor, recipient, source, tenant, purpose, data category, transport, format, policy/schema version, action, expected outcome, evidence, and owner**. Inspect **both actual bytes/files and downstream**, not just HTTP 200 status. Passing at source is insufficient if recipients store out-of-scope copies.

## 37. End-to-End Case Study: Transferring Exam Results to a Certification Body

### 37.1. Context

Platform A manages learners across three schools: X, Y, and Z. After final exams, A must provide Organization C with data needed to reconcile certificates. Current services:

- `identity_service`: accounts, emails, phone numbers;
- `assessment_service`: grades, exam IDs, pass/fail outcomes;
- `submission_store`: assignments, files, images;
- `support_service`: tickets, including sensitive notes;
- `event_bus`: exam statuses;
- `export_worker`: creates CSV/XLSX/PDF/ZIP;
- `portal_storage`: temp files and signed URLs;
- `certificate_partner_api`: Organization C's HTTPS endpoint;
- `rights_orchestrator`: handles rectification, provision, and erasure per conditions.

An academic coordinator wants to "send everything just to be safe," runs `SELECT *` across three tables, builds an Excel workbook with a hidden sheet holding support notes, and zips it with a password. Initially the file goes as an email attachment. A colleague suggests an HTTPS API using C's token without defining a schema; another wants to hook Marketing CRM into the flow to advertise certificates.

### 37.2. Pre-Channel Classification

| Question | What Needs Clarification |
| --- | --- |
| True purpose | Verify/issue certificates, not default advertising |
| Roles of A and C | Who determines purpose and retention; who is processor/controller? |
| Needed data | Scoped IDs, pass results, status/version, and certificates if needed |
| Unneeded data | Support notes, full DOB, health info, granular assignments if unneeded |
| Subject groups | Which schools' learners; are children/sensitive groups present? |
| Processing conditions | Authority to transfer and receive under law, agreements, notices |
| Recipients | Approved C endpoints/accounts; any recent changes? |
| Channel | Schema-contracted API or permissioned TTL portal; no ad-hoc sends |
| Format | Allowlisted JSON or minimal structured file; never copy raw workbooks |
| Lifecycle | When grades change or certificates revoke, how does C sync and handle? |

### 37.3. Proposed Architecture

```mermaid
flowchart TD
    S["Assessment Source of Truth"] --> P["Purpose/Legal/Recipient Gate"]
    P --> Q{"Scope approved?"}
    Q -->|"No"| STOP["Deny or require narrowing"]
    Q -->|"Yes"| E["Extractor: exact fields + exact tenant"]
    E --> V["Schema/quality/format validation"]
    V --> C["Checksum/manifest + minimal logs"]
    C --> T["Authenticated HTTPS or suitable portal/SFTP"]
    T --> R["Recipient C: verify auth + schema + digest"]
    R --> ACK["Separate receive/validate/process ACKs"]
    R --> DB[("Certificate Records with retention")]
    DB --> RIGHTS["Correction/rights synchronization"]
    RIGHTS --> S
    ACK --> AUD["Reconciliation and audit"]
    RIGHTS --> AUD
```

### 37.4. Comparing Three Options

**Option 1 — Password-protected Excel ZIP via email:** Risks misdelivery, hidden sheets, macros/formulas, weak passwords, and mailbox copies. Consider only if purpose, data, recipient, format, safeguards, and policy genuinely permit; never default to it as "guaranteed safe."

**Option 2 — Dedicated portal with expiring downloads:** Improves recipient authentication and temp-file governance. Still verify **file contents, forwarded links, downloaded copies, recipients, and retention**.

**Option 3 — HTTPS API with allowlisted JSON schema:** Simplifies automation and per-record checks on identity, purpose, tenant, and quality. Still requires token scopes, field allowlists, rate limits, delivery evidence, and rights governance at C. **An API sending clean JSON does not guarantee the destination avoids out-of-purpose forwarding.**

### 37.5. Go-Live Acceptance Criteria

1. Tests prove X/Y/Z sources isolate cleanly; zero profiles from other schools.
2. Files/APIs carry only fields proven necessary for certificates.
3. No health notes, assignment contents, hidden columns, or unneeded metadata.
4. Sharing conditions and transparent notices verified under applicable law.
5. Destinations authenticated/registered with approved purpose and format.
6. TLS and certificates validated across all relevant hops; tokens scoped and rotated.
7. Manifests/digests/ACKs verify exact bytes/versions where needed.
8. Zero CSV formula injection or broken PDF redaction when those formats are used.
9. Zero raw payloads, passwords, links, or tokens in system logs.
10. Tested grade corrections, certificate revocations, and scoped rights sync.
11. Temp files, DLQs, vendors, and backups have retention and cleanup.
12. Marketing/AI barred from subscribing or reusing files under unapproved purposes.
13. Stop triggers exist when source/recipient/schema changes or tests fail.
14. Misdelivery incidents have contacts and runbooks without promising retraction of all downloaded copies.

**Conclusion standard:** "Transferred successfully" covers only transport. "Control-compliant sharing" requires **evidence pre-transfer, in-transfer, at destination, and post-receipt**, with documented residual risks/limitations.

## 38. Common Anti-Patterns

| Anti-Pattern | Why Wrong | Better Alternative |
| --- | --- | --- |
| "HTTPS is enough" | Checks neither purpose, content, nor recipient | Legal/purpose/recipient + schema/transport gates |
| "Encrypt ZIP and send to anyone" | Recipients and scope can still be wrong | Recipient authorization and field minimization |
| "Password in same email for convenience" | Defeats channel separation and verification | Proportionately protected separate key channel |
| "Filename holds tenant so tenant is right" | Filenames are spoofable metadata | Derive tenant from backend/source queries |
| "Save-as PDF makes it safe" | Underlying content/metadata/attachments remain | Format-aware validation |
| "Hiding Excel sheet deletes data" | Underlying bytes still hold sheets/columns | Generate fresh files from allowlists |
| "Black boxes cover text in PDF" | Text/objects remain extractable | True redaction and verification |
| "CSV is just text, harmless" | Spreadsheets can evaluate formulas | Format-specific sanitization and testing |
| "JSON uses TLS so `SELECT *` is fine" | TLS does not minimize payloads | Explicit DTOs/schemas and reject unknown fields |
| "Browser-sent `Content-Type` is trustworthy" | Clients can forge headers | Magic bytes, parsers, and policies |
| "Virus scanning alone suffices" | Wrong purposes/fields are not malware | Separate privacy and schema checks |
| "Checksum means trusted sender" | Hashes do not authenticate origin alone | Signatures/MACs and recipient reviews |
| "Webhook has HMAC so trust all events" | Signed payloads can still hold wrong tenant/role | Object/purpose/rights validation |
| "Vendor HTTP 200 means data deleted" | 200 may only mean receipt | Separate business/lifecycle ACKs |
| "Signed URL expired means file deleted" | Objects/downloaded copies persist | Object TTLs + downstream governance |
| "Read-only warehouse cannot export" | `SELECT` can still create copies | Export/egress policies |
| "Quarantine permits receiving any data" | Receiving/storing is still processing | Condition gates before ingestion |
| "Dropped email so Parquet is anonymous" | Tokens/metadata and linkage remain | Linkability reviews |
| "Engineer logs secrets to debug" | Logs open new exposure paths | Safe logging and secrets management |
| "Network error retries to another URL" | Can switch recipients/regions | Fail closed; approved endpoint lists |
| "Report misdelivery via public email with attachment" | Spreads even more copies | Controlled incident channels |

## 39. Transport and Format Controls Checklist

- [ ] Purpose, processing conditions, sources, and affected individuals determined.
- [ ] Roles and responsibilities allocated across sender, recipients, and onward processors.
- [ ] Recipient registry and verified endpoints/addresses maintained; destination changes reviewed.
- [ ] Notices, consent, or exceptions evidenced where applicable conditions require.
- [ ] Field/record/time/tenant allowlists enforced; **never** export full objects or `SELECT *` by default.
- [ ] Data contracts/versions, schemas, formats, content-types, sizes, and retention defined.
- [ ] Sensitive categories, children, and third-party info checked where relevant.
- [ ] HTTPS/SFTP/portal/queue/email channel chosen per risk and task.
- [ ] Clients validate certificates/hostnames; never bypass TLS checks.
- [ ] TLS termination and post-proxy internal hops assessed.
- [ ] Tokens/credentials scoped by service, purpose, recipient, duration; secrets absent from logs.
- [ ] For webhooks, raw-body signatures, timestamps, replay/idempotency, and tenant policies enforced where needed.
- [ ] For SFTP, host keys, user isolation, folder permissions, and batch completion verified.
- [ ] For email, addresses/CC/BCC verified; no sensitive details in subjects/filenames.
- [ ] For signed URLs, private objects, scoped downloaders, short TTLs, and temp-file cleanup enforced.
- [ ] Never confuse URL revocation with deleting downloaded copies.
- [ ] API/JSON validates schema fields and nested data; never trusts client-supplied purposes/tenants.
- [ ] CSV/TSV handles encoding, delimiters, type inference, and formula injection.
- [ ] XLSX inspects hidden sheets/rows, comments, formulas, external links, and metadata.
- [ ] PDF redaction removes real underlying content; checks attachments/metadata and signatures where present.
- [ ] XML uses hardened parsers limiting external entities, nesting, and schemas.
- [ ] ZIP/archives verify paths, uncompressed sizes, entry counts, and symlinks.
- [ ] Parquet/Avro/ORC exports match exact schemas, object permissions, metadata stats, and retention.
- [ ] Hashes/signatures/manifests checked per integrity and origin trust requirements.
- [ ] Payload/file encryption and key governance active where needed without custom crypto.
- [ ] Staging/quarantine files and extracted contents carry TTLs, least privilege, and appropriate scans.
- [ ] DLP/malware scanners do not create unreviewed sharing flows.
- [ ] Logs, errors, retries, and DLQs avoid storing full payloads/tokens/links beyond need.
- [ ] Separate transport receipt, validation, processing, and rights completion.
- [ ] Lineage/recipients/retention enable handling rectification, restriction, objection, and erasure where applicable.
- [ ] Restores/replays verified not to resurrect restricted/erased data.
- [ ] Misdelivery incident runbooks, contacts, impact-containment steps, and notice evaluations exist.
- [ ] Negative tests cover channels, file contents, actors, tenants, purposes, and recipients.
- [ ] Drift monitoring catches schema, URL, certificate, region, recipient, or format changes.
- [ ] Audit evidence supports accountability without copying full personal data.

## 40. Self-Check Questions and Exercises

### 40.1. Questions

1. Why can HTTPS not prove a dataset is authorized to share?
2. Distinguish transport from format using a certificate-report example.
3. When a partner changes its webhook domain, what checks must run?
4. How do server-authenticated TLS, mTLS, OAuth tokens, and HMAC request signatures differ?
5. Does ingress TLS protect the whole path to a vendor behind internal proxies?
6. If a record is well encrypted yet holds out-of-purpose data, how must it be handled?
7. Why is a standalone checksum insufficient to authenticate a sender?
8. What distinguishes receipt ACK, validation ACK, processing ACK, and erasure completion?
9. Why can a plain-text CSV carry dangerous formulas?
10. Why should a simple "add apostrophe" rule be tested against target spreadsheets?
11. What causes leading zeros in student IDs to vanish on Excel import?
12. What leaks can hidden sheets, pivot caches, and metadata cause in workbooks?
13. Why is drawing black rectangles in a PDF not redaction?
14. What bugs arise if an XML parser permits unneeded external entities?
15. How do Zip Slip and ZIP bombs differ?
16. Is a Parquet file without an email column guaranteed anonymous?
17. How can signed URLs be forwarded, and why does link expiration not delete files?
18. Does a user with `VIEW` permission automatically hold `EXPORT` permission?
19. Why must a webhook with a valid HMAC still undergo tenant and purpose checks?
20. When a vendor says "deletion command received," what still requires verification?
21. How can retries/backfills defeat a consent withdrawal in practice?
22. How can a DLP scanner introduce a new data-sharing flow?
23. Where can a filename containing an email leak data?
24. When should signed manifests and per-partner key governance be required?
25. How can a small-cohort statistical report lacking IDs still expose an individual?
26. Why does "virus scan clean" not prove valid purpose?
27. During a misdelivery incident, why retain minimal metadata rather than copying the file across investigations?
28. Which changes re-trigger transport and format reviews?
29. How do you prove no new fields leak from serializers after migrations?
30. How do you verify recipients use, retain, and delete data within scope post-transfer?

### 40.2. Comprehensive Exercise

Learning Platform A manages Schools X, Y, and Z. Organization C verifies certificates; Provider M sends alerts via API; Marketing wants grade lists for ad segmentation. Current findings:

- One workflow emails Excel files containing hidden sheets.
- One JSON flow runs `SELECT *` from `student_record`.
- One webhook receives `CertificateValidated` without checking signatures or nonces.
- One object storage export link lives 30 days and allows anyone with the link to download.
- One data lake stores Parquet files with learner tokens alongside a separate crosswalk table.
- One vendor replied "deletion request received" without confirming completion.
- One logging service records both `Authorization` headers and request bodies.

Complete:

1. Map **source → transform → channel → format → recipient → downstream → retention** for each flow.
2. Separate **assessed purposes from purposes needing separate review**, plus party roles per activity.
3. Build a **field allowlist table** for data C needs to verify certificates; justify excluded fields.
4. Design a replacement for emailed raw workbooks: download portal or API? State trade-offs.
5. Build a recipient registry with identity, domain, credentials, purpose, region, owner, and review dates.
6. Draft a YAML data contract covering schema version, format, limits, TLS/auth, ACKs, and retention.
7. Write a JSON Schema for certificate alerts with `additionalProperties: false`, type/length caps, and required fields.
8. Describe raw-body signature, timestamp, nonce, and idempotency checks for the webhook.
9. Design tests for CSV formula injection, hidden Excel sheets, PDF metadata/redaction, and ZIP bombs using synthetic files.
10. Write **at least 15 negative test cases** for wrong endpoints, certificates, purposes, tenants, recipients, fields, MIME types, and download permissions.
11. Describe manifests/hashes/signatures if batches need end-to-end integrity; clarify how checksums differ from legal evidence.
12. Define lifecycles for temp files, logs, DLQs, warehouses, and backups; handle erasure/restriction where applicable.
13. Design an investigation workflow for a cross-tenant file misdelivery without copying data into chats/tickets.
14. Propose CI checks and runtime alerts when schemas, URLs, keys, regions, or consumers change.
15. Specify what evidence proves **recipients, contents, channels, and lifecycles** are controlled—beyond "API returned 200."

**Evaluation criteria:** Results must clearly address **purpose/conditions, sender and recipients, minimal data, per-hop authentication and protection, verified formats, zero excess copies, subject rights, and post-checks**. Arguments like "zipped/used HTTPS so we're done" are unacceptable.

## 41. Takeaways and References

- **Transport and format controls are two complementary layers**, both needed alongside purpose and recipient assessments.
- **Channel security does not legitimize content.** HTTPS/mTLS, SFTP, digital signatures, and password-protected ZIPs do not prove sharing authority.
- **Minimize data before serialization:** send only exact fields, subjects, tenants, timestamps, and purposes.
- **Verify recipients and every hop:** endpoints, certificates/host keys, service identities, token scopes, and downloaders.
- **Formats are attack and leak surfaces too:** CSV formulas, Excel hidden sheets/macros, PDF metadata/redaction, XML XXE, ZIP path traversal/bombs, Parquet schemas/metadata.
- **Integrity has layers:** checksums match bytes; signatures/HMAC authenticate per keys; neither replaces legal evaluation.
- **Downloads and recipients create copies:** link TTLs differ from deleting objects/downloaded copies; require retention and rights coordination.
- **Subject rights follow relevant flows:** rectification, restriction, objection, withdrawal, and erasure must reconcile across sources, targets, and recipients where applicable.
- **Minimal audits, negative tests, drift monitoring:** new flows or changes in formats/endpoints/recipients demand risk-proportionate re-review.

**Official sources and technical references:**

1. [Personal Data Protection Law No. 91/2025/QH15](https://vanban.chinhphu.vn/?docid=214590&pageid=27160) — particularly provisions on consent, data provision, processing without consent, and data subject rights.
2. [Decree 356/2025/ND-CP](https://vanban.chinhphu.vn/?docid=216387&pageid=27160) — regulations guiding implementation of the Personal Data Protection Law.
3. [GDPR — Regulation (EU) 2016/679](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/) — Articles 5–6, 9, 13–14, 25, 28, 32–34, and Chapter V.
4. [RFC 8446 — The Transport Layer Security (TLS) Protocol Version 1.3](https://www.rfc-editor.org/rfc/rfc8446) — TLS 1.3 technical standard.
5. [NIST SP 800-52 Rev. 2 — Guidelines for the Selection, Configuration, and Use of TLS Implementations](https://csrc.nist.gov/pubs/sp/800/52/r2/final) — guidance on selecting and configuring TLS.
6. [OWASP API Security Top 10](https://owasp.org/API-Security/) — API authorization and exposure risks.
7. [OWASP File Upload Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html) — file validation, limits, and isolation.
8. [OWASP CSV Injection](https://owasp.org/www-community/attacks/CSV_Injection) — formula risks in spreadsheet software.
9. [OWASP XML External Entity Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/XML_External_Entity_Prevention_Cheat_Sheet.html) — securing XML parsers.
10. [NIST Privacy Framework](https://www.nist.gov/privacy-framework) — voluntary reference framework for privacy risk governance.

This is a **lesson on designing and operating controls**, not a legal determination for a specific data transfer. Decisions on lawful basis, purpose, recipients, data categories, encryption levels, exchange methods, and post-sharing obligations must be verified against real laws and systems.

**Final check before clicking "Send/Export":** "If a learner asks **which of my data went to whom, through which channel, in what format, for what purpose, who can open or download it, when it gets deleted, and where the evidence is**, can the system answer accurately without guessing?"
