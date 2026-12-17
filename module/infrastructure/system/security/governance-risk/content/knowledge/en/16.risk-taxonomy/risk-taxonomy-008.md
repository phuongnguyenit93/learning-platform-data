# Emerging risk

An emerging risk is a risk that is forming, evolving rapidly, or not yet fully understood, yet has the potential to significantly affect an organization's objectives, assets, and operations. Risks may originate from new technologies, shifts in cybercriminal tactics, vendor dependencies, geopolitical volatility, regulatory changes, or a combination of factors. Early on, data is often sparse, signals are fragmented, and probabilities are hard to estimate; nonetheless, organizations must identify and monitor them before they materialize into incidents.

In information security risk governance, emerging risks must connect to the risk taxonomy, asset inventory, risk register, and decision-making mechanisms. Organizations need to know which signals are appearing, what scenarios could occur, which assets or services are affected, what would escalate the risk, and who is accountable for monitoring. The goal is not predicting the future with certainty, but spotting changes early enough to prepare, test controls, and adjust priorities.

## What characteristics define an emerging risk?

A risk is considered emerging when it exhibits one or more of these characteristics:

- **New or substantially altered:** a new technology, business model, threat, or dependency appears, or a familiar risk transforms into a different shape.
- **High uncertainty:** the organization lacks sufficient data to reliably estimate likelihood, impact, or pace of development.
- **Weak signals:** early indicators appear scattered across technical advisories, research, industry incidents, vendor changes, or user feedback.
- **Potential for rapid acceleration:** exploitation conditions, prevalence, or blast radius can shift faster than normal governance cycles.
- **Cascading impact:** risk can strike multiple systems, units, partners, or supply chains concurrently.
- **Unclear accountability:** owners, controllers, or response mechanisms are unclear because the risk crosses existing organizational boundaries.

Not every new technology constitutes an emerging risk. A technology is merely a driver of change; risk must be articulated via a scenario capable of affecting specific objectives. Conversely, a previously known risk can re-emerge if its scale, speed, or exploitation method shifts dramatically.

## Distinguishing emerging risk, known risk, and incident

These concepts are connected yet must be separated to apply the right management approach:

- **Known risk:** scenario and controls are relatively clear and can be assessed and tracked within standard risk management workflows.
- **Emerging risk:** scenario is forming or mutating; details, impact levels, and treatments remain uncertain. Requires signal monitoring, assumption updates, and scenario-based assessment.
- **Issue:** an existing condition or weakness requiring remediation, such as an unpatched system or misconfigured permissions.
- **Incident:** an event that has occurred and requires detection, response, recovery, and investigation under incident workflows.
- **Trend:** an observable directional shift, which may signal an emerging risk without independently describing a full risk scenario.

A new signal can transition across states. For example, research into a novel attack technique begins as a signal; once technical proof shows applicability to organizational systems, it becomes a risk scenario needing analysis; once a specific weakness is confirmed on an asset, it is managed as an issue; if exploited, the organization invokes incident response.

## Categories of emerging risk sources

Emerging risks frequently appear at intersections of technology, people, processes, and the external environment. A taxonomy may organize them into the following categories:

| Category | Example signals or changes | Potential information security impacts |
|---|---|---|
| New technology | Generative AI, autonomous agents, quantum computing, IoT devices, or new architectures | Data leakage, unexpected behavior, shifts in authentication, encryption, or monitoring models |
| Threats and attack techniques | Novel exploitation techniques, attack automation, identity abuse, or data extortion | Increased intrusion likelihood, credential theft, lateral movement, and disruption |
| Supply chain and third parties | New subcontractors, code libraries, SaaS tools, or infrastructure concentration | Cascading risk, loss of data control, service outage, or missing evidence |
| Geopolitics and regulatory landscape | Sanctions, export restrictions, regulatory shifts, or data residency rules | Vendor unavailability, conflicting obligations, changes in data locations and flows |
| Business and operating models | Remote work, open APIs, partner integrations, process automation | Expanded attack surface, broader privileges, dependency on external services |
| People and society | Personalized phishing, voice/video deepfakes, shifting user behaviors | Fraud, account takeover, approval manipulation, data disclosure |
| Physical and environment | Power outages, natural disasters, component shortages, data center disruptions | Loss of availability, supply chain disruption, degraded recovery capability |

These categories serve as a reference classification structure. Tailor them to industry, geography, data types, services, and real dependencies. One risk can carry multiple tags; for example, an incident at an AI vendor may simultaneously span technology, third-party, data, and legal categories.

## Detecting early signals

Identification starts with horizon scanning: systematically tracking internal and external changes that could affect the organization across varying timeframes. Sources may include:

- advisories from incident response bodies, regulators, and specialist organizations;
- vulnerability feeds, security bulletins, research, and technical analyses;
- disclosed incidents across the industry, partners, or supply chain;
- vendor announcements regarding product, term, service region, and subcontractor changes;
- internal testing, drill, audit, and monitoring results;
- feedback from employees, engineering, operations, customer support, and procurement;
- changes in contracts, laws, standards, and customer demands;
- adoption trends of new technologies or data practices across units.

Never rely on a single source. A vendor advisory alone is insufficient to conclude exposure; cross-check against architecture, asset inventories, deployed versions, and operational data. Conversely, the absence of formal alerts does not prove a risk does not exist.

Signals should be logged minimally with discovery date, source, description, reliability, potentially affected scope, intake owner, and next verification step. Establish channels for staff or operations teams to flag signals so subtle shifts do not go unnoticed.

## Emerging risk assessment process

A workflow can follow these steps:

1. **Ingest signals:** record changes, events, trends, or intelligence that could generate risk.
2. **Screen:** determine whether the signal relates to organizational objectives, assets, data, industry, or obligations; filter duplicates or unsubstantiated noise.
3. **Construct scenario:** describe the risk source, potential event, enabling weaknesses or conditions, affected assets, and consequences.
4. **Analyze uncertainty:** separate what is known, what is unknown, current assumptions, and what additional data is needed.
5. **Assess severity and velocity:** examine likelihood, impact, onset timeframe, propagation speed, interconnectedness, and reversibility.
6. **Select response:** decide among monitoring, deeper research, piloting controls, mitigation, avoiding activity, or escalating for decision.
7. **Assign owner and indicators:** define accountable person, early warning indicators, action thresholds, and review schedule.
8. **Update records:** promote the risk into the standard risk register once mature, or retain tracking in an emerging risk register with clear status and deadlines.

```mermaid
flowchart TD
    A[Internal or external signal] --> B[Log and verify source]
    B --> C{Relevant to objectives/assets?}
    C -->|No| D[Archive reference or close signal]
    C -->|Yes| E[Construct risk scenario]
    E --> F[Assess uncertainty, impact, and velocity]
    F --> G[Select response and early indicators]
    G --> H[Assign owner and review cadence]
    H --> I[Monitor signals and update assumptions]
    I --> J{Risk clarified or materialized?}
    J -->|Clarified| K[Move to standard risk register]
    J -->|Became incident| L[Activate incident response process]
    J -->|Still uncertain| I
```

Screening must not hinge solely on trend popularity. Evaluate relevance to the organization and potential consequences. A lightly publicized signal affecting a single-source vendor for a critical service may matter far more than a widely discussed trend unrelated to organizational assets.

## Describing scenarios and assessing uncertainty

Risk scenarios must be concrete enough to drive decisions. A useful pattern is:

**Because of [source or condition], [event] may occur to [asset/service], leading to [consequence to objectives].**

Example: “Because development teams use an unvetted external AI service, source code and internal data may be transmitted to the vendor, leading to information exposure, breach of confidentiality commitments, and loss of data control.” This scenario establishes source, event, asset, and consequence; the organization can then investigate active tools, transmitted data types, service terms, retention rights, and blocking capability.

For emerging risks, separate:

- **Signal reliability:** is the source credible, verifiable, and directly relevant?
- **Scenario uncertainty:** how well does the organization understand the occurrence mechanism and prerequisites?
- **Potential impact severity:** how severely could consequences strike customers, data, services, legal standing, or reputation?
- **Development horizon:** could the risk materialize in days, months, or years?
- **Propagation speed:** once conditions align, how many assets or stakeholders could be hit?
- **Detectability and reversibility:** can the organization spot it early, limit blast radius, or return to a safe state?

Avoid assigning falsely precise probabilities when data is scarce. Use qualitative bands, estimate ranges, or low/baseline/high scenarios alongside confidence ratings. Composite scores must carry stated assumptions, because a catastrophic-impact risk with unclear probability can be understated if scores are multiplied mechanically.

## Early warning indicators and action thresholds

Early warning indicators are observable signs that risk conditions are shifting. Indicators do not necessarily prove an incident occurred; they signal that the organization needs to verify, heighten monitoring, or consider action.

| Scenario | Trackable early indicators | Example action threshold |
|---|---|---|
| Critical vendor instability | Outage duration, SLA shifts, repeat incidents, financial alerts, or ownership changes | Trigger dependency review and fallback planning when metrics breach SLAs or continuity warning signs appear |
| AI misuse and data leakage | Traffic volume to AI services, detected sensitive data types, count of unapproved tools | Block or mandate review when sensitive data is detected moving to unauthorized services |
| Rising identity attacks | Anomalous login attempts, repeated MFA prompts, new privileged accounts, unusual access behavior | Increase monitoring, verify accounts, and review privileges when thresholds are crossed |
| Changing legal obligations | Draft bills, issuance notices, effective dates, and transition mandates | Open impact assessment once rules are issued or official deadlines appear |
| Software supply chain risk | Unprovenanced dependencies, library advisories, version exposure | Scope and prioritize remediation when components sit in critical products or environments |

Every indicator needs a definition, data source, cadence, monitor owner, threshold, and corresponding action. Thresholds must fit context; never copy numbers from other organizations without checking detection capacity and risk appetite. Distinguish leading indicators from lagging indicators reflecting past incidents.

## Managing the emerging risk portfolio

Organizations may keep a dedicated emerging risk register or a status zone inside the existing risk register. The aim is tracking uncertain risks without losing links to overall risk management.

A record should contain these fields:

| Field | Content |
|---|---|
| Risk ID and name | Stable identifier and short descriptive title |
| Taxonomy category | Technology, threat, third-party, legal, people, physical, or related category |
| Signal and source | Detection info, source, date, and reliability |
| Scenario | Source, event, asset, conditions, and consequence |
| Affected scope | Units, systems, data, vendors, and dependent services |
| Uncertainty level | Known facts, assumptions, and missing info |
| Impact and timing | Potential consequences, development horizon, and propagation speed |
| Early indicators | Monitored data, thresholds, and actions |
| Owner | Person accountable for assessment, monitoring, and escalation |
| Response and status | Monitor, research, pilot, mitigate, escalate, or close |
| Review date | Next update date and review triggers |

Once sufficient evidence enables stable assessment, transfer the risk to the standard risk register with an owner, inherent risk rating, current controls, treatment plan, and residual risk. If the risk materializes into an incident, keep the risk record to track causes and lessons, while immediate handling follows incident response procedures.

## Choosing responses under incomplete information

Organizations do not always need a massive control project the moment a signal arrives. Responses should be proportionate to potential impact, reliability, development timeline, and cost of delay.

- **Targeted monitoring:** gather more data, verify sources, and track indicators on clear timelines.
- **Research or piloting:** run proofs of concept, test in isolated environments, evaluate vendors, or simulate scenarios.
- **Prepare contingency plans:** draft fallback plans, alternative vendor options, response playbooks, or recovery capabilities.
- **Reduce early exposure:** constrain data, privileges, connections, or usage scope pending full assessment.
- **Avoid activity:** pause or forego an activity when potential consequences breach acceptable bounds.
- **Escalate for decision:** bring risks to leadership or governance bodies when impact exceeds appetite, spans multiple units, or demands resources beyond delegated authority.

Monitoring never means indefinite delay. Every monitoring decision requires an owner, assumptions, indicators, review deadlines, and action triggers. If signals strengthen, impacts grow, or reaction windows shrink, the organization must re-assess.

## Integrating into governance and risk taxonomy

Emerging risks must feed into existing forums and workflows so leadership can decide. Governance mechanisms should specify:

- who receives and screens signals;
- who holds authority to open an emerging risk record;
- who verifies, analyzes, and updates scenarios;
- when to transition from monitoring to treatment or executive reporting;
- how records link to assets, obligations, vendors, and the risk register;
- how evidence, assumptions, and decisions are retained;
- review cadence for the emerging risk portfolio.

Executive leadership can review the portfolio on a set cycle, while fast-moving risks need out-of-cycle alerting mechanisms. Oversight bodies require reports on risks capable of affecting strategy, critical services, obligations, or approved appetite.

A taxonomy must be stable enough for longitudinal comparison yet flexible enough to add new categories. When adding categories, define classification rules and links to existing groups. Never create a new category solely because a buzzword is trending; prove it improves analysis, accountability assignment, or decision-making.

## Example: emerging risk from external AI service adoption

A software development firm notices multiple teams using external AI tools to summarize documents, write code, and analyze data. Initially, adoption occurs ad hoc and remains outside the vendor inventory. This is a signal warranting assessment because proprietary data and code may leave organizational boundaries.

Information security gathers evidence from proxy logs, staff surveys, app inventories, and vendor terms. After verification, the team writes a scenario: staff may submit source code, customer data, or credentials into unvetted services; submitted data may be retained or used under unassessed terms.

The risk owner collaborates with legal, procurement, engineering, and data protection to identify active tools, processed data types, retention terms, data locations, access rights, and deletion mechanisms. Pending full assessment, the organization issues interim rules on prohibited data, provides an approved AI workspace, and increases usage monitoring.

Indicators include count of unapproved AI tools, sensitive data detections in traffic, percentage of teams completing vetting, and vendor term changes. Once sufficient facts exist, the organization updates risk records, decides which tools are permitted, mandates controls, and assigns periodic review accountability. If unauthorized data submission is discovered, the organization handles it under incident procedures and applicable notification duties.

This example shows how a technology signal becomes an enterprise risk once anchored to assets, data, vendors, and concrete scenarios. Early tracking buys time to verify facts and limit exposure before spread accelerates.

## Common mistakes

- **Following news alone:** collecting articles without tying signals to organizational assets, scenarios, and decisions.
- **Labeling every new technology a risk:** confusing a trend with a scenario causing concrete impact.
- **Demanding exact probabilities prematurely:** fabricating precision when data and assumptions are missing.
- **Examining immediate impact only:** overlooking propagation speed, dependencies, and cumulative harm.
- **Omitting an owner:** logging signals with nobody accountable for verifying and tracking them.
- **Monitoring without thresholds:** unclear what conditions trigger action or escalation.
- **Isolating emerging risks from core systems:** failing to connect them with assets, obligations, budgets, and the risk register.
- **Failing to update as context shifts:** keeping stale scenarios and assumptions despite changed signals.
- **Waiting for an incident:** missing chances to bound exposure or prepare fallback plans.

## Emerging risk management self-check

When evaluating an emerging risk, confirm that signals have clear sources and dates; relevance to objectives and assets has been checked; scenarios articulate source, event, and consequence; known facts, assumptions, and uncertainties are separated; impact, development speed, and propagation are assessed; an owner, early indicators, thresholds, and review schedule exist; monitoring or mitigation decisions carry deadlines and escalation triggers; records link to taxonomy, assets, and obligations; and transition paths exist into the standard risk register or incident workflow as situations evolve. If an organization holds only a list of trends without explaining which assets face impact or who acts when thresholds breach, its emerging risk process is insufficient to support decisions.
