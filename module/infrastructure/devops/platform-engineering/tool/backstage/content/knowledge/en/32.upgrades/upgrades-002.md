# Reading Release Notes, API Changes, and Migration Guides

> **Chapter:** Upgrades  
> **Module:** DEVOPS_BACKSTAGE  
> **Scope:** Reading and evaluating Backstage and plugin release notes, identifying API and configuration changes, planning migrations, verifying compatibility, and safely rolling out developer portal upgrades.

## 1. Objectives and Context

A Backstage portal is assembled from many packages: frontend app, backend, plugins, shared libraries, databases, and integrations with SCM, CI/CD, Kubernetes, identity providers, or internal systems. An upgrade can change APIs used by custom plugins, configuration structures, backend module registration, Catalog schemas, Scaffolder actions, or database migrations.

Therefore, reading release notes is not just scanning a list of new features. The engineer performing the upgrade must determine which changes affect the current repository, plugins, configuration, data, and operational processes, then cross-reference migration guides to establish the conversion sequence and required verification evidence.

After completing this lesson, learners will be able to:

1. Accurately identify the running versions of Backstage, plugins, runtime, and dependencies.
2. Read release notes and changelogs by impact level rather than focusing only on new features.
3. Identify breaking changes, deprecations, behavior changes, security fixes, and migration requirements.
4. Trace changed APIs to the packages, plugins, and custom code currently in use.
5. Evaluate compatibility across frontend, backend, plugins, config schemas, and databases.
6. Translate migration guides into an ordered list of changes with owners and verification methods.
7. Upgrade incrementally on a branch and in staging while keeping artifacts and dependency locks reproducible.
8. Establish a rollback or roll-forward plan based on data compatibility.
9. Maintain a release record so others can review and reproduce upgrade decisions.

**Principle:** Never upgrade simply because a package has a new version. First understand the target release, related changes, dependency graph, and migration prerequisites of the running portal.

## 2. Identifying the Current Version and Upgrade Scope

Before reading release notes, document the actual current state. Without knowing which commit, image, and packages the portal is running, it is easy to compare the wrong releases or validate a source tree that does not match production.

### 2.1. Establishing a Baseline

Collect:

| Component | Information to Record |
|---|---|
| Backstage source | Git commit, branch/tag, and build timestamp |
| Frontend/backend image | Deployed image digest |
| Core packages | Package names and versions in manifest/lockfile |
| Plugins | Frontend/backend packages, versions, and custom extensions |
| Runtime | Node.js, package manager, and versions |
| Workspace | Yarn workspace, lockfile, and package layout |
| Configuration | Config source/commit, schema, and secret references |
| Database | Engine, schema/migration state, and latest backup |
| Integrations | SCM, CI/CD, Kubernetes, identity, and endpoints |
| Custom code | Internal plugins, backend modules, API extensions, and local patches |
| Deployment | Helm/Kustomize/manifests, environment values, and rollout strategy |

Distinguish three version layers:

- **Source version:** code and packages committed in the repository.
- **Built artifact version:** images or bundles built from source.
- **Running version:** the actual artifacts running in each environment.

If environments are running different digests, create separate inventories before upgrading.

### 2.2. Inspecting Package Manifests and Lockfiles

In a Backstage monorepo, inspect the relevant package manifests, workspace configuration, and lockfile. Identify:

- Whether core packages are declared directly at the root or in sub-packages.
- Which plugins have separate frontend packages, backend packages, or modules.
- Which packages are direct dependencies versus transitive dependencies.
- Whether any resolutions, overrides, or package patches exist.
- Whether internal packages use non-public APIs or import from internal paths.
- Whether the lockfile accurately reflects the current manifests.

Do not edit the lockfile manually to force the dependency resolver to pick a desired version. Update manifests according to compatibility guidance, then use the package manager to generate a consistent lockfile.

### 2.3. Defining the Target Release

Explicitly state:

- Current version and target release.
- Intermediate versions to traverse if a direct upgrade is not possible.
- Plugins that must be upgraded alongside core.
- Supported runtimes and databases.
- Target release milestone.
- Test environments and reviewers.

Do not assume all Backstage packages and plugins share the same version number or release cadence. Evaluate each package by its dependency ranges, peer dependencies, release notes, and compatibility statements for the selected version.

## 3. Finding and Reading the Right Release Notes

### 3.1. Reading Order for Sources

Prioritize documentation tied directly to the target release/package:

1. Backstage core release notes or changelogs.
2. Backstage migration/upgrade guides for the target version span.
3. Changelogs and release notes for every installed plugin or backend module.
4. API references and migration notes for modified packages.
5. Security advisories or relevant runtime/database support announcements.
6. Release notes for external integration tools if their APIs or authentication changed.

Website documentation may reflect a newer version than the repository is running. Check dates, tags, versions, and branches; do not apply instructions for a newer release to an older one unless compatibility is explicitly stated.

### 3.2. Categorizing Changelog Entries by Impact

When reading each release entry, classify it:

| Change Category | Meaning | Required Action |
|---|---|---|
| Added | New API, feature, or package | Determine if it needs enabling or configuration |
| Changed | Behavior or defaults changed | Compare against current portal behavior |
| Deprecated | API still works but replacement is recommended | Schedule migration before removal |
| Removed | API, config, or behavior removed | Find all usages and migrate |
| Fixed | Bug fixed | Determine whether old workarounds should be removed |
| Security | Vulnerability or hardening | Assess urgency and exposure |
| Migration | Changes requiring pre/post-upgrade actions | Write runbook and rollback conditions |
| Breaking | Incompatible change | Block upgrade until a migration path exists |

Do not treat every `Changed` entry as breaking; conversely, do not ignore default behavior changes just because the API still compiles. Runtime behavior can change even without TypeScript errors.

### 3.3. Creating an Impact Record for Each Entry

For each relevant change, record:

- Release/package and source link.
- Brief description of the change.
- Category: breaking, deprecated, behavior, security, migration, or optional.
- Packages/plugins/custom files potentially affected.
- How to verify whether the API/config is in use.
- Required changes.
- Mandatory tests.
- Owner and status.

Example:

| Release Note | Category | Affected Area | Action |
|---|---|---|---|
| Backend plugin registration changed | API/breaking | Backend entrypoint and internal plugins | Migrate registration per migration guide, run startup tests |
| Config key renamed or schema tightened | Config | `app-config` and deployment values | Search all environment configs, update, and validate |
| Catalog processing changed | Behavior/data | Entity providers and processors | Test ingestion, relations, ownership, and duplicates |
| Scaffolder action input changed | API/behavior | Template YAML and custom actions | Check parameter schemas, action outputs, and task runs |
| Plugin requires newer Node runtime | Platform | Build image and CI | Update runtime, build/test in the same environment |
| New database migration | Data | Database and backend startup | Back up, verify ordering and compatibility |

## 4. Identifying APIs and Compatibility Surfaces

An API change can occur in public packages, plugin contracts, configuration, data, or inter-service communication behavior. Pinpointing the right layer prevents misguided code edits and missed runtime regressions.

### 4.1. Frontend Plugin APIs

Inspect changes related to:

- Creating plugins, extensions, routes, and entity pages.
- API references imported from core/plugin packages.
- Components, hooks, contexts, and service references.
- Retrieving identity, tokens, or permission state.
- Registering tabs/cards in Catalog entity pages.
- Router paths, navigation, and deep links.
- Rendering loading, error, and empty states.

Search for imports of changed packages across the app and custom plugins. If release notes mark an API as deprecated, identify the recommended replacement and whether it can be migrated plugin by plugin.

### 4.2. Backend Plugin APIs

This is a high-risk surface because backend plugins frequently connect to databases, auth, SCM, Catalog, and external services.

Check:

- Creating and registering backend plugins/modules.
- Router mounting and route paths.
- Dependency injection and service references.
- Lifecycle, startup, and shutdown hooks.
- Database clients, transactions, and migrations.
- Authentication/authorization middleware.
- Schedulers, task runners, and background processing.
- Loggers, metrics, tracing, and error handling.
- Plugin configuration and secret access.

If a migration guide transitions from a legacy backend model to the new backend system, list which plugins already support the new model, which need adapters, and which cannot migrate yet. Do not migrate everything at once if plugins can be migrated independently with verifying tests.

### 4.3. Catalog APIs and Entity Model

Review changes regarding:

- Entity schemas and validation.
- Entity references, namespaces, kinds, and relations.
- Processors, providers, locations, and ingestion.
- Catalog query APIs and pagination.
- Ownership, Group/User mapping, and annotations.
- Permission checks on entities.
- Refresh, orphan cleanup, and conflict resolution.

Test with real entities and fixtures: `Component`, `API`, `System`, `Resource`, `Group`, and `User`. A schema change can render older entities invalid or drop relations while the frontend still loads.

### 4.4. Scaffolder APIs and Template Contracts

Check:

- Template API versions and schemas.
- Parameter validation and defaults.
- Action IDs, input/output schemas, and registration.
- Template filters and extensions.
- Task status, logs, and cancellation.
- SCM publish actions and Catalog registration.
- Permissions and credential scopes.

Templates can live across many repositories, not just the Backstage repository. When actions or schemas change, locate both centrally managed and distributed templates; plan migrations according to usage.

### 4.5. Auth, Permission, and Identity APIs

Evaluate:

- Provider configuration, callback URLs, and issuers.
- Sign-in resolvers and identity claims.
- User/Group entity mapping.
- Token exchange and credential forwarding.
- Permission definitions, policies, and resource rules.
- Frontend permission APIs and backend enforcement.
- Session/cookie behavior and caching.

An auth upgrade can affect every portal user. Test with multiple accounts and roles, including standard users, owners, and admins; verify both allowed and denied access.

### 4.6. TechDocs and Integration Plugins

Check changes regarding:

- TechDocs builder, generator, publisher, and storage.
- Metadata/annotations linking entities to documentation.
- Frontend/backend plugin registration.
- SCM/CI/CD/Kubernetes API clients.
- Credential formats, token scopes, and TLS.
- Network egress, proxies, and rate limits.

A successful TechDocs build alone does not prove the portal can read the published artifact. Test building, publishing, and reading from Backstage.

## 5. Distinguishing Breaking Changes, Deprecations, and Behavior Changes

### 5.1. Breaking Changes

A change is breaking if existing code, configuration, or data stops working correctly without modification. Examples:

- Removing an export or changing the signature of an API used by a custom plugin.
- Changing required schemas so existing configs fail validation.
- Changing routes or response shapes relied upon by frontend consumers.
- Removing a backend extension or action currently in use.
- Altering a database schema in a way the old binary cannot read.

Handling: locate all consumers, migrate, run compatibility tests, and do not deploy until mandatory dependencies are ready.

### 5.2. Deprecations

Deprecated APIs usually remain functional for a period but may be removed later.

- Identify the version in which it was marked deprecated.
- Note the replacement API and target removal release if documented.
- Locate usages across the app and plugins.
- Migrate and add tests to prevent reintroducing the old API.
- Monitor warnings post-upgrade.

Do not ignore warnings, as they can become blockers in the very next release.

### 5.3. Behavior Changes

Behavior changes may not trigger compile errors:

- Default configs change.
- Retries/timeouts change.
- Entity refresh or processing semantics change.
- Permissions are evaluated at a different point.
- Empty/null/undefined handling changes.
- Sorting, pagination, or caching changes.
- Schedulers run on a different lifecycle.

Test behavior with representative data and compare before/after outcomes. Do not rely solely on TypeScript compilation or unit tests of custom code.

### 5.4. Security Changes

Security fixes may require new configuration or permission adjustments. Determine:

- Affected versions and patched versions.
- Portal exposure conditions.
- Whether credentials must be rotated or tokens revoked.
- Whether logs or audits need inspection.
- Whether the patch introduces breaking behavior.
- Deployment deadlines under security policy.

If a vulnerability is actively exploited, follow incident/security procedures rather than waiting for a scheduled upgrade window.

## 6. Cross-Referencing Release Notes Against the Repository

Reading release notes only produces a list of suspects. You must verify whether the portal actually uses the modified API or configuration.

### 6.1. Searching for Packages and Symbols

In the repository, you can use `ripgrep` to search for package names, APIs, or config keys mentioned in the changelog:

~~~bash
rg -n "package-or-symbol-name" packages plugins app-config*.yaml
rg -n "deprecated-config-key" .
rg -n "oldActionId|oldApiName" --glob "*.ts" --glob "*.tsx" --glob "*.yaml"
~~~

Replace placeholders with real package names, symbols, and config keys from the release notes. Exclude build outputs, generated files, and dependency folders if they add noise.

Search also for:

- Direct imports.
- Re-exports through internal packages.
- Wrappers/helpers hiding legacy APIs.
- Configuration across all environments.
- Templates and catalog descriptors in external repositories.
- CI workflows, Helm values, and deployment manifests.

### 6.2. Inspecting the Dependency Graph

Identify direct dependencies, peer dependencies, and transitive dependencies. If Plugin A requires a different core version range than Plugin B, do not blindly upgrade individual packages to the latest version number.

Record:

- Conflicting packages.
- Current constraints and required constraints.
- Packages that must be upgraded together.
- Any plugins not yet supporting the target release.
- Internal patches/forks needing updates.
- Whether the upgrade can be split into compatible phases.

### 6.3. Distinguishing Public APIs from Implementation Details

Prefer public exports and API references. Importing from internal paths or relying on implementation details can break without the compatibility guarantees of public APIs.

If a custom plugin imports internal paths:

1. Determine why the internal API was originally needed.
2. Find the equivalent public API.
3. Consult the migration guide.
4. Create an adapter to isolate the dependency if immediate migration is not possible.
5. Write contract tests for the adapter.
6. Document the risk and removal plan.

## 7. Reading Migration Guides and Converting Them into an Execution Plan

A migration guide provides operational instructions for a specific upgrade path. Read it sequentially and do not skip preconditions.

### 7.1. Checking Prerequisites

Before running any migration, determine:

- Supported source versions.
- Target version and required intermediate versions.
- Required Node.js and package manager versions.
- Database engine/version and migration privileges.
- Plugins that must upgrade before or after core.
- New mandatory config keys.
- Available codemods or helper scripts.
- Whether the migration alters data or only code.
- Downtime or rolling compatibility requirements.
- Irreversible steps.

If a migration guide omits a critical condition, check the relevant package documentation or test in staging; do not guess.

### 7.2. Breaking Migrations into Work Items

Each migration item should include:

| Field | Example Content |
|---|---|
| ID | MIG-01 |
| Source | Release note/migration guide and version |
| Scope | package, plugin, config, database, or template |
| Current state | existing code/config/data |
| Target state | post-migration state |
| Action | specific change |
| Dependency | prerequisite tasks |
| Owner | responsible person |
| Verification | test proving completion |
| Rollback | how to revert or roll-forward condition |
| Status | pending/in progress/done/blocked |

Do not lump "upgrade Backstage" into a single giant task without acceptance criteria.

### 7.3. Ordering by Dependencies

A commonly used sequence, adjusted per the specific migration guide:

1. Prepare branch, backup, and baseline.
2. Update runtime/toolchain if required by the release.
3. Update core packages and dependency resolution.
4. Migrate deprecated or breaking APIs and config.
5. Update frontend/backend plugins and custom extensions.
6. Update Catalog providers, Scaffolder templates/actions, and TechDocs integrations.
7. Run database migrations in plugin-specified order.
8. Build artifacts and verify in staging.
9. Roll out and run functional checks.
10. Expand rollout once gates pass.

If the migration guide mandates a different order, follow the guide. Never run database migrations before confirming binary compatibility.

## 8. Executing Dependency and Code Upgrades

### 8.1. Preparing the Upgrade Branch

- Create a dedicated branch from a known-good commit.
- Save baseline package manifests and the lockfile.
- Record the target release and package list.
- Separate unrelated formatting or refactors from the migration.
- Keep one logical change per commit when possible.
- Request reviews from custom plugin and platform owners.

### 8.2. Updating Packages

Use the package manager specified by the repository. In some Backstage workspaces using Yarn, the Backstage CLI may provide version bump commands; check `backstage-cli` and the target release instructions before running.

Illustrative example for a Yarn workspace:

~~~bash
yarn backstage-cli versions:bump
yarn install
~~~

The bump command may update package manifests and the lockfile depending on CLI capabilities and installed versions. Review the entire diff, especially plugin packages, peer dependencies, resolutions, and the lockfile. Do not treat a successful command run as proof that all plugins are compatible.

If the migration guide specifies exact package versions or ordering, follow those instructions and update related package groups incrementally.

### 8.3. Updating Custom Plugins

For each internal plugin:

1. Locate deprecated or removed APIs.
2. Switch imports to supported public APIs.
3. Update signatures, dependency injection, or routes.
4. Update config schemas and validation.
5. Verify auth/permissions and error handling.
6. Update tests, mocks, and fixtures.
7. Build the package independently if the workspace supports it.
8. Verify the plugin integrated within the real app.

Keep adapters at the boundary between custom plugins and volatile APIs. This concentrates future migrations in one place.

### 8.4. Updating Configuration

Compare config schemas before and after:

- Renamed or removed keys.
- New required keys.
- Type changes.
- Changed default values.
- Secret reference or credential format changes.
- New URLs, callbacks, and endpoints.
- Missing environment-specific configuration.
- Custom plugin config schemas.

Never place secret values into version-controlled config files. After changing keys, locate and update all environments, Helm values, deployment manifests, CI variable mappings, and secret manager references.

## 9. Database and Data Migrations

### 9.1. Identifying Plugin Ownership of Migrations

A Backstage backend may contain multiple plugins with separate databases or schemas. Read each plugin's migration notes:

- Does the migration run automatically at backend startup or require a separate command?
- Does it require DDL privileges?
- Does it introduce locks or downtime?
- Is the migration idempotent / safe to re-run?
- Does it involve large data changes or backfills?
- Can the old binary run against the new schema?
- Are down/rollback migrations supported?

Do not assume a single generic migration tool can roll back every plugin database.

### 9.2. Backup and Rehearsal

Before running migrations:

1. Record the database version and schema state.
2. Create a consistent backup.
3. Verify the backup can be restored.
4. Restore into an isolated staging database.
5. Run migrations on the restored copy.
6. Verify row counts, constraints, indexes, and plugin queries.
7. Measure migration duration and lock impact.
8. Test booting the target binary.
9. If possible, test compatibility of the old binary against the new schema.
10. Record timings and results.

A backup that has not been restore-tested is not sufficient proof of recoverability.

### 9.3. Expand–Migrate–Contract

For schema changes requiring multiple versions to run concurrently, consider this pattern:

1. **Expand:** add fields/tables/indexes compatible with current code.
2. **Deploy compatible code:** new code can read/write old and new schemas as planned.
3. **Migrate/backfill:** migrate data in checkpointed batches.
4. **Switch:** cut reads/writes over to the new structure.
5. **Observe:** reconcile data and monitor errors.
6. **Contract:** remove old fields/structures once the rollback window closes.

Not all migrations can use this pattern. If a destructive migration is required, clearly define downtime, data restore, or roll-forward strategies.

### 9.4. Verifying Data Post-Migration

- Database migration history is accurate.
- Schemas and indexes exist.
- Catalog entities and relations are intact.
- Scaffolder task history and queues have no errors.
- Plugin settings and integration state read/write properly.
- No unexpected duplicate or orphan records.
- Query latency and connection pools remain within thresholds.
- Background jobs do not run repeatedly or skip executions.

## 10. Pre-Rollout Testing

### 10.1. Testing by Layer

| Test Layer | What to Verify |
|---|---|
| Static/typecheck | API usage and type compatibility |
| Unit | Custom plugin and adapter logic |
| Component | Routers, services, lifecycle, and config |
| Contract | API request/response, action input/output |
| Integration | Database, SCM, identity, search, TechDocs |
| Catalog | Ingestion, entity refs, owners, and relations |
| Scaffolder | Templates, actions, and task execution |
| Auth/permission | User/Group, allow/deny, and resource access |
| E2E | User flows from UI through backend and external systems |
| Migration | Before and after schema/data |
| Resilience | Startup, retries, timeouts, and dependency failures |

### 10.2. Running Repository Checks

The commands below are examples; use your repository's actual scripts:

~~~bash
yarn install --immutable
yarn tsc
yarn lint
yarn test
yarn build:all
~~~

If the repository does not define one of these scripts, use the corresponding script or package command. Do not skip typecheck or test failures just because a plugin is not yet compatible; log the blocker clearly and resolve it before proceeding.

### 10.3. Checking Config and Startup

- Validate all environment configs.
- Start the backend against the migrated staging database.
- Verify plugins and modules are registered.
- Inspect startup logs, warnings, and deprecations.
- Verify configured health endpoints.
- Call read-only APIs for Catalog, Search, and integrated plugins.
- Verify frontend loads and routes have no errors.

### 10.4. Functional Testing by Module

**Software Catalog**

- Ingest a new entity.
- Update owner/lifecycle metadata.
- Verify relations, locations, and refreshes.
- Confirm no duplicate or orphan entities.

**Software Templates / Scaffolder**

- Render templates.
- Validate parameters.
- Execute a task in an SCM sandbox.
- Verify action inputs/outputs and publish permissions.
- Confirm the entity is registered after repository creation.

**TechDocs**

- Build docs from a repository.
- Publish the artifact.
- Open docs from the entity page.
- Verify links and read permissions.

**DevOps Plugins and Integrations**

- Load frontend pages and backend APIs.
- Verify SCM/CI/CD/Kubernetes connectivity.
- Verify token scopes and permissions.
- Test timeouts, rate limits, and error handling.

**Identity and Governance**

- Log in as a regular user and as an owner.
- Verify User/Group resolvers.
- Check permission allow/deny decisions.
- Confirm audit logs are recorded and secrets are not leaked.

## 11. Environment Rollout and Risk Control

### 11.1. Promoting Across Environments

A reference flow:

~~~text
Upgrade branch
     |
     v
Dependency + API migration
     |
     v
Build / unit / contract tests
     |
     v
Staging database restore + migration
     |
     v
Staging deployment
     |
     v
Catalog / Auth / Scaffolder / TechDocs / Plugin E2E
     |
     v
Approval + release record
     |
     v
Production rollout
     |
     v
Post-release verification
~~~

Do not promote simply because an image built successfully. Staging must use configurations and dependencies sufficiently similar to production to validate migrations.

### 11.2. Choosing a Rollout Strategy

- **Rolling Update:** suitable when replicas and schemas are compatible during concurrent operation; verify readiness, capacity, and mixed-version behavior.
- **Blue-Green:** suitable when validating the new version independently prior to cutover; evaluate database/shared state and route-back behavior.
- **Canary:** suitable when traffic or cohorts can be split and metrics are reliable; define minimum sample floors and promotion gates.
- **Recreate:** may be simpler when concurrent execution is unsupported, but requires accepting downtime and verifying startup/recovery.

A Backstage portal may consist of frontend, backend, and worker/background tasks; the rollout choice must account for all components, not just the backend Deployment.

### 11.3. Promotion Gates

Before advancing to the next stage, verify:

- Build originates from a reviewed commit and lockfile.
- Artifact digest is recorded.
- Config validation and secret references pass.
- Database migrations pass and data is reconciled.
- Plugin startup and health checks pass.
- Catalog, auth, Scaffolder, TechDocs, and integration smoke tests pass.
- Error rates, latency, and resource usage are within thresholds.
- No unresolved security blockers remain.
- Rollback/roll-forward paths are confirmed.
- Owner and approver have reviewed the evidence.

If telemetry is missing or sample coverage is insufficient, hold the rollout in `HOLD`/`INCONCLUSIVE`; never treat missing data as `PASS`.

## 12. Rollback, Roll-Forward, and Compatibility

### 12.1. When Rollback Can Be Safe

Roll back binaries/config to a known-good version when:

- The new schema remains compatible with the old binary.
- The migration did not delete or alter data in an unreadable way.
- Old configs and secrets are still valid.
- Running plugins and background tasks can be handled safely.
- Old artifact digests are preserved.
- Reverting does not cause loss of newly created data.

After rolling back, re-run smoke tests and verify the exact expected image, config, and routes are restored.

### 12.2. When Roll-Forward Is Required

Rolling forward may be safer when:

- Database migrations have no supported rollback path.
- The old binary is incompatible with the new schema.
- Events or records have already been written in the new format.
- Side effects cannot be undone by changing images.
- External APIs or integrations have already changed state.

Halt promotion, restrict failing functionality, preserve evidence, and deploy a tested forward fix. If a database restore is necessary, evaluate RPO and valid post-backup changes before proceeding.

### 12.3. Do Not Equate App Rollback with Full System Rollback

A Backstage release can simultaneously change:

- Container images.
- Config and secret references.
- Plugin packages.
- Database schemas/data.
- Catalog sources and templates.
- External integration permissions.
- TechDocs artifacts or publisher configuration.

Rolling back an image does not automatically restore all of these components. The release plan must specify what can be reverted, what requires compensation or roll-forward, and who approves.

## 13. Example: Translating Release Notes into a Migration Plan

Suppose a portal uses a custom Catalog plugin, a service-creation template, and a TechDocs publisher. The target release announces:

1. A legacy backend API is marked deprecated.
2. A plugin configuration key changed.
3. A plugin requires a newer runtime.
4. A database migration adds an index.
5. A Scaffolder action changed its output schema.

The upgrade team executes:

| Step | Action Required | Evidence |
|---|---|---|
| 1 | Identify backend packages and custom code using the deprecated API | Search results / code references |
| 2 | Locate old config keys across all environments | Config diff and validation |
| 3 | Check Node/package manager versions in CI and images | Runtime matrix |
| 4 | Rehearse the database migration on a restored database | Migration logs and query checks |
| 5 | Find templates invoking the old action | Template inventory |
| 6 | Update action schema and template consumers | Contract tests / task run |
| 7 | Build new artifacts and deploy to staging | Image digest, rollout record |
| 8 | Run Catalog, Scaffolder, TechDocs, and auth E2E | Test report |
| 9 | Review compatibility and rollback plan | Approval record |
| 10 | Promote per rollout gates | Metrics and release decision |

The key is that every line in the release notes maps to a code/config/data surface, an action, and a verification step. Never treat "read release notes" as the sole evidence.

## 14. Hands-On Lab: Preparing a Backstage Upgrade

**Context:** An organization runs a portal with Software Catalog, Software Templates, TechDocs, and three internal plugins. The Platform team wants to upgrade core and plugins to a selected release. One plugin uses a deprecated API, one template calls a custom action, and the backend has its own database.

### Tasks

1. Record the baseline source commit, image digest, core/plugin versions, Node, and package manager.
2. Select a target release and gather the corresponding release notes, changelogs, and migration guides.
3. Categorize at least 10 changes as breaking, deprecated, behavior, security, migration, or optional.
4. Locate affected packages, symbols, config keys, and templates.
5. Build a dependency graph and identify conflicting packages/plugins.
6. Write migration work items with owners, preconditions, actions, verifications, and rollback conditions.
7. Replace a deprecated API in a custom plugin with a supported public API.
8. Update config keys and validate all environment values.
9. Migrate a custom Scaffolder action and template to the new schema.
10. Restore the database into staging, run migrations, and reconcile data.
11. Build and test artifacts from the exact same commit and lockfile.
12. Run smoke tests for Catalog, Auth, Scaffolder, TechDocs, and plugins.
13. Rehearse image/config rollback if schema compatibility permits.
14. Identify scenarios requiring roll-forward if a migration is irreversible.
15. Write a release record and recommend a promote/hold decision.

### Impact Record Template

| Field | Value |
|---|---|
| Release/package | |
| Source version → target version | |
| Change category | |
| API/config/data affected | |
| Repository references | |
| Migration action | |
| Precondition | |
| Test/verification | |
| Rollback/roll-forward condition | |
| Owner | |
| Status | |

### Self-Assessment Questions

1. Why must you read plugin changelogs in addition to core release notes?  
   *Because plugins have their own release cadences, APIs, peer dependencies, and migrations.*

2. Does successful TypeScript compilation prove behavior is unchanged?  
   *No. Default configs, retries, permissions, pagination, or lifecycles can change while code still compiles.*

3. Why must config keys be searched across every environment?  
   *One environment may still retain an old key and fail only at deploy time, even after local/staging have been updated.*

4. Why must database migrations be rehearsed on a restored copy?  
   *To determine duration, lock impact, data integrity, and recoverability before touching live data.*

5. When should you not roll back an image?  
   *When the old binary is incompatible with the new schema or data and rolling back could cause errors or data loss.*

6. What evidence is sufficient to promote a release?  
   *Builds/tests, migrations, smoke tests, permissions, integrations, metrics, and recovery plans all pass defined gates.*

## 15. Upgrade Acceptance Checklist

**Release notes and scope**

- [ ] Current version and target version recorded.
- [ ] Core and relevant plugin release notes read.
- [ ] Migration guide read for the exact version span.
- [ ] Breaking, deprecated, behavior, security, and migration changes categorized.
- [ ] Runtime, package manager, and database requirements verified.

**APIs and dependencies**

- [ ] Usages of changed APIs/configs located.
- [ ] Public APIs verified and internal imports removed where possible.
- [ ] Frontend/backend plugins compatible.
- [ ] Catalog, Scaffolder, Auth, TechDocs, and integrations checked.
- [ ] Manifests and lockfile consistent; dependency conflicts resolved.

**Migrations and data**

- [ ] Config schemas validated across all environments.
- [ ] Database backup restore-tested.
- [ ] Migrations rehearsed in staging.
- [ ] Data integrity and plugin queries reconciled.
- [ ] Mixed-version compatibility evaluated.
- [ ] Rollback/roll-forward conditions documented.

**Release and operations**

- [ ] Artifacts built from reviewed commit/lockfile.
- [ ] Unit, contract, integration, and E2E tests pass.
- [ ] Staging smoke tests cover all core functions.
- [ ] Promotion gates have metrics and owners.
- [ ] Release record, approver, and post-deploy monitoring plan in place.

**Expected outcome:** The Platform team can explain which package, plugin, config, or data each changelog entry impacts; maintains migration work items and tests proving conversion; and makes upgrade/rollback decisions based on actual compatibility. Reading release notes, API changes, and migration guides becomes a reviewable, repeatable, and auditable process that keeps Software Catalog, Software Templates, TechDocs, plugins, identity, and DevOps integrations stable across upgrades.
