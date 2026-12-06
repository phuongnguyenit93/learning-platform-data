# Distinguishing Mandated Usage from Voluntary User-Chosen Value

An organization mandates that every new service be registered in the service catalog and use a pipeline with standard policy checks. Six months later, the dashboard shows 95% of new services go through the Internal Developer Platform (IDP). The product team reports near-universal adoption. Yet in interviews, developers say they only use the portal because of the rule; for tasks without restrictions, they still prefer custom scripts, copying configs from old services, or asking platform engineers to run actions for them. Meanwhile, several teams proactively use templates and self-service APIs even for workflows policy does not mandate, finding them faster and more predictable.

Both behaviors produce the same usage number, yet carry different product meanings. One reflects compliance with requirements; the other may reflect value users voluntarily choose. Merging them causes the IDP to mistake compliance for adoption, or undervalue a mandated capability that genuinely improves quality and safety.

This lesson guides **distinguishing mandated usage from voluntary user-chosen value** when measuring IDP effectiveness. The focus is clarifying the origin of usage behavior, the actual degree of choice, usage opportunities, task outcomes, and evidence that developers want to return to a capability when valid alternatives exist.

An **Internal Developer Platform** is an internal product that helps developers create services, provision resources, and deploy through standardized paths. The **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module explores the service catalog, templates, self-service APIs, guardrails, platform operations, and measuring developer experience. This lesson belongs to the **Impact Measurement** chapter, helping interpret adoption metrics accurately when part of usage is driven by policies, standards, or product choice.

The examples, metrics, events, and scenarios below are illustrative. Internal policies, security requirements, and conditions permitting alternative paths must be confirmed with the organization's authoritative owners.

> **Principle:** Usage shows a capability was used; mandate shows why users had to use it; voluntary choice shows they picked it when real options existed; value shows how work improved. Measure all four dimensions separately—never infer satisfaction from compliance or infer value from a single use.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish mandated use, default use, encouraged use, and voluntary choice.
2. Determine how mandatory a capability is by policy, workflow, and operational reality.
3. Distinguish compliance, reach, adoption, repeat use, preference, and realized value.
4. Determine whether developers have valid and feasible alternatives.
5. Design denominators based on eligible opportunities instead of user/login counts alone.
6. Measure mandated coverage and voluntary pull with separate metrics.
7. Identify usage driven by lack of alternatives, defaults, or genuine product utility.
8. Combine telemetry, policy metadata, surveys, interviews, and observation.
9. Analyze by capability, persona, service class, team maturity, and mandate level.
10. Avoid interpreting high usage as proof of preference.
11. Measure task outcomes, repeat use, expansion, and willingness to recommend in proper context.
12. Protect guardrails and avoid incentivizing policy evasion to inflate voluntary adoption numbers.
13. Evaluate policy/choice-architecture changes without distorting causal interpretation.
14. Build dashboards separating compliance, voluntary pull, value, and friction.
15. Write impact narratives accurately reflecting degree of choice and evidence.

## 2. Four Concepts to Keep Separate

### 2.1. Usage

Usage is observed consumption of a capability via events or authoritative sources—for example, creating a service from a template, calling a self-service API, requesting a database, deploying via golden path, or looking up the service catalog.

Usage does not explain motivation on its own. A developer may use something due to policy, defaults, lack of options, or genuine utility.

### 2.2. Mandate

A mandate is a binding requirement from policy, governance, architecture standards, security controls, or organizational process. If developers skip the capability, they may be blocked, require an exception, or violate policy.

Examples:
- Every production service must register an owner in the catalog.
- Production deployments must pass through a pipeline with artifact provenance and approvals.
- Resources holding sensitive data must be provisioned via an audited workflow.
- New services in a specific class must use an approved template.

### 2.3. Voluntary Choice

Voluntary choice is a meaningful selection by a developer/team when they have at least one valid, feasible alternative and enough information to compare.

Examples:
- Teams may pick the standard template or an approved internal template; they choose the IDP template because upgrades are easier.
- A development task has multiple policy-permitted paths; the developer proactively uses the self-service API.
- Teams may use CLI or portal; they pick the portal for better progress visibility and error guidance.

Calling a capability "optional" in docs does not prove developers have a real choice. Check permissions, cost, support, time, and technical constraints of alternatives.

### 2.4. Value

Value is meaningful benefit to users or the organization, such as:
- Completing tasks faster or with less effort.
- Fewer errors/rework and fewer manual steps.
- Self-solving issues without needing others.
- More trustworthy status and better control.
- Improved security, auditability, and reliability.
- Developers wanting to continue using it when valid options exist.

Voluntary choice can signal value, yet does not prove strong outcomes alone. Users might like an interface even when tasks remain slow, or stick with a tool due to sunk learning investment.

## 3. Why High Usage Can Mislead

A capability with 98% usage could be:
- Required by policy.
- Enabled automatically as a default.
- The only path with granted permissions.
- A prerequisite for requests to process.
- Genuinely preferred by developers.

The same percentage tells very different product stories.

### 3.1. Compliance Is Not Preference

If every production deployment must run through the golden pipeline, pipeline usage measures compliance/coverage. It does not tell whether developers would pick that pipeline if alternatives existed.

### 3.2. Defaults Do Not Mean Active Choice

A preselected capability can show high usage even if users barely notice or never actively chose it. Defaults can be helpful and lower effort, yet default activation must be separated from explicit selection.

### 3.3. Without Alternatives, Preference Cannot Be Measured

If the portal is the only permitted channel and all CLIs/APIs are blocked, high portal usage does not prove developers love the portal. It only proves the portal is the usable route under current policy.

### 3.4. Low Adoption Does Not Necessarily Mean Low Value

A rarely used capability may serve a rare task, target one persona, or have had no eligible opportunities in the period. Inspect eligible opportunities and frequency.

### 3.5. Mandated Usage Can Still Create Value

A mandatory security policy can cut risk; mandatory catalog registration can improve ownership. Do not dismiss value just because users cannot opt out. Measure compliance and value separately.

## 4. Classifying Mandate Levels

Mandates are not binary (mandatory/voluntary). Use a contextual taxonomy.

| Level | Description | Example | How to measure |
| --- | --- | --- | --- |
| Required by policy | Non-use violates policy or is disallowed | Production deploy must use approved pipeline | Compliance/coverage |
| Required by workflow | System blocks progress without it | Service creation requires catalog owner | Workflow completion |
| Required by contract | API/consumer contract requires integration | Resource request requires workload identity | Contract compliance |
| Default with opt-out | Enabled by default with valid bypass | Template defaults to observability bundle | Default acceptance and opt-out |
| Strongly encouraged | Recommended and incentivized, not required | Golden path receives priority support | Contextual voluntary uptake |
| Recommended | Docs/examples exist; alternatives remain valid | CLI guide suggests self-service API | Choice share |
| Fully optional | Users can skip without significant penalty | Preview dashboard for dev environments | Voluntary adoption |
| Unknown/unclear | Actual policy/choice undetermined | Teams unsure if alternatives are supported | Research/data-quality gap |

### 4.1. Mandates Can Vary by Environment

A capability can be mandatory in production yet optional in development. Do not assign one mandate label to an entire capability when scope shifts by environment, data classification, or risk class.

### 4.2. Mandates Can Vary by Persona

Service owners may have to complete ownership metadata; application developers only read the catalog. Approvers must use the approval queue; developers do not need that access.

### 4.3. Record Mandate Source and Owner

Each mandate should document:
- Policy/standard reference.
- Authoritative owner.
- Effective date/version.
- Scope (persona, service class, environment).
- Consequence of non-compliance.
- Approved alternatives/exceptions.
- Review/expiry date if applicable.

Never infer a workflow is mandatory merely because many teams follow it.

### 4.4. Soft Mandates and Social Pressure

A process may not be mandatory on paper, yet managers or the platform team exert strong pressure. Ask about lived experience and the cost of choosing alternatives. Never call it voluntary solely because policy omits the word "must."

## 5. Meaningful Choice: When Is a Selection Truly Voluntary?

To count a behavior as voluntary choice, check these conditions:

1. At least one policy-valid alternative exists.
2. The alternative is accessible with existing permissions or a reasonable grant flow.
3. The alternative achieves the same outcome, or outcome differences are clear.
4. Developers know the options and trade-offs.
5. Picking the alternative carries no penalties, unreasonable delays, or loss of support.
6. Migration/learning costs do not render the choice purely theoretical.
7. Choices are not coerced by opaque defaults or misleading framing.

### 5.1. Policy-Valid Yet Infeasible Alternatives

A CLI might be permitted by policy yet lack docs, lack support, and require unobtainable permissions. That is hardly a practical choice.

### 5.2. Choice Architecture Shapes Behavior

Defaults, button placement, recommendations, approval paths, and displayed info influence choices. Document how the UI presents alternatives and never label default acceptance as explicit preference.

### 5.3. Users Pick Based on Reasonable Trade-Offs

Developers pick the portal for progress tracking, or the API for easy automation. Do not assume one channel is superior in all situations. Value depends on task and persona.

### 5.4. Voluntary Does Not Mean Standardless

A team can voluntarily select a golden path among policy-approved options. Guardrails still apply; choice exists within a safe set of options.

## 6. Measurement Chain: Mandate → Use → Outcome → Value

~~~mermaid
flowchart TD
    POLICY["Policy / default / recommendation"] --> CHOICE["Actual choice set"]
    CHOICE --> BEHAVIOR["Observed use"]
    BEHAVIOR --> TASK["Task outcome"]
    TASK --> VALUE["User / delivery value"]
    CONTEXT["Persona, service class, maturity, alternatives"] -. shapes .-> CHOICE
    CONTEXT -. shapes .-> BEHAVIOR
    CONTEXT -. shapes .-> TASK
    QUALITY["Security, reliability, compliance guardrails"] --> TASK
    QUALITY --> VALUE
~~~

### 6.1. Each Link Needs Separate Evidence

- Policy: mandate registry or policy owner.
- Choice set: permitted, accessible, and supported alternatives.
- Behavior: qualifying use event.
- Task outcome: completion, correctness, time, rework.
- Value: user feedback, repeat choice, downstream delivery outcomes.
- Guardrails: security, reliability, audit, and policy correctness.

### 6.2. Do Not Reason Backward from Outcome to Motive

A high-performing delivery team may use the IDP due to a mandate; a struggling delivery team may voluntarily choose the IDP yet hit dependency bottlenecks. Behavior, motive, and outcome must be analyzed separately.

### 6.3. Do Not Infer Value from Preference Alone

Developers might prefer the fastest route even if it skips quality. Preference is a UX signal; value must be evaluated alongside outcomes and guardrails.

## 7. Building Denominators Around Eligible Opportunities

A common mistake is dividing capability users by total headcount. Denominators should reflect who has an eligible opportunity and reason to use it.

### 7.1. Eligible Population

Examples:
- Service owners permitted to create new components.
- Teams with service classes supported by templates.
- Developers needing to provision a database at least once.
- Production deployments under policy requiring the golden pipeline.
- Teams with the capability enabled and valid alternatives.

### 7.2. Eligible Opportunities

An opportunity is one occurrence of a need/task the capability can address. One user may have many opportunities; many users have none in a period.

### 7.3. Separate User-Level and Opportunity-Level

- User-level adoption: users with qualifying use / eligible users.
- Opportunity-level adoption: opportunities using capability / eligible opportunities.
- Journey-level choice: journeys picking capability / journeys with genuine choice.

Do not swap these denominators interchangeably.

### 7.4. Do Not Put Mandatory Opportunities in the Voluntary Denominator

If production pipelines are mandatory, their usage belongs to compliance coverage. Compute voluntary choice only across opportunities where valid alternatives exist and no mandate applies.

### 7.5. No Opportunity Is Not Non-Adoption

A team creating no new services this quarter had no opportunity to pick a template. They should not be counted as non-adopters of service creation in that period.

## 8. Metrics Separating Mandatory Use and Voluntary Pull

### 8.1. Mandated Coverage

Share of eligible mandatory opportunities complying with requirements:

~~~text
Mandated coverage =
  compliant mandatory opportunities
  / eligible mandatory opportunities
  * 100%
~~~

### 8.2. Voluntary Choice Share

Share of opportunities with meaningful choice where developers pick the IDP capability:

~~~text
Voluntary choice share =
  eligible choice opportunities choosing IDP
  / eligible opportunities with a valid alternative
  * 100%
~~~

### 8.3. Voluntary Repeat Use

Share of users/teams returning to the capability on their next opportunity while valid alternatives remain:

~~~text
Voluntary repeat use =
  eligible users/teams choosing IDP again
  / users/teams with a subsequent eligible choice opportunity
  * 100%
~~~

### 8.4. Explicit Preference

Share of users stating they would pick the capability given alternatives, paired with behavioral evidence. Self-reporting never replaces behavioral choice.

### 8.5. Task Value

Measure task success, time-to-usable, rework, manual steps, support demand, confidence, and downstream outcomes. Compare within the same capability/service class and conditions.

### 8.6. Mandate Dependence

Share of usage occurring within mandatory, default, encouraged, and fully optional scopes. This is an exposure/constraint distribution, not a quality score.

### 8.7. Alternative Usage

Measure the rate of picking approved alternatives in choice opportunities. This is data on product fit, not behavior to punish.

### 8.8. Do Not Create One Single Voluntary Score

A composite score can hide high choice share paired with low task success. Keep choice, repeat use, outcomes, effort, and guardrails separate.

## 9. Calculation Example: Same Usage, Different Meanings

Suppose in a quarter there are 100 eligible service creation opportunities:
- 60 fall under scope where the IDP template is mandatory.
- 40 fall under scope permitting choice between the IDP template or an approved internal alternative.
- All 60 mandatory opportunities use the IDP.
- Among the 40 voluntary opportunities, 28 choose the IDP and 12 choose the alternative.

Results:
- Mandated coverage = 60/60 = 100%.
- Voluntary choice share = 28/40 = 70%.
- Overall IDP usage = 88/100 = 88%.

Reporting only 88% overall usage leaves readers unsure whether 60 were compliance and 28 were voluntary choice. Separating metrics reveals both policy enforcement and product pull.

### 9.1. Ensure Opportunities Are Independent and Properly Scoped

If an opportunity is both mandatory and proactively liked by the user, classify by policy applicability first. Self-reported preference can be logged separately, without counting the same opportunity in both primary denominators.

### 9.2. Usage Does Not Prove Repeat Preference

28 opportunities could come from 28 teams trying once, or 4 teams repeating multiple times. Report unique teams, first use, and repeat use.

### 9.3. Volumes and Rates Belong Together

70% over 40 opportunities carries much wider uncertainty than 70% over 4,000. Always display numerator, denominator, and observation window.

## 10. Event Taxonomy: Capturing Why and in What Context Usage Occurred

To separate mandate from choice, bare usage events are insufficient. Context on scope and choice sets is needed.

| Event/domain | Needed data |
| --- | --- |
| policy.scope.evaluated | Policy ID/version, scope, mandatory status |
| capability.available | Capability/version, eligible population |
| capability.enabled | Enablement source/date |
| choice.options.presented | Valid options shown |
| choice.option.selected | Option chosen by requester |
| choice.default.accepted | Default retained |
| choice.alternative.selected | Valid alternative chosen |
| journey.started | Journey/capability/eligible opportunity |
| journey.completed | Outcome/source of truth |
| exception.requested | Mandate exception request/reason |
| exception.approved | Decision/owner/effective period |
| capability.reused | Subsequent qualifying use |
| task.feedback.submitted | Feedback reference/outcome context |

### 10.1. Do Not Let the Frontend Decide Mandates

Policy applicability must come from the policy engine or authoritative registry. The UI can display reasons, but should never set the mandatory flag solely from button states.

### 10.2. Record the Choice Set, Not Just the Selected Option

Storing only the selected option leaves you blind to which alternatives the user saw. Record `choiceSetVersion` or `eligibleAlternativeSet` per scope, without storing irrelevant clutter.

### 10.3. Default Acceptance and Explicit Selection Are Distinct Events

If a user leaves a preselected option untouched, do not log it as explicit choice. You can log `default accepted` once the user confirms the workflow, keeping semantics clear.

### 10.4. Do Not Collect Sensitive Content

Never put secrets, source code, or customer payloads into choice events. Store only metadata needed for analysis.

## 11. Event Schema and Mandate Registry

Choice event example:

~~~json
{
  "eventId": "evt-choice-0042",
  "eventName": "choice.option.selected",
  "schemaVersion": 1,
  "occurredAt": "2026-12-01T09:15:00Z",
  "source": "idp-service-orchestrator",
  "journeyId": "jny-service-42",
  "opportunityId": "opp-service-42",
  "capability": "service-scaffold",
  "serviceClass": "standard-api",
  "environment": "development",
  "policyContext": {
    "mandateStatus": "optional",
    "policyVersion": "service-create-v3"
  },
  "choiceContext": {
    "choiceSetVersion": "scaffold-options-v2",
    "availableOptions": [
      "idp-golden-template",
      "approved-team-template"
    ],
    "selectedOption": "idp-golden-template",
    "selectionMode": "explicit"
  },
  "outcome": {
    "status": "completed"
  }
}
~~~

### 11.1. Illustrative Mandate Registry

~~~yaml
apiVersion: platform.example/v1
kind: CapabilityMandate
metadata:
  id: production-deployment-pipeline
spec:
  capability: golden-deployment-pipeline
  scope:
    environment: production
    serviceClass:
      - standard-api
      - stateful-service
  mandate:
    level: required-by-policy
    policyRef: policy:production-change-control
    effectiveFrom: "2026-01-01T00:00:00Z"
  alternatives:
    approved: []
  owner: team:platform-governance
  reviewAt: "2027-01-01T00:00:00Z"
~~~

This is a structural example, not a real policy.

### 11.2. Versioning

Policy applicability, alternatives, and choice sets evolve over time. Store effective dates and versions for accurate historical analysis.

### 11.3. Exceptions

An approved exception can establish another valid choice for a period/scope. Record owner, reason category, and expiry; do not treat an exception as meaning the policy is no longer mandatory for everyone.

### 11.4. Identity and Privacy

Use pseudonymous user/team references for repeat analysis. Never build individual leaderboards for compliance or preference.

## 12. Distinguishing Default Acceptance from Voluntary Choice

Defaults improve UX by lowering decision effort and nudging safe configurations. Yet default acceptance is not explicit preference.

### 12.1. States

- Default shown: system recommends an option.
- Default retained: user does not change it.
- Explicitly selected: user actively chooses an option.
- Alternative selected: user picks another option.
- System assigned: policy/workflow sets an option without user control.
- Not exposed: option is omitted from the choice set.

### 12.2. Measuring Default Acceptance

You can measure the default retention rate across eligible opportunities, while asking:
- Did users notice the default?
- Could they change it?
- Was changing it easy?
- Would changing it cost permissions/support?
- Was the default kept because it is best or merely lowest effort?

### 12.3. Do Not Make Defaults Opaque

Show clearly which option is recommended and its consequences. Especially for security, data access, and destructive operations, never use defaults to obscure consequential decisions.

### 12.4. Defaults Can Still Create Value

If a default is safe, appropriate, and cuts repetitive configuration, that is real UX value. Measure task success, errors, and user comprehension alongside default acceptance.

## 13. Distinguishing Recommendations from Mandates

A platform team may recommend the golden path because it is well-supported without mandating it. Recommendations must be separated from soft mandates.

| Form | Signals | How to measure |
| --- | --- | --- |
| Recommendation | Docs explain benefits; alternatives remain supported | Choice share and repeat choice |
| Preferred path | Support/docs prioritize it while alternatives stay valid | Choice share + support parity |
| Soft mandate | Managers/approvers insist on it despite no written policy | Interviews on perceived pressure |
| De facto mandate | Alternatives are made painful or lack owners/support | Choice availability audit |
| Formal mandate | Bound by policy/contract | Compliance coverage |

### 13.1. Support Parity

If an alternative is allowed yet unsupported, choice is not genuinely balanced. Document support models, documentation, and expected lead times for each option.

### 13.2. Recommendation Transparency

State why the platform recommends an option: security, reliability, maintenance, speed, or fit. Never use "recommended" as a vague badge.

### 13.3. Do Not Penalize Valid Choices

If an alternative is approved, a team picking it is not an adoption failure. Understand their reasoning and outcomes.

## 14. Voluntary Pull: Signals Users Proactively Return

A stronger signal than first use is a user/team returning on a subsequent opportunity while real choices remain.

Signals can include:
- Repeat use across eligible opportunities.
- Choosing the IDP when valid alternatives exist.
- Expanding into related capabilities.
- Using the golden path for a new service class.
- Proactively sharing/recommending workflows to other teams.
- Finding docs/APIs independently and completing tasks unprompted.
- Keeping a capability after a pilot or mandate expires.

### 14.1. Repeat Choice Requires Opportunity

If a team has no new requests during the period, they cannot be counted as failing to return. Use teams/users with a subsequent eligible opportunity as the denominator.

### 14.2. Repeat Use Is Not Always Preference

It can stem from migration costs, lock-in, defaults, policies, or missing alternatives. Pair choice context with feedback.

### 14.3. Expansion

A team starting with service templates and then voluntarily adopting provisioning APIs and deployment workflows may show expanding value—provided you verify the new capabilities are genuinely optional rather than newly mandated.

### 14.4. Recommendations

Ask "Would you recommend this capability to a team with a similar use case?" and ask why. Never treat a single rating score as sole proof.

### 14.5. Retention and Voluntary Choice

Retention must be opportunity-aware. A team returning weekly due to policy is a different signal from a team choosing to return when alternatives exist.

## 15. Measuring Value Directly from Task Outcomes

To understand value, measure task outcomes rather than behavior alone.

| Dimension | Metric/Signal |
| --- | --- |
| Effectiveness | Task success/completion, first-pass success |
| Efficiency | Active effort, time-to-usable, wait time |
| Quality | Rework, config defects, verification failures |
| Autonomy | Self-service completion, manual assistance |
| Clarity | Error comprehension, next-action confidence |
| Reliability | Operation success, repeatability, recovery |
| Trust | Confidence in status/policy and verification |
| Satisfaction | Task-level feedback, perceived usefulness |
| Delivery | Change lead time, deployment reliability, flow |

### 15.1. Task-Based Comparisons

Compare identical tasks/service classes between the IDP path and approved alternatives. Control for complexity, environment, permissions, and team maturity.

### 15.2. Do Not Measure Speed Alone

A faster path that produces misconfigurations or higher support burden does not necessarily deliver better value.

### 15.3. Perceived Value vs. Realized Value

Perceived value is how useful users feel it is; realized value is the observed outcome. Both matter and can diverge.

### 15.4. Value by Persona

A portal brings value to new developers via guided flows; an API brings value to platform engineers via automation. Never force every persona to judge the same interface.

## 16. Interviews and Surveys to Understand Usage Motivation

Telemetry cannot directly tell whether users felt they had a choice. Targeted qualitative research is needed.

### 16.1. Questions About Mandates

- "In this workflow, what happens if you do not use the IDP?"
- "Who or which system requires you to use this path?"
- "Are other approaches permitted?"
- "Can you describe the last time you chose another approach?"
- "If policy didn't require it, which approach would you choose and why?"

### 16.2. Questions About Value

- "Which step saves you the most effort?"
- "Are there steps you still have to redo after using the template?"
- "Would you return to this capability for your next task?"
- "How much do you trust the statuses and outcomes?"
- "What would make you recommend or not recommend it to another team?"

### 16.3. Avoid Leading Questions

Do not ask "Do you like the golden path even though it's mandatory?" Ask about recent behavior, choices, trade-offs, and outcomes.

### 16.4. Survey Items

Use a 1–5 scale with "Not applicable":
- "I understand the valid options for this task."
- "I chose the IDP because it helps complete the task better."
- "I can complete the task without asking someone else to run actions for me."
- "If an equally supported alternative existed, I would still want to use this capability."
- "I understand why this capability is mandatory in my scope."

### 16.5. Sample Non-Adopters

Invite heavy users, light users, policy-only users, and teams picking valid alternatives. Interviewing only champions creates selection bias.

## 17. Observing Behavior and Alternative Workflows

Observation verifies whether choices truly exist and how users perceive their options.

### 17.1. Task Observation

Ask developers to complete a specific task using permitted paths. Record:
- Options visible.
- Option selected.
- Awareness of mandates/defaults.
- Requests for support.
- Workarounds.
- Task outcome and effort.
- Reasoning shared for choosing the path.

### 17.2. Fair Path Comparisons

Never compare an IDP portal with full docs and support against an undocumented alternative, then conclude users prefer the portal. Record support levels, learning curves, access, and maintenance for each path.

### 17.3. Shadow Workflows

A team may use scripts, CLIs, or internal tools outside the portal. Determine:
- Is it permitted by policy?
- Does it have an owner and support?
- Does it carry equivalent audit/security controls?
- Is it used because of better fit or a missing IDP capability?
- What are the maintenance costs/risks?

Do not encourage shadow IT that violates policy; the goal is understanding needs and bringing valid workflows onto governed paths.

### 17.4. Do Not Observe Sensitive Content

Mask secrets, production payloads, unrelated source code, and identifying info. Follow appropriate consent and access controls.

## 18. Analyzing by Capability, Persona, and Context

An IDP does not have one uniform mandate level. Segment by:

| Dimension | Question |
| --- | --- |
| Capability | Service catalog, template, provisioning, deployment, or observability? |
| Mandate level | Required, default, encouraged, or optional? |
| Environment | Development, staging, or production? |
| Service class | Stateless, stateful, batch, critical? |
| Persona | Developer, owner, SRE, approver, platform engineer? |
| Team maturity | New, growing, mature? |
| Choice set | Which alternatives exist and are supported? |
| Adoption depth | Tried, repeat, embedded? |
| Outcome | Task success, TTU, rework, quality? |
| Platform version | Which UI/API/policy version? |

### 18.1. Do Not Merge Production and Development

A capability may be mandatory in production yet optional in development. Combining them makes voluntary share look artificially low or compliance look artificially high.

### 18.2. Do Not Merge Portal and API Usage

If automation personas use APIs, low portal usage does not prove low IDP value. Define qualifying use by capability, not by interface.

### 18.3. Small Samples

An optional capability may have few opportunities. Report counts, confidence, and qualitative evidence; avoid strong claims from a handful of choices.

### 18.4. Team-Level Pressure

A team lead may choose the path for developers. Record decision-maker and end user when relevant; do not ascribe a manager's decision to every individual.

## 19. Evaluating When Mandates Change

When a policy shifts from recommended to required, usage can jump without any change in value. When a mandate is lifted, usage may fall even though users still like the capability for suitable tasks.

### 19.1. Before a Mandate

Measure:
- Voluntary choice share.
- Task outcomes.
- Repeat use.
- Alternative usage.
- Support and friction.
- Rationale for choices.

### 19.2. When a Mandate Takes Effect

Measure:
- Eligible scope/compliance.
- Access/enablement readiness.
- Exceptions/denials.
- Operational load.
- Quality/security outcomes.
- Developer understanding and perceived fairness.

### 19.3. When a Mandate Is Lifted or Scope Narrows

Measure:
- Subsequent eligible opportunities.
- Voluntary repeat choice.
- Alternative selection.
- Task success and effort.
- Reasons for continuing or switching.

### 19.4. Do Not Treat Mandate Removal as a Clean Experiment

Teams may already have learned the workflow, face high migration costs, or remain bound by another policy. Record context and do not infer preference solely from continued usage.

## 20. Experimentation and Choice Architecture

You can test how recommendations/defaults affect experience, never by removing mandatory guardrails.

### 20.1. What Can Be Tested

- Explaining trade-offs across approved options.
- Placement and wording of recommendations.
- Template previews and generated outputs.
- Safe defaults in optional scopes.
- Help text and next actions.
- Guided discovery by persona/service class.

### 20.2. What Never to Test By

- Hiding policy requirements.
- Offering unapproved alternatives.
- Disabling security checks.
- Making other valid options hard to pick.
- Pressuring users to choose a path tracked for adoption.
- Hiding costs/risks of an option.

### 20.3. Primary Metrics

- Choice share in eligible optional opportunities.
- Task success/TTU.
- Repeat voluntary choice.
- User comprehension of options.
- Support/manual effort.

### 20.4. Guardrails

- Policy violations/bypasses.
- Incorrect configurations.
- Security/reliability incidents.
- Wrong service/template selection.
- Unintended default acceptance.
- Accessibility and user trust.

### 20.5. Unit of Experiment

If teams share templates or policies, roll out by team/cohort to avoid contamination. For portal copy changes only, user/task testing within safe scopes may work.

## 21. Avoiding Biases When Measuring Voluntary Choice

### 21.1. Selection Bias

Mature teams may adopt the IDP because they understand the platform better and already deliver faster. Voluntary adopters are not a random sample.

### 21.2. Survivorship Bias

Surveying only continuing users misses those who quit. Recruit non-users, switchers, and incomplete journeys.

### 21.3. Lock-In Bias

Continued use can result from migration costs, dependencies, or lack of alternatives rather than preference.

### 21.4. Default Bias

Default acceptance does not prove explicit preference. Record `selectionMode`.

### 21.5. Social Desirability

Developers may claim they like the platform if the policy team or managers are listening. Enable private feedback and never turn interviews into performance reviews.

### 21.6. Opportunity Bias

High-request teams have more chances to show repeat use. Normalize by eligible opportunities.

### 21.7. Measurement Bias

Instrumenting only the portal misses API/CLI or manual paths. Document coverage and data sources.

### 21.8. Confounding by Support

The IDP path may receive better support than alternatives. Choices may reflect support availability. Record support parity and service levels.

## 22. Dashboards Separating Mandate, Choice, and Value

### 22.1. Mandate/Compliance

- Eligible mandatory opportunities.
- Mandated coverage.
- Exception rates/reasons.
- Policy failures/denials.
- Compliance by environment/service class.
- Policy version/effective date.

### 22.2. Voluntary Pull

- Eligible optional opportunities.
- Voluntary choice share.
- Explicit vs. default selection.
- Repeat voluntary choice.
- Alternative choice share.
- Capability expansion.
- Voluntary retention post-pilot/mandate change.

### 22.3. Realized Value

- Task success/first-pass success.
- Time-to-usable.
- Manual steps and effort.
- Support contacts per 100 opportunities.
- Rework/error rates.
- Developer confidence/satisfaction.
- Delivery/quality outcomes.

### 22.4. Choice Availability and Data Quality

- Percentage of opportunities with a verified alternative set.
- Choice-set coverage.
- Policy metadata completeness.
- Unknown mandate status.
- Event attribution coverage.
- Sample sizes and observation windows.

### 22.5. Example Dashboard Summary

| Metric | Current period | Interpretation |
| --- | ---: | --- |
| Overall IDP usage | 88% | Hard to interpret without splitting mandate/choice |
| Mandated coverage | 100% | 60/60 mandatory opportunities complied |
| Voluntary choice share | 70% | 28/40 optional opportunities picked IDP |
| Default retained | 82% | Does not yet prove explicit preference |
| Explicit voluntary selection | 64% | Across eligible optional opportunities with choice events |
| Repeat voluntary choice | 76% | Among those with subsequent opportunities |
| Task success via IDP | 94% | Compare within same task/service class |
| Manual assistance | 11% | Inspect category and effort |
| Alternative choice share | 30% | Valid alternatives still hold value |
| Unknown choice context | 8% | Improve mandate/choice metadata |

Illustrative numbers. Numerators/denominators and cohorts of each metric must be stated; never directly compare rates across different populations.

## 23. Writing Honest Impact Narratives

A report can distinguish claims:

| Evidence | Appropriate claim |
| --- | --- |
| Mandatory pipeline usage 98% | "Policy pipeline coverage reached 98%." |
| Optional template choice 72% | "72% of eligible optional opportunities chose the IDP template." |
| Repeat choice rising | "Repeat voluntary choice rose in the cohort with subsequent opportunities." |
| Task success and effort improved | "In observed tasks, the IDP path had better outcomes/effort under stated conditions." |
| Interviews say users like portal | "Several participants described the portal as useful"; do not infer prevalence |
| Mandate lifted yet usage stays high | "Usage continued post-policy change"; check alternatives and lock-in before calling it preference |

### 23.1. Narrative Example

"In production deployments, the golden pipeline is used per policy requirement and reached 98% coverage; this is a compliance result. In development service creation, where two templates are approved and equally supported, 72% of eligible opportunities picked the IDP template. Teams with high repeat choice also recorded less manual setup, though adopters had higher baseline maturity. Current evidence indicates the IDP exhibits voluntary pull and likely contributes to lower effort; baseline-maturity comparisons are needed before concluding causal impact."

### 23.2. State Uncertainty

If alternative sets were not recorded, call it "observed repeat use" instead of "voluntary preference." If only surveys exist, call it "stated preference." Match phrasing to evidence.

### 23.3. Do Not Turn Voluntary Share into a Mandatory KPI

If teams are given targets requiring them to pick the IDP, the voluntary choice metric loses meaning. Measurement should inform product decisions, not create pressure that distorts behavior.

## 24. Privacy and Responsible Measurement

Mandate/compliance analytics can be sensitive because they touch policies, permissions, and developer behavior.

### 24.1. Purpose Limitation

State clearly that data is used to:
- Measure policy coverage.
- Understand product choice.
- Improve workflows and developer experience.
- Evaluate quality/security and platform value.

Never use it to rank individuals by compliance or preference.

### 24.2. Data Minimization

Collect only:
- Pseudonymous actor/team references.
- Capability/service class/environment.
- Mandate/policy versions.
- Choice set/selection mode.
- Journey/opportunity IDs.
- Outcomes, durations, and reason codes.

Do not collect secrets, raw code, customer payloads, or unnecessary chat contents.

### 24.3. Aggregate by Default

Product dashboards should display by capability, team cohort, and service class with a minimum group size. Raw policy/audit logs remain in systems with restricted access.

### 24.4. Avoid Coercive Analytics

Never publish individual leaderboards or lists of teams with "low voluntary adoption." Never use surveys to pressure choices. Developers must be able to give feedback on mandates and alternatives safely.

### 24.5. Retention and Access

Policy audits, choice telemetry, and research notes carry different retention policies. Keep identity mappings in controlled systems; audit access to sensitive data.

## 25. Data Quality and Metric Governance

Key checks:
- Mandate status has source, owner, scope, and effective date.
- Policy version is attached to opportunities/journeys.
- Choice sets record truly feasible alternatives.
- Defaults, explicit choices, and system assignments are separated.
- Opportunity IDs are unique and deduplicated.
- Eligible denominators are snapshotted.
- API/CLI/portal/manual path coverage is understood.
- Exceptions carry approvals, expiry, and scope.
- Repeat use counts only when a subsequent opportunity exists.
- Task outcomes come from authoritative sources.
- Team/persona mappings are effective-dated.
- Missing/unknown mandate context is surfaced.
- Metric definitions/versions are governed.

### 25.1. Missing Policy Metadata

If the policy engine does not expose mandatory status, do not guess from route names. Mark `unknown` and ask policy owners to confirm.

### 25.2. Unclear Alternative Sets

If it is unknown which options are permitted and supported, do not compute voluntary choice share. You may report observed selections while noting the limitation.

### 25.3. Late Policy Changes

When mandates change, preserve effective dates so historical opportunities stay classified under the policy active at that time. Never apply current policies retroactively to history.

### 25.4. Ownership

- Policy owners confirm mandates/scopes.
- Platform product owners define usage/value metrics.
- Domain owners confirm task outcomes.
- Analytics owners manage denominator/event quality.
- Privacy/security owners confirm data access/retention.

## 26. Runbooks When Usage Is High but Voluntary Pull Is Low

### 26.1. High Usage, Low Voluntary Choice

1. Determine shares of mandatory/default/optional opportunities.
2. Verify whether alternatives are valid and feasible.
3. Segment by capability/persona/environment.
4. Interview teams using it only due to policy.
5. Observe tasks and manual work.
6. Identify product gaps rather than setting higher adoption targets.

### 26.2. High Voluntary Choice, Low Task Success

1. Check if tasks/service classes are comparable.
2. Analyze TTU, rework, and support demand.
3. Find why users pick the path (familiarity, default, recommendation).
4. Inspect quality/security guardrails.
5. Fix the workflow and re-evaluate.

### 26.3. High Default Acceptance, Low Explicit Selection

1. Check whether the UI makes defaults clear.
2. Verify options can actually be changed.
3. Observe user comprehension of options.
4. Measure task outcomes and opt-out reasons.
5. Present recommendations transparently.

### 26.4. Usage Drops After Mandate Removal

1. Check opportunity volume.
2. Check alternative eligibility/support.
3. Separate preference switching from migration/lock-in effects.
4. Interview teams that switched and teams that stayed.
5. Compare task outcomes across paths.
6. Do not conclude low value solely from falling usage.

### 26.5. Falling Compliance

1. Verify policy applicability and event coverage.
2. Categorize exceptions/denials/technical failures.
3. Check access and rollout status.
4. Escalate policy gaps to owners.
5. Never encourage bypassing to boost voluntary metrics.

## 27. Common Anti-Patterns

| Anti-pattern | Consequence | Improvement |
| --- | --- | --- |
| Usage = preference | Mistakes compliance for value | Separate mandate, choice, outcome |
| Login = adoption | Overcounts reach | Qualifying capability use |
| Mandatory use in voluntary denominator | Artificially low voluntary share | Opportunity scope by policy |
| Not recording alternatives | Unclear if choice was real | Choice-set metadata |
| Default retained = explicit choice | Fake preference | Record selection mode |
| Not separating portal/API | Misjudges adoption | Capability-level instrumentation |
| Ignoring opportunities | No-use mislabeled non-adoption | Eligible opportunities |
| Usage after mandate lifted = preference | Ignores lock-in | Check alternatives/costs/support |
| Tickets drop = value rose | Unmet demand may rise | Completion/resolution guardrails |
| Asking only champions | Selection bias | Include non-users/switchers |
| Setting quotas on voluntary share | Distorts behavior | Use as diagnostic, not quota |
| Relaxing policy to boost choice | Higher risk/lower security | Keep approved choice set |
| Merging production and development | Wrong mandate scope | Segment environment/risk |
| Unversioned policies | Wrong historical classification | Effective-dated mandate registry |
| Treating unsupported alternative as choice | Fake voluntariness | Support parity checks |
| Survey preference = behavior | Stated/actual gap | Triangulate with telemetry |
| Repeat use without opportunity | Wrong retention | Subsequent eligible opportunities |
| Single adoption score | Masks value/quality | Balanced metric set |
| Ranking teams by voluntary use | Pressure and privacy harm | Aggregate product insights |
| Hiding unknown | False precision | Preserve unknown + investigate |
| Completion lacking quality checks | Fast but broken path | Verify task outcomes |
| Silently changing mandates | Trends lose meaning | Version and annotate |

## 28. Lab Exercise: Evaluating Voluntary Pull at Rental App

**Context:** Rental App's IDP provides service templates and deployment workflows. In one quarter there are 200 eligible opportunities:
- 120 production deployment opportunities fall under mandatory golden pipeline scope.
- 80 development service creation opportunities permit choosing the IDP template or an approved team template.
- 120/120 production opportunities use the golden pipeline.
- 56/80 development opportunities choose the IDP template; 24 choose the approved alternative.
- Among the 56 choosing the IDP, 42 pass first-time; 14 require rework.
- 30/56 had a support contact.
- Among cohorts with a subsequent opportunity, 18/24 teams continue choosing the IDP; 6 choose the alternative.
- 70% of survey respondents say they want to keep using the IDP, yet response rate is only 35%.

### 28.1. Task A — Classification

1. Separate mandatory and optional opportunities.
2. Determine the denominator for compliance coverage.
3. Determine the denominator for voluntary choice share.
4. Distinguish repeat voluntary choice from overall repeat usage.
5. State limitations of survey preference.

### 28.2. Task B — Compute Metrics

1. Compute mandated coverage.
2. Compute voluntary choice share.
3. Compute first-pass success among the IDP-choosing group.
4. Compute support contact rate among the IDP-choosing group.
5. Compute repeat voluntary choice share in the cohort with subsequent opportunities.
6. Explain why all of these cannot be merged into one adoption rate.

### 28.3. Task C — Value and Friction

1. What does 14/56 rework suggest?
2. How should 30/56 support contacts be analyzed?
3. Propose a qualitative sample.
4. Determine whether alternatives meet meaningful-choice criteria.
5. Pick primary and guardrail metrics.

### 28.4. Task D — Impact Narrative

1. Write a compliance claim.
2. Write a voluntary choice claim.
3. State limitations around selection bias and survey response bias.
4. Pick a verifiable product improvement.
5. Identify missing data quality elements to add.

### 28.5. Reference Solutions

- Mandated coverage = 120/120 = **100%**.
- Voluntary choice share = 56/80 = **70%**, assuming all 80 opportunities had valid, feasible, and supported alternatives.
- First-pass success among IDP-choosing group = 42/56 = **75%**.
- Support contact rate among IDP-choosing group = 30/56 = **53.6%** if opportunities are deduplicated and each had at least one contact.
- Repeat voluntary choice = 18/24 = **75%**, provided all 24 teams had a subsequent eligible opportunity and an equivalent choice set.
- Survey: 70% reflects respondents, not the entire population; a 35% response rate introduces non-response bias risk.
- 100% compliance does not prove preference. 70% voluntary choice signals pull, yet rework/support and task outcomes require inspection.
- Qualitative sample should include teams picking the IDP, picking alternatives, experiencing rework, having no support contacts, and spanning service classes.
- Primary metrics can be first-pass success and voluntary repeat choice; guardrails include policy correctness, config defects, deployment reliability, and access security.
- Appropriate narrative: "The golden pipeline achieved 100% coverage in mandatory production scope. Across 80 development opportunities with approved alternatives, 70% selected the IDP template. Repeat choice reached 75% among cohorts with subsequent opportunities. However, first-pass success is 75% and the support contact rate within the IDP group remains high; causes of rework/support need investigation before concluding value is stable."

## 29. Self-Check Questions

**Question 1.** Does high usage prove user preference?  
**Answer:** No. Mandates, defaults, and choice sets must be known.

**Question 2.** What does mandated coverage measure?  
**Answer:** Compliance across opportunities within mandatory scope.

**Question 3.** What conditions does voluntary choice require?  
**Answer:** Valid, feasible, known alternatives with no unreasonable penalties for choosing them.

**Question 4.** Is retaining a default an explicit choice?  
**Answer:** No. Record selection mode separately.

**Question 5.** Does having no opportunity in a period mean non-adoption?  
**Answer:** No. No opportunity to choose occurred.

**Question 6.** Do mandatory production pipelines go into the voluntary denominator?  
**Answer:** No. They belong to compliance scope.

**Question 7.** Does voluntary choice share prove task value?  
**Answer:** Not yet. Outcomes, effort, and quality are needed.

**Question 8.** Can mandated usage still create value?  
**Answer:** Yes. Compliance and value are two separate dimensions.

**Question 9.** If an alternative is permitted yet lacks support, is the choice meaningful?  
**Answer:** Usually not; check practical feasibility and support parity.

**Question 10.** Does low portal usage prove low IDP adoption?  
**Answer:** Not if developers use the platform's API/CLI.

**Question 11.** What denominator does repeat use require?  
**Answer:** Users/teams with a subsequent eligible opportunity.

**Question 12.** Does continued usage after mandate removal prove preference?  
**Answer:** Not yet; it could stem from lock-in or infeasible alternatives.

**Question 13.** Can survey preference replace behavioral choice?  
**Answer:** No. Combine stated preference with actual behavior.

**Question 14.** Why are policy effective dates needed?  
**Answer:** To classify opportunities by the mandate active when they occurred.

**Question 15.** Should teams be given voluntary adoption quotas?  
**Answer:** No. That destroys voluntary meaning and creates pressure.

**Question 16.** Can a team have both mandatory and voluntary usage?  
**Answer:** Yes, across different capabilities, environments, or opportunities.

**Question 17.** Can defaults create value?  
**Answer:** Yes, when safe, transparent, and effort-reducing; still measure outcomes.

**Question 18.** Why record choice sets?  
**Answer:** To know which real options users had at the time.

**Question 19.** Is falling usage after lifting a mandate always a sign of low value?  
**Answer:** No. Check opportunities, alternatives, and migration costs.

**Question 20.** Which dimensions should dashboards separate?  
**Answer:** Compliance, voluntary choice, realized value, friction, and guardrails.

## 30. Checklist for Distinguishing Mandated Use and Voluntary Value

- [ ] Usage, mandate, voluntary choice, and realized value are defined separately.
- [ ] Mandate levels have sources, owners, scopes, and effective dates.
- [ ] Policy scopes segment by persona, capability, service class, and environment.
- [ ] Formal mandates, workflow requirements, defaults, recommendations, and soft mandates are separated.
- [ ] Meaningful choices have valid and feasible alternatives.
- [ ] Alternatives have appropriate documentation, access, and support.
- [ ] Eligible population/opportunity denominators are defined.
- [ ] Mandatory opportunities are excluded from voluntary denominators.
- [ ] No-opportunity is not counted as non-adoption.
- [ ] User-level, team-level, and opportunity-level rates are separated.
- [ ] Default retained, explicit selection, and system assignment are distinguished.
- [ ] Choice set/version is recorded at selection time.
- [ ] Portal, API, CLI, and approved alternatives count toward the right capabilities.
- [ ] Repeat voluntary choice counts only when subsequent opportunities exist.
- [ ] Stated preference is cross-checked with behavioral choice.
- [ ] Task success, TTU, rework, manual effort, and support demand are measured.
- [ ] Security, reliability, policy correctness, and quality serve as guardrails.
- [ ] Team/persona/environment/service-class segments are analyzed separately.
- [ ] Non-adopters, switchers, and negative cases are studied.
- [ ] Lock-in, default bias, selection bias, and support parity are considered.
- [ ] Policy changes have effective dates and metric versioning.
- [ ] Privacy purpose, minimization, aggregation, access, and retention are defined.
- [ ] Dashboards separate compliance, voluntary pull, value, and friction.
- [ ] No voluntary adoption quotas or individual leaderboards exist.
- [ ] Impact narratives match evidence strength and state limitations.
- [ ] STEP 4/readback does not equate to deployed telemetry/policy evaluation or academic QA.

## 31. Summary

**Distinguishing mandated usage from voluntary user-chosen value** helps IDP teams read adoption honestly. Mandated usage shows how well capabilities meet policy/contract requirements; default usage shows the system recommended an option and users kept it; voluntary choice shows developers picked a capability in an opportunity with valid alternatives; realized value shows how task outcomes and actual work improved.

To measure voluntary pull, verify meaningful choice, record choice sets, mandate scope, and selection mode, then compute rates over eligible opportunities. Repeat use is meaningful only when users encounter subsequent opportunities. Interviews, surveys, and observation uncover motivation, yet must be cross-checked against telemetry while guarding against selection/recall bias. A mandated capability can still deliver value; a voluntarily chosen capability can still cause rework or hurt quality.

Dashboards should separate compliance coverage, voluntary choice share, repeat voluntary use, task success, effort, support demand, and guardrails. When mandates shift, version policies and re-examine behavior in the new context. Never create targets forcing users to "voluntarily" choose the platform, as that corrupts the very signal you need to measure.

When the service catalog and self-service APIs specify policy scope, templates expose valid choices, workflows measure outcomes, analytics distinguish defaults from explicit choices, and platform teams listen to both choosers and non-choosers, **the Internal Developer Platform becomes an internal product able to prove what is compliance, what is voluntary pull, and what is the genuine value developers receive**.
