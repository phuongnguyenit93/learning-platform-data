# Distinguishing Real Needs from Requests to Add a Tool

## 1. Why a Tool Request Is Not Necessarily a Need

When developing an **Internal Developer Platform (IDP)**, the platform team frequently receives very specific-sounding proposals:

- "We need to add a developer portal."
- "Let's adopt a new service catalog tool."
- "Every team needs to create Kubernetes namespaces with a single button."
- "Integrate a different CI/CD system to deploy faster."
- "We need an AI chatbot to answer all operational questions."

These proposals can be helpful, yet they are **solution ideas**, not proof that the organization lacks a tool. Behind "we need a portal" may lie the problem of not knowing who owns a service; "we need Kubernetes self-service" may actually mean waiting on environment provisioning; "we need a chatbot" may reflect hard-to-find documentation and the absence of a clear support workflow.

An IDP designed as an **internal product** must help developers **create services, provision resources, and deploy via standard paths**, with a service catalog, templates, self-service APIs, guardrails, and clear operating mechanisms. If the platform team rushes to deploy a tool based on the first suggestion, the organization may end up with extra UI and integration costs while the time developers spend completing their jobs remains unchanged.

**Principle:** treat a tool request as a *signal to investigate*. Decide on a tool only after understanding **who is trying to do what, in what context, where they are blocked, and which outcome must improve**.

After this lesson, learners can distinguish problems, needs, capabilities, and solutions; conduct interviews to trace underlying needs; compare options requiring no new tools against build/buy options; and propose experiments with success, safety, and operational criteria.

## 2. Five Layers from Need to Tool Selection

Do not put a product name in place of a problem. When analyzing, separate a request into five layers:

| Layer | Question | IDP Example |
| --- | --- | --- |
| **Context & job** | When does the user need to achieve what progress? | When creating a new API, the developer needs a service running on staging |
| **Obstacle (pain / constraint)** | What prevents them from finishing the job? | Having to ask three teams about templates, permissions, and pipelines |
| **Desired outcome** | How will success differ from today? | Complete independently with minimal wait while meeting safety standards |
| **Required capability** | What capability must the organization provide? | Standard initialization, policy-based permissions, linked deployment and observability |
| **Implementation means (solution / tool)** | Which process, API, CLI, portal, platform, or product should be used? | Fix docs and permissions; or add templates, workflow APIs, portal |

A **need** is a meaningful gap between the outcome users require and what they can do under current conditions. A **capability** is the ability the organization must provide to close that gap. A **tool** is the means to implement that capability; the same capability can have multiple tools or require no new tool at all.

Also distinguish:

- **Symptom:** the phenomenon observed by users, e.g., "it takes two days to get a database."
- **Root cause to verify:** e.g., "tickets are often bounced back for missing owner" or "even requests within quota await manual approval."
- **Proposed solution:** e.g., "buy a database provisioning tool."
- **Mandatory constraints:** e.g., "never grant permissions outside policy," "every resource must have an owner and change audit trail."

One symptom can stem from multiple causes. One tool may solve some causes while leaving the rest untouched. That is why the platform team must conduct *discovery* before locking in an architecture.

### 2.1. Example: Turning a Tool Request into a Product Problem

**Initial statement:** "We have to deploy a new developer portal."

Ask across the layers:

1. **Which user?** New developer, on-call responder, tech lead, or auditor?
2. **Which job?** Finding the service owner, creating a new service, or accessing pipelines and dashboards?
3. **What is happening?** Cannot find documentation, wrong metadata, insufficient permissions, or fragmented links?
4. **Which outcome needs to improve?** Time to find owner, time to first deploy, unassisted completion rate?
5. **Which capability is missing?** Standardized ownership data, search, account integration, permission provisioning workflow, or a unified entry point?

If the root cause is that **service owners are not kept up to date**, a new portal reading the same stale data will still return wrong answers. The primary need is an ownership data contract and update process; a portal can serve as the access channel afterward.

## 3. Why Do Users Often Ask for Another Tool?

Users suggest technologies because they feel the pain point and envision a fix from their own experience. That is reasonable and worth listening to. The platform team should respect proposals while verifying the hidden assumptions behind them.

| Origin of Proposal | Common Signs | What Needs Clarification |
| --- | --- | --- |
| **Used successfully elsewhere** | "My previous company used X and it worked great" | Are usage conditions, scale, and operational accountability similar? |
| **Blocked at a step** | "We need a button to stop filing tickets" | Do tickets enforce mandatory policy or compensate for a missing API? |
| **Lack of visibility into existing systems** | "There's nowhere to find logs and dashboards" | Does the capability exist yet remain hard to discover, lack permissions, or lack links? |
| **Teams using bespoke approaches** | "Every team needs a unified CI/CD tool" | Is the issue pipeline standards, configuration, error experience, or the engine? |
| **Desire for tech modernization** | "Moving to Kubernetes will be better" | What characteristics does the workload need, and can the team operate it? |
| **Governance / procurement pressure** | "We should have an enterprise product for full features" | What specific SLAs, audits, permissions, support, or reliability are required? |
| **Desire to avoid dependencies** | "I want to self-serve without waiting on platform" | Which permission boundaries can be automated, and which exceptions require control? |

Do not assume every tool proposal is wrong. A new tool may be the best option when there is a **real capability gap**, current solutions cannot meet requirements, and benefits outweigh adoption costs. Decisions should rest on evidence about the job, not brand preferences.

## 4. Interviewing to Move from Request to Actual Job

### 4.1. Start with a Recent Event

When a developer says "we need a new deployment tool," useful questions are:

1. **When was the last time** you ran into this deployment problem? What type of service and environment was it?
2. When you started, what outcome did you want? When did you consider it done?
3. Where did you perform each step? Which tools, docs, and helpers were involved?
4. At which step were you blocked and for how long? Was it due to a technical error, permissions, missing info, or waiting on another team?
5. What did you try? Did you use a workaround, personal script, or direct message to someone?
6. Without buying a new tool, what is the minimum change needed to get the job done?
7. If using a new tool, which steps disappear? Which steps remain? How would operational responsibilities change?
8. Are there tickets, pipeline runs, or traces from that case, within authorized access?

These questions encourage users to recount **real events** instead of imagining future features. "I want a nice dashboard" becomes observable information: "I spent 20 minutes finding the latest deployment and service owner when an alert fired."

### 4.2. Illustrative Discovery Conversation

> **Developer:** I want a new portal so everything is in one place.
>
> **Platform:** What was the last job where you lost time searching for information?
>
> **Developer:** Yesterday an alert fired. I didn't know which team owned the service.
>
> **Platform:** How did you search and eventually find the owner?
>
> **Developer:** I checked the README then asked in chat. The README listed an old team; only the on-call person knew the current owner.
>
> **Platform:** If a new page displayed the same information from the README, would that solve it?
>
> **Developer:** No. I need a trustworthy current owner, runbook, and dashboard link.

**Discovery outcome:** the primary need is accurate, discoverable ownership and operational information with accountable updates. A centralized portal can help, but only after the organization solves data quality, identity synchronization, and access permissions.

### 4.3. Avoid Leading Questions and Sample Bias

Do not ask "if we had a new portal you'd be happier, right?" and treat a nod as proof. Ask "how do you find information today?", "which step doesn't work?", and "what does a good outcome look like?". When users insist on a specific technology, record the **verifiable rationale and technical requirements** rather than debating preferences.

One tool might help one group while pushing costs onto another. For a proposal to "create a database in 30 seconds," interview developers, platform engineers, security, SRE/data operators, and tech leads/service owners. They hold different needs regarding speed, quotas, backups, permissions, audits, cost, and incident accountability.

Both direct platform users and those bearing operational costs deserve a voice. Look for ways to remove unnecessary approvals while preserving mandatory controls, instead of adding ceremony to every case.

## 5. Validating with Evidence, Not Just Interviews

Recalled experiences can be imprecise about timings and causes. Triangulate across multiple sources:

| Source | What It Can Answer | What Not to Infer Directly |
| --- | --- | --- |
| Support tickets & approval history | Request frequency, team transfer times, wait times, bounce reasons | Ticket count equals total unmet demand |
| Pipelines & deployment systems | Failing steps, retries, execution time, environments | Job duration equals total developer wait time |
| API / event telemetry | Success rates, input errors, processing time, self-service status | API returning success means the job is done |
| Catalog & repositories | Which services have owners, metadata, runbooks, templates | Metadata existing means metadata is accurate |
| Task observation | Context switches, workarounds, undocumented steps | One observation session represents every team |
| Post-task surveys | Perceived effort, confidence, reasons for dissatisfaction | A single satisfaction score proves root cause |

For example: if many environment provisioning tickets bounce back for missing service owners, the issue may be **input data contracts and ownership governance**, not necessarily needing a new provisioning engine. Inspect tickets, error patterns, and frequency by request type before concluding.

### 5.1. Structured Need Profile

An **illustrative discovery profile, not an official IDP schema**:

~~~yaml
need_id: ownership-discovery
segment: "Developer participating in incident response"
trigger: "Receives alert for an unfamiliar service"
job: "Find reliable owner, runbook, and operational signals"
current_behavior:
  - "Check README in repository"
  - "Ask in team chat channels"
observed_pain:
  - "Owner in README does not match reality"
desired_outcome: >
  Locate the currently accountable owner and incident entry point
  without having to ask across multiple teams.
evidence_to_validate:
  - "Time to find the right owner in recent on-call shifts"
  - "Percentage of services with accurate owners"
candidate_capabilities:
  - "Accountable owner update workflow"
  - "Catalog with standardized data and runbook links"
solution_status: "Tool not yet selected"
~~~

Leaving solution status as "not yet selected" is intentional: the team has not turned a request into a foregone conclusion.

### 5.2. Separating Observation, Interpretation, and Hypothesis

| Information Type | Example |
| --- | --- |
| **Observation** | Users had to ask two teams because the catalog lacked a trustworthy owner |
| **Interpretation to verify** | Ownership update process is not tied into the service lifecycle |
| **Solution hypothesis** | Requiring owner in templates and syncing the catalog could reduce manual inquiries |
| **Post-experiment decision** | Prioritize ownership data integration; evaluate a portal if the current entry point remains a barrier |

Separating these layers ensures the backlog shows what was observed, what remains a hypothesis, and which evidence led to a decision.

## 6. Techniques for Digging to the Root Need

### 6.1. Rewriting with Jobs-to-be-Done

Use the template:

> **When** [specific situation], **I want to** [job progress], **so I can** [achieved value], **while** [constraints to uphold].

Initial request: "Give me permission to self-create databases on a portal."

Verifiable JTBD:

> When adding a stateful feature to a test service, I want a connectable database within permitted limits, so I can implement the feature without waiting for manual provisioning, while permissions, quotas, owner, and change audit trails remain policy-compliant.

At this point, a portal is just **one UI option**. Platform capabilities may include permission checks, automated provisioning, secret reference management, status tracking, quotas, and revocation. Users interact via API/CLI or portal depending on context.

### 6.2. Using "5 Whys" While Verifying Each Step

**Hypothetical** scenario:

1. **Why do you want a new environment creation tool?** Because developers wait two days.
2. **Why do they wait?** Because requests go through a manual processing queue.
3. **Why manual processing?** Because the platform team checks quotas and permissions against spreadsheets.
4. **Why check via spreadsheets?** Because there is no reliable API for owners, environments, and limits.
5. **Why is there no API?** Possibly lacking an authoritative data source and update accountability; needs verification.

This is only a **hypothesis chain**. If logs show most actual time is spent waiting on infrastructure capacity, the cause is different; adding forms, portals, or APIs will not conjure resources out of thin air.

### 6.3. Turning Solution Questions into Outcome Questions

| Tool-Leading Question | Need-Focused Question |
| --- | --- |
| Do we need a new portal? | What takes you the most effort to find or do? |
| Should we use pipeline X or Y? | On your last deploy, which step failed or needed help? |
| Do we need a chatbot? | What information couldn't you find, and where did you look? |
| Want to add more templates? | When creating a new service, which configs do you keep redoing? |
| Should everything move to Kubernetes? | Which workload characteristics does the current platform fail to support? |
| Should we remove approvals? | Which requests can be automated, and which require controlled decisions? |

These questions are not meant to force every need into an existing golden path. The aim is to recover **context, conditions, and outcomes**, even when the final need genuinely requires selecting a new tool.

## 7. Solution Map: When Is No New Tool Needed?

After verifying the need, expand the solution space before picking a product.

| Verified Need | Lightweight Option to Try | When a New Tool Might Be Needed |
| --- | --- | --- |
| Don't know how to create a compliant service | Fix guides, place links in context, maintain existing templates | Teams still assemble divergent CI, policies, and telemetry manually |
| Hard to find owner or dashboards | Clean up metadata, tie owner to change workflows, improve search | Missing queryable/integrated catalog and accountable data source |
| Waiting on test database provisioning | Clarify inputs, drop redundant approvals within policy, improve queues | Demand is common enough for a controlled provisioning API to pay off |
| Deployments hard to diagnose | Standardize error messages, runbooks, and links inside pipelines | Current engine lacks rollback, audit, or essential capabilities |
| Newcomers ask repetitive questions | Onboarding checklists, owned docs, better error messages | Large contextual lookup demand requiring search/assistant |
| Policy violations caught late | Add early checks in existing templates/CI | Need consistent policy engine across multiple channels and environments |

"Lightweight" options are not automatically better. They act as a **control option** to see whether a new tool brings value commensurate with its cost. Sometimes fixing permissions or standardizing an API suffices; other times the legacy system genuinely cannot meet operational or audit requirements.

### 7.1. Decision Flowchart

~~~mermaid
flowchart TD
    A[Receive request to add a tool] --> B[Verify users, jobs, and outcomes]
    B --> C{Evidence of real obstacle?}
    C -->|Not yet| D[Observe, interview, and measure journey]
    D --> B
    C -->|Yes| E[Analyze causes and constraints]
    E --> F{Can existing capabilities meet it if improved?}
    F -->|Yes| G[Trial process, data, docs, permission, or integration fixes]
    F -->|No| H[Define missing platform capability]
    H --> I[Compare build, buy, and extending existing systems]
    G --> J[Measure end-to-end outcomes and guardrails]
    I --> K[Run small-scope pilot]
    K --> J
    J --> L{Need resolved?}
    L -->|Yes| M[Standardize and operate under control]
    L -->|No| E
~~~

The diagram is not a rigid rule to "fix docs before any tool." For urgent safety or compliance requirements, mandatory controls may shape the solution immediately. For typical needs, measuring and experimenting prevents tool sprawl when the issue belongs to process or data.

## 8. Typical Scenarios in an Internal Developer Platform

### 8.1. "We Need Backstage or a Similar Portal"

**Solution request:** select a developer portal / service catalog product.

**Potentially distinct needs:**

1. Newcomers want to find service creation guides and owner contacts.
2. Operators want to link services, dashboards, on-call, and runbooks.
3. Tech leads want visibility into services lacking standards, policies, or metadata.
4. Platform engineers want an entry point for self-service workflows.

**Pre-decision investigation:**

- Which services are in the current catalog, and how many records have accurate owners?
- Who creates and maintains metadata? When a team changes owners, where is the data updated?
- Can users find info using existing tools? How much context switching occurs?
- Are there specific requirements for catalog RBAC, audits, APIs, plugins, or integration extensibility?
- How do groups not using the current portal get their jobs done?

**Testable hypothesis:** standardizing metadata and operational links may cut owner lookup time even before a new portal exists. If users still have to stitch multiple sources together and lack a suitable entry point, a portal with clear ownership contracts can close the remainder.

**Metrics:** time to find the right owner, reliable metadata rate, runbook discovery rate, support inquiries. Portal page views and plugin counts are usage or deployment metrics—they do not prove jobs are getting done.

### 8.2. "We Need a New Tool to Initialize Services"

**Symptom:** creating a new microservice requires copying an old repository, editing pipelines manually, and asking how to enable telemetry.

**Need:** when starting an organization-supported workload, developers need a deployable service with owner, checks, and default observability.

**Solution hypotheses:**

- Strengthen existing templates and pipelines; add versioning, maintenance, and template testing.
- Build standard **software templates** combined with catalog registration and validation.
- Offer initialization workflows via API/CLI and portal if target segments need discoverability.
- Add an owned exception path for off-template workloads.

**Experiment:** ask newcomers and experienced users to create the same service type in a test environment; record manual steps, help requests, time to verified deploy, missing policy/owner rates, and rework errors. If only repository creation gets faster while deployment stays hard, the need remains unmet.

### 8.3. "We Must Have a Self-Service Infrastructure Provisioning Tool"

**Symptom:** tickets for databases, queues, or namespaces wait too long.

**Need:** an eligible request is processed with clear status, speed, safety, and usable access permissions.

Verify where the delay comes from:

| Actual Obstacle | Potential Capability Needed | Why a New Tool May Not Suffice |
| --- | --- | --- |
| Missing info or owner | Input validation, accurate service metadata | A new form using bad data still gets bounced |
| Repetitive decisions for standard cases | Policy as code, quotas, automated permission review | Must clearly define what qualifies for automation |
| Waiting on infra capacity | Capacity management and scheduling | Portals/APIs do not conjure physical resources |
| Provisioned yet unconnectable | IAM/secret integration, end-to-end connectivity checks | "Provisioned" does not mean "usable" |
| Unknown handler or request location | Workflow status, owner, audit, and notifications | Swapping engines doesn't fix handoff contracts |

A self-service API may be a necessary capability. Yet the design must specify how users know whether **the request was accepted, waiting, needs approval, rejected, or actually usable**.

**Illustrative** HTTP contract example, not an existing organizational API:

~~~http
POST /platform/v1/resources/databases
Content-Type: application/json

{
  "service_id": "orders-api",
  "environment": "staging",
  "profile": "small-standard",
  "idempotency_key": "request-orders-staging-01"
}

HTTP/1.1 202 Accepted
Content-Type: application/json

{
  "request_id": "req-1042",
  "status": "accepted",
  "status_url": "/platform/v1/requests/req-1042"
}
~~~

Returning **202 Accepted** does not mean the resource is usable. The platform capability must handle idempotency, permissions, quotas, audits, connection verification, mid-flight failures, resource revocation, and true terminal states. Users can invoke the same API from the portal, CLI, or automation.

### 8.4. "We Need to Replace the CI/CD System to Stop Deploy Failures"

**Request:** replace the pipeline tool.

| Observation | Investigation Direction | Must We Change Tools? |
| --- | --- | --- |
| Developers don't know how to write pipelines | Missing templates, docs, and input validation | Not necessarily |
| Pipelines diverge across teams | Missing golden path and owner for shared pipelines | Not necessarily |
| Deploy permissions must be re-requested every time | Permission contracts, policies, and workload identities | Not necessarily |
| Jobs wait hours for runners | Capacity, concurrency, queue allocation | Maybe or maybe not |
| Lack proper rollback or traceability | Operational needs vs. current engine capabilities | Maybe, after evaluation |
| Fails mandatory audit regulations | Policy enforcement controls and evidence | Must meet requirements; choose tool by capability |

Measure time from accepted change to **verified successful deployment**, failure rate, and recovery time, rather than only measuring job runtime on a new tool.

### 8.5. "We Need an AI Chatbot to Answer All Platform Questions"

If many people repeatedly ask "how do I add a secret?", the need may be **contextual help, findable documentation, and understandable errors**. Try fixing error messages, placing guidance at the point of action, assigning doc owners and versions, and publishing clear support contacts.

A search assistant can add value when the knowledge base is large, questions vary widely, users lack exact keywords, and contextual answers help. However, verify **accuracy, source citations, freshness, access controls, and data leakage risks**. Never let a language model provision production resources or bypass policies merely because a user phrased a request in natural language.

These examples show the useful question is not "which tool should we buy?", but "which outcome is falling short, and what causes that gap?".

## 9. Separating Users, Sponsors, and Operators

An IDP is an internal product, yet tool decisions impact multiple roles:

| Role | What They Need | Verification Question |
| --- | --- | --- |
| **Direct developer user** | Finish jobs with minimal context switching | Does it solve the end outcome or just add another page? |
| **Tech lead / service owner** | Technical consistency, maintainability, cost governance | Does it reduce non-standard drift while supporting valid exceptions? |
| **Platform team** | Reusable capabilities, less manual support, operability | Are there API contracts, owners, telemetry, and upgrade plans? |
| **SRE** | Observable, safe, recoverable services | Who is on-call? How are errors, backups, rollbacks, and revocation handled? |
| **Security / compliance** | Least privilege, trustworthy policies and evidence | Where are mandatory checks enforced and how are they traced? |
| **Engineering / finance leadership** | Value commensurate with total cost of ownership | What outcomes do licensing, integration, training, and ops buy? |

For instance, developers may like a new portal because it looks slick and has many plugins, yet the platform team must maintain integrations across dozens of systems. Trade-offs must be weighed by **end-to-end value and total cost of ownership**, not just one group's positive sentiment.

That does not mean budget approvers get to assume developer needs on their own. Clearly present **who benefits on which job**, **where burden shifts**, and **which constraints must be satisfied**.

## 10. Deciding to Fix, Extend, Build, or Buy

Once the need is verified, compare options that achieve **the same desired outcome**.

### 10.1. Core Options

1. **Improve processes and knowledge:** cut unnecessary handoffs, fix guidance, clarify accountability, clean metadata, adjust policy-aligned permissions.
2. **Leverage existing tools:** use available APIs, plugins, templates, workflows, configs, and telemetry; minimize the number of systems users must learn.
3. **Build custom IDP capabilities:** service catalog integration, self-service workflows, policy enforcement, or orchestration with clear contracts.
4. **Buy / adopt a new tool:** when needs and technical requirements are proven, current options fall short, and costs/risks are acceptable.
5. **Maintain a controlled exception path:** when demand is rare or bespoke and automation lacks ROI; still require owners, status, and audits.

You are not forced to pick just one option. An IDP may combine existing templates, a new API, and a current portal. The key is that a new tool must never **mask an unaccountable workflow or untrustworthy data source**.

### 10.2. Option Evaluation Matrix

| Criterion | How to Check |
| --- | --- |
| **JTBD fit** | Can users complete the job from start to finish? |
| **Reach & frequency** | How many teams and tasks benefit; recurring or rare exception? |
| **Lifecycle cost** | Licensing, infrastructure, integration, support, training, maintenance, and transition |
| **Integrability** | Identity, catalog, CI/CD, IaC, secrets, observability, APIs, and events |
| **Safety & compliance** | Least privilege, audits, quotas, policies, sensitive data, revocation |
| **Operational reliability** | Backups, upgrades, rollbacks, incidents, on-call, SLOs, and dependencies |
| **Self-service experience** | Newcomers can self-discover; experienced users can automate |
| **Reversibility** | Can data be exported, or the solution replaced/turned off when needed? |
| **Testability** | Can it be piloted at small scope for evidence before scaling? |

Composite scores only aid discussion; **they never override mandatory requirements**. A cheap option that violates data protection rules or lacks an operational owner must be disqualified or fixed before further comparison.

### 10.3. Illustrative Decision Matrix

Hypothetical scenario: multiple teams want shorter staging environment provisioning times; data shows the approval queue for standard requests is a major wait point.

| Option | Impact on Need | Conditions / Risks |
| --- | --- | --- |
| Fix forms and docs | Reduces incomplete requests; moderate impact on approval time | Requires someone maintaining guidance and schemas |
| Use current workflow with auto-rules | Can eliminate manual approvals for eligible cases | Policies, identity, quotas, and audits must be accurate |
| Build guardrailed self-service API | Portal, CLI, and automation share one contract | Needs owner, retries, rollback, alerts, and outcome measurement |
| Buy new provisioning tool | Can add engine and UI if integrations fit | Ownership cost, operations, and net benefit must be proven |

A sensible path might pilot automated permission checks for a standard cohort first while clarifying whether a new API is needed. This is an **example comparison method**, not a rule always favoring build or always avoiding buy.

## 11. From Needs to Product Hypotheses and Small Experiments

The link from job to opportunity, solution, and validation should remain visible:

~~~mermaid
flowchart TD
    A[Outcome developers need to achieve] --> B[Opportunity: evidence-backed obstacle]
    B --> C1[Process and documentation improvements]
    B --> C2[Data and contract standardization]
    B --> C3[New IDP capability]
    C1 --> D1[Experiment 1]
    C2 --> D2[Experiment 2]
    C3 --> D3[Experiment 3]
    D1 --> E[Measure end-to-end outcomes and guardrails]
    D2 --> E
    D3 --> E
    E --> F[Continue, adjust, or drop option]
~~~

Every solution is a **hypothesis**, not a guaranteed promise. A good experiment separates:

- **Problem hypothesis:** "Developers creating staging services are delayed primarily because there is no standard permission provisioning workflow."
- **Solution hypothesis:** "Automated permission rules for low-quota staging requests will reduce lead time."
- **Success criteria:** "Improve P50/P90 time from request to usable deploy permissions and reduce support requests on the same cohort."
- **Guardrails:** "No increase in misgranted permissions, quota overruns, missing audits, or reopened tickets."
- **Review trigger:** "If wait time does not drop or errors rise, investigate root cause instead of scaling the solution by default."

### 11.1. Choosing Small Yet Meaningful Experiments

| Experiment Level | Example | Evidence Gathered |
| --- | --- | --- |
| Observation & walkthrough | Have developers walk through their latest journey | Hard-to-find steps, context switches, workflow misunderstandings |
| Fix docs / error messages | Embed guidance inside common provisioning errors | Self-remediation rate, tickets per task |
| Non-provisioning prototype | Demonstrate self-service workflow and statuses | Do users understand completion criteria and next steps? |
| Scoped script / CLI | Automate a specific staging provisioning type | Completion, rollback, compliant permissions/alerts |
| Experimental API/plugin with guardrails | Connect catalog, policy, and provisioning | Technical feasibility, status tracking, end-to-end ops |
| Pilot with select teams | Operate golden path for standard workloads | Real experience quality and support load |

Do not use a UI prototype to claim production lead time dropped. Prototypes validate **comprehension and usability**; operational effectiveness must be verified under matching conditions.

## 12. Measuring Value Instead of Counting Added Tools

A platform team can ship three templates, five plugins, and a portal while developers still lose hours provisioning resources. Measure **what users actually experience**.

| Need | Primary Outcome | Diagnostics & Guardrails |
| --- | --- | --- |
| Easier new service creation | Time to first verified deploy; unassisted completion | Manual steps, missing owner/policy, template errors |
| Fast, accurate resource provisioning | P50/P90 request to usable connection; self-service completion | Approval waits, wrong permissions, quota overruns, orphaned resources |
| Find trustworthy info | Time to right owner/runbook; search task success | Metadata accuracy, support inquiries, access permissions |
| Safe deployment | End-to-end deployment time and deploy success rate | Pipeline failures, rollbacks, policies, reliability |
| Reduce repetitive help | Support tickets per eligible task; user effort | Abandonment rate, team transfers, rework |

**Task completion rate** = qualifying completed jobs / valid started jobs in the same cohort and observation window.

**Self-service completion rate** = jobs completed without manual intervention outside the defined workflow / self-service eligible jobs.

Explicitly state definitions for **started**, **completed**, **eligible**, **canceled**, **exceptions**, and **observation window**. An API returning success is not enough to count a job done; portal visits do not replace task completion rates.

### 12.1. Before-and-After Comparisons

Example: before adding a database provisioning workflow, baseline request times for staging with the same profile and policy. After the pilot:

1. Select an equivalent cohort; separate exception and production requests.
2. Measure from when the user starts to when the resource is **usable and verified**.
3. Report P50/P90 lead time, abandonment rate, open work, and support-needed rate.
4. Check policy errors, ownerless resources, recovery time, and on-call burden.
5. Interview users on steps still performed outside the workflow.

Cutting platform team handling time while increasing security tickets is **shifting friction**, not necessarily lowering total cost. Observe the full journey.

### 12.2. Avoiding the "More Adoption Is Always Better" Trap

Adoption is useful when it reflects met needs, yet not every workload belongs on a single golden path. Exceptions can be valid. A portal seeing heavy usage because teams are forced through it may drive up clicks without reducing time or errors. Track **usage among the eligible cohort** alongside outcomes and reasons for non-use, rather than making adoption the sole goal.

## 13. Turning Decisions into a Traceable Backlog

If a backlog only says "install plugin X" or "add template Y," reviewers struggle to see the value and definition of done. Every item should link back to the need, evidence, and hypothesis.

### 13.1. Product Opportunity Record Template

~~~yaml
opportunity_id: reduce-standard-resource-wait
user_segment: "Developer owning a staging service"
job: >
  Provision standard resources to integrate features
  and verify usability with proper permissions.
current_problem: >
  Eligible requests still wait for manual handling
  and users lack status visibility.
evidence:
  - "Ticket analysis with timestamps and wait reasons"
  - "Task observations across multiple teams"
desired_outcomes:
  - "Reduce time to successful connection"
  - "Reduce support inquiries and duplicate data entry"
constraints:
  - "Permissions tied to workload identity"
  - "Mandatory quotas and policies"
  - "Audit trail and owner per resource"
candidate_solutions:
  - "Add automated rules to existing workflow"
  - "Reusable provisioning API for portal and CLI"
  - "Policy-integrated provisioning product if needed"
next_test: "Pilot for eligible staging cases"
decision: "Pending experiment results"
~~~

This template is an **illustrative product analysis document**, not official module metadata. An implementation backlog item can describe a specific API or UI after selecting an option, while preserving the link to the opportunity so the goal is never lost.

### 13.2. How to Prioritize

Evaluate opportunities by **job impact, reach and frequency, friction severity, standardizability, cost, and risk**. Mandatory safety/compliance requirements are necessary conditions, not dismissed because few people mention them.

For example, "new developers lose half a day initializing a service due to a broken template" may matter far more than adding a decorative portal plugin even if the plugin demos easily. Conversely, a rare bug that could cause production data loss may outweigh many frequent minor frictions.

## 14. Signs the Platform Team Is Optimizing the Wrong Problem

| Sign | What Might Be Happening | How to Adjust |
| --- | --- | --- |
| Roadmap is a list of tool names | Missing link from solutions to JTBDs | Tie every item to a job, evidence, and outcome |
| Portal has many buttons yet devs still ask in chat | Data, permissions, docs, or errors are untrustworthy | Observe journeys; verify owners and data |
| Success reported only by plugin count | Measuring output instead of value | Measure completion, lead time, and manual support |
| New tool requires separate login and permissions | Context-switching cost increased | Check SSO, API integration, and user effort |
| Every team forced onto one template | Golden path does not fit all workloads | Define applicability conditions and exception paths |
| Bought new tool but kept old approval step | Bottleneck is process or policy | Measure queues and approval criteria |
| API reports success while resource is unusable | Measuring technical step instead of job completion | Add end-to-end verification and clear statuses |
| One special person needed to run the tool | Increased dependency and operational risk | Define owner, runbooks, SLOs, backups, and support |
| Developers use scripts outside the IDP | Standard path may not fit needs | Ask why workarounds exist before enforcing |

Do not call a developer's suggestion "wrong" merely because they named a tool. It may signal **a productive experience they had elsewhere** or **a gap the platform team hasn't observed yet**. Explore why the user chose that solution, then align on evaluation criteria.

## 15. Exercise: Handling a Request to "Build a New Portal"

**Hypothetical context:** an organization has many services; some teams use a wiki, others use READMEs and chat. Users propose investing in a portal to replace everything.

### Practice Requirements

1. **Choose two segments:** a new developer creating a service and an SRE investigating an incident.
2. **Write one JTBD per segment:** include trigger, outcome, and safety conditions.
3. **Conduct event-based interviews:** gather one recent service creation case and one owner/runbook lookup case; document real steps.
4. **Build a problem and evidence table:** wrong metadata, hard-to-find tools, missing permissions, or missing cross-system contracts?
5. **Propose three options:** improve existing data/docs, add API/catalog integration, pilot a new portal.
6. **Design an experiment:** pick a specific cohort and task type to measure, including failures or abandonments.
7. **Set metrics:** completion time, unassisted success rate; guardrails such as accurate owner or access permissions.
8. **Write a conditional decision:** what evidence justifies expanding the portal, and what evidence shows fixing data/processes comes first?

### Illustrative Results Table

| Request Heard | Need After Discovery | Hypothesis to Test | Proof Metrics |
| --- | --- | --- | --- |
| "Need a new portal to view services" | Find owner and operational links during incidents | Syncing owners and catalog reduces support asks | Time to find right owner; metadata accuracy |
| "Need a create service button" | Initialize a compliant, deployable service | Templates integrating CI/policy cut manual work | Time to first verified deploy; first-pass success |
| "Need a database request tool" | Obtain usable staging database with less wait | Standard permission rules and status API cut lead time | P50/P90 request-to-usable; policy violations |
| "Need a platform chatbot" | Know how to self-fix common errors | Error-linked guidance and owned docs cut help requests | Self-remediation rate; tickets per task |

These are **illustrative examples**, not organizational research results. The exercise is complete when every option traces back to an **evidence-backed need**, includes criteria distinguishing alternatives, and preserves safety constraints.

### Self-Check Questions

1. Why is "we want a new service catalog" a discovery signal rather than a verified need?
2. If most resource requests wait for an approver, will adding a portal automatically cut wait times? What data is needed?
3. When do small doc or API changes make more sense than buying a new system, and when does the reverse hold?
4. Why measure from when the developer starts the job to a **usable outcome** rather than tool response latency?
5. How can handoffs be reduced while preserving quotas, policies, audits, and operational accountability?
6. Which metrics reveal that a new tool is shifting costs to SRE or security instead of reducing total friction?

## 16. Practical Conclusion

For **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, the service catalog, templates, self-service APIs, golden paths, and guardrails are **means to serve user jobs**. Before every tool request, the platform team needs to understand **usage context, desired outcomes, causes of friction, safety conditions, and current evidence**.

Good product decisions start from real needs, compare alternatives solving the same job, and measure end-to-end outcomes. When a new tool is genuinely required, the rationale becomes crystal clear: **which capability is missing, who benefits, which risks are controlled, and which evidence confirms value**. When a new tool is not needed, the organization can still improve markedly by strengthening data, guidance, processes, permissions, and reuse of existing systems.
