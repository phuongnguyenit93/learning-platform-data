# Combining Usage Data with Qualitative Developer Feedback

A dashboard shows that the percentage of services created through the Internal Developer Platform (IDP) rose from 45% to 68%. Deployment success rates also increased, and p90 provisioning time fell. Looking at the numbers, the platform appears to be improving. Yet in conversations with three teams, developers report they often scaffold a service from a template only to edit dozens of files afterward, do not understand policy messages, and still ask platform engineers to handle secret bindings. Another team rates the portal easy to use only because they have a champion guiding them; newly onboarded teams do not know where to begin.

Both sources of information are valuable. Telemetry shows at what scale behaviors happen, which steps take time, and how trends shift. Qualitative feedback reveals context, motivation, expectations, workarounds, and the reasons behind behaviors. Looking only at dashboards risks optimizing the wrong problem. Listening only to a few opinions risks mistaking isolated experiences for general trends.

This lesson guides **combining usage data with qualitative developer feedback** to evaluate an Internal Developer Platform as an internal product. This approach is commonly known as mixed-methods research: combining quantitative data and qualitative data around the same research question and decision loop.

An **Internal Developer Platform** is an internal product that helps developers create services, provision resources, and deploy through standardized paths. The **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module explores the service catalog, templates, self-service APIs, guardrails, platform operations, and measuring developer experience. This lesson belongs to the **Impact Measurement** chapter, helping platform teams read metrics alongside developer voices to understand adoption, friction, task success, and the impact of improvements.

The numbers, interview questions, events, dashboards, and scenarios in this lesson are reference examples. They must be adapted to an organization's scale, research goals, telemetry systems, and active privacy policies.

> **Principle:** Quantitative data shows **what, how much, and where**; qualitative research helps explain **why and in what context**. Connect both sources around the same question, keep each source's limitations explicit, look for both supporting and contradicting evidence, and verify whether changes improve actual work.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish quantitative and qualitative data in IDP research.
2. Identify the research questions each data source can answer.
3. Combine telemetry, funnels, cohorts, ticket themes, surveys, interviews, and observation.
4. Design mixed-methods research in exploratory, explanatory, or concurrent sequences.
5. Select participating developers and teams purposefully.
6. Avoid inferring prevalence from a handful of interviews or inferring causation from dashboards.
7. Craft neutral interview guides and survey questions.
8. Observe real journeys and log workarounds without invading privacy.
9. Analyze qualitative data via coding, themes, and evidence trails.
10. Triangulate data when sources agree, complement, or contradict one another.
11. Segment findings by persona, maturity, capability, and platform version.
12. Protect participant data and avoid turning research into individual evaluation.
13. Translate insights into opportunities, hypotheses, roadmaps, and experiments.
14. Re-measure outcomes post-improvement using appropriate metrics.
15. Establish a verifiable research repository, metric definitions, and governance.

## 2. Two Data Types Answer Two Sets of Questions

### 2.1. Quantitative Data

Quantitative data describes what can be counted or measured under consistent rules:
- Eligible developers/teams and those with qualifying use.
- Adoption by capability.
- Journey completion and funnel conversion.
- Time-to-usable p50/p90.
- Retry, blocked, failed, and manual intervention rates.
- Support contacts per 100 journeys.
- Template usage and service coverage.
- Survey ratings or agreement on a scale.

This data reveals scale, frequency, distributions, trends, and differences across groups. It usually tells **what is happening**.

### 2.2. Qualitative Data

Qualitative data describes experiences and meaning in context:
- What do developers think when they see a policy error?
- Why did they choose template A over B?
- What workarounds do they use that telemetry does not capture?
- When do they need the platform team to intervene?
- What do they think "Ready" means?
- What makes them trust or distrust self-service?
- Which step disrupts their workflow?

Sources include interviews, observation, usability sessions, open-text feedback, support case themes, retrospectives, or workshops. It helps explain **why and how**.

### 2.3. Neither Source Replaces the Other

| Source | Where it excels | Common limitations |
| --- | --- | --- |
| Product telemetry | Behavior and trends at scale | Does not know motivation or context |
| Funnels/cohorts | Drop-offs and group differences | Does not explain causes on its own |
| Surveys | Structured opinions from many people | Response bias, leading questions |
| Interviews | Depth and concrete stories | Small samples, not statistically representative |
| Observation | Workarounds and actual behavior | Time-consuming, observer effect |
| Support themes | Pain points arising in real work | Sees only those who sought support |
| Workshops | Shared understanding and prioritization | Loud voices can dominate |

## 3. Why Combine Usage Data and Feedback?

An IDP has many touchpoints across developers, the portal, APIs, automation, policies, and operations teams. One metric usually sees only a single slice.

### 3.1. Metrics Point Out Anomalies

Examples:
- 35% of journeys stop at template validation.
- Provisioning p90 jumped from 18 to 42 minutes.
- 22% of service creation journeys needed manual assistance.
- Developer satisfaction fell in newly onboarded cohorts.

These signals point to where to investigate.

### 3.2. Feedback Explains the Mechanism

Interviews/observation can reveal:
- Template fields use internal jargon developers do not understand.
- Error messages say "policy denied" without naming the field to fix.
- Owner metadata in the catalog is stale so requests route to the wrong team.
- Users think resource Ready means the workload already has access.
- Teams rely on one champion to perform steps the platform assumes are self-service.

### 3.3. Combining Tests Hypotheses

If dashboards show support demand dropping, interviews can confirm developers are self-solving better—or reveal they do not know the support channel. If TTU drops, observation can show whether automation truly removed waiting—or whether the end condition changed. Research distinguishes the two.

### 3.4. Good Research Can Reframe the Initial Question

A team might ask for "more templates." After observation, the real problem might be not knowing which template fits or lacking example configurations. The solution may be catalog discovery, template comparison, or guided forms rather than adding another template.

## 4. Formulating Research Questions

Start with a specific product question instead of collecting data simply because it is available.

Examples:

| Question | Quantitative | Qualitative |
| --- | --- | --- |
| Why is template adoption low in new teams? | Template selection, create rate, activation cohorts | Interviews on discovery, docs, and fit |
| Why did provisioning p90 rise? | Stage durations, queues, retries, regions | Interviews/observation on status and handoffs |
| Can developers self-serve? | Assisted journey rate, manual steps | Task observation and asking about workarounds |
| Are policy errors understandable? | Denial rate, repeat attempts, support contacts | Usability sessions with error examples |
| Does the golden path fit service classes? | Completion, exceptions, template reuse | Interviews with service owners and developers |
| Did the new portal improve experience? | Task success, TTU, support rate | Interviews on mental models and trust |

### 4.1. Write Scoped Questions

A good question specifies:
- Population/persona.
- Capability/journey.
- Timeframe or cohort.
- Outcome to understand.
- Decision that could change after research.

Example: "Among application teams onboarded in the past 60 days, which step prevents them from completing the service creation journey via standard templates, and does the issue lie mainly in discovery, validation, or CI bootstrap?"

### 4.2. Avoid Overly Broad Questions

"Do developers like the IDP?" rarely leads to action. Split it into:
- Can developers find needed capabilities?
- Do they understand prerequisites?
- Do they complete tasks?
- Do they trust statuses?
- Do they return when needs arise?
- Do they have to ask others to execute for them?

### 4.3. Tie Questions to Decisions

Before researching, write down what decision might change:
- Fix a template?
- Improve error messages?
- Change ownership?
- Automate a step?
- Rewrite onboarding?
- Invest in integrations?
- Leave as-is because it is a necessary control?

If no decision could change, reconsider the research cost.

## 5. Designing Mixed-Methods Research

Three common structures exist.

### 5.1. Explanatory Sequential: Data First, Root Cause Second

~~~mermaid
flowchart TD
    Q["Research question"] --> DATA["Analyze quantitative data"]
    DATA --> FIND["Find segment / funnel anomaly"]
    FIND --> SAMPLE["Select participants and cases"]
    SAMPLE --> QUAL["Interview / observe"]
    QUAL --> SYNTH["Explain patterns and exceptions"]
    SYNTH --> ACTION["Product hypothesis and action"]
~~~

Use when telemetry exists and you want to explain a pattern. For example, provisioning p90 rose; pick fast and slow requests in the same service class to find what differs.

### 5.2. Exploratory Sequential: Listen First, Measure Second

~~~mermaid
flowchart TD
    Q["Research question"] --> QUAL["Interview / observe early users"]
    QUAL --> THEMES["Identify needs and vocabulary"]
    THEMES --> DEFINE["Define events / survey items"]
    DEFINE --> QUANT["Measure across eligible population"]
    QUANT --> ACTION["Prioritize and validate"]
~~~

Use when a domain is new, lacks an event taxonomy, or developer vocabulary is unclear. Interviews uncover categories and hypotheses; telemetry then measures prevalence.

### 5.3. Concurrent: Collect in Parallel

Telemetry analysis, surveys, and interviews can run in the same timeframe, then merge around the same journey/capability. This is faster when decisions are urgent, but requires an integration plan to avoid three disconnected reports.

### 5.4. Choosing a Design by Goal

| Situation | Appropriate design |
| --- | --- |
| Metric anomaly needs explanation | Explanatory sequential |
| New capability with unclear needs | Exploratory sequential |
| Evaluating an active release rollout | Concurrent or staged |
| Checking if an issue is widespread | Qualitative discovery then survey/telemetry |
| Validating a specific task experience | Observation + task metrics |
| Long-term strategic research | Combine cohorts, interviews, and longitudinal follow-ups |

## 6. Planning Research Before Collection

A research brief should contain:

1. Problem statement.
2. Primary and secondary research questions.
3. Product decision to support.
4. Personas/teams/capabilities in scope.
5. Quantitative queries needed.
6. Qualitative inputs needed.
7. Sampling/recruitment approach.
8. Privacy, consent, and retention.
9. Analysis method.
10. Limitations and bias risks.
11. Timeline, owner, and reviewers.
12. Expected outputs: findings, evidence, recommendations, and follow-up metrics.

### 6.1. Distinguish Exploratory and Evaluative Research

- **Exploratory:** uncovering needs, problems, vocabulary, and opportunities.
- **Evaluative:** testing whether a design, workflow, or solution works well.

One interview should not try to explore all needs, evaluate detailed UI, and ask overall satisfaction if time does not allow.

### 6.2. Define "Enough Evidence"

Do not fix a rigid interview count for every study. Participant count depends on persona diversity, workflow variation, theme saturation, and decision risk. Document why sampling stopped.

### 6.3. Collect Only Data Serving the Question

Do not pull full logs, chats, or ticket contents out of convenience. Pick minimal fields and reasonable timeframes.

## 7. Sampling Developers and Teams

### 7.1. Purposeful Sampling

Select participants by traits relevant to the question:
- Newly onboarded teams vs. mature teams.
- Users who self-completed journeys vs. those needing assistance.
- High-adoption vs. low-adoption teams.
- Developers, service owners, SREs, platform operators, approvers.
- Different service classes.
- Users on new templates vs. old templates.
- Different regions/environments if they affect workflows.

### 7.2. Maximum Variation

Interviewing only a team's champion misses new joiners or teams not using the IDP. Aim to cover diverse experiences within the question's scope.

### 7.3. Negative Cases

Actively seek cases that contradict hypotheses:
- High-adoption teams with low satisfaction.
- Fast journeys requiring lots of manual work.
- Teams avoiding the portal yet completing successfully via API.
- New users hitting no errors despite funnel drops.
- Teams with high support contacts yet strong task success.

Negative cases prevent one-sided conclusions.

### 7.4. Avoid Recruiting Only from Dashboard Active Users

Inviting only active users misses those who abandoned or never activated. Use eligibility/cohort data to recruit non-adopters and incomplete-journey users through privacy-respecting outreach.

### 7.5. Team Is Context, Individual Is Experiencer

A team can have a champion, a new joiner, and an operator with different experiences. Record participant roles without assuming one person's view represents the whole team.

## 8. Reading Telemetry Before Interviewing

Before sessions, build a brief baseline:
- Journey volume and eligible denominator.
- Funnel conversion by stage.
- TTU p50/p90.
- Retry, blocked, failed, pending, unknown.
- Manual interventions and support contacts.
- Capability/template/platform versions.
- Cohort maturity.
- Data freshness/completeness.

### 8.1. Pick Contrasting Cases

Example comparisons:
- Fast vs. slow completed journeys in the same service class.
- Self-serving teams vs. operator-assisted teams.
- Requests with vs. without support contacts.
- Before/after template versions.
- Policy denials resolved immediately vs. repeated denials.

Do not pick only extremes; include typical cases to understand common experiences.

### 8.2. Build a Timeline per Case

A timeline can include:
- Request accepted.
- Validation.
- Approval.
- Queue.
- Provisioning.
- Access binding.
- Verification.
- Support contacts.
- Manual interventions.
- Completion.

Timelines help researchers ask about concrete steps without expecting participants to recall everything from memory.

### 8.3. Check Data Quality Before Telling Stories

If events are missing, identity mappings are wrong, or denominators shifted, do not lean on that metric as strong evidence. Note freshness and confidence directly in the research brief.

## 9. Interviewing Developers: Asking About Concrete Behaviors and Events

Good interviews focus on what actually happened rather than only general opinions.

### 9.1. Opening

Explain:
- The research goal is improving the IDP.
- There are no right or wrong answers.
- Participants can skip questions or stop anytime.
- Notes are handled per privacy/retention policies.
- Findings are aggregated across groups, never used for individual evaluation.

### 9.2. Open Questions Along the Journey

**Discovery**
- "The last time you needed to create a new service, where did you start looking?"
- "What information did you rely on to choose a template?"
- "Was there an option you expected but couldn't find?"

**Request and provisioning**
- "Can you walk me through the last time you submitted a resource request?"
- "How did you interpret the request status at that point?"
- "Were there any steps you had to do outside the portal/API?"

**Delivery**
- "When a pipeline or deployment failed, where did you look for the cause?"
- "Did notifications tell you what the next step was?"
- "Who did you ask for help and why?"

**Outcome**
- "How did you know the service was truly usable?"
- "Did you have to verify anything manually?"
- "If doing it again, which step would you change first?"

### 9.3. Neutral Probes

Use follow-up prompts:
- "Can you share the most recent example?"
- "What happened right before that?"
- "What approaches did you try?"
- "What signal did you use to decide?"
- "Were there other cases?"

Avoid:
- "Did you find the portal hard to use?"
- "Do you agree this template is great?"
- "Is the platform team slowing you down?"

### 9.4. Ask About Workarounds

Workarounds often tell more than overall ratings:
- Personal spreadsheets?
- Scripts copied from old services?
- Asking a champion to run commands?
- Storing secrets/configs elsewhere?
- Skipping the catalog because data is untrusted?
- Deploying outside the golden path because standard workflows are too slow?

Never ask participants to expose secrets or customer data to prove a workaround.

## 10. Observing Real Tasks

Interviews reveal what participants remember and tell. Observation shows how they actually work.

### 10.1. Task-Based Observation

Example tasks:
- Find an appropriate template for an API service.
- Create a development service.
- Request a database.
- Identify why a deployment is blocked.
- Find the owner and support route for a component.

Ask participants to think aloud about what they are looking for/thinking, without turning observation into an individual test.

### 10.2. Record What Is Observed

- Starting point and navigation path.
- Backtracking.
- Fields left blank or edited repeatedly.
- External docs/tabs/tools opened.
- Asking teammates.
- Error messages and reactions.
- Waiting periods and how users interpret statuses.
- Task outcome and level of help needed.

### 10.3. Separate Observation from Interpretation

| Observation | Interpretation needing verification |
| --- | --- |
| Developer opens 4 doc pages before choosing a template | Catalog discovery may be unclear |
| Developer copies files from an old service | Template may lack needed configuration |
| Developer asks for owner in chat | Catalog ownership may be missing or untrusted |
| Developer refreshes status repeatedly | Progress feedback may be insufficient |
| Developer does not submit request | May lack immediate need, or flow is unclear |

Do not record interpretations as facts before verifying them.

### 10.4. Do Not Observe Unnecessary Sensitive Content

Mask secrets, customer data, unrelated source code, and personal info. Do not record video/audio without consent and policy permission.

## 11. Surveys and Structured Feedback

Surveys are useful when measuring how widespread a theme is across a larger population or tracking trends.

### 11.1. Rating Questions

Example 1–5 scales:
- "I know the next step when a request is blocked."
- "I can find a template that fits my service."
- "I trust the Ready status shown in the portal."
- "I can complete tasks without asking someone else to run actions for me."

Include a "Not applicable / Haven't used" option.

### 11.2. Open-Text Questions

- "Which step caused the most difficulty in your most recent use?"
- "What did you have to do outside the IDP?"
- "What would help you complete the next task independently?"

Keep open-ended questions concise so participants actually respond.

### 11.3. Avoid Leading and Double-Barrelled Questions

Do not ask: "How fast and easy to use is the portal?" because "fast" and "easy to use" are two distinct concepts. Avoid questions nudging users to say the platform is good or bad.

### 11.4. Sampling and Response Bias

Very satisfied or very dissatisfied users may respond disproportionately. Log:
- Who was invited.
- Who responded.
- Response rate.
- Delivery channel.
- Timing relative to journey.
- Missed populations.

Do not treat a low response rate as representative of all developers.

### 11.5. Trigger Surveys at the Right Time

Prompt right after a journey completes or is blocked, while rate-limiting frequency to prevent survey fatigue. Do not prompt after every click.

## 12. Support Themes and Unsolicited Feedback

Support tickets, office hours, retrospectives, and chat intake reveal friction emerging organically.

### 12.1. Categorize by Theme

Examples:
- Access/permissions.
- Template mismatch.
- Catalog ownership.
- CI/bootstrap.
- Provisioning.
- Policy explanations.
- Deployment/health.
- Documentation.
- Ownership/handoffs.
- Missing capabilities.

### 12.2. Tickets Do Not Represent All Demand

Some developers ask in chat or ask peers. Combine ticket themes with manual intervention records, journey events, and research interviews.

### 12.3. Do Not Ingest Raw Conversations by Default

Store necessary categories, reason codes, journey references, and outcomes. Raw text can contain secrets, customer data, or personal details; keep it in source systems under restricted access.

### 12.4. Distinguish Complaints from Root Causes

A ticket may say "portal is slow," while telemetry shows queuing is normal and approval wait dominates. Feedback signals perception; pair it with timelines to find root causes.

## 13. Analyzing Qualitative Data: From Notes to Themes

### 13.1. Prepare the Data

- Strip unnecessary identifying details.
- Attach participant codes/pseudonymous references.
- Note persona/team maturity/capability context.
- Separate quotes, observations, and researcher interpretations.
- Keep source and collection dates.
- Do not put raw transcripts on broad dashboards.

### 13.2. Coding

Tag relevant excerpts:
- "Didn't know where to start" → discovery.
- "Didn't understand why it was denied" → policy clarity.
- "Had to ask someone else to run a script" → manual workaround.
- "Status Ready but app couldn't connect" → state trust/verification.
- "Didn't know who owns the resource" → ownership.

Codes can be inductive (emerging from data) or deductive (from a pre-existing taxonomy).

### 13.3. Developing Themes

A theme should describe a pattern and mechanism, not just repeat a category.

Examples:
- **"Ready does not mean usable"**: developers see control-plane Ready while access bindings are missing and do not know the next step.
- **"Templates exist but are hard to choose"**: multiple similar templates lack service-class metadata and output examples.
- **"The champion becomes a manual API"**: teams depend on one knowledgeable person to perform steps outside the portal.

### 13.4. Evidence Trails

Each theme needs:
- Description.
- Observation/interview evidence.
- Number of participants/cases involved (without inferring prevalence).
- Persona/capability context.
- Counterexamples.
- Links to metrics/timelines.
- Confidence and open questions.

### 13.5. Inter-Rater Review

When multiple researchers code data, jointly review a subset to align the codebook. Disagreements should be discussed and noted; do not force artificial consensus.

## 14. Triangulation: Connecting Metrics and Feedback

Triangulation compares multiple evidence sources to deepen understanding and test explanations.

| Telemetry pattern | Qualitative evidence to seek | Possible interpretation |
| --- | --- | --- |
| High template selection, low completion | Form/validation observation, interviews on template fit | Template picked, but scaffold does not fit |
| TTU p90 rising | Timelines + interviews on slow requests | Queuing, approval, or status/handoff issue |
| Support tickets drop, abandonment rises | Interviews with non-completers, channel coverage | Unmet support demand |
| High adoption, low satisfaction | Observation of power users and new users | Used due to mandate, friction remains |
| Retry rate rising | Error examples and developer workarounds | Unclear errors or non-idempotent operations |
| Low manual intervention, rising policy exceptions | Review exception cases | Automation may be pushing work into exceptions |
| Low portal usage, high API usage | Interviews with automation/platform consumers | Portal is not that persona's primary entry point |
| High completion, low service health | Runtime outcomes and owner interviews | Completion contract is too shallow |

### 14.1. Convergence

If telemetry shows the access step is slow and multiple developers describe waiting for permissions, both sources reinforce the hypothesis that access provisioning is a bottleneck.

### 14.2. Complementarity

Telemetry shows high support rates in new teams; interviews explain they lack vocabulary around ownership. Two sources complement one another without necessarily measuring the exact same thing.

### 14.3. Contradiction

Dashboards show good completion while developers say they still have to ask others for help. Possible reasons:
- Wrong actor attribution.
- Uninstrumented manual interventions.
- Overly weak completion contract.
- Interviewees fall outside the telemetry population.
- Developers are recalling an older incident.
- The dashboard measures a different capability.

Contradiction is a cue to investigate, not a reason to pick whichever source you prefer.

### 14.4. Do Not Force Every Insight into a Number

Needs like trust, mental models, or policy comprehension require qualitative evidence. There is no need to turn every quote into a sentiment score.

## 15. Combining Data Around the Same Journey and Cohort

### 15.1. Journey-Level Joins

Where privacy and data contracts permit, link:
- Journey ID.
- Capability/service class.
- Stage/outcome/duration.
- Support case reference.
- Intervention category.
- Feedback response reference.
- Platform/template version.

You do not need to link real participant identities; pseudonymous journey references suffice.

### 15.2. Cohort-Level Synthesis

If journey-level joining is not feasible, compare at the cohort level:
- Teams onboarded in a quarter.
- Teams using a specific template version.
- Service class.
- Capability.
- Region/tenant.
- Platform release.

State explicitly that this is cohort-level correlation, not individual-level causal proof.

### 15.3. Align Time Windows

Interviews today may describe experiences from six months ago; telemetry measures this week. Ask about the most recent journey and record timestamps. Avoid direct comparisons across mismatched periods.

### 15.4. Do Not Deanonymize Participants via Event IDs

Pseudonymous references exist for controlled research linkage. Never use joins to identify individuals outside stated purposes and consent.

## 16. Case Study: High Template Adoption, Low First-Service Success

**Quantitative signals**
- 70% of eligible developers open the template catalog.
- 52% select a template.
- 31% complete the service-created contract.
- 18% of journeys require a support contact.
- p90 from template selection to service-created is 55 minutes.

**Qualitative research**
- Observed developers picking templates by name, unsure of the difference between "API standard" and "API with worker."
- Forms ask for runtime fields users do not yet know.
- Errors say validation failed without highlighting the field.
- Some teams copy old repositories because templates do not pre-create observability config.

**Synthesis**
- Discovery has good reach, yet template metadata fails to guide proper selection.
- Form validation happens too late.
- Golden paths omit a needed config for one service class.
- Support contacts are a symptom of discovery and template fit, not merely missing docs.

**Product hypothesis**
- Add service-class comparisons and generated-output previews.
- Pre-fill metadata from the catalog.
- Validate fields on input.
- Add an owner-backed observability option to templates.

**Primary metrics**
- Selection-to-service-created completion.
- p90 time to service-created.
- Support contacts per 100 template journeys.

**Guardrails**
- Wrong-template rate.
- Missing owner/security metadata.
- CI/bootstrap failures.
- Policy violations.

These are illustrative examples; percentages are not real IDP benchmarks.

## 17. Case Study: Dashboards Show Good TTU, Yet Developers Distrust Statuses

**Quantitative signals**
- Request-to-Ready p50 fell.
- Request-to-Usable p90 stayed nearly flat.
- Access-binding support contacts increased.
- Some deployments show rollout success while health verification fails.

**Qualitative evidence**
- Developers interpret "Ready" as immediately usable.
- Portal does not distinguish resource created, access bound, and verified.
- Users refresh the portal or ask support because they are unsure of the state.
- Operators use CLI to confirm final state.

**Synthesis**
- Ready metrics do not match the outcome developers expect.
- UI state model and metric contract diverge in semantics.
- Handoffs/verification lack visibility.

**Product hypothesis**
- Surface distinct milestones and next actions.
- Use verified usable events as the end condition.
- Provide links to redacted verification evidence.

**Primary metrics**
- Request-to-Usable p90.
- Time from Ready to Verified.
- Support contacts per 100 requests.
- Status-related repeat contacts.

**Guardrails**
- False usable rate.
- Verification coverage.
- Access policy correctness.

## 18. How Surveys, Interviews, and Telemetry Can Diverge

### 18.1. High Survey Scores with Weak Telemetry

Respondents may be active champions; non-users were not invited; questions measured only general satisfaction; or the survey asked "easy to find the portal" while telemetry measured first-service completion.

### 18.2. Good Telemetry with Negative Interviews

Platform use may be mandated; users may finish via workarounds; metrics may only reflect backend success; or interviewees may have different use cases.

### 18.3. Positive Interviews with Low Usage

Participants may be early adopters; the capability may have infrequent demand; teams may use APIs/CLIs instead of the portal; or onboarding has not rolled out broadly.

### 18.4. How to Handle Divergence

1. Check metric definitions and populations.
2. Check participant sample and response bias.
3. Align capability, persona, and time window.
4. Look for negative cases.
5. Collect targeted additional evidence.
6. State clearly what cannot yet be concluded.

## 19. Turning Insights into Opportunities and Roadmaps

A well-structured insight includes:

- **Evidence:** what was observed/measured?
- **Context:** who, which capability, which journey?
- **Problem:** what work is impeded?
- **Impact:** lost time, higher risk, support load, or eroded trust?
- **Cause hypothesis:** what explains it?
- **Confidence:** is evidence strong or still limited?
- **Opportunity:** what can be changed?
- **Metric:** how do we know it got better?
- **Guardrail:** what must not degrade?
- **Owner:** who owns the next step?

### 19.1. Opportunity Tree

~~~mermaid
flowchart TD
    OUTCOME["Developer completes service journey independently"]
    OUTCOME --> O1["Find the right path"]
    OUTCOME --> O2["Understand requirements"]
    OUTCOME --> O3["Complete safely"]
    OUTCOME --> O4["Know what happened"]
    O1 --> A1["Improve catalog discovery"]
    O1 --> A2["Template comparison"]
    O2 --> A3["Preflight validation"]
    O2 --> A4["Contextual docs"]
    O3 --> A5["Self-service API coverage"]
    O3 --> A6["Policy-aware automation"]
    O4 --> A7["Progress and verification status"]
    O4 --> A8["Owner and next action"]
~~~

### 19.2. Prioritization

Consider:
- Number of affected journeys/teams.
- Severity and frequency.
- Effort/time lost.
- Risk or operational impact.
- Evidence confidence.
- Feasibility/cost.
- Strategic fit and dependencies.

Do not prioritize based on a single memorable quote or one standout metric.

### 19.3. Separate Symptoms and Causes

"High support contacts" is a symptom. "Stale catalog owners causing misrouted requests" is a cause hypothesis. Product backlogs should capture problems and evidence instead of jumping straight to a pre-baked feature.

## 20. Re-Measuring After Improvements

Every change needs:
- Baseline period.
- Target cohort/population.
- Primary outcome metric.
- Diagnostic metrics.
- Guardrails.
- Qualitative follow-up.
- Observation window.
- Decision rule.

### 20.1. Before/After

Before/after comparisons are helpful but vulnerable to seasonality, team mix, release freezes, provider incidents, and onboarding volume. Document concurrent factors.

### 20.2. Staged Rollout or Comparison Groups

Where possible, roll out by team/cohort or compare against a similar group. Pick an appropriate unit to avoid contamination when teams share templates.

### 20.3. Repeat Qualitative Research

Post-change, re-observe the same tasks:
- Do developers pick the right template more accurately?
- Are they still copying configs from other repos?
- Do error messages indicate the next action?
- Do users understand statuses?
- Do they still need operators to do it for them?

### 20.4. Do Not Stop at Launch

An improvement can spark initial adoption while introducing friction weeks later. Continue tracking cohorts and feedback, especially for low-frequency capabilities.

## 21. Qualitative Evidence and Confidence

Not all insights carry equal certainty.

| Evidence level | Example | How to interpret |
| --- | --- | --- |
| Single anecdote | One developer recounts one error | Signal to investigate |
| Repeated theme | Multiple people across teams describe the same issue | Notable qualitative pattern |
| Observed behavior | Task observation repeatedly shows the same friction | Behavioral evidence in context |
| Triangulated | Theme + telemetry/support pattern align | Higher confidence |
| Contradicted | Multiple negative cases or data mismatch | Hypothesis needs refinement |
| Quantified prevalence | Survey/telemetry across proper population | Can estimate rates methodologically |

### 21.1. Do Not Count Quotes as Votes

Five quotes from one workshop do not equal five independent developers. Report participant count, team count, and context; avoid saying "most developers" if the sample does not support it.

### 21.2. Confidence Is Not a Gut Feeling

Record:
- Evidence sources.
- Degree of repetition.
- Participant diversity.
- Telemetry quality.
- Counterexamples.
- Researcher interpretations.
- Open questions.

### 21.3. When More Research Is Needed

If a decision carries high risk and evidence conflicts, do not force a choice. Run targeted follow-up interviews, usability tests, surveys, or instrument a missing event.

## 22. Biases and Limitations to Recognize

### 22.1. Selection Bias

Volunteers may differ from non-participants. Invite diverse groups, report response rates, and never assume samples are representative.

### 22.2. Survivorship Bias

Asking only users who finished journeys misses those who abandoned or failed. Recruit unactivated users and incomplete journeys too.

### 22.3. Recall Bias

Users misremember durations or step order. Use recent timelines and event records as prompts without imposing interpretations.

### 22.4. Social Desirability Bias

Developers may hesitate to criticize the platform or peers. Foster non-evaluative spaces, aggregate feedback, and allow private feedback.

### 22.5. Observer Effect

Users may behave differently when watched. Clarify the goal, keep tasks natural, and check post-session telemetry.

### 22.6. Researcher Confirmation Bias

Researchers may cherry-pick quotes supporting hypotheses. Actively seek negative cases, peer-review codebooks, and store contradicting evidence.

### 22.7. Metric Bias

Events may emit only from the portal while developers use CLIs/APIs. Instrument multiple entry points or scope conclusions to the observed population.

## 23. Privacy and Ethical Developer Research

Internal behavioral data can turn into personal surveillance without a clear purpose.

### 23.1. Purpose Limitation

State clearly that research aims to improve the IDP, workflows, and developer experience. Never use findings to rank productivity, evaluate individual performance, or identify "slow developers."

### 23.2. Informed Participation

Participants need to know:
- Session objective.
- What data is recorded.
- Whether audio/video is recorded.
- Who has access.
- How quotes are attributed/anonymized.
- How to decline or stop anytime.

Follow organizational policies and consent requirements.

### 23.3. Data Minimization

Do not collect:
- Secrets/tokens.
- Customer/production payloads.
- Unrelated source code.
- Raw terminal/chat contents unless required.
- Out-of-scope keystrokes or screen recordings.
- Sensitive HR details not serving research.

### 23.4. Pseudonymization and Aggregation

Use participant codes/pseudonymous references. Dashboards/reports default to aggregating over sufficiently large groups. Strip repo names, customer names, incidents, and identifying details from quotes.

### 23.5. Retention and Access

Raw recordings/transcripts require shorter retention and stricter access than derived themes. Maintain consent, access audits, and deletion policies per internal standards.

### 23.6. Do Not Turn Interviews into Performance Reviews

Direct managers should not use individual answers to evaluate staff. Research reports should discuss systems, processes, and experiences—not rank participants.

## 24. Research Repository and Evidence Management

A research repository can store:
- Research briefs.
- Participant criteria and sampling logs.
- Interview guide/survey versions.
- Sanitized notes/transcripts.
- Codebooks and theme summaries.
- Quantitative queries/metric definitions.
- Triangulation matrices.
- Findings, counterexamples, and confidence.
- Product hypotheses and decisions.
- Follow-up measurements.

### 24.1. Controlled Evidence Linkage

Dashboards, ticket references, and research notes can link via IDs. Viewers see only data suited to their role/purpose. Never put raw support contents into product-wide documents.

### 24.2. Findings Log

A finding should have:
- Finding ID/title.
- Date/cohort.
- Problem statement.
- Evidence summary.
- Participant/context counts.
- Related metrics.
- Confidence.
- Counterevidence.
- Recommended action.
- Owner/status.

### 24.3. Decision Log

Record decisions:
- What was chosen?
- Based on what evidence?
- Why were alternatives deferred?
- Which guardrails must be watched?
- When to revisit?

This prevents repeatedly researching the same questions.

## 25. Dashboards Combining Quantitative and Qualitative Insights

Dashboards should not contain transcripts. They should present metrics alongside controlled theme summaries.

### 25.1. Product Outcomes

- Adoption/activation.
- Journey completion.
- Time-to-usable.
- Repeat use/opportunity adoption.
- Self-service completion.
- Developer satisfaction/task confidence.

### 25.2. Friction Signals

- Funnel drop-off.
- Retry/blocked/unknown.
- Manual assistance.
- Support contacts per 100 journeys.
- Pending age.
- Top reason codes.

### 25.3. Qualitative Themes

- Theme name and summary.
- Capability/persona/cohort.
- Evidence strength/confidence.
- Representative sanitized quote (if permitted).
- Counterexamples.
- Open research questions.

### 25.4. Action Tracking

- Opportunity/initiative.
- Owner.
- Hypothesis.
- Primary metric.
- Guardrails.
- Status and next review.

### 25.5. Example Synthesis Table

| Quantitative signal | Qualitative theme | Opportunity |
| --- | --- | --- |
| High template selection, low create completion | Users cannot tell templates apart | Comparison/preview and recommendation |
| High access support contacts in new teams | Group ownership is unclear | Team-aware access requests and owner routing |
| Long Ready-to-usable delay | Users do not understand access binding pending | Milestone statuses and verification |
| Retries rising in CI bootstrap | Errors lack remediation | Actionable diagnostics and preflight |
| High API adoption, low portal usage | Automation consumers use API directly | API-first docs/SDKs, do not force portal use |

## 26. Research Cadence and Operating Model

### 26.1. Continuous Signals

Monitor telemetry, support themes, and feedback regularly. Use alerts to spot anomalies, without replacing research with dashboards.

### 26.2. Monthly/Quarterly Synthesis

Synthesize:
- Metric trends and cohort shifts.
- Top qualitative themes.
- New/closed opportunities.
- Changes in support demand.
- Experiments and results.
- Unresolved questions.

### 26.3. Research Owners and Stakeholders

Can include:
- Platform product manager: research questions/decisions.
- Developer Experience researcher/designer: interviews/observation.
- Analytics/data: metric quality/cohorts.
- Platform engineers: technical root causes.
- Support/operations: support themes.
- Security/governance: privacy and guardrails.

One person may wear multiple hats on small teams, but responsibilities should stay clear.

### 26.4. Closing the Feedback Loop with Developers

Share:
- What was heard.
- What was verified.
- What will change.
- What cannot be done yet and why.
- When it will be re-measured.

Never promise roadmap items based on a single interview.

## 27. Common Anti-Patterns

| Anti-pattern | Consequence | Improvement |
| --- | --- | --- |
| Looking only at dashboards | Misses root causes | Targeted interviews/observation |
| Listening only to champions | Sample bias | Purposeful/maximum-variation sampling |
| Using quotes as prevalence | Overgeneralization | Population surveys/telemetry |
| Surveys replacing observation | Misses workarounds | Task-based research |
| Asking leading questions | Guided answers | Ask about concrete events |
| Recruiting only active users | Survivorship bias | Include non-adopters/incomplete journeys |
| Picking only worst cases | Misses typical experience | Typical + tail + negative cases |
| Seeking only supporting evidence | Confirmation bias | Record counterexamples |
| Merging metrics from different populations | Wrong conclusions | Align cohort/time/capability |
| Treating sentiment as outcome | Does not prove task success | Pair satisfaction with behavior |
| Counting quotes like votes | Distorted sample size | Count participants and teams |
| Treating tickets as all support | Underestimated demand | Multi-channel themes/interventions |
| Putting transcripts on dashboards | Privacy risk | Sanitized themes |
| Joining events to deanonymize | Purpose violation | Controlled pseudonymous linkage |
| Research without decisions | Wasted time | Decision-linked research briefs |
| Insights jumping straight to features | Fixes wrong symptom | Problem/opportunity/hypothesis |
| Never re-measuring post-launch | Unknown impact | Follow-up metrics + qualitative checks |
| Simple before/after claims causation | Overclaiming | Controls/cohorts/triangulation |
| No evidence trail | Hard to audit/build upon | Findings and decision logs |
| Not replying to developers | Loss of trust | Close the feedback loop |

## 28. Lab Exercise: Combining Telemetry and Feedback at Rental App

**Context:** Rental App's IDP serves 40 teams and 500 developers. During the quarter:
- Team adoption rose from 55% to 68%.
- Service creation completion rose from 62% to 70%.
- Provisioning p90 fell from 32 to 24 minutes.
- Support contacts per 100 journeys fell from 26 to 21.
- However, developer satisfaction with policy clarity dropped from 3.8 to 3.2 out of 5.
- Interviews with 8 developers across 5 teams showed some did not understand why requests were blocked.
- Observation of 4 tasks showed developers frequently opened tickets to ask for owners even though the catalog has an owner field.
- 2 automation teams use the API directly and barely touch the portal.

### 28.1. Task A — Formulate Research Questions

1. Write a research question about policy clarity.
2. Specify the population and capability.
3. State the product decision to support.
4. Select quantitative signals to analyze.
5. Choose the appropriate qualitative method.

### 28.2. Task B — Triangulate

1. Why did support contacts fall while policy clarity satisfaction also fell?
2. What problem does the owner-lookup observation point to?
3. Do the two API-first teams make portal adoption an unsuitable metric for every persona?
4. What negative cases should be sought?
5. What data quality/coverage checks are needed before concluding?

### 28.3. Task C — Research Design

1. Choose explanatory, exploratory, or concurrent design.
2. Build a purposeful sample including active, non-adopter, assisted, and API-first teams.
3. Write 6 neutral interview questions.
4. Write 4 survey items including a "Not applicable" option.
5. Draft an initial codebook for policy clarity, ownership, and support routes.

### 28.4. Task D — Opportunities and Evaluation

1. Create two opportunities from the evidence.
2. Write a hypothesis for policy error messages.
3. Choose primary metrics and guardrails.
4. Propose a staged rollout/experiment unit.
5. Design follow-up interviews/observation.
6. Specify privacy controls and the feedback loop.

### 28.5. Reference Solutions

- Suitable question: "In service creation and provisioning journeys among newly onboarded developers, what makes policy blocks hard to understand and leaves them unsure of the next action?"
- Explanatory sequential fits because telemetry shows falling satisfaction alongside falling support rates; follow up with interviews/observation of blocked and non-contact cases to explain why.
- Falling support contacts do not prove friction fell: developers may be avoiding support, building workarounds, or unaware of help channels. Inspect abandonment, repeat attempts, pending age, and support channel coverage.
- Owner lookup friction shows catalog owner metadata may not surface at the right moment in the journey or may be untrusted/stale.
- API-first teams require capability/API adoption metrics; portal usage does not represent total IDP adoption.
- Negative cases: teams with high policy clarity under the same policy; blocked requests resolved independently by developers; teams with populated owner fields still asking support.
- Opportunity 1: surface policy reasons, missing evidence, and next actions directly on the request. Opportunity 2: surface owner/support routes within catalog/template context.
- Primary metrics can be blocked-to-resolved rate or policy-related support contacts per 100 eligible journeys; guardrails include policy bypasses, incorrect approvals, security findings, and abandonment.
- Rollout unit can be teams if workflows/docs are shared; follow-up task observation and interviews confirm mental models.
- Use participant codes, sanitized quotes, aggregate reports, access-limited raw notes, and never use data for individual ranking.

## 29. Self-Check Questions

**Question 1.** What questions does telemetry typically answer?  
**Answer:** What happens, how much, where, and how it changes.

**Question 2.** What do interviews typically help answer?  
**Answer:** Why, how, and in what context behaviors occur.

**Question 3.** Can prevalence be inferred from 5 interviews?  
**Answer:** No. Interviews provide depth, not statistical representativeness on their own.

**Question 4.** Does a funnel drop-off prove root cause?  
**Answer:** No. It points to where to investigate.

**Question 5.** What does explanatory sequential start with?  
**Answer:** Quantitative analysis followed by qualitative research to explain patterns.

**Question 6.** What does exploratory sequential start with?  
**Answer:** Qualitative research to discover themes, followed by broader measurement.

**Question 7.** Why recruit non-adopters?  
**Answer:** To avoid survivorship bias and understand why they have not adopted.

**Question 8.** Why ask about the most recent occurrence instead of "do you like the portal?"  
**Answer:** Concrete behaviors depend less on general impressions and vague recall.

**Question 9.** How do observation and interpretation differ?  
**Answer:** Observation is what was seen; interpretation is an explanation needing verification.

**Question 10.** Should raw chat transcripts be ingested into analytics?  
**Answer:** Not by default; use minimal metadata/reason codes and restricted access.

**Question 11.** Does triangulation mean every source must agree?  
**Answer:** No. Sources can converge, complement, or contradict.

**Question 12.** What if dashboards look good while interviews are negative?  
**Answer:** Check metric contracts, populations, attribution, and workarounds.

**Question 13.** Do high survey scores prove task success?  
**Answer:** No. Pair them with behavioral/task completion evidence.

**Question 14.** Why seek negative cases?  
**Answer:** To challenge hypotheses and avoid confirmation bias.

**Question 15.** Should quotes be counted like votes?  
**Answer:** No. Report participant/team counts and context.

**Question 16.** What evidence trail does a theme need?  
**Answer:** Sources, participants/contexts, metric links, counterexamples, and confidence.

**Question 17.** Should research insights jump straight to features?  
**Answer:** No. Define the problem, opportunity, and hypothesis first.

**Question 18.** How should post-launch improvements be evaluated?  
**Answer:** Baseline, primary metrics, guardrails, cohorts/experiments, and qualitative follow-ups.

**Question 19.** Should research be used to rank developers?  
**Answer:** No. Use it to improve systems and experiences.

**Question 20.** Why close the feedback loop?  
**Answer:** So developers know their feedback was understood, decided upon, and acted on.

## 30. Checklist for Combining Usage Data and Qualitative Feedback

- [ ] Research questions tie to concrete product decisions.
- [ ] Quantitative and qualitative methods are selected to fit the question.
- [ ] Population, capability, cohort, and time window are defined.
- [ ] Metric definitions/denominators/data quality are verified.
- [ ] Active users, non-adopters, incomplete, and assisted journeys are included where relevant.
- [ ] Sampling is purposeful and spans diverse personas/team maturity.
- [ ] Negative cases are actively sought.
- [ ] Interview guides ask about recent events and use neutral probes.
- [ ] Surveys avoid leading/double-barrelled questions and include "Not applicable."
- [ ] Observations separate facts from interpretations.
- [ ] Support themes are not treated as the entirety of support demand.
- [ ] Qualitative coding has a codebook, themes, and evidence trails.
- [ ] Findings include participant/context counts, confidence, and counterexamples.
- [ ] Triangulation records convergence, complementarity, and contradiction.
- [ ] Journey/cohort linkage uses pseudonymous IDs and follows stated purpose.
- [ ] Insights translate into problems/opportunities/hypotheses.
- [ ] Primary metrics and guardrails are defined before experiments.
- [ ] Follow-up research checks actual behavior after changes.
- [ ] Privacy, consent, minimization, access, and retention are enforced.
- [ ] Research reports do not rank individuals or publish identifiable quotes.
- [ ] Findings/decision logs have owners and statuses.
- [ ] The feedback loop is closed with developers/teams.
- [ ] Conclusions distinguish evidence, interpretation, and assumptions.
- [ ] STEP 4/readback does not equate to deployed research or academic QA.

## 31. Summary

**Combining usage data with qualitative developer feedback** gives an IDP team visibility into both outcomes and the experiences producing them. Telemetry measures adoption, funnels, completion, time-to-usable, retries, and support signals. Interviews, observation, surveys, and support themes explain mental models, expectations, workarounds, policy clarity, and why developers need help.

An effective approach starts with a decision-linked research question. Pick the right design: data first to find patterns, listening first to explore needs, or concurrent collection to cross-check. Recruit active users, non-adopters, assisted journeys, and negative cases. Analyze qualitative data with codebooks and evidence trails; triangulate when sources converge, complement, or contradict. Never infer prevalence from a few quotes and never treat dashboards alone as causal proof.

Insights only create value when turned into opportunities, hypotheses, owners, primary metrics, and guardrails. After making improvements, re-measure with appropriate cohorts/experiments and return to developers to verify the experience. Protect privacy, collect only necessary data, and never turn research into an individual evaluation tool.

When the service catalog, templates, self-service APIs, and workflows emit meaningful telemetry; platform teams listen to developers in context; analytics check cohorts and data quality; and research converts themes into verifiable actions, **the Internal Developer Platform becomes an internal product improved by both real behavior and the lived experience of its users**.
