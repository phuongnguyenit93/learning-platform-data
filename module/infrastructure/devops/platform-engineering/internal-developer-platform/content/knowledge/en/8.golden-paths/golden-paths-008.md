# Evaluating Golden Paths by User Outcomes Achieved

## Objectives and Context

In the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module, we design an **Internal Developer Platform (IDP)** as **an internal product** helping developers self-serve service creation, resource provisioning, and deployment along **golden paths**. The IDP connects the service catalog, templates, self-service APIs, guardrails, CI/CD, operational tools, and observability. None of these components are ends in themselves: they deliver value only when **developers complete their work faster, safer, and operate services independently**.

A platform can report "200 repositories generated from templates" and still fail if most users cannot build cleanly, wait on platform engineers for manual permissions, fail to deploy, or have no idea where to inspect errors. Conversely, a lower-volume golden path can generate immense value if it serves critical workloads and eliminates genuine bottlenecks.

This lesson answers: **How do you evaluate a golden path by actual user outcomes?** After completing it, you will be able to:

1. Distinguish platform **activity**, system **output**, user **outcome**, and long-term **impact**.
2. Define the **job-to-be-done**, success criteria, and observable evidence for each golden path.
3. Specify end-to-end metrics covering task completion, speed, effort, self-service, safety, and operability.
4. Design an event schema and measurement plan spanning the portal, catalog, APIs, provisioning, CI/CD, and telemetry.
5. Analyze funnels, cohorts, percentiles, drop-off causes, and qualitative feedback without misinterpreting data.
6. Validate product changes rigorously, guard against metric gaming, and prioritize the golden path improvement backlog.
7. Communicate clearly what has been measured, what remains a hypothesis, and where evidence gaps exist.

**Running scenario:** A development team uses the **Java HTTP API** golden path to create **inventory-api**. The goal is not "clicking the create repository button," but **shipping a first business change to `dev` safely and successfully, with ownership, live operational signals, and zero manual handholding for tasks the IDP promises as self-service**. Afterward, the team can continue releasing and responding to incidents under the platform support contract.

## 1. Measure Outcomes Instead of Counting Activities

### 1.1. Separating Four Layers of Results

| Layer | Question | Example | Risk When Used Alone |
|---|---|---|---|
| **Activity** | What did users or systems do? | Portal visits, template clicks, API call counts | Activity does not equal success |
| **Output** | What did the platform generate or provision? | Repositories, catalog entries, namespaces, pipelines | Resources may exist yet remain unusable |
| **Outcome** | What did developers actually accomplish? | Self-served a service, deployed healthily, viewed logs to debug | Requires explicit pass/fail rules and clear endpoints |
| **Impact** | How did the organization benefit sustainably? | Lower development friction, safer changes, faster time-to-market | Many external factors outside the IDP influence impact |

For example, a 40% jump in scaffolded repositories is **output**. If the rate of services reaching *first healthy deployment* drops simultaneously, the real developer experience is degrading. **Never treat click counts, template counts, workflow runs, or login volume as sufficient proof a golden path succeeds.**

### 1.2. A Verifiable Value Chain

~~~mermaid
flowchart LR
    Need["Developer needs a new service"] --> Path["Discover and pick right golden path"]
    Path --> Create["Create repo, catalog, resources"]
    Create --> Code["Write and test first change"]
    Code --> Deploy["Deploy and pass health/smoke checks"]
    Deploy --> Observe["Locate logs, metrics, traces, owner, runbook"]
    Observe --> Continue["Debug, release, and operate ongoing"]
    Continue --> Outcome["Outcome: job done safely with low manual dependency"]
    Outcome --> Impact["Impact: more effective software delivery"]
~~~

Failures can strike any link; success at an earlier step does not guarantee the next step works. Measure the **complete journey** and enable drill-downs into bottlenecks rather than reporting one contextless aggregate number.

### 1.3. Principles for Choosing Outcomes

Good outcomes share these traits:

- **Anchored in a real user need:** "I need an HTTP service running to test a new feature," not "I want to use the portal."
- **Marked by verifiable milestones:** artifact built from a known commit, deployed to the target environment, passing health checks.
- **Time-bounded:** measured from valid request acceptance to verified completion.
- **Precisely measurable:** clear definitions for completed, abandoned, rejected, and pending states.
- **Quality-preserving:** speed never achieved by disabling tests, widening permissions, or dropping observability.
- **Accountability-aware:** separates platform-controlled steps, app-team-owned steps, and shared seams.

A worker golden path needs a different outcome than an HTTP API: instead of returning HTTP 200, it must **safely receive and process a test message, verifying retries/dead-lettering and telemetry**. Measure according to workload semantics rather than forcing every service through identical checks.

## 2. Identify Users and Jobs-to-Be-Done Before Picking KPIs

"Developers" are not one uniform group. First-time creators, seasoned engineers, tech leads, on-call SREs, and security engineers interact with golden paths differently.

### 2.1. Users, Jobs, and Visible Results

| Persona | Job to Complete | Visible Result | Non-Negotiables |
|---|---|---|---|
| Platform newcomer | Create their first service | Repo, pipeline, healthy `dev` deploy, clear docs | No admin rights or unexpected tickets needed |
| Experienced developer | Create services and ship changes routinely | Minimal boilerplate, crisp CI feedback, predictable deploys | No hidden or unmaintainable config sprawl |
| Tech lead / service owner | Ensure services have owners, dependencies, ops standards | Complete catalog, clear ownership, scoped SLOs/runbooks | Cannot abdicate business accountability |
| On-call responder | Triage and recover from broken releases | Trace alert back to deployment, artifact, logs, recovery steps | Never equate "green CI" with "healthy app" |
| Security / platform team | Maintain guardrails without bottlenecks | Enforced policies, audit trails, few unmanaged exceptions | Never trade mandatory safety rules for speed |

One KPI need not serve every persona. "Time to first healthy deployment" fits new service creators well, whereas "time to pinpoint a faulty change and recover" matters more to on-call responders.

### 2.2. Framing Each Job as a Testable Question

Example job for **inventory-api**:

> When starting a new internal HTTP service, I want to go from a valid request to creating a repo, writing my first change, and running it in `dev` with logs and metrics—so I can continue developing business logic without relying on manual infrastructure work.

Translating that job into a **Definition of Done (DoD)**:

1. Valid owning team registered in the catalog.
2. Repo and starter code exist with working paths and docs.
3. Mandatory test suites and policy gates pass.
4. Identifiable artifact built with digest and commit link.
5. `dev` environment provisioned with proper permissions and quotas.
6. Artifact deployed, workload ready, and smoke checks passing.
7. Dashboards and logs linked accurately to service and environment.
8. Actions promised as self-service required zero manual execution by platform engineers.
9. Steps carry timestamps and evidence; failures show error codes and handling owners.

**Do not demand a full complex business application just to verify scaffolding.** Separate the outcome "first healthy deployment" from "first business feature shipped." They relate, yet feature scope and team capacity heavily skew the latter.

### 2.3. Choosing Meaningful Cohorts

Segment data by:

- Golden path ID and version; runtime, language, template.
- First-time vs. returning users; team or relevant experience tier.
- Workload type: API, worker, batch job, stateful.
- Environment: `dev`, `staging`, `production`.
- Resource profile and whether managed dependencies are included.
- Whether custom extensions or valid exceptions apply.
- Cohort start window, major release dates, and seasonal periods.

**Segment only to inform product improvements while protecting personal privacy.** Never use DX KPIs to rank individual developers; most outcomes depend heavily on task scope, infrastructure, team norms, and processes.

## 3. Mapping the Journey and Instrumentation Points

A journey map turns vague complaints like "creating services is painful" into concrete stages showing where friction occurs and where evidence lives.

### 3.1. Journey Map for a Java HTTP API

| Stage | Developer Action | System Interaction | Observable Success | Common Friction |
|---|---|---|---|---|
| **Discover** | Searches for HTTP API path | Portal, catalog, docs | Picks right path for need | Hard to find, vague scope |
| **Request** | Enters owner, template, environments | Portal/CLI/self-service API | Valid request, operation ID issued | Missing permissions, confusing form |
| **Provision** | Tracks progress | Orchestrator, IaC, IAM, quota | Repo, catalog, resources `READY` | Timeouts, quota exhaustion, partial errors |
| **Develop** | Runs local tests, writes code | Template, build tool, repo | Baseline tests pass | Broken starter code, stale docs |
| **Validate** | Opens PR, fixes feedback | CI, policies, scanners | Mandatory gates pass, clear reports | Slow CI or non-actionable errors |
| **Deploy** | Promotes verified build | Artifact registry, CD/GitOps | Healthy deploy, matching digest | Readiness fails, bad env config |
| **Observe** | Opens dashboards/logs, checks test traffic | Telemetry, catalog, runbooks | Signals tagged with service/env/version | Missing metadata, log access denied |
| **Continue** | Debugs, ships next change, tests rollback | CI/CD, runtime, support | Promised tasks stay self-service | Hidden tickets, unclear ownership |

**Start** and **end** timestamps depend on the chosen outcome—not necessarily when someone opens the portal homepage. Initial discovery time matters greatly for DX, yet should be tracked separately since needs arise asynchronously.

### 3.2. Capturing Stage-Level Measurements

Each stage should emit:

- Start and end events where observable.
- Outcome status: succeeded, failed, cancelled, pending, unknown.
- Error reason code or category without leaking secrets.
- Evidence links: operation ID, CI job, deployment, dashboard.
- Accountable team or system when blocked.
- Duration, cost, and retry counts where relevant.

**Do not instrument only the portal UI.** Developers use CLIs, APIs, and GitOps too. Measuring only web clicks misses half the journey and distorts completion rates.

## 4. Building Outcome Metrics Rather Than a Single Vanity Number

A north-star metric aligns product direction, provided it is paired with quality guardrails. Chasing speed alone tempts teams to skip tests or declare success prematurely.

### 4.1. Journey-Specific North-Star Metric

A solid **north-star** candidate for service creation golden paths:

**Count or percentage of valid service creation requests reaching first healthy deployment via self-service, passing mandatory guardrails with verified operational evidence within target time bounds.**

Explicitly define:

- What qualifies as a **valid request**?
- How are retries after timeouts grouped under one user intent?
- Which readiness checks, smoke tests, artifact matches, and telemetry define **healthy**?
- Does **self-service** allow reading docs/chat guidance while excluding manual platform operator execution?
- Should target windows account for intentional user pauses?
- Which environments and reporting periods apply?

**Never copy an arbitrary industry threshold blindly.** Anchor targets on baseline data, user research, and business value.

### 4.2. Balanced Metric Portfolio

| Category | Typical Metrics | User Outcome Reflected |
|---|---|---|
| **Task success** | DoD completion rate; first healthy deploy; successful recovery | Users finish what they set out to do |
| **Speed / effort** | Time to first healthy deploy; active effort; wait time; manual steps | Fast flow with minimal toil |
| **Self-service** | Ticket-free completion rate; operator wait count | Platform removes human bottlenecks |
| **Discoverability / learnability** | Correct path selection rate; quickstart completion time; form errors | Easy to find, understand, and learn |
| **Reliability** | Provisioning success; CI gate stability; deploy/recovery success | Path is dependable, not just pretty UI |
| **Security / compliance** | Mandatory policy conformance; secret leaks; unmanaged exceptions | Speed never compromises safety |
| **Operability** | Usable dashboards/runbooks; time to locate issues; alert routing | Services are truly debuggable and operable |
| **Cost / efficiency** | Quota utilization, cost per workload, orphaned resource rate | Avoids wasteful spend |
| **Developer sentiment** | Task confidence, perceived ease, qualitative interviews | Captures friction invisible to logs |

Many of these are **diagnostic metrics**, not standalone targets to maximize blindly. Adding CI jobs might boost quality or slow feedback; job count alone tells nothing about outcomes.

### 4.3. Leading and Lagging Indicators

- **Leading / early signals:** form validation pass rate, provisioning duration, first-run CI pass rate, doc views at error points.
- **Lagging / actual outcomes:** first healthy deployment completion, teams shipping independently, operable services, post-journey satisfaction.
- **Long-term impact:** change lead time, reliability, experimentation velocity—avoid attributing these exclusively to the IDP.

Use leading signals to catch regressions early, while judging golden path success on **what users actually accomplish**.

## 5. Specifying Core Metrics Rigorously

Accurate measurement starts with **explicit definitions for numerators, denominators, time windows, exclusions, and units of analysis**. If different teams calculate metrics differently, pretty dashboards become incomparable.

### 5.1. Task Completion Rate

~~~text
Task completion rate =
  valid journeys achieving DoD within observation window
  / total valid journeys with full observation window
~~~

The unit should be a **service creation journey**, not raw API calls. A user retrying three times after timeouts counts as one journey if tied to the same intent and idempotency key.

Separate carefully:

- **Rejected before acceptance:** invalid payload or unauthorized caller; tracks form/policy clarity, but do not dump blindly into provisioning denominators.
- **Abandoned:** user stops short of outcome; signals friction without automatically blaming infra crashes.
- **Failed platform:** provisioning/deploy error caused by platform systems.
- **Failed application:** business code or test failures; real friction worth understanding, not purely platform fault.
- **Pending / censored:** journey still inside observation window; never prematurely classify as failed or succeeded.
- **Out of scope:** user picked the wrong path or had unsupported needs; track separately as a discoverability signal.

Publish both **raw overall completion** and **cause-segmented breakdowns** so genuine roadblocks are never hidden.

### 5.2. Time to First Healthy Deployment (TTFHD)

~~~text
TTFHD = timestamp of first healthy deployment
        - timestamp valid service request was accepted
~~~

**First healthy deployment** demands verifiable proof: matching artifact and environment, readiness/health criteria met, smoke/functional tests passed, required guardrails satisfied. State explicitly whether **telemetry ready** is inside DoD or tracked alongside.

Inspect **time distributions**—median, p75, p90/p95 by cohort—never averages alone. Long-tail journeys generate disproportionate frustration and support tickets.

**Elapsed time** includes user pauses; **active effort** counts only hands-on work when reliably measurable. Never conflate the two. If a developer scaffolds a repo on Friday and writes business code on Monday, high elapsed TTFHD does not mean provisioning was slow. Split **time to provision ready**, **time to first CI pass**, **time to deploy healthy**, and **manual handoff wait time** where measurable.

### 5.3. Self-Service Completion Rate

~~~text
Self-service completion rate =
  valid journeys achieving DoD without platform operators
  performing manual tasks promised as self-service
  / total valid journeys with full observation window
~~~

Define **operator intervention** strictly. Answering a quick question or pointing to docs is not manual intervention; a platform engineer manually creating a namespace or granting registry permissions because automation lacked it directly exposes an unfulfilled self-service gap.

Track **support-assisted completion** separately: users succeeded, yet needed human help. This distinguishes "true self-service" from "heroic behind-the-scenes support."

### 5.4. Rework and Retry Counts

Two journeys may both succeed, yet one deploys cleanly on try one while the other retries seven times due to flaky pipelines. Track:

- Submit/cancel/retry counts per operation.
- CI failure counts by cause.
- Deployment abort/rollback counts before reaching healthy.
- Support tickets filed mid-journey by cause code.
- Manual steps forced outside the standard workflow.

These reveal **hidden toil**. Never penalize developers for deliberate test failures while iterating on features; categorize failures by cause and pair with outcomes.

### 5.5. Post-Deployment Operational Outcomes

Even with a healthy first deploy, if developers cannot find logs or alerts route to nobody, the "operable service" promise fails. Add **operability tasks**:

1. Open the right service/environment dashboard from the catalog.
2. Locate a test request or event in logs/traces (accounting for sampling).
3. Identify which artifact and commit are currently running.
4. Execute a safe test rollback in a non-prod environment or document the recovery plan.
5. Locate the right runbook, owner, and support channel.
6. Resolve a simulated fault drill in a test environment within normal permissions.

Assess these via observed usability tests or technical checks—**never assume a dashboard page-view event proves the developer could actually diagnose an issue**.

### 5.6. Quality Guardrails Protecting Outcomes

To prevent hitting speed goals by sacrificing safety, track alongside speed:

- Mandatory policy conformance with zero unapproved gate bypasses.
- Complete artifact provenance/digests and deployment records.
- Incident or rollback spikes following golden path updates.
- Service error budgets/SLIs where applicable and measured.
- Secret exposure incidents, over-broad permissions, unmanaged exceptions.
- Idle resources, quota hoarding, unexpected cloud spend.
- Alerts lacking owners or runbooks.

Avoid collapsing trade-offs into one opaque composite score. **Display speed, outcomes, and guardrails side by side** so product trade-offs stay transparent.

## 6. Designing Journey-Wide Event Data

Measuring cross-system outcomes requires **consistent identifiers and contracted events**. Portals, APIs, scaffolders, IaC, CI/CD, registries, runtimes, and telemetry live in separate systems.

### 6.1. Entity Model

- **User / team:** authorized identity; aggregate reporting should prefer team/pseudonymous IDs over individual tracking.
- **Service:** persistent catalog service ID, owner, and golden path ID/version.
- **Journey:** one end-to-end intent to create a service or complete a task; carries a `journeyId`.
- **Operation:** one asynchronous provisioning/workflow execution; carries an `operationId` and outcome.
- **Build / artifact:** build ID, commit SHA, artifact digest, quality evidence.
- **Deployment:** deployment ID, environment, version, verification state.
- **Support interaction:** related ticket or handoff event with reason code.
- **Telemetry evidence:** signals verifying health, dashboards, logs, traces, alert routing.

**`journeyId` is the crucial stitch key.** Never merge events purely by service name if users delete and recreate a service with different intent; publish explicit correlation and deduplication rules.

### 6.2. Illustrative Event Schema

Below is an **internal illustrative JSON event**, not a vendor standard schema:

~~~json
{
  "eventId": "evt-9191",
  "eventType": "golden_path.deployment_verified",
  "eventSchemaVersion": "1",
  "occurredAt": "2026-12-01T09:05:00Z",
  "ingestedAt": "2026-12-01T09:05:03Z",
  "journeyId": "journey-287",
  "serviceId": "inventory-api",
  "ownerTeamId": "team-inventory",
  "goldenPathId": "java-http-api",
  "goldenPathVersion": "3.0",
  "environment": "dev",
  "operationId": "op-901",
  "deploymentId": "dep-532",
  "artifactDigest": "sha256:EXAMPLE_DIGEST_ONLY",
  "outcome": "PASS",
  "checks": {
    "ready": true,
    "smokeTest": true,
    "mandatoryPolicy": true,
    "artifactMatch": true
  }
}
~~~

**Note:** the digest above is strictly a placeholder, not a valid SHA-256 for live use. Real implementations need schema registries/versioning, auth, validation, retention, and backfill/correction paths. Never emit credentials, tokens, customer request payloads, or sensitive logs into DX analytics.

### 6.3. Key Events to Instrument

| Event | Authoritative Source | Meaning | Linked Evidence |
|---|---|---|---|
| **path_viewed / path_selected** | Portal | Discovery and path choice | Golden path ID/version |
| **creation_request_accepted** | Platform API | Valid journey start | Journey/operation ID |
| **creation_request_rejected** | API | Why input/permissions failed | Error code / policy rule |
| **provisioning_started/completed/failed** | Orchestrator / IaC | Resource creation progress | Operation, resource refs |
| **repository_ready** | Scaffolder / Git integration | Accessible code created | Repo link, template version |
| **first_ci_passed / ci_failed** | CI | Build and test evidence | Commit, job, test report |
| **artifact_published** | Registry / CI | Identifiable build output | Digest, build metadata |
| **deployment_started/verified/failed** | CD / runtime checker | Live application status | Deployment ID, health result |
| **telemetry_verified** | Test / observability | Contracted signals present | Service/env/version, dashboard |
| **support_handoff_requested** | Workflow / ticket | Human intervention needed | Reason code, self-service scope |
| **journey_completed/abandoned** | Outcome evaluator / verified signals | Final completion or drop-off | Evidence snapshot and derivation rules |

Emit sensitive milestones from **authoritative sources**. `deployment_verified` must originate from runtime verification or CD with live checks—never from a user clicking a manual "Done" checkbox.

### 6.4. Time Rules and Data Reliability

Manage these data pitfalls explicitly:

1. **occurredAt vs. ingestedAt:** event pipelines introduce lag.
2. **Clock skew:** CI, APIs, and runtimes may drift; normalize timezones/clocks and validate bounds.
3. **Duplicate events:** retries and at-least-once delivery happen; enforce event IDs and deduplication.
4. **Out-of-order delivery:** deployment completion events may arrive before start events.
5. **Missing events:** absent telemetry does not prove failure or success; flag as `unknown` / data quality issue.
6. **Schema evolution:** version field renames and map historical periods cleanly.
7. **Renames / ownership transfers:** join on immutable IDs rather than mutable display names.
8. **Retention:** retain enough history for trend analysis while respecting employee privacy policies.

### 6.5. Suggested Analytics Pipeline

~~~mermaid
flowchart TD
    Portal["Portal / CLI / API"] --> Events["Event ingestion + schema validation"]
    Provision["Orchestrator / IaC"] --> Events
    CI["CI / Artifact registry"] --> Events
    CD["CD / Runtime verification"] --> Events
    Support["Support workflow"] --> Events
    Events --> Normal["Normalize, deduplicate, correlate journey"]
    Normal --> Quality["Data quality checks + access policy"]
    Quality --> Store["Journey fact table + service inventory"]
    Store --> Metrics["Outcome computation + cohorts"]
    Metrics --> Dashboard["Scorecard, journey funnel, trend"]
    Dashboard --> Research["Qualitative triage and product review"]
    Research --> Backlog["Prioritize golden path improvements"]
~~~

**Do not mix DX measurement analytics with service runtime observability.** Runtime telemetry proves live service health; journey analytics explains developer workflow friction. Both can cross-link, yet carry distinct purposes and access controls.

## 7. Making Metric Calculations Reproducible

Flawed KPIs usually stem not from statistical tools, but from inconsistent rules defining **eligible journeys, endpoints, and pending states**.

### 7.1. Metric Definition Registry

Each KPI needs an explicit specification:

| Field | Required Content |
|---|---|
| Metric name / owner | Accountable owner, query location, data sources |
| Outcome question | Which developer question it answers |
| Unit | Journey, service, deployment, or team |
| Numerator / denominator | Exact formula and inclusion rules |
| Start / end & window | Exact events and observation cutoff |
| Exclusions | Out-of-scope cases and justification |
| Censoring | How pending/in-flight journeys are handled |
| Segments | Path, version, workload, environment, newcomer |
| Data quality | Handling of missing events, lateness, duplicates |
| Guardrails | Paired quality metrics read alongside |
| Decision use | What platform actions follow KPI shifts |

Never silently tweak a metric definition because numbers look "bad." Whenever fixing bugs in definitions, version the metric and backfill history where data permits.

### 7.2. Pseudo-SQL Example for Completion Rate

Assume a normalized `journey_facts` table with one row per journey and a reporting `observation_cutoff`. The pseudo-SQL below illustrates logic only; adapt to your data warehouse's dialect and semantics:

~~~sql
WITH eligible AS (
  SELECT
    journey_id,
    path_id,
    path_version,
    status,
    do_d_verified,
    accepted_at,
    completed_at
  FROM journey_facts
  WHERE accepted_at >= :window_start
    AND accepted_at < :window_end
    AND scope = 'java-http-api-dev'
    AND is_valid_request = TRUE
    AND has_full_observation_window = TRUE
)
SELECT
  path_version,
  COUNT(*) AS eligible_journeys,
  SUM(CASE WHEN do_d_verified = TRUE THEN 1 ELSE 0 END)
    AS completed_journeys,
  1.0 * SUM(CASE WHEN do_d_verified = TRUE THEN 1 ELSE 0 END)
      / NULLIF(COUNT(*), 0) AS completion_rate
FROM eligible
GROUP BY path_version;
~~~

**Key insight:** only journeys with a **full observation window** enter this completion calculation. Surface active `pending` counts separately for real-time tracking rather than mislabeling them as failures. Production analytics may apply time-to-event/survival modeling if censoring matters, though simple windowed cohorts work cleanly to start.

### 7.3. Funnel Analysis Needs Consistent Denominators

Funnel starting from **100 valid service creation requests** (purely hypothetical figures):

| Milestone Reached | Unique Journeys | Share of Total 100 | Step-to-Step Conversion |
|---|---:|---:|---:|
| Request accepted | 100 | 100% | — |
| Provisioning ready | 92 | 92% | 92% |
| Repository build/test pass | 81 | 81% | 88.0% of 92 |
| First deployment healthy | 68 | 68% | 84.0% of 81 |
| Telemetry/catalog verified | 60 | 60% | 88.2% of 68 |

Step conversions are rounded. If DoD requires telemetry, actual outcome completion is **60%**, not 92% "provisioning ready." Reporting 92% answers a completely different question.

**Note:** this funnel assumes sequential milestones across the same fully observed cohort. If users bring an existing repo before provisioning environments, adjust milestones to reality rather than forcing a synthetic order.

### 7.4. Percentiles and Skewed Data

When a handful of journeys stall for days, **averages** get heavily skewed. Report both medians and high percentiles (such as p90) segmented by path and cohort.

Never treat p90 from tiny sample sizes as rock-solid truth; display sample counts, time windows, and variance. When users lose hours waiting on tickets, inspect **individual journey traces** to see whether time went to provisioning, approvals, or code debugging.

## 8. Adding Qualitative Insights: Technical Events Miss Full Experience

Events and dashboards show "what happened," yet often miss "why the user acted that way." Even a "successful" journey can feel confusing, stressful, or reliant on unlogged workarounds.

### 8.1. Three Qualitative Complementary Methods

**Task-based usability observation:** ask developers to perform a standard task in a test environment while observing where they pause, pick wrong menus, check docs, or retry steps. Resist jumping in too early; note exact friction points and missing cues.

**Short post-task interviews:** ask what felt hardest, where they needed help, what they expected the IDP to handle, and whether they feel confident repeating the flow.

**Periodic journey-linked surveys:** measure path discoverability, error clarity, deployment and debugging confidence, and manual toil. Keep core questions stable across periods for trend comparison; document whenever survey wording changes.

### 8.2. Non-Leading Interview Questions

Avoid asking "Did you find the new portal super easy to use?". Ask instead:

- "Which step took the longest, and what were you trying to achieve?"
- "When the operation showed success, what evidence convinced you the service actually worked?"
- "Did you have to ask anyone else to perform a step on your behalf?"
- "What made choosing the right golden path difficult?"
- "When deployment failed to become ready, where did you look first, and what info was missing?"
- "If you ran this journey again next week, what single thing would you change?"

Record **short verbatim quotes, context, and recurrence frequency**; never generalize one person's complaint into universal truth. Pair qualitative findings with journey telemetry and tickets to verify recurring bottlenecks.

### 8.3. Protecting Developer Privacy and Trust

Use DX data to **improve systems**, never to grade individuals. Sound practices include:

- Aggregate by journey, team, or cohort where possible; never publish developer leaderboards.
- Collect minimal necessary data, avoid personal identifiers, and enforce retention limits.
- Communicate telemetry purpose, access scopes, and opt-out/feedback channels transparently.
- Never use personal commit, test-failure, or retry counts to evaluate individual engineer performance.
- Separate anonymous/voluntary UX research from mandatory operational security audit logs.

If developers fear failures will count against performance reviews, they will avoid the golden path, game tools, or give guarded feedback—degrading both DX and data integrity.

## 9. Traps That Make Numbers Look Good While Outcomes Worsen

### 9.1. Goodhart's Law in IDP Measurement

When one metric becomes a rigid target, teams feel pressure to optimize **the number** rather than **the live experience**:

| Over-Optimized Metric | How Numbers Rise While Outcomes Degrade | Counter-Metrics / Questions |
|---|---|---|
| New services created | Lots of unused demo repos spun up | First healthy deploy rate and continued active usage |
| Provisioning speed | Marking `READY` before repo/permissions finish | End-to-end DoD and live resource state |
| Time to deploy | Skipping tests/gates or calling `apply` success | Policy conformance, smoke tests, artifact match |
| Self-service completion | Labeling human help tickets as "self-service" | Strict operator-intervention tagging and task studies |
| Adoption rate | Mandating one path for ill-fitting workloads | Per-use-case task success and legitimate off-ramps |
| CI pass rate | Deleting flaky/hard tests or skipping business checks | Verification coverage and post-release bugs |
| "Zero incidents" | Missing telemetry/alerts so failures go unlogged | Data quality, alert coverage, user impact |
| Ticket reduction | Closing/hiding support channels instead of fixing bugs | Completion rate, stuck time, satisfaction |
| Lower env cost | Under-sizing resources causing timeouts and OOMs | Reliability, latency, saturation, user outcomes |

**Never hide trade-offs inside a single composite score.** Keep speed, completion, and guardrails visible together on scorecards. If speed improves while safety drops, explain the product decision explicitly.

### 9.2. Adoption Is an Indicator, Not Proof of Success

High adoption can simply reflect top-down mandates while developers suffer through manual workarounds. Conversely, low adoption might reflect a narrow eligible workload pool or poor template discoverability.

Ask three distinct questions:

1. **Reach:** among genuinely eligible workloads, how many discover and pick the path?
2. **Effectiveness:** among valid journeys, how many reach the desired outcome at required quality?
3. **Fit:** for those not choosing it, do their needs sit outside scope—and do suitable alternative paths or off-ramps exist?

Never use total organization service count as the adoption denominator for a path supporting only stateless HTTP APIs. Wrong denominators trigger misguided expansion plans.

### 9.3. Never Blame Users to Polish Platform KPIs

If repo creation succeeds yet the template fails to build due to broken config, that is a platform quality defect—never relabel it "developer error." If business tests genuinely fail, app teams fix their code, yet CI reporting clarity and docs remain part of platform UX.

**Responsibility attribution aids triage**, not cherry-picking hard journeys out of metrics. Show raw completion alongside cause breakdowns, explicitly including **unattributed/unknown** where evidence is incomplete.

### 9.4. Additional Reporting Caveats to Disclose

- **Selection bias:** experienced engineers adopt new paths earlier; comparing early adopters against newcomers skews numbers.
- **Seasonality & workload mix:** one period sees simple APIs, the next sees database-backed services; normalize scope.
- **Incomplete observation:** late-period journeys lack time to finish; censoring artificially depresses completion.
- **Survivorship bias:** surveying only users who reached production ignores everyone who gave up mid-way.
- **Missing instrumentation:** dropped telemetry events do not prove success or failure.
- **Metric definition drift:** changing DoD or event schemas mid-chart creates misleading trendlines.
- **Small sample sizes:** a handful of journeys swing percentages wildly; always display sample sizes `n`.
- **Simpson's paradox:** aggregate totals appear to improve due to cohort mix shifts while every individual segment stays flat or worsens.

## 10. Validating Golden Path Improvements via Experiments and Comparisons

Shipping a **progress view**, **updated pipeline**, or **clearer quota error** alongside rising completion rates does not automatically prove causation. Design validation plans deliberately.

### 10.1. Write a Hypothesis First

Example hypothesis:

> For developers creating a Java HTTP API for the first time, if the portal surfaces **missing team permissions and quotas pre-provisioning** with actionable fixes, valid request acceptance will rise and provisioning-stage failures will drop, without weakening authorization enforcement.

Spell out:

| Element | Definition |
|---|---|
| Target cohort | First-time developers, Java HTTP API use case, `dev` environment |
| Intervention | Preflight permission/quota checks and actionable remediation messages |
| Primary outcome | First healthy deployment rate within measurement window |
| Leading indicators | Request acceptance rate, post-submit permission/quota failures |
| Guardrails | Zero unauthorized privilege grants; no rise in runtime errors |
| Baseline | Identical metric definitions and scope prior to change |
| Method | Pilot with matched comparison group, or phased rollout |
| Stop criteria | Security/stability regressions or broken telemetry |
| Decision owner | Golden path product owner with relevant engineering owners |

### 10.2. Pick the Right Evaluation Design

**Randomized A/B testing** works for low-risk UI/UX tweaks with ample traffic that never touch mandatory guardrails. Keep identical permissions and core functions across groups; never randomize **skipping security policies** for an experiment.

**Phased rollout / platform canary:** expose updates to select teams or cohorts first, gather stability proof, then expand. Remember early-volunteer teams often differ from later adopters.

**Before-after comparison:** straightforward yet vulnerable to seasonality, workload shifts, and growing team familiarity. Never present raw correlation as causation.

**Difference-in-differences or matched cohorts:** useful when unexposed comparison teams exist with clean data, provided parallel-trend assumptions and confounders are verified.

**Task-based usability studies:** ideal when event volume is low or you need exact root causes of friction. Delivers high-signal product insight without heavy statistics.

### 10.3. Pre- and Post-Experiment Discipline

1. Pre-register the question, population, metrics, data logic, and evaluation window.
2. Verify instrumentation across both test and comparison cohorts.
3. Confirm changes preserve security and support contracts.
4. Monitor cohort distributions and non-primary guardrails.
5. Collect qualitative feedback, especially at drop-off points.
6. Report unfavorable or flat outcomes honestly alongside wins.
7. Document applicability limits, uncertainty, and rollback plans.
8. Decide to scale, iterate, or revert against agreed criteria.

With small sample sizes, emphasize **practical effect sizes, variance ranges, and concrete failure cases** rather than stretching thin data for false statistical certainty.

## 11. Case Study: Evaluating Improvements to the Java HTTP API Golden Path

### 11.1. Hypothetical Problem and Intervention

Over one quarter, the platform team heard two recurring complaints around creating `inventory-api` and similar services:

- Unclear permission/quota errors during provisioning drove developers to file support tickets.
- Services deployed, yet catalog telemetry links stayed broken or missed service/environment metadata.

The team added preflight checks to the self-service API, clearer operation statuses, post-deploy telemetry verification, and updated the quickstart with self-checks. The product goal was raising **the share of developers reaching a usable deployment via self-service**, not increasing repo counts.

### 11.2. Hypothetical Evaluation Data

Suppose both periods contain **100 valid journeys**, identical workload types in `dev`, with **full observation windows**. Numbers below are **purely hypothetical to demonstrate analysis**, not live IDP data.

| Metric | Before Improvement | After Improvement |
|---|---:|---:|
| Valid journeys with full observation window | 100 | 100 |
| Provisioning ready | 90 | 96 |
| First build/test passed | 80 | 88 |
| First deployment healthy | 70 | 82 |
| Telemetry & catalog verified (DoD met) | 60 | 76 |
| Met DoD without manual operator action | 44 | 68 |
| Met DoD with operator assistance | 16 | 8 |
| Journeys with at least one related support ticket | 38 | 21 |
| Median TTFHD of completed journeys | 94 min | 62 min |
| p90 TTFHD of completed journeys | 420 min | 175 min |
| Recorded bypasses of mandatory policy gates | 0 | 0 |

**Interpretation:** DoD outcome completion moved from `60/100` (**60%**) to `76/100` (**76%**) — a **16 percentage-point increase**. That is not a 16% relative gain; the relative increase over the 60% baseline is roughly **26.7%**.

Self-service outcome rose from **44% to 68%** (**+24 percentage points**). Among **completed journeys only**, ticket-free completion rose from `44/60` (≈ **73.3%**) to `68/76` (≈ **89.5%**). Both ratios answer different questions; never swap them casually.

Median TTFHD for **completed journeys** dropped from 94 to 62 minutes, yet remember **the completed group's composition changed**: harder journeys that previously failed may now finish in the second period. Do not claim every single developer became exactly 32 minutes faster.

### 11.3. Funnel Shows Where to Investigate

From the hypothetical table:

| Step | Before | After | Step Conversion (Before → After) |
|---|---:|---:|---|
| Accepted → Provision ready | 100 → 90 | 100 → 96 | 90.0% → 96.0% |
| Provision ready → Build/test pass | 90 → 80 | 96 → 88 | 88.9% → 91.7% |
| Build/test pass → Deploy healthy | 80 → 70 | 88 → 82 | 87.5% → 93.2% |
| Deploy healthy → Observability DoD | 70 → 60 | 82 → 76 | 85.7% → 92.7% |

Funnel conversions improved across stages. Still, funnel tables **do not prove causality**. Open failed journeys to check whether failures stemmed from permissions, pipelines, app readiness, catalog links, or telemetry, and cross-check deployment dates and external shifts.

**What to state in the report:** data aligns with the hypothesis that the changes helped more developers complete journeys, though cohort checks, qualitative interviews, or controlled trials are needed to isolate exact causal impact.

### 11.4. Three User Stories Behind the Numbers

**Story A — Newcomer blocked on permissions:** previously, users waited on provisioning only to hit a vague error. With preflight checks, missing team permissions fail immediately with a link to the request process. Outcomes improved not just from API speed, but because users **knew their next step**.

**Story B — Ready pod missing telemetry:** earlier, the portal declared success as soon as the pod went ready, leaving developers unable to find logs. Now verification binds dashboards and service IDs, ensuring **DoD reflects usable state** and highlights missing metadata clearly.

**Story C — CI failed on business code:** a developer wrote a broken test and the pipeline blocked merge as designed. That is never an excuse to relax tests for higher completion rates. Judge platform quality on clear failure reports, helpful docs, and smooth developer fixes.

These stories show how **combining event telemetry with qualitative context** prevents shallow chart reading.

### 11.5. Next Product Decisions

Hypothetical findings point to concrete priorities:

1. **Keep preflight validation** and verify it never weakens backend enforcement.
2. **Strengthen telemetry verification** for runtimes still missing metadata.
3. **Improve quickstart discoverability** and embed remediation links inside API errors.
4. **Cut CI wait times** in cohorts showing high feedback latency.
5. **Investigate the remaining 24 incomplete journeys** by root cause rather than merely celebrating the 76 successes.
6. **Monitor long-term stability** as cohorts shift and watch for post-release regressions.

## 12. Turning Analysis into an Improvement Backlog

Dashboards create zero value on their own. Platform teams need a workflow turning data into hypotheses, experiments, and owned product changes.

### 12.1. From Signal to Root Cause

Suppose data flags "low post-scaffold CI pass rates":

~~~mermaid
flowchart TD
    Signal["Outcome drop: low post-scaffold CI pass"] --> Segment["Segment by path/version/team/test type"]
    Segment --> Evidence["Inspect events, test logs, tickets, task studies"]
    Evidence --> Cause{"Primary root cause?"}
    Cause -- "Template generates broken code" --> FixTemplate["Fix template + scaffold smoke tests"]
    Cause -- "Vague CI error messages" --> FixUX["Improve error output + docs"]
    Cause -- "Business logic / test gaps" --> Guidance["Provide better tooling and guidance"]
    Cause -- "Insufficient data" --> Instrument["Improve instrumentation/definitions"]
    FixTemplate --> Validate["Verify outcome post-change"]
    FixUX --> Validate
    Guidance --> Validate
    Instrument --> Validate
~~~

Never blindly "add CI servers" because pipelines look slow if most elapsed time sits in manual approvals or business test loops. Split **elapsed time** by segment and ask developers which steps they actually want the platform to speed up.

### 12.2. Prioritizing Backlog by User Impact

Questions to weigh before ranking items:

| Dimension | Assessment Question |
|---|---|
| Reach | How many journeys or use cases actually hit this issue? |
| Outcome impact | If fixed, how strongly will completion rates, speed, or effort improve? |
| Risk | Does it involve major security, data, availability, or compliance exposure? |
| Confidence | Is evidence backed by events, usability studies, and tickets—or mere guesses? |
| Effort | How much integration, migration, docs, and ongoing support does it require? |
| Reversibility | If the fix backfires, can we roll back or pilot narrowly? |
| Fit | Does this belong inside the golden path scope or outside it? |

Avoid rigid mechanical scoring formulas. Mandatory compliance risks or data-loss bugs outrank high-reach cosmetic tweaks regardless of volume. For UX work, frameworks like **reach × impact × confidence / effort** help structure discussion—provided everyone remembers inputs are **estimates**, not objective facts.

### 12.3. Close Every Review with Owned Next Steps

Every insight should end with:

- **Owner** of the decision and implementation.
- **Evidenced problem statement:** metrics, path/version, cohorts, sample journeys.
- **Hypothesis** linking root cause to proposed fix.
- **Planned change**, trial scope, and review date.
- **Outcomes/guardrails** watched before and after.
- **Stop or rollback criteria** if negative effects appear.

Without assigned actions, DX reviews decay into recurring slide decks instead of product iteration loops.

## 13. Evaluating Multiple Golden Paths Without Apples-to-Oranges Comparisons

HTTP APIs, queue workers, data pipelines, and databases perform **fundamentally different jobs**. Apply the same **outcome framework** while tailoring DoDs and target timelines per use case.

### 13.1. Outcome Matrix Across Paths

| Golden Path | Real Job | DoD Measuring Completion | Quality Guardrails |
|---|---|---|---|
| **Java HTTP API** | Deploy sample API to `dev` and verify serving | Repo/tests pass, artifact, runtime ready, smoke + telemetry | Network, identity, policies, logs, owner |
| **Queue worker** | Run worker consuming and processing test message | Worker deployed, test message processed, retry/ack & signals verified | Idempotency, dead-letter, queue permissions |
| **Batch job** | Run scheduled/triggered job and verify output | Job finishes cleanly, valid output produced | Retries, timeouts, resource quotas, test data |
| **Managed database** | Provision database for authorized app | Resource ready, app connects with valid identity, backup configured if needed | Encryption, access policies, backup/retention |
| **Frontend static app** | Publish web build to test environment | Artifact deployed, test URL works, health/smoke pass | Headers, exposure, policies, ownership |
| **Stream processor** | Process event stream with state/checkpoints | Test stream processed, checkpoint/restore verified | Lag, data integrity, recovery, blast radius |

Never rank the "best path" purely by minutes from request to DoD: provisioning a database and deploying an HTTP API solve different tasks. Track **task completion, self-service, friction, and quality** as shared dimensions, then compare **trends within each path/cohort** to drive decisions.

### 13.2. Outcomes for Service Owners and Operators

"Initial service creation" is only the starting outcome; IDP value extends across the lifecycle:

- Updating config/resources without special tickets.
- Upgrading runtime/template versions under support contracts.
- Locating dependency owners via the catalog.
- Tracing a faulty release from dashboard back to commit quickly.
- Executing tested rollbacks or recovery runbooks.
- Decommissioning test resources to reclaim quotas and spend safely.

Build **lifecycle-wide outcome metrics** beyond initial onboarding—while keeping each task's start/end boundaries distinct rather than mashing everything into one metric.

## 14. Operational Scorecard and Product Review Cadence

An effective platform scorecard is **concise, actionable, drill-down capable, and explicit about data confidence**.

### 14.1. Sample Golden Path Scorecard

| Item | Question Answered | Illustrative State |
|---|---|---|
| Path / scope / version | Which exact journey is measured? | `Java HTTP API 3.x / dev` |
| Population | How many valid, fully observed journeys? | `100` this period (hypothetical) |
| User outcome | How many completed DoD? | `76/100` (hypothetical) |
| Self-service | How many finished without manual operator help? | `68/100` (hypothetical) |
| Speed | Median / p90 time to outcome? | `62 / 175 min` (hypothetical) |
| Funnel | Where is the steepest drop-off? | View cohort step conversions |
| Quality | Any security, reliability, or operability regressions? | Read guardrails alongside outcome |
| Qualitative evidence | What friction did users report? | Task studies, contextual tickets |
| Data confidence | Are events missing, pending, or small-sample? | Data quality table attached |
| Next decision | Who is changing what and how will it be verified? | Owner, experiment, review date |

**Never turn scorecards into individual performance reviews.** Fine-grained traces support authorized debugging, while product reviews present cohort/journey aggregates anonymized where appropriate.

### 14.2. Suggested Operating Cadence

**Daily operations:** watch platform outages, provisioning/CD failures, and analytics pipeline drops—especially issues blocking golden paths entirely. Treat these as operational incidents, not items waiting for a DX meeting.

**Weekly or per sprint:** inspect funnels, top error codes, and recurring tickets; review recent developer feedback; adjust owned backlog items.

**Quarterly or strategic cycle:** assess per-use-case outcomes, eligible cohort adoption, support cost, version upgrade debt, developer effort trends, and long-term platform investments. Exact cadence depends on org velocity and scale, not rigid rules.

### 14.3. Roles and Responsibilities

| Role | Responsibility |
|---|---|
| **Platform product owner** | Defines jobs/outcomes, prioritizes backlog, publishes scope and decisions |
| **Platform engineering** | Instruments APIs/provisioning/CI/CD, maintains service quality and tests |
| **Developer experience / research** | Runs usability studies, interviews, friction analysis |
| **Data / analytics** | Maintains KPI definitions, data quality, cohorts, dashboards |
| **Security / SRE** | Ensures guardrails, risk controls, and operability are never compromised |
| **Service teams** | Provide real scenarios, validate business DoDs, give feedback |
| **Support** | Categorizes tickets/handoffs and closes feedback loops with platform |

Each role need not map to a separate org team. What matters is **clear ownership of outcome definitions, data integrity, and improvement decisions**—never delegating accountability to a dashboard.

## 15. Step-by-Step Guide to Rolling Out Outcome Measurement

Organizations starting out do not need complex analytics stacks on day one. Take an incremental approach big enough to yield trustworthy evidence.

### Phase 1 — Pick One Job and Define DoD

- Choose one active golden path with enough volume to observe, such as Java HTTP API.
- Interview developers and review support tickets to confirm their real job.
- Write a testable DoD: valid request → repo/build → healthy deploy → telemetry.
- Lock scope boundaries: `dev` vs. `production`, supported runtimes, support limits.
- Define primary outcome and key guardrails.

**Deliverable:** an outcome contract agreed by developers and platform owners.

### Phase 2 — Connect Identifiers and Minimum Events

- Enforce consistent service IDs and journey/operation IDs.
- Instrument accepted, provision ready/fail, CI pass/fail, deployment verified, telemetry verified.
- Link manual assistance via reason codes/tickets where permitted.
- Add checks for duplicates, missing events, clock skew, and access control.
- Set observation windows and rules for pending/cancelled journeys.

**Deliverable:** a trustworthy journey fact table—even before fancy dashboards.

### Phase 3 — Establish a Baseline

- Compute completion rates and TTFHD with sample sizes and percentiles.
- Separate self-service vs. assisted, failed vs. pending, and path/version/cohorts.
- Build a funnel and spot high-latency stages.
- Audit a handful of end-to-end journeys to verify metrics match reality.
- Run a few usability observations or interviews to confirm root causes.

**Deliverable:** baseline scorecard explicitly disclosing data limitations.

### Phase 4 — Test One Clear Improvement

- Pick one evidenced friction point within platform control.
- Write a hypothesis, success criteria, guardrails, and comparison method.
- Ship a scoped change with rollback readiness.
- Track post-change outcomes—not merely clicks on the new feature.
- Document findings and next questions.

**Deliverable:** an evidence-backed product decision rather than guesswork.

### Phase 5 — Expand Across Paths and Lifecycles

- Standardize the metric dictionary and versioned event schemas.
- Add worker, batch, and database paths with workload-specific DoDs.
- Expand outcomes to lifecycle jobs: upgrades, rollbacks, decommissioning.
- Balance platform metrics against security, cost, and reliability guardrails.
- Sustain user research, support feedback, and regular backlog reviews.

**Deliverable:** an IDP evaluation system centered on live user value across journeys.

## 16. Quality Checklist for Evaluating Golden Paths

### Goals and Outcomes

- [ ] Clear job-to-be-done, user personas, and in-scope use cases defined.
- [ ] DoD reflects user needs rather than raw tool states.
- [ ] Outcomes separated from outputs and long-term impact.
- [ ] At least one task completion metric paired with quality guardrails.
- [ ] Criteria tailored to workload semantics; not forcing HTTP probes on every path.
- [ ] Unit of analysis, start/end timestamps, reporting period, and observation window published.

### Data Quality

- [ ] Journey, service, operation, and deployment carry correlation IDs.
- [ ] Events emit from authoritative sources under versioned schemas.
- [ ] Pending, abandoned, failed, rejected, out-of-scope, and completed states separated.
- [ ] Duplicates, late arrivals, clock skew, and missing signals handled explicitly.
- [ ] Denominators, sample sizes, and percentiles calculated accurately.
- [ ] Segmented appropriately by path, version, environment, and workload type.
- [ ] Developer privacy and internal data governance respected.
- [ ] Aggregate KPIs drill down cleanly to concrete journey evidence.

### Interpretation and Improvement

- [ ] Guardrails reported alongside speed and completion metrics.
- [ ] Correlation never claimed as causation without supporting evidence.
- [ ] Qualitative studies and tickets explain why friction happens.
- [ ] Adoption measured against eligible population, never treated as sole success proof.
- [ ] Changes backed by hypotheses, validation designs, and stop/rollback triggers.
- [ ] Reviews yield backlog actions with named owners and review dates.
- [ ] Incomplete/failed journeys analyzed alongside successes.
- [ ] Scorecards disclose scope boundaries, data gaps, and confidence levels.

## 17. Practical Exercises

### Exercise A — Designing Metrics for a Worker Golden Path

A platform has a golden path creating **notification-worker** from a template, provisioning queue permissions, and deploying to `dev`. Product leadership wants to "boost adoption," while developers say they often cannot tell whether their worker actually receives messages.

Propose:

1. A job-to-be-done and DoD verifiable with a test message.
2. At least six events from request through message processing, including correlation IDs.
3. Formulas for completion rate, time to first healthy processing, and self-service rate.
4. Guardrail metrics covering retries, dead-letters, queue permissions, data, and resources.
5. A usability task study uncovering why users distrust "deploy success" status.
6. One improvement proposal and experiment plan with stop criteria.

### Exercise B — Funnel Analysis and Prioritization

Across 120 valid journeys on a path, counts clearing each milestone are:

| Milestone | Journeys Passed |
|---|---:|
| Accepted | 120 |
| Provision ready | 114 |
| CI pass | 103 |
| Deployment healthy | 89 |
| Telemetry verified | 75 |

Assuming all journeys completed their observation window and milestones are sequential, calculate:

- End-to-end completion rate when DoD includes telemetry.
- Stage-to-stage conversion rates.
- Which stage loses the largest number of journeys?
- One plausible root cause per major drop-off step.
- Additional data required to avoid jumping to wrong conclusions.
- One backlog item with primary outcome and guardrails for validation.

*Hint:* final completion rate is **75/120 = 62.5%**. Drop-offs per step are 6, 11, 14, and 14 respectively. Funnel tables alone never prove root causes.

### Exercise C — Spotting Metric Gaming

A team reports:

> "Our golden path is 35% faster because we removed post-deploy checks and marked status successful right when CD applies the manifest. Support tickets dropped because we hid the help button."

Explain:

1. Why this does not prove user outcomes improved.
2. Which DoD criteria and guardrails were compromised.
3. Which metric definitions and authoritative event sources must be restored.
4. How to verify genuine developer task success.
5. How to speed up the flow safely without stripping safety or support access.

### Self-Check Questions

1. How do activity, output, user outcome, and long-term impact differ?
2. Why does the count of created repositories fail to prove golden path success?
3. How do you define first healthy deployment without equating it to resource creation?
4. How should task completion rates treat pending or rejected journeys?
5. How does self-service completion differ from total completion?
6. Why does a lower median TTFHD not prove every developer got faster?
7. Which identifiers are essential to stitch portal, CI, deployment, and telemetry into one journey?
8. When should you run a task usability study instead of forcing an A/B test?
9. Why can you not compare HTTP API speed and stateful stream processor speed with a single raw number?
10. When a KPI rises while a guardrail drops, how should the product owner decide?
11. What biases distort before/after comparisons of golden path releases?
12. What tangible output must follow every scorecard review so improvement does not stall at reporting?

**Exercise completion criteria:** proposals must connect **job → DoD → events/evidence → metrics → diagnosis → intervention → validation**, specifying denominators, observation windows, guardrails, and execution owners.

## Conclusion

Evaluating a golden path means evaluating **the work developers actually complete**, not counting portal visits, template runs, or provisioned resources. An Internal Developer Platform delivers value when its service catalog, self-service APIs, provisioning, CI/CD, guardrails, and observability enable developers to **finish tasks within promised self-service boundaries, backed by live operational evidence and clear support**.

A trustworthy measurement system relies on use-case-specific DoDs, reproducible metric definitions, correlated events, missing-data discipline, funnel/cohort breakdowns, and qualitative research. Always read outcomes alongside security, reliability, cost, and operability guardrails to avoid optimizing fragile vanity numbers. When platform teams continuously convert insights into hypotheses, controlled validations, and owned product improvements, golden paths function as **a genuine internal product serving developer outcomes**.
