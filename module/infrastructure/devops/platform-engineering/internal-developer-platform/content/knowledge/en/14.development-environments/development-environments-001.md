# Standardizing Development Tools and Dependencies by Project Type

## Learning Objectives

After this lesson, you can:

1. Explain why **standardizing tools and dependencies by project type** helps an Internal Developer Platform (IDP) shorten onboarding time, reduce environment drift, and support developer self-service.
2. Distinguish **toolchain**, **runtime**, **direct/transitive dependencies**, **supporting development services**, and **execution environment**; determine what needs a common standard and what can be customized.
3. Design a **development environment contract** for different project types: frontend, API/backend, worker, Python/data, and Infrastructure as Code (IaC).
4. Apply principles of **version pinning, lockfiles, wrappers, image digests, trusted registries, and reproducibility** without blocking security updates.
5. Compare **native local, containerized local, and remote workspace** development models, and choose a sensible golden path based on hardware constraints, security, cost, and experience.
6. Embed tool standards into templates, the developer portal, self-service APIs, CI, and policies; detect drift, measure onboarding effectiveness, and operate standards across the project lifecycle.

## 1. Real-World Problem: "Works on My Machine" Is Not a Good Platform Experience

A new developer joins the team and needs to fix **checkout-api**. They clone the repository, open the README, and discover:

- Colleague A uses Java 17, colleague B uses Java 21; the project uses Gradle without specifying a version.
- The frontend team uses Node.js 20, while an internal tool still requires a different Node.js version; some use npm, others use pnpm.
- A backend requires PostgreSQL and Kafka, but the documentation only says "install the database locally" and provides no standard test data.
- CI builds succeed on Linux, while the new hire's machine runs Windows/WSL or macOS Apple Silicon.
- The engineer has to ask three different people to grant registry permissions, track down config files, set up certificates, and edit environment variables one by one.

Each small issue increases **time to first successful build** and forces developers to spend time fixing environments instead of shipping features. With 100 services, if every team sets its own path, the platform cannot provide consistent support.

**Standardization does not mean every project uses the same language, the same IDE, or the same container.** The goal is that for **each project type**, there is a supported set of choices, a verifiable manifest, a repeatable initialization method, an upgrade path, and an exception mechanism. Developers know what to do, and the platform team knows what to support.

This topic belongs to the **Development Environments** chapter of the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module. The module designs the **Internal Developer Platform as an internal product** that enables developers to create services, provision resources, and deploy along a **golden path**, using a service catalog, templates, self-service APIs, guardrails, and experience metrics. Development tool standardization is a critical part of that product promise: **from selecting a template to running, testing, and deploying, the steps must be clear and verifiable**.

## 2. Which Components Need to Be Standardized?

First, separate the layers within a development environment.

| Layer | Examples | Role | Common Failures Without Standards |
|---|---|---|---|
| **Language and runtime** | Node.js, JDK, Python, Go | Compile or run the application | Syntax/ABI mismatch or version incompatibility |
| **Build tool / package manager** | Gradle, Maven, pnpm, npm, uv, pip, Go toolchain | Install dependencies, build, test, package | Different tool versions installed per machine, different dependency resolution |
| **Framework and direct libraries** | Spring Boot, Express, FastAPI, React | APIs and code behavior | Different major versions, incompatible configuration/testing |
| **Transitive dependencies** | Libraries pulled in by dependencies | Majority of the dependency tree | Re-resolved dependencies, CVE issues, or unexpected changes |
| **Quality tools** | Formatter, linter, type checker, test runner, scanner | Enforce standards before merge | "Red in CI, green locally" due to different lint/test setups |
| **Dev infrastructure tools** | Container engine, local database, emulator, mock server | Run integration tests without production | Having to stand up services manually or share unstable environments |
| **IDE / editor integration** | VS Code extensions, IntelliJ settings, EditorConfig | Support day-to-day workflows | Inconsistent formatting, hard-to-reproduce setup |
| **Developer workflow** | make targets, scripts, task runner, dev CLI | Initialize, run tests, reset data | Every repo uses different command names |
| **Permissions and network** | Registry, proxy, certificates, SSO, secret broker | Allow access to required dependencies | Onboarding blocked, insecure workarounds |
| **CI / container image** | Build image, toolchain image, test runner | Verify in a controlled environment | Unable to reproduce local/CI failures |

### 2.1. Dependencies Are Not Just Libraries in a Manifest File

An API may **build** successfully yet fail to run **integration tests** when missing a database, queue, or auth emulator. Classify them as:

1. **Build-time dependencies:** compilers, package managers, code generators, build plugins.
2. **Application dependencies:** runtime or compile-time frameworks and libraries.
3. **Development-only dependencies:** linters, test runners, hot reload, formatters.
4. **Service dependencies:** PostgreSQL, Redis, Kafka, identity emulators, service mocks.
5. **Platform dependencies:** container runtime, artifact registry, SSO, VPN, or network egress.

Each category has different lifecycles and security requirements. Never put production environment secrets into development configuration files just for a "quick setup."

### 2.2. What Does "Standardize by Project Type" Mean?

**Project type** is a way of grouping by build, test, and runtime needs—not just by programming language. For example, a **Java REST API** and a **Java batch worker** share the same JDK but differ in service dependencies, health checks, and debugging tools. A **TypeScript frontend** differs from a **Node.js API** in browser tooling, build targets, and how backends are mocked.

A starter set of project types might include:

| Project Type | Suggested Toolchain | Common Test Dependencies | First Golden Path |
|---|---|---|---|
| **Frontend web** | Supported Node.js LTS, single package manager/lockfile, TypeScript, formatter/linter | Mock API, local proxy, browser tests | `dev`, `test`, `build` |
| **Node.js API** | Node.js LTS, unified package manager, TypeScript if applicable | Database/cache, OpenAPI, test runner | `dev`, `test`, `test:integration` |
| **Java backend** | Supported JDK, Gradle/Maven wrapper, test plugins | PostgreSQL, messaging, test containers | `run`, `test`, `integrationTest` |
| **Python API/data** | Python version, environment/lock manager, formatter/test/type checker | DB, object-store emulator, or sample data | `sync`, `run`, `test` |
| **Go service/worker** | Go toolchain, go.mod/go.sum, formatter/static analysis | Queue, DB, fake gRPC/HTTP | `run`, `test`, `build` |
| **IaC/platform module** | Terraform/OpenTofu version, provider lock, policy/lint | Cloud test account, mock/plan | `fmt`, `validate`, `plan` |
| **Data pipeline/ML** | Python/Java/SQL per organization, pinned package/env, test data | Dataset fixture, object store, compute profile | `validate`, `unit-test`, `local-run` |

The command names in the table represent a **proposed experience contract**, not default commands of every toolchain. An organization can pick a small set aligned with its active stack and expand based on real usage.

## 3. Standardization Tiers: What Is Mandatory vs. Optional?

A common mistake is equating "golden path" with "forbidding all alternatives." The result can be developers bypassing the platform when a project has unusual needs. Use tiers instead:

| Tier | Content | Decision Maker | Example |
|---|---|---|---|
| **Security baseline** | Rules that cannot be bypassed without an approved exception | Security/platform | No committed secrets, approved registries, vulnerability checks |
| **Supported runtime matrix** | Runtime/tool versions supported by the platform | Platform + domain tech leads | Node.js LTS A/B, JDK version X/Y |
| **Golden path per project type** | Default configuration and upgrade path | Platform product team | Java API template + wrapper + tests |
| **Project-specific extensions** | Custom plugins, libraries, mock services | Service owner within policy bounds | PostgreSQL and Kafka for checkout |
| **Managed exception** | Out-of-catalog stack or special version | Owner + platform/security | Older compiler to maintain a legacy product |

**A good standard must have a clear, time-bound exception path**, rather than encouraging teams to "fork the template and own everything" indefinitely. When multiple teams repeat the same exception, that is a signal for the platform team to support a new project type or adjust the baseline.

### 3.1. Do Not Design Standards Starting from a Tool List

Start from the developer's tasks:

- After cloning, how do I run the first test?
- What tools are needed to change an API contract?
- To what extent can I generate sample data, attach a debugger, and run the service offline?
- When something breaks, who owns the toolchain versus project logic?
- Does upgrading the toolchain require editing 50 repositories by hand?

Only then choose the tools and installation methods. A standard that merely says "use Docker, Java, Node" without describing the day-one workflow will struggle to meet product goals.

## 4. Development Environment Contract: The Agreement Between Project and Platform

Each project type should have a **contract defining clear inputs, outputs, boundaries, and verification methods**. Core fields include:

| Contract Field | Question It Must Answer |
|---|---|
| **Template/profile ID** | Which project type is this—Java API, Node API, frontend, or IaC? |
| **Runtime/tool versions** | Which versions are supported, where are they installed, and how are they verified? |
| **Dependency sources** | Which registries are trusted, where is the lockfile, and how is it updated? |
| **Bootstrap command** | What is the standard step to initialize the environment for the first time? |
| **Run/test/build commands** | What stable commands do both developers and CI use? |
| **Local services** | How do databases, queues, and mocks run, at which versions, with what sample data? |
| **Secrets/credentials** | How are tokens obtained via SSO or a secret broker? |
| **Configuration schema** | What are the required and optional environment variables, and safe local defaults? |
| **Resource requirements** | What CPU/RAM/disk, chip architecture, and network requirements apply? |
| **Supported host matrix** | Are Linux, macOS, Windows/WSL, and ARM64/x86_64 supported? |
| **Validation** | Which smoke test confirms setup is complete? |
| **Owner and support** | Who maintains the template, fixes setup issues, and for what support window? |
| **Upgrade path** | How are major/minor versions upgraded and how are older projects handled? |

### 4.1. Example Profile Manifest at the IDP Layer

A platform team can manage **custom profiles** in a catalog or Git registry. The YAML example below is **not a standard Backstage or Dev Container schema**:

~~~yaml
apiVersion: platform.example/v1
kind: DevelopmentEnvironmentProfile
metadata:
  name: node-api
  version: "2026.12"
spec:
  description: Golden path for TypeScript REST API
  runtime:
    name: node
    versionChannel: "organization-approved-lts"
  packageManager:
    name: pnpm
    versionSource: package-json-packageManager
    requireLockfile: true
  commands:
    setup: "pnpm install --frozen-lockfile"
    run: "pnpm dev"
    unitTest: "pnpm test"
    build: "pnpm build"
  services:
    - name: postgres
      purpose: integration-testing
  security:
    allowedRegistriesOnly: true
    secretsFromBroker: true
  support:
    team: platform-developer-experience
    docsUrl: "https://example.org/platform/node-api"
~~~

The illustrative content matters more than the filename: the project declares **which profile it selects**, and the profile specifies mandatory standards and what platform tooling will check. If you do not run a dedicated profile registry, you can start with template repositories, scripts, documentation, CI policies, and service catalog metadata.

### 4.2. Avoid Two Sources of Truth for Versions

If the template specifies Node 20, `package.json` specifies Node 22, the devcontainer installs Node 18, and CI uses another Node image, there is no trustworthy standard. Define:

- Which file supplies the runtime version, such as `mise.toml`, `.node-version`, `.nvmrc`, `gradle.properties`, or a profile registry?
- Do CI and the devcontainer read from the same source or are they **checked for consistency**?
- When a profile changes, are repositories **upgraded automatically** or via pull requests for review?

Do not claim a "single source of truth" simply by writing the same version across four files. If values must be duplicated due to tool limitations, add a **consistency check** to detect drift.

## 5. Reproducibility: Managing Versions and Dependency Graphs

**Reproducibility** in practical terms means: given the same source revision, lockfiles, and a supported standard environment, developers and CI can construct an equivalent dependency set and test results within declared bounds.

That does not mean byte-for-byte identical outputs across every OS, CPU architecture, point in time, or external data source. You must define the **target level of reproducibility**, for example "install the exact same dependency versions, pass unit tests, and produce a working build on Linux x86_64 and ARM64."

### 5.1. Version Pinning vs. Effective Version Locking

| Mechanism | What Does It Control? | Limitations |
|---|---|---|
| **Runtime version** | Which Node/JDK/Python/Go is used | Does not lock transitive dependencies |
| **Build tool wrapper** | Ensures the approved Gradle/Maven wrapper or bootstrap tool is used | Wrapper must be distributed safely; runtime must still be compatible |
| **Dependency manifest** | Declares direct dependencies and constraints | Can allow multiple valid versions |
| **Lockfile** | Records resolved dependencies, often including transitive ones and checksums | Depends on package manager, platform, and registry behavior |
| **Container image tag** | Names an image build or channel | Tags can be mutable; does not guarantee fixed bytes |
| **Container digest** | Identifies specific image content | Must account for architecture/platform and update cadence |
| **Artifact checksum/signature** | Verifies integrity and provenance | Does not by itself prove code is vulnerability-free |

A `package.json` with a **^x.y.z** range does not lock the entire library tree. In Node.js, the lockfile and lock-enforcing install command do the real work. In Java, the wrapper controls the Gradle version, while **dependency locking** must be configured separately to freeze resolved dependencies. In Python, pinning directly in `requirements.txt` may still be insufficient if transitive dependencies are not locked.

### 5.2. Deliberate Locking and Disciplined Updates

**Pinning everything and never upgrading** is not secure: older tools and libraries accumulate CVEs or reach end of support. Operations should include:

1. Selecting **supported version channels** published by the platform team.
2. Generating lockfiles/checksums and committing them per stack conventions.
3. Checking integrity, package/registry sources, and the dependency graph.
4. Automatically opening periodic update pull requests, distinguishing patch/minor/major changes.
5. Running tests, appropriate SAST/SCA scans, and compatibility checks.
6. Reviewing, rolling out, and maintaining a rollback path if needed.
7. Tracking legacy version exceptions with an owner and expiration date.

An advisory on a library does not automatically mean every consumer is exploitable; however, signals must not be ignored. Remediation policies should consider severity, exposure, environment, and upgradeability.

### 5.3. Registry and Supply Chain Controls

Package managers pull dependencies from registries; container engines pull images from registries. For enterprises:

- Select approved registries, use mirrors/caches where appropriate, and control egress.
- Restrict direct reliance on unmanaged sources, remote binary download scripts without checksums, or dynamically executed downloaded code.
- Never store registry credentials in repositories.
- Apply **least privilege** to tokens; rotate and audit them.
- Verify package integrity, dependency vulnerabilities, and provenance/signatures where feasible.
- Generate SBOMs/attestations for released artifacts per policy; an SBOM is an **inventory of components**, not absolute proof that an artifact is safe.

A well-reproduced developer environment helps debugging, but it is only **one part** of supply chain security. Production builds also need separate controls for CI runners, artifact signing, deployment permissions, and policy gates.

## 6. Three Common Development Environment Models

### 6.1. Native Local Development

Developers install toolchains directly on the host via version managers or package managers. Pros: performance, integrated debuggers, simplicity for small projects. Cons: cross-project conflicts, OS dependencies, native libraries, certificates, or shell differences.

Suitable when the runtime is well supported on developer machines, teams have few native dependencies, and a lightweight local workflow is needed. To standardize, use version managers and wrappers rather than asking everyone to install the "latest" compiler.

### 6.2. Containerized Local Development

The toolchain lives inside a container; the host needs a compatible container engine and IDE or CLI. For example, **Dev Containers** can describe the environment via `.devcontainer/devcontainer.json`, or a project can provide an image for tools alongside Compose for supporting services.

Pros: reduces host drift, easily packages OS libraries and setup, supports multiple project types. Cons: machine resources, bind mount/UID permissions, file watchers, filesystem performance on Windows/macOS, GPU access, and ARM64 support.

**Having a Dockerfile does not mean local matches production.** Dev images include debuggers, compilers, and utilities unnecessary in runtime images; production may run under different architectures, permissions, and networks. Share test/build configuration where it matters most instead of forcing every layer to be identical.

### 6.3. Remote/Cloud Development Workspace

The environment runs on a remote machine or cluster, accessed via a remote IDE, browser, or authorized SSH. Pros: centralized toolchain control, stronger hardware profiles, less host setup, support for lower-spec devices. Cons: compute/storage costs, latency, no offline mode, secret management, data residency, access control, and workspace lifecycle.

Remote workspaces are only truly self-service when they support **create/suspend/resume/delete**, timeouts/TTLs, quotas, resource cleanup, and clear states. A forgotten workspace both wastes money and creates an attack surface.

### 6.4. Selection Matrix

| Criterion | Native Local | Container Local | Remote Workspace |
|---|---|---|---|
| Toolchain isolation | Version manager / virtualenv | Image / container | Remote image / VM / workspace |
| First-time initialization | Depends on local machine | Pull image / build | Provision + connect |
| Offline capability | Good if already cached | Possible if image/deps are cached | Typically no |
| Low-spec machine | Good for lightweight stacks | Constrained by RAM/CPU | Often better fit with stable network |
| Sensitive internal data | Requires endpoint protection | Requires host/volume protection | Can centralize controls; needs data policy |
| OS support | Varies by toolchain | Most hosts, though differences remain | Centralized server; IDE client still has requirements |
| Platform cost | User device support | Image/cache support | Compute, storage, network, operations |
| Debug/performance | Good for simple stacks | Depends on mounts/network | Depends on latency and tooling |

Provide **one supported default path** and clearly document supported variants. Avoid rolling out all three immediately for every team when one model satisfies most needs.

## 7. Templates and Golden Paths Connect Tool Standards to Project Creation

~~~mermaid
flowchart LR
    D["Developer selects project type"] --> T["IDP Template / Golden Path"]
    P["Version policy & supported toolchains"] --> T
    T --> R["Repository + Manifest + Lockfile + Tool configs"]
    R --> C["Dev environment / Bootstrap"]
    R --> CI["CI build/test/security checks"]
    C --> S["Local smoke test / Dev feedback"]
    CI --> Q["Quality gate & Artifact"]
    T --> CAT["Service catalog / Owner / Docs"]
    Q --> DEP["Approved deploy workflow"]
    DEP --> CAT
    S --> F["Developer feedback / DX metrics"]
    F --> P
~~~

A useful golden path does not end once a template generates code. It should:

- Choose the appropriate project type and verify owner/system.
- Generate **version manifests**, lockfiles, and tool installation mechanisms.
- Provide consistent scripts/CLI commands for setup, run, test, lint, build, and cleanup.
- Integrate with supported local or remote environments.
- Create CI workflows running the same toolchain and dependency contract.
- Link to the service catalog so developers can find the README, owner, docs, pipelines, and policies.
- Offer a way to provision development databases, queues, and secrets via an authorized self-service API.
- Provide a template/version upgrade path that does not break active projects.

### 7.1. Minimum Set of Common Commands

A convention can use a Makefile, task runner, or custom scripts; what matters is that **names and behaviors are published in the template**:

~~~text
dev setup      - prepare tools and dependencies, idempotent
dev doctor     - check runtime, package manager, permissions, ports, secrets
dev run        - start the application in development mode
dev test       - run unit tests
dev test-int   - run integration tests with supporting services
dev lint       - run formatting and static checks
dev build      - create build artifact or test bundle
dev reset      - reset local environment within allowed scope
dev help       - usage guide and support links
~~~

This is a **proposed IDP CLI**, not commands built into an operating system. If an organization chooses `make setup`, `just setup`, or `task setup` instead of `dev setup`, document it clearly. A reset command must require confirmation and only affect designated local/sandbox resources—never touching production.

## 8. Example A: TypeScript/Node.js API

Suppose the IDP offers a **node-api** project type using TypeScript, pnpm, local PostgreSQL, and a test runner. We need to control the Node.js version, package manager, dependencies, and execution commands.

### 8.1. Package Manifest and Lockfile

An abbreviated `package.json` example:

~~~json
{
  "name": "checkout-api",
  "private": true,
  "version": "0.1.0",
  "type": "module",
  "packageManager": "pnpm@9.15.4",
  "engines": {
    "node": ">=20 <23"
  },
  "scripts": {
    "dev": "tsx watch src/main.ts",
    "test": "vitest run",
    "lint": "eslint .",
    "build": "tsc -p tsconfig.json"
  },
  "dependencies": {
    "fastify": "5.2.0"
  },
  "devDependencies": {
    "@types/node": "22.10.2",
    "eslint": "9.17.0",
    "tsx": "4.19.2",
    "typescript": "5.7.2",
    "vitest": "2.1.8"
  }
}
~~~

**Version numbers are illustrative only**, not a claim that they are currently supported or secure at deployment time. Choose versions according to your organization's verified supported runtime matrix; for example, dependencies may have peer dependencies that must be checked.

The repository should commit `pnpm-lock.yaml` and install using lock-enforcing mode:

~~~bash
# Once Node.js and the package manager are installed per project policy
corepack enable
pnpm install --frozen-lockfile
pnpm test
pnpm build
~~~

Corepack support and installation vary by Node version and distribution; the IDP must publish a practical bootstrap path rather than assuming every machine has Corepack ready. If a team uses npm, the standard command can be `npm ci` with `package-lock.json`; do not mix multiple lockfiles in a single project.

### 8.2. Specifying the Runtime Version Explicitly

In the example, `engines.node` is a **compatibility range**, not a strict pin to a single Node version. To reduce drift, teams can use a version manager file (such as `.node-version` or `.nvmrc`) or a toolchain manifest verified by CI and the devcontainer. For environments with native binaries, major/minor/patch versions and CPU architecture can affect behavior.

If developers use different version managers, there is no need to force the same version-manager CLI on everyone, provided they use **the same approved runtime version**, the same lockfile, and the same verification method.

### 8.3. Illustrative Dev Container

A `.devcontainer/devcontainer.json` configuration might look like:

~~~json
{
  "name": "checkout-api-dev",
  "image": "mcr.microsoft.com/devcontainers/typescript-node:1-22-bookworm",
  "workspaceFolder": "/workspaces/checkout-api",
  "postCreateCommand": "corepack enable && pnpm install --frozen-lockfile",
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

This is a **reference template**—use it only after verifying that the image exists, Node/pnpm versions match the manifest, and registry policies are satisfied. If image tags are mutable, production IDP setups should consider **pinning by digest** and updating via PR/automation. In monorepo workspaces, `workspaceFolder` and actual mount paths must be verified; do not copy examples without checking repository paths.

**Important rule:** `postCreateCommand` should only perform safe, repeatable actions; never access production, write secrets to files, or delete data volumes.

## 9. Example B: Java Backend with Gradle

A **java-api** golden path can select a supported JDK version, use the **Gradle Wrapper**, control dependency versions, and provide an isolated database test environment.

### 9.1. Java Toolchain and Build Tool

Example `build.gradle.kts`:

~~~kotlin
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

dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter:5.11.4")
}

tasks.test {
    useJUnitPlatform()
}

dependencyLocking {
    lockAllConfigurations()
}
~~~

Library version numbers are illustrative only and must be verified against registries and organizational policies. `languageVersion=21` requests a Java 21 compilation toolchain, while **the Gradle daemon must still run on a JVM compatible with the Gradle version in use**. Whether toolchains auto-download a JDK or only detect pre-installed JDKs depends on Gradle/toolchain resolver configuration and machine policy.

The repository must commit the **Gradle Wrapper** (scripts, properties, and verified wrapper JAR) so developers do not rely on arbitrary global Gradle installs. Dependency locking must have its **lock state generated, committed, and maintained**; adding the `dependencyLocking` block alone does not automatically lock the entire dependency graph.

### 9.2. Standard Commands

~~~bash
# Linux/macOS, once the script has execute permissions
./gradlew test
./gradlew build

# Example to generate/update lock state when dependency updates are permitted
./gradlew dependencies --write-locks
~~~

On Windows, `gradlew.bat` is typically used; support docs should not assume every developer runs Bash. With Maven, the same principle applies: govern the Maven Wrapper, plugin versions, and dependency resolution by policy rather than forcing a switch to Gradle.

### 9.3. Database Test Environments

When using Testcontainers or containerized integration tests, a compatible container runtime may be a prerequisite. CI must also support that test execution method with least-privilege configuration and adequate resources; do not mount the Docker socket or grant broad privileges if a safer option exists. If enterprise policy forbids running containers on laptops, provide a managed sandbox/remote test DB with proper isolation and data fixtures.

## 10. Example C: Python API / Data Worker

Python commonly suffers from mismatches across the **Python interpreter**, virtual environments, package resolution, and OS-specific native wheels.

### 10.1. Declaring Versions and Dependencies

Example `pyproject.toml` for a FastAPI service using an organization-selected environment/lock manager:

~~~toml
[project]
name = "reporting-api"
version = "0.1.0"
requires-python = ">=3.12,<3.13"
dependencies = [
  "fastapi==0.115.6",
  "uvicorn==0.34.0"
]

[dependency-groups]
dev = [
  "pytest==8.3.4",
  "ruff==0.8.4"
]
~~~

Versions are **illustrative examples**, not current recommendations or security endorsements. When using **uv** on an eligible project, you can generate and review `uv.lock`, then run:

~~~bash
# Assumes uv and Python are installed per the supported profile
uv sync --frozen
uv run pytest
uv run ruff check .
~~~

`--frozen` assumes a lockfile already exists and installation matches the tool version. Whether a project uses Poetry, pip-tools, or pip with locked requirements, the IDP should select **one official workflow per project type** and avoid mixing lockfiles and environments from multiple package managers in the same repo.

### 10.2. Additional Boundaries for Data/ML

- Models and datasets can be too large to commit to Git; use a **versioned dataset/artifact store** with access controls.
- GPU/CUDA, native libraries, OS ABI, and CPU architecture can determine whether a lockfile alone guarantees reproducibility.
- Never use production data containing PII as local fixtures.
- Provide dedicated compute profiles for data science/ML instead of turning a general-purpose Python image into a massive container holding every library.
- Sample test data should be representative yet synthetic or anonymized per policy.

## 11. Example D: Go Service and Infrastructure as Code

### 11.1. Go

Go manages module dependencies via `go.mod` and `go.sum`. You can use the `go` and `toolchain` directives where the Go version and organizational toolchain-download policy allow.

~~~go
module example.org/checkout-worker

go 1.23
~~~

In this example, `go 1.23` specifies the minimum Go version/semantics at the module level rather than pinning every runtime patch. Under policies that disallow automatic toolchain downloads, configure the environment and distribution source accordingly. Repositories commit `go.mod` and `go.sum`; CI runs `go mod download`, `go test ./...`, and `go build ./...` within the approved toolchain.

### 11.2. Terraform / OpenTofu

The IaC project type has very different needs from application code:

- Manage the **CLI version**, **provider versions**, and **provider lockfile**.
- Separate `validate`/`plan` from `apply`; production apply permissions require separate policies.
- State backends, cloud credentials, and secrets do not belong in development repositories or public images.
- `terraform plan` can call cloud APIs and depend on live resource state; therefore it is **not completely reproducible like a pure unit test**.

Example HCL:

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

These are illustrative constraints, not optimal versions for new deployments. With Terraform, commit `.terraform.lock.hcl` per policy and run `terraform init -lockfile=readonly` in CI to verify the lock. OpenTofu has its own ecosystem and compatibility requirements; do not assume swapping the CLI guarantees identical behavior across all modules and providers.

In multi-platform setups, ensure the lockfile contains checksums for all supported platforms and that provider binaries come from trusted sources. Updating provider locks should be a reviewed change, never an automatic major bump in production pipelines.

## 12. Local Services: Standardized Databases, Queues, and Mock Servers

A practical development environment needs both the app and **supporting dependencies in a safe mode**. Developers do not always need a dedicated Kubernetes cluster; containers or emulators can often run the tested components.

### 12.1. Compose for Local PostgreSQL

Example `compose.dev.yaml`:

~~~yaml
services:
  postgres:
    image: postgres:16.6
    environment:
      POSTGRES_DB: app_local
      POSTGRES_USER: app_local
      POSTGRES_PASSWORD: local-only-example
    ports:
      - "127.0.0.1:55432:5432"
    volumes:
      - pg_dev_data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app_local -d app_local"]
      interval: 5s
      timeout: 3s
      retries: 12

volumes:
  pg_dev_data:
~~~

This is strictly a **development-only** example: the password is visible in the repo and must never be used for production, shared staging, or real data. Image tags must be verified for existence and update policy; if exact reproducibility is required, pin the digest through a dedicated workflow. Do not expose the database on all interfaces when only local host connectivity is needed.

Illustrative commands:

~~~bash
docker compose -f compose.dev.yaml up -d
docker compose -f compose.dev.yaml ps
docker compose -f compose.dev.yaml down
~~~

`down` does not remove named volumes by default; wiping local data requires an explicit step and clear warning. **Do not include `down -v` in a default reset command** without confirming scope and data-loss risk.

### 12.2. Choosing Dependency Fidelity per Test Tier

| Test Tier | Appropriate Dependency Provisioning | Notes |
|---|---|---|
| Unit | In-process mocks/fakes, no network required | Fast and stable; does not replace integration tests |
| Component/API | Contract mocks or isolated test database | Verifies schema, migrations, and compatibility |
| Integration | Standardized containers or test environments | Fixture data, cleanup, CI resources |
| End-to-end | Ephemeral or managed staging environment | Resources, data, permissions, and stability |
| Performance | Dedicated environment sufficiently close to production conditions | Never benchmark production on a laptop |

**Do not share a single development database across all developers** if schema changes, test data resets, or data access could collide. When shared services are used, enforce separate namespaces/tenants, credentials, data, quotas, and cleanup.

### 12.3. Local Secrets and Configuration

Commit `.env.example` containing only **variable names and non-sensitive values**:

~~~dotenv
APP_PORT=3000
DATABASE_HOST=127.0.0.1
DATABASE_PORT=55432
DATABASE_NAME=app_local
DATABASE_USER=app_local
DATABASE_PASSWORD=SET_LOCALLY_FOR_DEVELOPMENT_ONLY
LOG_LEVEL=debug
~~~

Never commit `.env` containing real credentials. For internal sandboxes, use SSO or a secret broker issuing **scoped short-lived credentials**; documentation must state how to obtain, revoke, and report access errors. Development environment variables must never carry production permissions by default.

## 13. Compatibility: Operating System, Architecture, and Network

A profile published as "developer-ready" must declare its **supported host platforms**. Passing on a Linux CI runner alone does not prove setup works on Windows/WSL or macOS ARM.

### 13.1. Example Support Matrix

| Target | Published Support Level | Essential Checks |
|---|---|---|
| Linux x86_64 | Supported | Bootstrap, build, unit/integration tests |
| macOS ARM64 | Supported if toolchain/images have matching architecture | Native packages, image manifests, file watchers, DB |
| Windows + WSL2 | Supported via WSL paths | File permissions, line endings, container runtime, DNS |
| Windows native | Best effort or unsupported depending on stack | Shell scripts, symlinks, native toolchains |
| Remote Linux workspace | Supported for resource-heavy stacks | SSO, workspace TTL, network, persistence |
| Offline | Limited support | Cached images/deps, offline docs and fixtures |

This is an **example matrix**, not a guarantee of actual tool capabilities. The platform team must test on the devices covered by the organization's scope.

### 13.2. Subtle Sources of Drift

- **Architecture:** images lacking ARM64 manifests, packages with x86_64-only native binaries.
- **Filesystem:** case sensitivity, line endings, symlinks, ownership, bind mount performance.
- **Clock and timezone:** unit tests assuming local time, not-yet-valid certificates, or clock skew.
- **Network:** proxies, DNS, VPNs, firewalls, certificate chains, and rate limits.
- **Locale:** UTF-8 encoding, decimal/comma formatting, string sorting.
- **Resource limits:** laptops running out of RAM or disk, workspaces hitting quotas.
- **Registry:** out-of-sync mirrors, mutable image tags, yanked packages, and credential failures.

Build common failure modes into a **doctor command** with specific diagnostics rather than forcing developers to guess from vague logs.

## 14. Dev Environment Doctor: From Checklist to Automated Checks

A developer can run `dev doctor` (or an equivalent script) and see:

~~~text
Project profile: node-api / 2026.12
Runtime: Node.js version                PASS
Package manager / lockfile consistency  PASS
Approved registry access               PASS
Container engine available             PASS
PostgreSQL local port                   PASS
Development credential scope           NEEDS_ACTION
Required environment variables         PASS
Repository docs/runbook links          PASS

Next action:
  Authenticate with organization SSO and request dev-only registry scope.
  See: https://example.org/platform/node-api/setup
~~~

This is **illustrative output**, not a pre-built CLI. A good doctor tool should:

1. Not require admin privileges unless genuinely necessary.
2. Distinguish local issues (missing JDK) from remote outages (registry down).
3. Never print credentials, access tokens, or secrets to stdout/logs.
4. Provide actionable remediation, documentation links, and support contacts.
5. Be safe to run repeatedly without silently modifying source or resources.
6. Report the profile/version and OS/architecture being checked.
7. Use exit codes strictly per contract to indicate success/failure; separate non-blocking warnings from blocking errors.

For checks that modify the environment (installing packages, logging in, clearing caches), separate **read-only** `doctor` from side-effectful `setup/repair`. The higher the automation level, the clearer permission boundaries and idempotency must be.

## 15. Keeping Dev, CI, and Production Compatible Without Confusing the Three

**Dev/CI parity** should focus on factors that affect build/test outcomes:

- Same runtime/toolchain versions within the supported range.
- Same dependency lockfile or controlled resolution mechanism.
- Same formatter/linter/type checking and test contracts.
- Same test fixtures or appropriate synthetic data.
- Same build steps required to produce artifacts.
- Policy checks when runtimes or lockfiles change.

However, CI, local, and production **do not need to be identical**:

| Characteristic | Local Dev | CI | Production |
|---|---|---|---|
| Debugging tools | May be present | Usually unnecessary | Should be minimal |
| Secrets | Dev sandbox, short-lived | Scoped CI identity | Runtime identity and secret management |
| Data | Fixtures / local synthetic | Test fixtures | Real business data |
| Dependency services | Containers / mocks | Ephemeral test services | Managed services / cluster |
| Permissions | Developer scope | CI workflow scope | Runtime / service account scope |
| SLO | Prioritize feedback | Pipeline reliability | Service reliability and security |

With **build once, deploy many**, artifacts produced in CI carry provenance and are promoted across environments, reducing per-environment rebuilds from source. That does not mean development environments should hold production permissions, secrets, or endpoints.

### 15.1. Detecting Drift in CI

A pipeline can verify:

1. The runtime version from the manifest/profile is recognized by CI and valid.
2. The lockfile is committed, matches the manifest, and is not modified by frozen installs.
3. Wrapper/build tool versions comply with policy.
4. Static checks, unit tests, and security checks pass or have a valid exception.
5. Devcontainer/toolchain images come from approved sources.
6. If a profile reaches end of support, file an upgrade issue/PR with a deadline rather than silently breaking builds without a migration path.

For legacy projects, start with warnings and transition to enforcement once upgrade support is available and risk levels warrant it.

## 16. Supply-Chain Security in Development Environments

A developer environment can be a **software supply chain entry point**: package managers install third-party code, IDE extensions execute code, container images bundle toolchains, and post-create scripts run with user privileges.

### 16.1. Essential Guardrails

| Risk | Mitigation |
|---|---|
| Dependency substitution / hijacking | Trusted registries, lockfile integrity, provenance, and review |
| Mutable image tags changing contents | Pin digests where needed, build images centrally, update under control |
| Arbitrary post-install scripts | Policy, sandboxing, and dependency source review |
| Secrets entering repo or image | Secret scanning, `.gitignore`, secret broker, short-lived credentials |
| Risky IDE extensions | Supported extension allowlist, approved sources, and permissions |
| Over-privileged developer containers | Non-root by default, restrict `privileged`, avoid mounting host secrets |
| Unrevoked remote workspaces | TTLs, suspend/delete, quotas, credential revocation |
| End-of-life packages | Version lifecycle, CVE triage, upgrade PRs, and time-bound exceptions |
| Sensitive test data | Synthetic fixtures, data classification, isolation, cleanup |

### 16.2. Container Images and Reproducibility

A tag like `node:22` communicates a version channel but does not lock exact image updates. A digest identifies specific image content; however, architecture selection and rebuild cycles for vulnerability patching remain essential. **Pinning digests without an update strategy** risks leaving vulnerable base images in place.

Maintain **platform-supported base images** with published contents, update schedules, and compatibility tests per project type. Developers may still use custom images when justified, provided they comply with policy.

### 16.3. Exception Policy

A legacy application that only builds on an older JDK may need an exception. A well-governed exception must include:

- Responsible service owner.
- Technical justification and project scope.
- Risk analysis and compensating controls.
- Expiration date and upgrade plan.
- Policy-authorized approver.
- Alerts/scorecard tracking so it is not forgotten.

Never let exceptions become the indefinite default for all services.

## 17. Developer Experience: Avoid Turning Standards into Friction

A platform team can over-optimize for uniformity and forget its users. If every setup requires days of approval, or the default image for a lightweight frontend weighs 20 GB, developers will route around the standard.

### 17.1. Designing a Practical Support Path

- **One-page getting-started docs:** prerequisites, first command, expected output, support contact.
- **Specific failure feedback:** command, root cause, remediation, required permissions, docs link.
- **Reusable building blocks:** shared scripts, registry profiles, base images, package proxies.
- **Check only what is needed:** do not install a database for a static frontend project type.
- **Optimize the common path:** dependency caching, prebuilt images, incremental builds.
- **Support real hardware:** Windows/WSL, macOS ARM, Linux, and remote when demand justifies it.
- **Provide an escape hatch:** documented exception process and how to declare non-standard toolchains.

### 17.2. Standardize by Capability, Not Technology Label

Two teams may both build REST APIs in different languages. Developers should still get the same **capabilities**:

- Create an API from a template.
- Know which runtime versions are supported.
- Run unit/integration tests and linters via documented commands.
- Provision database/queue sandboxes per permissions.
- Access the service catalog, docs, dashboards, and pipelines.
- Deploy through workflows with consistent guardrails, accountability, and auditability.

This standardizes **experience and output quality** without forcing every team onto one build tool.

## 18. Operating Standards Over Time

No standard is permanent: runtimes reach end of life, frameworks release new versions, container base images receive CVEs, and team needs evolve.

### 18.1. Owners and Update Cadence

| Item | Suggested Responsibility |
|---|---|
| **Profile / Golden path** | Platform Developer Experience team |
| **Runtime support matrix** | Platform + tech leads + security |
| **Direct service dependencies** | Service owner |
| **Base images / tool bootstrap** | Platform or toolchain specialists |
| **Registry / credentials / security policy** | Security, IAM, artifact platform |
| **Local service mocks / fixtures** | Service owner with platform scaffolding support |
| **Compatibility testing** | Platform tests profiles; service owner tests specific projects |
| **Exceptions / roadmap** | Owner proposes, authorized party approves and tracks |

### 18.2. Profile Version Lifecycle

~~~text
PROPOSED -> PILOT -> SUPPORTED -> MAINTENANCE -> DEPRECATED -> RETIRED
                         |                             |
                         +------ SECURITY UPDATE ------+
~~~

This is an **example profile governance model an IDP can adopt**, not an enum of a specific product. Each profile change should publish:

- Changelog and rationale.
- Compatibility level (patch/minor/major per organizational convention).
- Whether tool versions, image revisions, lockfiles, or commands changed.
- Affected projects, owners, and deadlines.
- Migration guide, automated PRs, or reviewable upgrade scripts.
- Exceptions and end-of-support dates.

Do not force-upgrade hundreds of repositories to a new runtime without testing and rollback; instead, use bots to open batched PRs, run CI, and track rollout status.

### 18.3. Detecting Drift

Common drift sources include:

1. A team changes its package manager or runtime without updating its profile.
2. The devcontainer image changes while the CI image does not.
3. The lockfile is stale or bypassed during dependency installation.
4. A build plugin pulls unlocked transitive versions.
5. Initialization scripts break after an OS or network change.
6. Projects forked from old templates stop receiving updates.

A **scorecard** can display profile version, runtime, lockfile, CI checks, and exceptions. Scorecards do not replace testing: a profile marked "compliant" on paper can still fail due to a registry outage or incompatible host architecture.

## 19. KPIs: Measuring Whether Standardization Reduces Friction

| Metric | Suggested Definition | What It Tells You |
|---|---|---|
| **Time to first successful build** | Median/P95 from starting setup to first passing build | Is onboarding fast? |
| **Time to first local test** | Time until standard unit/integration tests run | Are tools and service dependencies easy to use? |
| **Bootstrap success rate** | Setups passing final smoke test / total valid setups | Is the profile reliable? |
| **Setup support tickets** | Monthly setup tickets per developer or new service | Are recurring issues needing platform fixes? |
| **Environment drift rate** | In-scope projects not matching baseline/tool versions / total measured projects | Are standards actually adopted? |
| **Lockfile compliance** | Projects with valid lockfiles and CI lock enforcement / projects requiring locks | Are dependencies controlled? |
| **Profile adoption** | New projects using supported golden paths / total eligible new projects | Is the product being chosen? |
| **Dependency update lead time** | From approved update availability to PR/test/rollout completion | Are updates practical? |
| **Security exception age** | Age and count of overdue exceptions | Is risk accumulating? |
| **CI/local reproducibility incidents** | Incidents caused by toolchain/lock/platform mismatches in period | Are "works on my machine" errors dropping? |
| **Developer task success** | Users completing setup, test, debug with docs/CLI in usability studies | Does the experience deliver real value? |
| **Remote workspace utilization** | Active usage time / provisioned capacity | Are workspace costs optimized? |

### 19.1. Numerical Example

A team pilots two profiles across **40 valid bootstrap attempts**; **34 complete the smoke test without intervention outside documentation**, while 6 hit proxy configuration or native package errors:

~~~text
Bootstrap success rate = 34 / 40 × 100% = 85%
Bootstrap failures = 6 / 40 × 100% = 15%
~~~

If median time-to-first-build drops while P95 stays high, slice by **operating system, project type, registry permissions, and network quality**. Averages can hide a developer segment blocked on one specific platform.

### 19.2. Do Not Mistake Forced Template Adoption for Success

High adoption where every team forks and rewrites configuration after project creation signals that the golden path does not fit real needs. Also measure **custom override rates**, platform support touchpoints, task completion, and qualitative feedback.

Do not pursue a target of exactly one toolchain: controlled diversity can be the right choice when the organization runs frontend, backend, data, and infrastructure workloads with genuinely different needs.

## 20. Rollout Roadmap for Standardization by Project Type

A phased plan:

1. **Assess current state:** inventory project types, active runtimes/build tools, onboarding failures, developer OSes, and security requirements.
2. **Pick two common project types to pilot:** e.g., Node.js API and Java backend; avoid covering every stack at once.
3. **Design the contract:** versions, lockfiles, commands, local services, secrets, support matrix, smoke tests, and owners.
4. **Build golden-path templates:** generate code, manifests, wrappers, docs, CI, service catalog descriptors, and sandbox provisioning hooks.
5. **Test across environments:** fresh machines, local containers, CI, and remote workspaces if supported; cover common OS/architectures.
6. **Add doctor and feedback:** verify setup, handle proxies/certificates/registries, and surface missing permissions.
7. **Set appropriate guardrails:** mandatory version/lockfile/security baselines; time-bound exceptions with owners and reviews.
8. **Provide migration paths:** PR bots, upgrade guides, compatibility CI; do not force legacy rewrites without capacity.
9. **Measure experience:** bootstrap success, time-to-first-build, support tickets, local/CI drift, and task success.
10. **Expand based on demand:** add frontend, Python, Go, and IaC/data profiles once user volume and maintainers are ready.

**End goal:** when opening any new repository, a developer can answer "which runtime is used, how do I run it, which services does it need, where do I get permissions, and whom do I ask when it breaks" without tribal knowledge.

## 21. Hands-on Exercise: Designing Two Standard Environments

**Context:** A company has three development teams:

- Team A builds a TypeScript frontend using Node.js, with both npm and pnpm in circulation and occasional lockfile breakages.
- Team B builds a Java REST API with PostgreSQL; some engineers use a global Gradle install while others use the wrapper.
- Team C maintains a Python worker that connects to object storage and occasionally processes real data on local laptops.

Developers use macOS ARM64, Windows/WSL2, and Linux x86_64. CI runs on Linux. The platform team wants to launch its first two golden paths and a shared dependency policy.

**Requirements:**

1. Select two project types for the pilot and justify your choices based on user count, onboarding frequency, risk, and maintainability; you do not have to pick the "newest" stack.
2. List at minimum **runtime, package manager/build tool, lockfile, linter/test, local services, secrets, and host matrix** for each profile.
3. Design `setup`, `doctor`, `run`, `test`, and `build` with preconditions and expected outputs.
4. For Node.js, explain why setting `engines` in the package manifest alone does not lock the runtime or dependencies.
5. For Java, explain the distinct roles of the Gradle Wrapper, Java toolchain, and dependency locking.
6. For the Python worker, define a policy to protect test data and manage object-store permissions, even if it is not part of the pilot golden path yet.
7. Build a test matrix for Linux, macOS ARM64, and Windows/WSL2. Where an environment is unsupported, state the alternative.
8. Propose three CI checks, two supply-chain protections, and a profile upgrade process when a CVE hits a base image.
9. Design a dashboard with two technical quality KPIs and two Developer Experience KPIs; specify denominators and slicing dimensions.

**Solution Hints:** If A and B create new projects most frequently, pilot the TypeScript frontend and Java REST API profiles. For TypeScript, pick a single package manager and lockfile; verify runtime version, frozen installs, lint/test/build. For Java, commit the wrapper, choose a compatible JDK version, lock dependencies appropriately, and use an isolated test DB container or sandbox. For Python, use synthetic fixtures and a secret broker instead of production data and tokens. Profiles need a doctor and setup with clear errors; CI validates lockfiles, versions, tests, and image/registry policies. Measure time-to-first-build, bootstrap success, drift, and time-to-resolve setup tickets by project type and OS.

## 22. Self-Check Questions

1. Why is standardizing by **project type** usually more effective than forcing every repository onto one Dockerfile and one language?
2. Distinguish between runtime, build tool, direct dependencies, transitive dependencies, and service dependencies.
3. Is a `package.json` with version ranges enough to reproduce a dependency tree? Why or why not?
4. How does the Gradle Wrapper solve a different problem from Java toolchains or dependency locking?
5. Why do container image tags not guarantee immutable contents? Does digest pinning solve all security issues?
6. When using a devcontainer, why can local never be assumed identical to production?
7. What should be declared in a supported host matrix to avoid ARM64 and Windows/WSL surprises?
8. When are local mocks sufficient, and when are integration tests with an isolated real database or queue needed?
9. Why should `doctor` be separated from side-effecting commands like `setup` or `reset`?
10. Why must production secrets never be committed to `.env.example` or dev images?
11. What process should support a team that needs a JDK outside the supported matrix?
12. How do you keep versions aligned across devcontainer, CI, and manifests?
13. Why can minimizing the number of runtime versions at all costs reduce productivity instead of increasing it?
14. Why do lockfiles not replace provenance checks, vulnerability scanning, and dependency reviews?
15. Which metrics distinguish "widely used templates" from "genuinely easier onboarding"?
16. If a profile supports Linux x86_64 but fails on macOS ARM64, how should the team handle and communicate this?
17. How do development environments connect to the service catalog, self-service APIs, golden paths, and guardrails?
18. When a base image has a new vulnerability, why must updates both be tested and preserve a rollback path?

## Conclusion

**Standardizing development tools and dependencies by project type** produces development environments that are **understandable, verifiable, reproducible within declared bounds, and upgradable**. Effective standards do not force every team onto the same technology; they unify the contract around runtimes/toolchains, lockfiles, setup–test–build commands, supporting service provisioning, permissions, and actionable error messages.

Within an **Internal Developer Platform**, these standards become **golden paths** integrated with **templates, the service catalog, self-service APIs, guardrails, and platform operations**. A good environment does more than pass a build on day one: developers must be able to update dependencies safely, work on supported hardware, locate documentation and owners, and complete daily development tasks with minimal friction.
