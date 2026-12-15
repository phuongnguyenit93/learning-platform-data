# Vendor incident: Responding to supplier incidents and assuring dependency chain security

## 1. Learning objectives

After this lesson, learners can:

- Explain a **vendor incident** within a **third-party assurance** program and distinguish supplier incidents from routine service glitches, vulnerability advisories, security events, and confirmed data breaches.
- Identify **responsibility boundaries**, assets, services, data, identities, connections, and downstream fourth parties potentially impacted.
- Design notification intake, severity triage, timelines, response activation, and vendor coordination workflows.
- Evaluate vendor-supplied details using **independent customer-side evidence**: IAM, audit logs, asset inventories, data flows, integration configs, and system state.
- Plan **containment, eradication, recovery, and business continuity**, balancing security with operational continuity and evidence preservation.
- Define **evidence-based assurance** criteria proving relevant security controls were remediated, verified, and continue operating.
- Manage stakeholder notifications, personal data protection, action tracking, and incident closure with appropriately authorized residual risk acceptance.

This lesson sits in the **Third-party assurance** chapter of the `SECURITY_SECURITY_ASSURANCE` module. The focus is **evidence-based evaluation** that systems satisfy security objectives—from risk analysis, requirements, and security controls to testing, auditing, finding remediation, and sustaining continuous assurance across development and operations. When a supplier suffers an incident, the organization must assess risks to **its own** assets and data rather than merely forwarding vendor press releases.

## 2. What is a vendor incident?

A **vendor incident** is an event at a product, service, platform, or outsourcing supplier capable of impacting the **confidentiality**, **integrity**, **availability**, privacy, or compliance obligations of the consuming organization.

A vendor may include:

- **SaaS:** CRM, ticketing, HR, email, identity management systems.
- **Cloud/IaaS/PaaS:** compute, storage, databases, CDN, DNS, managed Kubernetes.
- **Managed Service Provider (MSP/MSSP):** system operations, privileged access, outsourced monitoring and response.
- **Software/release providers:** libraries, images, agents, package registries, update channels.
- **Data-processing partners:** payment processors, analytics, notification delivery, customer care.
- **Vendor subcontractors:** hosting, technical support, or subprocessors with access to data/services.

A vendor incident can involve **leaked credentials**, **unauthorized tenant data reads**, **tampered software update artifacts**, **ransomware outages**, **backup loss**, **compromised admin planes**, or **loss of processing-output integrity**.

### 2.1. Distinguishing easily confused states

| State | Meaning | Required action |
|---|---|---|
| **Security event** | Anomalous signal, not yet confirmed as an incident | Gather details and verify |
| **Vendor security incident** | Vendor confirms or organization holds evidence of security-impacting activity | Trigger impact assessment and coordination |
| **Service outage** | Service unavailable; root cause may be non-security | BCP/DR and verify data integrity |
| **Vulnerability advisory** | Flaw in product/service; not necessarily exploited | Asset exposure, mitigation, verification |
| **Suspected data exposure/breach** | Signs data may have been accessed/leaked | Identify data, subjects, scope, handling requirements |
| **Confirmed data breach** | Sufficient evidence per organizational criteria and applicable duties | Investigate, mitigate, evaluate regulatory/stakeholder notice |
| **Vendor assurance finding** | Vendor control fails to meet established requirements | Log in risk register and track remediation |

**A vendor incident does not automatically mean customer data was exfiltrated.** Conversely, a vendor saying "no evidence of exfiltration observed" does not prove data went untouched if logs are missing, investigation windows are incomplete, or scope remains unverified.

### 2.2. Why cannot all responsibility be shifted to the vendor?

Organizations typically retain responsibility for **integration permissions, shared data catalogs, tenant configurations, users, credentials, contracts, fallback plans, and customer impact**. A vendor may run infrastructure without necessarily knowing:

- Which organizational data was actually sent to them.
- Which organizational tokens/API keys connect to vendor accounts.
- Which users or groups hold access to sensitive data.
- Which downstream workflows consume vendor outputs.
- Notification duties, RTO/RPO thresholds, internal processes, and risk owners.

Therefore, a vendor notice is only **one source of evidence**, never replacing internal investigation and verification.

## 3. Objectives and principles of vendor incident response

A sound response workflow simultaneously pursues:

1. **Protecting users and data:** block unauthorized access; curb exposure or tampering.
2. **Sustaining business capability:** understand dependencies to enter degraded mode or switch vendors where authorized.
3. **Preserving evidence:** retain audit logs, config versions, artifacts, and vendor disclosures needed for reconciliation.
4. **Meeting obligations:** evaluate contracts, data protection laws, and appropriate notice duties.
5. **Evidence-based decisions:** separate `CONFIRMED`, `SUSPECTED`, `UNKNOWN`, and `NOT_APPLICABLE`.
6. **Eliminating attack paths:** revoke access, rotate credentials, patch integrations, fix configs, address root causes.
7. **Verified recovery:** confirm services, data, identities, and security controls operate cleanly again.
8. **Strengthening long-term assurance:** update risk assessments, contracts, control tests, dependency maps, and monitoring.

Execution principles:

- **Start from organizational impact scope**, not just vendor-declared severity.
- **Record UTC timestamps**, provenance, confidence, and last-updated times for key determinations.
- **Enforce least privilege** and approved changes; never widen access to "fix fast".
- **Never destroy traces** or launch unauthorized penetration tests against vendor infrastructure.
- **Never treat silence as safety**; missing telemetry is an observability gap.
- **Disclose conclusion limits** and govern residual risk rather than marking PASS under recovery pressure.

## 4. Shared responsibility and multi-party models

In third-party assurance, establish **who owns each control**, **who operates it**, **who supplies evidence**, and **who decides actions**.

### 4.1. Example responsibility matrix

| Activity | Vendor | Consuming organization | Verification point |
|---|---|---|---|
| Vendor platform investigation | Leads inside vendor-managed infra | Requests findings and scope limits | Vendor incident report, technical timeline |
| Customer tenant/config controls | Supplies features and guidance | Configures and reconciles live permissions | Tenant API, IAM exports, audits |
| Identifying affected org data | Provides data types, systems, tenant sets | Cross-checks inventory and data flows | Data catalog + vendor evidence |
| Revoking API tokens / OAuth grants | Can invalidate vendor-side | Revokes customer-managed grants, fixes integration | Effective token state, access tests |
| Business risk triage | Supplies technical impact details | Business/security owners decide | BIA, threat model, incident log |
| Stakeholder notifications | Per contract and own duties | Determines own independent obligations | Legal/privacy assessment |
| Service recovery | Fixes vendor platform | Tests end-to-end workflows and own data | Business tests, reconciliation |
| Verification and finding closure | Submits actions and fix proof | Independently reviews, accepts risk, or requests more | Control assessment, rechecks |

This table is an **illustrative model**. Actual duties follow contracts, service types, applicable laws, and practical control capability.

### 4.2. Fourth-party / nth-party incidents

Vendors may subcontract storage, data processing, email delivery, support, or CDNs. A **fourth-party** incident can impact your organization even if the prime vendor was not directly breached.

Ask:

- Which subcontractors does the prime vendor use for in-scope services/data?
- Do downstream parties access plaintext, keys, metadata, backups, or production?
- Do incident reporting duties **flow down the chain**, with an accountable prime-vendor contact?
- Can your tenant's data be separated from other tenants in the evidence?
- Are options ready to limit impact or swap supply chains if a shared dependency loses trust?

Never assume "two different vendors" means **zero shared risk**: both may rely on the same cloud, identity platform, or compromised update library.

## 5. Pre-incident readiness: vendor inventory and risk profiles

You cannot respond rapidly to a vendor incident if you do not know which vendors you rely upon and what rights they hold.

### 5.1. Vendor profiles to maintain

| Attribute | Illustrative example | Why it is needed |
|---|---|---|
| `vendor_id` / service | `vendor-crm-01 / CRM SaaS` | Links notices accurately to assets |
| Business owner | Customer operations | Confirms business impact |
| Technical/integration owner | CRM platform team | Revokes credentials and fixes integrations |
| Data owner / privacy contact | Data governance | Identifies obligations when data is impacted |
| Risk tier / criticality | High | Sets priority and assurance cadence |
| Data classification | Customer contacts, support history | Establishes breach impact levels |
| Integration inventory | OAuth apps, API keys, webhooks, SSO, file exports | Traces technical blast radius |
| Privileged access | Support accounts, remote admin, delegated IAM | Potential escalation paths |
| Regions / subprocessors | Storage regions, known subcontractors | Legal and technical scope analysis |
| Logging & evidence access | Vendor portal, tenant audit API | Identifies obtainable emergency data |
| Notification channel | Security contact, encrypted email, status portal | Prevents missed alerts |
| BCP / exit strategy | Data exports, alternate services, RTO/RPO | Business recovery |
| Contract & DPA refs | Security/data-processing agreements | Basis of duties and liabilities |
| Last assessment & findings | Latest review, open exceptions | Gauges pre-incident trustworthiness |

### 5.2. From third-party risk to response thresholds

A vendor storing sensitive data or holding production privileges needs stricter escalation and verification than disconnected software.

Classify using:

- Types and volumes of data processed by the vendor.
- Access rights: read-only, write, admin, signing keys, CI/CD, or remote support.
- Availability dependence: does a vendor outage halt critical operations?
- Substitutability, data portability, recovery, and data-loss tolerance.
- Propagation paths upon vendor compromise: OAuth grants, webhooks, DNS, binary updates, SSO.
- Fourth-party count and processing-chain transparency.
- Audit/evidence adequacy and independent verification feasibility.

**Risk tiers do not replace live triage.** A low-tier vendor can cause major harm if recent changes expanded permissions or added new data before inventory updates caught up.

## 6. Contractual bindings and incident notification mechanisms

An assurance program designs vendor incident requirements and channels **in advance**. Do not wait for an incident to hunt down contact addresses.

### 6.1. Contract/DPA clauses to examine

- **Definition of notifiable incidents:** security incidents, personal data breaches, outages, material control shifts.
- **Notification clock trigger:** upon vendor detection, confirmation, or reasonable suspicion per contract wording.
- **Notification and update deadlines:** clear time units, timezones, channels, handling of incomplete facts.
- **Minimum content:** description, timestamps, affected data/tenants/regions, CIA impact, actions taken, contacts.
- **Supplemental updates as facts evolve:** update schedules, root-cause reports, remediation outcomes.
- **Investigative assistance:** logs, metadata, appropriate artifacts, timelines, specialist contacts.
- **Evidence preservation:** retention, integrity, access bounds, forensic handling.
- **Subprocessors:** incident flow-down duties and identifying affected parties.
- **Remediation governance:** root-cause fix plans, testing/reassessment, appropriate verification rights.
- **Business continuity and exit:** data exports, restores, availability, transition aid when needed.
- **Access control and secure transmission:** notice destinations, avoiding insecure transmission of sensitive details.

**No single notification deadline applies across all vendor incidents.** Thresholds vary across contracts, jurisdictions, organizational data roles, data categories, and industries. Legal/privacy teams must establish actual duties rather than copying a default number from training examples.

### 6.2. Initial notices may be incomplete

Early notices often contain many `UNKNOWN` fields. Accept incomplete initial reports if they separate verified facts from unknowns and state when updates will arrive. **Never delay initial notices waiting for final root cause** when applicable duties require early notification.

A strong notice separates:

- **Confirmed facts:** evidence-backed items.
- **Suspected impact:** hypotheses under investigation.
- **Unknowns:** blind spots and missing data sources.
- **Actions taken:** containment and forensic preservation already executed.
- **Customer action requested:** vendor-recommended steps, rationale, and urgency.
- **Next update:** scheduled time/trigger and accountable contact.

### 6.3. Verifying notice authenticity

Threat actors exploit vendor incidents to send phishing, demand credential swaps, or impersonate support. Upon receiving notice:

- Cross-check via **pre-registered channels** rather than blindly clicking email links.
- Verify sender identity, tenant, and incident reference inside authorized support portals.
- Never share passwords, OTPs, or private keys with anyone claiming to represent the vendor.
- Archive original notices with metadata per policy and access limits.
- Establish a "single source of truth" for approved communications.

## 7. Detecting and intaking vendor incident signals

The vendor is not always the first to report a vendor incident.

### 7.1. Detection channels

| Source | Signal | Limitations |
|---|---|---|
| Official vendor notice | Incident ID, affected tenants/services, response plan | May be delayed or omit full scope |
| Status page / service health API | Service/region degradation or outage | Not every availability fault is a security incident |
| Tenant audit logs | Unusual token/role use, data exports, logins, admin actions | Log scope may be narrow with short retention |
| Organizational IAM/SSO logs | Vendor app consents, token issuance, session access | Misses vendor backend activity |
| API gateway/network logs | Traffic to/from vendor endpoints, webhooks | TLS hides payload contents |
| Data classification/transfer logs | Datasets sent to vendor, file/export IDs | Relies on existing controls |
| EDR/SIEM and cloud audits | Remote support activity, agent updates, API token use | Requires correlating identity and origin |
| Dependency/asset monitoring | Vendor misses SLOs, endpoint drops | Root cause may be opaque |
| Researcher/partner reports | Vulnerabilities or leaked-data proof | Must verify before asserting |
| Fourth-party notices | Subprocessor or infra host announces incident | Hard to tell which prime tenants are affected |

### 7.2. Minimum intake record

Regardless of source, responders should record:

- Vendor ID, service, tenant/account, and owner.
- **Vendor-stated incident start**, **vendor detection**, **customer awareness**, **log-collection times**: track each milestone separately.
- Notification source, event/incident reference, and copy of original notice.
- Stated incident type, confidence level, and alternative hypotheses.
- Potentially affected assets, user groups, data categories, regions, integrations.
- Proposed actions, execution risks, and approvers.
- Notification obligation deadlines if determined; otherwise assign clarification to legal/privacy owners.
- Next update schedule, communication owner, and vendor contact.

Never collapse "vendor detected at 10:00" with "incident actually began at 10:00"; true start times often shift back during forensics.

## 8. Triage and severity classification

Severity **to your organization** can differ from the vendor's view. A vendor may rate impact "Limited", yet if your affected tenant holds write privileges into sensitive infrastructure, risk may be high.

### 8.1. Assessment dimensions

| Dimension | Question |
|---|---|
| **Confidentiality** | What data, tokens, metadata, keys, or customer records could leak? |
| **Integrity** | Could calculations, records, configs, exports, update agents, or build artifacts be altered? |
| **Availability** | Which critical processes lose availability? How soon must BCP/DR activate? |
| **Privilege/exposure** | Does the vendor hold admin, remote support, OAuth, API tokens, signing keys, or network access? |
| **Scope** | All tenants, one region, one product, one subprocessor, or a single endpoint? |
| **Timing** | When did it start, how long could credentials be abused, and do logs cover that window? |
| **Evidence confidence** | Confirmed by vendor or merely suspected? Any independent corroboration? |
| **Regulatory/contractual** | Are regulated data categories or strict contractual deadlines involved? |
| **Business criticality** | Does it affect core services, payments, BIA, or recovery objectives? |
| **Correlated exposure** | Do multiple vendors or environments share platforms/credentials? |

### 8.2. Conditional classification example

- **Critical:** credible evidence shows vendor-held privileged credentials were abused in production, or an update artifact was tampered with to run unauthorized code across critical systems.
- **High:** sensitive data potentially accessed, vendor identity holds broad privileges, or an outage threatens BIA targets.
- **Medium:** confirmed limited tenant impact with workarounds, needing tracked approvals and follow-up.
- **Low/Informational:** advisory verified inapplicable to current scope; still record rationale and verification source.

These are **examples**, not a replacement for your organization's severity scale. When data is sparse, pick a cautious interim triage tier while clearly separating **potential** impact from **confirmed** impact.

## 9. Mapping impact scope and propagation paths

Sound triage requires knowing which systems connect to the vendor, what data flows there, and indirect propagation paths.

```mermaid
flowchart TD
    V["Vendor SaaS / Cloud / MSP"] --> A["Tenant & user identities"]
    V --> B["API / OAuth integration"]
    V --> C["Stored & processed data"]
    V --> D["Subprocessor / fourth party"]
    B --> E["Internal CRM / ERP"]
    B --> F["Webhook / downstream automation"]
    A --> G["SSO / IAM / privileged access"]
    C --> H["Data owners / privacy"]
    D --> I["Shared infrastructure"]
    E --> J["Business service continuity"]
    F --> J
    G --> K["Credential & access containment"]
    H --> L["Breach impact assessment"]
    I --> J
```

The diagram depicts relationships to **investigate and verify**. Not every vendor has all these links.

### 9.1. Data-flow and data-lineage

Ask:

1. **What data types** does the organization send: directly, on schedule, or event-driven?
2. Does the vendor keep copies, backups, indexes, audits, or exports?
3. Can support/subprocessor accounts read plaintext?
4. Does the data hold identifiers, sensitive categories, children's data, transactions, or secrets?
5. Was data forwarded to **downstream partners** or synced back into internal systems?
6. Are transaction IDs or event IDs reconciled to pinpoint records inside the incident window?
7. What do data residency/retention and deletion commitments imply for forensics?

Data **encrypted at rest** is not automatically safe if vendor components decrypt it for processing or attackers gain application-plane access. Check actual access paths, key scope, and accessed data types.

### 9.2. Identities and integration paths

Inspect:

- SSO/SAML/OIDC apps, OAuth grants, and scopes.
- API keys, refresh tokens, service accounts, and secrets used by/for the vendor.
- Remote access VPNs, privileged support accounts, and cloud cross-account roles.
- Webhook endpoints, signatures, allowlists, and retry semantics.
- Artifact registries, package update channels, service connectors, and automations.
- User groups holding export, impersonation, or tenant admin privileges.

A vendor holding a narrow read-only OAuth scope creates a very different blast radius than one holding rights to **read all mailboxes or modify cloud resources**. Evaluate **effective privileges**, not just app or role names.

### 9.3. Fourth-party and correlated risk

Ransomware at a vendor can knock out both APIs and support channels. A breached subprocessor may hit two vendors you thought were independent. Document shared dependencies such as cloud providers, identity, DNS, CDN, payment rails, and backup services—without inventing internal details absent evidence.

## 10. Coordinated response workflow and decision gates

Vendor incidents typically require two parallel tracks: the vendor fixes its platform while your organization limits exposure and verifies its own boundaries.

```mermaid
flowchart TD
    A["Vendor notice / internal signal"] --> B["Validate source + open incident"]
    B --> C["Triage CIA, data, privileges, BIA"]
    C --> D["Preserve evidence + scope assets"]
    D --> E{"Immediate risk?"}
    E -->|"Yes"| F["Approved containment / revoke access"]
    E -->|"No / unclear"| G["Monitor + obtain evidence"]
    F --> H["Vendor investigation + root cause"]
    G --> H
    H --> I["Remediation evidence + internal verification"]
    I --> J{"Security / business gates met?"}
    J -->|"No / UNKNOWN"| K["Finding, residual risk, further checks"]
    K --> I
    J -->|"Yes"| L["Recovery / service owner sign-off"]
    L --> M["Post-incident review + continuous assurance"]
```

Evidence preservation, containment, and legal notice evaluations often run **in parallel**, depending on urgency. Never wait for a final vendor root-cause report if active access paths risk immediate abuse and require authorized action.

### 10.1. Role groups

| Role | Responsibility |
|---|---|
| **Incident commander** | Coordinates response, sets priorities and incident status |
| **Vendor management / procurement** | Verifies contacts, contracts, escalations, and remediation pledges |
| **Security operations / IR** | Triage, threat hunting, containment, evidence, and verification |
| **IAM/platform/integration owner** | Revokes access, rotates keys, adjusts APIs, SSO, networks, data flows |
| **Business service owner** | Confirms BIA impact, degraded modes, and authorizes reopening |
| **Data owner/privacy/legal** | Identifies impacted data and notification duties |
| **BCP/DR lead** | Activates alternate providers or process restores |
| **Communications lead** | Aligns messaging internally and to customers/partners |
| **Evidence custodian/reviewer** | Protects logs/artifacts and independently reviews conclusions |

Smaller organizations may combine roles, yet **high-privilege actions, risk acceptance, and external notices** still require clear authorization.

### 10.2. GO/NO-GO decision gates

- Should we pause API connectivity or retain read-only access?
- Must we revoke all OAuth grants/secrets immediately, or prepare replacement consumers first?
- Should we halt data syncs from the vendor to prevent ingesting tampered data?
- Do we have enough facts to classify data and trigger reporting duties?
- The vendor fixed its side, yet are **tenant permissions** and downstream data clean?
- Is evidence sufficient to move from containment to recovery, or is a time-bound exception needed?

Record **who approved, which assets, expected outcome, business impact, and recheck criteria** for every decision.

## 11. Containment when a vendor may be compromised

Containment limits impact prior to complete forensic conclusions. No single action fits every incident.

### 11.1. Measures to consider

| Scenario | Actions the organization can take | Required verification |
|---|---|---|
| Vendor API token potentially exposed | Revoke/rotate keys, tighten scopes, pause integration temporarily | Old key rejected, new consumer properly scoped |
| OAuth app/vendor connector untrusted | Revoke scoped grants/sessions, review app permissions | Effective grants and token state |
| Remote support account compromised | Disable/quarantine account, tighten remote access | IAM/VPN logs, session invalidation |
| Vendor pushes tampered data | Halt ingestion, quarantine records, reconcile against source | Data integrity and pipeline state |
| SaaS compromised yet minimal ops needed | Controlled read-only or alternate workflow | BIA minimum service, auditing, exposure |
| Agent/update supply chain suspected | Pause rollouts per policy, check artifact provenance | Runtime digests/versions and release origin |
| Cloud service outage | Failover/degraded mode per DR runbook | RTO/RPO, data correctness, IAM/security gates |

**Weigh containment side effects:** revoking a shared access key can halt dozens of workflows, yet keeping a potentially leaked key prolongs unauthorized access. Weigh severity, confidence, credential lifetimes, substitutability, and authority.

### 11.2. Avoid destroying evidence

Prior to deleting tenants, wiping accounts, overhauling permissions, or purging logs, coordinate with evidence custodians to save key metadata: grant IDs, sessions, audit exports, before/after configs, message IDs, assets, and timestamps. If active harm requires immediate containment, act first while documenting **what was lost, why, and resulting conclusion limits**.

### 11.3. Never attack vendor systems

Customers may inspect data **within their own tenants and systems** per contracts/permissions. Never run intrusive scans, test exploits, access cross-tenant logs, or use unauthorized vendor accounts to "verify" an incident. Requests touching vendor infrastructure must go through authorized security contacts.

## 12. Evidence preservation and chain of custody

Vendor incident evidence spans **multiple custodians**—parts collected internally and parts visible only to the vendor.

### 12.1. Evidence sources to catalog

| Source | Contents | Notes |
|---|---|---|
| Vendor incident notice | Scope, conditions, timeline, actions, update milestones | Keep every version; never overwrite prior notices |
| Vendor technical report | Root cause, attack path, affected assets, remediation | Distinguish confirmed facts from preliminary views |
| Tenant audit exports | Logins, admin actions, exports, token use, configs | Check coverage, permissions, retention |
| Enterprise IAM logs | SSO, OAuth consents, refreshes, privileged sessions | Correlate identities across systems |
| API/access/proxy logs | Endpoints, timestamps, token IDs, sources, responses | IPs may be proxies/shared NAT; avoid over-inferring |
| Data transfer inventory | Datasets, job IDs, file hashes if any, destinations | Reconcile potentially exposed/altered data |
| Artifact/build evidence | Update digests, registries, signatures, SBOMs where relevant | Signatures weaken if signing keys lost trust |
| Cloud/network inventory | Roles, firewalls, routes, external endpoints | Verify effective state post-fix |
| Internal decision log | Who approved revocations, failover, notices, reopens | Accountability |
| Recheck outcomes | Post-remediation access, API, data, monitoring results | Proves effective remediation |

### 12.2. Preservation rules

- Every artifact carries **source, collector, timestamp, scope, method, and evidence ID**.
- Retain originals or verifiable references with checksums/hashes where appropriate.
- Record UTC times and timezone/clock-skew handling; vendor clocks may drift from internal systems.
- Restrict view access by role; logs can contain PII, topology, emails, and staff IDs.
- Use tamper-resistant storage with retention aligned to regulations and forensics.
- Log chain-of-custody transfers to reviewers, legal, or investigators.
- Never store plaintext tokens, passwords, secrets, or unneeded sensitive data in tickets/chat.
- Missing logs or expired retention must be marked `UNKNOWN`, never fabricated.

### 12.3. Vendor-provided evidence has limits

A dashboard screenshot or statement saying "we have fully remediated" is insufficient to govern customer risk. Request **scope definitions**, **entry vectors**, **assets and timestamps**, **retest outputs**, **data gaps**, and **tenant-specific impact**. If multi-tenant privacy bars raw logs, ask for **verified attestations, bounded extracts, technical briefings, or independent assessment outputs** per contract, explicitly noting remaining confidence levels.

## 13. Data and privacy impact analysis

When customer, employee, or partner data may be impacted, coordinate with data owners, privacy, and legal to classify.

### 13.1. Questions to answer

- **What:** which data groups and fields actually resided at the vendor?
- **Whose:** which data subjects/tenants, substantiated counts, and sensitivity?
- **Where:** regions, backups, subprocessors, and transfer paths?
- **When:** access window, detection time, and containment time?
- **Who:** which principals or parties could access data, under what privileges?
- **How:** metadata-only access, plaintext reads, exports, modifications, or deletions?
- **Evidence:** which logs prove or fail to prove activity? Any gaps?
- **Obligations:** which laws/contracts apply to each party's role?
- **Actions:** mitigations, notice contents, contacts, and update timelines?

For personal data, notification duties depend on country/region, **controller/processor (or equivalent) roles**, data sensitivity, risk level, and awareness timestamps. **Never apply one universal deadline.**

### 13.2. "Data resided at vendor" differs from "data was exposed"

A data inventory shows the vendor **could** reach data; it does not prove an attacker read all of it. Conversely, incomplete access logs forbid ruling out impact merely because no export event appeared.

A responsible assessment separates:

- **Data held/processed:** data confirmed present at the vendor.
- **Data accessible under compromised privilege:** data reachable via compromised permissions and technical paths.
- **Observed accessed/exported/modified:** concrete activity backed by evidence.
- **Impact unresolved:** data/scope inconclusive due to missing evidence.

This structure avoids both **exaggerating** and **downplaying** risk.

### 13.3. Integrity and vendor-returned outputs

Look beyond exfiltration. If a vendor supplies anti-fraud, payment, audit, or risk-scoring outputs, attackers can **tamper with results** without downloading data. Reconcile records against authoritative sources, transaction IDs, checksums, and business rules to catch altered data.

## 14. Investigating credentials, tokens, and integration rights

Many vendor incidents spread to customers via **legitimately issued credentials**.

### 14.1. Access categories

| Access type | Risk | Evidence to inspect |
|---|---|---|
| Long-lived API keys | Usable from anywhere unless bound | Key ID, scope, last-used, revocation state |
| OAuth delegated grants | Vendor app reads/writes data on users' behalf | App ID, consented scopes, user groups, token events |
| Service principals/workload identities | Vendor automation holds broad or cross-account rights | Effective IAM, trust policies, audits |
| SSO/federation | Logins or sessions mediated by vendor | Assertion/token metadata, sign-in logs |
| Remote admin/MSP | Vendor can modify production | Privileged access logs, session recordings per policy |
| Signed webhook requests | Forged messages trigger workflows | Signature checks, key rotation, replay defense |
| Code signing/update channels | Artifacts trusted even if source is compromised | Signer state, artifact digests, provenance |

### 14.2. Rotation is more than changing one value in Secret Manager

Verify:

1. Which systems **use the old credential** and where might tokens be cached?
2. Could the credential sit in backups, logs, images, or CI variables?
3. Do refresh tokens, sessions, sibling API keys, or equivalent delegated grants exist?
4. Does revocation take effect immediately, or suffer TTL/propagation delays?
5. Are the new credential's rights narrowed to **least privilege**?
6. Did consumers switch to the new credential, operate properly, and emit logs?
7. Does testing prove the old token is denied access to sensitive in-scope resources?

**An API returning "revoke success" is insufficient**, especially across caches, environments, and multiple credential types. Verify **effective state** and post-change audit events.

### 14.3. Webhooks and vendor-pushed data

When a vendor pushes callbacks/webhooks, risks stem from forged messages or altered payloads:

- Authenticate origin via designed mechanisms (signatures, mTLS, gateway) with managed secrets/keys.
- Block replays via timestamps/nonces/event IDs per contract.
- Restrict endpoint privileges and updatable data scopes.
- Cross-check business state from an authoritative source when webhooks serve only as signals.
- Enforce idempotency so retries avoid duplicate transactions.
- Quarantine messages while vendor trust remains unverified.

Never assume "HTTPS" proves a payload came from the legitimate vendor: TLS protects the pipe, whereas **application and content authenticity** depend on architecture.

## 15. Customer-side verification via queries and reconciliation

Examples below illustrate **read-only analysis** over authorized organizational data. Never run directly against unchecked database schemas, nor treat examples as asserting facts about any real vendor.

### 15.1. Integration audit query example

Suppose events are normalized into `integration_audit` with columns `event_id`, `vendor_id`, `principal_id`, `action`, `outcome`, `occurred_at`, `resource_id`, and `tenant_id`.

An illustrative PostgreSQL query listing **successful** vendor actions within a suspected impact window:

```sql
SELECT
    vendor_id,
    tenant_id,
    principal_id,
    action,
    resource_id,
    COUNT(DISTINCT event_id) AS unique_events,
    MIN(occurred_at) AS first_seen,
    MAX(occurred_at) AS last_seen
FROM integration_audit
WHERE vendor_id = 'vendor-crm-01'
  AND occurred_at >= TIMESTAMPTZ '2026-11-27T00:00:00Z'
  AND occurred_at <  TIMESTAMPTZ '2026-11-29T00:00:00Z'
  AND outcome = 'success'
GROUP BY vendor_id, tenant_id, principal_id, action, resource_id
ORDER BY unique_events DESC;
```

Meaning and limits:

- Counting distinct **event IDs** reduces double-counting from pipeline retries.
- Zero matching events **does not prove** zero vendor/principal activity if logs are missing, ID schemas changed, or retention expired.
- `success` reflects producer contract semantics, not necessarily confirmed external data export.
- Account for clock skew, ingestion lag, and vendor-revised compromise windows.
- Resource IDs can be sensitive; restrict queries and evidence storage to authorized personnel.

### 15.2. Token and IAM reconciliation

Run comparisons across:

```text
Vendor integration inventory (approved)
                ↕
IAM/OAuth grants & active tokens (observed)
                ↕
Enterprise sign-in/API audit logs
                ↕
Vendor tenant audit (if available)
                ↕
Effective permissions after remediation
                ↕
Approved exceptions / compensating controls
```

If a vendor claims remediated yet `effective grants` exceed baseline or old secrets still work, the organizational finding **remains open**. If vendor logs lack detail while internal IAM logs remain intact, bound the assessment using internal data while documenting unknowns.

### 15.3. Checking data transfers

For export jobs or file transfers, reconcile by job ID, **independently generated** checksums, record counts, data classification, destination, and timeframe. Checksums prove two copies share identical bytes under measurement rules; they **do not prove who viewed the data** and never replace access audits.

## 16. Questions to send the vendor during investigation

Effective questions must be **specific, answerable, and tied to customer impact**.

### 16.1. Timeline and root cause questions

1. When did the vendor determine suspicious activity began, was detected, and was blocked? Which milestones are log-confirmed?
2. What was the initial access vector or failure mode? Were there multiple entry paths?
3. Which principals, systems, regions, or subprocessors were affected?
4. What privilege level was reached—plaintext reads, key access, data modification, or spoofed notices?
5. Were persistence, lateral movement, logging impairment, and artifact supply chains evaluated?
6. Are there time windows or systems lacking sufficient forensic telemetry?
7. What conditions give the vendor confidence unauthorized access is blocked?

### 16.2. Tenant and data questions

1. Does the organization's specific tenant/account fall inside or outside the confirmed scope? Basis?
2. Which data could be reached: metadata, backups, export files, plaintext, keys, or subprocessor stores?
3. Is there evidence data was **read, exported, modified, or deleted**? How were they distinguished?
4. Can sanitized event IDs, timestamps, and metadata be shared within tenant scope?
5. How did the vendor reconcile logs, DB audits, object access, and network egress?
6. Do affected copies sit outside primary vendor systems?
7. Which facts remain undetermined, and when will updates arrive?

### 16.3. Remediation and forward-looking questions

1. Which privileges, credentials, sessions, and service accounts were revoked?
2. Which systems/images/artifacts were rebuilt, patched, rolled back, or provenance-checked?
3. Which security controls failed and how was restored effectiveness proven?
4. Was an independent/forensic review performed, and under what scope limits?
5. Does the vendor require customers to rotate keys, change configs, upgrade connectors, or export data?
6. What test shows the incident path is no longer reproducible in scope?
7. Do root-cause action items have owners, deadlines, and recheck dates?
8. How did the vendor strengthen detection, logging, segmentation, and notification?
9. Could this recur across other tenants, versions, or subprocessors?
10. Are there lasting changes to contracts, data flows, service levels, or access privileges?

For details the vendor cannot yet share, log **reason, alternative evidence, impact of the unknown, and next follow-up**; neither treat refusal automatically as proof of misconduct nor treat it as PASS.

## 17. Business continuity, disaster recovery, and exit strategy

For critical vendors, incidents may require sustaining operations or failing over to alternatives. **Business continuity** and **security containment** must align.

### 17.1. Options

| Strategy | When considered | What to verify |
|---|---|---|
| Continue vendor in restricted mode | Minimal functions stay safe | Approved privileges, logs, data, exceptions |
| Pause one integration | Token/vendor backend carries high risk | Business impact, transaction backlogs, retries |
| Switch to secondary provider | Truly independent alternate exists | Data mapping, legal/privacy, capacity, credentials, tests |
| Manual operations | BIA-authorized business fallback exists | Integrity, approver identity, reconciliation capability |
| Restore from own backups | SaaS/provider data no longer trusted | Backup freshness, RPO, access rights, encryption |
| Exit/terminate contract/vendor | Trust unrecoverable or duties unmet | Data exports, cleanup, continuity, exit verification |

### 17.2. Easily missed dependencies

- Data export works only via the vendor's downed API.
- Backups live in the same compromised account/subprocessor.
- Failover credentials share the same IdP as the vendor.
- Replacement vendor lacks data-processing authorization or workflow integration.
- Switching providers can trigger **duplicate transactions**, especially in payments or messaging.
- Vendor-synced data may be corrupted; requires source-of-truth reconciliation.
- Backup/alternate provider logging, auditing, WAF, identity, and retention lag baseline.

An alternate provider on a slide is not a **verified exit strategy** without testing data exports, mapping, capacity, privacy, IAM, and business workflows.

### 17.3. Security recovery gate

Before reconnecting a vendor or re-enabling disabled features:

1. Vendor publishes scope and remediation status backed by appropriate evidence.
2. Organization verifies in-scope credentials, OAuth grants, remote access, and networks.
3. Exchanged or restored data passes integrity checks where needed.
4. Bilateral audit pipelines and security monitoring meet requirements.
5. Critical business functions pass testing, with RTO/RPO or equivalent targets logged.
6. Recurrence detection, rollback options, and monitoring owners are in place.
7. Unknowns/exceptions carry owners, deadlines, and authorized acceptance.
8. Decision-maker signs **GO/NO-GO** citing supporting evidence.

"Vendor status page turned green" never automatically means **the customer tenant is safe** or data is reconciled.

## 18. Eradication and remediation across vendor boundaries

Vendors fix their platforms; organizations must fix **their own internal conditions** open to abuse.

### 18.1. Separating duties

| Layer | Vendor tasks | Organization tasks |
|---|---|---|
| Vendor root cause | Patch flaws, remove persistence, rebuild, forensics | Request evidence and evaluate sufficiency |
| Vendor credentials | Revoke vendor-issued sessions/tokens | Revoke org-issued grants/keys and verify effectiveness |
| Tenant configuration | Harden global guardrails, patch service | Tighten tenant RBAC, MFA, retention, logging |
| Data integrity | Restore or reconcile vendor source | Check synced/exported records in org systems |
| Supply chain | Inspect builds, signing keys, release artifacts | Inventory deployed versions, pin approved artifacts |
| Monitoring | Improve logging, detection, alerting | Independently monitor tenant/API/identity and check coverage |
| Future resilience | Fix vendor BCP/DR | Test exit strategies, alternatives, data portability |

A vendor-marked `FIXED` action item must translate into **verifiable outcomes** such as "IAM scope reduced", "old token denied", "affected builds gone", "new policy active", or "mandatory audit events arriving at sink".

### 18.2. Fix root behavior, not just symptoms

If a vendor connector pushed bad data because an account was hijacked, deleting one bad row fails if the credential still writes and workflows trust all webhooks. Check sequentially: **initial access**, **identity**, **integration flaw**, **downstream rights**, **data reconciliation**, and **post-fix monitoring**.

## 19. From incidents to third-party assurance controls

Every requirement must link to **control objective**, **evidence source**, **testing method**, and **owner**.

| Control ID | Objective | Verification criteria | Evidence |
|---|---|---|---|
| TPA-INC-01 | Critical vendors have reliable notice channels | Contacts and notification routes tested | Vendor register, tabletop outputs |
| TPA-INC-02 | Notice definitions/timing clear per duties | Applicable contracts/DPAs, escalations, owners | Contract mappings, decision records |
| TPA-INC-03 | Vendor data scope and privileges inventoried | Data, integrations, principals have owners | Data flows, IAM inventory, asset IDs |
| TPA-INC-04 | Incidents independently assessed customer-side | Triage includes local logs and impact review | Log refs, IAM/config snapshots |
| TPA-INC-05 | Containment takes effect | Tokens/roles/networks actually changed and tested | Revocation states, read-only checks |
| TPA-INC-06 | Evidence protected | Chain of custody, access, retention met | Evidence register, integrity metadata |
| TPA-INC-07 | Vendor remediation verified | RCA/actions, retest, clear scope | Vendor reports + customer validations |
| TPA-INC-08 | Continuity plans ready | BIA/DR/exit scenarios rehearsed | Recovery drills, RTO/RPO |
| TPA-INC-09 | Unknowns/residual risks owned | Zero unapproved overdue findings | Risk register, approvals |
| TPA-INC-10 | Post-incident monitoring active | Audits, detections, alert routing tested | Health metrics, canary evidence |

### 19.1. Evidence layers

1. **Design evidence:** contracts, policies, data flows, BIA, vendor risk profiles.
2. **Declared evidence:** vendor advisories, remediation pledges, responsibility diagrams.
3. **Observed evidence:** tenant configs, IAM, audits, data transfers, live states.
4. **Test evidence:** revocation checks, integration tests, data reconciliations, tabletops, DR/failover.
5. **Operational evidence:** monitoring receives events, controls remain effective post-fix.
6. **Closure evidence:** finding owners, results, reviewers, settled residual risks.

**A SOC 2/ISO report substantiates the examined scope and period per the report; it does not guarantee zero incidents occurred or that remediation for a new incident is complete.** Inspect scope, exceptions, report dates, and post-period changes; never use certificates alone to close incidents.

## 20. Sample vendor incident and assurance evidence record

The YAML below is **entirely fictional**, serving as an internal template for learning evidence tracking rather than a mandatory GRC/SIEM schema.

```yaml
incident_id: VEND-INC-2026-042
vendor:
  vendor_id: vendor-crm-01
  service: "CRM SaaS"
  contract_ref: "CONTRACT-CRM-2025"
  tenant_id: "tenant-example"
incident:
  type: "Suspected unauthorized access to vendor integration"
  status: INVESTIGATING
  detected_by: "Internal IAM alert and vendor notice"
  vendor_reference: "VENDOR-SEC-042"
  first_known_at: "2026-11-28T02:00:00Z"
  vendor_notified_at: "2026-11-28T03:00:00Z"
  customer_received_at: "2026-11-28T03:12:00Z"
scope:
  environments: ["production"]
  integrations: ["crm-oauth", "crm-webhook"]
  data_categories: ["customer-contact", "support-case"]
  confirmed_compromised: []
  potentially_affected:
    - "Vendor integration credential under investigation"
    - "CRM records accessible under previous OAuth scopes"
  unknown:
    - "Exact data reads before vendor telemetry was preserved"
impact:
  confidentiality: "POTENTIAL"
  integrity: "UNKNOWN"
  availability: "MINOR_DEGRADATION"
actions:
  - id: VEND-ACT-01
    owner: "iam-team"
    objective: "Rotate and revoke exposed integration credentials"
    execution_status: "PENDING"
    verification: "Old grant and token no longer accepted"
  - id: VEND-ACT-02
    owner: "crm-platform"
    objective: "Reconcile affected CRM data and webhook deliveries"
    execution_status: "PENDING"
    verification: "Source-of-truth reconciliation completed"
controls:
  - id: TPA-INC-05
    status: PENDING_VALIDATION
  - id: TPA-INC-07
    status: UNKNOWN
evidence_refs:
  - "evidence://vendor-inc-042/vendor-notice-v1"
  - "evidence://vendor-inc-042/iam-audit-window"
  - "evidence://vendor-inc-042/integration-inventory"
owners:
  commander: security-incident-response
  vendor_management: procurement-security
  business: customer-operations
  privacy: privacy-office
next_review: "2026-11-29T03:00:00Z"
```

**Be careful with the example:** `status: INVESTIGATING` and `execution_status: PENDING` indicate neither conclusion nor execution has finished. `evidence://` strings are illustrative paths, not proof artifacts exist. Store real, access-controlled, traceable evidence before marking `VERIFIED`.

### 20.1. Before/after action table

| Finding | Expected | Observed before | Action | Evidence after | Closure criteria |
|---|---|---|---|---|---|
| Vendor OAuth scope too broad | Approved CRM scope only | Grant allows full export | Revoke, reissue minimal scope | Effective grant and token test | Old rights gone and workflow passes |
| Vendor webhook lacks content auth | Signature/timestamp checked properly | Source IP only | Add validation and key rotation | Negative/positive tests | Forged messages denied, valid ones run |
| Missing export events in logs | Complete in-scope auditing | Sink had gap | Fix collector, add reconciliation | Pipeline health, test events | UNKNOWN gap recorded, source live |
| Vendor fix lacks evidence | Scoped remediation and tests | Generic press statement only | Request RCA, technical evidence | Bounded report + local check | Reviewer accepts with basis |

## 21. Incident closure criteria and residual risk governance

An incident may exit emergency response when:

1. **Scope** of data, identities, integrations, and critical assets is assessed or uncheckable areas are explicitly noted.
2. **Risky access paths** are disabled/narrowed or covered by approved compensating controls.
3. **Vendor remediation** is adequately described, with execution and retest evidence for relevant controls.
4. **Customer tenant/integration state** is independently verified rather than relying solely on vendor statements.
5. **Data integrity** and related transactions are verified or tracked in an owned open case.
6. **Business services** meet approved functionality with clear recovery conditions.
7. **Notification duties** are reviewed and fulfilled by authorized functions as needed.
8. **Audit/detection** captures events and monitors recurrence; data gaps are disclosed.
9. **Findings** carry owners, risk levels, deadlines, and recheck proof or approved exceptions.
10. **Incident commander/business/security reviewers** sign off closure per workflow.

Emergency response need not wait for every long-term improvement to finish, provided **open findings never vanish**. They must stay in the risk register with owners and due dates.

### 21.1. Distinguishing statuses

| Status | Meaning |
|---|---|
| `OPEN / INVESTIGATING` | Verifying source, scope, and impact |
| `CONTAINED_IN_SCOPE` | Identified risk paths blocked within documented scope |
| `VENDOR_REMEDIATED` | Vendor claims fixed; customer verification not yet assumed |
| `VALIDATION_PENDING` | Effective-state checks incomplete |
| `VERIFIED_IN_SCOPE` | Defined goals substantiated by in-scope evidence |
| `PARTIALLY_VERIFIED` | Some criteria met, gaps remain |
| `UNKNOWN` | Insufficient data to conclude a key aspect |
| `EXCEPTION_APPROVED` | Residual risk accepted for a bounded period with owner |
| `CLOSED_WITH_FOLLOWUPS` | Urgent impact handled; long-term findings tracked |
| `REOPENED` | New evidence alters prior conclusions |

Names are suggestions, not rigid standards. Organizations may use their own labels while preserving the **semantic boundary between actions taken and verified outcomes**.

## 22. Metrics measuring vendor incident program effectiveness

| Metric | Meaning | Common misinterpretation |
|---|---|---|
| **Critical vendor coverage** | Critical vendors with verified inventory, owner, contacts, and IR plan / total critical vendors | Omitting shadow SaaS from denominator |
| **Notification timeliness** | Elapsed time from contract-defined trigger to vendor notice | Using time org read email instead of trigger |
| **Customer awareness latency** | Time from vendor notice or first signal to internal incident creation | Missing intake channels |
| **Impact assessment latency** | Time from awareness to initial asset/data impact triage | Preliminary triage is not final RCA |
| **Credential containment time** | Decision to revoke until effective access is blocked | Measuring only button-click time |
| **Evidence completeness** | Records holding source, timeline, scope, owner, before/after, review | Counting vendor docs without reading limits |
| **Vendor remediation verification** | Vendor findings rechecked / total due findings | Vendor FIXED ≠ VERIFIED |
| **Fourth-party visibility** | Critical downstream dependencies identified and assessed | Demanding unobtainable data without logging UNKNOWN |
| **BCP/exit readiness** | Alternate/degraded scenarios drilled with results | SLAs or contracts do not prove failover |
| **Residual risk aging** | Overdue findings/exceptions by severity | Counting approved exceptions as PASS |
| **Post-incident recurrence** | Incidents/risks returning after remediation | Depends on detection coverage |
| **Telemetry blind-spot duration** | Log-gap windows affecting conclusions | Zero alerts does not mean zero incidents |

Example: an enterprise has 80 vendors, 20 rated critical; 16/20 have verified incident contacts and integration inventories. Among those 16, 5 lack notification tabletop drills. Report separately **80% contact/inventory coverage** and **5 vendors untested via tabletop**, rather than claiming 80% of the entire supply chain is response-ready.

## 23. Case study: CRM SaaS integration incident with broad OAuth scopes

**Fictional context:** an enterprise connects a CRM SaaS to email, ticketing, and customer data stores. The `crm-oauth` app previously received broad scopes to read customer profiles, write activity logs, and export reports. The vendor reports a compromised support account and is investigating whether tokens or tenant metadata were accessed.

### 23.1. Initial signals

- Vendor confirms a support account suffered unauthorized access over a window.
- Unknown whether that support account had privileges into the enterprise's tenant.
- Enterprise IAM logs show grant edits on `crm-oauth` prior to vendor notice.
- CRM export jobs spiked abnormally without business-owner reconciliation.
- CRM data holds contact details and support histories; downloads unconfirmed.
- Webhooks continue hitting internal systems, with several messages retrying repeatedly.
- Vendor audit logs have a 6-hour retention gap inside the investigation window.

### 23.2. Hypotheses to test

| Hypothesis | Verification source | What cannot yet be inferred |
|---|---|---|
| Support account had tenant access | Vendor audits, support privileges, tenant settings | Cannot infer from generic vendor compromise |
| OAuth grant abused beyond purpose | IAM OAuth events, API audits, effective scopes | Grant change alone does not prove exfiltration |
| Data was exported | Export job IDs, vendor access logs, transfer audits | Job started ≠ export completed |
| CRM data was altered | Data snapshots, change history, local source of truth | Update events may reflect valid workflows |
| Webhooks were spoofed | Signature checks, provenance, event IDs, business state | Retries alone do not prove forgery |
| 6-hour visibility gap | Vendor logging incident, independent sources | Cannot claim zero activity during the dark window |

### 23.3. Sample response plan

1. **Open internal incident and preserve vendor notice:** record source times, incident ID, vendor contact, missing facts.
2. **Verify IAM risk:** capture active OAuth grants, scopes, principals, sessions/tokens, independent events.
3. **Approved containment:** weigh revoking overly broad grants, rotating secrets, pausing exports, or quarantining webhooks against business impact.
4. **Preserve evidence:** save event IDs, job IDs, before/after permission snapshots, webhook configs, vendor notice versions, decisions.
5. **Assess data:** data catalog shows accessible categories; mark accessed/exported only with supporting evidence.
6. **Vendor Q&A:** request tenant-specific scope, support account rights, timestamps, log coverage, remediation, next update.
7. **Reconciliation:** reconcile export jobs, CRM edits, downstream states, and support tickets.
8. **Recovery:** verify narrowed grants, webhook signatures, integration health, data integrity, and auditing/detection before reopening.
9. **Closure:** log unknowns from the missing retention window, tracking owners, and follow-up investigative actions.

### 23.4. Conditional assurance conclusion

> Within the evaluated CRM tenant and integrations, the organization inspected OAuth permissions and admin actions, narrowed grants exceeding baseline, verified post-change token states, and reconciled export jobs against trusted sources. Evidence remains insufficient to conclude that no data was accessed during the six-hour vendor audit gap; that segment remains recorded as UNKNOWN and tracked with the vendor. Re-enabling the integration follows authorized approval alongside enhanced monitoring.

This is a **wording template**, not confirming a real incident or completed actions. Strong conclusions state scope, evidence, and remaining uncertainty.

## 24. Applied exercise: Multi-service vendor incident

An enterprise uses a customer-management SaaS (`CRM-V`), an MSP with production support access (`MSP-A`), and a cloud managed database (`DB-P`). `CRM-V` notifies that a subprocessor may have suffered credential exposure. On the same day:

| Code | Observation |
|---|---|
| A | CRM SaaS stores multi-tenant contacts, support histories, and attachments |
| B | CRM OAuth app holds broad read access into internal ticketing |
| C | Vendor notified post-detection, incident start time unclear |
| D | An `MSP-A` support token is shared across environments |
| E | CRM export jobs spiked, partly approved batch runs |
| F | SaaS audit collector missed data across a time window |
| G | CRM outage blocks support agents from viewing ticket history |
| H | Vendor claims "fully remediated" without tenant-specific scope |
| I | A sync job may have written altered CRM data into internal systems |
| J | Contract requires update mechanisms, yet backup contact left the firm |

### 24.1. Assignment requirements

1. Create a **vendor incident record** with sources, timestamps, owners, suspected/confirmed/unknown items, and update schedule.
2. Draw a **dependency graph** covering SaaS, subprocessor, ticketing, MSP, cloud DB, SSO, OAuth, data stores, and business services; mark shared dependencies.
3. Classify **confidentiality/integrity/availability** impacts for A–J; distinguish vendor risk tier from incident severity.
4. List questions for the CRM vendor clarifying tenant-specific scope, log gaps, root cause, and remediation.
5. Propose evidence collection methods **without unauthorized access to vendor systems**.
6. Design containment covering OAuth grants, MSP shared tokens, webhooks/data syncs, weighing business disruption.
7. Build **export-job reconciliation rules** separating approved batches from anomalous activity.
8. Design minimum BCP for customer care during CRM outage without lowering privacy standards.
9. Identify obligations/deadlines requiring clarification from legal/privacy and contract owners, avoiding a single generic notice cap.
10. Build a **control → expected → observed → evidence → PASS/FAIL/UNKNOWN → owner** matrix for at least six controls.
11. Write a recovery gate to reopen CRM integration and test webhooks, grant scopes, data integrity, and logging.
12. Write a 150–250 word assurance conclusion detailing what is proven, unproven, and next review.

### 24.2. Grading hints

- **A:** vendor holding data ≠ exfiltrated, though data classification elevates triage weight.
- **B:** check effective OAuth scopes and principals; revoke/scope tokens via approved plan.
- **C:** detection time ≠ incident start time; establish timeline and contract-defined triggers.
- **D:** privileges outside CRM may pose **correlated risk** if tokens or trust boundaries overlap; do not assume compromise without proof.
- **E:** inspect export job IDs, actors, approvals, and payloads; one spike alone does not prove malice.
- **F:** log gaps yield `UNKNOWN`, never presented as zero activity.
- **G:** invoke degraded mode/BCP per BIA, protecting PII and auditing manual steps.
- **H:** vendor statements do not close findings; recheck or verify customer-side controls.
- **I:** incident may hit **integrity**; quarantine/compare data rather than relaxing due to zero exfiltration signs.
- **J:** stale contacts are a third-party assurance finding requiring remediation and backup-channel tests.

Strong submissions trace **vendor risk → notice → assets and data → containment → evidence → remediation/recovery → verification → residual risk**, rather than listing generic advice.

## 25. Common mistakes and how to avoid them

1. **Waiting for full vendor confirmation before curbing exposure:** revoke credentials or shield data immediately per authority and current evidence.
2. **Treating vendor severity as internal severity:** overlooks sensitive data, critical assets, and integration privileges.
3. **Lacking a vendor/integration inventory:** blind to tenants, tokens, OAuth apps, data flows, or owners.
4. **Conflating incidents with outages:** availability drops may lack compromise yet still require BCP.
5. **Treating advisories as confirmed breaches:** verify product/version/asset exposure and exploit evidence.
6. **Treating missing logs as zero access:** log gaps, parser faults, or short retention create blind spots.
7. **Trusting a brief press release:** lacks tenant scope, timelines, evidence, and remediation checks.
8. **Ignoring fourth parties:** subprocessors may hold sensitive data or critical privileges.
9. **Fixing connectivity without checking data:** vendor-pushed records may be altered or dropped.
10. **Rotating only one API key:** refresh tokens, sessions, grants, and sibling environment credentials may persist.
11. **Blindly killing every integration:** causes massive business disruption and destroys evidence without planning.
12. **Overlooking vendor admin rights:** remote support or cross-account roles act as propagation paths.
13. **Failing to verify notice authenticity:** phishing exploits incident news to steal credentials.
14. **Applying one default legal notice deadline:** duties depend on laws, roles, data, and contracts.
15. **Emailing raw logs holding PII/secrets unencrypted:** worsens the incident's blast radius.
16. **Scanning/exploiting vendor infra uninvited:** exceeds authority, disrupts systems, taints evidence.
17. **Assuming certificates/compliance reports suffice:** scope/periods may exclude new incidents.
18. **Closing findings when vendor says "fixed":** require effective state and customer verification.
19. **Untested alternate providers/exits:** holding backup contracts without testing real data migration.
20. **Failing to log incident/notice timestamps separately:** skews SLA metrics and forensic timelines.
21. **No decision log:** unclear who accepted risk to keep integrations live.
22. **Skipping audit/monitoring retests:** reopening services blind to recurrence.
23. **Marking UNKNOWN as PASS:** false-green dashboards hiding unverified hypotheses.
24. **Failing to update vendor risk programs post-incident:** root causes recur at other vendors.
25. **Untracked exceptions:** residual risks outlive approved timeframes unreported.

## 26. Summary

**Vendor incidents** demand responses **spanning legal, technical, and operational boundaries**. Vendors investigate and fix their platforms, yet your organization must determine **how its own data and assets are affected, how integrations and privileges can be abused, what minimum business operations must continue, and what evidence proves remediation works**.

Within `SECURITY_SECURITY_ASSURANCE`, success is more than receiving a "incident resolved" email. It is a verifiable chain: **threat/risk → vendor and fourth-party scope → notice and decisions → audit/IAM/data evidence → containment → vendor remediation → local verification → recovery gate → residual risk and long-term improvement**. Every conclusion must explicitly state **scope, timing, methods, confidence, data gaps, and owners**; only then does third-party assurance responsibly safeguard security and business continuity.
