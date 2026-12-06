# Generating Pipelines, Documentation, Catalog Metadata, and Default Observability

## 1. Purpose of a Project Skeleton in an Internal Developer Platform

When a developer clicks **Create service** in an Internal Developer Platform (IDP), simply creating a new repository is not enough to call it a complete self-service experience. The service must know **where it is tested and released**, **how to run and troubleshoot**, **who owns it**, and **how to observe its state in operation**.

Four critical output groups from a project template are:

1. **Pipelines:** automating verification, building, releasing, and deploying along the golden path.
2. **Documentation:** guides for startup, configuration, usage, changes, and incident response.
3. **Service catalog:** declaring the service's identity, owner, lifecycle, and links.
4. **Default observability:** configuring collection of logs, metrics, and traces along with access to dashboards and alerts.

These four groups must stay aligned. If the repo is named `orders-api` while CI builds an image called `order-service`, the catalog lists a non-existent owner, and the dashboard queries `checkout-api`, developers must perform manual fixes even though the template appeared to "succeed."

This lesson focuses on **designing and generating those outputs as a unified contract**, connecting them to the service catalog, self-service API, guardrails, and platform operations. Examples throughout use the `orders-api` HTTP service owned by `team-checkout`. System names, Git organizations, and addresses below are illustrative only.

### Learning Outcomes

After this lesson, you will be able to explain or implement:

- Designing a required artifact checklist for a given template type.
- Generating least-privilege CI pipelines using dependency lockfiles and isolating privileged steps.
- Generating READMEs, operational guides, and contact docs that are immediately valuable upon repo creation.
- Generating valid catalog metadata, binding the right owner, and registering entities reliably.
- Generating telemetry configurations with a unified service identity, preventing data leaks and controlling cardinality.
- Testing template outputs and handling partial failures in project creation workflows.

## 2. Treating Generated Files as an Output Contract

For each template type, the platform team should publish an **output contract**: which files are mandatory, which are conditional, which systems consume them, and what the acceptance criteria are. This lets the portal accurately describe what users receive when their request completes.

| Category | Typical Outputs | Consuming Systems | Acceptance Criteria |
| --- | --- | --- | --- |
| CI | `.github/workflows/ci.yml`, lockfile, test/build scripts | Git hosting + CI runner | Valid workflow and green build from the fresh repo |
| CD | Manifests/deploy config, release workflow, or GitOps refs | CD controller/registry | Never deploys with privileges outside policy |
| Documentation | `README.md`, `docs/operations.md`, `docs/configuration.md` | Developers, on-call, portal | Actionable instructions, no fake links |
| Catalog | `catalog-info.yaml` or equivalent metadata | Service catalog | Queryable entity, valid owner |
| Observability | OTel/SDK config, log format, dashboard/alert links | Collector, metrics/log/tracing backends | Consistent service identity, sensitive data protected |
| Provenance trail | `template.lock.yaml` or version metadata | IDP, upgrade tooling | Identifies which template and version were used |

Not every template needs the same file set. A library may not need deployment manifests or production alerts; a background worker needs guidance on retries, queue depth, and dead-letter queues; a frontend must distinguish browser telemetry from server telemetry. **Scope must fit the workload kind** instead of copying a single directory tree into every project.

### Example Generated Repository

~~~text
orders-api/
├── .github/
│   ├── workflows/
│   │   └── ci.yml
│   └── CODEOWNERS
├── src/
│   ├── app.ts
│   └── telemetry.ts
├── test/
│   └── health.test.ts
├── docs/
│   ├── architecture.md
│   ├── configuration.md
│   └── operations.md
├── deploy/
│   ├── base/
│   └── overlays/dev/
├── observability/
│   └── dashboard.json
├── catalog-info.yaml
├── template.lock.yaml
├── README.md
├── .env.example
├── .gitignore
├── .nvmrc
├── package.json
├── package-lock.json
└── Dockerfile
~~~

`observability/dashboard.json` only makes sense when the organization supports dashboard-as-code and has a mechanism to ingest/sync that file. If dashboards are provisioned via a platform API, the template can generate **metadata/access links** instead of a JSON file. Avoid generating decorative files that no component uses.

## 3. Artifact Generation Flow: From Input to Operational Product

The template receives a validated parameter set. The exact same normalized identifiers must flow into rendering, repository creation, catalog registration, and provisioning, rather than having each step re-assemble names independently.

| Source Attribute | Example | Usage |
| --- | --- | --- |
| `serviceName` | `orders-api` | Repository, artifact, `service.name`, component name |
| `displayName` | `Orders API` | README and catalog titles |
| `ownerTeam` | `group:default/team-checkout` | Catalog ownership, repo policies, support |
| `templateVersion` | `2.1.0` | Auditing, output testing, upgrade guidance |
| `dataClassification` | `internal` | Repo visibility, logging, access, telemetry |
| `deploymentTarget` | `kubernetes` | Manifests/CD, deployment docs, dashboard paths |
| `repositoryUrl` | Real URL after creation | README/catalog links, workflow results |
| `catalogRef` | Real ref after registration | Self-service output, portal backlinks |

Values like `repositoryUrl` are only known for certain **after repository creation**. If files need the URL, perform a second render pass or update them with real outputs in a controlled step. Never publish guessed URLs as if they already exist.

~~~mermaid
flowchart TD
    A[Portal / Self-service API] --> B[Validate parameters & permissions]
    B --> C[Resolve unified identifiers]
    C --> D[Render skeleton and artifacts]
    D --> E[Verify files & syntax]
    E --> F[Create repository and policies]
    F --> G[Configure pipeline / CD]
    G --> H[Register service catalog]
    H --> I[Wire observability & links]
    I --> J[Evaluate READY criteria]
    J --> K[Return URLs, owner, and guide]
~~~

Clearly separate **rendering** from **provisioning**. Rendering creates files from an approved template; provisioning interacts with Git hosting, CI, catalog, registries, and infrastructure. Each step maintains its own state and outputs. If catalog registration fails after the repo already exists, the system must know which step to retry rather than deleting or recreating another repository blindly.

## 4. Generating CI Pipelines: Start with Verifiable Behavior

The template pipeline must prove that the new repository is a **developable starting point**. A baseline check suite typically includes locked dependency installation, lint/format checks, unit tests, build, and basic policy risk scans.

**Reference flow for an HTTP service:**

| Stage | Purpose | Passing Condition |
| --- | --- | --- |
| Checkout | Fetch exact revision under test | Runner has read-only source access |
| Dependency install | Reproducibly install dependencies from lockfile | No unintended dependency drift |
| Static checks | Lint, typecheck, config validation | Zero standards violations |
| Tests | Unit and CI-appropriate integration tests | Green tests, viewable results |
| Build | Produce artifact or image from checked revision | Artifact built successfully |
| Security checks | Dependency, secret, IaC/container scans per standard | No findings above blocking threshold |
| Publication | Push valid artifacts to registry | Runs only in authorized contexts |
| Deployment | Deploy to target environment per policy | Deployment evidence, rollback/health checks |

**Never grant publish/deploy permissions to untrusted pull requests.** Credentialed steps should reside in separate pipelines/jobs and run only after appropriate checks, approvals, or environment protections.

### Example Minimal GitHub Actions CI

The snippet below illustrates the workflow structure when a Node.js template generates matching `lint`, `test`, and `build` scripts, `.nvmrc`, and `package-lock.json`:

~~~yaml
name: Verify service
on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

concurrency:
  group: verify-${{ github.workflow }}-${{ github.ref }}
  cancel-in-progress: true

jobs:
  verify:
    runs-on: ubuntu-latest
    timeout-minutes: 15
    steps:
      - name: Checkout
        uses: actions/checkout@v4
      - name: Setup Node
        uses: actions/setup-node@v4
        with:
          node-version-file: .nvmrc
          cache: npm
      - name: Install dependencies
        run: npm ci
      - name: Lint
        run: npm run lint
      - name: Test
        run: npm test
      - name: Build
        run: npm run build
~~~

Here `@v4` merely illustrates how actions are referenced. In real deployments, organizations should **pin actions by approved commit SHA** with an SHA update process, alongside runner, action permission, network, and dependency policies. Generated outputs must be tested on that exact template version rather than assuming every Node project shares identical scripts.

The sample workflow intentionally **contains no secrets or registry write permissions**. A release pipeline can call a shared CI component, run only on merges/tags per policy, verify provenance, and authenticate to registries via short-lived workload identity/OIDC. Reference images by **immutable digest** at deployment rather than treating the `latest` tag as build proof.

### Key Pipeline Design Decisions

- **Branch protection:** require mandatory verification jobs to pass before merge; template users must not bypass policy by renaming or deleting job names.
- **Least privilege:** `permissions: contents: read` is the default for read-only CI; grant write permissions or `id-token: write` only to jobs that genuinely need them in protected contexts.
- **Trusted/untrusted isolation:** code from forks or pull requests must not gain arbitrary access to secrets, tokens, privileged runners, or release steps.
- **Dependency lock:** the lockfile is generated alongside the skeleton; `npm ci` must succeed without silently rewriting package versions.
- **Caching:** cache keys derive from the lockfile and appropriate context; caching improves speed but must never be treated as an authoritative source for release artifacts.
- **Artifacts:** record commit SHA, template version, scan results, digest, and release environment; retention policies match data classification.
- **Failure handling:** timeouts, bounded retries, searchable logs, and clear failure reasons; never auto-retry non-idempotent resource-creation commands.

### When to Use Shared Workflows?

If multiple templates run Node.js checks, security scans, and SBOM generation, place stable logic in a **versioned reusable workflow/component** maintained by the platform team. Templates only need to generate the call, parameters, and appropriate policy hooks. This avoids fixing the same bug across hundreds of repositories.

However, reusable workflow versions must be pinned or have controlled rollouts. If every repo tracks the `main` branch of a shared workflow, a single change can break pipelines across the fleet simultaneously. Compatibility tests, change notices, and rollback mechanisms are essential.

## 5. Generating Documentation: From Empty Repo to First Run

The generated README is the **service's primary interface**. Users should be able to clone, install, run tests, start locally, and find support without reading template source code. Documentation is not just for code authors; incident responders and dependent teams also need to know who owns the service.

### Minimal Documentation Set

| File | Questions It Must Answer | Maintainer |
| --- | --- | --- |
| `README.md` | What is this, how to run/test, where are CI/catalog links? | Service owning team |
| `docs/configuration.md` | Which configs are required, defaults, where to get secrets? | App team + platform |
| `docs/operations.md` | Where are health checks, dashboards, logs, deploy/rollback, escalation? | On-call / service owner |
| `docs/architecture.md` | What are the service boundaries, dependencies, and main data flows? | Service owning team |
| `CODEOWNERS` | Who reviews changes to sensitive paths? | Authorized groups on Git host |

Do not auto-generate a "complete architecture" for an application that does not exist yet. For architecture docs, create clear sections for the app team to fill in, distinguishing facts known from the template from pending design decisions.

### Example Rendered README

~~~markdown
# Orders API

HTTP API for order workflows.

- Owner: group:default/team-checkout
- Catalog: link updated upon successful registration
- CI: link updated upon successful pipeline creation

## Local Development

1. Install the Node.js version specified in .nvmrc.
2. Run npm ci.
3. Copy .env.example to .env and adjust non-sensitive parameters.
4. Run npm test followed by npm run dev.
5. Check GET /healthz.

## Configuration

See docs/configuration.md. Never commit secrets or .env.

## Operations

See docs/operations.md for dashboards, logs, traces, and troubleshooting guides.
~~~

This is an **illustrative example prior to link updates**. When handing off a `READY` state, contract-required fields must hold real links or clearly show "not yet provisioned"—avoid leaving example URLs or `TODO` strings that look like working links. Commands and endpoints in the README must exist in the generated repo and be covered by automated tests.

### Considerations for Generating Dynamic Documentation

**Links:** external links to repositories, CI, catalog, dashboards, and runbooks should use URLs returned by real systems; if not provisioned yet, show status and next steps.

**Owning team:** owner names must come from valid group directories; never invent email addresses or chat channels. When on-call schedules are unknown, link to the organization's managed on-call lookup directory.

**Secrets:** `.env.example` contains variable names and **non-sensitive** sample values. Docs should only describe how to request/manage secrets via the platform; never paste real tokens into READMEs, YAML, or log examples.

**Destructive operations:** database resets, namespace deletions, or major rollbacks must explain preconditions and permissions—never list them as default steps in "Quick start."

**Freshness:** runtime versions, dashboard paths, and deployment commands need PR updates when the golden path changes, with clear ownership for verifying links and content.

### What Should the Initial Runbook Include?

A useful `docs/operations.md` can cover: health/readiness endpoints, metric/log/trace sources, primary dashboards, alert severity definitions, how to verify a new deployment, approved rollback procedures, critical dependencies, and escalation paths. Sections not yet configured must be clearly marked **not configured**; never fabricate SLOs or on-call rotations.

## 6. Generating and Registering Service Catalog Metadata

The service catalog provides an internal map: which services exist, who owns them, which system they belong to, what APIs/resources they use, and where to find code, docs, and dashboards. Templates ensure every service starts with quality baseline metadata.

### Initial Entity and Metadata

If the platform uses a Backstage-compatible catalog, the template can generate the following file (rendered for `orders-api`):

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: orders-api
  title: Orders API
  description: HTTP API for order workflows
  annotations:
    github.com/project-slug: example-org/orders-api
spec:
  type: service
  lifecycle: experimental
  owner: group:default/team-checkout
~~~

This is a **Backstage Component** example, not a universal schema for all service catalogs. `example-org` is an illustrative Git organization; in real execution, `github.com/project-slug` must come from the created repository. The `group:default/team-checkout` entity must actually exist and have its ownership verified by the platform.

| Field | Meaning | Validation Requirement |
| --- | --- | --- |
| `metadata.name` | Component lookup ID | Valid, unique within kind/namespace |
| `metadata.title` | Human-readable title | Can differ from slug without changing ID |
| `metadata.description` | Purpose | Not left as a vague default after handoff |
| `spec.type` | Component kind | Supported catalog type |
| `spec.lifecycle` | Operational stage | Realistic value: experimental, production, deprecated, etc. |
| `spec.owner` | Responsible team | Valid, authorized group reference |
| `annotations` | Integration links | Matches enabled plugin/integration format |

References like `system`, `dependsOn`, `providesApis`, and `consumesApis` can be generated **only when verified source data exists**. Never add non-existent dependencies or APIs just to make the file look complete.

### Two Responsibility Layers: File and Registration Action

Generating `catalog-info.yaml` does not mean the service has appeared in the portal. There must be a step to register the location/entity via catalog mechanisms—or an automated ingestion process per organizational convention—followed by verification that the entity was processed successfully.

~~~mermaid
sequenceDiagram
    participant P as IDP Scaffolder
    participant G as Git Provider
    participant C as Service Catalog
    P->>G: Create repository and write catalog-info.yaml
    G-->>P: Real repository URL
    P->>C: Register location/entity
    C-->>P: Catalog reference or error
    P->>C: Read back entity and verify owner
    C-->>P: Entity available
~~~

Registration failing after repo creation is a **partial failure**: the repo still exists, so the workflow must persist outputs and permit controlled retries of catalog registration. Never re-submit repo creation just because an entity could not be found in the catalog.

### Links to Include in the Catalog

Add links only when real objects exist and policy permits: source repo, CI, documentation, runbooks, dashboards/logs/traces, support channels, or API endpoints. Systems may rely on annotations, links, or custom plugins; the template must follow the deployed platform's schema.

Catalog metadata should live alongside source code so owning teams can update it via pull requests; centrally governed fields such as resource permissions or sensitivity labels must remain controlled by authoritative sources.

## 7. Generating Default Observability Configuration

**Observability** answers: is the service healthy, where is it slow, when did errors start, and which requests are failing? Templates should provide out-of-the-box observability from the very first run without incurring excessive data costs or logging sensitive information.

Three foundational signal sources:

| Signal | Question | Recommended Defaults |
| --- | --- | --- |
| Metrics | What are the error rate, latency, traffic, and saturation? | Request count, duration histogram, error count; relevant runtime/resource metrics |
| Logs | What happened at a specific point in time? | Structured logs with level, timestamp, service, and trace correlation |
| Traces | Which components did a request traverse? | Inbound/outbound spans and cross-service trace context propagation |

Operational visibility works best when all three signals share the same **service identity, environment, and version**.

### Telemetry Identity Conventions

In the OpenTelemetry ecosystem, templates can standardize resource attributes and exporter settings. Example `.env.example` for local development:

~~~dotenv
# Used for local development; collector endpoint is illustrative.
OTEL_SERVICE_NAME=orders-api
OTEL_RESOURCE_ATTRIBUTES=deployment.environment.name=local,service.version=dev
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4318
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.10
~~~

These variables only configure the SDK/agent **if the application actually integrates OpenTelemetry**. The generator must wire up supported instrumentation or attach a supported agent; setting environment variables alone does not emit metrics, spans, or logs. Local collector addresses must be swapped for policy-defined endpoints in dev/staging/production with appropriate network/TLS/authentication settings.

In real deployments, service identity typically includes:

- `service.name`: stable canonical name (`orders-api`).
- `service.version`: running version or revision; should tie back to the artifact/deployment.
- `deployment.environment.name`: `dev`, `staging`, `production`, or organizational convention.
- Organization-defined ownership/team attributes: use documented keys and taxonomies rather than inventing ad-hoc labels across templates.

Distinguish **OpenTelemetry standard attributes** from internal custom labels. A sample YAML using an organization's internal DSL does not automatically constitute a valid OTel Collector configuration.

### Instrumentation and Correlation

For HTTP services, templates should include instrumentation for inbound requests, HTTP/database clients where applicable, and trace context propagation via the platform's chosen standard (such as W3C Trace Context). Structured logs should include `trace_id` and `span_id` when a request executes within a trace so engineers can pivot from log errors to traces.

Example **scrubbed** log entry:

~~~json
{
  "timestamp": "2026-12-01T09:00:00Z",
  "level": "error",
  "service": "orders-api",
  "environment": "dev",
  "route": "POST /orders",
  "status_code": 503,
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "message": "Upstream request failed"
}
~~~

`trace_id` is an example value. Never log authorization headers, access tokens, passwords, or request bodies containing personal or payment data in logs or spans. If recording business identifiers is mandatory for investigation, evaluate sensitivity, retention, and approved masking/hashing techniques.

### Resolution, Cardinality, and Cost Control

- **Route templates:** label `/orders/{id}` (or standard framework route patterns) instead of raw URLs containing random order IDs.
- **Avoid unbounded labels:** never attach user IDs, session IDs, emails, or request IDs as metric labels due to high cardinality.
- **Sampling:** trace sampling rates can vary by environment and need; preserve parent/child correlation and account for critical flows before lowering sampling.
- **Retention:** logs, metrics, and traces carry different retention periods based on data type, cost, and compliance requirements.
- **PII and secrets:** scrub at the application and collector if available, but prioritize **never emitting** sensitive data in the first place.

Metrics should keep **small, bounded label dimensions**. A latency metric typically needs environment, service, method, route template, and status group; it rarely needs every concrete URL.

### Default Dashboards and Alerts

An initial dashboard for an HTTP service can display:

| Chart Group | Suggested Metrics | Purpose |
| --- | --- | --- |
| Traffic | Requests/second by route template | Understand load |
| Errors | 5xx rate and 5xx percentage | Detect service-side failures |
| Latency | p50/p95/p99 duration (proper histograms) | Identify slowdowns |
| Saturation | CPU, memory, connection pool, queue depth if applicable | Assess resource headroom |
| Releases | Version/revision and deployment markers | Correlate changes with incidents |
| Dependencies | Downstream errors and timeouts | Isolate root causes |

Do not auto-generate numeric SLOs or paging production alerts that the owning team has not accepted. For experimental services, templates can provision a ready dashboard and basic non-paging alerts; production alerts must be designed around required reliability, on-call rotations, and noise budgets. Once a service reaches production, uptime/latency/error-budget targets should be approved before configuring burn-rate alerts where appropriate.

Dashboards can be created via IaC/dashboard-as-code or APIs. Links in the catalog/README must point to actually provisioned dashboards, and dashboard viewing permissions should match the owning team.

## 8. Tying All Four Artifact Groups Into One Initialization Pipeline

A robust workflow must verify relationships between files and systems after rendering. Do not treat the job as done simply because files exist on disk.

**Recommended steps:**

1. Validate inputs and authorization. Resolve repo name, component, telemetry identity, and owner from authoritative sources.
2. Select the approved template version. Render skeleton, CI, docs, catalog metadata, and observability config using an immutable `renderContext`.
3. Verify files: no missing placeholders, valid schemas/YAML, CI calls real scripts, no secrets present.
4. Create repository and enforce policies (visibility, branch protection, team permissions).
5. Connect CI/CD, registry, environments, or GitOps per allowed choices.
6. Register catalog; read back entity; record catalog ref.
7. Provision or locate dashboard/collector integration and verify configured identity.
8. Populate real links in README/catalog or clearly flag incomplete steps; aggregate outputs for the portal.

### Distinguishing Completion Levels

| Status | Actual Condition |
| --- | --- |
| `VALIDATED` | Inputs, permissions, and policies are valid |
| `RENDERED` | File tree generated and static checks passed |
| `REPOSITORY_CREATED` | Repository exists with code and baseline policies applied |
| `PIPELINE_CONFIGURED` | CI recognized and configured properly, not necessarily green yet |
| `CATALOG_REGISTERED` | Entity exists validly in the catalog |
| `OBSERVABILITY_CONFIGURED` | Integrations/configs provisioned per contract, traffic not yet confirmed |
| `READY` | All mandatory handoff conditions of the template met |
| `PARTIAL_FAILURE` | Some resources created, but one or more mandatory steps failed |

A template may define **`READY` only once the first green build passes**, or define `READY` as baseline infrastructure configured while tracking "first green build" separately. Either choice works if the contract states it clearly, the API returns accurate status, and results are not overstated.

### Handoff Response via Self-Service API

~~~json
{
  "operationId": "op-8127",
  "status": "READY",
  "templateId": "node-http-service",
  "templateVersion": "2.1.0",
  "serviceName": "orders-api",
  "repositoryUrl": "https://github.com/example-org/orders-api",
  "catalogRef": "component:default/orders-api",
  "pipelineUrl": "https://github.com/example-org/orders-api/actions"
}
~~~

URLs are illustrative. In production, read URLs and refs from provider APIs and catalog tools. If a dashboard has not been created and is not part of the mandatory contract, never fabricate a `dashboardUrl`; return `observabilityStatus` with required next actions instead.

## 9. Built-In Security and Operability

Initialization artifacts are replicated across many repositories, so insecure configurations can spread widely. Golden paths require guardrails aligned with each consumption point.

| Control Point | Recommended Default |
| --- | --- |
| CI permissions | Read-only for verification; grant write/OIDC only in protected release jobs |
| CI dependencies | Lockfile + approved pinned actions/versions, provenance verification |
| Repository | Visibility matching data classification, branch protection, valid CODEOWNERS |
| Secrets | Runtime identity/secret manager; never render tokens into YAML, docs, or Git |
| Catalog | Verified owner, no impersonation or dangling entity references |
| Telemetry | Scrub sensitive data, bound labels, enforce access controls and retention |
| Deployment | Resource limits, immutable images, health probes, environment policies |
| Audit | Log request ID, template version, actions/outputs; never log credentials |

CI and the catalog are separate "enforcement points": a nice branch policy file does not prove the Git host enabled branch protection; valid catalog YAML does not mean the entity is registered. Verify both **generated artifacts** and **actual state in target systems**.

An easily overlooked bug is **template injection**: parameters like `description` can contain special characters that break YAML/Markdown if rendered via raw string substitution. Use serializers or context-aware escaping, validate paths, bound inputs, and never pass arbitrary free-form inputs into shell commands. Treat metadata read from external systems as untrusted until validated.

## 10. Testing Output Quality

Testing only that the generator "writes files successfully" is insufficient. Tests must run against the **generated repository** to ensure developers can use it immediately.

### Test Matrix

| Layer | What to Check | Example Failure |
| --- | --- | --- |
| Template schema | Inputs typed properly, missing fields clearly reported | Invalid `ownerTeam` leaks into catalog |
| Render snapshot | Required files exist, no leftover placeholders | CI references unrendered `app_name` |
| YAML / workflow lint | CI, catalog, and manifests are valid | YAML parsing fails |
| Generated repo build/test | Install, lint, test, build pass | `npm run build` script missing |
| Doc validation | README commands execute, required links valid | `GET /healthz` does not exist |
| Catalog integration | Valid entity, owner/ref/URL match | Catalog cannot resolve `owner` |
| Observability smoke | Service emits metrics/spans/logs on request | OTel variables set without instrumentation |
| Security | Secret scan, CI/repo permissions, telemetry scrubbing | Secret leaked in files or artifacts |
| Failure/retry | Catalog/collector step fails, safe retry | Duplicate repo created after timeout |

### Behavior-Driven Testing

~~~text
Given: node-http-service@2.1.0
And:   serviceName=orders-api
And:   ownerTeam=group:default/team-checkout
When:  template is rendered and executed in test environment
Then:  repository contains CI, README, docs, catalog, telemetry config
And:   scripts invoked by CI exist and pass
And:   telemetry service.name equals orders-api
And:   catalog metadata uses the real owner and created repository
And:   README documents real endpoints and commands
And:   no file contains secrets or unresolved placeholders
~~~

For integration tests that create real repos, dashboards, or namespaces, use a sandbox with quotas and dedicated cleanup. Never use production credentials to test templates, and never embed internal credentials in snapshots. If the test environment lacks a collector, a mock collector or in-memory exporter can verify telemetry emission, without claiming full validation of the production observability backend.

### Partial Failure Scenarios to Test

- Repo created, catalog service rejects registration: preserve `repositoryUrl` and return an error allowing catalog retry.
- Repo and CI succeed, dashboard provisioning times out: record accurate status and retry via `operationId` without creating duplicate dashboards.
- Workflow YAML is valid, but `npm run lint` is missing: template tests must catch this before release.
- Owner group is deleted after form submission: re-verify during catalog registration and return a clear error.
- Pipeline grants `write` permissions on untrusted PRs: policy checks must block template release.
- Service name is changed during partial failure: never silently rename already-created resources; require explicit operations/migrations.

## 11. Versioning and Upgrading After Repository Creation

A project template is a versioned internal product, while generated copies become repositories operated by application teams. A template update **does not automatically patch** existing repositories. Separate two kinds of changes:

- **Template release:** updates the skeleton, CI, docs, catalog metadata, or telemetry configs for newly created services.
- **Fleet update:** updates existing repos via reusable workflows, shared modules, automated pull requests, or reviewed migrations.

For example, when the platform changes the `service.name` convention or switches to a new OTLP exporter, updating the template alone is not enough for running repos. The platform team must know which repos were created from which template/version to build an upgrade plan.

A lightweight metadata file can be generated:

~~~yaml
# template.lock.yaml
template:
  id: node-http-service
  version: 2.1.0
  generatedBy: internal-developer-platform
~~~

This file should not contain sensitive inputs. Record additional environment details only when allowed by policy and genuinely needed operationally.

### Published Maintenance Model

| Component | Upgrade Mechanism |
| --- | --- |
| CI workflow | Versioned reusable workflow or PR updating generated file |
| Runtime/dependencies | Scheduled PRs, lockfile updates, and compatibility checks |
| Docs/runbooks | Owners keep current with app changes; platform provides updated templates |
| Catalog metadata | Owners edit via Git; platform enforces policy and syncs |
| Telemetry conventions | Versioned shared standards, per-service migration |
| Dashboards/alerts | Dashboard-as-code or platform-managed, with clear ownership |

Major changes to naming rules, CI permissions, or catalog formats require a changelog, compatibility tests, deprecation timeline, and rollback plan. Successful upgrade PR counts, remaining drifted repos, and support tickets are useful metrics for platform product health.

## 12. Practice: Handing Off an Operable `orders-api` Service

**Requirement:** a Checkout team developer creates `orders-api` using the HTTP service template as a private repository with a verification pipeline, startup docs, catalog registration, and default dev observability.

**Step 1 — Verify contract.** The generator confirms valid template version, slug, owner, data classification, and deployment target; policy resolves the repo organization, namespace, and access permissions. Never accept a free-text group name without identity/catalog verification.

**Step 2 — Render skeleton.** From the same canonical identifier, generate `package.json`, lockfile, source/health test, `ci.yml`, README/docs, `catalog-info.yaml`, instrumentation setup, and template metadata. All files agree on service name, owner, and environment.

**Step 3 — Validate file set.** Parse YAML, ensure zero unresolved placeholders or secrets, and run lint/test/build in a temporary repo. Validate dashboard manifests or telemetry configs against real platform schemas.

**Step 4 — Provision.** Create the repo and branch protection, configure the pipeline, register the catalog entity, and connect dashboards. Each step records real outputs and status. On errors, the workflow supports retries keyed by idempotency key and existing resources.

**Step 5 — Handoff.** The developer receives the repository URL, CI URL, catalog ref, README, and links to logs/metrics/traces once provisioned. They run `npm ci`, `npm test`, `npm run dev`, hit `GET /healthz`, and confirm CI passes. If the contract includes a dashboard, they open it to verify telemetry arrives after a test request.

### Pre-Release Checklist for a Project Template

- [ ] Sample pipeline targets scripts, runtime, and lockfile that actually exist in the generated repository.
- [ ] CI enforces least privilege; publish/deploy steps are protected with dedicated credential management.
- [ ] README and runbooks contain accurate commands, valid owner, and real links or explicit unprovisioned status.
- [ ] Catalog entity uses the canonical slug, valid owner, and is registered and verified.
- [ ] Telemetry configuration includes `service.name`, environment, and version; instrumentation and exporter are wired up.
- [ ] Logs/traces/metrics avoid secrets, PII, and unbounded cardinality labels.
- [ ] Dashboards/alerts have documented ownership, provisioning mechanisms, and usage criteria.
- [ ] Automated tests cover rendering, running the generated repo, policy enforcement, and partial failures.
- [ ] Template version is recorded; upgrade paths exist for CI, catalog, and telemetry in older repos.

**The hallmark of a great template** is that developers move from a service creation request to their first commit, green build, and catalog listing without hunting through docs or stitching together scattered config snippets. In an IDP, pipelines, documentation, catalog metadata, and observability are interconnected facets of one product experience: generated consistently, thoroughly tested, and backed by clear operational ownership.
