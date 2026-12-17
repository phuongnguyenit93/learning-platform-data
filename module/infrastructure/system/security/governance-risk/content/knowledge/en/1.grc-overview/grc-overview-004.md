# Relationship Between Risk and Security

In governance, risk and information security are always intertwined, yet they answer two different questions. **Risk** indicates what could happen under uncertainty and how it affects organizational objectives. **Security** is the set of principles, capabilities, processes, and measures that protect information, systems, and operations against potentially harmful events.

One way to picture it: risk management helps an organization decide what needs protection, what level of risk is acceptable, and where to prioritize resources; information security turns those decisions into concrete protection measures. When well implemented, security measures alter risk levels. When risk is well assessed, the organization has a basis for selecting appropriate measures rather than investing indiscriminately.

In the **SECURITY_GOVERNANCE_RISK** module, this relationship forms the foundation for moving from asset identification, risk appetite definition, and impact assessment to selecting response options and monitoring residual risk. Policies, accountability, and evidence ensure these decisions have accountable owners, can be explained, and can be audited.

## 1. Distinguishing Risk and Security

### Risk Is the Potential for Uncertainty to Affect Objectives

Risk is not simply a threat, a vulnerability, or an incident that has already occurred. Risk describes the likelihood that an uncertain event or condition will affect objectives. In information security, the effect is typically adverse—such as data exposure, unauthorized alteration, inability to access timely, or service downtime.

When describing a risk, at least the following must be clarified:

- **Relevant asset and objective:** which data, system, process, or service the organization is protecting, and which business objective or obligation that asset supports.
- **Plausible scenario:** what event could occur, caused by which actor or condition, and under what circumstances.
- **Likelihood:** whether the scenario could happen frequently or rarely, and what factors alter that likelihood.
- **Impact:** if the scenario occurs, what harm the organization could suffer operationally, financially, legally, contractually, to customers, or reputationally.

A technical weakness on its own does not fully describe a risk. For example, an unpatched server may be a vulnerability; the risk needs to state which system is affected, who or what could exploit the weakness, what event could occur, and the consequences for organizational operations.

### Security Is the Capability to Protect Assets and Objectives

Information security encompasses people, processes, technology, and governance mechanisms. Its goals are commonly expressed through three core attributes:

- **Confidentiality:** information is accessed by or disclosed only to authorized entities.
- **Integrity:** information and configurations are not altered without authorization or corrupted out of control.
- **Availability:** information and services can be used when legitimate users need them.

Depending on context, organizations also care about authentication, traceability, non-repudiation, and privacy. A system may protect confidentiality very well yet still fail security requirements if legitimate users cannot access it when needed. Thus, security does not mean installing as many tools as possible; protection measures must fit the objectives and how the system is used.

| Perspective | Risk | Security |
|---|---|---|
| Primary Question | What could happen and how does it affect objectives? | What needs to be protected and how to protect it? |
| Focus | Uncertainty, scenarios, likelihood, and impact | Attributes to protect, controls, and operational capabilities |
| Expected Outcome | A basis to prioritize and make risk decisions | Assets, information, and services protected as required |
| Example | Admin account compromise could expose customer data | Strong authentication, least privilege, and login monitoring |

Both perspectives complement each other. Assessing risk without understanding security requirements makes it hard to identify appropriate measures. Deploying security without basing it on risk easily leads to over-protecting low-impact areas while critical assets lack controls.

## 2. From Assets to Information Security Risk

To connect risk with security, start from objectives and assets. Assets are not just computers or servers. An asset can be customer data, HR information, encryption keys, accounts, applications, network infrastructure, vendors, payment processes, or the capability to deliver a service.

A risk scenario is commonly analyzed through these components:

1. **Asset:** something of value or necessary for operations, along with its owner or accountable party.
2. **Threat:** an actor or event capable of causing harm, such as an attacker, malware, human error, power outage, or vendor failure.
3. **Vulnerability or predisposing condition:** a condition allowing a threat to lead to an incident, such as weak passwords, overly broad permissions, lack of tested backups, or reliance on a single network link.
4. **Risk event:** what could actually happen, such as account takeover, unauthorized data download, or service inability to process requests.
5. **Consequence:** impact on objectives, users, customers, contractual obligations, or organizational operations.

A risk statement can be written using this template:

> Due to **[actor or condition]**, **[event]** may occur to **[asset or process]**, leading to **[consequence to objectives]**.

Example: "Due to admin accounts using weak passwords without multi-factor authentication enabled, an attacker could compromise access to the customer management system, leading to unauthorized viewing or export of personal data and disruption of customer care operations." This phrasing shows the asset, condition, event, and consequence; from there, the responsible team can select protection measures targeting the exact points of impact.

### Assessing Likelihood and Impact

Many organizations use qualitative scales such as low, medium, and high, or numerical scoring scales to assess risk. A simple model commonly expresses risk level as a combination of likelihood and impact:

\[
\text{Risk Level} \approx \text{Likelihood} \times \text{Impact}
\]

This is an aid for comparison and prioritization, not an exact formula applicable to every case. Scores are meaningful only when the organization clearly defines each level, the assessment timeframe, input data, and how uncertainty is handled. Two risks with the same total score may still require different decisions if one affects sensitive data, legal obligations, or essential services.

When assessing impact, do not count only technical remediation costs. Consider downtime duration, recoverability, number of affected individuals, notification obligations, contractual losses, impact on human safety, and customer trust. A single event can generate multiple types of impact simultaneously.

## 3. How Does Security Impact Risk?

Information security measures can alter risk by reducing the likelihood of an event, reducing the impact if the event occurs, or helping the organization detect and recover earlier.

| Way of Impacting | Example Measures | Expected Change to Risk |
|---|---|---|
| Reduce likelihood | Strong authentication, patching, least privilege, phishing awareness training | Harder to exploit vulnerabilities or compromise access |
| Reduce impact | Encryption, network segmentation, restricting accessible data, environment isolation | An incident in one component is less likely to spread or expose all data |
| Early detection | Centralized logging, anomalous behavior alerts, integrity monitoring | Shortens attacker dwell time and limits damage scope |
| Response and recovery | Incident handling procedures, tested backups, recovery plans | Reduces downtime and improves ability to restore services to a safe state |

No measure guarantees complete elimination of risk. Multi-factor authentication can reduce account takeover risk but cannot prevent every form of phishing or session hijacking. Encryption can protect data if stolen, but does not stop an authorized user from exporting data for improper purposes. Backups are only useful if protected from the same incident and restorable within operational timeframes.

Therefore, a measure's effectiveness must be evaluated in its specific context: is it configured correctly, who operates it, is it monitored, what evidence shows it works, and does it depend on other measures? A control that exists only on paper without consistent execution will not deliver the expected risk reduction.

## 4. Risk Guides Security Decisions

Risk management helps the organization decide the necessary level of protection and order of priority. Resources are always limited; the same level of investment cannot be made for every asset and scenario. Organizations must weigh asset value, operational criticality, compliance obligations, likelihood, impact, and control cost.

A sound decision typically starts with **risk appetite**: the level and type of risk the organization is willing to pursue or accept to achieve objectives. Risk appetite must be translated into concrete operational criteria, often expressed through **risk tolerance**. Usage of these two terms may vary across organizations; what matters is defining them clearly and applying them consistently.

After assessment, the organization can choose one or a combination of response options:

- **Avoid risk:** halt or alter the activity creating the risk when benefits do not justify it or risk exceeds limits.
- **Mitigate risk:** deploy security measures or modify processes to reduce likelihood or impact.
- **Share or transfer risk:** allocate part of the responsibility or loss via contracts, insurance services, or agreements with another party. This does not automatically eliminate the organization's ultimate accountability for its data and operations.
- **Accept risk:** retain the risk after an authorized party understands and approves the residual risk level, along with rationale and monitoring conditions.

Choosing mitigation does not necessarily mean buying more tools. It may require changing approval workflows, narrowing access permissions, segregating duties, setting retention limits, adding vendor contract clauses, or training staff. The right measure is one that reduces risk to the organization's desired level and can be sustained in practice.

## 5. Residual Risk and the Governance Loop

**Inherent risk** is the level of risk examined before accounting for existing controls. **Residual risk** is the portion of risk that remains after accounting for operating measures. Distinguishing these two levels helps the organization see how measures have altered risk and what decisions remain.

Residual risk is not inherently a failure. In practice, it is impossible to eliminate all uncertainty at a reasonable cost. The question is whether residual risk lies within the agreed risk appetite and tolerance thresholds. If it exceeds thresholds, the organization must add measures, alter operations, share the risk, or make another authorized decision.

The governance cycle can be expressed as follows:

```mermaid
flowchart TD
    A[Identify objectives and assets] --> B[Develop risk scenarios]
    B --> C[Assess likelihood and impact]
    C --> D[Compare against risk appetite and tolerance]
    D --> E[Select response options and security measures]
    E --> F[Implement, assign, and collect evidence]
    F --> G[Assess residual risk]
    G --> H[Monitor and review]
    H --> B
```

This cycle must be revisited upon significant changes: new systems entering service, new data collected, vendor changes, expanded access permissions, emergence of critical vulnerabilities, incidents occurring, or changes in legal and contractual requirements. Risk is dynamic; a one-time assessment filed away will not reflect the current operating environment.

## 6. Example: Protecting Access Accounts for a Payroll System

Suppose an organization uses an online system to manage employee records and process payroll. Assets requiring protection include personal data, bank account details, salary data, and the ability to pay on time.

**Risk scenario:** an employee receives a spoofed support email and enters login credentials on a fake website. The attacker uses those credentials to access the system, view HR data, or alter payroll payout details. Consequences may include personal data exposure, paying salaries to the wrong recipients, payroll cycle disruption, complaints, and reputational harm.

Before appropriate measures are in place, likelihood may increase because staff frequently receive external emails, passwords are reused, and the system requires no additional authentication. Impact may be high because accounts access sensitive data and perform operations affecting payroll.

The organization can combine the following measures:

- Require multi-factor authentication or phishing-resistant authentication methods for accounts with sensitive access.
- Grant permissions strictly per job duties; separate data viewing rights from payment modification rights.
- Require independent verification or dual approval when changing payroll bank accounts.
- Log and alert on unusual logins, large data exports, or payment detail changes.
- Train staff to recognize phishing emails and provide a rapid reporting channel.
- Maintain procedures to lock accounts, investigate, recover, and handle erroneous payments.

These measures act on different links in the chain. Strong authentication reduces the likelihood of access using compromised passwords alone; permission separation and dual approval limit the consequence of a compromised account; monitoring helps detect unusual activity; response procedures reduce handling time and losses.

After deployment, the organization must check whether the measures operate as designed: the rate of sensitive accounts with authentication enabled, whether access permissions are reviewed, whether someone handles alerts, whether payment changes have sufficient approvals, and whether recovery procedures are drilled. If the possibility remains that staff are tricked and accounts compromised, residual risk still exists. The authorized party must evaluate that level against acceptance thresholds; if unsuitable, further actions and deadlines must be added.

This example shows security creates protection measures, while risk helps evaluate whether those measures solve the right problem and bring risk down to an appropriate level.

## 7. Accountability and Evidence Connect Both Perspectives

Decisions on risks and information security measures require accountable parties. Without role delineation, an organization may deploy controls that no one monitors, or an over-threshold risk may persist without formal acceptance.

Typically, roles to be defined include:

- **Asset or process owner:** determines asset value, protection requirements, and impact if the asset is affected.
- **Risk owner:** tracks risk scenarios, assesses severity, proposes responses, and is accountable for escalating risk to the proper decision level.
- **Control owner:** ensures controls are designed, operated, tested, and improved.
- **Leadership or authorized level:** approves risk appetite, prioritizes resources, and accepts residual risk within delegated scope.
- **Information security, risk management, and audit:** advise on methodologies, track execution, and provide independent assessments per assigned responsibilities.

A useful governance record typically links a risk to its asset, objective, scenario, assessment, response decision, measures, owner, deadline, residual risk status, and evidence. Evidence may include access review results, system configurations, logs, drill minutes, test reports, exception approvals, or remediation plans.

Policies define general principles and requirements; procedures specify how to execute; records and evidence demonstrate execution occurred. These three components help leadership understand the basis for decisions, operators know their responsibilities, and auditors verify consistency between requirements and reality.

## 8. Common Misconceptions

- **"Having a vulnerability means an incident has occurred."** A vulnerability is a condition that could be exploited. Scenarios, likelihood, and consequences must be analyzed to understand risk.
- **"Buying a security tool means the risk is handled."** Tools only create value when properly selected, appropriately configured, continuously operated, and backed by evidence of effectiveness.
- **"Having controls means risk is zero."** Controls have limits; they can fail, be bypassed, or fail to cover every scenario. Residual risk must always be evaluated.
- **"Low risk needs no accountable person."** Low risk still requires an owner and review conditions, especially when context changes.
- **"Transferring risk to a vendor means accountability is gone."** Contracts can allocate obligations and losses, but the organization still must manage dependencies, audit rights, incidents, and impact on its own customers.
- **"Every risk must be mitigated by technology."** Some cases require halting an activity, changing processes, adjusting contracts, or accepting risk conditionally.

## 9. How to Apply This When Reviewing a Protection Measure

When proposing or evaluating a security measure, answer these questions in turn:

1. Which assets and objectives does this measure protect?
2. Which specific risk scenario makes the measure necessary?
3. Does the measure reduce likelihood, reduce impact, improve detection, or support recovery?
4. Who is accountable for implementing and operating it; what evidence proves it is working?
5. After application, what is the residual risk and who has authority to decide on that level?
6. When is re-evaluation needed, such as after system changes, incidents, or changing requirements?

If these questions cannot be answered, the organization lacks sufficient basis to know which risk the measure addresses or whether resources are being used according to proper priorities.

Risk and security thus form a continuous linked loop. Risk provides the basis for defining protection requirements and selecting measures; security measures change risk levels; monitoring and evaluating residual risk inform the next decisions. When that loop is anchored to policies, clear roles, and reliable evidence, the organization can govern information security in alignment with its objectives and risk acceptance levels.
