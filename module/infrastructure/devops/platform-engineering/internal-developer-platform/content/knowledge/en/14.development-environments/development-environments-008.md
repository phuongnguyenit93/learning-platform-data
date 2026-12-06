# Keeping the Development Experience Compatible with Build and Test Workflows

## Learning Objectives

After this lesson, you can:

1. Explain what **build/test parity** is and why local environments, Dev Containers, remote workspaces, and CI must share a common build/test contract.
2. Design a fast **developer inner loop** and a reliable **CI outer loop** with standardized commands, configurations, toolchains, and dependencies.
3. Apply **reproducible builds, hermetic builds, dependency pinning, build caching, and artifact provenance** appropriate to project scale.
4. Choose a test pyramid and execution strategy for unit, component, integration, contract, and end-to-end tests across local and CI while keeping feedback fast.
5. Standardize **fixtures, test data, ephemeral dependencies, migrations, parallel test isolation, and cleanup** to reduce environment-induced failures.
6. Integrate builds and tests with **IDEs, task runners, Dev Containers, the service catalog, templates, self-service APIs, and golden paths**.
7. Diagnose local–CI discrepancies, flaky tests, broken caches, and toolchain, network, and data errors; measure experience via feedback time and task success rates.

## 1. Context: "Works on My Machine" Is Not a Reliable Development Process

A developer modifies checkout-api on a laptop. Unit tests pass, the app runs against local PostgreSQL, and they open a pull request. CI fails due to an unapplied migration, a different Node version, a test relying on the machine's timezone, or a dependency resolved from a newer registry state than the lockfile. The developer retries several times, adds a CI-only environment variable, and gets a green build. Weeks later, a teammate cannot reproduce the bug because their environment differs.

Common symptoms:

- Build commands in the README differ from what CI executes.
- Local machines use different runtime or package-manager versions than runners.
- Tests pass only sequentially and fail when executed in parallel.
- Unit tests accidentally call external APIs or a shared database.
- Migrations/fixtures run only in CI with no way to reproduce them on a laptop.
- CI caches hold stale dependencies or artifacts no longer matching the source revision.
- Developers have to memorize dozens of environment variables, ports, and manual setup steps.
- A test suite takes 30 minutes in CI with no fast subset runnable before committing.
- Local builds succeed while CI images build with a different base image, compiler, or architecture.
- Failed tests print only "exit code 1" without command, environment, log, or rerun context.

The root issue is that **build and test workflows are not yet delivered as a product capability**. Developers guess the right commands while CI maintains separate logic. A strong Internal Developer Platform turns these steps into a **repeatable development path**: open the project, run standard commands, get fast feedback, reproduce CI failures, and produce traceable artifacts.

This topic belongs to the **Development Environments** chapter of the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module. The module frames the Internal Developer Platform as an internal product helping developers create services, provision resources, and deploy along golden paths—uniting the service catalog, templates, self-service APIs, guardrails, platform operations, and Developer Experience metrics. Keeping the development experience compatible with build/test workflows is integral to that product: **developers rely on one clear command and configuration contract across local, remote workspaces, and CI**.

> **Principle:** do not demand every environment be identical; require them to honor the same build/test contract, with differences declared, controlled, and diagnosable.

## 2. What Is Build/Test Parity?

**Build/test parity** is the degree of compatibility across environments executing the same build and test workflow. Environments may differ in hardware, OS, or dependency-provisioning mechanics, yet must keep outcome-affecting factors under control.

| Component | Where Compatibility Is Required | Acceptable Differences |
|---|---|---|
| Source revision | Commits, submodules, generated files | Workspace uncommitted edits if explicitly surfaced |
| Runtime/toolchain | Versions, compiler behavior, package manager | Different OS packages if build contract is unaffected |
| Dependency graph | Lockfile, checksums, registry policies | Different cache locations |
| Build/test commands | Published scripts and flags | CI wrappers for uploading reports |
| Configuration | Required variables, defaults, feature flags | Per-environment credentials/endpoints |
| Data/schema | Migration revision, fixtures, contract version | Per-test-run datasets |
| External dependencies | Capability and version contracts | Local emulator vs. managed sandbox once parity is verified |
| Architecture/OS | Supported targets and compiler flags | Different platforms when covered by test matrix |
| Test semantics | Assertions, seeds, timezone, locale | Local subset vs. CI full suite |
| Artifacts | Build outputs and provenance | Different storage paths/cache backends |
| Security identity | Per-environment scope and permissions | CI workload identity vs. developer SSO |

### 2.1. Parity Does Not Mean Running the Exact Same Command with the Same Secret Everywhere

Local may use PostgreSQL in Compose, remote workspaces use a database sandbox provisioned via self-service API, and CI uses an ephemeral per-job database. Endpoints and credentials differ, yet **schema versions, migrations, fixture contracts, application roles, and test assertions** must remain consistent.

Similarly, CI may add static analysis, coverage thresholds, signing, and artifact publication. Those belong to the outer loop and need not run on every laptop file save. What matters is giving developers a fast local subset and visibility into CI's gates.

### 2.2. Three Levels of Compatibility

| Level | Meaning | Example |
|---|---|---|
| **Command parity** | Same supported entrypoints/commands | `make test-unit` or `pnpm test:unit` |
| **Environment parity** | Toolchains, dependencies, schemas, and configs under control | Same Node, lockfile, PostgreSQL major, and migration revision |
| **Result parity** | Reproducible outcomes for identical source/inputs | Tests independent of timezone, ordering, or shared mutable data |

A project with command parity but no result parity can still be flaky. A project with environment parity where CI checks out a different source revision than local cannot be compared meaningfully either.

## 3. Inner Loop and Outer Loop

### 3.1. Developer Inner Loop

The inner loop is the short feedback cycle while writing code:

1. Open the project and inspect environment status.
2. Run appropriate formatters/linters or type checks.
3. Run focused tests relevant to the change.
4. Run the application with required dev dependencies.
5. Inspect errors in the IDE/terminal.
6. Edit code and repeat.

The goal is **fast feedback, easily localized errors, and avoiding full environment re-setup**. Never run full E2E suites or image signing on every save if they take minutes and add no immediate coding signal.

### 3.2. CI Outer Loop

The outer loop validates changes more broadly:

1. Check out a specific source revision.
2. Install toolchains and dependencies per lockfile.
3. Run formatting, linting, type checks, and unit tests.
4. Execute integration/contract tests in isolated environments.
5. Build artifacts/images.
6. Run scans, provenance/attestation, and policy gates as required.
7. Publish artifacts or pass to gated release steps.
8. Store test reports, logs, and traceability metadata.

### 3.3. Relationship Between the Two Loops

~~~mermaid
flowchart LR
    Edit["Edit code"] --> Fast["Fast local checks"]
    Fast --> Unit["Focused unit/component tests"]
    Unit --> Run["Run app with dev dependencies"]
    Run --> Edit
    Unit --> Commit["Commit / Pull request"]
    Commit --> CI["CI: pinned toolchain + locked dependencies"]
    CI --> Full["Full test matrix / integration / contract"]
    Full --> Build["Build artifact + provenance"]
    Build --> Review["Review / policy / release gate"]
    Review --> Feedback["Status + reports + diagnostics"]
    Feedback --> Edit
~~~

This diagram shows two connected feedback loops. CI serves as final verification for mandatory gates, while local catches errors early. **Do not turn local into a full replica of all CI infrastructure** if cost and time make it impractical.

## 4. Building a Build/Test Contract as the Authoritative Source

A project should store its **build/test contract** alongside source or reference it clearly from its template. The contract must answer:

- Which toolchains are supported?
- Which standard commands run bootstrap, lint, typecheck, test, and build?
- How are dependencies locked and verified?
- Which environment variables are required vs. defaulted?
- Which databases/caches/queues/APIs are needed per test tier?
- Which command runs migrations and fixtures?
- Which tests run fast locally versus in CI?
- Where are artifacts built and how are they traced back to source?
- Which OS/architecture differences are supported?
- How do you reproduce a CI failure locally or in a remote workspace?

### 4.1. Example Contract

~~~yaml
# dev-workflow.yaml — illustrative organizational schema, not a tool standard.
apiVersion: platform.example/v1
kind: DevelopmentWorkflow
metadata:
  name: checkout-api
  version: "2026.12"
spec:
  toolchain:
    node: "22.12.0"
    packageManager: "pnpm@9.15.0"
    containerEngine: "compose-v2"
  commands:
    bootstrap: "make bootstrap"
    lint: "make lint"
    typecheck: "make typecheck"
    unit: "make test-unit"
    integration: "make test-integration"
    build: "make build"
  dependencies:
    localProfile: "compose-dev"
    integrationProfile: "ephemeral-sandbox"
  tests:
    fastFeedbackMaxSeconds: 90
    requiredInPullRequest:
      - lint
      - typecheck
      - unit
      - integration
  artifact:
    path: "dist/"
    provenanceRequired: true
~~~

This is a custom-designed contract example. The IDP must define schema validation, versioning, and mapping to CI runners/IDE tasks—never assume tools understand this file automatically.

### 4.2. Single Source of Truth for Commands

Never maintain three ways to install dependencies and four ways to run tests across the README, Makefile, package scripts, and CI. Use package scripts, a Makefile, or a task runner as the single entrypoint; CI invokes that same entrypoint. CI may add wrappers for reporting, timeouts, or artifact uploads, while **core build/test logic lives in the repository or a referenced versioned workflow**.

### 4.3. Distinguishing Command Contract from Orchestration

- **Project commands**: `make test-unit`, `pnpm build`, `./gradlew test`.
- **Environment orchestration**: creating DBs, issuing secrets, opening networks, running Compose.
- **CI orchestration**: checkout, caching, matrices, artifacts, reporting, approvals.
- **Platform provisioning**: workspace creation, quotas, dependency bindings.

Separating these layers lets developers run project commands inside a prepared environment while the platform handles provisioning and CI orchestrates pipelines.

## 5. Toolchains and Dependencies Must Be Controlled

### 5.1. Pin Runtimes and Package Managers

Runtime versions affect compilers, APIs, native modules, TLS behavior, and package resolution. Declare versions in a tool-supported source, such as:

- `.nvmrc`, `.node-version`, or `engines` for Node.js.
- `pyproject.toml` and lockfiles for Python.
- Gradle Wrapper and toolchain declarations for Java.
- `global.json` for the .NET SDK.
- `rust-toolchain.toml` for Rust.
- `.tool-versions` if the organization uses asdf/mise.

Do not merely document "Node 22" if local installs a different patch than CI and native modules behave differently. Nor should you pin versions forever without security updates; maintain a tested upgrade process and support windows.

### 5.2. Lockfiles and Integrity

Lockfiles capture the resolved dependency graph. Common rules:

- Commit lockfiles to the repository.
- Run CI in frozen/locked mode so it never silently alters the graph.
- Never edit lockfiles by hand without understanding the resolver.
- Use approved registries and integrity checks.
- Review transitive dependency changes and install scripts.
- Update periodically via tested pull requests.

Node/pnpm example:

~~~json
{
  "packageManager": "pnpm@9.15.0",
  "engines": {
    "node": "22.12.x"
  },
  "scripts": {
    "lint": "eslint .",
    "typecheck": "tsc --noEmit",
    "test:unit": "vitest run",
    "test:integration": "vitest run --config vitest.integration.config.ts",
    "build": "tsc -p tsconfig.build.json"
  }
}
~~~

This snippet is illustrative; versions and scripts must match the real project. CI must verify Node/package manager versions before executing scripts.

### 5.3. Base Images and OS Packages

If a Dev Container installs compilers, browsers, or native libraries, pin base images and manage package versions. Mutable tags like `latest` let two builds of the same commit pull different images. For high-reproducibility pipelines, use verified digests paired with a controlled update workflow.

Never pin everything indefinitely: base images and OS packages require security patching. Reproducibility means knowing the exact inputs of a build, not refusing updates.

### 5.4. Dependency Sources and Offline Behavior

A build may depend on package registries, Git submodules, container registries, binary/toolchain downloads, OS package repos, external APIs, or code-generation services.

Declare sources and control network paths. For offline developers, caches or mirrors can help, provided integrity, freshness, and provenance are verified. Never assume a cache guarantees every dependency is present.

## 6. Reproducible Builds and Hermetic Builds

### 6.1. Reproducible Builds

A build is reproducible when identical source revisions and defined inputs yield equivalent outputs per project criteria. Some binaries differ byte-wise due to timestamps, archive ordering, or build metadata; distinguish **bit-for-bit reproducibility** from **functional equivalence**.

Factors to control:
- Source commits/submodules.
- Compiler/runtime/build tool versions.
- Dependency lockfiles and checksums.
- Build flags and environment variables.
- Locale/timezone if output depends on them.
- OS/architecture and native toolchains.
- Generated code and schema inputs.
- External downloads and build-time network access.
- Timestamps/build metadata when byte-identical artifacts are required.

### 6.2. Hermetic Builds

Hermetic builds restrict external inputs: builds read only declared dependencies/inputs and avoid arbitrary network calls or host state. This improves reproducibility and makes caching safer.

Not every project requires full hermeticity. Adopt incrementally:
1. Pin toolchains and lock dependencies.
2. Decouple code generation from uncontrolled network calls.
3. Mirror dependencies.
4. Declare inputs and outputs explicitly.
5. Disable network access during the build step once dependencies are fetched.
6. Record artifact provenance and checksums.

### 6.3. Avoiding Time- and Machine-Dependent Builds

Common sources of divergence:
- Tests comparing timestamps in local timezones.
- Snapshots embedding laptop absolute paths.
- Builds embedding usernames or hostnames into binaries.
- Scripts depending on filesystem iteration order.
- Tests using unlogged random seeds.
- Downloading `latest` from an unversioned URL.
- Native modules compiling differently per CPU architecture.
- Builds reading undeclared environment variables.

Use UTC or fixed test timezones where appropriate, deterministic seeds, sorted inputs, normalized paths, and declared environment variables.

### 6.4. Reproducing Builds from Metadata

A useful build record captures repository/commit SHA, toolchain/image digests, lockfile hashes, build commands/flags, OS/architecture, build environment/profile version, artifact digests, test suite revision, and provenance/attestation references if applicable.

Secrets are not stored to reproduce builds; credentials are re-issued per identity and policy.

## 7. Standardizing the Developer Command Surface

Projects should offer an intuitive, stable command set with clear side effects.

| Standard Command | Purpose | Scope |
|---|---|---|
| `make doctor` | Check toolchains, env, dependency reachability | Read-only where possible |
| `make bootstrap` | Install dependencies and prepare local workspace | May modify workspace |
| `make dev` | Run app and dev dependencies | Long-running |
| `make lint` | Static/style checks | Fast |
| `make typecheck` | Type checking | Fast–medium |
| `make test-unit` | Unit tests | Fast |
| `make test-component` | Component tests | Fast–medium |
| `make test-integration` | Tests against real/ephemeral dependencies | Medium |
| `make test-e2e` | End-to-end workflows | Slow, usually CI |
| `make build` | Produce artifact | Can be resource-intensive |
| `make clean` | Remove specified outputs/caches | Must declare scope |

Command names may adapt per language conventions, yet must stay consistent across docs, IDEs, and CI. `doctor` should never delete files or grant permissions; `clean` should never wipe source or volumes outside its declared scope.

### 7.1. Illustrative Makefile

~~~makefile
.PHONY: doctor bootstrap lint typecheck test-unit test-integration build dev clean

doctor:
	./scripts/dev-doctor.sh

bootstrap:
	corepack pnpm install --frozen-lockfile

lint:
	corepack pnpm lint

typecheck:
	corepack pnpm typecheck

test-unit:
	corepack pnpm test:unit

test-integration:
	./scripts/with-test-dependencies.sh corepack pnpm test:integration

build:
	corepack pnpm build

dev:
	docker compose -f compose.dev.yaml up --wait
	corepack pnpm dev

clean:
	rm -rf dist .turbo
~~~

This example assumes GNU Make, Corepack/pnpm, and Docker Compose. Native Windows setups can use PowerShell scripts or an equivalent task runner; in WSL/Dev Containers, clarify where commands execute. Here `clean` removes only `dist` and `.turbo`, leaving database volumes untouched.

### 7.2. Scripts Need an Error Contract

A bootstrap/doctor script should:
- Check prerequisites before making changes.
- Print versions and statuses without printing secrets.
- Use stable exit codes.
- Enforce timeouts on network checks.
- Distinguish user configuration errors from platform outages.
- Provide clear remediation steps.
- Be safe to rerun (idempotent) where appropriate.

Example output:

~~~text
Development Doctor — checkout-api
Node.js version                 PASS  22.12.0
pnpm version                    PASS  9.15.0
Lockfile                        PASS  pnpm-lock.yaml found
PostgreSQL sandbox DNS           PASS  postgres.dev.local
PostgreSQL TLS                   PASS  trusted certificate
Application DB role              UNKNOWN  migrations not checked
Required environment variables   PASS  names present, values redacted

Next:
  Run make db-migrate
  Then run make test-integration
~~~

Output is illustrative only. Never echo connection strings or tokens; `UNKNOWN` honestly reports unchecked state.

## 8. Dev Containers and Compose as Part of the Build Contract

### 8.1. Dev Containers Should Reflect Supported Toolchains

Dev Containers can bundle runtimes, compilers, IDE extensions, and helper tools. They should reference pinned versions and invoke the project's standard command scripts. Avoid putting build/test business logic exclusively in `postCreateCommand` if CI does not execute the same logic.

Example:

~~~json
{
  "name": "checkout-api",
  "image": "mcr.microsoft.com/devcontainers/typescript-node:1-22-bookworm",
  "remoteUser": "node",
  "postCreateCommand": "corepack enable && make bootstrap",
  "forwardPorts": [3000],
  "customizations": {
    "vscode": {
      "extensions": [
        "dbaeumer.vscode-eslint"
      ]
    }
  }
}
~~~

Image and extension names are illustrative only. Verify UIDs, package managers, architectures, version pinning, and organizational policy. Dev Containers standardize toolchains, yet do not automatically guarantee databases, networking, secrets, or CI parity.

### 8.2. Compose for Local Dependencies

~~~yaml
services:
  postgres:
    image: postgres:16.6
    environment:
      POSTGRES_DB: checkout_test
      POSTGRES_USER: checkout_test
      POSTGRES_PASSWORD: local-only-example
    ports:
      - "127.0.0.1:55432:5432"
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U checkout_test -d checkout_test"]
      interval: 5s
      timeout: 3s
      retries: 12
    volumes:
      - checkout_test_data:/var/lib/postgresql/data

volumes:
  checkout_test_data:
~~~

This is a local synthetic-data database—never reuse this password in remote, shared, or production setups. Loopback port binding restricts host access; apps on the same Compose network connect via `postgres:5432`, while host apps use `127.0.0.1:55432`.

`pg_isready` only verifies the server accepts connections—not migrations, fixtures, or app-role permissions. Test harnesses must run migrations and verify capabilities separately.

### 8.3. Local and CI May Provision Dependencies Differently

Local uses Compose for fast startup; CI may use service containers or ephemeral managed sandboxes. Align database major/version or compatibility contracts, migration commands and schema revisions, fixture versions and seeds, application role permissions, timezones/locales where test-sensitive, readiness criteria, and cleanup behavior.

If local runs PostgreSQL 16 while CI runs 15, that difference must be intentionally accepted and covered by the test matrix—never accidental.

## 9. Testing Strategy: Test Pyramid and Right-Sized Feedback

### 9.1. Testing Tiers

| Tier | Goal | Dependencies | Typical Execution Context |
|---|---|---|---|
| **Static/format/lint** | Rules, syntax, style | None or toolchain only | IDE, local, CI |
| **Unit** | Small, fast, isolated logic | Fakes/mocks | Local, CI |
| **Component** | Single component across key boundaries | In-memory or lightweight container | Local, CI |
| **Integration** | Real DB/queue/storage interaction | Ephemeral dependencies | Local, CI |
| **Contract** | API/event/schema compatibility across services | Consumer/provider contracts | Local subset, CI |
| **End-to-end** | Cross-system business flows | Integrated environment | CI/preview |
| **Performance/load** | Latency, throughput, saturation | Capacity-controlled environment | Dedicated pipeline |
| **Security** | SAST, dependency/image scans, policy | Scanners/rule sets | IDE/CI/release gates |

Tiers are not a rigid ratio formula. An API service may emphasize unit/component tests alongside targeted integration tests; an event-driven system may rely more heavily on contract and replay tests. Allocate tests based on risk and defect-detection value.

### 9.2. Test Pyramid and Feedback Latency

~~~text
             E2E / workflow
          Contract / integration
       Component / service tests
   Unit / static checks / type checks

   Fast, numerous, isolated  ->  Slow, fewer, broader environment
~~~

The pyramid favors fast, isolated tests for frequent feedback. Still, never force everything into unit tests just for speed; integration tests remain essential to catch real boundary bugs.

### 9.3. Selecting Subsets by Change

A monorepo can:
- Run lint/typecheck on affected packages.
- Run unit tests for modified modules.
- Run integration tests when DB/schema/message contracts change.
- Run contract tests when API/event schemas change.
- Run full regression suites in CI per policy or schedule.

Selective testing must remain safe: dependency graphs and ownership metadata must be accurate. When tooling cannot determine change impact, run broader tests rather than skipping required checks.

## 10. Test Data, Fixtures, and Migrations

### 10.1. Test Data Must Be Reproducible

Tests must never depend on leftover data from prior runs. Maintain versioned, owned fixtures; factories using deterministic seeds; synthetic datasets with stable IDs/business keys; clear migration commands; dedicated reset strategies for test databases; post-test cleanup or sandbox TTLs; and schema compatibility checks.

Never use production dumps unless data policy permits it. When representative data is needed, use synthetic data or an approved transformation/review pipeline.

### 10.2. Migrations Are Part of Test Setup

A reliable integration test run typically executes:
1. Provision a database or isolated schema.
2. Verify DB readiness.
3. Run migrations from a known state.
4. Load fixtures/seeds.
5. Verify schema revision and application role.
6. Run tests.
7. Collect logs/reports.
8. Clean up the database/schema by resource ID.

Local and CI migrations should invoke the same scripts. Avoid manual migration steps documented only in prose.

### 10.3. Never Reset Shared Databases Carelessly

A `db reset` command can wipe another team's data if pointed at a shared or staging endpoint. Verify environment classification, database/resource ID, owner/tenant, destructive permissions, and confirmations or dry-run prompts for higher-risk targets. Never allow default resets against production.

### 10.4. Seed Determinism

Random test data needs explicit seeds logged on failure. Freeze timestamps when testing time-dependent logic. Each test should create the records it needs without assuming execution order or leftover state from prior tests.

## 11. Ephemeral Dependencies and Test Environments

### 11.1. Why Integration Tests Need Real Dependencies

Mocks/fakes work well for unit tests, yet fail to verify real SQL syntax, transactions, and isolation; Redis command/version semantics; broker topologies, retries, ordering, or dead-letter handling; service TLS, authentication, and authorization; serialization/schema compatibility; and migration execution.

Hence integration tests require real dependencies or contract-faithful emulators.

### 11.2. Per-Test-Run Ephemeral Environments

A test run can receive an isolated database/schema, Redis namespace/instance, queue/vhost/topic, object-storage bucket/prefix, API mock or test issuer, network policy, and credentials—all tagged with `test_run_id` and a TTL. When sharing services, enforce tenant isolation and collision-free tests.

### 11.3. Testcontainers or Compose

Testcontainers lets test suites manage their own dependency containers when runtime permissions and cleanup allow. Compose fits when developers want a steady set of dependencies across a coding session. CI can run either while pinning images and configurations.

Never assume every remote workspace permits Docker sockets or privileged containers. Where restricted, use managed ephemeral dependency services or governed CI runners/VMs.

### 11.4. Multi-Layer Readiness

| Check | Proves | Does Not Prove |
|---|---|---|
| DNS resolves | Name can resolve | Endpoint is healthy |
| TCP connect | Socket can open | TLS/auth/schema are valid |
| TLS handshake | Encrypted channel and cert accepted | User has permissions |
| Auth succeeds | Principal authenticated | Action is authorized |
| Capability query | Required action permitted | Fixture data is accurate |
| Migration check | Schema matches required revision | E2E business flow works |
| Smoke test | One basic flow passes | Entire test suite passes |

Portals and doctor tools should report which checks ran and when, avoiding a single blanket "Healthy" badge.

## 12. Isolating Parallel Tests and Preventing Flaky Tests

### 12.1. Sources of Flakiness

- Sharing DBs/schemas or queues across test runs.
- Tests depending on execution order or global state.
- Race conditions and overly tight timeouts.
- Unseeded random data.
- Differing timezones, locales, or system clocks.
- External API rate limits or outages.
- Parallel tests writing to the same file or port.
- Async consumers finishing after assertions run.
- Missing cleanup polluting subsequent runs.
- Slow resource provisioning counted inside test-case timeouts.

### 12.2. Isolation per Test Run

Give each test run its own namespace/resource ID, schema, or tenant. Where dedicated instances are impractical, use schema/queue prefixes with restricted permissions and test that isolation. Never rely on naming prefixes alone if the DB role still holds database-wide access.

### 12.3. Retries Are Not a Fix for Flaky Tests

Retries help isolate transient failures, yet hiding deterministic bugs or race conditions distorts quality signals. Record first-attempt and retry outcomes; distinguish flaky tests, infrastructure failures, and product bugs; assign owners and deadlines to fix flakes; never leave flaky tests in required gates indefinitely without a plan; and govern any quarantine with strict TTLs and policies.

### 12.4. Meaningful Timeouts

Separate provisioning timeouts, dependency readiness timeouts, test-case timeouts, suite timeouts, and cleanup timeouts. If a test fails because sandbox provisioning was slow, report an infrastructure/setup error instead. Never crank up timeouts indiscriminately just to reduce red builds.

## 13. Build Caching and Artifact Correctness

### 13.1. Cache Keys Must Reflect Every Output-Affecting Input

A cache key may need source revision/content hashes, toolchain/compiler versions, lockfile/dependency hashes, build flags/configs, OS/architecture, generated inputs/schemas, and test profiles or relevant environment variables.

Omitting a critical input lets builds reuse wrong outputs. Overly broad caches also risk cross-tenant leakage or cache poisoning.

### 13.2. Distinguishing Regenerable Caches from Retained Artifacts

| Type | Purpose | Retention |
|---|---|---|
| Dependency download cache | Avoid redownloading packages | TTL / eviction |
| Build cache | Reuse outputs for matching inputs | Integrity + key correctness |
| Test result cache | Skip rerunning tests for identical inputs | Caution around external state |
| Build artifact | Outputs for review/deployment | Release / retention policy |
| Test report | Evidence and debugging | CI policy |
| Provenance / attestation | Trace build origin and process | Supply-chain policy |

### 13.3. Artifacts Must Bind to Source Revisions

Artifact records should store repository and commit SHA, build run ID, toolchain/image digests, dependency lock hash, build command/profile, artifact digest, test results, and provenance/attestation when required.

Never publish artifacts from a workspace with uncommitted changes as official commit builds. If preview artifacts are built from a working tree, label them clearly and prevent release usage.

### 13.4. CI Cache Security

Separate caches between untrusted PRs and protected release contexts. Never let PR jobs write caches trusted blindly by release jobs. Use immutable cache keys, integrity checks, least-privilege permissions, and trust-tier cache namespaces as needed.

## 14. Reference CI Pipeline

The following illustrates a generic Node.js workflow; adapt action versions, secrets, and runners to your organization. It contains no real deployment tokens.

~~~yaml
name: checkout-api-ci

on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  fast-checks:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-node@v4
        with:
          node-version: "22.12.0"
          cache: "pnpm"
      - run: corepack enable
      - run: pnpm install --frozen-lockfile
      - run: make lint
      - run: make typecheck
      - run: make test-unit

  integration:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-node@v4
        with:
          node-version: "22.12.0"
      - run: corepack enable
      - run: pnpm install --frozen-lockfile
      - run: make test-integration
~~~

This is a conceptual skeleton. Production CI must pin actions by commit SHA where policy requires, configure secure caching, service containers or sandboxes, timeouts, reports, concurrency, permissions, and separate handling for fork PRs. Building, publishing, and deploying artifacts are omitted here.

### 14.1. CI Should Reuse the Command Contract

CI invokes `make lint`, `make typecheck`, `make test-unit`, and `make test-integration` just like developers. Wrappers should handle only orchestration/reporting rather than duplicating separate test logic.

### 14.2. Splitting Jobs by Dependency and Trust

Fast checks can run in parallel when stateless; integration jobs provision dedicated dependencies; build jobs produce artifacts from defined source revisions; release jobs accept only policy-compliant artifacts/provenance; untrusted PRs receive neither secrets nor privileged caches.

### 14.3. Deliberate Test Matrices

Use matrices for supported OS/architecture/runtime combinations. Do not test every permutation without justification. Document the supported matrix and explain why other combinations are unsupported.

## 15. OS, Architecture, and Local/Remote/CI Differences

| Difference | Example Failure | Mitigation |
|---|---|---|
| OS | Path separators, permissions, shell syntax | Portable scripts or dedicated profiles |
| CPU architecture | Native dependency with amd64-only binary | Pin images/build targets, test ARM64 if supported |
| Filesystem | Case-sensitive vs. case-insensitive | Naming conventions, CI matrix |
| Timezone/locale | Divergent date/snapshot assertions | Set deterministic test locale/timezone |
| Shell | Bash syntax failing in PowerShell | Cross-platform wrappers or documented shell |
| Container runtime | Testcontainers lacking Docker socket | Managed test dependencies/profiles |
| Network | Local public Internet vs. CI private registry | Egress/registry contracts |
| Credentials | User SSO vs. CI workload identity | Per-environment identities with tight scope |
| Resource limits | High-RAM laptop vs. smaller CI runner | Equivalent profiles and memory/CPU profiling |
| Service versions | Local PostgreSQL 16 vs. CI 15 | Pin versions or test compatibility matrix |

Do not force every developer onto one OS. Define supported platforms and test differences that impact builds or tests.

## 16. IDEs and Portals: Bringing the Workflow to Where Developers Work

### 16.1. IDE Tasks and Launch Configurations

IDEs can expose tasks for lint, typecheck, test-unit, and test-integration; debug configurations referencing named environments; test explorers mapped to standard commands; pinned formatters/linters; problem matchers linking errors to file/line; and links to CI runs and test reports.

Never hardcode secrets in launch configurations. IDE tasks should call credential helpers/brokers or reference managed environment variables.

### 16.2. Portals Display Project Capabilities

The service catalog/portal can surface project profiles and supported toolchains; standard bootstrap/test/build commands; dependency bindings and readiness; test tiers and estimated runtimes; local/remote/CI support matrices; links to runbooks, owners, and pipelines; and recent build/test status per commit.

The catalog describes capabilities and ownership; **it does not replace CI as the source of truth** and should never store raw secrets.

### 16.3. Doctor Commands and Remediation

Doctor checks toolchains, lockfiles, env variable names, DNS/TLS/auth, schema revisions, and dependency readiness. Check only what is required; never run destructive resets or mint new permissions automatically. On failure, return stable error codes, which check failed and when, redacted logs, remediation steps, support owners, and correlation IDs.

## 17. Debugging CI Failures from Local or Remote Workspaces

### 17.1. Gather Sufficient Context

When CI fails, capture commit SHA and branch/ref; job/step/test names; toolchain versions and image digests; lockfile hash; OS/architecture; environment profile and dependency versions; test seed, timezone, locale; logs/reports and correlation IDs; cache hit/miss and cache keys; and resource usage/timeouts if relevant.

### 17.2. Reproduction Procedure

1. Check out the exact commit without unrelated working-tree edits.
2. Select a matching OS/runtime profile where possible.
3. Install dependencies with frozen lockfiles.
4. Execute the exact CI command/flags.
5. Use equivalent fixtures/seeds and dependency versions.
6. If necessary, reproduce inside a remote workspace or the CI runner image.
7. Compare environment variables by **name and state**, never copying production secrets.
8. Identify the true discrepancy before changing code.

### 17.3. Failure Classification

| Category | Symptoms | Action |
|---|---|---|
| Product bug | Assertions/logic fail consistently on identical inputs | Debug code |
| Toolchain mismatch | Differing versions, architectures, or compilers | Align pins/profiles |
| Dependency outage | DNS/TLS/registry/DB unavailable | Platform/provider runbook |
| Test data drift | Wrong schema or fixtures | Safely reset sandbox, version fixtures |
| Flaky / race | Reruns yield inconsistent results | Isolate state, seeds, synchronization |
| Resource shortage | OOM/throttling/timeout | Right-size or optimize |
| Cache inconsistency | Cache key missing inputs or stale outputs | Controlled invalidation, fix keys |
| Policy denial | Permissions/network rejected | Verify scope and policy, never bypass |

### 17.4. "Works Locally" Deserves Specific Feedback

Instead of merely saying "CI failed," developers should see diagnostics such as:
- `TOOLCHAIN_MISMATCH`: expected Node 22.12.0, detected 20.x.
- `MIGRATION_REQUIRED`: schema revision 013, expected 014.
- `DEPENDENCY_NOT_READY`: PostgreSQL DNS OK, TCP timeout.
- `TEST_FLAKY`: failure did not recur on retry, assigned to test owner.
- `CACHE_INPUT_MISMATCH`: build cache does not match lockfile hash.

These codes are illustrative; organizations should standardize an error taxonomy and remediation guide.

## 18. Test Reports, Feedback, and Experience Quality

A good pipeline reports more than pass/fail. Developers need to know **which change broke, where, how to reproduce it, and who owns the failing dependency**.

### 18.1. Outputs to Publish

- JUnit or test report formats supported by CI and IDEs.
- Coverage per module/package.
- Lint/typecheck diagnostics.
- Build logs and artifact metadata.
- Flaky test history.
- Dependency and test environment versions.
- Provisioning/cleanup status for integration tests.
- Links to commits, workflow runs, and owners.

Never upload secrets, production data, or raw environment dumps into artifacts.

### 18.2. Feedback Latency

| Feedback Type | Illustrative Design Target | Where It Runs |
|---|---|---|
| Format / lint file | Near-instant | IDE / pre-commit |
| Typecheck / module | Seconds to a few minutes depending on repo | IDE / local |
| Focused unit tests | Typically under a few minutes | Local / CI |
| Component / integration | A few minutes with isolated dependencies | Local / CI |
| Full regression / E2E | Longer, queued | CI / preview |
| Security / provenance gates | Per risk and release policy | CI / release |

These are **design targets**, not universal SLAs. Large monorepos may require test sharding, selective execution, and remote caching. What matters is fast feedback for common edits and predictable full-pipeline runtimes.

### 18.3. Fairly Classifying Flaky Tests

Never blame developers when pipelines fail from shared test-service outages. CI must distinguish product test failures, test-infrastructure/provisioning failures, runner/capacity failures, policy/permission failures, and flaky tests.

When quarantining a test, assign an owner, issue, deadline, and justification; never turn quarantine into a permanent graveyard for broken required checks.

## 19. Security and Supply Chain in Build/Test Workflows

Build/test parity must align with security controls:
- Dependencies from approved registries with verified lockfiles and integrity.
- Per-job/repo/environment CI tokens with tight TTLs and scopes.
- Untrusted PRs blocked from release secrets.
- Caches separated by trust tier with verified integrity.
- Build artifacts bound to commit/toolchain/dependency metadata.
- Images/base images scanned and patched per policy.
- Synthetic or classification-compliant sandbox test data.
- Redacted logs and reports.
- Privileged publish/sign/deploy steps separated from arbitrary workspace code.

**A reproducible build is not automatically a secure build**: a pinned malicious dependency still reproduces faithfully. Pair reproducibility with integrity/provenance, reviews, vulnerability policies, and execution least privilege.

## 20. Operating Workflows as a Platform Product

### 20.1. Responsibilities

| Team | Responsibility |
|---|---|
| Platform Developer Experience | Templates, Dev Containers, command contracts, docs, doctor, IDE integration |
| Build/CI Platform | Runner images, pipeline orchestration, caches, artifact storage, queues |
| Service owner | Build scripts, test strategy, fixtures, schemas/contracts |
| Security / Supply chain | Dependency policies, secrets, provenance, artifact gates |
| SRE / Infrastructure | Dependency sandboxes, networking, capacity, observability |
| Developer | Run standard commands, maintain tests, report issues with run IDs |

### 20.2. Versioning and Migrations

- Version development profiles, base images, and workflow contracts.
- Publish changelogs and compatibility matrices.
- Give projects clear, time-bound migration windows.
- Support rollbacks when toolchain updates break builds.
- Roll out local/remote/CI updates together or declare compatibility windows clearly.
- Never silently swap `latest` image tags and leave developers to debug surprises.

### 20.3. Template Lifecycle

New templates should include bootstrap and smoke-test commands; sample unit/integration tests; dependency provisioning; CI pipelines invoking identical commands; versioned toolchains/lockfiles; README/task docs; owner/support routes; and metrics for onboarding time and failures.

Test every template update by generating a fresh sample project—not solely by running tests inside the template repository itself.

## 21. KPIs for Measuring Parity and Developer Experience

| KPI | Suggested Definition | Meaning |
|---|---|---|
| **Time to first successful build** | From opening project to first passing build | Onboarding speed |
| **Time to first successful test** | From opening project to first passing test | Testability |
| **Local/CI parity failure rate** | CI failures caused by local/CI env/toolchain/config differences / total classified CI failures | Environment divergence |
| **Bootstrap success rate** | Completed bootstraps / total valid bootstrap attempts | Setup quality |
| **Build reproducibility rate** | Repeated builds with same inputs meeting equivalence criteria / attempts | Reproducibility |
| **Test flakiness rate** | Unstable tests / total test executions or test cases as defined | Reliability |
| **Feedback latency P50/P95** | From command/test start to actionable results | Inner-loop speed |
| **CI queue time** | From job accepted to job started | Capacity and scheduling |
| **Integration environment readiness** | Test dependencies ready on time / total requests | Sandbox quality |
| **Cache hit ratio** | Cache hits / valid cache lookups | Cache effectiveness |
| **Artifact traceability** | Artifacts carrying source/toolchain/provenance metadata / in-scope artifacts | Supply chain |
| **Developer task completion** | Build/test/debug tasks completed / attempted | Real value |

### 21.1. Parity Failure Rate Example

Suppose a month sees 200 classified CI failures:
- 30 caused by toolchain or local/CI environment mismatches.
- 20 caused by product/test assertions.
- 15 caused by dependency provisioning.
- 10 caused by capacity.
- 125 other failures.

~~~text
Local/CI parity failure rate = 30 / 200 × 100% = 15%
Dependency provisioning failures = 15 / 200 × 100% = 7.5%
Capacity failures = 10 / 200 × 100% = 5%
~~~

Numbers are illustrative only. The denominator is **classified CI failures**, not total CI runs. Maintain a consistent taxonomy and never misclassify product bugs as parity failures to flatter KPIs.

### 21.2. Slice to Find Root Causes

Slice by project type, runtime version, OS/architecture, local/remote/CI, profile revision, test tier, dependency type, and cache hit/miss. A fast P50 feedback time can mask severe P95 tail latency in monorepos or remote regions; track percentiles alongside task success.

## 22. Rollout Roadmap in an Internal Developer Platform

1. **Survey current journeys:** local commands, CI, setup tickets, test flakiness, environment errors, and feedback times.
2. **Standardize the build/test contract:** toolchains, scripts, dependencies, env, migrations, fixtures, artifacts, and supported matrix.
3. **Build one golden path:** Dev Container or local profile, Compose/ephemeral dependencies, doctor, and command entrypoints.
4. **Align CI:** call the same scripts, pin runners/toolchains, lock dependencies, and separate untrusted/trusted jobs.
5. **Structure test tiers:** risk-based unit/component/integration/contract/E2E with fixtures and cleanup.
6. **Optimize feedback:** selective testing, IDE tasks, test reports, local caching, and secure remote caching.
7. **Standardize artifacts:** commit, toolchain, lock hash, test results, digest, and provenance.
8. **Add observability:** separate product, environment, provisioning, capacity, policy, and flaky errors.
9. **Integrate into catalog/templates:** owners, commands, dependency profiles, support matrix, and runbooks.
10. **Measure and improve:** first build/test, parity failures, P95 feedback, flakiness, task completion, and support tickets.

### 22.1. A Useful MVP

An MVP can start with one common project type (e.g., Node API); one pinned toolchain version and lockfile; `make doctor`, `make bootstrap`, `make test-unit`, `make test-integration`, and `make build`; local Compose or managed ephemeral PostgreSQL with migrations/fixtures; a supported Dev Container/remote profile; CI invoking the same command scripts; clear test reports and error codes; and a dashboard tracking time-to-first-test and CI parity failures.

Do not migrate every project to hermetic builds or remote execution on day one. Start with **one reliable end-to-end build/test path**, then expand on evidence.

## 23. Case Study Exercise: Aligning Build/Test Experience for checkout-api

**Context:** A company has 100 developers across a TypeScript checkout-api, a Java worker, and a Python data service. Developers use Windows/WSL2, macOS ARM64, and Linux. CI uses Linux amd64 runners. checkout-api needs PostgreSQL, Redis, and a message broker for integration tests.

Current state:
- Local Node is 20 or 22 depending on the laptop; CI runs Node 22.
- Some developers use npm, others use pnpm.
- CI installs dependencies without a frozen lockfile.
- Unit tests run locally in 45 seconds yet take 8 minutes in CI.
- Integration tests hit a shared database and occasionally fail from another team's data.
- Rerunning failed tests often turns them green.
- Build caches are shared between PRs and protected branches.
- The README says `npm test`, the Makefile runs `pnpm test`, and CI runs a separate command.
- Developers do not know which tests need a real DB versus mocks.

### Requirements

1. **Build/test contract:** define toolchain, package manager, commands, and required dependencies.
2. **Inner/outer loop:** choose checks for file save, pre-commit, PR, and release.
3. **Dependency pinning:** propose how to govern Node, pnpm, lockfiles, base images, and OS packages.
4. **Reproducibility:** list inputs that must be fixed to reproduce builds/tests.
5. **Test strategy:** classify unit, component, integration, contract, and E2E tests; explain which need real DB/Redis/broker.
6. **Data isolation:** design per-test schemas or ephemeral databases, migrations, and fixtures.
7. **Parallelization:** address race conditions, unique resource IDs, queue names, ports, and cleanup.
8. **CI parity:** update workflows so CI calls identical scripts and surfaces locally reproducible failures.
9. **Cache safety:** separate untrusted PR and trusted release caches; select cache key inputs.
10. **Cross-platform:** address macOS ARM64 and Windows/WSL2 versus Linux amd64.
11. **Debugging:** define a workflow when CI fails while local passes.
12. **Metrics:** select three feedback/DX KPIs and three reliability/parity KPIs; define denominators.
13. **Rollout:** plan a single-service pilot expanding to Java and Python.

### Solution Hints

Pick one supported Node version and pnpm version, commit the lockfile, and run frozen installs in CI. Create standard scripts for lint/typecheck/unit/integration/build with a Makefile as a thin wrapper. Unit tests use fakes; integration tests provision PostgreSQL/Redis/broker isolated by run ID, apply migrations, and load fixtures. CI calls the same command scripts while orchestrating ephemeral services and uploading reports.

Separate PR caches from protected release caches, keyed by lockfile, toolchain, OS, architecture, and build inputs. For native modules, run an amd64/arm64 test matrix if supported. When CI fails, check out the exact commit, verify toolchain and dependencies, run the exact CI command/seed/profile, and classify product, environment, dependency, cache, or flaky errors.

### Evaluation Criteria

| Criterion | Passes When |
|---|---|
| **Single source of truth** | README, local, and CI share one command contract |
| **Toolchain parity** | Runtime, package manager, lockfile, and images are controlled |
| **Test isolation** | No shared mutable data across test runs |
| **Feedback design** | Fast inner loop, thorough outer loop |
| **Reproducibility** | Captures source/toolchain/dependency/test metadata |
| **Cache correctness** | Cache keys include all inputs and separate trust tiers |
| **Cross-platform** | Clear supported matrix with differences tested |
| **Debuggability** | Specific CI reports, logs, run IDs, and remediation |

## 24. Self-Check Questions

1. How does build/test parity differ from running everything on the exact same machine?
2. Why can local and CI provision dependencies differently while maintaining parity?
3. How do the goals of the inner loop and outer loop differ?
4. Why should CI invoke the repository's own command scripts?
5. What does a lockfile guarantee, and what does it not guarantee?
6. How does a reproducible build differ from a hermetic build?
7. Which inputs must be recorded to reproduce an artifact?
8. Why is pinning an image version without security patching still risky?
9. How do unit, component, and integration tests differ?
10. When is a real DB needed instead of mocks?
11. Why does `pg_isready` not prove migrations and fixtures are ready?
12. How do you isolate parallel tests sharing a database or queue?
13. What problems can test retries mask?
14. Why must provisioning timeouts be separated from test-case timeouts?
15. What bugs occur if a cache key omits the toolchain version?
16. Why should untrusted PRs never write caches consumed by release jobs?
17. What metadata does an artifact need to trace back to source and build inputs?
18. How do you reproduce a CI failure locally without copying production secrets?
19. Which differences between ARM64 and amd64 can affect native dependencies?
20. When does selective testing risk skipping needed tests?
21. What roles do IDE tasks and the service catalog play in the build/test experience?
22. Why must test reports distinguish product failures from infrastructure failures?
23. Which KPI tracks parity failure rates, and what should its denominator be?
24. How do you optimize feedback latency without hiding integration risk?
25. Does a green pipeline prove an artifact is secure? Why or why not?

## Reference Glossary

| Term | Meaning |
|---|---|
| **Build/test parity** | Compatibility of builds and tests across environments |
| **Inner loop** | Short feedback cycle while developers write and test code |
| **Outer loop** | Broader verification pipeline such as CI/release |
| **Reproducible build** | Build reproducible from defined inputs |
| **Hermetic build** | Build constraining inputs and blocking undeclared external dependencies |
| **Lockfile** | Record of the resolved dependency graph and specific versions |
| **Fixture** | Structured data used for testing |
| **Ephemeral dependency** | Dependency provisioned specifically for and cleaned up after a test/job |
| **Test flakiness** | Tests yielding inconsistent results under identical expected conditions |
| **Build cache** | Stored outputs/inputs to avoid redoing identical work |
| **Artifact provenance** | Metadata tracing artifact origin and build process |
| **Selective testing** | Running only tests affected per impact/dependency graphs |
| **Feedback latency** | Time from an action to useful feedback |
| **Test isolation** | Preventing test runs from mutating each other's state |
| **Golden path** | Platform-supported standardized workflow |

## Conclusion

**Keeping the development experience compatible with build and test workflows** requires a shared contract for **toolchains, dependencies, commands, configurations, data, test tiers, and artifacts** across local, Dev Containers, remote workspaces, and CI. Reproducibility, lockfiles, fixtures, ephemeral dependencies, cache correctness, and test isolation reduce environment differences; the inner loop provides rapid feedback, while the outer loop verifies thoroughly before release.

In an **Internal Developer Platform**, embed this capability into templates, development profiles, the service catalog, IDE tasks, self-service dependency provisioning, and CI integration. Developers must know how to bootstrap, run the right tests, reproduce CI failures, and interpret contextual results. The platform team must measure **time-to-first-build/test, feedback latency, parity failures, flakiness, and task completion**—eliminating guesswork and environment debugging so engineers can ship product changes on reliable builds and tests.
