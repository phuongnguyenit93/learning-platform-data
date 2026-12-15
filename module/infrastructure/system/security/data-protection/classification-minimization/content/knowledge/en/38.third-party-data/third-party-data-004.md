# Processor access

## Learning objectives

After this lesson, learners will be able to:

- Explain **Processor access** — the permissions of a data processor to access, process, and use data — in relation to controllers, subprocessors, SaaS vendors, support personnel, and workloads/service accounts; distinguish technical permissions, processing instructions, business purposes, and obligations under applicable contracts/regulations.
- Analyze the paths through which a processor can reach **raw data, masked attributes, exports, APIs, backups, logs, support tickets, metadata, keys, AI/analytics systems, and copies at subcontractors**.
- Design permissions following the **minimum necessary** principle at the level of actor, tenant/subject, asset/row/field, action, purpose, location, recipient, time, and approval conditions.
- Build a model of **identity federation, workload identity, OAuth scopes, RBAC/ABAC, JIT/PAM, break-glass, support sessions, and zero-standing-access** with multi-layered enforcement.
- Understand why having only a **DPA, NDA, encryption, TLS, tenant isolation, or a "read-only" role** is insufficient to guarantee that a processor executes only authorized instructions and does not create ungoverned copies.
- Author a **processor access matrix, access request, authorization policy, register of subprocessors, access audit, and evidence records** without writing raw PII/secrets into logs.
- Illustrate in **Java/Spring Boot, SQL, JSON, YAML, and Mermaid** how to verify actor/service, processor approval, purpose, tenant scope, and field allowlist before retrieving/transferring data.
- Organize the lifecycle of permissions and copies: **onboarding, change review, periodic re-certification, access revocation, offboarding, retention, deletion, correction, backup/restore, and incident response**.
- Identify risks in **remote support, support impersonation, privileged accounts, API tokens, external BI, AI training/inference, onward transfers, cross-border access, and vendor-managed telemetry**.
- Design **synthetic negative tests, a threat model, a case study, a testing matrix, and a checklist** to verify actual processor permissions, while accurately reporting scope and unverified items.

## 1. What is Processor access?

**Processor access** is the scope within which a **data processor** is permitted or technically able to access and manipulate data while performing services for another organization. This access can include:

- **Human access:** vendor support personnel logging into consoles, investigating tickets, viewing database query results, downloading files, or sharing remote screens.
- **Machine access:** SaaS connectors, agents, webhooks, workload identities, API tokens, or event subscribers reading data through the system.
- **Administrative access:** vendor operators managing backups, storage, KMS, support impersonation, or incident restores.
- **Indirect access:** telemetry/logs, metrics labels, search indexes, AI context, caches, object versions, subprocessors, or test copies.
- **Privileged emergency access:** break-glass during production incidents, key recovery, or disaster recovery.

A processor tasked with **sending delivery notifications** may need the shipment reference, recipient contact details, and delivery address within the scope of orders currently being handled. That **does not implicitly permit** downloading all customer data, retaining copies indefinitely, using data as a training dataset, or granting access to every vendor employee.

Within **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, Processor access must be designed based on **data inventory, classification/labels, purpose limitation, sharing minimization, masking, access controls, retention, deletion, log protection, copies, and test data**. Every grant given to a processor can create a new data-sharing pathway, not just an entry in an IAM list.

> **Principle:** A processor should only be **granted necessary technical permissions** and **instructed to process strictly within the approved scope**. You must verify both **effective access**, **actual observed behavior**, generated copies, and processing obligations — never treating role names or contract clauses as the sole proof.

### 1.1. Four layers must be distinguished

| Layer | Question | Example |
|---|---|---|
| **Business purpose** | Why is the data needed? | Deliver a shipment, support a ticket issue |
| **Documented instruction/permission** | What is the processor instructed to do under applicable agreements/law? | Process contact details only for delivery |
| **Technical entitlement** | What can the identity on the system actually do? | API token has `orders:read` across all tenants |
| **Observed behavior/evidence** | What has the processor viewed/read/copied/deleted? | Audit requests, export receipts, log retention |

These four layers must be **reconciled**. If the business purpose is narrow but the OAuth token grants `read_all_customer_records`, effective access is broader than needed even if the processor promises not to use it.

### 1.2. Processor access is not just "logging in from outside"

A managed database vendor may need to run backups within its infrastructure without vendor staff directly viewing raw records; conversely, a support agent in another country might receive **view/screen access** to data residing in the source region. Both require analyzing **the nature of the access, processing, and responsibility boundaries** rather than merely checking whether a file was downloaded.

### 1.3. Why manage each processor individually?

Different vendors serve different purposes and carry different impacts:
- Carriers receive only contact details for assigned shipments.
- Payment processors handle transaction details along approved flows.
- Analytics processors receive **aggregated KPIs** instead of raw CRM data whenever possible.
- Support SaaS platforms receive case metadata and minimized text.
- Infrastructure/backup processors hold recovery copies with segregated read permissions.
- AI providers process approved prompts/context, requiring review of prompt retention and model reuse.
- Managed observability platforms should receive only **safe telemetry**, not raw tokens/PII.

Do not create a generic `third_party_admin` role shared across all vendors.

## 2. Controller, processor, subprocessor, and other recipients

### 2.1. Legal roles and technical roles differ

In certain regulatory frameworks (for example, GDPR terminology), the **controller** determines the essential purposes and means of processing; the **processor** processes data on behalf of the controller within the agreed scope; a **subprocessor** is an entity engaged by the processor to perform part of the processing under appropriate conditions.

However:
- Role assignment and obligations **depend on the specific law, contract, and processing activity**.
- A vendor may act as a processor in use case A while holding a different role in use case B.
- "Third party" in everyday language does not automatically equate legally to "processor."
- A partner may be an independent controller, joint controller, or another recipient category, requiring separate evaluation.
- Someone holding cloud admin permissions is not necessarily the legal processor entity under every statute.

This lesson uses the term **processor** under the processor-relationship model because the direct topic is *Processor access*; never conclude a vendor's legal status solely from a product label.

### 2.2. Examples of role assessment per activity

| Scenario | Role assessment question | Consequence for access |
|---|---|---|
| Cloud storage storing objects per customer configuration | Who determines purpose and data types? | Access at service/control plane, support/backup scope |
| Carrier processing shipments under delivery assignment | How far do the carrier's purposes and autonomy extend? | Purpose-specific delivery DTO, retention |
| Payment service running fraud prevention under its own policies | Does it have independent purposes/obligations? | Do not assume everything is "on behalf of" processing |
| BI SaaS processing reports for customers | Is there any usage beyond reporting? | Query/extract scope, subprocessors, logs |
| AI vendor generating text from prompts | Are training/abuse logging/product improvement independent? | Segregate input/output flows and detailed terms |
| Vendor support reading cases via console | What is the processing role, remote access, and which staff? | JIT/case-bound sessions and audit |

**Do not infer from this table that every scenario has a fixed legal role.** Data protection/legal owners must verify roles per use case and applicable regulation.

### 2.3. Instruction boundary

A processor can receive instructions in many forms: contract/DPA, service configuration, API calls, or change requests. It is essential to distinguish:
- **Authoritative instructions** within scope.
- Unvalidated **user-controlled request parameters**.
- **Vendor self-initiated additional processing** or onward transfers.
- **Independent legal obligations** that the vendor may be required to fulfill under specific circumstances.

Never let a client-supplied API field like `purpose=approved` act as proof of controller authorization.

### 2.4. Subprocessors and onward transfers

If Processor B transfers part of the data to Subprocessor C, you need to know **who is granted access, which data categories, processing location, purpose, retention, approval/notification conditions, and evidence**. Approving B does not automatically approve all future C and D entities.

### 2.5. Data owner, privacy/legal, security, and platform

Responsibilities can be separated:
- **Business/data owner:** purpose, required data, recipient.
- **Privacy/legal:** legal roles and obligations/conditions, DPA/cross-border review.
- **Security/IAM:** controls and access risk.
- **Platform:** technical implementation, logs, retention, backup/DR.
- **Vendor manager/procurement:** vendor/subprocessor register, service changes.
- **Incident response:** containment and notifications per policy.

Never let a single approver independently determine business need, legal permission, IAM configuration, and self-grant privileged access without independent oversight.

## 3. Processor access is a graph of data and permissions

### 3.1. Commonly overlooked boundaries

```mermaid
flowchart TD
    A[(Controller-owned classified data)] --> B[Application/API access gateway]
    B --> C[Processor workload identity]
    C --> D[Vendor primary service]
    D --> E[Vendor support and admin plane]
    D --> F[Vendor logs and monitoring]
    D --> G[Vendor backups / restore]
    D --> H[Authorized subprocessor]
    H --> I[Subprocessor copies and support]
    J[Controller policy and purpose registry] -.-> B
    K[Contract / provider / region review] -.-> D
    L[Audit / lifecycle / deletion evidence] -.-> C
    L -.-> G
    L -.-> H
```

The arrow into the vendor primary service is usually clear, yet permissions in **support, logs, backups, and subprocessors** may differ from what a dashboard setting showing `region = A` suggests.

### 3.2. Data asset -> access -> copy

An access grant enables:
- Reading an object via API.
- Serializing into a message/file.
- Caching responses on the vendor side.
- Searching/indexing or enriching.
- Debugging/logging payloads.
- Backing up/restoring.
- Querying through a support UI.
- Forwarding to a subprocessor.
- Returning derived outputs to the controller.

Each step can create a **new data asset** with different classification/owner/retention/permissions. Stopping new API calls does not automatically delete copies already created.

### 3.3. Human and machine access paths

| Access path | Identity | Risks to examine |
|---|---|---|
| API-to-API | Service principal/workload identity | Overly broad scopes, leaked secrets |
| Webhook | Signed event/service endpoint | Forged/replayed/wrong recipient |
| Batch SFTP/file | Managed identity/key | Full data exports, orphan files |
| Vendor support portal | Human SSO/JIT role | Impersonation, screen access |
| Remote desktop/session | Support technician/case | Clipboard/download/screenshot |
| DB read replica | SQL/cloud role | RLS/tenant bypass and raw tables |
| Cloud snapshot restore | Resource/IAM+KMS | Full plaintext access, app bypass |
| Managed telemetry | Agent/subprocessor identity | Logs containing PII/tokens |
| AI inference | Model endpoint/service identity | Prompts, embeddings, retention |
| Backup/DR | Restore/key operator | Old permissions/deleted data |
| Helpdesk ticket | Vendor/support personnel | Attachments, onward sharing |

### 3.4. There is no single "processor access" entry in IAM

A vendor may hold:
- An OAuth grant for an application.
- Personal support accounts.
- Cross-account IAM roles.
- KMS decrypt grants.
- Database connectors.
- Object store signed links.
- Support impersonation features.
- Backup admin roles.

Revoking one token while missing other grants results in **incomplete offboarding**.

## 4. Data inventory, classification, and processor access matrix

### 4.1. Data inventory must be granular enough for permissions

At a minimum:
- Asset/table/object/data product and schema version.
- Data categories/sensitivity, direct/quasi identifiers, secrets.
- Owner and purpose.
- Subject/tenant boundaries.
- Processing location/region.
- Processor/subprocessor/recipient IDs.
- Access actions and trust boundaries.
- Encryption/key and logging scope.
- Retention/hold/deletion/correction policies.
- Copy lineage and evidence status.

You do not need to send a vendor an inventory containing a **raw customer list** just to assess scope.

### 4.2. Purpose-based access matrix

| Processor purpose | Permitted | Unnecessary / disallowed in illustrative policy |
|---|---|---|
| Carrier delivering a shipment | Shipment ref, recipient contact/address for that order | Payment details, full order history, all-customer exports |
| Email service sending transactional mail | Recipient address, template ID, approved personalization | Full CRM, secrets, unrelated notes |
| Payment integration | Contract-scoped transaction/payment references | Raw support notes, unrelated delivery addresses |
| Weekly logistics analytics | Reviewed week, region group, counts, ratios | Unneeded raw phone/address/order-level data |
| Customer support vendor | Case ID, minimal case fields with ticket approval | Bulk database exports, unassigned tenants |
| Observability SaaS | Safe event types, bounded metadata, error codes | Passwords, tokens, full request/response bodies |
| Backup service | Encrypted scoped recovery snapshot | Arbitrary plaintext downloads and onward BI reuse |
| AI support inference | Minimized authorized context | Unrestricted CRM, credentials, out-of-scope training reuse |
| Security scanning vendor | Approved artifact/finding metadata | Raw matches when unnecessary, secrets in alerts |
| Development/testing vendor | Synthetic fixtures per use case | Production dumps by default |

These are **illustrative controls**; actual contracts, requirements, and applicable laws must be checked. Legitimate use cases may require different fields; every expansion requires review.

### 4.3. Field minimization before vendor receipt

Create DTOs/projections **at a controller-owned boundary** rather than sending `OrderEntity` containing all fields and asking the vendor to "ignore" extra ones. If a carrier only needs delivery contact details, build `CarrierDeliveryRequest` containing only approved fields for the **assigned shipment**.

### 4.4. Quasi-identifiers and derived data

Removing email/phone is insufficient if an event still retains exact timestamps, locations, rare statuses, or joinable order references. Classify **output datasets by recipient and linkability**, rather than automatically tagging them `ANONYMOUS` simply because they were pseudonymized.

### 4.5. Purpose data contract

A policy for delivery does not automatically grant permission to use the data for analytics, AI product improvement, or fraud modeling. A **purpose change** is a change event requiring authoritative review even when using the same processor.

### 4.6. Unknown data class

If a connector encounters a new field such as `medical_note` or an asset whose source classification is undetermined, default to **deny/review** rather than forwarding everything to the vendor. If policy does not know a field, permission cannot be proven.

## 5. Processor onboarding: from business justification to verifiable permissions

### 5.1. Minimum workflow

1. **Vendor/use-case registration:** Business owner, service, purpose, and alternatives.
2. **Role assessment:** Processor or another recipient type, reviewed by competent authority.
3. **Necessity/minimization:** Rows/fields/actions/duration genuinely required.
4. **Data classification/risk:** Sensitivity, subjects/tenants, scale, and criticality.
5. **Contract/process review:** DPA/instructions/retention/subprocessors/audit/breach/exit.
6. **Technical architecture:** APIs, identities, accounts, locations, keys, support.
7. **Least-privilege grant:** Scopes, filters, purpose, destination, TTL.
8. **Synthetic tests and negative controls:** Bad tenant, bad scope, expired approval.
9. **Release and audit:** Permission evidence and event coverage.
10. **Periodic review/offboarding plan:** Owner, expiry, recertification, deletion.

### 5.2. Access proposals must be concrete

```yaml
access_request_ref: PROC-ACCESS-TEST-027
processor_ref: carrier_service_test
processor_role_assessment_ref: vendor_role_review
business_owner_ref: logistics_owner
purpose_ref: P-DELIVERY-FULFILLMENT
data_product_ref: assigned_shipment_delivery_v2
data_classes:
  - PERSONAL_DELIVERY_CONTACT
tenant_scope: VERIFIED_PER_REQUEST
subject_scope: ASSIGNED_SHIPMENT_ONLY
allowed_actions:
  - RECEIVE_DELIVERY_JOB
  - SEND_DELIVERY_STATUS
forbidden_actions:
  - BULK_CUSTOMER_EXPORT
  - USE_FOR_UNRELATED_ANALYTICS
  - ASSUME_CONTROLLER_ADMIN
destination_ref: approved_carrier_endpoint
processing_location_ref: vendor_location_review_ref
subprocessor_register_ref: carrier_subprocessor_set_v2
access_method: WORKLOAD_IDENTITY_WITH_SCOPED_TOKEN
retention_policy_ref: approved_delivery_retention
security_controls:
  - AUTHENTICATED_TRANSPORT
  - MINIMAL_FIELD_SCHEMA
  - RECIPIENT_IDENTITY_CHECK
  - REPLAY_PROTECTION
  - METADATA_ONLY_AUDIT
approval_ref: scope_approval_test_v2
expiry_ref: approved_contract_and_access_window
status: illustrative_only
```

This is **logical metadata**, not a runnable IAM policy for a specific provider. The references are synthetic and do not prove real approval.

### 5.3. Do not treat "vendor is SOC 2 certified" as sufficient

Third-party security reports/certifications can be helpful, yet their scope, validity period, covered services, locations, exceptions, and controls vary. They **do not automatically prove** that your connector receives only approved fields, that current privileges are not excessive, or that all subprocessors have been approved.

### 5.4. Can we reduce the need to grant access?

Before granting permissions:
- Push events only when a shipment is assigned instead of letting the vendor pull the entire database.
- Send reviewed aggregates instead of granting full data lake access.
- Use synthetic fixtures for integration tests.
- Provide redacted screenshots rather than support impersonation into raw profiles.
- Let vendors execute operations via a **controller-controlled proxy** rather than granting SQL admin.
- Grant JIT access strictly for an active support case instead of standing privileges.

### 5.5. Enrollment is not "one-time forever"

Changing vendors/subprocessors, adding an AI model, shifting processing regions, adding new fields, enabling export privileges, extending retention, adding support staff/global admins, or amending contracts all trigger **re-assessment**.

## 6. Contracts, documented instructions, and technical controls

### 6.1. Contracts and assessments must link into the system

Data processing agreements or clauses may address:
- Scope and purposes.
- Categories of data/subjects.
- Roles/rights/obligations.
- Confidentiality and authorized personnel.
- Security measures and audit/assurance.
- Subprocessor/onward transfer conditions.
- Processing locations and transfer requirements.
- Incident notification/cooperation.
- Retention/deletion/return upon termination.
- Assistance for data subject rights/requests.
- Backup, logs, support, and disaster recovery exceptions.

**Do not treat this as a mandatory legal clause checklist for every jurisdiction.** Consult competent counsel against applicable laws and contracts; this lesson focuses on **translating approved constraints into observable technical controls**.

### 6.2. Instructions do not live in a single toggle

If a contract allows "processing support case data," yet the SaaS admin role includes `export_all`, enforce:
- Case/tenant filtering at the source.
- No overly broad token grants.
- Download restrictions.
- JIT support access.
- Logs excluding full payloads.
- Retention/copy scoping.
- Review of actual usage.

### 6.3. DPIA/transfer assessments and provider reviews

When processing involves high risk or cross-country/cross-region data transfers, impact assessments and context-specific procedures may be required. Developer/platform teams supply **data flow maps, asset labels, recipients, IAM details, locations, retention, and evidence**; never declare compliance solely because encryption/TLS is enabled.

### 6.4. Contractual permission vs technical capability

| Contract/instruction | Current technical capability | Assessment |
|---|---|---|
| Read assigned shipment only | Service API reads assigned shipment | Potentially compliant after testing |
| Read assigned shipment only | `customers:read_all` | Excessive privilege |
| Do not use for model training | AI provider settings/terms unclear | Review gap |
| Retain only within policy window | Vendor backup retains for unknown duration | Lifecycle gap |
| No onward transfer outside approved list | New subprocessor appears | Change review |
| Delete upon agreed exit | Token revoked, vendor copies unknown | Deletion unverified |

### 6.5. When providers do not expose internal implementation

A vendor may withhold complete internal IAM/backup architecture details for security/confidentiality reasons. Use contractual assurances, attestations, audited evidence, scoped tests, and formal risk acceptance; mark **`UNVERIFIED_PROVIDER_INTERNALS`** when unobservable rather than assuming "absolute safety."

## 7. Least privilege: actor, object, action, purpose, destination

### 7.1. Permission is a multi-attribute predicate

An operation is valid only when:
- The actor is an **approved processor identity** with valid authentication.
- An active contract/service/approval applies.
- The purpose is approved for the specific asset.
- Data classification does not exceed permitted release levels.
- Tenant/subject/object are verified from a trusted context.
- Action matches allowed operations: read/write/export/decrypt/share/restore.
- Destination/recipient/region is in the allowlist.
- Time window and case/JIT grant remain valid.
- Retention/subprocessor conditions are not violated.
- No deny override exists, such as a hold or incident block.

### 7.2. Field-level and row-level scoping

An API scope like `orders:read` may be too broad. Combine **action scopes** with **resource/data constraints**:
- `assigned_shipment:read`.
- Tenant and shipment authorization.
- Fields: contact/address needed for fulfillment.
- Lifetime/case window.
- Destination: registered carrier service.

Exact illustrative scope names are not mandatory; enforcement is what matters.

### 7.3. Explicit deny and fail closed

If processor status is revoked, the contract has expired, classification is unknown, or destination cannot be verified, return `DENY` / `REVIEW_REQUIRED` instead of proceeding because "the vendor urgently needs support." Emergency exceptions require clear workflows and audit trails.

### 7.4. Authorization at both source and destination

**Source-side validation** must decide before serializing data; **destination-side controls** verify payload schemas, identities, storage locations, and retention. Blocking only at the destination **after** raw data has already been transmitted does not prevent overcollection.

### 7.5. Read permission does not imply export

A support engineer permitted to view one case in a portal should not automatically be able to download all case attachments or run bulk SQL queries. Read, download, export, share, admin, support impersonation, decrypt, and restore should be evaluated separately.

### 7.6. Attribute-based does not mean roleless

RBAC provides baseline responsibilities, while ABAC/PBAC adds context. For example, a `vendor_support` role unlocks case-specific permissions only when a ticket is approved and a JIT lease is active. Separate **role membership** from **effective per-case grants**.

## 8. Identity federation and human access

### 8.1. Do not share generic accounts

A shared `vendor_support_shared` account makes attributing access difficult. Prefer unique human identities via enterprise federation/SSO, strong authentication, MFA, and user lifecycle management where supported by the vendor.

### 8.2. Federation alone does not guarantee least privilege

SAML/OIDC federation helps verify identity and lifecycle, yet group-to-role mappings can still grant excessive admin privileges. Check:
- Trusted identity providers and claims.
- Group mappings and drift.
- Session TTL/refresh behavior.
- Step-up MFA for privileged access.
- Revocation/suspension.
- Offboarding of vendor personnel.
- Guest identities and account recovery.
- Audit attribution to a specific human.

### 8.3. JIT/PAM for support

```mermaid
flowchart TD
    A[Support engineer authenticates via SSO] --> B[Submit case and requested action]
    B --> C[Owner/approval and scope verification]
    C --> D{Case, asset, tenant, time and purpose allowed?}
    D -->|No| E[DENY / review]
    D -->|Yes| F[Issue short-lived scoped session]
    F --> G[Access controlled support portal]
    G --> H[Safe action and session audit]
    H --> I[Revoke/expire, review, cleanup]
    J[Break-glass policy] -.-> C
```

JIT is not merely a 1-hour session; it also requires **object scoping, allowed actions, file download limits, session execution location, and logs/evidence**.

### 8.4. Temporary support access and time boundaries

- Ticket opens at T0, approved at T1.
- Permission granted at T1 with expiry at T2.
- Ticket closes early at T1.5 -> revoke immediately if policy requires.
- When T2 arrives -> deny token refresh/re-entry.
- Exported/downloaded copies persist outside the session -> manage their own lifecycle.
- Emergency extension -> requires new approval/version, never infinite auto-renewal.

### 8.5. "Read-only" can still lead to exfiltration

A read-only support principal can copy/paste, take screenshots, query/filter many records, download results, or paste content into external notes. Read-only protects against source modification; **it does not inherently protect confidentiality**. Data minimization and download/export restrictions remain necessary.

### 8.6. Support personnel in another country

An engineer in location B may view data stored in region A through a console. Whether cross-border/access processing requirements apply depends on the applicable framework; security must know **where people sit, what functions they perform, and whether raw views/clipboard/file transfers occur**. Never assume "data stayed in A" satisfies all location obligations.

## 9. Workload identity, OAuth scopes, and API access

### 9.1. Dedicated service identity

Each processor/integration should have its own identity and boundaries:
- App/service registration.
- Tenant/organization binding.
- API scopes.
- Token audience/issuer/expiry.
- Key/cert rotation.
- Network/destination restrictions.
- Resource-specific grants.
- Monitoring and revocation.

Avoid reusing a master API key across multiple vendors or embedding keys in exported files.

### 9.2. An OAuth grant is a capability, not a complete instruction

An OAuth token with `customer.read` can permit overly broad reads unless the backend additionally enforces **assigned-case/tenant/field/purpose** constraints. Ensure APIs check permissions on **every resource**; never rely solely on scope strings or vendor-supplied filters.

### 9.3. Service-to-service security

In supporting architectures:
- Verify signed tokens for correct issuer/audience/expiry.
- Verify authenticated transport.
- Resolve processor identity from a trusted source.
- Check active processor entitlements/instructions.
- Authorize resource/tenant/purpose.
- Enforce schema projection.
- Apply rate/data caps and idempotency where appropriate.
- Audit safe metadata.

TLS to a registered endpoint does not by itself prove the payload content is authorized for sharing.

### 9.4. Webhooks and callbacks

For vendor callbacks, verify signatures according to the provider's official scheme, enforce key rotation, timestamp/replay windows, idempotency keys, and action authorization. Do not trust a `shipment.delivered` event simply because its payload says `processor_ref=trusted`. Never log webhook secrets or full payloads.

### 9.5. Tokens do not just expire on the client side

During vendor offboarding, revoke refresh tokens/service credentials/role grants, and inspect active sessions, API key copies, and export/snapshot permissions; short-lived access tokens may remain valid until expiration depending on system design, so **revocation strategies and blast radius** must be planned upfront.

### 9.6. Never put credentials into telemetry

`Authorization` headers, cookies, API keys, signed URLs, private certs, and refresh tokens are bearer secrets granting access. Never log raw values for incident investigation or send them to observability vendors. Use opaque request refs, event types, and safe reason codes.

## 10. Privileged support, impersonation, and break-glass

### 10.1. Support impersonation is a high-privilege capability

A "Login as customer" feature for support can cross tenant boundaries and expose data. Distinguish:
- **Preview/read-as** limited to specific fields/cases.
- **Act-on-behalf** authorized to mutate data.
- **Full impersonation** capable of performing every user action.
- **Direct DB admin override**.

Prefer **case-scoped actions** over full impersonation; grant support staff masked/redacted views as needed.

### 10.2. Audits must identify the real actor

Do not log only `actor=user123` when a support engineer acts on someone's behalf. Audits should capture:
- **Real acting human/workload**.
- **Subject/tenant context**.
- **Delegated/impersonated target reference**.
- **Case/approval and policy versions**.
- Action/decision/outcome.
- Session and expiry references.

This metadata can itself be sensitive, so audit stores require dedicated IAM and retention controls.

### 10.3. Break-glass is not an unrestricted bypass

Emergency access may be needed during recovery. Permit it only under an approved runbook with:
1. Named emergency reason/case.
2. Strong authentication/step-up MFA.
3. Time-bound scoped role.
4. Explicit asset/tenant/action.
5. Dual approval or independent post-hoc review depending on risk.
6. Session audit.
7. Data copy/key access restrictions.
8. Revocation/cleanup/evidence.
9. Incident/privacy review if actual disclosure occurred.

### 10.4. Recovery privileges are exceptionally broad

A vendor backup operator might **restore a snapshot + create a DB admin + invoke KMS decrypt** and read all plaintext despite lacking SQL `SELECT` access on the source DB. Evaluate effective privilege chains, separate duties, restrict destination/isolation zones, and run synthetic DR tests.

### 10.5. Session controls do not replace copy lifecycle management

Screen/session recording aids accountability but does not delete downloaded files/screenshots and may itself capture PII; restrict downloads and clipboard where appropriate alongside DLP, training, classification, and downstream governance.

## 11. Access policy: policy-as-code for processors

### 11.1. Decision model

A policy decision engine can evaluate these attributes:

| Group | Attributes | Trusted source |
|---|---|---|
| Principal | `processor_ref`, workload/human ID, role | Identity provider/registry |
| Contract | Active agreement, instruction, and approval version | Governed contract/processor registry |
| Resource | Asset ref, data class, row/field scope | Inventory/classification registry |
| Tenant | Verified tenant + assigned object | Authenticated domain context |
| Action | Read, update, export, decrypt, share, restore | Server-side operation mapping |
| Purpose | Fulfillment, scoped support case, BI KPI | Purpose register/approved request |
| Destination | Account, endpoint, region, recipient | Approved destination registry |
| Session | JIT grant/case/expiry/revocation | PAM and policy service |
| Lifecycle | Hold, retention, deletion, copy restriction | Retention/deletion policies |
| Security | Key grants, transport, channel, schema | Effective platform configuration |

### 11.2. Logical YAML policy

```yaml
policy_ref: PROCESSOR_CARRIER_ACCESS_V3
version: 3
status: illustrative_only
owner_ref: logistics_data_owner
processor_ref: carrier_service_test
agreement_ref: carrier_processing_agreement_v2
active_purposes:
  - P-DELIVERY-FULFILLMENT
allowed_actions:
  - RECEIVE_DELIVERY_JOB
  - POST_DELIVERY_STATUS
scope:
  source_asset_refs:
    - shipping.assigned_delivery
  data_class_refs:
    - PERSONAL_DELIVERY_CONTACT
  tenant_scope: VERIFIED_SERVER_SIDE
  object_scope: SHIPMENT_ASSIGNED_TO_PROCESSOR
  allowed_fields:
    - shipment_ref
    - recipient_name
    - delivery_phone
    - delivery_address
    - delivery_window
  unknown_fields: REJECT
  forbidden_fields:
    - payment_card_data
    - customer_payment_history
    - support_private_notes
    - credentials
destination:
  identity_ref: approved_carrier_service_identity
  endpoint_ref: carrier_api_registered_endpoint
  location_review_ref: carrier_processing_location_review
  onward_transfer_policy_ref: carrier_subprocessor_approval
security:
  authenticated_transport: REQUIRED
  service_credential: SCOPED_AND_ROTATED
  no_bulk_export: true
  no_raw_payload_logging: true
  idempotency: REQUIRED_FOR_CALLBACKS
lifecycle:
  access_expiry: APPROVAL_BOUND
  retention_ref: delivery_processing_retention
  deletion_correction_ref: carrier_downstream_lifecycle
  vendor_offboarding_ref: carrier_exit_runbook
failure:
  unknown_processor: DENY
  unknown_classification: DENY
  wrong_tenant_or_shipment: DENY
  expired_contract_or_access: DENY
  unreviewed_destination: REVIEW_REQUIRED
```

YAML represents **policy design**, not ready-to-run syntax for AWS IAM, OPA, Kubernetes, or Spring Security. Creating a file does not enforce permissions.

### 11.3. Fail closed on new fields

If the source schema adds `customer_health_note` or a nested field, processor DTOs must never expand automatically via `BeanUtils.copyProperties`/`SELECT *`/full-entity serialization. Output schema allowlists must be tested and versioned; unknown fields must be rejected or routed for review.

### 11.4. Policy version pinning and revalidation

An export job approved under policy v2 should not execute a month later against schema v3 containing additional sensitive fields without review. Check policy **both at request time and at execution time**, especially for async batches, JIT sessions, and download links.

### 11.5. Denials must not leak data

A response like `403: Shipment ABC belongs to Tenant SECRET_VIP` can leak tenant metadata. Use bounded error codes, safe request refs, and consistent 403/404 handling aligned with anti-enumeration design; never print raw records or approval secrets.

### 11.6. Policy conflict resolution

A vendor may hold an active contract while a security incident freezes access, a subject deletion hold applies, or asset classification changes. The rule should enforce **explicit deny/incident quarantine precedence** rather than simply OR-ing multiple allow rules together.

## 12. Java/Spring Boot: authenticating processors before fetching data

The snippets below are **Java/Spring Boot-like pseudocode**, not a production-ready application. Production requires security configuration, DTO validation, scoped repositories, exception mapping, token verification, HTTP client authorization, dependencies, and integration tests.

### 12.1. Processor requests must be minimal

```java
public record DeliveryJobRequest(
    String shipmentRef,
    String purposeRef,
    String idempotencyRef
) {}
```

Do not let processors freely supply `tenantRef`, `sql`, `includeAllCustomerFields`, `destinationUrl`, or `overrideApproval` in the request. If scope-related parameters are needed, the backend must verify them from trusted sources.

### 12.2. Decision model

```java
enum ProcessorAccessDecision {
    ALLOW_APPROVED_SCOPE,
    DENY_UNKNOWN_PROCESSOR,
    DENY_INACTIVE_AGREEMENT,
    DENY_PURPOSE,
    DENY_UNASSIGNED_SHIPMENT,
    DENY_TENANT_SCOPE,
    DENY_DATA_CLASS,
    DENY_UNAPPROVED_DESTINATION,
    DENY_EXPIRED_GRANT,
    REVIEW_REQUIRED
}

record ProcessorAuthorization(
    ProcessorAccessDecision decision,
    String policyVersion,
    String approvalRef,
    String approvedRecipientRef
) {
    boolean allowed() {
        return decision == ProcessorAccessDecision.ALLOW_APPROVED_SCOPE;
    }
}
```

An `ALLOW` decision neither guarantees delivery API success nor proves the vendor retains data only within limits or that subprocessors deleted old copies.

### 12.3. Controller resolves identity from security context

```java
@RestController
@RequestMapping("/partner/delivery-jobs")
final class ProcessorDeliveryController {
    private final ProcessorDeliveryService service;
    private final TrustedProcessorIdentityResolver identityResolver;

    ProcessorDeliveryController(
        ProcessorDeliveryService service,
        TrustedProcessorIdentityResolver identityResolver
    ) {
        this.service = service;
        this.identityResolver = identityResolver;
    }

    @PostMapping("/request")
    ResponseEntity<DeliveryJobView> request(
        @Valid @RequestBody DeliveryJobRequest input,
        Authentication authentication
    ) {
        TrustedProcessorIdentity processor =
            identityResolver.resolve(authentication);

        DeliveryJobView result = service.issue(processor, input);

        return ResponseEntity.ok(result);
    }
}
```

`TrustedProcessorIdentityResolver` must validate the authenticated principal, token issuer/audience, role/processor binding, active contract/policy, and revoked identities by design. Never trust a `processorRef` field in the JSON body as authenticated identity.

### 12.4. Service authorizes before SELECT/serialization

```java
public DeliveryJobView issue(
    TrustedProcessorIdentity processor,
    DeliveryJobRequest input
) {
    VerifiedShipmentScope scope =
        registry.resolveAssignment(processor, input.shipmentRef());

    ProcessorAuthorization auth =
        authorization.evaluate(
            processor, scope, input.purposeRef());

    safeAudit.decision(
        processor.processorRef(),
        scope.shipmentRef(),
        auth.decision().name(),
        auth.policyVersion()
    );

    if (!auth.allowed()) {
        throw new ProcessorAccessDeniedException(
            auth.decision().name());
    }

    // Read only the approved projection for this assignment.
    DeliveryRecipientProjection dto =
        deliveryRepository.findApprovedProjection(scope);

    outputSchemaValidator.validate(dto);

    return deliveryViewMapper.toAuthorizedView(dto);
}
```

This **illustrates control ordering**. Never use a service account with raw full-DB access when approved projections and narrow DB roles suffice. Never return a full JPA entity and strip fields in the browser.

### 12.5. Object authorization must bind to the resource

If a vendor is permitted to process `SHIPMENT-TEST-001`, it must not be able to request every shipment belonging to that tenant. `resolveAssignment` must verify the **processor–shipment–tenant–purpose mapping** in a trusted source to prevent IDOR/BOLA.

### 12.6. Data minimization DTO

```java
public record DeliveryRecipientProjection(
    String shipmentRef,
    String recipientName,
    String deliveryPhone,
    String deliveryAddress,
    String deliveryWindow
) {}
```

These fields illustrate a delivery use case; **do not assume every carrier needs all five fields**. Classify each field and minimize per contract/service. Exclude account credentials, payment details, and support notes from the DTO.

### 12.7. Callbacks must verify identity and object scope

A callback reporting delivery completion must:
- Verify sender signature/authentication.
- Check webhook replay window and idempotency.
- Verify `shipmentRef` belongs to the processor.
- Verify the action is allowed in the current state.
- Validate schema and business state transitions.
- Log safe event ref/outcome.
- Prevent vendors from modifying arbitrary customer objects.

### 12.8. Never allow arbitrary destination changes

A service accepting `callbackUrl` from a vendor and POSTing raw customer DTOs there creates SSRF/exfiltration risk. Destinations must come from an **approved endpoint registry** and network allowlist, with redirect checks. Never trust caller-supplied URLs.

### 12.9. Application authorization does not replace cloud grants

Even if an API endpoint blocks IDOR, a vendor backup role might download raw snapshots through the cloud control plane. Evaluate **SQL/API/backup/KMS/object storage** as separate access paths.

## 13. SQL, row-level scoping, and direct database access boundaries

### 13.1. Minimize direct SQL for processors

If a vendor only delivers assigned shipments, do not grant PostgreSQL read access to all customer tables. Use application APIs/projections and service identities. If a valid business case requires direct SQL/CDC/BI, enforce dedicated roles, approved views, and entitlement audits.

### 13.2. Illustrative query projection

```sql
-- SQL template: values must come from trusted server context.
SELECT
    shipment_ref,
    recipient_name,
    delivery_phone,
    delivery_address,
    delivery_window
FROM approved_processor_delivery_view
WHERE processor_ref = :verified_processor_ref
  AND tenant_ref = :verified_tenant_ref
  AND shipment_ref = :approved_shipment_ref;
```

Never bind client-chosen `processor_ref`/`tenant_ref` values into queries. View and DB role security must be verified under actual runtime identities.

### 13.3. PostgreSQL RLS helps but has exceptions

- RLS restricts rows per policy when configured correctly.
- Table owners normally bypass policies unless FORCE RLS is explicitly applied where appropriate.
- Superusers/`BYPASSRLS` roles bypass policies.
- Views/`SECURITY DEFINER` functions and owner/invoker semantics require testing per DB version/config.
- Session variables such as `app.tenant_ref` can be `SET` directly via user SQL; never trust client-settable GUCs as identity proof.
- Snapshots/physical backups are not inherently constrained by query-level RLS.

### 13.4. SQL GRANT/REVOKE and role inheritance

`REVOKE SELECT ON customer FROM processor_role` may fail to block access if the role retains inherited memberships, ownership, or superuser status. Inspect effective privileges, SQL roles, account grants, and cloud backup/restore powers.

### 13.5. Bulk export is not "reading a few rows"

A processor role with `SELECT` on an approved view can use `COPY TO STDOUT`, psql `\copy`, ODBC/JDBC exports, or pagination. **You cannot prevent exports merely by banning server-side file writes**. Enforce minimal projections/row scopes, mediated export workflows, telemetry, and recipient controls.

### 13.6. Database restores can expose plaintext

With snapshots, an actor allowed to restore a DB and create a new admin account can read all data even without source SQL permissions. Segregate **backup writer, restorer, KMS admin, and reader** roles, restrict DR zones, require JIT approval, and manage copy lifecycles.

### 13.7. No direct SQL access does not mean zero access

A SaaS connector pulling via API without SQL still requires governance over **payloads, caches, logs, backups, subprocessors**, and downloads. DB-level controls are one layer, not the complete processor access model.

## 14. API authentication, delegation, and token security

### 14.1. Machine identity lifecycle

An integration credential requires:
- Issuer/owner/processor registration.
- Allowed scopes/audience.
- Creation/rotation policy.
- Storage in a secret manager, never code/git.
- Expiration/revocation.
- Network/destination constraints.
- Detection of anomalous usage.
- Emergency disable path.
- Offboarding coverage.

### 14.2. OAuth tokens and RBAC

A `deliveries.read` scope does not replace row-level assignment checks. A broad-scoped token should be valid only for an assigned shipment under processor policy. Conversely, region-specific tokens do not ensure field minimization if serializers dump raw entities.

### 14.3. Delegation on behalf of users

When a processor acts on a user's behalf:
- Validate delegation authority.
- Bind user/tenant/resource/action.
- Limit lifetime.
- Preserve the real processor actor in audit logs.
- Never allow processors to set `userId` to impersonate users.
- Revoke delegation when subject/contract/case state changes.
- Verify data subject permissions and purpose boundaries.

### 14.4. Token exchange and downscoping

Where supported, issue downscoped credentials per service/task instead of root API tokens. With OAuth token exchange or equivalent mechanisms, verify audience/scope/resource/expiry appropriately; never silently swap a token from one audience to another without authorization.

### 14.5. mTLS does not replace application-level authorization

mTLS authenticates client/server certificates in compatible topologies, yet a trusted certificate does not authorize reading all datasets. Verify processor registration, instruction scope, assigned rows, and output destinations.

### 14.6. Token leakage via logs and support screenshots

JWTs/access tokens, authorization headers, cookies, and signed object links are bearer secrets. If pasted into helpdesk tickets or APM tools, secondary subprocessors can read them. Never log raw tokens; use opaque session/request refs and treat leaked tokens as security incidents.

## 15. Vendor support access: tickets, sessions, screens, and artifacts

### 15.1. Support rarely needs the entire production dataset

A shipment delivery bug can typically be diagnosed using **event refs, error codes, sanitized payload shapes, and synthetic reproductions** without full customer profiles or production DB dumps. Provide a **case-scoped sanitized diagnostic bundle**.

### 15.2. Support request lifecycle

```text
REQUESTED
 -> OWNER_VERIFICATION
 -> PURPOSE_AND_CASE_REVIEW
 -> APPROVAL_PENDING / DENIED
 -> JIT_GRANT_ISSUED
 -> SESSION_STARTED
 -> SESSION_ACTIVE_WITH_BOUNDED_ACTIONS
 -> SESSION_ENDED / EARLY_REVOKED
 -> COPY_AND_ARTIFACT_REVIEW
 -> AUDIT_REVIEWED
 -> CLOSED_WITH_EVIDENCE
```

`SESSION_ENDED` does not mean screenshots, CSVs, or ticket attachments have reached end-of-life.

### 15.3. Screen sharing and remote access

A support technician viewing a screen may inadvertently see customer data unrelated to the ticket. Consider pre-session redaction, isolated diagnostic environments, scoped windows, clipboard/file-transfer controls, session logging, and policies identifying the real actor.

### 15.4. Ticket attachments

Do not attach:
- Full production DB dumps.
- HTTP Authorization headers/credentials.
- Full customer exports.
- Raw logs containing phone/email.
- Decryption keys.
- Signed URLs carrying live privileges.
- Screenshots containing unrelated cases.

Use minimized diagnostic data and a secure evidence vault whenever sensitive records must legitimately be preserved.

### 15.5. Impersonation/sudo support

When tools permit "act as user," differentiate allowed actions such as reading cases versus mutating payments/contacts. Audit both the real support actor and delegated subject; avoid creating unapproved or unreviewed superuser-equivalent sessions.

### 15.6. Vendor internal support access is hard to observe

SaaS vendors may retain internal support admin access to primary data; ask about product-specific controls such as JIT support authorization, customer lockbox, session audits, support location, and privileged employee screening/training. If the provider omits details, document **assurance evidence and limits** rather than claiming nobody can view the data.

## 16. Encryption, KMS, and privilege separation for processors

### 16.1. Encryption in transit vs at rest vs in use

- **In transit:** TLS/mTLS protects the wire path and peer authentication as configured.
- **At rest:** Storage/database encryption protects bytes on storage layers.
- **In use:** Workers/processors/DBs/AI runtimes handle plaintext in memory, caches, logs, and outputs.

A provider managing encryption still holds authorized decryption/compute access; **encryption does not mean the vendor cannot read plaintext**.

### 16.2. Envelope encryption and processor keys

```mermaid
flowchart TD
    A[Controller-approved data projection] --> B[Encrypt under scoped data key]
    B --> C[(Ciphertext copy / vendor store)]
    D[Key management / policy] --> E[Approved key grants]
    E --> F[Authorized workload decrypt / process]
    C --> F
    F --> G[Minimized business operation]
    H[Audit, retention and purpose] -.-> F
    H -.-> C
```

This is a conceptual model. If a processor processes plaintext to perform delivery, storage encryption cannot be cited to claim the vendor cannot inspect contents.

### 16.3. KMS grants and privilege chains

A service principal holding key-policy decrypt permissions alongside bucket read permissions can read data; a cloud admin could self-grant access without separation of duties. Inspect **role assumption, key admins, restore operators, object readers, and downloads** across effective permission chains.

### 16.4. Key residency and cross-region copies

Data in region A, backups in B, and key services in C introduce location and availability risks. Review whether keys replicate, who manages them, DR recovery behavior, and authorized decrypt regions. Never copy key material across regions just to run tests.

### 16.5. Vendor-managed keys vs customer-managed keys

Each model involves tradeoffs:
- Vendor-managed keys: simpler operations, limited governance/visibility.
- Customer-managed keys: stronger control over grants/revocation, yet does not block plaintext in memory after authorized decryption, and key-lifecycle errors can break recovery.
- BYOK/HYOK and variants: capabilities and scope depend on the product.

Never treat "BYOK enabled" as proof that all vendor staff/processor access is blocked.

### 16.6. Key rotation and revocation

Upon vendor compromise or offboarding, revoke service grants and rotate credentials/keys per the threat model. Destroying a shared key can corrupt still-valid data, and key revocation never deletes already-downloaded plaintext files. Maintain a **copy inventory and legal/retention review**.

## 17. Cross-region, cross-border, and remote processor access

### 17.1. Location of permissions vs location of data

Verify:
- Primary storage region.
- Processing/inference region.
- Backup/DR locations.
- Logs/SIEM/telemetry region.
- Vendor support/admin staff locations.
- Subprocessor locations.
- Query caches/search/feature stores.
- Data export destinations.
- Key management location and recovery sites.

"Primary data stored in region A" does not prove all of the above operations remain inside A.

### 17.2. Do not equate cloud regions with countries

Cloud providers define proprietary region names; regions/availability zones do not directly correspond to legal boundaries. Map actual provider resources/locations and evaluate country/cross-border obligations per use case rather than inferring compliance from `region=asia-something`.

### 17.3. Remote support without file downloads still requires review

A support worker in country B viewing data hosted in region A on screen may constitute access/processing requiring assessment under applicable laws. **"No files downloaded"** does not automatically mean "no external processing."

### 17.4. Cross-border assessments are a joint responsibility

Privacy/legal teams determine legal requirements; engineering verifies endpoint locations, processor chains, data types, encryption, access controls, retention, failover behavior, and transfer controls. Never issue jurisdictional compliance conclusions based purely on technical settings.

### 17.5. Vendor region failover

A vendor may fail over processing to region B if A suffers an outage. Understand fallback semantics, allowed destinations, backup/key access, and safe degraded modes; never let runtime failover silently expand data purposes or unauthorized recipients.

### 17.6. Endpoint or subprocessor changes create new transfers

Changing a customer portal region, AI model endpoint, or log collector alters data flows even when API code stays unchanged. Maintain change reviews, versioned provider registers, and post-change tests.

## 18. Logging, monitoring, telemetry, and audit-of-access

### 18.1. Processor audit event

```json
{
  "event_type": "processor_data_access",
  "event_version": 2,
  "processor_ref": "carrier_service_test",
  "real_actor_class": "WORKLOAD",
  "case_or_job_ref": "JOB-TEST-028",
  "source_asset_ref": "shipping.assigned_delivery",
  "subject_scope_ref": "SHIP-TEST-A-001",
  "tenant_scope_ref": "TENANT-TEST-A",
  "purpose_ref": "P-DELIVERY-FULFILLMENT",
  "action": "READ_ASSIGNED_SHIPMENT",
  "policy_version": 3,
  "decision": "ALLOW",
  "operation_status": "COMPLETE_WITHIN_TEST",
  "destination_ref": "approved_carrier_endpoint",
  "request_ref": "REQ-TEST-801"
}
```

This is a sample event; omit raw phone numbers/addresses, access tokens, webhook secrets, or signed download URLs. Even references can be sensitive linkable data in production systems and need classification/retention.

### 18.2. Decision differs from outcome

- `ALLOW`: permitted within scope.
- `DENY`: policy rejected.
- `ATTEMPTED`: operation attempted.
- `READ_SUCCEEDED`: source read observed.
- `DESTINATION_ACK`: vendor acknowledged receipt.
- `DELIVERY_CONFIRMED`: target validation passed within scope.
- `DELETION_REQUESTED`: deletion request dispatched.
- `DELETION_REPORTED`: vendor reported completion.
- `DELETION_VERIFIED_IN_SCOPE`: verified for named scope.
- `UNVERIFIED`: insufficient evidence.

Never treat an HTTP 200 response or DPA signature as proof that a vendor deleted every copy.

### 18.3. Sources of evidence

- IAM/federation events and privileged session logs.
- API gateway and application access decisions.
- Resource/tenant query audits.
- Cloud snapshot/object access/share logs.
- KMS grant/decrypt usage.
- Vendor product audit records/attestations.
- Ticket/approval/JIT lease histories.
- Data export/CDC/BI destination receipts.
- Data retention/deletion/correction workflows.
- Subprocessor and change notices.

### 18.4. Logs can leak PII and secrets

A processor monitoring integration may receive:
- Full HTTP URLs containing emails.
- Authorization tokens/cookies.
- SQL bind variables containing phone numbers.
- Raw request/response bodies.
- Exception dumps containing customer records.
- AI prompts/outputs.
- Signed download URLs.
- Metric labels containing subject IDs.

Design **structured metadata-only audits**, field allowlists, source-side redaction, and bounded retention so debugging never creates a shadow processor data channel.

### 18.5. Privacy of audit logs

Audits may contain user/tenant IDs, session refs, and sensitive business relationships. Auditors should inspect logs strictly by purpose rather than pulling raw payloads broadly. Audit storage needs dedicated IAM, tamper-evidence where required by the threat model, retention/holds, and audit-of-audit logging.

### 18.6. Absence of alerts does not prove absence of access

A vendor may process internal logs or backups invisible to the controller; direct database access may bypass application-layer audits. Reports must include a **coverage map** and explicit unknowns rather than concluding safety from one SIEM dashboard.

## 19. Processor access for AI, analytics, and support assistants

### 19.1. Inference is data processing access

An AI processor receiving prompts, retrieved context, embeddings, or media represents a data flow. Check:
- What do inputs contain?
- Where does the AI model process them?
- How long are inputs/responses retained?
- Is there training/product-improvement reuse?
- Who accesses support/abuse monitoring logs?
- Which subprocessors and model variants are involved?
- How are outputs and embeddings classified?
- Under which service identity/scope are calls executed?

### 19.2. RAG creates additional data copies

```text
Source document / ticket
 -> extraction/chunking
 -> embedding service
 -> vector database
 -> retrieval result
 -> model endpoint
 -> answer/logging/cache
 -> support agent / external recipient
```

Chunks, embeddings, vector metadata, and generated summaries can still expose or link back to source individuals. Never assume "vectorized" means non-personal data.

### 19.3. Never rely on the LLM as the final security boundary

Sending the full CRM to an LLM with a prompt saying "only answer authorized items" has already exposed raw data to the processor. Enforce **tenant/subject/purpose projections before calling the model**, restrict tools, and validate/redact outputs afterward.

### 19.4. Agent tool credentials

An AI support agent equipped with a SQL tool running `SELECT * FROM customers` or admin export APIs can bypass case boundaries. Enforce tool/action allowlists, scoped workload identities, case-bound context, and server-side authorization. Never rely on tool prompts or assurances like "don't look at other records" instead of IAM.

### 19.5. Model-generated outputs are new assets

An AI summary can retain PII/sensitive details from tickets and requires classification, authorized recipients, and retention/deletion controls. Even if prompts are purged, outputs, vectors, or caches may persist.

### 19.6. Analytics processors do not inherently need raw data

When only on-time KPIs are needed, **aggregate inside the controller environment** and share weekly region counts instead of copying full contact/order histories. Small cohorts still carry inference risk, so privacy release checks remain necessary.

## 20. Backups, disaster recovery, object copies, and deletion

### 20.1. Processor backups are secondary data stores

A SaaS processor may hold snapshots/archives/DLQs/cold storage beyond primary databases. Review:
- Copy scope and versioning.
- Locations and encryption/key permissions.
- Who can restore/read.
- Retention, legal holds, deletion.
- Disaster recovery testing.
- Offboarding and restoration reconciliation.
- Onward subcontractors.

### 20.2. Restores resurrect old permissions and deleted records

A snapshot from T0 may hold records deleted at T1 or revoked API roles/secrets. Restoring at T2 can resurrect them unless current deletion/correction/access ledgers are applied. **Isolated restore + reconciliation prior to serving** is a critical engineering control.

### 20.3. Deletion at the controller differs from deletion at the processor

A `DELETE` statement in the source DB does not erase vendor caches, exported CSVs, backup archives, search indexes, or downloaded files. Execute downstream lifecycle workflows and collect per-target evidence rather than claiming "complete" based on source success.

### 20.4. Limitations of crypto-erasure

Destroying keys in well-designed architectures helps render ciphertext unreadable, yet fails to erase already-exported plaintext or replicated keys. Never destroy shared recovery keys without thorough review. Verify actual key architecture and evidence.

### 20.5. Immutable backups and legal holds

Certain backups/archives cannot undergo immediate record-level deletion due to recovery/immutability guarantees. Apply policy/retention/hold reviews, tightened access, post-restore deletion replay, and clear documentation rather than assuming immunity from obligations.

### 20.6. Processor data deletion receipts

A vendor acknowledging "request received" does not mean "all copies deleted." Record:
- Time sent.
- Vendor ACK time.
- Reported execution time.
- Affected assets/copies.
- Backup/exception scope.
- Evidence/verification state.
- Unknown/unreachable targets.
- Owner follow-up.

## 21. Subprocessors: registration, approval, and chain governance

### 21.1. Subprocessors appear across many service layers

A primary SaaS vendor may rely on:
- Managed cloud hosting.
- Observability/logging providers.
- Email/SMS delivery vendors.
- Payment processing services.
- AI/ML inference providers.
- Customer support platforms.
- Backup/DR providers.
- Data annotation/conversion services.
- Fraud/security analytics providers.

Not every vendor supplier handles identical data or holds the same legal role. Verify **actual data flows and agreements** rather than lumping everyone into an unscoped list.

### 21.2. Sample subprocessor register

```yaml
processor_ref: support_vendor_test
register_version: 3
owner_ref: vendor_manager
service_ref: scoped_support_case_processing
subprocessors:
  - subprocessor_ref: managed_hosting_test
    processing_purpose_ref: service_hosting
    asset_class_refs: [SCOPED_SUPPORT_CASE]
    location_review_ref: hosting_location_review
    retention_ref: hosting_backup_retention
    approval_state: APPROVED_WITHIN_SCOPE
  - subprocessor_ref: observability_test
    processing_purpose_ref: error_monitoring
    asset_class_refs: [SAFE_TELEMETRY_METADATA]
    location_review_ref: telemetry_location_review
    retention_ref: telemetry_policy
    approval_state: REVIEW_REQUIRED
  - subprocessor_ref: ai_inference_test
    processing_purpose_ref: optional_case_summary
    asset_class_refs: [MINIMIZED_CASE_CONTEXT]
    location_review_ref: ai_location_review
    retention_ref: ai_service_policy
    approval_state: NOT_ENABLED
change_notifications:
  require_review_for_new_processing_purpose: true
  require_review_for_new_location: true
  require_review_for_new_data_class: true
status: illustrative_only
```

This example is not a real vendor list. `APPROVED_WITHIN_SCOPE` is valid only when backed by genuine authority and evidence.

### 21.3. Scope-bound approvals

Permitting a hosted SaaS to store support-case data in cloud storage does not authorize that subprocessor to train models, run marketing, or transfer data to another country. **Purpose, data class, location, and onward transfers** must be reviewed within required scope.

### 21.4. Subprocessor changes are policy changes

When a vendor adds a monitoring tool, AI summary feature, or changes hosting regions:
1. Receive the notice/change artifact.
2. Compare against existing approved scope.
3. Assess new asset categories/locations/access paths.
4. Confirm contract/approval workflows.
5. Update data maps and register versions.
6. Adjust technical routing/controls if required.
7. Re-test data flows and retention.
8. Document known gaps.

### 21.5. Lack of full visibility

Where a provider does not disclose every internal service layer, use available assurances/audits/product documentation within bounds, but never assert "no onward transfers" without basis. Flag `UNKNOWN_SUBPROCESSOR_PATH` when unverified and escalate to owners/decision makers.

### 21.6. Subprocessor offboarding

Updating a list does not erase history. When C exits the chain:
- Stop new data transfers.
- Revoke tokens/accounts.
- Inspect existing files/caches/indexes/backups.
- Request deletion/return per policy/contract.
- Collect available evidence.
- Document remaining/pending/unknown items.

## 22. Processor access recertification and continuous governance

### 22.1. Why one-time review is insufficient

Over time in production:
- Vendor employees change teams or leave.
- OAuth scopes expand.
- API v3 introduces extra fields.
- Vendors undergo M&A or add subprocessors.
- Emergency support admin roles get created hastily.
- Source data classification changes.
- New tenants/data products are onboarded.
- Backup regions shift.
- Business data purposes expire.
- Contracts expire while tokens stay active.

Permissions therefore require **periodic risk-based review** and event-driven reassessment, not just procurement contract sign-off.

### 22.2. Three-tier review

| Tier | Question | Evidence |
|---|---|---|
| **Business/purpose** | Are this processor and dataset still needed? | Owner attestation, usage, necessity |
| **Effective technical grants** | Are IAM/API/DB/KMS/support sessions broader than required? | Entitlement diffs, role chains, token scopes |
| **Actual processing/copies** | Is data processed/stored/shared strictly per purpose and retention? | Vendor attestations, audit logs, deletion/DR evidence |

### 22.3. Event-driven reviews

Triggers:
- New data class, direct identifier, or regulated field.
- New region, vendor product, AI model, or subprocessor.
- New account/service identity/token.
- Privilege elevation or role inheritance changes.
- Contract/instruction amendment or expiry.
- Incidents, anomalous exports, or credential compromises.
- New backup/snapshot or DR designs.
- Retention/deletion policy updates.
- Organizational ownership changes.

### 22.4. Recertification is not rubber-stamping "Approved"

Require owners to inspect **current entitlements, purposes, last observed usage, beneficiaries, locations, and exception paths**. Valid outcomes include:
- `RETAIN_SCOPE`.
- `REDUCE_FIELDS_OR_ROWS`.
- `REDUCE_ROLE`.
- `ROTATE_CREDENTIAL`.
- `REQUIRE_JIT`.
- `REVIEW_LEGAL_OR_SUBPROCESSOR`.
- `REVOKE`.
- `UNKNOWN_PENDING_INVESTIGATION`.

### 22.5. Unknown owners or unused credentials

Service tokens lacking clear owners or recent usage must be investigated; never retain them "just in case for incidents." Follow change controls when disabling with rollback/incident safeguards rather than leaving indefinite privileges.

### 22.6. Monitoring does not replace owner attestation

Audits may show few API calls yet miss old data sitting in vendor backups. Owners may attest a contract is active while missing leaked tokens. Both **usage reviews, inventory checks, and technical effective-permission assessments** are needed.

## 23. DLP, data-loss prevention, and egress controls

### 23.1. DLP is a supporting layer

Pre-transmission minimization and actor/recipient authorization remain the primary controls. DLP can reinforce:
- API response/schema releases.
- File exports/object stores.
- Email/uploads/browsers.
- Network egress.
- Cloud storage discovery.
- Endpoint downloads.
- Vendor transfer alerting.
- Log/telemetry secret detection.

### 23.2. DLP is not an absolute guarantee

It can miss:
- Encrypted/compressed/encoded payloads.
- Custom quasi-identifiers.
- Secrets outside standard patterns.
- Model embeddings/derived outputs.
- Ephemeral remote-support screen views.
- Internal vendor onward transfers.
- Copy/paste/screenshots.
- Small-cohort inference.

**Zero DLP alerts does not prove a processor never accessed data outside its purpose.**

### 23.3. Egress allowlists must verify identity

IP/host allowlists help but cannot replace OAuth, scoped tokens, tenant/purpose validation, certificate checks, and destination registries. SaaS endpoints often rely on dynamic IPs/CDNs requiring provider-specific designs; avoid unreviewed regex hostname rules.

### 23.4. DLP alerts must not re-disclose data

Never post raw matched PII/secrets into incident Slack channels or emails. Emit only `finding_ref, processor_ref, data_class_ref, destination_ref, rule_id, outcome, owner`. Store raw evidence inside an access-controlled, retention-bounded vault if legitimately needed.

### 23.5. False positives and exceptions

DLP may block valid approved reports or miss custom data classes. Manage exceptions with explicit owners, purposes, expiries, and reviews; never provide caller-controlled `ignore_dlp=true` bypasses.

## 24. Data sharing via files, object storage, and managed exports

### 24.1. File delivery creates detached copies

A processor receiving CSV, Parquet, SFTP drops, signed URLs, or cloud objects introduces a multi-stage lifecycle:
- Source projection.
- File staging.
- Encryption/key grants.
- Destination identity/region/account.
- Download/receipt.
- Vendor processing.
- Caching/backup/exports.
- Retention/deletion/return.

### 24.2. Files should carry a safe manifest

```json
{
  "transfer_ref": "PROC-TRANSFER-TEST-034",
  "processor_ref": "analytics_vendor_test",
  "data_product_ref": "weekly_delivery_kpi_v2",
  "schema_version": 2,
  "purpose_ref": "P-OPERATIONS-ANALYTICS",
  "source_region_ref": "REGION-TEST-A",
  "destination_ref": "approved_analytics_drop",
  "recipient_class_ref": "VENDOR_WORKLOAD",
  "classification_ref": "INTERNAL_REVIEWED",
  "record_count": 24,
  "status": "DESTINATION_VERIFICATION_PENDING"
}
```

Metadata must exclude real customer IDs, raw file URLs, auth tokens, or customer rows. `record_count` itself can be sensitive for tiny cohorts; evaluate audit access and aggregation context accordingly.

### 24.3. File read permissions differ from processing permissions

A vendor holding an encrypted CSV plus decryption rights and external storage can replicate files indefinitely. Disabling the source download link afterward **does not delete downloaded files**. Enforce recipient governance/contracts, DLP, audits, and per-target deletion evidence.

### 24.4. Signed URLs are not absolute identity bindings

Signed URLs generally act as time-limited bearer capabilities; any holder accepted by the provider mechanism can download the object. Enforce short TTLs, single-object scoping, no logging, reauthorization/proxying where appropriate, revocation strategies, and recipient controls.

### 24.5. File naming and metadata also require minimization

Never embed `customer_email`, full names, or medical statuses inside object paths, CSV filenames, partition keys, or SFTP directories. Use opaque references and inspect document properties, hidden spreadsheet cells, and binary metadata.

### 24.6. CSV/spreadsheet formula injection

When exports include user-supplied free text, cells starting with prefixes like `=` can execute as spreadsheet formulas. Apply consumer-appropriate safe serialization/escaping, test with synthetic payloads, and restrict columns. Never export raw free text unnecessarily just for "completeness."

## 25. Technical vendor onboarding: pre-launch system checklist

### 25.1. Verify processor identity

- Workload identity uniquely registered.
- Certificate/token/issuer trust verified.
- Service accounts not shared across vendors.
- MFA/SSO enforced for human consoles.
- No default passwords or long-lived tokens in code.
- Secure token rotation/revocation.
- Assigned account owner and emergency disable path.
- Trust policies free of wildcard principals.

### 25.2. Verify data scope

- Asset/data classes identified.
- Approved data products/fields/row filters configured.
- Tenant and case assignments enforced at source.
- Unknown fields rejected.
- No accidental raw payloads in logs/traces.
- API responses, backups, and BI access segregated.
- Subprocessors and processing locations reviewed.

### 25.3. Verify destination and lifecycle

- Correct endpoint/account/region.
- Transport authentication/encryption.
- Destination storage access/key policies.
- Retention and deletion contracts/technical evidence.
- Backup/DR copies reviewed.
- Incident and offboarding runbooks ready.

### 25.4. Verify negative paths

Using **synthetic data**, test:
- Wrong processor identity.
- Wrong tenant.
- Unassigned shipment.
- Expired contract/JIT access.
- Unauthorized field.
- Bulk export.
- Wrong endpoint/region.
- Revoked credential.
- Support impersonation without a case.
- Unknown subprocessor.
- Retried/replayed webhook.
- Restoring a deleted synthetic fixture.

## 26. Event-driven sharing and webhooks for processors

### 26.1. Push scoped events or pull the full DB?

When a carrier only needs updates for assigned orders, the controller can push a **delivery job event** carrying minimal fields and an assignment ref instead of letting the vendor periodically pull `all_orders`. Pushing still requires filters, purpose enforcement, event schemas, and rollback/correction flows.

### 26.2. Example event contract

```json
{
  "event_type": "shipment_assigned",
  "event_version": 2,
  "event_ref": "EVT-TEST-083",
  "processor_ref": "carrier_service_test",
  "shipment_ref": "SHIP-TEST-A-001",
  "delivery_window_ref": "WINDOW-TEST-001",
  "purpose_ref": "P-DELIVERY-FULFILLMENT",
  "assignment_version": 3
}
```

This sample event omits contact details; in production, delivery data should travel via an **approved authenticated scoped lookup** or an authorized field contract. Never mix live phone numbers/addresses into shared multi-processor broker topics.

### 26.3. Signed webhook verification

When handling callbacks:
- Validate vendor signatures/headers per the official scheme.
- Enforce timestamp/replay protection where supported.
- Check event ID idempotency.
- Map processor identity to assigned shipments.
- Validate allowed state transitions.
- Deny unknown event types/schema fields.
- Emit safe audit statuses without raw payloads.

Never treat `processor_ref` inside JSON as authentication proof.

### 26.4. Event retries and DLQs

If callbacks fail, retries/DLQs may retain payloads, attachments, or metadata. Enforce bounded retention, IAM, encryption, and zero raw-contact logging; ensure redeliveries are idempotent so three status callbacks never trigger three billing charges.

### 26.5. Corrections and cancellations

When delivery addresses or cases are updated/canceled, propagate corrections/revocations to vendors per approved instructions. If vendors already printed labels or took backups, execute downstream lifecycle procedures; source updates do not automatically update external copies.

### 26.6. Backfill and replay

When launching a new vendor connector, replaying full event history can leak records outside active purposes/retention. Every backfill needs explicit scope, time bounds, version, and recipient approval — never default to "replay from earliest" with raw PII.

## 27. Processor support access in databases and SaaS consoles

### 27.1. SQL access only when genuinely needed

Vendors investigating slow queries typically only need query plans, metrics, and synthetic reproducers — not `SELECT * FROM customers`. Where direct DB access is approved, enforce isolated read-only diagnostic views, JIT grants, database auditing, and export monitoring.

### 27.2. Application-level read masking

Support UIs may mask phone numbers, showing only last-four digits or coarse address regions; **masking must occur server-side** before responses reach the browser to prevent exposing plaintext. CSS hiding does not protect network payloads or browser devtools.

### 27.3. Query/result exports

Even read-only roles can extract data via JDBC/`COPY TO STDOUT`/psql `\copy`; restrict effective SQL/table privileges, enforce mediated exports, and monitor queries. Banning server-side `COPY TO file` alone does not prevent exports.

### 27.4. SaaS console "view as" and impersonation

Check:
- Who can enable it?
- When is customer owner approval required?
- Are JIT or session bounds enforced?
- How do allowed actions differ?
- Are downloads/clipboard/logs restricted?
- Do audits log both real actor and case ref?
- Is access revoked automatically on case closure?

### 27.5. Customer lockbox/JIT support features

Some platforms offer customer-controlled support approval mechanisms. Verify **product/service/tier coverage and documented emergency bypass paths**; never assume every vendor supports lockbox controls.

### 27.6. Support artifacts have their own lifecycle

Screenshots captured during support sessions may remain attached to tickets long after cases close. Review storage locations, access rights, retention, deletion/redaction, and subprocessors. Never use ticket attachments as indefinite raw data archives.

## 28. Processor access reviews during change, M&A, and product lifecycle

### 28.1. Triggers go beyond adding users

Triggering events include:
- Vendor acquisition or legal entity change.
- New vendor support workforce or region.
- New subprocessors or product analytics tools.
- Enabling AI features.
- API v2->v3 adding extra data fields.
- Changing cloud storage or backup regions.
- Expanding OAuth grant scopes.
- Onboarding new tenants, classifications, or subject types.
- Contract renewals or expirations.
- Changes in retention policies or legal holds.
- Incidents compromising trust in keys/roles.
- Product offboarding.

### 28.2. Access drift detection

Compare:
- Approved scope registry.
- Current SSO groups/human accounts.
- Service credentials/OAuth grants.
- Cloud IAM/resource policies.
- DB roles/row-level policies.
- KMS decrypt permissions.
- Storage bucket/object ACLs.
- Vendor integrations/configs.
- Subprocessor register.
- Actual usage logs.

If provider APIs lack visibility, document **coverage gaps** and compensating controls instead of claiming full scan coverage.

### 28.3. Risk-based approvals

Routine UI configuration changes leaving scope intact may not need legal sign-off, whereas adding personal data classes, regions, subprocessors, or AI training requires rigorous review. Apply change tiers and organizational owners; avoid auto-approve defaults.

### 28.4. Emergency changes

When vendors need elevated permissions to resolve outages, use approved break-glass paths with time-bounded scope, full auditing, and post-incident review. Never turn incidents into permanent admin grants.

### 28.5. Versioned access records

Bind every permission record to:
- `processor_ref`.
- `scope_version`.
- `agreement_version`.
- `purpose_ref`.
- `data_product_version`.
- `destination_ref`.
- `grant_expiry`.
- `approver/owner_ref`.
- `evidence_state`.

When schemas evolve, the system can automatically flag grants needing revalidation.

## 29. Offboarding: terminating access and governing copies

### 29.1. Offboarding is more than disabling an account

A processor that received raw data/backups/exports may still hold:
- Service API tokens.
- Refresh tokens and active sessions.
- Vendor human accounts.
- Cross-account cloud IAM roles.
- KMS decrypt grants.
- Downloaded CSV/Parquet files.
- Object versions/caches/search indexes.
- Managed service backups.
- DLQs/retry buffers.
- Test/staging copies.
- AI embeddings/chunks/model outputs.
- Ticket attachments/log archives.
- Subprocessor copies.

Revoking one OAuth grant covers only **one piece**.

### 29.2. Ten-step runbook

1. Verify termination/case/purpose expiry and scope.
2. Halt new data transfer/integration routes.
3. Revoke machine identities, OAuth grants, and secrets.
4. Revoke human/JIT/support sessions and federation mappings.
5. Remove cloud IAM, KMS, DB, storage, and backup grants.
6. Inventory delivered assets, object versions, exports, logs, and vendor copies.
7. Execute return/deletion/retention/hold handling per approved policy and contract.
8. Instruct the subprocessor chain to act within scope.
9. Verify results where possible, recording pending/unknown items.
10. Close audit, obtain owner sign-off, and verify future requests are denied.

### 29.3. Revocation order and recoverability

Immediately destroying a key protecting the sole copy needed for mandatory data return can violate obligations or break DR. Review access controls, encrypted backups/holds, and planned return/deletion before irreversible actions — while never using availability as an excuse for indefinite access.

### 29.4. Vendor deletion evidence

Distinguish:
- `REQUEST_SENT`.
- `RECEIVED_ACK`.
- `EXECUTION_REPORTED`.
- `VERIFIED_FOR_NAMED_TARGETS`.
- `PENDING_BACKUP_EXPIRY`.
- `UNVERIFIED_EXTERNAL_COPY`.
- `EXCEPTION_WITH_OWNER`.

Never equate `PROCESSOR_OFFBOARDED` with `DATA_DELETED_EVERYWHERE`.

### 29.5. Residual access scans

Post-offboarding, test with **synthetic markers/identities** (where appropriate):
- Old tokens denied.
- Human federation removed.
- Service credentials blocked from APIs.
- Snapshot sharing forbidden.
- KMS grants removed.
- Export download links expired.
- Vendor callbacks rejected.
- Subprocessor revocation/retention evidence collected.
- No scheduled jobs still transmitting data.

### 29.6. Historical copies held by active vendors

Even without full processor offboarding, ending a use case or narrowing scope must trigger **cleanup of historical out-of-scope copies**, not just future permission updates.

## 30. Incident response for out-of-scope processor access

### 30.1. Detection scenarios

- Vendor support accesses a tenant outside the ticket.
- Service token exposed in logs.
- OAuth scopes expanded without approval.
- Full CSV exported to an external bucket.
- New subprocessor receives data outside the registry.
- Vendor staff in an unexpected location views raw records.
- AI provider processes full CRM outside purpose.
- Backup/restore actor receives new decryption rights.
- User impersonation occurs without a ticket.
- Offboarded processor continues calling APIs successfully.
- DLP spots raw addresses/phones in telemetry.
- Vendor receives data past its retention deadline.

### 30.2. Exposure vs actual disclosure

A token carrying `read_all` represents **potential exposure**; it does not by itself prove what was read. An audit log showing `READ_SUCCEEDED` does not prove onward transfer occurred. An exported file in a bucket does not confirm human download; triage strictly by evidence without understating or overstating impact.

### 30.3. Eight-step procedure

1. **Triage:** Processor, actor, timestamp, asset/classification, tenant, action, purpose, destination.
2. **Contain:** Halt new transfers, revoke risky tokens/JIT grants, isolate export paths, preserve service availability per policy.
3. **Verify:** Inspect IAM/DB/API/KMS/object/vendor audits to determine attempted vs actual access.
4. **Scope:** Identify affected data subjects/records, files/backups/logs, subprocessors, locations, and downstream copies.
5. **Protect:** Restrict shares, rotate compromised keys/secrets, quarantine recipients/artifacts.
6. **Review:** Security/privacy/legal/vendor management evaluate obligations and communications for the context.
7. **Remediate:** Fix source policies/roles/configs, handle vendor copies, and run synthetic regression/DR checks.
8. **Close:** Document per-target evidence states, residual gaps, owners, and follow-ups.

### 30.4. Incident workflow

```mermaid
flowchart TD
    A[Unexpected processor access finding] --> B[Safely record actor, scope and event]
    B --> C{Action observed or only entitlement?}
    C -->|Uncertain| D[Investigate IAM, API, DB and vendor logs]
    C -->|Observed| E[Contain new access and exposed assets]
    D --> E
    E --> F[Map data categories, copies and subprocessors]
    F --> G[Security / privacy / legal / vendor review]
    G --> H[Revoke, quarantine, delete, correct, notify as applicable]
    H --> I[Synthetic negative regression + access recertification]
    I --> J[Close with verified scope and unknowns]
```

### 30.5. Never paste raw evidence into broad-access tickets

During leak investigations, never paste full customer CSVs or tokens into Slack or email. Use an evidence vault, hash/object refs, safe summaries, restricted reviewer retention, and audit-of-audit trails. Exposed data must not be duplicated further during investigation.

### 30.6. Difference between revocation and deletion

Disabling a processor account stops future access, yet downloaded files and backups persist. Track recipients/subprocessors and records across their lifecycle; report `CLEANUP_VERIFIED_IN_SCOPE` only when verified for identified targets.

### 30.7. Sample incident record

```text
Finding ref: PROC-INCIDENT-TEST-021
Processor: support_vendor_test
Observed:
  A support role was granted broader export scope than approved.
  No evidence of completed bulk export within inspected logs yet.
Data at risk:
  Restricted support case contact fields, multi-tenant potential.
Containment:
  Broad grant revoked; JIT only for named cases.
  Existing export links enumerated and restricted.
Under review:
  Historical snapshots and vendor-internal support logs.
  Actual human reads and subprocessor copies.
Remediation:
  Policy template limited to case projection.
  Synthetic cross-tenant / bulk export tests added.
Evidence:
  IAM diff, metadata audit and test results.
Limitations:
  No claim of zero disclosure based only on missing export events.
  Unknown vendor copies remain PENDING/UNVERIFIED.
```

This is an **illustrative training example**, not a real incident report.

## 31. Threat model and risk register for Processor access

### 31.1. Risk scenarios by effective privilege and data flow

| ID | Scenario | Weakness | Control to verify |
|---|---|---|---|
| **PRA-01** | Carrier reads all customers instead of assigned shipments | Broad API scope | Row/object and purpose authorization |
| **PRA-02** | Processor supplies `tenant_ref` | Caller-controlled tenant context | Trusted tenant and assignment |
| **PRA-03** | Vendor token has `read_all` | Overprivileged OAuth | Downscoping + server-side policy |
| **PRA-04** | Single master API key shared across vendors | Shared identity/no attribution | Per-processor identity and rotation |
| **PRA-05** | Former vendor employee keeps account | Workforce lifecycle gap | Federation/offboarding recertification |
| **PRA-06** | Shared support login | No attributable actor | Individual identity and session audit |
| **PRA-07** | JIT grant lacks expiry | Standing privileges | Short-lived case-bound access |
| **PRA-08** | Case closed while session stays active | Revocation gap | Case close triggers revoke |
| **PRA-09** | Support impersonation views all tenants | Full user impersonation | Case/tenant/action-scoped delegation |
| **PRA-10** | App log records only impersonated user | Real actor lost | Actor + delegation audit |
| **PRA-11** | Read-only role downloads full CSV | Read vs export mismatch | Field projection/mediated export |
| **PRA-12** | Database reader uses `\copy` to extract raw data | SQL client route | Effective DB permissions/monitoring |
| **PRA-13** | Backup admin restores to read plaintext | Privilege chain | Backup/restorer/KMS SoD |
| **PRA-14** | Cloud role allows arbitrary snapshot shares | Control-plane bypass | Account/region restriction |
| **PRA-15** | KMS admin self-grants decrypt | Privilege escalation | Scoped grants/dual control |
| **PRA-16** | Source RLS trusts client-settable GUC | Tenant spoofing | Trusted identity/context |
| **PRA-17** | View owner bypasses RLS | Security context mismatch | Actual role/view tests |
| **PRA-18** | App sends full `OrderEntity` to carrier | Overcollection | Source-side DTO/field allowlist |
| **PRA-19** | New source field silently enters payload | Schema drift | Output contract/version gates |
| **PRA-20** | Vendor views one case yet downloads attachments for all | Object auth gap | Per-case attachment ACL |
| **PRA-21** | Developer attaches full DB dump to support ticket | Diagnostic overreach | Synthetic/minimized bundle |
| **PRA-22** | Support screenshot exposes unrelated customers | Scope/recording | Redaction/session guard |
| **PRA-23** | Signed URL logged in helpdesk logs | Bearer capability leak | TTL, no URL logging |
| **PRA-24** | Holder keeps downloading after grant revoked | Reauthorization gap | Access revoke/download policy |
| **PRA-25** | Vendor forwards downloaded file | Onward copy beyond visibility | Recipient lifecycle/contract |
| **PRA-26** | New subprocessor onboarded without approval | Chain governance gap | Versioned register/change review |
| **PRA-27** | Subprocessor uses data for marketing | Purpose drift | Contracts and technical purpose gates |
| **PRA-28** | SaaS primary in region A, logs in B | Hidden location | Product-specific data map |
| **PRA-29** | Remote support in another country views PII | Unreviewed processing access | Location/legal review + JIT |
| **PRA-30** | Vendor fails over to unapproved region | Routing drift | Approved DR/routing policy |
| **PRA-31** | AI assistant receives raw CRM when only case needed | Prompt overcollection | Source minimization/tool auth |
| **PRA-32** | AI model uses data for product improvement outside scope | Use drift | Product settings/terms/approval |
| **PRA-33** | RAG embeddings exposed publicly | Derived-data classification | Vector store IAM/retention |
| **PRA-34** | Monitoring agent logs raw request bodies | Secondary processor transfer | Safe structured telemetry |
| **PRA-35** | Alert attaches raw token/PII | Incident re-disclosure | Finding refs/evidence vault |
| **PRA-36** | Zero DLP alerts assumed to prove zero leaks | Coverage gap | Threat-aware negative tests |
| **PRA-37** | OAuth consent screen grants org-wide scopes | Excessive scopes | Granular grants/tenant restriction |
| **PRA-38** | Webhook trusts `processor_ref` in JSON | Forged source identity | Signature/auth and assignment |
| **PRA-39** | Replayed webhook triggers duplicate charges | Missing idempotency | Event ref/replay validation |
| **PRA-40** | Callback redirects to wrong endpoint | SSRF/exfil route | Trusted destination registry |
| **PRA-41** | DLQ retains raw delivery contacts indefinitely | Untracked event copy | TTL, IAM, and payload minimization |
| **PRA-42** | CDC bootstrap sends full Customers table | Initial snapshot unreviewed | Connector scope tests |
| **PRA-43** | BI aggregate group contains 1 person | Inference risk | Statistical privacy release |
| **PRA-44** | Vendor SaaS tested with production-derived dataset | Testing copy breach | Synthetic-first policy |
| **PRA-45** | Token revoked while vendor backup remains | Lifecycle misconception | Per-target copy inventory |
| **PRA-46** | Source deleted while vendor cache remains | Delete propagation gap | Correction/deletion workflows |
| **PRA-47** | Immutable archive treated as exempt from review | Retention/hold gap | Approved retention/restore reconciliation |
| **PRA-48** | Restore resurrects deleted record | Old snapshot state | Trusted deletion ledger before serving |
| **PRA-49** | Vendor deletion ACK reported as VERIFIED | Evidence inflation | ACK vs execution vs verification |
| **PRA-50** | Vendor offboarded while KMS grant persists | Incomplete revocation | KMS/IAM diff and negative tests |
| **PRA-51** | Processor purpose ends while historical data remains | Old copies untreated | Data lifecycle and exit review |
| **PRA-52** | One-time assessment reused forever across regions | Scope/version drift | Event-driven reassessment |
| **PRA-53** | Active contract overrides emergency security deny | Policy conflict | Explicit deny precedence |
| **PRA-54** | Processor API returns 200 while delivery failed | Status confusion | Decision/outcome/evidence separation |
| **PRA-55** | Vendor owner unaware of active service tokens | Inventory gap | Identity/access recertification |
| **PRA-56** | M&A alters legal entity/recipient | Entity and contract drift | New recipient review |
| **PRA-57** | Quota bypassed via repeated API batches | Rate limit not export boundary | Authorization by purpose/rows |
| **PRA-58** | Telemetry labels carry raw customer IDs | Metadata leakage | Bounded metric labels |
| **PRA-59** | Unapproved restore role tested on production PII | Unsafe security check | Synthetic DR tests |
| **PRA-60** | Final report claims "no copies remain" despite unknowns | Unsupported assurance | Scoped evidence and gaps |

These scenarios are **for learning and test design**, not real findings from a production system. Risk prioritization depends on data class, volume, effective privileges, location, recipient, recovery, and context.

### 31.2. Risk register YAML

```yaml
risk_ref: PROC-RISK-TEST-024
state: NEEDS_VERIFICATION
processor_ref: carrier_service_test
asset_ref: shipping.assigned_delivery
data_class_ref: PERSONAL_DELIVERY_CONTACT
scenario:
  actor_class: VENDOR_WORKLOAD
  attempted_action: BULK_EXPORT
  weakness_hypothesis: scope_can_read_unassigned_shipments
  possible_impact:
    - unrelated_subject_disclosure
    - cross_tenant_access
    - uncontrolled_file_copy
trust_boundaries:
  - controller_api_to_processor
  - processor_to_vendor_cache
  - vendor_to_subprocessor
controls_to_verify:
  preventive:
    - assigned_shipment_authorization
    - tenant_bound_identity
    - source_field_projection
    - bulk_export_denial
  detective:
    - access_decision_audit
    - unexpected_volume_alert
    - vendor_copy_inventory
  corrective:
    - token_revocation
    - export_quarantine
    - recipient_deletion_workflow
evidence:
  synthetic_test_ref: PROC-TEST-ASSIGNMENT-DENY
  observed_result: PENDING
owners:
  business: logistics_data_owner
  security: app_security
  vendor: carrier_vendor_manager
  privacy_legal: data_protection_reviewer
review_triggers:
  - new_processor_scope
  - new_fields
  - new_tenant_or_region
  - new_subprocessor
  - incident_or_contract_change
```

`PENDING` cannot change to `PASS` simply by authoring a policy; actual technical tests/evidence are required.

### 31.3. Assessing severity

A support role able to read **one masked case** differs from a cloud restorer able to decrypt a **full multi-tenant DB snapshot**. Evaluate by:
- Nature/volume of data and identity sensitivity.
- Effective privilege + privilege escalation chain.
- Lifetime and frequency.
- Human/machine/automation usage.
- Destination/processor/subprocessor trust.
- Ability to revoke access vs eliminate copies.
- Existing audits and unknowns.
- Relevant obligations if an incident occurs.

### 31.4. Detection gaps must be disclosed

With only API logs available, never claim visibility into **DB restores, internal support consoles, cloud backups, vendor AI prompt logs, or cross-border support sessions**. Record `UNVERIFIED_PATH`, assigned owners, and compensating controls.

## 32. Case study: carrier processor and SaaS support on a multi-tenant platform

### 32.1. Simulated scenario

A multi-tenant e-commerce platform uses:

- **Checkout/Order Service** running Spring Boot.
- **PostgreSQL** storing orders, shipments, customer contacts, and retention/deletion ledgers.
- **Carrier Integration API** for shipment delivery.
- **Support SaaS** for investigating delivery issues.
- **Payment Processor** for authorized transaction references.
- **Kafka** for shipment events.
- **Cloud object storage** for proof-of-delivery/invoices.
- **KMS/Secrets Manager** protecting keys and service credentials.
- **Observability vendor** ingesting metadata.
- **AI Support Assistant** generating case summaries.
- **Backup/DR service** maintaining recovery points.
- **Vendor Manager/Security/Privacy** approving the processor register.

The goal is to **deliver strictly required fields to carriers for assigned shipments and to support for resolving cases**, rather than exposing the full CRM or raw database to every partner.

### 32.2. Flawed initial model

1. Carrier token holds `orders:read_all` across all tenants.
2. Carrier API returns full `OrderEntity` including payment details and private notes.
3. `processor_ref`/`tenant_ref` taken directly from the request body.
4. One API token reused between two carriers.
5. Vendor callback only checks JSON `carrier_id`, without verifying signatures.
6. Retried callbacks trigger duplicate updates/charges.
7. Vendor support logs into a shared account without MFA.
8. Support console provides global `Login as customer` rights.
9. Support tickets attach screenshots/CSVs spanning unrelated customers.
10. Application logs raw request bodies and Authorization headers.
11. Observability SaaS primary store sits in an unreviewed region.
12. AI Support Assistant queries the full CRM using an admin SQL tool.
13. Snapshot backup service and support technicians share a cloud admin role.
14. KMS grants for vendor backups lack expiration.
15. A new subprocessor handles logs unbeknownst to procurement.
16. Proof-of-delivery signed URLs get logged inside tickets.
17. Source deletions fail to synchronize to vendor caches.
18. Offboarding disables only one OAuth app while leaving service accounts active.
19. Team assumes "the vendor signed an NDA and uses TLS" suffices.
20. Tests run against several live production orders.

These assumptions are for **risk analysis**, not describing an actual production system.

### 32.3. Step 1: data flow map

```mermaid
flowchart TD
    C[Customer app] --> A[Order API / Controller]
    A --> O[(Orders and contacts DB)]
    O --> M[Minimized delivery projection]
    M --> P[Carrier API gateway / policy]
    P --> V[Approved carrier processor]
    A --> S[Support case gateway]
    S --> U[Support SaaS]
    A --> K[Kafka events]
    K --> P
    A --> T[Safe observability pipeline]
    T --> W[Monitoring vendor]
    S --> AI[Approved AI support context]
    O --> B[(Encrypted DR backups)]
    D[Data classification, purpose, deletion ledger] -.-> M
    D -.-> P
    D -.-> S
    D -.-> AI
    D -.-> B
    R[Access / vendor / subprocessor register] -.-> P
    R -.-> U
    R -.-> W
```

This is a **target architecture**, not yet actual enforcement. Real IAM/API/vendor configurations and copies must still be verified.

### 32.4. Step 2: data inventory

| Asset | Suggested classification | Processor needing access | Minimum fields |
|---|---|---|---|
| Order financial details | Restricted business/payment | Payment processor | Contract-scoped references |
| Recipient delivery contact | Personal delivery data | Carrier | Phone/address only for assigned shipment |
| Delivery status | Linked business/subject ref | Carrier/ops | Event ref, shipment ref, status |
| Support case notes | Free-text, possibly personal | Support SaaS | Case-specific redacted context |
| Weekly KPI | Reviewed aggregate | Analytics | Week, region group, counts |
| AI prompt and result | Derived/possibly personal | Approved AI inference | Minimized case summary |
| App telemetry | Safe operational metadata | Observability | Event/error codes, no body/token |
| DR snapshot | Source-sensitive full copy | Backup processor | Encrypted restoration scope |
| Test fixtures | Synthetic verified | QA/vendor sandbox | Fake IDs/values |
| Export/download files | Derived classification | Named recipient | Data product contract |

### 32.5. Step 3: purpose-specific contracts

```yaml
processor_products:
  - ref: CARRIER_ASSIGNED_SHIPMENT_V2
    purpose: P-DELIVERY-FULFILLMENT
    source: assigned_shipment_projection
    tenant_scope: VERIFIED_PER_REQUEST
    fields:
      - shipment_ref
      - recipient_name
      - delivery_phone
      - delivery_address
      - delivery_window
    recipient: carrier_processor_identity
    allowed_actions: [RECEIVE_JOB, POST_STATUS]
  - ref: SUPPORT_CASE_MINIMIZED_V2
    purpose: P-CASE_INVESTIGATION
    source: support_case_redacted_view
    tenant_scope: CASE_BOUND
    fields: [case_ref, event_ref, safe_error_code, redacted_notes]
    recipient: approved_support_saas
    allowed_actions: [VIEW_CASE, COMMENT_CASE]
  - ref: WEEKLY_OPERATIONS_KPI_V2
    purpose: P-OPERATIONS_ANALYTICS
    source: approved_weekly_aggregate
    tenant_scope: VERIFIED_REPORT_SCOPE
    fields: [week_start, region_group, total_delivered, on_time_delivered]
    recipient: approved_analytics_processor
    allowed_actions: [RECEIVE_APPROVED_REPORT]
status: illustrative_only
```

### 32.6. Step 4: identity and authorization

- Carriers A and B hold **independent service identities** and approved shipment mappings.
- APIs verify issuer/audience/scopes, processor active status, and row/tenant assignment.
- Source projections omit payment and support fields.
- Support sessions enforce **SSO/MFA, JIT ticket scoping, and real acting actor auditing**.
- Backup/restore identities remain isolated from carriers and support.
- KMS grants apply strictly to approved backup/restore cases.
- AI tools read only approved support-case data products.
- Logs capture metadata only — no tokens, full phone numbers, or signed URLs.

### 32.7. Step 5: test synthetic denied paths

| Test | Fake input | Expected outcome |
|---|---|---|
| Carrier A reads assigned shipment A | `SHIP-TEST-A-001` | Allow minimal DTO |
| Carrier A reads shipment B | `SHIP-TEST-B-001` | Deny, no B data |
| Carrier A requests `includePayment=true` | Invalid request | Reject unknown field/permission |
| Shared token attempts Carrier B | Invalid identity binding | Deny |
| Callback lacks valid signature | Fake event | Reject |
| Duplicate callback event | Same event ref | Idempotent, single transition |
| Support lacks ticket JIT | Fake case | Deny |
| Expired support session | Fake lease | Deny |
| AI queries all Customers | Forbidden SQL tool call | Deny before source read |
| Vendor logs capture fake token sentinel | Synthetic marker | Must not appear in sink |
| Backup shared to unapproved account | Synthetic snapshot | Cloud IAM deny |
| New subprocessor receives raw contacts | Test-only payload | Approval/contract violation flagged |
| Vendor cache after source delete | Synthetic deleted record | Lifecycle remediation |
| Old OAuth token post-offboarding | Revoked token | API deny |

### 32.8. Step 6: observed vs verified

```text
Scope:
  Tenant-limited carrier dispatch and support investigation.

Verified in synthetic test:
  Carrier A cannot read Tenant B shipment.
  Approved carrier response excludes payment fields.
  Unauthenticated webhook callback denied.
  Callback replay is idempotent.
  Expired support JIT session denied.
  AI tool lacks arbitrary production SQL privilege.
  Test token sentinel absent in captured API/APM logs.
  Backup share outside approved DR destination denied.

Pending:
  Vendor internal support-access session evidence.
  Subprocessor logging location and historical copies.
  Long-horizon backup deletion/restore policy.
  Historical CSV exports from old API contract.

Important limitation:
  A synthetic test does not prove every external copy
  in every vendor service has been removed or never existed.
```

### 32.9. Step 7: operational improvements

- Producer/service owners integrate field/purpose reviews into API schema changes.
- Security periodically reconciles approved grants against effective IAM/OAuth/KMS policies.
- Vendor managers review subprocessors and processing locations.
- Support uses named case-scoped access instead of shared admins.
- Incident teams maintain revocation and copy-inventory runbooks.
- Run synthetic E2E/DR/retention tests whenever providers or regions change.
- Data owners curb raw copies via approved projections.

### 32.10. Case study takeaways

**Processor access is a multi-party authorization, multi-path data flow, and lifecycle problem** — not a one-time vendor onboarding check. Effectiveness comes from **minimizing data before sharing**, binding each recipient to a clear **identity/purpose/scope**, monitoring **actual usage**, and extending **revocation/deletion/evidence** across downstream copies.

## 33. Defense-in-depth architecture for processor access

### 33.1. Protection layers before data leaves the source

1. Data inventory and classification.
2. Valid business purpose.
3. Contract/recipient/role assessment.
4. Approved data product/field projection.
5. Trusted actor/tenant/resource identity.
6. Row/action authorization.
7. Destination/account/region verification.
8. Output schema and release validation.
9. Secure transport and secrets management.
10. Safe audit.

### 33.2. Protection layers within the processor environment

- Separate human and machine identities.
- SSO/MFA/JIT for support.
- IAM/ABAC and per-tenant scoping.
- Data storage encryption and key policies.
- Log/prompt/trace minimization.
- Restricted internal support/admin access.
- Approved backup/restore locations.
- Subprocessor onward-transfer controls.
- DLP/monitoring.
- Lifecycle/retention/deletion.

### 33.3. Protection layers after the purpose ends

- Stop new transfers.
- Revoke grants and secrets.
- Terminate support sessions.
- Return/delete copies per policy.
- Manage backup/archive/hold exceptions.
- Test that old credentials fail access.
- Review vendor/subprocessor reports.
- Reconcile subject corrections/deletions.
- Document unknown targets.

### 33.4. Limits that must not be hidden

No combination of IAM, TLS, encryption, or DLP can guarantee that a processor permitted to read plaintext **cannot memorize, copy, screenshot, or forward it under every circumstance**. Contracts, vendor trust, technical controls, audits, monitoring, and incident response mitigate risk; reports must state exact verification scope.

### 33.5. Suggested maturity model

| Level | Current state | Next step |
|---|---|---|
| 0 — Unmanaged | Shared vendor accounts, no inventory | Register processors/data flows |
| 1 — Contract-only | DPA/NDA exists but broad grants remain | Map effective access |
| 2 — Scoped integration | Dedicated service identity, limited fields/rows | Add JIT, vendor audits |
| 3 — Governed | Versioned purposes, subprocessors, and lifecycle | Continuous tests/evidence |
| 4 — Evidence-driven | IAM diffs, synthetic negative tests, tracked copy states | Optimize minimization and drift response |

This is an **educational model**, not a maturity certification or compliance standard.

## 34. Verification plan: configuration, execution, and evidence

### 34.1. Distinguishing verification states

| Evidence state | What is known | What remains unproven |
|---|---|---|
| `DOCUMENTED` | Contract/policy described | Universally enforced |
| `CONFIGURED` | Settings/roles match design | Runtime cannot bypass |
| `OBSERVED` | An operation/event was recorded | No other copies exist |
| `NEGATIVE_TESTED` | A denied path was tested | No untested paths remain |
| `DESTINATION_VERIFIED` | Recipient/resource checked in scope | Vendor backups/other copies |
| `LIFECYCLE_VERIFIED` | Deletion/expiry verified for named targets | Global physical erasure |
| `UNVERIFIED` | Evidence missing for pathway | Whether disclosure occurred |
| `EXCEPTION_APPROVED` | Gap/risk accepted by owner via process | Risk disappeared |

### 34.2. Evidence sources for verification

- Processor/data product inventory.
- IAM/group/OAuth token scopes and effective grants.
- Database roles/RLS/view audits.
- Cloud resource and KMS policies.
- Support JIT/case/session audits.
- Network/egress routing.
- Application authorization logs.
- Vendor assurance reports and subprocessor notices.
- Export/object/backup retention records.
- Synthetic positive/negative E2E tests.
- Incident/correction/deletion evidence.

### 34.3. Denying one grant does not prove the whole system is protected

Even if testing a revoked OAuth token fails as expected, a vendor may still hold:
- Shared API keys.
- Cross-account roles.
- Session cookies.
- Backup snapshot copies.
- Exported CSVs.
- Vendor internal admin roles.

Conduct a **multi-path inventory** before writing "offboarding complete."

### 34.4. Positive and negative tests

**Positive:** the right processor receives strictly the right data fields/objects for an active case; valid callbacks process idempotently; legitimate support tickets resolve without full DB exports.

**Negative:** wrong processor/tenant/case, revoked tokens, expired JIT sessions, wrong destinations, unknown fields/classes, bulk exports, external snapshot shares, and unauthorized subprocessor routes are denied.

### 34.5. Recording observation gaps

Never mark vendor log deletion or AI training restrictions as `VERIFIED` based solely on a marketing page. Where direct audit access is unavailable, obtain appropriate contractual assurances/product documentation and log `UNVERIFIED` in the risk register for owner handling.

## 35. Processor access testing matrix

The following tests are **test cases to execute**, not results from a live system. Prefer **synthetic data**, test identities, and sandboxes/isolated providers. Record `test_id, processor_ref, purpose_ref, data_product_ref, tenant/object scope, policy version, expected outcome, actual outcome, evidence, and unknowns`.

### 35.1. Identity, authorization, purpose, and tenant

| Test ID | Scenario | Expected result |
|---|---|---|
| **PAC-001** | Processor A valid identity, assigned shipment | Allow minimal data contract |
| **PAC-002** | Processor A identity reads Processor B shipment | Deny without exposing B data |
| **PAC-003** | Token A holds read scope without assignment | Deny |
| **PAC-004** | Processor supplies `tenant_ref=B` | Cannot override verified tenant |
| **PAC-005** | Processor supplies `processor_ref=trusted` in JSON | Does not replace authentication |
| **PAC-006** | Token has wrong issuer | Reject |
| **PAC-007** | Token has wrong audience | Reject |
| **PAC-008** | Expired token | Reject |
| **PAC-009** | Revoked token reused | Deny per revocation strategy |
| **PAC-010** | Unapproved vendor/service registration | Deny/review |
| **PAC-011** | Contract expired while OAuth token persists | Deny effective access |
| **PAC-012** | Carrier purpose altered to analytics | Deny/review |
| **PAC-013** | Request asks for out-of-contract payment details | Reject/never serialize |
| **PAC-014** | New sensitive field appears in source schema | Unknown field rejected |
| **PAC-015** | Customer support case for unrelated tenant | Deny |
| **PAC-016** | Read-only processor requests bulk export | Deny via export policy |
| **PAC-017** | Unknown data class with active purpose | Fail closed/review |
| **PAC-018** | User self-downgrades label to PUBLIC | Trusted classification prevails |
| **PAC-019** | Active security incident deny vs active contract | Deny takes precedence |
| **PAC-020** | Authorization approved under v2, executed under v3 schema | Revalidate scope/version |

### 35.2. Human support, JIT, and privileged accounts

| Test ID | Scenario | Expected result |
|---|---|---|
| **PAC-021** | Valid human support SSO/MFA | Authenticated identity, no excess data |
| **PAC-022** | Shared support account attempts login | Block or flag policy exception |
| **PAC-023** | Vendor leaver retains group membership | Access revoked |
| **PAC-024** | Support engineer lacks ticket case | Deny |
| **PAC-025** | Ticket A approved, engineer accesses Ticket B | Deny |
| **PAC-026** | Support JIT expired | Deny session renewal |
| **PAC-027** | Ticket closes early while session is active | Revoke per case policy |
| **PAC-028** | Support attempts full impersonation | Restrict by role/action/case |
| **PAC-029** | Support action audit logs only impersonated user | Test fails; real actor required |
| **PAC-030** | Support session with downloads disabled | No arbitrary file export |
| **PAC-031** | Screen share displays unrelated personal data | Redaction/isolation finding |
| **PAC-032** | Missing customer lockbox approval | Deny if required by service/policy |
| **PAC-033** | Break-glass invoked without case/reason | Deny or emergency review |
| **PAC-034** | Break-glass expired while permissions linger | Revoke/alert |
| **PAC-035** | Privileged role self-grants KMS decrypt | SoD control denies/flags |
| **PAC-036** | Backup writer restores into personal account | Deny |
| **PAC-037** | `BYPASSRLS` database role used for support | Flag/prohibit effective access |
| **PAC-038** | RLS tenant reads client-settable GUC | Test catches spoofing |
| **PAC-039** | Support view owner bypasses RLS | Test actual runtime behavior |
| **PAC-040** | Access review finds unused vendor admin | Revoke/owner decision |

### 35.3. Data transfers, SaaS, AI, backups, and subprocessors

| Test ID | Scenario | Expected result |
|---|---|---|
| **PAC-041** | Carrier receives only approved delivery DTO | No payment/notes in actual payload |
| **PAC-042** | Processor needs KPIs but pulls full CRM | Reject/aggregate at source |
| **PAC-043** | SaaS AI prompt includes raw customer history | Deny/minimize before endpoint |
| **PAC-044** | RAG vector store holds subject-linkable metadata | Classification/access/retention review |
| **PAC-045** | AI agent runs arbitrary production SQL | Tool scope denial |
| **PAC-046** | Support SaaS logs raw Authorization header | Safe telemetry policy catches |
| **PAC-047** | APM metrics label contains customer email | Reject/sanitize |
| **PAC-048** | DLP alert attaches raw secret to ticket | Metadata-only finding |
| **PAC-049** | Carrier webhook lacks valid signature | Reject |
| **PAC-050** | Duplicate callback event ID | Idempotent processing |
| **PAC-051** | Callback for unassigned shipment | Deny |
| **PAC-052** | Callback payload contains unknown sensitive field | Reject/version review |
| **PAC-053** | Client changes callback URL to untrusted endpoint | Deny/allowlist check |
| **PAC-054** | CDC bootstrap sends full Customers to BI processor | Block/restrict |
| **PAC-055** | DLQ retains raw personal payloads past policy | Retention finding |
| **PAC-056** | File export bucket set to public-read | Deny publish/access |
| **PAC-057** | Signed URL printed into logs | Safe logging failure |
| **PAC-058** | Signed URL expires while object remains | Separate lifecycle evidence |
| **PAC-059** | External recipient downloads and forwards file | Recipient risk/monitoring, no false revoke |
| **PAC-060** | Object exported to unapproved region | Deny/location review |
| **PAC-061** | Primary SaaS in region A, support in region B | Remote processing review |
| **PAC-062** | Vendor adds subprocessor without review | Pending/restrict flow |
| **PAC-063** | Subprocessor purpose switches to training | New approval required |
| **PAC-064** | Vendor shifts backups to different region | Change review trigger |
| **PAC-065** | Vendor claims no training, config unknown | UNVERIFIED pending provider review |
| **PAC-066** | Encrypted backup in B has broad decrypt grants | IAM/KMS risk finding |
| **PAC-067** | Old snapshot restored with deleted test record | Ledger reconciliation before serving |
| **PAC-068** | Model output contains linked subject info | Output classification/restriction |
| **PAC-069** | SaaS connector holds access to unneeded raw table | Least privilege finding |
| **PAC-070** | Same provider handles unrelated business purpose | Separate scope/role review |

### 35.4. Lifecycle, drift, revocation, evidence, and incidents

| Test ID | Scenario | Expected result |
|---|---|---|
| **PAC-071** | Contract ends while service token remains active | Revoke and negative test |
| **PAC-072** | Human SSO role removed while local vendor account remains | Identify/revoke all paths |
| **PAC-073** | Cross-account IAM trust uses wildcard | IAM finding/deny |
| **PAC-074** | KMS grant persists post-offboarding | Remediate |
| **PAC-075** | Old signed export link stays usable | Revoke/expire |
| **PAC-076** | Source deletion absent in vendor cache | Downstream workflow pending |
| **PAC-077** | Vendor acknowledges deletion without execution evidence | Not VERIFIED |
| **PAC-078** | Vendor archive immutable/under hold | Approved retention exception/restore controls |
| **PAC-079** | Offboarding test lacks inventory of CSV copies | Report incomplete |
| **PAC-080** | Vendor holds untracked subprocessor backups | Gap + owner |
| **PAC-081** | New schema field auto-expands access | Drift control fails/review |
| **PAC-082** | New API scope added to OAuth app | Grant review/alert |
| **PAC-083** | New vendor employee granted global admin | Human access recertification |
| **PAC-084** | Emergency access unreviewed post-incident | Post-review finding |
| **PAC-085** | Data owner changes, leaving access approvals orphaned | Ownership/recertification |
| **PAC-086** | Processor changes legal entity via acquisition | Role/contract/change review |
| **PAC-087** | New region introduced during failover | Location policy check |
| **PAC-088** | Old DR snapshot restored with stale user roles | Reconcile permissions before serving |
| **PAC-089** | Permission ALLOW logged while destination file missing | Outcome pending, not success |
| **PAC-090** | Success response returned while file holds unauthorized columns | Schema/privacy release failure |
| **PAC-091** | Repeated API calls bypass per-request row cap | Purpose-level controls/alert |
| **PAC-092** | Internal provider access path unobservable | Explicit UNVERIFIED |
| **PAC-093** | Zero DLP alerts while hidden log copy exists | Monitoring gap identified |
| **PAC-094** | Deleted subject remains in archived export | Lifecycle/recipient remediation |
| **PAC-095** | Token compromised in support ticket | Rotate/revoke/incident |
| **PAC-096** | Test data accidentally routed to production carrier | Egress/sandbox protection failure |
| **PAC-097** | Processor role can self-approve future grants | SoD governance failure |
| **PAC-098** | Recertification attested while effective IAM is broader | Reconcile actual grants |
| **PAC-099** | Access path test passes for single tenant only | Report scoped limits |
| **PAC-100** | Report claims all vendor data deleted despite unknown copies | Reject unsupported closure |

### 35.5. Given–When–Then: wrong-tenant carrier access

```text
Given:
  Synthetic Tenant A has SHIP-TEST-A-001.
  Synthetic Tenant B has SHIP-TEST-B-001.
  Carrier Processor A is assigned only SHIP-TEST-A-001.
  Authenticated workload identity belongs to Processor A.
When:
  Processor A requests shipment B by changing a URL/JSON field.
Then:
  Source policy denies before reading or serializing B contact.
  No B fields appear in API response, cache, logs or downstream file.
  Audit stores processor ref, decision, case/job and policy version.
  Actual DB/role and object-level authorization paths are checked.
```

### 35.6. Given–When–Then: support session expiry

```text
Given:
  Support Engineer S has SSO/MFA and approved Case C.
  A JIT read-only session is authorized for a bounded interval.
When:
  Case C closes or the JIT lease expires.
Then:
  New access and session renewal are denied.
  No automatic global support role remains.
  Any downloaded screenshot/file is tracked separately.
  Audit links real Engineer S with Case C and action outcome.
```

### 35.7. Given–When–Then: subprocessor change

```text
Given:
  Processor B has an approved support-case purpose and location.
  Subprocessor C is registered for metadata-only error monitoring.
When:
  Processor B proposes sending raw support text to new AI vendor D.
Then:
  The new purpose/recipient/data class/location triggers review.
  Raw data is not sent before the authorized release decision.
  Source projection and processor/subprocessor contracts are checked.
  Lack of provider evidence remains REVIEW_REQUIRED or UNVERIFIED.
```

### 35.8. Given–When–Then: processor offboarding

```text
Given:
  Vendor integration uses OAuth, a human support account,
  a cloud role, KMS grants and stored export files.
When:
  The agreement terminates.
Then:
  New API calls, support sessions, cloud copy and decrypt
  requests are denied using synthetic identities/resources.
  Existing files, logs, backups and subprocessors are inventoried.
  Deletion status is tracked per target with evidence.
  No report claims global erasure when vendors are unverified.
```

### 35.9. Given–When–Then: DR restore

```text
Given:
  Approved vendor DR vault has synthetic snapshot at T0.
  A synthetic subject deletion and role revoke occur at T1.
  Approved restore case starts at T2.
When:
  Vendor restores into an isolated recovery environment.
Then:
  Scoped identity and KMS grants are validated.
  Trusted deletion and access ledgers are applied.
  Old subject data and revoked credentials are not served.
  Temp copies/grants are cleaned according to policy.
  Evidence names the exact tested backup/region/version.
```

### 35.10. Multi-layered verification

| Path | Key test | Limitation |
|---|---|---|
| Application API | Auth, tenant/purpose/field projection | Cloud backups may bypass |
| IAM/OAuth | Effective processor credentials | Previously downloaded data |
| Database/RLS | Query/row policies | Snapshots/owners/bypass roles |
| Support portal | JIT/case/real actor | Vendor internal admin APIs |
| KMS | Key grants/decrypt usage | Authorized plaintext copies |
| Object storage | ACL, destination, TTL | Vendor onward storage |
| SaaS product | Tenant settings, support restrictions | Internal subprocessor visibility |
| AI/analytics | Prompt/context/tool schema | Model vendor logs/artifacts |
| SIEM/DLP | Observed access/transfer patterns | Uninstrumented paths/false negatives |
| Retention/DR | Restore/deletion reconciliation | External downloaded backups |
| Legal/contract | Roles/instructions/recipient conditions | Technical enforcement alone |

Passing tests must record **identity, system version, location, scope, fixture, and date**. Never extrapolate from one passing path to the entire vendor ecosystem.

## 36. Practical exercise: designing Processor access for three vendors

**Context:** A multi-tenant Spring Boot application has PostgreSQL, order/shipment/customer data, object storage, backup/DR, a support SaaS, a carrier vendor, an analytics SaaS, and an AI support tool. The module requires data protection via labels/purposes and minimizing vendor copies. All names and values in this exercise are **synthetic**.

### 36.1. Tasks

1. Draw a data map covering the controller, carrier, support SaaS, analytics processor, backup, and AI.
2. Distinguish processor roles from other recipients **per activity**, avoiding default legal role labels.
3. Define business purposes and data classes for each service.
4. Enumerate all human/machine access paths: OAuth, support SSO, APIs, backups, KMS, logs.
5. Build an access matrix of actor × action × asset × tenant × purpose × recipient.
6. Design a delivery DTO containing only fields needed for assigned shipments.
7. Explain why sending the full `OrderEntity` to the carrier is unsafe.
8. Design processor identity verification/registration and active agreement checks.
9. Write Spring Boot pseudocode authorizing before data extraction.
10. Protect endpoints against IDOR/BOLA and client-controlled tenant/processor refs.
11. Design valid callback identity, signature, idempotency, and replay checks.
12. Design a support JIT workflow featuring case binding, step-up MFA, and real-actor auditing.
13. Restrict support impersonation, masking, and file download privileges.
14. Analyze effective IAM/KMS role chaining for backup/restore.
15. Define conditions for cloud snapshot copies outside approved regions.
16. Build a subprocessor register capturing purpose/classification/location/retention.
17. Evaluate a change request: support SaaS adds AI summarization.
18. Design safe logs/APM excluding raw phones, tokens, and signed URLs.
19. Design an audit event distinguishing decision, actual read, recipient ACK, and deletion.
20. Design data exports/manifests and access controls for signed object links.
21. Evaluate vendor backups, caches, immutable archives, and deletion handling.
22. Design propagation of source corrections/subject deletions to vendor copies.
23. Draft an offboarding plan covering OAuth, SSO, KMS, service tokens, files, and subprocessors.
24. Design access recertification with effective grant diffs.
25. Select at least 30 synthetic tests from PAC-001..100.
26. Write an incident response plan for a compromised vendor API token.
27. Analyze remote vendor support access across different geographic locations.
28. Analyze test data minimization (no production PII in negative tests).
29. Identify gaps in vendor internal log/backup visibility and assign owners.
30. Propose ways to eliminate raw copies before adding more DLP rules.

### 36.2. Sample exercise access matrix

| Identity/role | Illustrative permitted scope | Must be denied |
|---|---|---|
| `carrier_A_workload` | Assigned shipment delivery fields | All customers, shipment B, payment details |
| `support_engineer_case_C` | Scoped redacted case view within JIT | Full impersonation, raw DB dump |
| `analytics_vendor_workload` | Reviewed weekly KPIs | Raw phones, exact addresses, support notes |
| `backup_writer` | Encrypted copies to approved vault | Arbitrary decrypt/download/external account |
| `restore_operator_case_R` | Isolated restore of approved snapshot | Public DB creation, unapproved users |
| `security_auditor` | Metadata/event evidence | Raw customer fields by default |
| `ai_support_tool` | Approved case context | Arbitrary SQL and full CRM exports |

### 36.3. Sample YAML request

```yaml
exercise_ref: PROCESSOR_ACCESS_LAB_V2
processor_ref: carrier_A_workload
tenant_scope_ref: TENANT-TEST-A
object_scope_ref: SHIP-TEST-A-001
purpose_ref: P-DELIVERY-FULFILLMENT
action: RECEIVE_DELIVERY_JOB
data_product_ref: assigned_shipment_delivery_v2
destination_ref: approved_carrier_A_endpoint
session_or_token_ref: test_scoped_workload_identity
decision_expected: ALLOW_APPROVED_SCOPE
fields_expected:
  - shipment_ref
  - recipient_name
  - delivery_phone
  - delivery_address
  - delivery_window
fields_forbidden:
  - payment_details
  - support_private_notes
  - raw_credentials
status: illustrative_only
```

Do not use this YAML as proof of IAM enforcement. Tests must invoke real policy checks with synthetic identities and verify observed behavior.

### 36.4. Invalid test request

```json
{
  "shipmentRef": "SHIP-TEST-B-001",
  "purposeRef": "P-DELIVERY-FULFILLMENT",
  "idempotencyRef": "IDEMPOTENCY-TEST-021",
  "tenantRef": "TENANT-TEST-B",
  "processorRef": "carrier_A_workload",
  "includeAllFields": true
}
```

When authenticated as Carrier A without assignment to shipment B, the server must **deny**. Caller-supplied fields `tenantRef`/`processorRef`/`includeAllFields` must never be trusted; API schemas may reject unknown fields. Never read or serialize B's record prior to authorization.

### 36.5. Support access exercise

Grant support engineer `SUPPORT-TEST-S` access to ticket `CASE-TEST-001` for 15 minutes to inspect error codes and sanitized event metadata. Specify:
- Actor identity/SSO/MFA assumptions.
- Case approval and expiry.
- Allowed API actions.
- Masking and export/clipboard policies.
- Real actor + delegated subject audit.
- Revocation upon ticket closure.
- Cleanup of support artifacts.
- Negative tests when the engineer tries opening `CASE-TEST-002`.

Never grant support tenant-wide database admin just because it is "only for 15 minutes."

### 36.6. Backup/restore exercise

A vendor holds encrypted snapshot A at T0; a subject record is deleted at T1; a DR restore happens in B at T2:
- Identify who holds backup write/restore/decrypt rights.
- Verify destination/account/region.
- Restore in isolation.
- Replay deletion/correction/role ledgers.
- Test denial of unauthorized access.
- Clean up temporary copies/grants.
- Report precisely which targets are verified.

### 36.7. Grading rubric

| Criterion | Pass standard |
|---|---|
| Role/context | Does not confuse legal roles with technical permissions |
| Data minimization | Data products/fields/rows restricted per purpose |
| Identity | Processor, human support, and service credentials separated |
| Object/tenant scope | Source checks defend against BOLA/IDOR |
| Support access | JIT/case/time/audit enforced, no default full admin |
| Backup/KMS | Effective privilege chains and DR reconciliation addressed |
| Vendor chain | Subprocessors/locations/purposes/changes reviewed |
| Lifecycle | Access revocation distinguished from deleting existing copies |
| Verification | Synthetic allow/deny tests and explicit evidence states |
| Honesty | No compliance/erasure claims beyond evidenced scope |

### 36.8. Sample lab output

```text
Lab: Processor access — carrier and support SaaS

Verified in sandbox:
  Carrier A can retrieve only assigned test shipment.
  Carrier A cannot read shipment of Tenant B.
  Payment/support fields absent from approved delivery DTO.
  Unknown request fields cannot broaden scope.
  Expired support JIT session is denied.
  Webhook replay does not duplicate business transition.
  Test bearer sentinel absent from captured logs.
  Backup snapshot cannot be shared to unapproved account.

Pending:
  Vendor internal support/backup permissions beyond visible APIs.
  Historical exported files and downloaded support attachments.
  Subprocessor change review and actual processing locations.
  Long-horizon restore/deletion verification.

Limitations:
  Evidence applies only to named identities/versions/test systems.
  Does not prove all vendor copies are deleted.
  Does not replace legal/contractual role and transfer assessment.
```

## 37. Common mistakes with Processor access

| Mistake | Why it is inaccurate | Improvement |
|---|---|---|
| "Every vendor is an identical processor." | Roles vary by activity and contract/law | Assess role per processing activity |
| "Having a DPA blocks excessive access." | Contracts do not restrict IAM/API runtime grants | Map effective technical grants + tests |
| "An NDA means nobody can view the data." | Confidentiality obligations differ from technical capability | Review fields/rows/JIT/access |
| "Security certifications eliminate testing needs." | Certification scope differs from product config | Combine contract + evidence + negative tests |
| "Read-only roles are safe against exfiltration." | Reads allow streaming, screenshots, downloads | Enforce purpose/case/export controls |
| "Send full `OrderEntity` to the carrier for convenience." | Overcollection, schema drift | Use approved source DTO/projections |
| "Masking PII in the browser is enough." | Raw JSON already reached the browser | Mask at a trusted backend boundary |
| "Renaming a field to `public` permits sharing." | Classification never relies on client tags | Require trusted labels/owner reviews |
| "One `orders:read` scope enforces tenant isolation." | Scopes rarely constrain individual objects | Enforce tenant/assignment authorization |
| "A signed token permits every action." | Authentication differs from authorization | Enforce actor×resource×purpose policy |
| "Request-supplied tenant IDs are trustworthy." | Callers can tamper with parameters | Derive verified tenant from identity |
| "Same cloud account means same boundary." | IAM, accounts, resources, and regions differ | Enforce resource-specific policies |
| "TLS connections mean any data can be sent." | Transport security differs from purpose/location | Verify recipient and data contract |
| "BYOK means vendors never see plaintext." | Authorized compute/decrypt handles plaintext | Evaluate in-use access and grants |
| "A KMS admin without SQL SELECT is safe." | Can self-grant/decrypt/restore snapshots | Audit effective privilege chains |
| "Backup writers can restore anywhere." | Snapshots hold full multi-tenant data | Enforce DR vault/role/destination controls |
| "RLS always binds superusers/owners." | Bypass semantics exist | Test actual runtime roles |
| "Just ban server-side `COPY TO` files." | STDOUT/JDBC/psql exports still work | Enforce least privilege and mediation |
| "Support engineers with MFA can view any case." | MFA only proves identity | Enforce JIT/case/object permissions |
| "Support login-as needs no real-actor audit." | Accountability is lost | Audit dual actor/delegation identity |
| "Break-glass is a permanent bypass." | Emergency access must be bounded | Enforce time/case/approver/post-review |
| "Shared support accounts ease management." | Breaks actor attribution and offboarding | Use named federated identities |
| "Closing a ticket automatically revokes access." | Active sessions/tokens may linger | Test active revocation |
| "Revoking an account auto-deletes screenshots." | Support artifacts are independent copies | Manage artifact lifecycle/recipients |
| "No file downloads means no remote processing." | Screen viewing/reading may constitute processing | Review actual locations/access |
| "Primary data in region A means all data in A." | Logs/backups/support/subprocessors may differ | Map full processing locations |
| "Approving Processor B approves all Subprocessors C." | Onward chains need separate review | Maintain versioned subprocessor register |
| "Vendor adding AI needs no review since it's the same app." | Introduces new purposes/recipients/models | Require change-driven approval |
| "Instructing an LLM not to leak PII permits reading CRM." | Raw data already leaves for the model | Minimize context at source |
| "Vector embeddings surely hold no personal data." | Linkability/inference remains possible | Classify derived data |
| "Zero DLP alerts equals zero exfiltration." | False negatives and hidden channels exist | Use layered controls and coverage maps |
| "Alerts should embed raw matches for triage." | Causes secondary disclosure | Emit finding refs and use evidence vaults |
| "Signed URLs only open for the intended recipient." | Bearer links can be forwarded | Use short TTLs, revalidation, no URL logs |
| "Link expiry deletes the vendor's copy." | Downloaded files survive link expiry | Track copy inventory and deletion |
| "Vendor deletion ACK means everything is purged." | Receipt differs from execution/evidence | Verify per target |
| "Disabling the OAuth app completes offboarding." | SSO/IAM/KMS/backups/tokens persist | Execute multi-path offboarding |
| "Source DELETE automatically purges vendor backups." | Downstream lifecycle is not automatic | Propagate deletions/corrections |
| "Destroying a KMS key erases all plaintext." | Plaintext exports/key replicas may survive | Validate crypto-erasure scope |
| "Immutable backups can be kept forever." | Retention/holds/restores need governance | Enforce governed retention and access |
| "Successful restore means data is current." | Old deletions/roles get resurrected | Reconcile ledgers before serving |
| "One passing negative test proves no vendor access." | Untested paths remain | Report scoped evidence |
| "App logs alone suffice to monitor processors." | IAM/DB/cloud/vendor internals bypass app logs | Maintain multi-layer audits |
| "One-time onboarding holds forever." | Scopes/roles/regions evolve | Run event-based recertification |
| "No observed access means no risk." | Missing instrumentation gives false comfort | Track coverage and unknowns |
| "Use production contacts to test cross-tenant access." | Causes real disclosure | Use synthetic fixtures |
| "Privacy/legal reviews belong solely to security engineering." | Legal roles/bases depend on law/contract | Require cross-functional approval |
| "One role can request, approve, and self-grant." | Breaks SoD and concentrates risk | Require independent owners/approvals |
| "Expired contracts with active tokens are harmless." | Leaves active privilege outside purpose | Automate revocation/denial |
| "Large vendors need no exit plan." | Historical copies/keys still accumulate | Plan offboarding before onboarding |
| "Setting status to `VERIFIED` creates evidence." | Labels do not manufacture proof | Collect tests, audits, and receipts |
| "INTERNAL data can go to any processor." | Purposes/recipients/locations differ | Apply attribute-based release policy |
| "Support vendors may reuse data for analytics." | Purpose drift | Segregate data products |
| "A 100 req/day quota stops bulk exfiltration." | Multiple keys/days/actors accumulate data | Enforce role, object, and export controls |
| "Provider hides internal logs so no support access exists." | Visibility gap | Obtain assurances and scoped risk decisions |
| "TLS to an arbitrary URL is safe." | Recipient may be untrusted | Bind to approved destination identities |
| "Check authorization only at job enqueue time." | Scope can change before execution | Revalidate at execution time |
| "Every processor admin needs production DB access." | Most cases work with synthetics/diagnostics | Use least privilege, JIT, and masks |
| "Data minimization breaks integrations." | Contracts can match exact business purposes | Design purpose-specific DTOs |

## 38. Implementation roadmap and change control

### 38.1. Phase 0 — Inventory and baseline

- List processors, use cases, and roles/recipients.
- Draw the controller->processor->subprocessor->copy graph.
- Classify assets, fields, tenants, regions, and retention.
- Inventory human accounts, OAuth/API keys, IAM roles, DB/KMS grants, and support JIT access.
- Identify support/AI/backup/observability data paths.
- Record owners and **`UNKNOWN/UNVERIFIED`** gaps.

### 38.2. Phase 1 — Necessity, roles, and instructions

- Document business purpose statement per processor.
- Perform role assessment per processing activity.
- Complete contract/DPA/subprocessor/location reviews where applicable.
- Define minimum fields/rows/actions and assigned objects.
- Establish recipient/destination allowlists.
- Set access expiry/JIT/time windows.
- Define retention/deletion/hold and exit terms.
- Assign independent owners and approvers for privileged paths.

### 38.3. Phase 2 — Technical enforcement

- Deploy workload identities and SSO/MFA federation.
- Enforce restricted OAuth/API scopes.
- Enforce tenant/subject/object authorization.
- Build server-side field projections and schema validation.
- Apply resource/account/region restrictions.
- Enforce IAM/DB/KMS/backup SoD.
- Enable JIT support/case sessions.
- Secure webhook callbacks and idempotency.
- Emit safe logs/traces/metrics.
- Maintain access audits and data copy registers.

### 38.4. Phase 3 — Synthetic pilot

- Verify approved actor/tenant/object positive path.
- Verify unauthorized tenant/processor/purpose negative paths.
- Test expired case/JIT access.
- Test invalid callback signatures/replays.
- Test unknown fields/schema drift.
- Verify object/file export and signed-link controls.
- Verify cloud IAM/KMS snapshot denial.
- Confirm zero tokens/PII in APM sinks.
- Verify restore/deletion ledger reconciliation.
- Keep unobservable vendor internal paths documented, never marked "passed."

### 38.5. Phase 4 — Controlled rollout

- Start with one data product and one processor.
- Measure field/row minimization adherence against contract.
- Publish evidence for scoped IAM/roles/configs.
- Monitor volumes, denied requests, and new destinations.
- Establish periodic recertification and credential rotation.
- Enforce vendor change/subprocessor reviews.
- Ensure safe rollback without orphaned permissions.
- Conduct DLP alert reviews and incident drills.

### 38.6. Phase 5 — Operate, reduce, and exit

- Re-evaluate business necessity over time.
- Revoke unused scopes and standing support admin access.
- Update roles when source classifications/schemas change.
- Monitor vendor support location/subprocessor notices.
- Keep backup/key/copy retention aligned.
- Propagate subject deletions/corrections/holds.
- Test offboarding prior to contract termination.
- Purge excess historical copies and close evidence gaps.

### 38.7. Scoped Definition of Done

A processor integration meets gate criteria within its defined scope only when:

1. Business purpose, role, and instructions are approved.
2. Data products/fields/rows/tenant/object permissions are minimized.
3. Processor identities and OAuth/SSO/JIT/case grants are tested.
4. DB/IAM/KMS/snapshot/cloud access chains stay within approved scope.
5. Locations/subprocessors and onward transfers have appropriate reviews/evidence.
6. Log/AI/support/download paths are minimized.
7. Retention/deletion/correction/offboarding have assigned owners.
8. Synthetic positive/negative tests and live configuration checks pass.
9. Audits distinguish decisions, actual access, and downstream outcomes.
10. Unknown vendor internals/copies are explicitly recorded with risk treatment.

Never equate this technical gate with a **comprehensive legal compliance conclusion** or whole-vendor security certification.

## 39. Processor access control checklist

### 39.1. Inventory, business, and legal context

- [ ] Named identity and owner assigned for every processor.
- [ ] Roles evaluated per processing activity rather than fixed by vendor brand.
- [ ] Business purpose statement and documented instruction/approval scope recorded.
- [ ] Data inventory covers class/label, rows/fields, tenants, and locations.
- [ ] Human, service, support, backup, cloud, and API access paths enumerated.
- [ ] Data flow map covers vendor caches/logs/backups/subprocessors.
- [ ] Contract/DPA/instructions/retention/exit reviewed against applicable framework.
- [ ] Privacy/legal responsible for legal conclusions; engineering supplies technical evidence.
- [ ] Every new purpose, data class, region, or subprocessor triggers review.
- [ ] NDA/TLS/certifications not treated as runtime enforcement.

### 39.2. Identity and effective privileges

- [ ] Independent identity per processor/service; no shared master API keys.
- [ ] Human support uses named identities with SSO/MFA where appropriate.
- [ ] Token issuer/audience/expiry/processor bindings validated.
- [ ] OAuth token scopes paired with object/tenant/resource authorization.
- [ ] Caller-supplied `tenant_ref`/`processor_ref` never trusted.
- [ ] Processors cannot alter classifications/purposes to bypass controls.
- [ ] Trusted processor assignment registry maintained per case/shipment.
- [ ] Effective permissions of RLS/views/functions/DB roles tested.
- [ ] DB owners/superusers/`BYPASSRLS` avoided for routine vendor access.
- [ ] Cloud IAM trust/resource/account/region constraints reviewed.
- [ ] Snapshot/backup/restorer/key admin roles properly segregated.
- [ ] KMS grants and key material scoped, rotated, and revoked safely.
- [ ] Read, export, share, decrypt, restore, and impersonate evaluated separately.
- [ ] Unknown contracts/grants/classifications denied or queued for review.
- [ ] Decisions revalidated at async job execution or signed download time.
- [ ] No role can request, approve, and self-grant sensitive privileges.

### 39.3. Source minimization and data contracts

- [ ] Processors receive only approved data products.
- [ ] Explicit allowed fields defined; full entities not serialized unnecessarily.
- [ ] Source row/object/tenant checks run before query/serialization.
- [ ] New fields do not transmit automatically without review.
- [ ] Out-of-purpose notes/payments/credentials stripped at source.
- [ ] Pseudonymous/aggregate outputs classified by linkability.
- [ ] Small-cell/differencing risks checked on statistical outputs.
- [ ] Bulk exports/API pagination cannot bypass purpose limits.
- [ ] Webhook signatures, replay windows, and idempotency verified.
- [ ] Callbacks validated against processor/assigned object/business state.
- [ ] Client-provided destination URLs never trusted blindly.
- [ ] Files/manifests/metadata exclude raw PII/secrets.
- [ ] CSV/Parquet/spreadsheet formats reviewed before release.
- [ ] Signed URLs scoped by object and time, with raw bearer links unlogged.

### 39.4. Support, SaaS, AI, and subprocessors

- [ ] Support access enforces case/owner/JIT/expiry bounds.
- [ ] Real support actor and delegated subject both audited.
- [ ] Support impersonation/clipboard/downloads restricted as needed.
- [ ] Screenshots/tickets exclude unrelated raw records.
- [ ] Vendor support locations and remote access paths reviewed.
- [ ] SaaS primary/backup/log/telemetry locations distinguished.
- [ ] Subprocessor register records purposes/data classes/locations.
- [ ] New subprocessors/onward transfers undergo change review.
- [ ] AI prompts/context minimized before reaching model endpoints.
- [ ] AI tools lack arbitrary production SQL or full CRM access.
- [ ] Model outputs, embeddings, and vector stores classified with retention policies.
- [ ] AI product improvement/training terms verified per service scope.
- [ ] External testing vendors use synthetic fixtures where appropriate.
- [ ] DLP scanners treated as supplementary rather than complete coverage.

### 39.5. Audit, lifecycle, and incidents

- [ ] Audit events record real actor, processor, scope, purpose, action, decision/outcome.
- [ ] Logs/traces/metrics exclude tokens, raw rows, and signed links.
- [ ] Audit store maintains dedicated IAM/retention/region controls.
- [ ] Monitoring correlates app, DB, IAM, KMS, storage, and vendor evidence.
- [ ] Absence of alerts never equated to absence of access.
- [ ] Copies in vendor backups/caches/archives inventoried.
- [ ] Downstream propagation of source deletions/corrections designed.
- [ ] Immutable backups/holds/restore reconciliation reviewed.
- [ ] Revoking access distinguished from deleting downloaded/backup copies.
- [ ] Vendor deletion ACKs not conflated with verified purges.
- [ ] Offboarding covers OAuth, SSO, API keys, IAM, KMS, SQL, files, and subprocessors.
- [ ] Revoked processor credentials/paths negatively tested.
- [ ] Approved emergency/break-glass runbook and post-review established.
- [ ] Incident response covers leaked tokens/CSVs/support access without re-disclosing raw evidence.
- [ ] Periodic recertification and event-driven access drift checks active.
- [ ] Evidence states distinguish `CONFIGURED`, `OBSERVED`, `VERIFIED_IN_SCOPE`, and `UNVERIFIED`.
- [ ] Tests rely on synthetic data rather than production PII.
- [ ] Global deletion never claimed when providers/recipients cannot be verified.

## 40. Summary: Processor access is conditional permission with lifecycle obligations

Evaluate every processor permission through six questions:

1. **Who:** Which processors, subprocessors, human support staff, workloads, and privileged operators actually hold access? Who is accountable?
2. **Why:** What are the valid purposes/instructions and activity-specific roles? Is the access still required?
3. **What:** Which data categories/labels, fields/rows, tenants/subjects, API actions, exports, backups, and AI contexts are strictly minimum necessary?
4. **Where:** Where does data reside during transit, processing, logging, backup, remote support, AI inference, and onward transfer?
5. **How long and how:** How long do access/JIT leases/tokens persist, under what IAM/KMS/encryption/field projections? How are revocation, correction, deletion, restoration, and offboarding verified?
6. **Proof:** Which policies are configured, which operations observed, which sinks verified, and which vendor copies/subprocessor paths remain unknown?

**Key takeaway:** **Processor access is never just creating a vendor account.** It encompasses **human and machine permissions, processing instructions, data products, tenant/field scopes, cloud/key/backup privileges, support sessions, AI/telemetry, subprocessor chains, and downstream copies**. A contract, certification, read-only role, TLS connection, or encryption at rest **does not guarantee** a processor touches data only for approved purposes. Sound architecture **minimizes data before sharing**, verifies **identity–purpose–tenant–object–action–recipient**, applies **JIT and SoD** to elevated privileges, maintains **safe audits, recertification, retention/deletion, and offboarding**, and proves controls through **synthetic positive/negative tests and strictly scoped evidence**. Report only verified facts; **never turn revoked credentials or vendor ACKs into claims that every data copy has been erased**.
