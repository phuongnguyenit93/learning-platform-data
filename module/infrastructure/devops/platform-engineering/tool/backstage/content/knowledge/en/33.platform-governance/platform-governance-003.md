# Designing Golden Paths for New Services

When a development team creates a new service, they often have to track down sample repositories, build configurations, pipelines, access permissions, Catalog metadata, technical documentation, logging, metrics, and deployment workflows on their own. Having each team solve these steps independently produces inconsistent practices that are hard to support and hard to govern for risk. A golden path bundles the organization's vetted choices into a repeatable self-service workflow, helping developers get started quickly while still meeting platform standards.

This lesson belongs to the **Platform Governance** chapter of the DEVOPS_BACKSTAGE module. The module teaches how to build a developer portal with Backstage, combining Software Catalog, ownership metadata, Software Templates, and TechDocs into a self-service experience, while practicing plugin development, DevOps tool integration, identity management, and secure portal deployment. Learners will design a golden path for a new Java service, define guardrails and ownership, build a Software Template, generate a repository with Catalog metadata and TechDocs, connect CI/CD and security controls, and then measure and improve the experience.

## 1. What Is a Golden Path?

A golden path is the platform's recommended and officially supported route for creating, developing, deploying, and operating a specific type of workload. It packages common decisions into reusable workflows, templates, documentation, tooling, and policies.

A good golden path:

- Solves a common developer need.
- Provides safe, supported defaults.
- Automates repetitive steps.
- Produces structured metadata and documentation.
- Integrates with the DevOps systems the organization operates.
- Has an owner, version, lifecycle, and support model.
- Allows reasonable extensibility when a service has special requirements.
- Is measured by developer and operational outcomes.

A golden path is not a set of rules that exists only on paper, nor is it a template that generates a repository and leaves developers on their own. It is an internal product with a lifecycle, user experience, quality standards, maintenance, and governance mechanisms.

### How Does a Golden Path Differ from a Paved Road and Guardrails?

| Concept | Role | Example |
|---|---|---|
| Golden path | Complete recommended workflow for a specific need | Create a Java REST service from Backstage with Catalog, docs, CI, and deployment |
| Paved road | Set of platform tools and capabilities making the standard path easy | Base images, CI actions, deployment charts, logging libraries |
| Guardrail | Risk control condition or mandatory policy | Block production deployment if owner or security scan is missing |
| Exception path | Governed process when defaults do not fit a need | Service needing a specialized runtime or network policy |

An organization can have multiple golden paths: Java services, Python APIs, frontend applications, event consumers, batch jobs, or data pipelines. Do not force every workload into a single template when their lifecycles and risk profiles differ.

## 2. Golden Path Design Goals for a New Service

In this exercise, the platform team wants developers to create a new Java/Spring Boot service from Backstage. Upon completion, the developer receives:

1. A repository created from a tested template.
2. Minimal code, build, and test structure.
3. A Software Catalog Component with the correct owner, System, and metadata.
4. An API contract or starting point to declare the contract.
5. TechDocs with development and operational guides.
6. A CI pipeline running build, test, scan, and policy checks.
7. Environment-specific deployment configuration and a promotion workflow.
8. Observability baseline: logs, metrics, traces, and health checks.
9. Identity- and role-based access permissions.
10. Support, incident, and decommission instructions.

The golden path must make clear to developers what outputs will be created, which permissions are granted, and which responsibilities remain with the service owner.

### Design Criteria

- **Self-service:** developers can complete standard steps without opening multiple manual tickets.
- **Secure by default:** secrets, identity, permissions, and deployments are designed securely from the start.
- **Discoverable:** the service appears in the Catalog with discoverable owners and dependencies.
- **Operable:** the service includes health checks, telemetry, runbooks, and support workflows.
- **Repeatable:** identical inputs generate consistently structured outputs.
- **Maintainable:** the template is versioned, tested, and owned.
- **Extensible:** services can add capabilities without forking the entire golden path.

## 3. Defining Target Users and Scope

Before writing a template, the platform team must understand what kinds of services developers are building and what tasks they want to accomplish.

### Personas

| Persona | Need | Common blockers |
|---|---|---|
| New developer | Working project and clear starting point | Unfamiliar with repo structure, CI, or ownership |
| Tech lead | Choose architecture and enforce quality | Services using inconsistent configurations |
| Service owner | Accountable for production and incidents | Missing runbooks, dashboards, or metadata |
| Platform engineer | Maintain shared standards | Templates get forked and are hard to upgrade |
| Security engineer | Verify guardrails | Scattered policies that are hard to audit |
| SRE/operations | Support services in production | Missing SLOs, telemetry, and escalation paths |

### Scoping the First Workload

Choose a workload common enough to deliver value yet bounded enough to control. Example:

- Java 21 and Spring Boot.
- Stateless HTTP REST API.
- PostgreSQL as an optional dependency.
- Containerized execution on Kubernetes.
- Built with Maven.
- Repository hosted on GitHub Enterprise or GitHub Cloud.
- Catalog metadata stored inside the repository.
- TechDocs using MkDocs.
- CI running on the organization's supported platform.

This is an illustrative baseline. In real implementations, select the runtime, Java version, build tool, container registry, deployment platform, and Git provider that the organization actually supports.

### Explicitly Document Out-of-Scope Items

For example, the first Java REST service golden path does not yet include:

- Automated provisioning of stateful database clusters.
- Automatic production permissions without approval.
- Public ingress enabled by default.
- Access to sensitive data.
- Automatic creation of cloud accounts or billing resources.
- Automatic approval of all changes.

These capabilities can become separate golden paths or workflows once proper controls and owners are in place.

## 4. Mapping the Developer Journey

A golden path must be designed around the outcomes developers want to achieve, not just the list of tools the platform team maintains.

~~~mermaid
flowchart TD
    A["Developer opens Backstage"] --> B["Selects Java Service Template"]
    B --> C["Enters name, description, owner, System"]
    C --> D["Scaffolder validates inputs"]
    D --> E["Creates repository and source skeleton"]
    E --> F["Registers Component in Catalog"]
    F --> G["Generates TechDocs and CI workflow"]
    G --> H["Developer opens first PR"]
    H --> I["CI: build, test, scan, policy"]
    I --> J["Review and merge"]
    J --> K["Deploy to first environment"]
    K --> L["Verify health, telemetry, and runbook"]
    L --> M["Service handed over to owner"]
~~~

For each step, define:

- Inputs the developer must supply.
- Outputs produced by the workflow.
- The automation/action responsible.
- Required permissions.
- Failure modes and retry handling.
- Evidence or links returned to the developer.
- The owner when the workflow fails.

Do not force developers to re-enter information already present in the Catalog or identity provider when existing entities can be safely selected.

## 5. Designing the Golden Path Contract

The template serves as the interface between the developer and platform capabilities. Define the contract before writing YAML.

### Minimum Inputs

| Input | Purpose | Validation |
|---|---|---|
| name | Service/repository name | Pattern, length, uniqueness |
| description | Functional description | Required, not just repeating the name |
| owner | Accountable team | EntityPicker pointing to a valid Group |
| system | Business system | EntityPicker pointing to a valid System |
| repoUrl | Repository destination | Allow only approved hosts/repositories |
| lifecycle | Service stage | Select from organization-defined values |
| language/runtime | Runtime baseline | Select supported versions |
| deploymentTarget | Deployment environment | Show only permitted targets |

Do not let developers enter owners as free text when the Catalog already contains Group entities. Using an entity picker reduces broken references and enforces consistent ownership relations.

### Output Contract

Upon completion, the workflow should return:

- Repository URL.
- Catalog entity reference.
- Link to TechDocs.
- Link to the CI pipeline or first run.
- Next-step instructions.
- Support/owner information.

If a step fails after the repository has been created, the workflow must surface the created artifacts and provide retry/recovery instructions. Do not report the entire workflow as successful if Catalog registration or publishing did not finish.

## 6. Designing Guardrails and Policies

Not every configuration option should be a user input. Settings affecting security, operations, or cost need clear defaults and policies.

### Rule Classification

| Type | Enforcement mechanism | Example |
|---|---|---|
| Required | Prevent proceeding if missing | Owner and repository name |
| Default | Pre-filled standard value | Supported Java runtime |
| Constrained choice | Select from an allowlist | Deployment target, license |
| Policy gate | Automated check before promotion | Security scan, branch protection |
| Approval | Requires an authorized role | Production access or public ingress |
| Advisory | Recommendation with explanation | Starter SLO, dashboard conventions |
| Exception | Time-bound approval workflow | Non-baseline runtime |

### Where Should Guardrails Be Placed?

- Template UI: guides users to select valid inputs.
- Scaffolder backend: validates inputs and runs privileged actions.
- Repository: CODEOWNERS, branch protection, and policy files.
- CI: build, test, scan, license, and policy checks.
- Deployment platform: admission policies, IAM, network policies, and approvals.
- Runtime: telemetry, drift detection, and compliance monitoring.

Do not rely solely on UI validation. Users can call APIs directly or modify the repository after the template runs. Mandatory rules must be enforced in authoritative systems such as CI, IAM, or the deployment platform.

### Guardrails Should Not Become Arbitrary Barriers

Each guardrail needs:

- A specific risk objective.
- An owner.
- An applicability scope.
- A verification method.
- Actionable error messages.
- An exception mechanism if permitted by policy.
- Evidence and an audit trail.

If a rule is frequently bypassed, review its suitability or the golden path's usability rather than simply adding more warnings.

## 7. Governance Model and Responsibilities

A golden path is a shared product between the platform team and adopting teams. Define who sets standards, who maintains templates, who approves exceptions, and who owns the resulting services.

| Role | Responsibility |
|---|---|
| Platform product owner | Roadmap, user needs, and priorities |
| Golden path maintainer | Templates, skeletons, actions, and versioning |
| Security | Guardrails, identity, secrets, and policies |
| SRE/platform operations | Deployment baseline, observability, reliability |
| Service owner | Code, business behavior, SLOs, and incidents |
| Developer | Providing accurate inputs, reviewing output, operating the service |
| Architecture/domain owner | Domain standards and architectural exceptions |

### Condensed RACI

| Activity | Platform | Security | Service owner | Developer |
|---|---|---|---|---|
| Maintain template | A/R | C | C | I |
| Define guardrails | R | A/R | C | I |
| Create service | C | I | A | R |
| Approve production access | C | C | A/R per policy | I |
| Fix service bugs | C | C | A | R |
| Upgrade template | A/R | C | C | I |
| Exceptions | R | A/C per risk type | C | I |

Adapt the RACI to the organization. A is accountable, R is responsible, C is consulted, and I is informed.

### Governance Reviews

A platform governance board or working group can review:

- New golden paths or breaking changes.
- Runtime/framework baselines.
- Security policies and exceptions.
- Template deprecations.
- New plugins/actions with system access.
- Metrics and developer feedback.

Do not route minor text edits through a board. Use risk tiers to determine the appropriate review level.

## 8. Software Template Structure in Backstage

Backstage Software Templates use the Scaffolder to collect inputs, execute project creation steps, and return result links. Templates are declared as Template entities and registered in the Catalog.

A template typically includes:

- metadata: name, title, description, tags, and annotations.
- spec.type: template type, e.g., service.
- spec.parameters: input form.
- spec.steps: ordered actions.
- spec.output: links or entity references returned to the developer.

### Condensed Template Example

~~~yaml
apiVersion: scaffolder.backstage.io/v1beta3
kind: Template
metadata:
  name: java-service-golden-path
  title: Java Service Golden Path
  description: Creates a Spring Boot service with Catalog, TechDocs, and CI baseline
  tags:
    - java
    - spring-boot
    - service
spec:
  owner: group:default/platform-engineering
  type: service
  parameters:
    - title: Service Information
      required:
        - name
        - description
        - owner
        - system
      properties:
        name:
          title: Service Name
          type: string
          pattern: '^[a-z][a-z0-9-]{2,39}$'
        description:
          title: Description
          type: string
          minLength: 20
        owner:
          title: Owning Team
          type: string
          ui:field: OwnerPicker
        system:
          title: System
          type: string
          ui:field: EntityPicker
          ui:options:
            allowedKinds:
              - System
    - title: Repository
      required:
        - repoUrl
      properties:
        repoUrl:
          title: Git repository
          type: string
          ui:field: RepoUrlPicker
          ui:options:
            allowedHosts:
              - github.com
  steps:
    - id: fetch
      name: Create project from skeleton
      action: fetch:template
      input:
        url: ./skeleton
        values:
          name: ${{ parameters.name }}
          description: ${{ parameters.description }}
          owner: ${{ parameters.owner }}
          system: ${{ parameters.system }}
    - id: publish
      name: Create repository
      action: publish:github
      input:
        repoUrl: ${{ parameters.repoUrl }}
        description: ${{ parameters.description }}
        defaultBranch: main
    - id: register
      name: Register in Software Catalog
      action: catalog:register
      input:
        repoContentsUrl: ${{ steps.publish.output.repoContentsUrl }}
        catalogInfoPath: /catalog-info.yaml
  output:
    links:
      - title: Repository
        url: ${{ steps.publish.output.remoteUrl }}
      - title: Open in Catalog
        entityRef: ${{ steps.register.output.entityRef }}
~~~

This example is for design and review purposes, not an out-of-the-box configuration for every Backstage instance. OwnerPicker, EntityPicker, RepoUrlPicker, publish:github, and other actions require the corresponding plugins/actions to be installed and configured. Some portals run different Scaffolder versions or actions; check the schema of your running version before publishing templates.

The Group declared in the Template's spec.owner, such as platform-engineering, must exist in the Catalog. The Catalog link returns the Component entity; once TechDocs is built/published and properly annotated, developers can open the TechDocs tab from the entity page. If your organization has a dedicated documentation URL, add that output link only after the builder provides a stable URL.

### Review Points

- Allow only repository hosts on an allowlist.
- Check that the name does not collide with existing entities/repositories.
- Owner/System must be valid entities.
- The Template owner must be a real, maintained Group.
- Do not ask developers to input tokens or secrets.
- Backend actions must use least-privilege service identity credentials.
- Publish and register actions must produce clear outputs.
- Retries must not accidentally create duplicate repositories or entities.
- Failed workflows must indicate clearly which steps completed.

## 9. Repository Skeleton for a Java Service

The template generates a consistent structure:

~~~text
order-service/
  catalog-info.yaml
  pom.xml
  Dockerfile
  mkdocs.yml
  README.md
  docs/
    index.md
    development.md
    operations.md
    architecture.md
  src/
    main/
      java/
      resources/
    test/
      java/
  .github/
    workflows/
      ci.yml
  deploy/
    values.yaml
~~~

Not every service requires the exact same deploy folder or pipeline. A golden path should generate just enough structure for the supported workload, avoiding boilerplate files that go unmaintained.

### Catalog Metadata in the Skeleton

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: ${{ values.name }}
  description: ${{ values.description }}
  annotations:
    backstage.io/techdocs-ref: dir:.
spec:
  type: service
  lifecycle: experimental
  owner: ${{ values.owner }}
  system: ${{ values.system }}
~~~

The `values.*` variables are passed from the `fetch:template` step in the example. A real template must supply all variables accurately and handle values with special characters. To add repository link annotations, derive values from the actual repository output/owner/repo matching the configured Git provider; do not reference variables that were not passed into the skeleton. Never leave unrendered placeholders in metadata.

### Initial Lifecycle

A new service can start in `experimental` or an equivalent lifecycle per organizational convention. Promote it to `production` only after meeting defined readiness criteria. Never default every newly created repository to production-ready.

## 10. Embedding TechDocs into the Golden Path

TechDocs keeps technical documentation close to code and renders it inside Backstage. A documentation baseline should cover:

- Service overview and purpose.
- Local setup instructions.
- Build and test instructions.
- Architecture and dependencies.
- API/event contracts.
- Environment configuration.
- Deployment instructions.
- Dashboards and alerts.
- Runbooks and troubleshooting.
- Owners and escalation.

### Example mkdocs.yml

~~~yaml
site_name: ${{ values.name }}
nav:
  - Overview: index.md
  - Development: development.md
  - Architecture: architecture.md
  - Operations: operations.md
plugins:
  - techdocs-core
~~~

### TechDocs Annotation

~~~yaml
metadata:
  annotations:
    backstage.io/techdocs-ref: dir:.
~~~

This annotation tells TechDocs to read documentation from the repository directory as configured. The TechDocs backend/build strategy must be installed and properly configured; adding the annotation alone will not generate documentation pages if `mkdocs.yml`, `docs`, or the builder is missing.

### Documentation Quality

- Avoid headings containing only placeholders.
- Provide tested local commands.
- Document required dependencies and permissions.
- Include triggers, mitigation steps, and rollback conditions in runbooks.
- Never include secrets or production data in docs.
- Have CI validate the TechDocs build or markdown as supported by the pipeline.

## 11. CI Baseline and Quality Gates

The golden path should generate a minimal pipeline so every service shares a baseline quality bar.

### Suggested CI Steps

1. Check out source code.
2. Set up a supported JDK.
3. Build with Maven/Gradle.
4. Run unit tests.
5. Run static analysis.
6. Check dependencies and licenses per policy.
7. Build container image.
8. Scan image and dependencies.
9. Validate Catalog metadata.
10. Build TechDocs.
11. Publish artifacts per branch/tag policy.

### Conceptual Workflow Example

~~~yaml
name: service-ci
on:
  pull_request:
  push:
    branches:
      - main
permissions:
  contents: read
jobs:
  verify:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'
          cache: maven
      - name: Build and test
        run: ./mvnw --batch-mode verify
      - name: Validate Catalog metadata
        run: ./scripts/validate-catalog-metadata.sh
      - name: Build documentation
        run: mkdocs build --strict
~~~

The workflow above is conceptual. Action versions, runners, Maven wrappers, scripts, and docs tools must be verified for the organization's environment. Never use `permissions: write-all`; grant only minimal permissions to jobs that publish artifacts or update repositories.

### CI Does Not Replace Runtime Policy

CI proves that checks ran against source/artifacts. The deployment platform must still verify image provenance, policies, identity, environment approvals, and runtime configuration.

## 12. CD and Environment Promotion

The golden path should standardize how artifacts move across environments:

~~~text
Pull Request
    |
    v
CI build + test + scan
    |
    v
Immutable artifact
    |
    v
Development
    |
    v
Staging + integration checks
    |
    v
Production approval / policy gate
    |
    v
Production rollout
    |
    v
Health + SLO + business validation
~~~

### Principles

- Build one artifact and promote the exact same digest across environments.
- Never rebuild different contents for production.
- Separate environment configuration from the artifact.
- Use dedicated identities for deployment automation.
- Require production approvals based on risk tier.
- Enforce health gates and rollback/roll-forward plans.
- Record release IDs, artifact digests, and deployment events.

The golden path can generate pipeline files and deployment manifests, but production deployment permissions must still be granted via IAM/RBAC and policies. Templates must never embed production credentials in repositories.

## 13. Identity and Permissions in Scaffolder

The Scaffolder backend executes actions on behalf of workflows. Consequently, backend actions can wield broader permissions than the developer clicking the button unless carefully designed.

### Separating Identity Types

| Identity | Purpose | Principle |
|---|---|---|
| Developer identity | Identifies who initiated the template | Authenticated via organization-supported provider |
| Backstage backend identity | Reads/writes integrated systems | Least privilege and secret management |
| Repository automation identity | Creates repositories/PRs | Only permissions needed for the org/project |
| CI identity | Builds/scans/publishes artifacts | Federation/OIDC where supported, avoiding long-lived keys |
| Deployment identity | Promotes workloads | Scoped by environment and service |
| Runtime service identity | Service accesses dependencies | Workload identity, never user credentials |

### Controlling Scaffolder Actions

- Install only necessary actions.
- Restrict allowed hosts and fetch URLs.
- Validate inputs before execution.
- Never let templates accept arbitrary shell commands.
- Load credentials from a secret store or backend config.
- Audit task initiators and action executions.
- Restrict repository publishing permissions by namespace/team.
- Never write secrets into task logs or outputs.

### Owner Is Not a Permission

`spec.owner` in the Catalog establishes accountability. It does not automatically grant permissions to create repositories, deploy to production, or read secrets. Use the permission framework and IAM systems to determine who may run templates/actions and access resources.

## 14. Software Catalog Integration and Metadata Governance

Every service created from the golden path should have:

- A Component entity.
- A valid owner.
- A System if the service belongs to a business system.
- An initial lifecycle.
- A repository annotation.
- A TechDocs annotation.
- An API entity or reference when a contract exists.
- Resource/dependency references when known.

### Minimum Metadata

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: order-service
  description: Service for processing orders
  annotations:
    github.com/project-slug: acme/order-service
    backstage.io/techdocs-ref: dir:.
spec:
  type: service
  lifecycle: experimental
  owner: group:default/team-commerce
  system: system:default/order-platform
~~~

This is an illustrative example. The Owner and System must exist in the Catalog. The repository annotation must match the integrated Git provider. If the service does not yet belong to a System, do not create dummy references.

### Controlling Metadata

- Validate schema in CI.
- Check owner references.
- Check for duplicate entity identities.
- Review ownership changes.
- Periodically review orphaned entities.
- Include Catalog metadata changes in pull requests alongside code.

## 15. Golden Path Security Baseline

The golden path should produce services with a sound security posture from day one.

### Source and Dependencies

- Private repositories or visibility per policy.
- Branch protection and required reviews.
- Dependency pinning/locking per build tool.
- Dependency vulnerability scanning.
- Secret scanning.
- License policy checks if required by the organization.
- CODEOWNERS for sensitive directories.

### Container and Runtime

- Maintained base images.
- Non-root execution if supported by the runtime.
- Never embed secrets in images.
- Reasonable initial resource requests/limits.
- Appropriate readiness/liveness/startup probes.
- Read-only root filesystem and platform-aligned security contexts.
- Minimal network egress.
- Verified image digests/provenance.

### Identity and Data

- Avoid static credentials when workload identity is available.
- Retrieve secrets from a secret manager.
- Use TLS for connections requiring protection.
- Apply data classification and logging redaction.
- Enforce role/scope-based authorization.
- Do not grant services default access to all databases or topics.

### Security Gates

Findings exceeding policy thresholds can block promotion. Exceptions require an owner, rationale, scope, compensating controls, and an expiry. Never allow templates to auto-generate exceptions or auto-approve policies.

## 16. Observability and Operational Readiness

A service generated from the golden path must include a baseline enabling operations teams to monitor health and investigate incidents.

### Logs

- Structured logs.
- Timestamps with timezones.
- Correlation/trace IDs.
- Service name, version, and environment.
- Never log secrets or sensitive payloads.

### Metrics

- Request rate.
- Error rate.
- Latency percentiles.
- Saturation/capacity.
- Dependency errors/timeouts.
- Key business metrics.

### Tracing

- Propagate trace context.
- Instrument inbound/outbound requests.
- Record dependency spans.
- Apply policy-based sampling.
- Avoid putting PII or secrets into span attributes.

### Health Endpoints

- Readiness reflects ability to serve traffic.
- Liveness detects unrecoverable process states.
- Startup probes protect slow-starting applications.
- Avoid making liveness directly dependent on every downstream dependency if it risks restart storms.

### Operational Documentation

TechDocs should include dashboard links, alerts, SLOs, runbooks, dependency owners, and rollback procedures. A service lacking telemetry and runbooks should not be considered production-ready simply because deployment succeeded.

## 17. SLOs and Maturity Gates

A golden path can supply starter SLOs, but should not enforce a single uniform number across all services. Service owners must select SLIs aligned with business criticality.

### Example Maturity Stages

| Stage | Criteria |
|---|---|
| Created | Repository and Catalog entity created |
| Development Ready | Build/tests run, docs and owner complete |
| Deployable | Artifacts, config, CI/CD, and security gates operational |
| Production Candidate | Staging validation, dashboards, alerts, and rollback plan |
| Production Ready | Approvals, SLOs, on-call, runbooks, access, and recovery verified |
| Mature | Periodic SLO reviews, dependency reviews, patching, and lifecycle governance |

### Promotion Criteria

Before production:

- Owner and escalation path confirmed.
- Health/readiness checks functioning.
- Logs/metrics/traces accessible.
- Security scans and policy gates passing.
- Appropriate deployment strategy in place.
- Rollback/roll-forward evaluated.
- SLO/SLIs and alerts have owners.
- Data backup/migration plan if the service is stateful.
- Dependencies and access scopes reviewed.

Do not mark a service as production based solely on the lifecycle field in YAML. Combine metadata with evidence from pipelines and runtime.

## 18. Versioning and Upgrading the Golden Path

Golden paths must evolve as Java runtimes, frameworks, base images, pipelines, or security baselines change. If a template is copied once into repositories, the platform team will struggle to upgrade existing services.

### Versioning Strategy

- Tag templates with versions or release notes.
- Record the golden path version in service metadata/README.
- Maintain a changelog.
- Classify updates: patch, minor, breaking.
- Provide a compatibility window for major changes.
- Test upgrades on sample repositories.
- Provide migration guides.
- Publish deprecation timelines and support end dates.

### Template Versions Do Not Automatically Upgrade Existing Repositories

Creating a repository from a template is a one-time initialization action. When the template changes, existing repositories do not automatically receive updates. Separate mechanisms are needed, such as:

- Dependabot/Renovate or dependency update bots.
- Platform-team-generated sample pull requests.
- Reusable workflow/action versioning.
- Base image update automation.
- Reviewed codemods or migration scripts.
- Golden path adoption dashboards.

Do not push changes directly into developer repositories bypassing review, unless organizational policy explicitly defines such automation.

### Deprecation

When a golden path reaches end-of-support:

1. Announce the rationale and deprecation date.
2. Identify services still using older versions.
3. Provide migration guides and tooling.
4. Track adoption.
5. Support time-bound exceptions if necessary.
6. Stop creating new services from the old template.
7. Retire the template after the support window.

## 19. Designing the Exception Path

Not every service fits a single golden path. A workload may need a different runtime, a dedicated network boundary, or specialized data processing.

An exception path requires:

- Technical need and rationale.
- The golden path baseline evaluated and its specific limitations.
- Resulting risks.
- Accountable owner.
- Alternative guardrails or compensating controls.
- Approvers matching the risk tier.
- Expiry date and review date.
- A plan to return to the paved road if feasible.

Exceptions must not become unowned custom templates. If multiple teams repeatedly request the same exception, the platform team should consider expanding the golden path.

## 20. Measuring Golden Path Effectiveness

Do not judge a golden path solely by the number of templates built or repositories generated.

### Adoption Metrics

- Number of services created via templates.
- Percentage of new services using golden paths.
- Percentage of services on supported template versions.
- Percentage of services with complete owner/System/TechDocs.

### Developer Experience Metrics

- Time to first successful build.
- Time to first deployment.
- Onboarding completion duration.
- First-pass workflow success rate.
- Task failure rate and retry counts.
- Developer satisfaction/feedback.

### Operational Metrics

- Pipeline pass rate.
- Security findings by service cohort.
- Percentage of services with dashboards/alerts/runbooks.
- Deployment failure/change failure rate.
- Mean time to restore if collected.
- Count of orphaned services or invalid owners.

### Platform Cost

- Operating cost of Backstage and plugins.
- Build/scan/docs execution cost.
- Template support and maintenance cost.
- Infrastructure cost driven by default resource requests.

### Caution When Using Metrics

Do not incentivize developers to pick golden paths just to hit an adoption KPI. If a template does not fit a workload, capture the reason and improve. Metrics should surface friction and risk, not be used to rank individuals.

## 21. Golden Path Governance Lifecycle

A golden path follows a product lifecycle:

~~~text
Discover need
    |
    v
Design journey and controls
    |
    v
Prototype with pilot teams
    |
    v
Security / architecture review
    |
    v
Publish template and documentation
    |
    v
Measure adoption and outcomes
    |
    v
Maintain / improve / version
    |
    +----> Deprecate and migrate
~~~

### Recurring Activities

- Review framework/runtime support.
- Update base images and dependency policies.
- Run end-to-end template tests.
- Review Scaffolder actions and credential scopes.
- Verify TechDocs builds.
- Review permissions and integrations.
- Collect developer feedback.
- Audit services on older versions.
- Announce changes and deprecations.

## 22. Runbook for Golden Path Failures

When a developer cannot create a service:

1. Record the task ID, template name/version, and initiator.
2. Identify the failing step: fetch, publish, register, or output.
3. Verify inputs and entity references.
4. Inspect backend logs and Scaffolder task logs.
5. Verify credentials/service identity and repository permissions.
6. Check action/plugin versions and configuration.
7. Determine whether the repository was already created.
8. Determine whether the Catalog entity was already registered.
9. Retry or clean up according to idempotency and policy.
10. Log an incident and remediation if the failure affects multiple developers.

### Partial Failures

A Scaffolder workflow might finish creating a repository but fail at the Catalog registration step. In that case:

- Do not reflexively create a second repository.
- Save the repository URL and task outputs.
- Fix the cause of the registration failure.
- Retry only the appropriate step if supported by the workflow, or register via an authorized procedure.
- Verify that Catalog entities are not duplicated.

Each action should have clear retry behavior. If an action is not idempotent, design a recovery path and surface partial outputs to the developer.

## 23. Lab Exercise: Designing a Java Service Golden Path

**Scenario:** The Platform team wants to reduce new service creation time and standardize metadata, docs, CI, and security baselines. A Commerce team will pilot the golden path with `order-service`.

### Part A — Define Needs and Policy

1. Interview developers, tech leads, and service owners.
2. Scope a stateless Java REST service workload.
3. Select supported runtime, build tool, repository provider, and deployment targets.
4. List inputs, outputs, and failure modes.
5. Classify required/default/constrained/approval/exception rules.
6. Identify the platform owner, security reviewer, and service owner.

### Part B — Design the Template

1. Create the Template entity `java-service-golden-path`.
2. Add inputs for name, description, owner, System, and repository.
3. Validate name patterns and repository hosts.
4. Create the Java/Spring Boot skeleton.
5. Generate `catalog-info.yaml`.
6. Generate `mkdocs.yml` and starter docs.
7. Add a CI workflow for build/test/metadata/docs.
8. Publish the repository and register the Component.
9. Return links for the repository, Catalog, and TechDocs.

### Part C — Add Guardrails

1. Require a valid owner Group.
2. Restrict repository hosts via an allowlist.
3. Prevent templates from accepting secrets.
4. Use least-privilege backend integration credentials.
5. Enable branch protection and required reviews.
6. Run dependency/image scans.
7. Require environment-based deployment approvals.
8. Define a time-bound exception path.

### Part D — Pilot and Measure

1. Invite a pilot team to create a service.
2. Track task completion and per-step errors.
3. Measure time to first build/deploy.
4. Verify Catalog ownership and TechDocs.
5. Verify CI/security gates.
6. Interview developers after usage.
7. Prioritize fixing the biggest friction points.

### Part E — Publish and Operate

1. Version the template.
2. Write a changelog and support policy.
3. Publish the golden path in Backstage.
4. Establish owners and escalation paths.
5. Create an adoption/quality dashboard.
6. Schedule reviews for runtimes, plugins, and credentials.
7. Define deprecation and migration processes.

## 24. Golden Path Design Sheet

| Item | Required details |
|---|---|
| Persona | Who will use the golden path? |
| Workload | Which service/runtime types are supported? |
| Developer outcome | What does the developer receive after the workflow? |
| Input contract | Required fields, defaults, and constrained choices |
| Output contract | Repository, Catalog, docs, pipeline links |
| Template owner | Who maintains the template, actions, and skeleton? |
| Catalog model | Component, owner, System, API, Resource |
| TechDocs | Docs structure, builder, and publishing strategy |
| CI/CD | Build, test, scan, artifact, promotion |
| Identity | Developer, backend, CI, deployment, runtime identities |
| Guardrails | Policies, approvals, exceptions, and evidence |
| Observability | Logs, metrics, traces, health, and SLOs |
| Support | Runbook, escalation, and incident ownership |
| Versioning | Template version, changelog, deprecation |
| Metrics | Adoption, developer time, failures, and operational quality |

## 25. Acceptance Criteria

A golden path is ready for pilot when:

- Developers understand what the template creates before running it.
- Inputs have appropriate validation and entity pickers.
- Owner/System references are verified.
- Repositories are created with the right structure and branch policies.
- Catalog Components are registered and discoverable.
- TechDocs build cleanly and contain useful guidance.
- CI build/test/metadata checks run properly.
- Secrets do not appear in repositories, logs, or template outputs.
- Backend/CI/deployment identities hold least-privilege permissions.
- Partial failures and retries are handled.
- An owner, support channel, and version policy exist.
- Pilot developers can complete the flow without manual platform-team intervention on standard steps.

### Conditions Not Yet Ready to Scale

- The template creates repositories but fails to register them in the Catalog.
- Default owners do not exist or lack accountability.
- CI uses personal credentials or overly broad permissions.
- TechDocs contain only placeholders.
- Failed workflows do not identify already-created resources.
- Duplicate repositories/entities are not handled.
- Production deployments lack policy-mandated approvals or health gates.

## 26. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Building templates around tools instead of developer journeys | Bloated forms that fail to solve onboarding | Start from developer outcomes and friction |
| One template for all workload types | Too many optional inputs and complex branches | Create dedicated golden paths per workload |
| Allowing free-text owner entry | Wrong or unresolved Catalog ownership | Entity pickers and validation |
| Treating Catalog owner as IAM permission | Misdesigned access controls | Separate accountability from authorization |
| Putting secrets in template parameters/outputs | Credentials exposed in task logs/repos | Secret managers and backend integrations |
| Validating only in the UI | Inputs can be bypassed | Enforce policies at backend/CI/deployment |
| Ignoring partial failures | Repo created but Catalog missing | Task outputs, idempotency, and recovery |
| Unversioned templates | Changes break existing services | Versioning, changelogs, and migration |
| Placeholder TechDocs | Services lack operational documentation | Meaningful docs starters and CI validation |
| Forcing one deployment strategy on all services | Misaligned with workload risk/state | Baselines per service type and risk tier |
| Measuring adoption by template run count | Optimizes quantity over quality | Measure time-to-value, success, and feedback |
| No exception path | Developers bypass golden paths | Exceptions with owners, controls, and expiry |

## 27. Lab Completion Criteria

Learners complete this lesson when they can:

1. Explain golden paths, paved roads, guardrails, and exception paths.
2. Define personas, workload scope, and developer journeys.
3. Write an input/output contract for a golden path.
4. Design governance, ownership, and RACI.
5. Build a Backstage Scaffolder Template with validation and entity pickers.
6. Create a Java service skeleton with Catalog metadata.
7. Integrate TechDocs and a CI baseline.
8. Design CD promotion, identities, and permissions.
9. Place security/operational guardrails at the proper layers.
10. Define maturity gates and SLO readiness.
11. Version, deprecate, and upgrade golden paths.
12. Design a controlled exception path.
13. Measure adoption, developer experience, and operational quality.
14. Run a pilot and handle partial failures.

A golden path succeeds when developers can self-serve a service with the right structure, ownership, documentation, pipelines, and guardrails from day one, while the platform team can sustain and evolve that route as an internal product. Backstage provides the UI and workflow orchestration to connect these capabilities; ultimate quality depends on clear contracts, policies enforced in the right systems, secure identities, trustworthy metadata sources, and continuous feedback loops from adopting teams.
