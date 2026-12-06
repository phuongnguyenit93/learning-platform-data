# Distinguishing Golden Paths from Starter Templates

## Learning Objectives

In the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module, we design an **Internal Developer Platform (IDP) as an internal product**: developers self-serve service creation, resource provisioning, and deployment along golden paths; the platform connects the service catalog, templates, self-service APIs, guardrails, and operational capabilities while measuring developer experience.

Two concepts frequently conflated in IDP design are **starter templates** (scaffolding templates) and **golden paths**. Both promote reuse of engineering standards, but their scope, outcomes, and maintenance responsibilities differ significantly.

After this lesson, you will be able to:

1. Define starter templates and golden paths in terms of the actual outcome the user receives.
2. Recognize that a template is a component of a golden path, but does not by itself constitute a complete journey.
3. Compare the lifecycle, interfaces, automation, guardrails, service catalog integration, ownership, operations, and upgrade mechanisms of both approaches.
4. Analyze a realistic scenario from repository creation to running a service in an environment and decide what must be added.
5. Establish completion criteria, evaluation metrics, and an upgrade plan to evolve a standalone template into an operational golden path.

## 1. Two Concepts Starting from Two Different Questions

### Starter Template: "What structure should I start my project with?"

A **starter template** is a blueprint that generates initial source code and configuration files according to convention. Instead of creating directories and copying configurations manually, users supply the project name, language, framework, or a few options; the scaffolding tool uses those values to produce a repository or file bundle.

For example, a REST API template might generate:

- Source code skeleton and a health endpoint.
- Directory layout alongside unit test and linting configs.
- Dockerfile/Containerfile, ignore files, and a README.
- Sample CI pipeline configuration and basic deployment manifests.
- A metadata descriptor file for the service catalog.

The output can be a **consistent, buildable repository or file package**, yet the user may still have to complete environment-specific operational steps. Templates typically run at initialization (*bootstrap*) time and do not necessarily orchestrate subsequent stages.

**Core characteristic:** a template standardizes the **starting point**.

### Golden Path: "How do I complete this job from start to a supported outcome?"

A **golden path** is a recommended, documented, and organizationally supported journey to fulfill **a common need from start to a defined outcome**. A golden path for "creating an API and deploying it to dev" might include:

1. Discovering and selecting the right service type in the portal or CLI.
2. Initializing the repository from a template.
3. Assigning ownership, permissions, and registering in the service catalog.
4. Provisioning a namespace, secret references, and required resources via self-service APIs.
5. Building, testing, security scanning, publishing an artifact, and deploying.
6. Verifying service readiness; attaching logs, dashboards, alerts, and runbooks.
7. Incident support, upgrade policies, and feedback loops to improve the path.

A golden path combines **organizationally validated defaults**, automation, and guardrails to guide developers through that journey. Users know the next step and completion criteria rather than stitching together disconnected tools themselves.

**Core characteristic:** a golden path standardizes the **experience of getting a job done**.

> **Quick distinction:** A template answers "What does the starter codebase look like?"; a golden path answers "How do I accomplish this need in a supported, verifiable, and operable way?".

## 2. Comparison Table: The Difference Lies in Scope and User Contract

| Perspective | Starter Template | Golden Path |
|---|---|---|
| **Goal** | Generate consistent starter code and config | Fulfill a common engineering need through a supported journey |
| **Starting point** | Pick template, enter variables to render files | Identify need and applicability criteria, then choose the right journey |
| **Ending point** | Repository/files generated from pattern; optionally a sample build | Predefined outcome: e.g., healthy service on `dev` with owner and dashboard |
| **Time horizon** | Primarily at initialization | From discovery, provisioning, and deployment through operational readiness required by the use case |
| **Primary output** | Source code, config, sample docs | Complete service/resource/experience with verification evidence |
| **Automation** | Render files, create repo, optionally run a few setup steps | Combines templates, orchestration, IaC, CI/CD, catalog, policies, and support |
| **Integration** | May include CI or catalog config files | Defines how systems integrate and handle failures across steps |
| **Security** | Provides default configs and examples | Enforces controls from resource request through build, deploy, and runtime |
| **Authorization** | Often limited to creating a repository or files | Controls requester permissions, workload identity, quotas, and approvals |
| **Task status** | May only report "files created successfully" | Tracks provisioning/deployment progress, retries, and error details |
| **Operations** | May generate sample dashboard/runbook files | Ensures dashboards, logs, alerts, and ownership are genuinely wired up |
| **Updates** | Template changes affect new creations; existing repos do not auto-update | Manages template versions, platform contracts, support windows, and migration of existing services |
| **Value metrics** | Usage count, repo creation time, starter code quality | Time to usable outcome, self-service completion rate, reliability, and satisfaction |
| **Owning team** | Template and starter-code maintainers | Cross-system experience owners coordinating across relevant teams |

This table describes **conceptual differences**, not mandatory tooling boundaries. A template integrated with strong automation can handle much of a golden path's work; conversely, a golden path can use CLIs and scripts without a graphical portal. **Evaluate the goal, output, support level, and end-to-end visibility** rather than tool names.

### Not Mutually Exclusive Choices

A clean layering model looks like this:

- **IDP:** the internal product providing interfaces, APIs, automation, catalog, guardrails, and operational capabilities.
- **Golden path:** the recommended journey leveraging IDP capabilities for a specific goal.
- **Template:** the code/config initialization tool, typically invoked at one step within a golden path.

Diagram showing their relationship:

~~~mermaid
flowchart TD
  A["Developer selects need: create HTTP API"] --> B["Golden path: HTTP API -> dev"]
  B --> C["Template: generate repo and starter code"]
  B --> D["Self-service API: resources, permissions"]
  B --> E["CI/CD: test, build, deploy"]
  B --> F["Guardrails: policy, audit"]
  B --> G["Catalog + observability + runbook"]
  C --> H["Outcome: working API on dev with owner"]
  D --> H
  E --> H
  F --> H
  G --> H
  I["IDP provides platform capabilities"] -.-> B
  I -.-> C
  I -.-> D
  I -.-> E
  I -.-> F
  I -.-> G
~~~

## 3. Comparative Example: Creating the `orders-api` Service

Suppose **team-checkout** needs to develop an order management API. The concrete job requirement is:

> "Create an API running in the `dev` environment, tested, with clear identity, an owner, and error visibility so feature development can begin."

### Scenario A: Template Only

A developer runs a scaffolding tool with parameters:

~~~bash
# Illustrative syntax only, not a command from a specific product.
scaffold new http-api \
  --name orders-api \
  --language java \
  --owner team-checkout
~~~

The result is a repository:

~~~text
orders-api/
├── src/
│   ├── main/
│   └── test/
├── deploy/
│   ├── base/
│   └── dev/
├── .github/
│   └── workflows/
│       └── ci.yml
├── Dockerfile
├── catalog-info.yaml
└── README.md
~~~

The template may be well-crafted: the project builds, unit tests pass, the structure is clean, and CI YAML is included. However, after generating files, the developer may still have to figure out:

- Does the repository already have permission to push images to the registry?
- Where are the `dev` namespace, quota, service account, and ingress provisioned?
- Which secrets and permissions does the CI YAML reference?
- Who creates the secret reference for the application?
- Is `catalog-info.yaml` actually registered in the catalog, or does it merely sit in the repo?
- Does the pipeline have a valid runner, token, environment, and deployment target?
- When deployment fails, whom should I ask, and where are logs and dashboards?

A "Project created successfully" button is accurate for **scaffolding**, but does not prove the requirement "API running on dev" has been met.

**Key distinction:** a template *can* generate full manifests and CI/CD files; that is still different from **the resources existing, integrations holding valid permissions, and the service actually running**.

### Scenario B: With the "HTTP API to Dev" Golden Path

A developer opens the portal/CLI and selects "Create HTTP API running on dev." The interface clarifies supported scope, required inputs, security defaults, and what will be provisioned.

A self-service request contract might take this **IDP-specific illustrative form** (not a standard schema from Kubernetes, Backstage, or a cloud provider):

~~~yaml
apiVersion: idp.example/v1
kind: CreateServiceRequest
metadata:
  name: orders-api
spec:
  owner: team-checkout
  useCase: http-api-to-dev
  starterTemplate:
    name: java-http-api
    version: "2.4"
  environment: dev
  resourceProfile: small
  networkExposure: internal
  observabilityProfile: standard
~~~

The golden path orchestrates the journey:

| Step | System Action | How Result Is Verified |
|---|---|---|
| Declare | Portal/CLI validates name, owning team, environment, and requester permissions | Valid form; user sees cost/quota and applicable policies |
| Bootstrap | Scaffolder generates repo and metadata from template | Repo created with correct owner, docs, and CI config |
| Catalog | Registers or syncs service metadata | `orders-api` is searchable, linked to repo and `team-checkout` |
| Provisioning | Platform API orchestrates namespace, IAM, secret references, quota | Provisioning operation reaches `READY`, returns resource references |
| CI | Pipeline runs tests, policy checks, and builds image | Identifiable artifact and test logs produced |
| CD | Pipeline/GitOps deploys image version to `dev` | Deployment recorded; rollout passes health checks |
| Observability | Connects logs/metrics/dashboards to owner and catalog | Links available for health inspection and debugging |
| Handover | Presents result page with links and next steps | Developer accesses `dev` API and knows how to operate it |

The flow can be implemented using one or multiple tools. What matters is that the user sees **the entire process**, including intermediate states and failures, rather than being bounced across disconnected wiki pages.

~~~mermaid
sequenceDiagram
    actor Dev as Developer
    participant Portal as Portal / CLI
    participant API as Platform API
    participant Repo as Repo + Catalog
    participant Infra as IaC / Cloud
    participant CD as CI/CD
    Dev->>Portal: Select "HTTP API to dev", fill owner
    Portal->>API: Submit authenticated request
    API->>API: Authenticate, validate policy/quota
    API->>Repo: Generate repository from template
    API->>Infra: Provision resources, permissions, secret references
    Infra-->>API: READY or error with cause
    API->>CD: Trigger tests, build, deploy
    CD-->>API: Deployment + health check result
    API-->>Portal: READY, endpoint, catalog, dashboard
    Portal-->>Dev: Display verifiable outcome
~~~

Real implementations may use events or asynchronous workers rather than direct synchronous calls between every component. The diagram highlights the responsibilities that must be coordinated.

### Why the "Post-Repo Creation" Part Holds High Value

Most friction comes from **handoff points**: the repository lacks registry permissions; the namespace exists but the service account is wrong; the pipeline runs without required secrets; the image is built but ingress is unconfigured; the catalog entry exists with an empty owner. Templates solve individual config files; golden paths solve continuity **across systems and owning teams**.

In a golden path, an appropriate response for a long-running operation might be:

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /platform/v1/operations/op-2048

{"operationId":"op-2048","state":"PROVISIONING"}
~~~

The API returns an ID the user can poll. If repo initialization succeeds but namespace provisioning fails, the system must clearly report partial state, how to resume, or how to clean up — never labeling it "complete." For retryable operations, **idempotency** or duplicate checks prevent unintended duplicate resources.

## 4. A Template Is a Step; a Golden Path Is an Outcome Contract

To avoid confusion, define a distinct **Definition of Done** per use case.

### Definition of Done for a Template

A Java HTTP API template can be accepted when:

- It generates a repository/files from supported inputs.
- Project name, package, owner, and variables substitute cleanly.
- Sample build and unit tests pass.
- No real credentials or secret endpoints are included.
- Documentation clearly explains local startup and code layout.
- Sample files such as Dockerfile, pipeline, and deployment manifests are valid.

These criteria focus on **starter artifact quality**. The template fulfills its responsibility even if the user never deploys to an environment.

### Definition of Done for the "HTTP API to Dev" Golden Path

For the same use case, the golden path must additionally verify:

- User inputs and requester permissions were validated.
- The repo exists with proper access rights, and the owner is recorded in the catalog.
- `dev` infrastructure is provisioned and resources are usable.
- CI executes on the real repo and produces a managed artifact.
- The deployment passes health/smoke checks on the target environment.
- The user knows the endpoint, running version, dashboards/logs, support channel, and rollback method.
- The UI surfaces full status, including failures or resources needing attention.
- Clear upgrade and support policies exist for created services.

**Match criteria to the golden path's promise.** A path named "Create SDK Library and Publish to Registry" does not need a namespace or runtime dashboard. A path named "Create Production-Ready API" needs stricter controls than "Create Experimental Dev API."

Do not assume every golden path must cover production, Kubernetes, all environments, and all resource types. What is mandatory is that **supported capabilities are sufficient to achieve the outcome the path advertises**.

### Example Capability Matrix

| Capability | Java API Template | API-to-Dev Golden Path | API-to-Production Golden Path |
|---|---|---|---|
| Generate code and sample tests | Yes | Yes | Yes |
| Create repository, owner, and catalog | Optional | Required within example scope | Required within example scope |
| Provision `dev` permissions and resources | Not needed | Yes | Yes if path includes `dev` |
| CI checks / artifact build | Should include sample config | Actual execution result | Actual execution result |
| Deploy to target environment | Not needed | Dev | Production |
| Risk-tiered guardrails | Defaults in sample files | Enforced for `dev` | Enforced to production standards |
| Observability and rollback | May provide sample files | Minimum suited to use case | Meets production operational standards |
| Approvals and change tracking | Context-dependent | Per `dev` policy | Per production policy |
| SLOs and incident response | Not needed | Appropriate for `dev` | Matched to service criticality |

This table illustrates **contract scope**, not a rigid industry-wide standard.

## 5. Differences in Security and Guardrails

Templates are a convenient place to put **secure defaults**. For instance, Dockerfiles use non-root users, dependencies pin appropriate versions, pipelines include vulnerability scanning, and manifests include resource limits.

However, default files alone cannot verify runtime conditions at execution time:

- Is the creator authorized to provision a database or environment for another team?
- Do the actual namespace, quota, network policies, and IAM roles comply with policy?
- Does the deployed artifact come from a trusted build source?
- Are secrets properly referenced from a secret manager rather than leaked into the repo?
- Does production require peer review or change approval?
- Are new policies enforced when configurations or infrastructure change?

A golden path places **guardrails at decision points**: validating portal/API inputs, controlling permissions during provisioning, enforcing CI/CD gates, applying runtime policies, and recording audit logs. Policies can be tiered into recommended defaults, warnings, or mandatory blocks based on risk.

A helpful rule of thumb: **templates make doing the right thing easy at the start; golden paths keep systems within supported boundaries as work progresses**.

This does not mean every action waits on human approval. Where policies are clear and risk is low, automating `dev` environment provisioning via self-service eliminates tickets. For high-risk production changes, the golden path should transparently publish approval criteria and when they apply.

## 6. Differences in Catalog, Ownership, and Operations

### A Catalog File Does Not Mean a Service Is Managed

A template can generate `catalog-info.yaml` with name, description, and owner. Still, you must verify:

1. Is the file actually registered or synced into the live catalog?
2. Is the owner a valid, active team?
3. Are the repository, pipeline, environments, and dashboards linked?
4. Does metadata stay current when a service changes owners or is decommissioned?
5. Can responders find the runbook and on-call contact during an incident?

A golden path defines or automates this wiring. For application delivery paths, the catalog should serve as an **operational lookup hub**, not just a static description generated from a template.

### An Observability Config File Does Not Mean Observability Exists

A template can contain logging configuration and an example dashboard. To operate in reality, you must verify collectors, permissions to emit metrics/logs, retention policies, populated dashboards, alerts routed to the owner, and runbooks explaining how to respond.

The golden path guarantees these at a level appropriate for the use case. For an API in `dev`, users need access to logs and errors; for production, they also need SLIs/SLOs, alerts, and incident workflows matching service criticality.

### Responsibility Does Not Stop at Scaffolding Tools

| Activity | Template Maintainer | Golden Path Platform Owner | Application Team |
|---|---|---|---|
| Project layout, starter code, sample tests | Designs and updates | Defines integration standards | Maintains business logic and tests |
| Repo/catalog creation | Supplies files/inputs | Orchestrates, integrates, monitors outcome | Maintains ownership and descriptions |
| Provisioning, IAM, quota | Supplies reference manifests if needed | Provides self-service and enforces policy | Declares valid needs |
| Pipeline/runtime | Supplies starter config files | Maintains build/deploy mechanisms and platform resources | Decides releases, fixes app bugs |
| Logs, alerts, rollback | Supplies examples or hooks | Maintains observability platform and integration | Defines business SLOs, handles service incidents |
| Standard upgrades | Versions template, documents changes | Migrates journey components, provides support | Applies migrations and tests the app |

A single person or team may wear multiple hats across columns. This separation reflects **functional responsibilities**, not a mandate to create separate org teams.

## 7. Biggest Lifecycle Difference: "Generate Once" vs. "Continuously Supported"

### The Post-Scaffolding Drift Problem

Suppose template v1.0 generates a pipeline missing a newly mandated organizational check. Six months later, template v2.0 adds that check. Repositories created from v1.0 **do not automatically inherit the change** just because the template was bumped.

This phenomenon is commonly called **template drift** — divergence between generated artifacts and current standards. A mature golden path decides how older services get upgraded:

- Version and maintain changelogs for both templates and platform API contracts.
- Publish support windows, deprecation schedules, and whether each change is mandatory.
- Issue migration guides or open automated upgrade pull requests.
- Extract shared config into centralized reusable actions, standard pipelines, or runtime policies where architecturally appropriate.
- Track template versions and compatibility status in the catalog.
- Re-verify services after migration and provide safe rollback paths.

No single approach fits all cases. Centralized shared pipelines reduce the number of repos needing edits, for instance, but central pipeline updates can also affect all services simultaneously and must be carefully tested and communicated.

### Two-Layer Governance Model

Lifecycle can be viewed across two layers:

**Layer 1 — Initialization artifacts:** template version, source layout, tests, sample code, manifests, and README.

**Layer 2 — Supported journey:** self-service tooling, provisioning contracts, policies, CI/CD, operability, support, and migrations.

When updating one layer, evaluate its interaction contract with the other. For example, renaming a secret reference convention in the platform API could break older repositories even while the new template works fine. End-to-end testing and golden path compatibility management exist to catch these issues.

## 8. Evolving from a Standalone Template to a Usable Golden Path: Implementation Roadmap

You do not need a massive portal to launch a golden path. Start with a solid template, a well-contracted API/CLI or script, and an end-to-end working journey; expand iteratively based on real friction.

### Step 1. Pick a Specific Job-to-Be-Done

Instead of a vague goal like "build a backend golden path," choose:

> "A developer on an authorized team can create a Java HTTP API and reach a first healthy deployment on `dev`, complete with owner, logs, and dashboard link, in a supported self-service workflow."

Define required inputs, environment boundaries, supported workload types, success criteria, and support responsibilities.

### Step 2. Audit What the Existing Template Already Solves

Mark which functions **actually work in real environments** versus which are merely sample files:

| Audit Question | Sign It "Stops at Template" | Goal When Elevating to Golden Path |
|---|---|---|
| Code generation? | Repo created and builds locally | Preserve quality, version the template |
| Permissions & environments? | README tells user to file a ticket | API handles auth, quota, provisioning status |
| CI/CD? | YAML exists but requires manual setup | Pipeline runs immediately for supported environments |
| Catalog? | Descriptor sits in repo | Entry is searchable with valid owner |
| Secrets? | Config asks user to paste secrets directly | Secret references provisioned and authorized |
| Observability? | README says to create dashboards manually | Log/metric links and live data ready out of the box |
| Incidents? | Failures bounce between teams | Clear path owner, error reporting, support channel |
| Upgrades? | Copy new files manually | Versioned, support policy, migration path |

This matrix helps prioritize **the biggest gaps** without requiring you to automate everything on day one.

### Step 3. Establish a Self-Service Interface and State Contract

Design a portal/CLI or API capturing at minimum:

- Requester identity and owning team.
- Service type, environment, resource profile, and supported options.
- Validation, policies, and actionable error messages.
- Request ID and states such as `PENDING`, `RUNNING`, `READY`, `FAILED` (or equivalents).
- Duplicate prevention on retry, partial-failure management, and audit logging.
- Output containing links to repo, catalog, environment, pipeline, and docs.

For long-running tasks, report step-by-step status. If provisioning succeeds but deployment fails, users must know which resources remain and how to resume or clean up.

### Step 4. Wire Provisioning, CI/CD, and Guardrails

Connect the template to resource provisioning automation and deployment pipelines. Enforce policies at real risk points, emphasizing least privilege, secret managers, quotas, artifact checks, and audit logs.

Tools like Terraform, Crossplane, GitHub Actions, GitLab CI, Argo CD, or Backstage **are merely implementation examples**. A golden path is not defined by tool names; the platform can swap tools underneath as long as the experience contract holds.

### Step 5. Complete Observability and Exception Handling

A successful deployment must include links to logs/metrics, ownership, rollback procedures, incident docs, and support channels. If a workload does not fit a supported template, users need an alternative path or a clear exception process.

Never force every team down one rigid path: a golden path is the **recommended and supported route**, while exceptions are managed around actual risk and business needs.

### Step 6. Test the Full Journey and Iterate Regularly

Create a test service from a realistic developer account and walk it to the promised state, then test failure scenarios: duplicate names, missing permissions, exhausted quota, failed builds, and failed deployment health checks. Inspect error messages, partial state visibility, resumability, and support flow.

Finally, run the golden path like a product: with an owner, versions, backlog, usage telemetry, and scheduled developer feedback sessions.

## 9. Measurement: High Template Usage Does Not Guarantee a Good Golden Path

Template metrics evaluate **initialization quality**; golden path metrics must reflect **achieved outcomes and end-to-end friction**.

| Measurement Layer | Suggested Metric | Purpose |
|---|---|---|
| Template | Repo/file generation success rate | Catch scaffolder or input defects |
| Template | Sample project build/test pass rate | Verify starter code quality |
| Template | Variable substitution or sample config errors | Spot template design issues |
| Golden path | **Time to first healthy deployment** | Time from valid request to first healthy deployment |
| Golden path | **End-to-end completion rate** | Share of requests achieving Definition of Done |
| Golden path | **Self-service rate** | Share completed without manual help outside standard workflow |
| Golden path | **Support/exception rate** | Pinpoint where users need tickets or exceptions |
| Golden path | **Provisioning/deployment failure rate** | Automation reliability and failure hotspots |
| Golden path | **Developer satisfaction** | Whether users understand, trust, and would reuse the path |
| Golden path | **Adoption among eligible group** | Share of eligible use cases choosing the golden path |
| Lifecycle | Share of services on supported versions | Ability to sustain standards post-creation |

Hypothetical example:

- In one week, a template is used 100 times and 96 repos are generated: **96% scaffolding success rate**.
- Out of those 96 repos, only 55 result in a healthy API running on `dev` meeting defined criteria: assuming all 100 requests were valid with the same goal, **end-to-end completion rate is 55%**.

These two metrics answer different questions. The first cannot substitute for the second. In real measurement, define the denominator carefully, exclude intentional cancellations using clear rules, and classify failure causes; otherwise comparisons mislead.

Likewise, software delivery metrics such as deployment frequency, lead time, change failure rate, and recovery time reflect the broader development environment, and **improvements or regressions should not be attributed solely to one golden path** without root-cause analysis.

## 10. Common Misconceptions

### "Our template generates CI/CD YAML, so it's a golden path"

**Not sufficient.** YAML in a repository is a good preparation step. You must check whether the pipeline actually has runners, permissions, a registry, a target environment, real checks, support when things fail, and verifiable status.

### "A golden path requires a developer portal"

**Not mandatory.** A portal helps discoverability and self-service, especially with many use cases. A CLI or API with clear docs, automation, support, and completion criteria can also embody a golden path. Do not confuse UI with experience.

### "More automation always makes a better golden path"

Automation should serve **outcomes and reliability**, not step count. An automated chain lacking error messages, retries, or rollback can create more pain than value. Prioritize observable workflows, recoverability, and meaningful user decisions.

### "A good golden path must apply to every team"

Golden paths have **applicability scope**. A stateless API path may not suit sensitive data workloads or specialized real-time systems. Publish boundaries, provide off-ramps, and use feedback to justify new paths when demand warrants.

### "Once we release a new template, old services automatically follow the new standard"

Code-generation templates typically act at creation time. Upgrading existing repositories requires a migration plan or appropriate shared mechanisms. Platform teams must treat upgrades and compatibility as part of the golden path lifecycle.

### "A golden path succeeds if many repos are created"

Usage count reflects entry-point popularity, not time to deployment, provisioning errors, ticket load, operability, or satisfaction. Track **the rate at which users achieve their intended outcome** and the obstacles encountered along the way.

## 11. Case Exercise: Is This Template Ready to Launch as a Golden Path?

A platform team has a "Spring Boot Service" template that generates a repository, unit tests, Dockerfile, `catalog-info.yaml`, CI workflow, and deployment manifests. The README lists these manual steps:

1. File a ticket to request a namespace.
2. Ask the security team for registry push permissions.
3. Manually copy secrets into CI settings.
4. Create an ingress and pick a hostname manually.
5. Contact SRE to set up a dashboard.
6. Register the service in the catalog separately.

The platform team wants to add a "Create Golden Path" button in the portal.

**Analysis prompts:**

- Identify what the **template already handles well** and the gaps blocking the goal "service running on dev."
- Propose three top additions before publishing the path.
- Write a Definition of Done from the developer's perspective.
- Choose two metrics to evaluate outcomes post-launch.
- Describe one partial-failure scenario and how it should be surfaced and recovered.

**Suggested solution:**

The template already covers bootstrapping, code standards, and starter CI configs. Three sensible priorities are: **(1)** provision namespaces, permissions, and secret references via a self-service contract; **(2)** wire the pipeline to reach a healthy deployment; **(3)** sync the catalog with ownership and log/dashboard links. Definition of Done should prove the API runs on `dev`, has an owner, emits health signals, and lists support contacts. Suitable metrics are time to healthy deployment and percentage of requests completed without tickets. Example partial failure: repo and namespace are created, but CI lacks image push permissions; the system should report `FAILED` at that step, preserve links to created resources, and support safe retry or controlled cleanup.

## 12. Practical Distinction Checklist

When reviewing a solution presented as a "golden path," ask:

- [ ] Is the promised output a **file/repository**, or a **verifiable work outcome**?
- [ ] Are supported scope, inputs, completion criteria, and exception paths documented?
- [ ] Does the workflow carry users through provisioning, build, deployment, or other essential steps?
- [ ] Are generated config files actually executed by platform systems rather than remaining inert samples?
- [ ] Are authentication, authorization, guardrails, quotas, and audits enforced at sensitive steps?
- [ ] Does the catalog hold a valid owner and links to environments, pipelines, and dashboards?
- [ ] On partial failure, do users see clear status and how to resume or remediate?
- [ ] Are support levels, responsible owners, rollback procedures, and incident processes defined?
- [ ] Are versioning, compatibility policies, and upgrade paths in place for created services?
- [ ] Do metrics track **end outcomes and experience** rather than just repository counts?

If the solution only excels at answering "which files get generated," accurately call it a **good template**. If it guides users to **a committed, observable, and supported outcome**, it embodies a **golden path** within its published scope.

## Conclusion

**Starter templates** standardize how a project begins; **golden paths** standardize the supported journey to fulfill an engineering need end-to-end. In an IDP run as an internal product, templates are a vital piece, but must connect with the service catalog, self-service APIs, provisioning, CI/CD, guardrails, runtime, operations, and developer feedback.

The most useful measure is not "which sample files or tools exist," but **whether developers reliably achieve the promised outcome, know how to verify and troubleshoot it, and can sustainably maintain the service**.
