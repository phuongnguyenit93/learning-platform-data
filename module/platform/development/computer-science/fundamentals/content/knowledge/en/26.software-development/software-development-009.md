# Dependencies, Configuration, and Environment Reproducibility

In software development, a program consists of more than the lines of code written by a team. To run, it also relies on libraries, compilers, operating systems, environment variables, database services, seed data, and many other conditions. If these inputs change uncontrollably, the exact same source code may run properly on person A's machine yet fail on person B's machine or in the deployment environment.

This lesson belongs to the **Software Development** chapter of **COMPUTER_SCIENCE_FUNDAMENTALS**, aligned with building computer science foundations through computational thinking, information representation, logic, algorithms, data structures, and complexity; while connecting to how programs execute on operating systems, networks, and databases. The focus is on three closely related problems: **dependency management**, **configuration design**, and **reproducing environments** for reliable software development, testing, building, and operations.

After this lesson, learners can:

- Classify direct, indirect, build-time, and runtime dependencies.
- Read dependency graphs; explain versions, compatibility ranges, and lockfiles.
- Distinguish configuration from program code, business data, and secrets.
- Write a configuration contract, validate configuration inputs, and manage differences across environments.
- Design a workflow to rebuild an environment from specified source code, lockfiles, tools, and data.
- Recognize causes of the "works on my machine" phenomenon and how to investigate them.
- Understand differences between reproducing an **environment**, reproducing a **build process**, and producing a **byte-for-byte identical artifact**.

## 1. From source code to a runnable program

Consider an ordering application with identical source code on a developer's laptop and a CI (Continuous Integration) machine. On the personal machine the app runs, yet CI reports a missing module error; after fixing that, the staging environment fails to connect to the database.

There are at least three questions to answer:

1. **Dependencies:** Which libraries, tools, services, and versions does the program require?
2. **Configuration:** For the same build of a program, which values must each environment supply to run properly?
3. **Reproducibility:** Can another person or an automated machine set up the running conditions again and obtain equivalent results?

This can be visualized:

~~~mermaid
flowchart TB
    S["Source code and test code"] --> B["Build / run process"]
    D["Libraries + locked version graph"] --> B
    T["Toolchain + OS + architecture"] --> B
    C["Properly supplied config and secrets"] --> B
    X["External services + schema + data"] --> B
    B --> A["Artifact / running program"]
    B --> R["Test results"]
~~~

The diagram does not mean every input should be baked straight into the artifact. For instance, database passwords are **runtime configuration** and should not be packaged into the build output.

A useful mental model:

~~~text
Result = F(
  source code,
  dependency graph,
  toolchain,
  operating system and architecture,
  configuration,
  external service state and data,
  variable factors such as time / randomness / network
)
~~~

If you want repeatable results, you must identify and control the inputs that influence them; storing only source code in Git is not enough.

## 2. What actually is a dependency?

A **dependency** is something a software component needs to build, test, run, or perform its function correctly. Some dependencies reside in the same process, while others live on another machine; some are downloaded by a package manager, while others are provided by the deployment platform.

| Kind | Examples | If missing or mismatched version |
| --- | --- | --- |
| Runtime libraries | HTTP library, JSON parser, PostgreSQL driver | Fails to start, wrong API, changed behavior |
| Development libraries | Test runner, linter, formatter | Cannot run tests or quality checks |
| Build tools | Compiler, JDK, Node.js, bundler | Compilation error, different artifact format |
| System dependencies | `libc`, OpenSSL, native libraries | Cannot load binaries, ABI errors |
| External services | PostgreSQL, Redis, message queues, payment APIs | Connection errors, differing data or contracts |
| Data and schemas | Migrations, sample data, currency codes | Query errors, skewed tests |
| Operational conditions | File permissions, network ports, certificates, DNS | Behaves differently across machines |

A dependency can be **direct** or **transitive** (indirect).

For example, the application declares library A, library A uses B, and B uses C:

~~~mermaid
flowchart TD
    APP["Ordering app"] --> A["HTTP library A"]
    APP --> DB["Database driver D"]
    A --> B["Parser B"]
    B --> C["Utility C"]
~~~

A and D are direct dependencies of the application; B and C are transitive. The application is still impacted when B or C has compatibility bugs or vulnerabilities, even though the developer did not import them directly.

Some ecosystems also categorize:

- **Development dependencies:** needed only for development tasks like testing or documentation generation.
- **Runtime/production dependencies:** needed to run the deployed software.
- **Optional dependencies:** if missing, a capability can be disabled instead of halting the entire program.
- **Peer dependencies:** a package expects the consuming environment to supply a shared library version, common in plugins/frameworks.
- **Build-time dependencies:** used to create artifacts, and may no longer be needed after building.

These labels are ecosystem conventions; one cannot assume a development dependency is always harmless in production. For example, a TypeScript app must be compiled before running, so the compiler is still required during the **build stage**, even if absent from the **runtime container**.

## 3. Versions and the compatibility problem

Versions are used to identify packages, specify acceptable ranges, and support controlled updates.

### 3.1. Semantic Versioning

The Semantic Versioning (SemVer) convention is commonly written as:

~~~text
MAJOR.MINOR.PATCH
  3  .  8  .  2
~~~

Under SemVer when a project genuinely follows it:

- **PATCH:** bug fixes without intentionally breaking API compatibility.
- **MINOR:** backward-compatible feature additions.
- **MAJOR:** may introduce incompatible API changes.

This is a publisher's commitment, **not a mathematical proof** that two versions are definitely compatible. A patch release can still contain bugs; projects not following SemVer may number versions differently. For `0.x` releases, SemVer grants broader leeway to change, so API stability assumptions cannot be mechanically applied.

### 3.2. Declared version vs. installed version

Example in an npm project:

~~~json
{
  "dependencies": {
    "example-library": "^2.4.1"
  }
}
~~~

The `^` symbol usually permits compatible releases according to package manager rules—for `2.4.1`, versions from `2.4.1` up to before `3.0.0`. The `~` symbol usually permits a narrower range, such as `2.4.1` up to before `2.5.0`.

However, this declaration **does not uniquely determine** which version gets resolved at every point in time. Today it may pick `2.4.3`, next week `2.5.0`, unless version locking and proper resolution are in place.

Three levels must be distinguished:

1. **Version constraint:** set of acceptable versions, such as `^2.4.1`.
2. **Resolved dependency graph:** exact version of every package, including transitive dependencies.
3. **Installed files:** the actual bytes downloaded, unpacked, and used during the build.

Two systems can declare the same constraint yet resolve different graphs. Even when versions match, untrusted download sources or different installation methods can still cause divergent results.

## 4. What does a lockfile solve?

A **lockfile** records the result of dependency resolution so subsequent installations can reuse the chosen version graph. Depending on the ecosystem, it also records download URLs, checksums/integrity hashes, platform metadata, or related details.

Common filenames:

| Ecosystem | Intent declaration | Common locking mechanism |
| --- | --- | --- |
| npm / Node.js | `package.json` | `package-lock.json` |
| Yarn / Node.js | `package.json` | `yarn.lock` |
| pnpm / Node.js | `package.json` | `pnpm-lock.yaml` |
| Python | `pyproject.toml` or input requirements | `uv.lock`, `poetry.lock`, or version- and hash-pinned requirements files |
| Rust / Cargo | `Cargo.toml` | `Cargo.lock` |
| Java / Gradle | `build.gradle(.kts)` | Dependency locking and verification metadata per project config |

**These lockfiles are not interchangeable.** Each must be read and generated using the right tool and ecosystem convention.

For an npm application, the basic workflow is:

~~~bash
# Initially resolve dependencies and create/update the lockfile:
npm install

# Commit both package.json and package-lock.json.

# CI or environment setup machine: install strictly from lockfile.
npm ci

# Run the test step declared by the project.
npm test
~~~

In npm, *`npm ci`* is designed for clean installs, uses the existing lockfile, and errors if the dependency declaration mismatches the lockfile under the tool's rules. It may delete and recreate the installed packages directory; therefore, run it only in the proper environment and working directory.

**Why not just use `npm install` in CI?** A regular install command may update resolution results or the lockfile depending on project state and tool version. CI should operate on a **reviewed and committed graph**, preventing results from changing solely due to execution time.

### 4.1. What a lockfile does not automatically guarantee

Lockfiles are essential, yet do not mean complete reproducibility:

- Runtime, package manager, or compiler versions may differ.
- Packages with install scripts may fetch extra network data or generate platform-dependent files.
- Native libraries may compile differently across CPU architectures or operating systems.
- Artifacts in package registries may be deleted, moved, or become unreachable.
- Databases, external APIs, environment variables, and sample data are not inside the lockfile.
- A lockfile can pin **a version with a known vulnerability**; pinning versions does not automatically patch security issues.

Hence, lockfiles must be combined with control over download sources, tools, platforms, and update workflows.

### 4.2. Applications and libraries have different needs

For **deployed applications**, you typically want to reuse the exact tested graph via a lockfile.

For **libraries consumed by other projects**, you must also test compatibility across the published version range, because consumers may resolve different graphs. The library team's lockfile enables repeatable testing on the library project, but cannot lock packages on behalf of every consuming application.

## 5. Controlled dependency updates

Without updates, a project accumulates bugs and vulnerabilities. With unverified bulk updates, a project can break even when main source code has not changed. A sensible cycle is:

1. **Inventory:** know direct and transitive dependencies and their current versions.
2. **Identify update reason:** security patch, bug fix, platform support, or new capability.
3. **Evaluate changes:** read release notes, API changes, environment requirements, and impact scope.
4. **Bounded change:** update declarations and lockfile through the package manager.
5. **Verify:** clean install, run tests, contract tests, and affected features.
6. **Monitor rollout:** observe errors, performance, and prepare rollback capability.

Automated update proposals can run on a schedule, yet still require inspection before acceptance. Vulnerability scanners provide signals for prioritization; an alert should be evaluated by exploitability, usage scope, and actual application code paths.

**A common mistake:** running an update command that forces all packages, seeing installation succeed, and concluding it is safe. Installation success only proves the dependency resolver found a set of packages satisfying constraints; it does not prove application behavior is unchanged.

## 6. What is configuration and where does it live?

**Configuration** consists of values that determine how a software build operates in a specific context without modifying its source code.

Examples:

- HTTP port: `3000` locally; `8080` in a container.
- Connection address: local PostgreSQL instance or provisioned staging server.
- Log level: `debug` in development, `info` in production.
- Feature flags: enabling a feature for a trial cohort.
- Service timeouts: 2 seconds vs. 5 seconds depending on operational goals.
- API keys, passwords, or tokens: these are **configuration secrets**, requiring separate management.

Concepts often confused must be separated:

| Subject | Examples | How to manage |
| --- | --- | --- |
| **Source code** | Order total calculation algorithm | Versioned in repository |
| **Non-sensitive configuration** | `PORT=3000`, `LOG_LEVEL=info` | Documented declarations, validated |
| **Secrets** | `DATABASE_PASSWORD`, `API_TOKEN` | Supplied via secret store or secure platform channel |
| **Business data** | Orders, balances, inventory | Stored and protected by data systems |
| **Schemas and migrations** | Create `orders` table, add indexes | Tracked changes, applied with control |
| **Ephemeral state** | Cache, temp files, sessions | Defined lifecycle, cleanup, and recovery |

Do not hardcode environment-specific values directly in code:

~~~js
// Causes issues when switching environments:
const databaseHost = "localhost";
const debugMode = true;
~~~

A suitable design approach:

~~~js
const databaseHost = requireEnv("DATABASE_HOST");
const debugMode = parseBoolean(process.env.DEBUG_MODE, false);
~~~

In this example, *`requireEnv`* and *`parseBoolean`* are project-defined validation helpers. The key point is that **code describes only how to read and validate configuration; actual values are provided at runtime**.

Not every parameter should become configuration. If a value is a business rule invariant across all environments, allowing arbitrary overrides can create hard-to-verify combinations. Only configure what genuinely varies by context or has clear ownership.

## 7. Defining a configuration contract

Configuration also has a **contract**, much like an API: name, data type, value domain, units, default, constraints, and behavior when invalid.

| Variable | Type | Required? | Example / rule |
| --- | --- | --- | --- |
| `APP_ENV` | enum | No | `development`, `test`, `staging`, `production` |
| `PORT` | integer | No | `1–65535`, default `3000` |
| `DATABASE_URL` | URL | Yes | Valid PostgreSQL URL |
| `REQUEST_TIMEOUT_MS` | integer | No | `100–60000`, default `5000` |
| `LOG_LEVEL` | enum | No | `debug`, `info`, `warn`, `error` |
| `PAYMENT_API_TOKEN` | string secret | Feature-dependent | Required only when payment integration is enabled |

For URLs, protocol, hostname, and TLS policies per environment must also be checked; a string accepted by a `URL` parser does not ensure a safe or intended connection target.

### 7.1. Reading and validating at startup

The following TypeScript snippet illustrates avoiding scattered raw string environment variables throughout an application:

~~~ts
type AppEnv = "development" | "test" | "staging" | "production";
type LogLevel = "debug" | "info" | "warn" | "error";

interface AppConfig {
  appEnv: AppEnv;
  port: number;
  databaseUrl: string;
  requestTimeoutMs: number;
  logLevel: LogLevel;
}

function required(name: string): string {
  const value = process.env[name]?.trim();
  if (!value) {
    throw new Error("Missing required configuration: " + name);
  }
  return value;
}

function integerInRange(
  name: string,
  fallback: number,
  min: number,
  max: number
): number {
  const raw = process.env[name];
  if (raw === undefined) return fallback;
  if (!/^[0-9]+$/.test(raw)) {
    throw new Error("Invalid integer configuration: " + name);
  }
  const n = Number(raw);
  if (!Number.isSafeInteger(n) || n < min || n > max) {
    throw new Error("Out-of-range configuration: " + name);
  }
  return n;
}

function oneOf<const T extends readonly string[]>(
  name: string,
  options: T,
  fallback: T[number]
): T[number] {
  const value = process.env[name] ?? fallback;
  if (!options.includes(value)) {
    throw new Error("Invalid configuration: " + name);
  }
  return value;
}

function readConfig(): Readonly<AppConfig> {
  const databaseUrl = required("DATABASE_URL");
  const parsed = new URL(databaseUrl);
  if (!["postgres:", "postgresql:"].includes(parsed.protocol)) {
    throw new Error("DATABASE_URL must use PostgreSQL protocol");
  }

  return Object.freeze({
    appEnv: oneOf(
      "APP_ENV",
      ["development", "test", "staging", "production"] as const,
      "development"
    ),
    port: integerInRange("PORT", 3000, 1, 65535),
    databaseUrl,
    requestTimeoutMs: integerInRange(
      "REQUEST_TIMEOUT_MS", 5000, 100, 60000
    ),
    logLevel: oneOf(
      "LOG_LEVEL",
      ["debug", "info", "warn", "error"] as const,
      "info"
    ),
  });
}

const config = readConfig();
~~~

Important principles in this example:

- **Read once at the startup boundary**, transforming into a strongly typed object; other components receive `config` via parameters or injected dependencies.
- **Validate when reading:** `PORT="abc"`, `PORT=0`, and `PORT=70000` are rejected before opening a socket.
- **Distinguish missing from invalid:** an omitted `PORT` may use a default; `PORT` set to an empty string is treated as a configuration error.
- **Report the failing variable name**, avoiding printing secret contents in error messages.
- **Never log the entire config object** because it may contain passwords embedded in `DATABASE_URL`.

In a real application, invalid URL errors must also be handled cleanly by startup error reporting, alongside TLS requirements, secrets, and other constraints. A schema validation library can be used to define the contract; what matters is clear, centralized validation rules.

### 7.2. Defaults and precedence order

A project may receive the same setting from multiple sources: command-line flags, environment variables, config files, and default values. Without a defined precedence order, behavior becomes unpredictable.

Example of **one possible policy choice**:

~~~text
Command-line flags
    > Environment variables
    > Environment-specific config file
    > Safe default values
~~~

This is an **illustrative policy**, not a mandatory rule of every framework. Applications should document their actual precedence policy and avoid two config sources silently overriding critical values.

Never default a sensitive password or a production address. Missing required secrets should cause the program to **fail fast and clearly name the missing field**.

## 8. Environment separation and secret management

Common environments:

| Property | Local | Test/CI | Staging | Production |
| --- | --- | --- | --- | --- |
| Goal | Fast development | Repeatable testing | Near-real testing | Serving users |
| Data | Sample data | Isolated fixtures | Suitable test data | Real data |
| Permissions | Test accounts | Minimum needed to run tests | Near-real, restricted | Strict least privilege |
| Secrets | Short-lived local secrets | Dedicated CI secrets | Staging secrets | Production secrets |
| Logs | Can be detailed | Focused on diagnostics | Supports verification | Sensitive data controlled |

Environments should run the same **product logic and packaging** as closely as possible. Still, staging cannot guarantee identical behavior to production if load scale, network permissions, data, service providers, or system topology differ.

### 8.1. `.env` and `.env.example` files

A *`.env`* file commonly helps load environment variables during local development. Not every runtime loads *`.env`* automatically; that depends on the launcher tool or a variable-loading library.

Example of a **template file without real secrets**:

~~~dotenv
# .env.example: describes variable names and illustrative local values only
APP_ENV=development
PORT=3000
LOG_LEVEL=debug
REQUEST_TIMEOUT_MS=5000
DATABASE_URL=postgresql://app:local_only@localhost:5432/orders
~~~

Key practices:

- Commit *`.env.example`* so newcomers know what configuration is required.
- Never commit *`.env`* files containing secrets or sensitive endpoints; add appropriate ignore patterns.
- Example password *`local_only`* is solely to illustrate an isolated local environment—**never use it on public machines or real data**.
- Do not rely solely on *`.gitignore`*: if a secret was ever committed, follow organizational procedures to revoke/rotate the secret and scrub history.
- CI and production obtain secrets via a secret store or secure platform injection with access control and rotation policies.
- Never store secrets in Docker images, repositories, logs, shared URLs, screenshots, or public test outputs.

Secret management tools do not make a system completely secure by themselves. Read permissions, expiration, auditing, transport security, and log-leakage risks still require design.

### 8.2. When to use feature flags?

A **feature flag** is a form of behavior-controlling configuration, such as enabling a new feature for 5% of users. Distinguish:

- **Operational configuration:** endpoints, timeouts, connection pool sizes.
- **Feature flags:** conditions toggling feature code paths, which may change frequently.
- **Business rules:** legal conditions, pricing policies, or permissions needing explicit owners and change processes.

Flags increase the number of test combinations. Assign names, owners, defaults, cleanup deadlines, and fallback rules when the flag provider is unresponsive.

## 9. "Environment reproducibility" has multiple levels

Three related concepts need to be kept distinct:

1. **Environment reproducibility:** rebuilding an environment with equivalent tools, services, configuration, and data to run or test.
2. **Build reproducibility:** from defined inputs, the build process can be repeated predictably and yields functionally equivalent artifacts.
3. **Bit-for-bit reproducible build:** two builds from defined inputs produce artifacts with **byte-for-byte identical contents**, so cryptographic checksums match.

The third level is stronger than the first two. A program can run identically even if a ZIP archive carries different timestamps, or a binary embeds different build paths. That achieves functional equivalence without achieving byte-for-byte identity.

A related concept is a **hermetic build**: a build process attempting to use only declared inputs, avoiding arbitrary reads from the host machine or external networks. A hermetic build is easier to analyze and reproduce, though it can still produce varying outputs if unhandled non-deterministic sources remain.

### 9.1. Layers requiring control

~~~text
Layer 1: Source      -> specific commit / tag / source contents
Layer 2: Packages    -> lockfile + integrity + package source
Layer 3: Toolchain   -> compiler / runtime / build tool versions
Layer 4: Platform    -> OS, CPU architecture, system libraries
Layer 5: Services    -> database, cache, message broker, schema
Layer 6: Data        -> fixtures, migrations, input datasets
Layer 7: Config      -> environment variables, flags, permissions, and secret references
Layer 8: Externality -> clock, randomness, network, DNS, timezone, locale
~~~

At Layer 7, **do not store actual secret values** in public records. Store references, names, versions, or safe fingerprints per policy; supply actual secrets only in authorized environments.

With the same commit and lockfile, if machine A uses a different Node.js version and machine B uses a different encoding, the application can still process Unicode or dates differently. This relates directly to **information representation** and **operating systems** in computer science.

## 10. Practical example: reproducing a Node.js project environment

Suppose a team has an order management service written in Node.js. The goal is for a newcomer cloning the repository to install exact dependency versions, run tests, and initialize a local database.

### 10.1. Specifying the runtime and package manager

A minimal layout:

~~~text
order-service/
├── .nvmrc
├── .env.example
├── .gitignore
├── package.json
├── package-lock.json
├── compose.yaml
├── src/
├── test/
└── db/
    └── migrations/
~~~

Example *`.nvmrc`*:

~~~text
22.14.0
~~~

This is an **illustrative version** showing how to pin an exact version, not a requirement that every project use Node.js 22.14.0. In real projects, choose a supported version suited to the application and align local, CI, and production.

Part of *`package.json`* may declare:

~~~json
{
  "name": "order-service",
  "version": "1.0.0",
  "private": true,
  "engines": {
    "node": ">=22.14.0 <23"
  },
  "scripts": {
    "start": "node src/server.js",
    "test": "node --test"
  },
  "dependencies": {
    "express": "5.1.0"
  }
}
~~~

This snippet assumes source code compatibility with those versions. The *`engines`* field provides constraint metadata whose enforcement depends on tool configuration; declaring it **does not guarantee** every environment automatically switches to that runtime.

Workflow for generating/syncing the lockfile and testing:

~~~bash
# Run after selecting the right Node.js and npm versions.
npm install
npm test

# Commit package.json + package-lock.json to version control.
# On a clean checkout or in CI:
npm ci
npm test
~~~

To ensure the team uses the same package manager, the chosen package manager version can be declared alongside runtime version-management tools. Do not manually edit the graph inside the lockfile.

### 10.2. Standing up supporting services with Compose

Example *`compose.yaml`* solely to run **local PostgreSQL**:

~~~yaml
services:
  db:
    image: postgres:16.8
    environment:
      POSTGRES_USER: app
      POSTGRES_PASSWORD: local_only
      POSTGRES_DB: orders
    ports:
      - "127.0.0.1:5432:5432"
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app -d orders"]
      interval: 5s
      timeout: 3s
      retries: 10
~~~

`127.0.0.1` binds the published port to the host's loopback interface in this local example; actual networking depends on the Docker environment. This password is demo data—never use it on public systems or real data.

~~~bash
docker compose up -d db
docker compose ps
~~~

A container being "running" does not mean the application inside is ready to accept connections. A **healthcheck** helps detect readiness to a degree. Even so, clients still need to handle transient connection failures, and tests may need to wait until the service is genuinely healthy before starting.

Two important limitations:

- The tag *`postgres:16.8`* is more specific than *`postgres:latest`*, yet a **tag can still be repointed to another image**. When stricter pinning is required, reference images by SHA-256 digest verified and recorded by the build system.
- The PostgreSQL image does not automatically define your application schema. Projects need versioned migrations and seed data; migration application order must be controlled.

Never treat deleting volumes and rebuilding databases as harmless experimentation in environments holding data you want to keep. For repeatable test suites, use an **isolated test database** and reset routines scoped strictly to test environments.

### 10.3. Having one clear configuration source

Application code reads environment variables as shown in section 7. Developers create *`.env`* from the template and enter appropriate local values. The project should document which tool loads *`.env`*; do not assume *`node src/server.js`* automatically loads that file across all versions and configurations.

When running in CI, environment variables are supplied by job config and secrets via a secret manager. The application knows only the **configuration contract**, not how each platform stores secrets.

### 10.4. Documenting a repeatable workflow

Good onboarding instructions might state:

~~~text
Prerequisites:
  - Installed the Node.js and npm versions chosen by the project.
  - Installed compatible Docker and Docker Compose.
  - Access to declared packages and container images.

Steps:
  1. Check out the commit to reproduce.
  2. Verify toolchain versions.
  3. Perform a clean dependency install from the lockfile.
  4. Start the declared local PostgreSQL service.
  5. Load non-secret configuration.
  6. Apply versioned migrations.
  7. Load fixtures if using a test database.
  8. Run tests, record results and commit ID.
~~~

Migration and fixture-loading commands are **project-specific scripts**; their names cannot be guessed. Provide clearly named scripts with expected inputs, outputs, and clean-data preconditions. A good repeatable workflow lets you tell which step failed.

## 11. What containers help with and what they leave unsolved

Containers package many runtime environment pieces: userspace, libraries, runtime, and application artifacts. This reduces drift between developer machines and deployment targets, yet a container **is not a complete virtual machine**; it still shares the host OS kernel and is affected by CPU architecture, network settings, volumes, permissions, and resource limits.

An illustrative Dockerfile:

~~~dockerfile
# Illustrative version. For strictly controlled builds,
# replace tag references with verified image digests.
FROM node:22.14.0-alpine

WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci --omit=dev

COPY --chown=node:node src ./src

USER node
EXPOSE 3000
CMD ["node", "src/server.js"]
~~~

This file highlights several ideas:

- Copy the package manifest and lockfile **before** source code to leverage dependency layer caching.
- Install strictly from the lockfile rather than re-resolving.
- Avoid running the application process as `root` when unnecessary.
- Ensure all files actually needed at runtime are copied into the image; for example, if the app needs migrations, templates, or assets, handle them as well.
- For apps needing TypeScript compilation, add a build stage with full build dependencies; a multi-stage build can copy only compiled artifacts and runtime dependencies into the final image.

**What a Dockerfile does not pin:** mutable image tags, package registry downloads, install-script outcomes, runtime config, secret values, external databases, host architecture, and network timing. To get closer to hermetic builds, place these inputs under appropriate controls.

Never bake tokens into a Dockerfile via layer-creating instructions, `ARG` variables for secrets, or shell printouts; these practices can leave secrets inside layer history or build logs. Use dedicated build-secret mechanisms when genuinely required.

## 12. Repeatable builds and determinism

A **deterministic** process yields the same output given the same specified inputs. This comes from algorithms and computer systems: if results vary due to an uncontrolled factor, that factor is a hidden input.

Common sources of non-determinism:

| Source | Example causing drift | Approach |
| --- | --- | --- |
| Time | Embedding current timestamps in build files | Pin time source using tool-supported conventions |
| Paths | Embedding absolute paths of the build machine | Normalize paths or strip unneeded metadata |
| Ordering | Iterating sets of files/objects in unstable order | Sort deterministically |
| Randomness | Generating random IDs inside artifacts | Fix seeds if appropriate or remove random values |
| Locale/timezone | Formatting dates, numbers, text differently | Specify locale and timezone where relevant |
| Native environment | Compiling with different CPU/compiler flags | Pin toolchain, architecture, and compiler flags |
| Network | Downloading latest resources at build time | Use controlled repositories and checksums |
| Concurrency | Race conditions altering outputs | Remove reliance on unguaranteed ordering |

Build tools may support variables like *`SOURCE_DATE_EPOCH`* or metadata normalization to stabilize artifacts. **Setting a variable alone is not enough** if the compiler, bundler, or plugin ignores it.

To verify **bit-for-bit reproducibility**, build the same inputs in two sufficiently independent environments, hash the artifacts, and compare:

~~~text
build A -> artifact A -> SHA-256: H1
build B -> artifact B -> SHA-256: H2

If H1 == H2:
  Both artifacts share the same SHA-256 hash
  (very strong evidence of identical contents).
If H1 != H2:
  At least one byte differs between the artifacts.
~~~

Matching hashes do not prove a program is **business-correct** or malware-free; they only compare contents and detect differences. To diagnose discrepancies, inspect archive contents, metadata, file ordering, debug symbols, and generated paths.

## 13. Dependencies on data, networks, and databases

An environment that can start an HTTP server but lacks the required schema is not yet an environment capable of testing business behavior.

### 13.1. Migrations and fixtures

- **Migration:** a versioned sequence of schema or data changes with explicit ordering and tracking.
- **Fixture:** a predefined test dataset, such as 3 products, 2 customers, and 1 order.
- **Seed data:** initial bootstrapping data; must be separated from real production system data.

Tests must know what state the database is in before running. For example, if a test relies on "product with ID=1" that only exists on one developer's laptop, that test cannot be reproduced in CI. Create data via fixtures or test-owned setup.

Production migrations require data controls, backup/recovery plans, and compatibility across application versions and schemas; never arbitrarily reset a real database to reproduce state.

### 13.2. External services and contracts

Payment APIs, email systems, or mapping services can change state and policies over time. If tests depend directly on live services, results can fluctuate due to rate limits, network issues, data, or provider API updates.

Common strategy:

- **Unit tests:** use fakes/stubs to verify internal rules.
- **Contract tests:** ensure requests/responses match expected contracts.
- **Integration tests:** use real test services or isolated containers with explicit versions and data.
- **End-to-end tests:** verify real workflows in a reasonably controlled environment.

Fakes keep tests stable but do not prove the real service honors the contract. Integration tests supply additional evidence, at higher cost, runtime, and flakiness.

## 14. CI/CD: where reproducibility is tested

CI plays a vital role because it executes workflows in an automated environment, avoiding reliance on a single personal machine. A basic pipeline includes these stages:

~~~mermaid
flowchart LR
    A["Checkout commit"] --> B["Set up toolchain"]
    B --> C["Install from lockfile"]
    C --> D["Start test services"]
    D --> E["Migrations + fixtures"]
    E --> F["Test + build"]
    F --> G["Store artifact + metadata"]
    G --> H["Deploy verified artifact"]
~~~

Design principles:

1. **Specify commit and toolchain** to know exactly what CI is verifying.
2. **Use clean installs from the lockfile**; jobs should not rely on a personal machine's package directory.
3. **Initialize services and test data** from versioned descriptions.
4. **Never place secrets in logs or artifacts**; grant least privilege per job.
5. **Fail fast**, keeping enough logs for diagnosis while masking sensitive values.
6. **Build artifacts once** and promote the exact same artifact across environments where appropriate, rather than rebuilding from source in every environment and resolving different dependencies.
7. **Record provenance:** commit, lockfile, toolchain, image digest, build ID, and artifact checksum.

If CI uses caching, cache is a performance optimization, not a **source of truth**. Cache keys must depend on relevant inputs (such as lockfiles and toolchain), and clean installation must still work when cache is invalidated.

### 14.1. Conceptual pipeline example

~~~yaml
jobs:
  verify:
    steps:
      - checkout: committed-source
      - setup-runtime: version-from-project
      - install-dependencies: from-lockfile
      - start-test-database: pinned-image
      - migrate-test-database: versioned-scripts
      - load-fixtures: deterministic-data
      - run-unit-and-integration-tests: true
      - build-artifact: true
      - record-build-metadata: true
~~~

This is **YAML pseudocode**, not runnable syntax verbatim on GitHub Actions, GitLab CI, or any specific provider. When implementing, translate into valid syntax for your CI platform, pin versions of used actions/plugins, and configure real permissions, secrets, and timeouts.

## 15. Software supply chain security

Dependencies represent external code or tools that can execute at build time and runtime. Installing packages can execute scripts; publisher accounts or package registries can be compromised; package names can be confused with typosquatted packages.

Measures to consider based on risk level:

- **Restrict trusted package sources:** configure registries and verify package names/publishers.
- **Pin verified graphs:** lockfiles, checking integrity hashes where supported by the ecosystem.
- **Limit build permissions:** prevent package install scripts from accessing unneeded tokens.
- **Scan dependencies:** detect versions with known vulnerabilities and prioritize remediation.
- **Track provenance:** know which source code, toolchain, and workflow built an artifact.
- **SBOM (Software Bill of Materials):** an inventory of software components, useful when tracing a vulnerability propagating through transitive dependencies.
- **Sign and verify artifacts:** where supported, verify publisher origin and integrity of received artifacts.
- **Rotate and isolate secrets:** limit blast radius if a job or library is compromised.

Mechanisms serve different roles: **hashes** detect byte alterations; **digital signatures** bind content to signing keys trusted by verifiers; **SBOMs** list declared components; **provenance** describes artifact origin and build process. No single mechanism absolutely proves an artifact is vulnerability-free.

## 16. Investigating "it still runs on my machine"

A good investigation starts from observed data, rather than immediately deleting package folders or reinstalling everything.

### Scenario A: Same code, module import error

**Symptom:** machine A succeeds; CI reports module not found.

Check sequentially:

1. Are both machines on the exact same commit and working directory?
2. Is the lockfile committed and aligned with the manifest?
3. Do both machines use the same package manager, runtime, and install flags?
4. Is the failing module declared directly or only present accidentally via a transitive dependency?
5. Did the app strip development packages even though they are needed at build time?

**Lesson:** Do not rely on packages "accidentally present" in `node_modules`. If code directly imports a package, declare it in the right dependency group.

### Scenario B: Fails only in staging

**Symptom:** local connects to PostgreSQL; staging times out.

Gather **non-sensitive diagnostic info**: redacted hostname/port, error timestamp, DNS resolution, network status, TLS policy, service readiness, permissions, and firewall rules. Do not print full `DATABASE_URL` or passwords into logs for "easier debugging."

**Lesson:** Syntactically valid configuration does not guarantee a successful connection. Operational dependencies such as networking, permissions, and service health must also be checked.

### Scenario C: Flaky tests

**Symptom:** same commit, same lockfile, yet outcomes vary over time.

Hypotheses to test:

- Tests rely on wall-clock time, default timezone, or locale.
- Leftover test data from previous runs.
- Tests share a database or network port, causing race conditions.
- Calls to external APIs depend on network stability.
- Non-deterministic data or iteration order.
- Reliance on stale caches or test execution order.

**Lesson:** Define both **initial state** and **boundary conditions** for tests. Lockfiles cannot fix race conditions or dirty state.

### Scenario D: Builds produce different checksums

**Symptom:** two pipelines with the same commit and lockfile produce artifacts with different SHA-256 hashes.

Compare compiler versions, build flags, image digests, architectures, timestamps, file ordering, absolute paths embedded in binaries, archive compression settings, and build plugins. If functional equivalence is the goal, state clear criteria; if bit-for-bit identity is the goal, every unstable byte source is a subject of investigation.

## 17. Team working habits

So that reproducibility does not depend on one individual, shared agreements are needed:

| Area | Useful agreement |
| --- | --- |
| Code management | Clear commits, never build from unidentified branches |
| Package management | Commit manifests and corresponding lockfiles |
| Toolchain | Document version and install method; CI matches it |
| Configuration | Document names, types, defaults, sources, and sensitivity |
| Secrets | Supplied via secure systems, never committed or logged |
| Test data | Reproducible migrations and fixtures |
| CI | Test clean installs, builds, and tests in documented environments |
| Releases | Record commit, checksum/digest, dependencies, and provenance |
| Incidents | Maintain a way to reproduce from deployed releases |
| Updates | Review vulnerabilities and compatibility on a regular cadence |

In monorepos or multi-service systems, different services may use different runtimes. Compatibility contracts between services and coordinated change workflows are then needed; you do not have to force every component onto one runtime or lockfile if the ecosystem does not support it.

## 18. Common mistakes and fixes

### 18.1. "Pushing code to Git makes it reproducible"

Git stores source code and many config files, yet does not freeze tools, environments, data, registries, or external services. Identify every input influencing the outcome.

### 18.2. "Use `latest` to always get the best version"

Referencing *`latest`* or mutable tags makes execution timing dictate which version is used. Establish deliberate update workflows with verification before switching.

### 18.3. "Having a lockfile means no security checks needed"

Lockfiles show what versions are in use, even when those versions are old and vulnerable. Scan, assess, update, and test periodically.

### 18.4. "Store all config in the repository for easy sharing"

Doing so can expose tokens, passwords, or private endpoints. Share **schemas and non-sensitive examples**, supplying secrets via proper channels with access control and lifecycles.

### 18.5. "Containers are identical everywhere"

Containers are still influenced by CPU architecture, kernel, volumes, networking, secrets, and external services. Pinning image digests and recording deployment conditions reduces drift, though does not eliminate every factor.

### 18.6. "A test just needs to pass once"

One green run does not prove stability. Reliable tests need known initial state, freedom from accidental ordering luck, and explainable results.

### 18.7. "Update all dependencies at once to be fast"

Many simultaneous changes make root-cause isolation difficult when things break. Update in deliberate batches, read notable changelogs, and test proportionally to risk.

## 19. Practice exercises

### Exercise 1 — Classify dependencies

A Java program uses an HTTP library, the JUnit test framework, JDK for compilation, PostgreSQL at runtime, and Redis for caching. Classify them by **build/test/runtime** roles, and identify which are out-of-process services.

*Hint:* A single dependency may participate in multiple phases. JDK is part of the toolchain; PostgreSQL and Redis hold independent state, schemas, or data outside source code.

### Exercise 2 — Find flaws in an npm workflow

A team has *`package.json`* without committing *`package-lock.json`*. Each developer runs *`npm install`*, and CI also runs *`npm install`*.

Explain why two people can end up installing different dependency graphs. Propose at least three changes to make installations more repeatable.

*Suggested answer:* generate/commit the lockfile; use *`npm ci`* in CI and clean setups; align runtime/package manager versions; verify package registries and install scripts; run automated tests after lockfile changes.

### Exercise 3 — Design a configuration contract

An email-sending service needs `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `RETRY_LIMIT`, and `LOG_LEVEL`. Build a table specifying type, required/optional, value domain, and sensitivity level. What must happen if `SMTP_PASSWORD` is missing when email sending is enabled?

*Suggested answer:* the password is a secret; missing a required value should fail startup of the component needing it or refuse to enable the feature per the published contract. Never auto-generate a default password.

### Exercise 4 — Reproduce a CI failure

CI reports `"relation orders does not exist"`, while the developer's machine runs fine. List hypotheses and verification steps.

*Suggested answer:* differing database URL/schema, migrations not run or applied out of order, schema permissions, test database uninitialized, tests accidentally hitting a pre-existing local database.

### Exercise 5 — Determinism

A script writes a JSON file containing an object's keys, the current time, and a random UUID. Two runs with identical inputs yield files with different checksums. Identify the sources of non-determinism and propose ways to stabilize test artifacts.

*Suggested answer:* sort keys deterministically; inject a fake clock or fixed timestamp in tests; pass deterministic IDs or fixed seeds; normalize serialization.

### Exercise 6 — Supply-chain investigation

A transitive library has a security vulnerability, yet the application does not import it directly. Explain how to trace the path to that library, identify the actual installed version, and choose an update strategy.

*Suggested answer:* inspect dependency tree tools and the lockfile; cross-check the advisory; trace dependency paths and usage sites; update the relevant direct package or apply compatible mitigations; run tests and document the decision.

### Exercise 7 — Design a release checklist

Create a checklist of at most ten items so a team can reconstruct the exact application build deployed to production two weeks ago. Pay special attention to **artifacts**, **toolchain**, **non-secret config**, and **migrations**.

*Suggested answer:* commit SHA, dependency lockfile, toolchain version, image digest, artifact SHA-256, build ID, migration version, target environment, secret version references, test/verification results.

## 20. Pre-handover checklist

- [ ] Specific source code and commit known.
- [ ] Direct dependencies clearly declared and properly classified as build/test/runtime.
- [ ] Lockfile or ecosystem-equivalent locking mechanism present, committed, and verified.
- [ ] Versions recorded for runtime, package manager, build tools, and platform requirements.
- [ ] Configuration contract documented: name, type, value domain, default, and source.
- [ ] Secrets supplied separately, absent from Git, artifacts, and logs.
- [ ] Isolated setup exists for supporting services, migrations, and test data.
- [ ] CI performs repeatable clean installs, tests, and builds.
- [ ] Builds/releases record artifact, checksum, toolchain, and provenance metadata.
- [ ] Process exists for updating dependencies and assessing supply-chain risks.
- [ ] Reproducibility boundaries regarding networks, data, time, and external systems are understood and documented.

## 21. Key takeaways

**Dependencies** answer what the software needs; **configuration** answers how the program should operate in a given environment; **reproducibility** lets others rebuild specified conditions and verify outcomes. All three must be designed together, because locking library versions cannot compensate for misconfiguration, and complete configuration cannot fix uncontrolled toolchains and test data.

Core computer science thinking appears directly in this work: **specify inputs, define contracts, eliminate hidden state, control non-determinism, and verify outputs**. When a team can clearly answer "where was this build created from, with what, under what conditions, and how far is it repeatable?", software becomes far easier to maintain, test, and troubleshoot.
