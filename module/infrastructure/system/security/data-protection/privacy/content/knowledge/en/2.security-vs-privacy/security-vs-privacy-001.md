# Similarities and Differences Between Security and Privacy

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain **security (information security and safety)** and **privacy (privacy and personal data protection)** in plain, accessible language.
2. Distinguish security risks from privacy risks, including scenarios where a system is neither attacked nor suffers a data breach.
3. Identify shared responsibilities and distinct responsibilities of the two domains when collecting, using, sharing, retaining, and deleting personal data.
4. Make foundational design decisions aligned with **Security by Design** and **Privacy by Design**, and know when a privacy impact assessment is needed.

> **Key takeaway:** Security protects data, systems, and services against unauthorized access, modification, or disruption. Privacy asks **whether personal data should be processed at all, for what purpose, to what extent, by whom, for how long, and with what transparency and control for individuals**. A system can be technically very secure and still violate privacy.

## 2. Foundational Concepts

### 2.1. What Is Security?

Security is the set of principles, technical measures, processes, and people aimed at protecting information assets and systems. Three properties commonly used to describe security objectives are **CIA**:

| Property | Question to Answer | Example Controls |
| --- | --- | --- |
| **Confidentiality** | Can unauthorized parties read the information? | Access control, encryption, multi-factor authentication, key management |
| **Integrity** | Can data be altered, forged, or destroyed without authorization? | Integrity checks, audit logs, write controls |
| **Availability** | Are services and data available when authorized users need them? | Backups, redundancy, monitoring, recovery plans |

Beyond CIA, security operations also focus on identity authentication, authorization, action traceability, vulnerability management, and incident detection and response. The assets to be protected include not only personal data, but also source code, trade secrets, infrastructure, and service continuity.

**Example:** A customer profile database is encrypted at rest, only authorized employees can access it, and every read is logged. These measures reduce the risk of unauthorized access. However, they do not answer whether the business actually needs to store that entire profile.

### 2.2. What Is Privacy?

Privacy concerns an individual's rights, interests, and legitimate expectations regarding how information about them is collected, linked, inferred, used, disclosed, retained, and deleted. In digital product design, privacy is typically operationalized as **protecting personal data throughout the entire processing lifecycle**.

Personal data is not limited to full name, phone number, or identification number. Depending on context, an IP address, device ID, location, transaction history, usage behavior, audio recording, or a combination of multiple attributes can also directly or indirectly identify a person. Data assigned a pseudonym instead of a name can still be personal data if it can be linked back to a specific individual.

Core privacy questions include:

- **Purpose:** What specific need is the collection and processing solving? Are other purposes added later?
- **Lawful basis / grounds for processing:** Is there an appropriate basis under applicable regulations and the processing context? If consent is required, is the consent valid and manageable?
- **Minimization:** Are all of those data fields, level of precision, frequency, and retention period truly necessary?
- **Transparency:** Do the individuals concerned understand what data is being processed, by whom, and why?
- **Control and rights:** Is there a way to receive, verify, and fulfill requests for access, rectification, withdrawal of consent, erasure, or other rights where applicable?
- **Sharing and limits:** Is data used for unintended purposes, shared with partners, or transferred to other environments without appropriate safeguards?

Privacy is not merely anonymity or secrecy: a processing activity can be completely secret from outsiders yet still be excessive, lack transparency, or run counter to the reasonable expectations of the data subject.

### 2.3. How Do the Two Concepts Relate to Each Other?

Imagine data as a file placed inside a cabinet:

- **Security** asks: Does the cabinet have a good lock? Who holds the keys? Can unauthorized opening be detected?
- **Privacy** asks: Why was the file created? Is it necessary to keep every piece of information in the file? Has the person the file is about been informed? Who is permitted to use it, for what purpose, and when must it be destroyed?

Locking the cabinet is necessary, but it does not by itself prove that creating, copying, or storing the file is appropriate.

## 3. Similarities and Differences

### 3.1. Similarities

Security and privacy share a significant overlap:

1. **Both reduce the risk of harm:** Losing control over personal data can lead to fraud, discrimination, safety risks, financial loss, or loss of trust.
2. **Both require data governance:** You need to understand what data is held, where it resides, who can access it, which services it passes through, and when it is deleted.
3. **Both need early design:** Patching controls on after a product has already collected excessive data is costly and may not fully eliminate the risk.
4. **Both depend on people and processes:** Technical permissions do not replace training, policies, partner oversight, and accountability.
5. **Both share certain measures:** Encryption, least-privilege access control, environment separation, appropriate logging, vendor management, and incident response benefit both.

### 3.2. Comparison Table by Practical Decisions

| Perspective | Security | Privacy |
| --- | --- | --- |
| **Core objective** | Ensure confidentiality, integrity, and availability of data and systems | Ensure personal data processing is purposeful, limited, transparent, and respects individual rights and interests |
| **Scope / Subject** | All information assets, services, infrastructure, and users | Data tied to or relatable to individuals, along with the impact of processing on individuals |
| **First question** | "Who could intrude, steal, modify, or disrupt?" | "Should we collect, use, and share this data in that way?" |
| **Typical risks** | Information exposure, account takeover, data tampering, service disruption | Excessive tracking, misuse of purpose, inappropriate profiling, over-retention, denial of valid rights |
| **Incident indicators** | Anomalous access, misconfiguration, malware, or loss of availability | Inappropriate processing can occur **even without any attack** |
| **Common controls** | MFA, encryption, patch management, access control, backups, monitoring | Purpose limitation, minimization, notice, choice, retention limits, data subject rights fulfillment |
| **Risk assessment** | Threats, vulnerabilities, likelihood, and impact on assets/systems | Processing purpose, necessity, potential impact on individuals, scope, context, and mitigations |
| **Reference metrics** | Incidents, detection/remediation time, patch coverage, misconfigured permissions | Data collected beyond need, overdue data past retention, unresolved rights requests, opaque purposes |
| **Question on data deletion** | Will deletion destroy needed evidence or recovery capability? | Once the purpose ends or retention expires, is personal data still kept without an appropriate basis? |

**Note:** These are areas of emphasis to distinguish the two, not two separate silos. For example, a personal data exposure incident is a security issue **and** can also be a privacy incident. Conversely, a user tracking campaign without a clear purpose can create privacy risk even if every server is well protected.

### 3.3. Four Scenarios to Distinguish Them

| Scenario | Security | Privacy | Conclusion |
| --- | --- | --- | --- |
| Account data is stolen because an API fails to check authorization | Severe vulnerability exists | Can harm individuals and trigger incident response obligations | **Both** are affected |
| An app continuously collects precise location to provide city-level weather forecasts; data is encrypted and never leaked | Technical controls may be strong | Necessity, purpose, frequency, and transparency must be examined | **Privacy risk** despite strong security |
| A service stores no names, but servers go down due to a denial-of-service attack | Availability issue exists | Insufficient information to conclude a privacy violation | Primarily **security** |
| A product clearly states its purpose and collects only minimal data, but stores passwords in plaintext | Weak security, account takeover risk | Purpose/transparency principles alone do not adequately protect people | **Cannot be considered good privacy** without necessary security |

## 4. Why Is Good Security Not Enough to Protect Privacy?

Consider a shopping app with an encrypted database, controlled internal access, and no breach incidents. The app can still process personal data inappropriately if it:

- Forces users to provide their exact date of birth even though orders do not require this information.
- Continuously collects GPS coordinates even though it only needs a delivery address per order.
- Combines purchase history with external data sources to infer sensitive characteristics outside the disclosed purpose.
- Keeps copies of user behavior indefinitely "just in case we need it later."
- Shares buyer lists with advertisers without evaluating purpose, processing basis, notice, and appropriate agreements.

Here, the privacy question comes **before** the encryption question: does that data need to be processed at all? If the answer is no, the preferred solution is **not to collect or to stop processing** unnecessary data. Encrypting excessive data still leaves risks around purpose, retention limits, inference capabilities, and individual rights.

The reverse is also true: a carefully drafted privacy policy provides no adequate protection if the system permits unauthorized access. Therefore, privacy requires appropriate security safeguards, yet the scope of privacy is broader than preventing intrusion.

## 5. Security by Design and Privacy by Design

### 5.1. Two Approaches from the Start of the Development Lifecycle

**Security by Design** requires integrating system security into architecture, source code, deployment, and operations. Examples: authentication and authorization from the API design stage, proper secret storage, input validation, encryption, monitoring, and recovery planning.

**Privacy by Design** requires embedding human impact considerations into product and technical decisions from the very beginning. Examples: privacy-protective defaults with minimal collection, using data only for specified purposes, avoiding storing identifying data when unnecessary, providing understandable notices, and designing rights-fulfillment flows and deletion plans as soon as the data model is created.

Privacy by Design should not be understood as "adding a consent checkbox" at the end of a project. Privacy is determined by earlier choices: whether tracking features are enabled, whether the architecture allows separating identity from analytics, where data is stored, who can access it, and when it expires.

### 5.2. Example: Designing the Same Feature

**Requirement:** The product team wants to measure the completion rate of the account registration step.

| Decision | Security-oriented solution | Appropriate privacy addition |
| --- | --- | --- |
| Data sent to the analytics system | Transmit over a secure connection, authenticate the sender | Send a `signup_completed` event and coarse timestamp if sufficient; avoid sending name, email, password, or phone number |
| Who has view access | Only authorized analytics accounts | Prefer aggregated metrics; restrict individual-level queries when unnecessary |
| Logs | Tamper/deletion resistance, access monitoring | Do not log sensitive values; assign retention limits and purpose restrictions |
| Analytics vendor | API key management, integration security review | Verify sharing conditions, recipient role, data scope, and retention period |
| End of analytics need | Ensure deletion does not break service stability | Delete or aggregate data on a defined schedule; review copies and data recipients |

Pseudocode illustration of the **emit only necessary data** principle:

```javascript
// Illustrative example: event payload for measuring signup completion rate.
function buildSignupMetric(eventTime) {
  return {
    event: 'signup_completed',
    day: eventTime.toISOString().slice(0, 10),
  };
}

// Do not include email, password, phone number, or IP address
// in the payload when the measurement only needs daily event totals.
```

The code above illustrates **payload minimization** and does not by itself guarantee the privacy of the entire system: servers, SDKs, proxies, and logs may still process IP addresses, cookies, or device identifiers. Indirectly generated data flows must also be assessed.

## 6. Applying Both Across the Personal Data Lifecycle

```mermaid
flowchart LR
    A[Define Purpose] --> B[Minimal Collection]
    B --> C[Limited Use]
    C --> D[Controlled Sharing]
    D --> E[Time-Bound Retention]
    E --> F[Appropriate Deletion or Anonymization]
    C -. Data subject request .-> G[Receive and Process Rights]
    E -. Data subject request .-> G
```

The diagram depicts a simplified flow; in practice, data may be used, shared, and updated multiple times. Transparency, individual rights, and security obligations must be carried out across all stages.

| Stage | Privacy Questions to Ask | Supporting Security Controls |
| --- | --- | --- |
| **1. Define purpose** | Is the purpose specific and appropriate? Which fields are truly necessary? | Asset and sensitivity classification to select appropriate protection |
| **2. Collection** | Has clear notice been given and is there an appropriate processing basis? Can fields or collection frequency be reduced? | Securing forms, connections, keys, and data source authentication |
| **3. Use / Analysis** | Does usage match the stated purpose? Is data inferred or combined beyond expectations? | Access control, query monitoring, privilege separation, securing analytics environments |
| **4. Sharing** | Who is the recipient, what will they use it for, and are they receiving only the necessary data? | Transport channel security, vendor management, permission limits, and audit trails |
| **5. Retention** | Which purpose or obligation is the retention period tied to? Is it reviewed upon expiration? | Encryption, backups, access control, and log retention limits |
| **6. Rights fulfillment** | Is there a mechanism for individuals to submit requests and receive responses under applicable rules? | Requester verification; preventing disclosure to impersonators |
| **7. Deletion or anonymization** | Has the purpose or retention basis ended? Does data remain in copies, logs, or recipients? | Secure deletion, copy management, preventing unauthorized restoration where appropriate |

**A balancing decision:** Technical logs are useful for attack detection and investigation. However, logs can contain user IDs, IP addresses, URLs containing personal data, or user input. Good design identifies which logs are truly needed, masks or strips unnecessary details, restricts who can read them, and automatically expires them on a reasonable schedule. Avoid the extremes of "log everything forever" or "log nothing."

### 6.1. Data Sharing: Transport Security Alone Is Not Enough

When sending customer data to a delivery partner, an encrypted API channel only addresses protection in transit. You must also assess: which fields the partner actually needs, processing purpose, reuse restrictions, retention period, subprocessors, processing region, access rights, incident responsibilities, and deletion/return mechanisms when the partnership ends.

If the partner only needs the recipient name, contact number, and delivery location while fulfilling the order, sending the entire purchase history and other profile fields goes beyond necessity, even if the API is protected by TLS and strong keys.

### 6.2. Retention and Deletion: Must Be Designed from the Start

A retention policy should map **data category → purpose → retention basis/need → expiration point → next action → accountable owner**. Some data may need to be retained under legal obligations or to resolve disputes; this must be specifically identified and usage-restricted during retention, rather than promising immediate deletion of every copy in all circumstances.

When deleting, consider primary databases, search indexes, analytics warehouses, logs, data exports, caches, backups, and third parties. For backups where immediate per-record deletion is not feasible, establish a clear lifecycle policy, protect the backups, and ensure deleted data does not silently reappear upon restoration. "Hidden in the UI" does not mean "deleted from all systems."

### 6.3. Anonymization and Pseudonymization Are Not the Same

- **Pseudonymization:** Replacing a name or direct identifier with another code, while still allowing re-linking via a key, mapping table, or auxiliary data. This generally remains personal data and requires protection.
- **Anonymization:** Processing data so that individuals can no longer be identified using reasonable means in the relevant context. Re-identification risk from other datasets must be evaluated; merely replacing names with IDs is not enough to claim anonymization.
- **Encryption:** Helps protect data confidentiality when keys are properly managed, but does not remove the personal nature of the data; authorized parties who can decrypt it can still identify individuals.

## 7. How to Assess Risk: Threat Modeling and Privacy Impact Assessment

The two activities complement each other and can share the same data flow diagrams.

**Threat Modeling** asks: Which assets need protection, who might attack or misuse privileges, where are the trust boundaries, which vulnerabilities lead to exposure/tampering or disruption, and what technical controls are needed?

**Privacy Impact Assessment (PIA)** asks: Is the processing necessary and proportionate, who is affected, how sensitive is the data, does it involve monitoring/profiling or automated decisions, how are rights and expectations impacted, and can processing scope be reduced?

In some legal systems or internal policies, the assessment has a specific name and may be mandatory for certain types of processing. **DPIA** typically refers to a data protection impact assessment under the corresponding legal regime. Whether a PIA/DPIA is mandatory, along with specific timelines and documentation requirements, must be checked against applicable regulations governing the organization and processing activity; this lesson does not substitute for legal advice.

**Example: Location-Based Place Recommendation Feature**

| Question | Threat Modeling | Privacy Impact Assessment |
| --- | --- | --- |
| Where could location data be exposed? | APIs, apps, logs, admin accounts, third-party services | If exposed or combined with history, how could an individual be tracked? |
| Is precise location needed? | If stored, it must be protected at high sensitivity | Can approximate location or on-device processing be used instead? |
| Who accesses the data? | Check permissions of services, staff, and vendors | Does each role need identifying data or long-term history? |
| How long is it kept? | Configure access controls, backups, and secure deletion | What retention period fits the current recommendation purpose? |

A short practical workflow: (1) map data flows and recipients; (2) list purposes and data types; (3) identify both security threats and privacy impacts; (4) try **reducing or eliminating processing** before adding controls; (5) assign an owner, document decisions, and review when the feature changes.

## 8. Practical Scenario: Delivery App

An app collects names, phone numbers, addresses, live location, order history, and device IDs. The engineering team implements encryption in transit/at rest, staff access controls, and scheduled backups. Later, the growth team proposes keeping 24 months of location history for ad targeting analysis while also sending data to a new analytics partner.

**Security assessment:** Existing measures help, but you still need to check permission breadth, keys and logs, transport and partner security, historical data query access, backup management, and incident response.

**Privacy assessment:** The delivery purpose does not automatically permit continuous location collection or using location history for advertising. You must ask whether the feature can use the delivery address and point-in-time location when needed rather than detailed history; evaluate processing basis, notice content, appropriate rights/choices, and retention limits; and examine the impact of sharing with the partner.

**Proposed adjustments:**

1. Access location only when the user selects a location-dependent feature, at appropriate precision and frequency; prefer manual address entry when it meets the need.
2. Separate order-fulfillment data from analytics data; use aggregated metrics or data with reduced identifiability where possible.
3. Retain information only under a retention policy tied to applicable purposes and obligations; implement expiration, deletion, and copy checks.
4. Before integrating a new partner, define minimal fields, purposes, party roles/responsibilities, reuse conditions, security, retention limits, and how rights requests and incidents are handled.
5. Update notices and user control experiences to match actual processing; conduct an impact assessment where needed.

**Lesson from the scenario:** Encryption and access control address unauthorized access risks, whereas minimization, purpose limitation, transparency, and sharing governance address privacy risks created by product decisions themselves. Both sets of solutions are needed.

## 9. Cross-Functional Coordination in an Organization

| Role | Key Contribution |
| --- | --- |
| **Product / Business** | Define processing purposes, genuine data needs, user value, and less intrusive alternatives |
| **Engineering / Architecture** | Map data flows, design collection limits and access controls, retention/deletion mechanisms, and technical security controls |
| **Security** | Assess threats, secure systems, test/monitor, and handle technical incident response |
| **Privacy / Legal / Compliance** | Assess processing basis and scope, transparency, individual rights, sharing, data transfers, and impact assessments as required |
| **Operations / Customer Support** | Receive data requests, process them under approved procedures, report incidents, and respond to the right individual |

Responsibilities may be distributed differently across organizations. The core point is that **those who decide the purpose of processing and those who build the system must collaborate**, rather than offloading all privacy responsibility onto the security team or a policy document.

### Short Pre-Launch Checklist for Features Processing Personal Data

- [ ] Clearly describe purposes, data categories, collection sources, users, and recipients.
- [ ] Justify every data field, precision level, and frequency against need; consider less data-intensive options.
- [ ] Establish an appropriate processing basis and notice; design choice or consent flows where needed.
- [ ] Classify data, define access permissions, transport/storage protections, and appropriate monitoring.
- [ ] Establish policies for retention, expiration, deletion/anonymization, and handling data in backups, logs, and partner systems.
- [ ] Support receiving, verifying, and fulfilling data subject rights under applicable rules.
- [ ] Review sharing or secondary-purpose uses; conduct an impact assessment where required.
- [ ] Assign a control owner, incident detection/reporting path, and a review schedule when the feature changes.

## 10. Common Misconceptions

**"Encrypted data is no longer personal data."** False. Encryption protects confidentiality but does not sever the link to an individual if it can still be decrypted or linked.

**"Not getting hacked means there are no privacy issues."** False. Overcollection, over-retention, inappropriate tracking, or misuse of purpose can still cause harm without an attacker.

**"Once users consent, we can use the data for anything."** False. The scope, purpose, and conditions of consent (when consent is the applicable basis) must be respected; processing must also satisfy other requirements. Consent should not be treated as a default blanket solution for every case.

**"Internal data doesn't need privacy consideration."** False. Technically valid internal access does not automatically authorize employees to use personal data for any purpose.

**"Deleting the account is enough to delete all data."** Not necessarily. You must evaluate data remaining in logs, backups, analytics tools, and recipients, while checking applicable retention obligations.

**"Hiding the name and replacing it with a user ID means the data is anonymized."** False in many cases. The ID can be linked back or combined with other data to identify an individual; that may only be pseudonymization.

## 11. Self-Check Questions

1. A system logs detailed customer locations for many years, encrypted and accessible only to two administrators. Which questions belong to security, and which belong to privacy?
2. You need to measure how many people click the "Complete" button. Do you need to include email and phone number in every analytics event? What other indirect identifying sources need checking?
3. When sending data to a vendor, why are checking TLS and API keys still not enough?
4. Why must data deletion be considered when designing the storage architecture?

**Answer hints:** (1) Security examines access control, encryption, logs, and threats; privacy examines purpose, necessity of precise location, retention period, and tracking impact. (2) Contact details are usually unnecessary if only counting events; check IPs, cookies, SDKs, and logs. (3) Purpose, data volume, usage rights, retention period, and recipient responsibilities must be clarified. (4) Data exists across many copies and transmission paths; lacking upfront design makes locating, expiring, and properly deleting data difficult.

## 12. Takeaways

- **Security** primarily answers: *Are data and systems protected against unauthorized access, modification, or disruption?*
- **Privacy** primarily answers: *Is personal data processing necessary, purposeful, transparent, limited, and respectful of individual rights?*
- **Security is a critical enabler for privacy, but does not by itself guarantee privacy.** To build systems that process personal data responsibly, simultaneously protect data, minimize collection, govern sharing, define retention/deletion limits, enable rights fulfillment, and assess impact from the start.
