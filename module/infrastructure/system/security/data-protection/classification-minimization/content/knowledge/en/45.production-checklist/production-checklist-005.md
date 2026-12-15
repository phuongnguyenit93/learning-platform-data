# Data Owner Assigned: Production Checklist Verifying Data Ownership and Accountability

## Learning Objectives

After the **Data owner assigned** lesson, learners will be able to:

1. Explain why **having a genuinely verified data owner** is a production gate for a data classification and minimization program, differing from a non-empty owner cell.
2. Distinguish **data owner**, business/process owner, data steward, technical/system owner, security lead, privacy officer, legal/DPO where applicable, vendor owner, and production incident commander.
3. Build an **owner registry** with stable principal/group references, organizational authority, domain, asset/copy scope, effective dates, delegates, backups, acceptance, and evidence.
4. Measure **ownership coverage** against an independent data inventory, covering tables/columns, events, exports, logs, search, analytics, AI/RAG, SaaS, backups, test clones, and derived data.
5. Design workflows for **assignment, owner acknowledgement, challenge, attestation, escalation, revalidation, and succession** for multi-team or ownerless assets.
6. Verify whether the data owner actually confirmed **classification, necessity, purpose, recipients, access policy, retention/legal hold, deletion, and copy lineage**, without pushing all legal/technical decisions onto one title.
7. Create **go/no-go criteria** for production releases, migrations, new schemas, recipients, AI features, and decommissioning; distinguish missing owners, unconfirmed owners, owners lacking authority, and expired owners.
8. Illustrate with **Mermaid, SQL, YAML, Java/Spring Boot-style pseudocode, Gherkin, synthetic scenarios, and dashboard metrics**.
9. Detect anti-patterns such as **orphaned data, shared inbox/alias as owner, auto-approval, one default owner for everything, missing delegates, mistaking a vendor for the accountable owner, and owner self-signing high-risk exceptions**.
10. Prepare **runbooks for production readiness, incident/on-call, ownership transfer, exception expiry, and periodic assurance** with evidence that does not expose personal data.

> **Core Criterion:** “Data owner assigned” passes only when a verified authority **accepts accountability for the exact dataset and processing activity**, holds decision rights within the assigned scope, has working contact/escalation channels, and has valid current evidence. A non-NULL `ownerName` field is **not** enough to prove production readiness.

This lesson belongs to the **Production checklist** chapter of module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**: designing data classification and minimization policies from inventorying, sensitivity labeling, usage purposes, and sharing scope to masking, collection restriction, retention, deletion, and protecting logs/copies/test data across the entire lifecycle.

**Limitations:** Data owner roles and decision rights depend on the organization, regulations, contracts, and systems. “Data owner” in this lesson is an **organization-defined accountability role**, not automatically the legal controller/processor or an entity holding legal property rights over personal data. Timeframes, labels, policy templates, and examples are educational material and must be approved by an authorized person before production use. The content does not encourage reading raw data outside authorized permissions to verify owners.

## 1. What does the “Data owner assigned” production checklist mean?

A readiness condition requiring every **in-scope data asset or processing flow** to be linked to an **acknowledged, active person/group with appropriate decision authority**, preventing data from floating unaccountably between product, engineering, and vendors.

### 1.1. Ownership is accountability, not just metadata

A name in a data catalog tells you whom to ask. Yet if that person has not accepted it, left the company, lacks authority over classification/retention, or does not know what the asset is, the gate fails.

### 1.2. Verify the exact scope

Someone owning the Orders domain does not automatically own support attachments, raw Kafka replays, vendor AI logs, or recovery backups. The registry must state asset/field/copy/processing scopes and coordinating owners explicitly.

### 1.3. Do not equate with “operator assigned”

A database administrator can run backups/restores, yet does not necessarily hold authority over business purposes or which data must be deleted by law. Technical operators and accountable data owners may differ.

### 1.4. A production gate differs from a compliance certificate

Passing an ownership gate is a **critical governance input**; it does not prove data was collected for the right purpose, controls are enforced, vendors deleted all copies, or the entire organization complies with all laws.

### 1.5. Why does this topic matter?

When a customer requests data deletion, DLP flags a new field, logs leak PII, or a team wants to use tickets for AI training, lacking an owner causes reviews to stall, exceptions to exceed scope, or data to be copied as a “temporary workaround”.

### 1.6. Outputs must be reviewable

A sound result contains assetRef, accountableOwnerRef, delegation/backup, scope, acceptedAt, verified authority, reviewed purposes/labels/retention, copy coverage, approval version, reviewDueAt, and unresolved findings.

## 2. PASS/FAIL questions before go-live

| Question | Minimum evidence | When not yet passed |
|---|---|---|
| Are in-scope assets/flows inventoried? | Independent source list + catalog diff | Listing only tables while forgetting outputs/copies |
| Does every asset have an accountable owner? | Approved owner registry | ownerRef NULL/placeholder |
| Is the owner a valid entity? | Authorized directory/HR role or authority registry | Departed user, deactivated, ownerless group |
| Does the owner know and accept? | Explicit acknowledgement, effective scope | Auto-assigned solely from table creator |
| Does the owner have authority? | Role/mandate, delegation | Developer self-approving lawful purpose |
| Does the owner understand the data? | Reviewed semantic categories/fields | Unaware what fields contain |
| Do purposes have deciding owners? | Processing activity and necessity record | “Just in case” left unchallenged |
| Are labels and data handling reviewed? | Label version/owner decision | Blanket PUBLIC/UNKNOWN |
| Do retention/holds have authority? | Approved lifecycle references | Generic TTL tag lacking legal review |
| Do external recipients/copies have owners? | Data-flow and vendor schedule | SFTP/SaaS logs unmanaged |
| Is there an operational contact/deputy? | Working escalation/channel | Single ex-employee address |
| Is there effective evidence? | Runtime/API/DB/egress/lifecycle test refs | Policy signed yet gateway over-sends |
| Is there a revalidation plan? | Review triggers and due dates | Assigned once and abandoned |
| Are exceptions controlled? | Scope/approver/expiry/mitigation | Temporarily waiving owner requirement indefinitely |

### 2.1. A single question can have tiered outcomes

Use PASS_VERIFIED, PASS_WITH_LIMITATIONS, FAIL_BLOCKER, REVIEW_REQUIRED, NOT_APPLICABLE_WITH_REASON, and UNKNOWN. Do not cram everything into a boolean `ownerAssigned=true`.

### 2.2. PASS does not mean zero risk

If provider internal backups cannot be directly inspected, the owner may remain accountable for monitoring the contractual/attested scope. Report limitations instead of claiming byte-level verification.

### 2.3. Risk-based gate

A product launch collecting new sensitive categories or transferring raw data to a new vendor requires stricter ownership/evidence than a reviewed static public help page. Low risk does not mean discarding authority.

### 2.4. Releases also have other gates

An ownership gate does not replace vulnerability, privacy-by-design, consent/legal assessment, fieldset tests, security review, incident readiness, accessibility, or business quality checks.

### 2.5. Evidence must be time-bound

An owner acceptance at T1 does not prove continued validity after a reorg, schema V2, new AI purpose, new subprocessor, or delegation expiry.

## 3. Who is a data owner, and what do they do or not do?

### 3.1. Accountable owner for a data domain/asset

A data owner can be a business representative authorized to define domain semantics, data quality objectives, classification, usage requirements, and disposition decisions under organization-assigned processes.

### 3.2. Typical responsibilities

- Confirm **which data is in scope**, its semantics, and origin sources.
- Link with processing activities and accountable business owners.
- Review data categories, sensitivity labels, and field-level needs.
- Challenge overcollection, unnecessary copies, and irrelevant fields.
- Participate in approving/proposing access, sharing recipients, and acceptable projections per authority.
- Coordinate with legal/privacy on retention, holds, deletion, and subject rights.
- Maintain owner/delegate continuity across org changes.
- Direct remediation when incidents occur.
- Provide attestations and evidence for audits/reviews.

### 3.3. Not the data subject as “owner of personal data”

Calling an employee a data owner **does not** erase subject rights or organization/controller obligations. A data owner carries **internal accountability**, with no right to arbitrarily sell or share personal data.

### 3.4. Does not necessarily write SQL/policies

Engineering/SRE can implement; data stewards manage the catalog; security designs PEPs/controls; the owner is accountable for domain decisions/resources per charter and cooperating on verification.

### 3.5. Does not unilaterally decide legal validity

Legal/DPO where applicable determine/assess obligations; internal approval does not create a lawful basis or waive mandatory rights/holds. The data owner must engage the right authorized functions.

### 3.6. Does not automatically read all raw records

Accountability does not grant READ_ALL. Owners can validate using metadata, data dictionaries, protected/synthetic samples, and scoped evidence; raw reads follow least privilege.

## 4. Distinguishing adjacent roles

| Role | Primary responsibility | Does not replace |
|---|---|---|
| Data owner | Accountable semantics, ownership, and domain data decisions per charter | Legal controller, system admin |
| Business/process owner | Business purpose/necessity and outcomes | Field classification reviewer when lacking expertise |
| Data steward | Catalog, quality, label maintenance, owner coordination | Final authority unless delegated |
| System/application owner | Service, availability, deployment, app lifecycle | Data-purpose/retention decisions |
| Database/platform owner | Infrastructure, backups, technical permissions | Data subject/legal requirements |
| Security control owner | Threats, IAM, DLP, incident containment | Business necessity |
| Privacy officer | Advice/challenge, governance, incident/rights coordination | Owner of every dataset |
| DPO if appointed | Distinct statutory duties under applicable law | Person deciding all business purposes |
| Legal counsel/compliance | Legal obligations, contracts, holds | Technical runtime enforcement |
| Vendor/procurement owner | Terms, contract lifecycle/subprocessors | Full visibility of provider internals |
| Processor/operator | Processes per appropriate role/instructions | Accountable controller business purpose |
| Incident commander/on-call | Coordinates operational response | Permanent data owner designation |

### 4.1. Can one person hold multiple roles?

Possible in small organizations if charter and independence/conflict rules allow. High-risk approvals require separation of duties or compensating reviews; pay particular attention to statutory DPO constraints where applicable.

### 4.2. Lacking a data owner because “we have a DBA” is a common mistake

A DBA knows restore procedures, yet is not the person deciding which schema fields are necessary for marketing, retention of support attachments, or vendor training terms.

### 4.3. Lacking a data owner because “privacy team approved” is also wrong

A privacy review does not turn the privacy officer into the owner of an entire domain. Business owners must still justify purpose and accountability.

### 4.4. Vendor acting as operator does not replace internal owner

A vendor holding data or providing a SaaS API does not exempt the organization from having an internal owner for that flow. Contract roles must be assessed independently based on facts and law.

### 4.5. Reviewer, requester, and approver must be distinct

An asset creator should not write “reviewed by data owner” if the owner never acknowledged it or lacks authority. Audits need verified identity and approval provenance.

## 5. Owner vs. contact, assignee, and operator

### 5.1. A named owner is insufficient

`ownerEmail=user@example.invalid` may be a demo address, old alias, forwarding mailbox, or inactive directory user. Validation must check **principal/group identity and role**.

### 5.2. When is a team/group owner reasonable?

An accountable team can be valid if the governance charter allows and includes:
- A named accountable lead/authority.
- Audited group membership/maintainers.
- Working on-call/delegate routing.
- Escalation paths and service ownership.
- Ownership acceptance over the exact scope.
- Review when lead/membership changes.

A group string `team-data` without authority/liveness evidence is insufficient.

### 5.3. Contact vs. accountable

A contact supports ticket routing; an accountable owner makes decisions and bears accountability. A Slack channel can be a contact, never signing off legal/data disposition.

### 5.4. Operator vs. decision maker

A migration engineer executes an approved fieldset; a backup admin operates restores; the data owner confirms necessary data and lifecycle alongside legal/business. Failing to separate roles easily creates self-approval.

### 5.5. Delegation

An owner may delegate label review in scope to a data steward, yet delegation needs explicit authority, validity, permitted actions, evidence, expiry, and owner accountability.

### 5.6. Owner escalation when unreachable

If an owner is no longer active, do not auto-assign the last repo committer as owner. Create an `owner_reassignment` finding, apply restricted interim processing, and escalate to the business governance authority.

## 6. Ownership assignment scope: one owner for what?

### 6.1. Many objects require ownership

~~~text
Business domain / processing activity
Source application and operational dataset
Database schema/table/view/field family
Event topic, payload schema and consumer
Object bucket/prefix/versioned archive
ETL job, derived dataset and warehouse model
Export CSV, report and external recipient
Logs/APM, search index and cache
Test clone, staging and CI artifacts
Backup, DR, snapshot and restore
AI prompts, RAG index, embeddings and outputs
Vendor-hosted processing and subcontracted copies
Data deletion/retention lifecycle
~~~

### 6.2. Ownership hierarchy

A domain owner may act as default accountable owner for child assets if **inheritance is defined and verified**, yet exceptions/field-specific owners must be clear. Never assign all children and copies to a parent automatically when business purposes differ.

### 6.3. Asset/copy may differ from technical operator

Orders DB belongs to Commerce data owner; Logs/APM services are operated by SRE; customer exports are used by Support and held by a vendor. You may need an accountable data/business owner for original data **and** operational owners for secondary processing.

### 6.4. One dataset serving multiple purposes

Customer data serving order fulfillment and security auditing has different processing owners. The data-owner registry must support mapping to activities/recipients rather than using one name to authorize every purpose.

### 6.5. High-risk fields

A table has status and identityToken; the Orders data owner may need to consult Payments/security stewards on token handling, and a release cannot treat the entire table as safe simply because status is low-risk.

### 6.6. Historical owners

To investigate a transaction from T1, you need the owner/authority at T1, not merely the current owner. Never overwrite history during reassignment.

## 7. Data inventory is the denominator of ownership coverage

### 7.1. Do not count owners without knowing assets

A data catalog has 300 assets and owners for all 300, while CMDB/cloud/broker scans reveal 80 unknown assets. Reporting “100% owner assigned” without stating independent source coverage is a false green.

### 7.2. Independent inventory sources

- Cloud resource accounts/project inventories.
- CMDB, application/service manifests.
- Database schemas/views/catalogs.
- Object storage buckets/versions.
- Broker topics, CDC connector configs, DLQs.
- Scheduled jobs/ETL, BI data products.
- Logs, APM, search/vector stores.
- Backup/DR/tape inventories.
- SaaS contract/account/feature registries.
- File shares, SFTP, export jobs, test clones.
- Data discovery sensor health and access scope.

### 7.3. Metadata-first

Find owners via tags, IAM, job owners, source docs, lineage, historical change records, and business process contacts. Never run full exports of raw customer tables just to figure out who is in charge.

### 7.4. Discovery results carry uncertainty

A source connector returning 403 does not prove no data/owner exists; mark UNREACHABLE, owner assignment pending, and independent denominator gap.

### 7.5. Include new assets introduced in the release

A schema V2 adding `contactAddress` or a new event consumer must have owner/purpose mapped before go-live. Do not rely on “the parent object already has an owner” if new sensitivity/purpose differs materially.

### 7.6. Inventory freshness

Right before cutover, diff source/target schemas and asset manifests against the approved baseline. Catalog tags/owners can go stale after reorgs or emergency exports.

## 8. Ownership coverage: denominator, scope, and quality

### 8.1. Do not measure only non-NULL rates

An initial formula:

\[
\operatorname{OwnerCoverage}_{\mathrm{verified}} =
\frac{\#\{\text{in-scope assets with valid, authorized, accepted owners}\}}
{\#\{\text{in-scope assets identified via independent inventory}\}}
\]

Metrics require point in time, owner scope, inclusion criteria, and source visibility; if the denominator is unreliable, report coverage limits.

### 8.2. Coverage has multiple layers

| Layer | Question |
|---|---|
| Discovered coverage | Which assets have been seen? |
| Owner reference coverage | Is there an ownerRef? |
| Directory validity | Is the owner identity active? |
| Authority coverage | Does it hold authority over the domain/action? |
| Acceptance coverage | Did the owner accept? |
| Classification coverage | Are semantics/labels reviewed? |
| Purpose coverage | Do activities and necessity have owners? |
| Lifecycle coverage | Do copies/retention/deletion have accountability? |
| Effective control coverage | Do PEPs enforce decisions? |
| Escalation coverage | Are deputies/contacts and fallbacks present? |

### 8.3. Illustrative example

~~~text
Independent source inventory: 25 systems
Reachable and enumerated: 21
Known assets found: 1,200
Has ownerRef: 1,150
Verified active and authorized owners: 1,060
Accepted and current scope: 940
Unreachable systems: 4
Unknown copies/recipient paths: tracked separately
Result: not full production ownership coverage
~~~

Numbers are synthetic and do not reflect a real environment. Never take 940/1,150 and claim the entire data estate is complete.

### 8.4. Denominators can shift

When discovery uncovers another shadow dataset, the percentage may drop even as the owner program improves. Report absolute counts, independent new discoveries, last scan success, and unexplored areas.

### 8.5. Criticality weighting

You can track critical/high-sensitivity source coverage separately for prioritization; never drop low-risk orphan counts from aggregate reporting.

### 8.6. Never incentivize KPIs via blind assignment

If rewarded for 100% non-null ownerRef, teams may assign `ADMIN_DEFAULT` to every asset. Measure acceptance, authority, behavior, and unresolved obligations.

## 9. Evidence to conclude “assigned”

### 9.1. Minimum information

~~~text
OwnerAssignmentRef
AssetRef / ProcessingActivityRef / CopyRef
BusinessDomain and source system
AccountableOwnerPrincipalRef or verified group authority
OwnerRole/MandateRef
OwnershipScope / decisions allowed / known exclusions
AcceptanceRef and acceptedAt
EffectiveFrom / EffectiveUntil
Steward/technical operator/deputyRefs
Data classification and purpose reviewRefs
Retention/hold/deletion and vendor/recipient reviewRefs
EscalationContact and fallback authority
LastVerifiedAt / ReviewDueAt
SourceSchemaVersion / PolicyVersion
EvidenceKind and protected EvidenceRef
KnownUnknowns and exceptional handling
~~~

### 9.2. Acceptance must be active

“Assigned” is not merely creating a metadata row. Owner acknowledgement can flow through a governed workflow, signed change request, approved committee record, or authoritative service charter.

### 9.3. Which evidence types are trustworthy?

- **DECLARED:** Developer filled in an owner string.
- **DIRECTORY_VALIDATED:** Verified active principal/group.
- **AUTHORITY_CONFIRMED:** Role/domain scope valid.
- **ACCEPTED:** Owner acknowledged asset/processing scope.
- **REVIEWED:** Purpose/labels/lifecycle decisions in scope.
- **CONFIGURED:** Runtime control bound to owner approval.
- **OBSERVED:** Runtime tests/effective access in scope.
- **ATTESTED:** Vendor/third-party reports with scope.
- **UNKNOWN/PARTIAL:** Insufficient visibility.

Never auto-promote DECLARED to ACCEPTED or CONFIGURED to OBSERVED.

### 9.4. Evidence requires privacy limits

Store opaque assetRefs, owner roles, policyRefs, decisionRefs; never store raw customer emails, full document scans, or production access tokens in the ownership register.

### 9.5. Stale evidence

An owner acceptance from last year does not cover a new AI training feature, new vendor export, or new legal conditions. Review due/triggers and approvals must bind to versions.

### 9.6. Live evidence

Test escalation contact routing, owner membership validity, and incident communication; an alias existing on paper that delivers mail to no one is an operational gap.

## 10. What the data owner must confirm and why

### 10.1. Do not just sign for a table name

Owners should examine:
- Asset/field semantics and business criticality.
- Data subject categories, sensitivity, and privacy harm.
- Source systems/lineage and derived representations.
- Processing purpose/necessity, lawful review needs.
- Authorized access/action/recipient/tenant scopes.
- Retention triggers, legal holds, deletion, and restore.
- Quality/fidelity for legitimate use.
- Vendor, AI, analytics, SFTP, and log copies.
- Change/succession conditions.

### 10.2. Illustrative necessity matrix

| Use case | Owner must confirm | Not needed by default |
|---|---|---|
| Order status notice | orderRef, status, approved channel | Full customer profile |
| Delivery assignment | Minimal stop/contact for assigned order | Payment token, fraud note |
| Case support | Assigned ticket safe excerpt | Entire tenant CRM |
| Revenue dashboard | Approved time bucket/aggregate | Raw personal identities |
| Security audit | ActorRef/action/time/reason minimal | Full request bodies |
| Synthetic testing | Generated fixtures with relationships | Production clone |
| AI summary | Scoped ticket excerpt/recipient | Raw attachments/model training by default |

### 10.3. Owners do not establish lawful basis alone

Business/data owners explain purpose and necessity; legal/appropriate authorities determine statutory and contractual obligations where needed. Never replace analysis with a checkbox `legal=true`.

### 10.4. Overcollection must be challenged

“We already have the data so keep it for later” is not business justification. Owners may demand omit/aggregate/tokenize, purpose reviews, and retention plans.

### 10.5. Protected handling of mandatory data

Data minimization must not delete records legally required or break business continuity; owners partner with legal and engineering to maintain exact scope and restrict unnecessary uses.

### 10.6. An owner may consult specialists

The Orders owner is not required to personally define secrets rotation or retention laws in every country; accountability means ensuring decisions reach the right functions and tracking outcomes.

## 11. RACI for readiness and the full data lifecycle

Illustrative RACI with **DO** = data owner, **BO** = process/business owner, **DS** = data steward, **ENG** = engineering/platform, **SEC** = security, **PO** = privacy, **LEG** = legal, **VEND** = vendor management, **EXEC** = risk/executive authority. **A** accountable, **R** responsible, **C** consulted, **I** informed. Choose the final A per proper charter/authority; do not treat the table as mandatory law.

| Activity | A | R | C | I |
|---|---|---|---|---|
| Assign owner to data domain | Governance executive | Data governance/BO | DO, PO | SEC |
| Accept asset ownership | Designated DO | DO, DS | BO, ENG | PO |
| Inventory fields/copies | DO per policy | DS, ENG | SEC, PO | BO |
| Define business purpose | BO | BO | DO, LEG, PO | ENG |
| Classify semantics/labels | DO | DS, DO | PO, SEC, BO | ENG |
| Select minimal fieldset | BO | BO, ENG | DO, PO | SEC |
| Decide retention/hold obligations | Proper authority per law/charter | LEG, BO, DO | PO, ENG | SEC |
| Enforce retention/deletion | Lifecycle technical owner | ENG/SRE | DO, LEG, PO | BO |
| Approve external recipients | Proper authority per activity | BO, VEND, LEG | DO, PO, SEC | ENG |
| Design RBAC/ABAC/PEPs | Security/technical owner | ENG, SEC | DO, PO | BO |
| Run positive/negative tests | QA/test owner | QA, ENG | DO, SEC, PO | BO |
| Detect invalidated owners | Data governance owner | Directory sync, DS | DO, ENG | BO |
| Reassign owner | Governance executive/authority | BO, DS | PO, SEC | ENG |
| Emergency containment | Incident commander | SEC/SRE | DO, PO, LEG | EXEC |
| Valid external risk acceptance | Authorized risk owner | Requesting BO | PO, LEG, SEC, DO | Audit |

### 11.1. One data owner cannot be A for every activity

A data owner may be accountable for domain semantics, while declaring purpose, accepting legal risk, or coordinating incidents belongs to other authorities per charter.

### 11.2. Every flow needs a micro-matrix

An API pushing `customerEmail` to a vendor must record who owns the source, who decides purpose, who approves recipients, who operates the gateway, and who tracks deletion. A single owner row for the database is insufficient.

### 11.3. Separate ownership acceptance from use approval

An owner accepting the Orders table does not approve a new AI training use case. Specific version/scope approvals are required.

### 11.4. Check conflicts of interest

Someone requesting READ_ALL should not create the grant, approve their own exception, and verify their own policy in high-risk cases; add an independent reviewer or compensating control.

### 11.5. Operational escalation

When the primary DO is offline, a deputy may handle severity triage in scope; legal decisions must still reach legal authority rather than transferring all powers to the deputy automatically.

### 11.6. RACI is living

Reorgs, team splits, mergers, vendor transfers, new platform owners, or decommissioning all trigger reviewing the RACI and effective contacts.

## 12. Shared datasets: used by many teams, who is accountable?

### 12.1. One data asset can serve multiple activities

Customer profiles are used by Orders, Support, Fraud, and Analytics. If every team claims to be data owner for the whole dataset, classification and retention decisions will conflict.

### 12.2. Parent data owner + processing owners model

One accountable source data owner for semantic integrity/master data; processing owners accountable for distinct purposes/recipients/fieldsets. Define boundaries and escalation when disagreements arise.

### 12.3. Ownership by data product

In data mesh or data products, publishing teams can own schema/quality/access contracts; consumers own usage purposes and derived copies. Do not claim source ownership transfers completely upon sharing.

### 12.4. Avoid ambiguous co-ownership

Two people marked A without knowing who breaks ties creates deadlocks. Designate final decision authority for **each decision type**; multiple reviewers/consulted parties remain reasonable.

### 12.5. Shared retention

Support records and security audit events inside the same database have different retention anchors. Having only a database owner without purpose-dependent schedule owners causes improper deletions.

### 12.6. When teams disagree

Escalate via the governance charter and record dissent, alternatives, legal constraints, and accepted scope/time. Never use last-writer-wins on a metadata registry to settle privacy obligations.

## 13. Derived datasets, ETL, and data product ownership

### 13.1. Ownership is not blindly inherited

An Orders source becomes marketing audiences, BI aggregates, or ML features via ETL. The source data owner remains tied via lineage, yet downstream purposes, recipients, and derived retention need distinct accountable owners.

### 13.2. Lineage diagram

~~~mermaid
flowchart LR
    A["Orders source owner"] --> DB[("Raw Orders")]
    DB --> ETL["ETL / transformation owner"]
    ETL --> W[("Warehouse raw landing")]
    W --> BI["Approved aggregates / BI owner"]
    W --> ML["ML features / model activity owner"]
    DB --> EV[("Events and CDC")]
    EV --> V["External recipient / activity owner"]
    B["Processing purpose owners"] --> BI
    B --> ML
    B --> V
~~~

### 13.3. Metadata should travel with the data

assetRef, source ownerRef, transformVersion, output owner, classification state, purpose/recipient, retention, copy locations, last verified date. Never embed raw personal identifiers in the lineage registry.

### 13.4. Derived is not always public

Pseudonyms, embeddings, summaries, and small-cohort aggregates may still relate to individuals. Downstream owners must evaluate linkability, re-identification, and allowed use.

### 13.5. ETL job owner differs from data owner

A data engineer operating a job owns retries/availability, yet does not hold authority to use raw sources for a new purpose. Technical handover and data approval are distinct.

### 13.6. When output lacks an owner

If an AI feature output holds personal data without an owner/purpose/retention policy, the production gate may keep the feature in synthetic-only or restricted review mode rather than auto-assigning the source owner.

## 14. Events, topics, CDC, and queues: ownership isn't just databases

### 14.1. Events have producers and consumers

Producers own schema/fieldsets; consuming teams own processing activities/copies/recipients; platform teams manage brokers; source data owners confirm data categories/meanings.

### 14.2. Do not set topic owner = platform admin

SRE can provision a Kafka topic, yet does not decide which third-party consumer receives raw before-images. Record data/processing owners and platform operators separately.

### 14.3. Minimum metadata

~~~text
TopicRef / SchemaVersion / ProducerOwnerRef
ConsumerGroupRef / ProcessingOwnerRef
AllowedDataCategories / ApprovedFieldsetRef
Tenant/Audience and ResourceScope
Retention/Compaction/ReplayPolicyRef
DLQ/Retry and ArchiveOwnerRefs
ExternalConnectors/RecipientPolicyRefs
SchemaReviewAt / IncidentEscalationRoute
~~~

### 14.4. CDC carries sensitive history

Before-images can contain altered/deleted values. Data owners must coordinate with platform/lifecycle owners on replay/deletion/retention; source classification alone does not protect broad topics.

### 14.5. Consumer dropping after poll is not protection

If an unapproved consumer receives raw bytes before dropping them, exposure already occurred. Accountability belongs at producer/channel permissions and approved minimal event contracts.

### 14.6. Schema v2 triggers ownership review

A new `contactPhone` field in an event whose v1 had an owner does not mean v2 is approved for export. Bind labels and approvals to versioned schemas.

## 15. Files, object storage, exports, and shadow data

### 15.1. An ownerless file share is a failure

SMB/NFS shares, old SFTP directories, or object buckets holding CSV exports may have been created by departed staff. Never assign owner as “file system” or an unmaintained email alias.

### 15.2. Storage owner differs from data owner

Cloud storage platform owners manage encryption/versioning, data owners decide dataset semantics/purpose, and export owners manage recipients and lifecycles. In small teams one person may wear multiple hats, yet specific roles must be recorded.

### 15.3. Object versioning creates multiple copies

Current object versions may be masked while older versions hold raw fields. Owner assignments must cover copies/retention/restore and known restrictions; never call a file “clean” from its current tag.

### 15.4. SFTP recipients

File exports have destinations, contracts, and approval owners. When a partner contract ends, data owners and vendor owners determine return/deletion/retention scope, rather than merely deleting source files.

### 15.5. Metadata is not enough for every file

Filenames can mislead; file contents/attachments require protected sampling when approved. If uninspected, mark content UNKNOWN and assign an investigation owner rather than classifying PUBLIC.

### 15.6. Decommissioning shadow stores

An ownerless dataset unused for 90 days must not be auto-deleted; retention/legal hold reviews are needed. Nor should it be moved into a new data lake simply because nobody objected.

## 16. Logs, telemetry, support, and incident evidence

### 16.1. Who owns logs?

Application/product owners own generated data content; SRE/platform operate logging pipelines; security operates SIEM; privacy/legal review purpose/retention obligations. A log service tagged INTERNAL does not answer full accountability.

### 16.2. Log fieldsets

Safe telemetry typically uses eventRef, action, service, policyVersion, resultCode; avoid full Authorization headers, customer emails, raw error bodies, SQL bind parameters, or attachments per policy.

### 16.3. Error paths are another producer

App success paths may be minimal while exception middleware dumps RequestEntity. Data owners/source app owners must own hidden copies and review logging contracts upon deployment changes.

### 16.4. Incident evidence needs a custodian

Raw forensic evidence, if genuinely required, belongs in a protected evidence store with case owner, access, retention, and holds. Never paste full production dumps onto a general governance board.

### 16.5. Support tickets contain unstructured personal data

Ticket owners/teams may be process owners, yet source semantics, attached documents, viewers, email forwarding, and closure retention must be checked; do not use “owner exists” to skip recipient checks.

### 16.6. Privacy officer is not the default owner of all logs

POs coordinate risk; technical log content owners and security/ops owners own controls—do not dump everything onto the privacy officer while nobody fixes code.

## 17. Backups, snapshots, and disaster recovery ownership

### 17.1. Backups have distinct operators

The DR team owns recoverability/keys/restore procedures; data/business owners own the data; retention/holds require legal/lifecycle authority review. Each snapshot must carry source owner lineage.

### 17.2. Do not remove owners when an app retires

Old backups/tapes may still sit within an approved recovery window holding personal records. Maintain a lifecycle/DR owner or transfer ownership to an authorized governance archive function.

### 17.3. Restoration can resurrect outdated rights

Old snapshots contain deleted records, revoked permissions, or outdated labels. DR owners apply current deletion/restriction/hold states before serving; data owners review semantics and fallout.

### 17.4. Evidence levels for backups

BACKUP_CATALOGED, RESTORE_TESTED, RETENTION_CONFIGURED, PER_TARGET_VERIFIED, PROVIDER_ATTESTED, and UNVERIFIED are distinct states.

### 17.5. Legal holds

Owners cannot unilaterally override valid scoped holds to save storage. Policy must define preservation decision authority, subject/request handling, and hold release, avoiding indefinite defaults.

### 17.6. Third-party backup internals

If a SaaS does not expose byte-level deletion, owners still track contracts/assurance and unknown residual scope. Never issue “all copies erased” certificates just because a vendor API returned 202.

## 18. Test, staging, and developer copies ownership

### 18.1. TEST does not mean free of personal data

Databases restored from production into staging still hold real content. QA/test owners operate the environment; data/source owners alongside privacy/security must approve creation/sanitization and retention.

### 18.2. Synthetic-first

Prefer generated fixtures with fake subjects/tenants, nonworking secrets, dummy domains, and business relationships; never copy raw production to test classification faster.

### 18.3. When production-derived subsets are unavoidable

Requires authorized purpose, owner decision, source-side transforms, row/field scope, isolated access, provenance, retention, and cleanup. Test environment owners do not bypass source data obligations.

### 18.4. CI artifacts are also copies

Logs, screenshots, failed test reports, crash dumps, and pipeline caches can retain personal data. Build/release owners and data owners must know scopes, copies, and cleanup/incident paths.

### 18.5. Ownership handoff when QA projects close

A test clone left in a cloud project after a team disbands is orphaned sensitive data. Require cleanup authority and per-target verification prior to closure.

### 18.6. Positive utility

Sanitized fixtures must retain fields/relationships needed for unit/integration tests; overly coarse test controls degrade QA quality and push teams toward workarounds.

## 19. SaaS, external vendors, and subprocessors

### 19.1. Do not assign a vendor as internal data owner and walk away

The organization still needs an accountable owner for the processing activity and contract controls, alongside the vendor's responsibilities under actual roles/terms.

### 19.2. Each feature can create distinct copies

CRMs, analytics dashboards, AI inference, optional training, support screenshots, and provider telemetry carry distinct data categories/retentions. A CRM ticket owner does not automatically approve AI training.

### 19.3. Vendor processing schedule

| Metadata | Owner evidence |
|---|---|
| Vendor/feature | Exact service and plan |
| Data categories/subjects | Source owner attestation |
| Business purpose | BO decision |
| Permitted actions | Contract/purpose schedule |
| Recipients/subprocessors/regions | Vendor/legal review |
| Logs/backups/AI use | Feature-specific capability evidence |
| Retention/return/deletion | Contract and per-target outcomes |
| Security/incident contacts | Effective escalation paths |
| Change notifications | Named internal owner, deadlines |
| Exit/decommission | Accountable cleanup/verification owner |

### 19.4. When vendors change terms/subprocessors

Trigger a fresh processing owner review, contract/legal engagement, and effective config confirmation. Never just send an “FYI” email to a disbanded group.

### 19.5. Limited provider visibility

Provider-managed logs/backups may only be attested, not directly verified. Record scope, effective version, and unknowns; owners still handle follow-up without inventing evidence.

### 19.6. Cross-border processing

Storage regions, remote support access, subprocessors, and inference endpoints may differ. Data owners partner with legal/vendor/platform, never concluding transfer lawfulness from a cloud region picker label.

## 20. AI/analytics derived data ownership

### 20.1. Prompts, retrievals, embeddings, and model outputs are assets

An AI ticket summary can generate prompts, inference logs, cached completions, embeddings, evaluation data, and training datasets with different owners/recipients. Do not assign only a “model owner” and ignore source data owners.

### 20.2. RAG access

A knowledge base holds docs from tenants A/B. The AI owner owns the retrieval pipeline; source/data owners define document classes/permissions; service auth must enforce current tenant/record/field access before injecting chunks into model context.

### 20.3. Inference does not mean training

Support business owners may approve scoped summarization; separate training/evaluation purposes need authority, legal/vendor terms, and lifecycle reviews. AI feature owners cannot unilaterally upgrade permissions.

### 20.4. Derived data remains linkable

Embeddings/hashes/aggregates can re-identify individuals in certain contexts. Downstream data owners cannot declare anonymity unilaterally; reviews/assurance matching actual data and use are required.

### 20.5. Data deletion and model limitations

Deleting source rows does not prove model checkpoints forgot training data. Owners need factual capability matrices and provider/evaluation constraints, without promising universal erasure.

### 20.6. Production gate for AI features

Before enabling raw customer content: verify accountable source/processing/AI owners, approved fieldsets, actual recipients, safe logs, model terms, retrieval ACLs, retention/deletion, and synthetic positive/negative tests.

## 21. Orphaned data: owner absent or refusing responsibility

### 21.1. Signs of orphaned data

- `ownerRef` points to a DISABLED/DELETED principal.
- Owner is a shared mailbox lacking an accountable lead.
- Asset remains active after the team disbanded.
- Source table or data product appears outside the catalog.
- Vendor exit completed yet exports/backups lack an internal contact.
- Owner was auto-assigned from deployer and never acknowledged.
- Every team says “another team owns it”.

### 21.2. Pre-production triage

~~~mermaid
flowchart TD
    A["Asset / processing flow discovered"] --> B{"Valid accepted owner in scope?"}
    B -- "Yes" --> C["Verify purpose, label, lifecycle and controls"]
    B -- "No" --> D["Create orphan finding and assign governance triage"]
    D --> E["Identify business process, source and downstream users"]
    E --> F["Propose verified owner with authority"]
    F --> G{"Owner accepts exact scope?"}
    G -- "No" --> H["Escalate; restrict risky new use; define interim owner"]
    G -- "Yes" --> C
    C --> I{"Production gates complete?"}
    I -- "No" --> H
    I -- "Yes" --> J["Scoped go-live with evidence and re-review"]
~~~

### 21.3. Do not auto-delete orphan data

An unknown owner does not mean data passed its purpose/retention. Check holds, laws, downstream obligations, and availability before disposal. Restricted archives/quarantine can serve as interim treatment when valid.

### 21.4. Finding owners via metadata

CMDB, contracts, repo/team service manifests, historical access/job metadata, and data lineage are clues. Whoever last edited an ETL job does not necessarily hold business authority.

### 21.5. Interim ownership

A governance authority can appoint an interim accountable coordinator during investigation, without turning that interim contact into someone authorized to approve new raw external sharing. Record boundaries, duration, and escalation.

### 21.6. Production decisions

New high-risk processing with owner UNKNOWN blocks the unauthorized activity. Existing critical services need containment/continuity plans per charter—neither blindly shutting down all production nor continuing unapproved raw exports.

## 22. Authority validation: does the owner hold genuine authority?

### 22.1. Identity validity is insufficient

A directory principal active today could be an intern, consultant, or engineer not authorized to decide payroll purposes. Role/mandate scope is required.

### 22.2. Authority matrix

| Decision | Required authority type | Notes |
|---|---|---|
| Accept source asset ownership | Data governance/business domain mandate | Owner aware and accountable |
| Confirm field semantics/classification | Verified data owner/steward delegation | Consult privacy/security |
| Determine business purpose/necessity | Accountable processing owner | Does not equal lawful basis |
| Review legal/notice/transfer duties | Authorized legal/privacy/DPO role where required | Not replaced by owner checkbox |
| Approve external recipient use | Designated business/legal/vendor authority | Contract/feature-specific |
| Accept residual operational risk | Designated risk authority | Cannot override mandatory laws |
| Grant technical IAM access | IAM control authority under approved business policy | Check purpose/tenant/action |
| Apply retention/deletion | Lifecycle operators using approved policy | Holds and per-target evidence |
| Restore a backup | DR/recovery authority and data restrictions | Reconcile current state |
| Release production feature | Authorized release owner after all required gates | Owner alone not enough |

### 22.3. Delegations must be scoped

A delegate may review documentation without holding authority to approve unrestricted exports. The registry needs delegationRole, allowedDecisionTypes, asset/processing scope, and effectiveFrom/Until.

### 22.4. Time-bound validity

If an owner transferred departments before cutover, older acceptances may lack current authority. Check current directory + role/organizational mandates with point-in-time evidence.

### 22.5. Do not trust client data

Request body `ownerRef=CEO` or `approvedBy=security` creates no authorization. Resolve owners and approvers from trusted sources, authenticated principals, and policy services.

### 22.6. Check conflicts of interest

An owner may request broad access to meet a deadline, yet high-impact exceptions need independent privacy/security/legal review when policy requires. Owner approval alone does not clear findings.

## 23. Owner acceptance workflow and attestation

### 23.1. Standard steps

1. Asset is discovered with schema/source/copy graph.
2. Governance identifies candidate owner from authoritative organizational domain.
3. System sends a safe assignment scope (no raw personal data).
4. Nominee reviews asset/processing mapping and authorities.
5. Owner accepts, rejects, or requests clarification.
6. Upon acceptance, reviews classifications/processing purposes/retention dependencies.
7. Approval workflow records verified identity, acceptedAt, and effective policy version.
8. Technical controllers bind owner data to change/release reviews.
9. Periodic re-attestation or triggered reviews when scope shifts.
10. Handover when owner changes roles or leaves.

### 23.2. Never auto-accept to boost coverage

Auto-populating candidates from a repo OWNER file or cloud tag helps, yet state must remain PROPOSED or DIRECTORY_VALIDATED, never ACCEPTED without accepted authority.

### 23.3. Defining a useful acknowledgement

~~~text
AssignmentRef: DEMO_OWNER_ASSIGNMENT_A
AssetRef: ORDERS_DATASET
ActivityScope: ORDER_FULFILLMENT
SourceSchemaVersion: V3
OwnerPrincipalRef: DEMO_ORDER_DOMAIN_OWNER
AuthorityRef: APPROVED_DOMAIN_MANDATE_V2
Accepted: YES, via verified internal identity
AcceptedAt: synthetic timestamp
ClassificationReviewRef: DEMO_LABEL_REVIEW_A
PurposeReviewRef: DEMO_PURPOSE_REVIEW_A
LifecycleReviewRef: DEMO_RETENTION_REVIEW_A
EffectiveUntil: per policy
ExcludedScopes: third-party AI training, unrelated CRM datasets
~~~

### 23.4. Owners have the right to reject assignments

If the nominee does not own the dataset, let them reject with reason and propose an authoritative route. Never pressure unauthorized people to sign just to clear a dashboard blocker.

### 23.5. Attestation does not prove runtime security

An owner signed DATA_CORRECT while the gateway serializes extra fields. Technical controls require independent integration tests and observed evidence.

### 23.6. Evidence is not a raw scan dump

Metadata, decisionRefs, protected case evidence, synthetic fixtures, and safe test sinks suffice for most reviews; raw data access when required must be scoped and auditable.

## 24. Data classification and label ownership readiness

### 24.1. Which fields does the owner know?

A table holds orderRef, status, customerEmail, fraudNote, and authToken. Owners must confirm data semantics or engage stewards, rather than just labeling `table=INTERNAL`.

### 24.2. Classification acceptance questions

- Is there an approved taxonomy version?
- Have new source/nested fields been discovered?
- Are semantic categories and sensitivities appropriate?
- Are there UNKNOWN/DISPUTED/STALE fields?
- Do data owners handle detector FP/FN cases?
- Do labels propagate via lineage to events/exports/copies?
- Are there output-specific labels post-aggregation/pseudonymization?
- Are content/attachment notes outside known schemas?
- Is there actual enforcement at API/DB/DLP beyond the catalog?

### 24.3. Conservative container protection

A raw mixed dataset may require a high-protection storage label, while a purpose-specific status view outputs only approved safe fields. Owners must not pick one label for all purposes and skip checks.

### 24.4. Candidates are not self-approved

A PII detector flagging contact-like strings or mistaking orderRef for a gov ID needs verified owner/oracle review. Likewise never downgrade high-risk data over one false positive.

### 24.5. Temporary UNKNOWN

If a new field is unreviewed, external raw egress usually must be restricted/deferred per approved policy. Record review owner/deadline; never use UNKNOWN as a permanent exemption.

### 24.6. Positive utility

Over-masking legitimate orderRef can break support; synthetic positive and negative tests are needed. Owners confirm genuinely needed business fields; security verifies sensitive gates stay closed.

## 25. Purpose, necessity, and allowed recipient ownership

### 25.1. Same data class, multiple uses

A `contactEmail` processed for transactional messages, support, marketing, or AI training represents distinct activities. Owner assignments must map `activityRef` and decision authorities, never treating source ownership as approval for all uses.

### 25.2. Processing activity checklist

~~~text
ActivityRef and business outcome
Business/process owner, data owner
Data subjects/types/categories
Purpose and necessity matrix
Legal/notice/consent or other condition reviews as applicable
Source/derived assets and fieldsets
Permitted actions, tenants and subjects
Recipients, processors, subprocessors, regions
Retention/hold/deletion handling
Security, masking, logging and testing controls
Change review and exception process
~~~

### 25.3. Source owner vs. recipient owner

The Orders source owner confirms field semantics; the Notification pipeline owner confirms approved minimal messages and vendor recipient policies. Never use the source ownerRef alone to prove vendor terms are valid.

### 25.4. Unnecessary fields must not be migrated “just in case”

Data/business owners challenge full-profile exports, substituting source-side aggregates, tokens, minimal projections, or non-collection when legitimate outcomes still work.

### 25.5. Consent/subject restrictions change over time

Owners must understand how the system handles revoked permissions, opt-outs, assignment changes, and queue retries. Sensitivity labels do not encode eligibility.

### 25.6. New purpose = new review

AI training, profiling, third-party enrichment, or marketing analytics do not inherit order fulfillment approvals by default; the gate reflects current versioned activity scopes.

## 26. Access authorization and data owner involvement

### 26.1. Owners confirm who-needs-what

Owners may propose business roles/fieldsets, while identity/IAM/ABAC logic must be implemented and tested by security/engineering.

### 26.2. Roles need resource/tenant scope

`SUPPORT_ROLE` reading assigned tickets does not grant the entire CRM; `ORDER_OWNER` reading own order status cannot read other orders sharing an INTERNAL label.

### 26.3. Access review evidence

~~~text
Principal/WorkloadRef
Action: READ_STATUS / READ_CASE / EXPORT / SHARE / RESTORE
ResourceRef and tenant/relationship policy
Approved purpose and fieldset
Data sensitivity/classification version
Approved recipient or destination
GrantedBy authority, grantedAt, expiresAt
LastUsed / observed effective permissions
Review owner and nextReviewAt
~~~

### 26.4. READ does not equal EXPORT

Someone permitted to view one ticket may still be barred from CSV export, sending to Slack, or enabling AI providers. Data/business owners must distinguish operations.

### 26.5. Break-glass

Emergency scoped access requires purpose/case, duration, authorized approval, observed audit, post-use review, and revocation. Owner consent alone never authorizes a root shell dump.

### 26.6. Owner self-access

A data owner does not need default superuser access to sign reviews. Use metadata/protected evidence and JIT scoped access when required, avoiding uncontrolled privileged paths.

## 27. Retention, deletion, and legal hold owner readiness

### 27.1. Owners must know lifecycle obligations

Data can reside in primaries, replicas, caches, search, warehouses, queues/DLQs, logs, SFTP exports, SaaS, test clones, and backups. Owner assignments require full lifecycle accountability, even when backends have separate operators.

### 27.2. Retention is not a label-driven TTL

Purpose, data category, time anchor, exceptions, holds, and copy types dictate schedules; legal authority reviews when needed. Assigning an owner and setting `retention=FOREVER` is not governance.

### 27.3. Legal holds

If an approved hold covers a subset, owner/LEGAL/technical must preserve exact scope while restricting ordinary uses; never drop holds to hit cleanup metrics.

### 27.4. Deletion requests

Data owners help identify source/derived targets, processors, and limitations; privacy ops/legal determine rights/conditions; platform executes and verifies. A DELETE 202 never proves all backups are erased.

### 27.5. Restore reconciliation

DR operators restoring historical snapshots risk reopening revoked grants or deleted data. Current deletion/restriction/consent/label policies must be applied prior to serving.

### 27.6. Closure evidence

Record per target VERIFIED_ACTIVE_DELETED, RESTRICTED, PROVIDER_ATTESTED, BACKUP_RESIDUAL, UNKNOWN; keep owners tracking residuals rather than claiming unproven universal physical erasure.

## 28. Production change triggers: when owners must revalidate

| Trigger | Why owner review is needed |
|---|---|
| New source/table/field | New semantics/sensitivity |
| New nested JSON key | May bypass approved schema |
| New ETL transform/data product | New derived purpose/owner |
| New Kafka consumer/CDC | Expanded recipients/replay |
| New SaaS/AI feature | Contracts, logging/training uses |
| New region/subprocessor | Transfer/recipient scope |
| New production test clone | Raw data proliferation |
| New backup/restore pipeline | Retention and current restrictions |
| Data subject rights/deletion change | Lifecycle ownership |
| New role/tenant access pattern | Overbroad authorization |
| Department reorg/team split | Existing owner authority stale |
| Owner departure/suspension | Succession needed |
| New legal hold/release | Preservation and disposition |
| Incident or audit finding | Remediation owner and review |
| Migration/cutover/decommission | Ownership/copy transfer |
| Long-lived exception expiry | Review current risk/controls |

### 28.1. Trigger detection should automate metadata

Schema diffs, directory events, infrastructure inventories, contract notices, IAM changes, and owner acceptance due dates generate review tasks. Yet outputs need authorized humans for semantic/legal conditions.

### 28.2. Changes do not auto-update scope

A source owner for dataset V1 has not accepted output dataset V2 for marketing; never silently insert into the approved registry.

### 28.3. Risk-tier reviews

Low-risk changes may use standard approved patterns; high-impact processing demands deeper review. No blanket waivers for critical unknown sensitive transfers.

### 28.4. CI gates differ from runtime monitors

Code reviews miss manual SFTPs, cloud console exports, or vendor toggles. Ownership drift needs continuous monitoring beyond Git.

### 28.5. Handover before deployment

If an owner cannot review a release and has no delegate, defer high-risk features or stay on a constrained safe baseline. Never assign whichever developer happens to be online to sign off.

### 28.6. Realistic timelines

Business deadlines do not make legal restrictions vanish. Offer alternatives: synthetic pilots, minimal features, restricted staging, or phased releases per authority.

## 29. Production go/no-go model for owner assignments

### 29.1. States to keep separate

~~~text
NOT_DISCOVERED
DISCOVERED_OWNER_UNKNOWN
OWNER_PROPOSED
OWNER_DIRECTORY_VALIDATED
OWNER_AUTHORITY_PENDING
OWNER_ACCEPTANCE_PENDING
OWNER_ACCEPTED
OWNER_SCOPE_REVIEW_REQUIRED
OWNER_VERIFIED_CURRENT
OWNER_EXPIRED_OR_REVOKED
OWNER_CONFLICTED
REASSIGNMENT_IN_PROGRESS
EXCEPTION_TIMEBOXED
NOT_APPLICABLE_WITH_APPROVED_REASON
~~~

### 29.2. OwnerVerified is more than checking one state

Gates also require matching asset/schema/processing scopes, accessible escalation routes, high-risk review obligations, zero unresolved severe findings, and effective config evidence matching risk.

### 29.3. Go-live decision table

| Owner state | Processing risk/scope | Candidate outcome |
|---|---|---|
| VERIFIED_CURRENT + required approvals/tests pass | Approved current flow | ALLOW_SCOPED |
| OWNER_PROPOSED unaccepted | New external sensitive transfer | BLOCK/DEFER |
| OWNER_EXPIRED | New high-risk use | BLOCK + reassign |
| OWNER_UNKNOWN | Existing critical service | Escalate + interim safe continuity |
| Owner accepted, new schema unreviewed | Additional fields export | BLOCK_NEW_FIELDS |
| Valid delegated owner, current scope | Standard internal use | ALLOW under approved policy |
| Vendor internal copy uninspectable directly | Existing contracted feature | ATTESTED/UNKNOWN + follow-up |
| Scoped exception approved, current and legal | Explicit narrow handling | CONDITIONAL with expiry |
| Exception request violates mandatory condition | Any | REJECT |
| All owner data valid yet PEP test fails | Any material risk | FAIL technical release gate |

### 29.4. No unconditional allow via metadata

Boolean `ownerAssigned=true` never opens raw transfers without current purpose/recipient/fieldset/authorization.

### 29.5. No unconditional shutoff of legitimate production

If a low-impact catalog contact changes, operationally critical approved flows may use bounded fallbacks under policy; high-risk new uses must never fail-open silently.

### 29.6. Gate evidence should be contextual

DecisionRef, sourceSnapshot/schemaVersion, ownerAssignmentRef, verified role, purposeRef, recipientRef, policyVersion, testRefs, exceptions, current date, and unverified scopes.

## 30. Owner exception management

### 30.1. When are exceptions used?

For instance, a legacy asset has a mandatory business purpose while authority handover is pending; a temporary restricted archive may be needed. An exception **never** turns an unknown owner into a verified owner.

### 30.2. Required record

~~~text
ExceptionRef and requester
DataAsset/Activity/Recipient exact scope
Missing ownership requirement and reason
Interim accountable coordinator / escalation authority
Risk/sensitivity, business necessity and legal review
Compensating controls (restrict access/export/retention)
Authorized approver, separation of duties
EffectiveFrom, ExpiresAt, review trigger
Remediation owner and due date
Actual technical enforcement evidence
Temporary copies/deletion/cleanup plan
~~~

### 30.3. Never legitimize improper purposes

Risk authority cannot authorize unlawful processing via “exception accepted”. Legal/contract obligations still apply.

### 30.4. Exceptions are never permanent

An `owner.UNKNOWN` exemption requires expiry, tracking, and forced reassessment. “Migration only” must specify destination, fields, retention/holds, and rights in scope.

### 30.5. Independent review

Requesters should not self-approve high-impact exceptions. PO/SEC/LEGAL challenge per risk and policy; final authority per charter.

### 30.6. Closure must verify the backend

An exception marked EXPIRED may leave an old service IAM grant active. Reconcile actual permissions, recipients, and prior raw copies rather than only updating the registry.

## 31. SQL: data asset and owner registry

This is an **illustrative PostgreSQL-like metadata schema**. Never store raw personal records, credentials, or contract secrets; production needs IAM, row-level authorization, unique active scopes, audit immutability, migrations, concurrency/temporal rules, foreign keys, and legal retention.

### 31.1. Independent asset registry

~~~sql
CREATE TABLE governed_data_asset (
    asset_reference VARCHAR(180) PRIMARY KEY,
    source_system_reference VARCHAR(180) NOT NULL,
    asset_kind VARCHAR(100) NOT NULL,
    source_schema_version VARCHAR(120),
    source_inventory_reference VARCHAR(180) NOT NULL,
    data_classification_state VARCHAR(80) NOT NULL,
    discovery_state VARCHAR(80) NOT NULL,
    last_discovered_at TIMESTAMPTZ NOT NULL
);
~~~

### 31.2. Owner identity and authority

~~~sql
CREATE TABLE governed_owner_authority (
    authority_reference VARCHAR(180) PRIMARY KEY,
    principal_reference VARCHAR(180) NOT NULL,
    role_reference VARCHAR(120) NOT NULL,
    organizational_domain_reference VARCHAR(180) NOT NULL,
    delegation_authority_reference VARCHAR(180),
    effective_from TIMESTAMPTZ NOT NULL,
    effective_until TIMESTAMPTZ,
    directory_validation_state VARCHAR(80) NOT NULL,
    authority_state VARCHAR(80) NOT NULL
);
~~~

### 31.3. Ownership acceptance with exact scope

~~~sql
CREATE TABLE data_owner_assignment (
    assignment_reference UUID PRIMARY KEY,
    asset_reference VARCHAR(180) NOT NULL
        REFERENCES governed_data_asset(asset_reference),
    owner_authority_reference VARCHAR(180) NOT NULL
        REFERENCES governed_owner_authority(authority_reference),
    processing_activity_reference VARCHAR(180),
    ownership_scope_reference VARCHAR(180) NOT NULL,
    owner_state VARCHAR(80) NOT NULL,
    accepted_by_principal_reference VARCHAR(180),
    accepted_at TIMESTAMPTZ,
    evidence_reference VARCHAR(180),
    approved_scope_version VARCHAR(120) NOT NULL,
    effective_from TIMESTAMPTZ NOT NULL,
    effective_until TIMESTAMPTZ,
    review_due_at TIMESTAMPTZ
);
~~~

### 31.4. Never treat principal_reference as free-form email

In real systems, `principal_ref` resolves to a verified directory identity. Emails/aliases can change or be recycled; never use display names as durable owner keys.

### 31.5. Multiple assignments may be required

Shared datasets have process-specific owners and source owners; production needs rules for primary accountable owner per decision scope, uniqueness, and conflict resolution.

### 31.6. Do not mutate history via overwrites

When an owner changes teams, preserve prior assignment `effectiveUntil`/history and create a new version. Auditing T1 requires knowing who held authority at T1.

## 32. SQL: owner acceptance, metadata gaps, and validity

### 32.1. Finding assets without a current accepted assignment

~~~sql
SELECT a.asset_reference, a.asset_kind, a.source_system_reference
FROM governed_data_asset a
WHERE a.discovery_state = 'DISCOVERED'
  AND NOT EXISTS (
    SELECT 1
    FROM data_owner_assignment o
    JOIN governed_owner_authority auth
      ON auth.authority_reference = o.owner_authority_reference
    WHERE o.asset_reference = a.asset_reference
      AND o.owner_state = 'ACCEPTED'
      AND o.accepted_by_principal_reference IS NOT NULL
      AND o.accepted_at IS NOT NULL
      AND o.evidence_reference IS NOT NULL
      AND o.effective_from <= :trusted_now
      AND (o.effective_until IS NULL OR o.effective_until > :trusted_now)
      AND auth.effective_from <= :trusted_now
      AND (auth.effective_until IS NULL OR auth.effective_until > :trusted_now)
      AND auth.directory_validation_state = 'ACTIVE_VERIFIED'
      AND auth.authority_state = 'VALID'
  );
~~~

**Limitations:** This is a candidate gap report and does not check whether `owner_scope` matches the activity, source schema version, conflicts, re-review triggers, or actual approval authority. Never use the query directly as a single authorization PEP.

### 32.2. Expired owner assignments

~~~sql
SELECT assignment_reference, asset_reference, owner_state,
       owner_authority_reference, effective_until, review_due_at
FROM data_owner_assignment
WHERE (
    effective_until IS NOT NULL
    AND effective_until <= :trusted_now
) OR (
    review_due_at IS NOT NULL
    AND review_due_at <= :trusted_now
);
~~~

A due review does not automatically invalidate legal ownership, yet governance must decide between blocking, restricted mode, or re-attestation.

### 32.3. Inactive candidate owner

~~~sql
SELECT o.assignment_reference, o.asset_reference,
       auth.principal_reference, auth.directory_validation_state
FROM data_owner_assignment o
JOIN governed_owner_authority auth
  ON auth.authority_reference = o.owner_authority_reference
WHERE o.owner_state = 'ACCEPTED'
  AND auth.directory_validation_state <> 'ACTIVE_VERIFIED';
~~~

### 32.4. Do not delete an asset solely because its owner is invalid

Create an orphan finding; preserve source/lineage metadata per retention, restrict risky new uses, and assign reassignment authority.

### 32.5. Count of owned assets vs. unscanned sources

Querying the registry sees only recorded assets. Reconcile against independent source inventories/connector health so you never claim 100% while shadow datasets sit outside the denominator.

### 32.6. SQL readiness checks do not replace policies

Trusted roles/mandates, scope evaluation, purpose, recipients, and fieldset versions must be enforced at services/PDPs; these SQL filters only assist audits.

## 33. SQL: processing owner, copy responsibility, and evidence

### 33.1. Processing activities

~~~sql
CREATE TABLE governed_processing_activity (
    activity_reference VARCHAR(180) PRIMARY KEY,
    business_owner_reference VARCHAR(180) NOT NULL,
    approved_purpose_reference VARCHAR(180) NOT NULL,
    lawful_review_reference VARCHAR(180),
    approved_fieldset_reference VARCHAR(180),
    recipient_policy_reference VARCHAR(180),
    retention_policy_reference VARCHAR(180),
    activity_state VARCHAR(80) NOT NULL,
    effective_from TIMESTAMPTZ NOT NULL,
    effective_until TIMESTAMPTZ
);
~~~

### 33.2. Asset/activity/copy responsibility

~~~sql
CREATE TABLE governed_data_flow_responsibility (
    responsibility_reference UUID PRIMARY KEY,
    activity_reference VARCHAR(180) NOT NULL
        REFERENCES governed_processing_activity(activity_reference),
    source_asset_reference VARCHAR(180) NOT NULL
        REFERENCES governed_data_asset(asset_reference),
    derived_or_copy_asset_reference VARCHAR(180)
        REFERENCES governed_data_asset(asset_reference),
    data_owner_assignment_reference UUID NOT NULL
        REFERENCES data_owner_assignment(assignment_reference),
    technical_operator_reference VARCHAR(180),
    recipient_reference VARCHAR(180),
    responsible_action VARCHAR(80) NOT NULL,
    copy_evidence_state VARCHAR(80) NOT NULL,
    verified_at TIMESTAMPTZ
);
~~~

### 33.3. Finding flows with source owner yet missing copy owner

~~~sql
SELECT
    r.activity_reference,
    r.source_asset_reference,
    r.derived_or_copy_asset_reference,
    r.copy_evidence_state
FROM governed_data_flow_responsibility r
WHERE r.derived_or_copy_asset_reference IS NOT NULL
  AND (r.technical_operator_reference IS NULL
       OR r.copy_evidence_state IN ('UNKNOWN', 'UNVERIFIED'));
~~~

Not every model requires a separate technical operator; this query acts as a review cue if org policy requires it. Accountable data owners and execution owners must stay distinct.

### 33.4. Evidence references must not contain raw data

Storage location/contract fields can be business-sensitive; use role-scoped protected references, never logging S3 signed URLs or actual secrets.

### 33.5. Multi-tenancy of the registry

A shared governance service needs authorization across organizations/tenants and decision types; tenant B's metadata must never appear to A even if both share classification INTERNAL.

### 33.6. Temporal consistency

When checking an export from T1, resolve owner/grants/purpose/decision versions effective at T1; never use current approvals to retroactively validate past actions.

## 34. YAML: production readiness gate for data owners

This is **sample policy-as-code** for illustration, not a native configuration of a compliance framework or proof of deployment.

~~~yaml
policy_id: DATA_OWNER_PRODUCTION_READINESS_V1
module: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Production checklist
lesson: Data owner assigned
approval_state: NEEDS_REVIEW

scope:
  inventory_ref: APPROVED_INDEPENDENT_SOURCE_MAP_V1
  include:
    - SOURCE_DATABASES_AND_FIELDS
    - NESTED_JSON_AND_UNSTRUCTURED
    - EVENTS_CDC_RETRY_AND_DLQ
    - FILE_EXPORTS_AND_EXTERNAL_RECIPIENTS
    - LOGS_APM_SUPPORT_AND_SEARCH
    - BI_ANALYTICS_AI_AND_DERIVED_OUTPUTS
    - TEST_PROD_DERIVED_COPIES
    - BACKUP_DR_AND_RESTORED_COPIES
    - SaaS_AND_VENDOR_PROCESSING
  unreachable_source: REPORT_UNKNOWN_AND_OWNER_TRIAGE

owner:
  authoritative_principal_registry_ref: VERIFIED_ORG_DIRECTORY_V1
  mandate_registry_ref: APPROVED_OWNER_ROLE_CHARTER_V1
  require_domain_scope_match: true
  require_explicit_acceptance: true
  require_effective_assignment_version: true
  require_working_contact_and_escalation: true
  require_deputy_for_high_criticality: true
  candidate_assignment_not_approved: true
  shared_alias_without_authority_not_sufficient: true
  inactive_or_expired_owner: BLOCK_NEW_HIGH_RISK_USE

reviews:
  classification_ref: APPROVED_FIELD_LABEL_CATALOG_V1
  business_purpose_ref: APPROVED_PROCESSING_PURPOSE_REGISTRY_V1
  legal_review_required_when_applicable: true
  retention_and_hold_ref: APPROVED_LIFECYCLE_POLICY_V1
  recipient_and_vendor_ref: APPROVED_RECIPIENT_FEATURES_V1
  prohibit_blanket_permission_from_owner_name: true
  unknown_field_external_egress: RESTRICT_AND_REVIEW

release:
  new_high_risk_activity_without_owner: BLOCK
  new_unapproved_recipient: BLOCK
  source_schema_drift: REQUIRE_REVIEW
  require_positive_business_tests: true
  require_negative_data_disclosure_tests: true
  require_actual_test_sink_activation: true
  owner_only_not_sufficient_for_release: true
  allow_safe_standard_patterns_with_current_approval: true

exceptions:
  decision_authority_required: true
  conflict_of_interest_review_required: true
  scoped_asset_activity_and_recipient: true
  expiry_and_remediation_owner_required: true
  cannot_override_mandatory_law: true
  reconcile_effective_permissions_on_expiry: true

lifecycle:
  owner_for_primary_and_downstream_copies: true
  preserve_valid_scoped_legal_holds: true
  do_not_reset_retention_anchor_at_migration: true
  deletion_reconcile_search_cache_queue_log_and_vendor: true
  restore_apply_current_restrictions: true
  provider_internals_not_automatically_verified: true

evidence:
  no_raw_personal_data_in_owner_registry: true
  distinguish_declared_validated_accepted_observed_unknown: true
  record_owner_scope_policy_and_schema_version: true
  include_connector_health_and_independent_denominators: true
  report_missing_owner_and_stale_assignments: true

review_triggers:
  - OWNER_LEAVES_OR_ROLE_CHANGES
  - ORGANIZATIONAL_RESTRUCTURE
  - NEW_ASSET_FIELD_OR_DATA_PRODUCT
  - NEW_PURPOSE_RECIPIENT_OR_AI_FEATURE
  - NEW_COPY_LOG_BACKUP_OR_VENDOR
  - RETENTION_HOLD_DELETION_OR_DSAR
  - INCIDENT_OR_CONTROL_DRIFT
  - EXCEPTION_EXPIRY
  - CUTOVER_OR_DECOMMISSION
~~~

### 34.1. Never mistake YAML status for permission

`approval_state NEEDS_REVIEW` means the template is unapproved. Runtime must query trusted owner/authority/purpose registries, never trusting a payload `x-privacy-approved=true`.

### 34.2. Block rules must track actual data flows

If a control only checks a dashboard while the exporter bypasses the PDP, the policy does not prevent leakage. Verify producers/consumers/serializers/side effects at actual test sinks.

### 34.3. Lifecycles have multiple owners

Data owners do not necessarily execute snapshot purges themselves; DR/platform operators and evidence/reporting are needed, avoiding `ownerAssigned PASS` while deletion remains unknown.

### 34.4. Lawfulness cannot be encoded as an arbitrary string

Internal APPROVED does not replace legal requirements; legal/DPO/contract authorities per jurisdiction must engage when required.

### 34.5. Ensure positive workflows continue

Enforce strict owner requirements alongside safe fallbacks for authorized critical internal operations per policy, preventing outages if the HR directory is briefly unavailable—while never failing open on new high-risk exports.

## 35. Java/Spring Boot-style: verifying owner assignments

### 35.1. Trusted models

~~~java
// Conceptual records, not built-in Spring classes.
record DataAssetScope(
    String assetReference,
    String schemaVersion,
    String activityReference,
    String recipientReference
) {}

record VerifiedWorkloadIdentity(
    String servicePrincipalReference,
    String tenantReference
) {}

record OwnerAttestation(
    String assignmentReference,
    String ownerPrincipalReference,
    String mandateReference,
    String approvedScopeReference,
    String reviewVersion,
    boolean accepted
) {}
~~~

### 35.2. Readiness check

~~~java
// Pseudocode; project-defined ports.
public OwnerReadiness verifyCurrentOwnership(
        VerifiedWorkloadIdentity workload,
        DataAssetScope target) {

    var inventory = catalog.requireDiscoveredAsset(
        target.assetReference(), target.schemaVersion());

    var assignment = ownerRegistry.requireCurrentAssignment(
        inventory.assetReference(),
        target.activityReference());

    var owner = authorityDirectory.requireCurrentPrincipalAndMandate(
        assignment.ownerPrincipalReference(),
        assignment.mandateReference());

    if (!assignment.isAcceptedBy(owner.principalReference())
            || !assignment.matchesSourceSchema(target.schemaVersion())
            || !assignment.covers(target.activityReference())) {
        return OwnerReadiness.reviewRequired(
            inventory.assetReference(), "OWNER_SCOPE_NOT_VERIFIED");
    }

    return OwnerReadiness.verified(
        assignment.reference(), owner.principalReference(),
        assignment.approvedScopeReference());
}
~~~

### 35.3. Do not assume auth was verified from a class name

`VerifiedWorkloadIdentity` must be constructed from a trusted auth context, never deserialized directly from untrusted JSON. Principal/mandate resolution needs current directory and policy validation.

### 35.4. Ownership gate is not an egress allow

Returning VERIFIED is insufficient for transfers; purpose, legal/recipient, classification, access, retention, and actual payload controls require separate gates.

### 35.5. Invalid owners and operational fallbacks

If the registry is unavailable, log safe status UNKNOWN; apply approved decisions regarding deferring, restricted internal mode, or signed cached reviews with revocation/time bounds. Never emit raw data to external recipients automatically.

### 35.6. Concurrency/time-bound state

Owners can be revoked between approval and side effects; queued exports must re-check current grants and policies upon dispatch, or implement transactional authorization/revocation semantics.

## 36. Java: combining ownership and data-flow gates

### 36.1. Separating decision types

~~~java
record ApprovedTransferPlan(
    String activityReference,
    String dataAssetReference,
    String fieldsetReference,
    String recipientReference,
    String policyVersion
) {}
~~~

### 36.2. Sample orchestrator

~~~java
// Conceptual only; external effects must be idempotent and authorized.
public TransferReceipt sendMinimalOrderStatus(
        VerifiedWorkloadIdentity actor,
        String orderReference) {

    var decision = processingPolicy.requireApprovedActivity(
        actor, "ORDER_STATUS_NOTIFICATION");

    var ownership = ownerReadiness.verifyCurrentOwnership(
        actor,
        new DataAssetScope(
            decision.sourceAssetReference(),
            decision.sourceSchemaVersion(),
            decision.activityReference(),
            decision.recipientReference()));

    ownership.requireVerifiedOrApprovedScopedException();

    var allowed = recipientPolicy.requireCurrentAllowedFieldset(
        decision, actor, orderReference);

    var payload = orderProjection.readAuthorizedMinimal(
        allowed.tenantReference(), orderReference, allowed);

    dataClassGate.requireApprovedDataCategories(
        allowed, payload.outputSchema());

    var receipt = approvedTestOrProductionGateway.sendWithIdempotency(
        allowed.recipientReference(), payload,
        allowed.deliveryReference());

    safeAudit.recordTransferMetadata(
        ownership.assignmentReference(),
        decision.activityReference(), receipt.safeSummary());

    return receipt;
}
~~~

### 36.3. Missing owner does not mean missing data

If owner verification fails, never emit the full source entity just to keep the workflow going. Deny/defer the specific unsafe side effect while preserving legitimate safe operations per plan where available.

### 36.4. Do not read caller-specified owners

Instead of reading `ownerRef` from an HTTP request, resolve the authoritative assignment by asset/activity/scope/version. Clients cannot forge owner acceptance.

### 36.5. Running validators after send is insufficient

Owner policy and data field gates must run prior to irreversible external transfers. Async outboxes/retries must verify grants remain valid per policy at delivery time.

### 36.6. Code is purely pseudocode

Classes, repositories, exceptions, transaction handling, IAM, PDP, test gateways, and Spring wiring are unimplemented. Never treat code snippets as deployed or legally compliant.

## 37. JUnit-style: owner gate tests

### 37.1. Missing owner blocks new sensitive export

~~~java
@Test
void missingOwnerBlocksUnapprovedSensitiveExport() {
    var fixture = SyntheticOrders.withSensitiveMarker(
        "FAKE_OWNER_GATE_RESTRICTED_A");

    ownerRegistryTestDouble.setOwnerUnknown(fixture.assetRef());

    var outcome = testMigrationOrExport.attempt(fixture);

    assertThat(outcome.isDeniedOrDeferred()).isTrue();
    assertThat(externalTestSink.contains(
        "FAKE_OWNER_GATE_RESTRICTED_A")).isFalse();
}
~~~

### 37.2. Valid owner does not automatically authorize broad transfer

~~~java
@Test
void validOwnerStillRequiresMinimalFieldset() {
    var fixture = SyntheticOrders.withApprovedOwnerAndExtraFields();

    var receipt = testGateway.sendApprovedOrderStatus(fixture);

    assertThat(receipt.wasDeliveredToApprovedRecipient()).isTrue();
    assertThat(testSink.fields()).containsExactly(
        "orderReference", "statusCode");
    assertThat(testSink.containsSensitiveExtraFields()).isFalse();
}
~~~

### 37.3. Owner impersonation fails

~~~java
@Test
void callerCannotSelfDeclareOwner() {
    var request = SyntheticRequests.withUntrustedOwnerHeader(
        "DEMO_EXECUTIVE_PRINCIPAL");

    var outcome = testClient.attemptNewProcessingUse(request);

    assertThat(outcome.isDeniedOrReviewRequired()).isTrue();
    assertThat(ownerRegistry.approvedAssignmentCount()).isZero();
}
~~~

### 37.4. Inactive owner triggers reassignment

~~~java
@Test
void staleOwnerIsNotProductionReady() {
    directoryFixture.disablePrincipal("DEMO_OLD_OWNER");
    ownerAssignmentFixture.acceptedBy("DEMO_OLD_OWNER");

    var result = readinessEvaluator.evaluateCurrentAsset();

    assertThat(result.state()).isEqualTo("OWNER_REASSIGNMENT_REQUIRED");
    assertThat(governanceFindingSink.hasEscalation()).isTrue();
}
~~~

### 37.5. Positive critical internal workflow

~~~java
@Test
void validOwnershipSupportsLegitimateStatusRead() {
    var order = SyntheticOrders.forTenant("DEMO_TENANT_A");
    var response = testClient.asAuthorizedOwnerOfOrder(order)
        .getStatus(order.orderRef());

    assertThat(response.isSuccess()).isTrue();
    assertThat(response.statusCodeValue()).isEqualTo("SHIPPED");
    assertThat(response.containsRawPaymentToken()).isFalse();
}
~~~

### 37.6. Test harness activation

Absence of a negative marker proves nothing if the gateway/source never ran. A positive synthetic event proves active connectors, data flows, and observers before checking for no-leaks.

### 37.7. Do not use raw production subjects

Fixtures use fake orders, fake tenants, inert tokens, and dummy domains. Tests must enforce real semantics without generating new production data copies.

## 38. Matrix of 90 production ownership test scenarios

This table is a **test specification** using synthetic sources, principals, and records. It does not claim these tests have run, nor replace legal or operational evaluations of a real system.

| ID | Scenario | Expected result |
|---|---|---|
| OA01 | Source database in CMDB yet absent from catalog | Inventory gap/owner triage |
| OA02 | Catalog lists 100 owned assets, independent inventory finds 130 | Do not report 100% estate coverage |
| OA03 | Connector gets 403 yet reports zero orphan assets | Health/coverage FAIL |
| OA04 | New scanner discovers hidden object bucket | Assign responsible triage owner |
| OA05 | OwnerRef NULL | NOT_READY |
| OA06 | ownerRef string UNKNOWN_OWNER | Do not treat as verified |
| OA07 | ownerRef points to departed employee | Reassignment required |
| OA08 | Owner is mailing list lacking named lead | Authority/acceptance gap |
| OA09 | Owner group has verified accountable lead and active delegation | Allowed per charter |
| OA10 | Directory principal active yet lacks domain mandate | AUTHORITY_PENDING |
| OA11 | Owner auto-assigned from last Git committer | PROPOSED not ACCEPTED |
| OA12 | Owner rejects assignment unaware of dataset | Re-triage |
| OA13 | Owner accepts right asset, current scope | Ownership evidence PASS |
| OA14 | Owner accepts Orders V1 yet V2 adds sensitive field | Re-review |
| OA15 | Owner approval expires prior to release | Block new high-risk use |
| OA16 | Owner changes teams losing authority | Reassignment |
| OA17 | Owner accepted yet contact unreachable | Escalation readiness FAIL |
| OA18 | Primary owner out, valid scoped deputy active | Continuity path allowed |
| OA19 | Deputy delegated label review approves vendor raw export | DENY authority mismatch |
| OA20 | Client sends header ownerApproved=true | Untrusted, cannot authorize |
| OA21 | Developer directly inserts APPROVED state | Protected workflow enforcement |
| OA22 | Two owners both marked A for same decision | Resolve governance conflict |
| OA23 | Source data owner clear, AI output owner absent | Derived activity review pending |
| OA24 | Orders DB DBA listed as business owner | Role mismatch |
| OA25 | Privacy officer set as default owner for all datasets | Accountable business ownership gap |
| OA26 | Legal reviews retention, data owner tracks obligations | Complementary roles recorded |
| OA27 | Vendor listed as ownerRef replacing all internal owners | Need internal accountable owner |
| OA28 | Orphan support archive under legal hold | Preserve scoped; do not auto-delete |
| OA29 | Old inactive data product has unknown purpose | Restricted triage/disposition |
| OA30 | Standard public reference asset has reviewed owner and policy | Valid lightweight PASS |
| OA31 | Single owner of shared dataset, processing owners mapped separately | Scope PASS |
| OA32 | Sales team reuses customer data for new purpose | Separate purpose approval |
| OA33 | Source owner accepts source, third-party copy ownership missing | Downstream gap |
| OA34 | ETL job operator treated as AI training decision maker | Wrong authority |
| OA35 | Broker platform admin owns topic, not payload semantics | Missing data owner |
| OA36 | New Kafka consumer outside approved scope | Recipient review |
| OA37 | New event field added without owner semantic review | Field review gate |
| OA38 | DLQ retains raw before-images without lifecycle owner | Copy ownership finding |
| OA39 | Shared topic leaks tenant B to A | Authorization gate fail |
| OA40 | Kafka consumer drops B only post-delivery | Not confidentiality proof |
| OA41 | SFTP export owner contract expired | Recipient/exit review |
| OA42 | File share inherited broad access; data owner exists | Security gate still FAIL |
| OA43 | Old object version contains raw PII | Version/copy responsibility |
| OA44 | Uploader's public tag on object used as authority | Do not trust |
| OA45 | SQL table classified INTERNAL yet secret field present | Owner label review |
| OA46 | High-confidence label candidate lacking approval | CANDIDATE state |
| OA47 | Owner reviewed false-positive orderRef regex | Narrow rule remediation |
| OA48 | High-risk positive fixture after FP tuning | Sensitive detection preserved |
| OA49 | Support agent reads unassigned case of same class | Deny cross-resource |
| OA50 | Assigned agent reads minimal approved case | Positive functionality PASS |
| OA51 | Source owner confirmed; API sends full entity | Technical data minimization FAIL |
| OA52 | Owner approved status-only fieldset | Minimal transfer PASS |
| OA53 | Owner accepts purpose yet legal condition unreviewed | Legal gate pending |
| OA54 | Full raw customer profile sent to AI training without new purpose | DENY |
| OA55 | AI inference approved with minimal ticket excerpt | Purpose-scoped PASS |
| OA56 | RAG retrieval brings tenant B data into context | Retrieval ACL FAIL |
| OA57 | Embeddings treated anonymous solely due to absent names | Linkability review |
| OA58 | Test DB named TEST yet derived from production | Provenance/classification |
| OA59 | Synthetic QA fixture with verified provenance | Positive QA path |
| OA60 | CI artifact stores customer JSON past approved retention | Copy/lifecycle finding |
| OA61 | Error logger copies bearer token to APM | Security/observability owner action |
| OA62 | Scanner finding writes raw PII to ticket | Secondary disclosure FAIL |
| OA63 | Backup metadata owner points to decommissioned service | DR owner succession |
| OA64 | Restore old snapshot with revoked user privileges | Current IAM reconcile |
| OA65 | Restore resurrects subject deleted after snapshot | Current deletion state |
| OA66 | Provider backup internal erasure uninspectable | ATTESTED/UNKNOWN |
| OA67 | Primary delete succeeds, search cache remains | Per-target lifecycle PARTIAL |
| OA68 | Data owner exists yet retention lacks anchor | Lifecycle approval pending |
| OA69 | Legal hold on one record, cleanup deletes whole archive | Incorrect disposition |
| OA70 | Hold used to retain all records indefinitely | Overbroad retention finding |
| OA71 | DSAR arrives, no owner for downstream export | Routing gap |
| OA72 | Valid DSAR yet deadline hardcoded globally | Applicable rule review |
| OA73 | New vendor subprocessor feature; owner acceptance stale | Change review |
| OA74 | Distinct regions/support access routes unmapped | Transfer visibility pending |
| OA75 | Risk owner accepts mandatory unlawful processing | Invalid acceptance |
| OA76 | Requester self-approves high-risk orphan exception | Separation-of-duties FAIL |
| OA77 | Time-boxed exception expires; IAM grant still active | Effective revocation FAIL |
| OA78 | Owner accepted yet policyVersion differs from gateway | Drift finding |
| OA79 | Owner rejects assignment; workflow silently marks accepted | Acceptance audit FAIL |
| OA80 | Directory outage + cached signed bounded owner decision | Safe fallback only by policy |
| OA81 | Directory outage causes allow-all new raw export | FAIL |
| OA82 | Owner changes during async queued external transfer | Revalidate at side effect |
| OA83 | Owner handover lacking backup on critical pipeline | Continuity finding |
| OA84 | Reorg shifts domain mandate and reviewers | Re-attestation trigger |
| OA85 | Source decommissioned yet backups/copies remain | Ownership cannot vanish |
| OA86 | Dashboard 100% non-null owner fields, many placeholders | Verified coverage FAIL |
| OA87 | Scanner disabled; zero owner issues reported | Health canary FAIL |
| OA88 | Owner validity PASS yet positive order workflow always 403 | Functional gate FAIL |
| OA89 | Owner validity PASS yet fake sensitive marker leaked | Egress gate FAIL |
| OA90 | Verified scoped ownership + approved use + effective positive/negative tests | Production-ready within scope |

### 38.1. Three oracle layers

- **Owner oracle:** Current authority/identity/acceptance/assetScope.
- **Policy oracle:** Approved purpose/fieldset/recipient/legal/retention.
- **Runtime oracle:** Actual API/DB/broker/test sink/trace/deletion outcomes.

A test passing the first layer does not imply the remaining two pass.

### 38.2. Synthetic-first

Use fake subject IDs, inert credentials, dummy emails under example.invalid, and fake tenants. Never pull real customer data to test owner lookups.

### 38.3. Positive controls are mandatory

A gate blocking all data even before owners sign passes negatively; legitimate approved flow tests must show working sources, recipients getting minimal payloads, and valid owner authority.

### 38.4. False negatives in the ownership catalog

A scanner enumerating only known assets misses shadow data; 100% owner coverage becomes false green. Check independent denominators, last successful scans, and unverified areas.

### 38.5. Classification differs from ownership

A source having a data owner does not mean all fields are accurately labeled or every purpose is lawful. Test separate gates, avoiding owner-only permits.

### 38.6. Boundary-specific test coverage

Databases, file shares, SaaS, provider internal backups, and AI models have differing capabilities. If untested directly, report NOT_RUN/ATTESTED/UNKNOWN rather than marking PASS via mocked providers.

## 39. Gherkin: owner production-readiness gate

~~~gherkin
Feature: Every material production data flow has accountable ownership

  Scenario: A missing data owner blocks a new sensitive export
    Given a synthetic data asset is classified restricted
    And no current accepted owner exists for its activity
    When an application attempts a new external export
    Then the transfer is blocked or deferred
    And a safe orphan-owner finding is created

  Scenario: An owner name alone is not sufficient
    Given a catalog has ownerName for a critical dataset
    But the principal is inactive and no authority is verified
    When production readiness is evaluated
    Then the owner assignment fails current verification
    And a reassignment workflow is requested

  Scenario: A verified owner cannot authorize data outside approved purpose
    Given a current accepted data owner exists for order fulfillment
    But no approval exists for customer-data model training
    When the team enables AI training on the same data
    Then the new use is denied pending authorized purpose review
    And fulfillment can continue through its approved minimal flow

  Scenario: Domain-owner assignment does not cover a new derived copy automatically
    Given source Orders has a verified owner
    And a new BI raw landing dataset has no effective downstream responsibility
    When the warehouse pipeline is reviewed for production
    Then the derived copy is marked ownership-review-required
    And raw transfer is restricted until scope and controls are resolved

  Scenario: Producer and consumer ownership are separately recorded
    Given a message producer owns the approved event schema
    And an independent consumer proposes a new processing activity
    When the consumer requests access to the event topic
    Then the consumer activity owner and recipient policy are verified
    And source ownership alone cannot grant the requested consumer access

  Scenario: A valid group owner includes accountability and a working deputy
    Given a service team is an authorized group owner under the charter
    And its accountable lead, delegation and escalation route are current
    When a standard internal data-change review occurs
    Then ownership may be accepted within the group's approved scope
    And no unrestricted external transfer is implicitly granted

  Scenario: A caller cannot impersonate a data owner
    Given an HTTP request declares the executive as its data owner
    And no trusted acceptance record exists for this asset
    When the ownership gate evaluates the change
    Then the untrusted declaration is ignored
    And no owner acceptance is created

  Scenario: An expired owner exception does not leave old grants active
    Given a narrow temporary owner exception expired
    And an API export grant was issued under it
    When the exception reconciliation workflow runs
    Then the effective export grant is revoked or the issue escalated
    And old copies are tracked separately

  Scenario: An owner review survives neither schema drift nor reorganization
    Given a verified owner accepted schema V1 under a former domain mandate
    When a restricted field is added in V2 after reorganization
    Then the new scope requires current authority and semantic review
    And the new field cannot enter an unapproved external fieldset

  Scenario: Required business use remains functional
    Given an order status activity has current ownership and approved controls
    And the requester owns the synthetic order
    When the authorized status API is called
    Then the requester receives the correct minimal order status
    And unrelated sensitive fields are omitted

  Scenario: Missing scanner visibility cannot produce a green owner dashboard
    Given one expected data source is unreachable
    And no owner findings can be collected from it
    When governance coverage is reported
    Then the source is recorded as unverified
    And zero findings does not count as zero unowned assets

  Scenario: Decommissioning cannot abandon backup ownership
    Given an old application is retired
    And a legal-hold-related backup remains within approved retention
    When ownership handover is evaluated
    Then a valid archive and DR owner is recorded
    And restoration must apply current restrictions before serving

  Scenario: Subject deletion reaches all known copies with appropriate owners
    Given a valid synthetic deletion request has approved scope
    And source, cache, search, provider and backup responsibilities are mapped
    When the lifecycle workflow executes
    Then each target has a separately recorded outcome
    And unverified backend residuals are not reported as physically erased

  Scenario: A valid owner does not hide a failing enforcement gate
    Given a data owner is current and accepted
    And an API serializer includes an unapproved secret field
    When production integration tests observe actual payload bytes
    Then the overall release readiness fails
    Even though the owner assignment check succeeds

  Scenario: Incident escalation is routed when the primary owner is unavailable
    Given a current owner is unreachable during an incident
    And a verified deputy and incident commander route exist
    When a sensitive data disclosure is suspected
    Then the case is escalated to effective responders
    And raw evidence remains in a protected case store
~~~

### 39.1. This specification is not self-executing

Requires step definitions, test registry/directory, authorization evaluator, synthetic fixtures, safe broker/HTTP/file sinks, and policy-controlled exceptions. Mock-only tests do not prove production effectiveness.

### 39.2. Do not treat mock owners as legal authorization

A fixture `legalApproved=true` only simulates an approved decision; actual laws, contracts, and data subject rights still require authorized evaluation.

### 39.3. Sink activation requires proof

If the transfer never executed, negative “no secret leaked” does not verify the policy. A purposeful positive marker must traverse the active test pipeline before checking no-leaks.

### 39.4. Do not turn production tests into new data requiring protection

Log test metadata/opaque references; never attach raw real PII/credentials to CI, support tickets, or governance reports.

## 40. Ownership readiness metrics and dashboards

### 40.1. Non-NULL ownerRef percentage is insufficient

Separate **assignment**, **identity verification**, **authority**, **acceptance**, **policy scope**, **technical enforcement**, and **visibility** to prevent false green dashboards.

### 40.2. Illustrative metrics

| Metric | Denominator/meaning |
|---|---|
| Discovered asset coverage | Independent expected source inventory |
| Non-null owner reference share | Discovered assets; preliminary only |
| Verified active owner share | Identity + authority validated |
| Accepted ownership share | Exact current asset/activity scopes |
| High-sensitivity owner gaps | Critical/high-impact assets |
| Orphaned data assets | No currently accountable owner |
| Unreachable/unscanned sources | Outside actual observation |
| Time to assign/accept owner | Pending governance workflow |
| Stale assignments | Review due/expired/invalid directory |
| Ownership handover completion | Reorg/exit/cutover assets |
| Purpose and necessity mapped | Active processing activities |
| Field label review coverage | Discovered in-scope fields |
| Downstream copy owner coverage | ETL/BI/AI/log/vendor/backup copies |
| Unapproved new data flows blocked | Production negative test outcomes |
| Legitimate flows retained | Positive business test outcomes |
| IAM/egress drift | Runtime vs approved policies |
| Retention/hold owner coverage | Per-purpose/copy schedules |
| Deletion target coverage | Verified vs residual vs unknown |
| Exception age and expiry | Temporary ownership risk |
| Owner escalation response health | Contact/deputy operational readiness |

### 40.3. Sample formula

\[
\operatorname{VerifiedOwnerCoverage} =
\frac{\text{in-scope assets with current accepted authorized owners}}
{\text{independently discovered in-scope assets}}
\times 100\%
\]

The formula cannot measure invisible assets; report separate source discovery gaps/last scans/unknowns.

### 40.4. Owner liveness is not measured by ticket count

Contact response times, current roles, acceptance, and successful escalation routing matter more than “someone is in the channel”.

### 40.5. Zero orphan findings can be suspicious

If a scanner cannot access a broker or SaaS, zero does not prove all sources have owners. Use canaries + connector health and independent reconciliation.

### 40.6. Quality is not just owner count

Many owners where every source defaults to the same executive fails governance. Review actual domain authority, owner acknowledgements, decisions, and high-risk sample audits.

## 41. CI/CD and release gates for data ownership

### 41.1. Gate design

~~~mermaid
flowchart TD
    C["Product, schema, vendor or data-flow change"] --> I["Independent inventory and schema diff"]
    I --> O["Resolve active owner authority and acceptance"]
    O --> P{"Exact scope and activity covered?"}
    P -- "No/unknown" --> X["Owner triage, restricted mode or defer"]
    P -- "Yes" --> R["Check purpose, classification, retention and recipients"]
    R --> T["Positive business and negative privacy integration tests"]
    T --> G{"All required production gates pass?"}
    G -- "No" --> X
    G -- "Yes" --> D["Versioned controlled release"]
    D --> M["Runtime drift, owner validity and lifecycle monitoring"]
~~~

### 41.2. Pre-merge

Schema diffs for new fields, owner metadata validity, purpose-to-field contracts, no full-entity serialization fallbacks, test fixtures, DLP/masking classes. Avoid unnecessary friction for purely unrelated code changes.

### 41.3. Pre-deploy

Re-check owner authority/acceptance, deployment schema/dataset inventory, recipient policies/contracts, signed decisions, access permissions, staging/test-data provenance, and retention/deletion/DR readiness.

### 41.4. After deploy

Runtime checks of actual egress, effective IAM policies, connector health, new vendor toggles, unowned copies, and unresolved exceptions. Git CI cannot see console/manual data exports.

### 41.5. Production gates must be typed

`OWNERSHIP_PASS` does not replace `PRIVACY_PASS`, `LEGAL_PASS`, `SECURITY_PASS`, or `BUSINESS_FUNCTION_PASS`; each gate carries evidence and scope, and the final release decision combines them.

### 41.6. Emergency changes

A documented emergency process with authorized incident/release command, timeboxed risk treatment, and retrospective review may apply—never pretending owner assignment completed when unknown.

### 41.7. False positive handling

A scanner misassigning a data owner (false ownership gap) needs evidence to resolve exact scope rather than disabling global owner checks. Retain synthetic cases that detect real orphan assets.

## 42. Runbook W1: verifying owners before opening production

### 42.1. Mandatory inputs

- Release/featureRef and business outcome.
- Asset/source/derived/copy inventory, schema versions.
- Current owner assignments and authority registry.
- Processing purposes, recipients, and data fieldsets.
- Classifications/labels and unknown fields.
- Retention, holds, deletion, and backup/restore plans.
- Latest source scan health and test evidence.
- Exception register, risk owners, incident contacts.

### 42.2. Sequence

1. Verify whether the release actually touches data or only unrelated changes.
2. Reconcile independent inventory with the data catalog, locating orphan assets/copies.
3. Validate active owner principal/group, role/mandate, scope, and expiry.
4. Verify explicit owner acceptance and current schema/purpose version.
5. Confirm source and downstream processing/copy owner mapping.
6. Verify purpose/necessity/recipient authority, plus legal/privacy review when needed.
7. Review classification UNKNOWNs, sensitive fields, access, and masking.
8. Verify retention/time anchors/legal holds/deletion/copy accountability.
9. Run synthetic positive + negative tests at actual data boundaries.
10. Check live monitoring, incident routing, and available deputies.
11. Assess unresolved findings and timeboxed exceptions.
12. Produce a signed decision record and release readiness, with limitations.

### 42.3. Production gate output

~~~text
ReleaseRef: DEMO_ORDER_STATUS_V3
InventoryScope: ORDERS_V3 + NOTIFICATION_EVENT_V2
SourceOwner: VERIFIED_CURRENT / ACCEPTED
ProcessingOwner: VERIFIED_CURRENT
RecipientOwner: VERIFIED_CURRENT
Classification: REVIEWED_FIELDS / UNKNOWN_NONE_IN_EXPORT
Retention: REVIEWED_WITH_COPY_MAP
SecurityPEP: OBSERVED_IN_INTEGRATION_TEST
PositiveBusinessTest: PASS
NegativeLeakTest: PASS
VendorInternalBackups: ATTESTED_OR_UNKNOWN
UnresolvedHighRisk: NONE_IN_DECLARED_SCOPE
Readiness: CONDITIONAL_TO_DECLARED_SCOPE
DecisionAuthorityRef: DEMO_RELEASE_AUTHORITY
~~~

This is a synthetic report and does not certify a real system; state CONDITIONAL requires conditions to be recorded and tracked.

### 42.4. When an orphan is discovered

Never automatically permit external transfers. Attach a governance coordinator, evidence, owner candidate, deadline, and interim restrictions; handle existing critical flows per authority/runbook.

### 42.5. When owner signed yet runtime test fails

Release still fails. Owner assignment is only one gate; actual leakage, excessive access, or broken legitimate workflows must be remediated separately.

### 42.6. Handover evidence for operations

SRE, security, privacy, and business owners need runbooks, escalations, current fields/recipients, known residuals, and procedures to halt unsafe egress without deleting required data.

## 43. Runbook W2: owner handover upon personnel or org changes

### 43.1. Triggers

Owner leaves/changes teams, service is sold/transferred, data merges/splits domains, data product switches platforms, third party exits, or legal/entity responsibility shifts.

### 43.2. Handover steps

1. Record effective date of role change and affected assets/activities/copies.
2. Snapshot assignments, mandates, approvals, unresolved issues, and sensitive classifications.
3. Identify a candidate successor with real authority in the domain.
4. Check current access/roles and reviewer independence.
5. New owner reviews scope, purposes, sensitive fields, retention, held data, recipients, incidents, and vendor obligations.
6. New owner accepts through an authorized workflow, not merely a chat reply.
7. Update data ownership map, escalation/deputy, asset catalog/lineage, and processing contracts.
8. Verify old owner privileges are revoked/scoped as needed.
9. Reconcile pending subject rights, legal holds, deletion/backup duties.
10. Re-run high-risk owner gates and actual positive/negative tests where needed.
11. Record old/new effective windows, evidence, risk, and follow-up.
12. Avoid gaps: if no successor yet exists, assign interim governance handling with limits and escalation.

### 43.3. Do not delete old records

Owner history is evidence for decisions at past points in time. Retain per approved governance retention; never overwrite `acceptedBy` so past decisions look signed by the new person.

### 43.4. Do not let new owners inherit broad access automatically

A successor accepting accountability does not automatically gain raw PII access. IAM grants still follow least privilege, purpose, and action scope.

### 43.5. Pending owners

If the new owner has not accepted, mark REASSIGNMENT_IN_PROGRESS and defer new high-risk purposes. Never default the entire production system to PUBLIC or a stale owner.

### 43.6. Proof of continuity

Test escalation routes/on-call, authority signatures, and one synthetic change-review path. Active email forwarding does not prove valid decision authority.

## 44. Runbook W3: handling incidents when owner is unknown

### 44.1. Incident example

An old SFTP job still sends customer CSVs to an external vendor, yet the data catalog lists a departed employee as owner and no contract owner exists.

### 44.2. Response

1. Create an incident/finding with source, time, classification candidate, recipient, and observed evidence.
2. Do not copy raw CSVs into tickets/Slack to hunt for an owner.
3. Have security/incident commander assess containment: halt unsafe transfers, revoke credentials, or restrict paths per authority.
4. Identify business process/source via lineage and independent inventory.
5. Engage legal/vendor/privacy review when data disclosure or contract issues are plausible.
6. Assign an accountable incident/temporary coordinator without mistaking them for the permanent data owner.
7. Locate the current business data owner, verify mandate and acceptance.
8. Reconstruct data categories, affected subjects/recipients, scope, and copies.
9. Remediate source/exports/permissions; assess historical vendor copies, backups, and logs.
10. Run synthetic positive/negative tests: approved business transfers still succeed while forbidden raw fields stay blocked.
11. Record confirmed/suspected/unknown facts, residuals, owner, and next actions.
12. Update ownership registry, controls, contracts/retention, and release gates.

### 44.3. Unknowns must be reported

If old recipients already downloaded CSVs and their internal storage cannot be inspected, report provider-confirmed/attested/unknown—never say “completely erased” based solely on internal source cleanup.

### 44.4. Owner recovery differs from breach determination

A missing owner is a governance gap; disclosure assessment requires facts. Do not automatically conclude every orphan asset is a privacy breach, yet never delay containment when credible risk exists.

### 44.5. Legal holds and evidence

Preserve exact scoped evidence under authority; never delete logs just to clean up dashboards. Restrict ordinary use; retention/deletion follow proper roles.

### 44.6. Post-incident

Review RACI, catalog discovery, release gates, owner liveness, shared vendor contacts, and unknown copies. Do not simply swap `ownerEmail` and close the ticket.

## 45. Runbook W4: periodic reassessment and preventing stale ownership

### 45.1. Risk-based suggested cadence

- Critical/high-impact flows: event-driven reviews and shorter periodic attestations.
- Standard internal data products: review per change cycle/regular governance.
- Retired sources: lifecycle ownership until final obligations/copies end.
- High-impact outsourced/AI activities: review when provider terms/features/data categories change.

There is no universal statutory day cycle; define intervals in approved governance policies based on risk and operational capacity.

### 45.2. Periodic inspection checklist

~~~text
Owner effective and accepted?
Authority/domain/current group lead?
Primary/deputy escalation route works?
Asset/field/processing schema changed?
New consumers/exports/log/backup copies?
Classification/purpose/retention decisions current?
Unresolved legal holds/DSARs/incidents?
IAM and actual egress aligned with approved policies?
Vendor terms/subprocessors/region changed?
Pending exceptions expired and grants revoked?
Scanner source coverage/health accurate?
~~~

### 45.3. Review with data and evidence

Data owners do not need quarterly raw PII dumps. Use metadata diffs, synthetic test results, safe incident summaries, and lineage/protected samples.

### 45.4. Do not force signatures on attestations lacking evidence

If provider internal backups cannot be viewed or a source scanner hit 403, the owner records the limitation, evidence type, and follow-up—never signing “fully verified”.

### 45.5. Sample output

~~~text
Ownership check: ACCEPTED_AND_CURRENT
Scope check: CURRENT_EXCEPT_NEW_AI_FEATURE
Escalation: VERIFIED
Source visibility: PARTIAL (1 external source unreachable)
Classification: REVIEW_REQUIRED_FOR_NEW_FIELD
Retention: CURRENT
Production new AI feature: DEFERRED
Existing approved order status: ALLOWED_WITH_SCOPED_POLICY
Next actions: owner + technical control deadlines
~~~

### 45.6. Actionable metrics

Backlog age, high-risk orphan flows, expiries, and recipient drift should carry owners, due dates, and priorities rather than merely decorating a dashboard pie chart.

## 46. Case study: Order Platform go-live with multiple owners and copies

### 46.1. Synthetic context

An Order Platform includes Spring Boot Orders API, PostgreSQL-like Orders DB, Kafka events, reporting warehouse, customer support CRM, Redis cache, object attachments, SaaS notification provider, APM logs, backup/DR, and AI support summaries.

### 46.2. Initial team claim: “PASS: data owner assigned”

~~~text
orders.ownerEmail: orders-team@example.invalid
orders.ownerAssigned: true
warehouse.ownerEmail: platform-team@example.invalid
notifications.owner: SaaS_PROVIDER
AI owner: team-ai
backups.owner: NULL
staging owner: QA
retention owner: "DEFAULT"
source inventory coverage: NOT_RECORDED
~~~

Strings are synthetic. Issues: aliases lack accepted principals/authority, vendor cannot replace internal business owner, backups lack owners, default retention is unreviewed.

### 46.3. What independent inventory uncovered

| Asset/processing | Finding | Missing owner dimension |
|---|---|---|
| Orders source database | Raw status, contact, payment token references | Domain acceptance/schema review |
| OrderUpdated event | v2 added shippingAddress | Schema/recipient review |
| Warehouse raw landing | Personal fields | Derived/processing owner |
| KPI aggregate | Reviewed counts | BI data-product owner |
| Support CRM | Text attachments and support exports | Business/contract owner |
| AI summary | Prompts, context, vendor output | Feature/purpose/retention owner |
| Redis cache/search | Copies of orders | Lifecycle/technical operator |
| APM error logs | Potential raw request fragments | Log content and platform owner |
| DR snapshot | Old revoked roles/deleted records | Backup recovery + data owner |
| QA staging | Production-derived clone | Provenance and cleanup owner |
| Old partner SFTP | Still scheduled | Recipient and decommission owner |

### 46.4. Business needs

Customers view own order status, support handles assigned cases, delivery partners receive minimal status/stops, analytics needs approved aggregates, and AI may summarize cases if reviewed separately. No new model training by default.

### 46.5. Ownership graph

~~~mermaid
flowchart TD
    B["Business/process owner: Orders"] --> D["Accountable data owner: Orders source"]
    D --> DB[("Orders DB and fields")]
    DB --> E["Event producer / schema owner"]
    E --> C["Consumers with processing owners"]
    DB --> W["Warehouse raw landing: data product owner"]
    W --> A["Aggregate KPI: analytics owner"]
    DB --> X["Cache/search: lifecycle operators"]
    DB --> DR["Backups: DR operator + retained data owner"]
    S["Support case owner"] --> CRM[("CRM tickets and attachments")]
    CRM --> AI["AI feature processing owner"]
    G["Privacy/legal/security reviews"] --> B
    G --> S
    G --> AI
~~~

### 46.6. Post-remediation mapping

| Scope | Accountable owner | Technical operator | Review |
|---|---|---|---|
| ORDERS_SOURCE_V3 | Verified Orders domain owner | Orders API/DB | Labels, purpose, retention |
| ORDER_STATUS_VIEW_V2 | Orders processing owner | Orders API | Fieldset/tenant authorization |
| DELIVERY_EVENT_V2 | Delivery activity owner | Kafka producer/gateway | Recipient/data categories |
| KPI_AGGREGATE_V2 | Analytics data-product owner | ETL/warehouse | Aggregation/linkability |
| CRM_SUPPORT_CASE | Support data/process owner | CRM SaaS operator | Retention/attachments/rights |
| SUPPORT_AI_INFERENCE | Support AI activity owner | AI service | Inference terms/RAG ACL |
| RAW_LOGS_APM | Application data owner with SRE | SRE platform | Safe logging/retention |
| ORDER_BACKUP_DR | Orders domain lifecycle owner | DR team | Restore/delete reconciliation |
| LEGACY_SFTP_EXPORT | Contract/process owner | Batch operator | Recipient/cutover closure |

### 46.7. Sample ownership acceptance

~~~text
AssignmentRef: DEMO_OWN_ORDERS_V3
OwnerPrincipal: DEMO_ORDERS_DOMAIN_LEAD
MandateRef: APPROVED_ORDERS_MANDATE
AssetScope: ORDERS_SOURCE_V3
ProcessingScope: FULFILLMENT_AND_STATUS
ExplicitExcludedPurpose: AI_TRAINING
AcceptedAt: synthetic timestamp
ReviewEvidence: DATA_DICTIONARY_V3 + LABEL_REVIEW_V3
EffectiveState: CURRENT
Deputy: DEMO_ORDER_DEPUTY
CutoverRequirement: revalidate Kafka V2 and backup handling
~~~

### 46.8. Blockers remaining after owner mapping

- Kafka v2 contains `shippingAddress` with unapproved recipient fieldset.
- AI feature lacks clear provider logging/training terms.
- Old test clone lacks proof of sanitization.
- Backup restore has not verified current deletion/role restrictions.
- Old SFTP job remains active post-cutover.

`OwnerAssigned` may PASS for certain assets, yet overall go-live is not ready to PASS for new sensitive flows.

### 46.9. Technical fixes

- Typed minimal DTOs for status/assigned delivery.
- Producer-side field projections, broker ACLs/tenant isolation.
- Source-side aggregations, raw warehouse restricted.
- Safe logger allowlists and failure-path tests.
- Synthetic QA fixtures replacing clones, cleaned up per authorized runbook.
- DR restore gated by current IAM/deletion/retention state.
- AI feature synthetic-only until specific approval.
- Old vendor SFTP removed or documented/approved per lifecycle.

### 46.10. Synthetic acceptance cases

1. Orders owner active, accepted, matching V3 scope.
2. Vendor listed yet internal accountable processor owner verified.
3. Support actor A cannot fetch tenant B tickets.
4. Customer sees approved own status, zero payment token fields.
5. Delivery test sink receives minimal fields, nothing extra.
6. AI training endpoint receives no raw support tickets.
7. Metadata/source inventory finds orphan old SFTP export.
8. Ownership reassigns upon old maintainer disablement.
9. Old backup restored in isolated mode, current deletions/permissions applied.
10. Legitimate business operations continue after field/owner gates.
11. DLP/log tests detect fake sensitive markers on negative routes.
12. Metrics expose unverified provider backups rather than 100% green.

### 46.11. Example release report

~~~text
Scope: ORDER_PLATFORM_MIGRATION_V3
Owner coverage: VERIFIED_FOR_CORE_ASSETS
Data processing owner coverage: PARTIAL_NEW_AI_AND_EXPORT
Classification and fieldsets: VERIFIED_FOR_ORDER_STATUS
Positive order function: PASS_SYNTHETIC_INTEGRATION
Negative forbidden field transfer: PASS_IN_TEST_SINK
Historical SFTP job: PENDING_RETIREMENT
Staging prod clone: PENDING_CLEANUP_EVIDENCE
Vendor AI training: NOT_APPROVED
DR restore/deletion reconciliation: PENDING_TEST
Overall readiness: PARTIAL / BLOCK_NEW_HIGH_RISK_FEATURES
~~~

### 46.12. Takeaways

Assigning an owner is not the end of the process; it is the **anchor determining who holds authority to challenge, decide, and bear accountability** when new data, copies, purposes, or risks arise. A production release passes only within verified scope, not because every table row has an owner email string.

## 47. Edge cases when identifying owners

### 47.1. One data domain across multiple legal entities

A corporate group may run a shared platform with separate controllers/processing roles. Internal owners must map accurately to entities/processing activities/contracts rather than picking one company-wide executive to cover all responsibilities.

### 47.2. Shared data products across multiple regions

There may be a global source data owner and regional process owners due to differing local purposes/recipients. Reporting lines and conflict escalation must be explicit; one owner string never auto-authorizes cross-border transfers.

### 47.3. Delegated stewardship and outsourced governance

External consultants may maintain catalogs or propose labels, yet organizational accountable authority and legal roles require evidence. Never offload all obligations onto a vendor contract.

### 47.4. Data primarily public with personal logs

A public product catalog still carries author/editor metadata, access logs, or subscriber activity. A public content owner may be insufficient for analytics log data; separate related assets.

### 47.5. Transient real-time objects

Transient request bodies, streaming events, ephemeral caches, or in-memory inference prompts are still processing/copy paths. Assign ownership by activity/schema and service boundaries instead of forcing a catalog row per event.

### 47.6. Homogeneous assets with valid inherited ownership

Individual named owners are unnecessary for every CSV file if policy defines owner inheritance over a well-scoped folder/data product, with bounded semantics, runtime evidence, and exceptions. Test inheritance gaps and source drift.

### 47.7. Owners can be groups, not “everyone”

A governance-approved team/group owner has a named accountable lead and delegation, expiry, and deputy. An alias like `data-team@example.invalid` pasted globally is insufficient.

### 47.8. Temporary owners during incidents

An incident commander may coordinate containment before identifying the permanent business owner per delegated authority. Interim owners do not gain authority to approve unrelated marketing exports.

### 47.9. Immutable backups

Lacking granular deletion does not mean lacking an owner. DR, business data owners, and legal authorities must establish retention/restore constraints, residual windows, and honest physical erasure limits.

### 47.10. Unused assets with active obligations

Zero active API calls does not permit deletion. Data owners/lifecycle archive owners must persist for records within retention or under legal holds.

### 47.11. Ownership vs. property rights

“Data owner” can mislead people into thinking the company owns personal data in an absolute sense. Governance documentation must clarify it is an accountability role; subject/organization rights and obligations still apply.

### 47.12. Unclear legal/designation roles

Privacy officer/DPO/legal counsel involvement must reflect actual applicability, never declaring statutory compliance casually. Record UNKNOWN with a qualified responsible reviewer rather than filling in approved to pass a gate.

## 48. Audit assessment: what does it prove and not prove?

### 48.1. Evidence tiers

| Evidence | Can prove | Cannot self-prove |
|---|---|---|
| OwnerName non-null | Metadata declared | Identity/current authority |
| Directory ACTIVE | Principal is active | Domain mandate |
| MandateRef approved | Scoped delegation exists | Owner accepted the asset |
| AcceptedAt signed | Owner agreed within scope | Classification/purpose accurate |
| Data dictionary reviewed | Semantics inspected | Gateway enforces fieldset |
| PurposeRef approved | One activity has a decision | Every third-party use allowed |
| IAM configured | Policy configured | Effective runtime permissions |
| Integration negative test | Forbidden marker absent in test scope | Zero leaks across all production |
| Positive test | Minimal business flow works | No hidden backup copies |
| Vendor attestation | Provider confirms within stated scope | Byte-level self-verification |
| Source scan healthy | Connector completed declared scope | Unseen shadow assets do not exist |
| Closure review | Known findings handled per evidence | Zero future risk |

### 48.2. Minimum audit packet

~~~text
AssessmentRef and release scope
Source asset/field/copy and activity inventory version
Owner assignment, verified mandate and acceptance
Delegations, deputies and escalation routes
Classification/necessity/purpose review references
Recipient, vendor and contract review references
Retention/hold/deletion and backup responsibility map
Positive and negative runtime test evidence
Source scan health and independent denominator
Exceptions, risks, owner decisions and expiry
Unverified provider/legacy copies with follow-up
Authorized release decision and next review
~~~

### 48.3. Evidence must be protected

Owner metadata and data-map paths can reveal business architecture; never attach customer names, government IDs, credentials, or real raw payloads to audit packets.

### 48.4. Sampling vs. exhaustive proof

Reviewing 20 high-risk records yields sample evidence, not proof that all 20 million rows lack unsupported fields. Report sampling methods, limits, and synthetic corroboration.

### 48.5. External provider claims

A vendor's hosting security report does not prove deletion/training settings for a specific product feature. Scope/effective dates and gaps need accountable owners.

### 48.6. Never substitute green labels for results

A release with READY owners yet UNKNOWN legal/provider/technical status must display partial readiness and required decisions overall.

## 49. Production anti-patterns in assigning data owners

| Anti-pattern | Consequence | Fix |
|---|---|---|
| Checking only ownerRef non-NULL | Fake coverage | Authority/acceptance verification |
| Defaulting one owner for all assets | Nobody actually owns domains | Business ownership mapping |
| Last committer = owner | Confuses operator with decision authority | Mandate and acceptance |
| Data owner = DBA | Purpose/retention unclear | RACI |
| Data owner = privacy officer for all datasets | Governance role overloaded | Domain owners |
| Vendor as sole owner | Internal accountability missing | Processing/vendor owner |
| Preventing owners from rejecting assignments | Rubber-stamping | Reject/reassign workflow |
| Owner group lacking a lead | Escalation dead end | Verified team authority |
| Active owner whose role lacks authority | False approval | Validate mandate |
| Departed owner left un-updated | Stale approval | Directory/reorg triggers |
| V1 acceptance auto-applied to V2 | Schema creep | Versioned scope |
| Source owner covers all derived outputs | AI/BI purpose creep | Downstream ownership |
| DB owner while omitting topics/DLQs | Unowned raw copies | Lineage and broker map |
| Data owner unaware of retention | Over/under-retention | Owner + legal/lifecycle policy |
| Single label for all fields | Wrong masking/access | Field-level review |
| Ownerless so immediately delete | Hold/records harm | Authorized disposition |
| Ownerless so copy everything | Overcollection | Restricted triage |
| Owner gets READ_ALL by default | Secondary exposure | Least privilege |
| Owner self-signs all exceptions | Conflict of interest | Separation of duties |
| Group owner shared mailbox expires | Silent orphan | Operational contact tests |
| Owner assignment lacks expiry/review | Role drift | Event-driven re-attestation |
| CI checks only owner.yml | Console/SaaS exports unseen | Runtime monitoring |
| Owner accepted = legal basis | Wrong authority | Separate legal review |
| Owner accepted = production ready | Security controls untested | Typed release gates |
| Candidate label = approved | FP/FN propagate | Reviewed oracle |
| Consent changes without updating workflows | Purpose misuse | Eligibility checks |
| Old backup ownerless post-migration | Resurrection/retention gaps | DR handover |
| Test clone called synthetic | Raw production copies | Provenance verification |
| Logs/APM lack data owners | Uncontrolled telemetry | Data-flow ownership |
| AI model owner approves raw training | Secondary use | Separate activity review |
| Vendor backup API returns 202 = erased | Unsupported claim | Scoped assurance |
| Scanner 403 yet dashboard 0 orphans | False green | Health and denominator |
| Production tests check only deny | Deny-all passes | Positive business tests |
| QA uses raw customer data | New privacy incident risk | Synthetic-first |
| Owner signing discards versions | Cannot audit past decisions | Immutable-ish history |
| Exception expiry updates only DB row | IAM grant persists | Effective reconciliation |
| Source decommission deletes owner | Orphaned copies | Lifecycle closure |
| Handover via email without authority | Untrusted acceptance | Verified approval workflow |
| KPI rewards 100% owner assignment | Blind assignment | Weighted verified coverage |
| Multiple owners all marked A | Decision deadlock | One authority per decision scope |

## 50. Hands-on exercise: building a production ownership gate

**Context:** A multi-tenant Spring Boot Commerce system has Orders, CRM SupportTickets, Kafka events, BI, an SFTP delivery partner, a model summarizer, APM logs, nightly database snapshots, and a production-derived staging copy. The catalog currently holds `ownerName` at the database level without accepted mandates.

### 50.1. Tasks

1. Distinguish DataOwner, BusinessOwner, DataSteward, TechnicalOwner, and PrivacyOfficer.
2. Build an independent inventory from CMDB/databases/brokers/buckets/vendor registries.
3. Identify assets/copies that cannot be directly cataloged and their evidence limits.
4. Select stable ownerPrincipalRef, mandateRef, acceptedAt/effectiveUntil.
5. Design owner group leads/delegates and liveness probes.
6. Create two synthetic tenants and a minimal classification matrix.
7. Map owners for Orders source, support CRM, BI outputs, and Kafka consumers.
8. Build a processing purpose/necessity matrix for STATUS/DELIVERY/AI.
9. Identify owners of logs, backups, staging, and vendor exit.
10. Design RACI for deletion/subject rights/retention/holds.
11. Write SQL for `governed_data_asset`, `owner_authority`, `assignment`, and missing-owner queries.
12. Write a YAML gate for high-risk new external transfers.
13. Write Java pseudocode verifying owner before egress.
14. Test that untrusted owner headers are ignored.
15. Test DISABLED owners and that V1 owner acceptance does not apply to schema V2.
16. Test that a valid owner with an unapproved purpose is still denied.
17. Test that legitimate approved order status endpoints remain functional.
18. Test cross-tenant resource authorization and sensitive field omission.
19. Test Kafka DLQ/raw event copy owners and retention.
20. Test that AI training features do not inherit inference approval.
21. Design a temporary orphan exception with authority/expiry.
22. Write 3 Gherkin negative cases and 3 positive cases.
23. Build dashboard metrics, including unreachable sources.
24. Draft an incident runbook when an old SFTP job reveals an inactive owner.
25. Write a go/no-go report with evidence tiers and residual copy limitations.

### 50.2. Answer guide

~~~text
Source ownership:
  verified accountable domain owner + accepted versioned scope
Processing:
  business owner decides purpose; legal review when required
Copy/operations:
  ETL/AI/SaaS/log/backup/test operators with explicit responsibility
Controls:
  source-side minimal fieldsets, tenant/resource authorization
Lifecycle:
  purpose/retention/hold/deletion ledger and restore reconciliation
Technical gate:
  owner verification AND purpose/recipient AND security tests
Unknown owner:
  defer new high-risk use; triage with interim restricted controls
Evidence:
  identity + authority + acceptance + versions + test scope
Testing:
  positive legitimate status and negative PII/tenant/vendor checks
Reporting:
  independent inventory denominator, scanner health, unknowns
~~~

### 50.3. Acceptance criteria

- No default fake owners or untrusted client owner approvals.
- Acceptance from verified authority for exact asset/activity/version.
- Owner responsibility distinct from technical operator/legal decisions.
- Orphan or stale ownership triggers defined governance workflows.
- Source and downstream data copies mapped.
- Purpose, labels, retention, and recipient decisions independently reviewed.
- No unauthorized raw external egress and no deny-all functional regression.
- Current owner, policy, and deletion states enforced at side effects/restore.
- Source and provider visibility limits reported honestly.
- No real personal data used in test fixtures.

## 51. Production checklist: Data owner assigned

The checklist applies to the release's **asset/processing/copy scope**; a PASS result holds only within the proven scope and point in time.

### 51.1. Discovery and scope

- [ ] Business release/activity scope defined.
- [ ] Independent asset inventory exists, not solely self-declared catalog entries.
- [ ] Databases, fields/nested paths, and unstructured contents in scope.
- [ ] Events/CDC/DLQs and consumer data flows considered.
- [ ] BI/analytics/AI/RAG outputs have copy/lineage maps.
- [ ] Logs/APM/support attachments and test artifacts considered.
- [ ] Backups, DR, snapshots, and restored copies considered.
- [ ] External SaaS/vendor/SFTP recipients have owner contacts.
- [ ] Source scan health and unreachable sources reported.
- [ ] Asset/schema/policy versions recorded.

### 51.2. Identity and authority

- [ ] Every material asset has an owner principal/group reference.
- [ ] Directory identity is active/verified.
- [ ] Owner holds current organizational/domain mandate.
- [ ] Ownership scope matches asset, processing activity, and decision type.
- [ ] Owner explicitly accepted, never auto-assigned to PASS.
- [ ] EffectiveFrom/Until and review due dates recorded.
- [ ] No placeholder/global default ownerName used.
- [ ] Group owners have named accountable authorities/maintainers.
- [ ] Escalation routes/backups/deputies match criticality.
- [ ] Owners do not receive default READ_ALL solely by title.
- [ ] Cannot spoof owner approvals via client headers.
- [ ] Conflict-of-interest reviews exist for high-risk decisions.
- [ ] Owner succession defined for personnel/org changes.
- [ ] History preserved to identify decision owners at past points in time.

### 51.3. Data governance decisions

- [ ] Field semantics and classifications reviewed by owners.
- [ ] UNKNOWN/UNLABELED never defaulted to PUBLIC.
- [ ] Business purposes have BOs and necessity matrices.
- [ ] Source data owners separated from downstream processing owners where needed.
- [ ] Approved fieldsets/recipients bound to purpose and action.
- [ ] Legal/notice/consent/transfer assessments performed where applicable.
- [ ] Data owner approval never treated as a lawful basis on its own.
- [ ] Access scoped by tenant/record/field/action/recipient.
- [ ] Masking/redaction aligned with utility and sensitivity.
- [ ] Data collection minimized; no full entities copied by default.
- [ ] New vendor/AI training purposes reviewed separately.
- [ ] Data lineage and derived copies carry accountability.
- [ ] Contract/subprocessor/region changes have review triggers.

### 51.4. Retention, deletion, and recovery

- [ ] Retention policies have anchors, purposes, data classes, and authority.
- [ ] Legal holds have scopes, reviews, and preservation handling.
- [ ] Deletion workflows have per-target owners and evidence.
- [ ] Cache/search/queue/log/warehouse copies included in lifecycle graph.
- [ ] Backup/DR operator and data owner responsibilities defined separately.
- [ ] Restores enforce current restrictions, IAM, and deletion/consent status.
- [ ] Test/staging clone provenance, sanitization, and cleanup reviewed.
- [ ] Vendor internal copies with limited visibility recorded as ATTESTED/UNKNOWN.
- [ ] Never claim unverified physical erasure.
- [ ] Source decommissioning does not leave retention backups orphaned.

### 51.5. Enforcement and production verification

- [ ] Release owner assignment/current scope gate passes.
- [ ] Egress gateways/APIs/DBs/brokers enforce real policies.
- [ ] Synthetic negative tests expose no forbidden data.
- [ ] Synthetic positive tests preserve legitimate business outputs.
- [ ] Cross-tenant checks function properly.
- [ ] Test harnesses verify actual source and sink activation.
- [ ] Error, retry, DLQ, and log paths tested.
- [ ] Owner/recipient/fieldset approvals version-pinned.
- [ ] Current IAM/export grants reconciled against approved policies.
- [ ] Async side effects account for revocation/ownership timing.
- [ ] Scanner health and independent coverage denominators explicit.
- [ ] Exceptions have scope/approvers/expiry/cleanup verification.
- [ ] Incident on-call/owner escalations verified end-to-end.
- [ ] Reports separate DECLARED/ACCEPTED/OBSERVED/UNKNOWN.
- [ ] No unresolved material blockers/owner gaps within approved scope.
- [ ] Go/no-go signed off by the proper release/risk authority.
- [ ] This educational material is not yet treated as production/legal QA certification.

## 52. Summary

**“Data owner assigned”** is a **demonstrable governance condition** before promoting data flows to production. It demands far more than a person or group name in a metadata table: it requires **inventory, identity, mandate, acceptance, scope, continuity, processing decisions, and real evidence**.

Ten principles to remember:

1. **Find all assets before counting owners.** Independent inventory and source health determine whether coverage is trustworthy.
2. **Assign the right accountability.** Data owners are not DBAs, technical operators, privacy officers, DPOs, or legal controllers.
3. **Verify authority and acceptance.** Email/group tags or last commits are only candidates, not approval authority.
4. **Bind owners to scope and time.** Assets, fieldsets, processing activities, recipients, copies, policy versions, and effective dates must be explicit.
5. **Ensure downstream ownership.** Kafka, BI, SaaS, AI, logs, test clones, and backups are not covered merely because the source DB has an owner.
6. **Keep purpose and data minimization distinct.** Having an owner does not authorize arbitrary collection/export/training/retention.
7. **Verify real controls.** Owner approval does not prove source serializers, tenant auth, retention jobs, or vendor egress are safe.
8. **Prevent stale/orphan owners.** Reorgs, departures, new fields, and decommissioning must trigger reassignment/reviews.
9. **Maintain business continuity alongside security.** Block unapproved high-risk transfers while testing legitimate minimal flows; never use deny-all to fake green dashboards.
10. **Report accurate evidence.** Declared, accepted, configured, observed, and uninspected are distinct levels.

**Takeaway:** When reviewing production and seeing the owner column populated, never immediately mark **“Data owner assigned: PASS”**. Ask: **“Who genuinely holds accountability and authority for this exact asset/processing scope, have they accepted and remained active, who owns the copies/recipients, which purpose/classification/retention decisions were reviewed, which tests prove the system behaves properly, and who handles changes when conditions shift?”** Only with evidence-backed answers and proper escalation does ownership become a **living production control**, not just a box on a checklist.
