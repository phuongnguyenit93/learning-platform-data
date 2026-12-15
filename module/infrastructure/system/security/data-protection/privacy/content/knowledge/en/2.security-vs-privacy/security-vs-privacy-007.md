# How Does Privacy Risk Differ from a Security Threat?

> **Chapter:** Security and Privacy  
> **Learning Scope:** Distinguishing information security threats, security risks, and privacy risks; applying them to personal data protection across the lifecycle—from defining purpose, minimizing collection, transparency, and data subject rights to managing sharing, retention, deletion, and privacy impact assessments.

## Learning Objectives

After this lesson, learners will be able to:

1. Accurately explain the differences among **security threat**, **security risk**, and **privacy risk**, including cases where a system is not attacked yet privacy is still affected.
2. Analyze a single data flow from two perspectives: system security and impact on individuals.
3. Recognize data processing actions that can cause harm: overcollection, purpose misuse, tracking, inference, sharing, over-retention, denial of data subject rights, and unauthorized disclosure.
4. Build privacy risk scenarios, evaluate likelihood and impact severity, and select appropriate controls.
5. Combine **security threat modeling** with **Privacy by Design**, privacy impact assessments (PIA/DPIA), and data governance requirements.

## 1. A Secure System Can Still Violate Privacy

Suppose an employee attendance app requires continuous GPS location access. All data travels over encrypted connections; administrators view data only within granted permissions; nobody breaches the system. However, the app stores minute-by-minute precise location history for two years, and managers use that history to infer where employees go outside working hours.

The system may have effectively blocked many **security threats**, yet **privacy** questions remain unanswered:

- Is continuous location monitoring genuinely necessary for attendance?
- Were employees specifically informed about the monitoring purpose?
- Is after-hours tracking proportionate to the stated purpose?
- Who is authorized to view the data, what decisions can they make with it, and how long is it kept?
- Do affected individuals have a way to exercise their corresponding rights?

**Core point:** Protecting data from unauthorized access solves only part of the problem. Privacy also requires examining *whether data should be collected, used, inferred, shared, and retained in that manner*, even when operators hold valid technical permissions.

## 2. Three Frequently Confused Concepts

### 2.1. Security Threat

A **security threat** is an actor, event, or condition **capable of causing an adverse incident** to a system, information, or operations. Threats can be intentional (an attacker stealing an account, an employee abusing privileges) or unintentional (sending a file to the wrong person, misconfiguration, power outage, software bug).

A threat does not automatically cause an incident. For example, hackers attempting to steal customer info is a threat; likelihood of success still depends on vulnerabilities, exposure level, and defensive measures.

In information security analysis, distinguish:

- **Asset:** customer data, authentication system, ticketing service.
- **Threat:** session hijacking, ransomware, privilege abuse.
- **Vulnerability:** missing object-level access control, public storage bucket misconfiguration, leaked secret keys.
- **Security risk:** the likelihood and consequence of a threat exploiting a condition or vulnerability, causing adverse impact on assets and operations.

Example: the **threat** is an outsider attempting to download the customer list; the **vulnerability** is an API missing ownership authorization checks; the **risk scenario** is that an outsider can read thousands of records, causing data exposure and harm to both individuals and the organization.

### 2.2. Privacy Risk

**Privacy risk** is the likelihood that a processing activity involving data about people causes a problem or adverse impact for them, and the severity of that impact. This framing aligns with privacy risk assessment by **data processing actions**: collecting, linking, using, inferring, storing, transferring, disclosing, or deleting data.

Potential consequences include:

- Losing control and being unable to know or adjust how one's information is processed.
- Being tracked or having behaviors, relationships, locations, or personal conditions inferred beyond reasonable expectations.
- Suffering stigma, discrimination, exclusion from opportunities, or adverse decisions based on inaccurate data or unfounded inferences.
- Facing harassment, fraud, reputational damage, physical safety loss, or financial harm from exposed or misused information.
- Experiencing impact from data persisting, being shared, or being repurposed after the original purpose has ended.

Privacy risk **does not require an attacker, technical vulnerability, or unauthorized act**. A product's intended processing flow, even operating exactly as designed, can itself be the source of risk.

### 2.3. Security Risk Differs from Security Threat

The lesson title asks about *privacy risk* and *security threat*—two terms that also differ at the **conceptual level**:

- **Threat** describes *a source or situation that could cause an incident*.
- **Risk** describes *likelihood and adverse impact* within a specific context.

Thus, when evaluating side by side, the more parallel pair is **privacy risk and security risk**; meanwhile, a **security threat** is a source that can contribute to both types of risk.

For example, a data-theft attack is simultaneously:

1. Security threat: a threat actor capable of unauthorized access.
2. Security risk: the system may lose confidentiality, causing disruption or damage.
3. Privacy risk: individuals whose data is exposed may face identity theft, stalking, or harassment.

**Not every security threat entails a privacy risk:** an attack taking down a server hosting only public data with no personal info can cause major operational risk without necessarily impacting personal data. Conversely, **not every privacy risk stems from a security threat:** requiring date of birth when only sending an invoice is one example.

## 3. Comparison by Questions, Subjects, and Outcomes

| Perspective | Security Threat / Security Risk | Privacy Risk |
| --- | --- | --- |
| First question | **What could damage, disrupt, or expose systems/data?** | **How could data processing adversely affect people?** |
| Subject to protect | Assets, systems, information, service continuity | Individuals and their rights, interests, and reasonable expectations regarding info about them |
| Starting point | Assets, attack surface, actors/events, vulnerabilities | Data subjects, purposes, processing actions, context, power relationships |
| Intentional actor | May be present, but not required | Not required; authorized workflows can still cause harm |
| Risk-inducing actions | Exploiting vulnerabilities, unauthorized access, sabotage, leakage | Overcollection, purpose misuse, linkage and inference, sharing, over-retention, opacity, non-fulfillment of rights, as well as unauthorized access |
| Commonly assessed properties | Confidentiality, Integrity, Availability (CIA) and operational impact | Controllability, transparency, autonomy, fairness, purpose limitation, re-identification risk, and individual impact |
| Consequences | Data exposure, data loss, service outage, operational harm | Loss of control, unwanted surveillance, stigma, financial/emotional/physical harm, lost opportunities |
| Typical tools | Threat modeling, attack surface analysis, security testing, vulnerability management | Data mapping, purpose analysis, privacy threat modeling, PIA/DPIA, rights-fulfillment testing |
| Primary controls | Access control, authentication, encryption, patching, monitoring, recovery | Minimizing collection, limiting use/sharing, protective defaults, appropriate notice and choices, retention limits, rights execution |
| Success condition | System withstands and detects/responds to incidents within acceptable levels | Processing is necessary, proportionate, understandable, controlled, and impact on subjects is acceptable |

The three **CIA** components are vital to privacy, especially *Confidentiality*; yet CIA does not by itself answer "should we collect this data?" or "do users understand and control the processing purpose?".

### 3.1. Difference in Who Bears the Impact

A security risk report may emphasize service downtime, response costs, lost revenue, and customer obligations. Privacy risk assessment must **center the individual**: who may be affected, under what circumstances, how hard it is to avoid consequences, whether harm can be remediated, and whether vulnerable groups suffer greater impact.

Organizational impact still matters, yet calculating only reputational damage or organizational fines cannot substitute for assessing consequences to data subjects.

### 3.2. Difference in the Limits of Solutions

Suppose location data is perfectly encrypted and only authorized personnel can access it. Encryption and access control reduce unauthorized access risk. They **do not** answer why the organization must store detailed location every hour of the day. The privacy solution may need to be **not collecting continuous location**, limiting check-ins to necessary moments, shortening retention, or using a confirmation signal that does not reveal movement history.

## 4. Analyzing One Data Flow from Two Perspectives

**Problem:** A food delivery app collects location to find drivers and show delivery progress. Beyond the delivery flow, the product team wants to send location history to an analytics platform to infer customers' homes, workplaces, and commute times.

```mermaid
flowchart LR
    U[Customer] -->|Delivery address / location at checkout| APP[App]
    APP --> API[Order API]
    API --> DB[(Orders Database)]
    API -->|Necessary pickup and drop-off points| DRIVER[Dispatch System]
    API -.->|Proposed flow: location history| ANALYTICS[Analytics Platform]
    ANALYTICS -.->|Infer home / workplace| PROFILE[Behavioral Profile]
    HACKER[Threat Actor] -.->|Attempt unauthorized access| API
```

**Solid flows** serve delivery; the **dashed flow to analytics** is a proposal requiring purpose, necessity, and privacy impact assessment; the **dashed flow from the attacker** illustrates a security threat source.

| Scenario | Security Analysis | Privacy Analysis |
| --- | --- | --- |
| API has an authorization bug allowing viewing others' orders | Threat of exploiting access bug; confidentiality loss risk | Individuals whose addresses leak risk stalking, harassment, or home-presence inference |
| Analytics platform receives GPS history per approved configuration | There may be no intrusion incident or CIA breach | Risk of tracking and routine inference if unnecessary/disproportionate or beyond disclosed purpose |
| Delivery partner receives only the drop-off point during order fulfillment | APIs, accounts, and transport channels must be secured | Fields, purpose, recipients, and retention must be limited; this may be a more appropriate design |
| Order history is kept indefinitely "for later analysis" | Creates additional data surface if an incident happens | Direct risk from over-retention, repurposing, or future data combination |

In practice, both perspectives complement each other. One activity can carry **multiple risks**, each needing different controls; do not force everything under a single label.

## 5. Privacy Risks Without Any Attack

### 5.1. Overcollection

A conference ticket app requests national ID numbers, dates of birth, and home addresses when it only needs an email to send ticket codes. Servers are well secured, yet the collection flow creates future exposure risk, causes friction, and excludes people unwilling to share extra details.

**Controls:** tie each field to a specific purpose; remove unnecessary fields; use less granular data, such as asking only an age bracket if age categorization is genuinely required.

### 5.2. Secondary Use Beyond Original Purpose

Email addresses collected to send receipts are later pushed into an ad platform or shared with partners to build customer audiences without informing users or having an appropriate processing basis.

**Controls:** govern data by purpose, separate transactional and marketing flows, verify processing basis, transparency, and choices where applicable; never assume data validly collected for Purpose A can automatically be used for Purpose B.

### 5.3. Tracking, Linking, and Inference

A service collects coordinates, search history, and usage timestamps, combining sources to infer workplace, schedule, or sensitive traits. Input data may omit full names, yet joining sources can still link back to one person.

**Controls:** reduce collection precision and frequency; avoid cross-purpose identifiers; output aggregated data only where appropriate; check whether combinations enable individual inference or re-identification.

### 5.4. Misleading Choices and Lack of Transparency

A registration form has a pre-checked marketing consent box, buries policies behind multiple navigation layers, or makes opting out harder to find than accepting.

**Controls:** provide plain notices at collection time, clearly separate purposes; when relying on consent, choices must meet applicable requirements for being freely given, specific, and affirmative; provide ways to change or withdraw where appropriate.

### 5.5. Over-Retention Beyond Necessity

Completed order data remains in logs, support export files, and analytics warehouse copies years later. No intrusion has occurred, yet data can be repurposed, linked, or continuously queried long past necessity.

**Controls:** set retention limits by purpose and applicable obligation; arrange deletion or onward handling across DBs, logs, caches, analytics stores, support tools, and partners; maintain a backup lifecycle policy.

### 5.6. Inability to Exercise Data Subject Rights

Users can request account deletion, yet their email continues to be used in a marketing store lacking request synchronization. Or users request data rectification, yet automated decision reports keep using stale values.

**Controls:** inventory where data resides; design intake, verification, execution, and response workflows; separate data subject to valid retention obligations from data whose purpose has ended; verify state across every system.

### 5.7. Discrimination from Data and Inference

A customer scoring system infers financial capacity from postal codes or browsing behavior, then restricts services accordingly. Risks include unfairness, inaccuracy, or lack of explainability even when the algorithm only reads data the organization already has permission to access.

**Controls:** examine inference necessity, accuracy, subgroup impact, bias testing, explainability mechanisms, and human review of decisions where appropriate.

## 6. When a Security Threat Turns into a Privacy Risk

An information security incident becomes a privacy risk when it affects information or interests relating to people. That connection can unfold across several steps:

```mermaid
flowchart TD
    A[Security threat: attacker steals login session] --> B[Condition: API lacks per-profile authorization check]
    B --> C[Incident: addresses and order histories read]
    C --> D[Security impact: loss of data confidentiality]
    C --> E[Privacy impact: customer home locations and habits exposed]
    E --> F[Potential harm: harassment, impersonation, safety loss]
    D --> G[Security controls: MFA, access control, monitoring]
    E --> H[Privacy controls: store less data, limit granularity, retention limits, rights handling]
```

In this example, MFA and access control lower incident likelihood; data minimization and shorter retention shrink what can be exposed while limiting privacy harm if an incident occurs.

**Terminology note:** Discovering a vulnerability does not mean an incident occurred; and an incident does not prove every individual suffered actual harm. Assessments must clearly describe what happened, which data was affected, who was affected, likelihood of harm, and degree of uncertainty.

## 7. Assessing Under Two Complementary Models

### 7.1. Threat Modeling for Information Security

Teams can follow this sequence:

1. **Identify critical assets**, trust boundaries, and data entry/exit points.
2. **Diagram architecture/flows:** clients, APIs, databases, queues, external services.
3. **Enumerate threats:** spoofing, tampering, repudiation, information disclosure, denial of service, and elevation of privilege. These are **STRIDE** prompt categories, not a complete list of privacy risks.
4. **Find weaknesses and exploit paths**, assessing likelihood and impact.
5. **Select controls** such as authentication, authorization, separation of duties, encryption, rate limiting, appropriate logging, and testing.
6. **Verify residual risk** with accountable owners and update when architecture changes.

This model catches questions like "Who can access customer addresses unauthorizedly via the API?" well. However, it can miss "Why is the analytics team allowed to collect every customer's exact address?"

### 7.2. Privacy Risk Modeling by Data Processing Actions

Privacy assessment starts from **people and the context of data use**:

1. **Who is affected?** Customers, employees, children, indirectly related people, or groups in asymmetric power relationships?
2. **What data exists?** Directly entered data, technical identifiers, observed data, inferred info, partner-joined data?
3. **What actions are performed?** Collection, profiling, classification, reuse, disclosure, transfer, retention, modification, or deletion?
4. **What are the purpose and context?** Can users reasonably anticipate it? Is there an appropriate processing basis? Is there a less intrusive option?
5. **Why could the action become problematic?** Lack of transparency, purpose creep, inaccurate data, sensitive inference, overly broad sharing?
6. **Who is harmed, and under what conditions?** Type of impact, likelihood, severity, and difficulty of remediation?
7. **How to reduce risk?** Eliminate unnecessary activities, reduce fields, lower granularity, limit retention/sharing, increase user control, and fulfill rights.

Methods such as **LINDDUN** help prompt and categorize privacy threats; **PIA/DPIA** help organizations assess impact systematically. They can pair with security threat modeling, but must explicitly add **processing purpose, subject control, and human impact**.

### 7.3. Side-by-Side Work Table

| Step | Security Questions | Privacy Questions | Evidence to Prepare |
| --- | --- | --- | --- |
| Initiation | What are the critical systems and assets? | What is the purpose, who is affected? | Feature description, user groups, processing purposes |
| Flow mapping | Which trust boundaries does data cross? | Who collects, uses, infers, shares, and retains? | Data flow map including SDKs, logs, caches, and vendors |
| Issue identification | Who/what can exploit weaknesses? | Which actions could exceed expectations or cause harm even when authorized? | Threat scenarios and problematic data actions |
| Assessment | Likelihood and impact on systems? | Likelihood and severity of impact on individuals? | Risk record with rationale and uncertainties |
| Treatment | How to block, detect, respond, and recover? | Can we avoid collecting, reduce use/sharing, shorten retention, fulfill rights? | Design decisions, controls, accountable owners |
| Verification | Pentests, permission checks, monitoring, drills? | Notice, choice, retention, deletion, and rights-request tests? | Test results and execution evidence |

## 8. Estimating Privacy Risk Levels and Prioritizing Treatment

A sound risk statement needs **condition → processing action → affected individuals → expected consequence → controls → residual risk**. Avoid writing only "high privacy risk" without explaining *why*.

### 8.1. Likelihood and Impact

No single formula fits every organization. If a simple categorization is needed for discussion, teams can use a **1–5** scale on two dimensions:

| Score | Likelihood of Problematic Action | Severity of Impact on Subjects |
| --- | --- | --- |
| 1 | Very unlikely given current design and evidence | Minor, short-term, easily remediable impact |
| 2 | Unlikely under typical operating conditions | Limited inconvenience, relatively easy to remediate |
| 3 | Realistic conditions exist making it plausible | Significant impact on control, interests, or daily life |
| 4 | Highly likely across many usage scenarios | Severe, widespread, or hard-to-reverse impact |
| 5 | Almost certain to occur if design remains unchanged | Very severe, prolonged, or irreversible impact |

This is an **illustrative scale for discussion**, not a legal standard or universal scoring metric. A priority matrix can be built from both dimensions, yet arithmetic multiplication must not obscure context. Overcollection can affect **every user**, giving it a very high probability even if the system has never suffered a single data breach.

Impact evaluation must consider:

- Information category: identifiers, behavior, location, sensitive inferences, or data about vulnerable individuals.
- Precision, linkability, sharing breadth, and number of affected people.
- Power relationships and users' practical ability to refuse or leave the service.
- Ability to correct errors, withdraw data, stop usage, and remediate consequences.
- Direct or indirect, immediate or long-term harm.

**Legal compliance risk** is related to, yet not identical to, privacy risk: an activity can violate processing duties even without proven actual harm; conversely, an activity with a lawful basis can still raise concerns requiring impact reduction for individuals.

### 8.2. Sample Risk Register

| Scenario | Source / Condition | Impact on Individuals | Priority Control | Verification Evidence |
| --- | --- | --- | --- | --- |
| Continuous GPS collection to calculate delivery fees | Design decision, no attacker needed | Infers daily routines, sensitive locations | Collect location at point of need; reduce precision and retention | Live request flows, SDK configs, retention policy |
| Customer list exposed via API | Authorization bug and exploiter | Contact info exposed, phishing risk | Object-level authorization checks, proper logging, testing; reduce exported fields | Cross-account access tests, logs, schema checks |
| Partner keeps using email for advertising | Out-of-purpose sharing or weak controls | Loss of control, unwanted contact | Limit purpose and fields, vendor controls, rights execution | Agreements and integration configs, opt-out test |
| Deleted-account profiles retained in analytics store | Unsynchronized data lifecycle across systems | Data continues to be used or linked | Data-flow inventory, retention limits, and deletion across all stores | Run sample request, verify state in each store |
| Wrong decision from faulty data | Stale data or inaccurate inference | Unfairly denied benefits/services | Data correction flow, inference and decision review | Test faulty-data cases and appeals journey |

## 9. Selecting Controls: Security and Privacy Reinforce Each Other

| Control | How It Reduces Security Risk | How It Reduces Privacy Risk |
| --- | --- | --- |
| Authorization and object-level access control | Blocks unauthorized access | Limits who and which purposes can view personal info |
| Encryption in transit/at rest | Limits eavesdropping on channels/stores | Reduces certain disclosure risks; does **not** replace purpose limitation |
| Data minimization | Shrinks data stealable in an incident | Directly prevents unnecessary collection and profiling |
| Precision reduction and aggregation | Lowers value of exposed data | Limits out-of-purpose behavioral/individual inference |
| Retention limits and deletion | Reduces data sitting in the attack surface | Reduces prolonged processing, sharing, and reuse |
| Transparent notice, appropriate choices | Little direct impact on technical flaws | Helps subjects understand and control processing per rules |
| Data subject rights mechanisms | May require verification and access control | Supports access, correction, deletion, objection, consent withdrawal where applicable |
| Contracts and recipient governance | Limits third-party and supply-chain risks | Caps purposes, fields, retention duration, and onward sharing |
| Appropriate auditing and logging | Detects abuse, aids investigation | Provides accountability evidence, though **logs must also be minimized** |

Never assume adding one security tool resolves all privacy risks. If the root cause is **unnecessary collection or processing**, the strongest solution is usually eliminating that action or delivering the feature with less personal data.

### Technical Example: Protecting an Analytics API by Reducing Input Data

Suppose the sole goal is counting completed orders by city. An analytics call sending email, delivery address, and exact coordinates exceeds that need, even when encrypted over TLS.

**Preferred approach:** build a field-restricted event validated at emission:

```ts
type OrderCompletedAnalytics = {
  event: "order_completed";
  cityCode: string;
  completedDay: string;  // YYYY-MM-DD
};

function buildAnalyticsEvent(order: {
  deliveryCityCode: string;
  completedAt: Date;
  email: string;
  deliveryAddress: string;
  latitude: number;
  longitude: number;
}): OrderCompletedAnalytics {
  return {
    event: "order_completed",
    cityCode: order.deliveryCityCode,
    completedDay: order.completedAt.toISOString().slice(0, 10),
  };
}
```

The example illustrates **field allowlisting**; it passes no email, address, or coordinates to the analytics event. In production, city code, timestamps, and aggregates still require evaluation for small datasets, linkage potential, retention limits, and access permissions. Avoid logging the entire `order` object "for debugging."

## 10. Embedding Privacy Risk Across the Full Data Lifecycle

Privacy risk can arise without any security incident. A control solely at the API layer misses risks in other stages:

| Stage | Privacy Risk Questions | Example Measures |
| --- | --- | --- |
| **Define purpose** | Is there a specific purpose, appropriate basis, and genuine need? | Remove "might use later" fields; clearly separate independent purposes |
| **Collection** | Is data overly granular, continuous, or collected silently? | Privacy by default, field limits, and timely permission prompts |
| **Use** | Is data reused, linked, or inferred beyond expected scope? | Purpose separation, query restrictions, proportionality assessment |
| **Transparency and rights** | Do users understand and control relevant actions? | Contextual notices, rights intake channel, response workflow |
| **Sharing** | What do partners receive, do with it, and pass onward? | Partner reviews, contracts, field limits, SDK configurations |
| **Retention** | Is data still needed for a valid purpose or retention duty? | Owned retention limits, periodic deletion, governed exception processes |
| **Deletion / Termination** | Do copies remain in logs, caches, backups, analytics, or partners? | Data flow diagrams, synchronized deletion workflows, evidence checks |

Example: deleting an email from the transactional database while leaving it in a marketing queue leaves privacy unresolved. When a valid reason exists to keep partial data, restrict scope, purpose, duration, and access precisely rather than continuing unrestricted use.

## 11. Integrating PIA/DPIA into Development

**PIA (Privacy Impact Assessment)** is a systematic way to evaluate a processing activity's impact on privacy. **DPIA (Data Protection Impact Assessment)** is commonly used in data protection frameworks requiring specific impact assessments. Obligations, applicability criteria, and detailed procedures depend on law and context; this lesson focuses on engineering and governance thinking.

Times for early assessment include:

- Continuous location collection, highly sensitive data, or large-scale behavioral tracking.
- Profiling, linking multiple data sources, or deploying inference models that can significantly affect individuals.
- Adding data recipients, changing processing countries/regions, or introducing new tracking SDKs.
- Expanding purposes, extending retention, or changing how subject rights are executed.

### Coordinated Security and Privacy Workflow

1. **Describe purpose and map data:** identify affected people, fields, systems, and recipients; include logs, backups, and SDKs.
2. **Run security threat modeling:** review trust boundaries, attacks, unauthorized access, disruption potential, and existing controls.
3. **Run privacy assessment:** review each processing action, basis, necessity/proportionality, transparency, subject rights, and potential harms.
4. **Select measures:** first ask if the flow can be removed, minimized, or altered; then add security and operational controls.
5. **Assess residual risk:** document accountable owners, rationale for acceptance, or mandatory pre-launch fixes.
6. **Test and monitor:** test technical controls, privacy UIs, deletion flows, partners, and live network traffic; update when features change.

A good report does not merely state "encrypted" or "notified." It must show **why the data activity is necessary**, how users are impacted, how risk was reduced, and which risks remain to manage.

## 12. Quick Triage Rule for New Situations

```mermaid
flowchart TD
    START[Issue detected involving system or data] --> Q1{Risk of exposing, altering, losing, or disrupting assets?}
    Q1 -->|Yes| SEC[Assess security threat and security risk]
    Q1 -->|None seen| Q2{Data processing involving people?}
    SEC --> Q2
    Q2 -->|Yes| PRIV[Assess privacy risk: purpose, actions, consequences for individuals]
    Q2 -->|No| OTHER[Consider operational or other risk types]
    PRIV --> DECIDE[Minimize data, limit purpose, control access, rights, retention/deletion]
    SEC --> DECIDE
```

This is a **triage rule**, not a substitute for investigation, specialist evaluation, or legal obligations. Many incidents involve both branches. Asking "who has access?" belongs to both security and privacy; privacy goes a step further: "should that authorized person use the data for this purpose?".

## 13. Self-Assessment Scenario Exercises

Try identifying whether each scenario is a security threat, security risk, privacy risk, or potentially both:

| Scenario | Identification | Why? |
| --- | --- | --- |
| 1. Hacker tries guessing admin passwords without logging in | **Security threat**; assess **security risk** | Potential harmful actor exists; insufficient info to conclude data exposure or impact on individuals |
| 2. App collects precise location history 24/7 though it only calculates delivery distance once | **Privacy risk** | Overcollection by design can enable tracking and inference; no attacker needed |
| 3. API lacking authorization checks exposes others' names, addresses, and orders | **Security risk and privacy risk** | Both an information protection failure and direct risk of harm to individuals |
| 4. Server hosting public content with no personal data suffers a DDoS attack | **Security threat/risk**; privacy risk unproven | Affects availability, while the given context describes no privacy consequences |
| 5. Marketing team has valid permissions yet uses transactional emails for ad targeting beyond defined purpose | **Privacy risk** | Technical access permission does not mean data may be used for every purpose |
| 6. User requests profile deletion; primary record is deleted yet data remains in long-term analytics store | **Privacy risk** | Lack of cross-system lifecycle governance and rights execution |
| 7. Employee accidentally sends a customer list to the wrong partner | **Security incident and potential privacy risk** | Out-of-scope disclosure occurred; harm depends on data types, recipient, and onward handling |

### Applied Question

**Problem:** A school deploys a camera-based attendance system. Image data is encrypted and accessible only to administrators. The vendor proposes storing all images for five years to "develop future AI features."

Present: (a) two security threats to check, (b) at least three privacy risks even without an attack, (c) three design changes that could reduce impact, and (d) evidence to gather before deployment.

**Answer hints:**

- **Security:** attacker compromises an admin account to view images; storage misconfiguration causes a leak. Check authentication, role-based access control, monitoring, and configuration testing.
- **Privacy:** continuous image capture beyond necessity; reusing images for an undefined AI purpose; excessive retention; risk of identifying and tracking children/staff; difficulty executing deletion or processing restrictions.
- **Mitigation:** consider less intrusive attendance methods (badge or in-class check-in); if cameras are truly needed, process minimal info and delete images promptly per appropriate policy; never default to using images for AI training—assess purpose and basis separately beforehand.
- **Evidence:** purpose statement, data flow map, necessity/proportionality check, impact assessment per affected group, retention/deletion policy, rights-fulfillment plan, vendor contracts/configs, and security test results.

## 14. Checklist for Engineers and Decision-Makers

- [ ] Clearly distinguish **threat** (source/event capable of causing harm) and **risk** (likelihood, impact severity, and context).
- [ ] Security threat modeling covered assets, weaknesses, attackers/incidents, and CIA controls.
- [ ] Privacy risk modeling covered affected individuals, purposes, data, processing actions, consequences, and genuine need.
- [ ] Unnecessary or overly granular data has been removed or reduced to a sufficient level.
- [ ] Checked notices, processing basis, usage limits, and meaningful choices where applicable.
- [ ] Examined inferences, data linkage, classification, and data-driven decisions, not only unauthorized access.
- [ ] Controlled flows to vendors and secondary systems, including logs, SDKs, caches, analytics, and backups.
- [ ] Purpose-tied retention limits and appropriate deletion/exception mechanisms exist; subject rights can be executed.
- [ ] Risks to individuals are described separately from financial or operational impact on the organization.
- [ ] Decided whether a PIA/DPIA, supplemental controls, or procedures matching legal context are required.
- [ ] Technical testing **and** privacy-journey testing have provided evidence for the design.

## 15. Things to Remember

1. **Security threat** is a source or situation capable of causing a security incident; **security risk** is the likelihood and information security consequence in a specific context.
2. **Privacy risk** is the likelihood and severity of adverse impact from data processing activities on people. It can occur **even when the system works as designed, is not attacked, and leaks no data**.
3. Both analyses complement one another: an attack can harm both systems and individuals, yet questions of purpose, minimization, transparency, retention, sharing, and subject rights cannot be solved solely with encryption and firewalls.
4. **Privacy by Design** requires assessing risk from purpose definition, choosing less intrusive approaches, and verifying execution across the entire data lifecycle.

> **Foundational design question:** "Is this data protected against unauthorized access?" is necessary. "Do we genuinely need to process this data this way, and what could happen to the people involved?" completes the privacy picture.
