# Security impact assessment

## Learning Objectives

After completing this lesson, learners will be able to:

- Explain the purpose of a security impact assessment within the change governance process.
- Identify changes that may affect the confidentiality, integrity, availability, and privacy of assets.
- Determine affected scope, data flows, systems, dependencies, and stakeholders.
- Analyze threat scenarios, new weaknesses, attack surface changes, and control effectiveness.
- Assess risk before and after controls, and determine approval requirements and deployment conditions.
- Design mitigating measures, testing, rollback plans, and post-change monitoring.
- Compile evidence records to support go/no-go decisions and accountability traceability.

## 1. What is a security impact assessment?

A **security impact assessment** is a structured review activity aimed at determining how a proposed change may affect an organization's assets, data, systems, services, controls, and information security obligations. It helps detect early risks introduced by a change, weakening of existing controls, or alterations to how the organization operates and protects assets.

Changes may involve software upgrades, network configuration updates, new application deployments, access permission changes, data migrations, API integrations, vendor replacements, architecture changes, policy updates, data center moves, or operational procedure adjustments. Even a minor change can generate significant impact if it involves critical systems, privileged accounts, or sensitive data.

For example, an operations team proposes opening a network port to connect a new application to the customer database. Looking solely at whether the connection works can miss that the new port expands the attack surface, permits access from a wider network zone than intended, or alters personal data paths. A security impact assessment must clarify connection source, destination, protocol, identity, data, duration, monitoring, and revocation options.

The assessment's goal is to provide sufficiently reliable information for the authorized decision-maker to decide whether the change can be approved, needs additional conditions, requires further testing, should be deferred, or must not be deployed. It is an integral part of change governance and risk management, not a rubber-stamp sign-off formality.

## 2. Why assess security impact before changing?

Technology and business environments have many interconnected components. A change in one place can affect authentication, authorization, data flows, monitoring, backups, recoverability, or vendor responsibilities elsewhere. Pre-change assessment helps organizations identify cascading impacts before they become incidents.

This activity helps:

- **Protect assets:** identify data, systems, and processes that may be affected.
- **Maintain control effectiveness:** detect when a change removes or weakens an active safeguard.
- **Reduce attack surface:** evaluate newly created ports, APIs, accounts, services, and permissions.
- **Maintain continuity:** assess impacts on operational capacity, backups, recovery, and fallback plans.
- **Protect privacy:** detect changes in data categories, purposes, recipients, locations, and processing durations.
- **Meet obligations:** identify affected legal, contractual, policy, and standard requirements.
- **Avoid remediation costs:** addressing risk at the design stage is typically far less costly than after deployment.
- **Establish approval basis:** help decision-makers understand residual risks and required conditions.
- **Improve traceability:** record rationale, assessments, approvals, test outcomes, and deployment decisions.

A change that passes functional testing may still be insecure. Functional testing verifies the system performs business logic correctly; a security impact assessment examines whether the change opens new access paths, exposes data, breaks controls, or increases disruption likelihood.

## 3. Scope and subjects of assessment

Scope must be defined by the change and its associated dependencies. Do not examine only the component directly modified; inspect systems, data, and processes that may be affected.

### 3.1. Subjects to examine

| Subject | Content to Review |
|---|---|
| Information assets | Data types, sensitivity levels, owners, and protection requirements |
| Applications | Functions, configurations, authentication, authorization, interfaces, and dependencies |
| Infrastructure | Servers, networks, storage, cloud, containers, and virtualization platforms |
| Identity and access | User accounts, service accounts, privileged permissions, and authentication mechanisms |
| Data flows | Source, destination, protocol, encryption, recipients, and processing locations |
| Security controls | Firewalls, EDR, monitoring, logging, DLP, backups, and key management |
| Business processes | Dependent operations, users, processing times, and control points |
| Vendors | Access rights, responsibilities, sub-processors, and contractual obligations |
| Operations and support | Deployment, monitoring, response, recovery, and after-hours support procedures |
| Compliance obligations | Applicable laws, contracts, policies, and standards |

### 3.2. Defining the change boundary

The requester must describe the current state, desired state, modified components, unmodified but related components, and dependencies. A before/after diagram can help clarify:

- New components added or legacy components removed.
- New connections, modified connections, and terminated connections.
- Data transferred, copied, transformed, or shared.
- Access permissions granted, expanded, narrowed, or revoked.
- Controls modified, replaced, or suspended.
- New vendors, locations, or operations teams involved.

If scope is unclear, assessors cannot fully determine impact. Where unverified details remain, explicitly document assumptions and require supplementation before approving changes with material risk.

## 4. Changes requiring security impact assessment

Organizations should define assessment triggers in their change governance policy. Typical change categories requiring review include:

| Change Category | Example | Potential Impacts |
|---|---|---|
| System architecture | Migrating from on-premises servers to cloud | Shifts trust boundaries, data locations, and operational responsibilities |
| Network connectivity | Opening ports, changing VLANs, adding VPN or peering | Expands attack surface and alters segmentation |
| Identity and access | Adding admin roles, changing login mechanisms | Expands privileges or weakens authentication |
| Applications | Releasing new versions, adding APIs | Logic flaws, data exposure, or flawed authentication |
| Databases | Changing schemas, access permissions, or backup mechanisms | Loss of integrity, data exposure, or inability to recover |
| Encryption | Changing algorithms, keys, or key management services | Loss of data access or degraded protection |
| Vendors | Adding SaaS, sub-processors, or support services | Alters data flows and external dependencies |
| Data | Moving personal data to new purposes or locations | Impacts privacy and legal obligations |
| Monitoring | Changing SIEM, EDR, log pipelines, or alerts | Loss of detection or investigation capability |
| Backup and recovery | Changing backup platforms or retention policies | Loss of copies, increased recovery times |
| Devices and OT | Connecting industrial devices to enterprise networks | Incident propagation between IT and OT environments |
| Processes | Changing approval steps or incident handling | Missed controls and unclear accountability |

Not all changes require the same depth of assessment. Organizations may apply streamlined assessments for pre-approved, repetitive, low-risk standard changes, but must establish clear criteria and escalation triggers to full assessment when scope or risk shifts.

## 5. Distinguishing security impact assessment from related activities

| Activity | Focus | Relationship to Security Impact Assessment |
|---|---|---|
| Change impact assessment | Overall impact on business, technology, cost, schedule, and operations | Security impact assessment is the information security-focused component |
| Risk assessment | Identifying and evaluating risks by scenario, likelihood, and impact | Provides the methodology to assess risks created by the change |
| Threat modeling | Identifying assets, trust boundaries, threat actors, and attack paths | Can serve as an in-depth analytical technique for architectural or application changes |
| Vulnerability assessment | Finding technical weaknesses in systems or components | Provides evidence of weaknesses before or after the change |
| Penetration testing | Testing exploitability within authorized scope | Serves as a validation method for high-risk changes |
| Privacy impact assessment | Assessing impact on individual rights and personal data | Must be coordinated when changes affect purpose, data types, recipients, or processing methods |
| Business impact analysis | Determining disruption consequences and business recovery requirements | Supports evaluation of availability and criticality |
| Security review | Reviewing design or configuration against security criteria | Can be a procedure embedded within the impact assessment |

These activities complement one another. A change transferring personal data to a new vendor may require a security impact assessment, privacy assessment, vendor assessment, and contract review. A single technical test should not be treated as substitute evidence for all those evaluations.

## 6. Principles for conducting assessments

### 6.1. Risk-based assessment

Assessment depth must match asset sensitivity, change impact, complexity, exposure level, and recoverability. Changes in a test environment containing no real data may need lighter checks than changes on payment systems or customer data warehouses.

### 6.2. Assess prior to deployment

Assessments must occur early enough to influence design. Conducting them only after deployment forces the organization to accept disruptions, rollback costs, or already materialized risks.

### 6.3. Grounded in actual state

Do not rely solely on design documentation. Cross-check active configurations, diagrams, permissions, data, and controls. Assumptions about the current system must be verified by technical owners or evidence.

### 6.4. Full lifecycle perspective

Assessment does not end at approval. Consider deployment, testing, operations, monitoring, rollback, and post-completion revocation of temporary privileges.

### 6.5. Maintain independence and clear accountability

Requesters provide information and are accountable for change content. Information security specialists assess risk. Asset or business owners confirm impact. Authorized decision-makers decide on risk acceptance and deployment approval.

### 6.6. Document assumptions and limitations

Where diagrams, test data, vendor details, or review results are lacking, explicitly record limitations. Conclusions must not be stated more strongly than supporting evidence warrants.

## 7. Security impact assessment process

A reference workflow consists of the following steps:

### Step 1: Intake the change request

Collect change ID, requester, purpose, rationale, timing, systems, environments, scope, and deployment plan. Classify the change as standard, normal, or emergency per policy.

### Step 2: Screen assessment level

Apply screening questions regarding data, access permissions, connectivity, architecture, vendors, controls, and criticality. Determine whether the change requires full assessment, supplemental specialist review, or streamlined handling.

### Step 3: Identify assets and owners

List affected assets, data, systems, services, and processes. Identify asset owners, business owners, system administrators, and accountable parties.

### Step 4: Describe before and after states

Document current architecture, data flows, permissions, configurations, and controls; then describe the target state. Clarify changes in trust boundaries, connections, and privileges.

### Step 5: Identify threats and risk scenarios

Consider privilege abuse, unauthorized access, data leakage, improper modification, disruption, log loss, misconfiguration, third-party dependencies, and related scenarios.

### Step 6: Evaluate existing controls and gaps

Determine which controls remain effective, which are modified, what new controls are needed, and which controls might be disabled during deployment.

### Step 7: Assess risk and treatment options

Assess likelihood, impact, and risk levels per the organization's methodology. Propose avoiding, mitigating, transferring, or accepting risk according to authority.

### Step 8: Define approval conditions

Specify mandatory testing, specialist approvals, deployment constraints, enhanced monitoring, rollback plans, and stop conditions.

### Step 9: Approve and deploy under control

Authorized decision-makers review residual risk and conditions. Deploy only once mandatory conditions are met or exceptions are properly approved.

### Step 10: Post-deployment verification and closure

Verify actual configurations, permissions, data flows, logs, alerts, and test outcomes. Confirm controls operate, revoke temporary permissions, address deviations, and update records.

~~~mermaid
flowchart TD
    A[Intake change request] --> B[Screen assessment level]
    B --> C[Identify assets and scope]
    C --> D[Compare before and after states]
    D --> E[Identify threat scenarios]
    E --> F[Assess controls and risks]
    F --> G[Propose measures and conditions]
    G --> H[Approve per authority]
    H --> I[Deploy and test]
    I --> J[Post-deployment verification]
    J --> K[Close change and monitor]
~~~

## 8. Screening and classifying changes

Screening determines the required assessment depth. A screening form may use the following questions:

| Question | If Yes, Review |
|---|---|
| Does the change create, modify, or delete a data flow? | Source, destination, encryption, recipients, and processing location |
| Is personal or sensitive data involved? | Privacy, purpose, retention, and obligations |
| Does it open new network connections or APIs? | Segmentation, authentication, access restrictions, and monitoring |
| Does it modify identities or privileged access? | Approval, SoD, MFA, expiration, and logging |
| Does it alter architecture or platforms? | Trust boundaries, failure domains, and dependencies |
| Is there a new vendor or sub-processor? | Due diligence, contracts, data, and audit rights |
| Does it change security controls? | Control gaps and compensating measures |
| Does it affect critical services? | BIA, RTO/RPO, redundancy, and rollback |
| Are there new legal or contractual requirements? | Legal, compliance, and evidence |
| Could it cause disruption or data loss? | Backups, testing, deployment window, and recovery |

### 8.1. Tiered classification

| Change Type | Characteristics | Assessment Approach |
|---|---|---|
| Standard | Repetitive, clear scope, low risk, pre-approved procedure | Use standard template and conditions; periodically review suitability |
| Normal | Requires individual assessment; may impact systems or controls | Full impact assessment scaled to scope and risk level |
| Emergency | Needs rapid action to restore or mitigate severe consequences | Expedited pre-assessment where feasible, emergency approval, and mandatory post-audit |

Do not assign the standard category merely because a change has been performed before. If version, scope, data, permissions, or dependencies differ from the approved model, reassess.

### 8.2. Triggers to escalate to full assessment

A change initially screened as low must escalate to full assessment if any of the following are discovered:

- Sensitive data or critical systems fall outside initial scope.
- Broad administrative permissions or new network connections are introduced.
- Existing controls cannot be maintained post-change.
- A new vendor or sub-processor is involved.
- Exceptions arise regarding encryption, logging, backups, or authentication.
- Test results show greater impact than anticipated.
- The change may affect legal or contractual obligations.

## 9. Analyzing assets, data, and processing flows

The assessment must determine what data is created, accessed, transmitted, stored, copied, or deleted post-change. A simple data flow diagram is often more useful than a general description.

### 9.1. Identifying data

For each dataset, record:

- Owner and purpose of use.
- Data subject categories, if applicable.
- Sensitivity level and classification requirements.
- Creation source and storage systems.
- Recipients and sharing purposes.
- Storage, processing, and backup locations.
- Retention periods and deletion methods.
- Encryption, masking, or data minimization requirements.

### 9.2. Identifying data flows

Compare pre- and post-change states:

- Are there new data sources or destinations?
- Are additional copies, caches, or log entries containing data created?
- Does data traverse public networks or new vendors?
- Do protocols, formats, or encryption mechanisms change?
- Is any data used for a new purpose?
- Do employee or external access rights change?

### 9.3. Data flow example

A new application sends order details to an external analytics platform. The assessment must identify which fields are sent, whether identifying information is included, how data is encrypted, where the vendor stores it, who can access it, which sub-processors participate, and when data is deleted. If the purpose is strictly statistical, consider minimizing or aggregating data prior to transmission.

### 9.4. Data flow maps must reflect the post-change state

Do not merely attach legacy architecture diagrams. Update diagrams to depict connection points, trust boundaries, new components, processing locations, and where controls apply. Note any unverified portions clearly so approvers understand limitations.

## 10. Assessing impact on confidentiality, integrity, and availability

The CIA triad (Confidentiality, Integrity, Availability) helps organizations examine core protection attributes.

### 10.1. Confidentiality

Assess whether the change increases the likelihood of unauthorized viewing, extraction, or sharing of data.

Questions:

- Are additional users, service accounts, or vendors granted access?
- Do new permissions comply with least privilege and segregation of duties?
- Is sensitive data moved to a new environment or location?
- Are authentication, encryption, or key management modified?
- Could logs or data be exposed in an inappropriate environment?

### 10.2. Integrity

Assess whether the change increases the likelihood of unauthorized modification, deletion, or data corruption.

Questions:

- Who can modify data and configurations?
- Are validation checks, signatures, checksums, or reconciliations in place?
- Are approval workflows preserved?
- Can unauthorized modifications be detected and traced?
- Does data conversion preserve structure and relationships?

### 10.3. Availability

Assess whether the change could disrupt services or degrade recoverability.

Questions:

- Are there new single points of failure or vendor dependencies?
- Does it affect load, capacity, or performance?
- Do backups and recovery continue operating?
- Do RTO/RPO still meet business requirements?
- Are rollback plans and manual operating capacity available?

### 10.4. Privacy impact

When a change affects personal data, also evaluate necessity, purpose, transparency, data minimization, individual rights, recipients, locations, and retention periods. A security impact assessment does not automatically replace a privacy impact assessment if required by law or policy.

### 10.5. Example assessment table

| Attribute | Pre-Change | Post-Change | Questions to Verify |
|---|---|---|---|
| Confidentiality | Only internal apps access data | Partner API added | Are authentication, data scoping, and monitoring sufficient? |
| Integrity | Transactions approved within app | Data synchronized automatically | Are source authentication, replay protection, and reconciliation present? |
| Availability | Single internal service cluster | Dependent on external API | Are timeouts, retries, circuit breakers, and fallbacks implemented? |
| Privacy | Data stored within current scope | Data transferred to new processor | Have roles, lawful basis, location, and contracts been assessed? |

## 11. Identifying threats and risk scenarios

Impact assessments must go beyond listing technical modifications. Assessors should describe ways the change could be abused, misconfigured, or fail under operational conditions.

### 11.1. Threat categories

- Unauthorized access due to overly broad new permissions or weak authentication.
- Data exposure due to uncontrolled new data flows or recipients.
- Erroneous modifications due to synchronization flaws or improper authorization.
- Disruption due to misconfiguration, overload, or external service dependency.
- Loss of detection capability due to altered logging or alerting.
- Abuse of privileged access during deployment.
- Software bugs or exploitable components introduced into the environment.
- Supply chain risk from vendors, libraries, or sub-processors.
- Data loss from improper migration, deletion, or backup.
- Insider risk from bypassed approval workflows or segregation of duties.

### 11.2. Risk scenario structure

A scenario can be structured as:

**Due to [threat or condition], [weakness/change] may lead to [event], causing [impact] on [asset or objective].**

Example: "Because the new partner API only checks the access key without binding data scope to the specific customer, a compromised key could allow retrieval of multiple customers' records, causing personal data exposure and breach of contractual obligations."

### 11.3. Threat modeling techniques

For complex changes, threat modeling can be used to:

- Identify assets and trust boundaries.
- Identify actors, goals, and capabilities.
- Enumerate entry points, data flows, and interfaces.
- Examine spoofing, tampering, repudiation, information disclosure, denial of service, and elevation of privilege scenarios.
- Link scenarios to existing controls and additional measures.

Modeling must focus on actual architecture and changes. Do not produce generic threat lists disconnected from specific components or attack paths.

## 12. Evaluating existing controls and gaps

A change may create new controls, alter existing controls, or inadvertently remove a protective layer. Map controls before and after the change.

| Control Domain | Assessment Questions |
|---|---|
| Identity management | Are there unique identities, MFA, least privilege, and revocation workflows? |
| Segregation of duties | Are requester, approver, implementer, and verifier appropriately separated? |
| Network segmentation | Are new flows restricted by source, destination, port, and protocol? |
| Encryption | Is data protected in transit and at rest; who manages keys? |
| Logging | Are critical events recorded, protected, and forwarded to monitoring? |
| Detection | Are alerting rules updated for new behaviors? |
| Endpoint protection | Do EDR, anti-malware, and device controls cover new components? |
| Vulnerability management | Are new components scanned, patched, and tracked? |
| Backup and recovery | Is new data in scope for backups and restore testing? |
| Configuration management | Are configurations standardized, change-controlled, and drift-monitored? |
| Incident response | Are contacts, playbooks, and investigation permissions updated? |
| Vendors | Are obligations, evidence, sub-processors, and audit rights clear? |

A control documented in policy is insufficient to prove operation. Inspect actual configurations, deployment coverage, owners, evidence, and test results. If a change temporarily disables a control, document the rationale, expiration, compensating measures, and approver.

## 13. Assessing risk before and after measures

Impact assessments must distinguish risk prior to treatment measures from residual risk after measures are designed or deployed.

### 13.1. Inherent risk

Inherent risk is the scenario risk level before accounting for the effectiveness of the controls under review. It helps assessors understand the magnitude of impact and likelihood if the change creates an unprotected weakness.

### 13.2. Residual risk

Residual risk is the risk level remaining after accounting for controls and treatment measures. Do not automatically lower risk ratings simply because a measure is written into a plan. Verify whether the measure is implemented, its coverage scope, testing approach, and operational evidence.

### 13.3. Illustrative likelihood and impact matrix

| Level | Likelihood | Impact |
|---|---|---|
| 1 - Low | Rare under known conditions | Minor impact, easy recovery, no material effect on data or services |
| 2 - Limited | Possible but infrequent | Localized impact, manageable with existing resources |
| 3 - Medium | Reasonably expected within the system lifecycle | Significant impact on a business unit or dataset |
| 4 - High | Likely under current operational or threat conditions | Major impact on services, data, or obligations |
| 5 - Very High | Easy to occur or clear indicators exist | Severe, widespread, or difficult-to-recover impact |

A simple calculation is:

\[
\text{Risk Score} = \text{Likelihood} \times \text{Impact}
\]

Using a 1-to-5 scale for each dimension yields scores from 1 to 25. The organization must define low, medium, high, and critical thresholds in an approved methodology. Scores only support comparison and prioritization; document scenarios, rating rationale, and limitations explicitly.

### 13.4. Do not assess impact solely on total score

Two scenarios with identical scores may warrant different decisions. For instance, large-scale personal data exposure requires different handling than a brief outage in a test environment. Evaluate legal, contractual, human rights, recoverability, and appetite exceedance dimensions.

### 13.5. Risk acceptance

If residual risk exceeds appetite or limits, the change must be treated, redesigned, or escalated per authority. Requesters must not self-accept risk for assets they do not own. Acceptance decisions must record the scenario, rating/level, rationale, compensating controls, expiration date, review conditions, and authorized approver.

## 14. Designing mitigating measures

Measures must link directly to risk scenarios. One or more approaches may be applied:

### 14.1. Risk avoidance

Adjust the design or eliminate the part of the change creating unacceptable risk. For example, do not transfer identifying data to an external service without proper legal basis and controls.

### 14.2. Reducing likelihood

- Restrict access permissions and enforce MFA.
- Segment networks and restrict connection sources and destinations.
- Authenticate APIs and enforce object-level authorization checks.
- Conduct code reviews, security testing, and vulnerability scans.
- Apply hardening baselines, secrets management, and key management.
- Separate deployment privileges from approval privileges.

### 14.3. Reducing impact

- Encrypt and minimize data.
- Limit the scope of shared data.
- Isolate administrative domains and protect backups.
- Implement rate limiting, circuit breakers, and fallback operating plans.
- Prepare emergency key, account, or connection revocation procedures.
- Maintain recovery and incident communication plans.

### 14.4. Increasing detection capability

- Log change-related events.
- Update alerts for new data flows and behaviors.
- Monitor privileged access and external connections.
- Establish configuration monitoring and drift detection.
- Periodically verify post-deployment security conditions.

### 14.5. Transferring or sharing risk

Contracts, insurance, or service agreements can allocate part of the responsibility or loss. However, transfer does not eliminate technical risk, legal accountability, or organizational obligations. Verify insurance scope, exclusions, indemnity caps, and actual capability of the receiving party.

### 14.6. Compensating controls

If an ideal control cannot yet be deployed, time-bound compensating controls may be used. For example, if strong authentication cannot yet be integrated on a legacy interface, restrict source access, place it behind a gateway, increase monitoring, and mandate migration by a deadline. Compensating controls require an owner, effectiveness criteria, evidence, and an expiration date.

## 15. Security testing requirements

Testing must demonstrate that the change works as designed and does not degrade security properties. Test scope depends on change type and risk level.

| Test Type | Purpose | Example |
|---|---|---|
| Functional testing | Verify business functionality | API returns accurate requested data |
| Authorization testing | Verify users only access permitted data | User A cannot read User B's records |
| Authentication testing | Verify login and token mechanisms | Expired or invalid-signature tokens are rejected |
| Configuration testing | Verify security settings | Unnecessary ports closed, encryption enabled |
| Vulnerability scanning | Find known weaknesses in components | Scan new servers, libraries, and containers |
| Application security testing | Check logic flaws and data flows | Test injection, access control, and error handling |
| Penetration testing | Assess exploitability within authorized scope | Test high-risk new APIs or components |
| Integration testing | Check communication and dependencies | Verify mutual authentication between app and service |
| Recovery testing | Verify recoverability | Restore data after schema migration |
| Monitoring testing | Verify logs and alerts | Anomalous access events arrive in SIEM |

Test results must be tied to version, environment, test data, executor, scope, and findings. If unresolved defects exist, assess impact, temporary mitigations, and authorized decision-maker.

## 16. Deployment and rollback plans

Security assessment must connect to the deployment plan. A securely designed change can still cause risk if deployed incorrectly, poorly monitored, or impossible to roll back.

### 16.1. Deployment plan contents

- Sequenced deployment steps.
- Implementers and approvers.
- Change window and stakeholder notifications.
- Prerequisites and dependencies.
- Pre-change backups or restore points.
- Pre-, during-, and post-deployment checks.
- Monitoring metrics and stop thresholds.
- Communication channels and response contacts.
- Error handling and rollback decision rules.

### 16.2. Rollback criteria

Criteria must be measurable or clearly defined, for example:

- Authentication or authorization fails to function as required.
- Unauthorized access or data leakage is detected.
- Security logs are not generated or forwarded.
- Service exceeds error rate or response latency thresholds.
- Backup or restore fails criteria.
- New connectivity creates broader access scope than approved.
- Critical controls are unintentionally disabled.

### 16.3. Rollbacks must be tested

The rollback plan must define how to restore configurations, data, permissions, and connections. Do not assume rollback is possible if data schema, format, or key changes render the prior state incompatible. Test in an appropriate environment and retain evidence.

### 16.4. Preserve audit trails

During rollback, preserve logs, before/after configurations, test results, and decision rationale. Do not delete data or logs needed for incident investigation. If a change fails, records must reflect actual status and actions taken.

## 17. Emergency changes

Emergency changes may be needed to restore services, address critical vulnerabilities, or halt ongoing harm. Time pressure does not remove the need for risk review, though it may require an expedited workflow.

### 17.1. Pre-execution assessment as feasible

Before deploying, identify at minimum:

- Emergency purpose and triggering event.
- Affected systems, data, and scope.
- Primary risks of executing versus not executing.
- Emergency approver.
- Minimum safeguards.
- Result verification method and rollback criteria.
- Communication contacts and post-deployment monitoring.

### 17.2. Mandatory post-implementation review

After stabilizing the situation, complete documentation, verify actual configurations, review temporary permissions, inspect logs, and assess residual risk. Post-review must occur within the timeframe set by policy.

### 17.3. Preventing abuse of the emergency process

If the same type of change is frequently labeled an emergency, investigate root causes such as poor planning, lack of standard procedures, or slow vulnerability management. Emergency workflows must not become routine ways to bypass approvals and controls.

## 18. Approval, go/no-go criteria, and exception management

Approvers need sufficient information to understand change scope, impact, residual risk, and evidence. Decision gates can be established:

| Decision Gate | Conditions |
|---|---|
| Ready to assess | Scope, owners, assets, data, and architecture are described |
| Ready to approve | Risk scenarios assessed; measures have owners and verification criteria |
| Ready to deploy | Required approvals, testing, backups, monitoring, and rollback are ready |
| Ready to close | Post-deployment checks passed, deviations resolved, temporary privileges revoked |

### 18.1. Go criteria

Deployment may be permitted when:

- Scope and impact are defined.
- Residual risk is within allowed limits or properly accepted by authority.
- Mandatory controls are implemented or valid compensating measures exist.
- Test results meet criteria.
- Monitoring and rollback plans are feasible.
- Stakeholders have confirmed responsibilities.

### 18.2. No-go criteria

Do not deploy when:

- Affected data or systems have not been identified.
- Critical risks lack treatment or valid acceptance decisions.
- Mandatory controls are disabled without substitutes.
- Test results show unresolved critical defects.
- No recovery plan exists for changes carrying data loss or major outage risk.
- Approvals are missing or legal/contractual obligations remain unresolved.

### 18.3. Exception management

Exceptions must state the unmet requirement, rationale, scope, expiration date, risk, compensating controls, approver, and closure criteria. Exceptions must not persist indefinitely. Reassess upon expiration or when context changes.

## 19. Roles and responsibilities

| Role | Assessment Responsibilities |
|---|---|
| Change requester | Describes objective, scope, design, expected impact, and deployment plan |
| Service/business owner | Defines criticality, user impact, and operational conditions |
| Asset/data owner | Confirms classification, purpose, access rights, and protection requirements |
| Architect/IT | Provides diagrams, dependencies, configurations, and technical evaluation |
| Information security | Analyzes scenarios, controls, risks, and testing requirements |
| Privacy/legal | Assesses data, contractual, and legal obligations where applicable |
| Operations | Prepares deployment, monitoring, backups, rollback, and post-review |
| CAB or change board | Reviews changes per authority and risk level |
| Risk owner | Decides on risk treatment or acceptance within authority |
| Internal audit | Independently assesses process adequacy and effectiveness; does not operate changes |

One person may hold multiple roles in small organizations, but conflicts of interest must be managed and critical steps segregated. Implementers should not self-approve high-risk changes and self-verify their own effectiveness when policy requires independent checks.

## 20. Records and evidence to retain

Assessment records must enable reviewers to understand what the change is, which risks were examined, who decided, and what post-deployment outcomes occurred.

| Record/Evidence | Content |
|---|---|
| Change request | ID, purpose, requester, timing, and scope |
| Before/after description | Architecture, configuration, data flows, and permissions |
| Asset inventory | Systems, data, owners, and criticality |
| Screening | Answers, classification, and rationale for assessment level |
| Risk scenarios | Threats, weaknesses, events, and consequences |
| Control evaluation | Existing controls, gaps, and additional measures |
| Risk assessment | Likelihood, impact, inherent risk, and residual risk |
| Specialist input | Information security, privacy, legal, and architecture reviews |
| Approval | Approver, timestamp, conditions, and decision |
| Test results | Scope, environment, outcomes, defects, and disposition |
| Deployment/rollback plan | Execution steps, monitoring, stop thresholds, and recovery |
| Post-deployment verification | Actual configurations, permissions, logs, alerts, and controls |
| Exceptions | Rationale, expiration, compensating controls, and acceptor |
| Closure | Outcomes, remaining issues, follow-up actions, and verifier |

Records must be retained per document management and information classification policies. Do not attach secrets, passwords, or real personal data unnecessarily. Evidence should carry source, timestamp, version, and provider for traceability.

## 21. Metrics for tracking assessment effectiveness

Metrics help the organization see whether the process detects risks promptly and controls post-deployment changes.

| Metric | Meaning | Note |
|---|---|---|
| Rate of in-scope changes with complete packages | Process compliance | Inspect content quality, not just form presence |
| Rate of changes assessed pre-deployment | Early risk detection capability | Analyze emergency changes separately |
| Number of security-driven rollbacks | Indicator of assessment or testing quality | Examine root cause and impact severity |
| Rate of test findings resolved pre-deployment | Approval gate effectiveness | Define how exceptions are handled |
| Active security exceptions | Volume of conditionally accepted risk | Track deadlines and compensating controls |
| On-time post-review rate | Post-change control effectiveness | Especially critical for emergency changes |
| Change-related incidents | Post-deployment security outcomes | Link incidents to change IDs and root causes |
| Rate of changes with tested rollback plans | Recovery readiness | Do not check merely for document existence |
| Timely revocation rate of temporary privileges | Post-deployment control effectiveness | Reconcile against live systems |
| Unregistered changes detected | Change governance coverage | Analyze causes of out-of-band changes |

Each metric needs a definition, data source, measurement period, owner, and action threshold. Do not set targets of zero emergency changes or zero exceptions; instead ensure they are controlled, recorded, and properly approved.

## 22. Practical example: external vendor API integration

An enterprise wants to integrate its order management system with a SaaS vendor's customer support platform. The change enables the SaaS platform to receive order IDs, delivery statuses, customer names, and contact details so support staff can respond to customers.

### 22.1. Change description

- Add an API connection from the order system to the SaaS platform.
- Create a service account and API key.
- Transmit order data and contact details.
- Allow vendor support staff access to partial records.
- Log API transactions and access activities.

### 22.2. Assets and impacts

Contact details and order histories may constitute personal data or sensitive business data. The order system is a critical service for delivery operations. The SaaS platform becomes a new data recipient and processor while introducing dependencies on the vendor's API and identity services.

### 22.3. Risk scenarios

| Scenario | Cause/Change | Impact |
|---|---|---|
| Data exposure via API | API key leaked or overly broad query permissions | Unauthorized parties read data of multiple customers |
| Wrong record access | API fails to check authorization per customer ID | Staff can view data beyond needed scope |
| Erroneous data modification | API allows writing order status beyond intended purpose | Delivery details altered without authorization |
| Integration outage | SaaS platform or API unavailable | Support staff lack information to handle requests |
| Loss of investigation capability | API logs not forwarded or protected | Difficult to trace access source and impact scope |
| Processor risk | Sub-processor or support team has unintended access | Data accessed or processed out of scope |

### 22.4. Proposed measures

- Use a dedicated service account, least privilege, and expiring/rotated keys.
- Enforce strong mutual authentication and restrict connection sources.
- Enforce object-level authorization checks on the API side.
- Transmit only necessary fields; consider masking data unneeded for support.
- Grant read-only access if business operations do not require writing data.
- Apply rate limiting, request size caps, and anomaly detection.
- Encrypt in transit, protect secrets, and restrict access.
- Forward logs to an independent monitoring system and test alerts.
- Assess DPA, processing locations, sub-processors, and retention limits.
- Test authorization, expired tokens, auth failures, cross-customer access, and rollback.

### 22.5. Approval and closure conditions

Before deployment, the data owner confirms data fields and purposes; information security confirms API controls; legal/privacy reviews relevant obligations; the service owner confirms operational fallback if the API fails. Post-deployment, operations verifies live permissions, logs, alerts, and test outcomes. Unneeded keys or temporary privileges must be revoked.

If the SaaS platform cannot enforce per-customer access control or provide adequate sub-processor details, risk must be reassessed before expanding data exposure.

## 23. Common mistakes

- **Assessing too late:** reviewing security only after design or deployment is complete.
- **Examining only the modified component:** overlooking dependent systems, data, and controls.
- **Using generic checklists:** writing "no security impact" without justification.
- **Treating CIA as slogans:** failing to tie attributes to concrete assets and scenarios.
- **Ignoring privacy:** adding personal data flows without assessing purpose, recipients, and locations.
- **Trusting design docs:** failing to verify live configurations and permissions.
- **Inconsistent risk scoring:** lacking defined scales or failing to explain rationale.
- **Lowering scores for planned controls:** not verifying actual implementation and effectiveness.
- **Overlooking vendors and sub-processors:** failing to assess processing chains and dependencies.
- **Lacking go/no-go criteria:** deploying changes despite unmet security conditions.
- **Not testing rollbacks:** recovery plans failing when data or schemas have changed.
- **Abusing emergency changes:** using emergency workflows to bypass normal approvals.
- **Skipping post-reviews:** failing to verify temporary privileges, logs, alerts, and live configs post-deployment.
- **Closing records on verbal claims:** lacking evidence showing controls work properly.
- **Failing to update risk records:** new impacts never transferred to the risk register or control catalog.

## 24. Self-check exercise

**Scenario:** An organization plans to migrate its HR database from an on-premises server to a cloud-managed database service. Data includes identity records, employment contracts, payroll data, and leave records. The vendor will manage platform patching and backups; internal IT will continue managing application configuration and access accounts. The project wants to complete the move within a short maintenance window. Currently, backup procedures are tested quarterly and access logs are stored in an internal SIEM.

Complete the following tasks:

1. Identify scope, assets, owners, and stakeholders who must participate in the assessment.
2. Compare data flows, admin permissions, processing locations, and controls pre- and post-change.
3. Develop at least four risk scenarios covering confidentiality, integrity, availability, and privacy.
4. Identify required controls for encryption, keys, IAM, logging, backups, and sub-processors.
5. Propose testing methods and go/no-go criteria.
6. Define the rollback plan, stop conditions, and required evidence.
7. State how residual risk should be assessed and who holds acceptance authority.

A sound approach should identify HR data as highly sensitive, evaluate vendor locations and access rights, key management responsibilities, backup scope, and log accessibility. Testing must cover data export/import, record integrity, role-based access control, recovery within RTO/RPO, log forwarding, and support access revocation. A short maintenance window must not eliminate critical approvals or testing. If recoverability or access control cannot be demonstrated, adjust the deployment schedule or scope and escalate risk per authority.

## Conclusion

Security impact assessment helps organizations understand how a proposed change affects information assets, data, systems, controls, and security obligations. Effective assessment defines scope and before/after states, analyzes data flows and threat scenarios, inspects control gaps, evaluates residual risk, and sets clear approval conditions. Results must link to testing, deployment plans, rollbacks, and post-change verification. Executed throughout the change lifecycle, it reduces emerging risks, maintains control effectiveness, and supplies evidence for governance decisions.
