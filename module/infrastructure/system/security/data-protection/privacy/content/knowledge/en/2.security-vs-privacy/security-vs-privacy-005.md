# How System Design Impacts Individuals

> **Chapter:** Security and Privacy  
> **Scope:** SECURITY_DATA_PROTECTION_PRIVACY — examining how software design decisions affect people across the entire personal data lifecycle: purpose definition, collection minimization, transparency, sharing, retention, deletion, and privacy impact assessments.

## Learning Objectives

After this lesson, learners will be able to:

1. Explain why a choice of architecture, data model, algorithm, or interface can affect an individual's privacy, autonomy, and opportunities.
2. Distinguish **a technically secure system** from **a system that processes data responsibly**, and identify privacy risks even when there is no attack or leak.
3. Read a data flow to spot collection, identity-linkage, inference, access, sharing, retention, and deletion points that can cause adverse impact.
4. Propose concrete changes aligned with **Privacy by Design** and **Privacy by Default**, while understanding the limits of each measure.
5. Conduct a preliminary privacy impact analysis based on user context, severity of impact, likelihood, and residual risk.

## 1. What Impact Can a Seemingly Reasonable Design Have?

An online learning platform wants to help academic advisors identify learners at risk of dropping out early. The development team logs login timestamps, every lesson read, screen open durations, incorrect answers, and login locations. The system then generates a **"high risk"** label on the instructor's admin page.

The system may be protected with HTTPS, database encryption, multi-factor authentication, and valid access controls. Still, learners can experience impacts:

- Someone who opens a lesson to read offline is rated as low-engagement because they leave no online events.
- An instructor sees the "high risk" label without knowing how the model inferred it, lowering expectations of the learner's ability.
- Learners do not know which signals the system tracks, and have no way to correct inaccurate data or request a review of the conclusion.
- Location data and activity schedules are stored longer than the academic support need and may later be used for other purposes.

No attacker is required for these consequences to occur. They emerge from **design decisions**: which signals to collect, at what granularity, how data is turned into labels, to whom labels are shown, and which decisions rely on those labels.

**Central question of this lesson:** how will a seemingly small change in the system alter a person's life, choices, or how others treat them?

## 2. Technical Design Always Has Human Consequences

Engineers typically describe a system using tables, events, APIs, roles, and infrastructure. Users experience the system through concrete realities: what they must provide, who knows what about them, whether an outcome is fair, and whether they can fix errors.

A new data field is not merely a column in a database. It can increase identifiability or inference capability about a person. A new dashboard is not merely a UI; it decides who can observe and evaluate others. A default retention period is not merely a config value; it decides how long past data continues to exist.

### 2.1. Security and Privacy Address Related Yet Different Questions

| Perspective | Design Question | Example |
| --- | --- | --- |
| **Information security (security)** | Can anyone access, alter, steal, or destroy data without authorization? | Staff outside the support team cannot open learner profiles. |
| **Privacy** | Is the collection and use of data necessary, appropriate, transparent, and respectful of individuals? | Does a support agent need to see the learner's entire interaction history to resolve a billing error? |
| **Personal data protection** | How does the organization govern purposes, processing bases, rights, recipients, retention periods, and end of processing? | Policies and workflows exist to execute rectification/deletion requests across related systems. |

**Security is an important prerequisite for protecting privacy, but it is not enough.** A system can tightly protect a data store that the organization should never have collected in the first place. Conversely, a collection process with a clear purpose can still cause harm when access controls are weak.

### 2.2. Six Mechanisms Through Which Design Affects Individuals

| Mechanism | Technical Change | Potential Impact |
| --- | --- | --- |
| **Observation** | Logging more events, timestamps, and behaviors | Users are tracked beyond expectations, feeling unable to learn or explore privately. |
| **Linkage** | Connecting data across accounts, devices, partners, or sessions | Fragmented details merge into a comprehensive profile of a person. |
| **Inference** | Generating labels, scores, or predictions from data | Users may be misunderstood, categorized, or treated differently. |
| **Exposure** | Expanding APIs, dashboards, viewing rights, or sharing scope | Information about them reaches people who have no need to know, including internal users with valid accounts. |
| **Persistence / Prolongation** | Keeping data and copies longer than needed | Cumulative risk; old information may be used in new contexts. |
| **Limiting choice** | Setting confusing defaults, notices, or controls | Individuals struggle to understand, opt out of, adjust, or request handling of their data. |

These mechanisms can interact: a highly detailed behavioral log linked to identity and stored for years has an entirely different impact from aggregated metrics kept for a few days.

## 3. Real-World Impact: Who Is Affected and How?

Privacy should not be evaluated solely by asking "did information leak?". Direct, indirect, and cumulative consequences as well as people's ability to seek redress must also be considered.

| Impact Category | Practical Manifestation | Example on a Learning Platform |
| --- | --- | --- |
| **Loss of autonomy** | Not knowing or being unable to influence how data about oneself is used | Learning history is automatically used for advertising without appropriate explanation. |
| **Reputational or relational harm** | Out-of-context information is misinterpreted or spread | A manager sees a "low effort" label based on lesson open duration. |
| **Adverse treatment** | Inaccurate scoring or inference leads to unequal opportunities | An algorithm suggests excluding a learner from a support program due to missing data. |
| **Financial and safety risks** | Exposure of location, identifiers, contacts, or sensitive info | Location records and habits are accessed and misused. |
| **Remediation burden** | Difficulty accessing, correcting, porting, or deleting information | A learner must contact multiple departments to fix an erroneously recorded result. |
| **Long-term impact** | Profiles persist and follow individuals across contexts | Evaluation data from an old course feeds into later hiring decisions. |

**Impact depends on context.** Online timestamps may be low-sensitivity operational data in a trial lesson, yet reveal daily routines when aggregated over months. A risk label shown privately to a learner differs from one exposed to teachers, administrators, or recruiting partners.

Assessments must also consider people who do not directly use the feature. For example, a contact list uploaded by a learner may contain data about people who never registered on the system. Vulnerable groups or people dependent on a service may suffer harsher consequences because they have less ability to refuse or appeal.

## 4. Reading a Data Flow as an Impact Journey

When a feature is designed, follow the data from when the need arises until processing ends.

~~~~mermaid
flowchart LR
    A[Learner] --> B[App and SDK]
    B --> C[(Account and Progress)]
    B --> D[(Logs and Events)]
    C --> E[Support Features]
    D --> F[Analytics / Models]
    F --> G[Scorecards and Recommendations]
    G --> H[Instructor / Advisor]
    D --> I[Analytics Vendor]
    C --> J[Delete / Restrict / Retain by Basis]
    D --> J
    I -. Contractual obligations and end of processing .-> J
~~~~

The diagram shows points where questions must be asked, not a mandatory architecture. In real deployments, there may also be CDNs, caches, error observability tools, support tools, backups, manual exports, and subprocessors.

At every arrow, clarify:

1. **Source and data type:** who generates it, is it raw or inferred, and can it identify a person?
2. **Purpose and necessity:** which processing activity genuinely needs this data; can volume or granularity be reduced?
3. **Recipients and access permissions:** which individuals, teams, services, or partners view, modify, or combine the data?
4. **Context and expectations:** can affected individuals know and reasonably expect this activity? Are there corresponding choices or rights mechanisms?
5. **Duration and end state:** how will data, copies, logs, derived data, and inferred results be handled once the need ends?
6. **Consequences of errors:** how will wrong data, wrong models, misconfigurations, or purpose drift affect people?

A technical diagram is useful when it turns "a data processing system" into decisions with clear owners and verifiable checks.

## 5. High-Impact Design Decisions

### 5.1. Collection and Data Modeling: Which Fields Are Truly Needed?

**Scenario:** a study-schedule personalization feature asks for full date of birth, home address, and GPS coordinates. Yet the algorithm actually only needs the time zone and time slots when the learner wants reminders.

Reasonable changes:

- Let learners choose their time zone or study windows if that satisfies the purpose.
- Do not make fields mandatory when they are unnecessary to generate the schedule.
- Separate data needed for essential operations from supplemental data for optional features.
- Do not reuse a single persistent ID across all systems if cross-linking is unnecessary.
- Clearly distinguish which fields are inferred, user-provided, or used only ephemerally.

Minimizing collection also reduces downstream costs for access control, encryption, third-party oversight, and fulfilling deletion requests. However, **fewer fields do not automatically mean anonymity**: device IDs, events, and timestamps can still be combined for indirect identification.

### 5.2. Events, Logs, and Telemetry: Observing the System or Observing People?

Logs help detect bugs, fraud, and incidents. Yet putting full query strings, form contents, authentication tokens, or user details into logs can turn operational tooling into a hard-to-govern personal data store.

**Initial event example:**

~~~~json
{
  "event": "lesson_view",
  "user_email": "learner@example.test",
  "full_url": "/learn/topic?search=sensitive-term",
  "precise_location": "lat,long",
  "timestamp": "exact-timestamp"
}
~~~~

**Variant tailored to measuring content usage:**

~~~~json
{
  "event": "lesson_view",
  "lesson_id": "lesson-005",
  "view_count": 1,
  "day_bucket": "YYYY-MM-DD"
}
~~~~

The second variant illustrates only **reducing payload detail**. It does not prove the data is no longer identifiable, since SDKs, IP addresses, cookies, transport channels, collectors, or linkage keys in other systems may still carry identifiers. The entire context must be assessed, not just JSON emitted from the browser.

Helpful practices:

- Identify the metrics genuinely needed, then design events at a level just sufficient to measure them.
- Filter sensitive data at the source; avoid copying form contents or secrets into logs.
- Separate essential security logs from product-performance telemetry, with distinct access permissions and retention limits.
- Establish a workflow for accessing logs during incident handling, avoiding quietly using operational logs to analyze staff or unrelated behaviors.
- Verify whether error-tracking tools, SDKs, analytics, or notifications automatically attach additional fields.

### 5.3. Access Permissions and Admin UIs: "Permitted to View" Is Not Enough

Role-based access control (RBAC) restricts roles, yet a broad role can still enable excessive observation. For instance, a support agent only needs payment status to resolve an invoice, yet a unified profile page displays quiz scores, login schedules, and counseling notes.

Design can be improved via:

- **Task-scoped limits:** UIs and APIs return only fields relevant to the action being performed.
- **Record-scoped limits:** admin accounts access only the cohort of users they are responsible for.
- **Justified privileged access:** special tasks receive scoped, time-bound access with audit logging.
- **Separation of duties:** system operators do not by default have permission to read learners' content details.
- **Export controls:** CSV downloads, bulk search, and internal APIs must have commensurate controls.

Audit logging is necessary in many cases, yet audit logs themselves can contain personal data. Logs must be minimized and protected according to operational purpose, avoiding turning access auditing into unbounded surveillance.

### 5.4. Defaults and Choice Interfaces: The Behavioral Architecture of a Product

Users commonly accept default options. Consequently, a pre-checked box, vague notice, or hard-to-find tracking opt-out can drastically alter actual data sharing in practice.

| UI Decision | Potential Impact | Responsible Design |
| --- | --- | --- |
| Public learning profile by default | Others see progress beyond expectations | Restrict sharing by default; explain clearly before making public. |
| Bundling "course enrollment" with marketing consent | Learners struggle to distinguish essential and optional purposes | Separate purposes; present conditions and choices suited to the processing basis. |
| Notice buried only in long, dense text | Users cannot grasp the extent of tracking | Provide concise explanation at collection time, with easily accessible details. |
| Enabling a feature in one step, disabling across many screens | Users struggle to change their choice | Place controls in an easy-to-find spot with clear labels and outcome feedback. |
| No way to correct inaccurate inferred data | Evaluation labels persist despite wrong input data | Provide channels to report errors, rectify, or request review under applicable conditions. |

**Privacy by Default** aims for initial settings whose processing scope is strictly what is necessary for the feature. It does not mean every setting must be turned off in every service; essential operations, processing bases, and reasonable contextual expectations must be established.

### 5.5. Data Sharing, SDKs, and Third Parties: Expanding the Impact Surface

Integrating an analytics library can introduce hidden data flows not visible on screen: device IDs, IP addresses, event histories, browser data, and cross-app linkage IDs. A vendor holding a security certification does not by itself decide whether that sharing is necessary and compatible with the purpose.

Before connecting, clarify:

1. **Purpose:** what service does the recipient process the data to deliver?
2. **Scope:** which fields, events, and identifiers are actually transmitted, including auto-captured fields?
3. **Downstream use rights:** can the recipient use data for ads, profiling, or model training for its own purposes?
4. **Onward transfers:** do subprocessors or other services also gain access?
5. **Security and retention:** how is data protected, how long is it kept, and how is it deleted or returned?
6. **Accountability:** who handles data subject requests, incidents, and vendor changes?

Where appropriate, use aggregated data, scoped tokens, server-side filtering, or self-host certain functions. Whichever approach is chosen, verify actual flows, including identifiers automatically generated by browsers and SDKs.

### 5.6. Analytics, Inference, and Automation: Data Becomes Decisions

Raw data often carries bias. Lesson open time does not equal focused study time; completion speed does not fully reflect competence; access history on a shared device may not belong to one person.

A scoring or classification system can amplify bias when it:

- Uses data poorly representative of a user group.
- Fails to distinguish correlation from causation.
- Displays predictive output as an established fact.
- Lets administrators use a label to deny opportunities without further evaluation.
- Retains the label after underlying input data has been corrected.

Mitigations can include limiting inference purposes, evaluating accuracy and group-level impact, displaying appropriate uncertainty, keeping controlled lineage of data sources and model versions, allowing data correction, and providing human review when decisions have significant effects.

**A model does not need to leak data to cause harm.** An inaccurate conclusion viewed only by authorized personnel can still produce unfairness.

### 5.7. Retention, Deletion, and Backups: System Behavior After Users Leave

Data often exists in many places: primary databases, caches, queues, object storage, exported reports, search indexes, logs, snapshots, backups, test environments, and partner systems.

An "account deletion" button that deletes only the primary record can cause:

- Data to keep appearing in internal reports or search tools.
- Accounts to be accidentally restored from sync replicas or backups.
- Vendors to keep copies beyond the ended purpose.
- Inferred data tied to an old ID to still affect the same person if they re-register.

Designing the retention and end-of-processing lifecycle should specify:

| Component | Design Question |
| --- | --- |
| Raw data | Stored for what duration or criteria, under which purpose and obligation? |
| Inferred results | Must they be deleted/adjusted when source data is wrong or purpose ends? |
| Caches and indexes | Can deletion propagate, and what latency is acceptable? |
| Backups | Are there lifecycle policies, access limits, and ways to avoid restoring deleted data? |
| Vendors | Are there obligations and verification mechanisms for deletion or return? |
| Request records | What proof of handling must be kept, and for how long, for accountability? |

Do not promise "absolute instant deletion across every copy" if infrastructure cannot guarantee it. Design, document, and explain realistic limits while addressing applicable retention obligations and lawful exceptions.

## 6. Privacy by Design Turns Privacy Requirements into Technical Decisions

**Privacy by Design** requires considering privacy from problem definition, architecture selection, API design, UI development, and operations through system retirement.

The measures below address different risks:

| Measure | What It Helps Reduce | Limits to Understand |
| --- | --- | --- |
| Minimal collection | Data profiles beyond need and surface area to protect | Indirectly identifying data must also be assessed. |
| Aggregation or reduced resolution | Detailed behavioral observability | Overly small groups can still reveal information. |
| Pseudonymization | Direct identity linkage in certain stages | If lookup keys exist or re-identification is possible, personal data risks remain. |
| Encryption | Eavesdropping risk at rest or in transit | Does not answer whether collection/use fits the purpose. |
| Least-privilege access control | Number of people and services able to view data | Broad permissions within a role can still exceed need. |
| Retention limits and deletion | Accumulation of risk over time | Must account for backups, secondary systems, and retention exceptions. |
| Clear notice, usable choices | User surprise and loss of agency | Does not replace assessing processing basis or necessity. |
| Impact assessment and post-change checks | Risks missed in design, deployment, and operations | No template replaces inspecting actual live data flows. |

### 6.1. An Immediately Actionable Design Workflow

1. **Describe the need in user terms:** what functionality do users genuinely need, and in what situation?
2. **Specify necessary data:** justify each field, level of detail, recipient, and required retention.
3. **Identify affected people:** not only logged-in accounts, but also people mentioned or inferred.
4. **Sketch the data flow:** systems, APIs, logs, SDKs, partners, copies, inferred data, and deletion points.
5. **Assess human risks:** purpose misuse, excessive observation, wrong inference, exposure, discrimination, and remediation difficulty.
6. **Select technical and organizational controls:** data reduction, access control, notices, rights, retention, testing, and accountability.
7. **Verify before launch:** compare live data flows against design docs, test rectification/deletion requests, and check access permissions.
8. **Re-review on change:** new purposes, new SDKs, new models, new partners, or new user scopes can alter risk.

## 7. People-Centered Privacy Impact Analysis

A Privacy Impact Assessment (PIA) or, where legally required, a Data Protection Impact Assessment (DPIA) helps teams spot consequences before launch and choose mitigations. Documentation obligations, mandatory criteria, and specific procedures depend on applicable rules.

A preliminary analysis template should include:

| Field to Clarify | Example Answer: "Dropout Risk" Scorecard |
| --- | --- |
| Purpose | Help advisors proactively reach out to learners needing support. |
| Input data | Lesson progress, support opt-in choice, interaction signals at a reviewed level. |
| Affected individuals | Learners, especially users with unstable networks or study habits generating fewer events. |
| Harm scenario | Mislabeling, overly broad sharing, adverse treatment by recipients, inability to correct info. |
| Impact severity | Potentially high if labels influence decisions on scholarships, courses, or learning opportunities. |
| Likelihood | Depends on data quality, model bias, access permissions, and actual usage. |
| Mitigations | Minimal data, restricted viewers, displaying purpose and uncertainty, correction channel, subgroup testing. |
| Residual risk | Wrong predictions and bias may still occur; requires monitoring, use-case limits, and acceptance thresholds. |
| Owner and review schedule | Product owner with engineering, security/privacy, and academic decision-making owners. |

Do not merely multiply "probability × impact" and treat a scorecard table as sufficient. Impact can be hard to quantify directly and varies across groups; describe **who may be harmed, by what mechanism, how remediation works, and which controls actually operate**.

### 7.1. Distinguishing Security Flaws, Privacy Flaws, and Overlapping Issues

| Scenario | Assessment |
| --- | --- |
| Outsider steals learner profiles due to missing API access controls | Security incident that can directly cause privacy harm. |
| Analytics team has valid access but uses learning history to evaluate mental health outside stated purpose | Privacy issue despite no unauthorized access. |
| App forces users to declare precise location to read text-based lessons | Necessity and collection-minimization issue. |
| Weak data encryption, with no exploitation observed yet | Security risk requiring remediation; may also elevate privacy risk. |
| Learners cannot request correction of wrong labels because the API is read-only | Lack of rights fulfillment and inability to remediate design impact. |

## 8. Case Study: Redesigning a "Learning Alert" Feature

### 8.1. Initial Requirement

The development team receives a request: "Display a list of low-engagement learners so instructors can reach out with support." The initial proposal collects all page views, IPs, locations, page-open durations, search queries, and typing states; predicts "dropout risk"; displays scores on a dashboard to every instructor in the institution; and keeps data indefinitely to "optimize the model."

Issues to analyze:

- **Unbounded purpose:** the support goal does not justify needing location, search queries, or indefinite retention.
- **Signal quality:** browser inactivity does not necessarily mean not studying; scores can be inaccurate.
- **Power asymmetry:** learners are evaluated without knowing the basis or having a way to respond.
- **Expanded viewer scope:** instructors not assigned to the learner can also view evaluative information.
- **Secondary use risk:** data and labels could be used for discipline or selection outside the support purpose.

### 8.2. Turning the Requirement into Responsible Design

| Decision | Initial Option | Revised Option |
| --- | --- | --- |
| Metrics | Collect all events and location | Prioritize progress and signals necessary for support; validate each signal's value. |
| Output | "High risk" label shown as fact | Show "may need support" indicator with explanation and usage limits. |
| Viewers | All instructors in the institution | Assigned advisor/instructor, viewing only fields needed to deliver support. |
| Decision impact | Allow using scores to exclude from activities | Restrict usage strictly to supportive outreach; adverse decisions require an appropriate evaluation process. |
| Transparency | Only a generic policy | Clearly explain data serves support and provide a channel to request review of inaccurate info. |
| Retention | Indefinite | Retention duration or criteria tied to purpose and applicable obligations, with a deletion workflow. |
| Testing | Check overall accuracy only | Test offline study, poor networks, shared access, and groups with differing behaviors. |

~~~~mermaid
flowchart TD
    N[Learner support need] --> M[Select minimal data]
    M --> P[Assess signal quality]
    P --> S[Suggest limited support]
    S --> C[Assigned advisor]
    C --> R[Contact learner and gather feedback]
    R --> U[Update / review information]
    U --> V[Review effectiveness and impact]
    V --> P
~~~~

The revised design must still be verified in operations. A "support use only" message is insufficient if staff still export scores into ranking reports. Permission controls, processes, usage monitoring, and error handling are required.

### 8.3. Pre-Release and Post-Release Evaluation

**Pre-release:** confirm each input links to the purpose; map secondary flows; review processing basis, notice, access control, and retention; test edge/bias cases; rehearse data correction/deletion operations.

**Post-release:** check dashboard access logs, evaluate counts of "mislabeled" feedback, check whether labels are used strictly for support, review error rates across varied learner situations, and verify actual deletion schedules.

When purpose, data, models, or recipients change significantly, re-evaluate. "Approved in v1" does not mean all subsequent versions keep the same risk level.

## 9. Cross-Role Collaboration to Protect Individuals

Responsible design cannot simply be handed to a privacy specialist at the end of a project:

| Role | Decisions Requiring Participation |
| --- | --- |
| **Product / Business** | Define purpose, user benefits, essential features, and potentially impactful decisions. |
| **UX / Content** | Present timely notices, clear choices, rights-fulfillment flows, and result explanations. |
| **Engineering / Architecture** | Data models, APIs, SDKs, logs, access control, retention/deletion lifecycle, and traceability. |
| **Data / AI** | Signal necessity, identifiability, data quality, inference, uncertainty, and subgroup bias. |
| **Security** | Authentication, access control, system security, incident detection/response; collaborate on assessing human consequences. |
| **Privacy / Legal / Compliance** | Assess applicable bases and obligations, impact documentation, data subject rights, and processor constraints. |
| **Operations / Support** | Execute rights, handle complaints, operate retention, and detect gaps between design and actual usage. |

The product owner must establish who accepts residual risk and what evidence proves controls work. Without clear accountability, even good designs easily drift during operations.

## 10. Design Review Questions

For a new feature or system change involving personal data, try answering:

- [ ] **Purpose:** is there a specific description of whom this helps and why the data is needed?
- [ ] **Collection minimization:** if individual fields are removed or detail reduced, does the feature still work?
- [ ] **Identification and linkage:** can any data easily link to a specific person even after removing full names?
- [ ] **Tracking and inference:** does what the system knows or guesses about users exceed their expectations?
- [ ] **Transparency:** can users understand what happens at the moment a decision is needed?
- [ ] **Choice and rights:** are there practical mechanisms to access, correct, restrict, or delete under applicable conditions?
- [ ] **Access permissions:** do staff, services, and partners receive only the data needed for their tasks?
- [ ] **Third parties:** have auto-transmitted fields, downstream uses, and subprocessors been checked?
- [ ] **Retention:** are there retention limits/criteria for primary records, logs, inferences, exports, caches, backups, and recipients?
- [ ] **Harm:** who is affected if data or models are wrong, and is there a feasible remediation path?
- [ ] **Verification:** have documentation been matched against live data flows, rights tested, and post-launch monitoring set up?

This checklist is a starting point for technical discussion. Specific rigor must be proportionate to the data, purpose, context, and applicable requirements.

## 11. Case Exercise

A task management app introduces a "productivity optimization" feature. The system plans to take periodic screenshots, record open duration for every window, compute a focus score, and display rankings to managers. Data is kept for three years; an external analytics SDK receives all events to generate reports. The development team believes the feature is safe because data is encrypted and only logged-in managers can view it.

**Tasks:**

1. Identify at least five design decisions that could affect individuals; categorize them by observation, inference, exposure, persistence, or limiting choice.
2. Explain why encryption and authentication do not by themselves resolve every issue.
3. Propose an alternative design if the valid purpose is to help **the user themselves** manage their own time.
4. State what information must be verified to assess impact on employees and people appearing in screenshots.
5. Propose how to verify the alternative design after release.

<details>
<summary>Reference Hints</summary>

- **Observation:** taking screenshots and measuring every window can capture private content or third-party information. **Inference:** a "focus score" may not reflect actual productivity. **Exposure:** rankings shown to managers create risks of adverse treatment. **Persistence:** keeping detailed data for years without proven need. **Sharing:** the SDK receives raw data and might use it beyond purpose. **Autonomy:** monitored individuals may have little ability to choose or contest, especially in an employment relationship.
- Encryption and authentication help block unauthorized access; they do not prove monitoring, scoring, or sharing is necessary, transparent, proportionate, or backed by a valid processing basis.
- An alternative is a self-directed goal-setting tool with user-initiated timers, stored locally or aggregated at a necessary level—without screenshots or manager-facing individual rankings unless backed by an appropriate purpose/basis.
- Assess employment context, dependency, and genuine ability to choose; types of info likely on screen; indirectly affected groups; recipients; retention period; which outputs inform HR decisions; grievance mechanisms; and applicable rules.
- Inspect network payloads, dashboard permissions and fields, deletion schedules, external SDKs, and real user feedback. Re-evaluate if the feature expands to employee performance evaluation.

</details>

## 12. Misconceptions to Avoid

**"No security incident means no privacy impact."**  
Processing with valid access permissions can still be excessive, opaque, or cause harm via inference.

**"Deleting names is enough to prevent identification."**  
Remaining details can link via account IDs, devices, timestamps, or other datasets. Pseudonymization does not automatically equal anonymization.

**"Collecting more data always makes a better product."**  
Irrelevant data increases noise, cost, and adverse impact. Justify the value of each data category against its purpose.

**"Just put up a consent dialog."**  
Where consent is required, how choices are requested and managed must satisfy applicable conditions; in all cases, necessity, transparency, rights, and proportionality still apply.

**"The model only recommends, so there is no risk."**  
A recommendation can influence how teachers, managers, or other systems treat an individual. Real-world use and consequences must be assessed.

**"Deleted from the primary database means done."**  
Caches, exported reports, backups, inferred outputs, and recipient copies may still persist; lifecycle governance is needed across the entire flow.

## 13. Key Takeaways

**A technical decision is a human-impact decision** whenever it changes what data is known, who can know it, what is inferred, and what an individual can do if information about them is misused.

Remember three design habits:

1. **Start with purpose and affected people:** never treat the technical ability to collect or store data as sufficient justification to process it.
2. **Look end-to-end across the system:** inspect UIs, APIs, logs, SDKs, inferred data, third parties, backups, and deletion processes.
3. **Evaluate consequences, not just technical configs:** ask how inaccurate data, wrong outputs, improper sharing, or poor defaults could affect an individual's choices, reputation, safety, and opportunities.

### Key Terms

| Term | Meaning in This Lesson |
| --- | --- |
| **Privacy by Design** | Integrating privacy requirements from problem framing and architecture through operations. |
| **Privacy by Default** | Initial settings that restrict processing to what is necessary/appropriate. |
| **Data minimization** | Processing only data necessary and proportionate to the purpose. |
| **Purpose limitation** | Restricting use to specified and permitted purposes. |
| **Profiling / inference** | Analyzing data to build a profile or draw inferences about an individual. |
| **Pseudonymization** | Replacing direct identifiers with codes while still allowing linkage/re-identification under certain conditions. |
| **Retention / deletion** | Defining storage periods and end-of-processing workflows across systems and applicable obligations. |
| **Privacy impact assessment** | Systematic evaluation of privacy consequences and risks to individuals. |

### Reference Resources

- [NIST Privacy Framework](https://www.nist.gov/privacy-framework) — managing privacy risk aligned with organizational operations and systems.
- [OECD Privacy Guidelines](https://www.oecd.org/en/topics/sub-issues/privacy-and-data-protection.html) — general principles on privacy protection and personal data flows.
- [OWASP Top 10](https://owasp.org/www-project-top-ten/) — reference for application security risks that can impact personal data; does not replace a privacy impact assessment.

> **Application note:** this lesson presents foundational analysis and design methods; selecting processing bases, rights, notice conditions, retention, and impact assessments must follow the laws, contracts, and policies applicable to the specific system.
