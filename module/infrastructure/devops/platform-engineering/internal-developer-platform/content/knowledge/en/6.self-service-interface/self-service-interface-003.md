# Building Forms Around Requested Capabilities Instead of Infrastructure Details

## 1. Problem Statement: Developers Need an Outcome, Not the Entire Control Plane

In an **Internal Developer Platform (IDP)**, self-service forms are often where developers begin their journey to create a service, provision a resource, or deploy an application. A poorly designed form might immediately ask them to pick a cloud account, VPC, subnet, instance type, storage class, ingress controller, chart version, or dozens of Terraform variables. Users might fill in those fields and still have no idea whether their choices fit their needs or company policies.

Let us start from a request closer to the actual job:

> "I need a relational database to store orders for `orders-api` on staging, moderate capacity, with backups, accessible only by my team's application."

This statement describes the **capability** the user needs: a usable database service, secured and operated to organizational standards. Most infrastructure details to realize that capability should be **decided by the platform through approved templates, policies, and profiles**.

This captures the spirit of **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**: treating the IDP as an **internal product** that helps developers self-create services, provision resources, and deploy along *golden paths*, backed by a service catalog, templates, self-service APIs, guardrails, and developer experience metrics.

**Core principle:** ask developers about **intended use and the business/technical constraints they can decide**, then translate that intent into valid, verifiable, observable infrastructure configuration.

After this lesson, you will be able to:

1. Distinguish **intent/capability-oriented** forms from forms that expose provider parameters.
2. Turn vague requests into a short set of high-value decision questions.
3. Design a capability catalog, request schema, defaults, and appropriate customization levels.
4. Use previews, policies, approvals, and asynchronous status to deliver safe self-service.
5. Measure form effectiveness by **task completion**, not just form submission counts.

## 2. Spotting Forms That "Leak Infrastructure"

### Common Yet Hard-to-Use Approach

Suppose the platform team offers a "Create Database" feature by surfacing raw fields from a cloud provider or Terraform module in the portal:

| Field on Infrastructure Form | What Must the Developer Know to Fill It? | Problem |
| --- | --- | --- |
| Cloud account ID / project ID | Account layout and permissions per environment | Leaks internal infrastructure organization |
| VPC ID, subnet group, security group | Network topology and security zoning | Easy to pick wrong zone or grant overly broad access |
| DB engine version, instance family | Runtime compatibility and performance profiles | Easy to pick EOL versions or wasteful sizing |
| Storage type, IOPS, throughput | Storage characteristics per cloud provider | Hard to estimate accurately without telemetry |
| Backup window, encryption key, failover | Backup, data, and availability policies | Risk of accidentally bypassing minimum standards |
| Terraform workspace, module version | How the platform is implemented under the hood | Locks UX to current tooling and topology |

Even if every field is valid in the infrastructure module, placing all of them on the default UI forces developers to act as cloud engineers. The platform team also struggles to evolve internal architecture because the form is tightly coupled to implementation details.

### Shifting to Capability-Oriented Questions

For the same need, we can ask:

| User-Facing Question | Effect on the Platform |
| --- | --- |
| "Which service will use the database?" | Determines owner, permissions, lifecycle, catalog linkage |
| "Which environment is it for?" | Applies tier policies and quotas for dev/staging/production |
| "Used for transactions or analytics?" | Selects the appropriate capability type and profile |
| "Expected scale?" (small/medium/large + explanation) | Chooses a bounded sizing profile |
| "What data classification does it hold?" | Applies encryption, access, storage region, and review workflows |
| "What availability/recovery level is needed?" | Selects supported backup, HA, and recovery profiles |
| "Long-lived or temporary?" | Attaches TTL and cleanup mechanisms when appropriate |

On the standard path, there is no need to ask developers for subnet IDs, encryption configs, or Terraform modules. Baseline safety requirements are **platform defaults**, not arbitrary checkboxes on a form.

**Note:** "Hiding infrastructure details" does not mean hiding impact or stripping decision rights. Users still need to see **limits, estimated cost, protection level, availability guarantees, approval conditions, and what will actually be created**.

## 3. Thinking in Intent: Outcomes, Constraints, and Choices

A good request typically consists of three parts:

- **Desired outcome:** create a database, a test environment, an HTTPS endpoint, or deploy an application version.
- **Constraints the developer knows:** service/owner, environment, data classification, expected load tier, retention/duration, recovery needs, and regulatory region if applicable.
- **Policy and implementation owned by the IDP:** detailed infrastructure configuration, security baselines, quotas, IAM, networking, backups, monitoring, deployment method, and cleanup.

~~~mermaid
flowchart LR
    Intent["Intent / job to be done"] --> Inputs["Capability-oriented questions"]
    Inputs --> Contract["Capability request"]
    Contract --> Policy["Policy + quota + permissions"]
    Policy --> Planner["Select profile / template"]
    Planner --> Resource["Provision resource / deploy"]
    Resource --> Outcome["Outcome + links + status"]
~~~

A question should appear on a form **only when the answer meaningfully changes a decision**: choosing a capability, profile, permissions, risk, cost, or provisioning duration. If a value is always identical on the golden path, set it as a backend default and show it in the preview.

### Distinguishing Three Abstraction Layers

| Layer | Example | Primary Owner |
| --- | --- | --- |
| **Capability** | "Relational database for a service"; "TTL-bound preview environment" | Platform team defines, developer selects |
| **Service class / profile** | `standard`, `high-availability`, `ephemeral`; capacity tiers | Platform publishes options, developer picks as needed |
| **Implementation** | Instance family, DB parameter group, chart, network rules, provider API | Controller/template/platform team executes and maintains |

These three layers should be linked via a versioned contract. Do not let a profile name like `standard` drift in meaning: if the same name changes SLA, backups, or region scope, follow proper release and compatibility processes.

### When Must Technical Details Be Asked?

Some choices genuinely require developer input—for instance, PostgreSQL version for application compatibility, maximum latency, or regulatory data residency. In those cases, offer choices in **supported terms and boundaries**, such as "PostgreSQL 16 (recommended)" or "Data must reside in Region X" when truly required.

By contrast, showing an "IOPS count?" field by default to a developer who has never measured I/O rarely improves decisions. Expose it under advanced options or provide a performance-review request path once real measurements exist.

## 4. Researching Needs Before Designing Questions

The platform team's job is to turn a **job to be done** into a minimal, clear, and reliable journey.

### Task-Based Interviews

Do not start by asking "which fields do you want added to the form?" Ask about real situations:

1. What outcome did you recently need? Why did you need it and on what timeline?
2. Before creating the resource, what facts did you know for certain?
3. Where did you typically get slowed down? Did you have to ask someone in operations?
4. Which choices do you want to control yourself? Which ones do you expect the platform to decide?
5. After submitting, what gives you confidence the resource is ready to use?
6. If rejected or provisioning fails, what information do you need to fix it?
7. Does the experience differ between your 1st time and your 20th time?

The output should be a list of **tasks, goals, known inputs, constraints, and success signals**.

### User Segmentation

**New developers** need examples, plain language, and safe defaults. **Experienced developers** need fast entry, reusable config via CLI/API, and deep inspection when needed. **Owners or operators** need cost, lifecycle, policy, and impact visibility. **Automation** needs machine-readable schemas, validation, and idempotency.

The same capability can share **one request model** across different interfaces: a guided form in the portal, concise flags in the CLI, JSON via API, manifests via Git. Differences belong in input ergonomics, not in the rules determining the resulting resource.

## 5. Build a Capability Catalog Before Building Forms

A service catalog answers "which services exist?"; a **capability catalog** answers "what outcomes can the platform provide and under what conditions?" Both catalogs can live inside one portal, but avoid conflating them.

Each published capability should include at minimum:

| Field | Description Needed |
| --- | --- |
| ID and version | Stable identifier, e.g., `managed-relational-database/v1` |
| Human-readable name | "Managed Relational Database" |
| Purpose | Suitable workloads and limitations |
| Eligibility | Team/service, environment, permissions, or user groups |
| Domain inputs | Choices the requester genuinely needs to make |
| Defaults/profiles | Baseline settings and supported tiers |
| Guardrails | Quotas, encryption, networking, retention, policies, approvals |
| Deliverables | Endpoints/references, secret retrieval method, dashboards, runbooks |
| Lifecycle | Creation time, TTL, upgrades, modifications, decommissioning |
| Supported channels | Portal, CLI, API, Git, and usage conditions |
| Owner | Platform team responsible for support/SLO |
| Maturity level | Experimental, supported, deprecating, or retired |

A good catalog eliminates guesswork before the user ever opens a form. If a capability is disallowed in production, show that restriction right on the selection page instead of letting the user fill out 10 fields only to be rejected.

### Categorizing Capabilities by Outcome

Examples:

- **Run an application:** scaffold standard service, deploy version, spin up preview environment.
- **Store data:** relational database, object storage, cache, data retention.
- **Connect services:** queue/topic, service identity, internal endpoint, event subscription.
- **Operate a service:** dashboard, alerting, logs/traces, maintenance windows, quota increase requests.

One capability can combine multiple technical resources. "Create REST service" may provision a repository, pipeline, namespace, workload identity, dashboard, and GitOps manifests. The user only decides purpose and profile rather than requesting each component separately.

## 6. Turning a Capability Into a Request Contract

A form should serve as **one input method** for a shared business contract. Hypothetical example for a database request:

~~~yaml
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
    availability: standard
    backupRetentionDays: 7
  lifecycle:
    purpose: persistent
~~~

This is **illustrative** data, not the manifest of an existing product. Values like `standard`, `internal`, and `staging` must be defined by the organization in the capability contract.

Compare with the underlying infrastructure manifest:

~~~yaml
# Illustrative internal config that a provider adapter might generate
resourceKind: database-instance
engine: postgres
engineMajorVersion: "16"
instanceClass: platform-db-standard
storage:
  allocatedGiB: 30
  encrypted: true
network:
  accessibility: private
  allowFromService:
    - team-commerce/orders-api
backup:
  retentionDays: 7
observability:
  defaultDashboards: true
~~~

The implementation values in the second example are **the output of one hypothetical mapping**, not a guarantee that every `standard` profile always uses 30 GiB or PostgreSQL 16. The platform owns versioning and evaluating changes to that mapping.

**The capability contract is the stable layer for users.** Implementation details can change when switching cloud providers, optimizing costs, or upgrading templates, as long as published commitments and change-management processes are respected.

### Input Types to Prioritize

| Input Type | Examples | Why Needed |
| --- | --- | --- |
| **Ownership** | Using service and team | Authorization, audit, billing, cleanup |
| **Context** | Environment, intended use | Selects policy tier |
| **Workload** | Transactional, batch, event-driven | Selects right capability type |
| **Demand** | Size profile or expected demand range | Estimates resources and cost |
| **Protection** | Data class, availability/recovery needs | Security, backup, HA |
| **Lifecycle** | Persistent, temporary, TTL | Reduces orphaned resources |
| **Optional constraints** | Allowed region, compatible version, dependency | Ask only when it truly alters the outcome |

Avoid putting values in a form that the platform can **reliably** infer from the service catalog or user identity. For high-impact values, pre-fill and let the user confirm.

## 7. From Capability Contract to Form Schema

Manage two layers separately:

1. **Domain schema:** valid fields, data types, constraints, defaults, conditional dependencies, and versioning.
2. **UI schema:** field grouping, ordering, labels, help text, progressive disclosure, layout, and input controls.

Never rely on hiding a UI input as a substitute for backend validation. Backend-owned schema and policies remain the final authority.

Simple domain-level schema example:

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "required": ["serviceRef", "environment", "intent"],
  "properties": {
    "serviceRef": {
      "type": "string",
      "minLength": 3,
      "description": "Service using the resource"
    },
    "environment": {
      "type": "string",
      "enum": ["dev", "staging", "production"]
    },
    "intent": {
      "type": "object",
      "required": ["size", "dataClass"],
      "properties": {
        "size": {
          "type": "string",
          "enum": ["small", "standard", "large"]
        },
        "dataClass": {
          "type": "string",
          "enum": ["public", "internal", "restricted"]
        },
        "backupRetentionDays": {
          "type": "integer",
          "minimum": 1,
          "maximum": 35
        }
      },
      "additionalProperties": false
    }
  },
  "additionalProperties": false
}
~~~

This schema illustrates **structural checks** only. Rules such as `restricted` not being permitted in a specific region, `production` requiring high availability, or how much quota `team-commerce` has left must be evaluated by **policies and live operational data at submission time**.

A hypothetical UI schema:

~~~yaml
form:
  title: "Request database for service"
  groups:
    - id: context
      title: "Consuming service"
      fields:
        - path: serviceRef
          control: service-picker
          source: allowed-services
        - path: environment
          control: select
    - id: needs
      title: "Usage requirements"
      fields:
        - path: intent.size
          control: choice-cards
          help: "Choose based on expected usage; can scale later"
        - path: intent.dataClass
          control: select
          help: "Applies organizational data handling policies"
        - path: intent.backupRetentionDays
          control: number
          visibility: conditional
  showPreview: true
~~~

`service-picker` and `visibility: conditional` here are illustrative UI configs, not part of any universal YAML/JSON Schema standard. Standardize how the renderer interprets them and validate end-to-end.

### Conditional Field Rules

Show fields only when meaningful. For instance, TTL is required for preview environments but unnecessary for long-lived production databases. Replica count requests might only appear in an advanced profile for specialized workloads. **When a field is hidden**, do not silently retain stale values that cause unintended changes; schema and backend must define how those values are normalized or cleared.

All defaults set by templates or policies must be displayed clearly whenever they affect cost, security, retention, or availability. Never guess answers the user has not confirmed, especially for sensitive data or permission scopes.

## 8. Designing the Form Journey From Goal to Outcome

A capability-oriented database creation journey can be structured into four meaningful steps.

### Step 1 — Choose the Job to Be Done

On the `orders-api` service page, a button like "Add data storage" leads users to options: relational database, cache, object storage, queue. Each option explains its use cases and limitations.

Avoid forcing users to decipher tool or provider names like `RDS`, `Aurora`, `Cloud SQL`, or `Helm chart` when the primary decision is simply "I need to store relational data."

### Step 2 — Ask Only Essential Needs

Form example:

| Group | User-Visible Field | Suggested Behavior |
| --- | --- | --- |
| Service | "Used by" = `orders-api` | Pre-selected from service context; editable to services user has rights on |
| Environment | Dev / Staging / Production | Context-based default; explains policy differences |
| Purpose | Transactional storage / analytics data | Helps avoid choosing the wrong service type |
| Scale | Small / Standard / High-load | Each tier includes reference workload guidance and upgradeability |
| Data classification | Public / Internal / Restricted | Each option includes examples and policy links |
| Backup/recovery | Per default profile or supported options | Safe default with explanation of consequences |
| Lifecycle | Persistent / Temporary + expiration | Mandatory TTL for short-lived resources if policy requires |

A good form is **short because it only asks real decisions**, not merely because it has few fields. If information is insufficient to provision safely, ask purposefully.

### Step 3 — Preview Before Submitting

Before provisioning, display the **outcome the user will receive**, for example:

> You will receive a managed PostgreSQL database for `orders-api` in staging, privately accessible from the authorized service, with storage encryption, 7-day backups, and a monitoring dashboard. Estimated monthly cost: approximately 40–75 organizational currency units based on current pricing. No extra approval required if within quota. Expected provisioning time is shown when reliable operational data is available.

Cost, duration, and specs above are **example numbers only**. In a real product, fetch them from actual estimation systems and state conditions and calculation timestamps. Never promise exact figures without basis.

Previews should clarify:
- Expected resources and links.
- Access permissions, network scope, and data classification.
- Profile and key defaults.
- Checked policies/limits; whether review is mandatory.
- Expected deliverables and steps needed before use.
- Option to revise inputs if the plan does not fit.

### Step 4 — Submit and Track Progress

After submission, the message should be **"Request accepted"**, with a request/operation ID. If review is needed, show who/which scope is reviewing. Once created, return deliverables: database ID, how to retrieve connection references securely, dashboard, migration guide, and support owner.

Do not flip to "Done" simply because the API returned `202 Accepted`.

~~~mermaid
flowchart TD
    A["From service catalog or template"] --> B["Select capability"]
    B --> C["Enter needs and constraints"]
    C --> D["Validate and preview"]
    D --> E{"Executable?"}
    E -- "Not yet" --> F["Explain and adjust needs"]
    F --> C
    E -- "Yes" --> G["Submit request"]
    G --> H{"Approval needed?"}
    H -- "Yes" --> I["Review and approve"]
    H -- "No" --> J["Provision workflow"]
    I --> J
    J --> K["Verify readiness state"]
    K --> L["Hand over resource and guides"]
~~~

Note: if review is denied or the workflow fails, the real product must handle dedicated branches. This diagram shows only the main happy path.

## 9. Purposeful Defaults and Progressive Disclosure

**Good defaults** eliminate unnecessary decisions and establish golden paths. However, completely hidden defaults can mask cost impacts or risks.

Examples:

| Decision | Illustrative Default | Should It Be Editable? |
| --- | --- | --- |
| Network access | Private, authorized services only | Only through policy-supported choices |
| Encryption | Enabled per platform standard | Typically cannot be disabled |
| Logging/metrics | Enabled and tagged with owner | Cannot be disabled when compliance requires |
| Environment | From service context | Yes, within environments user has permission for |
| Backup retention | Based on data class and environment | Adjustable within policy bounds |
| Resource size | Small profile fitting the purpose | Yes, via small/standard/large with explanations |
| Resource name | Suggested from service + purpose | Yes, if non-conflicting and rule-compliant |

**Progressive disclosure** reveals extra options when users need them, rather than hiding risks. Three tiers can be used:

1. **Guided path:** only inputs needed for common tasks.
2. **Advanced options:** valid parameters tied to real workload characteristics and allowed by policy, with consequences explained.
3. **Exception path:** needs outside catalog capabilities, handled via reviewers and a transparent support path.

For example, "custom storage IOPS" can live in the advanced tier once an app has measured telemetry. "Allow public access to a production database" typically belongs in an exception workflow or is prohibited—never a simple checkbox.

### Rules Against "Trap Defaults"

- Every default must have an **owner and version**.
- Defaults affecting cost, data-loss risk, or permissions must appear in the preview.
- If a template changes defaults after a form was opened, recalculate the plan and notify the user.
- Users need a way to inspect applied settings and request changes post-provisioning.
- Never use defaults to guess sensitive classifications the user has not confirmed.
- Defaults must be inspectable via API/CLI identically to the portal.

## 10. Decoupling User Needs From Provisioning Implementation

The path from form answers to infrastructure should be organized into **layers with clear responsibilities**:

~~~mermaid
flowchart TD
    UI["Portal form / CLI / API / Git"] --> Request["Capability Request API"]
    Request --> Schema["Schema + normalization"]
    Schema --> Decision["Identity, quota, policy, approval"]
    Decision --> Plan["Resolver: intent -> platform profile"]
    Plan --> Workflow["Orchestrator / provisioning"]
    Workflow --> Adapter["Provider adapter / IaC / GitOps"]
    Adapter --> Infra["Database / queue / environment / app"]
    Workflow --> Events["Operation status + audit"]
    Events --> UI
~~~

**Form renderer** handles labels, help text, layout, and early errors. **Capability API** accepts normalized requests and revalidates. **Policy engine** determines eligibility and approval needs. **Profile resolver** maps intent to a supported configuration. **Provisioner** creates and manages resources. **Operation store** tracks status across every channel.

### Example Mapping by Environment

| Need (Intent) | Selected Profile (Illustrative) | Accompanying Policies |
| --- | --- | --- |
| Small database for dev | `dev-small` | Private network, small quota, policy backups, optional TTL |
| Standard database for staging | `staging-standard` | Private network, encryption, standard backups and observability |
| Standard database for production | `production-standard` | HA/backup and risk-based review, operational monitoring |
| Specialized high-throughput workload | `performance-reviewed` | Must attach load evidence, budget and sizing review |

Do not interpret this table as an industry-wide standard. Each IDP publishes actual SLOs, costs, security baselines, and limits per profile. For production, if the system cannot meet a requested HA tier, it must **reject transparently or suggest another capability**, never silently downgrade.

### Resolver Pseudocode Example

~~~text
function resolveProfile(request, actor):
    assertAuthenticated(actor)
    validateRequestSchema(request)

    service = catalog.findOwnedService(request.serviceRef)
    assertCanRequest(actor, service, request.environment)

    policyDecision = policy.evaluate(request, service, actor)
    if policyDecision.denied:
        return denialWithReasonAndRemediation()

    resolved = profiles.match(
        capability = request.capability,
        environment = request.environment,
        workload = request.intent.workload,
        size = request.intent.size,
        dataClass = request.intent.dataClass
    )
    if resolved is null:
        return unsupportedNeedsWithAlternatives()

    plan = calculatePlan(resolved, request, policyDecision)
    return planWithApprovalRequirements(plan)
~~~

This is **architectural pseudocode**, not production code. A real workflow needs versioning, concurrency control, idempotency, auditing, rate limiting, data policies, retries, and rollback/cleanup.

## 11. Multi-Layer Validation Design

Good forms help users fix errors **before submitting**, while never treating client-side validation as an authoritative security boundary.

| Validation Layer | Examples | Timing |
| --- | --- | --- |
| **Syntactic** | Name matches rules, TTL is a positive integer, value in enum | While typing or on field change |
| **Contextual** | Service belongs to selected team, environment supports capability | Once context exists, before preview |
| **Policy** | Within quota, mandatory encryption, valid data class | On backend during plan and rechecked at execution |
| **Feasibility** | Profile available, target region supported, dependencies up | During plan and before provisioning |
| **Post-provision** | Resource has endpoint and passes health criteria | After provisioning |

Input error example:

> Resource name already exists in this service. Choose another name or open the existing resource.

Policy error example:

> You requested the "large" profile in staging, but remaining quota is insufficient. Choose "standard" or request a quota increase. Error code: `QUOTA_EXCEEDED`.

Unsupported request example:

> Entered latency and throughput needs fall outside published profiles. The platform cannot auto-provision this configuration yet. Open a workload review request with load test results.

Errors need **stable codes**, relevant field/path when applicable, concise messages, remediation guidance, and operation/request IDs once submitted. The portal displays inline messages near the field; CLI and API convey the same meaning in their native formats.

### Avoiding Errors After the User Has Filled Everything Out

If a capability is unavailable in production, say so right when the environment is selected. If quota can be checked early, show warnings in the preview. However, quotas and policies can change prior to execution; the backend must still revalidate and handle *time-of-check to time-of-use* races.

## 12. Approvals Based on Risk, Not Form Length

A form can be short while the workflow enforces strong guardrails. Conversely, demanding dozens of fields does not make a system safer.

An illustrative classification:

| Request Type | Expected Handling |
| --- | --- |
| Dev database, small size, within quota, internal data | Auto-checked against policy and provisioned |
| Staging database, standard, network rules within pattern | Auto-approved or minimal policy-driven review |
| Production database holding restricted data | Elevated policy checks, likely requires security/data-owner approval |
| Out-of-profile request, public exposure, or high cost | Blocked or routed to an exception flow with explanation |
| Deleting a database with data | Verifies permissions, impact, backup/retention, and explicit confirmation |

Critically, **the same intent, same actor, and same conditions** must yield the same policy decision across portal, CLI, API, and Git; avoid backdoors bypassing guardrails. The portal may hide invalid choices to reduce noise, but the backend must validate every request.

Never let approvals turn into "submit a ticket and lose track." When review is required, the form must return an operation ID, reviewer identity/group where visible, pending status, and a progress link.

## 13. API and CLI Are the Litmus Test of Form Design

If schema rules live only inside UI code, each channel will drift toward different behaviors. Design the API with these capabilities:

- **List capabilities:** descriptions, input schemas, eligibility, profiles, context limits.
- **Plan/preview:** accepts intent, normalizes, and returns resolved profile, warnings, policies, and estimates.
- **Submit:** creates an idempotent request, returns operation ID.
- **Get operation:** status, progress, approvals, errors, and deliverables.
- **Get resource:** metadata, lifecycle, observed state, and related links.

Illustrative API example:

~~~http
POST /v1/capability-requests:plan
Authorization: Bearer <token>
Content-Type: application/json

{
  "capability": "managed-relational-database",
  "serviceRef": "team-commerce/orders-api",
  "environment": "staging",
  "intent": {
    "workload": "transactional",
    "dataClass": "internal",
    "size": "standard",
    "availability": "standard",
    "backupRetentionDays": 7
  }
}
~~~

Illustrative plan response:

~~~json
{
  "planId": "plan-246",
  "capability": "managed-relational-database",
  "profile": "staging-standard",
  "policy": {
    "decision": "ALLOW",
    "requiresApproval": false
  },
  "summary": {
    "dataAccess": "private",
    "encryption": "enabled",
    "backupRetentionDays": 7
  },
  "warnings": [],
  "expiresAt": "2026-12-01T09:30:00Z"
}
~~~

Plans should have an expiration time because quotas, prices, and policies can change. On submit, the backend must revalidate critical conditions; never treat an old plan as an automatic pass.

~~~http
POST /v1/capability-requests
Authorization: Bearer <token>
Idempotency-Key: team-commerce-orders-db-staging-001
Content-Type: application/json

{
  "planId": "plan-246",
  "requestName": "orders-db"
}
~~~

Response:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/operations/op-246
Content-Type: application/json

{
  "operationId": "op-246",
  "status": "QUEUED",
  "links": {
    "status": "/v1/operations/op-246"
  }
}
~~~

This API example assumes the backend retains inputs and context from `planId` during its validity window; another design may require resending the full intent. Either way, specify how **plan/input/policy versions** are matched, idempotency, expiration, and edits made after preview.

The CLI can use the exact same contract:

~~~bash
# Illustrative commands, not an actual CLI
idp capabilities describe managed-relational-database
idp capabilities plan --file database-request.yaml
idp capabilities request --file database-request.yaml
idp operations get op-246 --output json
~~~

**A strong architectural indicator:** if you cannot express the same form cleanly as a meaningful API request, the UI likely contains too much business logic or is forcing users to enter implementation details.

## 14. Post-Submit Status Tracking Is Also Part of the Form Experience

A form is only the starting point. Users want to know **when the outcome is actually usable**.

~~~mermaid
stateDiagram-v2
    [*] --> RECEIVED
    RECEIVED --> VALIDATING
    VALIDATING --> REJECTED: Invalid request
    VALIDATING --> WAITING_APPROVAL: Risk review required
    VALIDATING --> QUEUED: Allowed
    WAITING_APPROVAL --> QUEUED: Approved
    WAITING_APPROVAL --> REJECTED: Denied
    QUEUED --> PROVISIONING
    PROVISIONING --> VERIFYING
    VERIFYING --> READY: Checks passed
    PROVISIONING --> FAILED: Provisioning error
    VERIFYING --> FAILED: Health check failed
    READY --> [*]
    FAILED --> [*]
    REJECTED --> [*]
~~~

Stage-by-stage display:

| Status | What the User Needs to Know |
| --- | --- |
| **RECEIVED / VALIDATING** | Which inputs were accepted, request ID |
| **WAITING_APPROVAL** | Why review is needed, who/which group handles it, review link |
| **QUEUED** | Waiting for system execution, status remains queryable |
| **PROVISIONING** | Which components are being created, whether any user action is needed |
| **VERIFYING** | Technically provisioned, currently verifying usability |
| **READY** | Endpoint/secret reference, dashboard, docs, and owner |
| **FAILED / REJECTED** | Cause, failing step, remediation, whether to retry or contact support |

Real systems may also need `CANCELLING`, `CANCELLED`, `ROLLING_BACK`, or `PARTIAL`. State names and meanings must be a shared contract; the portal must never redefine `READY` differently from the API.

### Capability-Oriented Handover

If the capability is "usable database," deliverables should include:

1. Canonical resource ID, owner, and environment.
2. **Authorized connection method**, such as a secret manager reference or service binding.
3. How to run migrations and test connectivity.
4. Dashboards/metrics, alerts, and runbooks.
5. Actual profile/limits, how to scale up, and operational responsibilities.
6. How to modify or decommission the database per published lifecycle.

**Never display passwords on the success screen, in logs, or in CLI output** just for convenience. Secret retrieval should occur through a dedicated secure, audited mechanism.

## 15. Cases That Go Beyond the Default Form

Capability-oriented forms do not solve every workload, and valid needs must not be forced into ill-fitting profiles.

### 15.1. Unclear Requirements

If a developer does not yet know how many queries/second a workload will generate, the form can offer a **safe starter profile** and guidance on measuring post-deploy. Never promise specific performance without data. If business SLOs are mandatory constraints, ask for targets and route into an evidence-based review.

### 15.2. Workloads Exceeding the Golden Path

Suppose an app needs custom replication topology, cross-region latency guarantees, or special isolation. Provide an **exception flow** capturing required info: business impact, SLO, load measurements, security requirements, owner, and duration. Exception decisions must have history and a path to become standard profiles when demand repeats.

### 15.3. Existing Resources

"Request a new database" differs from "upgrade a database holding data." When modifying an existing resource, the form must show current state, proposed diff, possible downtime, version compatibility, and backup/rollback plans. Separate forms may be needed for create, resize, rotate, migrate, and decommission.

### 15.4. Sensitive Data and Permissions

When data class is `restricted`, availability options, storage regions, and permitted viewers must be policy-checked. Never ask "do you want encryption?" when encryption is mandatory. For some demands, the right answer is "currently unsupported" rather than provisioning an insecure resource.

### 15.5. Migration and Portability

If the IDP changes providers or templates, the capability contract keeps intent stable. Still, never promise absolute portability: engine versions, backup semantics, consistency, or SLOs may differ. Clearly publish what is guaranteed and what requires migration or evaluation.

## 16. Good Form Ergonomics for Diverse Audiences

Beyond the domain model, presentation directly affects developer confidence.

### Field Information and Labels

- Write labels in work terms: "Expected workload level" instead of "DB instance class."
- Use short examples beside choices: "Standard — fits most staging services," alongside real limits.
- Explain why difficult fields exist: "Data classification determines storage requirements and access controls."
- For rare options, link documentation or a "Need more capabilities?" action.
- Preserve entered values on validation errors; never force users to refill from scratch.

### Accessibility, Formatting, and Compatibility

Forms should use labels readable by assistive technologies, manage focus on errors, announce status after submission, work via keyboard, and avoid relying on color alone. Numeric fields and units must be consistent (e.g., GiB vs. GB); TTL times should show date, time, and appropriate time zone. When localized into multiple languages, canonical IDs, error codes, and input schemas must remain stable.

### Designing for Fast Users

Allow saving request configs as reusable YAML files, provide equivalent CLI commands or API request snippets, and let users clone prior requests after re-checking current owner, environment, quota, and policies. **Never silently reuse old permissions or secret values.**

## 17. Testing Form Behavior With Realistic Scenarios

A form can look clean yet behave incorrectly when policies or data shift. Accept based on **user outcomes**.

| Scenario | Expectation |
| --- | --- |
| User selects an owned service | Service selected, sourced defaults applied, preview generated |
| User selects an unauthorized service | Clearly denied; backend also blocks direct requests |
| User picks an environment unsupported by capability | Early warning, lists eligible options |
| User switches data class from internal to restricted | Dependent fields, profile, and approval recalculate |
| User changes size after viewing preview | Stale plan is not silently applied |
| Quota runs out between plan and submit | Backend detects and returns remediation |
| Network times out after submit | Can inspect operation and safely resend without duplicates |
| Provisioning workflow fails partially | Shows failing step and retry/cleanup path; does not show `READY` |
| Approval is rejected | Shows reason, handler, and path to adjust request |
| Template/provider profile version changes | Old requests handled per published compatibility rules |
| Service is deleted/decommissioned | Form does not create orphaned resources outside lifecycle |
| Form used via keyboard/screen reader | All fields and errors are labeled with clear focus order |

### Given–When–Then Criteria Examples

**Given** a developer authorized on `orders-api`, **when** they open the form from the service catalog, **then** the service is pre-filled and only supported environments/capabilities appear.

**Given** a user picks `restricted` and `production`, **when** clicking preview, **then** the plan accurately reflects production policies, guardrails, and approvals or denials rather than staging profiles.

**Given** a plan exists but a policy just changed, **when** submitting, **then** the backend revalidates and returns an actionable message if the plan is no longer valid.

**Given** a database provisioning task is running, **when** the user reloads the page, **then** the operation ID and live status remain visible without creating a second request.

**Given** the resource reaches `READY`, **when** opening the result, **then** usage paths, documentation, and access info are provided without forcing the user to hunt through the cloud console.

## 18. Measuring Effectiveness by Developer Outcomes

Fewer input fields are only better if developers still achieve their goals. Measure the journey **from when the need arises until the capability is usable**.

| Metric | Suggested Measurement | What It Reveals |
| --- | --- | --- |
| **Form completion rate** | Ratio of started forms resulting in valid submissions | Is a specific field causing drop-off? |
| **Time to valid request** | From opening form to passing validation | Does the form demand excessive infrastructure knowledge? |
| **Time to usable capability** | From start to `READY` per published criteria | Does self-service deliver real outcomes? |
| **Validation retry rate** | Number of errors fixed per request, by field | Are field names, defaults, or rules misleading? |
| **Unsupported-needs rate** | Share of needs unmatched by supported profiles | Is the catalog missing a key capability? |
| **Approval wait time** | Time awaiting review by policy/risk tier | What causes bottlenecks outside the form? |
| **Duplicate request rate** | Duplicate provisions from retries/reloads | Are status and idempotency working well? |
| **Support tickets per capability** | Tickets per 100 requests by cause | At which step do developers still ask platform engineers? |
| **Default override rate** | How often users change each default | Do defaults match real needs? |
| **Developer satisfaction** | Interviews and short post-task surveys | Do users understand choices and trust outcomes? |

Do not automatically treat a high override rate as bad: if workloads vary, customization may be warranted. Pair metrics with interviews to tell whether standard profiles lack options or guidance is unclear.

Run task-based usability tests: have a new developer and an experienced developer request the same capability; observe doc lookups, questions asked, post-submit edits, and time to usable result. Do not compare only "time to click Submit."

## 19. Practical Rollout Roadmap for Platform Teams

With limited resources, do not start by building a generic form builder for every infrastructure type. Complete **one end-to-end capability**.

1. **Pick a high-value repetitive need.** E.g., staging database provisioning, preview environment, or REST service scaffolding.
2. **Gather user stories.** Identify known inputs, key decisions, risks, completion states, and common errors.
3. **Define a versioned capability contract.** Include schema, profiles, defaults, limits, policies, deliverables, and lifecycle.
4. **Build the resolver and preview.** Translate intent into an explainable plan and recalculate when inputs/context change.
5. **Integrate backend authorization and policy.** Never rely on the UI to protect resources.
6. **Design the guided form.** Ask only needed questions, show impact, provide navigation and full accessibility.
7. **Connect asynchronous workflows.** Operation IDs, approvals, status, retries, cleanup, and resource handover.
8. **Expose the contract to CLI/API/Git as needed.** Preserve identical semantics and rules.
9. **Measure journeys and iterate.** Focus on completion rate, time to usable, errors, quotas, support load, and exceptions.
10. **Expand capabilities driven by demand.** Reuse verified patterns; avoid cloning forms with custom validation.

### Ownership Responsibilities

The **IDP product owner** owns end-to-end value and experience; the **domain owner** defines capabilities and profiles; the **security/platform policy owner** manages guardrails; the **workflow/adapter owner** owns execution status; the **design/content owner** keeps form language clear; **developer enablement** guides users and gathers feedback. Few people may wear multiple hats, but accountability must be explicit.

## 20. Exercise: Redesigning a Preview Environment Request Form

A current form asks for:

~~~text
Cluster name:
Kubernetes namespace:
Helm release:
Docker registry:
Ingress class:
Service account ARN:
CPU request/limit:
Memory request/limit:
TTL cron expression:
GitOps repo path:
~~~

The developer simply wants to **spin up an environment to test a PR for 24 hours**.

### Capability-Oriented Form Proposal

**Task name:** "Create a preview environment for a change."

| Field | Example | Notes |
| --- | --- | --- |
| Service | `team-commerce/orders-api` | Chosen from permitted services |
| Deployment source | PR #184 or commit SHA | Restricted to service's linked repository |
| Purpose | UI review / integration testing | Selects profile and dependency warnings |
| Scale | Small / Standard | Template default |
| Duration | 4 hours / 24 hours / 72 hours | Max TTL per quota and policy |
| Test data | Synthetic / sanitized | Never auto-copies production data |
| Access scope | Team-only / invited reviewers | Only within supported security profiles |

**Preview:** creates an isolated namespace, deployment pipeline, temporary endpoint, dashboard, and auto-reclaims at TTL expiry; infrastructure parameters are resolved internally. **Outcome:** preview URL, health status, how to share with reviewers, expiration timestamp, and how to delete early.

### Self-Assessment Questions

1. Which fields from the old form are true **domain inputs** that must be asked?
2. Which belong to policy/defaults? Which come from the service catalog?
3. When a PR has not built an image yet, should the form block immediately, warn, or create a waiting operation?
4. When a user wants a 30-day TTL exceeding quota, what error and suggestion should appear?
5. What status should the system return if the namespace is created but the endpoint is not yet ready?
6. Which details should users see in the preview even without choosing them manually?

A good design does not just delete inputs—it clarifies **who decides, assurance levels, risks, and next steps**.

## 21. Capability-Oriented Form Evaluation Checklist

- [ ] Form title starts from the developer's job/desired outcome, not purely technical resource/provider names.
- [ ] Inputs focus on owner, context, workload, constraints, and lifecycle decisions users can make.
- [ ] Every field has a clear reason to exist; safely inferable values are pre-filled or backed by sourced defaults.
- [ ] Capability, profile, version, support scope, and limits are explicitly published.
- [ ] UI schema and backend domain schema separate concerns; backend always revalidates.
- [ ] Conditional fields show/hide properly; hidden values never linger to cause surprises.
- [ ] Preview displays outcomes, key defaults, permissions, quotas, impact, and cost estimates where grounded.
- [ ] Policies, quotas, and approvals are enforced uniformly across portal, CLI, API, and Git.
- [ ] Operation IDs, asynchronous states, error messages, and retry/remediation guidance exist.
- [ ] Forms and outcomes never leak secrets, sensitive metadata, or grant overly broad permissions.
- [ ] Paths exist to edit, upgrade, decommission, and inspect resource lifecycle post-provisioning.
- [ ] Users can switch to CLI/API or save manifests while preserving identical request semantics.
- [ ] End-to-end tests cover missing permissions, shifting quotas, partial failures, and expired resources.
- [ ] Metrics track from need to usable capability, paired with developer feedback channels.

## 22. Conclusion

A self-service form succeeds when developers can express **what they need to accomplish**, understand meaningful choices, see consequences before submitting, and receive **a capability operating to standard**. Selecting infrastructure configs, enforcing policies, provisioning, tracking status, and managing lifecycles are handled by the IDP through well-defined contracts.

For an Internal Developer Platform run as an internal product, capability-oriented forms bring the service catalog, templates, golden paths, self-service APIs, and guardrails together right at the point of need. Optimization is not about having the fewest fields—it is about **the fewest unnecessary decisions and the highest task completion rate**.
