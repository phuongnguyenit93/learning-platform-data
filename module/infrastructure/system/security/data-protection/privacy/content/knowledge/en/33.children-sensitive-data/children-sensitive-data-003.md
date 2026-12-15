# Financial Data and Official Identifiers: Protecting High-Risk Information, Especially Involving Children

## 1. Why Does This Data Category Require Special Protection?

An educational app may need to collect tuition fees, verify a guardian's identity, and manage student accounts. If designed carelessly, a single profile can contain **the child's full name**, **date of birth**, **identity document details of the child or parent**, **bank account**, **payment history**, and **family relationships**. This combination can enable identity fraud, impersonation, financial theft, discrimination, or excessive tracking.

**Financial data** includes information about payment instruments, accounts, transactions, and an individual's financial status. **Official identifiers** are numbers, documents, or identifying records issued or managed by competent authorities to identify an individual, such as national ID cards, passports, or birth certificates depending on national context. Both categories can link directly or indirectly to a person.

This lesson belongs to the **Children and Sensitive Data** chapter of the **SECURITY_DATA_PROTECTION_PRIVACY** module. The module's goal is to protect privacy across the entire personal data lifecycle: **purpose specification, collection reduction, transparency, safeguarding subject rights, Privacy by Design, sharing controls, retention, data deletion, and privacy impact assessment**. These principles are all the more vital when data involves children or can be abused for verification, impersonation, and financial transactions.

After this lesson, learners can:

1. Identify and classify financial data, official identifiers, and related derived data.
2. Assess distinct risks when information belongs to children, legal representatives, or multiple family members.
3. Design collection, verification, and payment flows following the **minimum data necessary** principle.
4. Apply field-level access control, encryption, tokenization, masking, API controls, and secret-free logging.
5. Design verifiable retention limits, sharing controls, access/correction/deletion rights, and incident response workflows.

> **Legal scope:** Classification as "sensitive personal data," conditions for processing children's data, applicable ages, processing bases, and retention obligations vary across legal frameworks, products, and service jurisdictions. This lesson adopts a **risk-based classification** approach; do not assume all financial information or all document numbers fall under the exact same statutory category in every country. During implementation, cross-check current regulations and organizational policies.

## 2. Identifying Financial Data and Official Identifiers

### 2.1. Financial Data

| Group | Illustrative Examples | Primary Risks | Initial Handling Approach |
|---|---|---|---|
| Payment accounts | Bank account number, account holder name, e-wallet identifier | Misdirected transfers, fraud, exposure of financial ties | Store only when needed for refunds/reconciliation; mask on display |
| Card data | Card number (PAN), expiration date, cardholder name, card verification code | Transaction fraud, card information abuse | Prefer payment providers/tokens; control under relevant standards |
| Transactions | Transaction ID, amount, timestamp, payee, refunds/deposits | Inferring habits, economic conditions, and relationships | Reduce fields; separate operational records from analytics reports |
| Other financial info | Income, loans, debts, risk scoring, bank statements | Discrimination, credit impact, identity fraud | Collect only with a defined purpose and valid basis |
| Derived data | "Overdue tuition" status, spending tier, payment-ability prediction | Sensitive labeling or adverse impact on individuals | Limit purpose, recipients, and applicable duration |

**Note on card data:** When subject to card data protection standards such as **PCI DSS**, detailed requirements must be determined by actual role and architecture. Specifically, **card verification codes (CVV/CVC) must not be stored after payment authorization is completed, even if encrypted**, under applicable PCI DSS rules. The typical solution for products that do not need to directly handle card numbers is a **hosted payment page** or tokenization method from a payment provider.

### 2.2. Official Identification Data

| Group | Illustrative Examples | Primary Risks | Questions to Ask |
|---|---|---|---|
| Personal identification numbers | Government-issued ID/citizen number, tax ID when tied to an individual | Impersonation, cross-system profile linking | Is storing the **full number** genuinely necessary? |
| Identity documents | ID card photo, passport, identity certificate | Exposes photo, signature, date of birth, address, and machine-readable codes | Can we verify once and delete the raw photo? |
| Birth / family records | Birth certificate extracts, parent/guardian info | Exposes family ties, age, birthplace, child info | Extract only attributes needing verification; limit storing raw documents |
| Status verification documents | Representative documents, guardianship decrees, or legal relationship records | Exposes multiple people's info; forged representative authority | Verify provenance and scope of authority; do not infer from matching names |
| Verification artifacts | OCR images, match results, verification logs, reference IDs | Can re-identify or reconstruct sensitive information | Do not store plaintext in logs; limit duration and access |

**Internal product numbers** like customer ID or student ID are not necessarily official identifiers, yet remain **personal data** when linkable to a person. Conversely, a single document image may contain multiple data types simultaneously; masking only the ID number does not necessarily remove all identifying information.

### 2.3. Plaintext Is Not the Only Risk

The following forms still require evaluation:

- Truncated ID numbers, e.g., only the last 4 digits, can become identifying when combined with name/DOB.
- Unkeyed hashes of account numbers or document numbers can be guessed over small value spaces or deterministic formats.
- Tokens, transaction IDs, verification IDs, and reference numbers can link back to a subject if a mapping table exists.
- Copies of document images in support emails, storage, OCR tools, or test systems still require governance.
- Inferred "risk scores" or financial classifications can cause significant consequences even without containing raw account numbers.

Therefore, classification must evaluate **linkability, inference, and harm**, not just schema data types.

## 3. Risks When Data Involves Children

Children may struggle to fully understand how data is collected, shared, retained, or used for profiling. Identifying data can persist for a very long time; consequences of a single exposure can extend into adulthood.

In products serving children, distinguish:

1. **Child's data:** full name, age, birth certificate, ID number, activity history tied to the child.
2. **Legal representative's data:** verification documents, account used to pay tuition, contact information, and representative authority.
3. **Relationship data between the two:** who is the parent/guardian of which child, permitted viewing and action rights.
4. **Third-party data:** schools, payment processors, banks, verification vendors, or service providers.

An app may need a **parent's** bank account number to refund tuition, yet has no reason to keep that account number in a profile visible to teachers. Similarly, a birth certificate used for age verification may not need permanent storage; a "verified age group" outcome and minimal evidence may suffice for certain workflows.

### 3.1. Additional Design Principles for Children

- Provide clear, age-appropriate information; offer explanatory channels for representatives when needed.
- Determine who has decision or representative authority under **applicable rules, age, and legal status**, without assuming everyone claiming to be a parent holds authority.
- Do not use document photos and payment data for behavioral advertising, marketing profiling, or unassessed new purposes.
- Restrict viewing, downloading, or sharing children's information, including among internal staff and family accounts.
- Review changes in representative rights over time: guardian changes, account separation requests, or the child reaching an age with statutory rights to make certain decisions.
- Prefer checking age or representative status **via verification outcomes** instead of retaining entire raw documents.

There is no single "age of consent" or "parental right" applying universally to every country and use case. Organizations must seek legal counsel and design market-specific rules before writing code.

## 4. Starting from Purpose, Processing Basis, and Collection Reduction

**Data minimization** asks a question before even selecting an encryption algorithm: **Without this data, can the feature still operate safely and validly?**

### 4.1. Collection Decision Table

| Business Need | Commonly Proposed Data | Data-Minimization Option | Conditions to Assess |
|---|---|---|---|
| Verify user meets age condition | ID photo / birth certificate | Verify "meets / does not meet age" attribute or age bracket | Reliability, result limits, evidence retention obligations |
| Verify guardian | Full copies of both people's documents | Status verification outcome, request ID, and minimal evidence | Verification method, preventing spoofing and disputes |
| Collect tuition | PAN, CVV, expiry, cardholder name | Pay via provider; store payment token and status | Contracts, PCI DSS if in scope, token security |
| Refunds | Parent's bank account number | Collect via secure channel when refund is needed; retain only as long as necessary | Account holder match, verifying destination changes |
| Issue invoices / receipts | Payer details, tax ID when required by law | Store exact mandatory fields; separate receipts from child profile | Retention obligations, who views receipts |
| Customer support | Document photos or statements sent via email | Dedicated identity verification workflow; do not ask for documents via regular email | Ability to verify and purge temporary documents |

A "required" field in a form is merely a product decision; it does not prove the field is **necessary and has a processing basis**. Each field must have an owner justifying it, considering data used to infer sensitive info as well.

### 4.2. Purposes Must Bind to Each Flow

For example, consider three separate purposes:

- **Verify representative status** to grant service access for a child.
- **Process payment/refund** per transaction request.
- **Analyze service performance** using aggregated data without needing document numbers or bank accounts.

Do not take data collected for payment and share it with analytics systems arguing "it is all customer data." Using it for a new purpose requires assessing validity, notice, and subject rights under applicable law.

## 5. Threat Model and Potential Consequences

| Threat | Example | Consequence | Primary Safeguards |
|---|---|---|---|
| Impersonation, account takeover | Attacker uses leaked document info to attempt account recovery | Profile theft, altering refund details | Risk-appropriate strong verification; do not use document numbers as sole "secret" |
| Refund fraud | Changing payout bank account without an extra verification step | Money transferred to wrong person | Authorization, destination-change verification, logs, and alerts |
| Document photo exposure | Public download link, misconfigured bucket permissions | Exposes ID numbers, photos, family ties | Private storage, short-lived access, clean up raw files |
| Overbroad internal access | Support staff view full bank account/document numbers | Risk of misuse, copying, disclosure | Field-level access control, masking, just-in-time access |
| Joining child and financial data | Exporting child, parent, and tuition details together | Family profiling, re-identification, stigma | Separate data domains, reduce fields, restrict consumers |
| ID-tampering API abuse | One parent account views/edits another child's record | Exposes child identity and data | BOLA/IDOR testing, verify representative relation per record |
| Logs and support tools | Debugging writes full OCR/PAN contents to traces or tickets | Uncontrolled copies, prolonged retention | Redaction at source, log-leakage testing |
| Compromised partner account | Payment gateway or verification vendor token abused | Out-of-scope export, forged actions | Token scoping, quotas, reconciliation, revocation mechanisms |
| Over-retention | Keeping birth certificate photos years after verification finished | Increases data exposure surface | Purpose-based retention, deletion, and auditing |

A system can have full-disk encryption yet still leak through an **authorized API**, support screens, export files, or logs. Analysis must ask "who can see plaintext and where" and "after sharing, where does the data go?"

## 6. Recommended Architecture: Domain Separation and Access Limits

~~~mermaid
flowchart TD
    A[User or guardian] --> B[App / API Gateway]
    B --> C[Authenticate and verify representative relation]
    C --> D{Purpose and field-level permissions}
    D -->|Verification| E[Identity verification service]
    D -->|Payment| F[Payment service]
    D -->|Child management| G[Child profile service]
    E --> H[(Restricted verification store)]
    F --> I[Payment provider / vault]
    F --> J[(Tokens and minimal receipts)]
    G --> K[(Minimal child profile)]
    E --> L[Data-minimized audit metadata]
    F --> L
    G --> L
    M[KMS / HSM] --> H
    M --> J
    M --> K
~~~

The diagram is illustrative; KMS does not automatically enforce all permissions. Each service must:

1. Authenticate actors or workloads at both user boundaries and service-to-service boundaries.
2. Verify **purpose, tenant, record, field, and current representative relationship**.
3. Access only required data sources; return **authorized DTOs** instead of full DB entities.
4. Restrict decryption or vault retrieval by permission; never publish plaintext to shared event brokers.
5. Record audit metadata sufficient for accountability without logging account numbers, ID numbers, or raw images.

### 6.1. Separating Read and Decrypt Permissions

A service authorized to view transaction status should not automatically have permission to read full bank account numbers. Similarly, a teacher allowed to see "tuition paid" status does not need the parent's bank account number. If an API serves both audiences, shape response fields by **caller context**.

## 7. Technical Safeguards: Encryption, Tokenization, Masking, and Access Control

### 7.1. Appropriate Protection Layers

| Layer | Role | Limitations |
|---|---|---|
| TLS and secure connections | Protects data in transit between clients, services, and partners | Does not stop apps from writing plaintext to logs after receipt |
| Storage and backup encryption | Reduces risk of disk/snapshot theft | Authorized queries can still read plaintext |
| **Field-level encryption** | Selectively encrypts account/ID numbers in DB | Decryption rights, keys, and decryption timing must be controlled |
| **Tokenization** | Replaces sensitive data with vault/partner-managed tokens | Tokens may still initiate transactions; scope must be restricted |
| Masking | Shows only minimal portions to users/staff | Does not protect plaintext if backend or logs still emit it |
| Object and field controls | Limits who can view/edit/export which data types | Must enforce server-side; never trust UI field hiding |
| Auditing and anomaly detection | Tracks out-of-context access/decryption/exports | Audit records themselves may contain personal data |

For data that must be recoverable, use authenticated encryption (**AEAD**, such as AES-GCM when properly implemented) and a key management system like KMS/HSM; never roll custom cryptography. Separate keys appropriately by environment/purpose/scope, restrict decryption rights, support key rotation, and audit usage. Never leave keys in source code, logs, or the same data table.

### 7.2. What Is a Payment Token?

When a user pays tuition through a payment provider, a good flow typically looks like:

1. User enters card data inside a UI controlled by the payment provider or designed to minimize card-data scope.
2. The provider validates/processes and returns a **payment token**, transaction status, and storable reference ID.
3. The application uses the token strictly within the appropriate merchant, workflow, recipient, and authorization scope.
4. Do not store CVV after authorization; avoid storing PAN or other sensitive card data unnecessarily.

**Tokens are not always anonymous data.** A token can link to an account, order, or user, and can be used to execute transactions. Depending on functionality, it must be treated as a secret or high-risk personal data, authorized and monitored accordingly.

### 7.3. Hashing Does Not Replace Encryption

National ID numbers, tax IDs, and account numbers often follow predictable structures and value domains. Unkeyed hashes like SHA-256 of normalized inputs can be probed via dictionaries or value enumeration. If exact-match lookup is needed, evaluate a **keyed HMAC blind index**; even then, the index still reveals whether two records share a value and requires key, purpose, and lifecycle protection. Never treat any hash as anonymous.

### 7.4. Contextual Least Privilege

| Role | Tuition Info | Refund Account Number | Child / Guardian Documents |
|---|---|---|---|
| Child, age-appropriately designed | Necessary, understandable info | Normally not displayed | Only scope the child may access per policy |
| Verified representative | History within managed authority | Only info needed to view/edit after proper verification | Access per relationship and current legal rights |
| Teacher | Business status if truly needed | No | No |
| Accounting department | Receipts and transactions for reconciliation | Masked; full read only when truly needed and authorized | Not by default |
| Support staff | Status, reference IDs | Masked portion only; special access workflow if needed | Cannot download raw photos for arbitrary inspection |
| Payment service | Minimal fields for transaction/refund | Per contract and operation scope | No |
| DB administrator | Infrastructure admin; not automatically permitted to decrypt | No keys by default | No keys by default |

Checking `role == "parent"` alone is insufficient: the actor must hold a **valid representative relationship with the specific child**, and that authority must remain active at request time.

## 8. Identity and Representative Verification Workflows

In systems requiring age or guardian verification, design must separate **evidence collection**, **verification**, **decision making**, and **minimal evidence retention**.

### 8.1. Reference Workflow

1. **Define purpose and assurance level:** does the system need to know "meets age requirement" or verify exact identity for a critical right or transaction?
2. **Select source and method:** prefer vetted verification flows, reputable providers, or appropriate attestations rather than asking for document photos over email/chat.
3. **Transparent notice:** explain what data is collected, recipients, retention duration, rights, and support channels.
4. **Verify validity and integrity:** verify documents in a secure environment; avoid relying solely on matching names to assert guardianship.
5. **Scoped conclusion:** e.g., "actor X has verified representative authority for child Y for paying service Z until time T," rather than inferring unlimited access to all child information.
6. **Minimize data after verification:** keep only verification status, reference IDs, and minimal evidence if serving valid purposes and retention obligations.
7. **Review and revocation mechanisms:** handle expired documents, disputes, changing representative rights, erroneous data, or represented youths reaching an age with new statutory rights.

Document images may contain information about **multiple people**. Do not download them, attach them to tickets, or display them to unrelated staff merely to cross-check one detail.

### 8.2. Anti-Fraud Without Over-Collection

Fraud prevention measures must also be evaluated for privacy. Instead of keeping raw copies of every document "just in case," combine strong authentication, rate limits, refund-destination change detection, risk-based device/auth checks, and an evidence store with an appropriate retention limit. If facial recognition/biometrics are introduced, that represents an additional risk scope requiring separate assessment, especially with children; do not collect biometrics by default for age verification.

## 9. API Design: Do Not Leak Sensitive Fields

### 9.1. Role-Scoped Response Contracts

Suppose an endpoint returns a student's payment info:

~~~http
GET /v1/students/stu_demo_028/tuition/summary HTTP/1.1
Authorization: Bearer <test-token>
Accept: application/json
~~~

A minimal response for an authorized user might be:

~~~json
{
  "studentRef": "stu_demo_028",
  "term": "2026-2027",
  "paymentStatus": "paid",
  "currency": "VND",
  "amountPaid": 1500000,
  "receiptRef": "receipt_demo_084",
  "paymentMethod": {
    "type": "card_token",
    "display": "Card ending in 1234"
  }
}
~~~

This is **synthetic dummy data**, containing no card numbers, CVVs, account numbers, national IDs, or document images. Even student IDs and `receiptRef` require object-level authorization; knowing an ID is not proof of access rights.

Required tests:

- Change `studentRef` to another child (IDOR/BOLA) and across two tenants.
- Have support/teacher accounts call the same endpoint: response must match allowed field scope.
- Append `include=identityDocument` or `fields=bankAccount,nationalId`: disallow expansion beyond authorization.
- Send update payloads containing `guardianVerified=true` or `refundDestination` that the actor is unauthorized to modify: block **mass assignment**.
- Revoke representative rights while a session remains open and retry calls.
- Verify 4xx/5xx errors, headers, URLs, traces, and caches do not disclose sensitive data.

### 9.2. Do Not Use Official ID Numbers as Access Keys

Avoid designing endpoints like `GET /children/by-national-id/{full-id}` that allow any signed-in actor to query if they know the ID number. Avoid placing document numbers in URLs because URLs appear in proxies, browser history, analytics, logs, and monitoring. Use internal IDs and verify authorization relationships server-side; if lookup by official identifier is genuinely required, restrict purpose, method, callers, and log appropriately.

### 9.3. When Data Flows Through Events or Third Parties

A `TuitionPaid` event usually only needs **transaction ID, internal record ID, status, and amount** for authorized consumers; there is no need to publish PAN, account numbers, or document images to shared topics. For payment/verification partners, send only agreed fields, authenticate recipients, sign or protect requests when needed, scope token permissions, and prevent retries or misrouting across environments.

## 10. Do Not Let Logs, Analytics, and Copies Become Sensitive Data Stores

Often overlooked flows in design:

- **API logs:** request bodies, response bodies, query strings, auth headers, verification errors containing OCR images.
- **APM and distributed tracing:** span attributes, baggage, attachments containing PAN, account numbers, or child names.
- **Support tickets:** document images uploaded by staff along with conversation history.
- **Queues / dead-letter queues:** failed payment events retained longer than source data.
- **Data warehouse:** identifiable data copies used to build unnecessary dashboards.
- **Backups, staging, and test environments:** snapshots of production data moved into weaker protection zones.
- **File exports or object storage:** long-lived signed URLs, public share links, or uncleaned files.

### 10.1. Minimal Audit Rules

An appropriate audit event can record **who**, **purpose**, **accessed record**, **field category**, **allow/deny outcome**, **timestamp**, and **transaction reference ID**. Never log plaintext document numbers, PAN, accounts, or image contents. Any identifiers in audit logs can still link back to individuals, so viewer access, retention, and integrity protection are still required.

Example metadata:

~~~json
{
  "eventType": "FINANCIAL_FIELD_ACCESS",
  "actorRef": "staff_demo_17",
  "subjectRef": "parent_demo_45",
  "purpose": "verified_refund",
  "fieldCategory": "refund_account",
  "decision": "allowed",
  "approvalRef": "approval_demo_09",
  "requestRef": "req_demo_102",
  "occurredAt": "2026-11-30T08:00:00Z"
}
~~~

This is illustrative information. Audit rules do not replace pre-access authorization. Staff access to view logs must also follow clear policies so logs do not become a backdoor to read sensitive data.

### 10.2. Analytics Tools Should Not Receive Raw Data

Instead of sending `bankAccount`, `nationalId`, and `childBirthDate` to BI to build revenue reports, use data **aggregated by period and product**. If age-based analysis is needed, consider suitable age brackets, group-size thresholds, and re-identification controls; overly small groups can disclose information even without names.

## 11. Sharing Data with Partners and Recipient Controls

Financial data often requires limited sharing with payment processors, banks, invoicing providers, or verification vendors. Design questions:

1. Does the recipient truly need plaintext data or only tokens/verification results?
2. Are contracts/terms in place covering **purpose, data scope, retention limits, security, incident handling, subprocessors, and deletion/return**?
3. Are transmission channels encrypted with appropriate recipient authentication?
4. Is the recipient prohibited from combining data for other purposes or onward sharing out of scope?
5. Does transferring data to another legal jurisdiction require extra assessment or procedures?
6. When users object/withdraw consent or validly request deletion, who notifies recipients and tracks status?

**Do not claim data has been deleted from partners** simply because the source service stopped sending it. Track statuses such as **request sent**, **recipient acknowledged**, **processed**, and **approved exceptions** if any.

## 12. Data Lifecycle: Retention, Correction, and Deletion

A financial record may need to be kept for reconciliation or statutory obligations, whereas a document photo collected for one-time verification does not need to be retained that long. **Each data type must have its own retention policy**, grounded in actual purpose and regulations.

| Data | Retention Questions | Action When Valid Need Ends |
|---|---|---|
| Verification document photos | Is keeping the image needed or only the verification result? | Delete raw images and temp copies when eligible; keep minimal evidence if grounded |
| Official ID numbers | Is there still a business need for the full number? | Delete/minimize data, revoke decryption keys, clean up indexes |
| Payment tokens | Is the token still authorized for future payments? | Revoke/delete token per provider workflow |
| Transaction records | Are there accounting/tax obligations or dispute handling? | Retain strictly for statutory duration; restrict off-purpose use |
| Refund accounts | Are there pending refunds? | Minimize retention; purge from export files and intermediate systems |
| Test data copies | Is real data genuinely necessary? | Prefer not creating them; if present, purge on a controlled schedule |
| Access audit logs | How long needed for accountability and incidents? | Keep minimal metadata, protect, and purge per policy |

### 12.1. Data Subject Rights

Workflows must support, within applicable legal bounds:

- **Right to be informed:** why data is collected, who may receive it, retention period, and contact channels.
- **Access / copy provision:** verify requester, segregate rights among child, guardian, and related parties.
- **Correction:** update account/document info and linked systems; avoid altering historical accounting records in ways that falsify valid records.
- **Objection, withdrawal of consent, or restriction:** apply per purpose and basis; do not assume all transactions can be retroactively erased.
- **Deletion requests:** assess eligibility, communicate grounded exceptions, clean up data at source and recipients per responsibilities.

Guardians are not always entitled to view all of a child's data, or vice versa. Access rights can change by age, circumstances, and legal frameworks.

### 12.2. Verifiable Deletion

Checking the primary DB alone is insufficient. Inspect **replicas, backups, object storage, queues, caches, BI systems, logs, exports, and partners**. When backups follow different expiration cycles, control restores so deleted data does not reappear outside valid cases. Key destruction (**cryptographic erasure**) is effective only for the corresponding data and key scope when no plaintext or decryptable key copies remain elsewhere.

## 13. Incident Response for Financial and Document Data

Upon discovering an accidental export containing account numbers or children's documents:

1. **Immediate permission-based containment:** block download paths, revoke tokens, pause integrations, or halt further exports.
2. **Identify data nature:** account numbers, PAN, CVV, identity documents, children's data, and family ties; assess plaintext vs. ciphertext and associated keys.
3. **Determine scope:** number of subjects, records, recipients, timeframe, volume, and likelihood data was actually accessed.
4. **Preserve evidence:** retain necessary logs and references in a controlled area; avoid copying sensitive content into tickets/chat.
5. **Engage appropriate owners:** security team, privacy lead, product management, legal, payment/verification partners, and authorities/subjects when notification is required under applicable rules.
6. **Prevent recurrence:** fix object storage/API permissions, rotate keys or tokens if needed, add export limits, reduce data, and run regression tests.
7. **Follow up:** manage subject requests, partner responses, deletion/mitigation status, and retain incident records on schedule.

Priority must consider **data sensitivity, identifiability, children, fraud potential, and access context**, not just file size. Do not impose one universal notification deadline across all countries; exact deadlines and obligations must be determined under the actual governing framework.

## 14. Design Scenario: Family Tuition App

### 14.1. Requirements

An app allows guardians to pay tuition, receive invoices, and get refunds if a student transfers schools. The school wants to know if fees are paid; parents want receipts; accounting needs reconciliation and refunds. An age-verification feature uses birth information but does not need full document copies for daily operations.

### 14.2. Proposed Design

**Collection and verification**

- Register child profiles with fields needed for educational purposes; verify guardian relationship via a controlled workflow.
- If document photos must be collected, use encrypted transit, tightly restricted temporary storage, and a deletion schedule after verification per policy.
- Store **verification outcome** and minimal references; separate child profile from payer financial data.

**Payment**

- Use a payment provider to obtain payment tokens; never store CVV or hold card data beyond required scope.
- Store amount, status, transaction ID, receipt, and displayable payment method type.
- Teachers see only the **paid** flag when required by functionality, never bank accounts or parent documents.

**Refunds**

- Collect payout account at refund processing time; verify requester and destination changes based on risk.
- Accounting staff receive scoped permissions for specific refunds; log identity/purpose audits without full account numbers.
- Purge payout accounts or minimize data once legal basis and retention expire.

**Privacy**

- Explain to parents and children, within appropriate scope, what data is collected and why.
- Provide paths to submit access, correction, objection, or deletion requests per regulations.
- Periodically review guardian permissions, staff permissions, partners, and backups.

### 14.3. Test Matrix

| Test Case | Action | Expected Result |
|---|---|---|
| Authorized guardian | View tuition history for represented child | Returns accurate receipts and status within permitted scope |
| Other user guessing student ID | Call API with unauthorized `studentRef` | Denied; does not disclose data or existence outside policy |
| Teacher checking tuition | Call summary for assigned student | Returns only needed status, no account/ID info |
| Support staff downloading document | Call unauthorized verification image URL | Download blocked; audited appropriately |
| Changing refund account | Enter new account before refund | Strong verification/risk-based approval enforced; cannot auto-update via unpermitted fields |
| Payment failure | Trigger gateway error in test env | No tokens, PAN, CVV, or document photos leaked in errors/logs/traces |
| Verification completed | Wait past temporary retention window in test | Temporary document images deleted if no remaining basis |
| Sharing reports | Export class revenue report | Contains no account numbers, document numbers, or off-purpose child data |
| Guardian change | Revoke verified representative relation | New access blocked; related permissions and sessions handled per policy |

This case illustrates why **encryption is not the sole safeguard**. If the teacher API directly returns account numbers or exports include document images, storage encryption no longer protects data once the application legitimately decrypts it.

## 15. Design Review and Privacy Impact Assessment

Processing activities involving children and high-risk data must be reviewed through a privacy impact assessment process (PIA/DPIA or equivalent mechanism when applicable). A useful assessment documents:

- **Purpose and basis:** why collect this exact data, from whom, under which framework?
- **Necessity:** is there a way to achieve the goal without storing full numbers/raw photos?
- **Child safeguards:** representative verification, clear transparency, access limits, permission reviews upon changing circumstances.
- **Data flows:** sources, each service, DBs, verification stores, payment processors, partners, and copy locations.
- **Risks:** impersonation, fraud, family-tie exposure, financial profiling, log or export leaks, erroneous guardian rights.
- **Mitigations:** tokenization, encryption, ABAC/ReBAC, masking, auditing, limits, raw-file cleanup, testing.
- **Retention:** which data is kept for how long, deletion or exception management, and verification evidence.
- **Accountability:** product owner, security, privacy, legal, partners, and subject-request handlers.

An assessment is not a document approved once and forgotten. Adding a payment partner, switching OCR vendors, enabling profile downloads, or altering child data flows requires updating risk and testing requirements.

## 16. Implementation Checklist

- [ ] Classified each financial, official ID, and derived field by **risk and applicable law**.
- [ ] Each field has a clear purpose, processing basis, owner, and retention limit.
- [ ] Evaluated **not collecting** or storing only verification outcomes, tokens, or minimal attributes.
- [ ] Child data, guardian data, and payment data are separated; representative authority is verified and kept current.
- [ ] No CVV/CVC stored post-authorization if subject to PCI DSS; card-data scope minimized via appropriate providers.
- [ ] Document numbers, accounts, and payment data protected in transit/at rest; keys and decryption rights separated and controlled.
- [ ] APIs verify authorization by **actor, tenant, record, field, purpose, and representative relation**.
- [ ] Support/teacher UIs show only needed data; raw numbers and photos are not returned via DTOs or unauthorized exports.
- [ ] Sensitive data excluded from logs, traces, queues, support tickets, analytics, and unnecessary test environments.
- [ ] Recipients bound by purpose, field scope, access, retention, security, and request/deletion handling.
- [ ] Separate retention and deletion policies exist for verification photos, account data, payment tokens, receipts, audits, and backups.
- [ ] Subject-rights workflows suit children and representatives, including when authority changes.
- [ ] Tested BOLA/IDOR, mass assignment, caches, exports, cross-tenant access, refund destination changes, and log leaks.
- [ ] Incident response leads and privacy impact assessments in place when needed; residual risks have accountable owners.

## 17. Self-Check Questions

**Question 1.** An app only needs to verify that a child is within an eligible age bracket. Should it demand and retain birth certificate photos indefinitely?

**Hint:** First evaluate lower-data verification methods; if documents must be collected, check retaining only the verification outcome and minimal evidence for an appropriate period.

**Question 2.** Accounting needs to issue refunds. Should all support staff be granted access to view full bank account numbers?

**Hint:** No. Separate permissions by job function; only staff authorized to process specific refunds may access needed parts after verification and with auditing.

**Question 3.** Is a card token issued by a payment provider inherently anonymous and safe to expose publicly?

**Hint:** No. A token can link to an account/user and carry transaction capability; permissions, usage scope, and sharing must be controlled.

**Question 4.** The system encrypts the DB, yet error logs still contain OCR images and national ID numbers. Is the data protected?

**Hint:** No. Copies in logs can nullify the benefit of storage encryption. Filter data at the source, restrict access, and test error paths.

**Question 5.** An account claims "I am the parent" and knows the child's ID number. Is that sufficient to grant access to the child's record?

**Hint:** No. Representative authority must be verified via appropriate procedures and confirmed active; knowing an identifier is not proof of access rights.

**Question 6.** When a guardian requests deletion of verification document photos, can payment records also be deleted without checking retention obligations?

**Hint:** Not automatically. Each data category has distinct purposes and retention obligations. Handle requests per regulations and explain what was deleted versus validly retained.

## 18. Key Takeaways

**Financial data and official identifiers are data categories capable of causing significant harm if exposed or misused.** When children are involved, protect the child's identity, the representative's information, and family linkages alike. Resilient design begins with **not collecting unnecessary data**, keeping only verification outcomes/tokens where sufficient, separating permissions and data domains, protecting transit/storage, minimizing plaintext in APIs/logs, restricting sharing, fulfilling subject rights, and deleting on schedule. These practices turn **Privacy by Design** into verifiable technical and operational controls rather than merely a promise in a privacy policy.
