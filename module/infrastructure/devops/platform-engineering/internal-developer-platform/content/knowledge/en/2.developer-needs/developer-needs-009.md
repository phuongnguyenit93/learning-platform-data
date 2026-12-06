# Defining Success Criteria for Each Self-Service Journey

## 1. Why Does Each Self-Service Journey Need Its Own Success Definition?

An **Internal Developer Platform (IDP)** within **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** is an **internal product**: it helps developers create services, provision resources, and deploy via standard paths (*golden paths*), while providing a service catalog, software templates, self-service APIs, guardrails, and ways to observe developer experience quality.

A very easy mistake when building an IDP is equating **a feature executed** with **the user's job completed**. For example:

- Portal displays "Success" when a new repository is created, yet the service cannot deploy.
- API returns HTTP **202 Accepted** for a database request, yet provisioning isn't done or the app cannot connect.
- Pipeline finishes green, yet the new version fails post-deployment health checks.
- Catalog finds a service, yet the owner switched teams or the runbook is outdated.
- An "onboard" workflow for a running app imported metadata, yet reports misinterpret it as the service being fully migrated.

Those signals help measure **one step** but do not prove users are well served. A self-service journey needs a **verifiable destination**, safety conditions, and error-handling boundaries.

> **Self-service success criteria** are a set of observable conditions, agreed upon by accountable stakeholders, showing that a user segment has **completed the job-to-be-done** with acceptable autonomy, quality, and risk.

No single "success" criterion fits every journey. **Creating a service**, **provisioning a database**, **deploying**, **finding an owner**, **investigating an error**, and **adopting an existing app** differ in outcomes, preconditions, risks, and verifiers.

After this lesson, learners can:

1. Define boundaries and endpoints for a journey from a Jobs-to-be-Done perspective.
2. Distinguish **technical success**, **task success**, **self-service success**, and **product outcome**.
3. Write testable acceptance criteria for each journey and abnormal states.
4. Choose lead time, completion, effort, reliability, and guardrail metrics with exact measurement definitions.
5. Design event telemetry correlating steps across portal, CLI, API, CI/CD, and infrastructure platforms.
6. Set realistic targets from baselines, pilots, and risk levels instead of arbitrary numbers.
7. Use results to decide whether to expand, fix, or stop a golden path.

## 2. Four Levels of "Success" to Keep Separate

### 2.1. Technical Operation Success

A system returns a response matching the technical contract of **the step it owns**: creating a repo, accepting a request, running a job, creating a resource, or returning catalog records. Worth measuring for diagnostics, yet it does not prove the whole job finished.

For example, **repository_created** only means the repository exists. It says nothing about whether the app runs, holds deploy permissions, or meets operational standards.

### 2.2. End-to-End Task Success

The user achieves **the outcome they started the journey for**, verified against clear conditions. Example: an HTTP API is deployed to staging, the endpoint responds, required checks pass, and the service has an owner/telemetry. This is typically the **primary outcome** of a journey.

### 2.3. Self-Service Success

The user completes the job **without manual intervention outside the published self-service workflow**. Clarify the distinction between:

- User reads guidance and fixes a self-handleable error: still counts as self-service.
- System checks quotas/policies and executes defined automated approvals: still counts as self-service.
- User has to privately message a platform engineer to fix backend state: **not** independent completion.
- An exception request intentionally goes through human review: may count as **exception journey success**, yet should not be lumped into the standard self-service denominator if ineligible upfront.
- A routine task needs human approval merely because the workflow isn't automated yet: reflects a self-service gap—do not mask it as "approved."

**Self-service does not mean zero humans ever.** It means eligible users know how to complete the steps promised by the product without relying on unscheduled manual interventions.

### 2.4. Platform Product-Level Success

A golden path may serve early testers well yet fail to deliver meaningful value at scale if:

- Only a tiny segment can access it.
- Platform support/on-call costs spike.
- Template, version, and API maintenance lacks an owner.
- Policies are bypassed in exchange for speed.
- Users fall back to personal scripts because workflows lack valid branches.

At the product level, combine **end-to-end value, eligible segment reach, lifecycle cost, reliability, and safety**. Do not merely report "10 templates shipped" or "1,000 portal opens."

### 2.5. Illustrating the Four Levels

| Job | Technical Success | Task Success | Self-Service Success | Product Success |
| --- | --- | --- | --- | --- |
| Create HTTP API | Repository and pipeline created | Service deployed, endpoint verified, owner/telemetry present | Developer finishes without off-path manual help | Many eligible teams succeed steadily; less support; guardrails hold |
| Provision staging PostgreSQL | Request accepted; resource provisioned | Workload connects cleanly with valid permissions | Developer avoids needless manual provisioning waits | Cuts lead time/tickets without raising bad permissions or orphans |
| Deploy application | Job runs successfully | Target version serves per health/rollout checks | Service owner self-deploys within permissions/policies | Safer deploys, less rework, no burden shifted to SRE |
| Find owner | Catalog query returns results | Finds accurate owner and fitting contact/runbook | Finds independently without asking across chat | Metadata trustworthy, fast discovery, accountable updates |

## 3. Template for Defining a Measurable Journey

Before writing KPI targets, define the **journey**—a job in a specific enough context.

### 3.1. Seven Elements to Specify

1. **User and context (cohort):** newcomer or familiar developer, role, workload type, staging/production, permissions, and risk tier.
2. **Trigger / JTBD:** when the need arises and what progress the user seeks.
3. **Start point:** which event marks the genuine start of a valid job.
4. **Eligibility:** which service types, profiles, quotas, permissions, and policies fall under the self-service promise.
5. **End point:** which signals—and which authoritative system or person—verify a usable outcome.
6. **Error and exception branches:** how terminal states are handled on denial, waits, retries, cancellations, or ineligibility.
7. **Guardrails and accountability:** security, audit, reliability, support, and operational constraints to uphold.

Writing these cleanly prevents **pretty UIs that deliver no outcome**, or **metrics rising merely because event triggers moved**.

### 3.2. Journey Specification Template

~~~yaml
journey_id: create-http-api-staging
user_segment: "Developer on team authorized to create HTTP APIs"
trigger: "Starting a new service with no production consumers yet"
desired_job: >
  Have a staging-deployable HTTP API meeting test,
  policy, and observability standards.
eligible_scope:
  workload_types: ["http-api"]
  environments: ["staging"]
  template_profiles: ["http-api-standard"]
start_condition: "Developer initiates a valid service creation job"
completion_conditions:
  - "Repository and pipeline linked to accurate service ID and owner"
  - "Build, test, and policy checks pass"
  - "Target version deploys to staging and passes endpoint check"
  - "Links to logs, metrics, and support path exist"
self_service_rule: >
  No external manual intervention required outside the workflow
  published for the eligible cohort.
failure_and_exit:
  - "Errors return reason_code and remediation guidance"
  - "Canceled or exception-routed cases tracked separately"
guardrails:
  - "Never grant permissions outside policy"
  - "Never leave services missing owner or deploy trail"
measurement_window: "Defined separately before pilot"
~~~

This is a **didactic analysis template**, not an official IDP YAML schema. In production systems, align data types, versioning, owner identities, and exact event definitions.

### 3.3. Separating Eligible Cases from Exceptions

For instance, a staging API may qualify for the golden path if its runtime is supported, resource needs fit quota, and the team holds permissions. A multi-region production system with bespoke data recovery **does not automatically belong in the same journey**.

Do not:

- Label unsupported exceptions as standard-path "failures" if they sit outside committed scope.
- Exclude failures of **eligible** cases after the fact upon realizing the workflow lacked support.
- Alter eligibility definitions after seeing numbers just to polish success rates.
- Merge portal, CLI, and API channels into one denominator before confirming they measure the same job.

Publish **denominators, exclusion reasons, and out-of-scope shares**; out-of-scope demand feeds directly into roadmap prioritization.

## 4. Turning Success Criteria into Testable Acceptance Conditions

A criterion like "create services fast, simply, and safely" sets good direction yet cannot be tested. Convert it into **observable or verifiable** conditions along the journey.

### 4.1. Using Given–When–Then for Functional Conditions

Example request to create a staging HTTP API:

~~~gherkin
Feature: Create supported HTTP API on staging

Scenario: Eligible developer creates a usable service
  Given a developer is authorized for the target team
    And the requested workload and profile are supported
    And the team's quota permits the request
  When the developer submits a valid service creation request
  Then the platform records a unique job and service identity
    And the repository and pipeline are linked to the verified owner
    And required build, test, and policy checks pass
    And the target version is deployed and endpoint verification passes
    And the resulting service has usable logs and metrics links
    And the user can find the completed outcome and support guidance

Scenario: A request violates the policy
  Given the requested configuration is not permitted
  When the developer submits the request
  Then the platform must not provision the forbidden resource
    And the response identifies an authorized remediation path
    And the decision is auditable without exposing secrets
~~~

This is an **illustrative scenario**, not an executed test. Real implementations replace statements with concrete assertions against APIs, CI/CD, service catalog, IAM, and observability.

### 4.2. Combining Four Criterion Groups

| Criterion Group | Question | Example |
| --- | --- | --- |
| **Functional outcome** | Is the output usable? | Database connects cleanly via valid workload identity |
| **Experience & autonomy** | Can users self-serve and see status? | No private messages to platform; errors include fixes |
| **Performance & reliability** | How long does it take; where does it fail? | Track P50/P90 lead time, completion, retries per cohort |
| **Guardrails** | Are mandatory constraints upheld? | No quota overruns, no excess privileges, complete owners and audits |

Never accept based on speed alone. A fast DB provisioning API that grants wrong permissions, skips backups, or leaves orphaned resources **fails the platform's purpose**.

### 4.3. Completion Criteria Differ from Diagnostic Criteria

Within a workflow, multiple milestones may exist:

~~~mermaid
flowchart TD
    A[Valid job started] --> B[Inputs and permissions checked]
    B --> C[Request accepted / queued]
    C --> D[Technical step executes]
    D --> E[Technical output exists]
    E --> F[Verify usability and guardrails]
    F --> G[Job completed per JTBD]
    B --> X[Ineligible / rejected with reason]
    C --> Y[Waiting with owner and status]
    D --> Z[Error with fix guidance / retry / rollback]
    Z --> D
    F --> Z
~~~

Milestones B–E are **diagnostic events**. Milestone G is **task completion**. Branches X/Y/Z must be preserved to spot improvement opportunities rather than silently dropped from metrics.

## 5. Setting Success Criteria for the New Service Creation Journey

### 5.1. Scope

**Users:** developers authorized to create a service within supported workloads. **Trigger:** team needs a new service. **Output:** service deployed and usable in target environment, not merely scaffolded source code.

### 5.2. Criteria Matrix

| Component | Acceptance Condition | Who / What Can Verify |
| --- | --- | --- |
| Right path | User knows fitting template for workload; version still supported | Users via usability tests; template metadata |
| Identity & ownership | Unique service ID; verified owner linked in catalog | Catalog / identity service |
| Repository | Repo created with code and configs from maintained template | SCM and workflow status |
| CI | Standard build/test/quality checks execute | CI/CD run with correlation ID |
| Policy | Configs/permissions/quotas valid; no bypassed checks | Policy engine and audit |
| Deployment | Target version deploys to requested environment; health checks pass | Deployment control plane and runtime |
| Observability | Logs, metrics, tracing, or links sufficient for workload | Telemetry and service catalog |
| Operational guidance | Owner, runbook/support path, common error fixes present | Owner and service catalog |
| Completion | User confirms knowing endpoint and usable status; system checks pass | Verification event and task check |

### 5.3. Never Equate Repo Creation with Completion

Example: 50 cases start, 48 create repos, 43 pass CI, 40 deploy to staging, and 38 satisfy owner/telemetry completion criteria. These are **hypothetical figures**:

- Repository creation rate = **48/50 = 96%**.
- End-to-end verified completion = **38/50 = 76%**, assuming all 50 cases are valid and past evaluation maturity.

Reporting only 96% hides post-repo friction. Meanwhile, classify the 12 incomplete cases into **failed, canceled/abandoned, exception-routed, or still open**, instead of blaming all 12 on pipeline bugs.

### 5.4. Scenarios Requiring Dedicated Criteria

- **Wrong template picked:** fix path without creating duplicate or ownerless resources.
- **Insufficient permissions:** explain denial and valid access-request path without leaking sensitive data.
- **Pipeline failure:** contextual errors and safe retries; never auto-grant broader permissions just to "turn green."
- **Partial creation failure:** inventory/cleanup or reconciliation so no orphaned resources remain.
- **Off-standard workloads:** transparent exception routing without misrecording as golden-path success.
- **CLI/API users:** identical policies and completion definitions as the portal, never tracked separately just for using another UI.

**Primary metrics:** time to first verified deploy, task completion, self-service completion. **Secondary metrics:** first-pass success, retries, handoffs, tickets per case. **Guardrails:** owner, policy, quota, vulnerability checks, and half-built resources.

## 6. Setting Success Criteria for Self-Service Resource Provisioning

### 6.1. From "Provisioned" to "Application Usable"

Example: a developer wants PostgreSQL for a staging HTTP API. The job does not end when the DB service reports **provisioned**; it ends when **the workload holds permissions and connects**, the resource matches profile/owner, safety policies hold, and operational support links exist.

Typical steps:

1. Select service with existing identity, eligible environment, and profile.
2. Validate quota, data rules, creation permissions, and policy limits.
3. Receive request ID and trackable status.
4. Provision and configure connectivity/secret references via approved mechanisms.
5. Verify usability from the appropriate environment.
6. Link resource to owner and service in catalog/inventory.
7. Return clear results, operational guidance, and revocation steps when unused.

### 6.2. Acceptance Criteria per Branch

| Outcome Type | Exact Criteria | How to Observe |
| --- | --- | --- |
| **Success** | DB matches profile; workload passes connectivity check with valid permissions; catalog logs owner, env, lifecycle | Provisioning state + secret-free connection check |
| **Justified wait** | User sees status, owner, reason, and next step | Timestamped workflow event / ticket |
| **Valid rejection** | Out-of-quota/policy request blocked; user gets explanation and fix/exception path | Policy decision + audit |
| **Retryable failure** | Error code clear, request trackable, retry creates no duplicates | Correlation ID, idempotency key, inventory |
| **Partial failure** | Reconciliation/cleanup runs; no uncontrolled orphaned permissions/resources | Resource inventory, cleanup state |
| **Revocation** | Resource retired safely after checking retention, permissions, and owner | Lifecycle / audit record |

A request rejected **correctly by policy** is a **policy-control success**, yet **not** task completion for "obtain a usable database." Report policy outcomes separately from task outcomes; avoid inflating completion rates by counting denials as "successfully processed."

### 6.3. Why HTTP Status Is Not a Completion Criterion

Asynchronous API example:

~~~http
POST /platform/v1/resources/databases
Content-Type: application/json
Idempotency-Key: db-orders-staging-001

{
  "service_id": "orders-api",
  "environment": "staging",
  "profile": "small-standard"
}

HTTP/1.1 202 Accepted
Content-Type: application/json

{
  "request_id": "req-9812",
  "state": "accepted",
  "status_url": "/platform/v1/requests/req-9812"
}
~~~

This example illustrates a contract, **not an existing API**. HTTP 202 means accepted for processing; it does not guarantee readiness. Provisioning workers may take time, wait on capacity, fail, or create the instance before permissions sync.

Distinguish **accepted → validating → provisioning → verifying → usable**, alongside **blocked, denied, failed, cancelled, and cleaning_up**. Emit **usable** only after end-to-end verification, not when a user hits Refresh.

### 6.4. Metrics to Watch

- **Request-to-usable lead time:** from valid request start to verified app usability; report P50/P90 and open cases.
- **Eligible self-service completion:** share of in-scope requests finishing without manual execution.
- **First-pass connection success:** share connecting without extra request/permission fixes beyond normal steps.
- **Handoff / wait time:** waiting on decisions, capacity, or info; segmented by reason.
- **Retry / reconcile / cleanup rate:** catches duplicate creations or mid-flight failures.
- **Guardrails:** wrong permissions, quota breaches, secret exposure, missing owners, missing backup policies, orphaned resources.

Measuring only backend provisioning time while ignoring permission waits and connection setup **optimizes one slice** while leaving end-to-end UX unimproved.

## 7. Setting Success Criteria for Version Deployment

### 7.1. Defining "Deployed"

Developers want **a target version running properly in the specified environment**. When a pipeline turns green, the service may still lack traffic, fail readiness checks, or sit mid-canary. Separate:

- **Build success:** valid artifact.
- **Deployment operation success:** orchestrator accepted/applied the change.
- **Rollout verification success:** target version is live; health/readiness and monitoring signals meet defined thresholds.
- **Task success:** change deployed and verified per app criteria; user sees status and support path.
- **Release outcome:** post-deploy product evaluation tracking regressions and user impact over an appropriate window.

Not every deploy verifies business correctness via a single health endpoint. Use **workload-appropriate checks** such as smoke/contract tests, operational metrics, version markers, and post-deploy verification. Avoid treating an HTTP 200 health check as proof against bugs.

### 7.2. Acceptance Criteria for Deployment Paths

| Component | Testable Condition |
| --- | --- |
| Identity & permissions | User/workload authorized; controls match environment |
| Artifact | Traceable version, digest, and provenance |
| Policy & checks | Mandatory checks executed; valid exceptions audited |
| Deployment | Target environment, version, and rollout status clearly recorded |
| Verification | Appropriate smoke/readiness/metrics pass |
| Observability | Links to logs, metrics, traces, deploy history, and owner |
| Failure | Clear reason, pause/rollback, or fitting recovery path |
| Completion | Developer knows running version and confirming evidence |

### 7.3. Job Groups That Must Not Be Merged

- **Staging deployment** may use full automation under standard profiles.
- **Production deployment** may carry change controls, rollouts, and human sign-off per system rules.
- **Rollback** is its own job with version/behavior restoration criteria.
- **Database schema migration** may not roll back via code redeploy; needs dedicated data/recovery criteria.

Never mix an ineligible production release into the staging self-service denominator merely because both use CI/CD. Likewise, a failed rollback cannot be judged solely by a green restore job.

### 7.4. Metrics and Safeguards

**Primary:** share of eligible deploys passing verification; end-to-end lead time from release trigger to healthy running version. **Secondary:** retries, pipeline errors, manual help, intentional approval waits, rollback rate, and error diagnosability.

**Guardrails:** no bypassed policies, no leaked secrets, audited changes, no service error spikes past thresholds, rollback/recovery works as promised. Do not apply one incident threshold uniformly across apps of differing criticality.

## 8. Setting Success Criteria for Discovery and Info Lookup

Not all self-service creates or alters infrastructure. **Finding the right service and accountable person** is also valuable self-service.

### 8.1. JTBD

> When receiving an alert for an unfamiliar service, the on-call responder wants to identify the current owner, dashboards, and relevant runbook so they can begin incident triage without asking across multiple teams.

**Start point:** user starts looking up a service or operational owner. **End point:** finding information that is **accurate, viewable within permissions, and actionable**—not merely any search hit.

### 8.2. Success Criteria

| Level | Example |
| --- | --- |
| Technical | Search returns catalog entries |
| Task | User picks right service, verifies owner, and opens useful runbook/dashboard links |
| Self-service | No need to ask chat channels who currently owns it |
| Guardrail | Results respect access controls, hide sensitive metadata, and have accountable owner updates |

A catalog with **100% registered services** yet wrong owners on 20% of records still fails the JTBD for trustworthy info. Thus measure **accuracy and freshness of critical fields** alongside metadata coverage.

### 8.3. How to Verify

- Observe users performing a concrete task: "find the owner and runbook for this alerting service."
- Cross-check results against an authoritative ownership source; never use the catalog record itself as both answer key and test subject.
- Measure time to **accurate answer** and rate of follow-up inquiries.
- Track zero-result searches, stale-record hits, and user feedback.
- Separate users with valid access who couldn't find info from users **lacking access permissions**; each needs a different fix.

**Primary:** verified task success and time to accurate info. **Guardrails:** access control, data ownership, accuracy, and update workflows when teams transfer services.

## 9. Setting Success Criteria for Self-Diagnosis and Error Recovery

An IDP easy to use only when everything succeeds is not trustworthy self-service. Developers must know **what broke, how far they can self-fix, and when to route to the right owner**.

### 9.1. Defining the Recovery Job

> When a pipeline or provisioning fails, the developer wants to identify the real cause and right action so they can resume work or escalate to the accountable person without blind trial-and-error.

Within this scope, two outcomes are valid:

1. **Self-recovery:** user applies guidance within their permissions and finishes the job.
2. **Safe escalation:** error sits outside user permissions/control; system classifies accurately, preserves state, and routes to the accountable owner with full context.

Do not count safe escalation as **independent self-service completion**, though it can count as **error-support mechanism success**. Report the two rates separately so escalating tickets never masquerades as "automation success."

### 9.2. Acceptance Criteria

- Common errors carry **reason_code**, stage, and affected request.
- Messages indicate next user actions within granted permissions.
- Correlation ID, log/status links, and support owner are provided.
- Retries are safe—never creating duplicate resources or bypassing policies.
- If rollback/cleanup is needed, status and outcome trails exist.
- Cases correlate back to the original job to show **whether it ultimately succeeded**.
- Users are never asked to paste tokens, secrets, or sensitive data into tickets.

### 9.3. Fitting Metrics

| Outcome | Metric |
| --- | --- |
| Self-diagnosis | Share of users identifying failing step/reason accurately in task tests |
| Self-recovery | Share of eligible failed cases resolved independently |
| Accurate escalation | Share of escalations reaching the right owner with full correlation ID |
| Time | Time from error encounter to fix action or safe escalation |
| Effort | Unnecessary retries, team bounces, and reopened tickets |
| Safety | Retries causing duplicate resources, policy bypasses, or lost audit trails |

**Never target "zero visible errors" by hiding errors.** The goal is reducing avoidable errors, handling failures cleanly, and guiding users safely toward completion.

## 10. Setting Success Criteria for Adopting Existing Operational Apps

Brownfield apps carry existing data, consumers, SLOs, pipelines, and permissions. **Adopt existing** must not be equated with **create new** or **full migration**.

### 10.1. Splitting Adoption Scope into Distinct Jobs

| Brownfield Journey | Verified Endpoint | What Must Not Be Inferred |
| --- | --- | --- |
| Register in catalog | Service has verified ID, owner, and repo/runbook links | Does not mean runtime migrated |
| Wire observability | Metrics/logs/alerts accessible and meaningfully verified | Does not prove all SLOs improved |
| Assess policy drift | Gap report, risk level, and remediation owner recorded | Does not mean fully remediated |
| Migrate one pipeline | New workflow deploys target version and passes compatibility checks | Does not mean all other workflows changed |
| Upgrade runtime | New version runs cleanly, smoke/contract tests pass, rollback/restore planned | Does not guarantee zero remaining risk |
| Migrate infra or data | Cutover meets verification and ops criteria; consumer/data consistency verified | Green migration job alone is insufficient |

### 10.2. Example: Catalog-Only Scope

**User:** service owner accountable for a running production API. **Trigger:** wants service discoverable and better supported. **Scope:** import metadata into catalog, **changing zero runtime/network/database**.

**Success criteria:**

1. Unique service ID; accurate repository and deployment links.
2. Owner/on-call verified by an authorized person, not copied blindly from old READMEs.
3. Runbooks, logs/metrics, and support channels point to the live system.
4. User passes a task test locating the service from the catalog.
5. Zero out-of-scope production changes; metadata edits audited.
6. Adoption status states **catalog-only**, never "fully migrated."

**Primary metrics:** share of eligible services with verified ownership, time to find owner/runbook, scoped adoption completion. **Guardrails:** never overwrite accurate metadata with stale data; never alter out-of-scope resources.

### 10.3. Example: Pipeline Change Scope

For apps serving live traffic, criteria also require:

- Existing artifacts, secrets, deploy permissions, and CI conditions reconciled.
- Client/consumer contracts, environments, and change risks reviewed.
- Viable rollout/rollback or recovery plan accepted by the owner.
- New pipeline deploys a test version with fitting checks.
- Service maintains operational/SLO signals used as guardrails.
- Way to halt or revert to the old path if regressions appear.

**Never promise database migrations roll back as easily as redeploying code.** Newly written data, incompatible schemas, and concurrent consumers can block rollback; criteria must match dedicated migration/restore designs.

### 10.4. Never Compare Durations of Non-Comparable Jobs Directly

Time to first deploy for a staging HTTP API may take minutes; changing CI/CD for a production API with many consumers may properly span days. That **does not prove brownfield support is inefficient**. Compare against baselines **within the same job type, scope, environment, and risk tier**.

## 11. Setting Success Criteria for Post-Create / Post-Adopt Lifecycle

Self-service does not end at "create" or "adopt." Developers still need to **resize quotas, update runtimes, rotate secrets, debug incidents, and decommission resources**.

### 11.1. Modifying Resources Within Bounds

Example: developer wants to raise staging database quota within an allowed profile.

**Completion:** actual quota/profile updates, app retains connectivity, change is audited, owner and status reflect truth. If quota disallows, workflow returns clear explanation and exception path instead of creating a second resource.

**Metrics:** time to verified change, independent completion rate, failed resize and recovery counts. **Guardrails:** stay within capacity/policy, preserve data recoverability.

### 11.2. Managing Template and Runtime Versions

**Completion:** service upgrades to a supported version while running cleanly, passing tests and compatibility checks; owner knows what changed and support channels. Bumping a version string in a manifest alone is insufficient.

Never assume updating a base template auto-updates previously generated repositories. If upgrade/diff tools exist, measure upgrade success rate, rework, regressions, and rollback capability.

### 11.3. Decommissioning Services or Resources

**Journey:** service owner wants to retire a service with no valid remaining consumers.

**Success:** consumers and retention rules confirmed; traffic/jobs stopped safely; resources and permissions revoked; data retained/deleted per policy; catalog/inventory updated; audits and verification checks complete.

Never use "resource deleted" as the sole criterion: deletion may succeed while leaving secrets, DNS, permissions, cron jobs, or policy-violating data behind. When data must stay, success may be **retired with retained data under policy**, not wiping everything.

### 11.4. Lifecycle Journey Map

| Stage | User Job | Verified Outcome |
| --- | --- | --- |
| Discover | Find right owner/template/runbook | Accurate, actionable info |
| Initialize | Create new service | Service deployed and observable |
| Provision | Obtain database/queue/cache | Usable by workload and policy-compliant |
| Deploy | Ship new version to environment | Target version serves under conditions |
| Diagnose / recover | Understand error and resume work | Self-recover or safely escalate to right owner |
| Change / upgrade | Update profile/runtime | System runs cleanly post-change, verified |
| Adopt existing app | Apply IDP capabilities by scope | Owner/contracts/compatibility verified |
| Decommission | Remove dependencies and resources | No unintended usage; data/retention policy-compliant |

## 12. Choosing Metrics with Exact Measurement Definitions

Acceptance criteria define conditions **one case** must meet. Metrics show how **a group of cases** performs over time. Good metrics track outcomes, not merely UI clicks or request counts.

### 12.1. Core Metrics

| Metric | Operational Definition | What Must Be Specified |
| --- | --- | --- |
| **Task completion rate** | Share of valid started cases meeting completion criteria | Cohort, observation window, open/canceled handling |
| **Self-service completion rate** | Share of eligible cases completed independently per contract | What "off-path manual help" means |
| **First-pass success** | Share of cases succeeding without defined rework | How auto-retries, validations, and config errors classify |
| **End-to-end lead time** | Elapsed time from start milestone to verified outcome | Start/end anchors, case types, P50/P90, unfinished cases |
| **Handoff count / latency** | Count and duration of transfers across owners/teams | Whether valid approvals count |
| **Retry / rework rate** | Share of cases needing repeats or prior-step fixes | Deduplicating requests by case and attempt |
| **Abandonment / cancellation** | User stops or cancels before completion | Active cancel vs. inferred timeout |
| **Time to recovery** | From error to remediation or safe state | Separate user-fixed vs. infra bugs |
| **Support load** | Tickets, support minutes, or manual escalations | Divide by eligible jobs, not raw ticket count |
| **Guardrail compliance** | Share of cases/resources meeting mandatory rules | Actual checks and insufficient-data branches |

### 12.2. Basic Formulas

For a defined cohort and clear open-case policy:

\[
\text{Task completion rate} =
\frac{\text{cases completed per JTBD criteria}}
{\text{valid started cases in denominator}}
\]

\[
\text{Self-service completion rate} =
\frac{\text{eligible cases completed without off-path manual intervention}}
{\text{self-service eligible cases}}
\]

\[
\text{Support incidence per 100 cases} =
100 \cdot
\frac{\text{cases needing off-path manual support}}
{\text{valid cases in cohort}}
\]

**Never apply formulas lacking a denominator.** If a dashboard logs 300 successes without capturing failures or abandonments, completion rate cannot be calculated.

### 12.3. P50/P90 and Duration Distributions

For completed jobs, report:

- **P50:** duration within which roughly half of cases finish.
- **P90:** duration within which roughly 90% of cases finish.
- **Completion rate before a threshold:** use only with cohort-agreed targets.

Percentiles computed **only on completed cases** create an illusion of improvement: if users abandon hard cases, only easy ones remain. Report **counts of started, completed, failed, abandoned, and in-progress cases** alongside them, watching for **right censoring** on cases lacking full observation windows.

Never sum **step-level P90s** and call it end-to-end P90: distribution percentiles do not add linearly. Likewise, with parallel steps, wall-clock job time does not equal the sum of all step durations.

### 12.4. Measuring Active, Waiting, and Rework Time

Suppose a database provisioning job runs:

| Interval | State | Illustrative Duration |
| --- | --- | ---: |
| Prepare info | Developer active | 10 min |
| Wait for permission review | Waiting on decision | 120 min |
| Provisioning | System executing | 15 min |
| Fix connection config | Developer rework | 20 min |
| Test connection | Developer and system | 5 min |

If steps **run sequentially with no other gaps**, lead time is **170 minutes**. The 120-minute wait accounts for roughly **70.6%** of lead time. This is a **constructed numerical example**, not a real organizational process.

Cutting provisioning from 15 to 10 minutes saves only 5 minutes; if permissions are the main wait, end-to-end impact stays tiny. Conversely, dropping needed approvals without policy guardrails creates risk; aim to **automate verifiable standard checks**, not arbitrarily drop protections.

### 12.5. Distinguishing Usage from Success

Counts like templates opened, requests/sec, Deploy clicks, or catalog services are **usage/output metrics**. They help plan capacity and track adoption, yet must pair with **task success**.

**Golden-path adoption** makes sense only when the denominator is **eligible jobs**:

\[
\text{Eligible adoption rate} =
\frac{\text{eligible jobs choosing the golden path}}
{\text{total jobs within supported scope}}
\]

Never force bespoke workloads into the denominator to complain adoption is low, nor inflate adoption by mandating an ill-fitting flow. When users skip the golden path, investigate whether it's hard to find, lacks permissions, lacks features, hides status, or faces a valid exception.

## 13. Designing Event Telemetry to Measure One Job Accurately

An IDP journey can cross portal, CLI, API, SCM, CI/CD, policy engine, provisioning, runtime, and catalog. If each tool logs separately without a shared ID, knowing **whether one developer finished the job** is hard.

### 13.1. The Unit Is Case/Job, Not API Request Count

A single case may:

- Fire multiple requests from browser retries.
- Run multiple attempts after pipeline failures.
- Start in the portal and continue via CLI.
- Wait on approvals in an asynchronous workflow.
- Create multiple resources and clean up some on error.
- Be canceled by the user with a new request filed later.

Define:

| Identifier | Meaning |
| --- | --- |
| **case_id / job_id** | One execution of the job the user wants to finish |
| **request_id** | An API/workflow call belonging to a case |
| **attempt_id** | One execution or retry of a step |
| **service_id / resource_id** | Object created, used, or modified |
| **correlation_id / trace_id** | Cross-system trace link |
| **event_id** | Unique event identifier for deduplication |

Do not use user ID as case ID: one person runs many jobs, and one case can involve multiple helpers during valid support.

### 13.2. An Illustrative Event

~~~json
{
  "event_id": "evt-31502",
  "event_type": "resource_verified_usable",
  "occurred_at": "2026-11-17T09:20:00Z",
  "case_id": "db-job-214",
  "request_id": "req-751",
  "attempt_id": "attempt-2",
  "service_id": "orders-api",
  "resource_type": "postgresql",
  "environment": "staging",
  "journey_id": "provision-staging-database",
  "entry_channel": "cli",
  "eligibility": "standard",
  "result": "success",
  "reason_code": null,
  "correlation_id": "trace-224d",
  "schema_version": 1
}
~~~

This is a **didactic telemetry template**, not a validated event structure of a specific organization.

### 13.3. Minimal Event Set for a Journey

| Conceptual Event | Function |
| --- | --- |
| **journey_started** | A new job begins per definition |
| **eligibility_evaluated** | Scope, permissions/quotas, and profile evaluated |
| **step_started / step_completed** | Meaningful step milestones for diagnostics |
| **step_blocked / step_failed** | Wait/error states captured with reason_code |
| **manual_intervention_requested** | Human intervention inside or outside contract; labeled clearly |
| **step_retried / reconciliation_started** | Prevent new attempts from counting as new cases |
| **outcome_verified** | Result met scoped verification criteria |
| **journey_completed** | Task completion, emitted only after valid verification |
| **journey_denied / cancelled / abandoned** | Categorized terminal states, never merged into completed |
| **cleanup_completed / rollback_verified** | Safe post-error or post-cancel state |

Event design must cover meaningful branches like **exemption approved**, **awaiting owner**, and **blocked capacity**—not just happy paths. A request denied cleanly by policy should appear as **policy enforced**, never task-completed when the user lacked their desired output.

### 13.4. Event Quality and Information Security

- **Versioning:** changing event or completion definitions requires versioning/annotations rather than silently shifting charts.
- **Idempotency / deduplication:** duplicate events and retries must not inflate case counts.
- **Ordering and late arrivals:** events may arrive late or out of order; base logic on `occurred_at` and state rules.
- **Source of truth:** a "verified" event must link to real checks, never trusting self-reported UI success alone.
- **Coverage:** portal, CLI, API, and CI/CD must share correlation for identical jobs.
- **Minimize sensitive data:** never store tokens, secrets, keys, source code, customer payloads, or unnecessary personal data.
- **Access control:** restrict raw records, favor cohorts/aggregates, enforce retention and audits per internal policy.
- **Intended use:** measure **workflow and product** experience, never turn operational errors into employee grading.

### 13.5. Case States Must Form a Meaningful Model

~~~mermaid
stateDiagram-v2
    [*] --> started
    started --> validating
    validating --> in_progress: eligible
    validating --> denied: policy or scope denied
    in_progress --> blocked: missing permissions / capacity / dependency
    blocked --> in_progress: ready to resume
    in_progress --> verifying
    verifying --> completed: outcome met
    verifying --> recovering: outcome unmet
    in_progress --> recovering: technical error
    recovering --> in_progress: safe retry
    recovering --> failed: unrecoverable within scope
    started --> cancelled: user canceled
    in_progress --> cancelled: user canceled
    completed --> [*]
    failed --> [*]
    denied --> [*]
    cancelled --> [*]
~~~

This diagram is a conceptual model: workflows can add states like **partial_success**, **awaiting_approval**, and **cleanup_in_progress**. Crucially, **terminal states** and **verified outcomes** must never be equated with request-acceptance states.

## 14. Reading Data Properly: Denominators, Observation Windows, and Unfinished Cases

### 14.1. Cohort Example

Suppose an org tracks **100 valid staging database provisioning cases** over a sufficiently long window:

| Status at Evaluation Time | Cases | Meaning |
| --- | ---: | --- |
| Connection verified, no off-path help | 68 | Completed + self-service |
| Connection verified, with off-path manual help | 12 | Completed, not independent self-service |
| Final technical failure | 8 | Failed |
| User actively canceled / abandoned | 7 | Cancelled / abandoned |
| Still open, insufficient data for final class | 5 | In progress or right-censored |
| **Total** | **100** | Hypothetical cohort |

Out of a denominator of **100 started cases**, at evaluation time:

- **Observed completion:** (68 + 12)/100 = **80%**.
- **Observed self-service completion:** 68/100 = **68%** if all 100 cases truly qualified for self-service.
- **Technical failure:** 8/100 = **8%**.
- **Cancelled / abandoned:** 7/100 = **7%**.
- **Open:** 5/100 = **5%**.

These are **illustrative numbers**, not real benchmarks. Five cases remain unfinished, so do not call the remaining 20% "failures"; measuring completion probability within X days requires matured cohorts or *censoring*-aware methods.

### 14.2. Rules for Incomplete Data

Before reporting a rate, specify:

1. End timestamp of the observation window.
2. Whether the job has a product deadline/timeout.
3. Whether active cancellations emit events or are inferred from inactivity.
4. Whether long-waiting cases were excluded from the sample.
5. Whether cases routed to exceptions stay in the standard denominator per initial eligibility.
6. How late-arriving events could alter reported states.

If a dashboard filters only completed cases to compute median duration, it suffers from **survivorship bias**. Pair durations with completion rates and open-case backlog/age.

### 14.3. Segmenting by Comparable Conditions

Separate:

- New vs. experienced IDP developers.
- Supported workloads vs. exceptions.
- Staging, sandbox, and production with distinct policies.
- Templates and golden path versions.
- Portal, CLI, API—when one job spans channels.
- New services vs. existing apps with distinct adoption scopes.
- Cases needing intentional approval vs. fully auto-eligible cases.

Never rank individuals or teams on metrics unadjusted for risk or workload type. Focus on finding **product conditions creating friction**, not grading individual output.

### 14.4. Illustrative PostgreSQL Query

Suppose an event table has **case_id, event_type, occurred_at**; each job has a stable ID; events are deduplicated and standard steps controlled. The query below computes the rate of **completion events within 14 days of start** for the November 2026 cohort:

~~~sql
WITH starts AS (
  SELECT case_id, MIN(occurred_at) AS started_at
  FROM idp_journey_events
  WHERE event_type = 'journey_started'
  GROUP BY case_id
),
cohort AS (
  SELECT case_id, started_at
  FROM starts
  WHERE started_at >= TIMESTAMPTZ '2026-11-01 00:00:00+00'
    AND started_at <  TIMESTAMPTZ '2026-12-01 00:00:00+00'
),
completions AS (
  SELECT DISTINCT e.case_id
  FROM idp_journey_events e
  JOIN cohort c ON c.case_id = e.case_id
  WHERE e.event_type = 'journey_completed'
    AND e.occurred_at >= c.started_at
    AND e.occurred_at < c.started_at + INTERVAL '14 days'
)
SELECT
  COUNT(*) AS started_cases,
  COUNT(done.case_id) AS completed_within_window,
  ROUND(
    100.0 * COUNT(done.case_id) / NULLIF(COUNT(*), 0),
    1
  ) AS completion_percent
FROM cohort c
LEFT JOIN completions done ON done.case_id = c.case_id;
~~~

**Key limitations:** this query is only a teaching example showing start/completion joins; it **does not filter journey_id, eligibility, scope, result verification, manual assistance, cancellations, duplicate cases, or malformed events**. Moreover, November ends Dec 1; running this right on Dec 1 leaves fewer than 14 days for late-month cases. To report an accurate "14-day completion rate," include only cases with a full 14 days at report time or use appropriate statistical adjustments. Never run this raw query against organizational data to draw conclusions without confirming schemas and filter policies.

## 15. Moving from Metrics to Decision-Driving Targets

A **metric** states what is measured. A **target** states desired improvement. An **acceptance criterion** determines when one case passes. A **guardrail** bounds how targets may be achieved. None of these can substitute for another.

### 15.1. Setting Baselines Before Thresholds

Recommended process:

1. **Lock JTBD and eligibility:** job type, user segment, environment, risk tier, and completion criteria.
2. **Audit data quality:** do events correlate across systems, are failed/abandoned cases logged, what is missing?
3. **Measure baseline:** completion, time to usable result, support needs, errors, and guardrails by cohort.
4. **Investigate causes:** observe journeys and interview successes, failures, and abandonments; pinpoint limiting factors.
5. **Estimate improvement potential:** will doc, permission, capacity, workflow, template, or API fixes remove the bottleneck?
6. **Set targets with accountable owners:** ambitious yet grounded, with non-negotiable guardrails.
7. **Define review cadence and actions:** keep/expand, investigate, roll back, or adjust scope.

Avoid arbitrary targets like "95% self-service" or "every DB under 5 minutes" merely because they sound impressive. A staging target won't fit production; an inherently hours-long job cannot share a latency target with catalog search.

### 15.2. Example Conditional Target Table

Suppose a pilot for **standard staging HTTP APIs** has this illustrative baseline:

| Metric | Hypothetical Baseline | Illustrative Pilot Target | Conditions |
| --- | --- | --- | --- |
| Verified completion rate | 70% | At least 85% | Same eligible cohort, matured tracking window |
| Self-service completion rate | 55% | At least 75% | Off-path interventions logged honestly |
| P90 time to first verified deploy | 4 hours | At most 2 hours | Reported alongside completion rate and open cases |
| Support tickets / 100 cases | 35 | At most 20 | Not reduced by closing unresolved tickets |
| Services missing owner | 4% | 0 on completed cases | Owner verified from authoritative source |
| Severe policy violations | 0 | 0 | Mandatory constraint; never traded for speed |

**All figures in this table are hypothetical to illustrate experiment design.** In real projects, the platform team aligns targets from baselines, variance, priorities, risk, and capacity. Specify event sources, measurement windows, target approvers, and pilot stop conditions.

### 15.3. SMART Targets Without Compromising Mandatory Constraints

A testable statement:

> During the pilot for standard-profile staging PostgreSQL requests, improve the verified self-service completion rate over baseline within the agreed tracking window, while causing zero rise in misgranted permissions, quota breaches, missing owners, or orphaned resources.

Once baseline and agreement exist, plug in **exact figures and review dates**. A goal saying only "make it simpler" cannot be measured; a goal saying only "cut P90 by 30%" while ignoring completion encourages excluding hard cases from samples.

### 15.4. Distinguishing SLI, SLO, SLA, and Product Criteria

In platform engineering, use terms accurately:

| Term | Meaning | Appropriate Example |
| --- | --- | --- |
| **SLI (Service Level Indicator)** | Quantitative measure of service/journey quality | Share of provisioning workflows completing validly and usably |
| **SLO (Service Level Objective)** | Internal target for an SLI over a defined window | Share of standard requests meeting agreed lead time |
| **SLA (Service Level Agreement)** | Formal service commitment between parties with explicit consequences/terms | Signed support or availability commitment if the org uses them |
| **Product outcome** | Job value users achieve | Developers self-create working services without manual handling |
| **Acceptance criterion** | Condition for one case to count as complete | Service has verified endpoint and valid owner/telemetry |

A backend provisioning SLO can look green while UX stays poor if users wait two days for permissions before calling the API. Thus platform teams track **system operational SLOs** and **end-to-end journey outcomes** in parallel. Never call every KPI an "SLA"; an internal objective is not necessarily a formal inter-party agreement.

### 15.5. Using Guardrails as Gates or Investigation Triggers

A change succeeds only when **outcomes improve** and **guardrails hold**. Split into:

- **Hard guardrails:** no out-of-policy access, no leaked secrets, no retention-violating deletions, no missing mandatory audits. Breaches require security remediation—never "offset" by speed gains.
- **Operational guardrails:** no uncontrolled spikes in incidents, on-call load, orphaned resources, costs, or pending backlogs. Agree thresholds and responses before piloting.
- **Experience guardrails:** users still find help paths and aren't forced into ill-fitting bespoke flows or left without explanations.

Tolerances vary by severity; follow organizational policies rather than inventing an "acceptable error rate" where zero violations are mandated.

## 16. Linking Criteria to User Research and Journey Testing

API metrics tell **what systems logged**, not always whether users understood outputs, knew how to use them, and felt confident continuing. Verify success criteria through **task observation and structured feedback**.

### 16.1. Designing JTBD-Based Usability Tests

For "create an API with a staging database":

1. Recruit target-segment developers, spanning newcomers and platform veterans.
2. Assign **a goal**, not button clicks: "Create an HTTP API connecting to a standard staging database and find where to inspect deploy errors."
3. Never grant elevated permissions just to make the demo smooth.
4. Note where they hunt for templates, unclear choices, portal exits, errors, and help requests.
5. Flag every facilitator hint; exclude assisted runs from independent completion.
6. Verify endpoint/database and owner/telemetry against agreed criteria.
7. Debrief post-task: hardest part, missing info, could they do it solo next time?

Never extrapolate org-wide statistical rates from a handful of observations. Observation reveals **friction mechanisms**; telemetry and proper sampling measure prevalence.

### 16.2. Pairing Behavioral Criteria and Sentiment Questions

| Verifiable Behavior | Feedback Question to Ask |
| --- | --- |
| Found right template independently | "Why did you pick this template; were any options unclear?" |
| Entered valid inputs | "Which fields required platform knowledge beyond business logic?" |
| Knew who/why a request waited | "Did you know what to do next?" |
| Found right logs on CI failure | "Did the message suffice to self-fix, or did you have to guess?" |
| Verified endpoint post-deploy | "Which signal convinced you the service was ready?" |
| Stopped an unauthorized case | "Did you understand why it was denied and any valid alternatives?" |

If telemetry reports completion yet users say they don't know which endpoint resulted, **the completion definition lacks usability**. If users say "very easy" while logs show specialists constantly stepping in, examine **participant sampling and support conditions**.

### 16.3. Short Research Scorecard

~~~yaml
research_case: usability-create-http-api-staging
user_segment: first_time_developer
job: "Have a running HTTP API with owner and telemetry"
task_status: completed_with_assistance
technical_checks:
  repository_exists: true
  deployment_verified: true
  owner_verified: true
  telemetry_accessible: true
assistance:
  needed: true
  stage: "deploy_permission"
  reason: "Had to ask someone else to fix permissions out-of-band"
participant_feedback:
  understood_next_step: false
  hardest_step: "Figuring out who grants permissions"
interpretation: >
  Technical and task success met, yet failed
  independent self-service completion.
next_validation: "Measure permission errors by cohort and trial early permission checks"
~~~

This is a **hypothetical example separating success levels**, not real user data.

## 17. Using Success Criteria to Drive Product Decisions

Do not collect metrics merely to decorate dashboards. Every metric must inform a decision: **continue, improve, expand, narrow, or stop** a journey.

### 17.1. From Observed Issue to Improvement Hypothesis

Illustrative scenario: telemetry shows many service creation cases stalled at permission checks; observation shows developers only learn they lack permissions after creating the repo.

**Problem hypothesis:** late permission checks cause rework and abandonment.

**Solution hypothesis:** moving permission/eligibility checks before repo creation and showing remediation paths will raise first-pass success.

**Experiment:** roll out early validation to an eligible cohort while keeping the current path for a comparison group if feasible; compare end-to-end completion, rework, support, and guardrails.

**Insufficient:** lowering validation error counts merely by stopping logging events. Measure **total cases reaching outcomes** and UX at the new step.

### 17.2. Data-Driven Decision Table

| Signal | Initial Interpretation | Action to Check |
| --- | --- | --- |
| Repo creation rises, verified deploy stays flat | Optimized one step without solving job | Inspect pipelines, permissions, endpoints/telemetry, support |
| P90 of completed drops while abandonment rises | May be keeping only easy cases | Inspect all started cases and backlogs |
| Self-service completion rises alongside platform manual work | Unlogged interventions or shifted burden | Audit workflows and support hours |
| Catalog coverage high, accurate owner lookup low | Untrustworthy metadata | Owner verification and update processes |
| Provisioning API fast, request-to-usable flat | Bottleneck before/after provisioning | Analyze waits, IAM, secrets, connectivity |
| Brownfield adoption high, rollbacks/regressions rise | Standards pushed too fast / scope misjudged | Narrow changes; test compatibility and recovery |
| Golden path rarely chosen despite eligibility | Hard to discover or ill-fitting | Interview non-users; review features and permissions |

A dashboard earns value when every signal ties to an **owner watching it, an investigation threshold, and safe drill-down into specific cases**.

### 17.3. Verifying Causation Instead of Simple Before/After

If lead time drops after a portal change, concurrent runner scaling or relaxed quota reviews might be responsible. Log concurrent shifts and compare equivalent cohorts. Use phased rollouts or comparison groups where practical; otherwise report **observed associations** without claiming proven causality.

Combine:

- Case-level event and ticket data.
- Observation of at least several successes and failures.
- Interviews with users and non-users.
- Backend policy/cost/capacity checks.
- Assessment of measurement confidence and unknowns.

### 17.4. Closing the Feedback Loop with Developers

A brief update can say:

> We saw most HTTP API creation bottlenecks happen at deploy permission provisioning. We're piloting upfront permission checks before repo creation and surfacing owned remediation paths. We'll evaluate via verified completion, time to deploy, support requests, and policy guardrails, and share results after the pilot.

This illustrates sharing **what was learned, what will be tested, and evaluation criteria**, without promising new tools before evidence arrives.

## 18. Summary Criteria Matrix for Designing an IDP Journey Catalog

The table below is a **reference framework** for workshops across developers, platform, SRE, security, and product owners. Populate real eligibility and verification details before use.

| Journey | When Is Task Complete? | When Is It Self-Service? | Primary Metric | Essential Guardrails |
| --- | --- | --- | --- | --- |
| **Create new service** | Deployable, has owner, policy checks, and logs/metrics | User creates without off-path help | Time to first verified deploy, completion | Permissions, owner, CI/policy, partial resources |
| **Provision resource** | Workload uses profile-compliant resource | Standard path runs within quota | Request-to-usable, self-service rate | Quotas, data policy, IAM, audits, orphan resources |
| **Deploy version** | Target version rolled out and verified | Service owner releases within permissions/guardrails | Verified deploy success, lead time | Regressions, permissions, audits, rollback |
| **Find owner / runbook** | Accurate person and usable links found | Zero multi-team asking | Verified find success, time to answer | Metadata accuracy, view permissions |
| **Self-diagnose errors** | Self-recovers or safely escalates to right owner | Self-recovers within permissions | Self-recovery, time to action | No policy bypass, safe retries |
| **Onboard brownfield** | In-scope capabilities verified; service stable | Owner finishes non-change-approval parts solo | Scoped adoption success, support effort | Compatibility, zero out-of-scope edits |
| **Upgrade runtime** | New version runs cleanly with recovery plan | Eligible steps automated with status | Successful upgrades, regressions, verify time | Data integrity, recovery, SLOs |
| **Retire resources** | Resources/permissions revoked safely per retention | Owner requests and verifies via standard flow | Verified retirement, orphan resource rate | No wrong data deletion, audits, consumer deps |

### 18.1. Not Every Metric Is Meant to Be Maximized

Many deploys or created services aren't automatically good: they can reflect rework or fragmented architecture. Similarly, **zero rollbacks** isn't necessarily good if systems lack rollback capability or fail to detect bugs. Prioritize **quality completions and safe recovery**.

### 18.2. When to Split Two Journeys

If **completion conditions, risks, permissions, or accountable owners** differ materially, split them. Example:

- Staging deploys don't share production approval gates.
- Small-profile staging databases differ from production databases with sensitive data.
- Catalog-only adoption differs from runtime migration.
- Code rollback differs from data restoration.
- Creating a new service differs from altering a system with live consumers.

Two journeys can share APIs, policy engines, templates, and telemetry without **sharing an identical target**.

### 18.3. When to View the Full Chain of Journeys

A developer may create a service, request a database, then deploy. The platform team can measure individual journeys to diagnose friction, yet the user sees value only when **every essential piece connects**.

So alongside standalone metrics, track **composite journeys** like "create HTTP API with usable staging database." When reporting composites, state full criteria and never multiply or add step completion rates as if independent; count **end-to-end cases meeting every condition**.

## 19. Practice Scenario: Scorecard for a Piloted IDP

### 19.1. Hypothetical Context

An organization offers three self-service flows:

1. Initialize staging HTTP API from template.
2. Provision standard-profile staging PostgreSQL database.
3. Register existing production services in catalog, metadata-only scope.

The platform team reports high "successful requests" on its dashboard, yet developers still file tickets because endpoints aren't found, DB connections fail, or owner data isn't trusted.

### 19.2. Step One: Write User Outcomes

| Flow | What the User Wants | Proxy Result Not to Substitute |
| --- | --- | --- |
| HTTP API | Staging-running service with owner and observability | Repository created |
| Database | Workload connects with valid permissions/quota | Provisioner says "done" |
| Catalog adoption | Find accurate owner/runbook for running app without runtime edits | An entry imported |

### 19.3. Step Two: Choose Verification Evidence

- **HTTP API:** catalog entry with accurate owner, CI/test/policy runs, deploy state, endpoint check, telemetry links.
- **Database:** request/attempt IDs, policy decision, provisioning state, connectivity check under fitting identity, inventory.
- **Catalog:** metadata reconciliation, accountable owner sign-off, usability test locating service/runbook, logs showing zero out-of-scope deploy edits.

### 19.4. Step Three: Set Metrics and Guardrails

| Journey | Primary Metric | Secondary | Guardrails |
| --- | --- | --- | --- |
| HTTP API | Verified completion; P90 time to first deploy | Retries, support/case, first-pass success | Complete owner/policy/telemetry |
| Database | Request-to-usable; self-service completion | Wait time, blocked reasons, cleanup | Permissions/quotas, audits, orphan resources |
| Catalog | Verified owner find success; scoped adoption completion | Metadata conflicts, lookup time | Zero runtime edits, no over-privileged leaks |

If input telemetry is weak, the first step may be **fixing contracts and event instrumentation** before setting numerical targets. A target lacking clear proof of user completion incentivizes measuring easy proxies instead of what matters.

### 19.5. Step Four: Post-Pilot Decisions

Hypothetical observations:

- HTTP API shows high repo creation yet low verified deploys due to staging permissions.
- Database provisions fast yet connection verification routinely fails on secret configs.
- Catalog covers many services yet on-call staff still ask in chat because owner updates lack a workflow.

Three journeys need **three distinct fixes**:

1. Early permission checks, remediation guidance, and end-to-end checks for service creation golden path.
2. Profile-based safe secret references/connection configs and usability checks.
3. Authoritative ownership sources, catalog reconciliation, and tracking accurate owner-lookup tasks.

There is no evidence that merely installing a new portal solves all three. Value comes from delivering outcomes measurable against real jobs.

## 20. Workshop Exercise: Designing Success Contracts per Journey

**Participants:** direct developer users, platform engineering reps, service owners, SRE, and security scaled to task risk.

### 20.1. Part A — Describe the Journey

Pick **two jobs** with contrasting contexts, e.g., creating a staging API and onboarding a production service into the catalog.

1. Write the JTBD, target user, and trigger.
2. Specify **eligibility**: workload, permissions, quotas, environments, data, and support conditions.
3. Note an event-emittable **start milestone**.
4. Map steps and wait/error/retry branches.
5. State the **verified completion milestone**; separate technical success from task success.
6. Name an authoritative person/system verifying each criterion.
7. Document exception paths and states uncompletable within scope.

### 20.2. Part B — Write Testable Criteria

For each journey, draft at least:

- Two functional success conditions.
- One permission/quota/policy denial case.
- One async wait or mid-flight failure case.
- One self-recovery or safe escalation criterion.
- One non-negotiable guardrail condition.
- One criterion ensuring users know **where outputs live and what to do next**.

Example for catalog-only adoption:

> When the owner is verified and the registration request is valid, the service appears under the right ID with active runbook links. Registration must not alter current deployments. On owner conflict, the workflow halts and requests verification instead of auto-overwriting.

### 20.3. Part C — Design Measurement

Fill the template:

| Item | Journey 1 | Journey 2 |
| --- | --- | --- |
| Eligible cohort | ... | ... |
| Start event | ... | ... |
| Post-verification completion event | ... | ... |
| How cases correlate across systems | ... | ... |
| Signal of manual off-path help | ... | ... |
| Blocked / failed / cancelled states | ... | ... |
| Primary metric | ... | ... |
| Secondary metric | ... | ... |
| Non-negotiable guardrails | ... | ... |
| Baseline and data sources | ... | ... |
| Pilot target / decision criteria | ... | ... |
| Measurement and review owner | ... | ... |

Ellipses are **placeholders to collect and define**, not existing numbers.

### 20.4. Part D — Critique a Misleading Report

Suppose a dashboard shows:

| Technical Metric | Hypothetical Value |
| --- | ---: |
| Repo creation succeeded | 98% |
| Provisioner job succeeded | 96% |
| Green pipeline | 94% |

Ask:

1. Do all three rates share the same cohort, timeframe, and job type?
2. Could users deploy the service, connect the database, and identify the owner?
3. How were failed, open, and retried cases handled?
4. Can you **multiply the three percentages** to get end-to-end completion? **No**, unless strict probabilistic assumptions hold; the right method is correlating cases and checking real outputs.
5. Which guardrail metrics might be hidden?
6. Which events must be added before claiming self-service success?

The aim is never being fooled by **step-level success metrics** while users' actual jobs stay unfinished.

### 20.5. Self-Check Questions

1. What separates technical success, task success, and self-service completion?
2. Why can't an API returning 202 Accepted immediately emit `journey_completed`?
3. For a database request validly denied by policy, what is the policy engine's outcome vs. the JTBD's outcome?
4. Why does a job need its own case ID distinct from request ID and attempt ID?
5. If P90 of completed cases falls while abandonment rises, what must happen before declaring improvement?
6. Why don't catalog search counts replace **accurate owner** lookup rates?
7. When should staging and production split into two journeys with separate targets?
8. Why might rolling back a data change need different acceptance criteria than rolling back code?
9. How do you ensure brownfield completion criteria reflect **scoped adoption** instead of a vague "migrated" label?
10. If portal completion climbs while platform on-call support hours climb, how should overall success be judged?
11. Which metric shows a golden path sees heavy use because it **fits**, not merely because it's mandated?
12. Why should mandatory guardrails never be traded off against speed scores?

## 21. Checklist Before Declaring a Journey "Self-Service Successful"

- [ ] Clear **JTBD, target cohort, trigger, and final outcome**.
- [ ] Clear **eligibility**, workload/environment/permission types, and exception cases.
- [ ] **Start event and verification event** sharing the same case ID.
- [ ] Technical success separated from **task completion and self-service completion**.
- [ ] Completion verified by **usable conditions**, not just UI/API status.
- [ ] Users know **status, outputs, next steps, and support paths**.
- [ ] **Failed, blocked, denied, retry, cancelled, abandoned, and in-progress** branches classified.
- [ ] Idempotency/retry, cleanup, or rollback contracts exist when creating resources or modifying systems.
- [ ] Milestones and metrics have **data sources, versions, and maintaining owners**.
- [ ] Events correlate across portal, CLI, API, CI/CD, catalog, and provisioning when traversed.
- [ ] Requests/attempts never counted as new jobs; duplicate and late-event rules defined.
- [ ] **Denominators, tracking windows, open-case rules, and data confidence** published.
- [ ] Primary metrics measure **end-to-end outcomes**; secondary metrics aid diagnosis.
- [ ] Numerical targets pair with **baselines and improvement hypotheses**, never arbitrary figures.
- [ ] Fitting **guardrails** cover permissions, quotas, data, audits, owners, reliability, and ops.
- [ ] Checked **support burden shifted to platform/SRE/security** and lifecycle costs, not just developer clicks.
- [ ] Validated with **task observations and user feedback**, including non-users and failures.
- [ ] Cohort metrics never conflate new services with brownfield or staging with production.
- [ ] For brownfield, criteria specify **scoped adoption/migration and compatibility**, avoiding needless full rewrites.
- [ ] **Post-pilot decision** defined: keep, fix, expand, narrow, or stop, with rationale.
- [ ] Results shared back with users; telemetry never used for employee ranking.

## 22. Practical Conclusion

For **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, self-service success criteria must start with **the job users want to complete**. A service-creation golden path succeeds only when the service deploys and becomes observable; a resource API succeeds at the job level only when workloads use the resource compliantly; a pipeline finishes only when the target version is verified; a catalog helps only when owner/runbook data is accurate and actionable; brownfield adoption succeeds only within **agreed scope** without breaking preserved constraints.

Criteria must combine **functional outcomes, autonomy, duration, recoverability, and guardrails**. Event data must correlate one job from start through final verification while keeping failed, waiting, abandoned, and exception cases visible in measurements. Ultimately, an IDP is judged as **an internal product** by real improvements for developers alongside organizational reliability and operating cost—never by shipped feature counts or actions returning "Success."
