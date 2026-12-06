# Designing Templates for Repository Creation, Application Structure, and Initial Configuration

## 1. The Problem and Role in an Internal Developer Platform

In an **Internal Developer Platform (IDP)**, developers should not have to hunt through scattered documentation, copy old repositories, request permissions one by one, and wire up pipelines manually every time they start a new service. A **project template** defines how an organization-approved project type is initialized: it creates the repository, lays out the source code and tests, sets default configurations, connects operational tooling, and hands off a runnable starting point.

A template is part of the **golden path**, not the entire golden path. The golden path also includes access permissions, infrastructure, deployment, observability, documentation, and support. A well-designed template enables developers to self-serve repetitive work while the platform team enforces defaults for security, operability, and cost.

For example, when the Checkout team needs to create `orders-api`, they select the **HTTP Service** template and enter the service name and owning team. The platform creates a dedicated repository with a runnable application, tests, CI, development deployment configuration, documentation, and a service catalog registration. The creator can run tests locally and open their first pull request without redesigning the skeleton from scratch.

**Lesson objectives:** design a template with an explicit input/output contract; separate template sources from generated repositories; choose a safe application structure and configuration; connect the self-service lifecycle with the catalog, CI/CD, and infrastructure; and test, version, and measure template quality.

### Common Template Types

| Type | Typical Outputs | Areas to Standardize |
| --- | --- | --- |
| HTTP API/service | Application with health endpoint, tests, container, deployment | HTTP configuration, network permissions, health/readiness, observability |
| Background worker | Process handling queues or scheduled jobs | Retries, idempotency, dead-letter queue, shutdown |
| Frontend | Web app, tests, build, hosting configuration | Client environment variables, CSP, dependency checks |
| Library/SDK | Library package and release pipeline | Versioning, compatibility, package metadata, provenance |
| Infrastructure module | Resource declaration module and verification pipeline | Policies, permission boundaries, drift control, ownership |

Avoid building one "mega-generalized" template with dozens of options that make outputs hard to control. Start with a few service types that address clear needs, share common components for CI, observability, and policies, and only add variants when they create a meaningful difference.

## 2. Designing from the Developer Journey

Before writing template files, describe the project creation experience as an **internal service contract**:

1. **Discovery:** the user finds the template via the portal/catalog and reads its purpose, usage conditions, and example outputs.
2. **Declaration:** they enter the service name, owning team, workload type, data sensitivity, and allowed options.
3. **Validation:** the platform verifies the user, team permissions, name uniqueness, quotas, policies, and template eligibility.
4. **Initialization:** it creates the source code, repository, access permissions, CI, and catalog registration in a controlled order.
5. **Handoff:** it returns the repository URL, catalog entity, CI link, and run/deployment instructions.
6. **Tracking:** it reports step-by-step status, actionable errors, and safe retry capability.

~~~mermaid
flowchart LR
    A[Developer Portal] --> B[Select template]
    B --> C[Enter parameters]
    C --> D{Validation & policy}
    D -->|Failed| E[Specific error message]
    D -->|Passed| F[Render skeleton]
    F --> G[Create repository]
    G --> H[Configure CI and permissions]
    H --> I[Register service catalog]
    I --> J[Return links & instructions]
~~~

A **READY** outcome must have a concrete meaning. For instance, "repo created" is only `REPOSITORY_CREATED`; use `READY` only when all steps required by the contract succeed. If resource provisioning or deployment is optional, represent that status separately.

### Defining the Input and Output Contract

| Category | Example | Rule |
| --- | --- | --- |
| Identity | `serviceName = orders-api` | Unique within the organization scope, normalized into a stable identifier |
| Ownership | `ownerTeam = team-checkout` | Selected from the identity/service catalog; requester has permission to create for the team |
| Project type | `templateId = node-http-service` | Explicitly versioned and supported template |
| Data classification | `dataClassification = internal` | Determines appropriate logging, storage, and access configuration |
| Deployment target | `deploymentTarget = kubernetes` | Only displays targets that the team/context is permitted to use |
| Outputs | `repositoryUrl`, `catalogRef`, `pipelineUrl` | Real, accessible URLs returned after the corresponding step completes |

Clearly distinguish **initialization parameters** (name, owner, architectural choices) from **runtime configuration** (endpoints, feature flags, resources) and **secrets** (tokens, passwords, keys). Never put secrets into template parameters and render them into files committed to Git.

## 3. Defining Template Responsibility Boundaries

A template should own repetitive decisions made at project creation time—not silently turn into a tool that manages the entire service lifecycle.

| Component | What should the template do? | Who maintains it after creation? |
| --- | --- | --- |
| Repository | Set name, default branch, branch protection, and permission groups per policy | Repo owning team and source code governance |
| Application skeleton | Generate entry point, health endpoint, tests, and module structure | Product team |
| CI | Enable lint, test, build, dependency checks, and artifact checks | Product team using platform standard workflows |
| CD | Connect supported deployment paths and clarify approval conditions | Application team and platform team |
| Infrastructure | Call self-service APIs/modules with policies, quotas, and audit | Platform manages resources; consuming team is responsible for the workload |
| Catalog | Register component, owner, service type, and links | Owner updates metadata across the lifecycle |
| Configuration | Generate non-sensitive defaults and configuration schema | Owner adjusts via GitOps/config service |
| Secrets | Create references to secret manager or permission request instructions | Platform manages the mechanism; owner manages scope of use |

Three key design principles:

- **Secure defaults:** valid configurations out of the box; do not enable public access, system privileges, or admin endpoints merely for testing convenience.
- **Minimal choices with sufficient extensibility:** for every new parameter, define its use case, constraints, and testing approach; options must not become an unmaintainable matrix.
- **Clear ownership handoff:** after repo generation, the product team can modify the source code; the platform team remains responsible for template quality and shared components.

A useful design decision is to separate the core template (`service-http`) from **shared modules** such as CI workflows, telemetry configuration, and deployment manifests. This avoids duplicating the same policy across multiple skeletons.

## 4. Template Source Structure and Generated Repositories

Distinguish between two repositories:

- **Template repository:** owned by the platform team, containing the skeleton, input definitions, generation steps, and template tests.
- **Generated application repository:** owned by the product team, containing real runnable code, configuration, documentation, and its own commit history.

Example **template source** structure:

~~~text
templates/
└── node-http-service/
    ├── template.yaml                 # Metadata, parameters, outputs, version
    ├── skeleton/
    │   ├── README.md
    │   ├── catalog-info.yaml
    │   ├── package.json
    │   ├── src/
    │   │   ├── app.ts
    │   │   └── config.ts
    │   ├── test/
    │   │   └── health.test.ts
    │   ├── Dockerfile
    │   ├── .gitignore
    │   ├── .editorconfig
    │   ├── .github/
    │   │   └── workflows/ci.yml
    │   ├── config/
    │   │   └── default.yaml
    │   └── deploy/
    │       ├── base/
    │       └── overlays/dev/
    └── tests/
        ├── valid-input.json
        └── expected-files.txt
~~~

After rendering with `serviceName=orders-api`, the user receives the **`orders-api` repository**, containing the contents of `skeleton/`, without template management files such as `template.yaml` or `tests/expected-files.txt`.

An application structure should immediately answer five questions: where does code run (`src/`), how is it tested (`test/`), how is it built (`Dockerfile` and CI), how is it deployed (`deploy/`), and who owns it and where to reach them (`catalog-info.yaml`, `README.md`). Do not create dozens of "just in case" directories that clutter new services.

### Separating Configuration by Purpose

| Location | Valid Contents | Must Not Contain |
| --- | --- | --- |
| `config/default.yaml` | Port, default timeouts, non-sensitive telemetry config | Tokens, passwords, private keys |
| `deploy/base/` | Standard Deployment, probes, resource requests/limits | Real environment credentials |
| `deploy/overlays/dev/` | Controlled overrides for the dev environment | Unnecessary copies of production config |
| CI workflow | Build/test steps and references to runtime-injected secrets | Hard-coded secret strings |
| `README.md` | Startup runbook, test commands, support links | Real secrets or internal info beyond repo sharing scope |

Configuration should be typed and validated at startup. For example, port must be a valid number, timeout must be positive, and required endpoints must be present; invalid values should emit a clear error and fail fast.

## 5. Defining a Template as a Versioned Contract

Below is an **illustrative, tool-agnostic specification** expressing the contract of a project template. The `actions` and `outputs` fields must be mapped to the specific API/scaffolder of your IDP; this snippet is not a ready-made schema for Backstage or any specific product.

~~~yaml
apiVersion: idp.example/v1
kind: ProjectTemplate
metadata:
  id: node-http-service
  title: Node.js HTTP Service
  version: 1.2.0
  owner: platform-team
  description: Initialize an HTTP API with CI, catalog, and dev deployment
spec:
  inputs:
    serviceName:
      type: string
      required: true
      pattern: '^[a-z][a-z0-9-]{2,39}$'
      example: orders-api
    ownerTeam:
      type: catalogGroup
      required: true
    dataClassification:
      type: enum
      values: [public, internal, confidential]
      default: internal
    visibility:
      type: enum
      values: [private, internal]
      default: private
  actions:
    - validateRequest
    - renderSkeleton
    - createRepository
    - applyRepositoryPolicy
    - configurePipeline
    - registerServiceCatalog
  outputs:
    - repositoryUrl
    - catalogRef
    - pipelineUrl
~~~

The example specifies a service name starting with a lowercase letter, 3–40 characters long, containing lowercase letters, digits, or hyphens. The regex above still allows a trailing hyphen; if the target ecosystem rejects that, add a check ensuring it ends with an alphanumeric character. Do not rely solely on UI validation: the backend API must re-validate and handle concurrent requests trying to claim the same name.

Distinguish three types of values:

- **Direct user input:** short description or service name, with maximum length and character validation.
- **Selected from authoritative sources:** owning team from identity/catalog; cluster or account from a list of approved resources.
- **Derived from policy:** namespace, registry, default branch, default log level, or ownership labels. These values should not be exposed for arbitrary user modification.

A versioned template must record the version used in non-sensitive metadata inside the generated repository, such as `template.lock.yaml`. This supports troubleshooting and upgrade recommendations without accidentally leaking secret parameters.

~~~yaml
# template.lock.yaml - inside the generated repository
template:
  id: node-http-service
  version: 1.2.0
  source: internal-developer-platform
~~~

## 6. Rendering Source Code and Initial Configuration

The generator must apply **controlled** substitution rules that understand data types and file paths. Never run unconditional global search-and-replace across all files: a service name appearing in URLs, package names, Kubernetes labels, and display names may require different rules.

Given the input:

~~~json
{
  "templateId": "node-http-service",
  "templateVersion": "1.2.0",
  "serviceName": "orders-api",
  "ownerTeam": "team-checkout",
  "dataClassification": "internal",
  "visibility": "private"
}
~~~

Values can be derived as follows:

| Value | Result | Where Used |
| --- | --- | --- |
| `serviceName` | `orders-api` | Repository name, application label, component name |
| `ownerTeam` | `team-checkout` | Catalog owner and repository permissions |
| `packageName` | `@internal/orders-api` | Package name per organizational convention |
| `containerName` | `orders-api` | Container name and deployment metadata |
| `namespace` | Determined by policy/infrastructure provisioning | Never inferred solely from the team name |

**Use a single source of truth for the same value**, avoiding situations where users enter the application name in three places and cause drift across catalog, CI, and deployment.

### Example Generated Catalog File

If the platform uses a Backstage-compatible catalog, `catalog-info.yaml` may look like:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: orders-api
  description: HTTP API for order workflows
  annotations:
    github.com/project-slug: example-org/orders-api
spec:
  type: service
  lifecycle: experimental
  owner: group:default/team-checkout
~~~

`example-org` is an illustrative organization name. In a real system, the repository slug and owner entity must come from provisioning outputs and the identity/catalog system; never auto-create a non-existent owner. If the catalog uses a different standard, map the same semantic fields instead of copying this schema verbatim.

### Example Generated Platform CI

For GitHub Actions, a minimal workflow can run install, test, and build on pull requests:

~~~yaml
name: ci
on:
  pull_request:
  push:
    branches: [main]
permissions:
  contents: read
jobs:
  verify:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-node@v4
        with:
          node-version-file: .nvmrc
          cache: npm
      - run: npm ci
      - run: npm test
      - run: npm run build
~~~

This is a structural example; replace Action versions with **organization-approved commit SHAs** in production use. The template must also generate a valid `package-lock.json`, configure `.nvmrc` to a supported runtime version, and ensure `test` and `build` scripts exist. Real-world pipelines should add linting, dependency scanning, secret scanning, SBOM generation, artifact policies, and least-privilege release permissions per organizational standards.

For deployment, the template should only generate platform-recognized manifests/deployment configurations. For instance, Kubernetes configuration requires appropriate readiness/liveness probes, resource requests/limits, security context, and owner labels. Deployment pipelines pull images by immutable digest; credentials for pushing or deploying must be obtained via workload identity/OIDC or a secret manager at runtime.

### README as the Starting Point

The generated README should answer:

1. What does this service do, and who owns it?
2. What are the prerequisites to run locally, and what are the install/test/start commands?
3. Which configuration values must be set via environment variables, and how do you request secrets in dev?
4. When does CI run, where are results viewed, and how is dev deployed?
5. Where are dashboards, logs, traces, runbooks, and support channels?
6. Where is catalog metadata updated, and what is the template change policy?

Avoid putting fake links or unexplained `TODO` markers in the README. If a resource has not yet been provisioned, display its status as **not yet created** and point to the right next step.

## 7. Orchestrating Self-Service Execution and Error Handling

When a user clicks "Create service," a **scaffolding workflow** triggers multiple external side effects. Each step must persist its state, outputs, and audit information so recovery is possible on failure.

| Step | Pre-execution Check | Success Condition |
| --- | --- | --- |
| 1. Authorization | Requester belongs to or is delegated by the owner team | Permissions verified |
| 2. Validation | Schema, policy, name uniqueness, quota, template version | Request valid |
| 3. Render | Trusted template source, normalized variables | File tree has no unresolved variables |
| 4. Create repo | Organization scope, permissions, name uniqueness | Repo exists with initial code |
| 5. Configure repo/CI | Branch policy, CI identity, allowlisted webhooks | Branch protection and pipeline valid |
| 6. Register catalog | Metadata has valid owner/type/repo URL | Entity is queryable |
| 7. Handoff | Required steps succeeded | User receives accurate links and status |

Example API response when the task completes:

~~~json
{
  "requestId": "req-2026-00124",
  "status": "READY",
  "templateId": "node-http-service",
  "templateVersion": "1.2.0",
  "repositoryUrl": "https://github.com/example-org/orders-api",
  "catalogRef": "component:default/orders-api",
  "pipelineUrl": "https://github.com/example-org/orders-api/actions"
}
~~~

The URLs are illustrative. A real system must read actual outputs from repository creation and catalog registration steps rather than constructing URLs and assuming success.

**Idempotency** is critical. If a user reloads, double-clicks create, or the backend retries after a timeout, the platform must not create two repositories. The API can accept an `idempotencyKey`, lock requests by user + template + service name, persist completed steps, and return the previous result on retry of the same request. If the name already belongs to a different request, return an understandable conflict error.

For partial failures—such as when the repo was created but catalog registration failed—the status should be `PARTIAL_FAILURE` along with the repo URL and remediation action. Retrying just the catalog step can be supported. Do not automatically delete a repository containing user data just for a "clean rollback"; any compensating action must verify newly created resources, ownership, and impact. Logs and audit records should store the request ID, template version, actions, and error codes while redacting or omitting sensitive values.

## 8. Guardrails and Security from Repository Creation

Templates generate many services, so a small mistake can propagate across dozens of repositories. Designing policies at creation time reduces risk and future support load.

**Identity and permissions:** users authenticate via SSO; the owning team is verified against an authoritative source. Generator tokens have minimal scope, short lifetimes, and are never stored in the repository. Repositories default to private or follow data classification policy, requiring organizational approval before switching to public.

**Supply chain:** tool versions and dependencies must use pinning/locking mechanisms. CI checks code, dependencies, secrets, and artifacts; builds emit provenance metadata or SBOMs when required by the organization. Templates only pull source from approved registries and never let arbitrary user input alter template paths or inject shell commands.

**Application and workload:** generated code includes health/readiness endpoints, sensible timeouts, graceful shutdown, resource limits, and logging configurations that avoid accidentally recording PII or tokens. Production configurations must not automatically expose services to the internet or request cluster-wide privileges.

**Governance:** services must carry owner, lifecycle metadata, cost labels, and incident paths; infrastructure creation enforces quotas and auditing. Audit records should capture `who/what/when/templateVersion/result` and correlation IDs without storing credentials.

Some checks should run **before rendering**, **before resource creation**, and **inside the new repo's CI**. Input validation blocks invalid requests; runtime policies protect resources; CI detects drift as code changes.

## 9. Testing Templates Like a Product

Checking that "the generator ran without errors" is not enough. Tests must prove that **the generated output is genuinely usable**.

| Test Layer | Example Assertions |
| --- | --- |
| Schema/unit | Valid names accepted; duplicate names, invalid owners, malicious paths rejected |
| Render/golden | Standard input renders expected files with no unresolved placeholders or leaked secrets |
| Build/test | Generated repository can install dependencies, lint, test, and build cleanly |
| Runtime smoke | Application starts locally; health endpoint responds properly |
| Security/policy | Private repo, branch protection, CI permissions, secret and dependency scans meet standards |
| Integration | Repo, catalog, pipeline, and output links all refer to the same service |
| Failure/retry | Timeouts, duplicate names, external API failures, and retries do not duplicate resources |

Use **golden tests** to compare structure, stable content, and rendered outputs against fixture inputs. Avoid hard-coding time-varying fields such as request IDs or timestamps. For end-to-end tests that create real repos/infrastructure, use a dedicated sandbox organization with quotas and controlled cleanup.

A useful test scenario:

~~~text
Given: template node-http-service@1.2.0
And:   serviceName = orders-api, ownerTeam = team-checkout
When:  project creation request succeeds
Then:  repo orders-api has package.json, source, tests, Dockerfile
And:   repo test/build passes
And:   catalog component:default/orders-api has owner team-checkout
And:   CI is enabled with least-privilege permissions
And:   API returns accurate repositoryUrl and catalogRef
~~~

Failure testing is equally mandatory: creating the same name twice, unauthorized owner in request, network loss after repo creation, missing template file, dangerous input strings, and exhausted quotas. These directly determine whether the self-service experience is trustworthy.

## 10. Versioning, Upgrades, and Avoiding Drift

A template is an **internal product with a lifecycle**, not a set of files written once and forgotten.

- **Meaningful versioning:** backward-compatible small changes bump minor/patch; incompatible structure or input/output contract changes require marking a breaking change and providing migration guidance.
- **Approvals:** template changes go through pull requests, platform team review, and relevant technology standard owners; run the render/build/policy test suite before release.
- **Template catalog:** document target users, owner, supported versions, changelog, example outputs, and `active`, `deprecated`, or `retired` status.
- **Upgrade path for generated repos:** new templates do not automatically patch existing repos. Send PRs updating CI/shared modules, use dependency update bots, or provide controlled migration guides.
- **Deprecation/retirement:** announce deadlines, replacement templates, and handling for older repositories; do not delete a referenced template while users still depend on it.

Recognize two forms of drift: **template drift** (templates sharing logic but diverging in configuration versions) and **instance drift** (generated repos diverging from the template). Reduce drift using reusable workflows/modules, periodic compliance checks, and upgrade PRs. Do not forcibly overwrite product team application code just to match a newer skeleton.

## 11. Measuring Developer Experience

An IDP should evaluate templates by developer outcomes, not merely the count of repositories created.

| Metric | How to Measure | What to Interpret |
| --- | --- | --- |
| Creation success rate | `READY` requests / valid requests | Segmented by template version and failure cause |
| Time to repository | Valid request to accessible repo | Workflow latency, external API delays |
| Time to first green build | Repo creation to first passing CI run | Usability of skeleton and dependencies |
| Time to first dev deployment | Request to running dev instance | Quality of golden path wiring and infra provisioning |
| Manual fix rate | Repos needing skeleton fixes before first build | Template technical debt |
| Adoption and retention | Teams reusing the template; repeat usage after first attempt | Fit with real needs |
| Tickets/support | Tickets per 100 creations and common topics | Friction points in the journey |

Record telemetry by template/version and step status while protecting user data and internal details. Pair metrics with brief interviews after first use: did they find the right template, understand the options, get running quickly, or have to fix too much? For example, if "repo creation success is 99%" but "first green build" is low, the problem lies in skeleton/CI quality rather than the repo creation API.

## 12. Complete Design Example: From Request to `orders-api` Service

**Context:** the Checkout team wants a new HTTP API running on the standard container platform, with a private repository and a service catalog entry.

**Input decisions:** the creator picks `node-http-service@1.2.0`, enters `orders-api`, owner `team-checkout`, and data classification `internal`. The platform verifies team permissions, name uniqueness, and quota. The user does not have to choose a registry, namespace, or workflow layout; those values are determined by policy.

**Generated outputs:** the repository contains an HTTP app with a health endpoint, tests, Dockerfile, CI, dev config, README, and `catalog-info.yaml`; the pipeline has least-privilege permissions; the catalog entity shows the right owner; the portal returns links to all three objects. If dev environment provisioning is a separate step, the portal clearly shows a "Provision dev environment" button and its current state.

**Handoff verification:** the user clones the repo, follows the README, installs dependencies, runs tests, and starts the app cleanly; opening their first pull request triggers CI; operations teams query the service catalog to find the owner, repo, and dashboard. If any mandatory step fails, the workflow reports a specific error and supports retry without creating duplicate services.

### Pre-Release Template Acceptance Checklist

- [ ] Target audience and template limits are accurately described; parameters have server-side validation.
- [ ] Rendering produces a clean file tree with no leftover placeholders, secrets, or unexplained fake references.
- [ ] New repos have valid owners, branch protection, access permissions, and catalog metadata.
- [ ] Local startup instructions, lint/test/build, and dev deployment path are verified.
- [ ] CI/CD enforces least privilege, pinned dependencies, and required security policies.
- [ ] Partial failures, retries, idempotency, and support paths are designed and tested.
- [ ] Template has a version, changelog, owner, test suite, and upgrade plan for existing repos.
- [ ] Measurement is defined for time-to-first-green-build, creation success, and manual fix rate.

A **good project template** gets developers to an organization-compliant, runnable repository with as few administrative decisions as possible. In an IDP, template quality is proven by successful self-service, consistent policy enforcement, and the time from idea to first running service.
