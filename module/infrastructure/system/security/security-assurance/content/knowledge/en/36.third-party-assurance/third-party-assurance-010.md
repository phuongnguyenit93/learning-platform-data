# Vendor reassessment: Risk- and evidence-based third-party reassessment

## 1. What is vendor reassessment?

**Third-party reassessment** (or **vendor reassessment**) is the systematic review of **a third party's risk level, security control posture, and partnership conditions after service usage has begun**. The goal is to determine whether assumptions and evidence supporting prior vendor approval still hold, which changes introduce new risks, and whether the organization should continue usage, require remediation, restrict scope, or terminate the relationship.

In the **Third-party assurance** chapter of **SECURITY_SECURITY_ASSURANCE**, reassessment is an activity of **continuous security assurance**: building evidence-backed conclusions that security, privacy, resilience, and vendor governance requirements continue meeting approved objectives.

For example, a SaaS processing customer data previously held a suitable independent audit report. Six months later, the vendor adds a subprocessor, shifts storage regions, alters IAM architecture, and discloses an incident. If the organization merely archives the initial assessment without examining these shifts, the "approved vendor" label loses credibility.

Core reassessment questions:

1. Which **services, systems, and data** does the vendor currently handle compared to the prior review?
2. Has **inherent risk** changed due to data, access privileges, geography, or dependency depth?
3. Does control evidence **match the exact service, timeframe, and responsibility boundaries**?
4. Were prior findings and exceptions resolved and **retested**?
5. Have new incidents, subprocessor/fourth-party shifts, financial issues, or resilience weaknesses surfaced?
6. Who holds authority to accept **residual risk**, and what conditions govern continued use?

**Reassessment is not re-sending the identical questionnaire annually.** Questionnaires are only one input. Valuable reviews focus on changes, evidence verification, gap identification, and authorized decisions.

## 2. Distinguishing onboarding, reassessment, and continuous monitoring

| Activity | Timing and purpose | Required output |
| --- | --- | --- |
| **Initial due diligence / onboarding** | Pre-contract or pre-access; checks risks and eligibility for use | Conditional approval or rejection, scope, baseline, owners |
| **Periodic reassessment** | On a risk-driven cycle; re-evaluates evidence validity, controls, and partnership terms | Period-over-period comparison, findings, residual risk, decision |
| **Event-driven reassessment** | Upon incidents or materially impactful changes | Focused reassessment of changes/risks, expanding scope if needed |
| **Continuous monitoring** | Continuous or frequent tracking of change signals across sources | Early detection, triggers, fresh evidence, review alerts |
| **Contract / service review** | Reviews performance, terms, and service obligations | Assurance input, never replacing security control checks |
| **Offboarding / exit assurance** | Upon stopping or switching vendors | Revoked access, migrated/deleted data, retention/deletion proof per contract and law |

Continuous monitoring generates signals, while **reassessment produces evaluative decisions**. An alert about a vendor incident is insufficient to conclude breach of contract; verify source, impact on your live service, mitigations, notice terms, and evidence.

## 3. Responsibility boundaries: assessing a vendor does not transfer customer duties

An enterprise may hire third parties to run infrastructure, applications, data processing, or security monitoring. However, outsourcing **never automatically erases the enterprise's risk-governance duties and obligations over its own data/services**.

Delineate:

- **Provider controls:** what the vendor operates, such as datacenter security, SaaS platform management, staff vetting, backups, or layer-specific incident response.
- **Customer controls:** what the enterprise must execute itself, such as configuring MFA, SSO provisioning, account permissions, data-sharing policies, retention settings, log exports, and key management per service model.
- **Shared controls:** joint responsibilities such as data recovery, incident coordination, audits, subprocessor governance, configuration changes, and notification workflows.
- **Fourth-party dependencies:** the third party's own suppliers—cloud hosts, CDNs, payment processors, email services, or support vendors; risks can affect supply chains even without direct enterprise contracts.

For instance, a SaaS vendor holding security certifications does not prove the enterprise enabled MFA on SaaS admin accounts, disabled public sharing links, or exports audit logs as required. **Provider evidence and customer configuration evidence must be evaluated separately.**

## 4. Classifying vendors by inherent risk

Before requesting fresh evidence, update the **risk tier** based on real-world usage. Inherent risk reflects potential loss **prior to factoring in mitigating control effectiveness**, not brand reputation or certification scores.

| Factor | Question | Example elevating criticality |
| --- | --- | --- |
| **Data** | What data does the vendor read/store/process? | Sensitive personal data, financial records, trade secrets |
| **System privileges** | Does it hold admin accounts, API tokens, or internal network access? | Permissions to edit cloud IAM, CI/CD secrets, production DBs |
| **Disruption potential** | If the service stops, how severely do operations suffer? | A dependency halting all payment transactions |
| **Customer blast radius** | How many users or datasets are impacted? | Service processing all customer data |
| **Dependency concentration** | Are viable alternatives/exits ready? | Single provider, hard-to-migrate technology |
| **Geography/jurisdiction** | Where do data and processing occur? | Cross-border transfers needing supplemental review |
| **Subprocessors** | Whom does the third party depend on? | New analytics service accessing production data |
| **Change velocity** | How fast do architecture, APIs, data, and access change? | Frequent service, version, or deployment-model shifts |
| **Risk history** | Any incidents, audit findings, SLA misses, or chronic backlogs? | Recurring logging failures or failed recoveries |

### Illustrative internal classification scale

- **Critical:** incidents can cause severe disruption, major loss, or access to sensitive assets and high privileges.
- **High:** processes important data or acts as a significant dependency; major impact with some fallback options.
- **Moderate:** bounded data/privilege scope and business impact.
- **Low:** no sensitive data/privileges, minor impact, easily replaceable.

Descriptions are **examples**, not legal classifications or mandatory standards. Scoring may apply weights by industry, data, systems, and contract duties. Approve scoring rules prior to use rather than tweaking weights to fabricate flattering results.

## 5. Inventory and assessment boundaries

Accurate reassessment requires more than legal entity names and old contracts. Each **vendor–service relationship** needs independent identification: one company may deliver two services with vastly different risks and evidence.

### Required data fields

| Attribute | Example | Purpose |
| --- | --- | --- |
| Vendor ID / Service ID | VND-024 / customer-analytics | Links contracts, systems, and test outcomes |
| Legal entity / contracting party | Exact contracting legal entity | Determines duties and evidence scope |
| Business owner / technical owner | Customer Operations / Platform | Usage decision-maker and integration operator |
| Processing purpose | Support ticket analytics | Checks data minimization |
| Data categories | Pseudonymous customer IDs, support text | Determines privacy and retention risks |
| Access and integrations | SSO, SCIM, APIs, webhooks, data exports | Measures attack surface and shared controls |
| Hosting/location | Verified storage/processing regions | Checks geographic/data duties |
| Fourth parties | Subprocessor list and functions | Identifies chain dependencies |
| Recovery dependencies | RTO/RPO, export capability, exit strategy | Identifies concentration/continuity risks |
| Contractual controls | DPA, notice, audit rights, SLAs | Evaluates committed obligations |
| Last assessment | Version, date, approver, evidence refs | Compares prior period and freshness |
| Findings/exceptions | ID, owner, deadline, retest status | Prevents forgetting known risks |

Reconcile inventory across **procurement/contract registries, finance/payment records, SSO app lists, cloud IAM, egress integrations, DNS, secrets, and service catalogs** within authorized boundaries. Services bought via corporate cards, marketplaces, or OAuth consents absent from procurement represent **shadow third-party risk**.

Never calculate reassessment coverage solely on registered vendors; missing live relationships must enter the denominator or be explicitly flagged unknown.

## 6. When must reassessment happen? Cadence and triggers

Reassessment cadence must reflect **risk tier, service type, contractual/legal duties, and rate of change**, paired with event triggers. No single "12-month" default fits all vendors and controls.

### Illustrative schedule for policy design

| Risk tier | Illustrative holistic review rhythm | Supplemental checks |
| --- | --- | --- |
| Critical | At least on approved schedule, e.g., every 6 months | Continuous/event-driven triggers, finding and critical-service reviews |
| High | E.g., annually | New reports, incidents, and material changes |
| Moderate | E.g., 12–24 months | Contract cross-checks, changes, and valid evidence |
| Low | Proportional to risk and changes | Inventory/contract refreshes, relevant event checks |

**This is an illustrative schedule**, not a standard mandate; organizations must define their own cycles and escalation triggers. A Critical vendor may need a targeted reassessment immediately after an incident rather than waiting for the next cycle.

### Event-driven reassessment triggers

1. **Significant security incident or breach** at the vendor/subprocessor potentially touching active services or data.
2. **Data processing scope shifts:** new data types, new purposes, sensitive personal data, or feeding customer data into new AI systems.
3. **Storage/processing location shifts**, changed data residency, or subprocessor amendments.
4. **Major privilege changes:** added production integrations, OAuth scopes, API tokens, remote access, admin roles, or federation trusts.
5. **Architecture and security shifts:** changed hosting platforms, cloud regions, identity, encryption, recovery models, or log retention.
6. **New audit findings:** SOC reports with qualified/adverse opinions, material exceptions, suspended/expired certs, or narrowed scope.
7. **Service availability/DR incidents:** missed recovery targets, recurring downtime, data loss, or newly discovered concentration risk.
8. **M&A, ownership changes, or financial instability** threatening service continuity.
9. **Contract/applicable law changes** or customer demands requiring new controls.
10. **Overdue findings or unverified remediation effectiveness** from prior reviews.

Each trigger requires **signal source, timestamp, verifier, impact threshold, and action**. Not every negative headline means the vendor failed; determine whether it affects **the actual service and scope in use**.

## 7. Change- and evidence-based reassessment workflow

A workflow can follow eight steps:

```mermaid
flowchart TD
    A["Periodic schedule or event trigger"] --> B["Confirm vendor, service, and owner"]
    B --> C["Update inherent risk, data, and dependencies"]
    C --> D["Compare prior assessment against new changes"]
    D --> E["Collect scoped, fresh evidence"]
    E --> F["Check controls, CUECs, findings, fourth parties"]
    F --> G{"Sufficient evidence and compliant?"}
    G -->|Pass| H["Approve continued use within scope"]
    G -->|Control fail| I["Finding, remediation, or restrict/exit"]
    G -->|Insufficient| J["UNKNOWN and request supplemental evidence"]
    I --> K["Risk owner decides, time-boxed exceptions"]
    J --> K
    K --> L["Retest and review residual risk"]
    L --> H
    H --> M["Archive records, monitor, set next triggers"]
```

### Implementation steps

1. **Initiate assessment:** log rationale, trigger, service scope, reviewer, due date, baseline version.
2. **Confirm real usage state:** business owner updates data flows, identities, features, volumes, and dependencies.
3. **Reconcile against prior period:** review risk tier, findings, exceptions, architectural shifts, controls, and expired evidence.
4. **Issue targeted evidence requests:** prioritize independent third-party artifacts and test outputs for critical risk zones.
5. **Evaluate by control:** map evidence to requirements and scope bounds; identify gaps.
6. **Make conditional decisions:** continue, restrict data/privileges, mandate remediation, amend terms, or exit.
7. **Retest:** verify changes work effectively rather than accepting "fixed" claims.
8. **Close and monitor:** update inventory, finding register, next review triggers, and approval files.

Document **what changed since the prior cycle**. A reassessment repeating "ISO 27001 valid" while ignoring new features or recent incidents lacks depth.

## 8. Roles and RACI for reassessment

| Role | Core responsibilities | Evidence |
| --- | --- | --- |
| **Third-party risk / vendor assurance** | Manages methodology, assessment plans, findings, and record packages | Assessment IDs, baseline versions, control mappings |
| **Business owner** | Confirms usage purpose, impact, and ongoing business need | Business criticality, change approvals, residual risk decisions |
| **Security / Architecture** | Evaluates IAM, data, logging, pentests, and integration security | Technical reviews, test/evidence refs |
| **Privacy / Legal** | Evaluates data processing, notice duties, contracts, subprocessors | Legal/privacy reviews, DPAs, approvals |
| **Procurement / Vendor management** | Coordinates evidence and commitments from vendors | Contract/renewal records, evidence request logs |
| **BC/DR team** | Reviews recovery capabilities and dependencies | DR test evidence, exit readiness |
| **Vendor owner / vendor security team** | Supplies credible facts and remediation plans | Reports, attestations, fix plans, responses |
| **Risk acceptance authority** | Approves or rejects residual risk per authority | Decision records, conditions, expiries |
| **Assurance / Audit reviewer** | Checks evidence sufficiency, consistency, and traceability | QA/assessment outcomes and tests of controls |

One person may wear multiple hats in smaller firms, yet conflicts of interest require guardrails. Someone eager to rush a contract renewal is poorly positioned to **unilaterally accept a Critical finding without independent approval**.

### RACI example

| Activity | Vendor Risk | Business Owner | Security | Legal/Privacy | Vendor Manager |
| --- | --- | --- | --- | --- | --- |
| Approve reassessment scope | A/R | C | C | C | I |
| Confirm live data and integrations | C | A/R | R | C | I |
| Assess security evidence | A | I | R | C | C |
| Assess DPA and data obligations | C | C | C | A/R | R |
| Demand remediation and track | A | C | R | C | R |
| Accept residual risk | C | R (when authorized) | C | C | I |
| Close assessment and schedule next review | A/R | I | C | C | R |

**RACI is an example**, never replacing corporate decision-authority policies.

## 9. Building control matrices before requesting documents

Avoid dispatching 300-question surveys without defining **which control each answer substantiates**.

| Control ID | Objective | Evidence to inspect | Common blind spots |
| --- | --- | --- | --- |
| **TP-01** | Accurate inventory and data flows | Service inventory, architecture, API scopes | New features omitted from scope |
| **TP-02** | IAM/MFA/privileged access controlled | Access policies, review outputs, customer tenant configs | Provider reports omit customer-side privileges |
| **TP-03** | Data classified, protected, purpose-bound | DPA, encryption controls, retention, deletion tests | Unclear subprocessors or live data fields |
| **TP-04** | Vulnerability and change management active | Independent reports, fix trends, sample records | Stale scanner reports; policies lacking results |
| **TP-05** | Logging, detection, and incident response adequate | Audit coverage, sample alert/incident tests, notice runbooks | Unknown whether customer gets logs/notices |
| **TP-06** | BC/DR capable of meeting targets | Restore tests, recovery proof, RTO/RPO contracts | Backup success mistaken for restore success |
| **TP-07** | Fourth-party risks governed | Subprocessor register, material change notices | Carved-out subprocessors go unchecked |
| **TP-08** | Audit/contract rights and notice duties fit | Signed contracts, DPAs, SLAs, audit clauses | Marketing promises absent from contracts |
| **TP-09** | Findings and exceptions managed | Gap registers, plans, before/after retests | Tickets marked "Closed" without testing |
| **TP-10** | Exit and data return/deletion executable | Data export tests, deletion proof, revocation plans | Data lingers in unclear backups/subprocessors |
| **TP-11** | Evidence matches scope and timeframe | SOC/ISO reviews, evidence indexes | Certificates belong to wrong entity or scope |
| **TP-12** | Customer-owned integrations operated cleanly | SSO/SCIM, log exports, token scopes, IAM reviews | Complementary customer controls ignored |

Tailor matrices per **service**. A vendor supplying marketing brochures needs different checks than a production-admin MSSP; cloud IAM vendors demand deeper assurance.

## 10. Evidence quality: scope, timing, independence, and reproducibility

Check all evidence against at least five criteria:

1. **Scope:** matches the right legal entity, service, environment, region, and control?
2. **Period / freshness:** point-in-time or period coverage? Any gaps since last review?
3. **Reliability:** self-reported, independent audit, direct test, or system logs? Source verified?
4. **Exception coverage:** any weaknesses, qualifications, exclusions, or incomplete fixes?
5. **Reproducibility / traceability:** can another reviewer reconstruct conclusions from evidence refs, versions, and criteria?

### Illustrative evidence ladder

| Evidence | Contribution | Caution |
| --- | --- | --- |
| Marketing brochure | Describes advertised features | Proves zero live config/effectiveness |
| Attested vendor questionnaire | Captures statements open to follow-up | Unverified self-attestation; can expire |
| Approved policies / system designs | Shows intent and control design | Does not prove continuous execution |
| Configuration screenshots / readbacks | Point-in-time config state | May lack continuity and broad coverage |
| Independent audit report | Control evaluation within stated scope/period | Excludes out-of-scope items; check exceptions |
| Controlled test / sample operation | Demonstrates operation under test conditions | Does not auto-prove all environments/times |
| Independent corroboration + ongoing monitoring | High confidence across multiple aligned sources | Still check shared failure modes and scope |

**Never treat an audited PDF logo as sufficient proof** without checking version, audited entity, period, audit opinion, and customer-side conditions.

### Access restrictions

Some vendors share SOC reports only under NDA or trust portals. Assessors must follow access/usage rules, restrict readership, and avoid public copying. If essential evidence is withheld, log **UNKNOWN/gap** per policy alongside alternatives or risk decisions rather than assuming PASS.

## 11. Reading SOC 2 properly during reassessment

**SOC 2** is a scoped report on a service organization's controls against chosen Trust Services Criteria. Read all relevant sections, never just the cover page or summary opinion.

### Type 1 vs. Type 2

- **SOC 2 Type 1:** examines control design and implementation at **a single point in time** within report scope.
- **SOC 2 Type 2:** adds evaluation of **operating effectiveness** over **a defined period** per auditor scope and procedures.

Type 2 does not mean "secure forever"; post-period changes can open gaps requiring reassessment. Nor does every report cover all Trust Services Criteria; verify exact scope.

### SOC report reading checklist

| Component | Question the reviewer must answer |
| --- | --- |
| Organization/service scope | Are the exact service and legal entity in the system description? |
| Report type & period | Which type and dates; is there a gap to today? |
| Auditor opinion | Qualified, adverse, disclaimer, or material limitations? |
| Control tests | Which controls tested, procedures used, results, deviations? |
| Exceptions | Do exceptions affect customer security goals and risk? |
| **CUECs** | *Complementary User Entity Controls*: which controls must the customer implement? |
| Subservice organizations | Handled via **inclusive** or **carve-out** method? |
| Subsequent events | Material post-period events needing supplemental checks? |
| Gap / bridge period | Are bridge letters or other artifacts adequate for uncovered windows? |

**Carve-out** excludes subservice controls from the audit scope; never assume the prime vendor's audit covers all fourth parties. A vendor-issued **bridge letter** describes interim events/changes between audits; it never equals a new Type 2 report and requires evaluating provenance, credibility, and scope.

### Example of an accurate assessment note

*"SOC 2 Type 2 covering Jan 1–Sep 30 evaluated described controls for SaaS Service A. The report carved out Subservice B and listed CUECs for MFA and user reviews. The organization verified MFA/reviews on its own tenant, yet lacks evidence for B and October architectural changes; therefore TP-07 remains UNKNOWN."*

That conclusion is far more **precise and bounded** than "SOC 2 = 100% pass".

## 12. ISO 27001, pentests, certifications, and questionnaires

**ISO/IEC 27001 certification** supports evaluating an Information Security Management System (ISMS) within **certified scope**, without proving every SaaS feature or endpoint is completely secure. When reviewing:

- Verify certified entity, scope, sites, validity dates, accredited certification body, and active status.
- Check whether ISMS scope covers the actual service/data processed or merely one corporate office.
- Assess specific requirements outside direct certification: log exports, subprocessors, data residency, customer tenant configs.
- Never infer from an ISMS certificate that all product technical controls were tested.

**Pentest summaries** highlight issues within tested scope, versions, and dates. They never prove zero vulnerabilities remain, especially after architecture, endpoint, or code updates. Inspect timing, target, severity criteria, methodology, open findings, fixes, and retests. Do not demand raw exploit payloads if they expose secrets without aiding decisions.

**Security questionnaires** (enterprise or industry-standard) provide valuable baseline context and clarify deltas; "Yes" answers do not prove controls run effectively. For Critical vendors, require **evidence-based follow-up** on sensitive or conflicting claims.

## 13. Reassessing data protection and privacy

When vendors process data, reassessment must check **purposes, data types, processing locations, retention, third-party sharing, and deletion/return capability** against contracts and applicable obligations.

### Data matrix to maintain

| Item | What to verify | Appropriate evidence |
| --- | --- | --- |
| Data categories | Actual data types transmitted to provider | Data mappings, sanitized sample schemas, integration reviews |
| Purpose limitation | New purposes or AI/training uses? | DPA, product terms, configs, live usage data |
| Data location | Where stored, accessed, supported, backed up? | Subprocessor list, architecture, residency clauses |
| Encryption | In-transit/at-rest encryption and key access? | Control descriptions, configs, key custody |
| Access governance | Which staff/subprocessors access data? | RBAC, access reviews, support access procedures |
| Retention | Post-contract or post-expiry handling? | Policies, deletion procedures, agreed tests/attestations |
| Incident notification | Triggers, contents, timelines per contract/law | DPA/contracts, incident runbooks, tests/records |
| Data subject requests | Capability to support requests where applicable? | Workflows, SLAs, appropriate sample handling proof |
| Fourth-party disclosure | Who receives data and for which function? | Subprocessor lists and change notices |

Cross-border transfer rules vary by country, data class, and party roles. **Never apply one generic mechanism or notice deadline across all organizations.** Legal/Privacy must establish live requirements under current laws and contracts.

### Example of a material change

A SaaS vendor adds "AI conversation summarization" powered by an external model partner. Even if helpful, check whether it is **enabled by default**, routes customer content externally, introduces new retention/training uses, changes data residency, or supports opt-out/restrictions. This is a **reassessment trigger**, not a minor feature update.

## 14. IAM, remote access, and customer-side security controls

Vendors accessing enterprise systems require **bilateral evaluation: vendor controls and customer configurations/operations**.

Key checks:

1. Which individual or workload identities connect? Are shared accounts used?
2. Are MFA/SSO/federation enforced on privileged accounts?
3. Do OAuth/API scopes, service principals, and IAM roles/trust policies still obey least privilege?
4. Is access scoped by duration, environment, network path, and business justification?
5. Are permissions reviewed and revoked when contracts, staff, or scopes change?
6. Is vendor support access logged, approved, audited, and revocable?
7. How are vendor-held and customer-managed secrets/certificates/tokens protected and rotated?

For example, the vendor supplies a clean SOC 2 Type 2 report, yet the customer's integration grants an OAuth app permission to read **all enterprise data** when the feature needs only one folder. That is a **customer-side control failure** requiring an internal finding rather than assuming the vendor's SOC report covers it.

## 15. Fourth parties, supply chain, and concentration risk

**Fourth-party risk** stems from your vendor's own suppliers. Reassessments must catch critical dependencies lacking direct enterprise contracts.

### Scenarios to inspect

- SaaS cloud hosting or DNS/CDN creating a **common-mode failure** with enterprise infrastructure.
- Subprocessors handling customer data shifting regions or ingesting extra data classes.
- Vendor CI/CD tools, artifact registries, or libraries threatening release integrity.
- Sub-vendors holding keys, backups, logs, or support systems creating concentrated points of weakness.
- Legally distinct vendors relying on the same cloud region failing simultaneously.

### Illustrative matrix

| Vendor | Fourth party | Role | Failure impact | What to verify |
| --- | --- | --- | --- | --- |
| SaaS CRM | Cloud provider X | Hosting + backups | CRM inaccessible; possible regional outage | DR scope, locations, recovery proof |
| SaaS CRM | Email provider Y | Outbound notifications | Delayed customer comms | SLAs, notification failover |
| CI vendor | Artifact registry Z | Stores packages and images | Builds/deploys blocked or tampered | Integrity, provenance, revocation |
| Support SaaS | AI subprocessor Q | Ticket summarization | Out-of-scope data sharing risk | Processing scope, retention, residency, opt-out |

Avoid turning fourth-party maps into endless trees. Prioritize **parties accessing critical data/assets or posing hard-to-replace dependencies**. Note areas lacking evidence and monitor change notices.

## 16. Security incidents, notification, and coordination capability

A vendor incident **rarely hits all customers identically**. Determine affected systems, exposed data, abusable integration paths, and remediation results.

### Post-incident reassessment

| Question | Required evidence |
| --- | --- |
| Does the incident touch our service/scope? | Affected-service statement plus live asset/integration checks |
| When did it start and get detected? | Vendor timeline distinguishing verified facts from unknowns |
| Which data or privileges could be affected? | Data flows, access inventories, available logs |
| How did the vendor contain/eradicate/recover? | Incident summary, control changes, test/remediation proof |
| Are customer-side actions required? | Key rotation, OAuth revocation, forensics, log checks |
| Were new safeguards retested? | Follow-up reports, permitted technical checks |
| Do contractual/legal duties require action? | Legal/Privacy review, regulatory/partner notice records |
| What residual risks and monitoring remain? | Risk decisions, expiries, action owners |

Avoid copying press releases and marking "issue resolved". Obtain evidence on **root cause, scope, altered controls, and customer actions**. If investigative confidentiality restricts details, accept appropriate summaries/attestations while documenting assurance limits.

## 17. Business continuity, disaster recovery, and exit strategy

Third-party risk goes beyond data leaks. A confidential service can still pose severe availability and recoverability bottlenecks.

Reassessments should examine:

- **RTO/RPO** meaningful to business operations and service terms; separate vendor pledges from customer BIA goals.
- **Scoped restore/failover evidence** within appropriate timeframes; backup job success does not equal end-to-end recovery.
- **DR subservice dependencies**, including IdPs, DNS, KMS, queues, and telemetry pipelines.
- **Data export feasibility:** formats, completeness, permissions, export durations, API limits/fees, and validation checks.
- **Exit plans:** switching vendors, parallel runs if needed, revoking privileges, migrating keys/certs, verifying deletion/retention.
- **Concentration risk:** shared cloud regions or vendors across critical workflows.
- **Incident communication/cooperation:** 24/7 contacts if business requires, escalations, and contact-drill evidence.

A "99.9% uptime" pledge does not prove data can migrate to another provider or restores meet internal RTO/RPO. Test and verify separately.

## 18. Contracts are security controls requiring effectiveness checks

A contract clause provides assurance value only when connected to live operations and evidence. Items commonly reviewed:

| Clause / right | Reassessment question | Evidence |
| --- | --- | --- |
| Confidentiality & data use | Is the vendor using data beyond approved purposes? | Signed DPA/contract, terms updates, config reviews |
| Security measures | Have safeguards or scope changed? | Security schedule, refreshed control evidence |
| Incident notification | Contacts, triggers/formats/deadlines per contract? | Signed clauses, runbooks, incident/test records |
| Subprocessor approval/notice | Change notices and objection workflows functioning? | Subprocessor lists, notices, acceptance logs |
| Audit & assurance rights | Under what conditions can we inspect evidence/audit? | Contract clauses, report access, execution records |
| Business continuity | Commitments for availability, recovery, incident aid? | SLAs, recovery reports, service credits where relevant |
| Exit/deletion | Data return/deletion and remaining backups handled? | Exit clauses, retention policies, deletion proof |
| Material changes | Which changes must the vendor report? | Change clauses and notice logs |
| Liability/insurance | How is residual financial exposure handled? | Legal/commercial reviews (never technical evidence) |

Certifications and contracts operate on separate layers. Strong security marketing paired with a contract **lacking minimum evidence rights** creates governance gaps; conversely, holding audit rights never exercised upon triggers fails to prove operating assurance.

## 19. Controlled risk scoring and conclusion limits

Risk scores help **prioritize**, yet composite numbers are not absolute truth. Organizations must define criteria, weights, approvals, and handling of UNKNOWNs.

### Illustrative model

Suppose inherent risk combines **Impact (I)** and **Likelihood (L)**, each rated 1–5 per approved rules:

\[
\text{Inherent risk score}=I \times L.
\]

Post-control evaluation can yield an **estimated** residual score for ranking, yet never subtract "10 points for a certificate" without substantiated control effectiveness. Example **non-standardized** matrix:

| Vendor–service | I | L | Inherent score | Control state | Decision |
| --- | ---: | ---: | ---: | --- | --- |
| Managed CI/CD with production deploy rights | 5 | 4 | 20 | CUEC unmet; token too broad | Restrict privileges and demand remediation before expansion |
| SaaS analytics processing pseudonymized data | 3 | 3 | 9 | Report fits, yet new subprocessor UNKNOWN | Temporarily limit data, investigate change |
| Internal tool generating only public docs | 1 | 2 | 2 | Simple scope, valid evidence | Maintain on low-risk schedule |

**Figures are purely illustrative.** High-impact vendors lacking evidence must never be downgraded simply because they are "famous". Record UNKNOWN explicitly alongside residual risk and restricted or temporary acceptance decisions.

### Separating three states

- **Inherent risk tier:** criticality prior to controls.
- **Control assessment result:** PASS / FAIL / UNKNOWN / EXCEPTION / NOT_APPLICABLE per control.
- **Residual risk decision:** accept, conditionally accept, reject, pause/terminate, or gather more evidence.

Never let one score replace these three layers—especially when a certified vendor holds a critical gap in data deletion or incident notice.

## 20. Classifying PASS, FAIL, UNKNOWN, and exceptions

| Status | When applied | Example |
| --- | --- | --- |
| **PASS** | Control applies, backed by fresh in-scope evidence meeting criteria | MFA verified for in-scope privileged accounts |
| **FAIL** | Evidence proves a mandatory requirement is unmet | Audit report cites unresolved control test failure on a Critical service |
| **UNKNOWN** | Insufficient data, access, or freshness to conclude | New subprocessor lacks required disclosures |
| **EXCEPTION** | Risk owner approved deviation with scope, conditions, expiry, and compensating controls | Bounded extension while vendor fixes finding |
| **NOT_APPLICABLE** | Control inapplicable per service model and approved baseline | Production network access rules for a zero-integration vendor |

Expired evidence does not **automatically mean control FAIL**; it may sit at **UNKNOWN** until refreshed. Conversely, if a contract mandates periodic reports and the vendor misses delivery, **the reporting obligation itself** may be FAIL. Distinguish **unproven** from **proven unmet**.

## 21. Baseline template for vendor reassessment

Below is a **conceptual YAML schema for a fictional assessment platform**, not an out-of-the-box GRC config or international standard:

```yaml
vendorReassessment:
  id: TPA-REASSESS-PROD
  version: "1.0.0"
  state: approved
  owner: Third Party Risk Management
  scope:
    criticality: [critical, high]
    environments: [production]
  triggers:
    periodic: risk-based
    eventDriven:
      - material-security-incident
      - new-subprocessor
      - data-purpose-or-residency-change
      - privilege-scope-expansion
      - audit-opinion-or-certificate-change
      - repeated-sla-or-recovery-failure
  evidenceRequirements:
    maxAgePolicy: "defined-per-control-and-risk-tier"
    serviceScopeMustMatch: true
    sourceAndVersionRequired: true
    noAutoPassOnMissingEvidence: true
  checks:
    - id: TP-01
      requirement: "Service usage, integration and data flow are current"
      requiredEvidence:
        - authoritative-vendor-service-inventory
        - actual-integration-review
        - business-owner-approval
      onMissingEvidence: UNKNOWN
    - id: TP-07
      requirement: "Material subprocessors are identified and reviewed"
      requiredEvidence:
        - current-subprocessor-register
        - material-change-notification
        - assessment-of-relevant-fourth-parties
      onMissingEvidence: UNKNOWN
    - id: TP-09
      requirement: "Previous material findings have verified remediation"
      requiredEvidence:
        - previous-finding-register
        - approved-remediation
        - post-change-retest
      onMissingEvidence: UNKNOWN
    - id: TP-10
      requirement: "Exit and deletion obligations are testable"
      requiredEvidence:
        - signed-exit-and-deletion-terms
        - export-procedure
        - completed-exit-or-test-record
      onMissingEvidence: UNKNOWN
  decision:
    authorizedByRole: Business Risk Owner
    requireSecurityReviewForCritical: true
    requirePrivacyReviewForPersonalData: true
    exceptionRequiresExpiry: true
```

Keys like `onMissingEvidence` or `authorizedByRole` require rule/evaluator implementation. **Having a baseline** never proves compliance on its own; bind live evidence and review verdicts per vendor–service.

## 22. Auditable reassessment record template

Records must store **scope, changes since last review, per-control results, evidence, decisions, and residual risk**.

```json
{
  "assessmentId": "TPA-2026-011",
  "vendorId": "VND-024",
  "serviceId": "customer-analytics",
  "assessmentReason": "material-subprocessor-change",
  "scope": {
    "environment": "production",
    "dataCategories": ["pseudonymous-customer-id", "support-metadata"],
    "processingRegions": ["region-a"],
    "criticality": "high"
  },
  "baselineId": "TPA-REASSESS-PROD",
  "baselineVersion": "1.0.0",
  "previousAssessmentRef": "evidence://tpa/VND-024/2026-q1",
  "assessedAt": "2026-11-28T08:00:00Z",
  "materialChanges": [
    "new-analytics-subprocessor",
    "new-data-export-api"
  ],
  "evidenceRefs": [
    "evidence://tpa/VND-024/report-review",
    "evidence://tpa/VND-024/subprocessor-list",
    "evidence://tpa/VND-024/data-flow-map"
  ],
  "controlResults": {
    "TP-01": "PASS",
    "TP-03": "UNKNOWN",
    "TP-07": "UNKNOWN",
    "TP-09": "PASS",
    "TP-10": "FAIL"
  },
  "findings": ["TPA-FIND-031", "TPA-FIND-032"],
  "decision": {
    "status": "CONTINUE_WITH_CONDITIONS",
    "approvedByRole": "Business Risk Owner",
    "restrictions": [
      "no-sensitive-data-export",
      "new-subprocessor-feature-disabled"
    ],
    "expiry": "2026-12-31T23:59:59Z",
    "nextReviewTrigger": "evidence-received-or-expiry"
  }
}
```

**This is a fictional sample**, not a real audit output or contract decision. Live records require verified approver identities, timestamps, and explicit condition changes. `evidence://` paths denote references; store actual artifacts securely with access controls and retention.

### Non-negotiable rule

*"CONTINUE_WITH_CONDITIONS" never means all controls passed.* Explicitly record UNKNOWN/FAIL states, rationale for conditional use, data/privilege limits, expiries, and recheck owners. If conditions expire unrenewed, workflows must escalate or enforce restriction/exit per policy.

## 23. Case study: SaaS adds an analytics subprocessor

### Context

A firm uses a customer-support SaaS receiving emails, customer IDs, and ticket messages. Prior periodic reassessment rated the vendor High with generally sound posture across contracts, SOC reports, and technical controls. This month, the vendor announces a **new subprocessor** for analytics alongside an API data-export feature.

The business owner pushes for instant renewal due to good SLAs; security notes **data processing scope and access rights changed**.

### Evidence-based analysis

| Step | Question / action | Evidence |
| --- | --- | --- |
| 1. Confirm trigger | Does the subprocessor process this tenant's customer content? Feature on or off by default? | Change notice, tenant config, data-flow review |
| 2. Check legal/privacy | Does the DPA cover the purpose, data, processing sites, and new party? | Signed DPA, subprocessor clauses, legal review |
| 3. Check SOC scope | Does the current report cover the new subservice, or carve it out? | Report scope, period, subservice method, CUECs |
| 4. Check integrations | What privileges does the new export API hold and who uses it? | OAuth scopes/API key inventory, access logs |
| 5. Check data controls | Encryption, retention, delete/export under the new feature | Configs, docs, tests/attestations |
| 6. Review findings | Prior weaknesses still open? Retested? | Gap register, vendor action plans, test records |
| 7. Assess risk | If evidence is missing, which customers/data face exposure? | Risk analysis, data categories, dependencies |
| 8. Conditional decision | Can the feature stay off and data stay capped until vetted? | Config readback, approval, expiry |
| 9. Retest and close | Sufficient evidence meeting security/privacy controls? | Follow-up review and assessment decision |

### Nuanced conclusions

- **TP-01 PASS** if inventory, data flows, API scopes, and usage boundaries are updated and verified.
- **TP-03 UNKNOWN** if data sent to the subprocessor and applicable retention remain unclear.
- **TP-07 UNKNOWN** if only a notice arrived lacking subprocessor vetting; do not automatically fail every control.
- **TP-10 FAIL** if contracts mandate agreed export/deletion yet testing shows the vendor fails mandatory terms.
- **Risk decision:** service may remain in old scope with the new feature disabled and exports restricted per approval, **provided** residual risk is acceptable and breaks zero mandatory rules.

Key lesson: **one change rarely invalidates all prior evidence**, yet it can invalidate specific claims or demand supplemental data. Quality reassessments pinpoint affected controls rather than swinging blindly between "SOC 2 = safe" and "new subprocessor = immediate shutdown".

## 24. Second case study: MSP with production cloud admin rights

A managed service provider (MSP) holds technical accounts supporting production cloud. Reassessment reveals:

- The vendor maintains a valid SOC report for its service organization.
- Two vendor service principals hold broader privileges than the SOW requires.
- One legacy emergency account lacks an owner yet remains active.
- Contract mandates access reviews, yet the latest review record is overdue.
- The vendor asks to defer fixes until contract renewal.

### Avoid single-source evaluation

SOC reports inform on vendor controls; **effective permissions inside the customer's cloud tenant directly measure customer-side security posture**. Never mark stale accounts and over-scoped tokens PASS merely because the vendor holds an audit report.

| Finding | Risk | Action / condition |
| --- | --- | --- |
| Over-privileged access | Production privilege abuse or unauthorized config changes | Review effective rights, narrow to least privilege |
| Ownerless break-glass account | Unaccountable access, persistent exposure | Confirm necessity, disable/revoke via change control |
| Missing access-review evidence | Unproven periodic governance | Execute review, log approvers and per-access decisions |
| Vendor defers remediation | Ongoing residual risk during contract | Risk owner sets deadline, trims rights, or switches provider |

Post-fix, inspect **effective cloud IAM permissions and active sessions/tokens** rather than accepting an email claiming "policy updated". If revocation risks downtime, execute under controlled change management with safe rollbacks—never skip retesting.

## 25. Evidence chains, document protection, and auditability

Vendor files hold sensitive details: architectures, pentest findings, NDA-bound SOC reports, subprocessor lists, contracts, recovery plans, and incident forensics. Assurance programs must safeguard their own evidence vaults.

### Evidence chain

```text
Vendor-service inventory and risk tier
    -> Applicable baseline/controls
    -> Evidence requests and document provenance
    -> Scope/period/exception review
    -> Control tests and PASS/FAIL/UNKNOWN verdicts
    -> Findings, owners, and residual risk decisions
    -> Remediation and retesting
    -> Approval to continue/restrict/exit
    -> Monitoring triggers and next review
```

### Governance requirements

1. **Provenance:** vendor, legal entity, service, receipt date, version, and download source verified.
2. **Access controls:** role-based viewing; respect NDAs and trust-portal terms.
3. **Integrity:** retain originals and hashes/version controls as needed, with edit/delete audit trails.
4. **Data minimization:** never paste raw pentest exploits, credentials, or unneeded PII into tickets.
5. **Retention:** per policy and practical duties; do not hoard indefinitely just to pad audit scores.
6. **Decision traceability:** assessment rationale, reviewer notes, approvers, restrictions, and expirations.
7. **Evidence retrieval:** test pulling archived records so certs/reports remain auditable even if vendor portals change.

**Valid hashes do not prove report contents are truthful**; they verify file bytes match at the integrity layer. An out-of-scope report stays insufficient regardless of valid hashes and signatures.

## 26. Continuous monitoring and effectiveness metrics

Dashboards should expose **residual risk and timely reassessment**, not just questionnaire counts.

| Metric | Suggested definition | Interpretation warning |
| --- | --- | --- |
| **Assessment coverage** | In-scope vendor–service pairs with valid reassessment / total pairs requiring review | Do not count only pre-registered vendors |
| **Risk-tier coverage** | Share of Critical/High assessed against active baselines | Prevent Low-risk passes from masking Critical gaps |
| **Evidence freshness** | Evidence age relative to controls, periods, and recent changes | Unexpired certs may miss new features |
| **Event trigger response time** | Verified trigger to assessment initiation | Unverified rumors are not automatic triggers |
| **Open material findings** | Unresolved High/Critical findings by owner | Matters far more than survey point totals |
| **Remediation overdue rate** | Findings past approved fix deadlines | Close only after retesting |
| **Exception aging** | Exceptions nearing or past expiration | Never count exceptions as PASS |
| **Fourth-party visibility** | Confirmed critical subservice dependencies / total needing visibility | Never claim 100% if inventory lacks depth |
| **Customer control completion** | Verified customer-side CUECs/shared controls | Strong vendor audits never cover missing customer controls |
| **Exit readiness** | Critical services tested for export/revoke/deletion in scope | Contract exit clauses alone do not prove feasibility |
| **Evidence retrieval pass rate** | Mandatory files retrieved cleanly / sampled audits | Saving portal URLs does not guarantee lasting access |
| **Decision quality** | Decisions with owner, scope, rationale, expiry, follow-up | Do not merely count approvals |

### Coverage example

Out of **40 vendor–service relationships** due for reassessment—8 Critical, 12 High, 20 Moderate—30 have sufficient evidence (5 Critical, 10 High, 15 Moderate).

- **Overall coverage = 30/40 = 75%.**
- **Critical coverage = 5/8 = 62.5%.**
- **High coverage = 10/12 ≈ 83.3%.**
- **Moderate coverage = 15/20 = 75%.**

Reporting only 75% hides that **3/8 Critical relationships lack valid reassessments**. Surface the list, owners, missing reasons, and treatment plans. Assessments concluding FAIL with solid evidence still count as **assessed**—never confuse assessment completion with control PASS rates.

## 27. Automate support, never automate final conclusions

Pipelines can generate triggers, flag stale reports, reconcile vendor lists, and open tickets. However, assessing scope, CUECs, materiality, and residual risk requires authorized human reviewers.

Example **pseudocode** workflow:

```text
for each relationship in authoritative_vendor_service_inventory:
    policy = select_assessment_policy(relationship.inherent_risk_tier)
    changes = get_verified_material_changes(relationship)
    last = get_last_completed_reassessment(relationship)

    if policy.periodic_due(last) or changes.has_applicable_trigger():
        assessment = create_reassessment(
            relationship_id = relationship.id,
            reason = changes.trigger_ids or "periodic",
            baseline_version = policy.version,
            owner = relationship.assurance_owner
        )

        required_controls = policy.controls_for(relationship)
        for control in required_controls:
            evidence = get_scope_matched_fresh_evidence(
                relationship, control
            )
            if evidence is missing or unverifiable:
                assessment.record(control, "UNKNOWN")
            else:
                assessment.queue_for_control_review(control, evidence)

        assessment.require_authorized_risk_decision()
        assessment.schedule_retest_for_open_material_findings()
```

Crucially, `periodic_due` and `has_applicable_trigger` must enforce policy rather than blindly trusting vendor emails. `UNKNOWN` does not equal risk acceptance; it signals reviewers to gather evidence or route conditional decisions to risk owners.

### Illustrative SQL for reassessment backlog

Suppose `vendor_service_inventory` and `vendor_assessments` store policy-computed due dates:

```sql
SELECT
    v.relationship_id,
    v.vendor_name,
    v.service_name,
    v.risk_tier,
    v.assurance_owner,
    v.next_review_due_at,
    MAX(a.completed_at) AS last_completed_at
FROM vendor_service_inventory AS v
LEFT JOIN vendor_assessments AS a
    ON a.relationship_id = v.relationship_id
   AND a.status = 'COMPLETED'
WHERE v.in_scope = TRUE
GROUP BY
    v.relationship_id,
    v.vendor_name,
    v.service_name,
    v.risk_tier,
    v.assurance_owner,
    v.next_review_due_at
HAVING
    v.next_review_due_at <= CURRENT_TIMESTAMP
    OR MAX(a.completed_at) IS NULL;
```

This is a **fictional schema**, not production SQL for a specific GRC tool. Periodic overdue reports do not replace event-driven triggers; add incident/change/subprocessor alert feeds. Join multi-service vendors by **relationship ID**, never vendor name alone.

## 28. Test plan for a vendor reassessment program

To qualify as an assurance capability, **test the workflow itself**, not just vendor controls.

| Test ID | Scenario | Outcome to prove |
| --- | --- | --- |
| TPA-T01 | Critical vendor hits periodic due date | Assessment created, right owner, current baseline |
| TPA-T02 | Vendor adds subprocessor handling sensitive data | Trigger captured, privacy/security review and risk decision |
| TPA-T03 | SOC Type 2 carves out data-handling subservice | Reviewer flags scope gap, requests alternative evidence |
| TPA-T04 | Valid cert belongs to different entity/service | Active service not auto-marked PASS |
| TPA-T05 | Vendor incident hits integration | Reassessment opened and customer containment triggered if needed |
| TPA-T06 | Overdue High finding; vendor claims "fixed" | Closes only after retest or valid evidence review |
| TPA-T07 | Risk owner unresponsive or changed roles | Escalates to authorized backup approver |
| TPA-T08 | Business unit adds OAuth app bypassing procurement | Inventory reconciliation detects new third party |
| TPA-T09 | Vendor refuses required report | Marked UNKNOWN, alternatives and residual risk weighed |
| TPA-T10 | Vendor fails required export/deletion | Exit finding raised, restriction/switch options triggered |
| TPA-T11 | Assessment approved, yet exception expires | System alerts and blocks silent renewal per policy |
| TPA-T12 | Trust portal revokes access to old report | Retrieval test catches break, fixes NDA/storage |

### Running a tabletop or process test

1. Pick a realistic scenario for active service types; simulate sensitive data with synthetic values.
2. Define triggers, expected owners, deadlines, and controls to review.
3. Supply mixed sample artifacts: matching/mismatched reports, findings, subprocessor changes.
4. Have reviewers create assessments, check scopes, review CUECs, and assign statuses per criteria.
5. Require risk owners to handle UNKNOWN, FAIL, and exceptions; inspect decision trails.
6. Verify retest workflows, expiry alerts, communications, and evidence retrieval.
7. Log action items and re-run failed steps post-fix.

**Tabletops do not prove vendors are secure.** They verify your organization's ability to detect and act on vendor risk. Vendor controls still require real, scoped evidence.

## 29. Common mistakes

1. **Reassessing just for headcount:** repeating stale questionnaires while ignoring risk shifts.
2. **One cadence for all vendors:** treating Critical and Low vendors with identical depth and frequency.
3. **Counting only procurement contracts:** missing live SaaS/OAuth/shadow vendors.
4. **Treating SOC/ISO certificates as unconditional PASS tickets:** skipping scope, periods, opinions, exceptions.
5. **Ignoring CUECs:** vendor controls look strong while customer tenant remains misconfigured.
6. **Overlooking carved-out subservices:** assuming prime vendor audits cover all fourth parties.
7. **Checking only certificate expiry dates:** missing post-report features, incidents, or architecture shifts.
8. **Accepting "fixed" emails as retests:** skipping verification results or fresh evidence.
9. **Excluding UNKNOWN from denominators:** inflating coverage reports without substance.
10. **Granting open-ended risk acceptances:** exceptions lacking owners, expiries, or compensating controls.
11. **Assessing vendors as monoliths:** marketing tools differ sharply from production admin services.
12. **Failing to update data flows:** new dependencies active while DPAs and assessments lag.
13. **Treating uptime SLAs as DR proof:** skipping RTO/RPO, restores, or exit checks.
14. **Never testing data export/deletion:** discovering migration lock-in only at contract exit.
15. **Treating scores as legal conclusions:** using custom weights without defined scope/risk appetite.
16. **Ignoring NDA evidence controls:** leaking pentest/SOC reports or keeping public links.
17. **Ignoring customer-side tokens/sessions:** contracts end while API access persists.
18. **Ignoring supply-chain concentration:** multiple vendors sharing the same region/service.
19. **Marking PASS from policies alone** without operational testing when effectiveness proof is needed.
20. **Not tracking decision validity:** vendors auto-renew after conditional approvals expire.

## 30. Hands-on exercises and self-assessment questions

1. A Moderate vendor now receives sensitive data and write API access. Which factors shift inherent risk, and what evidence must precede expansion?
2. A vendor submits a valid ISO 27001 certificate scoped only to a development office, while another legal entity operates the live service. How should TP-11 be classified?
3. A SOC 2 Type 2 ended six months ago, carves out a critical subprocessor, and lists a customer MFA CUEC. Design checks for both vendor and customer tenant.
4. A High vendor discloses an incident without naming affected services. Draft priority questions, interim boundaries, and rules against guessing customer data impact.
5. Out of 40 vendor–service relationships, 8 are Critical and only 5 Critical completed reassessment. Compute overall coverage and explain why a single aggregate score misleads.
6. A vendor adopts a new AI provider for customer support data. Analyze purpose limitation, subprocessor approval, data location, retention, and customer controls.
7. A vendor holds a clean SOC report, yet the enterprise's OAuth app holds full-data read rights. Who owns the finding, and what before/after evidence applies?
8. An MSP proposes persistent cloud admin rights instead of session-based access. Build an IAM control matrix, least-privilege design, and retest plan.
9. A vendor cannot prove post-termination deletion. Propose an exit plan and residual-risk evaluation.
10. Procurement closed an assessment, yet IR discovers an unregistered third-party integration lacking a vendor ID. Design an inventory reconciliation process.
11. A vendor holds an overdue Critical finding, yet the business owner wants renewal. Define risk-acceptance authority, expiries, and non-negotiable conditions.
12. Draft a JSON assessment matching the lesson template with three PASS controls, one FAIL, and two UNKNOWN; make a decision without blending statuses.
13. Contrast a Critical vendor handling core data with a Low vendor supplying public docs: pick evidence depth and review cadences by risk.
14. Suppose a trust portal revoked an old report link. Analyze which evidence stays legally usable, which gaps open, and how to fix them.
15. Diagram fourth-party dependencies for three SaaS sharing one cloud region, identifying concentration risk and DR scenarios to test.
16. Design a test case for the "audit opinion changed" trigger ensuring systems never auto-mark PASS on qualified opinions.
17. Why cannot a questionnaire with 95% "Yes" answers represent 95% security compliance? Propose control-level scoring.
18. A vendor shifts data to a new region post-DPA signing. Which questions must Legal/Privacy verify under live laws?
19. Design a workflow when a vendor ignores evidence requests: deadlines, owners, UNKNOWN handling, risk decisions, and exit/escalation.
20. Build a TP-01 to TP-12 matrix comparing a CI/CD vendor with production deploy rights against a data analytics vendor; contrast priority controls.

**Completion criteria:** connect **actual services and data in use → inherent risk → triggers and reassessment scope → scoped controls/evidence → PASS/FAIL/UNKNOWN outcomes → residual risk decisions → remediation/retesting → ongoing monitoring**. When evidence is absent, explicitly state limits instead of inferring safety.

## 31. References

- **NIST SP 800-161 Rev. 1 — Cybersecurity Supply Chain Risk Management Practices for Systems and Organizations:** approach to supply-chain risk governance, vetting, and vendor monitoring.
- **NIST SP 800-53**, particularly families **SR** (Supply Chain Risk Management), **SA** (System and Services Acquisition), **AC** (Access Control), **AU** (Audit and Accountability), **CP** (Contingency Planning), **IR** (Incident Response), **CA** (Assessment, Authorization, and Monitoring): control objectives for vendor assurance.
- **NIST Cybersecurity Framework 2.0:** Govern function and cybersecurity supply-chain risk management links between governance and monitoring.
- **ISO/IEC 27036 series — Information security for supplier relationships:** reference framework for managing supplier relationships and security requirements.
- **ISO/IEC 27001 and 27002:** information security management, requirements, and control guidance within applicable ISMS scopes.
- **AICPA SOC 2 reporting guidance / Trust Services Criteria:** understanding scope, Type 1/Type 2 reports, exceptions, CUECs, subservice organizations, and report reading.
- **CSA Cloud Controls Matrix (CCM) and CAIQ:** cloud security control partitioning and question sources, never replacing live tenant evidence.
- **Organizational policies on third-party risk management, BIA, data processing, procurement, incident response, privacy, legal, and contracts:** authoritative sources for risk appetite, due dates, escalations, data agreements, and assigned duties.

**Vendor reassessment is a risk-governance decision backed by fresh, in-scope evidence**, not merely renewing certificates or re-sending surveys. A mature third-party assurance program catches changes throughout the service lifecycle, evaluates shared controls and fourth parties, separates proven facts from unknowns, and tracks every decision through successful remediation and retesting.
