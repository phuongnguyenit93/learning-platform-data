# Third-Party Owner: Third-Party Relationship Ownership in Security Assurance

## 1. Who Is a Third-Party Owner and What Are They Accountable For?

In the **Roles and Responsibilities** chapter of the **SECURITY_SECURITY_ASSURANCE** module, the **third-party owner** is the person or role **on the service-consuming organization's side** assigned accountability for managing a vendor/third-party relationship throughout its lifecycle. They ensure risks from external dependencies are identified, assigned owners, mitigated with controls, and backed by **evidence** verifying related security objectives are met.

Actual titles may be *vendor owner*, *supplier relationship owner*, *service relationship owner*, or another internal designation. Not every organization uses the exact term “third-party owner”; what matters is **written definition of responsibilities and authority**.

In a Java/Spring Boot learning platform, the system may rely on payment providers, identity providers, email/SMS gateways, CI/CD platforms, cloud, CDN, or customer-support SaaS. Each relationship introduces risks to learner data, access control, transaction integrity, availability, and supply chain. The third-party owner is the **internal focal point** preventing governance gaps when parts of work are outsourced to vendors.

A third-party owner must generally be able to answer:

1. **Why do we use this third party?** Which services, data, integration flows, and users depend on them?
2. **What risks arise?** If they suffer an incident, data breach, feature change, or outage, what consequences hit the system and learners?
3. **Who does what?** Which controls sit with the vendor, app team, infrastructure team, security, legal, and risk owner?
4. **What evidence exists?** To what degree have the vendor's capabilities and control effectiveness been evaluated, within what scope and timeframe?
5. **Who decides when issues arise?** Who remediates, who may accept risk, who approves continued use, and who holds authority to suspend integration?
6. **What happens at offboarding?** How do we revoke permissions, migrate data, delete data per commitments, and sustain operations?

> **Core point:** Outsourcing a service transfers certain operational tasks, yet does not automatically transfer risk governance accountability, data protection duties, or responsibility toward the organization's users.

### Learning Outcomes

After this lesson, learners can describe the third-party owner's duties, construct shared-responsibility matrices, organize due diligence, determine assurance levels and required evidence, handle exceptions, plan monitoring, and offboard relationships safely.

## 2. Scope of Accountability: How Third-Party Owner Differs from Related Roles

**The third-party owner is typically an internal role at the customer organization**, not the legal owner of the vendor company. The vendor's relationship contact may be called a *vendor account manager* or *vendor service owner*; they are a **partner-side contact**, distinct from the internal owner.

| Role | Typical Responsibility | Key Boundary |
| --- | --- | --- |
| **Third-party owner (internal)** | Manages relationship, dependency inventory, assessment status, open actions, contract coordination, effectiveness monitoring, and exit plans. | Does not inherently hold authority to accept all risks or replace specialist assessors. |
| **Business / service owner** | Accountable for business outcomes and service levels the system must deliver. | May concurrently serve as third-party owner if assigned, yet both duties must be documented. |
| **Risk owner** | Holds authority and accountability for managing specific risks, deciding treatment/acceptance within limits. | Risk acceptance authority does not arise merely from managing a contract. |
| **Control owner (internal)** | Implements, operates, and supplies evidence for controls owned by the organization. | Cannot shift all integration failures onto the vendor. |
| **Supplier / vendor control owner** | Accountable for controls the vendor committed to execute within their service. | Requires clauses, reports, and communication channels to verify commitments. |
| **Security assessor / TPRM / GRC** | Defines evaluation methods, inspects evidence, logs findings, and recommends risk ratings. | Assessors do not unilaterally decide business risk acceptance outside authority. |
| **Procurement / contract owner** | Negotiates, executes, tracks contracts, renewals, and usage rights per organizational workflow. | Signing a contract does not mean security due diligence is complete. |
| **Legal / privacy officer** | Reviews contract terms, data protection, retention, data transfers, and notifications as needed. | Does not replace technical testing or integration configuration verification. |
| **Incident commander / SOC** | Coordinates detection, triage, response, and communications during incidents. | Third-party owner coordinates contacts and dependency scope; does not replace response workflows. |

**One person may wear multiple hats** in small organizations. Even so, decision records must specify who is **ultimately accountable** for each risk, who evaluates evidence, and who approves exceptions. For major assurance conclusions, independent verification or peer review may be necessary to limit conflicts of interest.

### Third-Party Owner Is Not the “Person Doing Everything”

An owner may coordinate obtaining a SOC 2 report, yet security/assurance teams must read the **report's scope and exceptions**. An owner may track incident notification clauses, yet legal and data protection leads must determine **notification obligations**; response teams execute technical actions. An owner may propose accepting a vendor finding, yet the **authorized risk owner** decides within policy limits.

## 3. Shared Responsibility: Who Owns Each Control?

**Shared responsibility** describes how security tasks split between vendor and customer. Boundaries shift by service model:

| Model / Relationship | Vendor Typically Responsible For | Consuming Organization Typically Responsible For |
| --- | --- | --- |
| **Learner management SaaS** | Operating SaaS app, securing underlying platform, partial logging/backups per contract. | Provisioning/revoking permissions, tenant configs, input data, SSO integration, retention settings, live behavior checks. |
| **Cloud IaaS** | Securing physical infrastructure and committed platform services. | Self-managed OS/apps, IAM, networking, encryption, and resource configurations by service type. |
| **Payment provider** | Processing transactions and data within committed payment service scope. | Securing integrating backend, verifying webhooks, storing keys safely, confirming payment outcomes, handling local data. |
| **Identity provider (IdP)** | Operating provided authentication mechanisms within contract scope. | OIDC/SAML app configuration, token/claim validation, permission mapping, provisioning/deprovisioning, and session management. |
| **CI/CD or code-hosting SaaS** | Underlying service, infrastructure, and SaaS security features. | Repo permissions, branch protection, secrets, runners, access tokens, release approvals, artifact integrity. |

These examples are **directional**, not a universal matrix for every contract. For each specific service, read actual responsibility documentation and contract terms.

A common mistake is misreading “the vendor secures the cloud” as “all our tenant configs are safe.” If a vendor holds strong certifications yet the customer's integration account receives overly broad privileges, **risk remains on the customer side**.

### Sample Control Ownership

| Control ID | Objective | Vendor | Consuming Organization | Evidence |
| --- | --- | --- | --- | --- |
| `CTRL-EXT-01` | Data is protected inside service infrastructure | Implements controls within service scope | Chooses configs, classifies data, verifies access permissions | Scoped report/attestation + tenant configuration |
| `CTRL-EXT-02` | Only authorized individuals access the system | Provides IAM/SSO capabilities and contracted logs | Designs roles, grants/revokes access, runs periodic reviews | Approved role export, access reviews |
| `CTRL-EXT-03` | Incidents are detected and notified promptly | Detects/responds to incidents within delivery scope | Receives notices, assesses impact, responds in internal systems | Incident contacts, drill workflows, ticket templates |
| `CTRL-EXT-04` | Services and data recover per targets | Provides committed redundancy/recovery features | Defines RTO/RPO needs, verifies business flow recovery | Service commitments + appropriate drill/failover results |
| `CTRL-EXT-05` | Vendor usage decision remains valid | Supplies change updates and evidence per agreement | Tracks evidence expiration, findings, and reassessments | Risk register, review/approval records |

If a control **lacks an owner**, that is a gap needing resolution; simply writing “shared” without detailing each party's actions is unacceptable.

## 4. Third-Party Owner Engages Across the Full Lifecycle

Third-party relationships require control checkpoints from pre-integration through post-termination:

```mermaid
flowchart TD
  A["Need to use service"] --> B["Appoint third-party owner and log in inventory"]
  B --> C["Assess criticality, data, and risks"]
  C --> D["Due diligence and control evaluation"]
  D --> E{"Eligible to sign / integrate?"}
  E -- "Not yet" --> F["Supplement evidence, clauses, controls, or halt"]
  F --> D
  E -- "Eligible" --> G["Contract + responsibility matrix + onboarding"]
  G --> H["Monitor, review periodically and on change"]
  H --> I{"Incident / change / finding?"}
  I -- "Yes" --> J["Assess impact, remediate, and approve"]
  J --> H
  I -- "No" --> K{"Continue, renew, or exit?"}
  K -- "Continue" --> H
  K -- "Exit" --> L["Offboard, transfer/delete data, revoke access"]
  L --> M["Retain relationship closure evidence and residual risk"]
```

| Phase | Third-Party Owner Ensures | Minimum Output |
| --- | --- | --- |
| **Proposal** | Clear business need, owner, data processing scope, and dependent systems. | Inventory entry, business use case, data-flow diagram. |
| **Classification** | Assessment of criticality, risk, obligations, and required inspection depth. | Risk tier, risk owner, assurance plan. |
| **Due diligence** | Sufficient docs, evidence, answers, and findings to decide. | Assessment report, evidence references, treatment plan. |
| **Contract / onboarding** | Security commitments, responsibilities, audit rights, incidents, data, exit, and configs reviewed. | Contract references, RACI, integration configs, and tests. |
| **Operations** | Incidents, changes, expiring evidence, and control drift tracked. | Review logs, KRI/KPIs, finding tracker, reassessments. |
| **Renewal / change** | Prior assumptions remain valid and new risks are evaluated. | Renewal/change decision, risk acceptance if needed. |
| **Termination** | Data and access handled; replacement plan and closure evidence complete. | Exit checklist, deletion/return evidence, revocation tests. |

The owner **does not fabricate** vendor reports or answers; they ensure collection, assessment, and tracking have a clear accountable lead.

## 5. Inventorying and Classifying Third-Party Criticality

You cannot assure relationships you do not know exist. The third-party owner should maintain a **third-party inventory** recording at minimum: vendor/service name, purpose, integrated systems, exchanged data, processing regions, access types, internal and partner contacts, contracts, dependencies, and assessment dates.

A relationship might touch zero personal data yet remain **critical** if it impacts release pipelines, IAM, signing keys, or service recoverability.

### Classification Dimensions

| Dimension | Question | Example Impact |
| --- | --- | --- |
| **Data** | Does the vendor store, process, view, or transmit learner data, grades, or payment info? | Sensitive data breach, notification duties. |
| **Access privileges** | Do they hold admin, production access, tokens, webhook secrets, IAM trust, or repo read rights? | Exposure or abuse of privileged access. |
| **Availability** | If the vendor goes down for 1 hour / 1 day, what operations break? | Users unable to log in during exams. |
| **Integrity** | Do third-party outputs trigger critical data writes? | Spoofed callback marks an order “paid.” |
| **Coupling depth** | Integrated at runtime, build pipeline, or manually? Can faults propagate? | Secret leaked from CI compromises production. |
| **Concentration** | Do multiple critical services rely on a single provider/region? | Single outage triggers cascading disruption. |
| **Substitutability / exit** | Are data exports, failovers, or migration paths available? | Vendor lock-in, prolonged recovery time. |
| **Fourth parties** | Does the third party rely on critical subcontractors? | Cascading risk and lack of visibility. |
| **Legal / contractual** | Are there requirements on processing location, storage, audits, notices, subcontractors? | Unmet obligations even if tech works. |

### Example Three-Tier Internal Priority Scheme

| Illustrative Tier | Characteristics | Suggested Assurance Intensity |
| --- | --- | --- |
| **T1 – Critical** | Touches sensitive data, high privileges, or uninterruptible exam/payment workflows. | Deep pre-integration review, scoped evidence, technical and contract review, frequent monitoring, tested exit plan. |
| **T2 – Important** | Bounded operational or data impact; replaceable/mitigable with reasonable effort. | Systematic due diligence, control checks and matching evidence, periodic and trigger-based reviews. |
| **T3 – Limited** | Minimal data or access, low disruption impact, narrow usage scope. | Baseline checks, inventory control, minimum clauses, review on change. |

This is an **illustrative scale**, not a mandatory tiering in any standard. Organizations must define criteria, approvers, and review cadence; **never** assign one tier across all services merely by vendor name. One provider may offer multiple products with **different scopes, risks, and evidence**.

## 6. Due Diligence: Assessing Before Granting Access or Data

**Third-party due diligence** is gathering and evaluating information to determine whether a vendor, service, and integration satisfy risk-appropriate security requirements. The owner coordinates the review, security assessors evaluate technical controls and evidence quality, and Legal/Privacy reviews applicable obligations.

### Key Inspection Questions

| Topic | Practical Question | Requestable Evidence |
| --- | --- | --- |
| **Service & data scope** | What data is sent, where stored, how long retained, who can access? | Data flows, data inventory, security architecture, data handling policy. |
| **IAM** | Is admin MFA enforced, least privilege, access reviews, and account revocation? | IAM description, control tests/reviews, customer-side tenant config. |
| **Encryption & key management** | How is data protected in transit/at rest? Who owns keys? | Encryption design/controls, key management commitments, approved configs. |
| **Secure development** | Are SDLC, code reviews, dependency scans, and risk-prioritized patching practiced? | Dev policy, assessment outcomes, vulnerability remediation process. |
| **Incident response** | How are incidents detected, triaged, notified, and investigated? | IR policy, contact duties, notification clauses, relevant drill outcomes. |
| **Resilience / DR** | How does the service recover? Are backups, failovers, and restores practiced? | BCP/DR plans, scoped test results, SLA/SLO, committed RTO/RPO if any. |
| **Subprocessors / fourth parties** | Who does the third party rely on, is data forwarded, is there change notice? | Subprocessor list, flow-down terms, control documentation. |
| **Audit / compliance** | Do independent reports cover the exact service, region, and period? | SOC 2 report, scoped ISO/IEC 27001 cert, scope/exception letters. |
| **Exit / portability** | Can data be exported, migrated, restored, and deleted on schedule? | Exit terms, export formats, retention/deletion policies, tests if critical. |
| **Service changes** | How does the provider notify changes to APIs, regions, controls, infra, terms? | Change notification terms, release/security advisory process. |

### Reading Evidence Within Proper Scope

Never treat an independent assessment artifact as an “absolute seal of safety”:

- **SOC 2 Type 1** typically reports on control design at a specific point in time within scope. **SOC 2 Type 2** evaluates control design and operating effectiveness over a **defined period**. Check covered systems, criteria, audit opinion, exceptions, carved-out subservice organizations, and **complementary user entity controls (CUECs)** the customer must execute.
- **ISO/IEC 27001 certification** reflects a certified information security management system **within the scope on the certificate**, not automatically security certification of every API or a penetration test for the customer's app.
- **Pentest reports** must state scope, dates, versions, methodology, findings, and retest status. A summary stating “no Criticals” is insufficient if key endpoints were excluded.
- **Self-reported questionnaires** are useful inputs yet carry different independence than external assessments. Cross-check answers against inspectable evidence.

Info may be supplied under NDA, redacted, or restricted to a data room. The owner must **record exactly which evidence was actually evaluated** and restrict record access per contract.

### Handling Insufficient Vendor Documentation

Missing reports do not automatically prove a vendor is flawed, yet increase **uncertainty in assurance conclusions**. Alternative evidence may be proposed: control walkthroughs, scoped certificates, redacted audit summaries, targeted reviews on key controls, contractual verification clauses, or narrowing privileges/data isolation. If grounds remain insufficient for high risk, escalate or select another vendor.

## 7. Contracts, Security Requirements, and Evidence Rights

The third-party owner works with procurement, legal, security, and data/privacy to ensure **required controls can be demanded and verified contractually**. Contracts must match service type, risk level, and mandatory rules; the table below lists **topics to consider**, not verbatim legal clauses.

| Agreement Topic | Assurance Significance | Details to Clarify |
| --- | --- | --- |
| **Service scope & SLA/SLO** | Defines service and committed quality. | Service boundaries, metrics, maintenance, reporting, support. |
| **Data handling / DPA** | Clarifies how data is processed and protected. | Purpose, data types, legal roles, retention, subprocessors, return/deletion. |
| **Access & security controls** | Concrete requirements on essential controls. | IAM, encryption, logging, authorization, personnel and vulnerability controls per scope. |
| **Security incident notification** | Gives customer grounds to respond on time. | Contacts, notice triggers, agreed timeframes, update cadence/content, investigation support. |
| **Audit / assessment rights** | Mechanism to demand credible evidence. | Report access, supplemental reviews, confidentiality conditions, finding remediation. |
| **Change & subprocessor notice** | Catches shifts affecting risk assumptions. | Notice for subprocessor changes, processing regions, key controls, architecture/features. |
| **Business continuity & DR** | Verifies continuity/recovery capability. | Appropriate RTO/RPO targets, testing, plans for widespread outages. |
| **Vulnerability remediation** | Tracks fixes for critical flaws. | Severity tiers, risk-based timelines, finding notice, retest evidence. |
| **Termination / exit** | Reduces lock-in and leftover data risk. | Export formats, transition support window, deletion/retention confirmation per obligations. |
| **Liability / insurance** | Allocates certain financial/contractual consequences. | Do not treat indemnity clauses as replacements for technical controls or legal duties. |

**SLA (Service Level Agreement)** defines committed service levels; **RTO (Recovery Time Objective)** is the target time to restore operations; **RPO (Recovery Point Objective)** is the tolerable time-window of data loss. These are three distinct concepts. For instance, “99.9% uptime” does not prove exam data recovers within RPO after data loss.

Incident notification timelines **have no single number valid for every vendor**. Reconcile applicable obligations across laws, contracts, and internal policies, clarifying when the clock starts and who receives notices. Storing only a generic support email without testing escalation paths is inadequate for critical services.

## 8. Assurance Claims, Evidence, and Findings for Vendors

A security requirement needs a **verifiable claim** and scoped evidence. The third-party owner should align traceability:

```text
Asset / Business objective
  -> Third-party risk scenario
  -> Security requirement
  -> Shared-responsibility control
  -> Assessment procedure
  -> Evidence (provider + customer)
  -> Finding / residual risk / decision
  -> Reassessment trigger
```

Examples:

| Risk ID / Claim | Control and Executing Party | Needed Evidence | Limitations to Evaluate |
| --- | --- | --- | --- |
| `TP-RISK-01`: only authorized accounts view learner records | Provider secures SaaS platform; customer provisions/reviews roles and SSO | Scoped provider assessment; tenant role export; access reviews; negative tests | Provider report does not prove customer tenant config is right. |
| `TP-RISK-02`: payment callbacks cannot forge transactions | Provider emits signed messages; backend verifies and prevents replay | Protocol docs, integration tests, webhook verification, sanitized logs | Staging tests do not prove production keys/configs match. |
| `TP-RISK-03`: during IdP outage, critical ops handle per target | Provider meets committed resiliency; customer designs sessions, retries/fallbacks per risk | SLAs, BCP/DR evidence, application recovery tests | Provider uptime does not guarantee all app features operate. |
| `TP-RISK-04`: CI tokens do not grant excessive privileges | Provider offers IAM/repo settings; customer manages scopes, rotation, branch protection | Policy/config snapshots, access reviews, pipeline checks | Provider certificate does not replace auditing service account rights. |

### Evaluating Evidence Reliability

The third-party owner must require assessors to record:

1. **Scope fit:** does evidence cover the exact product, service, data center/region, tenant, control, and period?
2. **Provenance:** vendor self-attestation, independent third party, or direct customer test? Are actor/tool and method identified?
3. **Completeness:** were exceptions, non-applicable controls, limits, CUECs, and unassigned duties reviewed?
4. **Currency:** did the vendor change architecture, ownership, subprocessors, regions, or suffer incidents since the evidence date?
5. **Outcome:** control meets requirements, lacks sufficient evidence, or has findings requiring fixes?
6. **Storage safety:** sensitive reports are permission-controlled and retained per contract; never paste secrets or live data into public tickets.

**Findings** require observed condition, violated criterion, evidence, impact, owner, due date, and treatment plan. Never mark a finding `FIXED` merely because the vendor says “deployed”; require **retests or suitable closure evidence**. If receiving only an attestation letter, document what evidence type it is and its confidence limits.

## 9. Illustrative RACI Matrix for Third-Party Security Assurance

RACI uses **R = Responsible** (executes), **A = Accountable** (ultimately accountable within authority), **C = Consulted** (consulted), **I = Informed** (informed). The table below allocates roles **on the customer side**; vendor duties must live in contracts and a separate shared-responsibility matrix.

| Activity | Third-Party Owner | Risk Owner | Security / TPRM Assessor | Procurement / Legal | Engineering / Control Owner | Incident Commander |
| --- | :---: | :---: | :---: | :---: | :---: | :---: |
| Identify need, inventory, and integration scope | **A/R** | C | C | I | R | I |
| Propose tier and gather risk details | **R** | **A** | R | C | C | I |
| Evaluate provider security evidence | C | I | **A/R** | C | C | I |
| Align security requirements in contract | **R** | C | C | **A/R** | C | I |
| Implement and test customer-side controls | C | I | C | I | **A/R** | I |
| Decide residual risk acceptance within authority | C | **A/R** | C | C | C | I |
| Track findings, reviews, and periodic escalations | **A/R** | C | R | C | R | I |
| Handle provider-related security incidents | **R** (coordinates) | C | C | C | R | **A/R** |
| Coordinate transition/revocation at contract end | **A/R** | C | C | R | R | C |

In rows with multiple **R** roles, specify the lead owner and coordination mechanism. In the incident response row, the **incident commander** holds ultimate coordination accountability; the third-party owner serves as vendor liaison, while engineering executes assigned technical tasks. Organizations may add privacy/data owners or approving executives when workflows require.

## 10. Continuous Monitoring and Reassessment on Change

Passing an assessment prior to signing does not prove the service will continuously meet requirements. The third-party owner must maintain **continuous third-party assurance**:

| Activity | Question to Track | Evidence / Output |
| --- | --- | --- |
| **Periodic review by tier** | Are assessed risk levels and controls still valid? | Assessment updates, risk register, approval records. |
| **Track expiring evidence** | Are SOC 2/ISO reports and commitments current in period, scope, and status? | Evidence register, expiration/period dates, follow-up requests. |
| **Security advisories** | Are there vulnerabilities, incidents, or changes affecting used products? | Advisory triage, impact assessments, findings/actions. |
| **Service health & SLA** | Do availability, errors, latency, and incident support meet business needs? | SLIs/SLOs, uptime reports, support tickets, postmortems. |
| **Access and integrations** | Are API keys/tokens rotated? Do roles/accounts hold only needed rights? | Secrets inventory, access reviews, config snapshots. |
| **Change / subprocessor notices** | Did the provider add partners, change data regions or endpoints, or alter terms? | Change records, dependency analysis, acceptance decisions. |
| **Control testing** | Are customer-side integration controls still operating? | CI tests, webhook auth tests, restore/failover tests. |
| **Findings / exceptions** | Are fix dates or exceptions overdue? Is retest evidence present? | Remediation tracker, exception reviews. |
| **Concentration risk** | Has one provider or region become a single point of failure across services? | Dependency map, continuity scenarios, fallback options. |

### Out-of-Cycle Reassessment Triggers

- Vendor discloses a security incident, data breach, or material security change.
- Changes in data storage/flows, subprocessors, ownership, access rights, or authentication mechanisms.
- Application adds sensitive data flows, moves from sandbox to production, or scales user base.
- Changes in SDKs/APIs/versions, signing keys, certificates, or policies affecting integration integrity.
- Repeated SLA breaches, failed failovers, near-miss incidents, or inability to meet RTO/RPO goals.
- Provider sunsets a product, changes terms, or cannot deliver contracted evidence.
- Critical findings miss deadlines or exceptions near/reach expiration.

A trigger does not automatically require redoing **an entire audit**; first identify **which claims/controls are affected**, new risk levels, and supplemental evidence required.

## 11. Managing Fourth Parties and Concentration Risk

A **fourth party** is a vendor/dependency of the third party itself that can impact the consumed service. For example, an email/SaaS service may use another cloud region, CDN, or data processor. The organization rarely signs direct contracts with fourth parties yet still suffers consequences when fourth parties fail.

The third-party owner must collaborate to:

- Understand **critical subprocessors**, onward data flows, responsibilities, and subprocessor notice/control clauses.
- Document dependencies capable of creating a **single point of failure** or breaking RTO/RPO.
- Check whether provider evidence **excludes** subprocessor controls (e.g., carve-out method in audit reports) and which controls the customer must implement themselves.
- Evaluate **concentration risk**: multiple functions relying on one IdP, cloud account, CI provider, or infrastructure region.
- Prepare dependency-reduction, graceful degradation, service transition, or fallback plans **commensurate with risk**.

Knowing every deep-tier subcontractor is not always required. For critical services or sensitive data, focus on **dependencies that alter risks and accountabilities** and the depth of information contracts actually permit collecting.

## 12. When a Vendor Suffers an Incident: Who Does What?

A provider incident can become the consuming organization's incident if it affects security, data, or service delivery. The third-party owner acts as the **relationship and evidence coordinator**, while activating internal incident response workflows.

```mermaid
sequenceDiagram
  participant P as Provider
  participant O as Third-party owner
  participant IR as Incident commander / SOC
  participant E as Engineering
  participant R as Risk + Legal/Privacy
  P->>O: Incident notice / advisory
  O->>IR: Relay notice and dependency scope
  IR->>E: Inspect impact, contain/remediate
  E-->>IR: Telemetry, impact determination
  IR->>R: Triage consequences and obligations
  R-->>IR: Approval/notification requirements
  IR->>O: Questions and evidence needed from provider
  O->>P: Request updates and investigation details
  P-->>O: Timeline, scope, measures, and outcomes
  O->>IR: Update record, support postmortem
```

### Initial Coordination Checklist

1. **Authenticate notification source:** avoid trusting unverified emails/phishing; use contracted support/incident channels.
2. **Record timestamp and scope:** which provider, service/region, data types, APIs, tenants, start time, and current status.
3. **Activate incident process:** hand off to SOC/incident commander for triage and response decisions.
4. **Support impact reduction:** with engineering, assess locking/revoking tokens, restricting connections, failover, switching to safe modes, or pausing syncs.
5. **Assess obligations:** legal/privacy determine applicable notice deadlines and recipients; third-party owner tracks vendor fulfillment of commitments.
6. **Gather evidence:** timeline, impact scope, needed and shareable logs, root cause, fixes, and retests.
7. **Verified closure:** verify controls, update risk register, contracts/architecture, or protective rules if lacking.

Avoid automatically shipping entire logs containing learner data to vendors without confirming purpose, access permissions, and secure channels. Do not speculate on affected record counts before the vendor provides evidence.

## 13. Offboarding: Ending Relationships Without Leaving Residual Risk

Offboarding occurs upon contract expiration, unsatisfactory service, vendor replacement, or corporate M&A. The third-party owner must prepare an **exit plan during onboarding**, especially for critical services.

| Task | Risk if Omitted | Relationship Closure Evidence |
| --- | --- | --- |
| **Data inventory** | Forgotten copies, backups, exports, or data inside subprocessors. | Data inventory, retention/deletion request, confirmation per clauses. |
| **Data return / migration** | Loss of integrity or access to learner, transaction, or audit data. | Export/migration sign-offs, checksum/reconciliation, usability tests. |
| **Privilege revocation** | Tokens, service accounts, SSO trust, or support access persist post-termination. | Revocation records, access reviews, endpoint/credential checks. |
| **Valid data deletion / retention** | Retained past limits or deleted against mandatory retention rules. | Processing requests and confirmations, legal holds, owner tracking. |
| **Service cutover / fallback** | Disruptions to payments, logins, emails, or build releases. | Cutover checklist, rollback tests, acceptance results. |
| **Logs, audits, and evidence** | Insufficient data to investigate future disputes/incidents. | Retention plan, permitted evidence storage location. |
| **Contract / finding closure** | Unresolved support, patching, or refund obligations. | Contract closure, outstanding actions, final risk decision. |

**An email stating “we deleted your data” does not prove all data is gone** if the contract permits backup retention or subprocessors have not expired retention windows. Assess scope, timelines, exceptions, and collectable evidence types per service model.

For authentication systems, never disconnect an IdP before verifying login and account recovery fallbacks; for payment providers, verify reconciliation, refunds, disputes, and legally required records post-transition.

## 14. End-to-End Example: Third-Party Owner for a Payment Gateway

Suppose a Spring Boot learning platform engages a **payment provider** to collect tuition. `payment-service` creates payment intents, receives webhooks, and updates order status; the app stores learner order records while the provider processes transactions within agreed scope.

### Risk Scenarios and Boundaries

| ID | Scenario | Vendor Responsibility | Learning Platform Responsibility |
| --- | --- | --- | --- |
| `RISK-PAY-01` | Spoofed webhook marks an order as paid. | Provide webhook/signature auth mechanisms and key rotation docs. | Verify signature matching version, anti-replay, idempotency, reconcile amount and order ID. |
| `RISK-PAY-02` | Integration token/API secret leaks. | Credential/rotation/revocation mechanisms and committed notice. | Store secrets securely, limit scopes, rotate, and monitor credentials. |
| `RISK-PAY-03` | Provider outage when learners enroll in courses. | Resiliency, SLA, support channels, and service status. | “Pending confirmation” state, bounded retries, avoid double-charging/orders, proper messaging. |
| `RISK-PAY-04` | Provider processes data outside agreed scope. | Comply with data processing limits per obligations/terms. | Send only minimal data, manage contracts, and assess storage regions. |
| `RISK-PAY-05` | Provider or subprocessor changes unassessed. | Notify per agreement and sustain controls. | Assess impact, update inventory, and request evidence. |

### Owner Role Across the Workflow

1. **Pre-integration:** third-party owner documents use case, data flows, tier, contract owner, risk owner; works with security to review evidence and engineering to design permission boundaries.
2. **During development:** engineering verifies webhooks, orders, refunds, idempotency, and secret management; assessors verify scenarios; third-party owner tracks open provider findings.
3. **Pre-release:** third-party owner confirms due diligence dossier, contract, provider contacts, release criteria, and any authorized exceptions; release approvers decide per process.
4. **In operations:** monitor incidents, failed webhook rates, API changes, evidence, and provider health; escalate when needed.
5. **When switching gateways:** coordinate transaction reconciliation, refunds, retained data, migration tests, credential revocation, and contractual data confirmations.

### Sample Requirements and Test Cases

| Requirement | Acceptance Criteria | Evidence |
| --- | --- | --- |
| `REQ-PAY-01`: never trust unverified webhooks | Invalid/expired signatures or replayed messages rejected per provider protocol; no unauthorized updates | Integration test report, sanitized log samples, validator review |
| `REQ-PAY-02`: payment status must match transaction | Updates occur only after verifying transaction ID, order, amount, and status per protocol | Wrong amount, wrong order ID, duplicate event tests; reconciliation |
| `REQ-PAY-03`: secrets never leak | Not hardcoded in source/logs; minimal scopes, rotation tested | Secret scanning, configuration review, rotation record |
| `REQ-PAY-04`: outages do not harm learner rights | Unconfirmed states remain consistent, retries bounded, no course access granted before payment verified | Chaos/failure scenarios, recovery tests, monitoring |
| `REQ-PAY-05`: clear notice duties and contacts | Receiving channel, on-call owner, and response SLAs exist per contract | Contract reference, incident contact exercise |

An illustrative Java structural snippet for **separating webhook verification from state updates**:

```java
public void handlePaymentWebhook(
        byte[] rawBody, String signatureHeader) {
    // Verifier must follow the provider's exact protocol,
    // check timestamps/nonces where required, and prevent replay.
    VerifiedPaymentEvent event =
        paymentWebhookVerifier.verify(rawBody, signatureHeader);

    // Business service must reconcile order, currency, amount, status,
    // and process idempotently before granting course access.
    paymentApplicationService.applyVerifiedEvent(event);
}
```

`paymentWebhookVerifier` and `VerifiedPaymentEvent` are **illustrative interfaces/types**, not built-in Java APIs or a specific SDK. Never trust payment data just because a request reached the webhook endpoint; follow the chosen provider's exact verification docs and address **replay, event ordering, concurrency, duplicate delivery, and rollback**. The third-party owner coordinates so assigned controls and **evidence are sufficient**, without necessarily writing validator code.

### When a Finding Is Discovered

Suppose an assessor reproduces a spoofed webhook with an invalid signature still flipping an order to `PAID`. This is a finding in **customer-side** controls. The third-party owner:

- Confirms impact and remediation owner via engineering/incident processes; does not reflexively blame the provider.
- Coordinates checking webhook verification docs, key specs, timeout rules, and support clauses from the provider.
- Tracks the finding, risk, due date, negative test suite, and retest evidence on the target release build.
- Escalates to the risk owner/release approver if feature shutdown, exception, or interim workarounds are needed.
- Ensures provider changes that affect the validator are added to reassessment triggers.

Concluding “the provider passed SOC 2” **does not prove** the customer application's webhook verification works. This clearly illustrates **verification along responsibility boundaries**.

## 15. Sample Third-Party Owner Record and Assurance Decisions

A record may live in a TPRM system, CMDB, risk register, or GRC platform. The YAML sample below illustrates **governance content**, not a mandatory project schema:

```yaml
thirdPartyId: TP-PAY-001
providerName: "<provider-name>"
serviceName: "payment-gateway"
businessPurpose: "Tuition collection and transaction reconciliation"

ownership:
  thirdPartyOwnerRole: "payments-product-owner"
  businessOwnerRole: "learning-commerce-owner"
  riskOwnerRole: "commerce-risk-owner"
  contractOwnerRole: "procurement-contract-owner"
  securityAssessorRole: "third-party-security-assessor"
  technicalControlOwnerRole: "payment-platform-team"

serviceContext:
  tierScheme: "INTERNAL_EXAMPLE_T1_T3"
  tier: T1
  environments:
    - production
  integrations:
    - "payment-service outbound API"
    - "payment-service incoming webhook"
  dataCategories:
    - "payment-order-reference"
    - "student-contact-metadata-if-required"
  sourceOfDataFlowDiagram: "<artifact-reference>"
  contractReference: "<contract-id>"
  responsibilityMatrixReference: "<document-id>"

risk:
  riskIds:
    - RISK-PAY-01
    - RISK-PAY-02
    - RISK-PAY-03
  riskAssessmentReference: "<assessment-id>"
  residualRiskDecisionReference: "<approval-id>"

assurance:
  claims:
    - "CLAIM-PAY-WEBHOOK-AUTH"
    - "CLAIM-PAY-RESILIENCE"
  providerEvidence:
    - artifact: "<provider-assessment-reference>"
      scope: "service/product and evaluation period"
      validUntil: "<review-due-date>"
  customerEvidence:
    - artifact: "<integration-test-build-id>"
      scope: "webhook and payment state transitions"
  gaps:
    - id: "FIND-PAY-07"
      ownerRole: "payment-platform-team"
      dueDate: "<ISO-8601-date>"
      status: "OPEN"

monitoring:
  reviewDueDate: "<ISO-8601-date>"
  reassessmentTriggers:
    - "Provider incident or material security advisory"
    - "Webhook signature/SDK/API change"
    - "Change in payment data categories or storage region"
    - "Contract renewal or critical finding overdue"
  providerIncidentContactReference: "<restricted-contact-record>"

exit:
  exitPlanReference: "<exit-plan-id>"
  dataExportAndDeletionRequirements: "<contract-clause-ref>"
  credentialRevocationOwnerRole: "payment-platform-team"
  lastExerciseReference: "<exercise-id-or-not-yet-tested>"
```

The `validUntil` field is an **internal target date for re-reviewing evidence**, not automatically the legal expiration date of a certificate. Contracts and emergency contacts may hold sensitive details, so store via **access-controlled references** rather than copying into public repositories.

### Short Decision Record Sample

> **Decision TP-2026-017:** Proceed with payment provider integration for production payment functionality on release X after webhook verification and reconciliation tests passed. Scope: service A, region B, payment creation and webhook receipt flows. Evidence: build X test report, security review Y, provider assessment Z within the reviewed period. Insufficient evidence verifying recovery after prolonged outages; action assigned to platform team before date D. Risk owner approved residual risk per record R, conditioned on SLA monitoring and reassessment if the provider alters APIs or suffers an incident. Third-party owner: role O.

Such decisions show later evaluators **who, why, within what scope, and based on what evidence**. Missing facts must be explicitly noted rather than fabricating `PASS` statuses.

## 16. Metrics Helping Owners Spot Risks and Assurance Gaps

**KPIs** reflect task execution levels; **KRIs** reflect risk exposure or trends. The same data can serve different purposes, provided definitions are explicit.

| Metric | Meaning | Interpretation Caveat |
| --- | --- | --- |
| % of critical third parties with approved owner and tier | Relationship governance coverage. | Having an owner on paper does not prove controls work. |
| % of critical partners with scope/period-valid assessment | Periodic assurance coverage. | A report within the year can still mismatch changed products/regions. |
| Critical / overdue findings by tier | Surfaces backlogs needing escalation. | Counting findings omits impact; inspect criticality. |
| % of overdue or unapproved exceptions | Accepted risks lacking control. | Signed exceptions do not reduce risk. |
| Providers causing disruptions exceeding service targets | Dependency/resilience signal. | Distinguish vendor faults from customer integration bugs. |
| Time from incident notice to internal impact assessment | Measures intake and coordination speed. | Fast response with wrong triage is unhelpful. |
| % of T1 relationships with appropriately tested exit plans | Measures lock-in reduction capability. | Written plans are insufficient without export/restore tests. |
| Material provider changes lacking impact assessment | Signals risk of stale evidence. | Must define what counts as “material.” |

For instance, “100% of third parties are ISO certified” **is not** a sound assurance metric if certificates omit consumed services or customer configs remain untested. Prioritize **high-value evidence for critical claims** over raw document volume.

## 17. Common Pitfalls and How to Fix Them

| Pitfall | Consequence | Fix |
| --- | --- | --- |
| “Large vendor so no assessment needed.” | Misses scope, obligations, and customer-side configurations. | Classify risk by service, data, and integration design. |
| “Third-party owner is the vendor's rep.” | No internal focal point holding accountability. | Appoint an internal consuming-org owner and a separate vendor contact. |
| “Signing the contract finishes security assurance.” | Lacks control verification and residual risk review. | Link requirements, evidence, findings, and approvals. |
| “SOC 2/ISO proves all integrated systems are safe.” | Confuses scope and omits user entity controls. | Read scope, exceptions, period, CUECs, and test customer side. |
| “Uptime SLA means no data loss.” | Ignores RPO, backups, and restores. | Define data/recovery targets and test per risk. |
| “Provider owns all API-related incidents.” | Missing owners for authz, secrets, or webhooks on customer side. | Build a per-control shared-responsibility matrix. |
| “Assessed once works forever.” | Evidence goes stale after changes/incidents. | Set review cadences and reassessment triggers. |
| “Vendor promised fixed so close finding.” | No proof fix is effective. | Demand retests/appropriate attestations and note limits. |
| “Ending contract deletes all accounts.” | Data, keys, integrations, and subprocessors linger. | Step-by-step verifiable offboarding plan. |
| “One owner can accept all risks since they manage the service.” | Oversteps authority, lacks escalation. | Define risk owners and approval matrices. |

## 18. Practice Scenarios and Self-Check Questions

### Scenario 1: SOC 2 Report Available, Yet Tenant Checks Missing

A classroom management SaaS delivers a clean SOC 2 Type 2 within its reported scope. However, the internal team left learner accounts permitted to view other classes' rosters.

**Question:** How should the third-party owner report assurance status?

**Guidance:** Do not declare the security objective met. Separate provider controls from customer configuration and authorization. Open an internal finding, assign a remediation owner, test tenant-scoped access, and reconcile CUECs/shared responsibilities.

### Scenario 2: Provider Changes Data Processing Region

The vendor announces a change in learner data storage region at renewal, while the prior contract and initial review relied on a different region.

**Question:** Automatically renew since the certificate is still valid?

**Guidance:** No. The owner works with Privacy/Legal, security, and business/risk owners to re-evaluate processing location, subprocessors, terms, data diagrams, obligations, and appropriate evidence before approving the change.

### Scenario 3: Partner Supplies Only a Summary Report

An IdP provider shares only an assessment summary, while the platform relies on it for logins during online exams.

**Question:** Does a missing full report mean the provider is definitely insecure?

**Guidance:** Cannot conclude that. Yet an assurance gap exists. Seek verifiable alternative evidence, combine failover/session tests, document dependency risk, and escalate if evidence falls short for criticality.

### Scenario 4: Vendor Incident Announced Only via Email

A generic email announces leaked credentials; the third-party owner sees it but does not yet know which integration tokens were affected.

**Question:** Wait for the final root-cause report before acting?

**Guidance:** Validate the notice and trigger response workflows—identify credentials, privilege scopes, revocation/rotation capability, monitor anomalies, and engage the provider immediately per impact. A final root cause completes investigation and fix verification, not the start of impact containment.

### Scenario 5: Contract Expired, Yet CI Token Remains

Development moved repos to a new platform; the old contract closed, yet an old deploy token still holds repo read access and access logs were never checked.

**Question:** Which third-party owner duties remain unfinished?

**Guidance:** Coordinate token revocation, sever trust/SSO, audit lingering permissions, retain revocation evidence, and verify data was exported/deleted or retained per obligations; verify with engineering and security.

## 19. Task Checklist for the Third-Party Owner

Before signing, integrating, renewing, or closing a relationship, verify:

1. **Ownership:** Are third-party owner, risk owner, technical control owner, contract signer, and vendor contact clear?
2. **Scope:** Are service name, product, environments, data flows, privileges, processing regions, dependencies, and consumers defined?
3. **Criticality:** Does the tier have rationale covering data, impact, availability, concentration, and exit conditions?
4. **Requirements:** Do security objectives, criteria, provider controls, and customer controls have clear owners?
5. **Due diligence:** Was evidence reviewed for **exact scope, evaluation period**, exceptions, and CUECs? Are alternatives used if missing?
6. **Contract:** Do security, incident notice, audit rights, subprocessors, data handling, and exit clauses meet needs?
7. **Integration:** Were authorization, webhooks/tokens, idempotency, sensitive data, and matching failure modes tested?
8. **Decision:** Do findings, residual risks, and unmet conditions have properly authorized decisions, due dates, and evidence?
9. **Operations:** Are review cadence, contacts/escalation, KRI/SLAs, change triggers, and protected evidence storage in place?
10. **Exit:** Are data migration, access revocation, deletion/retention checks, and cutover tests appropriately planned?

A third-party owner succeeds when **no risk or control gets lost in the gap between two organizations**. Success shows through a clear relationship inventory, concrete accountability, evidence-backed reviews, authorized risk decisions, tracked remediation through verification, and the ability to sustain or exit relationships safely.

### Reference Frameworks for Further Study

- **NIST Cybersecurity Framework (CSF) 2.0, Govern / Supply Chain Risk Management:** connects governance accountability to supply chain risk management.
- **NIST SP 800-161:** cybersecurity supply chain risk management practices.
- **NIST SP 800-53 and SP 800-53A:** security/privacy control catalogs and control assessment procedures.
- **ISO/IEC 27001 and ISO/IEC 27002:** information security management systems and controls, including supplier relationships per scope.
- **ISO/IEC 27036:** information security guidance for supplier relationships.
- **ISO/IEC 27017 and 27018:** cloud security controls and personal data protection guidance in certain cloud contexts.
- **SOC 2 reporting:** reporting on service organization controls per defined scope, criteria, evaluation period, and methodology.
- **OWASP ASVS and OWASP Web Security Testing Guide:** assists crafting requirements and testing web/API integration controls.

When using these frameworks for official records, verify **versions, clauses, applicability scope, and organizational obligations**. Tiers, RACI matrices, templates, and scenarios in this lesson are **illustrative for learning**, not replacements for approved contracts or policies.
