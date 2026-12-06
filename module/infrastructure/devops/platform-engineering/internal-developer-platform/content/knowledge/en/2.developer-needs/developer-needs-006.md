# Assessing the Complexity Users Must Handle Themselves

## 1. What Does Complexity Mean for Developers?

An **Internal Developer Platform (IDP)** is an internal product that helps developers **create services, provision resources, deploy, and operate applications** through standardized paths. An IDP may offer a **service catalog, software templates, self-service APIs, golden paths, guardrails, and observability**. However, a platform packed with features does not automatically make a user's job simpler.

Imagine the task: "Create a new HTTP API with a database and deploy it to staging." If developers must manually:

- find an actively maintained repository template;
- pick among multiple CI/CD variants without knowing which is supported;
- figure out the right service account, network policy, quota, and secrets;
- ask three teams to provision resources;
- copy monitoring configs from another service;
- hunt for where deployment errors appear and guess the root cause;
- verify security requirements without guidance;

then the organization is requiring them to **assemble extensive platform knowledge themselves** before writing business logic. Each step alone might seem easy to a platform engineer, yet the whole chain breaks developer focus, causes waits, and invites configuration drift.

**The complexity users must handle themselves** is the sum of decisions, knowledge, coordination steps, manual actions, and remediation responsibilities required to reach an outcome. This is an **end-to-end job (Jobs-to-be-Done)** perspective, not merely counting screens or CLI flags.

An IDP's goal is not to make developers ignorant of how systems work. Its goal is to **eliminate accidental complexity that creates no business differentiation, while keeping developers in control of decisions they are accountable for**.

After this lesson, learners can:

1. Classify complexity and determine which parts the platform should absorb.
2. Assess complexity for a specific job and user segment.
3. Gather evidence on cognitive, operational, coordination, and runtime burdens.
4. Design transparent evaluation scales while avoiding treating subjective scores as absolute truth.
5. Prioritize improvements to golden paths, service catalogs, templates, self-service APIs, and guardrails without compromising safety.
6. Re-measure impact to verify whether complexity genuinely dropped or merely shifted to another team.

## 2. Distinguishing Necessary Complexity from Reducible Complexity

Not all complexity is bad. Distributed systems, data transactions, and security requirements impose real constraints. Some decisions must stay with service owners. Conversely, many steps exist only due to missing paths, inconsistent interfaces, or unclear responsibility boundaries.

| Complexity Category | Meaning | Examples | How to Handle |
| --- | --- | --- | --- |
| **Inherent business complexity** | Stems from product or domain requirements | Transaction consistency rules, SLAs, data characteristics | Developers and domain owners understand, choose, and verify |
| **Mandatory operational complexity** | Required for reliability, compliance, and recoverability | Access control, backups, quotas, audits, rollbacks | Platform designs safe defaults while keeping key accountabilities visible |
| **Accidental tool/process complexity** | Caused by missing integration, standards, info, or automation | Re-entering service ID across forms, requesting access via chat, copying configs | Standardize, automate, unify data/contracts, and reduce handoffs |
| **Unnecessary-choice complexity** | Forces users to decide details with nearly equivalent outcomes | Choosing among multiple pipelines with no business difference | Provide sensible defaults and explain exception paths |
| **Poor-observability complexity** | Not knowing what the system is doing or where to fix failures | API reports success yet database is unusable | Clear statuses, actionable error messages, tracing, and end-to-end verification |

When applying this, classify by **the specific cause of each step** rather than labeling an entire technology "unnecessary complexity." Kubernetes, IAM, or CI/CD embody real technical constraints; the question is whether users need to know those internals to finish standard tasks.

### 2.1. Sharing Accountability Instead of Hiding Everything

A good IDP can generate pipelines, dashboards, and permissions from templates, yet developers still need to understand:

- which team owns the service and who is accountable during incidents;
- which data dependencies are critical and what retention/recovery requirements apply;
- what risks a change carries and how to test or roll it back;
- when a workload exceeds golden path scope and requires an exception workflow.

The platform can **hide execution mechanics** while never **hiding decisions that affect business outcomes and accountability**. For instance, enabling policy-compliant backups automatically makes sense; failing to explain recovery expectations or data limits creates a false sense of simplicity.

### 2.2. Same Outcome, Different User Burden

| Job to Achieve | User Bears Full Burden | Appropriate IDP Support |
| --- | --- | --- |
| Have a new service | Pick old repo, edit CI, add owner, register in catalog manually | Choose workload template, generate repo/pipeline/owner, and verify output |
| Add staging database | Read docs, request quota, locate approvers, configure secrets, test connection | Submit request via API contract, verify permissions/quotas, receive status and connection path |
| Deploy safely | Pick commands manually, edit pipeline, guess failed step and rollback | Golden path with tests/policies, clear outcomes, log links, and rollback guide |
| Investigate errors | Ask for owner in chat, open uncorrelated dashboards | Catalog links owner, runbooks, service health, traces, and recent deploys |

In the third column, the platform **still enforces controls**. Complexity drops for developers because recurring technical decisions have contracts and defaults—not because rules were removed.

## 3. Six Dimensions of User Burden

To evaluate consistently, divide issues along the dimensions below. One obstacle may span dimensions, yet avoid double-counting the same phenomenon when summarizing.

| Dimension | What Must Users Actually Do? | Complexity Signals | IDP Capabilities That Help |
| --- | --- | --- | --- |
| **1. Understanding & finding info** | Learn conventions, find docs, understand choices | Not knowing where to start, using stale docs, asking repeatedly | Service catalog, owned docs, contextual search |
| **2. Decisions & configuration** | Pick tech/versions/permissions/limits | Too many options, copy/paste configs, bad defaults | Templates, standard profiles, policy validation |
| **3. Execution & context switching** | Jump across UIs/CLIs/scripts, re-enter data | Many manual steps, hard to automate, lost state | Self-service API, CLI, job-based portal, metadata sync |
| **4. Coordination & waiting** | Find approvers, re-explain needs, chase tickets | Multiple handoffs, unknown owner or progress | Status-tracked workflows, conditional auto-approval |
| **5. Diagnosis & recovery** | Read errors, find logs, retry or roll back | Cryptic errors, missing correlation IDs, needing specialists | Observability, runbooks, actionable errors, safe retries |
| **6. Operations & compliance** | Remember policies, quotas, on-call, backups, lifecycle | Missing guardrails, uneven configs, high recovery cost | Policy as code, owner metadata, scorecards, standard ops |

**Cognitive load** is especially critical in dimensions 1, 2, and 5. It represents the volume of knowledge and decisions developers must hold in working memory to finish a job—distinct from click count or execution duration.

### 3.1. Cognitive Complexity: "What Must I Know Before I Can Act?"

For a standard task like creating a new API, ask:

- How many **non-business decisions** must users make themselves?
- How many systems must they understand to know the next step?
- Can they predict the consequences of choosing a template or profile?
- Does knowledge live only in specialists' heads, or in reliable docs, contracts, and statuses?
- If they make a wrong choice, do they know how to reverse or fix it?

For example, a 40-field service creation form where 30 fields are infra parameters that could default from a standard profile imposes heavier load than a 5-field form that still permits advanced overrides when needed. Yet **fewer fields is not automatically better**: hiding settings that govern cost, security, or availability makes outcomes unpredictable.

### 3.2. Operational Execution Complexity: "How Many Pointless Steps Must I Traverse?"

Useful observations:

- Times the same data (service ID, environment, owner) is re-entered.
- Number of tools or channels crossed for one job.
- Commands/actions that could be standardized and repeated cleanly.
- Reruns triggered because state was unclear.
- Detours into personal scripts or direct messages.

Note: **step count is only a diagnostic metric**. A permission check adding safety should not be labeled waste merely for increasing step count; the target is eliminating non-value-adding steps and slow feedback.

### 3.3. Coordination Complexity: "Who Must Intervene for Me to Proceed?"

A task may involve few clicks yet stall for days across three handoffs. Record **sender, receiver, intake criteria, sent/received/started timestamps, bounce reasons**, and escalation contacts when blocked.

If developers must message a specific platform engineer privately, that is single-person knowledge dependency. If standard requests still require manual approval, determine whether it is an intentional control or a step convertible to automated policy checks.

### 3.4. Failure Complexity: "Can I Find My Own Recovery Path?"

A flow that looks simple when everything succeeds yet breaks down on errors **is not a reliable self-service experience**. Specifically examine:

- Do messages identify the **failing step, affected object, and violated condition**?
- Do they separate user-fixable errors from infrastructure issues needing another owner?
- Is there a correlation ID for support investigations?
- Are idempotent retries, rollbacks, or safe stops supported?
- When outcomes are uncertain (e.g., timeout), can users check whether the resource was created to avoid duplicates?

Recoverability and diagnosability belong in complexity assessments because they often impose heavier burden than rare-error happy paths.

## 4. Bounding the Job to Assess

Assessments must anchor to **a specific job**, not a vague impression that "the platform feels complicated." A basic profile:

| Component | Example: "Create API with Staging Database" |
| --- | --- |
| Target cohort | Application-owning developers; distinguish newcomers from experienced users |
| Trigger | Team has a business need requiring a stateful API |
| End outcome | API running on staging, database connectable, valid owner and observability |
| Mandatory conditions | Tests/policies pass, matching quota, no leaked secrets, complete audit |
| Systems encountered | Templates, repository, pipeline, resource API, IAM, catalog, dashboards |
| Exceptions | Workloads needing custom specs or production environments with extra controls |
| Observation scope | From task start to verified outcome; includes failures and abandonments |

Do not assess complexity only up to "repository created" if users still must manually wire databases and deploy. Nor should you lump widely different risk tiers into one score and claim it represents the whole company.

### 4.1. One Task, Multiple User Groups

For the same database provisioning task, developers want fast connectivity and clear status; SREs need monitoring, recovery, and revocation; security needs least privilege and audit trails; platform engineers need an operable API. Lowering developer complexity must never mean simply **dumping manual checks onto SRE or security teams**.

The unit of analysis should capture both **primary user experience** and **costs and responsibilities across involved teams**. Some work gets absorbed by the platform as automation; include the cost of building, operating, fixing, and governing it when comparing solutions.

## 5. Mapping Journey Decisions and Dependencies

Typical user journeys log steps and timings. To assess complexity, add three dimensions: **which decisions users must make themselves, what they must know to decide, and the consequences if they choose wrong**.

~~~mermaid
flowchart TD
    A[Start: create HTTP API with database] --> B[Select template and configure service]
    B --> C{Know owner, profile, and policy?}
    C -->|No| D[Search docs / ask specialists]
    D --> B
    C -->|Yes| E[Create repository and pipeline]
    E --> F[Register service / request permissions and resources]
    F --> G{Request accepted?}
    G -->|Missing data| H[Fix form / add information]
    H --> F
    G -->|Eligible| I[Provision and connect]
    I --> J[Deploy and check]
    J --> K{Meets policy?}
    K -->|Error| L[Read logs / find owner / remediate]
    L --> J
    K -->|Yes| M[API and database usable, with telemetry]
~~~

Research should trace standard paths, missing-info loops, error branches, and out-of-band work. Demonstrating only a "happy path" with a platform engineer's over-privileged account drastically underestimates real developer complexity.

### 5.1. "Who Must Know and Do What" Table

| Step | Knowledge Developer Must Hold | Decisions Required | Dependencies / Handoffs | Signs Complexity Can Drop |
| --- | --- | --- | --- | --- |
| Pick template | Template names, supported versions, workload requirements | Which template fits the API? | Template owner | Catalog describes scope and defaults clearly |
| Configure | CI, naming, owner, and telemetry conventions | Platform parameters | Repository / pipeline | Standard profiles and validators |
| Provision DB | IAM, quotas, networking, secrets, environments | Valid resource profile and permissions | Platform, security, provisioning | Policy-aware self-service API with status |
| Deploy | Pipelines, environments, check paths | Pick release and verification method | CI/CD, SRE | Golden path with feedback and rollback |
| On error | Error code meanings, logs, accountable teams | Retry, config fix, or escalate? | Related system owners | Contextual errors, runbooks, correlation IDs |
| Post-deploy | Alerts, backups, quotas, owners | Service operating conditions | On-call, security | Linked dashboards, guardrails, and guides |

### 5.2. Separating Lack of Knowledge, Lack of Permissions, and Lack of Capability

Three behaviors look similar yet demand different fixes:

1. User **does not know** how to act: improve discoverability, info, templates, guidance.
2. User **knows but lacks permission**: audit IAM and policies; provide status-tracked access requests or approvals.
3. User **is permitted yet the system lacks support**: add platform capability or capacity; adjust API contracts.

If everything is labeled "developers don't know how to use it," the platform team may churn out docs when the real blocker is permissions or engine gaps.

## 6. Measuring Complexity via Observation, Interviews, and Usage Data

There is no single metric for "complexity." The platform team must combine **user events**, **actual behavior**, and **perceived effort**. Sources may reinforce or contradict one another; contradictions often expose hidden work.

### 6.1. Interviewing Around a Specific Case

Ask questions anchored in **the last time the user did the job**, rather than simply asking "was it hard?":

1. When you started, what outcome did you want and how did you know it was done?
2. Which unfamiliar concepts or systems did you have to learn?
3. Which configuration choices forced you to look things up or ask someone?
4. Which docs did you consult? What made you doubt the answers you found?
5. Which steps did you repeat, copy from elsewhere, or script yourself?
6. When did you wait on permissions, replies, or another system?
7. When errors hit, how did you know whether to fix it yourself or whom to contact?
8. Did you bypass the golden path for your own approach? Why?
9. Next time, which decisions would you want the platform to standardize?
10. Which decisions do you **want to keep controlling** because they tie to service characteristics?

The last two questions matter: research does not hunt merely for things to automate, it also identifies what must preserve **explainability and developer control**.

### 6.2. Observing Tasks in Real Context

Give **a job goal**—such as "create an API connected to a database running on staging"—rather than step-by-step instructions ("open page X, click button Y"). During observation:

- Log timestamps, steps, tools, system states, and context switches.
- Note terms or options that cause users to hesitate.
- Log docs opened, questions asked, and help received from others.
- Log errors, retries, fixes, abandonments, or shifts to personal scripts.
- Flag facilitator interventions; do not count them as "independent completion."
- Afterward, ask why the user chose paths whose rationale wasn't obvious live.

When helpful, ask participants to *think aloud*. However, narrating while working affects speed; do not treat think-aloud timings as natural performance benchmarks without noting conditions.

### 6.3. Telemetry to Quantify Scale

Platform events worth capturing for analysis:

| Event / Field | Complexity Signal | Cautions |
| --- | --- | --- |
| Job start/end by **case_id** | Time to end-to-end outcome | End must represent usable state |
| Template/profile choice | Where users face many choices | Reselecting may reflect legitimate requirement shifts |
| Validation failed & **reason_code** | Hard-to-understand data, permissions, policies | One API error does not equal one failed job |
| Retries or reopens | Rework and poor feedback | Separate valid self-recovery from blind trial-and-error |
| Team transfers, wait states | Human and system dependencies | Intentional policy waits differ from idle queues |
| Contextual doc/runbook hits | Where users seek help | High views do not automatically mean difficulty |
| Assisted cases / tickets | Job not fully self-service | Drop-offs may never file a ticket |
| Golden path chosen vs. bypassed | Fit and accessibility | Compare within **eligible** cohort |
| Completed with / without help | Autonomy level | Define manual intervention consistently |

An **illustrative** event contract:

~~~json
{
  "event_id": "evt-9021",
  "occurred_at": "2026-11-18T08:30:00Z",
  "case_id": "create-api-452",
  "event_type": "provisioning_blocked",
  "stage": "resource_provisioning",
  "state": "blocked",
  "reason_code": "MISSING_SERVICE_OWNER",
  "service_id": "inventory-api",
  "environment": "staging",
  "entry_channel": "cli",
  "workload_type": "http-api",
  "schema_version": 1
}
~~~

This is not a ready-made API schema. Events record **reasons and diagnostic context**, never passwords, tokens, secrets, source code contents, or customer data. One **case_id** may span multiple requests and **attempt_id** retries, so the whole journey must remain correlated.

### 6.4. Self-Reported Burden Measures

Post-task, ask users to rate on a 1–5 scale with anchored descriptions:

| Question | Purpose |
| --- | --- |
| "How many non-business conventions did you have to remember or look up?" | Knowledge load |
| "Did you know the next step and completion criteria?" | Journey clarity |
| "How many choices were you unsure why you had to make?" | Choice ambiguity |
| "When errors occurred, could you determine how to fix them yourself?" | Diagnosability and autonomy |
| "How much did you need others to intervene?" | Coordination dependency |
| "How confident are you that the final config complies with standards?" | Trust and guardrail understanding |

Methods like NASA-TLX can inform deeper workload studies when appropriate to the audience and context, applied consistently, and never treated as absolute truth alone.

**Do not equate duration with cognitive complexity:** an automated 20-minute pipeline with clear status may impose far less burden than 10 minutes guessing permissions and debugging errors. Conversely, excessive options strain users even when execution is brief.

### 6.5. Separating Work Volume from Architectural Friction

When analyzing time, split:

- **Active time:** time humans or systems actively execute steps.
- **Waiting time:** time blocked on queues, approvals, or dependencies.
- **Rework time:** time fixing or redoing flawed/incomplete prior steps.
- **Handoff latency:** time between a valid handoff and when the receiver starts work.
- **End-to-end lead time:** elapsed time from job start to verified completion.

In workflows with parallel branches, do not sum all child durations to infer calendar lead time; reconstruct timelines or analyze critical paths. Treat these metrics as **signals**, interpreted alongside job type, timing, infra conditions, and risk tier.

## 7. Using Anchored Scoring Scales for Evaluation

A simple scale helps teams discuss consistently, yet **cannot turn perceptions into absolute measurements**. Score each dimension based on observations of a specific job and user cohort, noting evidence and confidence.

### 7.1. 0–4 Rubric per Dimension

| Level | General Description | Common Signs |
| ---: | --- | --- |
| **0 – Virtually no extra burden** | Users follow clear contracts and fitting defaults | No hunting for contacts; immediately clear when done |
| **1 – Light** | Needs minor explanation / routine adjustment | Clear docs, a few guided options |
| **2 – Moderate** | Requires understanding some systems or formal coordination | Manual steps and checks exist, yet handling is predictable |
| **3 – High** | Needs specialist knowledge, many decisions, or handoffs | Often asks support, retries, searches multiple sources |
| **4 – Very high** | Hard to finish solo, depends on specific people, or hard-to-recover errors | No clear support path; relies on workarounds or frequent abandonment |

Score the six dimensions separately: **finding/understanding info, decisions/config, execution, coordination, diagnosis, and operations/compliance**. Keep evidence notes so a second reviewer understands why a dimension scored 3 instead of 2.

Do not score based on how many technologies someone happens to know. A Kubernetes expert finishing fast does not prove a golden path suits newcomers. The rubric evaluates **process-design burden for a target cohort**, not individual skill.

### 7.2. Example Pre-Improvement Journey Assessment

Suppose a team observes several first-time developers creating an API with a staging database. These scores are **illustrative data**, not reflective of a real organization:

| Dimension | Score 0–4 | Evidence to Cross-Check |
| --- | ---: | --- |
| Understanding & finding info | 3 | Users consulted multiple inconsistent docs to pick templates |
| Decisions & configuration | 3 | Manually chose IAM, pipelines, and secret patterns without hints |
| Execution & context switching | 4 | Switched across wiki, git, tickets, chat, IaC, and CI |
| Coordination & waiting | 4 | Routed requests to several teams without unified status |
| Diagnosis & recovery | 3 | Couldn't tell permission errors from provisioning errors; needed specialists |
| Operations & compliance | 2 | Rules existed yet required lookup to verify compliance |

With equal weights in this example, **total score is 19/24**, or an **average of roughly 3.17/4**. This figure is a **way to summarize complexity for discussion**, not an industry-standard metric; do not use 3.17 to compare organizations or as a standalone KPI target.

### 7.3. When Weights Are Needed

A team might weigh production incident debugging higher than template selection difficulty. Pre-define weights:

\[
S = \frac{\sum_{i=1}^{n} w_i s_i}{\sum_{i=1}^{n} w_i}
\]

Where **sᵢ** is the dimension rubric score and **wᵢ** is an agreed positive weight. Compute only over validly assessed dimensions. Accompany any scorecard with:

1. Specific **cohort and JTBD**.
2. **Breakdown and evidence** per score.
3. **Sources/methods** and sample limitations.
4. **Weights** and rationale, if used.
5. **Safety conditions** that a lower burden score must never trade away.

Never alter weights arbitrarily between before and after assessments, as score improvements might reflect only formula changes. With small samples, report **uncertainty and outliers** rather than pretending one decimal place is exact.

### 7.4. Prioritizing High-Complexity, High-Impact Areas

A difficult yet rare step may matter less to overall productivity than a moderately difficult daily task. To prioritize, weigh:

- **Current complexity:** rubric level and evidence.
- **Frequency / reach:** how many cases and cohorts are impacted.
- **Consequences:** delays, abandonments, errors, support effort, cost, and risk.
- **Reducibility:** can it be standardized, automated, or given better feedback?
- **Maintenance cost:** what must the platform team take on when absorbing complexity?
- **Mandatory constraints:** policies, security, compliance, and recovery requirements.

Use a low/medium/high matrix or scoring to support workshops. Never **use complexity scores to dismiss critical safety issues** even if rare, and never prioritize solely because a request is voiced loudest.

## 8. Metrics to Verify Whether Burden Actually Dropped

Measurements should reflect **user jobs**, not stop at shipped features or quick clicks.

| Aspect | Suggested Metric | Proper Interpretation |
| --- | --- | --- |
| End-to-end outcome | **Task completion rate** | Outcome-achieving cases / eligible cases in same window |
| Autonomy | **Self-service completion rate** | Completed without intervention outside standard workflow |
| Time | P50/P90 **time to usable result** | From start to usable service/database/deploy |
| Cognitive | Self-reported lookup effort and next-step clarity | Pair with behavior; don't read isolated scores |
| Execution | Context switches, duplicate inputs, manual steps | Exclude necessary safeguards and compare matching workloads |
| Coordination | Handoffs/case, approval wait time, tickets/case | Separate mandatory reviews from unnecessary waits |
| Recovery | First-pass success, retry/reopen rate, time to fix action | Don't hide errors behind unlimited auto-retries |
| Operations | Missing-owner rate, policy violations, orphaned resources | Vital guardrails when optimizing speed |
| Product trust | Users know status, failure reasons, and support path | Never equate HTTP Accepted with job completion |

**Example:** a change cuts config inputs from 18 down to 5, yet the share of services lacking alerts rises. Execution burden dropped while **operational accountability was shifted or dropped**; do not report that as full success.

### 8.1. Controlling Comparisons

Compare before/after across matching workload types, environments, risk levels, experience levels, and endpoint definitions. Separate open, canceled, and abandoned cases rather than analyzing only quick completions. Note concurrent shifts in capacity, policies, or support staffing so changes aren't misattributed wholly to the IDP.

A staging HTTP API golden path should not be judged solely by adoption across all data, mobile, GPU, or exception-heavy production workloads. The adoption denominator must include only jobs **truly eligible** to use it.

## 9. Mapping Complexity to Internal Developer Platform Capabilities

Once burdens are identified, the next question is not "which tool should we add?" but **which platform capability can eliminate an unnecessary decision or step while upholding correctness?**

| Verified Burden | Potential Capability / Improvement | Accountability Developers Still Keep |
| --- | --- | --- |
| Don't know which services are supported | **Service catalog** with metadata, owners, support status, runbooks | Keep their service's owner and info accurate |
| Picking from many old sample repos | Versioned **software templates** by workload type | Pick business-fit service type, review generated code |
| Wiring pipelines, logging, metrics manually | **Golden path** from creation to deployable & observable service | Write business tests, verify app correctness |
| Requesting resources via multiple tickets | **Self-service API** with unified contract and policies | Choose valid resource type, environment, capacity need |
| Unsure of right permissions or quotas | **Policy as code**, bounded profiles, workload-based permissions | Understand access intent, stay accountable for data |
| Unclear request status | Workflows with status, owners, timeouts, remediation | Track results and handle genuinely custom requests |
| Unpredictable deploy failures | Linked logs, actionable errors, runbooks | Analyze app errors and decide fix/rollback |
| Manual upgrades / resource revocation | Lifecycle automation and catalog inventory | Confirm business impact, data retention, and sunset timing |

A feature creates value only when it makes **at least one clear job easier to complete**. Having a catalog doesn't cut complexity if data is stale; a template helps little if it only creates a repo while everything else stays manual.

### 9.1. Golden Path: Reducing Default Decisions

A golden path is a supported route for a common class of work featuring:

1. **Discoverable entry point:** who should use it, which workloads and environments are supported.
2. **Safe defaults:** CI, telemetry, owner, permissions, quotas, and fitting operational configs.
3. **Clear input/output contracts:** what users supply and what verified outputs they receive.
4. **Verification path:** knowing when the service actually runs and is observable.
5. **Failure feedback:** reason, remediation steps, and accountable owner.
6. **Valid escape hatches:** teams with special needs aren't trapped in an ill-fitting template.

For instance, instead of making developers choose among five pipelines, three permission methods, and four monitoring profiles by preference, an HTTP API golden path applies supported defaults. Developers specify only business-meaningful parameters like workload type, environment, capacity needs, and dependencies.

**Never use a golden path as a tool to force every workload.** When the standard path lacks an essential feature, users need a way to report gaps, request exceptions, or use controlled advanced interfaces. Otherwise, complexity merely turns into unobservable workarounds.

### 9.2. Self-Service API: Reducing Cross-Team Dependencies

An API built for standard jobs should:

- Accept meaningful **service/owner identity**, environment, and resource profile.
- Validate **permissions, quotas, policies, and input validity** before provisioning.
- Return a **request ID and status** rather than pretending long jobs finish instantaneously.
- Support tracking, safe retries, result lookup, and revocation when appropriate.
- Record **audits** and link resources back to the catalog.
- Return **actionable errors** separating user-fixable issues from infra failures.
- Ensure standard cases run across portal, CLI, and automation on one contract.

Illustrative contract example for a database provisioning request:

~~~http
POST /platform/v1/databases
Content-Type: application/json
Idempotency-Key: db-inventory-staging-001

{
  "service_id": "inventory-api",
  "environment": "staging",
  "profile": "small-standard"
}

HTTP/1.1 202 Accepted
Content-Type: application/json

{
  "request_id": "req-00481",
  "state": "accepted",
  "status_url": "/platform/v1/requests/req-00481"
}
~~~

A **202 Accepted** response only confirms the request passed contract intake; when the database becomes usable must be verified via terminal state and connectivity checks. Error handling, permission controls, and recovery still need to be built and operated by the platform team.

### 9.3. Service Catalog: Reducing Discovery and Investigation Burden

A catalog creates value when users can find **which services exist, who owns them, where they run, whom to contact, and which operational signals are trustworthy**. Achieving that requires:

- Authoritative data sources for owners, service identities, environments, and links.
- Update workflows when service ownership or lifecycle shifts.
- Accountable owners for metadata accuracy.
- Integration with CI/CD, observability, and support workflows where appropriate.
- Access controls governing visibility per internal policy.

If metadata is unmaintained, adding a catalog UI only makes wrong information **easier to see**, without reducing the effort to track down the real owner.

### 9.4. Policy / Guardrails: Reducing the Burden of Memorizing Rules

For standard cases, the platform can enforce policies at request time, resource creation, or CI runs. This spares developers from memorizing every rule and catches errors earlier.

Yet guardrails must be **explanatory**. A "policy denied" message is insufficient; specify which condition failed, allowed remediation steps, and where to submit valid exceptions—without leaking secrets or data the requester isn't authorized to view.

## 10. Choosing Abstraction Boundaries: What to Hide, What to Expose?

IDPs commonly introduce an abstraction layer atop infrastructure and CI/CD systems. Good abstraction is not simply hiding parameters—it is **exposing concepts aligned with developer jobs while preserving visibility into outcomes when needed**.

### 10.1. Distinguishing Intent-Based vs. Infrastructure-Based Interfaces

| Request Interface | What Users Need to Know | Complexity the Platform Can Absorb |
| --- | --- | --- |
| "Create a standard staging HTTP API" | Service type, owner, essential business parameters | Repository, pipeline, observability defaults, registration, default policies |
| "Give this service a small-profile database" | Service, environment, expected scale, data requirements | Engine provisioning, connection permissions, quotas, secret references, audits |
| "Deploy this version with rollback capability" | Release version, environment, verification criteria | Pipeline, checks, version recording, rollback path, linked telemetry |
| "Find the service firing alerts" | Service name or identifying signal | Links to owner, dashboards, runbooks, and change history |

**Intent-based** interfaces reduce the internal knowledge users must hold. However, advanced users may need access to deployment details, capacity limits, or permitted configurations for debugging and optimization. Do not lock away all observability beneath the abstraction layer.

### 10.2. Three Levels of Controllability

A sensible design typically provides:

1. **Default path:** sufficient for common cases, minimal decisions, policies enforced.
2. **Controlled customization:** meaningful parameters such as capacity profiles, SLA tiers, and bounded autoscaling configs.
3. **Transparent exceptions:** clear owner, rationale, approval trail, and a path back to standard when feasible.

These levels are not three separate products. They can share the service catalog, APIs, and status systems; UI/CLI interfaces provide interactions suited to each user group.

### 10.3. "Simple" Must Not Make the System Unpredictable

Signs of over-abstraction:

- A deploy button returns success without telling which version deployed or whether it was verified.
- A tool provisions resources while users cannot tell how profiles affect quotas or costs.
- A workflow hides all internal errors so only a platform engineer can fix them.
- A template auto-grants broad permissions without traceability to an owner or rationale.
- The standard path lacks an escape hatch, driving specialized users to build out-of-band workarounds.

Therefore, measure both **completion capability** and **explainability, recoverability, and auditability** post-improvement. Removing configuration screens can lower first-time effort while making upgrades or incidents much harder.

## 11. Before-and-After Example: Staging Resource Provisioning

This is a **hypothetical scenario to illustrate methodology**, not empirical results from an organization.

### 11.1. Pre-Improvement Journey

A developer needs a staging database for a new service:

| Step | Current Experience | Observed Complexity |
| --- | --- | --- |
| Find how to request resource | Searches wiki, asks another team for the right form | Must navigate info sources lacking clear owners |
| Fill out request | Enters cluster, network, and service account names manually | Non-business infrastructure decisions |
| Permission check | Ticket bounced back because service lacks a registered owner | Missing upfront validation and linked data |
| Processing wait | Cannot tell whether ticket sits with security or platform | Ambiguous handoffs and status |
| Receive resource | Receives provisioning info yet workload connection fails | Technical output does not equal usable outcome |
| Troubleshoot | Hunts through logs then messages an acquaintance to ask | Missing diagnostic paths, owner, and runbook |

**Need statement:** when building a stateful feature in staging, the developer wants a database compliant with quotas and policies so they can test connectivity and develop without manually mastering provisioning details and cross-team coordination.

### 11.2. Improvement Experiment

The platform team can pilot:

1. A **standard profile** for staging databases with minimal parameters and clear limits.
2. A **service catalog** supplying trustworthy service IDs and owners synced into requests.
3. A **self-service API** validating permissions/quotas upfront and auto-provisioning valid cases.
4. A **status workflow** displaying waiting, missing info, provisioning, verification, errors, and remediation.
5. **Policy as code and audits** to preserve controls, plus an exception path for off-standard requests.
6. **Final connectivity checks** from an appropriate environment alongside resource observability info.

If provisioning is actually constrained by capacity, the platform team must address capacity or scheduling; adding a UI will not make queue waits disappear. Identify **root causes** before choosing intervention scope.

### 11.3. Comparing Expected Outcomes

| Dimension | Before | Post-Improvement to Verify |
| --- | --- | --- |
| Knowledge | Understand clusters, IAM, and provisioning routes yourself | Pick only service, environment, profile; bounded guidance |
| Execution | Copy data across multiple forms/channels | One self-service contract reusing metadata |
| Coordination | Ask the right team and wait with unclear status | Standard cases automated; exceptions have owner/status |
| Diagnosis | Hard-to-classify connection errors | Clear error codes, hints, and trace links |
| Completion | Ticket closed even though app cannot connect | Completes only after output satisfies verified criteria |
| Safety | Relies on manual reviewers | Consistent policy/identity/quota/audit enforcement |

These are **design hypotheses**, not proof of improvement. Test on an eligible staging cohort spanning newcomers and veterans under identical success definitions and risk limits.

### 11.4. A Profile Expressing Meaningful Choices

**Illustrative** structure, not an official platform format:

~~~yaml
request:
  service_id: inventory-api
  environment: staging
  resource_type: managed-postgres
  profile: small-standard
  needs:
    backup_policy: standard-staging
    data_classification: internal
expectations:
  - "Request passes permission and quota checks"
  - "Resource links owner in service catalog"
  - "Status updates and connection verification result reported"
  - "Error guidance, revocation controls, and audit included"
~~~

Safeguards are not skipped. What changes is that developers specify **meaningful goals and constraints**, while the system executes standard, explainable, observable mechanics.

## 12. Detecting Burden Shifting from Developers to Other Teams

Platform engineering often **absorbs common complexity** so teams don't repeatedly solve the same problems. That brings real value—unless the load merely shifts into manual work for platform, SRE, or security teams, leaving the organization no better off.

### 12.1. Lifecycle Responsibility Matrix

| Work | Developer / Service Team | Platform Team | SRE / Security & Related Teams |
| --- | --- | --- | --- |
| Workload & business needs | Decide and verify | Provide supported profiles | Advise on risks / special scenarios |
| Create service | Pick template and own app code | Maintain templates, APIs, deploy paths | Define operational standards and controls |
| Provision resources | State needs and stay within scope | Offer self-service, track provisioning, manage lifecycle | Define policies/quotas, recovery plans |
| Deploy | Decide releases, verify app behavior | Provide pipelines, permissions, telemetry, rollback | Set release conditions where needed |
| On errors | Investigate app side, assess business impact | Own platform bugs and provide traces | Coordinate incidents per agreed boundaries |
| Upgrades / decommissioning | Assess impact and data retention needs | Provide upgrade/revocation workflows | Monitor lifecycle risks and compliance |

This matrix is an **example responsibility split** to tailor to real org structures and service contracts. Without clear owners, a golden path can speed up creation while making incident response messier.

### 12.2. Three Disguised Forms of Burden Shifting

**Shifted to manual support:** portal generates tickets and displays "request submitted"; users see fewer clicks yet platform engineers still handle each one manually. Measure **tickets/case, manual operational hours, and time to usable result**.

**Shifted to long-term operations:** templates spawn many services lacking owners, dashboards, version upgrades, or revocation workflows. Creation time drops while incidents and resource costs climb. Measure **metadata quality, compliance rates, orphaned resources, and lifecycle support load**.

**Shifted into hidden risk:** cutting approval steps without replacing them with policy checks. Flows run faster, yet grant excessive permissions or breach quotas. Verify **least privilege, policy violations, audits, and revocability**.

### 12.3. Accounting for Platform Carrying Costs

To evaluate options, estimate:

\[
\text{Net value} \approx
\text{effort saved by consuming teams}
-
\text{added build and operational effort}
-
\text{residual cost and risk}
\]

This is a **thinking framework**, not a strict quantitative finance formula. Cognitive strain, safety risk, and recovery effort do not always convert cleanly to engineering hours; state assumptions and weigh both quantitative and qualitative signals.

## 13. A Practical Evaluation and Prioritization Process

The platform team can run a complexity assessment cycle for **one specific JTBD**:

1. **Pick job and cohort:** e.g., new developers creating a staging HTTP API via the golden path.
2. **Define start/end:** from service creation need to verified deployment and observability.
3. **Investigate current state:** event-based interviews, task observations, and relevant ticket/API/pipeline data.
4. **Build a decision map:** record what users must understand, choose, switch across, ask others for, and do on errors.
5. **Score rubric with evidence:** six dimensions, 0–4 scale, recording sources and confidence; avoid false precision on small samples.
6. **Classify complexity:** inherent business needs, mandatory controls, and accidental design/process friction.
7. **Find root causes:** cross-check events, errors, docs, permissions, and handoffs; never blame individual skill.
8. **Propose multiple options:** fix docs, standardize data, extend templates/APIs, add workflows, swap tools if justified.
9. **Test small and measure:** baseline, end-to-end outcomes, rubric scores, help requests, and guardrails.
10. **Decide next step:** scale, adjust, maintain an exception path, or stop; communicate evidence back to users.

### 13.1. Writing a Product Opportunity Record

Illustrative template:

~~~yaml
opportunity_id: reduce-staging-db-provisioning-complexity
user_segment: "Developer owning a staging service"
job: "Obtain a connectable database within quota and policy"
observed_complexity:
  cognitive: "Must manually figure out IAM and network options"
  coordination: "Frequent ticket bounce-backs due to missing owner"
  recovery: "Connection errors lack clear root cause"
evidence_to_verify:
  - "Observation of database provisioning journeys"
  - "Bounced tickets and reason_codes"
  - "Time from start to verified connection"
desired_outcome:
  - "Complete self-service with minimal non-business decisions"
  - "Errors diagnosable and handled under clear accountability"
guardrails:
  - "Policies and quotas always enforced"
  - "Resources have owners and audits"
  - "No rise in orphaned resources or misgranted permissions"
candidate_experiments:
  - "Standard staging profile with validation"
  - "Self-service API and status with remediation hints"
solution_decision: "Not selected yet; experiment needed"
~~~

Do not use this template as a production tool schema without confirming internal contracts. Its goal is preserving the chain **evidence → need → opportunity → solution → measurement**.

### 13.2. Post-Improvement Acceptance Criteria

For staging database provisioning, criteria might state:

- Target-cohort developers can submit requests using info they understand and are authorized to decide.
- No manual selection of IAM/network/provisioning internals for standard profiles.
- When blocked, status specifies the reason and next step within their permissions.
- When marked complete, the application can verify connectivity and users know where to check operational signals.
- Policies, quotas, audits, and owners stay intact; exceptions have accountable owners and trails.
- Across the same cohort, time to outcome, help requests, and target rubric dimensions improve.

A feature that "creates a resource" without meeting these criteria may have finished only **part of the job**, leaving end-to-end complexity intact.

## 14. Common Mistakes When Assessing Complexity

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Counting only clicks or screens | Masks wait times, risks, and error difficulty | Measure decisions, dependencies, and end-to-end completion |
| Assessed by expert platform engineers | Underestimates barriers for newcomers | Observe target cohorts with realistic permissions and experience |
| Equating "fewer options" with "simple" | Hides critical choices and causes surprises | Safe defaults with explained customization |
| Automating approvals while dropping policy | Cuts time yet raises risk | Enforce permissions/quotas/audits via fitting guardrails |
| Treating green pipeline as job complete | Developers still hunt for endpoints or connection permissions | Verify usable outcome per JTBD |
| Investigating only happy paths | Misses the hardest part: errors and recovery | Sample retries, failures, abandonments, and exceptions |
| Using rubric scores to rank people | Triggers defensiveness and misuses the tool | Score work-system burden by cohort |
| Optimizing creation, ignoring lifecycle | Increases operational debt and orphaned resources | Examine operations, upgrades, diagnostics, and decommissioning |
| Pushing manual work to platform/SRE | Net organizational value fails to rise | Measure support load and responsibilities across teams |
| Adding a portal atop bad data | Users access stale info faster | Fix metadata sources and ownership mechanisms |
| Using unanchored scoring scales | One person's 3 differs from another's 3 | Rubric with clear criteria, evidence, and cross-review |
| Comparing mismatched workloads | False conclusions on improvements | Analyze matching cohorts, environments, policies, and job types |
| Measuring only speed | Fast self-service proves unreliable | Measure completion, errors, confidence, and guardrails together |

**A special trap:** trying to strip every technical detail from the UI. Developers sometimes need to inspect real resources, pipeline states, active policies, and debugging paths. Abstraction should **reduce prerequisites before acting**, while letting users inspect details when decisions or incidents demand it.

## 15. Exercise: Assessing Complexity of a Golden Path

**Hypothetical scenario:** an organization has a path for creating staging HTTP APIs. One group claims it is already simple because the form has only five fields. Another group complains they still need support whenever adding a database or debugging deploy errors.

### 15.1. Tasks

1. Write a JTBD for a first-time developer creating an HTTP API needing a staging database.
2. Define the **verified endpoint**: running service, connected database, valid owner and telemetry.
3. List every step from template choice through service verification, including tickets, chat, permissions, CI/CD, and exceptions.
4. For each step, record **decisions**, **required knowledge**, **tools**, **dependent people**, **error types**, and **completion criteria**.
5. Select several real cases covering successes, failures, newcomers, and veterans; observe/interview within authorized access.
6. Score the six dimensions on the 0–4 rubric, noting evidence and uncertainty; never score participants.
7. Classify each obstacle as necessary or reducible complexity.
8. Propose **two distinct improvements**, e.g., updating template/validation and building a status-tracked self-service API.
9. Set baselines, outcomes, support metrics, and policy guardrails; define post-pilot comparison rules.
10. Specify exception paths and operational accountability if a case falls outside the golden path.

### 15.2. Worksheet Table

| Step | Decisions Dev Makes Solo | Knowledge / Tools Needed | Evidence-Backed Pain Points | Complexity Type | Experiment to Try |
| --- | --- | --- | --- | --- | --- |
| Pick template | ... | ... | ... | ... | ... |
| Register owner | ... | ... | ... | ... | ... |
| Request database | ... | ... | ... | ... | ... |
| Deploy staging | ... | ... | ... | ... | ... |
| Test connection | ... | ... | ... | ... | ... |
| Investigate errors | ... | ... | ... | ... | ... |

Ellipses are cells to fill during real research, **not collected data**.

### 15.3. Discussion Questions

1. If a pipeline runs long yet is fully automated with clear status, does it impose the same complexity as manually configuring IAM?
2. Why shouldn't policy-required steps be treated as "waste" merely for lengthening duration?
3. If repo creation time drops yet time to verified deploy does not budge, where should you investigate?
4. How do you know adding a portal actually cut cognitive load rather than moving the same choices to a new form?
5. Why inspect errors, retries, and support triggers when assessing self-service?
6. Is an API that hides provisioning details yet cannot report whether a resource exists after a timeout a good abstraction?
7. What should you measure to verify the platform team absorbed complexity via automation rather than manual tickets?
8. Who should be permitted to request exceptions, and what info must be stored for safe operations?

## 16. Checklist to Finish Assessing a Job

- [ ] Clearly state **JTBD, user segment, and context** instead of judging the entire IDP by gut feel.
- [ ] Define **start and end points** anchored in genuinely usable outcomes.
- [ ] Observe **happy paths, errors, retries, abandonments, and exceptions** as relevant.
- [ ] Map **steps, decisions, knowledge, tools, handoffs, and accountable owners**.
- [ ] Separate **business complexity, mandatory controls, and accidental friction**.
- [ ] Verify whether barriers stem from **missing knowledge, missing permissions, or missing platform capabilities**.
- [ ] Complexity dimensions carry **rubrics, evidence, and confidence levels**, never used to grade people.
- [ ] Capture telemetry or support data on **lead time, errors, retries, handoffs, and completion** per case.
- [ ] Segment newcomers/veterans, workloads, environments, and policies.
- [ ] Improvement capabilities trace to **verified needs**, not tool names alone.
- [ ] Solutions provide **defaults, valid configurations, and controlled exceptions**.
- [ ] Assess impacts on **platform, SRE, security, costs, and long-term operations**.
- [ ] Experiments include **baselines, outcomes, and guardrails** for permissions, quotas, audits, and owners.
- [ ] Read results alongside data limits, update the backlog, and report back to users.

For **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, complexity assessment helps the platform team pinpoint **which work developers currently shoulder themselves that the organization can standardize or automate centrally**. Service catalogs, templates, self-service APIs, golden paths, and guardrails create value when users **guess less, coordinate out-of-band less, recover clearly from errors, and finish verifiable jobs**. Sustainable simplicity never erases technical accountability or safety controls; it makes those responsibilities **clearer, more consistent, and easier to fulfill**.
