# Avoiding Dependency on a Single Portal for Every Action

## 1. Architectural Problem: The Portal Is an Entryway, Not the Entire Platform

In an **Internal Developer Platform (IDP)**, the developer portal is usually the most visible component. Users open the UI to look up services in the catalog, select a template, create repositories, request databases, deploy to staging, or inspect operation status. The portal standardizes the experience and makes golden paths easy to discover.

However, if **every action can only be completed by clicking a button in the portal**, the IDP can become a new bottleneck instead of eliminating manual toil. Several scenarios happen frequently:

- Developers want preview environments created automatically per pull request, yet must log into the portal to click Create.
- Pipelines need to provision a temporary resource during testing, yet only an HTML form exists with no supported API.
- A service declared in Git changes its desired configuration, yet GitOps cannot apply it automatically because workflows wait on a portal interaction.
- The portal crashes or becomes unreachable while the backend API and workflows stay healthy; all self-service grinds to a halt.
- Users writing CLIs or custom scripts end up automating UI clicks and passing browser cookies.
- The platform team needs to recover a stuck operation, yet the only option is a "Create Again" button that risks duplicating cloud resources.
- Catalog or workflow services keep authorization logic inside the frontend, making other channels unsafe to use.

The architectural goal in **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** is to **design the IDP as an internal product with capability contracts that remain stable**, not just a set of web screens. Portal, CLI, GitOps, CI/CD, and automation are **different interaction channels** into consistently managed and guarded capabilities.

> **Core thesis:** The portal should be a convenient experience, not a prerequisite for a capability to exist. Decisions around identity, permissions, policy, quotas, execution, and auditing must be enforced in the backend or authoritative systems—never solely in the frontend.

This lesson belongs to the **Architecture** chapter and focuses on decoupling the portal from the control plane while designing alternative interaction paths **without creating backdoors** or duplicating business logic.

## 2. Signs of a "Portal-Only" Architecture

An IDP may still have an internal API yet remain effectively **portal-only** if that API is called exclusively by the frontend, lacks a contract or versioning, recognizes no client identities outside browsers, and cannot recover tasks once a tab closes.

### 2.1. Recognizable Anti-Patterns

| Symptom | Why It Is a Problem | Consequence |
| --- | --- | --- |
| Buttons call cloud SDKs directly from frontend or server-side pages | No stable capability API | Hard to audit, hard to evolve UI, overly broad permissions |
| Business rules live only in forms | CLIs/automation bypass validation | Policy-violating resources or inconsistent data |
| Web handlers run provisioning until finished | Sessions and timeouts tie tightly to execution | Tab closes or API restarts lose progress and cause duplicate retries |
| Portal holds "creating" status in local state | No durable operation store | Page refresh loses track of the job |
| Automation uses browser scripting or cookies | UI becomes an unofficial API | Breaks on UI changes, credential risks |
| No operation ID or idempotency | Cannot recognize previously submitted requests | Double-clicking creates two DBs or two repos |
| Only supports "deploy" via portal | Git/CI/CD cannot trigger automatically | Slow releases, lacks declarative workflow |
| Only admin "Run again" button in UI | No controlled resume/reconcile | Repeats side effects, hard to recover failures |
| Portal outage equals every API offline | Unnecessary overlap of deployments and failure domains | Larger blast radius |
| Git/CI events do not flow to IDP state | No background integration | Portal shows wrong or stale state |

### 2.2. Practical Diagnostic Questions

Try answering:

1. Can a developer create the same service from the **CLI** while receiving the exact same team ownership, quota, and template version checks as the portal?
2. Can a pipeline create a preview environment using a **least-privilege service identity** without borrowing a real human user's account?
3. If a user closes their browser tab right after the API returns accepted, does the work keep running and remain queryable by operation ID?
4. If the portal is unavailable, can operation status be inspected through another supported channel?
5. When GitOps reconciles a deployment, does it require the portal to be online or a human clicking an arbitrary confirmation?
6. Can duplicate requests submitted from portal and CLI be detected without creating duplicate resources?
7. Does the backend re-verify policy even if the frontend hides invalid choices?

If most answers are "no," revisit the boundary between **interaction / control / execution / state**.

## 3. Separating Four Layers: Interaction, Control, Execution, and State

One practical model splits into four logical layers.

### 3.1. Interaction Layer

Where humans or automated systems express intent:

- **Developer portal**: browse catalog, read guidance, pick golden paths via forms.
- **CLI**: run actions from the command line, terminal integrations, and personal scripts.
- **CI/CD automation**: pipelines triggering actions on commits, PRs, or releases.
- **Git/declarative configuration**: changing desired state via pull requests and code reviews.
- **ChatOps or bots**: assisting request creation and tracking status inside collaboration tools.
- **API clients / SDKs**: internal applications consuming capabilities via machine-to-machine contracts.

Channels differ in UX, yet **must never own separate, uncontrolled permissions or policies**.

### 3.2. Control Layer

What the IDP must define cleanly:

- Self-service API or command ingestion contract.
- Authentication and authorization.
- Template registry, profiles, and schema validation.
- Ownership, policies, quotas, and approvals.
- Idempotency, operation IDs, and versioning.
- Workflow orchestration and completion conditions.
- Audits, resource bindings, and queryable state.

**Commands** from portal or CLI should normalize into **canonical intent** processed under shared rules, unless the organization intentionally advertises differing capabilities or permissions.

### 3.3. Execution Layer

Specialized systems executing side effects:

- Git providers and template generation.
- CI build/test, artifact registries, and CD release gates.
- IaC runners for cloud resources.
- GitOps/Kubernetes reconcilers.
- Secret managers, DNS, and service provisioning APIs.
- Workers executing steps with checkpoints and retries.

The IDP must not turn the portal into a worker or force the UI to keep connections open for multi-minute workflows.

### 3.4. State and Observation Layer

Answers "what happened":

- **Operation store** holds request history and execution status of individual runs.
- **Desired state** records what users want the platform to maintain.
- **Observed resource state** comes from cloud/Kubernetes/GitOps.
- **Service catalog** reflects metadata and links, potentially as a read projection.
- **Observability** shows current workload health.

**Yesterday's `SUCCEEDED` operation** does not guarantee a `Healthy` service today. Portal, CLI, and automation must all read from the same authoritative state sources or projections marked with appropriate freshness.

## 4. API-First Diagram Without a Single Entrypoint Bottleneck

~~~mermaid
flowchart TD
    Dev["Developer"] --> Portal["Developer portal"]
    Dev --> CLI["CLI / SDK"]
    Auto["CI / release automation"] --> API["Self-service command API"]
    Portal --> API
    CLI --> API
    Bot["ChatOps / internal bot"] --> API
    Git["Git PR / desired spec"] --> Ingest["Declarative change controller"]
    Ingest --> Policy["Policy + ownership + quota"]
    API --> Policy
    Policy --> Ops["Durable operation / desired-state store"]
    Ops --> Queue["Outbox + queue / workflow trigger"]
    Queue --> Workflow["Workflow workers / orchestrator"]
    Workflow --> Adapters["Provider adapters"]
    Adapters --> Cloud["Git / CI-CD / IaC / cloud APIs"]
    Adapters --> GitOps["GitOps / Kubernetes controller"]
    Cloud --> Observe["Observe + verify"]
    GitOps --> Observe
    Observe --> Ops
    Ops --> Status["Operation status API"]
    Catalog["Catalog + search read model"] --> Query["Query API"]
    Status --> Portal
    Status --> CLI
    Status --> Auto
    Query --> Portal
    Query --> CLI
    Query --> Bot
~~~

The diagram illustrates **API-first** for imperative actions and a **declarative entry point** for Git-driven changes. It is a reference architecture and does not force portal, API, and workers to be separate microservices.

Two important caveats:

1. **Multiple channels do not mean multiple sources of business logic.** Portal, CLI, and pipelines must never implement three independent ways of enforcing quotas.
2. **Multiple channels hitting the same API still fail together if that API breaks.** Achieving real SPOF reduction requires HA design, failure-domain separation, and where needed an independently controlled declarative/recovery path. Having multiple interfaces alone does not create redundancy.

## 5. Choosing Interaction Channels per Journey

Not every task needs portal, CLI, bot, and GitOps support. Choose channels based on **intent, frequency, sensitivity, automation needs, and desired-state lifecycle**.

| Journey | Appropriate Channels | Portal Role | Critical Constraints |
| --- | --- | --- | --- |
| Search services by name/team | Portal, CLI, query API | Visual discovery, docs, owners | Read authorization, freshness |
| View templates and profiles | Portal, CLI, API | Forms and explaining options | Identical versions/schemas across channels |
| Create service skeleton | Portal, CLI, automation as needed | Easy-to-start golden path | Idempotency, ownership |
| Create preview on PR open | CI pipeline, Git events, API | View links/status, manual trigger if needed | Bot identity, TTL, quota |
| Provision staging database | Portal or CLI + async API | Profile guidance, progress | Policy, provider idempotency |
| Change replicas/image in GitOps | Git PR and controller | Track revisions; optionally open PR from UI | Single source of truth, review |
| Deploy to production | CD pipeline, Git PR, API with approval | Track/initiate change | Release gates, audited approvals |
| Approve sensitive actions | Designated approval system/portal | Display request and evidence | Identity and segregation of duties |
| Tear down preview on TTL | Scheduled controller/cleanup workflow | Display status and allow early cancel | Independent of open browsers |
| Inspect operation after outage | API, CLI, portal, operator tooling | Timeline and guidance | Read permissions and consistency |
| Recover stuck workflow | Controlled operator API/CLI | Runbooks and scoped actions | Never blindly re-run `create` |

**The portal is very valuable** for discovery, onboarding, complex guided journeys, and tracking results. Never diminish its value; simply avoid making it the **sole trigger mechanism** for every change.

## 6. Designing the Self-Service API as a Product Contract

### 6.1. An API Needs Clearer Semantics Than Bare Endpoints

An API-first IDP should publish:

- **Action:** create service, provision database, deploy, delete preview, or query catalog.
- **Input schema:** name, team, environment, profile, template ID/version, constraints.
- **Actor context:** authenticated principal, delegation, and client scopes.
- **Idempotency:** key scoped by actor/tenant/action/target and payload hash.
- **Outcome:** synchronous completion vs. asynchronous acceptance.
- **Operation status:** `pending`/`running`/`waiting`/`ready`/`failed`/`needs-attention`, reasons, and links.
- **Completion contract:** which conditions prove the action completed.
- **Error semantics:** validation, policy denial, conflict, rate limit, upstream failure, unknown outcome.
- **Versioning/deprecation:** older clients do not break unexpectedly when portal or templates upgrade.
- **Rate limits/quotas:** protect shared resources and fairness across clients.

### 6.2. Example API Usable from Portal, CLI, or Pipeline

~~~http
POST /v1/services HTTP/1.1
Authorization: Bearer <validated-access-token>
Idempotency-Key: payments-billing-api-staging-v1
Content-Type: application/json

{
  "serviceName": "billing-api",
  "ownerTeam": "payments",
  "template": {
    "id": "http-api",
    "version": "2.3.0"
  },
  "environment": "staging",
  "databaseProfile": "postgres-small"
}
~~~

~~~http
HTTP/1.1 202 Accepted
Location: /v1/operations/op-3a71
Content-Type: application/json

{
  "operationId": "op-3a71",
  "status": "PENDING",
  "target": "payments/billing-api",
  "statusUrl": "/v1/operations/op-3a71"
}
~~~

This example depicts a **hypothetical API contract**. When returning **`202 Accepted`**, the server commits to having durably accepted the intent per system guarantees—**not** that the database or workload is Ready.

If the API cannot commit the operation to reliable storage, **never return `202` just to look successful**. If policy rejects, return an appropriate error code with an actionable reason; never create resources "to test."

### 6.3. Reading Status Is an Independent Capability

~~~http
GET /v1/operations/op-3a71 HTTP/1.1
Authorization: Bearer <validated-access-token>
~~~

~~~json
{
  "operationId": "op-3a71",
  "status": "WAITING_EXTERNAL",
  "currentStep": "wait-database-ready",
  "templateVersion": "http-api@2.3.0",
  "conditions": [
    {"type": "RepositoryCreated", "status": "True"},
    {"type": "DatabaseReady", "status": "False", "reason": "StillProvisioning"},
    {"type": "WorkloadReady", "status": "Unknown"}
  ],
  "lastUpdatedAt": "2026-12-01T10:20:00Z"
}
~~~

Clients may use bounded polling, SSE/WebSockets, or webhook callbacks depending on the product. Status returned to users must enforce **read authorization** and avoid exposing secrets, admin console URLs, or sensitive provider IDs.

### 6.4. OpenAPI, Clients, and Versioned Contracts

An HTTP contract described with OpenAPI or equivalent allows:

- Portal and CLI to share the same input model.
- Generating strongly typed SDKs/clients.
- Running contract tests between clients and backend.
- Managing deprecations before breaking automated clients.
- Publishing error codes and retry semantics once.
- Generating docs and CLI help from shared metadata where suitable.

**Having OpenAPI alone is not enough.** An API built exclusively around frontend browser session cookies with no way to issue tokens for CLIs or service accounts still falls short of a multi-channel self-service capability.

## 7. CLI: A Thin Client, Not a Second Backend

A CLI helps developers work from terminals, integrate with shells, and script actions. Yet the CLI must not carry a duplicate policy/quota engine or store cloud admin credentials locally.

### 7.1. Suggested Usage Flow

~~~bash
# Syntax below is a hypothetical example of a CLI named idp.
idp auth login

idp templates list --environment staging

idp service create \
  --name billing-api \
  --team payments \
  --template http-api@2.3.0 \
  --environment staging \
  --database postgres-small

# CLI outputs operationId: op-3a71.
idp operations get op-3a71

# Wait for terminal state; exit code reflects outcome.
idp operations wait op-3a71 --timeout 15m
~~~

These commands are **pseudo-CLI**, not a real packaged binary. A good CLI offers **JSON output with a stable schema** for scripting alongside human-readable formatting for developers.

~~~bash
# Mode for scripts; avoid parsing human-oriented tables.
idp operations get op-3a71 --output json
~~~

### 7.2. Login and Tokens

A human CLI can use **OIDC Authorization Code + PKCE**, device authorization flows, or organization-supported SSO. Tokens belong in an appropriate credential store with clear expirations, audiences, and scopes.

Never:

- Ask developers to paste cloud administrator keys into the CLI.
- Reuse portal session cookies or saved passwords inside scripts.
- Print tokens to shell logs, command histories, or CI artifacts.
- Infer team/role from user-passed CLI flags instead of verifying on the backend.

The CLI validates inputs locally for better UX, yet **the backend must still re-validate and re-authorize**. If a user runs an older CLI, API versioning must handle it or return a clear upgrade prompt.

### 7.3. The CLI Must Survive Interactive Disconnects

After submitting a create request, the CLI receives the operation ID and can exit. The workflow continues on the server. Developers return later via `get`/`wait`, without needing to keep a terminal process open throughout provisioning.

This is the fundamental difference between **driving an operation** and **executing provisioning directly inside the CLI**.

## 8. CI/CD and Automation Are First-Class IDP Customers

Golden paths can be automated from pull requests or releases. That does not mean pipelines hold permission to do everything a human can click in the portal.

### 8.1. Automation Identity and Authorization

A pipeline should use a **workload identity/service account** with tight scope:

- Only create previews in assigned namespaces/teams.
- Only use approved staging or sandbox profiles.
- Create at most the quota-allowed number of previews.
- Read status only for operations it created.
- Cannot provision production databases or escalate IAM roles by altering payloads.
- Every action ties to repository, commit/PR, run ID, and owner team.

Use CI runner federation to the identity provider to obtain **short-lived tokens** where supported, instead of static, broad-privilege API keys.

### 8.2. Example Pipeline Calling Capability API

~~~yaml
# Pseudo-pipeline: not config for a specific CI product.
name: preview-on-pull-request
trigger:
  event: pull_request
steps:
  - verify_repository_and_team:
      source: trusted_repository_context
  - request_preview:
      api: POST /v1/preview-environments
      auth: workload-identity
      input:
        repository: payments/billing-api
        revision: verified-pr-commit
        environment: preview
        ttlHours: 72
      idempotencyScope: repository-pr-revision
  - await_operation:
      api: GET /v1/operations/{operationId}
      timeoutMinutes: 20
  - publish_preview_link:
      when: SUCCEEDED
~~~

**This is an illustrative config.** In real deployments, PR webhooks must verify source authenticity, repository state, and trigger permissions; accepting parameters straight from unverified payloads risks provisioning resources against policy.

### 8.3. Event-Driven Must Never Replace Guardrails

On events like `pull_request_opened`, `release_created`, or `repository_archived`, automation may request resource creation/cleanup. Yet the IDP must still maintain:

1. Deduplication by event ID or semantic key.
2. Idempotency by logical resource ID.
3. Permissions for bot, repository, environment, and team.
4. Quotas and cost budgets.
5. Checkpoints and operation states.
6. Conditions handling late or replayed events.
7. Inspection, cancellation, and audit paths for authorized humans.

Lacking a web screen does not exempt a bot from policy checks.

## 9. GitOps and Declarative Workflows: Another Change Path

For apps and infrastructure already managed via **desired state** in Git, having developers open pull requests to edit manifests can feel more natural than filling out portal forms repeatedly.

### 9.1. Source of Truth and Write Boundaries

Suppose a team wants to scale replicas from 2 to 3:

- **GitOps path:** edit manifest/values in Git, open PR, pass policy and approval, merge; controller reconciles.
- **Portal path:** portal opens **a PR changing desired config** or calls an authorized API updating the same desired source.
- **CLI path:** CLI opens the PR or calls the same API.

**Never** have the portal directly patch a GitOps-owned Deployment while Git still says `replicas=2`. GitOps will overwrite the change, creating an oscillating loop.

### 9.2. Diagram: Two Entrypoints, One Desired State

~~~mermaid
flowchart TD
    User["Developer"] --> Portal["Portal: Change replicas"]
    User --> PR["Git PR: Change replicas"]
    Portal --> Change["IDP change request / PR generator"]
    Change --> Review["Versioned Git desired config + review"]
    PR --> Review
    Review --> Gates["Policy/approval gates"]
    Gates --> Merge["Merge approved revision"]
    Merge --> Ctrl["GitOps reconciler"]
    Ctrl --> Actual["Kubernetes actual state"]
    Actual --> Condition["Observed revision + Ready/Degraded"]
    Condition --> Status["IDP query / status"]
    Status --> Portal
    Status --> CLI["CLI / automation"]
~~~

In the diagram, **Git** is the authoritative desired state. If an organization uses a configuration API as authority and exports to Git, reverse the write path; never declare two co-equal authorities just to support multiple interfaces.

### 9.3. A Merged PR Does Not Mean a Ready Resource

An approved PR means desired config changed. The controller may not have fetched the revision yet, resources may still be rolling out, or the app may fail readiness.

Separate status clearly:

- **Proposed:** PR created.
- **Approved/Merged:** desired revision accepted.
- **Synced/Applied:** controller reconciled matching revision.
- **Ready/Verified:** operational conditions per contract satisfied.
- **Degraded/Unknown:** error occurred or lacking fresh evidence.

Portal and CLI must display identical semantics—never write `"deployed"` upon a merge event alone.

### 9.4. When Not to Force GitOps onto Every Action

Not every request fits Git representation:

- A service search query does not need a PR.
- Initial repository creation typically needs an API or job.
- Sensitive HR/organizational approvals may belong in a dedicated approval system.
- Tasks carrying secrets must never commit raw secret values into Git.
- Urgent incident cleanups may require a specially authorized workflow with audits.

GitOps is **a declarative control path for scoped managed resources**, not a replacement for every API.

## 10. Durable Workflows: No Need for Users to Keep the Portal Open

To keep the portal from becoming the sole execution point, long-running work must be persisted independently of HTTP requests, browser lifecycles, and CLIs.

### 10.1. Intake and Execution Cycle

~~~mermaid
sequenceDiagram
    actor Dev as Developer
    participant Client as Portal / CLI / automation
    participant API as Self-service API
    participant DB as Operation DB + outbox
    participant Queue as Durable queue
    participant WF as Workflow worker
    participant Provider as Git / IaC / Cloud
    participant Observer as Verification

    Dev->>Client: Create service
    Client->>API: POST with identity + idempotency key
    API->>API: AuthN/AuthZ + template validation + policy
    API->>DB: Commit operation PENDING + outbox event
    API-->>Client: 202 + operation ID
    DB-->>Queue: Durable work event
    Queue->>WF: Deliver operation, may repeat
    WF->>DB: Claim operation + checkpoint
    WF->>Provider: Ensure resources by stable logical ID
    Provider-->>WF: External IDs + remote phases
    WF->>DB: Save bindings and progress
    WF->>Observer: Verify desired revision and readiness
    Observer-->>WF: Ready / pending / failed
    WF->>DB: SUCCEEDED / FAILED / NEEDS_ATTENTION
    Note over Client,WF: Browser or CLI can exit without canceling the operation
    Client->>API: GET /operations/{id}
    API->>DB: Authorize and fetch status
    DB-->>API: Current operation
    API-->>Client: Progress / safe outputs / reason
~~~

A backend workflow can continue after the user closes the browser. Yet **"background worker" is not enough** if state sits only in memory or queues lack durability. Verify:

- Operation is committed before the API returns accepted.
- Recovery exists if DB commit succeeds before queue publish (**transactional outbox** or equivalent).
- Workers have step checkpoints, leases/concurrency controls, and external resource bindings.
- Duplicate messages remain safe.
- Provider timeouts after side effects do not trigger blind duplicate `create` calls.
- Terminal or `NEEDS_ATTENTION` states have clear owners/runbooks.
- Status API operates independently of portal sessions.

### 10.2. Separating Accepted, Created, and Verified

| Milestone | What Is Proven | Cannot Yet Conclude |
| --- | --- | --- |
| `202 Accepted` | Operation durably accepted per contract | Resource created |
| Provider accepted | Target system received command | Resource Ready |
| Resource exists | External ID found | App can use the resource |
| Desired config applied | Revision applied per tool | Runtime is healthy |
| Ready condition | Resource met defined readiness | All business transactions always succeed |
| Smoke test passed | Tested usage path works | Long-term runtime SLOs guaranteed |

Whether initiated via portal, CLI, or automation, **completion contracts must stay uniform**. Never report Ready earlier in the portal than in pipelines just for snappier UX.

## 11. Cross-Channel Idempotency: Retries Must Not Create Duplicates

Multiple channels raise duplication risk: a developer clicks Create in the portal, runs the CLI for the same name, and a pipeline triggers from a pull request. The IDP must define **semantic identifiers** for resources and actions.

### 11.1. Three Layers of Deduplication

1. **Client request idempotency:** same key within defined scope + same payload returns the same logical operation/outcome; same key with different payload returns conflict.
2. **Operation/step idempotency:** queues can redeliver and workers restart; checkpoints, leases, and state transitions guard against duplicate execution.
3. **Provider resource idempotency:** logical IDs, external IDs, provider request tokens, and ownership checks prior to creation.

A **client-supplied idempotency key** does not cover every case: portal and CLI might send two different keys requesting the exact same resource. Therefore, enforce **uniqueness/claims on the logical target** such as `team/service/environment` alongside conflict/update policies.

### 11.2. Logical Resource Identifiers

~~~yaml
# Illustrative logical identifier, cloud-provider independent.
logicalResourceId: payments/billing-api/staging/postgres
action: ensure
desiredProfile: postgres-small
ownerTeam: payments
environment: staging
desiredRevision: rev-12
~~~

Workflow stores the provider binding:

~~~json
{
  "logicalResourceId": "payments/billing-api/staging/postgres",
  "operationId": "op-3a71",
  "provider": "managed-db",
  "externalResourceId": "db-481",
  "phase": "PROVISIONING"
}
~~~

If a provider create times out, the worker **looks up the resource by external/logical ID and owner before retrying create**. When state remains unknown, report `UNKNOWN_OUTCOME`/`NEEDS_ATTENTION`; never spin up a second database just because the client switched from portal to CLI.

### 11.3. Same Name, Different Owner

Never assume a namespace, repository, or database sharing a name belongs to the current action. Verify owner/team, account, environment, and resource tags/bindings. Avoid dangerous `"create or overwrite"` behavior keyed solely by name.

## 12. Identity and Policy Must Stay Consistent Across Channels

Each channel authenticates differently, yet **permission to execute actions** must be evaluated at the control plane or authoritative decision points.

### 12.1. Classifying Principals

| Channel / Subject | Typical Identity Type | Appropriate Permissions |
| --- | --- | --- |
| Portal | Interactive user via SSO/OIDC | Execute actions granted by team/role |
| Personal CLI | User token via appropriate SSO flow | Same as user rights, with proper audience/scope |
| CI runner | Workload identity / service principal | Preview/staging within specific repo/team |
| ChatOps bot | Bot identity + verified requester context | Create requests or delegated authorized actions |
| GitOps controller | Controller workload identity | Reconcile resources within assigned scope |
| IDP workflow worker | Per-job/provider service identity | Execute policy-approved side effects |
| Application runtime | Runtime workload identity | Access required dependencies/data; no admin provisioning |

Never allow automation to impersonate a developer simply by putting a username in a payload. If an action is **delegated on behalf of a user**, enforce a delegation model and audit both **`actor`** and **`on-behalf-of` subject**.

### 12.2. Where Are Policies Enforced?

**The portal may hide the production button**, yet that is solely UX. The backend must check:

- Does the user/bot belong to the owner team or authorized scope?
- Are the template/profile/environment permitted?
- Are quotas and budgets sufficient, with atomic reservation?
- Does the action require approval?
- Who currently owns the target resource?
- Are permissions still valid before risky steps after waiting?
- Do provider/runner IAM policies constrain scope consistently?

If the backend skips checks assuming "only the portal calls this API," CLIs and automation easily become bypass vectors. **Defense in depth** demands policy at command ingress and actual provider permissions.

### 12.3. Differences Between Interactive Users and Workload Automation

Some actions may allow only interactive human approval, while automation can still **submit requests awaiting approval**. Clearly define:

- Can a bot create requests, or auto-approve them?
- Must requester and approver be distinct people?
- Do tokens carry expirations and workload/repository bindings?
- When a CI job runs from an untrusted repository fork, are credentials withheld from the pipeline?
- Are bot quotas counted per repo, team, or environment?
- Are staging and production boundaries strict?

**Never copy browser sessions into CI**, and never leave broad credentials in source repositories or CI logs.

## 13. Multiple Channels, One Policy Model, and One Service Catalog

A multi-channel IDP still needs **shared discoverability**. The service catalog and template registry help all clients understand entities, owners, valid options, and outcome links.

### 13.1. Templates Must Be Independent of Rendering

A golden path can declare:

~~~yaml
# Illustrative action definition in the template registry.
id: http-api
version: 2.3.0
displayName: Create HTTP API
inputs:
  serviceName:
    type: string
    required: true
  ownerTeam:
    type: verified-team-reference
    required: true
  environment:
    type: enum
    values: [development, staging]
  databaseProfile:
    type: enum
    values: [none, postgres-small]
requires:
  - owner-policy-check
  - quota-reservation
steps:
  - create-repository
  - create-runtime-resources
  - verify-readiness
completion:
  conditions: [RepositoryCreated, WorkloadReady]
~~~

From the same registry:

- Portal renders forms and option descriptions.
- CLI pulls schema to validate inputs and generate help/completion.
- API re-validates and pins template version in operations.
- Pipelines invoke actions matching the schema/version.
- Docs explain golden paths without maintaining a separate rulebook.

Not all UIs need auto-generation from YAML; **the source of truth for inputs and policies** must be singular, while each channel tailors presentation.

### 13.2. Never Let Channels Build Separate Catalogs

If the portal reads service owners from Git, CLI from an old SQL table, and automation from unstandardized branch metadata, actions may accept conflicting owners. Build a **shared query API/read model** returning source/freshness where needed, while **never relying on stale caches** for permission-sensitive decisions.

### 13.3. Developer Experience Remains One Product

Portal, CLI, and automation should align on:

- Action names, resource/profile names, versions, and completion criteria.
- Error codes, statuses, and how to find runbooks.
- Operation IDs and correlation IDs.
- Read permissions on outputs and resource links.
- Retry/cancel policies.
- Documentation and onboarding.
- Feedback and bug-reporting channels.

UX differences across channels make sense; **unexplained semantic differences** are the problem.

## 14. Portal Outage: What Must Keep Working?

A crucial test simulates the portal frontend going down while the IDP backend remains healthy.

### 14.1. Capability Availability Levels

| Failing Component | Can Continue | May Be Impacted | Condition for Safety |
| --- | --- | --- | --- |
| Portal static frontend | CLI/API and accepted workflows | Forms, visual service discovery | Backend and auth remain independent |
| Portal BFF/proxy | Direct CLI API if supported path exists | Calls routed through shared BFF | Auth, routing, audience still work |
| Service search index | Operation API and creates if policy doesn't depend on index | Searching and browsing catalog | Query authority for sensitive actions |
| Self-service API | Already-accepted workers; independent GitOps controllers | New requests from portal/CLI | Operation store and queue/workers healthy |
| Operation DB | Runtime apps and some read-only queries | Acceptance/status/resume | Never return `202` when unable to commit |
| Workflow queue | Read catalog/status; bounded intake if outbox durable | New/backlogged provisioning | Bounded backlog, recoverable dispatcher |
| Identity/policy authority | Certain read-only queries per policy | Sensitive side effects | Never fail open lacking permission proof |
| GitOps controller | Existing runtimes may continue | Desired revision rollouts/self-healing | Actual workload and cluster behavior |
| Cloud provider API | Existing runtimes may continue | Creating/updating cloud resources | Never assume all cloud services stay unaffected |

Impacts in the table are **possibilities**, not SLAs of a specific system. Portal and API may sit behind shared ingress/certificates/DNS; if that shared dependency drops, CLI calls to the API also fail.

### 14.2. Graceful Degradation with Honest UX

A sound design can:

- Publish status pages or alerts via channels independent of the main frontend.
- Allow developers to use **officially supported** CLI/API paths when only the UI breaks.
- Keep processing durably accepted operations.
- Serve cached catalog reads marked stale where data and permissions allow.
- Block sensitive auto-deployments when policies cannot be evaluated.
- Surface operations with `UNKNOWN_OUTCOME` and instruct users **not to blindly resubmit**.
- Provide runbook links for operations teams and service-specific status.

Never keep a "Create New" button looking normal if the backend cannot commit operations. Degradation must distinguish **read-only**, **accepted for later**, and **blocked**.

## 15. Avoiding Turning the Central API into a New SPOF

Separating the portal from the API is step one, yet there is a risk of building a gateway/backend where **every entrypoint depends on one single endpoint and database**. Portal, CLI, and pipelines all stop when that API breaks.

### 15.1. Distinguish Channel Redundancy from Execution Resilience

- **Channel redundancy:** multiple ways to invoke capabilities (web, CLI, automation).
- **API/control plane resilience:** command ingress, policy, operation store, and workers have HA/DR and safe retries.
- **Execution resilience:** provider adapters, queues, workflows, and GitOps continue or recover from faults.
- **Independent declarative path:** certain desired changes reconcile directly from Git/approved sources without requiring the portal online.
- **Runtime independence:** running apps do not need the IDP portal/API per business request.

Only combining layers aligned with product needs truly shrinks blast radius.

### 15.2. Separating Failure Domains

| Risk Source | How to Reduce Coupling |
| --- | --- |
| Broken portal frontend deploy | Separate frontend/static delivery from API/workers; canary rollback |
| API instance crash | Replicas, health routing, timeouts, and load shedding |
| Operation DB failure | HA, backups/restores, safe schema migrations, RTO/RPO |
| Queue/broker failure | Durable outbox, broker HA, backlog caps, and recovery |
| Worker pool flooded by jobs | Partition/bulkhead by provider, environment, or action type |
| Shared credential revoked | Scoped workload identities, staged rotation, and alerts |
| Shared GitOps/controller failure | Scope by cluster/environment, version pinning/canaries |
| Policy data unavailable | Fail closed on sensitive actions; safe read-only |
| One tenant floods requests | Quotas, rate limits, scoped fair scheduling |
| One cloud provider outage | Isolate adapters, retry budgets, no reckless fallback resources |

**Adding a direct cloud-admin bypass script** is not a reliable HA strategy: it breaks ownership, quotas, and audits, making recovery worse.

## 16. Operator APIs, Recovery, and Break-Glass: Controlled Escape Hatches

When the portal is down, the platform team may need to recover an operation or ship a production fix. Yet "taking an alternate path" must distinguish **recovery capabilities** from **ungoverned bypasses**.

### 16.1. Official Operator Actions

A dedicated operator API/CLI can provide:

- Inspect operation details under authorization.
- Reconcile state between operations and provider resources.
- Resume from checkpoints after fixing config/provider issues.
- Pause/disable a harmful golden path.
- Cancel operations when state allows safe cancellation.
- Mark orphaned resources and request approved cleanup.
- Retry a proven-idempotent step without blindly re-running the whole chain.
- Read audits/correlations and link logs/runbooks.

These actions require **strict RBAC, recorded reasons, audits, and concurrency guards**, and should be tested ahead of incidents.

### 16.2. Break-Glass Does Not Mean "Drop All Policies"

A **break-glass path** lets a designated team take emergency action when the primary control plane is unavailable. Design requirements:

1. Specific purpose, resource scope, environment, and expiration.
2. Controlled, appropriately independent emergency principal.
3. Approval conditions or escalation workflow.
4. Short-lived credentials and least privilege.
5. Audit trail outside the failing primary path if needed.
6. Execution guidance and post-incident desired/resource state reconciliation.
7. Post-incident review, credential revocation, and reporting.

**Example:** during a production incident, a team may execute an approved rollback via CD/GitOps controls decoupled from the portal frontend. Afterward, Git desired state and operation audits must be updated so controllers do not unexpectedly overwrite it or leave prolonged drift.

### 16.3. Do Not Lose the Source of Truth

If an operator directly patches a GitOps-owned Deployment, record an **emergency override** and plan to bring Git back in sync. If someone edits an IaC-managed database profile in the cloud console, reconcile drift and state. Emergency hatches must never harden into a permanent second configuration source.

## 17. Observability: Measuring Portal Independence by Real Outcomes

An IDP measuring only portal page views undercounts self-service via CLI/automation. Conversely, high API request volume does not prove a good experience if operations stall or developers open support tickets.

### 17.1. Technical Metrics

| Category | Metrics | What It Answers |
| --- | --- | --- |
| API commands | Accepted request rate, p95 latency, errors, policy denials | Does the capability accept requests safely? |
| Operations | Completion rate, submit-to-ready, stuck age | Are resources created and verified? |
| Cross-channel | Actions by portal/CLI/CI/Git entrypoint | Is the platform locked to the portal? |
| Idempotency | Duplicate suppressions, conflicts, unknown outcomes | Do multi-channel entries cause duplicate resources? |
| Workflows | Queue age, step retries, provider errors | Ability to continue after clients disconnect |
| Availability | Portal-only outages vs. API/workflow outages | How much does UI failure impact capabilities? |
| Recovery | Resume success, operator action audits, RTO/RPO drills | Can you recover without faulty side effects? |
| GitOps | Convergence lag, observed generation drift | Is the declarative path independent and reliable? |
| Security | Auth failures, unauthorized actions, policy bypass attempts | Do channels enforce uniform guardrails? |
| Developer experience | Time-to-first-deploy, ticket rate, abandonment, satisfaction | Do golden paths reduce manual work? |

### 17.2. Avoid One-Dimensional Metric Optimization

For instance, **"80% of actions from API/CLI"** is not automatically good: new developers may genuinely benefit from the portal, while automated pipelines run high volumes of small operations. Measure **user journeys**, reliability, and time to results.

Separate SLOs can be defined:

- **Command API acceptance:** valid actions durably accepted within latency bounds.
- **Provisioning completion:** share of operations reaching Ready within committed times.
- **Read capability:** catalog/operation lookups authorized under defined conditions.
- **Control plane recovery:** restoring command processing after outages.
- **Declarative convergence:** desired revisions applied and accurately observed.

SLO figures must derive from real data rather than imposing one threshold across repository creation, managed databases, and production deployments.

### 17.3. Cross-Channel Auditing

Every operation should retain:

- Actor: user/service account, and `on-behalf-of` when applicable.
- Channel: portal, CLI, CI, Git event, ChatOps.
- Target: service ID, team, environment.
- Input digest, template version, policy/approval decisions.
- Idempotency scope/key and correlation ID.
- Workflow step IDs, external resource bindings, and outcomes.
- Completion conditions, timings, and partial failure states.
- Operator interventions if any.

Never log access tokens, API keys, passwords, secret payloads, or unnecessary personal data in audits. **Channel is investigative metadata**, never a standalone authorization grant.

## 18. Designing Consistent Channel Experiences Without Forced Identicality

A common mistake when adding CLI/automation is trying to mirror the portal step-by-step. Channels should be **consistent in contract**, not identical in interface.

### 18.1. What Should Be Shared

- Resource names, profile enums, template versions.
- Permission and quota constraints.
- Operation lifecycles and error codes.
- Logical resource IDs and completion contracts.
- Authorized API status/links.
- Support contacts, runbooks, and docs.
- Deletion/cleanup policies.

### 18.2. What Can Differ by Channel

| Channel | UX Priorities |
| --- | --- |
| Portal | Discovery, explanatory forms, progress timelines, visual approvals |
| CLI | Concise commands, JSON output, exit codes, scripting, status waiting |
| CI/CD | Non-interactive auth, retries/dedup, machine-readable artifacts |
| Git PR | Reviews, diffs, desired state/version history |
| ChatOps | Short actions, confirmations, operation links, minimal sensitive data |
| Operator tooling | Detailed errors, elevated permissions, and strong audits |

### 18.3. Designing Actionable Errors

Errors from every channel should share stable codes, reasons, and next steps. Example:

~~~json
{
  "error": {
    "code": "TEAM_QUOTA_EXCEEDED",
    "message": "Team payments has exhausted its staging database quota.",
    "retryable": false,
    "action": "request-quota-increase",
    "documentationRef": "docs/quota/staging"
  },
  "correlationId": "corr-392"
}
~~~

Portal can render a "Request quota" button; CLI prints the message and exits with a suitable code; pipelines mark the job stopped with the cause. **No channel may bypass quota** to force completion.

## 19. Migration Roadmap from Portal-Only to Capability-First

An IDP with a large existing portal does not need an immediate full rewrite. Convert golden path by golden path.

### Phase 1: Map Business Logic

- List actions that currently run only via UI.
- Identify inputs, owners, policies, side effects, and completion conditions.
- Separate pure UX validation from mandatory backend validation.
- Flag frontend code calling providers directly or making authorization decisions.
- Pick one high-value, moderate-risk action, such as creating staging repositories.

### Phase 2: Standardize Backend Contracts

- Move business rules into the API/policy service or authoritative systems.
- Persist operations/desired specs prior to side effects.
- Design idempotency and status APIs.
- Decouple workers/provider adapters from HTTP handlers.
- Persist resource bindings, retries, and failure states.

### Phase 3: Make Portal a Client of the API

- Refactor forms to call the documented API and receive operation IDs.
- Use the status API to render progress.
- Remove dependence on open browser tabs/state for running tasks.
- Ensure refreshing or re-logging in still tracks operations.
- Run contract tests per template version.

### Phase 4: Open Controlled CLI and Automation

- Publish OpenAPI/SDKs or an official CLI.
- Support both user logins and separate workload identities.
- Add CI/PR event integration for one golden path needing automation.
- Keep quotas, policies, ownership, and audits identical to the portal.
- Measure duplicate requests, retries, submit-to-ready, and DevEx.

### Phase 5: Reduce Risk on Portal and Shared Dependencies

- Roll out via canaries/feature flags per team/environment.
- Separate frontend/API/worker failure domains where justified.
- Add operator tooling for resume/reconcile.
- Run portal outage and workflow restart game days.
- Update runbooks and document valid alternative paths.

### Maturity Decision Table

| Level | Achieved Capabilities | Remaining Gaps to Address |
| --- | --- | --- |
| M0: Portal-only | Developers have forms and create buttons | No reliable automation or recovery |
| M1: Backend command API | Server-side business logic with auth | May still run synchronously in HTTP handlers |
| M2: Durable operations | Async jobs, status, retries/checkpoints | Supports portal well; lacks CLI/workload auth |
| M3: Multi-channel | Portal, CLI, automation share contracts | API/control plane may still be a SPOF |
| M4: Resilient control plane | HA/DR, proper declarative paths, bulkheads, operator recovery | Needs ongoing SLO tracking and drills |

This is an **illustrative internal assessment model**, not a formal rating scale from a standards body.

## 20. Verify with Tests Instead of Counting Interfaces

An IDP with a CLI can still be portal-dependent if the CLI hits a non-independent backend-for-frontend, relies on portal cookies, or ties job progress to a browser session. Verify with tests.

### 20.1. Acceptance Test Suite

| Scenario | Expected Outcome |
| --- | --- |
| Portal frontend shut down while command API healthy | CLI/API still executes permitted actions |
| Browser closed immediately after `202` | Workflow continues; operation status remains queryable |
| User double-clicks create | Zero duplicate resources for same semantic request |
| Portal and CLI create same target | Backend detects conflict/dedups by resource scope |
| CI token scoped only to previews | Cannot create production DB even by modifying payload |
| Old CLI sends unsupported enum | API returns clear contract error or handles compatibility |
| Policy service unavailable | Sensitive write actions halt safely |
| Catalog search lags | Accepted operation still readable via status API |
| Queue delivers duplicate message | Workers do not duplicate resources |
| Provider times out after create | Observe-before-create preserves unknown outcome |
| Git desired revision changes | GitOps reconciles even with portal down |
| Portal wants to edit GitOps-owned field | Change routes through authoritative Git/config path |
| Operator resumes workflow | Only needed steps resume from checkpoint |
| API gateway fails | Assess impact across all channels; never assume CLI survives |
| Break-glass invoked | Scoped, approved, reasoned, audited, and post-reviewed |
| TTL preview cleanup | Cleanup runs even with zero logged-in users |
| One tenant floods preview jobs | Production workflows stay within acceptable bounds |
| Stale data/projections | UI advertises freshness; backend policy checks authority |

### 20.2. Game Day: "Portal Down During Peak Hours"

**Hypothesis:** if the portal frontend is unavailable for 30 minutes in a test environment, already-accepted operations continue progressing, official CLI/API paths still serve valid actions, and zero duplicate resources appear.

Drill steps:

1. Pick test accounts and non-production services with zero real data; notify relevant teams.
2. Submit an operation from the portal and record its operation ID.
3. Simulate frontend outage or route UI to an error page **without stopping the backend API**.
4. Use authenticated CLI/API to read that operation and submit another staging action.
5. Resend the request with the same idempotency key and try sending from another channel targeting the same resource.
6. Observe queues, workers, databases, and provider resource IDs.
7. Restore the portal and confirm consistent state.
8. Verify audits and confirm zero orphaned resources remain.

**Abort criteria:** any unintended impact to data, production runtimes, quotas, or permissions; signs of duplicate resources or policy bypasses. Never inject production faults without formal approval.

**Scope limit of this drill:** it only proves **frontend** fault tolerance—not that the API or operation database has HA. Run separate game days per failure domain.

## 21. Case Study: Preview Environments Without Anyone Opening the Portal

### 21.1. Context

A company has 25 teams and a single-portal IDP. A developer opens a pull request for **`billing-api`**, then must open the portal, pick their team and PR, and click **Create Preview**. The preview includes a namespace, trial database, Deployment, DNS/TLS, and URL, auto-cleaned after **72 hours**. At most **3 active previews per team** are permitted.

When the portal frontend breaks, developers cannot create previews even though CI/CD, Kubernetes, and cloud providers are up. One team proposes writing a script calling cloud APIs directly with an admin key to bypass the portal.

### 21.2. Design Tasks

1. Diagram an architecture letting **portal, CLI, and CI pipelines** share one preview-creation capability.
2. Define requests/responses and **operation lifecycle** including `PENDING`, `RUNNING`, `WAITING_EXTERNAL`, `SUCCEEDED`, `FAILED`, and `NEEDS_ATTENTION`.
3. Choose **logical resource IDs** from repository, pull request, and environment. Propose an idempotency scope so one PR never creates two previews.
4. Design authentication for CLI users and CI bots, restricting bots solely to preview profiles.
5. Design atomic quota reservations when two PRs compete for the third slot.
6. Define completion conditions: `DatabaseReady`, `WorkloadReady`, `DNSReady`, `TLSReady`, and `SmokeTestPassed`.
7. Decide whether desired config is managed by GitOps or direct workflow, assigning explicit ownership for Deployment fields.
8. Design portal-independent TTL cleanup checking retention/ownership before deletion.
9. Handle provider timeouts after DB creation and duplicate/late PR events.
10. Define status lookup from portal/CLI/pipelines when the frontend is down.
11. Build a security matrix: untrusted PR forks, leaked bot tokens, non-team users, exhausted quotas.
12. Choose technical and developer experience metrics to verify improvement.

### 21.3. Reference Solution

A viable design:

- **Self-service API** accepts authenticated requests and normalizes resource IDs by team/repository/PR. Never trust client-supplied `ownerTeam` or PR context alone.
- **Policy engine** checks user/bot permissions, preview profile, environment, and quota. Quota reservation uses appropriate transactions/atomic primitives.
- **Operation store + outbox** persists requests durably and triggers workflows; API returns `202` with operation ID.
- **CI automation** uses short-lived workload identity bound to repository/PR—never session cookies or cloud admin keys.
- **Workflow** creates namespace/DB/DNS by logical ID, persists external IDs/checkpoints, and awaits provider Ready; deployments use GitOps if Git owns desired state.
- **Observer** verifies DNS/TLS/Deployment and smoke tests, marking `SUCCEEDED` only when the completion contract holds.
- **Portal/CLI/CI** read status API and resource links per permissions; portal plays no role during worker execution.
- **TTL controller/cleanup job** auto-cleans previews after 72 hours per owner/retention; alerts if cleanup stalls and releases quota upon evidence.
- **Failure handling** uses observe-before-retry, event dedup, retry budgets, and `NEEDS_ATTENTION` when provider status is unclear.
- **Metrics** include submit-to-ready, completion rate, preview reuse/dedup rate, cleanup lag, policy denials, support ticket rate, and developer wait time for previews.

**Never use an admin-key bypass script skipping the IDP** just to create an alternate path. That creates an ungoverned provisioning backend lacking the same policies, quotas, and audits, making blast radius impossible to control.

### 21.4. Evaluate the Design with Three Questions

- If the portal disappears from the diagram, **who continues accepting intent and running operations**?
- If a user switches from portal to CLI, **do outcomes, permissions, and resource IDs stay identical**?
- If both portal and API fail, **which controllers/workloads remain independent**, and is there an official, controlled recovery path?

A design answering all three resists "portal-only dependency" far better than merely bolting on a second interface.

## 22. Pre-Release Architectural Checklist for Golden Paths

1. **Capability definition:** do create/update/delete actions have UI-independent contracts?
2. **Channels:** which actions must portal, CLI, and Git/CI automation support, with official docs?
3. **Authentication:** do interactive users and workload automation use appropriate token mechanisms?
4. **Authorization:** are policies/quotas/owners enforced at backend and targets, not just frontend?
5. **Template schema:** single versioned source for inputs, defaults, and completion conditions?
6. **API semantics:** distinguish accepted, created, applied, ready, and verified?
7. **Durable operations:** committed prior to `202`, with outbox and checkpoints?
8. **Idempotency:** same requests, cross-channel same targets, and provider timeouts free of duplicates?
9. **Status interface:** can disconnected clients still query operations and error reasons?
10. **Declarative ownership:** do portal and GitOps write to authoritative desired state cleanly?
11. **Background lifecycle:** cleanup/rotation/reconciliation independent of browser sessions?
12. **Security:** bot identities, CI forks, secret scopes, break-glass, and audits controlled?
13. **Failure domains:** portal outages, API outages, queue outages, and runtimes separated?
14. **Graceful degradation:** read-only/paused/unknown surfaced honestly?
15. **Operator recovery:** safe resume, reconcile, cancel, and runbooks ready?
16. **Consistency:** stale search/catalog never grants permissions or creates wrong resources?
17. **Observability:** every channel links to operation IDs, logs, resources, and completion evidence?
18. **DevEx:** time-to-ready, time-to-first-deploy, ticket rate, and portal/CLI usefulness measured?
19. **Contract tests:** do CLIs/automation keep working compatibly across UI/API upgrades?
20. **Game days:** tested frontend loss, client disconnects, and cross-channel retries?

## 23. Summary

An **Internal Developer Platform** with a polished developer portal is not automatically a reliable self-service platform. If every action must travel through one screen, one browser login session, or one frontend handler, the portal becomes **a bottleneck for automation, resilience, and developer experience**.

The right architectural direction is **decoupling capabilities and policies from the interface**: the portal is one client; CLI, CI/CD, GitOps, and automation are first-class interaction paths; the self-service API, operation store, and workflows maintain shared semantics; provider adapters execute side effects; and controllers/observers drive actual state to verifiable outcomes.

Crucially, **never trade a portal-only dependency for dangerous bypass paths**. The platform still needs authoritative data sources, clear identities and permissions, consistent quotas, durable operation states, deduplication, cross-channel audits, and recovery plans when shared backends fail.

When these principles are applied, developers can **discover through the portal, act via CLI, automate previews from CI, change desired state via Git, and track outcomes in any suitable channel**. The IDP operates as **one cohesive internal product**, rather than a collection of buttons requiring a human to keep a browser tab open.
