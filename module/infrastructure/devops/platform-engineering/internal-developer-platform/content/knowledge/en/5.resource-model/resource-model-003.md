# Representing Ownership, Lifecycle, Criticality, and Support Information

An **Internal Developer Platform (IDP)** does not stop at letting developers create repositories, provision databases, or deploy containers. When a service fails at midnight, the platform must know **who is accountable**, **what lifecycle stage** the service is in, **how severe** the outage impact is, and **where responders should contact, investigate, and recover**. If a service catalog only contains a service name and a link to source code, it does not yet truly support operations.

Within the **Resource Model** chapter, this lesson focuses on designing four metadata groups for systems, services, components, resources, and environments:

- **Ownership:** who holds primary accountability, who operates it, and who is authorized to make changes.
- **Lifecycle:** whether the entity is proposed, active, deprecated, or retired.
- **Criticality:** the expected business or user impact if the entity fails.
- **Support information:** intake channels, on-call schedules, escalation policies, runbooks, and operational evidence.

These are core building blocks when designing **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** as an internal product: developers can self-create services, provision resources, and deploy along golden paths; the platform team governs policies and operations; and the organization gains data to evaluate developer experience. All examples are **reference conventions**, not a mandatory schema of any specific tool.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **accountable owner**, **operator**, **source maintainer**, **data owner**, and **support contact**.
2. Represent ownership using references to stable Team/Group entities, avoiding personal names or email addresses as relationship keys.
3. Design lifecycle states, valid transitions, and guard conditions for activating, deprecating, or retiring entities.
4. Establish criticality tiers based on business impact, data sensitivity, outage tolerance, and dependency blast radius.
5. Know when to classify at the system/service level and when per-environment or per-resource overrides are needed.
6. Model metadata that serves the catalog, self-service APIs, deployment gates, incident management, and automated staleness detection.
7. Evaluate metadata quality through ownership handover, orphaned service, and production incident scenarios.

## 2. Running Example: The Booking Service

Suppose a rental platform has a **System** <code>rental-core</code> and a **Service** <code>booking</code>. This service consists of two **Components**, <code>booking-api</code> and <code>booking-worker</code>, depends on PostgreSQL and message-queue **Resources**, and is deployed to <code>staging</code> and <code>production</code> **Environments**.

~~~mermaid
flowchart TD
    SYS["System: rental-core"] --> SVC["Service: booking"]
    SVC --> API["Component: booking-api"]
    SVC --> WORKER["Component: booking-worker"]
    SVC --> DB["Resource: booking-db"]
    SVC --> QUEUE["Resource: booking-queue"]
    API --> PROD["Deployment: booking-api / production"]
    DB --> DBI["Resource instance: booking-db / production"]
    PROD --> DBI
~~~

One day, the API returns errors preventing customers from completing bookings. Consider four immediate questions:

1. **Who responds?** The booking product team or the platform team managing PostgreSQL? Who coordinates the incident?
2. **Should new features continue shipping?** Is the service actively supported, or has it been deprecated with a migration plan?
3. **Must recovery be prioritized immediately?** Is this a critical business flow, and does production carry a different impact than staging?
4. **Where is the information?** Which dashboards, alerts, runbooks, on-call channels, backup contacts, and recovery docs are trustworthy?

All four answers must be linked via **entity IDs** and updated from authoritative sources. A form asking for “person in charge” and “priority: high” is not enough to drive safe automated decisions.

## 3. Ownership: Separating Accountability from Action Permissions

**Ownership** identifies the unit accountable for an entity across its lifecycle. In multi-team environments, the **service consumer**, **code builder**, **infrastructure operator**, and **incident responder** may all be different teams.

### 3.1. Common Roles

| Role | Typical responsibilities | Example for booking |
| --- | --- | --- |
| **Accountable owner** | Ultimate accountability for goals, quality, change decisions, and coordination | <code>team-rentals</code> |
| **Maintainer** | Maintains source code, pipelines, dependencies, and component changes | Booking development team |
| **Operator** | Operates runtime/infrastructure, reconciliation, backups, platform upgrades | Platform team for managed PostgreSQL |
| **Data owner** | Decides usage, retention, classification, and protection of data | Business unit owning booking data |
| **Support team** | Handles questions, service requests, and incident coordination | Booking support on-call team |
| **Security/policy authority** | Defines permission rules, policies, and exceptions | Organizational security governance team |

One team may hold multiple roles. Conversely, an **operator is not automatically the accountable owner**. The platform team providing managed PostgreSQL may be accountable for infrastructure availability, while the booking team remains accountable for queries, schema migrations, load thresholds, and booking correctness.

Assign roles according to the accountability model your organization actually practices, avoiding a sprawling list of roles where nobody has final decision authority.

### 3.2. Recommended Ownership per Entity Type

| IDP entity | Recommended owner | Common additional roles |
| --- | --- | --- |
| **System** | Team accountable for product capability | Architecture group, member service owners |
| **Service** | One primary accountable team | Maintainers, support team, on-call routing |
| **Component** | Team accountable for releasing/maintaining | Service owner, code owners |
| **Logical resource** | Team requesting and accountable for intended use | Data owner, platform operator |
| **Resource instance** | Traceable link back to logical resource owner | Provider operator, custodian, cost center |
| **Environment** | Team accountable for policy and usage scope | Infrastructure operator, access control team |

This table is a starting point. For shared resources, such as a company-wide message broker, define a **platform product owner**, **consuming teams**, and clear incident rules. Do not make every consumer an equal “primary owner”, as that makes change approvals and shared cost decisions ambiguous.

### 3.3. Use Team IDs Instead of Individual Names

An owner should be an entity with a stable ID, such as <code>team:org-rental/team-rentals</code> or a directory UUID. Mutable attributes like display names, group emails, team members, and on-call rotations are looked up from the identity/team directory.

**Illustrative** representation:

~~~yaml
apiVersion: idp.example/v1
kind: Service
metadata:
  id: 8e03b2d6-a452-4c5a-951b-b25a4b7e10af
  slug: booking
  displayName: Booking Service
  tenant: org-rental
spec:
  systemRef: system:org-rental/rental-core
  ownership:
    accountableTeamRef: team:org-rental/team-rentals
    maintainerTeamRefs:
      - team:org-rental/team-rentals
    supportTeamRef: team:org-rental/team-booking-operations
    platformOperatorRefs:
      - team:org-rental/team-platform
~~~

This is neither a Kubernetes CRD nor an off-the-shelf Backstage schema. A concrete IDP must define how references are resolved and which fields are constrained.

**Minimum invariant for an active service:** the accountable owner must exist, belong to an allowed scope, and not be disabled; users must be able to resolve a contact channel and escalation path if the owner does not respond. For draft entities, the platform may temporarily allow a missing owner, while enforcing completeness before production deployment.

### 3.4. Difference Between Ownership and Access Permissions

A <code>Service → ownedBy → Team</code> relationship does not automatically mean every team member can delete production data. **Authorization** still evaluates action, role, environment, and policy.

For example:

- Booking team members can view the service and request deployments to staging.
- Designated release approvers can authorize production deployments per policy.
- Database operators can tune infrastructure settings, without thereby gaining permission to read customer records at will.
- The security team can block a release that fails policy, even without being the service owner.

Individual user accounts should appear as **actors** in audit logs, never as the sole long-term owner key of a service. A single person transferring teams or leaving the company must never leave an entity orphaned.

## 4. Ownership Handover Workflow

Owners can change when teams reorganize or a product transfers to another group. During handover, the **service ID, system ID, and deployment history must remain intact**; what changes are governance relationships and contact routes.

A practical workflow:

1. **Transfer request:** the current owner or an authorized administrator selects the receiving team.
2. **Recipient confirmation:** the new team is verified as active, eligible for the service, and accepts accountability via the workflow.
3. **Documentation handover:** update runbooks, on-call schedules, dashboards, repositories, alerts, release schedules, and resource access permissions.
4. **Update owner relationship:** record an event with the old owner, new owner, approver, effective timestamp, and reason.
5. **Reconciliation:** verify alert routing and permissions across CI/CD, cloud, and catalog; monitor for stale references not yet migrated.
6. **Completion:** revoke obsolete permissions while ensuring active responders and a fallback channel exist throughout the transition.

~~~mermaid
sequenceDiagram
    actor A as Previous Owner
    participant Portal as IDP Portal/API
    participant Directory as Team Directory
    actor B as New Owner
    participant Policy as Policy Engine
    participant Catalog as Service Catalog
    A->>Portal: Request ownership transfer
    Portal->>Directory: Verify receiving team
    Directory-->>Portal: Team is active
    Portal->>B: Request handover acceptance
    B-->>Portal: Accept
    Portal->>Policy: Check permissions and conditions
    Policy-->>Portal: Allowed
    Portal->>Catalog: Update ownerRef + audit
    Portal-->>A: Result and follow-up checks
~~~

If the previous team has been dissolved, the workflow should allow **admins/governance units** to execute the transfer with appropriate approvals and audits. Never lock a system in an unowned state simply because the old owner can no longer log in.

**A good rule:** before and after the handover timestamp, a production service must always have at least one **valid support path**. During the transition period, both old and new intake routes may stay active while explicitly designating the primary.

## 5. Lifecycle: State of Logical Entities

**Lifecycle** describes an entity's maturity or organizational support status: upcoming, actively serving, winding down, or decommissioned. It differs from **runtime status**: an <code>active</code> service can become <code>Unhealthy</code> during an outage; a database in <code>Provisioning</code> does not automatically alter the logical service's lifecycle.

### 5.1. Example States for System/Service

| State | Meaning | Example permitted actions |
| --- | --- | --- |
| **proposed** | Initial idea and description, not yet approved to serve | Add owner, scope, documentation |
| **building** | Under active development, integration, and verification | Create components, dev/staging resources |
| **active** | Organizationally supported, serving users or consumers | Allow changes, deployments, and operations per policy |
| **deprecated** | Discouraged from new adoption, migration path published | Bug fixes, contracted support; restrict new consumers |
| **retired** | No longer serving traffic or new functionality | Historical lookup and remaining deprovisioning only |
| **archived** | Minimal record retained for audit and traceability | Restricted reads; no new deployments or provisioning |

State names and counts are **business conventions**, not fixed states across all IDPs. A smaller organization can start with <code>draft</code>, <code>active</code>, <code>deprecated</code>, and <code>retired</code> as long as governance rules remain clear.

### 5.2. State Transition Diagram

~~~mermaid
stateDiagram-v2
    [*] --> proposed
    proposed --> building: Proposal approved
    building --> active: Readiness gate passed
    active --> deprecated: Deprecation roadmap announced
    deprecated --> active: Approved deprecation cancellation
    deprecated --> retired: Consumers drained and data handled
    retired --> archived: Active data retention ended
    proposed --> archived: Proposal cancelled
    building --> archived: Development stopped
~~~

Clients must not be allowed to arbitrarily patch <code>status: retired</code> without passing required preconditions. Transitions must define authorized actors/roles, prerequisite checks, dependent actions, and audit logs.

### 5.3. Lifecycle Transition Guards

| State transition | Key verification checks |
| --- | --- |
| <code>proposed → building</code> | Valid owner, scope, purpose, linked tooling, and naming compliance |
| <code>building → active</code> | Minimal runbook, support route, appropriate alerts, permission checks, docs, release policy |
| <code>active → deprecated</code> | Rationale, announcement date, owner, replacement or consumer migration guidance |
| <code>deprecated → retired</code> | No remaining critical traffic/consumers; data handled; dependencies/bindings cleanly removed |
| <code>retired → archived</code> | Retention and audits completed; tombstone marked if ID reuse must be prevented |

For high-impact entities, policies may add approvals, change windows, and rollback plans. Never treat deleting a manifest file from Git as sole proof that a production resource has been safely decommissioned.

### 5.4. Resource and Environment Lifecycles Differ from Services

A **logical Resource** has a **usage requirement** lifecycle; a **ResourceInstance** has an **actual provisioning** lifecycle such as <code>Requested → Provisioning → Ready → Updating → Deleting → Deleted</code>, along with error states or operational conditions. The two layers are distinct.

An **Environment** may use <code>requested</code>, <code>active</code>, <code>draining</code>, and <code>retired</code> depending on how the platform creates and tears down environments. When an environment migrates clusters, the logical environment can remain <code>active</code> while workloads are being moved.

A **Component** has a lifecycle tied to buildability, maintenance, and support, whereas component versions/deployments are separate entities. An <code>active</code> component does not mean every deployment of it is healthy.

Record at least two groups of information:

~~~text
Logical lifecycle:  service booking = active
Deployment status:  booking-api @ production = Degraded
Resource status:    postgres @ production = Ready
Support route:      booking production -> active on-call rotation
~~~

Mixing lifecycle and health into a single “status” field makes the catalog unreliable: after a brief outage, a service might be mislabeled as no longer supported.

## 6. Criticality: Impact When an Entity Is Unavailable

**Criticality** classifies the expected impact when a service or resource becomes unavailable or loses integrity. It guides reliability investment, protection levels, and support design.

Criticality is not synonymous with:

- **Severity** of a specific incident: severity depends on *ongoing* impact and circumstances at that moment.
- **Backlog priority**: what gets built first also depends on cost, deadlines, and business goals.
- **Data security classification:** sensitive data may require strict controls even at low traffic volumes.
- **System size:** a tiny service can sit directly on a critical payment or booking path.

### 6.1. Evaluation Factors

1. **Business impact:** does an outage block bookings, payments, or contract management, or only affect internal tooling?
2. **Consumer count and type:** how many users/systems depend on it, and are fallback paths available?
3. **Recoverability:** how long an outage and how much data loss can the organization tolerate?
4. **Data sensitivity and integrity:** consequences if data is corrupted, exposed, or lost.
5. **Blast radius:** does a failure in a shared resource impact multiple systems?
6. **Temporal characteristics:** does impact spike during peak hours, transaction cutoffs, or seasonal peaks?
7. **Contractual/regulatory obligations:** are there service commitments or recovery mandates to meet?

Record the **classification rationale and approver**, avoiding arbitrary, unexplained <code>criticality: high</code> labels.

### 6.2. Example Tiering Model

Below is a **hypothetical four-tier model**; actual thresholds and tier names must be standardized by the organization.

| Tier | Impact description | Example | Applicable operational implications |
| --- | --- | --- | --- |
| **Tier 0 – mission critical** | Outage halts core business capabilities broadly | Critical booking/payment flow in production | Explicit on-call, recovery drills, strict change control |
| **Tier 1 – important** | Significant impact on users or key workflows | Rental schedule management with multiple consumers | Monitoring, runbooks, tested recovery plans |
| **Tier 2 – supporting** | Causes impact, but delayable or has workarounds | Periodic internal reporting service | Support within defined hours, appropriate backup plan |
| **Tier 3 – low** | Limited impact, experimental, or non-essential | Learning/experimentation sandbox | Lightweight support, explicit quotas and TTLs |

**Do not infer specific SLAs/SLOs from a tier name alone.** For instance, Tier 0 does not automatically mean “99.99%”, five-minute response, or a one-hour RTO. Those targets must be approved based on real requirements and delivery capabilities.

### 6.3. Connecting to SLO, RTO, and RPO

- **SLO (Service Level Objective):** measurable service delivery target, e.g., booking request success rate over a rolling window.
- **RTO (Recovery Time Objective):** target duration to restore service availability after a disruptive incident.
- **RPO (Recovery Point Objective):** maximum acceptable data loss measured in time, e.g., recovering to within 15 minutes of the failure.

The following **illustrative** example reflects one hypothetical organization's choice, not a default recommendation:

~~~yaml
criticality:
  tier: tier-0
  rationale: "Neu booking production ngung, khach hang khong the tao don"
  approvedBy: team:org-rental/team-reliability
reliabilityObjectives:
  availabilitySLO:
    target: 0.999
    window: 30d
  rto: 2h
  rpo: 15m
~~~

RTO/RPO can attach at the service level or dataset/resource level depending on the organization. For PostgreSQL, RPO relates to backup/replication strategies; for stateless APIs, recovery approaches differ. Validate targets through actual drills rather than merely typing numbers into YAML.

### 6.4. Criticality Can Depend on Environment

A **Service** has a logical criticality tied to its business function. Operational impact at deployment time can vary:

| Entity | Hypothetical criticality/impact | Reason |
| --- | --- | --- |
| <code>booking</code> (logical) | Tier 0 | Booking flow is a core capability |
| <code>booking@production</code> | Tier 0 | Serves real users |
| <code>booking@staging</code> | Tier 2 for environment operations | Used for testing; outages do not directly block customers |
| <code>booking-db@production</code> | Impact matching booking flow | Critical operational data |
| <code>demo-booking@preview</code> | Tier 3 | Short-lived experimental environment |

You do not need to override tiers everywhere. You can store **declared service criticality** separately from **per-environment operational impact**, with transparent inheritance rules. What matters is that on-call responders know a staging issue is not automatically treated like a production outage.

### 6.5. Do Not Mechanically Inherit Dependency Criticality

If a Tier 0 service depends on a shared queue, that queue may need corresponding protection, but the assessment must examine:

- Is the queue actually on the critical transaction path, or does it only handle delayed notifications?
- Are retries, buffers, circuit breakers, or graceful degradation implemented?
- Which services/organizations share the queue?
- If the queue fails, are new transactions completely blocked or are emails merely delayed?

Use the **dependency graph + impact analysis** rather than blindly promoting every component to the highest tier of all its consumers. Automatic tier inflation drives up costs, causes alert fatigue, and obscures where reliability investment is truly needed.

## 7. Support Information: From Catalog to Real Responders

**Support information** is the metadata that helps developers, operators, or support staff locate the right contacts and documentation to resolve issues. It must work during a live incident, not just when every system is healthy.

### 7.1. Support Field Set

| Field | Meaning | Recommendation |
| --- | --- | --- |
| <code>supportTeamRef</code> | Primary intake team | Use a stable team ID |
| <code>supportChannelRef</code> | Channel for questions/requests | Reference a maintained channel, never a single individual |
| <code>onCallScheduleRef</code> | Time-based on-call rotation | Link to the live paging/on-call system |
| <code>escalationPolicyRef</code> | Rules for escalating to next responder/group | Include a fallback path if unacknowledged |
| <code>runbookRef</code> | Diagnostics and recovery guide | Specific enough to execute during an incident |
| <code>dashboardRefs</code> | Health, latency, throughput, error dashboards | Scoped accurately to service and environment |
| <code>logTraceRefs</code> | Links or queries for logs/traces | Avoid embedding sensitive data directly |
| <code>docsRef</code> | API, architecture, and usage documentation | Kept aligned with current revision/contract |
| <code>supportHours</code> | Window for routine requests | Separate from critical incident response rules |
| <code>lastVerifiedAt</code> | Last time channels/docs were verified | Used to flag stale metadata |

**Owner** defines long-term accountability; **support route** defines how to reach the responder **right now**. The on-call engineer rotates by shift, so never enter an individual's name as the static service owner.

### 7.2. Two Distinct Support Tracks

**Routine support:** API usage questions, quota requests, dev environment config errors, feature requests. Can flow through tickets or team channels with defined business hours.

**Incident response:** production degradation or data loss. Requires alerting, on-call paging, escalation, an incident commander, and stakeholder communications. These rules bind to actual impact and incident severity policies.

A Tier 0 service can maintain business-hours Q&A channels while still requiring an active on-call rotation for production incidents. Do not collapse both needs into an ambiguous <code>contact</code> field.

### 7.3. Support Metadata Template

~~~yaml
# Simulated internal IDP schema; not a specific tool configuration
apiVersion: idp.example/v1
kind: Service
metadata:
  id: 8e03b2d6-a452-4c5a-951b-b25a4b7e10af
  slug: booking
  tenant: org-rental
spec:
  ownership:
    accountableTeamRef: team:org-rental/team-rentals
    maintainerTeamRefs:
      - team:org-rental/team-rentals
    supportTeamRef: team:org-rental/team-booking-operations
  lifecycle:
    phase: active
    effectiveAt: "2026-10-01T00:00:00Z"
  criticality:
    tier: tier-0
    rationale: "Dong dat cho production la luong nghiep vu cot loi"
    lastReviewedAt: "2026-11-01T00:00:00Z"
  support:
    general:
      channelRef: support-channel:booking-help
      supportHours: "Mon-Fri 09:00-18:00 Asia/Ho_Chi_Minh"
    incident:
      onCallScheduleRef: oncall:booking-primary
      escalationPolicyRef: escalation:booking-prod
    runbookRef: docs:booking-operations
    dashboardRefs:
      - dashboard:booking-production-overview
    observabilityRef: observability:booking-production
    lastVerifiedAt: "2026-11-20T00:00:00Z"
~~~

Values like <code>support-channel:...</code> and <code>docs:...</code> are **hypothetical internal references**, not real URLs. In a real implementation, the registry must resolve references to actual targets and enforce access controls.

**Never store** passwords, on-call tokens, personal phone numbers without valid justification, confidential contact details, or API keys in catalog manifests. Links to secret managers, IAM, or paging tools must respect organizational authorization and data policies.

## 8. Combining All Four Metadata Groups in the Service Catalog

One approach is storing stable declarations in <code>spec</code> while placing observed/reconciled data into <code>status</code> updated by authoritative systems.

~~~yaml
apiVersion: idp.example/v1
kind: Service
metadata:
  id: 8e03b2d6-a452-4c5a-951b-b25a4b7e10af
  tenant: org-rental
  slug: booking
  displayName: Booking Service
  generation: 12
spec:
  systemRef: system:org-rental/rental-core
  ownership:
    accountableTeamRef: team:org-rental/team-rentals
    maintainerTeamRefs:
      - team:org-rental/team-rentals
    operatorTeamRefs:
      - team:org-rental/team-platform
    supportTeamRef: team:org-rental/team-booking-operations
  lifecycle:
    phase: active
  criticality:
    tier: tier-0
    rationale: "Chan dat cho => giam doanh thu va trai nghiem khach hang"
  support:
    generalChannelRef: support-channel:booking-help
    onCallScheduleRef: oncall:booking-primary
    escalationPolicyRef: escalation:booking-prod
    runbookRef: docs:booking-operations
status:
  observedGeneration: 12
  conditions:
    - type: OwnershipValid
      status: "True"
      checkedAt: "2026-11-20T00:00:00Z"
    - type: SupportRouteVerified
      status: "True"
      checkedAt: "2026-11-20T00:00:00Z"
~~~

**Explanation:**

- <code>metadata.id</code> is an immutable ID; changing slug or team does not alter the ID.
- <code>spec.ownership</code> holds references to teams; edit permissions depend on roles.
- <code>spec.lifecycle</code> expresses governance intent/decisions; phase changes require controlled APIs.
- <code>spec.criticality</code> is proposed and approved per policy, not derived solely from CPU or pod counts.
- <code>spec.support</code> links to paging/documentation systems with their own sources of truth.
- <code>status.conditions</code> reflects **verification results** from reconcilers; it is not a field for developers to self-attest that all checks pass.

The example record **omits runtime health** because health should come from per-environment deployments and observability systems. The catalog can aggregate those signals into one queryable page without duplicating source data.

### 8.1. Who Can Edit Which Fields?

| Information group | Updated by (user or system) | Typical checks required |
| --- | --- | --- |
| Display name, description, docs | Authorized owner/maintainer | Schema, required content |
| Accountable owner | Ownership transfer workflow | Valid recipient, audit, permission check |
| Lifecycle | Owner or admin via transition API | Transition guards, dependencies, and retention |
| Criticality | Proposed by owner, approved by authorized role | Impact, rationale, and review cycle |
| Support route | Owner or paging tool integration | Resolvable, fallback route, verification timestamp |
| Conditions / observed status | Registry validator/controller | Authoritative source, timestamp, generation |

Every operationally significant change must capture who/what made it, timestamp, before/after values, and rationale. Audit logs aid incident investigation and conflict resolution when multiple tools sync concurrently.

## 9. Evaluating Preconditions Before Allowing Self-Service

An IDP exposing self-service APIs must decide **when resource creation or deployment is allowed**, based on metadata and environment.

Hypothetical policy for production deployments:

~~~text
ALLOW deploy(component, production) when:
  1. component's parent service exists and lifecycle = active;
  2. accountableTeamRef resolves to an active team;
  3. caller has production deploy permission per policy;
  4. criticality is declared and approved if required;
  5. production on-call, escalation, and runbook are valid;
  6. security, change, and artifact checks pass along the golden path;
  7. resource bindings satisfy environment boundaries and data policies.
If missing:
  return a clear error code, specify incomplete fields, and provide a self-service remediation link.
~~~

For staging, the platform can allow a service still in <code>building</code> and relax strict operational gates, provided baseline security controls are met. Differences should live in **per-environment policies** rather than being hardcoded inside templates.

### 9.1. Do Not Turn the Catalog into a Manual Bottleneck

If developers must file tickets for every description, owner, or support route update, the IDP loses self-service value. Automate at the right level:

- New manifests generated from templates pre-populate the creating team's owner, doc links, and minimal required fields.
- The IDP validates teams, support routes, and criticality against the schema.
- Developers update authorized metadata via GitOps or audited APIs.
- High-impact changes (ownership transfer, production retirement, lowering criticality, deleting critical resources) go through dedicated approval workflows.
- Error messages state exact reasons and remediation steps; never force users to hunt down a mysterious team for answers.

Metadata is an **enabler for automated operations**, not just a compliance form to fill out.

### 9.2. Example API Response When Preconditions Are Missing

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/json

{
  "code": "SERVICE_NOT_READY_FOR_PRODUCTION",
  "serviceId": "8e03b2d6-a452-4c5a-951b-b25a4b7e10af",
  "violations": [
    {
      "field": "spec.support.onCallScheduleRef",
      "reason": "UNRESOLVED_REFERENCE"
    },
    {
      "field": "spec.criticality",
      "reason": "APPROVAL_REQUIRED"
    }
  ]
}
~~~

This is an illustrative contract. In a real API, choose semantically appropriate HTTP codes, standardize error codes, verify caller permissions before disclosing details, include correlation IDs, and return only information the caller is authorized to see.

## 10. Operational Scenario: The Booking Service Suffers an Outage

Suppose <code>booking-api@production</code> sees a sharp spike in error rate. Catalog and runtime data combine as follows:

~~~mermaid
sequenceDiagram
    participant Obs as Observability
    participant Route as Incident Routing
    participant Catalog as IDP Catalog
    participant OnCall as On-call Booking
    participant Platform as Platform Operator
    Obs->>Route: Alert: error rate exceeds threshold
    Route->>Catalog: Lookup serviceId, env, and criticality
    Catalog-->>Route: Tier 0, owner, on-call, runbook
    Route->>OnCall: Trigger on-call route
    OnCall->>Catalog: Query dependencies and resource bindings
    Catalog-->>OnCall: booking-db production, runbook, dashboard
    OnCall->>Platform: Request support if DB is failing
    Platform-->>OnCall: Infrastructure status and recovery actions
    OnCall->>Route: Update status and remediation path
~~~

**Key points to understand:**

1. Alerts originate from **observability** and live deployments. The catalog provides **context** rather than assuming a service is healthy from its lifecycle alone.
2. Criticality selects the routing policy; **incident severity** must still be determined from actual impact at incident time.
3. If the fault lies in managed PostgreSQL, the platform operator assists with infrastructure recovery; the booking owner still coordinates business impact on booking functionality.
4. Runbooks should explain isolation steps, dependency checks, rollbacks, or safe degradation; they should not merely link to a generic overview page.
5. Post-incident, update ownership, runbooks, or criticality if gaps were uncovered, and log audits for future reference.

### 10.1. When a Support Channel Breaks or Nobody Is On Call

Metadata filled with references that **fail to resolve** or point to an empty rotation is operationally equivalent to missing data. Verify:

- Support channels still exist and target groups have access.
- On-call schedules have assigned responders covering the required window.
- Escalation policies have valid targets and fallback branches.
- Runbooks are readable by on-call responders and contain actionable steps.
- Dashboards/alerts point to the right service and environment.

If the primary route fails, the platform should flag validation errors, alert the owner, and route to a configured fallback. Never rely on a hardcoded list of personal phone numbers in a repository as a long-term fallback.

## 11. Managing Criticality and Lifecycle Across Dependencies

When retiring a service or downgrading criticality, the IDP must identify all affected entities. For example, <code>booking</code> is slated to be replaced by <code>reservation-v2</code>.

Pre-retirement check flow:

1. Query services or consumers currently calling booking.
2. Locate active components and deployments across environments.
3. Inspect related logical resources, resource instances, and bindings.
4. Review data, retention, backups, contracts, and migration plans.
5. Notify affected owners/consumers and announce the end-of-support date.
6. Confirm no critical traffic remains or that a verified redirect/cutover is in place.
7. Stop deployments and deprovision resources via dedicated workflows, then update lifecycle.

~~~mermaid
flowchart TD
    START["Request to retire service"] --> OWN["Verify owner and permissions"]
    OWN --> DEPS["Query consumers, deployments, resource bindings"]
    DEPS --> SAFE{"Active consumers or data to handle?"}
    SAFE -->|"Yes"| PLAN["Create migration, retention, and notice plan"]
    PLAN --> VERIFY["Verify migration completion"]
    SAFE -->|"No"| VERIFY
    VERIFY --> GATE{"Retirement conditions met?"}
    GATE -->|"No"| HOLD["Keep deprecated; return specific blockers"]
    GATE -->|"Yes"| STOP["Stop serving and handle infra safely"]
    STOP --> AUDIT["Record retired, audit, and keep tombstone"]
~~~

**Never cascade-delete all resources simply because a service changes <code>lifecycle</code>**. A database may hold data subject to retention or serve another service; shared resources must be checked against all consumers and ownership rules.

### 11.1. When an Owning Team Is Dissolved

If the directory reports an owner is no longer active, the IDP should mark <code>OwnershipValid=False</code> (or equivalent condition), identify affected services, and open a reassignment workflow. For production, ensure an authorized fallback support route remains active until a new owner is assigned.

A team being dissolved does not mean its service is <code>retired</code>. This is an **ownership governance issue** to resolve, not an automatic lifecycle transition.

### 11.2. When a Shared Dependency Has High Criticality

Consider a queue serving both booking and a reporting service. Queue protection policies should account for the combined consumer impact, failure handling when the queue degrades, and platform ownership. Criticality needs a rationale, not just a blind <code>max()</code> across consumer tiers.

Support info for the queue should route to the **queue system operator**; meanwhile, booking's runbook should describe how to handle queue slowdowns or unavailability.

## 12. Detecting Stale Data and Automating Reconciliation

Catalog metadata quickly rots if entered only at service creation time. An IDP needs periodic or event-driven checks against authoritative sources.

| What to check | Authoritative source | Failure symptom |
| --- | --- | --- |
| Owner still active | Team/identity directory | Unresolved owner ref or disbanded team |
| Support route active | Support/on-call tooling | Deleted channel, empty rotation |
| Runbook exists | Technical documentation | Broken link, restricted access permissions |
| Lifecycle matches reality | Registry + deployment/traffic | <code>retired</code> service still receiving production traffic |
| Criticality remains accurate | Owner review process | Long overdue for review, new consumers added without analysis |
| Resource ownership valid | Resource registry + cloud inventory | Instance untraceable to logical resource or owner |
| Environment policy accurate | Environment registry + runtime | Production mapped to wrong scope or missing operator |

### 12.1. Separating Metadata Quality from Runtime Health

A service can be:

- **Valid metadata, failing runtime:** complete owner/on-call/runbook, yet the API is returning 500s.
- **Missing metadata, healthy runtime:** the API works, but nobody knows whom to call when something breaks.
- **Both failing:** the system is down and lacks support info.
- **Both passing:** reliable operational posture, though ongoing reviews remain necessary.

Therefore, track separate conditions such as **OwnershipValid**, **SupportRouteVerified**, **CriticalityReviewed**, and **LifecycleConsistent**, instead of a single <code>Healthy</code> flag mixing everything together.

### 12.2. Measuring Metadata Quality and Developer Experience

Metrics that help the platform team improve the internal product:

| Metric | Reference measurement | Meaning |
| --- | --- | --- |
| **Owner coverage** | % of active services with a valid owner | Proportion of non-orphaned services |
| **Support coverage** | % of production services with valid on-call and runbook | Support readiness |
| **Stale metadata rate** | % of records unverified past the policy threshold | Risk of outdated information |
| **Criticality review coverage** | % of services requiring review approved on schedule | Reliability of classifications |
| **Ownership handover lead time** | Time from request to completed handover | Ease of organizational changes |
| **Self-service block rate** | % of deploy requests blocked by missing metadata | Developer friction at deploy time |
| **Time to find responder** | Time from alert to locating a valid response path | Practical value of support metadata |
| **Successful guided resolution** | % of metadata errors guided and resolved via self-service | Self-service effectiveness of the portal |

Do not run a superficial “100% fields populated” campaign if the values do not actually work. For example, a populated <code>runbookRef</code> that responders lack permission to open fails the real goal. Pair completeness with **resolvability**, freshness, and actual outcomes.

## 13. Designing the Portal and API Experience

Developers typically need to see these on the same service page:

- **Header summary:** name, system, primary owner, lifecycle, and criticality.
- **Support:** Q&A channel, current on-call responder, escalation, and runbook per environment.
- **Operations:** running deployments, health, recent incidents, alerts, and dashboards.
- **Dependencies:** related resources/services, dependency owners, and impact level.
- **Actions:** update metadata, request resources, deploy, initiate ownership transfer, or transition lifecycle per permissions.

Do not force developers to understand every detail of <code>accountableTeamRef</code> or <code>observedGeneration</code> for daily tasks. Use clear UI labels: “Accountable team”, “Lifecycle stage”, “Support contacts”, and “Requirements before deploying to production”.

### 13.1. Separating Sensitive API Operations

Illustrative API endpoints:

~~~http
GET  /api/v1/services/{serviceId}
GET  /api/v1/services/{serviceId}/support
POST /api/v1/services/{serviceId}/ownership-transfers
POST /api/v1/services/{serviceId}/lifecycle-transitions
POST /api/v1/services/{serviceId}/criticality-reviews
GET  /api/v1/services/{serviceId}/readiness?environment=production
~~~

These endpoints are **reference designs**, not standard APIs of any specific tool. Isolating sensitive actions into dedicated workflows enables stricter permission checks, approvals, audits, and transition guards than letting every caller patch a single raw JSON document.

For concurrent writes, use **optimistic concurrency** (e.g., ETag or generation). For asynchronous actions, return an **operation ID** for tracking and accept idempotency keys for safe client retries. Error responses should identify invalid fields, unmet preconditions, and remediation steps without disclosing entities the caller is not permitted to view.

## 14. Operational Quality: Minimum Governance Rules

An initial baseline rule set might include:

1. Every **active service** has exactly one primary accountable owner, resolved via the Team directory.
2. **Production** services must have a support route and escalation policy matching their impact policy.
3. Each criticality tier has an impact definition, approver role, and review cadence.
4. Ownership changes and transitions to <code>retired</code> require audit trails; high-risk changes require approvals.
5. Never use lifecycle to represent deployment or resource instance health.
6. Before retiring, the platform must verify consumers, deployments, bindings, data, and retention.
7. Declared metadata and observed conditions are written by separate authoritative actors/systems.
8. Owner, runbook, on-call, and escalation references must be verified as **resolvable and appropriately accessible**.
9. Missing preconditions must not return generic errors; return actionable remediation paths via portal/API.
10. When an owner or route becomes invalid, the platform has detection and escalation mechanisms to restore accountability.

These rules must be **scaled to organizational size**. Experimental projects may not need 24/7 on-call, yet should still specify an owner and Q&A channel; critical production services require stricter enforcement.

## 15. Practice: Designing Metadata and Policies for the Rental System

**Context:** an organization has three services in the <code>rental-core</code> system:

| Service | Function | Environments | Current owner |
| --- | --- | --- | --- |
| <code>booking</code> | Creates and manages bookings | staging, production | <code>team-rentals</code> |
| <code>notification</code> | Sends notification emails | staging, production | <code>team-messaging</code> |
| <code>reporting</code> | Aggregates internal reports | dev, production | No valid owner assigned |

The platform team wants to let developers self-provision databases, queues, and deployments from templates. Meanwhile, <code>notification</code> is scheduled to be replaced by a new service in three months; <code>reporting</code> currently serves internal reports but lacks a clear support channel.

### 15.1. Exercises

1. Choose the **accountable owner**, **operator**, and **support team** for each service and critical resource. For <code>reporting</code> (missing an owner), determine the metadata status to report and how to resolve it.
2. Assign **criticality** to the three services, stating evidence and assumptions. You may use Tiers 0–3 from Section 6; there is no single tier answer without impact data.
3. Propose lifecycles for each service. For <code>notification</code>, specify when to transition <code>active → deprecated</code> and preconditions before <code>retired</code>.
4. Write a YAML record for <code>booking</code> including ownership, lifecycle, criticality, support channel, on-call, escalation, and runbook.
5. Define the readiness gate for deploying <code>booking</code> to production; explain why staging can use a different gate.
6. Outline an ownership handover workflow for <code>reporting</code> that preserves its service ID while ensuring a support channel exists.
7. Identify dependency and runtime queries needed before retiring <code>notification</code> or deleting a shared queue.
8. Select three metrics to measure whether the self-service workflow is making things easier for developers.

### 15.2. Reference Approach

**Booking:** owner <code>team-rentals</code>, PostgreSQL operator can be <code>team-platform</code> per operational contract, support route per organizational assignment; high criticality is warranted since it directly affects order creation. Production requires on-call, runbooks, readiness gates, and appropriate dashboards. Staging can use business-hours support because direct impact is lower.

**Notification:** owner <code>team-messaging</code>; criticality depends on whether delayed emails block transactions. Before deprecating, notify consumers and prepare the replacement service. Retire only after consumers migrate, data/queues are handled, and deployments are stopped cleanly.

**Reporting:** the missing owner is a **metadata error**. Do not assign the platform team as accountable owner if the platform only provides infrastructure. Identify the responsible business unit, update ownership via workflow, and add a support channel; new production changes can be gated until policy requirements are met.

**Metrics:** owner coverage, support coverage, and self-service block rate are three practical starter metrics; add time to find responder to measure operational effectiveness.

### 15.3. Self-Check Questions

**Question 1.** An <code>active</code> service has a failing production deployment. Should its lifecycle transition to <code>retired</code>?  
**Answer:** No. Runtime failures belong in deployment health/status and incidents. <code>Retired</code> is a decision to decommission the service.

**Question 2.** If the platform team manages a database, is the platform team always the business owner of its data?  
**Answer:** No. Separate infrastructure operator, logical resource owner, and data governance responsibility.

**Question 3.** Why shouldn't the current on-call engineer's personal phone number be stored as the sole support contact?  
**Answer:** Shifts rotate, individuals leave or change teams, and personal contact info requires privacy protection. Use externally managed on-call schedule/escalation references.

**Question 4.** Does a service's Tier 0 criticality automatically dictate the severity of every staging alert?  
**Answer:** No. Criticality describes potential impact; severity depends on live incident impact and environment context.

**Question 5.** A service wants to retire, but two consumers have not migrated yet. What should the platform do?  
**Answer:** Maintain support status per policy, surface blockers, require a migration plan, and verify consumer cutover before retiring.

**Question 6.** Why doesn't “having a runbookRef” guarantee “support readiness”?  
**Answer:** The runbook might not exist, lack access permissions, be outdated, or omit actual recovery steps; usability must be verified.

**Question 7.** The owning team renames itself; must a new service ID be issued?  
**Answer:** No. Ownership relationships should reference a stable Team ID; changing display names does not alter service identity.

## 16. Summary and Implementation Direction

The four metadata groups answer distinct yet tightly connected operational needs: **ownership** establishes accountability; **lifecycle** indicates what support stage an entity is in; **criticality** measures potential impact upon degradation; and **support information** directs responders to the right people and runbooks. Never compress all of these into a single <code>status</code> field or an unverified <code>owner</code> label.

When these fields are anchored to **stable IDs**, **relationships across System, Service, Component, Resource, and Environment**, **per-environment policies**, and **authoritative reconciliation**, the service catalog becomes a practical operational tool. Self-service APIs and golden paths can provision resources and deploy within policy guardrails while returning clear guidance when preconditions are missing. At the same time, the platform team gains the data needed to track completeness, support quality, resolution speed, and developer friction across the entire service lifecycle.
