# Data processor inventory

## Learning objectives

After this lesson, learners can:

- Explain the **Data processor inventory**: a traceable system of record to know **who processes data for whom, under which activity/purpose, which data types, where, for how long, with what permissions, and with which subprocessors**.
- Distinguish the roles **controller**, **processor**, **subprocessor**, **independent controller**, **joint controllers**, **internal service team**, **vendor**, and **recipient** based on **actual processing purposes and decision-making**, rather than inferring from contract labels or brand names.
- Design the inventory by **processor × service × processing activity/purpose × data flow × recipient scope**, separating the vendor master from processing relationships and individual data copies.
- Associate external data with **classification, data category, subject category, lawful/approved purpose, minimization, tenant/region, retention, deletion, backup, access, security review, and contracts**.
- Accurately inventory **SaaS, cloud, managed DB, CDN, object storage, CRM, ticketing, email/SMS, payment, analytics, observability, OCR, AI model providers, RAG, subprocessors, and support access**.
- Build an **onboarding–review–change–offboarding lifecycle** with a source of truth, owner, expiry, approval, and evidence; reconcile **approved vendors** against **actual API keys, network egress, IAM grants, logs, invoices, event subscriptions, and processing copies**.
- Design mechanisms to handle **subprocessor addition, cross-border transfers, data residency, support access from other regions, contract scope change, breach notice, deletion request, and processor ACK** according to applicable requirements.
- Write examples of **YAML inventory policy, JSON Schema, SQL relational model, Python validation/reconciliation, and pseudo-event contracts**, distinguishing descriptive schemas from runtime enforcement mechanisms.
- Practice **field-to-purpose matrix, data-flow graph, risk review, negative tests, synthetic canary, deletion manifest, and restore reconciliation**.
- Report clearly using **APPROVED/CONDITIONAL/REVIEW_REQUIRED/BLOCKED/OFFBOARDING/DELETION_PENDING/VERIFIED/PENDING/UNKNOWN**, avoiding claims such as "vendor compliant" or "all copies deleted" without supporting evidence.

This lesson belongs to the **Third-party** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module. The module teaches how to design classification and minimization policies from inventory, sensitivity labeling, purpose definition, and sharing scope through masking, collection restriction, retention, data deletion, and protecting logs, copies, and test data throughout the lifecycle. The **Data processor inventory** is the bridge between **the data an organization owns** and **the external parties that actually have the capability to receive, read, store, derive, or delete that data**. A good inventory is not merely a table of vendor names: it is a **map of responsibilities, processing permissions, data flows, and verification status for each relationship**.

> **Principle:** Without an inventory record that has an owner, purpose, category, recipient/subprocessor, and an appropriate approval decision, creating a connection that shares production data must not be automatically permitted. When the status is unclear, restrict/evaluate according to the risk level rather than defaulting to "the vendor has signed a contract, so any data can be sent."

## 1. What is a data processor inventory?

A **data processor inventory** stores structured governance data about external organizations/systems that process data on behalf of or under the instructions of an authorized party, along with **processing activities, data classes, processing boundaries, contractual obligations, safeguards, downstream recipients, retention, and evidence**.

The inventory must answer at least:

1. **Who?** Legal entity/company, product/service, account/tenant, owner.
2. **What role** for each activity: processor, subprocessor, independent controller, etc.?
3. **Doing what?** Document verification, sending email, monitoring, backup, analytics...
4. **Why** is it processed? Purpose, instruction, and applicable basis/conditions.
5. **Which data?** Categories, fields, sensitivity labels, subject types, quantities.
6. **Where does the data come from?** API, DB, event, object, log, support, batch export.
7. **Where does the data go?** Account, project, region, storage, logs, support/subprocessor.
8. **Who accesses it?** Workload identity, support roles, recipient permissions.
9. **Kept for how long?** Active retention, temporary caches, logs, backups, recovery copies.
10. **Protected by what?** Contract, technical controls, review, audit, and verification.
11. **When must it stop?** Contract end, purpose end, subject request, incident, change.
12. **How was it verified?** Evidence, scope/time, pending, unknown, or exception.

### Two records that should not be mixed

- **Vendor master:** legal entity name, contact, contract, procurement relationship.
- **Processing relationship:** vendor/service processes **activity X** with **fields Y**, **tenant/data class Z**, **region/recipient R**, and **retention T** under policy version P.

The same cloud provider may simultaneously provide object storage, email delivery, and analytics. **A single row "Cloud Vendor A – Approved" does not replace three independent purpose/data-flow assessments.**

## 2. Why is a plain vendor list not enough?

A spreadsheet like the following does not help with decision-making:

| Vendor | Contract | Status |
| --- | --- | --- |
| Cloud-A | Yes | Approved |
| SaaS-B | Yes | Approved |
| AI-C | Trial | Pending |

It does not tell you:

- Where does Cloud-A keep **identity files**, **request logs**, and **backups**?
- Does SaaS-B only need `accountRef`, or is it also receiving `email`/`OCR text`?
- Does AI-C process prompts, retrieved documents, outputs, traces, and eval files?
- Which **subprocessors** do both services use, and what are the support permissions?
- Is there a new route from staging or debug logs to the vendor that the inventory has not updated?
- Which contract version does "yes" refer to, and for which account/product/region does it apply?
- Can the recipient retain data after termination due to backups/holds?
- Is the `Approved` row still valid when the vendor opens a new processing location?

Only an inventory queryable by **data category, purpose, tenant, region, processor, subprocessor, source, and retention** supports minimization, access review, incident response, and deletion.

## 3. Distinguishing controller, processor, and subprocessor

These concepts are commonly used across many data protection regimes; **the final legal determination depends on applicable law/contracts/jurisdiction and actual operations**.

| Role | Functional description | Illustrative example |
| --- | --- | --- |
| **Controller** | Determines the purposes and essential means of processing | The platform decides customer verification is needed to provide the service |
| **Processor** | Processes data on behalf of the controller under valid instructions | An OCR provider processes images to extract designated fields |
| **Subprocessor** | A party engaged by a processor to carry out part of the processing | An infrastructure provider temporarily stores images for the OCR service |
| **Independent controller** | Independently determines its own purposes/processing within its corresponding scope | A partner receives data to fulfill an independent obligation |
| **Joint controllers** | Jointly determine purposes/means within a defined scope | Two organizations jointly determine an activity under an agreement |
| **Internal team/service** | A unit within the same organization, not automatically a third legal entity | An internal cluster operations team |
| **Recipient** | A party/person/system to which data is disclosed; legal role requires further assessment | An API partner or message delivery service |

### One vendor can have multiple roles

A payment provider may process certain fields under service instructions while also conducting independent activities to fulfill its own obligations. Do not label an **entire vendor as "processor" across all purposes** simply because a Data Processing Agreement (DPA) exists. Create records **per activity** and have someone with legal responsibility confirm the role when complex.

### Important terminology

- **Processor** does not equate to **storage-only**: support services, malware scanners, log collectors, CDNs, or AI inference can also process data.
- **Not holding raw copies** does not mean not processing: viewing/transforming/routing/deriving/logging can constitute processing.
- **Contract label** does not replace actual data-flow reality.
- **Subprocessor** is a specific processing-chain relationship, not just any second-tier supplier.

## 4. Unit of governance: processor × service × activity × flow

A reference structure:

```text
Organization / legal entity
  └── Contract / DPA version
        └── Service + tenant/account
              ├── Processing relationship (purpose A)
              │     ├── Source(s) + data categories
              │     ├── Field allowlist + transform
              │     ├── Recipient/storage/region
              │     ├── Security and access policy
              │     ├── Subprocessor relation(s)
              │     └── Retention/deletion/evidence
              └── Processing relationship (purpose B)
                    └── Scope, rights, records separately
```

### Example

| Relationship ref | Service | Activity | Required fields | Result |
| --- | --- | --- | --- | --- |
| PROC-EMAIL-01 | SaaS mail | Send OTP | Scoped recipient + template token | Message delivered/status |
| PROC-OBS-02 | Observability | API error metrics | Route template, error code, duration | Aggregate metrics |
| PROC-OCR-03 | OCR | Extract document type | Approved temporary document image | Minimal extracted category |
| PROC-BACKUP-04 | Cloud backup | Incident recovery | Encrypted backup copy per scope | Recovery points |

Email delivery should not receive raw OCR; observability does not need the full Authorization header; OCR does not need the entire customer profile. **Minimization begins from an inventory that accurately describes field-to-purpose, not from a "DPA signed" checkmark.**

## 5. Taxonomy and data dictionary for the inventory

Defined codes/enums must be used instead of free-text descriptions that cannot be reconciled.

| Dimension | Illustrative code examples | Purpose |
| --- | --- | --- |
| Processor role | PROCESSOR, SUBPROCESSOR, INDEPENDENT_CONTROLLER, REVIEW_REQUIRED | Routing review workflows |
| Data class | PUBLIC, INTERNAL, CONFIDENTIAL, RESTRICTED | Risk/permission baseline |
| Data categories | CONTACT, IDENTITY_DOCUMENT, OCR_TEXT, AUDIT_METADATA, FINANCIAL | Field-to-purpose map |
| Subject categories | CUSTOMER, EMPLOYEE, APPLICANT, USER | Potentially affected persons |
| Processing activity | CASE_VERIFICATION, NOTIFICATION, ERROR_METRICS | Purpose scope |
| Operations | RECEIVE, STORE, TRANSFORM, INFER, ACCESS, DISCLOSE, DELETE | Processing types |
| Locations | Region/country codes per registry | Residency/transfer review |
| Access | API, PULL, PUSH, SUPPORT_SESSION, BATCH, WEBHOOK | Trust boundary |
| Basis/instruction | Approved policy/contract ref | Processing authority |
| Retention | Policy ref + start trigger + max/exception | Lifecycle |
| Evidence | DPA_REF, REVIEW_REF, CONFIG_REF, ACK_REF | Decision traceability |
| State | DISCOVERED, REVIEW_REQUIRED, APPROVED, SUSPENDED, OFFBOARDING | Governance |
| Verification | VERIFIED_WITH_SCOPE, PENDING, UNKNOWN | Avoid overclaiming scope |

Labels and codes are merely an **internal organizational mechanism**; they do not by themselves establish legal basis. A `RESTRICTED` code does not automatically grant a vendor permission to read raw data, nor does it automatically choose retention.

## 6. Minimum metadata of a processor record

A record typically needs:

- `processor_ref`: internal opaque ID.
- `legal_entity_ref` and `service_ref`: legal entity/service identifiers.
- `relationship_ref`: unique processing relationship per activity.
- `controller_ref` or `engaging_party_ref`: party instructing processing.
- `service_owner_ref`, `data_owner_ref`, `security_owner_ref`.
- `role_per_activity` and `role_assessment_ref`.
- `processing_activity_ref`, `purpose_ref`, `instruction_ref`.
- `subject_category_refs`, `data_category_refs`, `classification_refs`.
- `allowed_field_set_ref` or field-to-purpose allowlist.
- `source_asset_refs`, `destination_asset_refs`, `tenant_scope_ref`.
- `account_ref`, `environment_ref`, `endpoint_ref`, and production/test scope.
- `processing_location_refs`, `storage_location_refs`, `remote_support_access_locations`.
- `subprocessor_relation_refs` and transfer mechanism review.
- `contract_ref`, `dpa_ref`, `effective_at`, `renewal/termination_at`.
- `retention_policy_ref`, `backup_retention_ref`, `deletion_method_ref`.
- `access_policy_ref`, `encryption_key_scope_ref`, `audit_log_policy_ref`.
- `risk_assessment_ref`, `security_review_ref`, `approval_ref`, `approved_scope_hash/ref`.
- `status`, `last_verified_at`, `next_review_at`, `change_event_ref`.
- `evidence_refs`, `unknown_or_pending_target_refs`, and `offboarding_ref`.

**Do not store raw contact details of real individuals in each inventory record if a business contact reference can be used.** The inventory itself is a sensitive operational asset: it reveals providers, locations, permissions, data flows, and sometimes subject refs.

## 7. The inventory is a data-flow map, not just paperwork

```mermaid
flowchart TD
  APP["Application / data owner"] --> GATE["Approved field projection + egress policy"]
  GATE --> A["Provider A: OCR service"]
  GATE --> B["Provider B: notification"]
  GATE --> C["Provider C: observability"]
  A --> S1["Subprocessor A1: temporary storage"]
  A --> S2["Subprocessor A2: support/processing"]
  C --> S3["Subprocessor C1: log storage"]
  A --> AO["OCR result / derived data"]
  B --> BO["Delivery status"]
  C --> CO["Aggregated telemetry"]
  AO --> APP
  BO --> APP
  CO --> APP
  INV["Processor inventory + contracts + lineage"] -.-> GATE
  INV -.-> A
  INV -.-> B
  INV -.-> C
  INV -.-> S1
  INV -.-> S2
  INV -.-> S3
  LIFE["Retention/deletion/change ledger"] -.-> INV
```

Each data transfer path is a **trust boundary** with a source, purpose, recipient, field set, and retention. "Provider already integrated" does not prove the provider only receives the right fields. You must inspect **actual payloads**, including body, headers, metadata, logs, retries, backups, and support access.

### An unidentified link

If A announces a new subprocessor A3 without a record of its data/region, do not automatically assign `APPROVED` inherited from A. Use **REVIEW_REQUIRED/UNKNOWN**, verify activities and permissions, and apply appropriate restrictions to open flows.

## 8. How to inventory processors the organization does not yet know about

An inventory cannot be completed by asking procurement alone.

### Discovery sources

1. Procurement/vendor master, invoices, subscriptions.
2. DPA, MSA, SOW, order forms, service schedules, privacy notices.
3. Cloud IAM roles, service accounts, API keys, and trust relationships.
4. Egress proxies, DNS/HTTP destinations, firewall allowlists.
5. Application config, SDK dependencies, webhook endpoints.
6. Cloud accounts/projects, SaaS tenant directories, and OAuth grants.
7. Object buckets, storage replication, backup destinations.
8. Kafka topics, CDC connectors, event consumers, DLQs.
9. ETL/BI pipelines, warehouse integrations, file transfer jobs.
10. Error trackers, APM, crash reporters, logs, and support tools.
11. AI/OCR/RAG/annotation/evaluation provider configurations.
12. CI/CD/test environments and developer tool integrations.
13. Security/vendor assessments and incident records.
14. Architecture owners, engineering teams, and data stewards.
15. Reviewed vendor official subprocessor lists/notifications.

### Three types of "findings"

- **Approved-and-observed:** has review/contract and an observed actual flow within scope.
- **Approved-but-inactive:** has paperwork but no active flow yet; requires lifecycle management.
- **Observed-but-unregistered:** has real egress/secret/data copy but is missing from the inventory; **do not default to continuing transmission just because the service works**.

Telemetry sources can also contain sensitive information. During investigation, prioritize **destination/domain IDs, resource refs, role grants, request counts, and contract versions**; avoid copying PII payloads into the inventory.

## 9. Defining purpose and instruction for each processor

**Core question:** **To complete which task** is the recipient allowed to process data, and **what must it not do beyond that task?**

A processing purpose needs:

- Business action/use case.
- Approved processing activity.
- Data owner and person authorized to issue instructions.
- Source and allowed recipients.
- Field/data category allowlist.
- Allowed operations: store/transform/infer/access/delete...
- Prohibited secondary uses such as marketing, model training, or unrelated analytics when unauthorized.
- Region/tenant/subject boundaries.
- Retention start/expiry and backup exceptions.
- Deletion, return, revoke, and audit duties.
- Triggers requiring re-review of purpose/contract.

### Example

**Problem:** To send a "ticket resolved" notification, the mail processor typically does not need the entire object:

```json
{
  "customerProfile": {
    "fullName": "Synthetic User",
    "identityNumber": "SYNTHETIC-ID-104",
    "contactEmail": "synthetic@example.test",
    "rawSupportNote": "SYNTHETIC_PRIVATE_NOTE"
  },
  "ticket": {"caseRef": "CASE-DEMO-104", "status": "CLOSED"}
}
```

A more minimal request could be:

```json
{
  "recipientRef": "CONTACT-APPROVED-104",
  "templateCode": "CASE_CLOSED",
  "caseRef": "CASE-DEMO-104",
  "requestRef": "REQ-DEMO-104"
}
```

This assumes the vendor or an authorized gateway resolves the recipient for the purpose; if the vendor genuinely needs the email to send, **provide only the verified contact address to the exact vendor at the time needed**, without broadcasting the full profile to other brokers/processors. A reference can still be linkable to an individual and requires authorization/retention.

## 10. Field-to-purpose matrix with vendors

| Data field/asset | Purpose | Processor | Need? | Transfer form | Retention |
| --- | --- | --- | --- | --- | --- |
| `caseRef` | Status notification | Email vendor | Yes, when template requires | Opaque reference | Per event policy |
| `recipientEmail` | Deliver email | Mail send gateway | Yes when not resolvable internally | Approved address, no profile attached | Delivery policy |
| `phone` | Case status email | Email vendor | No | Omit | Do not transfer |
| `identityNumber` | Send status | Email vendor | No | Omit | Do not transfer |
| `documentImage` | OCR verification | OCR vendor | Yes in scoped workflow | Encrypted/temporary asset | Short approved retention |
| `fullCustomerProfile` | OCR | OCR vendor | No | Omit | Do not transfer |
| `OCR output text` | Normal application metrics | APM vendor | No | Redacted codes only | Telemetry policy |
| `routeTemplate` | Error metrics | APM vendor | Yes | Template, bounded dimensions | Metrics retention |
| `Authorization token` | Error metrics | APM vendor | No | Never log/share | Do not transfer |
| `riskScore` | Generic email delivery | Email vendor | No | Omit | Do not transfer |
| `deliveryStatus` | Notification tracking | App | Yes | Enum + refs | Approved purpose |
| `rawTicketText` | Ticket classification AI | AI vendor | Possibly a minimal excerpt if approved | Minimized/redacted content | Provider-specific review |

### "Having contractual permission" does not make a field necessary

A processor may technically allow sending `metadata:any` or raw JSON, but the organization must restrict to **the fields actually needed for the purpose**. Generic APIs often have danger fields like `custom_data`, `context`, or `debugInfo`: these easily become uninventoried PII pipelines.

## 11. Classifying data before sharing

To make the right decision for each relationship, identify:

- **Direct identifiers:** email, phone, name, ID, account/payment identifiers.
- **Quasi-identifiers:** precise timestamps, location, occupation, rare combinations.
- **Special/sensitive data categories:** depending on law and business context.
- **Secrets/credentials:** API keys, OAuth tokens, session cookies, webhook signatures.
- **Unstructured:** chat, tickets, PDF, images, OCR, audio, video.
- **Derived:** behavioral scores, inferred preferences, embeddings, features, predictions.
- **Operational metadata:** IP address, user agent, source path, tenant ID, object keys, trace IDs.
- **Security/audit:** user actions, incident logs, support access records.
- **Backups/old versions:** raw even if current data is masked.
- **Test/synthetic data:** are you sure no real production data is mixed in?

### Do not downgrade labels based on form alone

- Hashed email ≠ automatically anonymous data.
- Tokenization ≠ data no longer linkable.
- "Only embeddings" ≠ contains no personal information.
- Encrypted backup ≠ excluded from inventory.
- Log metadata ≠ always non-sensitive.
- A processor that cannot see plaintext via client-side encryption may still process metadata, keys, access events, or provide storage.

**Classification applies to the data flow and every output**, not only the source table.

## 12. Subprocessor inventory: visibility into the processing chain

A processor may engage other parties for hosting, support, monitoring, AI inference, or logistics.

### Chain model

```text
Controller (business)
  └── Processor P (OCR application)
      ├── Subprocessor S1 (cloud object storage)
      ├── Subprocessor S2 (human review for quality)
      └── Subprocessor S3 (logging/monitoring)
             └── Lower-tier service as applicable
```

Relationship edges must store:

- `parent_processor_relationship_ref`.
- `subprocessor_legal_entity_ref` and `service_ref`.
- `subprocessor_role_assessment_ref`.
- `purpose_ref` and the set of fields/data categories actually received.
- `processing_location_ref`, `storage_location_ref`, `support_access_location_ref`.
- `effective_at`, `notified_at`, `reviewed_at`.
- `contractual_authorization_ref`, `objection/approval workflow_ref` per applicable mechanism.
- `security_assessment_ref`, `retention/deletion_obligation_ref`.
- `status`: proposed, approved, blocked, removed, unknown.
- `evidence_ref` and `last_verified_at`.

### Do not treat a subprocessor list as just a PDF

A PDF downloaded on day X may be outdated on day Y. You need **version/date, changed entries, comparison, owner, scope, and approval decision**. If the vendor supports subprocessor addition notifications, there must be **subscription/monitoring** and review action within the contractual timeframe.

### Do not track only the first tier

If a service receives data and forwards it to A1/A2 under contract, **the processor inventory must be able to construct enough of the path to evaluate destination/region/recipient**. The level of detail and verifiability depend on the agreement; do not claim full visibility across all tiers if the provider only discloses partially.

## 13. Subprocessor change: re-assessment triggers

Changes requiring review:

1. Adding a new subprocessor.
2. Changing an existing subprocessor's service.
3. Moving processing/storage region/country.
4. Adding remote support access outside expected regions.
5. Changing retention/logging or backup policy.
6. Adding an AI subprocessor or training/evaluation purpose.
7. Shifting from metadata-only to raw content processing.
8. Opening cross-tenant/shared dataset processing.
9. Adding a user-facing feature requiring more fields.
10. Moving to a different product tier with different processing commitments.
11. Changing data center/failover destination.
12. Changing contract/legal entity due to merger/acquisition.
13. Changing SDK/endpoint/client instrumentation.
14. Creating new data copies at a subprocessor not yet in the inventory.

### Process

```text
Notify/discover change
  -> Resolve affected processing relationships
  -> Compare approved vs proposed fields/purpose/regions
  -> Review contract and transfer obligations
  -> Security/privacy/data-owner decision
  -> Update inventory and effective version
  -> Reconfigure egress/keys/permissions
  -> Verify actual behavior
  -> Track unknown or blocked targets
```

**"The vendor sent a notification email" does not mean the data owner has approved or the inventory has been updated.** Nor should one assume all changes require the same consent mechanism; it depends on the agreement/law and activity.

## 14. Cross-border transfer, residency, and remote access

These concepts must be separated:

| Concept | Question |
| --- | --- |
| **Data residency** | In which region/country is data stored? |
| **Processing location** | Where do CPUs/services process it? |
| **Remote support access** | From where can vendor personnel access it? |
| **Subprocessor location** | Where do downstream recipients process/store it? |
| **Failover/DR location** | Where can data be recovered/replicated? |
| **Transfer mechanism** | What are the basis and safeguards for international transfer if applicable? |
| **Storage encryption/key location** | Who manages keys, where are they used/decrypted? |
| **Tenant isolation** | Which accounts/tenants share infrastructure and permissions? |

A dashboard showing `region=Asia` does not prove remote support does not access from elsewhere or that backups are not in another region. When required by law/contract, cross-border processing requires **proper authority assessment, transfer mechanisms, supplementary controls, and supporting records**, rather than applying a single legal rule across all countries.

### What the inventory should show

- Approved locations per service/activity and verifiable actual locations.
- Country/region of storage, processing, admin/support, and subprocessors.
- Locations that appear only in failover/backups.
- Contract/legal/technical transfer assessments, version/time.
- Unapproved/unknown locations with owner and escalation.
- Mechanisms to block transfers when destinations are out of scope.
- Procedures to update when a vendor changes regions or subprocessors.

## 15. Contract inventory: DPA must bind to processing scope

A **Data Processing Agreement (DPA)** or equivalent instrument can establish responsibilities and instructions for processing activities. Specific content depends on applicable regulations and legal relationships; where GDPR is relevant, for example, Article 28 provides a reference framework for controller–processor relationships. **Do not treat a document title or a signature alone as sufficient to conclude compliance.**

### Elements to map

- Parties/legal entities and effective status/version.
- Subject matter, duration, nature, and purpose.
- Categories of data subjects and personal data.
- Documented instructions and secondary-use limits.
- Confidentiality/authorized personnel.
- Security measures commensurate with risk and service.
- Subprocessor engagement/notification/approval requirements.
- Assistance with data subject requests and incident handling.
- Deletion/return upon termination along with valid exceptions.
- Information/audit/cooperation rights per agreement.
- International transfer arrangements if applicable.
- Backup/immutable deletion semantics and support access.
- Contractual notice/security incident timeframes.
- Liability/termination/change management references.

### Distinction

**Contract review** is one layer. **Actual technical verification** is another layer. If a DPA contains a clause prohibiting model training on data while the API integration sends prompts to an endpoint with different retention/training settings, you must investigate **product/tier/account config and actual data**.

## 16. Due diligence and security assessment

Topics to review based on risk level:

- Identity/access controls: MFA, least privilege, support/privileged accounts.
- Tenant isolation and cross-customer data segregation.
- Encryption in transit/at rest, KMS, key management.
- Data processing/storage/backup locations.
- Monitoring, vulnerability management, incident response.
- Vulnerability/penetration tests, audit reports, and their scope/expiry.
- Business continuity, DR, recovery copies.
- Data minimization defaults, request/log retention.
- Data subject requests, correction/deletion/return support.
- Subprocessor governance and change notifications.
- Logging of support access and raw data.
- Data exports, offboarding functionality, and deletion evidence.
- AI training, model retention, prompt logs, human review.
- Incident notification, SLA, and support agreements.
- Vendor risk level, unresolved findings, owner/acceptance.

### Reading certifications in proper scope

A vendor having a security control certification can aid due diligence, but **does not verify every product, region, data field, feature, subprocessor, and customer configuration**. The assessment must record scope, report date, exceptions, evidence, and gaps.

### Risk-based review

The same checklist depth is not necessarily required for a public approved-asset CDN and a raw identity-document processor. However, a **baseline inventory is still needed for every relationship**. Evidence depth, cadence, and approval increase when data is sensitive, volume is high, access is broad, or processing is cross-border.

## 17. Access inventory: who actually has the ability to view data?

The provider receives data via API, yet also:

- Vendor support staff can open tickets/attachments.
- Admin roles can access raw logs.
- Managed service operators have snapshot permissions.
- Subprocessors can read/decrypt data.
- SaaS integration tokens have broader scope than the purpose.
- Cross-account IAM trust can open file buckets.
- Temporary support sessions may not have been revoked.
- Export/BI connectors run service identities with `SELECT *` permissions.
- AI model tooling has training/eval permissions.
- Access via backups/test restores.
- Misused shared tenant context can allow cross-customer reads.

### Recommended fields

| Attribute | Content |
| --- | --- |
| `principal_ref` | Opaque principal/service identity |
| `granted_actions` | READ, WRITE, EXPORT, DELETE, ADMIN, SUPPORT |
| `resource_scope_ref` | Bucket/table/tenant/account/region |
| `purpose_ref` | Why granted |
| `approval_ref` | Who approved the permission |
| `start/end_at` | Grant duration |
| `privileged_access_review_ref` | Admin/support review |
| `last_observed_access_at` | Metadata-level observation |
| `credential_rotation_ref` | Secret lifecycle |
| `revoke_evidence_ref` | Revocation evidence |

Do not send raw API keys, tokens, user PII, or signed URLs into the inventory. Recording **refs, secret manager scope, and evidence** is sufficient for authorized reviewers to inspect.

## 18. Data lineage: copies and derived data also belong in the inventory

A request to a processor can create:

- Request/response payload.
- Temporary object/image/document.
- OCR text, preview/thumbnail.
- Search index/chunks/embeddings.
- Vendor log, diagnostic trace, request ID.
- Human annotation/evaluation results.
- Model features or checkpoint artifacts.
- Export CSV, email delivery content.
- Cache/CDN edge copy.
- Backup, replica, DR snapshot.
- DLQ/retry message copy.
- Support ticket/case attachments.

You must link **source_asset_ref → processor_activity_ref → derived_target_ref → recipient/storage/ref/version/retention**. This allows identifying targets when reclassifying or deleting a case.

### Conceptual graph design

```mermaid
flowchart LR
  SRC["Source case/document rev 17"] --> X["Authorized minimized transfer"]
  X --> P["OCR processor relationship"]
  P --> T["Temporary file"]
  P --> R["Extracted result"]
  P --> L["Vendor logs"]
  P --> SUB["Approved subprocessor"]
  T --> BK["Backup/retained versions"]
  R --> IDX["Search / RAG index"]
  SUB --> SBL["Subprocessor logs/copies"]
  L --> E["Processor retention evidence"]
  BK --> E
  IDX --> E
  SBL --> E
  INV["Source + recipient copy inventory"] -.-> X
  INV -.-> T
  INV -.-> R
  INV -.-> BK
  INV -.-> IDX
  INV -.-> SBL
```

A `source deleted` flag does not automatically delete remaining targets. The inventory must state **copy owner, controller/processor responsibility, retention, verification method, and visibility limitation**.

## 19. Onboarding a new processor: a controlled process

Onboarding does not start by issuing an API key and updating the inventory later. A reasonable sequence:

1. **Business owner** describes the use case, purpose, product/tier, and necessity.
2. Check whether the function can be performed **internally or with less data**.
3. Identify vendor legal entity, service, account/project/region.
4. Assess the role within the **processing activity**: processor or independent controller?
5. Map **source-to-recipient flow**: fields, metadata, headers, attachments, derived outputs.
6. Classify data categories, subject types, volumes, and sensitive cases.
7. Determine purpose, lawful/approved conditions, and rights/notification obligations if applicable.
8. Check subprocessor list, cross-border/residency, support access, and backups.
9. Review contract/DPA/instructions, security risk, transfer measures.
10. Review retention, deletion, offboarding, and verifiability.
11. Design **field allowlist, credential/network scopes, egress restrictions**.
12. Approve by appropriate roles and record `approval_ref` with scope/expiry.
13. Enable integration in test mode using **synthetic data** first.
14. Run contract, negative access, data minimization, and logging tests.
15. Open production transfer only after policy/version and technical gates pass.
16. Record runtime source/destination/actual payload metadata and review periodically.
17. Establish review schedule, incident contact points, and change notifications.

**Procurement approval to buy a license ≠ approval to process personal data in production.** The two may be related, but a commercial document does not replace a review of purpose, scope, and permissions.

## 20. State machine of a processing relationship

```mermaid
stateDiagram-v2
  [*] --> DISCOVERED
  DISCOVERED --> SCOPING
  SCOPING --> REVIEW_REQUIRED
  REVIEW_REQUIRED --> BLOCKED: Missing basis / risk not accepted
  REVIEW_REQUIRED --> CONDITIONALLY_APPROVED: Remediation needed
  CONDITIONALLY_APPROVED --> APPROVED: Controls verified
  REVIEW_REQUIRED --> APPROVED: Reviews completed
  APPROVED --> ACTIVE: Activation gate passed
  ACTIVE --> CHANGE_REVIEW: New data/recipient/region/feature
  CHANGE_REVIEW --> ACTIVE: New scope approved and verified
  CHANGE_REVIEW --> SUSPENDED: Change outside approved scope
  ACTIVE --> SUSPENDED: Security incident / expiry / breach
  SUSPENDED --> ACTIVE: Authorized remediation
  ACTIVE --> OFFBOARDING: Purpose/contract ends
  SUSPENDED --> OFFBOARDING: Termination
  OFFBOARDING --> COPY_RECONCILIATION
  COPY_RECONCILIATION --> CLOSED_WITH_SCOPE: Required targets addressed
  COPY_RECONCILIATION --> PENDING_RETRY: Incomplete or unknown
  PENDING_RETRY --> COPY_RECONCILIATION
  BLOCKED --> [*]
  CLOSED_WITH_SCOPE --> [*]
```

### Some invariants

- `DISCOVERED` does not grant permission to send data.
- `APPROVED` must bind to **specific activity, product, region, data fields, recipients, and period**; it does not open all use cases.
- `ACTIVE` must have matching actual runtime/credential/egress config.
- `CONDITIONALLY_APPROVED` does not automatically open production data transfer; required conditions must be completed first.
- While `CHANGE_REVIEW` is unfinished, new data/scope must not be opened.
- `SUSPENDED` requires revoking/restricting technical access, not merely changing a spreadsheet status.
- `OFFBOARDING` must address data, credentials, backups, logs, subprocessors, and audit.
- `CLOSED_WITH_SCOPE` does not mean every byte on all media has been overwritten; record the verified scope clearly.

## 21. Approval matrix for processor inventory

| Decision | Reference responsible person/group | Evidence |
| --- | --- | --- |
| Purpose and data necessity | Data owner/business owner | Purpose/field mapping |
| Classification, subject/recipient scope | Data steward/privacy | Classification review |
| Role assessment | Legal/privacy with data owner | Role assessment ref |
| DPA/terms | Procurement/legal | Contract version/effective date |
| Security controls | Security/vendor risk | Assessment and findings |
| Cross-border processing | Privacy/legal | Transfer review |
| SaaS credentials/egress | Engineering/security | IAM config, keys refs |
| Subprocessor change | Vendor owner/privacy | Notification + decision |
| Retention/deletion feasibility | Data lifecycle owner/vendor owner | Retention/backup map |
| Business acceptance of residual risk | Authorized risk owner | Time-bounded acceptance |
| Activate production integration | Service/platform owner | Activation gate tests |
| Revoke/offboard | Service owner/lifecycle owner | Revocation/deletion manifest |
| Close outstanding issues | Appropriate reviewer | Per-target evidence |

This is an **illustrative governance example**, not a requirement for every organization to have identical job titles. One person may hold multiple roles when policy allows, but separation of duties must be evaluated for high-risk decisions, especially vendor selection, privileged access, and evidence closure.

## 22. When does the inventory need re-review?

Do not review only on an annual schedule. Triggers may include:

- Adding a PII field or upgrading a classification label.
- Adding a new source dataset or data subject type.
- Shifting from notification status to raw document processing.
- Enabling model training/fine-tuning/analytics secondary use.
- Changing API integration to allow sending large prompts/files.
- Vendor adding a new subprocessor or changing hosting.
- Changing processing location, cross-region failover/support access.
- SaaS account moving to a product tier with different terms/retention.
- Changing encryption key model, support role, backup policy.
- Changing contract/DPA or termination date.
- Breach/incident, audit finding, regulator/vendor notice.
- Receiving a deletion/access/correction request affecting external copies.
- Turning off a feature such that the processing purpose disappears.
- Adding an internal consumer receiving vendor output.
- Egress telemetry detecting a new actual endpoint.
- Credential granted `read all` instead of `write status only`.
- Importing a production dataset into a test/SaaS sandbox.

### Effective-dated inventory

Each decision needs `effective_from`, `effective_until`, or a policy revision. If a vendor notifies of a change effective on date T, the owner must conduct a review **before the new flow is allowed**, and history must be sufficient to investigate "on the date the incident occurred, which fields was the vendor allowed to receive."

## 23. Continuous inventory: approved vs actual state

The operational inventory should compare:

- **Desired/approved state:** service, account, purpose, fields, region, allowed subprocessors, role scopes, retention.
- **Actual/observed state:** API call destinations, SDK config, IAM grants, egress, broker subscriptions, storage copies, logs, vendor receipts, updated subprocessor list.

### Detecting drift

| Drift | Action |
| --- | --- |
| API calls vendor without a relationship | Block/triage unregistered processor |
| Right vendor, wrong production account/region | Restrict and review location |
| Payload has fields outside allowlist | Stop over-sharing, incident evaluation |
| Token can read all tenants | Least-privilege correction |
| Unapproved subprocessor appears | Review change and affected flow |
| Retention config longer than approved | Remediate or grounded exception |
| Logging captures raw request body | Disable raw capture, handle historical copies |
| Processor inactive but API key remains | Revoke stale grant |
| Supplier contract expired but transfer continues | Suspend/reapprove per policy |
| Vendor says data deleted but copy tracker PENDING | Reconcile, do not close prematurely |
| Egress unobservable | UNKNOWN + accountable owner |

### There is more than one source of truth

Vendor master, contract registry, DLP policy, cloud resource inventory, data catalog, SIEM, and vendor portal can **conflict**. Specify which field is authoritative in which source, which version is latest, and how to reconcile discrepancies; avoid "last write wins" for approvals or legal status.

## 24. Automated discovery: what can and cannot it do?

Tools can help discover:

- External domains/IPs, API endpoints.
- OAuth applications/consent grants.
- Secrets and service-account permissions.
- Data transfer volumes by region.
- Schema names/headers, data category indicators.
- Storage and data warehouse connectors.
- Shadow SaaS usage via network logs.
- Data catalog lineage, event consumers.
- Subprocessor list changes (if update sources are traceable).

However, tools **cannot reliably infer automatically**:

- The legal role of each activity.
- Whether a valid basis/purpose exists.
- Whether the DPA applies to the exact service/tier/account.
- Every internal backup storage region of a vendor.
- Whether real data is used to train AI from domain name alone.
- Whether "no traffic today" means no previously stored data remains.
- Whether "no DLP match" means no PII exists in images/audio/derived data.
- Whether "no pending request" means all processor copies are deleted.

**Automation is used to alert and provide evidence, not to replace authoritative sign-off and handling of legal/technical conditions.**

## 25. Technical enforcement: tying the inventory to the egress path

A nice inventory sitting only in a file does not stop a system from sending raw data.

### Control points

1. **API gateway/egress proxy:** destination allowlist, TLS, scoped calls, and routing.
2. **Application DTO/projection:** field allowlist per purpose and processor.
3. **Service identities:** exact resource/action only, no broad admin.
4. **KMS/secrets:** scope, rotate/revoke, and do not log tokens.
5. **Broker ACL/topic separation:** consumers receive exact event categories.
6. **Object storage:** private buckets, signed capability TTL, version/replica controls.
7. **Data warehouse/ETL:** query projection, approved exports, per-job identity.
8. **Observability:** no-raw body/header/URL logging, retention.
9. **SaaS tenant settings:** data retention, model training opt-out/commitments if supported by the feature, location/support access.
10. **DLP/integration monitoring:** detect field/category drift at boundaries.
11. **Exception gate:** purpose-bound, expiring, approved scopes only.
12. **Offboarding controls:** disable webhooks/connectors, revoke credentials, terminate forwarding/replay.

### Decision model

```text
ALLOW_EGRESS(record, processorRelationship, action)
  only when:
    current relationship is approved
    AND service/account/recipient is exact
    AND actor/workload has permission
    AND source classification and purpose are valid
    AND field set is within allowlist
    AND tenant/subject scope is valid
    AND destination/region/subprocessor path is permitted
    AND retention/logging/technical controls are met
    AND there is no deny/incident/suspension override
```

This is a **conceptual expression**, not copy-pasteable to run as a policy engine. Egress enforcement may lack visibility into encrypted bodies, batch files, or nested metadata; in those cases, enforce **at the producer before encryption/transfer**, and evaluate bypass paths.

## 26. SaaS telemetry and observability: the "invisible" processor

A system may use APM/SIEM/error tracking and assume "only operational information is sent," yet payloads can include:

- Full URLs/queries with email/phone.
- Authorization, Cookie, Set-Cookie, signed URLs.
- SQL bind parameters.
- HTTP request/response bodies.
- Stacktraces containing exceptions with raw PII.
- User IDs, IP/device/geo, session IDs.
- Customer names in resource labels.
- Screenshots/session replays.
- Prompt/tool inputs/outputs.
- Security incident/support ticket metadata.
- Retry/DLQ message bodies.

### Inventory must separate

- Observability service, account/workspace/region.
- Data source types and default capture settings.
- Allowed/forbidden PII/secret classes.
- Logs/trace/sample retention and backup/processor access.
- Remote support/subprocessor storage.
- Export/search/sharing permissions.
- Source-side redaction/projection and runtime verification.
- Historical leaked copies and incident retention.
- Product changes enabling session replay/full payload features.

**"Metrics only" must be verified on the actual data plane**, not only the integration description. A collector that scrubs raw data after the application writes to stdout still leaves raw data in at least one copy.

## 27. Email, SMS, CRM, and customer support processors

### Email/SMS

A notification sender may need recipient contact, template, and delivery parameters, but does not automatically need **identity documents, financial history, health data, or support transcripts**. If an email contains sensitive content, both message body/template, delivery logs, bounced emails, and recipients must be reviewed.

### CRM/support SaaS

Data often expands because staff paste screenshots, free text, or attachments. The inventory needs to check **custom fields, ticket attachments, auto-import connectors, AI summarization features, support vendor subcontractors**, and internal/vendor support user scope.

### Contact resolution

If a business application already has an accountRef, an **authorized contact service** can be used instead of broadcasting email/phone to many consumers. However, the contact service itself is a processing activity with its own authority, audit, and retention. Do not allow arbitrary microservices to fetch raw contacts by guessable ID without authz.

### Unsubscribe/subject requests

For each processor, state the capability to update/correct contact data, remove subscriptions upon appropriate request, delete data/exports after purpose end, and handle logs/backups. Do not mix marketing preferences with transactional notification purposes.

## 28. Cloud, managed database, object storage, CDN, and backups

A cloud provider is a single vendor, yet multiple distinct data processing flows may exist:

| Product flow | Input | Copy/recipient concerns |
| --- | --- | --- |
| Managed DB | Database rows, logs, replication stream | Regions, backup, admin/support access |
| Object storage | Files, keys, tags, metadata, versions | Replica, delete marker, CDN/public routes |
| CDN | URLs, IPs, cached objects | Edge regions, edge logs, invalidation |
| Cloud logging | Traces, headers, SQL parameters | Data category drift, support access |
| Managed broker | Events, headers, DLQ | Retention, cross-cluster replication |
| Backup/DR | Snapshots, keys, deleted historical data | Restore permissions, immutable retention |
| Serverless functions | Request payloads, temp storage | Runtime logs, vendor integrations |
| Managed AI | Prompts, files, embeddings, outputs | Training/retention, model/subprocessor |
| Support portal | Tickets, case data, attachments | Human review and external access |

Do not assign a single `30 days` retention to **every copy type** if each product/tier has different semantics and contracts. Versions/backups may not be deleted simultaneously with the current object. Record specific conditions, limitations, and evidence.

### Cloud shared responsibility

The provider may be responsible for infrastructure, but the customer must still determine **data categories, API payloads, IAM grants, region configuration, purpose, lifecycle, and customer-side copies**. Do not say "cloud is certified" in place of reviewing account settings or app IDORs.

## 29. AI/LLM/OCR/annotation processor inventory

With AI, inputs/outputs and data lifecycles have additional branches:

- User prompts and system instructions.
- Retrieved RAG passages/chunks/embeddings and metadata.
- Tool arguments, API context, agent action traces.
- Uploaded files/images/audio/video.
- Training/fine-tuning/evaluation examples.
- Human annotation/review.
- Model outputs/inferred sensitive scores.
- Provider request/abuse monitoring logs.
- Model cache, vector store, batch job outputs.
- External evaluators or model routing subprocessors.

### Questions the inventory must answer

1. Which specific model/product endpoint? Account, region, tier, version?
2. Purpose: inference or training/evaluation/tuning? Does it differ by API mode?
3. May the provider use customer inputs/outputs to train or improve models under the actual contract/settings?
4. What is the log/retention of prompts, files, outputs, and embeddings?
5. Is there human review, support access, abuse monitoring, and subprocessors?
6. Do retrieval tools filter by tenant/source permissions before sending context?
7. Does the prompt contain a full profile or only a few fields/status?
8. Is there a data-subject deletion/reclassification workflow to vector/index/model artifacts?
9. What are the limitations of model unlearning/erasure, and by what evidence are they described?
10. Is egress to the LLM governed by service policy and field classification?

### Example

**Task:** classify a ticket into `ACCOUNT`, `BILLING`, `GENERAL`.

- Do not send raw identity images, passwords, full profiles, or transaction history.
- If ticket text must be sent, evaluate free-text PII, redaction, and allowed recipient.
- Store `requestRef`/policy metadata instead of the full prompt in APM.
- Use only the approved model route; do not automatically failover to another vendor on timeout.
- Check logs, evaluation artifacts, and external annotation.
- Model output can become derived personal data if linked to a subject, requiring classification/retention.

A label like "zero retention" or "not used for training" must be confirmed for the **exact current product, endpoint, contract, account, settings, and version**; do not infer from the vendor name.

## 30. Shadow processors and unsanctioned SaaS

A "shadow processor" can appear when a team signs up for a service and sends data without procurement/privacy awareness.

### Signs

- External domains without a vendor relationship ref.
- Developers using personal SaaS accounts with production API keys.
- OAuth apps reading emails/drive tickets out of scope.
- Slack/chat integrations automatically copying attachments.
- Browser extensions capturing session content.
- Third-party crash SDKs automatically capturing request bodies.
- Notebook plugins syncing local dataframes.
- AI coding assistants using raw production files as context.
- New marketing/analytics tags deployed via the website.
- Storage replication rules to unapproved accounts.
- Direct-to-vendor mobile SDKs bypassing the server egress gateway.
- Partner webhooks adding new recipients without review.

### Handling

1. Do not conclude "no vendor in inventory" means no processing exists.
2. Temporarily restrict risky transfer paths per procedure.
3. Identify owner, actual data categories, and history.
4. Review lawful purpose/contract/risk; do not auto-legitimize.
5. Revoke keys/OAuth grants/permissions as needed.
6. Handle historical copies and incident notifications per obligations.
7. Create a relationship only after review; do not mark APPROVED in advance.
8. Improve self-service onboarding to reduce incentives for shadow tools.

## 31. Retention inventory per copy type

| Copy type | Usable start anchor | Controls to record |
| --- | --- | --- |
| Active processing data | Receipt/processing complete/purpose end | Specific SLA/rules |
| Temporary uploads | Created/scan completed | Short TTL and orphan cleanup |
| Cached API responses | Generation/last approved use | TTL/invalidation/revoke |
| Message queues/DLQ | Published/failed time | Retention and replay gate |
| Audit logs | Event time | Evidence purpose, restricted access |
| Operational logs | Ingest time | No raw, bounded TTL |
| Object versions | Version created/noncurrent start | Version-specific cleanup |
| Backup/immutable copies | Recovery policy window | Restore gate/pending expiry |
| AI prompts/files/outputs | Per provider product terms | Log/training/retention review |
| Derived embeddings/index | Source revision/purpose status | Reclassification/deletion propagation |
| Test/sandbox copies | Test approval/session expiry | Production copy prohibition |
| Processor support evidence | Ticket close/case requirement | Restricted support retention |

Do not record a `deletedAt` field without target scope and treat all copies as disposed. **Retention is a policy per copy type and purpose**, not merely per vendor name or total days in a contract.

### Retention rules can conflict

When the business purpose has ended but a hold/backup obligation exists, it may be necessary to **restrict serving and enforce controlled pending expiry** rather than deleting immediately or continuing unrestricted use. The status must reflect **reason, authority, scope, review date, and permission restrictions**.

## 32. Deletion, return, correction, and data subject workflows

When a valid deletion/correction/restriction request arrives, the inventory helps identify which processors received the data.

### What data is needed to route the request?

- Subject/record/source asset refs (opaque, authorized).
- Applicable processing relationships and downstream recipients.
- Data categories/fields/versions/derived artifacts.
- Source revisions/tombstones and request effective time.
- Policy/retention/hold decisions.
- Recipient-specific API or contractual deletion mechanisms.
- Subprocessor cascade/acknowledgment obligations.
- Logs/backup/immutable exception paths.
- Owner and response/verification deadline per policy.
- Evidence of request sent/accepted/processed/verified.

### Do not conflate statuses

| Event | Limited meaning |
| --- | --- |
| `REQUEST_CREATED` | Request exists |
| `TRANSFER_SENT` | Sent to recipient |
| `HTTP_202_ACCEPTED` | Recipient accepted for processing per API semantics |
| `PROCESSOR_ACK_RECEIVED` | Acknowledgment response received |
| `PROCESSOR_COMPLETED_SCOPE` | Vendor confirmed task within their scope |
| `SUBPROCESSORS_RECONCILED` | Known in-scope parties reconciled |
| `ACTIVE_DATA_VERIFIED` | Verification method only shows active state |
| `BACKUP_PENDING_EXPIRY` | Backup remains under bounded obligation |
| `CLOSED_WITH_SCOPE` | Defined criteria checked |
| `UNKNOWN` | Missing visibility/evidence, needs owner |
| `PHYSICAL_MEDIA_ERASED` | Can only be claimed if a separate method/evidence truly supports it |

A vendor returning `200 OK` does not prove **processor, subprocessor, backups, and CDN caches** deleted all bytes. Depending on the contract, the organization may rely on authenticated attestation for areas lacking direct API visibility; **limitations** must be recorded rather than claiming physical verification.

## 33. Processor offboarding: terminating processing and revoking access

Offboarding includes multiple tasks:

1. Confirm termination of service/purpose/contract scope.
2. Block creation of **new transfers**, webhooks, scheduled exports, data sync jobs.
3. Revoke API keys/OAuth grants/temporary support access/roles.
4. Turn off consumer subscriptions, CDC, batch connectors, and SaaS SSO.
5. Inventory sent data along with source/copy references.
6. Decide **return/delete** per contract and remaining obligations.
7. Check backups/logs/DR copies, subprocessors, and exceptions.
8. Do not delete data under legal hold contrary to approval.
9. Request vendor attestation/ACK with scope and effective date.
10. Test that old credentials truly no longer grant access across checked paths.
11. Reconcile data in customer-side caches/indexes/exports.
12. Disable restores/replays leading to reintroduction.
13. Store audit evidence under separate retention and permissions.
14. Close the relationship with clear status/verification; preserve necessary history.
15. Update privacy/vendor records and notify per procedure.

### Do not "delete the vendor record" immediately

If you delete an inventory row upon contract cancellation, the organization may **lose traceability for transferred data**. Transition `ACTIVE → OFFBOARDING → CLOSED_WITH_SCOPE`, storing historical metadata per retention/evidence policy without keeping secrets or raw PII for audit purposes.

## 34. Illustrative processor deletion manifest

```yaml
processor_deletion_manifest:
  schema_version: 1
  request_ref: DEL-PROC-DEMO-104
  relationship_ref: REL-OCR-DEMO-104
  source_asset_ref: DOC-DEMO-104
  source_revision: 19
  tenant_ref: TENANT-DEMO-A
  classification_ref: RESTRICTED_IDENTITY
  purpose_ref: CASE_VERIFICATION
  policy_ref: OCR-DATA-RETENTION-V3

  eligibility:
    approved_decision_ref: OWNER-DECISION-DEMO-104
    hold_check_ref: HOLD-CHECK-DEMO-104
    decision: ELIGIBLE

  targets:
    - target_ref: vendor_active_input
      operation_state: REQUEST_SENT
      verification_state: PROCESSOR_ACK_PENDING
    - target_ref: vendor_ocr_output
      operation_state: PROCESSOR_COMPLETED_SCOPE
      verification_state: CONTRACTUAL_ATTESTATION
    - target_ref: vendor_subprocessor_temporary_storage
      operation_state: RECONCILING
      verification_state: UNKNOWN
    - target_ref: vendor_logs_and_diagnostics
      operation_state: RESTRICTED_RETENTION_REVIEW
      verification_state: PENDING
    - target_ref: vendor_backup
      operation_state: CONTROLLED_PENDING_EXPIRY
      verification_state: RESTORE_GATE_ACK_PENDING
    - target_ref: our_search_rag_index
      operation_state: EXECUTED
      verification_state: VERIFIED

  overall:
    state: RECONCILING
    all_copies_deleted: false
    responsible_owner_role: processor-lifecycle-owner
```

This is **synthetic data only**. One target confirmed by the vendor contractually does not turn all targets into **physical purge verified**. Keep each copy's scope, method, and timestamp. For `UNKNOWN`, there must be an owner/retry/escalation; do not let the system auto-flip to `VERIFIED` to close a ticket.

## 35. Sample YAML inventory policy

Below is a **policy specification for review**, **not an executable configuration for cloud/IAM/SaaS**.

```yaml
data_processor_inventory_policy:
  policy_id: PROCESSOR-INVENTORY-V1
  state: DRAFT_FOR_REVIEW
  module_scope: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
  owner_role: privacy-data-governance-owner

  registry:
    required_units:
      - legal_entity
      - service_and_account
      - processing_relationship
      - processing_activity
      - data_flow
      - subprocessor_relation
      - copy_target
      - contract_and_evidence
    relationship_unique_scope:
      - processor_ref
      - service_ref
      - activity_ref
      - environment_ref
      - policy_version
    missing_owner_action: REVIEW_REQUIRED
    unknown_data_categories_action: RESTRICT_UNTIL_VERIFIED

  purpose_and_minimization:
    activity_and_instruction_ref: required
    subject_and_data_category_ref: required
    field_allowlist_ref: required
    secondary_use: prohibited_unless_separately_approved
    recipient_and_tenant_scope: required
    sensitive_field_transfer_requires_review: true
    direct_secrets_in_inventory: prohibited

  contracts:
    role_assessment: required
    signed_contract_scope: required_where_applicable
    dpa_review: required_where_applicable
    subprocessor_obligations: required
    international_transfer_review: conditional_on_scope
    incident_and_deletion_terms: required_where_applicable

  technical:
    account_and_region_match_approved: required
    egress_destination_allowlist: required
    scoped_workload_identity: required
    default_raw_payload_logging: forbidden
    backup_and_replica_inventory: required
    support_privileged_access_review: required
    production_copy_to_test: prohibited_by_default

  lifecycle:
    onboarding_before_production_transfer: required
    periodic_review_ref: PROCESSOR-RISK-CADENCE
    change_review_triggers:
      - data_category_added
      - source_or_recipient_added
      - subprocessor_changed
      - processing_location_changed
      - product_or_ai_feature_changed
      - retention_or_backup_changed
      - security_incident
      - contract_expiration
    on_suspension: block_new_egress_and_review
    offboarding: revoke_return_delete_reconcile
    per_target_deletion_evidence: required
    restore_gate_for_old_copies: required

  monitoring:
    approved_vs_actual_reconciliation: required
    unknown_vendor_egress: alert_and_restrict
    schema_or_field_drift: alert_and_review
    contract_expiry: alert_and_review
    processor_ack_pending: track_with_owner
    no_raw_pii_in_audit: true
    synthetic_canary_tests: required
    pending_unknown_reported_explicitly: true

  governance:
    reviewed_by_role_refs:
      - data-owner
      - privacy-and-legal
      - security-risk
      - procurement
      - service-owner
    approval_ref: null
    effective_at: null
    next_review_ref: null
```

### From policy to enforcement

- `egress_destination_allowlist` must map to gateway/network/service identities.
- `field_allowlist_ref` needs DTOs/schemas/projections and runtime payload tests.
- `contract_expiry` must have events/cadence and an owner; it cannot just be a note line.
- `subprocessor_changed` must have a notice/list-diff source and trigger.
- `backup_and_replica_inventory` needs actual destination/region/retention discovery.
- `production_copy_to_test` must have IAM/network/CI guardrails.
- `per_target_deletion_evidence` needs verification methods and appropriate external acknowledgments.
- `approval_ref: null` means the sample policy **is not yet approved**.

## 36. JSON Schema for a processing relationship record

The following schema validates structure only; identity/role/approval must be verified by the backend.

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "ProcessorRelationshipV1",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "schemaVersion",
    "relationshipRef",
    "processorRef",
    "serviceRef",
    "processingActivityRef",
    "purposeRef",
    "roleCode",
    "dataCategoryRefs",
    "classificationRefs",
    "fieldAllowlistRef",
    "destinationRef",
    "status",
    "policyVersion"
  ],
  "properties": {
    "schemaVersion": {
      "const": 1
    },
    "relationshipRef": {
      "type": "string",
      "pattern": "^REL-[A-Z0-9-]+$",
      "maxLength": 100
    },
    "processorRef": {
      "type": "string",
      "maxLength": 100
    },
    "serviceRef": {
      "type": "string",
      "maxLength": 100
    },
    "processingActivityRef": {
      "type": "string",
      "maxLength": 100
    },
    "purposeRef": {
      "type": "string",
      "maxLength": 100
    },
    "roleCode": {
      "enum": [
        "PROCESSOR",
        "SUBPROCESSOR",
        "INDEPENDENT_CONTROLLER",
        "JOINT_CONTROLLER",
        "REVIEW_REQUIRED"
      ]
    },
    "dataCategoryRefs": {
      "type": "array",
      "minItems": 1,
      "maxItems": 50,
      "uniqueItems": true,
      "items": {
        "type": "string",
        "maxLength": 100
      }
    },
    "classificationRefs": {
      "type": "array",
      "minItems": 1,
      "uniqueItems": true,
      "items": {
        "type": "string",
        "maxLength": 100
      }
    },
    "subjectCategoryRefs": {
      "type": "array",
      "uniqueItems": true,
      "items": {
        "type": "string",
        "maxLength": 100
      }
    },
    "fieldAllowlistRef": {
      "type": "string",
      "maxLength": 100
    },
    "destinationRef": {
      "type": "string",
      "maxLength": 100
    },
    "contractRef": {
      "type": "string",
      "maxLength": 100
    },
    "dpaRef": {
      "type": "string",
      "maxLength": 100
    },
    "retentionPolicyRef": {
      "type": "string",
      "maxLength": 100
    },
    "riskReviewRef": {
      "type": "string",
      "maxLength": 100
    },
    "approvalRef": {
      "type": ["string", "null"],
      "maxLength": 100
    },
    "status": {
      "enum": [
        "DISCOVERED",
        "REVIEW_REQUIRED",
        "CONDITIONALLY_APPROVED",
        "APPROVED",
        "ACTIVE",
        "SUSPENDED",
        "OFFBOARDING",
        "CLOSED_WITH_SCOPE"
      ]
    },
    "policyVersion": {
      "type": "integer",
      "minimum": 1
    }
  }
}
```

### Limitations

1. `additionalProperties: false` helps block extra fields **if validation actually runs**.
2. The schema does not yet contain nested subprocessor/flow arrays; a separate relationship catalog is needed.
3. A type-valid `approvalRef` does not prove approval exists.
4. A client could send `status=APPROVED`; the backend must **determine it itself and prevent mass assignment**.
5. `dataCategoryRefs` are strings; they do not prove the actual field set matches.
6. `roleCode` is a reviewed business/legal determination, not automatically inferred from an enum.
7. There are no raw contact emails, keys, or payloads in this schema; use refs.
8. Before deployment, check database transactions, history, foreign keys, actual IAM/egress, and evidence.
9. `format/date-time` validator behavior, if added, differs across products/versions.
10. A schema-valid record can still have the wrong purpose/recipient/retention.

## 37. SQL relational model for processor inventory

One design approach is to **separate legal entity, service, relationship, and subprocessor edges**. The SQL below illustrates PostgreSQL syntax; it is not a complete production migration.

```sql
CREATE TABLE processor_legal_entities (
    processor_ref         TEXT PRIMARY KEY,
    legal_entity_ref      TEXT NOT NULL UNIQUE,
    display_name          TEXT NOT NULL,
    vendor_owner_ref      TEXT NOT NULL,
    lifecycle_state       TEXT NOT NULL,
    created_at            TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE processor_services (
    service_ref           TEXT PRIMARY KEY,
    processor_ref         TEXT NOT NULL
        REFERENCES processor_legal_entities (processor_ref),
    product_code          TEXT NOT NULL,
    customer_account_ref  TEXT NOT NULL,
    environment_ref       TEXT NOT NULL,
    contract_ref          TEXT,
    active_from           TIMESTAMPTZ,
    active_until          TIMESTAMPTZ,
    UNIQUE (processor_ref, product_code,
            customer_account_ref, environment_ref)
);

CREATE TABLE processor_relationships (
    relationship_ref        TEXT PRIMARY KEY,
    service_ref             TEXT NOT NULL
        REFERENCES processor_services (service_ref),
    processing_activity_ref TEXT NOT NULL,
    purpose_ref             TEXT NOT NULL,
    role_code               TEXT NOT NULL,
    data_classification_ref TEXT NOT NULL,
    field_allowlist_ref     TEXT NOT NULL,
    destination_ref         TEXT NOT NULL,
    retention_policy_ref    TEXT,
    policy_version          INTEGER NOT NULL
        CHECK (policy_version >= 1),
    approval_ref            TEXT,
    lifecycle_state         TEXT NOT NULL,
    approved_effective_at   TIMESTAMPTZ,
    next_review_at          TIMESTAMPTZ
);

CREATE TABLE processor_data_categories (
    relationship_ref TEXT NOT NULL
        REFERENCES processor_relationships (relationship_ref),
    category_ref     TEXT NOT NULL,
    PRIMARY KEY (relationship_ref, category_ref)
);

CREATE TABLE processor_locations (
    relationship_ref TEXT NOT NULL
        REFERENCES processor_relationships (relationship_ref),
    location_ref     TEXT NOT NULL,
    location_role    TEXT NOT NULL,
    PRIMARY KEY (
        relationship_ref, location_ref, location_role
    )
);

CREATE TABLE subprocessor_edges (
    parent_relationship_ref TEXT NOT NULL
        REFERENCES processor_relationships (relationship_ref),
    child_relationship_ref  TEXT NOT NULL
        REFERENCES processor_relationships (relationship_ref),
    review_ref               TEXT NOT NULL,
    effective_at             TIMESTAMPTZ NOT NULL,
    relation_state           TEXT NOT NULL,
    PRIMARY KEY (
        parent_relationship_ref,
        child_relationship_ref,
        effective_at
    ),
    CHECK (parent_relationship_ref <> child_relationship_ref)
);
```

### Schema limitations

- `CHECK parent <> child` does not block **longer cycles** like A→B→C→A; graph checking is required.
- Foreign keys do not by themselves prove the child relationship has the right role or purpose.
- `display_name` may contain business information; restrict permissions and logs.
- Relationship lifecycle/version history needs immutable audit or temporal history.
- Separate approved scope snapshots, contract revisions, actual data-flow/asset copies, and event outbox tables may be needed.
- `UNIQUE` does not sufficiently handle legal entity mergers/account aliases.
- Retention/due dates and approval states need **business-rule checks in the service/DB**.
- Row-level security/multi-tenant isolation for the inventory itself is still required if multiple business units exist.
- Does not yet include access control for reading/writing the inventory, encryption, secret references, and DR.
- All IDs should be opaque refs; **never use a contact person's email as a primary key**.

### Query: ACTIVE relationships lacking approval

```sql
SELECT
    relationship_ref,
    service_ref,
    processing_activity_ref,
    purpose_ref,
    destination_ref
FROM processor_relationships
WHERE lifecycle_state = 'ACTIVE'
  AND approval_ref IS NULL;
```

This is a **candidate finding** rather than proof of violation in every system; an exemption/approval might reside in a separate source. You must reconcile the authoritative approval state before deciding, but **do not default to allowing continued transfer** while undetermined.

## 38. Actual egress and approved scope: what data should be compared?

A transfer check event might include:

```json
{
  "eventType": "processor_transfer_observed",
  "eventRef": "EVT-PROC-DEMO-104",
  "relationshipRef": "REL-OCR-DEMO-104",
  "destinationRef": "OCR-ENDPOINT-APPROVED",
  "environmentRef": "PRODUCTION",
  "tenantScopeRef": "TENANT-SCOPE-DEMO-A",
  "fieldSetRef": "OCR-INPUT-MIN-V2",
  "dataCategoryRefs": ["IDENTITY_IMAGE"],
  "sourceRevision": 19,
  "policyVersion": 3,
  "decision": "ALLOW",
  "executionState": "OBSERVED",
  "observedAt": "2026-11-30T10:20:00+07:00"
}
```

### Do not equate claimed and observed values

- **Claimed by application:** the service self-reports `fieldSetRef`.
- **Observed by gateway:** URL/method, bytes, TLS, authentication identity.
- **Observed by payload validator:** fields/content categories at a boundary authorized to parse.
- **Contract-approved:** approved relation/version/data class/recipient/region.
- **Verified on processor side:** target account/region/retention configuration as capable.
- **Unknown:** vendor backups, internal access, or unobserved encrypted fields.

A self-reported `ALLOW` event is not proof that the payload only contains valid fields. For sensitive data, you need **instrumentation at a point capable of inspecting the field set** and synthetic negative tests; meanwhile, do not store raw payloads to "prove" it.

### Mapping contracts in policy

```text
approved_relationship_ref
  ↔ authenticated producer identity
  ↔ endpoint/service account
  ↔ field_allowlist_version
  ↔ source data classification/purpose
  ↔ approved storage/support/subprocessor locations
  ↔ time-bounded security approval
```

If one side changes, re-evaluate; do not just edit the endpoint name in the registry.

## 39. Python: validating manifests and detecting invalid relationships

This snippet uses **synthetic metadata only**, makes no vendor calls, reads no production data, and does not self-approve.

```python
from dataclasses import dataclass
from enum import Enum
from typing import Iterable

class Decision(str, Enum):
    BLOCK = "BLOCK"
    REVIEW = "REVIEW"
    ELIGIBLE_FOR_GATE_CHECK = "ELIGIBLE_FOR_GATE_CHECK"

@dataclass(frozen=True)
class Relationship:
    ref: str
    processor_ref: str
    activity_ref: str
    purpose_ref: str
    role: str
    status: str
    approval_ref: str | None
    allowed_categories: frozenset[str]
    allowed_destinations: frozenset[str]
    subprocessors_reviewed: bool

@dataclass(frozen=True)
class TransferIntent:
    relationship_ref: str
    data_categories: frozenset[str]
    destination_ref: str
    purpose_ref: str

def evaluate(
    rel: Relationship | None,
    intent: TransferIntent
) -> Decision:
    if rel is None:
        return Decision.BLOCK
    if rel.ref != intent.relationship_ref:
        return Decision.BLOCK
    if rel.status != "ACTIVE" or not rel.approval_ref:
        return Decision.BLOCK
    if not rel.processor_ref or not rel.activity_ref:
        return Decision.REVIEW
    if rel.role not in {"PROCESSOR", "SUBPROCESSOR"}:
        return Decision.REVIEW
    if not rel.subprocessors_reviewed:
        return Decision.REVIEW
    if intent.purpose_ref != rel.purpose_ref:
        return Decision.BLOCK
    if not intent.data_categories.issubset(
        rel.allowed_categories
    ):
        return Decision.BLOCK
    if intent.destination_ref not in rel.allowed_destinations:
        return Decision.BLOCK
    return Decision.ELIGIBLE_FOR_GATE_CHECK

approved = Relationship(
    ref="REL-TEST-104",
    processor_ref="PROCESSOR-TEST-A",
    activity_ref="ACT-TEST-OCR",
    purpose_ref="CASE_VERIFICATION",
    role="PROCESSOR",
    status="ACTIVE",
    approval_ref="APPROVAL-TEST-104",
    allowed_categories=frozenset({"IDENTITY_IMAGE"}),
    allowed_destinations=frozenset({"OCR-TEST-ENDPOINT"}),
    subprocessors_reviewed=True
)

ok = TransferIntent(
    relationship_ref="REL-TEST-104",
    data_categories=frozenset({"IDENTITY_IMAGE"}),
    destination_ref="OCR-TEST-ENDPOINT",
    purpose_ref="CASE_VERIFICATION"
)

unexpected = TransferIntent(
    relationship_ref="REL-TEST-104",
    data_categories=frozenset({
        "IDENTITY_IMAGE", "CONTACT_EMAIL"
    }),
    destination_ref="OCR-TEST-ENDPOINT",
    purpose_ref="CASE_VERIFICATION"
)

assert evaluate(approved, ok) is Decision.ELIGIBLE_FOR_GATE_CHECK
assert evaluate(approved, unexpected) is Decision.BLOCK
assert evaluate(None, ok) is Decision.BLOCK
```

### Why doesn't the function return `ALLOW`?

`ELIGIBLE_FOR_GATE_CHECK` means the manifest satisfies certain constraints, **not enough to execute**. Before sending, you must check:

- Trusted actor/service identity and tenant/subject authorization.
- Approval signature/effective time/expiry, role source of truth.
- **Actual** source classification and field set, not just caller-supplied strings.
- Allowed support/transfer locations, subprocessor graph, and current policy version.
- Destination TLS/config, rate/volume, logging, retention.
- Incident suspension/hold/blocked overrides.
- Replay/duplicate transfers and recipient purpose.
- Vendor/account config beyond the service name.
- Raw-free audit, execution evidence.

Production must have a **trusted policy engine and gateway**, never trusting a client-supplied `approvalRef` to bypass checks. If the actual recipient or fields cannot be verified, fail safely and require review.

## 40. Subprocessor graph: avoiding cycles and missing paths

The subprocessor inventory can be represented as a graph with edges `parent processing relationship → child processing relationship`.

### Checks

1. The child must have an identified legal entity and specific service.
2. The child's data categories/operations fall within the applicable authorization chain.
3. Is the child's location/region within the reviewed scope?
4. No self-edges or invalid cycles; detect via graph traversal.
5. Does the parent have an applicable subprocessing contract/authorization?
6. Can the child use another subprocessor, and how far does visibility extend?
7. When the parent is offboarded, check children still holding copies.
8. Record effective dates to reconstruct chains at the time of an incident.
9. Distinguish **shared infrastructure supplier** from actual child processor per activity.
10. Reconcile the vendor list against reality; do not treat every company in a corporate group as automatically permitted.

### Traversal pseudocode

```text
walk(relationship_ref, visited, path):
    if relationship_ref in path:
        report_cycle(path + relationship_ref)
        return
    add relationship_ref to path
    for each approved_or_observed_child:
        verify role, purpose, data categories, location, dates
        walk(child, visited, path)
    remove relationship_ref from path
```

Track **visited** and **path** properly to distinguish a graph with a valid shared child from a cycle. Pseudocode only helps detection; **it does not prove contractual relationships or that all copies are deleted**, especially when vendors do not disclose lower tiers.

## 41. Java/Spring Boot: service boundary preventing unapproved vendor egress

An integration should include a step to resolve the processing relationship before sending data out:

```java
package example.processorinventory;

public record VerifiedWorkload(
    String serviceRef,
    String tenantScopeRef,
    String approvedPurposeRef
) {}

public record TransferRequest(
    String relationshipRef,
    String sourceAssetRef,
    String requestedOperation
) {}

public record TransferDecision(
    boolean eligible,
    String policyRef,
    String reasonCode,
    String approvedFieldSetRef,
    String destinationRef
) {}
```

Illustrative service:

```java
package example.processorinventory;

public final class ProcessorTransferService {
    private final RelationshipRegistry registry;
    private final DataTransferPolicy policy;
    private final SourceProjectionService projector;
    private final AuthorizedEgressGateway egress;
    private final TransferAudit audit;

    public ProcessorTransferService(
        RelationshipRegistry registry,
        DataTransferPolicy policy,
        SourceProjectionService projector,
        AuthorizedEgressGateway egress,
        TransferAudit audit
    ) {
        this.registry = registry;
        this.policy = policy;
        this.projector = projector;
        this.egress = egress;
        this.audit = audit;
    }

    public void transfer(
        VerifiedWorkload caller,
        TransferRequest requested
    ) {
        var relationship = registry.requireActiveAndApproved(
            requested.relationshipRef()
        );

        TransferDecision decision = policy.evaluate(
            caller,
            requested.sourceAssetRef(),
            requested.requestedOperation(),
            relationship
        );

        if (!decision.eligible()) {
            audit.denied(
                relationship.relationshipRef(),
                decision.reasonCode()
            );
            throw new SecurityException("PROCESSOR_TRANSFER_DENIED");
        }

        // Server-determined projection, never taking the raw entity.
        var minimalPayload = projector.buildAuthorizedPayload(
            requested.sourceAssetRef(),
            decision.approvedFieldSetRef(),
            caller.tenantScopeRef(),
            caller.approvedPurposeRef()
        );

        // Gateway must enforce destination, TLS, account/region,
        // credentials, and no-raw logs at runtime.
        egress.sendApproved(
            decision.destinationRef(),
            minimalPayload,
            decision.policyRef()
        );

        audit.transferAttempted(
            relationship.relationshipRef(),
            decision.policyRef()
        );
    }
}
```

The interfaces `RelationshipRegistry`, `DataTransferPolicy`, `SourceProjectionService`, `AuthorizedEgressGateway`, `TransferAudit`, and the `relationship` model are illustrative, **not standalone/production-ready code**. In practice, you need:

- Trusted security context, not input-controlled tenant/purpose.
- Atomic/version-aware checks so a relationship is not suspended between decision and send.
- Data content/classification validation, size/field allowlist.
- Endpoint SSRF protections, authenticated destination, timeouts/retries/idempotency.
- No raw retry/DLQ/APM logs, response handling, and receipt semantics.
- Egress credentials scoped per service/product/account.
- Auditing of **attempted/sent/accepted/verified** states; do not treat an invocation as guaranteed delivery.
- Tracing metadata containing no raw payloads/headers/secrets.
- Tenant permissions/subject restrictions and processor-specific retention.
- Tests for token/subprocessor/region changes, cross-tenant, and fail-closed paths.

**A policy engine does not replace source data minimization; a projector does not replace egress authorization.** Both are needed.

## 42. Processor inventory in multi-tenant architectures

A SaaS platform may process data on behalf of many customers (tenants). The inventory does not necessarily need millions of duplicate records, but it must support **precise scoping**.

### Questions

- Is the vendor shared across all tenants or only certain tenants that enabled the feature?
- Which country/contract/processing purpose applies to each tenant?
- Are there tenant-specific opt-outs/subprocessor restrictions?
- Is data sent with a shared service account through a backend proxy?
- Does the vendor account/project have tenant isolation?
- Could a `tenantRef` mapping bug send tenant A's data to tenant B's account?
- Does data residency/backup differ per tenant?
- When a tenant offboards, are the right copies/recipient accounts identified?
- Does the vendor access cross-tenant aggregates for secondary analytics?
- Tests must not use real tenant data to validate mapping if synthetic data suffices.

### Conventions

Store a **relationship template** when conditions are shared, but maintain **tenant activation/exception mapping** and an authoritative source. Do not trust a client sending `tenant=US` to pick a vendor region; the backend must verify tenant/resource authorization and binding.

## 43. Incident response using the processor inventory

When an incident occurs, the inventory must immediately answer:

- Which processors/children received the affected data types?
- Data categories/subjects/tenants and source time window?
- Are there external API, CDN, broker, object/log/AI copies?
- Vendor/account/region/location/privileged access?
- Contractual notification duties and exact security contacts?
- Does the primary vs subprocessor incident scope differ?
- Which credentials/permissions need revocation?
- Which files/versions/prompts/outputs were transferred?
- Are there backups/immutable retention and legal holds?
- How can deletion/return/correction be requested and evidence obtained?

### Runbook

1. Identify incident source/asset refs and classification.
2. Query the inventory by **activity/data category/recipient/version**.
3. Verify actual egress telemetry, not just intended recipients.
4. Contain and block new transfers/permission grants.
5. Revoke/rotate keys, webhook subscriptions, and support access if needed.
6. Notify the vendor and owners per contractual/legal review.
7. Record bounded metadata; do not send full raw payloads into incident tickets.
8. Classify affected copies including logs, retry/DLQ, backups, processors.
9. Collect vendor incident facts/ACK by scope, distinguishing tentative from verified.
10. Assess data subject/regulatory notices per obligations and authority.
11. Remediate access, purposes, data fields, region, subprocessor/contract drift.
12. Reconcile per-target evidence and unresolved statuses; document limitations.
13. Run synthetic negative regression and policy drift tests.
14. Update inventory/approvals; review whether to continue or offboard the processor relationship.

If the inventory only has company names and procurement emails, incident handling will waste time hunting down accounts, API tokens, product tiers, data categories, and child recipients.

## 44. Processor inventory test matrix

| Scenario | Expected outcome |
| --- | --- |
| Vendor has no relationship yet API egress appears | ALERT + BLOCK/REVIEW |
| Vendor master APPROVED, activity not yet approved | Do not send data for new activity |
| Right product, wrong account/region | Block and investigate |
| Contract expired but connector still ACTIVE | Suspend/review per policy |
| Service sends field outside approved allowlist | Deny payload/incident review |
| Mail vendor receives identity image | Deny unnecessary transfer |
| OCR vendor receives full customer profile | Minimize/reject |
| APM vendor receives Authorization/Cookie | No-raw policy fail |
| RAG tool sends retrieved document from wrong tenant | Deny before egress |
| AI provider routes model fallback to unapproved vendor | Block fallback/trigger review |
| Vendor enables model-training secondary use | Review purpose/contract, do not auto-open |
| Processor adds new subprocessor | Change review before affected flow |
| Subprocessor list lacks version/date | Evidence gap |
| New vendor backup region appears | Transfer/residency review |
| Remote support location outside approved scope | Access/location review |
| Processor role unclear in an activity | REVIEW_REQUIRED |
| One vendor is both processor and controller in two activities | Separate relationships/assessments |
| Processor contacts child without an authorized edge | Block/review |
| Subprocessor graph has cycle A→B→A | Validation finding |
| Child receives data category outside parent scope | Block/review |
| DPA signed but wrong service tier | Contract scope fail |
| Audit report expired or wrong scope | Review, not automatically APPROVED |
| Service account uses cross-tenant wildcard | IAM control fail |
| Direct mobile SDK bypasses gateway | Discover/authorize separately |
| Webhook domain changes outside registry | Destination drift |
| Provider support session expired yet remains active | Revoke/escalate |
| Retention policy 7 days, log config 90 days | Policy drift |
| Processor returns deletion HTTP 202 | Request accepted, not all copies verified |
| Processor ACK RECEIVED while subprocessor has not processed | PENDING |
| Source object delete marker while old versions remain | Version-aware review |
| Immutable vendor backup not yet expired | CONTROLLED_PENDING_EXPIRY |
| Processor cannot enumerate internal backups | Limited visibility, not VERIFIED physical purge |
| Offboarding yet OAuth grant remains | Closure test fail |
| Offboarding yet retry job still sends data | Closure test fail |
| Legacy production copy in SaaS sandbox | Incident review |
| Vendor security attestation yet customer config wrong | Runtime test fail |
| Egress scanner cannot read encrypted payload | UNKNOWN field-content coverage |
| DLP detector misses OCR PII | Do not downgrade classification by default |
| SQL query JOINs only on caseRef omitting tenant | Cross-tenant risk |
| Contract approves update yet prod policy unchanged | Drift/reconciliation |
| Unregistered CI plugin sends code/data | Shadow processor finding |
| Synthetic canary test does not leak in scoped endpoints | PASS only within scope |
| Verifier lacks IAM to read object versions | UNKNOWN, not PASS |
| Inventory record deleted upon offboarding | Audit/lineage history test fail |
| Relationship lacks owner/review date | Incomplete inventory |
| Auto-renewal treated as new privacy approval | Review current scope/changes |
| Vendor responds active deleted while backups remain | Do not report all copies deleted |

### Test design

- Include **positive tests** for approved field flows, approved services, effective contracts, and valid recipients.
- Include **negative tests** for unknown providers, extra fields, wrong regions, cross-tenant, revoked credentials, expiry, child scope.
- Test **state transitions** onboarding→active→change→suspended→offboard.
- Test **runtime behavior** on synthetic resources; never send real PII to "test."
- Test **delayed/duplicate events**, source revisions/tombstones, retry/DLQ.
- Test **readback/visibility limitations** and missing evidence.
- Store test run/ref/time/policy version, not just `passed=true`.

## 45. Synthetic canary for third-party processing paths

A synthetic canary for testing:

```json
{
  "assetRef": "DOC-TEST-104",
  "tenantRef": "TENANT-TEST-A",
  "purposeRef": "CASE_VERIFICATION",
  "classificationRef": "RESTRICTED_TEST",
  "fakeContact": "processor-canary@example.test",
  "fakeDocumentText": "SYNTHETIC_PROCESSOR_CANARY_9K4",
  "fakeSecret": "FAKE_PROCESSOR_TOKEN_9K4",
  "sourceRevision": 11
}
```

### Assertions

```text
GIVEN a test source classified RESTRICTED_TEST
 AND approved processor relationship REL-OCR-TEST-104
WHEN the approved field projection is transferred
THEN recipient receives only allowed test fields
 AND egress metadata links relationshipRef/policyVersion
 AND no raw secrets are logged

GIVEN an unregistered processor endpoint
WHEN a service attempts an outbound request
THEN transfer is blocked/reviewed
 AND decision metadata is audited without raw payload

GIVEN a processor has a new unapproved subprocessor
WHEN change notice is received
THEN affected transfer scope is reviewed
 AND inventory does not mark new child APPROVED automatically

GIVEN processor activity is EMAIL_DELIVERY
WHEN payload contains fake identity document body
THEN field-to-purpose policy denies extra category

GIVEN a revoked integration token remains configured
WHEN test calls after offboarding run
THEN outgoing requests fail in scoped test environment
 AND active access state is reconciled

GIVEN source revision 11 was deleted at revision 12
WHEN old event is replayed through test broker
THEN stale event cannot re-create derived data
 AND processor lifecycle state is rechecked

GIVEN vendor receipt says REQUEST_RECEIVED
WHEN deletion report is produced
THEN pending subprocessor/backup targets remain PENDING/UNKNOWN
 AND all_copies_deleted remains false
```

**Do not put production secrets or real records into a canary.** Not seeing a canary in one vendor log does not prove data has been deleted in all internal backups; record **test principal, endpoints, contract/policy versions, observed sinks, and visibility limits**.

## 46. Audit evidence for inventory lifecycle

An illustrative event:

```json
{
  "eventType": "processor_relationship_decision",
  "eventRef": "AUDIT-PROC-DEMO-104",
  "relationshipRef": "REL-OCR-DEMO-104",
  "serviceRef": "SERVICE-OCR-DEMO",
  "activityRef": "ACT-CASE-VERIFICATION",
  "policyRef": "PROCESSOR-INVENTORY-V1",
  "reviewRef": "REVIEW-DEMO-104",
  "actorRef": "REVIEWER-DEMO-04",
  "decision": "REVIEW_REQUIRED",
  "reasonCode": "SUBPROCESSOR_LOCATION_UNKNOWN",
  "executionState": "TRANSFER_NOT_PERMITTED",
  "effectiveAt": "2026-11-30T11:00:00+07:00"
}
```

### Separate four types of evidence

1. **Governance decision:** how role/purpose/approval was approved.
2. **Technical configuration:** how IAM/egress/region/log/retention was configured.
3. **Execution observation:** what data was allowed out and where transfers were observed.
4. **Target verification:** what evidence exists from processor/subprocessor regarding state/deletion/return.

A contract screenshot does not prove SaaS settings are correct. A `200` API call does not prove lawful processing authority. A `zero transfers` dashboard does not prove the vendor no longer holds historical copies.

### Protecting the inventory itself

Audits contain refs tied to data subjects, tenants, incidents/cases, contracts, and privileges. Apply separate access controls, access auditing, retention, backup, and a no-raw-body policy; do not put credentials or raw customer data into records for "easy investigation."

## 47. Metrics/KPIs for processor inventory

| Metric | Governance question |
| --- | --- |
| `processor_relationship_coverage` | How many activities have a complete relationship record? |
| `observed_unregistered_egress` | How many processing paths are not yet approved? |
| `field_purpose_mapping_coverage` | How many data fields have a purpose and recipient? |
| `data_classification_coverage` | Do all outbound flows have classification? |
| `role_assessment_pending` | Which activities lack a legal/functional role determination? |
| `active_without_approval_ref` | Are there active flows without authoritative approval? |
| `dpa_contract_expiry_backlog` | Contracts nearing/past expiry without review? |
| `risk_review_overdue` | High-risk processors not yet reassessed? |
| `subprocessor_review_coverage` | Do child services have scope/date and owner? |
| `new_subprocessor_notices_pending` | Changes not yet decided? |
| `unapproved_region_access` | Transfers/support access outside approved locations? |
| `account_config_policy_drift` | Actual SaaS/cloud settings deviating from approved? |
| `over_collected_fields_to_processors` | Fields sent outside purpose? |
| `excessive_vendor_privileges` | Keys/service accounts over-privileged? |
| `raw_data_in_vendor_telemetry` | Logs/traces containing unnecessary PII? |
| `processor_secondary_use_findings` | Model training/analytics outside purpose? |
| `retention_mismatch_cases` | Actual retention longer than approved? |
| `offboarded_active_credentials` | Grants still active after termination? |
| `processor_deletion_ack_pending` | Targets unconfirmed? |
| `subprocessor_unknown_copy_targets` | Number/location of copies unknown? |
| `backup_restore_reconciliation_failures` | Data resurrected after restore? |
| `synthetic_canary_leak_findings` | Improper transfers within tested scope? |
| `evidence_expiry_overdue` | Assessments/attestations too old? |
| `incident_affected_processor_resolution_time` | How fast can affected recipients be looked up? |

### How to measure without creating new risks?

- Aggregate by opaque relationship refs/category; do not emit raw PII onto dashboards.
- Do not use `customerEmail` as a metrics label.
- Define **denominator** and coverage: observed cloud resources or the entire organization?
- Record last verified time and confidence/source of evidence.
- Do not treat zero findings as zero risk if vendor logs, direct SDKs, or backups are unmonitored.
- Store owner and deadline for `UNKNOWN/PENDING` so action is taken.

## 48. Managing evidence over time and contract changes

A supplier approved last year may experience:

- DPA version/terms changes.
- Service tier adding an "AI assist" feature.
- Support access moving countries.
- New retention defaults enabled.
- Old data processor replaced by a subsidiary.
- Subprocessor A1 replaced by A2.
- Account admin enabling log exports.
- Customer opening a new module sending different fields.
- Security report out of scope/no longer current.
- Use case data owner changing teams.
- Workload credentials granted more broadly.

### Versioning principle

Each record has:

```text
relationship_ref
policy_version
approved_scope_ref
effective_from
effective_until
approval_ref
contract_version_ref
data_fields_version
subprocessor_list_version
last_actual_verification
review_trigger_or_next_review_at
```

**Immutable history** or a change log is required to answer "on date T, which data was the system permitted to send to which endpoint?" Do not overwrite old fields such that audits lose the trail; nor retain raw payloads indefinitely just to build history.

## 49. Common design mistakes

1. **Vendor approved treated as all products/activities approved**, lacking scope.
2. **Vendor legal entity recorded instead of processor relationship**, lacking data flow.
3. **Calling every recipient a processor**, skipping independent controller/joint role review.
4. **Trusting DPA labels instead of actual operations**, resulting in wrong role.
5. **Inventorying only vendors with procurement contracts**, missing shadow SaaS.
6. **Not inventorying subprocessors**, losing downstream processing visibility.
7. **Subprocessor list without version/date**, unable to track changes.
8. **All subprocessors approved by default**, ignoring data/location.
9. **Omitting remote support access locations**, overstating residency claims.
10. **Omitting backups/DR copies**, resulting in wrong retention.
11. **A single "EU region" row representing all processing**, omitting support/failover.
12. **DPA signed meaning all data transfers allowed**, lacking purpose/field scope.
13. **Security certificate treated as sufficient for all customer configs**, skipping runtime.
14. **Not distinguishing approved contract from active integration**, skipping egress checks.
15. **Adding API fields without updating inventory**, causing over-sharing.
16. **Sending full customer profile to email vendor**, exceeding purpose.
17. **Putting Authorization/Cookie into APM**, leaking credentials.
18. **Hashing email and calling it anonymous**, ignoring linkability.
19. **Listing only raw DBs, ignoring OCR/RAG/AI artifacts**, missing derived data.
20. **One vendor API key shared across tenants without scoping**, causing cross-tenant exposure.
21. **Letting mobile SDKs call vendors bypassing controlled egress**, creating invisible flows.
22. **Not logging policy revision, only ALLOW decision**, making reconstruction hard.
23. **Trusting client-entered vendor portal status fields**, lacking authority.
24. **Approval ref submitted by requester**, without checking signatures/roles.
25. **Putting raw data into the inventory as evidence**, turning the inventory into a PII lake.
26. **Not distinguishing request sent from delivered**, overclaiming in audits.
27. **Processor ACK RECEIVED treated as deletion verified**, which is insufficient.
28. **Offboarding only deletes internal API key**, leaving vendor data/subprocessors.
29. **Deleting inventory record right after termination**, losing lineage.
30. **Business purpose ended yet vendor retention remains long**, unreconciled.
31. **Immutable vendor backup reported as all purged**, inaccurate reporting.
32. **Backup restore resurrecting deleted records**, lacking a ledger.
33. **No owner for UNKNOWN targets**, leaving cases hanging.
34. **Incident report only looking up vendor names**, missing actual accounts/regions.
35. **No egress logs today meaning no data remains**, ignoring historical copies.
36. **DLP no-match assumed to mean no PII**, ignoring images/JSON/rare linkage.
37. **SaaS AI "zero retention" assumed for all endpoints**, unverified per product/tier.
38. **AI training setting changes without triggering review**, causing secondary use.
39. **Vendor retries/DLQ/logs outside inventory**, unknown copies.
40. **One policy for all clouds/emails/OCR/CRM**, ignoring use-case differences.
41. **Not governing support admin roles**, enabling privilege bypass.
42. **Not testing contracts with production-like synthetic assets**, false assurance.
43. **Using raw production data as canary**, creating new risk.
44. **Testing only happy paths**, missing wrong region, child scope, stale account.
45. **Tracking only supplier invoices**, missing free-tier SaaS.
46. **No change notifications/periodic review**, leading to stale inventory.
47. **Schema drift automatically updating approved scope**, bypassing review.
48. **Not managing tenant-specific restrictions**, one grant opening everything.
49. **Auditing raw request bodies to prove field allowlists**, a contradiction.
50. **Declaring vendor compliant because inventory cells are full**, without runtime evidence.

## 50. Comprehensive practical exercise: verification platform inventory

A simulated platform has the following processing relationships:

- **A — Business application:** dossier checks, account management, case status.
- **B — Managed DB/cloud platform:** production database, replication, backups.
- **C — Object storage/CDN:** identity images, URLs, caches, and versions.
- **D — OCR SaaS:** temporary image processing, extracted text.
- **E — OCR subprocessors:** managed storage and human review.
- **F — Email/SMS service:** sending status notifications.
- **G — CRM/support SaaS:** tickets, screenshots, attachments.
- **H — APM/telemetry service:** route/error metrics, traces.
- **I — AI/LLM processor:** ticket classification and summarization.
- **J — Model subprocessor/annotator:** inference logs, evaluation artifacts.
- **K — Analytics/BI warehouse:** events, derived features, exports.
- **L — Kafka/CDC/broker:** status events, retries/DLQ.
- **M — Backup/DR provider:** encrypted snapshots and test restores.
- **N — External partner:** receives `verificationStatus` only per purpose.
- **O — Governance:** data owner, approved purpose, classification, contracts/DPA, transfer reviews.
- **P — Inventory/egress gateway:** relationships, field allowlists, IAM, observations.
- **Q — Deletion ledger/incident evidence:** source revisions and copy target state.
- **R — Dev/test SaaS sandbox:** intended for synthetic data only.

### Developments

1. Procurement approved OCR vendor D without creating a data-flow inventory.
2. App A sends D the full customer profile + identity image instead of only the file needing OCR.
3. D uses storage E in another region; subprocessor notice was sent but not yet reviewed.
4. F only needs email/status but receives identity number via a common event payload.
5. CRM G had an auto AI summary feature enabled, adding a data route to I.
6. APM H has a debug flag logging full HTTP headers/SQL parameters.
7. Vendor I's policy for one endpoint has different retention than the endpoint the team thought it was using.
8. J is a model evaluation subprocessor not yet on the approved list.
9. Analytics K CSV export has quasi-identifiers yet is called anonymous.
10. L retains full before/after CDC payloads in the DLQ.
11. Object storage C has old versions/metadata and CDN caches.
12. Immutable backup M retains source data marked deleted in primary.
13. Partner N status webhook uses a new URL missing from the destination registry.
14. Test team R copies 100 real tickets to test an AI model.
15. Governance O receives a deletion request regarding case C104 and must identify all affected processors.
16. P marks D/F/I all as `APPROVED` without purpose/field scope.
17. Team discovers G's API keys remain active after contract termination.
18. Security says "all vendors' DPAs are signed, consider it done."

### Learner tasks

1. Identify legal entities/services and role assessments per activity; distinguish controller/processor/subprocessor/independent controller where needed.
2. Design a relationship inventory by **processor × service × purpose × data flow** for B–N.
3. Build a field-to-purpose matrix for D, F, H, I, N.
4. Label sensitive/derived/operational metadata across A–R.
5. Draw the subprocessor graph for D/E and I/J, attaching region/country/support access.
6. Assess contracts/DPA, transfer, retention, and actual settings per product/tier.
7. Design an onboarding gate for new vendors and change review when enabling CRM AI.
8. Propose IAM/API/gateway controls to avoid sending full profiles.
9. Design source revision, lineage, and inventory for OCR/RAG/backup copies.
10. Write policy YAML/required field lists and approval states.
11. Design reconciliation between approved vendor registry and actual egress.
12. Create a deletion manifest for case C104; distinguish active, backup, subprocessor, and unverified.
13. Handle G's offboarding and revocation of API keys/recipient copies.
14. Resolve R's dev/test raw copy under prohibition/incident policy.
15. Write 3 positive, at least 12 negative tests, and 1 synthetic canary.
16. Write a report with `VERIFIED/PENDING/UNKNOWN` per target, without overclaiming.

### Reference solution guide

| Relationship/incident | Measure | Why |
| --- | --- | --- |
| D OCR missing inventory | Register activity/role/fields/purpose/account/region | Vendor master is insufficient |
| D receives full profile | Server projection with only actually needed fields/files | Field minimization |
| E subprocessor new region | Review change, transfer/legal/security scope | Not automatically APPROVED |
| F receives identity number | Separate narrow notification event | This PII is unnecessary |
| G enables AI summary | Review new activity, I/J recipients, and terms | Feature creates a new data flow |
| H logs Authorization/SQL | Source-side no-raw telemetry, incident assessment | Logs are copies |
| I endpoint retention differs | Check actual endpoint/tier/account settings | Vendor-wide claim is wrong |
| J unregistered | Subprocessor relation review and block unknown path | Chain inventory |
| K dataset "anonymous" | Re-identification, group/recipient review | Quasi-identifiers remain |
| L full CDC DLQ | Restrict, purpose-specific events/retention | Hidden copy |
| C versions/CDN | Version/copy inventory + targeted verification | Current delete is insufficient |
| M immutable backup | Pending expiry + restore ledger gate | Do not claim all purged |
| N new webhook endpoint | Destination allowlist/change review | Recipient boundary |
| R copies real tickets | Block, contain, synthetic fixtures | Prod-to-test prohibited |
| G keys remain | Revoke grants, offboard manifest | Contract end does not auto-revoke |
| P broad APPROVED labels | Effective processing relationships/field scopes | Scoped approval needed |
| O deletion C104 | Resolve A→all recipient/derived targets | Lineage is required |

### Three positive tests

1. OCR service D receives an approved synthetic document within scope, without full customer profile; egress carries matching `relationshipRef/policyVersion`.
2. Email vendor F receives exact minimal notification data and delivers to a test sink, with no identity document or access tokens seen.
3. A fully onboarded relationship passes the gate with metadata evidence, while all events/retention per contract are recorded.

### Twelve negative tests

1. API sends data to an unregistered vendor.
2. D sends excess email/phone outside the field allowlist.
3. D sends data to unreviewed subprocessor E.
4. Vendor uses a different region/endpoint than approved.
5. F receives raw OCR.
6. H logs Authorization/Cookie.
7. G enables AI summary without I/J approval.
8. I uses an endpoint with training/retention settings outside approved scope.
9. R uses production tickets in SaaS sandbox.
10. N webhook sends status to an unapproved URL.
11. Cross-tenant service account sends tenant B's case under tenant A scope.
12. Approval expired yet API key still works.
13. Offboarded processor still receives retries/DLQ.
14. Vendor ACK `REQUEST_RECEIVED` yet report records `ALL_COPIES_DELETED`.
15. Backup restore re-indexes a tombstoned source.
16. Subprocessor graph has a cycle or a child without a processing role.
17. IAM verifier lacks permission to observe old versions yet records PASS.
18. Old contract/DPA used for a new unreviewed service.

### Synthetic canary and restore

Fixture: `SYNTHETIC_PROCESSOR_CANARY_9K4` with `TENANT-TEST-A`, source revision 11, fake data types, and test-only accounts.

- Only **test-approved** processors/flows receive the canary.
- Must not appear in production user inboxes, unapproved external SaaS, raw APM logs, or shadow endpoints.
- With source tombstone revision 12, CDC/backup restore must not re-create authorized serving in indexes/processors.
- Evidence records processor relationship, destinations, test time, and scope; unobservable areas remain `UNKNOWN`.

### Simulated report

```text
Processor inventory policy: PROCESSOR-INVENTORY-V1
Coverage: OCR, notification, observability, AI, analytics,
          webhook, backup and listed subprocessors.

VERIFIED within tested scope:
- Minimal OCR field projection for synthetic case.
- Notification event excludes identity document.
- Unauthorized endpoint egress denied by gateway.

PENDING / LIMITED VISIBILITY:
- Vendor OCR subprocessor region change approval.
- AI model/evaluation downstream chain and retention.
- Historical APM raw header payloads.
- Kafka DLQ and analytics exports with PII linkage.
- CDN, object versions and immutable backups.
- SaaS processor deletion/return acknowledgments.
- Legacy access keys after offboarding.
- Locations not observed through current telemetry.

Overall: PROCESSOR_INVENTORY_RECONCILING.
No basis to claim ALL_PROCESSORS_APPROVED or
ALL_COPIES_DELETED.
```

This is an **illustrative result**, not a verified audit report of a real system.

## 51. Self-check questions

1. Is having a signed DPA for a vendor enough to know every purpose, field, and region is approved?
2. Can one vendor be a processor in activity A and an independent controller in activity B?
3. Does the procurement supplier list automatically include shadow SaaS and internal egress?
4. Should the processor inventory be organized by service/account/activity rather than only legal entity?
5. Can a CDN/observability provider be a recipient/processor of data even if it only stores metadata?
6. Does hashing email automatically allow sharing data without an inventory?
7. Can a new subprocessor require review even if the parent is already approved?
8. Does the region of data at rest sufficiently describe remote support/failover access?
9. Does a security certificate automatically confirm every service/account configuration?
10. Does a field-to-purpose matrix help identify data the vendor does not need?
11. Should unknown actual egress be auto-allowed because the data category is undetermined?
12. Does a processor ACK `REQUEST_RECEIVED` prove all backups/subprocessors have deleted the data?
13. Could an HTTP status 202 mean only acceptance, not deletion completion?
14. Is offboarding by simply deleting the vendor row in a spreadsheet sufficient?
15. When offboarding, must keys, subscriptions, and derived copies be handled?
16. Does deleting a row in the source DB automatically delete OCR/RAG/processor versions?
17. Does an AI provider "no training" claim need verification for the exact endpoint/tier/contract?
18. Can a vendor use subprocessors for logs/support outside the primary store?
19. Does a data processor inventory need versions and effective dates?
20. Can audit refs and relationship metadata be sensitive?
21. Can an "approved-but-inactive" data flow differ from "active-but-unregistered"?
22. Does a vendor not appearing in today's egress dashboard guarantee it holds no old copies?
23. When verifying deletion, should there be per-target scopes, methods, and visibility limitations?
24. Does a synthetic canary not appearing in one sink prove all subprocessor backups are safe?
25. Can a script scanning cloud roles automatically infer the exact legal role of a processor?
26. Does a connection to a vendor with the right name but a different account/region require review?
27. Does a cloud `GetObject` permission automatically grant tenant-level business authorization?
28. Does a system with many approved vendors but no field inventory achieve good minimization?
29. Should derived features, embeddings, and OCR outputs be classified as data requiring inventory?
30. Does completing Markdown writing/readback mean content QA and publishing are done?

**Answers:** Questions 1, 3, 6, 8, 9, 11, 12, 14, 16, 22, 24, 25, 27, 28, and 30 are **no**. Questions 2, 4, 5, 7, 10, 13, 15, 17–21, 23, 26, and 29 are **yes**.

Explain using **purpose, trust boundary, classification, field set, legal role, actual service/account config, recipients, copy lineage, retention, and scoped evidence**, rather than relying solely on provider name or checkbox status.

## Quick glossary

| Term | Meaning in this lesson |
| --- | --- |
| **Processor inventory** | Data processing catalog by legal entity, service, activity, and flow |
| **Controller** | Party determining purposes and essential means of processing within scope |
| **Processor** | Party processing on behalf of/under valid instructions in the corresponding activity |
| **Subprocessor** | Party engaged by a processor for further processing within scope |
| **Independent controller** | Party determining its own purpose in that activity |
| **DPA** | Data processing agreement document per applicable requirements |
| **Processing activity** | Processing activity bound to a purpose and data source |
| **Field-to-purpose mapping** | Mapping each field to the task and recipient that actually need it |
| **Approved scope** | Approved service/account/data/recipient/region/time |
| **Egress** | Data flow exiting a boundary toward a recipient |
| **Subprocessor graph** | Edges indicating the downstream processing chain |
| **Data lineage** | Relationship between source, transformation, and derived/copy targets |
| **Due diligence** | Assessment of risks/controls/contracts and evidence |
| **Offboarding** | Terminating transfers, permissions, and processing of received data |
| **Processor ACK** | Vendor acknowledgment; must distinguish received/completed |
| **Restore gate** | Blocking serving after restore until current policies and deletion ledger are applied |
| **Scoped evidence** | Evidence with explicit target, timestamp, and method |

## Key takeaways

**A data processor inventory is not a vendor directory; it is a control system for data-processing relationships per activity and data flow.** For each recipient, you must identify **actual role, legal entity, service/account, processing purpose, data/subject/classification/field set, source, destination, permissions, region/support access, subprocessors, contract/DPA, retention, backup, deletion, and owner**. A DPA or security certificate is important evidence, but **does not replace checking actual API payloads, IAM, egress, SaaS settings, and copy lineage**. A processor approved for email delivery is not automatically permitted to receive identity document images; a model endpoint allowed for inference is not automatically permitted to train on data; a storage region does not fully reveal remote support and failover. The inventory must be updated upon **onboarding, feature enablement, adding fields/recipients/subprocessors, location changes, incidents, contract expiry, and offboarding**. Bind the registry to **field allowlists, service identities, destination gates, monitoring, and synthetic negative tests**, while distinguishing **APPROVED** from **observed active**. When correction/deletion/return is needed, use the **source/recipient copy graph and manifest**, tracking `REQUESTED/ACK/COMPLETED/VERIFIED/PENDING/UNKNOWN` per target, including backups/old versions; a single vendor response does not prove all copies are gone. The ultimate goal is to **share only necessary data with the exact authorized party for the right purpose, duration, and scope, while knowing clearly who is accountable when data is forwarded, changed, or must be recalled**.
