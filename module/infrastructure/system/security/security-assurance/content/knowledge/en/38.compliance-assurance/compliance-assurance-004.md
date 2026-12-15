# Applicable regulation: Identifying applicable laws and regulations and proving compliance

## 1. What is an applicable regulation?

**Applicable regulation** refers to the set of active laws and regulations that **actually bind a legal entity, activity, system, data class, or business relationship within a specific scope**, after reconciling applicability conditions against real-world facts. In compliance assurance practice, the first question is not "are we compliant with Regulation X?" but **"does Regulation X apply, to whom, which clauses, since when, under what conditions, and based on what authority?"**

An enterprise with offices in Vietnam, running software services in the cloud, and serving customers across multiple regions cannot assume *every* regulation of all regions applies, nor conclude it only needs to check the laws where servers reside. Legal scope can depend on operating locations, customer segments, service nature, data types, processing roles, industry sectors, cross-border service delivery, and sector-specific rules.

In the **Compliance assurance** chapter of the **SECURITY_SECURITY_ASSURANCE** module, we learn to construct **evidence-backed arguments** from risk analysis and legal requirements to security controls, testing, audits, and finding remediation. A compliance conclusion is trustworthy only when **applicable regulatory scope (applicability)** is determined first, followed by evaluating **fulfillment of obligations (compliance)**.

Examples:

- A company holding personal data may carry certain data protection obligations, yet determining exact clauses requires knowing each party's role, data subjects, processing activities, locations, and current law.
- A company using cloud services is not automatically subject to all banking-specific regulations just because its cloud provider also serves banking clients.
- An ISO/IEC 27001 certificate or SOC 2 report can support **assessment evidence**, yet by themselves they **are not always mandatory law**. They may become obligations under contracts, licensing conditions, or sector rules if appropriately referenced.

**Objective:** know how to identify what is genuinely mandatory, what is another type of commitment, and where data remains insufficient to conclude; thereby organizing an evidence-based control program that avoids both missed obligations and "paper compliance."

### Learning Outcomes

After this lesson, learners can:

1. Distinguish applicable laws/regulations, voluntary standards, contractual requirements, and internal policies.
2. Build a **regulatory inventory** linking legal entities, systems, data, activities, and jurisdictions.
3. Perform an **applicability test** based on scope and conditions in authoritative texts.
4. Establish an **obligation register** linking clauses to control owners, tests, and evidence.
5. Handle **APPLICABLE / NOT_APPLICABLE / CONDITIONAL / UNDETERMINED** statuses and authorized exemptions.
6. Verify effectiveness over time, detect changes, and re-assess following material changes.
7. Report assurance results stating clear scope, limitations, findings, decisions, and retest plans.

## 2. Do not confuse applicability with compliance

Three questions must be kept separate:

| Question | Content | Example Conclusion |
|---|---|---|
| **Does it apply? (Applicability)** | Does the clause bind this legal entity, activity, and timeframe? | "Clause A applies to activity P of entity E from date D." |
| **What must be done? (Obligation)** | What exact action, criterion, or outcome is required? | "Maintain processing records per confirmed requirements and conditions." |
| **Is it met? (Assurance/compliance)** | Does evidence prove the obligation is met within assessment scope and period? | "Control C passes testing; part Q remains UNKNOWN." |

Determining that an obligation applies **does not mean** the control is PASS. A service can fall squarely within regulatory scope yet lack logs, documentation, or testability, in which case obligation assessment must output FAIL or UNKNOWN per evidence.

Conversely, having a strong security control does not make an inapplicable regulation applicable. For example, an organization implementing strong encryption still needs a separate rationale to determine whether a sector-specific regulation binds it.

### Four mistakes stemming from this confusion

- **"We comply with GDPR because we use cloud in Europe."** Cloud location alone is insufficient to determine applicability scope; legal conditions and actual processing roles must be checked.
- **"No need to assess since the company is not headquartered in that country."** Some regulations carry extraterritorial applicability criteria; full texts must be examined.
- **"We have a certificate so all obligations are met."** Certificates carry scope and validity periods, and do not cover all obligations or customer-side controls.
- **"Couldn't find documentation, so N/A."** Missing information is **UNDETERMINED/UNKNOWN**, not proof of non-applicability.

## 3. Distinguishing sources of obligations: laws, regulations, standards, and commitments

In practice, many security requirements share similar wording yet have different **sources of authority**.

| Source Type | Nature | How to Incorporate into Assurance |
|---|---|---|
| **Laws, decrees, regulations, effective instruments** | Legal obligation when applicability conditions are met. | Verify issuing authority, effective date, subjects, scope, and obligations. |
| **Sector/regulatory authority rules** | Applies to specific sectors, licenses, service types, or defined subjects. | Verify sector, legal status, licenses, activities, and active texts. |
| **Regulatory guidance** | Supports interpretation/enforcement; legal binding force depends on instrument type and legal system. | Distinguish non-binding guidance from obligations in statutory instruments. |
| **Standards, frameworks** | Usually technical/management references; sometimes become requirements when invoked by law/contract. | Record invoking source; do not assume all parts of a standard are law. |
| **Contracts/DPA/SLA** | Inter-party commitments per signed clauses and governing law. | Link legal entity, contract, version, service, and authority. |
| **Internal policies** | Governance rules issued by the organization, potentially stricter than legal minimums. | Assess as internal controls; never mislabel as statutory clauses. |
| **Public commitments** | Statements to customers/partners, potentially creating legal or commercial consequences depending on circumstances. | Review consistency, authority, and actual applicability conditions. |

A system may simultaneously face multiple layers of obligations. For example, retention requirements may arise from law, customer contracts, and internal policy; durations may differ or conflict. **Do not arbitrarily choose the shortest or longest duration** without legal review, data classification, and preservation/hold rules.

### Proper view of certifications and frameworks

**ISO/IEC 27001** is commonly used to assess an information security management system within a certified scope; **SOC 2** is a service audit report against defined criteria and scope; **PCI DSS** is a security standard in the payment card ecosystem with applicability rules tied to relationships/program rules, potentially intersecting contracts and specific regulations. Never assign universal statutory force everywhere to any standard. **NIST CSF** is generally a reference framework unless mandated by a specific regulation or commitment.

## 4. Dimensions for determining applicable regulations

A sound **applicability analysis** looks across multiple dimensions rather than relying solely on company registration address.

| Dimension | Mandatory Questions | Typical Evidence |
|---|---|---|
| **Legal entity** | Which legal entity/branch/unit conducts the activity and holds liability? | Corporate registration, group structure, contracts. |
| **Jurisdiction** | Which country/region's laws may govern the conduct? | Operations, contracts, service delivery location, transaction model. |
| **Establishment/operations** | Are there operating establishments, personnel, or stable operations in the territory? | Org charts, actual operations, and legal advice. |
| **Product/service** | What type of service; is a license or regulated sector involved? | Product catalog, licenses, business conditions. |
| **Customer/data subject** | To which group or region do customers/data subjects belong? | Service terms, customer segmentation, minimal data. |
| **Data type** | Are there personal data, sensitive info, sector records, or confidential data? | Data classification, data flow, schema. |
| **Processing role** | Controller determining purposes/means, processor, recipient/joint controller, or other role? | DPA, data mapping, responsibility matrix. |
| **Processing operation** | Collecting, accessing, storing, analyzing, transferring, deleting, or model training? | Data processing inventory, application design. |
| **Geographical flow** | Where is data stored, remotely accessed, transferred, or backed up? | Hosting config, subprocessor locations, transfer map. |
| **Threshold/exemption** | Are there thresholds of scale, revenue, headcount, licenses, or statutory exemptions? | Activity reports, evidence of meeting/not meeting thresholds. |
| **Effective period** | Is the obligation effective on assessment date; are there transition clauses? | Official text, consolidated version, amendment history. |
| **Third parties** | Which parts do vendors/subprocessors perform, and whose responsibility is it? | Contracts, CUECs, provider model, subprocessor register. |

A regulation may apply only to **one legal entity and one specific activity** within a corporate group, rather than automatically binding all subsidiaries. Conversely, examining only the contracting entity while ignoring the actual role and operations of another unit can cause omissions.

### Never treat a single indicator as conclusive proof

- **Servers located in a country** do not prove all local laws bind every operation, nor exclude obligations from other countries.
- **Website visitors from abroad** do not automatically prove active targeting of a market under every legal framework.
- **Domain name, language, or currency** may be indicators in a legal test, yet must be read alongside other criteria.
- **A vendor claiming "compliant"** does not determine whether customer-side or contractual obligations are met.

## 5. Separating fact patterns from legal interpretation

A **fact pattern** is the set of real-world facts needing confirmation prior to applying legal clauses. Classify **FACT**, **ASSUMPTION**, **UNKNOWN**, and **LEGAL INTERPRETATION**.

SaaS example:

- **FACT:** Company E signed a contract to provide SaaS P to Customer A, with user data stored in region R.
- **FACT:** Data is processed by cloud subprocessor S; observable via contracts and live architecture.
- **UNKNOWN:** Whether support staff from country T access the data; requires checking permissions and logs.
- **ASSUMPTION:** The product is used only for the customer's internal purposes; must verify with business owner and clauses.
- **LEGAL INTERPRETATION:** Whether legal clause X applies after reconciling all in-scope conditions and current law.

Confusing an assumption with a fact can strip an N/A conclusion of its foundation. Failing to record fact sources and timestamps makes it hard to know when applicability needs re-evaluation after product changes.

### One event – multiple corroborating bases

A data flow map helps identify where data travels, yet does not prove processing rights are lawful. A DPA establishes inter-party commitments, yet does not prove live production configurations match. Actual verification should use **corroboration** across contracts, diagrams, IaC/cloud state, access checks, and interviews with business owners where appropriate.

## 6. Applicability decision workflow

This workflow can run for each **(legal entity, activity/service, jurisdiction, regulatory instrument, assessment date)**.

```mermaid
flowchart TD
    A["Select entity + service + timestamp"] --> B["Gather fact pattern and evidence sources"]
    B --> C["Locate official text, effective version"]
    C --> D["Identify definitions, triggers, exclusions"]
    D --> E{"Facts sufficient to reconcile?"}
    E -->|No| F["UNDETERMINED: owner and evidence request"]
    E -->|Yes| G{"Applicability conditions met?"}
    G -->|No| H["NOT_APPLICABLE + rationale and evidence"]
    G -->|Condition not yet triggered| I["CONDITIONAL + trigger to monitor"]
    G -->|Yes| J["APPLICABLE + clauses, scope, and effective date"]
    J --> K["Decompose obligations and map control owners"]
    K --> L["Test and store compliance evidence"]
    H --> M["Review over time / changes"]
    I --> M
    F --> M
    L --> M
```

### Eight-step workflow

1. **Identify scope:** legal entity, business unit, system, activity, data type, operating location, assessment date.
2. **Identify authoritative regulatory sources:** instrument name, issuing body, version, effective date, relevant clauses, amendments/guidance.
3. **Extract applicability conditions:** defined terms, sector, role, thresholds, purpose, subjects, region, and exceptions.
4. **Collect factual evidence:** inventory, data map, contracts, licenses, roles, customer/processing context; verify source quality.
5. **Reconcile each condition:** confirm met/unmet/unknown with basis; do not infer from a single condition if law requires multiple cumulative conditions.
6. **Conclude applicability:** `APPLICABLE`, `NOT_APPLICABLE`, `CONDITIONAL`, or `UNDETERMINED`; record version and reviewer.
7. **Map obligations if applicable:** controls, owners, security requirements, evidence, cadence, and notification conditions.
8. **Monitor changes and reassess:** amended laws, shifted business conditions, changed data/customers, or newly added subprocessors.

**Critical stopping point:** incomplete documentation must not allow transitioning `UNDETERMINED` to `NOT_APPLICABLE`. For high-stakes obligations, Legal/Compliance must decide interim treatment while gathering missing facts.

## 7. Governing legal sources and validity over time

A **regulatory inventory** lacking effective versions can yield false conclusions even if content was accurate at an earlier time.

### Minimum metadata for a source

| Attribute | Why It Matters |
|---|---|
| Instrument ID / title | Identify precisely without confusing informal names. |
| Issuing authority / jurisdiction | Confirm authoritative source. |
| Official source URL/reference | Let reviewers re-check the text. |
| Publication date / effective date | Distinguish issuance date from effective date. |
| Amendment / consolidation version | Identify amended, replaced, or repealed clauses. |
| Transition / grandfathering provisions | Check transitional mechanisms if any. |
| Language / controlling text | Distinguish reference translations from legally authoritative texts. |
| Interpretation/guidance | Record interpretive sources and binding force. |
| Last legal review / reviewer | Know how current the maintained conclusion is. |
| Next review trigger | Set actions when text or operations change. |

Prioritize texts from **official legal databases, gazettes, regulators, or authoritative portals**. Blog posts, vendor summaries, and third-party checklists help orientate, yet never replace official legal sources.

### Publication date differs from effective date

An instrument may be issued at time X yet take effect at time Y; an obligation within it may have a transition period until Z. When reviewing a 2026 period, do not casually apply today's consolidated version to judge prior-period behavior if regulations changed over time. Store **effective intervals** and separate retrospective checks from current state.

**Do not infer legal hierarchy or conflict-of-laws precedence rules across countries.** If two rules appear to conflict, Legal must assess conflicts of laws, exceptions, and valid resolution paths; engineering must never "pick the easier law."

## 8. Applicable regulation register: the scoping ledger

A list containing only regulation names like "GDPR, local laws, industry standards" is insufficient. Records must be keyed by **legal entity–service–activity–instrument/clause** with justified decisions.

### Recommended fields

| Group | Sample Fields | Meaning |
|---|---|---|
| Identification | `applicability_id`, `legal_entity_id`, `service_id` | Precise join keys. |
| Target | `activity_id`, `data_categories`, `processing_role` | Real-world conditions. |
| Legal source | `instrument_id`, `provision_ref`, `source_version` | Trace clauses and effective periods. |
| Region | `jurisdiction`, `geographical_scope` | Potentially applicable boundaries. |
| Conditions | `applicability_tests`, `exclusions` | Structured reasoning. |
| Conclusion | `status`, `rationale`, `confidence` | `APPLICABLE / N/A / CONDITIONAL / UNDETERMINED`. |
| Evidence | `fact_evidence_refs`, `legal_source_refs` | Re-audit the decision. |
| Accountability | `legal_reviewer`, `business_owner`, `approved_by` | Who verified and approved. |
| Timing | `assessed_at`, `effective_from`, `next_review_at` | Freshness and legal milestones. |
| Changes | `trigger_conditions`, `supersedes`, `change_ticket` | Reassess when scope changes. |

**Keying by legal entity–service–activity** is vital. One company may offer advisory SaaS while also offering payment services; obligations for the two activities need not match. An organization can simultaneously be a data controller for internal operations and a data processor on behalf of customers for another service.

## 9. Applicability decision statuses and interpretation

| Status | When to Use | Example |
|---|---|---|
| **APPLICABLE** | Binding conditions fully reconciled against fact pattern and current source. | Obligation confirmed for activity P of entity E. |
| **NOT_APPLICABLE** | Evidence and reasoning show applicability conditions are not met in assessment scope. | Rule targets licensed activity X, while E performs no in-scope activity. |
| **CONDITIONAL** | Obligation triggers if defined condition occurs or changes. | Expanding product to a regulated customer group/region. |
| **UNDETERMINED** | Insufficient facts, legal sources, or review to confirm. | Unclear what data types a subprocessor actually accesses. |
| **EXEMPTION_CONFIRMED** | Substantiated basis that a valid statutory exemption applies to specific scope. | Legal verified conditions and boundaries of exemption. |

Do not treat **EXEMPTION_CONFIRMED** as "exempt from all obligations" if the exemption applies only to one clause or subset of targets. Store **source and scope of exemption** at the provision level.

**CONDITIONAL** is not "optional to implement." It must bind to an observable trigger and an accountable owner; once the trigger occurs, the status must be reassessed to `APPLICABLE` or another appropriate status.

Audit programs can map these statuses to a workflow featuring **HOLD_FOR_LEGAL_REVIEW** when high-risk items remain `UNDETERMINED`; never issue compliance conclusions without basis.

## 10. From applicable regulation to testable obligations

Legal texts often describe an obligation at an outcome or process level; assurance teams must **decompose** it into collectable evidence requirements without arbitrarily replacing legal meaning with improvised technical interpretations.

### Steps to decompose obligations

1. **Specify provision:** identify clause, paragraph, section, version, and effective date.
2. **Identify subject:** which party must perform and in what role.
3. **Identify action/constraint:** must do, prohibited from doing, conditionally permitted, or must report.
4. **Determine scope:** relevant data types, assets, activities, and recipients.
5. **Determine trigger/timing:** when it arises, any deadlines or check cycles.
6. **Check exceptions/qualifiers:** conditions and exemptions altering the obligation.
7. **Select controls:** policies, procedures, and technical mechanisms fulfilling the obligation.
8. **Select evidence/tests:** how to prove the control operated within required scope and period.
9. **Review with Legal/Compliance:** confirm technical mapping does not distort legal substance.

One obligation can be met by **multiple controls**, and one control can support **multiple obligations**. Model this many-to-many relationship explicitly rather than duplicating whole documents and complicating updates.

### Regulation–obligation–control–evidence matrix

| Hypothetical Provision | Interpreted Obligation | Control | Test/Evidence |
|---|---|---|---|
| REG-A `P-01` | Only authorized persons access data per role | IAM least privilege, MFA, review | Effective permission readback, negative access test, approval log. |
| REG-A `P-02` | Trace operations on in-scope data | Audit logging and retention | Source-to-sink event test, log integrity, retrieval. |
| REG-B `Q-03` | Coordination/notification workflow when defined conditions occur | Incident escalation and notification workflow | Trigger record, legal assessment, draft/approval, delivery receipts. |
| REG-C `R-04` | Maintain resilience per defined criteria | Backup, DR, BIA-driven recovery | Restore evidence, RTO/RPO, business acceptance. |
| REG-D `S-05` | Govern authorized subprocessors | Vendor/subprocessor controls | DPA, subprocessor list, change review, and monitoring. |

**REG-A/B/C/D are hypothetical instrument codes**, not real law names. The table illustrates evidence modeling; in enterprise practice, replace them with real laws confirmed effective and properly interpreted.

## 11. Example: one legal requirement with multiple control owners

Suppose an applicable regulation requires the organization to ensure activities accessing sensitive data are controlled and auditable. Fulfillment may require:

- **Data Owner:** classify data and define authorized principal groups.
- **IAM Team:** configure least privilege, MFA/SSO, and user lifecycle.
- **Platform/Cloud:** secure network paths, workload identities, and configure log sources.
- **Security Monitoring:** verify log delivery, detection, and retention per baseline.
- **GRC/Assurance:** run sampling, reconcile logs, check permissions, and compile evidence.
- **Legal/Compliance:** confirm the control set reflects specific obligations and approved scope.

If one production cloud account lacks auditing or one privileged group has not undergone access review, the outcome may be **FAIL** on operational control or **UNKNOWN** for an obligation lacking sufficient condition evidence. Do not automatically conclude every legal obligation is violated from a single telemetry gap; conversely, never conclude an obligation is met if required controls remain untested.

## 12. Common scenarios that change applicability

### 12.1. Market expansion

A service begins serving new markets, offering features to users in other regions, or opening local entities. Review **service delivery conditions, territorial nexus, sector laws, data obligations, commercial terms, and customers**.

### 12.2. Changing data processing purpose

A customer-support system starts using conversations for analytics or training AI features. This alters processing purpose and may trigger new obligations or dedicated assessments; one cannot rely on last period's data map.

### 12.3. Adding third parties or subprocessors

A new subprocessor may alter processing regions, access rights, retention periods, or data transfer flows. Update contracts/DPAs, responsibility matrices, data flows, and relevant legal conditions.

### 12.4. Changing service type or licensing

A platform shifts from pure software delivery to offering financial, healthcare, telecommunications, or specifically regulated functions. Do not assume the initial SaaS control set suffices.

### 12.5. M&A, entity split, ownership transfer

Obligations bound to specific legal entities/subjects may shift; assess impacts on contracts, data storage locations, authorities, and participating party responsibilities.

### 12.6. Regulatory amendment or transition

Changes to definitions, thresholds, deadlines, reporting obligations, or effective dates can render old records obsolete even when technical systems did not change.

## 13. Case study 1: SaaS in Vietnam serving customers across multiple regions

### Context

Hypothetical company **LotusCloud**, registered in Vietnam, provides a customer-support SaaS platform using cloud infrastructure and several sub-vendors. Currently:

- Enterprise customers in Vietnam and several other countries.
- Tenants may store end-user interactions, sometimes containing personal data.
- Support teams operate from multiple locations; a sub-vendor provides email processing.
- The company is considering actively marketing to organizations in the European Union (EU) and adding user-behavior analytics features.

This situation **is insufficient to self-conclude** whether a specific EU regulation applies. One must inspect the legal text, factors of **establishment**, offering of goods/services to identified subjects, behavior monitoring activities if any, data processing roles, and other criteria of relevant frameworks.

### Questions to verify

| Group | Question | Evidence |
|---|---|---|
| Legal entity | Who signs contracts and operates in practice? | Corporate registry, contracts. |
| Service audience | Is SaaS strictly B2B or directly serving end users? | Product terms, customer journeys. |
| Geographic scope | Does the service actively target markets/subjects in regulated territories? | Marketing, localization, pricing, sales channels, contracts. |
| Monitoring activity | Is there behavioral monitoring meeting legal definitions under review? | Product analytics design, data events, consent/config. |
| Data role | For which purposes does the company decide, and which does it process on customers' behalf? | DPA, data flow, processing purposes. |
| Data | Information types and storage locations, remote support, backups, subprocessors? | Data inventory, provider config. |
| Timing | When did features and contracts take effect; changes since last period? | Release logs, change approvals. |
| Legal source | Which official instruments, clauses, versions, and authoritative guidance apply? | Official source references and legal review. |

### Illustrative conclusions

- **Data regulations applicable in Vietnam:** must be evaluated per specific activities and conditions under **current Vietnamese law**; do not claim "all SaaS fall under all clauses" without analysis.
- **EU GDPR framework:** may require evaluating **territorial scope and activity conditions** under Article 3, alongside processing roles and concrete obligations. Merely knowing there are EU users or EU servers is insufficient to deduce all obligations apply; nor may it be excluded simply because the company is not headquartered in the EU.
- **Customer contracts:** DPAs, security clauses, audit support, and notifications may bind independently even if a specific statutory clause is not determined directly applicable.
- **New behavioral analytics feature:** is a **reassessment trigger**, not an automatic yes/no answer for every regulation.

**Key lesson:** applicability is a **legal argument grounded in a fact pattern**, and the fact pattern must be verified using evidence jointly supplied by business, product, platform, privacy, and Legal.

## 14. Case study 2: Cloud providers, shared responsibility, and sector laws

A hypothetical financial institution runs an application in the cloud. The provider holds international security certifications and publishes compliance reports for certain sectors. The application owner proposes marking all sector-specific regulations as PASS based on the vendor's certifications.

This conclusion is unfounded because:

1. **Applicability** must be determined for the financial institution, its specific activities, services, and licenses—not from the cloud vendor's customer roster.
2. If the regulation actually applies, many obligations fall under **customer responsibility**, such as tenant access controls, data classification, incident response, change control, and reporting.
3. Vendor evidence carries **scope, period, and exclusions**; a certificate does not automatically cover customer-side applications, data, or configurations.
4. **Outsourcing, data processing, and audit-right contracts** may add separate obligations requiring evaluation.
5. Reporting/incident obligations may rest with the service user, provider, or both under differing conditions.

A responsibility matrix should describe:

| Hypothetical Obligation | Provider | Customer | Shared | Evidence |
|---|---|---|---|---|
| Physical data center security | Primary | Review assurance | Possibly | Properly scoped report. |
| Tenant identity and MFA | Supplies capability | Configures and reviews | Possibly | Tenant readback + access test. |
| Logging sources and export | Platform API/mechanism | Enables, routes, retains per requirement | Yes | Config + event source-to-sink. |
| Incident notification | Informs per agreement | Evaluates own obligations | Yes | Contract, notifications, decision records. |
| Backup/restore | Service capability | Designs targets and tests | Yes | Restore tests, RTO/RPO evidence. |

This is an **example responsibility model**, not a fixed allocation for all cloud products. Read exact service documentation, contracts, and regulations determined applicable.

## 15. Privacy and cross-border data: why activity-based analysis is needed

For personal data, many legal regimes distinguish **roles, data classes, subjects, purposes, and processing flows**. The approach "we use AES encryption so we comply with all data laws" skips most non-technical requirements.

### Data processing activity record

Each activity should record:

- Business purpose and description.
- Legal entity and roles per applicable law.
- Sources, data types, and affected subject groups.
- Data flow: collection, remote access, hosting, backup, subprocessors, and recipients.
- Mechanism for handling data subject requests if corresponding obligations apply.
- Processing basis/authority, retention, deletion, and purpose limitation per relevant clauses.
- Security controls: encryption, IAM, logging, DLP, key management, incident response.
- Evidence and review results, including items still `UNDETERMINED`.

Do not assume an effective DPA suffices for every new data flow. If the product adds AI analytics, links data across purposes, or hires a new subprocessor, re-review applicability conditions and corresponding safeguards.

### Residency differs from transfer differs from remote access

- **Data residency:** storage and processing location defined by configuration/law.
- **Cross-border transfer:** moving or permitting data access across borders per definitions in relevant law.
- **Remote support/access:** remote access by personnel/entities elsewhere can raise responsibility and data-transfer questions depending on regulations.

A variable `storage_region=local` does not prove there are no backups, replication, support access, or subprocessors elsewhere. Inspect actual data flows and operational access.

## 16. Incident reporting: pinpointing exact conditions and timelines

Incident notification obligations can vary across **data protection laws, sector regulations, licenses, contracts, and regulators**. Never assign one universal deadline to all incidents.

### Trigger analysis matrix

| Attribute | Content to Clarify | Evidence |
|---|---|---|
| Incident type | Which event category triggers the obligation? | Incident classification and legal provision. |
| Entity/role | Which party must send and in what role? | Corporate/processing-role map. |
| Threshold | Conditions on data type, impact level, or risk threshold? | Impact assessment, data inventory. |
| Clock start | Which milestone starts the statutory/contractual clock? | Incident timeline, time source, and legal review. |
| Recipient | Which authority, customer, or subject must receive notice? | Regulation/contract matrix. |
| Deadline | Real deadline of the specific obligation? | Exact clause version and effective date. |
| Content | What minimum content must be provided? | Requirements checklist and approved template. |
| Updates | Are supplements/corrections required as new data emerges? | Notification log and versions. |
| Evidence | How to prove timely, accurate transmission? | Approval, transmission ID, receipt, sent payload. |

**Hypothetical example:** regulation REG-X requires notification within a legally defined window upon a type-Q incident; contract H requires notifying the customer under a different trigger. An incident may trigger **both**, one, or neither. Legal/Compliance must verify conditions—never blindly copy deadlines from one regime to another.

### Evidence to record before knowing full root cause

The organization might not yet know root cause while already having grounds to open an obligation assessment. Preserve `detectedAt`, `firstKnownImpact`, `declaredAt`, `notifiedAt`, known/unknown status, and time sources. If a log source was interrupted, record the uncertainty window rather than fabricating false precision.

## 17. Turning obligations into testable technical controls

A useful obligation register points to **control design**, **live operation**, and **collected evidence**, rather than a "Policy exists? Yes" checklist.

### Mapping examples

| Hypothetical Obligation | Control | How to Test | Evidence |
|---|---|---|---|
| Restrict data access | RBAC/ABAC, MFA, least privilege | Test permitted and unauthorized principals; review effective permissions | Access policies, test IDs, approval records. |
| Track sensitive actions | Audit logs + monitoring | Source-to-sink canary event, query per retention | Raw event reference, ingest log, retrieval. |
| Protect data at rest/transit | Encryption, key governance | Config readback, TLS verification, key access test | Crypto config, key policy, rotation record. |
| Change management | IaC review, approved release | Sample deployments, reconcile approval vs. actual state | PRs, CI checks, change logs. |
| Service/data recovery | Backup, DR, BIA | Restore and measure business RTO/RPO | Test run, recovered watermark, acceptance. |
| Govern data processors | DPA and third-party assurance | Review scope, subprocessors, incidents, exit | Contracts, vendor evidence, reassessment. |
| Incident response | Incident plan, escalation | Tabletop and verify notification triggers | SITREP, decision log, approved messages. |

### Caution when one control serves multiple regulations

An organization may share one logging service across multiple obligations. Yet when registering in the compliance register, specify **data types, asset coverage, retention, integrity, access, and test period** for each requirement. Do not assume a green SIEM proves all retention obligations are met.

Similarly, one cloud provider evidence package can support multiple regulations, yet verify **provider scope and customer-side controls** each time it is referenced.

## 18. Evidence quality: provenance, scope, freshness, and limitations

An audit can fail not for lacking a policy, but for **failing to prove the policy was enforced on the right targets**.

### Evidence quality checks

1. **Provenance:** are source of documents/control logs and collector clear?
2. **Scope:** does evidence cover the right entity, activity, asset, data, and region?
3. **Period:** does it match effective dates and the assessment period?
4. **Completeness:** were any assets, branches, accounts, subprocessors, or event types omitted?
5. **Integrity:** is data protected against unauthorized tampering/deletion?
6. **Reproducibility:** can a reviewer reproduce queries, config readbacks, or test procedures?
7. **Freshness:** do results remain valid after architectural, data, or legal changes?
8. **Contradiction:** does another source yield a different result, and was it investigated?

### Examples

- An IAM screenshot of one account does not prove all production accounts comply.
- An expired ISO/IEC 27001 certificate or one excluding the service in use is insufficient for a claim.
- A signed contract shows a commitment; it does not prove every clause operated.
- Logs with zero violation events do not prove a control passes if the collector was down.
- Passing scan results do not prove the asset inventory scope is complete.

Use **independent or corroborating evidence** wherever feasible, especially for high-risk controls.

## 19. Assurance statuses: do not merge legal and technical layers

A record should separate three tiers:

| Tier | Statuses | Question |
|---|---|---|
| **Applicability decision** | `APPLICABLE`, `NOT_APPLICABLE`, `CONDITIONAL`, `UNDETERMINED` | Does the clause bind this activity? |
| **Obligation implementation** | `IMPLEMENTED`, `PARTIAL`, `NOT_IMPLEMENTED`, `NOT_EVALUATED` | Is there a control designed/deployed to fulfill the obligation? |
| **Control assessment** | `PASS`, `FAIL`, `UNKNOWN`, `EXCEPTION`, `NOT_APPLICABLE` | Does evidence prove test conditions passed? |

For example: REG-A `P-02` is concluded **APPLICABLE** by Legal, audit logging tools are configured (**IMPLEMENTED**), yet one production cluster fails to send logs; the source-to-sink check for that cluster is **FAIL**. Do not turn partial implementation into a compliance `PASS`.

### Cases lacking sufficient evidence

A clause may be determined **APPLICABLE** while control evidence remains **UNKNOWN**. Record a finding/owner and verification plan. If the clause itself remains **UNDETERMINED**, do not generate a "compliant" or "non-compliant" conclusion at that clause level; Legal determines how to manage interim risk.

### Exceptions

Distinguish:

- **Legal exemption:** exemption existing in the statutory source, with conditions and scope.
- **Internal risk acceptance:** enterprise decision to accept risk; **does not invalidate legal obligations**.
- **Approved deviation from policy/contract:** valid only if properly authorized and not conflicting with mandatory obligations.

**There is no internal "exception" power to self-exempt from a legal obligation.** If a control fails a mandatory requirement, consult Legal/Compliance on valid measures and handling obligations; risk acceptance merely records a risk governance decision, never turning a violation into compliance.

## 20. RACI: who determines, who tests, who decides?

| Role | Responsibility | Evidence |
|---|---|---|
| **Legal Counsel** | Interpret legal conditions, exemptions, effective dates, and conflicts. | Legal analysis, official sources, and approvals. |
| **Compliance/GRC** | Maintain register, mappings, plans, and check outcomes. | Applicability decisions, obligation IDs, assessment reports. |
| **Privacy Officer / DPO (if applicable)** | Determine data processing roles, privacy requirements, and activities needing assessment. | Processing records, data map, privacy assessments. |
| **Business/Product Owner** | Confirm activities, customers, markets, products, and changes. | Business facts, product releases, owner sign-offs. |
| **Security Architecture** | Translate confirmed obligations into executable controls. | Security requirements, designs, control mappings. |
| **Platform/Engineering** | Implement IAM, logging, crypto, backups, configurations. | IaC, runtime state, tests. |
| **Security Assurance / Internal Audit** | Assess evidence quality and issue scoped conclusions. | Test results, findings, retests, independent reviews. |
| **Third-party Management** | Assess shared controls and vendors. | DPAs, SOC reports, subprocessor reviews. |
| **Executive/Risk Owner** | Decide priorities/resources and residual risk within authority. | Decision logs, remediation plans, escalations. |

### Illustrative RACI

| Activity | Legal | GRC | Business | Security | Engineering |
|---|---|---|---|---|---|
| Determine legal validity/conditions | A/R | C | C | I | I |
| Provide fact pattern and data flow | C | C | A/R | C | R |
| Maintain regulatory inventory | C | A/R | I | I | I |
| Map obligations to controls | C | A | C | R | C |
| Implement and operate controls | I | C | I | A/C | R |
| Check evidence/controls | C | A | I | R | R |
| Approve appropriate internal exceptions | C | C | A per authority | C | I |
| Analyze legal exemptions or conflicts | A/R | C | C | I | I |

This table is only a **reference organizational model**. In practice, every task needs a clear ultimate accountable person, and legal decisions must never be delegated to automation or unauthorized units.

## 21. Example YAML: a versioned applicability register

Below is a **hypothetical governance schema**, not an official template issued by any government body. Codes `REG-EXAMPLE` and `P-01` **are not real statutory clauses**.

```yaml
regulatoryApplicability:
  id: APP-2026-021
  version: "1.0.0"
  status: UNDETERMINED
  legalEntity: "company-e"
  service: "customer-support-saas"
  activity: "analytics-of-support-content"
  assessmentDate: "2026-11-28"
  jurisdiction: "jurisdiction-example"
  instrument:
    id: "REG-EXAMPLE"
    provision: "P-01"
    officialSourceRef: "legal-source://REG-EXAMPLE/version-v2"
    effectiveFrom: "2026-01-01"
    reviewedVersion: "v2"
  factualScope:
    dataCategories:
      - "customer-support-content"
      - "pseudonymous-user-identifiers"
    processingRole: "requires-legal-confirmation"
    knownProcessingRegions:
      - "region-a"
    newSubprocessor: "analytics-provider"
  applicabilityTests:
    - name: "regulated-activity-condition"
      result: "CONFIRMED"
      evidenceRef: "evidence://app-021/product-description"
    - name: "processing-role-condition"
      result: "UNKNOWN"
      evidenceRef: null
    - name: "territorial-connection"
      result: "NEEDS_LEGAL_REVIEW"
      evidenceRef: "evidence://app-021/market-scope"
  rationale: "Processing role and territorial criteria are not yet verified"
  reviewer:
    function: "Legal & Compliance"
    reviewedAt: "2026-11-28T08:30:00Z"
  nextActions:
    - owner: "Privacy"
      action: "Confirm processing role with DPA and factual data flow"
    - owner: "Legal"
      action: "Evaluate territorial criteria under current official text"
  triggers:
    - "new-processing-purpose"
    - "new-jurisdiction"
    - "subprocessor-change"
    - "regulatory-amendment"
```

Keeping status `UNDETERMINED` is the right behavior when information is insufficient. Do not fill unverified conditions with `false` just to close a workflow. Status transitions require review, new evidence, versioning, and decision audit logs.

## 22. Example JSON: obligation, control, and test evidence

Once an obligation is determined **APPLICABLE**, create a record mapping it to controls and checks. The example below is also **simulated data**, not representing actual legal compliance results.

```json
{
  "obligationId": "OBL-EX-014",
  "applicabilityId": "APP-2026-019",
  "legalEntity": "company-e",
  "service": "customer-support-saas",
  "instrumentId": "REG-EXAMPLE",
  "provisionRef": "P-02",
  "applicability": "APPLICABLE",
  "effectiveAt": "2026-01-01",
  "requirement": "Sensitive operations must be auditable",
  "legalInterpretationRef": "evidence://legal/APP-2026-019",
  "controlIds": ["CTRL-AUDIT-01", "CTRL-LOG-RETENTION-02"],
  "assessment": {
    "assessmentId": "ASSURANCE-2026-11-28-04",
    "assessedAt": "2026-11-28T09:00:00Z",
    "scope": ["prod-account-a", "prod-account-b"],
    "observed": {
      "prod-account-a": "PASS",
      "prod-account-b": "FAIL"
    },
    "result": "FAIL",
    "evidenceRefs": [
      "evidence://assurance/04/asset-inventory",
      "evidence://assurance/04/sink-canary",
      "evidence://assurance/04/config-readback"
    ],
    "finding": {
      "id": "COMP-FIND-031",
      "owner": "Platform Logging",
      "retestRequired": true
    }
  }
}
```

A control failing against internal criteria does not immediately determine exact legal consequences; Legal/Compliance must evaluate materiality, obligations, and facts. Yet a **FAIL result must never be flipped to PASS** simply because no penalty occurred or no real incident happened yet.

## 23. Illustrative SQL: finding applicability records needing review

Suppose an organization maintains `regulatory_applicability` and `business_scope_changes` tables with normalized fields. This SQL query **is strictly a reporting model**, not executable verbatim on a specific GRC tool.

```sql
SELECT
    a.applicability_id,
    a.legal_entity_id,
    a.service_id,
    a.instrument_id,
    a.provision_ref,
    a.applicability_status,
    a.next_review_at,
    COUNT(c.change_id) AS material_change_count
FROM regulatory_applicability AS a
LEFT JOIN business_scope_changes AS c
    ON c.legal_entity_id = a.legal_entity_id
   AND c.service_id = a.service_id
   AND c.is_material = TRUE
   AND c.detected_at > a.last_assessed_at
WHERE a.is_in_assessment_scope = TRUE
GROUP BY
    a.applicability_id,
    a.legal_entity_id,
    a.service_id,
    a.instrument_id,
    a.provision_ref,
    a.applicability_status,
    a.next_review_at
HAVING
    a.next_review_at <= CURRENT_TIMESTAMP
    OR a.applicability_status = 'UNDETERMINED'
    OR COUNT(c.change_id) > 0;
```

Tables, field names, timestamps, and `is_material` criteria are defined by the organization. Having a `change_id` **only triggers opening an assessment**, not proving a clause has started or stopped applying.

Pair this with legal update feeds, instrument effective dates, and contract changes. Never let automated alerts from unverified websites act as legal decisions.

## 24. Continuous regulatory monitoring: what to monitor?

Regulatory monitoring differs from subscribing to legal newsletters. It must detect changes capable of altering **applicability decisions or obligations/controls**.

### Trigger categories

| Trigger | Observation Source | Action |
|---|---|---|
| New/amended/repealed instrument | Official databases/gazettes/competent authorities | Review affected provisions, effective date, transition. |
| Definition/threshold changes | Legal monitoring + official guidance | Re-evaluate fact patterns and statuses. |
| New market or legal entity | Product/legal entity change register | Determine new jurisdictions and activities. |
| New data/AI processing purpose | Data map, DPIA/privacy review where applicable | Examine legal conditions, new obligations. |
| Vendor/subprocessor integration | Procurement + IAM + data flow inventory | Review shared responsibilities, transfers. |
| Sector/license changes | Business/legal records | Update industry obligations. |
| Cloud region/support changes | IaC config + provider notices | Review residency/transfers and security controls. |
| Incident/detection finding | Incident records + assurance findings | Evaluate notification, remediation, and evidence sources. |
| Contract renewal/change | Contract management | Update applicable commitments even if law is unchanged. |
| New assets/users | Authoritative inventory | Check obligation coverage and scope. |

### Turning triggers into controlled changes

1. Record **source, timestamp, instrument, or business change ID**.
2. Identify potentially affected entities/services/provisions.
3. Route to Legal/Compliance review instead of auto-concluding.
4. Update applicability versions and obligation mappings as needed.
5. Assign control changes, deadlines, and evidence.
6. Test, open findings, remediate, and retest.
7. Retain old/new decisions to explain why conclusions changed.

## 25. Handling conflicts, exemptions, and ambiguity

Multiple obligation sources often require coordination:

- Laws across countries impose differing retention limits or data-handling rules.
- Contracts demand faster notification than a statutory milestone, or two customers carry conflicting obligations.
- A regulation includes a specific exemption, yet internal policy sets a higher standard.
- Data is requested deleted under one purpose while simultaneously falling under evidence preservation or another retention obligation.

### Resolution workflow

1. **Separate sources of authority:** which clauses are statutory, which are contractual, and which are internal policy?
2. **Determine facts and scope:** which data and legal entities bear each obligation?
3. **Check legal hierarchy and conflict rules** with counsel under the applicable legal system—never assume universal rules.
4. **Design partitioned solutions** where needed: separate data, environments, purposes, access, retention, or customers.
5. **Document decisions and rationale:** responsibilities, timing, risk/Legal approvals, actions, and follow-up.
6. **Technologically test post-change:** config readbacks, data deletion/retention tests, access, notification routes.
7. **Track residual uncertainty:** if no valid resolution exists yet, keep status clear and escalated.

**An executive risk acceptance decision does not legalize failing to meet a mandatory legal obligation.** Exemptions or alternatives apply only when permitted by source texts and proper authority. This is a vital boundary between **risk management** and **legal compliance**.

## 26. Evaluating changes across SDLC and operations

Applicable regulations must connect to the **product lifecycle**, rather than being checked only during audit season.

| Stage | Applicability Check | Evidence |
|---|---|---|
| Product inception | Legal entity, target customers, data types, activity scope | Product proposal, legal triage, initial register. |
| Design | Data flows, processing roles, dependencies, potentially applicable sectors/rules | Architecture, threat model, privacy/legal review. |
| Development | Controls derived from confirmed obligations | Security requirements, control mapping, test cases. |
| Pre-release | Does a material change expand legal scope? | Launch checklist, legal approval, config readback. |
| Post-release | Does live operation match assumptions? | Event logs, data flow observation, access inventory. |
| Operations | Regulatory/feed updates, business scope changes, and evidence freshness | Monitoring alerts, updated decisions. |
| Incident response | Are notifications triggered under any obligation? | Incident classification, Legal assessment, notices. |
| Vendor change | Shared controls, subprocessors, and new obligations | DPA, vendor reassessment. |
| Decommissioning | Retention, data deletion/transfer, access revocation, evidence | Exit plan, deletion/transfer evidence. |

In CI/CD, systems can automatically block deploying **a configuration violating an approved baseline**. However, never turn an expression like `if customerCountry == X then GDPR=true` into a complete legal determination; legal applicability requires multiple factors and interpretive authority.

## 27. Model for testing the applicability assurance program

Beyond testing security controls, test **whether the applicability determination process catches changes and deviations**.

| Test ID | Scenario | Expected Result |
|---|---|---|
| AP-T01 | New legal entity created offering in-scope service | Regulatory inventory and owner created; legal triage opened. |
| AP-T02 | Product adds sensitive data group | Data map and applicability reviewed prior to launch. |
| AP-T03 | SaaS enters new market/region | Territorial scope evaluated; no auto PASS/N/A. |
| AP-T04 | Service adds AI processing purpose | Legal/Privacy review and new data flow mapping. |
| AP-T05 | Vendor changes subprocessor/region | Shared obligations and notification duties checked. |
| AP-T06 | Instrument changes effective date or transition | Version and effective interval updated. |
| AP-T07 | Record lacks processing role | Marked `UNDETERMINED`, not auto-flipped to N/A. |
| AP-T08 | Obligation confirmed yet control lacks telemetry | Control assessment `UNKNOWN/FAIL` per test; finding opened. |
| AP-T09 | Law applies to only one service of same entity | Neither blanket-applied to whole group nor missed on in-scope service. |
| AP-T10 | Vendor holds ISO certificate with different scope | Obligation not marked PASS solely on certificate. |
| AP-T11 | New contract requirement while regulation unchanged | Contractual obligation register updated separately. |
| AP-T12 | Risk owner "waives" legal obligation via email | Escalated to Legal; not treated as valid exemption. |
| AP-T13 | Old audit period uses amended new regulation text | Reconstruct exact effective text and evidence for that period. |
| AP-T14 | Activity stops while data remains stored | Check surviving retention, deletion, legal hold obligations. |

**Tabletops** can verify triage logic and accountability. **Functional tests** of automation check triggers, versioning, audit trails, and data sources. Still, passing workflow tests does not prove all legal conclusions are right: reviewers must still verify authoritative sources and fact patterns.

### Scoring results

- **PASS:** trigger detected, routed to right owner, reviewed with justification, and register updated per criteria.
- **FAIL:** mandatory condition unmet, e.g., new data processing feature launched without policy-required review.
- **UNKNOWN:** missing audit logs, missing sources, or inability to verify approval/assessment.
- **EXCEPTION:** valid only for internal rules if properly approved; does not waive statutory obligations by default.
- **NOT_APPLICABLE:** test lies outside described scope with justification.

## 28. Meaningful metrics and dashboards

| Metric | Interpretation | Note |
|---|---|---|
| **Applicability review coverage** | Entity–activity–jurisdiction pairs with valid decisions / total pairs needing review. | Denominator must not exclude unknown records. |
| **UNDETERMINED aging** | Count/age of records awaiting facts or legal review. | Do not drop from coverage. |
| **Legal source freshness** | Records relying on verified effective sources and versions. | An expired source causes wrong conclusions even when control tests PASS. |
| **Obligation mapping completeness** | Applicable obligations linked to control owners and tests/evidence / total obligations. | Mapping does not prove controls pass. |
| **Control evidence coverage** | Obligation–control pairs with valid evidence / required pairs. | Distinguish having evidence from `PASS` results. |
| **Regulatory change response** | Time from valid trigger to review/decision. | Separate unverified news alerts from real legal changes. |
| **Assessment overdue rate** | Decisions/assessments past policy cadence. | Can vary by risk tier. |
| **Open material findings** | Critical findings not yet retested to pass. | Matters more than total checkboxes ticked. |
| **Contract vs legal gap** | Contractual obligations lacking dedicated controls. | Do not lump all sources into "regulation." |
| **Exception expiry** | Expired internal exceptions, compensating controls, and owners. | Do not auto-count exceptions as PASS. |
| **Evidence retrieval success** | Records retrievable during test period. | Portal links do not guarantee artifacts remain accessible. |
| **Reassessment trigger completeness** | Material changes processed / changes independently detected. | Incomplete inventory creates falsely rosy metrics. |

### Numeric example

There are 50 **entity–activity–regulation relationships** to determine in a period: 35 confirmed `APPLICABLE`, 8 `NOT_APPLICABLE` with rationale, 3 `CONDITIONAL`, and 4 `UNDETERMINED`.

- **Classified with justification:** 46/50 = **92%**, if policy counts `CONDITIONAL` as a justified conditional decision with a trigger owner.
- **UNDETERMINED:** 4/50 = **8%**; these 4 records must stay in the denominator.
- **Compliance pass rate:** **cannot be derived** from the 35 `APPLICABLE` records. An obligation inventory and concrete test/control evidence are required.

If the 35 `APPLICABLE` records contain 120 obligations, each with multiple controls, measure separately **which obligations have been assessed and met**. One cannot divide certificates received by number of laws to calculate compliance.

## 29. Anti-patterns and common mistakes

1. **Using known regulations as the denominator:** misses new markets, entities, and products.
2. **Copying law lists from vendors/competitors:** fails to match legal conditions to your own business.
3. **Equating cloud location with legal scope:** ignores processing roles, subject scope, and activities.
4. **Equating contracts/ISO/NIST with law:** confuses sources of authority and exemption powers.
5. **Not managing amended texts:** citing repealed or not-yet-effective clauses.
6. **Ignoring effective/transition dates:** evaluating wrong timeframes.
7. **Writing only "Applicable: Yes/No":** lacks rationale, fact sources, reviewers, and update triggers.
8. **Treating missing data as NOT_APPLICABLE:** turns `UNKNOWN` into fake green points.
9. **Not distinguishing entities/services:** applying one group-wide decision despite differing activities.
10. **Not distinguishing controller/processor and equivalent roles:** mis-mapping obligations.
11. **Trusting 100% of questionnaire "Yes" answers:** failing to verify runtime controls and exceptions.
12. **One certificate replacing all evidence:** skips out-of-scope services and customer controls.
13. **Mapping one policy to all obligations:** unverified execution tests and data scope.
14. **Saving screenshots instead of retrievable raw evidence:** cannot reconstruct state/period.
15. **Using a control FAIL as the final legal conclusion:** lacks materiality/condition analysis and authority.
16. **Treating risk acceptance as a legal exemption:** cannot self-waive mandatory obligations.
17. **Lacking triggers when adding subprocessors/AI features:** program falls behind.
18. **Reviewing only annually:** misses mid-period laws or business shifts.
19. **Treating "no incident" as compliance PASS:** absence of events does not prove detection/controls.
20. **Omitting uncertainty:** conclusions stated stronger than supporting evidence.
21. **Not separating statutory vs. contractual notifications:** mixing up recipients, deadlines, and content.
22. **Closing findings when PR merges:** untested effectiveness of change.
23. **Not protecting compliance records:** risks exposing data maps, test results, sensitive policies.
24. **Skipping retention/exit checks upon service shutdown:** assuming all obligations end at power-off.
25. **Using automation to "interpret law" without reviewers:** risks wrong sources, conditions, and validity.

## 30. Exercises and self-assessment questions

1. Company A is headquartered in Vietnam, yet its SaaS product is used by EU customers. List the facts needing verification before concluding an EU data regulation may apply. Why is "servers in the EU" insufficient?
2. A startup releases an AI feature analyzing customer chat contents. Describe new triggers, fact patterns, and obligation groups needing review without jumping to assign specific laws.
3. A group has two legal entities: one sells software, one operates regulated financial services. Why can't both share an identical clause list?
4. An ISO/IEC 27001 certificate is valid, yet its scope covers only one office. Is it sufficient evidence for a control claim on a production SaaS in another region?
5. A regulation is issued on date D1, effective on D2, with a transition for one obligation until D3. Design effective interval fields and evaluation logic for a period falling between D1 and D3.
6. An applicability table has 18 `APPLICABLE`, 7 `NOT_APPLICABLE`, 3 `CONDITIONAL`, and 2 `UNDETERMINED`. Compute the rate of justified decisions and explain why compliance pass rate cannot be inferred from it.
7. A DPA specifies incident notification at a different threshold than a sector rule. Build a matrix of triggers, recipients, deadlines, and document sources; who approves the solution?
8. A data map notes data is "stored domestically," yet the provider allows overseas support staff to access it. What facts must be added to assess data-transfer conditions?
9. Legal determines clause P applies, yet Security cannot query cloud audit logs. Distinguish applicability status from control assessment status.
10. A manager accepts risk to skip a legal requirement due to an urgent project. Why does this decision not waive the obligation? What is the proper escalation flow?
11. Build an obligation matrix for an app using IAM, database, logging, backups, and a cloud provider. Select testable controls and evidence.
12. A vendor holds a SOC 2 Type 2 report using the carve-out method for a data-processing subservice. How do you determine evidence scope and shared controls?
13. A law amends the definition of regulated subjects while systems remain unchanged. Design continuous monitoring and reassessment triggers.
14. A `NOT_APPLICABLE` record states only "out of scope" without rationale. Which fields must be added so the conclusion is auditable?
15. Assessment results show 3/20 production accounts lack audit logs. Present control-level outcomes and steps to determine impact on applicable obligations.
16. Write example records using the lesson's YAML and JSON, describing an `UNDETERMINED` case transitioning to `APPLICABLE` upon new evidence.
17. Design access controls and retention for a repository holding legal files, technical evidence, DPAs, and third-party assessments.
18. A product shuts down while backups still hold data and contracts have not expired. Why must one not assume all obligations ended?
19. Design tests AP-T01 through AP-T14 for a multi-region, multi-subprocessor SaaS project. Distinguish process testing from legal conclusions.
20. In the LotusCloud case study, identify 5 assumptions easily mistaken for facts and which sources to inspect to verify them.
21. Distinguish `detectedAt`, `declaredAt`, and `notifiedAt`. When is `clock start` actually determined?
22. Why can a KPI of "100% regulations mapped" be untrustworthy? Propose denominators from independent product/entity/inventories.
23. Create a decision log tracking regulation v1/v2 and a business scope change so next period's assessor can reconstruct the conclusion's rationale.
24. If an internal policy is stricter than law, can an evaluation be `FAIL` on policy while not necessarily `FAIL` on law? Show how to write a scoped report.
25. Propose how to proceed when two official sources appear to conflict, translations differ, and engineering needs an urgent deployment decision.

**Criteria for strong answers:** must connect **legal entity/activity/data/territory and timeframe → authoritative legal source → applicability conditions and evidence → applicability decision → obligations → controls and checks → scoped assurance conclusion → remediation/retest**.

## 31. References and proper research practices

- **Official texts and competent authority guidance** in each country/region where the enterprise has identified a legal nexus; always verify versions, effective dates, amendments, and applicability scope.
- **Official Vietnamese legal databases** and active instruments relevant to the enterprise's actual business model, data protection, cybersecurity, transactions, and sector. Add to the register only after verifying applicability conditions.
- **EUR-Lex and official EU data protection authority documents** when researching EU obligations, including territorial scope and data roles where relevant. This lesson does not assert any specific service falls under GDPR.
- **NIST Cybersecurity Framework (CSF) 2.0:** used for governing security outcomes and control mapping; do not treat the framework as mandatory law for every company.
- **NIST SP 800-53**, governance, assessment, audit, access control, incident response, privacy, and supply-chain families as appropriate: reference for control design and testing.
- **ISO/IEC 27001 and ISO/IEC 27002:** information security management systems and control guidance; verify when they represent voluntary commitments, contracts, or are invoked by mandatory sources.
- **ISO/IEC 27701, ISO/IEC 27036, and privacy/third-party governance guidance** where in scope, supporting control design without replacing legal interpretation.
- **Contracts, DPAs, licensing conditions, customer notices, and internal policies:** vital obligation sources not always identical to regulations; maintain separate registers and reconcile.
- **BIA, threat models, data inventories, product catalogs, IAM/cloud inventories, monitoring logs, and live audit trails:** serve as fact-pattern and control-operation evidence, not standalone sources of legal determinations.

### Principles for using references

Examples in this lesson use **REG-EXAMPLE** codes, hypothetical clauses, and educational data to explain methods; they **are not legal advice** and do not replace checking active official texts. When deploying in a specific organization, Legal/Compliance must confirm clauses, legal standing, relevant regions, conditions, and actual deadlines prior to establishing binding obligations.

**Applicable regulation is a substantiated determination process**, not a list of laws checked off by intuition. Trustworthy security assurance begins with **the right entity, right activity, right data, right time, right clause, and evidence sources**, before moving to control design, testing, and remediation. Knowing **what cannot yet be concluded** is just as important as proving what has been met.
