# Impact of Computer Systems on Individuals, Organizations, and Society

A program can execute an algorithm correctly yet still produce undesirable outcomes for people. For example, a registration system for a free course might award spots to those who submit the form earliest, yet people without smartphones or stable Internet connections will struggle to have an equal opportunity. Technically, sorting by registration timestamp is correct; socially, the rules and implementation require further scrutiny.

That is why **professional responsibility** is closely tied to computer science. System builders need to understand how data is represented, how algorithms make decisions, how operating systems and networks sustain services, and who is affected by those decisions.

## Learning Objectives

After this lesson, learners will be able to:

1. Distinguish between direct, indirect, intended, and unintended impacts of a computer system.
2. Analyze benefits and risks across three levels: individuals, organizations, and society.
3. Explain how data, algorithms, data structures, databases, networks, and technical infrastructure produce real-world consequences.
4. Identify issues related to privacy, information security, fairness, accessibility, accountability, and the environment.
5. Propose design, operational, and impact-assessment measures proportionate to the level of risk.

## 1. From Computation to Human Impact

A **computer system** is a collection of software, hardware, data, people, and processes working together to fulfill a purpose. A scheduling application is not merely a user interface and processing code: it also includes a database storing records, authentication servers, network links, administrators, priority rules, and procedures for handling downtime.

The process of generating impact can be viewed as follows:

~~~mermaid
flowchart LR
    A["People and real-world activities"] --> B["Data collection and representation"]
    B --> C["Storage and processing"]
    C --> D["Algorithms or decision rules"]
    D --> E["Actions, notifications, resource allocation"]
    E --> F["Outcomes for people"]
    F --> G["Feedback and new data"]
    G --> B
~~~

Every link in this chain contains design choices. For instance, if the *address* field only allows selecting inner-city districts, a person in a suburban area might be excluded at the data-entry step before the algorithm even runs. If an algorithm optimizes the number of requests processed per second without considering wait times across different groups of people, the system may achieve strong performance metrics while delivering unfair service.

An impact can be classified along multiple dimensions:

| Analysis Dimension | Meaning | Example |
|---|---|---|
| Direct | Occurs when users interact with the system | Learners receive registration results immediately |
| Indirect | Emerges through changes in behavior or processes | The training unit reduces in-person registration desks |
| Intended | Accounted for during construction | Reducing form-entry time |
| Unintended | Arises due to real-world context | Users with weak networks repeatedly lose their slot |
| Short-term | Easily observable right away | Completing transactions faster |
| Long-term | Accumulates over time | Developing dependence on a single platform |

**Core question:** Who does the system benefit, who does it place an extra burden on, and who has the authority to detect, explain, and remedy the consequences?

## 2. Impact on Individuals

### 2.1. Learning, Work, and Service Access Opportunities

Computers help automate repetitive tasks, search for information, communicate remotely, and access services that previously depended on geographic location or business hours. Screen readers, captions, or voice input tools can also increase participation for people with disabilities.

However, benefits only materialize when users can **actually use** the service. An application that works well on modern computers but fails to accommodate small screens, slow connections, keyboard navigation, or screen readers can inadvertently create new barriers. Accessibility is therefore a quality attribute that must be designed and tested, not an afterthought decoration.

### 2.2. Privacy, Personal Data, and Autonomy

Even seemingly harmless data, such as login timestamps, click history, or approximate location, can reveal habits when combined. Four questions should be distinguished:

- **Collection:** Is this information truly needed to provide the functionality?
- **Use:** Is the information used strictly for the stated purpose and on an appropriate basis?
- **Sharing:** Who has access, including infrastructure providers and third parties?
- **Retention and deletion:** How long does the data persist, and does it remain in backups or system logs?

For example, an online learning platform needs to store learning progress to display unfinished lessons. However, tracking every mouse hover in detail to infer concentration levels is a different purpose, requiring separate justification, limits, and risk assessment.

Removing names from a data table does not necessarily create anonymous data: user IDs, timestamps, and combined attributes can allow re-identification. Hashing an identifier also does not automatically eliminate all privacy risks.

### 2.3. Safety, Finances, and Mental Well-being

Software bugs, credential leaks, online scams, or erroneous automated decisions can cause financial loss, work disruption, or reputational harm. Recommendation and notification mechanisms can also encourage excessive use if they optimize solely for clicks or engagement duration.

A responsible system must enable users to understand important information, correct errors, change choices, and reach human support when automation fails. The level of protection should scale with potential harm: an error in song recommendations and an error in processing emergency assistance requests do not carry the same severity.

## 3. Impact on Organizations

### 3.1. Productivity and Decision Quality

In businesses, hospitals, schools, or public agencies, computer systems can reduce duplicate data entry, control inventory, coordinate staff, analyze demand, and maintain decision audit trails. Databases allow multiple departments to use consistent information; algorithms help process request volumes beyond manual capacity.

For instance, when a school transitions from separate spreadsheets to a course registration system with database transactions, two students are far less likely to be assigned the same final seat due to simultaneous updates by two staff members. This is a benefit of **data consistency**, not just a polished user interface.

### 3.2. Operational Risk and Technology Dependence

Automation can amplify errors: a faulty calculation formula applied to 10,000 records causes far greater damage than a single manual miscalculation. Integrating multiple systems introduces additional dependency points; a failure in an authentication service or network link can disrupt the entire workflow.

Organizations must also consider **lifecycle costs**: initial purchase or development, maintenance, monitoring, security updates, staff training, backups, data recovery, vendor switching, and decommissioning. Choosing an inexpensive short-term solution can create technical debt or vendor lock-in later.

### 3.3. People, Processes, and Responsibility

Adopting software changes the work of intake staff, reviewers, support teams, and managers. Staff must be trained to recognize anomalous results, not merely instructed on which buttons to click. When a system recommends decisions, the organization must clearly define who holds approval authority, who handles appeals, and who can halt the system.

A dashboard showing a 30% increase in processed applications does not prove service quality improved: one must still measure returned applications, users unable to complete the process, and resulting satisfaction or harm. The **metric being optimized** is not necessarily the **true goal**.

## 4. Impact on Society

### 4.1. Knowledge Dissemination and Service Improvement

Computer networks enable document sharing, scientific collaboration, traffic management, disaster warnings, and public service delivery at scale. Aggregated data can help identify trends, but its value depends on data quality, analytical methodology, and whether the results are applied appropriately.

### 4.2. The Digital Divide and Distribution of Opportunity

Not everyone has the same devices, bandwidth, digital literacy, language proficiency, or support conditions. An online-only service may reduce costs for the majority while raising access barriers for a specific group. Therefore, when assessing social impact, it is necessary to look at people **absent from usage data**: they may have been excluded at the point of access.

The digital divide is not merely a lack of Internet access. It also encompasses the ability to understand notices, verify information, protect accounts, use assistive technologies, and access error-resolution channels.

### 4.3. Information, the Labor Market, and Concentration of Power

Search, ranking, and recommendation systems shape what information people see. Misinformation can spread widely when distribution mechanisms prioritize engagement over reliability. Automation alters the mix of required skills: some tasks decline, new ones emerge, and transition costs are not distributed evenly.

When data, infrastructure, or distribution channels are concentrated among a few entities, technical decisions made by those entities can affect many other organizations. System interoperability, data portability, and transparent governance policies help mitigate lock-in risks to some extent.

### 4.4. Resources and the Environment

Data centers, end-user devices, transmission networks, and hardware manufacturing all consume resources. Environmental impact must account for operational electricity, cooling water depending on infrastructure, raw materials, transportation, and electronic waste. An algorithm that saves processing time can reduce energy per request, yet total consumption may still rise if request volume surges sharply.

Therefore, beyond latency and cost, development teams can monitor resource usage under realistic loads, extend device lifespans where feasible, and avoid collecting or processing data that does not deliver commensurate value.

## 5. Why Core Computer Science Concepts Determine Impact

Social impact is inseparable from technical choices. Fundamental concepts help pinpoint **root causes** and **levers for improvement**:

| Component | Technical Question | Potential Impact |
|---|---|---|
| Information representation | Do data fields, encodings, and formats accurately describe the subject? | Missing, inaccurate, or exclusionary data for a group of people |
| Algorithms and rules | What criteria does the system optimize; how are edge cases handled? | Unequal distribution of time, access rights, or resources |
| Data structures | Are searching, updating, and removing data accurate and efficient? | Wait times, record editability, risk of over-retention |
| Complexity | How do time and memory grow as user volume increases? | Service slowdown or outage during high demand |
| Operating systems and infrastructure | How are resources, processes, access rights, and backups managed? | Downtime, data loss, or unauthorized access |
| Computer networks | What happens under slow connections, packet loss, or intermediary service failures? | Users in weak-network areas face disadvantages |
| Databases | Is data consistent, accurate, protected, and deleted on schedule? | Wrong decisions, data leaks, difficulty correcting errors |
| Testing and operations | Are failures measured across both normal cases and edge cases? | Silent bugs persisting and affecting many people |

### 5.1. Data Is Not a Perfect Copy of Reality

A score, a classification label, or a *completed* field is only a simplified representation of a real-world situation. A missing value does not mean zero. Data collected from existing app users may not represent people who lacked the means to use it.

In a selection system, using login count to infer learning motivation can lead to false conclusions: learners might download materials to read offline. Converting from one data format to another, aggregating into buckets, or rounding values can also discard critical information.

### 5.2. A Correct Algorithm Can Still Enforce an Unreasonable Rule

Suppose two applications for a study slot are recorded as follows:

| Application | System Receipt Time | Registration Channel | Circumstances |
|---|---|---|---|
| A | 08:01 | Online | Stable connection at home |
| B | 08:12 | Intake desk | No network-capable device |

The code snippet below orders applications by system receipt time:

~~~python
def xep_thu_tu(ho_so):
    return sorted(
        ho_so,
        key=lambda h: (h["thoi_diem_nhan"], h["ma_ho_so"])
    )
~~~

For *n* applications, this standard sorting approach typically has O(n log n) time complexity. It consistently enforces the rule "first come, first served," but **does not prove that the rule is fair under all circumstances**. Applicant B may have had to travel to the intake desk, whereas applicant A could submit immediately when the system opened.

The solution is not necessarily writing a more complex algorithm. The organization can coordinate registration opening times across channels, provide in-person support, allocate an appropriate intake window, or publish priority criteria aligned with program goals. Each option should be tested against regulations and real-world conditions.

### 5.3. Feedback Loops Can Amplify Disparities

Suppose a course recommendation system prioritizes courses that already have many clicks. Heavily displayed courses continue receiving more clicks; less displayed courses get even fewer chances to be chosen. If the algorithm learns from new interaction data without measuring diversity and actual quality, initial disparities can grow increasingly wide.

This is a **feedback loop**: system outputs alter future input data. When analyzing ranking, forecasting, or classification algorithms, one must also examine impacts that emerge over multiple cycles of use.

### 5.4. Information Security Is Directly Tied to Trust

Three goals commonly used when evaluating information security are:

- **Confidentiality:** only authorized people or systems can access information; for example, preventing exposure of personal records.
- **Integrity:** data and outputs are not altered without authorization or unintentionally; for example, remaining seat counts must be accurate.
- **Availability:** the service operates when needed; for example, users still have a way to submit applications if one server fails.

Corresponding measures include authentication and authorization, appropriate encryption, data validation, backups, recovery, rate limiting, monitoring, and incident response procedures. No single measure guarantees absolute safety; investment must match the consequences of system failure.

## 6. Running Case Study: A Community Class Registration System

A center organizes free computer literacy classes, each with 100 seats. Previously, learners submitted paper forms at a desk; the center wants to add online registration to reduce wait times. This hypothetical example is designed to practice impact analysis.

### 6.1. Identifying Stakeholders

| Stakeholder | Expected Benefit | Risks to Investigate |
|---|---|---|
| Applicants with stable Internet | Fast registration, remote status checks | Contact info exposure, input errors |
| People without suitable devices | Additional options when supported | Unable to access the form, lost opportunity |
| Intake staff | Reduced manual data entry | Difficulty handling exceptions, lack of guidance |
| The center | Real-time seat tracking, fewer duplicate applications | Corrupted data, overload outages, reputational loss |
| Technical support unit | Centralized service management | Excessive access privileges, vendor risks |
| Community | Expanded learning opportunities | Unequal opportunity if allocation rules are unsuitable |

### 6.2. Designing the Journey and Control Points

~~~mermaid
flowchart TD
    A["Learner registers online or at the desk"] --> B["Validate minimal data"]
    B --> C{"Is information valid?"}
    C -- "No" --> D["Show clear error, allow correction"]
    D --> B
    C -- "Yes" --> E["Record application and tracking ID"]
    E --> F["Apply published allocation rules"]
    F --> G["Notify outcome via appropriate channel"]
    G --> H{"Questions or errors?"}
    H -- "Yes" --> I["Staff intake and resolution"]
    H -- "No" --> J["Completed"]
    I --> J
~~~

Questions that must be decided **before programming** include: which fields are mandatory; how applicants without email receive notifications; how delayed system openings or network congestion are handled; whether allocation and appeal rules are public; who can view personal information; and when records are deleted.

### 6.3. Technical Measures Paired with Operational Responsibility

1. **Minimal collection:** Request only information needed for contact, eligibility verification, and class organization. Do not add fields just because they "might be useful later."
2. **Consistency guarantees:** When assigning seats, use appropriate transaction mechanisms to avoid exceeding 100 seats if multiple requests arrive concurrently. Also handle duplicate form submissions.
3. **Accessible design:** Support keyboard navigation, clear labels, understandable error messages, small screens, and weak connections; maintain an in-person desk channel.
4. **Explanation and error correction:** Publish allocation principles; issue tracking IDs; provide ways to edit applications and request reconsideration.
5. **Security and access control:** Staff view only the data needed for their tasks; log sensitive actions; protect logs and limit retention periods.
6. **Incident preparedness:** Maintain a temporary intake method during service outages, a recovery workflow, and clear notices for affected users.

Logs can aid dispute resolution if they store *application ID, rule version, outcome, and processing timestamp* rather than copying full personal details into every line. However, an application ID can still be linked to an individual, so logs must be protected and access-restricted like identifiable data. Specific retention durations depend on purpose, applicable obligations, and required timeframes.

### 6.4. Do Not Evaluate the System by Speed Alone

After deployment, the center needs to observe both technical performance and human impact:

| Metric Group | Example Question | Considerations |
|---|---|---|
| Performance | How fast are 95% of requests processed? | Measure under high load and weak connections, not only in test environments |
| Reliability | How many requests fail or are received twice? | Verify seat-count consistency and recovery capability |
| Accessibility | Can keyboard and small-screen users complete registration? | Combine technical testing with real users |
| Coverage | How many applications come from the desk vs. online? | Few desk applications do not necessarily mean everyone has Internet access |
| Fairness | Do different user groups face different barriers? | Process measurement data only with proper basis and safeguards |
| Privacy | Are there data deletion, correction, or complaint requests? | Avoid turning monitoring into excessive surveillance |
| Service quality | How many cases require intervention and get resolved? | Measure real outcomes, not just click counts |

If average submission time drops while weak-connection users repeatedly fail, the solution has not met its community-service goal. The deployment team should adjust based on feedback and reliable metrics rather than assuming the system is fair simply because every account sees the same interface.

## 7. Trade-offs Between Goals

Goals cannot always be optimized simultaneously. Professional responsibility requires **identifying and explaining trade-offs**, grounding decisions in evidence, and revisiting them when circumstances change.

| Situation | Desired Benefit | Trade-off to Manage | Options to Consider |
|---|---|---|---|
| Content personalization | More relevant recommendations | Requires more behavioral data, risk of sensitive inference | Minimize data, allow preference adjustments, set retention limits |
| Multi-factor authentication | Account protection | Extra steps, may hinder users with lower digital literacy | Choose accessible methods and provide recovery mechanisms |
| Fully online processing | Lower operational cost | Some people lack suitable connectivity | Alternative support channels and clear synchronization workflows |
| Response-time optimization | Faster interface | Caching may show stale data | Define which data tolerates staleness, enforce consistency on critical transactions |
| Detailed logging | Easier debugging and incident investigation | Increases data exposed to potential leaks | Selective logging, access controls, retention limits |
| Scaling computation | Meeting high demand | Higher cost and resource consumption | Improve algorithms, measure real load, right-size capacity |

Concepts like "fairness," "transparency," or "explainability" must be defined per context. For example, some situations prioritize first-come applicants, while others must account for special support needs. One cannot pick a single formula and treat it as fair for every service.

## 8. A Responsible Impact Assessment Process

The following process fits both proposing new features and improving running services.

### Step 1 — Define Purpose and Boundaries

Describe the problem to solve, the target population, required data, decisions the system supports, and what the system must not decide autonomously. Ask: if we did not build the system or only improved the manual process, how would outcomes differ?

### Step 2 — List Stakeholders, Including Less Visible Ones

Beyond regular users, consider people using assistive technology, people with poor connectivity, operations staff, third parties receiving data, and people affected despite not directly using the application. Interview or test with appropriate groups to validate assumptions.

### Step 3 — Analyze Data Flows and Decision Paths

Map where data originates, how it is transformed, where it is stored, who reads or modifies it, whether it travels over networks to other systems, and which actions final outputs trigger. For systems using predictive models, document training data or evaluation rules, scope of applicability, and cases requiring human review.

### Step 4 — Assess Risks by Impact Level

A simple screening method scores **likelihood** and **severity of consequence** on a 1–3 scale, then multiplies them to prioritize checks. Scores only organize work and do not replace expert judgment. Very severe consequences still require attention even when probability is low.

| Hypothetical Risk | Likelihood (1–3) | Consequence (1–3) | Preliminary Score | Mitigation |
|---|---:|---:|---:|---|
| Form fails on older devices | 2 | 2 | 4 | Cross-device testing, support desk available |
| One person assigned two seats | 2 | 2 | 4 | Database transactions, duplicate submission checks |
| Staff view data outside their duties | 2 | 3 | 6 | Role-based access, access monitoring, training |
| Service outage when registration opens | 2 | 3 | 6 | Load testing, redundancy, temporary intake procedure |

Table scores are **illustrative only**, not actual risk estimates for an organization. In real deployments, assessments must rely on incident data, operating environment, and specific consequences.

### Step 5 — Select Controls, Owners, and Acceptance Criteria

For each significant risk, specify prevention methods, detection mechanisms, recovery plans, the decision owner, and signs showing the control works. Situations heavily affecting rights or safety may require input from domain experts, legal counsel, security specialists, and user representatives.

### Step 6 — Test, Deploy with Monitoring, and Iterate

Test normal cases, edge cases, slow networks, disconnections, malformed data, unauthorized access, and traffic spikes. After launch, monitor metrics, handle complaints, analyze incidents, and update designs. Have a mechanism to pause or revert to safe processes if risk exceeds acceptable thresholds.

## 9. Responsibilities of Computing Professionals

Responsibility does not belong solely to programmers or security teams. It is shared across the entire product lifecycle:

| Role | Key Responsibilities |
|---|---|
| Requirements owner, product owner | Clarify goals, affected people, and success criteria beyond business metrics |
| Experience designer | Ensure comprehensible information, accessibility, user choice, and exception-handling paths |
| Programmer, architect | Choose sound data structures and algorithms, handle errors, minimize data, implement security controls |
| Tester, quality assurance | Verify edge cases, output discrepancies, reliability, and usability |
| Operator, data administrator | Monitor systems, manage access rights, back up data, respond to incidents, enforce retention limits |
| Manager, deploying organization | Allocate resources, establish accountability processes, train staff, decide acceptable risk |

Practical principles that can be applied immediately:

1. **State limitations clearly:** Never claim an algorithm is "completely objective" or software is "completely secure."
2. **Prioritize preventing foreseeable harm:** Especially when affecting health, livelihoods, education, finances, or fundamental rights.
3. **Protect data by purpose:** Collect, access, use, and retain only when necessary and aligned with applicable rules.
4. **Enable inspection and error correction:** Record rule versions, critical decisions, and support request mechanisms.
5. **Respect diverse users:** Test across varied circumstances, devices, and accessibility needs.
6. **Report incidents honestly:** Maintain escalation paths and notify affected individuals appropriately.
7. **Learn and update continuously:** Infrastructure, security threats, social practices, and legal requirements evolve over time.

**Limits of technical roles:** Developers are responsible for surfacing risks and proposing controls, but should not unilaterally decide every question about distributing social benefits. Those questions require organizational owners, domain experts, and appropriate consultation mechanisms. Legal compliance is a baseline requirement; professional responsibility assessment also examines real-world impacts that a technical checklist might not yet cover.

## 10. Self-Check and Practice Exercises

**Exercise 1 — Distinguishing Efficiency and Fairness.** A system sorting applications by receipt time reduced processing time from two days to a few minutes. State one benefit, one risk for users with limited Internet access, and one metric to detect that risk.

*Hint:* The benefit is shorter wait time. The risk is that a group submits late due to connectivity limits. One can measure completion rates, failure counts, submission timestamps, and outcome distributions across intake channels while protecting analysis data.

**Exercise 2 — Data Lifecycle.** A learning app stores name, email, study progress, every click, and IP address logs. Identify the data needed for the "view completed lessons" feature and pose at least three questions about the remaining data.

*Hint:* Learning progress tied to an account or appropriate identifier directly supports the feature; other fields must be evaluated against authentication, contact, security, and support purposes. Ask about purpose, retention period, access rights, deletion capability, and whether the goal can be achieved with less data.

**Exercise 3 — Operational Incident.** A class registration system goes down right at opening time. The technical team can restore it after 30 minutes, but it is unclear whether submissions sent before the crash were recorded. What should you do before reopening?

*Hint:* Verify data and incomplete transactions, prevent duplicate seat allocations, communicate the resolution transparently, establish a temporary channel, and run load checks; do not assume everyone can simply re-register.

**Exercise 4 — Critiquing Metrics.** A team proposes evaluating a learning platform solely by minutes spent inside the app. Give two reasons why this metric is incomplete and propose two complementary metrics.

*Hint:* Long durations may stem from poor usability or distraction; offline study goes unrecorded. Combine learning-goal completion, appropriate assessment results, error rates, and learner feedback.

**Exercise 5 — Trade-off Discussion.** With budget to improve only one part of the community registration system, should you prioritize: adding UI animations, load testing for peak hours, or supporting keyboard users? Make a conditional choice, listing data to collect and stakeholders to consult.

*Hint:* No single answer fits every system. Decisions must weigh consequence severity, error frequency, affected groups, remediation options, and mandatory accessibility requirements. For essential services, preventing outages and ensuring accessibility generally come before purely aesthetic enhancements.

## 11. Key Terms to Remember

| Term | Meaning in This Lesson |
|---|---|
| Social impact | Consequences of a system on people's opportunities, behaviors, rights, and living conditions |
| Stakeholder | Individual or group receiving benefits, bearing costs, or holding responsibility for a system |
| Privacy | Appropriate control over how information about an individual is collected, used, and disclosed |
| Fairness | Evaluating how opportunities, benefits, and harms are distributed based on defined context and goals |
| Accessibility | Ability of people with diverse needs, abilities, and assistive technologies to use a service |
| Accountability | Ability to identify who is responsible, explain decisions, and remedy consequences |
| Feedback loop | System outputs influencing data or behavior that become future inputs |
| Data minimization | Limiting collected and used data to what is necessary for a defined purpose |

## Conclusion

Computers bring speed, scale, connectivity, and services that were previously difficult to deliver. Yet the same mechanisms can expand opportunity or amplify errors, bias, and exclusion. Responsible professional thinking begins by viewing systems as **part of human life**, understanding the links among data, algorithms, infrastructure, and processes, and verifying impacts at individual, organizational, and societal levels throughout the entire usage lifecycle.
