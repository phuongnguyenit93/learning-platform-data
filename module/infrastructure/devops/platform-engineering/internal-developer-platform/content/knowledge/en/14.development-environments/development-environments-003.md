# Reproducing Development Environments from Versioned Configuration

## Learning Objectives

After this lesson, you can:

1. Explain what a **reproducible development environment** is, how it differs from keeping only an installation README, and how it differs from a **hermetic build** or bit-for-bit identical build outputs.
2. Identify the components that must be **declared, version-locked, and stored in source control**: runtime, build tools, package dependencies, container images, supporting services, and standard scripts.
3. Build an example environment using **Dev Containers, Docker Compose, manifests, and lockfiles** as a starting point for local or remote workspaces.
4. Design **bootstrap, doctor, reset, rebuild, and upgrade** workflows while separating reproducible configuration from state/credentials that do not belong in Git.
5. Align behavior across **local development, remote workspaces, and CI** through tool contracts, synthetic fixtures, and acceptance tests.
6. Implement guardrails against environment drift and supply-chain risks; measure **time to ready, bootstrap success, parity failures**, and Developer Experience in an Internal Developer Platform (IDP).

## 1. Why "Follow the README Setup" Usually Fails to Reproduce

A new developer starts working on `checkout-api`. The README says "install Node.js, PostgreSQL, and run install." Engineer A uses Node.js 20 and pnpm, Engineer B uses Node.js 22 and npm, CI runs a different image, and each laptop's database has different extensions and sample data. Given the same source code, build and test results diverge:

- A newly published dependency alters the package tree even though the repository did not change.
- A different OS pulls different native binaries; code passes on Linux yet fails on macOS ARM64.
- Running the install command unexpectedly modifies the lockfile.
- The local database is missing migrations or holds schema leftovers from an earlier experiment.
- Local formatters or linters run at different versions than CI.
- The developer installs the runtime but lacks credentials for the internal registry.

A **reproducible environment** is a contract enabling a user to start from **the same source revision and controlled set of inputs**, follow documented steps, and reach a **defined usable state**. This does not require every machine to run the same OS or produce identical bits on every build; it requires explicitly stating **supported scope, what is locked, what must be supplied externally, and how success is verified**.

This topic belongs to the **Development Environments** chapter of the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module. The module designs the Internal Developer Platform as an **internal product**, where developers create services, provision resources, and deploy along golden paths—combining the service catalog, templates, self-service APIs, guardrails, operations, and Developer Experience measurement. A reproducible environment turns the promise "pick template → open repo → run it → edit and test → pass CI" into a verifiable workflow instead of relying on one colleague's machine and memory.

## 2. Reproducibility to What Degree? Distinguishing the Goals

| Concept | What It Promises | What It Does Not Automatically Guarantee |
|---|---|---|
| **Repeatable setup** | Reruns defined setup without errors or out-of-scope side effects | That dependencies resolve to identical versions if fetched fresh |
| **Reproducible environment** | Given versioned inputs and declared host scope, toolchain/dependencies and checks pass as expected | Bit-for-bit identical build output across every OS |
| **Deterministic build** | Under the same controlled conditions, build output is consistent | Absence of network calls, system clock, or external data |
| **Hermetic build** | Build inputs are declared and isolated, limiting external environment reliance | Absolute security or full reproduction of runtime services |
| **Bit-for-bit reproducible artifact** | Identical inputs yield artifacts with matching bytes/hashes | Achievable across all compilers, archive metadata, or toolchains |
| **Portable development workflow** | Same commands and workflow across local and remote within supported scope | Identical performance, networking, and resources across devices |

For example, when two developers share the same **Node major/minor, pnpm, and lockfile**, they can install the same package graph. However, native addons, CPU architecture, network conditions, and test data can still cause differing outcomes. To raise reproducibility, specify exact **inputs, platforms, and verification checks** rather than merely saying "we used Docker."

### 2.1. Reproducibility Must Be Measured by Tasks

A practical acceptance checklist for `checkout-api`:

1. Open source at a known commit on a supported host.
2. Install toolchains and dependencies **without modifying the lockfile**.
3. Start development PostgreSQL with schema from migrations and synthetic fixtures.
4. Pass linter, unit tests, and integration smoke tests.
5. Start the API and receive a response from a local health/test endpoint.
6. Open a pull request so CI runs the same test/build contract.

**Observable outcomes** prove an environment is task-ready—not whether a container started or a terminal opened.

## 3. Input Layers That Must Be Versioned

A project usually requires multiple configuration layers. Pinning only the runtime while leaving the package manager or base image unpinned still allows environment drift.

| Layer | Example Inputs | Where Maintained | Required Controls |
|---|---|---|---|
| **Source** | Git commit, branch, monorepo subpath | SCM | Authoritative SHA/ref, access controls |
| **Runtime** | JDK, Node.js, Python, Go | Toolchain manifest / image | Clear version policy, drift detection |
| **Build tool** | Gradle Wrapper, Maven Wrapper, pnpm, uv | Repository + platform profile | Verified wrapper or version pin |
| **Direct dependencies** | Libraries/frameworks in manifest | Package manifest | Reviewed constraints |
| **Transitive dependencies** | Entire dependency tree | Lockfile, integrity/checksums | Frozen installs in CI and local |
| **OS packages / binaries** | Compilers, libc, shells, C libraries | Dev image/Dockerfile/Nix manifest | Image digest/derivation, trusted sources |
| **Container base image** | Dev image, service image | Dockerfile/profile | Version/digest selection, update process |
| **Development services** | PostgreSQL, Redis, message broker | Compose, scripts, ephemeral sandbox | Image version, schema migrations, data fixtures |
| **Editor defaults** | EditorConfig, extensions, formatters | Repository or profile | Shared formatter/test contract |
| **Commands** | setup, doctor, test, build, reset | Scripts/Makefile/task runner | Stable entrypoints and clear exit codes |
| **CI agreement** | Runner image, tool versions, test sequence | CI workflow/runner config | Verified against the same source of truth |
| **Access policy** | Registry/SCM authorization, sandbox quotas | IAM, policy service | Identity-based permissions, no secrets in Git |

**Not everything has to live in one file.** A Dockerfile manages the OS/toolchain image; the package manager resolves libraries; Compose describes services; migration scripts handle schema. Reproducibility comes from **verifiable relationships among files** and a clear contract, not from creating one giant YAML file containing every setting.

### 3.1. Declaring, Locking, and Verifying Are Three Separate Steps

- **Declare:** the manifest states "requires package X within a constraint."
- **Lock:** the lockfile or digest fixes the resolved selection.
- **Verify:** install, build, test, and inspect actual sources/correctness.

For example, a `package.json` with `^5.0.0` does not lock transitive dependencies. Committing `pnpm-lock.yaml` and installing in frozen mode controls resolution, yet you still need trusted registries, architecture support, and security checks.

### 3.2. Data That Should Not Be Versioned Like Source Code

- Tokens, passwords, private certificate keys, cloud credentials, and per-user secrets.
- Production data, PII, or access-restricted datasets.
- Caches, `node_modules`, local virtualenvs, build directories, and continuously changing logs.
- Running container/VM state, dynamic IPs, or environment-specific private addresses.
- Test database snapshots containing arbitrary data from one engineer's machine.

Instead, version **schemas and variable names**, safe fixture data, secret-delivery mechanisms, state-generation tools, and retention/cleanup rules.

## 4. Defining a "Development Environment Contract" for the IDP

Before choosing Dev Containers or Nix, the platform team needs a contract for each **project type**.

| Contract Component | Question |
|---|---|
| Project/profile ID | Is this a TypeScript API, Java worker, Python service, or IaC project? |
| Source inputs | Which repository, subpath, and commit/ref are the inputs? |
| Supported platforms | Are Linux x86_64, macOS ARM64, Windows/WSL2, and remote Linux supported? |
| Toolchain | Which runtime and package/build manager are used, and how are they pinned? |
| Dependencies | What are the lockfile, package registry, OS libs, and security policy? |
| Services | Which DB/queue/emulator, version, port, dataset/schema, and readiness apply? |
| Bootstrap | What command initializes the environment, and is it idempotent? |
| Daily commands | What do run, test, test-int, lint, build, doctor, and reset do? |
| Secrets | Who issues them, with what TTL and scope, where are they injected, and how are they revoked? |
| Resource needs | What CPU, RAM, disk, architecture, GPU, and network are needed? |
| State policy | What is persistent vs. ephemeral, and what are backup/restore and reset scopes? |
| Success criteria | When can a developer start editing code and running tests? |
| Support & lifecycle | Who maintains and updates the profile, fixes drift, and handles exceptions? |

In an IDP, project templates can include a **profile reference**. The service catalog tracks links to the repo, owner, docs, and supported environments; the self-service API provisions remote workspaces or sandbox resources when needed. However, a profile only describes **the development environment**—it never grants production permissions automatically.

### 4.1. Platform-Level Profile Example

This is **custom organization-designed YAML**, not a built-in Backstage, Dev Containers, or Kubernetes schema:

~~~yaml
apiVersion: platform.example/v1
kind: DevelopmentEnvironmentProfile
metadata:
  name: node-api
  version: "2026.12"
spec:
  projectType: backend-api
  owner: group:default/platform-developer-experience
  toolchain:
    runtime: nodejs
    policyChannel: organization-approved-node-lts
    packageManager: pnpm
    lockfileRequired: true
  workspace:
    localContainerSupported: true
    remoteSupported: true
    supportedArchitectures:
      - linux-amd64
      - linux-arm64
  commands:
    setup: pnpm install --frozen-lockfile
    test: pnpm test
    build: pnpm build
  services:
    - postgres
  security:
    approvedRegistriesOnly: true
    productionSecretsForbidden: true
  docs: https://example.org/platform/node-api-profile
~~~

Profile names and values are examples only. Actual tooling must be integrated separately to parse this YAML and enforce policies; simply placing it in a repository **does not install Node, pnpm, or Docker**.

## 5. A Reproducible Sample Repository

Consider a hypothetical TypeScript API with local PostgreSQL. Minimal structure:

~~~text
checkout-api/
  .devcontainer/
    devcontainer.json
    Dockerfile
  compose.dev.yaml
  package.json
  pnpm-lock.yaml          # generated by pnpm, committed intact
  .env.example            # contains non-secret development values only
  .gitignore
  .editorconfig
  src/
  tests/
  db/
    migrations/
    fixtures/
  scripts/
    doctor.sh
    bootstrap.sh
  README.md
~~~

Key point: **the Dockerfile/Dev Container, Compose file, package manifest, lockfile, migrations, fixtures, and scripts live in the same Git revision**. Anyone checking out that commit inspects the exact environment contract as of when the code was written. Files must have active maintainers—never assume an initial template guarantees all future updates.

### 5.1. Dockerfile for the Development Toolchain

~~~dockerfile
# .devcontainer/Dockerfile
# Tag is illustrative only. In real use, verify base image,
# publisher, architecture, and consider digest pinning.
FROM mcr.microsoft.com/devcontainers/typescript-node:1-22-bookworm

# Never bake passwords, access tokens, or production data into the image.
# Additional tools must come from trusted sources, verify checksums,
# and be version-managed if they affect reproducibility.
~~~

This is a **development image**, not necessarily identical to the production runtime image. It can contain debuggers, test runners, CLIs, and developer shells, whereas production images should be minimal with tighter privileges.

**Note:** an image tag is not an immutable lock; a registry can change what a tag points to. Pinning by platform-appropriate digest fixes image content, provided you pair it with a periodic upgrade mechanism so vulnerable base images do not linger.

### 5.2. Compose for Supporting Services

~~~yaml
# compose.dev.yaml - local/dev only
services:
  app:
    build:
      context: .
      dockerfile: .devcontainer/Dockerfile
    command: sleep infinity
    volumes:
      - .:/workspace:cached
    working_dir: /workspace
    depends_on:
      postgres:
        condition: service_healthy
    environment:
      DATABASE_URL: postgresql://app_local:local_only@postgres:5432/app_local

  postgres:
    image: postgres:16.6
    environment:
      POSTGRES_DB: app_local
      POSTGRES_USER: app_local
      POSTGRES_PASSWORD: local_only
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app_local -d app_local"]
      interval: 5s
      timeout: 3s
      retries: 12
    volumes:
      - pg_dev:/var/lib/postgresql/data

volumes:
  pg_dev:
~~~

This example uses a **fixed password strictly for a local development database**—never reuse it in staging, production, or shared systems. Postgres exposes no host port here; the app inside Compose connects via the service name `postgres`. If the host needs access, bind a dedicated port to localhost only per policy.

Example versions illustrate structure only; they **do not certify current support or security**. Teams must check registries, multi-architecture support, and patch cycles before adopting them.

### 5.3. Dev Container Pointing to the Same Compose Configuration

~~~json
{
  "name": "checkout-api-dev",
  "dockerComposeFile": ["../compose.dev.yaml"],
  "service": "app",
  "workspaceFolder": "/workspace",
  "shutdownAction": "stopCompose",
  "postCreateCommand": "corepack enable && pnpm install --frozen-lockfile",
  "customizations": {
    "vscode": {
      "extensions": ["dbaeumer.vscode-eslint"]
    }
  }
}
~~~

`.devcontainer/devcontainer.json` describes **how Dev Container-compatible tools launch the app service**; by itself it does not prove setup is ready. `postCreateCommand` should be idempotent and write no secrets. Verify that the runtime/base image includes Corepack or an approved package-manager install path, and that the package manager version matches the manifest.

If the Dev Container runs in a remote workspace, `dockerComposeFile` and container-engine access depend on the remote host environment. Never assume a remote cluster allows mounting the host Docker socket, running privileged containers, or Docker-in-Docker.

### 5.4. Package Manifest and Run Commands

An abbreviated `package.json`:

~~~json
{
  "name": "checkout-api",
  "private": true,
  "version": "0.1.0",
  "type": "module",
  "packageManager": "pnpm@9.15.4",
  "engines": {
    "node": ">=22 <23"
  },
  "scripts": {
    "dev": "tsx watch src/main.ts",
    "test": "vitest run",
    "build": "tsc -p tsconfig.json",
    "lint": "eslint ."
  },
  "dependencies": {
    "fastify": "5.2.0"
  },
  "devDependencies": {
    "typescript": "5.7.2",
    "tsx": "4.19.2",
    "vitest": "2.1.8",
    "eslint": "9.17.0"
  }
}
~~~

Version numbers are **illustrative data only**, not upgrade recommendations or guarantees of mutual package compatibility. A full real-world repo also needs source code, TypeScript/ESLint configs, a test suite, and a lockfile produced from verified dependency resolution.

**Never hand-write `pnpm-lock.yaml` in documentation.** Lockfiles must be generated/updated by the package manager, reviewed in PRs, and committed alongside the manifest. For repos using `packageManager`, verify the active package manager version; `engines` specifies a supported range rather than forcing a single host Node patch version.

### 5.5. Reproducing from Versioned Source

Assuming source is checked out and container engine / Dev Container requirements are met:

~~~bash
# At repository root: check commit and file status
git status --short
git rev-parse HEAD

# If not using an IDE Dev Container, Compose can be run directly
docker compose -f compose.dev.yaml build
docker compose -f compose.dev.yaml up -d

# Inside the app container, at /workspace, once pnpm is ready
pnpm install --frozen-lockfile
pnpm test
pnpm build
~~~

Installing dependencies inside the container must run **inside the app service**; use `docker compose -f compose.dev.yaml exec app ...` when not attaching via a Dev Container. `git status` reveals modified files, but does not replace recording the **commit SHA, image digest, toolchain version, and lockfile hash** in bug reports.

To initialize the database properly, the project also needs **migrations and fixtures**:

~~~text
Bootstrap order (example):
  1. Resolve toolchain and lockfile
  2. Create/start local DB
  3. Wait for DB readiness
  4. Apply versioned migrations
  5. Load synthetic fixtures into local DB
  6. Run doctor + smoke tests
  7. Start API and test local endpoint
~~~

Steps 4–7 must be implemented by actual scripts and application code; Docker Compose and the JSON above **do not automatically run migrations, seed data, run tests, or start the API**. This contract clarifies what configuration covers and what the project must supply.

## 6. Lockfiles Across Ecosystems: Same Goal, Different Mechanics

No single lockfile format fits every stack. Golden paths should define rules per **project type**.

| Stack | Common Files and Mechanisms | What CI Must Check |
|---|---|---|
| Node.js + pnpm | `package.json`, `pnpm-lock.yaml`, `packageManager` | Frozen install, manifest/lock sync, supported runtime |
| Node.js + npm | `package-lock.json` and `npm ci` | No mixed lockfiles from multiple package managers |
| Python + uv | `pyproject.toml`, `uv.lock`, `uv sync --frozen` | Interpreter/platform, package index, and lock consistency |
| Python + pip-tools | `requirements.in` → hashed/versioned requirements | Install exact hashed dependencies per workflow |
| Java + Gradle | Gradle Wrapper, Java toolchain, optional dependency locking | Verified wrapper, committed lock state, build/test |
| Java + Maven | Maven Wrapper, BOM/dependency management, plugin versions | Effective POM and policy-compliant resolution |
| Go | `go.mod`, `go.sum`, toolchain policy | Module graph and checksums, approved toolchain |
| Rust | `Cargo.toml`, `Cargo.lock`, optional rust-toolchain | Toolchain, locked build, correct features/targets |
| Terraform/OpenTofu | CLI version, required_providers, provider lockfile | Init/validate with readonly lock, target/provider checksums |
| Containers | Dockerfile, base image digest, registry policy | Build inputs, image provenance, architecture, and scanning |

**Accuracy notes:** `go.sum` primarily stores checksums for module verification rather than acting as a complete snapshot like Node lockfiles. `Cargo.lock` is normally committed for applications and follows different conventions for libraries. Gradle Wrapper locks the Gradle version, **not dependency resolution**. IaC plans can still depend on external cloud state even when provider versions are locked.

### 6.1. Java: Wrapper, Toolchain, and Dependency Lock Are Three Layers

~~~kotlin
// build.gradle.kts - illustrative, not a complete project build
plugins {
    java
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(21))
    }
}

repositories {
    mavenCentral()
}

dependencyLocking {
    lockAllConfigurations()
}

tasks.test {
    useJUnitPlatform()
}
~~~

- **Gradle Wrapper:** the repository controls the Gradle version used instead of relying on a global Gradle install.
- **Java toolchain:** controls the JDK used for compilation/testing per configuration; the JVM executing Gradle must still be compatible with that Gradle version.
- **Dependency locking:** locks resolution outputs when configured and once lock state is generated/committed; enabling one block does not lock anything automatically.

Local and CI should invoke the same wrapper and verify JDK/toolchain alignment. Newer JDKs may require upgrading Gradle or plugins, so upgrade workflows must run service tests.

### 6.2. Python: Interpreter, Packages, and Native Wheels

~~~toml
# pyproject.toml - illustrative
[project]
name = "reporting-api"
version = "0.1.0"
requires-python = ">=3.12,<3.13"
dependencies = [
  "fastapi==0.115.6",
  "uvicorn==0.34.0"
]

[dependency-groups]
dev = ["pytest==8.3.4"]
~~~

A tool like uv can generate a lockfile to freeze resolved dependencies, yet interpreter/ABI, platform wheels, native libraries, and package indexes still require governance. Never use a `requirements.txt` that only pins top-level packages and claim the entire dependency tree is locked.

### 6.3. IaC: Provider Locks Do Not Lock Cloud State

~~~hcl
terraform {
  required_version = "~> 1.9.0"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}
~~~

Commit `.terraform.lock.hcl` per policy, verify `init -lockfile=readonly` in pipelines where appropriate, and restrict plan/apply permissions. Version constraints in the example are for syntax learning only. Even with fixed CLI and providers, **plans still depend on the state backend, provider APIs, IAM permissions, and live resources**; never call that a hermetic build.

## 7. Choosing Environment Declaration Tools: Trade-offs to Publish

| Approach | Benefits | Limitations | Best Fit When |
|---|---|---|---|
| **Version manager + scripts** | Lightweight, runs natively, leverages IDE/OS | Host and native-library differences | Frontend, lightweight apps, offline work |
| **Dev Containers + Dockerfile** | Packages toolchain and OS libs | Needs container engine, storage, network; bind-mount quirks | Multi-OS backends and onboarding |
| **Compose + Dev Container** | Aligns app container with local DB/queue | Higher resource use, volume/network management | APIs needing integration dependencies |
| **Nix / declarative toolchain** | Declares tools and dependencies via derivations/locks | Learning curve and ecosystem integration complexity | Teams needing strict toolchain control |
| **Bazel/Pants-like build orchestration** | Explicit build graph/cache, potentially hermetic when configured | Rule and toolchain standardization cost | Large monorepos with complex builds |
| **Remote workspace image/profile** | Centralized host config, high resources, data control | Gateways, storage, quotas, cost, permissions, network | Low-spec devices, restricted data, monorepos |

**Tools are not the end goal.** A Dev Container lacking lockfiles and validation scripts can be less reproducible than a tightly locked native environment. A Nix flake does not guarantee runtime application and data isolation if the code still hits external APIs.

### 7.1. Never Maintain Two Sources of Truth Between CI and Local

Suppose a repo has:

- A version manager file specifying Node 22.
- A Dev Container using a Node 20 base image.
- CI running Node 24.
- `packageManager` requiring pnpm 9 while the runner invokes pnpm 10.

Every file formally "has a version," yet the system is **inconsistent**. Pick a **primary source** and add CI checks to catch drift: local runtimes lie within the support matrix, images/profiles match requirements, and CI installs from the same lockfile.

Environments do not need identical OS packages everywhere: local, CI, and production have different responsibilities. The goal is **matching the inputs that govern the test/build contract** and documenting intentional differences.

## 8. An End-to-End Reproducible Workflow

The platform can treat environment setup as a **controlled workflow** with inputs, checkpoints, outputs, and retry support.

~~~mermaid
flowchart TD
    A["Repository + Commit SHA"] --> B["Read profile/manifest and policy"]
    B --> C{"Platform/permissions valid?"}
    C -->|No| D["Explain restriction or suggest another profile"]
    C -->|Yes| E["Fetch toolchain/image from approved source"]
    E --> F["Install dependencies from lockfile"]
    F --> G["Provision dev services + fixtures/migrations"]
    G --> H["Doctor: runtime, registry, network, state"]
    H --> I{"Smoke/unit tests pass?"}
    I -->|No| J["Report root cause and retryable step"]
    J --> H
    I -->|Yes| K["Environment READY for defined tasks"]
    K --> L["Code / Debug / PR / CI"]
~~~

The contract must distinguish **tools provisioned** from **ready**. A running container, pulled image, or populated environment variables do not guarantee tests will pass. `READY` status must rest on profile-appropriate verification checks.

### 8.1. Four Setup Phases and Why They Must Be Separated

**Resolve:** check runtime versions, architecture, lockfiles, and artifact sources. Unsatisfiable version requirements are caught here.

**Provision:** create/allocate toolchains, networks, workspace volumes, or database sandboxes. Every new resource gets an owner, ID, quota, and lifecycle; retries must not create duplicates.

**Initialize:** download dependencies, apply migrations, seed fixtures, and run safe configuration commands. Commands with side effects need checkpoints or safe re-entry conditions.

**Validate:** run doctor, linters, unit/integration smoke tests, and endpoint checks. On failure, display the root cause, source revision, secret-redacted logs, and remediation steps.

### 8.2. Idempotency Does Not Mean "Run Blindly Forever"

A good `setup` strives to avoid unexpected side effects on a second run. Still:

- `pnpm install --frozen-lockfile` may reuse caches without introducing new dependency versions.
- Database migrations should use a migration tool with history tracking and proper transactions/locks.
- Fixtures need stable keys, dev namespaces, or controlled resets to avoid duplicate inserts.
- Provisioning databases via a self-service API needs an **idempotency key** and existing-resource detection.
- Version upgrades can alter schemas, so they must never be treated as a "risk-free repeatable setup."

For data-wiping tasks, `reset` must define an explicit scope and prompt for confirmation. Never let `reset` wipe all Docker volumes on a machine or active team resources by default.

## 9. Managing Databases, Queues, and Stateful Dependencies

This area is often overlooked when people talk about "reproducing from a container." A fixed image version does not yield the **same database schema and dataset** if an existing volume holds stale data.

### 9.1. Reproducing Schemas and Sample Data

A safe strategy:

1. Define database services and versions in versioned configuration.
2. Run migrations stored in the repository in order with an applied-history table.
3. Load deterministic fixtures: stable IDs and sample values, avoiding current wall-clock time if tests depend on it.
4. Use only policy-approved synthetic/anonymized data.
5. Provide commands to initialize from an empty database and verify schema version.
6. Clean up dev/ephemeral resources by explicit ID without touching shared/prod data.

Illustrative test scenario:

~~~text
Given: an empty database in the dev sandbox
When:
  - migrations at the checked-out commit are applied
  - the versioned fixture loader runs
  - integration tests run per toolchain/lockfile
Then:
  - schema version matches expectations
  - sample data is complete and idempotent under policy
  - tests pass and test-environment cleanup runs independently
~~~

### 9.2. When to Use Containers, Emulators, or Remote Sandboxes?

| Option | Best Fit | Risks to Control |
|---|---|---|
| Local DB/queue containers | Common functional integration tests, isolated per developer | CPU/RAM, stale volume state, version/arch |
| Emulators/mocks | Fast offline tests without real cloud dependencies | Behavior can diverge from real managed services |
| Testcontainers / ephemeral services | Unit/integration tests spinning up/down deps per suite | Container permissions, image availability, CI resources |
| Remote dev sandboxes | Specialized managed DBs/queues, region-restricted data | Quotas, TTLs, IAM, network, and cost |
| Shared integration environments | Cross-service coordination testing when needed | Schema/data collisions, noisy neighbors, hard to reproduce |

**Do not equate running the same PostgreSQL version with having the same database state.** A persistent volume retains data across `docker compose down`, and upgrading the image version may not seamlessly match older on-disk data. Maintain migration/backup procedures for important databases and define clearly what may be deleted.

### 9.3. Test Data and System Clocks

Tests relying on time zones, random UUIDs, networks, third-party APIs, or parallel execution order can flake even with locked toolchains. You should:

- Use clock injection or fake time when testing time-sensitive logic.
- Use fixed random seeds in appropriate tests and log the seed on failure.
- Never assume ordering on queries lacking an explicit `ORDER BY`.
- Use mock/contract tests for external APIs; verify real compatibility separately in integration tests.
- Never use production credentials or PII data on laptops or CI.
- Separate **deterministic** test suites from performance benchmarks and live-network tests.

## 10. Secrets, Identity, and Runtime Configuration

A reproducible environment does not mean **everyone shares one credential**. Credentials depend on identity, context, and time, so they do not belong in source lockfiles.

### 10.1. Configuration and Secrets Are Two Different Categories

| Type | Where to Store | Examples |
|---|---|---|
| Public development setting | Git, `.env.example`, or profile | APP_PORT, LOG_LEVEL, local service names |
| Versions / policies | Profile registry, code, and CI | Runtime versions, registry allowlists |
| Personal secret | SSO / secret broker, credential manager | SCM tokens, private package registry tokens |
| Sandbox secret | Provisioning system, scoped with TTL | Sandbox database username/password |
| Production secret | Production secret manager / runtime IAM | Production database connections and service identities |
| Dynamic endpoint | Discovery / service binding | Sandbox host/port, workspace-specific URL |

Example format for `.env.example`:

~~~dotenv
APP_PORT=3000
DATABASE_HOST=postgres
DATABASE_PORT=5432
DATABASE_NAME=app_local
DATABASE_USER=app_local
DATABASE_PASSWORD=SET_USING_DEV_ONLY_MECHANISM
LOG_LEVEL=debug
~~~

**Never commit `.env` files with real secrets.** Development-only values in Compose apply strictly inside isolated machines/sandboxes; for remote workspaces or shared databases, issue least-privilege, revocable credentials through managed tools.

### 10.2. Security Invariants for Setup

- SSO and authorization are verified at source systems, not merely because a user can view the catalog.
- Remote workspaces and local tools request **dev-scoped** secrets only, never production credentials.
- Tokens must expire and support rotation/revocation; never write them into images, build logs, shell history, or Git.
- Images and toolchains come from approved registries; verify checksums or signatures per policy.
- Bootstrap scripts from unreviewed repos never execute with platform/control-plane administrator privileges.
- Proxies, certificates, and VPNs use trusted, supported installation paths.
- Never let `doctor` print secrets while checking permissions; verify credentials through safe operations.

### 10.3. Version "How to Request Access," Not Tokens

Repositories can store `docs/dev-access.md` or sandbox-request scripts documenting **required scopes**, endpoints, login paths, and permission verification. Actual secret issuance happens outside Git with auditing.

If a user lacks registry permissions, emit a clear error such as `REGISTRY_ACCESS_DENIED` with instructions to request access rather than suggesting borrowing a colleague's token.

## 11. Reproducing Local and Remote Workspaces from the Same Configuration

**Local reproducibility** and **remote reproducibility** share versioned inputs while differing in host conditions, storage, and permissions.

| Component | Local Native / Container | Remote Workspace |
|---|---|---|
| Source | Repo/commit checkout on laptop | Repo/commit checkout in workspace |
| Toolchain | Version manager or devcontainer image | Versioned workspace image/profile |
| Dependencies | Lockfile and approved registries | Lockfile + in-region registry/mirror |
| Credentials | Developer identity, local credential store | Workspace identity and session-scoped broker |
| Test services | Local container or dev sandbox | Sidecar / namespace / dedicated managed sandbox |
| Storage | Laptop disk / local volume | Policy-governed persistent volume or ephemeral workspace |
| IDE | Local editor | Browser / remote IDE / SSH via gateway |
| Consistency | Doctor + CI test contract | Provisioner + doctor + CI test contract |
| Reset/rebuild | On-device per scope | Via workspace API with checkpoints, retention, and audit |

### 11.1. Versioned Profiles Do Not Mean Storing Full Workspace Images in Git

Remote workspaces can be provisioned from a **profile version** pointing to an image digest in a registry. Git holds the configuration or profile reference and image-build pipelines; image layers live in the registry. Workspace instances have their own runtime state and volumes, which do not belong in Git.

A hypothetical IDP metadata record:

~~~json
{
  "workspaceId": "workspace-104",
  "catalogRef": "component:default/checkout-api",
  "repositoryId": "repo-415",
  "sourceRevision": "commit-abc123",
  "profileRef": "node-api@2026.12",
  "imageDigest": "sha256:example-digest-from-verified-registry",
  "target": "approved-dev-region",
  "state": "READY",
  "lastValidatedAt": "2026-12-01T09:00:00Z"
}
~~~

**This JSON illustrates a custom contract only**—the placeholder digest cannot pull a real image. In real implementations, return only fields the caller is permitted to view and use dedicated workspace-scoped identities.

### 11.2. Never Overwrite Workspaces Containing Unpushed Changes

Suppose a profile upgrades from `node-api@2026.12` to a newer version while a user has uncommitted edits. Rebuilding the image and recreating the container can be safe if source lives on a persistent volume **belonging to that workspace**; if source lives on an ephemeral filesystem, rebuilding will wipe it.

Procedure:

1. Check Git status, local commits, and persistent state scope.
2. Show exactly what will be preserved, deleted, or backed up per policy.
3. Record the pre-upgrade profile/image revision and provide an approved rollback path.
4. Initialize the new toolchain and run doctor/smoke tests.
5. On failure, do not report READY; offer remediation or fallback to a supported profile.

**Never treat persistent volumes as backups.** Backups, snapshots, RPO/RTO, and data retention policies must be designed explicitly.

### 11.3. Multi-Architecture and Platform Constraints

An image digest can reference either a multi-architecture manifest list or a single-architecture manifest, depending on tooling and distribution. Across Apple Silicon ARM64, Windows/WSL2, and Linux amd64 CI, test:

- Does the image support the target architecture?
- Do native packages provide matching binaries and lock properly?
- Do file permissions, symlinks, case sensitivity, and line endings alter builds?
- Are bind mounts or filesystem watchers slow or limited on specific hosts?
- Do scripts assume Bash/Linux despite claiming Windows native support?

If a platform is not yet supported, **state its unsupported/best-effort status clearly** and offer remote or compatible local containers instead of masking failures with "try reinstalling."

## 12. CI Validates the Contract, Not an Independent Configuration

CI typically runs in a more stable environment than laptops, making it ideal for **detecting drift**. Yet if CI silently uses a different toolchain, green CI builds do not prove developers can reproduce results locally.

### 12.1. What CI Must Verify

1. The runtime/profile contract is supported and active versions genuinely match.
2. Lockfiles are committed, frozen/immutable installs succeed, and lockfiles remain unmodified.
3. Build/test scripts work inside the intended environment.
4. Test databases, queues, or services initialize from versioned configuration.
5. Migrations and fixtures produce the expected schema and test state.
6. No unapproved dependency sources or base images violate policy; run SCA/SBOM/provenance checks per standards.
7. Versioned config changes receive review rather than letting dependencies auto-bump majors unreviewed.
8. Test multiple architectures/OSes when included in published support scope.

### 12.2. Illustrative CI Shell Flow Using Compose

This is a **conceptual script** for a runner authorized to use Docker Compose at the target commit; real repository migration/test scripts must be added:

~~~bash
# Runner with Docker Compose, registry permissions, and adequate resources
docker compose -f compose.dev.yaml build
docker compose -f compose.dev.yaml up -d

# Same app service/toolchain/lockfile as dev environment
docker compose -f compose.dev.yaml exec -T app sh -lc \
  'corepack enable && pnpm install --frozen-lockfile && pnpm test && pnpm build'

# Then run migrations/integration smoke tests per project contract.
# Production-ready CI needs trap/finally to clean up even when tests fail.
docker compose -f compose.dev.yaml down
~~~

If CI must avoid bind mounts or uses a different build context, build a dedicated **CI image/profile** with checks guaranteeing identical runtimes, dependencies, and commands to the contract. Avoid writable source mounts or broad host privileges when safer options exist.

### 12.3. Three Types of Parity to Separate

- **Toolchain parity:** runtime/build tools and package versions within committed bounds.
- **Test behavior parity:** equivalent commands, fixtures, schemas, and feature-flag configurations.
- **Production parity:** compatibility properties relevant to production, such as API contracts or database versions; **never means dev should hold production data, secrets, or permissions**.

A project can have strong unit-test parity while still needing staging or compatibility tests against managed services to catch real environment differences.

## 13. Detecting Environment Drift and Fixing It at the Source

**Environment drift** is divergence between an environment's actual state and its published configuration/bounds.

### 13.1. Drift Matrix

| Symptom | Possible Cause | Remediation |
|---|---|---|
| Local Node 20, manifest requires 22 | Version manager unapplied or stale host setup | Doctor flags mismatch, guides runtime switch |
| CI install modifies lockfile | Non-frozen install or manifest/lock out of sync | Frozen install, update lock via PR |
| Devcontainer image version differs from CI | Version duplicated across multiple files | Pick primary source and add CI consistency check |
| Same Docker tag, different image | Mutable tag or stale cache | Pin digest where needed, log image ID, controlled upgrades |
| Missing DB migrations | Volume holds stale schema, setup skipped migrations | Schema version check, confirmed dev-only reset |
| Tests fail only on ARM64 | Native dependency / OS ABI mismatch | Support matrix and multi-arch build/test |
| Setup fails only off VPN | Internal registry/CA/DNS dependency | Network doctor check and policy-compliant fallback |
| Developer hits stale shared DB | Sandbox misprovisioned or state reused | Dedicated ID/TTL and fixture initialization |
| Remote workspace rebuild loses state | Source stored on ephemeral filesystem | Persistence contract, backup, or clear warnings |
| Secrets baked into image | Bootstrap abused ARG/ENV/tokens | Secret scan, rebuild image, revoke tokens |

### 13.2. Doctor Commands Should Inspect, Not Silently Mutate

A platform-designed `dev doctor` command might output:

~~~text
Project: checkout-api
Profile: node-api@2026.12
Source revision: commit-abc123

Runtime version & architecture       PASS
Package manager version              PASS
Lockfile matches manifest            PASS
Approved registry connectivity       PASS
Dev database reachable               PASS
Database schema migration level      NEEDS_ACTION
Development credential scope         PASS
Toolchain/profile consistency        PASS

Action:
  Apply project migrations to the local development database.
  Do not run migration against production from this workflow.
~~~

This output is illustrative only, not a pre-installed CLI. Doctor must **never print secrets**, must be repeatable, and must return meaningful exit codes. Installing toolchains, granting permissions, running migrations, or clearing caches belong in `setup`/`repair` commands with explicit side effects—never hidden inside a diagnostic command presumed read-only.

### 13.3. What Belongs in a Bug Reproduction Record?

When a developer encounters "green locally, red in CI," collect authorized context:

~~~text
Bug reproduction record
  Catalog component ref: component:default/checkout-api
  Git commit SHA: ...
  Development profile version: ...
  Image digest (if applicable): ...
  Runtime/build tool versions: ...
  Lockfile checksum: ...
  Host OS / architecture: ...
  Workspace type: native / container local / remote
  Services: DB version, schema migration ID, fixture version
  Command and exit code: ...
  Sanitized error output: ...
  Expected/observed behavior: ...
~~~

Never attach access tokens, `.env` files, private keys, personal data, or unredacted logs containing secrets. Automated environment-report collectors must redact sensitive data and route only to authorized support systems.

## 14. Supply-Chain Security and the Value of Versioned Config

Even a versioned Dockerfile or Dev Container can introduce risks:

- Base images pulled from unvetted registries.
- Package post-install scripts executing code with developer privileges.
- Container builds reading secrets through environment variables baked into layers.
- IDE extensions installed from untrusted sources.
- Wrapper JARs or tool installers tampered with.
- Remote workspace images built with vulnerable dependencies and no patch schedule.

### 14.1. Key Guardrails

| Risk | Mitigation |
|---|---|
| Unexpected change in image tag or binary | Pin digests/checksums where needed, registry policy, provenance checks |
| Hijacked or vulnerable dependency | Lockfiles, dependency review, SCA, tested updates |
| Build script downloading/running code from unknown URLs | Approved sources only, checksums/signatures, PR review |
| Secrets leaking into repo/image/cache | Secret scanning, short-lived broker credentials, redaction |
| Privileged developer containers | Non-root where feasible, avoid unnecessary host socket mounts |
| Unpatched dev images | Base-image lifecycle, owner, and patch schedule |
| Untrusted PR code running on privileged runners | Isolated runners/workspaces, restricted tokens and network |
| Real data in test fixtures | Synthetic data, classification, permissions, retention |

**Digest pinning aids determinism; it does not replace patching.** A tightly pinned image left un-updated can carry severe vulnerabilities. The platform team needs an **update proposal → testing → review → rollout/rollback** loop rather than freezing images forever.

### 14.2. Tailor Protection Levels to Risk

A demo frontend handling no sensitive data can use a lighter setup path. A project accessing internal networks, real money, or restricted data requires stricter guardrails. Still, every profile should prohibit default production credentials, committed secrets, and unvetted dependency downloads.

Never sacrifice testability: overly rigid policies that block builds or debugging push engineers toward unsafe workarounds. Exceptions should specify **owner, justification, mitigations, scope, and expiration**.

## 15. Upgrading Versioned Config Without Breaking Environments

When Node/JDK/Python, base images, or providers change versions, environments must upgrade under control. **Good reproducibility never means staying frozen on outdated versions forever.**

### 15.1. Two Distinct Versioning Layers

- **Profile version:** a platform-supported bundle, e.g., `node-api@2026.12`, with an owner, changelog, support window, and migration policy.
- **Project revision:** commits updating manifests/lockfiles, Dockerfiles, scripts, or application code.

Projects may remain on an older profile during its support window to avoid workflow disruption, but cannot expect indefinite retention when security risks arise. Know **which projects use which profiles** and how upgrade PRs are issued.

### 15.2. Profile Lifecycle States

~~~text
PROPOSED -> PILOT -> SUPPORTED -> MAINTENANCE -> DEPRECATED -> RETIRED
                         |                  |
                         +-- SECURITY FIX --+
~~~

This is a **proposed governance state machine**, not a built-in Backstage or Dev Containers enum. Each transition should announce:

1. New profile/source version and rationale.
2. Impacts on OS/architecture, images, and dependencies.
3. Compatibility test and security scan results.
4. Migration path (PR bot, reviewable script, manual guide).
5. Upgrade deadline or approved exception process.
6. Valid, safe rollback path.

### 15.3. Rolling Upgrades via PRs, Never Silent Overwrites

For example, when the platform team patches a base image CVE:

- Build the new image from approved sources, recording its digest and SBOM/provenance per policy.
- Run smoke tests across project types and supported hosts/architectures.
- Open pull requests updating Dockerfiles/profiles/lockfiles where relevant with clear diffs.
- Let CI validate on each project, rolling out in batches to service owners.
- For remote workspaces, warn users and verify unpushed state before rebuilding.
- Track bootstrap failures, build regressions, and dependency update lead time.

Never push breaking changes to a mutable image tag and hope existing workspaces adapt automatically. For emergency security updates, enforce policy while giving developers clear notices and recovery tools.

## 16. Operating Profiles and Dividing Responsibilities

| Role | Responsibility |
|---|---|
| **Platform Developer Experience** | Golden paths, baseline images, profile registry, setup/doctor, and support path |
| **Service owner** | Project dependencies, scripts, tests, fixtures, and migrations |
| **Security / supply-chain team** | Approved registries, vulnerability policy, provenance, and exceptions |
| **Identity/IAM** | Groups, token scopes, secret broker, and sandbox permissions |
| **Workspace/infrastructure team** | Remote provisioners, volumes, capacity, architectures, and CI runners in scope |
| **Developer** | Use supported toolchains, update projects per guidance, report issues with evidence |

**The platform team owns the supported development path**, not guaranteeing every legacy repository complies overnight. Conversely, service owners should not have to rewrite identical JDK or database setup scripts across dozens of repos when the platform can supply shared profiles.

### 16.1. Documentation Quality Is Part of Configuration

A README should cover:

- Supported local native, local container, and remote options.
- Host and resource requirements.
- Setup/doctor/test/build commands and expected outputs.
- How to request permissions and configure non-secret settings.
- Common troubleshooting, reset scope, and local state backup.
- Profile upgrade paths and when rebuilds are required.
- Owners and support channels.

**Versioned documentation** must be reviewed whenever commands or profiles change. Stale commands in a README are a form of drift that directly harms Developer Experience.

## 17. Measuring Effectiveness: How Reproducible Is It?

| Metric | Suggested Definition | What It Means |
|---|---|---|
| **Time to first successful build** | From starting bootstrap to first passing build, by profile/host | Onboarding speed |
| **Time to first productive task** | From opening repo/workspace to passing tests and editing code | Real value to developers |
| **Fresh bootstrap success** | New environments passing smoke tests / total valid setups | Reproducibility on clean machines |
| **Rebuild success** | Rebuilds at same revision & profile passing checks / total valid rebuilds | Stability over time |
| **Lockfile compliance** | Repos with valid lockfiles & frozen CI installs / repos requiring locks | Dependency control |
| **Environment drift rate** | Non-compliant projects/dev sessions in scope / total checked | Gap between actual and declared |
| **Local–CI parity incidents** | Incidents from runtime/toolchain/dependency mismatches in period | Environment divergence |
| **Supported host coverage** | OS/arch/profile combinations tested & passing / combinations promised | Evidence-backed support |
| **Dependency update lead time** | From approved update availability to merge/rollout | Patching agility |
| **Bootstrap support tickets** | Setup tickets per developer or new service | Manual support load |
| **Developer task success** | Setup–test–debug–PR tasks completed cleanly / tasks attempted | Learning and work outcomes |
| **Setup-related security exceptions** | Overdue exceptions by risk tier | Is the standard creating security debt? |

### 17.1. Quantitative Example

In a hypothetical pilot, 60 fresh setups across two profiles are tested, and **51 pass smoke tests without platform engineer intervention**:

~~~text
Fresh bootstrap success = 51 / 60 × 100% = 85%
Bootstrap failures       =  9 / 60 × 100% = 15%
~~~

Separate **platform failures** from **repository configuration failures**, and slice by Linux/macOS ARM/Windows-WSL, local/remote, profile version, and project type. If all 9 failures occurred on macOS ARM, an 85% average hides an urgent platform gap.

### 17.2. Metrics That Can Mislead

- **Many repos having a Dockerfile** does not prove developers can reproduce environments cleanly.
- **High green CI rates** do not prove local or remote machines can open repos and run tests.
- **Few reported drift errors** may simply mean no checks exist or only one OS is tested.
- **High version-pinning rates** do not prove dependencies are secure without an update cadence.
- **Fast bootstrap** requiring manual secret transfers or multi-day access approvals is not self-service.

Measure the **complete journey** from opening a repository to completing a small engineering task in a supported environment—not just the setup command.

## 18. Rollout Roadmap in an Internal Developer Platform

A platform team can roll out in phases:

1. **Interview and baseline:** identify common project types, onboarding errors, active runtimes, host OS/architectures, and remote demand.
2. **Select one or two pilot project types:** prioritize high creation volume and setup pain; avoid covering every stack immediately.
3. **Define the profile contract:** toolchains, dependency locks, scripts, local services, data/security policies, support matrix, and smoke tests.
4. **Build versioned templates:** Dev Containers or native scripts, Compose/fixtures, docs, CI, and service catalog metadata.
5. **Verify from clean state:** fresh machine/uncached container, exact runtime/image versions, fresh DB, and declared network scope.
6. **Connect remote if needed:** workspace API consumes profiles, binds source revision/image digest, and protects persistence/credentials.
7. **Add guardrails:** CI drift checks, locked dependency installs, approved registries, secret scanning, and time-bound exceptions.
8. **Maintain support and migrations:** profile owners, changelogs, update bots/PRs, breaking-change testing, and security patches.
9. **Collect feedback and KPIs:** fresh bootstrap success, time-to-first-test, parity failures, support tickets, and task completion.
10. **Scale with control:** expand to Python, Java, frontend, data, IaC, and additional architectures/regions based on proven demand.

A valuable MVP can consist of **a single solid profile** with working install–test commands, clear docs, CI drift checks, and a support owner. That beats a catalog full of unowned profiles never tested on real hardware.

## 19. Hands-on Exercise: Rebuilding checkout-api Across Two Environments

**Context:** An organization runs a TypeScript API with PostgreSQL. Developers use Linux x86_64, macOS ARM64, and Windows/WSL2. Some use local Dev Containers; a remote group uses Linux workspaces in an approved region. CI runs on Linux runners. The repo currently has only `package.json` and a README saying "install the latest Node." Dependency installs occasionally shift, developers are unsure which local DB to use, and test failures are hard to compare against CI.

### Requirements

1. **Drift analysis:** list at least eight factors causing two people on the same commit to get different results.
2. **Files to add:** toolchain version source, lockfile, Dockerfile, Dev Container, Compose, migrations/fixtures, scripts, and CI consistency checks; explain each file's role.
3. **Standard contract:** define mandatory conditions before reporting READY after cloning onto a supported machine.
4. **Version control:** distinguish committed files from secrets, caches, database state, and ephemeral volumes that must stay out of Git.
5. **CI parity:** build three minimum checks verifying locked installs, valid runtime/profile alignment, and smoke tests on a fresh DB schema.
6. **Remote workspaces:** describe how profile/image versions work and how to handle rebuilds when a developer has unpushed code.
7. **Supply chain:** pick two guardrails for base images and three for packages/secrets.
8. **Failure diagnosis:** suppose CI passes while macOS ARM64 fails on a native package; describe the bug report data and diagnostic steps.
9. **Upgrades:** a CVE affects the base image; design a safe PR, test, rollout, and rollback sequence across 20 repositories on the older profile.
10. **Metrics:** select at least two DX KPIs and three technical KPIs; define denominators and slicing dimensions.

### Solution Hints

Common drift sources include runtime, package manager, lockfile, mutable image tags, native packages, OS/arch, registry mirrors, network/proxies, DB schema/fixtures, timezones, and credentials. Repositories should commit reviewed configurations and scripts—never tokens, production data, `node_modules`, DB volumes, or personal state.

Provide a Dev Container or native bootstrap per profile using one lockfile and frozen installs. Compose only launches the database; migrations and a fixture loader must be added to reach an acceptable state. CI shares the test/build contract, blocks drift, and publishes an honest ARM/WSL support matrix. Remote workspaces reference profile versions and image digests, rebuilding only after handling unpushed data per policy. For CVEs, never hold outdated digests indefinitely; issue update PRs, test across projects/architectures, roll out in waves, and support safe rollbacks.

### Sample Evaluation Rubric

| Criterion | Passes When |
|---|---|
| Clarity | Version sources identified for runtime, build tool, dependencies, and services |
| Practicality | Distinguishes images/toolchains from runtime data and secrets |
| Safety | Grants no production privileges and performs no unconditional data wipes |
| Verifiability | Provides commands and smoke tests, failing clearly on missing inputs or drift |
| Operability | Includes profile owners, upgrades/rollbacks, multi-OS support, and telemetry |
| Experience | New developers can start and debug without asking multiple colleagues |

## 20. Self-Check Questions

1. How does reproducing an environment differ from one developer having run setup successfully once before?
2. Why can the same Git commit produce different dependency graphs if no lockfile exists?
3. How do Docker image tags and image digests differ in immutability? Does a digest replace patching workflows?
4. Does using a container automatically yield a hermetic build? Why or why not?
5. For a Node API, why are Node version, pnpm, and the lockfile three distinct inputs to control?
6. What happens if `compose.dev.yaml` keeps the same PostgreSQL image while a volume holds an old schema and stale data?
7. What are the differences among bootstrap, doctor, repair, and reset?
8. Why must personal secrets and tokens stay out of Git and images even when needed for setup?
9. If local containers and CI use different images, which properties must still be checked for consistency?
10. Why should `go.sum` not be described as having identical semantics to a Node.js lockfile?
11. With Java Gradle, which three distinct problems do the wrapper, Java toolchain, and dependency locking solve?
12. Why is a Terraform plan with a provider lock not a hermetic build?
13. If a repo claims macOS ARM64 support, what test evidence is required?
14. When rebuilding a remote workspace, why must unpushed files and persistent volume policies be checked?
15. If a developer cannot reach a registry due to missing permissions, is that a dependency resolution bug?
16. When a CVE affects a pinned base image, why must you run tested updates instead of staying on the old image?
17. Which fields belong in a bug reproduction record to compare a local machine with CI?
18. Why is the percentage of repositories with a Dev Container insufficient to measure golden-path success?
19. What roles do profile versions and project Git revisions play in upgrade governance?
20. Can one environment definition serve both local and remote while maintaining separate secret and storage policies? Explain.

## Reference Glossary

| Term | Meaning in This Lesson |
|---|---|
| **Toolchain** | Runtime, compiler, build tool, and related tools used in development |
| **Lockfile** | Record of resolved dependency choices for a specific package manager |
| **Image digest** | Content-addressed identifier for an image/manifest in a registry |
| **Drift** | Divergence between actual environment state and the published contract/profile |
| **Bootstrap** | Initial setup process bringing an environment to a usable state |
| **Doctor** | Read-only/diagnostic checks providing remediation when conditions fail |
| **Fixture** | Controlled test data used to establish a known test state |
| **Hermetic build** | Build that isolates and constrains inputs to those explicitly declared |
| **Profile** | Versioned contract for a project type and its supported tooling |
| **Golden path** | Platform-supported standard workflow, not necessarily the only allowed choice |

## Conclusion

**Reproducing development environments from versioned configuration** is the ability to take any developer from **the same source revision and controlled inputs** to a **usable, verifiable environment**. Doing so takes more than a Dockerfile: you must govern runtimes/toolchains, dependencies and lockfiles, base images, database services, migrations/fixtures, scripts, host support, and acceptance checks. Dynamic elements like secrets, production data, and unpushed state must be managed through dedicated mechanisms.

Within an **Internal Developer Platform**, versioned configuration becomes the contract binding **templates, local/remote environments, CI, the service catalog, self-service APIs, and guardrails**. A strong platform helps developers move fast on day one, upgrade tools safely, diagnose mismatches clearly, and measure friction reduction across the entire development journey.
