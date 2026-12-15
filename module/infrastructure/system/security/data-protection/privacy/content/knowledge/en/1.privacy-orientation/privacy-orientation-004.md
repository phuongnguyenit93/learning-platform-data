# The Relationship Between People, Data, and Organizations

In digital environments, a person can leave behind data every time they log in, complete a lesson, place an order, pass through an access gate, or contact support. Organizations use that data to deliver services, operate, analyze, and make decisions. This relationship creates value for both sides, yet also creates a responsibility to protect privacy.

This lesson belongs to the **Privacy Orientation** chapter, laying the foundation for learning personal data protection across the entire lifecycle: defining purposes, minimizing collection, transparency, building privacy in from the start, managing sharing, retention, deletion, and conducting impact assessments.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why privacy simultaneously involves **people**, **data**, and **organizations**, rather than being solely a system security problem.
2. Identify direct, indirect, and inferred personal data, as well as their impact on an individual.
3. Analyze the interests, expectations, and responsibilities of stakeholders in a data processing activity.
4. Pinpoint areas that can erode trust across the data lifecycle and propose appropriate design measures.
5. Apply questions about purpose, necessity, transparency, sharing, retention, and data subject rights to real-world scenarios.

## 2. Three Components of a Relationship

### 2.1. People: Subjects with Rights, Needs, and Expectations

**People** are the individuals to whom data may relate: customers, employees, learners, applicants, patients, partners, or service visitors. They need to use products, while also holding reasonable expectations about how information about them is treated.

A person may agree to provide an email address to receive course notifications. That does not automatically mean they expect the email to be used to advertise unrelated products, or their learning history to be sent to every manager. **Context and initial purpose** shape privacy expectations.

Privacy does not mean hiding all information. It includes the ability to understand and exercise appropriate control over how information about oneself is collected, combined, used, disclosed, and retained. Specific rights and how they are exercised depend on applicable laws.

### 2.2. Data: A Partial Representation of a Person, Not the Whole Person

Data consists of records, signals, or processing outputs that may reflect an individual's behavior and characteristics. It can be accurate, erroneous, lacking context, or inferred from very small traces.

| Data type | Examples | Points to note |
| --- | --- | --- |
| Direct identifiers | Full name, personal email, ID numbers | Can tie a record to a person relatively clearly. |
| Indirect identifiers | Account ID, IP address, device ID, access timestamp history | When combined with other info, can identify or contact a person. |
| Behavior and transactions | Viewed courses, purchase history, delivery address | Reveals habits, needs, or circumstances over time. |
| Inferences and classifications | "At risk of dropping out," "likely interested in product X" | System assessments that do not necessarily reflect reality about that person. |
| Aggregated information | Course completion rate by department | Useful for reporting, yet overly small groups or detailed data still risk deducing individuals. |

**Personal data** is not only a "full name" field. A record tied to a user ID can still be personal data if the organization has a way to link that ID to a real person. Replacing names with codes (*pseudonymization*) often lowers risk, yet does not automatically make data anonymous.

Notably, data can create impacts greater than the meaning of individual fields. One login timestamp is a single signal; a sequence of login timestamps over months can reveal daily routines or work schedules.

### 2.3. Organizations: Creators of Value and Bearers of Accountability

**Organizations** are businesses, agencies, schools, or entities operating products, services, and workflows involving data. An organization may decide the purposes and means of processing, perform processing directly, or hire partners to carry it out. Specific responsibilities of each party must be determined based on actual roles and applicable law.

Organizations have legitimate interests in using data to run accounts, confirm transactions, improve experiences, detect fraud, or demonstrate compliance with obligations. However, the fact that data resides in an organization's database **does not mean** the organization may use it for every purpose.

A trustworthy processing activity must be able to answer: who decides to use the data, why it is needed, who has access, to whom it is transferred, how long it is stored, and what data subjects can do when they have questions.

### 2.4. Seeing the Big Picture with a Diagram

~~~mermaid
flowchart LR
    H["People<br/>(needs, expectations, rights)"]
    D["Data<br/>(records, behavior, inferences)"]
    O["Organization<br/>(services, decisions, accountability)"]
    H -->|"Generate and provide information"| D
    D -->|"Affects experience, opportunities, and rights"| H
    D -->|"Input for operations and decisions"| O
    O -->|"Governs collection, use, and protection"| D
    O -->|"Delivers services and accounts for actions"| H
    H -->|"Feedback, requests, and exercising rights"| O
~~~

The diagram shows that **data is the bridge**, yet data processing ultimately impacts people. An organization's governance decisions can alter benefits, risks, and trust across the entire relationship.

## 3. Why Does This Relationship Need Governance?

### 3.1. Value Exchange Does Not Mean Unlimited Usage Rights

Users typically provide data to receive a concrete benefit. When registering for online learning, they give an email to create an account and receive study notifications. The organization uses the email for verification, support, and essential communications. This exchange can be reasonable when **the purpose is clear, scope is appropriate, and use is predictable**.

Problems arise when data is reused for a new purpose without adequately informing users, or when the new use lacks an appropriate processing basis. This phenomenon is *purpose creep*.

Examples:

- **Aligned with initial expectations:** using lesson completion status to display progress to the learner themselves.
- **Requires closer review:** using that progress to recommend next lessons via a behavioral analytics model.
- **Higher risk:** feeding detailed learning history into HR performance reviews without clear explanation to learners, especially when data may affect career opportunities.

An operation cannot be evaluated solely by asking "Can the system do this?". We must also ask "Does the organization have an appropriate purpose, basis, and approach for the people affected?"

### 3.2. Asymmetry of Information and Power

An organization can connect many data sources while each person sees only a tiny slice of the process. The organization knows which systems data passes through, which inference models ran, and who can view results. Users rarely share the same level of visibility or bargaining power.

This imbalance is even sharper in employment, education, finance, or essential services. A "consent" click may not be genuinely free if users feel unable to refuse without losing important opportunities. Therefore, **an "Accept" button should never be treated as a substitute for responsible design**.

### 3.3. Data Can Be Wrong, Yet Decisions Are Very Real

Suppose a system sees a learner has not logged in for two weeks and applies a "low motivation" label. In reality, they may have studied offline, encountered an account glitch, or completed learning through another channel. If managers treat that label as fact, a context-free inference can skew human evaluation.

Therefore, distinguish **recorded events** from **inferred conclusions**; examine accuracy, explainability, review rights, and the impact of data-driven decisions.

### 3.4. Privacy and Security Are Related Yet Distinct

| Question | Information security focus | Privacy focus |
| --- | --- | --- |
| Is data accessed without authorization? | Access controls, encryption, monitoring, incident response. | Unauthorized access can violate privacy. |
| Should this data be collected? | How securely can the system store it? | Is the data truly needed for the defined purpose? |
| May authorized users use data this way? | Are technical permissions valid? | Are usage purposes and individual expectations respected? |
| When must data be deleted? | How to delete securely and govern copies? | Why is retention still needed and what duration is appropriate? |

A strongly encrypted datastore can still cause privacy violations if the organization over-collects, misuses purposes, or shares without transparency. Conversely, a legitimate processing purpose still requires proportionate security safeguards.

## 4. Accountability Shifts Across the Data Lifecycle

Data does not exist only at the moment a user clicks "Submit." It travels through many stages, and at each step the relationship between people and the organization raises specific questions to answer.

| Stage | Question to answer | What the organization should do |
| --- | --- | --- |
| **Purpose definition** | What problem are we solving? | Describe specific purposes, assess processing bases, identify benefits and risks. |
| **Design and collection** | Which fields, at what granularity? | Minimize collected data, apply privacy defaults, inform clearly at the right time. |
| **Use and inference** | What outputs or decisions about the person does data generate? | Limit purposes, check accuracy, govern access and analytics impacts. |
| **Storage and protection** | Who has permission to view; where is data kept? | Role-scoped access, log necessary accesses, encrypt and protect replicas. |
| **Sharing and transfer** | Who is the recipient, and how do they use it? | Identify recipient roles, contracts and safeguards, assess transfers when needed. |
| **Maintenance and rights** | How do data subjects request access, correction, restriction, or deletion? | Establish intake, verification, and fulfillment workflows under applicable rules. |
| **End of purpose and deletion** | When is data no longer needed? | Apply retention limits, delete or anonymize appropriately, handle replicas and linked systems. |

Example: collecting learning history to display progress may be necessary while a learner is taking a course. Once an account becomes inactive, the organization must have a clear basis to decide whether to continue storing, delete, or retain part of the data under remaining valid obligations. **Retention duration cannot be derived solely from technical storage capacity.**

Beyond the primary system, consider backups, analytics stores, logs, report exports, and partner transfers. Deleting one row in the primary UI does not guarantee lifecycle completion; copies may require separate deletion schedules and restoration safeguards.

## 5. Principles That Keep the Relationship Trustworthy

### 5.1. Specific Purpose and Appropriate Processing Basis

Before collecting, write the purpose as a verifiable sentence: "Store progress so learners can resume an unfinished lesson" is clearer than "Optimize the platform." Processing requires a valid basis given the context and applicable law. When purposes change, re-evaluate appropriateness and resulting duties.

**Consent**, when an appropriate or legally required basis, must be managed under applicable conditions. However, not all processing relies on consent, and having consent does not remove responsibilities for security, transparency, or purpose limitation.

### 5.2. Minimize Collection and Unnecessary Linkability

If you only need to confirm course completion, store course ID and completion status rather than capturing every text input, every click, and external browsing history. Consider accuracy, frequency, and retention duration as well.

Pseudonymization, access controls, and aggregated reports can lower individual exposure, yet each measure must be assessed in context: who holds the linking key, are reporting cohorts large enough, and do auxiliary sources permit re-identification?

### 5.3. Transparency and Understandability

Privacy notices have value when an ordinary person can find and understand essential details: what data is processed, for what purpose, involved parties, retention duration or criteria, contact channels, and how to exercise rights.

Notices can be layered: essential points right at collection and full details on a policy page. Avoid generic descriptions like "use data to improve quality" for purposes with significant impact.

### 5.4. Data Subject Rights and Response Mechanisms

Depending on applicable law, individuals may have rights to be informed, access, rectify, request deletion or restriction, object to certain activities, or withdraw consent where applicable. Organizations need an intake and resolution process: verify the right person, determine relevant data scope, assess legal exceptions, reply, and log minimal processing trails.

A mechanism written only into policy without an operational owner erodes trust. Conversely, a clear support workflow helps uncover data errors and improve products.

### 5.5. Privacy by Design

Privacy protection must be built into product requirements from the start, for example:

- Select essential fields before designing forms.
- Configure defaults to collect the least data needed for the purpose.
- Restrict result viewing by role and job scope.
- Separate identifying data from analytics data where feasible.
- Define retention periods and deletion mechanisms before data is created.
- Review impacts on individuals when changing analytics or sharing practices.

When processing carries significant risk, privacy impact assessments help identify impacts on people, compare design options, choose risk mitigations, and establish approval accountability. Scope, format, and mandatory triggers must be checked against applicable rules.

### 5.6. Accountability

Organizations must be able to show they made justified decisions, assigned accountable owners, and maintained appropriate controls. Purpose documentation, data-flow diagrams, access permissions, vendor agreements, retention policies, and request handling logs can all serve as important evidence.

Accountability does not stop at security or legal teams. Product designers, developers, data operators, HR, marketing, and partners all shape privacy outcomes through daily decisions.

## 6. Stakeholders: Who Decides, Who Executes, Who Is Impacted?

Distinguish roles by **specific processing activity**, because the same organization can hold different roles across different activities.

| Stakeholder | Role in the learning platform example | Typical accountability question |
| --- | --- | --- |
| Learner | Provides or generates data when using the service; impacted by reports and decisions. | Do they understand the purpose, have a channel to ask questions, and exercise rights? |
| Course organizer | May determine purposes for progress tracking and reporting scope. | Which data is genuinely needed to deliver training? |
| Platform operator | May process data on instruction or determine certain purposes, depending on the model. | How are access rights, logs, request handling, and deletion schedules managed? |
| Supporting service provider | E.g., email delivery provider or storage infrastructure. | Where is data sent, what is it used for, and are third parties controlled? |
| Managers or analytics teams | Receive outputs according to assigned duties. | Do they need individual-level info or only aggregated metrics? |

Legal designations such as data controller and data processor must be determined by **who actually decides purposes, means, and carries out processing**, alongside definitions in applicable regulations. Naming a role in a contract does not substitute for examining actual operations.

## 7. End-to-End Scenario: Online Learning Platform

An enterprise deploys an internal training platform. Learners log in, view lessons, and complete quizzes. The product team wants to personalize experiences; the training team wants to measure course effectiveness; managers want to see employee results.

To design responsibly, start from **each party's concrete need**, not from the assumption that all available data should be exploited.

### Step 1: Separate Purposes

| Need | Potentially needed data | Design considerations |
| --- | --- | --- |
| Login and account management | Account ID, necessary auth credentials, account status | Limit identifying fields; protect auth secrets. |
| Resume learning | Learner ID, lesson ID, study position/progress | No default recording of every mouse interaction. |
| Issue completion confirmation | Course, completion status, timestamp if needed | Store only evidence sufficient for business and relevant obligations. |
| Evaluate course effectiveness | Completion rates and feedback by appropriate cohorts | Prefer aggregated results; assess small-group re-identification risks. |
| Personalized content suggestions | Preferences, interactions needed for recommendations | Separately evaluate purpose, notice, and appropriate learner choices. |
| Provide manager reports | Metrics genuinely serving assigned duties | Clearly scope who views personal data, why, and at what granularity. |

Not every row in the table is immediately approved for launch. They are **design candidates** to further assess processing bases, necessity, expectations, and relevant obligations.

### Step 2: Map the Data Path

~~~mermaid
flowchart TD
    A["Learner uses platform"] --> B["Collect necessary events"]
    B --> C["Store progress with access controls"]
    C --> D["Display progress to learner"]
    C --> E["Generate reports per defined purpose"]
    E --> F["Authorized recipients"]
    C --> G["At expiration: delete / anonymize per workflow"]
    E --> G
~~~

This diagram is a minimal version. For production, add logging systems, backups, vendors, export flows, and rights workflows; these are often the spots most easily forgotten.

### Step 3: Design the Minimal Record

Suppose the sole purpose of an event is recording lesson completion. An illustrative structure could be:

~~~json
{
  "learner_id": "u_7f3c",
  "lesson_id": "privacy-orientation-004",
  "completion_status": "completed",
  "completed_at": "2026-11-30T02:00:00Z"
}
~~~

There is no full name, detailed quiz answers, IP address, or full interaction log in this record because they have not been proven necessary for **the purpose of recording completion**. Authentication, security, or support data may have separate purposes and stores with corresponding rules.

The learner ID can still link back to a real account, so the record must still be handled as identifiable personal data. This structure is merely a requirements analysis example, **not a default template satisfying every regulation**.

### Step 4: Examine Three Debatable Decisions

**Decision A — Sharing an individual leaderboard company-wide.** This can create pressure or expose learning performance beyond expected bounds. Clarify purpose, assess impact, and see whether aggregated statistics or appropriate opt-in participation can replace it.

**Decision B — Keeping all learning events indefinitely "for future use."** This is a vague purpose. Identify which data groups serve operations, analytics, or concrete obligations; set corresponding retention criteria and expiration handling.

**Decision C — Forwarding all learning history to a third-party analytics tool.** Before transferring, check recipient role and purpose, minimum required data, safeguards, contract terms, processing locations, and relevant legal requirements.

### Step 5: Ask Questions from the Learner's Perspective

Try drafting a short plain-language notice: "We store your progress so you can continue learning and confirm completion. Only personnel authorized for training duties can view necessary reports. You may contact [organization support channel] to ask about your data." Bracketed text must be replaced with real contact points upon launch.

This short notice **does not replace a full policy**. It tests a fundamental question: can the organization clearly explain what it is doing to the affected person?

## 8. Common Misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| "Only names and ID numbers are personal data." | Indirect identifiers, behavioral traces, and inferences can relate to or lead to identifying a person. |
| "Once users provide data, the organization can use it however it wants." | Data use must be tied to appropriate purpose, basis, limits, and accountability. |
| "Consent alone is enough for every activity." | Conditions for valid consent, transparency, necessity, security, and other duties still require evaluation. |
| "Replacing names with codes makes data completely anonymous." | It may still link back to a real person via keys or auxiliary sources. |
| "Good security means privacy is protected." | A secured activity can still over-collect or misuse purposes. |
| "Only deleting from the primary system is needed." | Address replicas, analytics stores, partners, and deletion timelines under effective workflows. |
| "Aggregated reports cannot affect individuals." | Overly small cohorts, granular filters, or cross-referencing can expose personal info. |

## 9. Practical Question Set Before Processing Data

When designing a new feature or workflow, answer these questions and assign accountable owners:

1. **People:** Who benefits, and who may be affected or harmed? What do they expect in this context?
2. **Purpose:** What concrete task do we need the data for, and what is the appropriate processing basis?
3. **Minimization:** Can the purpose be met with fewer fields, lower granularity, or shorter storage?
4. **Transparency:** Do data subjects understand how data is used, shared, and how to contact you to exercise rights?
5. **Access and sharing:** Who genuinely needs to view it, which partners are involved, and what obligations bind them?
6. **Lifecycle:** Which systems does data pass through, until when is it kept, and how does deletion or anonymization happen?
7. **Impact:** If data is wrong, leaked, combined, or repurposed, what could happen to individuals?
8. **Accountability:** Which decisions are documented, who is responsible, and when must it be re-evaluated?

An unclear answer signals the need for further discussion with stakeholders before expanding collection or sharing.

## 10. Check Your Understanding

**Question 1.** An analytics team strips full names from behavioral data while keeping account IDs that can be cross-referenced with the login system. Is that data definitely anonymous?

**Hint:** No. The ability to link back to a real person means the data can still be personal data.

**Question 2.** A platform encrypts all data. Why is a privacy review still necessary when wanting to collect more learner interaction history?

**Hint:** Encryption supports security; privacy also requires clear purpose, necessity, appropriate scope, transparency, and retention limits.

**Question 3.** A department head wants a report listing every person's name and video watch minutes to "improve training quality." What questions would you ask before implementing?

**Hint:** Clarify the measurement goal and reliability of watch-minute metrics; consider aggregated data, recipient scope, impact on learners, processing basis, and appropriate notice.

**Question 4.** A lesson recommendation feature is added after the product is already live. Should all existing progress data be used immediately?

**Hint:** Evaluate the new purpose, genuinely needed data, processing basis, expectations, and impact on learners; then choose an appropriate design and transparency measures.

## 11. Conclusion

People generate or are tied to data; data supports organizational operations and decisions; and organizational decisions in turn impact people's opportunities, experiences, and rights. Therefore, a sound privacy-protecting system must be evaluated from **all three perspectives**.

The overarching principle is: **process data only for grounded, clearly defined purposes, to the extent necessary, transparently, securely, and accountably throughout the entire lifecycle**. This is the foundation for continuing to learn about *Privacy by Design*, sharing governance, retention, deletion, and privacy impact assessments.
