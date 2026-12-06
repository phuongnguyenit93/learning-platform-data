# Identifying Technical Owners, Business Owners, and Support Contacts

When a service experiences an incident, responders need to know who can make decisions about business impact, who understands the system deeply enough to restore it, and who handles incoming user reports. If a service profile contains only a generic team name or an unmonitored email address, tracking down the right person slows response and prolongs downtime.

A **service profile** captures core information to identify a service, clarify responsibility boundaries, and reach the right contacts throughout the operational lifecycle. Within that profile, clearly distinguish the **business owner**, **technical owner**, and **support contact**. These three roles collaborate closely yet hold accountability for different types of decisions.

In module DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, identifying these roles is part of evaluating operational readiness. A service can only be handed over safely when accountability has been accepted, contacts are reachable, and support paths operate within committed service hours.

## 1. What is a service profile used for?

A service profile is a structured source of operational information about a service. It helps internal users, support teams, on-call engineers, business managers, and dependent teams quickly answer questions such as:

- Which business process or user group does this service serve?
- Who is accountable for business outcomes and priorities?
- Which team is responsible for architecture, source code, configuration, and technical reliability?
- Where should users reach out to report bugs or request support?
- Who receives off-hours alerts, who handles next-tier escalation, and who has decision authority during major impact?
- Which systems does the service depend on, and who should be contacted when a dependency fails?

A service profile does not replace architecture docs, runbooks, on-call schedules, incident management systems, or organizational directories. It serves as the entry point, providing accurate baseline details and links to those detailed sources.

A good profile must have an update owner, a recent verification date, and accessibility for people who need it in operational situations. If the profile lives in a personal document accessible to only one person or lacks an update workflow, it quickly loses value.

## 2. Distinguishing the three core roles

### Business Owner

The Business Owner is accountable for the business purpose and outcomes supported by the service. This person understands which processes rely on the service, which user groups are affected, the severity of impact during disruptions, and how recovery priorities should be set.

Typical responsibilities include:

- Confirming the service's purpose, business scope, and user groups.
- Determining or co-determining the criticality of business flows.
- Clarifying the impact of downtime, inaccurate data, slow processing, or lost functionality.
- Aligning recovery priorities, support requirements, and stakeholder communication expectations.
- Participating in business decisions when disabling features, switching to manual workarounds, throttling transactions, or notifying customers.
- Accepting business risks within their authority and tracking committed mitigation actions.

The Business Owner does not necessarily understand source code or directly troubleshoot infrastructure failures. Nor does this role automatically equate to the approver of every technical change. The role holder must possess commensurate business authority, understand the consequences of options, and designate a backup when unavailable.

### Technical Owner

The Technical Owner is accountable for the technical health and maintainability of the service. This is typically a role within the development or platform team with deep knowledge of architecture, deployment, configuration, data, dependencies, and system failure behavior.

Typical responsibilities include:

- Maintaining architecture, dependency diagrams, and technical documentation of the service.
- Ensuring appropriate telemetry, dashboards, alerts, and SLIs/SLOs are in place.
- Identifying capacity limits, technical risks, and remediation plans for weaknesses.
- Maintaining build, release, rollback, migration, and configuration management processes.
- Creating or updating runbooks, diagnostic guides, and recovery procedures.
- Coordinating technical incident response, investigating root causes, and tracking corrective actions.
- Ensuring operations teams have the access permissions and knowledge needed to support the service.

The Technical Owner should not be expected to be personally on call at all times. There must be an accountable team, on-call schedule, or agreed support tier. For systems built across multiple teams, the profile must clearly document the boundary between the service's technical owner and the owners of individual dependencies.

### Support Contact

The Support Contact is the point of contact for users, support staff, or internal teams to report issues and receive guidance. This contact may be a service desk, support queue, helpdesk, customer support team, or dedicated support channel.

Typical responsibilities include:

- Intaking requests, recording timestamps, affected users, symptoms, and urgency.
- Triaging requests, checking initial details, and routing to the right handling team.
- Providing status updates to reporters per agreed communication procedures.
- Tracking tickets to resolution or escalating on time.
- Aggregating recurring issues and feeding them back to the Business Owner and Technical Owner.

The Support Contact does not necessarily have permissions to modify systems or authority to accept risk. The profile must clearly state whether this contact operates during business hours or 24/7, which request types are supported, and how issues escalate to technical tiers when needed.

## 3. Additional related roles to identify

Three core roles are often insufficient for operating a service with many components or high criticality. Depending on scale, the service profile should also specify:

| Role | Primary responsibility | When to list separately |
|---|---|---|
| Service Owner / Accountable Owner | Overall accountability for lifecycle, risk, and coordination across business, technical, and operations | When the organization needs one ultimately accountable person across multiple teams |
| Operations / On-call Team | Receives alerts, performs initial incident triage, executes operational tasks, and escalates | When there is an on-call rotation or dedicated operations team |
| Incident Manager / Incident Commander | Coordinates major incidents, assigns response tasks, maintains update cadence, and logs decisions | When the service has formal incident response requirements |
| Dependency Owner | Accountable for APIs, platforms, data, or vendors that the service depends on | When a dependency can significantly impact SLIs/SLOs or business operations |
| Security / Privacy Contact | Intakes and coordinates security, access, or personal data issues | When the service handles sensitive data or falls under specialized controls |
| Data Owner / Data Steward | Defines meaning, quality, usage permissions, and accountability for data | When data has a separate business owner or governance requirements |

Not every service needs a distinct person for each role. One person may wear multiple hats if they hold sufficient authority and capacity. However, the service profile must make clear which responsibilities are assigned to whom, who serves as backup, and which roles must remain separate to prevent decision conflicts.

In particular, never assume the Business Owner is the on-call responder, the Technical Owner is the end-user support contact, or the Support Contact has change approval authority. Those relationships must be confirmed in the actual operating model.

## 4. Clarifying accountability through decisions and scenarios

Role titles are only useful when paired with the decisions that role is authorized to make. Use a RACI table or equivalent responsibility matrix to clarify who executes (Responsible), who holds final accountability (Accountable), who is consulted (Consulted), and who needs to be informed (Informed).

The example below is a reference model; organizations must adapt it to their actual processes and authorities:

| Activity or decision | Business Owner | Technical Owner | Support Contact | Operations / On-call |
|---|---|---|---|---|
| Define business objectives and criticality | A/R | C | C | C |
| Maintain architecture and technical standards | C | A/R | I | R/C |
| Intake and log user requests | I | C | A/R | I |
| Analyze and fix technical faults | I/C | A/R | C | R/C |
| Decide temporary business workaround during outage | A/R | C | C | C |
| Execute approved operational actions | I/C | C | I | A/R |
| Communicate status updates to users | A/C | C | R | C |
| Track post-incident technical improvements | I/C | A/R | C | R/C |

In this table, A/R means a role is both ultimately Accountable and directly Responsible; C means Consulted; I means Informed. If multiple teams participate, designate a single Accountable party for each decision so no one assumes another team will make the call.

A few scenarios help test responsibility boundaries:

- **Users cannot log in:** Support Contact logs affected scope and gives initial guidance; Technical Owner checks authentication, dependencies, and telemetry; Business Owner assesses process impact if the outage persists.
- **Payment service is slow:** Technical Owner and Operations determine whether the fault lies in the internal service or vendor; Dependency Owner is engaged if needed; Business Owner decides whether to pause or reroute business operations.
- **Need to disable a feature to shed load:** Technical Owner assesses safe execution; Business Owner evaluates impact and approves the business choice within their authority; Operations executes if procedures allow; Support Contact communicates impact to users.
- **Data leak or unauthorized access detected:** trigger the defined security response path; Security Contact and authorized decision-makers are paged immediately, coordinating with Technical Owner, Business Owner, and support per incident procedures.

These scenarios must be turned into actionable contact and escalation rules rather than existing as informal tribal knowledge.

## 5. Contact information must be usable during an incident

A service profile must store contact methods by role or team, not only individual names. Prefer group addresses, support queues, on-call numbers, or paging systems with handoff mechanisms. Personal details such as private phone numbers should only be stored in controlled systems when legitimately needed.

For each contact, specify:

- Role and scope of responsibility.
- Team or individual currently holding the role, plus backup.
- Primary contact channel and alternate channel if the primary is down.
- Support hours: business hours, workdays, timezone, or 24/7.
- Types of issues to send to this contact and minimum required details.
- Response target or escalation rule if no response is received.
- Permissions or systems needed to carry out responsibilities.

Never list an email address without verifying that it is actively monitored. Before handover, send a test inquiry through the declared channel, confirm a ticket is created, notifications reach the right team, and recipients can access relevant documentation.

### Support hours and priority levels

The profile must distinguish normal request intake hours from incident on-call hours. A service desk may intake tickets 24/7 while the technical team is only on call for high-severity incidents. Conversely, a critical service may require continuous technical response even if routine business requests are handled only during business hours.

Priority levels should be based on impact and blast radius, such as number of users, halted processes, data corruption risk, and availability of workarounds. Do not assign priority solely based on the requester's job title.

When specifying response times, clarify whether the target is for acknowledgment, initial investigation, or restoration commitment. These three concepts are distinct. If formal SLAs or support policies exist, the service profile should link to the authoritative source rather than inventing new commitments.

## 6. Service boundaries and dependent teams

The service owner must be distinguished from the owners of individual dependent components. For example, the team owning the Order API may coordinate the order-creation experience, while the data team owns the database, the identity team owns the identity provider, and an external vendor owns the payment gateway.

The service profile should show:

- Components within the service's direct management scope.
- Internal and external dependencies affecting business flows.
- Owner or support channel for each dependency.
- How to detect when a dependency is failing and what data to supply upon escalation.
- Handling mechanisms when a dependency is unavailable, including timeouts, retries, fallbacks, or manual procedures if available.
- Relevant service agreements or support limitations.

Do not list another team as owner of the entire service just because they manage the database or infrastructure. Accountability must align with specific scope. During cross-team incidents, the service's Technical Owner should coordinate along the user flow and work with dependency owners to isolate the issue, rather than bouncing tickets back and forth without an overall owner.

## 7. Information template for a service profile

Organizations may use a service catalog, CMDB, wiki, or service management system to store profiles. Regardless of tooling, the structure must be consistent and searchable. The YAML template below illustrates the information groups; field names should be adapted to your actual platform schema.

~~~yaml
service:
  name: order-api
  display_name: Order API
  description: API for creating and looking up orders
  environment: production
  business_criticality: high
  lifecycle: active

ownership:
  business_owner:
    team: commerce-product
    contact: commerce-business-owners
    backup_contact: commerce-duty-manager
    responsibilities:
      - business_priority
      - customer_impact
      - business_continuity_decisions
  technical_owner:
    team: order-platform
    contact: order-platform-oncall
    backup_contact: platform-escalation
    responsibilities:
      - architecture
      - reliability
      - deployment_and_recovery
  support_contact:
    team: service-desk
    contact: order-support-queue
    hours: "24x7 intake; technical on-call by severity"
    responsibilities:
      - request_intake
      - triage
      - user_communications

operations:
  dashboard: "<internal-dashboard-reference>"
  runbook: "<internal-runbook-reference>"
  incident_process: "<incident-process-reference>"
  oncall_schedule: "<oncall-schedule-reference>"
  escalation_policy: "<escalation-policy-reference>"

dependencies:
  - name: payment-provider
    owner_contact: payment-integrations-oncall
  - name: customer-identity
    owner_contact: identity-platform-oncall

governance:
  last_verified: "YYYY-MM-DD"
  verified_by: order-platform
  review_interval: quarterly
  change_triggers:
    - ownership_change
    - major_architecture_change
    - support_hours_change
~~~

This is an illustrative example, not real data for an actual service. Do not put passwords, API keys, tokens, credentials, or unnecessary personal data in a service profile. If a link is restricted to authorized groups, ensure on-call and support personnel can access it when needed.

## 8. How to identify and confirm the right owner

Do not populate owners simply by inferring from repository names, the latest committer, or who provisioned cloud resources. Those clues help locate initial contacts, but do not prove anyone has accepted accountability.

An owner identification workflow can follow these steps:

1. **Define the service and business outcomes:** describe what the service does, who uses it, which flows are critical, and boundaries with other systems.
2. **Locate current contacts:** consult the service catalog, org charts, development teams, business units, and support teams currently receiving requests.
3. **Confirm with authorized parties:** ask explicitly whether the person or team accepts accountability, what falls in scope, and who covers absences.
4. **Clarify decision rights:** determine who can accept business risks, decide technical changes, approve production operations, and coordinate incidents.
5. **Test reachability:** test support, paging, and escalation channels; verify recipients have access to dashboards, runbooks, and required systems.
6. **Document and publish:** update the service profile, link related documentation, and record the verifier and verification date.

If an owner has not yet been identified, clearly record the status as unconfirmed, who is coordinating owner discovery, and a target resolution date. Never guess an individual's name just to make a profile look complete.

### Confirming responsibility, not just a name

When asking a team to accept ownership, align on at least:

- Service scope and components under responsibility.
- Expected support tier, on-call schedule, and response capacity.
- Required access permissions, tools, budget, or staffing.
- Accountability for maintaining SLIs/SLOs, runbooks, alerts, and recovery plans.
- Coordination procedures with Business Owner, Support Contact, and dependency owners.
- Transition process when ownership changes or the team lacks capacity to sustain it.

An owner listed in a catalog who lacks permissions, time, or resources to fulfill the role represents an operational risk to resolve prior to handover.

## 9. Maintaining profile accuracy

Owner information often shifts during reorganizations, staff rotations, service transfers, or vendor contract changes. Therefore, the service profile needs an assigned review owner and update rules.

Verify the profile on a cadence suited to service criticality, and update immediately upon any of these changes:

- Business Owner, Technical Owner, or Support Contact changes.
- On-call team, support hours, contact channels, or escalation policy changes.
- The service moves environments or undergoes significant boundary or architecture changes.
- A new dependency is added or a critical dependency is replaced.
- Business criticality, SLOs, or support commitments change.
- An incident reveals inaccurate contact details, access permissions, or responsibilities in the profile.

A profile governance process can require owners to confirm periodically via the service catalog. Systems can send review reminders, yet accountable owners still must inspect contents and fix inaccuracies. Store the last verified date, verifier, and change history so reviewers know how trustworthy the profile is.

## 10. Bringing ownership into the Operational Readiness Review

During an Operational Readiness Review (ORR), ownership must be evaluated with evidence. Reviewers should verify:

| Check question | Suitable evidence |
|---|---|
| Has the Business Owner confirmed purpose, criticality, and business impact? | Confirmed service profile, impact analysis, or continuity docs |
| Has the Technical Owner accepted technical accountability and support readiness? | Ownership confirmation, on-call team, repository, dashboards, and runbooks |
| Does the Support Contact receive requests via the right channel? | Test ticket results, triage procedure, and user guidance |
| Are backups designated when primary owners are absent? | Backup contact list, on-call schedule, and handoff rules |
| Is there a clear escalation path when incidents exceed first-line capacity? | Escalation policy and contact test results |
| Do critical dependencies have verified owners and support channels? | Dependency map, service catalog, or support agreements |
| Do handover recipients have necessary access permissions? | Actual permission checks on dashboards, runbooks, and operational tools |

If a role remains unconfirmed, log the issue in the risk register or release conditions with an owner and due date. Severity depends on impact: a missing support contact for an internal experimental service is handled differently than a missing owner or on-call rotation for a critical transaction-processing service.

Never conclude ownership is ready simply because all fields in a service profile are populated. Evidence must show that people or teams have accepted responsibility, contact channels work, and appropriate decision rights are established.

## 11. Example: defining owners for an order service

A company operates an Order API to create orders, compute order status, and connect to a payment gateway. Multiple teams participate:

- The Commerce Product team defines the ordering workflow, revenue impact, and business contingency plan when orders cannot be accepted.
- The Order Platform team develops the API, monitors SLIs/SLOs, manages releases, handles application errors, and maintains runbooks.
- The Service Desk receives tickets from store staff and customers, triages issues, and updates status.
- The Payment Integrations team manages payment provider connectivity and maintains its own on-call schedule.

The service profile records Commerce Product as Business Owner, Order Platform as Technical Owner, Service Desk as Support Contact, and Payment Integrations as a dependency owner. Order Platform maintains an on-call rotation with escalation to the platform team for shared infrastructure faults.

When users report inability to place orders, Service Desk logs the timestamp, affected store or user group, and relevant transaction IDs per data policies. If multiple users are impacted, the ticket is escalated by incident severity. Order Platform checks order creation success rate, traces, and dependencies; if the fault is at the payment gateway, they contact Payment Integrations. Commerce Product decides whether to pause order intake or activate a fallback process. Service Desk communicates approved instructions and status updates.

Through this delineation, every team knows its part. Users do not have to hunt for engineers, engineers do not have to make unilateral business policy decisions, and the Business Owner does not need direct infrastructure access to understand impact.

## 12. Common pitfalls in ownership profiling

- **Listing only a single individual's name:** when that person takes leave, changes teams, or leaves the company, nobody holds accountability. Record teams, primary channels, and backups.
- **Confusing system creators with owners:** original authors may no longer maintain the system. Ownership must reflect current responsibility.
- **Conflating business and technical roles:** business priority decisions and technical deployment decisions rely on different criteria. Specify who holds authority for each decision type.
- **Using a support mailbox as escalation:** a ticket intake channel is not necessarily monitored for urgent incidents. Maintain dedicated on-call and escalation paths.
- **Omitting support hours:** users do not know when to expect responses and on-call responders do not know commitment boundaries.
- **Missing backup contacts:** a single point of contact creates a single point of failure in communication workflows.
- **Not verifying access permissions:** assigned owners may be unable to open dashboards, logs, or production tools.
- **Ignoring dependency owners:** the service team cannot resolve external system faults without coordination channels.
- **Letting profiles go stale:** records without verification dates or review owners lose credibility over time.
- **Putting secrets in profiles:** service profiles must link to secret vaults or proper access-request systems, never store credentials directly.

## 13. Pre-handover checklist

Before confirming a service profile is ready for operations, check:

1. Service, purpose, environment, scope, and criticality are clearly described.
2. Business Owner has confirmed impact, priorities, and authorized business decisions.
3. Technical Owner has confirmed responsibility scope, technical capability, and support plan.
4. Support Contact has a working intake channel, clear support scope, and service hours.
5. Backups, on-call schedule, and escalation match the service's criticality.
6. Critical dependencies have verified owners or support channels.
7. Roles know who decides, who executes, who is consulted, and who is informed.
8. Handover recipients can access dashboards, runbooks, on-call schedules, and required tools.
9. The profile has a verifier, verification date, and update rules upon changes.
10. Remaining ownership gaps have remediation owners, deadlines, and risk acceptance decisions if needed.

A service profile delivers value when it helps someone unfamiliar with the service find the right contact and understand the next step during a support situation. Distinguishing the Business Owner, Technical Owner, and Support Contact builds the foundation for business, technical, and operational coordination—reducing time spent searching for accountable owners and grounding ORR decisions in verifiable information.
