# Handling Vendor Incidents

> **Chapter:** Processors and Third Parties  
> **Scope:** Detecting, verifying, containing, assessing personal data impact, coordinating obligations, and recovering when a **vendor, data processor, or subcontractor** suffers an incident. This lesson connects third-party management with purpose limitation, minimization, transparency, subject rights, Privacy by Design/Default, retention, data deletion, and privacy risk assessment.

## Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **service incidents**, **security incidents**, **personal data incidents**, and **personal data breaches under applicable law**, avoiding jumping to conclusions solely from a vendor notice headline.
2. Identify the **chain of responsibility** across the organization, direct vendors, processors, independent controllers, joint arrangements, and subprocessors by activity and relevant law.
3. Coordinate the response lifecycle: **detect → intake → verify → contain → assess data/subjects → check obligations → respond → recover → verify → learn**.
4. Build an **evidenced incident record**: timestamps, reporting source, systems, purposes, data categories, records/subjects, countries, subcontractors, confidentiality/integrity/availability impacts, and privacy risks.
5. Design **scoped containment actions** such as halting APIs/SDKs/syncs, revoking tokens, locking exports, suspending vendors, and isolating queues while preserving essential services meeting independent conditions.
6. Distinguish a vendor's notice to the organization from decisions/notifications to **competent authorities or individuals** per role and applicable law; avoid inventing one universal deadline for all cases.
7. Verify **processing agreements, SLAs/notification clauses, incident contacts, subcontractor terms, transfer conditions, and deletion/recovery guarantees**.
8. Build playbooks, registries, decision tables, Java/Spring Boot controls, PostgreSQL schemas, and JUnit tests supporting auditable response.
9. Run tabletop exercises, verify recovery outcomes, fulfill subject rights, and prevent compromised vendors from **exposing, reusing, or re-exporting data** out of purpose.
10. Explain why **a vendor holding a contract, certification, or SLA** never relieves the organization of its duties regarding personal data.

## 1. Opening Scenario: Email Vendor Reports Compromise

A learning platform uses an email delivery vendor for verification codes and course notices. One morning, the vendor sends a notice:

> “We detected anomalous activity in our technical support environment. Investigation is ongoing and customer scope is not yet determined.”

Engineering teams react in three different ways:

- **Team A:** “Vendor holds a security certificate, probably unaffected; keep running.”
- **Team B:** “Got hacked means 100% of learner emails leaked; notify everyone immediately.”
- **Team C:** “Shut down every integration, including mandatory auth emails, and wait for final conclusions.”

All three reactions skip an essential step: **verifying facts and conducting structured assessment**.

Questions to clarify:

- Do we use the **affected service, tenant, environment, or version**?
- Did the vendor only see suspicious logins, or was **customer data** accessed?
- Which fields does the vendor receive and store: emails, names, tokens, message bodies, IPs, logs, attachments?
- Are there indicators of **unauthorized access, copying, alteration, deletion, or unavailability** of personal data?
- Were API keys, webhook secrets, OAuth tokens, or remote support channels affected?
- Is there impact on **learners**, even without proven exfiltration?
- Which pre-approved fallback mechanism can operate **without improperly sharing data with a new vendor**?
- Under which laws, roles, and timestamps are response/notification duties determined?

**The goal is not choosing between panic and complacency.** The goal is **acting swiftly on known facts**, bounding unknown risks, logging assumptions, gathering evidence, and adjusting decisions as new facts emerge.

### 1.1. Never Confuse Preliminary Notices with Final Conclusions

“No evidence of data exfiltration” means **no evidence has been found yet** within inspected scope—not proof of zero access or zero risk. Conversely, “security incident” does not prove personal data were disclosed.

Organizations must distinguish:

- **Fact:** verified via credible sources/evidence.
- **Vendor claim:** reported by vendor; inspect scope and credibility.
- **Hypothesis:** investigative lead, not yet treated as truth.
- **Unknown:** missing information; assign an owner and internal check deadline.
- **Decision:** action chosen based on what is known at that moment.

Timelines must preserve decision history rather than editing past entries to look omniscient.

## 2. Classifying Incidents: Not Every Outage Is a Breach

| Situation Type | Example | What to Examine |
| --- | --- | --- |
| **Service availability incident** | Email API goes down | Does it impair access/use of data or individual rights? |
| **Security incident** | Vendor credential leaked, unauthorized access | Which permissions were compromised; which data/systems reachable? |
| **Confidentiality disclosure** | File exported to wrong customer, public logs | Which fields were viewed/downloaded and by whom? |
| **Integrity deviation** | Vendor alters grades/learning status wrongly | Which decisions, rights, or services are impacted? |
| **Data loss or destruction** | Ransomware makes data unrecoverable | Loss of availability or personal data within statutory scope? |
| **Out-of-purpose use** | Vendor feeds tickets into AI training outside scope | Actual processing purposes/conditions and recipients |
| **Subprocessor incident** | Vendor's subcontractor is compromised | Which data traverse that downstream tier? |
| **Suspected incident** | Unverified anomaly | Containment and evidence needed prior to concluding |

**Confidentiality, integrity, and availability** can all impact personal data. A ransomware event need not prove data theft to severely harm individuals and service duties through loss of access to records.

### 2.1. Security Incidents Differ from Privacy Assessments

An incident may never leak data externally yet corrupt patient records, wipe learner completion proof, or block users from exercising rights.

Conversely, sharing data via **valid technical access** for a newly unapproved purpose can trigger a privacy incident without any exploit.

Therefore coordinate **Security Incident Response** and **Privacy Incident Response**, never delegating privacy decisions solely to a SIEM tool.

### 2.2. Never Self-Assign Statutory Labels

“Personal data breach” and notification duties carry specific definitions, thresholds, and exceptions under **applicable law**. Some legal frameworks prescribe distinct roles and notification clocks; never apply one deadline universally across every vendor, country, or sector.

This lesson guides **verification and coordination workflows**, not legal opinions for real incidents. Legal/Privacy must check statutes currently in force for relevant jurisdictions.

## 3. Who Processes, Who Is Accountable When a Vendor Suffers an Incident?

Procurement contract titles never settle legal roles.

- **Organization determining purposes:** may carry governance, safeguard, and response duties for activities it determines, depending on law.
- **Processor / instructed processor:** processes within relationship bounds, typically holding support, security, and upstream breach-notification duties under relevant law/contract.
- **Independent controller:** determines its own purposes in an activity, requiring analysis of its own independent obligations.
- **Joint arrangement:** if parties genuinely jointly determine statutory elements, accountability rests on actual operations and appropriate agreements.
- **Subprocessor:** downstream processor used by the vendor that may hold subsets of data or deliver supporting services.
- **Authorized staff and contractors:** restrict by task; never label them “third parties” across all laws merely because they hold accounts.

A SaaS firm may be a processor for mail delivery yet hold another role for proprietary analytics. **Assess by the incident-affected activity**, not a company-wide label.

### 3.1. Accountability and Data Flow Diagram

```mermaid
flowchart TD
    LEARNER[Learner / data subject] --> PLATFORM[Learning platform]
    PLATFORM --> VENDOR[Direct email vendor]
    VENDOR --> SUB[Subprocessor / mail infra]
    VENDOR --> SUPPORT[Vendor support systems]
    PLATFORM --> INTERNAL[Security + Privacy + Legal + Data Owner]
    VENDOR -.-> ALERT[Incident notice and evidence]
    SUB -.-> ALERT
    ALERT --> INTERNAL
    INTERNAL --> TRIAGE{Assess data and impact}
    TRIAGE --> CONTAIN[Containment & recovery]
    TRIAGE --> NOTIFY[Legal notification decision]
    TRIAGE --> RIGHTS[Rights & vendor coordination]
    CONTAIN --> VERIFY[Verify recovery, close incident]
```

This diagram shows a **hypothetical scenario**, not an assertion that every vendor shares that exact subcontractor layout. Verify actual data flows, including logs, backups, remote access, and support tooling.

### 3.2. Accountability Does Not Vanish Upon Signing a Contract

Contracts allocate operational duties, audits, assistance, indemnities, or notices. Yet a clause saying “vendor bears full liability” never erases the organization's statutory duties or accountability toward data subjects.

**Contracts are governance tools; system evidence and legal evaluation remain indispensable.**

## 4. Pre-Incident Readiness: Prerequisites for Effective Response

Searching for vendor names, contracts, DPO contacts, or storage locations only after an incident hits wastes critical time.

Before incidents occur, maintain:

| Readiness Asset | Minimum Contents |
| --- | --- |
| **Vendor register** | Legal entity, owner, services, emergency contacts, status, contracts |
| **Processing/data-flow inventory** | Data, purposes, subjects, source systems, recipients, regions |
| **Subprocessor map** | Onward processors, data flows, change triggers |
| **Access & secrets inventory** | Accounts, OAuth grants, API keys, webhooks, VPNs, remote access |
| **Retention & deletion map** | Primary data, logs, caches, backups, TTLs, permissions |
| **Incident communication tree** | Security, Privacy, Legal, Product, Vendor Owner, leadership, comms |
| **Notification decision playbook** | Who checks law, who decides, who sends notices |
| **Service dependency map** | Services relying on vendor, pre-reviewed fallback options |
| **Evidence collection plan** | Retrievable logs, secure store, hashes, chain of custody |
| **Vendor exercises/reviews** | Tabletop scenarios, token-revocation and failover tests |

These assets **do not by themselves prove full compliance**. Verify they mirror live systems rather than outdated paperwork.

### 4.1. Incident Clauses to Review Before Signing

Depending on roles and applicable law, agreements/addenda may need:

1. Emergency contact channels and accountable personnel.
2. Reportable incident types and **when reporting obligations start** per facts.
3. Initial notice contents and update cadence.
4. Support for log retrieval, scope analysis, forensics, and risk mitigation.
5. Controlled evidence preservation and data security.
6. Support for authority or individual notification assessments/duties.
7. Subprocessor obligations and upward reporting chains.
8. Coordination for containment, recovery, security checks, and access control.
9. Post-termination data deletion/return, copies, and permission actions.
10. Duties when locations, roles, purposes, or new recipients change.
11. Audit and evidence-sharing rules; bounds on sharing sensitive forensic reports.
12. Closure criteria, RCA, remediation, and follow-up monitoring.

**Never fabricate universal statutory SLAs.** Contracts can set stricter or distinct operational clocks; evaluate **statutory, contractual, and internal timelines** concurrently—never hiding behind a slower contract window if statutory duties trigger earlier.

## 5. Vendor Incident Handling Lifecycle

```mermaid
flowchart TD
    DETECT[Detection / vendor notice] --> REGISTER[Log incident & verify reporting source]
    REGISTER --> TRIAGE[Scope services, systems, data, and timeframe]
    TRIAGE --> DECIDE{Active exposure needing containment?}
    DECIDE -->|Yes| CONTAIN[Restrict flows, tokens, SDKs, permissions]
    DECIDE -->|Unclear| MONITOR[Controlled investigation & monitoring]
    CONTAIN --> ASSESS[Assess CIA, privacy harms, subject impact]
    MONITOR --> ASSESS
    ASSESS --> LEGAL[Review law, roles, and notification decision]
    LEGAL --> COORD[Coordinate vendor, subprocessors, subjects/authorities if needed]
    COORD --> REMEDIATE[Remediate and recover per criteria]
    REMEDIATE --> VALIDATE[Verify data, permissions, tokens, jobs, and vendor evidence]
    VALIDATE --> GATE{Ready to close or re-enable?}
    GATE -->|Not yet| REMEDIATE
    GATE -->|Ready| CLOSE[Close work with evidence]
    CLOSE --> LEARN[RCA, CAPA, contract & risk review]
```

Steps can **run in parallel**. Containment need not wait for final vendor scoping, yet external notifications must remain **factually accurate and legally grounded**. New conclusions may require reopening prior assessments.

### 5.1. Record Distinct Timestamps Separately

- **Event time:** when the actual incident occurred (may be unknown initially).
- **Vendor discovery time:** when the vendor detected it.
- **Vendor knowledge/assessment time:** when the vendor gained statutory/contractual awareness if applicable.
- **Vendor notification time:** sent by vendor and received by us.
- **Organization discovery/knowledge time:** per applicable framework and demonstrable facts.
- **Containment action time:** when permissions/flows were actually restricted.
- **Legal decision time:** when notification conclusion or insufficient-facts hold was recorded.
- **Recovery validation time:** when recovery checks passed.
- **Closure time:** when main duties closed or follow-up items transferred.

Never “backdate or adjust” initial timestamps when vendors issue updates; preserve history and source per timestamp.

## 6. Intake Verification: Authenticate the Source Before Risky Actions

An email titled “URGENT: Vendor breached, click here” may be **phishing** exploiting real news.

Practical steps:

1. Log contents, recipients, timestamps, and channel.
2. Verify domain, signatures, tickets, and contacts via **pre-established channels**.
3. Never enter passwords or download tools from unverified links.
4. Check official incident advisories/status pages where accessible.
5. Contact the vendor via the account manager or security contact in the registry.
6. Confirm affected tenants, services, regions, and data types before concluding.
7. Never email lists of data subjects to suspicious addresses to “confirm impact.”
8. Record `source_verified` and verification method; unverified alerts can still trigger **cautious interim controls** by risk.

### 6.1. When Notices Provide Very Little Detail

A vendor might only report “signs of unusual activity.” Responders must **open an investigation**, assign preliminary severity, and send structured questions.

Do not wait for the final report before protecting potentially exposed tokens. Equally, never announce all personal data were stolen based purely on a generic advisory.

## 7. Questions to Send to the Vendor

| Question | Why Needed |
| --- | --- |
| When did the incident start/get detected/get contained, and in what timezone? | Reconstruct timeline and evaluate duties |
| Which services, tenants, environments, and regions are affected? | Separate general outage from our data |
| Which actors/credentials/assets were compromised? | Assess data-access plausibility |
| Any evidence of access, reading, copying, editing, deletion, or encryption? | Establish confidentiality/integrity/availability |
| Which data categories/fields does the vendor store or process? | Personal scope and sensitivity |
| Were attachments, email bodies, access tokens, login links, or payment data involved? | Impact severity and defensive steps |
| Which subject groups and records may be involved? | Assess affected users and duties |
| Were **other customers'** resources, keys, or logs mixed? | Cross-tenant risk |
| Are subprocessors or remote support regions involved? | Data lineage and onward transfers |
| What containment did the vendor apply, when, and on what evidence? | Evaluate remaining exposure |
| Any unresolved attacker persistence or exfiltration paths? | Inform re-enablement decisions |
| Any impact on data integrity or availability? | Recovery and individual harm |
| What must we rotate/revoke, or what configs must change? | Our own technical actions |
| Which logs, artifacts, or indicators can be shared safely? | Forensics and verification |
| What facts are still missing, and when is the next update? | Manage uncertainty |
| What notification or DSAR assistance applies? | Allocate and coordinate |
| Where do copies live: logs, queues, backups, subprocessors? | Retention, deletion, and follow-up |
| Can you provide RCA/CAPA and fix verification evidence? | Recovery criteria and recurrence prevention |

**Never send the entire customer database to the vendor so they can filter.** Prefer event IDs or minimal reference keys over secured channels and scoped reconciliation.

## 8. Triage: Which Data Are Actually Likely Affected?

A vendor operates multiple subsystems; not all store the same data.

Example email provider:

| Vendor Subsystem | Data Potentially Present per Contract/Config | What to Verify |
| --- | --- | --- |
| Mail dispatch API | Email, template variables, ticket ref | Are request bodies persisted, and for how long? |
| Delivery queue | Addresses, message content, statuses | TTL and retry copies |
| Suppression list | Restricted emails/identifiers | Retention grounds and access |
| Support dashboard | Logs, tickets, content snapshots | Support permissions and actual views |
| Delivery logs | Timestamps, recipients, IPs, metadata | Granularity and retention |
| Subprocessors | Data subset needed for mail routing | Which entities and regions? |
| Backups/archives | Recovery copies or statutory retention | Plaintext accessibility? |
| Monitoring tools | Traces, request IDs, send errors | Any PII inside traces? |

This table is a **hypothetical checklist for inquiry**, not an assertion that every provider stores identical data in all locations.

### 8.1. Three Scope Tiers to Record

- **Confirmed affected:** evidence proves records/data were accessed, altered, lost, or unavailable.
- **Plausibly affected / exposure window:** data could have been reached under compromised permissions and timeframe; needs investigation.
- **Currently no evidence / unknown:** no proof found yet or insufficient logs; document **inspection limits** rather than claiming “guaranteed safe.”

Forensics can shift items between tiers. Update reports, technical controls, and communications whenever scope evolves.

### 8.2. Build Affected Subject Sets Without Over-Collecting

Use data lineage and vendor account metadata:

```text
affected_vendor_tenant
+ affected_service
+ exposure_start/end
+ outbound_delivery_records
+ field/payload schema versions
+ recipient-subprocessor paths
-> estimated/confirmed affected subjects
```

Do not export the full learner table onto an analyst's laptop to count rows. Query **by time window, tenant, and activity**, preferring governed reference keys; release full contact identities solely to teams authorized to notify under valid conditions.

## 9. Impact Assessment on Individuals: CIA Is More Than Record Counts

| Impact | Vendor Example | Potential Harm to Individuals |
| --- | --- | --- |
| **Confidentiality** | Emails and account metadata exposed | Targeted phishing, harassment, revealing course enrollment |
| **Integrity** | Course completion statuses altered | Lost certificates, inaccurate evaluations |
| **Availability** | Progress store unavailable | Unable to access lessons or records when needed |
| **Linkability** | Pseudonymous dataset linked to real people | Tracking, unexpected profiling |
| **Purpose misuse** | Vendor trains on tickets unauthorized | Loss of control, sensitive inferences |
| **Identity/credential misuse** | Reset tokens or login links leaked | Account takeover or unauthorized access |
| **Financial/safety** | Payment/contact data exploited for fraud | Financial loss, personal safety risk |
| **Discrimination/profiling** | Grades or sensitive info exposed | Stigma, harm to education/job prospects |

Never convert **record count** alone into a single risk score. One highly sensitive record can cause harsher harm than thousands of statistical events; conversely, massive volume widens collective harm.

### 9.1. Factors to Evaluate

1. Data types and contextual sensitivity.
2. Subject/record count and certainty level.
3. Presence of children or vulnerable groups.
4. Linkability with external datasets.
5. Compromised credentials, tokens, identifiers, or behavioral records.
6. Who received or could access data, and misuse plausibility.
7. Duration of potential exposure.
8. Whether safeguards were **genuinely effective** (e.g., encryption and key protection).
9. Impact on rights, access/rectification/erasure, and service delivery duties.
10. Whether containment reduced residual risk.
11. Multi-jurisdictional legal or contractual consequences.
12. Uncertainty levels and supporting evidence sources.

### 9.2. Encryption Is Not a Blanket Exemption from Assessment

If data were encrypted and keys stayed uncompromised, content exposure risk may be lower; still verify algorithms, key custody, secrets, endpoints, and **data during processing**. Tokens, metadata, or co-located keys may leak even when databases are encrypted.

Never conclude “encrypted therefore no incident” or “encrypted therefore no notification” without legal and risk analysis.

## 10. Containment Decisions: Bound Within Affected Scope

Measures may include:

- Pausing personal data sharing to affected recipients or pipelines.
- Revoking/rotating API keys, OAuth grants, client secrets, webhook secrets, and sessions.
- Restricting vendor remote support and temporary admin permissions.
- Disabling affected SDKs/events, webhooks, or bulk exports.
- Isolating queues/DLQs to stop retries from pushing more data.
- Blocking affected outbound domains/routes via policy and network controls.
- Applying stricter data minimization or degraded-feature mode.
- Preserving pre-approved fallbacks for essential activities where eligible.
- Monitoring for leakage and running minimal-scope audit checks.

### 10.1. Balance Safety with Continuity

Not every vendor incident demands **shutting down all systems**. Transactional emails may be vital for authentication and account access; killing them blindly can lock users out of essential services.

Organizations should:

1. Pinpoint **which flows are plausibly affected**.
2. For high risks, prioritize containing paths that expose further data.
3. Weigh service-interruption harm to individuals.
4. If falling back, use **only pre-assessed recipients and purposes**—never route data to an unvetted vendor.
5. Record decisions, approvers, conditions, and review timestamps.
6. Adjust scope as new evidence arrives.

This is **activity-scoped fail-safe**, not a global `blockAllVendors` switch.

### 10.2. Do Not Destroy Evidence During Containment

Rapid token revocation matters, yet capture **essential metadata and logs** beforehand or in parallel safely. Never leave compromised tokens active merely “for evidence”; preserve references, events, and protected forensic snapshots instead of live usable credentials.

## 11. Gathering and Preserving Evidence Without Causing a Second Privacy Incident

Forensic evidence often holds personal data, credentials, IP logs, and message contents. Investigations require **strict purpose limitation and least privilege**.

### 11.1. Simple Chain of Custody

| Field | Objective |
| --- | --- |
| Evidence ID | Unique identifier |
| Source/collector | Who collected it and from which system |
| Collection timestamp/timezone | When captured and clock source |
| Source range | Tenant/service/time window |
| Integrity hash | Detects file tampering (does not itself prove source authenticity) |
| Storage location | Access-controlled, encrypted repository |
| Access log | Who opened/transferred evidence and why |
| Transformation log | Redactions, filters, exports applied |
| Retention/hold | When to review for deletion or legal preservation |
| Disclosure record | Evidence shared with vendors, authorities, counsel, or forensic firms |

### 11.2. Never Paste Full PII into Chat or Tickets

Common mistakes:

- Pasting raw request bodies, tokens, or sensitive profiles into broad incident channels.
- Attaching giant exports to unassessed vendor tickets.
- Forwarding logs to staff personal emails.
- Letting everyone in an incident bridge view ID scans or health records.
- Keeping forensic dumps on unowned personal laptops.
- Feeding incident data into uncontracted AI tools for “quick summaries.”

Prefer **scoping, masking, secure hashing, role-based access**, access auditing, and dedicated evidence retention. Investigating a serious incident does not authorize repurposing data.

## 12. Coordination Roles: One Person Cannot Do Everything

| Task | Incident Commander / Security | Privacy Owner | Legal / DPO per role | Vendor Owner | Data/Processing Owner | Engineering/SRE |
| --- | --- | --- | --- | --- | --- | --- |
| Intake and verify advisory | **A/R** | I | I | R contact | I | C |
| Isolate systems and credentials | **A** technical | C impact | I | R vendor facts | C | **R** |
| Determine data/subjects | R evidence | R privacy impact | C | R vendor facts | **A/R** data scope | R data lineage |
| Assess law/notification duties | C | **R** coordination | **A/specialist** per authority | C vendor | C | C evidence |
| Decide flow halt/fallback | **A** tech response per governance | C | C if statutory | C | **R** business impact | **R** execution |
| Notify data subjects | C facts | **A/R** privacy comms | C review | C align vendor text | C | I |
| Coordinate subject rights | C | **A/R** workflow | C exceptions | R vendor action | R datasets | R execution |
| Recover and verify controls | **A** security readiness | C privacy conditions | C when needed | R vendor evidence | C business | **R** technical |
| RCA/CAPA and vendor recertification | **A/R** | R privacy lessons | C | **R** contractual follow-up | C | **R** controls |
| Close incident and residuals | **A** per governance | R rights/legal tasks | C | R contracts | C | R monitoring |

**RACI is an organizational illustration**, not a legal determination of controller, processor, or statutory DPO duties. One person may fill multiple hats in smaller orgs, yet manage conflicts, approval rights, oversight, and proportionate evidence.

### 12.1. Incident Commanders Do Not Unilaterally Make Legal Rulings

Security establishes technical facts and containment, while applying notification statutes, rights, and contract terms requires the proper legal/privacy roles. Conversely, Legal needs crisp technical facts with explicit uncertainty—never just “vendor got hacked.”

## 13. Notification Decision Matrix: Separate Relationships

| Sender–Receiver Pair | Contents | What to Evaluate |
| --- | --- | --- |
| **Vendor → Organization** | Advisory, affected data, timeline, evidence | Vendor duties by role/contract and law |
| **Vendor → Subprocessor or vice versa** | Joint investigation and containment | Onward processing, upward reporting duties |
| **Organization → Competent authority** | Where required by applicable law | Thresholds, deadlines, formats, authority, contents |
| **Organization → Data subjects** | Where mandatory or protective | Harm level, clarity, actionable user steps |
| **Organization → Other partners** | Where needed to curb harm or meet duties | Information scope and confidentiality |
| **Organization → Staff/internal** | Strictly need-to-know for action | Avoid spreading PII or unverified conclusions |
| **Organization → Public/media** | When obligated or approved | Factually accurate, consistent, no extra data leaks |

### 13.1. One Incident Can Start Multiple Clocks

Record:

- When the vendor detected the incident;
- When the organization received the notice;
- When the organization gained awareness under applicable legal standards, if different;
- When new facts changed severity;
- **Legally verified** internal/contractual/statutory deadlines;
- When notify/do-not-notify decisions were made, and rationale;
- Dispatch timestamps, proof of sending, and supplemental updates.

**Never state one universal statutory deadline** or assume processor duties mirror controller duties everywhere. Contractual terms requiring “prompt” notice must be interpreted via contract and law rather than an engineer-invented hour cap.

### 13.2. Preliminary Notices May Need Updates

When full facts are unavailable, laws or contracts may permit/require initial notices followed by updates. Do not delay past earlier statutory obligations waiting for final reports—yet **never fabricate numbers or overstate certainty**.

Phrase communications carefully:

- “Confirmed…”
- “Based on vendor information as of…”
- “Not yet determined…”
- “We have suspended/revoked…”
- “Recommended account protection steps are…” where genuinely warranted.

Never state “zero risk” while substantial uncertainty persists.

## 14. User Messages Must Enable Protective Action

A responsible notice gives recipients enough clarity to understand:

1. Which service the incident involves, per verified facts.
2. Which categories of their data were or may have been affected, stating uncertainty clearly.
3. Likely risks worth noting, avoiding sensational speculation.
4. What containment and remediation the organization executed.
5. Practical steps users can take: check accounts, watch for phishing, rotate credentials if warranted, verification help.
6. Trusted contact channels and support links.
7. Where updates will appear as facts emerge.
8. Relevant rights and how to submit requests under applicable law.

**Do not force password resets** if relevant credentials were unaffected, yet never omit them if tokens or reset links leaked. Tailor guidance to actual data and risk.

### 14.1. Never Leak More Data Inside the Notice Itself

Sending a mass email with all affected addresses in `To:` triggers a **new breach**. Use per-recipient dispatch via vetted providers and test field/recipient bounds beforehand.

Keep notices accessible, concise, and plain-spoken—avoid burying real consequences inside pure legalese.

## 15. Subprocessor Incidents: Vendors Have Recipient Chains Too

A direct vendor may receive an alert from its subprocessor and pass it up to your organization. Map the **actual chain** rather than assuming only tier-one vendors exist.

```mermaid
sequenceDiagram
    participant Sub as Subprocessor
    participant Vendor as Direct vendor
    participant Org as Customer organization
    participant Sec as Security/Privacy/Legal
    participant User as Data subject
    Sub->>Vendor: Detect incident (preliminary facts)
    Vendor->>Vendor: Verify and contain
    Vendor->>Org: Notify per role/contract
    Org->>Sec: Triage data, harm, duties
    Sec-->>Vendor: Request facts, evidence, updates
    Vendor-->>Sub: Gather facts down the chain
    Sub-->>Vendor: Verification/remediation status
    Vendor-->>Org: Supplemental facts, specific impact
    Sec->>Org: Decide actions and notifications if needed
    Org->>User: Inform per law/risk conditions where applicable
    Vendor->>Org: Deliver remediation report and evidence
    Org->>Sec: Verify recovery and rights
```

### 15.1. Reject “Nobody Owns It” Loops

If the vendor blames the subprocessor and the subprocessor refuses to talk past the vendor, you still hold your **direct vendor contact** accountable for coordination under signed agreements and law.

Record in the vendor register:

- Who receives incident alerts;
- Who holds authority to demand evidence;
- Who helps scope affected subjects;
- Who executes revocation/deletion/recovery down the chain;
- Escalation paths when vendors stall or withhold needed facts.

## 16. AI Vendors, SDKs, and Analytics: Subtle Variants

### 16.1. Analytics SDK Sends Events Out of Scope

Misconfiguration or SDK updates cause `learnerId`, hashed emails, and tokenized URLs to reach an uncatalogued endpoint.

Actions:

- Pause risky events/SDKs.
- Inspect browser/mobile traffic and SDK versions.
- Identify exact endpoints, fields, timeframe, and subprocessors.
- Recognize that hashed identifiers remain linkable to individuals.
- Identify who received data and whether they reused them.
- Fix configs and test before re-enabling.
- Review incident, rights, and retention duties per law/role.

### 16.2. AI Vendor Exposes Prompts or Training Data

Support tickets may hold emails, private notes, and third-party info. Prompts, responses, embeddings, and logs form **separate copies** outside source DBs.

Ask:

- Which data went out for inference?
- For which activities and duration does the vendor keep prompts/responses/logs?
- Were data used to train proprietary models or passed onward?
- Which tenants, workspaces, and model versions were affected?
- Can tokens, API keys, outbound sends, and endpoints be revoked/switched?
- Can deletion or processing restrictions be verified?
- Were flawed outputs used to make decisions about individuals?
- Are sensitive/children's data or severe impacts involved requiring supplementary PIA/DPIA?

Never treat marketing “no training” claims as proof against logging or copies; check contracts, configs, and incident facts.

### 16.3. Vendor Support Account Compromised

If a support account can open multi-tenant records:

- Revoke remote sessions, tokens, and JIT grants.
- Check exact tickets and records actually viewed.
- Restrict break-glass permissions and audit usage.
- Correlate logs by resource/tenant; avoid downloading full profiles to investigate.
- Check for data edits or bulk exports.
- Re-evaluate least privilege with the vendor.

## 17. Ransomware or Availability Incidents at Vendors

Ransomware at a storage vendor or processor can lock out data. Even without proven data exfiltration, inspect **recoverability, integrity, and individual rights**.

### 17.1. Points to Verify

- Are backups independent, secure, and restorable?
- Which snapshots might be altered or encrypted alongside production?
- Which data were lost, and to what point-in-time can they recover?
- Are **RPO/RTO** metrics defined in agreements or approved BCPs?
- Which transactions or decisions might be missing or wrong post-restore?
- Do logs/queues allow reconciling unsynced records?
- Were deleted/restricted records excluded so **restores do not re-enable them**?
- How must users be informed if unavailability impairs rights or services?
- Are there indicators of exfiltration alongside encryption?

**RPO/RTO are recovery targets, never privacy notification deadlines.** Do not mix those clocks.

### 17.2. Restore Does Not End the Incident

Post-restore steps:

1. Verify snapshot cleanliness against malware/persistence.
2. Confirm integrity of restored records.
3. Re-apply **revoked access, consent/objection/restriction changes, and deletions** executed after the snapshot timestamp.
4. Reconcile queues and webhooks, preventing duplicates or sends to suspended vendors.
5. Verify tenant isolation, object authorization, and rotated keys.
6. Test that traffic stays within purpose bounds once resumed.
7. Monitor post-recovery and finish open rights requests.

A clean database restore **does not prove** processing flows returned to authorized scope.

## 18. Exposed Data Flows and Limiting Secondary Sharing During Investigation

Investigating an incident often triggers careless “copying for convenience”:

```text
Vendor advisory
 -> internal incident chat
 -> attached full user CSV
 -> external forensic mailbox
 -> personal analyst notebook
 -> AI summary assistant
```

Here, incident response itself creates **several new personal data recipients**. Every step requires checking purpose, permissions, data minimization, and duties.

Better practice:

- Restrict access strictly to cleared incident responders.
- Build affected subject lists via **scoped queries**, never unrestricted full exports.
- Provide contact lists solely to the authorized notification team.
- Store forensic evidence inside access-controlled repositories.
- Vet new forensic vendors/firms by role and law where relevant.
- Default to redaction and metadata while keeping protected originals where needed as evidence.

## 19. Managing Data Subject Rights During Vendor Incidents

Incidents often spark surges in access, rectification, deletion, objection, restriction, or consent-withdrawal requests. Responders must know **where data sit and which recipients hold copies**.

| Request / Event | Required Action |
| --- | --- |
| Subject asks if affected | Check evidence within subject scope; respond honestly about uncertainty |
| Access request | Locate data held across parties within statutory scope |
| Rectify manipulated data | Verify accurate records and propagate fixes as needed |
| Delete data past purpose | Coordinate vendors/subprocessors; isolate valid retention exceptions |
| Withdraw marketing consent | Halt corresponding senders/queues without killing unrelated lawful services |
| Restriction/objection | Check conditions, purposes, and scope to suspend |
| Verify vendor deletion | Distinguish receipt ACKs from completion proof |
| Backup restore | Prevent resurrecting deleted/restricted records into old pipelines |

### 19.1. Execution Evidence at Recipients

Separate status states explicitly:

```text
RECEIVED
 -> SCOPED
 -> SENT_TO_VENDOR
 -> VENDOR_ACKNOWLEDGED
 -> VENDOR_ACTION_IN_PROGRESS
 -> VERIFIED / PARTIAL / EXCEPTION_REVIEW
 -> SUBJECT_RESPONSE
```

`ACKNOWLEDGED` never means “vendor deleted.” `VERIFIED` requires scope-appropriate evidence and actual verification—never promise out-of-control copies are erased without proof.

## 20. Fallback Scenarios: Keeping Services Running Without Unvetted Recipients

Suppose Email Vendor A is suspended and Product wants to fail over immediately to Vendor B. If B is unreviewed, failing over creates an **out-of-purpose/condition sharing flow**.

Workflow:

1. Identify features safe to pause temporarily without significant harm.
2. For essential features, verify whether Option B sits in the **approved fallback register**.
3. Check which data B receives, for what purpose, role, and location.
4. Verify legal/notice/contract/choice conditions where applicable.
5. Bound payloads, operations, and retention—never send full entities.
6. Route traffic via authorized, audited, reversible feature flags.
7. Test connection failures, retries, duplicates, live recipients, and data states.
8. When A recovers, never auto-restore traffic until recovery criteria pass.

### 20.1. Do Not Backfill All Historical Data to the Fallback Vendor

If B only sends current transactional messages, never migrate entire learning histories and past emails “to sync.” Process backlogs strictly by **active tasks and valid permissions**, avoiding duplicate emails or contacting opted-out users.

## 21. YAML: Sample Vendor Incident Record

This teaching template is **not a live incident**. `UNKNOWN` and `PENDING` represent unverified items requiring investigation, not conclusions.

```yaml
incident_id: vendor-incident-example-001
status: INVESTIGATING
incident_type:
  - SUSPECTED_UNAUTHORIZED_ACCESS
vendor:
  recipient_id: transactional-email-provider
  contract_ref: PENDING_LOOKUP
  vendor_owner: vendor-management-team
  legal_role_review_ref: PENDING_REVIEW
  subprocessor_impact: UNKNOWN
reports:
  initial_channel: vendor-security-contact
  source_verified: false
  first_received_at: null
  vendor_discovered_at: null
  incident_start_at: UNKNOWN
  last_vendor_update_at: null
scope:
  affected_service: email-delivery
  affected_tenants: UNKNOWN
  exposure_window: UNKNOWN
  affected_data_categories: UNKNOWN
  confirmed_affected_subject_count: UNKNOWN
  possibly_affected_subject_count: UNKNOWN
  data_confidentiality: UNKNOWN
  data_integrity: UNKNOWN
  data_availability: UNKNOWN
  recipient_independent_use: UNKNOWN
  processing_locations: UNKNOWN
assessment:
  evidence_status: PENDING
  privacy_harm_review: PENDING
  applicable_law_review: PENDING
  notification_decision: PENDING
  dsar_effect_review: PENDING
  pia_dpia_reassessment: PENDING
containment:
  outbound_share: REVIEW_REQUIRED
  api_credentials: REVIEW_ROTATION
  remote_support_access: REVIEW_SUSPENSION
  queue_retry: REVIEW_HOLD
  approved_fallback: NONE_CONFIRMED
recovery:
  vendor_rca: PENDING
  credential_validation: PENDING
  permission_validation: PENDING
  data_integrity_check: PENDING
  rights_reconciliation: PENDING
  resume_decision: NOT_APPROVED
ownership:
  incident_commander: security-ir
  privacy_owner: privacy-program
  data_owner: learning-data-owner
  legal_reviewer: assigned-legal-reviewer
  vendor_owner: vendor-management-team
review_triggers:
  - new_vendor_facts
  - confirmed_data_access
  - new_subprocessor_impact
  - change_affected_subjects
  - legal_condition_change
  - restore_or_reenable_requested
```

### 21.1. Status Must Accurately Reflect Actions Taken

Examples:

- `INVESTIGATING`: verifying facts; scope unconcluded.
- `CONTAINMENT_ACTIVE`: evidenced containment steps applied.
- `IMPACT_ASSESSED`: point-in-time assessment recorded, subject to updates.
- `NOTIFICATION_REVIEWED`: authorized legal decision recorded.
- `RECOVERY_VALIDATION`: pre-resume verification underway.
- `MONITORING`: conditionally restored under heightened watch.
- `CLOSED_WITH_ACTIONS`: core incident done; CAPA/rights assigned owners and schedules.

Never jump straight from `NEW` to `CLOSED` when a vendor says “resolved” without verifying **data, rights, obligations, notices, and recovery flows**.

## 22. PostgreSQL: Incident Register and Decision Traceability

The sample schema stores metadata only, avoiding creating a redundant learner data store.

```sql
CREATE TABLE vendor_incident (
    incident_id UUID PRIMARY KEY,
    vendor_id TEXT NOT NULL,
    service_id TEXT NOT NULL,
    status TEXT NOT NULL CHECK (
      status IN (
        'NEW', 'INVESTIGATING', 'CONTAINMENT_ACTIVE',
        'IMPACT_ASSESSED', 'RECOVERY_VALIDATION',
        'MONITORING', 'CLOSED_WITH_ACTIONS'
      )
    ),
    source_verified BOOLEAN NOT NULL DEFAULT FALSE,
    first_received_at TIMESTAMPTZ NOT NULL,
    vendor_discovered_at TIMESTAMPTZ,
    exposure_start_at TIMESTAMPTZ,
    exposure_end_at TIMESTAMPTZ,
    affected_data_categories TEXT[],
    affected_subject_count_estimate BIGINT,
    data_impact_confidentiality TEXT,
    data_impact_integrity TEXT,
    data_impact_availability TEXT,
    privacy_review_ref TEXT,
    legal_review_ref TEXT,
    notification_decision_ref TEXT,
    containment_decision_ref TEXT,
    recovery_validation_ref TEXT,
    incident_commander TEXT NOT NULL,
    vendor_owner TEXT NOT NULL,
    last_updated_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE vendor_incident_action (
    action_id UUID PRIMARY KEY,
    incident_id UUID NOT NULL
       REFERENCES vendor_incident(incident_id),
    action_type TEXT NOT NULL,
    action_status TEXT NOT NULL CHECK (
      action_status IN (
        'PLANNED', 'IN_PROGRESS', 'SUCCEEDED',
        'FAILED', 'NOT_APPLICABLE'
      )
    ),
    assigned_owner TEXT NOT NULL,
    evidence_reference TEXT,
    performed_at TIMESTAMPTZ,
    recorded_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE vendor_incident_fact (
    fact_id UUID PRIMARY KEY,
    incident_id UUID NOT NULL
       REFERENCES vendor_incident(incident_id),
    fact_type TEXT NOT NULL,
    confidence TEXT NOT NULL CHECK (
      confidence IN ('CONFIRMED', 'VENDOR_CLAIM',
                     'HYPOTHESIS', 'UNKNOWN')
    ),
    source_reference TEXT,
    noted_at TIMESTAMPTZ NOT NULL,
    superseded_by UUID
);
```

In production add **authorization, tenant segregation, integrity/auditing, versioned decisions, timezone sources, retention, evidence chain-of-custody, and access restrictions**. Never inject sensitive personal data or tokens into `fact_type` or arbitrary comment fields.

### 22.1. Query Finding Incidents Missing Legal Review

```sql
SELECT incident_id, vendor_id, status, first_received_at
FROM vendor_incident
WHERE status <> 'CLOSED_WITH_ACTIONS'
  AND legal_review_ref IS NULL
ORDER BY first_received_at;
```

This is a **coordination alert**, not a claim that every incident triggers notification duties. Non-applicable cases must record a **reasoned review reference** rather than simply leaving the column blank.

### 22.2. Query Finding Containment Actions Lacking Completion Evidence

```sql
SELECT i.incident_id, i.vendor_id,
       a.action_type, a.action_status, a.assigned_owner
FROM vendor_incident i
JOIN vendor_incident_action a
  ON a.incident_id = i.incident_id
WHERE a.action_type IN (
    'REVOKE_CREDENTIAL', 'SUSPEND_OUTBOUND',
    'DISABLE_REMOTE_ACCESS'
  )
  AND (
    a.action_status <> 'SUCCEEDED'
    OR a.evidence_reference IS NULL
  );
```

Someone clicking `SUCCEEDED` does not prove a token stopped working; require corresponding **runtime evidence** (e.g., token revoked, API calls rejected, outbound traffic halted).

### 22.3. Query Checking Implausible Timelines

```sql
SELECT incident_id, vendor_id,
       exposure_start_at, exposure_end_at
FROM vendor_incident
WHERE exposure_start_at IS NOT NULL
  AND exposure_end_at IS NOT NULL
  AND exposure_end_at < exposure_start_at;
```

Inverted timelines may stem from timezones, source clocks, vendor updates, or typos. Never silently fudge timestamps to make rows look clean; verify sources and keep history.

## 23. Java 17/Spring Boot: Send Gate Enforcing Vendor State

Goal of this sample code: **prevent workers from sending personal data to a suspended or unvalidated vendor**. This is an **architectural slice**, not a complete production application.

### 23.1. Vendor State Model

```java
public enum VendorOperationalState {
    ACTIVE,
    INVESTIGATING,
    SUSPENDED,
    RECOVERY_VALIDATION,
    RETIRED
}

public enum VendorSendDecision {
    PERMIT,
    HOLD,
    DENY
}

public record VendorSendContext(
    String vendorId,
    String sharingActivityId,
    String recipientPurposeId,
    String trustedServiceIdentity,
    String authorizedResourceReference
) {}

public record VendorSendResult(
    VendorSendDecision decision,
    String reasonCode,
    String policyVersion
) {}
```

Separate **vendor operational state** from legal rulings or breach confirmations. `INVESTIGATING` does not prove a breach; in this sample, the policy chooses to **HOLD risky flows** while verifying.

### 23.2. Effective State Source Interface

```java
import java.util.Optional;

public record ApprovedVendorState(
    VendorOperationalState state,
    String policyVersion,
    boolean sharingApprovedForActivity
) {}

public interface VendorStateRegistry {
    Optional<ApprovedVendorState> findCurrent(
        String vendorId, String sharingActivityId);
}

public interface ShareScopeAuthorization {
    boolean permitted(
        String trustedServiceIdentity,
        String sharingActivityId,
        String recipientPurposeId,
        String authorizedResourceReference);
}
```

`VendorStateRegistry` must be a trusted source enforcing **change authorization, state, and reviewed versions**; never let unauthenticated webhooks flip `ACTIVE` or `SUSPENDED`. Automated quarantine on high-confidence signals may make sense, yet re-enabling must require approval and verification.

### 23.3. Policy Service Never Treats Missing Facts as Permit

```java
import org.springframework.stereotype.Service;

@Service
public class VendorSendGuard {
    private final VendorStateRegistry states;
    private final ShareScopeAuthorization scope;

    public VendorSendGuard(
            VendorStateRegistry states,
            ShareScopeAuthorization scope) {
        this.states = states;
        this.scope = scope;
    }

    public VendorSendResult evaluate(VendorSendContext c) {
        if (c == null
                || c.vendorId() == null
                || c.sharingActivityId() == null
                || c.recipientPurposeId() == null
                || c.trustedServiceIdentity() == null
                || c.authorizedResourceReference() == null) {
            return new VendorSendResult(
                VendorSendDecision.DENY, "INVALID_CONTEXT", "none");
        }

        var record = states.findCurrent(
            c.vendorId(), c.sharingActivityId()).orElse(null);

        if (record == null) {
            return new VendorSendResult(
                VendorSendDecision.HOLD,
                "UNKNOWN_VENDOR_OR_ACTIVITY_STATE", "none");
        }

        if (record.state() == VendorOperationalState.SUSPENDED
                || record.state() == VendorOperationalState.RETIRED) {
            return new VendorSendResult(
                VendorSendDecision.DENY,
                "VENDOR_NOT_AVAILABLE_FOR_SHARING",
                record.policyVersion());
        }

        if (record.state() == VendorOperationalState.INVESTIGATING
                || record.state()
                    == VendorOperationalState.RECOVERY_VALIDATION) {
            return new VendorSendResult(
                VendorSendDecision.HOLD,
                "VENDOR_AWAITING_VERIFICATION",
                record.policyVersion());
        }

        if (!record.sharingApprovedForActivity()
                || !scope.permitted(
                    c.trustedServiceIdentity(),
                    c.sharingActivityId(),
                    c.recipientPurposeId(),
                    c.authorizedResourceReference())) {
            return new VendorSendResult(
                VendorSendDecision.DENY,
                "SHARING_SCOPE_NOT_APPROVED",
                record.policyVersion());
        }

        return new VendorSendResult(
            VendorSendDecision.PERMIT,
            "SCOPED_ACTIVE_VENDOR",
            record.policyVersion());
    }
}
```

**This is only one control layer.** Production also requires:

- Authenticating service identities; never trust client-supplied `trustedServiceIdentity`.
- Validating **recipient endpoints, tenants, subjects, allowed fields, operations, volumes**, and applicable legal/choice conditions.
- Querying **effective-at-time** versioned registries with authority; guard against stale caches.
- Enforcing network/reader/adapter barriers so other paths cannot bypass the guard.
- Distinguishing retryable `HOLD` from scope `DENY`, bounding retries.
- Using **separate pre-approved fallback paths** for essential services—never switching to Vendor B via dynamic URLs.
- Re-checking at send-time when workers dequeue messages.
- Mitigating TOCTOU races between decision, data read, and dispatch.
- Auditing metadata without logging payloads or tokens.
- Never treating `ACTIVE` as proof the vendor has zero risk or satisfies all duties.

### 23.4. Sending Service Uses DTO and Pre-Outbound Check

```java
import java.util.UUID;
import org.springframework.stereotype.Service;

public record TransactionalEmailPayload(
    String attendeeEmail,
    UUID ticketReference,
    String eventTitle
) {}

@Service
public class TicketSendWorker {
    private final VendorSendGuard vendorSendGuard;
    private final AuthorizedTicketReader ticketReader;
    private final ApprovedEmailAdapter emailAdapter;

    public TicketSendWorker(
            VendorSendGuard vendorSendGuard,
            AuthorizedTicketReader ticketReader,
            ApprovedEmailAdapter emailAdapter) {
        this.vendorSendGuard = vendorSendGuard;
        this.ticketReader = ticketReader;
        this.emailAdapter = emailAdapter;
    }

    public void send(
            AuthenticatedWorker worker,
            UUID registrationId) {
        var c = new VendorSendContext(
            "approved-email-provider",
            "send-registered-ticket",
            "transactional-delivery",
            worker.serviceIdentity(),
            registrationId.toString()
        );

        var decision = vendorSendGuard.evaluate(c);
        if (decision.decision() != VendorSendDecision.PERMIT) {
            throw new VendorSharingOnHoldException(
                decision.reasonCode());
        }

        // Query must check tenant, subject, and fields
        // aligned with registration and processing purpose.
        TransactionalEmailPayload payload =
            ticketReader.readAuthorizedEmailProjection(
                worker, registrationId);

        // Adapter reaches only the approved endpoint and credential.
        emailAdapter.send(payload);
    }
}
```

`AuthorizedTicketReader`, `ApprovedEmailAdapter`, `AuthenticatedWorker`, and the exception are **hypothetical application interfaces**. This snippet does not handle every failure mode. Throwing the same exception for `HOLD` and `DENY` must be **differentiated in the job runner** for proper retry vs. alert behavior.

Never pass full entities or learning histories to email vendors merely because columns exist in the DB.

## 24. JUnit: Testing That Suspended Vendors Receive No Data

### 24.1. Unapproved Vendor State Yields HOLD

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;
import java.util.Optional;
import org.junit.jupiter.api.Test;

class VendorSendGuardTest {

    private VendorSendContext context() {
        return new VendorSendContext(
            "approved-email-provider",
            "send-registered-ticket",
            "transactional-delivery",
            "trusted-ticket-worker",
            "registration-ref");
    }

    @Test
    void missingVendorStateDoesNotPermit() {
        var states = mock(VendorStateRegistry.class);
        var scope = mock(ShareScopeAuthorization.class);
        when(states.findCurrent(
            "approved-email-provider", "send-registered-ticket"))
            .thenReturn(Optional.empty());

        var result = new VendorSendGuard(
            states, scope).evaluate(context());

        assertEquals(VendorSendDecision.HOLD, result.decision());
        verifyNoInteractions(scope);
    }

    @Test
    void suspendedVendorIsDenied() {
        var states = mock(VendorStateRegistry.class);
        var scope = mock(ShareScopeAuthorization.class);
        when(states.findCurrent(
            "approved-email-provider", "send-registered-ticket"))
            .thenReturn(Optional.of(
                new ApprovedVendorState(
                    VendorOperationalState.SUSPENDED, "v2", true)));

        var result = new VendorSendGuard(
            states, scope).evaluate(context());

        assertEquals(VendorSendDecision.DENY, result.decision());
        verifyNoInteractions(scope);
    }

    @Test
    void activeVendorStillNeedsShareScope() {
        var states = mock(VendorStateRegistry.class);
        var scope = mock(ShareScopeAuthorization.class);
        when(states.findCurrent(
            "approved-email-provider", "send-registered-ticket"))
            .thenReturn(Optional.of(
                new ApprovedVendorState(
                    VendorOperationalState.ACTIVE, "v3", true)));

        // Mock returns false by default: operation lacks scope.
        var result = new VendorSendGuard(
            states, scope).evaluate(context());

        assertEquals(VendorSendDecision.DENY, result.decision());
        verify(scope).permitted(
            "trusted-ticket-worker",
            "send-registered-ticket",
            "transactional-delivery",
            "registration-ref");
    }
}
```

Unit tests check guard logic against stubs only. They **do not prove** tokens were revoked at the vendor or outbound networks are blocked.

### 24.2. Integration Tests Required

| Scenario | Expectation |
| --- | --- |
| Vendor `SUSPENDED` | Zero outbound requests |
| Vendor `INVESTIGATING` under hold policy | Held flows do not send; proper alert fires |
| Vendor `RECOVERY_VALIDATION` | Does not auto-resume sending |
| Vendor returns `ACTIVE` yet purpose unapproved | Does not send |
| Service account key leaked and revoked | Requests with old key rejected |
| Worker retries stale event | Reads current vendor/choice state before sending |
| Vendor A fails; fallback B unapproved | Never routes automatically to B |
| Vendor B approved for exact purpose/fields | Sends strictly minimal payload to right person |
| Outbound endpoint changes outside registry | Egress test/policy detects and blocks |
| Source entity adds `healthNote` | Typed DTO never exposes field |
| Tenant A with Tenant B's registration ID | No access or transmission of Tenant B data |
| Vendor outage and DB restores old snapshot | Suspend/revoke states re-applied |
| SDK sends events before applicable conditions | Zero unconditioned network requests |
| Recipient confirms deletion | Workflow separates ACK from verification |
| Incident audit | Copies zero full requests, PII, or secrets |

## 25. Authenticating Incident Webhooks: Never Trust Unverified Payloads

Integrations may receive automated vendor webhooks. If any caller can hit the endpoint with `vendorStatus=ACTIVE`, they could reopen unauthorized sharing.

### 25.1. Required Controls

- Verify **signatures or authentication mechanisms** per vendor docs using secrets/certificates from trusted stores.
- Prevent replays via timestamps, nonces, or event IDs.
- Bind notifications to **real vendor accounts/tenants**.
- Parse schemas with allowlists and size limits.
- Handle vendor retries idempotently.
- Never log full payloads containing personal data or secrets.
- Never auto-transition `SUSPENDED` to `ACTIVE` from a single “resolved” webhook.
- Create tickets requiring evidenced recovery approval.
- Support emergency vendor isolation when high-risk unverified signals arrive, per designed procedures.

### 25.2. State Transitions Must Be Gated

```text
ACTIVE
  -> INVESTIGATING
  -> SUSPENDED / CONTAINMENT_ACTIVE
  -> RECOVERY_VALIDATION
  -> ACTIVE  [only after verification and approval succeed]
  -> MONITORING
```

Production models may add `RETIRED`, `CLOSED`, or partial service/purpose suspension; **one vendor-wide flag can be overly coarse**. Scope states by tenant, service, and sharing activity to avoid shutting down unrelated flows.

## 26. Re-Enabling Criteria: “Vendor Says Fixed” Is Insufficient

Before resuming, gather risk-proportionate evidence:

1. Incident contained; compromised accounts and persistence removed.
2. Related secrets/tokens rotated/revoked/reconciled.
3. Vendor confirmed impact scope per available facts and updated unknowns.
4. Altered/lost records restored or reconciled with affected individuals.
5. Faulty control fixed and tested.
6. Involved subprocessors and remote access reviewed.
7. Privacy/Legal review resolved notification decisions and continuation grounds.
8. Retention, DSARs, and open erasure/restriction requests checked.
9. Data contracts and purpose/recipient/field allowlists not arbitrarily widened.
10. Rollback and post-resume monitoring ready.
11. Authorized owner approves the exact scope to reopen.
12. Internal evidence confirms outbound traffic hits strictly approved targets.

**Do not hold back everything waiting for all post-mortems** if a safe subset can reopen under verified conditions and monitoring; never skip **essential** unmet prerequisites.

### 26.1. Never Treat General Certifications as Fix Proof

A security certificate or independent audit report helps assess overall posture, yet cannot prove a new incident's root cause was fixed or old credentials died.

Require **evidence tied to the root cause and affected systems**, such as tests, logs, redacted reports, or qualified verifier confirmations. You need not demand all vendor internal trade secrets—only enough facts to decide risk responsibly.

## 27. Root Cause Analysis (RCA) and CAPA

**RCA** uncovers underlying causes and incident pathways. **CAPA** (Corrective and Preventive Actions) defines fixes and recurrence controls with owners and evidence.

Examples:

| Root Cause or Contributing Factor | Corrective Action | Preventive Control |
| --- | --- | --- |
| Over-scoped vendor token | Revoke/rotate; restrict audience/scope | Per-service identity, secret reviews, short token TTL |
| SDK sent out-of-contract PII | Disable event, minimize payload | CI network/contract tests |
| Permanent support admin account | Revoke, switch to JIT | Role/ticket scoping, recertification |
| Backup restored withdrawn consent | Reconcile decision logs | Restore tests with rights replay |
| Subprocessor chain unknown | Update vendor facts/map | Contract/change notices and reviews |
| Full request body logging | Redact/purge per policy | Safe-by-default logging and tests |
| Offboarding only disabled dashboard | Revoke APIs, webhooks, queues | Offboarding checklist with runtime evidence |
| Slow affected-subject scoping | Build indexed data lineage | Incident-ready data catalog & scoped queries |
| Vendor lacked emergency contact | Establish verified contacts | Periodic incident drills |

**Never close CAPAs merely because a ticket moved to `DONE`.** Define verification criteria, owners, and re-review triggers when services, code, or vendors change.

## 28. Measuring Response Process Effectiveness

| Metric | Meaning | Interpretation Warning |
| --- | --- | --- |
| Vendor alert to source verification time | Escalation quality | Never sacrifice source checks for speed |
| Time to scoped containment | Risk-reduction capability | Speed alone does not prove accurate scope |
| % vendors with current incident contacts | Readiness | Having contacts does not guarantee response |
| % incidents with timeline and source confidence | Accountability | Reconcile against live events |
| % affected datasets with data lineage | Coverage | Maps may omit SDKs/logs |
| % notification decisions with legal review | Obligation governance | Never assume all incidents require notice |
| % keys/remote grants revoked with evidence | Real containment | Registry edits do not equal runtime |
| Vendor-pending rights requests | Subject impact | ACK differs from completion |
| % resumed vendors with validation records | Safe recovery | Evidence must tie to root cause |
| % CAPAs passing retests | Recurrence prevention | Tests must cover real flows |
| Unregistered SDK/egress flows found | Hidden recipient risk | Must inspect browser/mobile too |
| Incidents moving from “no impact” to revised | Triage maturity | Revising conclusions reflects honest investigation |

Never game KPIs by **recording fewer incidents**. Early detection of credible signals with honest uncertainty beats blind spots.

## 29. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| “Certified vendor cannot be breached” | Skips verification | Base decisions on facts and incident scope |
| “Vendor breach means all data leaked” | False notices, wasted effort | Separate confirmed, plausible, and unknown |
| Focus only on exfil, ignoring integrity/availability | Misses subject harm | Assess CIA and privacy harms |
| Wait for final vendor RCA before containing | Keeps sending data into danger | Protect based on current risk/evidence |
| Shut down all services over one auxiliary SDK | Breaks essential services | Scoped containment, pre-approved fallbacks |
| Treat phishing emails as vendor directives | Account takeover risk | Verify via trusted registry channels |
| Send full PII for vendor to filter | Creates new disclosure | Query/reconcile with minimal IDs |
| Let contracts replace legal assessment | Violates statutory duties | Legal review per role, law, and timing |
| Use one deadline for every case | Late or improper notices | Follow law, role, timing, contracts |
| Declare “no risk” while unknowns persist | Erodes honesty | State uncertainty and update later |
| Treat vendor ACK as deletion | Rights requests stay undone | Track execution evidence |
| Auto-reopen on vendor “resolved” | Stale credentials/configs remain dangerous | Validation gates and approval |
| Rotate token while leaving remote sessions live | Exposure persists | Inventory all grants/sessions |
| Shut off API yet forget SDKs/queues | Sharing continues | Egress, event, and browser checks |
| Fail over to unvetted vendor | New out-of-scope disclosure | Approved fallback register |
| Log full requests to investigate | Creates new PII copies | Minimal metadata, chain-of-custody |
| Restore backup then re-send withdrawn marketing | Processes ineligible data | Rights/choice replay and send-time gates |
| Skip checking subprocessors | Lose sight of data paths | Vendor chains, dataflows, contracts |
| Exclude Data Owner | Unknown affected fields/subjects | RACI and data lineage |
| Assume Privacy Owner decides everything alone | Blurred authority | Clarify owners, reviewers, approvers |
| Use record count as sole severity metric | Overlooks sensitive data/harm | Contextual privacy harm assessment |
| Publish unredacted forensic reports | Leaks data/attack paths | Need-to-know and disclosure controls |
| Close incident without CAPA retest | Errors repeat | Owners, evidence, review triggers |

## 30. Scenario Exercises

### Exercise 1 – Generic Vendor Advisory

**Context:** Email vendor reports “unusual activity,” tenants affected unknown.

**Tasks:** List 10 questions to send, separate facts/claims/unknowns, propose preliminary containment and internal comms.

*Hint:* Never conclude data leaked purely from an advisory; still verify credentials and active flows.

### Exercise 2 – Compromised Vendor Credential

**Context:** SMS-sending API key with bulk-send and log-read permissions suspected leaked.

**Tasks:** Analyze scope, rotation/revocation, sessions, audits, user impact, and how to verify the old key no longer works.

*Hint:* Separate read/send/admin scopes; swapping keys in config does not prove the old key was revoked.

### Exercise 3 – Vendor Ransomware Without Proven Exfil

**Context:** Progress data at a processor become inaccessible; vendor reports zero proof of exfiltration.

**Tasks:** Assess confidentiality/integrity/availability, learner impact, backup sources, rights, and notification duties to review.

*Hint:* Zero confirmed exfil does not equal zero privacy harm.

### Exercise 4 – Subprocessor Incident

**Context:** Email vendor's subcontractor compromised. Primary vendor forwards an advisory lacking field scope.

**Tasks:** Diagram recipient chain, identify who supplies facts, documents/contracts to check, and data reconciliation steps.

*Hint:* Never let accountability drop between vendor and subprocessor.

### Exercise 5 – Marketing Wants Unvetted Failover

**Context:** Vendor A is suspended; Marketing wants to export all emails to unreviewed Vendor B.

**Tasks:** Propose approved fallback, minimal data, permissions, recipient roles, retention, and pre-send conditions.

*Hint:* An incident does not justify skipping data and recipient reviews.

### Exercise 6 – SDK Leaks Hashed Emails Out of Purpose

**Context:** Misconfigured SDK sends hashed emails, device IDs, and course URLs to a new endpoint.

**Tasks:** Design network inspection, linkability analysis, containment, vendor fact-finding, notice/choice review, and CAPA.

*Hint:* Hashed emails are not anonymous.

### Exercise 7 – AI Tool Leaks Prompts

**Context:** AI vendor reports exposed inference logs; some tickets hold health and third-party info.

**Tasks:** Analyze data types, inference/monitoring/training purposes, impact, rights, contracts, staff permissions, and deletion feasibility.

*Hint:* Prompts/logs/embeddings can form separate copies needing management.

### Exercise 8 – Insufficient/Conflicting Notice Facts

**Context:** Vendor sends two conflicting updates: first “no customer data affected,” later confirming metadata access.

**Tasks:** Build a timeline with source confidence, notification re-decision plan, and honest update messaging.

*Hint:* Never erase prior notes; append new facts and explain why conclusions shifted.

### Exercise 9 – Backup Restore Resurrects Withdrawn Choices

**Context:** Post-restore, consent tables revert to before learners unsubscribed from newsletters.

**Tasks:** Design rights replay, worker gates, reconciliation, integration tests, and safe recovery evidence.

*Hint:* Successful DB restore is insufficient for privacy recovery.

### Exercise 10 – User Requests Incident Information

**Context:** Learner asks if they were affected; vendor supplied only tenant and timeframe without an exact email list.

**Tasks:** Draft an honest response, explain building affected sets via data lineage, explicit unknowns, and rights handling.

*Hint:* Avoid saying “unaffected” merely because a list is missing.

### Exercise 11 – Designing a Java Incident Gate

**Context:** Worker checks only a week-old cached `vendor.active=true` and retries sending the full `UserEntity`.

**Tasks:** Design `VendorSendGuard`, cache invalidation, send-time checks, DTO allowlist, fixed-recipient adapter, and JUnit tests.

*Hint:* Check vendor state and purpose approval dynamically rather than relying on stale permits.

### Exercise 12 – Vendor RCA and Resume Criteria

**Context:** Vendor claims “issue fixed,” yet lacks proof of key revocation or subprocessor checks.

**Tasks:** Build recovery checklist, separate blockers from post-resume CAPAs, assign approvers, and define scoped reopen rules.

*Hint:* Reopen only verified portions; never treat “resolved” emails as comprehensive evidence.

## 31. Vendor Incident Response Checklist

### Pre-Incident

- [ ] Vendor/processor/subprocessor inventory holds owners, emergency contacts, and identity verification methods.
- [ ] Data-flow and purpose-to-recipient maps reflect live systems/SDKs/queues/cloud.
- [ ] Data categories, sensitivity, subject groups, retention, and processing locations identified.
- [ ] Contracts and incident clauses define channels, contents, accountability, and support.
- [ ] Organization assigns owners determining legal duties per role and jurisdiction.
- [ ] Vendor accounts, API keys, remote permissions, webhooks, and tokens inventoried/revocable.
- [ ] Pre-assessed fallback plans exist for essential functions when needed.
- [ ] Evidence, chain-of-custody, retention, and restricted-access procedures established.
- [ ] Vendor incident drills and scoped revocation/re-enablement tests executed.

### On Detection

- [ ] Advisory source authenticated; incident assigned ID and timeline.
- [ ] Confirmed facts, vendor claims, hypotheses, and unknowns separated.
- [ ] Affected services, tenants, subprocessors, regions, and timeframes scoped.
- [ ] Confidentiality, integrity, availability, and privacy impacts assessed.
- [ ] Vendor queried on payloads/fields, logs, access, exfiltration, deletion, and recovery.
- [ ] Scoped containment applied proportionate to uncertainty and risk.
- [ ] Tokens, remote access, SDKs, queues, exports, and outbound flows inspected.
- [ ] Incident Commander, Data Owner, Privacy, Legal, Vendor Owner engaged per roles.
- [ ] Every deadline/notification duty checked against law/contracts and verified clocks.
- [ ] Affected subjects estimated/scoped using minimal data and trusted sources.
- [ ] User/authority notices (where required) align strictly with evidenced status.
- [ ] Forensic evidence secured without spreading PII broadly.
- [ ] Subject rights and open requests factored into containment.

### On Recovery and Closure

- [ ] Vendor containment and impact scope substantiated with appropriate evidence.
- [ ] Related credentials/sessions/grants revoked/rotated and verified at runtime.
- [ ] Data integrity, availability, and copies reconciled.
- [ ] Post-snapshot rights, preferences, deletions, and restrictions re-applied on restore.
- [ ] SDKs, workers, queues/retries, webhooks, and recipient allowlists tested pre-resume.
- [ ] Fallbacks never route to unassessed recipients.
- [ ] Vendors/subprocessors handle retention and rights per obligations with true statuses.
- [ ] Supplemental notices evaluated if scope shifted.
- [ ] Privacy/Legal reviewed open duties and unfinished actions.
- [ ] Authorized approvers sign off on reopen scope and monitoring conditions.
- [ ] RCA covers root causes, contributing factors, and evidence; CAPAs hold owners and verification criteria.
- [ ] Vendor risk/contracts and data inventories updated as needed.
- [ ] Never mark `CLOSED` with critical open items lacking assigned owners.
- [ ] Incident audits and evidence enforce proportionate access/TTL; avoid keeping raw PII arbitrarily.

## 32. Summary

1. **A vendor incident does not automatically mean all personal data leaked, nor is an outage harmless.** Examine confidentiality, integrity, availability, and real subject impact.
2. **Vendor notices are investigation inputs, not final conclusions.** Verify sources, separate facts/claims/unknowns, and update as evidence evolves.
3. **Know your processing chain:** vendors, subprocessors, tenants, fields, storage locations, logs, backups, remote permissions, and onward uses.
4. **Scoped containment** stops risky outbound flows without blindly severing essential services that have valid paths; fallbacks are also sharing flows requiring assessment.
5. **Legal notifications depend on roles, incident types, applicable law, timing, and risks.** Never apply one universal deadline or conclusion across all cases.
6. **Coordination across Security, Privacy, Legal, Data Owners, Vendor Owners, and Engineering** requires explicit accountability, evidence, and approval authority.
7. **Recovery must be verified:** keys revoked, data accurate, policies active, queues/SDKs constrained, and deletions/withdrawals preserved across restores.
8. **Success is more than green service lights:** protect individual rights, govern recipients, fulfill notices/duties, investigate root causes, and test recurrence controls.

> **Closing Question:** “If a vendor suffers an outage or unauthorized access right now, do we know exactly **whose personal data and which fields** sit there, how to **halt and verify outbound flows**, whether we hold enough evidence to **decide obligations and protect users**, and who is accountable for **verifying recovery** before resuming sharing?”
