# Upgrading in Test Environments and Rolling Out in Expanding Scopes

Backstage is a portal composed of multiple components that evolve together over time: frontend, backend, plugins, internal packages, configuration, database, catalog integrations, authentication providers, Scaffolder actions, and TechDocs. An upgrade can patch security vulnerabilities or add features, yet it can also alter inter-plugin APIs, configuration schemas, migration behavior, or runtime requirements. Pushing all changes directly to production before verification risks breaking portal startup, halting catalog synchronization, blocking developers from creating repositories, or interrupting sign-in flows.

The safe approach is upgrading through environments in progressively expanding scopes: development to catch build and API errors; staging for integration testing with production-like configuration; canary or a limited user cohort to observe real-world impact; and only then expanding across production. Each stage has entry criteria, exit criteria, evidence, and an accountable owner. Stage transitions depend on verified evidence, not merely a green build pipeline.

```mermaid
flowchart LR
    A[Inventory + upgrade notes] --> B[Development: build / unit / contract]
    B --> C{Dev gates pass?}
    C -->|No| X[Fix / hold]
    C -->|Yes| D[Staging: migration + regression + restore rehearsal]
    D --> E{Staging gates pass?}
    E -->|No| X
    E -->|Yes| F[Canary: pilot cohort / limited route]
    F --> G{SLO + workflows + data gates pass?}
    G -->|No| H[Pause / rollback / roll-forward]
    G -->|Yes| I[Expand production in stages]
    I --> J[Observe + close rollback window]
```

This lesson explains how to plan and execute a controlled Backstage upgrade, covering version inventory, dependency compatibility, config/schemas, database migrations, plugins, frontend/backend deployment, CI/CD, progressive rollout, rollback, and runbooks. Examples assume a portal running in Kubernetes or containers; adjust commands, package managers, and topology to match your actual repository.

## Learning Objectives

After completing this lesson, you will be able to:

1. Inventory versions across Backstage core, frontend, backend, plugins, Node.js, package manager, and database.
2. Read upgrade notes and identify upgrade paths, breaking changes, deprecations, and mandatory migrations.
3. Create an upgrade branch with a consistent lockfile and immutable build artifacts.
4. Test plugin/API/config compatibility and critical developer portal workflows.
5. Plan backups, database migrations, session/auth handling, and rollback compatibility.
6. Upgrade sequentially across development, staging, canary, and production.
7. Define quality gates based on health, error rates, latency, task success, and catalog freshness.
8. Decide whether to pause, roll back, or roll forward upon hitting regressions.
9. Collect an evidence bundle and record auditable upgrade outcomes.

## 1. Understanding the Scope of a Backstage Upgrade

### 1.1. Components That May Change

A Backstage deployment typically comprises multiple layers:

| Layer | Examples | Upgrade Risks |
|---|---|---|
| Backstage framework | `@backstage/core-app-api`, `@backstage/backend-app-api` | API or runtime behavior changes |
| Frontend app | App package, routing, theme, identity context | UI build fails or frontend plugins become incompatible |
| Backend | Backend app, service APIs, backend features | Startup, lifecycle, auth, or API behavior changes |
| Plugins/modules | Catalog, Scaffolder, TechDocs, Kubernetes, GitHub integration | Plugin APIs, actions, permissions, or schemas change |
| Internal packages | Internal plugins, shared libraries, custom actions | Depend on deprecated APIs or mismatched package versions |
| Runtime/toolchain | Node.js, Yarn, TypeScript, compilers | Build or runtime no longer supported |
| Configuration | `app-config.yaml`, schemas, env vars, secrets | Keys removed/renamed or stricter validation |
| Database | PostgreSQL, plugin migrations | Schema/data changes; binary rollback alone insufficient |
| Integrations | GitHub, SCM, auth providers, Kubernetes, CI | Token scopes, APIs, or callback behavior changes |
| Documentation/search | TechDocs builder, storage, search index | Docs build or retrieval fails |

Do not treat Backstage as a single monolithic binary. A new frontend bundle may call backend APIs unsupported by an older backend; a new backend plugin may require migrations or new config; a custom plugin may compile yet fail at runtime due to changed runtime contracts.

### 1.2. Distinguishing Patch, Minor, and Major Releases

Versioning and compatibility policies depend on the specific packages. Generally:

- **Patch update:** focused on bug and security fixes, though still read release notes for notable changes.
- **Minor update:** may add APIs/features and deprecations; check peer dependencies, plugin compatibility, and config schemas.
- **Major update:** may include breaking changes, migrations, or new runtime requirements; requires an upgrade path and broader test plan.

Do not infer identical compatibility across all Backstage packages purely from version numbers. Check peer dependencies and release notes for the actual packages. Never skip across multiple major releases if documentation specifies intermediate upgrade milestones.

### 1.3. Classifying Upgrade Risk

| Level | Changes | Minimum Verification |
|---|---|---|
| Low | Patch with no schema/config/API changes per release notes | Build, unit, smoke, startup, and health checks |
| Medium | Minor, plugin updates, or config changes with simple migrations | Integration, contract, Catalog/Scaffolder/TechDocs workflows, and staging |
| High | Major, backend architecture, auth, database, or Node/toolchain changes | Upgrade rehearsal, backup/restore test, full regression, canary, and rollback/roll-forward plan |
| Very high | Destructive migrations, numerous internal plugins, identity/session changes, or topology changes | Split across multiple releases, compatibility phases, recovery rehearsal, and change approval |

Base risk levels on portal impact and recoverability, not solely on patch/minor/major labels.

## 2. Inventorying Before Upgrading

### 2.1. Recording Current State

Before editing dependencies, save:

- Backstage release line and package versions.
- Node.js, Yarn/npm, and TypeScript versions.
- Frontend/backend package entry points and build commands.
- List of official, community, and internal plugins.
- Plugin backend modules and custom Scaffolder actions.
- Database configuration, migration state, and backup policy.
- Auth providers, session secrets, callback URLs, and identity resolvers.
- Catalog locations, processors, providers, and refresh cadences.
- TechDocs builder, publisher, storage, and search integrations.
- Kubernetes/Ingress/Helm/container image/deployment topology.
- Secret sources, environment variables, and config overlays.

Reference commands in the repository:

```bash
node --version
yarn --version
yarn backstage-cli info
yarn backstage-cli versions:check
```

Commands vary across CLI versions and package managers. If a command does not exist, inspect scripts in `package.json` and the CLI pinned in the lockfile; never install an arbitrary global CLI solely for inventorying.

### 2.2. Inspecting the Dependency Tree

With Yarn, you can run:

```bash
yarn why @backstage/core-app-api
yarn why @backstage/backend-app-api
yarn why @backstage/plugin-catalog
yarn why @backstage/plugin-scaffolder
```

Check:

- Whether multiple versions of the same package are pulled into the tree.
- Whether peer dependencies require different versions.
- Which deprecated APIs internal packages import.
- Whether frontend and backend plugins align with the same release line and are core-compatible.
- Whether custom plugins build against current API contracts.

Never force a dependency version via `resolutions` just to silence peer dependency warnings without verifying runtime compatibility. An incorrect resolution can pass builds yet fail when the plugin loads.

### 2.3. Creating an Inventory Table with Owners

| Component | Current Version | Target Version | Owner | Risks / Tasks |
|---|---|---|---|---|
| Backstage core | From lockfile | Per release target | Platform | Upgrade notes, peer deps |
| Frontend plugins | From lockfile | Per compatibility | Portal team | UI/route regressions |
| Backend plugins | From lockfile | Per compatibility | Platform | APIs, migrations, startup |
| Custom plugins | Current commit/tag | Target commit/tag | Plugin owner | API/deprecation refactors |
| Node.js | Current runtime | Supported version | Runtime team | Docker base image, CI |
| Database | Engine/version | Supported version | DBA/platform | Backup, migration, restore |
| TechDocs | Builder/publisher | Target version | Docs platform | Build/storage/index |

Every row needs an accountable owner. Never leave critical dependencies on "auto-upgrade" without human review.

## 3. Reading Upgrade Notes and Defining the Upgrade Path

### 3.1. Gathering Change Sources

Before bumping packages, read:

- Backstage release notes and upgrade documentation for the target release.
- Changelogs for plugins changing versions.
- Migration guides for backend architecture or package APIs, if applicable.
- Node.js/Yarn/TypeScript support matrix.
- Database migration notes and deployment ordering requirements.
- Breaking changes and deprecations across auth, catalog, scaffolder, and TechDocs.
- Security advisories for key dependencies.

Turn each relevant change into an action item: affected packages/files, owner, testing approach, whether a migration applies, and recovery method.

### 3.2. Building an Upgrade Matrix

| Change | Impact | Action | Evidence |
|---|---|---|---|
| Core API deprecated | Custom plugins/backend modules | Migrate to supported API | Build + unit/integration tests |
| Config key schema changed | `app-config*.yaml` | Update keys and overlays | `config:check` |
| Plugin requires migration | Database | Back up, run/review migration per guide | Migration logs + schema check |
| Minimum Node runtime increased | Docker/CI | Align Node version and base image | Build/test in matching runtime |
| Auth provider changed callback behavior | OAuth config/proxy | Update callbacks, CORS, and session tests | Login/logout/refresh tests |
| TechDocs builder changed dependencies | Builder/storage | Rebuild docs and verify publication | Build report + portal checks |

### 3.3. Splitting Large Upgrades into Smaller Steps

If an upgrade contains multiple independent changes, separate them into testable pull requests or releases:

1. Upgrade runtime/toolchain first if required by the target release.
2. Fix deprecations or custom plugin APIs while still on the current runtime if possible.
3. Upgrade core and plugins per the compatibility matrix.
4. Update config/schemas and secret references.
5. Handle database migrations under a dedicated plan.
6. Build and deploy compatible frontend and backend artifacts.
7. Upgrade TechDocs builder/search or auxiliary integrations if needed.

Actual sequencing must follow the migration guide. Do not split steps if an intermediate step produces an unsupported state.

## 4. Creating an Upgrade Branch and Updating Dependencies Safely

### 4.1. Creating a Branch and Capturing the Baseline

```bash
git status --short
git switch -c chore/backstage-upgrade-target
git rev-parse HEAD
```

Ensure the working tree is clean or changes are committed/stashed per team workflow. Save the baseline commit for comparison and recovery. Never reset or overwrite changes whose owner is unknown.

### 4.2. Bumping Packages with Repository Tooling

The Backstage CLI provides commands to align package versions, for example:

```bash
yarn backstage-cli versions:bump
```

Read the installed CLI's help output and release notes before running. Some repositories use options to select a release or bump package groups; exact syntax and behavior depend on CLI version. Never guess flags, and never run commands upgrading all non-Backstage dependencies without review.

After bumping:

1. Review `package.json` at the root and in workspace packages.
2. Inspect peer dependencies and deprecated packages.
3. Install using the exact pinned package manager and version.
4. Commit the lockfile alongside manifests.
5. Verify CI reproduces the install from the lockfile.

Example with Yarn Berry:

```bash
yarn install --immutable
```

With Yarn Classic, the workflow typically uses `yarn install --frozen-lockfile`. Choose the command matching your repository's `packageManager`/Yarn version; do not mix the two modes.

### 4.3. Preventing Lockfile Drift from Manifests

If `package.json` changes without updating the lockfile, CI may resolve dependencies differently from developer machines. If the lockfile changes unexpectedly, investigate the cause rather than committing the full diff unreviewed.

Verify:

- New dependencies come from trustworthy sources/maintainers.
- No package versions were unintentionally downgraded.
- No duplicate major versions exist for core packages.
- The lockfile did not unexpectedly alter registries or integrity hashes.
- Docker builds use the exact same package manager and lockfile as CI.

## 5. Upgrading Plugins and Custom Code

### 5.1. Official and Community Plugins

For each plugin:

- Confirm version compatibility with target core, backend, and frontend.
- Read individual migration and deprecation notes.
- Check whether frontend and backend packages must upgrade together.
- Verify actions and APIs used by active workflows.
- Verify permission policies and auth requirements.
- Check whether the plugin has database migrations or config changes.

Community plugins may follow a different release cadence from Backstage core. If no compatible version exists yet, consider holding at a proven version, maintaining an owned fork/patch, or deferring the upgrade; never force-install an incompatible version.

### 5.2. Custom Plugins and Backend Modules

Custom plugins are the most common failure point when framework APIs change. Locate imports of old APIs, legacy service APIs, deprecated extension points, or lifecycle hooks. Migrate according to the target release's migration guide.

Test explicitly:

- Frontend plugins compile and render routes.
- Backend plugins register and boot cleanly.
- API routes and permission policies work.
- Plugins do not depend on internal APIs outside public contracts.
- Unit and integration tests use accurate mocks/service implementations.
- Plugins do not trigger unintended startup side effects or migrations.

### 5.3. Scaffolder Templates and Custom Actions

Software Templates are a core developer portal workflow. Upgrades can alter action inputs/outputs or template schemas.

Verify:

- Invoked actions exist and are registered.
- Required inputs, defaults, enums, and output references remain valid.
- Custom actions build and load on the new backend.
- Templates can fetch skeletons, render, publish repositories, and register Components.
- User permissions and secret handling do not widen unintentionally.
- In-flight tasks prior to rollout are handled per compatibility policy.

Do not run production templates repeatedly just for testing. Use sandbox organizations/repositories and non-sensitive data.

### 5.4. Catalog Processors and Providers

The Catalog is the metadata source for owners, systems, components, and dependencies. Test:

- Entity ingestion from GitHub/SCM and static locations.
- Initialization of processors and custom entity providers.
- Entity validation and relation generation.
- Refresh intervals, error handling, and stale entity behavior.
- Permission filtering by user identity.
- That catalog refreshes do not create duplicate entities or erroneously delete entities.

Monitor catalog freshness and entity error counts; entity counts must not drop unexpectedly post-upgrade.

## 6. Updating Configuration, Secrets, and Runtime

### 6.1. Validating Config Schemas Post-Upgrade

Schemas may tighten or keys may change. Run config validation with the exact layered files and environment variables required:

```bash
yarn backstage-cli config:check --config app-config.yaml --config app-config.production.yaml
```

Ensure the command is compatible with your CLI version and covers the config files actually loaded by the process. Validate all environment overlays, not only local. Never print resolved configs containing secrets to CI logs.

### 6.2. Classifying Config Changes

| Type | Example | Handling |
|---|---|---|
| New required key | Plugin requires additional configuration | Provision safe values in every environment prior to deploy |
| Deprecated key | Old key still works but will be removed | Migrate to new key; keep compatibility per release notes |
| Type change | String changed to list/object | Update YAML and validate schema |
| URL behavior | Base URL or callback changed | Test browser, proxy, CORS, and OAuth |
| Secret requirement | New token scope or secret | Provision via secret manager, test, and rotate safely |
| Default change | Default behavior changed | Set config explicitly if preserving approved behavior |

### 6.3. Node.js and Package Manager

Keep Node.js and Yarn versions synchronized across local, CI, and Docker images. If the target release requires a newer Node version:

- Update `.nvmrc`, `package.json` `engines`, or toolchain files per repository convention.
- Update CI `setup-node` steps and cache keys.
- Update Docker build and runtime base images.
- Check native dependencies, OpenSSL/TLS, and memory behavior.
- Build and test using the exact runtime used in production.

Never upgrade Node in production before the new image has been built, scanned, and tested in staging.

### 6.4. Secrets and Identity

Verify token scopes, auth provider configs, callback URLs, backend secrets, and identity resolvers. Do not rotate signing/session secrets merely because packages are upgrading unless a session transition plan exists; changing secrets can log users out or invalidate sessions.

If a secret must be rotated, separate it into a controlled change: provision the new secret, verify the process picks it up, monitor auth/integrations, and only then revoke the old secret per policy. Never print secret values in logs.

## 7. Database Migrations and Rollback Readiness

### 7.1. Why Are Databases a Distinct Risk?

Backends and plugins may require schema or data changes during upgrades. Rolling back a container image does not undo committed migrations. A new release may add tables/columns, alter indexes, transform data, or drop old structures; the previous release may be unable to read the new schema.

Do not assume every plugin uses the same migration mechanism. Read plugin/database guidance to confirm which migrations run automatically at startup versus manually, whether they lock tables, and whether they are safe to re-run.

### 7.2. Building a Migration Inventory

| Migration | Change | Reversible? | Impact | Plan |
|---|---|---|---|---|
| Add column/table | Schema expansion | Usually safe to keep | Storage/indexes | Back up, deploy compatible code |
| Backfill | Update historical rows | Needs checkpoint/repair | DB load, locks | Batch, idempotency, reconciliation |
| Change representation | Alter format/meaning | May be hard to reverse | Application/data | Dual-read/write or adapter |
| Drop/rename | Remove old structures | Usually not simple to roll back | Old code may break | Execute only after rollback window |
| Index rebuild | Recreate indexes | Varies by DB/operation | Locks/IO/performance | Per DB docs and maintenance plan |

### 7.3. Prefer Expand–Migrate–Contract

A compatibility-preserving sequence:

1. **Expand:** add new columns, tables, or fields while current code keeps running.
2. **Deploy compatible code:** the new version reads both old and new schemas; the old version keeps working.
3. **Migrate/backfill:** migrate data in checkpointed batches with reconciliation.
4. **Switch reads/writes:** switch to the new representation once data is ready.
5. **Observe:** retain the ability to run old code throughout the rollback window if required.
6. **Contract:** drop old fields after the rollback window closes and zero legacy consumers remain.

Never run a contract migration at the same time as cutover if reverting binaries to the previous version might still be needed.

### 7.4. Backup and Restore Rehearsal

Prior to production migrations:

- Verify the latest backup and database/schema coverage.
- Verify encryption, retention, and backup access permissions.
- Practice restoring into an isolated environment.
- Measure restore duration and verify the application runs against the restored data.
- Record actual RPO/RTO and accountable owners.
- Define how to pause or resume a migration if a job fails mid-run.

An untested backup is not sufficient proof of recoverability. Restoring the production database can lose newer valid writes; execute only per recovery plans with explicit approval.

### 7.5. When Binary Rollback Is Unsafe

If a destructive migration has run or new data is incompatible with old code, choose roll-forward, an adapter, or a repair migration. Never revert automatically to an old image simply because a health check failed. First contain traffic, assess data state, and choose a recovery path that preserves data integrity.

## 8. Testing in Development

Development is where compile, type, config, and plugin API issues are caught quickly. It does not necessarily have production-like data, yet it must match production toolchain and key dependency versions.

### 8.1. Builds and Static Checks

Reference commands depending on workspace scripts:

```bash
yarn install --immutable
yarn tsc
yarn lint
yarn test
yarn build:backend
```

Some repositories define custom package scripts or build frontend and backend differently. Use the scripts defined in `package.json`; do not assume all commands above exist at the root.

### 8.2. Functional Checks

- Backend starts and shuts down cleanly.
- Frontend loads and routes work.
- Catalog entity list and detail pages open.
- Search works if enabled on the portal.
- Scaffolder renders templates and executes sandbox tasks.
- TechDocs builds and renders documentation.
- Auth login, logout, and refresh work.
- Permission policies continue blocking restricted actions properly.
- Plugin proxies and integrations reach downstream endpoints properly.

### 8.3. Unit, Integration, and Contract Tests

Increase test coverage in modified areas:

- Unit tests for custom plugins and actions.
- Integration tests for backend service APIs and database adapters.
- Contract tests for frontend/backend APIs.
- Template tests for inputs/outputs and generated repositories.
- Catalog processor/provider tests.
- Auth resolver and permission tests.
- Migration tests on a database version matching production.

Do not run only pre-existing tests and declare safety if the test suite does not cover affected plugins or workflows.

## 9. Testing in Staging

### 9.1. Staging Must Be Representative of Production

Staging should mirror production across:

- Backstage topology, replica counts, and ingress/proxies.
- Node runtime, container images, and package managers.
- Database engine/version and corresponding migration state.
- Auth provider mode, callback routing, and session configuration.
- Plugin list, backend modules, catalog providers, and integrations.
- Secret shape/scopes (using staging credentials—never copy production secrets).
- TechDocs builder/storage/search and scheduled jobs.

Data may be anonymized or synthetic. Never copy sensitive production data into staging without authorization.

### 9.2. Upgrade Rehearsal

Run the exact artifact and migration sequence planned for production:

1. Record baseline health, latency, catalog freshness, and task success.
2. Create backups/restore points as planned.
3. Deploy the new version in staging.
4. Run migrations in the exact order.
5. Verify frontend, backend, and plugin startup.
6. Run the regression suite for critical workflows.
7. Inspect logs, metrics, and alerts.
8. Rehearse rollback or roll-forward on a database copy.
9. Record actual timings, issues, and action items.

Never mark a rehearsal as passed if migrations were skipped, integration sandboxes were non-equivalent, or critical workflows were omitted.

### 9.3. Backstage Regression Matrix

| Workflow | Checks | Evidence |
|---|---|---|
| Sign-in | Login/logout, refresh, identity resolution | Auth results, callback traces |
| Catalog | Ingestion, refresh, entity details, relations | Entity counts, freshness, error counts |
| Scaffolder | Run test template, publish sandbox repo, register Component | Task logs, repo, and entity ref |
| TechDocs | Build, publish, read pages, and navigation | Build results, storage URL, portal pages |
| Search | Index, refresh, query | Index status and query smoke checks |
| Permissions | Allow/deny by role and group | Authorization test matrix |
| Integrations | GitHub/SCM/Kubernetes/CI APIs | Status, latency, error rates |
| Custom plugins | Routes, APIs, extension points, and data | Unit/integration/trace evidence |
| Database | Migrations, queries, pools, backup restore | Migration logs and DB metrics |
| Operations | Startup, readiness, restarts, scaling, shutdown | Pod events and SLO dashboards |

### 9.4. Comparing Baseline and Candidate

Collect identical metrics before and after upgrading:

- Backend startup time and restart counts.
- API 4xx/5xx/timeouts and p95/p99 latency.
- Catalog ingestion errors and freshness.
- Scaffolder task success, failure, and duration.
- TechDocs build success and publish latency.
- Auth callback and login failures.
- Database connections, query latency, locks, and migration duration.
- CPU, memory, GC, and resource saturation.

Break down metrics by route, plugin, and version wherever possible. A portal returning HTTP 200 on the home page while Scaffolder tasks fail is not a successful upgrade.

## 10. Canary and Progressive Production Rollout

### 10.1. Choosing a Canary Pattern Suitable for Backstage

Rollout exposure can be limited by:

- A selected developer or owner cohort.
- An internal hostname or route.
- A new replica/backend pool receiving a slice of traffic.
- An internal environment/tenant before broader expansion.
- A pilot workflow prior to opening the entire portal.

However, running two backend versions against a single database requires extreme caution. If migrations or schemas are incompatible across versions, never split traffic randomly between them. Use a separate canary database/schema, or canary only frontend/read-only routes when contracts permit, or upgrade the backend via a strategy supported by the migration guide.

Scaffolder workflows create side effects such as creating repositories and registering catalog entities. Never mirror or dispatch the same task to both versions to "canary," as that creates duplicate resources. Canary tasks must use sandbox test repos, restricted permissions, and proper idempotency.

### 10.2. Suggested Rollout Sequence

Sample plan:

1. Development: upgrade packages, build, unit and contract tests.
2. Staging: migration rehearsal and full regression workflows.
3. Internal canary: platform team or pilot developers use the new portal.
4. Limited production: open to an appropriate cohort/route and monitor SLOs.
5. Broad rollout: gradually increase traffic share or replicas as each gate passes.
6. Complete: close the rollback window, clean up the old version, and update runbooks.

Percentages like 5%, 25%, 50%, and 100% are merely examples; Backstage portals have relatively low traffic and uneven workflows, so cohort/route scoping and minimum sample floors are often more meaningful than raw request percentages.

### 10.3. Prerequisites Before Expanding Scope

- Build artifact/digest matches the tested candidate.
- Backend, frontend, and plugin versions are compatible.
- Database migration state is verified.
- Health/readiness probes and synthetic checks pass.
- Error rates and latency are within SLOs with zero critical regressions.
- Catalog freshness and Scaffolder task success are stable.
- Auth, permissions, and TechDocs operate properly.
- Telemetry is fresh and carries release/version dimensions.
- Rollback/roll-forward paths remain viable.

If telemetry is missing or samples are insufficient, `Hold`. If security flaws, data loss, authorization bypasses, or migration corruption occur, `Fail` and trigger the incident process.

### 10.4. Observing After Each Stage

Never expand scope merely because a timer expired. The observation window must cover:

- Minimum sample floors for critical APIs and workflows.
- At least one Catalog refresh cycle.
- At least one Scaffolder sandbox task execution.
- A TechDocs build/publish cycle if that workflow changed.
- Auth session and refresh behavior.
- Scheduled job and worker cycles if applicable.
- Telemetry freshness and alert evaluations.

Low-traffic portals may require longer windows to collect adequate samples. Supplement with controlled synthetic tests when live traffic is not representative.

## 11. Multi-Replica Database and Backend Rollouts

### 11.1. Avoiding Unintended Concurrent Migrations

If plugins run migrations automatically at backend startup, multiple replicas booting simultaneously may attempt to migrate concurrently. Lock/coordination mechanisms vary by database and plugin; verify behavior rather than assuming. For migrations requiring manual execution, run them per plugin guidance inside a controlled job/step before rolling out backend replicas.

### 11.2. Distinguishing Completed Migrations from Healthy Applications

A finished migration does not guarantee a healthy backend. Check:

- Schema/migration version applied cleanly.
- Primary queries succeed.
- Connection pools are healthy.
- Catalog and plugin services initialize.
- No recurring startup errors appear.
- Background jobs do not misprocess data after schema changes.

### 11.3. Mixed-Version States

Permit mixed-version backends only when:

- API and service contracts are compatible.
- Shared schemas work with both versions.
- Migrations do not break old code.
- Task, session, and queue semantics are not unsafely altered.
- Configs and secrets are supported by both versions during overlap.

If these conditions cannot be proven, use a maintenance window or an approved synchronized downtime deployment.

## 12. Rollback and Roll-Forward

### 12.1. Pre-Deployment Preparation

Record:

- Artifact digests for current and new versions.
- Config revisions and secret versions (never secret values).
- Database backups/snapshots and migration states.
- Old container images and frontend static bundles.
- Deployment revisions, Helm releases, or GitOps commits.
- Rollback commands/runbooks and approvers.
- RTO/RPO targets and no-rollback conditions.

### 12.2. When Binary Rollback Is Appropriate

Rollback works when new code fails while schemas, config, and data remain compatible with the old version. Execute in topology-appropriate order:

1. Pause rollout or stop expanding canary traffic.
2. Maintain sufficient healthy capacity and identify which versions serve traffic.
3. Revert frontend/backend to known-good compatible artifacts.
4. Never revert destructive migrations without a verified data recovery plan.
5. Verify auth, Catalog, Scaffolder, TechDocs, and APIs.
6. Measure recovery until critical workflows return, not just when Pods turn `Ready`.

### 12.3. When Roll-Forward Is Required

Choose roll-forward if migrations broke backward compatibility or the candidate wrote data unreadable by the old version. Keep traffic contained safely, then apply a compatible fix, adapter, or repair migration. Perform data reconciliation before resuming write tasks.

### 12.4. Coordinating Frontend and Backend Rollbacks

A new frontend may call APIs available only on the new backend; an old backend may reject requests from a new frontend. When rolling back, consult your frontend/backend compatibility matrix. Systems serving static assets behind a CDN may have browsers holding cached old or new bundles; versioned assets and cache invalidation must be part of the plan.

### 12.5. Measuring Recovery Time

\[
T_{recovery} = T_{detect} + T_{decision} + T_{execute} + T_{verify}
\]

Measure from when the regression begins or triggers per incident policy until the portal and critical workflows recover within SLO. Never stop the clock when the rollback command returns exit code 0.

## 13. Quality Gates and Decision Framework

| Status | Condition | Action |
|---|---|---|
| `PASS` | Regression suite, SLOs, data integrity, and critical workflows pass; telemetry sufficient | Expand scope as planned |
| `WARN` | Minor regression within tolerance or non-critical issue with assigned owner | Hold stage, review, and monitor |
| `HOLD` | Insufficient samples/window, stale telemetry, or unverified migration | Do not expand; gather additional evidence |
| `FAIL` | Hard threshold breach, data corruption, security/auth bypass, or critical workflow failure | Pause/contain; execute rollback or roll-forward |
| `UNKNOWN` | Unreliable version mapping, evaluators, or logs | Do not promote; restore observability |

Never use weighted aggregate scores that let healthy metrics mask critical failures. Good home page latency never offsets a permission bypass or Scaffolder creating repositories in the wrong organization.

### 13.1. Example Thresholds to Pre-Define

| Group | Metric/Guardrail | Example Gate Criteria |
|---|---|---|
| Availability | Backend health, API success rate | Does not drop below SLO during observation window |
| Latency | p95/p99 across critical APIs | Remains within regression budget |
| Catalog | Entity processing errors / freshness | No spike in critical errors; refreshes within SLA |
| Scaffolder | Task success/failure/duration | Sandbox tasks succeed; zero duplicate publishes |
| Auth | Login/callback/refresh failures | Zero auth regressions or session corruption |
| TechDocs | Build/publish/read success | Critical docs readable and builds error-free |
| Data | Migration/reconciliation | Zero unapproved data loss or corruption |
| Security | Permissions/secret exposure | Zero critical violations |

Exact numeric thresholds must come from your portal's actual SLOs and baselines—never copy examples straight into production.

## 14. Phased Upgrade Runbook

| Phase | Actions | Output Evidence | Gate to Proceed |
|---|---|---|---|
| Plan | Inventory, upgrade notes, dependency matrix, risk review | Upgrade plan and owner list | Clear upgrade path; blockers resolved |
| Development | Bump packages, config, custom code, build/test | Lockfile, CI report, config check | Build, unit, and contract tests pass |
| Staging | Migration rehearsal, workflow regressions, backup restore test | Test report, migration logs, restore results | Critical workflows and data checks pass |
| Canary | Pilot cohort/route, monitor SLOs and tasks | Dashboards, traces, task results | Sufficient sample/window; zero critical regressions |
| Production expansion | Expand replicas/cohorts/traffic incrementally | Stage decisions, rollout events | Every stage gate passes |
| Complete | Close rollback window, clean up, and update docs | Final release report | Owner approval; recovery path clear |

### 14.1. Pre-Production Checklist

- [ ] Upgrade notes and breaking changes reviewed.
- [ ] Dependency, Node, Yarn, and TypeScript versions pinned.
- [ ] Lockfile reproducible and artifact digest recorded.
- [ ] Custom plugins and backend modules built and tested.
- [ ] Config overlays validated.
- [ ] Secrets, auth callbacks, and identity flows tested.
- [ ] Database backup restore rehearsed.
- [ ] Migrations have ordering, owners, lock behavior, and recovery plans.
- [ ] Catalog, Scaffolder, TechDocs, search, and integrations regression-tested.
- [ ] Frontend/backend compatibility verified.
- [ ] Canary cohort, observation window, and kill switch defined.
- [ ] Rollback/roll-forward plan and RTO/RPO approved.

### 14.2. Post-Stage Checklist

- [ ] Running artifacts/versions match the release manifest.
- [ ] Replica health/readiness stable.
- [ ] API error rates and latency within thresholds.
- [ ] Catalog freshness and entity error counts within thresholds.
- [ ] Scaffolder sandbox tasks pass.
- [ ] TechDocs build/publish/read pass.
- [ ] Auth and permission tests pass.
- [ ] Database pool, query, and migration metrics stable.
- [ ] Telemetry fresh with sufficient sample coverage.
- [ ] Decision explicitly recorded as Pass/Warn/Hold/Fail/Unknown.

## 15. Evidence Bundle and Upgrade Report

Every upgrade requires an evidence bundle enabling reviewers to verify exactly which versions were tested in which environments:

1. **Release manifest:** Backstage release, package versions, commit, image digest, Node/Yarn versions.
2. **Upgrade matrix:** breaking changes, deprecations, migrations, and owners.
3. **Config evidence:** config revision, validation results, and secret version references.
4. **Build/test evidence:** install, typecheck, lint, unit, integration, and contract reports.
5. **Database evidence:** backup/restore rehearsal, migration state, duration, and reconciliation.
6. **Functional evidence:** Catalog, Scaffolder, TechDocs, search, auth, and integration tests.
7. **Observability:** health, errors/latency, task metrics, resource, and database metrics.
8. **Rollout evidence:** environment, cohort, timestamps, replica/traffic states, and stage decisions.
9. **Recovery evidence:** rollback/roll-forward rehearsal, measured RTO/RPO, and data compatibility.
10. **Decision record:** Pass/Warn/Hold/Fail/Unknown, approver, owner, and follow-ups.

### 15.1. Sample Release Decision Record

```yaml
backstageUpgrade:
  releaseId: backstage-2026-11-30-01
  sourceCommit: <source-commit>
  targetCommit: <target-commit>
  targetImageDigest: sha256:<verified-digest>
  environment: staging
  runtime:
    node: <verified-version>
    packageManager: <verified-version>
  checks:
    configValidation: PASS
    buildAndUnitTests: PASS
    pluginCompatibility: PASS
    databaseMigration: PASS
    catalogWorkflow: PASS
    scaffolderWorkflow: PASS
    techdocsWorkflow: PASS
    authentication: PASS
    rollbackReadiness: PASS
  observation:
    startedAt: "<UTC timestamp>"
    endedAt: "<UTC timestamp>"
    telemetryFresh: true
    sampleCoverage: <verified-summary>
  decision: PASS
  approvedBy: <release-owner>
```

This is a schema template, not output from an actual deployment. Replace placeholders with verified versions, digests, and timestamps. Never record secret values in decision records.

### 15.2. Sample Conclusion

"Backstage target commit X built and passed tests in staging with Node/Yarn version Y. Catalog refresh, Scaffolder sandbox publish/register, TechDocs build/read, and GitHub auth all passed. Migration M completed on the staging database restored from a test backup with no destructive migrations. The Platform group canary ran through observation window W with API errors/latency within SLO and zero permission regressions. Decision: expand production in stages; binary rollback remains compatible with the current schema within the defined rollback window."

Only record a conclusion like this when evidence supports every statement. If a database restore rehearsal was skipped or a task did not run, explicitly state the limitation.

## 16. Real-World Scenarios and Decision Making

### Scenario A — Build Passes, but Backend Plugin Fails to Start

The CI build succeeds, yet production startup reports an unresolvable service API because a custom plugin still uses a legacy API.

**Resolution:** Pause rollout; inspect startup logs and plugin registration; fix the custom plugin per the API migration guide; add a backend startup integration test. Never scale up replicas to mask startup failures.

### Scenario B — Catalog Refresh Fails Post-Upgrade

The portal loads normally, yet entities from GitHub stop updating and freshness breaches SLA.

**Resolution:** Check providers/processors, token scopes, rate limits, schedules, and ingestion logs. Compare entity errors before and after. If catalog data is corrupted or critical relations disappear, hold the stage and revert to a known-good plugin/config.

### Scenario C — Scaffolder Creates Duplicate Repositories

After upgrading an action, a retried task creates a new repository instead of recognizing that the earlier publish succeeded.

**Resolution:** Pause template workflows, inspect task logs and repository state; add idempotency/duplicate handling and test task retries. Never delete repositories automatically.

### Scenario D — Migration Succeeds, but Old Code Is Incompatible

The new backend added schema fields and wrote new data. Rolling back to the old image causes query failures.

**Resolution:** Do not mechanically roll back the binary; assess data state, deploy an adapter/roll-forward fix, or execute a repair migration. For future upgrades, enforce expand–migrate–contract and dual-version rehearsals.

### Scenario E — OAuth Callback Fails Only in Production

Staging sign-in succeeds, yet production returns `redirect_uri_mismatch` after a domain change.

**Resolution:** Inspect `app.baseUrl`, `backend.baseUrl`, registered callback URLs, ingress TLS, and forwarded headers. Do not rotate client secrets when evidence points to a mismatched redirect URI.

### Scenario F — TechDocs Builds Successfully, but Portal Shows Not Found

The builder produces output, yet Component pages report missing documentation.

**Resolution:** Verify the `backstage.io/techdocs-ref` annotation, publisher/storage URLs, permissions, and entity locations. Separate build failures from publish failures and read-path failures.

### Scenario G — Canary Receives Too Few Requests for Evidence

The pilot group only accesses the portal a few times; dashboards show zero errors.

**Resolution:** `Hold`; never conclude `PASS` from tiny samples. Run controlled synthetic workflows for Catalog, Scaffolder, auth, and TechDocs; continue observing across scheduled refresh/task cycles.

### Scenario H — New Secret Reaches Only Some Pods

One replica uses the new token while another still returns 401.

**Resolution:** Check Secret versions, Pod templates/revisions, and rollout status; complete a uniform rollout and test integrations per replica via routing or health diagnostics. Never log tokens.

## 17. Practice Exercises

### Exercise 1 — Building an Upgrade Inventory

A portal includes Backstage core, 12 plugins, 3 custom backend modules, Node.js, PostgreSQL, and a TechDocs builder. Create an inventory with owners, current/target versions, and risks for every component.

**Hint:** Group by core, frontend, backend, plugins, runtime, database, and docs; note release notes, peer dependencies, config, and migrations. Every critical component needs an owner and test evidence.

### Exercise 2 — Detecting an Unsafe Mixed-Version State

Backend v2 runs a migration altering a table structure; one backend v1 replica still serves traffic during canary. State the prerequisites required before permitting this rollout.

**Hint:** The schema must be compatible with both versions, the migration cannot break legacy queries, and tasks/workers must not misprocess rows. If unproven, use an isolated schema/maintenance window or deploy in the order supported by the migration guide.

### Exercise 3 — Deciding Between Rollback and Roll-Forward

After a production upgrade, the new backend errors when reading certain records migrated to a new format. The old image cannot parse this format. Propose a recovery strategy.

**Hint:** Contain traffic and stop risky write paths; avoid mechanically rolling back binaries. Use an adapter/roll-forward or repair migration, reconcile data, and verify on a clone before resuming.

### Exercise 4 — Designing a Canary for Scaffolder

You want 10% of developers to use the new backend. Scaffolder tasks create repositories and register Components. Design the canary to avoid duplicate side effects.

**Hint:** Select an explicit cohort, use sandbox organizations/repositories, never mirror tasks to both backends, guarantee sticky task routing to the intended version, enforce retry/idempotency handling, and observe task success/failure before expanding.

### Exercise 5 — Defining an Observation Window

A portal refreshes its catalog every 20 minutes, runs TechDocs builds hourly, and has only 15 pilot users. You plan a 10-minute observation before expanding to 100%. Critique this plan.

**Hint:** Ten minutes covers neither a catalog cycle nor a TechDocs cycle. Add synthetic tests, wait for required workflow cycles, and enforce sample floors. When evidence is lacking, `Hold` rather than trusting a timer.

## 18. Upgrade Handover Checklist

### Pre-Upgrade

- [ ] Version inventory and owners complete.
- [ ] Release notes, breaking changes, and upgrade path reviewed.
- [ ] Dependency/peer dependency and runtime compatibility verified.
- [ ] Branch, lockfile, and artifacts reproducible.
- [ ] Config, schema, env, and secret changes listed.
- [ ] Database migration and backup/restore rehearsals complete.
- [ ] Rollback/roll-forward plan approved.

### During Development and Staging

- [ ] Build, typecheck, lint, unit, and integration tests pass.
- [ ] Custom plugins and backend modules compatible.
- [ ] Catalog, Scaffolder, TechDocs, search, auth, and integrations regressions pass.
- [ ] Migrations execute in exact order and data reconciliation passes.
- [ ] Staging topology and runtime mirror production.
- [ ] Alerts, dashboards, and telemetry include release/version dimensions.

### During Canary and Production

- [ ] Cohort/route and rollout stages defined.
- [ ] No mixed-version database traffic without proven compatibility.
- [ ] Scaffolder side effects controlled.
- [ ] SLOs, samples, observation windows, and hard gates met.
- [ ] Pause/kill switches and rollback paths ready.
- [ ] Each stage has a decision record and approver.

### Post-Upgrade

- [ ] Portal and critical workflows remain stable through the observation window.
- [ ] Catalog freshness, Scaffolder task success, and TechDocs availability meet targets.
- [ ] Migration and data integrity confirmed.
- [ ] Rollback window closed by criteria, not solely by schedule.
- [ ] Old versions cleaned up and runbooks/documentation updated.
- [ ] Issues, action owners, and lessons learned recorded for the next upgrade.

## Key Takeaways

- Backstage comprises frontend, backend, plugins, runtime, config, database, and integrations; upgrade it as a multi-component system.
- Inventory versions and read upgrade notes before bumping dependencies.
- Keep package manager, Node runtime, and lockfiles consistent across local, CI, and containers.
- Test internal plugins, Scaffolder actions, catalog processors, auth, and TechDocs—never just the home page.
- Database migrations can make binary rollbacks unsafe; favor expand–migrate–contract and restore rehearsals.
- Never run mixed-version backends against a shared database without proven schema and API compatibility.
- Scaffolder canaries require side-effect controls; never mirror repository-creation tasks across two backends.
- Expand across development → staging → canary → production with gates and evidence at every stage.
- Hold when samples or telemetry are insufficient; Fail on data corruption, security bypasses, or critical workflow failures.
- Measure rollback until the portal and business workflows recover; if data is incompatible, choose roll-forward or repair.
