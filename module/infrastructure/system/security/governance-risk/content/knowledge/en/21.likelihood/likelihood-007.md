# Assessing Risk Preventability

When assessing the likelihood of an information security risk, an organization must examine both threat levels and the ability of existing measures to prevent the event from occurring. A system may be frequently scanned from the Internet yet still have a low probability of compromise if its exposure surface is restricted, configuration is secure, and preventive controls operate effectively. Conversely, a rarely targeted asset can still face significant incident likelihood if a single weak access path suffices to cause severe consequences.

**Preventability** describes the degree to which an organization can prevent a risk event from occurring by eliminating root causes, reducing opportunities, blocking attack paths, or making harmful actions impossible to complete. Assessing preventability clarifies how much preventive controls reduce scenario likelihood and what conditions still permit the event to occur.

In the **SECURITY_GOVERNANCE_RISK** module, this topic belongs to the **Likelihood** chapter. Preventability is an input to judging current likelihood or residual risk. It must be examined alongside exposure, threat actor capability and activity, vulnerabilities, control effectiveness, assessment horizon, and evidence. A useful assessment clarifies which event is being prevented, which controls produce that effect, and which limitations remain.

## 1. What Is Preventability?

Preventability is the capability of an organization, its systems, processes, and people to reduce the likelihood of a risk event occurring. This capability can stem from completely eliminating a risk path, reducing attack surface, restricting privileges, requiring strong authentication, validating inputs, segmenting systems, or blocking unauthorized actions from executing.

For example, an administrative account’s credentials may be leaked. If the account is protected by phishing-resistant authentication, granted privileges only when needed, and accessible solely through a managed jump host, the likelihood of an attacker using leaked credentials to access the system can drop substantially.

Preventability does not mean risk equals zero. Controls can be misconfigured, miss assets, be disabled, be bypassed, or become outdated as technologies and attack methods evolve. Assessments must define preventability within a specific scope, timeframe, and conditions.

### Distinguishing Related Concepts

| Concept | Question | Example |
|---|---|---|
| Likelihood | How likely is the event to occur within a defined timeframe? | Likelihood an admin account is compromised in the next 12 months |
| Preventability | How effectively can measures prevent the event from occurring? | Do phishing-resistant MFA and least privilege block unauthorized access paths? |
| Detectability | If the event begins or occurs, will the organization recognize it promptly? | Are anomalous login alerts generated and acknowledged? |
| Response capability | How well can the organization contain and handle the event after detection? | Locking accounts, revoking sessions, and isolating devices in an appropriate timeframe |
| Recoverability | To what extent can the organization restore operations and data? | Restoring systems from tested backups |

These capabilities are interconnected, yet act at different stages. Prevention mainly reduces the likelihood that an event starts or completes. Detection, response, and recovery mainly reduce dwell time or consequences. However, if the event is defined as “data is exfiltrated without authorization,” detecting and blocking the session before exfiltration finishes can prevent that exact event. Therefore, define event boundaries before evaluating controls.

## 2. Defining the Exact Event to Prevent

Preventability cannot be assessed if the risk description is overly broad. “Suffering a cyberattack” can encompass multiple distinct events: a phishing email is sent, a user enters a password, an account is compromised, an attacker accesses systems, data is stolen, or a service is disrupted. One control might block one step while failing to block the others.

Before assessing, define:

- **Asset and objective:** Which system, data, service, or operation requires protection.
- **Specific event:** Which action or state counts as the risk event.
- **Triggering conditions:** Actors, access paths, vulnerabilities, or changes that could lead to the event.
- **Completion boundary:** At what point the event is considered to have occurred.
- **Time horizon:** Assessing for a quarter, a year, or a project lifecycle.
- **Scope:** Systems, environments, users, vendors, and zones in scope.

For example, distinguish three events:

1. An attacker obtains an employee’s credentials.
2. An attacker uses those credentials to log in successfully.
3. An attacker accesses and exfiltrates customer data without authorization.

Awareness training can reduce the likelihood of an employee giving away credentials. MFA can reduce the likelihood of unauthorized login. Authorization, download monitoring, and data-export limits can reduce the likelihood of data being accessed or taken. Lumping all three into “account attacked” makes it hard to tell which control actually blocks which step.

## 3. Prevention Mechanisms in the Risk Event Chain

A scenario often involves multiple sequential steps. Preventive controls can act on one or more steps, making the chain harder to complete.

```mermaid
flowchart LR
    A[Threat condition or source] --> B[Opportunity to reach asset]
    B --> C[Exploit vulnerability]
    C --> D[Execute unauthorized action]
    D --> E[Consequence to objective]
    P1[Eliminate exposure] -.-> B
    P2[Harden and patch] -.-> C
    P3[Authenticate and authorize] -.-> D
    P4[Restrict data and actions] -.-> E
```

Prevention mechanisms can be grouped as follows:

- **Eliminating causes or exposure paths:** Decommissioning unnecessary services, removing assets from the Internet, removing unused accounts, or retiring vulnerable components.
- **Reducing reachability opportunities:** Network segmentation, restricting remote access, using allowlists, restricting connection sources, and exposing only required services.
- **Reducing vulnerabilities:** Patching, secure configuration, security testing, dependency management, and change control.
- **Verifying identity and privileges:** MFA, phishing-resistant authentication, least privilege, separation of duties, privileged account management, and just-in-time access.
- **Blocking unauthorized actions:** Input validation, transaction controls, data-export limits, code signing, integrity verification, and independent approval.
- **Increasing resilience against actors:** Updating protection rules, behavioral controls, endpoint protection, and limiting evasion.

Not every control blocks the entire scenario. One control may lower one step’s probability while leaving another path open. Assessments must consider alternate attack paths and the chance of controls being bypassed together.

## 4. Distinguishing Preventive Controls from Detective and Impact-Mitigation Controls

When assessing preventability, classify each measure’s effect accurately.

| Control Type | Primary Effect | Example |
|---|---|---|
| Preventive | Reduces likelihood an event starts or completes | MFA, patching, network segmentation, least privilege |
| Detective | Recognizes events or anomalous indicators | SIEM, EDR, anomalous access alerts |
| Containment | Stops an event from expanding or blocks the next step | Device isolation, account lock, blocking data flows |
| Corrective | Removes root cause and restores compliant state | Patching, rotating keys, fixing configuration |
| Recovery | Restores data and operations after an incident | Restoring backups, failing over to standby systems |

For example, EDR may detect malware after it has already executed. EDR may not necessarily prevent the event “malware executes,” yet automated isolation can prevent malware from spreading to other servers. If the scenario being assessed is “malware spreads to the payment system,” containment measures can exert a preventive effect against that spread step.

One measure can play multiple roles depending on event boundaries. Clearly record which event’s probability a control reduces and which event’s consequences it merely limits.

## 5. Factors Determining Preventability

Preventability does not depend solely on tool counts. It depends on whether controls address the right scenario, cover assets, and operate effectively under real-world conditions.

### Design Suitability

Controls must target the root cause or event step requiring prevention. For instance, MFA can protect login processes, but does not directly prevent an authorization flaw in an API. If the scenario involves a legitimate user accessing another person’s data via an authorization bug, adding MFA alone does not address the root cause.

### Coverage

Controls must apply to the right systems, accounts, environments, connections, data, and user groups. A policy may apply to new systems while missing legacy servers, service accounts, vendor devices, or development environments.

### Implementation and Operating Effectiveness

Controls must be configured properly, maintained continuously, assigned clear owners, and backed by exception handling. A firewall rule may be deployed yet widened excessively after a change; an approval workflow may exist on paper yet be skipped during emergencies.

### Bypass Resistance

Actors can switch tactics, use valid accounts, exploit other weaknesses, or target out-of-scope people and systems. Assess whether controls can be evaded, disabled, spoofed, or bypassed via alternate access paths.

### Dependencies and Common Causes

Multiple controls may rely on the same identity service, data source, vendor, management network, or operator. If a shared component fails, multiple defense layers can lose effectiveness simultaneously. Do not assume control layers are independent if they share a single point of failure.

### Rate of Change

Effectiveness can erode as assets, configurations, software, access rights, threat environments, or vendors change. Assessments must determine how quickly controls are reviewed and updated when new conditions arise.

## 6. Assessing Each Prevention Layer

For scenarios with multiple paths, map prevention layers and identify which step each layer can block.

| Prevention Layer | Assessment Question | Example Evidence |
|---|---|---|
| Asset & attack surface management | Have unneeded assets been removed or restricted? | Asset inventory, Internet surface scan results, service retirement records |
| Configuration & patching | To what extent have relevant weaknesses been remediated? | Configuration reports, patch status, approved exceptions |
| Identity & access | Are identities verified, privileges minimal, and time-bound? | MFA configuration, provisioning records, review findings, PAM logs |
| Network protection | Are connections and data flows restricted by need? | Firewall rules, segmentation diagrams, connectivity test results |
| Application security | Do data inputs and sensitive functions validate properly? | Test results, code reviews, API authorization checks |
| Data protection | Is data access and export/sharing restricted? | DLP settings, data-store permissions, export logs |
| People & processes | Are users trained and sensitive steps cross-checked? | Training records, drill results, dual approval |
| Vendors | Are third-party privileges and connections limited, monitored, and revoked? | Account lists, contract clauses, support session logs |

Not every scenario requires every layer. The assessment team should select layers relevant to the specific event chain and record gaps if a vital layer does not exist.

## 7. Assessing Design, Implementation, and Operating Effectiveness

To conclude how well a control prevents an event, separate three aspects:

### Design

Examine whether the control is designed to prevent the exact event. Check objectives, triggers, scope, frequency, authority, exceptions, and fail-safe behavior.

### Implementation

Verify whether the control is deployed in the actual environment. Check lists of in-scope assets and accounts, current configurations, integrations with related systems, and exclusions.

### Operating Effectiveness

Determine whether the control operates accurately, completely, and consistently over the assessment period. Inspect execution logs, records, exceptions, incidents, and test results.

| Outcome | Implication for Preventability |
|---|---|
| Suitable design, full implementation, consistent operation | Basis exists to credit the control with helping prevent the event within verified scope |
| Suitable design, partial implementation | Preventability is limited by uncovered assets or subjects |
| Full implementation, inconsistent operation | Control may fail at times or in cases where it is not executed |
| Design fails to address root cause | Control may follow procedure yet fail to prevent the scenario |
| Insufficient evidence | Cannot confirm preventability; document uncertainty and conduct additional verification |

“Insufficient evidence” means neither weak nor strong control. It is a limitation of the conclusion. When evidence on a critical control is missing, do not automatically lower the likelihood estimate by assuming the control works.

## 8. Assessing Resilience Against Actors and Attack Paths

A preventive control can be effective against one method yet ineffective against another. Therefore, assessments must examine actor capability and behavior in the scenario.

Factors to consider:

- Can the actor reach the asset from the Internet, internal networks, endpoints, or vendors?
- What skill level, time, cost, or initial access does the actor require?
- Are common tools or services available to automate the action?
- Can the actor pivot to valid accounts, alternate access paths, or dependent components?
- Are controls easy to disable or evade?
- Are there indicators of similar attacks in the organization’s industry or environment?
- Does the organization update configurations and safeguards fast enough to match actor shifts?

Do not assess resilience solely by the sophistication label assigned to an actor. An actor of moderate capability can still succeed if assets are exposed and controls are weak. Conversely, a highly capable actor does not mean every scenario has high success probability if attack paths are eliminated or multiple suitable defense layers exist.

## 9. Qualitative Preventability Rating Scale

Organizations can use a qualitative scale to standardize judgments. The table below is an example; adjust definitions and criteria to risk appetite, asset types, and organizational methodology.

| Level | Description | Reference Indicators |
|---|---|---|
| Very High | Multiple suitable prevention layers cover fully and are verified operating effectively; primary attack paths are eliminated or very hard to complete | Relatively independent controls, tested, few exceptions, current evidence |
| High | Primary controls are suitable and operate steadily; minor managed limitations remain | Good coverage, time-bound exceptions, monitoring and reviews in place |
| Moderate | Relevant controls exist, but gaps remain in scope, bypass resistance, or consistency | Some assets uncovered, manual reliance remains, or alternate access paths exist |
| Low | Controls are weak, key prevention layers missing, or frequently unexecuted | Broad permissions, weak configs, slow patching, many exceptions, or unclear ownership |
| Very Low / None | No suitable preventive controls exist or current measures cannot stop the event | Attack path easily reachable, controls disabled or undeployed |
| Undetermined | Insufficient information to assess | Missing asset inventory, logs, configurations, or operational evidence |

This scale describes preventive capability, not likelihood level. “Very high preventability” generally helps lower the likelihood of a specific event, yet does not automatically prove low likelihood if exposure, threat activity, or other attack paths remain large.

## 10. Integrating Preventability into Likelihood Assessment

Likelihood is a judgment of how likely an event is to occur within a timeframe. Preventability is a factor that modifies that judgment. Consider this sequence:

1. Estimate threat conditions and activity before accounting for relevant preventive controls.
2. Identify exposure, vulnerabilities, and potential event paths.
3. Assess design, coverage, and operating effectiveness of each preventive control.
4. Examine bypass potential, alternate paths, shared dependencies, and exceptions.
5. Estimate likelihood under current conditions, noting clearly which controls were accounted for.
6. Examine detection, response, and recovery separately when assessing impact severity or the likelihood of the event progressing to final consequences.

### Simple Probability Model

In a simple model, event probability can be split into the probability of an attempt or triggering condition and the probability of event success given that condition:

\[
P(\text{event}) = P(\text{attempt/condition})\times P(\text{event succeeds}\mid\text{attempt/condition})
\]

Preventive controls can lower the second component by blocking attack paths or reducing exploitability. If controls also reduce initial reachability, they can affect the first component as well. This is a conceptual interpretation; real-world models may require multiple steps, paths, and conditional probabilities.

If a chain has multiple independent control layers, the probability that all layers fail together can sometimes be modeled as the product of conditional failure probabilities. However, independence rarely holds if layers share identities, infrastructure, configuration data, or operators. Do not multiply effectiveness rates mechanically.

### Do Not Arbitrarily Convert Qualitative Scales into Percentages

Do not adopt conventions like “high preventability = 80% likelihood reduction” without supporting data or models. Qualitative scales aid comparison and explanation, whereas probability percentages require grounding from data, testing, observation, or approved assumptions. When unable to quantify, record the qualitative likelihood rating and the rationale for adjustment.

## 11. Example: Preventing Administrative Account Takeover

An organization uses a customer management system containing personal data. The scenario is an attacker obtaining administrator credentials and using the account for unauthorized access.

### Conditions and Events

The event path can include: phishing users, harvesting credentials, logging in, escalating or using admin rights, accessing data, and exporting data. The assessment team must clarify which step’s likelihood is being estimated: account compromise, system access, or data export.

### Prevention Layers

- Training and email filters reduce the likelihood of users being phished.
- Phishing-resistant MFA reduces the likelihood of using leaked passwords to log in.
- PAM and just-in-time access reduce duration and scope of admin privilege usage.
- Network segmentation and jump hosts restrict access paths.
- Least privilege and data-export controls reduce the likelihood of taking data outside duties.

### Evidence Evaluation

The assessment team inspects MFA settings, admin account lists, provisioning records, PAM scope, network rules, and logs. Findings show MFA applies to employee accounts, yet several service accounts and emergency accounts lack equivalent control. PAM is deployed on main servers, but does not cover one legacy system. Vendor accounts have expiration dates, though revocation still requires manual steps.

### Conclusion

Preventability is rated moderate within this example’s scope: primary layers exist, but gaps remain on special accounts, legacy systems, and revocation procedures. The team cannot conclude low likelihood merely because MFA is deployed across most accounts. Scope must be expanded, exception accounts addressed, revocation automated, and effectiveness re-verified after changes.

## 12. Example: Preventing Malware Spread

An organization has many workstations connecting to file servers and business systems. The scenario is malware executing on a workstation and spreading to shared servers.

Preventive controls can include patch management, email filtering, restricting software installation rights, application control, network segmentation, restricting write permissions, and protecting admin accounts. Assessments must verify whether workstations are uniformly managed, whether rules can be disabled by users or malware, whether admin accounts are shared, and which network flows still allow propagation.

EDR can detect and isolate a workstation after malware executes. This measure may not prevent the event “malware runs on workstation,” yet can prevent the event “malware spreads to servers.” If the organization assesses server disruption risk, clearly state the spread-prevention effect of EDR and segmentation layers.

If servers and workstations share an admin account or rely on the same configuration management system, defense layers can fail simultaneously. This is a common dependency that must be recorded when assessing preventability.

## 13. Evidence to Collect

Conclusions on preventability must rest on evidence suited to the scenario and assessment period. Possible sources include:

- Asset inventories, network diagrams, data flows, and access-path lists.
- Policies, standards, procedures, and responsibility matrices.
- Actual configurations of MFA, PAM, firewalls, EDR, DLP, WAF, and related tools.
- Patch reports, vulnerability scans, configuration reviews, and security tests.
- Lists of accounts, access rights, exceptions, and revocation results.
- Configuration change, access, and administrative activity logs.
- Exercise results, control tests, and attack-path tests within approved scope.
- Exception records, incidents, and cases where controls were bypassed.
- Remediation monitoring evidence and control owner confirmations.

When evaluating evidence, check origin, timestamp, scope, completeness, and susceptibility to alteration. A point-in-time configuration screenshot does not prove a control operated continuously throughout the period. Operator attestations should be corroborated against logs, records, or independent checks where appropriate.

## 14. Recording Results in the Risk Register

Records should show the connection between scenario, controls, and likelihood conclusion. Reference fields:

| Field | Content |
|---|---|
| Risk ID and name | Identifier of the scenario under assessment |
| Event to prevent | Description of event boundary and timeframe |
| Assets and objectives | Affected assets, data, services, and objectives |
| Conditions / event path | Threat sources, vulnerabilities, and steps that could lead to the event |
| Preventive controls | Control names, objectives, types, and owners |
| Design and coverage | Scope, conditions, exceptions, and alternate paths |
| Operating effectiveness | Frequency, test results, deviations, and evidence |
| Bypass potential | Evasion methods, dependencies, and common points of failure |
| Preventability rating | Qualitative level or quantitative parameters with rationale |
| Current likelihood | Rating after considering controls and timeframe |
| Uncertainty and limits | Missing data, assumptions, and unverified conditions |
| Next actions | Gaps, owners, deadlines, and verification criteria |

Example conclusion statement:

> MFA and privileged account management controls are deployed across most critical systems with operational evidence during the period. However, several service accounts and a legacy system fall outside scope, and vendor access revocation remains manual. Preventability is rated moderate; likelihood of the unauthorized access scenario lacks sufficient basis to lower to low. Control scope must be expanded, exceptions addressed, and re-assessment conducted once evidence is available.

## 15. Monitoring and Improving Preventability

Preventability shifts with configurations, assets, privileges, technologies, and threat landscapes. Thus, organizations must monitor metrics and events that could erode preventive effectiveness.

Reference metrics:

| Metric | What to Observe |
|---|---|
| % of critical assets covered by preventive controls | Missing scope or newly created unapplied assets |
| % of sensitive accounts meeting authentication requirements | Exception accounts, service accounts, and emergency rights |
| Number of overdue critical weaknesses | Exploitation paths still remaining open |
| Number of active or overdue control exceptions | Reliance on temporary workarounds |
| % of configuration changes verified post-deployment | Risk of controls being weakened by changes |
| Count of controls disabled or bypassed | Signs that an event path could complete |
| % of verified remediation actions | Extent to which gaps are closed with evidence |

Metrics need definitions, data sources, scope, frequency, owners, and escalation thresholds. High coverage alone does not prove controls are effective if design is flawed or operation is inconsistent.

### Triggers Requiring Re-Assessment

Preventability should be reviewed when:

- New vulnerabilities or attack methods affect the event path.
- Assets, data, architecture, or connections change.
- Vendors, service accounts, or remote access channels are added.
- Controls are disabled, new exceptions arise, or operators change.
- Real incidents show controls were bypassed.
- Tests or exercises reveal the attack path remains viable.
- Risk appetite, legal, or contractual requirements change.

## 16. Common Mistakes

- **Equating preventability with likelihood:** These are related yet distinct concepts; likelihood also depends on exposure, threat activity, and other conditions.
- **Assuming owning a tool means having a control:** Verify design, implementation, coverage, and operation.
- **Assessing too broadly:** “Preventing cyberattacks” fails to specify which event and step require prevention.
- **Treating detection as prevention:** Detecting after an event occurs does not undo its occurrence; define event boundaries.
- **Ignoring alternate attack paths:** One control layer may block one method while leaving another open.
- **Assuming control layers are independent:** Multiple layers may rely on one account, management network, or vendor.
- **Arbitrarily converting qualitative ratings into percentages:** Data or grounded assumptions are needed before quantifying.
- **Treating missing evidence as absent or effective controls:** Explicitly record undetermined status and add verification.
- **Failing to update for changes:** Old conclusions may no longer hold when assets or threats change.
- **Examining only attacks while ignoring operational errors:** Configuration mistakes, human errors, and process failures can also trigger events.

## 17. How to Conduct a Preventability Assessment

When assessing a scenario, teams can follow this sequence:

1. **Describe the event:** Identify assets, the event to prevent, completion boundary, and timeframe.
2. **Map the event chain:** Describe triggering conditions, access paths, vulnerabilities, actions, and consequences.
3. **Identify preventive controls:** Record existing measures and which step each affects.
4. **Check design:** Verify controls address root causes and include exception mechanisms.
5. **Verify coverage:** Cross-check assets, accounts, environments, and connections against control scope.
6. **Check operation:** Review configurations, logs, records, test results, and deviations during the period.
7. **Assess bypass potential:** Examine alternate paths, shared dependencies, actor capability, and change conditions.
8. **Conclude preventability:** Use a grounded qualitative scale or quantitative parameters; state uncertainty clearly.
9. **Update likelihood:** Adjust likelihood judgment based on overall context, avoiding mechanical conversions.
10. **Assign actions and track:** Define gaps, owners, deadlines, completion evidence, and re-assessment triggers.

Preventability is an essential part of assessing likelihood. When an organization defines events clearly, understands each prevention layer, verifies coverage and actual effectiveness, and considers bypass potential, likelihood judgments rest on firmer ground. Results must link to evidence, owners, and concrete actions so the organization maintains preventive capability as systems and threat landscapes evolve.
