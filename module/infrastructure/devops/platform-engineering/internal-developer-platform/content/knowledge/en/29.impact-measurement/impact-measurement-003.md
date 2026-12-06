# Measuring New Member Onboarding Time and Time to First Service

A developer has just joined the Rentals team. Their corporate account already exists, yet they have not been added to the right group, cannot see the team's service catalog, lack permission to use templates, and do not know who owns the golden path. Three days later, portal access finally works. Another day passes finding the right template; the repository is created in minutes, but CI bootstrap fails due to a missing secret binding. After a week, the developer deploys a sample service to development and passes a smoke test.

If you only measure from clicking "Create service" until the repository appears, the platform might report 90 seconds. Yet the developer spent many days before being able to create and use their first service independently. Understanding the onboarding experience requires looking at the whole journey from when a member becomes eligible in the team, gains access, learns the path, creates the service, and reaches the first usable outcome.

This lesson focuses on **measuring new member onboarding time and time to first service** in an Internal Developer Platform (IDP). Two outcomes need to be measured separately while staying connected:

- **Member onboarding time:** the duration from when a member enters onboarding scope until they can access and perform the platform tasks required for their assigned role.
- **Time to first service:** the duration from when the need to create a first service begins until the service meets defined completion criteria, such as valid repository, catalog ownership, and CI bootstrap.
- **Time to first usable service:** if the goal is for the developer to run or deploy the service, continue measuring until the workload is provisioned/deployed and verification passes.

An **Internal Developer Platform** is an internal product that helps developers create services, provision resources, and deploy through standardized paths. The **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module explores the service catalog, templates, self-service APIs, guardrails, platform operations, and measuring developer experience. This lesson belongs to the **Impact Measurement** chapter and guides how to define milestones, instrument steps, analyze cohorts, and improve the onboarding experience.

The events, metrics, schemas, and figures below are architectural examples. Each organization needs to adjust them to its identity processes, HR/team directory, access permissions, and service lifecycle.

> **Principle:** Do not collapse "has an account," "can access the portal," "created a repository," and "has a usable service" into a single onboarding state. Each milestone needs its own contract, verification source, and clock; aggregate metrics must state start/end boundaries and eligible member groups.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish member onboarding, access readiness, first-service creation, and first usable service.
2. Define start/end events for each time clock.
3. Build an onboarding journey from team membership to first value.
4. Determine eligible populations, cohorts, and how to handle transfers/rehires/existing accounts.
5. Measure time-to-access, time-to-first-service, and time-to-first-deploy separately.
6. Break down time across identity, access, learning, templates, provisioning, CI, and verification.
7. Design funnels, milestones, stage timing, and completion criteria.
8. Handle pending, blocked, failed, cancelled, abandoned, and censored journeys.
9. Design event taxonomies, schemas, correlation IDs, and authoritative sources.
10. Analyze median, p75, p90, tail latency, and cohorts by persona/team/service class.
11. Set SLOs/targets for onboarding and first-service journeys.
12. Protect privacy and avoid turning analytics into individual leaderboards.
13. Identify bottlenecks and prioritize improvements by developer impact.
14. Design dashboards, runbooks, and metric governance.
15. Evaluate onboarding changes using cohorts/experiments and guardrail metrics.

## 2. Three Outcomes to Measure Separately

Onboarding is not a single action. A member may have completed identity provisioning yet cannot work on the platform; may access the portal yet not have created a service; may have created a repository without a pipeline or environment to run the application.

| Outcome | Question | Example end condition |
| --- | --- | --- |
| **Access ready** | Can the member access the tools needed for their role? | Valid SSO/role/team scope, portal and catalog accessible |
| **Onboarding ready** | Is the member ready to perform basic platform tasks? | Access ready + understands golden path + knows owner/support route |
| **First service created** | Has the member created their first standardized service? | Valid repo, catalog entry, owner metadata, and bootstrap checks |
| **First service usable** | Can the member run/deploy their first service? | Environment/resources, deployment, and smoke/health verification passed |
| **Independent first success** | Did the member complete the journey on their own within granted permissions? | Journey completed via self-service, without out-of-band manual execution |

### 2.1. Do Not Stop Onboarding at Account Creation

An active account only proves an identity exists. It does not prove the user belongs to the right team, has catalog permissions, sees relevant templates, or can call self-service APIs.

### 2.2. Do Not Stop First Service at Repository Creation

A created repository may lack an owner, CI, policy checks, secrets bindings, or deployment configuration. If the goal is creating a service ready for continued development, those required conditions must be specified.

### 2.3. Separate First Created from First Usable

Two metrics may be needed:
- **Time to first service created:** measures scaffold and metadata.
- **Time to first usable service:** additionally measures resources, deployment, and verification.

This separation shows whether the platform is fast at code scaffolding yet slow at making the service operational.

## 3. New Member Journey Model

A reference journey:

~~~mermaid
flowchart TD
    MEMBER["Team membership effective"] --> ID["Identity and group provisioning"]
    ID --> ACCESS["Portal / catalog access verified"]
    ACCESS --> ORIENT["Role guidance and golden path discovery"]
    ORIENT --> TEMPLATE["Choose service template"]
    TEMPLATE --> REQUEST["Submit first service request"]
    REQUEST --> REPO["Repository created"]
    REPO --> CATALOG["Catalog owner and metadata valid"]
    CATALOG --> CI["CI / policy bootstrap ready"]
    CI --> ENV["Development resource/environment ready"]
    ENV --> DEPLOY["First deployment"]
    DEPLOY --> VERIFY["Smoke / health verification"]
    VERIFY --> VALUE["First usable service"]
~~~

Not every role needs every step. An SRE may need catalog, observability, and operational access; an application developer may need templates, CI, and a development environment. Journeys must be selected by persona/role and task.

### 3.1. Some Milestones Can Run in Parallel

Identity group assignment and laptop setup can happen in parallel; repository scaffolding can start before a database is provisioned. When analyzing end-to-end duration, use wall-clock time and critical path—do not sum durations of parallel steps.

### 3.2. Onboarding Continues After First Service

A first service does not mean the developer has mastered the entire IDP. Onboarding can include other capability milestones: staging deployment, production approval requests, observability setup, rollbacks, and incident workflows. Do not stretch everything into a single end event.

## 4. Defining Start Events for Member Onboarding

The start point determines what duration is measured. Multiple valid options exist depending on the question:

| Start event | Use when measuring | Limitations |
| --- | --- | --- |
| Employment/contract start | Experience from Day 1 of work | Many factors outside the IDP |
| Team membership effective | When member joins a team needing the IDP | Requires reliable directory source |
| Onboarding task created | When onboarding workflow opens | Can be created late relative to membership |
| Access request submitted | Access request processing time | Misses wait before the request |
| First portal visit | Experience from first opening the IDP | Does not measure prior access wait |
| First onboarding action | From when developer proactively begins | Does not reflect readiness before action |

### 4.1. Recommendation: Measure Two Onboarding Clocks

To avoid blaming the IDP for every delay, measure:
1. **Membership-to-access-ready:** from when membership takes effect until required platform permissions work.
2. **Onboarding-start-to-ready:** from when the member/onboarding journey starts until the onboarding-ready contract is met.

If access requests are created late, the two metrics reveal whether waiting happened before or within the workflow.

### 4.2. Do Not Use First Login as the Only Start

If a user waits three days for login access, `first-login-to-ready` will report near zero. That is a useful metric for post-login familiarization, but it does not represent total onboarding time.

### 4.3. Effective Time vs. Recorded Time

A team directory may record membership today with an effective date from earlier. Store:
- <code>effectiveAt</code>: when membership took effect.
- <code>recordedAt</code>: when the system recorded the change.
- <code>ingestedAt</code>: when analytics received the event.

Pick which timestamp the metric uses and document it clearly. Do not substitute late recorded times for effective time when measuring actual experience.

### 4.4. Starts by Persona

An intern, contractor, internal transfer, and senior hire may follow different processes. Capture necessary cohort/persona tags, without collecting sensitive HR details that do not serve analysis.

## 5. Defining the End Event for Onboarding-Ready

Onboarding-ready is a verifiable contract, not "viewed the docs."

An end condition can include:
- Identity provider confirms active principal.
- Member is in the appropriate team/group.
- Portal login succeeds.
- Service catalog scope is accurate and readable.
- Required templates/capabilities are visible.
- Self-service API responds per granted permissions.
- Developer knows how to find owners/support routes.
- Role-specific golden path guidance is available.
- Mandatory prerequisites for the first task are satisfied.

### 5.1. Readiness by Role

| Persona | Suggested onboarding-ready contract |
| --- | --- |
| Application developer | Portal/catalog access, relevant templates, repo/CI path, and support route |
| Service owner | Component ownership, lifecycle metadata, deployment path, and health expectations |
| SRE/operator | Operational catalog, runbooks, observability, and scoped operational access |
| Platform engineer | Platform docs, non-production sandbox, API/tooling access, and change governance |
| Approver | Approval queue, policy semantics, scope/SoD, and audit guidance |

Do not require every persona to hold production access to be considered onboarding-ready.

### 5.2. Docs Read Does Not Mean Ready

You can measure documentation engagement, but the end condition should verify the ability to perform a task or satisfy an access contract. Do not force developers to watch every video if they have already completed the task properly another way.

### 5.3. Capability-Based Readiness Checklists

A checklist helps the platform display what step is missing, who owns it, and the next action. Each item needs a verified source/status, not merely a user-checked box.

## 6. Defining the First-Service Journey

The first-service journey begins when a developer has valid intent to create their first service in scope. The journey can include:

1. Exploring the catalog and choosing a service type.
2. Selecting a template/golden path.
3. Providing name, owner, runtime, and dependency metadata.
4. Validation and policy checks.
5. Repository created from template.
6. Catalog component registered.
7. Ownership/support metadata confirmed.
8. CI workflow and required checks bootstrapped.
9. Development configuration/resources created if needed.
10. Developer accesses repository and runs the first verification step.

### 6.1. First-Service-Created Contract

Example:
- Repository exists and user/team has access.
- Canonical component ID is generated.
- Owner/team/support metadata is valid.
- Template version is recorded.
- CI bootstrap workflow is configured and validation passes.
- Required security/policy files are present.
- Service appears in the catalog with valid links.

### 6.2. First-Usable-Service Contract

If the goal is a runnable service, add:
- Development resource/environment Ready.
- Workload identity/network/secrets bindings valid.
- Build artifact created.
- Deployed to an authorized target.
- Observed revision matches desired revision.
- Smoke/health check passes.
- Developer receives connection/run instructions.

### 6.3. Do Not Default to Requiring Production Deployment

First usable service can usually be verified in development/staging. Production access is a separate capability by role/risk. Do not pull production approval into every developer's onboarding denominator.

## 7. Time Clocks to Track

A single aggregate metric can hide multiple delay types. Separate:

| Metric | Start | End |
| --- | --- | --- |
| Membership-to-access-ready | Team membership effective | Required portal/API access verified |
| Access request lead time | Access request accepted | Required permissions effective |
| Onboarding-ready time | Onboarding journey start | Role-specific onboarding contract passed |
| Time to first service request | Membership/onboarding start | First valid create-service request |
| First service creation time | First valid service request | Service-created contract passed |
| First usable service time | First valid service request | Usable-service contract passed |
| Membership-to-first-service | Membership effective | First service-created |
| Membership-to-first-usable-service | Membership effective | First service usable |
| First deploy time | First service request or service-created | First deployment health verified |

### 7.1. Choose Primary Metrics

A product team may choose:
- Primary onboarding: membership-to-onboarding-ready p90.
- Primary first-service: first valid request-to-service-created p90.
- Outcome metric: membership-to-first-usable-service p90.

Diagnostic metrics explain changes. Do not collapse everything into a single "onboarding duration" lacking semantics.

### 7.2. Measure Pre-Request Friction Too

If a developer spends two days finding the right template before submitting a request, `request-to-service-created` misses discovery friction. Measure `onboarding-start-to-first-valid-request` separately.

### 7.3. Measure Assisted and Self-Service Separately

If a platform operator creates the repository for them, the service may finish quickly while the developer has not self-served. Log assisted journeys and analyze self-service TTFS separately.

## 8. Funnels: Finding Where Onboarding and First Service Get Stuck

### 8.1. Member Onboarding Funnel

~~~mermaid
flowchart TD
    M["Membership effective"] --> I["Identity active"]
    I --> G["Correct team/group assigned"]
    G --> P["Portal access verified"]
    P --> C["Catalog and template visible"]
    C --> O["Role guidance completed"]
    O --> R["Onboarding ready"]
    I --> B1["Identity/group blocked"]
    P --> B2["Permission denied"]
~~~

### 8.2. First-Service Funnel

~~~mermaid
flowchart TD
    START["First service intent"] --> DISCOVER["Template discovered"]
    DISCOVER --> SELECT["Template selected"]
    SELECT --> VALIDATE["Inputs and policy valid"]
    VALIDATE --> CREATE["Repository created"]
    CREATE --> CATALOG["Catalog metadata valid"]
    CATALOG --> CI["CI bootstrap verified"]
    CI --> DEV["Developer access verified"]
    DEV --> DONE["First service created"]
    DONE --> DEPLOY["First dev deployment"]
    DEPLOY --> HEALTH["Smoke / health check"]
    HEALTH --> USABLE["First service usable"]
~~~

### 8.3. Step-by-Step Conversion

\[
\text{Step conversion}_i =
\frac{\text{Unique journeys reaching step } i+1}
{\text{Unique journeys reaching step } i} \times 100\%
\]

\[
\text{First-service completion rate} =
\frac{\text{Eligible first-service journeys completed}}
{\text{Eligible first-service journeys started}} \times 100\%
\]

The denominator must be defined clearly: member cohort, onboarding starts, or first-service requests. Different funnels answer different questions.

### 8.4. Optional Steps and Role-Specific Branches

Some services do not need a database; some developers only need catalog read access; some roles may require approval training. Steps that do not apply must be marked `NotApplicable`, not counted as failures.

### 8.5. Funnels Do Not Replace Root-Cause Analysis

Funnels show drop-off points. Reason codes, timestamps, interviews, and support data are required to know whether the cause is permission mapping, template mismatch, CI failure, or unclear instructions.

## 9. Breaking Down Time by Stage

A first-service journey can decompose into:

\[
T_{\text{first-service}} =
T_{\text{discovery}} + T_{\text{input}} + T_{\text{validation}} +
T_{\text{repository}} + T_{\text{catalog}} + T_{\text{CI}} +
T_{\text{access}} + T_{\text{verification}}
\]

This models sequential stages. If some stages run in parallel, end-to-end wall-clock duration is governed by the critical path.

| Stage | Contents | Typical owner |
| --- | --- | --- |
| Identity/group | Account, team membership, group sync | Identity/IAM |
| Portal access | SSO, role, tenant scope | IDP/IAM |
| Discovery | Catalog, docs, template discovery | Developer Experience |
| Template selection | Choosing the right service archetype | Service/platform owner |
| Validation | Input/schema/policy checks | Template/IDP service |
| Repository creation | Repo, permissions, bootstrap | SCM integration |
| Catalog registration | Component ID, owner, metadata | Catalog service |
| CI bootstrap | Workflow, runner, checks, secrets refs | CI/platform delivery |
| Resource provisioning | DB/queue/storage/environment | Provisioning platform |
| First deployment | Build, release, controller sync | CI/CD/GitOps |
| Verification | Smoke, health, access check | Service/runtime owner |
| Handoff | Links, docs, support route | Portal/Developer Experience |

### 9.1. Queue Time vs. Processing Time

A repository may be created in 20 seconds after waiting 12 minutes for a worker. Separate:
- Queue/scheduler wait.
- Actual processing.
- External API wait.
- Retries/rework.
- User input/approval wait.

### 9.2. Stage Ownership Does Not Equal Blame

Assigning owners identifies which group can improve the step. A stage slowed by an external dependency outside the owner's control still must be recorded accurately and escalated per contract.

### 9.3. Parallel Stages and Critical Path

Identity group sync and docs access can run in parallel. CI bootstrap can run in parallel with catalog metadata validation once a repository ID exists. Use spans/dependency graphs to compute the critical path rather than summing parallel durations.

## 10. Activation: When Do New Members Receive First Value?

Activation is the first-value milestone. In an IDP, activation must be chosen by persona.

| Persona | Suggested first-value event |
| --- | --- |
| Developer | First service-created or first usable service |
| Service owner | Valid component ownership/catalog/operational metadata |
| SRE | Locates service owner/runbook and performs an operational task |
| Platform engineer | Creates or modifies a platform resource in sandbox via API |
| Approver | Processes an approval request with proper scope/policy |

### 10.1. Activation Rate

\[
\text{Activation rate} =
\frac{\text{New eligible members reaching first value within window}}
{\text{New eligible members with a complete observation window}}
\times 100\%
\]

Newly onboarded members without enough elapsed time for the activation window must be marked incomplete/censored.

### 10.2. Time to First Value

You can measure both `membership-to-first-value` and `onboarding-start-to-first-value`. They answer different things:
- `Membership-to-first-value` shows total delay from joining the team.
- `Journey-start-to-first-value` shows the platform workflow once the user starts.

### 10.3. Activation Does Not Equal Proficiency

A developer who successfully creates a first service does not necessarily know how to operate, roll back, or handle incidents yet. Measure other capability milestones if they are part of onboarding goals.

## 11. Cohorts and Eligible Population

### 11.1. Who Belongs in the New Member Cohort?

Specify rules for:
- New hires joining the organization.
- Internal transfers who already have accounts.
- Contractors/vendors granted access.
- Employees returning from leave.
- Role switches from non-engineering to engineering.
- Existing developers using the IDP for the first time.

Do not mix these groups if their processes and baselines differ.

### 11.2. Effective-Dated Eligibility

Store:
- Membership effective date.
- Role/capability eligibility date.
- Access grant date.
- Onboarding journey start.
- First value date.

Team membership does not automatically mean eligibility for every capability. A developer without production permissions can still be eligible for service creation.

### 11.3. Denominator

Example:
\[
\text{First-service activation rate} =
\frac{\text{Eligible new developers with first service completed}}
{\text{Eligible new developers}}
\times 100\%
\]

Do not include bot identities, non-developer personas, or people without a service-creation use case in the denominator if the metric is defined for application developers.

### 11.4. Transparent Exclusions

If excluding transfers/rejoins or members without a complete observation window, record the rule and count. Do not exclude people with slow onboarding just to make p90 look better.

## 12. Segmentation: Comparing the Right Groups

Useful dimensions:

| Dimension | Why it is needed |
| --- | --- |
| New hire / transfer / rehire | Access and orientation differ |
| Persona/role | Required capabilities differ |
| Team maturity | New teams may lack a golden path owner |
| Team/platform ownership | Locate stage owners and dependencies |
| Service class | API, worker, batch, stateful have different scaffolds |
| Template/version | Spot templates causing rework |
| Region/tenant | Identity/provider latency differs |
| Platform version | Evaluate release improvements |
| Access path | Standard role, elevated/JIT, contractor |
| Assisted/self-service | Measure independence |
| Environment | Development/staging/production |
| Journey outcome | Completed, blocked, failed, pending, unknown |

### 12.1. Do Not Rank Individuals

The goal is to improve onboarding processes and the platform, not score individual developer speed. Dashboards default to aggregating by sufficiently large cohorts/teams.

### 12.2. Team Size and Sample Size

Small teams can exhibit large swings in p90. Display volume and confidence intervals/uncertainty; avoid drawing conclusions from a handful of cases.

### 12.3. Workload Mix

A month with many simple API services can lower TTFS even if stateful templates did not improve. Stratify by service class and complexity.

## 13. Pending, Blocked, Failed, and Censored Onboarding

Not every incomplete journey is a failure.

| State | Example | How to measure |
| --- | --- | --- |
| Pending | Waiting on group sync or CI bootstrap | Pending age |
| Blocked | Missing approval or permission | Blocked duration/reason |
| Failed | Terminal repo creation/CI job failure | Time-to-failure and retries |
| Cancelled | User no longer has need | Cancellation reason |
| Abandoned | No progress after timeout and reconciliation | Abandonment rate |
| Unknown | Event/source undetermined | Reconcile, do not assign success/fail |
| NotApplicable | Step not required for role/service | Do not count as fail |
| Completed | Contract satisfied | Complete duration |
| Right-censored | Not yet finished at snapshot time | Keep elapsed age, do not drop sample |

### 13.1. Censoring

A member onboarded yesterday who has not created a service cannot be deemed a non-activation if the window is 30 days. They belong to an immature observation cohort. Report matured cohort rates separately.

### 13.2. Pending Must Not Disappear

A developer waiting three days for access is still an open journey. Dashboards need pending count/age and stage owners.

### 13.3. Abandonment Requires Evidence

Lack of new events can be caused by lost telemetry. Only mark abandoned after published timeouts and reconciliation from domain sources.

### 13.4. Blocked Is Not Always a Platform Defect

Production access denied may follow policy. However, if a developer creating a development service hits a wrong group mapping, that is access/onboarding friction. Reason codes must distinguish the two.

## 14. Time-to-First-Service and First Usable Service

Two commonly used metrics:

\[
TTFS_{\text{created}} =
t_{\text{first service created}} - t_{\text{first valid create request}}
\]

\[
TTFS_{\text{usable}} =
t_{\text{first service usable}} - t_{\text{first valid create request}}
\]

Optionally add:
\[
T_{\text{membership-to-first-service}} =
t_{\text{first service created}} - t_{\text{membership effective}}
\]

### 14.1. Example

A member is added to a team at 09:00 Monday:
- Identity/group ready: Monday 10:00.
- Portal access verified: Monday 10:30.
- Onboarding-ready: Monday 11:00.
- First valid service request: Tuesday 09:00.
- Repository/catalog/CI ready: Tuesday 09:08.
- First dev deploy healthy: Tuesday 09:25.

Results:
- Membership-to-access-ready: 90 minutes.
- Membership-to-onboarding-ready: 120 minutes.
- First-service creation: 8 minutes.
- First usable service: 25 minutes from request.
- Membership-to-first usable service: 24 hours 25 minutes.

You cannot say the platform took 8 minutes or 24 hours without specifying which metric.

### 14.2. Separate Time-to-Request from Request-to-Created

If a developer spends a day finding a template, that is discovery/decision delay. If the repository creates in 8 minutes, that is execution duration. Both matter.

### 14.3. First Service Must Actually Be First

Use canonical member/service ownership and event history to avoid counting a service created on the member's behalf by a platform engineer before they joined. You can distinguish first service for the member, first service for the team, and first service through the IDP.

### 14.4. Service Reuse Can Be a Valid Outcome

A new developer joining a team may work on an existing service rather than creating a new one. For them, first-service creation is not an appropriate activation metric. Pick first-value tasks matching the persona and actual assignment.

## 15. Event Taxonomy for Onboarding and First Service

Events should reflect the lifecycle:

| Domain | Event examples |
| --- | --- |
| Membership | team.membership.effective, team.membership.ended |
| Identity | identity.provision.requested, identity.provision.ready |
| Access | access.grant.requested, access.grant.effective, portal.access.verified |
| Onboarding | onboarding.started, onboarding.milestone.completed, onboarding.ready |
| Discovery | catalog.discovered, template.viewed, template.selected |
| Service creation | service.create.requested, service.repository.created, service.catalog.registered, service.create.completed |
| CI/bootstrap | ci.bootstrap.started, ci.bootstrap.ready, ci.bootstrap.failed |
| Provisioning | resource.provision.started, resource.provision.ready, resource.access.verified |
| Delivery | deployment.requested, deployment.rollout.ready, service.smoke.verified |
| Support | onboarding.support.requested, manual.assistance.started, manual.assistance.completed |

### 15.1. Domain Events vs. UI Events

<code>template.card.clicked</code> is an interaction; <code>template.selected</code> is domain intent; <code>service.create.completed</code> is an outcome. Use UI events to locate discovery friction and domain events to compute milestones/completion.

### 15.2. Authoritative Sources

- Membership: team directory/identity authority.
- Access: authorization/IAM service.
- Repository: source control provider.
- Catalog: catalog service.
- CI: pipeline engine.
- Provisioning: resource controller/provider.
- Deployment/health: CD/runtime/verification.
- Support: ticket/workflow system.

Do not let the browser emit <code>onboarding.ready</code> if the backend has not verified the conditions.

### 15.3. Stable Event Naming

Choose a convention like <code>domain.object.action</code>, version schemas, and keep meanings stable. Changing UI labels must never change event semantics.

## 16. Event Schema and Correlation

An illustrative event envelope:

~~~json
{
  "eventId": "evt-onboarding-00042",
  "eventName": "service.create.completed",
  "schemaVersion": 1,
  "occurredAt": "2026-12-01T09:08:00Z",
  "ingestedAt": "2026-12-01T09:08:02Z",
  "source": "idp-service-orchestrator",
  "actor": {
    "principalType": "human",
    "pseudonymousId": "usr_8f12"
  },
  "beneficiary": {
    "teamId": "team-rentals"
  },
  "context": {
    "onboardingJourneyId": "onb-42",
    "serviceJourneyId": "svcj-42",
    "componentId": "cmp-booking-api",
    "templateVersion": "api-template-v4",
    "platformVersion": "2026.12",
    "persona": "application-developer"
  },
  "outcome": {
    "status": "completed",
    "reasonCode": null
  }
}
~~~

### 16.1. Correlation IDs

Use:
- <code>memberJourneyId</code> for overall onboarding.
- <code>accessRequestId</code> for access permissions.
- <code>serviceJourneyId</code> for a service creation run.
- <code>operationId</code> for each backend operation.
- <code>componentId</code> for the created service.
- <code>traceId</code> for distributed traces.

One member journey can include multiple service journeys. Do not collapse them into one request.

### 16.2. Actor, Beneficiary, and Executor

The requester, the onboarded member, the receiving team, and the machine executor can all differ. Record them explicitly to separate self-service from manual assistance.

### 16.3. Timestamp Semantics

Keep <code>occurredAt</code>, <code>recordedAt</code>, <code>ingestedAt</code>, and effective dates where needed. Use UTC, synchronize clocks, and do not substitute ingestion time for occurrence time.

### 16.4. Deduplication

Use event IDs and idempotency/canonical journey keys. Webhook retries must not create a second first service or double-count activation.

## 17. Data Model for Onboarding Journeys

A fact record per member journey can look like:

~~~yaml
apiVersion: analytics.idp.example/v1
kind: MemberOnboardingFact
metadata:
  id: onb-42
spec:
  memberRef: member:pseudonymous/usr_8f12
  teamRef: team:org-rental/team-rentals
  persona: application-developer
  cohort: 2026-12
  timestamps:
    membershipEffectiveAt: "2026-12-01T09:00:00Z"
    identityReadyAt: "2026-12-01T10:00:00Z"
    portalAccessReadyAt: "2026-12-01T10:30:00Z"
    onboardingReadyAt: "2026-12-01T11:00:00Z"
    firstServiceRequestedAt: "2026-12-02T09:00:00Z"
    firstServiceCreatedAt: "2026-12-02T09:08:00Z"
    firstServiceUsableAt: "2026-12-02T09:25:00Z"
  status:
    onboarding: ready
    firstService: usable
  contractVersions:
    onboarding: developer-onboarding-v2
    serviceCreation: service-created-v3
    usableService: dev-service-usable-v1
~~~

Illustrative data. The analytics store can use a pseudonymous member key; real-identity mapping stays in a separately privileged system.

### 17.1. One Row per Member Journey

The member fact has a grain of one onboarding journey. The service journey fact has a grain of one service creation. Stage facts have multiple records per step/attempt. Do not join raw event streams directly without deduplicating.

### 17.2. Effective-Dated Dimensions

Teams, personas, roles, eligibility, and ownership can change. Store snapshots/effective dates so historical analysis retains accurate context.

### 17.3. A Member Can Create Multiple Services

Only the first service counts toward first-service activation; subsequent services count as repeat use or team adoption. Do not sum all service creations into the first-service count.

## 18. Computing Durations and Percentiles

Example pseudo SQL:

~~~sql
SELECT
  persona,
  team_maturity,
  PERCENTILE_CONT(0.50) WITHIN GROUP (
    ORDER BY EXTRACT(EPOCH FROM (onboarding_ready_at - membership_effective_at))
  ) AS p50_seconds,
  PERCENTILE_CONT(0.90) WITHIN GROUP (
    ORDER BY EXTRACT(EPOCH FROM (onboarding_ready_at - membership_effective_at))
  ) AS p90_seconds,
  COUNT(*) AS completed_members
FROM member_onboarding_fact
WHERE onboarding_status = 'ready'
  AND membership_effective_at >= :cohort_start
  AND membership_effective_at < :cohort_end
  AND onboarding_contract_version = 'developer-onboarding-v2'
GROUP BY persona, team_maturity;
~~~

Percentile syntax varies across warehouse engines; this is illustrative SQL.

### 18.1. Select Cohorts by Start Time

If the question is "how long did people who joined the team this month take," filter by `membershipEffectiveAt`. Filtering by `onboardingReadyAt` mixes in members who started in prior periods and skews the cohort.

### 18.2. Completed-Only Bias

p90 over members already onboarding-ready ignores those still stuck pending for a long time. Always report pending age/count, failures, blocked states, and incomplete cohorts.

### 18.3. Percentiles Need Volume

p95 across 8 new members is unstable. Display sample sizes, use longer windows, or show the raw distribution for small cohorts.

### 18.4. Do Not Average Percentiles

Do not average each team's p90 to obtain an organization p90. Compute over the raw duration population or use a valid distributional method.

## 19. Stage Timing and Bottleneck Analysis

When onboarding or first-service time increases, check in order:

1. Was the membership event emitted on time?
2. Is identity/group provisioning slow?
3. Are role mappings/tenant scopes wrong?
4. Is portal/catalog access verified?
5. Can developers find the right template?
6. Is form/schema validation causing rework?
7. Is the repository/SCM API queuing or rate-limiting?
8. Is catalog ownership/metadata waiting on an owner?
9. Is CI bootstrap missing runners/secrets/configs?
10. Are provisioning/resource dependencies slow?
11. Is first deployment/health verification failing?
12. Is notification/handoff leaving developers unsure of the next step?

### 19.1. Pareto by Delay Contribution

Rank stages by:
- Total wall-clock delay.
- p90 duration.
- Number of affected members/journeys.
- Retries/rework.
- Manual interventions.
- Owner and remediation path.

A stage with high p90 that only affects one rare service class may be prioritized differently from an access step slowing down every new member.

### 19.2. Queue vs. Processing

If the repo creation worker takes 15 seconds while queuing for 20 minutes, speeding up the API will not solve it. If CI bootstrap takes 18 minutes due to runner capacity, check scheduler/runner utilization and caching.

### 19.3. Discovery Friction

If the time from `onboarding-ready` to `first valid service request` is long, causes may include:
- Not knowing where to start.
- Templates not matching the use case.
- Docs lacking examples.
- Confusing catalog search.
- Unclear ownership/support routes.
- Developer not yet having a real task.

Do not assume users are slow; check interviews and task context.

### 19.4. Manual Assistance

Record when a platform operator or teammate steps in for part of the task. If assisted journeys are faster than self-service, identify which parts of the platform are not truly self-service yet.

## 20. SLOs and Targets for Onboarding/First Service

An SLO can define the percentage of members/journeys hitting a milestone within target time:

\[
\text{Onboarding SLO compliance} =
\frac{\text{Eligible members onboarding-ready within target}}
{\text{Eligible members in matured cohort}}
\times 100\%
\]

\[
\text{First-service SLO compliance} =
\frac{\text{Eligible first-service journeys completed within target}}
{\text{Eligible first-service journeys started}}
\times 100\%
\]

Illustrative target examples:
- 90% of members have portal/catalog access within 4 business hours of membership effective time.
- 90% of developers complete onboarding-ready within one business day.
- 90% of standard API service scaffolds valid within 10 minutes of valid request.
- 85% of first development service deployments usable within 60 minutes of valid service request.

These are not universal benchmarks. Targets must reflect baseline, role, dependencies, service class, and internal expectations.

### 20.1. SLOs Need Clear Populations and Clocks

Specify:
- Persona/capability.
- Start/end contract.
- Eligible cohort.
- Business hours vs. wall-clock.
- Observation window.
- Treatment of transfers, pending, denied, cancelled, and unknown.
- Contract version.

### 20.2. Do Not Exclude Pending Members to Look Better

Matured cohorts handle censoring, yet pending cases still need dashboard age and count. Never drop the slowest members from reports without disclosure.

### 20.3. Guardrails

Improving onboarding must not:
- Grant overly broad permissions.
- Skip MFA/approvals/security checks.
- Create services lacking owners or policy metadata.
- Bypass CI/security checks.
- Mark usable before verification passes.
- Use machine identities to fake self-service.

Track unauthorized access, policy bypasses, bootstrap failures, false Ready, and security findings.

## 21. Dashboards for Onboarding and First Service

### 21.1. Member Onboarding Overview

- Eligible new members.
- Membership-to-access-ready p50/p90.
- Onboarding-ready p50/p90.
- % meeting access/onboarding targets.
- Pending/blocked age.
- Access denial reasons.
- Manual assistance rate.

### 21.2. First-Service Overview

- First valid service requests.
- First-service-created p50/p90.
- First-usable-service p50/p90.
- Completion rate.
- First-deploy success.
- Template/version adoption.
- Assisted vs. self-service.
- CI/bootstrap failure rate.

### 21.3. Funnel and Stage Breakdown

- Membership → identity → portal → onboarding ready.
- Discovery → template → request → repo → catalog → CI → usable.
- Stage duration, queue time, retries, and owners.
- Top blocked/failure reasons.
- Cohort maturity and sample size.

### 21.4. Segmentation

- Persona, team maturity, service class.
- New hire/transfer/rehire.
- Template/platform version.
- Region/tenant.
- Self-service/assisted.
- Environment/risk class.

### 21.5. Example Dashboard Summary

| Metric | Current period | Previous period | Interpretation |
| --- | ---: | ---: | --- |
| New eligible members | 32 | 28 | Cohort grew |
| Membership-to-access-ready p90 | 5.2 hrs | 7.1 hrs | Access provisioning improved |
| Onboarding-ready p90 | 1.4 days | 1.8 days | Total time decreased |
| First-service-created p50 | 9 min | 11 min | Scaffolding faster |
| First-service-created p90 | 48 min | 42 min | Tail worsened |
| First usable service within 1 day | 72% | 75% | Slight decline |
| CI bootstrap failure rate | 6% | 4% | Needs investigation |
| Manual assistance rate | 18% | 23% | Fewer manual assists |
| Pending access over 4 hours | 7 | 3 | IAM backlog grew |
| Unknown/incomplete journeys | 2.1% | 1.5% | Data quality concern |

Illustrative numbers. Improving p50 alongside worsening p90 indicates most journeys sped up while the tail retains bottlenecks.

## 22. Privacy and Responsible Onboarding Analytics

Onboarding data involves when members join teams, access grants, and work behavior. Avoid turning product metrics into personal surveillance tools.

### 22.1. Data Minimization

Analytics typically only need:
- Pseudonymous member ID.
- Team/persona/capability.
- Effective/recorded timestamps.
- Milestone/status/reason codes.
- Template/platform version.
- Journey/operation IDs.

Do not collect:
- Source code contents.
- Secrets/tokens.
- Customer payloads.
- Keystrokes/screen recordings.
- Personal location.
- Unnecessary chat/terminal contents.
- Sensitive HR details not serving analysis.

### 22.2. Purpose Limitation

State clearly that the goal is improving onboarding workflows, self-service, and platform reliability. Do not use time-to-first-service to rank individual employee productivity.

### 22.3. Aggregate by Default

Dashboards default to cohort/team/capability levels with a minimum group size. Avoid exposing individual details to managers without appropriate purpose/authority.

### 22.4. Access and Retention

Raw events, identity mappings, team membership history, and security audits have different access/retention rules. Keep pseudonymous mappings in a separate identity system; retain raw analytics only as long as needed.

## 23. Data Quality and Metric Governance

Required checks:
- Valid membership effective dates and recorded dates.
- Canonical member/team IDs.
- Principal types (human/bot/service account).
- Unique journey IDs and deduplication.
- Event schema/versioning.
- Timestamp ordering and clock skew.
- Authoritative start/end event sources.
- Valid state transitions.
- Team/persona eligibility snapshots.
- Contract versions.
- Reconciliation with identity, SCM, catalog, CI, and deployment sources.
- Dashboard freshness/completeness.

### 23.1. Late/Out-of-Order Events

A membership event may arrive after an access event due to sync lag. Use effective times and authoritative sources to reconstruct timelines; do not assume wrong event ordering solely from ingestion order.

### 23.2. Missing End Events

If the repository was created but `service.create.completed` was lost, reconcile against SCM/catalog/CI sources. Do not substitute browser toast events as evidence.

### 23.3. Metric Versioning

If `onboarding-ready` shifts from "portal access" to "portal + catalog + template + support route," the metric series changes semantics. Version contracts/metrics and note series breaks or perform controlled backfills.

### 23.4. Ownership

The product/platform team owns definitions and actions; identity, SCM, CI, and catalog owners verify events/sources; the analytics team manages models/quality. Every stage needs an owner and escalation route.

## 24. Experimentation: Improving the First-Service Journey

Example hypothesis:

"Displaying recommended templates by service class, together with owner/support routes and generated-output previews, will reduce onboarding-ready-to-first-request time and increase first-service completion without increasing template mismatches or policy violations."

### 24.1. Changes to Test

- Role-based onboarding checklists.
- Catalog landing pages by team/service class.
- Template chooser with comparisons and previews.
- Pre-filled metadata from catalog/identity.
- Early validation before submission.
- Stage-by-stage progress timelines.
- Error guidance with owner/next action.
- CI bootstrap diagnostics.
- Automated first-deploy smoke tests.

### 24.2. Primary Metrics

- Onboarding-ready-to-first-valid-request.
- First-service completion rate.
- First-service-created p90.
- First-usable-service within target.
- Manual assistance rate.

### 24.3. Guardrails

- Wrong owner/template rate.
- Missing policy/security metadata.
- CI bootstrap failure.
- Unauthorized access.
- Production policy bypasses.
- False usable/health.
- Developer confusion feedback.

### 24.4. Experiment Unit

Teams often share templates and docs; randomize by team/cohort or staged rollout to reduce contamination. For small help-copy changes, usability testing may be more suitable than A/B testing.

### 24.5. Attribution

Onboarding time can shift due to HR/team-directory sync, IAM providers, laptop readiness, or team workload. Record these factors so not all improvements are attributed to the IDP.

## 25. Runbooks When Onboarding or First Service Is Slow

### 25.1. Membership Effective but Portal Unreachable

1. Check active identity principal.
2. Check team/group sync and effective time.
3. Verify role binding/tenant scope.
4. Check SSO/session and API authorization.
5. Identify the identity/IDP adapter owner.
6. Record blocked reason and `access-ready` time once verified.

### 25.2. Portal Accessible but Templates Missing

1. Resolve team/component ownership.
2. Check catalog visibility/eligibility.
3. Check persona/role filters.
4. Check template lifecycle/version.
5. Verify permissions and region/tenant scope.
6. Provide next action/owner.

### 25.3. Repository Created but CI Bootstrap Fails

1. Confirm repo and permissions.
2. Check workflow files/template version.
3. Check runner availability/quota.
4. Check secret references and workload identity without printing plaintext.
5. Inspect redacted policy checks and build logs.
6. Retry idempotently or create a remediation action.
7. Mark `first-service-created` only once the contract passes.

### 25.4. First Deployment Not Usable

1. Check artifact/build provenance.
2. Check target/environment/config.
3. Check provisioning/identity/network bindings.
4. Inspect sync/rollout/health.
5. Run smoke test from consumer context.
6. Record both technical status and user handoff status.

### 25.5. p50 Drops While p90 Rises

1. Segment by persona/team/template/service class.
2. Inspect pending/blocked tails.
3. Inspect queue, IAM, and CI bootstrap stages.
4. Compare assisted vs. self-service.
5. Check whether new cohorts have more complex workloads.
6. Prioritize bottlenecks affecting many members and the tail.

## 26. Common Anti-Patterns

| Anti-pattern | Consequence | Improvement |
| --- | --- | --- |
| Starting clock at first login | Ignores permission wait | Membership-to-access-ready |
| Ending at account active | Fake onboarding-ready | Role-specific readiness contract |
| Ending first service at repo created | Missing catalog/CI/ownership | Service-created contract |
| Merging created and usable | Hides deploy/resource bottlenecks | Two separate metrics |
| Counting production access for all developers | Wrong denominator and over-privileging | Role/capability-based eligibility |
| Measuring only completed members | Slow pending members vanish | Pending age/censoring |
| Treating transfers like new hires | Heterogeneous cohort | Segment member type |
| Counting operator-created as self-service | Fake adoption | Actor/beneficiary/executor |
| Retries reset timer | Artificially low TTFS | Preserve original journey start |
| Not storing template version | Cannot locate regressions | Versioned attribution |
| Team mapping via current profile | Distorted history | Effective-dated dimensions |
| Mixing different roles | Wrong readiness criteria | Persona-specific contracts |
| Using docs viewed as onboarding ready | Does not prove capability | Task/access verification |
| Skipping security checks for speed | Increased risk | Optimize orchestration, keep guardrails |
| No owner per stage | Bottleneck unresolved | Stage ownership |
| Not measuring manual assistance | Fake self-service | Assisted journey events |
| Looking only at median | Tail onboarding remains very slow | p90/pending age |
| Frontend events confirm completion | False success | Authoritative domain events |
| No deduplication | First service double-counted | Canonical journey/event IDs |
| Marking abandoned when events go quiet | False churn/failure | Timeout + reconciliation |
| Ranking developers by TTFS | Perverse incentives and privacy harm | Aggregate product analytics |
| Silently changing end conditions | Loss of comparability | Contract/metric versioning |
| Not recording no-opportunity | Wrong retention/activation | Opportunity-aware cohorts |

## 27. Lab Exercise: Measuring Onboarding and First Service for Rental App

**Context:** Rental App's IDP serves 40 teams. In one month, 30 new developers are eligible for onboarding:
- 24 get portal access within 4 hours.
- 21 reach onboarding-ready within one business day.
- 18 submit a first valid service request.
- 16 services are created with valid repo/catalog/owner/CI bootstrap.
- 12 services complete their first development deployment and pass smoke tests.
- 5 journeys required platform operator assistance.
- 3 members are still pending access at report time.
- 2 members transferred teams before needing to create a service.

### 27.1. Task A — Define Populations and Clocks

1. Determine the eligible member cohort.
2. Define membership-to-access-ready.
3. Define onboarding-ready by persona.
4. Define first-service-created and first-usable-service.
5. Classify the 2 transferred members and 3 pending members.
6. Choose the observation window.

### 27.2. Task B — Compute Metrics

1. Compute access-ready within target across 30 members assuming all 30 are in a matured cohort.
2. Compute the onboarding-ready rate.
3. Compute the first-service request rate.
4. Compute first-service completion across the 18 requests.
5. Compute first usable service across the 18 requests.
6. Compute manual assistance rate assuming 5 unique journeys.
7. Explain why 12/30 should not be called overall activation if some roles do not need to create services.

### 27.3. Task C — Bottlenecks and Segmentation

1. Break down identity/access/discovery/template/repo/CI/deploy.
2. Propose separate cohorts for new hires and transfers.
3. Identify which metrics need p50/p90.
4. Design pending age and unknown reconciliation.
5. Pick 3 improvements for the first-service journey.
6. Specify guardrails to preserve.

### 27.4. Task D — Instrumentation

1. Design an event schema with `memberJourneyId`/`serviceJourneyId`.
2. Name authoritative sources for membership, access, repo, catalog, CI, and runtime.
3. Design member/service fact tables.
4. Handle duplicate/late events and effective dates.
5. Choose privacy controls.
6. Propose a dashboard for the platform product owner.

### 27.5. Reference Solutions

- Access-ready within target = 24/30 = **80%**, assuming all 30 are eligible and have a complete observation window.
- Onboarding-ready = 21/30 = **70%**.
- First-service request rate = 18/30 = **60%**; this is the journey start rate, not completion.
- First-service-created completion = 16/18 = **88.9%**.
- First usable service = 12/18 = **66.7%** using requests as the denominator; across the member cohort it is 12/30 = 40%, which answers a different question.
- Manual assistance rate = 5/18 = **27.8%** assuming the five journeys do not overlap.
- The 3 pending cases must be reported separately; the 2 transfers must be segmented by eligibility/opportunity and not automatically counted as churn.
- If some roles do not need to create services, first-service activation must use the proper eligible developer population or persona-specific first-value events.

## 28. Self-Check Questions

**Question 1.** Does an active account mean onboarding is complete?  
**Answer:** No. Role-based access/readiness contracts are required.

**Question 2.** Should the onboarding clock start at first login?  
**Answer:** No if you want to measure permission wait time too; use an appropriate membership/access start.

**Question 3.** Does repository created mean first service usable?  
**Answer:** No. Catalog, ownership, CI, resources, and verification remain.

**Question 4.** Should first-service-created and first-usable-service be two metrics?  
**Answer:** Yes, because they reflect two distinct milestones.

**Question 5.** Does every developer need production access to be onboarding-ready?  
**Answer:** No. Readiness depends on role and capability.

**Question 6.** Is a platform engineer creating a service on someone's behalf self-service?  
**Answer:** No. Actor and beneficiary must be distinguished.

**Question 7.** Should transfers be mixed with new hires?  
**Answer:** No if access/account baselines differ; segment separately.

**Question 8.** Is a member pending since yesterday an onboarding failure?  
**Answer:** Cannot conclude yet; it may be censored/pending.

**Question 9.** Do retries reset TTFS?  
**Answer:** No if part of the same journey; keep original start and attempts.

**Question 10.** Can you sum durations of stages running in parallel?  
**Answer:** Not to infer wall-clock time; use the critical path.

**Question 11.** Are frontend events sufficient to confirm repo/CI readiness?  
**Answer:** No. Authoritative SCM/CI/catalog sources are needed.

**Question 12.** Why is template version needed?  
**Answer:** To determine whether template changes affect first-service time/failures.

**Question 13.** Is the first-service request rate a completion rate?  
**Answer:** No. It measures journey starts.

**Question 14.** Should people without a service-creation use case be included in the first-service denominator?  
**Answer:** No if the metric is defined for eligible service creators; publish eligibility rules.

**Question 15.** Why measure manual assistance?  
**Answer:** To avoid mistaking platform operator assistance for self-service.

**Question 16.** What does it mean if p50 drops while p90 rises?  
**Answer:** Most cases are faster while the tail may be worsening; segment and stage analysis is needed.

**Question 17.** Should developers be ranked by service creation time?  
**Answer:** No. Use aggregates to improve the product.

**Question 18.** Can CI/security checks be skipped to hit onboarding targets?  
**Answer:** No. Reduce rework/queuing while preserving guardrails.

**Question 19.** Do metrics need contract versions?  
**Answer:** Yes. Changing end conditions changes time-series meaning.

**Question 20.** Must first usable service always be a production deployment?  
**Answer:** No. Development/staging can suffice if aligned with the goal and contract.

## 29. Checklist for Measuring Onboarding and First Service

- [ ] Separate membership-to-access-ready, onboarding-ready, first-service-created, and first-service-usable.
- [ ] Start/end events have semantics, owners, and authoritative sources.
- [ ] Membership effective dates and recorded/ingested timestamps are distinguished.
- [ ] Personas/roles have distinct readiness contracts.
- [ ] Production access is not a default prerequisite for onboarding.
- [ ] Eligible populations, exclusions, and observation windows are published.
- [ ] New hires, transfers, rehires, and existing-account first-time users are segmented.
- [ ] First-service journeys include template, repo, catalog, owner, CI, and access milestones.
- [ ] First-usable contracts include resources/deploy/verification where appropriate.
- [ ] Actor, requester, beneficiary, and executor are distinguished.
- [ ] Assisted journeys are not miscounted as self-service.
- [ ] Funnels support optional branches and role-specific steps.
- [ ] Pending/blocked/failed/cancelled/abandoned/unknown/censored are separated.
- [ ] Retries do not reset the original journey clock.
- [ ] Stage timing separates queuing, processing, approvals, dependencies, and user waits.
- [ ] Parallel stages are analyzed via critical path.
- [ ] Percentiles include sample sizes, cohort maturity, and pending age.
- [ ] Event schema includes `memberJourneyId`/`serviceJourneyId`/`operationId`.
- [ ] Identity, SCM, catalog, CI, provisioning, and runtime events are reconciled.
- [ ] Team/persona/template/platform dimensions have effective dates/versions.
- [ ] Privacy purpose, minimization, aggregation, access, and retention are defined.
- [ ] Dashboards include access, onboarding, first-service, first-usable, and guardrails.
- [ ] SLO targets are baseline-driven and do not incentivize dropping security controls.
- [ ] Metric contracts/versions and owners are governed.
- [ ] Improvement experiments have primary metrics and guardrail metrics.
- [ ] Runbooks define owners/next actions for every blocked stage.
- [ ] STEP 4/readback does not equate to deployed onboarding analytics or academic QA.

## 30. Summary

**Measuring new member onboarding time and time to first service** requires multiple clocks with distinct meanings. `Membership-to-access-ready` measures time to obtain needed permissions; `onboarding-ready` measures readiness to start role-based work; `first-service-created` measures time to create a valid scaffold and metadata; `first-usable-service` measures until the developer can run/deploy and verify the outcome. Collapsing these milestones hides where developers actually wait.

A reliable metric requires eligible cohorts, effective start times, end contracts, journey IDs, authoritative event sources, and handling for pending/blocked/failed/unknown states. Break down identity, access, discovery, templates, repositories, catalog, CI, resource provisioning, and verification. Read p50 alongside p90, pending age, and manual assistance to see both typical experience and the tail.

The goal is not to get developers to "rush through onboarding" or scaffold a repository in seconds by skipping ownership, policies, and CI checks. The goal is to help new members find the golden path, get the right permissions, create compliant services, and reach first value with less waiting, fewer manual assists, and less rework.

When the service catalog establishes ownership, templates generate compliant scaffolds, self-service APIs connect identity/SCM/CI/provisioning, event contracts record milestones, analytics protect privacy, and dashboards surface bottlenecks with owners, **the Internal Developer Platform becomes an internal product that guides new developers from team membership to their first usable service clearly, safely, and measurably**.
