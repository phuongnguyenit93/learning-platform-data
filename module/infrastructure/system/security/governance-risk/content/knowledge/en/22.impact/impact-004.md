# Impact on Safety

An information security incident does not merely expose data or halt systems. In certain environments, information and technology directly support activities involving people, physical equipment, and the environment. Corrupted control data can cause equipment to operate outside safe limits; an unavailable monitoring system can prevent staff from receiving alerts; inaccurate medical information can lead to wrong clinical decisions. Therefore, when assessing risk impact, organizations must examine whether an information security event could endanger health, human life, or safe working conditions.

**Safety impact** is the consequence to people or physical safety conditions that can arise when an event affects information, systems, processes, or services. This impact may be direct or indirect, immediate or delayed. It must be evaluated alongside operational, financial, legal, privacy, and reputational impacts.

In the **SECURITY_GOVERNANCE_RISK** module, learners approach information security risk governance from asset identification, defining risk appetite, assessing impact, and selecting treatments to monitoring residual risk. When evaluating safety impact, assessors must understand which activities can affect people, what information or controls support those activities, what credible consequences could occur, and which specialists must be involved. The outcome helps organizations prioritize risks properly, define unacceptable thresholds, and design appropriate safeguards.

## Learning Objectives

After this lesson, learners can:

- Explain safety impact and distinguish it from information security impacts in the data-protection sense.
- Identify impact pathways from information or technology incidents to health, life, and physical safety conditions.
- Identify assets, processes, people, and contexts subject to impact.
- Assess the severity of safety consequences without confusing it with likelihood.
- Analyze direct, indirect, immediate, prolonged, and cascading impacts.
- Collaborate with safety, operations, medical, engineering, and emergency response specialists to verify scenarios.
- Document assumptions, evidence, safeguards, and residual risk in the risk register.

## 1. What Is Safety Impact?

In risk governance, **safety** generally refers to protecting people from injury, illness, death, and hazardous working or environmental conditions. **Safety impact** describes the severity of consequences to people or safety conditions if a risk scenario occurs.

Examples of safety impact:

- An employee is injured because machinery control systems receive wrong commands.
- A patient experiences delayed or incorrect intervention due to inaccurate medical records or clinical decision support systems.
- Operators fail to receive hazard alerts because monitoring systems are disrupted.
- Emergency responders cannot access critical information during an emergency.
- A building access control or alarm system is disabled, increasing intrusion risks or unsafe evacuation.
- An industrial or environmental incident causes exposure to hazardous chemicals, heat, pressure, or energy sources.

Not every information security incident carries physical safety impact. A phishing email might only cause lost handling time; however, if a compromised account belongs to a system controlling a hazardous process, consequences can be drastically different. Assessments must rest on context, impact pathways, and credible consequences rather than assuming every cyber incident threatens human life.

### Safety vs. Security

The two concepts are related yet answer different questions:

- **Safety:** can the system or operation cause injury, illness, death, or hazardous conditions?
- **Security:** can systems, information, and assets be accessed, used, disclosed, modified, or disrupted without authorization?

A security incident can create safety impact if it degrades a protective function, alters controls, or prevents people from receiving timely information. Conversely, an accident can occur due to design or operational flaws without any attack or information security breach.

### Safety Impact vs. CIA Impact

Confidentiality, Integrity, and Availability (CIA) describe information security properties. Safety impact describes consequences to people and physical conditions. The two sets can intersect:

| Information Property | How Degradation Can Lead to Safety Impact |
|---|---|
| Confidentiality | Disclosing location, schedules, personal data, or security configurations may increase physical harm risks to people |
| Integrity | Wrong data, commands, or parameters may lead to unsafe decisions or operations |
| Availability | Loss of alerts, records, communications, or control functions may delay response and increase hazard severity |

Do not fold safety impact into CIA scores without explanation. Organizations must record human consequences separately so they are not obscured by technical or financial scores.

## 2. Why Must Safety Impact Be Assessed?

### Protecting Life and Health

Certain services and systems directly support health decisions or equipment operation. Impacts can include injury, exposure, health deterioration, death, or delayed access to emergency assistance. These consequences must be evaluated explicitly from the risk identification and assessment stages.

### Identifying Consequences Beyond IT Scope

Technology teams often describe incidents in terms of servers, networks, applications, or data states. Operations teams and safety specialists see real-world consequences: equipment fails to stop on time, workers miss alerts, or emergency procedures lose information. Safety impact assessment bridges these two perspectives.

### Setting Priorities and Decision Thresholds

Risks capable of causing severe injury or death generally demand very high priority, even when estimated probability is low or financial loss is modest. Organizations must establish unacceptable thresholds, stop-work conditions, escalation paths, and decision-making authorities.

### Supporting Control Design and Verification

Once impact pathways are mapped, organizations can evaluate protective layers such as safety interlocks, independent alarms, access controls, change verification, fail-safe operating modes, manual fallback procedures, and drills. These layers must be verified to function under real conditions and not share a single point of failure.

### Fulfilling Responsibilities and Obligations

Depending on industry and jurisdiction, organizations may face requirements covering occupational safety, product safety, healthcare safety, environmental protection, fire safety, or facility operations. Impact assessments must involve specialists and legal teams to verify actual obligations rather than inferring them from a classification label.

## 3. Contexts Where Safety Impact Can Arise

Safety impact must be considered whenever information or technology supports activities capable of affecting people or the physical environment.

| Context | Related Assets or Functions | Example Impact Pathway |
|---|---|---|
| Healthcare | EHRs, clinical decision support, connected medical devices | Inaccurate or unavailable data can affect clinical care decisions |
| Industrial and manufacturing | Control systems, sensors, alarms, protective equipment | Wrong parameters or commands can push processes beyond safe limits |
| Energy and utilities | Grid control, monitoring, protection, and operational dispatch | Loss of monitoring or control can cause disruption and physical hazards |
| Transportation and logistics | Dispatch, signaling, positioning, and operational information | Wrong or delayed data can lead to hazardous dispatch decisions |
| Buildings and facilities | Access control, fire alarms, alerts, elevators, and facility management | Loss of alerts or safety functions can hinder evacuation |
| Telecom and emergency services | Communications, call routing, location data, and dispatch | Disruption can delay intake or coordination of emergency assistance |
| Laboratories | Measuring instruments, environmental controls, test data | Wrong parameters can increase exposure or unsafe handling |
| Remote and field work | Mobile devices, hazard info, communications, and positioning | Lost connectivity or wrong info can leave workers unaware of alerts |

These are illustrative contexts requiring assessment. Not every system within an industry has high safety impact. Actual functionality, automation level, human presence, and independent protective layers must be determined.

## 4. Impact Pathways from Information Incidents to Safety Consequences

A technology incident leads to safety impact only when a plausible causal chain links event to consequence. Mapping impact pathways prevents jumping directly from "system outage" to "injury."

A simple analytical model:

```text
Threat or error
        |
        v
Event affecting information / system
        |
        v
Safety function or control degraded
        |
        v
People exposed to hazardous situation
        |
        v
Consequences to health / life / environment
```

Conceptual example: alarm data is altered without authorization; operators receive wrong information; response is inappropriate; a hazardous condition is not controlled in time. During assessment, verify every link: which data can be altered, who uses it, which safety functions are affected, what independent safeguards exist, and what credible consequences apply.

### Common Impact Pathway Types

- **Loss of integrity:** measurement data, parameters, states, or commands are altered; operators or automated systems act on wrong information.
- **Loss of availability:** alerts, communications, records, or support functions are missing when needed; response is delayed or forced onto fallback workflows.
- **Loss of confidentiality:** sensitive location, schedule, physical weakness, or personal data is exposed; affected individuals may face physical threats.
- **Abuse of legitimate privileges:** authorized users misuse access, alter configurations, or bypass protective procedures.
- **Integration or sync failures:** systems show conflicting states, causing operators to misread the situation.
- **Degraded response capability:** logs, procedures, communications, or data needed for rescue are unavailable or untrustworthy.

### Direct and Indirect Impacts

Direct impacts occur when the event creates a physical hazard almost immediately, such as a protective function failing to activate when required. Indirect impacts can emerge over multiple steps: wrong data leads to faulty maintenance scheduling; defects go undetected; equipment degrades; eventually creating conditions for a safety incident.

Indirect impacts are often harder to recognize due to delays and multiple contributing factors. Causal chains, operating conditions, and the ability of other controls to detect issues before consequences occur must be examined.

## 5. Distinguishing Hazard, Threat, Vulnerability, Incident, and Safety Impact

These terms are not interchangeable:

| Concept | Meaning | Illustrative Example |
|---|---|---|
| Hazard | Source or condition with potential to cause harm | Hot surfaces, high pressure, moving machinery, or oxygen-deficient space |
| Threat | Actor or event capable of affecting systems or assets | Attacker, malware, human error, natural disaster |
| Vulnerability | Weakness that can be exploited or increases event likelihood | Shared accounts, misconfiguration, lack of change verification |
| Cyber / security incident | Information security event that has occurred or is occurring | Control account compromised or alarm data modified |
| Safety impact | Consequence to people or safety conditions | Workers fail to receive alerts and are placed in a hazardous situation |
| Safety control | Measure preventing, detecting, or mitigating safety consequences | Interlocks, independent alarms, safe shutdown procedures, protective equipment |

A hazard can exist without an information security incident. A threat can exploit a vulnerability without necessarily causing safety impact if independent safeguards continue functioning. Conversely, an operational error with no attacker can still cause safety consequences.

## 6. Assessing Severity of Safety Impact

Severity assessment focuses on consequences if the scenario occurs. It differs from likelihood assessment. A low-probability event can still carry very severe impact and require prioritization.

### Dimensions to Consider

- **Degree of harm:** minor discomfort or nuisance, injury requiring first aid, injury requiring medical treatment, permanent disability, fatality, or multiple people affected.
- **Number of people potentially affected:** an individual, a team, multiple employees, patients, customers, or the public.
- **Duration and reversibility:** immediate or prolonged impact; full recovery possible or lasting harm.
- **Exposure level:** are people close to the hazard, for how long, and can they perceive or avoid the danger?
- **Detectability and response:** do alerts function, do responsible personnel receive timely info, and are safe alternatives available?
- **Propagation scope:** one device, one area, multiple sites, or a widespread service.
- **Vulnerable groups:** patients, children, elderly, workers in hazardous environments, or people needing special assistance.

### Illustrative Severity Scale

Organizations may build their own severity scales tailored to industry and applicable requirements. The table below illustrates structure only and is not a universal standard replacing specialist judgment:

| Level | Illustrative Consequence Description | Governance Approach |
|---|---|---|
| Low | No injury; minor inconvenience or unsafe condition detected and corrected immediately | Record and handle via routine procedures |
| Moderate | Potential minor injury or need for first aid; limited scope and exposure duration | Requires corrective action and control verification |
| High | Potential serious injury requiring medical treatment or lasting effects; may involve multiple people | Prioritize treatment, specialist review, and management oversight |
| Very High / Critical | Potential fatality, permanent disability, multiple casualties, or widespread safety consequences | Immediate escalation per procedure, apply stop thresholds or approved safeguards |

Definitions must be tailored to industry, laws, safety standards, and response procedures. Do not use this table unilaterally to decide whether an operation may continue or must stop. That decision belongs to authorized personnel and safety specialists under organizational rules.

### Selecting Credible Consequences

Assessors should consider the most severe consequence with a reasonable basis in the scenario, while documenting the conditions needed for it to occur. Avoid unsupported extreme scenarios, yet do not pick only the mildest outcome when safeguards could fail under plausible conditions.

### Never Merge Severity with Probability

Severity answers "if it happens, how bad are the consequences?" Likelihood answers "how frequently or easily could the event occur?" The two factors must be analyzed separately before combining per the organization's risk methodology. For consequences potentially involving death or severe injury, adhere to mandatory thresholds and domain safety principles rather than relying solely on multiplied scores.

## 7. Factors Modifying Safety Impact

### Degree of Automation

Automated systems act rapidly and at scale. If wrong data or commands are executed automatically without proper verification or limits, consequences can spread before human intervention. However, automation can also improve consistency and reduce errors when properly designed and verified.

### Detection and Response Time

An alert delayed by seconds, minutes, or hours can yield very different outcomes depending on the process. Determine maximum tolerable response times, alert recipients, and what happens when the primary channel fails.

### Degree of Information Dependency

If operators rely on a single information source without cross-verification, corrupted data directly skews decisions. Independent sources, clear fault indicators, and verification procedures can reduce impact.

### Environmental and Human Conditions

Night shifts, understaffing, noise, poor visibility, time pressure, fatigue, or hazardous environments can impair awareness and reaction. Assessments must reflect real conditions rather than assuming staff always have ample time and information.

### Independence of Protective Layers

Two standby systems are not truly independent if they share power, networks, identities, data, or vendors. A common cause can disable both. Verify independence, testing, and failover conditions.

### Exposure Scope and Duration

Headcount present, contact duration, proximity, evacuation capability, and access to assistance affect consequences. These factors must be evaluated by people who understand operations and the physical environment.

## 8. Safety Impact Across Asset and System Categories

### IT and Office Systems

Even ordinary IT systems can support safety activities: emergency contact lists, on-call rosters, occupational health records, fire alarm interfaces, or physical access management. Risk must be assessed by actual function rather than merely by an "office IT" label.

### Operational Technology (OT) and Industrial Control Systems

OT can control or monitor physical processes. Integrity of parameters, sensor states, and control commands can affect safe operation. Assessments require industrial operations and safety specialists to examine architecture, operating modes, interlocks, safe shutdown mechanisms, and loss-of-connectivity procedures.

### Healthcare and Care-Support Devices

Patient data, lab results, medication schedules, monitoring devices, and decision-support systems can affect care quality. Assess wrong data, missing data, and unavailable systems, alongside clinical downtime procedures and clinician authority.

### Building and Physical Safety Systems

Access control, elevators, ventilation, alarms, surveillance, and fire protection systems can relate to safety. Examine how a cyber incident or integration failure affects protective functions, evacuation capability, and on-site response.

### Emergency Services and Communications

Call routing, mapping, location data, and communication channels support rescue operations. Loss of availability or integrity can slow dispatch. Assess backup channels, offline operation capability, and information verification.

## 9. Analyzing Safety Impact Scenarios

A scenario should describe the path from cause to event and consequence, along with the protective layers capable of interrupting that chain.

### Analytical Structure

1. **Safety objective:** which people or safety conditions must be protected?
2. **Activities and assets:** which processes, data, systems, or devices support the objective?
3. **Causes or conditions:** which weaknesses, errors, changes, or behaviors create exposure?
4. **Event:** what could happen to information, systems, or protective functions?
5. **Impact pathway:** how does the event affect decisions, controls, alerts, or response?
6. **Consequences:** who could be affected, at what severity, and over what duration?
7. **Protective layers:** which measures prevent, detect, limit, or mitigate consequences?
8. **Evidence and assumptions:** what is verified, and what requires specialist confirmation?

### Risk Statement Template

> Due to [cause or condition], [event affecting information/system/function] could degrade [safety function or protective activity], leading to [consequences to people or environment] within [relevant scope or conditions].

Governance-level example:

> Because monitoring system alarm states can fall out of sync after configuration changes and independent verification procedures are not fully executed, operators may fail to recognize a hazardous condition in time, leading to delayed response activation and increased injury risk in the work area.

This statement must be verified with system owners, operators, and safety specialists. If independent interlocks or alarms can prevent the consequence, document and evaluate evidence of them rather than omitting them.

### Splitting Scenarios When Consequences Differ

A single event can lead to multiple consequence tiers: no injury, minor injury, or severe injury. If tiers depend on different conditions, document separate scenario branches and assumptions so credible severe consequences are not obscured.

## 10. Evaluating Controls and Safety Protective Layers

Safety controls must be evaluated alongside information security controls. The goal is to determine whether protective layers prevent the event, detect discrepancies, and mitigate consequences.

### Relevant Control Categories

- **Safety engineering controls:** interlocks, operating limits, safe-stop mechanisms, independent alarms, and safety-rated protective devices.
- **Information security controls:** access control, authentication, configuration protection, change control, logging, and access monitoring.
- **Procedural controls:** change approvals, pre-operation checks, independent verification, mode-transfer procedures, and exception management.
- **Human controls:** training, competency certification, shift handover, operating instructions, and stop-work authority upon spotting hazards.
- **Response controls:** alerting, evacuation, backup communications, rescue protocols, and drills.
- **Recovery controls:** maintenance, restoring verified configurations, pre-restart safety checks.

### Testing Independence and Fault Tolerance

A protective layer matters only if it functions when another layer fails. For example, if primary and backup alarms share a data source or power supply, one fault can disable both. Evaluate common causes, access privileges, configurations, power, networks, people, and vendors.

### Evaluating Design and Operating Effectiveness

Design assessment checks whether a control is capable of preventing or reducing consequences in the scenario. Operating effectiveness checks whether the control is executed properly, timely, across full scope, and backed by evidence. For critical safety functions, testing must be performed by competent personnel following domain procedures.

### Never Alter Safety Functions Unilaterally

Information security risk assessment is not grounds to disable, alter, or test physical safety functions unilaterally. Any change affecting safety systems must follow change management, hazard evaluation, and approval by authorized domain specialists.

## 11. Handling Potentially Severe Safety Impact

When a scenario can cause severe injury or death, the organization must apply corresponding escalation and safety management workflows. Handling must be directed by authorized personnel and safety specialists under site procedures.

Governance principles to consider:

- Clearly define safety accountability and operational decision authority.
- Route the scenario into domain safety hazard assessments when required.
- Establish alert thresholds, stop conditions, restricted operating conditions, and notification paths.
- Ensure backup procedures and emergency communications work when primary systems are unavailable.
- Verify protective measures do not depend entirely on a single failure-prone component.
- Document assumptions, conditions permitting continued operation, and approvers.
- Monitor residual risk and mandatory reassessment triggers.

If immediate danger to people exists, the priority is activating on-site safety response protocols and notifying authorized leaders. Continuing or halting operations must not be decided solely on an information risk score or by individuals lacking operational safety authority.

## 12. Coordination Between Information Security and Physical Safety

Risks often span multiple functions. Information security understands threats, vulnerabilities, identities, networks, and data; safety specialists understand hazards, operating conditions, exposure levels, and physical consequences. Both perspectives must be combined.

| Role | Contribution to Safety Impact Assessment |
|---|---|
| Process / Operations owner | Describes processes, operating conditions, users, and business consequences |
| Safety manager / specialist | Identifies hazards, severity, safety measures, and domain requirements |
| System / OT owner | Describes architecture, operating modes, dependencies, and control functions |
| Information security / Cybersecurity | Analyzes threats, vulnerabilities, access, changes, and security events |
| IT / OT operations | Provides configurations, logs, change history, redundancy, and recovery capabilities |
| Emergency response | Evaluates alerts, communications, evacuation, and rescue capabilities |
| Legal / Compliance | Verifies reporting, occupational safety, environmental, and contractual obligations |
| Risk owner | Monitors risk, actions, residual risk, and makes decisions within authority |
| Authorized leadership | Approves resources, risk acceptance, and operational decisions within delegated scope |

Do not hand the entire safety impact assessment solely to IT or information security teams. If the organization lacks appropriate specialists, document the assessment boundary and escalate for competent verification.

## 13. Recording Safety Impact in the Risk Register

Records must highlight consequences to people alongside information, operational, and financial impacts. The following fields may be documented:

| Field | Required Content |
|---|---|
| Safety objective | People, areas, or safety conditions requiring protection |
| Activity / asset | Related processes, systems, data, equipment, or services |
| Related hazard | Source or condition capable of causing harm |
| Scenario | Cause, event, impact pathway, and consequences |
| Potentially affected people | Employees, patients, customers, contractors, or community |
| Severity level | Well-founded consequence rating per approved scale |
| Exposure conditions | Duration, location, headcount, operating conditions, and ability to avoid danger |
| Protective layers | Safety controls, security controls, and response procedures |
| Evidence | Specialist reviews, tests, logs, drills, and incident records |
| Assumptions / limitations | Unverified items, missing data, and applicability conditions |
| Risk owner | Person accountable for managing the risk |
| Approval / escalation | Authorized roles and decision conditions |
| Residual risk | Consequence and likelihood remaining after controls |

### Separating Safety Impact from Other Impacts

One incident may simultaneously cause lost revenue, disruption, privacy breaches, and injury risk. Records should document each impact dimension separately so decision-makers do not overlook safety consequences when rolling up a single overall score.

### Recording Both Consequences and Evidence

Do not write merely "safety impact: high" without describing who could be affected, the impact pathway, and assessment rationale. If specialist review is pending, mark it clearly as a preliminary assumption and assign a verifier.

## 14. Practical Example: Loss of Alarm Information at a Manufacturing Facility

A manufacturing plant uses a monitoring system to display equipment states and alert on abnormal operating conditions. The monitoring system receives sensor data over an internal network and displays it on operator consoles. A misconfiguration or unauthorized access could display inaccurate data or prevent alerts from reaching the right personnel.

### Identifying Objectives and Assets

The objective is ensuring operators receive reliable information to respond to hazardous operating conditions. Related assets include sensors, industrial networks, monitoring servers, operator consoles, alarm data, administrative accounts, operating procedures, and area workers.

### Building the Scenario

Conditions may include unverified configuration changes, overly broad administrative privileges, or lack of cross-checking between primary alarms and independent signals. The event is wrong status display or lost alerts. The impact pathway is operators failing to recognize hazardous conditions or reacting slowly. Consequences may include increased exposure and injury risk.

Illustrative risk statement:

> Due to unverified monitoring system configuration changes and unclear independent alarm-checking procedures, hazardous states may not be displayed or delivered to operators on time, leading to delayed response and increased injury risk in the production area.

### Evaluating Protective Layers

A cross-functional team must verify alarm functions, backup mechanisms, safety interlocks, offline operation capability, shift handover procedures, and operator competency. Safety specialists determine credible consequences; OT teams verify design and configurations; information security evaluates access rights, changes, and logs.

### Identifying Actions and Evidence

Actions may include reviewing administrative privileges, enforcing change controls, checking alarm data integrity, verifying independent alert channels, and drilling response procedures. Every technical change must be evaluated and approved under facility safety workflows.

Evidence may include architecture diagrams, hazard logs, permission matrices, change approvals, alarm test results, logs, drill records, safety specialist sign-offs, and remediation records. Upon completion, the risk owner coordinates residual risk reassessment and submits to the proper authority.

## 15. Metrics and Monitoring for Safety Impact

Metrics should reflect the quality of protective layers and response readiness, not merely past incident counts.

| Aspect | Reference Metric | Meaning |
|---|---|---|
| Assessment coverage | Percentage of critical processes or systems assessed for safety impact | Shows scope examined |
| Accountability | Percentage of scenarios with assigned risk owner and safety specialist | Reduces ownership gaps |
| Protective layer checks | Percentage of safety inspections or tests completed on schedule | Tracks safeguard verification |
| Change management | Percentage of changes undergoing safety impact review pre-deployment | Reduces risk of changes degrading safety functions |
| Alerting and response | Time to detect, confirm, and escalate against approved targets | Assesses awareness and response capability |
| Drills | Percentage of emergency scenarios exercised and post-drill actions closed | Assesses operational readiness |
| Remediation | Number of overdue critical findings or safety actions | Highlights unresolved issues |
| Incidents and near misses | Trends in incidents, near misses, and unsafe condition reports | Detects warning signals before severe consequences occur |

Every metric requires a definition, scope, data source, frequency, owner, and escalation threshold. Never use low incident counts as sole proof that an environment is safe; near misses may simply go undetected or unreported.

## 16. Common Mistakes

**Equating safety with security.** Protecting data and systems does not automatically prove people are safe. Physical consequences and relevant safety functions must be identified.

**Assuming every cyber incident endangers human life.** An impact pathway from the event to safety functions and consequences must be demonstrated. Without a plausible pathway, do not exaggerate impact.

**Examining only financial or operational impacts.** An incident may cause minimal financial loss yet create severe injury risk. Assess safety impact separately.

**Confusing severity with likelihood.** Severe consequences do not mean an event is certain; low probability does not make consequences mild. Both factors must be analyzed separately.

**Assessing only normal operating flows.** Maintenance modes, lost connectivity, manual fallback, night shifts, and emergencies can alter exposure and response capability.

**Assuming standby systems are always independent.** Protective layers may share power, networks, identities, or vendors. Common causes must be verified and tested.

**Letting IT conclude safety consequences alone.** Technical teams supply system facts; hazard severity must be verified with safety specialists and operations experts.

**Using generic scales without definitions.** Terms like "high" or "critical" need industry-appropriate criteria and examples to prevent inconsistent interpretation across units.

**Ignoring near misses and warning signals.** Incidents without injury can still show weakening protective layers. Proper recording and analysis must be encouraged.

**Altering safety functions unilaterally during security remediation.** System changes can introduce new hazards. Follow change management and obtain authorized specialist approval.

## 17. Self-Check Questions

1. How does safety impact differ from impacts on confidentiality, integrity, and availability?
2. Distinguish hazard, threat, vulnerability, incident, and safety impact using one example.
3. Why must the impact pathway from an information incident to human consequences be described?
4. Name four factors that can modify the severity of safety impact.
5. Why must severity and likelihood be assessed separately?
6. A system has primary and backup alarms sharing the same data source. What risk must be examined?
7. Which roles should participate when assessing safety impact of an industrial system?
8. Why are near misses an important information source in safety risk governance?
9. What details must a risk register record to demonstrate that a safety impact assessment is well-founded?

## Conclusion

Impact on safety describes the consequences of a risk scenario on health, human life, and physical safety conditions. Assessments must identify safety objectives, related assets and activities, impact pathways from information incidents to protective functions, exposure levels, credible consequences, and control layers. Because consequences can be severe even at low probability, organizations must examine safety severity separately, collaborate with appropriate specialists, document evidence and limitations, and apply defined escalation paths and decision authorities. When integrated into the risk register, safety impact helps organizations prioritize protecting people alongside data, systems, and business operations.
