# Collecting Feedback and Measuring Per-Capability Usage

## 1. Why Measure Usage and Collect Feedback?

In the **DEVOPS_BACKSTAGE** module, learners build a developer portal with Backstage, combining Software Catalog, ownership metadata, Software Templates, and TechDocs into a self-service experience. The portal can also integrate DevOps tools, internal plugins, identity, and secure operational workflows.

Once the portal goes live, page views or login counts are not enough to prove the platform helps developers finish their work. A catalog page may be viewed frequently while owner metadata remains missing. Templates may be launched often while tasks fail at the repository-publish step. TechDocs may get high views while developers still ask the same questions in chat. A CI/CD plugin may show pipeline status without reducing the time it takes to diagnose failures.

Platform governance must answer concrete questions:

- Can developers find the services they need?
- Do entities have trustworthy owners and operational info?
- Do developers use templates to create new services and complete the workflow?
- Does TechDocs answer questions without requiring help from others?
- Are integrated plugins used in daily work?
- Which steps cause errors, abandonment, or delays?
- Which user groups have not adopted the portal or a specific capability?
- What feedback points to issues in UX, data, permissions, reliability, or process?
- After improvements ship, do behaviors and outcomes actually change?

This lesson builds a measurement system combining quantitative telemetry and qualitative feedback. The goal is to measure outcomes for each capability, pinpoint bottlenecks, protect user privacy, and feed evidence into platform improvement decisions.

After this lesson, learners will be able to:

1. Define outcomes and measurement questions for each capability.
2. Design a consistent event taxonomy for the portal.
3. Define event schemas and versioning.
4. Instrument frontend and backend without collecting sensitive data.
5. Measure adoption, activation, engagement, task success, and time-to-value.
6. Evaluate Software Catalog, Templates, TechDocs, and plugins individually.
7. Gather feedback through in-product forms, surveys, and interviews.
8. Build dashboards sliced by capability, cohort, and time.
9. Control data quality, bias, and bot traffic.
10. Establish privacy, consent, access control, and retention policies.
11. Turn insights into backlog items with owners and verification criteria.
12. Evaluate the impact of improvements after release.

## 2. Measure Outcomes Instead of Counting Visits

### 2.1. Activity Metrics vs. Outcome Metrics

Activity metrics show what users did. Outcome metrics show whether jobs were completed better.

| Activity metric | Corresponding outcome metric |
|---|---|
| Catalog page views | Percentage of developers finding the needed service and owner |
| Search queries | Percentage of queries leading to the right entity |
| Template task starts | Percentage of repositories created and onboarded completely |
| TechDocs page views | Percentage of questions resolved through documentation |
| Plugin card views | Percentage of users completing DevOps actions inside the portal |
| Login count | Percentage of target users using capabilities to complete tasks |
| Feedback submissions | Percentage of issues triaged, resolved, and verified |

High activity can reflect genuine demand, or it can reflect confusing UX forcing users to retry repeatedly. Always pair activity metrics with success, failure, duration, and feedback.

### 2.2. Start with Governance Questions

Before adding an event, state the question it answers:

- Which capability is being used?
- Who is the target user group?
- Which action represents meaningful adoption?
- What defines a successful completion?
- Can time saved or friction reduction be measured?
- What behavior could be misinterpreted if only raw counts are tracked?
- What decision will change if the metric goes up or down?

If no decision depends on a metric, consider not collecting that event.

### 2.3. Measurement Canvas

Each capability should have a measurement canvas:

| Field | Content |
|---|---|
| Capability | Catalog, Template, TechDocs, or plugin |
| Target user | Developer, service owner, platform operator |
| User job | Work to be completed |
| Desired outcome | Intended result |
| Activation event | First value-demonstrating action |
| Success event | Evidence of job completion |
| Failure/friction | Errors, abandonment, or repeated steps |
| Guardrail | Privacy, reliability, permissions, data quality |
| Data owner | Team accountable for the metric |
| Review cadence | Weekly, monthly, or per release |

## 3. Capability Map of a Backstage Portal

### 3.1. Software Catalog

The Catalog helps developers discover and understand services, systems, APIs, resources, and owners.

Measurement questions:

- How many services have valid owners?
- Do developers find the entities they need?
- Do search results lead to relevant entities?
- Do users open TechDocs, source repositories, or dependencies from entity pages?
- Are certain entities frequently flagged for missing or stale metadata?
- Are developers able to reach the right owner?

Never treat page views as proof of accurate catalog data. Measure metadata coverage and freshness alongside user behavior.

### 3.2. Software Templates

Templates help developers create standardized services or resources.

Measurement questions:

- Which templates are selected?
- How many tasks start, succeed, fail, or get abandoned?
- Which steps suffer high failure rates?
- Are published repositories valid?
- Are Components registered into the Catalog?
- How long does it take from start to a usable repository?
- Do users have to re-create or manually fix multiple files?

A succeeded task does not necessarily mean the resulting artifact is production-ready. Define success boundaries matching the template's workflow.

### 3.3. TechDocs

TechDocs keeps technical documentation close to source code.

Measurement questions:

- Which docs are viewed and searched?
- Do developers find the content they need?
- Does search return helpful results?
- Do users follow links to runbooks or architecture docs?
- Are pages outdated or missing owners?
- Which support questions still repeat despite existing documentation?

Do not conclude docs are helpful based solely on time spent on a page. Long dwell time could mean deep reading or failing to find an answer.

### 3.4. Plugins and DevOps Integrations

Plugins surface CI/CD, Kubernetes, cloud, observability, security scans, or incident information.

Measurement questions:

- Which plugins are used by which groups?
- Do users complete actions inside the portal?
- Is data fresh and accurate?
- Do backend/plugin requests succeed?
- Are permission denials or endpoint failures occurring?
- Do plugins reduce switching across tools?

Distinguish read-only plugins from plugins performing state-changing actions. Action events should clearly indicate impact level.

### 3.5. Identity and Access Experience

Measure:

- Target user login success rate.
- Session expiration or callback error rates.
- Permission denial rate by capability.
- User groups unable to access needed functionality.
- Time from login to first task.

Never log passwords, access tokens, raw group memberships, or sensitive claims in analytics events.

## 4. Measurement Framework: Reach, Activation, Engagement, Success, Retention

### 4.1. Reach

Reach answers how many eligible target users have engaged with the portal or capability.

Example:

~~~text
capability_reach =
  distinct_eligible_users_with_qualifying_event
  / distinct_eligible_users
~~~

Define eligible users clearly: active developers, onboarded teams, or users authorized for the capability. Do not use the entire employee directory as the denominator if many employees do not need the portal.

### 4.2. Activation

Activation is the first action proving a user understood how to derive value from a capability.

Examples:

- Catalog: opening a needed service's entity and inspecting its owner or dependencies.
- Template: launching a template and submitting valid inputs.
- TechDocs: opening a documentation page relevant to a task.
- Kubernetes plugin: inspecting workloads of an authorized component.

Avoid choosing generic page views as activation if they do not prove the user reached a meaningful milestone.

### 4.3. Engagement

Engagement measures frequency or depth of usage over a period. You can track weekly active capability users, completed tasks, repeat visits, or entities explored.

Do not optimize for click counts. The goal is to reduce the number of steps required to finish work.

### 4.4. Task Success

Task success requires an explicit success event.

Example for Templates:

- Task created.
- All mandatory steps succeeded.
- Repository published.
- Catalog entity registered or eligible per workflow.
- No incomplete side effects remaining.

Example for TechDocs:

- User opened the documentation.
- Found the needed section or opened the right runbook.
- Feedback indicates the question was resolved.

When final outcomes cannot be observed directly, use proxy metrics and document their limitations.

### 4.5. Retention

Retention shows whether users return to the capability when genuine needs arise. Not every capability needs daily usage. Templates might be used occasionally when creating services; TechDocs during incidents; the Catalog routinely.

Choose retention windows aligned with the job-to-be-done rather than enforcing a single weekly retention target across every capability.

### 4.6. Time-to-Value

Example:

~~~text
time_to_value =
  timestamp(success_event) - timestamp(start_event)
~~~

For Templates, measure from task start until the repository is ready. For the Catalog, measure from search to opening the right entity or contacting the owner. Exclude external approval wait times if outside the portal's control.

## 5. Designing an Event Taxonomy

### 5.1. Naming Principles

Event names should:

- Describe the action that occurred.
- Follow one consistent convention.
- Omit user IDs, emails, or resource secrets.
- Support analysis by capability.
- Be independent of UI rendering details.
- Remain stable across minor UI changes.

Use `capability.action` or `domain.object.action`. Pick one convention across the entire portal.

Examples:

| Capability | Event name | Meaning |
|---|---|---|
| Portal | portal.session_started | Portal session started |
| Catalog | catalog.search_submitted | Search submitted |
| Catalog | catalog.entity_opened | Entity page opened |
| Catalog | catalog.owner_link_opened | User opened owner link |
| Template | template.task_started | Scaffolder task started |
| Template | template.task_completed | Task completed |
| Template | template.task_failed | Task failed |
| Template | template.task_abandoned | Task abandoned per definition |
| TechDocs | techdocs.document_opened | Document opened |
| TechDocs | techdocs.search_submitted | Documentation search submitted |
| Plugin | plugin.view_opened | Plugin view opened |
| Plugin | plugin.action_completed | Plugin action completed |
| Identity | identity.login_failed | Login failed |
| Feedback | feedback.submitted | Feedback submitted |

Event names are illustrative. Keep names concise, well-defined, and backed by versioned schemas.

### 5.2. Do Not Emit Events on Every Render

React components re-render frequently on state updates. Emitting events inside render bodies inflates analytics with duplicates.

Emit events only on well-defined actions or lifecycle transitions, such as:

- User submits a search.
- User clicks to open an entity.
- Scaffolder task changes state.
- Backend confirms action completion.
- Feedback form is submitted.

Page views require deduplication or proper route-transition tracking.

### 5.3. Event Taxonomies Need Owners

Each event should document:

- Event name.
- Capability.
- Trigger definition.
- Required properties.
- Optional properties.
- Data classification.
- Owner.
- Schema version.
- Retention.
- Dashboards/metrics consuming the event.

Do not add events merely to track a temporary click without an owner and clear purpose.

## 6. Shared Event Schema

### 6.1. Standard Fields

An event may use this structure:

~~~json
{
  "event_name": "catalog.entity_opened",
  "schema_version": 1,
  "occurred_at": "2026-12-01T00:00:00Z",
  "capability": "software-catalog",
  "environment": "production",
  "actor": {
    "subject_ref": "pseudonymous-user-ref",
    "team_ref": "platform-team-ref"
  },
  "context": {
    "entity_kind": "Component",
    "entity_namespace": "default",
    "entity_ref": "component:default/payments-api",
    "source": "search-results"
  },
  "correlation_id": "non-secret-correlation-id"
}
~~~

This schema is illustrative. Never include emails, real names, tokens, session cookies, raw queries containing sensitive data, or business payloads in events.

### 6.2. Essential Fields

| Field | Purpose | Notes |
|---|---|---|
| event_name | Action classification | Stable name |
| schema_version | Schema evolution | Increment on breaking changes |
| occurred_at | Event timestamp | UTC, synchronized clocks |
| capability | Dashboard grouping | Values from an allowlist |
| environment | Separate dev/staging/prod | Never trust arbitrary client values |
| actor_ref | User/cohort analysis | Pseudonymous and access-controlled |
| team_ref | Team-level adoption analysis | Only with clear purpose and policy |
| entity_ref | Related catalog object | Avoid sensitive resources |
| outcome | success/failure/denied/abandoned | Enum values |
| duration_ms | Task duration | Omit if not measured accurately |
| correlation_id | Link events to traces | Must not contain secrets |

### 6.3. Schema Evolution

- Adding optional fields can remain compatible if consumers ignore unknown fields.
- Never alter the semantics of an existing field without versioning.
- Never change enums arbitrarily.
- Document defaults and null handling.
- Consumers must accept older events during migration windows.
- Dashboards must check schema versions when metrics depend on new fields.

### 6.4. Event Validation

CI or ingestion pipelines can validate:

- Event name exists in the registry.
- Required properties are present.
- Timestamps parse cleanly.
- Enums are valid.
- Payload size is within limits.
- No prohibited fields appear.
- Schema version is supported.
- No high-cardinality labels outside policy.

## 7. Instrumenting the Backstage Frontend

### 7.1. Choosing the Right Instrumentation Points

Frontend events are well suited for measuring:

- Search submissions.
- Entity page opens.
- Tab selections.
- Template form starts.
- Documentation navigation.
- Plugin view opens.
- Feedback interactions.

Never treat frontend events as final proof that a backend task succeeded. A user may click a button while the backend task still fails.

### 7.2. Using the Analytics API for Your App Version

Backstage provides an Analytics API allowing plugins/apps to emit events through configured analytics implementations. APIs and extensions may vary across release lines; inspect the package types pinned in your app.

Illustrative TypeScript example:

~~~tsx
import { useAnalytics } from '@backstage/core-plugin-api';

export function CatalogEntityLink() {
  const analytics = useAnalytics();

  const handleOpen = () => {
    analytics.captureEvent('click', 'Open catalog entity', {
      attributes: {
        capability: 'software-catalog',
        action: 'entity-open',
        source: 'search-results',
      },
    });
  };

  return <button onClick={handleOpen}>Open service</button>;
}
~~~

Verify the `captureEvent` signature and attribute handling in your running Backstage release. This example illustrates attaching actions and context; it does not replace an actual analytics adapter/backend.

### 7.3. Analytics Context

Attach page- or plugin-level context to distinguish event sources:

- Capability.
- Plugin ID.
- Entity kind.
- Page/route category.
- Environment.
- Release version.

Never record raw URLs if query strings could carry tokens, emails, search terms, or internal data. Send only normalized route templates.

### 7.4. Search Events

For Catalog search:

- Emit an event when a user submits a query.
- Record result counts or count buckets if permitted.
- Record filter categories from an allowlist.
- Never store raw queries if they might contain customer names or sensitive terms.
- Measure click-through and search refinement.
- Measure zero-result rates.

Example event context:

~~~json
{
  "event_name": "catalog.search_submitted",
  "capability": "software-catalog",
  "context": {
    "filter_type": "kind",
    "filter_value": "Component",
    "result_count_bucket": "1-5"
  }
}
~~~

If analyzing search terms is required, apply data classification, redaction, short retention, and restricted access. Prefer normalized keywords or categories over raw text.

### 7.5. Page Views and Duplicate Events

Page views can trigger on route navigation, browser refreshes, component remounts, tab switches, or SPA route changes without document reloads.

Define clearly whether a page view counts new navigations or every mount. Use route transitions and event IDs/deduplication to prevent double-counting. Never emit page views inside component renders.

## 8. Instrumenting Backend and Task Outcomes

### 8.1. The Backend Is the Source of Truth for Outcomes

The backend should emit events when authoritative outcomes occur:

- Scaffolder task completed/failed.
- Repository publish succeeded/failed.
- Catalog registration succeeded/failed.
- Plugin action completed/denied.
- Integration request timed out/errored.
- TechDocs build/publish results.

The frontend may emit `task_started`; the backend emits `task_completed` or `task_failed`.

### 8.2. Correlation IDs

Use correlation IDs to link:

- Frontend actions.
- Backstage backend requests.
- Scaffolder tasks.
- External API calls.
- Audit logs or traces.

Correlation IDs must not contain credentials and do not replace authorization. Restrict access to detailed traces/logs to authorized roles.

### 8.3. Idempotency and Duplicates

Backend retries may emit the same outcome multiple times. Use event IDs, task IDs, or idempotency keys to deduplicate.

Do not count task completions by the number of callbacks received if the backend retries. Each task has a single terminal outcome in its state machine, unless events explicitly model individual attempts.

### 8.4. Event Outcomes

Use a consistent enum:

- `success`
- `failure`
- `denied`
- `cancelled`
- `abandoned`
- `timeout`
- `partial`

Separate user cancellations from technical failures. Do not lump permission denials into system errors when measuring plugin quality.

## 9. Metrics for Software Catalog

### 9.1. Catalog Adoption

Example:

~~~text
catalog_active_users_30d =
  distinct users with catalog qualifying event in 30d

catalog_adoption_rate =
  catalog_active_users_30d / eligible_developers_30d
~~~

Define qualifying events, eligible populations, and user identities by policy. Team-level aggregations can be used when individual analysis is unnecessary.

### 9.2. Metadata Completeness

Measure the proportion of Components containing required fields:

- Valid owner.
- Lifecycle.
- System.
- Type.
- Description.
- Repository link.
- TechDocs reference if the service requires docs.
- Dependency relations if required by policy.

~~~text
metadata_completeness =
  required_fields_valid / required_fields_expected
~~~

Compute per entity and per field. Do not include non-applicable fields in the denominator; define applicability explicitly.

### 9.3. Metadata Freshness

Measure time since the last update or successful ingestion. A Catalog entity may still exist even after its owner left the team or its repository moved.

Identify the source of truth and refresh SLAs. `last updated` from a source system means something different from Backstage ingestion time.

### 9.4. Search Effectiveness

- Search zero-result rate.
- Search result click-through.
- Search refinement rate.
- Entity opens following search.
- Time from search to relevant entity.
- Search abandonment.

Zero results can stem from missing data, permission filtering, query parsers, or taxonomy issues. Analyze by kind/filter without storing unnecessary raw queries.

### 9.5. Ownership Effectiveness

Measure:

- Percentage of entities with valid owners.
- Rate at which owner links are opened.
- Resolution rate of owner-contact requests if tracked by workflow.
- Number of entities with unresolved owners.
- Time from detecting an ownership issue to remediation.

Views of an owner tab do not prove the user reached the right team. Capture explicit outcome signals if the portal supports contact workflows.

## 10. Metrics for Software Templates

### 10.1. Template Funnel

A basic funnel:

1. Template list viewed.
2. Template selected.
3. Form submitted.
4. Task started.
5. Skeleton fetched.
6. Repository published.
7. Catalog entity registered.
8. CI bootstrap passed.
9. Developer confirmed first successful run.

Measure conversion between steps:

~~~text
step_conversion =
  unique_tasks_reaching_next_step
  / unique_tasks_entering_current_step
~~~

Use task IDs or pseudonymized correlation references, never private repository URLs as public dimensions.

### 10.2. Task Success Rate

~~~text
template_success_rate =
  completed_tasks / started_tasks
~~~

Distinguish terminal task states from running tasks. Cohort by start time to avoid counting unfinished tasks prematurely in the denominator.

### 10.3. Failure by Step

Break down failures by step/action:

- `fetch:template`.
- Publish repository.
- Create pull request.
- Register catalog entity.
- Configure CI.
- Provision resources.
- Post-create actions.

Track error rates and duration per action. Do not look only at the aggregate failure rate when a single step drives most of the friction.

### 10.4. Abandonment

An abandoned task may be:

- User closed the form before submitting.
- Task ran too long and was cancelled.
- User left the portal while the task continued running.
- Task lacked a terminal state due to a backend crash.

Define abandonment via timeouts and the state machine. Do not assume a user abandoned a task simply because a browser tab closed.

### 10.5. Time-to-First-Success

Measure from initial template selection until the repository/CI reaches a usable state. This may require correlating scaffolder tasks, repository webhooks, and CI pipelines.

If CI verification is unavailable, state clearly that the metric measures repository publishing rather than complete onboarding.

## 11. Metrics for TechDocs

### 11.1. Discovery and Usage

- Unique document readers.
- Document opens by category.
- Search queries by normalized topic.
- Navigation paths.
- Clicks on runbook/architecture links.
- Zero-result or zero-click searches.
- Docs access rate by service.

Do not rank docs solely by view counts. Incident runbooks may have low views yet carry high criticality.

### 11.2. Helpfulness Signals

Ask users after reading:

- Did this documentation answer your question?
- Is the content up to date and accurate?
- Which steps are missing?
- Were you able to complete the task without asking support?

Keep feedback short and optional. Avoid pop-ups on every page view that cause survey fatigue.

### 11.3. Freshness and Ownership

Measure:

- Document owner coverage.
- Last source update.
- Last successful build.
- Broken link count.
- Build failure rate.
- Pages overdue for policy review.
- Unresolved feedback issues.

Separate source freshness from published artifact freshness. Up-to-date sources paired with failed builds/publishes leave the portal serving stale documentation.

### 11.4. Search-to-Resolution

You can use a proxy:

~~~text
docs_resolution_proxy =
  document_opened
  + helpful_feedback
  + no_repeat_search_in_short_window
~~~

This is only a proxy. Do not claim certainty that the user solved their issue without outcome confirmation. Pair with surveys or interviews.

## 12. Metrics for Plugins and DevOps Integrations

### 12.1. Adoption by Plugin

Measure unique users or teams using a plugin within an appropriate window:

- GitHub/source control.
- CI/CD.
- Kubernetes.
- Cloud resource views.
- Observability.
- Security findings.
- Incident management.

The denominator is the group with a need and permission to access that plugin, not all developers.

### 12.2. Action Success

For read-only plugins, measure data freshness, successful fetches, and useful navigation. For action-performing plugins, measure:

- Action started.
- Authorization passed/denied.
- Backend request success/failure.
- Downstream operation completed.
- User-visible confirmation.

Do not treat an HTTP 200 from the Backstage backend as proof of downstream completion if the backend only queued a job.

### 12.3. Plugin Reliability

- Backend request success rate.
- p95/p99 response times.
- Downstream timeouts.
- Authentication/permission failures.
- Rate limits.
- Stale data age.
- Plugin error boundary counts.
- Frontend load failures.

Separate user permission errors from integration errors. Never inflate metrics by hiding permission denials or displaying unauthorized data.

### 12.4. Cross-Tool Navigation

One portal goal is reducing context switching across tools. You can measure clicks to external tool links after viewing an entity or plugin, but interpret carefully: clicking an external link could mean smooth handoff or a capability missing from the portal.

Pair with qualitative feedback to learn why users leave the portal.

## 13. Collecting Qualitative Feedback

### 13.1. In-Product Feedback

Place feedback prompts on:

- Catalog entity pages.
- Template task completion/failure pages.
- TechDocs pages.
- Plugin error/empty states.
- The portal help menu.

A short form can ask:

- What were you trying to accomplish?
- What happened?
- Were you able to complete it?
- Which step was hardest?
- What would you improve?

Allow category selection and optional free-text comments. Free text may contain PII or secrets; warn users against entering credentials and enforce redaction/access controls.

### 13.2. Contextual Feedback

Attaching capability, version, and event context helps teams pinpoint where issues arise. Attach only necessary metadata:

- Capability.
- Page category.
- Plugin version.
- Environment.
- Outcome.
- Correlation reference.

Never automatically attach full URLs, search queries, entity payloads, or browser storage.

### 13.3. Surveys

Surveys can measure:

- Ease of use.
- Confidence in metadata.
- Findability.
- Self-reported time saved.
- Satisfaction.
- Missing capabilities.
- Trust in portal data.

Use neutral phrasing, include a not-applicable option, and allow skipping. Never ask leading questions such as "Does the portal save you a lot of time?"

### 13.4. Interviews

Interview developers and service owners to understand:

- Pre-portal workflows.
- Tool-switching points.
- Current workarounds.
- Reasons templates are avoided.
- Reasons catalog metadata is distrusted.
- Documentation that is hard to find.
- Permissions causing friction.
- What drives them back to legacy tools.

Use task-based interviews: ask participants to perform a real task in a test environment and observe friction points. Never ask them to share secrets or production customer data.

### 13.5. Support Channels and Feedback Intake

Aggregate feedback from issue trackers, chat channels, support tickets, and portal forms into a unified backlog. On intake:

- Tag capability.
- Tag severity/impact.
- Strip unnecessary secrets/PII.
- Record source and timestamp.
- Deduplicate.
- Assign an owner.
- Track triage status.
- Link to metrics or releases where relevant.

Never interpret low complaint volume as proof of satisfaction; users may simply have stopped using the portal.

## 14. Dashboards by Capability

### 14.1. Executive Overview

An overview dashboard can show:

- Eligible users/teams.
- Portal reach.
- Active users by capability.
- Task success rate.
- Metadata completeness.
- Template completion.
- TechDocs helpfulness.
- Plugin reliability.
- Top friction points.
- Feedback volume and resolution time.

Keep metrics few and actionable. Do not turn dashboards into walls of hundreds of event counts.

### 14.2. Capability Dashboard

Each capability needs:

- Adoption.
- Activation.
- Task success.
- Failures/abandonment.
- Time-to-value.
- User feedback.
- Reliability/data quality.
- Breakdowns by cohort/team/environment where permitted.

### 14.3. Cohort Analysis

Compare:

- Newly onboarded teams vs. tenured teams.
- Service owners vs. developers.
- Template-adopting teams vs. manual repository creators.
- Authorized users vs. users hitting permission denials.
- Before vs. after UX improvements.
- Previous vs. new portal release versions.

Never compare cohorts differing in size, workload, or permissions without adjusting denominators and context.

### 14.4. Dashboards Do Not Replace Investigation

Anomalous metrics require drill-downs to:

- Redacted event samples.
- Request/trace references.
- Backend logs.
- Catalog processing statuses.
- Scaffolder task IDs.
- TechDocs build IDs.
- Plugin endpoint statuses.
- Release/config revisions.

Restrict drill-down access to authorized roles. Executive dashboards do not need to expose user-level activity.

## 15. Data Quality and Measurement Pitfalls

### 15.1. Duplicate Events

Sources of duplication:

- Component remounts.
- Browser retries.
- Backend retries.
- Repeated webhook deliveries.
- User double-clicks.
- Repeated task state updates.
- Event collector replays.

Use event IDs, task IDs, idempotency, and deduplication windows. Do not deduplicate every event with the same name when two separate user actions are genuinely valid.

### 15.2. Missing Events

Events may be lost due to:

- Browser closing before transmission.
- Ad blockers or network failures.
- Analytics backend unavailability.
- Un-granted consent.
- Schema rejection.
- Queue backlogs.
- Backend exceptions prior to emission.

Reconcile frontend actions against backend task records and pipeline logs. Never rely on analytics as the sole audit log for sensitive operations.

### 15.3. Bots and Automated Traffic

The portal may receive traffic from:

- Health checks.
- Synthetic monitoring.
- Browser automation.
- Crawlers.
- CI tests.
- Service accounts.
- Scheduled jobs.

Tag source types and exclude automated traffic from user adoption metrics where appropriate. Do not strip all automation from operational metrics; synthetic monitoring remains vital for reliability.

### 15.4. Wrong Denominators

For example, adoption rate becomes inflated if the denominator includes only logged-in users rather than all developers who need the capability. Conversely, using the entire company headcount understates adoption if many employees are not target users.

Document the eligible population and how membership stays current.

### 15.5. Simpson's Paradox and Segmentation

An overall metric can improve while an important team regresses because cohort mixes shifted. Always inspect breakdowns by team, role, region, or service class when policy permits.

Avoid slicing into segments so small that individuals become identifiable.

### 15.6. Metric Gaming

If the goal is merely increasing page views, teams might generate clicks without improving work. If the target is reducing task time, mandatory validation might get skipped.

Pair outcomes with quality and guardrails; never tie incentives to a single isolated metric.

## 16. Privacy, Consent, and Data Governance

### 16.1. Data Minimization

Collect only data needed for governance questions. Avoid:

- Emails or real names in analytics streams.
- Raw access tokens/cookies.
- Passwords or secrets.
- Full search queries if they might contain sensitive data.
- Source code or repository contents.
- Customer data or request payloads.
- Raw IP addresses unless explicitly approved.
- Granular user tracking beyond necessary scope.

Prefer pseudonymous actor references, team-level aggregations, and normalized event contexts.

### 16.2. Pseudonymous Identifiers

Pseudonymous IDs can link events across a time window. Ensure:

- Real identity mappings are separated from the analytics store.
- Re-identification permissions are tightly restricted.
- Identifiers rotate or scope per policy.
- Simple email hashes are not treated as true anonymization.
- Identifiers never appear in public URLs.

Pseudonymization reduces exposure but does not automatically render data anonymous. Combine it with retention, access controls, and aggregation.

### 16.3. Consent and Transparency

Clearly communicate:

- Types of telemetry collected.
- Purpose.
- Who has access.
- Retention period.
- How to give feedback or submit requests under policy.
- Distinction between mandatory security/reliability telemetry and optional product analytics.

Consent collection and lawful bases must follow organizational policy and applicable laws. Do not infer consent merely because a user logged in.

### 16.4. Access Control

- Raw analytics events: restricted to approved groups.
- Aggregated dashboards: broader access as needed.
- User-level drill-down: requires explicit justification and separate permission.
- Free-text feedback: access limits, redaction, and retention.
- Exports: audited and approved per policy.
- Identity mappings: isolated from the analytics system.

Do not grant every portal admin implicit access to all individual-level events.

### 16.5. Retention and Deletion

Define separate retention windows for:

- Raw events.
- Aggregated metrics.
- Feedback text.
- Survey responses.
- Interview notes.
- Audit/security events.

Raw events usually require shorter retention than aggregate trends. Upon expiration, delete or aggregate per policy. Retain security/audit data under separate requirements rather than mixing it with product analytics.

## 17. Feedback Triage and Governance Operating Loop

### 17.1. Categorizing Feedback

Use categories such as:

- Discoverability: hard to find capability/entity/docs.
- Correctness: inaccurate metadata or data.
- Usability: multi-step or confusing workflows.
- Reliability: plugin/API failures.
- Performance: slow responses or timeouts.
- Access: missing permissions or broken identity mappings.
- Coverage: missing templates, docs, or integrations.
- Trust: users distrust portal data.
- Request: demand for a new capability.

### 17.2. Prioritization

Evaluate by:

- Impact on work.
- Number of teams/users affected.
- Severity and urgency.
- Frequency.
- Cost of workarounds.
- Risk/security.
- Effort and dependencies.
- Strategic alignment.

Do not prioritize by vote count alone; a low-frequency issue may pose severe outage or data exposure risks.

### 17.3. Feedback Lifecycle

~~~mermaid
flowchart TD
    A["Feedback / telemetry signal"] --> B["Validate and redact"]
    B --> C["Classify by capability and impact"]
    C --> D["Assign owner"]
    D --> E["Reproduce / investigate"]
    E --> F{"Action justified?"}
    F -->|No| G["Document decision and close"]
    F -->|Yes| H["Create improvement item"]
    H --> I["Implement and review"]
    I --> J["Release to cohort"]
    J --> K["Measure before/after"]
    K --> L{"Outcome improved?"}
    L -->|Yes| M["Adopt and document"]
    L -->|No| E
~~~

### 17.4. Close the Loop

When resolving feedback:

- Notify the submitter when possible.
- Describe the changes made.
- Link the release/issue.
- Re-measure relevant metrics.
- If declined, explain the rationale and alternatives.
- Never let feedback disappear into an unowned backlog.

### 17.5. Governance Review Cadence

Example cadence:

| Cadence | Activity |
|---|---|
| Weekly | Review reliability, errors, and critical feedback |
| Bi-weekly | Triage friction and review task funnels |
| Monthly | Review adoption, metadata quality, and capability outcomes |
| Quarterly | Review privacy, retention, event taxonomy, and platform roadmap |
| Post-major release | Compare baseline/cohorts and verify outcomes |

Adjust to organizational size. Never hold meetings solely to read dashboards aloud; every review must produce decisions or action owners.

## 18. Measuring Post-Improvement Impact

### 18.1. Pre-Change Baseline

Before making changes:

- Lock metric definitions.
- Choose the time window.
- Record the cohort.
- Verify event quality.
- Record sample counts.
- Record release/version.
- Note concurrent changes.

### 18.2. Before-and-After Comparison

Example Template improvement:

- Before: 62% task completion.
- After: 81% task completion.
- Publish-step failures decreased.
- Median time-to-repository decreased.
- Permission denials did not increase.

Numbers above illustrate reporting style; lab exercises must use real measurements.

### 18.3. Cohort Rollout

For major improvements, roll out to an initial cohort of teams, retaining a comparison group where appropriate without degrading required access. Measure by release ID and time.

Never force a control group onto broken experiences or weakened security. Rollouts must have guardrails and stop mechanisms.

### 18.4. Caution with Causal Claims

If adoption rises after an onboarding campaign, do not automatically credit the new UX alone. Team memberships, training, releases, or organizational policies may have changed concurrently.

Document confounders and use appropriate cohorts or time series. When evidence is insufficient, report correlation or proxy signals rather than claiming causal impact.

## 19. Event Registry and Dashboard Ownership

### 19.1. Sample Event Registry

| Event | Capability | Trigger | Owner | Data class |
|---|---|---|---|---|
| catalog.search_submitted | Catalog | User submits search | Catalog team | Internal |
| catalog.entity_opened | Catalog | Entity page opened | Catalog team | Internal |
| template.task_started | Template | Task created | Scaffolder team | Internal |
| template.task_completed | Template | Terminal success | Scaffolder team | Internal |
| template.task_failed | Template | Terminal failure | Scaffolder team | Internal |
| techdocs.document_opened | TechDocs | Document route opened | Docs platform | Internal |
| plugin.action_completed | Plugin | Backend confirms success | Plugin owner | Internal |
| feedback.submitted | Feedback | Form accepted | Platform team | Confidential |

Data classes are illustrative and must align with organizational classification.

### 19.2. Metric Dictionary

Each metric requires:

- Name.
- Definition/formula.
- Numerator/denominator.
- Time window.
- Eligible population.
- Source events.
- Exclusion rules.
- Owner.
- Dashboard.
- Known limitations.

Never let two dashboards compute "active users" using conflicting definitions.

### 19.3. Dashboard Ownership

Every dashboard has an owner and review cadence. Owners must verify queries, labels, data freshness, and alert thresholds. Whenever event schemas change, dashboard owners must re-verify queries prior to release.

## 20. Lab Exercise: Measuring Portal Adoption and Feedback

### Objective

Design and implement a measurement plan across four capabilities: Software Catalog, Software Templates, TechDocs, and one DevOps plugin. Learners must define events, instrument them, build a dashboard, gather feedback, and propose a re-measurable improvement.

### Preparation

- A Backstage lab with Catalog, Scaffolder, and TechDocs.
- A sandbox DevOps plugin.
- A test analytics adapter or event collector.
- An event registry.
- A dashboarding tool.
- A survey/feedback form.
- A test user/team cohort.
- Privacy/data classification policies.
- Never use personal data or production credentials.

### Step 1 — Write Measurement Canvases

For each capability, document:

- Target user.
- Job-to-be-done.
- Desired outcome.
- Activation event.
- Success event.
- Failure/friction events.
- Guardrails.
- Owner.

### Step 2 — Define Event Schemas

Create an event registry covering at minimum:

- `catalog.search_submitted`
- `catalog.entity_opened`
- `template.task_started`
- `template.task_completed`
- `template.task_failed`
- `techdocs.document_opened`
- `plugin.view_opened`
- `plugin.action_completed`
- `feedback.submitted`

For each event, document schema version, timestamp, capability, environment, pseudonymous actor reference, outcome, and correlation ID where needed.

### Step 3 — Instrument

1. Add frontend events for search/entity/page actions.
2. Add backend events for task/plugin terminal outcomes.
3. Attach correlation IDs.
4. Deduplicate retry events.
5. Redact queries and payloads.
6. Verify events do not duplicate on React re-renders.
7. Verify event schemas in the collector.

### Step 4 — Build Metrics

Implement at least these metrics:

- Portal reach.
- Catalog adoption and metadata completeness.
- Template start-to-complete rate.
- Template failure by step.
- TechDocs unique readers and helpfulness.
- Plugin action success and error rates.
- Time-to-value.
- Feedback resolution time.

Document numerators, denominators, windows, and eligible populations.

### Step 5 — Build Dashboards

Dashboards should include:

- Overview by capability.
- Template funnel.
- Catalog search effectiveness.
- TechDocs freshness/helpfulness.
- Plugin reliability/action outcomes.
- Feedback categories and owners.
- Data freshness and event ingestion health.

### Step 6 — Gather Feedback

1. Add a brief feedback form to one capability.
2. Create a neutral survey.
3. Interview a simulated developer group or run a task-based usability test.
4. Redact sensitive info.
5. Classify feedback.
6. Assign owners and priorities.
7. Select one improvement.

### Step 7 — Re-Measure After Improvement

1. Record the baseline.
2. Deploy the improvement to the lab/cohort.
3. Monitor metrics over an equivalent window.
4. Compare outcomes and guardrails.
5. Record confounders.
6. Conclude whether the improvement met its goal.
7. Close the feedback loop with submitters.

### Results Table

| Capability | Activation event | Success event | Key metric | Guardrail | Owner |
|---|---|---|---|---|---|
| Catalog |  |  |  |  |  |
| Templates |  |  |  |  |  |
| TechDocs |  |  |  |  |  |
| DevOps plugin |  |  |  |  |  |

### Analysis Questions

- Why is a page view not an outcome?
- How do you define the eligible population?
- Which events belong in the frontend versus the backend?
- Why should raw search queries not be stored?
- How do you distinguish abandoned tasks from still-running tasks?
- Why does template task success not guarantee complete onboarding?
- Which metrics represent metadata completeness and freshness?
- How do you measure TechDocs helpfulness beyond dwell time alone?
- How do plugin view and plugin action completion differ?
- How do you avoid duplicate events from retries or component remounts?
- When are pseudonymous actor IDs needed, and who may re-identify them?
- How do you demonstrate that an improvement caused a better outcome?

### Completion Criteria

- Measurement canvases exist for all four capabilities.
- Event taxonomy has clear names and trigger definitions.
- Event schemas include version, owner, and data classification.
- Frontend/backend instrumentation is properly separated.
- Events omit secrets and unnecessary PII.
- Metrics specify numerators, denominators, and eligible populations.
- Dashboards feature appropriate breakdowns and data freshness.
- Feedback has categories, owners, and a lifecycle.
- At least one improvement includes baseline and post-change measurements.
- Limitations, biases, and confounders are documented.

## 21. Troubleshooting Telemetry and Feedback

| Symptom | Possible cause | How to verify |
|---|---|---|
| Unusually high page views | Duplicate route events or bots | Event ID, source type, route lifecycle |
| Many template starts, low success | Backend step failures or wrong denominator | Scaffolder task state and step logs |
| Frontend events present, backend outcomes missing | Requests missed backend or collector dropped | Correlation ID and ingestion lag |
| Task successes double-counted | Retries/webhook duplicates | Task ID, event ID, and deduplication |
| Sudden adoption drop | Login/identity mapping or lost telemetry | Eligible population, auth events, collector health |
| Rising search zero-results | Catalog ingestion, permissions, or taxonomy | Catalog processing and filters |
| High TechDocs views, low helpfulness | Content fails to solve the task | Surveys, interviews, and search refinement |
| High plugin action success, no downstream change | Backend emitted event too early | Cross-check downstream terminal state |
| Dashboards disagree across teams | Divergent metric definitions/denominators | Metric dictionary and queries |
| Raw events contain PII | Instrumentation/schema missing guardrails | Data scans, redaction, and access reviews |
| High feedback volume, no improvements | Missing owners or triage backlog | Feedback lifecycle and SLAs |
| Delayed events | Queue/collector backlog | Ingestion lag, retries, and dead-letter queues |

## 22. Feedback and Usage Governance Checklist

### Measurement Design

- [ ] Each capability has an outcome and target users.
- [ ] Activation and success events are defined.
- [ ] Metrics specify numerators/denominators.
- [ ] Eligible populations are defined.
- [ ] Time windows match jobs-to-be-done.
- [ ] Activity metrics are not substituted for outcomes.

### Instrumentation

- [ ] Event taxonomy has owners.
- [ ] Schemas are versioned.
- [ ] Frontend events emit only on clear actions/lifecycles.
- [ ] Backend events record terminal outcomes.
- [ ] Correlation IDs contain no secrets.
- [ ] Events are deduplicated.
- [ ] Bot/synthetic traffic is classified.
- [ ] Data freshness is monitored.

### Capability Metrics

- [ ] Catalog adoption/search effectiveness/metadata quality.
- [ ] Template funnel/task success/failures by step.
- [ ] TechDocs readership/helpfulness/freshness.
- [ ] Plugin usage/action success/reliability.
- [ ] Identity/access friction measured separately.

### Feedback Operations

- [ ] In-product feedback includes minimal context.
- [ ] Surveys are neutral and avoid fatigue.
- [ ] Interviews have consent and task scope.
- [ ] Feedback is redacted and categorized.
- [ ] Every issue has an owner and status.
- [ ] Loop is closed with submitters.

### Privacy and Governance

- [ ] Data minimization is applied.
- [ ] Pseudonymous IDs are governed.
- [ ] Consent/transparency align with policy.
- [ ] Raw event access is restricted.
- [ ] Feedback text has retention limits.
- [ ] Exports/re-identification are audited.
- [ ] Metric dictionary and dashboard owners exist.
- [ ] Review cadence and action logs are active.

## 23. Self-Assessment

Learners complete this lesson when they can explain how to measure a capability from user job to outcome, separate frontend/backend events, calculate metrics with proper denominators, collect feedback safely, and use evidence to select an improvement.

**Mistakes to avoid:** optimizing page views; using total headcount as the denominator; emitting events inside React renders; treating frontend clicks as task success; storing raw queries or tokens; counting retries as multiple completions; using time-on-page as the sole metric; mixing user activity with synthetic traffic; and collecting feedback without owners or response workflows.

The end result is an evidence-driven platform governance loop: measuring who uses each capability and how well they complete their work, uncovering friction through feedback, protecting user data, prioritizing improvements by impact, and verifying changes with post-release metrics.
