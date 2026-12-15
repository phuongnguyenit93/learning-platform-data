# Vendor Reviews: Assessing and Auditing Privacy Risks in the Data Processing Chain

## 1. Context: personal data does not stop at internal systems

A product deploys a SaaS customer care platform, a behavioral analytics suite, an email delivery service, and cloud storage. Each vendor may receive a different dataset: names, emails, ticket contents, IP addresses, event histories, interaction logs, or more sensitive data when staff inadvertently upload it to support tools. Even when the source application has strong access control design, **every external integration creates new points of collection, sharing, retention, and data usage**.

Without reviewing vendors before signing contracts or deploying SDKs, an organization can encounter situations such as:

- Data sent to a vendor in an unapproved country or for an unapproved purpose.
- Customer data appearing in recipient logs, support tickets, or AI systems.
- Vendors engaging an additional subprocessor unknown to the organization.
- No workflow to support data subject access or deletion requests.
- Service termination leaving data lingering in backups, exports, and subcontractors' systems.
- Vendor incidents not reported within the timeline, channel, or detail needed for the organization to meet its own obligations.

**Vendor privacy review (third-party privacy due diligence)** is the process of identifying and verifying whether a prospective or existing third party aligns with data processing purposes, privacy protection obligations, and the organization's risk appetite. It goes far beyond glancing at a security certificate or letting a vendor self-check "compliant."

This lesson belongs to the **Assessment and Audits** chapter of the `SECURITY_DATA_PROTECTION_PRIVACY` module. The topic connects directly to the entire personal data lifecycle: purpose specification, collection minimization, transparent notice, Privacy by Design, sharing governance, retention, deletion, subject rights, privacy impact assessments, and evidence-based verification.

### Learning objectives

After this lesson, learners will be able to:

1. Identify vendor relationship types and map personal data flows passing through third parties.
2. Tier vendors by risk based on data, purpose, scale, linkability, and criticality.
3. Build due diligence questionnaires and evaluate technical, organizational, and contractual evidence.
4. Understand the role of DPAs, data-use clauses, subprocessors, cross-border transfers, and incident notification obligations.
5. Connect vendor controls to data subject requests, retention, deletion, PIA/DPIAs, and audits.
6. Issue conditional approvals, manage exceptions, monitor changes, and execute verified offboarding.

## 2. Which vendors require review?

"Vendor" here does not mean only companies hosting databases. Any partner, tool, or service **granted access to, receiving, generating, storing, processing, analyzing, or supporting the processing of personal data** can fall in scope.

| Category | Examples of potentially involved data | Key risks to watch |
| --- | --- | --- |
| Cloud hosting / managed databases | Customer profiles, backups, logs, managed keys | Data residency, admin permissions, backups, deletion |
| CRM / customer support | Names, contacts, inquiry details, notes | Support agent access, usage purposes, exports |
| Email / SMS / push providers | Recipient addresses, message contents, delivery status | Downstream recipients, metadata, misdelivery, retention |
| Analytics / marketing SDKs | IP, device IDs, behaviors, conversion events | Tracking, fingerprinting, reuse, cross-context sharing |
| Payments / anti-fraud | Transaction IDs, necessary financial details | Sensitive data, legal role allocation, secondary uses |
| HR SaaS | Employee records, performance evaluations | Workforce scope, sensitive data, access permissions |
| AI / ML services | Prompts, documents, conversations, files, outputs | Model training use, retention, logging, subprocessors |
| Delivery / logistics services | Recipient names, contact numbers, delivery addresses | Per-order scoping, revoking access post-delivery |
| Call centers / outsourcing | Conversation transcripts, tickets, support files | Real operators, call recordings, monitoring, exports |
| Observability / security tools | Logs, traces, IPs, user IDs, crash reports | Unintended data captured in technical payloads |

Not every vendor carries identical risk. A static public image host receiving no personal data beyond network metadata differs from a SaaS platform storing medical records. Still, never assume a tool "has no PII" simply because the contract requires no name field: IP addresses, device IDs, log bodies, employee accounts, or metadata can still link to individuals.

**Inspect actual data flows, not just product names or marketing sheets.**

## 3. Vendor privacy reviews are not security audits

Related assessments have distinct goals:

| Activity | Core question | Value for privacy |
| --- | --- | --- |
| Vendor privacy review | What data does the recipient use, why, and under what conditions? | Evaluates purpose, minimization, subject rights, retention, and sharing |
| Security assessment | How does the vendor protect confidentiality, integrity, and availability? | Evidence on IAM, encryption, networking, logs, backups, response |
| Contract / legal review | What are the responsibilities, obligations, authority, and enforcement mechanisms? | Clauses on data processing, incidents, audits, subprocessors, deletion |
| PIA / DPIA | How does processing affect individual rights? | Reviews end-to-end flow, necessity, residual risks |
| Operational audit | Are committed controls actually operating? | Tests configurations, evidence, test outcomes, exceptions |
| Vendor performance review | Does the service meet SLAs and quality? | Indirectly affects data if lost, corrupted, or unavailable |

A security audit report may show a vendor has access control procedures. It **does not prove** the vendor collects only for approved purposes, avoids ad targeting, or deletes data on request. Privacy reviews must supply those questions.

## 4. Determine party roles before assessing

How a party may use data and its corresponding duties can depend on legal roles, collaboration structure, and applicable regulations.

- **Controller (or equivalent role determining purposes and means):** decides why and the essential means of processing, per specific definitions of the applicable framework.
- **Processor (or equivalent role processing on behalf):** processes data under the instructions and defined scope of the accountable party, per relevant laws and contracts.
- **Subprocessor:** another party engaged or used by a processor to carry out part of the processing activity.
- **Independent recipient or joint controllers:** in some relationships, the recipient sets its own purposes or parties jointly determine purposes/means; accountability cannot be settled merely by writing "processor" on a contract.

Example: an email service may process recipient lists strictly on the organization's instructions, while an ad provider may use certain data for purposes it determines itself. These two relationships can require different notice structures, processing bases, and liability clauses.

### Role-identification questions

1. Who selects collection and usage purposes?
2. Is the vendor permitted to use data for research, product improvement, ads, or training its own models?
3. Who decides data categories, retention periods, authorized viewers, and onward recipients?
4. Can the vendor combine data with profiles from other customers?
5. Does the vendor carry independent duties toward data subjects or regulators?
6. Does the relationship change across different processing activities?

**One vendor can hold different roles for different activities.** Record roles per **specific purpose and processing flow**, avoiding blanket labels that lead to wrong assumptions about obligations.

## 5. Vendor review lifecycle

Reviews do not happen once at contract signing. A lifecycle can include:

```mermaid
flowchart TD
    A[Business need for vendor] --> B[Register vendor and screen data]
    B --> C{Personal data or system access involved?}
    C -->|Yes| D[Risk tiering and evidence collection]
    C -->|Unclear| E[Clarify data flows and metadata]
    E --> D
    C -->|No and verified| F[Record screening outcome and re-review triggers]
    D --> G[Assess privacy, security, legal, and PIA/DPIA as appropriate]
    G --> H{Controls and conditions met?}
    H -->|Not yet| I[Mitigations, exceptions, or select alternative vendor]
    I --> G
    H -->|Eligible| J[Approve, sign contract, configure integration]
    J --> K[Test payloads, permissions, retention, deletion]
    K --> L[Periodic monitoring, changes, incidents]
    L --> M{Renewal, change, or termination?}
    M -->|Change / renewal| D
    M -->|Termination| N[Revoke access, export/delete data, closure proof]
    F --> O[Monitor shifts in usage]
```

Steps can proceed in parallel, but never grant production access, send real data, or embed SDKs until mandatory prerequisites are resolved. Testing with synthetic data supports evaluation without expanding personal data exposure.

### Decision gates

| Stage | Prerequisites to clarify | Output evidence |
| --- | --- | --- |
| Screening | Does it receive personal data? Which categories? | Screening form, owner, flow diagram |
| Risk tiering | Low/medium/high risk under what criteria? | Risk tier, rationale, and scope |
| Due diligence | Reviewed real evidence and gaps? | Questionnaire, documents, risk register |
| Legal / Privacy approval | Do roles, contracts, basis, and duties align? | Approval decision / conditions |
| Technical onboarding | Do payloads, permissions, and configs respect limits? | Approved tests and configs |
| Monitoring | Which changes require re-review? | Review schedule, event logs, fresh evidence |
| Offboarding | Have access, copies, and data duties been handled? | Revocation/deletion/migration checklist |

## 6. Register and inventory vendors before asking for certificates

Organizations frequently have tools bought or installed by one team without privacy's knowledge—known as **shadow IT / shadow SaaS**. Without a vendor register, identifying recipients during incidents or executing deletion requests is nearly impossible.

A minimum vendor record should capture:

| Field | Purpose |
| --- | --- |
| Vendor ID and legal entity name | Distinguishes product branding from contracting legal entity |
| Business owner | Internal person accountable for need, cost, and data |
| Technical owner | Person managing integrations, technical accounts, and changes |
| Privacy / security / legal reviewers | Review and approval points of contact |
| Active services / features | Avoid assuming all vendor services touch identical data |
| Processing purposes | Specific, approved, and tied to features |
| Data types and subject groups | Employees, customers, sensitive data, logs, IDs |
| Sources, target systems, storage locations | Data flow, countries, cloud regions, backups |
| Legal roles | Controller/processor/joint roles or equivalents per purpose |
| Subprocessors and onward recipients | Catalog, onboarding rules, data transfers |
| Contracts and term | DPA/clauses, renewals, termination notice |
| Risk tier, decision, exceptions | Rationale and approval conditions |
| Review date and triggers | Last review, next review, changes requiring reassessment |
| Exit plan | Data retrieval, deletion, confirmation, and access revocation |

Never put access keys, customer profile lists, or unnecessary sensitive data into the vendor inventory table. The vendor register itself needs permissions and an owner.

## 7. Risk tiering to prioritize assessment depth

**Risk-based review** focuses effort where it matters. A vendor receiving minimal technical metadata differs from a service storing health records for millions or holding admin access to production.

### Dimensions to examine

1. **Sensitivity:** direct identifiers, financial, health, precise location, children's info, or vulnerable groups.
2. **Scale:** number of subjects, record volume, frequency, systems accessed.
3. **Linkability:** does the vendor receive persistent IDs, profiles, cookies, fingerprints, or cross-source data enabling re-identification?
4. **Processing purpose:** processing on behalf, service support, analytics, ads, automated models, or secondary uses.
5. **Technical permissions:** read-only, export, admin, production connectivity, access to keys or backups.
6. **Retention duration:** transient events vs. long-term histories, off-system copies?
7. **Onward recipients and locations:** subprocessor count, cross-border transfers, remote support.
8. **Incident impact:** harm to subjects, service availability, recoverability.
9. **Verifiability:** transparency, independent assurance evidence, audit rights, incident history.
10. **Substitutability / exit:** can data and access be reclaimed quickly without lock-in?

### Example internal tiering

| Reference tier | Characteristics | Review approach |
| --- | --- | --- |
| Low | Zero or minimal personal data, narrow permissions, short retention | Screening, flow confirmation, change triggers |
| Medium | Routine personal data, production integration, bounded scale | Questionnaire + evidence, contract, configuration testing |
| High | Sensitive/large-scale data, profile linkage, broad access, complex recipients | Deep privacy/security/legal review, PIA/DPIA as needed, mandatory conditions, close monitoring |
| Undetermined | Vendor opaque about data or subprocessors | Never default to "low"; require clarification before approval |

This is an **illustrative governance framework**, not a universal legal rule. Vendor risk does not depend solely on brand reputation or company size. A major tech firm can still be the wrong fit for a specialized purpose.

## 8. Mapping end-to-end data flows

Reviews must pinpoint which systems data actually leaves, over what connections, where it is stored, and who can view it.

```mermaid
sequenceDiagram
    actor U as User
    participant A as Organization Product
    participant G as Gateway/Integration
    participant V as Primary Vendor
    participant S as Subprocessor
    participant L as Vendor Logs/Backups

    U->>A: Uses feature
    A->>G: Purpose-minimized events/data
    G->>G: Enforce permissions, purpose, allowlist
    G->>V: Approved fields only
    V->>L: May generate logs and backups per policy
    opt Authorized subprocessor
        V->>S: Subset needed to deliver service
    end
    Note over G,S: Verify live configs, TTLs, purpose, countries, and recipients
    V-->>G: Minimal required result
    G-->>A: Task result
```

### Questions per processing point

- **Source app:** Is it sending whole objects or fields hidden in the UI?
- **API / gateway:** Are PII, secrets, URL queries, and headers filtered outbound?
- **Vendor:** Which inputs are stored; does it auto-collect IPs, browser metadata, or generate IDs?
- **Logs and support:** Can payloads or screenshots land in tickets, APM, or crash reports?
- **Subprocessors:** Does anyone else process data or provide remote support access?
- **Backups / exports:** How long do copies persist, how are they restored, and how are they purged?
- **Outputs:** Do processing results expose personal data to unauthorized recipients?
- **Offboarding:** Is there a way to retrieve and delete data across all vendor-responsible systems?

**A server-side proxy does not automatically minimize sharing.** It protects only if configured to filter fields, constrain purposes, check permissions, and drop unneeded data.

## 9. Assess necessity and collection minimization before reading contracts

Good reviews begin by asking "Do we need to send this data externally at all?" rather than assuming all data goes out and trying to encrypt it.

| Business need | Lower-data alternative |
| --- | --- |
| Count feature usage | Aggregate statistics instead of named/emailed user profiles |
| Send transactional email | Recipient address, template ID, minimal variables—not the full profile |
| Compute delivery ETA | Only needed coordinates/order info for the relevant window |
| Customer support | Ticket ID and relevant fields, not full transaction history |
| Error analysis | Error codes, app version, and PII-scrubbed technical metadata |
| Fraud prevention | Purpose-specific signals, not opening full profiles to every vendor |
| AI summarization | Scrub/redact unneeded personal data in prompts; bound outputs |
| Push notifications | Target token and appropriate message, limiting lock-screen details |

### Three commonly misunderstood safeguards

- **Encryption in transit** protects data on the wire, yet the vendor still sees the sent info after decryption.
- **Hashing emails** does not automatically make data anonymous; if hashes link profiles or track behavior, it can remain personal data.
- **Hiding fields in the UI** does not strip fields from JSON, logs, SDKs, or outbound vendor requests.

Establish a **data field allowlist** per use case and test actual payloads. Adding a new schema field or swapping SDKs must be treated as a change that can expand sharing scope, even when technically backward-compatible.

## 10. Privacy due diligence questionnaire

Questionnaires add value when questions demand **concrete descriptions and evidence**, not merely Yes/No checkboxes.

### 10.1. Purpose and roles

1. Which data fields does the vendor process and for which specific purposes?
2. Which purposes, if any, does the vendor determine independently?
3. May the vendor use data for advertising, service improvement, model training, or cross-customer linkage?
4. Which subject groups have data in the service? Are children or sensitive data involved?
5. Who decides changes to data types, retention, subprocessors, and storage locations?
6. What controls prevent vendor staff from using data outside authorized duties?

### 10.2. Data, retention, and deletion

7. Where is data received directly, generated, or inferred additionally?
8. How long are primary records, caches, logs, backups, support cases, and crash reports kept?
9. Is retention configurable per tenant/customer; what is the default?
10. Does on-demand deletion apply to primary data, indexes, exports, subprocessor copies, and backups per policy?
11. How is deletion timing confirmed? Are there mandatory retention exceptions?
12. Post-termination, when is data returned/deleted and what proof is provided?

### 10.3. Access and sharing

13. Who accesses raw data: support staff, ops engineers, contractors, partners?
14. Are RBAC/ABAC, least privilege, MFA, JIT/just-in-time, and access audits enforced?
15. Can the vendor export bulk data or access cross-tenant? What prevents cross-tenant leaks?
16. Is there a subprocessor list with processing locations, purposes, and change-notice mechanisms?
17. During remote technical support, can staff in other regions view data and logs?
18. Is data shared onward with independent parties or used for recipient-determined purposes?

### 10.4. Security and incident controls

19. How is data protected in transit and at rest; how are keys managed?
20. Are controls in place to detect unauthorized access, tampering, loss, or unavailability?
21. Does the vendor maintain incident logs, response drills, and customer notification procedures?
22. How are notification timelines, minimum contents, and supplemental updates defined?
23. Is there evidence of testing, independent audits, vulnerability reporting, or remediation programs?
24. Are backup/restore systems controlled against resurrecting deleted data?

### 10.5. Subject rights and legal compliance

25. How does the vendor support export, correction, deletion, restriction, or other rights under applicable law?
26. Are APIs/workflows available to support subject requests within the organization's required deadlines?
27. How are international transfer conditions identified and documented?
28. Can DPAs, sector rules, data requirements, and appropriate audit rights be verified?
29. Who is liable if a subprocessor suffers an incident or fails deletion?
30. Does the vendor give timely notice of changes to policies, purposes, locations, and subprocessors?

### 10.6. Operational verification

31. Does the organization have visibility into configurations and the actual list of received fields?
32. Does the vendor support running deletion tests, token revocation tests, or permission queries?
33. Is there separation between test/production environments and customer tenants?
34. Which controls are enabled by default vs. requiring customer configuration?
35. When a vendor cannot supply a piece of evidence, is there an explanation mechanism, compensating proof, and approved exception flow?

**Do not apply every single question verbatim to every vendor.** Tailor questions by risk tier and demand deeper evidence in high-impact areas.

## 11. Evaluating evidence: "having a certificate" does not end the review

Vendors may submit independent assessment reports, certificates, security whitepapers, infrastructure diagrams, DPAs, or questionnaire answers. Evaluate **scope, timeframe, exceptions, and relevance to the exact service being purchased**.

| Evidence type | What it can verify | Key limitations to remember |
| --- | --- | --- |
| ISO cert / security assessment | Management system or assessed control scope | Valid only inside certified scope; does not prove all data flows fit |
| SOC 2 or other audit reports | Controls tested over a specific period/scope | Check scope, period, exceptions, bridge letters if needed, and user entity responsibilities |
| DPA / processing terms | Binding commitments and allocation of duties | Contracts do not prove technical measures are deployed |
| Subprocessor list | Disclosed parties, roles, and locations | Can change; needs update tracking and verification |
| Architecture / data flow docs | Flows, systems, and data stores | Must match live integration and payloads |
| Independent test results | Certain controls were tested | May omit features in use or the org's tenant configuration |
| Deletion demo / API tests | Specific technical behavior in test environments | Still check backups, logs, copies, and operational commitments |
| Internal policies | Existence of procedures | Requires execution proof, owners, and updates |

### Checking evidence with six questions

1. **Right service?** A cloud hosting report does not prove a brand-new AI module shares the same controls.
2. **Right timeframe?** An old report may miss architectural changes.
3. **Any exceptions?** Did the vendor fix and verify prior findings?
4. **Who configures it?** The vendor may offer encryption/retention features, yet the customer must turn them on.
5. **Any proof beyond self-attestation?** Do logs, test results, audits, or independent reports back it up?
6. **Can evidence be shared safely?** Audit reports contain sensitive details under NDA; store in restricted repos, never distribute publicly.

**Certifications do not replace inspecting the privacy of how the organization uses the product.** An SDK may run on secure infrastructure yet still violate privacy if it collects ad events after a user declined that purpose.

## 12. Contractual clauses and DPAs to inspect

A **Data Processing Agreement (DPA)** or data processing addendum is a vital instrument defining processing terms and party obligations where aligned with legal roles and applicable frameworks. Contract titles and structures vary.

### Clause groups to review

| Clause group | What must be clear |
| --- | --- |
| Subject matter, duration, nature | Which services, which activities, which data/subject groups |
| Purpose and instructions | Process only for approved purposes; restrict secondary uses where applicable |
| Security and access controls | Staff permissions, confidentiality duties, technical/organizational measures |
| Subprocessors | Engagement conditions, change notices/objections, and flow-down liability |
| Locations and transfers | Processing locations, remote access, lawful transfer mechanisms |
| Subject rights support | Contacts, formats, timelines, export/rectification/deletion mechanics |
| Data incidents | Notification duty, required details, investigation cooperation, evidence |
| Audits / assessments | Access to evidence and reasonable audit mechanics, confidentiality bounds |
| Retention / termination | Data return, deletion, lawful exceptions, certifications, and backups |
| Service changes | Changes to policies, SDKs, subprocessors, storage regions, or data categories |
| Liability and breach handling | Remediation workflows, risk, costs, and contractual dispute paths |
| Sector / regional mandates | Mandatory terms under specific governing laws |

### Do not accept "absolute security" as a control

Phrases like "vendor commits to protecting data with all appropriate measures" rarely suffice to assess execution. Require descriptions or references to **specific controls**, proof methods, objection rights upon discrepancy, and change terms.

### Legal obligations to check at deployment time

Data protection laws, sector regulations, and notification/transfer duties evolve. In Vietnam as well as other jurisdictions, organizations must verify **active legislation, party roles, data categories, processing locations, and relevant activities** before concluding contracts/reviews are sufficient. Never blindly copy a GDPR template or another international contract to every activity in Vietnam.

**Legal and privacy sign-off should come from accountable roles.** This lesson explains process, not legal terms substituting for counsel on specific contracts.

## 13. Subprocessors: managing the chain, not just the direct vendor

A SaaS product may rely on cloud providers, email services, loggers, outsourced support, fraud detectors, or AI services. Each party may receive or gain access to a slice of data.

### Mandatory clarification questions

- Is there an official subprocessor list? What are each party's legal name, purpose, country, and data categories?
- Which parties process real data vs. merely provide infrastructure without plaintext access under normal design?
- When the vendor adds or swaps a subprocessor, how is the organization notified and what contractual objection/change rights apply?
- Do the prime vendor's obligations flow down appropriately to subprocessors?
- Does the vendor assess and audit its own supply chain?
- If a subprocessor suffers an incident, who handles notification and accountability?
- Upon deletion requests or offboarding, does deletion propagate to subprocessors, logs, and backups?

**Never look only at the primary data center country.** A service may host data in Region A while support engineers in another country access it remotely, logs flow to another region, or backups live elsewhere. Base assessments on **actual access and processing flows**.

### Risk example

A primary ticketing vendor claims "data stays in Region A," yet uses an external AI subprocessor to analyze ticket bodies. If tickets hold customer profiles, the AI flow can introduce new purposes, locations, and retention never reviewed initially. Verify inputs, model-improvement terms, logs, opt-out toggles, and deletion rights.

## 14. Cross-border transfers and processing locations

**Data residency** (where data rests) is only part of the question. International data transfers also encompass remote access, backups, replication, support, observability systems, subprocessors, and usage purposes.

| Situation | What to verify |
| --- | --- |
| DB hosted domestically, yet support accesses from abroad | Access rights, data types, actual locations, applicable duties |
| Data hosted in one cloud region | Do backups, logs, DR, exports, and subprocessors stay within that scope? |
| AI service generates outputs from PII prompts | Where prompts are processed, logged, trained on, retained, and received |
| Vendor transfers data onward to another recipient | Recipient role, lawful mechanism, contractual terms |
| Region changes on renewal | Need for legal, retention, backup, and data-flow re-review? |

Legal frameworks may require specific conditions, records, transfer mechanisms, or impact assessments. **Never assume all cross-border flows are banned or automatically allowed**; evaluate based on actual operations and active regulations.

In vendor records, separately track:

1. Primary data storage location.
2. Locations of copies, backups, logs, and DR systems.
3. Locations of authorized personnel/contractors.
4. Countries of subprocessors and independent recipients.
5. Assessed legal mechanisms and corresponding documentation.
6. Notification triggers if locations or mechanisms change.

## 15. Vendor access controls, security, and audits

A vendor may process data legitimately yet maintain weak internal controls, elevating risk to individuals. A deep review checks:

### 15.1. Identity and access control

- Segregation across customer tenants, support staff, infra admins, and end users?
- MFA for privileged accounts, least privilege, JIT, and periodic access reviews?
- Service/API accounts tightly scoped with key rotation/revocation?
- Audits when vendor staff view or export customer data?
- Joiner/mover/leaver revocation for departing staff, transfers, and expired contractors?
- Safeguards stopping vendor staff from viewing data without an authorized ticket/purpose?

### 15.2. Infrastructure, applications, and SDLC

- Encryption in transit/at rest and key management.
- Test/production separation and policy on using production data in tests.
- Object/field authorization testing preventing cross-tenant access.
- Patching, vulnerability handling, and security testing processes.
- Logging/monitoring controlling PII exposure and log read access.
- Backup, restore, DR, and protection of deleted data.
- Incident response plans and recovery drills.

### 15.3. Shared responsibility

With cloud/SaaS services, **the vendor may secure infrastructure while the customer must properly configure permissions, data, and retention**. For example:

| Item | Vendor may own | Customer organization may own |
| --- | --- | --- |
| Cloud infra security | Operating foundational infrastructure as committed | Choosing right services/regions and configuring workloads |
| Data sent to SDK | Executing per docs/contract | Sending only appropriate fields with valid processing basis |
| SaaS user permissions | Providing role mechanisms, audits, MFA | Assigning live roles, periodic reviews, HR lifecycle sync |
| Retention | Providing product TTL/deletion capabilities | Setting TTLs matching purposes and verifying outcomes |
| Subject requests | APIs / support workflows | Authenticating requesters, orchestrating, and tracking |
| Incidents | Detecting/reporting within committed scope | Assessing impact and meeting statutory obligations |

Final accountability depends on legal models and contracts; never treat an illustrative table as fixed liability allocation.

## 16. Data subject rights and transparency

Recipients can complicate fulfilling access, correction, deletion, restriction, or other rights under applicable law. Reviews must inspect **real workflows**, not merely the slogan "we support GDPR/privacy rights."

### Test across scenarios

| Request | What to verify with the vendor |
| --- | --- |
| Data access | Can extract exact subject dataset without mixing others' data |
| Rectification | Updates propagate to sources/relevant copies, avoiding stale re-syncs |
| Valid deletion | Mechanisms delete primary data, indexes, caches, exports, and subprocessors per scope/exceptions |
| Consent withdrawal (where applicable) | Halts flows under that purpose; handles prior data per obligations |
| Restriction / objection | Can stop or limit appropriate use rather than just hiding UI |
| Data portability | Appropriate formats, transfer channels, and recipient verification |
| Complaints / inquiries | Support contacts and feasible response timelines |

### Hard case: deleting data in backups

Vendors may maintain immutable or periodic backups. Never assume deleting from live databases cleared every copy. Understand backup retention limits, access rights, restore mechanics, and how deleted data is prevented from **resurrecting** post-restore. If records must be held under lawful duties, restrict purpose, viewers, and duration appropriately.

### Transparency

Where laws mandate disclosing purposes, recipients, recipient categories, or transfers, update privacy notices and choice UIs accordingly. Listing a vendor in an internal register **does not automatically satisfy transparency duties toward data subjects**.

Never offer "data is encrypted" as a substitute for stating sharing purposes. Users care about **who receives it, why, for how long, and how to control it**.

## 17. Data incidents: how must vendors support organizational response?

When a recipient detects unauthorized access, alteration, disclosure, destruction, or loss of availability of personal data, the organization needs enough information to assess impact, contain the incident, and weigh notification duties.

### Elements needed in agreements and playbooks

1. Emergency contacts available after hours where appropriate.
2. Activation triggers and **notification deadlines per applicable law/contract**, never vague verbal promises.
3. Initial details: discovery time, potentially affected systems/data, scope, containment status.
4. Cadence for ongoing updates while investigating; distinguishing confirmed facts from unknowns.
5. Mechanisms to preserve evidence, logs, and audits without leaking extra data during coordination.
6. Cooperation identifying subjects, records, locations, subprocessors, and affected flows.
7. Risk reduction measures: revoking credentials, fixing permissions, restoring integrity/availability.
8. Communication rules for regulators and subjects based on each party's role.
9. Root cause reports, fix effectiveness, and recurrence prevention timelines.
10. Confirmation of deletion/revocation of copies or exports generated during remediation per applicable duties.

**Never demand a vendor promise "all incidents resolved in one day" without defining what "resolved" means.** Separate detection, initial notice, containment, investigation, and recovery.

### Scenario: leaked partner API token

The organization detects a leaked CRM integration token. Determine token scopes, readable/exportable data, access logs, timestamps, rate limits, usage locations, and revocation mechanics. The vendor may need to export audit logs and confirm the old token fails. Rotating the token **is insufficient** if bulk exports or copies already occurred beforehand.

## 18. Testing and verifying an integration before go-live

A vendor with a spotless contract yet misconfigured integration can still leak data. Test in practice before sending real data.

| Test case | Expected result |
| --- | --- |
| Fire analytics event with URL holding test email | Outbound payload to vendor omits unnecessary email/secrets |
| User declines consent-based marketing | Corresponding requests/SDKs stay dormant before conditions are met |
| API account scoped only to send events | Cannot call customer-list export endpoints |
| Vendor SDK appends default metadata | Extra non-allowlisted fields detected and handled |
| Unassigned vendor support account | Cannot view raw tenant data |
| Submit test deletion request | Deletion workflow and response state verified |
| Revoke API key / token | Token loses access per design |
| Change region configuration | Detected and triggers review when applicable |
| Logs and crash reports with test data | Sensitive bodies omitted outside approved purpose and permissions |
| Generated export files | Exact records/fields only, with TTLs, audits, and download permissions |
| Decommission integration | Outbound flows stopped; webhooks/retry queues do not re-fire |
| Simulated backup restore | Deleted data does not reopen contrary to policy |

### Example event allowlist

Instead of sending the entire order object, an approved event might look like:

```json
{
  "event_name": "checkout_completed",
  "schema_version": 1,
  "channel": "mobile",
  "order_total_bucket": "200k-500k",
  "event_day": "2026-11-30"
}
```

This illustrates granularity reduction, **not proof of complete anonymity** if network metadata, cookies, sessions, or vendor linkage with other sources remain. Verify actual outbound requests, headers, IPs, SDK auto-collection, and subsequent backend sends.

### Sharing control pseudocode

```text
publish_to_vendor(event, identity, context):
    vendor = registry.lookup(event.destination)
    assert vendor.approval_status == "approved"
    assert vendor.contract_is_current()
    assert current_processing_purpose_is_permitted(identity, context, event.purpose)
    assert vendor_allowed_for_purpose(vendor, event.purpose)
    payload = allowlist_and_validate(event, vendor.approved_schema)
    assert payload_size_within_limit(payload)
    send_over_authorized_channel(vendor, payload)
    record_minimal_audit_metadata(vendor.id, event.type, event.purpose)
```

This pseudocode illustrates **control principles**. Applicable conditions depend on actual law, contracts, and design; never assume every purpose rests on consent. For SDKs running directly inside browsers/mobile apps, a backend filter cannot stop what the SDK auto-collects; test both client and vendor sides.

## 19. Approvals, exceptions, and residual risks

A review report must issue a **clear decision** and conditions, never just an overall score.

| Decision | When appropriate | Conditions to record |
| --- | --- | --- |
| Approved | Scope, contract, and controls meet risk tier | Dataset/purpose, configs, review date |
| Approved with conditions | Gaps manageable prior to or within bounded phase | Mandatory conditions, owner, deadline, verification method |
| Pending | Missing critical evidence or terms | Open items, who supplies them, no expansion of real data |
| Rejected | Unacceptable risk or unmet obligations | Rationale and alternatives |
| Exception | Residual risk reviewed by competent authority within permitted bounds | Purpose, bounds, expiration, compensating controls, approver |

**Internal exceptions cannot legalize activities violating mandatory rules.** Without a proper processing basis, transfer condition, or usage right, you cannot "accept risk" to waive statutory duties.

### Illustrative risk register

| ID | Risk scenario | Impact | Mitigation | Owner | Status |
| --- | --- | --- | --- | --- | --- |
| V-01 | SDK sends full URL containing email to vendor | Identity linkage, out-of-purpose sharing | Strip PII from URLs/events, test network | Web team | Planned |
| V-02 | AI subprocessor may use tickets for model improvement | Secondary data use | Disable feature, clear terms, verify | Privacy + Vendor owner | Under review |
| V-03 | Vendor API key holds broad export scope | Mass leak if key compromised | Least-privilege scope, rotation, audit | Security | Implemented |
| V-04 | Production deletion leaves indefinite backups | Over-retention and resurrection risk | Define TTLs, restore tests, contract | Vendor owner | Pending evidence |
| V-05 | Stated data residency ignores remote support | Out-of-scope transfer/access risk | Clarify access locations, legal review | Legal + IT | Open |

Post-control risk ratings must separate **planned**, **implemented**, and **verified**. Never lower risk scores merely because a vendor promised a fix or opened a ticket.

### YAML decision template

```yaml
vendor_review:
  id: VENDOR-PRIV-EXAMPLE-006
  vendor: "Example Analytics Provider"
  owner: "Product Analytics"
  service: "Event analytics"
  purposes:
    - "Error rate and funnel completion statistics"
  data_categories:
    - "Allowlisted product events"
  risk_tier: high
  role_mapping_status: verified
  subprocessor_list_status: pending_review
  legal_transfer_assessment: pending
  evidence:
    security_report: received_in_scope
    data_flow: verified_with_test_payload
    deletion_test: planned
  risks:
    - id: V-01
      status: mitigation_planned
    - id: V-04
      status: evidence_missing
  decision:
    status: pending
    conditions:
      - "Complete verification of subprocessors and processing locations"
      - "Confirm data transfer conditions where applicable"
      - "Verify data deletion and outbound field restrictions"
    approver: null
    production_personal_data_enabled: false
  review_trigger:
    - "Added subprocessor"
    - "Changed data/purpose"
    - "Incident or contract renewal"
```

This template illustrates governance documentation only; it is not a mandatory statutory schema or a real vendor evaluation.

## 20. Periodic monitoring and reassessment triggers

Vendor risk shifts as products add features, staff change, vendors swap subprocessors, or the organization broadens purposes.

### Common triggers

- Vendor adds SDKs, APIs, AI features, automated classification, or user tracking.
- Changes in terms for data use, model training, ads, or onward transfer rights.
- Adding/swapping subprocessors or support access locations.
- Expanding data types, sensitivity, subject volume, or export permissions.
- Longer retention or new copies appearing in logs/backups.
- Expired certificates/audit reports, or emergence of material exceptions.
- Security incidents, customer complaints, or failed test results.
- Contract renewals, scope expansions, or platform migrations.
- Regulatory or sector changes impacting the processing activity.
- Vendor ownership change, mergers/acquisitions altering data governance and contracts.

### Organizing monitoring

| Activity | Teams involved | Evidence |
| --- | --- | --- |
| Periodic review by tier | Vendor owner + Privacy/Security | Vendor records, findings, fresh decisions |
| Subprocessor list reconciliation | Privacy/Legal/Procurement | Versioned lists and deltas |
| Integration config checks | Engineering + Security | Payload tests, token scopes, TTLs, logs |
| Permission / retention checks | System owner + Vendor | Audit results, test exports/deletions |
| Monitoring incidents / new reports | Incident response + Vendor owner | Tickets, notices, actions |
| Residual risk tracking | Risk owner + approver | Mitigation proof, conditions, closure dates |

Not every vendor needs the exact same review cadence. **Schedules must reflect risk, contracts, and applicable obligations**, while major triggers require immediate evaluation rather than waiting for the next cycle.

## 21. On-site audits, remote audits, and evidence selection

An organization cannot and need not visit every vendor's office. Audit rights and evidence depth should scale proportionally to risk, contract terms, and practical feasibility.

- **Document review:** independent reports, policies, test summaries, DPAs, technical annexes, subprocessors.
- **Configuration review:** tenant settings, roles, sent fields, TTLs, storage regions, API scopes.
- **Remote evidence session:** vendor demonstrates deletion workflows, exports, incident escalation, or staff access controls.
- **On-site audit:** in high-risk cases or under contractual rights, deep inspection of physical/operational processes and controls.
- **Continuous controls monitoring:** alerting on config changes, subprocessor updates, and evidence expirations.
- **Independent assurance:** leveraging third-party assessment reports within appropriate scope alongside testing customer-managed controls.

### Avoiding two extremes

**Extreme 1: "Without direct access to vendor systems, auditing is impossible."** You can still request evidence, scope walkthroughs, test outputs, interviews, tenant configs, and independent assessments.

**Extreme 2: "Having a certificate means nothing else needs checking."** Certificates may omit specific features, new subprocessors, customer-side configs, or secondary uses.

### Audit findings

Each finding should state:

- Inspected criterion/policy/clause.
- Data and system scope.
- Evidence and confidence level.
- Impact on data subjects if the weakness is exploited.
- Priority, owner, deadline, and remediation steps.
- Closure verification criteria.
- Links to PIA/DPIAs or incidents where relevant.

When evidence is missing, log an **evidence gap**. Never infer "pass" because no violation was spotted, or "fail" when sources are insufficient to conclude; present the unverified state and corresponding governance decision.

## 22. Contract termination and verifying data deletion

**Offboarding** is where lingering risks are easily missed. Payments may stop while webhooks, tokens, exports, support accounts, or vendor copies stay live.

### Suggested workflow

1. Inventory data, environments, accounts, and integration flows to close.
2. Identify data needed back for lawful purposes and proper export formats.
3. Review contracts for termination dates, return/deletion deadlines, backups, and retention exceptions.
4. Cut outbound flows; disable SDKs/tags/webhooks; flush retry queues as appropriate.
5. Revoke API keys, service accounts, SSO, admin permissions, and network links per procedure.
6. Transfer or export truly necessary data via secure channels; verify completeness/integrity.
7. Request vendor deletion within controlled scope and cascade per commitments to subprocessors.
8. Obtain deletion confirmation, descriptions of remaining exceptions/backups, and final deletion dates.
9. Test that no endpoints/URLs retrieve data and no events still reach the vendor.
10. Update inventory, data maps, privacy notices (when needed), and retain closure proof per retention rules.

### Never promise absolute deletion without proof

- Deleting in an admin UI does not prove caches, exports, and logs were cleared.
- Deleting files in storage does not guarantee backups or partner-held copies vanish immediately.
- Certain records may remain under valid duties, requiring tight access/purpose limits and expiration tracking.
- Subprocessors must be accounted for per roles and agreements.

Where verification is incomplete, document **remaining copies/conditions** and residual risk. That is far more accurate than closing a ticket with "done."

## 23. Scenario A: Selecting a CRM vendor for customer support

### Context

A support team wants a SaaS CRM to store names, emails, phone numbers, ticket bodies, and notes. Vendor A offers strong pricing and published a security audit report, yet has not clarified ticket retention, support log storage locations, or AI subprocessors.

### Review to conduct

**Purpose and data:** define fields strictly needed for ticket resolution; avoid syncing transaction histories and sensitive data unrelated to support. For attachments, classify and restrict permitted file types.

**Roles and contracts:** define under which instructions the CRM acts, whether it may use tickets for model improvement or ads; clarify DPA, subprocessors, and audit rights.

**Technical:** inspect agent roles, MFA, export permissions, vendor support access, retention settings, logs/backups, and deletion capability.

**Subject rights:** test ticket search/deletion using synthetic data; verify retrieving one person does not expose others.

**Decision:** keep *pending* until the vendor clarifies AI subprocessors and deletion processes, or approve conditionally for verified features/data categories only. Never load real customer data into the CRM "just to try it out" before mandatory prerequisites pass.

## 24. Scenario B: Analytics and advertising vendor

A marketing team wants to embed a tracking SDK in a mobile app. The vendor touts "cookie-less" technology, yet the SDK still collects device IDs, IPs, screen events, and performs cross-app linkage.

### Risks to evaluate

1. Metadata and IDs may still constitute personal data.
2. The vendor may build or receive behavioral profiles beyond aggregate statistics.
3. The SDK may auto-initialize before purpose-based processing conditions are met.
4. Data may be passed to ad networks, subprocessors, or reused.
5. Withdrawing consent, deleting data, or removing the SDK might not purge previously sent data.

### Review plan

- Inspect SDK data flows via network tools with synthetic data.
- Reconcile analytics vs. marketing purposes; fire only authorized flows.
- Strip sensitive contents and PII from events; audit auto-collection.
- Verify opt-out/deletion APIs/processes, subprocessors, and cross-border transfers.
- Feed linkage/privacy-intrusion risks into PIA/DPIAs as appropriate.
- Approve only once obligations and purpose-scoped controls are proven.

**"Cookie-less" does not mean "no tracking" or "no personal data processing."**

## 25. Scenario C: Using an AI service to summarize support tickets

A product team wants to send support chat transcripts to an external AI service for summarization. Tickets may hold customer names, emails, order IDs, delivery addresses, payment disputes, and user-entered text.

### Questions to clarify

| Topic | Question |
| --- | --- |
| Prompt / data input | Can PII be stripped or substituted prior to sending? |
| Model training | Is data used to train/improve models or strictly for in-service inference? |
| Retention | How long are prompts, outputs, logs, and support records kept? |
| Subprocessors | Do other model/infrastructure providers receive the data? |
| Output | Could summaries leak sensitive data or cross-contaminate tickets? |
| Access | Can vendor support staff read contents, and under what conditions? |
| Deletion | Can inputs/outputs and related traces be deleted per obligations? |
| Cross-border | Through which locations do data and access traverse? |
| Incidents | Are there reporting and forensic processes if data leaks? |
| Exit | Upon ceasing AI use, can non-use of prior data outside permitted scope be confirmed? |

### Risk reduction options

- Send only text needing summarization, not full account histories.
- Redact unneeded personal info and check outputs too; never assume redaction is 100% reliable.
- Enforce contractual and technical bounds on processing purposes and model training.
- Isolate tenants and API key scopes, minimize logging and retention, and test cross-user/cross-ticket isolation.
- Restrict pilots to synthetic data until real-data approval passes.
- Conduct an impact assessment if processing sensitive data, large scale, or producing adverse outputs.

A vendor may claim "zero data retention"; inspect **the scope of exceptions**, such as abuse prevention systems, technical logs, legal holds, or data touching subprocessors. Never mistake a marketing slogan for an absolute deletion guarantee.

## 26. Scenario D: Logistics vendors and per-order data

Shipping partners require recipient names, contact numbers, addresses, and delivery instructions. Those fields **can genuinely be necessary for the purpose**. Reviews do not aim to ban sharing, but to ensure partners see only assigned orders and necessary fields.

Test cases include:

- Partner A cannot read orders assigned to Partner B.
- Once an order completes or shifts partners, access is revoked per policy.
- APIs never expose transaction histories, card numbers, or support notes outside purpose.
- Channels exist for valid data updates/deletions and post-delivery retention limits.
- Partner staff/drivers see only assigned deliveries, with audit logging.
- Exports and offline mobile devices are protected; customer lists are not kept indefinitely.
- Upon device loss or account compromise, the partner is obligated to report and cooperate.

Assess **server-to-server** flows, courier mobile accounts, CSV copies, logs, and sub-vendors. A passing API check does not prove data was purged from a driver's phone.

## 27. Vendor review checklist: before, during, and after engagement

### Before signing or integrating

- [ ] Business owner and specific usage purpose identified.
- [ ] Personal data, sources, subjects, and sensitivity classified.
- [ ] Data flow diagram mapped, including logs, backups, support, and subprocessors.
- [ ] Party roles evaluated per processing activity.
- [ ] Risk tier screened and PIA/DPIA obligations checked as appropriate.
- [ ] Evaluated lower-data alternatives or avoiding a vendor altogether.
- [ ] Requested and evaluated evidence matching product scope.
- [ ] Verified secondary uses, AI/model training, and advertising if relevant.
- [ ] Data processing and security terms align with roles and applicable laws.
- [ ] Verified processing locations, subprocessors, and applicable transfer conditions.
- [ ] Mechanisms exist for data subject rights, incidents, and data deletion.
- [ ] Clear approval decision, owner, residual risks, and conditions recorded.

### During configuration and operations

- [ ] Send only approved fields; test SDKs/events/APIs and metadata.
- [ ] API keys/service accounts have least-privilege scopes, MFA/JIT as appropriate.
- [ ] Tenant and record/field-level access tested.
- [ ] Purpose-based consent/choice enforced where applicable.
- [ ] Logs, crash reports, and support avoid out-of-scope PII collection.
- [ ] Retention, backup, export, and deletion settings configured and verified.
- [ ] Changes in vendors, subprocessors, storage locations, and SDKs monitored.
- [ ] Incident channels and data subject support capabilities active.
- [ ] Exceptions and open actions tracked until verified.
- [ ] Permissions and evidence reviewed on a risk-based cadence.

### Upon renewal, change, or termination

- [ ] Re-reviewed data scope, purposes, partners, and permissions.
- [ ] Inspected fresh evidence, audit findings, and incidents.
- [ ] Updated contracts/impact assessments if needed.
- [ ] Cut outbound data flows and revoked accounts, API keys, webhooks.
- [ ] Retrieved necessary data via secure channels.
- [ ] Obtained deletion confirmation, backup/copy scope, and valid exceptions.
- [ ] Tested that access and outbound transmissions ceased.
- [ ] Updated inventory and archived decision records per policy.

## 28. Self-check questions

1. Why might a vendor holding an active security certificate still be unsuitable for a specific personal data processing activity?
2. Distinguish a vendor processing on instructions from an independent recipient deciding purposes. Why must classification be per flow?
3. An app sends only hashed identifiers to an ad SDK. Can you conclude no personal data remains? Why or why not?
4. Data residency tells only the primary storage region. Which additional locations and access paths must be examined?
5. When a vendor adds an AI subprocessor, which parts of the review require updating?
6. If a vendor deletes data from production while backups persist for six months, how does that affect the assessment?
7. Why is testing live payloads vital even when a DPA forbids sharing sensitive fields?
8. A vendor provides a deletion API yet cannot explain deletion from logs and search indexes. Do you record pass, fail, or evidence gap? What comes next?
9. When an integration token leaks and is rotated, which evidence and data still require investigation?
10. If an organization stops using a SaaS tool but forgets to disable webhooks, what risk continues?
11. How do *planned*, *implemented*, and *verified* mitigations differ when making approval decisions?
12. Why may an internal governance exception never waive a mandatory statutory obligation?

## 29. Summary

**Vendor reviews** are a lifecycle privacy and risk governance process across the entire partnership—not a checkbox exercise collecting certificates before buying software. An effective evaluation establishes **purposes, data categories, roles, recipients, processing locations, subprocessors, retention, deletion capability, subject rights, security posture, and evidence verification**.

Prioritize **Privacy by Design**: avoid sending unnecessary data, limit identifiers and access rights, maintain transparency with subjects, govern sharing purposes, retain and delete across lifecycles, tie PIA/DPIAs to risky changes, and prepare early for incidents or offboarding. Contracts allocate obligations, while **testing and live audits prove whether committed boundaries actually hold**.
