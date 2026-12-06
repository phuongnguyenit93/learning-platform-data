# A Platform Packed with Capabilities Yet Few Users Complete Essential Journeys

## Many Features Do Not Mean Developers Accomplish Their Work

An Internal Developer Platform (IDP) may offer a service catalog, project templates, golden paths, self-service APIs, provisioning workflows, dev environments, CI/CD, policy automation, secrets integration, and observability. Yet a platform with a long capability list can still fail if developers cannot find the right path or finish end-to-end tasks.

For example, a developer might scaffold a repository from a template yet have no idea how to register the service in the catalog. They might request a database yet have no clue whether the request awaits approval or finished provisioning. They might deploy successfully yet fail to locate logs, metrics, or runbooks for operations. Each standalone capability might work properly while the journey connecting them is broken.

This is a product experience and workflow-integration failure. Users see lots of features yet must stitch steps together manually, track down owners, hop across multiple tools, or file tickets to finish their work. When friction outweighs value, they fall back to legacy processes, write ad-hoc scripts, or touch only a sliver of the IDP.

In the `DEVOPS_INTERNAL_DEVELOPER_PLATFORM` module, success must be judged by completion of core journeys—creating a new service, provisioning resources, deploying to environments, and operating services. Counts of plugins, APIs, templates, or portal visits show only a slice of activity; they do not prove developers achieved the needed outcomes.

A platform rich in capabilities yet low in completion rates must answer:

- What job is the developer trying to complete, and what is the desired outcome?
- Which step do they stall on, why, and which channel do they switch to?
- Are capabilities genuinely connected into a single journey?
- Do permissions, policies, metadata, approvals, or dependencies create waiting points?
- Do tools share consistent service identities and operation statuses?
- Do users understand the next step and how to verify success?
- Which capabilities get used in isolation without producing end-to-end value?
- What should be simplified, integrated, retired, or expanded?

Solutions usually start by observing real journeys, locating drop-off points, and fixing root causes. Shipping another feature before understanding why users fail to complete existing flows often makes matters worse.

## Distinguishing Capability Adoption from Journey Completion

### A Capability Can Be Used Without Finishing the Job

Suppose a developer:

1. Opens the portal and locates a template.
2. Generates a repository.
3. Registers the service in the catalog.
4. Requests a database.
5. Configures a secret reference.
6. Runs the pipeline.
7. Deploys to development.
8. Checks health and telemetry.

The portal may record template usage, the catalog holds a new entry, and the provisioning API received a request. Yet if the database never provisioned, the secret failed to bind, or the pipeline cannot locate the resource endpoint, the developer still has not finished the journey.

Capability adoption measures usage of an individual component. Journey completion measures whether users reach an end-to-end outcome under defined scope and criteria.

| Concept | Question | Example |
|---|---|---|
| Capability availability | Does the platform offer the feature? | A Node.js template exists |
| Capability adoption | Do users invoke the feature? | 60% of new services start from templates |
| Step completion | Does a specific step succeed? | 90% of repository generations succeed |
| Journey completion | Do users achieve the end-to-end outcome? | 45% of new services reach a verified dev deployment |
| Time to value | How long until the first useful result? | Time from onboarding start to first deployment |
| Sustained use | Do users keep following the path? | Services continue deploying via the golden path in later releases |

Never mask low journey completion behind high capability adoption. Track both metrics together.

### Defining Trigger Points and Completion Criteria

Every journey needs an explicit trigger and outcome. For instance, "create a new service" might start when a developer clicks Create Service and conclude when:

- The repository is created.
- Service identity and owner are registered.
- Pipeline build/tests pass.
- Deployment to development completes.
- Health checks and telemetry are verified.

Not every journey shares identical completion criteria. A database provisioning journey might finish once the resource is ready, the secret reference exists, and the service confirms connectivity. A production release journey might require approvals, rollout, and health verification.

Completion criteria must reflect outcomes delivered to users, not internal checkpoints like "request accepted" or "workflow started."

### Distinguishing Developer Journeys from Internal Workflows

A backend workflow can span many steps that do not map one-to-one to user experience. Conversely, a single step visible to developers—like "Create service"—can trigger multiple internal workflows.

Model both:

- User journey: actions and decisions visible to the user.
- System workflow: underlying APIs, policies, queues, provisioners, and controllers.

When a journey fails, events must correlate from UI down to operations and target resources. Isolated logs per system make it hard for the platform team to tell where developers got stuck.

## Symptoms of a Feature-Rich Platform with Low End-to-End Value

### High Top-of-Funnel Adoption, Low Bottom-of-Funnel Completion

Common signs:

- Many developers open the portal, yet few finish quickstarts.
- Templates see heavy usage, yet few services reach successful deployments.
- Many provisioning requests fire, accompanied by high timeouts, cancellations, or ticket rates.
- Service catalog fills with records missing owners/dependencies or showing stale data.
- Developers scaffold repositories via templates and then switch to manual pipelines.
- Users reread documentation repeatedly yet still ask the same questions.
- Many operations linger in `pending` or `unknown`.
- Teams maintain custom scripts even though an equivalent capability exists.

Treat these as diagnostic signals, not immediate proof a capability is useless. A journey may simply be blocked by an external dependency or missing user permissions.

### Frequent Channel Switching

A fragmented journey forces developers across:

- Portal to create the service.
- Source control to edit files.
- Ticketing system to request access.
- Chat to ask about status.
- Cloud console to inspect resources.
- Kubernetes dashboard to check deployments.
- Observability tool to hunt for logs.

Using multiple tools is not inherently bad. Friction strikes when users must hunt for the right place, re-enter data, juggle multiple identifiers, or guess which system holds authoritative state.

### Heavy Manual Work After Automated Steps

A workflow advertised as self-service still forces developers to:

- Copy endpoints from one UI into config files.
- Manually create secrets after database provisioning.
- File tickets to update catalog owners.
- Run manual commands to finish deployments.
- Ping operators to confirm requests succeeded.

This signals incomplete integration. Separate mandatory policy gates from repetitive chores caused purely by systems failing to share data.

### Duplicate or Unowned Capabilities

The portal may accumulate overlapping templates, competing provisioning paths for the same resource type, or unmaintained plugins. Developers cannot tell which path to pick; the platform team ends up supporting multiple implementations and docs.

Capabilities without clear owners, versioning policies, and lifecycles rapidly turn into platform sprawl.

## Root Cause Analysis

### Journeys Designed Around Org Structure

The portal mirrors internal platform team boundaries: one team runs the catalog, another runs provisioning, and another runs CI/CD. Developers must understand the org chart just to connect steps.

Symptoms:

- Navigation grouped by team or tool names.
- Multiple entry points for a single task.
- Guides linking across unrelated sections in unclear order.
- Users unsure who owns the next step.

Fix this by organizing entry points around tasks and outcomes while keeping internal ownership behind the scenes. Developers should see one cohesive journey even when multiple backend teams own parts of it.

### Inconsistent Service Identities and Metadata

If templates use repository names, the catalog uses service slugs, cloud resources use project tags, and pipelines use application IDs, the platform ends up maintaining brittle manual mappings.

Consequences:

- Catalog cannot find resources.
- Policies cannot resolve owners.
- Provisioning does not know the environment.
- Observability cannot link deployments to services.
- Cost reports misallocate or dump resources into unallocated buckets.

Establish stable identifiers across systems and define a source of truth for each metadata category. Never force users to retype the same info at every step.

### Fragmented Permissions and Approvals

A developer might hold permission to create a repository yet lack rights to register in the catalog, be allowed to request a database yet lack tenant membership, or gain approval while the workflow fails to receive the state change.

Analyze:

- Identity and group sync.
- Per-capability RBAC/ABAC.
- Delegation and ownership.
- Approval states and reviewer availability.
- Policy decisions and denial reasons.
- Wait times at each step.

Never strip out policies just to smooth the journey. Integrate permissions and approvals directly into the flow, explain requirements, and expose status tracking.

### Operation Status Not Shared

The portal may report request accepted while workers and provisioners use separate state stores. Developers cannot tell whether the request is running, retrying, succeeded, or failed.

Statuses such as `Submitted`, `Queued`, `Running`, `Waiting for Approval`, `Succeeded`, `Failed`, `Cancelled`, and `Unknown` must carry uniform meanings. Every operation needs an ID and correlation ID for end-to-end lookup.

On client timeouts, never tell users to immediately resubmit. Let them look up the existing operation first to avoid spawning duplicate resources.

### Dependency Reliability Hidden from the Journey

A capability might pass standalone tests yet rely on flaky identity providers, cloud APIs, source control, or artifact registries.

If dependency errors surface simply as "Something went wrong," developers cannot tell whether to wait, retry, or seek support. Surface dependency status, retry guidance, and safe fallbacks appropriately.

### Documentation and Error Messages Detached from Current Steps

A developer hits a provisioning error yet finds only high-level IDP overview docs. Error messages omit which field failed, which policy denied, or how to adjust the request.

Link documentation contextually:

- At template selection: compatibility and use cases.
- At provisioning: quotas, approvals, and resource profiles.
- At deployment: pipeline failures and health verification.
- At operations: dashboards, logs, and runbooks.

Still, not every friction point is fixed by more docs. If users have to copy values or repeat steps, fix the workflow or UX.

### Capabilities Built from an Engineering-First View

Platform teams sometimes prioritize building APIs, plugins, or controllers because they are technically interesting. Users care about creating services, deploying, operating, and recovering.

A capability delivers value only when it solves a real task in context. Observe existing journeys and validate problems with developers before building.

## Measuring Funnels and Finding Drop-Offs

### Building a Funnel for a Specific Journey

Example new-service creation funnel:

| Stage | Start Event | Completion Criteria |
|---|---|---|
| Discover | Developer opens Create Service | Valid template selected |
| Configure | Begins entering parameters | Inputs pass validation |
| Generate | Submits project creation | Repository created |
| Register | Registers service | Catalog has service ID and owner |
| Provision | Requests resources | Resources ready and properly bound |
| Deliver | Runs pipeline/deploy | Deployment passes health check |
| Operate | Opens telemetry | Developer confirms logs/metrics/traces accessible |

Funnels need clear event definitions and denominators. If developers can enter at Provision for an existing service, exclude them from the new-service creation funnel.

### Calculating Completion Rate

A straightforward formula:

    Journey Completion Rate =
      Number of journeys reaching verified outcome
      / Number of eligible journeys started

For example, if 100 eligible service-creation journeys start in 30 days and 62 reach a verified development deployment, completion rate is 62%.

Also display:

- Started journeys.
- Journeys reaching each stage.
- Stage-to-stage conversion rates.
- Failure, cancellation, and abandonment rates.
- Time spent in each stage.
- Retry and handoff counts.

Do not count an in-flight journey still inside expected SLA as a failure. Classify journeys as `in-progress`, `completed`, `failed`, `cancelled`, and `abandoned` per timeout policy.

### Distinguishing Abandonment from Failure

Abandonment happens when a user stops short of the outcome without a clear failure event. Failure happens when the system or policy confirms the task cannot proceed under current conditions.

Closing a browser tab does not necessarily mean abandonment; background workflows may keep running. Combine client events, operation states, and outcome events to classify accurately.

### Tracking Time-to-Completion and Wait Time

Total journey time can break down into:

    Journey Time = Active Time + Automated Processing + Queue Wait + Human Wait + Rework

Do not measure only API execution time. A developer might wait 2 days for approval while the API ran in 2 seconds.

Timestamp:

- User action.
- Request accepted.
- Queue entered/exited.
- Approval requested/granted/denied.
- Provisioning started/completed.
- Deployment started/verified.
- User confirmation if applicable.

From there, pinpoint which step holds the longest wait and what can be automated or clarified.

### Segmenting by Cohort and Persona

Aggregate funnels can hide struggling groups. Slice by:

- New developers vs experienced IDP users.
- Team, tenant, and product.
- Service type and runtime.
- Template/golden path version.
- Environment.
- Permissions and approval types.
- Journey entry channel.

If newcomers complete rarely while veterans succeed often, look at discoverability, access, or prerequisites. If all cohorts stall at provisioning, investigate workflows or dependencies.

## Designing End-to-End Instrumentation

### Using Journey IDs and Operation IDs

Each journey can carry a `journey_id` grouping user actions. Each backend operation carries its own `operation_id`. Events should include:

- `journey_id`.
- `operation_id`.
- `request_id`/`correlation_id`.
- Actor or principal reference per privacy policy.
- `tenant_id`, `team_id`, and `service_id`.
- Capability/template version.
- Stage and event type.
- Timestamp and source system.
- Outcome/reason code.

Never use email addresses or display names as primary join keys. Prefer stable IDs and minimize personal data collection.

### Example Event Schema

~~~json
{
  "event_type": "journey.stage.completed",
  "journey_id": "jrn_01HXYZ",
  "operation_id": "op_01HABC",
  "service_id": "svc-inventory-api",
  "tenant_id": "tenant-commerce",
  "stage": "provision",
  "capability": "database.self-service",
  "capability_version": "2.4",
  "outcome": "succeeded",
  "occurred_at": "2026-12-01T03:00:00Z"
}
~~~

This schema is illustrative. Production schemas must define versions, required fields, enums, retention, and privacy classification. Never include secrets, raw tokens, or sensitive payloads in events.

### Correlating Frontend and Backend

When a developer clicks Create Service, the frontend creates or receives a `journey_id` and passes correlation context to the API. The API generates an `operation_id`, and workflows, provisioners, and resource events carry linked IDs forward.

During investigation, operators can trace:

1. User journey events.
2. API requests and policy decisions.
3. Operation state transitions.
4. Queue/worker executions.
5. Cloud/Kubernetes resource outcomes.
6. Catalog updates and deployment verification.

If a system lacks support for correlation headers, map identifiers at the integration layer. Never join events solely by nearby timestamps when concurrent requests run.

### Instrumentation Must Not Slow Workflows

Journey telemetry should be asynchronous off the critical request path whenever writing events could fail requests. Use event buffers or durable queues with retries and monitoring for the telemetry pipeline itself.

Detect completeness gaps if events drop. Dashboards must never show artificially clean completion rates when final events from certain systems go uncollected.

### Protecting Privacy and User Data

Collect only what is needed to understand journeys. Analyze at team/service/cohort levels where sufficient, restrict actor-level access, and define retention and usage scope.

Never use journey telemetry to judge individual developer productivity without dedicated governance and intent. Events should omit command lines, payloads, or secret contents.

## Finding Friction Through Quantitative and Qualitative Evidence

### Pairing Funnels with User Interviews

Funnels reveal where users drop off. Interviews and task observation reveal why.

Ask:

- What job were you trying to complete?
- What did you expect to happen next?
- What felt unclear at this step?
- Could you tell what state your request was in?
- Which other tools or people did you turn to?
- What led you to stop or switch to manual steps?
- If we fixed one thing, what would help you finish faster?

Observe users executing tasks in a safe environment. Avoid merely asking whether they like the portal; generic opinions miss specific friction.

### Analyzing Support Tickets and Workarounds

Classify support tickets by journey stage and cause:

- Unable to locate capability.
- Insufficient permissions or unclear approvals.
- Invalid inputs/metadata.
- Pending or timed-out workflows.
- Dependency errors.
- Resource created yet unlinked.
- Unclear how to verify results.
- Missing documentation or error messages.

Workarounds are equally strong evidence. Custom scripts, spreadsheets, chat pings, and manual cloud console clicks signal gaps where the platform fails to support a journey segment.

### Journey Maps and Friction Logs

A journey map should record:

- User actions.
- Expectations and questions at each step.
- Systems interacted with.
- Capability owner.
- Processing and wait times.
- Failure modes.
- User sentiment/trust per feedback.
- Improvement opportunities.

A friction log aggregates evidenced issues with frequency, impact, and cohort—preventing prioritization driven by isolated anecdotes.

## Prioritize Fixing Journeys Over Adding Features

### Finding the Biggest Bottlenecks

High-priority friction points typically:

- Affect many users.
- Halt journeys or force channel switches.
- Cause long waits.
- Trigger rework or operational errors.
- Impact critical capabilities.
- Can be fixed with reasonable effort and risk.

You can use a prioritization heuristic:

    Friction Priority =
      (Reach x Impact x Confidence) / Effort

Define scoring scales internally and use them to frame discussions rather than treating the formula as absolute truth. Security, compliance, or reliability risks may act as hard gates even at low reach.

### Optimizing for End-to-End Outcomes

Instead of shipping yet another database config screen, improve the journey:

- Pull service identity and environment from the catalog.
- Display eligible resource profiles.
- Validate quotas pre-submit.
- Auto-generate secret references.
- Link resources back to the service.
- Update operation status.
- Guide connection checks.

The outcome is that developers finish database provisioning without stitching multiple steps manually.

### Simplifying Choices

Too many templates, resource profiles, and deploy paths overwhelm choice. You can:

- Put recommended options first.
- Group choices by use case.
- Tuck advanced settings behind disclosure while keeping them accessible.
- Clarify when an alternate option is needed.
- Retire duplicate or deprecated capabilities.
- Keep extension paths for specialized needs.

Do not cram every service onto one golden path when valid differences exist. Make the right choice obvious and cut decision fatigue.

### Keeping Experiences Consistent Across Capabilities

Standardize across capabilities:

- Service ID, owner, tenant, and environment.
- Status names and reason codes.
- How operations are tracked.
- How approvals and quotas appear.
- How contextual docs are linked.
- How success is verified.
- How feedback or support requests are submitted.

Consistency lets users learn one mental model and apply it across resource types.

### Add Capabilities Only with Evidenced Need

Any new capability needs:

- A concrete user problem.
- Current journey and missing gap.
- Target users.
- Outcomes and metrics.
- Integration plan into existing journeys.
- Owner and lifecycle.
- Support/operational cost.

If need is unverified, run interviews, prototypes, or small trials. Never build a plugin merely because a tool exposes an API.

## Designing Verifiable Reference Journeys

### Example: Service Creation Journey

A unified flow:

1. Select "Create Service" from the portal.
2. Pick workload type by use case.
3. Confirm team, tenant, and service owner.
4. Pick the recommended golden path.
5. Preview default resources and policies.
6. Create repository and catalog record under one service ID.
7. Provision required resources via a tracked operation ID.
8. Bind endpoints/secret references securely.
9. Build, test, and deploy to development.
10. Verify health and telemetry.
11. Display service ownership, dependencies, and support paths.

Users must see progress, pending steps, and next actions. If approval is needed, the portal must state who needs to approve and since when the request has waited.

### Example: Provisioning a Database for an Existing Service

A flow:

1. Select service from catalog.
2. Pick environment and database profile.
3. Check owner, quota, and policy.
4. Submit provisioning request.
5. Track operation.
6. Provisioner creates database and access policy.
7. Secret manager creates reference.
8. Catalog updates dependency.
9. Portal displays endpoint reference and validation status.
10. Developer runs connection check.

If steps 7 or 8 fail after the database is created, the workflow needs reconciliation rather than forcing the developer to create another database.

### Journeys Must Support Failure Paths

A complete journey defines:

- Validation failures: which fields failed and how to fix them.
- Quota exceeded: limits, current usage, and increase request path.
- Approval pending: approvers and current status.
- Dependency unavailable: retry guidance and service state.
- Partial success: which resources exist and how to resume.
- Unknown state: how to check operations and reconcile.
- Cancellation: which resources will be cleaned up.

Never design only the happy path and abandon users on errors.

## End-to-End Case Study: Many Capabilities, Few Services Reaching First Deployment

An organization rolled out a portal, catalog, three templates, self-service databases, CI pipelines, and observability integrations. Dashboards showed high page views and hundreds of repositories created monthly. Yet only 35% of new services achieved a verified development deployment within seven days.

**1. Define the journey:** The platform team picked "Create new service to first development deployment." Completion required a valid catalog record, passing pipeline, and healthy workload check.

**2. Measure the funnel:** Across 200 started journeys, 180 picked a template, 160 created a repository, 145 registered in the catalog, 100 finished provisioning, and 70 reached verified deployment—a 35% completion rate.

**3. Locate drop-offs:** 45 journeys stalled at provisioning. Operation analysis showed most waited on approvals or lacked tenant quota. Another cohort got databases yet pipelines missed secret references.

**4. Observe users:** Developers did not know whether quotas belonged to tenants or teams, could not see approvers, and pinged Platform in chat. Once databases finished, they manually copied endpoints into pipeline variables.

**5. Prioritize:** Platform picked three changes: surface quota and approval status inside the form, auto-bind secret references into service workflows, and unify operation status between portal and provisioning API.

**6. Pilot:** Changes rolled out to a small cohort. The team re-measured completion, provisioning wait, manual handoffs, and database connection errors—adding zero new templates during the trial.

**7. Evaluate:** Completion jumped to 62% in the pilot cohort; provisioning wait fell and status-inquiry tickets dropped. The team kept investigating remaining stalls at pipeline and health verification.

**8. Scale:** After checking reliability, policy compliance, and feedback, Platform expanded rollout to remaining teams and put unused or duplicate templates into lifecycle review.

~~~mermaid
flowchart TD
    A[Start: create service journey] --> B[Choose template]
    B --> C[Generate repository]
    C --> D[Register service and owner]
    D --> E[Provision required resources]
    E --> F{Approval and quota passed?}
    F -->|No| G[Show reason, owner and next action]
    G --> E
    F -->|Yes| H[Create resource and secret reference]
    H --> I[Build and deploy]
    I --> J{Health and telemetry verified?}
    J -->|No| K[Show failure context and recovery guide]
    K --> I
    J -->|Yes| L[Journey completed]
~~~

The case shows the gap was not missing features. Capabilities existed yet failed to share status, metadata, and next actions. Fixing integration enabled users to complete work with fewer handoffs.

## Measuring Impact After Fixing Journeys

### Core Metrics

Track:

- End-to-end journey completion rate.
- Time to first successful outcome.
- Median and p90 time-to-completion.
- Step conversion rates.
- Abandonment and failure rates.
- Manual handoffs per journey.
- Retry/rework counts.
- Support tickets per completed journey.
- Post-first-use sustained usage rate.

Every metric needs clear scope, denominator, and observation window. Never compare completion of service creation against release deployment if completion criteria differ.

### Guardrail Metrics

Higher completion at the cost of lower quality is not success. Monitor:

- Change failure rate and rollbacks.
- Provisioning defects and orphaned resources.
- Policy violations and exceptions.
- Security/access reviews.
- Platform SLOs and dependency availability.
- Cost per completed journey.
- Resource quota and capacity pressure.

Never speed up journeys by skipping approvals or dropping mandatory validation.

### Pre/Post Cohort Analysis

When fixing a journey, compare the treated cohort against baseline or a similar untreated cohort. Note confounders like template versions, staffing, policies, and CI runners.

During staged rollouts, compare:

- Teams on the new flow.
- Teams still on the legacy flow in the same window.
- Similar service types and maturity.

Treat this as decision-supporting evidence rather than strict causal proof. Publish sample sizes and caveats.

### Per-Stage Reviews

Do not watch overall completion alone. Even if completion rises, a stage with high p90 wait can quickly become the next bottleneck as adoption scales.

Review:

- Stage conversion.
- Wait time vs processing time.
- Failure reason codes.
- Handoffs and support contacts.
- Affected cohorts/personas.
- Capability owners and action items.

## Managing Capability Lifecycles and Reducing Platform Sprawl

### Capabilities Need Owners and Lifecycles

Each capability requires:

- Product or technical owner.
- User problem and supported use cases.
- Consumers and adoption evidence.
- Versioning/compatibility.
- SLOs and support model.
- Documentation and runbooks.
- Deprecation policy.
- Review date and success criteria.

Low-usage capabilities should not always be deleted immediately; some serve rare yet vital cases. Weigh criticality, migration paths, operational cost, and reasons for low adoption before deciding.

### Classifying Capabilities

Use clear tiers:

- Core path: recommended for most use cases.
- Supported extension: owned option for specialized needs.
- Experimental: time-bounded trial with clear scope.
- Deprecated: discouraged for new workloads, with migration path.
- Retired: unsupported with no valid consumers remaining.

Classification clarifies what is supported and keeps experimental features from sitting unlabeled beside golden paths.

### Evaluating Capabilities Against Journeys

For each capability, decide whether to:

- Keep it if it advances journey completion.
- Integrate it deeper if isolated.
- Simplify it if over-configured.
- Replace it if error-prone or hard to operate.
- Deprecate it if redundant with a better alternative.
- Expand it if demand is verified and an owner exists.

Never keep a capability alive purely on page views or API call counts.

## Common Mistakes

- **Counting features as success:** ignores whether developers achieve outcomes. Measure journey completion.
- **Measuring capabilities in isolation:** misses handoff breaks between them. Link events end-to-end.
- **Optimizing only the happy path:** strands users when approvals, quotas, or dependencies fail. Design failure paths.
- **Organizing the portal by internal teams:** forces developers to learn the org chart. Organize by tasks and outcomes.
- **Using inconsistent service IDs:** prevents linking metadata and operations. Use stable identities.
- **Not sharing operation status:** drives duplicate submissions and support pings. Standardize operation IDs and state models.
- **Measuring only API latency:** hides queue and human approval waits. Measure end-to-end time.
- **Treating abandonment as instant failure:** background workflows may still run. Reconcile user events with backend state.
- **Throwing docs at every friction point:** workflows may need integration or UX fixes. Diagnose causes first.
- **Adding new templates when old ones are hard to use:** multiplies choices and support load. Fix default paths first.
- **Forcing every workload onto one golden path:** blocks legitimate edge cases. Maintain governed extensions.
- **Bypassing policies to lift completion:** introduces security and operational risk. Embed policies inside journeys.
- **Watching only aggregate numbers:** hides struggling newcomers or niche service types. Segment by cohort.
- **Leaving capabilities unowned:** lets stale features linger. Govern lifecycles and support.
- **Rolling out broadly before validation:** breaks journeys for many teams at once. Pilot by cohort and watch guardrails.

## Diagnostic Checklist for Capability-Rich Platforms with Low Journey Completion

- [ ] Identify key journeys and verifiable outcomes.
- [ ] Distinguish capability availability, adoption, step completion, and journey completion.
- [ ] Define triggers, eligible journeys, and terminal states.
- [ ] Model user journeys alongside system workflows.
- [ ] Measure funnels, conversions, abandonment, failures, and time-to-completion.
- [ ] Separate active time, processing time, queue wait, human wait, and rework.
- [ ] Propagate `journey_id`, `operation_id`, and `correlation_id` end-to-end.
- [ ] Link portal, API, policies, workflows, resources, catalog, and deployment events.
- [ ] Verify consistency of service identity, owner, tenant, and environment.
- [ ] Surface approvals, quotas, operation states, and next actions clearly.
- [ ] Handle dependency failures, partial success, timeouts, and unknown states.
- [ ] Analyze support tickets, workarounds, and manual handoffs.
- [ ] Interview/observe developers executing real tasks.
- [ ] Segment outcomes by persona, team, service type, and capability version.
- [ ] Prioritize bottlenecks by reach, impact, confidence, effort, and risk.
- [ ] Improve end-to-end workflows before adding new capabilities.
- [ ] Standardize mental models, statuses, reason codes, and success verification.
- [ ] Assign owners, versions, SLOs, support models, and lifecycles to every capability.
- [ ] Pilot changes with small cohorts while tracking guardrails.
- [ ] Measure sustained use, reliability, cost, and support demand post-rollout.

A platform rich in capabilities yet low in journey completion usually suffers from broken links, poor discoverability, or hidden waits between capabilities. Once the platform measures end-to-end journeys, locates drop-offs with data and user observation, and prioritizes high-impact bottlenecks, the IDP shifts from a collection of tools into a self-service path that helps developers finish real work.
