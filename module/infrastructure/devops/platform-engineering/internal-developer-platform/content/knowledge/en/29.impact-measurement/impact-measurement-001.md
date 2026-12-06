# Measuring Usage Rate, Returning Users, and Journey Completion

An Internal Developer Platform (IDP) can have hundreds of service catalog entries, dozens of templates, and a polished portal, yet that still does not prove developers are receiving value. Some users log in every day but still have to message the platform team to create a service. Others visit the portal once, complete service creation, provision an environment, and deploy in a few minutes, then return to working on their product. Some teams use the golden path regularly but still get stuck at the production access step. If you only count page views, logins, or clicks on the Deploy button, the platform may report growth while developers' actual work has not improved.

Measuring IDP effectiveness requires answering three different questions:

1. **Usage rate (adoption/usage):** how many developers or teams in the eligible group have actually used the platform's valuable capabilities?
2. **Returning users (retention/repeat use):** after their first use, do developers continue returning when a relevant need arises, or is the platform only tried once?
3. **Journey completion:** do users complete end-to-end work such as creating a service, provisioning resources, deploying, and verifying the result, or do they get stuck along the way?

An **Internal Developer Platform** is an internal product that helps developers create services, provision resources, and deploy through standardized paths. Therefore, measurement needs to track **the work developers want to complete**, not just UI activity. This lesson builds a way to measure adoption, retention, and journey completion with clear definitions, sound denominators, reliable events, appropriate segmentation, privacy protections, and a product improvement loop.

This lesson belongs to the **Impact Measurement** chapter of the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module. The module explores the service catalog, templates, self-service APIs, guardrails, platform operations, and measuring developer experience. The example events, schemas, metrics, and endpoints in this lesson are reference models; organizations need to adapt them to their existing identity, telemetry, and privacy policy systems.

> **Principle:** Measure **whether users complete relevant work**, against an explainable denominator; distinguish users, teams, services, and workloads; calculate retention by usage opportunity; and combine speed with quality, reliability, security, and developer experience.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish adoption, usage, activation, retention, repeat use, and journey completion.
2. Choose the appropriate unit of measurement: developer, team, service, journey, environment, or capability.
3. Construct an eligible population and accurate denominator for adoption rate.
4. Define active use based on valuable actions rather than logins/page views alone.
5. Measure activation from the starting point to the moment a developer achieves first value.
6. Measure retention by cohort, time window, and opportunity-to-use.
7. Design funnels and journey completion for service creation, provisioning, and deployment.
8. Distinguish completion, success, abandonment, blocked, retry, and unknown.
9. Build an event taxonomy, event schema, identity mapping, and instrumentation.
10. Segment by team, role, service class, capability, maturity, and platform version.
11. Protect privacy, minimize sensitive data, and avoid excessive individual tracking.
12. Check data quality, attribution, deduplication, and event ordering.
13. Design dashboards/metric trees combining adoption, retention, task success, DX, and guardrails.
14. Use cohort analysis, experiments, and qualitative feedback to find root causes.
15. Turn metrics into product decisions, roadmap priorities, and improvement actions.

## 2. Why Logins and Page Views Do Not Prove Adoption

Suppose a portal has 1,000 authorized developers. During a month:

- 800 log in.
- 700 view the home page.
- 300 open the service catalog.
- 120 create a new service.
- 90 complete service creation and deploy to staging.
- 40 use self-service provisioning again in another journey.

If a report only says "80% active developers" based on logins, the platform looks widely used. Yet only 12% of eligible developers completed a valuable service creation journey during the month. The two numbers answer two different questions.

### 2.1. Activity Does Not Equal Value

| Behavior | What can it measure? | Sufficient to conclude adoption? |
| --- | --- | --- |
| Login | Access occurred | No |
| Page view | Page was viewed | No |
| Search catalog | Search occurred | Not sufficient |
| Open template detail | Consideration occurred | Not sufficient |
| Submit service request | Journey started | Not sufficient |
| Service created and catalog record Ready | Task completed | Can count as activation |
| Resource provisioned and usable | Self-service value received | Yes |
| Deployed via golden path and runtime Ready | Delivery journey completed | Yes |
| Returned to use capability on next need | Repeat use/retention | Yes, if usage opportunity is defined |

### 2.2. Measure by Product Value

An IDP is not a social network that aims to maximize time spent on the portal. A good experience may help developers complete a task quickly and leave. Therefore, increasing session duration can be either a good or a bad sign; it must be read alongside completion, errors, and time-to-task.

### 2.3. Metrics Require Context

"There were 500 deployments" does not tell us:
- Were the 500 deployments successful or did they involve many retries?
- Did the 500 operations belong to 500 services or a single service?
- How many teams were eligible to use it?
- Were deployments done through the IDP or an external native pipeline?
- Did deployments go to production or only staging?
- Did the runtime reach Ready?
- Did users have to ask a platform operator to perform the action for them?

## 3. Metric Dictionary: Adoption, Activation, Retention, and Completion

| Concept | Practical definition in an IDP | Example |
| --- | --- | --- |
| **Eligible population** | Group of developers/teams with the need and permission to use a capability in the period | Developers belonging to onboarded teams |
| **Reach** | Users who are aware of / have accessed the product | Opened the portal |
| **Adoption** | Share of the eligible population actually using a valuable capability | Used a template to create a service |
| **Activation** | User reaches the first value event after onboarding | First service provisioned successfully |
| **Active use** | At least one valuable action within the window | Completed a deployment journey |
| **Repeat use** | Performed a valuable task again | Provisioned/deployed another service |
| **Retention** | Cohort continues using in subsequent periods when opportunities arise | Team returns to use self-service in the following week |
| **Journey start** | Starts a defined workflow | Submitted a create-service request |
| **Journey completion** | Reaches the workflow's end condition | Service Ready with valid owner/catalog binding |
| **Task success rate** | Share of journeys achieving a successful outcome | Completed / eligible started journeys |
| **Abandonment** | Journey started without completion within the timeout | Request left unfinished |
| **Time to value** | Time from start point to the first valuable outcome | Onboarding to first deploy Ready |
| **Friction** | Error step, retry, wait, support, or manual workaround | Ticket to grant permissions |
| **Capability adoption** | Usage level of a specific capability | Golden path deployment |

### 3.1. Definitions Must Tie to Observable Behavior

"Active developer" needs to be described with concrete events and conditions. For example: a developer is counted as active in a month if they are the actor of at least one completed self-service journey, or one valuable operation accepted by policy. Do not change definitions across dashboards.

### 3.2. One User Can Be Active While the Team Has Not Adopted

One person trying a template does not mean the team has shifted its workflow. Measure at both individual and team levels, and avoid using a single active champion to conclude the entire team has adopted.

### 3.3. A Team Can Be Adopted Even If Each Individual Uses It Infrequently

Platform provisioning is often low-frequency. A team may complete a service onboarding in a quarter and not need to create a new service for several months. Do not use DAU/MAU as the sole primary KPI for infrequent tasks.

## 4. Defining Units of Measurement and Scope of Analysis

Before computing metrics, decide on the unit of analysis:

| Unit | Used to answer | Notes |
| --- | --- | --- |
| Developer | Who is using the capability? | Do not use for individual ranking |
| Team | Has the team incorporated the golden path into its workflow? | Handle team size/ownership changes |
| Service/component | How many services are managed via the IDP? | A service can have multiple owners |
| Journey/operation | Did the task complete? | Requires a unique journey ID |
| Capability | Which template/provisioning/deploy capability is used? | Compare capabilities |
| Environment | Adoption in staging/production? | Risk and permissions differ |
| Organization/business unit | Organization-wide coverage | Avoid masking team differences |
| Cohort | Does a group onboarded in the same period continue using it? | Requires a stable cohort definition |

### 4.1. Choose Grain Before Aggregating

An event can be counted by user, operation, or service. If you sum all three, the same action may be counted multiple times. A fact table should have a clear grain, such as **one row per journey**, while the detailed event stream is used to reconstruct individual steps.

### 4.2. Actor Differs from Beneficiary

A platform engineer might create a service on behalf of a developer; the developer is the beneficiary, not the actor performing the task. Counting only the service owner can lead to the false conclusion that developers are self-serving. Distinguish:
- **Actor:** the principal performing the action.
- **Requester:** the person submitting the request.
- **Owner/beneficiary:** the team/service receiving the value.
- **Executor:** the machine identity executing provisioning/deployment.

### 4.3. User Identity vs. Service Identity

Automation running a pipeline daily is not a developer returning to the portal. Machine principals must be classified separately; do not add service accounts into active developer counts.

## 5. Eligible Population: The Denominator Determines Whether a Metric Is Meaningful

Adoption rate is commonly calculated as:

\[
\text{Adoption rate} =
\frac{\text{Eligible units with qualifying use in period}}
{\text{Eligible units in period}} \times 100\%
\]

The formula is simple, but **eligible units** must be defined. For example, developers without production permissions should not be in the denominator of "production deployment capability adoption," though they can be in the denominator of "service catalog adoption."

### 5.1. Examples of Different Denominators

| Metric | Eligible population | Should not be in denominator |
| --- | --- | --- |
| Catalog adoption | Onboarded developers/teams with a need to create/own services | External users, bot identities, non-onboarded teams |
| Template adoption | Teams creating a new service in the period with an applicable template | Teams with no need to create a service |
| Provisioning adoption | Teams with provisioning permissions and use cases | Teams only using existing resources without provisioning needs |
| Production deploy adoption | Services/teams allowed to deploy to production via the IDP | Services without a production target or without permissions |
| Rollback capability usage | Releases/incidents with a rollback use case | Do not count every service as needing a rollback in the period |

### 5.2. Eligibility Must Be Snapshotted Over Time

Teams can onboard mid-month, leave the organization, change owners, or lose permissions. Using the current state to recalculate denominators for prior months can alter history. Store effective dates or cohort snapshots.

### 5.3. Exclusions Must Be Transparent

If excluding teams with no need or services without a production target, document the reason. Do not quietly exclude low-adoption teams just to make rates look better.

### 5.4. Avoid Denominator Inflation

One person may belong to multiple teams, or one service may have multiple owners. Choose rules:
- Unique developer by canonical identity.
- Team by stable team ID.
- Service by canonical component ID.
- If a person belongs to multiple teams, attribute by the journey's team context or a published primary-team rule.

## 6. Measuring Usage Rate (Adoption)

Adoption should be measured by capability and appropriate population.

### 6.1. Developer Adoption

\[
\text{Developer adoption} =
\frac{\text{Eligible developers with qualifying use}}
{\text{Eligible developers}} \times 100\%
\]

Qualifying use can be completing at least one self-service journey in the period. Merely opening the portal is reach, not adoption.

### 6.2. Team Adoption

\[
\text{Team adoption} =
\frac{\text{Eligible teams with qualifying use}}
{\text{Eligible teams}} \times 100\%
\]

A team is considered adopted when a service owner uses a capability via the golden path and the outcome is verified. Coverage thresholds—such as the majority of the team's new services being created via the IDP—can be added, provided the threshold is appropriate and published.

### 6.3. Service Coverage

\[
\text{IDP-managed service coverage} =
\frac{\text{Eligible services registered and managed through IDP}}
{\text{Eligible services}} \times 100\%
\]

Catalog registration alone does not mean managed. Conditions must be defined, such as ownership, deployment binding, operational metadata, and lifecycle being synchronized.

### 6.4. Capability Adoption

| Capability | Suggested qualifying use |
| --- | --- |
| Service catalog | Owner updates metadata/ownership or uses catalog to discover services |
| Template | Creates repository/service from template and passes validation |
| Provisioning | Resource request is provisioned and Ready |
| Deployment | Deployment operation reaches target state |
| Rollback | Rollback operation meets recovery criteria |
| Policy self-service | Request is evaluated and user resolves requirements properly |
| Observability onboarding | Service has confirmed health profile/telemetry |
| Golden path | Create→provision→deploy journey completes per standard |

### 6.5. Adoption Depth

We can distinguish:
- **Registered:** service has a catalog record.
- **Configured:** ownership, repo, and bindings are set up.
- **Operationalized:** has health, support, and policy metadata.
- **Self-served:** team completes tasks themselves via the platform contract.
- **Standardized:** service continues using the golden path throughout its lifecycle.

Do not collapse these tiers into a single adoption number when they represent different maturity levels.

## 7. Active Use: Choosing Windows by Task Frequency

DAU, WAU, and MAU can be useful for portal discovery, but provisioning/deployment require windows aligned with work cycles.

| Window | Potentially suitable for | Limitations |
| --- | --- | --- |
| Daily | CI troubleshooting, frequent operational workflows | Too short for service creation |
| Weekly | Deployment, catalog maintenance, team workflows | Does not reflect rare tasks |
| Monthly | Provisioning, service onboarding | Masks short-term changes |
| Quarterly | New service creation, environment onboarding | Slow feedback loop |
| Per opportunity | Each time a service creation/release need arises | Requires identifying opportunities |

### 7.1. Do Not Force Every Capability into MAU

If a team only creates a service once a quarter, low MAU may be completely normal. Measuring adoption/retention by **opportunity** and task completion is more appropriate.

### 7.2. Active Use Is More Than Clicks

Qualifying events should reflect meaningful outcomes or steps. Examples:
- **service.create.completed**.
- **resource.provision.ready**.
- **deployment.operation.ready**.
- **catalog.ownership.confirmed**.

Events like **button.clicked** are for analyzing UX friction, not primary adoption.

### 7.3. Count Unique Actors and Unique Teams Separately

One developer deploying 50 times in a month is one active user, not 50 users. Reports should show:
- Unique developers.
- Unique teams.
- Unique services.
- Unique journeys.
- Number of operations.

Do not substitute operation counts for user counts.

## 8. Activation: When Users Receive First Value

Activation is the milestone where a user/team completes an action proving the platform helps them get work done.

### 8.1. Activation Events by Use Case

| Persona/use case | Suggested first-value event |
| --- | --- |
| Developer creating service | Service record/repository created and validation passes |
| Service owner onboarding | Ownership, support route, and deployment binding valid |
| Developer provisioning resource | Resource provisioned and Ready |
| Developer deploying | Runtime observed revision meets criteria |
| Team using golden path | Create→provision→deploy journey completed |
| Operator finding service | Finds correct owner/runbook and opens needed resource |

### 8.2. Time to Activation

\[
\text{Time to activation} =
t_{\text{first value}} - t_{\text{eligible/onboarding start}}
\]

Choose the start point: the day the team is onboarded, the day the user is granted access, or when they start the journey. Both can be measured:
- Onboarding-to-activation.
- Journey-start-to-completion.

### 8.3. Activation Rate

\[
\text{Activation rate} =
\frac{\text{Eligible new users/teams reaching first value in window}}
{\text{Eligible new users/teams in cohort}} \times 100\%
\]

A cohort needs enough time to activate; someone onboarded yesterday should not be counted as failed if the activation window is 30 days.

### 8.4. Activation Does Not Equal Retention

A developer who successfully creates a service once but does not return when the next need arises may be activated but not retained. Conversely, a long-standing service owner can be retained without creating a new service.

## 9. Retention: Users Returning When Relevant Opportunities Arise

Retention answers whether users/teams continue receiving value after their first use.

### 9.1. Cohort Retention

Group users/teams by the timing of their first value, then track the percentage with qualifying use in subsequent periods.

\[
\text{Retention}_{k} =
\frac{\text{Cohort members with qualifying use in period } k}
{\text{Cohort members eligible to be observed in period } k}
\times 100\%
\]

Define N-day/weekly/monthly retention and qualifying events before calculating.

### 9.2. Classic Retention vs. Rolling Retention

- **Classic period retention:** user has qualifying use in a specific period (e.g., Week 4).
- **Rolling retention:** user returns in that period or any time thereafter.
- **Unbounded retention:** share of the cohort that returned at least once after the initial milestone.

Different definitions yield different numbers. Dashboards must state which is used.

### 9.3. Opportunity-Based Retention

For low-frequency capabilities, measure:
- When a team needs to create a new service, do they use the IDP when the opportunity arises?
- Are eligible releases executed via the golden path?
- Are resource requests self-served instead of ticketed/manual?
- Do service owners continue maintaining metadata/health profiles?

A team not creating a new service in a month has not necessarily churned.

### 9.4. Repeat-Use Rate

\[
\text{Repeat-use rate} =
\frac{\text{Users/teams with 2+ qualifying journeys}}
{\text{Users/teams with at least 1 qualifying journey}}
\times 100\%
\]

Can be measured within 30/60/90 days after first value. Separate **repeat use on the same service** from **reusing the capability on another service**.

### 9.5. Define Churn Carefully

Users leaving the company, changing teams, losing permissions, or having no usage opportunity should not automatically be labeled product churn. Classify as:
- Inactive but eligible.
- No opportunity.
- Access removed.
- Team moved to another platform.
- Service retired.
- Unknown.

## 10. Cohort Analysis: Comparing Groups by Time and Context

Cohorts help answer which onboarding, template, or version produces better outcomes.

### 10.1. Cohort Dimensions

- Onboarding month/week.
- Team/organization unit.
- Developer persona/role.
- Service class: API, worker, batch, stateful.
- Template/version.
- Golden path/version.
- Platform feature release.
- Maturity level.
- Environment/capability.
- Region/tenant if permitted by policy.

### 10.2. Example Retention Table

| Onboarding cohort | Week 0 | Week 1 | Week 2 | Week 3 | Week 4 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Month 1 | 100% | 72% | 65% | 61% | 58% |
| Month 2 | 100% | 80% | 74% | 69% | 66% |
| Month 3 | 100% | 84% | 77% | 73% | Insufficient time |

New cohorts without a full observation window must be marked **censored/incomplete**, not compared as if they had a full four weeks.

### 10.3. Cohort Comparisons Must Control for Changes

If Month 3's cohort has more experienced teams or different templates, higher retention is not necessarily due to the new portal. Record changes in eligibility, onboarding, templates, and platform versions.

### 10.4. Small Cohorts and Privacy

Groups with very few people can be identifiable. Apply minimum group size/aggregation thresholds and do not publish individual retention tables to management.

## 11. Journey Completion: Measuring End-to-End Work

A journey is a sequence of steps toward a meaningful outcome. A well-defined journey has:
- A clear start event.
- Defined steps/branches.
- A verifiable completion condition.
- Timeout/abandonment rules.
- Failure/blocked states.
- Actor/beneficiary attribution.
- A unique journey/correlation ID.

### 11.1. Service Creation Journey

~~~mermaid
flowchart TD
    START["Discover catalog"] --> SELECT["Choose template"]
    SELECT --> FORM["Complete service inputs"]
    FORM --> SUBMIT["Submit create request"]
    SUBMIT --> REPO["Repository created"]
    REPO --> CATALOG["Catalog record valid"]
    CATALOG --> OWNER["Owner/support metadata confirmed"]
    OWNER --> COMPLETE["Service creation complete"]
    SUBMIT --> BLOCK["Blocked / validation error"]
    REPO --> FAIL["Provisioning failed"]
~~~

Completion may be repository + catalog record + valid ownership. If the journey goal is "production-ready service," provisioning, deployment, and operational readiness must be added. Do not change the completion definition per dashboard.

### 11.2. Resource Provisioning Journey

~~~mermaid
flowchart TD
    START["Select resource capability"] --> INPUT["Choose approved size/region"]
    INPUT --> REQUEST["Submit request"]
    REQUEST --> POLICY["Policy and quota check"]
    POLICY --> PROVISION["Provisioning operation"]
    PROVISION --> READY["Resource Ready"]
    READY --> CONNECT["Connection/identity verified"]
    CONNECT --> DONE["Resource usable"]
    POLICY --> DENY["Denied with next action"]
    PROVISION --> FAIL["Failed / retry / support"]
~~~

A resource with status Ready that developers cannot access because IAM is not properly bound has not completed the journey under the "resource usable" definition.

### 11.3. Service Deployment Journey

~~~mermaid
flowchart TD
    START["Choose verified artifact"] --> TARGET["Select environment"]
    TARGET --> REQUEST["Submit deployment request"]
    REQUEST --> GATE["Policy / approval"]
    GATE --> DESIRED["Desired state accepted"]
    DESIRED --> SYNC["Controller synced"]
    SYNC --> ROLLOUT["Rollout complete"]
    ROLLOUT --> HEALTH["Application health verified"]
    HEALTH --> DONE["Deployment journey complete"]
    GATE --> BLOCK["Blocked / approval pending"]
    SYNC --> ERROR["Sync/rollout failure"]
    HEALTH --> DEGRADED["Health degraded"]
~~~

### 11.4. Journeys Differ from Operations

One journey can contain multiple operations: creating a repository, provisioning a database, creating a deployment, and updating the catalog. Do not count every API call as a completed journey. Use a parent journey ID and child operation IDs.

## 12. Funnels: Finding Where Users Drop Off in a Journey

Funnels measure the conversion rate from one step to the next.

\[
\text{Step conversion}_i =
\frac{\text{Unique journeys reaching step } i+1}
{\text{Unique journeys reaching step } i} \times 100\%
\]

\[
\text{Journey completion rate} =
\frac{\text{Unique journeys meeting completion criteria}}
{\text{Eligible started journeys}} \times 100\%
\]

### 12.1. Service Creation Funnel Example

| Step | Unique journeys | Conversion from previous step |
| --- | ---: | ---: |
| Open catalog | 500 | — |
| Choose template | 350 | 70% |
| Submit request | 280 | 80% |
| Repository created | 260 | 92.9% |
| Catalog valid | 230 | 88.5% |
| First deployment Ready | 180 | 78.3% |

The completion rate to first deployment is 180/500 = 36% if the denominator is catalog entrants; however, if journey start is defined at request submission, the completion rate is 180/280 = 64.3%. Both can be useful, but they must be named accurately.

### 12.2. Denominator by Journey Start

Do not put page views into the denominator of a journey that starts when a request is submitted. If the funnel starts from discovery, it is discovery-to-completion conversion; if it starts from submission, it is request-to-completion.

### 12.3. Branches and Optional Steps

Some services do not need a database; some deployments do not need production approval. Funnels must support branches/conditional steps and not mark inapplicable steps as failures.

### 12.4. Abandonment and Timeouts

A journey not completed within 24 hours might still be awaiting approval; do not label it abandoned too early. Set timeouts by workflow:
- UI form abandoned: can be short.
- Resource provisioning: per operation SLO.
- Production approval: per change workflow.
- Multi-step onboarding: across multiple days/weeks.

### 12.5. Conversion Does Not Explain Cause

A funnel tells where users drop off, not why. Combine it with error reasons, support tickets, interviews, and qualitative feedback.

## 13. Measuring Task Success, Failure, Blocked, and Recovery

A journey is not merely success/fail.

| Outcome | Meaning | Related metric |
| --- | --- | --- |
| Completed | Reached end condition | Completion rate |
| Failed | Backend confirmed operation failure | Failure rate |
| Blocked | Policy/approval/quota prevents progress | Blocked rate |
| Abandoned | Did not continue within timeout | Abandonment rate |
| Cancelled | User/system cancelled per contract | Cancellation rate |
| Pending | Waiting on async operation/approval | Pending age |
| Retried | Had retry attempts | Retry rate |
| Recovered | Completed after an error | Recovery rate |
| Unknown | Outcome cannot be verified | Unknown/stale rate |
| Not applicable | Step does not apply to the journey | Do not count as fail |

### 13.1. Blocked Is Not Always a Product Bug

A policy blocking a deployment due to missing approval may be the intended behavior. However, if developers do not know who approves or what evidence is needed, there is a UX issue. Measure blocked reasons and time-to-resolution.

### 13.2. Retries Can Hide Friction

If 90% of journeys eventually succeed but each requires 5 retries, the completion rate looks good while the experience is poor. Track retries per journey, time lost, and manual interventions.

### 13.3. Manual Assistance Rate

\[
\text{Manual assistance rate} =
\frac{\text{Journeys requiring human intervention}}
{\text{Eligible started journeys}} \times 100\%
\]

Human intervention can be a ticket, chat/incident, operator performing actions on the user's behalf, or out-of-band admin approval. Distinguish designed approvals from manual workarounds outside the golden path.

### 13.4. Self-Service Success

A journey should only count as self-service when the user or authorized automation completes it via the platform contract, not when a platform operator silently performs the main part and the user just receives the outcome.

## 14. Event Taxonomy: Instrumenting Journeys with Intent

Event tracking needs to reflect domain actions and lifecycle transitions, not every click.

### 14.1. Suggested Event Groups

| Domain | Event examples |
| --- | --- |
| Identity/onboarding | user.eligible, team.onboarded, access.granted |
| Catalog | catalog.search, component.viewed, owner.confirmed |
| Template | template.selected, template.validation.failed, service.create.requested, service.create.completed |
| Provisioning | resource.requested, resource.policy.denied, resource.provision.started, resource.provision.ready |
| Delivery | deployment.requested, deployment.approval.pending, deployment.sync.completed, deployment.rollout.ready |
| Health/operations | application.health.degraded, rollback.requested, rollback.recovered |
| Support | support.request.created, manual.assistance.started, manual.assistance.completed |
| Feedback | journey.feedback.submitted, developer.satisfaction.recorded |

### 14.2. Domain Events vs. UI Events

- **button.clicked** is interaction telemetry.
- **service.create.requested** is intent.
- **service.create.completed** is a domain outcome.
- **resource.provision.ready** is a backend-confirmed state transition.

Use UI events to find usability issues; use domain events to calculate adoption/completion.

### 14.3. Event Naming

Choose a stable convention: domain.object.action or domain.action. Record the schema version. Do not rename events when UI labels or release copy change.

### 14.4. Event Sources

Each event needs a source system:
- Portal frontend.
- IDP backend.
- Catalog service.
- Template engine.
- Provisioning controller.
- CI/CD/GitOps adapter.
- Runtime/monitoring.
- Support system.

Critical completion events should be emitted from an authoritative backend/authority, not solely from a browser callback.

## 15. Event Schema: Sufficient Detail Without Over-Collection

An illustrative event envelope:

~~~json
{
  "eventId": "evt-01JEXAMPLE0001",
  "eventName": "deployment.journey.completed",
  "schemaVersion": 2,
  "occurredAt": "2026-12-01T09:30:00Z",
  "ingestedAt": "2026-12-01T09:30:02Z",
  "source": "idp-deployment-adapter",
  "actor": {
    "principalType": "human",
    "pseudonymousId": "usr_8f12"
  },
  "beneficiary": {
    "teamId": "team_rentals"
  },
  "context": {
    "componentId": "cmp_booking_api",
    "environmentClass": "staging",
    "capability": "golden-path-deploy",
    "journeyId": "jny_42",
    "operationId": "op_981",
    "platformVersion": "2026.12"
  },
  "outcome": {
    "status": "completed",
    "reasonCode": null,
    "durationMs": 182000
  }
}
~~~

This is an example schema. Avoid sending source code, raw request payloads, secrets, customer data, or full personal identities into analytics events.

### 15.1. Core Fields

- Unique event ID.
- Event name/schema version.
- OccurredAt and ingestedAt.
- Source/system.
- Actor type and pseudonymous identifier if needed for retention.
- Beneficiary/team context.
- Component/capability/environment class.
- Journey/operation correlation.
- Outcome/reason code.
- Duration or necessary timestamps.
- Experiment/platform/template version when applicable.

### 15.2. Do Not Store Every Field on Every Event

Only send data needed for the metric/use case. A catalog.search event may not need component owner; a deployment.journey.completed event needs journey/operation/revision references to verify results.

### 15.3. Schema Evolution

When adding/changing fields:
- Bump schema version per contract.
- Maintain backward compatibility within the supported window.
- Document nullable/optional semantics.
- Do not change the meaning of existing fields.
- Test consumers and metric definitions.
- Have a migration/backfill strategy if needed.

## 16. Identity, Attribution, and Preventing Miscounts

### 16.1. Pseudonymous Identity

Analytics can use a stable pseudonymous user ID to measure cohorts/retention without displaying personal names. Mapping back to real identity should remain in a separately privileged identity system, not exposed on general dashboards.

### 16.2. Actor and Team Attribution

A developer may work across multiple teams. Events should include the component/journey team context rather than inferring the team solely from the user's current profile during historical analysis.

### 16.3. Bots and Service Accounts

Classify principals:
- Human developer.
- Human operator.
- Service account.
- CI/CD automation.
- Platform controller.
- External integration.

Developer adoption reports should exclude machine identities or display automation adoption separately.

### 16.4. Deduplication

Webhooks/events can be delivered more than once. Use event ID/idempotency/correlation to avoid double counting. If a journey has 3 retries, it is still one journey with multiple attempts.

### 16.5. Identity Lifecycle

Users may change emails, teams, employment status, or identity providers. Use a stable internal subject ID/pseudonymous ID and effective-dated mappings. Do not merge two identities solely because emails match without an authoritative source.

## 17. Journey Model and State Transitions

Each journey should have a state machine and a completion contract.

~~~mermaid
stateDiagram-v2
    [*] --> Started
    Started --> InProgress
    InProgress --> Blocked: Policy/approval/quota
    Blocked --> InProgress: Requirement resolved
    InProgress --> Completed: Completion criteria met
    InProgress --> Failed: Terminal operation failure
    InProgress --> Cancelled: Explicit cancellation
    InProgress --> Abandoned: Timeout and no continuation
    InProgress --> Unknown: Source unavailable
    Unknown --> InProgress: Reconciled
    Unknown --> Completed: Authoritative completion confirmed
    Unknown --> Failed: Authoritative failure confirmed
    Completed --> [*]
    Failed --> [*]
    Cancelled --> [*]
    Abandoned --> [*]
~~~

### 17.1. Started Event

Journey start must be emitted once per idempotency key or canonical journey ID. Page reloads or browser request retries should not create a new journey if it is the same request.

### 17.2. Completion Event

Completion is emitted when the backend confirms all required conditions. Examples:
- Service create: repo created + catalog record valid.
- Provision: resource Ready + access/connection check.
- Deploy: target digest/config observed + rollout/health contract met.

### 17.3. Pending and Blocked

Approval pending can last according to the process; do not automatically count abandonment after one hour. Record blocked reason, owner, and time-to-unblock.

### 17.4. Reconciliation and Late Events

A completion event may arrive after a timeout event due to queue delay. Use state transition guards, occurredAt/ingestedAt, and authoritative queries to fix projections. Do not let late events put a journey into an invalid terminal state.

## 18. Journey Completion Rate: Formulas and Examples

A basic formula:

\[
\text{Completion rate} =
\frac{\text{Unique eligible journeys completed within window}}
{\text{Unique eligible journeys started}}
\times 100\%
\]

Disclose:
- Journey start definition.
- Required completion criteria.
- Observation window.
- Exclusions.
- Treatment of pending/unknown/cancelled.
- Unit of count (journey, not event).
- Attribution rule.

### 18.1. Example

In a month there are 200 service-create journeys:
- 150 completed.
- 20 policy blocked and unresolved.
- 10 failed due to backend.
- 8 cancelled by user.
- 7 pending within window.
- 5 unknown due to lost events.

If calculating only completed / started, completion = 75%. However, break down:
- Backend failure = 5%.
- Policy blocked = 10%.
- User cancelled = 4%.
- Pending = 3.5%.
- Unknown = 2.5%.

Do not drop blocked/pending/unknown from the denominator just to make the rate look prettier. You can additionally report **resolved completion rate** for cohorts with a complete observation window, while keeping the raw breakdown.

### 18.2. Windows Affect Results

If provisioning typically takes 40 minutes, a 15-minute window will mark normal journeys as failed. If approval has a 2-day SLA, a 1-hour window is inappropriate. Choose windows per workflow SLO.

### 18.3. Completion Time

Measure median and p75/p90, not only average. Averages can be skewed by a few very long journeys. Separate:
- Active processing time.
- Queue/wait time.
- Human approval wait.
- External dependency wait.
- User think time if measurable without violating privacy.

### 18.4. Completed-Only Time-to-Completion Has Bias

If you measure only completed journeys, long-stuck journeys disappear from the metric. Report pending age/abandonment/failure alongside, and use survival/time-to-event analysis where appropriate.

## 19. Retention Matrix and Opportunity-Aware Retention

A cohort retention matrix can be useful for frequently used capabilities. However, an IDP needs adjustments for workflows that do not occur weekly.

### 19.1. Opportunity-Based Retention

Define an opportunity, for example:
- Team has a new service to create.
- Service needs a new resource.
- There is an eligible release to deploy.
- There is an incident requiring rollback.
- Component needs an owner/health metadata review.

Then measure **platform usage among eligible opportunities**:

\[
\text{Opportunity adoption} =
\frac{\text{Eligible opportunities completed through IDP}}
{\text{Eligible opportunities observed}} \times 100\%
\]

The denominator should come from an independent/authoritative source if possible. If counting only opportunities recorded by the IDP, workflows bypassing the platform disappear from the denominator.

### 19.2. Repeat Usage by Capability

A team might be retained on the service catalog while no longer using templates; they might use the deployment golden path regularly without needing provisioning. Calculate retention separately by capability, then build an aggregate view if needed.

### 19.3. Dormancy Differs from Churn

- **Dormant:** has not used in the window, still eligible.
- **Churned:** left the platform or switched to another workflow based on evidence.
- **No opportunity:** no relevant task arose.
- **Unknown:** missing telemetry/identity mapping.

Do not label a dormant team as churned without knowing their needs.

## 20. Segmentation: Seeing Which Groups Benefit and Which Are Stuck

Useful dimensions:

| Dimension | Question |
| --- | --- |
| Team/business unit | Which teams have low/high adoption? |
| Persona | Do developers, service owners, operators, and approvers have different journeys? |
| Service class | Do API, worker, batch, and stateful services differ in completion? |
| Capability | Which of templates, provisioning, deploy, rollback, or catalog has friction? |
| Template/version | Which version has better activation and completion? |
| Platform version | Which IDP release improved task success? |
| Maturity | Newly onboarded teams vs. mature teams |
| Environment | Development, staging, production |
| Risk class | How do policy/approvals affect journeys? |
| Region/tenant | Are there infrastructure/permission/latency differences? |
| Journey outcome | Completed, blocked, failed, pending, abandoned, unknown |

### 20.1. Avoid Individual Leaderboards

Adoption dashboards should support product improvement, not create developer leaderboards. Aggregate at the team/capability level; individual data should only be used for task support with proper authorization and clear purpose.

### 20.2. Team Size Matters

A 3-person team and an 80-person team should not be compared by absolute event counts. Use rates/eligible opportunities while displaying sample sizes.

### 20.3. Simpson's Paradox

An overall rate can increase even if every subgroup declines when team proportions shift. Always inspect breakdowns and cohorts, not just the organization-wide total.

### 20.4. Small Samples

For teams with few journeys, a single failure can swing completion rates sharply. Display confidence/volume and avoid drawing strong conclusions from tiny samples.

## 21. Metric Tree: From Product Goals to Actionable Metrics

A reference metric tree:

~~~mermaid
flowchart TD
    NORTH["Developer work completed safely through IDP"]
    NORTH --> ADOPT["Adoption"]
    NORTH --> RETAIN["Retention / repeat use"]
    NORTH --> COMPLETE["Journey completion"]
    NORTH --> TIME["Time to value"]
    NORTH --> QUALITY["Quality and guardrails"]
    ADOPT --> A1["Eligible developers/teams using capability"]
    ADOPT --> A2["Service coverage / golden-path share"]
    RETAIN --> R1["Cohort retention"]
    RETAIN --> R2["Opportunity adoption"]
    COMPLETE --> C1["Task success / funnel conversion"]
    COMPLETE --> C2["Blocked, failed, abandoned, unknown"]
    TIME --> T1["Onboarding-to-first-value"]
    TIME --> T2["Journey p50/p90 duration"]
    QUALITY --> Q1["Manual assistance / retries"]
    QUALITY --> Q2["Policy violations / false success"]
    QUALITY --> Q3["Runtime health / recovery"]
~~~

### 21.1. A North Star Is Not a Single Number for Every Decision

A North Star could be **the share of eligible developer journeys completed via the golden path with guardrails satisfied**. However, component metrics are still needed to drive improvements. A single aggregate number does not replace deep-dive dashboards.

### 21.2. Guardrail Metrics

As adoption/completion rises, monitor:
- Policy bypasses/violations.
- Production incidents.
- False Ready/false success.
- Rollback/forward-fix rate.
- Security findings.
- Manual interventions.
- Developer satisfaction.

Increasing completion by removing gates is not a product improvement.

### 21.3. Metric Owner

Each metric needs an owner responsible for:
- Definition.
- Source data.
- Quality checks.
- Dashboard.
- Review cadence.
- Thresholds/actions.
- Change log.

## 22. Event Instrumentation in IDP Architecture

A reference telemetry pipeline:

~~~mermaid
flowchart LR
    PORTAL["Portal interactions"] --> COLLECT["Event collector"]
    IDP["IDP backend domain events"] --> COLLECT
    CATALOG["Catalog/template services"] --> COLLECT
    PROV["Provisioning controllers"] --> COLLECT
    CD["CI/CD/GitOps adapters"] --> COLLECT
    SUPPORT["Support/workflow systems"] --> COLLECT
    COLLECT --> VALIDATE["Schema validation + privacy filter"]
    VALIDATE --> BUS["Event bus"]
    BUS --> WAREHOUSE["Analytics warehouse"]
    WAREHOUSE --> MODEL["Metric models / cohorts / funnels"]
    MODEL --> DASH["Dashboards / alerts"]
    MODEL --> RESEARCH["Product research / experiments"]
~~~

### 22.1. Prioritize Domain Sources

Completion, resource Ready, and deployment Ready should come from domain backend/runtime authorities. Frontend events are useful for:
- Form interactions.
- Privacy-filtered search terms.
- Validation feedback.
- Help-link usage.
- Navigation friction.

Do not use browser events to confirm a resource was provisioned or a deployment succeeded.

### 22.2. Correlation

Carry `journeyId` across operations. You can have:
- `requestId` for API calls.
- `operationId` for backend tasks.
- `deploymentId` for resources.
- `journeyId` for parent workflows.
- `traceId` for distributed traces.

Do not use trace ID as journey ID if a trace only covers a single request.

### 22.3. Event Loss and Reconciliation

You cannot assume every event is delivered exactly once. Use outbox/transactional event patterns where appropriate, idempotent consumers, and periodic reconciliation from domain records. If a completion event is missing, query the authoritative source before marking the journey failed.

## 23. Data Quality: Metrics Are Only as Trustworthy as Events

Basic checks:

- Schema validation and version compatibility.
- Required fields/null semantics.
- Event ID uniqueness.
- Timestamp validity/timezone.
- Duplicate and late events.
- Journey state transition validity.
- Identity/team mapping coverage.
- Bot/service-account classification.
- Eligible population snapshots.
- Missing source/operation references.
- Reconciliation counts against backend records.
- Metric model tests and backfill controls.

### 23.1. Freshness

Dashboards must show up to what point data is current. Event ingestion lag can make same-day completion rates look artificially low. Do not compare today's numbers with last month's if the window is incomplete and data has not stabilized.

### 23.2. Completeness

Reconcile the count of provisioned services in the backend against `resource.provision.ready` in the warehouse. If there is a large discrepancy, adoption metrics are unreliable.

### 23.3. Duplicates

A webhook retry must not double adoption. Deduplicate by event ID; journey completion is recorded only once per the state machine/canonical journey.

### 23.4. Late and Out-of-Order

An operation may be Completed in the backend while the event arrives after timeout. Use authoritative sources, occurrence time, and ingestion time. Do not conclude abandonment before the reconciliation window closes.

### 23.5. Backfill and Metric Versioning

When fixing metric logic, version it and backfill per policy. Do not silently alter dashboard history; readers need to know why last month's numbers changed.

## 24. Privacy and Ethical Analytics for Developer Platforms

Internal product measurement still requires respecting privacy. Developer behavioral data can be misused for individual productivity surveillance without governance.

### 24.1. Data Minimization

Collect only what is needed to answer product questions:
- Event name, outcome, capability.
- Pseudonymous actor ID when needed for retention.
- Team/service context.
- Duration/reason code.
- Platform/template version.

Avoid:
- Source code contents.
- Raw command output.
- Secrets/tokens.
- Customer/production payloads.
- Keystrokes or screen recordings.
- Unnecessary chat/terminal contents.
- Exact location or unrelated personal data.

### 24.2. Purpose Limitation

State clearly that analytics are used to improve the IDP, identify friction, and maintain reliability. Do not repurpose them for individual performance reviews or developer rankings without proper governance, notice, and authority.

### 24.3. Pseudonymization and Access

Use stable pseudonymous IDs; keep real identity mappings in an identity system with restricted access. Dashboards default to aggregating over sufficiently large groups. Access to raw events requires purpose and auditing.

### 24.4. Retention Policy

Define retention periods for:
- Raw events.
- Aggregated metrics.
- Pseudonymous identity mappings.
- Support correlation.
- Security/audit events.

Different data classes have different retention requirements; do not retain raw behavioral data indefinitely.

### 24.5. Small Group Disclosure

If a team has only 2 people, individual metrics can be inferred. Apply minimum cohort size, suppression, or aggregation. Do not display individual details on organization-wide dashboards.

## 25. Qualitative Feedback: Why Did Users Not Complete?

Quantitative funnels only tell where users drop off. Combine with:
- Short in-product feedback after a journey.
- Developer interviews.
- Usability sessions.
- Support ticket themes.
- Office hours/platform community.
- Incident retrospectives.
- Appropriately processed/redacted open-text comments.

### 25.1. Good Feedback Questions

After completion:
- "Which step took the most time?"
- "Did you have to ask someone else for help?"
- "Did you understand the current status and next step?"

After failure/being blocked:
- "Was the reason for being blocked clear?"
- "Did you know who could help?"
- "What did you try in order to proceed?"

Avoid leading questions like "How much do you love this great new portal?".

### 25.2. Feedback Sampling

Do not prompt after every event; sample by journey outcome and rate-limit prompts. Asking only users who succeeded misses those experiencing severe friction.

### 25.3. Combining Evidence

A funnel drop at the approval step could be due to:
- Not knowing the approver.
- Long approval SLA.
- Missing evidence required by policy.
- Slow backend approval API.
- User not actually needing production.

Interviews, reason codes, and operation timestamps help distinguish these causes.

## 26. Dashboards for Adoption, Retention, and Journey Completion

A product-level dashboard can include these sections:

### 26.1. Adoption Overview

- Eligible developers/teams.
- Active adopters by qualifying events.
- Adoption rate by capability.
- Service coverage and golden-path share.
- New activation and time-to-first-value.
- Population exclusions/eligibility changes.

### 26.2. Retention/Cohort

- Cohorts by first-value date.
- Weekly/monthly retention.
- Repeat-use rate.
- Opportunity adoption.
- Dormant/no-opportunity/access-removed breakdown.
- Cohort sample size and observation completeness.

### 26.3. Journey Funnel

- Started/completed/blocked/failed/pending/abandoned/unknown.
- Step-by-step conversion.
- p50/p90 duration.
- Retries/manual assistance.
- Top reason codes and support routes.
- Branch/optional step handling.

### 26.4. Guardrails and DX

- Policy violations/bypasses.
- Runtime health and deployment success.
- False success/unknown/stale.
- Support tickets per 100 journeys.
- Developer satisfaction.
- Data freshness/completeness.

### 26.5. Example Dashboard Summary

| Metric | Current period | Previous period | Interpretation |
| --- | ---: | ---: | --- |
| Eligible teams | 40 | 38 | Population grew |
| Teams with qualifying use | 28 | 23 | 5 new teams adopted |
| Team adoption | 70% | 60.5% | Up 9.5 percentage points |
| Service-create completion | 64% | 61% | Slight improvement |
| Provisioning p90 | 18 min | 24 min | Backend wait decreased |
| Production deploy journeys completed | 82% | 85% | Decreased; analyze policy/approval |
| Manual assistance rate | 22% | 27% | Fewer manual requests |
| Repeat use within 60 days | 58% | 55% | Slight increase |
| Stale/unknown status | 3.2% | 1.8% | Increased; data quality concern |

Illustrative numbers. Do not interpret a single metric in isolation as causal proof.

## 27. Setting Targets and Thresholds Without Creating Perverse Incentives

### 27.1. Targets by Maturity

A new platform may prioritize activation and first-journey success. A mature platform may focus on opportunity adoption, service coverage, self-service share, and reducing manual interventions.

### 27.2. Targets by Capability

Template creation, production deployment, and rollback have different frequencies and risks. Do not apply the same adoption or retention target to all of them.

### 27.3. Avoid Vanity Metrics

- Increasing logins.
- Increasing page views.
- More templates created that nobody uses.
- More service catalog records with stale ownership.
- More deploy clicks even when operations fail.
- Longer session durations.

These metrics can be useful for diagnostics, not as final outcomes.

### 27.4. Avoid Gaming

If you set a KPI like "100% of teams use templates," teams may create dummy services or select a template and abandon it. Set targets on **completed useful journeys** and quality guardrails, with audits/validation.

### 27.5. Establish a Baseline Before Setting Targets

Measure a baseline, verify data quality, segment by maturity, and choose an adequate timeframe. Do not set a 20% growth target while denominators or event definitions are still changing.

## 28. Experimentation: Testing Whether UX Changes Improve Outcomes

Possible experiments:
- Simplify template selection.
- Improve error messages.
- Add preview/diff before provisioning.
- Display the approver owner.
- Provide a progress timeline.
- Suggest next actions by reason code.
- Pre-fill metadata from the catalog.
- Streamline forms while preserving guardrails.

### 28.1. Clear Hypothesis

"Displaying the owner and next action immediately when a request is blocked will increase the share of blocked journeys resolved within 1 day and reduce support tickets."

### 28.2. Primary and Guardrail Metrics

Primary:
- Blocked-to-resolved conversion.
- Time-to-unblock.

Guardrails:
- Policy bypasses.
- Incorrect approvals.
- Production incident rate.
- Privacy exposure.
- User confusion/negative feedback.

### 28.3. Experiment Unit

Randomize by team or cohort if members of the same team share workflows. Randomizing per user can cause contamination when teammates help one another. For platform changes affecting everyone, use staged rollouts/time-based comparisons.

### 28.4. Do Not Infer Causality from Simple Before/After

Seasonality, team onboarding, release freezes, outages, or policy changes can confound results. Use a control group or appropriate cohort analysis where feasible; document limitations.

### 28.5. Sample Size and Significance

An IDP may have low journey volume. Do not force A/B tests for every change; usability tests/interviews can be more appropriate. When running statistical tests, report sample size, confidence intervals, and practical significance.

## 29. Attribution: What Value Did the Platform Create?

A team may complete deployments faster after onboarding to the IDP, yet other factors may contribute:
- CI runners were upgraded.
- Service architecture was simplified.
- A senior engineer joined the team.
- Change approval policy changed.
- Cloud region performance improved.
- Release frequency changed.

Do not attribute all improvements to the portal just because they happened after launch.

### 29.1. Controlled Before/After

Compare onboarded groups with similar non-onboarded groups where available. Adjust for service class, maturity, criticality, and workload.

### 29.2. Contribution vs. Causation

You can state that the IDP **contributed** to reducing provisioning wait if event data shows operations were self-served; however, claiming the IDP caused the entire lead-time reduction requires a stronger causal evaluation design.

### 29.3. Qualitative Triangulation

Combine metrics, interviews, and ticket analysis. If completion rises while developer satisfaction drops, investigate friction masked by automation or poor output quality.

## 30. Governance of Metric Definitions

A metric registry should store:

~~~yaml
apiVersion: analytics.idp.example/v1
kind: MetricDefinition
metadata:
  id: team-adoption-rate
spec:
  description: "Share of eligible teams with at least one qualifying journey in the period."
  entity: team
  numerator:
    event: journey.completed
    uniqueBy: beneficiary.teamId
    qualifyingCapabilities:
      - service-create
      - resource-provision
      - golden-path-deploy
  denominator:
    source: team-eligibility-snapshot
    filter: eligible == true
  window: calendar-month
  exclusions:
    - bot-only activity
    - team not onboarded
  owner: team-platform-product
  version: 2
  privacyClass: aggregated-internal
~~~

This is an illustrative schema. Each metric needs:
- Name/description.
- Formula.
- Grain/entity.
- Numerator/denominator.
- Events/sources.
- Window/cohort.
- Exclusions.
- Owner.
- Version/effective date.
- Data quality checks.
- Privacy classification.
- Dashboards/decisions it supports.

### 30.1. Metric Versioning

If the qualifying event changes from "request submitted" to "journey completed," old and new metrics cannot be directly compared without backfilling. Create a new version or clearly note a break in series.

### 30.2. Ownership

The product/platform team owns metric meaning; the data/analytics team may own model pipelines; domain owners confirm event semantics. Do not let dashboard authors change formulas unilaterally without review.

### 30.3. Data Contracts

Event producers and analytics consumers need contracts: field meanings, schema compatibility, latency, retention, and quality SLAs. When a producer changes state names, consumers must be notified.

## 31. Common Failure Modes and Mitigations

| Failure mode | Impact | Mitigation |
| --- | --- | --- |
| Logins counted as adoption | Inflated usage | Qualifying domain events |
| Denominator misses eligible population | Inaccurate rate | Eligibility snapshots/sources |
| Different team sizes | Skewed comparisons | Rates + volumes + segmentation |
| Bots counted as developers | Fake adoption | Principal classification |
| Duplicate events | Double counting | Event IDs/deduplication |
| Completion from frontend only | False success | Authoritative backend events |
| Journey ID lost | Cannot stitch funnel | Correlation contract |
| Pending marked abandoned early | Artificially low completion | Workflow-specific timeouts |
| Unknown marked as failed | Misplaced blame | Separate unknown/stale |
| Manual workarounds unrecorded | Fake self-service adoption | Capture intervention events |
| Cohort lacks observation time | Artificially low retention | Censor/mark incomplete cohorts |
| No opportunity counted as churn | Inaccurate retention | Opportunity-aware model |
| Identity/team mapping changes | History shifts | Effective-dated mappings |
| Single metric merges all capabilities | Cannot pinpoint where to improve | Capability-specific metrics |
| Small team identifiable | Privacy risk | Minimum group size |
| Low dashboard freshness | Bad decisions | Freshness/completeness indicators |
| Metric formula changed silently | Loss of comparability | Metric versioning |
| A/B contamination | Invalid conclusions | Team-level randomization |
| Before/after claims causation | Overclaiming impact | Controls/cohorts/triangulation |
| Completion increases by removing gates | Higher risk | Guardrail metrics |
| Only surveying successful users | Misses pain points | Sample failed/blocked journeys |
| Session time optimized | Worse UX | Task success/time-to-value |
| Catalog record counted as managed | False coverage | Operationalized criteria |

## 32. Lab Exercise: Building a Metric Framework for an IDP

**Context:** Rental App's IDP serves 40 teams, 500 developers, and 180 service components. Capabilities include service catalog, templates, resource provisioning, deployment, and rollback. Some teams are newly onboarded, some maintain stable services with few changes, and others run multiple production releases weekly.

During the past month:
- 320 developers logged in.
- 220 developers opened the catalog.
- 90 developers were the actor in at least one qualifying journey.
- 28/40 teams had qualifying use.
- 160 services are registered in the catalog; 110 services have valid ownership, deployment bindings, and health profiles.
- 200 service-create journeys started, 150 completed.
- 120 resource-provision journeys started, 96 resources usable.
- 100 deployment journeys started, 82 met rollout/health criteria.
- 35 journeys required manual assistance.
- 12 teams had no opportunity to create a service or provision a resource during the period.

### 32.1. Task A — Define Adoption

1. Calculate developer adoption based on qualifying journeys.
2. Calculate team adoption.
3. Calculate operationalized service coverage.
4. Explain why 320 logins is not the adoption rate.
5. Determine the eligible population for production deployment adoption.
6. Classify machine accounts and operator-assisted activity.

### 32.2. Task B — Journey Completion

1. Calculate service-create completion rate.
2. Calculate resource provisioning completion rate.
3. Calculate deployment journey completion rate.
4. Calculate manual assistance rate over total started journeys (assuming 35 unique journeys).
5. Propose separate timeouts for create/provision/deploy.
6. Distinguish blocked, pending, failed, and unknown.

### 32.3. Task C — Retention/Cohort

1. Define first-value events for developers and teams.
2. Choose a cohort window for onboarding.
3. Design weekly/monthly retention for the deployment capability.
4. Propose opportunity-based retention for service creation.
5. Classify the 12 teams with no opportunity.
6. Identify privacy risks when dashboards show small teams.

### 32.4. Task D — Instrumentation and Governance

1. Design an event schema with actor, beneficiary, journeyId, operationId, and outcome.
2. Identify which events must be emitted from the backend.
3. Define a metric registry entry for team adoption.
4. Design deduplication and late-event reconciliation.
5. Select 5 dashboard metrics and 3 guardrails.
6. Write a hypothesis for a UX change that reduces manual assistance.

### 32.5. Reference Solutions

- Developer adoption = 90/500 = **18%** if all 500 developers were eligible for qualifying capabilities in the period; otherwise, capability-specific eligibility denominators are required.
- Team adoption = 28/40 = **70%**, assuming all 40 teams are eligible.
- Operationalized service coverage = 110/160 = **68.75%** if all 160 services belong to the managed population.
- Service-create completion = 150/200 = **75%**.
- Resource provisioning usable completion = 96/120 = **80%**.
- Deployment completion = 82/100 = **82%**.
- Manual assistance rate = 35/420 = **8.33%** if the three journey groups are unique and non-overlapping; if they overlap, deduplicate by journey ID before computing.
- The 12 teams with no opportunity should not default to churn; separate no-opportunity.
- Logins/catalog views measure reach/discovery; qualifying completions measure adoption.
- Retention requires cohorts by first value and opportunity windows; do not force service creation into DAU/MAU.

## 33. Self-Check Questions

**Question 1.** Is logging into the portal enough to count as adoption?  
**Answer:** No. A valuable qualifying action is required.

**Question 2.** Why is an eligible population needed?  
**Answer:** So the denominator includes only users/teams with the need and permission to use the capability.

**Question 3.** Is a developer who successfully created a service once already retained?  
**Answer:** Cannot conclude yet. That may be activation; retention requires returning when relevant opportunities arise.

**Question 4.** Should DAU be the primary KPI for provisioning?  
**Answer:** Not necessarily; provisioning is low-frequency and needs opportunity-based measurement.

**Question 5.** Does having one champion in a team using the portal mean the whole team has adopted?  
**Answer:** No. Team-level workflow/service coverage is needed.

**Question 6.** Should bot/service accounts be counted in developer adoption?  
**Answer:** No; report automation adoption separately.

**Question 7.** Where should the funnel completion denominator start?  
**Answer:** According to the journey start definition; a discovery funnel differs from a request-to-completion funnel.

**Question 8.** Is policy blocked a backend failure?  
**Answer:** No. Blocked is a distinct outcome; measure time-to-unblock and clarity.

**Question 9.** Should Unknown be counted as Failed?  
**Answer:** No. Reconcile it or report it separately.

**Question 10.** Do retries increase the journey count?  
**Answer:** No. One journey can have multiple attempts.

**Question 11.** Why are both actor and beneficiary needed?  
**Answer:** To know who performed the action and which team/service received the value.

**Question 12.** Has a team that created no services in a month churned?  
**Answer:** Not necessarily; an opportunity may simply not have arisen.

**Question 13.** How should a new cohort missing Week 4 in a retention matrix be handled?  
**Answer:** Mark it incomplete/censored, and do not compare it as a fully matured cohort.

**Question 14.** Can a frontend click event confirm a deployment is Ready?  
**Answer:** No. Backend/CD/runtime authority is required.

**Question 15.** Why are event ID and journey ID needed?  
**Answer:** Event ID prevents duplicates; journey ID links steps across a workflow.

**Question 16.** Is increasing session duration always good?  
**Answer:** No. Users might be stuck.

**Question 17.** Can small teams be identifiable on dashboards?  
**Answer:** Yes. Minimum group size/aggregation is required.

**Question 18.** Does rising adoption after launch prove the IDP caused improvements?  
**Answer:** No. Other factors must be controlled for and triangulated.

**Question 19.** Is rising completion achieved by removing production approvals a success?  
**Answer:** No if guardrails are violated; safety metrics must be tracked.

**Question 20.** Do metric definitions need versioning?  
**Answer:** Yes. Changing events/denominators/formulas affects historical comparability.

## 34. Checklist for Measuring Adoption, Retention, and Journey Completion

- [ ] Adoption, reach, activation, active use, retention, and completion are defined separately.
- [ ] Eligible population and exclusions have a source, owner, and effective dates.
- [ ] Metric grain is clear: developer, team, service, journey, or operation.
- [ ] Actor, requester, beneficiary, and executor are distinguished.
- [ ] Bot/service accounts are not counted as developers.
- [ ] Qualifying use is based on domain outcomes, not just logins/page views.
- [ ] Activation has a first-value event and observation window.
- [ ] Retention has a published cohort/window/definition.
- [ ] Opportunity-aware retention fits low-frequency tasks.
- [ ] No-opportunity/access-removed/dormant/churned are classified.
- [ ] Journeys have start, required steps, completion, timeouts, and terminal states.
- [ ] Funnel denominator matches the journey start definition.
- [ ] Completed/blocked/failed/pending/cancelled/abandoned/unknown are separated.
- [ ] Retries and manual assistance are measured.
- [ ] Completion events come from backend/domain authorities.
- [ ] Event schema includes ID, schema version, source, timestamps, actor/beneficiary, journey/operation.
- [ ] Correlation/deduplication and late-event reconciliation are implemented.
- [ ] Data freshness/completeness and identity mappings are checked.
- [ ] Cohort segmentation includes sample size and observation completeness.
- [ ] Dashboards do not rank individuals or expose small groups.
- [ ] Privacy purpose, minimization, access, and retention are defined.
- [ ] Metric definitions have an owner, version, and data contract.
- [ ] Qualitative feedback includes failed/blocked journeys.
- [ ] Experiments have hypotheses, primary metrics, and guardrails.
- [ ] Attribution does not infer causality from simple before/after data.
- [ ] Increasing adoption/completion is paired with quality/security/reliability guardrails.
- [ ] Metrics lead to action owners, review cadence, and product improvements.
- [ ] STEP 4/readback does not equate to deployed analytics or academic QA.

## 35. Summary

**Measuring usage rate, returning users, and journey completion** is about measuring whether the IDP helps developers get real work done. Adoption requires an eligible population denominator and qualifying use; activation identifies when first value is achieved; retention tracks whether cohorts keep returning when opportunities arise; journey completion measures end-to-end outcomes rather than click chains.

For metrics to be trustworthy, define grain, actor/beneficiary, event sources, journey IDs, outcomes, timeouts, and denominators. Domain events from catalog, provisioning, CI/CD, and runtime confirm outcomes; frontend interactions help locate friction. Unknown, pending, blocked, failed, and abandoned must be separated. Retention for low-frequency tasks must be calculated by opportunity rather than forcing every capability into DAU/MAU.

An IDP should not optimize logins or completion by dropping guardrails. Adoption, retention, and task success must be read alongside manual assistance, retries, time-to-value, SLOs, security, privacy, and developer satisfaction. Dashboards should help uncover **which steps cause friction, which groups have yet to receive value, and who can improve them**, rather than creating individual leaderboards.

When the service catalog defines population/ownership, templates and self-service APIs emit reliable domain events, journeys have clear completion contracts, analytics preserve data quality/privacy, and the platform periodically reviews metric definitions and improvement actions, **the Internal Developer Platform becomes an internal product capable of proving value through completed developer work**. Ultimately, what matters is not how long users stay on the portal, but whether they can self-serve the work they need, return when new needs arise, and complete it safely and easily.
