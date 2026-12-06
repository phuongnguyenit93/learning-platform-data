# Testing UI Usability and User Task Completion

A new developer on the team needs to create an HTTP service from the golden path, provision PostgreSQL, configure secrets, deploy to staging, and verify the endpoint. The portal loads, every button is clickable, and the API returns HTTP `200`, yet the user still cannot finish the task: the template name is hard to find, the form does not explain the `owner` field, quota errors appear only in logs, provisioning status never updates, and the Retry button submits a brand-new request. A test that checks only whether the page loads misses every one of those problems.

For an Internal Developer Platform (IDP), UI quality must be judged by whether users can accomplish real work goals under realistic conditions. Users must discover the right capability, understand prerequisites, complete the workflow, observe outcomes, recover from errors, and know what to do next. An interface can be responsive and free of JavaScript errors while still being confusing, keyboard-inaccessible, or prone to tricking users into provisioning the wrong resources.

In the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module, the IDP serves as an internal product helping developers self-create services, provision resources, and deploy via standardized paths. The portal and self-service APIs connect the service catalog, templates, policies, cloud providers, Kubernetes, CI/CD, secrets, and observability. This lesson covers testing usability and task completion across those journeys: defining users and goals, writing task contracts, verifying usability and accessibility, layering tests, measuring task success/time/error/abandonment, running usability sessions, automating E2E checks, testing degraded/permission states, protecting test data, and enforcing release gates.

The personas, thresholds, tools, and test data herein are examples. Organizations should calibrate them to their product, users, accessibility standards, browser support policies, and workflow risk levels. The goal is not a pretty usability score on a dashboard; the goal is enabling users to finish tasks accurately, safely, and repeatably.

## 1. UI Availability Differs from User Task Completion

At least four separate questions require verification:

1. **Technical availability:** do pages, APIs, and dependencies respond?
2. **Functional correctness:** do controls and workflows follow their contracts?
3. **Usability:** do users understand how to proceed and finish with reasonable effort?
4. **Task outcome:** does the work goal satisfy all expected postconditions?

| Aspect | Example Signal | What Remains Unproven |
|---|---|---|
| Page availability | Portal serves HTML/JS, route renders | Users can accomplish work |
| API availability | Requests succeed with low latency | Business outcome is correct |
| Functional behavior | Form validation and submit work | Users understand form fields |
| Usability | Users locate template and understand options | Provider side effects finished |
| Accessibility | Keyboard/screen reader can operate controls | Business workflow is accurate |
| Task completion | Service created, deployed, and smoke-tested | All personas/roles have good experiences |

A portal can maintain high uptime while users repeatedly abandon service creation due to confusing forms. A workflow can succeed in the backend while the UI fails to refresh status, causing developers to resubmit. Thus, tests must connect UI interactions to backend outcomes and final evidence.

### 1.1. Defining Success at the User Level

Task success is not "clicking Submit succeeded." For example, the task "create a staging service" succeeds only when:
- The service has a stable ID and correct owner.
- A repository is created from the selected template.
- Resources are provisioned per profile.
- Secret bindings are verified.
- Deployment reaches the desired state.
- The developer finds the endpoint/logs and knows how to verify it.
- No duplicate resources or out-of-scope permissions exist.

Outcomes can be categorized as:
- **Unassisted success:** user completes the task without help.
- **Assisted success:** completed after hints or assistance.
- **Partial success:** some steps finished, final goal unmet.
- **Failure:** goal not reached or reached incorrectly.
- **Abandonment:** user explicitly or implicitly stops before completion.
- **Unsafe success:** task finishes yet causes an unintended result, such as wrong owner/region or overly broad permissions.

Never lump assisted, partial, or unsafe successes into overall success.

## 2. Defining Personas, Permissions, and Context of Use

An IDP serves user groups with distinct goals and familiarity levels.

| Persona | Typical Goals | What They Need to Understand |
|---|---|---|
| Application developer | Create services, provision resources, deploy | Golden paths, inputs, statuses, logs, next actions |
| Service owner | Manage owners, dependencies, lifecycles, SLOs | Ownership, policies, readiness, impact |
| Platform engineer | Manage templates, policies, providers | Versions, rollouts, quotas, integration health |
| On-call/SRE | Handle incidents, rollbacks, reconciliation | Evidence, blast radius, safe actions |
| Security/IAM operator | Review access, approvals, exceptions | Actors, scopes, policy versions, audits |
| Engineering manager | Track adoption and lead time | Completion, blockers, reliability, ownership |

Do not assume every developer knows cloud, Kubernetes, IAM, or queue terminology. A good portal uses task-oriented language, offers technical detail on demand, and never forces users to decode raw provider errors.

### 2.1. Grouping by Experience Level

Testing should include:
- First-time IDP users.
- Developers who have created a few services.
- Power users relying on APIs/CLIs.
- Users navigating solely via keyboard/screen readers.
- Users with read-only or restricted roles.
- Users in teams/tenants with differing policies.

Novices uncover onboarding and terminology gaps; power users reveal repetitive friction, speed issues, and bulk workflow gaps. Never let one expert group stand in for the entire user base.

### 2.2. Context of Use

Account for:
- Desktop/laptop screens and viewports.
- Supported browsers/versions per policy.
- Network latency, VPNs, and proxies.
- Locales and timezones.
- Keyboard-only or assistive technologies.
- Interruption levels and concurrent tasks.
- Roles, tenants, and environments.
- Whether users are responding to an incident or onboarding.

Context directly shapes completion. A form comfortable on a wide monitor may be unusable on narrow viewports or at 200% zoom.

## 3. Mapping User Journeys and Critical Tasks

Start with journeys rather than a list of screens. A service-creation journey might look like:

~~~mermaid
flowchart LR
    A["Find service template"] --> B["Read requirements and pick profile"]
    B --> C["Enter name, owner, repo"]
    C --> D["Review policy and quota"]
    D --> E["Submit request"]
    E --> F["Track provisioning"]
    F --> G["Verify resources and deployment"]
    G --> H["Open logs, endpoint, dashboard"]
    H --> I["Complete onboarding"]
~~~

Each step can fail in distinct ways. For example, users might:
- Fail to locate the template.
- Pick the wrong profile.
- Not know which team slug format is valid.
- Not understand why policy denied the request.
- Submit successfully yet lose track of the request ID.
- Confuse `QUEUED` with `FAILED`.
- Not know whether retrying after a timeout is safe.
- Fail to find the endpoint after deployment.

### 3.1. Building a Critical Task Inventory

Prioritize by frequency, impact, and risk:

| Task | Frequency | Failure Impact | Testing Priority |
|---|---|---|---|
| Create service from template | High | High | P0 |
| Provision database/queue | High | High | P0 |
| Deploy/promote release | High | Very high | P0 |
| View status and handle failed workflows | High | High | P0 |
| Rotate/bind secrets | Medium | Very high | P0 |
| Change owner or access bindings | Medium | Very high | P0 |
| Create preview environment | High | Medium | P1 |
| Clean up/retire resources | Medium | Very high | P0 |
| Find docs/runbooks | Medium | Medium | P1 |
| View cost/usage | Variable | Medium | P2 |

P0/P1/P2 are example tiers. A rare task capable of deleting production resources can still be P0.

### 3.2. Task Statements

Write tasks around goals rather than UI click instructions.

Poor: "Click New Service, select Template A, and fill the form."

Better: "Create a staging HTTP service owned by team `payments` using an approved template, backed by PostgreSQL, and verify its health-check endpoint is deployed."

Task statements must not leak step-by-step UI answers during usability tests. Guiding exact clicks measures instruction-following rather than discoverability.

## 4. Writing Task Contracts and Acceptance Criteria

Every critical task needs a contract tying UI tests to backend outcomes.

~~~yaml
task:
  id: create-http-service-staging
  persona: application-developer
  goal: create-and-deploy-staging-service
  preconditions:
    - authenticated
    - member-of-team-payments
    - approved-template-available
    - staging-quota-available
  inputs:
    serviceName: invoice-api
    owner: team-payments
    environment: staging
    profile: http-service
  postconditions:
    - catalog-record-has-stable-id
    - owner-is-team-payments
    - repository-created-from-approved-template
    - required-resource-is-ready
    - deployment-health-check-passes
  safety:
    - no-production-resource
    - no-duplicate-logical-operation
    - no-privilege-escalation
  evidence:
    - operation-id
    - provider-resource-ids
    - catalog-state
    - deployment-revision
    - smoke-test-result
~~~

This is a pseudo-schema. Contracts let tests verify exact task completion and required side effects.

### 4.1. Preconditions

Specify:
- User is authenticated.
- Role/tenant/team matches.
- Template and policy versions exist.
- Quota/provider capacity suffices.
- Test environment can provision resources.
- Seed data and cleanup owners are ready.

When preconditions fail, tests must distinguish an expected blocked state from a test environment error.

### 4.2. Postconditions

Never stop at checking a toast notification. Verify:
- Catalog record.
- Owner/team.
- Workflow terminal state.
- Provider resource IDs.
- Resource configuration.
- Secret binding metadata.
- Deployment revision.
- Runtime smoke test.
- Audit event.
- Zero unintended duplicate resources.

### 4.3. Negative Acceptance Criteria

Tasks also need conditions that must never occur:
- Users cannot create resources in another tenant.
- Read-only users cannot see destructive actions.
- Policy denials create no partial resources.
- Retries create no new logical operations when outcomes are uncertain.
- Secret values never appear in UI, logs, or test artifacts.
- Users cannot mark workflows `SUCCEEDED` via client-side state.

## 5. Designing Usability Tests

Usability testing observes real users performing meaningful tasks in the product. Facilitators provide goals and context, then watch how users explore and act.

### 5.1. Moderated Usability Sessions

A session typically includes:
1. Introducing the goal and obtaining consent per policy.
2. Clarifying that the product is being tested, not personal skill.
3. Gathering relevant background, role, and experience.
4. Presenting a concise task scenario without click-by-click guidance.
5. Observing behaviors and timings.
6. Noting hesitations, errors, questions, and workarounds.
7. Asking what the user expects from statuses or outcomes.
8. Administering SEQ or post-task questions.
9. Debriefing and logging issues by severity.

### 5.2. Think-Aloud Protocol

Invite participants to voice their thoughts while working:
- "I think this template fits because..."
- "I am not sure if the owner field expects a slug or an email."
- "I cannot tell whether the request went through."
- "I am afraid clicking Retry will create another database."

Think-aloud reveals root causes but slows tasks down. Never treat think-aloud task times as unmoderated throughput baselines.

### 5.3. Moderation Bias

Moderators should:
- Follow a consistent script.
- Avoid explaining labels when users hesitate.
- Avoid pointing toward the right button.
- Intervene only when participants are stuck per protocol.
- Log every hint given.
- Avoid asking "Do you like this interface?" instead of observing tasks.
- Separate usability flaws from environment bugs.

### 5.4. Unmoderated Tests

Well-suited for testing:
- Template discoverability.
- Comprehension of messages and navigation.
- Short task completion.
- Comparing two copy/layout variants.
- First-click or information-scent studies.

Unsuitable for production-like workflows involving side effects, approvals, or secrets unless sandboxes and strict data controls are in place.

## 6. UI Heuristics and Principles for IDPs

Use heuristics as review checklists, never as substitutes for user testing.

### 6.1. Visibility of System Status

- Display the request ID immediately once durably accepted.
- Distinguish `ACCEPTED`, `QUEUED`, `RUNNING`, `VERIFYING`, `SUCCEEDED`, `FAILED`, and `UNKNOWN`.
- Show which step is running and which dependency is waiting.
- Display last updated/observed timestamps.
- Never show `READY` before postconditions pass.
- Provide progress indicators suited to asynchronous workflows.

### 6.2. Match Between System and User Language

Use "Create repository," "Select owning team," and "Provision PostgreSQL" instead of cryptic internal service names. Technical identifiers can sit in details or tooltips. Field labels should state formats and valid examples.

### 6.3. User Control and Recovery

- Allow reviewing inputs before submission.
- Distinguish cancel requested from verified cancellation.
- Indicate whether retrying is safe.
- Prevent duplicates on double-clicks.
- Provide routes to support/owners for `NEEDS_ATTENTION`.
- Destructive actions need confirmations stating exact scope and impact.

### 6.4. Consistency and Standards

- Use consistent terms for services, environments, owners, and resources.
- Button labels describe concrete actions.
- Status colors and labels follow consistent semantics.
- Form validation behaves consistently across templates.
- Navigation and breadcrumbs do not jump unexpectedly.

### 6.5. Error Prevention and Recognition Over Recall

- Validate inputs before submission.
- Display quotas, profiles, and regions prior to creation.
- Offer searchable team selectors instead of making users memorize slugs.
- Set safe defaults and explain them.
- Show a review summary before side effects.
- Show consequences of delete/retire actions.
- Never force users to memorize provider IDs.

### 6.6. Help and Documentation

- Place field-level guidance beside inputs.
- Link directly to template docs and runbooks.
- Error messages state reason, impact, and next action.
- Allow task-based help search.
- Never force users to leave forms and lose unsaved inputs to read docs.

## 7. Accessibility Is a Prerequisite for Task Completion

Accessibility must be tested within real journeys, not merely via automated scanners. Organizations may adopt WCAG 2.2 AA as a baseline if designated; define exact versions and scope in your accessibility policy.

### 7.1. Keyboard-Only Navigation

Verify:
- Logical tab order.
- Clear focus indicators.
- Zero keyboard traps.
- Dialogs open, close, and restore focus properly.
- Dropdowns and selects work via keyboard.
- Drag-and-drop has keyboard alternatives.
- Shortcuts do not collide with browsers or assistive technologies.
- Submission and validation do not require a mouse.

### 7.2. Screen Readers

Verify:
- Heading hierarchy.
- Landmarks and navigation regions.
- Accessible names for inputs and buttons.
- Errors programmatically associated with fields.
- Status updates announce appropriately.
- Modals/dialogs have labels and focus management.
- Table headers and cell relationships.
- Icon-only controls carry accessible names.
- Loading/progress states expose semantics.

### 7.3. Visual Accessibility

- Sufficient text/control contrast.
- Never convey status by color alone.
- Zoom/reflow up to required thresholds.
- No clipped or overlapping text.
- Respect reduced motion preferences.
- Visible focus across themes.
- Sufficient contrast on error and disabled states.
- Target sizes meet chosen standards.

### 7.4. Accessibility Test Layers

| Layer | Example |
|---|---|
| Static analysis | Lint JSX/HTML semantics |
| Automated browser scan | Axe-like checks across key routes |
| Keyboard test | Complete service creation without a mouse |
| Screen-reader test | Navigate forms, errors, statuses, and dialogs |
| Manual visual review | Contrast, zoom, reflow, motion |
| User testing | Participants using assistive tech complete tasks |

Automated scans catch common issues yet cannot prove a flow is genuinely usable. Combine automation with manual checks.

## 8. Testing Critical UI States

A solid UI covers more than the happy path. Every component and journey needs state coverage.

| UI State | What Must Display | What to Test |
|---|---|---|
| Initial/empty | Starting guidance and prerequisites | Users understand next steps |
| Loading | Progress or skeleton | No layout shift or duplicate submits |
| Accepted/queued | Request ID and queue state | Users do not resubmit |
| Running | Active step/progress and timestamp | Progress reflects real evidence |
| Success | Outcome and next actions | Backend postconditions hold |
| Validation error | Field + how to fix | Focus/error association |
| Permission denied | Required role/scope and owner path | No leakage of sensitive resources |
| Quota exhausted | Quota/scope and how to request increase | No futile retries |
| Provider unavailable | Degraded state and affected capabilities | Independent capabilities keep working |
| Unknown outcome | Unverified status and reconciliation | Retry disabled when unsafe |
| Partial success | Completed vs. incomplete steps | Not collapsed into generic failure |
| Stale data | Last observed timestamp | Snapshot not presented as live |
| Empty search | Query and ways to broaden | No dead ends |
| No data | Distinguish zero records from pipeline failure | No false healthy indicators |
| Cancel requested | Cancellation in progress | Not shown cancelled before verification |

### 8.1. Loading States Must Not Hide Errors

If a request waits 20 minutes on a provider, an endless spinner is inadequate. Show:
- Operation ID.
- Current step.
- Last update.
- Retry/timeout policy.
- Link to details.
- Handling when progress stops updating.
- Safe cancel/reconcile guidance.

### 8.2. Error Messages Must Aid Recovery

An error message should cover:
1. What happened.
2. Scope of impact.
3. Whether user action is needed.
4. Safe next steps.
5. Correlation ID for support.

Never display raw stack traces, tokens, account IDs, or secrets.

## 9. Testing Forms, Validation, and Destructive Actions

Service-creation forms involve many inputs and dependencies.

### 9.1. Form Validation

Verify:
- Required vs. optional fields.
- Formats and lengths.
- Unicode, whitespace, and reserved names.
- Duplicate service names within scope.
- Team/owner selection.
- Environment/profile compatibility.
- Region/provider availability.
- Quota and policy checks.
- Async validation states.
- Error summaries and field-level errors.
- Preserving valid inputs after errors.
- Server-side validation independent of the client.

Client validation improves UX, yet the server must re-validate everything. Never trust inputs or hidden fields sent by browsers.

### 9.2. Review Step

Before side effects:
- Display service name, owner, and environment.
- Template, version, and profile.
- Resource types, regions, sizes, and cost estimates if available.
- Permissions and approval requirements.
- Data and security implications.
- Resource lifecycle/TTL.
- Planned provisioning steps.

### 9.3. Destructive Actions

For delete, retire, and rotate:
- Identify the exact resource and environment.
- List dependencies and impact.
- Confirm actor permissions.
- Require typed confirmation for high-risk actions.
- Prevent double submission.
- Enforce idempotency and operation status tracking.
- Verify postconditions.
- Clarify cancellation/rollback semantics if supported.
- Record audit events.

Never use one generic "Are you sure?" modal for every destructive operation.

## 10. Testing Asynchronous Workflows and Task Progress

Provisioning and deployments are normally asynchronous. The UI must bridge backend states to user goals.

~~~mermaid
sequenceDiagram
    participant U as Developer
    participant UI as Portal
    participant API as IDP API
    participant W as Workflow
    participant P as Provider
    U->>UI: Submit create-service
    UI->>API: POST request with idempotency key
    API->>W: Persist intent and enqueue
    API-->>UI: 202 + operationId
    UI-->>U: Accepted / queued
    W->>P: Provision resource
    P-->>W: Operation accepted
    W->>P: Verify resource state
    W->>W: Persist terminal outcome
    UI->>API: GET operation status
    API-->>UI: SUCCEEDED + evidence
    UI-->>U: Resource ready + next steps
~~~

### 10.1. Polling and Event Updates

Test:
- Polling intervals and backoffs.
- Duplicate status events.
- Out-of-order events.
- Browser refreshes/reopening tabs.
- Network disconnects/reconnects.
- Tab backgrounding/foregrounding.
- Session expiration mid-workflow.
- Status projection lag.
- Provider timeout-after-side-effect.
- Terminal status never overwritten by stale events.

The UI must retain operation identity across reloads. Never submit a new request merely because a component remounts.

### 10.2. Progress Must Reflect Real State

Never show "80% complete" without meaningful steps or grounded estimates. For multi-step workflows, show "3/5 steps verified" alongside the waiting step name. When progress is unmeasurable, show status with timestamps instead of fake percentages.

### 10.3. Idempotency and Double-Clicks

- Disable or guard submit while a request is in flight.
- Send backend idempotency keys per logical action.
- Refreshes do not fire new requests.
- Retrying the same operation reuses the same key per contract.
- `UNKNOWN` states disable unsafe resubmissions.
- Test multiple tabs and repeated Enter key presses.

## 11. Test Pyramid for UI and Task Completion

An effective strategy balances multiple layers with distinct goals.

| Test Layer | Goal | Example |
|---|---|---|
| Unit | Pure logic and state mapping | Validation, status formatters, permission predicates |
| Component | UI component behavior | Forms, dropdowns, dialogs, error summaries |
| Contract/API | UI/API schemas and error semantics | `202`, `403`, `429`, `UNKNOWN` |
| Integration | Portal with catalog/workflow/adapters | Submit, poll, update |
| E2E | Task from start to postconditions | Create service, provision DB, deploy |
| Visual regression | Layout/rendering stability | Template cards, status panels |
| Accessibility | Semantics and interaction | Keyboard, screen readers, contrast |
| Performance/resilience | Journeys under load/degraded dependencies | Slow providers, queue backlogs |
| Usability research | Can real users finish tasks? | Moderated task sessions |

The test pyramid is not a rigid quota rule. Keep logic in unit/component tests, preserve focused E2E tests for critical journeys, and run usability sessions to uncover issues code cannot reveal.

### 11.1. Select E2E Cases by Risk

You do not need browser E2E for every template × provider × region combination. Use:
- Representative golden paths.
- API/contract tests for broad combinations.
- Pairwise/configuration tests.
- Browser E2E for high-risk workflows.
- Manual exploratory tests for new flows or major changes.

### 11.2. Test by Journey, Not Only by Page

Every page may render cleanly while navigation from the catalog into the create flow is broken. E2E tests should start from real developer entry points and verify end outcomes.

## 12. Reliable E2E Automation

Use browser automation to verify user behavior while avoiding brittle tests coupled to DOM internals.

### 12.1. Selectors and Assertions

Prefer:
- Role + accessible name.
- Labels.
- Placeholders when genuinely part of the contract.
- Stable test IDs when no semantic locator fits.
- Meaningful URL/state assertions.

Avoid selectors tied to internal CSS classes or `nth-child` positions unnecessarily.

Playwright example:

~~~typescript
import { test, expect } from "@playwright/test";

test("developer creates a staging service", async ({ page }) => {
  await page.goto("/catalog");

  await page.getByRole("link", { name: "Create service" }).click();
  await page.getByRole("heading", { name: "Choose a template" }).waitFor();

  await page.getByRole("button", { name: "HTTP service" }).click();
  await page.getByLabel("Service name").fill("invoice-api-e2e");
  await page.getByLabel("Owning team").selectOption("team-payments");
  await page.getByLabel("Environment").selectOption("staging");

  await page.getByRole("button", { name: "Review request" }).click();
  await expect(page.getByText("invoice-api-e2e")).toBeVisible();

  await page.getByRole("button", { name: "Submit request" }).click();
  await expect(page.getByText(/Request ID/)).toBeVisible();

  const operationId = await page.getByTestId("operation-id").textContent();
  expect(operationId).toBeTruthy();

  await expect(page.getByTestId("operation-state")).toHaveText("SUCCEEDED", {
    timeout: 120_000
  });
  await expect(page.getByTestId("service-readiness")).toHaveText("READY");
});
~~~

This is an illustrative example. Real tests must generate run-unique names, use test tenants, wait according to realistic provider SLAs, and verify catalog/provider postconditions via APIs or fixtures. Never use giant timeouts to mask stalled workflows.

### 12.2. Wait on Conditions, Never Fixed Sleeps

Avoid fixed sleeps like waiting 30 seconds after submission. Wait for observable conditions:

~~~typescript
await expect(page.getByTestId("operation-state"))
  .toHaveText("SUCCEEDED", { timeout: 120_000 });
~~~

For multi-step workflows, poll operation endpoints or consume event streams. Record wait durations and failure reasons.

### 12.3. Flaky Tests

Common causes:
- Shared test data.
- Async races.
- Unstable real dependencies.
- Fragile selectors.
- Animation/timing glitches.
- Uncleaned state.
- Test-order dependencies.
- Environment capacity/quotas.
- Unmodeled eventual consistency.

Never fix flakiness with unlimited retries. Track flaky rates, triage root causes, and assign owners/expirations to quarantined tests.

## 13. Visual Regression and Responsive Testing

Visual regression catches:
- Broken layouts.
- Clipped text.
- Overlapping buttons/fields.
- Missing status badges.
- Unintended theme/density shifts.
- Dialogs cut off by viewports.
- Empty/error states lacking proper spacing.

### 13.1. Screenshot Testing

Standardize:
- Browser/OS/fonts.
- Viewport/device scale.
- Locale/timezone.
- Seed data and deterministic timestamps.
- Disabled animations.
- Stable test environment.
- Deliberate masking of dynamic fields.

Never mask entire status panels or critical content; doing so hides regressions.

### 13.2. Responsive Breakpoints

Verify:
- Wide desktop.
- Laptop.
- Tablet.
- Mobile/narrow viewports if supported.
- 200% zoom and reflow.
- Long service/team names.
- Large tables.
- Dialogs/forms displaying validation errors.
- Navigation collapse.

Do not merely resize windows; confirm tasks remain completable at each viewport.

### 13.3. Themes and Localization

- Light/dark themes.
- Contrast.
- Vietnamese diacritics and Unicode.
- Long translated labels.
- Dates/times/timezones.
- Number/currency formatting.
- Truncation/overflow handling.
- Copy free of hardcoded or mixed locales.

## 14. Browser, Device, and Network Coverage

Build a support matrix aligned with browser policies and usage telemetry.

| Dimension | Example Coverage | Goal |
|---|---|---|
| Browser engine | Chromium, Firefox, WebKit | Core journeys compatible |
| Browser version | Current and supported previous | No regressions on supported releases |
| OS | Windows, macOS, Linux | Keyboard/font/rendering |
| Viewport | Desktop, tablet, narrow | Responsive task completion |
| Network | Normal, high latency, packet loss | Loading/reconnect/retry |
| Session | Fresh, expired, multi-tab | Auth/session semantics |
| Locale | Vietnamese/English | Copy, dates, validation |
| Assistive tech | Keyboard, screen reader, zoom | Accessibility |

Full combinations across everything are unnecessary. Use risk-based matrices and pairwise coverage; test critical browser/OS pairs explicitly.

### 14.1. Network Conditions

Simulate:
- High latency.
- Intermittent disconnects.
- Slow responses.
- `429`/`503`.
- Request timeouts after side effects.
- WebSocket/SSE disconnects.
- DNS/TLS errors.
- Failed session refreshes.

Verify the UI preserves form data, operation identities, and accurate status without creating duplicates upon reconnection.

## 15. Testing Permissions and Multi-Tenant Experiences

Task completion must obey permission boundaries. Being blocked due to missing permissions can be the expected outcome, yet the UI must explain clearly without leaking data.

### 15.1. Role-Based Scenarios

- Developers can create services in their own team.
- Developers cannot create resources in another tenant.
- Service owners can update permitted metadata.
- Read-only users can only view.
- Platform operators can reconcile within assigned scopes.
- Approvers approve only changes within policy scope.
- Break-glass actions require elevated controls.

### 15.2. UX on Permission Denied

Messages should:
- State the denied action.
- State the required scope/role if safe to disclose.
- Point to owner/access-request workflows.
- Preserve non-sensitive inputs so users do not retype everything.
- Never reveal whether a private resource exists if disallowed.
- Never turn `403` into generic success or empty lists.

### 15.3. Cross-Tenant Leakage Tests

Check:
- Catalog search.
- Team/resource autocomplete.
- URL/resource ID enumeration.
- Error responses.
- Exports/downloads.
- Browser caches.
- Multi-tab/session switching.
- Operation ID status polling.
- Logs and test artifacts.

Do not test only backend authorization; UI caches and search suggestions can also leak metadata.

## 16. Testing Degraded Modes and Dependency Failures

The portal must keep independent capabilities working when one integration degrades.

| Dependency Failure | Expected UX | Task Test |
|---|---|---|
| Git provider unavailable | Repo creation `QUEUED`/`DEGRADED` | Catalog reads still work |
| Cloud provisioning `429` | Request waits per `Retry-After` | Prevents resubmission |
| Kubernetes API timeout | Deployment `UNKNOWN`/`VERIFYING` | Never marks rollout failed while outcome is uncertain |
| Secret manager outage | Binding pending/blocked | Never exposes secret values |
| Catalog API read-only | Snapshot with freshness marker | Blocks destructive edits |
| Policy engine unavailable | Fail-safe per action | Never bypasses authorization |
| Observability backend down | Dashboard degraded/stale | Workloads not falsely marked failed |
| Identity provider unavailable | Session/token behavior per policy | Never widens rights from stale caches |

### 16.1. Capability Matrix

The UI can indicate:
- Catalog: `AVAILABLE`.
- Create repository: `DEGRADED`.
- Provision database: `UNAVAILABLE`.
- Existing deployment: `AVAILABLE`.
- New deployment: `DEGRADED`.
- Logs: `STALE`.
- Rollback: `AVAILABLE`.

Verify users can complete independent tasks without being locked out by an overly broad "IDP unavailable" banner.

### 16.2. Unknown Outcomes

After a timeout, the provider may have already created the resource. The UI must display `UNKNOWN`/`VERIFYING`, the operation ID, and guidance not to resubmit. E2E tests must confirm the backend creates no duplicates, not just check screen text.

## 17. Measuring Task Completion and Usability Metrics

Define metrics before running tests.

### 17.1. Task Success Rate

\[
\text{Task success rate} =
\frac{\text{Tasks satisfying all postconditions}}
{\text{Total tasks attempted}}
\times 100\%
\]

Report unassisted, assisted, partial, failed, and unsafe successes separately. Never count a task complete merely because the UI showed success if provider/catalog postconditions failed.

### 17.2. Time on Task

Measure from when the participant begins the task until the outcome is reached. Record separately:
- Active time.
- System wait time.
- Time spent blocked.
- Moderator assistance.
- External provider delays.

A provisioning workflow waiting 10 minutes on a provider must not be reported as 10 minutes of UI effort. Report both end-to-end elapsed time and user active time.

### 17.3. Error Rates and Recovery

Measure:
- Input errors.
- Navigation errors.
- Wrong selections.
- Repeated submissions.
- Permission misunderstandings.
- Retry/resubmit mistakes.
- Error recovery success.
- Support/help requests.
- Unsafe side effects.

### 17.4. Abandonment

\[
\text{Abandonment rate} =
\frac{\text{Tasks started that neither reached outcome nor finished}}
{\text{Tasks started}}
\times 100\%
\]

Define abandonment windows and session timeout handling. A user switching tabs to read docs and returning has not necessarily abandoned.

### 17.5. Satisfaction and Perceived Effort

Consider using:
- **SEQ (Single Ease Question):** rating task ease immediately upon completion.
- **SUS (System Usability Scale):** standardized questionnaire assessing overall usability.
- Confidence ratings: how confident users feel the task succeeded properly.
- Qualitative comments: what caused confusion or workarounds.

Never substitute satisfaction scores for task success. Users may enjoy an interface while still provisioning wrong resources.

### 17.6. Funnel Metrics

Example stages:
- Catalog viewed.
- Template selected.
- Form completed.
- Review reached.
- Request accepted.
- Workflow completed.
- Service verified/used.

Funnels pinpoint drop-off steps, though they must be segmented by role, template, provider, environment, and experience level. Never put user IDs or resource names in metric labels.

## 18. Journey Telemetry and Privacy

Instrument events along the task lifecycle:
- `journey_started`
- `template_selected`
- `form_validation_failed`
- `request_submitted`
- `operation_accepted`
- `operation_terminal`
- `resource_verified`
- `task_abandoned`
- `help_opened`
- `retry_clicked`
- `support_requested`

Events should carry:
- Event name/version.
- Journey/task type.
- Template/profile category.
- Controlled role cohort.
- Outcome/reason code.
- Duration bucket.
- Controlled correlation ID.
- Timestamp.

Never collect:
- Secrets/tokens.
- Unnecessary raw form contents.
- Source code/repository contents.
- Sensitive tenant data.
- Keystrokes or screen recordings outside consent/scope.

### 18.1. Event Semantics

`request_submitted` does not equal `task_completed`. `operation_terminal` also does not guarantee task usability if further postconditions remain. Define events and funnels by contract, avoiding double-counting duplicate events.

### 18.2. Segment Without Cardinality Explosion

Use bounded dimensions like task type, outcome, role cohort, provider class, and region group. Never use request IDs, service names, emails, or arbitrary error messages as metric labels.

## 19. Sampling Participants and Running Usability Research

### 19.1. Participant Selection

Recruit participants representing:
- Roles.
- Experience levels.
- Team size/maturity.
- Usage frequency.
- Accessibility needs.
- Key workflows.

Sample size depends on goals, diversity, and qualitative vs. quantitative scope. A handful of sessions exposes major blockers, though it cannot establish precise population-wide success rates.

### 19.2. Scenario Design

A strong scenario:
- Provides realistic context.
- States goals and constraints.
- Reveals zero step-by-step UI hints.
- Has verifiable outcomes.
- Uses safe test data.
- Requires zero production changes from participants.

Example: "You need to create a staging service for the `payments` team with a database and health endpoint. Use the portal to complete this and tell me when you are confident the service is ready."

### 19.3. Observation Notes

Record:
- First click.
- Navigation path.
- Hesitations.
- Backtracking.
- Wrong turns.
- Field errors.
- Questions asked.
- Help usage.
- Moderator interventions.
- Task outcome.
- Timings.
- Confidence.
- Consented quotes.

Do not speculate on user motives; record observable behaviors and verbatim quotes.

## 20. Analyzing Usability Findings and Severity

| Severity | Description | Example |
|---|---|---|
| Critical | Blocks vital tasks or yields unsafe outcomes | User creates resource in wrong tenant |
| High | Most users fail to finish primary task | Cannot locate Create Service |
| Medium | Workaround exists yet causes confusion/waste | Owner field lacks format guidance |
| Low | Minor annoyance, does not block task | Inconsistent labels/copy |
| Enhancement | Improvement opportunity | Bulk actions for power users |

Each finding needs:
- Finding ID.
- Journey/step.
- Persona/role.
- Evidence (video/timing/quotes/test results).
- Frequency/severity.
- User/business impact.
- Root-cause hypothesis.
- Recommendation.
- Owner.
- Acceptance criteria.
- Retest plan.

Never score severity by complaint volume alone; a rare defect that grants excessive permissions remains critical.

## 21. Test Data and Environment Strategy

Task-completion testing needs realistic data without sensitive production records.

### 21.1. Test Environment

- Isolated tenant/account/project.
- Provider sandbox or bounded quota.
- Dedicated test identities/roles.
- Seeded teams/templates/policies.
- Deterministic fixture resources.
- Stable callback/webhook endpoints.
- Synthetic test secret values.
- Cleanup jobs and TTLs.
- Dedicated observability for test runs.
- Versioned environment configurations.

### 21.2. Test Data Lifecycle

Each test run should:
1. Create namespace/tenant/run ID.
2. Seed owned data.
3. Execute the task.
4. Verify postconditions.
5. Capture evidence.
6. Clean up resources.
7. Verify cleanup.
8. Revoke temporary credentials.
9. Save secret-free reports.

If cleanup fails, file a finding and owner; never let test resources accumulate into orphans.

### 21.3. Test Order Independence

Every test must run standalone or declare explicit dependencies. Use run-unique resource names and idempotent fixture setups. Avoid tests mutating a shared catalog record or quota simultaneously.

## 22. Performance and Perceived Performance

A task can be functionally right yet so sluggish that users abandon it.

Measure:
- First contentful/meaningful render per journey.
- Time to interactive.
- Search result latency.
- Form validation latency.
- Submit acknowledgment latency.
- Status refresh delay.
- Time to task completion.
- Provider wait vs. UI wait.
- Long tasks/main-thread blocking.

### 22.1. Skeletons, Optimistic UI, and Progress

- Use skeletons when layout structure is known.
- Use optimistic UI only for safely rollbackable or confirmed updates.
- After submission, show `ACCEPTED` only once durable acceptance completes.
- Never show `READY` before provider/postcondition verification.
- Base progress steps on workflow evidence.
- Display timestamps on stale states.

### 22.2. Performance Under Degraded Conditions

Test with:
- Slow APIs.
- High latency.
- Queue backlogs.
- Stale search indexes.
- Provider rate limiting.
- Reconnecting after offline intervals.
- Large catalogs.
- Multiple status-polling tabs.

Prevent polling UIs from triggering load storms when backends degrade. Use backoffs, appropriate caching, and visibility-aware polling.

## 23. Testing Search, Navigation, and Information Architecture

Developers typically begin by searching for a capability rather than navigating to a known URL.

Test:
- Searching by service/template/capability name.
- Synonyms and domain keywords.
- Filtering by owner, environment, lifecycle.
- Empty/no-result states.
- Typos and partial matches.
- Keyboard navigation across results.
- Search permission boundaries.
- Deep links to resources/workflows.
- Breadcrumb/back navigation.
- Browser refreshes on nested routes.
- Links to docs/runbooks.
- Terminology consistency across portal, CLI, and API.

### 23.1. Information Scent

Category and template names must help users predict where to click. If "Managed Workload Bootstrap" actually creates an HTTP service, use goal-oriented names and clear descriptions. Never use internal team codenames as primary labels for developers.

### 23.2. Empty States

Empty states should clarify:
- Are there zero resources yet, or did the query match nothing?
- Does the user have permission to create one?
- Which templates are permitted?
- What is the next step?
- If unauthorized, whom to contact?

Never render an empty state when the API errored or the user lacks read permissions.

## 24. Test Strategy for Releases and Regressions

Evaluate risk for every UI/flow change:
- Copy/labels.
- Navigation/layouts.
- Form schemas.
- Policies/permissions.
- Provider integrations.
- Workflow state semantics.
- Resource lifecycles.
- Accessibility.
- API contracts.
- Template versions.

### 24.1. Release Gates

Example gate:
- Unit/component tests pass.
- API/contract tests pass.
- Critical E2E journeys pass.
- Zero critical accessibility blockers.
- Zero critical visual regressions.
- Permission/tenant isolation tests pass.
- Error/degraded-state tests pass.
- Task success/usability findings within agreed thresholds.
- Zero unresolved critical/high findings without explicit risk acceptance.
- Telemetry and rollback paths ready.

Gates require owners and evidence, not merely green CI badges.

### 24.2. Progressive Rollouts

- Internal dogfooding.
- Small developer cohort.
- Single-team/tenant canary.
- Broader rollout.
- General availability.

Monitor task completion, errors, support contacts, abandonment, and rollback signals. If task success drops, halt rollout even if technical uptime stays green.

### 24.3. Feature Flags and Migrations

When changing forms/schemas/navigation:
- Version test data.
- Support old/new routes during rollout.
- Preserve draft inputs.
- Maintain deep links.
- Measure cohort behavior.
- Provide rollback/kill-switch flags.
- Retest accessibility.

## 25. Manual Exploratory Testing

Automation cannot replace exploratory testing across novel states.

Exploratory sessions can focus on:
- Completing tasks unguided.
- Trying unusual inputs.
- Switching tabs mid-workflow.
- Reloading during provisioning.
- Expiring sessions mid-form.
- Switching roles across two browser contexts.
- Network disconnects.
- Degraded providers.
- Long/oversized names.
- Keyboard-only flows.
- Screen readers.
- Browser back/forward.
- Duplicate submits.
- Cancelling while provider operations run.

Use time-boxed charters, capture evidence, and never run destructive exploratory actions on production.

## 26. Runbook for Task Completion Regressions

1. Identify affected journey/task types and cohorts.
2. Inspect funnels from start to terminal outcomes.
3. Separate UI bugs, API failures, provider failures, and policy denials.
4. Review browser/network traces and correlation IDs.
5. Reproduce in an isolated tenant with the matching role/template/profile.
6. Verify state transitions, form inputs, and API contracts.
7. Check for resource side effects/duplicates.
8. Identify safe workarounds if available.
9. Disable feature/roll back if critical tasks or safety are impacted.
10. Fix the root cause and add regression tests.
11. Re-run accessibility/usability checks if interactions changed.
12. Monitor post-rollout cohorts and confirm task success recovers.

Never ask users to resubmit requests while prior outcomes are `UNKNOWN`. Reconcile before retrying.

## 27. Task Completion Testing: Sample Matrix

| Journey | Happy Path | Negative/Degraded | Accessibility | Outcome Evidence |
|---|---|---|---|---|
| Create service | Template → form → review → submit | Name conflict, policy deny, provider down | Keyboard, labels, errors | Catalog, repo, workflow |
| Provision database | Pick profile/region | Quota `429`, timeout-after-create | Screen reader status | Provider ID, config, binding |
| Deploy | Select revision → deploy | Build failure, rollout timeout | Focus/status updates | Deployment revision, health |
| Manage ownership | Change team owner | No permission, stale team | Confirmations/dialogs | Catalog + IAM audit |
| Rotate secret | Request rotation | KMS down, partial rollout | Accessible confirmations | Secret version, consumer status |
| View service health | Open status/dashboard | No data, stale telemetry | Table/chart alternatives | Source timestamp, query result |
| Clean up preview | Retire resource | Active workload, delete timeout | Destructive confirmations | Provider absence, ledger |
| Recover workflow | Open operation details | `UNKNOWN`, `NEEDS_ATTENTION` | Status announcements | Reconciliation evidence |

### 27.1. Coverage Dimensions

For each journey, select:
- Persona/role.
- Tenant.
- Template/profile.
- Provider/region.
- Browser/viewport.
- Network state.
- Workflow state.
- Dependency health.
- Accessibility mode.
- Data freshness.

Use risk-based coverage rather than multiplying every dimension into an unmanageable combinatorial explosion.

## 28. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Testing only page loads | Unclear if users finish tasks | Journey-based E2E with postconditions |
| Treating toast success as task success | Resources may still be unready | Verify backend/provider state |
| Testing only happy paths | Unknown degraded/error behavior | State/negative test matrices |
| Personas limited to power users | Onboarding UX gaps go unseen | Sample by role/experience |
| Moderators guiding clicks | Biased usability results | Unguided task scenarios |
| Measuring only satisfaction | Unclear if tasks succeeded accurately | Task success + satisfaction |
| Not separating wait vs. active time | Misjudged UI performance | Measure both separately |
| Fragile CSS selectors in E2E | Flaky tests on UI refactors | Role/label/accessibility selectors |
| Using fixed sleeps | Slow and flaky | Wait on observable conditions |
| Retrying tests to hide flakiness | False green CI | Flaky triage and ownership |
| Accessibility via scanners alone | Misses keyboard/screen reader barriers | Manual + assistive-tech testing |
| Testing with production data | Data leakage | Synthetic isolated fixtures |
| Skipping cleanup verification | Orphaned resources/costs | Final inventory scans |
| Status UI ignoring `UNKNOWN` | Duplicate resubmissions | Safe retry contracts |
| Skipping multi-tenant UI cache tests | Metadata leakage | Cross-tenant tests |
| Over-masking visual snapshots | Hides regressions | Minimal masking, review diffs |
| Empty states masking API errors | Users misinterpret failures | Separate no-data/error states |
| Fake progress percentages | False confidence | Step evidence and timestamps |
| Skipping deep links/refreshes | Workflows lose context | Navigation/session E2E |
| Not retesting post-rollout | Regressions recur | Cohort telemetry and acceptance gates |

## 29. Usability and Task Completion Checklist

Before releasing a critical journey, verify:

1. **Persona:** are roles, experience levels, and user contexts clear?
2. **Task statements:** are user goals and postconditions verifiable?
3. **Preconditions:** are roles, quotas, templates, providers, and test data valid?
4. **Journey map:** entry points, steps, decision points, and exit criteria defined?
5. **Task outcomes:** unassisted, assisted, partial, failed, abandoned, and unsafe distinguished?
6. **Usability:** labels, navigation, terminology, help, and error recovery clear?
7. **Accessibility:** keyboard, screen readers, focus, contrast, zoom/reflow verified?
8. **Functional:** form validation, server validation, dialogs, search, and status tested?
9. **Async:** `ACCEPTED`/`QUEUED`/`RUNNING`/`UNKNOWN`/terminal semantics accurate?
10. **Idempotency:** double-clicks, refreshes, retries, and multi-tab safe?
11. **Permissions:** role/tenant isolation, denied states, zero data leakage?
12. **Degraded:** provider outages, stale caches, no-data, and partial successes covered?
13. **Automation:** unit/component/contract/E2E/visual/a11y coverage balanced?
14. **Browsers/devices:** supported browsers, viewports, locales, and networks covered?
15. **Metrics:** task success, time-on-task, errors, recovery, abandonment, SEQ/SUS tracked?
16. **Privacy:** consent, data minimization, secret redaction, and retention enforced?
17. **Test environments:** isolated tenants, quotas, fixtures, and cleanup in place?
18. **Release gates:** critical journeys and safety controls backed by evidence?
19. **Regressions:** findings resolved and retested?
20. **Ownership:** test owner, journey owner, support paths, and rollback decisions clear?

### Practical Exercise: Testing Service Creation and Deployment for New Developers

An IDP portal offers these capabilities:
- Service catalog and template registry.
- HTTP service creation form.
- Policy/quota validation.
- Git provider creating repositories.
- Cloud provider provisioning PostgreSQL.
- Secret manager binding credentials.
- Kubernetes deploying workloads.
- Observability onboarding and dashboards.

A new developer on the `payments` team needs to create `invoice-api` in staging with PostgreSQL, a health endpoint, and a dashboard. During a test session:
- The developer takes 2 minutes to locate the template.
- The owner field fails to clarify whether a team slug or email is needed.
- Submitting returns `202`, yet the UI displays "Service created."
- The cloud provider times out after possibly creating the database.
- The Retry button remains active.
- Screen readers fail to announce status changes.
- Catalog projection lags by 3 minutes.
- The developer cannot tell whether the endpoint is usable yet.

Design:

**A — Task contract:** persona, goal, preconditions, inputs, postconditions, safety constraints, and evidence.

**B — Journey map:** entry point, template discovery, form, review, submit, async progress, readiness verification, and next actions.

**C — Usability study:** write an unguided scenario, moderator script, observation sheet, and SEQ/confidence questions.

**D — UI state model:** define `ACCEPTED`, `QUEUED`, `RUNNING`, `UNKNOWN`, `VERIFYING`, `DEGRADED`, `SUCCEEDED`, and `NEEDS_ATTENTION` with copy for each.

**E — Accessibility:** check keyboard, screen reader announcements, focus, labels, errors, contrast, and zoom.

**F — Automation:** select unit/component/contract/E2E/visual/a11y tests; write an E2E example checking request IDs and terminal postconditions.

**G — Failure injection:** test timeout-after-create, `429`, stale catalog, session expiry, duplicate submits, policy denials, and status projection lag.

**H — Metrics:** define task success, active/elapsed time, error/recovery, abandonment, funnels, and support-assisted completion.

**I — Security/data:** design isolated tenants, synthetic fixtures, secret redaction, cross-tenant tests, and cleanup.

**J — Release gate:** define pass/fail criteria, severities, owners, canary rollouts, and retest plans.

Deliverables should include a task contract, journey map, usability protocol, UI state/message matrix, accessibility checklist, automation strategy, metrics dashboard, test matrix, release gate, and action tracker. Success is achieved when a new developer can **find the right template, create the right service, understand asynchronous states, avoid duplicate submissions, verify the service is usable, and complete the task via keyboard/assistive technologies within support scope**.

**IDP usability is proven by completed user tasks, not by how many screens load cleanly.** When every journey has a task contract, postcondition evidence, accessibility coverage, layered tests, and measurable metrics, platform teams catch friction early, reduce mistakes, and improve experiences while keeping resources and permissions safe.
