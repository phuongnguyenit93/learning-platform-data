# Gathering Feedback Through Interviews, Observation, and Usage Data

## 1. Why Does an Internal Developer Platform Need Continuous User Research?

An **Internal Developer Platform (IDP)** is an **internal product** that helps developers create services, request resources, deploy applications, and operate them via *golden paths*. Common capabilities include a **service catalog, software templates, self-service APIs, CI/CD integration, policy/guardrails, and observability**. However, the mere existence of these capabilities does not prove users are working effectively.

For instance, a dashboard reports that 90% of service creation requests via the portal return success. That number does not tell you:

- Did developers find the right template for their workload?
- Does the generated service actually run and deploy, or require manual config edits?
- Did users hit errors, ask in chat, or ask a platform engineer for help?
- Did non-users of the portal give up, lack permissions, or use personal scripts?
- After initialization, does the service have a compliant owner, alerts, and operating mechanisms?

To get the full picture, the platform team must combine three lenses:

1. **Interviews:** understand what outcomes users are trying to achieve, why they choose their current approach, and what builds or erodes trust in the platform.
2. **Observation:** see the real sequence of steps, context switches, errors stumbled upon, help requests, and workarounds users may forget or omit.
3. **Usage data:** understand what happens at scale, step frequencies and durations, error distributions, and completion outcomes.

No single method is self-sufficient. Interviews can be imprecise about durations; observation can alter participant behavior; telemetry can reveal a pattern without explaining why. Combining all three turns scattered feedback into **evidence-backed product decisions**.

After this lesson, learners can plan research for a developer job, conduct structured interviews and observations, design appropriate event telemetry, analyze and triangulate evidence, and turn findings into improvement hypotheses with success criteria and safety guardrails.

## 2. Feedback Is More Than an Opinion or Satisfaction Score

Feedback comes in many forms, and you must distinguish **what users say**, **what they do**, and **what systems measure**.

| Signal Type | Example | What It Helps Answer | Limitations |
| --- | --- | --- | --- |
| Stated opinion | "Creating a new service is hard" | Sentiment, context, and motivations | Easily skewed by recent events |
| Observed behavior | User opens five pages looking for how to provision a secret | Actual steps and context-switching points | Small sample; may be influenced by observer |
| Event data | Many sessions end right after template selection | Rates, distributions, trends, drop-off points | Does not explain reasons on its own |
| Support requests | Ticket "No permission to deploy to staging" | Where help is needed and common error types | Excludes users who quit without opening a ticket |
| Post-task feedback | "I knew the next step but didn't know who was approving" | Immediate post-experience assessment | Respondents may differ from silent users |
| Job outcome | Service deployed successfully with owner/telemetry | End-to-end value delivered | Requires properly defined completion milestones |

A user saying "we need another tool" is valuable data, yet it is a **solution proposal**. Research must dig into **Jobs-to-be-Done (JTBD)**: when the job arises, the desired outcome, technical context, permission constraints, policies, and blocking steps.

A JTBD statement can read:

> **When** the team starts a new HTTP API, **I want** an organization-standard service running in a test environment, **so I can** write business features without manually wiring pipelines, permissions, and observability.

From here, the research question is no longer "which portal do you prefer?" but **whether users achieve that outcome, why or why not, and what must change**.

## 3. Start with Clear Research Questions and Hypotheses

Before choosing collection techniques, define the **product decision** the research will inform. Otherwise, the platform team may gather heaps of feedback yet struggle to decide what to do.

### 3.1. From Broad Problem to Answerable Questions

| Stated Problem | Useful Research Question | Evidence to Collect |
| --- | --- | --- |
| "Developers rarely use golden paths" | Which eligible groups don't use them, at which step do they exit the path, and why? | Interviews with non-users, observation, cohort funnels |
| "Creating a database takes too long" | How much time is spent waiting for approval, provisioning, and connection testing? What causes the wait? | Journeys, tickets, provisioning timestamps, interviews |
| "Catalog is hard to use" | Are users usually looking for owners, docs, or runbooks? Do they find accurate info? | Search task observation, click/search events, metadata accuracy |
| "Templates fail often" | On which workload types and template versions do errors occur, and how do users fix them? | Pipeline runs, error events, walkthroughs, tickets |
| "Platform team handles too much support" | Which tasks drive repeat support, and is the cause missing guidance or missing self-service capabilities? | Ticket categorization, interviews, telemetry |

Example initial hypothesis: "Newcomers don't use standard templates because they don't know which type to pick." This is a hypothesis **to test**, not a conclusion. Data may show they know the template yet lack repository creation permissions, or the template fails to fit their workload.

### 3.2. Defining the Unit of Measurement: One End-to-End Job

For an IDP, the meaningful endpoint is usually **a completed and verified job**, not merely a successful UI action.

| Job | Start | Endpoint to Verify |
| --- | --- | --- |
| Create service | Developer starts creating a service for a specific workload | Service has an owner, runs/deploys in the target environment, and has required operational signals |
| Provision database | User submits a valid request | Resource is provisioned per policy and the application passes a connection test |
| Deploy change | Eligible change enters deployment workflow | Target version runs and passes post-deploy verification |
| Find owner in incident | On-call responder starts identifying service accountability | Current owner and valid contact/runbook path are found |
| Handle pipeline error | User encounters a failed run | Understands error, takes appropriate fix action, and gets a verified rerun result |

Measuring only up to when an API returns **accepted** or a repository is created can miss the hardest parts of the journey.

### 3.3. Writing a Concise Research Plan

Before collecting data, a plan should document:

1. **Decision goal:** which capability to improve or which hypothesis to rule out.
2. **JTBD / job:** what users do, start milestones, and completion milestones.
3. **Target segment:** roles, experience levels, workload types, environments, and risk levels.
4. **Research questions:** unknowns that interviews, observation, and telemetry must answer.
5. **Methods and sample:** participants, channels, data sources, and observation window.
6. **Evidence criteria:** what lets us trust a finding and what requires further validation.
7. **Participant protections:** privacy, sensitive data handling, purpose, and retention limits.
8. **Outputs:** insights, confidence levels, prioritized opportunities, and next experiment.

This plan does not need to be long, yet aligning on it upfront lowers the risk of cherry-picking examples supporting a tool the platform team already favors.

## 4. Recruiting Participants: Researching the Right People in the Right Context

"Developers" are not a homogeneous group. Someone receiving a new service, someone maintaining production, and a platform engineer calling APIs in bulk can have wildly different experiences even though all write code.

### 4.1. Useful Segmentation Dimensions

| Dimension | Values to Consider | Why It Matters |
| --- | --- | --- |
| IDP experience | Non-user, first-time user, familiar, automated user | Differences in discoverability and execution |
| Role | Developer, tech lead, SRE, security, platform | Different goals, permissions, and accountability |
| Workload | HTTP API, worker, batch, streaming, data/ML | Templates, infrastructure, and policies may differ |
| Lifecycle stage | Initialization, development, release, operations, decommissioning | Experience does not end at repository creation |
| Environment & risk | Sandbox, staging, sensitive production | Quota, approval, and audit constraints differ |
| Usage channel | Portal, CLI, API, pipeline, tickets, personal scripts | Non-portal users also experience friction |
| Outcome behavior | Succeeded, failed, abandoned, used workaround | Surveying only successes skews results |

Recruit intentionally to **cover contexts that influence design decisions**, without inventing personas for every combination. A small diverse group provides deep exploratory insight, though not statistical representativeness for the whole organization; estimating prevalence and rates requires appropriate sampling and quantitative methods.

### 4.2. Avoiding Sampling Biases

- **Interviewing only enthusiasts:** they may have already overcome obstacles and learned shortcuts.
- **Interviewing only ticket submitters:** misses self-solvers and people who gave up.
- **Asking only portal users:** misses needs of CLI/API users or people refusing to adopt.
- **Inviting only platform team members:** easily underestimates difficulties for users lacking insider knowledge.
- **Asking only newcomers:** misses perspectives on automation, upgrades, and long-term operations.
- **Selecting only standard workloads:** may miss valid exceptions needing a clear path.

Record how many were invited, participated, declined, and which groups were unreachable. Do not treat interview count as the sole quality metric; what matters is **whether topics have sufficiently diverse evidence to inform decisions**.

## 5. Structured Interviews: Hear Job Stories, Not Feature Wishlists

Interviews uncover **goals, motivations, context, pain points, and how users improvise**. For an IDP, interviewing around a concrete recent event yields far better data than asking "what do you think the portal needs?".

### 5.1. Preparation

Before the session, researchers should:

- Know the target JTBD and participant segment without assuming a solution.
- Prepare a **discussion guide** with core questions and probes.
- Ask permission to take notes/record per internal policy; state purpose and data usage clearly.
- If viewing pipelines/tickets/logs, ask to mask secrets, customer data, and sensitive info.
- Have a moderator and a notetaker when feasible; avoid crowding the session with observers who make participants self-conscious.
- Dedicate time to walking through real events rather than debating hypothetical future features.

Do not make the interview feel like a developer competency test. The researcher is evaluating product experience and the work system.

### 5.2. Reference Interview Script

| Phase | Open Question | Purpose |
| --- | --- | --- |
| Context | "What do you typically do with the platform? Which workloads?" | Understand role and frequency |
| Recent case | "When was the last time you created a service or provisioned a resource?" | Anchor on a real event |
| Desired outcome | "When you started, what were you trying to finish?" | Identify JTBD and endpoint |
| Journey | "Which steps did you go through from start to finish?" | Reconstruct actual workflow |
| Obstacles | "Where did you have to stop, ask around, or redo work?" | Spot bottlenecks and handoffs |
| Workarounds | "Did you use custom scripts, copy old repos, or message anyone?" | Uncover unsupported needs |
| Outcome | "How did you know the job succeeded?" | Identify verification criteria |
| Solutions | "If one thing could be fixed, what would make the job easier?" | Gather solution hypotheses after understanding the problem |
| Wrap-up | "Did I capture this right? Anything important we missed?" | Validate interpretations |

### 5.3. Probing Without Leading

When hearing "the pipeline is terrible," follow up with:

1. "When was the last time that happened?"
2. "What did the error message say? How did you interpret it?"
3. "What step did you try next?"
4. "Did you ask anyone for help? What did they do?"
5. "When did you consider the fix complete?"

Avoid questions like "if you used tool X it would've been fine, right?". When users suggest a tool, ask **what situation led them to pick that solution and what outcome they expected**, before discussing options.

### 5.4. Recording Evidence Accurately

Do not merge user statements, observations, and researcher interpretations into a single "fact."

| Field | Example |
| --- | --- |
| Participant & context | New developer, first time creating a staging API |
| Key quote | "I didn't know which templates were still supported" |
| Reported event | Used an old repository to copy CI configuration |
| Researcher inference | Template discoverability and maintenance signaling may be weak |
| Evidence to cross-check | Template selection events, catalog links, build errors |
| Open questions | Are templates missing, hard to find, or mismatched to workload? |

Use concise, necessary quotes; preserve verbatim phrasing when permitted rather than paraphrasing opinions as exact participant quotes.

## 6. Task Observation: Watching Users Interact with Real Systems

Observation (*shadowing / contextual inquiry / usability testing*) uncovers steps users treat as "obvious" and skip mentioning in interviews: copying commands from chat, editing undocumented config files, looking for secrets in the wrong place, waiting on permissions without knowing who approves.

### 6.1. Three Forms of Observation

| Format | How It Is Organized | When to Use |
| --- | --- | --- |
| **Live work observation (shadowing)** | Participant does regular work; researcher logs context and asks questions post-action | Need to understand real processes, off-IDP tools, handoffs |
| **Contextual task walkthrough** | User replays a recent event and explains choices | Impractical to observe live or task is rare |
| **Task-based usability testing** | Give a scenario and goal, ask user to complete it using current version/prototype | Need to see if newcomers can self-discover and finish |

In testing, state the **goal** such as "create an HTTP API deployable to staging" instead of instructing "click the Create Service button in the top right." If the researcher steers them, self-service capability will be overestimated.

### 6.2. Step-by-Step Observation Protocol

1. **Set task and boundaries:** goal, current permissions, test environment, allowed operations.
2. **State safety rules:** never ask for passwords/tokens; mask customer data and sensitive screens.
3. **Observe actions:** record steps, timestamps, pages/tools, confusion points, errors, and context switches.
4. **Ask brief prompts only when needed:** "What are you looking for?"; avoid explaining or steering during measurement.
5. **Let users troubleshoot:** note when they consult docs, ask for help, quit, or use workarounds.
6. **Brief post-task debrief:** probe unclear decisions, confidence level, and steps they found unusual.
7. **Flag observer intervention:** wherever the facilitator stepped in, do not count the task as independently completed.

You can invite participants to *think aloud* to reveal reasoning, though speaking while working alters speed and behavior; record test conditions explicitly, especially when comparing durations.

### 6.3. Observation Log Table

Illustrative example for a service creation scenario:

| Milestone / Activity | What the User Did | Observation Signal | Follow-Up Question |
| --- | --- | --- | --- |
| Find starting point | Opened wiki and searched "new API" | Did not realize catalog hosts templates | Is there a discoverability gap? |
| Choose template | Read two templates with similar names | Unsure which one is still supported | Are template owner/version clear? |
| Run repo creation | Form reported missing permission | Switched to chat message | Does error give remediation or owner? |
| Run pipeline | Build passed, deploy failed | Searched multiple unlinked logs | Does pipeline return contextual errors? |
| Completion | Repo exists but no staging endpoint yet | User said "good enough for now" | Is definition of done misaligned? |

**Observation differs from interpretation:** "user switched to chat" is behavior; "because the portal isn't useful" is a hypothesis to test. Logging separately prevents premature conclusions.

### 6.4. Measuring During Observation

An observation session can record:

- **Task completion rate:** independent, assisted, failed, or abandoned.
- **Time from start to verified outcome**, noting uncontrollable wait intervals.
- **Count of context switches**, repeated steps, errors, permission requests, and help lookups.
- **Entry-point findability**, status clarity, and participant confidence.
- **Test conditions**, experience level, permitted workarounds, and observer effect.

A handful of observation sessions provide **depth of understanding**, not company-wide error rates. Use telemetry to gauge how widespread an issue is.

## 7. Usage Data: Measuring Journeys Instead of Counting Clicks

IDP **product analytics** should reflect jobs-to-be-done. Do not measure only portal opens, repository creations, or API requests. Those are **activity metrics**; platform value appears when developers achieve outcomes with appropriate autonomy, speed, reliability, and safety.

### 7.1. Designing Event Chains Tied to Jobs

For the JTBD "create a new HTTP API on staging," instrument the journey:

~~~mermaid
flowchart TD
    A[Job starts: user wants to create HTTP API] --> B[Discover and choose template]
    B --> C[Register service and owner]
    C --> D[Initialize repository and pipeline]
    D --> E[Run build, tests, and policy checks]
    E --> F[Deploy to staging]
    F --> G[Verify endpoint and telemetry]
    G --> H[Job complete]
    B --> X[Wait / abandon / exit path]
    C --> X
    D --> X
    E --> X
    F --> X
    F --> Y[Detect error and retry]
    Y --> E
~~~

Each step needs **start**, **end/state transition**, and **error/wait reason** events where relevant. You do not need an event for every click; instrument only milestones required for research and operational questions.

| Sample Event | Meaning | Key Check |
| --- | --- | --- |
| **service_creation_started** | Service creation job started | Originated from portal, CLI, or API? |
| **template_selected** | User chose a specific template | Which template/version, matching which workload? |
| **repository_created** | Source code initialized | Does it have service ID and owner? |
| **pipeline_validation_failed** | Build/test/policy check failed | Which error code, which step, self-fixable? |
| **deployment_started** | Deployment to target environment triggered | Who/what is accountable, valid permissions? |
| **deployment_verified** | Workload running and passed end-to-end checks | Not merely HTTP 202 or "submitted" status |
| **service_creation_completed** | Job completed per shared definition | Has mandatory owner and operational signals? |
| **service_creation_abandoned** | User canceled or dropped the workflow | Explicit reason or inferred via timeout? |

**Note:** A service may be initialized via API without ever opening the portal. To study platform-wide adoption, combine traces across portal, CLI, API, CI/CD, and provisioning systems. Instrumenting only the portal makes other flows "disappear" from reports.

### 7.2. Designing the Event Data Model

An illustrative telemetry event:

~~~json
{
  "event_id": "evt-7821",
  "event_type": "deployment_verified",
  "occurred_at": "2026-11-17T03:12:00Z",
  "case_id": "job-291",
  "service_id": "billing-api",
  "workload_type": "http-api",
  "environment": "staging",
  "entry_channel": "portal",
  "template_id": "http-service",
  "template_version": "2.3.0",
  "developer_segment": "first-time-user",
  "outcome": "success",
  "error_code": null,
  "correlation_id": "trace-3d11",
  "schema_version": 1
}
~~~

This is an **example schema for learning**, not a mandatory IDP API/telemetry format.

Key fields:

- **event_id:** unique event identifier for deduplication.
- **case_id / job_id:** links all steps of **one user job**, across multiple requests.
- **occurred_at:** timestamp when it happened, consistent time zone; distinct from warehouse ingestion time.
- **event_type / outcome / error_code:** describe states and reasons with clear conventions.
- **service_id, workload_type, environment:** segment tasks by context.
- **entry_channel / template_version:** see where users enter and which version causes friction.
- **schema_version:** supports evolving event contracts.

Never put tokens, private keys, secrets, sensitive config contents, source code, or customer data into telemetry. When segmenting user groups, prefer **group labels or access-controlled pseudonymous IDs**; do not build individual performance trackers.

### 7.3. Data Quality Matters More Than Pretty Dashboards

Accurate reporting requires:

1. **Stable event definitions:** does "completed" in the portal mean the same as "completed" in the API?
2. **Cross-system correlation:** the same case ID carries through templates, CI/CD, provisioning, and verification.
3. **Separating retries from new cases:** one developer deploying three times must not automatically count as three jobs.
4. **Recording failures and abandonments:** emitting only success events inflates completion rates.
5. **Handling duplicate, late, missing, or out-of-order events:** have checks and reprocessing.
6. **Isolating open jobs:** unfinished does not equal failed or abandoned.
7. **Access control and retention limits:** research data is restricted internal usage data.
8. **Reconciling with operational sources:** verified deployment counts should align fundamentally with pipeline/service inventories.

For example, when a browser closes mid-journey, lacking an "abandoned" event does not prove the user finished via another channel. Apply timeout rules marked as **inferred**, or correlate further with API/CI/CD before classifying.

## 8. Building Metrics That Answer the Right Research Questions

For an IDP, combine **task outcomes**, **experience**, **targeted usage**, and **guardrails**.

| Research Question | Suggested Metric | How to Interpret |
| --- | --- | --- |
| Did users finish the job? | Task completion rate, first-pass success | "Completed" must mean a usable result |
| How far did users get on their own? | Self-service completion rate, help request count | Clearly define what counts as "manual intervention" |
| How long did the job take? | P50/P90 end-to-end lead time | Measure human waits, system waits, and verification |
| Which step sees drop-offs? | Funnel by event and cohort | A large drop-off step does not identify cause on its own |
| Which errors repeat? | Share of cases hitting error codes, retries/case | Distinguish per-request errors from per-job errors |
| Which segment is underserved? | Outcomes by experience, workload, entry channel | Control for difficulty and policies when comparing |
| Is the standard path chosen? | Share of **eligible** cases using the golden path | Do not force exceptions into the denominator |
| Did platform reduce burden? | Tickets per 100 valid tasks, manual support hours | Measure work shifted to SRE/security too |
| Is safety maintained? | Policy violations, orphaned resources, deployment failures | Must be evaluated alongside speed metrics |
| How do users feel? | Post-task ease score, post-task comments | Combine with behavior and response rates |

**Task completion rate** can be defined as:

\[
\text{Completion rate} =
\frac{\text{cases completed per agreed criteria}}
{\text{valid started cases in cohort and observation window}}
\]

Example: out of 40 eligible jobs that ended or reached evaluation maturity, 30 succeeded, 6 failed, and 4 were abandoned. Completion rate = 30/40 = **75%**, provided all 40 cases belong in the valid denominator per published rules. If some cases are still running, handle them separately rather than defaulting them to failures.

**Self-service completion rate** = cases achieving the outcome without manual intervention outside the defined workflow / self-service eligible cases under the same sampling rule.

Portal login rates, repository counts, or API call counts are usage or operational metrics; they do not replace **job outcomes**.

### 8.1. Funnels Must Track the Same Cases

Suppose data covers 40 cases:

| Milestone | Cases Reaching Milestone | Share of Started Cases |
| --- | ---: | ---: |
| Started service creation | 40 | 100% |
| Selected template | 38 | 95% |
| Repository created | 36 | 90% |
| Staging deploy succeeded | 32 | 80% |
| Verified service meets completion criteria | 30 | 75% |

This **hypothetical** table tracks progression of the same cohort. Two cases that created repositories without verified deployments might be waiting, failed, or abandoned: extra data is needed to classify them. Also account for cases using CLI/API paths that skip the portal template page.

Every funnel step needs **entry definitions, case selection rules, conversion windows, and alternative-branch handling**. Otherwise, UI changes can shift numbers simply because events fire elsewhere.

### 8.2. Segment and Avoid Letting Averages Mask Problems

A golden path may have a P50 first deploy of 20 minutes yet a P90 of 4 hours because newcomers wait on permissions. Instead of reporting only "average 45 minutes," break down by:

- New vs. repeat users, teams, and relevant workload types.
- Production vs. staging or differing policies.
- Template/version, portal/CLI/API, first-time vs. recurring tasks.
- Succeeded, failed, abandoned, open, and assisted cases.

Never use small-group breakdowns to label individual capability. The goal is identifying **product conditions creating friction**, not ranking employees.

### 8.3. Example Query to Check Case-Level Events

Suppose there is a **normalized events** table with columns **case_id, event_type, occurred_at**, where one case may emit multiple events of the same type and all flows share the case ID. The following PostgreSQL query counts cases having both a start event and a completion event, starting within a given time range:

~~~sql
WITH started_cases AS (
    SELECT
        case_id,
        MIN(occurred_at) AS started_at
    FROM idp_events
    WHERE event_type = 'service_creation_started'
    GROUP BY case_id
),
eligible_cases AS (
    SELECT case_id, started_at
    FROM started_cases
    WHERE started_at >= TIMESTAMPTZ '2026-11-01 00:00:00+00'
      AND started_at <  TIMESTAMPTZ '2026-12-01 00:00:00+00'
),
completed_cases AS (
    SELECT DISTINCT
        e.case_id
    FROM idp_events AS e
    JOIN eligible_cases AS c ON c.case_id = e.case_id
    WHERE e.event_type = 'service_creation_completed'
      AND e.occurred_at >= c.started_at
      AND e.occurred_at < c.started_at + INTERVAL '14 days'
)
SELECT
    COUNT(*) AS started_cases,
    COUNT(done.case_id) AS completed_cases,
    ROUND(
        100.0 * COUNT(done.case_id) / NULLIF(COUNT(*), 0),
        1
    ) AS completion_percent
FROM eligible_cases AS started
LEFT JOIN completed_cases AS done ON done.case_id = started.case_id;
~~~

**Assumptions and limitations:** the query assumes the completion event aligns with the JTBD, a 14-day conversion window, and data already deduplicated/cleaned for late arrivals. It does not automatically filter invalid cases, environments, exceptions, cancellations, or open workflows; real rates require those filters per a **measurement plan**. If at reporting time fewer than 14 days have elapsed for the newest cases, those cases are **right-censored** and rate comparisons may skew. This example is didactic and should not be run directly on organizational data without confirming schemas.

## 9. Gathering Feedback Right Inside the Usage Experience

Beyond periodic interviews, an IDP can collect feedback **right at completion or when hitting an obstacle**. This yields fresher recall and ties comments to a concrete task.

### 9.1. Appropriate Trigger Points

- After finishing service creation, resource provisioning, or deployment: ask whether the task met the goal and which step was hardest.
- After an error the user tried to self-fix: ask whether the message guided them to the right next action.
- When a user actively abandons a task: let them pick a reason from a few options plus an optional note.
- After closing a support ticket: ask whether they could genuinely proceed or only cleared an immediate error.
- During a new golden path pilot: allow feedback tagged with template/version/workload and case ID.

Do not pop up long forms after every action. A single contextual question and a field asking "did anything prevent you from completing?" usually outperform dense surveys.

### 9.2. Short Post-Task Questions

| When to Ask | Question | Supplemental Data |
| --- | --- | --- |
| Success | "Did you reach your goal without asking someone else for help?" | Yes/no and support type |
| Success | "Which step took the most effort?" | Step, free-text reason |
| Failure | "Did the error message help you know what to do next?" | Clarity rating, error link |
| Abandonment | "What was the main reason you stopped?" | Missing permissions, missing info, wrong workload, error, priority change, other |
| Catalog discovery | "Did you find the information you were looking for?" | Info type and access path |

Watch out for **selection bias**: survey respondents are often unusually pleased or frustrated. Always report response rates, respondent distribution, and behavioral data for the whole cohort; never treat comments from a few individuals as company-wide rates.

### 9.3. Support Channels Are Discovery Sources, Not All Users

Tickets, support chat, and office hours expose recurring errors, missing docs, permission conflicts, or ill-fitting paths. Tag them by:

- JTBD/task, service/workload, environment, and channel.
- Friction step: discovery, template, permissions, provisioning, deploy, observability, decommissioning.
- Verified root cause: metadata, guidance, policy, capacity, technical bug, ownership.
- Outcome status: resolved, workaround, reassigned, abandoned.
- Self-serviceability: self-fixable via docs, requires product fix, or requires an exception.

Do not automatically treat **fewer tickets** as a good product: sometimes users don't know where to file them or have already given up. Check task counts, completion rates, and behavioral observations alongside them.

## 10. Triangulating Three Evidence Sources to Uncover Real Needs

**Triangulation** means checking the same question across multiple independent sources or methods. It is the most crucial part of IDP user research: separating widespread problems, subjective impressions, and measurement limits.

### 10.1. Example Finding Requiring Triangulation

Suppose the platform team investigates why developers fail to finish the service creation path.

| Source | Illustrative Finding | Cautious Interpretation |
| --- | --- | --- |
| Interviews | Newcomers say "I didn't know which template to use" | Could be discoverability or template scope explanation |
| Observation | They try two templates, revert to an old repo, and edit files manually | Path-switching behavior observed; templates may not fit |
| Telemetry | Funnel drops sharply from template selection to repository created | Drop-off at initialization step; unclear if permissions, schema, or confusion |
| Tickets | Several requests mention lacking repo creation permissions | Permissions may be a contributing cause |
| Further check | Events show permission errors cluster among newcomers, while veterans hit template version issues | At least two distinct problems; do not solve with one generic guide |

A strong finding typically has three layers:

1. **Evidence:** what was observed or measured; state source, cohort, and limitations.
2. **Hypothesized explanation:** what mechanism could cause the phenomenon.
3. **Validation action:** which analysis or experiment confirms/refutes that mechanism.

### 10.2. When Sources Appear to Contradict

If interviewees say "nobody uses the catalog" while telemetry logs high open counts, check:

- Did they use the catalog to **finish a job** or open and bounce?
- Are logs counting **page views**, unique users, or cases?
- Could opens come from automation, page reloads, or forced redirects?
- Are the interviewed users representative of frequent users in the data?
- Does "use" in interviews mean **trust and solve the problem**, rather than mere visits?

Neither trust quantitative data blindly because it looks objective, nor trust anecdotes automatically because they sound compelling. Verify **definitions, reliability, scope, and measurement mechanisms** for every source.

### 10.3. Distinguishing Correlation from Causation

For example, after rolling out a new portal, deployment time drops. That is **not enough** to credit the portal alone: concurrently, the organization may have scaled runners, tweaked policies, or shifted workloads. Ways to strengthen inference:

- Compare users of the new feature against eligible non-users when feasible and appropriate.
- Inspect before/after trends using identical definitions and job cohorts.
- Log concurrent changes: on-call staffing, capacity, templates, permissions, policies.
- Read successful and failed cases to check whether the improvement mechanism matches the hypothesis.
- Use controlled trials where operational reality and ethics permit.

When lacking data to prove causation, report an **observed association** and state conclusion limits instead of attributing certainty to one product.

## 11. Synthesizing Findings into Insights and Product Opportunities

After research sessions, the platform team should not dump every complaint verbatim into the backlog. Synthesize notes, group by job, verify impact, and define **problem-solving opportunities**.

### 11.1. Repeatable Synthesis Workflow

1. **Standardize notes:** tag participant ID, cohort, JTBD, timestamp, source, and sharing scope.
2. **Tag meaningful moments:** wait times, errors, self-rescue behavior, context switches, missing permissions, search issues, policy barriers.
3. **Cluster by theme:** e.g., "unknown owner," "cannot pick template," "API says done yet unusable."
4. **Check segment differences:** does it happen only to newcomers or also veterans; how does staging differ from production?
5. **Cross-check telemetry and tickets:** how frequent is this event, at which step, and how long does it last?
6. **Separate observation from hypothesis:** is the cause verified or still speculative?
7. **Write actionable insights:** specify user, context, consequence, and evidence.
8. **Link to opportunities and experiments:** do not pick a tool before understanding the needed capability.

A structured insight statement:

> **For** [user segment], **when** [context], they **encounter** [evidence-backed obstacle], causing [job impact]. **We believe** [cause to verify]; **next we will** [experiment/analysis].

### 11.2. Sample Finding Card

~~~yaml
insight_id: onboarding-template-selection
segment: "Developer creating an HTTP API for the first time"
job: "Create a staging service deployable per standards"
observation: >
  Users take many steps searching for templates, and some fall back
  to copying old repositories before succeeding at initialization.
supporting_evidence:
  - "Event-based interviews from first-time users"
  - "Observation of template selection and repo creation tasks"
  - "Funnel by template, version, and error code"
open_questions:
  - "Is drop-off due to template selection difficulty or missing permissions?"
  - "Which workload types lack template support?"
candidate_opportunities:
  - "Clearly describe scope and owner of each template"
  - "Check permissions before users enter the workflow"
confidence: "Insufficient: needs cohort cross-check"
next_validation: "Observe and analyze more cases across each error branch"
~~~

This is an **illustrative research template**, not an existing system schema. The **confidence** field should reflect evidence richness, collection quality, and consistency rather than assigning false precision to a handful of interviews.

### 11.3. Prioritizing Opportunities by Value, Not the Loudest Voice

| Factor | Evaluation Question |
| --- | --- |
| **Job impact** | How severely does the issue cause abandonment, long waits, errors, or risk? |
| **Reach** | How many users/tasks encounter it, across which cohorts? |
| **Frequency** | Does the job happen daily, or rarely yet critically? |
| **Confidence** | Do independent observations and data back it up? |
| **Addressability** | Is there a feasible reusable capability or process fix? |
| **Cost & operations** | What integration, maintenance, on-call, and support are needed? |
| **Mandatory constraints** | Do security, legal, or policy rules set non-negotiable minimums? |

Never use a scoring formula to dismiss a severe security flaw just because it occurs rarely. For opportunities with weak evidence, **prioritizing a small follow-up study** can beat committing to large product development.

## 12. Turning Feedback into IDP Improvement Experiments

Suppose evidence shows newcomers have to ask the platform team how secrets should be configured. At least three options exist:

1. Fix guidance and error messages right where users get stuck.
2. Update software templates to pre-populate secret references and validation within permitted access.
3. Build a self-service workflow integrating catalog, policies, and secrets manager.

Each option can help to varying degrees. Do not pick the biggest option before knowing where the real friction sits.

### 12.1. Writing an Experiment Hypothesis

Template:

> If [specific change] for [eligible cohort], then [user outcome] will improve, because [mechanism inferred from evidence], while [guardrail metrics] remain acceptable.

Example:

> If we add early permission checks and remediation guidance right when users select a template, first-attempt repository creation success for newcomers will rise because they see prerequisites and fixes upfront, without increasing misgranted permissions or cross-team support escalations.

### 12.2. Defining Measurements Before Release

| Experiment Component | Example |
| --- | --- |
| Target cohort | Developers creating an HTTP API on staging for the first time |
| Baseline | Service creation completion rate, P50/P90 time to verified deploy |
| Intervention | Early permission checks, template scope descriptions, in-workflow error guidance |
| Primary metric | Independent service creation and deployment success rate |
| Secondary metrics | Abandonments, support lookups, time to find template |
| Guardrails | Wrong permissions, policy violations, services lacking owner/alerts |
| Qualitative evidence | Observe newcomers post-change; interview on remaining snags |
| Decision criteria | Does it improve target outcomes without raising risk or support cost? |

Trial with a small group or roll out incrementally. In before/after comparisons, hold constant the job definition, workload types, and observation window; record concurrent changes. With small samples or no control group, state conclusions cautiously.

### 12.3. Closing the Feedback Loop with Users

A trustworthy internal product shows users how their feedback is used. Publish a brief update:

- **What we heard:** newcomers struggled to identify supported templates.
- **What we observed/measured:** post-selection drop-offs and frequent first-run permission errors.
- **What we are testing:** clearer template scope descriptions, early permission checks, and linked guidance.
- **What we will measure:** completion rate, support inquiries, permission errors, and policy compliance.
- **What we still need to verify:** how well templates fit specialized workloads.

Avoid naming individual respondents unnecessarily, and never promise to build every suggested feature. Closing the loop means explaining **what was learned, what was decided, and on what basis**—even when the decision is not to add a tool.

## 13. End-to-End Scenario: Improving the First Service Creation Journey

This section uses **hypothetical numbers to illustrate methodology**; they do not reflect Rental App or any specific real system.

### 13.1. Initial Problem

The platform team hears "the service creation portal is hard to use," while a dashboard shows high repository creation counts. The product team wants to know whether to redesign the portal or fix something else.

**Research question:** "Can new developers create and deploy a staging HTTP API with owner, pipeline, and telemetry via the golden path without manual help? If not, which step blocks them?"

### 13.2. Three Evidence Sources

**Interviews:** several newcomers say they didn't know which template to choose; others picked one, hit permission errors, and asked in chat. Veterans report preferring the CLI because the portal is clunky for repetitive work.

**Observation:** creation sessions show users searching docs outside the portal, pausing to request permissions, then creating a repository successfully yet having no idea how to find the endpoint or dashboard. Log each case with context; do not extrapolate company-wide rates from small sessions.

**Telemetry:** in a hypothetical cohort of 40 cases started within a sufficiently long window, 38 select a template, 36 create a repository, 32 deploy to staging, and 30 achieve verified final outcomes. Remaining cases must be classified as failed, canceled, abandoned, or still open per state data. Thus the maximum verified completion rate from these milestones is **30/40 = 75%**, if all cases are valid and past evaluation maturity.

### 13.3. Analysis and Choices

Together, the data points to at least three opportunities:

| Opportunity | Supporting Evidence | Appropriate Experiment |
| --- | --- | --- |
| Hard to choose templates | Accounts and observations during first-time journeys | Improve workload descriptions, support status, examples, and search |
| Permission errors caught late | Tickets and error events at repo creation step | Check permissions upfront and guide requests to the right owner |
| Job endpoint unclear | Post-repo observations; gap between repo and deploy_verified | Guide deploy path, link endpoints, logs, and dashboards |

Do not jump to "replace the portal" when the main gap is **input contracts and seamless golden path guidance**. However, if discovery issues persist after experiments and data shows users bouncing across too many systems, a better entry point may be warranted.

### 13.4. Re-Measuring After Changes

In the next trial round, keep constant:

- Supported workload types and staging policies.
- Definition from **service creation start** to **verified deploy with complete owner and telemetry**.
- Segments for newcomers/veterans and portal/CLI/API.
- Unassisted completion rate, P50/P90 durations, manual support, and errors.
- Guardrails: no rise in missing owners, wrong permissions, policy gaps, or unoperated services.

If completion rate rises while security tickets spike, investigate **burden shifting** before scaling. If telemetry reports success while interviews reveal users cannot locate endpoints, review the "completed" definition and instrumentation quality.

## 14. Protecting Participants and Internal Data

Developer experience research often touches repositories, production systems, pipelines, account info, and employee workflows. To gather useful data, the platform team must establish clear trust.

### 14.1. Research Design Principles

1. **Purpose transparency:** explain clearly that research improves the IDP, what data is collected, and who can view it.
2. **Minimal collection:** store only what is needed to answer research questions; prefer cohorts and aggregates.
3. **Appropriate consent:** ask permission before recording video/audio, respecting limits set by participants and internal policies.
4. **Separate product feedback from individual appraisal:** never use error counts, slow deploys, or help requests to grade employees.
5. **No secrets collection:** avoid tokens, private keys, passwords, customer data payloads, and credentialed URLs.
6. **Access control and retention:** restrict raw records to researchers; define when to delete or anonymize.
7. **Use safe environments:** test risky operations in authorized sandboxes/staging.
8. **Publish insights responsibly:** blur identifiers in quotes and examples; avoid pinning errors to individuals.

If internal policy bars collecting a data type, use alternatives like aggregated data, walkthroughs reproduced in test environments, or anonymized samples; never bypass access rules in the name of research.

### 14.2. Distinguishing Product Observability from Individual Surveillance

An IDP needs visibility into whether a provisioning workflow fails or waits for approval, without tracking every personal keystroke. Define events around **tasks, states, and outcomes**, tag user segments where appropriate, and restrict identity access. The goal is seeing **which system creates friction**, not hunting down who is slow.

## 15. Making Feedback Loops Part of IDP Operations

Effective user research does not happen just once at platform launch. Needs evolve with team count, workload types, regulations, template versions, and operational experience.

### 15.1. Continuous Feedback Loop

~~~mermaid
flowchart LR
    A[Pick a JTBD and research question] --> B[Interview and observe]
    B --> C[Gather event, support, and in-flow feedback]
    C --> D[Triangulate, synthesize, and check causes]
    D --> E[Prioritize opportunities and experiment]
    E --> F[Measure outcomes, guardrails, and share results]
    F --> A
~~~

### 15.2. Reference Operating Cadence

| Timing | Activity | Output |
| --- | --- | --- |
| When a new need is raised | Event-based interviews and real case review | JTBD, problems to verify |
| During template / golden path pilot | Observe newcomers, read errors, collect post-task feedback | Confusing steps and improvement targets |
| Periodically in operations | Review funnels, lead time, error rates, tickets, and guardrails by cohort | Trends and anomalies to investigate |
| When errors spike or funnel drops | Isolate cohort, inspect traces, call relevant users | Evidence-backed cause hypotheses |
| After each improvement | Compare to baseline, review failed cases, update insights | Decision to keep, fix, expand, or roll back |
| When policies / workloads change | Research impact on affected segments | Updated golden path boundaries and exception workflows |

Adjust cadence to organizational scale and resources; there is no fixed number of interviews or dashboards for every organization.

### 15.3. Who Is Accountable?

- **Platform product owner / product lead:** defines problems, prioritizes research, synthesizes decisions, and closes feedback loops.
- **Platform engineer:** evaluates feasibility, instruments events, analyzes errors, and tests small changes.
- **Developer / SRE / security representatives:** supply context and verify practical constraints.
- **Data / analytics owner (if available):** helps define metrics, audit events, and prevent bias.
- **Service owner:** confirms service success criteria, post-deploy accountability, and fitting policies.

Clear role division prevents everyone from logging feedback while **nobody owns acting on it or communicating outcomes**.

## 16. Common Pitfalls When Gathering Developer Feedback

| Mistake | Consequence | How to Adjust |
| --- | --- | --- |
| Asking only "what features do you want?" | Backlog becomes a tool wishlist | Interview about recent jobs and desired outcomes |
| Asking only existing platform users | Misses non-users, exceptions, and drop-offs | Recruit by behavior and context |
| Treating one complaint as org-wide prevalence | Prioritizes by loudness | Cross-check tickets, events, and other groups |
| Using surveys instead of observation | Misses workarounds and tacit steps | Observe real or controlled simulated journeys |
| Facilitator points users to the right button | Usability test success rate is inflated | Give goals only; log every assisted step |
| Measuring page views instead of success | Portal gets traffic while jobs stay hard | Define end-to-end outcome events |
| Failing to link cases across systems | Skewed funnels; retries counted as new tasks | Use case IDs, event contracts, and data checks |
| Dropping all unfinished work | Only fast successes remain | Report backlogs, open cases, and measurement windows |
| Reporting only averages | Masks long-wait cohorts or newcomer struggles | Inspect P50/P90, distributions, and cohorts |
| Merging behaviors with guessed causes | Chooses wrong solutions | Separate observation, hypothesis, and validation |
| Collecting excessive personal data | Erodes trust, raises privacy risk | Minimize, restrict access, anonymize appropriately |
| Not sharing results back with users | Kills motivation to contribute feedback | Close the loop with decisions and evidence |
| Measuring speed while ignoring policy | Fast self-service raises risk | Always pair primary metrics with guardrails |

## 17. Practice Exercise: Researching IDP Self-Service Experience

**Scenario:** developers complain they need a new tool to provision staging databases. The platform team does not yet know if the issue is the form, permissions, approval waits, lack of capacity, or unclear status.

### 17.1. Tasks

1. Write a JTBD with start and end points: from valid request initiation to when the application **successfully connects** to a policy-compliant database.
2. Identify three cohorts to investigate: new developers, frequent users, and request handlers/approvers; add others if context demands.
3. Prepare at least six interview questions covering a recent case, steps, wait times, information sources, and self-remediation.
4. Observe a resource provisioning run in a test environment; log every step, context switch, error, person asked, and completion milestone.
5. Propose minimal events to measure requests, wait states, provisioning start, provisioning outcome, connection tests, and abandonments.
6. Segment valid cases by environment, profile, permissions, and channel; document unfinished cases and missing data.
7. Write at least two evidence-backed insights with confidence levels and unknowns; do not name tools as premature conclusions.
8. Propose one small improvement experiment, target outcomes, before/after measurements, and guardrails such as quotas, permissions, owner, and audits.
9. Draft a short update for participants: what was learned, what will be tested, and how results will be tracked.

### 17.2. Observation Worksheet Template

| Step | Actor / System | Start / End Milestones | Observed Behavior / Errors | Evidence | Follow-Up Questions |
| --- | --- | --- | --- | --- | --- |
| Submit request | Developer | ... | ... | Event / ticket | Are inputs clear? |
| Permission check | Policy / approver | ... | ... | Audit / status | Why is approval needed? |
| Provision | API / worker | ... | ... | Trace / job | Is it waiting on capacity? |
| Connection test | Developer / workload | ... | ... | Health check / masked logs | Is the output usable? |
| Close job | Workflow / user | ... | ... | Completion event | Are owner, quota, and docs present? |

Ellipses indicate placeholders filled during real research, **not already collected data**.

### 17.3. Finding Synthesis Card Template

| Item | Question to Answer |
| --- | --- |
| User & context | Which segment, workload type, environment, and permissions? |
| JTBD | What job do they need to finish, under what conditions? |
| Observation | What actually occurred in interviews/observations? |
| Telemetry | Frequency, duration, errors, completion, and which cohort? |
| Alignment / divergence | Which sources corroborate or contradict each other? |
| Cause hypothesis | What mechanism explains this, and what remains unproven? |
| Opportunity | Fix steps, discoverability, data, permissions, or platform capability? |
| Experiment | Which small intervention can distinguish alternatives? |
| Outcomes & guardrails | How do we know it improved; which risks must not rise? |

### 17.4. Self-Check Questions

1. Why is a developer saying "the portal is hard to use" insufficient to conclude a new portal is needed?
2. If telemetry logs 1,000 API calls representing only 200 cases, which unit should completion be reported on?
3. Why must non-users and drop-offs be included in the research plan?
4. During observation, when should a facilitator step in, and how does assistance affect measurement?
5. If interviews and dashboards yield conflicting conclusions, which definitions and cohorts must be checked?
6. What makes an appropriate completion criterion for the job "provision a usable database"?
7. How can telemetry capture failures for analysis without logging secrets and excess personal data?
8. How can you prove improving developer experience did not shift extra support load onto SRE or security?

## 18. Checklist Before Turning Findings into Backlog

- [ ] Research questions link to **a clear product decision or JTBD**.
- [ ] Direct users, non-users, and related roles are identified.
- [ ] Evidence comes from **event-based interviews**, not just hypothetical feature asks.
- [ ] **Task observation** or real workflow evidence exists, with observer influence noted.
- [ ] Event telemetry measures **end-to-end jobs**, with case IDs, wait/error states, and completion outcomes.
- [ ] Denominators, cohorts, time windows, and cancellations/open cases are clearly defined.
- [ ] Findings are triangulated across sources; limitations and unverified gaps are stated.
- [ ] **Observations, hypothesized causes, opportunities, and proposed solutions** are separated.
- [ ] Insights specify user, context, impact, evidence sources, and confidence level.
- [ ] A small experiment, baseline, outcome metrics, and **operational/security guardrails** exist.
- [ ] Data is minimally collected, access-controlled, and never used for individual grading.
- [ ] An accountable owner handles decisions, monitors impact, and updates users.

For **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, gathering feedback does not stop at one interview or dashboard. The platform team must combine **what developers say, how they actually work, and what systems record** to understand needs when creating services, provisioning resources, and deploying via golden paths. Those findings guide improvements to the **service catalog, software templates, self-service APIs, guardrails, and platform operations**, while establishing trustworthy measures of **developer experience and completed job outcomes**.
