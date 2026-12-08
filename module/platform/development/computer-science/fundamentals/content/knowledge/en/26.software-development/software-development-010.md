# Continuous Integration, Release Packaging, and Pre-Production Checks

A program that runs properly on a developer's machine will not necessarily run properly when the whole team edits code together, on a test server, or when real users access it. To deliver a software change to users in a controlled manner, a development team needs a process that answers three questions:

1. **Does the new code integrate cleanly with the rest of the system?**
2. **Which exact version are we planning to release, and from which source code and dependencies was it built?**
3. **Is there sufficient evidence to trust that this version meets requirements before putting it into service?**

**Continuous Integration (CI)** helps catch errors early when merging changes. The **release process** builds and identifies a deliverable version. **Pre-production checks** verify quality, configuration, security, data compatibility, and operability in an environment close to production.

This is a foundational software development topic in computer science: it connects source code, testing algorithms, dependency graphs, operating systems, networking, databases, and system deployment operations.

## 1. Distinguishing integration, build, release, and deployment

The terms below often appear together yet represent distinct activities.

| Concept | Key question | Typical outcome |
| --- | --- | --- |
| **Integration** | Do new changes work with other changes? | Shared codebase checked continuously |
| **Build** | Can a runnable program be produced from source? | Compiled files, library packages, container images |
| **Test** | Does behavior satisfy expected conditions? | Test results, failure reports |
| **Release** | Which version is prepared, verified, and published as usable? | Version number, release package, changelog |
| **Deploy** | Into which environment is that version placed? | Application installed/running in target environment |
| **Operate** | After deployment, does the system meet objectives? | Metrics, logs, alerts, incident response |

**Releasing and deploying do not necessarily happen at the same time.** A team can publish a library package to a package registry before any application uses it. A web service can be deployed to production first and have its feature enabled for users later via a feature flag.

### 1.1. CI, Continuous Delivery, and Continuous Deployment

- **Continuous Integration:** team members integrate small changes frequently into a shared branch; each change is automatically built and checked for early feedback.
- **Continuous Delivery:** the system keeps software in a releasable state; most verification and preparation steps are automated, though promoting to production may require human decision/approval.
- **Continuous Deployment:** every change passing defined quality gates can be automatically deployed to production without manual approval for each release.

Both Continuous Delivery and Continuous Deployment rely heavily on CI, yet **CI success does not automatically mean safe to deploy**. A build can pass unit tests while still containing bad configuration, incompatible schema changes, or bugs triggered only by real data.

### 1.2. Path from source code to users

```mermaid
flowchart LR
    DEV["Developer"] --> PR["Commit / Pull Request"]
    PR --> CI["CI: build and checks"]
    CI -->|"Pass"| ART["Identified artifact"]
    CI -->|"Fail"| FIX["Fix and re-check"]
    FIX --> PR
    ART --> STG["Deploy to staging"]
    STG --> GATE{"Pass release gates?"}
    GATE -->|"No"| FIX
    GATE -->|"Yes"| REL["Approve / release"]
    REL --> PROD["Deploy to production"]
    PROD --> OBS["Observe and verify"]
```

This diagram is a reference workflow. Small projects may have fewer stages; financial systems or critical infrastructure may require stricter evidence and approvals.

## 2. Why practice continuous integration?

Imagine two developers working on an ordering feature:

- Person A changes `calculateTotal(items)` to `calculateTotal(items, discountPolicy)`.
- Person B adds an order-creation API that still calls `calculateTotal(items)`.

On separate branches, both may see their code working locally. When merging branches, B's API calls the wrong signature and fails. If integrated after several weeks, isolating which changes caused failures is hard; if integrated frequently, diffs are small and the search space for bugs is narrow.

CI shortens bug detection time through a feedback loop:

```text
Small change
    ↓
Saved to version control
    ↓
CI machine checks out exact commit, sets up environment
    ↓
Runs automated checks and records results
    ↓
Pass → review and integrate
Fail → fix quickly while context is fresh
```

Practical principles:

1. **Small, frequent commits:** small changes are easier to check and troubleshoot.
2. **Everyone shares the same standard:** CI enforces agreed steps, avoiding reliance on an individual's machine.
3. **Main branch keeps clear quality signals:** avoid merging while required checks fail; enforce branch protection and required checks.
4. **Fast and trustworthy feedback:** flaky or overly slow test suites are easily ignored.
5. **Check failures must be addressed:** never treat a green pipeline as the goal if checks have been disabled.

CI does not automatically eliminate design conflicts, misunderstood requirements, or security flaws. It detects only the problems the pipeline has been equipped to check.

## 3. What steps belong in a CI pipeline?

A **pipeline** is a sequence of jobs with inputs, outputs, and success conditions. Each step should leave verifiable evidence: exit codes, reports, build outputs, or logs.

### 3.1. Basic stages

| Stage | Purpose | Example failure condition |
| --- | --- | --- |
| Checkout | Fetch source code at specific commit | Commit cannot be fetched |
| Environment setup | Select runtime, tools, dependencies | Wrong compiler version |
| Static checks | Verify syntax, types, formatting, linting | Type error or code-style violation |
| Unit tests | Verify small, isolated logic | Incorrect total calculation |
| Integration tests | Verify component interactions | Query incompatible with schema |
| Build/package | Compile and bundle outputs | Unable to create artifact |
| Security/quality scans | Detect subset of dependency, code, secret risks | Policy threshold exceeded |
| Publish artifact | Store traceable build output | Missing files or upload failure |

Order can be optimized: fast, inexpensive checks usually run first; independent steps can run in parallel. However, **packaging and publishing artifacts** should occur only after required quality gates pass.

### 3.2. A pipeline is a dependency graph, not necessarily a linear list

Suppose unit tests and dependency scanning both need packages installed yet do not depend on each other. They can run in parallel, with the build step waiting for both:

```mermaid
flowchart TD
    SRC["Checkout + setup"] --> LINT["Lint / typecheck"]
    SRC --> UNIT["Unit tests"]
    SRC --> SCAN["Dependency scan"]
    LINT --> GATE{"Required checks pass?"}
    UNIT --> GATE
    SCAN --> GATE
    GATE -->|"Yes"| BUILD["Build and package"]
    GATE -->|"No"| STOP["Block workflow"]
```

From a computer science viewpoint, this is a **directed graph** of jobs and dependency relations. A CI orchestrator can start a job only once its prerequisite conditions are satisfied.

### 3.3. Inputs must be controlled

The same commit can yield different results if environments differ. Sources of variation include:

- Language/runtime and compiler versions.
- Library dependency versions, including transitive dependencies.
- Operating system, CPU architecture, and system packages.
- Timezone, locale, system clock, and data ordering.
- Environment variables, build flags, and configuration.
- Data sources, network connections, or external services.

Use a **lockfile** and install strictly from it, pin critical tools, document config variables clearly, and restrict uncontrolled network fetches. These measures improve repeatability, though they do not guarantee byte-for-byte identical builds under all conditions. Achieving truly reproducible builds also requires controlling package sources, packaging timestamps, paths, metadata, and tooling.

## 4. Example: CI configuration for a TypeScript project

Suppose a Node.js TypeScript project has `package.json`, `package-lock.json`, Vitest for testing, and a linter. In `package.json`, the team defines commands:

```json
{
  "scripts": {
    "lint": "eslint .",
    "typecheck": "tsc --noEmit",
    "test:ci": "vitest run",
    "build": "tsc -p tsconfig.json"
  }
}
```

This snippet shows an illustrative `scripts` block, not a complete project manifest. The `eslint`, `typescript`, and `vitest` packages must actually be declared in the project; `tsconfig.json` must configure an output directory such as `dist/` to match the workflow below.

A reference GitHub Actions workflow:

```yaml
name: Continuous Integration

on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  verify-and-build:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout source
        uses: actions/checkout@v4

      - name: Set up Node.js
        uses: actions/setup-node@v4
        with:
          node-version: "22"
          cache: npm

      - name: Install dependencies from lockfile
        run: npm ci

      - name: Lint
        run: npm run lint

      - name: Check types
        run: npm run typecheck

      - name: Run tests
        run: npm run test:ci

      - name: Build
        run: npm run build

      - name: Store build output
        uses: actions/upload-artifact@v4
        with:
          name: compiled-app
          path: dist/
          if-no-files-found: error
```

Rationale behind each choice:

- Workflow triggers on pull requests or pushes to `main`. Each run ties to a specific commit.
- `npm ci` installs from the lockfile and fails if manifest and lockfile mismatch; better suited for CI than install workflows that may rewrite the lockfile.
- `vitest run` executes tests and exits, rather than entering interactive watch mode.
- `upload-artifact` saves build outputs for further inspection or use. Files in `dist/` **are not necessarily a complete deployable package**, as runtime dependencies, configuration, or needed assets might still be missing.
- `contents: read` illustrates the **least privilege** principle for jobs that only need to read the repository.

This example builds only a CI pipeline, without production deployment steps. In projects with strict security requirements, pin tool versions and third-party Actions by **verified commit SHA**, restrict token permissions, manage secrets properly, and design dedicated handling for pull requests from untrusted sources. `ubuntu-latest` and `node-version: "22"` are convenient starting points but can drift over time.

### 4.1. CI needs genuine failure signals

A pipeline that looks green is untrustworthy if:

- The test command just prints "PASS" without asserting anything.
- Test failures are swallowed by a command always returning exit code `0`.
- Critical checks have error-ignoring flags attached.
- No checks are required before merging.
- The build being tested is not the code intended for deployment.

For standard processes, a **non-zero exit code** signals step failure. The CI orchestrator uses this outcome to decide whether to continue or block dependent steps.

### 4.2. There does not have to be only one test environment

Some bugs appear only on Windows, Linux, or specific runtime versions. A **matrix** can run checks across multiple configurations—for example, a library supporting two Node.js versions. Matrices are only necessary when those configurations are genuinely supported by the product; adding configurations increases check time and cost.

## 5. Building and identifying releases

Once changes pass CI gates, the team needs to know **exactly which product build will be delivered**.

### 5.1. What is an artifact?

An **artifact** is an output produced by a build/packaging process, for example:

- A `.jar` file of a Java application.
- A `.tgz` package or compiled file bundle of a JavaScript project.
- A container image identified by **digest**.
- An executable binary of a Go or Rust program.
- A mobile app installer package.
- A published library package.

A release-ready artifact should carry provenance metadata: source commit, run timestamp, toolchain or build recipe, test results, version, and checksum/digest where appropriate.

**Version names and content identity are not the same thing.** A label like `v2.4.1` helps humans understand releases. A SHA-256 hash or digest identifies the byte content of an artifact. A label can be reassigned if governance allows, whereas a digest changes whenever content changes.

### 5.2. The "build once, deploy many" rule

Good practice for immutably packaged applications:

1. Create an artifact from a verified commit.
2. Store the artifact in a repository with access and retention controls.
3. Deploy the **exact same artifact** to staging.
4. Once qualified, deploy that **same artifact** to production; only environment-appropriate configuration differs.

That way, staging test results and the production release correspond to the **exact same program contents**. Rebuilding separately for production introduces risks of dependency, tooling, and data-source drift.

Never embed production passwords or secret keys inside artifacts. Sensitive data should be supplied at runtime via appropriate secret management mechanisms.

### 5.3. Versioning and release notes

A common versioning scheme is **Semantic Versioning** using `MAJOR.MINOR.PATCH`:

| Change type | Example | Meaning under SemVer |
| --- | --- | --- |
| `2.3.4` → `2.3.5` | Backward-compatible bug fix | Increment `PATCH` |
| `2.3.4` → `2.4.0` | Backward-compatible new capability | Increment `MINOR` |
| `2.3.4` → `3.0.0` | Incompatible change to published API | Increment `MAJOR` |

SemVer fits particularly well for products with a clearly defined **public API**. Not every system needs SemVer; build numbers or date-based versions may be chosen if appropriate. SemVer itself does not mean a release is bug-free or that internal source code stayed unchanged.

A release needs enough information for others to evaluate and use it:

- Version, source commit, artifact/digest.
- New features, fixed bugs, and behavior changes.
- Breaking changes; data/API migration guidance if applicable.
- Environment and configuration requirements.
- Known risks, verification methods, and recovery options.

### 5.4. Release candidates vs. official releases

A **release candidate** (e.g., `2.4.0-rc.1`) is a candidate needing further verification before official publication. If a candidate has a bug, the team fixes the code, builds a new artifact, and releases the next candidate; never silently patch the contents inside an already identified and distributed artifact.

## 6. Pre-production testing strategy

No single check proves software works in every case. Multiple layers of checks must be combined because each catches different classes of issues.

| Check type | Typical scope | Catches well | Limitations |
| --- | --- | --- | --- |
| Static analysis / lint / typecheck | Source code | Syntax errors, type errors, error-prone patterns | Does not prove business logic is right |
| Unit test | Functions, classes, rules | Wrong formulas, boundary conditions | Can miss integration bugs |
| Integration test | Multiple components, DB, broker | Interface mismatches, bad SQL | Environment-dependent, slower |
| API/contract test | Communication between systems | Request/response structural changes | Does not cover all user flows |
| End-to-end (E2E) | Near-real journeys | Wiring errors across UI, backend, services | Slow and environment-sensitive |
| Performance / load | Traffic and resources | Rising latency, resource bottlenecks | Results depend on load model |
| Security checks | Code, dependencies, config, permissions | Subset of vulnerabilities and exposed secrets | Does not replace security review |
| Smoke test | Critical functionality | Service fails to start, broken entry points | Covers only a tiny fraction |

### 6.1. Example test for calculating order totals

Suppose an order has prices represented as integer Vietnamese Dong. The function below checks quantities and prices, using JavaScript safe integers to avoid arithmetic results exceeding exact precision bounds.

```ts
type Line = { quantity: number; unitPriceVnd: number };

export function calculateTotal(lines: readonly Line[]): number {
  return lines.reduce((sum, line) => {
    if (!Number.isSafeInteger(line.quantity) || line.quantity <= 0) {
      throw new Error("Invalid quantity");
    }
    if (!Number.isSafeInteger(line.unitPriceVnd) || line.unitPriceVnd < 0) {
      throw new Error("Invalid price");
    }

    const subtotal = line.quantity * line.unitPriceVnd;
    const next = sum + subtotal;

    if (!Number.isSafeInteger(subtotal) || !Number.isSafeInteger(next)) {
      throw new Error("Amount exceeds safe integer range");
    }
    return next;
  }, 0);
}
```

Testing with Vitest:

```ts
import { describe, expect, it } from "vitest";
import { calculateTotal } from "./pricing";

describe("calculateTotal", () => {
  it("calculates total across multiple line items", () => {
    expect(calculateTotal([
      { quantity: 2, unitPriceVnd: 50_000 },
      { quantity: 1, unitPriceVnd: 30_000 }
    ])).toBe(130_000);
  });

  it("returns 0 for an empty list", () => {
    expect(calculateTotal([])).toBe(0);
  });

  it("rejects negative quantity", () => {
    expect(() => calculateTotal([
      { quantity: -1, unitPriceVnd: 10_000 }
    ])).toThrow("Invalid quantity");
  });

  it("rejects total exceeding safe integer limit", () => {
    expect(() => calculateTotal([
      { quantity: 2, unitPriceVnd: Number.MAX_SAFE_INTEGER }
    ])).toThrow("Amount exceeds safe integer range");
  });
});
```

These tests are useful in CI because they run fast, stay deterministic, and require no database. Yet they do not prove the system fetches true selling prices from a trusted source, persists orders accurately, or handles concurrency well. Those risks must be tested at their respective boundaries.

### 6.2. Integration tests should stay close to real behavior

For an order store backed by PostgreSQL, an integration test can:

1. Initialize the test schema from migrations.
2. Save an order through the repository API.
3. Read the order back and verify stored values.
4. Attempt writing a duplicate order ID to verify the unique constraint.
5. Verify transaction rollback when a step fails.

Mocking every database call cannot catch wrong column names, wrong data types, missing indexes, or improper transaction behavior.

### 6.3. E2E tests should not carry every scenario

An e-commerce E2E flow might perform: log in → find product → add to cart → place order → view confirmation. Complex business permutations such as 7% or 10% discounts or quantity limits are usually tested faster and more thoroughly at the unit/integration level.

Place most logic tests at lower levels, and pick a set of **critical user journeys** at higher levels. This is a cost-balancing heuristic, not a rigid rule on test counts.

## 7. Pre-deployment quality gates

A **quality gate** is a condition that must be satisfied before advancing to the next stage. Gates can attach to commits, artifacts, or target environments.

### 7.1. Source code gates

Before merging or entering a release branch, teams typically require:

- Build and required checks pass.
- Significant changes undergo code review.
- No security vulnerabilities exceeding policy-accepted thresholds.
- Dependency manifests, migrations, and config files reviewed when changed.
- Check results bound to the **exact commit** about to merge.

If a pull request is updated while checks are running, avoid using stale results to approve an unchecked new commit.

### 7.2. Pre-production gates

Checks should cover the actual execution environment:

| Check group | Verification question |
| --- | --- |
| Release identity | Does the artifact match the approved commit/version? |
| Compatibility | Do runtime, OS, architecture, and external services match requirements? |
| Configuration | Are environment variables, endpoints, certificates, permissions, and limits accurate? |
| Database | Are migrations safe with existing data and currently running app versions? |
| Performance | Do latency, throughput, and memory meet targets under expected load? |
| Security | Are secrets unexposed; are access controls and protections enforced? |
| Observability | Are logs, metrics, traces, health checks, and alerts functioning? |
| Recovery | Can the rollout be halted, rolled back, or rolled forward per a defined plan? |

Not every small application requires every check at the same rigor. Controls should scale with incident impact, compliance demands, and affected user count.

### 7.3. Staging is a rehearsal ground, not absolute proof

A **staging** environment usually mirrors production in deployment method, config, and connected components. It helps test:

- Migration application procedures.
- Startup, readiness/health checks.
- Communication with sandboxed services or provider test accounts.
- Critical business journeys.
- Rollout-halt or recovery procedures.

Staging can differ from production in scale, data, networking, security policies, or traffic. Passing checks in staging reduces risk without replacing post-deployment monitoring. **Never copy real sensitive data to staging without proper safeguards**; use synthetic data or data sanitized according to policy.

## 8. Special pre-production considerations

### 8.1. Database migrations and backward compatibility

A schema change can break running old app versions even if the new version passed CI.

Example: the old app reads column `full_name`; the new version switches to `display_name`. Dropping `full_name` immediately during deployment causes older instances still serving requests to fail when querying the missing column.

A safer strategy is **expand → migrate → contract**:

1. **Expand:** add the new column or structure while keeping the old one in use.
2. **Migrate:** update the app to support the transition, perform backfill, and verify data.
3. **Contract:** drop the old column or behavior only once no running version depends on it and data migration is verified complete.

Data migration can take time and lock tables; evaluate at near-real scale. Rolling back application code **does not automatically reverse migrations**, especially destructive drops or overwrites.

### 8.2. Secrets and configuration

- Never commit passwords, tokens, or private keys into Git or build logs.
- Separate configuration by environment and grant least privilege per step.
- Never expose production secrets to jobs handling untrusted pull requests.
- Manage secret rotation and revocation.
- Never allow dangerous default configurations to run silently in production.

Environment differences must be recorded, because "runs on the CI runner" does not imply "has permission to call the right production service."

### 8.3. Supply-chain security checks

A release depends not just on team-written code, but also libraries, CI actions, build tools, and artifact registries. Useful safeguards include:

- Controlled, deliberate dependency updates and impact-assessed vulnerability scanning.
- Limiting CI runner and token permissions; publishing artifacts only from trusted sources.
- Recording links between commits, CI outcomes, and artifact digests.
- Checking checksums, signatures, or attestations when the risk model requires.
- Producing a Software Bill of Materials (**SBOM**) when dependency traceability is needed.

No single measure guarantees zero malware or vulnerabilities. Defense in depth lowers the likelihood and impact if one component is compromised.

## 9. Deployment strategies and post-deployment verification

Even when all pre-production checks pass, bugs can surface from real data, traffic volume, or external interactions.

### 9.1. Release strategies

| Deployment method | Principle | Trade-off |
| --- | --- | --- |
| All-at-once | Replace all instances simultaneously | Simple, but wide blast radius on failure |
| Rolling update | Replace batches of instances | Limits downtime; requires compatibility between concurrent versions |
| Blue-green | Prepare new environment, then switch traffic | Easy traffic switch; cost of maintaining two environments and data sync |
| Canary | Route a small slice of traffic to new version | Catches errors before expanding; needs proper routing and metrics |
| Feature flag | Toggle behavior for user cohorts | Limits feature blast radius; adds flag management complexity |

**Rollback** returns to an earlier version or state; **roll forward** ships a new fix. Which to choose depends on the incident, mutated data, compatibility constraints, and recovery time.

### 9.2. Defining post-deployment observation criteria

A system can return HTTP `200` yet create orders with wrong amounts. Therefore, monitor both **technical metrics** and **business signals**.

| Signal | Suggested check |
| --- | --- |
| Health/readiness | Is the process ready to serve requests? |
| Error rate | Are `5xx`, exceptions, or business errors spiking? |
| Latency | Are p95/p99 exceeding acceptable thresholds? |
| Resources | Are CPU, RAM, DB connections, or queues abnormal? |
| Core functionality | Are order creation, payment, and login working properly? |
| Data | Are migrations, background jobs, and events processing completely? |

Thresholds should be anchored in baselines and defined service objectives. One universal error or latency number cannot fit every application.

### 9.3. A release succeeds only after operational verification

After deployment, verify:

1. The system is running the **expected digest/version**.
2. The application is ready to serve and smoke tests pass.
3. Key metrics have not degraded beyond allowed thresholds.
4. Background jobs, migrations, and service integrations operate normally.
5. The team can halt traffic expansion or recover if anomalies appear.

Always establish who monitors and responds to incidents, even for automated deployments.

## 10. Real-world scenario: green build, yet unreleasable

A team develops a discount-code feature:

- CI runs typechecking, unit tests, and build—all pass.
- The new app uses a `discount_code` column in the `orders` table.
- The migration creating the new column was left out of the deployment workflow.
- On staging, users trying to create orders hit failing write queries.

**Boundary-by-boundary analysis:**

1. **CI did what it was configured to do:** code compiled and existing tests passed.
2. **A test type was missing:** queries were not tested against a schema built from real migrations.
3. **Release preparation lacked a step:** the migration was absent from the deployment plan.
4. **The staging gate caught the mismatch:** that version must not proceed to production.

**Remediation:**

- Add integration tests running migrations from a defined schema state, then testing order writes.
- Include migrations and application rollout ordering in the release runbook.
- Evaluate older and newer versions running concurrently during transition.
- Build a new artifact from the fix commit, rerun required gates, and verify on staging.

Never "hot-patch" by manually altering the production schema and treating the old pipeline run as sufficient. Doing so undermines reproducibility and drifts the environment away from code-managed state.

## 11. Sample release workflow for a web application

Suppose a team maintains an ordering API and PostgreSQL. A workflow can be organized as follows:

### Stage A — When a developer opens a pull request

1. Check formatting, data types, and linting.
2. Run unit tests for pricing, validation, and order states.
3. Run integration tests for repositories and migrations.
4. Scan dependencies per policy and review source code.
5. Permit merge only if required checks tied to the current commit succeed.

### Stage B — After changes land on the main branch

1. Check out the integrated commit; build the deployable artifact.
2. Assign a version/commit identifier and record the digest.
3. Store the artifact alongside check results and provenance metadata.
4. Do not modify artifact contents once prepared for release.

### Stage C — Staging verification

1. Use the exact artifact bound for production.
2. Prepare staging schema and configuration via a defined procedure.
3. Run smoke tests, API tests, and critical user journeys.
4. Confirm compatibility across the app, database, and external services.
5. Check logs, metrics, alerts, and recovery plans.

### Stage D — Promoting to production

1. Verify version/digest, config, and release gates are met.
2. Apply compatible migrations as planned.
3. Use rolling update or canary when risk reduction is needed.
4. Check readiness, smoke tests, and metrics during the observation window.
5. Expand traffic or halt/recover based on clear criteria.

### Stage E — Record and learn from outcomes

Log deployed version, timestamp, approving person or system, results, and any incidents. When failures happen, improve tests or release gates based on actual root causes rather than piling on unrelated checks arbitrarily.

## 12. Common mistakes

| Mistake | Consequence | Correction |
| --- | --- | --- |
| Running tests only on personal machines | Outcomes depend on individual setups | Put required checks in CI |
| Using uncontrolled dependencies | Builds change over time | Use lockfiles and pin critical tools |
| "Green" pipeline lacking meaningful tests | Creates false sense of safety | Test high-risk behaviors; do not ignore failures |
| Rebuilding for each environment | Staging and production may run different contents | Reuse the same immutable artifact |
| Putting secrets in code or artifacts | Risk of exposing sensitive info | Manage secrets in runtime environments |
| Testing only with mocks, skipping real DB | Misses schema and transaction bugs | Add integration tests |
| Dropping data columns immediately at deploy | Older instances error, rollback is hard | Design compatible migrations |
| Exposing new builds to all users at once | Wide blast radius when errors occur | Consider canary, rolling, or feature flags |
| Not monitoring post-deployment | Slow to detect real-data bugs | Set up metrics, smoke tests, and owners |
| Demanding "100% test coverage" as proof of correctness | High coverage can still miss key scenarios | Measure quality by risk, boundaries, and contracts |

## 13. Applied exercises

**Exercise 1 — Classify activities.** A team pulls code, runs unit tests, builds `app.jar`, tags `v1.2.0`, copies the file to a server, and checks the homepage. Identify which activities belong to build, test, release, deploy, and post-deploy verification.

*Hint:* Creating `app.jar` is build; running unit tests is test; preparing version `v1.2.0` and release metadata belongs to release; copying/installing on the server belongs to deploy; checking the app on the server is part of post-deploy verification.

**Exercise 2 — Spot pipeline gaps.** A project's CI runs only `npm run build`, while billing uses SQL and has migrations. Propose the three most important additional steps and explain what bugs each catches.

*Hint:* Unit tests for formulas and boundary conditions; integration tests with database/migrations; smoke tests on staging or an equivalent environment.

**Exercise 3 — Analyze versioning.** Staging verified artifact A with digest X. When deploying to production, the team reran the build command and produced artifact B with digest Y. Why do staging results not guarantee B? How should the workflow be adjusted?

*Hint:* The two artifacts may differ in contents due to changed dependencies or environments. Store and reuse the verified artifact; verify digests at deployment time.

**Exercise 4 — Design a migration.** A new release moves data from column `address` to `shipping_address`, while multiple older app instances remain running. Propose an order of changes that avoids breaking older instances' ability to serve.

*Hint:* Add the new field, support a data transition phase, backfill and monitor, and remove the old field only once nothing depends on it.

**Exercise 5 — Choose a deployment strategy.** An API receives 100,000 calls per hour and requires high availability. A recent fix modifies order-processing logic. Compare immediate full deployment with canary deployment, and propose metrics for deciding to expand or halt.

*Hint:* Monitor error rate, latency, successful order creation rate, and data errors; weigh traffic routing costs and multi-version compatibility.

## 14. Self-check before concluding the lesson

Try answering these questions without reviewing the text:

1. Why does "build succeeded" not automatically mean "safe to deploy"?
2. How do Continuous Integration, Continuous Delivery, and Continuous Deployment differ?
3. What benefits come from artifacts traceable back to commits and digests?
4. How do unit tests and integration tests detect different classes of bugs?
5. Why must database migrations account for currently running application versions?
6. After deployment, what should be observed to decide whether to continue or recover?

**Key takeaway:** CI shortens feedback loops during code integration; release packaging keeps versions identified and traceable; pre- and post-deployment gates turn "a runnable program" into "a system qualified to serve users." Release quality comes from combining risk-appropriate testing with control over environments, data, dependencies, and operational feedback—not from a green pipeline icon alone.
