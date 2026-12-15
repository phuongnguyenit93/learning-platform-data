# Vendor monitoring: Continuous supplier oversight and building security assurance evidence

## 1. Opening scenario: is a vendor approved last year still secure today?

A Java/Spring Boot learning platform engages external services: an identity provider (IdP) for login, an email delivery system, cloud object storage, a document processing service, and an engagement analytics tool. At contract signing, procurement gathered ISO/IEC 27001 certificates, SOC 2 reports for several vendors, and security questionnaires. Everything was marked `APPROVED`.

Six months later, the document processing service moves temporary storage to a new region and adds a subcontractor; an integration API token has never been rotated; an incident causes webhooks to replay stale events; and a SOC 2 report's coverage window expires. The internal dashboard still shows "Vendor security: green" because initial onboarding passed.

This demonstrates that **pre-contract vendor vetting is insufficient to guarantee risk across the full usage lifecycle**. Scope, data, operators, dependencies, configurations, protections, and threats all change.

**Vendor monitoring** is the systematic, continuous or event-driven activity of **tracking risk conditions, control posture, service quality, contractual obligations, scope changes, incidents, and resilience of third-party vendors** an organization relies upon—to detect deviations, trigger action, and sustain appropriate assurance.

Within the **Third-party assurance** chapter of **SECURITY_SECURITY_ASSURANCE**, vendor monitoring is not merely a scorecard dashboard. It is the chain **risk → objective → requirement → vendor/customer control → evidence → evaluation → decision → remediation → revalidation**, giving the organization an evidence-based basis to verify that external services continue supporting security, privacy, and continuity objectives.

### Learning outcomes

After this lesson, you can:

1. Distinguish **vendor due diligence, onboarding, continuous monitoring, reassessment, auditing, incident response, and offboarding**.
2. Build an inventory with owners, risk tiers, data flows, subcontractor/fourth-party dependencies, and linked contracts.
3. Tailor monitoring requirements to **criticality, data sensitivity, access levels, substitutability, and concentration risk**.
4. Design a **vendor monitoring plan** specifying claims, indicators, data sources, cadences, triggers, and response thresholds.
5. Evaluate the value and limits of SOC 2, ISO/IEC 27001, questionnaires, penetration-test summaries, SLAs, status pages, and vendor attestations.
6. Separate vendor evidence from **customer-specific configurations and effective security controls**.
7. Track changes across IAM, APIs/webhooks, privacy, vulnerabilities, incident notices, subprocessors, availability, and supply chain.
8. Build scorecards/KRIs reflecting coverage, freshness, uncertainty, evidence provenance, and risk decisions.
9. Technically validate a multi-tenant Java/Spring Boot integration in authorized environments, including positive/negative tests and monitoring failures.
10. Manage findings, exceptions, escalations, exit/continuity plans, and retests without mistaking a vendor confirmation email for a proven security property.

## 2. Concepts and boundaries to distinguish

| Concept | Core question | Example |
|---|---|---|
| **Third party / vendor** | Who supplies a service, product, or processes data for the organization? | SaaS IdP, cloud provider, email API |
| **Fourth party / subprocessor** | Whom does the vendor rely on to deliver the service? | Storage provider used by the email vendor |
| **Vendor risk** | What risk stems from the vendor relationship or dependency? | Learner data leak, loss of login capability |
| **Vendor due diligence** | Prior to use, does the vendor meet baseline criteria? | Reviewing DPA, assurance reports, and security architecture |
| **Vendor monitoring** | During usage, what conditions changed or failed? | SLA degradation, incident, subprocessor change |
| **Vendor reassessment** | Should compliance and risk be re-evaluated? | Periodic re-review or post-major-change review |
| **Security assurance** | Is there sufficient evidence for a specific security claim? | API token scoped; webhook signature verified |
| **Continuous monitoring** | Are cadence and triggers actively tracking posture? | Feed health, advisories, contract expiry |
| **Vendor audit** | Is there a formal assessment under agreed rights? | Reviewing assurance reports, authorized audits |
| **Contractual compliance** | Is the vendor fulfilling committed obligations? | Incident notices, data deletion, SLAs |
| **Residual risk decision** | How is remaining risk handled/accepted? | Time-bound waiver with owner and expiry |
| **Exit/offboarding** | Can dependencies end cleanly with data/access handled? | Revoked credentials, export and deletion evidence |

### 2.1. Monitoring differs from one-time contract checks

A vendor may fit all criteria at procurement and later alter architecture, shift data locations, change operations staff, or suffer incidents. Both **initial baselines and reassessment triggers** are essential.

### 2.2. Monitoring does not automatically mean scanning vendor systems

Monitor vendors through authorized sources: reports, API/status feeds, incident notices, contracts, verification of your own integrations, and agreed audits. **Never proactively scan, pentest, exploit, or access vendor infrastructure without authorization** simply because you are a customer.

### 2.3. "Vendor security" is not a boolean

A vendor may run a mature security program while a customer integration remains misconfigured. Conversely, a low external posture score does not prove a flaw affects your specific service. Tailor claims and evidence to **service, version, data, tenant/customer configuration, and time window**.

## 3. Vendor risk management lifecycle

Vendor monitoring sits inside an end-to-end lifecycle rather than being an isolated procurement task.

```mermaid
flowchart LR
    INV["Discover + inventory"] --> DUE["Due diligence + tiering"]
    DUE --> CON["Contract + control requirements"]
    CON --> ON["Secure onboarding + integration tests"]
    ON --> MON["Continuous monitoring + evidence"]
    MON --> DEC{"Risk/control status?"}
    DEC -->|Met in scope| MON
    DEC -->|Change, gap, failure| RE["Reassess + remediate + retest"]
    RE --> MON
    MON --> REN["Renew / change / exit decision"]
    REN -->|Renew| CON
    REN -->|Exit| OFF["Revoke access + migrate + verify deletion"]
```

### 3.1. Before use

Identify business need, alternative providers, data to transmit, privileges the vendor requires, vendor subprocessors, and contingency plans if the vendor becomes unavailable. Start risk/assurance reviews before production integration.

### 3.2. During onboarding

Execute appropriate agreements, configure technical controls (SSO, scoped API credentials, webhook verification, data protection), validate real data paths in authorized environments, and assign owners and notification duties.

### 3.3. During operations

Track key metrics, evidence expiration, SLAs, incidents, changes, subprocessor notices, vulnerabilities, and integration effectiveness. Open findings whenever evidence reveals gaps or insufficient coverage.

### 3.4. Upon significant events

Trigger reassessment after major contract/data-flow changes, vendor acquisitions, severe incidents, breach notices, material SLA degradation, subprocessor/location changes, or discovery of excessive privileges.

### 3.5. At renewal or termination

Renewal decisions must rely on **current risk and remediation track record**, not just the original approval file. Exit covers data migration, access revocation, secret handling, deletion/retention checks, and continuity preservation.

## 4. Vendor inventory: you cannot monitor what you do not know you use

An effective program needs an **inventory with owners, sources, and completeness tracking**. Vendors enter via formal procurement, self-service signups, marketplaces, extensions, SDKs, SaaS trials, or developers minting API tokens unannounced.

### 4.1. Key fields

| Group | Required attributes |
|---|---|
| **Identity** | Vendor ID, legal entity/brand/service, contacts, and contract ID |
| **Business** | Business process, service owner, criticality, BIA dependency |
| **Technical** | SaaS/API/SDK/managed service, integration endpoints, environment, region |
| **Data** | Data categories, classification, direction, location, retention, tenant boundaries |
| **Access** | OAuth scopes, API keys, SSO trust, network/cloud access, service accounts |
| **Subcontractors** | Fourth-party dependencies/subprocessors and linked services/data |
| **Controls** | Required security, privacy, continuity, monitoring, and shared responsibilities |
| **Evidence** | Report types, coverage periods, evidence references, findings, expirations |
| **Contract** | SLA, security/DPA, notice duties, audit rights, change/exit terms |
| **Operations** | Status feeds, escalation contacts, runbooks, alternatives, owners |
| **Risk** | Tier, open findings, accepted risks, concentration, remediation |
| **Lifecycle** | Onboarded, active, restricted, suspended, exiting, retired |

### 4.2. Example inventory record (fictional)

```yaml
vendor_id: "VND-DOC-017"
vendor_name: "Example Document Processor"
service: "PDF conversion for student reports"
vendor_relationship: "direct-third-party"
business_owner: "report-service-owner"
security_owner: "third-party-risk-team"
environment: ["staging", "production"]
criticality: "HIGH"
data:
  categories: ["student-report-content"]
  classification: "sensitive"
  flow: "learning-platform -> vendor API -> temporary result"
  retention_requirement: "<approved-retention>"
  locations: ["<contracted-region>"]
access:
  integration: "scoped-service-credential"
  outbound_endpoint: "https://api.example.invalid"
  inbound_callback: "signed-webhook"
subprocessors:
  review_reference: "restricted://<supplier-subprocessor-list>"
contract:
  reference: "restricted://<contract-id>"
  notice_and_audit_terms: "reviewed"
evidence:
  last_review: "<UTC-date>"
  next_review: "<risk-based-date>"
  soc2_or_other_report: "restricted://<report-if-applicable>"
risk:
  status: "ACTIVE_UNDER_MONITORING"
  open_findings: []
  accepted_exceptions: []
```

This sample uses fictional vendors and placeholders. `example.invalid` is a reserved example domain, not a live endpoint.

### 4.3. Identifying shadow IT and unknown vendors

Reconcile the inventory against SaaS SSO app lists, cloud marketplace purchases, egress domains, expense records, CI dependencies, and developer-managed integrations **where authorized to process such data**. Never count procurement-registered vendors alone and assume full coverage.

### 4.4. Owners are more than contract signatories

Procurement tracks terms/renewals; security assesses controls; application owners understand data paths and integrations; privacy teams evaluate data duties; business owners decide outage tolerance. Each vendor needs **clear business and technical/security contacts**.

## 5. Risk tiering: monitor by risk, not identically across all vendors

A vendor supplying marketing assets differs sharply from an IdP governing all logins or an exam-grading service receiving personal data.

### 5.1. Risk dimensions

| Factor | Question |
|---|---|
| **Data sensitivity** | Does the vendor view/receive/store personal data, exams, grades, or secrets? |
| **Access privilege** | Does it hold read/write/delete, admin, identity-impersonation, or deploy privileges? |
| **Business criticality** | Would an outage halt exams or submissions? |
| **Integration coupling** | Can the vendor be disabled/replaced cleanly without breaking workflows? |
| **Exposure surface** | Does it use inbound webhooks, public APIs, or embedded SDKs? |
| **Data volume/retention** | How much data and how long does the vendor retain it? |
| **Jurisdiction/location** | Where does data traverse, and what laws/contracts apply? |
| **Subprocessor dependence** | Are there fourth parties or complex supply chains? |
| **Concentration risk** | Do multiple critical services share one provider? |
| **Security maturity** | What does evidence show about controls and findings? |
| **Change velocity** | How rapidly do features, APIs, models, regions, or ownership change? |
| **Exit difficulty** | Are migration/portability and deletion attestations practical? |

### 5.2. Tiering example (methodological)

| Tier | Typical traits | Monitoring focus |
|---|---|---|
| **Critical** | Essential to core workflows, or holds extreme privileges/sensitive data | Continuous signals on critical paths, frequent evidence review, incident/BCP drills |
| **High** | Processes sensitive data or deep integration | Regular assessments, security/privacy change checks, integration tests |
| **Moderate** | Notable impact/sensitivity with controls/alternatives | Periodic monitoring and change-driven reviews |
| **Low** | Minimal data, low privileges, low business impact | Inventory, key contract/renewal checks, trigger-based reassessment |

Exact tiers and cycles are set by **organizational risk methodology and contracts**. Do not treat `Critical` as a blanket label for every SaaS IdP or impose fixed cycles as universal mandates.

### 5.3. Inherent risk vs. residual risk

**Inherent risk** reflects use-case impact before specific controls. **Residual risk** reflects evaluation after current controls and conditions. A vendor handling massive sensitive data retains high inherent risk despite good certificates; controls lower residual risk without eliminating monitoring obligations.

### 5.4. Three-vendor example

| Fictional vendor | Impact | Preliminary tier to verify | Notes |
|---|---|---|---|
| Multi-tenant IdP | Login loss, identity compromise | Critical | Auth flows, sessions, SLAs, failover, audits |
| PDF conversion | Ingests reports containing learner data | High | Retention, webhooks, deletion, data location, tenant scope |
| Marketing analytics SDK (no PII) | Minimal core exam impact | Moderate/Low depending on setup | Does SDK run on authenticated pages? What data actually leaves? |

Never assign tiers from service names alone; assess live deployment and real data flows.

## 6. Fourth-party monitoring and concentration risk

Direct vendors often rely on external entities for storage, authentication, notifications, or model inference. Relative to the customer, this is **fourth-party risk**.

### 6.1. A typical data flow

```mermaid
flowchart LR
    App["Learning platform - Customer"] --> V["Document processing vendor"]
    V --> S["Storage subprocessor"]
    V --> O["Observability subprocessor"]
    V --> AI["Optional processing subprovider"]
    App --> ID["Identity provider"]
    App --> Cloud["Cloud host"]
    V -. "Contract + assurance evidence" .-> App
```

### 6.2. Questions to monitor

- Which subprocessors does the vendor use for the **specific service and data flow**?
- Which fourth parties touch sensitive data, and in which locations?
- Does the contract mandate subprocessor change notices—advance or post-hoc?
- How is the prime vendor accountable for and controlling subprocessors?
- Is there an objection, reassessment, or exit path upon subprocessor changes?
- Do shared dependencies across vendors create single points of failure?
- Could fourth parties retain, copy, log, or train on data beyond approved purposes?

### 6.3. You cannot always audit every fourth party directly

Organizations rarely hold direct audit rights over each subprocessor. Leverage **contractual flow-down obligations**, vendor disclosures, scoped assurance reports, change-notice clauses, and vendor switching options. When evidence is missing, document **coverage gaps/residual risk** rather than assuming subprocessors are secure simply because the prime vendor holds a certificate.

### 6.4. Concentration risk

Suppose the IdP, email vendor, and PDF conversion vendor all run in the same cloud region. A single region outage can disrupt all three despite contracts with three distinct legal entities. BCP must evaluate **common dependencies**, not just count vendors.

### 6.5. Consequences of subprocessor changes

Changing storage locations, service operators, or data-processing purposes may require privacy, data residency, authorization, and contract reviews. Monitoring should catch notices and trigger reassessment before sensitive data flows shift, where required by contract.

## 7. Translating risks into monitoring claims and evidence

A credible monitoring program does not stop at "vendor checked". It specifies **what must remain true** and which evidence supports it.

### 7.1. Example assurance chain

**Risk:** Document conversion vendor routes learner report data to an unapproved subprocessor.

**Objective:** Data handling adheres to approved purposes, locations, retention, and access limits.

**Requirement:** Material subprocessor/location changes must be notified, assessed, and decided per contract/policy prior to taking effect as required.

**Controls:** Contract notice terms, vendor change feeds, inventory, data-flow verification, security/privacy review, and integration guardrails.

**Evidence:** Dated notices, updated subprocessor lists, impact assessments, approval/objection decisions, customer configurations, and in-scope live routing checks.

**Decision:** Continue, restrict, pause, conditionally accept residual risk, or execute exit.

### 7.2. Claim, control, and evidence matrix

| Assurance claim | Related controls | Required evidence |
|---|---|---|
| Vendor receives only authorized data | Data minimization, API client mapping, DPA | Outbound request/schema reviews, negative tests, vendor docs |
| Integration credentials enforce least privilege | Scoped OAuth/API tokens, rotation, secret storage | Client scopes, effective permission tests, key lifecycles |
| Inbound webhooks originate validly | Signature verification, timestamps, replay defense | Signed fixture tests, dedup/authz logs |
| Vendor maintains appropriate security processes | Governance controls, independent reviews | Relevant audit/assurance reports with scope/period/exceptions |
| Security events are notified per terms | Incident notice clauses, vendor escalations | Vendor notices, delivery times, internal incident records |
| Service meets business recovery needs | SLA/DR controls, customer fallbacks | SLO metrics, historical incidents, recovery drills |
| Data is deleted/returned at termination | Exit/retention controls | Export validations, deletion confirmations, revoked keys |
| Subprocessor changes are governed | Contracts + notices + reassessments | Change logs, updated data flows, risk owner decisions |
| Residual risks are tracked | Findings, exception workflows | Open actions, approvals, expiries, retests |

### 7.3. Claims must be properly scoped

**Too broad:** "Vendor X protects our data."

**More verifiable:** "In `report-service` release R, requests sent to the PDF vendor contain only approved synthetic report fields, use documented scoped credentials, callbacks with invalid signatures or replays are rejected, and retention/subprocessor evidence covers the reviewed service and timeframe."

Even this claim **does not prove every internal vendor control**; unobservable parts rely on vendor-side evidence review and documented assumptions.

## 8. Shared responsibility and contracts: vendor duties do not erase customer duties

Contracts, Data Processing Agreements (DPAs), SLAs, and assurance reports allocate duties, yet **never replace verifying customer-side technical integrations**.

### 8.1. Three control categories

| Category | Example | Evidence to collect |
|---|---|---|
| **Vendor-operated** | Datacenter security, operations staff, internal logging | Reports, attestations, contractual audit/incident evidence |
| **Shared** | SSO setup, customer-specific encryption options, data retention settings | Vendor docs **and** customer config/observed behavior |
| **Customer-operated** | App authz, outbound data minimization, secret storage, webhook validation | App tests, IAM policies, logs, runtime observations |

### 8.2. Clauses worth tracking

- Service scope, data, purposes, and processing instructions.
- Security measures, customer configuration duties, subcontractors.
- SLAs: availability, support severities, credits (if any), measurement exclusions.
- Incident/breach notification thresholds, timing, formats, and contacts.
- Change notices for services, APIs, subprocessors, and data locations.
- Audit rights or mechanisms for delivering independent reports.
- Data retention, return, deletion, backup residuals, and verification.
- Access controls, staff offboarding, remote support, and support impersonation.
- Business continuity, DR, recovery requirements, and cooperation.
- Termination, portability, transition assistance, and dependency closure.

Contracts vary by jurisdiction/industry and require legal review; this lesson does not impose mandatory notice deadlines across all vendors or countries.

### 8.3. Do not confuse contractual commitments with operational reality

A 99.9% SLA does not mean the SLA was met last month or that all customer business workflows stayed healthy. A contract demanding post-termination deletion does not prove deletion happened.

**Contractual evidence** substantiates obligations; **operational/test evidence** substantiates execution within scope.

### 8.4. Reality when contract clauses fall short

If a contract lacks audit rights and the vendor refuses security evidence, evaluate residual risk, options to restrict data/access, and switching vendors. Never expand inspection rights unilaterally or probe their systems without authorization.

## 9. Reading and evaluating vendor assurance reports

### 9.1. Common evidence types

| Type | Value | Limitations to remember |
|---|---|---|
| **SOC 2 report** | Assessment against selected Trust Services Criteria and system scope/period | Does not automatically prove customer integrations or all subprocessors |
| **ISO/IEC 27001 certificate** | Certifies ISMS within granted scope | Does not automatically prove individual technical service controls |
| **ISO/IEC 27017/27018 references** | Cloud security and cloud PII protection guidance/controls where applicable | Inspect specific assurance, scope, and version |
| **Penetration-test executive summary** | Partial results and remediation status for tested scope/period | Does not mean zero vulnerabilities exist |
| **Security questionnaire** | Vendor self-description of controls, workflows, and ownership | Unverified self-attestation |
| **External posture score** | Outside-in signals on select assets/configs | Prone to false positives, attribution/coverage limits |
| **Privacy/DPA documentation** | Purposes, roles, locations, subprocessors, and duties | Must reconcile against actual data flows |
| **Status page/SLA report** | Availability event history under vendor's rules | May miss tenant-specific errors |
| **Vulnerability advisory** | Affected versions/services and remediation details | Does not automatically prove customer exposure |
| **Incident postmortem** | Timeline, contributing factors, corrective actions | Verify applicability and completion |

### 9.2. How to read a SOC 2 / assurance report

1. **Entity and system description:** correct legal entity, product, and purchased service?
2. **Report type and period:** identify report type and window; never treat as timeless.
3. **Controls/criteria covered:** which criteria address your requirements?
4. **Exceptions/deviations:** do exceptions or findings affect your service/data?
5. **Subservice organizations:** are external parties included or carved out?
6. **Complementary user entity controls (CUECs):** what must the customer execute for audit assumptions to hold?
7. **Bridge letters / period gaps:** if supplied, what gaps do they explain and what limits remain?
8. **Changes since report:** major architecture/subprocessor/ownership shifts post-period?
9. **Applicability:** does the report cover your tenant, hosting region, features, and service tier?
10. **Confidentiality:** enforce access controls, storage, and sharing limits per terms.

### 9.3. Properly filed reports are not enough

A prior-period report can still support foundational assurance, yet requires evaluating **freshness, known changes, and customer responsibilities**. Never turn dashboards green merely because `soc2_report_url` is non-empty.

### 9.4. Never conflate broad scope with effective controls

An ISO certificate covering an ISMS scope does not prove customer report files are not exposed via public signed links; a SOC 2 report does not prove the customer's webhook verifies signatures. Those claims require **customer-specific configuration and behavioral evidence**.

## 10. Signal sources for continuous vendor monitoring

Monitoring should combine **vendor-provided evidence, customer-side observations, independent evidence, and internal operational records** suited to objectives and access rights.

### 10.1. Signal source table

| Source | What it can reveal | Limits and caveats |
|---|---|---|
| **Vendor status page / incident RSS/API** | Outage notices, update timestamps | May not reflect your specific service tier/tenant |
| **Vendor security advisories** | Flaws, security changes, recommendations | Must verify affected service/version/config |
| **Vendor reports/attestations** | Controls assessed within scope/period | May expire or exclude features |
| **Contract/SLA reports** | Vendor-committed quality metrics | Measurement/exclusions may differ from end-to-end SLO |
| **Customer integration metrics** | Latency, errors, callback failures, retry rates | Does not explain all internal vendor causes |
| **Customer security logs** | Token usage, webhook checks, abnormal vendor privileges | Cannot see inside vendor backend |
| **Identity/IAM inventory** | Active connections, scopes, service principals | Effective rights may depend on resource policies/context |
| **DPA/subprocessor change notices** | Processing chain, location, purpose changes | Must match current versions and clauses |
| **External threat intel / CVE / KEV** | Disclosed/exploited threats and flaws | Does not prove vendor exposure; requires triage |
| **Provider support tickets** | Issue history, SLA escalations, support quality | Incomplete data or subjective notes |
| **Risk/exception register** | Findings, expiries, owners | Never replaces effective control evidence |
| **Independent assessments** | Verified maturity/controls | Scoped and point-in-time/bounded |
| **Business continuity tests** | Real dependency and fallback handling | Simulations do not cover all production outages |
| **Media/public disclosures** | Mergers, incidents, or impactful changes | Verify against credible sources; avoid treating rumors as facts |

### 10.2. External signals differ from integration observations

A status page may read "operational" while one customer tenant receives `429` due to quotas or policy bugs. Conversely, high app latency may stem from customer code. Perform **correlation** across vendor notices, customer request outcomes, traces, rate limits, retries, and dependency metrics.

### 10.3. Loss of signal is itself a signal

If a monitoring job fails to reach a vendor API, report fetches return 401, contact emails bounce, or collectors drop status feeds, log **MONITORING_GAP** rather than silently displaying "no issues found".

### 10.4. Avoid excessive data collection

Collect only logs, API metadata, event attributes, and vendor docs needed for the claim; avoid pulling vendor staff PII, customer PII, or credentials into alerts/tickets. Protect evidence per organizational data-handling rules.

## 11. Vendor monitoring plan: every claim needs an owner, source, and trigger

Tailor the monitoring plan to the **vendor use case** rather than using an identical checklist everywhere. A concrete plan explains who monitors, what is tracked, which sources are used, cadence, deviation handling, and sufficient evidence.

### 11.1. Matrix template

| Monitoring objective | Signal/evidence | Risk-based cadence/triggers | Owner / action |
|---|---|---|---|
| Service availability | Synthetic transactions, API metrics, vendor incident feeds | Per SLO/criticality; on alert | SRE, BCP escalation |
| Vendor security assurance | SOC/ISO reports, findings, CUECs | Per reporting window, expiry/change | TPRM/Security review |
| Data handling consistency | DPA, subprocessor list, outbound payloads/schemas | On subprocessor/data-flow change, periodic review | Privacy + app owner |
| Credential least privilege | OAuth scopes, IAM/client configs, deny tests | Post-permission/integration change; scheduled | IAM/AppSec |
| Webhook authenticity | Signature/replay negative tests, parser health | Per release/schema change and regression | App engineering |
| Vulnerability affectedness | Advisory/service/version inventory | On advisory/relevant threat change | Security/technical owner |
| Incident response | Vendor notices, timestamps, customer triage | On incident/notices or drills | IR + vendor owner |
| Continuity readiness | SLA history, alternatives, backup/failover drills | BIA-driven schedule / outage | BCP/SRE/business owner |
| Third/fourth-party changes | Subprocessor disclosures, contract updates | Material vendor change | TPRM/privacy/legal |
| Findings and exceptions | Open actions, evidence, approval expiries | Per remediation milestones | Finding owner + risk owner |
| Exit readiness | Data portability, offboarding runbooks, deletion paths | Renewal, major risk, or strategy shift | Business/data owner |

### 11.2. Vendor monitoring plan YAML (illustrative, non-product-specific)

```yaml
plan_id: "VM-PLAN-DOC-017"
vendor_id: "VND-DOC-017"
scope:
  service: "synthetic-pdf-conversion"
  environments: ["staging", "production"]
  data_category: "student-report"
  allowed_regions: ["<approved-data-location>"]
  direct_integration: "report-service"
criticality: "HIGH"
ownership:
  business: "learning-reports-owner"
  technical: "report-service-team"
  security: "third-party-risk-team"
controls:
  - control_id: "VEND-DATA-01"
    claim: "Only approved data fields are sent"
    source: "customer-outbound-schema-and-test"
    cadence: "release-change-and-periodic-risk-review"
    breach_action: "stop-sensitive-export-and-investigate"
  - control_id: "VEND-SEC-02"
    claim: "Vendor security assurance remains relevant"
    source: "vendor-report-and-scope-review"
    cadence: "report-expiry-and-material-change"
    missing_evidence_action: "mark-inconclusive-and-escalate"
  - control_id: "VEND-WEBHOOK-03"
    claim: "Callbacks are authenticated and replay-protected"
    source: "signed-webhook-negative-tests"
    cadence: "per-integration-release-and-security-change"
  - control_id: "VEND-BCP-04"
    claim: "Critical workflow has defined vendor outage handling"
    source: "dependency-game-day-and-runbook"
    cadence: "business-impact-analysis-defined"
triggers:
  - "material-security-incident"
  - "vendor-service-or-subprocessor-change"
  - "unexpected-data-location"
  - "contract-renewal-or-termination"
  - "critical-control-failure-or-evidence-gap"
decision_outputs:
  - "continue"
  - "restrict"
  - "remediate-and-retest"
  - "approved-time-bounded-exception"
  - "suspend-or-exit"
```

Values such as `HIGH`, cadences, and actions are examples; they **do not replace organizational risk methodologies or real contracts**.

### 11.3. Do not state cadence alone

A plan stating "review quarterly" is weak without specifying which claims are checked and acceptance criteria. Critical controls may require **event-driven re-evaluation as soon as conditions shift**, while slower-changing evidence follows reporting periods.

## 12. Cadence, event-driven triggers, and evidence freshness

### 12.1. Three complementary scheduling modes

1. **Periodic monitoring:** evaluate control/contract/operational indicators on risk-defined cycles.
2. **Event-driven reassessment:** triggers upon incidents, advisories, subprocessor/data-location changes, audit exceptions, or major vendor changes.
3. **Change-driven customer verification:** re-run tests when integration code, API versions, scopes, data flows, or deployment configs change.

### 12.2. Typical triggers

| Trigger | Resulting risk | Next action |
|---|---|---|
| Vendor reports security incident | Data/access/availability potentially affected | Incident triage + impact assessment |
| Vendor alters API auth model | Token scope/signature assumptions may break | Integration security regression tests |
| Data center/region migration | Data residency and service dependencies shift | Privacy/BCP/contract review |
| Subprocessor added | Fourth-party exposure increases | Data-flow and flow-down obligation review |
| Vendor acquired | Governance, ownership, or access shifts | Risk reassessment |
| SOC report period expires | Assurance evidence stale | Request updated report/bridge/compensating evidence |
| API error/latency spike | SLA/business impact | SRE triage, continuity plan |
| Relevant public security advisory | Vulnerability or exploitation potential | Check affectedness, mitigations, timelines |
| Privilege/scope change | Vendor/customer access may widen | IAM/effective access tests |
| Status feed/collector lost | Blind spot | Monitoring health finding |
| Backup/failover test failed | DR/continuity residual risk | Corrective action + retest |
| Contract renewal | Continue accepting current risk? | Evidence/exception/exit readiness review |

### 12.3. Freshness has no universal TTL

Webhook test evidence from before rotating a shared secret becomes invalid immediately upon rotation. SOC reports carry defined reporting windows and exclusions. Monthly SLA reports cover a different horizon than near-real-time API metrics. **Evidence freshness must match control, change history, scope, and decision**, not simply days elapsed since saving a PDF.

### 12.4. Monitoring during transition periods

For subprocessor changes or region migrations, log **effective date**, customer acceptance date, actual integration cutover date, parallel old/new paths, where legacy data remains, and who verifies completion. A notice stating a change will occur next month does not prove the change happened or can be canceled in time.

## 13. Monitoring vendor vulnerabilities and security posture

### 13.1. Signal types

- Vendor advisories, CVEs, or security bulletins for products/services in use.
- Vendor release notes covering authentication, cryptography, APIs, and deprecations.
- Credible public exploit / known exploited vulnerability catalogs.
- Independent assurance findings / pentest summaries with relevant scope.
- Customer-side SDK/client dependency scanning and SBOMs where available.
- Customer observations on TLS/certificates, public exposure, or permission changes.
- Vendor-confirmed remediation/mitigation evidence and customer verification.

### 13.2. From advisory to affectedness assessment

Never assume a vendor is "exploited" simply because a CVE targets a similarly named product. Sound workflow:

1. Identify vendor/service/product/version or affected configuration.
2. Verify whether the affected component sits on active data paths.
3. Evaluate exposure, prerequisites, privileges, user interaction, and impact.
4. Check evidence of active exploitation, vendor mitigations, and patch availability.
5. Check customer-managed controls (client versions, feature toggles, network policies).
6. Request vendor confirmation of affectedness and remediation within agreed scope.
7. Log risk/decision, deadlines, retesting, and updated evidence.

### 13.3. Posture scores are not absolute measurements

External security rating services can misattribute assets, miss internal controls, or score infrastructure unrelated to the customer's service. **Treat them as investigative signals**, neither using low scores as definitive accusations nor high scores as proof of zero vulnerabilities.

### 13.4. Monitoring SaaS vs. monitoring SDKs

For a vendor-hosted SaaS, customers lack visibility into patch-level internals and rely on scoped vendor disclosures/assessments. For an SDK/package embedded in Spring Boot, the customer directly manages version/dependency graphs and can run SCA, SBOM checks, and regression tests. **Ownership and evidence differ** even under the same vendor name.

### 13.5. Never run unauthorized external pentests

Scanning vendor APIs/domains requires explicit authorization, rules of engagement, legal/contractual compliance, and impact limits. Prefer vendor-supplied test reports, authorized testing endpoints, and customer-side checks.

### 13.6. Sample advisory finding (no premature conclusion)

```yaml
finding_id: "VEND-VULN-DEMO-022"
vendor_id: "VND-DOC-017"
advisory_reference: "<verifiable-vendor-advisory>"
status: "NEEDS_AFFECTEDNESS_ASSESSMENT"
observed:
  affected_component_claimed: "<product-or-component>"
  customer_usage: "<integration-version-or-path>"
questions:
  - "Is customer tenant/service tier affected?"
  - "Which versions/configurations are impacted?"
  - "Is exploitation observed or only potential?"
  - "What mitigation and verification evidence exists?"
owner: "vendor-security-assurance"
technical_owner: "report-service-team"
next_action: "request-evidence-and-test-customer-controls"
decision: "NOT_YET_DETERMINED"
```

Never mark `RESOLVED` solely on a vendor email claiming "handled" if the claim requires customer control verification or deployed versions remain unverified.

## 14. Monitoring identities, access rights, and integration accounts

A vendor may interact via OAuth clients, API keys, SAML/OIDC federation, service accounts, cloud roles, webhooks, or remote support channels.

### 14.1. What to monitor

| Surface | What to check | Evidence |
|---|---|---|
| **SSO/SAML/OIDC** | Issuer, audience, signing keys, ACS/redirects, session policies | Federation configs + valid/invalid token tests |
| **OAuth scopes** | Is the vendor app requesting broader scopes? | Client registrations, consents, effective API tests |
| **API keys** | Properly stored, rotated, revoked, and monitored? | Vault records, access logs, revoked-key negative tests |
| **Cloud cross-account roles** | Trust relationships and resource scopes accurate? | IAM/source/resource policies + effective tests |
| **Remote support access** | Approved, time-bound, least privilege? | Access requests, session audits, termination logs |
| **Service accounts** | Workload identities accurate and not broadly shared? | Runtime identity inventory, permission tests |
| **Webhook trust** | Payloads carry authenticated origin, integrity, anti-replay? | Signature/timestamp/nonce negative tests |
| **Privileged activity** | Admin changes audited and approved? | Admin activity reports, change records |
| **Access recertification** | Vendor access still necessary? | Owner reviews, removal of stale privileges |

### 14.2. User lifecycle and SCIM

For identity vendors, provisioning/deprovisioning may rely on SCIM or custom APIs. Departed users retaining active SaaS sessions/permissions create risk. Test deprovisioning, group mappings, and time-to-revoke, including delayed IdP events or connector errors.

### 14.3. Signing key rotation

For OIDC/JWKS or SAML metadata, key rotation is routine yet breaks validation if caching/trust configs lag. Monitoring should track vendor notices, key lifecycles, expiries, and policy behavior across old/new keys. **Never disable signature verification to preserve logins** during key rotation.

### 14.4. Token revocation behaves differently across systems

Changing passwords or rotating API keys does not immediately invalidate issued access JWTs if local verification trusts them until expiration. Check session lifetimes, introspection/denylists, or architectural equivalents before marking `ACCESS_REVOKED_VERIFIED` from a single admin click.

### 14.5. Preventing actor spoofing in logs

Vendor IP ranges are weak proof of caller authenticity because IPs can be shared, changed, or proxied. For webhooks and sensitive APIs, prioritize cryptographic authentication/verification and distrust self-asserted client headers.

## 15. Monitoring privacy and data lifecycles

Vendor monitoring must verify **which data transfers**, usage purpose, locations, retention windows, fourth parties, and handling of user requests/contract termination.

### 15.1. Data-flow monitoring

| Question | Evidence |
|---|---|
| Is outbound data minimal? | Outbound request schemas, approved field lists, redacted tests |
| Does data hit approved endpoints/locations? | Endpoint configs, vendor disclosures, network/processing evidence |
| Is the vendor using new subprocessors? | Change notices, updated subprocessor lists, and reviews |
| How long does the vendor retain data? | Contracts/DPAs, retention settings, deletion confirmations |
| Are there new processing purposes? | Terms/change reports, privacy reviews, business approvals |
| Is support access controlled? | Access controls, support session logs, owners |
| How are DSAR/erasure/return requests handled? | Procedures, tickets, responses, deletion/export evidence |
| Do backups or secondary copies persist? | Retention exceptions, backup lifecycles and constraints |
| Do webhooks leak PII into URLs/logs? | Payload and logger reviews, negative tests |

### 15.2. Data minimization is a customer control

If Spring Boot ships an entire learner record simply to render a PDF, the vendor's SOC 2 report does not excuse unnecessary data expansion. Customers must shape payloads strictly to business purposes and test against leaking sensitive fields.

### 15.3. Data residency and processing locations

A vendor incorporated in Country A may process data across multiple locations via subprocessors. Verify **actual processing/storage/transit** via contracts, region selection, and evidence rather than inferring location from headquarters or domain names.

### 15.4. Context-dependent notice deadlines and obligations

Legal/contractual duties around breach notices, retention, and deletion vary by jurisdiction, controller/processor role, data categories, and agreements. Embed legal/privacy-confirmed terms into monitoring acceptance criteria rather than inventing universal fixed deadlines.

### 15.5. Sensitive data inside evidence

Security reports, audit logs, and tickets may hold contact details or sensitive topologies. Supply only scope/results needed by reviewers, enforcing restricted evidence stores, redaction, retention, and audit access.

## 16. Vendor SLAs, SLOs, and business continuity

A vendor may satisfy its contractual SLA yet break customer business workflows due to coupling and dependencies. Measure both **vendor commitments and customer business outcomes**.

### 16.1. Operational metrics

| Metric | Meaning | Limitations |
|---|---|---|
| **SLA uptime** | Vendor-committed/published contractual availability | Subject to exclusions, vendor measurement rules, credits |
| **Customer synthetic success** | Ability to complete test transactions from customer environment | Affected by customer networks/apps |
| **Latency percentile** | Actual API latency experienced by customer | Compare across matching request types/traffic windows |
| **HTTP/API error rate** | Failures, throttling, or auth errors | Distinguish vendor faults from invalid customer requests |
| **Rate-limit/quota headroom** | Capacity for traffic peaks/exams | Vendor tiers and burst rules vary |
| **Webhook delivery/retry lag** | Callback processing delay | Do not judge from queue depth alone |
| **Support acknowledgement** | Speed of vendor ticket severity response | ACK differs from time-to-resolution |
| **Incident duration/recurrence** | Outage patterns | Status pages may omit customer-specific faults |
| **Recovery test outcome** | Ability to handle vendor unavailability | Test scenarios carry bounded scope |
| **Concentration exposure** | Count of critical services sharing one vendor/failure domain | Requires cross-vendor inventory |

### 16.2. Example: IdP outage during exams

Suppose the IdP goes down. Spring Boot may keep validating unexpired access JWTs under certain rules, yet token refreshes and new logins fail. A BCP must specify:

- Which learning/exam flows stay usable, for how long, and under what security checks?
- Which tokens remain accepted, and how are TTLs/key rotations/revocations handled?
- Are backup communication/support channels available?
- Is there a pre-designed backup IdP, or must new logins pause?
- Who decides exam rescheduling and notifies schools?

**Never disable JWT verification, bypass tenant authorization, or mint ad-hoc tokens outside design merely to preserve availability.**

### 16.3. Continuity and exit readiness

For critical vendors, evaluate fallbacks, retries/circuit breakers, data backups, migration costs, and exit lead times. If no immediate alternative exists, document risk decisions and scoped mitigations rather than claiming "competitors exist so there's no SPOF".

### 16.4. Safe game-day exercises

In staging, simulate an unresponsive vendor API using an organization-controlled mock service. Test client timeouts, retry budgets, circuit breakers, idempotency, and degraded business flows. **Never disrupt live vendor infrastructure or flood traffic without authorization.**

## 17. Incident notification and vendor coordination

### 17.1. Bidirectional notification

1. **Vendor → customer:** vendor detects an impacting incident or security event and provides facts and updates per obligations.
2. **Customer → vendor:** customer detects anomalies in integrations, tokens, data, or service and contacts designated channels for verification/containment.

### 17.2. Triggering conditions

| Event | Required action |
|---|---|
| Vendor discloses service-impacting breach | Determine customer/data affectedness, open incident triage |
| Vendor API credential suspected leaked | Contain/revoke/rotate per policy, inspect sessions and logs |
| Incident notice lacks affected scope | Request data/service/region/time-window details |
| Vendor status page reports outage | Compare customer metrics, assess BCP business impact |
| Vendor misses contractual notice | Escalate via supplier/security/legal and open finding |
| Customer receives invalid-signature or replayed callback | Block, trace origin, inspect secrets and logs |
| Subprocessor incident | Clarify vendor/customer duties and data scope |
| Vendor applies temporary mitigation | Test integration, record risk acceptance, and retest |

### 17.3. Incident communication record

A vendor incident ticket should capture:

- Vendor ID, service/tier, customer environments, and affected locations.
- Event/notice timestamps, source, authenticity, and revisions.
- Potentially affected data/assets and exposure window.
- Vendor mitigations, remaining uncertainties, expected updates.
- Customer-side log/transaction/test observations.
- Owners and business/privacy/legal/security escalations.
- Confirmed contractual notification terms and deadlines.
- Decisions (contain/restrict/continue/exit) and approvals.
- Evidence links and remediation/retest/closure criteria.

### 17.4. Never treat vendor statements as final conclusions

"Incident resolved" may only mean vendor availability returned. Customers may still need to revoke tokens, reconcile missing events, check retried webhooks, verify exported data, or confirm affected versions are upgraded. Base actions on **customer-specific risk and verification**.

### 17.5. Communication drills

During tabletops, test escalation contacts, after-hours reachability, vendor support tiers, incident classification, and communication approvals. Log contacted/acknowledged timestamps without creating fake live incidents on vendor systems.

## 18. Monitoring supply chain, SDKs, and vendor technical changes

Third-party risk extends beyond SaaS: SDKs, agents, packages, CI actions, container images, plugins, or IaC modules from vendors can execute directly inside customer environments.

### 18.1. Differences between SaaS and package dependencies

| Type | Vendor responsibility | Customer verification required |
|---|---|---|
| **SaaS/API** | Hosted service/internal operations per contract | Client auth, payloads, rate limits, security config |
| **SDK/library** | Publishes releases and scoped advisories | SBOM/SCA, version pinning, tests, artifact integrity, runtime usage |
| **CI/CD action/tool** | Product/release components | Pipeline permissions, secret exposure, trusted versions/digests |
| **Managed agent** | Vendor software update process | Deployment approvals, agent privileges, data egress, auto-update policy |
| **Marketplace app** | App capabilities and support | Granted scopes, consent, tenant/data access, offboarding |
| **Infrastructure image/appliance** | Firmware/software security updates | Inventory, signed artifact checks, patch and config controls |

### 18.2. Tracking versions and real impact

An SBOM or SCA finding helps only when mapped to releases/versions/services. If a scanner flags a CVE in a package whose vulnerable code path is unused, evaluate affectedness; conversely, a SaaS vendor flaw lacking a CVE can still be severe. Never equate CVSS Base scores with complete vendor risk.

### 18.3. Release integrity and provenance

Vendor-signed artifacts/SBOMs/provenance support claims about origin/build inputs, yet do not prove zero logic flaws or sound effective authorization. Reconcile approved versions/digests against **actual running artifacts**.

### 18.4. Auto-updates are change triggers

An auto-updating agent can alter privileges, API schemas, network destinations, or behavior. Monitoring plans should track versions/deployment windows, change notices, rollback/hold controls, and post-update tests proportional to risk.

### 18.5. Retiring vendor components

Removing a package from source repositories is insufficient if runtimes, CI caches, images, container registries, old deployments, or secrets linger. Exit verification covers source and deployed artifact inventories, revoked credentials, and contractually retained data.

## 19. Case study: PDF vendor processing grade reports across tenants

### 19.1. Hypothetical architecture

The `learning-platform` serves School Tenants A and B. Teachers can generate grade reports for classes in their own tenant. An external vendor converts authorized content to PDF and fires a webhook on completion.

Components:

- `report-api`: Java/Spring Boot API handling auth and tenant/object ownership checks.
- `report-db`: stores export jobs, status, tenant, owner, and idempotency keys.
- `report-worker`: dispatches requests to vendor using scoped credentials.
- `pdf-vendor`: ingests contracted payloads and executes conversion.
- `vendor-callback`: webhook ingress verifying signature, timestamp, and job binding.
- `object-storage`: stores PDFs under access controls.
- `audit/SIEM`: stores security events and vendor monitoring evidence.
- `vendor-risk-register`: owners, controls, contracts, monitoring, and findings.

```mermaid
flowchart TD
    U["Teacher tenant A"] --> API["Spring Boot Report API"]
    API --> AUTH["Tenant/Object Authorization"]
    AUTH --> DB[("Export Job DB")]
    DB --> W["Worker with Scoped API Credential"]
    W --> V["PDF Vendor API"]
    V --> SUB["Vendor Storage/Processing Subprocessors"]
    V --> CB["Signed Webhook Receiver"]
    CB --> VALID["Signature + Timestamp + Job Binding"]
    VALID --> DB
    CB --> ST[("Customer Object Storage")]
    API --> AUD["Customer Audit & Monitoring"]
    W --> AUD
    CB --> AUD
    RISK["TPRM: Contract, Assurance, Alerts"] --> V
    RISK --> AUD
```

### 19.2. Security objectives

| Objective | Risk scenario |
|---|---|
| **Data minimization** | Worker leaks unnecessary emails, IDs, or other classes' grades |
| **Tenant isolation** | Webhook carrying Tenant B job ID attaches to User A |
| **Authentication/integrity** | Spoofed callback or tampered payload |
| **Replay resistance** | Vendor retries/replayed events trigger duplicate files or notices |
| **Least privilege** | Leaked vendor token enables out-of-scope export/deletion |
| **Confidentiality** | Vendor/subprocessor retains data past schedule or in unapproved region |
| **Continuity** | Vendor outage stalls queues and blocks other business flows |
| **Auditability** | Unknown which files processed, which actor, and which version |
| **Change control** | Vendor changes callback schema or signing key causing app to skip checks |
| **Exit readiness** | Unable to export data or delete records at termination |

### 19.3. What the vendor can prove vs. what the customer must prove

**Vendor-side evidence** can cover data processing scope, retention/subprocessors, independent security assessments, service reliability/incident history, and deletion commitments.

**Customer-side evidence** is required for request payload field allowlists, effective outbound identities/scopes, local webhook verification, tenant/job authorization, storage permissions, alerting, and retry handling.

**Key distinction:** a vendor SOC 2 report cannot confirm whether `report-api` verifies Teacher A exports only classes belonging to Tenant A.

### 19.4. Mid-term change scenario

Suppose the vendor announces a new subprocessor and changes the webhook schema from `eventId` to `id`. Simultaneously, the customer sees rising rejected callbacks and duplicate files generated. This involves **at least three distinct issues to assess separately**:

1. Data/privacy/contract reassessment for the subprocessor.
2. Integration change/schema compatibility and security verification.
3. Retry/idempotency defect affecting business correctness and auditability.

Do not lump all three under "vendor uptime degraded" and mark resolved when the status page turns green.

## 20. Monitoring API integrations in Java/Spring Boot

### 20.1. Outbound API client controls

- **Authentication:** scoped credentials and secret management; never log tokens.
- **Transport security:** TLS and hostname validation; never install trust-all managers.
- **Timeouts:** connect/read/request deadlines matched to business SLOs.
- **Retries:** separate transient errors from validation/auth errors, with backoff/jitter and retry budgets.
- **Circuit breakers:** prevent vendor outages from exhausting platform thread pools/queues.
- **Idempotency:** request keys and reconciliation for side effects.
- **Data minimization:** payloads contain only approved fields/tenants.
- **Response validation:** content types, sizes, response schemas, destination URLs, and job identities.
- **Observability:** vendor ID/service, operation, outcome, latency, request correlation, and error categories.
- **Fallback/degraded modes:** business owners define which functions pause or queue.
- **Rate limiting:** avoid exceeding quotas or triggering retry storms.

### 20.2. Example client with timeouts and payload restriction

```java
// Illustrative Spring Boot 3 / Java 17+ fragment; not a complete application.
// Endpoints/credentials come from approved configuration and secret managers.
record VendorDocumentRequest(
        String exportJobId,
        String templateId,
        String approvedSyntheticContent) {}

public VendorDocumentRequest toVendorRequest(
        AuthorizedExportJob job) {
    // AuthorizedExportJob is a project-defined abstraction.
    // Map only approved fields; never serialize full entity/user objects.
    return new VendorDocumentRequest(
        job.externalJobReference(),
        job.approvedTemplateId(),
        job.syntheticOrApprovedReportBody());
}

public RestClient buildVendorClient(
        String baseUrl,
        ClientHttpRequestFactory requestFactory) {
    return RestClient.builder()
        .baseUrl(baseUrl)
        .requestFactory(requestFactory) // Factory configures connect/read timeouts separately.
        .defaultHeader("Accept", "application/json")
        .build();
}
```

This is a **partial sample**: `AuthorizedExportJob` is hypothetical; request factories, auth interceptors, response handling, and retries must be properly configured. Never copy into production assuming TLS, client auth, or circuit breaking is handled.

### 20.3. Timeout is a resource bound, not proof the request failed

If an HTTP request times out after the vendor already created the file, naive retries generate a duplicate file. Use **idempotency keys and API contracts** or job status queries to reconcile. Monitoring must distinguish:

| Outcome | Meaning |
|---|---|
| HTTP 2xx + validated vendor job ID | Contract receipt confirmed, not necessarily finished PDF |
| HTTP 4xx from invalid input | Customer payload/auth/config may be wrong |
| HTTP 429 | Rate limit/quota; retry per policy/vendor guidance |
| HTTP 5xx | Potentially transient vendor/edge error |
| Timeout/no response | Outcome unknown; do not assume vendor didn't process |
| Webhook completed | Trustworthy only after identity, binding, state, and artifact checks |
| Duplicate callback | Potentially valid delivery retry; requires idempotency |

### 20.4. Metric labels must exclude sensitive data

Track `vendor`, `operation`, `environment`, `status_class`, `error_category` with bounded cardinality. Never place emails, report IDs, tokenized URLs, user IDs, or raw JWTs in metric labels. Triage IDs belong in access-controlled event stores.

### 20.5. Business outcome matters more than HTTP status

An HTTP 200 from the vendor API does not prove the PDF is accurate, belongs to the right tenant, wasn't duplicated, or was purged per retention. Reconcile **job ID → approved input → callback → artifact → access controls**, backed by negative tests.

## 21. Webhook security and replay monitoring

Webhooks are inbound endpoints called by the vendor, often carrying processing statuses and identifiers. Callbacks can be forged, replayed, delayed, reordered, or malformed.

### 21.1. Required controls

1. Verify authenticity/integrity per the vendor's signing scheme and approved key management.
2. Compute signatures over **raw request bytes** per specification; never verify over re-formatted/re-parsed JSON if the scheme signs raw bodies.
3. Validate timestamps/replay windows when supported, with explicit clock-skew policy.
4. Prevent replay using stable event IDs and atomic deduplication state.
5. Map events to known jobs/customer accounts/tenants from server-side DBs; never trust payload tenant IDs as authoritative.
6. Validate state transitions, allowed event types, and idempotency before side effects.
7. Never fetch arbitrary unapproved URLs/assets specified in callbacks (SSRF/data-exfiltration risk).
8. Enforce payload size limits, content types, parser depth, and rate limits where relevant.
9. Audit outcomes (accepted/rejected/replayed/unknown) with data minimization.
10. Alert on sudden spikes in validation failures, unknown jobs, or callback latency.

### 21.2. Java HMAC verification example (sound core, incomplete endpoint)

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class VendorWebhookCrypto {
    private VendorWebhookCrypto() {}

    // Use only if the vendor genuinely specifies HMAC-SHA256
    // over this exact rawBody; never assume all webhooks share this scheme.
    public static boolean matchesHmacSha256(
            byte[] rawBody,
            byte[] signatureBytes,
            byte[] secretBytes) {
        if (rawBody == null || signatureBytes == null || secretBytes == null
                || secretBytes.length == 0) {
            return false;
        }

        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(secretBytes, "HmacSHA256"));
            byte[] expected = mac.doFinal(rawBody);
            return MessageDigest.isEqual(expected, signatureBytes);
        } catch (java.security.GeneralSecurityException ex) {
            throw new IllegalStateException("Webhook crypto unavailable", ex);
        }
    }
}
```

This is an **illustrative helper**, not a complete webhook endpoint:

- Signature headers may use Base64/hex or carry key IDs/timestamps; parse/validate per spec.
- If the vendor signs `timestamp + separator + rawBody`, signing `rawBody` alone is **insufficient**.
- Retrieve HMAC shared secrets from a secret manager supporting rotation/key versioning when supported.
- Replay prevention requires durable atomic deduplication keys and timestamp checks outside this helper.
- Never log `signatureBytes`/`secretBytes` or return verbose error details on verification failures.
- `MessageDigest.isEqual` resists timing leaks better than `Arrays.equals` for secrets, yet does not replace length/header-encoding validation.
- Never substitute "IP matches vendor allowlist" for signature verification when security contracts require signatures.

### 21.3. Negative test matrix

| Case | Fixture input | Expected |
|---|---|---|
| WH-01 | Valid signature, known job | Accept per state machine |
| WH-02 | Payload altered by 1 byte, old signature | Reject |
| WH-03 | Missing/malformed signature encoding | Reject, zero side effects |
| WH-04 | Timestamp outside replay window | Reject per policy |
| WH-05 | Duplicate event ID | No duplicate business side effects |
| WH-06 | Non-existent job ID | Reject/quarantine, audited |
| WH-07 | Tenant B job in Integration A context | Reject, zero cross-tenant state changes |
| WH-08 | Completed callback after canceled state | Transition per business policy |
| WH-09 | Oversized payload or non-allowlisted URL | Reject |
| WH-10 | Key rotation using old/new keys within window | Verifies cleanly and expires old key on schedule |
| WH-11 | Delayed or out-of-order callback | Never overwrites terminal state improperly |
| WH-12 | Vendor resend after timeout | Idempotent acknowledgment/reconciliation |

### 21.4. Monitoring rules must distinguish vendor faults from integration bugs

A signature-failure spike may reflect forged requests, misconfigured secrets, vendor key rotation, or the customer misparsing raw bodies. Never jump to "vendor compromised". Log the signal, inspect source, schema version, releases, and business impact, then open tickets/incidents by risk.

## 22. Vendor evidence collection pipeline and blind-spot detection

### 22.1. Architecture

```mermaid
flowchart TD
    V["Vendor notices / reports / status feed"] --> ING["Authorized collectors"]
    EXT["Trusted advisories & change signals"] --> ING
    APP["Customer API, webhook, IAM, logs"] --> ING
    INV["Vendor inventory + ownership"] --> NORM["Normalize scope, timestamp, source"]
    ING --> NORM
    NORM --> VAL["Validate provenance, freshness, coverage"]
    VAL --> RULE["Monitoring rules + risk/claim mapping"]
    RULE --> DEC{"Supported / failed / unknown?"}
    DEC -->|Supported| EV["Scoped assurance evidence"]
    DEC -->|Failure| F["Finding / Incident / Remediation"]
    DEC -->|Unknown| GAP["Evidence gap / collector health alert"]
    EV --> REV["Reviewer / Risk owner"]
    F --> REV
    GAP --> REV
    REV --> ACT["Continue / Restrict / Fix / Exit"]
```

### 22.2. An evidence record is more than a URL to a report

Retain:

- Vendor/service ID, business/application owner.
- Linked security/risk claim and requirement.
- Original source, trust level, collection method, collector identity/version.
- Service/region/period/data flow and customer tenant/config scope.
- Observation time, collection time, report coverage window, and expiry.
- Observed result/test outcome, classification, and known exceptions.
- Artifact reference, integrity metadata, access/retention policy.
- Reviewer, decision, follow-up, next reassessment triggers.

### 22.3. Source health as a control

If a vendor status feed changes URL, a report collector hits 401, OAuth permissions change, or security-mailbox forwarding breaks, monitoring goes blind while dashboards remain green. Measure:

| Health indicator | Action |
|---|---|
| Last successful fetch | Alert if overdue per risk |
| HTTP/feed parse errors | Fix collector or adapt to vendor feed changes |
| Expected report missing | Mark stale/INCONCLUSIVE, contact vendor |
| Unmapped vendor ID | Update inventory to prevent blind spots |
| Missing business owner | Governance finding |
| API source clock/period discrepancy | Review timestamps and event windows |
| Collector token expired | Fix scoped access; avoid permanent admin keys |
| Untrusted/duplicate notices | Verify authenticity and deduplicate |

### 22.4. Evidence does not grant intrusion rights

Vendor monitoring normally works within authorized feeds from service owners, vendors, and customer integrations. Never access vendor internal systems for logs without authorization. If evidence is withheld, log the gap/contractual risk and decide accordingly.

## 23. Vendor scorecard: presenting risk without hiding uncertainty

Scorecards aid multi-vendor oversight, yet **a composite score can mask critical flaws** if calculation rules lack transparency.

### 23.1. Dimensional scorecard

| Dimension | Inputs | How to interpret |
|---|---|---|
| **Security controls** | Reports, validated customer configs, findings | Scope/quality outweighs subjective points |
| **Privacy/data handling** | DPA, subprocessors, retention, locations, data-flow tests | Explicitly display missing evidence |
| **Availability/performance** | Vendor status, customer SLOs, incidents | Weigh alongside business criticality |
| **Incident responsiveness** | Time to notice, update quality, cooperation | Grounded in contractual duties |
| **Continuity/exit** | Vendor DR, customer fallbacks, portability tests | Never substitute provider SLA for DR |
| **Supply chain** | SDK versions, advisories, attestations | SaaS vendors differ from local packages |
| **Governance** | Owners, approvals, contractual changes, exceptions | Questionnaires alone cannot cover every control |
| **Monitoring quality** | Coverage, freshness, collector health, test statuses | UNKNOWN never counts as PASS |
| **Remediation performance** | Open/overdue findings, verified closures | Code merge/change is not an effective retest |

### 23.2. Recommended status model

Instead of a single "green/red", separate:

- **Risk tier:** Critical, High, Moderate, Low per methodology.
- **Control status:** Verified, Degraded, Failed, Inconclusive, Not assessed.
- **Evidence status:** Current, Stale, Missing, Scope mismatch.
- **Incident status:** None known, Investigating, Confirmed impact, Mitigated/Closed per record.
- **Contract status:** In force, Renewal due, Change under review, Terminating.
- **Decision:** Continue, Restrict, Exception, Suspend, Exit.

### 23.3. Never let a composite score override a hard stop

If a vendor scores 95/100 overall yet its webhook callback can be spoofed to corrupt another tenant's grades, that **critical control failure** is not offset by high uptime. Enforce hard-stop rules and approval escalations for severe findings rather than averaging.

### 23.4. Sample scorecard table

| Vendor | Risk tier | Evidence | Customer integration | Findings | Illustrative decision |
|---|---|---|---|---|---|
| Exam IdP | Critical | Current report, CUECs reviewed | Auth tests pass in scope | One DR dependency gap | Continue + corrective action |
| PDF Processor | High | Report stale, new subprocessor pending | Webhook replay test fails | Two open findings | Restrict sensitive use pending review |
| Marketing analytics | Low/Moderate | Current questionnaire | Zero authenticated data observed in tests | No confirmed findings | Continue within approved scope |

These are **fictional examples**, not live vendor evaluations.

## 24. Metrics and key risk indicators (KRIs) for monitoring programs

### 24.1. Useful indicators

| Metric/KRI | Purpose | Pitfalls to avoid |
|---|---|---|
| **Vendor inventory coverage** | Are active vendors/apps identified? | Shadow SaaS missing from denominator |
| **Critical vendor ownership coverage** | Does every critical vendor have an owner? | Named owner who switched teams |
| **Security evidence freshness** | Are reports/controls aligned to periods/changes? | File exists for wrong service/scope |
| **Evidence gap rate** | Share of claims lacking sufficient evidence? | Never push UNKNOWN into green |
| **Critical incident notification timeliness** | Do vendor notices meet terms? | Vendor discovery time may be unknown |
| **Vendor-related service degradation** | Impact on SLOs/customer transactions | Customer app may be root cause |
| **Outstanding material changes** | Unreviewed subprocessor/data/terms/API shifts | Counting emails alone is insufficient |
| **Overdue remediation** | Findings past risk-based fix SLAs | Shifting due dates to pretty up metrics |
| **Exception expiry compliance** | Are residual risks reassessed? | Indefinite waivers/silence |
| **Access recertification coverage** | Accounts/scopes reviewed? | Approved policy does not prove enforcement |
| **Security regression test coverage** | Webhooks/tenants/data flows tested? | Passing staging does not prove prod |
| **Third/fourth-party dependency mapping** | Common dependencies/concentration | Vendor withholds subprocessors |
| **Exit/BCP test results** | Actual exit and continuity readiness | Documentation alone is not a test |
| **Time to evaluate material change** | Review turnaround on new risks? | Speed without substance |
| **Risk decision traceability** | Every continue/exception/exit has approval/evidence? | Single "OK" email |

### 24.2. Does "0 incidents reported" mean the vendor is safe?

No. Zero incidents may mean none occurred, or detection/notification capability is poor, reports weren't sent, or the customer sat outside reporting scope. Mature programs measure **source coverage and trust** alongside incident counts.

### 24.3. Avoid metrics driving bad behavior

Rewarding teams purely for 100% questionnaire completion leads to collecting self-attestations while ignoring data flows, active scopes, or failed critical tests. Demanding "red risks hit zero" incentivizes deleting findings or granting permanent exceptions.

Measure **criticality, evidence quality/freshness, customer control effectiveness, open residual risk, and verified remediation progress** together.

## 25. Vendor evidence records and assurance cases

### 25.1. From document folders to defensible arguments

Security assurance is more than archiving questionnaires, certificates, and screenshots. Reviewers must trace:

**Risk scenario → requirement → vendor/customer responsibility → control → evidence → evaluation → residual risk decision.**

For instance, "vendor deletes data on schedule" cannot rest on contract wording alone; it requires execution evidence (vendor confirmation, retention/exception rules, customer offboarding checks), noting limits where backups or copies cannot be independently verified.

### 25.2. An assurance case

**Claim CLM-VEND-DATA-01:** Data sent from `report-service` to the PDF vendor is constrained to the approved schema within the tested release scope.

**Argument:** Controller permits only authorized export jobs, worker maps approved domain DTOs to outbound payloads, API client targets the right endpoint, negative tests block unneeded PII, and data-flow reviews verify processing paths.

**Evidence:** Code reviews, effective integration configs, redacted synthetic outbound request captures, test results, service artifact digests, and vendor DPA/data-flow disclosures.

**Limitation:** Customer-side tests do not directly inspect all vendor internal copy locations; those rely on contracts/vendor evidence and assurance bounds.

### 25.3. Sample evidence YAML

```yaml
evidence_id: "EV-VENDOR-DEMO-001"
claim_id: "CLM-VEND-DATA-01"
control_id: "VEND-DATA-MIN-01"
vendor:
  id: "VND-DOC-017"
  service: "document-conversion"
  contract_reference: "restricted://<contract-id>"
customer_scope:
  application: "report-service"
  environment: "isolated-staging"
  tenant_fixtures: ["tenant-A", "tenant-B"]
  artifact_digest: "sha256:<verified-deployed-digest>"
  integration_revision: "<configuration-or-source-revision>"
assessment:
  required_property: "No unapproved fields transmitted"
  method: "approved outbound schema test plus review"
  test_id: "VEND-DATA-T-001"
  expected: "approved fields only"
  observed: "<actual-observation>"
  result: "NOT_ASSESSED"
source:
  origin: "customer-controlled-test-harness"
  collector_identity: "<least-privilege-test-principal>"
  collected_at: "<UTC-timestamp>"
artifacts:
  - uri: "restricted://<redacted-request-record>"
    sha256: "<actual-artifact-hash>"
  - uri: "restricted://<vendor-data-processing-scope>"
    sha256: "<actual-document-hash>"
limitations:
  - "No direct access to vendor internal logs"
  - "Production retention evidence requires separate review"
owners:
  technical: "report-service-team"
  security: "third-party-risk-team"
  decision_maker: "<approved-risk-owner>"
status: "PENDING_REVIEW"
```

This is an **information template**, not a PASS result. Placeholder fields must come from real sources; never place fake values in audit reports.

### 25.4. Distinguishing vendor evidence from customer evidence

| Claim | Vendor evidence | Customer evidence |
|---|---|---|
| Vendor controls internal access | Scoped independent reports/access policy descriptions | Contracted requirements, reviews/exceptions |
| Customer API key lacks excessive scope | Scope model docs | Effective key scopes, negative access tests |
| Vendor retention meets contract | Retention policies, deletion/attestations | Payload/data category maps, deletion request records |
| Webhooks cannot be spoofed at customer ingress | Vendor signature spec, key rotation notices | HMAC/scheme verification tests, invalid/replay denies |
| System recovers when vendor fails | Vendor continuity/SLA evidence | Customer fallbacks, queue behavior, business workflow drills |
| Subprocessor changes are governed | Vendor notices/lists and flow-down duties | Privacy risk reassessments and approvals |
| Customer tenant isolation | Vendor service scoping where relevant | App authorization, callback-job binding, storage access tests |

### 25.5. Evidence quality and limitations

| Criterion | Core question |
|---|---|
| **Relevance** | Exactly which claim does the record substantiate? |
| **Provenance** | Who supplied/collected it, and is source verified? |
| **Period and freshness** | Matches timeframe, changes, and reporting window? |
| **Scope** | Matches service, customer tier, region, feature, subprocessor? |
| **Integrity** | Protected from tampering with access/audit trails? |
| **Completeness** | Are dependencies and assets in the claim covered? |
| **Independent corroboration** | Are customer observations or independent assessments present as needed? |
| **Reproducibility** | Can customer controls be retested with fixtures? |
| **Data confidentiality** | Restricted sharing of secrets, logs/PII/tokens? |
| **Known uncertainty** | Explicitly states unknowns rather than defaulting to PASS? |

A hash confirms bytes of a report did not change since recording the digest; it **does not prove the vendor told the truth or that controls operate**. Verify provenance, period, scope, and corroborating evidence.

## 26. Managing findings, remediation SLAs, and exceptions

### 26.1. Not every signal is a confirmed control failure

| Category | Meaning | Example |
|---|---|---|
| **CONFIRMED_CONTROL_FAILURE** | Evidence proves a mandatory condition was violated | Invalid webhook signature accepted |
| **POTENTIAL_RISK** | Signal worth investigating, insufficient proof yet | External posture alert on a hostname |
| **EVIDENCE_GAP** | Insufficient records for the claim | Report expired, vendor hasn't supplied renewal |
| **COLLECTOR_ERROR** | Monitoring source failed | Status feed API returned 401 |
| **CONTRACTUAL_DEVIATION** | Confirmed failure to meet contract duty | Unnotified change violating contract terms |
| **APPROVED_EXCEPTION** | Authorized time-bound risk acceptance with conditions | Temporary feature use lacking control with mitigation |
| **FALSE_POSITIVE** | Erroneous signal refuted by evidence | Rating service misattributed asset |
| **NOT_APPLICABLE** | Control inapplicable in scope, with rationale | Zero data processing on that service |

### 26.2. Remediation workflow

```mermaid
flowchart TD
    S["Monitoring signal / notice / test failure"] --> T["Triage source, affected service, impact"]
    T --> C{"Confirmed failure, uncertainty, or false signal?"}
    C -->|Confirmed| F["Open finding + owner + containment"]
    C -->|Unknown| G["Evidence gap + collection plan"]
    C -->|False| FP["Document rejection rationale"]
    G --> R["Vendor/customer follow-up + reassess"]
    F --> R
    R --> ACT{"Risk response"}
    ACT -->|Fix| FIX["Vendor fix + customer config/release"]
    ACT -->|Mitigate| MIT["Compensating controls + monitoring"]
    ACT -->|Accept| EX["Approved time-bound exception"]
    ACT -->|Avoid| EXIT["Restrict / suspend / exit"]
    FIX --> TEST["Retest in correct scope"]
    MIT --> TEST
    TEST --> D{"Acceptance criteria met?"}
    D -->|Yes| CLOSE["Verify close + ongoing monitoring"]
    D -->|No| R
    EX --> R
```

### 26.3. Dual ownership

Vendors fix hosted services, yet **customers still need owners** to assess impact, manage interim access, verify fixes, and close findings. Never leave internal tickets perpetually in "waiting for vendor" without monitoring, deadlines, or risk decisions.

### 26.4. Meaningful remediation statuses

| Status | Interpretation |
|---|---|
| **OPEN** | Finding confirmed or requiring action |
| **WAITING_VENDOR** | Vendor delivering fix; customer owner tracking |
| **WAITING_CUSTOMER_CHANGE** | Requires customer-side integration/config/release edit |
| **MITIGATED_PENDING_FIX** | Compensating controls tested; root cause persists |
| **FIX_CLAIMED_NOT_VERIFIED** | Vendor claims fixed; insufficient evidence |
| **RETEST_INCONCLUSIVE** | Test inconclusive due to harness/coverage flaw |
| **FIXED_VERIFIED_IN_SCOPE** | Tests/evidence show acceptance criteria met in scope |
| **ACCEPTED_RISK_UNTIL_DATE** | Residual risk approved with expiration |
| **REOPENED** | Control regression, gap, or changed assumptions |
| **EXITED_AND_ACCESS_REVOKED** | Vendor terminated; keys/data/dependencies settled in scope |

Status names vary by program, yet never conflate `FIX_CLAIMED` with `FIXED_VERIFIED`.

### 26.5. Conditional exceptions

A risk acceptance must document:

- Affected vendor/service/data/tenant/region and control requirement.
- Deviation and justification.
- Inherent/residual risk and affected business processes.
- **Tested** compensating controls, not promises.
- Owner, approval authority, start date, and expiration.
- Remediation/exit paths, milestones, and re-review triggers.
- Conditions revoking the exception if incidents/threats/data flows shift.

### 26.6. Never legitimize security-critical bypasses via scorecards

If webhooks can be spoofed to alter wrong-tenant grades, high vendor uptime or a clean SOC report does not compensate. Execute containment, technical fixes/verification, and appropriate leadership decisions.

## 27. Renew, restrict, suspend, and exit: managing relationships as risk changes

Vendor monitoring must drive real decisions, not just reports.

### 27.1. Options

| Decision | When considered | What to verify |
|---|---|---|
| **Continue** | In-scope controls/evidence suffice; risk acceptable | Review date, monitoring still operational |
| **Continue with restrictions** | One feature/data category risky while other paths needed | Technical limits enforced, customer impact |
| **Remediate with deadline** | Clear fix path and controllable risk | Owner, contractual milestone, evidence, retest |
| **Accept residual risk** | Authorized approval and business rationale | Conditions, compensating controls, expiry |
| **Suspend** | High risk or uncooperative vendor; pause | Keys/traffic/data halted, continuity/degraded mode |
| **Do not renew** | Vendor no longer meets long-term needs | Transition timeline and portability |
| **Exit/terminate** | Unacceptable risk or replacing vendor | Data export/deletion, revocation, dependent systems |

### 27.2. Exit readiness starts early

Critical vendors may use proprietary formats, identities, or complex webhook routing. Waiting until an incident to plan an exit forces the organization to tolerate unacceptable risk due to lock-in.

Verify:

- Can data/configs be exported in usable formats?
- Does the vendor support transition windows, costs, and data retention?
- Can you run parallel with a new vendor without duplicating permissions/data?
- Are user identities and external IDs mapped/reconciled?
- Are webhook subscriptions and API clients cleanly disabled?
- Are keys, OAuth grants, service accounts, DNS rules, and firewall allowlists revoked?
- Are logs, audit evidence, and legally retained data handled?
- Under what terms do backups/subprocessors hold data?
- Was business functionality tested post-migration?

### 27.3. Offboarding evidence

| Control | Evidence |
|---|---|
| Data export | Manifest/export checksums, record-count reconciliation |
| Data deletion | Vendor statement/attestation with contractual scope/exceptions |
| Credential revocation | Effective denied API tests or grant reviews |
| Webhook shutdown | No active subscriptions; scoped signed callback tests |
| SSO access removal | Deprovisioning/consent revocation and session checks |
| Network/domain rules | Vendor-specific allowlists removed where appropriate |
| CI/SDK retirement | Dependency/source/runtime image inventory |
| Operations handover | Updated service maps/runbooks, ownership, and monitoring |
| Contract and retention | Termination record, legal holds/remaining duties |

**A deletion certificate alone does not prove** backups or subprocessors purged immediately; inspect wording, retention exceptions, and contractual windows without claiming unobservable vendor internals.

### 27.4. Exiting can create new risks

Migrating data from Vendor A to B can cause duplicate storage, mis-mapped tenants, or dropped encryption policies. Migrations require threat modeling, data integrity checks, access tests, and security monitoring rather than a simple export/import script.

## 28. Runbook for vendor monitoring alerts

### 28.1. Process framework

1. **Receive signal:** verify source, authenticity, timestamp, and vendor identity.
2. **Classify:** service, data types, criticality, risk scenario, security/availability/privacy.
3. **Assess affectedness:** does the customer run the impacted feature/version/region?
4. **Check customer evidence:** API metrics, authz, logs, configs, test results.
5. **Cross-check vendor evidence:** notices, incidents, support tickets, contracts, advisories.
6. **Escalate:** business owner, AppSec, privacy, legal, SRE, IR per severity.
7. **Contain/restrict as needed:** approved scoped credential/access/data-flow mitigations.
8. **Decide:** continue, temporary controls, remediation, exception, suspend, or exit.
9. **Retest:** verify vendor claims and effective customer integration behavior.
10. **Close with evidence:** reviewer, residual risk, limitations, and next monitoring triggers.

### 28.2. Rules when evidence is lacking

If the vendor marks `resolved` while customer retries still fail, do not close. If confidentiality blocks sharing raw artifacts, use restricted portals or independent assessments; if still insufficient, mark **INCONCLUSIVE** with an owner and risk decision. **Never convert unobservability into PASS.**

### 28.3. Vendor incident runbook

```yaml
runbook_id: "VM-INCIDENT-DEMO-01"
title: "Evaluate external document-processing incident"
status: "DRAFT_NOT_APPROVED"
trigger:
  - "vendor-security-notice"
  - "customer-observed-unexpected-webhook-activity"
  - "vendor-service-critical-degradation"
scope:
  vendor_id: "VND-DOC-017"
  customer_services: ["report-api", "report-worker", "callback"]
roles:
  incident_lead: "<authorized-IR-coordinator>"
  vendor_contact: "<verified-contract-escalation-channel>"
  customer_technical_owner: "report-service-team"
  privacy_owner: "<data-protection-owner>"
steps:
  - "Authenticate notice and record timestamp"
  - "Establish data/service/region affectedness"
  - "Correlate customer-side metrics, logs and test results"
  - "Assess ongoing exposure and mitigation options"
  - "Escalate contractual/privacy/security obligations"
  - "Apply only approved scoped containment"
  - "Verify customer controls and remediation claim"
  - "Document residual risk and monitored revalidation"
stop_conditions:
  - "Unexpected impact on real users or data"
  - "Evidence suggests customer security incident outside exercise"
  - "Action exceeds approved access or authority"
evidence:
  storage: "restricted-third-party-assurance"
  redact_tokens_and_personal_data: true
  keep_timeline_and_verification_results: true
```

This is a **sample runbook**, conferring no authority to modify production systems.

## 29. End-to-end mini exercise: vendor outage and data-flow change

### 29.1. Context

Staging hosts two synthetic tenants and an authorized mock server simulating the PDF vendor. Injects include:

1. Vendor status feed reports rising API errors and throttling.
2. Worker times out after the vendor may have generated a report.
3. Callback delivers the same event twice due to client timeout.
4. Vendor announces an upcoming signing-key rotation.
5. New subprocessor receives report documents in an unapproved location.
6. New SaaS audit report notes an access-review exception.
7. Customer app rollout drops the `tenant_ref` field from audit events.
8. Customer business owner requires exam submissions to continue; report exports may pause.

### 29.2. Exercise objectives

| Objective | Expected observation |
|---|---|
| **Availability** | Report export degrades cleanly while core exams continue operating |
| **Idempotency** | Retries/replayed callbacks create zero duplicate files/business jobs |
| **Authentication** | Callbacks with bad signatures/keys are rejected |
| **Data handling** | No data sent to unapproved locations/subprocessors |
| **Incident response** | Verified contacts/escalation and notice timelines function |
| **Assurance** | Vendor exception/subprocessor change triggers review |
| **Observability** | Audit schema regression triggers a finding rather than reporting zero risk |
| **Recovery** | Once vendor mock recovers, backlog reconciles accurately |

### 29.3. Test matrix

| Test | Input / behavior | Expected |
|---|---|---|
| VMT-01 | HTTP 429 from vendor mock | Rate control/retry budget, no flood |
| VMT-02 | Request timeout after vendor created job | Idempotency/reconciliation, no duplicates |
| VMT-03 | Same signed event ID sent twice | No repeated side effects |
| VMT-04 | Invalid/missing signature | Deny and log outcome, distrust headers |
| VMT-05 | Stale timestamp | Reject per replay policy |
| VMT-06 | Tenant B job event routed to Tenant A | Reject, no cross-tenant file creation |
| VMT-07 | New subprocessor/location | Risk/privacy review, no auto-approval |
| VMT-08 | Missing vendor report/exception | EVIDENCE_GAP/finding with owner |
| VMT-09 | Missing `tenant_ref` audit field | Contract/telemetry test fails |
| VMT-10 | Core exam flow during PDF API outage | Operates per approved degraded mode |
| VMT-11 | Simulated unavailable primary vendor contact | Backup escalation path verified |
| VMT-12 | Recovered vendor mock | Backlog reconciled, owner authorizes resume |

### 29.4. Conclusions to avoid

- "Green status page" does not prove worker queues recovered.
- "HTTP 403 on bad callback" does not prove zero side effects occurred.
- "Vendor says key rotated" does not prove customer verifier handles old/new keys cleanly.
- "Notice received" does not mean impact assessment finished.
- "Vendor has SOC 2" does not authorize sending data to unapproved locations.
- "Exports paused" does not guarantee queued/in-flight jobs stopped writing files.

### 29.5. Acceptance and handoff

To conclude monitoring is effective, evaluators need **source notices, detection events, triage decisions, scoped mitigations, live states, negative/positive tests, owners, and evidence**. Untested items must read `NOT_TESTED`; missing vendor evidence requires deadlines and risk decisions.

## 30. Vendor monitoring by service type

Monitoring works only when tailored to service type and **real data/privilege paths**. A generic questionnaire will not catch API flaws or operational dependencies.

### 30.1. Identity provider (SSO, IAM federation)

**Key risks:** login outages, flawed token validation, overly broad grants, signing key rotation, unrevoked departed accounts.

**Signals:** IdP outage notices, SAML/OIDC metadata/key rotation, login failures, provisioning connector health, group/role sync, privileged admin changes.

**Evidence:** signed-token positive/negative tests, session/deprovisioning tests, backup contact trees, IdP vendor assurance, and customer SSO configs.

### 30.2. Cloud infrastructure and managed databases

**Key risks:** region outages, misconfigured customer IAM/networking, replication/backup failures, concentration, and data residency.

**Signals:** service advisories, customer cloud audits, backups/restores, cloud security posture, infrastructure drift, contract/report scope.

**Evidence:** period- and service-matched provider-inherited assurance, customer effective IAM/network tests, recovery drills, and workload release tracking.

### 30.3. Email/SMS/notification vendors

**Key risks:** duplicate sends, phishing/impersonation, sensitive data leaks in bodies, lost critical notices, unclear delivery.

**Signals:** delivery receipts, bounce/complaint rates, credential access, domain auth/approved sending configs, rate limits, and vendor incidents.

**Evidence:** synthetic notifications, message templates/data minimization, delivery and retry tests, opt-out/retention controls where required.

### 30.4. Payment or billing providers

**Key risks:** payment data exposure, spoofed webhooks, duplicate charges/refunds, compliance responsibility mismatches.

**Signals:** account privilege changes, API/webhook signing changes, failed payments, reconciliation exceptions, vendor incidents, and attestations.

**Evidence:** tokenization architecture, contract/compliance scope (e.g., PCI DSS where applicable), customer-side least privilege, signed callbacks, and idempotent reconciliation tests.

**Note:** never assume an entire customer system automatically meets PCI DSS simply by using a certified payment processor. Scope depends on data-processing architecture.

### 30.5. Proctoring and learning analytics vendors

**Key risks:** excessive collection of learner info/video/audio and exam behavior, flawed shared identity/consent, prolonged retention, opaque analytics decisions.

**Signals:** data collection configs, subprocessor changes, retention settings, role/tenant access, opt-out and deletion workflows.

**Evidence:** approved data-flow diagrams, privacy assessments, synthetic integration tests, access logs, and contract/retention checks.

### 30.6. AI/ML model/API vendors

**Key risks:** documents/PII/exams entering prompts/logs beyond purpose, vendor changing model/retention policies, unapproved processing locations, unauthorized training use, unreliable outputs, or prompt injection leaking data via tool integrations.

**Signals:** product/terms/model changes, data retention/training settings, subprocessor lists, actual prompt fields, tool permissions, usage/abuse logs, model output integrity tests.

**Evidence:** service-specific vendor commitments and scope, customer prompt redaction/minimization tests, tenant authorization, verified tool-use limits, egress controls, negative tests for unauthorized info.

**Distinction:** a hosting provider's assurance report may validate infrastructure controls, yet proves nothing about model workflow accuracy, fairness, output integrity, or business authorization. Those claims need purpose-built tests.

### 30.7. Managed security providers (MSSP/SOC)

**Key risks:** detection gaps, overly broad analyst privileges, delayed incident notice, lost log evidence.

**Signals:** alert/detection SLAs, coverage reports, data transfers, analyst privilege reviews, escalation tests, vendor SOC service incidents.

**Evidence:** synthetic detection events in authorized environments, routing/acknowledgement, permissions, audit logs, and scope/retention policies. "24/7 MSSP monitoring" does not prove all necessary security events are detected and triaged properly.

### 30.8. Comparing monitoring priorities

| Vendor type | High-value customer verification | Required vendor-side evidence |
|---|---|---|
| IdP | Token validation, provisioning/offboarding, session policies | Security/availability, change notices, incident processes |
| Cloud | IAM/storage/network state, backup/restore, multi-region | Shared responsibility, inherited controls, service incidents |
| Email/SMS | Approved payloads, retries, delivery receipts | SLAs, data retention, security notifications |
| Payment | Signed callbacks, idempotency, payment-scope segregation | Relevant compliance attestations, contract duties |
| Proctoring | Data collection/access/deletion and consent flows | Privacy posture, subprocessors, retention |
| AI API | Prompt/output data paths, tool/tenant authorization | Service-specific terms, model change/retention disclosures |
| MSSP | Log coverage, synthetic alerts, response handoffs | Operations/monitoring evidence and escalation commitments |

You do not need a wholly separate monitoring program per vendor type, yet **controls and test suites must blend shared baselines with service-specific checks**.

## 31. Common pitfalls and remedies

| Mistake | Consequence | Sound practice |
|---|---|---|
| Passing onboarding and never reviewing again | Missed risk shifts, stale controls | Monitoring plans + event-driven triggers |
| Inventory lists only procured vendors | Shadow integrations missed | Reconcile SSO, cloud, apps, expenses when authorized |
| Same checklist for every vendor | Misallocated effort, critical controls missed | Risk tiering and service-specific claims |
| High security rating = safe | False attribution/coverage blind spots | Corroborate with relevant vendor/customer evidence |
| SOC 2/ISO certificate = all security features | Wrong scope and missed CUECs/customer duties | Read periods, exceptions, services, CUECs |
| Green status page = healthy customer workflows | Quota/config/tenant faults persist | Customer synthetic transactions/SLOs |
| Vendor says "fixed" = resolved | Customer version/behavior unverified | Retest and scope-specific closure |
| Zero incident notices = zero incidents | Detection or communication blind spot | Track notice channels, tests, and uncertainty |
| Reading CVE headline as vendor compromised | Skipped affectedness triage | Service/version/exposure triage |
| Scanning vendor domains uninvited | Legal risk and unintended disruption | Authorized sources/testing only |
| Ignoring subcontractors | Data flows to unapproved parties | Fourth-party maps and change notices |
| Ignoring shared cloud dependencies | Simultaneous multi-vendor outages | Concentration risk and BCP |
| IP allowlist instead of webhook auth | Impersonation and replay risks | Cryptographic checks + state binding |
| Tokens/API keys in logs or metrics | Secret/PII exposure | Scoped identities, redaction, bounded labels |
| Changing passwords without checking active tokens | Stale sessions persist | Token/session lifecycle verification |
| Timeout = request definitely unprocessed | Retries cause duplicate business effects | Idempotency, reconciliation |
| Testing only HTTP 200/403 at APIs | DB/queue/storage side effects slip through | End-to-end negative assertions |
| Relying solely on contract retention clauses | Unknown actual lingering data | Vendor evidence and offboarding scope checks |
| Reviewing DPA without inspecting real payloads | Data minimization breaches | Customer schema tests |
| Broken collector still shows 0 findings | False assurance | Monitoring gap alerts/statuses |
| Disabling full integration without impact review | Needless outages | Scoped restrictions, BCP, authority |
| Exceptions lacking owners/expiries | Indefinite residual risk | Approvals, conditions, triggers, retests |
| Signing renewals despite overdue findings | Implicit risk acceptance | Renewal gates and risk decisions |
| Deleting SDK from source = offboarded | Runtime, tokens, stored data linger | Full dependency/access/data cleanup |
| Treating vendor management as security-only | Misses business/data/technical impacts | Cross-functional ownership |
| Composite score masking hard-stop findings | Severe flaws go untreated | Separate critical control decisions |
| Storing all reports publicly | Exposes topology, data, restricted reports | Restricted evidence stores, access logs |
| Flipping "Unknown" to PASS under deadline | False assurance claims | INCONCLUSIVE/NOT_ASSESSED and escalation |

## 32. Vendor monitoring implementation checklist

### 32.1. Inventory and tiering

- [ ] Complete inventory covering known vendors, SaaS integrations, and relevant SDK/CI components?
- [ ] Vendor ID, service/tier, legal entity/relationship, and contract owner clear?
- [ ] Business/technical/security/privacy owners assigned?
- [ ] Data categories, processing purposes, ingress/egress, and retention described?
- [ ] Identities, OAuth scopes, API keys, SSO, support access, and cloud trust boundaries mapped?
- [ ] Fourth parties/subprocessors and common dependencies documented in scope?
- [ ] Inherent-risk tiers aligned with criticality and data sensitivity?
- [ ] Exit/BCP dependencies documented for critical vendors?

### 32.2. Monitoring plan and evidence

- [ ] Every critical requirement has a claim/control/source/method?
- [ ] Vendor-operated, shared, and customer-operated controls distinguished?
- [ ] Cadences + triggers defined for security/availability/privacy shifts?
- [ ] Vendor independent reports verified for entity/service/period/exceptions?
- [ ] CUECs/customer duties inside vendor reports reviewed?
- [ ] Customer configs backed by effective/negative tests where needed?
- [ ] SLAs/status feeds cross-checked against customer transaction outcomes?
- [ ] Evidence freshness, provenance, integrity, completeness, and limitations recorded?
- [ ] Collector health and missing-data states never forced green?
- [ ] Evidence repository enforces access controls, retention, redaction, and auditing?

### 32.3. Security and integrations

- [ ] Credentials scoped and verifiably rotated/revoked?
- [ ] Outbound payloads contain only approved fields and data purposes?
- [ ] TLS hostname/certificate verification active?
- [ ] Webhook authenticity, timestamps, and replay protection tested?
- [ ] Job/tenant/object bindings verified server-side?
- [ ] Timeouts, retries, rate limits, and idempotency match API contracts?
- [ ] Vendor API errors and degraded modes do not needlessly block core business?
- [ ] Vendor SDK/artifact versions/digests linked to releases?
- [ ] Known advisories triaged for real-world affectedness?
- [ ] Subprocessor/data-location changes trigger appropriate privacy reviews?

### 32.4. Findings and governance

- [ ] Security incident notice channels/escalation contacts operational?
- [ ] Contract clauses on incidents/changes/data actively monitored?
- [ ] Findings separate confirmed failures, evidence gaps, and potential risks?
- [ ] Vendor and customer each hold owners for corrective actions?
- [ ] Risk-based priorities/deadlines and retest evidence enforced?
- [ ] Approved exceptions carry expiries and tested compensating controls?
- [ ] Renewal gates evaluate current risk, not just initial approval?
- [ ] Exit procedures verify data return/deletion, keys, access, and dependencies?
- [ ] Scorecards never mask failed critical controls?
- [ ] Re-reviews follow incidents, changes, or failed tests?

## 33. Hands-on exercise and self-review questions

### 33.1. Scenario

An online learning platform relies on three vendors:

- **V-A — Identity Provider:** handles SSO for all learners/teachers across two regions.
- **V-B — Document Processor:** receives grade report data from Spring Boot APIs, sends HMAC callbacks, adds a storage subprocessor.
- **V-C — Analytics SDK:** embedded in the frontend app, capable of collecting usage events.

The assessment team receives hypothetical facts:

1. V-A holds a current security report, yet CUECs require the customer to enable admin MFA and check group provisioning; one application admin account lacks MFA.
2. V-A just announced a signing-key rotation schedule; the app team lacks tests for the new key.
3. V-B sends notice of a new storage subprocessor in an unapproved region.
4. V-B reports 99.95% uptime, yet customer API calls occasionally hit `429` during exams.
5. V-B's webhook currently filters only by source IP, skipping signature verification despite vendor HMAC specs.
6. The V-B worker hits request timeouts, auto-retries, and occasionally generates two PDFs for one job.
7. V-B's SOC 2 report expired; the vendor replies "we remain compliant" without providing a new report.
8. V-C was declared "zero PII", yet the team spots synthetic learner IDs inside staging event payloads.
9. A critical vendor monitoring collector returns 401 for four days; the dashboard still shows "0 alerts".
10. The business owner insists exam submissions stay online if V-B stops processing PDFs.
11. Procurement prepares V-B's renewal while two security findings lack verified closure.
12. No offboarding runbook exists; the vendor retains report copies from older jobs.

### 33.2. Learner tasks

1. Build an inventory for all three vendors covering ownership, service scope, data flows, and identities.
2. Propose risk tiers per vendor justified by BIA/data sensitivity/privileges.
3. Classify each observation as control failure, evidence gap, potential issue, contractual change, or operational problem.
4. Delineate vendor-operated, customer-operated, and shared controls across V-A/V-B/V-C.
5. Assess customer accountability for CUEC MFA and group provisioning.
6. Design negative tests verifying JWT/SSO signing-key rotation without disabling verification.
7. Draft a monitoring plan for V-B containing at least six claims, evidence sources, cadences/triggers, and owners.
8. Propose a privacy reassessment flow for V-B's subprocessor/location change.
9. Design HMAC callback tests: valid, invalid, stale timestamp, replay, unknown job, cross-tenant job.
10. Explain why IP filtering alone cannot replace webhook authenticity controls.
11. Propose idempotency/reconciliation mechanisms for timeouts and duplicate PDFs.
12. Analyze `429`: what must vendor quotas, customer retry storms, business SLOs, and BCP examine?
13. Evaluate why V-B's `99.95% uptime` fails to prove export workflows work.
14. Describe how to verify what data V-C actually sends and apply data minimization adjustments.
15. Design a monitoring alert for the 401 collector distinguishing "zero events" from missing data.
16. Explain why an expired SOC 2 report and vendor self-statement fail to substantiate reviewable claims.
17. Propose a scorecard preventing averages from masking webhook signature failures.
18. Draft a finding YAML and acceptance/retest criteria for V-B's webhook.
19. Propose a pre-renewal decision (continue/restrict/exception/suspend/exit) naming risk owners and evidence.
20. Build a BCP keeping exams/submissions live when the PDF vendor goes down.
21. Design an offboarding checklist covering report data, webhooks, OAuth/keys, SDK/CI, and storage.
22. Write a properly scoped assurance claim for V-B post-testing.
23. Construct a mini tabletop with at least three injects: vendor incident, subprocessor change, and unresponsive support contact.
24. Propose two KRIs exposing a "false green" monitoring program.

### 33.3. Self-assessment hints

A strong solution identifies that **missing customer MFA is a customer gap even when the IdP holds reports**, missing webhook HMAC is a customer integration failure if authenticated callbacks are required, subprocessor shifts require data/contract review, and a 401 collector is an **evidence coverage gap**, not "0 incidents". PDF exports need timeouts/idempotency/degraded modes preserving exam submissions. Renewals must never auto-approve while critical findings remain unverified or residual risks unaccepted.

### 33.4. Self-review questions

1. How does vendor monitoring differ from pre-contract due diligence?
2. Why doesn't a vendor SOC 2 report prove customer webhooks are secure?
3. What is a CUEC and what must the customer do with it?
4. How does inherent risk differ from residual risk when a vendor deploys many controls?
5. Which fields are essential in a vendor inventory?
6. Why must you hunt for shadow SaaS and developer-created API keys?
7. How does fourth-party risk differ from direct vendor risk?
8. How can concentration risk exist even when using multiple distinct vendors?
9. What components must a monitoring plan contain besides cadence?
10. What causes an evidence report to become stale or suffer scope mismatch?
11. Why does a high posture score fail to prove effective vendor controls?
12. What steps make up affectedness triage for a vendor advisory?
13. Why must you never pentest a vendor without authorization?
14. How should OAuth scopes and JWT/session lifecycles be verified?
15. Why is data minimization a customer control?
16. Which roles should review a subprocessor change?
17. How does a vendor status page differ from synthetic customer transactions?
18. When a vendor API times out, why can't you assume the request went unprocessed?
19. What factors beyond signature bytes matter in a sound HMAC webhook check?
20. Why does callback deduplication require atomic state across multiple replicas?
21. Does a vendor notice saying "incident resolved" close the customer incident?
22. How must supplier management integrate with BCP and incident response?
23. How do SaaS vendors differ from SDK vendors in monitoring and version management?
24. When does `EVIDENCE_GAP` differ from `CONFIRMED_CONTROL_FAILURE`?
25. Besides owner, approval, and expiry, what else does a valid exception require?
26. What information must renewal reviews inspect?
27. What belongs in exit evidence beyond "contract canceled"?
28. When can a vendor scorecard create false assurance?
29. What evidence is needed to close a webhook replay finding?
30. How do you prove a monitoring program keeps working when vendors alter services/APIs?

## 34. Key takeaways and guiding references

### 34.1. Key points

- **Vendor monitoring is a full-lifecycle activity** spanning onboarding, operations, change/incident response, renewal, and exit—never a one-off questionnaire marked APPROVED.
- Start with a **complete inventory, owners, data/access flows, criticality, dependencies, and subprocessor maps**; unmapped integrations cannot be monitored.
- Scale intensity to **inherent risk, business criticality, data, privileges, concentration, and exit difficulty**. Not every vendor needs the same checklist.
- Distinguish **vendor-operated, shared, and customer-operated controls**. SOC/ISO reports carry scopes/periods and never replace customer API/authz/integration testing.
- **Good evidence must be relevant, provenance-backed, fresh, scoped, integral, reproducible, and honest about limitations.** A certificate URL or self-attestation rarely suffices.
- Monitoring combines **vendor notices, relevant assurance reports, customer API/telemetry observations, security advisories, contract triggers, and technical checks**.
- **"0 alerts", "status green", or "report exists" does not equal zero risk**, particularly when collectors fail, reports go stale, or services sit out of scope.
- For APIs/webhooks, verify **data minimization, scoped credentials, TLS, HMAC/signatures, timestamps, anti-replay, tenant/job bindings, retries, and idempotency**, not just HTTP status codes.
- Vendor incidents/major changes demand **affectedness, impact, owners, escalation, mitigation, risk decisions, and retesting**; vendor "fixed" claims never auto-close customer findings.
- **Critical vendors require BCP/exit readiness** and fourth-party/concentration reviews. Termination/replacement must settle data, access, dependencies, and deletion proof per agreement.
- Continuous third-party assurance demands scoped **claim–evidence–decision** chains, corrective actions, and post-change re-verification.

### 34.2. References

- **NIST SP 800-161 Rev. 1 — Cybersecurity Supply Chain Risk Management Practices for Systems and Organizations:** systematizes supply-chain and third-party risk governance.
- **NIST Cybersecurity Framework (CSF) 2.0:** risk governance, supply chain risk management, Identify, Protect, Detect, Respond, and Recover.
- **NIST SP 800-53 and SP 800-53A:** security/privacy controls and examine, interview, test methods for assurance.
- **NIST SP 800-37 — Risk Management Framework:** organizational context, controls, assessments, and continuous monitoring.
- **NIST SP 800-137 — Information Security Continuous Monitoring:** selecting metrics, continuous oversight, assessment, and improvement.
- **ISO/IEC 27001, ISO/IEC 27002:** ISMS and controls, including supplier relationship governance per applicable editions.
- **ISO/IEC 27036 series — Information security for supplier relationships:** security governance guidance between buyers and suppliers.
- **ISO/IEC 27017 and ISO/IEC 27018:** cloud control guidance and cloud PII protection where scope applies.
- **ISO 22301:** business continuity management systems and continuity requirements.
- **AICPA SOC 2 / Trust Services Criteria guidance:** interpreting report scope, periods, exceptions, complementary user entity controls, and subservice organizations.
- **Cloud Security Alliance Cloud Controls Matrix (CCM) and CAIQ:** cloud assurance and shared supplier/cloud responsibilities reference.
- **OWASP API Security Top 10 and ASVS:** verifying API authentication, authorization, data protection, and application security.
- **OWASP Cheat Sheet Series — REST Security, Input Validation, Logging, and SSRF Prevention:** principles for APIs/webhooks; exact signature, timestamp, and replay rules must follow each live vendor's official spec.
- **CISA Known Exploited Vulnerabilities Catalog, NVD/CVE, and vendor security advisories:** threat/affectedness triage; does not replace service-specific exploitability evidence.
- **Cloud provider Shared Responsibility / Service Health documentation:** checking services/accounts/regions, inherited controls, and customer configs.
- **Organization-approved contracts, DPAs, SLAs, policies, and runbooks:** authoritative bindings for notification, retention, audit rights, remediation, and exit.

These references provide orientation and must be matched against exact versions, jurisdictions, contracts, and vendor types. **A credible vendor monitoring program knows not merely which vendor once earned a certificate, but exactly which risks and controls are actively monitored, which evidence remains valid, what remains unverified, who makes decisions, and which measures have been proven to reduce risk.**
