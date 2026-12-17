# Risk Interdependency — Dependencies Between Risks

Risks in an organization rarely appear in isolation. An information security incident can simultaneously affect multiple systems, disrupt business processes, cause data loss, trigger legal obligations, and erode customer trust. A shared vendor, identity platform, or data center can also become a nexus causing multiple risks to rise together when a single component fails. If each risk is evaluated independently, the organization may underestimate combined impact and overlook propagation paths.

**Risk interdependency** is the relationship of dependency, interaction, or covariance among two or more risks, in which an event, change, or exposure level of one risk can affect the likelihood, impact, timing, or controllability of another risk. Understanding these relationships helps the organization aggregate risks realistically, identify concentration points, anticipate cascading impacts, and prioritize treatments effective across multiple risks.

In information security governance, interdependency analysis connects the Risk Register with system architecture, data flows, vendors, business processes, shared controls, and continuity plans. The results help leadership understand why a seemingly localized weakness can create enterprise-wide impact, while supporting investment decisions and overall risk monitoring.

## Learning Objectives

After this lesson, learners will be able to:

- Explain risk interdependency and its role in risk aggregation.
- Distinguish causation, correlation, conditional dependency, and common-cause events.
- Identify dependency patterns across technology, data, operational, vendor, and people risks.
- Build dependency maps and matrices between risks.
- Analyze propagation, cascading, concentration, and simultaneous risks.
- Select qualitative, semi-quantitative, or quantitative methods suited to risk aggregation.
- Identify biases caused by independence assumptions, mechanical score summation, or impact double-counting.
- Use analytical outputs to prioritize controls, assign accountability, and report for governance.

## 1. What Is Risk Interdependency?

One risk can affect one or more other risks through shared assets, processes, data, vendors, people, or controls. When risks have such relationships, evaluating each risk individually does not fully reflect how they interact.

For example, an organization uses the same identity platform for transaction systems, email, cloud environments, and administration tools. The risk of identity account compromise does not affect just one application. If a privileged account is compromised, an attacker can access multiple systems, disable monitoring, exfiltrate data, and disrupt services. Unauthorized access, data loss, disruption, and failure to detect incidents are linked through a shared component.

Risk interdependency can exist along multiple dimensions:

- One event increases the likelihood of another risk occurring.
- One risk increases the impact severity of another risk.
- Two or more risks are influenced by the same root cause.
- Risks form a chain of events where the outcome of a prior risk becomes the cause or condition for a subsequent risk.
- Multiple risks depend on the same resource, vendor, or control.
- A treatment reduces one risk but may increase or create another risk.

Interdependency analysis helps answer the question: "If this risk occurs or changes, which other risks will be affected, through what mechanism, and over what timeframe?"

## 2. Distinguishing Correlation and Causation

Two risks may frequently appear together, yet that alone does not prove one risk causes the other. Distinguishing correlation from causation is critical to avoid drawing wrong conclusions.

### Correlation

Correlation describes the degree to which two variables change together. Positive correlation indicates they tend to rise or fall in the same direction; negative correlation indicates one tends to rise when the other falls. Statistical correlation does not by itself prove a causal mechanism.

For example, the number of security alerts and recorded incidents may increase together. This could result from increased attack activity, or from better monitoring enabling the organization to detect more events.

### Causation

Causation describes a mechanism by which one event or condition contributes to causing another event or impact. For example, sharing administrative accounts can allow an attacker to move laterally across systems after compromising an account.

To establish causation, look for mechanisms, temporal sequence, technical evidence, and alternative causes. Do not rely solely on two incidents appearing at the same time.

### Conditional Dependency

A risk may increase only when another condition already exists. For example, the likelihood of ransomware disrupting all services rises sharply if backup admin accounts share the same identity domain as the production environment. If the identity domain is compromised, backups can also be modified or deleted.

### Common Cause

Two risks may not cause each other yet arise from a single cause. For example, a regional power outage can simultaneously affect the primary data center, network links, and operations office. Analyzing each device incident individually can cause the organization to miss the common cause.

| Relationship | Meaning | Information Security Example |
|---|---|---|
| Correlation | Two variables change together; cause not yet established | Alerts and incidents increase during the same period |
| Causation | One event contributes to producing another event | Compromised account leads to unauthorized access |
| Conditional dependency | Risk rises when a condition already exists | Ransomware affects backups too if sharing an admin domain |
| Common cause | One factor impacts multiple risks | Identity provider outage causes multiple services to halt |

## 3. Common Types of Dependencies

### Technical Dependencies

Multiple applications may share operating systems, libraries, cloud platforms, networks, DNS, identity services, logging systems, or databases. A vulnerability or incident in a foundational component can affect many services above it.

### Data Dependencies

Processes may share a data source, data warehouse, or integration interface. Inaccurate, unauthorizedly modified, or unavailable data at a shared source can propagate to reports, decisions, and transactions across multiple units.

### Business Process Dependencies

One process may require outputs from another process. For example, customer authentication depends on the identity system; payment processing depends on the payment gateway; incident response depends on communication and approval workflows. When one step is disrupted, downstream steps may stall.

### Vendor and Supply Chain Dependencies

Multiple services may use the same cloud provider, authentication service, network provider, or support vendor. A vendor's risk can become a concentration risk across many services within the organization.

### People and Skills Dependencies

Multiple systems may rely on a small group of specialists or a single individual holding administrative privileges. When personnel are absent, leave the organization, or are unavailable for response, multiple operational and recovery risks can rise simultaneously.

### Control Dependencies

Multiple risks may be mitigated by the same control, such as an MFA platform, centralized monitoring system, change approval process, or backup mechanism. If a shared control fails, multiple risks can increase at once.

### Financial and Resource Dependencies

Risk treatment programs may compete for the same budget, staffing, or maintenance windows. Prioritizing one project may delay treatments in another area. When multiple incidents occur concurrently, the response team and recovery resources can also become overloaded.

### Legal and Reputational Dependencies

A data incident can simultaneously trigger notification obligations, investigations, complaints, contract disputes, and customer backlash. These impacts can increase cost, handling time, and disruption severity.

## 4. Propagation, Cascading, and Domino Effects

### Propagation

Propagation occurs when an impact or risk state transmits from one component to another via connectivity, access privileges, data flows, or business dependencies.

For example, an attacker compromises an email account, uses email to reset the identity system password, then accesses the cloud environment and exfiltrates data. The initial email incident propagates to identity, infrastructure, and data.

### Cascading Risk

Cascading risk arises when the consequences of one event trigger or worsen subsequent events. For example:

1. The identity provider goes down.
2. Employees cannot access operational tools.
3. The response team cannot approve emergency changes.
4. Service recovery time is prolonged.
5. The organization fails to meet customer commitments.

### Domino Effect

The domino effect occurs when an initiating incident creates a sequential chain of impacts, sometimes far beyond the initial system. In digital environments, propagation speed can be rapid due to automation, broad connectivity, and interconnected privileges.

### Cumulative Impact

Multiple small events can accumulate into a major impact. For instance, brief vendor outages can create transaction backlogs, increase manual workload, and drive up operational errors. Each individual outage may fall below severe thresholds, yet cumulative impact over time exceeds tolerance levels.

When analyzing propagation, consider sequence, time lag, triggering conditions, isolation capability, and points where the organization can break the chain.

## 5. Concentration Risk and Single Points of Failure

### Concentration Risk

Concentration risk emerges when multiple services, assets, or processes depend on the same vendor, platform, region, technology, or personnel group. Concentration can bring cost and operational efficiency, but increases blast radius when the shared component fails.

For example, an enterprise runs multiple critical applications in the same cloud region and shares one identity system. If that region or identity service suffers a widespread outage, many services may be affected together.

### Single Point of Failure

A single point of failure is a component whose failure prevents a service or group of services from continuing to operate at the required level. A single point of failure may be hardware, an administrative account, a vendor, a network link, a person with specialized skills, or an approval workflow.

### Hidden Dependencies

Two seemingly independent systems may share a rarely recognized dependency. For example, production and backup environments may have separate servers yet share administrative identities, configuration management systems, or network providers.

### How to Detect

- Cross-check architecture diagrams against service and asset catalogs.
- Trace tier-1 vendors and underlying subcontractors.
- Inspect shared fault domains, deployment regions, and network circuits.
- Review shared accounts, privilege groups, and identity services.
- Examine personnel dependencies, approval workflows, and response resources.
- Test scenarios where a shared component is lost or compromised.

## 6. Relationship Between Controls and Risk Dependencies

Controls can reduce multiple risks at once, yet can also become a shared point of dependency.

For example, a centralized monitoring system helps detect anomalous access across many applications. If that system stops receiving logs or its admin account is compromised, multiple risks become harder to detect. When evaluating control effectiveness, consider both the control's own risks and the spillover impact if the control fails.

### Shared Preventive Controls

Examples: MFA, identity management, network segmentation, standard configurations, and patch management. Failures in a shared platform or process can weaken prevention across many systems.

### Shared Detective Controls

Examples: SIEM, endpoint monitoring, cloud alerting, and intrusion detection systems. Evaluate coverage, data quality, admin privileges, and ability to operate independently when primary systems experience an incident.

### Shared Responsive and Recovery Controls

Examples: incident response teams, backup systems, crisis management platforms, and emergency communication channels. When multiple incidents happen together, shared capacity can be overwhelmed.

### Side Effects Caused by Controls

A new control can introduce dependencies or other risks. For instance, centralizing all access through one identity platform improves management, but without an independent emergency access mechanism, an identity outage can disrupt the response process itself.

Therefore, when deploying controls, evaluate both risk reduction benefits, newly introduced risks, and additional dependency levels.

## 7. Modeling Dependencies Between Risks

Modeling helps represent complex relationships in a structured manner. Two common tools are dependency matrices and risk network maps.

### Dependency Matrix

A matrix records pairs of risks and the relationship type between them. Labels such as the following can be used:

- C: evidenced causal relationship.
- D: technical or business dependency.
- S: common cause.
- K: shared control.
- T: observed correlation, mechanism not yet established.

One risk can have multiple relationship types with another risk. Note the mechanism, impact direction, and evidence.

| Risk A | Risk B | Relationship | Impact Mechanism |
|---|---|---|---|
| Identity account compromise | Unauthorized cloud access | C/D | Compromised account holds access rights to cloud environment |
| Cloud provider outage | Customer service downtime | D/C | Business service depends on provider infrastructure |
| Loss of monitoring system | Delayed intrusion detection | K/C | Multiple systems share collection and alerting platform |
| Shortage of response specialists | Prolonged recovery time | D | Multiple workflows depend on the same specialist team |
| Rising alert volume | Rising recorded incident count | T | Both may be influenced by attack levels or detection coverage |

A matrix is a screening tool. For critical risks, detail mechanisms, evidence, timing, and dependency severity.

### Risk Network Map

A network map represents risks or components as nodes and relationships as edges. It can express:

- Nodes: risks, assets, services, vendors, controls, or objectives.
- Edges: dependency, causation, impact amplification, sharing, or propagation.
- Arrows: direction of influence where identified.
- Edge labels: relationship type, strength, timing, or confidence level.

A simple diagram:

```mermaid
flowchart TD
  A["Identity account compromise"] --> B["Unauthorized access to cloud environment"]
  B --> C["Customer data leak"]
  B --> D["Service configuration modification"]
  D --> E["Service disruption"]
  F["Centralized monitoring degraded"] --> G["Delayed detection and response"]
  G --> C
  G --> E
  H["Cloud provider"] --> B
  H --> E
```

The diagram only illustrates possible mechanisms. In actual assessments, verify connections, access privileges, and triggering conditions; do not assume every arrow carries equal probability or impact.

### Network Metrics

For large networks, several concepts help identify important nodes:

- **Degree:** number of direct connections of a node. High-degree nodes can influence many components.
- **Betweenness:** extent to which a node lies on paths between other nodes. Such nodes may be propagation bridges or critical control points.
- **Centrality:** group of measures capturing a node's position and influence in the network.
- **Cut set:** set of components whose simultaneous failure can disrupt an objective or service path.

Network metrics help prioritize review, but do not replace impact assessment and operational evidence. A node with many connections is not necessarily high risk if isolation and redundancy are strong.

## 8. Risk Interdependency Analysis Process

A process can be implemented in nine steps.

### Step 1: Define Objectives and Scope

Clarify whether dependencies are being analyzed for the whole organization, a service, a risk group, a project, or a scenario. Define the timeframe and the decision to be supported.

### Step 2: Gather Identified Risks

Collect the list of risks, scenarios, assets, owners, risk ratings, controls, and treatment statuses within authorized scope. Standardize names and definitions so the same risk does not appear repeatedly under different names.

### Step 3: Identify Components and Dependencies

Cross-reference risks with shared assets, applications, data, processes, vendors, personnel, and controls. Interview owners regarding direct and indirect dependencies.

### Step 4: Determine Relationship Types

Distinguish causation, correlation, conditional dependency, common cause, and shared controls. Document impact direction and mechanisms.

### Step 5: Assess Dependency Severity

Examine the criticality of the shared component, replaceability, isolation capability, propagation speed, and backup independence. Qualitative scales or defined scores may be used.

### Step 6: Build Combined Scenarios

Develop scenarios where one event triggers multiple risks, multiple events occur concurrently, or a shared control fails. Identify sequence, conditions, and cumulative impact.

### Step 7: Aggregate Risk Levels

Select a method suited to the data and objectives. Avoid mechanically summing individual risk scores; consider correlation, common cause, cascading impacts, and potential consequence overlap.

### Step 8: Prioritize and Propose Treatments

Identify concentration nodes, propagation paths, single points of failure, and controls impacting multiple risks. Propose reducing dependencies, increasing redundancy, segmenting, diversifying, or improving recovery capability.

### Step 9: Document and Monitor

Save maps, matrices, assumptions, data sources, results, owners, and actions. Review when architecture, vendors, data flows, or shared controls change.

## 9. Methods for Assessing and Aggregating Dependencies

Not every organization has sufficient data for quantitative modeling. Choose a method suited to complexity, criticality, and data quality.

### Qualitative

Experts and owners jointly identify dependency type, impact direction, propagation severity, and isolation capability. Low, medium, and high labels with concrete descriptions may be used. Suitable for initial screening or when historical data is limited.

### Semi-Quantitative

Assign scores for dependency severity, node criticality, number of affected services, replaceability, and recovery time. Matrices can prioritize links needing deeper analysis. Publish calculation rules and avoid treating ordinal scores as quantities that can be arbitrarily summed.

### Scenario Analysis

Describe an initiating event and the subsequent chain of impacts. Useful when assessing ransomware, vendor loss, identity compromise, or shared infrastructure outages.

### Common-Cause Analysis

Identify risks that can be triggered together by a single factor such as power outage, widespread misconfiguration, vendor outage, update failure, or identity outage. Fault trees, event trees, or cause diagrams can illustrate paths.

### Quantitative Modeling

When appropriate data exists, probability distributions, covariance matrices, Monte Carlo simulations, Bayesian networks, or scenario-based loss models can estimate combined impact distributions. State assumptions regarding distributions, correlations, conditions, and data reliability.

### Stress Testing and Reverse Stress Testing

Stress testing examines plausible combinations of adverse conditions. Reverse stress testing starts from an unacceptable outcome, then identifies combinations of dependencies and events capable of leading to that outcome. Both help uncover systemic risks that node-by-node assessment can miss.

## 10. Quantitative Principles in Risk Aggregation

When quantitative data is available, understand how dependency affects total loss.

Suppose total loss from two risks is:

\[
L = L_1 + L_2
\]

The expected value of total loss equals the sum of expectations if the variables have finite expectations:

\[
E[L] = E[L_1] + E[L_2]
\]

However, the variance of total loss depends on covariance:

\[
\operatorname{Var}(L)
= \operatorname{Var}(L_1) + \operatorname{Var}(L_2)
+ 2\operatorname{Cov}(L_1,L_2)
\]

And:

\[
\operatorname{Cov}(L_1,L_2)
= \rho_{12}\sigma_1\sigma_2
\]

Where \(\rho_{12}\) is the correlation coefficient, and \(\sigma_1\) and \(\sigma_2\) are the standard deviations of each risk's loss.

This demonstrates that assuming independence can distort total volatility and tail loss levels. Under positive correlation, overall volatility can be higher than under independence. Under negative correlation, some volatility may offset, though one should not assume offsetting always holds during a crisis.

### Simple Example

Two services have individual expected losses of 100 and 150 units, respectively. Total expected loss is 250 units whether the two risks are independent or not. However, the probability of both incurring large losses simultaneously and the variance of total loss will change according to their relationship.

If both depend on the same vendor, a vendor outage can increase the likelihood of simultaneous occurrence. If the organization assumes independence, the model may underestimate the probability of an event affecting both services.

### Limitations of Correlation

Linear correlation coefficients do not fully describe dependency in extreme situations. Two risks may have low correlation under normal conditions yet surge together when the market, infrastructure, or a vendor suffers a severe shock. This is why tail dependence, stress scenarios, and common causes must be analyzed.

### Do Not Sum Ordinal Scores as Measurement Quantities

If risks are scored on a low, medium, high scale or 1–5 points, summing scores does not automatically have statistical meaning. Adding scores can obscure relationships and produce inconsistent results. Use defined aggregation rules, dependency matrices, or scenario analysis.

## 11. Avoiding Double-Counting and Aggregation Biases

When aggregating multiple risks, an organization can inadvertently count the same impact multiple times.

### Double-Counting the Same Consequence

An incident disrupting CRM may be logged under system risk, vendor risk, and operational risk. If all three records add the full disruption loss, aggregation will inflate the impact.

### Splitting One Scenario into Multiple Risks Without Relationships

For instance, account compromise, unauthorized access, and data leakage may be stages within one scenario. Without describing sequence and conditions, the organization might evaluate them as three independent events.

### Merging Risks of Different Nature

Two risks both affect data yet differ in cause, likelihood, and treatment measures. Merging them into an overly broad record can lose information about owners and controls.

### Assuming Independence When Shared Dependencies Exist

Multiple systems sharing a vendor, identity, or power source must be reflected in the model. Otherwise, joint probability or propagation impact can be underestimated.

### Assuming Fixed Correlation

Relationships can shift over time, under load, with control states, and during crises. A historical correlation coefficient should not be used without checking applicability conditions.

### Omitting Uncertainty

Sparse incident data, architectural changes, or missing vendor information can make results uncertain. Record estimation ranges, assumptions, and limitations rather than presenting a single figure as exact truth.

## 12. Assessing the Importance of Dependencies

Not every connection carries the same importance. They can be evaluated along these dimensions:

| Assessment Dimension | Question |
|---|---|
| Blast radius | If the component fails, how many services, assets, or units are affected? |
| Criticality | Are dependent services critical to customers or obligations? |
| Replaceability | Can the organization switch to another vendor or component? |
| Recovery time | How long does it take to recover or fail over? |
| Isolation capability | Can an incident be prevented from spreading to other components? |
| Degree of independence | Do backups share fault domains, identities, or vendors? |
| Evidence | Has the dependency been tested or is it based only on diagrams and assumptions? |
| Concentration level | Do multiple services depend on a single node? |

Dependencies can be classified as low, medium, high, or critical, provided criteria are defined. Critical dependencies typically have a wide blast radius, low replaceability, difficulty isolating, or impact on essential services and obligations.

## 13. Treating and Mitigating Dependency Risks

Once critical dependencies are identified, the organization can choose one or more measures.

### Reduce Concentration

Diversify vendors, deployment regions, connectivity channels, or data sources. Evaluate costs, operability, and newly introduced risks when increasing vendor count.

### Build Independent Redundancy

Design redundancy in a separate fault domain, segregating administrative identities, networks, and access privileges. Test failover to confirm redundancy actually works when the primary component fails.

### Segment and Limit Propagation

Segment networks, segregate privileges, restrict data flows, and apply least privilege to reduce the likelihood of incidents spreading to other systems.

### Reduce Reliance on Shared Controls

Design monitoring, authentication, or backup mechanisms with fallback options; ensure safe emergency procedures exist when the shared platform is unavailable.

### Improve Concurrent Response Capacity

Exercise multiple simultaneous incidents, prepare backup teams, delegate decision authority, and ensure independent communication channels. Account for workload when multiple units need support simultaneously.

### Manage Vendor Dependencies

Assess supply chains, access rights, incident notification, data export capability, exit plans, and reliance on subcontractors. Contracts must support monitoring and recovery, though they do not replace practical testing.

### Strengthen Detection and Chain-Breaking Capability

Set alerts for lateral movement, widespread configuration changes, anomalous access, and shared component errors. Define decision triggers to isolate services or revoke privileges before impact spreads.

## 14. Integrating Interdependency into the Risk Register

The Risk Register should capture relationships between risks rather than only logging each risk separately.

Fields that can be added:

- Related risk IDs.
- Relationship type: causation, dependency, common cause, shared control, or correlation.
- Direction of impact.
- Shared component or dependency source.
- Mechanism and triggering conditions.
- Dependency criticality level.
- Evidence and data sources.
- Confidence level and assumptions.
- Combined scenario and cumulative impact.
- Measures to reduce dependency or break the chain.
- Accountable tracking owner.

### Example Dependency Record

| Field | Illustrative Content |
|---|---|
| Relationship ID | DEP-007 |
| Source risk | Identity administrator account compromise |
| Impacted risks | Unauthorized cloud access; data leak; service disruption |
| Relationship type | Technical dependency and causal relationship |
| Mechanism | Shared administrative privileges across multiple platforms |
| Triggering condition | Privileged account is compromised |
| Severity | Critical |
| Existing controls | MFA, login monitoring, privilege approval |
| Gaps | Emergency privileges and backup environment still depend on the same identity |
| Actions | Segregate admin domains, test emergency access, and review privileges |
| Owner | Identity service owner |

This example only illustrates structure. Organizations must validate relationships and criticality levels using data, architecture, and testing.

## 15. Roles and Responsibilities

| Role | Responsibility in Dependency Analysis |
|---|---|
| Board / Risk committee | Oversee concentration risk, critical dependencies, and systemic impacts |
| Executive leadership | Coordinate cross-unit priorities and allocate treatment resources |
| Risk owner | Identify relationships with other risks and update records |
| Service / asset owner | Provide architecture, data flows, dependencies, and recovery requirements |
| CISO / Information security | Analyze attack paths, shared controls, and propagation potential |
| Risk management / GRC | Standardize methodology, maps, matrices, and aggregated outputs |
| System architect | Verify connections, fault domains, shared components, and redundancy plans |
| Vendor management | Track supply chain dependencies, contracts, and exit plans |
| Operations / BCM / Incident response | Test concurrent scenarios, recovery capability, and chain-breaking measures |
| Legal / Compliance | Assess cascading impact on obligations and commitments |
| Internal audit | Independently evaluate quality of dependency identification, aggregation, and monitoring |

Dependency analysis requires cross-unit coordination because any single group usually sees only the portion it owns. Risk owners remain accountable for their records, while the risk management function coordinates the holistic view and uncovers cross-unit links.

## 16. Metrics for Tracking Dependency Risks

Several metrics can help identify concentration levels and propagation potential:

| Metric | Meaning |
|---|---|
| Number of critical services dependent on the same vendor | Measures vendor concentration |
| Percentage of critical assets sharing an identity platform | Measures identity dependency scope |
| Number of identified and unresolved single points of failure | Tracks redundancy gaps |
| Number of critical dependencies not yet tested | Measures reliance on assumptions |
| Failover time to backup component | Measures replaceability and recovery |
| Number of shared controls with defects or loss of effectiveness | Identifies simultaneously rising risks |
| Number of multi-service scenarios affected in exercises | Evaluates cross-system response capability |
| Percentage of vendor dependencies with tested exit plans | Measures ability to reduce dependency |
| Number of risks sharing a cause or propagation path | Identifies risk clusters |

Metrics require definitions, denominators, data sources, owners, and reporting frequencies. A high number of dependencies does not automatically mean high risk; criticality, replaceability, and controls must be weighed.

## 17. Composite Example: Identity Platform Incident

A financial enterprise uses one centralized identity platform for email, cloud administration, trading applications, and customer support tools. Operations teams also use this platform to access the backup system.

### Individual Risks

- User account compromise risk.
- Privileged account abuse risk.
- Unauthorized access to cloud environment risk.
- Backup data modification or deletion risk.
- Customer data leakage risk.
- Trading service disruption risk.
- Delayed detection and response risk.

### Dependencies

These risks share dependence on the identity platform. A compromised privileged account can enable access to multiple systems. If that account has permissions on backups, an attacker can degrade recovery capability. If login logs also route through a service dependent on the identity platform, the response team may lose part of its monitoring and coordination capability.

### Combined Scenario

1. Attacker obtains credentials for an administrative account.
2. MFA is bypassed via session hijacking or abuse of recovery workflows.
3. Account accesses the cloud environment and backup system.
4. Data is stolen and backups are modified or deleted.
5. Trading service is disrupted.
6. Response team struggles because administration tools and privileges depend on the compromised platform.

### Analysis and Decision

If each risk is evaluated independently, the organization may find each control scores well and rate residual risk as medium. Interdependency analysis shows a single identity compromise event can weaken multiple controls and services at once. Combined impact can be significantly higher than individual records suggest.

The organization prioritizes:

- Segregating backup administration privileges from the production identity domain.
- Protecting emergency accounts and identity recovery processes.
- Maintaining logs in an independent, tamper-resistant storage zone.
- Testing isolation and recovery capability when the identity platform is compromised.
- Preparing independent emergency communication channels and decision authority.
- Exercising scenarios where multiple services are impacted simultaneously.

### Evidence to Track

Emergency access test results, backup independence, immutable logs, account isolation time, recovery duration, and exercise outcomes provide evidence of whether shared dependency has been reduced.

## 18. Common Pitfalls

**Treating all risks as independent.** Many risks share vendors, platforms, or controls; assuming independence underestimates simultaneous impact.

**Confusing correlation with causation.** Two variables changing together does not prove one causes the other. Mechanisms and evidence must be established.

**Listing assets without tracing dependencies.** System diagrams may omit underlying subcontractors, shared privileges, or people dependencies.

**Ignoring hidden dependencies.** Backup environments may share identity, networking, administration, or vendors with production.

**Mechanically summing risk scores.** Ordinal scores are not measurement quantities; summing scores produces wrong outputs and double-counting.

**Overlooking common causes.** Multiple incidents can originate from power outages, misconfigurations, vendors, or identity platforms.

**Considering only direct impacts.** Incidents can trigger subsequent obligations, claims, investigation costs, and loss of trust.

**Failing to evaluate shared controls.** A control may mitigate multiple risks yet also become a failure point affecting the entire system.

**Not testing combined scenarios.** Redundancy plans may work when individual components fail singly, yet fail when multiple components are impacted together.

**Failing to link dependency maps to owners and actions.** Attractive diagrams without accountable owners or treatment plans do not improve governance.

## 19. Risk Interdependency Assessment Checklist

Before finalizing analysis, the assessment team can use these questions:

1. Are the scope and objectives of the dependency analysis clear?
2. Is the risk list standardized and assigned owners?
3. Have shared assets, services, data, vendors, and controls been identified?
4. Have correlation, causation, conditional dependency, and common causes been distinguished?
5. Are impact direction, triggering conditions, and propagation timeframes described?
6. Are there untested single points of failure, hidden dependencies, or concentration risks?
7. Do shared controls have independent fallbacks when they fail?
8. Have scenarios where multiple risks occur simultaneously been examined?
9. Is the aggregation method suited to the data and free of double-counting?
10. Are assumptions about correlation and independence explicitly stated?
11. Are metrics, owners, and review mechanisms in place for dependencies?
12. Have results been translated into actions and governance reporting?

## Self-Check

**Scenario:** An e-commerce company operates three critical services: sales website, warehouse management system, and customer care platform. All three share an identity service, connect through the same network provider, and send logs to a centralized monitoring platform. Individual service assessments all rate residual risk as medium. During an exercise, an identity outage prevents staff from accessing all three services; the response team also cannot view dashboards because monitoring admin accounts use the same identity platform.

Identify:

- Which dependencies exist among these risks?
- What is the common cause and what is the causal relationship?
- Why do individual assessments fail to reflect overall risk?
- Which controls or fallback plans need to be designed independently?
- Which metrics and test scenarios should be added?

**Suggested Answer:** The three services share dependencies on identity, networking, and the monitoring platform. The identity outage is a common cause stripping access across multiple services; the response team's inability to access dashboards results from the monitoring control depending on the same platform. Individual assessments miss simultaneous impacts, overload potential, and concurrent weakening of controls. The organization should design independent emergency accounts, out-of-band administration channels, backup connectivity options, independent log storage, and operating procedures when identity is unavailable. Metrics can include the number of services sharing a platform, failover time, emergency account independence, percentage of logs stored outside the fault domain, and results of multi-service impact exercises.

## Conclusion

Risk interdependency helps an organization understand how risks connect, amplify, or propagate across shared assets, data, processes, vendors, people, and controls. Analysis must distinguish correlation from causation, and identify common causes, conditional dependencies, concentration risks, and cascading effects. Matrices and network maps illustrate relationships; scenarios and quantitative methods support combined impact assessment where suitable data exists. Outputs must translate into actions to reduce dependencies, increase isolation and recovery capability, and establish owner-driven monitoring. Thereby, the organization can view risk at the system level and make governance decisions based on total impact.
