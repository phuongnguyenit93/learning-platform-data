# Continuity strategy

A continuity strategy is the set of options and arrangements designed by an organization to maintain or recover priority activities when a disruption occurs. The strategy defines how the organization will continue delivering critical products, services, and processes—using which people, locations, technology, data, suppliers, and alternate resources—within defined time limits and service levels.

The continuity strategy is built upon Business Impact Analysis (BIA), risk assessment, and stakeholder requirements. BIA identifies which activities are critical, how disruption causes impact over time, and the maximum tolerable disruption. From there, the organization selects options such as working from an alternate site, manual operations, failing over to standby systems, restoring data, using alternate suppliers, or temporarily reducing service levels.

In the **SECURITY_GOVERNANCE_RISK** module, continuity strategy connects risk governance, information security, vendor management, operations, and executive decision-making. The strategy must account for cybersecurity incidents, data loss, infrastructure failures, staffing disruptions, site incidents, supplier unavailability, and concurrent events. The goal is not merely restarting systems, but recovering business operations in priority order with appropriate security and evidence.

## 1. Objectives and scope of continuity strategy

A sound continuity strategy enables the organization to know in advance what must be maintained, how long disruption can be tolerated, which fallback options apply, and who holds activation authority. When an incident strikes, response teams can execute pre-prepared decisions rather than improvising under pressure.

A business continuity strategy aims to:

- sustain priority activities and services at a minimum acceptable level;
- limit impacts on customers, employees, partners, and the community;
- recover activities within target timeframes;
- protect people, data, assets, and legal obligations;
- identify alternate resources when primary sites, personnel, or systems are unavailable;
- manage dependencies across processes, technology, and suppliers;
- coordinate Business Continuity Plans (BCP), Disaster Recovery (DR), incident response, and crisis management;
- establish a basis for investments in redundancy, recovery, and insurance;
- maintain testing, exercising, and continuous improvement capabilities.

Scope may cover the entire enterprise, a legal entity, a business unit, a product, a service, a site, or a process. Scope must be clearly defined to avoid plans that cover IT systems while omitting people, partners, sites, or business processes.

## 2. Distinguishing BCP, DR, incident response, and crisis management

These capabilities are related yet carry distinct objectives and scopes. They must be coordinated within a unified incident and continuity governance model.

| Capability | Objective | Key Question |
|---|---|---|
| Business Continuity Management (BCM) | Govern the capability to sustain operations during disruptions | How does the organization prepare and improve continuity capability? |
| Business Continuity Plan (BCP) | Guide sustaining/recovering business operations | How do business teams continue work? |
| Disaster Recovery (DR) | Restore IT systems, data, and infrastructure | How are technology and data recovered? |
| Incident response | Detect, analyze, contain, and resolve incidents | What incident is occurring and how do we contain it? |
| Crisis management | Coordinate executive-level decisions during crises | Who makes strategic decisions, manages communications, and allocates resources? |
| Emergency response | Protect people and respond to immediate emergencies | How do we ensure immediate safety? |

For example, a ransomware attack may trigger incident response to isolate systems and investigate; crisis management to decide on notifications and resource allocation; BCP to continue business processing via fallback procedures; and DR to restore systems and data after safety is verified.

Do not equate restoring servers with recovering the business. Systems may come back online while staff lack access rights, data remains unreconciled, suppliers are unready, or customers cannot use the service.

## 3. Foundations for strategy design: BIA and risk assessment

Continuity strategy must rest on an understanding of disruption impacts and scenarios capable of causing disruption.

### 3.1. Business Impact Analysis

BIA is the process of identifying critical activities, products, and services; assessing consequences over time if disrupted; and determining required resources and recovery objectives.

BIA typically examines:

- financial and revenue impacts;
- customer and service impacts;
- legal, regulatory, and contractual obligations;
- human safety and societal impacts;
- reputation and trust;
- operational and supply chain impacts;
- dependencies on systems, data, sites, and personnel;
- escalation of impact over time.

### 3.2. Identifying priority activities

Do not pick priority activities based solely on unit titles or visibility. Examine which activities deliver critical services, fulfill mandatory obligations, support other activities, or cause major impact if halted.

Example:

| Activity | Disruption Impact | Illustrative Priority |
|---|---|---|
| Payment transaction processing | Customer transactions halt, creating reconciliation and support obligations | Very High |
| Customer support via primary channel | Customers receive no guidance or assistance | High |
| Periodic internal management reporting | Delayed decisions or internal reports | Medium |
| Non-essential data analytics | Analytics delayed without halting core services | Lower |

Priorities must be confirmed against organizational context, obligations, and actual impacts.

### 3.3. Disruption risk assessment

Risk assessment examines causes, likelihood, vulnerabilities, and control effectiveness. Scenarios may include:

- power or site infrastructure outages;
- network or telecommunications failures;
- cloud region or platform service failures;
- data corruption or deployment errors;
- ransomware, sabotage, or intrusions;
- key personnel unavailability;
- critical supplier loss of service capability;
- physical incidents, natural disasters, or pandemics;
- process errors, fraud, or human mistakes;
- concurrent incidents at primary and standby sites.

BIA answers what matters and how impact escalates over time; risk assessment identifies which events could cause disruption and what controls are needed. The two activities complement each other.

## 4. Terminology and recovery objectives

Time and data objectives must be clearly defined to select strategies and verify capability.

### 4.1. Maximum Tolerable Period of Disruption (MTPD)

MTPD is the maximum time an organization can tolerate disruption to an activity before impact becomes unacceptable under defined criteria. Some organizations use Maximum Tolerable Downtime (MTD) or Maximum Acceptable Outage (MAO) with their own definitions. Terminology must be standardized in policy rather than assuming terms are always identical.

### 4.2. Recovery Time Objective (RTO)

RTO is the target duration to recover an activity, system, or service after disruption. RTO must be shorter than tolerable disruption limits while accounting for detection, decision, activation, restoration, verification, and service resumption.

RTO is not merely backup restore job duration. If restoring servers takes 2 hours yet verifying data, restoring access rights, and completing business reconciliation take 5 more hours, actual service recovery time must include those steps.

### 4.3. Recovery Point Objective (RPO)

RPO is the maximum acceptable data loss, typically expressed as a timespan of data that may be lost upon recovery. For example, a 15-minute RPO means the organization targets capping data loss at roughly 15 minutes of activity, subject to agreed reference points and measurement rules.

RPO must align with data and business processes. One system may hold multiple data types with different needs: financial transactions demand very low data loss, while analytics data may tolerate longer intervals.

### 4.4. Minimum Business Continuity Objective (MBCO)

MBCO is the minimum level of products/services or activities the organization must sustain during disruption to meet priority needs. MBCO may specify transaction counts, service percentages, customer segments, functions, or minimum processing capacity.

For instance, during full recovery, a support center may keep intake channels open for emergencies and handle priority cases while temporarily restricting advanced reporting.

### 4.5. WRT and actual recovery time

Work Recovery Time (WRT) is the time required to complete remaining tasks after systems or activities are restored—such as reconciliation, data re-entry, backlog clearance, and accuracy checks. Planning must factor in WRT so infrastructure startup is not mistaken for stabilized business operations.

### 4.6. Relationships among objectives

~~~text
MTPD / MAO: maximum tolerable disruption limit
RTO: target recovery time for activity/service
RPO: acceptable data loss threshold
MBCO: minimum operational level to sustain
WRT: time to complete post-restoration work
~~~

RTO must sit within MTPD per organizational definitions. RPO is not recovery time; MBCO is not a time figure. Objectives must be confirmed with business owners and tested for technical, financial, and operational feasibility.

### 4.7. Objective examples

| Activity | Illustrative MTPD | Target RTO | Target RPO | MBCO |
|---|---:|---:|---:|---|
| Critical transaction processing | 4 hours | 1 hour | 5 minutes | Maintain approved minimum transaction channel |
| Urgent customer support | 8 hours | 2 hours | 30 minutes | Receive and handle priority requests |
| Internal analytical reporting | 3 days | 1 day | 24 hours | Non-essential reports may be deferred |

Numbers only illustrate phrasing, not universal benchmarks. Actual targets must come from BIA, obligations, and recovery capability.

## 5. From BIA to strategy selection

After BIA, the organization must select appropriate strategies for each priority activity and supporting resource.

General process:

~~~mermaid
flowchart TD
    A[Scope and context] --> B[Business Impact Analysis]
    B --> C[Disruption risk assessment]
    C --> D[Define MTPD, RTO, RPO, MBCO]
    D --> E[Analyze resources and dependencies]
    E --> F[Develop continuity options]
    F --> G[Evaluate costs, benefits, and risks]
    G --> H[Approve strategy]
    H --> I[BCP, DR, and playbooks]
    I --> J[Exercise, measure, and improve]
    J --> B
~~~

### 5.1. Defining activity requirements

For each priority activity, record:

- service and outputs;
- customers or service recipients;
- operating hours and seasonality;
- MTPD, RTO, RPO, and MBCO;
- required personnel and skills;
- applications, data, and infrastructure;
- locations and equipment;
- suppliers and connectivity;
- legal and contractual obligations;
- upstream/downstream dependent processes.

### 5.2. Developing multiple options

Do not jump to a single option before understanding alternatives. Compare manual operations, alternate sites, redundant capacity, cloud failover, alternate suppliers, or service prioritization by customer segment.

### 5.3. Evaluating trade-offs

Each strategy must evaluate:

- deployment lead time and recovery time;
- capital and operational costs;
- complexity;
- scalability;
- supplier dependency level;
- security and privacy risks;
- ability to meet RTO/RPO;
- testability;
- concentration risk and common-cause events;
- staffing and skill demands.

### 5.4. Approval and documentation

Business owners confirm requirements, risk owners evaluate risks, IT/operations verify feasibility, finance reviews costs, legal/compliance checks obligations, and authorized leadership approves the strategy. Decisions require rationale and review dates.

## 6. Categories of continuity strategies

Strategies typically combine multiple options. No single choice fits every activity.

### 6.1. People strategies

- cross-train to reduce reliance on one individual;
- designate alternates and delegated authorities;
- maintain emergency contact lists;
- establish remote work capabilities;
- provide backup devices and connectivity;
- ensure health, safety, and employee support;
- define minimum staffing for MBCO;
- control access rights when mobilizing alternate personnel.

### 6.2. Process strategies

- controlled manual procedures;
- offline forms and work logs;
- prioritizing customers and transactions;
- temporarily suspending non-essential functions;
- transferring work across teams or sites;
- post-disruption reconciliation and data re-entry;
- alternate approval mechanisms;
- backlog clearance workflows.

Manual procedures must limit recorded data, authorized access, record security, and post-recovery re-entry controls. Uncontrolled spreadsheets or personal email should not be used to handle sensitive data.

### 6.3. Location strategies

- remote work;
- relocating to an alternate office or facility;
- utilizing standby workspace;
- shifting operations to another unit or location;
- provisioning hardware, connectivity, and physical controls;
- evaluating geographic separation and shared risks between primary/alternate sites.

Alternate sites must have power, networking, hardware, access rights, capacity, and physical security. If two sites sit in the same hazard zone affected by a single event, independence may be insufficient.

### 6.4. Technology strategies

- hardware or infrastructure redundancy;
- failover to another site/region;
- active-active or active-passive designs;
- clustering and high availability;
- backup/restore;
- images or infrastructure-as-code for rebuilding;
- alternate environments;
- switching to another SaaS service or platform;
- load-shedding or degraded-mode operation.

High availability reduces outages from certain component failures, but does not automatically replace backup or DR. Logic bugs, malware, or accidental deletions can replicate to both sides.

### 6.5. Data strategies

- scheduled and incremental backups;
- independent or immutable copies where appropriate;
- replication;
- point-in-time recovery;
- offline copies or segregated permissions;
- integrity verification;
- dependency-ordered restoration;
- data reconciliation and handling of in-flight transactions.

Replication is not always backup. If data is deleted or encrypted without authorization, changes can replicate. Independent copies and recovery points enabling return to a clean state are required.

### 6.6. Supplier strategies

- pre-vetted alternate suppliers;
- standby contracts or capacity reservations;
- data and configuration portability rights;
- options to use substitute services;
- priority support mechanisms;
- escalation procedures;
- rights to receive evidence and audit;
- exit and transition plans.

Do not assume a supplier can immediately scale capacity during a crisis. Supplier capabilities, SLAs, quotas, service regions, and dependencies must be verified.

### 6.7. Communication strategies

- backup internal communication channels;
- up-to-date contact directories;
- messaging for customers, partners, and employees;
- designated spokespersons;
- notification templates;
- approval and legal review mechanisms;
- contingencies when primary email, telephony, or collaboration tools fail.

Communication must be accurate, authorized, and compliant with notification obligations. Do not publish unverified details or information that could heighten security risk.

## 7. Technology redundancy strategies

Redundancy models are typically distinguished by readiness level and time required to restore operations.

### 7.1. Backup and restore

Backup and restore stores copies of data/configurations and restores them when needed. This option may cost less than always-on standby sites, yet rebuild, data transfer, verification, and reconciliation times can be lengthy.

Suitable for activities whose RTO/RPO permits longer recovery times, provided backup and restore are regularly tested.

### 7.2. Cold site

A cold site is an alternate location or environment with basic infrastructure that requires time to install hardware, configure systems, or load data before operating. Ongoing costs are generally lower, but RTO can be long.

### 7.3. Warm site

A warm site provides partial infrastructure, configurations, or periodically synchronized data. Some steps remain before switching operations, making recovery typically faster than a cold site.

### 7.4. Hot site

A hot site maintains near-ready infrastructure and configurations with data synchronized via suitable mechanisms. Operations can resume faster, at higher cost and complexity.

### 7.5. Active-passive

The primary system handles traffic while the standby system stays idle or receives synchronized data. When the primary fails, operations shift load to the standby following defined procedures.

Verify:

- replication lag;
- activation and region switchover capability;
- network, DNS, and identity configuration;
- capacity on the standby side;
- failback capability;
- data consistency.

### 7.6. Active-active

Multiple sites/regions actively serve traffic simultaneously. This model can reduce switchover time but demands complex data consistency, routing, error handling, and operational design.

Active-active does not automatically guarantee zero data loss or zero outage. Evaluate failure modes, split-brain scenarios, data conflicts, shared dependencies, and orchestration capability.

### 7.7. Strategy comparison

| Strategy | Readiness Level | Relative RTO | Cost / Complexity | Notes |
|---|---|---|---|---|
| Backup/restore | Low to medium | Longer | Low to medium | Requires restore testing and backup protection |
| Cold site | Low | Long | Lower | Heavy preparation needed upon activation |
| Warm site | Medium | Medium | Medium | Requires completing config/data sync |
| Hot site | High | Shorter | High | Requires synchronization, operations, and testing |
| Active-passive | High | Short to medium | High | Requires testing failover/failback |
| Active-active | Very high in some designs | Can be very short | Very high | Complex data consistency and failure modes |

This ordering is relative. Actual RTO/RPO depend on architecture, data volume, capacity, processes, and test results.

## 8. Data recovery and backup protection strategies

Data is a critical asset for many services. A continuity strategy must ensure copies remain recoverable and cannot be destroyed alongside primary systems.

### 8.1. Backup principles

- identify data and configurations requiring protection;
- schedule according to RPO;
- define retention and storage needs;
- encrypt at rest and in transit;
- restrict read, delete, and modify permissions;
- segregate backup administrative identities;
- protect copies against ransomware and unauthorized deletion;
- monitor jobs, errors, and capacity;
- check integrity;
- perform restore tests.

### 8.2. 3-2-1 and variants

The 3-2-1 rule is commonly used as guidance: maintain multiple copies, across different media types or storage domains, with at least one copy isolated from the primary environment. Some organizations extend this with offline/immutable copies and recovery validation. Choose designs suited to the threat model, platform, and RPO/RTO.

### 8.3. Immutable and offline backups

Immutable backups restrict modification or deletion during a protected retention window. Offline backups are disconnected from routine network access. Both reduce ransomware risk, yet require permission governance, retention management, recovery procedures, and usability testing.

### 8.4. Restore validation

Restore testing must verify:

- recovered data is readable;
- consistency and integrity;
- applications function with the restored data;
- permissions and configurations are accurate;
- data satisfies the RPO point;
- restoration time meets RTO;
- business teams can reconcile and resume operations.

A backup job reporting success does not prove data can be restored.

### 8.5. Recovery sequence

Some systems depend on others. Sequencing may include identity, network, DNS, key management, databases, middleware, applications, monitoring, and customer-facing channels. Map dependencies and maintain a tested recovery sequence.

## 9. Business operations continuity strategies

Not every activity can immediately switch to standby technology. Many processes require manual workarounds or minimum service levels.

### 9.1. Manual workarounds

Manual procedures may include:

- receiving requests via alternate channels;
- using approved forms;
- recording transactions in controlled logs;
- prioritizing based on criteria;
- enforcing dual approval;
- preserving evidence and numbering transactions;
- re-entering and reconciling post-recovery.

### 9.2. Mitigating risks of manual processes

Manual workflows can increase risks of fraud, errors, data exposure, and missing audit trails. Define:

- minimum data fields recorded;
- storage location and authorized access;
- cross-checking controls;
- permitted transaction limits and types;
- protection of forms;
- handling of duplicate or incomplete records;
- re-entry and reconciliation procedures;
- cutoff criteria to end manual mode.

### 9.3. Degraded service

Degraded service is an operating state delivering reduced service while preserving priority functions. For example, a platform may pause advanced reporting or non-essential features to sustain core transactions.

MBCO must explicitly state which functions stay active, which pause, which customer segments receive priority, and the criteria for returning to normal service levels.

### 9.4. Backlog recovery

Once systems recover, the organization must clear backlogs. Define priority order, data sources, duplicate prevention, reconciliation, and customer notifications. Restoring systems without clearing backlogs leaves business operations short of normal functioning.

## 10. People and location strategies

Continuity depends on skilled personnel and workable environments.

### 10.1. Alternate personnel

- identify critical roles and backups;
- cross-train;
- maintain operational documentation;
- define delegated authorities;
- manage contact lists;
- maintain on-call rosters and call-out procedures;
- govern access when mobilizing alternates.

### 10.2. Remote work

A remote work strategy requires:

- managed devices;
- MFA and endpoint protection;
- secure connectivity;
- least-privilege access;
- backup collaboration channels;
- user support;
- rules for protecting information when working from uncontrolled locations.

Remote work does not fit every role. Certain operations require specialized equipment, physical access, or segregation of duties.

### 10.3. Alternate locations

Evaluate alternate sites for:

- accessibility and safety;
- power, network, and equipment;
- seating capacity;
- distance and common-cause risks;
- access control and physical security;
- essential support and amenities;
- ability to sustain operations for the required duration.

### 10.4. Multi-site events

Natural disasters, regional power failures, telecom outages, or health crises can impact primary and alternate sites simultaneously. Consider geographic diversity, independent utility/telecom providers, remote work, and distributed staffing.

## 11. Supplier and supply chain strategies

Cloud providers, telecoms, payment processors, identity providers, data centers, and support vendors can be critical dependencies. Internal BCP is insufficient if suppliers cannot sustain services.

### 11.1. Identifying dependencies

For each service, know:

- direct suppliers and subprocessors;
- supplied services and assets;
- data and access rights;
- SLAs and recovery commitments;
- geographic regions and failure domains;
- substitutability;
- switching lead time;
- technical and contractual dependencies;
- emergency contact channels.

### 11.2. Evaluating continuity capability

Request appropriate evidence from suppliers:

- BCP/DR overview;
- exercise outcomes or assurance reports;
- service RTO/RPO targets;
- backup, failover, and recovery mechanisms;
- incident notification and escalation;
- list of critical subprocessors;
- capacity scaling capability;
- data return/export mechanisms;
- exit and transition plans.

Do not rely merely on assertions that "the service has HA." Verify scope, period, limitations, and customer responsibilities under the shared responsibility model.

### 11.3. Multi-provider and alternate suppliers

Using multiple suppliers reduces single-vendor dependency yet increases complexity, cost, and integration risk. Evaluate:

- whether data is portable;
- whether formats and APIs are compatible;
- whether identities and permissions can transition;
- whether contracts permit switching;
- whether standby capacity is reserved;
- whether the alternate supplier operates on independent infrastructure.

### 11.4. Concentration risk

Two suppliers may rely on the same underlying cloud platform, data center, or carrier. Examine downstream dependencies to avoid assuming two vendors equal two independent failure domains.

## 12. Communication and crisis coordination strategies

During disruption, missing or contradictory information amplifies impact. Communication strategies must be prepared beforehand.

### 12.1. Target groups

- employees and management;
- customers;
- partners and suppliers;
- regulatory authorities;
- shareholders or board of directors;
- emergency responders and insurers;
- media/public as needed.

### 12.2. Principles

- only authorized spokespersons speak publicly;
- information must be verified;
- messages clearly state affected services and required actions;
- avoid disclosing unnecessary sensitive details;
- meet statutory and contractual notification deadlines;
- provide updates on an agreed cadence;
- archive copies and timestamps of notifications.

### 12.3. Backup communication channels

If primary email or collaboration tools are impacted, the organization needs controlled alternate channels, offline contact lists, recipient verification mechanisms, and information protection workflows. Do not shift to unapproved personal channels without risk assessment.

### 12.4. Crisis management team

The crisis management team may include sponsor/CEO, business owners, operations, CISO, legal, communications, HR, and vendor management. This team decides priorities, resources, messaging, and organizational impact acceptance.

## 13. Strategies by disruption scenario

A strategy must be tested against multiple scenarios rather than a single situation.

### 13.1. System or cloud region outage

Options may include:

- activating DR in dependency order;
- shifting traffic to a standby region;
- verifying data and replication lag;
- checking identity, DNS, network, and keys;
- testing applications and integrations;
- issuing service status updates;
- monitoring backlogs and reconciliation.

### 13.2. Ransomware or intrusion

Strategy must coordinate:

- incident response to isolate and investigate;
- protecting backups and credentials;
- identifying clean recovery points;
- restoring inside a verified environment;
- verifying integrity and security prior to reconnection;
- handling notification obligations;
- monitoring for re-compromise.

Do not restore immediately from unverified copies, as malware or tampered data may be reintroduced.

### 13.3. Site or power loss

Options may include:

- ensuring human safety;
- activating remote work or alternate sites;
- checking hardware and connectivity;
- assigning minimum staffing;
- transferring priority operations;
- coordinating with power, telecom, and facility providers.

### 13.4. Critical supplier outage

Options may include:

- triggering escalation and emergency contacts;
- determining affected service/data scope;
- switching to alternate options or degraded mode;
- invoking contractual support entitlements;
- exporting data if still feasible;
- assessing notification obligations;
- updating concentration risk and exit plans.

### 13.5. Key personnel shortage

Options may include:

- activating alternates;
- transferring authorities and responsibilities;
- following documented procedures;
- prioritizing core functions;
- redeploying staff from other units;
- maintaining approvals and segregation of duties.

### 13.6. Concurrent or prolonged events

A prolonged event can exhaust resources, device batteries, supplier capacity, or on-call staff. Define multi-shift coverage, resource replenishment, supply logistics, and staff rotation. Scenarios must consider combined failures such as cloud outage alongside carrier outage or inaccessible standby sites.

## 14. Designing recovery strategies by tier

Not every activity requires the same redundancy level. Tiering can be derived from BIA.

| Tier | Illustrative Description | Potentially Suitable Strategies |
|---|---|---|
| Tier 0 / Critical | Cannot tolerate extended outage; severe impact | Active-active/active-passive, automated or rapid failover, continuous monitoring |
| Tier 1 / High | High priority with short tolerable downtime | Warm/hot standby, replication, frequent DR tests |
| Tier 2 / Moderate | Tolerates longer outage window | Backup/restore, alternate environment, manual procedures |
| Tier 3 / Low | Deferrable or processed later | Priority-scheduled restoration and appropriate backup data |

Tiers are an internal grouping model, not a mandatory standard. Organizations must define thresholds linked to RTO/RPO/MBCO targets.

### 14.1. Dependency-ordered recovery

Priority activities may depend on:

- identity and authentication;
- DNS and networks;
- key management and secrets;
- databases and message queues;
- APIs and suppliers;
- staff and approval authorities;
- hardware and locations.

Tiering applications without tiering foundational services renders recovery plans unworkable.

### 14.2. Capacity and redundancy limits

Standby environments must hold sufficient capacity to meet MBCO or target load. If capacity covers only a subset of users, define prioritization rules, caps, and communications.

## 15. Strategy governance and activation

A strategy has value only when accountable people know when and how to activate it.

### 15.1. Activation triggers

Triggers may include:

- activity disruption exceeding thresholds;
- projected RTO at risk of breach;
- primary site unsafe or unusable;
- data or systems compromised;
- critical supplier unable to deliver;
- staffing dropping below minimum levels;
- regulatory or executive directive;
- events eliminating customer service capability.

### 15.2. Activation authority

Policy must designate:

- detectors and reporters;
- incident commander;
- business continuity coordinator;
- crisis management team;
- authority to declare major disruption;
- authority to relocate operations or trigger DR;
- alternates when primary holders are unavailable.

Activation decisions must not hinge on a single individual. Delegation and escalation mechanisms are mandatory.

### 15.3. Incident severity levels

Levels may be defined as:

- **Level 1:** localized disruption handled within a team;
- **Level 2:** affects a single service or unit, requiring cross-team coordination;
- **Level 3:** affects critical services, requiring BCP/DR activation;
- **Level 4:** widespread crisis requiring crisis management and executive leadership.

These are illustrative. Organizations must define thresholds by impact, scope, duration, and obligations.

### 15.4. Activation workflow

~~~mermaid
flowchart TD
    A[Detect disruption] --> B[Assess safety and impact]
    B --> C{Exceeds activation threshold?}
    C -- No --> D[Handle via standard incident process]
    C -- Yes --> E[Notify authorized decision-makers]
    E --> F[Activate BCP / DR / Crisis]
    F --> G[Prioritize people and critical activities]
    G --> H[Execute continuity procedures]
    H --> I[Monitor MBCO, RTO, RPO]
    I --> J[Recover and verify]
    J --> K[Transition to normal operations]
    K --> L[Post-incident review]
~~~

## 16. BCP and DR plans must translate strategy into action

Continuity strategy describes choices and principles. BCP/DR plans specify who does what, in what order, with what information and resources.

### 16.1. BCP contents

- scope and objectives;
- activation criteria and severity levels;
- roles, leads, and alternates;
- priority activity list;
- MBCO and priority sequence;
- people, location, and process contingencies;
- communication channels;
- suppliers and dependencies;
- action checklists;
- criteria for returning to normal operations;
- logging forms and evidence collection.

### 16.2. DR plan contents

- in-scope systems and assets;
- recovery architecture;
- RTO/RPO;
- recovery sequence;
- backups and recovery points;
- identities, permissions, and config details;
- networking, DNS, keys, and secrets;
- failover/failback procedures;
- data and application validation;
- approvers and support contacts;
- logs, evidence, and closure criteria.

### 16.3. Runbooks

Runbooks provide detailed technical or operational steps for a specific task. Runbooks require owners, versions, prerequisites, required permissions, verification steps, and error handling. Do not store them solely in personal accounts or locations inaccessible when primary systems are down.

### 16.4. Protecting plans

Continuity plans may contain system diagrams, contact details, backup locations, and vulnerabilities. Control access permissions, store offline or independently accessible copies, protect integrity, and verify accessibility during incident scenarios.

## 17. Testing and exercises

An untested strategy is merely an assumption. Organizations must verify processes, people, technology, data, and dependencies.

### 17.1. Testing formats

| Format | Description | Objective |
|---|---|---|
| Document review | Review plans and contact lists | Confirm plans remain accurate and complete |
| Checklist test | Check prerequisites, permissions, and resources | Catch basic omissions |
| Tabletop exercise | Discuss scenario and decisions | Test roles, coordination, and escalation |
| Walkthrough | Step through actions sequentially | Verify understanding and executability |
| Technical recovery test | Execute restore/failover in controlled scope | Test technical steps and recovery times |
| Functional exercise | A team executes real tasks | Test processes and coordination |
| Full-scale exercise | Broad exercise across multiple teams and sites | Test comprehensive coordination |
| Supplier exercise | Participate in or review supplier exercises | Verify external dependencies |

### 17.2. Exercise design

Each exercise requires:

- objectives and scope;
- scenario and assumptions;
- exercise controller;
- participants and observers;
- safety and abort conditions;
- success criteria;
- test data and environment;
- time and decision logging methods;
- evaluation methodology;
- post-exercise remediation plan.

### 17.3. Testing RTO and RPO

Measure time from event identification per the agreed start point until the service satisfies recovery criteria. Measure RPO by identifying the latest restored data point and comparing against allowed data loss. Record detection, approval, activation, restoration, verification, and WRT durations.

### 17.4. Isolated restore testing

Restoring data in an isolated test environment validates backups without impacting production. Verify applications, permissions, keys, integrity, and business processing capability.

### 17.5. Exercising without introducing new risks

Do not test failover, restore, or manual procedures on production without approval, scope, maintenance windows, monitoring, and abort plans. Ransomware exercises must avoid introducing live malware into unisolated environments.

## 18. Evaluating outcomes and driving improvement

After an exercise or real incident, determine what worked, what failed, and what must change.

### 18.1. Evaluation items

- were RTO/RPO/MBCO targets met?
- were activation triggers and decisions timely?
- were contact lists and roles accurate?
- did alternates possess sufficient competence and access?
- were backups restorable?
- were dependencies and suppliers available?
- was communication timely and accurate?
- did manual workflows protect data and control transactions?
- were new risks or obligation breaches introduced?
- were plans accessible and usable during the incident?

### 18.2. After Action Review

A post-exercise/post-incident report should capture:

- objectives and scenario;
- timeline;
- decisions and decision-makers;
- outcomes versus criteria;
- strengths and areas for improvement;
- root causes of variances;
- actions, owners, and deadlines;
- completion evidence;
- retest date.

### 18.3. Action management

Corrective actions require accountable owners, deadlines, and closure criteria. Overdue critical actions must be escalated. Do not close findings merely because documentation was updated; verify the change actually works.

## 19. Managing residual risk and costs

Continuity strategies create trade-offs among recovery speed, cost, and complexity. Not every activity requires active-active or very short RTO.

### 19.1. Cost-benefit comparison

Costs may include:

- redundant infrastructure;
- licensing and service fees;
- backup/replication storage;
- on-call staffing and skills;
- facilities and equipment;
- testing and exercises;
- supplier contracts;
- switching and operational costs.

Benefits may include:

- reduced downtime and losses;
- sustained revenue and services;
- reduced legal and contractual impacts;
- improved customer responsiveness;
- protected data and reputation;
- reduced single-point-of-failure dependency.

### 19.2. Risk-aligned strategy

Invest commensurate with criticality, impact, obligations, and tolerance. If resources are insufficient to achieve targets, escalate to adjust business targets, service design, or budget; never record an unachievable RTO.

### 19.3. Residual risk

Even with DR sites, backups, and alternate suppliers, risks remain—such as concurrent events, pre-backup data corruption, process failures, staffing gaps, or identity dependencies. Residual risks must be logged, monitored, and accepted under appropriate authority.

## 20. Roles and responsibilities in continuity strategy

| Role | Responsibilities |
|---|---|
| Board/Executive management | Approve policy, priorities, resources, and material risks |
| Business owner | Define priority activities, MBCO, and recovery objectives |
| BCM manager/coordinator | Coordinate BIA, strategy, plans, exercises, and improvements |
| Process owner | Maintain processes and fallback procedures |
| CISO/security | Integrate security risk into continuity, coordinate incident response and secure recovery |
| IT/DR owner | Design, operate, and test technology recovery solutions |
| Operations/SRE | Maintain runbooks, monitoring, capacity, and support recovery |
| Data owner | Define data requirements, RPO, retention, and verify integrity |
| HR | Alternate staffing, safety, and employee communications |
| Facilities | Sites, power, equipment, and facility safety |
| Procurement/vendor manager | Manage supplier continuity capability and commitments |
| Legal/compliance/privacy | Define obligations, notifications, and retention requirements |
| Communications | Prepare messaging and coordinate spokespersons |
| Internal audit | Independently evaluate BCM adequacy and effectiveness |

### 20.1. Reference RACI

| Activity | Executive | BCM coordinator | Business owner | IT/DR | CISO/GRC | Supplier owner |
|---|---|---|---|---|---|---|
| Approve BCM policy | A | R | C | C | C | I |
| Conduct BIA | I | R | A | C | C | C |
| Define MBCO/RTO | I | R | A | R | C | C |
| Design continuity strategy | A | R | R | R | C | C |
| Build BCP/DR plans | I | A | R | R | C | C |
| Exercises and testing | I | A/R | R | R | C | C |
| Crisis activation | A | R | R | R | C | C |
| Approve residual risk | A per authority | C | R | C | C | I |
| Post-exercise improvement | I | A/R | R | R | C | C |

RACI must be tailored to organizational structure and authority matrices.

## 21. Records and evidence

A continuity program must retain evidence proving strategies were analyzed, approved, implemented, and tested.

Records may include:

- BCM policy and scope;
- inventory of activities/products/services;
- BIA and impact criteria;
- risk assessments and scenario register;
- RTO, RPO, MTPD/MAO, and MBCO;
- continuity strategy and investment decisions;
- BCP, DR plan, crisis plan, and runbooks;
- contact directories and roles;
- supplier contracts and evidence;
- backup/restore and failover test results;
- exercise plans, minutes, and reports;
- action tracker and remediation evidence;
- activation decisions and real-incident timelines;
- post-incident reports and lessons learned.

### 21.1. Evidence quality

Evidence must match scope, showing date, source, executor, and outcome. For example, a successful backup report does not replace a restore test result; tabletop minutes do not prove technical failover worked.

### 21.2. Protecting plans and information

Plans may contain personal phone numbers, infrastructure diagrams, standby locations, configurations, and sensitive information. Control permissions, encrypt, keep independently accessible copies, and review recipient lists. Plans must remain available when primary document management systems are down.

## 22. Continuity governance metrics

Metrics should reflect both readiness and recovery outcomes.

| Metric | Meaning |
|---|---|
| BIA coverage | Percentage of critical activities with valid BIA |
| Strategy coverage | Percentage of priority activities with approved strategy |
| Plan coverage | Percentage of activities with appropriate BCP/DR plans |
| RTO attainment | Percentage of tests/events meeting RTO |
| RPO attainment | Percentage of tests/events meeting RPO |
| Restore success rate | Percentage of successful restore tests |
| Exercise completion | Percentage of scheduled exercises completed |
| Action closure | Percentage of post-exercise actions closed on time |
| Contact accuracy | Percentage of emergency contacts accurate |
| Supplier continuity coverage | Percentage of critical suppliers assessed for continuity |
| Plan freshness | Percentage of plans reviewed on schedule |
| MBCO achievement | Level of minimum service sustained in tests/events |

Do not rely on a single metric to conclude continuity capability. For instance, a high exercise rate means little if scenarios are simplistic, omit dependencies, or fail to measure RTO/RPO.

## 23. Example: continuity strategy for a payment platform

An enterprise operates an online payment platform. The service processes customer transactions, integrates with banks and an identity provider, and carries reconciliation and reporting obligations.

### 23.1. BIA

Priority activities:

- transaction authentication and intake;
- transaction state recording;
- reconciliation with banks;
- customer support on transactions;
- fraud detection and handling.

Disruption impacts include halted transactions, ambiguous states, reconciliation backlogs, complaints, and notification duties. Business owners define RTO/RPO/MBCO from data, contracts, and tolerance thresholds.

### 23.2. Strategy

- **Technology:** deploy standby infrastructure in an independent failure domain; replicate data per targets; immutable backups; failover runbooks.
- **Process:** if primary systems stop, accept only permitted transaction types via fallback procedures; transactions require post-recovery reconciliation.
- **People:** maintain on-call rosters across operations, security, reconciliation, and customer support.
- **Suppliers:** confirm SLAs, escalation contacts, standby region capacity, and evidence delivery.
- **Communication:** broadcast service status updates via backup channels using pre-approved messaging.

### 23.3. Testing

An exercise assumes a cloud region becomes unavailable. Teams test activation, DNS/traffic switching, data validation, permissions, transaction reconciliation, and support channel restoration. Outcomes are compared against RTO/RPO/MBCO and variances recorded.

### 23.4. Return-to-normal criteria

Do not fail back to the primary system merely because the region returns online. Verify security, data consistency, backlogs, throughput capacity, and recurrence risk. Failback requires its own plan and approval.

## 24. Example: cloud service outage and manual fallback

A SaaS-based customer case management system suffers an extended outage. The provider has not yet restored service, and customers still need priority requests handled.

### 24.1. Activation

The service owner determines outage duration risks breaching thresholds and activates BCP. The vendor manager contacts the supplier to confirm scope and ETA. The crisis coordinator notifies relevant teams.

### 24.2. Sustaining MBCO

Support teams use pre-approved fallback forms to capture minimum required details, categorize requests, and prioritize urgent cases. The workflow enforces restricted access, dual approval for sensitive actions, and controlled recordkeeping.

### 24.3. Recovery

Once SaaS returns, teams batch-import records, check for duplicates, reconcile statuses, and verify no requests were lost. Temporary files are handled per defined retention and deletion procedures.

### 24.4. Improvement

Post-event, the organization reviews data export capability, support terms, supplier dependency, and manual procedure effectiveness. If MBCO was missed, update strategy and evaluate alternative solutions.

## 25. Common mistakes

- **DR without BCP:** restoring servers while business processes, staff, and customers remain unable to operate. Link DR to business workflows.
- **Wishful RTO/RPO:** not grounded in BIA or real capability. Verify costs, architecture, and testing.
- **Equating RTO with server boot time:** ignoring verification, WRT, and reconciliation. Measure true service recovery time.
- **Treating replication as backup:** corrupted or encrypted data replicates too. Maintain independent copies and recovery points.
- **Skipping restore tests:** backups may be unreadable or lack keys. Conduct evidence-backed restore tests.
- **Dual sites sharing a failure domain:** one event disrupts both primary and standby. Assess shared dependencies.
- **Undefined MBCO:** unclear which minimum operations must continue. Agree on functions and priority customer segments.
- **Uncontrolled manual workarounds:** elevating errors, fraud, and data leakage. Enforce limits, access controls, and reconciliation.
- **Unverified suppliers:** internal BCP rests on an unvetted SaaS or cloud provider. Assess third-party continuity.
- **Outdated contact lists:** failing to mobilize accountable personnel. Review periodically and test reachability.
- **Plans stored solely on primary systems:** inaccessible during outages. Keep protected independent copies.
- **Check-the-box exercises:** failing to measure timing, data, or dependencies. Set clear objectives and success criteria.
- **Unresolved post-exercise actions:** identical failures repeat. Assign owners, deadlines, and retest.
- **Ignoring concurrent events:** assuming standby sites or backup suppliers are always ready. Stress-test combined scenarios.
- **Unmanaged failback:** switching back prematurely causes data loss or repeat outages. Require safety criteria and approvals.

## 26. Checklist for building a continuity strategy

Scope and analysis:

- scope of products, services, legal entities, and locations is clear;
- priority activities and owners are identified;
- BIA has evaluated impact over time;
- risk scenarios and dependencies are analyzed;
- MTPD/MAO, RTO, RPO, and MBCO are agreed;
- legal, contractual, and customer requirements are reviewed.

Strategy design:

- options for people, processes, and locations exist;
- appropriate technology, data, and backup strategies are defined;
- suppliers and subprocessors are accounted for;
- communication and crisis coordination are established;
- costs, benefits, and residual risks are evaluated;
- strategy has an owner and formal approval.

Implementation and testing:

- BCP, DR plans, and runbooks are up to date;
- roles, contacts, and activation authorities are clear;
- plans remain accessible when primary systems are down;
- restore/failover and manual procedures are tested;
- exercises have defined criteria and recorded results;
- corrective actions have owners and deadlines.

Operation and improvement:

- plans are reviewed after changes;
- metrics and alert thresholds have owners;
- suppliers are periodically re-evaluated;
- exceptions and residual risks are tracked;
- lessons from incidents and exercises feed back into strategy.

## 27. Continuity strategy record template

~~~text
Strategy ID:
Business unit / legal entity:
Product / service / process:
Business owner:
BCM coordinator:
Scope and assumptions:
Critical activities:
Impact over time:
MTPD / MAO:
RTO:
RPO:
MBCO:
WRT:
People requirements:
Process/manual workaround:
Location requirements:
Technology and infrastructure:
Data and backup strategy:
Supplier / subprocessor dependencies:
Communication strategy:
Activation trigger:
Decision authority:
Recovery sequence:
Failover / failback:
Residual risks:
Cost and resource estimate:
Test method and schedule:
Evidence location:
Approver:
Review date:
~~~

Adapt the template to activity type and BCM policy. Every target must include definitions, measurement start/end points, and owner validation.

## 28. Continuity strategy quality review questions

1. Does the strategy derive from BIA and risk assessment?
2. Are priority activities and dependencies identified?
3. Are MTPD/MAO, RTO, RPO, MBCO, and WRT clearly distinguished?
4. Are objectives feasible and validated through testing?
5. Does the strategy cover people, processes, locations, technology, data, and suppliers?
6. Are cybersecurity incidents and clean recovery addressed?
7. Are backups independent and restorable?
8. Does recovery sequencing account for identity, networks, keys, and foundational dependencies?
9. Do manual procedures enforce data protection, access controls, and reconciliation?
10. Do suppliers hold appropriate continuity commitments and evidence?
11. Are triggers, activation authorities, and alternates clear?
12. Are BCP, DR plans, and runbooks accessible during primary system outages?
13. Do exercises measure RTO/RPO/MBCO and log variances?
14. Do post-exercise actions have owners, deadlines, and retests?
15. Are residual risks, costs, and approval decisions documented?

If a critical objective or dependency cannot yet be verified, log the gap and assign remediation before declaring the strategy ready.

## Conclusion

Continuity strategy defines how an organization sustains priority activities and recovers services when disruption strikes. Strategies must rest on BIA and risk assessment, clearly separate MTPD/MAO, RTO, RPO, MBCO, and WRT, and select tailored arrangements across people, processes, locations, technology, data, suppliers, and communications. BCP, DR plans, and runbooks turn strategy into action; exercises and restore tests prove actual capability. When roles, triggers, evidence, residual risk, and improvement actions are governed end to end, the organization can sustain services under control and recover in committed priority order.
