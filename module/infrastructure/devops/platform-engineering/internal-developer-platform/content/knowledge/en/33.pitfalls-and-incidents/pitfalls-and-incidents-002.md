# Templates Succeed in Scaffolding Projects Without Downstream Operational Workflows

An Internal Developer Platform (IDP) can generate a repository, boilerplate code, pipeline, and initial configuration in minutes. A developer picks a template, fills in the service name, owner, and runtime, and receives a new project. However, a successful scaffold only proves that the platform generated a set of files. It does not prove that the service can be built, deployed safely, observed, supported, recovered, and maintained throughout its lifecycle.

This is a common operational gap: templates help developers start quickly but fail to establish what is needed to own and run the service afterward. The repository may lack a production pipeline, secret rotation, dashboards, alerts, runbooks, backup/restore, a cost owner, or an incident process. Once the service begins serving users, the development team discovers the missing pieces and has to rely on the platform team to finish them manually.

In `DEVOPS_INTERNAL_DEVELOPER_PLATFORM`, a template should be treated as the starting point of a service lifecycle. It should generate sensible operational defaults, connect to shared capabilities, and guide the owner through readiness gates. This lesson analyzes the symptoms, causes, and consequences of the post-scaffold gap, then outlines how to design templates, the service catalog, and golden paths so a new project has a clear path from creation to operations and retirement.

## 1. Successful Scaffolding Does Not Mean the Service Is Ready to Operate

Scaffolding is the process of generating a project's initial structure: repository, source code, manifests, pipeline skeleton, documentation, or default configurations. It is a useful starting step, but it covers only part of the required work.

A service can be scaffolded successfully while still missing:

- An owner team and accountable operational contact.
- Complete build, test, scan, and release processes.
- Deployment targets, environments, and promotion policies.
- Workload identity, secret storage, and credential rotation.
- Logs, metrics, traces, and dashboards.
- SLIs/SLOs, alert routing, and on-call ownership.
- Runbooks for failure handling, rollback, and escalation.
- Backup, restore, and recovery verification when persistent data exists.
- Resource quotas, cost center, budget, and lifecycle/TTL.
- Change, incident, support, and decommissioning workflows.

For example, a template creates an API with a Dockerfile and a GitHub Actions workflow. The developer can build an image on the main branch, but the workflow lacks permission to deploy to staging, secrets are not provisioned via workload identity, health checks are unconfigured, and there are no alerts when latency spikes. The service might run in its first demo, yet have no safe way to operate under load or during an incident.

### 1.1. Three States to Distinguish

| State | What Is Proven | What Is Not Guaranteed |
|---|---|---|
| Scaffolded | Repository and initial files were generated | Build, security, deployment, ownership, and operations |
| Buildable | Project installs dependencies, tests, and produces an artifact | Deployment, runtime readiness, support, and recovery |
| Operable | Service has clear owner, telemetry, SLO, runbook, access, and lifecycle | Meeting every production-specific requirement still needs a readiness review |

Do not display a single "success" status for the entire journey. The portal should show precisely which steps are complete, which are missing, and who is responsible next.

### 1.2. Templates Cannot Decide Every Operational Requirement Alone

Templates can generate a shared baseline, but each service differs in criticality, data, dependencies, and traffic. An internal batch worker does not necessarily need the same SLO and on-call model as a production payment API. Templates must offer choices and guidance so owners can complete configuration according to tier.

## 2. Symptoms of the Post-Scaffold Gap

Symptoms commonly appear after a developer receives the repository:

- Developers ask "where do I deploy now?" even though the template created a pipeline.
- The pipeline only runs lint/build with no release, promotion, or rollback.
- The service uses personal tokens or hardcoded secrets because no identity workflow exists.
- There are no dashboards, log queries, or trace context to investigate errors.
- Alerts route to a general channel with no on-call responder.
- The service catalog lists the service name but lacks owner, tier, or support contact.
- Runbooks contain only placeholder text or lack verification steps.
- A database is created, but backup policies and restore procedures are unconfigured.
- Nobody knows who is responsible for updating dependencies and runtimes.
- Preview/staging resources linger indefinitely without TTLs or cleanup owners.
- When an incident occurs, the platform team has to track down the service creator to find an owner.
- When a team wants to shut down a service, there is no workflow to retire consumers, data, and resources.

Another major signal is a spike in support tickets right after a template is used. If every new project requires a separate support thread to finish deployment, secrets, or monitoring, the template is merely shifting work from initialization into the support queue.

## 3. Why Templates Often Stop at Repository Creation

### 3.1. Template Teams Optimize for Creation Speed

Templates are often evaluated by scaffolding speed, usage count, or number of repositories created. Those metrics are easy to collect, yet fail to reflect whether services reach production or are operable.

If the success metric is just `repository_created`, teams are incentivized to shorten forms and render fast. Ownership, monitoring, backup, and support requirements get treated as later concerns.

### 3.2. Fragmented Ownership

The platform team owns the template engine, application teams own code, SRE owns part of observability, security owns policies, and infrastructure owns the runtime. Without a service lifecycle owner coordinating end-to-end, each group may assume the remaining work belongs to someone else.

### 3.3. Lack of a Production Readiness Definition

If the organization has not defined the minimum conditions for a service to deploy to production, the template does not know what to generate and pipelines do not know where to block. Readiness turns into an ad-hoc checklist asked right before go-live.

### 3.4. Golden Paths Only Describe the Happy Path

Templates typically illustrate how to create and deploy successfully, but omit how to roll back, handle expired secrets, restore a database, transfer ownership, or retire a service. Real operations require both the normal path and failure branches.

### 3.5. Platform Capabilities Are Not Integrated

An IDP might already have a catalog, secrets manager, observability backend, and deployment controller, yet templates fail to connect to them. Developers have to locate and configure each tool manually, defeating self-service.

### 3.6. Maintenance Costs Are Ignored

A new template can spawn many services with divergent configurations. Without runtime standards, upgrade paths, and owners, the platform team ends up supporting numerous variants. This cost typically surfaces only after service count grows.

## 4. The Service Lifecycle Must Begin at Project Creation

Templates should guide developers into a lifecycle with explicit stages and outcomes.

```mermaid
flowchart LR
    A[Discover] --> B[Scaffold]
    B --> C[Build and Verify]
    C --> D[Prepare Operations]
    D --> E[Deploy and Release]
    E --> F[Operate and Improve]
    F --> G[Change or Migrate]
    G --> F
    F --> H[Retire]
```

Each stage needs an owner, automation, documentation, and completion criteria. Creating the repository is just one milestone in the lifecycle.

| Stage | Expected Outcome | Required Evidence |
|---|---|---|
| Discover | Right service type and template chosen | Use case, owner, tier, and dependencies |
| Scaffold | Repository and metadata created | Repository URL, catalog entry, CODEOWNERS |
| Build and Verify | Source can be tested and packaged | CI results, scan results, artifact digest |
| Prepare Operations | Minimum operational setup exists | SLO, dashboard, alerts, runbook, access model |
| Deploy and Release | Deployed via standard process | Deployment record, health checks, rollback path |
| Operate and Improve | Service is monitored and supported | On-call, incident process, cost/usage, and reviews |
| Change or Migrate | Controlled changes | Compatibility, migration plan, owner approval |
| Retire | Service and resources safely closed | Consumer migration, data disposition, resource cleanup |

## 5. Designing Templates by Service Profile and Criticality

Do not build a single template with identical configurations for every workload type. Define service profiles or tiers to generate corresponding baselines.

Example profiles:

| Profile | Workload Example | Minimum Operations |
|---|---|---|
| Development/experimental | Prototypes, internal experiments | Owner, basic CI, resource TTL, cleanup, and data limits |
| Internal standard | Internal APIs, non-critical workers | CI/CD, secrets, logs/metrics, health checks, support owner, and rollback |
| Production critical | APIs serving critical transactions or data | SLOs, on-call, alerts, runbooks, backup/restore, security review, and capacity plan |
| Scheduled/batch | Periodic jobs or data processing | Schedule owner, retry/dead-letter, freshness, idempotency, and failure alerts |
| Event-driven | Queue or stream consumers/producers | Consumer lag, retry policy, schema compatibility, DLQ, and replay procedure |

### 5.1. Collecting Choices That Affect Operations

During scaffolding, templates can ask for or infer:

- Owner team and service ID.
- Workload type and criticality tier.
- Runtime, framework, and supported version.
- Target environments.
- Data classification and persistence requirements.
- Dependencies such as database, queue, object storage, or external APIs.
- Availability/latency expectations.
- Support/on-call model.
- Cost center and resource profile.

Do not force developers to re-enter fields already available in identity or the service catalog. Prefill them and ask for confirmation to reduce errors.

### 5.2. Generating Tier-Based Baselines

Templates can automatically generate ownership files, pipelines, health endpoints, telemetry configurations, and runbook skeletons. Production profiles require additional readiness gates before being allowed to deploy to production.

### 5.3. Avoid Generating Fake-Complete Placeholders

A `RUNBOOK.md` file containing only "TODO: add runbook" does not prove the service has a runbook. If content is incomplete, the catalog must display a pending status and the pipeline must require the owner to complete it before production readiness is granted.

## 6. Ownership and Operational Responsibility

Every service needs an owner team with end-to-end accountability for application behavior, even when the platform team provides shared infrastructure.

### 6.1. What the Service Owner Is Responsible For

- Correctness of application code and configuration.
- Selecting SLOs and monitoring user experience.
- Managing dependencies and updating runtimes.
- Defining data owner, retention, and recovery requirements.
- Maintaining application-level runbooks and dashboards.
- Handling service alerts and participating in incidents.
- Managing releases, rollbacks, and compatibility.
- Tracking resource costs, capacity, and lifecycle.
- Executing migrations and decommissioning when needed.

### 6.2. What the Platform Team Is Responsible For

- Providing the control plane, templates, golden paths, and self-service APIs.
- Operating runtimes, CI/CD, registries, identity integrations, and observability backends per service contract.
- Maintaining shared policies, guardrails, quotas, and automation.
- Providing documentation, examples, diagnostics, and support paths.
- Ensuring platform capabilities have their own SLOs, monitoring, and incident processes.
- Fixing recurring friction points based on feedback and support data.

### 6.3. Boundaries Do Not Mean Handing Off Accountability

The platform team is responsible for the reliability of foundational capabilities; application teams are responsible for their services. If a shared cluster has an outage, the platform owner leads infrastructure remediation; if an application has a memory leak, the service owner fixes the code. Incidents may require both teams to collaborate, but they still need an incident commander or coordinating owner.

## 7. Creating the Service Catalog Entry Inside the Workflow

A new repository must be linked to a service catalog record with an owner and minimum metadata. Developers should not have to finish creating a repository and then hunt for a separate service registration form in another system.

Metadata may include:

- `service_id`, display name, and description.
- `owner_team` and support channel.
- Template ID/version and repository URL.
- Runtime, workload type, and criticality tier.
- Environments, regions, and dependencies.
- Data classification and persistence profile.
- SLO/documentation/runbook references.
- Cost center, budget, and resource profile.
- Lifecycle state and review date.

The catalog entry should be created automatically upon scaffold completion, while its status must reflect actual readiness—for example `created`, `build_verified`, `operations_pending`, `production_ready`, `deprecated`, or `retired`.

### 7.1. The Catalog Is the Accountability Lookup Point

When a developer or on-call engineer looks up a service, they need to see owner, support route, runbook, dashboards, dependencies, and deployment history. Metadata lacking an owner is an operational issue that should trigger an alert.

### 7.2. Do Not Mark Production-Ready Too Early

Creating a repository or passing a pipeline build is insufficient to transition the catalog to `production_ready`. That status must rest on readiness evidence and policy-compliant approval.

## 8. CI/CD Must Cover Build, Release, and Rollback

A pipeline that only runs lint and build is a source-checking pipeline, not a complete delivery process.

Pipelines should cover:

1. Validate metadata and policies.
2. Lint, type-check, and unit tests.
3. Integration/contract tests where appropriate.
4. Dependency, secret, and container scanning.
5. Build artifact and generate digest/provenance.
6. Publish to a managed registry.
7. Deploy to the first environment.
8. Smoke/readiness tests.
9. Environment promotion with required approvals.
10. Progressive rollout or an appropriate rollout strategy.
11. Post-deploy verification and automatic rollback/halt on failure conditions.
12. Record the deployment and link commit/artifact.

### 8.1. Separate Build from Deployment

Build artifacts should be immutable and promoted across environments using the exact same digest. Do not rebuild a different image for production merely because the environment changed. Environment configuration should be injected via managed config/secret mechanisms.

### 8.2. Pipeline Permissions

Workflows must use workload identity or short-lived credentials scoped to the repository and environment. Do not generate personal tokens by default or grant org-wide admin permissions to pipelines.

### 8.3. Rollback Must Be Designed Up Front

Templates must clearly specify how to roll back the application and how to handle schema/data migrations. Rolling back code does not automatically reverse breaking migrations. For data changes, require backward-compatible migrations or a forward-fix plan.

### 8.4. Pipeline Failures Must Have an Owner

When a pipeline fails, developers need to know whether the error lies in source code, dependencies, runner, registry, policy, or provider. Notifications must surface the failing stage, correlation ID, and the appropriate support path.

## 9. Identity, Secrets, and Access Permissions

A new service needs a runtime identity and a safe way to retrieve secrets from the start. Otherwise, developers fall back on personal tokens or credentials shared over chat.

Core requirements:

- Dedicated workload identity per service/environment.
- Least privilege for APIs, databases, and cloud resources.
- Secrets stored in a secrets manager or approved mechanism.
- No secrets committed to repositories or images.
- Automated credential rotation and expiry.
- Revocation process when the service changes owners or retires.
- Auditing of access and privileged permissions.
- Separation of deploy permissions across development, staging, and production.

### 9.1. Do Not Leave Secret Setup Out-of-Band

Templates should create identity bindings or guide self-service execution. If a secret must be provisioned manually, there must be a workflow, owner, and visible status. Do not leave developers privately asking platform operators where the secret lives.

### 9.2. Distinguish Secrets from Configuration

Non-sensitive configuration can reside in a config store or manifest per policy. Secrets require access controls, rotation, and auditing. Do not dump both into a committed `.env` file.

### 9.3. Access Lifecycle

When teams or owners change, permissions must be reviewed. When a service retires, workload identities, secret leases, and role bindings must be revoked after verifying dependencies have migrated.

## 10. Observability Must Exist Before Production

A service cannot be operated well without being able to determine its state, root causes of failures, and user impact.

Baseline observability should include:

- Structured logs containing service ID, environment, and correlation/trace ID.
- Metrics for request rate, error rate, latency, and saturation suited to the workload.
- Distributed traces for journeys across dependencies.
- Health/readiness endpoints or equivalent signals.
- Dashboards for service owners and on-call responders.
- Alerts with owner, severity, runbook, and clear conditions.
- Retention and access policies for telemetry.
- Checks verifying the telemetry pipeline is not dropping data.

### 10.1. Alerts Must Reflect Symptoms

Do not create alerts merely for CPU spikes or pod restarts when there is no clear action. Prioritize SLI/SLO burn rate, request failures, queue age, consumer lag, data freshness, or resource readiness based on workload type.

### 10.2. Do Not Rely Only on Shared Dashboards

A cluster dashboard does not replace a service dashboard. Application owners need to see requests, dependencies, errors, and business flows for their own service. Platform dashboards help operators diagnose shared layers.

### 10.3. Test Telemetry as Part of Readiness

Smoke tests should confirm the service emits logs/metrics/traces with the right service ID and that dashboards receive data. Alert rules must be verified for owner and routing to avoid shipping unowned configurations.

## 11. SLOs, On-Call, and Support Model

Not every service needs the same level of on-call coverage. Yet every service needs clarity on who is accountable when problems arise and what level of support is provided.

### 11.1. Selecting an Operational Tier

| Tier | Support Level | Typical Requirements |
|---|---|---|
| Experimental | Best effort, no production commitment | Owner, TTL, non-critical data, and resource limits |
| Standard internal | Business-hours or team-schedule support | Support channel, dashboard, basic runbook, and recovery owner |
| Production | On-call per organizational policy | SLOs, alert routing, incident process, rollback, and dependency map |
| Critical | High-priority response, tested recovery | Tight SLOs, clear escalation, DR/restore exercises, and capacity plan |

Tiers must be chosen based on business and data impact, not solely on the service creator's preference.

### 11.2. SLOs Must Match the Workload

Synchronous APIs can measure availability and latency; asynchronous workers need completion, queue age, and deadlines; batch jobs need freshness and schedule adherence. Do not copy the same SLO set across every template.

### 11.3. On-Call Must Be Confirmed

If a service is marked production without an on-call route or support owner, readiness is incomplete. For services not requiring 24/7 coverage, explicitly document support hours and out-of-hours escalation paths.

### 11.4. Runbooks Must Be Actionable

Runbooks need symptoms, impact, dashboards, query/log references, containment steps, recovery, rollback, required permissions, and incident closure criteria. Placeholder text does not count as a complete runbook.

## 12. Data Lifecycle: Backup, Restore, and Retention

If a service stores persistent data, templates and readiness workflows must ask about data classification, retention, backup, and recovery requirements.

Minimum questions:

- What data is stored and who is the data owner?
- Is there sensitive or personal data?
- What are the target RPO and RTO?
- Where are backups stored and how long are they retained?
- How is encryption at rest/in transit applied?
- Who is authorized to restore and what approvals are required?
- Are restores tested periodically?
- Upon retirement, under what policy is data retained, transferred, or deleted?

### 12.1. Backup Does Not Equal Recoverability

A successful backup job does not prove data can be restored. Readiness needs restore test evidence or a verification mechanism suited to the tier. Runbooks must document how to verify data after a restore.

### 12.2. Migrations and Backward Compatibility

Schema migrations need a compatibility plan with running application versions, rollback/forward-fix options, and data checks. Do not let templates generate migration scripts without a safe rollout process.

### 12.3. Retention and Deletion

Data retention must be defined before a service receives real data. When a service retires, identify consumers, legal holds, retention periods, and deletion evidence as required.

## 13. Cost, Quotas, and Capacity Ownership

New services can spin up resources continuously. Without an owner and cost metadata, expenses get dumped into a shared pool or resources persist unchecked.

Templates should collect or generate:

- Owner team, business unit, and cost center.
- Environment and resource tier.
- Quota/limit or capacity profile.
- Resource tags carrying the service ID.
- Anomaly cost budgets/alerts where appropriate.
- TTLs for preview, development, and temporary resources.
- Owner for cleanup and rightsizing.

### 13.1. Distinguish Shared Costs from Direct Costs

Cluster control planes or shared runners may belong to platform costs; service-specific databases or dedicated load balancers can be attributed directly. Regardless of allocation model, service owners need visibility into their usage and associated costs.

### 13.2. Never Default Resources to Indefinite Existence

Preview environments, test databases, and temporary namespaces need a TTL or review date. Production resources need their own lifecycle policy and must not be auto-cleaned like experimental resources.

### 13.3. Capacity Needs a Plan

Service owners declare traffic/volume expectations and growth signals; the platform team provides quotas, autoscaling, and capacity boundaries. When load grows beyond assumptions, follow a review process instead of simply bumping limits manually.

## 14. Production Readiness Gate

A readiness gate determines whether a service meets requirements before deploying into environments with real impact. Gates should be automated as much as possible, requiring humans only for decisions needing authority.

A readiness checklist may include:

| Area | Criteria | Evidence |
|---|---|---|
| Ownership | Service owner, backup contact, and support route exist | Catalog metadata and team directory |
| Delivery | CI tests, scans, artifact, and deploy pipeline pass | Pipeline runs and artifact digest |
| Security | Identity, secrets, least privilege, and policy pass | Policy evaluation and access tests |
| Observability | Logs, metrics, traces, dashboard, and alert routing work | Telemetry smoke tests |
| Reliability | SLOs, dependencies, timeouts/retries, and rollback clear | SLO record, runbook, and test results |
| Data | Classification, backup/restore, retention, and RPO/RTO | Data profile and restore evidence |
| Operations | On-call/support, incident, and change processes | Contact routes and runbook review |
| Cost/capacity | Owner, quota, tags, and budget/capacity plan | Cost metadata and resource policies |
| Documentation | Quickstart, architecture, runbook, and troubleshooting | Doc links and owner review |
| Lifecycle | Upgrade, review, and retirement paths | Lifecycle metadata and owner |

### 14.1. Tiered Gates

There is no need to apply the exact same production-critical checklist to a prototype. Define criteria by tier and prevent services from promoting tiers if mandatory evidence is missing. For instance, an experimental service might not need on-call, but must have an owner, TTL, and non-critical data.

### 14.2. Observable States

The portal should display `pending`, `passed`, `failed`, `waived`, or `not_applicable` for each readiness item. For `waived`, link to an exception record containing reason, approver, and expiry.

### 14.3. Do Not Turn Checklists Into Formalities

A user-ticked checkbox does not substitute for technical checks when automated verification is possible. For example, `secret_scanning_enabled` requires pipeline evidence; `backup_configured` requires provider state and appropriate restore evidence.

## 15. Post-Scaffold Workflow

After creating a repository, the IDP should guide developers through subsequent steps rather than leaving them to figure things out alone.

```mermaid
flowchart TD
    A[Template scaffold complete] --> B[Create service catalog record]
    B --> C[Assign owner and service profile]
    C --> D[CI build, test, and security checks]
    D --> E{Build and policy pass?}
    E -->|No| F[Show error, owner, and remediation]
    F --> D
    E -->|Yes| G[Set up identity, secrets, and environments]
    G --> H[Deploy to non-production]
    H --> I[Smoke test and telemetry verification]
    I --> J[Complete SLO, runbook, and support route]
    J --> K[Production readiness review]
    K --> L{Readiness met?}
    L -->|Not yet| M[List gaps, owner, and due date]
    M --> J
    L -->|Met| N[Allow production promotion]
    N --> O[Operate, review, and manage lifecycle]
```

### 15.1. Next Actions Must Be Specific

After scaffolding, the portal can display a prioritized task list: confirm owner, run build, configure environments, verify secrets, deploy to staging, verify telemetry, and complete readiness. Each item needs a description, owner, status, and action link.

### 15.2. Do Not Hand Over a Long Contextless List

Show only steps applicable to the selected profile. If a service has no database, do not require database backups. If a service runs batch jobs, guide on queue/schedule and freshness instead of an HTTP latency dashboard.

### 15.3. Keep State Synchronized

Readiness status must be updated from pipelines, the policy engine, the catalog, and runtime. Do not let the portal show `passed` after configuration changes or exceptions expire.

## 16. Handling Operational Failures After Service Creation

A golden path must describe what to do when downstream steps fail.

| Scenario | Symptom | Required Action |
|---|---|---|
| Build failure | Test/compile/scan fails | Show stage, log reference, owner, and retry instructions |
| Deployment failure | Rollout fails readiness | Halt promotion, roll back, or hold traffic per policy |
| Secret unavailable | Workload cannot fetch credentials | Check identity binding, lease, and secret policy |
| Dependency outage | Database/queue/provider unavailable | Dependency dashboard, timeout/retry, and escalation |
| Telemetry missing | No logs/metrics/traces | Alert on instrumentation/pipeline, do not treat service as healthy |
| SLO burn | Error budget consumed rapidly | Incident/alert route and runbook |
| Resource quota exceeded | Provisioning/autoscaling blocked | Show quota, owner, and request path |
| Backup/restore failure | Backup missed or restore test failed | Escalate to data owner and block readiness if critical |
| Owner/contact missing | Nobody receives alerts | Put service into ownership remediation |
| Expired temporary resource | TTL elapsed | Notify owner, clean up, and verify |

### 16.1. Self-Service Diagnostics

Developers should be able to view workflow status, policy decisions, deployment events, and resource readiness without opening a ticket just to ask "where is it?" Diagnostics must mask sensitive information while exposing enough context to self-remediate.

### 16.2. Retry and Idempotency

Workflows must distinguish transient errors from configuration errors. Retries must have limits, backoff, and an idempotency key. Do not force developers to submit new requests repeatedly and create duplicate resources.

### 16.3. Escalation

When an error exceeds permissions or self-service capability, the portal should create a support case carrying correlation ID, service ID, environment, and log references. Requests must route to the right owner rather than an unaccountable general queue.

## 17. Incident Response and Change Management

A service needs an incident response process after being scaffolded.

### 17.1. Incident Readiness

Before production, establish:

- Who is the service owner and incident contact?
- Who has authority to roll back or disable features?
- Which dashboards and alerts reflect user impact?
- Which dependencies can cause cascading failures?
- What are the containment and recovery steps?
- When should platform, security, data, or provider teams be paged?
- Who communicates with consumers and stakeholders?

### 17.2. Change Records and Deployment History

Every deployment must link commit, artifact digest, executing person/identity, environment, and outcome. When an incident occurs, on-call engineers can identify the most recent change and roll back to the exact artifact.

### 17.3. Post-Incident Learning

If an incident stems from a template missing an alert, lacking a timeout, or generating an unsafe configuration, feed improvements back into the shared template/golden path. Do not patch only the affected service when the same flaw can appear in other projects.

### 17.4. Policy Changes and Exceptions

If a service needs to deviate from standard policy, use an exception workflow with reason, owner, approver, and expiry. Do not directly alter templates or grant out-of-band permissions without auditing.

## 18. Upgrades, Maintenance, and Service Health Reviews

A service does not end after its first deployment. Runtimes, dependencies, base images, APIs, and policies all evolve.

Templates should create or link:

- Supported runtime/version policies.
- Dependency update automation and vulnerability alerts.
- Base image update paths.
- API/template compatibility guidance.
- Owners for upgrades and security findings.
- Review cadences for SLOs, cost, access, and documentation.
- Migration processes for breaking changes.

### 18.1. Tracking Drift

If a service diverges from the golden path configuration, the catalog or policy engine should detect drift at an appropriate level. Not every divergence must be forbidden, but it must be clear what state the service is in and who is accountable.

### 18.2. Maintenance Backlog

Owners must track unsupported dependencies, outdated images, unowned alerts, overdue runbooks, and over-budget resources. Without a maintenance backlog, services may keep running while steadily becoming harder to maintain.

### 18.3. Health Reviews

Based on tier, periodically review SLOs, incidents, change failures, support demand, cost, capacity, security posture, and owner validity. Reviews can be lightweight for low-criticality internal services and deeper for critical services.

## 19. Decommissioning and End-of-Life

Templates and catalogs should help service owners retire services safely. Repositories must not be abandoned while databases, secrets, DNS, and alerts continue running.

A retirement process may include:

1. Confirm owner and retirement reason.
2. Identify consumers, dependencies, and API callers.
3. Notify and execute migrations for consumers.
4. Stop accepting new traffic or jobs on schedule.
5. Export/archive data requiring retention and handle retention policies.
6. Revoke workload identities, secrets, and certificates.
7. Delete or reclaim compute, database, storage, network, and queues.
8. Remove obsolete alerts, dashboards, and scheduled workflows.
9. Update the catalog to `retired` and preserve history.
10. Verify costs, access, and resources are no longer unexpectedly active.

### 19.1. Do Not Delete Before Checking Consumers

A service may still be called by scheduled jobs or low-frequency consumers. Check access logs, dependency maps, and owner confirmation before deleting endpoints or data.

### 19.2. Retention and Evidence

Certain logs, audits, or datasets must be retained per policy. Retiring a service does not mean deleting all data immediately. Record the data owner, retention date, and deletion evidence when due.

### 19.3. Revoking Access After Retirement

Obsolete workload identities and secrets must be revoked. Deleting only the repository while credentials remain active leaves the attack surface intact.

## 20. Example: Template Generates an API Without Operations

Suppose a developer creates `invoice-api` from a TypeScript template. The repository contains source code, a Dockerfile, unit tests, and a build pipeline. The developer sees "Project created successfully" and assumes it is ready to deploy.

### 20.1. Discovered Gaps

- The catalog record has the service name but lacks an owner team.
- The pipeline only runs lint/test/build, without image scanning or artifact publishing.
- No workload identity exists; the developer uses a personal token to access the database.
- Deployment manifests lack readiness probes and resource requests.
- Logs lack service ID/correlation ID.
- No dashboards or SLOs exist.
- Alert routing is unconfigured.
- The README does not explain how to roll back or handle migrations.
- The database lacks backup/restore evidence.
- There is no cost center and no clarity on who cleans up staging resources.

### 20.2. Ordered Remediation

1. Confirm the owner team and service profile.
2. Create a complete catalog record and support route.
3. Complete the CI pipeline with security scans and artifact digests.
4. Provision workload identity and secret references through the IDP.
5. Add health/readiness probes and resource profiles.
6. Connect logs/metrics/traces and run telemetry smoke tests.
7. Define SLIs/SLOs, dashboards, alerts, and runbooks.
8. Confirm database backup/restore, retention, and migration strategies.
9. Set up quotas, cost tags, and TTLs for non-production resources.
10. Run a production readiness review prior to promotion.

### 20.3. Expected Outcome

Once complete, the developer has not just a repository, but also a service record, deployment path, identity, telemetry, support owner, and lifecycle tasks. The catalog reflects actual status—such as `operations_pending` until evidence is complete, transitioning to `production_ready` only afterward.

## 21. Example: Async Workers Require Different Operations Than APIs

A worker template creates a consumer that reads messages from a queue. If the template only creates code and a Dockerfile, the service can deploy yet lack any way to detect stuck messages or handle poison messages.

Additional requirements:

- Queue/topic owner and schema compatibility.
- Consumer identity and least-privilege permissions.
- Consumer lag and oldest message age metrics.
- Retry policy, backoff, and dead-letter queue.
- Idempotency and duplicate processing behavior.
- Replay procedure and poison message handling.
- Alerts when lag/dead-letter counts exceed thresholds.
- Runbooks for queue outages and provider throttling.
- Completion/freshness SLOs if the workload has deadlines.
- Capacity plans for concurrency and downstream rate limits.

The key point is that the operational baseline depends on workload type. API templates and worker templates can share ownership, identity, delivery, and catalog patterns, yet require distinct telemetry, SLOs, and runbooks.

## 22. Metrics to Evaluate Whether Templates Create Operable Services

Do not measure only the number of repositories created. Track the funnel from scaffold to operations.

| Metric | Meaning |
|---|---|
| Scaffold success rate | Percentage of projects successfully generated |
| First build success rate | Percentage of projects passing their first build |
| Time to first deployment | Duration from scaffold to first deployment |
| Time to production readiness | Duration from scaffold to complete readiness evidence |
| Operations completeness | Percentage of services with appropriate owner, telemetry, SLO, runbook, and support path |
| Owner coverage | Percentage of active services with a valid owner |
| Alert routing coverage | Percentage of production services with alerts routed to an accountable responder |
| Runbook coverage | Percentage of services per tier with a reviewed runbook |
| Secret posture coverage | Percentage of services using approved identity/secret mechanisms |
| Backup/restore coverage | Percentage of data-storing services with appropriate backup/restore evidence |
| Manual operations per service | Number of manual operational steps remaining after scaffold |
| Support cases per new service | Support demand generated during onboarding |
| Readiness gate failure rate | Percentage of services failing each requirement group |
| Time to remediate readiness gaps | Time to close gaps after scaffolding |
| Orphan/expired resource count | Unowned resources or resources past TTL |
| Decommission completion rate | Percentage of retired services cleanly torn down |

### 22.1. Funnel Tracking

A useful funnel is:

`scaffolded → build_verified → nonprod_deployed → operations_ready → production_ready → first_successful_operation`.

Analyze where services stall. If many projects stall after `build_verified`, deployment paths or ownership may be unclear. If production readiness fails mainly on alerts/runbooks, templates and enablement need improvement on operations.

### 22.2. Segment by Template and Tier

Compare readiness rates by template version, workload type, criticality, and team cohort. Never directly compare a prototype against a critical production API.

### 22.3. Measure Quality Alongside Adoption

High adoption with low operations completeness increases operational risk. Track adoption, first-use success, readiness, support demand, and reliability simultaneously.

## 23. Checklist Before Allowing Production

- [ ] Service has an ID, owner team, and backup contact.
- [ ] Service catalog has accurate metadata and lifecycle state.
- [ ] Runtime and dependencies fall within supported policies.
- [ ] CI runs lint, tests, scans, and builds.
- [ ] Artifacts are published and identified by digest.
- [ ] Deployment pipeline includes environment promotion and a rollback plan.
- [ ] Workload identity and secrets are configured securely.
- [ ] No hardcoded credentials or personal tokens exist.
- [ ] Logs, metrics, traces, and health checks are working.
- [ ] Dashboards and alerts have owners/routes.
- [ ] SLIs/SLOs fit the workload and criticality.
- [ ] Runbook covers diagnostics, containment, recovery, and escalation.
- [ ] On-call/support model is confirmed.
- [ ] Data classification, retention, and data owner are clear.
- [ ] Backup/restore are configured and tested as required.
- [ ] Quotas, resource tags, cost center, and capacity plan are complete.
- [ ] Preview/staging resources have TTLs and cleanup owners.
- [ ] Documentation and examples have owners, versions, and review dates.
- [ ] Upgrade, vulnerability remediation, and maintenance owners are clear.
- [ ] Change, incident, and decommissioning paths exist.
- [ ] Approved exceptions have scope, approver, and expiry.
- [ ] Readiness evidence is stored and the catalog reflects real state.

## 24. Mistakes to Avoid

**Treating repository creation as completion.** Scaffolding only creates the starting point. Track through first successful use and operational readiness.

**One template for every workload.** APIs, workers, batch jobs, and data services have different operational needs. Use profiles/tiers with appropriate baselines.

**Creating placeholder files to check a box.** Empty runbooks or dashboards do not create operational capability. Require real evidence.

**Leaving application teams to hunt down every capability.** Developers end up wiring secrets, monitoring, and deployments manually. Integrate shared capabilities into golden paths.

**No owner after scaffolding.** Alerts and incidents go unreceived. Require an owner before creating the service and verify the owner remains valid.

**Build-only pipelines.** No release, promotion, rollback, or artifact provenance. Verify the full delivery path.

**Using personal credentials for workloads.** Credentials are hard to rotate and unlinked from the service lifecycle. Use workload identities and secrets managers.

**Skipping telemetry checks.** Services may run while remaining impossible to diagnose. Run smoke tests for logs, metrics, traces, and alert routing.

**No backup/restore plan.** Data can be lost in an incident. Define RPO/RTO and test restores according to tier.

**Ignoring cost and TTL management.** Temporary resources persist long-term with no owner. Attach metadata, budgets, and cleanup policies.

**No decommissioning path.** Deprecated services leave active credentials and resources behind. Manage retirement right from the catalog/lifecycle.

## 25. Applied Exercise

A developer creates an `orders-worker` service from a template. The repository, Dockerfile, and CI build are generated successfully. After a test deployment, the team discovers the worker lacks a consumer lag dashboard, has no dead-letter queue, pulls credentials from a personal token, and has no on-call owner.

Explain why a scaffold success status is insufficient to conclude the service is ready to operate. Classify the gaps across ownership, delivery, identity/secrets, observability, reliability, support, and lifecycle. Design a readiness checklist for the worker, specifying automatically verifiable evidence and decisions requiring owner approval.

Next, build a workflow from scaffold to production readiness covering the service catalog, build, non-production deploy, telemetry verification, SLO/runbook, approval, and promotion. Simulate rising consumer lag and dead-letter queue accumulation; describe the alerts, runbook, owner, and recovery. Finally, propose metrics to evaluate whether the new template reduces manual work and yields operable services rather than merely increasing the count of generated repositories.

## Conclusion

A template successfully creating a project only completes the scaffolding step. A service needs a clear owner, delivery pipeline, identity/secrets, observability, SLOs, support, recovery, cost, and lifecycle before it can be considered ready to operate. The IDP should connect templates to the service catalog, readiness gates, and shared capabilities so developers know their next steps while the platform team has evidence of completeness. By measuring from scaffold through production readiness and first successful operation, organizations can catch gaps early, reduce manual support, and avoid spawning many new services with no one or no process accountable for operating them.
