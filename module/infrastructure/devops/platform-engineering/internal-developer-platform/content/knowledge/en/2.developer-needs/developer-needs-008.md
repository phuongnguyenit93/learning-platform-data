# Identifying Different Needs of New Services vs. Existing Operational Applications

## 1. Two Usage Contexts, Two Types of Outcomes Developers Need

An **Internal Developer Platform (IDP)** is designed as an **internal product** helping developers create services, provision resources, deploy, and operate via supported paths (*golden paths*). Common capabilities include a **service catalog, software templates, self-service APIs, policy checks, service lifecycle management, CI/CD, and observability**.

However, a developer **creating a brand-new service** and a developer **caring for an application running in production for years** do not start from the same conditions:

- For new services (*greenfield*), users want **a compliant starting point, fast first outcomes, and no manual infrastructure wiring**.
- For existing applications (*brownfield*), users want **to improve deployment and operations without disrupting the service, losing data, breaking contracts, or erasing existing knowledge**.

The very same "Create Service" button can be hugely valuable when starting from scratch, yet nearly useless to a team updating pipelines for a system with a production database, many consumers, and years of accumulated manual configs. Forcing a brownfield team to regenerate a repository from a new template can trigger the exact risks users need to avoid.

**Core principle:** an IDP must support **different jobs across the service lifecycle**, never equating "onboard onto the platform" with "create a new service." Both contexts can share the catalog, identity, APIs, and guardrails, while needing **different entry points, journeys, completion criteria, and risk management**.

Learning objectives:

1. Distinguish greenfield, brownfield, and hybrid transition cases in between.
2. Describe Jobs-to-be-Done (JTBDs), contexts, and outcomes for each developer group.
3. Gather evidence on bottlenecks, compatibility, dependencies, and operational debt.
4. Design shared platform capabilities supporting distinct **create** and **adopt/modernize** paths.
5. Apply golden paths and guardrails calibrated to risk level.
6. Separately measure initialization speed against adoption/upgrade quality for existing apps without trading away reliability.

## 2. Properly Defining Greenfield, Brownfield, and Cases in Between

### 2.1. New Services (Greenfield)

**Greenfield** in this lesson refers to initializing a service unit where the organization **has no existing application requiring compatibility preservation or uninterrupted operations**. Users can adopt standard templates, pipelines, naming, metadata, security, and observability right from day one.

Example: a team builds a new notification ingestion service with no production consumers or historical data yet, needing an HTTP API in staging. This creates an opportunity to pre-set owner, workload identity, CI/CD, tests, logs/metrics, and quotas per a supported profile.

Greenfield **does not mean zero risk**: a new service might handle sensitive info, integrate with production systems, or carry strict SLAs from launch. Controls depend on data sensitivity, permissions, and impact—not simply "new" versus "old."

### 2.2. Existing Operational Applications (Brownfield)

**Brownfield** refers to changing or adopting **an existing application/system** carrying state, users, data, consumers, configuration history, or operational accountability that must be preserved. Activities may include:

- Onboarding a running service into the service catalog without changing where it deploys.
- Adding CI/CD and policy checks to an app currently deployed by legacy scripts.
- Incrementally improving workload permissions, secrets, logging, or alerting.
- Standardizing resource provisioning and reclaiming active resources.
- Upgrading runtimes, libraries, database engines, or execution platforms.
- Migrating workloads to new infrastructure under controlled plans.
- Reducing manual operations and reliance on long-tenured specialists.

**Not every brownfield system is "legacy" or needs a rewrite.** A service built last year on a supported framework is still brownfield once it has deployments, data, and consumers requiring stability. Conversely, a brand-new product built inside a repository cloned from an old system can inherit brownfield constraints from day one.

### 2.3. Hybrid Cases

| Situation | Characteristics | Appropriate Perspective |
| --- | --- | --- |
| New microservice, no production consumers | Classic greenfield | Create via golden path from scratch |
| New service replacing an older API | Greenfield code, brownfield contracts and data | Must manage compatibility, traffic shifting, and rollback |
| Onboarding an existing repository into catalog | Brownfield, not necessarily migrating workload | Use *register/adopt* path |
| Adding a new database to an existing prod service | New resource in a brownfield context | Ensure permissions, data migration, and deploy safety |
| Extracting a module from a running monolith | Brownfield with greenfield piece | Maintain consistency and contracts across systems |
| New service from template handling sensitive data | Greenfield yet high risk | Defaults and approvals matching protection requirements |
| Upgrading templates for services generated from older templates | Lifecycle brownfield | Do not assume updating a template auto-updates existing repos |

Instead of asking "is this service old or new?", ask **what existing state, dependencies, contracts, or operations must not break**.

## 3. Comparing Two End-to-End Jobs-to-be-Done

### 3.1. JTBD for New Services

> **When** I start a new HTTP API for my team, **I want** to create a repository and deploy a compliant service to staging, **so I can** start writing features without designing pipelines, identity, logging, and safety configs from scratch.

**Start:** developer has a business need and wants to initialize a service of a supported workload type.

**Meaningful end:** service deploys to target environment, has an owner, passes tests/policies, and the user can locate endpoints, logs/metrics, and next steps. Repository creation alone **is not enough**.

### 3.2. JTBD for Existing Operational Applications

> **When** I onboard or improve a production service with existing consumers and data, **I want** to adopt standard platform capabilities incrementally, **so I can** cut deployment and incident effort while preserving existing behavior, permissions, data, recoverability, and service commitments.

**Start:** service already exists, has an owner (or lacks clear owner/metadata), and has active deployment and operational paths needing assessment.

**Meaningful end:** chosen capabilities genuinely operate on the existing system, risks are controlled, compatibility and operational criteria pass; verified evidence, an accountable owner, and a rollback path exist if changes misbehave.

Brownfield need not end with "100% migrated onto the new platform." For a catalog-registration pilot, completion may simply mean **accurate ownership metadata, valid operational links, and zero disruption to current deployments**.

### 3.3. Comparison Table from the User's Perspective

| Aspect | New Services (Greenfield) | Existing Operational Apps (Brownfield) |
| --- | --- | --- |
| Top goal | Ship first service quickly and compliantly | Continuously improve without breaking what runs |
| Starting point | Pick workload type, owner, template | Inventory repository, runtime, pipeline, data, owner, dependencies |
| Key question | "Where do I start and which template do I pick?" | "What's running, who uses it, and what breaks if I change it?" |
| Configuration | Can apply consistent defaults | Has drift, exceptions, legacy flags, and compatibility constraints |
| Resources | Create new; quotas and permissions by profile | Discover, import metadata, reconcile, and modify existing resources |
| Data | May lack real data yet | Has data, schemas, backups, retention rules, and recovery needs |
| Consumers | None yet or experimental | Clients, batches, jobs, and integrations possibly under-documented |
| Deployment | Time to first deploy | Change risk, rollout, rollback, release continuity |
| Security | Enforce policies upfront | Reduce drift and over-privilege without causing outages |
| Operations | Set up owner, alerts, runbooks from scratch | Inherit and refine alerts/runbooks, SLOs, on-call rotations |
| Critical failures | Initialization fails, missing permissions, wrong template | Regressions, downtime, data loss, lost rollback capability |
| Success criteria | Usable service, complete metadata/telemetry | Safe transition, better ops, zero SLA breaches |
| Access channels | Portal/templates, CLI, API | Import/discovery, audits, diffs, change workflows, API/CLI |
| Stakeholders | Developer, platform, security, tech lead | Plus SRE, DBA/data owner, consumers, change approvers, business owners |

Both groups can share **the same identity, catalog, policy, and observability capabilities**; they differ mainly in boundaries, intake, change sequencing, and verification evidence.

## 4. Specific Needs When Creating New Services

Greenfield should follow **good defaults, role-appropriate choices, and short time to first verified outcome**.

### 4.1. Discovering Supported Paths

Developers need to know:

- Which template fits HTTP APIs, workers, batch jobs, or event consumers?
- Which workloads, runtimes, versions, and environments are supported?
- Who owns the template, whom to ask on failure, and what the version policy is?
- Which resources and quota limits will be created?
- Are examples, docs, and next steps tailored to experience level?

A sleek portal that hides which templates are actively maintained still frustrates users. Catalogs and template descriptions should help users choose **the right path**, not just list tool names.

### 4.2. Initializing with Safe Defaults

For standard workloads, components generated/checked by default include:

| Component | Purpose |
| --- | --- |
| Repository & code structure | Tested starting point instead of copying ambiguous old repos |
| Service ID & owner | Consistent identity for lifecycle governance |
| CI pipeline | Standardized build, tests, security checks, and metadata |
| Deployment config | Staging deploy path with clear conditions and status |
| Workload identity & secret refs | Avoid ad-hoc permissions or committing secrets into code |
| Minimal logs, metrics, tracing | Observability immediately post-deploy |
| Starter runbook | How to verify results, recover common errors, and contact support |
| Quota / profile | Users pick meaningful needs rather than filling dozens of infra fields |

Offer **bounded advanced options** for meaningful decisions like workload type, environment, and resource profile. Never simplify by granting broad permissions or skipping policy checks.

### 4.3. Self-Service for Newcomers and Repeat Users

Newcomers may benefit from wizards explaining steps clearly. Familiar developers often prefer calling APIs/CLIs from terminals or pipelines. Both channels should share **identical provisioning contracts, policies, and statuses**, avoiding discrepancies where the portal allows what the CLI rejects or vice versa.

True self-service means users **reach a usable outcome** without waiting on manual off-path help. HTTP **202 Accepted**, a "Success" button, or a created repo alone is insufficient end-to-end evidence.

### 4.4. Preventing Brownfield Debt from Day One

Every new service becomes an operational system once used. Thus the initial golden path must lay groundwork for:

- Updating owners when people or teams change.
- Managing template, runtime, and policy versions.
- Adjusting resources/quotas and reclaiming them at decommissioning.
- Inspecting deployment history, rollbacks, and incident investigation paths.
- Staying compatible with the service catalog and telemetry throughout its lifecycle.

If templates scaffold code fast while lacking upgrade paths or ownership governance, the platform **generates harder-to-maintain brownfield services** every time someone clicks Create.

## 5. Specific Needs of Existing Operational Applications

Brownfield starts from **a real system needing protection**, not a blank slate. Before proposing new standards, map the current state and what cannot change arbitrarily.

### 5.1. Discovering Existing Assets and Accountability

First questions to ask:

1. On which clusters/VMs/platforms and environments does the service currently run?
2. Where live the repository, builds, artifact registry, pipelines, manifests/IaC, and current deploy mechanics?
3. Which team owns it, who is on-call, and who approves production changes?
4. Where is data stored, who owns the schema, and what are backup/retention/recovery rules?
5. Which consumers, API contracts, cron jobs, and external integrations depend on it?
6. Are any configs or secrets managed manually?
7. Where are SLOs, runbooks, dashboards, alerts, and incident histories—and are they trustworthy?
8. Which past changes caused outages or required rollbacks?

Never treat "missing from catalog" as "no service exists." Authoritative info may be scattered; provide **discovery/import and reconciliation** with accountable owners.

### 5.2. Preserving Compatibility and Bounding Blast Radius

Brownfield cares deeply about:

- **API compatibility:** endpoints, schemas, auth, error semantics, and older clients.
- **Data compatibility:** schema migrations, historical data, backups, restores, consistency.
- **Runtime compatibility:** versions, libraries, container images, OS, frameworks.
- **Deployment continuity:** scheduled jobs, rollouts, readiness gates, rollbacks, change windows.
- **Network / identity:** DNS, certificates, firewalls, service accounts, secret rotation.
- **Operational contracts:** SLOs, alerting, incident response, backup/restore, capacity.

Any change can have a *blast radius* wider than the edited repository. Moving a service into a standard container, for instance, can simultaneously change IPs, identities, DB connection paths, and log formats. The platform team must help users identify and verify impacts, not just generate fresh manifests.

### 5.3. Incremental Adoption Instead of "Rip and Replace"

A brownfield journey can be split into independent levels:

1. **Discover:** know which services run, their data sources, and real owners.
2. **Register:** bring trustworthy metadata into the catalog without touching runtime.
3. **Observe:** link accurate dashboards, runbooks, deployment history, alerts, and on-call.
4. **Assess/Control:** run policy checks, inventory permissions/quotas, and evaluate drift.
5. **Standardize workflows:** move repetitive CI/CD or provisioning steps onto shared APIs/pipelines.
6. **Modernize when justified:** upgrade runtimes, migrate infra, or change deploy strategies with verified plans and rollbacks.

Not every service must complete all six levels in one quarter. Each level's output should be a **working, verified capability**, rather than a vague "migrated" badge.

### 5.4. Value of an "Adopt Existing" Path

A brownfield-friendly IDP should allow:

- Registering existing services by service ID/owner while checking for ID collisions.
- Reading or linking existing repositories, pipelines, runtimes, environments, and ops contacts.
- Viewing a **diff** between current state and target standard instead of blindly overwriting configs.
- Picking improvements by safety level, with dry runs/plans where fitting.
- Separating what can be self-served from what requires approvals or dependency owners.
- Tracking progress, errors, paused states, and verification evidence.
- Keeping current deployments running while adopting non-disruptive capabilities.

This separates **"create a service from template"** from **"bring an existing service into the IDP ecosystem."** Both matter, and today's template cannot be assumed to automatically update every app ever built.

## 6. Segmenting by Risk and Applicability, Not Just Application Age

Do not carve two rigid paths and force every service into one or the other. A brownfield staging service with synthetic data might swap pipelines fairly easily; a greenfield payment service may demand strict controls.

| Segmentation Axis | Questions to Answer | Design Implications |
| --- | --- | --- |
| **Data / state** | Stateless or stateful? Data needing preservation, restore mechanics? | Migrations, backups, rollbacks, schema compatibility |
| **Criticality** | RTO/RPO, SLOs, financial/customer impact? | Change windows, approvals, canaries, risk monitoring |
| **Compatibility** | How many consumers, versioned contracts, hard-to-change dependencies? | Contract tests, dual-runs, gradual traffic shifts |
| **Drift level** | How far do configs, identity, runtime, and resources deviate? | Remediation order, exceptions, automation scope |
| **Current deploy method** | Manual, scripts, CI/CD, GitOps? | Incremental adoption strategy |
| **Ownership** | Complete owners/runbooks, or did knowledgeable staff move on? | Discovery, knowledge capture, verification steps |
| **Environments** | Are dev/staging/production comparable? | Pilots/simulations and verifiability |
| **Lifecycle** | Newly built, steady-state, slated for retirement, needs migration? | Invest in standardization vs. sunsetting path |
| **Scale** | Traffic, batch windows, quotas, resource limits? | Capacity planning and profile configuration |

Examples:

| Case | Useful Classification | Starting Direction |
| --- | --- | --- |
| New stateless HTTP API in staging | Standard greenfield, relatively low risk | Template + service-creation golden path |
| Multi-year prod API with many clients | Brownfield with compatibility constraints | Inventory, contract tests, phased rollout |
| Monolith with transactional database | Stateful brownfield, data risk | Dependency map, backup/restore, migration plan |
| Newly created service already serving live traffic/data | Operational system despite young age | Manage changes like brownfield |
| Infrequent legacy batch job slated for shutdown | Late-lifecycle brownfield | Standardize metadata/audits; prioritize sunset over full migration |

**Assessing real change risk matters more than greenfield/brownfield labels.**

## 7. User Research Across Both Contexts

To design the IDP well, don't just ask developers if they like a new portal or tool. Capture **a recent end-to-end task** in each context and triangulate with real data.

### 7.1. Questions for Creators of New Services

1. When was the last time you needed a new service? What outcome did you need?
2. What info guided your choice of template, runtime, and environment?
3. Which config choices required asking someone else or copying an old repo?
4. Did you use the portal, CLI, API, or tickets? Why?
5. Which steps caused waits, rework, or abandoning the golden path?
6. How did you verify the service deployed cleanly with valid logs and owner?
7. After first deploy, what extra operational setup did you do outside the template?

### 7.2. Questions for Owners of Running Applications

1. Who is the owner and which teams/consumers depend on the current service?
2. When did you last change its pipeline, secrets, runtime, quota, or policies?
3. What worries you most when asked to move onto a standard path?
4. Which configs cannot change, which data must stay intact, and what client contracts exist?
5. Is there a production-like way to test without impacting real users?
6. If a change fails, do you know how to roll back and who is accountable?
7. Which repetitive manual tasks could be standardized without migrating the service?
8. What makes a change worth doing: faster deploys, fewer incidents, clear ownership, runtime upgrades, or security compliance?

### 7.3. Interview Risk Bearers Too

Do not interview only developers. For production brownfield, involve **SRE/on-call, DBAs or data owners, security, API/consumer teams, tech leads, and change approvers**. They surface impacts invisible to UI builders—such as overnight batch jobs, irreversible schema changes, or alerts coupled to old runtimes.

A "fast self-deploy" right for staging cannot copy-paste directly onto a production service bound by mandatory change controls. Multi-role interviews aim to **set proportional contracts and controls**, not pile on unnecessary approvals.

### 7.4. Triangulating Against Real Behavior

| Source | New Services | Existing Operational Apps |
| --- | --- | --- |
| Observation | Pick template, fill inputs, run pipeline, locate endpoint | Inspect diff, find owner, rollout, debug errors/rollbacks |
| Tickets | Missing repo permissions, wrong template, first CI failure | Change support, legacy access grants, config drift, runtime upgrades |
| Event telemetry | Start create, template picked, deploy verified, first-pass success | Assessed, plan approved, migration step, validation, rollback |
| Repository / CI | Template version, initial scaffold configs | Existing pipelines, build scripts, lockfiles, drift, compatibility |
| Catalog / observability | Default owner and telemetry post-create | Owner accuracy, runbook links, alerts/SLOs, incident history |
| Post-task feedback | Ease of getting started and time to outcome | Confidence in change, risk clarity, recoverability |

When data conflicts, check scope: **repository_created** measures part of greenfield yet skips deploys; **migration_completed** might fire when an adoption plan finishes while consumers remain untested. Every metric must tie to what users actually need.

## 8. Two User Journeys That Must Not Be Forced into One Workflow

One way to spot differences is mapping **both journeys** and marking overlaps. They may meet at catalog, policies, and operations, yet their **decision order** differs sharply.

### 8.1. Greenfield Journey: From Idea to First Deploy

~~~mermaid
flowchart TD
    A[Developer needs new service] --> B[Discover workload types and supported templates]
    B --> C[Select valid owner, environment, and profile]
    C --> D{Identity and quota valid?}
    D -->|No| E[Return reason and fix / permission request path]
    E --> C
    D -->|Yes| F[Create repo, CI/CD, and catalog metadata]
    F --> G[Run build, tests, and policy checks]
    G --> H{Conditions pass?}
    H -->|No| I[Contextual error message and remediation]
    I --> G
    H -->|Yes| J[Deploy to target environment]
    J --> K[Verify endpoint, owner, logs, and metrics]
    K --> L[Complete job and hand over ops guidance]
~~~

**Common bottlenecks:** hard to choose templates, missing repo permissions, catching errors too late, created services with unfindable endpoints or dashboards. Most improve via **defaults, discoverability, upfront validation, and connected feedback**.

### 8.2. Brownfield Journey: From Inventory to Safe Change

~~~mermaid
flowchart TD
    A[Owner wants to adopt IDP capabilities for existing app] --> B[Discover service, repo, runtime, data, and dependencies]
    B --> C[Confirm owner and current operational path]
    C --> D[Assess drift, policies, and blast radius]
    D --> E{What change level is safe right now?}
    E -->|Metadata only| F[Register catalog and link ops without changing runtime]
    E -->|Change workflow / runtime| G[Create plan, diff, compatibility criteria, and rollback]
    G --> H[Verify permissions, fitting approvals, and rehearsal]
    H --> I[Phased rollout / canary / cutover as suited]
    I --> J{Meets behavior and SLO verification?}
    J -->|No| K[Stop, investigate, and controlled rollback / forward-fix]
    K --> G
    J -->|Yes| L[Lock in owner, runbook, monitoring, and adopted status]
    F --> L
~~~

This diagram does not imply every existing app must migrate runtimes. **Catalog registration and owner verification** can stand alone as a safer change than swapping pipelines or clusters in the same wave.

### 8.3. Shared Points vs. Non-Shareable Points

| Workflow Part | Shareable? | Reason |
| --- | --- | --- |
| Service ID and owner | Yes | Both require ownership, lookup, and audits |
| Policy decisions & least privilege | Shared core | Rules apply differently by context, risk, and environment |
| Request status tracking | Yes | Both need request IDs, owners, and failure reasons |
| Catalog & linked dashboards | Yes | Greenfield creates new; brownfield imports/reconciles |
| Repository creation templates | Mostly greenfield | Should not recreate repos serving live consumers |
| Dependency discovery & compatibility checks | Mostly brownfield | Must preserve live state and running contracts |
| Deployment / verification engine | Shareable once standardized | Brownfield often needs dedicated cutovers, rollbacks, rehearsals |
| Decommissioning / revocation workflow | Shareable across lifecycle | Must weigh data/retention and live consumers |

## 9. Designing the IDP: Shared Capabilities, Distinct Entry Points

Rather than building **two separate platforms**, design shared capabilities serving both paths under tailored policies, profiles, and preconditions.

### 9.1. Conceptual Architecture

~~~mermaid
flowchart TB
    subgraph ENTRY[Experiences and Entry Points]
      N[Create new service]
      B[Adopt / improve existing service]
      C[Catalog & runbooks]
      D[CLI / API / portal]
    end
    subgraph CORE[Shared IDP Capabilities]
      I[Service identity, owner, and metadata]
      P[Policies, quotas, approvals, and audits]
      W[Workflow / orchestration and status]
      O[Observability, events, and support]
    end
    subgraph SYSTEMS[Operational Systems]
      G[Git and CI/CD]
      H[Infra, IAM, secrets, and provisioning]
      S[Service runtime, databases, and telemetry]
    end
    N --> I
    B --> I
    C --> I
    D --> W
    N --> W
    B --> W
    I --> P
    W --> P
    W --> O
    W --> G
    W --> H
    W --> S
    O --> S
~~~

This is an **illustrative conceptual diagram**, prescribing no single tool or architecture. What matters is keeping **contracts for identity, policies, events, ownership, and status** consistent across interfaces and golden paths.

### 9.2. Product Choices That Must Differ

| Capability | For New Services | For Existing Services |
| --- | --- | --- |
| **Service catalog** | Create entry and owner at init; prevent ID collisions | Import, reconcile, and confirm owner; link legacy tools |
| **Software templates** | Generate repo, pipeline, and default configs | Suggest controlled diffs/patches; never overwrite blindly |
| **Self-service API** | Create/provision by profile | Discover/import/update with idempotency and change checks |
| **Golden path** | From template choice to verified deploy | Phased path: assess → plan → adopt → validate |
| **Policy / guardrails** | Compliant by default at creation | Assess current state, prioritize remediation, manage exceptions |
| **Observability** | Wire metrics/logs/tracing from start | Connect existing sources, keep continuity, verify alerts |
| **Platform operations** | Fast onboarding, maintained template/versions | Non-disruptive migration, compatibility, rollback support |

### 9.3. One Catalog Can Hold Both Groups

A catalog must not list only services generated by current templates. An organization's highest-risk services with live consumers often run on older repos or pipelines. Excluding them because they aren't "standardized yet" deprives on-call teams of critical lookup data.

A practical model can track:

- **Inventory status:** discovered, ownership_verified, catalog_registered.
- **Platform adoption:** not_assessed, partially_adopted, adopted_supported_capabilities.
- **Runtime / deployment profile:** where it runs, supported tech/versions.
- **Policy assessment:** compliant, exception_approved, action_required, not_yet_assessed.
- **Operational links:** dashboards, runbooks, on-call, incidents, deployment history.

These statuses **are not equivalent**. Registering a service in the catalog does not prove its runtime migrated, and an unassessed policy state **must never be read as compliant**.

## 10. Data and API Contracts Must Support Both "Create" and "Adopt"

When developers self-serve via portal, CLI, or automation, a meaningful contract matters more than a pretty UI: it states what users may do, which objects change, and what proof confirms completion.

### 10.1. Example Configuration for a New Service

~~~yaml
# Didactic example, not a production schema.
operation: create_service
service:
  id: notifications-api
  owner_group: messaging-team
  workload_type: http-api
  template: http-api-standard
  template_version: "2.1"
  environment: staging
  profile: small
expectations:
  - "Repository and pipeline have an owner"
  - "Tests and policy checks run before deploy"
  - "Staging endpoint is verified"
  - "Service appears in catalog with logs/metrics"
~~~

Greenfield input expresses **intent to create a new service**. Before execution, the IDP checks ID uniqueness, initiator permissions, quotas, template support, and policy rules. Afterward, it returns verifiable outputs.

### 10.2. Example Configuration for Adopting an Existing Service

~~~yaml
# Didactic example, not a production schema.
operation: adopt_existing_service
service:
  id: payments-api
  owner_group: payments-team
  repository_ref: "scm://payments/payments-api"
  environment: production
  runtime_profile: existing-k8s-workload
adoption_scope:
  - register_catalog
  - verify_ownership
  - attach_runbook_and_dashboards
change_controls:
  modify_runtime: false
  modify_network: false
  modify_data: false
  require_owner_acknowledgment: true
verification:
  - "Catalog points to the actual running service"
  - "Owner, on-call, and runbook are verified"
  - "Current deployment and permissions remain unchanged"
~~~

Brownfield input must specify **existing asset references**, permitted change scope, and invariants not to violate. If ownership isn't verified or IDs aren't reconciled, block risky actions rather than generating a duplicate with a similar name.

### 10.3. Do Not Treat Every Request as Synchronous

For long jobs like provisioning, assessing, or migrating, APIs can return a request ID and **intermediate status**. Example:

~~~http
POST /platform/v1/service-adoptions
Content-Type: application/json
Idempotency-Key: adopt-payments-catalog-01

{
  "service_id": "payments-api",
  "scope": ["register_catalog", "verify_ownership"]
}

HTTP/1.1 202 Accepted
Content-Type: application/json

{
  "request_id": "adoption-127",
  "state": "accepted",
  "status_url": "/platform/v1/requests/adoption-127"
}
~~~

**Accepted** only means the request was received, not finished. A timed-out call may still have created resources; use idempotency, status lookup, and safe reconciliation. APIs must enforce policies, least privilege, audits, and ownership for both create and adopt, even when the portal isn't used.

### 10.4. Brownfield Adoption Workflow States

Define clear, meaningful states:

| State | Meaning |
| --- | --- |
| **discovered** | Evidence shows service exists, though owner/metadata may be unverified |
| **ownership_verified** | Authorized person confirmed owner and referenced assets |
| **assessed** | Current state, dependencies, policy gaps, and risks recorded |
| **planned** | Change plan/scope, rollback criteria, and execution conditions set |
| **in_progress** | Applying authorized parts; tracking progress |
| **validation_pending** | Technical step applied, awaiting final outcome verification |
| **adopted** | In-scope capabilities meet acceptance criteria |
| **blocked** | Halted by missing permissions, data, policies, or dependencies; has reason and owner |
| **rollback_in_progress** | Restoring per defined plan |
| **failed / cancelled** | Unmet or stopped; retain audit and true resource state |

**Adopted must state its scope.** A service adopted for catalog visibility may still deploy via its old pipeline; never report "100% on the IDP" if readers assume that means fully standardized deployments and infrastructure.

## 11. For Brownfield, Migration Is a Separate Decision, Not the Definition of Onboarding

One costly mistake is equating **IDP onboarding** with **migrating the entire app to a new cluster, pipeline, or runtime**. Substantial value arrives prior to migration: catalog, owners, runbooks, policy visibility, observability links, and status-tracked resource requests.

### 11.1. Separating Intervention Levels

| Intervention Level | Examples | Risks to Check |
| --- | --- | --- |
| **Observe / register** | Import to catalog, verify owner, link dashboards | Bad data, metadata access permissions, overwriting authoritative sources |
| **Non-runtime checks** | Run policy scans, build scorecards, inspect drift | False positives, read permissions, sensitive info exposure |
| **Add capabilities** | Attach standard logs, alerts, or new CI checks | Build impact, alert noise, plugin compatibility |
| **Change deploy workflow** | Move to supported pipeline, keep runtime | Artifact differences, rollbacks, permissions, release windows |
| **Change runtime / infra** | Move clusters, VM/container, network, secrets | Traffic, identity, DNS, capacity, data flow, downtime |
| **Change data / architecture** | Migrate DB, split monolith, alter event contracts | Data integrity, consumers, backward compatibility, recovery |

Risk usually climbs when touching **data, live traffic, and external contracts**. Do not rely solely on service age scores; evaluate real threat models and change risks.

### 11.2. Pre-Change Checklist for Risky Changes

1. **Owner:** who decides scope, executes, and owns incident response?
2. **Baseline:** what are current SLOs, error rates, traffic, latency, resource use, and backups?
3. **Dependent assets:** are API consumers, jobs, queues, databases, and external integrations mapped?
4. **Test plan:** compatibility, contract, performance, and security tests suited to the change.
5. **Recoverability:** is rollback genuinely possible after schema/data changes? If not, are forward-fix and backup/restore tested?
6. **Rollout:** do canary, blue/green, or batched shifts preserve state and data consistency?
7. **Observability:** which signals confirm post-change safety? Who is on-call and when do we halt?
8. **Change window / approvals:** are environment and data-class prerequisites satisfied?
9. **Rollback & communication plan:** how do users/consumers report issues and recover?
10. **Post-change verification:** did outcomes pass end-to-end criteria, beyond "job completed"?

**Never promise a data migration rolls back at the push of a button.** Incompatible schema edits or writes to the new system can block simple rollbacks, demanding dedicated migration and data-recovery strategies.

### 11.3. Standardize Reusable Pieces, Preserve Fitting Decision Rights

An IDP can standardize **assessment schemas, event logs, plan templates, contract tests, policy decisions, metric links, and statuses**. Yet owners of operational apps must co-decide traffic shifts, data handling, and risk acceptance. The platform automates common plumbing; it never replaces operational accountability and business judgment.

## 12. Guardrails: Same Principles, Different Enforcement

IDP consistency does not mean **identical controls** for every case. The platform enforces shared principles—**least privilege, quotas, audits, owners, data protection, and recoverability**—while adjusting enforcement to environment, data class, criticality, and current state.

### 12.1. Enforcing Upfront vs. Handling Drift

| Area | For Greenfield | For Brownfield |
| --- | --- | --- |
| Identity / IAM | Provision standard identity; block excess permissions at creation | Inventory actual permissions; diff against target policy; trim incrementally without outages |
| Secrets | Use approved secret references and injection from day one | Detect hardcoded or scattered secrets; plan rotation without breaking connections |
| Network | Assign network profile/policy by workload | Analyze live flows, consumers, and firewalls before changing |
| Resource quotas | Check profile before provisioning | Reconcile usage and capacity; avoid sudden quota cuts causing outages |
| CI/CD policies | Bundle checks in starter templates | Run checks in audit/pilot mode, fix false positives, then plan enforcement |
| Metadata / owner | Require valid owner on registration | Verify real owner, data source, and quality before automating |
| Audit | Record creation and all edits from day one | Link existing history where possible; never fabricate past audits |
| Backup / restore | Pick fitting profile and test before critical data arrives | Verify current plans, test restores and migrations per data needs |

Brownfield often carries gaps between **desired state** and **actual state**. Guardrails should offer practical handling: block new risky changes, schedule prioritized remediation, and track time-bound exceptions. Never auto-"reset everything to defaults" if doing so breaks live workloads.

### 12.2. Choosing Intervention Levels Based on Conditions

A policy engine can return:

1. **Allow:** standard action proceeds within current permissions/quotas.
2. **Deny with guidance:** clear rejection reason, condition to fix, and valid support path.
3. **Approval required:** risky change or exception needing an authorized decision.
4. **Assess only:** flags drift or potential violations, logging and scheduling remediation safely.

This is a **design taxonomy**, not a mandatory state set for a specific policy engine. What matters is keeping decisions distinct from opaque errors and tracing every action.

### 12.3. "Security Shift-Left" Examples in Both Contexts

For a new API, templates pre-configure proper secret references and run CI policy checks. Developers catch errors before deployment, while real data isn't present and fixes are cheap.

For an existing API reading legacy environment secrets, rotating every secret simultaneously risks connection failures. A fitting path **inventories current state, classifies assets, prepares new secret delivery, pilots on a subset of workloads, monitors results, then shifts gradually**.

Both aim for **zero leaked secrets and least privilege**, yet brownfield demands an observable, recoverable transition plan.

## 13. Measuring Experience Differently by Mission

Different needs demand **different outcome metrics**. A generic dashboard showing "services in catalog" will not tell whether greenfield starts faster or brownfield changes safely.

### 13.1. Metrics for New Services

| Outcome to Improve | Suggested Metric | Notes |
| --- | --- | --- |
| Fast first service | **Time to first verified deploy** | From job start to verified endpoint/health, not just repo created |
| Self-service | **First-time self-service completion rate** | Count eligible cases; separate with/without manual assistance |
| Compliant defaults | Share of services with complete owner, CI/tests, policies, logs/metrics | Verify actual runtime outputs, not template fields |
| Less rework | **First-pass success**, retries/rework per case | Separate safe internal retries from user trial-and-error |
| Discoverability | Rate of picking the right template and finishing supported path | Segment by workload and newcomer vs. veteran |
| Support load | Tickets or support minutes per case | Remember some drop-offs never file tickets |

**Illustrative example:** 40 eligible staging HTTP API creation jobs finished or matured; 30 passed verified deploy criteria. Completion rate = 30/40 = **75%** under that definition. Counting only 36 created repos to report "90% complete" misleads.

### 13.2. Metrics for Existing Operational Applications

| Outcome to Improve | Suggested Metric | Notes |
| --- | --- | --- |
| Asset & accountability visibility | Share of discovered services with **verified** owner and runbook | Do not treat unverified metadata imports as fully adopted |
| Safe capability adoption | Share of **eligible services** completing adoption by **scope** | Catalog-only scope differs from pipeline change scope |
| Lower operational friction post-adopt | Deploy/change lead time or ticket load on comparable work | Compare matching cohorts and policies |
| Preserve reliability | Change-related incidents, regressions, rollbacks, SLO/error budget | Never interpret one incident-free period as absolute safety |
| Remediate drift | Share of policy gaps fixed; exceptions with owners and expiry | Never equate unassessed with compliant |
| Upgrade support | Safe version upgrade time; services blocked by dependencies | Track services unable to migrate immediately too |
| Lifecycle hygiene | Orphaned resources, services slated for sunset, timely deprecations | Prevent operational debt buildup |

For brownfield, "services migrated" is an output; **value** ties to operability, security, lower toil, and intact contracts. Unnecessary migrations done merely to boost adoption percentages can worsen outcomes.

### 13.3. Do Not Share the Same Denominator for Both Adoption Types

If an org has 200 running services and 20 new services created this quarter, they cannot merge into a single denominator of "220 services needing the golden path" without specifying applicability:

- **Greenfield adoption:** share of **new service jobs in supported workload types** using the right golden path.
- **Brownfield catalog coverage:** share of **in-scope existing services** with verified owner/metadata.
- **Brownfield capability adoption:** share of **eligible existing services** finishing adoption and verification within scope.
- **Modernization success:** share of **eligible changes** meeting agreed compatibility, reliability, and operational outcomes.

Each metric has its own **denominator, observation window, open-state rules, exclusions, and data sources**. Never average them into one "IDP maturity score" when they measure non-comparable jobs.

### 13.4. Suggested Event Telemetry by Path

| Greenfield Event | Brownfield Event | Shared Useful Fields |
| --- | --- | --- |
| service_creation_started | service_discovered | case_id, service_id, occurred_at |
| template_selected | ownership_verified | owner_group, source_system |
| repository_created | adoption_assessed | environment, workload_type |
| deployment_started | change_plan_prepared | stage, reason_code |
| deployment_verified | compatibility_verified | attempt_id, outcome |
| service_creation_completed | capability_adoption_completed | policy_version, correlation_id |
| service_creation_abandoned | migration_paused / rolled_back | actor_role (if needed), audit ref |

You don't need events named identically to the table; this is a **taxonomy guide**. What matters is **correlating one case across systems**, separating retries, and recording clear reasons and state semantics. Never log tokens, customer data, or sensitive info unnecessary for measurement.

### 13.5. Guardrails and Burden-Shifting Metrics

Speeding up greenfield at the cost of ownerless or alertless services is not sustainable success. Cutting brownfield deploy times while spiking rollbacks, on-call pages, or data bugs is not progress either.

For both, track **effort across developers, platform, SRE, and security**, alongside:

- Over-privileged permissions and ownerless exceptions.
- Unreclaimed resources, anomalous quotas/costs.
- Pipeline, deploy, service health, and recovery failures.
- Tickets per 100 eligible jobs, manual support hours.
- Output verifiability and operational info findability.

Never use telemetry to rank employees; the goal is finding **work-system bottlenecks**.

## 14. Two Illustrative Scenarios: New Service vs. Running Production Service

All names, conditions, and figures below are **hypothetical for learning methodology**, not real company data.

### 14.1. Case A: Creating a New notifications-api

A team needs an internal notification HTTP API with no production traffic or historical data yet. They want a repository, pipeline, service identity, and staging deployment to build features.

**Hypothetical current-state observations:**

- Developers consult three docs to locate supported templates.
- They copy an old repo and manually wire CI/policies and dashboards.
- The first pipeline fails due to missing workload identity permissions.
- After repo creation, they don't know the staging endpoint or support contacts.

**Need:** a standard API creation path from one clear entry point with early validation, status visibility, and verified deploy proof.

**Experiment option:** HTTP API software template with mandatory owner, default CI/tests/policies, service-identity permissions, staging profile, linked dashboard, and debugging path in the catalog.

**Success criteria:** developers create and deploy the service to staging, know where to view logs/metrics, and need no manual help outside defined workflows. Measure P50/P90 time to first verified deploy, completion, and first-pass success on the same cohort.

### 14.2. Case B: Onboarding Production payments-api

A team operates a payment API with a production database, older client consumers, custom pipelines, and an active on-call schedule. They want clearer ownership, policy checks, and less manual deploy toil.

**Hypothetical current-state observations:**

- Catalog lacks an accurate service entry, yet the app serves live traffic.
- CI uses custom scripts and a legacy secret reference; deploys include manual approval.
- Several consumers depend on current schemas and error semantics.
- Dashboards/runbooks exist yet aren't linked to the repository.

**Applying a creation template directly:** risks creating duplicate services, altering network/identity configs, breaking rollback, or changing pipelines without checking consumers. This is a **risky transition**, not a simple "create service."

**Phased experiment option:**

1. Verify service ID, owner, and running infrastructure scope.
2. Import catalog entry; link dashboards, runbooks, on-call, and deployment history.
3. Assess policy gaps and changes doable without altering runtime.
4. Add policy checks in CI on an agreed schedule, distinguishing drift visibility from blocking new changes.
5. Pilot pipeline improvements with the service owner, including compatibility tests, rehearsal, and rollback plans.
6. Consider runtime/cluster moves only with clear business/operational value and passed safety assessments.

**Success criteria:** service adopts chosen capabilities with accurate ownership and ops links; post-change deployments are verifiable; zero rise in policy violations, regressions, or data-loss risks.

### 14.3. Decision Table Across Both Scenarios

| Question | notifications-api (New) | payments-api (Operational) |
| --- | --- | --- |
| Where to start? | Pick HTTP API template | Inventory repo, runtime, data, and consumers |
| When is it done? | Staging deploy and telemetry verified | In-scope adoption verified and app stays stable |
| Primary risks? | Ill-fitting template, missing config, no owner | Regressions, data, permissions, consumer impact, rollback |
| Priority IDP capabilities? | Create golden path, catalog registration, CI/policy | Catalog import, assessment, diffs, migration workflow |
| How much can automate? | Most standard steps in supported profile | Scope-dependent: auto-assess/metadata; controlled runtime shifts |
| Who participates? | Developer, platform, owner, fitting security | Plus SRE, DBA, consumers, change approvers as needed |
| How to measure? | First deploy verified, time-to-result, first-pass success | Adoption by scope, compatibility, rollback, SLOs, less manual toil |

### 14.4. Analyzing a Hybrid Request

If the team wants to build **notifications-v2** replacing the legacy notification API, it is no longer pure greenfield: live clients, historical data, DNS, queues, or event contracts must be preserved. Even if scaffolded from a new template, the path needs **brownfield assessment and traffic/data cutover planning**. This clearly shows "new code" alone does not determine risk class.

## 15. Translating Findings into the IDP Product Roadmap

When a platform serves both creators of new services and maintainers of existing apps, backlogs easily skew toward greenfield because "Create Service" demos well and measures easily. Yet brownfield often carries **higher overall value** when most critical systems already run in production.

### 15.1. Separating Opportunities from Solutions

| User Finding | Product Opportunity | Experiment Options |
| --- | --- | --- |
| New devs don't know supported templates | Cut discovery time and time to first service | Template descriptions, validation, Create path |
| Many prod services lack findable owners | Improve findability of reliable ops assets | Catalog import, owner reconciliation, runbook links |
| Legacy apps have policy drift yet high change risk | Reduce risk incrementally without downtime | Assessment, gap/diff reports, remediation workflows |
| Teams deploy via custom scripts | Cut deploy errors and repetitive toil | Standard pipelines, adapters for current paths, workload pilots |
| New services start fast yet resist upgrades a year later | Cut template-born lifecycle debt | Version management, upgrade guides, lifecycle APIs |
| Brownfield teams resist adoption fearing forced cluster moves | Lower barriers to useful capabilities | "Adopt catalog only" with non-runtime-changing scope |

Every proposal needs **evidence, cohort, desired outcome, and constraints**. Never assume "buying a new portal" fixes bad metadata or "rewriting the service" is the only route to standard CI/CD.

### 15.2. Two-Axis Prioritization: Value and Change Risk

A simple prioritization grid:

| | **Low Change Risk** | **High Change Risk** |
| --- | --- | --- |
| **High Value** | Pilot early, e.g., catalog owner verification or standard greenfield staging template | Deep discovery, phase work, prove recovery before rollout |
| **Unclear / Low Value** | Small test if cheap; clarify need before heavy build | Generally unsuited for broad automation; separate plan, trim scope, or defer |

Here, **risk** covers more than coding cost: compatibility, data, permissions, downtime, uncertainty, and recoverability. A high-risk use case mandated by safety/compliance **cannot be dropped merely because short-term value is hard to quantify**; it requires dedicated risk management.

### 15.3. Balanced Initial-Wave Portfolio

A portfolio might combine:

1. **Greenfield path:** create a widely used staging HTTP API with owner and telemetry.
2. **Lightweight brownfield path:** onboard existing services into catalog, verify owners, and link runbooks without changing runtime.
3. **Shared capabilities:** service identity, policy validation, workflow status, and event contracts.
4. **Deeper brownfield test:** on a fitting service, trial CI/observability or runtime upgrades with plans and rollbacks.

Not everything must launch at once. **Sequence by dependencies:** without reliable service identity, neither creating new services nor adopting existing ones governs cleanly. If most of the org needs ownership imports first, prioritize that over adding templates for more runtimes.

### 15.4. Tiered Adoption Paths Instead of One Compliance Standard

A practical roadmap can define capability support tiers:

| Adoption Tier | Meaning | Typical Application |
| --- | --- | --- |
| **Discoverable** | Service known; owner and operational location findable | Early brownfield |
| **Observable** | Linked logs/metrics/runbooks and clear support contacts | Both |
| **Policy-assessed** | Policy checks and gap reports active; transparent exception status | Brownfield needing remediation path |
| **Standard workflow** | One or more jobs run via verified standard APIs/CI/CD | Greenfield or ready brownfield |
| **Lifecycle-supported** | Owned upgrades, changes, incidents, deprecations, retirement | Mature stage for both |

These tiers are **explanatory models**, not formal certifications. One service can sit at different tiers across capabilities; record **exact scope and evidence**.

## 16. Validating with Two Pilots Carrying Distinct Success Criteria

The platform team can run two small pilots to avoid assuming one journey works for every app.

### 16.1. Greenfield Pilot: Create Staging API

**Participants:** developers trying the golden path for the first time and CLI/API-savvy developers, on a supported workload type.

**Scope:** HTTP API template, staging profile, default CI/tests/policies, owner/catalog, and observability.

**What to watch:**

1. Do users find the right path and understand inputs?
2. Can they create, deploy, and verify endpoints themselves?
3. How many cases need a platform engineer or exit the standard path?
4. Does the template produce safe configs with real owners/metrics?
5. On errors, do users know next steps and recover independently?

**Evaluation criteria:** completion rate, first-pass success, P50/P90 time to verified deploy, support/case, and guardrails on ownership, policies, and quotas.

### 16.2. Brownfield Pilot: Onboard an Existing Service

**Participants:** one or a few services with clear owners, not requiring mandatory runtime migration yet, with someone accountable for verification.

**Initial scope:** import readable metadata/configs, verify owner, link runbooks/dashboards, and assess policy gaps. If a later pilot swaps pipelines, treat that as a **separate change** with its own plan/rollback.

**What to watch:**

1. Do sources agree on service ID, owner, and runtime location?
2. Do links resolve accurately to repositories, pipelines, logs/metrics, and on-call?
3. Did any adopt step accidentally alter runtime, permissions, DNS, or resources?
4. Can responders find the service and handle incidents using the catalog?
5. Did the owner confirm outputs, or was it merely an automated import?
6. When hitting conflicts or missing permissions, are blocked states and fixes clear?

**Evaluation criteria:** verified metadata/owner rate, scoped completion rate, time to locate runbooks, import conflict count, and **zero out-of-scope changes**.

### 16.3. Responsible Comparisons

Never compare a 20-minute greenfield onboarding against a two-week production modernization to conclude brownfield support is worse. They are distinct jobs:

- **Greenfield:** measure time/effort from creation intent to verified first deploy.
- **Brownfield:** measure time/effort and safety of **a specific change scope** such as catalog registration, adding CI checks, or runtime migration.
- **Both:** measure autonomy, support, policies, ownership, reliability, and outcome visibility.

To track improvement, use **separate baselines per cohort and scope**, never a blended average.

### 16.4. Post-Pilot Decision Rules

| Observed Result | Sensible Action |
| --- | --- |
| Newcomers create services faster with proper controls | Standardize greenfield path and expand to similar workloads |
| Brownfield import succeeds yet owners are inaccurate | Fix ownership sources and update workflows before scaling imports |
| Brownfield adoption causes conflicts without reliable rollback | Narrow scope, improve diffs/validation, re-verify before runtime edits |
| Telemetry says success yet users ask for endpoints/runbooks | Fix completion definitions and result UX |
| Users exit golden path due to valid workload differences | Log exceptions; evaluate adding profiles/supported paths |
| Developer tickets drop while on-call hours jump | Re-evaluate total operational cost and support boundaries |

Pilot results must drive decisions to **keep, scale, fix, pause, or drop** a solution. Never scale a tool by default merely because engineering effort was sunk into building it.

## 17. Mistakes to Avoid

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Treating brownfield like a greenfield project | Duplicate services, lost configs, or live system disruptions | Provide dedicated discover/adopt/assess paths |
| Using app age as the sole risk gauge | Misses young services already carrying live traffic/data | Evaluate state, consumers, SLOs, blast radius, and restore capability |
| Requiring migration just to use the catalog | Most critical services stay invisible outside inventory | Allow registration/observability without changing runtime |
| Equating "in catalog" with fully standardized | Misreports adoption; hides CI/observability gaps | Track adoption by capability and scope |
| Auto-reapplying new templates onto existing repos | Overwrites essential configs; causes regressions | Use diffs, upgrade plans, versioning, and testing |
| Treating HTTP Accepted as complete | Resources still provisioning or awaiting verification | Separate request states from final outcomes |
| Conflating migration projects with adoption | Huge roadmaps delivering no incremental value | Separate registration, assessment, workflows, and runtime changes |
| Cutting prod permissions/quotas abruptly for compliance | Outages and lost recoverability | Assess drift, phase remediation, use fitting approvals |
| Measuring only repo creation time | Misses deploys, permissions, logging, owners | Measure through first verified deploy |
| Counting only migrated services | Incentivizes needless changes; masks risks | Measure scoped outcomes, compatibility, SLOs, and support |
| Asking only portal users | Misses scripts, CLIs, and off-platform operations | Interview and instrument across channels |
| Onboarding without verifying owners | Nobody authorized to verify outputs or respond to incidents | Validate ownership before impactful operations |
| Skipping data dependency checks | Illusory rollbacks; lost or corrupted data | Contract tests, migration plans, backup/restore rehearsals |
| Neglecting post-creation lifecycle | Accumulates un-upgradable old services | Design ownership, versioning, upgrades, and retirement upfront |

These mistakes share one root: **evaluating by shipped features rather than user outcomes and accountability in each context**.

## 18. Practice Exercise: Designing Two IDP Paths for One Organization

### 18.1. Scenario

Suppose an organization has two teams:

- **Team A** wants to create a new event-processing worker with no production consumers yet. They need a repo, tests, pipeline, queue, service identity, and staging dashboard.
- **Team B** owns a production batch service with a database and critical cron schedule. They want a catalog entry, standardized alerts, and later runtime upgrade evaluation, without altering schedules or data connections untested.

The platform team has a service catalog, some software templates, a resource provisioning self-service API, and a supported staging pipeline. There is no reliable mechanism yet to auto-import all legacy services.

### 18.2. Team Tasks

1. **Write two JTBDs:** state each team's context, outcome, and unbreakable constraints.
2. **Set initial scopes:** staging worker golden path for Team A; ownership/catalog verification and ops links prior to runtime changes for Team B.
3. **Map real journeys:** steps from start to verified outcome, including errors and help points.
4. **Write input/output contracts:** service ID, owner, workload, environment, quotas, dependencies, and completion criteria.
5. **Inventory brownfield assets/dependencies:** repository, runtime, database, cron, consumers, backups, on-call, SLOs, and change conditions.
6. **Classify risk levels:** which steps are read-only, config changes, or traffic/data shifts?
7. **Propose two pilots:** each with distinct outcomes, telemetry, primary metrics, and guardrails.
8. **Design exception paths:** if the worker lacks a template or the batch job cannot change runtimes, what do users do next?
9. **Define stop conditions:** which signals force pausing or rolling back a pilot?
10. **Present decisions:** which capabilities are shared, which need separate paths, and why?

### 18.3. Worksheet Table

| Question | Team A: Create New Worker | Team B: Running Batch Service |
| --- | --- | --- |
| End-to-end job | ... | ... |
| Start condition | ... | ... |
| Pre-existing state/assets | ... | ... |
| Permissions & accountable parties | ... | ... |
| Data or consumers to preserve | ... | ... |
| IDP capabilities needed | ... | ... |
| Verified outcome | ... | ... |
| Rollback / recovery conditions | ... | ... |
| Safest first intervention | ... | ... |
| Success metrics | ... | ... |
| Guardrails | ... | ... |

Ellipses are placeholders to fill after real discovery, not data from an actual organization.

### 18.4. Illustrative Metrics Problem

Suppose a pilot runs long enough to classify final outcomes for eligible cases:

| Job Group | Eligible Cases | Reached Verified Final Outcome | Needed Off-Path Manual Support | Ended Failed / Abandoned |
| --- | ---: | ---: | ---: | ---: |
| Create staging worker (greenfield) | 30 | 24 | 8 | 6 |
| Register catalog with verified owner for batch service (brownfield, metadata scope) | 20 | 18 | 5 | 2 |

These numbers are **purely hypothetical**. "Needed manual support" and "ended failed/abandoned" can **overlap**: an assisted case may still fail or succeed after help. Never sum them directly to subtract from the total.

Under these definitions:

- **Greenfield completion:** 24/30 = **80%**.
- **Brownfield catalog-scope completion:** 18/20 = **90%**.

Do not conclude brownfield is easier than greenfield just because 90% > 80%: the two groups execute **different jobs** with different completion criteria and risks. Computing **self-service completion** requires case-level data showing how many of the 24 or 18 successful cases needed **zero** off-path manual help. Knowing only that 8/30 and 5/20 needed support is **insufficient** to determine the overlap with completed cases.

### 18.5. Self-Check Questions

1. Why is "onboard a service to the IDP" insufficient to decide between a creation template and an adoption workflow?
2. If a newly created repo already has production consumers and legacy data schemas, which brownfield traits apply?
3. How should adoption status be reported for a service registered in the catalog that still deploys via its old pipeline?
4. Why does **time to first deploy** fit greenfield better than a complex production migration?
5. When assessing brownfield policy drift, when should audit/assess mode run before enforcement?
6. If an automation API returns "success" yet consumers hit regressions, what is missing from completion criteria?
7. Why do data changes require dedicated owners and recovery plans?
8. What value can be delivered to an existing service **without migrating its runtime**?
9. If the catalog only tracks template-generated services, what risks might on-call teams miss?
10. Which capabilities must Create and Adopt share so users don't learn two disconnected systems?

## 19. Checklist for Designing IDP Capabilities Across Both Contexts

- [ ] Identified **new services, existing services, or hybrid cases** by real state and dependencies, not just code age.
- [ ] Defined **distinct JTBDs** and verified endpoints for each job type.
- [ ] Investigated **service creators, production owners, and risk bearers** appropriately.
- [ ] For greenfield, addressed template discoverability, valid inputs, safe defaults, and first verified deploy.
- [ ] For brownfield, inventoried **repositories, runtimes, data, consumers, owners, pipelines, policies, and observability**.
- [ ] Separated **catalog registration, drift assessment, CI/policy adoption, and runtime migration** into distinct scopes.
- [ ] Provided an **adopt existing** option requiring neither repo recreation nor workload migration.
- [ ] Established shared contracts for **service ID, ownership, status, permissions, quotas, audits, and event telemetry**.
- [ ] Enforced consistent controls and actionable error explanations across API/CLI/portal.
- [ ] Defined policy boundaries across **staging/production, data, and workloads** by risk.
- [ ] For impactful brownfield edits, required **diffs/plans, compatibility tests, rollback/restore, and owner approval**.
- [ ] Avoided calling **repository created, API accepted, or import completed** done without verified user outcomes.
- [ ] Kept greenfield and brownfield metrics with **separate denominators, cohorts, scopes, and tracking windows**.
- [ ] Monitored **incidents, regressions, policy drift, support load, and operational costs** post-pilot.
- [ ] Verified catalog data sources; never treated **not assessed** as compliant.
- [ ] Maintained **exception paths** for services or workloads outside golden paths.
- [ ] Assigned template owners and upgrade plans so new services do not become unmaintainable brownfield.
- [ ] Captured pilot outcomes per context with clear **expand, adjust, or stop** triggers.

## 20. Practical Conclusion

For **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, designing for real user needs requires examining the **entire service lifecycle**, not just clicking an initialization button. **New services** need discoverable starting points, solid templates, guardrailed self-service, and a path to the first verified deploy. **Existing operational apps** need reliable inventory and ownership, incremental adoption of IDP capabilities, compatibility assessment, drift management, rollout/rollback plans, and protection for data, consumers, and SLOs.

Both journeys can share the **service catalog, identity, self-service APIs, policy as code, workflow statuses, observability, and platform operational accountability**, yet must never be forced into one "Create Service" action. A successful IDP helps new developers **start compliantly** and helps brownfield owners **improve safely step by step**. Both are judged by **usable job outcomes, autonomy, and reliability**—not by added tool counts or services stamped "adopted."
