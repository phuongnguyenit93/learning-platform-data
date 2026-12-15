# Security SLA

A document management SaaS platform uses an external identity provider (IdP), cloud object storage, and a third-party file conversion service. The contract states that the vendor "commits to high security", provides "24/7 support", and "maintains 99.9% uptime". One day, the file conversion vendor detects a suspected leak of a customer integration's access token. The SaaS incident response team needs to know **how fast the vendor must notify, from which timestamp the clock starts, what minimum content is required, whom to contact, when tokens must be locked or processing halted, when remediation evidence arrives, and what happens if deadlines are missed**.

Phrases like "high security" and "24/7 support" are insufficient to make operational decisions. A **Security SLA (Security Service Level Agreement)** turns security expectations for third parties into **commitments with clearly defined scope, service levels, measurement clocks, evidence sources, accountability, exceptions, and deviation-handling mechanisms**.

In the **Third-party assurance** chapter of the **SECURITY_SECURITY_ASSURANCE** module, a Security SLA is not merely a procurement clause: it is part of the chain **risk → security requirement → contract/control obligation → operational evidence → testing/monitoring → finding → remediation/risk acceptance → assurance decision**. An organization cannot declare "the vendor is secure" simply because the contract contains the word *security*; it must substantiate that each risk-relevant commitment is executed and verified within the applicable scope.

> **Core principle:** An effective Security SLA must explicitly answer **who commits to do what, for which assets and services, under which conditions, measured by which clock and data source, reported to whom, proven by which evidence, and with what consequences or escalation paths when unmet**.

## 1. What is a Security SLA and what problem does it solve?

A **Security SLA** is a set of measurable security service levels or obligations agreed between the service consumer and provider, typically housed in the main contract, security addendum, or incorporated reference documents. Scope may include incident notification windows, event response, vulnerability remediation, audit evidence delivery, access controls, backup/recovery, investigative cooperation, and handling security changes.

Not every security clause reduces cleanly to a percentage. For instance, "must not sell customer data" is a **behavioral obligation/prohibition**, not a metric where 99% compliance suffices. A strong agreement typically combines:

- **Security requirements:** mandatory states or behaviors.
- **Service-level commitments:** deadlines, service levels, availability, or measurement cycles.
- **Evidence/reporting obligations:** how execution is proven.
- **Governance/escalation:** who evaluates, responds to deviations, and approves exceptions.
- **Contractual remedies:** actions when commitments are unmet under the contract and applicable law.

### 1.1. Why not rely solely on an uptime SLA?

Uptime primarily describes **service availability under specific definitions and exclusions**. It does not answer:

1. Has the vendor logged access to sensitive data?
2. When will an actively exploited vulnerability be contained?
3. Is a security contact reachable outside business hours?
4. Are vendor employee privileges revoked upon departure?
5. Will the vendor notify customers if a subprocessor is compromised?
6. Can the customer obtain sufficient forensic evidence or audit logs to investigate?
7. Is data securely deleted/exported upon contract termination?
8. Can backups actually restore to meet required RPO/RTO?

A service can achieve **99.99% uptime** while still leaking data due to overly permissive cloud rights or delayed incident notice.

### 1.2. A Security SLA does not replace the full contract

An SLA is the measurable/monitorable portion of a broader legal and operational structure. It must connect to obligations around data protection, confidentiality, intellectual property, audit rights, incident cooperation, liability, limitation of liability, dispute resolution, termination, and service transition. Specific applicability, enforceability, and timelines must be determined by legal/compliance teams according to the contract, laws, and relevant jurisdictions; **there is no universal fixed SLA timeframe mandated for every vendor**.

## 2. Distinguishing SLA, SLO, SLI, OLA, and related terms

| Term | Brief definition | Example in third-party security | Points to watch |
| --- | --- | --- | --- |
| **SLA** | Service-level commitment agreed between parties | "Notify designated contact within X hours after awareness of a qualifying event" | Must specify scope, triggers, measurement, and enforceability |
| **SLI** | Indicator/metric measuring actual behavior | Elapsed time from vendor awareness to customer notification | Requires trustworthy timestamp sources |
| **SLO** | Target goal for an SLI | "100% of Category A incidents notified within X hours" | Internal SLOs are not automatically binding contract terms |
| **OLA** | Operational agreement among internal teams | SOC ↔ legal ↔ account owner coordinate notice intake | Must support external SLA timelines |
| **Underpinning contract** | Subcontractor commitments supporting the service | Subprocessor must supply logs/investigation fast enough for prime vendor to meet notice deadlines | Missing subcontracts can break end-to-end SLAs |
| **MSA / Master Agreement** | Framework contract governing the service relationship | Liability, termination rights, dispute mechanisms | Typically holds foundational legal clauses |
| **DPA / Data Processing Agreement** | Agreement governing personal data processing where applicable | Data roles, subprocessors, incidents, data deletion/return | Cannot be replaced by an uptime SLA |
| **Security addendum** | Schedule detailing security controls and obligations | Encryption, IAM, audits, pentesting, change notices | Portions may be measured via SLAs |
| **RTO/RPO** | Recovery time objective / recovery point objective | Vendor DR evidence must meet customer recovery needs | Requires defining real recovery capability |

Example: a provider sets an internal SLO of 30 minutes to acknowledge tickets, while the contract commits only to 2-hour acknowledgment. **Do not assume internal targets are legally enforceable like contract clauses.** Conversely, the customer team may need a 15-minute internal OLA to triage notices to meet its own reporting duties, even when the vendor SLA is 2 hours.

### 2.1. Security requirements and SLAs can coexist

**Requirement:** "The vendor must not store customer plaintext private keys."

**Measurable/verifiable commitment:** "The vendor provides key-management review results, access policies, and key-rotation evidence on the agreed schedule; any detected exception must be reported via the escalation process."

Do not write "99% of private keys remain unexposed" as if a 1% breach budget were acceptable. Certain controls are **absolute mandatory conditions**, unsuitable for error budgets.

## 3. Risk- and criticality-driven SLAs, not one template for all

Before negotiating, build a **third-party inventory**: who supplies which component, what data/privileges they hold, which business services they impact, and what shared-responsibility model applies.

### 3.1. Risk classification dimensions

- **Data classification:** public, internal, personal, confidential, regulated.
- **Access privilege:** does the vendor hold cloud admin, CI/CD, production database, keys, or only a restricted API?
- **Business dependency:** if the vendor halts, which business capabilities stop?
- **Exposure:** Internet-facing or private service; does it process untrusted input?
- **Multi-tenancy:** does data from multiple tenants coexist on one service or boundary?
- **Concentration risk:** is the same provider used across multiple critical systems?
- **Subprocessor chain:** which fourth parties process data or manage infrastructure?
- **Exit feasibility:** can you switch services, export data, and revoke credentials?
- **Incident impact:** potential impact on confidentiality, integrity, and availability.
- **Assurance visibility:** do you hold audit rights, log access, evidence, and verification rights, or only assertions?

Vendor tiering may use `critical/high/medium/low`, grounded in organizational policy. A low-contract-value supplier can still be **critical** if it holds credentials or processes sensitive data for many customers.

### 3.2. Illustrative third-party matrix for a SaaS

| Vendor | Role | Critical dependency | Security SLA focus areas |
| --- | --- | --- | --- |
| External IdP | Authentication and federation | Very high | Identity incident notice, revocation, audit export, continuity |
| Object storage | Stores documents and export files | Very high | Data access, IAM duties, deletion/retention, availability/DR |
| File conversion API | Processes customer files | High | Data isolation, temporary retention, incident notice, deletion, secure processing |
| Email delivery | Sends notifications | Medium or high depending on service | Abuse detection, access, data privacy, incident response |
| Logging/SIEM vendor | Stores security telemetry | High | Data confidentiality, query/retention, log loss notice, evidence access |
| Managed CI/CD service | Builds, signs, and deploys artifacts | Very high | Credential protection, supply chain, pipeline incidents, audits |
| Support portal | Handles customer tickets | Depends on data exposure | Access logging, PII retention, support impersonation, export/delete |

The table is illustrative; privilege scopes and SLA targets must derive from actual architecture rather than generic service categories.

### 3.3. Internal requirements established before questioning vendors

A sound requirement must state:
1. **Risk to manage.**
2. **In-scope assets and data flows.**
3. **Security property to achieve.**
4. **Event or state providing the measurement basis.**
5. **Required evidence and frequency/triggers.**
6. **Severity if the vendor fails to meet it.**
7. **Compensating controls and transition plans if currently unmet.**

## 4. Shared responsibility and "handoff points" between two organizations

A strong SLA cannot fix unclear ownership. Distinguish **provider-operated controls**, **customer-configured controls**, **shared controls**, and **inherited controls**.

### 4.1. Shared responsibility matrix

| Control | Vendor responsibility | Customer responsibility | Handoff point / evidence |
| --- | --- | --- | --- |
| Managed IdP | Operates auth service, emits events per features | Role mapping, MFA policy, account lifecycle | Audit events, config exports, notices |
| Managed storage | Infrastructure/durability per commitment | Bucket policies, classification, access grants, key choice | Provider report + effective config + tests |
| File conversion API | Protects processing environment, deletes data per agreement | Avoids sending unauthorized data, scopes tokens, picks region | Processing records, deletion attestations |
| SaaS logging | Stores/collects logs per plan and policy | Enables sources, defines events and retention | Test events, archive/query evidence |
| Managed CI/CD | Protects runner infrastructure per service | Manages workflows, token scopes, branch protection | Job audits, artifact provenance, incident notices |
| DR/recovery | Recovers vendor-managed infrastructure | Tests end-to-end business flows and dependencies | Vendor DR report + customer restore drills |

A vendor holding an audit report does not prove **the customer configured bucket policies correctly**. Conversely, where customers cannot directly inspect internal vendor hosts, they require **inherited control evidence** with clear scope, timeframe, and limitations.

### 4.2. RACI for a vendor incident

Suppose the vendor detects unauthorized access:
- **Vendor security/on-call:** verifies, contains within vendor control, preserves evidence, sends notification.
- **Vendor account/service owner:** ensures customer receives notice via the right channel, coordinates technical follow-up.
- **Customer security/SOC:** receives notice, triages impact on customer systems, executes customer-side containment.
- **Customer privacy/legal:** determines data-handling/notification duties under applicable context.
- **Customer service owner/SRE:** evaluates failover, disables integrations, rotates credentials.
- **Risk owner/assurance:** decides residual risk acceptance and vendor assessment conclusions.
- **Subprocessor:** supplies investigative details and evidence per commitments with the prime vendor.

Define **24/7 contact coverage**, secondary channels, sender authentication, and escalation paths. "Emailing the account manager" does not guarantee handling a critical weekend incident.

## 5. Writing "measurable" and verifiable commitments

Clauses like "the vendor resolves security issues quickly" are usually insufficient for assurance because they lack triggers or pass criteria.

### 5.1. Structure of an SLA item

Each SLA item should describe:

| Field | Question to answer |
| --- | --- |
| **ID/version** | Which commitment and effective version? |
| **Service/scope** | Which API, account, region, data, and subprocessors? |
| **Obligation/control** | Exact action or state the vendor must achieve? |
| **Trigger** | When does measurement begin? |
| **Severity/tier** | How are incidents/vulnerabilities classified? |
| **Clock** | 24x7 or business hours? Timezone? When can it pause? |
| **Threshold/target** | Maximum deadline or target compliance rate? |
| **Completion** | Which event stops the clock? |
| **Data source** | Ticket, audit API, alert—whose timestamps govern? |
| **Evidence** | Logs, notices, reports, change records, and retention? |
| **Owner/contacts** | Who executes, receives, and approves? |
| **Exclusions/dependencies** | What genuinely does not count and who proves it? |
| **Review/remedy** | Reporting, disputes, breach escalation, and remediation? |

### 5.2. Vague vs. clearer phrasing

| Vague commitment | Clearer negotiation phrasing |
| --- | --- |
| "Notify quickly on incidents" | "Notify designated security contacts within X hours 24x7 from defined awareness; provide supplemental updates as new facts emerge." |
| "Patch critical flaws promptly" | "Critical severity per agreed criteria must be contained/mitigated within X; verified remediation within Y or governed by an authorized exception." |
| "Provide logs upon request" | "Within X hours of a valid request, deliver logs of the described types/retention over a secure channel, stating coverage limits." |
| "Ensure data security" | "Implement controls in the security schedule; supply scoped, dated evidence/attestations and notify of materially adverse changes." |
| "Maintain a DR plan" | "Execute restore exercises per agreed scope/cadence, sharing measured recovery metrics, findings, and remediation plans." |
| "24/7 Support" | "24x7 incident intake channel with defined acknowledgment deadlines per severity—distinct from fix deadlines." |

Variables `X` and `Y` are **negotiation placeholders**, not legal numbers or universal standards.

### 5.3. Never conflate acknowledge, respond, contain, and resolve

- **Acknowledgment:** vendor confirms receipt and assigns an owner.
- **Triage:** preliminary review determining severity/scope and response path.
- **Initial response:** initial facts and action plan.
- **Containment:** active measures in force to limit/block impact paths.
- **Mitigation:** reduces exploitability or impact without necessarily fixing the root cause.
- **Remediation:** deploys fix/eliminates root cause.
- **Verified remediation:** confirmed via testing/evidence in defined scope.
- **Closure:** ticket closed per agreed rules.

If an SLA commits only to "respond within 1 hour", that **cannot be interpreted as fixing the vulnerability within 1 hour**.

## 6. Security incident notification and response coordination SLAs

Incident notification is among the most critical clauses when vendors hold access to sensitive data, systems, or credentials.

### 6.1. Defining notifiable conditions

Agree on event classes such as:
- Confirmed compromise affecting data or availability.
- Credibly suspected security incident potentially affecting customers.
- Unauthorized access, credential compromise, or secret exposure.
- Exfiltration or suspected exposure of sensitive data.
- Ransomware, destructive activity, or audit/backup tampering.
- Fourth-party/subprocessor compromise affecting service scope.
- Loss of security logging or detection coverage over critical windows.
- Security misconfigurations creating material exposure.
- Incidents impacting RPO/RTO commitments or customer compliance duties.

Organizations should set **specific triggers per class**, avoiding clauses requiring vendor notice only after "conclusive proof of breach" amid lengthy forensics. At the same time, noisy scans or benign false positives should not flood critical notifications.

### 6.2. Notification clock start points

Possible starting points differ:

- Event occurs.
- Vendor receives first monitoring signal.
- Vendor on-call reviews and confirms.
- Vendor has a reasonable basis to recognize an in-scope event.
- Impact or data breach is confirmed.
- Customer submits an incident report to the vendor.

**The starting point must be stated in the SLA**, e.g., how `vendor awareness` is defined and timestamped. Starting the clock only upon vendor "formal confirmation" can introduce long hidden delays invisible to customers.

### 6.3. Initial notification content

A preliminary notice should share what is **known at dispatch**, without demanding speculation:
1. Incident/event ID and detection/awareness timestamps.
2. Potentially affected services, assets/regions, or data categories.
3. Observed behavior/symptoms and current confidence.
4. Containment/mitigation actions already executed.
5. Urgent risks to credentials, data flows, or service availability.
6. Immediate actions recommended for the customer if needed.
7. Point of contact and 24x7 escalation channel.
8. Time of next scheduled update.
9. Outstanding unknowns and planned investigation steps.

Do not delay initial notice waiting for a finalized RCA report. Subsequent updates can add impact details, timelines, technical indicators, data scope, and remediation evidence per contractual/legal rules.

### 6.4. Protecting notice authenticity

Attackers may spoof "security incident" emails to trick recipients into clicking links or yielding credentials. Pre-agree on authenticated channels, contact directories, fallback channels if portals fail, and callback verification for high-impact requests like rotating keys or rerouting traffic.

### 6.5. Vendor notice differs from regulatory notice

A vendor-to-customer notice SLA does not automatically satisfy the customer's duties to notify regulators, data subjects, or partners. Those obligations depend on law, controller/processor roles, contracts, and incident nature. Legal/privacy teams must build **internal timelines meeting actual obligations**, rather than assuming vendor SLAs leave sufficient time.

## 7. Vulnerability, patching, and exposure SLAs

A vendor may manage multiple vulnerability classes: service code, dependencies, container images, VMs, managed platforms, API misconfigurations, or third-party components. SLAs must separate **time to acknowledge**, **time to mitigate**, and **time to verified fix**.

### 7.1. Contextual severity classification

Do not rely on CVSS scores alone for every deadline. Consider:
- Active in-the-wild exploitation or relevant threat intelligence?
- Internet/external exposure and prerequisites?
- Data types, privileges, and business impact?
- Active exploits or indicators of compromise?
- Effective, tested compensating controls?
- Asset criticality and blast radius?
- Which party controls remediation?
- Which service version/configuration is actually affected?

Reference shared criteria (CVSS, CWE, KEV where appropriate), yet establish clear classification rules with dispute/adjustment rights backed by evidence—preventing a vendor from unilaterally downgrading severity to evade deadlines.

### 7.2. Illustrative matrix (not a universal standard)

| Severity / scenario | Acknowledge | Containment/mitigation | Verified remediation | Notes |
| --- | --- | --- | --- | --- |
| Critical, active exploitation | 1 hour 24x7 | 4 hours | Per negotiated deadline or emergency exception | May require immediate isolation/feature disable |
| High, exploitable exposed service | 4 hours 24x7 | 24 hours | 7 days | Requires retest/compensating controls |
| Medium, limited exposure | 1 business day | Per risk review | 30 days | Adjust per architecture |
| Low, low impact | 3 business days | Per risk review | Approved release cycle | Still requires owner and deadline |

**All numbers in this table are hypothetical values for learning SLA structure**, not universal advice or legal mandates. Organizations must calibrate to risk, contracts, regulations, and practical capability; for zero-days, credible containment may precede official patches.

### 7.3. Remediation states to distinguish

| Status | Meaning |
| --- | --- |
| `REPORTED` | Issue submitted and logged |
| `ACKNOWLEDGED` | Accountable recipient assigned |
| `TRIAGED` | Impact and affected versions/assets determined |
| `CONTAINED` | Impact path constrained per evidence |
| `MITIGATED` | Risk reduced via compensating controls; root flaw may persist |
| `PATCHED/DEPLOYED` | Fix deployed in the stated scope |
| `VERIFIED_FIXED` | Tests/runtime prove the flaw mechanism no longer exists in scope |
| `EXCEPTION_APPROVED` | Authorized time-bound risk acceptance; **not** fixed |
| `INCOMPLETE/UNKNOWN` | Missing required data or verification tests |

### 7.4. Vendor advisories and customer impact

A vendor may publish a flaw advisory, yet the customer needs to know **which environments, endpoints, and data** are affected to respond. Contracts should specify affected-service notices, mitigations, schedules, and verified-fix evidence without forcing vendors to leak harmful exploit details or other customers' secrets.

## 8. Identity, access, and secret-control SLAs

For vendors accessing customer systems, security SLAs/obligations typically address:

- Provisioning access only to authorized individuals, roles, and purposes.
- Periodic access reviews and least privilege.
- MFA or strong authentication matched to risk tier.
- Deadlines to revoke access when vendor staff change roles or depart.
- Emergency (*break-glass*) access workflows, logging, and post-use reviews.
- Prohibitions on shared accounts, hard-coded keys, and long-lived credentials.
- Key/secret rotation and incident-driven revocation.
- Auditing privileged access or support impersonation.
- Subprocessor access to production/customer data.
- Notification upon excessive permissions, exposed credentials, or access-control failures.

### 8.1. Example offboarding commitment

Instead of "vendor revokes departing employee access promptly", specify:
- Triggering event: employment termination, role change, revocation request.
- Systems: portal, API, cloud IAM, VPN, support impersonation, machine tokens.
- Deadline: measured from HR/owner notice or valid request.
- Evidence: offboarding ticket, IAM audit, effective access test.
- Exceptions: service identities supporting live operations requiring rollover plans.
- Accountability: who signals, who executes, who verifies.

Do not treat "web account disabled" as proof that all API tokens, SSH keys, or federated sessions are revoked.

### 8.2. Customer-owned credentials in vendor integrations

Where a vendor handles customer-issued tokens, clarify rotation/revocation rights, compromise detection, token scopes, expirations, and notification timing. Never paste live tokens into tickets, support logs, or SLA evidence; use credential references or test tokens when verifying.

## 9. Audit log, forensic evidence, and control-verification SLAs

A Security SLA cannot be monitored without **observability**.

### 9.1. Useful evidence clauses

- Audit event types generated per service/plan.
- Hot/archive retention and secure export capability.
- Log delivery SLAs upon valid incidents/requests.
- Customer query rights and mechanisms.
- Time synchronization, timezones, and correlation IDs if supported.
- Fields included/excluded in provider logs, sampling, and exclusions.
- Notifications for logging config changes, log loss, or ingestion outages.
- Integrity controls and protections against unauthorized edits/deletions.
- Limitations protecting other customers' data or sensitive vendor details.
- Suitable alternative evidence when raw logs cannot be handed over.

### 9.2. "Logs exist" does not mean auditability is met

A vendor may log API calls while omitting admin actions, data reads, or customer-specific actors. Verify **source → collector → archive → query**, latency, coverage, retention, and access rights. Authorized canary tests can prove events generate and export per contract.

### 9.3. Investigative support and chain of custody

Contracts may require obligations to:
- preserve evidence upon a valid preservation request;
- maintain available forensic/IR points of contact;
- supply timelines, event references, and impact scope;
- describe evidence integrity, collector identity, and collection timestamps;
- issue updates if additional affected assets/tenants surface;
- support investigations or reviews under approved terms.

**Do not assume the vendor must hand over raw memory images or all internal logs.** Request rights, security limits, legal constraints, third-party confidentiality, and costs must be explicitly agreed. If the vendor cannot supply necessary evidence, record an **assurance limitation** rather than quietly assuming no event occurred.

## 10. Data, privacy, and contract-termination SLAs

Security SLAs for data-processing vendors must align with data classification, storage/processing locations, data types, retention, deletion, access safeguards, and subprocessor duties.

### 10.1. Key contractual questions

1. Which data does the vendor collect and for what purpose?
2. Do data residency, cross-border transfer, or regional limits apply?
3. Which subprocessors exist and what data do they hold?
4. Is customer data used for model training/analytics beyond agreed purposes?
5. Which controls protect data in transit and at rest?
6. Are customer-managed keys or BYOK supported where needed?
7. Do logs, crash dumps, or support tickets capture customer data?
8. What are deletion timelines for primary copies, caches, backups, and subprocessors?
9. Do termination return/export workflows specify formats and integrity checks?
10. Are deletion proofs/attestations, scopes, and mandatory retention exceptions defined?
11. Who supports data-subject requests and within what deadlines where applicable?
12. During security incidents, how is impact assessment supported?

### 10.2. Data deletion is a verifiable behavior

For example, "immediate deletion" can conflict with backup retention, legal holds, and disaster-recovery policies. Distinguish:
- halting processing / disabling access;
- deleting active data;
- clearing caches/temporary objects;
- purging replicas per policy;
- backup expiration/deletion schedules;
- exceptions mandated by applicable law/obligations;
- deletion evidence within verifiable scope.

An API response saying "deleted" does not prove every copy, subprocessor store, and backup is purged without aligned commitments and evidence.

### 10.3. Multi-tenant assurance

For multi-tenant services, require controls isolating permissions, data, keys, logs, and support access per the threat model. **Tenant A's audit records must never be disclosed to Tenant B** merely to prove an SLA; vendors may supply aggregated reports, redacted logs, or independent auditor attestations.

## 11. Availability, DR, backup, and cyber-recovery SLAs

Availability is often listed first in service contracts; security assurance must go beyond uptime.

### 11.1. Defining uptime

An uptime SLA must specify:
- Measured endpoints/business functions.
- In-scope regions/tenants/plans.
- Measurement window: calendar month, rolling window, 24x7 hours.
- Failure criteria: HTTP timeouts, request errors, latency thresholds, or total outage.
- Sampling and probe locations.
- Planned maintenance, exclusions, and notice rules.
- Failures caused by customer configuration or contractual force majeure.
- Independent verification/dispute processes when parties' telemetry disagrees.

**"99.9% availability" does not automatically equal 99.9% of end-to-end business capability.** An API health endpoint may return green while exports or authentication are broken.

### 11.2. Vendor RTO/RPO vs. customer business recovery

A vendor may commit to recovering its infrastructure within RTO X and RPO Y, yet the customer also relies on IdPs, DNS, networks, keys, custom app configs, and links to other vendors. **End-to-end customer RTO can exceed provider RTO.** Map dependencies and test at the business-process level.

### 11.3. DR evidence to request

- BIA/recovery scope for the relevant service.
- Backup types, retention, recovery-point semantics.
- Latest restore/DR exercise report and date.
- Measured RPO/RTO results per scenario.
- Findings, deviations, residual risks, and remediation status.
- Protections safeguarding backups against unauthorized deletion/modification/ransomware.
- DR-region capability and capacity constraints.
- Dependencies on KMS/IAM/networking/logging and data residency.
- Customer support channels during failover/failback.
- Notification mechanisms when the vendor materially alters DR capability.

A PDF stating "DR drill completed" without scope, service checks, and findings **does not prove all scenarios are protected**.

## 12. Supply-chain and subcontractor SLAs

Third parties may rely on fourth parties. A file conversion operator may engage cloud hosting, OCR engines, malware scanners, and helpdesk vendors; this chain affects security obligations.

### 12.1. Items to examine

- Subprocessor list/categories and material changes.
- Advance notice or objection rights per applicable contract.
- Vendor flow-down duties to subprocessors covering data protection, incident notice, evidence, and exit.
- Vendor assessment process for critical suppliers.
- Software supply-chain evidence: secure builds, dependency management, artifact provenance, vulnerability disclosure where applicable.
- Management of updates, planned downtime, and breaking security changes.
- Fallback options if a critical subprocessor fails to perform.
- Delivery deadlines when incidents originate at a subprocessor.
- Inspection/attestation rights and data-sharing boundaries.

### 12.2. Do not let the contract chain break incident deadlines

If a vendor promises notice within X hours of awareness, yet its subprocessor only notifies the vendor after X+Y hours, the vendor's promise becomes hard to meet. **Align underpinning contracts** with end-to-end targets and define the vendor's coordination duties within agreed scope.

### 12.3. Audit reports are not absolute guarantees

Certifications, audit reports, or pentest summaries help evaluate controls, provided you check:
- which legal entity and service were assessed;
- regions, environments, and customer responsibilities;
- standards/scope/methodology;
- examination period and issuance date;
- exceptions, findings, and remediation;
- excluded systems/subprocessors;
- material changes since the report;
- handling rules for confidential report content.

**SOC 2 reports, ISO/IEC 27001 certificates, CSA CAIQ, or pentest reports do not replace specific SLAs or runtime evidence of customer configurations.** Never claim "certified = zero vulnerabilities".

## 13. Security and configuration change SLAs

A vendor may modify IP ranges, TLS policies, API scopes, log retention, data regions, encryption implementations, or identity integrations. Such changes can introduce risk even while the service stays online.

### 13.1. Security-relevant changes

Define changes requiring appropriate notice/approval:
- Altering processed data types or processing purposes.
- Adding or replacing subprocessors with data access.
- Shifting data residency/regions/hosting topology.
- Reducing audit logging, retention, or evidence access.
- Altering encryption/KMS/trust roots in customer-impacting ways.
- Changing MFA/SSO/IAM integrations or API permission models.
- Modifying network/egress IP allowlisting and security endpoints.
- Breaking API contracts needed to enforce authorization.
- Deprecating security-critical versions or capabilities.
- Altering DR/recovery options or critical service dependencies.

### 13.2. Notification ≠ customer approval for every change

Multi-tenant services cannot seek individual customer approval for every security patch. Contracts must distinguish **emergency fixes**, **planned material changes**, and **backward-compatible changes**. The goal is reducing surprise risk, giving test windows, and establishing escalation paths when changes impact security requirements.

### 13.3. Testing change controls

If a vendor rotates TLS trust roots or API token formats, customers may need integration testing and config updates. A change-notification SLA holds value only when customers receive exact effective dates, affected service versions, migration guides, and regression contacts.

## 14. Security support, triage, and escalation

"24/7 support" must clarify whether it means **24/7 intake**, **24/7 security engineers**, or **24/7 critical incident handling**.

### 14.1. Milestones to measure

| Milestone | Applicable definition |
| --- | --- |
| `received_at` | Ticket received by support system |
| `acknowledged_at` | Vendor confirms receipt and assigns owner |
| `triaged_at` | Severity, initial hypothesis, and plan established |
| `customer_updated_at` | Customer receives status update |
| `containment_effective_at` | Measures halting impact take effect |
| `remediation_deployed_at` | Fix deployed in stated scope |
| `verified_fixed_at` | Fix verified via tests/evidence |
| `closed_at` | Ticket closed per rules |
| `reopened_at` | Fix found ineffective or issue recurs |

Never treat `closed_at` as proof of `verified_fixed_at` if the vendor closed the ticket citing "customer unresponsive" or "unable to reproduce".

### 14.2. Escalation ladder

Example:
1. On-call support receives event, auto-generates ticket ID and acknowledgment.
2. If threshold exceeded, escalates to security duty manager.
3. For critical incidents, establishes a bridge between vendor security and customer SOC.
4. If containment fails, triggers customer mitigation / disables integration.
5. If evidence is missing or obligations fail, escalates to vendor governance/risk/legal per agreement.
6. Evaluates contractual remedies, exit, or alternate services if risk is unacceptable.

Test this channel prior to real incidents; an email list in an old contract may no longer be monitored.

## 15. Designing a Security SLA matrix for critical vendors

The matrix below is a **structural example**, not mandatory timeframes. Replace X/Y with risk-approved targets.

| Control ID | Commitment | Trigger / completion milestone | Evidence | Customer owner |
| --- | --- | --- | --- | --- |
| `TP-SLA-01` | Intake and acknowledge critical security incidents | Report received → acknowledged within X hours 24x7 | Ticket timestamps and contact tests | SOC |
| `TP-SLA-02` | Vendor notification on in-scope incidents | Defined awareness → notice within Y hours 24x7 | Initial notice and audit trail | IR/privacy |
| `TP-SLA-03` | Ongoing incident updates | Initial notice → updates every Z hours or on material change | Timestamped update logs | IR |
| `TP-SLA-04` | Contain actively exploited vulnerabilities | Qualifying severity/exploit → effective containment | Config/effective-state/test evidence | Security engineering |
| `TP-SLA-05` | Remediate impacting vulnerabilities | Triage → verified remediation by severity | Advisories, changes, verification | AppSec/Vendor owner |
| `TP-SLA-06` | Export audit evidence | Valid request → scoped evidence within X | Log archive refs/transfer receipts | SOC/audit |
| `TP-SLA-07` | Review privileged access | Review milestone or role change | Access review and revocation records | IAM |
| `TP-SLA-08` | Retain/delete/return data | Termination or deletion request → deadline per obligations | Export receipts, deletion attestations | Data owner |
| `TP-SLA-09` | DR evidence | Exercise cycle or material change | Restore reports, measured RTO/RPO | SRE/BCP |
| `TP-SLA-10` | Subprocessor/material change notice | Change decision → advance notice before effective date where applicable | Change notices, risk assessments | Procurement/privacy |
| `TP-SLA-11` | Service security telemetry loss notice | Vendor detects loss of required source → notice per SLA | Pipeline health and incident records | SOC |
| `TP-SLA-12` | Exit and credential revocation support | Contract end → data transfer/access lock within scope | Export, revocation, and cleanup tests | Vendor owner |

Some requirements demand **zero-tolerance behavior** (e.g., never logging plaintext secrets) rather than percentage targets. Frame those as control obligations backed by evidence, incident handling, and appropriate remedies.

## 16. Writing measurement clauses to prevent disputes

### 16.1. Timelines require technical definitions

For instance, "within 4 hours" must specify:
- **24x7 elapsed clock hours** or business hours;
- timezone and unit of measurement;
- authoritative clock when two systems drift;
- conditions for pausing/resuming the clock;
- whether delivery to an unmonitored channel counts as notice;
- which data constitutes the authoritative source;
- if severity escalates from High to Critical, whether the clock resets;
- for multi-customer incidents, whether notices are individual or broadcast;
- whether customers can reconcile conflicting telemetry.

If the seller commits to "4 business hours" while the buyer expects "4 elapsed 24x7 hours", a Friday evening incident creates a vast discrepancy.

### 16.2. Clock pauses must not become loopholes

Some commitments permit pausing clocks while awaiting customer input. If used, define **valid conditions**, pause start/end triggers, request evidence, and confirmation roles. Never pause the incident-notification clock simply because the vendor is investigating root cause when initial notice is still feasible.

### 16.3. Severity disputes

If the vendor rates an issue Moderate while the customer rates it Critical due to sensitive data and active exploitation, establish a workflow:
1. Document event, affected assets, and severity criteria.
2. Exchange security evidence over approved channels.
3. Designate authorized escalation/arbitration roles.
4. Version classification changes and timestamps.
5. Never let severity debates halt urgent containment.
6. Specify impact on contractual SLA clocks.

**Never allow retroactive severity downgrades without auditing** to turn an SLA breach into a pass.

### 16.4. Contractual remedies do not replace risk reduction

Service credits, fee reductions, audit rights, and termination are contractual remedies, yet **refunds do not un-leak exposed data**. The risk owner must decide whether to continue, add compensating controls, restrict integrations, or replace the vendor. Specific remedies depend on contract text and applicable law; this section covers governance concepts, not specific legal advice.

## 17. Measuring SLAs: denominators, windows, and exceptions

Every metric needs a clear formula. Example monthly on-time notification rate:

\[
\text{Timely notification rate} =
\frac{\text{In-scope incidents notified within deadline}}
{\text{Total in-scope incidents whose deadline elapsed}} \times 100\%
\]

More critical than the formula is **which incidents enter the denominator**. Specify:
- incidents within vendor/customer scope;
- reportable severities/tiers;
- conditions when deadlines elapsed;
- handling of missing, disputed, or unclassified data;
- whether duplicate incident IDs are deduplicated;
- whether late-arriving data recalculates prior periods;
- mid-period scope changes;
- pre-approved exceptions and how they are reported.

### 17.1. Never default unknown to compliant

If a vendor reports 8 incidents yet supplies timestamps for only 5, never report 8/8 on time. Report **5 measured, 3 unknown**, paired with a separate completeness metric. If events went undetected because logging was disabled, a rate counting only known incidents paints an overly rosy picture.

### 17.2. Per-incident vs. aggregate metrics

- **Per-incident maximum:** every critical incident must be notified within X hours; one late incident can breach even if 99% were timely.
- **Aggregate monthly rate:** ≥Y% of cases handled on time; state sample sizes.
- **Percentile latency:** P95 time to acknowledge; percentiles alone can hide severe outliers.
- **Long-term trend:** SLA misses across periods; never scrub severe incidents from denominators.
- **Data completeness:** % of records with full timestamps and event types.
- **Evidence freshness:** days elapsed since latest audit/DR test.

Critical SLAs should pair **absolute caps** with trend metrics rather than averages alone. A 98% SLA masking one unnotified severe event may violate risk tolerance.

### 17.3. Timing calculation example

A vendor security incident records:
- `aware_at = 02:10 UTC`;
- `notice_received_at = 03:05 UTC`;
- contract requires notice within **2 elapsed hours 24x7** from awareness.

Elapsed time = **55 minutes**, so notification timing **passes in this example**. Yet concluding the full SLA item passes also requires verifying notice content, service scope, authoritative clocks, and contractual delivery channel. If only the customer ticket timestamp 03:05 exists without proof of vendor dispatch, clarify semantics.

### 17.4. Sample monitoring dashboard

| Metric | Target | Observed | Status |
| --- | --- | --- | --- |
| Critical incident notification latency | ≤2 elapsed hours | 55 minutes | Measured pass |
| Severity High containment | ≤24 hours | 29 hours | Miss needing triage |
| Evidence delivery | ≤2 business days | Incomplete timestamps | Inconclusive |
| Required audit log coverage | 100% in-scope sources | 3/4 sources | Gap |
| Quarterly DR evidence | Committed cadence | Report older than period | Overdue |
| Security contact reachability | Escalation test passed | Secondary channel unresponsive | Finding |

Values in this table are **fictional figures**. Do not publish production dashboards without real data, measurement sources, and approved targets.

## 18. Third-party Security SLA governance lifecycle

An SLA holds value only when enforced across the vendor lifecycle, not just at signing.

```mermaid
flowchart TD
    A["Inventory + business risk / BIA"] --> B["Security requirements + vendor tier"]
    B --> C["Due diligence + baseline evidence"]
    C --> D["Negotiate SLA / shared responsibility"]
    D --> E["Onboarding: controls + contacts + tests"]
    E --> F["Continuous monitoring / security reports"]
    F --> G{"SLAs met and evidence sufficient?"}
    G -->|"Yes"| H["Periodic review + renewal"]
    G -->|"No / unclear"| I["Finding + remediation / risk decision"]
    I --> J["Verify controls and retest SLA"]
    J --> F
    H --> K["Material change / new risk"]
    K --> B
    H --> L["Exit / transition + deletion verification"]
```

### 18.1. Pre-contract due diligence

Prior to contracting or switching vendors:
- Identify data, identities, keys, environments, and business capabilities impacted.
- Collect security posture docs and IR/BCP/DR processes.
- Inspect audit reports/certifications by scope/period and exceptions.
- Evaluate incident history and remediation outputs if legitimately shared.
- Confirm incident notification and forensic support capabilities.
- Map subprocessors and data-handling chains.
- Compare proposed SLAs against internal requirements and customer legal/contractual duties.
- Log gaps, owners, compensating controls, and pre-deployment conditions.

Do not demand information the vendor lacks authority to disclose, such as other customers' data; prioritize **legitimately usable evidence with stated bounds**.

### 18.2. Contract approval and onboarding

A vendor may sign strict SLAs while operations teams have no idea how to invoke them. Onboarding must execute:
1. Record approved SLA/security addendum versions.
2. Build in-scope service/asset lists.
3. Define data sources and dashboard metrics.
4. Register 24x7 primary/secondary contacts and verification channels.
5. Test security incident intake and escalation.
6. Confirm customer IAM, integration tokens, network routing, and logging.
7. Link obligations to the risk register, supplier record, and accountable owners.
8. Set reporting cadences, review dates, and material-change triggers.
9. Establish containment fallbacks if the vendor goes silent or breaches SLAs.
10. Document exit/transition plans and access-revocation procedures.

### 18.3. Continuous assurance

At approved operational cadences:
- Receive performance reports and security control evidence.
- Reconcile incident tickets/timestamps rather than trusting self-reported summaries alone.
- Audit exceptions, missing data, disputed severities, and SLA misses.
- Track vulnerability advisories and remediation evidence.
- Update account/region/tenant/subprocessor scopes when they change.
- Review vendor permissions, customer-owned credentials, and privileged access.
- Drill or test incident/escalation channels.
- Evaluate DR/audit/pentest evidence against current timeframes and scope.
- Feed findings/renewal risks into governance reporting.

### 18.4. Renewal or exit

At renewal, do not ask only "did the vendor hit uptime last year?". Review incidents, unmet obligations, open risks, notification quality, dependency depth, and alternatives. At termination, verify **data export, access deletion/revocation, key/token rotation, log retention, backup expiry, and subprocessor handling** per agreement.

## 19. Security SLA specification template in YAML

The template below serves internal management/verification; it is **not a legally binding contract template**, nor a schema for a specific vendor-management tool. Link it to executed contracts rather than treating YAML as creating legal duties on its own.

```yaml
third_party_security_sla:
  vendor_id: "vendor-file-converter-example"
  contract_ref: "<executed-master-agreement-and-security-addendum>"
  sla_version: "1.0"
  effective_from: "<UTC-or-contract-effective-date>"
  effective_until: "<expiry-or-renewal>"
  service_name: "file-conversion-api"
  criticality: "high"
  customer_owner: "<vendor-owner>"
  security_owner: "<security-assurance-owner>"
  legal_review_ref: "<approved-contract-review>"

  scope:
    environments: ["production"]
    regions: ["<contractually-covered-regions>"]
    data_classification: ["confidential"]
    covered_service_tiers: ["<plan-and-features>"]
    exclusions_ref: "<express-written-exclusions>"
    subprocessor_register_ref: "<approved-subprocessor-list>"

  shared_responsibility:
    vendor: ["processing-security", "incident-detection", "data-deletion"]
    customer: ["request-authorization", "api-token-scoping"]
    shared: ["incident-coordination", "evidence-exchange"]
    responsibilities_matrix_ref: "<signed-matrix>"

  security_contacts:
    vendor_primary: "<verified-incident-channel>"
    vendor_secondary: "<verified-backup-channel>"
    customer_primary: "<customer-soc-channel>"
    channel_verification_method: "<approved-method>"
    escalation_runbook_ref: "<versioned-runbook>"

  obligations:
    - id: "TP-SLA-02"
      name: "Critical incident initial notification"
      trigger: "vendor-awareness-as-contract-defined"
      scope: "defined-critical-customer-impacting-security-incident"
      clock: "elapsed-time-24x7"
      target: "2h"        # Hypothetical example, not a universal standard.
      end_event: "customer-notice-delivered-per-contract"
      required_content_ref: "<initial-notice-template>"
      measurement_source:
        - "vendor-awareness-timestamp"
        - "signed-notice-receipt"
      evidence_required: true
      owner: "<vendor-security-lead>"

    - id: "TP-SLA-04"
      name: "Active exploitation containment"
      trigger: "qualifying-severity-and-exploit-condition"
      clock: "elapsed-time-24x7"
      target: "<negotiated-deadline>"
      end_event: "containment-effective-and-verified"
      measurement_source: ["<verified-change-or-test-refs>"]
      evidence_required: true

    - id: "TP-SLA-06"
      name: "Incident audit evidence delivery"
      trigger: "valid-customer-request-received"
      clock: "business-hours-as-contract-defined"
      target: "<negotiated-deadline>"
      end_event: "protected-evidence-accessible-to-requester"
      measurement_source: ["request-ticket", "transfer-receipt"]
      evidence_required: true

  measurement:
    timezone: "UTC"
    business_calendar_ref: "<if-applicable>"
    clock_pause_policy_ref: "<approved-and-logged-rule>"
    severity_dispute_policy_ref: "<reviewed-escalation>"
    missing_evidence_status: "INCONCLUSIVE"
    measurement_period: "calendar-month"
    source_retention_ref: "<evidence-retention-policy>"

  governance:
    report_frequency: "<contractual-period>"
    review_owner: "<vendor-governance-owner>"
    findings_register_ref: "<security-findings>"
    exceptions_require_risk_approval: true
    renewal_review_trigger: "<renewal-date-or-material-change>"
    exit_plan_ref: "<secure-offboarding-plan>"
```

### 19.1. Why separate the contract source from measurement tooling?

YAML might say target "2h", yet if the actual contract says "2 business hours", a dashboard using elapsed hours misreports. Maintain a governed, versioned **contract source of truth** confirmed by legal. Any code/metadata mappings must link to exact clause/schedule versions.

### 19.2. Never hardcode exceptions as defaults

If a vendor holds a three-month exception for data-access logs, record **exception ID, approver, expiration, compensating controls, evidence, and recheck date** rather than quietly deleting the data-access log baseline so reports turn green.

## 20. Illustrative timeline: measuring and responding to a vendor incident

A document-processing vendor suffers a credential incident. Suppose in this academic agreement, the vendor must send **preliminary notice within 2 hours 24x7 of defined awareness**, acknowledge critical customer tickets within 1 hour, and issue updates on a defined schedule.

| UTC Time | Event | Who knows what? | Fictional evidence |
| --- | --- | --- | --- |
| 01:55 | Vendor system logs token anomaly | Vendor monitoring sees signal; awareness unconfirmed | Source alert ref |
| 02:10 | Vendor on-call confirms signal falls in notification scope | Vendor aware of potential credential exposure | Vendor awareness log |
| 02:18 | Vendor locks affected tokens in verified scope | Containment applied to part of service | Identity audit |
| 02:25 | Vendor opens critical incident | Vendor response team mobilized | Incident ID |
| 03:05 | First notice reaches customer security channel | Customer learns preliminary scope and needed mitigations | Signed notice receipt |
| 03:12 | Customer SOC receives, opens case, rotates own integration key | Customer containment starts | Case/change logs |
| 03:30 | Customer confirms integration path restricted | No final impact evidence yet | Effective config test |
| 04:10 | Vendor sends update on examined tenants/resources | Some hypotheses still under investigation | Second update |
| Next day | Vendor supplies redacted supplemental evidence | Enables deeper impact review | Audit package ref |
| Post-fix | Vendor deploys fix and provides retest evidence | Risk owner reviews finding closure | Change + test records |

**Notification measurement:** 03:05 − 02:10 = **55 minutes**. If 02:10 is the contractually defined awareness point, delivery used the right channel, and minimum notice fields were present, timing **passes** in this example. Never infer the entire incident SLA passed solely from timely notice.

### 20.1. Why record `01:55`?

If vendor and customer debate whether awareness occurred at the 01:55 anomaly alert or the 02:10 human confirmation, evaluate against the **contractual awareness definition, alert fidelity, and audit trail**, rather than picking whichever favors either side. Document the interpretation and evidence.

### 20.2. Vendor containment does not replace customer containment

The vendor locks tokens it manages, yet the customer may still need to revoke API keys, disable webhooks, quarantine messages, restrict file export links, or alert business teams. **Aligned internal OLAs/IR runbooks compatible with vendor SLAs** are what shrink total exposure time.

### 20.3. Do not treat initial notice as RCA

Initial notice must be timely and accurate based on available facts. RCA can mature later with explicit scope and causal confidence. Requiring "complete RCA before sending notice" undermines early warning.

## 21. Verifying SLAs through authorized tests

Security SLAs can exist on paper while failing under pressure. Third-party assurance should **test realistic scenarios** rather than trusting vendor attestations alone.

### 21.1. Test matrix

| Test ID | Exercise | Expected condition | Evidence |
| --- | --- | --- | --- |
| `SLA-T01` | Send synthetic test-tagged security ticket | Ticket received and acknowledged in scope | Ticket/receipt, timestamps |
| `SLA-T02` | Test secondary security contact channel | On-call authenticates and responds per runbook | Escalation log |
| `SLA-T03` | Run simulated vendor incident tabletop | Roles and notice templates executed properly | Exercise record |
| `SLA-T04` | Request logs from authorized test resources | Correct evidence supplied securely | Log ref/transfer receipt |
| `SLA-T05` | Trigger sandbox integration test event | Audit entry and correlation ID present | Event + search result |
| `SLA-T06` | Review simulated vulnerability advisory | Severity, owner, and triage timeline clear | Ticket/decision log |
| `SLA-T07` | Propose simulated subprocessor/material change | Review/risk owner receives complete details | Change notice, owner approval |
| `SLA-T08` | Test revoking vendor support access | Effective privileges revoked per policy | IAM readback/negative test |
| `SLA-T09` | Verify data deletion on test fixtures | Deletion scope/receipt and backup limits clear | Deletion attestation/test |
| `SLA-T10` | Review DR exercise report and restore proof | Scenario/RTO/RPO and findings scoped | DR evidence |
| `SLA-T11` | Cut primary contact channel in tabletop | Secondary escalation path succeeds | Decision log |
| `SLA-T12` | Reconcile two timestamp sets from different sources | Policy resolves clock discrepancies | Review record |
| `SLA-T13` | Simulated false-positive incident | Triggers no unauthorized disclosure or fake incident | Safe test receipt |
| `SLA-T14` | Simulate vendor logging pipeline degraded notice | Customer sees coverage gap and containment options | Health notice/runbook |
| `SLA-T15` | Check expired SLA exceptions | Escalation/risk review triggers properly | Exception register |
| `SLA-T16` | Sandbox vendor migration drill | Data export and credential revocation verified | Exit drill |

### 21.2. Safety rules

- Use only test identities, test objects, and vendor/customer approvals.
- Never fabricate real data breaches, attack vendors, or demand unauthorized access.
- Segregate test channels from live incident alerts; clearly tag test messages.
- Never incur destructive costs or degrade SLAs for other tenants.
- Never demand vendors transmit raw secrets, PII, or other tenants' logs.
- Record preconditions, start/end timestamps, actors, and cleanup.
- If the vendor permits only tabletops/contract reviews instead of active tests, record the corresponding evidence limitation.

### 21.3. Positive/negative verification

**Positive:** test security ticket sent through official channel is received and acknowledged; authorized log export test delivers expected output.

**Negative:** unauthorized users/identities cannot download another tenant's evidence; revoked vendor credentials cannot access customer assets; unauthorized change requests are rejected.

**Failure path:** when the primary vendor contact fails to answer, secondary/escalation paths engage; when log export API fails, status/degraded notices fire per policy.

A negative test proves nothing if **the target system was down**. Pair negative checks with positive controls and verified preconditions.

## 22. SLA monitoring systems and measurement data validation

An SLA dashboard can ingest ticket events, webhook receipts, log archives, and vendor reports. Understand **which source is authoritative** and the **confidence of each field**.

```mermaid
flowchart LR
    V["Vendor events / incident tickets"] --> C["Secure evidence intake"]
    CS["Customer ticket / SOC records"] --> C
    AUD["Contract + approved SLA version"] --> ENG["Obligation / clock engine"]
    C --> N["Normalize timestamps + severity + scope"]
    N --> ENG
    ENG --> R["Measured SLI / exceptions / confidence"]
    R --> G["Vendor governance review"]
    R --> F["Finding + remediation ticket"]
    F --> RET["Retest / evidence closure"]
    RET --> G
    G --> A["Security assurance + risk decision"]
    G --> EX["Renewal / exit decision"]
```

### 22.1. Data quality gates

Before computing SLAs:
1. Are event IDs unique, or are there duplicates/reopens?
2. Are incident scope/plan/region complete?
3. Do timestamps include timezone, provenance, and precision?
4. Are vendor and customer clocks trustworthy?
5. Is severity history tracked, including upgrades/downgrades?
6. Are awareness and notification end events clearly defined?
7. Are clock-pause intervals backed by valid evidence?
8. Were exclusions/exceptions pre-approved, or added retroactively after misses?
9. Do contract clauses/versions match the evaluated timeframe?
10. Where is evidence stored, who can view it, and is it retained?

### 22.2. JSON measuring a simulated obligation

```json
{
  "sla_obligation_id": "TP-SLA-02",
  "contract_version": "1.0",
  "incident_ref": "INC-VENDOR-EXAMPLE-01",
  "severity": "critical",
  "clock_type": "elapsed_24x7",
  "clock_start_event": "vendor_awareness",
  "clock_start_at": "2026-02-01T02:10:00Z",
  "clock_end_event": "customer_notice_received",
  "clock_end_at": "2026-02-01T03:05:00Z",
  "target_minutes": 120,
  "observed_minutes": 55,
  "timing_result": "PASS",
  "content_validation": "PENDING_REVIEW",
  "scope_validation": "PASS",
  "evidence_refs": ["<restricted-awareness-record>", "<notice-receipt>"],
  "reviewer": "<authorized-reviewer>"
}
```

This JSON is **sample data**, not a real incident. Note that `timing_result=PASS` while `content_validation=PENDING_REVIEW`; the full obligation **cannot be concluded PASS** if required content is mandatory.

### 22.3. Reliability of vendor self-reporting

Self-attested metrics help but fall short for critical obligations. Request timestamped ticket exports, signed notice receipts, redacted logs, independent audit reviews, or end-to-end tests. Balance audit rights with vendor confidentiality; organizations do not need unfettered access to one another's internal systems.

### 22.4. Measurement disputes

When two datasets conflict, reviewers record:
- vendor-reported vs. customer-observed timestamps;
- contractual definitions of trigger/end events;
- clock skew, routing delays, and missing records;
- shared evidence;
- authorized decision-maker;
- `DISPUTED/INCONCLUSIVE` status until resolved.

Never flip `DISPUTED` to `PASS` simply because a reporting period is closing.

## 23. Findings, remediation, and handling SLA misses

An SLA breach is often a **symptom of a control gap** requiring multi-layered treatment.

### 23.1. Example finding

**Finding ID:** `TP-FIND-007` — Delayed vendor security incident notification and missing evidence.

**Requirement:** `SR-TP-IR-02` — Vendor sends notice for critical customer-impacting security incidents within the agreed timeframe, containing minimum details and delivery confirmation.

**Observed:** Evidence shows awareness at 02:10 UTC, notice arrived at 05:05 UTC against a hypothetical 2-hour elapsed target; initial notice omitted the customer-impact field.

**Measured timing:** 2 hours 55 minutes > 2 hours, **timing condition breach** within the example scope.

**Impact:** Customer delayed evaluating token rotation and impact scope; true impact requires incident assessment rather than inferring from elapsed time alone.

**Contributing factors (hypotheses):** No weekend on-call security owner, portal notice queue delay, form lacked required-field validation.

**Remediation:** Security duty rota, authenticated secondary alerting, required-field validation, end-to-end notice test, revised escalation.

**Verification:** Scheduled test-only incident tabletop with full timestamps and passing notice template; reviewer verifies sources.

**Governance:** Owner, deadline, contract remedies review if applicable, residual risk, and customer-side containment consideration.

### 23.2. Required finding structure

| Field | Purpose |
| --- | --- |
| ID + SLA clause + version | Traceability |
| Vendor/service/account/region scope | Prevents invalid overgeneralization |
| Expected commitment | Target criteria |
| Observed behavior | Actual events |
| Timing/calculation/data source | Reproducibility |
| Confidence / contradictions | Prevents conflating guesses with evidence |
| Risk/business impact | Rationale for priority |
| Owner + severity + deadline | Accountability |
| Vendor/customer corrective actions | Captures both sides |
| Verification plan | Closure criteria |
| Exception/contract remedy | Deviation governance |
| Reviewer + closure evidence | Assurance |

### 23.3. Distinguishing breach, gap, and risk

- **SLA breach:** effective commitment violated per definition with sufficient evidence.
- **Control gap:** required control missing or ineffective, even before an incident causes a breach.
- **Assurance gap:** insufficient data to prove the commitment is executed.
- **Residual risk:** risk remaining after remediation/compensating controls.
- **Contractual dispute:** parties disagree on applying obligations or interpreting evidence.

A vendor lacking measurable audit evidence represents a **serious assurance gap**, even with zero confirmed breaches. Never turn "0 breaches" into "100% compliant" when observability is missing.

## 24. Escalation, risk acceptance, and vendor exit conditions

### 24.1. Breach-handling ladder

1. Triage quickly by impact without waiting for monthly reports.
2. Vendor acknowledges finding and supplies missing data.
3. Customer assesses CIA impact.
4. Temporarily restrict integration or enable compensating controls if needed.
5. Assign corrective actions, deadlines, owners, and acceptance criteria.
6. Increase reporting/independent assurance proportional to risk.
7. For repeated/material breaches, evaluate contractual remedies and risk acceptance.
8. If risk cannot drop to acceptable thresholds, execute exit/transition plans.
9. Verify data return/deletion, access revocation, and dependency migration.
10. Update the supplier risk register and assurance status.

### 24.2. Valid exceptions must be bounded

An exception typically requires:
- SLA/control ID, asset/data scope, and rationale.
- Risk assessment of likelihood and impact.
- Compensating controls and effectiveness evidence.
- Owner and authorized approver.
- Start/expiration dates and review triggers.
- Vendor remediation plan and alternative controls.
- Monitoring for uncovered gaps.
- Stop-use conditions if risk escalates.

**An accepted exception does not erase the unmet control.** Record status as `CONDITIONAL/ACCEPTED_RISK` with an expiration, never `VERIFIED_FIXED`.

### 24.3. An exit plan is also a security control

When a vendor becomes untrustworthy, the enterprise may need to:
- Export data in agreed formats and timeframes.
- Verify integrity and permissions of data migrated to a new provider.
- Revoke SSO/API tokens, service principals, certificates, and network access.
- Disable webhooks/queued jobs cleanly to avoid side effects.
- Handle caches, logs, backups, and subprocessor-retained data per contract.
- Preserve audit/forensic evidence for open incidents.
- Update DNS, routing, and user consent/privacy notices as needed.
- Document completion proof and data not immediately erasable.

Contracts can provide transition assistance, data portability, and termination rights. **Do not wait for a major incident to discover whether data can leave the vendor.**

## 25. Assurance case: Claim – Argument – Evidence

In **SECURITY_SECURITY_ASSURANCE**, a Security SLA forms part of an assurance case regarding vendor capability, not proof of absolute security.

### 25.1. Scoped claim

> **CLM-TP-SLA-01:** For defined vendors, services, data, and assessment periods, critical Security SLA commitments are linked to security requirements and effective contracts, backed by appropriate measurement methods and evidence; compliance, breaches, data gaps, and exceptions are tracked and addressed with owners and reasoned risk decisions.

This claim **does not** assert:
- zero incidents at the vendor;
- every subprocessor meets every control;
- vendor certifications mean zero vulnerabilities;
- unexamined logs prove vendor compliance;
- the customer satisfied its legal duties merely because the vendor notified on time.

### 25.2. Arguments supporting the claim

1. Asset/vendor inventory and criticality tiers reflect real dependencies.
2. Security objectives and requirements map to each vendor control.
3. Shared responsibilities and subprocessor chains are defined.
4. Active contract/SLA versions clearly state scope, clocks, and thresholds.
5. Security contacts and escalations are tested with authorized participants.
6. Data sources and evidence/retention suffice to measure critical obligations.
7. Incident/remediation/DR/privacy obligations have verification strategies.
8. Metric calculations, exclusions, and unknowns are audited.
9. Breaches/control gaps have findings, owners, and corrective actions.
10. Exceptions have risk approvals, expiries, and monitoring.
11. Assurance reports tie to periods, scope, evidence freshness, and limitations.
12. Re-review triggers fire on vendor changes, subprocessors, controls, or new incidents.

### 25.3. Evidence matrix

| Evidence ID | Artifact | Supports conclusion | Limitations |
| --- | --- | --- | --- |
| `EV-TP-01` | Vendor inventory/BIA and risk tiering | Scope and criticality | Shadow vendors may be missing |
| `EV-TP-02` | Signed contract, SLA/security addendum, versions | Formal commitments | Does not prove vendor execution |
| `EV-TP-03` | Shared responsibility + subprocessor register | Responsibility boundaries | Does not verify every subprocessor |
| `EV-TP-04` | Due diligence, audit reports, findings | Baseline control evaluation | Scope/time limitations |
| `EV-TP-05` | Incident timestamps and signed notices | Measures notice timing/content | Awareness may be disputed |
| `EV-TP-06` | Vulnerability advisories + containment/fix tests | Evidence-based remediation | Limited to tested services/versions |
| `EV-TP-07` | Secure log/evidence export and coverage tests | Vendor supports audit/IR | One canary does not prove all events |
| `EV-TP-08` | IAM revocation/access review tests | Access bounded in scope | Other sessions/tokens may persist |
| `EV-TP-09` | DR/restore report with RPO/RTO and tests | Recovery capability per scenario | Does not cover every disaster |
| `EV-TP-10` | Data deletion/return attestation | Data handling within scope | Backup/subprocessor retention may differ |
| `EV-TP-11` | Dashboard with source IDs/clock rules | Continuous auditable metrics | Unknowns can skew metrics |
| `EV-TP-12` | Findings, exceptions, retests, sign-offs | Governance and improvement | Accepted risk is not a fix |

### 25.4. Tracing obligations to decisions

```mermaid
flowchart LR
    R["Risk / business dependency"] --> SR["Security requirement"]
    SR --> SL["Vendor SLA / control obligation"]
    SL --> SRC["Data source + measurement definition"]
    SRC --> TEST["Monitoring / safe verification"]
    TEST --> EV["Evidence + freshness/confidence"]
    EV --> GAP["SLA breach / assurance gap / finding"]
    GAP --> FIX["Remediation / risk decision / retest"]
    FIX --> A["Scoped assurance conclusion"]
    A --> MON["Continuous vendor review"]
    MON --> SR
```

**Never jump straight from "SLA signed" to "risk controlled".** Prove commitments are executed, or document exceptions, risks, and unverifiable areas.

### 25.5. Sample assurance record

```yaml
third_party_sla_assurance:
  claim_id: "CLM-TP-SLA-01"
  service: "SECURITY_SECURITY_ASSURANCE"
  assessed_at: "<UTC-timestamp>"
  assessment_period:
    from: "<UTC-timestamp>"
    to: "<UTC-timestamp>"
  vendor:
    id: "<approved-vendor-id>"
    criticality: "<risk-tier>"
    services: ["<covered-service>"]
    data_scope: ["<classification-and-regions>"]
    subprocessor_scope_ref: "<register>"

  requirements:
    security_requirements_ref: "<approved-requirements>"
    sla_contract_ref: "<signed-contract-and-version>"
    responsibility_matrix_ref: "<approved-matrix>"
    operational_contacts_test_ref: "<contact-test-run>"

  controls:
    obligation_ids: ["TP-SLA-01", "TP-SLA-02", "TP-SLA-06"]
    measurement_definitions_ref: "<clock-and-threshold-spec>"
    vendor_evidence_refs: ["<restricted-audit-or-ticket-refs>"]
    customer_evidence_refs: ["<soc-logs-and-receipts>"]
    data_completeness_ref: "<coverage-report>"

  assessment:
    measured_items:
      - obligation_id: "TP-SLA-02"
        sample_count: "<number-or-unknown>"
        measured_result: "<pass|miss|inconclusive>"
        evidence_ref: "<restricted-review-record>"
    unsupported_claims: ["<gap-or-untested-control>"]
    disputed_items: ["<obligation-or-incident-id>"]

  findings:
    open: ["<finding-id>"]
    remediation_in_progress: ["<finding-id>"]
    verified_fixed: ["<finding-id>"]
    exceptions: ["<approved-exception-id>"]

  conclusion:
    status: "<pass|needs-review|block|conditional>"
    reviewer: "<authorized-reviewer>"
    review_at: "<UTC-timestamp>"
    limitations: ["<evidence-scope-limit>"]
    residual_risks: ["<risk-register-id>"]
    next_review_trigger: "<contract-change-or-review-date>"
```

Placeholders are illustrative, **not existing evidence**. Assurance reviewers must verify every reference against genuine artifacts, permissions, and timestamps.

## 26. Roles in a Security SLA program

| Role | Core responsibilities | Artifacts |
| --- | --- | --- |
| **Vendor/business owner** | Inventory, dependencies, business impact, engagement | Vendor register/BIA |
| **Procurement** | Negotiation workflow, renewals, commercially enforceable terms | Contract metadata |
| **Legal/privacy** | Clauses, legal duties, data, notice, and remedies | MSA/DPA/security schedule |
| **Security architect/AppSec** | Translates threat models into requirements and control scope | Security obligations |
| **SOC/Incident response** | Notice intake channels, response, evidence delivery, drills | IR cases, contact drills |
| **IAM/cloud team** | Customer-side identities, keys, and resource policies | IAM configs/revocation logs |
| **SRE/BCP** | Uptime, dependency recovery, DR evidence, failover | Restore drills, availability SLIs |
| **Vendor security contact** | Security notices, incident updates, remediation evidence | Vendor tickets/reports |
| **Data owner** | Data classification, retention, deletion/transfer | Data flows/attestations |
| **Risk owner** | Priorities and time-bound exception approvals | Risk register |
| **Assurance/audit reviewer** | Verifies claims, evidence, scope, and closure | Review records |

### 26.1. Do not dump all responsibility on procurement

Procurement negotiates commercial agreements, yet **SOC knows incident needs**, SRE knows dependencies/RTO, privacy knows data obligations, IAM knows privilege paths, and assurance knows evidence. Leaving Security SLAs solely to procurement turns commitments into paper exercises.

### 26.2. Assessors need authority and independence

For critical risks, the same person should not unilaterally alter metric definitions, approve exceptions, and sign PASS conclusions without independent review. Segregation of duties scales to organization size, yet assurance independence must suffice to catch deviations.

## 27. Governance metrics for Security SLAs

| Metric | Question | Do not infer |
| --- | --- | --- |
| **Critical vendor coverage** | Which critical vendors have complete SLAs/evidence? | Having clauses equals verification |
| **On-time incident notification** | Notices meet triggers/deadlines? | Unmeasurable if awareness is unknown |
| **Ack/contain/fix latency** | How long did each response stage take? | Acknowledgment equals containment |
| **Vulnerability remediation adherence** | In-scope issues verified fixed on time? | Patch deployed equals verified |
| **Audit evidence delivery adherence** | Vendor supplies accurate data on time? | Receiving a file proves full coverage |
| **Missing evidence ratio** | How many obligations lack sources/timestamps? | Missing equals compliant |
| **Expired vendor exceptions** | Which deficiencies are past due? | Exception equals fix |
| **Incident-contact reachability** | 24x7 channels tested and working? | Contract email is actively read |
| **Material change notice adherence** | Changes reported ahead of policy limits? | Replaces security posture requirements |
| **DR evidence freshness** | Restore reports still reflect live systems? | Certificate equals restore |
| **Subprocessor transparency** | Data processing chain inventoried? | Name list proves controls |
| **Repeated SLA misses** | Which breach types recur? | Averages hide critical events |
| **Assurance review lead time** | Lag from new evidence to risk decision? | Fast means thorough |
| **Exit readiness** | Can data move and access be revoked? | Untested equals READY |

### 27.1. Reports must show denominators and confidence

Saying "100% of critical incidents notified on time" based on **one logged incident** amid incomplete logging is weak compared to conclusions backed by samples, provenance, health checks, and independent validation. Dashboards should display **sample counts, scope, confidence, missing data, and periods**.

### 27.2. Avoid perverse incentives

Evaluating vendors solely on "0 security incidents" incentivizes delayed triage or hiding suspected events. Measure **transparency, detection timeliness, evidence completeness, and remediation quality** alongside actual incidents and impacts.

## 28. Case study: File conversion vendor in a multi-tenant SaaS

Suppose a document platform for Tenants A and B sends files to a file conversion API. Files hold sensitive business data; the API needs temporary storage, processing workers, and returns output files. The vendor uses a hosting provider as a subprocessor. The customer is responsible for authenticating users and deciding which files may be converted.

### 28.1. Data flows and security boundaries

```mermaid
flowchart LR
    U["Users tenant A/B"] --> API["Customer Document API"]
    API --> Q["Conversion request queue"]
    Q --> WK["Customer connector / worker"]
    WK --> V["Vendor conversion API"]
    V --> SP["Vendor subprocessor / hosting"]
    V --> RES["Converted output"]
    RES --> WK
    WK --> OBJ[("Customer object store")]
    V --> AUD["Vendor audit + incident records"]
    WK --> LOG["Customer API/job audit"]
    AUD --> SOC["Customer SOC"]
    LOG --> SOC
```

### 28.2. Threats and SLA obligations

| Threat/risk | Vendor-controlled part | Customer-controlled part | SLA/evidence |
| --- | --- | --- | --- |
| Vendor token exposed | Detection/notice, vendor-side token lock | Scope/rotate token, disable integration | Notice timing, key rotation coordination |
| Sensitive files kept past retention | Temporary storage, caches, subcontractor retention | Data classification/selection | Deletion lifecycle and attestations |
| Tenant B receives Tenant A output | Vendor tenant segregation per contract | Pre-request/post-output authz, job binding | Event refs, access logs, control tests |
| Conversion service unavailable | Service availability and recovery | Queue/backoff/failover/feature policy | Uptime, RTO, service status |
| Subprocessor compromised | Subprocessor oversight and vendor IR | Risk review/vendor choice | Change notice, incident flow-down |
| Insufficient audit data | Vendor log sources/retention/exports | Correlation IDs, internal logging | Evidence delivery and coverage |
| Output altered in transit | API/vendor TLS/integrity | Result/pipeline verification | Protocol/control commitments |

### 28.3. An event is detected

Over the weekend, the vendor suspects a credential granting access to temporary files was exposed. Initial impact remains unclear. Customer SOC must:
1. Receive notice via the right channel and verify sender identity.
2. Identify transactions/tenants within the potentially impacted timeframe and scope.
3. Disable/rotate tokens or pause integration per containment plan.
4. Verify queues stop pushing files to the risky endpoint.
5. Preserve customer-side job IDs, API events, and notices.
6. Reconcile vendor audit references provided within scope.
7. Support privacy/legal impact assessments as needed.
8. Open findings if notices are late or evidence is missing.
9. Verify vendor remediation and customer-side negative tests.
10. Track residual risk, subprocessor impact, remaining data, and exit options.

### 28.4. Why can an SLA PASS while assurance remains NEEDS_REVIEW?

Suppose the vendor notifies in 55 minutes, beating the 2-hour target; however:
- it cannot supply test-file request logs from the subprocessor;
- retention claims lack evidence;
- the customer connector token holds overly broad privileges;
- temporary file deletion remains untested.

**Passing a notification SLA does not prove total third-party assurance.** The risk owner must assess each obligation, customer-side control, and gap individually.

### 28.5. What if the vendor refuses raw log queries?

Negotiate alternatives: anonymized/redacted event extracts, scoped independent audit reports, timestamped attestations, aggregate incident metrics, or sandbox event tests. If no option meets security requirements, document the **assurance limitation and go/no-go risk decision**, rather than secretly lowering the requirement.

## 29. Common anti-patterns

| Anti-pattern | Consequence | Improvement |
| --- | --- | --- |
| Calling 99.9% uptime a "complete security SLA" | Misses incident/data/IAM duties | Security addendum and risk-driven matrix |
| "As soon as possible" without measurement points | Unverifiable and unenforceable | Triggers, deadlines, clocks, and evidence |
| Merging ack, containment, and fix into one field | Distorts response effectiveness | Separate milestones and clear statuses |
| Measuring only after vendor confirms a breach | Delays notice on suspected incidents | Define awareness/qualifying events |
| Business hours mismatched with 24x7 expectations | Slow after-hours response | Explicit clock and timezone |
| No working live security contact | Incident alerts miss on-call staff | Test verified channels |
| Demanding final RCA before any notice | Loses early warning | Initial notice + periodic updates |
| Low CVSS always gets a long deadline | Ignores exposure/active exploits | Risk-based severity |
| Patch merged = verified fixed | Runtime may remain unpatched | Deployed-state retesting |
| Measuring SLAs via unsourced vendor summaries | Errors and hard-to-resolve disputes | Ticket evidence and timestamps |
| Missing timestamps counted as pass | Overly optimistic metrics | INCONCLUSIVE + data completeness |
| 99% compliance masks one critical incident | Major risk goes invisible | Per-event caps and risk reviews |
| Certification = all controls pass | Overlooks scope/audit exceptions | Read reports and customer duties |
| Ignoring subprocessors | Broken incident/backup/data chains | Flow-down obligations/inventory |
| Treating API deletion as instant backup purge | Misunderstands retention lifecycles | Separate active, cache, and backup |
| Contract demands unexportable raw logs | Impractical obligation | Agree on viable evidence mechanisms |
| Customer ignores integration tokens | Unprotected trust boundary | Least privilege and revocation drills |
| Not tying SLAs to release/architecture changes | Stale evidence | Event-triggered reassessments |
| Open-ended vendor exceptions | Hidden lingering risk | Owners, approvals, expiries, monitoring |
| Closing vendor findings on promises | Unproven remediation | Acceptance tests and reviewers |
| Using service credits instead of containment | Data risk persists | Business/security response and exit |
| Never testing exit data exports | Vendor lock-in | Exit drills and portability evidence |
| Sharing raw reports holding customer data | Secondary data leaks | Data minimization + restricted vaults |

## 30. Security SLA evaluation checklist

- [ ] Vendor/service inventory and risk tier established.
- [ ] Data categories, regions, accounts, tenants, and business dependencies scoped.
- [ ] Shared-responsibility matrix and clear owners per control exist.
- [ ] Active MSA/DPA/security addendum and SLA versions archived.
- [ ] Security obligations mapped to risks and requirements.
- [ ] Clear distinction among SLA, SLI, SLO, OLA, and support terms.
- [ ] Incident triggering conditions and severities defined.
- [ ] Clock start/end, timezone, and 24x7 vs. business hours specified.
- [ ] Clock pauses/exclusions/exceptions governed by policy and audited.
- [ ] Primary and secondary authenticated security contacts established.
- [ ] Emergency support and escalation channels tested with authorization.
- [ ] Vendor initial notices require scope/impact/mitigation and unknowns.
- [ ] Incident update rules and forensic cooperation defined.
- [ ] Vendor notice timelines cross-checked against customer reporting duties.
- [ ] Vulnerability SLAs distinguish ack, mitigate, deploy, and verified fix.
- [ ] Severity reflects exposure, exploitability, and asset criticality.
- [ ] Rights and capability to receive scoped audit logs/evidence exist.
- [ ] Source coverage, retention, and data quality described.
- [ ] Certificates/audit reports checked for service scope, period, and exceptions.
- [ ] Vendor IAM/privileged access/offboarding have controls and evidence.
- [ ] Customer integration tokens and roles enforce least privilege.
- [ ] Clear duties for privacy, subprocessors, data residency, and retention.
- [ ] Data return/deletion, backup expiry, and exit support clarified.
- [ ] Security-relevant change notices and transition windows defined where suitable.
- [ ] Availability measured by business function, not just health URLs.
- [ ] Vendor DR RTO/RPO mapped to dependencies and customer business RTO.
- [ ] Restore/DR evidence includes scope, timestamps, and findings.
- [ ] SLA dashboards report denominators, data completeness, and confidence.
- [ ] Missing/unknown/disputed items are never auto-marked PASS.
- [ ] Safe positive, negative, and failure-path tests planned.
- [ ] Governance cadence, periodic reviews, and material-change triggers active.
- [ ] Repeated/material SLA misses trigger escalation and ownership.
- [ ] Findings include evidence, remediation, tests, and residual risk.
- [ ] Exceptions have approvers, expiries, compensating controls, and risk acceptance.
- [ ] Contractual remedies do not substitute for containment/risk reduction.
- [ ] Exit plans tested for data, secrets, and access revocation.
- [ ] Assurance claims tie accurately to vendor/service/time/scope and evidence.
- [ ] Sensitive info/PII in reports redacted and access-controlled.
- [ ] Fourth-party risk monitored continuously post-onboarding.

## 31. Applied scenarios and solutions

### Scenario A — Commitment to "respond within one hour"

A vendor acknowledges a critical incident in 30 minutes yet has not contained it after 20 hours, claiming the SLA is met. Is that accurate?

**Only the acknowledgment condition can be judged met** if timestamps verify. If a separate containment deadline applies, measure it separately. Never equate ticket acknowledgment with risk remediation.

### Scenario B — Friday evening discovery

The vendor specifies "4 business hours" support; the customer expected "4 elapsed hours 24x7". An event hits Friday evening and notice arrives Monday. How to resolve?

Inspect the **clock/business calendar/timezone in the active contract** rather than relying on one side's assumptions. From an assurance standpoint, fix the wording gap before the next cycle so critical incidents are not missed.

### Scenario C — Disputed awareness timestamp

Monitoring flags an anomaly at 01:55, vendor on-call confirms at 02:10, and notice arrives at 03:05. The SLA starts at vendor awareness without defining it precisely. Can we arbitrarily pick 02:10?

**Do not pick arbitrarily.** Evaluate awareness against alert provenance, contract interpretation, and audit trails; document disagreements and tighten definitions before the next term.

### Scenario D — Vendor saw zero incidents due to lost logs

The vendor reports zero quarterly incidents, yet the secondary region's audit pipeline was down for a week. Is full compliance proven?

**No.** There is an evidence coverage gap. Report source-health/data-completeness metrics and mark dependent claims INCONCLUSIVE.

### Scenario E — "Patched" yet still exploitable

The vendor merged a code fix but has not deployed it to the customer's region; the ticket is closed. Correct status?

**Not verified fixed.** Require runtime deployment proof and retesting in the affected service/region. If the deadline passed, assess an SLA miss per definition.

### Scenario F — ISO certified, no access logs

The vendor supplies an ISO/IEC 27001 certificate yet cannot prove which actors accessed files per signed requirements. Can we waive the gap?

**No.** Certifications are scoped and do not replace event coverage or contract-specific auditability. Require alternative evidence or a bounded risk decision.

### Scenario G — Contractual credits after leaked data

The vendor agrees to pay service credits for late notice. Can the customer close the security risk?

**No.** Credits are a commercial remedy. Execute containment, impact assessment, key rotation, remediation, and ongoing assurance independently of commercial credits.

### Scenario H — Late subprocessor notice

The vendor commits to 2-hour post-awareness notice, yet its subprocessor notifies the vendor after 24 hours. What must be examined?

Evaluate **flow-down obligations** and the vendor's contractual awareness clock, alongside customer blind spots. Negotiate underpinning commitments or compensating controls to meet end-to-end objectives.

### Scenario I — 24-hour data deletion

The vendor confirms active objects deleted in 24 hours, while backups expire per agreed retention. Can we claim "all copies deleted after 24 hours"?

**No**, unless scope and evidence genuinely substantiate it. Separately record active/cache/backup/subprocessor/legal-hold states, protective controls, and deletion schedules.

### Scenario J — Untested exit

The vendor offers a 30-day data export clause, yet nobody has ever tried pulling all files and metadata. What risks arise?

Risks include data portability failures, missing metadata, key incompatibility, or extended downtime during migration. Run a controlled exit drill, data integrity verification, and IAM cleanup test.

### Scenario K — Retroactive severity downgrade

An actively exploited vulnerability is unilaterally downgraded by the vendor from Critical to Medium after missing the containment deadline, flipping the dashboard from FAIL to PASS. Accept?

Never automatically. Inspect severity history, classification rules, evidence, and authority. All changes must be audited; debates must never halt containment.

### Scenario L — Timely notice lacking details

The vendor emails "we are experiencing an issue" on time without service scope, actions, or security contacts. Is the obligation complete?

**Timing may pass while content fails**, depending on agreed minimum fields. Report components separately and require supplemental details and remediation.

### Scenario M — Vendor DR report vs. customer failover failure

The vendor measures a 30-minute RTO for base storage; the customer requires 1 hour end-to-end, yet customer IdP/keys/DNS take over 2 hours. Who must act?

**Both responsibility boundaries and dependency design need review.** The vendor may satisfy its scoped commitment while customer business recovery fails. Align runbooks, integrations, and end-to-end tests.

### Scenario N — Vendor dashboard claims 100% despite missing records

Eight incidents occurred: 5 have full on-time timestamps, 3 lack timestamps. The report claims 100% SLA adherence. Reasonable?

**Insufficient evidence.** Report 5/5 measured on time and 3/8 unassessed with 5/8 data completeness. Never mark all 8 PASS.

### Scenario O — Security contact left the company

Customer teams need weekend key rotation, yet contract hotlines and contacts are disconnected despite a 24x7 SLA. Lesson?

Verify actual reachability, backup escalations, contact drills, and ownership. Log an operational-readiness finding rather than merely editing a phone number in a PDF.

### Scenario P — Logs containing other tenants

A customer demands full system raw logs to investigate an incident, which include other tenants' data. The vendor refuses. Is that an SLA breach?

**Not necessarily.** Inspect contract terms, privacy boundaries, and agreed evidence types. Vendors can supply redacted events, references, audit reports, or scoped forensic channels.

### Scenario Q — Unpatched vendor zero-day

A vendor cannot verify a fix on time because no upstream patch exists, yet it blocks the exploit path, tests the mitigation, and updates customers. Mark fixed?

**No.** Record `MITIGATED/CONTAINED` per evidence with a risk exception/escalation as needed. Track patching and verified remediation once available; evaluate SLAs per contract terms.

### Scenario R — Signed SLA unread by owners

A contract mandates 2-hour incident notice, yet SOC does not know the intake channel and the vendor emails a vacationing procurement buyer. Who owns this?

This is an **operationalization gap between contract and execution**. Evaluate vendor duties (correct designated channel?) and customer duties (maintaining contacts/OLAs), fix both sides, drill, and re-measure.

### Scenario S — One missed notification barely dents monthly rate

The vendor handles 200 routine requests on time and misses one critical incident notice badly. Reporting 99.5% overall, the vendor claims compliance. Sufficient?

Check **denominator definitions and per-obligation rules**. Incident notifications must not be diluted inside unrelated support request counts. If contracts carry per-critical-incident caps, one miss can breach regardless of high aggregate scores.

### Scenario T — Renewal overlooks new data flows

A SaaS initially processed non-sensitive files; now it handles regulated data and added a subprocessor. Keep the old Security SLA unchanged?

Trigger **material change / risk reclassification**, assessing data obligations, residency, retention, audits, and incident terms. Old clauses may not fit new flows; re-approve before expanding scope.

## 32. Conclusion

**A Security SLA** transforms third-party security duties into **scoped, measurable, verifiable, and governable** obligations. A credible Security SLA goes beyond promising "security, 24/7 support, and high uptime": it explicitly defines incident notification, vulnerability handling, access rights, data/retention, logging/evidence, subprocessor changes, DR/recovery, transition, and escalation triggers when unmet.

In **SECURITY_SECURITY_ASSURANCE**, every commitment must trace from **risk/security requirement to contract clause, clock/metric, evidence source, testing, finding, and residual risk decision**. Distinguish acknowledgment from containment, fix deployment from verified remediation, SLA timing PASS from control effectiveness PASS, accepted exceptions from fixed controls, and missing data from compliance.

Organizations may select different vendors and tolerate different risk levels, provided decisions rest on **clear shared responsibility, inspectable evidence, fourth-party controls, real response readiness, and tested exit options**. Assurance remains continuous as vendors, data flows, subprocessors, technologies, and threats evolve.

**A Security SLA builds justified confidence only when critical commitments move beyond signatures on a contract and are executed, measured, tested, and verified with evidence across the exact services and risks the organization relies upon.**
