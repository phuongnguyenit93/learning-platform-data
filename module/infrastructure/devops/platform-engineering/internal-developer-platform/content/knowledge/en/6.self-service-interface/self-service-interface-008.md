# Designing Contextual Links to Documentation, Logs, and Support

## 1. When Self-Service Is Interrupted, Where Should Users Go?

Suppose a developer uses an **Internal Developer Platform (IDP)** to provision a PostgreSQL database for `orders-api` in staging. After submitting, the portal displays:

> Unable to complete connection permission setup. Operation ID: `op-2042`.

Right underneath sits a single **Documentation** button pointing to the root homepage of a wiki containing hundreds of articles. The developer must manually hunt down whether the database was created, where logs live, who owns service binding, and how to ask for help. Even if the IDP has thorough docs and observability, the experience is **not truly self-service**.

A helpful interface takes users directly to the **right knowledge, evidence, and people who can help** at the exact moment of need:

- **Documentation:** explains the current task or error, matching the right template version and environment.
- **Logs, traces, metrics:** point to live observations for the exact service/resource/operation over the relevant time window.
- **Support:** pre-fills permitted diagnostic context for the responsible team without forcing the user to retell the entire journey.

In **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, the IDP is designed as an **internal product** enabling developers to create services, provision resources, and deploy along golden paths—integrating a service catalog, templates, self-service APIs, guardrails, platform operations, and developer experience metrics. Thus, **self-service interfaces** need *contextual navigation*, not a static dump of links.

**Core principle:** wherever users are, whatever they are doing, whichever object they touch, and whatever status/error they encounter, suggested links must correspond directly to that context. Links must be **openable, properly authorized, up-to-date, and lead to an actionable next step**.

### Learning Objectives

After this lesson, you will be able to:

1. Design documentation, log, and support links tailored to the developer journey.
2. Define a **context contract** spanning service, environment, operation, error, version, and time.
3. Distinguish tutorials, API references, policies, runbooks, activity history, logs, traces, and metrics.
4. Build durable, authorized, leak-proof deep links with graceful fallbacks when targets are unavailable.
5. Pass context seamlessly across portal, CLI, API, Git/PR, and support tickets.
6. Test answer findability and measure developer self-recovery time when hitting obstacles.

## 2. Put the Job to Be Done Ahead of a "Link Library"

Developers do not search docs for fun; they have a job to finish. Start from the **job to be done**:

- "I want to create a standard REST service, but don't know which template fits."
- "I want to request a database, but don't know which profile to pick."
- "I submitted a request and want to know when the resource is usable."
- "I hit a policy or quota error and want to fix it right away."
- "My deployment is unhealthy; I need logs and a runbook."
- "I need production access or a security exception."
- "I tried recovering and still failed; I need the right support team."

Each situation calls for a **prioritized destination**, not necessarily the same generic page.

| Question at Point of Need | Priority Destination | Why |
| --- | --- | --- |
| "Which capability should I pick?" | Use-case guide, service catalog, template description | Helps choose before creating |
| "What does this field mean?" | Inline help beside field, valid examples, related policy | Avoids forcing users off the form |
| "What will be created and at what cost?" | Preview/plan, cost breakdown, capability limits | Supports informed decisions |
| "Why was it denied?" | Domain error + viewable policy/rule + remediation | Fixes exact root cause |
| "Where is my request?" | Operation timeline, approval/PR, and next action | Separates accepted from `READY` |
| "Is the resource healthy?" | Resource status, dashboard, health checks | Reads operational reality |
| "Which step failed?" | Step timeline → filtered logs/traces → runbook | Cuts diagnostic time |
| "I can't fix this myself" | Support routed to right owner with context and impact | Stops ticket ping-pong |

**Only place a link when it answers the question at that step.** A global "Docs / Logs / Support" header remains useful, yet never replaces contextual links situated right next to a decision or failure.

## 3. Three Tiers of Support: Understand, Verify, Resolve

Self-service support can be modeled as three progressively deeper tiers.

### Tier 1 — Explanation and Guidance

Used when developers do not yet know what to do. Examples:

- Inline field help inside forms.
- "Create a REST Service" golden-path guide.
- Guide on connecting to PostgreSQL via workload identity.
- Pages explaining profiles, quotas, data classes, and lifecycles.
- Versioned API/CLI references.

Documentation must answer the **immediate decision** rather than requiring mastery of the entire architecture.

### Tier 2 — Live State Evidence

Used when a request/resource/deployment exists and the user needs to know **what is happening**:

- Operation timeline and failed step.
- Resource health and deployment status.
- Logs scoped by service, environment, operation, and time window.
- Traces, metrics, error budgets, events, and PR checks.
- Runbooks targeting identified error codes.

Data must come pre-filtered to the right context and timeframe—never drop users onto a blank dashboard requiring a dozen manual filters.

### Tier 3 — Contextual Support

When failures exceed self-service bounds:

- Show the **responsible contact** by capability, service, or error type.
- Pre-populate a support form with service ID, operation ID, error code, failed step, and impact.
- Let users review shared details beforehand; strip secrets.
- Link tickets/incidents back to the operation to sustain tracking and prevent duplicate reports.

~~~mermaid
flowchart TD
    Problem["Developer needs to finish a task"] --> Context["Identify service + action + environment + state"]
    Context --> Help["Contextual guidance"]
    Help --> Fixed{"Resolved?"}
    Fixed -- "Yes" --> Continue["Continue golden path"]
    Fixed -- "No" --> Evidence["Operation, logs, traces, metrics"]
    Evidence --> Recovery{"Safe self-recovery available?"}
    Recovery -- "Yes" --> Continue
    Recovery -- "No" --> Support["Support with permission-checked context"]
    Support --> History["Link ticket and operation history"]
~~~

This is a **navigation model**, not a rule forcing users through every log before allowing support. Production outages or severe security incidents may require immediate escalation per organizational policy.

## 4. A Context Contract Is the Foundation

To generate accurate links, the portal must know not just "which page the user is on," but **the exact object, action, state, and available evidence**.

Illustrative context object:

~~~yaml
apiVersion: idp.example.internal/v1
kind: SupportContext
service:
  id: team-commerce/orders-api
  owner: team-commerce
environment:
  id: staging
capability:
  id: managed-relational-database
  templateVersion: "2.1"
request:
  id: req-2042
operation:
  id: op-2042
  type: database.provision
  state: FAILED
  failedStep: configure-service-binding
resource:
  id: team-commerce/staging/orders-db
error:
  code: SERVICE_BINDING_FAILED
observability:
  correlationId: corr-2042
  traceId: trace-example-2042
  occurredAt: "2026-12-01T08:04:00Z"
  timeWindow:
    from: "2026-12-01T07:59:00Z"
    to: "2026-12-01T08:09:00Z"
git:
  sourceRevision: abc123
  changeRef: PR-42
~~~

All IDs, timestamps, and versions above **solely illustrate the model**, not a live system. A simple request might lack a trace ID or PR; absent fields should be omitted or marked unavailable rather than fabricated.

### Key Context Attributes

| Group | Role in Generating Links |
| --- | --- |
| `service.id` & owner | Finds docs, runbooks, dashboards, support teams |
| `environment.id` | Scopes namespace, cluster, policy tier, and permission bounds |
| `capability.id` / template version | Picks matching documentation and troubleshooting guides |
| `request.id` / `operation.id` | Routes directly to exact execution history |
| `operation.state` / failed step | Chooses recovery guidance matching the current stage |
| `resource.id` | Opens exact target resource or live state |
| `error.code` | Maps to explanation and remediation |
| `correlationId` / `traceId` | Isolates relevant operational evidence |
| Time window | Prevents loading days of unrelated logs |
| PR/commit/revision | Links desired change with actual rollout |
| Viewer identity | Governs which links appear and which data can be queried |

**Separate context from authorization.** Holding an operation ID or trace ID never entitles a user to read all logs. Each destination system must enforce its own permissions and filter data by actor.

## 5. User Journey Determines Which Links Appear

A common UX mistake is placing the same static links on every screen. Better is **contextual affordance**: surfacing relevant links right where users can act.

| Stage | Preferred Links | Avoid |
| --- | --- | --- |
| Selecting template | Purpose guide, limits, examples of live services | Linking straight to raw Terraform provider docs |
| Filling form | Inline field help, examples, field policy | Linking to a giant FAQ without indicating which field |
| Preview | Quota/cost assumptions, policies, concrete impact | A vague "Learn more" link with unclear target |
| Submit accepted | Operation timeline, service activity, how to return | A "View logs" button before logs exist |
| Awaiting approval | PR/reviewers, approval policy, how to add context | Provisioning runbooks before execution starts |
| Provisioning | Current step, timeline, wait details | Usage guides for a resource not yet `READY` |
| Failed | Error guide, filtered logs/traces, retry/repair, support | Global logs spanning the past 24 hours |
| `READY` | Usage quickstart, secret binding, dashboard, ops runbook | "How to create" docs as primary action |
| `DEGRADED` | Health details, alerts, logs/traces, runbook, on-call if needed | Labeling an old provisioning error as the live outage |
| Decommission | Retention/backup, impact, cleanup status, audit | Guides on creating a new resource |

Even within one capability, states dictate links. "Database created" does not automatically mean the developer needs migration docs; if service binding `FAILED`, binding remediation must lead.

## 6. Navigation Architecture: From Context to Trusted Destinations

Separate **deciding which links to recommend** from **rendering links in portal/CLI/API/Git**.

~~~mermaid
flowchart TD
    Portal["Portal / Form / Timeline"] --> Resolver["Contextual Link Resolver"]
    CLI["CLI"] --> Resolver
    API["Platform API"] --> Resolver
    PR["PR checks / GitOps"] --> Resolver
    Resolver --> Context["Service + operation + error context"]
    Resolver --> Catalog["Service & capability catalog"]
    Resolver --> Policy["Authorization + link policy"]
    Resolver --> Docs["Docs / Runbook registry"]
    Resolver --> Obs["Observability link adapter"]
    Resolver --> Routing["Support routing directory"]
    Docs --> Result["Structured links + relevance + visibility"]
    Obs --> Result
    Routing --> Result
    Policy --> Result
    Result --> Portal
    Result --> CLI
    Result --> API
    Result --> PR
~~~

This is a **logical reference architecture**. You do not need a standalone microservice named Link Resolver; a shared library or central endpoint suffices initially. What matters is centrally governing link rules, permissions, error-code mappings, and fallbacks.

### Layer Responsibilities

1. **Context collector:** gathers canonical IDs from the service catalog, operation store, and runtime; never trust unverified client query parameters alone.
2. **Link resolver:** selects and ranks links by capability/action/state/error.
3. **Docs/runbook registry:** stores versioned docs with owners, canonical paths, and policies.
4. **Observability adapter:** builds scoped log/trace/metric queries by service, environment, operation, and timeframe.
5. **Support router:** picks owning team based on capability owner, service owner, error domain, and severity.
6. **Authorization:** determines link visibility; destination systems still recheck access upon opening.
7. **Presenter:** portal renders labels/buttons, CLI prints URLs and terminal commands, API emits JSON, PR adds checks/comments.

**Never let the frontend build URLs from unnormalized display names.** A service displayed as "Orders API" might have canonical ID `team-commerce/orders-api`; logs and runbooks must use canonical IDs to avoid pointing at the wrong resource.

## 7. Categorizing Documentation So Every Link Answers the Right Question

No single doc solves every question. Organize knowledge by **usage role**.

| Document Type | Typical Question | When to Link |
| --- | --- | --- |
| **Concept / overview** | What is this capability and how does it differ? | Catalog discovery and onboarding |
| **Golden-path tutorial** | How do I go end-to-end the first time? | Before and during creation flows |
| **How-to guide** | How do I perform one specific task? | Post-`READY` or next actions |
| **Reference** | What do schema fields, API/CLI flags, and enums mean? | Beside fields, manifests, code examples |
| **Policy / guardrail** | Why is this restricted, when is approval needed? | Preview and `POLICY_DENIED` |
| **Troubleshooting guide** | What commonly causes error code X? | When operations or validation fail |
| **Runbook** | How do we safely investigate and recover? | During incidents or `FAILED` operations |
| **Operational guide** | How to backup, rotate, upgrade, rollback, decommission? | Managing existing resources |
| **Service-specific docs** | Owner, dependencies, SLO, dashboard, contacts? | Service pages and incidents |
| **Change history / ADR** | Why does this design constraint exist? | Analyzing limits or exceptions |

A generic "database overview" cannot replace a runbook for `SERVICE_BINDING_FAILED`. Operator-focused runbooks may contain privileged commands; users without those privileges should see only the explanation and support escalation path.

### Task-Focused Link Labeling

**Poor:** "View documentation."

**Better:** "How to connect PostgreSQL via workload identity," "Staging storage limits explained," "Fix service binding errors," or "View deployment rollback guide."

Link text should state **what the user gets upon clicking**. If a link opens a new tab or requires signing into an external tool, indicate that when it affects task continuity.

## 8. Documentation Metadata: More Than Just URLs

Automatic link selection requires a registry mapping docs to platform objects and scenarios.

Hypothetical metadata example:

~~~yaml
id: runbook.database.service-binding-failed
kind: troubleshooting
title: "Troubleshooting database service binding failures"
owner: platform-data
canonicalUrl: "/docs/runbooks/database/service-binding-failed"
appliesTo:
  capability: managed-relational-database
  errorCodes:
    - SERVICE_BINDING_FAILED
    - TARGET_IDENTITY_NOT_READY
  workflowSteps:
    - configure-service-binding
  environments:
    - dev
    - staging
    - production
  templateVersionRange: ">=2.0 <3.0"
audience:
  - developer
  - platform-operator
visibility: internal-authenticated
review:
  status: current
  reviewedAt: "2026-11-15"
fallback:
  - "/docs/databases/troubleshooting"
~~~

Fields like `templateVersionRange` and `visibility` are **illustrative schema**, not universal standards. Any real registry must specify version range syntax, inheritance, permissions, ownership, and fallback behavior.

### Document Selection Precedence

Rank matches by:

1. Exact match on **error code + failed step + capability version**.
2. Match on **capability + action/state + environment**.
3. Match on **service/template**.
4. General troubleshooting index.
5. Documentation hub or navigable support center.

When no exact match exists, state **no error-specific guide is available yet** and provide a maintained fallback. Never guess URLs by concatenating error code strings and risk sending users to 404s.

### Versioning and Relevance

If a developer uses template `2.1` while default docs describe `3.0`, instructions can be wrong. The link resolver should pick the matching version when available, or mark "guide written for a newer version; verify compatibility" when exact docs are absent.

## 9. Treating Documentation as Part of the Capability Lifecycle

When the platform team ships a new golden path, **supportability and documentation** must ship alongside that version.

A capability should ship with:

- Suitable/unsuitable use cases and prerequisites.
- Input schema, defaults, and supported values.
- How to create, use, edit, upgrade, and decommission.
- Ownership, SLOs, quota limits, and billing/chargeback notes if applicable.
- Post-`READY` usage quickstarts.
- Common error codes paired with remediation.
- Dashboard/log/trace paths for template-created resources.
- Self-recovery runbooks and escalation paths.
- Changelogs and deprecation notices.

### Maintenance Triggers

| Change | Documentation/Link Audit Needed |
| --- | --- |
| Template version bump | Update examples, inputs, outputs, and version mappings |
| Error code renamed | Keep aliases/redirects or update resolver mappings |
| Observability provider changed | Update URL adapter rather than editing every portal screen |
| Capability ownership transferred | Update owner/support routes in registry |
| Production policy changed | Update permission and approval guides |
| Documentation URL moved | Redirect from old canonical URL where feasible |
| Capability deprecated/retired | Keep migration/decommission guides and support status |

Track **owner, last-reviewed date, and currency indicators**. A live link to outdated instructions can be more dangerous than a 404, especially for production operations.

## 10. Deep Links Must Be Accurate, Durable, and Safely Shareable

A deep link targets **an exact state or resource**, not a tool's home screen.

Examples:

- `/services/team-commerce/orders-api` — service detail in catalog.
- `/operations/op-2042` — request timeline.
- `/operations/op-2042?step=configure-service-binding` — failing step, if supported.
- `/docs/runbooks/database/service-binding-failed` — matching runbook.
- `/deployments/dep-42` — specific deployment.

These are **illustrative relative URLs**. Production systems must standardize routing, verify identities and permissions, and preserve historical links even if a service is renamed.

### Technical Rules

1. Build URLs from normalized **canonical IDs**, never display names.
2. Version routes and link types with clear compatibility commitments.
3. Properly encode path segments and query parameters; avoid unsafe string concatenation.
4. Restrict query params to **filters or non-sensitive IDs**.
5. Never put access tokens, passwords, secrets, or private connection strings in URLs.
6. Destinations must check authorization themselves; a deep link **is not a capability token**.
7. Never redirect to arbitrary user-supplied domains—prevent *open redirects*.
8. For external links, use an allowlist of trusted observability/docs/support hosts.
9. Provide clear messages and fallbacks when viewers lack permissions or resources no longer exist.
10. For logs with short retention, note time limits and offer alternative diagnostic paths.

### Links Shareable With Teammates

An operation link should work for **anyone authorized to view that operation**, not only the original requester. When a developer copies a link to ask an operator, the link resolves to the exact item, while the operator may see deeper diagnostics under their own privileges.

Never issue long-lived signed URLs solely so others can bypass authentication. Any time-limited sharing mechanism requires explicit policies on scope, expiration, revocation, and auditing.

## 11. Do Not Confuse Activity Timelines, Logs, Traces, and Metrics

In an IDP, **evidence links** must target the right signal type.

| Source | Question Answered | Example |
| --- | --- | --- |
| **Activity/operation timeline** | Which workflow steps ran, who/what is waiting? | `configure-service-binding` `FAILED` |
| **Application logs** | What did the application log over a time window? | DB connection error inside `orders-api` |
| **Platform/controller logs** | How did provisioning/reconciliation components execute? | IAM binding API call error |
| **Distributed traces** | Which services/dependencies and spans handled a request? | Slow API call due to DB query span |
| **Metrics/dashboards** | Error rates, latency, resource utilization, trends? | Low pod readiness, rising CPU |
| **Kubernetes/cloud events** | What conditions or scheduling events did control plane emit? | `ImagePullBackOff`, quota, scheduling |
| **Audit events** | Who requested/approved/modified under what rights? | PR review or IAM grant |
| **Runbook** | What steps diagnose and recover safely? | Restore procedure or binding retry |

When a user sees "resource request awaiting approval," they primarily need the **operation timeline and PR link**, not application logs. A `READY` deployment with rising latency needs **metrics and traces**, not just deployment creation history.

### Picking Evidence by Failure Type

~~~mermaid
flowchart TD
    Issue["Observed issue"] --> Type{"Issue category?"}
    Type -- "Unclear progress" --> Timeline["Operation timeline"]
    Type -- "Validation/policy" --> Policy["Rule explanation / policy docs"]
    Type -- "Provision step failed" --> PlatformLogs["Step events + platform logs"]
    Type -- "Runtime unhealthy" --> Runtime["Metrics + workload events + logs"]
    Type -- "Request errors/slow" --> Traces["Traces + request logs"]
    Type -- "Unknown change source" --> Audit["Audit + PR/commit"]
    PlatformLogs --> Runbook["Runbook and next actions"]
    Runtime --> Runbook
    Traces --> Runbook
    Policy --> Runbook
    Runbook --> Support["Support if unrecoverable"]
~~~

This diagram shows common troubleshooting priorities; not every issue produces traces or logs. If telemetry is missing, state that explicitly and suggest alternate diagnostic paths.

## 12. Building Log Links Scoped by Service, Environment, and Time Window

A useful **View logs** button opens directly to relevant entries rather than forcing users to manually pick service, cluster, time range, and filters.

### Context Fields for Log Queries

- **Service ID**: `team-commerce/orders-api`.
- **Environment**: `staging`.
- **Operation ID**: `op-2042`.
- **Step ID**: `configure-service-binding`.
- **Correlation ID**: `corr-2042`.
- **Resource ID**: `team-commerce/staging/orders-db`.
- **Failure timestamp**: `2026-12-01T08:04:00Z`.
- **Time window**: e.g., 5 minutes before through 5 minutes after failure.
- **Signal source**: workload application, platform controller, or cloud events.

Illustrative log query (**not vendor-specific syntax**):

~~~text
service.id = "team-commerce/orders-api"
AND environment = "staging"
AND operation.id = "op-2042"
AND step.id = "configure-service-binding"
AND timestamp BETWEEN "2026-12-01T07:59:00Z"
                  AND "2026-12-01T08:09:00Z"
~~~

Not every logging backend indexes every field. Adapters must know **real field mappings** and query capabilities; if `operation.id` is absent from application logs, fall back to correlation ID, resource ID, or time window while noting the limitation.

### Time-Window Guidance

- For `FAILED` operations: center on the **failed step's timestamp** with a sensible buffer.
- For specific request errors: use **trace/request timestamp**.
- For `DEGRADED` resources: use the **alert/incident window**.
- For failures hours ago: never default to "last 15 minutes."
- When logs aged out of retention: state that clearly and link audit/timeline or support options.

**Never default links to "last 1 hour"** when investigating yesterday's failed operation. Time context is integral to link quality.

## 13. Traces, Correlation IDs, and Their Relationship to Operation IDs

An **operation ID** tracks a business workflow. A **trace ID** tracks a distributed execution graph in observability tooling. They are not necessarily identical.

| Identifier | Purpose | Typical Lifecycle |
| --- | --- | --- |
| `requestId` | Identifies recorded user intent | From submission through audit |
| `operationId` | Identifies workflow and execution history | May span minutes or hours |
| `correlationId` | Connects logs/events/requests across one journey | Per platform convention |
| `traceId` | Identifies a distributed trace | Tied to one trace/span graph |
| `resourceId` | Identifies created or modified resource | Typically outlives operations |
| `deploymentId`/commit | Identifies a rollout and revision | Per deployment history |

### Asynchronous Flows Require Intentional Correlation Propagation

A short HTTP request may kick off a workflow lasting tens of minutes. Jobs, messages, callbacks, and controllers executing later rarely form **one continuous trace**. Use trace context for synchronous calls plus **span links**, paired with `operationId`/`correlationId` to bridge asynchronous steps.

~~~mermaid
sequenceDiagram
    participant UI as Portal
    participant API as Platform API
    participant Queue as Work queue
    participant Worker as Provisioner
    participant Obs as Observability
    UI->>API: Create request (submissionId)
    API-->>UI: operationId = op-2042
    API->>Queue: Enqueue with operationId + correlationId
    Queue->>Worker: Deliver job with context
    Worker->>Obs: Logs/spans annotated with operationId
    Worker->>API: Update operation step
    UI->>API: GET op-2042
    API-->>UI: Status + permitted observability links
~~~

When adopting W3C Trace Context (such as `traceparent`), consider **trust boundaries, header size, personal data, and security** of propagated baggage. Never stuff tokens or sensitive data into baggage just to simplify log filtering.

### Illustrative Structured Log

~~~json
{
  "timestamp": "2026-12-01T08:04:00Z",
  "level": "ERROR",
  "component": "database-binding-controller",
  "serviceId": "team-commerce/orders-api",
  "environment": "staging",
  "operationId": "op-2042",
  "stepId": "configure-service-binding",
  "attempt": 2,
  "resourceId": "team-commerce/staging/orders-db",
  "correlationId": "corr-2042",
  "errorCode": "TARGET_IDENTITY_NOT_READY",
  "message": "Workload identity was not ready for binding"
}
~~~

This illustrates useful fields when permitted; **never log secrets, credentialed connection strings, tokens, or application payloads**.

## 14. Mapping Error States to Runbooks

A good runbook answers **which conditions to check, which actions are safe, and when to stop and escalate**. "Try restarting" is inadequate for production or stateful data resources.

### Runbook Outline for an Error Code

1. **Code and description:** e.g., `TARGET_IDENTITY_NOT_READY`.
2. **Applicability:** capability, version, environments, resource types.
3. **Symptoms:** which operation step fails, whether partial resources may exist.
4. **Impact:** whether resource is usable, production/data risk.
5. **Prerequisites:** permissions required to read logs or retry.
6. **Checkpoints:** operation status, service identity, policies, failed step, logs/traces.
7. **Self-service fixes:** when safe and approved, e.g., retrying the binding step alone.
8. **Actions needing reviewer/operator:** granting access, updating policies, cleanup, or restore.
9. **Stop and escalate:** ambiguous resource state, repeated failures, or data-loss risk.
10. **Recovery verification:** resource `READY` criteria, connection checks, and audit.

### Do Not Route Every Error to Operator Runbooks

Developers need **guidance at their permitted action level**. If they lack permission to run controller commands, the runbook should point to the operation link and support template. Privileged operator instructions belong in access-controlled operator runbooks.

Runbooks should also separate **immediate symptoms** from **unrelated guides**: a database `available` at the provider while binding `FAILED` needs access-binding checks before storage-scaling docs.

## 15. Portal: Placing Links in the Right Position With Clear Visual Hierarchy

A reliable UI layout pattern:

1. **Status and target:** action, target, environment, operation ID.
2. **Problem or current milestone summary:** short sentence explaining state.
3. **Primary action:** e.g., "Adjust quota," "Supply input," "Open PR," or "View resource."
4. **Contextual guidance:** runbook/reference matching the error.
5. **Evidence:** "View failed step logs," "Open trace," "Open dashboard" when available and authorized.
6. **Support:** "Contact platform support with operation context" if self-fix fails.

### Example FAILED Operation Screen

~~~text
Unable to complete database provisioning
Service: orders-api      Environment: staging
Operation: op-2042       Status: FAILED
Failed step: configure-service-binding
Last updated: 15:04 on 2026-12-01

The database was created, but the app was not granted connection access.
Capability is not READY.

[Retry binding step] (only if workflow and permissions permit)
[Guide for resolving TARGET_IDENTITY_NOT_READY]
[View failed step logs]  [View operation history]
[Ask platform support — context attached]
~~~

This is **illustrative UI copy**, not a live widget. If retrying is unsafe, **hide or omit that action** and surface policy-compliant guidance/escalation instead.

### Visual Priority Tips

Actions the user **can take immediately** outrank a wall of 20 equal-weight links. For serious errors, place remediation and impact above raw logs. Provide an expandable **Technical details** section for deeper investigation.

Never let clicking a link open another screen that **loses context**: returning should find the operation at a durable URL reloaded fresh from the backend.

## 16. CLI: Turning Error Details Into Usable Commands and Links

Terminal users need concise, structured, copyable output that also works cleanly in CI.

~~~bash
# Illustrative syntax, not an actual IDP CLI
idp operations get op-2042
idp operations history op-2042
idp operations logs op-2042 --step configure-service-binding
idp operations links op-2042 --output json
idp services describe team-commerce/orders-api
~~~

Example CLI message:

~~~text
Operation: op-2042
Service: team-commerce/orders-api / staging
State: FAILED
Step: configure-service-binding
Error: TARGET_IDENTITY_NOT_READY
Resource: team-commerce/staging/orders-db (NOT_READY)

Next actions:
  1. Read remediation: /docs/runbooks/database/service-binding-failed
  2. Inspect step logs: idp operations logs op-2042 --step configure-service-binding
  3. Open status: /operations/op-2042
  4. Contact platform support with operation ID, if unresolved
~~~

**The CLI should offer a machine-readable mode** like `--output json` with stable error codes, link types, and field names. Never force scripts to parse human prose.

If a CLI launches browsers via an `open` command, use URLs returned by the allowlisted, permission-checked link resolver—never concatenate arbitrary strings. If links require SSO, never print tokens to bypass login.

### When the CLI User Lacks Log Access

Accurate message:

> You can view operation status, but lack permission to read detailed controller logs. Open the remediation guide or file a support request referencing `op-2042`.

Never emit a log URL that drops users onto a blank 403 page leaving them guessing.

## 17. API: Returning Structured Actions and Links

API responses can return permission-checked **links** and **nextActions** so all clients share consistent semantics.

~~~json
{
  "operationId": "op-2042",
  "state": "FAILED",
  "target": {
    "serviceId": "team-commerce/orders-api",
    "environment": "staging"
  },
  "error": {
    "code": "TARGET_IDENTITY_NOT_READY",
    "failedStep": "configure-service-binding",
    "retryable": true
  },
  "links": [
    {
      "type": "operation",
      "label": "View history",
      "href": "/operations/op-2042"
    },
    {
      "type": "documentation",
      "label": "Resolve service binding error",
      "href": "/docs/runbooks/database/service-binding-failed"
    },
    {
      "type": "logs",
      "label": "View failed step logs",
      "href": "/observability/links/obs-link-123"
    },
    {
      "type": "support",
      "label": "Request support",
      "href": "/support/new?operationId=op-2042"
    }
  ],
  "nextActions": [
    {
      "type": "RETRY_STEP",
      "stepId": "configure-service-binding",
      "requiresAuthorization": true
    }
  ]
}
~~~

This is an **illustrative schema**. `/observability/links/obs-link-123` can be an internal redirect endpoint that enforces authorization and builds an ephemeral vendor log query instead of exposing raw vendor URLs directly. Any redirect endpoint must enforce authentication, prevent open redirects, and omit tokens from links.

### Distinguishing "Link Present" From "Action Permitted"

- `nextActions` are **contextual hints**, not substitutes for backend authorization when invoked.
- Log links may appear only for authorized users.
- Documentation may be more broadly visible internally than logs, yet still follows access policies.
- Error codes are machine-readable constants; labels/messages can be localized.
- Clients must tolerate **missing link types** when data is absent or unauthorized.
- If the support tool lacks deep integration, provide instructions routing to the right team rather than broken links.

## 18. Git/PR: Bringing Evidence and Fixes Directly Into Review

With GitOps, developers encounter issues right in PR checks without necessarily opening the portal.

### Example: Policy Check Failed

~~~text
Check: platform-policy / BLOCKED
Service: team-commerce/orders-api
Environment: production
Rule: DATABASE_BACKUP_REQUIRED
Manifest: environments/production/database.yaml
Field: spec.backupRetentionDays

Reason: Backup retention value does not meet production policy.
Remediation: Choose a supported backup profile or request an exception per process.

Documentation: /docs/policies/database-backup
Change request: /operations/op-3401
~~~

Messages must pinpoint **file/field and violated rule**. Never force reviewers to scroll through giant CI logs just to learn why a check turned red.

### Example: PR Merged Yet Deployment Failed

PR merged and GitOps reconciled, yet the new rollout failed readiness. PR/status UI should show:

- PR merged status and commit SHA.
- Desired revision vs. observed/applied revision.
- Actual rollout and health status.
- Deployment/operation link.
- Logs/traces scoped to environment and failure window.
- Matching rollback/repair runbook.
- Owner/on-call team if unrecoverable via self-service.

**Never equate "PR merged" with "rollout healthy."** Runtime status and log links must bind to the actual **deployment ID/correlation/commit**, not merely the PR number.

## 19. Docs, Logs, and Support Must Share One Domain Language

Experiences fracture when the portal says "Service Binding," logs say "IAM policy attachment," docs say "workload identity grant," and support calls it "DB networking issue."

Maintain shared:

- **Canonical error codes** like `TARGET_IDENTITY_NOT_READY`.
- **Domain actions** like `database.provision`, `deployment.rollout`.
- **Step IDs** like `configure-service-binding`.
- **Capability IDs** like `managed-relational-database`.
- **Resource IDs** and owners from the service catalog.
- **Aliases/translations** bridging internal implementation jargon and clear user messages.

Channels need not print identical wording: developers may see "Connection access not granted," while operators see `IAMBindingController/EnsurePrincipal` in logs. The bridge between both layers is **error code + step ID + correlation/operation ID**.

### Avoid Matching on Arbitrary Error Substrings

Do not map runbooks by substring-matching `"timeout"` in raw exceptions. The same word `"timeout"` could mean a UI timeout, provider timeout, or rollout timeout. Map cleanly via backend-standardized **typed error codes** and **operation steps**.

## 20. Contextual Support: Send Evidence, Never Secrets

When developers cannot resolve an issue themselves, support forms should be **pre-filled with safe diagnostic data** from operation/resource context.

### A Useful Support Ticket

~~~yaml
# Illustrative payload; sensitive data must be scrubbed
subject: "Database provisioning: service binding failed"
serviceId: team-commerce/orders-api
environment: staging
capability: managed-relational-database
operationId: op-2042
requestId: req-2042
errorCode: TARGET_IDENTITY_NOT_READY
failedStep: configure-service-binding
observedAt: "2026-12-01T08:04:00Z"
impact:
  description: "App cannot connect to staging database yet"
  userFacingProductionImpact: false
evidence:
  operationUrl: "/operations/op-2042"
  runbookId: runbook.database.service-binding-failed
  correlationId: corr-2042
requesterNotes: "Reviewed guide; lack permission to retry binding step"
routing:
  responsibleCapabilityTeam: platform-data
~~~

`platform-data` is a **hypothetical team name**. Production support routers must read active owners from the catalog/metadata rather than hardcoding a single team everywhere.

### Controlled Sharing Rules

1. **Let users preview** outgoing ticket content, especially when crossing into external ticketing systems.
2. Attach only **IDs, statuses, error codes, links, and necessary diagnostics**.
3. Never auto-copy plaintext secrets, access tokens, connection strings, or PII-bearing logs.
4. Apply proper permissions to ticket viewers and attachments; support tools may have different visibility than the portal.
5. Include **real impact** and steps already tried to eliminate back-and-forth.
6. Link tickets back to the operation when integrated to prevent duplicate filings.
7. Audit context transfers and sync ticket permissions/status per policy.
8. Let users add notes without retyping service IDs, operation IDs, and known errors.

**An ID-less "platform broken, plz help" ticket** wastes operator time tracing; a ticket pasting full environment variables leaks secrets. Good design sits squarely between those extremes.

## 21. Routing to the Right Support Team and Priority

Not all `FAILED` requests belong to the same team. Quota shortages, runtime bugs, policy blocks, and billing anomalies often have different owners.

| Situation | Primary Resolution Path | When Support Is Needed |
| --- | --- | --- |
| Invalid input | Field guidance, schema/reference | When schema or message is unclear |
| Insufficient quota | Switch profile, request quota | When limit increases exceed user authority |
| `POLICY_DENIED` | Policy guide, access/exception process | When authorized reviewer is needed |
| Template bug | Template owner, version issue | When golden path causes recurring errors |
| Provisioner/provider error | Operation timeline, runbook, platform owner | When auto-retries exhaust or side effects unclear |
| Unhealthy deployment | Service owner, metrics/logs/traces, rollback guide | When impacting users and needing on-call |
| Security/secret exposure | Security incident channel per policy | Escalate immediately; never paste secrets into tickets |
| Billing/cost anomaly | Cost breakdown, budget/FinOps contact | When forecasts/chargebacks diverge unexpectedly |

### Prioritize by Impact, Not Toast Color

A staging database failure holding no real data fits asynchronous support. A customer-facing production outage demands incident/on-call workflows where established. IDPs should distinguish **support requests** from **incident escalations** and route accordingly.

Never invent unconfigured SLAs or on-call team names. If live on-call signals do not exist, link to the officially owned escalation process.

### Never Create Guardrail Backdoors

A "Ask platform to grant access for me" button must never bypass policy reviews. Exception support paths require ownership, scope, duration, justification, and auditing per policy.

## 22. When Links Break, Lack Permissions, or Data Expires

Even contextual links can fail to open. Handling those failures is part of UX design, not an out-of-scope edge case.

| Scenario | Common Cause | Appropriate Response/Fallback |
| --- | --- | --- |
| Docs return 404 | Slug renamed, page deleted, stale registry | Redirect, fall back to general guide, log broken link |
| Log link opens empty | Wrong filters, expired retention, ingest lag | Explain time window, source, and alternate options |
| Viewer hits 403 | User lacks log/runbook access | Explain permissions, access path, or context-rich support |
| SSO session expired | Unauthenticated at target tool | Re-authenticate and return to deep link if authorized |
| Resource deleted | Lifecycle ended | Open operation/audit history instead of live resource link |
| Operation archived | Past UI history retention | Explain retention and authorized audit/support path |
| Observability URL changed | Old links point to retired host | Central adapter / managed redirect |
| Wrong runbook version | Template/policy updated | Select matching version or warn no exact version guide exists |
| Dashboard empty | Newly created resource, telemetry pending | Show "no data yet," never default to healthy |
| Missing correlation ID | Logs unannotated | Fall back to service+environment+time window and note limits |

**Never hide everything simply because a log link broke.** Users still need operation status, error code, failure timestamp, and support options.

### Architectural Durability

One pattern uses **stable internal routes** like `/operations/op-2042/logs`, where the backend verifies permissions and constructs a query for the current observability provider. Switching vendors only updates the adapter, keeping historical links inside tickets and PRs functional. Redirect endpoints still need to handle retention, caching, TTL, and open-redirect prevention.

## 23. Security, Privacy, and Trust Boundaries of Links

Contextual links are convenient yet can become data-exfiltration vectors if poorly guarded.

### Risks to Watch

- **IDOR:** guessing another team's operation ID to open their logs/resources.
- **Open redirect:** URL parameters allowing redirects to malicious external domains.
- **Token leakage:** query-string tokens saved in browser history, proxies, or analytics.
- **Sensitive data exposure:** raw logs/tickets leaking plaintext secrets, emails, or customer payloads.
- **Excessive scope:** "View logs" defaulting to cluster-wide, unbounded queries.
- **Privilege confusion:** granting operation-view permission accidentally enabling retry/rollback.
- **Cross-tenant leaks:** service/environment filters missing namespace/team scoping.
- **Stale authorization:** a user removed from a team still opening old links.

### Design Safeguards

1. Enforce authorization on **every status, log, trace, and action API**; link IDs are never access tokens.
2. Build links from verified **canonical context**, never unvalidated user URLs.
3. For vendor redirects, enforce host/scheme/parameter allowlists and proper encoding.
4. Never embed credentials, bearer tokens, secrets, or long-lived signed URLs in history/PRs/tickets.
5. Filter context forwarded to external systems by **purpose and permission**.
6. Scrub/redact secrets from logs before summarizing or attaching; scope by source permissions.
7. When permissions expire or change, target systems must recheck access—never trust yesterday's link.
8. Separate permissions for **view**, **diagnose**, **retry**, **cancel**, **approve**, and **rollback**.
9. Prevent enumeration of resource IDs, log queries, and ticket metadata; rate-limit as needed.
10. Audit side-effecting actions and sensitive reads per policy.

A denied link can be **correct security behavior**. UX should explain valid support channels rather than encouraging workarounds.

## 24. Accessibility and Clear Link Presentation

Contextuality requires **clear language and discoverability**, not just accurate backend queries.

- Write descriptive link labels, e.g., "View database provisioning logs" instead of "Click here."
- Maintain logical reading order: problem → primary action → guidance → evidence → support.
- Never rely solely on color/icons to tell docs, logs, and support apart.
- Keep all buttons/links keyboard-operable with visible focus and assistive-tech labels.
- Indicate when links open new tabs or external tools while preserving return deep links.
- On time-windowed log links, display timestamps and time zones instead of vague "this morning."
- On `403`, distinguish "no permission to view" from "no data exists."
- For links unavailable while provisioning runs, use an explained disabled state or omit with clear context.
- Localize UI prose while keeping **error codes, service IDs, and field paths** machine-stable.
- In CLI, pair URLs with equivalent commands; in JSON, stabilize link keys/`rel` types.

Never stack five "Learn more" links together. Every link label must **promise specific value**.

## 25. Scenario A: Developer Scaffolds a Service From a Template for the First Time

A new developer wants to build a REST service via the golden path without knowing repo layouts, runtime profiles, or deployment pipelines.

### Step-by-Step Links

1. **Discover:** "Create REST Service" capability page explains prerequisites, outputs, and limits with a 5-minute guide.
2. **Choose template:** each template lists version, use cases, sample project, and compatibility notes.
3. **Fill form:** owner field explains ownership; runtime profile shows sizing examples; environment links policies.
4. **Preview:** policy links cover repo access, CI/secret handling, and granted permissions.
5. **Submit:** operation ID, timeline, and link to the newly created service's activity view.
6. **READY:** quickstarts for "Run locally," "Deploy staging," "View pipeline," "View logs/metrics."
7. **Error:** e.g., `REPOSITORY_CREATE_DENIED` links directly to repository access policy and support owner.

### Avoid Surfacing Logs Too Early

When choosing a template, an "Open Kubernetes logs" button makes no sense. Once `READY`, linking to the new service's logs becomes natural. Links must evolve with **journey state**.

### Success Criteria

The developer progresses from template selection to a usable service, finds version-accurate documentation, and never has to hunt manually for owner, dashboard, or deploy steps. On errors, they know what to fix or whom to ask.

## 26. Scenario B: Database Created Yet Service Binding Failed

Suppose a developer requests `orders-db` for `orders-api` staging. Operation `op-2042` records:

~~~text
08:00  Request accepted
08:01  Policy and quota validation passed
08:02  Database provider resource created
08:03  Secret reference created
08:04  Service binding failed: TARGET_IDENTITY_NOT_READY
08:04  Operation FAILED (partial resources exist)
~~~

### Links to Surface

| Priority | Link / Action | Context Carried |
| --- | --- | --- |
| 1 | **View binding troubleshooting guide** | Capability, template version, error code |
| 2 | **View operation history** | `op-2042` and failed step |
| 3 | **View failed step logs** | Controller, `op-2042`, 08:04 ± buffer |
| 4 | **View created resource** | Resource ID, staging, not-`READY` status |
| 5 | **Retry binding** if permitted | Operation + step + latest state/version |
| 6 | **Ask platform support** | Service, operation, error, impact, evidence links |

### Why Order Matters

If the user can read status and docs yet lacks controller log permissions, clicking the log link would hit a `403`. The resolver can place **guidance and support** first, or annotate the log link with permission requirements when helpful.

**Never suggest "Create database again"** because the database exists and may incur charges. Controlled recovery or step retry is appropriate instead.

### Escalation Sample

> Database `orders-db` was created but could not connect to `orders-api` staging. Operation `op-2042` failed at `configure-service-binding` with `TARGET_IDENTITY_NOT_READY`. I reviewed the runbook; my account lacks permission to retry this step. Please have the capability owner inspect the binding. No secrets attached.

This illustrative text can be pre-populated from context and reviewed by the sender before submission.

## 27. Scenario C: Production Deployment Unhealthy After PR Merge

A developer merges a PR updating memory and replicas for `payments-api` production. PR merges cleanly, yet the new revision's rollout fails readiness.

### What the User Needs to See

- PR URL, commit SHA, reviewers, and merge status.
- Desired/applied revision and deployment operation.
- Runtime health clearly separated from PR state.
- Logs/time range of the new workload, plus events like failed scheduling or readiness failures if available.
- Error-rate/latency dashboards scoped to environment/revision.
- Policy-approved rollback or repair runbook.
- Service owner/on-call matched to impact severity.

**Avoid saying "Deployment succeeded"** just because the PR merged or controller synced. Top links must go to **deployment operation and health**, followed by revision-scoped logs/traces.

### Cross-Channel Handoff

- Portal: "Rollout not READY" banner and deployment link.
- PR: check/comment with operation ID, error code, dashboard link.
- CLI: `idp deployments describe dep-42` with log/rollback links.
- API: `deployment.status`, `links`, and `nextActions`.
- Support: incident/change escalation template with impact and chronology.

If the team faces an active outage, surface the incident workflow upfront per policy rather than forcing users through tutorials first.

## 28. Scenario D: Preview Environment TTL Expired and Cleanup Failed

A developer creates a preview env for PR `#184` with a 24-hour TTL. Creation `SUCCEEDED`, yet next-day teardown failed, leaving the namespace and load balancer running.

### Design Errors to Avoid

- Never show "preview deleted" merely because TTL passed.
- Never bury cleanup history under the original creation operation.
- Never let costs keep accruing without clear indicators and an owner.

### Contextual Links

1. Preview page displays `DELETING`/`DELETE_FAILED` lifecycle and expiration time.
2. Link to **cleanup operation** and failing step.
3. Link to TTL/retention policy and ongoing cost estimate if data exists.
4. Authorized links to surviving resources.
5. Safe cleanup runbook and support owner; check backup/data policies before force-deleting.
6. Once resolved, audit and lifecycle update to `DELETED` backed by evidence.

This highlights a key rule: **operational links must follow the active resource lifecycle**, not remain frozen on the old "Create" action.

## 29. Observing Self-Resolution and Link Quality

Counting "Docs" clicks does not measure success. High clicks can mean confusing content or misleading links.

| Metric | Suggested Definition | Product Question |
| --- | --- | --- |
| **Contextual help discovery** | Share of users seeing/opening relevant links when needing help | Are links easy to find? |
| **Time to relevant guidance** | From error to opening matching guide/step | Are users getting lost across pages? |
| **Self-resolution rate** | Share of issues fixed without tickets, by error code | Does guidance enable action? |
| **Time to recovery** | From failure to operation/resource recovery | Are diagnosis and fix paths effective? |
| **Support context completeness** | Tickets carrying operation, error, impact, and links | How much must developers re-explain? |
| **Ticket reassignment rate** | Owner/queue handoffs per ticket | Is routing accurate? |
| **Broken/stale link rate** | 404s, bad redirects, version mismatches, overdue docs | Does the registry need maintenance? |
| **Authorization dead-end rate** | Users hitting 403 via links with no fallback | Are link policies/UX aligned? |
| **Log query usefulness** | Links opening exact service/time/error per feedback or tests | Is context mapping accurate? |
| **Support escalation rate** | Share escalating to platform team by capability/risk | Where are self-service gaps? |
| **Developer confidence** | Short post-error surveys | Do users understand causes and trust links? |
| **Operation-to-doc traceability** | Share of error codes backed by maintained docs/runbooks | Is coverage sufficient? |

Never make "ticket deflection" the sole goal. For security incidents or production outages, timely escalation is **a success**, not a failure. Segment metrics by capability, error, risk, environment, and user group to avoid optimizing blindly.

### Illustrative Telemetry Event

~~~json
{
  "event": "platform.contextual_link.opened",
  "operationId": "op-2042",
  "serviceId": "team-commerce/orders-api",
  "environment": "staging",
  "errorCode": "TARGET_IDENTITY_NOT_READY",
  "linkType": "troubleshooting",
  "docId": "runbook.database.service-binding-failed",
  "entryChannel": "portal",
  "contextState": "FAILED"
}
~~~

Never send full logs, token-bearing URLs, or sensitive PII to analytics. To measure resolution, correlate events by operation ID within retention/privacy rules and deduplicate repeats.

## 30. Testing Link Resolvers and Support Paths as a Capability

Links require **contract tests**, permission checks, availability tests, and end-to-end checks—not merely checking an `href` attribute exists.

| Scenario | Acceptance Outcome |
| --- | --- |
| Error code has matching versioned runbook | Shows exact link, label describes the error |
| No error-specific doc exists | Falls back to general troubleshooting and notes limitation |
| New template version | Picks compatible docs or displays version warning |
| Operation in `WAITING_APPROVAL` | Links PR/review, never unrun provisioning logs |
| Provision `FAILED` at step X | Log link filters by operation, step, env, time window |
| `traceId` absent | Never invents fake trace URLs; falls back to correlation ID |
| Log retention expired | Explains log expiry; routes to timeline/audit/support |
| User lacks log permissions | Leaks zero data; shows access path or support |
| Service renamed | Canonical IDs/redirects preserve historical links |
| PR merged while rollout not `READY` | Links runtime/deployment instead of claiming PR-based completion |
| Quota/policy error | Links matching rule/how-to, not provider logs |
| Partial-failure retry | Links recovery path; never advises submitting fresh creation |
| Docs URL changed | Redirect or updated registry avoids 404 |
| Links carry special inputs | Properly encoded; prevents open redirect / script injection |
| User switched team/permissions | Destination revalidates; old links never bypass access |
| Support ticket opened | Pre-fills service, operation, error, impact; zero secrets |
| On-call/owner changed | Support router reflects live metadata |
| Portal/CLI/API share context | Link types and semantics stay consistent |
| Status data stale | Shows timestamp; never builds fake-time log queries |
| Resource decommissioned | Preserves audit/history and decommission docs |

### Given–When–Then Criteria

**Given** operation `op-2042` failed at `configure-service-binding`, **when** opening the status page, **then** the system recommends the runbook matching the error code and a log link scoped to the operation and time window rather than the observability home screen.

**Given** a developer lacks permission to read controller logs, **when** clicking "View logs," **then** authorization denies safely and surfaces support options without leaking data or credentialed URLs.

**Given** a production PR merged while deployment is not yet `READY`, **when** opening activity from the PR, **then** the user sees the deployment operation, health, and revision-scoped logs/traces rather than mistaking PR merge for healthy release.

**Given** a doc slug changed after a template release, **when** opening an old link in a ticket, **then** redirects or fallbacks lead to compatible guidance or an update notice rather than a dead-end 404.

**Given** a user opens support from a `FAILED` operation, **when** previewing the ticket, **then** service ID, environment, operation ID, error code, failed step, impact, and permitted links appear with zero plaintext secrets.

**Given** logs passed retention, **when** opening diagnostics, **then** the system explains logs are unavailable and proposes timeline/audit or the right contact.

## 31. Step-by-Step Implementation Roadmap

Instead of starting with a sprawling "Help Center," build **one complete error-to-recovery journey** for a high-value capability.

1. **Pick a concrete scenario:** e.g., database created with binding `FAILED`, or production rollout not `READY`.
2. **Map the journey:** at each step, what question does the user ask—guidance, evidence, or support?
3. **Standardize context IDs:** service, environment, capability, operation, failed step, error code, timestamps, correlation.
4. **Define link taxonomy:** documentation, runbook, logs, traces, metrics, operation, resource, policy, support, PR.
5. **Create the docs/runbook registry:** owners, version applicability, canonical routes, review dates, fallbacks.
6. **Build observability adapters:** map real fields, filter source, time window, permissions, and retention.
7. **Connect owner/support routing:** read from service/capability catalogs; separate routine support from severity escalations.
8. **Return links and next actions via API:** portal, CLI, and Git consume the same contract and format per channel.
9. **Test security and broken links:** RBAC, open redirects, input encoding, secret scrubbing, ownership shifts.
10. **Measure recovery journeys:** time to guidance, self-resolution, reassignments, auth dead ends, feedback.
11. **Govern ongoing updates:** require link mapping reviews whenever templates, policies, observability vendors, or owners change.
12. **Expand by frequent failures:** prioritize high-frequency/high-risk gaps instead of minting hundreds of unmaintained links.

### Ownership Matrix

| Role | Scope |
| --- | --- |
| **IDP product owner** | End-to-end guidance and recovery experience |
| **Capability/template owner** | Versioned docs, remediation, and runbooks |
| **Service owner** | Service metadata, dashboards, health, contacts |
| **Platform/observability owner** | Log/trace field mappings, link adapters, retention |
| **Security/IAM owner** | Access rights, policy links, data-leak prevention |
| **Support/on-call process owner** | Valid intake channels, routing, and escalation |
| **Developer enablement/content owner** | Clear prose, usability testing, content freshness |

One team may cover several roles, but **every document and support route needs a real owner**. Unmaintained links erode trust in the IDP.

## 32. Practical Exercise: From "Something Went Wrong" to Contextual Support

**Context:** a user creates a preview environment in the portal for `orders-api` PR `#184`, 24-hour TTL. API returns `202 Accepted` and `op-3105`. Workflow creates the namespace, then rollout fails pulling the image. The portal flashes only a "Something went wrong" toast and a "Documentation" button.

### Sample Solution

**Step 1: Make status concrete**

> Preview not ready. Operation `op-3105` failed pulling the image for revision `abc123`. Namespace was created; workload is not `READY`.

**Step 2: Build matching contextual links**

| Item | Target / Destination |
| --- | --- |
| Progress | Timeline `op-3105`, step `pull-image` |
| Evidence | Workload events, image-pull logs scoped to namespace/commit/timeframe |
| Guidance | Runbook "Resolve ImagePullBackOff or registry access errors" matching template version |
| Policy | Registry access / service account policy if permission-related |
| Recovery | Retry rollout or update image reference per active rules |
| Support | Exact capability owner, pre-filled with op ID, commit, failed step, error code |

**Step 3: Prioritize what developers see**

Lead the page with **plain error and fix**: "Unable to pull image from registry; verify image tag and workload identity read access." Follow with timeline and logs. If caused by a registry outage, surface status/incident notices and policy retries rather than telling the user to tweak tags pointlessly.

**Step 4: Avoid two mistakes**

- **Do not** advise recreating the preview environment while the old namespace still exists.
- **Do not** link production logs; context is PR `#184` preview.

**Step 5: Verify recovery**

Once fixed, the user sees rollout `READY`, preview URL, TTL, and expiration time; the historical operation retains error, retry, and outcome logs. At TTL expiry, activity links to the separate cleanup operation.

### Self-Assessment Questions

1. Which context fields are mandatory to scope logs to the right namespace and revision?
2. When `traceId` is absent, which other signals work while noting limitations?
3. If the user lacks permission to view registry/controller logs, where should UX guide them?
4. If docs only cover a newer template version, what notice should appear?
5. Which fields should pre-fill a support ticket, and what must be scrubbed?
6. When PR merges yet rollout is unready, what status should the PR-to-operation link show?
7. Which metrics prove users genuinely recover faster rather than merely clicking docs more?

## 33. Pre-Release Checklist for Contextual Link Systems

- [ ] Every self-service stage defines user questions and priority destinations.
- [ ] Canonical IDs exist for services, resources, requests/operations, deployments, and environments.
- [ ] Documentation is categorized across concept, tutorial, how-to, reference, policy, troubleshooting, and runbooks.
- [ ] Links are selected by capability, template version, action, state, error code, and failed step where available.
- [ ] Docs/runbook registry tracks owner, canonical URL, version applicability, review date, and fallbacks.
- [ ] Log/trace/metric links carry exact service, environment, operation, time window, and signal source.
- [ ] Distinguishes operation timeline, runtime health, logs, metrics, traces, and audit trails.
- [ ] Never fabricates trace/log links when metadata is missing; provides fallbacks or states limits.
- [ ] Never uses a bare generic "Docs" link as the sole action when a specific error is known.
- [ ] Portal prioritizes fixable actions, followed by guidance, evidence, and support.
- [ ] CLI prints fitting URLs/commands; API returns structured link types and next actions; PR surfaces contextual checks.
- [ ] Deep links survive refreshes, service renames, and channel switching.
- [ ] Destinations always enforce authorization; IDs and URLs are never capability tokens.
- [ ] Zero bearer tokens, secrets, credentials, or unauthorized data in URLs, logs, or tickets.
- [ ] Protects against open redirects, IDOR, query injection, and cross-team leaks.
- [ ] Expired retention, `403`, `404`, and outdated content all have clear messages and fallbacks.
- [ ] Support routing uses live ownership and distinguishes routine support from incident escalations.
- [ ] Support request forms include scrubbed investigative context, user preview, and back-links to the operation.
- [ ] Retry/rollback/cancel actions are guarded by backend permissions and workflow logic, not just UI buttons.
- [ ] Tested across `READY`/`FAILED`/`WAITING_APPROVAL`/`DEGRADED` states and across versions.
- [ ] Telemetry tracks time to relevant guidance, self-resolution, auth dead ends, handoffs, and ticket reassignments.
- [ ] Scheduled maintenance keeps link mappings synced when templates, policies, owners, and observability tools change.

## 34. Conclusion

An Internal Developer Platform acting as an **internal product** must do more than scaffold services or provision infrastructure; it must help developers **understand, observe, and recover** across the entire request lifecycle. At every touchpoint, users need the **right documentation**, the **right operational evidence**, and the **right support contact** within their authorized scope.

When context is standardized around service, capability, environment, operation, status, failed step, and error code, the IDP can generate durable links across portal, CLI, API, and Git. The result is less guesswork, fewer context-free tickets, shorter resolution times, and a more trustworthy developer experience—the core goal of a self-service platform designed and operated as a product.
