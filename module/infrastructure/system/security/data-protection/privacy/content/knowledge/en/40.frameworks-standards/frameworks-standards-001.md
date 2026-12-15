# NIST Privacy Framework

> **Chapter:** Frameworks and Standards  
> **Module:** SECURITY_DATA_PROTECTION_PRIVACY — protecting privacy across the entire personal data lifecycle, from purpose specification, collection minimization, transparent notice, and data subject rights to Privacy by Design, sharing governance, retention, deletion, and privacy impact assessments.

## Learning Objectives

After this lesson, learners can:

1. Explain the purpose, scope, voluntary nature, and structure of the **NIST Privacy Framework**.
2. Describe the five Functions in Privacy Framework 1.0: **Identify-P, Govern-P, Control-P, Communicate-P, and Protect-P**.
3. Use **Current Profile, Target Profile, and Implementation Tiers** to describe the current state, target state, and maturity level of privacy risk management activities.
4. Map personal data processing activities to the Core, Categories, and Subcategories, while identifying appropriate criteria, owners, and evidence.
5. Integrate the Privacy Framework with enterprise risk management, cybersecurity, DPIA/PIA, and applicable legal requirements without confusing a framework with law or certification.
6. Build a risk-based adoption roadmap, prioritizing impacts on individuals and verifying control effectiveness across the entire data lifecycle.

## 1. What is the NIST Privacy Framework?

The **NIST Privacy Framework (PF)** is a voluntary tool that helps organizations identify and manage **privacy risks arising from data processing activities**. The framework is built around an enterprise-level risk management approach so that leadership, legal, privacy, product, data, engineering, and security teams can collaborate on impacts to individuals.

Crucially, the Privacy Framework does not only ask whether systems are attacked or whether data is stolen. It also helps organizations examine how collecting, using, linking, inferring, retaining, sharing, and deleting data can cause an individual to **lose control, be surveilled, be treated unfairly, lose opportunities, or suffer harm**.

For example, an application with strong encryption and zero breach incidents can still create privacy risk if it collects precise location continuously when only an approximate location is needed to find a store. The Privacy Framework helps an organization describe processing activities, understand individual needs, decide how to control data, and communicate appropriate choices.

### 1.1. Version and Document Status

At the time of writing this lesson (**November 30, 2026**), NIST publishes **Privacy Framework Version 1.0 (January 2020)** and the **Privacy Framework 1.1** project page still lists the final release as “Coming soon”. NIST released the **Initial Public Draft (IPD) of Version 1.1 on April 14, 2025**; the public comment period closed on June 13, 2025. Therefore:

- This lesson uses the **Version 1.0 structure** as the primary foundation to explain the Core, Profiles, and Tiers.
- Version 1.1 IPD is a **draft reference for update trends**, not presented as a final published version.
- In actual implementation, check the NIST website to confirm the latest version, supporting documentation, and mappings at the time of application.

NIST describes the Privacy Framework as a voluntary tool without the force of a legal regulation. Using the framework does not automatically prove an organization complies with all personal data laws, nor does it create a universally applicable “NIST Privacy Framework compliant” certification.

Official sources for version cross-referencing:

- NIST Privacy Framework: https://www.nist.gov/privacy-framework
- Privacy Framework 1.1 Project: https://www.nist.gov/privacy-framework/new-projects/privacy-framework-version-11
- NIST Privacy Framework Version 1.0: https://www.nist.gov/privacy-framework/privacy-framework
- NIST Privacy Framework 1.1 Initial Public Draft (NIST CSWP 40): https://csrc.nist.gov/pubs/cswp/40/nist-privacy-framework-11/ipd

### 1.2. What Problems Does the Framework Solve?

| Organizational Problem | How the Privacy Framework Helps |
| --- | --- |
| Not knowing what data is being processed where | Creates inventory and mapping of data flows, systems, recipients, and purposes |
| Privacy handled by only one team | Establishes governance, owners, roles, and cross-functional decision-making mechanisms |
| Collecting more than needed | Evaluates purpose, necessity, individual expectations, and choices |
| Lack of control over vendors and processors | Identifies the processing ecosystem, sharing flows, and third-party risks |
| Policies exist on paper without proof | Translates objectives into Categories/Subcategories, controls, and evidence |
| Users do not know how data is used | Designs appropriate communication, notice, and awareness activities |
| Focusing only on protecting data from security incidents | Combines security controls with risk management from processing activities themselves |
| Not knowing in what order to improve | Compares Current Profile with Target Profile and prioritizes gaps |

## 2. Core Mindset: Privacy Risk Arises from Data Processing

The Privacy Framework is designed to help organizations manage privacy risk while continuing to develop products and services. It emphasizes the relationship between **data processing activities** and **potential consequences for individuals**.

A practical way to describe risk:

> **Data and purpose** → **processing activity** → **risk condition or event** → **affected individuals** → **consequences to rights/interests**.

Example:

> An application collects users' precise location continuously at regular intervals, links it with a device ID, and sends it to an analytics provider. Users lack appropriate choices to limit tracking. The provider or someone with access can infer home addresses, workplaces, and private schedules, leading to loss of control and safety risks.

In the example above, the risk is not only “data getting hacked”. Tracking beyond necessity can already cause impact even when every request is transmitted over TLS and there is no unauthorized access.

### 2.1. Distinguishing Privacy Risk and Cybersecurity Risk

The two risk types are related but not identical:

| Perspective | Question | Example |
| --- | --- | --- |
| **Cybersecurity risk** | Are systems, data, and services compromised in confidentiality, integrity, or availability? | An attacker exfiltrates a database containing customer profiles |
| **Privacy risk** | How can the way data is collected, used, linked, shared, or retained cause consequences for individuals? | A legitimate system collects overly detailed location history and uses it for behavioral classification |

A breach incident typically creates both types of risk. However, a technically secure system can still cause privacy impacts through product design, processing purposes, or automated decisions. Conversely, privacy measures such as data minimization, retention limits, and purpose separation can also reduce the consequences of a security incident.

### 2.2. Privacy Is Not Just Data Confidentiality

When assessing under the Privacy Framework, consider:

- **Participation and choice:** Can individuals understand, choose, and change their decisions?
- **Predictability:** Is data used in ways individuals can reasonably understand and expect?
- **Manageability:** Can individuals and the organization control data across the entire lifecycle?
- **Inference impacts:** Do models generate new attributes or conclusions that affect individuals?
- **Fairness and opportunity:** Does data lead to adverse outcomes, discrimination, or lack of recourse?

This is why checking only database permissions or disk encryption is insufficient to evaluate privacy as a whole.

## 3. Structure of Privacy Framework 1.0

Privacy Framework 1.0 has three interconnected components:

1. **Core:** a set of Functions, Categories, and Subcategories expressing desired privacy risk management outcomes.
2. **Profiles:** a way to select and prioritize outcomes in the Core based on organizational context, goals, and risk level.
3. **Implementation Tiers:** descriptions of the rigor and consistency of how an organization manages privacy risk.

~~~mermaid
flowchart TD
    A["NIST Privacy Framework"] --> B["Core"]
    A --> C["Profiles"]
    A --> D["Implementation Tiers"]
    B --> E["Functions"]
    E --> F["Categories"]
    F --> G["Subcategories"]
    C --> H["Current Profile"]
    C --> I["Target Profile"]
    H --> J["Gaps and priorities"]
    I --> J
    D --> K["Governance practice maturity"]
    J --> L["Roadmap and actions"]
    K --> L
~~~

**Do not treat the three components as three fixed sequential steps.** The Core provides the language to describe outcomes; Profiles help select what needs to be achieved; Tiers help communicate about how risk is managed. An organization can tailor them to its size and context, provided it can explain its scope, selections, and rationale.

## 4. The Five Functions of Privacy Framework 1.0

Core 1.0 has five Functions, commonly denoted with the **-P** suffix to distinguish them from corresponding Functions in the Cybersecurity Framework:

| Function | Objective | Guiding Question |
| --- | --- | --- |
| **Identify-P (ID-P)** | Understand how data is processed and the associated privacy risks | What data, whose, where does it go, what is it used for, and what impact does it create? |
| **Govern-P (GV-P)** | Establish policies, roles, responsibilities, and risk management strategy | Who decides, oversees, and is accountable for privacy? |
| **Control-P (CT-P)** | Manage how data is processed in alignment with individual expectations and choices | Are collection, use, and sharing controlled according to valid purposes? |
| **Communicate-P (CM-P)** | Communicate information and support awareness about processing activities | Do individuals and stakeholders receive understandable, timely information? |
| **Protect-P (PR-P)** | Protect data from inappropriate access, use, disclosure, modification, or loss | Are data and system safeguards effective? |

The Functions support one another. For example, to protect location data (Protect-P), an organization needs to know where location is collected (Identify-P), have policies on who may use it and why (Govern-P), have mechanisms to limit use (Control-P), and explain choices to users (Communicate-P).

### 4.1. Identify-P — Understand Data and Risks

Identify-P focuses on building understanding of processing activities, the ecosystem, context, and privacy risks. Common activities include:

- Building inventories of data, systems, processing flows, purposes, and recipients.
- Understanding groups of individuals, needs, expectations, and service usage contexts.
- Identifying potential impacts when data is collected, combined, inferred, shared, or retained.
- Assessing risks, priority levels, and risk management approaches within organizational strategy.

**Example:** Before adding a map SDK, the product team maps location from the app to the backend and providers; determines whether precise location is necessary, which users are affected, and what other metadata the SDK collects automatically.

### 4.2. Govern-P — Establish Accountability and Decision-Making

Govern-P embeds privacy into enterprise-level governance and risk management:

- Establishing policies, processes, standards, and approval mechanisms.
- Defining roles and authorities across Product, Engineering, Privacy, Security, Legal, Data, and vendor owners.
- Monitoring execution and handling exceptions.
- Connecting privacy risk to organizational strategy, resources, and risk appetite.

**Example:** Every feature using health data requires an owner, processing rationale, an impact assessment when warranted, a recipient list, and an approver. Any change in purpose must trigger a re-review.

### 4.3. Control-P — Manage Processing Activities

Control-P focuses on how data is collected, used, stored, linked, shared, and managed in line with individual choices or expectations:

- Defining processing policies for each purpose and data type.
- Limiting or adjusting collection, use, and sharing.
- Enforcing choices, changes, restrictions, and related individual requests where applicable.
- Managing data across the entire lifecycle.

**Example:** An application collects location once when a user taps “Find nearby stores”, does not continue background tracking, and provides a manual address entry option.

### 4.4. Communicate-P — Transparent Communication

Communicate-P helps individuals and stakeholders understand processing activities and how privacy is managed:

- Providing information about purposes and how data is processed.
- Informing about choices and the effects of those choices.
- Communicating policies, changes, and responsibilities to employees/partners.
- Designing content, timing, and channels suited to the recipients.

**Example:** Before enabling marketing analytics, the interface explains what data is used and for what purpose; declining marketing analytics does not inadvertently disable essential functionality.

### 4.5. Protect-P — Protect Data and Systems

Protect-P focuses on safeguards for data and processing systems:

- Protecting identities, authentication, and access privileges.
- Protecting confidentiality, integrity, and availability of data.
- Reducing risk of unauthorized access, use, disclosure, or alteration.
- Integrating security into storage, transmission, backup, logging, and operations.

**Example:** Encrypting data in transit/at rest, tenant-based access control, keeping tokens out of logs, and enforcing record-level authorization on APIs.

**Protect-P does not replace the other four Functions.** If an organization perfectly secures a database yet collects unnecessary data, fails to disclose purposes, and shares broadly with vendors, its privacy program remains incomplete.

## 5. Categories and Subcategories: Turning Principles into Verifiable Outcomes

Each Function is divided into Categories, and then into Subcategories describing specific outcomes. Organizations use them to articulate desired outcomes and design appropriate checks.

Examples of groupings in Privacy Framework 1.0:

| Function | Selected Categories in Core 1.0 | Example Desired Outcomes |
| --- | --- | --- |
| Identify-P | Inventory and Mapping; Business Environment; Data Processing Ecosystem; Risk Assessment; Risk Management Strategy | Have data maps and sharing flows; understand context, affected groups, and risks |
| Govern-P | Governance Policies, Processes, and Procedures; Oversight; Cybersecurity and Privacy Risk Management | Have policies, owners, oversight, and risk handling mechanisms |
| Control-P | Data Processing Policies, Processes, and Procedures; Data Management; Disassociated Processing | Manage purposes, choices, rights, and disassociation techniques where appropriate |
| Communicate-P | Communication Policies, Processes, and Procedures; Data Processing Awareness | Information and choices are communicated appropriately; personnel understand responsibilities |
| Protect-P | Data Processing Policies, Processes, and Procedures; Identity Management, Authentication, and Access Control; Data Security | Have least privilege, data protection, integrity, and storage/transmission controls |

The Category names in the table above are summarized for learning purposes. When building formal crosswalks or conducting official assessments, reference the **exact names, identifiers, and Subcategory text in Core Version 1.0**; do not use this summary table in place of the source document.

### 5.1. Example of Reading a Subcategory

Suppose an organization needs to achieve the outcome: “personal data is processed according to specified purposes and unnecessary fields are minimized”.

This can be translated into a control chain:

1. **Desired outcome:** only process data necessary for specified purposes.
2. **Process:** every API/event has an allowlist schema, purpose, owner, and retention period.
3. **Technical controls:** strip unnecessary fields, restrict permissions, segregate data by purpose.
4. **Evidence:** data inventory, schemas, SDK configuration, canary requests, and review results.
5. **Effectiveness measurement:** tests confirm no out-of-allowlist fields appear in client, server, logs, or vendors.

Having a policy or checking a box on a checklist should not be treated as completing a Subcategory. Define **the required outcome and evidence proving it operates effectively** in the real environment.

## 6. Profiles: Current Profile and Target Profile

A Profile describes which outcomes in the Core are relevant to the organization, product, or processing activity under assessment. It turns the Framework from a reference catalog into a **prioritized picture of current state and target state**.

### 6.1. Current Profile

The Current Profile describes the current state based on evidence:

- Existing processes and controls.
- Degree of execution and scope of coverage.
- Outcomes achieved, not achieved, or lacking evidence.
- Current risks, exceptions, and limitations.

A Current Profile should not be built solely from interviews or “yes, we do that” answers. Inspect policies, configurations, sample transactions, logs, requests, rights request outcomes, and recipient evidence.

### 6.2. Target Profile

The Target Profile describes the desired state aligned with goals, risks, resources, and applicable requirements. It does not necessarily treat every Subcategory with equal priority. For example:

- A mobile system with precise location needs special controls around purpose, choice, background execution, and sharing.
- A learning platform needs to prioritize children's data, guardians, learning records, and deletion rights.
- An analytics platform needs to prioritize event catalogs, vendors, pseudonymous IDs, retention, and opt-out controls.

### 6.3. Gaps Between Current and Target

| Outcome | Current Profile | Target Profile | Gap / Action |
| --- | --- | --- | --- |
| Analytics flow inventory | Has SDK list but lacks auto-collected events and fields | Has mapping of event/field/vendor/region/purpose | Inspect runtime requests and update inventory |
| User choice | Banner displayed, but server-side events not controlled | All emission points honor appropriate state/choice | Synchronize client/backend/queue state and test opt-out |
| Retention | Primary DB has TTL; logs/vendors lack verification | All stores and recipients have clear retention/deletion schedules | Add retention register, jobs, and recipient verification |
| Access permissions | Shared role for support team | Role scoped by task, tenant, and record | Split roles, add audit trail, and test cross-access |

**Gaps must lead to actions with owners, deadlines, and evidence.** A Target Profile without resources or implementation decisions is merely wishful thinking.

## 7. Implementation Tiers

Privacy Framework 1.0 describes four Tiers, ranging from informal risk management practices to adaptive and continuous improvement:

| Tier | General Description | Practice Indicators |
| --- | --- | --- |
| **Tier 1 — Partial** | Risk management lacks formality or is reactive on a case-by-case basis | Some activities exist, but are inconsistent, individual-dependent, and poorly coordinated |
| **Tier 2 — Risk Informed** | Risk awareness exists and some activities are risk-driven | Approvals and prioritization exist in some teams, but are not consistently integrated organization-wide |
| **Tier 3 — Repeatable** | Processes are defined, approved, and executed more consistently | Policies, owners, periodic evidence, cross-functional mechanisms, and change controls exist |
| **Tier 4 — Adaptive** | Practices improve based on measurement, learning, and changing context | Risks are monitored continuously, response is rapid, integrated into decisions, and improvement is proactive |

Tiers are **not a certification scale, and Tier 4 is not a mandatory target for every organization by default**. The appropriate level depends on size, context, resources, data sensitivity, and consequences to individuals. What matters is that practices are commensurate with risk, not simply chasing a higher label.

### 7.1. Example Applying Tiers to Deletion Requests

- **Tier 1:** Deletion requests handled manually when someone sends a reminder; relies on staff knowing where to look.
- **Tier 2:** Awareness that the database and analytics hold data; some teams have checklists, but vendor outcomes are not tracked consistently.
- **Tier 3:** Workflow, owner, deadlines, data store inventory, recipient controls, audit trail, and periodic sample checks exist.
- **Tier 4:** Deletion failures are monitored, drift is detected, end-to-end outcomes are measured, root causes are analyzed, and designs are updated when systems/providers change.

An organization should not claim Tier 3 solely because it issued a procedure. Evidence is needed showing teams actually follow it and exceptions are handled under control.

## 8. Integration with Enterprise Risk Management and Cybersecurity

The Privacy Framework is built to align with enterprise risk management and cybersecurity systems. It helps bring privacy discussions into a shared governance language with leadership, product management, and engineering.

| Component | Question | How to Integrate |
| --- | --- | --- |
| Enterprise Risk Management (ERM) | Which privacy risks should be prioritized at the enterprise level? | Link individual-impact scenarios to the risk register, owners, and investment decisions |
| NIST Cybersecurity Framework | How are systems and data technically protected? | Use security measures to support Protect-P and mitigate a portion of privacy risk |
| Data governance | Who owns data, quality, usage rights, and retention? | Link inventory, lineage, classification, access, and lifecycle |
| DPIA/PIA | How can processing activities impact individuals? | Use the Privacy Framework to structure governance; use DPIA/PIA to analyze specific activities per applicable requirements |
| Compliance/legal register | Which legal/contractual obligations apply? | Map requirements into controls and evidence within the Profile |
| Product lifecycle | When should privacy be assessed? | Embed reviews into design, development, release, vendor onboarding, and purpose changes |

### 8.1. The Framework Does Not Replace Law

An organization can use the PF to manage risks better, but it must still identify applicable laws and obligations based on where data subjects are located, where processing occurs, data types, party roles, and sector. Obligations regarding lawful basis, consent, notice, data transfers, deletion rights, incident reporting deadlines, or DPIAs are not automatically determined merely by selecting a Subcategory.

When differences exist between internal baselines and legal requirements, follow **applicable legal obligations** and document how they map into the Profile. Do not use a claim of “NIST PF implemented” as an exemption from compliance.

## 9. Applying the Privacy Framework in a Project

A practical implementation can be broken into the following steps. Organizations can adjust the order or iterate as context changes.

### Step 1 — Define Context

Select the scope: entire organization, a product, a system, a process, or a processing activity. Identify goals, affected individual groups, data types, recipients, markets, and related requirements.

### Step 2 — Build Inventory and Mapping

List collected data, purposes, sources, transmission flows, storage systems, SDKs/vendors, access permissions, retention, backups, and rights fulfillment processes. Include logs, caches, exports, models/analytics, and derived data where applicable.

### Step 3 — Identify Impacts and Risks

Describe consequences to individuals, such as loss of control, surveillance, discrimination, fraud, loss of opportunity, or safety risks. Assess severity, likelihood, vulnerable groups, and uncertainties.

### Step 4 — Build the Current Profile

Select relevant Categories/Subcategories and assess status based on evidence. Document what is implemented, missing, ineffective, or not applicable along with rationale.

### Step 5 — Establish the Target Profile

Define desired outcomes to meet goals and acceptable risk levels. Prioritize by consequences to individuals, obligations, and dependencies between controls.

### Step 6 — Build a Roadmap

Each gap has an owner, resources, deadline, interim measures, metrics, and acceptance tests. Do not spread effort evenly across every Subcategory at the same priority.

### Step 7 — Implement and Verify

Inspect configurations, APIs, SDKs, permissions, notices, sharing, retention, deletion, and system behavior. Run positive tests, negative tests, and change/recovery scenarios.

### Step 8 — Monitor and Update

Re-assess when adding data/purposes, vendors, markets, AI models, storage environments, when laws change, or when incidents occur. Update Current/Target Profiles and residual risk decisions.

~~~mermaid
flowchart TD
    A["Select scope and context"] --> B["Data inventory and mapping"]
    B --> C["Identify impacts and risks"]
    C --> D["Current Profile"]
    D --> E["Target Profile"]
    E --> F["Gaps, owners, and roadmap"]
    F --> G["Implement controls"]
    G --> H["Test and collect evidence"]
    H --> I["Monitor and update"]
    I -->|"Changes/incidents"| B
~~~

## 10. Practical Scenario: Pickup Point Locator App

A company launches an app helping customers find the nearest pickup point. The development team plans to:

- Collect precise location when the app opens and continue sending location every few minutes.
- Use an analytics SDK to measure user journeys.
- Share events with a map provider and an analytics provider.
- Retain location history for 12 months to “improve recommendation models”.
- Allow support staff to look up history by customer ID.

### 10.1. Identify-P: Understand Processing Activities

Map location from the device to the backend and both providers. Identify precise location, device ID, timestamps, search history, and automatically emitted events. Distinguish the single action of finding nearby points from continuous journey tracking.

### 10.2. Govern-P: Who Decides and Is Accountable?

Identify the product owner, Privacy, Security, Legal, Data, and vendor owners. Define which purposes are permitted, who approves SDKs and data fields, retention periods, support staff permissions, and re-review triggers.

### 10.3. Control-P: Minimize and Control Processing

Evaluate whether approximate location, one-time location, or manual address entry can be used. Send only necessary events, separate analytics and mapping purposes, verify applicable choices, disable background tracking if unneeded, shorten history retention, and maintain a data rights workflow.

### 10.4. Communicate-P: Explain and Offer Choices

Clearly inform users when location is accessed, for what purpose, to which parties it is sent, and what choices exist. Avoid using a generic description like “improve experience” for both functional positioning and behavioral analytics.

### 10.5. Protect-P: Safeguard Data

Use TLS, tenant/role-based access control, key management, customer-scoped lookup limits, logs free of plaintext coordinates, and export controls. Inspect actual requests from the app and SDKs.

### 10.6. Condensed Current Profile and Target Profile

| Item | Assumed Current State | Target State | Acceptance Evidence |
| --- | --- | --- | --- |
| Location | Precise collection every few minutes | One-time or approximate when requested by user | OS permission, network, and background state tests |
| Analytics | Sends persistent IDs and full URLs | Sends only necessary events/fields per purpose | Canary tests at client, gateway, and vendor |
| Retention | Retained 12 months by default | Retention aligned with proven necessity | TTL, deletion jobs, and expired data checks |
| Support | Staff can look up broad history | Permissions scoped by task, tenant, and needed timeframe | Role tests, access logs, and export checks |
| Transparency | Single generic notice | Purpose-specific notices and appropriate choices | UX review and opt-out/withdrawal tests |

**Desired outcome:** the company still helps customers find pickup points, while reducing location data, limiting sharing and retention, and holding evidence that measures operate. Implementation must continue evaluating legal obligations and privacy impacts in the real context.

## 11. Mapping the Framework to the Personal Data Lifecycle

The five Functions can participate together across multiple stages; do not assume each Function applies only once.

| Data Lifecycle Stage | Identify-P | Govern-P | Control-P | Communicate-P | Protect-P |
| --- | --- | --- | --- | --- | --- |
| **Purpose definition** | Understand context and individual groups | Approve purpose and owner | Limit processing scope | Explain intended purpose | Protect analysis documents and systems |
| **Collection** | Inventory sources and fields | Define rights, responsibilities | Minimization, choice, validation | Notice and choices | Protect APIs, forms, devices |
| **Use/analysis** | Identify inferences and risks | Oversee use aligned with purpose | Control features, access, and reuse | Communicate relevant changes | Protect data and models |
| **Sharing** | Map recipients and data | Govern contracts/partners | Limit events, payloads, and permissions | Appropriate info about recipients | TLS, keys, IAM, logging |
| **Retention** | Know stores and copies | Issue retention policy | TTL, usage limits, and exceptions | Explain retention/criteria | Encryption, backup, access |
| **Rights fulfillment** | Retrieve relevant data | Define owners and exception handling | Access, correction, deletion, restriction per applicable law | Guidance and status updates | Verification, protected channels, and evidence |
| **End of life/deletion** | Track derived data/recipients | Oversee workflows and accountability | Deletion, suppression, handling copies | Communicate results appropriately | Protect data legitimately retained |

For example, for deletion rights: Identify-P helps locate data in DBs, logs, archives, and vendors; Govern-P defines who decides and handles exceptions; Control-P operates the deletion workflow; Communicate-P guides users and updates outcomes; Protect-P secures identities, requests, and evidence during processing.

## 12. Measuring Effectiveness and Managing Gaps

The Framework does not mandate a single universal KPI set for all organizations. Metrics should measure substantive outcomes tied to risk, for example:

| Suggested Metric | What It Should Reflect | Notes |
| --- | --- | --- |
| Percentage of data flows with identified owner/purpose | Understanding of processing activities | Verify mapping matches runtime behavior |
| Percentage of events/APIs complying with schema allowlists | Effectiveness of minimization | Check metadata auto-generated by SDKs/proxies too |
| Percentage of rights requests completed end-to-end | Ability to execute rights | Measure across vendors, backups/exceptions, and valid timeframes |
| Number of out-of-purpose sharing detections | Effectiveness of vendor and egress controls | Classify by impact level and root cause |
| Percentage of controls re-tested after changes | Durability of the baseline | Do not just count pipeline runs |
| Percentage of CAPAs verified effective | Quality of remediation | Count as closed only with evidence |
| Number of changes triggering timely privacy review | Integration of framework into product lifecycle | Verify review happens before new data is processed |

Do not use “number of Subcategories marked complete” as the sole metric. Many checklists can be completed while still missing serious impacts if scope, affected groups, or data flows were not properly identified.

## 13. Version 1.1 IPD: What to Watch as the Framework Updates

NIST announced the Version 1.1 project to update the Privacy Framework to **align with Cybersecurity Framework 2.0**, address current risk management needs, and improve usability. The 2025 Initial Public Draft includes a mapping document from Core 1.0 to Core 1.1 IPD so users can track Category/Subcategory changes.

Because 1.1 IPD is a draft, do not replace Core 1.0 as-is in an official report without explicitly stating the version. If an organization pilots draft content:

1. Clearly state **1.1 IPD**, reference date/document, and draft status.
2. Do not refer to IPD content as final requirements or legal obligations.
3. Maintain mappings between existing Profiles and 1.0 Categories/Subcategories so traceability is not lost.
4. Identify experimental parts, assumptions, and internal decisions based on the draft.
5. Check the NIST website before updating official documentation, contracts, audit criteria, or roadmaps.

Reference links:

- Version 1.1 Project Page: https://www.nist.gov/privacy-framework/new-projects/privacy-framework-version-11
- NIST CSWP 40 — Privacy Framework 1.1 Initial Public Draft: https://csrc.nist.gov/pubs/cswp/40/nist-privacy-framework-11/ipd

## 14. Common Misconceptions

| Misconception | Why It Is Incorrect | Proper Understanding |
| --- | --- | --- |
| “NIST Privacy Framework is law” | The Framework is a voluntary tool without independent legal force | Use it to manage risk; determine obligations under applicable laws |
| “Using NIST PF means being certified” | The Framework is not a standardized certification program | Adoption reports must state scope, criteria, and evidence |
| “Privacy is only data security” | Impacts can arise from collection, inference, profiling, or purpose misuse | Consider both processing activities and consequences to individuals |
| “Protect-P is the most important Function” | Technical protection does not replace identification, governance, control, and communication | Balance all five Functions based on risk |
| “Completing Current Profile means Target Profile is achieved” | The two Profiles describe different states | Compare gaps, define actions, and verify |
| “Tier 4 is always better and mandatory” | Tiers reflect management practices, not a certificate or universal goal | Choose a level suited to context and consequences |
| “Having a policy is enough to prove a Subcategory” | Policy does not prove operating effectiveness | Use configurations, sample transactions, logs, tests, and evidence |
| “Every Subcategory applies to every product” | Relevance depends on context and scope | Document applicability/non-applicability rationale and residual risk |
| “1.1 IPD is already final” | IPD is a draft; the NIST site notes the final version is pending | State status accurately and check official sources |
| “The Framework replaces DPIA/PIA” | The Framework supports governance; DPIA/PIA evaluates specific activities per context/obligations | Combine tools for their intended purposes |

## 15. Checklist for Starting NIST Privacy Framework Adoption

### Defining Scope and Governance

- [ ] Identify organizations/products/processing activities in scope.
- [ ] Document the framework version and official source documents used.
- [ ] Establish sponsor, owners, cross-functional teams, and decision-making mechanisms.
- [ ] Identify applicable laws, contracts, policies, and additional criteria.

### Understanding Data and Risk

- [ ] Maintain inventory and data flow mapping for sources, purposes, recipients, storage locations, and copies.
- [ ] Identify individual groups, needs, expectations, and vulnerable groups.
- [ ] Assess consequences of processing activities, not just security breach threats.
- [ ] Review third parties, SDKs, AI/analytics, logs, backups, retention, and data rights.

### Profiles and Implementation

- [ ] Create an evidence-based Current Profile.
- [ ] Build a prioritized Target Profile with clear rationale.
- [ ] Compare gaps and create a roadmap with owners, deadlines, resources, and tests.
- [ ] Select Tiers suited to context; do not use Tiers as certification labels.
- [ ] Embed desired outcomes into designs, contracts, processes, configurations, and testing.

### Monitoring and Improvement

- [ ] Measure effectiveness using metrics that reflect outcomes for individuals.
- [ ] Re-assess when purposes, data, SDKs/vendors, regions, models, or regulations change.
- [ ] Verify controls at runtime and at recipients, not just by reading policies.
- [ ] Track CAPAs and update Profiles after measures have operational evidence.
- [ ] Clearly record residual risks, limitations, and authorized decisions.

## 16. Key Takeaways

**The NIST Privacy Framework is a privacy risk management tool following an enterprise-level approach.** Version 1.0 organizes content into five Functions: Identify-P, Govern-P, Control-P, Communicate-P, and Protect-P; the Core provides Categories/Subcategories, Profiles represent current and target states, and Implementation Tiers describe how an organization manages risk.

Effective adoption requires starting from **processing activities and impacts on individuals**, establishing accountability, minimizing data, communicating transparently, protecting systems, and verifying with evidence. The Framework supports Privacy by Design and risk governance across the entire data lifecycle; it does not replace laws, DPIAs/PIAs, or an organization's responsibilities toward individuals whose data is processed.
