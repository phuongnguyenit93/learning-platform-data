# Choosing Portal, CLI, API, and Git-Based Flows by User Journey

## 1. The Design Problem: One Platform, Multiple Ways to Interact

An **Internal Developer Platform (IDP)** is an internal product that helps development teams self-discover services, scaffold applications from templates, request resources, deploy, and operate along standardized paths (*golden paths*). When designing a **self-service interface**, the question is not just "should we build a portal or a CLI?" but rather: **at this point in the journey, how does the user need to interact to complete the job quickly, safely, and verifiably?**

A developer who just joined the team may want to choose a template in a visual interface. Someone already familiar with the platform wants to create an environment with a single CLI command. A pipeline needs to call an API automatically. A production configuration change needs to be reviewed via a pull request (PR) and synchronized through Git. All four cases must use the same service catalog, resource model, authorization, policies, and processing status.

**Core principle:** portal, CLI, API, and Git are **interaction channels** into the same platform capabilities, not four separate systems with different rules. An action can start in one channel and continue in another without losing context.

After this lesson, readers will be able to:

1. Distinguish the capabilities, limitations, and use cases of the four self-service channels.
2. Choose an interface based on the user journey, repeatability, automation needs, and change-control level.
3. Design a unified request contract across portal, CLI, API, and Git.
4. Organize approval flows, GitOps, policy enforcement, and clear progress feedback.
5. Evaluate developer experience using metrics tied to real outcomes.

## 2. Understanding the Proper Role of Each Channel

| Channel | Key Experience | Best Suited When | Common Design Risks |
| --- | --- | --- | --- |
| **Portal** | Exploring the service catalog, reading guides, selecting templates, entering validated inputs, and tracking progress | New users, infrequent tasks, multi-choice workflows, or tasks needing explanation | Forms that are too long, no status after clicking submit, requiring manual steps across many screens |
| **CLI** | Fast interaction in the terminal, composable commands, and reuse in scripts | Developers performing repetitive actions, needing fast feedback, preferring IDE/terminal workflows | Hard-to-remember syntax, hard-to-parse output, CLI supporting proprietary features missing from portal/API |
| **API** | Machine-readable contract, integration with CI/CD, bots, and internal systems | Automation, workflow integration, creating many requests, programmatic status checks | API lacking idempotency, difficult versioning, weak authorization, or asynchronous operations without tracking |
| **Git + PR** | Describing desired state, diff, review, history, pre-merge checks, and rollback via commit | Long-lived configuration changes, infrastructure declarations, policies, or deployments needing review | Scattered config, PRs lacking impact explanation, two sources of truth, no visibility into deployment outcome after merge |

There is no universal ranking like "portal is better than CLI." The right choice depends on **work context**:

- **Discovering and learning how to use the platform:** the portal exposes supported capabilities, owners, and documentation.
- **Fast, repetitive actions:** the CLI reduces steps and makes commands easy to save.
- **System calling system:** the API fits integrations with explicit authentication and error handling.
- **Declarative changes needing review and history:** Git + PR enables review and state synchronization.
- **Combined workflows:** the portal can open a PR; the CLI can call the API; the API can create a request in Git; the Git controller can report status back to the portal.

### Simple Decision Tree

~~~mermaid
flowchart TD
    A["User needs to perform a task"] --> B{"Long-lived config change needing review?"}
    B -- "Yes" --> G["Git + PR"]
    B -- "No" --> C{"Called automatically by another system?"}
    C -- "Yes" --> D["API"]
    C -- "No" --> E{"Repetitive task or already in terminal?"}
    E -- "Yes" --> F["CLI"]
    E -- "No" --> P["Portal"]
    G --> H["Shared auth, policy, orchestration, and status"]
    D --> H
    F --> H
    P --> H
~~~

This tree is a **starting point for choosing defaults**, not a rigid rule. An organization may require production resource changes to go through Git even when initiated from the portal. Conversely, viewing logs or creating short-lived test environments usually does not require a PR.

## 3. Start From the User Journey, Not From UI Technology

Before building an interface, describe the *job to be done*: who needs to achieve what outcome, in what situation, with what permissions, and what they need to know when the system succeeds or fails.

| Journey Stage | User's Question | Suggested Entry Point | Observable Outcome |
| --- | --- | --- | --- |
| **Discover** | "Does this service already exist? Who owns it? Which templates are supported?" | Portal + service catalog; search API for integrations | Finds service, owner, docs, and support tier |
| **Scaffold service** | "How do I create a compliant service?" | Portal + template for first time; CLI for subsequent times | Repository, pipeline config, metadata, and next-step guide |
| **Provision resources** | "How do I request a database, queue, or environment?" | Portal/CLI for requests; Git + PR if long-lived state needs review | Valid resource request, tracking ID, and quota info |
| **Deploy** | "How do I promote this version to dev/staging/production?" | CLI for dev actions; Git + PR or pipeline API for controlled flows | Deployed commit/version, environment, and rollout status |
| **Observe, troubleshoot** | "Where is the app failing, and how do I view logs/traces?" | Portal from service catalog; CLI for quick queries; API for automation | Dashboard, logs, traces, runbook, responsible contact |
| **Modify and decommission** | "How do I scale resources or safely retire a service?" | Git + PR for persistent changes; portal for guided flows | Diff, impact assessment, audit, and cleanup confirmation |

### Four Typical User Groups

**New developers:** prioritize discoverability, short explanations, safe defaults, verified templates, and runnable examples. The portal should point toward the equivalent CLI/API so users can gradually progress to proficient workflows.

**Experienced developers:** prioritize speed, repeatability, pre-apply checks, and readable status. CLI and declarative files help them execute the same task consistently.

**Operators or service owners:** prioritize change history, authorization, alerts, quotas, drift, and recovery. Git + PR and status-tracking portals often appear together.

**Automation/CI/CD:** prioritizes stable APIs, short-lived tokens, idempotency, rate limits, structured failure messages, and traceability.

For example, a developer creates a service for the first time via the portal, then saves the request file and uses the CLI to create dev environments; when changing production config, that same person opens a PR. The platform must recognize this as **the same service, the same owner, and the same policy**.

## 4. A Unified Contract: The Anchor That Prevents Four Channels From Fragmenting

Design the **domain model and request contract** first, then build each interface. The illustrative example below describes a service creation request. Resource names, commands, endpoints, and domain names are **hypothetical for explaining the design**, not the API of a specific IDP.

~~~yaml
apiVersion: idp.example.internal/v1
kind: ServiceRequest
metadata:
  name: orders-api
  namespace: team-commerce
spec:
  template: rest-api
  owner: team-commerce
  environment: dev
  runtime: container
  resources:
    cpu: "500m"
    memory: "512Mi"
  deployment:
    delivery: gitops
~~~

Regardless of which channel a user submits this payload through, the platform must ensure:

1. **Unique identity:** namespace/team, service ID, owner, and environment follow consistent conventions.
2. **Versioned contract:** requests conform to a schema; breaking changes have a migration path.
3. **Transparent defaults:** template version, CPU/memory limits, logging, observability, security, and default pipeline are visible or queryable.
4. **Identical checks:** rules for quotas, permissions, naming validity, dependencies, and deployment regions are enforced on the backend, even if the portal validates beforehand.
5. **Traceable results:** every request receives a request/operation ID, a *correlation ID*, the requesting actor, status, and links to created resources.
6. **Verifiable changes:** users can view a preview (*plan/diff*), impact, estimated cost where available, and recovery method.
7. **Clear lifecycle ownership:** who operates it, who can edit it, how to change it, expiration period, and cleanup path.

For a Git-managed service, the declaration in Git can serve as the **source of truth for desired state**; actual state lives in the deployment/infrastructure systems. Portal and CLI may still read actual state, but desired-state changes must go through the corresponding Git workflow. Do not allow a hidden API call to overwrite configuration that the reconciler will immediately revert to the Git value.

### Reference Architecture

~~~mermaid
flowchart TD
    subgraph Entry["Self-service channels"]
      Portal["Portal / Service Catalog"]
      CLI["CLI"]
      Client["API Client / CI"]
      Git["Git + Pull Request"]
    end
    Portal --> Core["Platform API / Request Controller"]
    CLI --> Core
    Client --> Core
    Git --> Checks["CI: schema, policy, review"]
    Checks --> Reconcile["GitOps reconciler"]
    Reconcile --> Core
    Core --> Identity["Identity + authorization"]
    Core --> Policy["Policy + quotas + approvals"]
    Core --> Workflow["Workflow / provisioning / deployment"]
    Workflow --> Infra["Cloud, cluster, repo, CI/CD"]
    Workflow --> State["Operation status + audit + events"]
    State --> Portal
    State --> CLI
    State --> Client
    State --> Git
~~~

This diagram shows **logical** organization; it is not mandatory to deploy the exact same number of services shown. What matters is that every entry path is authenticated, enforces policy, and returns status information. Checks inside a PR provide early feedback; the backend/controller must still enforce policies itself, because it cannot assume every request originated from a PR.

## 5. Designing the Portal Experience

The portal is most valuable when users do not yet know resource names or are unsure what to do next. For a service creation request, a smooth flow usually looks like:

1. **Search the catalog** to avoid creating duplicates; inspect owner, support tier, source code links, runbooks, environments, and lifecycle state.
2. **Choose the appropriate golden path**, such as REST API, worker, or event consumer; explain when to choose each template.
3. **Fill out a just-enough form:** name, team, environment, and parameters that genuinely need a decision. Auto-populate details from current identity, while letting the user confirm if needed.
4. **Preview:** resource names, expected repository, runtime, estimated cost, access permissions, affected policies, and potential approvals.
5. **Submit the request once:** display the request ID and live progress over time, even across page navigation.
6. **Navigate to results:** links to repository, pipeline, dashboard, service catalog entry, onboarding docs, PR (if any), and how to get support.

The portal should support **deep links** to specific services/environments/requests, search by owner and permissions, inline error explanations right at the input field, context preservation when requests fail, and avoiding a "Success" button before the platform has actually finished.

Long-running tasks need a status page. For instance, "Accepted" differs from "Database created and ready for connections." If a request requires review, the portal should show which person/group is pending approval and link to the PR, rather than letting the user think the task is complete.

For frequently repeated tasks, the portal can display the **equivalent CLI command** or allow downloading the request manifest. This helps users gradually learn a reusable workflow.

## 6. Designing the CLI: Repeatable and Predictable

A good CLI must have a consistent verb–noun structure, support inline help, pre-write checks, machine-readable output, and reliable exit codes.

~~~bash
# Illustrative commands, not representing an actual CLI
idp catalog search --query "rest api"
idp templates describe rest-api
idp services plan --file service-request.yaml
idp services create --file service-request.yaml
idp operations get op-123 --output json
idp services describe orders-api --team team-commerce
~~~

**Recommended characteristics:**

- **Plan/dry-run:** validates input and shows what is expected to change; explicitly states if any details cannot be determined prior to execution.
- **Human- and machine-readable output:** readable in the terminal by default, supporting JSON for scripts; keep field names stable.
- **Actionable errors:** for example, "dev environment quota exhausted; reduce CPU or request a quota increase," accompanied by the request ID.
- **Non-interactive execution in CI:** explicit confirmation flags; output and exit codes designed for automation.
- **Token security:** use appropriate login mechanisms for humans, short-lived credentials or workload identities for CI; avoid printing tokens and secrets in logs.
- **Version compatibility:** CLI detects the API contract version and clearly notifies when an update is needed.

The CLI must not grant itself special privileges or bypass checks to create resources. The same request in section 4's example must undergo the exact same validation, quota, audit, and approval as when submitted through the portal.

## 7. Designing the API: The Shared Capability Layer

The API is ideal when pipelines, bots, ticketing systems, or other tools need to call the IDP. A self-service API typically needs capabilities for: **discovery**, **request submission**, **change preview**, **progress querying**, **cancellation when allowed**, and **retrieving created objects**.

HTTP example:

~~~http
POST /v1/service-requests
Authorization: Bearer <access-token>
Idempotency-Key: team-commerce-orders-api-dev-001
Content-Type: application/json

{
  "name": "orders-api",
  "team": "team-commerce",
  "template": "rest-api",
  "environment": "dev",
  "resources": {"cpu": "500m", "memory": "512Mi"}
}
~~~

If resource creation takes time, do not hold the HTTP connection open until completion. Illustrative response:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/operations/op-123
Content-Type: application/json

{
  "operationId": "op-123",
  "status": "QUEUED",
  "serviceId": "team-commerce/orders-api"
}
~~~

The caller queries `GET /v1/operations/op-123` or receives authenticated events/webhooks if the platform supports them. Status must separate **request accepted** from **resource ready**.

A reliable API contract must define:

| Scenario | Expected Behavior |
| --- | --- |
| Retry due to network timeout | Idempotency key prevents duplicate creation for the same request within the published validity window |
| Invalid input | Error response includes code, failing field, description, and remediation; creates no resources |
| Insufficient permissions | Rejected at backend based on real identity and scope |
| Name/version conflict | Returns contextual conflict so user knows whether to rename or re-read version |
| System overload | Rate limits and appropriate retry hints; clients apply backoff |
| Partial workflow failure | `FAILED`/`PARTIAL` status, failed step, created resources, and rollback/cleanup guidance |
| Long-running task | Operation ID, durable state, queryable from portal/CLI, and audit logs |

Caller identity is part of the security model: humans authenticate via appropriate mechanisms; workloads use dedicated identities with least privilege. The API must never skip checks simply because a request came from an "internal system."

## 8. Git + PR: Right for Declarative Changes Requiring Review

Git-based flows are especially useful when resources have **long-lived desired state** and changes require review. They fit deployment configuration, declarative quotas, network configuration, policies, and standardized infrastructure parameters.

Example structure of a declarative repository (illustrative):

~~~text
platform-config/
  services/
    team-commerce/
      orders-api/
        dev.yaml
        production.yaml
~~~

A sound Git journey:

1. User edits a manifest or creates a request from portal/CLI so the system generates a branch + PR.
2. CI checks schema, policy, references, quotas, resource names, and posts a meaningful **plan/diff**.
3. Code owners or authorized groups review based on risk level; branch protection applies to controlled changes.
4. After merge, the reconciler reads the desired commit and applies changes idempotently.
5. The PR/commit links to the operation ID, sync status, and actual resources; users can see post-merge errors.
6. When rolling back configuration, change Git via the defined process, typically reverting the commit and letting the reconciler sync.

**Distinguish three concepts:** a merged PR means **the declarative change was accepted**; a successful reconciler run means **desired state was applied**; passing health checks means **the service is actually ready**. Conflating these three states leads to false success messages.

A GitOps model needs to define who owns each field category. For instance:

| Data Type | Recommended Source of Truth | How Changes Happen |
| --- | --- | --- |
| Template, owner, service attributes | Service catalog/metadata with sync conventions | Portal/CLI/API creates or updates metadata, with history |
| Production config declared in Git | Merged manifest in the managed repository | PR + review + reconciler |
| Current runtime state, health, logs | Deployment/observability systems | Read via portal, CLI, or API |
| Request and approval status | Workflow engine/audit store | Updated by workflow; displayed consistently across channels |
| Secrets | Managed secret store | Created and referenced securely; never commit secret values to Git |

If a user modifies a reconciler-managed file via direct cluster actions, the system needs a clear policy: reject, alert, or re-sync. Never let the portal promise "saved" while GitOps immediately reverts the change.

Git flows are not the answer for everything either. Viewing metrics, restarting a service under permitted roles, requesting a TTL-bound preview environment, or querying status may call for direct API/CLI with appropriate auditing.

## 9. Four End-to-End Journeys

### Journey A — New Developer Creates a Standard Service

**Context:** a development team wants to create its first REST service without knowing repository or pipeline conventions.

1. Open the portal and search the service catalog to verify no similar service exists.
2. Select the organization-supported REST API template and inspect descriptions of the components to be created.
3. Enter name, owner, and `dev` environment; accept sensible defaults.
4. Review the preview of repository, pipeline, permissions, and limits; fix inputs if validation fails.
5. Confirm the request; receive an operation ID and status page.
6. Backend creates the repository, pipeline config, and deployment manifest; if config is Git-managed, the system can open a PR for review.
7. Transition to `READY` only once required steps complete; portal displays links to repository, first build, dashboard, runbook, and deploy guide.
8. After the first time, the developer downloads the manifest or copies the equivalent CLI command to operate independently.

**Portal value:** reduces the need to know underlying infrastructure systems upfront, helping users see the golden path and its results.

### Journey B — Experienced Developer Creates an Ephemeral Test Environment

**Context:** needs a temporary environment to test a feature branch, with quotas and automatic expiration.

~~~bash
# Hypothetical syntax example
idp environments plan --service orders-api --source feature/cart --ttl 24h
idp environments create --service orders-api --source feature/cart --ttl 24h
idp environments list --service orders-api --output json
~~~

1. CLI verifies developer identity and permissions on the service.
2. The `plan` command returns expected resources, quota/TTL, and estimated cost if supported.
3. The `create` command submits the request through the shared API with an idempotency key.
4. Developer receives an operation ID, tracks status, and gets the environment URL when `READY`.
5. When TTL expires or the user deletes it explicitly, the workflow cleans up resources and records an audit entry.

**CLI value:** repeatable task integrated into terminal workflows, while policy, cost, and cleanup remain platform-managed.

### Journey C — Pipeline Automatically Creates a Preview and Reports Results

**Context:** CI wants to spin up a preview environment per application PR.

1. Pipeline uses a workload identity scoped strictly to creating previews for its assigned repository/team.
2. Pipeline sends an API request with PR ID, commit SHA, TTL, and a stable idempotency key for that deployment attempt.
3. API returns an operation ID; pipeline polls or receives an authenticated webhook.
4. When `READY`, a bot posts the preview URL onto the application PR; when `FAILED`, it displays the error code, request ID, and link to the corresponding logs.
5. When the PR closes, the system sends a teardown request; the platform also enforces TTL reclamation to prevent orphaned resources.

**API value:** system-to-system connectivity and reliable retry handling without manual intervention.

### Journey D — Production Adjustment via Git + PR

**Context:** team wants to increase memory for a production service.

1. User edits the production manifest, opens a PR, and reviews the diff.
2. CI checks schema, policy, quotas, and estimated impact.
3. Authorized reviewers approve; policy may require additional approvals depending on risk tier.
4. Merge triggers an event for the reconciler to apply configuration, then deployment checks rollout and health.
5. Portal shows "deploying" until `READY` criteria are actually met; on failure, it links the operation, alerts, and rollback procedure.

**Git value:** changes have history, review, reproducibility, and a clear revert path.

## 10. Safe Controls While Staying Self-Service

"Self-service" does not mean "uncontrolled." Good platforms reduce manual intervention through **safe defaults** and policy automation.

| Control Point | Question to Answer | How It Appears to Users |
| --- | --- | --- |
| Authentication | Who is acting? Human account or workload? | Clear identity; sensible login and session refresh |
| Authorization | Permitted to create/edit/delete resources for this team and environment? | Knows why denied and how to request access |
| Policy-as-code | Do template, region, network, tags, and encryption comply? | Early validation; message identifies rule and fix |
| Quotas and budgets | Are capacity and cost within limits? | Quota/cost preview; workflow to request limit increases |
| Risk-based approval | When is owner/security/ops review required? | Shows pending person/group, status, and update time |
| Secret protection | Where do secrets go, and who can read them? | Secret store references; avoid secrets in form logs, CLI, Git |
| Audit and recovery | Who requested it, what changed, how to restore? | Operation ID, commit/PR, logs, rollback link |
| Lifecycle and cleanup | Does the resource still have an owner, TTL, or active use? | Warnings before expiration; verified reclamation workflow |

**Design controls by risk level.** For example, creating a dev service on a golden path within quota can complete automatically. Expanding access to sensitive data or changing critical production settings may require review and approval. If every request needs a manual ticket, the platform does not yet deliver true self-service.

Every channel must enforce permissions on the backend. Hiding a button in the portal is not enough; a direct CLI command or API request must also be denied if permissions are missing.

## 11. Status, Errors, and Recoverability Are Part of the Interface

Many provisioning and deployment tasks are **asynchronous**. A reference lifecycle:

~~~mermaid
stateDiagram-v2
    [*] --> RECEIVED
    RECEIVED --> VALIDATING
    VALIDATING --> REJECTED: Invalid / unauthorized
    VALIDATING --> WAITING_APPROVAL: Review required
    VALIDATING --> QUEUED: No review needed
    WAITING_APPROVAL --> QUEUED: Approved
    WAITING_APPROVAL --> REJECTED: Denied
    QUEUED --> RUNNING
    RUNNING --> READY: Completed and checks passed
    RUNNING --> FAILED: Deployment / provisioning error
    FAILED --> RUNNING: Retry permitted
    READY --> [*]
    REJECTED --> [*]
~~~

In real systems, states such as `CANCELLING`, `CANCELLED`, `ROLLING_BACK`, or `PARTIAL` may also be needed. State names and transition conditions must be published in the contract; this example only illustrates basic milestones.

**A good error must answer three things:** what happened, why it likely happened, and what the user should do next. Example:

> Unable to provision database for team-commerce because dev environment storage quota has reached its limit. You can reduce the requested storage or submit a quota increase request. Request ID: op-123.

The same information should appear as a banner in the portal, text + exit code in the CLI, structured error code via API, and status check/comment in a Git PR. Channels do not need identical formatting, but they must agree on root cause and final state.

For multi-step workflows, the design must define **which steps are safe to retry**, how to prevent duplicate provisioning when requests are resent, how to compensate partially created resources, when manual intervention is needed, and who owns it. Never erase error trails just to make the UI look "green."

## 12. Measuring Developer Experience Like Measuring a Product

Counting button clicks in the portal or CLI invocations is not enough to know whether an IDP helps developers. Measure by **journey and outcome**; segment by team, template, environment, and channel to locate bottlenecks.

| Metric | Suggested Measurement | Question Answered |
| --- | --- | --- |
| **Time to first successful deploy** | Time from when developer starts creating a service to first successful deploy | Does the golden path speed up getting started? |
| **Self-service completion rate** | Ratio of requests completed without platform team intervention | Has the platform actually reduced manual tickets? |
| **Request success / failure rate** | By operation type, channel, and failure reason | Is reliability consistent across channels? |
| **Time waiting for approval** | Duration spent in `WAITING_APPROVAL` | Which policies cause bottlenecks? |
| **Retry and abandonment rate** | Number of retries and abandoned requests | Where do forms, CLI, API, or PRs confuse users? |
| **Adoption of golden paths** | Percentage of services using standard templates and flows | Are templates useful and aligned with needs? |
| **Change lead time / rollback time** | From change proposal to system ready; recovery duration | Are Git and deployment flows fast and safe? |
| **Developer satisfaction** | Short interviews or task-based surveys | Do users trust the platform and easily find solutions themselves? |

Agree on measurement milestones: "request submitted," "PR merged," "workflow finished," and "service healthy" are distinct points in time. Do not optimize form-submission time while ignoring time waiting for approval, rollback, or error recovery.

Quantitative data should pair with qualitative feedback. A CLI with very fast execution time can still be frustrating if errors are cryptic; a high-traffic portal does not necessarily mean users are succeeding at their jobs.

## 13. Practical Implementation Sequence for Platform Teams

When resources are constrained, an IDP can be built layer by layer:

1. **Pick one high-demand journey:** such as creating a standard REST service or provisioning a dev environment; interview developers to validate pain points, outputs, and permission requirements.
2. **Standardize catalog, templates, and service ownership:** every service has an ID, owner, environments, repository link, and minimum documentation.
3. **Design request schema + operation model:** versioning, validation, asynchronous states, idempotency, audit, and common errors.
4. **Build unified backend and policy:** authentication, authorization, quotas, approvals, and execution controller/workflow. Verifiable via API.
5. **Select the default entry point by journey:** portal if discovery and onboarding are needed; CLI if tasks are mostly repetitive; API if the primary consumer is automation.
6. **Integrate Git for declarative state needing review:** clearly define manifest ownership, PR checks, reconciliation, and post-merge status reporting.
7. **Add observability and iterate:** measure completion time, errors, review wait times, and golden-path adoption; fix bottlenecks before adding more features.

Prioritize **one complete journey from request to outcome** over launching four interfaces simultaneously without a solid backend or post-submit status. Once the domain contract is stable, adding new channels becomes much easier.

### Pre-Launch Checklist for a User Journey

- [ ] Target users, context, and completion criteria are defined.
- [ ] Catalog, owner, and golden path are clear enough for users to decide independently.
- [ ] Request model and access permissions are consistent across portal, CLI, API, and Git.
- [ ] Validation, preview/diff, and safety policies match the risk level.
- [ ] Operation ID, asynchronous status, and outcome links exist.
- [ ] Errors are actionable; retry, cleanup, and rollback are designed.
- [ ] Git-managed fields have a clear source of truth and change workflow.
- [ ] No secrets appear in manifests, logs, CLI output, or PRs.
- [ ] Documentation, runnable examples, and support escalation paths exist when self-service fails.
- [ ] Success metrics cover both the journey and the access channels.

## 14. Design Conclusion

**Choose the interface from the journey:** portal for discovery and guidance; CLI for fast, repetitive tasks; API for automated integration; Git + PR for controlling declarative changes. A mature IDP lets users move across channels while still seeing the same service, policies, history, and status.

The highest-impact investment lies in **a unified platform contract, reliable golden paths, automated guardrails, and clear outcome feedback**. When these components are solid, each channel simply becomes a way to use self-service capabilities tailored to the user and their moment.
