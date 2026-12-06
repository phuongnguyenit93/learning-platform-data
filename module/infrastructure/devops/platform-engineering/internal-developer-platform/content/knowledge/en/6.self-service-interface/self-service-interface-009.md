# Keeping Interfaces Accessible and Usable Across Skill Levels

## 1. Why Must IDP Interfaces Serve Diverse Ways of Working?

An **Internal Developer Platform (IDP)** exists to reduce friction when creating services, provisioning resources, and deploying applications. However, if only engineers versed in Kubernetes, Terraform, or cloud consoles can use it smoothly, the platform falls short of **self-service**.

Consider one task: "Provision a database for `orders-api` in staging."

- **A newly onboarded developer** knows what a database does, yet does not know internal cloud layouts, cluster names, or quotas.
- **An experienced developer** wants to finish with a few CLI commands or a repository manifest, without clicking through lengthy explanatory screens.
- **An application-focused engineer** understands data and connectivity, without wanting to decide IAM roles, subnets, or backup controllers.
- **An SRE/platform engineer** needs plans, status, diagnostics, and impact assessments to investigate or review.
- **Users relying on keyboards, screen readers, screen magnification, or facing motor/visual impairments** need every essential feature perceivable and operable without depending on a mouse, color cues, or animations.
- **Users running CLIs in CI or over slow connections** need durable feedback, resumable tasks, and machine-readable output.

All share a similar business need, yet differ in **context, domain familiarity, preferred tools, and accessibility requirements**. A well-designed IDP neither forces everyone to learn implementation internals before completing a task nor traps experienced engineers inside sluggish wizards.

In **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, the IDP is an **internal product** enabling developers to create services, request resources, and deploy along *golden paths*, uniting service catalog, templates, self-service APIs, policies, operations, and DX metrics. Accordingly, **accessibility** and **usability** must be built into the entire journey rather than bolted on as late UI polish.

**Principle:** preserve **the same capabilities, rules, and operational truth**, while supporting multiple interaction modes suited to users' skill levels and conditions.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish accessibility, usability, learnability, and operational efficiency in an IDP.
2. Design portals that keep common tasks simple without obstructing proficient users.
3. Apply accessibility principles across forms, catalogs, workflows, plans, and status screens.
4. Design consistent experiences across portal, CLI, API, and Git without forcing every channel to look identical.
5. Establish testing, acceptance criteria, and DX metrics across diverse user groups.
6. Recognize anti-patterns: mouse-only UIs, color-only errors, overly technical docs, unguarded advanced modes, and unrecoverable statuses.

## 2. "Accessible" and "Usable" Are Not Synonymous

These concepts are related yet address distinct barriers.

| Attribute | Evaluation Question | IDP Example |
| --- | --- | --- |
| **Accessibility** | Can users with varied abilities, devices, or assistive tech access all functions? | Selecting a service via keyboard; screen reader announces field errors |
| **Usability** | Can users complete tasks accurately, easily, and with few errors? | Creating a DB with the right profile, understanding impact, without asking platform |
| **Learnability** | Can newcomers grasp how to proceed with reasonable guidance? | Forms ask business needs rather than cloud parameters |
| **Efficiency** | Can frequent users operate quickly with minimal repetition? | CLI/manifests and reusable configurations |
| **Discoverability** | Can users locate features, statuses, and help? | Service catalog shows "Add database" and operational links |
| **Consistency** | Do shared actions keep identical meanings and guardrails? | Profiles and permissions match across portal/API/CLI |
| **Recoverability** | On errors or interruptions, can users fix or resume themselves? | Preserved inputs, operation IDs, recovery paths |

A keyboard-perfect page can still be **unusable** if the form forces a developer to type subnet IDs. Conversely, a concise form with plain labels is still **inaccessible** if Submit works only on mouse click or errors never reach screen readers.

### Do Not Equate Skill Level With Individual Ability

A seasoned backend engineer may be brand new to your organization's platform. An SRE might be using a data capability for the first time. A developer using a screen reader may also be a CLI power user. Therefore:

- Never hide feature access by default based on job title.
- Never treat newcomers needing a wizard as "less skilled."
- Never flood screens with advanced options just because a user holds an admin role.
- Never assume experience eliminates the need for risk summaries and status feedback.
- Never infer accessibility needs from a user's profile or identity.

**Design around task, capability familiarity, and context of use**, never around fixed labels pinned on people.

## 3. Identifying Journey Groups to Support

Before sketching forms, platform teams need to know **who is accomplishing what** and where friction appears.

| Journey | Core Need | Support Required |
| --- | --- | --- |
| First-time service creator | Pick fitting template, grasp outputs and org standards | Guided flow, examples, work-oriented terms |
| Frequent test-env creator | Fast execution, reusable configs | Defaults, clone requests, CLI, clear TTLs |
| Production deployer | Understand permissions, policy, blast radius, review | Previews, impact checklists, PRs and approvals |
| Incident/error investigator | Locate operation, matching logs/traces, runbooks, support | Deep links, error codes, durable status |
| Platform operator | Diagnose and recover across resources | Authorized technical details, audit trails |
| CI automation | Submit and wait for verifiable results | Stable schemas/API/CLI, exit codes, idempotency |
| Assistive-tech user | Full access to every step and status | Semantic labels, keyboard nav, focus, live announcements |
| Slow-network / small-screen user | Zero lost work, concise layout, clear feedback | On-demand loading, resume, responsive/reflow |

These are overlapping **usage contexts**. One person may use the guided portal for an unfamiliar capability and the CLI for familiar ones.

### Research Using Real Tasks

Instead of asking "is the UI easy to use?", observe users performing concrete tasks:

1. Find where to request a database for a service.
2. Pick owner, environment, data class, and suitable profile.
3. Understand which requests auto-apply vs. require review.
4. Inspect impact/cost before confirming.
5. Locate the operation after closing the tab.
6. Resolve a quota or policy error.
7. Move from portal to CLI or Git without losing context.

Measure outcomes, lookup frequency, error counts, and risk comprehension. For accessibility testing, involve real users of relevant assistive technologies; automated scanners **never replace human testing**.

## 4. Architectural Principle: One Capability Contract, Many Interaction Modes

To serve newcomers and experts alike, decouple the **domain model** from **presentation**.

~~~mermaid
flowchart TD
    Intent["Developer intent"] --> Contract["Capability request contract"]
    Portal["Portal guided UI"] --> Contract
    CLI["CLI / scripts"] --> Contract
    Git["Git manifest / PR"] --> Contract
    APIClient["API clients"] --> Contract
    Contract --> Schema["Schema & normalization"]
    Schema --> Policy["Identity, policy, quota, approval"]
    Policy --> Plan["Plan / preview"]
    Plan --> Workflow["Provisioning / deploy"]
    Workflow --> State["Operation + resource status"]
    State --> Portal
    State --> CLI
    State --> Git
    State --> APIClient
~~~

The same "managed relational database" capability can be requested via form, CLI, or Git. Keep unified across all of them:

- **Capability names and input semantics:** `size: standard` means the exact same thing in every channel.
- **Defaults:** owned or published by the backend; UIs never invent divergent defaults.
- **Validation and policy:** backend checks permissions/quotas/guardrails on every channel.
- **Operation states:** request accepted differs from resource `READY`.
- **Error codes and next actions:** format differs, root cause matches.
- **Lifecycle:** editing, decommissioning, backups, TTLs, ownership.
- **Audit:** actor, request, review, and outcome regardless of channel.

**Accessibility does not require putting everything exclusively in the portal**; equally, **never force CLI usage** to complete an essential step of a journey advertised as portal end-to-end.

## 5. Start With Work Language, Not an Infrastructure Parameter Dump

First-time IDP users should not need `subnet ID`, `Terraform workspace`, `security group ID`, or `chart values` just to ask for an application database.

### Comparing Two Forms

| Implementation-Heavy Form | Capability-Oriented Form |
| --- | --- |
| Pick cloud project and VPC ID | Pick service owning the resource |
| Enter instance family and storage class | Pick scale from workload descriptions |
| Pick network policy IDs | Pick services authorized to connect |
| Enter backup cron expression | Pick supported backup retention/recovery target |
| Pick Helm/Terraform module version | Pick supported capability/template version |
| Open cloud dashboard yourself to check status | Receive operation ID and contracted `READY` status |

Capability forms still show **what will be created, permissions, costs, and risks** in preview. Reducing prerequisite trivia must never trade away transparency of impact.

### Better Labeling

**Poor:** "StorageClass," "IRSA Role ARN," "Node Selector."

**Better in guided flows:** "Expected storage capacity," "Authorized consuming services," "Availability requirement."

When specialist details matter, surface technical names inside expandable details or reference docs. The goal is **reducing mental translation**, not deleting useful technical facts.

## 6. Progressive Disclosure: Simple by Default, Deep When Needed

*Progressive disclosure* surfaces essential choices first and reveals deeper controls when the task warrants—never to hide capabilities from a class of users.

A three-tier model:

1. **Guided path:** fields needed for common cases, safe defaults, inline help.
2. **Advanced options:** valid parameters affecting performance, operations, or compatibility, with consequences explained.
3. **Exception path:** needs beyond golden paths, routed through formal assessment/approval rather than an unchecked toggle.

Same database creation task across familiarity levels:

| Familiarity With Capability | Visible Choices | Supporting Mechanisms |
| --- | --- | --- |
| First time | Service, environment, data class, size profile, backup tier | Plain labels, examples, preview |
| Frequent user | Above plus reusable config | Recent values, CLI/manifest export |
| Deep tuning | Supported engine version, recovery targets, workload knobs | Expand Advanced, explicit limits and policies |
| Beyond profiles | Submit specialized workload request | Review backed by load data and business need |

**Never build separate forms with weaker security policies** for experts vs. novices. Policies live on the backend regardless of whether someone expands "Advanced."

### Design Traps

- Hiding **production costs, backup rules, data-loss risks, or permission grants** inside Advanced.
- Using multi-page wizards that force experts to click repeatedly for routine tasks.
- Letting hidden advanced fields still submit stale values that cause surprise side effects.
- Letting "expert mode" bypass quotas or policies.
- Persisting display preferences as **permissions** or assumptions about user competence.

Modes change **presentation only**, never what a user is allowed to request.

## 7. Creating Shortcuts Without Creating Two Separate Systems

Efficiency for proficient users matters just as much as learnability for newcomers. An IDP can offer:

- **Quick actions** in the service catalog: "Deploy staging," "Create preview," "Add database."
- **Recent requests / clone request** after revalidating permissions, policies, and references.
- **Saved templates** or versioned configs containing zero secrets.
- **CLI** accepting reviewable input files usable in CI.
- **API** for automation and internal tooling.
- **GitOps PRs** for declarative changes needing code review and audit trails.
- **Keyboard shortcuts** that are discoverable and avoid colliding with assistive tech.
- **Copy equivalent command/manifest** from the form to reuse identical intent.

For high-impact actions, quick actions still require matching previews/approvals. "Fewer clicks" never means "skipping risk checks."

### Shared Manifest Example

~~~yaml
# Illustrative capability contract, not a specific product's schema
apiVersion: idp.example.internal/v1
kind: CapabilityRequest
metadata:
  name: orders-db
spec:
  capability: managed-relational-database
  capabilityVersion: v1
  serviceRef: team-commerce/orders-api
  environment: staging
  intent:
    workload: transactional
    dataClass: internal
    size: standard
  lifecycle:
    purpose: persistent
~~~

The portal generates an equivalent payload, the CLI consumes this file, and Git stores it for review. Values like `standard` or `internal` must keep stable definitions in the catalog across every channel.

## 8. Accessibility Framework: Design From Day One, Not Post-Launch Scans

For web interfaces, **WCAG** is the key reference framework for perceivability, operability, understandability, and assistive-technology compatibility. IDP teams should adopt clear targets—such as **WCAG 2.2 Level AA** where aligned with organizational requirements—and verify acceptance per journey rather than declaring compliance after one scanner run.

The four principles summarized:

| Principle | IDP Question | Example |
| --- | --- | --- |
| **Perceivable** | Are status, errors, permissions, and costs conveyed through multiple cues? | Never only green/red dots; always text labels |
| **Operable** | Can every step run via keyboard or assistive tools? | Picking templates, modals, submit, inspecting timelines |
| **Understandable** | Are layout, labels, guidance, and errors clear and predictable? | "Awaiting approval" separated from "Failed" |
| **Robust** | Do components use standard semantics across browsers and assistive tech? | Native buttons, `<label>`-bound inputs, proper ARIA states |

These matter across **catalog discovery, forms, plans, approvals, operation status, dashboards, and support**. If a form is accessible yet the confirmation modal or error page blocks keyboard users, the journey fails.

### Test by End-to-End Task, Not Individual Screens

For the database creation journey, confirm users can:
- Select service and environment without a mouse.
- Read/hear labels and descriptions for quotas, profiles, and data classes.
- Receive invalid-field announcements and locate exact fixes.
- Understand permission, cost, and risk previews.
- Confirm submission and receive the operation ID.
- Track asynchronous state updates.
- Open contextual docs/logs/support when needed.

A high accessibility score on the portal homepage proves nothing about whether those tasks work.

## 9. Semantic HTML and Input Labels Are the Foundation

Browsers and screen readers infer **roles and relationships** from semantic HTML. Prefer native buttons, inputs, selects, labels, tables, and headings before building custom `<div>` click handlers in JavaScript.

Example numeric field with label, hint, and error:

~~~html
<div class="field">
  <label for="storage-size">Expected storage (GiB)</label>
  <p id="storage-hint">
    Choose between 1 and 100 GiB per staging profile limits.
  </p>

  <input
    id="storage-size"
    name="storageGiB"
    type="number"
    min="1"
    max="100"
    step="1"
    required
    aria-describedby="storage-hint storage-error"
    aria-invalid="true"
    value="-5"
  />

  <p id="storage-error">
    Storage must be between 1 and 100 GiB.
  </p>
</div>
~~~

This HTML illustrates **an error state**. When valid, update `aria-invalid` and error references cleanly instead of leaving stale error flags. Displayed bounds, rules, and hints must originate from the capability schema or backend contract.

### Pitfalls to Avoid

- Using `placeholder` instead of `<label>`: placeholders vanish while typing and fail contrast checks.
- Icon-only inputs without accessible names.
- Fake buttons built with `<div onclick>` lacking keyboard semantics.
- Marking every container `role="alert"`, causing screen readers to interrupt on every keystroke.
- Dynamically shifting fields/positions without notifying dependent inputs.
- Hiding errors inside mouse-hover tooltips.

For custom comboboxes/service pickers, implement full **keyboard interaction, focus, labels, expanded state, and option semantics**; a native `<select>` carries far lower risk when sufficient.

## 10. Keyboard Navigation and Focus Management

Every journey must be completable without a mouse. Basic test: **unplug the mouse and complete the task using only Tab, Shift+Tab, Enter, Space, arrow keys where appropriate, and Escape for dismissible widgets**.

### Scenarios to Verify

| Component | Expected Behavior |
| --- | --- |
| Service catalog cards | Real links or buttons with visible focus |
| Search/filter | Focus remains predictable; result updates announced |
| Template/profile selection | Keyboard-selectable matching control semantics |
| Guided wizard | "Next," "Back," errors, and progress easy to locate |
| Preview modal | Focus enters cleanly, trapped inside while open; closing restores prior focus |
| Form with errors | Error summary links to fields without losing focus |
| Tabs/accordions | Standard keyboard behavior, announces expanded/collapsed state |
| Timeline | Reachable milestones without hover dependencies |
| Docs/log/support links | Descriptive link text and keyboard navigation |
| Post-submit banner | Announces status and links to operation ID |

**Visible focus indicators** are critical across dense menus, drawers, tooltips, and cards. Never suppress focus outlines in CSS without providing a clear, high-contrast replacement.

### Focus After Async Actions

When the user clicks Submit:

- Never jump focus into a spinner on every background poll.
- On submission acceptance, move focus sensibly to the confirmation/status heading announcing the operation ID.
- On validation errors, move focus to the error summary or first failing field consistently.
- When opening a risk-confirmation dialog, manage focus on open and close.
- When an operation transitions `RUNNING` → `VERIFYING`, announce politely without breaking reading position.
- When failures need action, ensure remediation text and recovery links are easily reachable.

Controls should maintain consistent purpose and behavior across repeated interactions.

## 11. Status and Error Announcements Assistive Tech Can Perceive

IDPs produce many dynamic updates: quota checks, approval waits, provisioning, rollouts, timeouts, successes, and failures. Screen reader users must hear key transitions **without getting bombarded by constant chatter**.

### Which Events Should Be Announced?

| Event | Suggested Announcement Strategy |
| --- | --- |
| Clicking submit, sending | "Submitting request" near button or status region |
| Field validation fails on submit | Clear error summary and label-bound field errors |
| Plan calculated | Preview ready status; sensible focus/navigation |
| Request accepted | "Request accepted, operation ID...", never claim `READY` |
| Routine provisioning steps | Update status region sparingly |
| Operation blocked/failed | Prominent, persistent notice with remediation links |
| Resource reaches `READY` | Usable announcement with resource link/guide |
| Status connection lost | "Unable to verify latest status," keeping timestamp |

Use `aria-live="polite"` for low-urgency progress updates; reserve `role="alert"` for urgent failures without overusing it. Verify exact behavior against your target screen readers and browsers.

### Status Region Example

~~~html
<section aria-labelledby="operation-title">
  <h2 id="operation-title">Provision database for orders-api</h2>
  <p>Operation ID: <code>op-2042</code></p>

  <div role="status" aria-live="polite">
    Configuring connection permissions. Resource is not ready yet.
  </div>

  <a href="/operations/op-2042">View full progress</a>
</section>
~~~

This snippet is a **static example**; live apps must update the DOM cleanly and avoid having `role="status"` re-read the entire 20-line timeline on every event. When events arrive rapidly, announce major milestones or batched updates.

## 12. Avoid Encoding Status Solely via Color, Shape, or Animation

Portals commonly color-code success/warning/error. Relying solely on green/red dots or unlabeled charts fails color-blind users, low-contrast environments, and monochrome displays.

**Always combine multiple signals:**

- Text labels: `READY`, `WAITING_APPROVAL`, `FAILED`; brief explanation.
- Meaningful icons paired with accessible labels when helpful.
- Consistent severity colors as reinforcement, never the lone signal.
- Timestamps, sources, and next actions.
- Data tables or concise metric summaries alongside charts where appropriate.

Good example:

> **Awaiting production approval.** Request recorded; no deployment changes applied yet. Open PR #42 to view reviewers.

Poor example:

> 🔴

### Contrast, Sizing, and Reflow

- Meet text and interactive-control contrast targets set by your team's accessibility standard.
- Keep keyboard focus indicators clearly visible.
- Ensure content reflows cleanly at high zoom or enlarged text sizes without clipping critical actions.
- Give primary buttons ample click/tap targets with adequate spacing.
- Avoid layouts forcing entire pages to scroll horizontally for plan tables; constrain wide tables locally with clear headers and readable alternatives.
- Test both light and dark themes if supported; never assume one theme guarantees contrast automatically.

**Never judge accessibility by aesthetic taste**—test against clear criteria across focus, hover, disabled, error, and selected states.

## 13. Responsive Layouts and Non-Ideal Conditions

Developers open portals on small laptops, split-screen alongside an IDE, over slow VPNs, or under high display zoom. "Responsive" is not just about mobile phones.

### Essentials to Preserve in Narrow Viewports

- Clear service name, environment, and action.
- Field labels and help text without truncation losing meaning.
- Accessible Submit/Back buttons and error banners.
- Visible permission, cost, and impact previews.
- Visible operation ID, status, and deep links.
- Usable resource/diff tables without awkward two-axis page scrolling.

### Over Slow or Unstable Networks

- Clear loading/submitting states so buttons never look broken.
- Never turn network timeouts into claims that the request failed to arrive.
- Attach idempotency keys to creation operations to stop duplicates.
- Retain form inputs on validation/submit failures and provide backend operation lookup.
- Show last-updated timestamps if the status API becomes unreachable.
- Preserve return paths to exact services/operations across reloads or re-authentication.

Accessibility and resilience converge here: **lost context or vague feedback blocks every user**, regardless of technical skill.

## 14. Clear, Predictable Language Without Jargon Barriers

Serving multiple skill levels does not mean erasing technical terms—it means **introducing terminology at the exact level needed**.

### Content Writing Rules

1. Lead with the user's desired action or outcome.
2. Name exact objects and environments; avoid vague "it" or "this."
3. Briefly explain unfamiliar terms or link to definitions.
4. Use one consistent term per concept across all screens.
5. Include **stable error codes** for engineers while keeping human messages plain.
6. Separate "Accepted," "In progress," "Awaiting approval," and "Ready."
7. Document key abbreviations like RBAC, TTL, SLO, RPO, RTO.
8. Never say "You misconfigured X" when the cause is a platform limit or policy change.
9. State the **fix path** in every warning: adjust size, check policy, retry, request access.
10. Match CTA button labels to immediate results: "Create PR" differs from "Apply to production."

### Examples

**Avoid:** "Invalid TTL for ephemeral workload class."

**Prefer:** "Preview environments using this profile may run for up to 24 hours. Pick a shorter duration or switch to a supported profile. Error code: `TTL_POLICY_LIMIT`."

**Avoid:** "Provision succeeded."

**Prefer:** "Database provisioning request accepted. Creating resources; app cannot connect yet. Operation ID: `op-2042`."

Surface deep technical details inside expandable panels when helpful, without forcing every developer to read stack traces just to find next steps.

## 15. Contextual Help Instead of Requiring Upfront Platform Mastery

Newcomers rarely stall because docs do not exist—they stall because they cannot tell **which doc answers the current decision**.

| Touchpoint | Appropriate Help |
| --- | --- |
| Pick capability | When to choose database, cache, queue, or object storage |
| Pick template | Purpose, outputs, real service examples, limits |
| Pick profile | Reference demand ranges, estimated cost, scaling path |
| Data classification | Internal examples and links to data-handling policies |
| Pick environment | Permissions, quotas, approvals, dev vs. production rules |
| Validation error | Reason, field, valid values, remediation |
| Awaiting approval | Pending group/person, PR link |
| Provisioning `FAILED` | Failed step, contextual runbook and logs |
| `READY` | Connection quickstart, dashboard, secret reference |
| Decommission | Backup/retention, impact scope, cleanup status |

Never put a generic "Docs" button pointing to the root homepage everywhere. Label links specifically: **"Connect PostgreSQL from a service,"** **"Staging quota limits,"** or **"Fix binding errors."**

### Documentation Serving Multiple Depths

- **Quickstart:** one common task from start to usable outcome.
- **How-to:** targeted procedures like raising quota, canary deploys, fixing bindings.
- **Concept:** explains capabilities, profiles, and guardrails.
- **Reference:** schemas, CLI/API specs, enums, error codes.
- **Runbook:** state- and permission-scoped diagnosis/recovery.
- **Design rationale:** why the platform enforces a constraint or golden path.

Give docs owners, versions, and durable URLs. Help links must match the active template/policy version rather than silently pointing to a different version.

## 16. When to Use a Wizard, a Single Page, or the CLI?

No single pattern fits every task. Decide based on **complexity and frequency**.

| Need | Suitable Pattern | Key Considerations |
| --- | --- | --- |
| Creating a service for the first time, many concepts | Outcome-oriented guided wizard | Allow Back, keep inputs, label steps, never hide risks |
| Resizing resources within a familiar profile | Short form + preview | Do not force extra walkthrough steps |
| Provisioning many similar environments | Reusable templates/configs | Revalidate environment, permissions, and quotas |
| CI automation | API/CLI/manifests | Machine-readable output, idempotency, async status |
| Risky production rollout | Clear PR/plan/review | Never skip safety checks for experienced users |
| Error investigation | Timeline + contextual logs/runbook | Deep links, permissions, correlation ID |

### Define "Short" by Necessary Decisions

A five-step wizard earns its keep only when each step clarifies a distinct decision. If screens contain a single "Next" button or repeat unchanged details, the UI slows users down without adding safety.

Conversely, cramming 40 technical fields onto one page does not make it "expert-friendly"—experts still hunt values and risk typos. Well-designed **profiles** or validated manifests serve them far better.

## 17. Presenting High-Impact Choices Clearly

Proficient engineers still need risk visibility. Choices like **exposing a public endpoint**, **deleting a database**, **granting IAM permissions**, **altering networking**, or **raising production costs** must be explained prior to confirmation.

### Preview Should Display

- **Actor / effective permissions:** who requests, target scope, whether approval applies.
- **Expected outcome:** what is created/modified/deleted, before vs. after.
- **Cost:** baseline, delta, period, assumptions, and exclusions.
- **Blast radius:** production impact, downstream services, data, potential downtime.
- **Policies:** clear pass/warn/block/review decisions.
- **Uncertainties:** volatile capacity, variable pricing, unmapped dependencies.
- **Next action:** Apply, create PR, request access, or revise request.

All preview elements must be **accessible**: text labels, logical reading order, proper table markup, and never warning icons alone.

### Risk-Proportional Confirmation

A TTL preview env can confirm directly after preview. Deleting a production database may require review and typing the exact resource ID. Yet an **"I understand" checkbox** never replaces guardrails, backups/retention, or authorization.

## 18. Errors, Validation, and Recovery Must Work Across All Skill Levels

UX breaks down when errors appear only at page bottom, vanish in seconds, or dump raw exceptions with no fix path.

### Error Mapping by Timing

| Timing | Check / Error Type | Expected Feedback |
| --- | --- | --- |
| While typing | Format, data type, static limits | Hints and inline field errors when appropriate |
| On field blur | Duplicate name, service ref, completed value | Clear notice without stealing focus |
| Clicking Next/Preview | Cross-field, policy, quota | Error summary, field links, remediation |
| Submit | Revalidation, permissions, stale plan, idempotency | Preserve inputs, state whether request was accepted |
| Approval | Pending/denied review | Status, reviewer, adjustment path |
| Provision | Provider/dependency error, partial failure | Operation ID, failed step, retry/cleanup |
| Runtime | Resource `DEGRADED`/`UNAVAILABLE` | Health, logs, runbook, support |

### Structured Error Message Example

~~~json
{
  "code": "QUOTA_EXCEEDED",
  "message": "Requested storage exceeds remaining team quota.",
  "target": {
    "step": "capacity",
    "field": "spec.intent.storageGiB"
  },
  "context": {
    "requestedGiB": 20,
    "availableGiB": 10,
    "environment": "staging"
  },
  "severity": "error",
  "blocking": true,
  "nextActions": [
    {"id": "reduce-size", "label": "Reduce storage"},
    {"id": "request-quota", "label": "Request quota increase"}
  ],
  "requestId": "req-2042"
}
~~~

This is an **illustrative schema**. The portal shows inline field errors and manages focus; the CLI prints code/path and exits non-zero; the API returns JSON; Git attaches annotations to manifest lines. **Error semantics must stay identical** across differently formatted channels.

### Do Not Error Before Users Finish Typing

If service names need at least 3 characters and the user just typed `o`, do not flash an intrusive "Too short" alert immediately. Show the rule upfront, then validate on blur or Next. For async checks (name availability), guard against stale responses overwriting newer values.

## 19. The Portal Is an Interaction Channel, Not a "Beginner-Only" Tier

Some organizations treat the portal as "easy mode" and CLI/Git as "real mode." That creates two problems:

- Permissions, defaults, and guardrails get enforced properly in only one channel.
- Users relying on the portal for accessibility get blocked from complex tasks they legitimately need.

A sound model:

- Portal expresses **intent** and outcomes with full preview/policy support.
- CLI and API consume the **exact same capability request contract**.
- Git holds reviewed desired state for declarative workflows.
- Valid advanced tasks are accessible from the portal or clearly documented channels.
- If a capability is Git-only, the catalog discloses that upfront and offers smooth PR creation/links.
- Users can start in the portal and export a manifest to Git without altering size, owner, or environment semantics.

Consistency lives in the **domain and operational contract**, not in forcing CLIs to mimic wizards or portals to print raw JSON.

## 20. The CLI Also Needs Accessibility and Learnability

CLIs are often assumed to be expert-only, yet still require thoughtful ergonomics without assuming terminal widths or color vision.

### CLI Principles

1. Clear verb/noun names and `--help` with runnable examples.
2. Concise default text; errors include `code`, cause, and fix.
3. Never rely on ANSI color to distinguish success/failure; provide text and exit codes.
4. Stable `--output json` mode for automation.
5. Non-interactive mode for CI requiring zero interactive prompts.
6. Never mix diagnostic logs into stdout JSON output.
7. Commands to look up operation IDs, history, and async status.
8. Avoid infinite progress spinners in CI logs; show state and clear timeouts.
9. Support filtering/verbosity for large outputs without leaking secrets.
10. Equivalent portal commands share identical contracts and policies.

~~~bash
# Illustrative syntax, not an existing CLI
idp capabilities list
idp capabilities describe managed-relational-database
idp resources plan --file db-request.yaml
idp resources request --file db-request.yaml --output json
idp operations get op-2042 --output json
idp operations wait op-2042 --until succeeded --timeout 15m
~~~

### When Submit Returns 202 Accepted

`request` may exit `0` upon successful submission while the resource is **not yet `READY`**. The CLI must clarify:

~~~text
Request accepted.
Operation: op-2042
State: QUEUED
Resource ready: no

Check:
  idp operations get op-2042
~~~

Never let scripts interpret exit code `0` on **submission** as database usability. `wait` commands and completion states need separately documented semantics.

## 21. Git/PR Must Make Errors and Reviews Clear for Both Newcomers and Experts

GitOps provides strong reviews and audits, yet a bare red ❌ check without context stalls newcomers. PR checks should supply:

- Exact file, field, line, or manifest path.
- Error code and reason in work-oriented language.
- Remediation and policy limits.
- Plan: `CREATE`/`UPDATE`/`REPLACE`/`DELETE`, quotas, and cost when available.
- Required reviewers/approvals if needed.
- Post-merge links to reconcile/rollout/health by revision.
- Template-version-matched guides/runbooks.

Example:

~~~text
Policy check: BLOCKED
File: environments/production/database.yaml
Field: spec.backupRetentionDays
Code: BACKUP_RETENTION_REQUIRED

Production databases require backup retention per active policy.
Select a compliant backup profile or follow the exception process.

Documentation: /docs/policies/database-backup
Change request: op-3401
~~~

Never force first-time GitOps users to become YAML experts just to learn why a policy blocked them. For automation, keep error codes and paths machine-stable.

## 22. Consistency in Navigation, Identifiers, and Actions

An IDP connects service catalogs, template galleries, cloud/resource registries, CI/CD, observability, and docs. Users should not have to guess what each tool calls the same entity.

### Conventions to Unify

| Element | Good Practice |
| --- | --- |
| Service name | Stable canonical ID; friendly display name never replaces ID |
| Environments | `dev`/`staging`/`production` carry identical meaning across channels |
| Operation states | `RECEIVED`, `RUNNING`, `WAITING_APPROVAL`, `READY` matched to object type |
| Action buttons | "Create PR" differs from "Apply"; "Cancel" differs from "Rollback" |
| Errors | Stable domain codes and actionable fixes |
| Deep links | Navigate from service to operation/resource/PR/logs and back |
| Units | GiB vs. GB, TTL durations, currencies, billing periods explicit |
| Guides | Versioned, owned, mapped to capabilities |
| Auth | Effective identity and permission scopes checked on backend |
| Async states | Timestamps, sources, and refresh support for stale data |

An IDP **design system** should encompass **component accessibility** and **content/domain vocabulary conventions**, not merely color palettes and buttons.

## 23. Reusable UI Components to Build Once

Platform teams can standardize a shared component kit to reduce drift and testing overhead.

| Component | Responsibility | Accessibility Points to Verify |
| --- | --- | --- |
| Service picker | Search and pick permitted services | Labels, search announcements, keyboard nav, empty states |
| Capability cards | Choose tasks and inspect limits | Heading/link semantics, focus, value labels |
| Profile selector | Pick tiers by need | Labels, descriptions, selected state, comparisons |
| Field group | Step-by-step data entry | Error summary, required markers, help text |
| Policy decision | Explain permissions/approvals | Color-independent cues, action links |
| Cost/impact preview | Pre-confirmation forecast | Accessible table headers, units, unknown notices |
| Operation timeline | Track and recover progress | Logical reading order, live status updates, deep links |
| Contextual help | In-flow task guidance | Descriptive link text, focus, permissions |
| Confirmation dialog | Confirm high-risk changes | Focus trapping/return, explicit consequences, accurate buttons |
| Notifications | Surface new events | Polite live regions; never ephemeral toast-only critical errors |
| Log/trace links | Context-scoped investigation | Clear labels, `403` fallbacks, zero tokens in URLs |

Using an accessible component library does not guarantee accessible compositions. Always test **composed flows**—especially drawers inside modals, comboboxes inside wizards, or timelines updating while a screen reader reads.

## 24. Designing Choices, Defaults, and Permissions Across Skill Levels

Safe defaults help newcomers and experts alike, provided they are **sourced and explained**.

| Decision | Illustrative Default | Presentation |
| --- | --- | --- |
| Database network | Private | States only authorized services may connect |
| Encryption | Mandatory per guardrail | Omit disable toggle if policy forbids disabling |
| Environment | From service context | Editable within permitted environments |
| Size profile | Standard or recommended tier | Shows load guidance, price, quota, and upgrade path |
| Backup retention | Per data class/environment | Visible in preview; editable within policy bounds |
| Preview TTL | 24 hours per example policy | Shows exact expiry and cleanup mechanism |
| Logging/metrics | Enabled per ops standard | Provides dashboard/log links once `READY` |

Values above are illustrative; live IDPs must reflect current catalog/policy rules. **Never guess sensitive data classifications**; when answers affect security or compliance, require user confirmation.

### Advanced Must Never Become a "Guardrail Bypass"

Options expanding resources, opening network exposure, or disabling guardrails must never appear solely because someone picked "expert mode." Policies decide what is allowed and when approvals apply, regardless of UI tab placement.

## 25. Progress Status and History Must Stay Clear and Resumable

New users often mistake "Submit success" for "resource ready." Experienced engineers write buggy scripts when HTTP `202` gets over-interpreted.

### Three Milestones Always Separated

1. **Accepted:** request has ID and status; resource not guaranteed yet.
2. **In progress:** validating, awaiting approval, queued, provisioning, verifying.
3. **Ready:** capability met usability criteria.

~~~mermaid
stateDiagram-v2
    [*] --> RECEIVED
    RECEIVED --> VALIDATING
    VALIDATING --> WAITING_APPROVAL: review required
    VALIDATING --> QUEUED: accepted
    WAITING_APPROVAL --> QUEUED: approved
    WAITING_APPROVAL --> REJECTED: denied
    QUEUED --> RUNNING
    RUNNING --> VERIFYING
    VERIFYING --> SUCCEEDED: completion contract passed
    RUNNING --> FAILED: unrecoverable failure
    VERIFYING --> FAILED: readiness failure
    SUCCEEDED --> [*]
    FAILED --> [*]
    REJECTED --> [*]
~~~

`SUCCEEDED` on an operation means only that **the operation type's completion contract passed**. If the operation only opens a PR, `SUCCEEDED` does not mean the application deployed. Resource readiness and deployment health are distinct statuses.

### Timeline Accessibility Principles

- Provide headings, text-labeled milestones, and logical reading order.
- Highlight current stage, completed steps, and what is waiting.
- Announce major status shifts politely without re-reading 50 past events.
- Show timestamps and data freshness.
- Include operation ID and return links from service catalog/My Requests.
- Preserve history across closed tabs and device switches.
- On partial failures, list created resources and retry/cleanup paths.
- On disconnects, report "unable to verify status" instead of guessing pass/fail.

## 26. Designing for Failures and Recovery

Usability is tested when things go wrong, not only on happy paths. Users must resolve common failures themselves.

### Scenario: Quota Shifted After Preview

A developer previews 20 GiB storage; by submit time only 10 GiB remains. Good behavior:

1. Backend rejects/requires replanning per policy; never silently shrink the profile.
2. Portal retains inputs and explains the new quota limit.
3. Error appears beside storage or the Capacity group.
4. Offers direct paths to reduce storage or request a quota increase.
5. Error carries a stable code across CLI/API/PR checks.
6. Focus/summary guides keyboard users straight to the fix.
7. Prior failed attempts never masquerade as accepted operations.

### Scenario: Disconnect After Clicking Create

If the response dropped while the backend recorded the request, use `Idempotency-Key` or submission ID lookup. **Never** display "Request not sent" unless verified. Retry buttons must carry the same intent and deduplication guarantees.

### Scenario: Resource Created Yet Binding Failed

State "Database was created, yet connection permissions could not be granted" and display the failed step, runbook, support, or authorized step retry. **Never** encourage creating a second database right away.

Recovery actions require separate backend permissions: viewing errors, retrying a step, cancelling, and rolling back are distinct authorizations.

## 27. Localization, Terminology, and International Accessibility

Engineering teams may work across multiple languages. Interfaces must separate **display language** from **machine-readable identifiers**.

- Labels, help text, and human error messages can be localized.
- `errorCode`, capability IDs, schema paths, and operation states stay fixed.
- Leave layout room so longer translated labels/buttons never clip or truncate.
- Format units, currencies, separators, and dates clearly and consistently.
- Store ISO timestamps underneath and render local time zones in UIs.
- Never translate canonical service/commit/resource IDs.
- Maintain a glossary for consistent terminology.
- Avoid confusing idioms or mixing languages arbitrarily in error messages.

Accessibility and localization intersect: longer labels, zoom levels, and screen readers require flexible layouts. An accurate translation still fails if fixed-width containers clip CTAs when zoomed.

## 28. Research and Testing Across User Groups

Technical checklists are necessary yet insufficient. Evaluate **real journeys** with people across varied familiarity levels and setups.

### Suggested Test Task Suite

| Task | What Newcomers Must Achieve | What Proficient Users Need Fast | Accessibility Requirements |
| --- | --- | --- | --- |
| Create service from template | Understand outputs, pick right template | Reuse configs or commands | Catalog and forms work via keyboard/screen reader |
| Add staging database | Pick explained profile | Submit via API/CLI/manifest | Labels, errors, and preview readable |
| Handle quota error | Grasp limits and request increase | Inspect error code and CLI command | Clear error summary and focus |
| Submit production change | Grasp policy, impact, approval | Rich PR/plan diff | Preview and confirmation color-independent |
| Track provisioning | Separate "accepted" from `READY` | Automate `wait`/status | Semantic timeline with restrained announcements |
| Troubleshoot failed deploy | Open exact logs/runbook | Correlation ID and trace link | Labeled links without hover dependence |
| Resume after interruption | Find via My Requests | Query operation ID via CLI | State survives page reload |

During tests, record more than pass/fail—log **stumbles, unanswered questions, misclicks, unintended side effects, and how users seek help**.

### Automated and Manual Testing

**Automated tools** catch missing HTML semantics, missing labels, contrast bugs, basic ARIA errors, and regressions. **Manual testing** is mandatory for keyboard tab order, focus management, screen reader announcements, zoom/reflow, dialogs/comboboxes, async state updates, and prose clarity.

Never equate **"0 scanner errors" with full accessibility**. Equally, usability tests never replace backend policy/authorization testing.

## 29. Technical Acceptance Matrix

| Scenario | Expected Outcome |
| --- | --- |
| Keyboard-only from catalog to submit | Complete every selection, preview, and submit without mouse |
| Service picker uses custom combobox | Valid labels, listbox, focus, arrow keys, and option semantics |
| Form with multiple errors | Summary links to fields; keeps valid inputs intact |
| Incomplete name entry | Avoids intrusive warnings mid-typing |
| Backend validation failure | Shows field/code and fix; screen reader receives clear notice |
| Production confirmation modal | Focus trapped/restored, warnings readable, clean cancel/back |
| Zoom / enlarged fonts | Preserves quota/cost/impact details and action buttons |
| Color-blind / monochrome view | Every status has text labels and clear actions |
| Resource request accepted | UI says accepted + operation ID, never `READY` |
| Operation changes state | Key announcements never steal focus |
| Status API temporarily down | Shows last snapshot + timestamp + "unable to verify" notice |
| User closes tab and returns | Finds exact operation via service or My Requests |
| Same intent in portal and CLI | Identical policies, defaults, validation, and capability meaning |
| CLI in non-color terminal | Error codes, statuses, and fixes stay legible |
| CLI in CI | Zero interactive prompts; valid JSON output |
| PR policy check fails | Shows file/field/code and remediation link |
| Permissions revoked | Backend blocks all channels even if stale UI button clicked |
| Partial provisioning failure | Shows failed step, existing resource, safe recovery |
| Contextual support | Pre-fills service, environment, error, operation ID; zero secrets |
| Unauthorized log link | Explains restriction + fallback without leaking info |
| Template version changes | Docs/help/manifest mappings match or warn clearly |
| Newcomer completes use case | Never forced to learn unnecessary provider trivia |
| Expert repeats use case | Fast path available without bypassing guardrails |

### Given–When–Then Criteria

**Given** a keyboard-only developer, **when** browsing the catalog and provisioning a staging database, **then** every step, preview, and submission succeeds with visible focus and clear text labels.

**Given** a user picks `production` without permission, **when** reaching preview, **then** UI explains restrictions and access path; **when** sending the same request via API, **then** backend denies under the same policy.

**Given** a form has two invalid fields, **when** clicking Next, **then** an error summary links directly to those two fields while preserving valid inputs.

**Given** an accepted operation is still provisioning, **when** checking status, **then** both portal and CLI state the resource is not `READY` rather than treating HTTP `202` as completion.

**Given** a screen reader user is reading history, **when** a new event arrives, **then** major updates announce politely without stealing focus or re-reading the whole page.

**Given** a user exports a manifest from the portal into Git, **when** CI validates the same input, **then** validation, policies, and defaults match identically with no guardrail bypass.

**Given** a resource exists yet workflow failed partially, **when** triggering remediation, **then** no duplicate resource is created and only authorized actions appear.

## 30. Measuring Experience Across Skill Levels Without Misleading Metrics

Do not track only "click count" or "help opens." A newcomer reading docs before provisioning the right resource **is a good outcome**; an expert finishing fast while triggering unintended risk **is not**.

| Metric | Suggested Definition | Insight Gained |
| --- | --- | --- |
| **Task completion rate** | Completion ratio per task and capability | Are users reaching real outcomes? |
| **Time to first successful use** | Start to `READY` on first try | Are golden paths learnable and usable? |
| **Time to repeat task** | Duration on subsequent familiar runs | Do expert flows have needless friction? |
| **Validation retry rate** | Fixes needed per field/step | Are forms, schemas, and defaults clear? |
| **Support-needed rate** | Share needing human help, by error type | Missing docs or missing permissions? |
| **Self-recovery rate** | Ratio of fixable errors resolved independently | Is feedback actionable? |
| **Accessibility blockers** | Keyboard/assistive-tech blockers per journey | Where are users locked out? |
| **Help discoverability** | Do users find matching docs when needed? | Are contextual links effective? |
| **Cross-channel continuation** | Completion across portal/CLI/Git switches | Is the contract consistent? |
| **Unexpected high-risk actions** | Unintended impactful actions caught | Are previews clear enough? |
| **Developer satisfaction** | Post-task surveys paired with interviews | Do users trust and understand the UI? |

### Measure Without Labeling Individuals

- Segment by **capability, journey, capability familiarity, channel, and error type**—never score individual engineers' skill levels.
- Measure **time to `READY`**, not just time to Submit.
- Never treat long doc reading as incompetence; users may be diligently assessing risk.
- Never require users to disclose disabilities; recruit voluntary testers and analyze aggregate telemetry.
- Exclude tokens, secrets, and sensitive personal payloads from analytics.
- Combine automated telemetry with qualitative accessibility evaluations.
- Compare novice/expert workflows on equivalent tasks rather than skewed samples.

### Illustrative Event

~~~json
{
  "event": "idp.capability.task.completed",
  "capability": "managed-relational-database",
  "environment": "staging",
  "channel": "portal",
  "taskOutcome": "READY",
  "operationId": "op-2042",
  "usedGuidedFlow": true,
  "validationRetries": 1,
  "usedContextualHelp": true,
  "elapsedSeconds": 480
}
~~~

This event is an **illustrative model**. Never draw causal conclusions from a single event; pair funnels with error logs, interviews, and operational data. Derive `READY` from the completion contract, not Submit clicks.

## 31. Practical Case: Redesigning a Preview Environment Screen

**Context:** an IDP has a pull-request preview environment form currently asking for:

~~~text
Kubernetes cluster:
Kubernetes namespace:
Node selector:
Helm release name:
Ingress controller:
Service account name:
Registry secret:
CPU request:
Memory limit:
Cron cleanup expression:
~~~

The developer simply wants **an environment running `orders-api` PR #184 for 24 hours**, shareable with reviewers and auto-deleted on expiry.

### 31.1. Outcome-Oriented Form Design

| Displayed Field | Illustrative Value | Why Asked |
| --- | --- | --- |
| Service | `team-commerce/orders-api` | Determines owner, permissions, template |
| Deployment source | PR #184 or commit | Identifies image/revision |
| Purpose | UI review / integration testing | Picks suitable profile/dependencies |
| Scale | Small / Standard | Estimates resources and quota |
| Duration | 4 / 24 / 72 hours per policy | Lifecycle and cost control |
| Access | Team / invited users | Protects endpoint |
| Test data | Synthetic or policy-compliant sanitized | Prevents copying production data casually |

The backend resolves cluster, namespace, service account, network rules, cleanup cron, and GitOps templates from profile and policy. Previews display resources, access rights, TTL cost estimates, and key limits.

### 31.2. Experience Across User Groups

**Newcomers:** guided form explaining "Previews are temporary environments auto-deleted at TTL expiry," sizing examples, and expected deliverables.

**Returning users:** pick recent service/PR, keep 24h default, preview and submit quickly.

**Experts:** submit identical requests via manifest/CLI, track `operationId`, and automate `wait` until `READY`.

**Keyboard/screen-reader users:** labeled inputs and states; semantic preview/approval and timeline; zero drag-and-drop or hover requirements.

**Slow-VPN users:** idempotent submissions; lost responses remain recoverable in Service Activity without creating a second environment.

### 31.3. Error Feedback

Example `IMAGE_PULL_FAILED` on rollout:

> Preview environment is not ready because the image for the selected revision could not be pulled. The namespace was created and is awaiting resolution. View failed step, registry access guide, or request support with the operation ID.

Recovery paths anchor on existing resources rather than advising full form resubmission before reconciliation.

### 31.4. Handover at READY

The result page surfaces preview URL, commit/PR, health, TTL expiration time, owner, logs/dashboard, and early teardown. Never show the URL as usable simply because an Ingress object exists.

## 32. Common Anti-Patterns and Better Replacements

| Anti-Pattern | Why Harmful | Replacement |
| --- | --- | --- |
| **"Easy mode" has weaker permissions than "Expert mode"** | Inconsistent security policies | Shared backend contract/policy; presentation varies only |
| **Form mirrors raw Terraform variables** | Forces developers to learn internals | Ask intent and constraints; resolve profiles on backend |
| **Everything forced into long multi-step wizards** | Adds clicks to routine tasks | Short paths, defaults, saved requests, CLI |
| **Cost/impact hidden inside Advanced** | Uninformed decisions | Prominent preview of key impacts |
| **Color-only errors** | Inaccessible and ambiguous | Text, labeled icons, explicit field targets |
| **Unlabeled inputs** | Unusable with screen readers | Semantic `<label>`s and hints |
| **Custom dropdowns unusable by keyboard** | Locks out entire user groups | Native controls or full ARIA keyboard patterns |
| **Toast "Success" on API `202`** | Confuses accepted with `READY` | Operation ID, timeline, readiness tracking |
| **Page reload loses progress** | Causes resubmits and duplicates | Persistent operation state + deep links |
| **Color-only CLI output** | Breaks automation and assistive tools | Exit codes, no-color mode, JSON output |
| **Opaque red PR checks** | Forces digging through CI logs | Pin file/field/error code/remediation |
| **"Docs" links only to homepage** | Strands users mid-task | Contextual runbooks/links by error/step |
| **"Zero scanner bugs = accessible"** | Misses focus, flows, assistive tech | Manual testing plus real user validation |
| **Testing only with platform engineers** | Unrepresentative of actual users | Test across familiarity levels and tools |

Oftentimes, fixing **wording and exact actions at a bottleneck** delivers huge value without needing any new screens.

## 33. Maturity Roadmap

### Stage 1 — One End-to-End Accessible Capability

Pick a common golden path: REST service scaffolding or staging database. Build clear schemas and defaults, keyboard-accessible forms, inline errors, previews, status APIs, operation IDs, and matching support. Test with newcomers and keyboard/screen-reader users.

### Stage 2 — Multiple Journeys and Channels

Separate domain schemas from UI schemas; expose CLI/API/Git under shared policies. Add Service Activity, deep links, contextual docs, and error models. Measure completion rates and time to `READY`.

### Stage 3 — Design System and Regression Controls

Standardize the component library, focus/live-region patterns, style/semantics, error codes, and link resolvers. Run automated checks in CI alongside manual audits of key flows and production accessibility bug tracking.

### Stage 4 — Thoughtful Personalization Without Bias

Let users choose **display preferences** such as technical detail density, UI language, or equivalent CLI snippets—never guessing skill or disability. All modes preserve guardrails, permissions, risk notices, and return paths.

### Stage 5 — Journey- and Failure-Driven Iteration

Analyze abandonments, duplicate requests, unrecoverable errors, mouse-only steps, and unhelpful help links. Fix issues blocking developers from real outcomes ahead of cosmetic polish.

## 34. Design and Acceptance Checklist

- [ ] Starts from jobs to be done rather than raw infrastructure variable lists.
- [ ] Researched across users with varying familiarity, tools, and assistive requirements.
- [ ] Accessibility and usability evaluated separately across the same end-to-end journey.
- [ ] Portal, CLI, API, and Git share capability contracts, defaults, policies, and error semantics.
- [ ] Guided flows use work-oriented language; technical terms include explanations or expandable details.
- [ ] Progressive disclosure handles advanced knobs without hiding critical risks.
- [ ] Shortcuts exist for repetitive work without bypassing guardrails or approvals.
- [ ] Forms use semantic controls, `<label>`s, help text, and properly bound field errors.
- [ ] Journeys complete via keyboard; focus stays visible and modals manage focus cleanly.
- [ ] Screen readers perceive validation, previews, operation status, and next actions.
- [ ] Color or motion is never the sole indicator of errors, states, or permissions.
- [ ] Reflow/zoom never clips inputs, impact tables, buttons, or warnings.
- [ ] Language and CTA labels accurately match post-click outcomes.
- [ ] Error summaries link to exact fixes and preserve entered inputs on failure.
- [ ] Docs/runbooks and log links match capability, version, step, environment, and permissions.
- [ ] Previews surface permissions, estimated costs, and blast radius before impactful changes.
- [ ] "Accepted," "In progress," "Awaiting approval," and "`READY`" carry distinct definitions.
- [ ] Operation status is durable and recoverable across refreshes, disconnects, and channel switches.
- [ ] CLI offers no-color/machine-readable output, non-interactive mode, and clear exit codes.
- [ ] PR checks report file/field/error/remediation and link to rollout status.
- [ ] All channels enforce authorization on the backend rather than relying on disabled UI buttons.
- [ ] Zero secrets, tokens, or sensitive details in help text, URLs, logs, or analytics.
- [ ] Automated and manual tests cover keyboard, screen readers, zoom, and async states.
- [ ] Tests cover retries/idempotency, timeouts, partial failures, policy shifts, and stale states.
- [ ] Clear owners exist for content, components, capabilities, and end-to-end UX.
- [ ] Measures task completion, time to usable capability, self-recovery, and accessibility blockers.
- [ ] Never uses UX telemetry to score personal skill or infer disabilities.

## 35. Conclusion

An **Internal Developer Platform** usable across skill levels is not one split into an "easy mode" and an "expert mode." It is a platform with **unified capabilities, permissions, statuses, and guardrails**, where users choose the interaction style matching their task and environment.

Accessible, keyboard- and screen-reader-ready portals; automation-friendly CLIs/APIs/Git; transparent cost/impact previews; recoverable errors; durable status; and contextual documentation all lift cognitive load off developers. When designed, tested, and improved around **real journeys toward usable outcomes**, the IDP operates truly as **an internal product serving development teams**, rather than a thin UI bolted atop infrastructure.
