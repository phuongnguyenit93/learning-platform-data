# Tracking Remaining Manual Steps and Support Demand

A developer wants to create a new service from the golden path. They open the portal, pick a template, fill out the form, and submit the request. Afterward, they have to message a platform engineer for repository permissions, ask who owns database provisioning, wait for someone else to add a secret reference, manually fix the CI workflow, and open a ticket because they do not know where the deployment is blocked. Eventually the service runs, yet that journey was not self-service in the sense that the platform enabled the developer to complete the work independently.

A dashboard that merely logs "service creation succeeded" can miss most of the human effort behind the scenes. Conversely, counting every conversation a developer has with the platform team as a manual step can also exaggerate the problem: some decisions require expert review, policy approval, or intentional support. To improve an IDP, you need to know **which manual steps remain, who has to perform them, why they are needed, how much effort they take, and which support demands recur**.

This lesson focuses on **tracking remaining manual steps and support demand** in an Internal Developer Platform (IDP). Two related but distinct metric groups are involved:

- **Manual steps:** actions humans must perform during a journey to reach the outcome, including off-platform work, re-entering data, requesting permissions, running scripts, handoffs, or manual checks.
- **Support demand:** requests for help arising when developers cannot independently understand, complete, or troubleshoot a journey using existing self-service and documentation.

The goal is not to eliminate all human interaction. The goal is to clarify which work can be standardized or automated, which work requires expert judgment, and whether developers receive clear enough guidance to proceed.

An **Internal Developer Platform** is an internal product that helps developers create services, provision resources, and deploy through standardized paths. The **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module explores the service catalog, templates, self-service APIs, guardrails, platform operations, and measuring developer experience. This lesson belongs to the **Impact Measurement** chapter and guides building taxonomies, events, denominators, dashboards, and improvement loops for manual effort and support demand.

The events, formulas, schemas, data tables, and scenarios in this lesson are illustrative examples. They must be adapted to an organization's support workflows, identity, change governance, and telemetry systems.

> **Principle:** Count the actual human work required, not every click; distinguish mandatory human work from eliminable workarounds; measure counts, time, effort, and outcomes; and pair support demand with completion, quality, and guardrails so you never optimize by denying help or dropping controls.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish manual steps, human decisions, approvals, support interactions, and automated operations.
2. Build a taxonomy for manual work and support demand in an IDP.
3. Identify journey, stage, actor, beneficiary, and executor.
4. Define manual-step rate, assisted journey rate, support contact rate, and support resolution.
5. Choose denominators by eligible journeys, completed journeys, services, or opportunities.
6. Measure steps, time, effort, handoffs, rework, and repeat contacts.
7. Gather support signals from tickets, chat, office hours, escalations, and operator interventions.
8. Distinguish recorded support demand from unrecorded unmet demand.
9. Design event taxonomies, correlation IDs, and data models.
10. Analyze by capability, persona, team maturity, service class, and platform version.
11. Protect privacy and avoid using metrics to evaluate individual productivity.
12. Measure self-service success and deflection without incentivizing hiding tickets.
13. Establish dashboards, baselines, SLOs, and quality guardrails.
14. Prioritize improvements by effort, frequency, impact, and automation feasibility.
15. Evaluate changes via cohorts, experiments, and qualitative feedback.

## 2. What Are Manual Work and Support Demand?

### 2.1. Manual Steps

A manual step is an action requiring a human to move a journey toward its outcome. Examples:

- Submitting a ticket to obtain repository permissions.
- Asking a platform engineer to create a database instead of using the provisioning form.
- Copying information from the catalog into another system.
- Running a manual script to bootstrap CI.
- Searching for a secret owner and requesting a binding.
- Re-entering information that already exists in the service catalog.
- Sending evidence over chat for an approver to review.
- Asking an operator to fix configuration after a policy check fails.
- Running smoke tests manually because the platform lacks verification.

Not every user interaction is a manual step to eliminate. A developer selecting a template, reviewing a diff, or confirming a destructive action can be necessary product interaction. Measure **off-path work or extra human effort required to achieve the outcome**.

### 2.2. Support Demand

Support demand is the need for users to get help from another person or group to understand, execute, troubleshoot, or decide on a platform-related issue.

Common forms:
- Asking how to start or which template to choose.
- Requesting permissions or asking why access was denied.
- Asking about the status of a pending request.
- Asking for help fixing provisioning/CI/deployment errors.
- Asking who the owner or approver is.
- Asking someone to perform an action the portal/API does not yet support.
- Escalating an incident or requesting an exception.
- Requesting documentation, examples, or a new capability.

Support demand can be resolved via tickets, chat, office hours, incident bridges, pair-debugging, or direct messages. Counting only tickets misses a large share of informal support.

### 2.3. Human Decisions Do Not Equal Toil

A production approver reviewing risk evidence may be an intentional control. A security engineer evaluating an exception may be providing essential expert judgment. By contrast, an operator copy-pasting YAML for every request is typically repetitive work suited for automation.

### 2.4. Distinguishing Activity Types

| Activity | Example | How to evaluate |
| --- | --- | --- |
| User interaction | Choosing a template, filling a form | UX behavior; not automatically toil |
| Required human decision | Approving a production change | Governance work; measure wait/effort separately |
| Manual workaround | Running a script outside the portal | Toil/friction to investigate |
| Support contact | Asking how to fix a CI error | Support demand |
| Operator execution | Platform engineer creates resource on behalf of user | Assisted journey |
| Automated operation | Controller provisions resource | Automation; still monitor reliability |
| Verification | Service owner runs smoke test by hand | Manual verification if not yet automated |
| Incident response | On-call responder handles outage | Operational response; classify separately |

## 3. Why Counting Only Tickets Is Not Enough

Support happens across multiple channels:

~~~mermaid
flowchart TD
    DEV["Developer encounters friction"] --> PORTAL["Portal feedback / help"]
    DEV --> TICKET["Support ticket"]
    DEV --> CHAT["Chat / team channel"]
    DEV --> OFFICE["Office hours / pairing"]
    DEV --> INCIDENT["Incident / escalation"]
    PORTAL --> DEMAND["Support demand record"]
    TICKET --> DEMAND
    CHAT --> DEMAND
    OFFICE --> DEMAND
    INCIDENT --> DEMAND
    DEMAND --> TRIAGE["Classify reason and journey"]
    TRIAGE --> RESOLVE["Resolve / workaround / product fix"]
~~~

### 3.1. Ticket Volume Can Drop for Many Reasons

- The portal actually became easier to use.
- Developers ask in chat instead of opening tickets.
- Teams do not know the support channel.
- Tickets are auto-closed or routed to another backlog.
- Developers work around issues themselves without reporting.
- Demand gets funneled to a single platform champion.

Thus, declining ticket counts alone do not prove support demand fell.

### 3.2. Support Demand Can Grow as Platform Adoption Grows

As more teams onboard, absolute support contacts may increase even as support rate per journey declines. Always inspect both absolute volume and normalized rates.

### 3.3. A Contact Is Not a Case

One issue can generate multiple contacts: a ticket, chat follow-ups, office hours, and an escalation. Distinguish:
- **Contact:** a single instance of a user seeking help.
- **Case/issue:** a problem needing resolution.
- **Journey:** the work impacted by the problem.
- **Intervention:** a specific supporting action.
- **Resolution:** the outcome of fixing or guiding.

Do not sum all of them into a single issue count.

## 4. Taxonomy for Manual Steps

A useful taxonomy classifies by cause and type of work:

| Group | Example | Improvement opportunity |
| --- | --- | --- |
| Identity/access | Requesting group, role, repo permission | Role mapping, delegated access workflow |
| Discovery/navigation | Asking for template, owner, docs | Catalog metadata, search, guided paths |
| Data re-entry | Re-entering service/team/environment info | Reuse canonical metadata |
| Provisioning | Operator creates resource on user's behalf | Self-service API/controller |
| Configuration | Copy/paste YAML, env vars | Templates, validated forms, config generation |
| CI/CD | Editing pipelines, runners, secret refs | Golden pipelines, diagnostics |
| Policy/approval | Finding approver, gathering evidence | Policy explanation, routing, evidence automation |
| Integration | Creating DNS, network, IAM bindings manually | Orchestration/API integration |
| Verification | Running smoke tests by hand | Automated verification |
| Recovery | Operator fixing state or retrying | Idempotency, reconciliation, runbooks |
| Handoff | Passing work across teams | Ownership, status, workflow orchestration |
| Documentation | Asking because docs are missing or stale | Contextual docs, examples, feedback loops |

### 4.1. Classification by Replaceability

Tags can be added:
- **Automatable:** executable via API/controller per policy.
- **Guidable:** needs a human, but can be clarified with checklists/evidence.
- **Delegatable:** needs an authorized person, and can route to the right owner.
- **Irreducible decision:** requires expert judgment or independent approval.
- **Legacy workaround:** exists due to missing integrations or contracts.
- **Unknown:** insufficient data to classify.

### 4.2. Do Not Label It "Manual" Just Because a Human Clicked a Button

A human submitting a request is the actor, while the controller performs most of the work. Submitting is interaction; manual work consists of preparing files manually, requesting permissions out-of-band, or post-checks outside the workflow.

### 4.3. Taxonomies Must Be Stable

Define categories/subcategories and owners. When updating a taxonomy, version it and map old categories to new ones to preserve trends.

## 5. Defining Manual-Step Metrics

### 5.1. Manual Steps per Journey

Number of manual interventions required to complete a journey:

~~~text
Manual steps per journey =
  total qualifying manual interventions
  / unique eligible journeys
~~~

Report median, p90, and distribution; averages can be skewed by a few journeys with many steps.

### 5.2. Manual-Step Journey Rate

Percentage of journeys requiring at least one manual step beyond standard interaction:

~~~text
Manual-step journey rate =
  journeys with one or more qualifying manual steps
  / eligible started journeys
  * 100%
~~~

### 5.3. Manual Effort

Step counts do not show effort magnitude. Two journeys can each have one manual step where one takes 2 minutes and the other takes 3 hours across multiple specialists.

~~~text
Manual effort =
  sum of human active-work minutes across interventions
~~~

Effort can be reported by role/team and category, never used to evaluate individuals.

### 5.4. Handoff Count

Number of times a journey passes from one person/group to another to proceed. Excessive handoffs introduce queues and context loss.

### 5.5. Rework Rate

Share of interventions that must be redone due to missing inputs, bad instructions, wrong owners, or non-idempotent automation.

### 5.6. Manual Intervention Intensity

A composite score can aid analysis, but should not replace base metrics. If building a score, publish weights, normalization, and version; keep step counts, effort, handoffs, and outcomes separate.

## 6. Defining Support-Demand Metrics

| Metric | Formula/definition | Question |
| --- | --- | --- |
| Support contact rate | Unique journeys with support contact / eligible journeys | How many journeys need help? |
| Support contacts per 100 journeys | Contacts / journeys × 100 | Normalized contact frequency |
| Support cases per 100 services | Unique cases / services × 100 | Issues relative to service base |
| Assisted journey rate | Journeys with human assistance / started journeys | How much work needed someone else's execution? |
| First-contact resolution | Cases resolved at first contact / resolved cases | Are multiple back-and-forths needed? |
| Repeat-contact rate | Cases with 2+ contacts / cases | Do issues drag on? |
| Time to first response | First response time - contact time | How long do users wait for a reply? |
| Time to resolution | Resolved time - case opened time | How long until fully resolved? |
| Support effort | Active human support minutes | How much labor is spent? |
| Escalation rate | Cases escalated / cases | Share requiring specialists/owners |
| Self-service resolution rate | Eligible issues resolved without human intervention / eligible issues | Self-resolution effectiveness |
| Unmet support demand | Observed unresolved/friction signals without recorded case | Is there uncaptured demand? |

### 6.1. Normalize by Opportunity

Support contact rate per 100 journeys is usually more informative than raw ticket counts. For rare tasks, measure against service onboarding opportunities, deployment operations, or resource requests.

### 6.2. First-Contact Resolution Needs a Clear Definition

A case is resolved on first contact if the user can resume work without a follow-up within an appropriate window. A ticket closed by a support agent does not prove the user was unblocked.

### 6.3. Support Resolution Differs from Ticket Closure

A ticket may be closed with "documentation sent" while the developer remains stuck. Where feasible, record outcomes:
- User unblocked.
- Workaround supplied.
- Product defect fixed.
- Access granted.
- Request declined with reason.
- Duplicate/invalid.
- No response/unknown.

### 6.4. Do Not Lower Ticket Counts by Making Support Hard to Reach

A hard-to-find support channel can shrink contact counts while lengthening stuck time. Always pair support demand with completion, abandonment, satisfaction, and unresolved journey age.

## 7. Journey-Level Measurement: Connecting Manual Work to Outcomes

A journey can include:
- One parent journey ID.
- Multiple operation IDs.
- Multiple manual intervention records.
- Zero or more support cases.
- One or more human decisions.
- One terminal outcome.

~~~mermaid
flowchart TD
    J["Self-service journey"] --> AUTO["Automated stages"]
    J --> MANUAL["Manual interventions"]
    J --> SUPPORT["Support contacts"]
    J --> APPROVAL["Required human decisions"]
    AUTO --> OUTCOME["Journey outcome"]
    MANUAL --> OUTCOME
    SUPPORT --> OUTCOME
    APPROVAL --> OUTCOME
    OUTCOME --> ANALYSIS["Completion, duration, effort, quality"]
~~~

### 7.1. Service Creation Journey Example

A developer:
1. Chooses a template and submits.
2. Asks the platform team to add repo permissions.
3. A platform engineer runs a script to create the secret binding.
4. The developer opens a ticket because the CI runner cannot find credentials.
5. A support engineer guides them to update the reference.
6. The pipeline passes and the service reaches first deploy.

The journey succeeded, yet it involved two manual interventions, one support case with two contacts, and one instance of rework. Recording only `service creation completed` misses the friction.

### 7.2. Actor and Beneficiary

Distinguish:
- **Requester:** person starting the journey.
- **Actor:** person performing the intervention.
- **Beneficiary:** developer/team/service receiving value.
- **Executor:** automation/service account.
- **Resolver:** person/group handling the support case.

Do not count operator actions as developer self-service.

### 7.3. Journey Outcome vs. Assistance Outcome

A journey can be completed yet assisted; completed with a workaround; blocked; failed; or abandoned. Do not lump all completions together as "zero friction."

## 8. Manual Step or Human Approval?

Some human steps exist for risk, compliance, or ownership. Measure them separately instead of mixing them with workarounds.

| Human activity | Classification | Metrics to track |
| --- | --- | --- |
| Approve production change per policy | Required decision | Approval wait, reviewer effort |
| Review exception/data access | Required expert judgment | Decision time, exception volume |
| Platform engineer copies config per request | Manual workaround | Steps, effort, automation candidate |
| Developer asks for owner via chat | Discovery/support friction | Contact rate, time-to-owner |
| Operator runs script to provision | Assisted execution | Assisted journey rate, execution effort |
| Developer confirms destructive action | User control | Confirmation friction, misoperation |
| Security reviewer inspects auto-generated evidence | Human review | Review effort, evidence completeness |
| Re-entering metadata already in catalog | Duplicate work | Re-entry count, data integration gap |

### 8.1. Approvals Do Not Always Need Automation

They can be improved by:
- Automatically gathering evidence.
- Resolving approvers via ownership.
- Displaying policies and reasons.
- Routing requests to the right authority.
- Applying pre-approved policies for low-risk requests if governance permits.

### 8.2. Do Not Use Manual Step Count as an Absolute KPI

A journey with one independent approval can be safer than one without approval. Evaluate manual work alongside risk, quality, and policy correctness.

### 8.3. Distinguish Mandatory and Avoidable

Each intervention should carry a classification:
- Mandatory control.
- User choice.
- Expert review.
- Missing automation.
- Missing integration.
- Documentation/UX gap.
- Incident response.
- Unknown.

## 9. Support Demand Outside the Ticketing System

To avoid missing demand, build a multi-channel capture model with data minimization.

### 9.1. Channels to Consider

- Support portal/tickets.
- Chat channels and direct messages.
- Office hours.
- Pairing/debug sessions.
- Platform on-call/incidents.
- Pull request reviews containing support help.
- Manual requests created in other workflows.
- Feedback forms and "need help" actions in the portal.

There is no need to ingest full chat transcripts. Minimal support interaction records can be created via forms, bot workflows, or responders logging category, journey reference, and effort.

### 9.2. Support Interaction Record

A minimal record contains:
- Interaction ID.
- Case ID if applicable.
- Journey ID if linkable.
- Channel category.
- Issue category/reason code.
- Actor/resolver role, optionally pseudonymous.
- Start/end or effort estimate.
- Outcome.
- Created/resolved timestamps.
- Privacy classification.

### 9.3. Direct Messages and Ad Hoc Help

Not every message between colleagues is support demand. Log interactions intended to support a platform task, involving notable friction, or resulting in an intervention. Do not monitor private chat contents to infer productivity.

### 9.4. Unrecorded Demand

Indirect signals can help spot it:
- Journeys pending for too long.
- Repeated retries.
- Repeated policy denials for the same reason.
- Developers dropping out of journeys at the same stage.
- Operators performing actions without a linked requester action.
- FAQ/search queries returning zero results.

These are **potential unmet demand** requiring research verification; do not automatically count every signal as a support case.

## 10. Support Taxonomy and Reason Codes

Stable reason codes show where support demand originates.

| Category | Example reason codes | Product action |
| --- | --- | --- |
| Access | missing-role, wrong-team-scope | Fix role mapping/visibility |
| Catalog | owner-unknown, component-not-found | Add metadata/search |
| Template | no-matching-template, unclear-field | Improve template discovery/schema |
| Provisioning | quota-denied, provider-timeout | Clarify quotas, reliability |
| CI/CD | runner-unavailable, secret-ref-invalid | Diagnostics/automation |
| Policy | requirement-unclear, evidence-missing | Policy explanations/evidence |
| Deployment | target-mismatch, rollout-failed | Preflight/health guidance |
| Observability | telemetry-not-connected, dashboard-missing | Golden path onboarding |
| Documentation | doc-not-found, stale-example | Content ownership/versioning |
| Ownership | wrong-owner, no-support-route | Catalog ownership governance |
| Platform defect | API-error, stale-state, integration-bug | Product/engineering fix |
| Training | unfamiliar-workflow, role-confusion | Guided onboarding |
| Exception | legitimate-policy-exception | Governance review |

### 10.1. Reason Codes and Free Text

Reason codes power structured analysis; free text helps capture nuance but requires redaction, access controls, and retention limits. Do not put raw chat/ticket bodies into general analytics warehouses.

### 10.2. Unknown Is a Valid Category

If an agent does not know the reason, use `unknown` and follow up via sampling. Do not force picking an inaccurate category just to submit a form.

### 10.3. Taxonomies Need Owners

The platform product owner and support lead review categories periodically. Overly broad categories lose actionability; overly granular ones prevent consistent tagging by responders.

## 11. Measuring Effort and Convertible Toil

Contact counts do not reflect labor. One case may take 10 minutes to answer; an incident may occupy three engineers for two hours.

### 11.1. Active Effort

Measure the time responders actually spend working, separate from wall-clock waiting:
- Time spent by resolvers.
- Time spent by requesters executing workarounds.
- Time spent by approvers/reviewers.
- Time spent by operators.
- Time spent on rework/retries.

### 11.2. Support Labor

You can compute:
- Total support effort by category.
- Effort per 100 journeys.
- Effort per newly onboarded developer.
- Effort per service created.
- Effort by team/platform capability.

### 11.3. Requester Effort

Developers spend time too:
- Finding the right docs.
- Gathering inputs.
- Context switching.
- Waiting for replies.
- Trying workarounds.
- Updating requests.

Requester effort is hard to measure precisely without self-reports or task observation. Do not treat total wall-clock delay as active user effort.

### 11.4. Bounded Cost Estimates

Effort can be converted into capacity/cost estimates using internal rates where authorized, as a planning tool rather than exact financial accounting. State assumptions and never publish individual salary data.

## 12. Self-Service Success and Assisted Journeys

A platform needs to know how much work developers genuinely complete on their own.

### 12.1. Self-Service Completion

A journey counts as self-service if:
- The requester or authorized automation executes the actions via standard contracts.
- Nobody else performs the main work outside the workflow.
- Required policies/approvals are still satisfied in-process.
- Completion is verified from an authoritative source.

### 12.2. Assisted Completion

Journeys where someone intervened to finish. Classify levels:
- **Guided:** guidance only; developer executes themselves.
- **Reviewed:** another person reviews/approves per policy.
- **Intervened:** operator modifies resources/configs.
- **Executed-for-user:** platform/support executes the core task for the developer.
- **Recovered:** human intervention resolves an automation failure.

### 12.3. Do Not Label Assistance as Failure

Timely guidance is part of a good product. What needs reduction is repetitive support caused by UX, doc, API, or automation gaps—not every expert review.

### 12.4. Deflection Is Not Self-Service Success

Deflection typically means a user did not open a ticket after seeing docs or a bot answer. Yet they might still be stuck. Measure resolution/success and task completion, not merely ticket avoidance.

### 12.5. Assisted Rate by Journey Type

A production change requiring approval is expected human involvement. A standard dev database request needing an operator to create it manually is an automation gap. Segment by risk/capability.

## 13. Metric Formulas and Examples

Suppose in one period there are 200 eligible journeys:
- 120 completed fully via self-service.
- 45 completed with guidance or review.
- 25 required operator intervention.
- 10 pending/unknown.
- 70 support contacts occurred across 50 cases.
- 180 manual interventions were recorded.

Metrics:

| Metric | Calculation | Illustrative result |
| --- | --- | ---: |
| Self-service completion share | 120 / 200 | 60% |
| Assisted completion share | 70 / 200 | 35% |
| Pending/unknown share | 10 / 200 | 5% |
| Support cases per 100 journeys | 50 / 200 × 100 | 25 |
| Support contacts per 100 journeys | 70 / 200 × 100 | 35 |
| Manual steps per journey | 180 / 200 | 0.9 |
| Journey with support rate | 50 / 200 | 25% |

Avoid assuming the 45 guided/reviewed and 25 operator interventions are mutually exclusive if one journey could receive both guidance and operator intervention. The example above assumes non-overlapping outcome buckets.

### 13.1. Manual Steps Can Exceed One per Journey

One journey can have multiple interventions. Report median/p90, category mix, and effort; not only the mean.

### 13.2. Unique Cases vs. Contacts

50 cases generated 70 contacts. Counting only contacts suggests 70 issues; counting only cases hides the back-and-forth effort. Both are useful.

### 13.3. Assisted Completion and Completion Rate

An assisted journey can still be completed. Report completion rate alongside self-service share; do not omit assisted journeys from outcomes.

### 13.4. Pending/Unknown

Do not treat these 10 journeys as self-service successes or failures until verified. Track age and reconcile.

## 14. Event Taxonomy for Manual Work and Support

A reference event set:

| Domain | Event |
| --- | --- |
| Journey | journey.started, journey.completed, journey.blocked |
| Manual work | manual.intervention.started, manual.intervention.completed |
| Handoff | journey.handoff.created, journey.handoff.accepted |
| Support | support.contact.created, support.case.linked, support.case.resolved |
| Assistance | assistance.guidance.provided, assistance.operator-action.performed |
| Rework | manual.rework.started, manual.rework.completed |
| Approval | approval.requested, approval.decided |
| Self-service | self-service.action.completed, self-service.action.failed |
| Feedback | friction.reason.submitted, journey.feedback.submitted |

### 14.1. Where Do Events Come From?

- IDP orchestrator: journey state, request/correlation.
- Portal: help actions, form validation, user feedback.
- Support system: case/contact lifecycle.
- Chat/office-hour intake: minimal interaction metadata.
- Operator workflows: intervention records.
- CI/CD/provisioning: automated vs. manual operation outcomes.
- Approval service: required human decision timing.

### 14.2. Do Not Emit Manual Events Solely from UI Clicks

Clicking "Need help" shows the user sought help, not that support happened. A support contact created in a ticket/chat workflow or confirmed by a resolver constitutes evidence.

### 14.3. Capture Friction Inline

When users need a workaround, the portal can let them pick a reason code or open a support case pre-linked to the journey ID. Keep it lightweight—avoid forcing long forms while users are stuck.

## 15. Event Schema for Interventions and Support Contacts

Manual intervention event example:

~~~json
{
  "eventId": "evt-manual-001",
  "eventName": "manual.intervention.completed",
  "schemaVersion": 1,
  "occurredAt": "2026-12-01T10:20:00Z",
  "source": "platform-operator-workflow",
  "journeyId": "jny-42",
  "interventionId": "int-17",
  "actor": {
    "principalType": "human",
    "roleGroup": "platform-operator"
  },
  "beneficiaryTeamId": "team-rentals",
  "category": "access-binding",
  "classification": "avoidable-workaround",
  "activeEffortMinutes": 12,
  "outcome": "completed"
}
~~~

Support contact event example:

~~~json
{
  "eventId": "evt-support-001",
  "eventName": "support.contact.created",
  "schemaVersion": 1,
  "occurredAt": "2026-12-01T10:22:00Z",
  "source": "support-intake",
  "caseId": "case-88",
  "contactId": "contact-91",
  "journeyId": "jny-42",
  "channel": "office-hours",
  "category": "ci-cd",
  "reasonCode": "secret-ref-invalid",
  "requesterType": "developer",
  "status": "open"
}
~~~

### 15.1. Data Minimization

Do not send raw chat bodies, ticket descriptions, secrets, command outputs, or source code into analytics events. Store reason codes and access-controlled link references for investigation.

### 15.2. Pseudonymous Identities

Use pseudonymous actor/requester/resolver IDs when cohort/effort attribution is needed. Product dashboards aggregate by default and never display individual leaderboards.

### 15.3. Event Time vs. Ingestion Time

Keep `occurredAt` and `ingestedAt` to handle late events. Support events may be logged after a chat conversation occurred; record actual occurrence time and `recordedAt` separately if possible.

## 16. Correlation and Data Model

An analytical model can comprise:

- Journey fact: one row per parent journey.
- Intervention fact: one row per manual intervention.
- Support case fact: one row per issue/case.
- Contact fact: one row per support interaction.
- Stage fact: one row per stage/attempt.
- Identity/team dimension: effective-dated mappings.
- Capability/service dimension: owner, class, platform version.

### 16.1. Correlation IDs

Use:
- `journeyId` for end-to-end work.
- `operationId` for backend operations.
- `interventionId` for manual work.
- `caseId` for support issues.
- `contactId` for individual contacts.
- `componentId`/`serviceId` for beneficiary resources.
- `teamId` for context.
- `traceId` for distributed tracing.

Do not substitute `caseId` for `journeyId`: one case can affect multiple journeys; one journey can spawn multiple cases.

### 16.2. Data Grain

Do not join raw interventions and contacts into the journey table and count directly without pre-aggregating; one journey with 4 interventions and 3 contacts creates 12 rows. Aggregate to the journey level before joining.

### 16.3. Effective-Dated Ownership

Team owners, resolver groups, and component owners change over time. Store mappings as of event time to avoid attributing historical interventions to current owners.

### 16.4. Outcome Model

Journey outcome, support case outcome, and intervention outcome are three distinct states. A case can be resolved while the journey remains blocked; an intervention can complete while service verification still fails.

## 17. Unrecorded Support Demand and Unmet Need

Not every developer opens a ticket. Some create workarounds, ask teammates, or abandon the journey.

### 17.1. Signals of Unmet Demand

- Journeys stalled long at one stage.
- Users retrying multiple times with the same reason.
- Repeated requests denied for the same policy reason.
- Operator actions appearing without a linked request.
- Templates selected and then abandoned.
- Support contacts appearing after a journey already failed.
- Search queries with zero results or repeated help-link clicks.
- Developers returning to the same issue shortly afterward.

### 17.2. Signals Are Not Conclusions

A pending request may be normal; multiple retries may mean the user is testing configurations; zero-result searches may be typos. Use sampling/interviews to verify.

### 17.3. Unmet Demand Estimates

You can create a "potential support need" category from friction signals. Do not add it to confirmed support cases; display confidence levels and estimation methods separately.

### 17.4. Clear Support Channels Are Essential

If the portal does not show where to ask for help, support demand moves to DMs and goes unrecorded. Surface owners, support routes, expected response times, and context links.

## 18. Segmentation and Root-Cause Analysis

Segment by:

| Dimension | Question |
| --- | --- |
| Capability | Which of provisioning, templates, deploy, or catalog needs most support? |
| Persona | Do developers, owners, SREs, and approvers have different needs? |
| Team maturity | Do newer teams have more manual steps? |
| Service class | Do stateful services require more interventions than stateless APIs? |
| Environment/risk | Which human approvals does production require? |
| Template/platform version | Which release increased support contacts? |
| Support channel | Do tickets, chat, and office hours differ in resolution? |
| Reason code | Which reasons repeat? |
| Outcome | Completed, assisted, blocked, failed journeys? |
| Ownership | Which team/system can fix the root cause? |

### 18.1. Normalize by Volume

A team with 100 journeys and 20 contacts has a 20% rate; a team with 5 journeys and 2 contacts has a 40% rate. Show rates alongside volume and uncertainty.

### 18.2. Simpson's Paradox

Overall support rates can drop due to a higher share of simple journeys, even when no capability improved. Always check breakdowns.

### 18.3. Small Samples and Privacy

Small teams or a sole resolver can be identifiable. Apply minimum group sizes, suppression, and access controls. Never display leaderboards of who asks for help most or who resolves cases.

### 18.4. Lifecycle Analysis

Support demand from newly onboarded teams differs from mature teams after a platform migration. Use cohorts and platform versions to catch regressions.

## 19. Dashboards for Manual Work and Support Demand

### 19.1. Executive/Product Overview

- Manual-step journey rate.
- Manual steps per 100 journeys.
- Self-service completion share.
- Assisted journey rate.
- Support cases per 100 journeys.
- Support effort per 100 journeys.
- First-contact resolution.
- Repeat-contact rate.
- Unresolved support demand.

### 19.2. Journey Analysis

- Journey completed/blocked/failed/pending.
- Manual interventions by stage/category.
- Handoff counts.
- Rework/retry counts.
- Requester effort vs. support effort.
- Assisted vs. self-service.

### 19.3. Support Operations

- Contacts by channel/category.
- Time to first response/resolution.
- Escalation rate.
- Case reopen/repeat contacts.
- Backlog age.
- Unlinked support contacts.
- Cases lacking user-unblocked confirmation.

### 19.4. Product Opportunity

- Top avoidable manual work.
- Top repeated reason codes.
- Template/API capability gaps.
- Documentation gaps.
- High-effort/high-frequency manual operations.
- Automation candidates and owners.

### 19.5. Example Dashboard Summary

| Metric | Current period | Previous period | Interpretation |
| --- | ---: | ---: | --- |
| Eligible journeys | 500 | 430 | Volume increased |
| Journeys with avoidable manual work | 145 | 150 | Rate dropped from 34.9% to 29% |
| Manual interventions | 260 | 290 | Total steps decreased |
| Support cases | 90 | 88 | Volume nearly flat |
| Cases per 100 journeys | 18 | 20.5 | Rate decreased |
| Support contacts | 145 | 160 | Fewer back-and-forths |
| First-contact resolution | 62% | 55% | Improved |
| Assisted completion share | 21% | 25% | Decreased |
| Support effort per 100 journeys | 310 min | 380 min | Effort decreased |
| Pending without linked owner | 14 | 9 | Needs ownership handling |

Illustrative numbers. Support case volume can stay nearly flat while normalized rates and effort drop as journey volume grows; read both absolute and normalized values.

## 20. Baselines, Targets, and Guardrails

### 20.1. Establish a Baseline Before Targets

Collect across enough cycles and support channels. Verify:
- Contact capture coverage.
- Journey correlation coverage.
- Manual intervention recording coverage.
- Category consistency.
- Eligible denominator.
- Duplicate cases/contacts.
- Privacy and access policies.

### 20.2. Targets by Capability

Standard service creation can target minimal operator intervention; production IAM changes still require review. Set separate targets for avoidable work, required reviews, and support resolution.

### 20.3. Do Not Set a "Zero Support" Target

Zero support might mean developers do not know how to get help. The goal should be reducing repetitive friction-driven support while raising resolution and self-service completion.

### 20.4. Guardrail Metrics

As manual steps/support demand drop, monitor:
- Unauthorized access.
- Policy bypasses/exceptions.
- Misconfigured resources.
- Deployment failures/incidents.
- Security findings.
- False successes.
- User satisfaction and trust.
- Unresolved/abandoned journeys.

### 20.5. Deflection Guardrail

If a bot answers so users do not open a ticket, verify the task completed. Track helpfulness/resolution, repeat searches/contacts, and post-answer abandonment.

## 21. Prioritizing Automation and Improvements

An improvement opportunity can be evaluated via:

~~~text
Opportunity priority =
  frequency of the manual step
  x affected journey volume
  x effort or delay impact
  x confidence that the step is avoidable
  / implementation cost and risk
~~~

This is a heuristic for backlog ordering, not an absolute value formula.

### 21.1. Automation Candidates

- Auto-provisioning resources via self-service APIs.
- Auto-resolving owners/approvers from the catalog.
- Generating repository/CI config from templates.
- Auto-binding secret references per policy.
- Preflight validation before submission.
- Automated readiness checks and smoke tests.
- Surfacing status and next actions by reason code.
- Syncing metadata across catalog, SCM, and deployment systems.

### 21.2. Documentation/UX Candidates

- Contextual help on error-prone fields.
- Template comparisons and examples.
- Error messages with reason, owner, and remediation.
- Progress timelines for async operations.
- Doc search by capability/service class.
- Clear support routing inside the portal.

### 21.3. Governance Candidates

- Policy-as-code and pre-approved low-risk paths.
- Ownership-based approval routing.
- Automated evidence collection.
- Scoped delegated approvals.
- Exception workflows with expiry/audits.

### 21.4. Do Not Automate Non-Standardizable Judgment

If a decision requires evaluating data sensitivity or business risk, automate evidence gathering and routing; keep the authorized human as the decision-maker.

## 22. Experimentation: Verifying Support Demand Truly Drops

Example hypothesis:

"Adding owner and next action directly to policy denial messages will reduce access/policy support cases per 100 journeys, raise the blocked-to-resolved rate, and not increase policy bypasses."

### 22.1. Primary Metrics

- Support cases per 100 eligible journeys.
- Manual intervention rate.
- Support effort per 100 journeys.
- Blocked-to-resolved conversion.
- Self-service completion share.

### 22.2. Guardrails

- Unauthorized access.
- Incorrect policy decisions.
- Abandoned journeys.
- Repeat contacts.
- Developer satisfaction.
- False self-service classification.

### 22.3. Experiment Unit

If teams share docs/templates, test by team or cohort. For portal help text, use staged rollouts. Log contamination and concurrent changes.

### 22.4. Do Not Conclude from Before/After Ticket Counts

Ticketing channels may change, support intake may improve, or journey counts may rise. Normalize by eligible opportunities and check capture coverage.

## 23. Privacy and Responsible Support Analytics

Support records often contain sensitive contents: error logs, repo names, security findings, user identifiers, and occasionally secrets.

### 23.1. Data Minimization

Analytics need:
- Category/reason code.
- Channel type.
- Journey/case/contact reference.
- Role group.
- Effort/duration.
- Outcome.
- Scoped capability/team context.

Do not include raw chat transcripts, ticket bodies, secrets, tokens, source code, or customer data in default analytics datasets.

### 23.2. Purpose Limitation

Use data to improve the platform and support process. Do not rank developers by ticket count or rank support engineers by closed-case count.

### 23.3. Pseudonymization and Aggregation

Use pseudonymous IDs when linking journeys/cases; aggregate by team/capability. Restrict access to raw support content and audit access.

### 23.4. Retention

Raw support content, interaction metadata, aggregate metrics, and security incidents have different retention rules. Keep raw content per support policy; retain only derived categories/effort needed for product analytics for the defined period.

### 23.5. Access Controls

Resolvers may need to read case contents; product analysts usually only need reason codes, categories, and outcomes. Separate permissions by purpose.

## 24. Data Quality and Metric Governance

Check:
- Unique journey/case/contact/intervention IDs.
- Duplicate/reopened cases.
- Journey-to-case correlation coverage.
- Support channel coverage.
- Manual intervention capture coverage.
- Actor/beneficiary/resolver classification.
- Category/reason-code completeness.
- Active effort vs. wall-clock duration.
- Event timestamps and ingestion lag.
- Effective-dated team/ownership mappings.
- Outcome resolution semantics.
- Denominator and opportunity snapshots.
- Privacy classification and access audits.

### 24.1. Missing Channel Coverage

If chat/office hours go unrecorded, support demand appears artificially low. Publish capture coverage and avoid comparing periods with different capture methods without adjustment.

### 24.2. Duplicate and Reopened Cases

A case may be reopened or spawn a follow-up ticket. Define case identity and repeat-contact windows. Do not count a reopened status as a brand-new issue if it is the same problem.

### 24.3. Metric Versioning

If the taxonomy changes, map old/new reason codes clearly. If the manual step definition changes, create a metric version and annotate time series.

### 24.4. Metric Owners

The platform product owner owns metric meaning/action; the support lead confirms case/contact semantics; domain owners verify manual operations; the analytics/data owner ensures model/quality.

## 25. Runbooks When Manual Work or Support Demand Rises

### 25.1. Many Requests Need Operators to Create Resources

1. Identify the capability and service class.
2. Check whether the API/self-service contract supports the use case.
3. Inspect policy/quota reasons and owners.
4. Distinguish mandatory approvals from workarounds.
5. Propose an API/controller or guided flow.
6. Monitor assisted rates and resource correctness post-change.

### 25.2. Support Contacts Spike at CI Bootstrap

1. Segment by template/platform version.
2. Classify runner, secret reference, permission, and workflow errors.
3. Reconcile CI source events with support cases.
4. Review examples and preflight validation.
5. Fix templates/diagnostics or integrations.
6. Measure cases per 100 journeys and repeat-contact rate.

### 25.3. Tickets Drop While Journey Abandonment Rises

1. Check support channel/capture coverage.
2. Inspect pending/abandoned journeys by stage.
3. Check help links and discoverability.
4. Interview/sample developers in affected cohorts.
5. Improve routes to help and next actions.
6. Do not claim support demand fell while unresolved needs rose.

### 25.4. Manual Interventions Lack Journey Links

1. Identify operation sources and actor role groups.
2. Establish correlation/references where feasible.
3. Classify intervention types.
4. Reconcile against request/case records.
5. Add event capture to operator workflows.
6. Track the unlinked intervention rate.

### 25.5. Support Effort Rises Despite Falling Case Counts

1. Check case complexity and escalations.
2. Analyze active effort by role/category.
3. Check repeat contacts and reopens.
4. Inspect incident/exception mix.
5. Separate mandatory effort from avoidable toil.
6. Adjust staffing or fix root causes.

## 26. Common Anti-Patterns

| Anti-pattern | Consequence | Improvement |
| --- | --- | --- |
| Counting only tickets | Misses chat/office hours | Multi-channel support metadata |
| Treating every click as a manual step | Exaggerates toil | Count only qualifying human work |
| Mixing approvals with workarounds | Incentivizes dropping controls | Separate required decisions/avoidable work |
| Counting contacts as cases | Inflated issue volume | Separate case/contact grain |
| Ticket closed = user unblocked | False resolution | Capture outcome/confirmation |
| Deflection = success | User still stuck | Task completion/resolution guardrail |
| Target of zero support | Discourages users from asking for help | Reduce repetitive friction, preserve help |
| Not normalizing by journeys | Misleading comparisons when volume shifts | Rate per 100 eligible journeys |
| Not measuring requester effort | Omits developer time | Effort sampling/feedback |
| Not recording operator actions | Fake self-service | Intervention events |
| Manual step count as sole KPI | Risk-reducing steps look bad | Effort/risk/outcome breakdown |
| Not classifying mandatory work | Automating the wrong things | Mandatory vs. avoidable taxonomy |
| Joining raw tables directly | Fan-out double counting | Aggregate by journey first |
| Pulling only from ticketing system | Artificially low support rate | Channel coverage |
| Putting raw chat in analytics | Privacy/security exposure | Minimal metadata/restricted source |
| Ranking users who ask for support | Erodes trust | Aggregate product analytics |
| Ranking resolvers by closed cases | Encourages premature closing | Resolution quality/effort |
| Not linking cases to journeys | Cannot locate friction stages | Correlation IDs |
| Forcing Unknown into a category | Wrong root causes | Unknown + follow-up |
| Tickets drop while abandonment rises | Unmet need masked | Joint support/completion metrics |
| Automating every approval | Policy risk | Risk-based automation |
| Silently changing taxonomy | Trends lose comparability | Versioned taxonomy/metrics |
| No owner for root causes | Issues recur | Action owners and review loops |

## 27. Lab Exercise: Measuring Manual Work and Support Demand for Rental App

**Context:** Rental App's IDP had 500 journeys in a month, spanning service creation, provisioning, and deployment:
- 300 journeys completed via self-service without operator intervention.
- 100 journeys completed with guidance or review.
- 60 journeys required an operator to modify resources/configs.
- 25 journeys are pending/unknown.
- 15 journeys failed/cancelled.
- 90 support cases were logged, generating 145 contacts.
- 210 manual interventions occurred: 80 required approvals/reviews, 90 avoidable workarounds, and 40 unclassified.
- 420 hours of active effort by platform/support roles.
- 30 operator actions could not be linked to a journey ID.

### 27.1. Task A — Classification

1. Separate required human decisions from avoidable workarounds.
2. Distinguish guided, reviewed, intervened, and executed-for-user.
3. Identify case/contact/intervention/journey grains.
4. Decide how to handle the 40 unclassified interventions.
5. Classify the 30 unlinked operator actions.

### 27.2. Task B — Compute Metrics

1. Compute self-service completion share across 500 journeys.
2. Compute assisted completion share assuming guided/reviewed and operator-intervened do not overlap.
3. Compute support cases per 100 journeys.
4. Compute contacts per 100 journeys.
5. Compute manual interventions per 100 journeys.
6. Compute support effort per 100 journeys.
7. Explain why the 80 required approvals are not counted as avoidable toil.

### 27.3. Task C — Root Cause

1. Group the 90 avoidable workarounds by access, template, CI, provisioning, policy, and documentation.
2. Pick 3 high-frequency/high-effort automation candidates.
3. Identify unrecorded support demand.
4. Design correlation from support cases to journeys/stages.
5. Select primary and guardrail metrics for an experiment.

### 27.4. Task D — Governance

1. Design a privacy-safe intervention event.
2. Define a reason code taxonomy.
3. Specify minimum group size and access controls for raw support data.
4. Assign metric owners for manual work/support.
5. Write a runbook for when tickets drop while abandonment rises.

### 27.5. Reference Solutions

- Self-service completion share = 300/500 = **60%**.
- Assisted completion share = 160/500 = **32%** assuming 100 guided/reviewed and 60 operator-intervened do not overlap.
- Pending/unknown = 25/500 = **5%**.
- Failed/cancelled = 15/500 = **3%**.
- Support cases per 100 journeys = 90/500 × 100 = **18**.
- Contacts per 100 journeys = 145/500 × 100 = **29**.
- Manual interventions per 100 journeys = 210/500 × 100 = **42**.
- Support effort per 100 journeys = 420 hrs/500 × 100 = **84 hours**.
- The 80 required approvals/reviews belong to human governance work; only count them in avoidable toil if evidence shows the process is unnecessary or repeated due to errors.
- The 40 unclassified interventions and 30 unlinked operator actions are data-quality gaps; investigate them rather than defaulting them to self-service or avoidable categories.
- If guided/reviewed and operator interventions overlap, deduplicate by journey ID before computing assisted share.

## 28. Self-Check Questions

**Question 1.** Does a manual step mean every human click?  
**Answer:** No. Count only extra human work/off-path steps per the taxonomy.

**Question 2.** Is production approval always avoidable toil?  
**Answer:** No. It can be a mandatory control; measure decision/wait/effort separately.

**Question 3.** Does falling ticket count prove support demand dropped?  
**Answer:** No. Support may have shifted to chat/office hours or unmet demand may have risen.

**Question 4.** How do contacts and cases differ?  
**Answer:** One case can have multiple contacts.

**Question 5.** Can a completed journey still be assisted?  
**Answer:** Yes. Outcome and assistance classification are two separate dimensions.

**Question 6.** Does deflection equal self-service success?  
**Answer:** No. Task completion/resolution must be verified.

**Question 7.** Why is manual effort needed alongside step counts?  
**Answer:** Because steps vary in length and number of participants.

**Question 8.** Does a platform operator creating a resource on someone's behalf count as self-service?  
**Answer:** No. That is assisted execution.

**Question 9.** Should required reviews and workarounds be combined?  
**Answer:** No. They have different purposes and risks.

**Question 10.** How is a journey with multiple interventions and contacts counted?  
**Answer:** One journey, multiple intervention/contact records; preserve proper grain.

**Question 11.** Why link support cases to journeys?  
**Answer:** To identify which stage/capability experiences friction.

**Question 12.** Does a closed support case mean the user is unblocked?  
**Answer:** Not necessarily. A resolution outcome or evidence of journey continuation is needed.

**Question 13.** Should entire chat transcripts be ingested into analytics?  
**Answer:** No. Use minimal metadata/reason codes and keep raw content under restricted access.

**Question 14.** Why is a normalized support rate needed?  
**Answer:** To compare fairly when journey volumes change.

**Question 15.** Is decreasing manual step count always good?  
**Answer:** No if necessary approvals or verifications are removed.

**Question 16.** What category should unknown interventions receive?  
**Answer:** Keep `unknown` and investigate; do not guess.

**Question 17.** What does it mean when tickets drop while abandonment rises?  
**Answer:** Users may not be finding support; check for unmet demand.

**Question 18.** Should developers be ranked by number of support tickets?  
**Answer:** No. Use aggregates to improve the product.

**Question 19.** Why are actor, beneficiary, and resolver all needed?  
**Answer:** To distinguish who acts, who receives value, and who provides support.

**Question 20.** When automation cuts manual work, which metrics must be watched?  
**Answer:** Completion, correctness, policy/security guardrails, reliability, and developer satisfaction.

## 29. Checklist for Tracking Manual Steps and Support Demand

- [ ] Manual steps, human decisions, approvals, support contacts, and automated operations are defined separately.
- [ ] Taxonomy includes category, reason code, classification, and owner.
- [ ] Mandatory controls are separated from avoidable workarounds.
- [ ] Journeys, interventions, cases, and contacts have distinct grains/IDs.
- [ ] Actor, requester, beneficiary, executor, and resolver are distinguished.
- [ ] Manual-step journey rate and steps per journey have clear denominators.
- [ ] Active effort is separated from wall-clock wait.
- [ ] Handoffs, retries, rework, and manual interventions are recorded.
- [ ] Support demand is captured across appropriate channels, not just tickets.
- [ ] Support cases and contacts are counted separately.
- [ ] Resolution confirms the user is unblocked, not merely ticket closed.
- [ ] Self-service, guided, reviewed, intervened, and executed-for-user are classified.
- [ ] Deflection is not treated as success if the journey did not complete.
- [ ] Support demand is normalized by eligible journeys/opportunities.
- [ ] Unmet demand signals are verified, not added as confirmed cases.
- [ ] Event schema contains `journeyId`/`caseId`/`contactId`/`interventionId`.
- [ ] Raw chat/ticket content does not enter default analytics.
- [ ] Pseudonymization, aggregation, access, and retention are defined.
- [ ] Data quality tracks channel coverage, unlinked events, and unknown categories.
- [ ] Dashboards include volume, normalized rates, effort, resolution, and completion.
- [ ] Automation backlog is prioritized by frequency, effort, impact, confidence, and risk.
- [ ] Required approval/security controls are not dropped to achieve zero manual work.
- [ ] Experiments have primary metrics and guardrails.
- [ ] Metrics/taxonomies have versions, owners, and review cadences.
- [ ] STEP 4/readback does not equate to deployed support telemetry or academic QA.

## 30. Summary

**Tracking remaining manual steps and support demand** uncovers the human work that a simple completion dashboard often misses. Manual steps reflect off-path actions, workarounds, rework, and handoffs; support demand reflects help requested via tickets, chat, office hours, escalations, or unrecorded friction signals. Both must be measured by journey, capability, and eligible opportunity.

A trustworthy metric framework must distinguish journeys, interventions, support cases, and contacts; separate required human decisions from avoidable toil; and measure step counts, active effort, wait times, repeat contacts, and resolutions. Self-service completion must be verified via domain outcomes rather than mere ticket deflection. Journeys can be completed yet assisted; tickets can be closed yet users remain blocked. These states must be represented distinctly.

The objective is to reduce repetitive work, turn support into timely guidance, improve templates/APIs/integrations, and clarify ownership—while keeping genuinely needed approvals, security reviews, and expert judgment intact. Track completion, quality, privacy, satisfaction, and unresolved demand to avoid creating incentives to hide support.

When the service catalog provides reliable metadata, templates and self-service APIs eliminate repetitive steps, workflows record interventions/support with clear correlation, and dashboards pinpoint causes and owners, **the Internal Developer Platform becomes an internal product enabling developers to get work done with fewer avoidable manual steps, fewer repeat support loops, and higher self-service while maintaining guardrails**.
