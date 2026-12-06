# Referencing Shared Components Instead of Copying Everything Into Projects

## 1. Why Shouldn't Project Templates Copy Everything?

In an **Internal Developer Platform (IDP)** built as an internal product, a developer selects a template to create a service and receives a repository, pipeline, service catalog entry, deployment configuration, and operable defaults. The goal is a **golden path** strong enough for application teams to start developing quickly while complying with organizational guardrails.

The simplest way to build a template is to gather every working file from a sample project and copy them into new projects. That works for a proof of concept, but becomes expensive across dozens or hundreds of services:

- Each repository carries its own copy of CI logic, test rules, logging modules, or deployment manifests.
- Fixing a security bug in one copy does not fix the others.
- Teams customize files differently, producing untraceable workflow variants.
- The platform team must open mass pull requests and investigate which repositories have updated.
- Service creators struggle to distinguish what they are allowed to edit from platform-owned standards.

**A better strategy is to generate minimal local content and reference versioned, centrally managed shared components.** "Referencing" can mean calling a reusable CI workflow, declaring a library dependency, consuming a Terraform module or Helm chart, integrating with a platform API, or enforcing central policies. Each mechanism has different version controls and lifecycles; they cannot all collapse into one `latest` pointer.

### A Concrete Example

Suppose an organization runs 80 Node.js services. All share a verification pipeline with install, lint, test, build, and dependency scanning. If the template copies 150 lines of CI YAML into 80 repositories, a single policy fix may require 80 PRs and 80 verification runs. If each repository invokes **a version-pinned reusable workflow**, the platform team maintains logic in one place while each service chooses when to upgrade via a pull request changing the referenced version.

However, do not bundle business logic for all 80 services into one shared library. Applying reuse principles does not mean centralizing everything: ownership boundaries and rate of change must dictate where each piece lives.

### Learning Outcomes

After this lesson, you will be able to:

1. Distinguish code/files that should be generated locally from components that should be referenced.
2. Select the right reuse mechanism for CI/CD, SDKs, infrastructure, policies, documentation, catalogs, and observability.
3. Design versioned references with clear sources of truth, ownership, and update procedures.
4. Explain how shared dependencies affect security, availability, team autonomy, and blast radius.
5. Build testing, rollout, migration, and quality measurement workflows for a shared platform component library.

## 2. Deciding Based on Ownership and Rate of Change

Before adding a file to the skeleton, ask four questions: **who owns it**, **who is allowed to change it**, **across how many projects does it change**, and **what happens when the component is unavailable**?

| Content | Usual Approach | Rationale |
| --- | --- | --- |
| Entry point, domain model, business logic | Generate local skeleton | Product team retains full autonomy for independent development |
| Service README, service-specific runbook | Generate local docs; link to standard guides | Content is tied to the service's context and owner |
| `catalog-info.yaml` with name, owner, dependencies | Generate local metadata matching standard schema | Service-specific entity data ingested by central catalog |
| Common language CI procedures | Call versioned reusable workflow | Fix in one source, roll out updates cleanly |
| Standard tracing/logging libraries | Consume published package with locked dependency | Consistent instrumentation with controlled upgrades |
| Standard deployment resource structures | Reference Terraform module or Helm chart | Enforce guardrails and avoid manifest duplication |
| Secrets, identity, quotas, resource creation rights | Call central policy/provisioning services | Requires server-side enforcement, not self-declared files |
| Standard dashboards and alerts | Reference platform-managed dashboard/alert-as-code | Avoid copying hard-to-maintain queries |
| Service-specific configs like valid ports, timeouts | Generate local values within policy bounds | Allows tuning per workload |
| Template version and provenance used at creation | Record local metadata | Supports traceability and upgrade planning |

These are **design defaults**, not immutable laws. An offline environment may need to vendor certain dependencies; a specialized service may need an approved custom pipeline. Exceptions must record the rationale, approver, and maintenance plan.

### Two Decision Axes

**First axis: central policy or local behavior?** Security policies, registry permissions, and resource registration rules require platform control. Tax calculations, order placement, or customer business logic belong to the application team.

**Second axis: can changes propagate automatically or must they be confirmed?** A portal form update can deploy centrally. A Terraform module change modifying security groups or database permissions must be reviewed via a plan before applying to existing resources.

Never equate "shared" with "new versions silently take effect in all environments." **Sharing deployment code** and **rolling out upgrades across running services** are two distinct decisions.

## 3. Five Forms of Reuse in an Internal Developer Platform

| Mechanism | Examples | When Is It Actually Applied? | Risks to Manage |
| --- | --- | --- | --- |
| **Generated snapshot** | README, HTTP skeleton, catalog metadata | Once at repository creation | Older copies do not receive changes automatically |
| **Build-time dependency** | Telemetry NPM package, Terraform module, Helm chart | At install/build/plan using chosen version | Supply chain, versioning, registry availability |
| **Referenced workflow** | GitHub reusable CI/CD workflow | Every CI run against pinned ref | Upstream changes, permissions, and secrets |
| **Runtime platform service** | Secret manager, service discovery, authorization API | At runtime when the application calls endpoints | Latency, SLOs, outages, and dependency scope |
| **Central policy/control plane** | Quota decisions, RBAC, allowed regions, admission | When creating or mutating resources | Control-plane availability, policy decisions |

For example, a template creating `orders-api` can **generate** `src/app.ts` for the Checkout team to edit, **reference** `platform-node-ci` during CI runs, **install** `@example/telemetry-node` via lockfile, **call** an API to provision a dev environment, and **comply** with backend authorization policies.

Do not use `git submodule` as a default solution for every component type. Submodules burden consumer repositories with clone/init steps, commit/ref coupling, and access permission issues; they are poorly suited where packages, modules, or APIs provide cleaner encapsulation.

### Boundaries to Publish for Developers

For each component, the portal or template docs should state: **purpose**, **owner**, **source location**, **versioning mechanism**, **upgrade instructions**, **compatibility**, **support channel**, and **allowed customization points**.

Example notice in the template catalog:

> The HTTP Service template generates application code for the owning team and invokes `node-ci`, maintained by the Platform Team. Teams may add custom test jobs; modifying publish permissions or bypassing policy scans requires organizational approval.

This gives developers autonomy over business logic without forcing them to copy or self-manage platform decisions.

## 4. Reference Architecture: Thin Templates and Shared Components

A practical model separates three layers: **templates**, **standard libraries**, and **platform services**.

~~~mermaid
flowchart TB
    A[Developer Portal] --> B[Template Registry]
    B --> C[Scaffolder]
    C --> D[Repository orders-api]
    D --> E[Reusable CI workflow]
    D --> F[Standard Packages & SDKs]
    D --> G[Terraform module / Helm chart]
    D --> H[Service catalog metadata]
    C --> I[Self-service Provisioning API]
    I --> J[Policy Engine & IAM]
    I --> K[Git/Cloud/Cluster Providers]
    E --> L[Artifact Registry]
    F --> M[Telemetry Collector]
    H --> N[Service Catalog]
~~~

Here, edges from the repository to shared components represent **contracted dependencies**. Edges from the scaffolder to the provisioning API represent **authorized resource provisioning actions**, not necessarily file references.

### Generated Repository Tree

~~~text
orders-api/
├── .github/
│   └── workflows/
│       └── ci.yml             # Calls central workflow at pinned ref
├── src/
│   └── app.ts                 # App team's own code
├── test/
│   └── health.test.ts         # Service-specific tests
├── docs/
│   └── operations.md          # Service runbook
├── deploy/
│   ├── main.tf                # References standard infra module
│   └── service-values.yaml    # Service-specific values
├── catalog-info.yaml          # Service metadata matching catalog schema
├── package.json               # Versioned SDK package
├── package-lock.json          # Locks full dependency tree
├── template.lock.yaml         # Source template lineage
└── README.md
~~~

The repository does not need to hold the source code of reusable workflows, telemetry SDKs, or full Terraform modules. However, **generating reference paths alone is not enough**: the generator must ensure the caller has access permissions, the version exists, APIs are compatible, and documentation explains extension points.

## 5. Versioning and Immutability: The Foundation of Safe Reuse

A reference can be a branch, tag, package version, commit SHA, OCI digest, or service API ID. Each offers different levels of immutability and reliability.

| Reference Type | Characteristics | Recommendation |
| --- | --- | --- |
| `main` branch of shared component | Next run may execute new code | Use only when intentionally accepting continuous updates |
| Tag like `v2` | Readable, can be moved if unprotected | Enforce tag protection; understand mutation risk |
| Full Git commit SHA | Points to one exact commit | Ideal for pinning reviewed workflows/modules |
| Exact package version + lockfile | Locks resolved dependency tree | Upgrade via PRs with registry/provenance checks |
| Container image digest | Identifies image by content | Ideal for reproducible deployments |
| Helm chart version + lock/digest if supported | Pins chart and dependencies | Control registry, chart version, and content |
| API version `/v1` | Service contract with live deployments | Manage compatibility, SLOs, and deprecation |

For instance, `node-ci@main` can cause a repo created today and a repo run tomorrow to execute different CI behavior. Conversely, pinning every ref to a fixed commit enables reproducibility but requires a **regular upgrade process** so patches are not missed.

**Rule:** pin versions and automate upgrade proposals rather than floating versions or freezing refs forever on stale code. For urgent security patches, have a mechanism to release patched versions and open mass PRs backed by tests and phased rollouts.

### Distinguishing Three Types of Versions

- **Template version:** which skeleton generated the project.
- **Component version:** which workflow, library, chart, or module the repo currently references.
- **Contract/API version:** the parameter, output, capability, or service API contract each piece must obey.

Never assume these versions stay equal. A repo created from template `2.1.0` may have upgraded its telemetry package from `1.4.2` to `1.5.0` without regenerating the project.

## 6. Reusable CI Workflows Instead of Duplicating Pipelines

CI is a prime candidate for reuse: services sharing a language stack typically run install, lint, test, build, scan, and evidence collection. The platform team maintains standard workflows; application repos pass only necessary inputs.

### Calling Workflow from the Application Repository

Suppose the organization uses GitHub Actions and `example-org/platform-workflows` hosts workflows supporting `workflow_call`. The generated `orders-api/.github/workflows/ci.yml` can look like:

~~~yaml
name: Service CI

on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  verify:
    uses: example-org/platform-workflows/.github/workflows/node-ci.yml@0123456789abcdef0123456789abcdef01234567
    with:
      node-version: "22"
      run-integration-tests: false
    permissions:
      contents: read
~~~

The commit SHA above **is a dummy value illustrating syntax** and must be replaced by a real approved commit in the central workflow repository. The called workflow declares `on.workflow_call` and suitable inputs, for example:

~~~yaml
name: Node.js CI

on:
  workflow_call:
    inputs:
      node-version:
        type: string
        required: true
      run-integration-tests:
        type: boolean
        default: false

permissions:
  contents: read

jobs:
  verify:
    runs-on: ubuntu-latest
    timeout-minutes: 15
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-node@v4
        with:
          node-version: ${{ inputs.node-version }}
          cache: npm
      - run: npm ci
      - run: npm run lint
      - run: npm test
      - run: npm run build
      - if: ${{ inputs.run-integration-tests }}
        run: npm run test:integration
~~~

The central workflow example uses `@v4` for readability; **in real usage, pin actions to reviewed commit SHAs** and pick supported runners/runtimes. `npm run test:integration` must only be invoked when the repo defines that script; the template schema and render tests must enforce this precondition.

**Benefits:** application teams see a concise CI file; the platform team maintains shared logic centrally and delivers tested updates. **Limitations:** if the workflow stops being shared with the app repo, or token permissions are insufficient, pipelines fail. Never pass all secrets via `secrets: inherit` when only one specific permission is needed; keep privileged publish workflows separate from untrusted PR verification jobs.

### Avoiding a "One-Size-Fits-All" Workflow

Workflow inputs should stay small and meaningful: supported runtime version, test command, workload type, or integration test flag. If dozens of flags cover every edge case, the shared abstraction has grown too broad. Split into `node-service-ci`, `frontend-ci`, and `library-release`, sharing smaller composite steps where helpful.

For deployment, separate the job calling a release workflow from **authorization to deploy**. Environment protections, cloud permissions, OIDC trust policies, and provider-side policies must still be enforced; a YAML branch-name check does not replace authorization.

## 7. Using Shared Packages for Telemetry, Logging, and Technical Utilities

Logging/tracing setup and platform client libraries repeat across services. Instead of copying instrumentation boilerplate into skeletons, publish an internal package owned by the platform team.

For example, `orders-api`'s `package.json` declares:

~~~json
{
  "name": "@example/orders-api",
  "private": true,
  "scripts": {
    "lint": "eslint .",
    "test": "vitest run",
    "build": "tsc -p tsconfig.json"
  },
  "dependencies": {
    "@example/telemetry-node": "1.4.2"
  }
}
~~~

An exact version in the manifest **does not lock the entire transitive dependency tree**; the template must also generate a matching `package-lock.json`, and CI must run `npm ci`. Internal registries and authentication config should be managed centrally; never commit package registry tokens inside `.npmrc` to Git.

A telemetry package can expose a stable API for configuring OpenTelemetry, trace context, correlation IDs, and default redaction rules. It should not alter application data access permissions or force every team to use one logger for every domain need. Updates can affect CPU, memory, cardinality, and log formats, requiring benchmarks, compatibility tests, and phased rollouts.

### Boundaries of a Shared Library

| Belongs in Platform Package | Belongs in the Service |
| --- | --- |
| Standardized OTel/HTTP instrumentation setup | Spans tied to service-specific business steps |
| Structured logger and default token scrubbing | Domain-meaningful log messages |
| Well-contracted retry/backoff primitives | Business-idempotency retry policies |
| HTTP client with standard timeouts/tracing | Downstream-specific error handling |
| Versioned SDK for self-service APIs | Decisions on when and which resources to request |

Avoid creating a "shared business library" just because two services look similar. Putting business logic into shared libraries introduces tight release coupling and tangled ownership; extract abstractions only when the domain contract is genuinely stable and has an owner.

## 8. Referencing Infrastructure Modules and Standard Deployment Configs

With Terraform, Pulumi, Helm, or GitOps, copying large manifests into every repo causes security policies, resource limits, and network rules to diverge. The platform should provide **versioned modules/charts** with tightly scoped inputs.

### Example Terraform Module from an App Repo

~~~hcl
module "http_service" {
  source = "git::https://github.com/example-org/platform-iac.git//modules/kubernetes-service?ref=0123456789abcdef0123456789abcdef01234567"

  service_name = "orders-api"
  owner_team   = "team-checkout"
  environment  = "dev"

  # Infrastructure boundaries remain governed by external policies/quotas.
}
~~~

The commit SHA above is an example; replace it with an actually approved revision. Never assume a Terraform module **grants deployment permission** or works on any cluster: plan/apply must still run in authorized environments through backends/CI that verify owner, quota, region, and policy. Every module version upgrade requires reviewing `terraform plan` or an equivalent preview.

### Using Helm Charts

Applications can maintain a local `service-values.yaml` while the platform publishes shared charts via an OCI registry. Charts need versions, a values schema, and migration guides. Use dependency locking per the chart tool's support, and never allow `latest` or unverified provenance charts into production.

Configs **app teams should set within bounds** include replica counts within quota, timeouts, probe paths matching endpoints, and approved autoscaling parameters. **Non-negotiable guardrails** include blocking privileged containers, enforcing image registry allowlists, mandatory network policies, and environment resource caps. Enforcement must occur at admission/policy controllers or provisioning backends, not just in template files.

### When Should Infrastructure Files Be Copied?

When a team must customize specialized resource models, a few local manifests may be the right choice—such as custom CronJob schedules, queue-specific workers, or special ingress rules. The platform can still supply **smaller composable modules** for common building blocks while application-specific configs live in the repo.

## 9. Service Catalog, Documentation, and Policies: Where Is the Source of Truth?

Not every shared component is code. For service catalogs and organizational rules, knowing **which source of truth is authoritative** is vital.

### Service Metadata Lives in the Repo; Schema Lives on the Platform

The template can generate `catalog-info.yaml` for each service:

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

This is an example for a Backstage-compatible catalog; organizations may use other schemas. The file holds **service-specific data**, while entity schemas, naming rules, required fields, and registration permissions come from the catalog/platform. Verify that `owner` exists and the requester is authorized to create services for that group. Generating the file is not enough: the workflow must register/sync and confirm the entity actually appears.

### Which Docs Should Be Referenced?

The README should cover how to run/test/deploy **this** service alongside real links to the catalog, CI, and dashboards. Standard policies like "registry access guide," "secret request workflow," "incident policy," or "how to request an environment" can link to central docs maintained by the platform team.

Be aware that central links can break, lose access permissions, or move. The platform team must maintain stable URLs, set up redirects during reorganizations, and mark docs with appropriate versions or review dates.

### Policies Must Be Enforced at Control Points

Do not copy a list of "which teams can create production databases" into every template and treat that as policy. The self-service API must query the identity/authorization/policy engine at request time; providers or admission controllers protect resources at apply time.

A pipeline can invoke a shared policy check step, but that is only **one defense layer**. If someone removes the workflow from the repo, the provisioning backend and infrastructure must still enforce permissions at the apply boundary. This separates developer-experience standardization from real **enforcement**.

## 10. Managing Ownership, Contracts, and Lifecycles of Shared Components

A shared component library is a **platform product**—it requires a catalog entry, versioning, support, release process, and appropriate SLOs rather than being a "temporary utility repo."

| Component Attribute | Questions to Answer |
| --- | --- |
| `componentId` | What is the component's immutable ID, type, and purpose? |
| Owner | Who reviews, releases, and supports misuse or bugs? |
| Contract | What guarantees apply to inputs/outputs, schemas, versions, and behavior? |
| Compatibility | Which templates, runtimes, and platform versions are supported? |
| Distribution | Consumed via registry, Git ref, OCI, API, or service discovery? |
| Support window | How long is each major version supported; what is the deprecation policy? |
| Security | Who checks dependencies, signatures/provenance, CVEs, and runtime permissions? |
| Recovery | How do consumers roll back; is the previous stable version available? |
| Observability | How are shared component incidents detected and attributed? |

### Compatibility Contracts

For SemVer packages or APIs, **major** typically signals breaking changes, **minor** adds compatible features, and **patch** fixes bugs compatibly. However, SemVer only works if owners actively manage contracts and run compatibility tests. For example, a patch altering log format or retry behavior can break apps even without changing type signatures.

Example compatibility matrix to maintain and test:

| Template | Shared CI | Telemetry SDK | Kubernetes Module | Status |
| --- | --- | --- | --- | --- |
| HTTP Node 2.x | `node-ci` 3.x | 1.x | 4.x | Tested supported range |
| Background worker 1.x | `worker-ci` 2.x | 1.x | 4.x | Separately tested for queue/retry |
| Legacy Node 1.x | `node-ci` 1.x | 0.x | 2.x | Deprecated, migration plan active |

These versions and pairings are illustrative only; they do not make claims about any live platform.

### Designing a Version Manifest in the Repo

The generator can emit internal metadata recording the template and **initial component references**:

~~~yaml
# platform-dependencies.yaml — illustrative organization-defined schema
schemaVersion: 1
template:
  id: node-http-service
  version: 2.1.0
components:
  ci:
    id: node-ci
    revision: "0123456789abcdef0123456789abcdef01234567"
  telemetry:
    package: "@example/telemetry-node"
    version: "1.4.2"
  infrastructure:
    id: kubernetes-service
    revision: "0123456789abcdef0123456789abcdef01234567"
~~~

This is **not a standard format** for GitHub, Backstage, Terraform, or Helm. If an organization adopts such a manifest, it must verify consistency between the metadata and actual CI/`package-lock.json`/`main.tf` files to avoid creating a stale secondary source of truth. Alternatively, treat it strictly as a creation index and read live versions from the authoritative manifest/lock files.

## 11. Controlling Blast Radius and Central Dependency Incidents

Reuse eliminates duplication but increases coupling to shared components. **A bug in a central workflow or module can impact many repositories**, especially if consumers track floating branches.

| Risk | Scenario | Design Mitigation |
| --- | --- | --- |
| Breaking change | New workflow renames an input; old repo CI breaks | Versioned contracts, compatibility tests, phased rollouts |
| Availability | Private registry or shared repo unreachable | SLOs, service identity permissions, controlled caches/mirrors |
| Supply chain | Shared package or workflow maliciously altered | Trusted sources, code review, immutable ref pinning, provenance/scans |
| Privilege escalation | Reusable workflow holds overly broad token permissions | Least privilege, separate credentialed jobs, environment protections |
| Dependency confusion | Internal package name resolves from public registry | Scoped registries, lockfiles, controlled package source config |
| Global rollback | New chart breaks multiple deployments | Version pinning, canaries, cohort rollbacks, plan inspection |
| Hidden coupling | Telemetry SDK change degrades app performance | Integration tests, benchmarks, change notices |
| Stale references | Repos haven't upgraded in months | Inventory tracking, automated upgrade PRs, support window reports |

### Blast Radius by Reference Model

When CI invokes a workflow by fixed commit SHA, releasing a new workflow version **does not alter existing repositories**. Blast radius is limited to repos that intentionally bump the ref. Using floating branches risks impacting subsequent runs across the fleet simultaneously.

When a shared library is bundled into an image and pinned by a lockfile, publishing a new SDK **does not immediately change running images**. By contrast, when applications call a **runtime platform service**, deploying the shared backend can affect all callers instantly, demanding stricter fault tolerance and compatibility guarantees.

Distinguishing dependency types clarifies SLOs, rollback paths, and blast radius when adopting reuse.

### Avoid Ad-Hoc "Copy as Backup"

When worried about registry availability, avoid copying libraries into hundreds of repos and reintroducing drift. Instead, use controlled artifact caches/mirrors, SBOMs, trusted release sources, backup image registries, or controlled offline build support. If vendoring dependencies is strictly required for air-gapped environments, document the owner, version, and patch intake process.

## 12. Testing and Rolling Out Shared Component Changes

Shared components must be tested from **both sides**: testing the component itself and testing consuming templates/repositories. Passing unit tests inside the workflow repository does not prove consumer services will run cleanly.

### Multi-Layered Testing

| Layer | Examples to Verify |
| --- | --- |
| Contract tests | Reusable workflow accepts published inputs without unexpected output changes |
| Render tests | Template emits exact refs, valid files, and zero leftover placeholders |
| Consumer smoke tests | Fresh HTTP repo installs, lints, tests, and builds against new workflow version |
| Compatibility tests | Supported Node versions, package managers, workloads, and templates still pass |
| Security tests | Least-privilege CI tokens, no leaked credentials, infra modules obey policy |
| Integration tests | Catalog, registry, and provisioning wire up accurate IDs and owners |
| Failure tests | Unreachable registry, provider timeouts, invalid refs, sensible rollback and retry |
| Upgrade tests | PR bumping version from current to new passes full verification |

### Cohort-Based Rollout Plan

1. Platform team publishes the new component to an approved source with changelog and compatibility matrix.
2. Run tests directly against representative **golden repositories** covering HTTP services, workers, frontends, or supported stacks.
3. Open upgrade PRs for a canary cohort; monitor CI pass rates, latency, deployment errors, and new alerts.
4. On success, expand rollout across repo cohorts with a clear release schedule and rollback channel.
5. Track non-upgraded repos and reasons: incompatibility, unresponsive owner, or major migration required.
6. Deprecate old versions only after publishing an upgrade path and support timeline.

For Terraform/Helm, include **plan/diff** inspection and environment approvals beyond CI. For SDKs, watch runtime telemetry: errors, latency, CPU, heap, telemetry volume, and log rates. For shared runtime APIs, run provider-side canaries and compatibility guards, since callers cannot pin a backend commit the way they pin a workflow.

### Simple Consumer Test Specification

~~~text
Given:  orders-api generated from node-http-service@2.1.0
And:    using node-ci pinned at revision R1
When:   platform team proposes upgrading to R2
Then:   CI workflow parses and calls valid contract inputs
And:    generated repo lint, test, and build all succeed
And:    verify job token only has permitted read scopes
And:    no unexpected changes occur in artifacts or security rules
And:    the R1-to-R2 ref update PR can be reviewed and rolled back cleanly
~~~

## 13. Migrating from "Copy Everything" to Referenced Components

Many organizations already have dozens of repos created from older templates. Transitioning to shared components requires a verifiable roadmap; updating the template alone will not update existing repos.

**Step 1 — Inventory.** Find duplicated CI configs, Dockerfiles, Helm manifests, OTel setups, and technical packages. Identify real differences across repos: which changes are intentional customizations versus accidental drift.

**Step 2 — Pick components with stable contracts.** Start with CI verification or telemetry modules that have small input/output surfaces, clear owners, and tests. Avoid targeting business logic just because two files look similar.

**Step 3 — Publish versioned components.** Define contracts, write documentation, publish immutable versions, test compatibility, and establish support channels—without deleting local copies yet.

**Step 4 — Pilot on individual repos.** Switch one canary repo to the referenced workflow/package/module; run pipelines and verify real behavior. For infrastructure, compare plans and apply only with approval.

**Step 5 — Open explanatory pull requests.** PRs should explain removed boilerplate, replacement refs, versions, impact, test results, and rollback steps. Never run scripts blindly deleting product teams' manifests without checking for customizations.

**Step 6 — Update the template.** Once component usage stabilizes, update skeletons/generators for future projects and add tests preventing copies from creeping back in.

**Step 7 — Manage the lifecycle.** Measure migrated repos, supported versions, remaining copies, and post-upgrade issues. Maintain an exception policy for specialized environments.

### Migration Responsibility Map

| Activity | Platform Team | Application Team |
| --- | --- | --- |
| Design CI/module contract | Primary owner | Contributes requirements, tests usability |
| Release/patch component | Builds, reviews, documents | Evaluates application impact |
| Propose version upgrade PRs | Automates and explains changes | Reviews/merges per team workflow |
| Verify app & runtime | Provides test harness and observability | Runs business tests, owns outcomes |
| Shared component incident | Investigates/rolls back platform side | Mitigates service impact and coordinates |
| Custom behavior changes | Provides safe extension points | Decides, implements, and maintains |

## 14. Measuring Experience and Platform Product Quality

Reducing copied lines of code is only a technical metric. The IDP must evaluate whether developers genuinely create services faster, operate with fewer errors, and adopt standards more easily.

| Metric | How to Measure | Signal to Watch |
| --- | --- | --- |
| Time to first green build | Repo creation to first passing CI run | Did reuse complicate initialization? |
| Template creation success rate | Successful provisions / valid requests | Failures from refs, registry permissions, or scaffolder |
| Repos per component version | Inventory of CI/SDK/module references | Are repos stuck on end-of-life versions? |
| Median upgrade lead time | Component release to consumer adoption | Maturity of controlled upgrade flow |
| Green upgrade PR rate | Upgrade PRs passing all checks | Compatibility and regression quality |
| Recovery time on component failure | Detection, rollback, and restoration | Effectiveness of blast radius management |
| Tickets per 100 creations/upgrades | Component-related support and incidents | Are shared components clear and ergonomic? |
| Exception rate | Repos opting out of golden path with recorded reasons | Does the abstraction fit real needs? |

Tag operational telemetry with `templateVersion`, `componentId`, `componentVersion`, `operationId`, and status at appropriate granularity. Avoid logging tokens, secrets, or personal data. Combine metrics with developer interviews: is upgrading workflows painful, are docs clear, and are extension points available when needed?

A strong shared component **reduces the number of places to fix during maintenance** while preserving each team's ability to evolve their service for business needs.

## 15. Practical Scenario: Designing `orders-api` with the Reuse Model

**Context:** the Checkout team wants to create `orders-api` on the internal Kubernetes platform. The platform team already maintains reusable workflow `node-ci`, a telemetry package, and module `kubernetes-service`. The template should generate a repo consuming these components.

**Architectural decisions:**

- Generate `src/`, `test/`, `README.md`, and `docs/operations.md` specifically for `orders-api`.
- Generate `.github/workflows/ci.yml` solely calling the commit-pinned reusable `node-ci`.
- Add `@example/telemetry-node` with an exact version and lockfile; render `service.name=orders-api` at runtime startup.
- Generate `deploy/main.tf` referencing the approved module at an immutable ref alongside environment-specific values.
- Generate `catalog-info.yaml` with a real verified owner; register catalog after repo creation succeeds.
- Enforce permissions, region, and quota policies in the self-service API and infrastructure—never treat template files as permission grants.
- Record template version, component refs, and step results to track and support future upgrades.

**Acceptance workflow:** the developer creates the project via the portal, clones the repo, runs tests, opens a PR, and confirms CI invokes the exact pinned workflow version. The platform verifies catalog entity/owner, repository permissions, infrastructure plan, telemetry metadata, and buildability. To upgrade the workflow from `R1` to `R2`, a single PR updates the ref in one place and re-runs consumer tests.

### Design Checklist for Project Templates Using Shared Components

- [ ] App-specific code, shared technical components, policies, and runtime platform services are clearly separated.
- [ ] Each shared component has an owner, documentation, version/contract, and clear support channel.
- [ ] Workflows, packages, modules, and images use proper pinning/versioning instead of drifting on `latest`.
- [ ] Generated repositories contain minimal required files and reference only authorized sources.
- [ ] CI/infra provisioning enforces least privilege and server-side policy rather than relying solely on repo files.
- [ ] Tests cover rendering, consumer compatibility, failure cases, upgrades, rollbacks, and provenance.
- [ ] Registry access, network egress, supply chain, and central dependency risks are controlled.
- [ ] Plans exist for migrating legacy repos, rolling out by cohort, and handling exceptions.
- [ ] Metrics track creation time, first-time success, upgrade lead time, and incident blast radius.

In a mature Internal Developer Platform, **a project template is where standardized contracts come together**: generating service-specific starter code, declaring references to shared capabilities, and invoking controlled provisioning systems. This design prevents duplicating platform logic across every project while preserving team autonomy, reproducibility, and clear operational ownership.
